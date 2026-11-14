"""Tests for `ImageConverter.convert_to_rgb_stack`, `convert_to_hsb`, and `convert_to_hsb32`."""
from __future__ import annotations

import hashlib

import numpy as np
import pytest

from pyfiji.ij1 import composite_image, image_stack, prefs
from pyfiji.ij1.converter import Converter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import ImageConverter, UnsupportedConversion
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.undo import NOTHING, TYPE_CONVERSION, Undo
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_world():
    prefs.reset()
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    yield
    WindowManager.reset()
    Undo.setup(NOTHING, None)


def _pack(rgb_rows: list[list[tuple[int, int, int]]], alpha: int = 0xFF) -> np.ndarray:
    arr = np.empty((len(rgb_rows), len(rgb_rows[0])), dtype=np.uint32)
    for y, row in enumerate(rgb_rows):
        for x, (r, g, b) in enumerate(row):
            arr[y, x] = (alpha << 24) | (r << 16) | (g << 8) | b
    return arr


def _make_probe_rgb() -> ImagePlus:
    """The 4x2 RGB specimen probed against ij-1.54p.jar under headless jjs."""
    pixels = _pack([
        [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)],
        [(128, 128, 128), (200, 200, 200), (255, 127, 64), (17, 99, 201)],
    ])
    return ImagePlus.from_array("probe", pixels, image_type=COLOR_RGB)


def _make_lattice_rgb() -> ImagePlus:
    """5120-pixel RGB ramp + 17-step cube probed under headless jjs."""
    px = []
    for r in range(0, 256, 17):
        for g in range(0, 256, 17):
            for b in range(0, 256, 17):
                px.append(0xFF000000 | (r << 16) | (g << 8) | b)
    for v in range(256):
        px.extend([
            0xFF000000 | (v << 16) | (v << 8) | v,
            0xFF000000 | (v << 16),
            0xFF000000 | (v << 8),
            0xFF000000 | v,
        ])
    arr = np.array(px, dtype=np.uint32).reshape(1, len(px))
    return ImagePlus.from_array("lattice", arr, image_type=COLOR_RGB)


@pytest.mark.parametrize("method", [
    "convert_to_rgb_stack",
    "convert_to_hsb",
    "convert_to_hsb32",
])
@pytest.mark.parametrize("image_type,dtype", [
    (GRAY8, np.uint8),
    (GRAY16, np.uint16),
    (GRAY32, np.float32),
    (COLOR_256, np.uint8),
])
def test_non_rgb_inputs_raise_image_must_be_rgb(method, image_type, dtype):
    imp = ImagePlus.from_array("non_rgb", np.zeros((3, 4), dtype=dtype),
                               image_type=image_type)
    with pytest.raises(UnsupportedConversion, match="Image must be RGB"):
        getattr(ImageConverter(imp), method)()


def test_convert_to_rgb_stack_matches_ij1():
    imp = _make_probe_rgb()
    imp.set_display_range(10, 200)

    ImageConverter(imp).convert_to_rgb_stack()

    assert imp.image_type == GRAY8
    assert imp.bit_depth() == 8
    assert imp.dimensions() == (4, 2, 3, 1, 1)
    assert imp.stack_size() == 3
    assert imp.display_range() == (0.0, 255.0)
    assert imp.composite is False
    assert imp.is_inverted_lut() is False
    assert imp.current_slice == 1
    assert imp.position == (1, 1, 1)

    st = image_stack.stack_of(imp)
    assert [st.get_slice_label(i) for i in (1, 2, 3)] == ["Red", "Green", "Blue"]
    assert st.is_rgb() is True
    assert st.is_hsb() is False
    assert st.is_hsb32() is False

    np.testing.assert_array_equal(
        st.get_pixels(1), np.array([[0, 255, 0, 0], [128, 200, 255, 17]], dtype=np.uint8))
    np.testing.assert_array_equal(
        st.get_pixels(2), np.array([[0, 0, 255, 0], [128, 200, 127, 99]], dtype=np.uint8))
    np.testing.assert_array_equal(
        st.get_pixels(3), np.array([[0, 0, 0, 255], [128, 200, 64, 201]], dtype=np.uint8))


