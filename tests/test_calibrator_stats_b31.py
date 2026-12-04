"""B31-2: `Calibrator` fits/plots, `Fitter.plot`, and `ImageStatistics` calibrated `cTable` paths.

All oracle numbers and pixel digests were measured against `ij-1.54p.jar` under the
bundled Zulu 8 JRE's `jjs` (with no Fiji instance running and no windows shown).
"""
from __future__ import annotations

import ast
import hashlib
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import (  # noqa: E402
    analyzer,
    calibration as cal_mod,
    calibrator,
    curve_fitter,
    fitter,
    image_plus,
    image_processor,
    image_stack,
    image_statistics as is_,
    measurements as M,
    plot_window,
    results_table,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

ALL_STATS = (
    M.AREA | M.MEAN | M.STD_DEV | M.MODE | M.MIN_MAX | M.CENTROID
    | M.CENTER_OF_MASS | M.SKEWNESS | M.KURTOSIS | M.ELLIPSE
    | M.MEDIAN | M.AREA_FRACTION | M.SHAPE_DESCRIPTORS
)


def _sha8(plane: image_processor.Plane) -> str:
    dtype = np.uint8 if plane.image_type == GRAY8 else "<u4"
    return hashlib.sha256(
        np.ascontiguousarray(plane.pixels, dtype=dtype).tobytes()
    ).hexdigest()[:8]


@pytest.fixture(autouse=True)
def _clean_calibrator_and_plot_state():
    prev_x = calibrator._x_text
    prev_y = calibrator._y_text
    prev_imp_vals = calibrator._imported_values
    prev_show_saved = calibrator._show_plot_flag_saved
    prev_unit_saved = calibrator._unit_saved
    prev_show_settings = calibrator._show_settings
    prev_meas = analyzer.get_measurements()
    prev_rt = analyzer.get_results_table()
    prev_ip_show = image_plus.show_listener
    plot_window.reset()
    WindowManager.reset()
    try:
        yield
    finally:
        calibrator._x_text = prev_x
        calibrator._y_text = prev_y
        calibrator._imported_values = prev_imp_vals
        calibrator._show_plot_flag_saved = prev_show_saved
        calibrator._unit_saved = prev_unit_saved
        calibrator._show_settings = prev_show_settings
        analyzer.set_measurements(prev_meas)
        analyzer.set_results_table(prev_rt)
        image_plus.show_listener = prev_ip_show
        plot_window.reset()
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. Fitter.plot & CALIBRATE_ABSENT retirement
# ---------------------------------------------------------------------------

def test_fitter_plot_module_and_staticmethod_and_retired_constant(monkeypatch):
    assert hasattr(fitter, "plot")
    assert isinstance(fitter.Fitter.__dict__["plot"], staticmethod)
    assert not hasattr(calibrator, "CALIBRATE_ABSENT")

    shown: list[ImagePlus] = []
    monkeypatch.setattr(
        image_plus, "show_listener",
        lambda imp: (shown.append(imp), WindowManager.add_image(imp), object())[-1],
    )
    cf = curve_fitter.CurveFitter([10.0, 50.0, 100.0, 150.0, 200.0],
                                  [0.1, 0.45, 0.92, 1.41, 1.88])
    cf.do_fit(curve_fitter.STRAIGHT_LINE, False)
    fitter.plot(cf, True)
    assert len(shown) == 1
    assert _sha8(shown[0].processor()) == "39f3d999"

    fitter.Fitter.plot(cf, False)
    assert len(shown) == 2


# ---------------------------------------------------------------------------
# 2. Calibrator: fits, inverter, OD, signed 16-bit, validation, show_plot
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fit_type,expected_params,expected_r2", [
    (
        curve_fitter.STRAIGHT_LINE,
        [-0.009133448873483552, 0.009422876949740035],
        "0.999711",
    ),
    (
        curve_fitter.POLY2,
        [0.004731968101671846, 0.008966590678541296, 0.000002175484865986409],
        "0.999871",
    ),
    (
        curve_fitter.EXPONENTIAL,
        [0.31697682575498204, 0.009150085449218758],
        "0.943926",
    ),
    (
        curve_fitter.RODBARD,
        [0.03439933490678371, 1.1530661484171232, 1115.4257437299123, 15.279024435223997],
        "0.999983",
    ),
])
def test_calibrator_curve_fits_match_ij1_oracle(
        fit_type, expected_params, expected_r2, monkeypatch):
    shown: list[ImagePlus] = []
    monkeypatch.setattr(
        image_plus, "show_listener",
        lambda imp: (shown.append(imp), WindowManager.add_image(imp), object())[-1],
    )
    arr = np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4) * 15 + 10
    imp = ImagePlus("b8", arr, GRAY8)
    calibrator._x_text = "10\n50\n100\n150\n200\n"
    calibrator._y_text = "0.1\n0.45\n0.92\n1.41\n1.88\n"

    c = calibrator.Calibrator()
    c.choice_index = fit_type + 1
    c.unit = "OD"
    c.show_plot_flag = True
    c.calibrate(imp)

    assert imp.calibration.function == fit_type
    assert imp.calibration.value_unit == "OD"
    assert imp.calibration.zero_clip is (fit_type != curve_fitter.STRAIGHT_LINE)
    assert c.fit_goodness == expected_r2
    assert len(imp.calibration.coefficients) == len(expected_params)
    assert np.allclose(imp.calibration.coefficients, expected_params, rtol=1e-6, atol=1e-9)
    assert len(shown) == 1
    if fit_type == curve_fitter.STRAIGHT_LINE:
        assert _sha8(shown[0].processor()) == "39f3d999"


