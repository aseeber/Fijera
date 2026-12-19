"""Tests for CompositeImage blended RGB rendering and RGBStackConverter (Stack to RGB)."""
from __future__ import annotations

import csv
import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import (
    byte_processor,
    color_processor,
    composite_converter,
    composite_image,
    executer,
    float_processor,
    generic_dialog,
    image_plus,
    image_processor,
    macro,
    rgb_stack_converter,
    roi,
    short_processor,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.window_manager import WindowManager

WAYFINDER = (
    pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
)


@pytest.fixture(autouse=True)
def _clean_state(sample_row_state):
    """Reset singletons touched by RGBStackConverter and macro runs."""
    def _stand_in(imp):
        WindowManager.set_current_image(imp)
        return None

    def _reset():
        WindowManager.reset()
        WindowManager.set_temp_current_image(None)
        macro.reset()
        IJ._macro = False
        IJ.logs.clear()
        IJ.statuses.clear()
        rgb_stack_converter.static_keep = True

    _reset()
    image_plus.show_listener = _stand_in
    yield
    _reset()


def _make_composite(planes, mode=composite_image.COMPOSITE, title="comp.tif",
                    image_type=None, channel_luts=(), display_ranges=(),
                    show=False):
    imp = ImagePlus(title, planes, image_type=image_type)
    imp = composite_image.wrap(
        imp, mode=mode, channels=planes.shape[2],
        channel_luts=channel_luts, display_ranges=display_ranges,
    )
    if show:
        imp.show()
    return imp


def _unpack_rgb_planes(packed):
    r, g, b = color_processor.get_rgb(image_processor.Plane(packed, COLOR_RGB))
    return np.stack((r, g, b), axis=-1)


# ---------------------------------------------------------------------------
# 1. Oracle parity: command-effects.tsv:171, write-census.tsv:171, workflow 4.8
# ---------------------------------------------------------------------------

def test_oracle_command_effects_line_171_guard():
    """Matches docs/wayfinder/command-effects.tsv:171 & write-census.tsv:171 guards."""
    with open(WAYFINDER / "command-effects.tsv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    row171 = next(r for r in rows if r["label"] == "Stack to RGB")
    assert row171["outcome"] == "THREW"
    assert row171["outcome_a"] == "THREW"
    assert row171["outcome_b"] == "THREW"
    assert "A 2 or 3 image stack, or a HyperStack, required" in row171["obs_a"]
    assert "A 2 or 3 image stack, or a HyperStack, required" in row171["obs_b"]

    with open(WAYFINDER / "write-census.tsv", encoding="utf-8", newline="") as f:
        census_rows = list(csv.DictReader(f, delimiter="\t"))
    crow171 = next(r for r in census_rows if r["label"] == "Stack to RGB")
    assert crow171["outcome"] == "THREW"
    assert (crow171["events"], crow171["inside_w"], crow171["outside_w"]) == ("0", "0", "0")

    # Specimen A: 17-slice 8-bit non-composite stack
    imp8 = ImagePlus("s.tif", np.zeros((1, 17, 1, 64, 64), dtype=np.uint8), GRAY8)
    imp8.show()
    rgb_stack_converter.RGBStackConverter().run("")
    assert IJ.get_error_message() == "A 2 or 3 image stack, or a HyperStack, required"
    assert "<<error>> A 2 or 3 image stack, or a HyperStack, required" in IJ.logs[-1]
    assert macro.aborted
    assert not imp8.locked

    # Specimen B: 16-slice 16-bit non-composite stack
    macro.reset_abort()
    IJ.logs.clear()
    imp16 = ImagePlus("s16.tif", np.zeros((1, 16, 1, 64, 96), dtype=np.uint16), GRAY16)
    imp16.show()
    executer.run("Stack to RGB")
    assert IJ.get_error_message() == "A 2 or 3 image stack, or a HyperStack, required"
    assert "<<error>> A 2 or 3 image stack, or a HyperStack, required" in IJ.logs[-1]
    assert macro.aborted
    assert not imp16.locked


def test_oracle_workflow_4_8_make_composite_then_stack_to_rgb():
    """Workflow W4 step 4.8: RGB -> Make Composite -> Stack to RGB == original RGB."""
    rng = np.random.default_rng(42)
    rgb = rng.integers(0, 256, size=(24, 32, 3), dtype=np.uint8)
    packed = color_processor.pack_rgb(rgb)
    src = ImagePlus("rgb2.tif", packed, COLOR_RGB)
    src.show()

    # Step 4.7: Make Composite
    composite_converter.CompositeConverter().run("")
    comp = WindowManager.current_image
    assert comp.composite
    assert comp.n_channels == 3
    assert comp.display_mode == composite_image.COMPOSITE

    # Step 4.8: Stack to RGB
    executer.run("Stack to RGB")
    out = WindowManager.current_image
    assert out is not comp
    assert out.title == "rgb2.tif (RGB)"
    assert out.bit_depth() == 24
    assert out.image_type == COLOR_RGB
    assert out.stack_size() == 1
    assert np.array_equal(out.plane(), packed)
    assert np.array_equal(_unpack_rgb_planes(out.plane()), rgb)


# ---------------------------------------------------------------------------
# 2. CompositeImage.update_image / get_image_rgb across bit depths & LUTs
# ---------------------------------------------------------------------------

def test_composite_sum_blend_8bit_additive_clamp_and_alpha():
    """8-bit COMPOSITE SUM adds per-channel LUT RGB and clamps at 255 with 0xFF alpha."""
    planes = np.zeros((1, 1, 3, 2, 3), dtype=np.uint8)
    planes[0, 0, 0] = [[200, 10, 50], [0, 255, 128]]
    planes[0, 0, 1] = [[100, 20, 100], [64, 255, 128]]
    planes[0, 0, 2] = [[50, 30, 255], [128, 255, 128]]
    # Replace green with yellow (255,255,0) in channel 2 so R channels overlap and clamp
    yellow_lut = composite_image.lut_from_color((255, 255, 0))
    imp = _make_composite(planes, mode=composite_image.COMPOSITE)
    composite_image.set_channel_lut(imp, yellow_lut, 2)

    out = composite_image.update_image(imp)
    assert out.dtype == np.uint32
    assert out.shape == (2, 3)
    assert np.all((out >> 24) == 0xFF)

    rgb = _unpack_rgb_planes(out)
    # Pixel (0, 0): R = min(200 + 100, 255) = 255, G = 100, B = 50
    assert tuple(rgb[0, 0]) == (255, 100, 50)
    # Pixel (0, 1): R = 10 + 20 = 30, G = 20, B = 30
    assert tuple(rgb[0, 1]) == (30, 20, 30)
    # Pixel (1, 1): all 255
    assert tuple(rgb[1, 1]) == (255, 255, 255)


def test_composite_8bit_channel_display_ranges():
    """8-bit channel LUT min/max remapping matches ByteProcessor.setMinAndMax."""
    planes = np.zeros((1, 1, 2, 1, 4), dtype=np.uint8)
    planes[0, 0, 0, 0] = [0, 50, 100, 200]
    planes[0, 0, 1, 0] = [10, 40, 80, 120]
    imp = _make_composite(
        planes,
        mode=composite_image.COMPOSITE,
        display_ranges=(50.0, 150.0, 20.0, 100.0),
    )

    out = composite_image.get_image_rgb(imp)
    rgb = _unpack_rgb_planes(out)
    want_r = byte_processor.to_display(planes[0, 0, 0], 50.0, 150.0)[0]
    want_g = byte_processor.to_display(planes[0, 0, 1], 20.0, 100.0)[0]
    assert np.array_equal(rgb[0, :, 0], want_r)
    assert np.array_equal(rgb[0, :, 1], want_g)
    assert np.array_equal(rgb[0, :, 2], np.zeros(4, dtype=np.uint8))


def test_composite_16bit_channel_ranges_and_custom_luts():
    """16-bit COMPOSITE uses ShortProcessor 256/(max-min+1) scaling per channel."""
    planes = np.zeros((1, 1, 2, 2, 2), dtype=np.uint16)
    planes[0, 0, 0] = [[1000, 2000], [3000, 5000]]
    planes[0, 0, 1] = [[500, 1500], [2500, 4000]]
    imp = _make_composite(
        planes,
        image_type=GRAY16,
        mode=composite_image.COMPOSITE,
        display_ranges=(1000.0, 5000.0, 500.0, 2500.0),
    )
    # Channel 1: cyan (0, 255, 255), Channel 2: red (255, 0, 0) carrying channel ranges
    composite_image.set_channel_lut(
        imp, Lut(composite_image.lut_from_color((0, 255, 255)).palette, 1000.0, 5000.0), 1)
    composite_image.set_channel_lut(
        imp, Lut(composite_image.lut_from_color((255, 0, 0)).palette, 500.0, 2500.0), 2)

    out = composite_image.get_image_rgb(imp)
    rgb = _unpack_rgb_planes(out)
    c0 = short_processor.to_display(planes[0, 0, 0], 1000.0, 5000.0)
    c1 = short_processor.to_display(planes[0, 0, 1], 500.0, 2500.0)
    assert np.array_equal(rgb[..., 0], c1)
    assert np.array_equal(rgb[..., 1], c0)
    assert np.array_equal(rgb[..., 2], c0)


def test_composite_32bit_channel_ranges_and_nan():
    """32-bit COMPOSITE uses FloatProcessor 255/(max-min) scaling and treats NaN as 0."""
    planes = np.zeros((1, 1, 2, 2, 2), dtype=np.float32)
    planes[0, 0, 0] = [[0.0, 0.5], [1.0, np.nan]]
    planes[0, 0, 1] = [[-1.0, 0.0], [1.0, 2.0]]
    imp = _make_composite(
        planes,
        image_type=GRAY32,
        mode=composite_image.COMPOSITE,
        display_ranges=(0.0, 1.0, -1.0, 1.0),
    )

    out = composite_image.get_image_rgb(imp)
    rgb = _unpack_rgb_planes(out)
    c0 = float_processor.to_display(planes[0, 0, 0], 0.0, 1.0)
    c1 = float_processor.to_display(planes[0, 0, 1], -1.0, 1.0)
    assert np.array_equal(rgb[..., 0], c0)
    assert np.array_equal(rgb[..., 1], c1)
    assert np.array_equal(rgb[..., 2], np.zeros((2, 2), dtype=np.uint8))


def test_composite_16bit_unset_range_scans_each_channel_plane():
    """When channel LUT min/max are unset (None), each channel scans its own plane."""
    planes = np.zeros((1, 1, 2, 1, 3), dtype=np.uint16)
    planes[0, 0, 0, 0] = [100, 200, 300]
    planes[0, 0, 1, 0] = [1000, 2000, 3000]
    imp = _make_composite(planes, image_type=GRAY16, mode=composite_image.COMPOSITE)
    for lut in imp.luts:
        lut.min = None
        lut.max = None

    rgb = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    want_r = short_processor.to_display(planes[0, 0, 0], 100.0, 300.0)
    want_g = short_processor.to_display(planes[0, 0, 1], 1000.0, 3000.0)
    assert np.array_equal(rgb[..., 0], want_r)
    assert np.array_equal(rgb[..., 1], want_g)


def test_composite_active_channels_and_projections():
    """active[] masks channels and CompositeProjection selects Sum/Max/Min/Invert."""
    planes = np.zeros((1, 1, 2, 1, 3), dtype=np.uint8)
    planes[0, 0, 0, 0] = [100, 200, 50]
    planes[0, 0, 1, 0] = [150, 80, 120]
    # Give both channels white LUTs so Max/Min/Sum/Invert differ on every pixel
    white = composite_image.lut_from_color((255, 255, 255))
    imp = _make_composite(planes, mode=composite_image.COMPOSITE)
    composite_image.set_channel_lut(imp, white, 1)
    composite_image.set_channel_lut(imp, composite_image.lut_from_color((255, 255, 255)), 2)

    # SUM (default)
    rgb_sum = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert list(rgb_sum[0, :, 0]) == [250, 255, 170]

    # MAX
    imp.set_prop("CompositeProjection", "Max")
    rgb_max = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert list(rgb_max[0, :, 0]) == [150, 200, 120]

    # MIN
    imp.set_prop("CompositeProjection", "Min")
    rgb_min = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert list(rgb_min[0, :, 0]) == [100, 80, 50]

    # MIN with channel 1 inactive -> initialized from 255, then min with channel 2 == ch2
    composite_image.set_active_channels(imp, [False, True])
    rgb_min_ch2 = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert list(rgb_min_ch2[0, :, 0]) == [150, 80, 120]

    # INVERT with both active: sum - 255 clamped >= 0
    composite_image.set_active_channels(imp, [True, True])
    imp.set_prop("CompositeProjection", "Invert")
    rgb_inv = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert list(rgb_inv[0, :, 0]) == [0, 25, 0]

    # copy_luts copies active_channels when source is COMPOSITE
    imp.set_prop("CompositeProjection", None)
    composite_image.set_active_channels(imp, [False, True])
    other = _make_composite(planes.copy(), mode=composite_image.COLOR)
    composite_image.copy_luts(other, imp)
    assert composite_image.get_active_channels(other)[:2] == [False, True]
    rgb_other = _unpack_rgb_planes(composite_image.get_image_rgb(other))
    assert list(rgb_other[0, :, 0]) == [150, 80, 120]

    # set_mode resets active_channels to all True on mode switch
    composite_image.set_mode(other, composite_image.COLOR)
    composite_image.set_mode(other, composite_image.COMPOSITE)
    assert all(composite_image.get_active_channels(other))


def test_color_and_grayscale_modes_and_single_channel_composite():
    """COLOR uses current channel LUT, GRAYSCALE uses grayscale, 1-ch uses color_model."""
    planes = np.zeros((1, 1, 2, 2, 2), dtype=np.uint8)
    planes[0, 0, 0] = [[10, 20], [30, 40]]
    planes[0, 0, 1] = [[50, 60], [70, 80]]
    imp = _make_composite(planes, mode=composite_image.COLOR)
    imp.set_position(2, 1, 1)

    rgb_color = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    assert np.array_equal(rgb_color[..., 0], np.zeros((2, 2), dtype=np.uint8))
    assert np.array_equal(rgb_color[..., 1], planes[0, 0, 1])
    assert np.array_equal(rgb_color[..., 2], np.zeros((2, 2), dtype=np.uint8))

    composite_image.set_mode(imp, composite_image.GRAYSCALE)
    rgb_gray = _unpack_rgb_planes(composite_image.get_image_rgb(imp))
    for ch in range(3):
        assert np.array_equal(rgb_gray[..., ch], planes[0, 0, 1])

    # Single-channel composite in COMPOSITE mode falls back to imp.color_model
    p1 = np.zeros((1, 1, 1, 2, 2), dtype=np.uint8)
    p1[0, 0, 0] = [[12, 34], [56, 78]]
    imp1 = _make_composite(p1, mode=composite_image.COMPOSITE)
    rgb1 = _unpack_rgb_planes(composite_image.get_image_rgb(imp1))
    for ch in range(3):
        assert np.array_equal(rgb1[..., ch], p1[0, 0, 0])


# ---------------------------------------------------------------------------
# 3. RGBStackConverter: single-Z/T & multi-Z/T hyperstacks, dialog, overlays
# ---------------------------------------------------------------------------

def test_composite_image_to_rgb_color_mode_creates_channel_rgb_stack():
    """COLOR composite with 1 Z, 1 T turns into N-slice 24-bit RGB stack at slice c."""
    planes = np.zeros((1, 1, 3, 4, 5), dtype=np.uint8)
    planes[0, 0, 0] = 40
    planes[0, 0, 1] = 90
    planes[0, 0, 2] = 180
    imp = _make_composite(planes, mode=composite_image.COLOR, title="c3.tif", show=True)
    imp.set_position(2, 1, 1)
    ov = [roi.Roi(0, 0, 2, 2)]
    ov[0].set_position(2)
    imp.set_overlay(ov)

    rgb_stack_converter.RGBStackConverter().run("")
    out = WindowManager.current_image
    assert out is not imp
    assert out.title == "c3.tif (RGB)"
    assert out.image_type == COLOR_RGB
    assert out.n_channels == 1
    assert out.n_slices == 3
    assert out.n_frames == 1
    assert out.current_slice == 2
    assert imp.position == (2, 1, 1)
    assert len(out.overlay) == 1

    s1 = _unpack_rgb_planes(out.plane(1, 1, 1))
    s2 = _unpack_rgb_planes(out.plane(1, 2, 1))
    s3 = _unpack_rgb_planes(out.plane(1, 3, 1))
    assert np.all(s1[..., 0] == 40) and np.all(s1[..., 1:] == 0)
    assert np.all(s2[..., 1] == 90) and np.all(s2[..., 0] == 0) and np.all(s2[..., 2] == 0)
    assert np.all(s3[..., 2] == 180) and np.all(s3[..., :2] == 0)


def test_convert_to_rgb_static_door_replaces_unshown_hyperstack_and_guards():
    """RGBStackConverter.convert_to_rgb mutates unshown hyperstack in place & guards plain."""
    plain = ImagePlus("plain.tif", np.zeros((1, 1, 1, 4, 4), dtype=np.uint8), GRAY8)
    with pytest.raises(ValueError, match="Multi-channel image required"):
        rgb_stack_converter.convert_to_rgb(plain)

    planes = np.zeros((2, 3, 2, 4, 4), dtype=np.uint16)
    for t in range(2):
        for z in range(3):
            planes[t, z, 0] = 100 * (t * 3 + z + 1)
            planes[t, z, 1] = 200 * (t * 3 + z + 1)
    imp = _make_composite(
        planes,
        image_type=GRAY16,
        mode=composite_image.COMPOSITE,
        display_ranges=(0.0, 1000.0, 0.0, 2000.0),
        title="hs16.tif",
        show=False,
    )
    ov = [roi.Roi(0, 0, 2, 2)]
    ov[0].set_position(1, 2, 2)
    imp.set_overlay(ov)

    rgb_stack_converter.convert_to_rgb(imp)
    assert not imp.composite
    assert imp.image_type == COLOR_RGB
    assert imp.n_channels == 1
    assert imp.n_slices == 3
    assert imp.n_frames == 2
    assert imp.open_as_hyperstack is True
    assert len(imp.overlay) == 1
    for t in range(1, 3):
        for z in range(1, 4):
            rgb = _unpack_rgb_planes(imp.plane(1, z, t))
            want_r = short_processor.to_display(planes[t - 1, z - 1, 0], 0.0, 1000.0)
            want_g = short_processor.to_display(planes[t - 1, z - 1, 1], 0.0, 2000.0)
            assert np.array_equal(rgb[..., 0], want_r)
            assert np.array_equal(rgb[..., 1], want_g)

    # Windowed composite now preserves location and converts via `convert_to_rgb`
    shown = _make_composite(np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), show=True)
    shown.win = object()
    try:
        rgb_stack_converter.convert_to_rgb(shown)
        assert shown.image_type == COLOR_RGB
        assert not shown.composite
    finally:
        shown.win = None


def test_hyperstack_macro_dialog_listener_dimensions_and_keep():
    """Hyperstack Stack to RGB handles GenericDialog checkboxes, get_message, keep."""
    planes = np.zeros((2, 3, 2, 512, 512), dtype=np.uint8)
    planes[..., 0, :, :] = 120
    planes[..., 1, :, :] = 60
    imp = _make_composite(planes, mode=composite_image.COMPOSITE, title="hs.tif", show=True)
    imp.set_position(1, 2, 1)

    # First check DialogListener updates gd.get_message().text directly
    conv = rgb_stack_converter.RGBStackConverter()
    conv.width, conv.height = 512, 512
    conv.image_size = 512 * 512 * 4.0 / (1024.0 * 1024.0)  # 1.0 MB
    conv.channels1, conv.slices1, conv.frames1 = 2, 3, 2
    conv.slices2, conv.frames2 = 3, 2
    assert conv.get_new_dimensions() == "512x512x3x2 (6MB)"

    # Macro run with slices + keep (frames dropped -> t1=1, slices=3, keep=True)
    IJ._macro = True
    macro.set_options("slices keep")
    rgb_stack_converter.RGBStackConverter().run("")
    out = WindowManager.current_image
    assert out is not imp
    assert out.title == "hs-1.tif"
    assert out.image_type == COLOR_RGB
    assert out.n_channels == 1
    assert out.n_slices == 3
    assert out.n_frames == 1
    assert out.open_as_hyperstack is True
    assert imp in WindowManager.images
    assert not imp.locked

    # Macro run with keep omitted (false) on unshown image -> updates imp in place (:100)
    WindowManager.set_current_image(imp)
    macro.set_options("slices frames")
    rgb_stack_converter.RGBStackConverter().run("")
    assert not imp.composite
    assert imp.image_type == COLOR_RGB
    assert imp.n_slices == 3
    assert imp.n_frames == 2
    assert imp.title == "hs.tif"


def test_hyperstack_hsb_property_reaches_convert_hsb_to_rgb():
    """HSB_Stack property on a 3-channel hyperstack routes to ImageConverter.convert_hsb_to_rgb."""
    planes = np.zeros((1, 2, 3, 4, 4), dtype=np.uint8)
    imp = _make_composite(planes, mode=composite_image.COMPOSITE, title="hsb.tif", show=True)
    imp.set_prop("HSB_Stack", "true")
    IJ._macro = True
    macro.set_options("slices")
    rgb_stack_converter.RGBStackConverter().run("")
    assert imp.image_type == COLOR_RGB
    assert imp.n_channels == 1
    assert imp.n_slices == 2
    assert not imp.locked


def test_show_dialog_listener_updates_message_and_cancel_leaves_source_alone():
    """DialogListener rewrites gd.get_message().text on checkbox toggles and respects cancel."""
    conv = rgb_stack_converter.RGBStackConverter()
    conv.width, conv.height = 512, 512
    conv.image_size = 512 * 512 * 4.0 / (1024.0 * 1024.0)
    conv.channels1, conv.slices1, conv.frames1 = 2, 3, 2
    conv.slices2, conv.frames2 = 3, 2
    conv.keep = True

    gd = generic_dialog.GenericDialog("Convert to RGB")
    gd.add_message("Create RGB image with:")
    gd.add_checkbox("Slices (3)", True)
    gd.add_checkbox("Frames (2)", True)
    gd.add_message(conv.get_new_dimensions() + "      ")
    gd.add_checkbox("Keep source", conv.keep)
    gd.add_dialog_listener(conv)

    assert gd.get_message().text == "512x512x3x2 (6MB)      "
    gd.checkbox[0].state = False   # uncheck Slices (3)
    gd.checkbox[2].state = False   # uncheck Keep source
    assert gd.notify_listeners(None)
    assert conv.slices2 == 1 and conv.frames2 == 2 and conv.keep is False
    assert rgb_stack_converter.static_keep is False
    assert gd.get_message().text == "512x512x2 (2MB)"

    # Interactive non-macro show_dialog now lays out via GridBagLayout pass 3.
    planes = np.zeros((2, 3, 2, 64, 64), dtype=np.uint8)
    imp = _make_composite(planes, mode=composite_image.COMPOSITE, title="hs_dlg.tif", show=True)
    saved_measurer = generic_dialog.measurer
    saved_listener = generic_dialog.show_listener
    seen_dlg = []
    generic_dialog.measurer = lambda: (lambda t: len(t) * 7)
    generic_dialog.show_listener = lambda d: (
        seen_dlg.append(d.client_size), setattr(d, "was_canceled", True))
    try:
        rgb_stack_converter.RGBStackConverter().run("")
    finally:
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener
        imp.unlock()
    assert len(seen_dlg) == 1 and seen_dlg[0][0] > 0 and seen_dlg[0][1] > 0

    # Canceling show_dialog leaves source untouched and unlocked
    conv2 = rgb_stack_converter.RGBStackConverter()
    conv2.slices1 = conv2.slices2 = 3
    conv2.frames1 = conv2.frames2 = 2
    conv2.width, conv2.height, conv2.image_size = 64, 64, 0.015625
    generic_dialog.show_listener = lambda d: setattr(d, "was_canceled", True)
    IJ._macro = True
    macro.set_options("")
    # Under macro options with show_listener setting was_canceled=True
    orig_show = generic_dialog.GenericDialog.show_dialog
    try:
        def _canceled(self):
            self.was_canceled = True
        generic_dialog.GenericDialog.show_dialog = _canceled
        assert conv2.show_dialog() is False
    finally:
        generic_dialog.GenericDialog.show_dialog = orig_show


def test_composite_image_to_rgb_grayscale_mode_stack():
    """GRAYSCALE composite with channels==images turns into N-slice grayscale RGB stack."""
    planes = np.zeros((1, 1, 2, 3, 4), dtype=np.uint8)
    planes[0, 0, 0] = 55
    planes[0, 0, 1] = 210
    imp = _make_composite(planes, mode=composite_image.GRAYSCALE, title="g2.tif", show=True)
    imp.set_position(1, 1, 1)

    rgb_stack_converter.RGBStackConverter().run("")
    out = WindowManager.current_image
    assert out.title == "g2.tif (RGB)"
    assert out.image_type == COLOR_RGB
    assert out.n_slices == 2
    s1 = _unpack_rgb_planes(out.plane(1, 1, 1))
    s2 = _unpack_rgb_planes(out.plane(1, 2, 1))
    assert np.all(s1 == 55)
    assert np.all(s2 == 210)