def test_convert_to_rgb_stack_drops_alpha_and_sets_composite_grayscale():
    pixels = _pack([[(10, 20, 30), (40, 50, 60)]], alpha=0x12)
    imp = ImagePlus.from_array("alpha", pixels, image_type=COLOR_RGB)
    imp.composite = True
    imp.display_mode = composite_image.COLOR

    ImageConverter(imp).convert_to_rgb_stack()

    assert imp.display_mode == composite_image.GRAYSCALE
    assert imp.is_inverted_lut() is False
    st = image_stack.stack_of(imp)
    np.testing.assert_array_equal(st.get_pixels(1), np.array([[10, 40]], dtype=np.uint8))
    np.testing.assert_array_equal(st.get_pixels(2), np.array([[20, 50]], dtype=np.uint8))
    np.testing.assert_array_equal(st.get_pixels(3), np.array([[30, 60]], dtype=np.uint8))


def test_convert_to_hsb_matches_ij1_pixels_and_edges():
    imp = _make_probe_rgb()
    imp.set_display_range(10, 200)

    ImageConverter(imp).convert_to_hsb()

    assert imp.image_type == GRAY8
    assert imp.bit_depth() == 8
    assert imp.dimensions() == (4, 2, 3, 1, 1)
    assert imp.stack_size() == 3
    assert imp.display_range() == (0.0, 255.0)
    assert imp.composite is False
    assert imp.get_prop("HSB_Stack") is None

    st = image_stack.stack_of(imp)
    assert [st.get_slice_label(i) for i in (1, 2, 3)] == [
        "Hue", "Saturation", "Brightness"]
    assert st.is_hsb() is True
    assert st.is_rgb() is False
    assert st.is_hsb32() is False

    np.testing.assert_array_equal(
        st.get_pixels(1), np.array([[0, 0, 85, 170], [0, 0, 14, 151]], dtype=np.uint8))
    np.testing.assert_array_equal(
        st.get_pixels(2), np.array([[0, 255, 255, 255], [0, 0, 191, 233]], dtype=np.uint8))
    np.testing.assert_array_equal(
        st.get_pixels(3), np.array([[0, 255, 255, 255], [128, 200, 255, 201]], dtype=np.uint8))

    # Edge values probing tie-breaks, truncation (byte)((int)(hsb*255.0)), and near-gray
    edge_px = _pack([[
        (1, 2, 3), (255, 255, 0), (0, 255, 255), (255, 0, 255),
        (254, 255, 254), (199, 200, 200), (255, 255, 255), (64, 128, 192),
    ]])
    edge_imp = ImagePlus.from_array("edge", edge_px, image_type=COLOR_RGB)
    ImageConverter(edge_imp).convert_to_hsb()
    edge_st = image_stack.stack_of(edge_imp)
    np.testing.assert_array_equal(
        edge_st.get_pixels(1), np.array([[148, 42, 127, 212, 85, 127, 0, 148]], dtype=np.uint8))
    np.testing.assert_array_equal(
        edge_st.get_pixels(2), np.array([[170, 255, 255, 255, 1, 1, 0, 170]], dtype=np.uint8))
    np.testing.assert_array_equal(
        edge_st.get_pixels(3), np.array([[3, 255, 255, 255, 255, 200, 255, 192]], dtype=np.uint8))


def test_convert_to_hsb_and_hsb32_5120_lattice_sha256_match_ij1():
    imp8 = _make_lattice_rgb()
    ImageConverter(imp8).convert_to_hsb()
    st8 = image_stack.stack_of(imp8)
    assert hashlib.sha256(st8.get_pixels(1).tobytes()).hexdigest() == (
        "f446a19145ffc930330b60d3f992a8d6945b7b0f053f5abb0ac83f54d56abeef")
    assert hashlib.sha256(st8.get_pixels(2).tobytes()).hexdigest() == (
        "d67d067dbfe9bc69a37b5754025c5bfdf6e496a69eb6f3285f9f035b55dc4131")
    assert hashlib.sha256(st8.get_pixels(3).tobytes()).hexdigest() == (
        "d6d14fcfde48dc824610a4d4ec3af1fab6ada74735a06f1e1ab9d1c1e66fef7b")

    imp32 = _make_lattice_rgb()
    ImageConverter(imp32).convert_to_hsb32()
    st32 = image_stack.stack_of(imp32)
    assert hashlib.sha256(st32.get_pixels(1).tobytes()).hexdigest() == (
        "c24d361c10542c735034cb615c66d0a6f38d84fc3bcba34384373e86161e53dc")
    assert hashlib.sha256(st32.get_pixels(2).tobytes()).hexdigest() == (
        "a02a0aefffe220cd895940c0ef189f4bf129bc018c311af0db84ce9ae16fd566")
    assert hashlib.sha256(st32.get_pixels(3).tobytes()).hexdigest() == (
        "f04bc43d07ccd128cf53750894a3ef3843f434ecfa2effb5cc9baeb16d73c1fe")


