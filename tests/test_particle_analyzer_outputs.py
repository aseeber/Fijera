"""Tests for ParticleAnalyzer raster `show=` outputs, `in_situ`, `circularity`, `four`, and `EllipseFitter.draw_ellipse`."""
from __future__ import annotations

import math
import subprocess
import sys
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    ellipse_fitter,
    executer,
    image_plus,
    image_processor,
    macro,
    measurements as M,
    particle_analyzer as pa,
    prefs,
    recorder,
    undo,
    wand,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.image_processor import NO_LUT_UPDATE, Plane
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

LABEL = "Analyze Particles..."


@pytest.fixture(autouse=True)
def _clean():
    saved_name = threading.current_thread().name
    saved_options = pa._static_options
    saved_show_listener = image_plus.show_listener
    image_plus.show_listener = None
    prefs.reset()
    yield
    image_plus.show_listener = saved_show_listener
    pa._static_options = saved_options
    pa._static_min_size, pa._static_max_size = pa.DEFAULT_MIN_SIZE, pa.DEFAULT_MAX_SIZE
    pa._static_min_circularity, pa._static_max_circularity = 0.0, 1.0
    pa._static_show_choice = pa.NOTHING
    pa._pixel_units = False
    pa.set_roi_manager(None)
    pa.set_results_table(None)
    pa.set_summary_table(None)
    analyzer.set_results_table(None)
    analyzer._load_statics()
    prefs.reset()
    macro.set_options(None)
    macro.reset_abort()
    recorder.reset_statics()
    undo.Undo.reset()
    threading.current_thread().name = saved_name
    WindowManager.reset()
    WindowManager.set_temp_current_image(None)


def _thresholded(arr, title="particles.tif", lo=100, hi=255) -> ImagePlus:
    imp = ImagePlus.from_array(title, arr)
    imp.set_threshold(lo, hi, NO_LUT_UPDATE)
    return imp


def _two_shapes_board() -> np.ndarray:
    """16x16 board: a 4x4 square at (2,2)-(5,5) and a 5x5 ring with hole at (8,2)-(12,6)."""
    a = np.zeros((16, 16), dtype=np.uint8)
    a[2:6, 2:6] = 200
    a[2:7, 9:14] = 200
    a[4, 11] = 0
    return a


def _diagonal_board() -> np.ndarray:
    """12x12 board: diagonal pair at (2,2), (3,3) plus a 4x4 ring with hole at (6,6)-(10,10)."""
    a = np.zeros((12, 12), dtype=np.uint8)
    a[2, 2] = 200
    a[3, 3] = 200
    a[6:11, 6:11] = 200
    a[8, 8] = 0
    return a


def _circ_board() -> np.ndarray:
    """24x24 board with a 4x4 square (16px, raw circ>1), 2x5 bar (10px, circ~0.92), 1x10 bar (10px, circ~0.32)."""
    a = np.zeros((24, 24), dtype=np.uint8)
    a[2:6, 2:6] = 200       # 4x4 square -> pixelCount=16, raw circ > 1.0
    a[2:4, 10:15] = 200     # 2x5 bar    -> pixelCount=10, circ ~ 0.925
    a[12, 2:12] = 200       # 1x10 bar   -> pixelCount=10, circ ~ 0.325
    return a


# ---------------------------------------------------------------------------
# 1. Refusals retired & no PySide6 imported
# ---------------------------------------------------------------------------

