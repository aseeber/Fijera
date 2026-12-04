"""B33-2 acceptance tests: GelAnalyzer, Analyzer, ParticleAnalyzer, and ProfilePlot."""
from __future__ import annotations

import ast
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

from pyfiji.ij1 import (  # noqa: E402
    analyzer,
    calibration,
    gel_analyzer,
    gui,
    image_plus,
    image_processor,
    image_statistics,
    macro,
    measurements,
    particle_analyzer as pa,
    prefs,
    profile_plot,
    recorder,
    roi as roi_module,
    toolbar,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus  # noqa: E402
from pyfiji.ij1.image_processor import Plane  # noqa: E402
from pyfiji.ij1.plugin_filter import DONE  # noqa: E402
from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner  # noqa: E402
from pyfiji.ij1.results_table import ResultsTable  # noqa: E402
from pyfiji.ij1.roi import Roi  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

WAYFINDER = ROOT / "docs" / "wayfinder"

_GEL_STATICS = (
    "_statics_loaded",
    "save_id",
    "n_lanes",
    "save_n_lanes",
    "first_rect",
    "plots_canvas",
    "ip_lanes",
    "gel",
    "plot_height",
    "options",
    "uncalibrated_od",
    "label_with_percentages",
    "outline_lanes",
    "invert_peaks",
    "vertical_scale_factor",
    "horizontal_scale_factor",
    "overlay",
    "is_vertical",
    "show_lane_dialog",
)


@pytest.fixture(autouse=True)
def _clean_state():
    saved_gel = {name: getattr(gel_analyzer, name) for name in _GEL_STATICS}
    saved_x = list(gel_analyzer.x)
    saved_pa_opts = pa._static_options
    saved_glasbey = pa._glasbey_lut
    saved_show_listener = image_plus.show_listener
    saved_max_bounds = gui.max_window_bounds_listener
    saved_screen_bounds = gui.screen_bounds_listener
    saved_rec_listener = recorder.show_listener
    saved_tool = toolbar.get_tool_id()
    saved_fg = toolbar.get_foreground_color()
    prefs.reset()
    yield
    for name, value in saved_gel.items():
        setattr(gel_analyzer, name, value)
    gel_analyzer.x[:] = saved_x
    pa._static_options = saved_pa_opts
    pa._static_min_size, pa._static_max_size = pa.DEFAULT_MIN_SIZE, pa.DEFAULT_MAX_SIZE
    pa._static_min_circularity, pa._static_max_circularity = 0.0, 1.0
    pa._static_show_choice = pa.NOTHING
    pa._pixel_units = False
    pa._glasbey_lut = saved_glasbey
    pa.set_results_table(None)
    pa.set_summary_table(None)
    analyzer.set_results_table(None)
    analyzer._load_statics()
    analyzer._redirect_target = 0
    analyzer._redirect_title = ""
    analyzer._redirect_image = None
    profile_plot.reset()
    if recorder.instance is not None:
        recorder.instance.close()
    recorder.reset_statics()
    recorder.show_listener = saved_rec_listener
    image_plus.show_listener = saved_show_listener
    gui.max_window_bounds_listener = saved_max_bounds
    gui.screen_bounds_listener = saved_screen_bounds
    toolbar.set_tool(saved_tool)
    toolbar.set_foreground_color(saved_fg)
    macro.set_options(None)
    macro.reset_abort()
    IJ.logs.clear()
    prefs.reset()
    WindowManager.reset()


def _synthetic_gel() -> ImagePlus:
    """Create a 120x100 8-bit gel image with two vertical lanes and dark bands."""
    arr = np.full((100, 120), 255, dtype=np.uint8)
    # Lane 1 (x=10..30): strong band at y=30..45, weaker band at y=60..70
    arr[30:45, 12:28] = 40
    arr[60:70, 12:28] = 130
    # Lane 2 (x=50..70): band at y=35..50
    arr[35:50, 52:68] = 80
    imp = ImagePlus("gel_sample.tif", arr, GRAY8)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. AST zero-refusal verification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel_path,module",
    [
        ("src/pyfiji/ij1/gel_analyzer.py", gel_analyzer),
        ("src/pyfiji/ij1/analyzer.py", analyzer),
        ("src/pyfiji/ij1/particle_analyzer.py", pa),
        ("src/pyfiji/ij1/profile_plot.py", profile_plot),
    ],
)
def test_zero_not_transcribed_raises_via_ast(rel_path, module):
    """Assert via ast.parse that all 4 target modules have 0 NotTranscribed raises."""
    path = ROOT / rel_path
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{rel_path} must remain LF-only"
    tree = ast.parse(raw.decode("utf-8"), filename=str(path))
    raises = [node for node in ast.walk(tree) if isinstance(node, ast.Raise)]
    for r in raises:
        src_seg = ast.get_source_segment(raw.decode("utf-8"), r) or ""
        assert "NotTranscribed" not in src_seg, f"{rel_path} still raises NotTranscribed"
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    for c in calls:
        if isinstance(c.func, ast.Name):
            assert c.func.id != "_refuse", f"{rel_path} still calls _refuse"
            assert c.func.id != "NotTranscribed", f"{rel_path} still constructs NotTranscribed"
    assert module.NOT_TRANSCRIBED == {}


