"""Unit tests for Brief B7-2: `LIMIT` in `ImageStatistics` and `FERET`+`LIMIT` in `Analyzer`."""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    calibration,
    ij,
    image_plus,
    image_processor,
    image_statistics as is_,
    interpreter,
    measurements as M,
    results_table,
    roi as roi_mod,
    window_manager,
)

ALL_STATS_LIMIT = (
    M.AREA | M.MEAN | M.STD_DEV | M.MODE | M.MIN_MAX
    | M.CENTROID | M.CENTER_OF_MASS | M.ELLIPSE | M.SHAPE_DESCRIPTORS
    | M.MEDIAN | M.SKEWNESS | M.KURTOSIS | M.AREA_FRACTION | M.LIMIT
)


def _run_macro_logs(code: str) -> str:
    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    window_manager.WindowManager.reset()
    start = len(ij.IJ.logs)
    try:
        interpreter.Interpreter().run_with_argument(code, None)
        return "\n".join(ij.IJ.logs[start:])
    finally:
        window_manager.WindowManager.reset()
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)


# ---------------------------------------------------------------------------
# 1. Macro `getValue(...)` end-to-end
# ---------------------------------------------------------------------------

def test_macro_get_value_stats_and_feret():
    out = _run_macro_logs(
        'setBatchMode(true);'
        'newImage("t", "8-bit ramp", 8, 8, 1);'
        'print(getValue("Area"));'
        'print(getValue("Mean"));'
        'print(getValue("Feret"));'
        'print(getValue("MinFeret"));'
        'print(getValue("FeretAngle"));'
    )
    vals = [float(line) for line in out.splitlines()]
    assert vals[0] == pytest.approx(64.0)
    # 8-bit ramp on width=8 has columns [0, 36, 72, 109, 145, 182, 218, 255] or similar
    assert 100.0 < vals[1] < 155.0
    assert vals[2] == pytest.approx(math.hypot(8, 8))
    assert vals[3] == pytest.approx(8.0)
    assert vals[4] == pytest.approx(135.0)


def test_macro_get_value_limit_thresholded_vs_unthresholded():
    out = _run_macro_logs(
        'setBatchMode(true);'
        'newImage("t", "8-bit black", 10, 10, 1);'
        'makeRectangle(0, 0, 5, 10);'
        'run("Set...", "value=200");'
        'run("Select None");'
        'm_all = getValue("Mean");'
        'a_all = getValue("Area");'
        'm_lim_unthr = getValue("Mean limit");'
        'setThreshold(100, 255);'
        'm_lim = getValue("Mean limit");'
        'a_lim = getValue("Area limit");'
        'print("" + m_all + "|" + a_all + "|" + m_lim_unthr + "|" + m_lim + "|" + a_lim);'
    )
    m_all, a_all, m_lim_unthr, m_lim, a_lim = [float(x) for x in out.split("|")]
    assert m_all == pytest.approx(100.0)
    assert a_all == pytest.approx(100.0)
    assert m_lim_unthr == pytest.approx(100.0)
    assert m_lim == pytest.approx(200.0)
    assert a_lim == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# 2. Analyzer with FERET across ROI types and calibration
# ---------------------------------------------------------------------------