def test_retired_refusals_and_no_pyside6():
    for key in ("show", "circularity", "insitu", "four"):
        assert key not in pa.NOT_TRANSCRIBED
    code = (
        "import sys, numpy as np; "
        "from pyfiji.ij1 import particle_analyzer as pa, ellipse_fitter, executer; "
        "from pyfiji.ij1.image_plus import ImagePlus; "
        "from pyfiji.ij1.image_processor import NO_LUT_UPDATE; "
        "from pyfiji.ij1.window_manager import WindowManager; "
        "a = np.zeros((16, 16), np.uint8); a[2:6, 2:6] = 200; "
        "imp = ImagePlus.from_array('t.tif', a); "
        "imp.set_threshold(100, 255, NO_LUT_UPDATE); "
        "WindowManager.add_image(imp); WindowManager.set_current_image(imp); "
        "executer.run_with_options('Analyze Particles...', 'show=Outlines clear', imp); "
        "executer.run_with_options('Analyze Particles...', 'show=Ellipses clear', imp); "
        "executer.run_with_options('Analyze Particles...', 'show=Masks in_situ clear', imp); "
        "assert 'PySide6' not in sys.modules, 'PySide6 must not be imported'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------------------
# 2. EllipseFitter.draw_ellipse
# ---------------------------------------------------------------------------

def test_ellipse_fitter_draw_ellipse_early_return_and_raster_draw():
    ef = ellipse_fitter.EllipseFitter()
    blank = Plane(np.full((20, 20), 255, dtype=np.uint8), GRAY8)
    # major == 0.0 and minor == 0.0 -> early return unchanged
    unchanged = ef.draw_ellipse(blank, value=0.0)
    assert unchanged is blank
    assert np.all(unchanged.pixels == 255)

    # Fit a 7x5 rectangle (no mask) and draw onto white canvas
    ef.fit(blank, rect=(4, 5, 7, 5), mask=None)
    assert ef.major > 0.0 and ef.minor > 0.0
    drawn = ef.draw_ellipse(blank, value=0.0)
    assert drawn.pixels.dtype == np.uint8
    assert np.any(drawn.pixels == 0)
    # Center (7.5, 7.5) -> rounded to (8, 8); ellipse boundary should surround it, not overwrite center
    assert drawn.pixels[8, 8] == 255
    # Verify half-up java_round_to_int is exercised for symmetric 3x3 mask (x_center=5.5, y_center=5.5 -> 6,6)
    mask3 = np.full((3, 3), 255, dtype=np.uint8)
    ef2 = ellipse_fitter.EllipseFitter()
    ef2.fit(blank, rect=(4, 4, 3, 3), mask=mask3)
    assert (ef2.x_center, ef2.y_center) == (5.5, 5.5)
    drawn2 = ef2.draw_ellipse(blank, value=0.0)
    # Center at (6, 6) is symmetric with radius ~1.69 -> (6-1..6+1) boundary drawn, (6,6) untouched
    assert drawn2.pixels[6, 6] == 255
    assert np.any(drawn2.pixels[4:9, 4:9] == 0)

    # Batch 31 (`B31-2`) transcribed make_roi
    ef2.make_roi(blank)
    assert ef2.n_coordinates > 0


# ---------------------------------------------------------------------------
# 3. 4-connected wand (`four`)
# ---------------------------------------------------------------------------

def test_four_connected_wand_constructor_and_macro():
    imp = _thresholded(_diagonal_board())

    # Default 8-connected: diagonal pair is 1 particle of area 2, ring is 1 particle of area 24
    rt8 = ResultsTable()
    p8 = pa.ParticleAnalyzer(pa.SHOW_NONE, M.AREA, rt8, 0.0, math.inf)
    assert p8.wand_mode == wand.Wand.LEGACY_MODE
    assert p8.analyze(imp) is True
    assert sorted(rt8.get_column("Area")) == [2.0, 24.0]

    # FOUR_CONNECTED constructor option: diagonal pair splits into two 1-px particles
    rt4 = ResultsTable()
    p4 = pa.ParticleAnalyzer(pa.SHOW_NONE | pa.FOUR_CONNECTED, M.AREA, rt4, 0.0, math.inf)
    assert p4.wand_mode == wand.Wand.FOUR_CONNECTED
    assert p4.analyze(imp) is True
    assert sorted(rt4.get_column("Area")) == [1.0, 1.0, 24.0]

    # Macro `four` sets wand_mode = FOUR_CONNECTED and show_dialog:429-430 sets INCLUDE_HOLES -> ring area 25
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "display clear four", imp)
    rt_macro = analyzer.get_results_table()
    assert sorted(rt_macro.get_column("Area")) == [1.0, 1.0, 25.0]