def test_calibrator_inverter_and_od_8bit_and_16bit(monkeypatch):
    shown: list[ImagePlus] = []
    monkeypatch.setattr(
        image_plus, "show_listener",
        lambda imp: (shown.append(imp), WindowManager.add_image(imp), object())[-1],
    )
    arr8 = (np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4) * 15 + 10)
    imp8 = ImagePlus("b8", arr8, GRAY8)

    c_inv8 = calibrator.Calibrator()
    c_inv8.choice_index = c_inv8.inverter_index()
    c_inv8.show_plot_flag = True
    c_inv8.calibrate(imp8)
    assert imp8.calibration.function == cal_mod.STRAIGHT_LINE
    assert imp8.calibration.coefficients == (255.0, -1.0)
    assert imp8.calibration.value_unit == "Inverted Gray Value"
    assert len(shown) == 1
    assert _sha8(shown[0].processor()) == "eed59c2d"
    assert shown[0].bit_depth() == 8

    # 8-bit Uncalibrated OD
    imp8_od = ImagePlus("b8_od", arr8.copy(), GRAY8)
    c_od8 = calibrator.Calibrator()
    c_od8.choice_index = c_od8.od_index()
    c_od8.show_plot_flag = False
    c_od8.calibrate(imp8_od)
    assert imp8_od.calibration.function == cal_mod.UNCALIBRATED_OD
    assert imp8_od.calibration.value_unit == "Uncalibrated OD"

    # 16-bit Pixel Inverter + 16-bit Uncalibrated OD error
    arr16 = np.arange(16, dtype=np.uint16).reshape(1, 1, 1, 4, 4) * 500 + 1000
    imp16 = ImagePlus("s16", arr16, GRAY16)
    c_inv16 = calibrator.Calibrator()
    c_inv16.choice_index = c_inv16.inverter_index()
    c_inv16.show_plot_flag = False
    c_inv16.calibrate(imp16)
    assert imp16.calibration.function == cal_mod.STRAIGHT_LINE
    assert imp16.calibration.coefficients == (65535.0, -1.0)
    assert imp16.calibration.value_unit == "Inverted Gray Value"

    imp16_od = ImagePlus("s16_od", arr16.copy(), GRAY16)
    c_od16 = calibrator.Calibrator()
    c_od16.choice_index = c_od16.od_index()
    before = len(IJ.logs)
    c_od16.calibrate(imp16_od)
    assert "Uncalibrated OD is not supported on 16-bit images." in IJ.logs[before]
    assert imp16_od.calibration.function == cal_mod.NONE


