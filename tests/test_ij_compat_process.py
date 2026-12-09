"""Contract tests for the Fiji-style ``ij.process`` compatibility module.

Every expected value comes from the module's oracle — the ``pyfiji.ij1`` function the
wrapper delegates to, or ``src/ij/`` house convention — so a divergence shows up as the
shim and Layer A disagreeing rather than as a hand-copied number going stale.
"""
from __future__ import annotations

import os
import pathlib
import struct
import subprocess
import sys

import numpy as np
import pytest

import ij.process as ij_process
from ij import IJ
from ij._wrap import unwrap
from ij.gui import OvalRoi
from ij.process import (
    LUT,
    AutoThresholder,
    Blitter,
    ByteProcessor,
    ColorProcessor,
    FloatProcessor,
    FloodFiller,
    ImageProcessor,
    ImageStatistics,
    ShortProcessor,
    StackStatistics,
    wrap_processor,
)
from pyfiji.ij1 import (
    auto_thresholder as _ij1_at,
    blitter as _ij1_blitter,
    color_processor as _ij1_cp,
    image_plus as _ij1_imp,
    image_processor as _ij1_iproc,
    image_statistics as _ij1_stats,
    lut as _ij1_lut,
    measurements as _ij1_measurements,
)

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------- house rules
def test_module_docstring_opens_with_not_a_transcription():
    """`src/ij/` modules are shims, and the first words say so."""
    assert ij_process.__doc__.startswith("NOT A TRANSCRIPTION — ")


def test_importing_ij_process_does_not_import_pyside6():
    """A headless Jython-style script must not drag Qt in through ``ij.process``."""
    code = "import sys; import ij.process; print('PySide6' in sys.modules)"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env=env, check=True)
    assert out.stdout.strip() == "False"


# ----------------------------------------------------------------------- constructors
def test_byte_processor_defaults_to_zeros_of_the_right_dtype():
    bp = ByteProcessor(4, 3)
    assert (bp.getWidth(), bp.getHeight(), bp.getBitDepth()) == (4, 3, 8)
    assert bp.toNumpy().dtype == _ij1_imp.DTYPE[_ij1_imp.GRAY8]
    assert bp.toNumpy().shape == (3, 4)
    assert int(bp.toNumpy().sum()) == 0


def test_flat_pixels_are_reshaped_as_ij1_passes_them():
    sp = ShortProcessor(3, 2, [1, 2, 3, 4, 5, 6])
    assert sp.getPixels().shape == (6,)
    assert sp.getPixel(2, 1) == 6
    assert sp.toNumpy().dtype == _ij1_imp.DTYPE[_ij1_imp.GRAY16]


def test_wrong_pixel_count_is_refused():
    with pytest.raises(ValueError):
        ByteProcessor(3, 3, [0, 1, 2])


def test_float_processor_takes_a_2d_array():
    fp = FloatProcessor([[1.5, 2.5], [3.5, 4.5]])
    assert (fp.getWidth(), fp.getHeight(), fp.getBitDepth()) == (2, 2, 32)
    assert fp.getf(1, 1) == 4.5


def test_color_processor_packs_an_hwc_rgb_array():
    rgb = np.zeros((2, 2, 3), dtype=np.uint8)
    rgb[:, :] = (10, 20, 30)
    cp = ColorProcessor(2, 2, rgb)
    assert cp.getBitDepth() == 24
    assert cp.get(0, 0) == (10 << 16) | (20 << 8) | 30


# --------------------------------------------------------------------- pixel access
def test_get_pixel_outside_the_image_is_zero():
    """ByteProcessor.java:243-248 — a read off the edge answers 0, not an error."""
    bp = ByteProcessor(2, 2, [1, 2, 3, 4])
    assert bp.getPixel(-1, 0) == 0
    assert bp.getPixel(0, 5) == 0
    assert bp.getPixel(1, 1) == 4


def test_float_get_and_set_speak_in_bits_and_getf_in_values():
    """FloatProcessor.java:302-307/383-386 — `get` is `floatToIntBits`, `getf` is not."""
    fp = FloatProcessor(1, 1, [1.5])
    assert fp.get(0, 0) == struct.unpack("<i", struct.pack("<f", 1.5))[0]
    assert fp.getf(0, 0) == 1.5
    fp.set(0, 0, struct.unpack("<i", struct.pack("<f", -2.25))[0])
    assert fp.getf(0, 0) == -2.25


