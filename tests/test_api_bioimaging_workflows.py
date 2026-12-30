"""Zero-Qt tests for Wave 114–115 `fijera.api` / `pyfiji.ext` workflows and examples."""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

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
    from pyfiji import api, ext
    from pyfiji.ij1 import analyzer, macro, opener, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.roi import Roi
    from pyfiji.ij1.window_manager import WindowManager
finally:
    if _top_blocker in sys.meta_path:
        sys.meta_path.remove(_top_blocker)


_NEW_EXPORTS = (
    "build_channel_montage",
    "inspect_metadata",
    "line_profile",
    "measure_rois",
    "merge_channels",
    "project_hyperstack",
    "render_composite_rgb",
    "set_channel_display",
    "slice_hyperstack",
    "split_channels",
)


@pytest.fixture(scope="module")
def _isolated_prefs(tmp_path_factory: pytest.TempPathFactory):
    prefs.reset()
    prefs.set_home_dir(str(tmp_path_factory.mktemp("ij_home")))


@pytest.fixture(autouse=True)
def _isolated_session(_isolated_prefs):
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


def _load_example_module(filename: str, mod_name: str):
    path = REPO_ROOT / "examples" / "workflows" / filename
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Exports, zero-Qt subprocess check & hyperstack ops
# ---------------------------------------------------------------------------
def test_api_and_ext_exports_and_zero_qt_subprocess() -> None:
    import fijera.api as fijera_api
    import fijera.ext as fijera_ext

    assert len(api.__all__) == 247  # 169 -> 215 in batch/tiers-1-3; 215 -> 216 in batch/scale-perf-capabilities; 216 -> 231 in wave1/api-io-formats; 231 -> 233 in wave2/ij-figures-prov; 233 -> 241 in wave3/api-export-polish; 241 -> 247 in batch/boost-waves-1-4 (Wave 4A+4B)
    for name in _NEW_EXPORTS:
        assert name in api.__all__
        assert name in ext.__all__
        assert callable(getattr(api, name))
        assert callable(getattr(ext, name))
        assert getattr(fijera_api, name) is getattr(api, name)
        assert getattr(fijera_ext, name) is getattr(ext, name)

    probe = f"""
import sys
sys.path.insert(0, {str(SRC_ROOT)!r})
class BlockQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ('PySide6', 'shiboken6', 'pyfiji.ui') or fullname.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.')):
            raise AssertionError(f'Unexpected Qt import: {{fullname}}')
sys.meta_path.insert(0, BlockQt())
import fijera.api as api
import fijera.ext as ext
for n in {_NEW_EXPORTS!r}:
    assert n in api.__all__ and n in ext.__all__
bad = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]
assert not bad, bad
"""
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_hyperstack_ops_and_axis_aware_numpy_roundtrip() -> None:
    raw = np.arange(2 * 2 * 3 * 10 * 12, dtype=np.uint16).reshape(2, 2, 3, 10, 12)
    imp = api.from_numpy(
        raw,
        title="tczyx",
        axes="TCZYX",
        channel_names=["DAPI", "GFP"],
        channel_colors=["#00FFFF", "#00FF00"],
        show=True,
    )
    assert api.active_image() is imp
    assert (imp.n_frames, imp.n_channels, imp.n_slices, imp.height, imp.width) == (2, 2, 3, 10, 12)

    out_tczyx = api.to_numpy(imp, axes="TCZYX")
    assert out_tczyx.shape == raw.shape
    np.testing.assert_array_equal(out_tczyx, raw)

    # Zero-copy fast path preserved when axes is None
    raw2d = np.arange(6 * 8, dtype=np.uint8).reshape(6, 8)
    imp2d = api.from_numpy(raw2d, title="fast2d")
    view2d = api.to_numpy(imp2d, copy=False)
    assert np.shares_memory(view2d, raw2d)

    chs = api.split_channels(imp)
    assert len(chs) == 2
    merged = api.merge_channels(chs, channel_names=["DAPI", "GFP"], colors=["cyan", "green"])
    assert merged.n_channels == 2
    sliced = api.slice_hyperstack(merged, t=1, z=slice(0, 2))
    assert (sliced.n_frames, sliced.n_slices, sliced.n_channels) == (1, 2, 2)
    proj = api.project_hyperstack(sliced, axis="z", method="max")
    assert (proj.n_frames, proj.n_slices, proj.n_channels) == (1, 1, 2)


