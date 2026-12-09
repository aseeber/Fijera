"""Acceptance tests for Batch 32 brief B32-1:
bicubic resize/scale, resizeLinearly, ColorProcessor.setMinAndMax / RGB_SCALE,
and MaximumFinder completion (0 NotTranscribed raises remaining).
"""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import color_processor, image_plus, image_processor, maximum_finder, prefs, roi
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.image_processor import BICUBIC, BILINEAR, Plane

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _gray8_6x5() -> Plane:
    arr = (np.arange(30, dtype=np.uint8).reshape(5, 6) * 8)
    return Plane(arr, GRAY8)


def _gray16_6x5() -> Plane:
    arr = (np.arange(30, dtype=np.uint16).reshape(5, 6) * 1500)
    return Plane(arr, GRAY16)


def _gray32_6x5() -> Plane:
    arr = (np.arange(30, dtype=np.float32).reshape(5, 6) * np.float32(1.5)
           - np.float32(10.0))
    return Plane(arr, GRAY32)


def _rgb_6x5() -> Plane:
    pix = []
    for i in range(30):
        a = 0x00 if i == 0 else 0xFF
        pix.append((a << 24) | ((i * 7) << 16) | ((255 - i * 5) << 8) | (i * 3))
    arr = np.array(pix, dtype=np.uint32).reshape(5, 6)
    return Plane(arr, COLOR_RGB)


@pytest.fixture(autouse=True)
def _restore_mf_globals(sample_row_state):
    saved_mf = (
        maximum_finder.TOLERANCE,
        maximum_finder.STRICT,
        maximum_finder.OUTPUT_TYPE,
        maximum_finder.DIALOG_OUTPUT_TYPE,
        maximum_finder.USE_MIN_THRESHOLD,
        maximum_finder.LIGHT_BACKGROUND,
        maximum_finder.EXCLUDE_ON_EDGES,
    )
    saved_prev_roi = roi.previous_roi
    saved_full16 = prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS)
    yield
    (
        maximum_finder.TOLERANCE,
        maximum_finder.STRICT,
        maximum_finder.OUTPUT_TYPE,
        maximum_finder.DIALOG_OUTPUT_TYPE,
        maximum_finder.USE_MIN_THRESHOLD,
        maximum_finder.LIGHT_BACKGROUND,
        maximum_finder.EXCLUDE_ON_EDGES,
    ) = saved_mf
    roi.previous_roi = saved_prev_roi
    prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, saved_full16)


# ===========================================================================
# 1. resize_linearly on 1xN and Nx1 planes (against ij-1.54p.jar)
# ===========================================================================