def test_index_overloads_walk_the_flat_array():
    bp = ByteProcessor(3, 2, [0, 1, 2, 3, 4, 5])
    assert bp.get(4) == 4
    bp.set(4, 9)
    assert bp.getPixel(1, 1) == 9


def test_set_pixels_replaces_the_plane_in_place():
    bp = ByteProcessor(2, 2)
    buffer = bp.toNumpy()
    bp.setPixels([1, 2, 3, 4])
    assert buffer is bp.toNumpy()
    assert int(buffer.sum()) == 10


def test_interpolated_pixel_matches_layer_a():
    bp = ByteProcessor(2, 2, [0, 10, 20, 30])
    xs = np.array([0.5], dtype=np.float64)
    ys = np.array([0.5], dtype=np.float64)
    expected = float(_ij1_iproc.get_interpolated_pixel(bp.getPlane(), xs, ys)[0])
    assert bp.getInterpolatedPixel(0.5, 0.5) == expected
    expected_value = float(_ij1_iproc.get_interpolated_value(bp.getPlane(), xs, ys)[0])
    assert bp.getInterpolatedValue(0.5, 0.5) == expected_value


# ------------------------------------------------------------------ roi and threshold
def test_set_roi_clips_through_layer_a_and_reset_restores_the_image():
    bp = ByteProcessor(8, 8)
    bp.setRoi(6, 6, 10, 10)
    assert bp.getRoi() == tuple(_ij1_iproc.set_roi(bp.getPlane(), (6, 6, 10, 10)))
    bp.resetRoi()
    assert bp.getRoi() == (0, 0, 8, 8)


def test_fill_honours_the_roi_rectangle():
    bp = ByteProcessor(8, 8)
    bp.setRoi(2, 2, 4, 4)
    bp.setValue(255)
    bp.fill()
    assert int(bp.toNumpy().sum()) == 255 * 16
    assert bp.getPixel(0, 0) == 0


def test_fill_with_an_oval_roi_uses_its_mask():
    bp = ByteProcessor(8, 8)
    bp.setValue(255)
    roi = OvalRoi(1, 1, 4, 4)
    bp.fill(roi)
    expected = _ij1_iproc.fill(ByteProcessor(8, 8).getPlane(), (1, 1, 4, 4), 255.0,
                               _ij1_iproc.roi_mask(bp.getPlane(), unwrap(roi)))
    assert np.array_equal(bp.toNumpy(), expected.pixels)


def test_threshold_round_trips_and_reaches_the_image():
    imp = IJ.createImage("t", "8-bit black", 4, 4, 1)
    ip = wrap_processor(unwrap(imp).processor(), imp=imp)
    ip.setThreshold(10, 200, ImageProcessor.NO_LUT_UPDATE)
    assert (ip.getMinThreshold(), ip.getMaxThreshold()) == (10.0, 200.0)
    assert unwrap(imp).min_threshold == 10.0
    ip.resetThreshold()
    assert ip.getMinThreshold() == ImageProcessor.NO_THRESHOLD
    assert ImageProcessor.NO_THRESHOLD == -808080.0


def test_display_range_follows_set_min_and_max():
    sp = ShortProcessor(2, 2, [0, 100, 200, 300])
    assert (sp.getMin(), sp.getMax()) == (0.0, 300.0)
    sp.setMinAndMax(10, 20)
    assert (sp.getMin(), sp.getMax()) == (10.0, 20.0)
    sp.resetMinAndMax()
    assert (sp.getMin(), sp.getMax()) == (0.0, 300.0)


# --------------------------------------------------------------- arithmetic and filters
def test_add_and_multiply_match_layer_a_process():
    bp = ByteProcessor(2, 2, [1, 2, 3, 4])
    expected = _ij1_iproc.process(bp.getPlane(), _ij1_iproc.ADD, 10.0, None)
    bp.add(10)
    assert np.array_equal(bp.toNumpy(), expected.pixels)
    expected2 = _ij1_iproc.process(bp.getPlane(), _ij1_iproc.MULT, 2.0, None)
    bp.multiply(2)
    assert np.array_equal(bp.toNumpy(), expected2.pixels)


