"""Zero-Qt, offline smoke test for all 7 cookbook scripts in ``examples/workflows/``."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from typing import Any

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
WORKFLOWS_DIR = REPO_ROOT / "examples" / "workflows"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

_FORBIDDEN_IMPORTS = ("PySide6", "shiboken6", "pyfiji.ui", "scipy", "skimage", "xarray", "pandas", "zarr")

_ALL_SCRIPTS = (
    "multichannel_ome_figure_pipeline.py",
    "batch_folder_roi_quantification.py",
    "nuclei_cytoplasm_segmentation_3d.py",
    "timelapse_tracking_msd.py",
    "colocalization_costes_qc.py",
    "stitching_flatfield_correction.py",
    "declarative_pipeline_quarep_report.py",
)


class _BlockQt:
    """Meta-path finder forbidding Qt/UI imports during cookbook execution."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname in ("PySide6", "shiboken6", "pyfiji.ui") or fullname.startswith(
            ("PySide6.", "shiboken6.", "pyfiji.ui.")
        ):
            raise AssertionError(f"Unexpected Qt/UI import: {fullname}")
        return None


_top_blocker = _BlockQt()
sys.meta_path.insert(0, _top_blocker)
try:
    from pyfiji.ij1 import analyzer, macro, opener, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager
finally:
    if _top_blocker in sys.meta_path:
        sys.meta_path.remove(_top_blocker)


@pytest.fixture(scope="module")
def _isolated_prefs(tmp_path_factory: pytest.TempPathFactory) -> None:
    prefs.reset()
    prefs.set_home_dir(str(tmp_path_factory.mktemp("ij_home")))


@pytest.fixture(autouse=True)
def _isolated_session(_isolated_prefs: None):
    before_qt = {
        m
        for m in sys.modules
        if m in ("PySide6", "shiboken6", "pyfiji.ui")
        or m.startswith(("PySide6.", "shiboken6.", "pyfiji.ui."))
    }
    blocker = _BlockQt()
    sys.meta_path.insert(0, blocker)

    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    macro.reset_abort()
    macro.set_options(None)
    try:
        yield
        after_qt = {
            m
            for m in sys.modules
            if m in ("PySide6", "shiboken6", "pyfiji.ui")
            or m.startswith(("PySide6.", "shiboken6.", "pyfiji.ui."))
        }
        assert after_qt == before_qt, f"Unexpected Qt modules loaded: {sorted(after_qt - before_qt)}"
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        opener.clear_extra_readers()
        opener.clear_tiff_postprocessors()
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        macro.reset_abort()
        macro.set_options(None)


def _load_workflow_module(filename: str) -> Any:
    path = WORKFLOWS_DIR / filename
    assert path.is_file(), f"Missing workflow script: {path}"
    mod_name = f"_cookbook_{path.stem}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _assert_nonempty_file(path_str: str) -> pathlib.Path:
    p = pathlib.Path(path_str)
    assert p.is_file(), f"Expected file does not exist: {p}"
    assert p.stat().st_size > 0, f"Expected non-empty file: {p}"
    return p


def test_scripts_present_and_free_of_forbidden_imports() -> None:
    present = sorted(p.name for p in WORKFLOWS_DIR.glob("*.py"))
    assert present == sorted(_ALL_SCRIPTS)
    for filename in _ALL_SCRIPTS:
        source = (WORKFLOWS_DIR / filename).read_text(encoding="utf-8")
        tree = ast.parse(source, filename=filename)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in _FORBIDDEN_IMPORTS, f"{filename} imports {alias.name}"
                    assert alias.name not in _FORBIDDEN_IMPORTS, f"{filename} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in _FORBIDDEN_IMPORTS, f"{filename} imports from {node.module}"
                assert node.module not in _FORBIDDEN_IMPORTS, f"{filename} imports from {node.module}"