# ---------------------------------------------------------------------------
# 2. open_image(level=...), save_ome_zarr, set_calibration, batch_process(out_dir=None)
# ---------------------------------------------------------------------------
def test_open_image_level_and_save_ome_zarr_validation(tmp_path: pathlib.Path) -> None:
    arr = np.arange(2 * 16 * 16, dtype=np.uint16).reshape(1, 1, 2, 16, 16)
    imp = api.from_numpy(arr, title="zpyr")
    api.set_channel_display(imp, 0, color="#00FFFF", display_range=(0.0, 300.0), name="C0")
    api.set_channel_display(imp, 1, color="#FF00FF", display_range=(0.0, 600.0), name="C1")

    with pytest.raises(ValueError, match="Conflicting"):
        api.save_ome_zarr(imp, tmp_path / "conflict1.ome.zarr", levels=2, pyramid_levels=3)
    with pytest.raises(ValueError, match="Conflicting"):
        api.save_ome_zarr(imp, tmp_path / "conflict2.ome.zarr", levels=2, pyramid_levels=1)

    store = api.save_ome_zarr(
        imp,
        tmp_path / "pyr.ome.zarr",
        pyramid_levels=2,
        downsample_mode="mean",
        zarr_format=3,
    )
    meta = api.inspect_metadata(store)
    assert meta["pyramid_levels"] == 2
    assert meta["zarr_format"] == 3

    l0 = api.open_image(store, level=0)
    l1 = api.open_image(store, level=1)
    assert (l0.height, l0.width) == (16, 16)
    assert (l1.height, l1.width) == (8, 8)

    # Suffix-less Zarr directory containing zarr.json still routes to open_zarr
    nosuffix_store = tmp_path / "plain_zarr_dir"
    store.rename(nosuffix_store)
    l1_nosuffix = api.open_image(nosuffix_store, level=1)
    assert (l1_nosuffix.height, l1_nosuffix.width) == (8, 8)

    # Non-Zarr TIFF + virtual + URL + invalid level rejections
    import tifffile

    tif_path = tmp_path / "plane.tif"
    tifffile.imwrite(str(tif_path), np.zeros((2, 8, 8), dtype=np.uint8))
    assert api.open_image(tif_path, level=0).width == 8
    assert api.open_image(tif_path, virtual=True, level=0).width == 8

    for bad_level in (-1, True, 1.5, "1"):
        with pytest.raises(ValueError):
            api.open_image(nosuffix_store, level=bad_level)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="virtual=True"):
        api.open_image(tif_path, virtual=True, level=1)
    with pytest.raises(ValueError, match="Zarr"):
        api.open_image(tif_path, level=1)
    with pytest.raises(ValueError, match="URL"):
        api.open_image("https://example.invalid/stack.tif", level=1)
    with pytest.raises((OSError, ValueError)):
        api.open_image("https://example.invalid/stack.ome.zarr", level=1)