# ---------------------------------------------------------------------------
# 2. GelAnalyzer end-to-end
# ---------------------------------------------------------------------------


def test_gel_analyzer_end_to_end():
    """End-to-end: Select First/Next Lane, Plot/Re-plot, mouse_pressed/released, Label, Outline, Reset."""
    shown_windows: list[ImagePlus] = []

    def _capture_show(imp_obj):
        shown_windows.append(imp_obj)
        WindowManager.add_image(imp_obj)
        WindowManager.set_current_image(imp_obj)
        return object()

    image_plus.show_listener = _capture_show

    imp = _synthetic_gel()
    ga = gel_analyzer.GelAnalyzer()

    # Select First Lane (20x80 vertical lane)
    imp.roi = Roi(10, 10, 20, 80)
    ga.run("first")
    assert gel_analyzer.n_lanes == 1
    assert gel_analyzer.is_vertical is True
    assert gel_analyzer.gel is imp

    # Select Next Lane
    imp.roi = Roi(50, 10, 20, 80)
    ga.run("next")
    assert gel_analyzer.n_lanes == 2

    # Plot Lanes
    ga.run("plot")
    assert gel_analyzer.n_lanes == 0
    assert gel_analyzer.save_n_lanes == 2
    assert isinstance(gel_analyzer.plots_canvas, gel_analyzer.PlotsCanvas)
    plots_imp = gel_analyzer.plots_canvas.imp
    assert plots_imp.title == "Plots of gel_sample"
    assert (plots_imp.min_threshold, plots_imp.max_threshold) == (0.0, 0.0)
    assert toolbar.get_tool_id() == toolbar.LINE

    # Re-plot Lanes with updated vertical scale factor
    orig_h = plots_imp.height
    gel_analyzer.vertical_scale_factor = 1.5
    WindowManager.set_current_image(imp)
    ga.run("replot")
    plots_imp = gel_analyzer.plots_canvas.imp
    assert plots_imp.height > orig_h
    assert gel_analyzer.save_n_lanes == 2

    # Close baseline with simulated line + mouse_released, then wand click with mouse_pressed
    # Draw a closed triangle/peak inside lane 1 area on the plots image so Wand traces a clean peak
    px_arr = plots_imp.plane()
    top = 16
    base = top + gel_analyzer.plot_height
    # Draw a clean closed triangular peak in white background (0 = black border, 255 = white inside)
    for dx in range(100, 141):
        px_arr[base - 60:base, dx] = 255
    pen = image_processor._Pen(plots_imp.processor(), 0, 1)
    pen.move_to(100, base)
    pen.line_to(120, base - 50)
    pen.line_to(140, base)
    pen.line_to(100, base)
    plots_imp.plane()[...] = pen.pixels

    # Simulate drawing baseline via mouse_released with a LINE ROI
    plots_imp.roi = Roi(100, base, 40, 0, type=roi_module.LINE, bounds=(100.0, float(base), 140.0, float(base)))
    gel_analyzer.plots_canvas.mouse_released()
    assert plots_imp.roi is None
    assert plots_imp.plane()[base, 120] == 0

    # Switch to Wand and click inside the closed peak
    toolbar.set_tool(toolbar.WAND)
    gel_analyzer.plots_canvas.mouse_pressed(120, base - 20)
    assert gel_analyzer.plots_canvas.counter == 1
    rt = analyzer.get_results_table()
    assert rt.size() == 1
    area1 = rt.get_value("Area", 0)
    assert area1 > 0.0

    # Click a second closed peak in lane 2
    base2 = top + 2 * gel_analyzer.plot_height
    px_arr = plots_imp.plane()
    px_arr[base2 - 50:base2 + 1, 200:241] = 255
    pen2 = image_processor._Pen(plots_imp.processor(), 0, 1)
    pen2.move_to(200, base2)
    pen2.line_to(220, base2 - 40)
    pen2.line_to(240, base2)
    pen2.line_to(200, base2)
    plots_imp.plane()[...] = pen2.pixels
    gel_analyzer.plots_canvas.mouse_pressed(220, base2 - 15)
    assert gel_analyzer.plots_canvas.counter == 2
    assert rt.size() == 2

    # Label Peaks
    before_label = plots_imp.plane().copy()
    ga.run("label")
    assert gel_analyzer.plots_canvas.counter == 0
    assert rt.size() == 2
    percents = rt.get_column("Percent")
    assert sum(percents) == pytest.approx(100.0, abs=1e-6)
    assert not np.array_equal(before_label, plots_imp.plane())

    # Outline Lanes ("draw")
    WindowManager.set_current_image(imp)
    ga.run("draw")
    lanes_imps = [w for w in shown_windows if w.title == "Lanes of gel_sample"]
    assert len(lanes_imps) == 1
    lanes_imp = lanes_imps[0]
    assert tuple(lanes_imp.color_model.palette[1]) == (255, 0, 0)
    assert np.any(lanes_imp.plane() == 1)
    assert imp.roi is None

    # Reset
    ga.run("reset")
    assert gel_analyzer.n_lanes == 0
    assert gel_analyzer.save_n_lanes == 0
    assert gel_analyzer.save_id == 0
    assert gel_analyzer.overlay is None
    assert gel_analyzer.plots_canvas.counter == 0