def test_analyzer_feret_no_roi_rect_oval_polygon_line():
    arr = np.full((20, 30), 42, dtype=np.uint8)
    imp = image_plus.ImagePlus("f", arr, image_plus.GRAY8)

    # Full image (no ROI) -> Roi(0, 0, 30, 20)
    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.FERET, rt).measure()
    assert rt.get_value("Feret", 0) == pytest.approx(math.hypot(30, 20))
    assert rt.get_value("MinFeret", 0) == pytest.approx(20.0)
    assert rt.get_value("FeretX", 0) == pytest.approx(0.0)
    assert rt.get_value("FeretY", 0) == pytest.approx(0.0)
    assert rt.get_value("FeretAngle", 0) == pytest.approx(
        180.0 - math.degrees(math.atan2(20, 30))
    )

    # Rectangle ROI
    imp.set_roi(roi_mod.Roi(2, 3, 6, 8))
    rt2 = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.FERET, rt2).measure()
    assert rt2.get_value("Feret", 0) == pytest.approx(10.0)
    assert rt2.get_value("MinFeret", 0) == pytest.approx(6.0)
    assert rt2.get_value("FeretX", 0) == pytest.approx(2.0)
    assert rt2.get_value("FeretY", 0) == pytest.approx(3.0)

    # Oval ROI (wider than tall: 12x6)
    imp.set_roi(roi_mod.Roi(4, 5, 12, 6, type=roi_mod.OVAL))
    rt3 = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.FERET, rt3).measure()
    assert rt3.get_value("Feret", 0) == pytest.approx(12.0)
    assert rt3.get_value("MinFeret", 0) == pytest.approx(6.0)
    assert rt3.get_value("FeretAngle", 0) == pytest.approx(0.0)
    assert rt3.get_value("FeretX", 0) == pytest.approx(4.0)
    assert rt3.get_value("FeretY", 0) == pytest.approx(8.0)

    # Polygon ROI (right triangle with legs 6 and 8)
    imp.set_roi(roi_mod.polygon_roi_from_points([0, 6, 0], [0, 0, 8], roi_mod.POLYGON))
    rt4 = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.FERET, rt4).measure()
    assert rt4.get_value("Feret", 0) == pytest.approx(10.0)
    assert rt4.get_value("MinFeret", 0) == pytest.approx(4.8)

    # Straight line ROI (3-4-5 triangle)
    imp.set_roi(roi_mod.Roi(1, 2, 3, 4, type=roi_mod.LINE, bounds=(1.0, 2.0, 4.0, 6.0)))
    rt5 = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.AREA | M.FERET, rt5).measure()
    assert rt5.get_value("Feret", 0) == pytest.approx(5.0)
    assert rt5.get_value("MinFeret", 0) == pytest.approx(0.0)


def test_analyzer_feret_calibrated():
    arr = np.full((10, 10), 10, dtype=np.uint8)
    imp = image_plus.ImagePlus("cal", arr, image_plus.GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 2.0
    cal.pixel_height = 3.0
    imp.set_calibration(cal)
    imp.set_roi(roi_mod.Roi(1, 2, 4, 5))

    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.FERET, rt).measure()
    assert rt.get_value("Feret", 0) == pytest.approx(math.hypot(4 * 2.0, 5 * 3.0))
    assert rt.get_value("MinFeret", 0) == pytest.approx(8.0)


# ---------------------------------------------------------------------------
# 3. `LIMIT` across 8-bit, 16-bit, 32-bit, and RGB images
# ---------------------------------------------------------------------------

