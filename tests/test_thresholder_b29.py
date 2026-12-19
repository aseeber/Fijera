"""Tests for B29-4: the 8 transcribed `Thresholder` arms."""
from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    auto_thresholder,
    composite_image,
    executer,
    generic_dialog as gd_module,
    image_plus,
    lut,
    macro,
    prefs,
    thresholder,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    NO_THRESHOLD,
    ImagePlus,
)
from pyfiji.ij1.image_processor import NO_LUT_UPDATE, RED_LUT, Plane
from pyfiji.ij1.thresholder import Thresholder
from pyfiji.ij1.window_manager import WindowManager

STATICS = (
    "_static_method",
    "_static_background",
    "_static_use_local",
    "_static_list_thresholds",
    "_static_create_stack",
)


def _bimodal_u8(low=20, high=220, height=16, width=16):
    arr = np.full((height, width), low, dtype=np.uint8)
    arr[: height // 2, : width // 2] = high
    return arr


@pytest.fixture(autouse=True)
def _clean_state():
    saved_statics = {name: getattr(thresholder, name) for name in STATICS}
    saved_show = image_plus.show_listener
    saved_gd_show = gd_module.GenericDialog.show_dialog
    WindowManager.reset()
    IJ.logs.clear()
    IJ.progress.clear()
    macro.reset()
    prefs.reset()
    yield
    image_plus.show_listener = saved_show
    gd_module.GenericDialog.show_dialog = saved_gd_show
    WindowManager.reset()
    IJ.logs.clear()
    IJ.progress.clear()
    macro.reset()
    prefs.reset()
    for name, value in saved_statics.items():
        setattr(thresholder, name, value)


# ---------------------------------------------------------------------------
# 1. Create new stack (convert_stack :128-134, :140-143)
# ---------------------------------------------------------------------------

def test_create_new_stack_macro_mode_leaves_original_and_creates_mask_stack():
    s1 = _bimodal_u8(low=20, high=200)
    s2 = _bimodal_u8(low=30, high=210)
    vol = np.stack([s1, s2], axis=0)
    imp = ImagePlus("cells.tif", vol.copy())
    imp.set_threshold(100, 255, NO_LUT_UPDATE)
    imp.set_slice(2)
    WindowManager.set_current_image(imp)

    macro.batch_mode = True
    prefs.set_black_background(True)
    executer.run_with_options(
        "Convert to Mask",
        "method=Default background=Default black create",
    )

    # Original image is untouched.
    assert np.array_equal(imp.planes.array.reshape(2, 16, 16), vol)
    assert imp.title == "cells.tif"
    assert imp.current_slice == 2

    # New MASK_ stack is the current batch image with masked pixels and restored slice.
    out = WindowManager.current_image
    assert out is not imp
    assert out.title == "MASK_cells.tif"
    assert out.current_slice == 2
    assert out.bit_depth() == 8
    assert set(np.unique(out.planes.array)) == {0, 255}
    assert np.array_equal(out.planes.array.reshape(2, 16, 16) == 255, vol >= 100)
    assert prefs.black_background() is True


def test_create_new_stack_with_calculate_and_isolated_show_listener():
    s1 = np.full((16, 16), 20, dtype=np.uint8)
    s1[:8, :8] = 80
    s2 = np.full((16, 16), 150, dtype=np.uint8)
    s2[:8, :8] = 240
    imp = ImagePlus("two_ranges.tif", np.stack([s1, s2], axis=0))
    imp.set_slice(2)

    shown = []

    def fake_show(target):
        # :141 sets slice 1 right before :142 imp.show().
        shown.append((target.title, target.current_slice, target))
        return object()

    image_plus.show_listener = fake_show

    def fake_dialog(self):
        # Method, Background, use_local, one_slice, black_bg, list_thresholds, create_stack
        self.choice[0].selected = 0
        self.choice[1].selected = 0
        for cb, val in zip(self.checkbox, (True, False, True, False, True), strict=False):
            cb.state = val
        self.was_canceled = False

    gd_module.GenericDialog.show_dialog = fake_dialog

    Thresholder().convert_stack(imp)

    assert len(shown) == 1
    title, slice_at_show, out = shown[0]
    assert title == "MASK_two_ranges.tif"
    assert slice_at_show == 1
    assert out.current_slice == 2
    assert np.array_equal(out.planes.array[0, 0, 0] == 255, s1 >= 45)
    assert np.array_equal(out.planes.array[0, 1, 0] == 255, s2 >= 195)
    # Original remains grayscale.
    assert set(np.unique(imp.planes.array)) == {20, 80, 150, 240}


# ---------------------------------------------------------------------------
# 2. 16-bit & 32-bit apply_short_or_float_threshold auto + composite postlude
# ---------------------------------------------------------------------------

def test_apply_short_or_float_threshold_auto_16bit():
    arr = np.full((2, 16, 16), 1000, dtype=np.uint16)
    arr[:, :8, :8] = 50000
    imp = ImagePlus("u16.tif", arr)
    assert imp.min_threshold == NO_THRESHOLD

    prefs.set_black_background(False)
    Thresholder().apply_short_or_float_threshold(imp)

    assert not imp.locked
    assert imp.bit_depth() == 8
    assert imp.min_threshold == 255.0 and imp.max_threshold == 255.0
    assert np.array_equal(imp.luts[0].palette, lut.inverting().palette)
    expected = np.zeros((2, 16, 16), dtype=np.uint8)
    expected[:, :8, :8] = 255
    assert np.array_equal(imp.planes.array.reshape(2, 16, 16), expected)


def test_apply_short_or_float_threshold_auto_32bit():
    arr = np.full((2, 16, 16), -5.0, dtype=np.float32)
    arr[:, :8, :8] = 15.0
    imp = ImagePlus("f32.tif", arr)
    assert imp.min_threshold == NO_THRESHOLD

    prefs.set_black_background(True)
    Thresholder().apply_short_or_float_threshold(imp)

    assert not imp.locked
    assert imp.bit_depth() == 8
    assert np.array_equal(imp.luts[0].palette, lut.grayscale().palette)
    expected = np.zeros((2, 16, 16), dtype=np.uint8)
    expected[:, :8, :8] = 255
    assert np.array_equal(imp.planes.array.reshape(2, 16, 16), expected)


def test_apply_short_or_float_threshold_composite_postlude():
    vol = np.full((1, 2, 2, 8, 8), 100, dtype=np.uint16)
    vol[:, :, 0, :4, :4] = 4000
    vol[:, :, 1, 4:, 4:] = 5000
    imp = ImagePlus("comp16.tif", vol, image_type=GRAY16)
    composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.set_threshold(2000, 6000, NO_LUT_UPDATE)

    repaints = []
    imp.repaint_listener = lambda target: repaints.append(target)

    Thresholder().apply_short_or_float_threshold(imp)

    assert not imp.locked
    assert imp.bit_depth() == 8
    assert imp.display_mode == composite_image.GRAYSCALE
    assert len(imp.luts) == 2
    for ch_lut in imp.luts:
        assert (ch_lut.min, ch_lut.max) == (0.0, 255.0)
    assert imp.min_threshold == 255.0 and imp.max_threshold == 255.0
    assert len(repaints) >= 1


# ---------------------------------------------------------------------------
# 3. convert_stack_to_binary (:333-397)
# ---------------------------------------------------------------------------

def test_convert_stack_to_binary_per_slice_isodata2_and_list_thresholds():
    s1 = np.full((16, 16), 10, dtype=np.uint8)
    s1[:8, :8] = 80
    s2 = np.full((16, 16), 160, dtype=np.uint8)
    s2[:8, :8] = 240
    imp = ImagePlus("per_slice.tif", np.stack([s1, s2], axis=0))

    th = Thresholder()
    th.method = "Default"
    th.background = "Default"
    th.list_thresholds = True
    prefs.set_black_background(True)
    th.convert_stack_to_binary(imp)

    assert imp.min_threshold == 255.0 and imp.max_threshold == 255.0
    assert np.array_equal(imp.planes.array.reshape(2, 16, 16)[0] == 255, s1 >= 45)
    assert np.array_equal(imp.planes.array.reshape(2, 16, 16)[1] == 255, s2 >= 200)
    assert IJ.logs == [
        "Thresholding method: Default",
        "  1: 45-255",
        "  2: 200-255",
    ]


def test_convert_stack_to_binary_named_method_dark_vs_light_and_32bit_logging():
    s1 = np.full((16, 16), 1.0, dtype=np.float32)
    s1[:8, :8] = 5.0
    s2 = np.full((16, 16), 10.0, dtype=np.float32)
    s2[:8, :8] = 20.0
    imp = ImagePlus("f32_stack.tif", np.stack([s1, s2], axis=0))

    th = Thresholder()
    th.method = "Otsu"
    th.background = "Dark"
    th.list_thresholds = True
    th.convert_stack_to_binary(imp)

    assert imp.bit_depth() == 8
    assert IJ.logs[0] == "Thresholding method: Otsu"
    assert IJ.logs[1].startswith("  1: ") and "." in IJ.logs[1]
    assert IJ.logs[2].startswith("  2: ") and "." in IJ.logs[2]
    # Bright objects selected as foreground (255) when background is Dark.
    out = imp.planes.array.reshape(2, 16, 16)
    assert np.all(out[0, :8, :8] == 255) and np.all(out[0, 8:, 8:] == 0)
    assert np.all(out[1, :8, :8] == 255) and np.all(out[1, 8:, 8:] == 0)

    # Light background inverts the foreground/background choice (3+ bins so Otsu runs).
    light_plane = np.full((16, 16), 20, dtype=np.uint8)
    light_plane[:, 8:] = 30
    light_plane[:8, :8] = 210
    light_plane[:4, :4] = 220
    imp_light = ImagePlus("light.tif", light_plane[None, ...].repeat(2, axis=0))
    th_light = Thresholder()
    th_light.method = "Otsu"
    th_light.background = "Light"
    th_light.convert_stack_to_binary(imp_light)
    out_light = imp_light.planes.array.reshape(2, 16, 16)
    assert np.all(out_light[:, :8, :8] == 0) and np.all(out_light[:, 8:, 8:] == 255)


def test_convert_stack_to_binary_composite_sets_grayscale_and_resets_ranges():
    vol = np.full((1, 2, 2, 8, 8), 20, dtype=np.uint8)
    vol[:, :, 0, :4, :4] = 200
    vol[:, :, 1, 4:, 4:] = 220
    imp = ImagePlus("comp8.tif", vol, image_type=GRAY8)
    composite_image.wrap(imp, composite_image.COMPOSITE)

    repaints = []
    imp.repaint_listener = lambda target: repaints.append(target)

    th = Thresholder()
    th.method = "Default"
    th.background = "Default"
    th.convert_stack_to_binary(imp)

    assert imp.display_mode == composite_image.GRAYSCALE
    for ch_lut in imp.luts:
        assert (ch_lut.min, ch_lut.max) == (0.0, 255.0)
    assert len(repaints) >= 1


# ---------------------------------------------------------------------------
# 4. convert_to_byte (:399-415)
# ---------------------------------------------------------------------------

def test_convert_to_byte_rescales_with_0_255_and_preserves_labels_and_slice():
    s1 = np.array([[0, 128], [255, 500]], dtype=np.uint16)
    s2 = np.array([[10, 260], [300, 42]], dtype=np.uint16)
    imp = ImagePlus("short_stack.tif", np.stack([s1, s2], axis=0))
    imp.set_slice_label("first", 1)
    imp.set_slice_label("second", 2)
    imp.set_slice(2)

    Thresholder().convert_to_byte(imp)

    assert imp.bit_depth() == 8
    assert imp.current_slice == 2
    assert imp.slice_label(1) == "first"
    assert imp.slice_label(2) == "second"
    assert np.array_equal(imp.planes.array.reshape(2, 2, 2)[0], np.array([[0, 128], [255, 255]], np.uint8))
    assert np.array_equal(imp.planes.array.reshape(2, 2, 2)[1], np.array([[10, 255], [255, 42]], np.uint8))


def test_convert_to_byte_float_and_rgb():
    f_arr = np.array([[[-5.0, 0.0], [127.4, 300.0]]], dtype=np.float32)
    imp_f = ImagePlus("f.tif", f_arr)
    Thresholder().convert_to_byte(imp_f)
    assert imp_f.bit_depth() == 8
    assert np.array_equal(imp_f.plane(), np.array([[0, 0], [127, 255]], np.uint8))

    rgb = np.array([[[0xFF030609, 0xFF64C8FA], [0xFF000000, 0xFFFFFFFF]]], dtype=np.uint32)
    imp_rgb = ImagePlus("rgb.tif", rgb, image_type=COLOR_RGB)
    Thresholder().convert_to_byte(imp_rgb)
    assert imp_rgb.bit_depth() == 8
    assert np.array_equal(imp_rgb.plane(), np.array([[6, 183], [0, 255]], np.uint8))


# ---------------------------------------------------------------------------
# 5. create_mask (:423-430)
# ---------------------------------------------------------------------------

def test_create_mask_8bit_16bit_32bit_and_guards():
    arr8 = np.arange(16, dtype=np.uint8).reshape(4, 4)
    imp8 = ImagePlus.from_array("b", arr8)
    imp8.set_threshold(5.9, 12.1, NO_LUT_UPDATE)
    mask8 = Thresholder.create_mask(imp8)
    assert isinstance(mask8, Plane)
    assert mask8.image_type == GRAY8
    assert np.array_equal(mask8.pixels, np.where((arr8 >= 5) & (arr8 <= 12), 255, 0))

    arr16 = np.array([[500, 1000], [2000, 4000]], dtype=np.uint16)
    imp16 = ImagePlus.from_array("s", arr16)
    imp16.set_threshold(1000, 2500, NO_LUT_UPDATE)
    mask16 = Thresholder.create_mask(imp16)
    assert np.array_equal(mask16.pixels, np.array([[0, 255], [255, 0]], np.uint8))

    arr32 = np.array([[0.1, 0.25], [0.75, 0.9]], dtype=np.float32)
    imp32 = ImagePlus.from_array("f", arr32)
    imp32.set_threshold(0.25, 0.75, NO_LUT_UPDATE)
    mask32 = Thresholder.create_mask(imp32)
    assert np.array_equal(mask32.pixels, np.array([[0, 255], [255, 0]], np.uint8))

    imp_unthresh = ImagePlus.from_array("u", arr8)
    with pytest.raises(ValueError, match="Image must be thresholded"):
        Thresholder.create_mask(imp_unthresh)

    imp_rgb = ImagePlus("rgb", np.zeros((2, 2), np.uint32), image_type=COLOR_RGB)
    with pytest.raises(ValueError, match="Non-RGB image requires"):
        Thresholder.create_mask(imp_rgb)


# ---------------------------------------------------------------------------
# 6. auto_threshold_of (:432-437)
# ---------------------------------------------------------------------------

def test_auto_threshold_of_8bit_16bit_32bit_and_rgb():
    th = Thresholder()
    # 8-bit: bright spots (200) on dark background (20), more dark pixels than bright -> upper half.
    arr8 = np.full((16, 16), 20, dtype=np.uint8)
    arr8[:4, :4] = 200
    th.auto_threshold_of(Plane(arr8, GRAY8))
    assert th.min_threshold == 110.0 and th.max_threshold == 255.0

    # Inverted background vs foreground (mostly 200, small 20) -> lower half.
    arr8_inv = np.full((16, 16), 200, dtype=np.uint8)
    arr8_inv[:4, :4] = 20
    th.auto_threshold_of(Plane(arr8_inv, GRAY8))
    assert th.min_threshold == 0.0 and th.max_threshold == 110.0

    # 16-bit Plane scales back into 0..65535 / display range.
    arr16 = np.full((16, 16), 1000, dtype=np.uint16)
    arr16[:4, :4] = 50000
    th.auto_threshold_of(Plane(arr16, GRAY16))
    assert 1000.0 < th.min_threshold < 50000.0
    assert th.max_threshold == 65535.0

    # 32-bit Plane scales upper to max(dmax, 1e30).
    arr32 = np.full((16, 16), 1.0, dtype=np.float32)
    arr32[:4, :4] = 9.0
    th.auto_threshold_of(Plane(arr32, GRAY32))
    assert 1.0 < th.min_threshold < 9.0
    assert th.max_threshold == 1e30

    # RGB early return leaves thresholds untouched.
    prev = (th.min_threshold, th.max_threshold)
    th.auto_threshold_of(Plane(np.zeros((2, 2), np.uint32), COLOR_RGB))
    assert (th.min_threshold, th.max_threshold) == prev


# ---------------------------------------------------------------------------
# 7. update_threshold (:458-465)
# ---------------------------------------------------------------------------

def test_update_threshold_isodata2_and_named_method_paint_red_and_draw():
    arr = np.full((16, 16), 20, dtype=np.uint8)
    arr[:4, :4] = 200
    imp = ImagePlus("upd.tif", arr)
    repaints = []
    imp.repaint_listener = lambda target: repaints.append(target)

    th = Thresholder()
    th.method = "Default"
    th.background = "Default"
    th.update_threshold(imp)

    assert imp.is_threshold()
    assert (imp.min_threshold, imp.max_threshold) == (110.0, 255.0)
    assert imp.lut_update_mode == RED_LUT
    assert imp.base_color_model is not None
    assert tuple(int(v) for v in imp.color_model.palette[150]) == (255, 0, 0)
    assert len(repaints) == 1

    # Named method with Light background uses AutoThresholder(..., addOne=False) + RED_LUT.
    imp2 = ImagePlus("otsu.tif", _bimodal_u8(low=20, high=220))
    th2 = Thresholder()
    th2.method = "Otsu"
    th2.background = "Light"
    th2.update_threshold(imp2)
    expected_t = auto_thresholder.get_threshold(
        "Otsu",
        [int(v) for v in np.bincount(imp2.plane().ravel(), minlength=256)],
        subtract_one=False,
    )
    assert (imp2.min_threshold, imp2.max_threshold) == (0.0, float(expected_t))
    assert imp2.lut_update_mode == RED_LUT
    assert imp2.base_color_model is not None


def test_convert_stack_click_unthresholded_calls_update_threshold_then_cancels():
    imp = ImagePlus("click.tif", _bimodal_u8()[None, ...].repeat(2, axis=0))
    assert not imp.is_threshold()

    def cancel(self):
        self.was_canceled = True

    gd_module.GenericDialog.show_dialog = cancel
    Thresholder().convert_stack(imp)

    # :63-64 called update_threshold before dialog, leaving RED_LUT preview threshold.
    assert imp.is_threshold()
    assert imp.lut_update_mode == RED_LUT
    assert imp.base_color_model is not None


# ---------------------------------------------------------------------------
# 8. Out-of-scope arms remain honestly refused
# ---------------------------------------------------------------------------

def test_out_of_scope_arms_still_refuse():
    from pyfiji.ij1 import generic_dialog as gd_module

    rgb = ImagePlus("rgb.tif", np.zeros((2, 2, 2), np.uint32), image_type=COLOR_RGB)
    th = Thresholder()
    th.update_color_thresholded_image(rgb)
    th.apply_threshold(rgb, False)
    assert rgb.bit_depth() == 8

    single = ImagePlus("one.tif", np.zeros((4, 4), np.uint8))
    single.set_threshold(10, 40, NO_LUT_UPDATE)
    WindowManager.set_current_image(single)
    saved_listener = gd_module.show_listener
    saved_measurer = gd_module.measurer
    seen = []
    gd_module.measurer = lambda: (lambda text, font=None: max(1, len(text)) * 7)
    gd_module.show_listener = lambda gd: (seen.append((gd.title, gd.client_size)),
                                          setattr(gd, "was_canceled", True))
    try:
        Thresholder().run("")
    finally:
        gd_module.show_listener = saved_listener
        gd_module.measurer = saved_measurer
    assert len(seen) == 1 and seen[0][1][0] > 0 and seen[0][1][1] > 0

    th.imp = single
    th.item_state_changed(0, "Otsu")


def test_thresholder_does_not_import_pyside6():
    code = (
        "import sys, numpy as np; "
        "from pyfiji.ij1 import image_plus, macro; "
        "from pyfiji.ij1.image_plus import ImagePlus; "
        "from pyfiji.ij1.image_processor import NO_LUT_UPDATE; "
        "from pyfiji.ij1.thresholder import Thresholder; "
        "macro.batch_mode = True; "
        "imp = ImagePlus('s', np.arange(32, dtype=np.uint8).reshape(2, 4, 4)); "
        "imp.set_threshold(5, 20, NO_LUT_UPDATE); "
        "Thresholder.create_mask(imp); "
        "th = Thresholder(); "
        "th.update_threshold(imp); "
        "th.convert_stack_to_binary(imp); "
        "assert 'PySide6' not in sys.modules"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
