"""B30-2: ColorSpaceConverter (CIE XYZ / Lab), ColorProcessor HSB stacks & float set_hsb,
and ImageConverter / StackConverter HSB, Lab, and Indexed-Color arms.

All reference numbers were measured directly against `ij-1.54p.jar` under headless `jjs`.
"""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    color_processor,
    color_space_converter as csc_mod,
    composite_image,
    image_plus,
    image_stack,
    macro,
    prefs,
)
from pyfiji.ij1.color_space_converter import ColorSpaceConverter
from pyfiji.ij1.converter import Converter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import ImageConverter, UnsupportedConversion
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.undo import NOTHING, Undo
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_world():
    prev_show = image_plus.show_listener
    prefs.reset()
    WindowManager.reset()
    macro.reset()
    macro.set_options(None)
    Undo.setup(NOTHING, None)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    try:
        yield
    finally:
        image_plus.show_listener = prev_show
        prefs.reset()
        WindowManager.reset()
        macro.reset()
        macro.set_options(None)
        Undo.setup(NOTHING, None)
        IJ.statuses.clear()
        IJ.logs.clear()
        IJ.progress.clear()


def _pack(rgb_rows: list[list[tuple[int, int, int]]], alpha: int = 0xFF) -> np.ndarray:
    arr = np.empty((len(rgb_rows), len(rgb_rows[0])), dtype=np.uint32)
    for y, row in enumerate(rgb_rows):
        for x, (r, g, b) in enumerate(row):
            arr[y, x] = (alpha << 24) | (r << 16) | (g << 8) | b
    return arr


# ---------------------------------------------------------------------------
# 1. ColorSpaceConverter (XYZ / Lab / RGB / xyY / HSB)
# ---------------------------------------------------------------------------

def test_color_space_converter_constants_and_white_points():
    assert tuple(ColorSpaceConverter().white_point) == (95.0429, 100.0, 108.8900)
    assert tuple(ColorSpaceConverter("D50").white_point) == (96.4212, 100.0, 82.5188)
    assert tuple(ColorSpaceConverter("d55").white_point) == (95.6797, 100.0, 92.1481)
    assert tuple(ColorSpaceConverter("d65").white_point) == (95.0429, 100.0, 108.8900)
    assert tuple(ColorSpaceConverter("D75").white_point) == (94.9722, 100.0, 122.6394)
    assert csc_mod.M[0] == (0.4124, 0.3576, 0.1805)
    assert csc_mod.MI[0] == (3.2406, -1.5372, -0.4986)
    with pytest.raises(ValueError, match="Invalid white point"):
        ColorSpaceConverter("d93")