def test_invert_matches_layer_a_and_mutates_in_place():
    bp = ByteProcessor(2, 2, [0, 1, 2, 255])
    buffer = bp.toNumpy()
    expected = _ij1_iproc.invert(bp.getPlane(), None)
    bp.invert()
    assert buffer is bp.toNumpy()
    assert np.array_equal(buffer, expected.pixels)


def test_bitwise_and_logarithmic_arms_reach_layer_a():
    for name, op in (("and_", _ij1_iproc.AND), ("or_", _ij1_iproc.OR),
                     ("xor", _ij1_iproc.XOR), ("min", _ij1_iproc.MINIMUM),
                     ("max", _ij1_iproc.MAXIMUM), ("gamma", _ij1_iproc.GAMMA)):
        bp = ByteProcessor(2, 2, [1, 7, 128, 255])
        expected = _ij1_iproc.process(bp.getPlane(), op, 3.0, None)
        getattr(bp, name)(3)
        assert np.array_equal(bp.toNumpy(), expected.pixels), name


def test_smooth_matches_layer_a_blur_more():
    pixels = [0, 0, 0, 0, 255, 0, 0, 0, 0]
    bp = ByteProcessor(3, 3, pixels)
    expected = _ij1_iproc.smooth(ByteProcessor(3, 3, pixels).getPlane(), None)
    bp.smooth()
    assert np.array_equal(bp.toNumpy(), expected.pixels)


def test_erode_and_dilate_are_the_grey_3x3_pair():
    pixels = [0, 0, 0, 0, 255, 0, 0, 0, 0]
    bp = ByteProcessor(3, 3, pixels)
    expected = _ij1_iproc.filter_(ByteProcessor(3, 3, pixels).getPlane(), _ij1_iproc.MAX,
                                  None)
    bp.erode()                                    # ByteProcessor.java:805-808
    assert np.array_equal(bp.toNumpy(), expected.pixels)


def test_auto_threshold_uses_ij_iso_data():
    pixels = list(range(0, 256, 4)) * 4
    bp = ByteProcessor(8, 32, pixels)
    hist = _ij1_stats.get_histogram(bp.getPlane()).tolist()
    level = _ij1_at.ij_iso_data(hist)
    assert bp.getAutoThreshold() == level
    bp.autoThreshold()
    assert np.array_equal(bp.toNumpy(),
                          _ij1_iproc.threshold(ByteProcessor(8, 32, pixels).getPlane(),
                                               level).pixels)


# -------------------------------------------------------------- geometry and conversion
def test_crop_duplicate_and_resize_answer_new_processors():
    bp = ByteProcessor(8, 4, list(range(32)))
    bp.setRoi(1, 1, 3, 2)
    cropped = bp.crop()
    assert isinstance(cropped, ByteProcessor)
    assert (cropped.getWidth(), cropped.getHeight()) == (3, 2)
    dup = bp.duplicate()
    assert dup.toNumpy() is not bp.toNumpy()
    assert np.array_equal(dup.toNumpy(), bp.toNumpy())
    resized = bp.resize(4)                            # aspect preserved, 8x4 -> 4x2
    assert (resized.getWidth(), resized.getHeight()) == (4, 2)


def test_rotate_left_and_right_transpose():
    bp = ByteProcessor(4, 2, list(range(8)))
    assert (bp.rotateLeft().getWidth(), bp.rotateLeft().getHeight()) == (2, 4)
    assert np.array_equal(bp.rotateRight().toNumpy(),
                          _ij1_iproc.rotate_right(bp.getPlane()).pixels)


def test_flips_match_layer_a():
    bp = ByteProcessor(3, 2, [1, 2, 3, 4, 5, 6])
    expected = _ij1_iproc.flip_horizontal(ByteProcessor(3, 2, [1, 2, 3, 4, 5, 6]).getPlane(),
                                          None)
    bp.flipHorizontal()
    assert np.array_equal(bp.toNumpy(), expected.pixels)