# ---------------------------------------------------------------------------
# 4. Circularity filter and `max_circularity > 1.0` raw rewrite
# ---------------------------------------------------------------------------

def test_circularity_filter_and_max_circularity_gt_1_raw_rewrite():
    imp = _thresholded(_circ_board())

    # Unfiltered: all 3 particles, Circ. clamped to 1.0 for the 4x4 square
    rt_all = ResultsTable()
    p_all = pa.ParticleAnalyzer(
        pa.SHOW_NONE, M.AREA | M.SHAPE_DESCRIPTORS, rt_all, 0.0, math.inf, 0.0, 1.0
    )
    assert p_all.analyze(imp) is True
    assert rt_all.size() == 3
    assert rt_all.get_value("Circ.", 0) == 1.0

    # Filter 0.80 - 1.00 excludes the 1x10 bar (~0.325), keeps 4x4 square and 2x5 bar
    rt_filt = ResultsTable()
    p_filt = pa.ParticleAnalyzer(
        pa.SHOW_NONE, M.AREA | M.SHAPE_DESCRIPTORS, rt_filt, 0.0, math.inf, 0.80, 1.0
    )
    assert p_filt.analyze(imp) is True
    assert sorted(rt_filt.get_column("Area")) == [10.0, 16.0]

    # Macro circularity=0.95-1.00 keeps only the 4x4 square (raw circ ~1.078, clamped to 1.0)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "circularity=0.95-1.00 display clear", imp)
    rt_macro = analyzer.get_results_table()
    assert rt_macro.size() == 1
    assert rt_macro.get_value("Area", 0) == 16.0

    # max_circularity > 1.0 rewrites "Circ." to the raw (unclamped) value when clamped value was 1.0
    rt_gt1 = ResultsTable()
    p_gt1 = pa.ParticleAnalyzer(
        pa.SHOW_NONE, M.AREA | M.SHAPE_DESCRIPTORS, rt_gt1, 0.0, math.inf, 0.0, 1.5
    )
    assert p_gt1.analyze(imp) is True
    expected_raw = 4.0 * math.pi * (16.0 / ((8.0 + 4.0 * math.sqrt(2.0)) ** 2))
    assert expected_raw > 1.0
    assert rt_gt1.get_value("Circ.", 0) == pytest.approx(expected_raw)
    # 2x5 bar was < 1.0 so it is NOT rewritten above 1.0
    assert rt_gt1.get_value("Circ.", 1) < 1.0


# ---------------------------------------------------------------------------
# 5. All 5 raster `show=` choices, `get_output_image()`, `hide_output_image`
# ---------------------------------------------------------------------------

def test_show_masks_polarity_inverted_lut_and_hide_flag():
    imp = _thresholded(_two_shapes_board(), title="cells.tif")

    # Without hide_output_image outside macro/UI, output_image.show() raises RuntimeError
    p_show = pa.ParticleAnalyzer(pa.SHOW_MASKS, M.AREA, ResultsTable(), 0.0, math.inf)
    with pytest.raises(RuntimeError, match="show_listener"):
        p_show.analyze(imp)

    # With set_hide_output_image(True), no show() call happens and get_output_image() returns output
    p_hide = pa.ParticleAnalyzer(pa.SHOW_MASKS, M.AREA, ResultsTable(), 0.0, math.inf)
    p_hide.set_hide_output_image(True)
    assert p_hide.analyze(imp) is True
    out = p_hide.get_output_image()
    assert out is not None
    assert out.title == "Mask of cells.tif"
    assert out.bit_depth() == 8
    assert out.is_inverted_lut() is True
    px = out.plane()
    assert px.dtype == np.uint8
    assert px[0, 0] == 0            # background = 0 (white under inverted LUT)
    assert px[2, 2] == 255          # 4x4 square particle = 255
    assert px[4, 11] == 0           # hole excluded when Include holes is off

    # With INCLUDE_HOLES, the ring's interior hole is included in the mask
    p_holes = pa.ParticleAnalyzer(
        pa.SHOW_MASKS | pa.INCLUDE_HOLES, M.AREA, ResultsTable(), 0.0, math.inf
    )
    p_holes.set_hide_output_image(True)
    assert p_holes.analyze(imp) is True
    assert p_holes.get_output_image().plane()[4, 11] == 255

    # SHOW_NONE returns None from get_output_image()
    p_none = pa.ParticleAnalyzer(pa.SHOW_NONE, M.AREA, ResultsTable(), 0.0, math.inf)
    assert p_none.analyze(imp) is True
    assert p_none.get_output_image() is None