def test_resize_linearly_matches_ij1_oracle_across_types():
    b1x8 = Plane(np.array([10, 20, 35, 50, 80, 120, 200, 250], dtype=np.uint8).reshape(8, 1), GRAY8)
    assert image_processor.resize(b1x8, 1, 4, None, BILINEAR).pixels.ravel().tolist() == [10, 40, 107, 250]
    assert image_processor.resize(b1x8, 1, 15, None, BILINEAR).pixels.ravel().tolist() == [
        10, 15, 20, 28, 35, 43, 50, 65, 80, 100, 120, 160, 200, 225, 250,
    ]
    assert image_processor.resize(b1x8, 3, 4, None, BILINEAR).pixels.ravel().tolist() == [
        10, 10, 10, 40, 40, 40, 107, 107, 107, 250, 250, 250,
    ]
    # 1x8 with ROI ignores ROI inside resizeLinearly, matching ij1
    assert image_processor.resize(b1x8, 1, 2, (0, 2, 1, 4), BILINEAR).pixels.ravel().tolist() == [10, 250]
    # 1x8 -> 2x1 hits scale=+Inf -> NaN -> 0 on byte
    assert image_processor.resize(b1x8, 2, 1, None, BILINEAR).pixels.ravel().tolist() == [0, 0]

    b8x1 = Plane(np.array([10, 20, 35, 50, 80, 120, 200, 250], dtype=np.uint8).reshape(1, 8), GRAY8)
    assert image_processor.resize(b8x1, 4, 1, None, BICUBIC).pixels.ravel().tolist() == [10, 40, 107, 250]
    assert image_processor.resize(b8x1, 15, 3, None, BICUBIC).pixels.ravel().tolist() == [
        10, 15, 20, 28, 35, 43, 50, 65, 80, 100, 120, 160, 200, 225, 250,
    ] * 3
    assert image_processor.resize(b8x1, 1, 2, None, BICUBIC).pixels.ravel().tolist() == [0, 0]

    # 1x1 -> 3x2
    b1x1 = Plane(np.array([[77]], dtype=np.uint8), GRAY8)
    assert image_processor.resize(b1x1, 3, 2, None, BILINEAR).pixels.ravel().tolist() == [77] * 6

    # 16-bit 1x8
    s1x8 = Plane((np.arange(8, dtype=np.uint16) * 5000 + 100).reshape(8, 1), GRAY16)
    assert image_processor.resize(s1x8, 1, 5, None, BILINEAR).pixels.ravel().tolist() == [
        100, 8850, 17600, 26350, 35100,
    ]

    # 32-bit 8x1
    f8x1 = Plane(np.array([0.5, 1.25, -3.5, 10.0, 20.5, 30.0, 40.25, 50.0], dtype=np.float32).reshape(1, 8), GRAY32)
    assert image_processor.resize(f8x1, 5, 2, None, BICUBIC).pixels.ravel().tolist() == [
        0.5, -2.3125, 15.25, 32.5625, 50.0,
        0.5, -2.3125, 15.25, 32.5625, 50.0,
    ]

    # RGB 1x4 -> 2x6 (setChannel keeps alpha 0)
    c1x4 = Plane(np.array([0x11223344, 0x55667788, 0x99AABBCC, 0xDDEEFF00], dtype=np.uint32).reshape(4, 1), COLOR_RGB)
    expected_rgb = [
        0x00223344, 0x00223344,
        0x004B5C6D, 0x004B5C6D,
        0x00748596, 0x00748596,
        0x009CADBE, 0x009CADBE,
        0x00C5D67A, 0x00C5D67A,
        0x00EEFF00, 0x00EEFF00,
    ]
    assert image_processor.resize(c1x4, 2, 6, None, BILINEAR).pixels.ravel().tolist() == expected_rgb


# ===========================================================================
# 2. Bicubic resize & scale across GRAY8, GRAY16, GRAY32, COLOR_RGB
# ===========================================================================