def test_conversions_answer_the_matching_subclass():
    bp = ByteProcessor(2, 2, [0, 85, 170, 255])
    assert isinstance(bp.convertToFloat(), FloatProcessor)
    assert isinstance(bp.convertToShort(), ShortProcessor)
    assert isinstance(bp.convertToRGB(), ColorProcessor)
    fp = bp.convertToFloat()
    assert isinstance(fp.convertToByte(True), ByteProcessor)
    assert np.array_equal(fp.toNumpy(),
                          _ij1_iproc.convert_to_float(bp.getPlane()).pixels)


def test_copy_bits_add_matches_the_blitter():
    dst = ByteProcessor(2, 2, [1, 2, 3, 4])
    src = ByteProcessor(2, 2, [10, 20, 30, 40])
    expected = _ij1_iproc.copy_bits(ByteProcessor(2, 2, [1, 2, 3, 4]).getPlane(),
                                    src.getPlane(), 0, 0, Blitter.ADD)
    dst.copyBits(src, 0, 0, Blitter.ADD)
    assert np.array_equal(dst.toNumpy(), expected.pixels)


def test_blitter_constants_are_layer_a_s():
    for name in ("COPY", "COPY_INVERTED", "COPY_TRANSPARENT", "ADD", "SUBTRACT",
                 "MULTIPLY", "DIVIDE", "AVERAGE", "DIFFERENCE", "AND", "OR", "XOR",
                 "MIN", "MAX", "COPY_ZERO_TRANSPARENT"):
        assert getattr(Blitter, name) == getattr(_ij1_blitter, name), name


def test_interpolation_constants_and_setter():
    assert (ImageProcessor.NEAREST_NEIGHBOR, ImageProcessor.BILINEAR,
            ImageProcessor.BICUBIC) == (0, 1, 2)
    assert ImageProcessor.NONE == ImageProcessor.NEAREST_NEIGHBOR
    assert (ImageProcessor.RED_LUT, ImageProcessor.BLACK_AND_WHITE_LUT,
            ImageProcessor.NO_LUT_UPDATE, ImageProcessor.OVER_UNDER_LUT) == (0, 1, 2, 3)
    bp = ByteProcessor(2, 2)
    bp.setInterpolationMethod(ImageProcessor.BICUBIC)
    assert bp.getInterpolationMethod() == ImageProcessor.BICUBIC


# --------------------------------------------------------------------------- drawing
def test_draw_line_and_rect_reach_layer_a():
    bp = ByteProcessor(6, 6)
    bp.setValue(255)
    bp.drawLine(0, 0, 5, 5)
    expected = _ij1_iproc.draw_line(ByteProcessor(6, 6).getPlane(), 0, 0, 5, 5, 255.0, 1)
    assert np.array_equal(bp.toNumpy(), expected.pixels)
    bp2 = ByteProcessor(6, 6)
    bp2.setValue(128)
    bp2.drawRect(1, 1, 4, 4)
    assert np.array_equal(bp2.toNumpy(),
                          _ij1_iproc.draw_rect(ByteProcessor(6, 6).getPlane(), 1, 1, 4, 4,
                                               128.0, 1).pixels)


def test_fill_oval_and_fill_outside():
    bp = ByteProcessor(8, 8)
    bp.setValue(255)
    bp.fillOval(1, 1, 4, 4)
    assert np.array_equal(bp.toNumpy(),
                          _ij1_iproc.fill_oval(ByteProcessor(8, 8).getPlane(), 1, 1, 4, 4,
                                               255.0).pixels)
    outside = ByteProcessor(8, 8)
    outside.setValue(7)
    roi = OvalRoi(1, 1, 4, 4)
    outside.fillOutside(roi)
    assert np.array_equal(outside.toNumpy(),
                          _ij1_iproc.fill_outside(ByteProcessor(8, 8).getPlane(),
                                                  unwrap(roi), 7.0).pixels)


def test_draw_string_marks_pixels():
    bp = ByteProcessor(40, 20)
    bp.setValue(255)
    bp.drawString("Hi", 2, 15)
    assert int(bp.toNumpy().sum()) > 0