def test_show_count_masks_16bit_labels():
    imp = _thresholded(_two_shapes_board(), title="cells.tif")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "show=[Count Masks] clear")
    out = WindowManager.temp_current_image
    assert out is not None
    assert out.title == "Count Masks of cells.tif"
    assert out.image_type == GRAY16
    assert out.bit_depth() == 16
    px = out.plane()
    assert px.dtype == np.uint16
    assert px[0, 0] == 0
    assert px[2, 2] == 1
    assert px[2, 9] == 2
    assert px[4, 11] == 0           # hole excluded without Include holes


def test_show_outlines_and_bare_outlines_lut_and_labels():
    imp = _thresholded(_two_shapes_board(), title="cells.tif")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    # Outlines: customLut index 1 is red (255,0,0), bg=255, outline=0, label text drawn at index 1
    executer.run_with_options(LABEL, "show=Outlines clear")
    out = WindowManager.temp_current_image
    assert out is not None
    assert out.title == "Drawing of cells.tif"
    assert out.image_type == GRAY8
    assert tuple(out.color_model.palette[1]) == (255, 0, 0)
    assert tuple(out.luts[0].palette[1]) == (255, 0, 0)
    px = out.plane()
    assert px[0, 0] == 255
    assert np.any(px == 0)          # outlines
    assert np.any(px == 1)          # particle count labels drawn at index 1

    # Bare Outlines: grayscale LUT, bg=255, outline=0, NO label index 1
    WindowManager.set_temp_current_image(None)
    executer.run_with_options(LABEL, "show=[Bare Outlines] clear")
    bare = WindowManager.temp_current_image
    assert bare is not None
    assert bare.title == "Drawing of cells.tif"
    assert bare.is_inverted_lut() is False
    assert tuple(bare.color_model.palette[1]) == (1, 1, 1)
    bpx = bare.plane()
    assert bpx[0, 0] == 255
    assert np.any(bpx == 0)
    assert not np.any(bpx == 1)


def test_show_ellipses_forces_ellipse_fit_without_adding_columns():
    imp = _thresholded(_two_shapes_board(), title="cells.tif")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    analyzer.set_measurements(M.AREA)
    executer.run_with_options(LABEL, "show=Ellipses display clear")
    out = WindowManager.temp_current_image
    assert out is not None
    assert out.title == "Drawing of cells.tif"
    assert out.image_type == GRAY8
    px = out.plane()
    assert px[0, 0] == 255
    assert np.any(px == 0)
    # :609-610 added ELLIPSE after Analyzer(imp, measurements, rt) at :578, so Major/Minor not added
    rt = analyzer.get_results_table()
    assert rt.get_column(ResultsTable.MAJOR) is None
    assert rt.get_column_headings().strip() == "Area"


def test_show_zero_particles_still_produces_blank_output():
    empty = _thresholded(np.zeros((10, 10), dtype=np.uint8), title="empty.tif")
    p = pa.ParticleAnalyzer(pa.SHOW_MASKS, M.AREA, ResultsTable(), 0.0, math.inf)
    p.set_hide_output_image(True)
    assert p.analyze(empty) is True
    out = p.get_output_image()
    assert out is not None
    assert out.title == "Mask of empty.tif"
    assert np.all(out.plane() == 0)


# ---------------------------------------------------------------------------
# 6. `in_situ` and multi-slice stack behavior
# ---------------------------------------------------------------------------

