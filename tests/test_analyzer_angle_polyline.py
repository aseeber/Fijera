"""Tests for `Roi.get_angle` (ANGLE), `ProfilePlot.get_irregular_profile`, and `Analyzer` ANGLE/POLYLINE/FREELINE."""
from __future__ import annotations

import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    calibration,
    image_plus,
    measurements,
    plot_window,
    prefs,
    profile_plot,
    results_table,
    roi as roi_module,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_panel import TextPanel
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _restore_state():
    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    saved_prec = analyzer.get_precision()
    saved_interp = plot_window.interpolate
    saved_reflex = getattr(prefs, "reflex_angle", None)
    WindowManager.reset()
    try:
        yield
    finally:
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)
        analyzer.set_precision(saved_prec)
        plot_window.interpolate = saved_interp
        if saved_reflex is None:
            if hasattr(prefs, "reflex_angle"):
                delattr(prefs, "reflex_angle")
        else:
            prefs.reflex_angle = saved_reflex
        WindowManager.reset()


# ---------------------------------------------------------------------------
# Roi.get_angle for ANGLE selections (PolygonRoi.java:776-788, :1489-1491)
# ---------------------------------------------------------------------------

def test_angle_roi_get_angle_geometry_and_calibration():
    # 90-degree corner at (0, 0): p0=(10, 0), p1=(0, 0), p2=(0, 10)
    r90 = roi_module.Roi(0, 0, 10, 10, type=roi_module.ANGLE, xs=[10, 0, 0], ys=[0, 0, 10])
    assert r90.get_angle() == pytest.approx(90.0, abs=1e-12)

    # 45-degree corner at (0, 0): p0=(10, 0), p1=(0, 0), p2=(10, 10)
    r45 = roi_module.Roi(0, 0, 10, 10, type=roi_module.ANGLE, xs=[10, 0, 10], ys=[0, 0, 10])
    assert r45.get_angle() == pytest.approx(45.0, abs=1e-12)

    # Obtuse 135-degree corner at (10, 10): p0=(0, 10), p1=(10, 10), p2=(20, 0)
    r135 = roi_module.Roi(0, 0, 20, 10, type=roi_module.ANGLE, xs=[0, 10, 20], ys=[10, 10, 0])
    assert r135.get_angle() == pytest.approx(135.0, abs=1e-12)

    # Straight 180 degrees and folded 0 degrees
    r180 = roi_module.Roi(0, 0, 10, 0, type=roi_module.ANGLE, xs=[0, 5, 10], ys=[0, 0, 0])
    assert r180.get_angle() == pytest.approx(180.0, abs=1e-12)
    r0 = roi_module.Roi(0, 0, 10, 0, type=roi_module.ANGLE, xs=[10, 0, 10], ys=[0, 0, 0])
    assert r0.get_angle() == pytest.approx(0.0, abs=1e-12)

    # Anisotropic calibration scales dx by pw and dy by ph:
    # With pw=1, ph=2, (0,0)->(2,1) becomes physical (2, 2) -> 45 deg from x-axis
    cal = calibration.Calibration()
    cal.pixel_width = 1.0
    cal.pixel_height = 2.0
    r_cal = roi_module.Roi(0, 0, 2, 1, type=roi_module.ANGLE, xs=[2, 0, 2], ys=[0, 0, 1])
    assert r_cal.get_angle(cal) == pytest.approx(45.0, abs=1e-12)

    # Fewer than 3 vertices matches PolygonRoi.java:25 (degrees = Double.NaN)
    r_empty = roi_module.Roi(0, 0, 8, 8, type=roi_module.ANGLE)
    assert math.isnan(r_empty.get_angle())


# ---------------------------------------------------------------------------
# Analyzer.measureAngle (Analyzer.java:428-441, :688-691)
# ---------------------------------------------------------------------------

