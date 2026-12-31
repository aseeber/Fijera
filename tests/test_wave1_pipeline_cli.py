"""Wave 1 Track 2 regression tests: lazy imports, declarative pipeline hardening, and Day-1 CLI ergonomics."""
from __future__ import annotations

import importlib.metadata
import json
import os
import pathlib
import re
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as cli, api, ext
from pyfiji.ext import batch, pipeline, readers, zarr_writer
from pyfiji.ij1 import analyzer, executer, imagej, macro, menus, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
CLI_DOCS_PATH = REPO_ROOT / "docs" / "cli-reference.md"


def _worktree_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    src_str = str(SRC_ROOT)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    if extra:
        env.update(extra)
    return env


def _write_tiff(path: pathlib.Path, arr: np.ndarray) -> pathlib.Path:
    tifffile.imwrite(str(path), arr, photometric="minisblack")
    return path


def _write_multiscene_ome_tiff(
    path: pathlib.Path,
    scenes: list[tuple[str, np.ndarray]],
) -> pathlib.Path:
    with tifffile.TiffWriter(str(path), ome=True) as tw:
        for name, arr in scenes:
            tw.write(arr, photometric="minisblack", metadata={"Name": name})
    return path


@pytest.fixture(autouse=True)
def _clean_wave1_state(monkeypatch: pytest.MonkeyPatch) -> Any:
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    saved_exit = imagej.exit_when_quitting
    monkeypatch.delenv("FIJERA_BIOIMAGING_SUITE", raising=False)
    pipeline.clear_custom_steps()
    IJ.log_listener = None
    macro.batch_mode = False
    imagej.exit_when_quitting = False
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        pipeline.clear_custom_steps()
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        imagej.exit_when_quitting = saved_exit
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