def test_calibrator_signed_16bit_and_validate_x_and_errors(monkeypatch):
    arr16 = np.array([0, 768, 2768, 12768], dtype=np.uint16).reshape(1, 1, 1, 2, 2)
    imp16 = ImagePlus("s16_signed", arr16, GRAY16)
    imp16.calibration.set_signed_16bit()
    calibrator._x_text = "-32768\n-32000\n-30000\n-20000\n"
    calibrator._y_text = "0\n7.68\n27.68\n127.68\n"

    c = calibrator.Calibrator()
    c.choice_index = curve_fitter.STRAIGHT_LINE + 1
    c.unit = "mV"
    c.show_plot_flag = False
    c.calibrate(imp16)
    assert imp16.get_property("WasSigned") == "WasSigned"
    assert c.fit_goodness == "1.000000"
    assert np.allclose(imp16.calibration.coefficients, [7.105427357601002e-15, 0.01], atol=1e-12)

    # validate_x_values: 32-bit and None allowed; out-of-range 8-bit/16-bit rejected
    imp32 = ImagePlus("f32", np.zeros((1, 1, 1, 2, 2), dtype=np.float32), GRAY32)
    assert c.validate_x_values(imp32, [-5.0, 1e6]) is True
    imp8 = ImagePlus("b8", np.zeros((1, 1, 1, 2, 2), dtype=np.uint8), GRAY8)
    assert c.validate_x_values(imp8, None) is True
    before = len(IJ.logs)
    assert c.validate_x_values(imp8, [10.0, 256.0]) is False
    assert "8-bit Calibration" in IJ.logs[before]
    assert "0-255." in IJ.logs[before]
    assert c.validate_x_values(imp16, [-1.0, 100.0]) is False
    assert "16-bit Calibration" in IJ.logs[-1]
    assert "0-65535." in IJ.logs[-1]

    # do_curve_fitting errors: mismatched/empty and INITIALIZATION_FAILURE
    assert c.do_curve_fitting([1.0], [1.0, 2.0], curve_fitter.STRAIGHT_LINE) is None
    assert "Left column: 1 values" in IJ.logs[-1]
    # x<=0 for LOG fails initialization
    assert c.do_curve_fitting([-1.0, 2.0], [1.0, 2.0], curve_fitter.LOG) is None
    assert c.curve_fit_error is not None

    # global2 sets global calibration (`B32-4`), and we clear it + _x_text/_y_text afterward
    c_glob = calibrator.Calibrator()
    c_glob.choice_index = c_glob.inverter_index()
    c_glob.global2 = True
    try:
        c_glob.calibrate(ImagePlus("g", np.zeros((1, 1, 1, 2, 2), dtype=np.uint8), GRAY8))
        assert ImagePlus.get_global_calibration() is not None
    finally:
        ImagePlus.set_global_calibration(None)
        calibrator._x_text = ""
        calibrator._y_text = ""


def test_calibrator_run_custom_index_and_display_range_reset(monkeypatch):
    shown: list[ImagePlus] = []
    monkeypatch.setattr(
        image_plus, "show_listener",
        lambda imp: (shown.append(imp), WindowManager.add_image(imp), object())[-1],
    )
    arr8 = np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4) * 15 + 10
    imp8 = ImagePlus("custom8", arr8, GRAY8)
    imp8.calibration.set_function(cal_mod.CUSTOM, None, "customU")
    # Set a 256-entry custom table via UNCALIBRATED_OD values or custom lookup:
    # Calibration.set_function(CUSTOM, ...) leaves c_table None unless coefficients exist,
    # so test show_plot with an OD calibration reached via custom_index branch in run().
    imp8.calibration.set_function(cal_mod.UNCALIBRATED_OD, None, "Uncalibrated OD")

    c = calibrator.Calibrator()
    c.setup("", imp8)
    monkeypatch.setattr(c, "show_dialog", lambda _imp: (
        setattr(c, "choice_index", c.custom_index()),
        setattr(c, "show_plot_flag", True),
        True,
    )[-1])
    c.run()
    assert len(shown) == 1
    assert shown[0].title == "Calibration Function"

    # 16-bit display range reset when range extends outside raw stats.min..stats.max
    arr16 = np.full((1, 1, 1, 4, 4), 1000, dtype=np.uint16)
    arr16[0, 0, 0, 0, 0] = 2000
    imp16 = ImagePlus("s16_dr", arr16, GRAY16)
    imp16.set_display_range(0, 65535)
    c16 = calibrator.Calibrator()
    c16.choice_index = c16.inverter_index()
    c16.show_plot_flag = False
    c16.calibrate(imp16)
    assert imp16.display_range() == (1000.0, 2000.0)


