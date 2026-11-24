"""Tests for Brief B15-4: Analyzer/ParticleAnalyzer redirect measurements and OvalRoi drawing.

Oracle values in this module were measured directly against headless ImageJ 1.54p
(`jjs -J-Djava.awt.headless=true` with `ij-1.54p.jar`) and `docs/wayfinder/flatten-reference.tsv`.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    executer,
    image_plus,
    image_processor,
    macro,
    measurements as M,
    particle_analyzer as pa_mod,
    roi as roi_mod,
    toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.raster_painter import RasterPainter


class _RecordingPainter:
    """Minimal `Painter` spy for asserting `roi.draw_roi` calls on `OVAL` selections."""

    def __init__(self):
        self.ops: list[tuple] = []

    def set_antialias(self, on: bool) -> None:
        self.ops.append(("set_antialias", bool(on)))

    def set_text_antialias(self, on: bool) -> None:
        self.ops.append(("set_text_antialias", bool(on)))

    def set_font(self, pixel_size: int, bold: bool = False) -> None:
        self.ops.append(("set_font", pixel_size, bold))

    def set_stroke_width(self, width: float) -> None:
        self.ops.append(("set_stroke_width", float(width)))

    def set_color(self, rgb) -> None:
        self.ops.append(("set_color", tuple(rgb)))

    def fill_rect(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("fill_rect", x, y, w, h))

    def draw_line(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.ops.append(("draw_line", x1, y1, x2, y2))

    def draw_rect(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("draw_rect", x, y, w, h))

    def draw_oval(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("draw_oval", x, y, w, h))

    def fill_oval(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("fill_oval", x, y, w, h))

    def draw_polyline(self, pts) -> None:
        self.ops.append(("draw_polyline", tuple(pts)))

    def draw_polygon(self, pts) -> None:
        self.ops.append(("draw_polygon", tuple(pts)))

    def fill_polygon(self, pts) -> None:
        self.ops.append(("fill_polygon", tuple(pts)))

    def fill_path(self, pts) -> None:
        self.ops.append(("fill_path", tuple(pts)))

    def draw_string(self, s: str, x: int, y: int) -> None:
        self.ops.append(("draw_string", s, x, y))


@pytest.fixture(autouse=True)
def _clean_state():
    """Isolate `Analyzer`, `WindowManager`, `IJ.errors`, and `macro` across tests."""
    saved_m = analyzer.get_measurements()
    saved_p = analyzer.get_precision()
    saved_fg = toolbar.get_foreground_color()
    analyzer.set_redirect_image(None)
    analyzer._redirect_title = ""
    analyzer.set_results_table(None)
    WindowManager.reset()
    IJ.get_error_message()
    macro.set_options(None)
    macro.reset_abort()
    yield
    analyzer.set_redirect_image(None)
    analyzer._redirect_title = ""
    analyzer.set_measurements(saved_m)
    analyzer.set_precision(saved_p)
    analyzer.set_results_table(None)
    toolbar.set_foreground_color(saved_fg)
    WindowManager.reset()
    IJ.get_error_message()
    macro.set_options(None)
    macro.reset_abort()


def _synthetic_mask_and_signals():
    """64x64 synthetic binary mask (square + circle) with 8-bit, 16-bit, and 32-bit signals.

    Matches the exact geometry probed against headless ImageJ 1.54p.
    """
    mask_arr = np.zeros((64, 64), dtype=np.uint8)
    sig8_arr = np.zeros((64, 64), dtype=np.uint8)
    sig16_arr = np.zeros((64, 64), dtype=np.uint16)
    sig32_arr = np.zeros((64, 64), dtype=np.float32)
    for y in range(64):
        for x in range(64):
            if 10 <= x < 20 and 10 <= y < 20:
                mask_arr[y, x] = 255
                sig8_arr[y, x] = 100 + (x - 10) * 5 + (y - 10) * 2
                sig16_arr[y, x] = 1000 + (x - 10) * 50 + (y - 10) * 20
                sig32_arr[y, x] = 10.0 + (x - 10) * 0.5 + (y - 10) * 0.2
            dx, dy = x - 44, y - 40
            if dx * dx + dy * dy <= 49:
                mask_arr[y, x] = 255
                sig8_arr[y, x] = 200 - abs(dx) * 3 - abs(dy) * 2
                sig16_arr[y, x] = 4000 - abs(dx) * 30 - abs(dy) * 20
                sig32_arr[y, x] = 20.0 - abs(dx) * 0.3 - abs(dy) * 0.2
    return (
        ImagePlus.from_array("mask_img", mask_arr, image_type=GRAY8),
        ImagePlus.from_array("signal8", sig8_arr, image_type=GRAY8),
        ImagePlus.from_array("signal16", sig16_arr, image_type=GRAY16),
        ImagePlus.from_array("signal32", sig32_arr, image_type=GRAY32),
    )


# ---------------------------------------------------------------------------
# 1. Analyzer redirect measurements (Measure + Set Measurements... + stacks)
# ---------------------------------------------------------------------------

def test_analyzer_measure_redirect_matches_ij1_oracle():
    """`Analyzer.measure()` with `set_redirect_image` matches IJ1 1.54p on rect & oval ROIs."""
    mask_imp, sig8_imp, _, _ = _synthetic_mask_and_signals()
    opts = (
        M.AREA | M.MEAN | M.STD_DEV | M.MIN_MAX | M.INTEGRATED_DENSITY
        | M.MEDIAN | M.MODE | M.CENTROID | M.CENTER_OF_MASS | M.LABELS
    )
    analyzer.Analyzer.set_redirect_image(sig8_imp)
    assert analyzer.Analyzer.is_redirect_image() is True
    assert analyzer.Analyzer.get_redirect_image(mask_imp) is sig8_imp

    rt = ResultsTable()
    an = analyzer.Analyzer(mask_imp, opts, rt)

    mask_imp.roi = roi_mod.Roi(10, 10, 10, 10)
    an.measure()
    mask_imp.roi = roi_mod.Roi(37, 33, 15, 15, type=roi_mod.OVAL)
    an.measure()

    assert rt.size() == 2
    # Row 0 (rect [10..20)^2) — exact headless IJ1 1.54p oracle values
    assert rt.get_label(0) == "signal8"
    assert rt.get_value("Area", 0) == pytest.approx(100.0)
    assert rt.get_value("Mean", 0) == pytest.approx(131.5)
    assert rt.get_value("StdDev", 0) == pytest.approx(15.545631755148024, rel=1e-12)
    assert rt.get_value("Mode", 0) == pytest.approx(110.0)
    assert rt.get_value("Min", 0) == pytest.approx(100.0)
    assert rt.get_value("Max", 0) == pytest.approx(163.0)
    assert rt.get_value("IntDen", 0) == pytest.approx(13150.0)
    assert rt.get_value("RawIntDen", 0) == pytest.approx(13150.0)
    assert rt.get_value("Median", 0) == pytest.approx(132.0)
    assert rt.get_value("XM", 0) == pytest.approx(15.313688212927756, rel=1e-12)
    assert rt.get_value("YM", 0) == pytest.approx(15.125475285171103, rel=1e-12)

    # Row 1 (oval 37,33,15,15) — exact headless IJ1 1.54p oracle values
    assert rt.get_label(1) == "signal8"
    assert rt.get_value("Area", 1) == pytest.approx(177.0)
    assert rt.get_value("Mean", 1) == pytest.approx(156.1581920903955, rel=1e-12)
    assert rt.get_value("StdDev", 1) == pytest.approx(68.08365386776491, rel=1e-12)
    assert rt.get_value("Mode", 1) == pytest.approx(0.0)
    assert rt.get_value("Min", 1) == pytest.approx(0.0)
    assert rt.get_value("Max", 1) == pytest.approx(200.0)
    assert rt.get_value("IntDen", 1) == pytest.approx(27640.0)
    assert rt.get_value("RawIntDen", 1) == pytest.approx(27640.0)
    assert rt.get_value("Median", 1) == pytest.approx(184.0)
    assert rt.get_value("XM", 1) == pytest.approx(44.5)
    assert rt.get_value("YM", 1) == pytest.approx(40.5)


def test_analyzer_redirect_mask_title_uses_mask_pixels_as_roi_mask():
    """`Analyzer.java:371-373`: an 8-bit image titled `"mask"` masks the redirected image."""
    mask_imp, sig8_imp, _, _ = _synthetic_mask_and_signals()
    mask_named = ImagePlus.from_array(
        "mask", mask_imp.processor().pixels.copy(), image_type=GRAY8
    )
    opts = M.AREA | M.MEAN | M.MIN_MAX | M.INTEGRATED_DENSITY
    analyzer.set_redirect_image(sig8_imp)

    rt = ResultsTable()
    analyzer.Analyzer(mask_named, opts, rt).measure()

    # Exact headless IJ1 1.54p oracle: 100 (square) + 149 (circle) = 249 pixels
    assert rt.size() == 1
    assert rt.get_value("Area", 0) == pytest.approx(249.0)
    assert rt.get_value("Mean", 0) == pytest.approx(163.8152610441767, rel=1e-12)
    assert rt.get_value("Min", 0) == pytest.approx(100.0)
    assert rt.get_value("Max", 0) == pytest.approx(200.0)
    assert rt.get_value("IntDen", 0) == pytest.approx(40790.0)


def test_set_measurements_redirect_and_measure_command():
    """`Set Measurements... redirect=<title>` + `Measure` measures redirected intensities."""
    mask_imp, sig8_imp, _, sig32_imp = _synthetic_mask_and_signals()
    WindowManager.add_image(mask_imp)
    WindowManager.add_image(sig8_imp)
    WindowManager.add_image(sig32_imp)
    WindowManager.set_current_image(mask_imp)
    mask_imp.roi = roi_mod.Roi(10, 10, 10, 10)

    executer.run_with_options(
        "Set Measurements...",
        "area mean standard min integrated median display redirect=signal32 decimal=4",
        mask_imp,
    )
    assert analyzer.is_redirect_image() is True
    executer.run("Measure")

    rt = analyzer.get_results_table()
    assert rt.size() == 1
    assert rt.get_label(0) == "signal32"
    assert rt.get_value("Area", 0) == pytest.approx(100.0)
    assert rt.get_value("Mean", 0) == pytest.approx(13.15, rel=1e-5)
    assert rt.get_value("Min", 0) == pytest.approx(10.0, rel=1e-5)
    assert rt.get_value("Max", 0) == pytest.approx(16.3, rel=1e-5)
    assert rt.get_value("IntDen", 0) == pytest.approx(1315.0, rel=1e-5)


def test_analyzer_redirect_stack_slice_sync():
    """`Analyzer.getRedirectImageOrStack` (`Analyzer.java:332-340`) syncs matching stacks."""
    mask_stack = np.full((1, 3, 1, 16, 16), 255, dtype=np.uint8)
    sig_stack = np.stack([
        np.full((16, 16), 10, dtype=np.uint8),
        np.full((16, 16), 75, dtype=np.uint8),
        np.full((16, 16), 210, dtype=np.uint8),
    ]).reshape(1, 3, 1, 16, 16)
    m_imp = ImagePlus("mask_stack", mask_stack, GRAY8)
    s_imp = ImagePlus("sig_stack", sig_stack, GRAY8)
    WindowManager.add_image(m_imp)
    WindowManager.add_image(s_imp)
    analyzer.set_redirect_image(s_imp)

    rt = ResultsTable()
    an = analyzer.Analyzer(m_imp, M.MEAN | M.MIN_MAX, rt)
    m_imp.set_slice(2)
    an.measure()
    m_imp.set_slice(3)
    an.measure()

    assert rt.size() == 2
    assert rt.get_value("Mean", 0) == pytest.approx(75.0)
    assert rt.get_value("Mean", 1) == pytest.approx(210.0)
    assert s_imp.current_slice == 3


def test_analyzer_measure_length_with_redirect():
    """`Analyzer.measureLength` (`Analyzer.java:443-448`) profiles the redirected image."""
    src = ImagePlus.from_array("src", np.zeros((32, 32), dtype=np.uint8), image_type=GRAY8)
    sig = ImagePlus.from_array("sig", np.full((32, 32), 123, dtype=np.uint8), image_type=GRAY8)
    analyzer.set_redirect_image(sig)
    src.roi = roi_mod.Roi(4, 10, 10, 0, type=roi_mod.LINE, bounds=(4.0, 10.0, 14.0, 10.0))

    rt = ResultsTable()
    analyzer.Analyzer(src, M.MEAN | M.MIN_MAX, rt).measure()

    assert rt.size() == 1
    assert rt.get_value("Mean", 0) == pytest.approx(123.0)
    assert rt.get_value("Min", 0) == pytest.approx(123.0)
    assert rt.get_value("Max", 0) == pytest.approx(123.0)
    assert rt.get_value("Length", 0) == pytest.approx(10.0)


# ---------------------------------------------------------------------------
# 2. ParticleAnalyzer redirect measurements (8-bit, 16-bit, stack, macro)
# ---------------------------------------------------------------------------

def test_particle_analyzer_redirect_8bit_and_16bit_match_ij1_oracle():
    """`Analyze Particles...` with redirect matches headless IJ1 1.54p on 8-bit and 16-bit."""
    mask_imp, sig8_imp, sig16_imp, _ = _synthetic_mask_and_signals()
    mask_imp.set_threshold(128, 255, 0)
    opts = (
        M.AREA | M.MEAN | M.STD_DEV | M.MIN_MAX | M.INTEGRATED_DENSITY
        | M.MEDIAN | M.MODE | M.LABELS
    )

    # 8-bit redirect
    analyzer.set_redirect_image(sig8_imp)
    rt8 = ResultsTable()
    pa8 = pa_mod.ParticleAnalyzer(pa_mod.SHOW_NONE, opts, rt8, 0, 1e9)
    assert pa8.analyze(mask_imp) is True
    assert rt8.size() == 2

    # Particle 0: square [10..20)^2
    assert rt8.get_label(0) == "signal8"
    assert rt8.get_value("Area", 0) == pytest.approx(100.0)
    assert rt8.get_value("Mean", 0) == pytest.approx(131.5)
    assert rt8.get_value("StdDev", 0) == pytest.approx(15.545631755148024, rel=1e-12)
    assert rt8.get_value("Mode", 0) == pytest.approx(110.0)
    assert rt8.get_value("Min", 0) == pytest.approx(100.0)
    assert rt8.get_value("Max", 0) == pytest.approx(163.0)
    assert rt8.get_value("IntDen", 0) == pytest.approx(13150.0)
    assert rt8.get_value("RawIntDen", 0) == pytest.approx(13150.0)
    assert rt8.get_value("Median", 0) == pytest.approx(132.0)

    # Particle 1: circle at (44, 40) r=7
    assert rt8.get_label(1) == "signal8"
    assert rt8.get_value("Area", 1) == pytest.approx(149.0)
    assert rt8.get_value("Mean", 1) == pytest.approx(185.50335570469798, rel=1e-12)
    assert rt8.get_value("StdDev", 1) == pytest.approx(5.651625168174035, rel=1e-12)
    assert rt8.get_value("Mode", 1) == pytest.approx(179.0)
    assert rt8.get_value("Min", 1) == pytest.approx(176.0)
    assert rt8.get_value("Max", 1) == pytest.approx(200.0)
    assert rt8.get_value("IntDen", 1) == pytest.approx(27640.0)
    assert rt8.get_value("RawIntDen", 1) == pytest.approx(27640.0)
    assert rt8.get_value("Median", 1) == pytest.approx(185.0)

    # 16-bit redirect
    analyzer.set_redirect_image(sig16_imp)
    rt16 = ResultsTable()
    pa16 = pa_mod.ParticleAnalyzer(pa_mod.SHOW_NONE, opts, rt16, 0, 1e9)
    assert pa16.analyze(mask_imp) is True
    assert rt16.size() == 2

    assert rt16.get_value("Area", 0) == pytest.approx(100.0)
    assert rt16.get_value("Mean", 0) == pytest.approx(1315.0)
    assert rt16.get_value("Min", 0) == pytest.approx(1000.0)
    assert rt16.get_value("Max", 0) == pytest.approx(1630.0)
    assert rt16.get_value("IntDen", 0) == pytest.approx(131500.0)
    assert rt16.get_value("RawIntDen", 0) == pytest.approx(131500.0)
    assert rt16.get_value("Median", 0) == pytest.approx(1320.0)

    assert rt16.get_value("Area", 1) == pytest.approx(149.0)
    assert rt16.get_value("Mean", 1) == pytest.approx(3855.0335570469797, rel=1e-12)
    assert rt16.get_value("Min", 1) == pytest.approx(3760.0)
    assert rt16.get_value("Max", 1) == pytest.approx(4000.0)
    assert rt16.get_value("IntDen", 1) == pytest.approx(574400.0)
    assert rt16.get_value("RawIntDen", 1) == pytest.approx(574400.0)
    assert rt16.get_value("Median", 1) == pytest.approx(3850.0)


def test_particle_analyzer_redirect_via_macro_set_measurements():
    """End-to-end IJ1 macro: `Set Measurements... redirect=signal8` + `Analyze Particles...`."""
    mask_imp, sig8_imp, _, _ = _synthetic_mask_and_signals()
    mask_imp.set_threshold(128, 255, 0)
    WindowManager.add_image(mask_imp)
    WindowManager.add_image(sig8_imp)
    WindowManager.set_current_image(mask_imp)

    script = (
        'selectWindow("mask_img");\n'
        'run("Set Measurements...", "area mean min integrated redirect=signal8 decimal=3");\n'
        'run("Analyze Particles...", "size=0-Infinity clear");\n'
        'n = nResults;\n'
        'm0 = getResult("Mean", 0);\n'
        'm1 = getResult("Mean", 1);\n'
        'id0 = getResult("IntDen", 0);\n'
        'id1 = getResult("IntDen", 1);\n'
    )
    interp = Interpreter()
    interp.run(script)

    rt = analyzer.get_results_table()
    assert rt.size() == 2
    assert rt.get_value("Mean", 0) == pytest.approx(131.5)
    assert rt.get_value("Mean", 1) == pytest.approx(185.50335570469798, rel=1e-12)
    assert rt.get_value("IntDen", 0) == pytest.approx(13150.0)
    assert rt.get_value("IntDen", 1) == pytest.approx(27640.0)


def test_particle_analyzer_redirect_stack_slice_matching():
    """`ParticleAnalyzer.java:507-512`: redirect stack uses matching slice index."""
    mask_s = np.zeros((1, 2, 1, 32, 32), dtype=np.uint8)
    mask_s[0, 0, 0, 5:15, 5:15] = 255
    mask_s[0, 1, 0, 5:15, 5:15] = 255
    sig_s = np.zeros((1, 2, 1, 32, 32), dtype=np.uint8)
    sig_s[0, 0, 0, :, :] = 40
    sig_s[0, 1, 0, :, :] = 180

    m_imp = ImagePlus("mask_s", mask_s, GRAY8)
    s_imp = ImagePlus("sig_s", sig_s, GRAY8)
    m_imp.set_threshold(128, 255, 0)
    analyzer.set_redirect_image(s_imp)

    m_imp.set_slice(2)
    rt = ResultsTable()
    pa = pa_mod.ParticleAnalyzer(pa_mod.SHOW_NONE, M.AREA | M.MEAN, rt, 0, 1e9)
    assert pa.analyze(m_imp) is True
    assert rt.size() == 1
    assert rt.get_value("Area", 0) == pytest.approx(100.0)
    assert rt.get_value("Mean", 0) == pytest.approx(180.0)


# ---------------------------------------------------------------------------
# 3. Redirect error handling: dimension mismatch & closed target
# ---------------------------------------------------------------------------

def test_redirect_dimension_mismatch_aborts_with_exact_ij1_error():
    """`Analyzer.java:357-362`: mismatched dimensions report exact IJ1 error and abort."""
    mask_imp = ImagePlus.from_array("mask_a", np.full((32, 32), 255, dtype=np.uint8), image_type=GRAY8)
    wrong_imp = ImagePlus.from_array("wrong_sz", np.full((32, 40), 99, dtype=np.uint8), image_type=GRAY8)
    WindowManager.add_image(mask_imp)
    WindowManager.add_image(wrong_imp)
    WindowManager.set_current_image(mask_imp)

    executer.run_with_options(
        "Set Measurements...",
        "area mean redirect=wrong_sz decimal=3",
        mask_imp,
    )
    assert analyzer.is_redirect_image() is True

    # Measure
    rt = ResultsTable()
    analyzer.Analyzer(mask_imp, M.AREA | M.MEAN, rt).measure()
    assert rt.size() == 0
    assert macro.aborted() is True
    assert IJ.get_error_message() == (
        'Redirect image ("wrong_sz") \nis not the same size as the current image.'
    )

    # ParticleAnalyzer also returns False cleanly
    macro.reset_abort()
    mask_imp.set_threshold(128, 255, 0)
    pa = pa_mod.ParticleAnalyzer(pa_mod.SHOW_NONE, M.AREA | M.MEAN, ResultsTable(), 0, 1e9)
    assert pa.analyze(mask_imp) is False
    assert macro.aborted() is True
    assert IJ.get_error_message() == (
        'Redirect image ("wrong_sz") \nis not the same size as the current image.'
    )


def test_redirect_closed_image_resets_target_and_aborts_with_exact_ij1_error():
    """`Analyzer.java:350-356`: closed redirect image triggers not-found error and resets target."""
    mask_imp = ImagePlus.from_array("mask_b", np.full((32, 32), 255, dtype=np.uint8), image_type=GRAY8)
    sig_imp = ImagePlus.from_array("temp_sig", np.full((32, 32), 50, dtype=np.uint8), image_type=GRAY8)
    WindowManager.add_image(mask_imp)
    WindowManager.add_image(sig_imp)
    WindowManager.set_current_image(mask_imp)

    executer.run_with_options(
        "Set Measurements...",
        "area mean redirect=temp_sig decimal=3",
        mask_imp,
    )
    assert analyzer.is_redirect_image() is True

    # Close the redirect image
    sig_imp.close()
    assert WindowManager.get_image(sig_imp.id) is None

    rt = ResultsTable()
    analyzer.Analyzer(mask_imp, M.AREA | M.MEAN, rt).measure()
    assert rt.size() == 0
    assert macro.aborted() is True
    assert analyzer.is_redirect_image() is False  # :353 resets redirectTarget = 0
    assert IJ.get_error_message() == 'Redirect image ("temp_sig")\nnot found.'

    # Re-arm via set_redirect_image on an open image, then close and test ParticleAnalyzer
    macro.reset_abort()
    sig2 = ImagePlus.from_array("temp_sig2", np.full((32, 32), 50, dtype=np.uint8), image_type=GRAY8)
    WindowManager.add_image(sig2)
    analyzer.set_redirect_image(sig2)
    sig2.close()
    mask_imp.set_threshold(128, 255, 0)
    pa = pa_mod.ParticleAnalyzer(pa_mod.SHOW_NONE, M.AREA | M.MEAN, ResultsTable(), 0, 1e9)
    assert pa.analyze(mask_imp) is False
    assert macro.aborted() is True
    assert analyzer.is_redirect_image() is False
    assert IJ.get_error_message() == 'Redirect image ("temp_sig2")\nnot found.'


# ---------------------------------------------------------------------------
# 4. OvalRoi.drawPixels, Edit > Draw, OvalRoi.draw, and Overlay Flatten
# ---------------------------------------------------------------------------

#: Exact 100 perimeter pixels of `new OvalRoi(10, 12, 30, 20).drawPixels(ip)`
#: measured in headless ImageJ 1.54p.
_IJ1_OVAL_DRAW_PIXELS_10_12_30_20 = frozenset({
    (20, 12), (21, 12), (22, 12), (23, 12), (24, 12), (25, 12), (26, 12), (27, 12),
    (28, 12), (29, 12), (30, 12), (17, 13), (18, 13), (19, 13), (20, 13), (30, 13),
    (31, 13), (32, 13), (33, 13), (15, 14), (16, 14), (17, 14), (33, 14), (34, 14),
    (35, 14), (14, 15), (15, 15), (35, 15), (36, 15), (12, 16), (13, 16), (14, 16),
    (36, 16), (37, 16), (38, 16), (12, 17), (38, 17), (11, 18), (12, 18), (38, 18),
    (39, 18), (10, 19), (11, 19), (39, 19), (40, 19), (10, 20), (40, 20), (10, 21),
    (40, 21), (10, 22), (40, 22), (10, 23), (40, 23), (10, 24), (40, 24), (10, 25),
    (11, 25), (39, 25), (40, 25), (11, 26), (12, 26), (38, 26), (39, 26), (12, 27),
    (38, 27), (12, 28), (13, 28), (14, 28), (36, 28), (37, 28), (38, 28), (14, 29),
    (15, 29), (35, 29), (36, 29), (15, 30), (16, 30), (17, 30), (33, 30), (34, 30),
    (35, 30), (17, 31), (18, 31), (19, 31), (20, 31), (30, 31), (31, 31), (32, 31),
    (33, 31), (20, 32), (21, 32), (22, 32), (23, 32), (24, 32), (25, 32), (26, 32),
    (27, 32), (28, 32), (29, 32), (30, 32),
})

#: Exact 24 pixels of Java2D `drawOval(4, 4, 8, 8)` with `KEY_ANTIALIASING=OFF`
#: (`docs/wayfinder/flatten-reference.tsv` `java2d/off/drawOval`).
_JAVA2D_OFF_DRAW_OVAL_4_4_8_8 = frozenset({
    (7, 4), (8, 4), (9, 4),
    (5, 5), (6, 5), (10, 5), (11, 5),
    (5, 6), (11, 6),
    (4, 7), (12, 7),
    (4, 8), (12, 8),
    (4, 9), (12, 9),
    (5, 10), (11, 10),
    (5, 11), (6, 11), (10, 11), (11, 11),
    (7, 12), (8, 12), (9, 12),
})

#: Exact 46 pixels of Java2D `fillOval(4, 4, 8, 8)` with `KEY_ANTIALIASING=OFF`.
_JAVA2D_OFF_FILL_OVAL_4_4_8_8 = frozenset({
    (6, 5), (7, 5), (8, 5), (9, 5), (10, 5),
    (5, 6), (6, 6), (7, 6), (8, 6), (9, 6), (10, 6), (11, 6),
    (5, 7), (6, 7), (7, 7), (8, 7), (9, 7), (10, 7), (11, 7),
    (4, 8), (5, 8), (6, 8), (7, 8), (8, 8), (9, 8), (10, 8), (11, 8),
    (5, 9), (6, 9), (7, 9), (8, 9), (9, 9), (10, 9), (11, 9),
    (5, 10), (6, 10), (7, 10), (8, 10), (9, 10), (10, 10), (11, 10),
    (6, 11), (7, 11), (8, 11), (9, 11), (10, 11),
})


def test_oval_roi_draw_pixels_matches_ij1_oracle():
    """`roi.draw_pixels` on `OvalRoi(10, 12, 30, 20)` matches IJ1 1.54p pixel-for-pixel."""
    plane = image_processor.Plane(np.zeros((64, 64), dtype=np.uint8), GRAY8)
    oval = roi_mod.Roi(10, 12, 30, 20, type=roi_mod.OVAL)
    out = roi_mod.draw_pixels(plane, oval, 255)
    drawn = {(int(x), int(y)) for y, x in np.argwhere(out.pixels != 0)}
    assert len(drawn) == 100
    assert drawn == _IJ1_OVAL_DRAW_PIXELS_10_12_30_20
    assert out.pixels[22, 25] == 0  # interior remains untouched


def test_edit_draw_with_oval_roi_on_8bit_and_rgb():
    """`Edit > Draw` burns the exact IJ1 oval perimeter into 8-bit and RGB images."""
    toolbar.set_foreground_color((255, 255, 255))

    imp8 = ImagePlus.from_array("ov8", np.zeros((64, 64), dtype=np.uint8), image_type=GRAY8)
    imp8.roi = roi_mod.Roi(10, 12, 30, 20, type=roi_mod.OVAL)
    WindowManager.add_image(imp8)
    WindowManager.set_current_image(imp8)
    executer.run("Draw")
    drawn8 = {(int(x), int(y)) for y, x in np.argwhere(imp8.processor().pixels != 0)}
    assert drawn8 == _IJ1_OVAL_DRAW_PIXELS_10_12_30_20

    # RGB with red foreground
    toolbar.set_foreground_color((255, 0, 0))
    imp_rgb = ImagePlus.from_array(
        "ov_rgb", np.zeros((64, 64), dtype=np.uint32), image_type=COLOR_RGB
    )
    imp_rgb.roi = roi_mod.Roi(10, 12, 30, 20, type=roi_mod.OVAL)
    WindowManager.add_image(imp_rgb)
    WindowManager.set_current_image(imp_rgb)
    executer.run("Draw")
    px_rgb = imp_rgb.processor().pixels & 0xFFFFFF
    drawn_rgb = {(int(x), int(y)) for y, x in np.argwhere(px_rgb == 0xFF0000)}
    assert drawn_rgb == _IJ1_OVAL_DRAW_PIXELS_10_12_30_20


def test_draw_roi_dispatches_oval_with_fill_stroke_and_inset_handles():
    """`roi.draw_roi` transcribes `OvalRoi.draw(Graphics)` (`OvalRoi.java:248-300`)."""
    # Stroke-only with handles (QtPainter / RecordingPainter path)
    rp = _RecordingPainter()
    oval = roi_mod.Roi(10, 20, 100, 60, type=roi_mod.OVAL, stroke_color=(0, 255, 0))
    roi_mod.draw_roi(rp, 10, 20, 100, 60, 1.0, show_handles=True, roi=oval)
    assert ("set_color", (0, 255, 0)) in rp.ops
    assert ("set_antialias", True) in rp.ops
    assert ("draw_oval", 10, 20, 100, 60) in rp.ops
    # 8 handles -> 16 fill_rect ops (outer + inner per handle), corners inset by 0.14645
    fill_rects = [op for op in rp.ops if op[0] == "fill_rect"]
    assert len(fill_rects) == 16

    # Fill + stroke without handles (overlay path)
    rp2 = _RecordingPainter()
    oval_filled = roi_mod.Roi(
        10, 12, 30, 20, type=roi_mod.OVAL,
        stroke_color=(255, 0, 0), fill_color=(0, 0, 255), anti_alias=False,
    )
    roi_mod.draw_roi(rp2, 10, 12, 30, 20, 1.0, show_handles=False, roi=oval_filled)
    assert ("set_antialias", False) in rp2.ops
    assert ("set_color", (0, 0, 255)) in rp2.ops
    assert ("fill_oval", 10, 12, 30, 20) in rp2.ops
    assert ("set_color", (255, 0, 0)) in rp2.ops
    assert ("draw_oval", 10, 12, 30, 20) in rp2.ops
    assert not any(op[0] == "fill_rect" for op in rp2.ops)


def test_raster_painter_oval_aa_off_matches_java2d_and_aa_on_refuses():
    """`RasterPainter` matches `java2d/off/drawOval` & `fillOval` byte-for-byte; AA=ON refuses."""
    p_draw = RasterPainter(16, 16)
    p_draw.set_antialias(False)
    p_draw.set_color((255, 255, 255))
    p_draw.draw_oval(4, 4, 8, 8)
    got_draw = {(int(x), int(y)) for y, x in np.argwhere((p_draw.buffer & 0xFFFFFF) == 0xFFFFFF)}
    assert got_draw == _JAVA2D_OFF_DRAW_OVAL_4_4_8_8

    p_fill = RasterPainter(16, 16)
    p_fill.set_antialias(False)
    p_fill.set_color((255, 255, 255))
    p_fill.fill_oval(4, 4, 8, 8)
    got_fill = {(int(x), int(y)) for y, x in np.argwhere((p_fill.buffer & 0xFFFFFF) == 0xFFFFFF)}
    assert got_fill == _JAVA2D_OFF_FILL_OVAL_4_4_8_8

    # AA=ON stays refused so flatten-reference.tsv's byte-exact contract holds
    p_aa = RasterPainter(16, 16)
    p_aa.set_antialias(True)
    with pytest.raises(NotTranscribed):
        p_aa.draw_oval(4, 4, 8, 8)
    with pytest.raises(NotTranscribed):
        p_aa.fill_oval(4, 4, 8, 8)


def test_flatten_oval_overlay_on_8bit_and_rgb():
    """`ImagePlus.flatten()` renders crisp `OvalRoi` overlays (`anti_alias=False`) on 8-bit & RGB."""
    # 8-bit image with yellow stroked OvalRoi overlay
    imp8 = ImagePlus.from_array("ovl8", np.zeros((64, 64), dtype=np.uint8), image_type=GRAY8)
    ov_stroke = roi_mod.Roi(
        10, 12, 30, 20, type=roi_mod.OVAL, stroke_color=(255, 255, 0), anti_alias=False
    )
    imp8.set_overlay([ov_stroke])
    flat8 = imp8.flatten()
    assert flat8.image_type == COLOR_RGB
    assert flat8.overlay is None
    px8 = flat8.processor().pixels & 0xFFFFFF
    ink8 = np.argwhere(px8 != 0)
    assert len(ink8) == 72  # matches headless IJ1 1.54p count=72 for OvalRoi(10,12,30,20)
    assert {int(px8[y, x]) for y, x in ink8} == {0xFFFF00}
    assert px8[22, 25] == 0  # interior untouched

    # RGB image with filled + stroked OvalRoi overlay
    bg_rgb = np.full((32, 32), 0x102030, dtype=np.uint32)
    imp_rgb = ImagePlus.from_array("ovl_rgb", bg_rgb, image_type=COLOR_RGB)
    ov_both = roi_mod.Roi(
        4, 4, 8, 8, type=roi_mod.OVAL,
        fill_color=(0, 128, 255), stroke_color=(255, 0, 0), anti_alias=False,
    )
    imp_rgb.set_overlay([ov_both])
    flat_rgb = imp_rgb.flatten()
    px_rgb = flat_rgb.processor().pixels & 0xFFFFFF
    red_pts = {(int(x), int(y)) for y, x in np.argwhere(px_rgb == 0xFF0000)}
    blue_pts = {(int(x), int(y)) for y, x in np.argwhere(px_rgb == 0x0080FF)}
    assert red_pts == _JAVA2D_OFF_DRAW_OVAL_4_4_8_8
    assert blue_pts == (_JAVA2D_OFF_FILL_OVAL_4_4_8_8 - _JAVA2D_OFF_DRAW_OVAL_4_4_8_8)
    assert px_rgb[0, 0] == 0x102030  # background untouched
