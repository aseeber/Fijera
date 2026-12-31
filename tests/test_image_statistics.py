"""Tests for `ij1/ellipse_fitter.py` and `ij1/image_statistics.py` shape/moment options."""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    curve_fitter,
    ellipse_fitter,
    image_plus,
    image_processor,
    image_statistics as is_,
    measurements as M,
    roi as roi_mod,
)

ALL_SHAPE_MOMENT = (
    M.AREA
    | M.MEAN
    | M.STD_DEV
    | M.MODE
    | M.MIN_MAX
    | M.CENTROID
    | M.CENTER_OF_MASS
    | M.SKEWNESS
    | M.KURTOSIS
    | M.ELLIPSE
    | M.MEDIAN
    | M.AREA_FRACTION
    | M.SHAPE_DESCRIPTORS
)


def _byte_ramp16() -> image_processor.Plane:
    ys, xs = np.mgrid[0:16, 0:16]
    return image_processor.Plane(
        ((xs * 10 + ys * 5) & 0xFF).astype(np.uint8), image_plus.GRAY8
    )


def test_implemented_mask_and_retired_options_sentence():
    """All shape, moment, and LIMIT bits are implemented; `"options"` and `"limit"` are retired."""
    assert "options" not in is_.NOT_TRANSCRIBED
    assert "limit" not in is_.NOT_TRANSCRIBED
    eight = (
        M.ELLIPSE | M.SHAPE_DESCRIPTORS | M.CENTER_OF_MASS
        | M.SKEWNESS | M.KURTOSIS | M.MEDIAN | M.AREA_FRACTION | M.LIMIT
    )
    assert (is_.IMPLEMENTED & eight) == eight
    bp = image_processor.Plane(np.ones((8, 8), dtype=np.uint8), image_plus.GRAY8)
    st = is_.get_statistics(bp, M.MIN_MAX | M.LIMIT)
    assert st.pixel_count == 64
    assert st.lower_threshold == 0.0
    assert st.upper_threshold == 255.0
    ef = ellipse_fitter.EllipseFitter()
    ef.draw_ellipse(bp)  # Batch 26 (`B26-1`) transcribed draw_ellipse
    with pytest.raises(ValueError, match="plane must not be None"):
        ef.make_roi()
    ef.make_roi(bp)  # Batch 31 (`B31-2`) transcribed make_roi


def test_ellipse_and_shape_descriptors_uncalibrated_and_calibrated():
    """`EllipseFitter` + `ImageStatistics.fitEllipse` match ij1 bit for bit."""
    bp = _byte_ramp16()
    oval = roi_mod.Roi(2, 3, 10, 7, type=roi_mod.OVAL)
    oval_mask = roi_mod.get_mask(oval)

    st = is_.get_statistics(bp, ALL_SHAPE_MOMENT, None, oval.bounds_rect(), oval_mask)
    assert st.major == 10.071296419777601
    assert st.minor == 7.332511179952955
    assert st.angle == 0.0
    assert (st.x_centroid, st.y_centroid) == (7.0, 6.5)

    cal_iso = calibration.Calibration()
    cal_iso.pixel_width = 2.0
    cal_iso.pixel_height = 2.0
    st_iso = is_.get_statistics(bp, ALL_SHAPE_MOMENT, cal_iso, oval.bounds_rect(), oval_mask)
    assert st_iso.major == 20.142592839555203
    assert st_iso.minor == 14.66502235990591
    assert (st_iso.x_centroid, st_iso.y_centroid) == (14.0, 13.0)

    cal_aniso = calibration.Calibration()
    cal_aniso.pixel_width = 2.0
    cal_aniso.pixel_height = 3.0
    st_aniso = is_.get_statistics(bp, ALL_SHAPE_MOMENT, cal_aniso, oval.bounds_rect(), oval_mask)
    assert (st_aniso.major, st_aniso.minor, st_aniso.angle) == (0.0, 0.0, 0.0)
    assert (st_aniso.x_centroid, st_aniso.y_centroid) == (14.0, 19.5)

    # Tall rectangular selection (no mask) swaps major/minor and sets angle=90.0
    st_tall = is_.get_statistics(bp, ALL_SHAPE_MOMENT, None, (1, 2, 4, 9), None)
    assert st_tall.major == 10.15541250331826
    assert st_tall.minor == 4.513516668141449
    assert st_tall.angle == 90.0

    # Asymmetric polygon mask exercises rotated axes (a12 != 0)
    xs_p = [2, 12, 14, 6]
    ys_p = [2, 4, 13, 10]
    x0, y0 = min(xs_p), min(ys_p)
    poly = roi_mod.Roi(
        x0, y0, max(xs_p) - x0, max(ys_p) - y0,
        type=roi_mod.POLYGON, xs=xs_p, ys=ys_p,
    )
    st_poly = is_.get_statistics(bp, ALL_SHAPE_MOMENT, None, poly.bounds_rect(), roi_mod.get_mask(poly))
    assert st_poly.major == 13.109433290346624
    assert st_poly.minor == 6.798674371156192
    assert st_poly.angle == 138.29113165617116
    assert st_poly.x_centroid == 8.514285714285714
    assert st_poly.y_centroid == 7.014285714285714