# ---------------------------------------------------------------------------
# 3. ImageStatistics: ByteStatistics, ShortStatistics, StackStatistics cTable
# ---------------------------------------------------------------------------

def test_byte_statistics_calibrated_od_limit_and_log2_nan():
    px = (np.arange(16, dtype=np.uint8).reshape(4, 4) * 15 + 10)
    bp = image_processor.Plane(px, GRAY8)
    cal_od = cal_mod.Calibration(bit_depth=8)
    cal_od.set_function(cal_mod.UNCALIBRATED_OD, None, "Uncalibrated OD")

    st = is_.get_statistics(bp, ALL_STATS, cal_od)
    assert st.pixel_count == 16
    assert st.area == 16.0
    assert st.mean == pytest.approx(0.43141236947849393, rel=0, abs=1e-15)
    assert st.umean == pytest.approx(122.5, rel=0, abs=1e-15)
    assert st.std_dev == pytest.approx(0.381278578870248, rel=0, abs=1e-15)
    assert st.min == pytest.approx(0.0354723185300827, rel=0, abs=1e-15)
    assert st.max == pytest.approx(1.4065401554107666, rel=0, abs=1e-15)
    assert st.mode == 10
    assert st.dmode == pytest.approx(1.4065401554107666, rel=0, abs=1e-15)
    assert st.median == pytest.approx(0.29259681701660156, rel=0, abs=1e-15)
    assert st.skewness == pytest.approx(1.2023331838225828, rel=0, abs=1e-14)
    assert st.kurtosis == pytest.approx(0.7400217341269508, rel=0, abs=1e-14)
    assert st.x_center_of_mass == pytest.approx(1.7189293044420442, rel=0, abs=1e-14)
    assert st.y_center_of_mass == pytest.approx(1.1613186396777944, rel=0, abs=1e-14)
    assert (st.x_centroid, st.y_centroid) == (2.0, 2.0)

    # With LIMIT threshold
    st_lim = is_.get_statistics(bp, ALL_STATS | M.LIMIT, cal_od, threshold=(50.0, 180.0))
    assert st_lim.pixel_count == 9
    assert st_lim.mean == pytest.approx(0.37342385947704315, rel=0, abs=1e-15)
    assert st_lim.umean == pytest.approx(115.0, rel=0, abs=1e-15)
    assert st_lim.std_dev == pytest.approx(0.16954241772664075, rel=0, abs=1e-15)
    assert st_lim.min == pytest.approx(0.16350212693214417, rel=0, abs=1e-15)
    assert st_lim.max == pytest.approx(0.66617751121521, rel=0, abs=1e-15)
    assert st_lim.mode == 55
    assert st_lim.dmode == pytest.approx(0.66617751121521, rel=0, abs=1e-15)
    assert st_lim.median == pytest.approx(0.3458423316478729, rel=0, abs=1e-15)
    assert st_lim.skewness == pytest.approx(0.43470054167701255, rel=0, abs=1e-14)
    assert st_lim.kurtosis == pytest.approx(-0.9878342356338567, rel=0, abs=1e-12)
    assert st_lim.x_center_of_mass == pytest.approx(2.1266234609374455, rel=0, abs=1e-14)
    assert st_lim.y_center_of_mass == pytest.approx(1.5706714931355177, rel=0, abs=1e-14)
    assert st_lim.x_centroid == pytest.approx(2.166666666666667, rel=0, abs=1e-15)
    assert st_lim.y_centroid == pytest.approx(1.8333333333333333, rel=0, abs=1e-15)
    assert st_lim.lower_threshold == pytest.approx(0.7075701951980591, rel=0, abs=1e-15)
    assert st_lim.upper_threshold == pytest.approx(0.15126767754554749, rel=0, abs=1e-15)

    # LOG2 with NaN entries in cTable for raw <= 50
    px_nan = (np.arange(16, dtype=np.uint8).reshape(4, 4) * 10)
    bp_nan = image_processor.Plane(px_nan, GRAY8)
    cal_nan = cal_mod.Calibration(bit_depth=8)
    cal_nan.set_function(curve_fitter.LOG2, (1.0, 2.0, 50.0), "log2u")
    st_nan = is_.get_statistics(bp_nan, ALL_STATS, cal_nan)
    assert st_nan.pixel_count == 10
    assert st_nan.mean == pytest.approx(8.626052761077881, rel=0, abs=1e-15)
    assert st_nan.umean == pytest.approx(105.0, rel=0, abs=1e-15)
    assert st_nan.std_dev == pytest.approx(1.4660477252993955, rel=0, abs=1e-15)
    assert st_nan.min == pytest.approx(5.605170249938965, rel=0, abs=1e-15)
    assert st_nan.max == pytest.approx(10.21034049987793, rel=0, abs=1e-15)
    assert st_nan.mode == 60
    assert st_nan.dmode == pytest.approx(5.605170249938965, rel=0, abs=1e-15)
    assert math.isnan(st_nan.median)
    assert math.isnan(st_nan.skewness)
    assert math.isnan(st_nan.kurtosis)
    assert math.isnan(st_nan.x_center_of_mass)
    assert math.isnan(st_nan.y_center_of_mass)
    assert (st_nan.x_centroid, st_nan.y_centroid) == (2.0, 2.0)