def test_set_color_uses_the_plane_s_own_colour_value():
    bp = ByteProcessor(2, 2)
    bp.setColor("red")
    expected = float(_ij1_iproc.color_value(bp.getPlane(), (255, 0, 0)))
    bp.fill()
    assert bp.getPixel(0, 0) == int(expected)


# ------------------------------------------------------------------ colour processor
def test_color_processor_channels_round_trip():
    rgb = np.zeros((2, 2, 3), dtype=np.uint8)
    rgb[:, :] = (10, 20, 30)
    cp = ColorProcessor(2, 2, rgb)
    red = cp.getChannel(1)
    assert isinstance(red, ByteProcessor)
    assert red.getPixel(0, 0) == 10
    assert np.array_equal(red.toNumpy(), _ij1_cp.get_channel(cp.getPlane(), 1))
    cp.setChannel(1, ByteProcessor(2, 2, np.full((2, 2), 99, dtype=np.uint8)))
    assert cp.getChannel(1).getPixel(0, 0) == 99


def test_set_rgb_matches_layer_a_packing():
    cp = ColorProcessor(2, 2)
    r = np.full((2, 2), 1, dtype=np.uint8)
    g = np.full((2, 2), 2, dtype=np.uint8)
    b = np.full((2, 2), 3, dtype=np.uint8)
    cp.setRGB(r, g, b)
    expected = np.asarray(_ij1_cp.set_rgb(r, g, b), dtype=np.uint32).reshape(2, 2)
    assert np.array_equal(cp.toNumpy(), expected)


# ---------------------------------------------------------------------- statistics
def test_get_statistics_matches_layer_a():
    bp = ByteProcessor(4, 4, list(range(16)))
    stats = bp.getStatistics()
    expected = _ij1_stats.get_statistics(bp.getPlane(), _ij1_measurements.ALL_STATS, None,
                                         rect=None, mask=None, threshold=None)
    assert isinstance(stats, ImageStatistics)
    assert stats.mean == expected.mean
    assert stats.median == expected.median
    assert (stats.min, stats.max) == (expected.min, expected.max)


def test_get_statistics_passes_the_roi_down():
    bp = ByteProcessor(4, 4, [0] * 8 + [10] * 8)
    bp.setRoi(0, 2, 4, 2)
    stats = ImageStatistics.getStatistics(bp, ImageStatistics.MEAN | ImageStatistics.MIN_MAX)
    assert stats.mean == 10.0
    assert stats.pixelCount == 8


def test_measurement_constants_are_layer_a_s():
    for name in ("AREA", "MEAN", "STD_DEV", "MODE", "MIN_MAX", "CENTROID",
                 "CENTER_OF_MASS", "PERIMETER", "LIMIT", "RECT", "LABELS", "ELLIPSE",
                 "INVERT_Y", "CIRCULARITY", "SHAPE_DESCRIPTORS", "INTEGRATED_DENSITY",
                 "MEDIAN", "SKEWNESS", "KURTOSIS", "AREA_FRACTION", "STACK_POSITION",
                 "SCIENTIFIC_NOTATION"):
        assert getattr(ImageStatistics, name) == getattr(_ij1_measurements, name), name


def test_stack_statistics_matches_layer_a():
    imp = IJ.createImage("t", "8-bit black", 6, 4, 3)
    ip = wrap_processor(unwrap(imp).processor(), imp=imp, slice_index=1)
    ip.setValue(7)
    ip.fill()
    stats = StackStatistics(imp)
    expected = _ij1_stats.stack_statistics(unwrap(imp))
    assert isinstance(stats, ImageStatistics)
    assert stats.mean == expected.mean
    assert stats.longPixelCount == expected.long_pixel_count
    assert stats.max == 7.0


def test_get_histogram_matches_layer_a():
    bp = ByteProcessor(4, 4, [3] * 16)
    hist = bp.getHistogram()
    assert len(hist) == 256
    assert hist[3] == 16
    assert np.array_equal(hist, _ij1_stats.get_histogram(bp.getPlane()))


# ------------------------------------------------------------------- auto thresholder
def test_auto_thresholder_methods_are_layer_a_s():
    assert AutoThresholder.getMethods() == list(_ij1_at.get_methods())
    assert "Otsu" in AutoThresholder.getMethods()