def test_in_situ_single_slice_polarity_and_undo():
    # prefs.black_background() defaults to True on this desktop
    assert prefs.black_background() is True
    imp = _thresholded(_two_shapes_board(), title="insitu.tif")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    # in_situ with Show: Nothing forces OUTLINES (:524-525), black_background=True -> bg=0, fg=255
    executer.run_with_options(LABEL, "in_situ clear", imp)
    assert undo.Undo.what == undo.TRANSFORM
    assert undo.Undo.image_id == imp.id
    assert tuple(imp.color_model.palette[1]) == (1, 1, 1)  # no customLut in in_situ
    px = imp.plane()
    assert px[0, 0] == 0
    assert np.any(px == 255)
    assert WindowManager.temp_current_image is None

    # With black_background=False, in_situ Outlines has bg=255, fg=0
    prefs.set_black_background(False)
    imp2 = _thresholded(_two_shapes_board(), title="insitu2.tif")
    WindowManager.add_image(imp2)
    WindowManager.set_current_image(imp2)
    executer.run_with_options(LABEL, "in_situ clear", imp2)
    assert imp2.plane()[0, 0] == 255
    assert np.any(imp2.plane() == 0)

    # With black_background=False and show=Masks + in_situ, LUT is inverted and bg=0, fg=255
    imp3 = _thresholded(_two_shapes_board(), title="insitu_mask.tif")
    WindowManager.add_image(imp3)
    WindowManager.set_current_image(imp3)
    executer.run_with_options(LABEL, "show=Masks in_situ clear", imp3)
    assert imp3.is_inverted_lut() is True
    assert imp3.plane()[0, 0] == 0
    assert imp3.plane()[2, 2] == 255


def test_in_situ_skips_undo_when_recorder_recording():
    recorder.recording = True
    imp = _thresholded(_two_shapes_board(), title="rec.tif")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "in_situ clear", imp)
    assert undo.Undo.what == undo.NOTHING


def test_multi_slice_stack_outputs_and_in_situ_slice_vs_stack():
    s1 = np.zeros((16, 16), dtype=np.uint8)
    s1[2:5, 2:5] = 200
    s2 = np.zeros((16, 16), dtype=np.uint8)
    s2[10:14, 10:14] = 200
    vol = np.stack([s1, s2])

    # Multi-slice stack output with show=[Count Masks] stack
    imp = _thresholded(vol, title="stk.tif")
    imp.calibration.pixel_width = 2.5
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "show=[Count Masks] stack clear")
    out = WindowManager.temp_current_image
    assert out is not None
    assert out.stack_size() == 2
    assert out.image_type == GRAY16
    assert out.calibration.pixel_width == 2.5
    # Slice 1 has particle 1 at (2:5, 2:5); slice 2 has particle 2 at (10:14, 10:14)
    assert out.planes.plane(0, 0, 0)[3, 3] == 1
    assert out.planes.plane(0, 0, 0)[11, 11] == 0
    assert out.planes.plane(0, 1, 0)[3, 3] == 0
    assert out.planes.plane(0, 1, 0)[11, 11] == 2

    # Single-slice in_situ on an 8-bit 2-slice stack (:1142-1143) replaces ONLY current slice
    imp_one = _thresholded(vol, title="one_slice.tif")
    WindowManager.add_image(imp_one)
    WindowManager.set_current_image(imp_one)
    executer.run_with_options(LABEL, "show=Masks in_situ clear", imp_one)
    assert imp_one.stack_size() == 2
    assert imp_one.planes.plane(0, 0, 0)[3, 3] == 255
    assert np.array_equal(imp_one.planes.plane(0, 1, 0), s2)

    # Full-stack in_situ (:1145) replaces both slices
    imp_all = _thresholded(vol, title="all_slices.tif")
    WindowManager.add_image(imp_all)
    WindowManager.set_current_image(imp_all)
    executer.run_with_options(LABEL, "show=Masks in_situ stack clear", imp_all)
    assert imp_all.stack_size() == 2
    assert imp_all.planes.plane(0, 0, 0)[3, 3] == 255
    assert imp_all.planes.plane(0, 1, 0)[11, 11] == 255