def test_bicubic_resize_matches_ij1_oracle_all_types():
    got_b9x8 = image_processor.resize(_gray8_6x5(), 9, 8, None, BICUBIC)
    assert got_b9x8.pixels.ravel().tolist() == [
        0, 3, 9, 14, 19, 25, 30, 35, 40,
        18, 21, 27, 32, 37, 43, 48, 53, 58,
        48, 51, 57, 62, 67, 73, 78, 83, 88,
        78, 81, 87, 92, 97, 103, 108, 113, 118,
        108, 111, 117, 122, 127, 133, 138, 143, 148,
        138, 141, 147, 152, 157, 163, 168, 173, 178,
        168, 171, 177, 182, 187, 193, 198, 203, 208,
        192, 195, 201, 206, 211, 217, 222, 227, 232,
    ]

    got_b4x3 = image_processor.resize(_gray8_6x5(), 4, 3, None, BICUBIC)
    assert got_b4x3.pixels.ravel().tolist() == [0, 10, 22, 34, 68, 78, 90, 102, 148, 158, 170, 182]

    got_s9x8 = image_processor.resize(_gray16_6x5(), 9, 8, None, BICUBIC)
    assert got_s9x8.pixels.ravel().tolist() == [
        0, 625, 1625, 2625, 3625, 4625, 5625, 6625, 7499,
        3375, 4000, 5000, 6000, 7000, 8000, 9000, 10000, 10874,
        9000, 9625, 10625, 11625, 12625, 13625, 14625, 15625, 16499,
        14625, 15250, 16250, 17250, 18250, 19250, 20250, 21250, 22124,
        20250, 20875, 21875, 22875, 23875, 24875, 25875, 26875, 27749,
        25875, 26500, 27500, 28500, 29500, 30500, 31500, 32500, 33374,
        31500, 32125, 33125, 34125, 35125, 36125, 37125, 38125, 38999,
        35991, 36616, 37616, 38616, 39616, 40616, 41616, 42616, 43490,
    ]

    got_f9x8 = image_processor.resize(_gray32_6x5(), 9, 8, None, BICUBIC)
    expected_f9x8 = np.array([
        -10, -9.375, -8.375, -7.375, -6.375, -5.375, -4.375, -3.375, -2.501499891281128,
        -6.625, -6, -5, -4, -3, -2, -1, 4.440892098500626e-16, 0.8734999895095825,
        -1, -0.375, 0.625, 1.625, 2.625, 3.625, 4.625, 5.625, 6.498499870300293,
        4.625, 5.25, 6.25, 7.25, 8.25, 9.25, 10.25, 11.25, 12.123499870300293,
        10.25, 10.875, 11.875, 12.875, 13.875, 14.875, 15.875, 16.875, 17.74850082397461,
        15.875, 16.5, 17.5, 18.5, 19.5, 20.5, 21.5, 22.5, 23.37350082397461,
        21.5, 22.125, 23.125, 24.125, 25.125, 26.125, 27.125, 28.125, 28.99850082397461,
        25.990999221801758, 26.615999221801758, 27.615999221801758, 28.615999221801758,
        29.615999221801758, 30.615999221801758, 31.615999221801758, 32.61600112915039,
        33.489498138427734,
    ], dtype=np.float32)
    assert np.allclose(got_f9x8.pixels.ravel(), expected_f9x8, atol=1e-6, rtol=1e-6)

    got_c9x8 = image_processor.resize(_rgb_6x5(), 9, 8, None, BICUBIC)
    expected_c_hex = [
        "ff00ff00", "ff03fd01", "ff08fa03", "ff0cf605", "ff11f307", "ff16f009", "ff1aec0b", "ff1fe90d", "ff23e60f",
        "ff10f407", "ff13f208", "ff17ee0a", "ff1ceb0c", "ff21e80e", "ff25e410", "ff2ae112", "ff2fde14", "ff33db16",
        "ff2ae112", "ff2ddf13", "ff32dc15", "ff36d817", "ff3bd519", "ff40d21b", "ff44ce1d", "ff49cb1f", "ff4dc821",
        "ff44ce1d", "ff47cc1e", "ff4cc920", "ff50c522", "ff55c224", "ff5abf27", "ff5ebb28", "ff63b82b", "ff67b52c",
        "ff5fbc29", "ff61b92a", "ff66b62c", "ff6bb32e", "ff6faf30", "ff74ac32", "ff79a934", "ff7da536", "ff81a337",
        "ff79a934", "ff7ca735", "ff80a337", "ff85a039", "ff8a9d3b", "ff8e993d", "ff93963f", "ff989341", "ff9c9043",
        "ff93963f", "ff969440", "ff9b9142", "ff9f8d44", "ffa48a46", "ffa98748", "ffad834a", "ffb2804c", "ffb67d4e",
        "ffa88748", "ffab8549", "ffb0824b", "ffb47e4d", "ffb97b4f", "ffbe7851", "ffc27453", "ffc77155", "ffcb6e57",
    ]
    assert got_c9x8.pixels.ravel().tolist() == [int(h, 16) for h in expected_c_hex]


