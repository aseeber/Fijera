"""Tests for `Wand` tolerance/mode tracing (`Wand.java:1-353`) and `IJ.doWand` (`IJ.java:1704-1762`)."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    color_processor,
    image_plus,
    image_processor,
    roi as roi_module,
    wand as wand_module,
    wand_tool_options,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.wand import (
    EIGHT_CONNECTED,
    FOUR_CONNECTED,
    LEGACY_MODE,
    THRESHOLDED_MODE,
    Wand,
)
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_wand_state():
    prev_img = WindowManager.current_image
    prev_start = (wand_tool_options._start_x, wand_tool_options._start_y)
    prev_all = wand_module.all_points()
    prev_weights = color_processor.weighting_factors()
    IJ.logs.clear()
    try:
        yield
    finally:
        WindowManager.set_current_image(prev_img)
        wand_tool_options.set_start(*prev_start)
        wand_module.set_all_points(prev_all)
        color_processor.set_weighting_factors(*prev_weights)
        IJ.logs.clear()


def _roi_bounds(imp: ImagePlus) -> tuple[int, int, int, int]:
    assert imp.roi is not None
    assert imp.roi.type == roi_module.TRACED_ROI
    return imp.roi.bounds_rect()


# -- constants -----------------------------------------------------------------

def test_wand_mode_constants_match_java():
    assert FOUR_CONNECTED == 4
    assert EIGHT_CONNECTED == 8
    assert LEGACY_MODE == 1
    assert THRESHOLDED_MODE == 256
    assert Wand.FOUR_CONNECTED == 4
    assert Wand.EIGHT_CONNECTED == 8
    assert Wand.LEGACY_MODE == 1
    assert Wand.THRESHOLDED_MODE == 256


# -- 8-bit, 16-bit, 32-bit float, and RGB images -------------------------------

def test_do_wand_8bit_square():
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[4:9, 3:10] = 200
    imp = ImagePlus.from_array("u8", arr)

    n = IJ.do_wand(imp, 5, 6, 0.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (3, 4, 7, 5)
    assert (wand_tool_options._start_x, wand_tool_options._start_y) == (5, 6)


def test_do_wand_16bit_region():
    arr = np.full((16, 16), 1000, dtype=np.uint16)
    arr[2:7, 5:11] = 40000
    imp = ImagePlus.from_array("u16", arr)

    n = IJ.do_wand(imp, 7, 4, 0.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (5, 2, 6, 5)


def test_do_wand_32bit_float_and_nan_seed():
    arr = np.full((16, 16), 1.5, dtype=np.float32)
    arr[3:8, 4:10] = 12.25
    arr[1, 1] = np.nan
    imp = ImagePlus.from_array("f32", arr)

    # NaN seed produces no ROI and returns 0 (`IJ.java:1722-1723`, `Wand.java:121`).
    assert IJ.do_wand(imp, 1, 1, 0.0, "4-connected") == 0
    assert imp.roi is None

    # Direct Wand NaN seed also returns without tracing.
    w = Wand(arr)
    w.auto_outline_mode(1, 1, 0.0, FOUR_CONNECTED)
    assert w.npoints == 0

    # Valid float32 seed traces the exact rectangle.
    n = IJ.do_wand(imp, 6, 5, 0.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (4, 3, 6, 5)


def test_wand_rgb_exact_vs_tolerance_gray():
    # Two distinct RGB colors with identical average gray value (100, 100, 100) vs (120, 100, 80).
    # At tolerance == 0, Wand matches exact 24-bit RGB (`Wand.java:314-315`).
    # At tolerance > 0, Wand compares grayscale via `ColorProcessor.getPixelValue` (`:316-317`).
    c_bg = np.uint32(0xFF000000)
    c_left = np.uint32(0xFF646464)   # (100, 100, 100) -> gray 100.0
    c_right = np.uint32(0xFF786450)  # (120, 100, 80)  -> gray 100.0
    arr = np.full((12, 12), c_bg, dtype=np.uint32)
    arr[3:7, 2:5] = c_left
    arr[3:7, 5:8] = c_right
    imp = ImagePlus.from_array("rgb", arr)
    assert imp.image_type == image_plus.COLOR_RGB

    color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)

    # Exact match: only the left half is selected.
    n_exact = IJ.do_wand(imp, 3, 4, 0.0, "4-connected")
    assert n_exact == 4
    assert _roi_bounds(imp) == (2, 3, 3, 4)

    # Tolerance > 0: both halves have identical grayscale (100.0), so both merge.
    n_tol = IJ.do_wand(imp, 3, 4, 1.0, "4-connected")
    assert n_tol == 4
    assert _roi_bounds(imp) == (2, 3, 6, 4)


# -- 4-connected vs 8-connected vs Legacy on diagonal bridges ------------------

def test_four_vs_eight_connected_vs_legacy_on_diagonal_blocks():
    # Two 4x4 blocks touching only at a diagonal corner: (2..5, 2..5) and (6..9, 6..9).
    arr = np.zeros((14, 14), dtype=np.uint8)
    arr[2:6, 2:6] = 255
    arr[6:10, 6:10] = 255
    imp = ImagePlus.from_array("diag_blocks", arr)

    # 4-connected traces only the first block.
    n4 = IJ.do_wand(imp, 3, 3, 0.0, "4-connected")
    assert n4 == 4
    assert _roi_bounds(imp) == (2, 2, 4, 4)

    # 8-connected bridges across the diagonal corner and includes both blocks.
    n8 = IJ.do_wand(imp, 3, 3, 0.0, "8-connected")
    assert n8 == 8
    assert _roi_bounds(imp) == (2, 2, 8, 8)

    # Legacy runs `isLine(6, 3)` over x=6..13, y=0..8 (`Wand.java:321-341`): 12/72 < 0.25,
    # so `isLine` is True and Legacy falls through to 8-connected (`Wand.java:146`).
    n_leg = IJ.do_wand(imp, 3, 3, 0.0, "Legacy")
    assert n_leg == 8
    assert _roi_bounds(imp) == (2, 2, 8, 8)

    # With >= 25% inside pixels in `isLine`'s right-hand window (detached block at x=11..17),
    # `isLine(6, 3)` is False (`60/99 >= 0.25`), so Legacy switches to 4-connected (`:146`).
    arr_dense = np.zeros((16, 20), dtype=np.uint8)
    arr_dense[2:6, 2:6] = 255
    arr_dense[6:10, 6:10] = 255
    arr_dense[1:12, 11:18] = 255
    imp_dense = ImagePlus.from_array("diag_blocks_dense", arr_dense)

    assert IJ.do_wand(imp_dense, 3, 3, 0.0, "Legacy") == 4
    assert _roi_bounds(imp_dense) == (2, 2, 4, 4)
    assert IJ.do_wand(imp_dense, 3, 3, 0.0, "8-connected") == 8
    assert _roi_bounds(imp_dense) == (2, 2, 8, 8)


def test_legacy_mode_switches_to_eight_connected_on_thin_diagonal_line():
    # A 1-pixel wide diagonal line from (2, 2) to (8, 8): occupancy < 0.25 -> `isLine` is True.
    arr = np.zeros((16, 16), dtype=np.uint8)
    for k in range(2, 9):
        arr[k, k] = 255
    imp = ImagePlus.from_array("diag_line", arr)

    # 4-connected stops at the single clicked pixel (2, 2).
    IJ.do_wand(imp, 2, 2, 0.0, "4-connected")
    assert _roi_bounds(imp) == (2, 2, 1, 1)

    # 8-connected traces the entire diagonal line.
    IJ.do_wand(imp, 2, 2, 0.0, "8-connected")
    assert _roi_bounds(imp) == (2, 2, 7, 7)

    # Legacy detects `isLine == True` and traces 8-connected across the entire line.
    IJ.do_wand(imp, 2, 2, 0.0, "Legacy")
    assert _roi_bounds(imp) == (2, 2, 7, 7)


# -- tolerance on a gradient ---------------------------------------------------

def test_tolerance_selects_gradient_region():
    # Horizontal gradient 0..19 across columns x=0..19, rows y=2..10 (zeros on top/bottom).
    arr = np.zeros((12, 20), dtype=np.uint8)
    for x in range(20):
        arr[2:10, x] = x * 10
    imp = ImagePlus.from_array("grad", arr)

    # Click at (10, 5) where value == 100 with tolerance 25 -> selects 75..125 -> x=8..12 (width 5).
    n = IJ.do_wand(imp, 10, 5, 25.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (8, 2, 5, 8)

    # `Legacy` mode is ignored when tolerance > 0 (`Wand.java:125`), so mode falls back to 8-connected.
    n_leg = IJ.do_wand(imp, 10, 5, 25.0, "Legacy")
    assert n_leg == 4
    assert _roi_bounds(imp) == (8, 2, 5, 8)


# -- thresholded image ---------------------------------------------------------

def test_do_wand_thresholded_image_with_zero_tolerance():
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[4:10, 5:12] = np.arange(5, 12, dtype=np.uint8) * 10  # values 50..110
    imp = ImagePlus.from_array("thr", arr)
    imp.set_threshold(50.0, 110.0, image_processor.RED_LUT)

    # Even with tolerance == 0, thresholded image traces the full 50..110 band.
    n = IJ.do_wand(imp, 6, 6, 0.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (5, 4, 7, 6)

    # Clicking to the LEFT of the thresholded object finds its border (`Wand.java:137-143`).
    n_left = IJ.do_wand(imp, 1, 6, 0.0, "4-connected")
    assert n_left == 4
    assert _roi_bounds(imp) == (5, 4, 7, 6)

    # Clicking on a row with no thresholded pixels to the right returns 0.
    imp.delete_roi()
    assert IJ.do_wand(imp, 1, 1, 0.0, "4-connected") == 0
    assert imp.roi is None


def test_do_wand_thresholded_no_lut_update_with_positive_tolerance_uses_tolerance():
    # `IJ.java:1735`: `if (!ip.isThreshold() || (ip.getLutUpdateMode()==NO_LUT_UPDATE && tolerance>0.0))`
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[4:10, 4:12] = 100
    arr[4:10, 8:12] = 200
    imp = ImagePlus.from_array("thr_nolut", arr)
    imp.set_threshold(50.0, 250.0, image_processor.NO_LUT_UPDATE)

    # With tolerance == 0 -> thresholded path selects full 4..12 band.
    IJ.do_wand(imp, 5, 6, 0.0, "4-connected")
    assert _roi_bounds(imp) == (4, 4, 8, 6)

    # With NO_LUT_UPDATE and tolerance > 0 -> tolerance path selects only 100-valued half 4..8.
    IJ.do_wand(imp, 5, 6, 10.0, "4-connected")
    assert _roi_bounds(imp) == (4, 4, 4, 6)


def test_do_wand_smooth_on_thresholded_refuses_honestly():
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[4:10, 4:10] = 200
    imp = ImagePlus.from_array("smooth_thr", arr)
    imp.set_threshold(100.0, 255.0, image_processor.RED_LUT)

    # B36-6 transcribed SmoothWandTool macro dispatch in IJ._do_wand.
    IJ.do_wand(imp, 6, 6, 0.0, "4-connected smooth")
    assert imp.roi is not None


# -- inner hole avoidance (`Wand.java:150-169`) --------------------------------

def test_clicking_left_of_inner_hole_traces_outer_boundary():
    # Ring spanning x=2..11, y=2..11 (10x10) with inner hole x=5..8, y=5..8.
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[2:12, 2:12] = 255
    arr[5:9, 5:9] = 0
    imp = ImagePlus.from_array("ring", arr)

    # Click at (3, 7), strictly to the left of the inner hole on row y=7.
    # 4-connected and 8-connected must skip the inner hole and trace the outer 10x10 boundary.
    for mode in ("4-connected", "8-connected"):
        n = IJ.do_wand(imp, 3, 7, 0.0, mode)
        assert n == 4
        assert _roi_bounds(imp) == (2, 2, 10, 10)

    # Legacy mode returns immediately after the first traceEdge (`Wand.java:153`),
    # tracing the inner hole instead of the outer ring.
    n_leg = IJ.do_wand(imp, 3, 7, 0.0, "Legacy")
    assert n_leg == 4
    assert _roi_bounds(imp) == (5, 5, 4, 4)


def test_clicking_left_of_hole_with_inner_island_still_traces_outer_ring():
    # Outer ring x=1..14, y=1..14; hole x=4..11, y=4..11; inner island x=7..8, y=7..8.
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[1:15, 1:15] = 255
    arr[4:12, 4:12] = 0
    arr[7:9, 7:9] = 255
    imp = ImagePlus.from_array("ring_island", arr)

    # Click on the very left column of the outer ring (x=1, y=7):
    # Exercises both hole skip and wrong-particle (`xmin <= seed_x` / `_polygon_contains`) retry!
    n = IJ.do_wand(imp, 1, 7, 0.0, "4-connected")
    assert n == 4
    assert _roi_bounds(imp) == (1, 1, 14, 14)


# -- IJ.do_wand overload dispatch ----------------------------------------------

def test_ij_do_wand_overloads_and_none_image():
    # With no current image, `IJ.do_wand(x, y)` returns 0 without crashing.
    WindowManager.set_current_image(None)
    assert IJ.do_wand(3, 3) == 0
    assert IJ.do_wand(None, 3, 3, 0.0, "4-connected") == 0

    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[3:8, 4:10] = 180
    imp = ImagePlus.from_array("overloads", arr)
    WindowManager.set_current_image(imp)

    # 2-arg overload: IJ.do_wand(x, y)
    n2 = IJ.do_wand(6, 5)
    assert n2 == 4
    assert _roi_bounds(imp) == (4, 3, 6, 5)

    # 4-arg overload: IJ.do_wand(x, y, tol, mode)
    imp.delete_roi()
    n4 = IJ.do_wand(6, 5, 0.0, "8-connected")
    assert n4 == 4
    assert _roi_bounds(imp) == (4, 3, 6, 5)

    # 5-arg overload: IJ.do_wand(imp, x, y, tol, mode)
    imp.delete_roi()
    n5 = IJ.do_wand(imp, 6, 5, 0.0, "4-connected")
    assert n5 == 4
    assert _roi_bounds(imp) == (4, 3, 6, 5)


# -- backward compatibility & edge cases ---------------------------------------

def test_legacy_four_arg_threshold_overload_unambiguous_when_upper_matches_mode_flag():
    # Existing callers (`selection.py`, `particle_analyzer.py`) call `auto_outline(x, y, lower, upper)`
    # where `upper` may equal 1, 4, or 8 — must stay thresholded and never collide with mode flags.
    arr = np.zeros((10, 10), dtype=np.uint8)
    arr[2:6, 2:6] = 4
    w = Wand(arr)
    w.auto_outline(3, 3, 0, 4)
    assert w.npoints == 4
    assert (min(w.xpoints[:w.npoints]), max(w.xpoints[:w.npoints])) == (0, 10)

    w2 = Wand(arr)
    w2.auto_outline(3, 3, 4, 4)
    assert w2.npoints == 4
    assert (min(w2.xpoints[:w2.npoints]), max(w2.xpoints[:w2.npoints])) == (2, 6)


def test_legacy_is_line_when_region_touches_right_edge_no_zero_division():
    # When region touches right edge, `x` reaches `width` and `isLine`'s window has `area == 0`.
    # Java `(double)0 / 0 < 0.25` is `NaN < 0.25 == false` without raising.
    arr = np.zeros((10, 10), dtype=np.uint8)
    arr[2:8, 6:10] = 255
    imp = ImagePlus.from_array("right_edge", arr)

    n = IJ.do_wand(imp, 8, 5, 0.0, "Legacy")
    assert n == 4
    assert _roi_bounds(imp) == (6, 2, 4, 6)


def test_wand_all_points_flag():
    arr = np.zeros((10, 10), dtype=np.uint8)
    arr[2:5, 2:5] = 255
    Wand.set_all_points(True)
    assert Wand.all_points() is True
    w = Wand(arr)
    w.auto_outline_mode(3, 3, 0.0, FOUR_CONNECTED)
    # 3x3 square has perimeter 12 -> 12 vertices when allPoints is True (vs 4 corners when False).
    assert w.npoints == 12