# ---------------------------------------------------------------------------
# 1. Phase A: break the 290-module eager `executer` import cascade
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "stmt", "max_ij1_mods"),
    [
        ("denoise", "from pyfiji.ext.denoise import bilateral_filter_2d", 40),
        ("import_ij", "import ij", 80),
        ("cite_bibtex", 'from pyfiji.__main__ import main; assert main(["--cite", "bibtex"]) == 0', 30),
        ("info_json", 'from pyfiji.__main__ import main; assert main(["--no-prefs", "--info", "--json"]) == 0', 60),
        ("entry_points", "import pyfiji.ext.entry_points", 5),
    ],
)
def test_phase_a_lazy_imports_avoid_executer_cascade(
    label: str, stmt: str, max_ij1_mods: int
) -> None:
    probe = (
        "import contextlib, io, json, sys\n"
        "with contextlib.redirect_stdout(io.StringIO()):\n"
        f"    {stmt}\n"
        "ij1 = sorted(m for m in sys.modules if m.startswith('pyfiji.ij1'))\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "print(json.dumps({\n"
        "    'ij1_count': len(ij1),\n"
        "    'has_executer': 'pyfiji.ij1.executer' in sys.modules,\n"
        "    'has_plugins': 'pyfiji.plugins' in sys.modules,\n"
        "    'qt': qt,\n"
        "}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"{label}: stderr={proc.stderr!r} stdout={proc.stdout!r}"
    data = json.loads(proc.stdout.strip())
    assert data["has_executer"] is False, f"{label} eagerly imported pyfiji.ij1.executer"
    assert data["has_plugins"] is False, f"{label} eagerly imported pyfiji.plugins"
    assert data["qt"] == [], f"{label} imported Qt: {data['qt']}"
    assert data["ij1_count"] <= max_ij1_mods, f"{label} loaded {data['ij1_count']} ij1 modules"


def test_ext_lazy_entry_points_and_annotations_unshadowed() -> None:
    probe = (
        "import sys, types\n"
        "import pyfiji.ext as ext\n"
        "assert 'pyfiji.ext.entry_points' not in sys.modules\n"
        "assert 'pyfiji.ij1.executer' not in sys.modules\n"
        "import pyfiji.ext.annotations as ann\n"
        "assert isinstance(ext.annotations, types.ModuleType)\n"
        "assert ext.annotations is ann\n"
        "ep = ext.entry_points\n"
        "assert isinstance(ep, types.ModuleType)\n"
        "assert 'pyfiji.ij1.executer' not in sys.modules\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_ij_deferred_executer_still_runs_commands() -> None:
    import ij

    arr = np.full((6, 6), 10, dtype=np.uint8)
    imp = ij.ImagePlus("lazy_ij", arr)
    ij.WindowManager.setCurrentImage(imp)
    ij.IJ.run(imp, "Invert", "")
    assert int(imp.getProcessor().getPixel(0, 0)) == 245


# ---------------------------------------------------------------------------
# 2. Declarative `--pipeline` hardening
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org/data/sample.ome.zarr",
        "http://localhost:8080/plate.ome.zarr",
        "s3://imaging-bucket/exp01/sample.ome.zarr",
        "gs://bio-bucket/sample.zarr",
        "file:///data/local/sample.ome.zarr",
    ],
)
def test_pipeline_open_preserves_remote_urls_and_forwards_level_scene_position(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []

    def _fake_open_image(path: Any, **kwargs: Any):
        calls.append((path, dict(kwargs)))
        return api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="remote")

    monkeypatch.setattr(api, "open_image", _fake_open_image)
    spec = {
        "name": "remote_open",
        "steps": [
            {
                "id": "load",
                "op": "open",
                "params": {"path": url, "level": 2, "scene": "WellA1", "virtual": True},
            },
            {
                "id": "load_pos",
                "op": "open",
                "params": {"path": url, "position": 3},
            },
        ],
    }
    res = pipeline.run_pipeline(spec)
    assert res.outputs["load"].title == "remote"
    assert len(calls) == 2
    assert type(calls[0][0]) is str and calls[0][0] == url
    assert calls[0][1] == {"virtual": True, "level": 2, "scene": "WellA1"}
    assert type(calls[1][0]) is str and calls[1][0] == url
    assert calls[1][1] == {"virtual": False, "position": 3}


def test_pipeline_open_scene_and_level_real_files(tmp_path: pathlib.Path) -> None:
    multi_path = _write_multiscene_ome_tiff(
        tmp_path / "multi.ome.tif",
        [
            ("SceneA", np.full((8, 8), 15, dtype=np.uint8)),
            ("SceneB", np.full((8, 8), 185, dtype=np.uint8)),
        ],
    )
    zarr_path = tmp_path / "pyr.ome.zarr"
    zarr_writer.save_ome_zarr(
        api.from_numpy(np.full((16, 16), 77, dtype=np.uint8), title="pyr"),
        zarr_path,
        pyramid_levels=2,
        zarr_format=3,
    )

    spec = {
        "steps": [
            {"id": "s1", "op": "open", "params": {"path": str(multi_path), "scene": "SceneB"}},
            {"id": "z1", "op": "open", "params": {"path": str(zarr_path), "level": 1}},
        ]
    }
    res = pipeline.run_pipeline(spec)
    assert int(api.to_numpy(res.outputs["s1"])[0, 0]) == 185
    assert api.to_numpy(res.outputs["z1"]).shape == (8, 8)


def test_pipeline_save_ops_track_artifacts_in_dry_run_and_run(tmp_path: pathlib.Path) -> None:
    expected_new = {
        "api.save_rois",
        "api.save_ome_zarr_labels",
        "api.save_ome_zarr_plate",
        "api.export_tracks_csv",
        "api.export_trackmate_xml",
    }
    assert expected_new <= set(pipeline._SAVE_OPS)

    roi_zip = tmp_path / "rois.zip"
    lbl_zarr = tmp_path / "labels.ome.zarr"
    plate_zarr = tmp_path / "plate.ome.zarr"
    tracks_csv = tmp_path / "tracks.csv"
    tracks_xml = tmp_path / "tracks.xml"

    t_stack = np.zeros((3, 20, 20), dtype=np.float32)
    yy, xx = np.mgrid[0:20, 0:20]
    for t in range(3):
        t_stack[t] = 400.0 * np.exp(-((yy - 10.0) ** 2 + (xx - (5.0 + 2.0 * t)) ** 2) / 3.0)

    labels = np.zeros((16, 16), dtype=np.int32)
    labels[3:9, 3:9] = 1
    well_imp = api.from_numpy(np.full((8, 8), 12, dtype=np.uint8), title="A1")

    pipeline.register_step("mk_rois", lambda: [Roi(1, 2, 5, 6)])
    pipeline.register_step("mk_labels", lambda: (labels, 1))
    pipeline.register_step("mk_wells", lambda: {"A/1": well_imp})
    pipeline.register_step("mk_movie", lambda: t_stack)

    spec = {
        "name": "all_save_ops",
        "steps": [
            {"id": "rois", "op": "mk_rois"},
            {"id": "lbl", "op": "mk_labels"},
            {"id": "wells", "op": "mk_wells"},
            {"id": "movie", "op": "mk_movie"},
            {
                "id": "trks",
                "op": "track_spots",
                "inputs": {"image": "${movie}"},
                "params": {"radius": 1.5, "threshold": 20.0, "max_distance": 5.0, "min_track_length": 2},
            },
            {
                "id": "out_rois",
                "op": "api.save_rois",
                "inputs": {"rois": "${rois}"},
                "output": str(roi_zip),
            },
            {
                "id": "out_lbl",
                "op": "api.save_ome_zarr_labels",
                "inputs": "${lbl}",
                "params": {"name": "cells"},
                "output": str(lbl_zarr),
            },
            {
                "id": "out_plate",
                "op": "api.save_ome_zarr_plate",
                "inputs": {"wells": "${wells}"},
                "output": str(plate_zarr),
            },
            {
                "id": "out_csv",
                "op": "api.export_tracks_csv",
                "inputs": {"tracks": "${trks}"},
                "output": str(tracks_csv),
            },
            {
                "id": "out_xml",
                "op": "api.export_trackmate_xml",
                "inputs": {"tracks": "${trks}"},
                "output": str(tracks_xml),
            },
        ],
    }

    dry = pipeline.run_pipeline(spec, dry_run=True)
    assert dry.artifacts == {
        "out_rois": str(roi_zip),
        "out_lbl": str(lbl_zarr),
        "out_plate": str(plate_zarr),
        "out_csv": str(tracks_csv),
        "out_xml": str(tracks_xml),
    }
    assert not roi_zip.exists()
    assert not lbl_zarr.exists()
    assert not plate_zarr.exists()
    assert not tracks_csv.exists()
    assert not tracks_xml.exists()

    live = pipeline.run_pipeline(spec)
    assert set(live.artifacts) == set(dry.artifacts)
    assert live.artifacts["out_rois"] == str(roi_zip)
    assert live.artifacts["out_lbl"] == str(lbl_zarr / "labels" / "cells")
    assert live.artifacts["out_plate"] == str(plate_zarr)
    assert live.artifacts["out_csv"] == str(tracks_csv)
    assert live.artifacts["out_xml"] == str(tracks_xml)
    for art_str in live.artifacts.values():
        art_path = pathlib.Path(art_str)
        assert art_path.exists(), f"Missing artifact: {art_path}"
        assert art_str in live.provenance["output_checksums"]


def test_pipeline_invoke_callable_binds_output_params_and_unwraps_tuples(
    tmp_path: pathlib.Path,
) -> None:
    # 1. `output:` binds to `output_path`, `zarr_path`, `out_path`, and `path`.
    recorded: dict[str, Any] = {}

    def save_with_out_path(data: Any, out_path: str) -> str:
        recorded["out_path"] = (data, out_path)
        return out_path

    def export_with_output_path(data: Any, output_path: str) -> str:
        recorded["output_path"] = (data, output_path)
        return output_path

    def save_with_zarr_path(data: Any, zarr_path: str) -> str:
        recorded["zarr_path"] = (data, zarr_path)
        return zarr_path

    assert pipeline._invoke_callable(save_with_out_path, "x", {}, "a.bin") == "a.bin"
    assert recorded["out_path"] == ("x", "a.bin")
    assert pipeline._invoke_callable(export_with_output_path, "y", {}, "b.html") == "b.html"
    assert recorded["output_path"] == ("y", "b.html")
    assert pipeline._invoke_callable(save_with_zarr_path, "z", {}, "c.zarr") == "c.zarr"
    assert recorded["zarr_path"] == ("z", "c.zarr")
    # Explicit param beats `output:`.
    assert (
        pipeline._invoke_callable(
            save_with_zarr_path, "z", {"zarr_path": "explicit.zarr"}, "ignored.zarr"
        )
        == "explicit.zarr"
    )

    # 2. Chaining tuple-returning steps (`register_stack`, `label_objects_3d`) into single-image `api.*` steps.
    stack = np.zeros((3, 16, 16), dtype=np.float32)
    stack[0, 6:10, 6:10] = 100.0
    stack[1, 7:11, 6:10] = 100.0
    stack[2, 6:10, 7:11] = 100.0
    imp = api.from_numpy(stack, title="reg_src")

    out_ome = tmp_path / "chained_reg.ome.tif"
    out_qc = tmp_path / "chained_qc.html"
    custom_seen: list[Any] = []

    def inspect_raw_tuple(pair: Any) -> int:
        custom_seen.append(pair)
        return len(pair)

    pipeline.register_step("mk_stack", lambda: imp)
    pipeline.register_step("inspect_raw_tuple", inspect_raw_tuple)

    spec = {
        "steps": [
            {"id": "src", "op": "mk_stack"},
            {"id": "reg", "op": "register_stack", "inputs": {"image": "${src}"}, "params": {"upsample_factor": 2}},
            # Bare scalar ref resolving to tuple `(aligned_imp, shifts)` -> unwrapped!
            {"id": "as_arr", "op": "api.to_numpy", "inputs": "${reg}"},
            # Mapping ref resolving to tuple -> unwrapped!
            {"id": "saved", "op": "api.save_ome_tiff", "inputs": {"imp": "${reg}"}, "output": str(out_ome)},
            # List ref resolving to tuple + `output_path` binding from `output:`!
            {"id": "qc", "op": "api.export_qc_report", "inputs": ["${reg}"], "output": str(out_qc)},
            # Custom step receives the raw tuple intact!
            {"id": "custom", "op": "inspect_raw_tuple", "inputs": {"pair": "${reg}"}},
        ]
    }
    res = pipeline.run_pipeline(spec)
    assert isinstance(res.outputs["as_arr"], np.ndarray)
    assert res.outputs["as_arr"].shape == (3, 16, 16)
    assert out_ome.is_file()
    assert out_qc.is_file()
    assert res.outputs["custom"] == 2
    assert isinstance(custom_seen[0], tuple) and len(custom_seen[0]) == 2

    # 2-image tuple into 2-image `api.colocalize` still binds both ch1 and ch2.
    a = np.arange(16, dtype=np.float32).reshape(4, 4)
    coloc = pipeline._invoke_callable(api.colocalize, (a, a * 2.0), {}, None, unwrap_images=True)
    assert coloc.pearson_r == pytest.approx(1.0)


def test_pipeline_track_spots_forwards_jaqaman_and_calibration_kwargs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[dict[str, Any]] = []

    def _spy_track_spots(image: Any, **kwargs: Any) -> list[str]:
        captured.append({"image": image, **kwargs})
        return ["ok"]

    monkeypatch.setattr(api, "track_spots", _spy_track_spots)
    arr = np.zeros((3, 12, 12), dtype=np.float32)
    pipeline.register_step("mk_arr", lambda: arr)

    # 1. Omitting optional Jaqaman/calibration kwargs does not inject them.
    spec_min = {
        "steps": [
            {"id": "src", "op": "mk_arr"},
            {"id": "trk", "op": "track_spots", "inputs": {"image": "${src}"}},
        ]
    }
    pipeline.run_pipeline(spec_min)
    for opt in (
        "allow_splits",
        "allow_merges",
        "max_split_distance",
        "max_merge_distance",
        "max_gap_distance",
        "spacing",
        "channel",
        "use_calibration",
        "voxel_size",
    ):
        assert opt not in captured[-1]

    # 2. Specifying all 9 kwargs forwards every single one cleanly with typed values.
    spec_full = {
        "steps": [
            {"id": "src", "op": "mk_arr"},
            {
                "id": "trk",
                "op": "track_spots",
                "inputs": {"image": "${src}"},
                "params": {
                    "radius": 1.5,
                    "threshold": 10.0,
                    "max_distance": 6.0,
                    "max_gap_frames": 2,
                    "max_gap_distance": 9.5,
                    "allow_splits": True,
                    "allow_merges": True,
                    "max_split_distance": 7.5,
                    "max_merge_distance": 8.0,
                    "spacing": [2.0, 0.5, 0.5],
                    "channel": 2,
                    "use_calibration": False,
                    "voxel_size": [1.5, 0.25, 0.25],
                },
            },
        ]
    }
    pipeline.run_pipeline(spec_full)
    got = captured[-1]
    assert got["allow_splits"] is True
    assert got["allow_merges"] is True
    assert got["max_split_distance"] == 7.5
    assert got["max_merge_distance"] == 8.0
    assert got["max_gap_distance"] == 9.5
    assert got["spacing"] == (2.0, 0.5, 0.5)
    assert got["channel"] == 2
    assert got["use_calibration"] is False
    assert got["voxel_size"] == (1.5, 0.25, 0.25)

    # 3. Real end-to-end execution with `channel`, `use_calibration`, `voxel_size` on real `api.track_spots`.
    monkeypatch.undo()
    movie = np.zeros((3, 1, 2, 20, 20), dtype=np.float32)
    yy, xx = np.mgrid[0:20, 0:20]
    for t in range(3):
        movie[t, 0, 1] = 400.0 * np.exp(-((yy - 10.0) ** 2 + (xx - (6.0 + 2.0 * t)) ** 2) / 3.0)
    imp_hs = api.from_numpy(movie, title="two_ch")
    pipeline.register_step("mk_hs", lambda: imp_hs)
    real_res = pipeline.run_pipeline(
        {
            "steps": [
                {"id": "src", "op": "mk_hs"},
                {
                    "id": "trk",
                    "op": "track_spots",
                    "inputs": {"image": "${src}"},
                    "params": {
                        "radius": 1.5,
                        "threshold": 20.0,
                        "max_distance": 6.0,
                        "min_track_length": 2,
                        "channel": 2,
                        "use_calibration": False,
                        "voxel_size": [1.0, 1.0, 1.0],
                    },
                },
            ]
        }
    )
    assert len(real_res.outputs["trk"]) >= 1


# ---------------------------------------------------------------------------
# 3. Day-1 CLI ergonomics
# ---------------------------------------------------------------------------


def test_cli_positional_files_open_in_gui_and_combine_with_open(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from pyfiji.ij1 import opener
    from pyfiji.ui import crash_log, theme

    events: list[tuple[Any, ...]] = []
    closed: list[str] = []

    class _FakeRect:
        def height(self) -> int:
            return 100

    class _FakeWin:
        def __init__(self, title: str):
            self.title = title

        def move(self, x: int, y: int) -> None:
            events.append(("iw.move", self.title, x, y))

    class _FakeImp:
        def __init__(self, title: str):
            self.title = title

        def close(self) -> None:
            closed.append(self.title)

    class _FakeApp:
        def __init__(self, argv):
            events.append(("app",))

        def exec(self) -> int:
            events.append(("exec",))
            return 0

    class _FakeMainWindow:
        def move(self, x: int, y: int) -> None:
            events.append(("win.move", x, y))

        def show(self) -> None:
            events.append(("win.show",))

        def show_startup_status(self) -> None:
            events.append(("win.status",))

        def y(self) -> int:
            return 60

        def frameGeometry(self) -> _FakeRect:
            return _FakeRect()

        def open_image(self, imp: _FakeImp) -> _FakeWin:
            events.append(("win.open_image", imp.title))
            return _FakeWin(imp.title)

    fake_qt = types.ModuleType("PySide6")
    fake_qtwidgets = types.ModuleType("PySide6.QtWidgets")
    fake_qtwidgets.QApplication = _FakeApp  # type: ignore[attr-defined]
    fake_qtcore = types.ModuleType("PySide6.QtCore")
    fake_qtcore.QTimer = types.SimpleNamespace(singleShot=lambda *_a, **_kw: None)  # type: ignore[attr-defined]
    fake_mw_mod = types.ModuleType("pyfiji.ui.main_window")
    fake_mw_mod.MainWindow = _FakeMainWindow  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "PySide6", fake_qt)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", fake_qtwidgets)
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", fake_qtcore)
    monkeypatch.setitem(sys.modules, "pyfiji.ui.main_window", fake_mw_mod)
    monkeypatch.setattr(theme, "apply_theme", lambda *a, **kw: None)
    monkeypatch.setattr(crash_log, "consume_previous_fault", lambda: None)
    monkeypatch.setattr(crash_log, "install", lambda **kw: None)
    monkeypatch.setattr(crash_log, "set_parent", lambda *_a, **_kw: None)
    monkeypatch.setattr(crash_log, "uninstall", lambda: None)
    monkeypatch.setattr(ext, "install", lambda *_a, **_kw: [])

    def _fake_open(path: str):
        if "bad" in path:
            raise FileNotFoundError(f"missing {path}")
        return _FakeImp(pathlib.Path(path).name)

    monkeypatch.setattr(opener, "open_image", _fake_open)

    # Multiple positional files + `--open` open all images and cascade cleanly.
    rc = cli.main(
        ["--no-prefs", "--open", str(tmp_path / "a.tif"), str(tmp_path / "b.nd2"), str(tmp_path / "c.czi")],
        prog="fijera",
        brand="Fijera",
    )
    assert rc == 0
    assert ("win.open_image", "a.tif") in events
    assert ("win.open_image", "b.nd2") in events
    assert ("win.open_image", "c.czi") in events
    assert ("iw.move", "a.tif", 60, 165) in events
    assert ("iw.move", "b.nd2", 90, 195) in events
    assert ("iw.move", "c.czi", 120, 225) in events

    # Error on second positional file exits 1 without showing window and closes earlier image.
    events.clear()
    closed.clear()
    rc_err = cli.main(
        ["--no-prefs", str(tmp_path / "good.tif"), str(tmp_path / "bad.tif")],
        prog="fijera",
        brand="Fijera",
    )
    assert rc_err == 1
    assert "fijera: error: missing" in capsys.readouterr().err
    assert ("win.show",) not in events
    assert closed == ["good.tif"]

    # Positional files rejected alongside diagnostics and headless execution modes.
    for bad_argv in (
        ["--info", "img.tif"],
        ["--list-steps", "img.tif"],
        ["--batch-folder", str(tmp_path), "--eval", "1;", "img.tif"],
        ["--pipeline", str(tmp_path / "p.json"), "img.tif"],
    ):
        with pytest.raises(SystemExit) as exc:
            cli.main(bad_argv, prog="fijera")
        assert exc.value.code == 2
        assert "positional FILE" in capsys.readouterr().err


@pytest.mark.parametrize("z_unit,expected", [
    (None, "Voxel size: x=0.125, y=0.375, z=2.5 (unit: µm)"),
    ("nm", "Voxel size: x=0.125 µm, y=0.375 µm, z=2.5 nm"),
])
def test_inspect_ome_voxel_units(tmp_path, capsys, z_unit, expected):
    path = tmp_path / "calibrated.ome.tif"
    metadata = {"axes": "ZYX", "PhysicalSizeX": 0.125, "PhysicalSizeY": 0.375, "PhysicalSizeZ": 2.5}
    if z_unit:
        metadata["PhysicalSizeZUnit"] = z_unit
    tifffile.imwrite(path, np.zeros((2, 4, 5), np.uint16), photometric="minisblack", metadata=metadata)

    assert cli.main(["--no-prefs", "--inspect", str(path)], prog="fijera") == 0
    assert expected in capsys.readouterr().out.splitlines()


def test_inspect_qc_reports_unsupported_tiff_compression(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str],
) -> None:
    path = REPO_ROOT / "docs/wayfinder/tiff-specimens/compr/jpeg.tif"
    report = tmp_path / "qc.html"
    rc = cli.main(["--no-prefs", "--inspect", str(path), "--qc-report", str(report), "--json"])
    response = json.loads(capsys.readouterr().out)
    assert rc == 1 and response["ok"] is False
    assert response["errors"][0]["kind"] == "NotTranscribed"
    assert "TIFF compression 7" in response["error"]
    assert not report.exists()


def test_cli_convert_single_file_formats_scene_level_and_zero_qt(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. TIFF -> OME-Zarr v0.5 with pyramid levels + JSON output.
    in_tif = _write_tiff(tmp_path / "sample.tif", np.arange(16 * 16, dtype=np.uint16).reshape(16, 16))
    out_zarr = tmp_path / "converted.ome.zarr"
    rc = cli.main(
        [
            "--convert",
            str(in_tif),
            "-o",
            str(out_zarr),
            "--pyramid-levels",
            "2",
            "--zarr-format",
            "3",
            "--downsample-mode",
            "max",
            "--json",
        ],
        prog="fijera",
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["format"] == "ome-zarr"
    assert payload["pyramid_levels"] == 2
    assert payload["zarr_format"] == 3
    assert payload["downsample_mode"] == "max"
    assert out_zarr.is_dir()
    meta = readers.inspect_metadata(out_zarr)
    assert meta["ome_zarr_version"] == "0.5"
    assert meta["pyramid_levels"] == 2

    # 2. OME-Zarr -> OME-TIFF at `--level 1`.
    out_lvl1 = tmp_path / "half.ome.tif"
    rc_lvl = cli.main(
        ["--convert", str(out_zarr), "-o", str(out_lvl1), "--level", "1", "--json"],
        prog="fijera",
    )
    assert rc_lvl == 0
    lvl_payload = json.loads(capsys.readouterr().out)
    assert lvl_payload["level"] == 1
    assert out_lvl1.is_file()
    assert api.to_numpy(api.open_image(out_lvl1)).shape == (8, 8)

    # 3. Multi-scene OME-TIFF -> single scene via numeric `--scene 1` and named `--scene SceneB`.
    multi = _write_multiscene_ome_tiff(
        tmp_path / "multi.ome.tif",
        [
            ("SceneA", np.full((8, 8), 25, dtype=np.uint8)),
            ("SceneB", np.full((8, 8), 210, dtype=np.uint8)),
        ],
    )
    out_s1 = tmp_path / "s1.tif"
    assert cli.main(["--convert", str(multi), "-o", str(out_s1), "--scene", "1"], prog="fijera") == 0
    assert "Converted" in capsys.readouterr().out
    assert int(api.to_numpy(api.open_image(out_s1))[0, 0]) == 210

    out_sb = tmp_path / "sb.png"
    assert (
        cli.main(
            ["--convert", str(multi), "-o", str(out_sb), "--scene", "SceneB", "--output-format", "png", "-q"],
            prog="fijera",
        )
        == 0
    )
    assert capsys.readouterr().out == ""
    assert out_sb.is_file()
    assert int(api.to_numpy(api.open_image(out_sb))[0, 0]) == 210

    # 4. Usage and runtime error checks.
    with pytest.raises(SystemExit) as exc_no_out:
        cli.main(["--convert", str(in_tif)], prog="fijera")
    assert exc_no_out.value.code == 2
    assert "--convert requires -o/--output" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_orphan_lvl:
        cli.main(["--level", "1"], prog="fijera")
    assert exc_orphan_lvl.value.code == 2
    assert "--level requires --convert" in capsys.readouterr().err

    assert cli.main(["--convert", str(tmp_path / "missing.tif"), "-o", str(tmp_path / "x.tif")], prog="fijera") == 1
    assert "fijera: error:" in capsys.readouterr().err

    # 5. Subprocess zero-Qt check.
    sub_out = tmp_path / "sub_conv.ome.tif"
    probe = (
        "import sys\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--convert', {str(in_tif)!r}, '-o', {str(sub_out)!r}, '--json'], prog='fijera')\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert sub_out.is_file()


def test_cli_list_steps_text_and_json(capsys: pytest.CaptureFixture[str]) -> None:
    rc_text = cli.main(["--list-steps"], prog="fijera")
    assert rc_text == 0
    text_out = capsys.readouterr().out
    for step_name in ("open", "save", "save_ome_tiff", "save_ome_zarr", "ij.run", "track_spots"):
        assert step_name in text_out

    rc_json = cli.main(["--list-steps", "--json"], prog="fijera")
    assert rc_json == 0
    data = json.loads(capsys.readouterr().out)
    assert data["steps"] == pipeline.list_steps()
    assert data["count"] == len(data["steps"])
    assert data["supports_api_prefix"] is True

    with pytest.raises(SystemExit) as exc:
        cli.main(["--list-steps", "--eval", "1;"], prog="fijera")
    assert exc.value.code == 2


def test_batch_folder_scene_and_all_scenes_api_and_cli(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    _write_multiscene_ome_tiff(
        in_dir / "a_multi.ome.tif",
        [
            ("SceneA", np.full((8, 8), 10, dtype=np.uint8)),
            ("SceneB", np.full((8, 8), 200, dtype=np.uint8)),
        ],
    )
    _write_tiff(in_dir / "b_single.tif", np.full((8, 8), 55, dtype=np.uint8))

    # 1. `--scene 1` selects scene 1 on multi-scene folder.
    single_scene_dir = tmp_path / "one_multi"
    single_scene_dir.mkdir()
    _write_multiscene_ome_tiff(
        single_scene_dir / "m.ome.tif",
        [
            ("S0", np.full((8, 8), 12, dtype=np.uint8)),
            ("S1", np.full((8, 8), 175, dtype=np.uint8)),
        ],
    )
    out_s1 = tmp_path / "out_s1"
    rc_s1 = cli.main(
        [
            "--no-prefs",
            "--batch-folder",
            str(single_scene_dir),
            "--scene",
            "1",
            "--out-dir",
            str(out_s1),
            "--output-format",
            "tiff",
            "--json",
        ],
        prog="fijera",
    )
    assert rc_s1 == 0
    s1_payload = json.loads(capsys.readouterr().out)
    assert s1_payload["scene"] == 1
    assert s1_payload["succeeded"] == 1
    assert int(api.to_numpy(api.open_image(out_s1 / "m.tif"))[0, 0]) == 175

    # 2. `--all-scenes` expands multi-scene files across dry-run, live run, resume, and workers=2.
    out_all = tmp_path / "out_all"
    dry_all = batch.run_batch_folder(
        in_dir,
        out_dir=out_all,
        output_format="tiff",
        all_scenes=True,
        dry_run=True,
    )
    assert dry_all["all_scenes"] is True
    assert dry_all["total"] == 3
    assert dry_all["planned"] == 3
    assert [pathlib.Path(e["output_path"]).name for e in dry_all["files"]] == [
        "a_multi_scene0.tif",
        "a_multi_scene1.tif",
        "b_single_scene0.tif",
    ]

    rc_all = cli.main(
        [
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--all-scenes",
            "--out-dir",
            str(out_all),
            "--output-format",
            "tiff",
            "--workers",
            "2",
            "--json",
        ],
        prog="fijera",
    )
    assert rc_all == 0
    all_payload = json.loads(capsys.readouterr().out)
    assert all_payload["total"] == 3
    assert all_payload["succeeded"] == 3
    assert all_payload["failed"] == 0
    assert [e["scene"] for e in all_payload["files"]] == [0, 1, 0]
    assert int(api.to_numpy(api.open_image(out_all / "a_multi_scene0.tif"))[0, 0]) == 10
    assert int(api.to_numpy(api.open_image(out_all / "a_multi_scene1.tif"))[0, 0]) == 200
    assert int(api.to_numpy(api.open_image(out_all / "b_single_scene0.tif"))[0, 0]) == 55

    # Resume skips all 3 already-converted scene outputs.
    resumed = batch.run_batch_folder(
        in_dir,
        out_dir=out_all,
        output_format="tiff",
        all_scenes=True,
        resume=True,
    )
    assert resumed["skipped"] == 3 and resumed["succeeded"] == 0

    # Validation: `--scene` and `--all-scenes` are mutually exclusive; orphan `--all-scenes` exits 2.
    with pytest.raises(ValueError, match="scene and all_scenes"):
        batch.run_batch_folder(in_dir, eval_code="1;", scene=0, all_scenes=True)
    with pytest.raises(SystemExit) as exc_both:
        cli.main(["--batch-folder", str(in_dir), "--scene", "0", "--all-scenes", "--eval", "1;"])
    assert exc_both.value.code == 2
    assert "--scene cannot be combined with --all-scenes" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc_orphan:
        cli.main(["--all-scenes"])
    assert exc_orphan.value.code == 2
    assert "--all-scenes requires --batch-folder" in capsys.readouterr().err


def test_cli_info_reports_optional_scientific_packages(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    expected_pkgs = {"scipy", "dask", "xarray", "pandas", "anndata", "h5py"}
    real_version = importlib.metadata.version

    def _fake_version(name: str) -> str:
        if name == "scipy":
            return "1.14.0"
        if name in {"dask", "xarray", "pandas", "anndata", "h5py"}:
            raise importlib.metadata.PackageNotFoundError(name)
        return real_version(name)

    monkeypatch.setattr(importlib.metadata, "version", _fake_version)

    assert cli.main(["--no-prefs", "--info"], prog="fijera", brand="Fijera") == 0
    text = capsys.readouterr().out
    assert "Optional packages (fijera[science] / fijera[fast]):" in text
    assert "scipy" in text and "1.14.0" in text
    for missing_pkg in ("dask", "xarray", "pandas", "anndata", "h5py"):
        assert missing_pkg in text

    assert cli.main(["--no-prefs", "--info", "--json"], prog="fijera", brand="Fijera") == 0
    payload = json.loads(capsys.readouterr().out)
    assert set(payload["optional_packages"]) == expected_pkgs
    assert payload["optional_packages"]["scipy"]["installed"] is True
    assert payload["optional_packages"]["scipy"]["version"] == "1.14.0"
    assert payload["optional_packages"]["h5py"]["installed"] is False
    # Existing codec/optional_formats sets remain intact.
    assert set(payload["codecs"]) == {"numpy", "tifffile", "Pillow", "simplejpeg", "imagecodecs"}
    assert set(payload["optional_formats"]) == {"nd2", "pylibczirw", "czifile", "readlif", "zarr"}


@pytest.mark.parametrize("disabled", [False, True])
def test_cli_info_json_reports_native_acceleration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], disabled: bool
) -> None:
    native = types.ModuleType("fijera_accel")
    native.API_VERSION = 2
    native.__version__ = "0.2.0"
    monkeypatch.setitem(sys.modules, "fijera_accel", native)
    real_version = importlib.metadata.version

    def version(name: str) -> str:
        return "0.2.0" if name == "fijera-accel" else real_version(name)

    monkeypatch.setattr(importlib.metadata, "version", version)
    for name in ("FIJERA_NO_ACCEL", "FIJERA_NO_MACRO_JIT"):
        monkeypatch.setenv(name, "1" if disabled else "0")
    assert cli.main(["--no-prefs", "--info", "--json"], prog="fijera", brand="Fijera") == 0
    assert json.loads(capsys.readouterr().out)["acceleration"] == {
        "native_installed": True,
        "native_version": "0.2.0",
        "native_api_version": 2,
        "native_compatible": True,
        "native_disabled_by_env": disabled,
        "native_enabled": not disabled,
        "native_partial_legacy": False,
        "native_mode": "disabled" if disabled else "full",
        "macro_jit_disabled_by_env": disabled,
        "macro_jit_enabled": not disabled,
    }


def test_bioimaging_suite_opt_in_cli_env_and_invented_zero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()

    called_menus: list[Any] = []
    fake_bio = types.ModuleType("pyfiji.ext.bioimaging_plugins")

    def _install_bioimaging_suite(*, menus=None) -> list[str]:
        called_menus.append(menus)
        return ["Opt-In Bioimaging Tool"]

    fake_bio.install_bioimaging_suite = _install_bioimaging_suite  # type: ignore[attr-defined]

    try:
        monkeypatch.setitem(sys.modules, "pyfiji.ext.bioimaging_plugins", fake_bio)

        # 1. Bare startup: NEVER activated (`invented == 0`).
        before_cmds = dict(menus.get_commands())
        assert ext.install(menus, entry_points_provider=[]) == []
        assert called_menus == []
        assert menus.get_commands() == before_cmds

        # 2. `FIJERA_BIOIMAGING_SUITE=0` stays off.
        monkeypatch.setenv("FIJERA_BIOIMAGING_SUITE", "0")
        assert ext.install(menus, entry_points_provider=[]) == []
        assert called_menus == []

        # 3. `FIJERA_BIOIMAGING_SUITE=1` activates with `menus=menus`.
        monkeypatch.setenv("FIJERA_BIOIMAGING_SUITE", "1")
        added = ext.install(menus, entry_points_provider=[])
        assert "Opt-In Bioimaging Tool" in added
        assert called_menus == [menus]

        # 4. CLI `--with-bioimaging` activates and restores env var afterward.
        monkeypatch.delenv("FIJERA_BIOIMAGING_SUITE", raising=False)
        called_menus.clear()
        rc = cli.main(
            ["--no-prefs", "--quiet", "--with-bioimaging", "--batch", "--eval", "1;"],
            prog="fijera",
        )
        assert rc == 0
        assert called_menus == [None]
        assert "FIJERA_BIOIMAGING_SUITE" not in os.environ

        # 5. Missing module (`ImportError`) is handled gracefully without crashing.
        monkeypatch.setitem(sys.modules, "pyfiji.ext.bioimaging_plugins", None)  # type: ignore[arg-type]
        monkeypatch.setenv("FIJERA_BIOIMAGING_SUITE", "1")
        assert ext.install(None, entry_points_provider=[]) == []
        monkeypatch.delenv("FIJERA_BIOIMAGING_SUITE", raising=False)
        rc_missing = cli.main(
            ["--no-prefs", "--quiet", "--with-bioimaging", "--batch", "--eval", "1;"],
            prog="fijera",
        )
        assert rc_missing == 0
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)


def test_headless_and_quiet_modes_emit_no_prefs_props_chatter(
    tmp_path: pathlib.Path,
) -> None:
    in_dir = tmp_path / "imgs"
    in_dir.mkdir()
    img = _write_tiff(in_dir / "a.tif", np.full((6, 6), 10, dtype=np.uint8))
    out_conv = tmp_path / "conv.tif"
    pipe_file = tmp_path / "pipe.json"
    pipe_file.write_text(
        json.dumps({"steps": [{"id": "s", "op": "open", "params": {"path": str(img)}}]}),
        encoding="utf-8",
        newline="\n",
    )

    isolated_home = tmp_path / "fake_home"
    isolated_home.mkdir()
    env = _worktree_env({"HOME": str(isolated_home), "USERPROFILE": str(isolated_home)})

    headless_argvs = [
        ["--info", "--json"],
        ["--cite", "bibtex"],
        ["--list-steps", "--json"],
        ["--convert", str(img), "-o", str(out_conv), "--json"],
        ["--batch", "--eval", "x = 1 + 1;"],
        ["--batch-folder", str(in_dir), "--eval", "x = 1;", "--json"],
        ["--pipeline", str(pipe_file), "--json"],
    ]
    for argv in headless_argvs:
        proc = subprocess.run(
            [sys.executable, "-m", "fijera", *argv],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, f"argv={argv}: stderr={proc.stderr!r}"
        assert "prefs:" not in proc.stderr, f"argv={argv} leaked prefs: {proc.stderr!r}"
        assert "props:" not in proc.stderr, f"argv={argv} leaked props: {proc.stderr!r}"

    # `-q` / `--quiet` also suppresses prefs/props startup chatter on the non-`--no-prefs` path.
    quiet_probe = (
        "import types, sys\n"
        "from pyfiji import ext\n"
        "from pyfiji.ij1 import prefs\n"
        "from pyfiji.ui import crash_log, theme\n"
        "class _App:\n"
        "    def __init__(self, argv): pass\n"
        "    def exec(self): return 0\n"
        "class _Rect:\n"
        "    def height(self): return 100\n"
        "class _MW:\n"
        "    def move(self, x, y): pass\n"
        "    def show(self): pass\n"
        "    def show_startup_status(self): pass\n"
        "    def y(self): return 60\n"
        "    def frameGeometry(self): return _Rect()\n"
        "qt = types.ModuleType('PySide6')\n"
        "qtw = types.ModuleType('PySide6.QtWidgets'); qtw.QApplication = _App\n"
        "qtc = types.ModuleType('PySide6.QtCore'); qtc.QTimer = types.SimpleNamespace(singleShot=lambda *a, **k: None)\n"
        "mw_mod = types.ModuleType('pyfiji.ui.main_window'); mw_mod.MainWindow = _MW\n"
        "sys.modules['PySide6'] = qt; sys.modules['PySide6.QtWidgets'] = qtw\n"
        "sys.modules['PySide6.QtCore'] = qtc; sys.modules['pyfiji.ui.main_window'] = mw_mod\n"
        "theme.apply_theme = lambda *a, **k: None\n"
        "crash_log.consume_previous_fault = lambda: None\n"
        "crash_log.install = lambda **k: None\n"
        "crash_log.set_parent = lambda *a, **k: None\n"
        "crash_log.uninstall = lambda: None\n"
        "ext.install = lambda *a, **k: []\n"
        "prefs.load = lambda: 'fake_prefs.txt'\n"
        "prefs.properties_path = lambda: 'fake_props.txt'\n"
        "from pyfiji.__main__ import main\n"
        "raise SystemExit(main(['-q'], prog='fijera'))\n"
    )
    q_proc = subprocess.run(
        [sys.executable, "-c", quiet_probe],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert q_proc.returncode == 0, q_proc.stderr
    assert "prefs:" not in q_proc.stderr
    assert "props:" not in q_proc.stderr


def test_cli_reference_docs_cover_every_cli_flag_and_use_lf() -> None:
    assert CLI_DOCS_PATH.is_file()
    raw = CLI_DOCS_PATH.read_bytes()
    assert b"\r\n" not in raw, "docs/cli-reference.md must use LF line endings"
    docs_text = raw.decode("utf-8")

    proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--help"],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    help_flags = sorted(set(re.findall(r"--[a-z][a-z0-9-]*", proc.stdout)) - {"--help"})
    missing = [flag for flag in help_flags if f"`{flag}" not in docs_text]
    assert not missing, f"CLI flags missing from docs/cli-reference.md: {missing}"


# ---------------------------------------------------------------------------
# 5. Cross-track integration (Tracks 2 + 3 + 4)
# ---------------------------------------------------------------------------


def _make_spot_movie(
    positions_per_frame: list[list[tuple[float, float, float]]],
    shape_hw: tuple[int, int] = (40, 40),
    sigma: float = 1.4,
) -> np.ndarray:
    h, w = shape_hw
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    frames = np.zeros((len(positions_per_frame), h, w), dtype=np.float32)
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)
    for t, spots in enumerate(positions_per_frame):
        frame = np.zeros((h, w), dtype=np.float64)
        for sy, sx, amp in spots:
            frame += amp * np.exp(-((yy - sy) ** 2 + (xx - sx) ** 2) * inv_2s2)
        frames[t] = frame.astype(np.float32)
    return frames


def test_cross_track_import_fijera_api_lazy_and_fast() -> None:
    """Tracks 2+3 combined: `import fijera.api` stays fast, zero-Qt, and avoids `executer`."""
    probe = (
        "import json, sys, time\n"
        "t0 = time.perf_counter()\n"
        "import fijera.api as fapi\n"
        "dt_ms = (time.perf_counter() - t0) * 1000.0\n"
        "ij1 = sorted(m for m in sys.modules if m.startswith('pyfiji.ij1'))\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "has_executer = 'pyfiji.ij1.executer' in sys.modules\n"
        "has_plugins = 'pyfiji.plugins' in sys.modules\n"
        "has_optics_before = 'pyfiji.ext.optics' in sys.modules\n"
        "has_repro_before = 'pyfiji.ext.reproducibility' in sys.modules\n"
        "oqc = fapi.OpticalQCResult\n"
        "prec = fapi.ProvenanceRecorder\n"
        "print(json.dumps({\n"
        "    'elapsed_ms': round(dt_ms, 2),\n"
        "    'ij1_count': len(ij1),\n"
        "    'has_executer': has_executer,\n"
        "    'has_plugins': has_plugins,\n"
        "    'has_optics_before': has_optics_before,\n"
        "    'has_repro_before': has_repro_before,\n"
        "    'qt': qt,\n"
        "    'all_count': len(fapi.__all__),\n"
        "    'lazy_names': [oqc.__name__, prec.__name__],\n"
        "}))\n"
    )
    env = _worktree_env()
    # One warmup + one measured warm subprocess.
    warm_data: dict[str, Any] = {}
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr or proc.stdout
        warm_data = json.loads(proc.stdout.strip())

    assert warm_data["has_executer"] is False
    assert warm_data["has_plugins"] is False
    assert warm_data["has_optics_before"] is False
    assert warm_data["has_repro_before"] is False
    assert warm_data["qt"] == []
    assert warm_data["ij1_count"] <= 50, f"loaded {warm_data['ij1_count']} ij1 modules"
    assert warm_data["all_count"] == 247  # Wave 4A+4B: +6 exports (241 -> 247; Wave 3 was 233 -> 241)
    assert warm_data["lazy_names"] == ["OpticalQCResult", "ProvenanceRecorder"]
    assert 0.0 < warm_data["elapsed_ms"] < 10_000.0


def test_cross_track_pipeline_track_spots_jaqaman_end_to_end(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Tracks 2+3 combined: `--pipeline` `track_spots` forwards Jaqaman split/merge kwargs live."""
    split_tif = _write_tiff(
        tmp_path / "split_movie.tif",
        _make_spot_movie(
            [
                [(20.0, 20.0, 200.0)],
                [(20.0, 20.0, 200.0)],
                [(20.0, 16.0, 200.0), (20.0, 24.0, 200.0)],
                [(20.0, 15.0, 200.0), (20.0, 25.0, 200.0)],
                [(20.0, 14.0, 200.0), (20.0, 26.0, 200.0)],
            ]
        ),
    )
    merge_tif = _write_tiff(
        tmp_path / "merge_movie.tif",
        _make_spot_movie(
            [
                [(20.0, 14.0, 200.0), (20.0, 26.0, 200.0)],
                [(20.0, 15.0, 200.0), (20.0, 25.0, 200.0)],
                [(20.0, 16.0, 200.0), (20.0, 24.0, 200.0)],
                [(20.0, 20.0, 200.0)],
                [(20.0, 20.0, 200.0)],
            ]
        ),
    )

    split_csv = tmp_path / "split_tracks.csv"
    split_xml = tmp_path / "split_tracks.xml"
    split_yaml = tmp_path / "split_pipeline.yaml"
    split_yaml.write_text(
        "\n".join(
            [
                "name: jaqaman_split_e2e",
                "steps:",
                "  - id: load",
                "    op: open",
                "    params:",
                f"      path: {json.dumps(str(split_tif))}",
                "  - id: track",
                "    op: track_spots",
                '    inputs: {image: "${load}"}',
                "    params:",
                "      radius: 2.0",
                "      threshold: 10.0",
                "      max_distance: 6.0",
                "      min_track_length: 2",
                "      allow_splits: true",
                "      allow_merges: true",
                "      max_split_distance: 6.0",
                "      max_merge_distance: 6.0",
                "  - id: export_csv",
                "    op: api.export_tracks_csv",
                '    inputs: {tracks: "${track}"}',
                f"    output: {json.dumps(str(split_csv))}",
                "  - id: export_xml",
                "    op: api.export_trackmate_xml",
                '    inputs: {tracks: "${track}"}',
                f"    output: {json.dumps(str(split_xml))}",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )

    split_res = pipeline.run_pipeline(split_yaml)
    split_tracks = split_res.outputs["track"]
    assert len(split_tracks) == 2
    assert sum(len(t.splits) for t in split_tracks) == 1
    assert any(t.child_ids for t in split_tracks)
    assert any(t.parent_ids for t in split_tracks)
    assert split_csv.is_file() and split_csv.stat().st_size > 0
    assert split_xml.is_file() and "<TrackMate" in split_xml.read_text(encoding="utf-8")

    # End-to-end CLI `--pipeline --json` check on the same YAML file.
    split_csv.unlink()
    split_xml.unlink()
    rc = cli.main(["--no-prefs", "--pipeline", str(split_yaml), "--json"], prog="fijera")
    assert rc == 0
    cli_payload = json.loads(capsys.readouterr().out)
    assert cli_payload["name"] == "jaqaman_split_e2e"
    assert len(cli_payload["steps"]) == 4
    assert split_csv.is_file() and split_xml.is_file()

    # Merge movie through declarative YAML `track_spots`.
    merge_yaml = tmp_path / "merge_pipeline.yaml"
    merge_yaml.write_text(
        "\n".join(
            [
                "name: jaqaman_merge_e2e",
                "steps:",
                "  - id: load",
                "    op: open",
                "    params:",
                f"      path: {json.dumps(str(merge_tif))}",
                "  - id: track",
                "    op: track_spots",
                '    inputs: {image: "${load}"}',
                "    params:",
                "      radius: 2.0",
                "      threshold: 10.0",
                "      max_distance: 6.0",
                "      min_track_length: 2",
                "      allow_splits: true",
                "      allow_merges: true",
                "      max_split_distance: 6.0",
                "      max_merge_distance: 6.0",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )
    merge_res = pipeline.run_pipeline(merge_yaml)
    merge_tracks = merge_res.outputs["track"]
    assert len(merge_tracks) == 2
    assert sum(len(t.merges) for t in merge_tracks) == 1


def test_cross_track_bioimaging_suite_real_install_opt_in_and_invented_zero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """Tracks 2+3 combined: opt-in installs real `bioimaging_plugins`; bare stays `invented == 0`."""
    from pyfiji.ext import bioimaging_plugins

    expected_labels = [label for label, _cls in bioimaging_plugins.PLUGIN_SPECS]
    assert len(expected_labels) == 11

    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()

    try:
        # 1. Bare `ext.install()` never installs the bioimaging suite (`invented == 0`).
        before_cmds = dict(menus.get_commands())
        assert ext.install(menus, entry_points_provider=[]) == []
        assert menus.get_commands() == before_cmds
        for label in expected_labels:
            assert label not in executer.COMMANDS
            assert label not in menus.get_commands()

        # 2. `FIJERA_BIOIMAGING_SUITE=1` installs all 11 real commands and is idempotent.
        monkeypatch.setenv("FIJERA_BIOIMAGING_SUITE", "1")
        added = ext.install(menus, entry_points_provider=[])
        assert sorted(added) == sorted(expected_labels)
        for label in expected_labels:
            assert label in executer.COMMANDS
            assert label in menus.get_commands()
        assert ext.install(menus, entry_points_provider=[]) == []
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        menus.reset_menu_bar()

    # 3. Clean zero-Qt subprocess: `--with-bioimaging` registers all 11 real commands and cleans up env.
    monkeypatch.delenv("FIJERA_BIOIMAGING_SUITE", raising=False)
    probe = (
        "import json, os, sys\n"
        "from pyfiji.__main__ import main\n"
        "from pyfiji.ext import bioimaging_plugins\n"
        "from pyfiji.ij1 import executer\n"
        "rc = main(['--no-prefs', '--quiet', '--with-bioimaging', '--batch', '--eval', '1;'], prog='fijera')\n"
        "labels = [lbl for lbl, _cls in bioimaging_plugins.PLUGIN_SPECS]\n"
        "present = [lbl for lbl in labels if lbl in executer.COMMANDS]\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "print(json.dumps({\n"
        "    'rc': rc,\n"
        "    'present_count': len(present),\n"
        "    'env_left': 'FIJERA_BIOIMAGING_SUITE' in os.environ,\n"
        "    'qt': qt,\n"
        "}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    data = json.loads(proc.stdout.strip())
    assert data == {"rc": 0, "present_count": 11, "env_left": False, "qt": []}


def test_cross_track_release_check_discovers_wave_modules() -> None:
    """Tracks 3+4 combined: `release_check` dynamically discovers the Layer-B plugin/interop modules."""
    import importlib.util

    rc_path = REPO_ROOT / "packaging" / "release_check.py"
    spec = importlib.util.spec_from_file_location("_wave1_cross_release_check", rc_path)
    assert spec is not None and spec.loader is not None
    rc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc_mod)

    discovered = set(rc_mod.discover_display_free_modules())
    assert "pyfiji.ext.bioimaging_plugins" in discovered
    assert "pyfiji.ext.spatialdata_bridge" in discovered
    assert "pyfiji.ext.napari_npe2" in discovered
