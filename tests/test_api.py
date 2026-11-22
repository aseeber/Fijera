"""Tests for the stable public Python API (`pyfiji.api`, ADR 0023 / #102).

Verifies:
  1. `to_numpy` zero-copy memory sharing on 8-bit, 16-bit, 32-bit float, RGB, stacks, and
     5D hyperstacks, plus `copy=True` isolation.
  2. `from_numpy` round-trips for `uint8`, `uint16`, `float32`, `float64`, `int32`, `bool`,
     RGB `(H, W, 3)` and `(N, H, W, 3)`, 3D stacks, 5D hyperstacks, custom `Calibration`,
     and `show=True` headless registration.
  3. `roi_to_mask` and `mask_to_roi` across `RECTANGLE` (plain and rounded), `OVAL`,
     `POLYGON`, `COMPOSITE` (`ShapeRoi` with holes and multiple components), `POINT`,
     `LINE`, and empty masks.
  4. `results_to_dicts` and `dicts_to_results` round-trips including row labels, string
     columns, numeric columns, and the active system `ResultsTable`.
  5. `active_image`, `open_image`, and `run` session helpers.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ij1 import analyzer, roi as roi_module
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_session():
    WindowManager.reset()
    analyzer.get_results_table().reset()
    try:
        yield
    finally:
        WindowManager.reset()
        analyzer.get_results_table().reset()


def test_to_numpy_zero_copy_and_copy_for_2d_3d_5d():
    """`to_numpy` shares memory with `imp.planes.array` when `copy=False`."""
    for dtype in (np.uint8, np.uint16, np.float32):
        raw = np.arange(20, dtype=dtype).reshape(4, 5)
        imp = api.from_numpy(raw, title="2d")
        view = api.to_numpy(imp)
        assert view.shape == (4, 5)
        assert view.dtype == dtype
        assert np.shares_memory(view, imp.planes.array)

        # Mutating the view mutates the underlying ImagePlus plane in place.
        view[1, 2] = 99
        assert imp.plane()[1, 2] == 99

        copied = api.to_numpy(imp, copy=True)
        assert not np.shares_memory(copied, imp.planes.array)
        copied[1, 2] = 0
        assert imp.plane()[1, 2] == 99

    # 3D stack -> (N, H, W) view and (1, N, 1, H, W) hyperstack view.
    stack_raw = np.arange(3 * 4 * 5, dtype=np.uint16).reshape(3, 4, 5)
    imp_stack = api.from_numpy(stack_raw, title="3d")
    v3 = api.to_numpy(imp_stack)
    assert v3.shape == (3, 4, 5)
    assert np.shares_memory(v3, imp_stack.planes.array)
    v5 = api.to_numpy(imp_stack, hyperstack=True)
    assert v5.shape == (1, 3, 1, 4, 5)
    assert np.shares_memory(v5, imp_stack.planes.array)

    # 5D hyperstack -> (T, Z, C, H, W) when hyperstack=True, (T*Z*C, H, W) otherwise.
    hyper_raw = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.float32).reshape(2, 3, 2, 4, 5)
    imp_hyper = api.from_numpy(hyper_raw, title="5d")
    vh = api.to_numpy(imp_hyper, hyperstack=True)
    assert vh.shape == (2, 3, 2, 4, 5)
    assert np.shares_memory(vh, imp_hyper.planes.array)
    vf = api.to_numpy(imp_hyper, hyperstack=False)
    assert vf.shape == (12, 4, 5)


def test_from_numpy_and_to_numpy_rgb_round_trip_and_zero_copy():
    """RGB `(H, W, 3)` and `(N, H, W, 3)` pack to `COLOR_RGB` and unpack as a view."""
    rgb = np.zeros((4, 6, 3), dtype=np.uint8)
    rgb[..., 0] = 10   # R
    rgb[..., 1] = 120  # G
    rgb[..., 2] = 240  # B

    imp = api.from_numpy(rgb, title="rgb", rgb=True)
    assert imp.image_type == COLOR_RGB
    assert imp.bit_depth() == 24

    out = api.to_numpy(imp)
    assert out.shape == (4, 6, 3)
    assert out.dtype == np.uint8
    assert np.array_equal(out, rgb)
    assert np.shares_memory(out, imp.planes.array)

    # Mutating R channel in `out` updates the packed 0xFFRRGGBB pixel directly.
    out[0, 0, 0] = 255
    assert (int(imp.plane()[0, 0]) >> 16) & 0xFF == 255

    # RGB stack (N, H, W, 3)
    rgb_stack = np.stack([rgb, rgb // 2], axis=0)
    imp_rgb_stack = api.from_numpy(rgb_stack, title="rgb_stack", rgb=True)
    out_stack = api.to_numpy(imp_rgb_stack)
    assert out_stack.shape == (2, 4, 6, 3)
    assert np.array_equal(out_stack, rgb_stack)


def test_from_numpy_dtype_conversions_calibration_and_show():
    """`float64`, `int32`, and `bool` convert cleanly; `calibration` and `show=True` work."""
    f64 = np.array([[0.5, 1.5], [2.5, 3.5]], dtype=np.float64)
    imp_f = api.from_numpy(f64, title="f64")
    assert imp_f.image_type == GRAY32
    assert np.allclose(api.to_numpy(imp_f), f64.astype(np.float32))

    i32 = np.array([[-10, 0], [500, 1000]], dtype=np.int32)
    imp_i = api.from_numpy(i32, title="i32")
    assert imp_i.image_type == GRAY32
    assert np.array_equal(api.to_numpy(imp_i), i32.astype(np.float32))

    b = np.array([[True, False], [False, True]], dtype=bool)
    imp_b = api.from_numpy(b, title="bool")
    assert imp_b.image_type == GRAY8
    assert np.array_equal(api.to_numpy(imp_b), np.array([[255, 0], [0, 255]], dtype=np.uint8))

    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.set_unit("um")
    imp_cal = api.from_numpy(np.zeros((8, 8), dtype=np.uint16), title="cal", calibration=cal, show=True)
    assert imp_cal.image_type == GRAY16
    assert imp_cal.calibration.pixel_width == 0.25
    assert api.active_image() is imp_cal


def test_roi_to_mask_and_mask_to_roi_across_roi_types():
    """`roi_to_mask` and `mask_to_roi` handle rectangles, ovals, polygons, holes, points, lines."""
    shape = (20, 24)

    # 1. None and empty mask
    assert not np.any(api.roi_to_mask(None, shape))
    assert api.mask_to_roi(np.zeros(shape, dtype=bool)) is None

    # 2. Rectangle round-trip
    rect_roi = Roi(x=4, y=3, width=10, height=8, type=roi_module.RECTANGLE)
    rect_mask = api.roi_to_mask(rect_roi, shape)
    assert rect_mask.shape == shape and rect_mask.dtype == bool
    assert int(rect_mask.sum()) == 80
    traced_rect = api.mask_to_roi(rect_mask)
    assert traced_rect is not None
    assert traced_rect.bounds_rect() == (4, 3, 10, 8)
    assert np.array_equal(api.roi_to_mask(traced_rect, shape), rect_mask)

    # 3. Rounded rectangle
    rounded = Roi(x=2, y=2, width=12, height=12, type=roi_module.RECTANGLE, corner_diameter=6)
    rmask = api.roi_to_mask(rounded, shape)
    assert 0 < int(rmask.sum()) < 144
    assert not rmask[2, 2]  # rounded corner excluded
    assert rmask[8, 8]      # interior included

    # 4. Oval ROI
    oval = Roi(x=5, y=4, width=10, height=10, type=roi_module.OVAL)
    omask = api.roi_to_mask(oval, shape)
    assert 0 < int(omask.sum()) < 100
    assert np.array_equal(api.roi_to_mask(api.mask_to_roi(omask), shape), omask)

    # 5. Polygon ROI
    poly = Roi(
        x=2, y=2, width=10, height=10,
        type=roi_module.POLYGON,
        xs=(2, 12, 12, 2),
        ys=(2, 2, 12, 12),
    )
    pmask = api.roi_to_mask(poly, shape)
    assert int(pmask.sum()) == 100

    # 6. Composite mask with hole and second disconnected island -> ShapeRoi round-trip
    complex_mask = np.zeros(shape, dtype=bool)
    complex_mask[2:12, 2:12] = True
    complex_mask[5:9, 5:9] = False     # hole
    complex_mask[14:18, 16:21] = True  # second component
    comp_roi = api.mask_to_roi(complex_mask)
    assert comp_roi is not None
    assert comp_roi.type == roi_module.COMPOSITE
    assert np.array_equal(api.roi_to_mask(comp_roi, shape), complex_mask)

    # 7. Point and Line ROIs
    pt_roi = Roi(x=3, y=4, width=1, height=1, type=roi_module.POINT, xs=(3, 10), ys=(4, 15))
    pt_mask = api.roi_to_mask(pt_roi, shape)
    assert int(pt_mask.sum()) == 2 and pt_mask[4, 3] and pt_mask[15, 10]

    line_roi = Roi(x=2, y=5, width=7, height=1, type=roi_module.LINE, xs=(2, 8), ys=(5, 5))
    line_mask = api.roi_to_mask(line_roi, shape)
    assert np.all(line_mask[5, 2:9]) and int(line_mask.sum()) == 7


def test_results_to_dicts_and_dicts_to_results_round_trip():
    """`dicts_to_results` and `results_to_dicts` preserve numbers, strings, and labels."""
    rows = [
        {"Label": "cell_1", "Area": 120.0, "Mean": 45.5, "Tag": "control"},
        {"Label": "cell_2", "Area": 85.0, "Mean": 92.25, "Tag": "treated"},
    ]
    rt = api.dicts_to_results(rows, title="Results", show=True)
    assert rt.size() == 2
    assert api.results_to_dicts(rt) == rows
    # Default `results_to_dicts()` reads the active system table installed by `show=True`.
    assert api.results_to_dicts() == rows


def test_open_image_and_run_helpers(tmp_path):
    """`open_image` reads a saved TIFF and `run` executes a command on it."""
    src = np.full((8, 10), 40, dtype=np.uint8)
    imp = api.from_numpy(src, title="sample.tif")
    tif_path = tmp_path / "sample.tif"
    assert FileSaver(imp).save_as_tiff(str(tif_path))

    opened = api.open_image(tif_path)
    assert np.array_equal(api.to_numpy(opened), src)

    api.run("Add...", "value=15", imp=opened)
    assert np.all(api.to_numpy(opened) == 55)