def test_short_statistics_calibrated_poly2_and_limit():
    px = (30000 + np.arange(16, dtype=np.uint16).reshape(4, 4) * 500)
    sp = image_processor.Plane(px, GRAY16)
    cal16 = cal_mod.Calibration(bit_depth=16)
    cal16.set_function(curve_fitter.POLY2, (10.0, 0.5, 0.0001), "p2u")

    st = is_.get_statistics(sp, ALL_STATS, cal16)
    assert st.pixel_count == 16
    assert st.mean == pytest.approx(131322.5, rel=0, abs=1e-10)
    # ShortStatistics.java:118 sets umean = mean (calibrated!)
    assert st.umean == st.mean
    assert st.std_dev == pytest.approx(17265.345831076385, rel=0, abs=1e-10)
    assert st.min == pytest.approx(105010.0, rel=0, abs=1e-10)
    assert st.max == pytest.approx(159385.0, rel=0, abs=1e-10)
    assert st.mode == 0
    assert st.dmode == pytest.approx(105010.0, rel=0, abs=1e-10)
    assert st.median == pytest.approx(132610.0, rel=0, abs=1e-10)
    assert st.skewness == pytest.approx(0.0753253960745378, rel=0, abs=1e-13)
    assert st.kurtosis == pytest.approx(-1.204907603168217, rel=0, abs=1e-13)
    assert st.x_center_of_mass == pytest.approx(2.034504749757277, rel=0, abs=1e-13)
    assert st.y_center_of_mass == pytest.approx(2.1380189990291076, rel=0, abs=1e-13)

    st_lim = is_.get_statistics(sp, ALL_STATS | M.LIMIT, cal16, threshold=(31000.0, 35000.0))
    assert st_lim.pixel_count == 9
    assert st_lim.mean == pytest.approx(125576.66666666667, rel=0, abs=1e-10)
    assert st_lim.umean == st_lim.mean
    assert st_lim.std_dev == pytest.approx(9723.312835654317, rel=0, abs=1e-10)
    assert st_lim.min == pytest.approx(111610.0, rel=0, abs=1e-10)
    assert st_lim.max == pytest.approx(140010.0, rel=0, abs=1e-10)
    assert st_lim.dmode == pytest.approx(111610.0, rel=0, abs=1e-10)
    assert st_lim.median == pytest.approx(125410.00000000001, rel=0, abs=1e-10)
    assert st_lim.skewness == pytest.approx(0.041988891059766505, rel=0, abs=1e-13)
    assert st_lim.kurtosis == pytest.approx(-1.228665225998698, rel=0, abs=1e-13)
    assert st_lim.x_center_of_mass == pytest.approx(2.0432272449765083, rel=0, abs=1e-13)
    assert st_lim.y_center_of_mass == pytest.approx(1.6613091604066572, rel=0, abs=1e-13)
    assert st_lim.x_centroid == pytest.approx(2.0555555555555554, rel=0, abs=1e-14)
    assert st_lim.y_centroid == pytest.approx(1.6111111111111112, rel=0, abs=1e-14)
    assert st_lim.lower_threshold == pytest.approx(111610.0, rel=0, abs=1e-10)
    assert st_lim.upper_threshold == pytest.approx(140010.0, rel=0, abs=1e-10)