@pytest.mark.parametrize(
    "rgb,expected_xyz,expected_lab",
    [
        ((0, 0, 0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        (
            (255, 255, 255),
            (95.05, 100.0, 108.9),
            (100.0, 0.012450207941161473, -0.00612219909772449),
        ),
        (
            (255, 0, 0),
            (41.24, 21.26, 1.93),
            (53.23288178584245, 80.11475246835559, 67.22118575786278),
        ),
        (
            (0, 255, 0),
            (35.76, 71.52, 11.92),
            (87.73703347354422, -86.17944619061124, 83.18321496628147),
        ),
        (
            (0, 0, 255),
            (18.05, 7.22, 95.05),
            (32.302586667249486, 79.20079435354732, -107.85958505605609),
        ),
        (
            (10, 10, 10),
            (0.28850239786317, 0.3035269835488375, 0.33054088508468404),
            (2.7417349602379666, 0.0008828281127942761, -0.0004341196842505557),
        ),
        (
            (11, 11, 11),
            (0.3180882243586152, 0.33465357638991605, 0.36443774468861867),
            (3.0228989832440014, 0.0009733618468732441, -0.00047863851581619876),
        ),
        (
            (128, 64, 32),
            (10.996194233062461, 8.360270446096859, 2.4006300428470175),
            (34.72220186265663, 25.00738177822481, 31.37193396089354),
        ),
        (
            (10, 200, 150),
            (26.284472096741293, 43.57509134381567, 35.879661123046624),
            (71.94356995925406, -53.30803106391885, 13.487696492863721),
        ),
        (
            (1, 2, 3),
            (0.050661688824136464, 0.05644387786074183, 0.09437260972500455),
            (0.5098530332058502, -0.12225026750845025, -0.4707079684644344),
        ),
    ],
)
def test_color_space_converter_matches_ij1_exact_values(rgb, expected_xyz, expected_lab):
    csc = ColorSpaceConverter()
    xyz = csc.rgb_to_xyz(*rgb)
    lab = csc.xyz_to_lab(xyz)
    xyz2 = csc.lab_to_xyz(lab)
    rgb2 = csc.xyz_to_rgb(xyz2)

    assert xyz == pytest.approx(expected_xyz, abs=1e-12)
    assert lab == pytest.approx(expected_lab, abs=1e-12)
    assert csc.rgb_to_lab(*rgb) == pytest.approx(expected_lab, abs=1e-12)
    packed = (0xFF << 24) | (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
    assert csc.rgb_to_lab(packed) == pytest.approx(expected_lab, abs=1e-12)
    assert xyz2 == pytest.approx(expected_xyz, abs=1e-12)
    assert rgb2 == rgb
    assert csc.lab_to_rgb(lab) == rgb


def test_color_space_converter_d50_and_vector_gradient_and_xyy():
    csc50 = ColorSpaceConverter("D50")
    lab50 = csc50.rgb_to_lab((0xFF << 24) | (128 << 16) | (64 << 8) | 32)
    assert lab50 == pytest.approx(
        (34.72220186265663, 23.84090750537615, 25.940885338905918), abs=1e-12
    )
    assert csc50.lab_to_rgb(lab50) == (128, 64, 32)

    # Synthetic RGB gradient roundtrip (vectorized)
    r = np.arange(0, 256, 17, dtype=np.uint8)
    rr, gg = np.meshgrid(r, r)
    bb = ((rr.astype(np.int32) + gg.astype(np.int32)) // 2).astype(np.uint8)
    csc = ColorSpaceConverter()
    l_arr, a_arr, b_arr = csc.rgb_to_lab(rr, gg, bb)
    r2, g2, b2 = csc.lab_to_rgb(l_arr, a_arr, b_arr)
    np.testing.assert_array_equal(r2, rr)
    np.testing.assert_array_equal(g2, gg)
    np.testing.assert_array_equal(b2, bb)

    # Out-of-gamut clamping matches IJ1: negative clamped to 0, >255 unclamped
    assert csc.lab_to_rgb(100.0, 120.0, 120.0) == (480, 98, 0)

    # xyY roundtrip and zero-Y / zero-sum guards
    assert csc.xyy_to_xyz(0.3, 0.0, 50.0) == (0.0, 0.0, 0.0)
    assert csc.xyz_to_xyy(0.0, 0.0, 0.0) == csc_mod.CHROMA_D65
    xyy = csc.xyz_to_xyy(41.24, 21.26, 1.93)
    assert csc.xyy_to_xyz(xyy) == pytest.approx((41.24, 21.26, 1.93), abs=1e-12)


def test_color_space_converter_rgb_to_lab_and_lab_to_rgb_images():
    px = _pack([[(0, 0, 255), (0, 255, 0), (255, 0, 0), (128, 64, 32)]])
    imp = ImagePlus.from_array("test", px, image_type=COLOR_RGB)
    csc = ColorSpaceConverter()
    lab = csc.rgb_to_lab_image(imp)

    assert lab.title == "Lab_test"
    assert lab.composite is True
    assert lab.display_mode == composite_image.GRAYSCALE
    assert lab.image_type == GRAY32
    assert lab.bit_depth() == 32
    assert lab.dimensions() == (4, 1, 3, 1, 1)
    assert lab.slice_labels == ["L*", "a*", "b*"]
    np.testing.assert_allclose(
        lab.plane(c=1)[0],
        np.array([32.302586, 87.73703, 53.232883, 34.722202], dtype=np.float32),
        rtol=1e-6,
    )
    assert (lab.luts[0].min, lab.luts[0].max) == pytest.approx(
        (32.30258560180664, 87.73703002929688), rel=1e-6
    )

    back = csc.lab_to_rgb_image(lab)
    assert back.title == "Lab_test"
    assert back.image_type == COLOR_RGB
    assert back.bit_depth() == 24
    # `ColorProcessor.putPixel(x, y, int[])` writes `(r<<16)+(g<<8)+b` with alpha=0.
    np.testing.assert_array_equal(
        back.plane(),
        np.array([[0x000000FF, 0x0000FF00, 0x00FF0000, 0x00804020]], dtype=np.uint32),
    )

    # Out-of-gamut pixel matches IJ1's 0x01e06200 overflow into top byte
    oog_vol = np.array([[[100.0]], [[120.0]], [[120.0]]], dtype=np.float32)
    oog_imp = ImagePlus.from_array("oog", oog_vol, image_type=GRAY32)
    oog_back = csc.lab_to_rgb_image(oog_imp)
    assert int(oog_back.plane()[0, 0]) == 0x01E06200


# ---------------------------------------------------------------------------
# 2. ColorProcessor: get_hsb_stack, get_hsb32_stack, set_hsb (8-bit & 32-bit)
# ---------------------------------------------------------------------------

def test_color_processor_hsb_stacks_and_set_hsb_8bit_and_32bit():
    px = np.array([[0xFF804020, 0xFF0AC896]], dtype=np.uint32)

    st8 = color_processor.get_hsb_stack(px)
    assert st8.image_type == GRAY8
    assert st8.size() == 3
    assert st8.labels == ["Hue", "Saturation", "Brightness"]
    np.testing.assert_array_equal(st8.get_pixels(1), np.array([[14, 116]], dtype=np.uint8))
    np.testing.assert_array_equal(st8.get_pixels(2), np.array([[191, 242]], dtype=np.uint8))
    np.testing.assert_array_equal(st8.get_pixels(3), np.array([[128, 200]], dtype=np.uint8))

    back8 = color_processor.set_hsb(st8.get_pixels(1), st8.get_pixels(2), st8.get_pixels(3))
    np.testing.assert_array_equal(back8, np.array([[0xFF804020, 0xFF0AC895]], dtype=np.uint32))

    st32 = color_processor.get_hsb32_stack(px)
    assert st32.image_type == GRAY32
    assert st32.size() == 3
    assert st32.labels == ["Hue", "Saturation", "Brightness"]
    assert st32.get_pixels(1)[0, 0] == pytest.approx(0.0555555522441864, abs=1e-7)
    assert st32.get_pixels(1)[0, 1] == pytest.approx(0.4561403691768646, abs=1e-7)

    back32 = color_processor.set_hsb(st32.get_pixels(1), st32.get_pixels(2), st32.get_pixels(3))
    np.testing.assert_array_equal(back32, px)

    # Edge colors: black, white, gray, and red==green tie
    edge = _pack([[(0, 0, 0), (255, 255, 255), (128, 128, 128), (255, 255, 0)]])
    est32 = color_processor.get_hsb32_stack(edge)
    eback32 = color_processor.set_hsb(
        est32.get_pixels(1), est32.get_pixels(2), est32.get_pixels(3)
    )
    np.testing.assert_array_equal(eback32, edge)


# ---------------------------------------------------------------------------
# 3. ImageConverter & Converter().run(...) for Lab, HSB, and HSB32
# ---------------------------------------------------------------------------

def test_image_converter_lab_roundtrip_and_converter_dispatch():
    macro.batch_mode = True
    px = _pack([[(128, 64, 32), (10, 200, 150)]])
    rgb = ImagePlus.from_array("mytitle", px, image_type=COLOR_RGB)
    rgb.set_property("Info", "hello")
    rgb.set_prop("MyProp", "val")
    cal = calibration.Calibration()
    cal.pixel_width = 0.5
    rgb.set_calibration(cal)
    orig_id = rgb.id
    WindowManager.set_current_image(rgb)

    Converter().run("Lab Stack")

    cur = WindowManager.current_image
    assert cur is not rgb
    assert cur.id == orig_id
    assert cur.title == "mytitle"
    assert cur.get_property("Info") == "hello"
    assert cur.get_prop("MyProp") == "val"
    assert cur.calibration.pixel_width == pytest.approx(0.5)
    assert cur.image_type == GRAY32
    assert cur.composite is True
    assert cur.dimensions() == (2, 1, 3, 1, 1)
    assert cur.slice_labels == ["L*", "a*", "b*"]
    assert rgb.changes is False

    # Now reassemble via Converter().run("RGB Color")
    Converter().run("RGB Color")
    assert cur.image_type == COLOR_RGB
    assert cur.bit_depth() == 24
    assert cur.composite is False
    assert cur.stack_size() == 1
    assert cur.display_range() == (0.0, 255.0)
    assert cur.calibration.pixel_width == pytest.approx(0.5)
    np.testing.assert_array_equal(
        cur.plane(), np.array([[0x00804020, 0x000AC896]], dtype=np.uint32)
    )


def test_image_converter_lab_with_show_listener_and_hsb_reassembly():
    class _StubWindow:
        def close(self):
            pass

    shown: list[ImagePlus] = []
    image_plus.show_listener = lambda imp: (
        shown.append(imp), WindowManager.add_image(imp), _StubWindow()
    )[-1]

    px = _pack([[(128, 64, 32), (10, 200, 150)]])
    rgb = ImagePlus.from_array("shown_rgb", px, image_type=COLOR_RGB)
    rgb.show()
    assert rgb.win is not None

    ImageConverter(rgb).convert_to_lab()
    assert len(shown) == 2
    lab = shown[1]
    assert lab.title == "shown_rgb"
    assert lab.win is not None
    assert rgb.win is None

    # HSB 8-bit and 32-bit roundtrips through Converter().run(...)
    for label, bit_depth, expected in (
        ("HSB Stack", 8, np.array([[0xFF804020, 0xFF0AC895]], dtype=np.uint32)),
        ("HSB (32-bit)", 32, np.array([[0xFF804020, 0xFF0AC896]], dtype=np.uint32)),
    ):
        src = ImagePlus.from_array("hsb_src", px.copy(), image_type=COLOR_RGB)
        WindowManager.set_current_image(src)
        Converter().run(label)
        assert src.bit_depth() == bit_depth
        assert src.slice_labels == ["Hue", "Saturation", "Brightness"]
        Converter().run("RGB Color")
        assert src.image_type == COLOR_RGB
        assert src.bit_depth() == 24
        assert src.stack_size() == 1
        assert src.display_range() == (0.0, 255.0)
        np.testing.assert_array_equal(src.plane(), expected)


def test_image_converter_guards_and_roi_refusal_intact():
    grey = ImagePlus.from_array("g", np.zeros((2, 2), dtype=np.uint8))
    with pytest.raises(UnsupportedConversion, match="Image must be RGB"):
        ImageConverter(grey).convert_to_lab()
    with pytest.raises(UnsupportedConversion, match="3-slice 8-bit stack required"):
        ImageConverter(grey).convert_hsb_to_rgb()
    with pytest.raises(UnsupportedConversion, match="3-slice 8-bit stack required"):
        ImageConverter(grey).convert_hsb32_to_rgb()
    with pytest.raises(UnsupportedConversion, match="3-slice 32-bit stack required"):
        ImageConverter(grey).convert_lab_to_rgb()

    # Batch 35 (`B35-1`): selection-aware `_stack_extremes` now converts stack with ROI cleanly
    st16 = ImagePlus.from_array("st16", np.zeros((2, 3, 3), dtype=np.uint16))
    st16.roi = Roi(0, 0, 1, 1)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    ImageConverter(st16).convert_to_gray8()
    assert st16.image_type == GRAY8


# ---------------------------------------------------------------------------
# 4. StackConverter: HSB hyperstack, HSB32 hyperstack, Indexed Color, 0 refusals
# ---------------------------------------------------------------------------

def test_stack_converter_has_zero_not_transcribed_sites():
    source = (ROOT / "src" / "pyfiji" / "ij1" / "stack_converter.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise):
            assert "NotTranscribed" not in ast.unparse(node)


def test_stack_converter_hsb_and_hsb32_hyperstacks():
    macro.batch_mode = True
    s1 = np.array([[0xFF804020, 0xFF0AC896]], dtype=np.uint32)
    s2 = np.array([[0xFFFF0000, 0xFF00FF00]], dtype=np.uint32)

    # 8-bit HSB hyperstack
    imp8 = ImagePlus.from_array("rgbst", np.stack([s1, s2]), image_type=COLOR_RGB)
    imp8.slice_labels = ["s1", "s2"]
    WindowManager.set_current_image(imp8)
    StackConverter(imp8).convert_to_hsb_hyperstack()

    c8 = WindowManager.current_image
    assert c8 is not imp8
    assert c8.image_type == GRAY8
    assert c8.bit_depth() == 8
    assert c8.dimensions() == (2, 1, 3, 2, 1)
    assert c8.composite is True
    assert c8.display_mode == composite_image.GRAYSCALE
    assert c8.is_hyperstack() is True
    assert c8.get_prop("HSB_Stack") == "true"
    assert c8.slice_labels == ["s1", "s1", "s1", "s2", "s2", "s2"]
    assert (c8.luts[0].min, c8.luts[0].max) == (0.0, 255.0)
    np.testing.assert_array_equal(c8.plane(z=1, c=1), np.array([[14, 116]], dtype=np.uint8))
    np.testing.assert_array_equal(c8.plane(z=2, c=1), np.array([[0, 85]], dtype=np.uint8))

    # 32-bit HSB hyperstack
    imp32 = ImagePlus.from_array("rgbst32", np.stack([s1, s2]), image_type=COLOR_RGB)
    imp32.slice_labels = ["s1", "s2"]
    WindowManager.set_current_image(imp32)
    StackConverter(imp32).convert_to_hsb32_hyperstack()

    c32 = WindowManager.current_image
    assert c32 is not imp32
    assert c32.image_type == GRAY32
    assert c32.bit_depth() == 32
    assert c32.dimensions() == (2, 1, 3, 2, 1)
    assert c32.composite is True
    assert c32.display_mode == composite_image.GRAYSCALE
    assert c32.is_hyperstack() is True
    assert c32.get_prop("HSB_Stack") is None
    assert (c32.luts[0].min, c32.luts[0].max) == pytest.approx(
        (0.0555555522441864, 0.4561403691768646), rel=1e-6
    )
    assert (c32.luts[1].min, c32.luts[1].max) == pytest.approx(
        (0.0555555522441864, 0.4561403691768646), rel=1e-6
    )


def test_stack_converter_indexed_color_and_clamping_and_guards():
    grey_st = ImagePlus.from_array("g", np.zeros((2, 2, 2), dtype=np.uint8))
    for fn in (
        lambda: StackConverter(grey_st).convert_to_hsb_hyperstack(),
        lambda: StackConverter(grey_st).convert_to_hsb32_hyperstack(),
        lambda: StackConverter(grey_st).convert_to_indexed_color(16),
    ):
        with pytest.raises(UnsupportedConversion, match="RGB stack required"):
            fn()

    s1 = _pack([[(255, 0, 0), (0, 255, 0)], [(0, 0, 255), (255, 255, 255)]])
    s2 = _pack([[(0, 0, 0), (128, 128, 128)], [(255, 255, 0), (0, 255, 255)]])
    imp = ImagePlus.from_array("rgbidx", np.stack([s1, s2]), image_type=COLOR_RGB)
    imp.slice_labels = ["s1", "s2"]
    StackConverter(imp).convert_to_indexed_color(4)

    assert imp.image_type == COLOR_256
    assert imp.bit_depth() == 8
    assert imp.stack_size() == 2
    assert imp.dimensions() == (2, 2, 1, 2, 1)
    assert imp.color_model.palette.shape == (4, 3)
    assert imp.slice_labels is None
    assert imp.display_range() == (0.0, 255.0)
    assert np.array_equal(imp.plane(z=1), np.array([[0, 2], [1, 3]], dtype=np.uint8))
    assert np.array_equal(imp.plane(z=2), np.array([[0, 1], [2, 3]], dtype=np.uint8))

    # `Converter().run("8-bit Color")` clamps number to 2..256 via `_get_number`
    macro.batch_mode = True
    big = ImagePlus.from_array(
        "clamp_lo",
        np.stack([_pack([[(255, 0, 0), (0, 255, 0)], [(0, 0, 255), (255, 255, 0)]]),
                  _pack([[(0, 255, 255), (255, 0, 255)], [(10, 20, 30), (200, 150, 100)]])]),
        image_type=COLOR_RGB,
    )
    WindowManager.set_current_image(big)
    macro.set_options("number=1")
    Converter().run("8-bit Color")
    assert big.image_type == COLOR_256
    assert len(big.color_model.palette) == 2

    big2 = ImagePlus.from_array(
        "clamp_hi",
        np.stack([_pack([[(255, 0, 0), (0, 255, 0)], [(0, 0, 255), (255, 255, 0)]]),
                  _pack([[(0, 255, 255), (255, 0, 255)], [(10, 20, 30), (200, 150, 100)]])]),
        image_type=COLOR_RGB,
    )
    WindowManager.set_current_image(big2)
    macro.set_options("number=999")
    Converter().run("8-bit Color")
    assert big2.image_type == COLOR_256
    assert 2 <= len(big2.color_model.palette) <= 256


# ---------------------------------------------------------------------------
# 5. Subprocess isolation check: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_no_pyside6_imported_in_clean_process():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import color_processor, macro\n"
        "from pyfiji.ij1.color_space_converter import ColorSpaceConverter\n"
        "from pyfiji.ij1.image_converter import ImageConverter\n"
        "from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus\n"
        "from pyfiji.ij1.stack_converter import StackConverter\n"
        "macro.batch_mode = True\n"
        "px = np.array([[0xFF804020, 0xFF0AC896]], dtype=np.uint32)\n"
        "imp = ImagePlus.from_array('p', px.copy(), image_type=COLOR_RGB)\n"
        "lab = ColorSpaceConverter().rgb_to_lab_image(imp)\n"
        "ColorSpaceConverter().lab_to_rgb_image(lab)\n"
        "ImageConverter(imp).convert_to_lab()\n"
        "st = ImagePlus.from_array('st', np.stack([px, px]), image_type=COLOR_RGB)\n"
        "StackConverter(st).convert_to_hsb_hyperstack()\n"
        "st2 = ImagePlus.from_array('st2', np.stack([px, px]), image_type=COLOR_RGB)\n"
        "StackConverter(st2).convert_to_indexed_color(4)\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