def test_moments_median_area_fraction_byte_edge_cases():
    """Byte moments, median, and area fraction across ramp, constant, and zero planes."""
    bp = _byte_ramp16()
    oval = roi_mod.Roi(2, 3, 10, 7, type=roi_mod.OVAL)
    st = is_.get_statistics(bp, ALL_SHAPE_MOMENT, None, oval.bounds_rect(), roi_mod.get_mask(oval))
    assert st.x_center_of_mass == 7.665154264972776
    assert st.y_center_of_mass == 6.674228675136116
    assert st.skewness == 0.0
    assert st.kurtosis == -1.014470906130459
    assert st.median == 95.0
    assert st.area_fraction == 100.0

    bp_const = image_processor.Plane(np.full((8, 8), 7, dtype=np.uint8), image_plus.GRAY8)
    st_c = is_.get_statistics(bp_const, ALL_SHAPE_MOMENT)
    assert math.isnan(st_c.skewness) and math.isnan(st_c.kurtosis)
    assert st_c.median == 7.0
    assert st_c.area_fraction == 100.0
    assert (st_c.x_center_of_mass, st_c.y_center_of_mass) == (4.0, 4.0)

    # All-zero ByteStatistics adds Double.MIN_VALUE so sum1 != 0 -> center at box midpoint
    bp_zero = image_processor.Plane(np.zeros((8, 8), dtype=np.uint8), image_plus.GRAY8)
    st_z = is_.get_statistics(bp_zero, ALL_SHAPE_MOMENT)
    assert (st_z.x_center_of_mass, st_z.y_center_of_mass) == (4.0, 4.0)
    assert math.isnan(st_z.skewness) and math.isnan(st_z.kurtosis)
    assert st_z.median == 0.0
    assert st_z.area_fraction == 0.0


@pytest.mark.parametrize("samples", [[1, 2], [0, 1, 2]])
def test_byte_log2_moments_propagate_only_sampled_nan(samples):
    cal = calibration.Calibration()
    cal.set_function(curve_fitter.LOG2, [1, 1 / math.log(2), 0], None)
    pixels = np.array([samples], dtype=np.uint8)
    plane = image_processor.Plane(pixels, image_plus.GRAY8)
    assert math.isnan(cal.c_table()[0])
    # ByteStatistics.java:68 skips NaN for the mean, but :135 includes it in moments.
    expected = [math.nan] * 4 if 0 in samples else [0.5 + 2 / 3, 0.5, 0.0, -2.0]
    for mask in (None, np.full_like(pixels, 255)):
        st = is_.get_statistics(plane, M.CENTER_OF_MASS, cal, mask=mask)
        assert st.mean == 1.5
        np.testing.assert_array_equal(
            [st.x_center_of_mass, st.y_center_of_mass, st.skewness, st.kurtosis], expected
        )


def test_short_moments_median_area_fraction_and_empty_mask():
    """16-bit moments, median, area fraction, and empty ROI median=NaN."""
    ys, xs = np.mgrid[0:16, 0:16]
    sp = image_processor.Plane((xs * 500 + ys * 200).astype(np.uint16), image_plus.GRAY16)
    s_oval = roi_mod.Roi(1, 1, 11, 8, type=roi_mod.OVAL)
    st = is_.get_statistics(sp, ALL_SHAPE_MOMENT, None, s_oval.bounds_rect(), roi_mod.get_mask(s_oval))
    assert st.x_center_of_mass == 7.532763532763533
    assert st.y_center_of_mass == 5.206552706552706
    assert st.kurtosis == -1.0074972475448012
    assert st.median == 3900.0
    assert st.area_fraction == 100.0

    # Empty mask -> pixel_count == 0 -> ShortStatistics sets median = NaN
    empty_mask = np.zeros((4, 4), dtype=np.uint8)
    st_empty = is_.get_statistics(sp, M.MIN_MAX | M.MEDIAN, None, (0, 0, 4, 4), empty_mask)
    assert st_empty.pixel_count == 0
    assert math.isnan(st_empty.median)