@pytest.mark.parametrize("filename", _ALL_SCRIPTS)
def test_parse_args_out_dir(filename: str, tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module(filename)
    out = tmp_path / "cli_out"
    args = mod._parse_args(["--out-dir", str(out)])
    assert pathlib.Path(args.out_dir) == out


def test_multichannel_ome_figure_pipeline(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("multichannel_ome_figure_pipeline.py")
    res = mod.main(out_dir=tmp_path / "ome")
    assert res["zarr_l0_shape"] == (2, 2, 3, 16, 16)
    assert res["zarr_l1_shape"] == (2, 2, 3, 8, 8)
    assert pathlib.Path(res["zarr_path"]).is_dir()
    _assert_nonempty_file(res["ome_tiff_path"])
    _assert_nonempty_file(res["roi_csv"])
    _assert_nonempty_file(res["montage_png"])
    assert len(res["roi_rows"]) >= 2


def test_batch_folder_roi_quantification(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("batch_folder_roi_quantification.py")
    res = mod.main(out_dir=tmp_path / "batch")
    assert res["batch_summary"]["total"] == 3
    assert res["batch_summary"]["succeeded"] == 3
    _assert_nonempty_file(res["batch_results_csv"])
    _assert_nonempty_file(res["roi_csv"])
    assert len(res["roi_rows"]) >= 1


def test_nuclei_cytoplasm_segmentation_3d(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("nuclei_cytoplasm_segmentation_3d.py")
    res = mod.main(out_dir=tmp_path / "nuc_cyto")
    assert res["n_nuclei_2d"] == 2
    assert res["n_objects_3d"] == 2
    rows = res["nuc_cyto_rows"]
    assert len(rows) == 2
    assert rows[0]["nuc_cyto_ratio"] > 2.0
    assert rows[1]["nuc_cyto_ratio"] < 0.5
    for m in res["morphology_3d_summary"]:
        assert m["volume"] > 0.0
        assert m["surface_area"] > 0.0
        assert 0.0 < m["sphericity"] <= 1.0
    _assert_nonempty_file(res["nuc_cyto_csv"])
    _assert_nonempty_file(res["composite_png"])
    _assert_nonempty_file(res["morphology_3d_csv"])
    _assert_nonempty_file(res["ome_tiff_path"])


def test_timelapse_tracking_msd(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("timelapse_tracking_msd.py")
    res = mod.main(out_dir=tmp_path / "tracking")
    assert res["n_tracks"] == 2
    for trk in res["track_summaries"]:
        assert trk["duration_frames"] == 9
        assert trk["n_spots"] == 10
        assert trk["confinement_ratio"] > 0.9
        msd = trk["msd_um2"]
        assert len(msd) == 5
        assert all(msd[i] < msd[i + 1] for i in range(len(msd) - 1))
    _assert_nonempty_file(res["tracks_csv"])
    xml_path = _assert_nonempty_file(res["trackmate_xml"])
    root = ET.parse(xml_path).getroot()
    assert root.tag == "TrackMate"
    _assert_nonempty_file(res["msd_csv"])
    _assert_nonempty_file(res["maxproj_png"])
    summary_path = _assert_nonempty_file(res["summary_json"])
    assert json.loads(summary_path.read_text(encoding="utf-8"))["n_tracks"] == 2


def test_colocalization_costes_qc(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("colocalization_costes_qc.py")
    res = mod.main(out_dir=tmp_path / "coloc")
    assert res["pearson_r"] > 0.9
    assert res["manders_tM1"] > 0.5
    assert res["manders_tM2"] > 0.5
    assert res["costes_p_value"] is not None
    assert res["costes_p_value"] >= 0.9
    _assert_nonempty_file(res["coloc_csv"])
    _assert_nonempty_file(res["composite_png"])
    _assert_nonempty_file(res["cytofluorogram_png"])
    qc_path = _assert_nonempty_file(res["qc_html"])
    assert "<html" in qc_path.read_text(encoding="utf-8").lower()
    _assert_nonempty_file(res["summary_json"])


def test_stitching_flatfield_correction(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("stitching_flatfield_correction.py")
    res = mod.main(out_dir=tmp_path / "stitch")
    assert res["n_tiles"] == 4
    assert res["rms_residual"] < 1.0
    assert res["shading_std_after"] < res["shading_std_before"]
    assert res["mosaic_shape"][0] > 40 and res["mosaic_shape"][1] > 48
    _assert_nonempty_file(res["ome_tiff_path"])
    _assert_nonempty_file(res["mosaic_png"])
    _assert_nonempty_file(res["flatfield_png"])
    _assert_nonempty_file(res["placements_csv"])
    _assert_nonempty_file(res["summary_json"])


def test_declarative_pipeline_quarep_report(tmp_path: pathlib.Path) -> None:
    mod = _load_workflow_module("declarative_pipeline_quarep_report.py")
    res = mod.main(out_dir=tmp_path / "pipeline")
    assert res["validation_errors"] == []
    assert res["dry_run_steps"] == 4
    assert res["executed_steps"] == 4
    assert res["coloc_pearson_r"] > 0.9
    _assert_nonempty_file(res["pipeline_spec"])
    _assert_nonempty_file(res["pipeline_report_json"])
    _assert_nonempty_file(res["qc_html"])
    quarep_path = _assert_nonempty_file(res["quarep_report_json"])
    payload = json.loads(quarep_path.read_text(encoding="utf-8"))
    assert payload["schema"] == "pyfiji.quarep-limi/v1"
    assert payload["extra"]["steps_executed"] == 4


def test_cli_subprocess_zero_qt(tmp_path: pathlib.Path) -> None:
    out_dir = tmp_path / "cli_subproc"
    script = WORKFLOWS_DIR / "colocalization_costes_qc.py"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_ROOT)
    proc = subprocess.run(
        [sys.executable, str(script), "--out-dir", str(out_dir)],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert "Pearson r=" in proc.stdout
    _assert_nonempty_file(str(out_dir / "coloc_qc_report.html"))
    _assert_nonempty_file(str(out_dir / "coloc_summary.json"))


def test_cookbook_showcase_figure_generator_zero_qt(tmp_path: pathlib.Path) -> None:
    """`examples/generate_cookbook_showcase.py` builds a valid showcase PNG with zero Qt."""
    from PIL import Image

    script = REPO_ROOT / "examples" / "generate_cookbook_showcase.py"
    assert script.is_file(), f"Missing showcase generator: {script}"
    raw = script.read_bytes()
    assert b"\r\n" not in raw, "generate_cookbook_showcase.py must use LF line endings"

    spec = importlib.util.spec_from_file_location("_cookbook_showcase_gen", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    out_png = tmp_path / "cookbook-showcase.png"
    res = mod.main(out_path=out_png)
    assert pathlib.Path(res["out_path"]) == out_png
    assert out_png.is_file() and 0 < out_png.stat().st_size < 500_000
    with Image.open(out_png) as img:
        assert img.width >= 960 and img.height >= 260
