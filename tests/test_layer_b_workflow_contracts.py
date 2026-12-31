"""Zero-Qt contract suite for the Layer-B workflow modules under `pyfiji.ext`.

Covers `pipeline`, `batch`, `reproducibility`, `reporting`, `doctor`, `scripting` and
`entry_points`: offline, `tmp_path` only, no network, no Fiji.app, no subprocess.
"""
from __future__ import annotations

import ast
import datetime
import hashlib
import json
import pathlib

import numpy as np
import pytest
import tifffile

from pyfiji.ext import (
    batch,
    doctor,
    entry_points,
    pipeline,
    reporting,
    reproducibility,
    scripting,
)
from pyfiji.ij1 import executer

_MODULES = (pipeline, batch, reproducibility, reporting, doctor, scripting, entry_points)


@pytest.fixture(autouse=True)
def _clean_custom_steps():
    pipeline.clear_custom_steps()
    yield
    pipeline.clear_custom_steps()


# ---------------------------------------------------------------------------
# zero PySide6
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("module", _MODULES, ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_module_source_never_imports_qt_or_ui(module) -> None:
    tree = ast.parse(pathlib.Path(module.__file__).read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            names.append(base)
            names.extend(f"{base}.{a.name}" for a in node.names)
    bad = [n for n in names if n.split(".")[0] == "PySide6" or n.startswith("pyfiji.ui")]
    assert bad == []


# ---------------------------------------------------------------------------
# pipeline
# ---------------------------------------------------------------------------


def test_pipeline_validation_reports_each_defect() -> None:
    assert pipeline.validate_pipeline({"steps": []})
    errors = pipeline.validate_pipeline(
        {
            "steps": [
                {"id": "a", "op": "no_such_op_xyz"},
                {"id": "a", "op": "no_such_op_xyz"},
                {"op": "x"},
            ]
        }
    )
    joined = "\n".join(errors)
    assert "Unknown step operation 'no_such_op_xyz' in step 'a'" in joined
    assert "Duplicate step id: 'a'" in joined
    assert "missing a non-empty string 'id'" in joined
    with pytest.raises(ValueError, match="Invalid pipeline"):
        pipeline.run_pipeline({"steps": []}, dry_run=True)


def test_pipeline_variable_override_and_deterministic_order() -> None:
    pipeline.register_step("emit", lambda value=0: value)
    pipeline.register_step("add", lambda a, b: a + b)
    spec = {
        "variables": {"n": 1},
        "steps": [
            {"id": "second", "op": "add", "inputs": {"a": "${first}", "b": "${first}"}},
            {"id": "first", "op": "emit", "params": {"value": "${n}"}},
        ],
    }
    res = pipeline.run_pipeline(spec)
    assert [s["id"] for s in res.steps] == ["first", "second"]
    assert res.outputs["second"] == 2
    res2 = pipeline.run_pipeline(spec, variables={"n": 5})
    assert res2.outputs["second"] == 10
    assert res2.provenance["variables"]["n"] == 5
    assert [s["status"] for s in res2.steps] == ["ok", "ok"]


def test_pipeline_dry_run_does_not_execute_steps(tmp_path: pathlib.Path) -> None:
    calls: list[int] = []
    pipeline.register_step("probe", lambda: calls.append(1))
    report = tmp_path / "sub" / "report.json"
    res = pipeline.run_pipeline(
        {"steps": [{"id": "p", "op": "probe"}]}, dry_run=True, report_path=report
    )
    assert calls == []
    assert res.dry_run is True
    assert [s["status"] for s in res.steps] == ["planned"]
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["dry_run"] is True
    assert b"\r\n" not in report.read_bytes()


def test_pipeline_error_writes_partial_report_then_raises(tmp_path: pathlib.Path) -> None:
    def boom() -> None:
        raise RuntimeError("kaboom")

    pipeline.register_step("boom", boom)
    report = tmp_path / "err.json"
    with pytest.raises(RuntimeError, match="kaboom"):
        pipeline.run_pipeline({"steps": [{"id": "b", "op": "boom"}]}, report_path=report)
    data = json.loads(report.read_text(encoding="utf-8"))
    assert [s["status"] for s in data["steps"]] == ["error"]


def test_pipeline_spec_roundtrip_and_cli_variables(tmp_path: pathlib.Path) -> None:
    spec = {"name": "rt", "variables": {"k": 2}, "steps": [{"id": "s", "op": "emit"}]}
    out = pipeline.save_pipeline(spec, tmp_path / "p.json")
    assert pipeline.load_pipeline(out) == pipeline.load_pipeline(spec)
    assert pipeline.parse_cli_variables(["a=1", "b=text"]) == {"a": 1, "b": "text"}
    assert "emit" not in pipeline.list_steps()


# ---------------------------------------------------------------------------
# batch
# ---------------------------------------------------------------------------


def _touch(path: pathlib.Path, data: bytes = b"x") -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_discover_files_sorted_deduped_and_filters_hidden(tmp_path: pathlib.Path) -> None:
    for name in ("b.tif", "a.tif", "c.tiff", ".hidden.tif", "~$tmp.tif", "skip.txt"):
        _touch(tmp_path / name)
    _touch(tmp_path / "sub" / "d.tif")
    flat = batch.discover_files(tmp_path, "*.tif*")
    assert [p.name for p in flat] == ["a.tif", "b.tif", "c.tiff"]
    both = batch.discover_files(tmp_path, "*.tif,*.tif*", recursive=True)
    assert [p.relative_to(tmp_path).as_posix() for p in both] == [
        "a.tif", "b.tif", "c.tiff", "sub/d.tif",
    ]
    assert batch.discover_files(tmp_path, "*.tif*", recursive=True, exclude_dirs=[tmp_path / "sub"]) == flat
    with pytest.raises(FileNotFoundError):
        batch.discover_files(tmp_path / "missing")
    with pytest.raises(ValueError):
        batch.discover_files(tmp_path, " , ")


def test_batch_dry_run_summary_and_resume(tmp_path: pathlib.Path) -> None:
    src = tmp_path / "in"
    out = tmp_path / "out"
    _touch(src / "a.tif")
    _touch(src / "b.tif")
    _touch(src / "c.tif")
    out.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        str(out / "a.ome.tif"), np.zeros((2, 2), dtype=np.uint8), photometric="minisblack"
    )
    # Truncated/corrupt partial output must NOT be skipped by resume=True.
    _touch(out / "c.ome.tif", b"done")
    report = tmp_path / "rep" / "summary.json"
    summary = batch.run_batch_folder(
        src, out_dir=out, output_format="ome-tiff", dry_run=True, resume=True,
        report_path=report,
    )
    assert (summary["total"], summary["planned"], summary["skipped"]) == (3, 2, 1)
    assert summary["failed"] == 0 and summary["dry_run"] is True
    assert [f["status"] for f in summary["files"]] == ["skipped", "planned", "planned"]
    assert not (out / "b.ome.tif").exists()
    assert json.loads(report.read_text(encoding="utf-8"))["total"] == 3
    assert b"\r\n" not in report.read_bytes()
    assert batch.format_batch_text(summary)


def test_batch_real_run_writes_lf_batch_summary(tmp_path: pathlib.Path) -> None:
    src = tmp_path / "in"
    out = tmp_path / "out"
    src.mkdir()
    tifffile.imwrite(
        str(src / "a.tif"), np.zeros((4, 4), dtype=np.uint8), photometric="minisblack"
    )
    summary = batch.run_batch_folder(
        src, out_dir=out, output_format="ome-tiff", dry_run=False, write_summary=True,
    )
    assert summary["total"] == 1 and summary["failed"] == 0
    summary_file = out / "batch_summary.json"
    assert summary_file.exists()
    assert b"\r\n" not in summary_file.read_bytes()
    assert json.loads(summary_file.read_text(encoding="utf-8"))["total"] == 1


def test_batch_rejects_collisions_and_bad_arguments(tmp_path: pathlib.Path) -> None:
    src = tmp_path / "in"
    _touch(src / "a.tif")
    _touch(src / "a.tiff")
    with pytest.raises(ValueError, match="Output path collision"):
        batch.run_batch_folder(src, out_dir=tmp_path / "o", output_format="tiff", dry_run=True)
    with pytest.raises(ValueError, match="out_dir must be provided"):
        batch.run_batch_folder(src, output_format="png")
    with pytest.raises(ValueError, match="Unsupported output_format"):
        batch.run_batch_folder(src, out_dir=tmp_path / "o", output_format="jpeg2000")
    with pytest.raises(ValueError, match="At least one of"):
        batch.run_batch_folder(src)
    with pytest.raises(ValueError, match="overwrite its own input"):
        batch.run_batch_folder(src, out_dir=src, dry_run=True)


# ---------------------------------------------------------------------------
# reproducibility
# ---------------------------------------------------------------------------


def test_reproducibility_report_schema_and_determinism(tmp_path: pathlib.Path) -> None:
    def clock() -> datetime.datetime:
        return datetime.datetime(2026, 1, 2, 3, 4, 5)

    a = reproducibility.export_report(tmp_path / "x" / "a.json", extra={"k": np.int64(3)}, clock=clock)
    b = reproducibility.export_report(tmp_path / "b.json", extra={"k": np.int64(3)}, clock=clock)
    assert a.read_bytes() == b.read_bytes()
    assert b"\r\n" not in a.read_bytes()
    data = json.loads(a.read_text(encoding="utf-8"))
    assert data["schema"] == "pyfiji.quarep-limi/v1"
    assert data["session"]["timestamp_utc"] == "2026-01-02T03:04:05Z"
    assert data["images"] == [] and data["extra"] == {"k": 3}
    assert set(data["session"]) >= {"pyfiji_version", "python_version", "platform", "packages", "citation"}
    with pytest.raises(TypeError):
        reproducibility.export_report(tmp_path / "c.json", extra=[1])
    with pytest.raises(TypeError):
        reproducibility.image_metadata(np.zeros((2, 2)))


def test_pipeline_provenance_checksums_are_sha256(tmp_path: pathlib.Path) -> None:
    f = _touch(tmp_path / "in.bin", b"hello")
    pipeline.register_step("noop", lambda path: path)
    res = pipeline.run_pipeline(
        {"steps": [{"id": "n", "op": "noop", "params": {"path": str(f)}}]}
    )
    assert res.provenance["input_checksums"][str(f)] == hashlib.sha256(b"hello").hexdigest()


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------


def test_qc_report_html_escaping_and_bids_sidecar(tmp_path: pathlib.Path) -> None:
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    out = reporting.export_qc_report(
        [("<b>&\"x\"", arr)], tmp_path / "r" / "qc.html", title="T<script>", include_bids_json=True
    )
    text = out.read_text(encoding="utf-8")
    assert text.lstrip().lower().startswith("<!doctype html")
    assert "<script>" not in text.split("</style>")[-1].replace("<svg", "")
    assert "&lt;b&gt;&amp;" in text
    assert "T&lt;script&gt;" in text
    assert "data:image/png;base64," in text
    assert b"\r\n" not in out.read_bytes()
    bids_path = out.with_suffix(".bids.json")
    assert bids_path.is_file()
    bids_data = json.loads(bids_path.read_text(encoding="utf-8"))
    assert isinstance(bids_data, dict)
    assert bids_data["Software"] == "Fijera" and bids_data["ImageShape"] == [8, 8]
    with pytest.raises(TypeError):
        reporting.export_qc_report({"unrelated": 1}, tmp_path / "bad.html")


def test_bids_sidecar_from_array_and_metadata() -> None:
    side = reporting.build_bids_sidecar(np.zeros((4, 5), dtype=np.uint16), extra={"Note": "n"})
    assert side["ImageShape"] == [4, 5] and side["Dtype"] == "uint16"
    assert side["Format"] == "NUMPY" and side["Software"] == "Fijera" and side["Note"] == "n"
    meta = reporting.build_bids_sidecar(
        {"dims": {"x": 5, "y": 4}, "voxel_size": {"x": 0.5, "y": 0.5}, "unit": "um", "name": "m"}
    )
    assert meta["Title"] == "m" and meta["PixelSize"] == [0.5, 0.5]
    assert meta["ImageShape"] == [1, 1, 1, 4, 5]
    json.dumps(meta)
    with pytest.raises(TypeError):
        reporting.build_bids_sidecar("nope")
    with pytest.raises(TypeError):
        reporting.build_bids_sidecar(np.zeros(2), extra=[1])


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def test_doctor_classifies_literal_calls_and_ignores_comments() -> None:
    macro = "\n".join(
        [
            '// run("TrackMate");',
            '/* open("c.vsi"); */',
            'open("a.tif");',
            'open("store.ome.zarr");',
            'open("slide.vsi");',
            'run("Bio-Formats Importer", "open=/p/img.vsi");',
            'run("TrackMate");',
            'run("Totally Fake Command");',
            "open(path);",
            'run(cmd, "x");',
            's = "run(\\"TrackMate\\")";',
        ]
    )
    rep = doctor.check_macro_text(macro)
    got = [(f["line"], f["kind"], f["status"]) for f in rep["findings"]]
    assert got == [
        (3, "open", "supported"),
        (4, "open", "supported"),
        (5, "open", "unsupported_format"),
        (6, "run", "bioformats_plugin"),
        (7, "run", "fiji_jar_plugin"),
        (8, "run", "unrecognized"),
        (9, "open", "dynamic"),
        (10, "run", "dynamic"),
    ]
    assert rep["ok"] is False
    assert rep["counts"]["dynamic"] == 2
    assert "unsupported" in rep["findings"][3]["message"] or "no Fijera reader" in rep["findings"][3]["message"]


def test_doctor_does_not_register_and_formats_text(tmp_path: pathlib.Path) -> None:
    before = dict(executer.COMMANDS)
    macro = _touch(tmp_path / "m.ijm", b'run("Bio-Formats Importer");\r\nopen("a.tif");\r\n')
    rep = doctor.check_macro_files([macro, tmp_path / "missing.ijm"])
    assert dict(executer.COMMANDS) == before
    assert not any(k in executer.COMMANDS for k in doctor.BIOFORMATS_COMMANDS)
    assert len(rep["files"]) == 1 and len(rep["errors"]) == 1 and rep["ok"] is False
    assert [f["line"] for f in rep["files"][0]["findings"]] == [1, 2]
    text = doctor.format_doctor_text(rep)
    assert "BIO-FMT" in text and "line    2" in text
    assert doctor.check_macro_text("")["ok"] is True


# ---------------------------------------------------------------------------
# scripting
# ---------------------------------------------------------------------------


def _hide_ij_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    for k in [k for k in sys.modules if k == "ij" or k.startswith("ij.")]:
        monkeypatch.delitem(sys.modules, k, raising=False)


def test_scripting_ij_shim_imports_without_jvm_and_restores_modules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    _hide_ij_modules(monkeypatch)
    before_meta = list(sys.meta_path)
    out = scripting.run_fiji_python(
        "#@ int(value=3) factor\n"
        "#@output doubled\n"
        "#@output has_cls\n"
        "from ij import IJ, ImagePlus\n"
        "doubled = factor * 2\n"
        "has_cls = ImagePlus is not None and IJ is not None\n"
    )
    assert out == {"doubled": 6, "has_cls": True}
    assert sys.meta_path == before_meta
    assert "ij" not in sys.modules
    params, outputs = scripting.parse_script_parameters("#@ String(value='a') s\n#@output r\n")
    assert [p["name"] for p in params] == ["s"] and outputs == ["r"]


def test_scripting_restores_state_when_script_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    _hide_ij_modules(monkeypatch)
    before_meta = list(sys.meta_path)
    with pytest.raises(ZeroDivisionError):
        scripting.run_fiji_python("from ij import IJ\n1 / 0\n")
    assert sys.meta_path == before_meta
    assert "ij" not in sys.modules


# ---------------------------------------------------------------------------
# entry_points
# ---------------------------------------------------------------------------


def test_entry_points_bare_install_invents_nothing() -> None:
    before = dict(executer.COMMANDS)
    labels = set(entry_points._REGISTERED_LABELS)
    assert entry_points.install(None, entry_points_provider=[]) == []
    assert dict(executer.COMMANDS) == before
    assert entry_points._REGISTERED_LABELS == labels
    assert entry_points.discover(entry_points_provider=[]) == []
    # Also exercise the real importlib.metadata default provider on a bare install.
    assert entry_points.discover() == []
    assert entry_points.install(None) == []
    assert dict(executer.COMMANDS) == before


def test_layer_b_workflows_never_import_pyside6_at_runtime(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    class _BlockPySide6:
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "PySide6" or fullname.startswith("PySide6."):
                raise AssertionError(f"Layer-B workflows attempted to import {fullname}")
            return None

    saved = {k: v for k, v in sys.modules.items() if k == "PySide6" or k.startswith("PySide6.")}
    for k in saved:
        monkeypatch.delitem(sys.modules, k, raising=False)
    monkeypatch.setattr(sys, "meta_path", [_BlockPySide6(), *sys.meta_path])

    assert doctor.check_macro_text('open("a.tif");')["ok"] is True
    assert entry_points.discover(entry_points_provider=[]) == []
    assert scripting.run_fiji_python("#@output x\nfrom ij import IJ\nx = IJ is not None\n") == {
        "x": True
    }
    arr = np.zeros((4, 4), dtype=np.uint8)
    reporting.export_qc_report([("img", arr)], tmp_path / "qt_free.html", include_bids_json=True)
    assert not any(k == "PySide6" or k.startswith("PySide6.") for k in sys.modules)


def test_entry_points_discover_is_sorted_and_survives_bad_loader() -> None:
    class EP:
        def __init__(self, name, value="v", payload=None, fail=False):
            self.name, self.value, self._payload, self._fail = name, value, payload, fail

        def load(self):
            if self._fail:
                raise ImportError("nope")
            return self._payload

    eps = [EP("zeta"), EP("alpha", fail=True), EP("mid")]
    assert [e.name for e in entry_points.discover(entry_points_provider=eps)] == [
        "alpha", "mid", "zeta",
    ]
    assert [e.name for e in entry_points.discover(entry_points_provider=lambda g: eps)] == [
        "alpha", "mid", "zeta",
    ]
    before = dict(executer.COMMANDS)
    assert entry_points.install(None, entry_points_provider=eps) == []
    assert dict(executer.COMMANDS) == before
    assert entry_points.GROUPS == ("fijera.plugins", "pyfiji.plugins")