def test_float_moments_median_area_fraction_odd_even_and_nan():
    """32-bit moments, sorted median (odd/even), NaN exclusion, and area fraction."""
    ys3, xs5 = np.mgrid[0:3, 0:5]
    fp_odd = image_processor.Plane(((ys3 * 5 + xs5 + 1) * 1.5).astype(np.float32), image_plus.GRAY32)
    st_odd = is_.get_statistics(fp_odd, ALL_SHAPE_MOMENT)
    assert (st_odd.x_center_of_mass, st_odd.y_center_of_mass) == (2.75, 1.9166666666666667)
    assert st_odd.kurtosis == -1.210714285714284
    assert st_odd.median == 12.0
    assert st_odd.area_fraction == 100.0

    ys4, xs4 = np.mgrid[0:4, 0:4]
    arr_even = ((ys4 * 4 + xs4) * 0.5).astype(np.float32)
    arr_even[0, 0] = np.nan
    arr_even[3, 3] = np.nan
    fp_even = image_processor.Plane(arr_even, image_plus.GRAY32)
    st_even = is_.get_statistics(fp_even, ALL_SHAPE_MOMENT)
    assert st_even.pixel_count == 14
    assert st_even.x_center_of_mass == 1.9761904761904763
    assert st_even.y_center_of_mass == 2.5476190476190474
    assert st_even.kurtosis == -1.2123076923076923
    assert st_even.median == 3.75

    fp_nan = image_processor.Plane(np.full((4, 4), np.nan, dtype=np.float32), image_plus.GRAY32)
    st_nan = is_.get_statistics(fp_nan, ALL_SHAPE_MOMENT)
    assert st_nan.pixel_count == 0
    assert math.isnan(st_nan.x_center_of_mass) and math.isnan(st_nan.median)
    assert st_nan.area_fraction == 100.0


def test_rgb_moments_median_ellipse_and_no_area_fraction():
    """ColorStatistics runs fitEllipse, calculateMoments, calculateMedian, but leaves area_fraction=0.0."""
    ys8, xs8 = np.mgrid[0:8, 0:8]
    rgb_u32 = (0xFF000000 | ((xs8 * 30) << 16) | ((ys8 * 25) << 8) | ((xs8 + ys8) * 10)).astype(np.uint32)
    cp = image_processor.Plane(rgb_u32, image_plus.COLOR_RGB)
    r_oval = roi_mod.Roi(1, 1, 6, 5, type=roi_mod.OVAL)
    st = is_.get_statistics(cp, ALL_SHAPE_MOMENT, None, r_oval.bounds_rect(), roi_mod.get_mask(r_oval))
    assert st.x_center_of_mass == 4.392464677110052
    assert st.y_center_of_mass == 3.7417582390732718
    assert st.major == 6.25935700599516
    assert st.minor == 5.288758594757781
    assert st.skewness == -0.013638798631893802
    assert st.kurtosis == -0.9470673963341856
    assert st.median == 85.0
    assert st.area_fraction == 0.0


class _TableCal(calibration.Calibration):
    """A `Calibration` whose `getCTable()` is a fixed array (finite, or holding NaN/Inf)."""

    def __init__(self, table):
        super().__init__()
        self._table = table

    def c_table(self):
        return self._table


@pytest.mark.parametrize("itype", [image_plus.GRAY8, image_plus.GRAY16])
def test_moments_ignore_nonfinite_calibration_outside_sample_range(itype):
    dtype = image_plus.DTYPE[itype]
    table = np.arange(np.iinfo(dtype).max + 1, dtype=np.float32)
    table[0], table[-2], table[-1] = np.nan, np.inf, -np.inf
    plane = image_processor.Plane(np.array([[1, 2]], dtype=dtype), itype)
    st = is_.get_statistics(plane, M.CENTER_OF_MASS, _TableCal(table))
    assert (st.x_center_of_mass, st.y_center_of_mass) == (0.5 + 2 / 3, 0.5)
    assert (st.skewness, st.kurtosis) == (0.0, -2.0)