def test_convert_to_hsb32_matches_ij1_bits_and_display_range():
    imp = _make_probe_rgb()
    imp.set_display_range(10, 200)

    ImageConverter(imp).convert_to_hsb32()

    assert imp.image_type == GRAY32
    assert imp.bit_depth() == 32
    assert imp.dimensions() == (4, 2, 3, 1, 1)
    assert imp.stack_size() == 3
    assert imp.composite is False

    # IJ1 scans Hue (slice 1) for min/max and keeps it across slice switches.
    assert imp.display_range() == (0.0, pytest.approx(0.6666666865348816, rel=0, abs=0))
    for s in (1, 2, 3):
        imp.set_slice(s)
        assert imp.display_range() == (0.0, pytest.approx(0.6666666865348816, rel=0, abs=0))

    st = image_stack.stack_of(imp)
    assert [st.get_slice_label(i) for i in (1, 2, 3)] == [
        "Hue", "Saturation", "Brightness"]
    assert st.is_hsb32() is True
    assert st.is_hsb() is False
    assert st.is_rgb() is False

    # Exact IEEE-754 float32 bit patterns measured in probe_rgb_hsb.js
    np.testing.assert_array_equal(
        st.get_pixels(1).view(np.uint32),
        np.array([[0x0, 0x0, 0x3EAAAAAB, 0x3F2AAAAB],
                  [0x0, 0x0, 0x3D612C3B, 0x3F17A6F5]], dtype=np.uint32),
    )
    np.testing.assert_array_equal(
        st.get_pixels(2).view(np.uint32),
        np.array([[0x0, 0x3F800000, 0x3F800000, 0x3F800000],
                  [0x0, 0x0, 0x3F3FBFC0, 0x3F6A5927]], dtype=np.uint32),
    )
    np.testing.assert_array_equal(
        st.get_pixels(3).view(np.uint32),
        np.array([[0x0, 0x3F800000, 0x3F800000, 0x3F800000],
                  [0x3F008081, 0x3F48C8C9, 0x3F800000, 0x3F49C9CA]], dtype=np.uint32),
    )


def test_convert_to_hsb32_all_gray_has_zero_display_range_on_all_slices():
    pixels = _pack([[(50, 50, 50), (100, 100, 100)]])
    imp = ImagePlus.from_array("gray_rgb", pixels, image_type=COLOR_RGB)
    ImageConverter(imp).convert_to_hsb32()

    for s in (1, 2, 3):
        imp.set_slice(s)
        assert imp.display_range() == (0.0, 0.0)


@pytest.mark.parametrize("method", [
    "convert_to_rgb_stack",
    "convert_to_hsb",
    "convert_to_hsb32",
])
def test_trim_processor_clears_paste_snapshot_when_unlocked(method):
    imp = _make_probe_rgb()
    roi = Roi(0, 0, 2, 2)
    roi.paste_snapshot = np.zeros((2, 4), dtype=np.uint32)
    imp.roi = roi

    getattr(ImageConverter(imp), method)()

    assert roi.paste_snapshot is None


@pytest.mark.parametrize("label,expected_labels,expected_bd", [
    ("RGB Stack", ["Red", "Green", "Blue"], 8),
    ("HSB Stack", ["Hue", "Saturation", "Brightness"], 8),
    ("HSB (32-bit)", ["Hue", "Saturation", "Brightness"], 32),
])
def test_converter_run_single_plane_rgb_menu_commands(label, expected_labels, expected_bd):
    imp = _make_probe_rgb()
    roi = Roi(1, 0, 2, 2)
    imp.roi = roi
    WindowManager.set_current_image(imp)
    Undo.setup(TYPE_CONVERSION, imp)

    Converter().run(label)

    assert imp.bit_depth() == expected_bd
    assert imp.dimensions() == (4, 2, 3, 1, 1)
    assert imp.slice_labels == expected_labels
    assert imp.roi is roi
    assert Undo.what == NOTHING
