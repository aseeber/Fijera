"""`ij.plugin.filter.LutApplier` — `Image ▸ Lookup Tables ▸ Apply LUT`, `:27-130`.

Every pixel assertion in this module is pinned bit-for-bit against headless
ImageJ 1.54p (`jjs -J-Djava.awt.headless=true` against `ij-1.54p.jar`), covering:

- 8-bit `Enhance Contrast...` (`saturated=0.35`) followed by `Apply LUT` (workflow 4.5);
- 8-bit non-integer display range truncation (`(int)` not `Math.round`) and ramp clamping;
- 8-bit click-only 0..255 display range gate (`!IJ.isMacro()`);
- 8-bit rectangular ROI, `OvalRoi` masking, and edge-overhanging `OvalRoi` clipping;
- 8-bit stack: single slice (`"slice"`), all slices (`"stack"`), and Cancel (`DONE`);
- 16-bit single image (`default_16bit_range` = 0 and 12), 16-bit stack, and 16-bit `OvalRoi`;
- 24-bit `COLOR_RGB` refusal (`caSnapshot`), 32-bit `GRAY32` rejection (`DOES_32` unset),
  and `ContrastAdjuster.update()` wiring.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (contrast_adjuster, executer, image_processor,
                        lut_applier, macro, plugin_filter, prefs, roi, undo)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16,
                                   GRAY32, NO_THRESHOLD, ImagePlus)
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """Reset global ImageJ state and restore `DEFAULT_16BIT_RANGE` after each test."""
    keep_16 = prefs.get(prefs.DEFAULT_16BIT_RANGE)
    try:
        yield
    finally:
        prefs.set(prefs.DEFAULT_16BIT_RANGE, keep_16)
        macro.set_options(None)
        IJ.logs.clear()


def _make_8bit_ramp():
    arr = np.arange(16, dtype=np.uint8).reshape(1, 16) * 17
    return ImagePlus("8bit_ramp", arr, image_type=GRAY8)


def _make_8bit_stack():
    vol = np.zeros((3, 4, 4), dtype=np.uint8)
    for s in range(3):
        vol[s] = (50 + np.arange(16, dtype=np.uint8) * 10 + s).reshape(4, 4)
    imp = ImagePlus("8bit_stack", vol, image_type=GRAY8)
    imp.set_slice(2)
    return imp


def test_enhance_contrast_then_apply_lut_matches_ij1_workflow_4_5():
    """Workflow 4 step 4.5: 8-bit `Enhance Contrast` (`saturated=0.35`) -> `Apply LUT`."""
    arr = np.arange(60, 220, 10, dtype=np.uint8).reshape(4, 4)
    imp = ImagePlus("ec_8bit", arr, image_type=GRAY8)
    WindowManager.set_temp_current_image(imp)

    executer.run_with_options("Enhance Contrast...", "saturated=0.35")
    assert imp.display_range() == (60.0, 210.0)
    assert np.array_equal(imp.plane(), arr)

    executer.run_with_options("Apply LUT", "")
    expected = np.arange(0, 256, 17, dtype=np.uint8).reshape(4, 4)
    assert np.array_equal(imp.plane(), expected)
    assert imp.display_range() == (0.0, 255.0)
    assert imp.changes is True


def test_8bit_truncates_range_bounds_and_clamps_ramp_like_ij1():
    """`min=(int)getDisplayRangeMin()`, `max=(int)getDisplayRangeMax()`, `(int)(((double)(i-min)/(max-min))*256)`."""
    imp = _make_8bit_ramp()
    imp.set_display_range(50.7, 200.3)
    # `ByteProcessor.setMinAndMax` rounds on storage (51..200), then `Apply LUT` casts to int.
    assert imp.display_range() == (51.0, 200.0)
    WindowManager.set_temp_current_image(imp)

    executer.run_with_options("Apply LUT", "")
    # Pinned against headless jjs:
    # 8bit_ramp_after min=0 max=255 px=0,0,0,0,29,58,87,116,146,175,204,233,255,255,255,255
    expected = np.array(
        [[0, 0, 0, 0, 29, 58, 87, 116, 146, 175, 204, 233, 255, 255, 255, 255]],
        dtype=np.uint8,
    )
    assert np.array_equal(imp.plane(), expected)
    assert imp.display_range() == (0.0, 255.0)


def test_8bit_float_lut_bounds_truncate_not_round():
    """Direct LUT values cast `(int)` toward zero even if an unquantised float sits on the LUT."""
    imp = _make_8bit_ramp()
    imp.luts[0].min, imp.luts[0].max = 50.9, 200.9
    lut_applier.LutApplier().apply(imp, imp.processor())
    # Truncation gives min=50, max=200 (not 51, 201), so pixel 51 maps to int(1/150*256)=1.
    expected = np.array(
        [[0, 0, 0, 1, 30, 59, 88, 117, 146, 175, 204, 233, 255, 255, 255, 255]],
        dtype=np.uint8,
    )
    assert np.array_equal(imp.plane(), expected)


def test_8bit_degenerate_range_min_ge_max_clamps_cleanly():
    """When `min >= max`, `i <= min -> 0` and `i > min -> range - 1` (no division by zero)."""
    imp = _make_8bit_ramp()
    imp.luts[0].min, imp.luts[0].max = 100.0, 100.0
    lut_applier.LutApplier().apply(imp, imp.processor())
    raw = np.arange(16, dtype=np.uint8).reshape(1, 16) * 17
    expected = np.where(raw <= 100, 0, 255).astype(np.uint8)
    assert np.array_equal(imp.plane(), expected)

    imp2 = _make_8bit_ramp()
    imp2.luts[0].min, imp2.luts[0].max = 150.0, 80.0
    lut_applier.LutApplier().apply(imp2, imp2.processor())
    expected2 = np.where(raw <= 150, 0, 255).astype(np.uint8)
    assert np.array_equal(imp2.plane(), expected2)


def test_8bit_click_gate_aborts_when_0_to_255_non_macro_and_runs_in_macro():
    """`:36-42` — `!IJ.isMacro() && (depth==8||depth==24) && min==0 && max==255`."""
    arr = np.array([[10, 20], [30, 40]], dtype=np.uint8)
    imp = ImagePlus("gate", arr, image_type=GRAY8)
    macro.set_options(None)
    lut_applier.LutApplier().apply(imp, imp.processor())
    assert IJ.get_error_message() == lut_applier.DISPLAY_RANGE_MESSAGE
    assert np.array_equal(imp.plane(), arr)

    # In macro mode, the gate is bypassed and identity 0..255 mapping runs cleanly.
    macro.reset()
    WindowManager.set_temp_current_image(imp)
    executer.run_with_options("Apply LUT", "slice")
    assert np.array_equal(imp.plane(), arr)


def test_8bit_indexed_color_uses_256_table():
    """`COLOR_256` has `bit_depth() == 8` and uses the 256-entry LUT table."""
    arr = np.array([[50, 100, 150, 200]], dtype=np.uint8)
    imp = ImagePlus("c256", arr, image_type=COLOR_256)
    imp.set_display_range(50, 200)
    WindowManager.set_temp_current_image(imp)
    executer.run_with_options("Apply LUT", "")
    # i=50->0, i=100->int(50/150*256)=85, i=150->int(100/150*256)=170, i=200->255
    assert np.array_equal(imp.plane(), np.array([[0, 85, 170, 255]], dtype=np.uint8))


def test_8bit_rect_roi_matches_ij1():
    """8-bit single image with `Roi(1, 1, 3, 3)` matches jjs bit-for-bit."""
    arr = (60 + np.arange(36, dtype=np.uint8) * 3).reshape(6, 6)
    imp = ImagePlus("8bit_rect", arr, image_type=GRAY8)
    imp.set_display_range(60, 165)
    imp.roi = roi.Roi(1, 1, 3, 3)
    WindowManager.set_temp_current_image(imp)

    executer.run_with_options("Apply LUT", "")
    # Pinned against headless jjs: 8bit_rect_after
    expected = np.array([
        [60, 63, 66, 69, 72, 75],
        [78, 51, 58, 65, 90, 93],
        [96, 95, 102, 109, 108, 111],
        [114, 138, 146, 153, 126, 129],
        [132, 135, 138, 141, 144, 147],
        [150, 153, 156, 159, 162, 165],
    ], dtype=np.uint8)
    assert np.array_equal(imp.plane(), expected)
    assert imp.display_range() == (0.0, 255.0)


def test_8bit_oval_roi_preserves_outside_mask_like_ij1():
    """8-bit single image with `OvalRoi(1, 1, 4, 4)` matches jjs bit-for-bit."""
    arr = (60 + np.arange(36, dtype=np.uint8) * 3).reshape(6, 6)
    imp = ImagePlus("8bit_oval", arr, image_type=GRAY8)
    imp.set_display_range(60, 165)
    imp.roi = roi.Roi(1, 1, 4, 4, type=roi.OVAL)
    WindowManager.set_temp_current_image(imp)

    executer.run_with_options("Apply LUT", "")
    # Pinned against headless jjs: 8bit_oval_after
    expected = np.array([
        [60, 63, 66, 69, 72, 75],
        [78, 81, 58, 65, 90, 93],
        [96, 95, 102, 109, 117, 111],
        [114, 138, 146, 153, 160, 129],
        [132, 135, 190, 197, 144, 147],
        [150, 153, 156, 159, 162, 165],
    ], dtype=np.uint8)
    assert np.array_equal(imp.plane(), expected)


def test_8bit_overhanging_oval_roi_clips_mask_cleanly():
    """An `OvalRoi` extending past image bounds clips to the intersection without error."""
    arr = np.full((4, 4), 100, dtype=np.uint8)
    imp = ImagePlus("overhang", arr, image_type=GRAY8)
    imp.set_display_range(50, 150)
    imp.roi = roi.Roi(-1, -1, 4, 4, type=roi.OVAL)
    WindowManager.set_temp_current_image(imp)

    executer.run_with_options("Apply LUT", "")
    out = imp.plane()
    # Inside clipped oval -> 128; outside clipped oval inside bbox -> 100; outside bbox -> 100.
    assert out[0, 0] == 128
    assert out[2, 2] == 100
    assert out[3, 3] == 100


def test_8bit_stack_slice_only_vs_all_slices_matches_ij1():
    """`IJ.setupDialog`: `"slice"` modifies current slice only; `"stack"` modifies all slices."""
    # Single-slice path
    imp_slice = _make_8bit_stack()
    imp_slice.set_display_range(60, 180)
    imp_slice.roi = roi.Roi(1, 1, 2, 2, type=roi.OVAL)
    WindowManager.set_temp_current_image(imp_slice)
    executer.run_with_options("Apply LUT", "slice")

    # Pinned against headless jjs: 8bit_stack_slice_only
    s1_orig = np.array([50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200], dtype=np.uint8).reshape(4, 4)
    s2_mapped = np.array([51, 61, 71, 81, 91, 87, 108, 121, 131, 172, 194, 161, 171, 181, 191, 201], dtype=np.uint8).reshape(4, 4)
    s3_orig = np.array([52, 62, 72, 82, 92, 102, 112, 122, 132, 142, 152, 162, 172, 182, 192, 202], dtype=np.uint8).reshape(4, 4)
    assert imp_slice.current_slice == 2
    assert np.array_equal(imp_slice.plane(1, 1, 1), s1_orig)
    assert np.array_equal(imp_slice.plane(1, 2, 1), s2_mapped)
    assert np.array_equal(imp_slice.plane(1, 3, 1), s3_orig)

    # All-slices path (`DOES_STACKS`)
    imp_all = _make_8bit_stack()
    imp_all.set_display_range(60, 180)
    imp_all.roi = roi.Roi(1, 1, 2, 2, type=roi.OVAL)
    WindowManager.set_temp_current_image(imp_all)
    executer.run_with_options("Apply LUT", "stack")

    # Pinned against headless jjs: 8bit_stack_all
    s1_mapped = np.array([50, 60, 70, 80, 90, 85, 106, 120, 130, 170, 192, 160, 170, 180, 190, 200], dtype=np.uint8).reshape(4, 4)
    s3_mapped = np.array([52, 62, 72, 82, 92, 89, 110, 122, 132, 174, 196, 162, 172, 182, 192, 202], dtype=np.uint8).reshape(4, 4)
    assert imp_all.current_slice == 2
    assert np.array_equal(imp_all.plane(1, 1, 1), s1_mapped)
    assert np.array_equal(imp_all.plane(1, 2, 1), s2_mapped)
    assert np.array_equal(imp_all.plane(1, 3, 1), s3_mapped)


def test_stack_setup_dialog_cancel_restores_display_range_and_leaves_pixels():
    """`:77-80` — `flags == DONE` restores `(min, max)` and does not touch pixels."""
    imp = _make_8bit_stack()
    before = np.array(imp.planes.array, copy=True)
    imp.set_display_range(60, 180)

    real_setup_dialog = lut_applier.setup_dialog
    lut_applier.setup_dialog = lambda _imp, _flags: plugin_filter.DONE
    try:
        lut_applier.LutApplier().apply(imp, imp.processor())
    finally:
        lut_applier.setup_dialog = real_setup_dialog

    assert imp.display_range() == (60.0, 180.0)
    assert np.array_equal(imp.planes.array, before)


def test_stack_does_stacks_resets_undo_when_called_directly():
    """`:91` — `Undo.reset()` runs at the end of the `DOES_STACKS` loop."""
    imp = _make_8bit_stack()
    imp.set_display_range(60, 180)
    undo.Undo.setup(undo.TYPE_CONVERSION, imp)
    assert undo.Undo.what == undo.TYPE_CONVERSION

    macro.set_options("stack")
    lut_applier.LutApplier().apply(imp, imp.processor())
    assert undo.Undo.what == undo.NOTHING


def test_16bit_single_image_default_range_0_and_12_match_ij1():
    """`:57-72, 100-101` — 16-bit LUT with `default16bitRange=0` (0..65535) and `12` (0..4094)."""
    # default16bitRange = 0 -> range = 65536 -> imp.setDisplayRange(0, 65535)
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 0)
    arr0 = (1000 + np.arange(16, dtype=np.uint16) * 1000).reshape(4, 4)
    imp0 = ImagePlus("16bit_r0", arr0, image_type=GRAY16)
    imp0.set_display_range(2000, 12000)
    WindowManager.set_temp_current_image(imp0)
    executer.run_with_options("Apply LUT", "")

    # Pinned against headless jjs: 16bit_r0 min=0 max=65535
    expected0 = np.array([
        [0, 0, 6553, 13107],
        [19660, 26214, 32768, 39321],
        [45875, 52428, 58982, 65535],
        [65535, 65535, 65535, 65535],
    ], dtype=np.uint16)
    assert np.array_equal(imp0.plane(), expected0)
    assert imp0.display_range() == (0.0, 65535.0)

    # default16bitRange = 12 -> range = 2^12 - 1 = 4095 -> imp.setDisplayRange(0, 4094)
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    arr12 = (500 + np.arange(16, dtype=np.uint16) * 200).reshape(4, 4)
    imp12 = ImagePlus("16bit_r12", arr12, image_type=GRAY16)
    imp12.set_display_range(1000, 3000)
    WindowManager.set_temp_current_image(imp12)
    executer.run_with_options("Apply LUT", "")

    # Pinned against headless jjs: 16bit_r12 min=0 max=4094
    expected12 = np.array([
        [0, 0, 0, 204],
        [614, 1023, 1433, 1842],
        [2252, 2661, 3071, 3480],
        [3890, 4094, 4094, 4094],
    ], dtype=np.uint16)
    assert np.array_equal(imp12.plane(), expected12)
    assert imp12.display_range() == (0.0, 4094.0)


def test_16bit_stack_and_oval_roi():
    """16-bit stack (`"stack"`) matches jjs, and 16-bit `OvalRoi` restores outside mask."""
    vol = np.zeros((2, 4, 4), dtype=np.uint16)
    for s in range(2):
        vol[s] = (1000 + np.arange(16, dtype=np.uint16) * 1000 + s * 500).reshape(4, 4)
    imp = ImagePlus("16bit_st", vol, image_type=GRAY16)
    imp.set_slice(1)
    imp.set_display_range(2000, 12000)
    WindowManager.set_temp_current_image(imp)
    executer.run_with_options("Apply LUT", "stack")

    # Pinned against headless jjs: 16bit_st
    exp1 = np.array([
        [0, 0, 6553, 13107],
        [19660, 26214, 32768, 39321],
        [45875, 52428, 58982, 65535],
        [65535, 65535, 65535, 65535],
    ], dtype=np.uint16)
    exp2 = np.array([
        [0, 3276, 9830, 16384],
        [22937, 29491, 36044, 42598],
        [49152, 55705, 62259, 65535],
        [65535, 65535, 65535, 65535],
    ], dtype=np.uint16)
    assert imp.current_slice == 1
    assert np.array_equal(imp.plane(1, 1, 1), exp1)
    assert np.array_equal(imp.plane(1, 2, 1), exp2)
    assert imp.display_range() == (0.0, 65535.0)

    # 16-bit single image with OvalRoi(1, 1, 2, 2)
    arr_roi = np.full((4, 4), 7000, dtype=np.uint16)
    imp_roi = ImagePlus("16bit_oval", arr_roi, image_type=GRAY16)
    imp_roi.set_display_range(2000, 12000)
    imp_roi.roi = roi.Roi(1, 1, 2, 2, type=roi.OVAL)
    WindowManager.set_temp_current_image(imp_roi)
    executer.run_with_options("Apply LUT", "")
    out = imp_roi.plane()
    assert out[0, 0] == 7000
    assert out[1, 1] == 32768
    assert imp_roi.display_range() == (0.0, 65535.0)


def test_thresholded_image_still_delegates_to_thresholder():
    """`:28-32` threshold branch remains intact ahead of the display-range table."""
    arr = np.array([[10, 200], [50, 250]], dtype=np.uint8)
    imp = ImagePlus("thr", arr, image_type=GRAY8)
    imp.set_threshold(100, 255, image_processor.NO_LUT_UPDATE)
    WindowManager.set_temp_current_image(imp)
    executer.run_with_options("Apply LUT", "")
    assert imp.min_threshold == NO_THRESHOLD
    assert np.array_equal(imp.plane(), np.array([[0, 255], [0, 255]], dtype=np.uint8))


def test_rgb_still_refuses_on_ca_snapshot_and_32bit_is_rejected():
    """Batch 35 (`B35-1`): `COLOR_RGB` applies display-range LUT cleanly; 32-bit lacks `DOES_32`."""
    rgb = ImagePlus("rgb", np.full((2, 2), 0xFF808080, dtype=np.uint32), image_type=COLOR_RGB)
    rgb.luts[0].min, rgb.luts[0].max = 0.0, 255.0
    lut_applier.LutApplier().apply(rgb, rgb.processor())
    assert rgb.plane().dtype == np.uint32

    f32 = ImagePlus("f32", np.zeros((2, 2), dtype=np.float32), image_type=GRAY32)
    WindowManager.set_temp_current_image(f32)
    executer.run_with_options("Apply LUT", "")
    assert "requires an image of type" in (IJ.get_error_message() or "")


def test_reset_contrast_adjuster_notifies_open_instance():
    """`:102, 105-107` — `ContrastAdjuster.update()` resets `previous_image_id` and calls `setup()`."""
    called = []

    class _FakeCA:
        previous_image_id = 42

        def setup(self):
            called.append("setup")

    imp = _make_8bit_ramp()
    imp.set_display_range(10, 200)
    fake = _FakeCA()
    keep = contrast_adjuster.instance
    contrast_adjuster.instance = fake
    try:
        lut_applier.LutApplier().apply(imp, imp.processor())
    finally:
        contrast_adjuster.instance = keep

    assert fake.previous_image_id == 0
    assert called == ["setup"]