def test_set_calibration_value_unit_origin_and_batch_out_dir_none(tmp_path: pathlib.Path) -> None:
    imp = api.from_numpy(np.arange(16, dtype=np.uint8).reshape(4, 4), title="cal")
    api.set_calibration(imp, pixel_width=0.5, value_unit="OD", origin=(1.5, 2.5))
    assert imp.calibration.value_unit == "OD"
    assert (imp.calibration.x_origin, imp.calibration.y_origin) == (1.5, 2.5)
    assert len(api.get_calibration(imp)) == 9

    api.set_calibration(imp, origin=(1.0, 2.0, 3.0))
    assert (imp.calibration.x_origin, imp.calibration.y_origin, imp.calibration.z_origin) == (
        1.0,
        2.0,
        3.0,
    )

    for bad_origin in ((1.0,), (1.0, 2.0, 3.0, 4.0), (float("nan"), 0.0), (True, 1.0), "12"):
        with pytest.raises(ValueError):
            api.set_calibration(imp, origin=bad_origin)  # type: ignore[arg-type]

    # batch_process with out_dir=None continues working (default output_format=None)
    import tifffile

    in_dir = tmp_path / "batch_in"
    in_dir.mkdir()
    for i in range(2):
        tifffile.imwrite(str(in_dir / f"img_{i}.tif"), np.full((16, 16), 50 + i * 20, dtype=np.uint8))

    summary = api.batch_process(
        in_dir,
        eval_code='run("Measure");',
        out_dir=None,
        collect_results=True,
    )
    assert summary["output_dir"] is None
    assert summary["output_format"] is None
    assert summary["succeeded"] == 2
    assert len(summary["aggregated_results"]) == 2


def test_measure_rois_line_profile_composite_and_montage(tmp_path: pathlib.Path) -> None:
    arr = np.zeros((2, 24, 24), dtype=np.uint16)
    arr[0, 4:10, 4:10] = 500
    arr[1, 4:10, 4:10] = 1000
    imp = api.from_numpy(
        arr,
        title="quant",
        axes="CYX",
        calibration={"pixel_width": 0.5, "pixel_height": 0.5, "unit": "um"},
        channel_names=["DAPI", "GFP"],
        channel_colors=["#00FFFF", "#00FF00"],
    )

    rois = [Roi(4, 4, 6, 6)]
    csv_path = tmp_path / "rois.csv"
    rows = api.measure_rois(imp, rois, csv_path=csv_path)
    assert len(rows) == 1
    assert rows[0]["DAPI_mean"] == pytest.approx(500.0)
    assert rows[0]["GFP_mean"] == pytest.approx(1000.0)
    assert csv_path.is_file()

    prof = api.line_profile(imp, [(6.0, 1.0), (6.0, 12.0)], line_width=2)
    assert prof["values"].shape[0] == 2
    assert prof["unit"] == "µm"

    comp = api.render_composite_rgb(imp)
    assert comp.shape == (24, 24, 3) and comp.dtype == np.uint8

    montage = api.build_channel_montage(imp, include_merge=True, layout="row", scale_bar_length=2.0)
    assert montage.shape[0] == 24 and montage.dtype == np.uint8


# ---------------------------------------------------------------------------
# 3. Runnable examples/workflows/ scripts
# ---------------------------------------------------------------------------
def test_example_workflows_run_headlessly(tmp_path: pathlib.Path) -> None:
    fig_mod = _load_example_module(
        "multichannel_ome_figure_pipeline.py", "_example_multichannel_ome_figure"
    )
    fig_res = fig_mod.main(out_dir=tmp_path / "fig_out")
    assert pathlib.Path(fig_res["zarr_path"]).is_dir()
    assert pathlib.Path(fig_res["ome_tiff_path"]).is_file()
    assert pathlib.Path(fig_res["roi_csv"]).is_file()
    assert pathlib.Path(fig_res["montage_png"]).is_file()
    assert fig_res["zarr_l1_shape"][3:] == (8, 8)
    assert len(fig_res["roi_rows"]) == 2
    assert fig_res["profile"]["values"].shape[0] == 3

    batch_mod = _load_example_module(
        "batch_folder_roi_quantification.py", "_example_batch_folder_roi_quant"
    )
    batch_res = batch_mod.main(out_dir=tmp_path / "batch_out")
    assert batch_res["batch_summary"]["succeeded"] == 3
    assert pathlib.Path(batch_res["batch_results_csv"]).is_file()
    assert pathlib.Path(batch_res["roi_csv"]).is_file()
    assert len(batch_res["roi_rows"]) >= 1