def test_analyzer_measure_angle_and_reflex_preference():
    assert "angle" not in analyzer.NOT_TRANSCRIBED

    imp = image_plus.ImagePlus("ang", np.zeros((32, 32), dtype=np.uint8), image_plus.GRAY8)
    imp.roi = roi_module.Roi(
        5, 5, 10, 10, type=roi_module.ANGLE, xs=[15.0, 5.0, 15.0], ys=[5.0, 5.0, 15.0]
    )
    rt = results_table.ResultsTable()
    analyzer.set_results_table(rt)
    analyzer.set_measurements(measurements.AREA | measurements.MEAN | measurements.MIN_MAX)
    IJ.set_text_panel(TextPanel("Results"))
    try:
        analyzer.Analyzer(imp).measure()

        assert rt.size() == 1
        assert rt.get_value("Angle", 0) == pytest.approx(45.0, abs=1e-12)

        # Reflex angle option subtracts acute/obtuse angle from 360 in saveResults (:690)
        prefs.reflex_angle = True
        analyzer.Analyzer(imp).measure()
        assert rt.size() == 2
        assert rt.get_value("Angle", 1) == pytest.approx(315.0, abs=1e-12)
    finally:
        IJ.set_text_panel(None)


def test_analyzer_measure_angle_updates_existing_table_columns():
    imp = image_plus.ImagePlus("ang_upd", np.full((16, 16), 7, dtype=np.uint8), image_plus.GRAY8)
    rt = results_table.ResultsTable()
    analyzer.set_results_table(rt)
    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    IJ.set_text_panel(TextPanel("Results"))
    try:
        # First measure an area selection ("Angle" slot exists as default heading, column_exists is False)
        imp.roi = roi_module.Roi(2, 2, 4, 4, type=roi_module.RECTANGLE)
        analyzer.Analyzer(imp).measure()
        angle_idx = rt.get_column_index("Angle")
        assert not rt.column_exists(angle_idx)

        # Next measure an ANGLE ROI -> measure_angle calls rt.update to materialize "Angle" column
        imp.roi = roi_module.Roi(2, 2, 6, 6, type=roi_module.ANGLE, xs=[8, 2, 2], ys=[2, 2, 8])
        analyzer.Analyzer(imp).measure()
        assert rt.size() == 2
        assert rt.column_exists(angle_idx)
        assert rt.get_value("Angle", 1) == pytest.approx(90.0, abs=1e-12)
    finally:
        IJ.set_text_panel(None)


# ---------------------------------------------------------------------------
# ProfilePlot.getIrregularProfile (ProfilePlot.java:249-295)
# ---------------------------------------------------------------------------

def test_profile_plot_irregular_profile_interpolated_and_nearest():
    ys, xs = np.mgrid[0:32, 0:32]
    arr = (xs * 2.0 + ys * 3.0).astype(np.float32)
    imp = image_plus.ImagePlus("ramp32", arr, image_plus.GRAY32)

    # 3-vertex L-shaped polyline: (2, 2) -> (6, 2) -> (6, 5)
    poly = roi_module.Roi(
        2, 2, 4, 3, type=roi_module.POLYLINE, xs=[2.0, 6.0, 6.0], ys=[2.0, 2.0, 5.0]
    )
    imp.roi = poly

    plot_window.interpolate = True
    pp_interp = profile_plot.ProfilePlot(imp)
    prof_interp = pp_interp.get_profile()
    assert prof_interp is not None
    # Direct method signature matches ProfilePlot.get_irregular_profile(cal, roi, plane)
    direct = pp_interp.get_irregular_profile(imp.calibration, poly, imp.processor())
    np.testing.assert_allclose(prof_interp, direct)
    # Segment 1 length 4 (x: 2,3,4,5 -> 4 pts) + Segment 2 length 3 (y: 2,3,4 -> 3 pts)
    assert len(prof_interp) == 7
    assert prof_interp[0] == pytest.approx(2 * 2.0 + 2 * 3.0, abs=1e-5)
    assert prof_interp[3] == pytest.approx(5 * 2.0 + 2 * 3.0, abs=1e-5)

    plot_window.interpolate = False
    pp_nearest = profile_plot.ProfilePlot(imp)
    prof_nearest = pp_nearest.get_profile()
    assert prof_nearest is not None
    assert len(prof_nearest) == 7
    assert prof_nearest[0] == pytest.approx(10.0, abs=1e-5)

    # Wide polyline (stroke_width > 1) now builds cleanly via Straightener (B27-4)
    imp.roi = roi_module.Roi(
        2, 2, 4, 3, type=roi_module.POLYLINE, stroke_width=3.0,
        xs=[2.0, 6.0, 6.0], ys=[2.0, 2.0, 5.0],
    )
    pp_wide = profile_plot.ProfilePlot(imp)
    assert pp_wide.get_profile() is not None