def _short_reference_loop(st, c_table):
    """The per-bin `ShortStatistics.java:101-115` loop, verbatim, over `st.histogram16`.

    `st.min`/`st.max` are the raw (uncalibrated) extremes and `st.hist_min`/`hist_max`
    the resolved range, which is all `:90-96` needs to rebuild `lo`/`hi`/`scale`.
    """
    from pyfiji.ij1 import float_processor

    hist = st.histogram16
    lo_i = max(int(st.min), int(st.hist_min))
    hi_i = min(int(st.max), int(st.hist_max))
    scale = 1.0 / st.bin_size
    h_min = int(st.hist_min)
    histogram = np.zeros(st.n_bins, dtype=np.int64)
    total, acc, acc2, local_max, dmode = 0, 0.0, 0.0, 0, None
    for i in range(lo_i, hi_i + 1):
        count = int(hist[i])
        if count > local_max:
            local_max, dmode = count, float(i)
        total += count
        value = float(i) if c_table is None else float(c_table[i])
        acc += value * count
        acc2 += (value * value) * count
        index = int(float_processor.java_int(scale * (i - h_min)))
        if index >= st.n_bins:
            index = st.n_bins - 1
        histogram[index] += count
    return total, acc, acc2, dmode, histogram


def _short_cases():
    rng = np.random.default_rng(30)
    sparse = np.full((40, 40), 100, dtype=np.uint16)
    sparse[3, 3], sparse[9, 9], sparse[20, 20] = 65535, 40000, 7
    dense = rng.integers(0, 65536, size=(60, 60))
    narrow = rng.integers(1000, 1300, size=(30, 30))
    single = np.full((8, 8), 4242, dtype=np.uint16)
    ident = np.arange(65536, dtype=np.float64)
    nan_table = ident * 0.5
    nan_table[5000] = np.nan            # an empty bin, which `NaN * 0` would poison
    inf_table = ident * 2.0 - 3.0
    inf_table[6] = np.inf
    tied = np.array([[100, 100, 200, 200], [300, 100, 200, 300]], dtype=np.uint16)
    return {
        "sparse": (sparse, None, 0.0, 0.0),
        "dense": (dense, None, 0.0, 0.0),
        "narrow": (narrow, None, 0.0, 0.0),
        "single_valued": (single, None, 0.0, 0.0),
        "tied_mode": (tied, None, 0.0, 0.0),
        "custom_range": (dense, None, 20000.0, 50000.0),
        "custom_range_inside": (narrow, None, 1100.0, 1200.0),
        "empty_above_range": (narrow, None, 60000.0, 65000.0),
        "empty_negative_range": (narrow, None, -100.0, -5.0),
        "calibrated_finite": (sparse, ident * 0.25 - 17.0, 0.0, 0.0),
        "calibrated_nan": (sparse, nan_table, 0.0, 0.0),
        "calibrated_inf": (narrow % 50, inf_table, 0.0, 0.0),
    }


@pytest.mark.parametrize("name", sorted(_short_cases()))
def test_short_statistics_skips_empty_bins_bit_identically(name):
    """`_short_statistics`' vectorised bin loop equals the per-bin transcription, bit for bit."""
    pixels, table, h_min, h_max = _short_cases()[name]
    plane = image_processor.Plane(np.asarray(pixels, dtype=np.uint16), image_plus.GRAY16)
    cal = None if table is None else _TableCal(table)
    st = is_.get_statistics(plane, M.AREA | M.MEAN | M.STD_DEV, cal, None, None,
                            256, h_min, h_max)
    total, acc, acc2, dmode, histogram = _short_reference_loop(st, table)
    if dmode is None:
        dmode = st.dmode                           # no occupied bin: dmode never written
    elif table is not None:
        dmode = float(table[int(dmode)])
    got = [st.pixel_count, st.mean, st.std_dev, st.dmode]
    got_hist = st.histogram.copy()
    st._calculate_std_dev(float(total), acc, acc2)
    np.testing.assert_array_equal(got, [total, is_._div(acc, float(total)), st.std_dev, dmode])
    np.testing.assert_array_equal(got_hist, histogram)