def test_limit_8bit_statistics_and_analyzer():
    # 4x4 image: top two rows = 20, bottom two rows = [100, 120, 140, 160]
    arr = np.array([
        [20, 20, 20, 20],
        [20, 20, 20, 20],
        [100, 120, 140, 160],
        [100, 120, 140, 160],
    ], dtype=np.uint8)
    imp = image_plus.ImagePlus("b8", arr, image_plus.GRAY8)

    # Unthresholded with LIMIT -> identical to unlimited
    st_unlim = imp.get_statistics(ALL_STATS_LIMIT & ~M.LIMIT)
    st_unthr = imp.get_statistics(ALL_STATS_LIMIT)
    assert st_unthr.pixel_count == st_unlim.pixel_count == 16
    assert st_unthr.mean == pytest.approx(st_unlim.mean)
    assert st_unthr.lower_threshold == 0.0
    assert st_unthr.upper_threshold == 255.0

    # Thresholded [100, 150] -> selects 100, 120, 140 across rows 2 and 3 (6 pixels)
    imp.set_threshold(100.0, 150.0, image_processor.NO_LUT_UPDATE)
    st = imp.get_statistics(ALL_STATS_LIMIT)
    assert st.pixel_count == 6
    assert st.area == pytest.approx(6.0)
    assert st.min == 100.0
    assert st.max == 140.0
    assert st.mean == pytest.approx(120.0)
    assert st.std_dev == pytest.approx(math.sqrt(1600.0 / 5.0))
    assert st.median == 120.0
    assert st.x_centroid == pytest.approx(1.5)
    assert st.y_centroid == pytest.approx(3.0)
    assert st.x_center_of_mass == pytest.approx((0 * 200 + 1 * 240 + 2 * 280) / 720.0 + 0.5)
    assert st.y_center_of_mass == pytest.approx(3.0)
    assert st.area_fraction == pytest.approx(6.0 / 16.0 * 100.0)
    assert st.lower_threshold == 100.0
    assert st.upper_threshold == 150.0

    # Analyzer writes MinThr / MaxThr and limited Mean / Area
    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.AREA | M.MEAN | M.MIN_MAX | M.MEDIAN | M.LIMIT, rt).measure()
    assert rt.get_value("Area", 0) == pytest.approx(6.0)
    assert rt.get_value("Mean", 0) == pytest.approx(120.0)
    assert rt.get_value("Min", 0) == pytest.approx(100.0)
    assert rt.get_value("Max", 0) == pytest.approx(140.0)
    assert rt.get_value("Median", 0) == pytest.approx(120.0)
    assert rt.get_value("MinThr", 0) == pytest.approx(100.0)
    assert rt.get_value("MaxThr", 0) == pytest.approx(150.0)

    # Empty threshold band -> pixel_count == 0, min/max/mean/median NaN
    imp.set_threshold(200.0, 250.0, image_processor.NO_LUT_UPDATE)
    st_empty = imp.get_statistics(
        M.AREA | M.MEAN | M.STD_DEV | M.MIN_MAX | M.CENTROID | M.MEDIAN | M.LIMIT
    )
    assert st_empty.pixel_count == 0
    assert math.isnan(st_empty.min)
    assert math.isnan(st_empty.max)
    assert math.isnan(st_empty.mean)
    assert math.isnan(st_empty.median)
    assert math.isnan(st_empty.x_centroid)


def test_limit_16bit_statistics_and_analyzer():
    arr = np.array([
        [10, 20, 30, 40],
        [500, 1000, 1500, 2000],
    ], dtype=np.uint16)
    imp = image_plus.ImagePlus("s16", arr, image_plus.GRAY16)

    # Unthresholded with LIMIT
    st_unthr = imp.get_statistics(ALL_STATS_LIMIT)
    assert st_unthr.pixel_count == 8
    assert st_unthr.lower_threshold == 0.0
    assert st_unthr.upper_threshold == 65535.0

    # Thresholded [500, 1500] -> 3 pixels: 500, 1000, 1500 at row y=1, x=0,1,2
    imp.set_threshold(500.0, 1500.0, image_processor.NO_LUT_UPDATE)
    st = imp.get_statistics(ALL_STATS_LIMIT)
    assert st.pixel_count == 3
    assert st.area == pytest.approx(3.0)
    assert st.min == 500.0
    assert st.max == 1500.0
    assert st.mean == pytest.approx(1000.0)
    assert st.std_dev == pytest.approx(500.0)
    assert st.median == 1000.0
    assert st.x_centroid == pytest.approx(1.5)
    assert st.y_centroid == pytest.approx(1.5)
    assert st.lower_threshold == 500.0
    assert st.upper_threshold == 1500.0

    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.AREA | M.MEAN | M.MIN_MAX | M.LIMIT, rt).measure()
    assert rt.get_value("Area", 0) == pytest.approx(3.0)
    assert rt.get_value("Mean", 0) == pytest.approx(1000.0)
    assert rt.get_value("MinThr", 0) == pytest.approx(500.0)
    assert rt.get_value("MaxThr", 0) == pytest.approx(1500.0)

    # Threshold completely above brightest pixel (max=2000 < 5000)
    imp.set_threshold(5000.0, 6000.0, image_processor.NO_LUT_UPDATE)
    st_none = imp.get_statistics(M.MIN_MAX | M.MEDIAN | M.LIMIT)
    assert st_none.pixel_count == 0
    assert math.isnan(st_none.mean)
    assert math.isnan(st_none.median)