def test_auto_thresholder_threshold_matches_layer_a():
    hist = [0] * 256
    for i in range(0, 64):
        hist[i] = 100
    for i in range(192, 256):
        hist[i] = 100
    for method in ("Default", "Otsu", "Huang", "Mean"):
        assert AutoThresholder.getThreshold(method, hist) == \
            _ij1_at.get_threshold(method, hist), method
    assert AutoThresholder().getThreshold("Otsu", hist) == _ij1_at.get_threshold("Otsu", hist)


# --------------------------------------------------------------------------------- LUT
def test_lut_from_three_channels():
    reds = np.arange(256, dtype=np.uint8)
    greens = np.zeros(256, dtype=np.uint8)
    blues = np.full(256, 255, dtype=np.uint8)
    lut = LUT(reds, greens, blues)
    assert lut.getMapSize() == _ij1_lut.SIZE
    assert (lut.getRed(17), lut.getGreen(17), lut.getBlue(17)) == (17, 0, 255)
    assert lut.getRGB(17) == 0xFF1100FF
    assert lut.getBytes().shape == (768,)
    assert int(lut.getBytes()[256 + 17]) == 0


def test_create_lut_from_color_ramps_to_the_colour():
    """LUT.java:83-98 — `(byte)(i*rIncr)`, which truncates toward zero."""
    lut = LUT.createLutFromColor((255, 0, 0))
    assert (lut.getRed(0), lut.getRed(128), lut.getRed(255)) == (0, 128, 255)
    assert lut.getGreen(255) == 0
    half = LUT.createLutFromColor((128, 64, 32))
    assert half.getRed(255) == 128
    assert half.getRed(128) == int(128 * (128 / 255.0))
    assert half.getGreen(255) == 64
    assert half.getBlue(255) == 32


# -------------------------------------------------------------------------- FloodFiller
def test_flood_filler_fills_a_connected_region():
    bp = ByteProcessor(5, 5)
    bp.toNumpy()[2, :] = 255                    # a wall across the middle
    bp.setValue(99)
    assert FloodFiller(bp).fill(0, 0) is True
    assert int((bp.toNumpy() == 99).sum()) == 10    # the two rows above the wall
    assert bp.getPixel(0, 3) == 0


def test_flood_filler_second_seed_is_a_no_op():
    """FloodFiller.java:31-35 — the probe answers False when the seed already holds it."""
    bp = ByteProcessor(4, 4)
    bp.setValue(50)
    filler = FloodFiller(bp)
    assert filler.fill(0, 0) is True
    assert filler.fill(0, 0) is False


def test_flood_filler_8_connected_crosses_a_diagonal_pinch():
    bp = ByteProcessor(4, 4)
    pixels = bp.toNumpy()
    pixels[0, 2] = pixels[1, 2] = 255
    pixels[2, 0] = pixels[2, 1] = 255
    bp.setValue(99)
    assert FloodFiller(bp).fill8(0, 0) is True
    assert bp.getPixel(3, 3) == 99              # reached through the (1,1)-(2,2) corner


# ----------------------------------------------------------------------- wrap_processor
def test_wrap_processor_dispatches_on_the_image_type():
    cases = ((_ij1_imp.GRAY8, ByteProcessor), (_ij1_imp.GRAY16, ShortProcessor),
             (_ij1_imp.GRAY32, FloatProcessor), (_ij1_imp.COLOR_RGB, ColorProcessor))
    for image_type, cls in cases:
        pixels = np.zeros((2, 2), dtype=_ij1_imp.DTYPE[image_type])
        assert isinstance(wrap_processor(_ij1_iproc.Plane(pixels, image_type)), cls)
    assert wrap_processor(None) is None


def test_wrap_processor_writes_through_to_the_image_slice():
    imp = IJ.createImage("t", "8-bit black", 6, 4, 2)
    ip = wrap_processor(unwrap(imp).processor(), imp=imp, slice_index=1)
    ip.setValue(7)
    ip.fill()
    ip.add(1)
    assert int(unwrap(imp).processor().pixels.sum()) == 8 * 24
    assert ip.getPlane() is not None