def test_stack_statistics_calibrated_8bit_and_16bit():
    # 8-bit calibrated stack: n_bins=256 (sum8BitHistograms) vs n_bins=64 (doCalculations)
    s1 = (np.arange(16, dtype=np.uint8).reshape(4, 4) * 10 + 5)
    s2 = (np.arange(16, dtype=np.uint8).reshape(4, 4) * 10 + 15)
    vol8 = np.stack([s1, s2], axis=0).reshape(1, 2, 1, 4, 4)
    imp8 = ImagePlus("st8", vol8, GRAY8)
    imp8.calibration.set_function(cal_mod.STRAIGHT_LINE, (10.0, 2.0), "units")

    ss8_256 = is_.stack_statistics(imp8)
    assert (ss8_256.min, ss8_256.max) == (5.0, 165.0)
    assert (ss8_256.hist_min, ss8_256.hist_max, ss8_256.bin_size) == (0.0, 255.0, 1.0)
    assert (ss8_256.pixel_count, ss8_256.mean, ss8_256.umean) == (32, 85.0, 85.0)
    assert ss8_256.std_dev == pytest.approx(47.1100290671708, rel=0, abs=1e-13)
    assert (ss8_256.mode, ss8_256.dmode, ss8_256.median) == (15, 15.0, 180.0)

    ss8_64 = is_.stack_statistics(imp8, 64, 0.0, 0.0)
    assert (ss8_64.min, ss8_64.max) == (20.0, 340.0)
    assert (ss8_64.hist_min, ss8_64.hist_max, ss8_64.bin_size) == (5.0, 165.0, 2.515625)
    assert (ss8_64.pixel_count, ss8_64.mean) == (32, 180.0)
    assert ss8_64.std_dev == pytest.approx(94.2200581343416, rel=0, abs=1e-13)
    assert (ss8_64.mode, ss8_64.dmode) == (4, 40.125)
    assert math.isnan(ss8_64.median)

    # 16-bit calibrated stack (STRAIGHT_LINE, fixed range, and POLY2)
    sp1 = (1000 + np.arange(16, dtype=np.uint16).reshape(4, 4) * 100)
    sp2 = (2000 + np.arange(16, dtype=np.uint16).reshape(4, 4) * 100)
    vol16 = np.stack([sp1, sp2], axis=0).reshape(1, 2, 1, 4, 4)
    imp16 = ImagePlus("st16", vol16, GRAY16)
    imp16.calibration.set_function(cal_mod.STRAIGHT_LINE, (10.0, 2.0), "units")

    ss16 = is_.stack_statistics(imp16)
    assert (ss16.min, ss16.max) == (2010.0, 7010.0)
    assert (ss16.hist_min, ss16.hist_max, ss16.bin_size) == (1000.0, 3500.0, 9.76953125)
    assert (ss16.pixel_count, ss16.mean) == (32, 4510.0)
    assert ss16.std_dev == pytest.approx(1381.9107855989976, rel=0, abs=1e-11)
    assert ss16.mode == 102
    assert ss16.dmode == pytest.approx(4002.984375, rel=0, abs=1e-12)
    assert math.isnan(ss16.median)

    ss16_fixed = is_.stack_statistics(imp16, 64, 2500.0, 6000.0)
    assert (ss16_fixed.min, ss16_fixed.max) == (2500.0, 6000.0)
    assert (ss16_fixed.hist_min, ss16_fixed.hist_max, ss16_fixed.bin_size) == (1245.0, 2995.0, 27.359375)
    assert ss16_fixed.pixel_count == 23
    assert ss16_fixed.mean == pytest.approx(4288.260869565217, rel=0, abs=1e-11)

    imp16_p2 = ImagePlus("st16p2", vol16.copy(), GRAY16)
    imp16_p2.calibration.set_function(curve_fitter.POLY2, (10.0, 0.0, 0.001), "units")
    ss16_p2 = is_.stack_statistics(imp16_p2)
    assert (ss16_p2.min, ss16_p2.max) == (1010.0, 12260.0)
    assert (ss16_p2.hist_min, ss16_p2.hist_max, ss16_p2.bin_size) == (1000.0, 3500.0, 9.76953125)
    assert (ss16_p2.pixel_count, ss16_p2.mean) == (32, 5535.0)
    assert ss16_p2.std_dev == pytest.approx(3150.2298943246624, rel=0, abs=1e-11)
    assert ss16_p2.mode == 68
    assert ss16_p2.dmode == pytest.approx(2779.9881076660154, rel=0, abs=1e-11)