def test_bicubic_scale_matches_ij1_oracle_all_types():
    got_b_down = image_processor.scale(_gray8_6x5(), 0.6, 0.7, None, BICUBIC, background=42.0)
    assert got_b_down.pixels.ravel().tolist() == [
        42, 42, 42, 42, 42, 42,
        42, 17, 28, 41, 54, 42,
        42, 86, 96, 110, 123, 42,
        42, 154, 165, 178, 192, 42,
        42, 192, 203, 216, 229, 42,
    ]

    # Inverted LUT 8-bit with unset background pads with 0 on scale:903
    inv_lut = image_processor.invert_lut(image_plus.ImagePlus.from_array("inv", _gray8_6x5().pixels).luts[0])
    inv_plane = _gray8_6x5().like(_gray8_6x5().pixels, image_type=COLOR_256, palette=inv_lut.palette)
    got_inv = image_processor.scale(inv_plane, 0.6, 0.7, None, BICUBIC)
    assert got_inv.pixels.ravel().tolist() == [
        0, 0, 0, 0, 0, 0,
        0, 17, 28, 41, 54, 0,
        0, 86, 96, 110, 123, 0,
        0, 154, 165, 178, 192, 0,
        0, 192, 203, 216, 229, 0,
    ]

    got_b_up = image_processor.scale(_gray8_6x5(), 1.5, 1.5, None, BICUBIC)
    assert got_b_up.pixels.ravel().tolist() == [
        48, 53, 59, 64, 69, 75, 80, 85, 91, 96, 101, 107,
        112, 117, 123, 128, 133, 139, 144, 149, 155, 160, 165, 171,
        176, 181, 187, 192, 197, 203,
    ]

    # ShortProcessor.scale:846 and FloatProcessor.scale:805 do NOT propagate bgValue to ip2 (0.0)
    got_s_down = image_processor.scale(_gray16_6x5(), 0.6, 0.7, None, BICUBIC, background=42.0)
    assert got_s_down.pixels.ravel().tolist() == [
        0, 0, 0, 0, 0, 0,
        0, 3214, 5214, 7714, 10214, 0,
        0, 16071, 18071, 20571, 23071, 0,
        0, 28929, 30929, 33429, 35929, 0,
        0, 35991, 37991, 40491, 42991, 0,
    ]

    got_f_down = image_processor.scale(_gray32_6x5(), 0.6, 0.7, None, BICUBIC, background=42.0)
    expected_f_down = np.array([
        0, 0, 0, 0, 0, 0,
        0, -6.785714149475098, -4.785714149475098, -2.2857143878936768, 0.2142857164144516, 0,
        0, 6.0714287757873535, 8.071428298950195, 10.571428298950195, 13.071428298950195, 0,
        0, 18.928571701049805, 20.928571701049805, 23.428571701049805, 25.928571701049805, 0,
        0, 25.990999221801758, 27.990999221801758, 30.490999221801758, 32.99100112915039, 0,
    ], dtype=np.float32)
    assert np.allclose(got_f_down.pixels.ravel(), expected_f_down, atol=1e-6, rtol=1e-6)

    got_c_down = image_processor.scale(_rgb_6x5(), 0.6, 0.7, None, BICUBIC, background=0x00112233)
    expected_c_down = [
        "ff112233", "ff112233", "ff112233", "ff112233", "ff112233", "ff112233",
        "ff112233", "ff0ff406", "ff18ee0a", "ff24e50f", "ff30dd14", "ff112233",
        "ff112233", "ff4bc920", "ff54c324", "ff60ba29", "ff6cb22e", "ff112233",
        "ff112233", "ff879f3a", "ff90983e", "ff9c9043", "ffa88748", "ff112233",
        "ff112233", "ffa88748", "ffb1804c", "ffbd7851", "ffc97056", "ff112233",
    ]
    assert got_c_down.pixels.ravel().tolist() == [int(h, 16) for h in expected_c_down]

    got_c_up = image_processor.scale(_rgb_6x5(), 1.5, 1.5, None, BICUBIC)
    expected_c_up = [
        "ff2ae112", "ff2fde14", "ff33da16", "ff38d718", "ff3dd41a", "ff41d01c",
        "ff46cd1e", "ff4bca20", "ff4fc622", "ff54c324", "ff59c026", "ff5dbc28",
        "ff62b92a", "ff67b62c", "ff6bb22e", "ff70af30", "ff75ac32", "ff79a834",
        "ff7ea536", "ff83a238", "ff879e3a", "ff8c9b3c", "ff91983e", "ff959440",
        "ff9a9142", "ff9f8e44", "ffa38a46", "ffa88748", "ffad844a", "ffb1804c",
    ]
    assert got_c_up.pixels.ravel().tolist() == [int(h, 16) for h in expected_c_up]


# ===========================================================================
# 3. ColorProcessor.setMinAndMax on Plane & image_processor.set_min_and_max
# ===========================================================================

