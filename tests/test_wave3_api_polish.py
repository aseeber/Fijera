"""Zero-Qt tests for Wave 3 Track 3: API signature drift fixes, 8 new exports, and warp_affine_2d ImagePlus support."""
from __future__ import annotations

import datetime
import inspect
import json
import os
import pathlib
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))


class _BlockQt:
    """Meta-path finder that forbids importing `PySide6`, `shiboken6`, or `pyfiji.ui`."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname in ("PySide6", "shiboken6", "pyfiji.ui") or fullname.startswith(
            ("PySide6.", "shiboken6.", "pyfiji.ui.")
        ):
            raise AssertionError(f"Unexpected Qt/UI import: {fullname}")
        return None


_top_blocker = _BlockQt()
sys.meta_path.insert(0, _top_blocker)
try:
    import fijera.api as fijera_api
    from pyfiji import api
    from pyfiji.ext import stitching
    from pyfiji.ij1 import analyzer, macro, opener, prefs, roi_manager
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
    from pyfiji.ij1.window_manager import WindowManager
finally:
    if _top_blocker in sys.meta_path:
        sys.meta_path.remove(_top_blocker)


_WAVE3_NEW_SIGNATURES: dict[str, str] = {
    "segment_nuclei_3d": (
        "(volume: 'ImagePlus | np.ndarray', *, min_distance: 'int' = 5, "
        "threshold: 'float | None' = None, sigma: 'float | tuple[float, float, float]' = 1.0, "
        "voxel_size: 'tuple[float, float, float]' = (1.0, 1.0, 1.0), "
        "min_volume: 'int' = 20, max_volume: 'int | None' = None) -> 'np.ndarray'"
    ),
    "segment_cytoplasm_3d": (
        "(volume: 'ImagePlus | np.ndarray', nuclei_labels: 'np.ndarray', *, "
        "threshold: 'float | None' = None, sigma: 'float | tuple[float, float, float]' = 1.0, "
        "voxel_size: 'tuple[float, float, float]' = (1.0, 1.0, 1.0), "
        "max_distance: 'float | None' = None, min_volume: 'int' = 20) -> 'np.ndarray'"
    ),
    "stitch_stage_positions": (
        "(tiles: 'Sequence[ImagePlus | np.ndarray]', positions: 'Sequence[tuple[float, ...]]', *, "
        "pixel_size: 'float | tuple[float, ...]' = 1.0, refine: 'bool' = True, "
        "max_shift: 'int | None' = None, blend: 'str' = 'linear', "
        "fill_value: 'float' = 0.0) -> 'Any'"
    ),
    "order_tiles_grid": (
        "(tiles: 'Sequence[Any]', rows: 'int', cols: 'int', *, "
        "order: 'str' = 'row_by_row', start: 'str' = 'top_left') -> 'list[list[Any]]'"
    ),
    "from_dask": (
        "(array: 'Any', title: 'str' = 'dask', *, axes: 'str | None' = None, "
        "calibration: 'Mapping[str, Any] | None' = None) -> 'ImagePlus'"
    ),
    "from_anndata": (
        "(adata: 'Any', *, include_spatial: 'bool' = True) -> 'list[dict[str, Any]]'"
    ),
    "to_spatialdata": (
        "(image: 'ImagePlus | np.ndarray', *, labels: 'np.ndarray | ImagePlus | None' = None, "
        "table: 'Any' = None, points: 'Any' = None, shapes: 'Any' = None, "
        "name: 'str' = 'image', as_dict: 'bool' = False) -> 'Any'"
    ),
    "from_spatialdata": (
        "(sdata: 'Any', *, image_key: 'str | None' = None, "
        "labels_key: 'str | None' = None, table_key: 'str | None' = None) -> 'dict[str, Any]'"
    ),
}


def _worktree_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


@pytest.fixture(scope="module")
def _isolated_prefs(tmp_path_factory: pytest.TempPathFactory) -> None:
    prefs.reset()
    prefs.set_home_dir(str(tmp_path_factory.mktemp("wave3_api_prefs")))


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
    roi_manager.reset_statics()
    try:
        yield
        after_qt = {
            m
            for m in sys.modules
            if m in ("PySide6", "shiboken6", "pyfiji.ui")
            or m.startswith(("PySide6.", "shiboken6.", "pyfiji.ui."))
        }
        assert after_qt == before_qt, f"Unexpected Qt imports: {sorted(after_qt - before_qt)}"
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
        roi_manager.reset_statics()


def _make_fake_ij_wrapper(imp: ImagePlus) -> Any:
    """Create a lightweight duck-typed `ij.*` `_Wrapper` without importing `executer`."""
    cls = type("ImagePlus", (), {"__module__": "ij.image_plus"})
    inst = cls()
    inst._inner = imp  # type: ignore[attr-defined]
    return inst


# ---------------------------------------------------------------------------
# 1. Wave 3 exports: __all__, exact signatures, docstrings, lazy import check
# ---------------------------------------------------------------------------
def test_wave3_api_exports_signatures_and_docstrings() -> None:
    assert len(api.__all__) == 241
    assert api.__all__ == sorted(api.__all__)
    assert len(api.__all__) == len(set(api.__all__))

    for name, expected_sig in _WAVE3_NEW_SIGNATURES.items():
        assert name in api.__all__, f"{name} missing from api.__all__"
        fn = getattr(api, name)
        assert callable(fn)
        assert getattr(fijera_api, name) is fn
        assert str(inspect.signature(fn)) == expected_sig, f"Signature mismatch for {name}"
        doc = inspect.getdoc(fn) or ""
        assert "Parameters" in doc and "Returns" in doc, f"Missing NumPy docstring sections on {name}"

    # Fixed drift signatures
    assert "env_vars: 'Mapping[str, str] | None' = None" in str(inspect.signature(api.batch_process))
    assert str(inspect.signature(api.session_info)) == (
        "(*, clock: 'Callable[[], datetime.datetime] | None' = None) -> 'dict[str, Any]'"
    )
    assert str(inspect.signature(api.export_report)) == (
        "(path: 'str | os.PathLike[str]', *, images: 'Iterable[ImagePlus] | ImagePlus | None' = None, "
        "extra: 'Mapping[str, Any] | None' = None, "
        "clock: 'Callable[[], datetime.datetime] | None' = None) -> 'pathlib.Path'"
    )
    assert str(inspect.signature(api.warp_affine_2d)) == (
        "(image: 'ImagePlus | np.ndarray', matrix: 'Any', *, "
        "output_shape: 'tuple[int, int] | None' = None, order: 'int' = 1, "
        "cval: 'float' = 0.0) -> 'ImagePlus | np.ndarray'"
    )


def test_import_fijera_api_stays_lazy_and_zero_qt() -> None:
    probe = (
        "import json, sys\n"
        "import fijera.api as fapi\n"
        "qt = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') "
        "or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]\n"
        "eager_targets = [m for m in (\n"
        "    'pyfiji.ij1.executer',\n"
        "    'pyfiji.ext.segmentation',\n"
        "    'pyfiji.ext.stitching',\n"
        "    'pyfiji.ext.annotations',\n"
        "    'pyfiji.ext.single_cell',\n"
        "    'pyfiji.ext.spatialdata_bridge',\n"
        ") if m in sys.modules]\n"
        "print(json.dumps({'count': len(fapi.__all__), 'qt': qt, 'eager': eager_targets}))\n"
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
    assert data["count"] == 241
    assert data["qt"] == []
    assert data["eager"] == []


# ---------------------------------------------------------------------------
# 2. Lazy forwarding, ij._Wrapper unwrapping, and ProvenanceRecorder coverage
# ---------------------------------------------------------------------------
def test_wave3_wrappers_lazy_forwarding_ij_unwrap_and_provenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    fake_seg = types.ModuleType("pyfiji.ext.segmentation")

    def _fake_seg_nuc_3d(*args: Any, **kwargs: Any) -> np.ndarray:
        calls.append(("segment_nuclei_3d", args, kwargs))
        return np.ones((2, 4, 4), dtype=np.int32)

    def _fake_seg_cyto_3d(*args: Any, **kwargs: Any) -> np.ndarray:
        calls.append(("segment_cytoplasm_3d", args, kwargs))
        return np.full((2, 4, 4), 2, dtype=np.int32)

    fake_seg.segment_nuclei_3d = _fake_seg_nuc_3d  # type: ignore[attr-defined]
    fake_seg.segment_cytoplasm_3d = _fake_seg_cyto_3d  # type: ignore[attr-defined]

    fake_stitch = types.ModuleType("pyfiji.ext.stitching")

    def _fake_stitch_stage(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(("stitch_stage_positions", args, kwargs))
        return {"stitched": True}

    def _fake_order_tiles(*args: Any, **kwargs: Any) -> list[list[Any]]:
        calls.append(("order_tiles_grid", args, kwargs))
        return [[args[0][0], args[0][1]]]

    fake_stitch.stitch_stage_positions = _fake_stitch_stage  # type: ignore[attr-defined]
    fake_stitch.order_tiles_grid = _fake_order_tiles  # type: ignore[attr-defined]

    fake_ann = types.ModuleType("pyfiji.ext.annotations")

    def _fake_from_dask(*args: Any, **kwargs: Any) -> ImagePlus:
        calls.append(("from_dask", args, kwargs))
        return api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title=kwargs["title"])

    fake_ann.from_dask = _fake_from_dask  # type: ignore[attr-defined]

    fake_sc = types.ModuleType("pyfiji.ext.single_cell")

    def _fake_from_anndata(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        calls.append(("from_anndata", args, kwargs))
        return [{"label": 1, "centroid_x": 3.0, "centroid_y": 4.0}]

    fake_sc.from_anndata = _fake_from_anndata  # type: ignore[attr-defined]

    fake_sdata = types.ModuleType("pyfiji.ext.spatialdata_bridge")

    def _fake_to_sdata(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(("to_spatialdata", args, kwargs))
        return {"images": {kwargs["name"]: args[0]}}

    def _fake_from_sdata(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(("from_spatialdata", args, kwargs))
        return {"image": api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="sd")}

    fake_sdata.to_spatialdata = _fake_to_sdata  # type: ignore[attr-defined]
    fake_sdata.from_spatialdata = _fake_from_sdata  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "pyfiji.ext.segmentation", fake_seg)
    monkeypatch.setitem(sys.modules, "pyfiji.ext.stitching", fake_stitch)
    monkeypatch.setitem(sys.modules, "pyfiji.ext.annotations", fake_ann)
    monkeypatch.setitem(sys.modules, "pyfiji.ext.single_cell", fake_sc)
    monkeypatch.setitem(sys.modules, "pyfiji.ext.spatialdata_bridge", fake_sdata)

    vol_imp = api.from_numpy(np.zeros((2, 4, 4), dtype=np.uint16), title="vol3d")
    wrapped_vol = _make_fake_ij_wrapper(vol_imp)
    tile_a = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="t0")
    tile_b = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="t1")
    lbl_imp = api.from_numpy(np.ones((4, 4), dtype=np.uint16), title="lbl")

    with api.record_provenance("Wave 3 Wrapper Check") as rec:
        nuc = api.segment_nuclei_3d(
            wrapped_vol,
            min_distance=7,
            threshold=42.5,
            sigma=(0.5, 1.0, 1.0),
            voxel_size=(2.0, 0.5, 0.5),
            min_volume=30,
            max_volume=500,
        )
        cyto = api.segment_cytoplasm_3d(
            wrapped_vol,
            nuc,
            threshold=15.0,
            sigma=(0.5, 1.5, 1.5),
            voxel_size=(2.0, 0.5, 0.5),
            max_distance=12.5,
            min_volume=40,
        )
        stitched = api.stitch_stage_positions(
            [_make_fake_ij_wrapper(tile_a), _make_fake_ij_wrapper(tile_b)],
            [(0.0, 0.0), (0.0, 10.0)],
            pixel_size=(0.5, 0.5),
            refine=False,
            max_shift=6,
            blend="cosine",
            fill_value=3.0,
        )
        grid = api.order_tiles_grid(
            [_make_fake_ij_wrapper(tile_a), _make_fake_ij_wrapper(tile_b)],
            1,
            2,
            order="snake_rows",
            start="bottom_right",
        )
        dask_imp = api.from_dask(
            "sentinel_dask",
            title="from_d",
            axes="ZYX",
            calibration={"pixel_width": 0.5},
        )
        rows = api.from_anndata("sentinel_adata", include_spatial=False)
        sd_bundle = api.to_spatialdata(
            _make_fake_ij_wrapper(tile_a),
            labels=_make_fake_ij_wrapper(lbl_imp),
            table=rows,
            points=[(1, 2)],
            shapes={"type": "FeatureCollection"},
            name="primary",
            as_dict=True,
        )
        extracted = api.from_spatialdata(
            sd_bundle,
            image_key="primary",
            labels_key="cells",
            table_key="table",
        )

    assert nuc.dtype == np.int32 and cyto.dtype == np.int32
    assert stitched == {"stitched": True}
    assert grid == [[tile_a, tile_b]]
    assert dask_imp.title == "from_d"
    assert rows[0]["label"] == 1
    assert isinstance(extracted["image"], ImagePlus)

    by_name = {name: (args, kwargs) for name, args, kwargs in calls}
    assert by_name["segment_nuclei_3d"] == (
        (vol_imp,),
        {
            "min_distance": 7,
            "threshold": 42.5,
            "sigma": (0.5, 1.0, 1.0),
            "voxel_size": (2.0, 0.5, 0.5),
            "min_volume": 30,
            "max_volume": 500,
        },
    )
    assert by_name["segment_cytoplasm_3d"] == (
        (vol_imp, nuc),
        {
            "threshold": 15.0,
            "sigma": (0.5, 1.5, 1.5),
            "voxel_size": (2.0, 0.5, 0.5),
            "max_distance": 12.5,
            "min_volume": 40,
        },
    )
    assert by_name["stitch_stage_positions"] == (
        ([tile_a, tile_b], [(0.0, 0.0), (0.0, 10.0)]),
        {
            "pixel_size": (0.5, 0.5),
            "refine": False,
            "max_shift": 6,
            "blend": "cosine",
            "fill_value": 3.0,
        },
    )
    assert by_name["order_tiles_grid"] == (
        ([tile_a, tile_b], 1, 2),
        {"order": "snake_rows", "start": "bottom_right"},
    )
    assert by_name["from_dask"] == (
        ("sentinel_dask",),
        {"title": "from_d", "axes": "ZYX", "calibration": {"pixel_width": 0.5}},
    )
    assert by_name["from_anndata"] == (("sentinel_adata",), {"include_spatial": False})
    assert by_name["to_spatialdata"] == (
        (tile_a,),
        {
            "labels": lbl_imp,
            "table": rows,
            "points": [(1, 2)],
            "shapes": {"type": "FeatureCollection"},
            "name": "primary",
            "as_dict": True,
        },
    )
    assert by_name["from_spatialdata"] == (
        (sd_bundle,),
        {"image_key": "primary", "labels_key": "cells", "table_key": "table"},
    )

    # Processing steps are auto-recorded; pure in-memory bridges are skipped cleanly.
    assert [s["name"] for s in rec.steps] == [
        "segment_nuclei_3d",
        "segment_cytoplasm_3d",
        "stitch_stage_positions",
        "order_tiles_grid",
    ]
    assert all("elapsed_ms" in s for s in rec.steps)
    for bridge_name in ("from_dask", "from_anndata", "to_spatialdata", "from_spatialdata"):
        assert bridge_name in api._SKIP_AUTO_PROVENANCE
        assert bridge_name not in api._AUTO_PROVENANCE_COVERED
    for proc_name in (
        "segment_nuclei_3d",
        "segment_cytoplasm_3d",
        "stitch_stage_positions",
        "order_tiles_grid",
    ):
        assert proc_name in api._AUTO_PROVENANCE_COVERED


# ---------------------------------------------------------------------------
# 3. Live tests: batch_process(env_vars=...)
# ---------------------------------------------------------------------------
def test_batch_process_env_vars_serial_parallel_restoration_and_validation(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import tifffile

    in_dir = tmp_path / "batch_env_in"
    in_dir.mkdir()
    for idx in range(2):
        tifffile.imwrite(
            str(in_dir / f"sample_{idx}.tif"),
            np.full((8, 8), 10 * (idx + 1), dtype=np.uint8),
        )

    existing_key = "FIJERA_TEST_EXISTING_ENV"
    fresh_key = "FIJERA_TEST_FRESH_ENV"
    monkeypatch.setenv(existing_key, "original_value")
    monkeypatch.delenv(fresh_key, raising=False)

    # Serial mode via fn=: observes overridden and fresh env vars, restores afterwards
    observed: list[tuple[str | None, str | None]] = []

    def _capture_env(imp: ImagePlus) -> dict[str, Any]:
        observed.append((os.environ.get(existing_key), os.environ.get(fresh_key)))
        return {"mean": float(np.mean(api.to_numpy(imp)))}

    summary_serial = api.batch_process(
        in_dir,
        fn=_capture_env,
        env_vars={existing_key: "overridden", fresh_key: "injected_serial"},
        collect_results=True,
    )
    assert summary_serial["succeeded"] == 2
    assert observed == [("overridden", "injected_serial"), ("overridden", "injected_serial")]
    assert os.environ.get(existing_key) == "original_value"
    assert fresh_key not in os.environ

    # Restoration holds even when batch items raise errors
    def _failing_fn(imp: ImagePlus) -> None:
        assert os.environ.get(fresh_key) == "during_fail"
        raise RuntimeError("boom")

    summary_fail = api.batch_process(
        in_dir,
        fn=_failing_fn,
        env_vars={existing_key: "temp_fail", fresh_key: "during_fail"},
        continue_on_error=True,
    )
    assert summary_fail["failed"] == 2
    assert os.environ.get(existing_key) == "original_value"
    assert fresh_key not in os.environ

    # Parallel workers=2 mode via .py script: env_vars propagate to spawned workers
    script = tmp_path / "read_env.py"
    script.write_text(
        "import os\n"
        f"IJ.log(os.environ.get({existing_key!r}, '') + '|' + os.environ.get({fresh_key!r}, ''))\n",
        encoding="utf-8",
    )
    summary_parallel = api.batch_process(
        in_dir,
        script_path=script,
        workers=2,
        env_vars={existing_key: "worker_override", fresh_key: "worker_injected"},
    )
    assert summary_parallel["succeeded"] == 2
    assert [entry["logs"] for entry in summary_parallel["files"]] == [
        ["worker_override|worker_injected"],
        ["worker_override|worker_injected"],
    ]
    assert os.environ.get(existing_key) == "original_value"
    assert fresh_key not in os.environ

    # Validation errors on bad env_vars
    with pytest.raises(TypeError, match="env_vars must be a mapping"):
        api.batch_process(in_dir, dry_run=True, env_vars=[("A", "1")])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Invalid environment variable name"):
        api.batch_process(in_dir, dry_run=True, env_vars={"": "1"})
    with pytest.raises(ValueError, match="Invalid environment variable name"):
        api.batch_process(in_dir, dry_run=True, env_vars={"BAD=KEY": "1"})


# ---------------------------------------------------------------------------
# 4. Live tests: session_info(clock=...) & export_report(clock=...)
# ---------------------------------------------------------------------------
def test_api_session_info_and_export_report_clock_forwarding(tmp_path: pathlib.Path) -> None:
    t_utc = datetime.datetime(2026, 7, 15, 9, 30, 45, tzinfo=datetime.timezone.utc)
    t_naive = datetime.datetime(2026, 7, 15, 9, 30, 45)
    t_offset = datetime.datetime(
        2026, 7, 15, 11, 30, 45, tzinfo=datetime.timezone(datetime.timedelta(hours=2))
    )
    t_later = datetime.datetime(2026, 7, 15, 9, 30, 46, tzinfo=datetime.timezone.utc)

    assert api.session_info(clock=lambda: t_utc)["timestamp_utc"] == "2026-07-15T09:30:45Z"
    assert api.session_info(clock=lambda: t_naive)["timestamp_utc"] == "2026-07-15T09:30:45Z"
    assert api.session_info(clock=lambda: t_offset)["timestamp_utc"] == "2026-07-15T09:30:45Z"
    assert api.session_info()["timestamp_utc"].endswith("Z")

    imp = api.from_numpy(np.arange(16, dtype=np.uint16).reshape(4, 4), title="clock_img")
    wrapped_imp = _make_fake_ij_wrapper(imp)

    r1 = api.export_report(
        tmp_path / "rep1.json",
        images=[wrapped_imp],
        extra={"study": "wave3"},
        clock=lambda: t_utc,
    )
    r2 = api.export_report(
        tmp_path / "rep2.json",
        images=[imp],
        extra={"study": "wave3"},
        clock=lambda: t_offset,
    )
    r3 = api.export_report(
        tmp_path / "rep3.json",
        images=imp,
        extra={"study": "wave3"},
        clock=lambda: t_later,
    )

    b1 = r1.read_bytes()
    b2 = r2.read_bytes()
    b3 = r3.read_bytes()
    assert b"\r\n" not in b1
    assert b1 == b2
    assert b1 != b3

    payload = json.loads(b1.decode("utf-8"))
    assert payload["session"]["timestamp_utc"] == "2026-07-15T09:30:45Z"
    assert payload["images"][0]["title"] == "clock_img"
    assert payload["extra"] == {"study": "wave3"}

    with pytest.raises(TypeError, match="clock must be callable"):
        api.session_info(clock="2026-07-15T09:30:45Z")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="clock must be callable"):
        api.export_report(tmp_path / "bad.json", clock=123)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 5. Live tests: warp_affine_2d (ndarray preserved + calibrated ImagePlus)
# ---------------------------------------------------------------------------
def test_warp_affine_2d_preserves_ndarray_and_returns_calibrated_imageplus() -> None:
    shift_mat = np.array([[1.0, 0.0, 2.0], [0.0, 1.0, 3.0]], dtype=np.float64)

    # 1. NumPy arrays still return np.ndarray with identical output to stitching.warp_affine_2d
    arr_f32 = np.zeros((16, 18), dtype=np.float32)
    arr_f32[4:8, 5:10] = 123.5
    warped_arr = api.warp_affine_2d(arr_f32, shift_mat, order=1, cval=5.0)
    assert isinstance(warped_arr, np.ndarray)
    np.testing.assert_array_equal(
        warped_arr,
        stitching.warp_affine_2d(arr_f32, shift_mat, order=1, cval=5.0),
    )

    # 2. 2D grayscale ImagePlus (uint8, uint16, float32) -> calibrated ImagePlus
    for dtype, expected_type in ((np.uint8, GRAY8), (np.uint16, GRAY16), (np.float32, GRAY32)):
        plane = np.zeros((16, 18), dtype=dtype)
        plane[3:7, 4:9] = 80
        cal = Calibration(
            pixel_width=0.325,
            pixel_height=0.4,
            pixel_depth=1.5,
            value_unit="AU",
        )
        cal.set_unit("um")
        cal.x_origin = 2.0
        cal.y_origin = 3.0
        imp = api.from_numpy(plane, title=f"plane_{dtype.__name__}", calibration=cal)
        imp.set_display_range(10.0, 200.0)
        imp.set_prop("Experiment", "Wave3")
        imp.set_property("Info", "affine-check")

        out = api.warp_affine_2d(
            imp,
            shift_mat,
            output_shape=(20, 22),
            order=0,
            cval=7.0,
        )
        assert isinstance(out, ImagePlus)
        assert out is not imp
        assert out.title == imp.title
        assert out.image_type == expected_type
        assert (out.height, out.width) == (20, 22)
        assert out.calibration is not imp.calibration
        assert out.calibration.pixel_width == pytest.approx(0.325)
        assert out.calibration.pixel_height == pytest.approx(0.4)
        assert out.calibration.pixel_depth == pytest.approx(1.5)
        assert out.calibration.unit == "µm"
        assert out.calibration.value_unit == "AU"
        assert (out.calibration.x_origin, out.calibration.y_origin) == (2.0, 3.0)
        assert out.display_range() == pytest.approx((10.0, 200.0))
        assert out.get_prop("Experiment") == "Wave3"
        assert out.get_property("Info") == "affine-check"

        expected_plane = stitching.warp_affine_2d(
            plane, shift_mat, output_shape=(20, 22), order=0, cval=7.0
        )
        np.testing.assert_array_equal(api.to_numpy(out), expected_plane)

    # 3. 2D COLOR_RGB ImagePlus -> channel-wise RGB warp preserving COLOR_RGB & calibration
    rgb = np.zeros((14, 16, 3), dtype=np.uint8)
    rgb[2:6, 3:7, 0] = 200
    rgb[2:6, 3:7, 1] = 100
    rgb[2:6, 3:7, 2] = 50
    imp_rgb = api.from_numpy(
        rgb,
        title="rgb_slide",
        rgb=True,
        calibration={"pixel_width": 0.5, "pixel_height": 0.5, "unit": "mm"},
    )
    out_rgb = api.warp_affine_2d(imp_rgb, shift_mat, order=1, cval=12.0)
    assert isinstance(out_rgb, ImagePlus)
    assert out_rgb.image_type == COLOR_RGB
    assert out_rgb.title == "rgb_slide"
    assert out_rgb.calibration.pixel_width == pytest.approx(0.5)
    assert out_rgb.calibration.unit == "mm"
    np.testing.assert_array_equal(
        api.to_numpy(out_rgb),
        stitching.warp_affine_2d(rgb, shift_mat, order=1, cval=12.0),
    )

    # 4. Multi-channel / multi-slice hyperstack ImagePlus + ij._Wrapper + ProvenanceRecorder
    hyper = np.zeros((2, 2, 2, 12, 14), dtype=np.uint16)
    for t in range(2):
        for z in range(2):
            for c in range(2):
                hyper[t, z, c, 2:5, 3:6] = 100 * (t + 1) + 10 * (z + 1) + (c + 1)
    imp_hyper = api.from_numpy(
        hyper,
        title="hyper_warp",
        calibration={"pixel_width": 0.25, "pixel_height": 0.25, "pixel_depth": 1.0, "unit": "um"},
        channel_names=["DAPI", "GFP"],
        channel_colors=["#00FFFF", "#00FF00"],
    )
    wrapped_hyper = _make_fake_ij_wrapper(imp_hyper)

    with api.record_provenance("Warp Check") as rec:
        out_hyper = api.warp_affine_2d(wrapped_hyper, shift_mat, order=0, cval=0.0)

    assert isinstance(out_hyper, ImagePlus)
    assert (out_hyper.n_frames, out_hyper.n_slices, out_hyper.n_channels) == (2, 2, 2)
    assert out_hyper.title == "hyper_warp"
    assert api.get_calibration(out_hyper)["channel_names"] == ["DAPI", "GFP"]
    assert len(out_hyper.luts) == 2
    out_arr = api.to_numpy(out_hyper, hyperstack=True)
    for t in range(2):
        for z in range(2):
            for c in range(2):
                np.testing.assert_array_equal(
                    out_arr[t, z, c],
                    stitching.warp_affine_2d(hyper[t, z, c], shift_mat, order=0, cval=0.0),
                )
    assert [s["name"] for s in rec.steps] == ["warp_affine_2d"]

    # 5. Also verify registration.register_stack preserves both set_prop and set_property("Info")
    stack_arr = np.zeros((2, 16, 16), dtype=np.uint8)
    stack_arr[0, 5:10, 5:10] = 120
    stack_arr[1, 6:11, 5:10] = 120
    stack_imp = api.from_numpy(stack_arr, title="reg_props")
    stack_imp.set_prop("Experiment", "Wave3Reg")
    stack_imp.set_property("Info", "reg-info-preserved")
    aligned, _ = api.register_stack(stack_imp)
    assert aligned.get_prop("Experiment") == "Wave3Reg"
    assert aligned.get_property("Info") == "reg-info-preserved"


# ---------------------------------------------------------------------------
# 6. Live unmocked cross-track integration (Tracks 1 + 2 + 3 + release_check)
# ---------------------------------------------------------------------------
def test_cross_track_live_3d_segmentation_and_stitching_via_fijera_api() -> None:
    """All 4 Track 1 APIs run live through `fijera.api` with zero monkeypatches."""
    # 1. Synthetic 3D calibrated volume with 2 well-separated nuclei inside cytoplasmic shells
    zz, yy, xx = np.ogrid[:14, :24, :34]
    c1_nuc = ((zz - 7.0) / 3.2) ** 2 + ((yy - 12.0) / 3.5) ** 2 + ((xx - 10.0) / 3.5) ** 2 <= 1.0
    c2_nuc = ((zz - 7.0) / 3.2) ** 2 + ((yy - 12.0) / 3.5) ** 2 + ((xx - 23.0) / 3.5) ** 2 <= 1.0
    nuc_vol = np.full((14, 24, 34), 10.0, dtype=np.float32)
    nuc_vol[c1_nuc | c2_nuc] = 220.0

    c1_cyto = ((zz - 7.0) / 5.0) ** 2 + ((yy - 12.0) / 6.5) ** 2 + ((xx - 10.0) / 6.0) ** 2 <= 1.0
    c2_cyto = ((zz - 7.0) / 5.0) ** 2 + ((yy - 12.0) / 6.5) ** 2 + ((xx - 23.0) / 6.0) ** 2 <= 1.0
    cyto_vol = np.full((14, 24, 34), 10.0, dtype=np.float32)
    cyto_vol[c1_cyto | c2_cyto] = 160.0

    cal_3d = {"pixel_width": 0.5, "pixel_height": 0.5, "pixel_depth": 1.0, "unit": "um"}
    nuc_imp = fijera_api.from_numpy(nuc_vol, title="live_nuc_3d", calibration=cal_3d)
    cyto_imp = fijera_api.from_numpy(cyto_vol, title="live_cyto_3d", calibration=cal_3d)

    # 2. Textured synthetic 2D and 3D scenes for serpentine grid + stage-position stitching
    rng = np.random.default_rng(42)
    scene_2d = rng.uniform(20.0, 200.0, size=(60, 60)).astype(np.float32)
    # Add high-contrast structure so FFT registration locks uniquely
    scene_2d[12:24, 14:26] += 80.0
    scene_2d[32:46, 30:44] += 95.0
    scene_2d[20:36, 22:34] -= 40.0
    t00 = scene_2d[0:36, 0:36]
    t01 = scene_2d[0:36, 24:60]
    t10 = scene_2d[24:60, 0:36]
    t11 = scene_2d[24:60, 24:60]
    # Serpentine acquisition order: row 0 left->right, row 1 right->left
    serpentine_tiles = [t00, t01, t11, t10]

    scene_3d = rng.uniform(10.0, 150.0, size=(6, 40, 56)).astype(np.float32)
    scene_3d[1:5, 10:28, 16:38] += 110.0
    tile3_a = fijera_api.from_numpy(
        scene_3d[:, :, 0:34], title="tile3_a", calibration=cal_3d
    )
    tile3_b = fijera_api.from_numpy(
        scene_3d[:, :, 22:56], title="tile3_b", calibration=cal_3d
    )

    with fijera_api.record_provenance("Wave 3 Live Seg & Stitch") as rec:
        nuc_labels = fijera_api.segment_nuclei_3d(
            nuc_imp, min_distance=4, sigma=0.6, min_volume=15
        )
        cyto_labels = fijera_api.segment_cytoplasm_3d(
            cyto_imp, nuc_labels, sigma=0.6, max_distance=10.0, min_volume=20
        )
        ordered = fijera_api.order_tiles_grid(
            serpentine_tiles, 2, 2, order="snake_rows", start="top_left"
        )
        stitched_2d = fijera_api.stitch_stage_positions(
            [t00, t01, t10, t11],
            [(0.0, 0.0), (0.0, 12.0), (12.0, 0.0), (12.0, 12.0)],
            pixel_size=0.5,
            refine=True,
            max_shift=4,
            blend="linear",
        )
        stitched_3d = fijera_api.stitch_stage_positions(
            [tile3_a, tile3_b],
            [(0.0, 0.0, 0.0), (0.0, 0.0, 11.0)],
            pixel_size=(1.0, 0.5, 0.5),
            refine=True,
            max_shift=4,
            blend="linear",
        )

    assert nuc_labels.dtype == np.int32 and nuc_labels.shape == nuc_vol.shape
    assert np.array_equal(np.unique(nuc_labels), np.array([0, 1, 2], dtype=np.int32))
    assert nuc_labels[7, 12, 10] > 0 and nuc_labels[7, 12, 23] > 0
    assert nuc_labels[7, 12, 10] != nuc_labels[7, 12, 23]

    assert cyto_labels.dtype == np.int32 and cyto_labels.shape == cyto_vol.shape
    assert np.array_equal(np.unique(cyto_labels), np.array([0, 1, 2], dtype=np.int32))
    assert int((cyto_labels == nuc_labels[7, 12, 10]).sum()) > int(
        (nuc_labels == nuc_labels[7, 12, 10]).sum()
    )

    assert ordered[0][0] is t00 and ordered[0][1] is t01
    assert ordered[1][0] is t10 and ordered[1][1] is t11

    assert isinstance(stitched_2d.image, np.ndarray)
    assert stitched_2d.image.shape == (60, 60)
    assert stitched_2d.rms_residual < 0.5
    corr_2d = float(np.corrcoef(stitched_2d.image.ravel(), scene_2d.ravel())[0, 1])
    assert corr_2d > 0.995

    assert isinstance(stitched_3d.image, ImagePlus)
    assert stitched_3d.image.planes.shape[1] == 6
    assert stitched_3d.image.width == 56 and stitched_3d.image.height == 40
    assert stitched_3d.rms_residual < 0.5

    assert [s["name"] for s in rec.steps] == [
        "segment_nuclei_3d",
        "segment_cytoplasm_3d",
        "order_tiles_grid",
        "stitch_stage_positions",
        "stitch_stage_positions",
    ]


def test_cross_track_live_dask_anndata_spatialdata_via_fijera_api() -> None:
    """All 4 Track 2 interop APIs run live through `fijera.api` with zero monkeypatches."""

    class _DuckDaskArray:
        def __init__(self, arr: np.ndarray) -> None:
            self._arr = arr
            self.shape = arr.shape
            self.dtype = arr.dtype
            self.ndim = arr.ndim
            self.chunks = tuple((s,) for s in arr.shape)
            self.computed = False

        def compute(self) -> np.ndarray:
            self.computed = True
            return self._arr

    raw_3d = np.arange(3 * 8 * 10, dtype=np.uint16).reshape(3, 8, 10)
    duck_dask = _DuckDaskArray(raw_3d)
    cal_dict = {"pixel_width": 0.4, "pixel_height": 0.4, "pixel_depth": 1.2, "unit": "um"}

    imp_from_dask = fijera_api.from_dask(
        duck_dask, title="live_dask", axes="ZYX", calibration=cal_dict
    )
    assert duck_dask.computed is True
    assert isinstance(imp_from_dask, ImagePlus)
    assert imp_from_dask.title == "live_dask"
    assert imp_from_dask.planes.shape[1] == 3
    assert imp_from_dask.calibration.pixel_width == pytest.approx(0.4)
    assert imp_from_dask.calibration.pixel_depth == pytest.approx(1.2)
    np.testing.assert_array_equal(fijera_api.to_numpy(imp_from_dask), raw_3d)

    class _ColLike:
        def __init__(self, values: list[Any]) -> None:
            self._values = values

        def tolist(self) -> list[Any]:
            return list(self._values)

    class _FrameLike:
        def __init__(self, cols: dict[str, list[Any]], index: list[str] | None = None) -> None:
            self._cols = cols
            self.columns = list(cols.keys())
            n = len(next(iter(cols.values()), []))
            self.index = index if index is not None else [str(i) for i in range(n)]

        def __getitem__(self, key: str) -> _ColLike:
            return _ColLike(self._cols[key])

    duck_adata = types.SimpleNamespace(
        X=np.array([[120.0, 42.5], [240.0, 88.0]], dtype=np.float32),
        var=_FrameLike({}, index=["area", "mean_intensity"]),
        obs=_FrameLike({"label": [1, 2], "condition": ["ctrl", "treat"]}),
        obsm={"spatial": np.array([[10.5, 20.25, 3.0], [30.0, 40.75, 5.0]], dtype=np.float64)},
    )
    rows = fijera_api.from_anndata(duck_adata, include_spatial=True)
    assert len(rows) == 2
    assert rows[0]["label"] == 1
    assert rows[0]["condition"] == "ctrl"
    assert rows[0]["area"] == pytest.approx(120.0)
    assert rows[0]["centroid_x"] == pytest.approx(10.5)
    assert rows[0]["centroid_y"] == pytest.approx(20.25)
    assert rows[0]["centroid_z"] == pytest.approx(3.0)
    assert rows[1]["centroid_x"] == pytest.approx(30.0)

    labels_3d = np.zeros((3, 8, 10), dtype=np.int32)
    labels_3d[1, 2:6, 3:7] = 1
    sd_bundle = fijera_api.to_spatialdata(
        imp_from_dask,
        labels=labels_3d,
        table=rows,
        name="fov_live",
        as_dict=True,
    )
    assert isinstance(sd_bundle, dict)
    assert "fov_live" in sd_bundle["images"]

    roundtrip = fijera_api.from_spatialdata(sd_bundle, image_key="fov_live")
    assert isinstance(roundtrip["image"], ImagePlus)
    np.testing.assert_array_equal(fijera_api.to_numpy(roundtrip["image"]), raw_3d)
    assert roundtrip["image"].calibration.pixel_width == pytest.approx(0.4)
    assert roundtrip["image"].calibration.pixel_depth == pytest.approx(1.2)
    np.testing.assert_array_equal(roundtrip["labels"], labels_3d)
    assert len(roundtrip["table"]) == 2
    assert roundtrip["table"][0]["label"] == 1
    assert roundtrip["table"][0]["centroid_x"] == pytest.approx(10.5)


def test_cross_track_live_release_check_51_modules_and_napari_npe2_roundtrip(
    tmp_path: pathlib.Path,
) -> None:
    """Live `packaging/release_check.py` probes 51 zero-Qt modules + `napari_npe2` round-trip."""
    import importlib.util

    from pyfiji.ext import napari_npe2

    rc_path = REPO_ROOT / "packaging" / "release_check.py"
    spec = importlib.util.spec_from_file_location("_wave3_live_release_check", rc_path)
    assert spec is not None and spec.loader is not None
    rc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc_mod)

    discovered = rc_mod.discover_display_free_modules()
    assert len(discovered) == 51
    assert "pyfiji.ext.spatialdata_bridge" in discovered
    assert "pyfiji.ext.napari_npe2" in discovered

    proc = subprocess.run(
        [sys.executable, str(rc_path)],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "51 public modules imported without PySide6" in proc.stdout
    assert "Release check PASSED (6/6 checks)." in proc.stdout

    # Live npe2 reader/writer round-trip for both OME-TIFF and multi-layer OME-Zarr
    img_arr = np.arange(48, dtype=np.uint16).reshape(6, 8)
    lbl_arr = np.zeros((6, 8), dtype=np.uint16)
    lbl_arr[1:4, 2:6] = 7
    meta = {"name": "live_npe2", "scale": (0.5, 0.25), "metadata": {"unit": "um"}}

    tif_path = tmp_path / "live_npe2.ome.tif"
    assert napari_npe2.write_single_image(tif_path, img_arr, meta) == [str(tif_path)]
    tif_reader = napari_npe2.get_reader(tif_path)
    assert callable(tif_reader)
    tif_layers = tif_reader(tif_path)
    assert len(tif_layers) == 1
    assert tif_layers[0][2] == "image"
    np.testing.assert_array_equal(tif_layers[0][0], img_arr)
    assert tif_layers[0][1]["scale"] == pytest.approx((0.5, 0.25))

    zarr_path = tmp_path / "live_npe2.ome.zarr"
    written = napari_npe2.write_multiple(
        zarr_path,
        [(img_arr, meta, "image"), (lbl_arr, {"name": "cells"}, "labels")],
    )
    assert written == [str(zarr_path)]
    zarr_reader = napari_npe2.get_reader(zarr_path)
    assert callable(zarr_reader)
    zarr_layers = zarr_reader(zarr_path)
    assert len(zarr_layers) == 2
    assert zarr_layers[0][2] == "image"
    np.testing.assert_array_equal(zarr_layers[0][0], img_arr)
    assert zarr_layers[1][2] == "labels"
    assert zarr_layers[1][1]["name"] == "cells"
    np.testing.assert_array_equal(zarr_layers[1][0], lbl_arr)