def test_limit_32bit_statistics_and_analyzer():
    arr = np.array([
        [-5.0, 0.5, 1.5, float("nan")],
        [2.5, 3.5, 10.0, 20.0],
    ], dtype=np.float32)
    imp = image_plus.ImagePlus("f32", arr, image_plus.GRAY32)

    # Unthresholded with LIMIT -> excludes NaN only
    st_unthr = imp.get_statistics(ALL_STATS_LIMIT)
    assert st_unthr.pixel_count == 7
    assert st_unthr.lower_threshold == pytest.approx(-is_.FLOAT_MAX)
    assert st_unthr.upper_threshold == pytest.approx(is_.FLOAT_MAX)

    # Thresholded [0.5, 3.5] -> 4 pixels: 0.5, 1.5, 2.5, 3.5
    imp.set_threshold(0.5, 3.5, image_processor.NO_LUT_UPDATE)
    st = imp.get_statistics(ALL_STATS_LIMIT & ~(M.ELLIPSE | M.SHAPE_DESCRIPTORS))
    assert st.pixel_count == 4
    assert st.area == pytest.approx(4.0)
    assert st.min == pytest.approx(0.5)
    assert st.max == pytest.approx(3.5)
    assert st.mean == pytest.approx(2.0)
    assert st.std_dev == pytest.approx(math.sqrt(5.0 / 3.0))
    assert st.median == pytest.approx(2.0)
    assert st.x_centroid == pytest.approx((1 + 2 + 0 + 1) / 4.0 + 0.5)
    assert st.y_centroid == pytest.approx((0 + 0 + 1 + 1) / 4.0 + 0.5)
    assert st.area_fraction == pytest.approx(4.0 / 8.0 * 100.0)
    assert st.lower_threshold == pytest.approx(0.5)
    assert st.upper_threshold == pytest.approx(3.5)

    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.AREA | M.MEAN | M.MIN_MAX | M.MEDIAN | M.LIMIT, rt).measure()
    assert rt.get_value("Area", 0) == pytest.approx(4.0)
    assert rt.get_value("Mean", 0) == pytest.approx(2.0)
    assert rt.get_value("Median", 0) == pytest.approx(2.0)
    assert rt.get_value("MinThr", 0) == pytest.approx(0.5)
    assert rt.get_value("MaxThr", 0) == pytest.approx(3.5)


def test_limit_rgb_matches_color_statistics_and_skips_threshold_columns():
    # Packed RGB: half black (0), half white (0xFFFFFF)
    arr = np.zeros((4, 4), dtype=np.uint32)
    arr[2:, :] = 0x00FFFFFF
    imp = image_plus.ImagePlus("rgb", arr, image_plus.COLOR_RGB)
    imp.set_threshold(100.0, 255.0, image_processor.NO_LUT_UPDATE)

    st_lim = imp.get_statistics(M.AREA | M.MEAN | M.MIN_MAX | M.CENTROID | M.MEDIAN | M.LIMIT)
    st_raw = imp.get_statistics(M.AREA | M.MEAN | M.MIN_MAX | M.CENTROID | M.MEDIAN)
    # ColorStatistics does not apply LIMIT (ColorStatistics.java:17-36)
    assert st_lim.pixel_count == st_raw.pixel_count == 16
    assert st_lim.mean == pytest.approx(st_raw.mean)
    assert st_lim.min == st_raw.min == 0.0
    assert st_lim.max == st_raw.max == 255.0

    # Analyzer.java:701 skips MIN_THRESHOLD/MAX_THRESHOLD for 24-bit RGB
    rt = results_table.ResultsTable()
    analyzer.Analyzer(imp, M.AREA | M.MEAN | M.LIMIT, rt).measure()
    assert not rt.column_exists(results_table.ResultsTable.MIN_THRESHOLD)
    assert not rt.column_exists(results_table.ResultsTable.MAX_THRESHOLD)


def test_get_statistics_direct_threshold_parameter():
    plane = image_processor.Plane(
        np.array([[10, 50], [100, 200]], dtype=np.uint8),
        image_plus.GRAY8,
    )
    st = is_.get_statistics(
        plane, M.MIN_MAX | M.MEAN | M.LIMIT, threshold=(40.0, 150.0)
    )
    assert st.pixel_count == 2
    assert st.min == 50.0
    assert st.max == 100.0
    assert st.mean == pytest.approx(75.0)
    assert st.lower_threshold == 40.0
    assert st.upper_threshold == 150.0