def test_color_processor_set_min_and_max_matches_ij1_oracle():
    src = Plane(np.array([[0x00051020, 0xFF326496, 0xFFC8E0FF, 0xFF000000]], dtype=np.uint32), COLOR_RGB)

    r1 = color_processor.set_min_and_max(src, 10.5, 200.7)
    assert (r1.dmin, r1.dmax) == (10.0, 200.0)
    assert r1.pixels.ravel().tolist() == [0xFF00081D, 0xFF3579BC, 0xFFFFFFFF, 0xFF000000]

    # (0, 0) on ColorProcessor runs the ramp (lut[0]=0, lut[1..255]=255), NOT resetMinAndMax
    r00 = image_processor.set_min_and_max(src, 0.0, 0.0)
    assert (r00.dmin, r00.dmax) == (0.0, 0.0)
    assert r00.pixels.ravel().tolist() == [0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFF000000]

    req = image_processor.set_min_and_max(src, 100.0, 100.0)
    assert (req.dmin, req.dmax) == (100.0, 100.0)
    assert req.pixels.ravel().tolist() == [0xFF000000, 0xFF0000FF, 0xFFFFFFFF, 0xFF000000]

    rinv = image_processor.set_min_and_max(src, 200.0, 100.0)
    assert rinv.pixels.ravel().tolist() == src.pixels.ravel().tolist()


# ===========================================================================
# 4. MaximumFinder remaining arms: lightBackground, Point Selection, threshold
# ===========================================================================

def test_maximum_finder_light_background_16_32_rgb():
    # 16-bit light background, both fullRange16bitInversions=False and True
    arr16 = np.full((7, 7), 1000, dtype=np.uint16)
    arr16[2, 2] = 100
    arr16[5, 5] = 200
    imp16 = ImagePlus.from_array("m16", arr16)
    maximum_finder.LIGHT_BACKGROUND = True
    maximum_finder.OUTPUT_TYPE = maximum_finder.POINT_SELECTION
    maximum_finder.TOLERANCE = 50.0
    mf = maximum_finder.MaximumFinder()
    mf.setup("", imp16)
    mf.run(imp16.processor())
    assert list(zip(imp16.roi.xs, imp16.roi.ys, strict=False)) == [(2, 2), (5, 5)]

    prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, True)
    imp16_full = ImagePlus.from_array("m16f", arr16)
    mf_full = maximum_finder.MaximumFinder()
    mf_full.setup("", imp16_full)
    mf_full.run(imp16_full.processor())
    assert list(zip(imp16_full.roi.xs, imp16_full.roi.ys, strict=False)) == [(2, 2), (5, 5)]

    # 32-bit light background
    arr32 = np.full((7, 7), 10.0, dtype=np.float32)
    arr32[4, 1] = -5.5
    arr32[1, 4] = 0.5
    imp32 = ImagePlus.from_array("m32", arr32)
    maximum_finder.TOLERANCE = 2.0
    mf32 = maximum_finder.MaximumFinder()
    mf32.setup("", imp32)
    mf32.run(imp32.processor())
    assert list(zip(imp32.roi.xs, imp32.roi.ys, strict=False)) == [(1, 4), (4, 1)]

    # RGB light background
    arr_rgb = np.full((7, 7), 0xFFF0F0F0, dtype=np.uint32)
    arr_rgb[3, 3] = 0xFF101010
    arr_rgb[1, 1] = 0xFF303030
    imp_rgb = ImagePlus.from_array("mrgb", arr_rgb, image_type=COLOR_RGB)
    maximum_finder.TOLERANCE = 20.0
    mf_rgb = maximum_finder.MaximumFinder()
    mf_rgb.setup("", imp_rgb)
    mf_rgb.run(imp_rgb.processor())
    assert list(zip(imp_rgb.roi.xs, imp_rgb.roi.ys, strict=False)) == [(3, 3), (1, 1)]