# ---------------------------------------------------------------------------
# Analyzer.measure_length on POLYLINE and FREELINE
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("roi_type", [roi_module.POLYLINE, roi_module.FREELINE])
def test_analyzer_measure_polyline_and_freeline(roi_type):
    ys, xs = np.mgrid[0:32, 0:32]
    arr8 = ((xs + ys * 2) & 0xFF).astype(np.uint8)
    imp = image_plus.ImagePlus("poly8", arr8, image_plus.GRAY8)

    # 3-4-5 segment + horizontal 5 segment => unsmoothed polyline length = 10.0
    # Use colinear / 2-segment path where FREELINE's 3-point smoother is predictable too
    xs_pts = [2, 5, 10]
    ys_pts = [2, 6, 6]
    roi_obj = roi_module.Roi(2, 2, 8, 4, type=roi_type, xs=xs_pts, ys=ys_pts)
    imp.roi = roi_obj

    rt = results_table.ResultsTable()
    analyzer.set_results_table(rt)
    analyzer.set_measurements(measurements.AREA | measurements.MEAN | measurements.MIN_MAX)
    analyzer.Analyzer(imp).measure()

    assert rt.size() == 1
    assert not rt.column_exists(rt.get_column_index("Angle"))
    assert rt.get_value("Length", 0) == pytest.approx(roi_obj.get_length(imp.calibration), abs=1e-12)
    prof = profile_plot.ProfilePlot(imp).get_profile()
    assert rt.get_value("Area", 0) == pytest.approx(float(len(prof)), abs=1e-12)
    assert rt.get_value("Mean", 0) == pytest.approx(float(np.mean(prof)), abs=1e-4)

    # Zero-measurements fast path still writes Length without Angle
    rt0 = results_table.ResultsTable()
    analyzer.set_results_table(rt0)
    analyzer.set_measurements(0)
    analyzer.Analyzer(imp).measure()
    assert rt0.get_headings() == ["Length"]
    assert rt0.get_value("Length", 0) == pytest.approx(roi_obj.get_length(imp.calibration), abs=1e-12)


def test_analyzer_wide_polyline_still_refuses():
    """Batch 33 (`B33-2`) built `Analyzer.measure_length`, so wide polylines now measure cleanly."""
    imp = image_plus.ImagePlus("wide", np.zeros((16, 16), dtype=np.uint8), image_plus.GRAY8)
    imp.roi = roi_module.Roi(
        1, 1, 6, 6, type=roi_module.POLYLINE, stroke_width=2.0,
        xs=[1, 7, 7], ys=[1, 1, 7],
    )
    rt = results_table.ResultsTable()
    analyzer.set_results_table(rt)
    analyzer.Analyzer(imp).measure()
    assert rt.size() == 1


def test_macro_make_line_polyline_measure_and_profile():
    logs: list[str] = []
    orig_log = IJ.log
    IJ.log = staticmethod(lambda msg: logs.append(str(msg)))
    try:
        Interpreter().run(
            'newImage("p", "8-bit black", 32, 32, 1);'
            'for (y = 0; y < 32; y++) for (x = 0; x < 32; x++) setPixel(x, y, x + y);'
            'makeLine(2, 2, 6, 2, 6, 5);'
            'run("Clear Results");'
            'run("Set Measurements...", "mean min display decimal=4");'
            'run("Measure");'
            'prof = getProfile();'
            'print(d2s(getResult("Length", 0), 4) + "|" + prof.length);'
        )
    finally:
        IJ.log = orig_log
        WindowManager.reset()

    assert logs == ["7.0000|7"]


def test_display_free_no_pyside6():
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "src")
    code = (
        "import sys, numpy as np; "
        "from pyfiji.ij1 import analyzer, profile_plot, roi, image_plus; "
        "imp = image_plus.ImagePlus('a', np.zeros((16, 16), dtype=np.uint8), image_plus.GRAY8); "
        "imp.roi = roi.Roi(1, 1, 6, 6, type=roi.ANGLE, xs=[7, 1, 1], ys=[1, 1, 7]); "
        "analyzer.Analyzer(imp).measure(); "
        "imp.roi = roi.Roi(1, 1, 6, 6, type=roi.POLYLINE, xs=[1, 7, 7], ys=[1, 1, 7]); "
        "profile_plot.ProfilePlot(imp); "
        "analyzer.Analyzer(imp).measure(); "
        "assert 'PySide6' not in sys.modules"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr or proc.stdout