# ---------------------------------------------------------------------------
# 3. Analyzer POINT (save_points) and wide-line measure_length
# ---------------------------------------------------------------------------


def test_analyzer_point_and_multipoint_measurements():
    """Verify measure_point and save_points for single-point, multi-point, stack, and FHT."""
    arr = np.arange(100, dtype=np.uint8).reshape(10, 10)
    imp = ImagePlus("pts.tif", arr, GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 2.0
    cal.pixel_height = 3.0
    imp.set_calibration(cal)

    # Multi-point ROI with 2 points
    imp.roi = roi_module.polygon_roi_from_points([2.5, 7.0], [3.5, 8.0], roi_module.POINT, sub_pixel=True)
    rt = ResultsTable()
    a = analyzer.Analyzer(
        imp,
        measurements.AREA | measurements.MEAN | measurements.CENTER_OF_MASS,
        rt,
    )
    a.measure()
    assert rt.size() == 2
    assert rt.get_value("Area", 0) == 0.0
    assert rt.get_value("Area", 1) == 0.0
    # X/Y are calibrated via cal.get_x / cal.get_y_with_height
    assert rt.get_value("X", 0) == pytest.approx(cal.get_x(2.5))
    assert rt.get_value("Y", 0) == pytest.approx(cal.get_y_with_height(3.5, 10))
    assert rt.get_value("X", 1) == pytest.approx(cal.get_x(7.0))
    assert rt.get_value("Y", 1) == pytest.approx(cal.get_y_with_height(8.0, 10))
    # Mean at (round(2.5), round(3.5)) = (3, 4) -> 43.0; at (7, 8) -> 87.0
    assert rt.get_value("Mean", 0) == pytest.approx(43.0)
    assert rt.get_value("Mean", 1) == pytest.approx(87.0)
    assert rt.get_value("XM", 0) == pytest.approx(2.5)
    assert rt.get_value("YM", 0) == pytest.approx(3.5)

    # FHT property writes R and Theta matching Analyzer.java:798-808
    imp_fht = ImagePlus("fht.tif", np.zeros((16, 16), dtype=np.uint8), GRAY8)
    imp_fht.set_property("FHT", object())
    imp_fht.roi = roi_module.polygon_roi_from_points([12.0], [4.0], roi_module.POINT, sub_pixel=True)
    rt_fht = ResultsTable()
    a_fht = analyzer.Analyzer(imp_fht, measurements.MEAN, rt_fht)
    a_fht.measure()
    assert rt_fht.size() == 1
    # center=8.0, y_fht = 16 - 4 - 1 = 11.0, dx=4, dy=3 -> r=5.0, R=16/5=3.2, theta=atan2(3,4)*180/pi
    assert rt_fht.get_value("R", 0) == pytest.approx(16.0 / 5.0)
    assert rt_fht.get_value("Theta", 0) == pytest.approx(math.degrees(math.atan2(3.0, 4.0)))


def test_analyzer_wide_line_measure_length():
    """Verify wide-line measure_length uses convertLineToArea/line_area_mask + ImageStatistics."""
    yy, xx = np.mgrid[0:30, 0:30]
    arr = ((xx * 3 + yy * 5) % 256).astype(np.uint8)
    imp = ImagePlus("wide.tif", arr, GRAY8)
    line_roi = Roi(5, 10, 15, 0, type=roi_module.LINE, bounds=(5.0, 10.0, 20.0, 10.0), stroke_width=5.0)
    imp.roi = line_roi

    rt = ResultsTable()
    m = measurements.AREA | measurements.MEAN | measurements.STD_DEV | measurements.MIN_MAX | measurements.CENTROID
    a = analyzer.Analyzer(imp, m, rt)
    a.measure()
    assert rt.size() == 1

    # Compare directly against roi.line_area_mask + image_statistics.get_statistics
    ax, ay, mask = roi_module.line_area_mask(line_roi)
    expected = image_statistics.get_statistics(
        imp.processor(),
        measurements.AREA | measurements.MEAN | measurements.STD_DEV | measurements.MODE | measurements.MIN_MAX,
        imp.calibration,
        rect=(ax, ay, int(mask.shape[1]), int(mask.shape[0])),
        mask=mask,
    )
    assert rt.get_value("Area", 0) == pytest.approx(expected.area)
    assert rt.get_value("Mean", 0) == pytest.approx(expected.mean)
    assert rt.get_value("StdDev", 0) == pytest.approx(expected.std_dev)
    assert rt.get_value("Min", 0) == pytest.approx(expected.min)
    assert rt.get_value("Max", 0) == pytest.approx(expected.max)
    assert rt.get_value("Length", 0) == pytest.approx(15.0)
    assert rt.get_value("Angle", 0) == pytest.approx(0.0)
    assert rt.get_value("X", 0) == pytest.approx(12.5)
    assert rt.get_value("Y", 0) == pytest.approx(10.0)


# ---------------------------------------------------------------------------
# 4. ParticleAnalyzer: Overlay Masks (Glasbey), RGB Mask, smart recording
# ---------------------------------------------------------------------------


def test_particle_analyzer_overlay_masks_glasbey_and_fallback(tmp_path, monkeypatch):
    """Test Show: Overlay Masks both with missing Glasbey.lut (CYAN fallback) and with a 768B LUT."""
    arr = np.zeros((20, 20), dtype=np.uint8)
    arr[2:6, 2:6] = 255
    arr[10:15, 10:15] = 255
    imp = ImagePlus("particles.tif", arr, GRAY8)
    imp.set_threshold(200, 255, image_processor.NO_LUT_UPDATE)

    # 1. Missing Glasbey.lut -> logs "LUT not found:" and falls back to CYAN without raising
    monkeypatch.setattr(pa, "get_directory", lambda _kind: str(tmp_path / "missing_luts") + "/")
    pa._glasbey_lut = None
    out1 = ResultsTable()
    analyzer1 = pa.ParticleAnalyzer(pa.SHOW_OVERLAY_MASKS, measurements.AREA, out1)
    assert analyzer1.analyze(imp) is True
    assert analyzer1.particle_count == 2
    assert imp.overlay is not None
    assert imp.overlay.size() == 2
    assert imp.overlay.get(0).fill_color == pa.CYAN
    assert imp.overlay.get(0).stroke_color is None
    assert any("LUT not found:" in line for line in IJ.logs)

    # 2. Valid 768-byte Glasbey.lut -> uses entry (index + 5)
    lut_dir = tmp_path / "luts"
    lut_dir.mkdir()
    r = np.arange(256, dtype=np.uint8)
    g = ((np.arange(256) * 2) % 256).astype(np.uint8)
    b = ((np.arange(256) * 3) % 256).astype(np.uint8)
    (lut_dir / "Glasbey.lut").write_bytes(r.tobytes() + g.tobytes() + b.tobytes())

    monkeypatch.setattr(pa, "get_directory", lambda _kind: str(lut_dir) + "/")
    pa._glasbey_lut = None
    imp.set_overlay(None)
    out2 = ResultsTable()
    analyzer2 = pa.ParticleAnalyzer(pa.SHOW_OVERLAY_MASKS, measurements.AREA, out2)
    assert analyzer2.analyze(imp) is True
    assert imp.overlay.get(0).fill_color == (int(r[5]), int(g[5]), int(b[5]))
    assert imp.overlay.get(1).fill_color == (int(r[6]), int(g[6]), int(b[6]))


def test_particle_analyzer_rgb_mask_and_original_image():
    """Test RGB image with 'Mask' Plane and 'OriginalImage' property."""
    rgb_pixels = np.zeros((20, 20), dtype=np.uint32)
    # Paint particle pixels with packed RGB (100, 150, 200)
    rgb_pixels[3:7, 3:7] = (0xFF << 24) | (100 << 16) | (150 << 8) | 200
    rgb_imp = ImagePlus("rgb.tif", rgb_pixels, COLOR_RGB)

    # Without "Mask", setup refuses and returns DONE
    plugin_no_mask = pa.ParticleAnalyzer()
    assert plugin_no_mask.setup("", rgb_imp) == DONE

    # Attach "Mask" ByteProcessor and "OriginalImage"
    mask_arr = np.zeros((20, 20), dtype=np.uint8)
    mask_arr[3:7, 3:7] = 255
    mask_plane = Plane(mask_arr, GRAY8)
    rgb_imp.set_property("Mask", mask_plane)
    orig_imp = ImagePlus("orig.tif", rgb_pixels.copy(), COLOR_RGB)
    rgb_imp.set_property("OriginalImage", orig_imp)

    WindowManager.add_image(rgb_imp)
    WindowManager.set_current_image(rgb_imp)
    analyzer.set_measurements(measurements.AREA | measurements.MEAN)
    analyzer.set_results_table(None)
    macro.set_options("size=0-Infinity")
    try:
        runner = PlugInFilterRunner(pa.ParticleAnalyzer(), "Analyze Particles...", "")
    finally:
        macro.set_options(None)
    assert runner is not None
    rt = analyzer.get_results_table()
    assert rt.size() == 1
    assert rt.get_value("Area", 0) == 16.0
    # Unweighted RGB mean of (100, 150, 200) = 150.0
    assert rt.get_value("Mean", 0) == pytest.approx(150.0)


def test_analyze_particles_recorded_macro_matches_tsv(tmp_path):
    """Verify Analyze Particles... records exact lines from docs/wayfinder/recorded-macros.tsv."""
    lines = (WAYFINDER / "recorded-macros.tsv").read_text(encoding="utf-8").split("\n")
    want = {}
    for line in lines[1:]:
        if not line.strip():
            continue
        label, which, _n, text = line.split("\t")
        want.setdefault((label, which), []).append(text)

    home = tmp_path / "home"
    (home / ".imagej").mkdir(parents=True, exist_ok=True)
    shutil.copy2(WAYFINDER / "ij-prefs-fixture.txt", home / ".imagej" / "IJ_Prefs.txt")
    directory = tmp_path / "Analyze_Particles"
    directory.mkdir(parents=True, exist_ok=True)
    out_json = tmp_path / "recorded.json"

    script = """
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
directory = pathlib.Path(sys.argv[2])
out_json = pathlib.Path(sys.argv[3])
prefs_dir = pathlib.Path(sys.argv[4])
sys.path.insert(0, str(root / "src"))
sys.path.insert(0, str(root / "tools"))
from PySide6.QtWidgets import QApplication
_app = QApplication.instance() or QApplication([])
import command_survey as cs
from pyfiji.ij1 import executer, prefs, recorder
from pyfiji.ui.recorder import RecorderWindow
prefs.set_pyfiji_prefs_dir(prefs_dir)
cs.precondition("a", directory)
executer.register_menu_rows()
recorder.show_listener = RecorderWindow
executer.run("Record...")
recorder.record_in_macros = True
opts = f"path={directory.as_posix()}/o.tif"
executer.run_with_options("Analyze Particles...", opts)
pass_a = [ln for ln in recorder.get_text().split("\\n") if ln.strip()]
executer.run_with_options("Analyze Particles...", opts)
both = [ln for ln in recorder.get_text().split("\\n") if ln.strip()]
pass_b = both[len(pass_a):]
out_json.write_text(json.dumps({"pass_a": pass_a, "pass_b": pass_b}), encoding="utf-8")
"""
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONPATH=str(SRC))
    result = subprocess.run(
        [sys.executable, "-c", script, str(ROOT), str(directory), str(out_json), str(home / "PyFiji")],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, f"stderr:\n{result.stderr}\nstdout:\n{result.stdout}"
    data = json.loads(out_json.read_text(encoding="utf-8"))
    pass_a = data["pass_a"]
    pass_b = data["pass_b"]

    assert pass_a == want[("Analyze Particles...", "a")]
    assert pass_a == ['run("Analyze Particles...", "display clear overlay add");']
    assert pass_b == want[("Analyze Particles...", "b")]
    assert pass_b == ['run("Analyze Particles...", " ");']


# ---------------------------------------------------------------------------
# 5. ProfilePlot: RotatedRectRoi and get_plot_size
# ---------------------------------------------------------------------------


def test_profile_plot_rotated_rect_roi():
    """ProfilePlot on RotatedRectRoi matches the equivalent wide LINE profile."""
    yy, xx = np.mgrid[0:64, 0:64]
    arr = ((xx * 2 + yy * 3) % 256).astype(np.uint8)
    imp = ImagePlus("rot.tif", arr, GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 1.5
    cal.pixel_height = 2.0
    cal.set_unit("um")
    imp.set_calibration(cal)

    rot_roi = roi_module.make_rotated_rect_roi(10.0, 20.0, 45.0, 35.0, 8.0)
    imp.roi = rot_roi
    pp_rot = profile_plot.ProfilePlot(imp)
    assert pp_rot.get_profile() is not None

    # Equivalent Line from get_rotated_rect_params
    p0, p1, p2, p3, p4 = roi_module.get_rotated_rect_params(rot_roi)
    line_roi = Roi(
        min(int(p0 + 0.5), int(p2 + 0.5)),
        min(int(p1 + 0.5), int(p3 + 0.5)),
        abs(int(p2 + 0.5) - int(p0 + 0.5)),
        abs(int(p3 + 0.5) - int(p1 + 0.5)),
        type=roi_module.LINE,
        bounds=(p0, p1, p2, p3),
        stroke_width=p4,
    )
    imp.roi = line_roi
    pp_line = profile_plot.ProfilePlot(imp)

    assert np.allclose(pp_rot.get_profile(), pp_line.get_profile())
    assert pp_rot.x_inc == pytest.approx(pp_line.x_inc)


def test_profile_plot_get_plot_size():
    """Test ProfilePlot.get_plot_size clamping against MIN_WIDTH and screen bounds."""
    arr = np.zeros((40, 2500), dtype=np.uint8)
    imp = ImagePlus("wide_profile.tif", arr, GRAY8)

    # No profile -> None
    imp.roi = None
    assert profile_plot.ProfilePlot(imp).get_plot_size() is None

    # Short profile (< 350) -> clamped to MIN_WIDTH (350, 175)
    imp.roi = Roi(0, 0, 100, 10)
    gui.max_window_bounds_listener = lambda: (0, 0, 2560, 1392)
    assert profile_plot.ProfilePlot(imp).get_plot_size() == (350, 175)

    # Medium profile (500) -> (500, 250)
    imp.roi = Roi(0, 0, 500, 10)
    assert profile_plot.ProfilePlot(imp).get_plot_size() == (500, 250)

    # Huge profile (2000) on 2560-wide monitor -> capped at 1000 -> (1000, 500)
    imp.roi = Roi(0, 0, 2000, 10)
    assert profile_plot.ProfilePlot(imp).get_plot_size() == (1000, 500)

    # Smaller monitor (900 wide) -> capped at 900 - 200 = 700 -> (700, 350)
    gui.max_window_bounds_listener = lambda: (0, 0, 900, 700)
    assert profile_plot.ProfilePlot(imp).get_plot_size() == (700, 350)