def test_maximum_finder_point_selection_save_roi_and_empty_maxima():
    arr = np.zeros((9, 9), dtype=np.uint8)
    arr[2, 2] = 200
    arr[6, 7] = 150
    imp = ImagePlus.from_array("pts", arr)
    prev_rect = roi.Roi(1, 1, 8, 8, type=roi.RECTANGLE)
    imp.set_roi(prev_rect)

    maximum_finder.TOLERANCE = 10.0
    maximum_finder.OUTPUT_TYPE = maximum_finder.POINT_SELECTION
    mf = maximum_finder.MaximumFinder()
    mf.setup("", imp)
    assert mf.run(imp.processor(), roi=prev_rect.bounds_rect()) is None
    assert roi.previous_roi is not None
    assert roi.previous_roi.type == prev_rect.type
    assert roi.previous_roi.bounds_rect() == prev_rect.bounds_rect()
    assert imp.roi is not None
    assert imp.roi.type == roi.POINT
    assert imp.roi.xs == (2, 7)
    assert imp.roi.ys == (2, 6)
    assert (imp.roi.x, imp.roi.y, imp.roi.width, imp.roi.height) == (2, 2, 6, 5)

    # Empty maxima list (flat plane) does not crash and leaves area ROI intact
    flat_imp = ImagePlus.from_array("flat", np.zeros((6, 6), dtype=np.uint8))
    area = roi.Roi(0, 0, 4, 4, type=roi.RECTANGLE)
    flat_imp.set_roi(area)
    mf_empty = maximum_finder.MaximumFinder()
    mf_empty.setup("", flat_imp)
    assert mf_empty.run(flat_imp.processor()) is None
    assert flat_imp.roi == area


def test_maximum_finder_use_min_threshold():
    arr = np.zeros((7, 7), dtype=np.uint8)
    arr[2, 2] = 200
    arr[5, 5] = 120
    arr[5, 1] = 50
    imp = ImagePlus.from_array("thr", arr)
    imp.set_threshold(100.0, 255.0, image_processor.NO_LUT_UPDATE)

    maximum_finder.TOLERANCE = 10.0
    maximum_finder.OUTPUT_TYPE = maximum_finder.POINT_SELECTION
    maximum_finder.USE_MIN_THRESHOLD = True
    mf = maximum_finder.MaximumFinder()
    mf.setup("", imp)
    mf.run(imp.processor())
    assert list(zip(imp.roi.xs, imp.roi.ys, strict=False)) == [(2, 2), (5, 5)]


# ===========================================================================
# 5. AST check, PySide6-free headless execution, and LF-only line endings
# ===========================================================================

def test_maximum_finder_has_zero_not_transcribed_raises():
    mf_path = ROOT / "src" / "pyfiji" / "ij1" / "maximum_finder.py"
    source = mf_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    raises = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc_name = ""
            if isinstance(node.exc, ast.Call):
                func = node.exc.func
                exc_name = getattr(func, "id", getattr(func, "attr", ""))
            elif isinstance(node.exc, ast.Name):
                exc_name = node.exc.id
            if "NotTranscribed" in exc_name:
                raises.append((node.lineno, exc_name))
    assert raises == [], f"Unexpected NotTranscribed raises: {raises}"


def test_b32_operations_do_not_import_pyside6():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    script = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import color_processor, image_processor, maximum_finder\n"
        "from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus\n"
        "from pyfiji.ij1.image_processor import BICUBIC, BILINEAR, Plane\n"
        "p8 = Plane(np.arange(30, dtype=np.uint8).reshape(5, 6), GRAY8)\n"
        "image_processor.resize(p8, 9, 8, None, BICUBIC)\n"
        "image_processor.scale(p8, 0.5, 0.5, None, BICUBIC)\n"
        "p1x8 = Plane(np.arange(8, dtype=np.uint8).reshape(8, 1), GRAY8)\n"
        "image_processor.resize(p1x8, 1, 4, None, BILINEAR)\n"
        "prgb = Plane(np.full((5, 6), 0xFF102030, dtype=np.uint32), COLOR_RGB)\n"
        "image_processor.set_min_and_max(prgb, 10.0, 200.0)\n"
        "image_processor.resize(prgb, 9, 8, None, BICUBIC)\n"
        "imp16 = ImagePlus.from_array('t', np.arange(25, dtype=np.uint16).reshape(5, 5))\n"
        "maximum_finder.LIGHT_BACKGROUND = True\n"
        "maximum_finder.OUTPUT_TYPE = maximum_finder.POINT_SELECTION\n"
        "mf = maximum_finder.MaximumFinder()\n"
        "mf.setup('', imp16)\n"
        "mf.run(imp16.processor())\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)


def test_b32_files_are_lf_only():
    for rel in (
        "src/pyfiji/ij1/image_processor.py",
        "src/pyfiji/ij1/color_processor.py",
        "src/pyfiji/ij1/maximum_finder.py",
        "tests/test_bicubic_maxfinder_b32.py",
    ):
        raw = (ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {rel}"