# ---------------------------------------------------------------------------
# 4. End-to-end Calibrate... -> Measure (Analyzer)
# ---------------------------------------------------------------------------

def test_end_to_end_calibrate_then_measure_matches_ij1():
    arr = (np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4) * 15 + 10)
    imp = ImagePlus("e2e", arr, GRAY8)
    calibrator._x_text = "10\n50\n100\n150\n200\n"
    calibrator._y_text = "0.1\n0.45\n0.92\n1.41\n1.88\n"

    c = calibrator.Calibrator()
    c.choice_index = curve_fitter.POLY2 + 1
    c.unit = "OD"
    c.show_plot_flag = False
    c.calibrate(imp)

    rt = results_table.ResultsTable()
    az = analyzer.Analyzer(imp, ALL_STATS, rt)
    az.measure()
    assert rt.get_value("Area", 0) == 16.0
    assert rt.get_value("Mean", 0) == pytest.approx(1.1461867461912334, rel=0, abs=1e-14)
    assert rt.get_value("StdDev", 0) == pytest.approx(0.6784732933722808, rel=0, abs=1e-14)
    assert rt.get_value("Mode", 0) == pytest.approx(0.09461542218923569, rel=0, abs=1e-14)
    assert rt.get_value("Min", 0) == pytest.approx(0.09461542218923569, rel=0, abs=1e-14)
    assert rt.get_value("Max", 0) == pytest.approx(2.2320220470428467, rel=0, abs=1e-14)
    assert rt.get_value("Median", 0) == pytest.approx(1.2071544505472105, rel=0, abs=1e-14)
    assert rt.get_value("Skew", 0) == pytest.approx(0.03754785364025762, rel=0, abs=1e-13)
    assert rt.get_value("Kurt", 0) == pytest.approx(-1.2082929458844673, rel=0, abs=1e-13)
    assert rt.get_value("XM", 0) == pytest.approx(2.155399833371204, rel=0, abs=1e-13)
    assert rt.get_value("YM", 0) == pytest.approx(2.6215992829042016, rel=0, abs=1e-13)


# ---------------------------------------------------------------------------
# 5. Structural invariants: 0 NotTranscribed raises, no PySide6, LF endings
# ---------------------------------------------------------------------------

def test_image_statistics_has_zero_not_transcribed_raises_and_no_pyside6():
    assert is_.NOT_TRANSCRIBED == {}
    assert not hasattr(is_, "_refuse")

    stats_path = ROOT / "src" / "pyfiji" / "ij1" / "image_statistics.py"
    tree = ast.parse(stats_path.read_text(encoding="utf-8"))
    raises = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            text = ast.unparse(node.exc)
            if "NotTranscribed" in text:
                raises.append((node.lineno, text))
    assert raises == []

    # Verify clean subprocess executes calibrated Calibrator + ImageStatistics without PySide6
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    script = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import calibrator, curve_fitter, image_statistics as is_\n"
        "from pyfiji.ij1.image_plus import GRAY8, ImagePlus\n"
        "arr = (np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4) * 15 + 10)\n"
        "imp = ImagePlus('s', arr, GRAY8)\n"
        "calibrator._x_text = '10\\n50\\n100\\n150\\n200\\n'\n"
        "calibrator._y_text = '0.1\\n0.45\\n0.92\\n1.41\\n1.88\\n'\n"
        "c = calibrator.Calibrator(); c.choice_index = curve_fitter.STRAIGHT_LINE + 1\n"
        "c.show_plot_flag = False; c.calibrate(imp)\n"
        "st = is_.get_statistics(imp.processor(), is_.MIN_MAX, imp.calibration)\n"
        "assert st.pixel_count == 16\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-c", script], env=env, check=True)
