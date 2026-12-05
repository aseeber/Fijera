"""Unit and integration tests for Brief B27-4: Straightener, wide-line profiles, and PolygonRoi splines."""
from __future__ import annotations

import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest


@pytest.fixture(autouse=True)
def _isolate_b27_globals():
    """Isolate image_plus.show_listener, WindowManager, IJ, macro, and straightener globals."""
    from pyfiji.ij1 import (
        calibration,
        composite_image,
        executer,
        image_plus,
        interpreter,
        macro,
        plot_window,
        prefs,
        straightener,
        text_window,
        window_manager,
    )
    from pyfiji.ij1.ij import IJ

    orig_show = image_plus.show_listener
    orig_tw_show = text_window.show_listener
    orig_tw_file = text_window.file_show_listener
    orig_log = IJ.log
    orig_logs = list(IJ.logs)
    orig_interp_err = interpreter.Interpreter.error
    orig_batch = interpreter.Interpreter.is_batch_mode()
    orig_proc_stack = straightener.process_stack
    orig_plot_interp = plot_window.interpolate
    orig_macro_opts = macro.get_options()
    orig_macro_running = IJ.macro_running()

    def _clear_wm():
        for title in list(window_manager.WindowManager.get_image_titles()):
            imp = window_manager.WindowManager.get_image_by_title(title)
            if imp is not None:
                imp.close()
        window_manager.WindowManager.set_current_image(None)
        window_manager.WindowManager.set_temp_current_image(None)

    IJ.logs.clear()
    macro.reset_abort()
    macro.set_options(None)
    _clear_wm()
    plot_window.interpolate = True
    straightener.process_stack = False
    yield
    _clear_wm()
    image_plus.show_listener = orig_show
    text_window.show_listener = orig_tw_show
    text_window.file_show_listener = orig_tw_file
    IJ.log = orig_log
    IJ.logs[:] = orig_logs
    interpreter.Interpreter.error = orig_interp_err
    interpreter.Interpreter.set_batch_mode(orig_batch)
    straightener.process_stack = orig_proc_stack
    plot_window.interpolate = orig_plot_interp
    macro.set_options(orig_macro_opts)
    macro.reset_abort()
    IJ.set_macro_running(orig_macro_running)


def _horizontal_gradient(w: int = 64, h: int = 40) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    return (xx * 2 + yy * 3).astype(np.uint8)


def test_fit_spline_and_straightening_on_roi():
    from pyfiji.ij1 import roi as roi_module

    poly = roi_module.polygon_roi_from_points(
        [10, 30, 50], [15, 35, 15], roi_module.POLYLINE
    )
    roi_module.fit_spline(poly, 25)
    assert poly.is_spline_fit()
    assert len(poly.x_spline) == 25
    assert poly.size() == 25

    poly.remove_spline_fit()
    assert not poly.is_spline_fit()

    roi_module.fit_spline_for_straightening(poly)
    assert poly.is_spline_fit()
    xs, ys = poly.float_polygon()
    assert len(xs) > 30
    dists = [math.hypot(xs[i + 1] - xs[i], ys[i + 1] - ys[i]) for i in range(len(xs) - 1)]
    assert all(0.9 <= d <= 1.1 for d in dists)

    # Degenerate zero-length polyline collapses to 1 point without raising
    zero = roi_module.polygon_roi_from_points([5, 5], [7, 7], roi_module.POLYLINE)
    roi_module.fit_spline_for_straightening(zero)
    assert zero.size() == 1


def test_straightener_line_polyline_freeline_and_wide_get_pixels():
    from pyfiji.ij1 import image_plus, profile_plot, roi as roi_module, straightener

    arr = _horizontal_gradient(64, 40)
    imp = image_plus.ImagePlus.from_array("grad", arr, image_type=image_plus.GRAY8)

    # Horizontal wide line from x=10..40 at y=20, stroke_width=5 (rows 18..22)
    line = roi_module.Roi(
        10, 20, 30, 0, type=roi_module.LINE, stroke_width=5.0,
        bounds=(10.0, 20.0, 40.0, 20.0),
    )
    imp.roi = line
    st = straightener.Straightener()
    ip2 = st.straighten_line(imp, 5)
    assert ip2.image_type == image_plus.GRAY32
    assert ip2.height == 5
    assert ip2.width == 31
    # Row 2 (center of band) should be at y=20: 2*x + 60
    np.testing.assert_allclose(ip2.pixels[2, :], 2.0 * np.arange(10, 41) + 60.0, atol=1e-4)
    # Column average equals row 2 because y-gradient is linear and symmetric around y=20
    wide_px = line.get_pixels(imp.processor())
    assert wide_px.shape == (31,)
    np.testing.assert_allclose(wide_px, 2.0 * np.arange(10, 41) + 60.0, atol=1e-4)

    # Zero-length wide line returns empty float64 array
    zero_line = roi_module.Roi(
        5, 5, 1, 1, type=roi_module.LINE, stroke_width=3.0, bounds=(5.0, 5.0, 5.0, 5.0)
    )
    assert len(zero_line.get_pixels(imp.processor())) == 0

    # 1px POLYLINE retains spline fit after straighten_line; FREELINE removes it
    poly = roi_module.polygon_roi_from_points([10, 25, 40], [20, 20, 20], roi_module.POLYLINE)
    poly.set_stroke_width(3.0)
    imp.roi = poly
    ip_poly = st.straighten_line(imp, 3)
    assert ip_poly is not None
    assert ip_poly.height == 3
    assert poly.is_spline_fit()

    fl = roi_module.polygon_roi_from_points([10, 25, 40], [20, 20, 20], roi_module.FREELINE)
    fl.set_stroke_width(3.0)
    imp.roi = fl
    ip_fl = st.straighten_line(imp, 3)
    assert ip_fl is not None
    assert not fl.is_spline_fit()

    # Diagonal line + curved polyline
    diag = roi_module.Roi(
        10, 10, 20, 20, type=roi_module.LINE, stroke_width=3.0,
        bounds=(10.0, 10.0, 30.0, 30.0),
    )
    imp.roi = diag
    ip_diag = st.straighten_line(imp, 3)
    assert ip_diag.height == 3
    assert ip_diag.width >= 28

    curved = roi_module.polygon_roi_from_points(
        [10, 25, 40], [25, 15, 25], roi_module.POLYLINE
    )
    curved.set_stroke_width(5.0)
    imp.roi = curved
    ip_curved = st.straighten_line(imp, 5)
    assert ip_curved.height == 5
    assert ip_curved.width >= 30


def test_straightener_rgb_composite_and_stack():
    from pyfiji.ij1 import composite_image, image_plus, roi as roi_module, straightener

    # 24-bit RGB straighten_rgb & rotate_line
    rgb = np.zeros((32, 48, 3), dtype=np.uint8)
    rgb[:, :, 0] = 200
    rgb[:, :, 1] = 100
    rgb[:, :, 2] = 50
    from pyfiji.ij1.color_processor import pack_rgb

    imp_rgb = image_plus.ImagePlus.from_array(
        "rgb", pack_rgb(rgb), image_type=image_plus.COLOR_RGB
    )
    line = roi_module.Roi(
        8, 16, 20, 0, type=roi_module.LINE, stroke_width=4.0,
        bounds=(8.0, 16.0, 28.0, 16.0),
    )
    imp_rgb.roi = line
    st = straightener.Straightener()
    out_rgb = st.straighten(imp_rgb, line, 4)
    assert out_rgb.image_type == image_plus.COLOR_RGB
    assert out_rgb.height == 4
    assert out_rgb.width == 21
    assert (out_rgb.pixels[2, 5] & 0xFFFFFF) == ((200 << 16) | (100 << 8) | 50)

    # Non-line ROI raises in rotate_line
    imp_rgb.roi = roi_module.Roi(2, 2, 10, 10, type=roi_module.RECTANGLE)
    with pytest.raises(ValueError, match="Straight line selection expected"):
        st.rotate_line(imp_rgb, 4)

    # CompositeImage straighten_composite & rotate_composite_line
    comp_vol = np.zeros((1, 1, 2, 32, 48), dtype=np.uint8)
    comp_vol[0, 0, 0] = 120
    comp_vol[0, 0, 1] = 80
    imp_comp = image_plus.ImagePlus("comp", comp_vol, image_type=image_plus.GRAY8)
    composite_image.wrap(imp_comp, mode=composite_image.COMPOSITE, channels=2)
    imp_comp.roi = line
    out_comp = st.straighten(imp_comp, line, 4)
    assert out_comp.image_type == image_plus.COLOR_RGB
    assert out_comp.height == 4
    assert out_comp.width == 21

    # Stack straightening preserves current slice
    vol = np.stack([np.full((32, 48), (z + 1) * 20, dtype=np.uint8) for z in range(3)])
    imp_stk = image_plus.ImagePlus.from_array("stk", vol, image_type=image_plus.GRAY8)
    imp_stk.set_slice(2)
    imp_stk.roi = line
    stk2 = st.straighten_stack(imp_stk, line, 5)
    assert stk2.size() == 3
    assert imp_stk.current_slice == 2
    assert float(stk2.get_pixels(1)[2, 10]) == pytest.approx(20.0)
    assert float(stk2.get_pixels(3)[2, 10]) == pytest.approx(60.0)


def test_straightener_run_guards_and_macro_execution():
    from pyfiji.ij1 import (
        calibration,
        executer,
        image_plus,
        roi as roi_module,
        shortfall,
        straightener,
        window_manager,
    )
    from pyfiji.ij1.ij import IJ

    arr = _horizontal_gradient(64, 40)
    imp = image_plus.ImagePlus.from_array("src.tif", arr, image_type=image_plus.GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.set_unit("um")
    imp.set_calibration(cal)

    # Non-line selection aborts via IJ.error
    imp.roi = roi_module.Roi(5, 5, 10, 10, type=roi_module.RECTANGLE)
    window_manager.WindowManager.set_temp_current_image(imp)
    straightener.Straightener().run("")
    assert "Line, or rotated rectangle, selection required" in IJ.logs[-1]

    # RotatedRectRoi straightens cleanly via Duplicator.straightenRotatedRect (B35-2)
    imp.roi = roi_module.make_rotated_rect_roi(10.0, 20.0, 40.0, 20.0, 6.0)
    shown_rr: list[object] = []
    image_plus.show_listener = lambda img: (shown_rr.append(img), object())[1]
    straightener.Straightener().run("")
    assert len(shown_rr) == 1
    assert shown_rr[0].height == 6

    # Macro run on FREELINE shows output image via show_listener and copies equal calibration
    shown: list[object] = []
    image_plus.show_listener = lambda img: (shown.append(img), object())[1]
    fl = roi_module.polygon_roi_from_points([10, 25, 40], [20, 22, 20], roi_module.FREELINE)
    imp.roi = fl
    executer.run_with_options("Straighten...", "title=straight_out line=5", imp)
    assert len(shown) == 1
    out = shown[0]
    assert out.title == "straight_out"
    assert out.height == 5
    assert out.bit_depth() == 32
    assert out.calibration.pixel_width == 0.5
    assert not imp.locked

    # Stack + 16-bit composite run
    from pyfiji.ij1 import composite_image

    comp16 = np.zeros((1, 1, 2, 32, 48), dtype=np.uint16)
    comp16[0, 0, 0] = 500
    comp16[0, 0, 1] = 1200
    imp16 = image_plus.ImagePlus("comp16.tif", comp16, image_type=image_plus.GRAY16)
    composite_image.wrap(imp16, mode=composite_image.COMPOSITE, channels=2)
    imp16.roi = roi_module.Roi(
        6, 16, 20, 0, type=roi_module.LINE, stroke_width=4.0,
        bounds=(6.0, 16.0, 26.0, 16.0),
    )
    shown.clear()
    executer.run_with_options("Straighten...", "title=comp16_out line=4 process", imp16)
    assert len(shown) == 1
    c_out = shown[0]
    assert c_out.composite
    assert c_out.bit_depth() == 16
    assert c_out.n_channels == 2
    assert c_out.height == 4
    assert int(c_out.plane(c=1)[2, 10]) == 500
    assert int(c_out.plane(c=2)[2, 10]) == 1200


def test_wide_line_profile_plot_and_macro_builtins():
    from pyfiji.ij1 import (
        calibration,
        image_plus,
        interpreter,
        profile_plot,
        roi as roi_module,
        window_manager,
    )

    assert "line" not in profile_plot.NOT_TRANSCRIBED

    arr = _horizontal_gradient(64, 40)
    imp = image_plus.ImagePlus.from_array("wide.tif", arr, image_type=image_plus.GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 2.0
    cal.pixel_height = 3.0
    cal.set_unit("um")
    imp.set_calibration(cal)

    # Wide LINE with anisotropic calibration
    line = roi_module.Roi(
        10, 20, 30, 0, type=roi_module.LINE, stroke_width=5.0,
        bounds=(10.0, 20.0, 40.0, 20.0),
    )
    imp.roi = line
    pp_line = profile_plot.ProfilePlot(imp)
    assert pp_line.profile is not None
    assert len(pp_line.profile) == 31
    assert pp_line.x_inc == pytest.approx(2.0)
    np.testing.assert_allclose(pp_line.profile, 2.0 * np.arange(10, 41) + 60.0, atol=1e-4)

    # Wide POLYLINE and FREELINE via ProfilePlot and module get_wide_line_profile
    poly = roi_module.polygon_roi_from_points([10, 25, 40], [20, 20, 20], roi_module.POLYLINE)
    poly.set_stroke_width(5.0)
    imp.roi = poly
    pp_poly = profile_plot.ProfilePlot(imp)
    assert pp_poly.profile is not None
    assert len(pp_poly.profile) == 31
    np.testing.assert_allclose(pp_poly.profile, 2.0 * np.arange(10, 41) + 60.0, atol=1e-4)

    fl = roi_module.polygon_roi_from_points([10, 25, 40], [20, 20, 20], roi_module.FREELINE)
    fl.set_stroke_width(5.0)
    imp.roi = fl
    pp_fl = profile_plot.ProfilePlot(imp)
    assert pp_fl.profile is not None
    assert len(pp_fl.profile) == 31
    assert not fl.is_spline_fit()
    np.testing.assert_allclose(pp_fl.profile, 2.0 * np.arange(10, 41) + 60.0, atol=1e-4)

    # Constructing POLYLINE returns None
    constructing = roi_module.Roi(
        10, 20, 30, 1, type=roi_module.POLYLINE, stroke_width=5.0,
        xs=(10, 25, 40), ys=(20, 20, 20), state=roi_module.CONSTRUCTING,
    )
    assert profile_plot.get_wide_line_profile(imp, constructing) is None

    # Macro getProfile() + getStatistics() on wide line & wide polyline
    window_manager.WindowManager.set_temp_current_image(imp)
    logs: list[str] = []
    from pyfiji.ij1.ij import IJ
    IJ.log = logs.append
    interpreter.Interpreter().run(
        'makeLine(10, 20, 40, 20, 5);'
        'p = getProfile();'
        'print(p.length + ":" + round(p[0]) + ":" + round(p[30]));'
    )
    imp.roi = poly
    window_manager.WindowManager.set_temp_current_image(imp)
    interpreter.Interpreter().run(
        'p2 = getProfile();'
        'getStatistics(area, mean);'
        'print(p2.length + ":" + round(mean));'
    )
    assert logs == ["31:80:140", "31:110"]


def test_b27_4_runs_display_free_without_pyside6():
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "src")
    code = (
        "import sys, numpy as np; "
        "sys.modules['PySide6'] = None; "
        "from pyfiji.ij1 import image_plus, profile_plot, roi as roi_module, straightener; "
        "arr = np.arange(32 * 32, dtype=np.uint8).reshape(32, 32); "
        "imp = image_plus.ImagePlus.from_array('t', arr, image_type=image_plus.GRAY8); "
        "r = roi_module.polygon_roi_from_points([4, 15, 26], [16, 16, 16], roi_module.POLYLINE); "
        "r.set_stroke_width(3.0); imp.roi = r; "
        "pp = profile_plot.ProfilePlot(imp); "
        "assert len(pp.get_profile()) > 10; "
        "assert 'PySide6' not in sys.modules or sys.modules['PySide6'] is None; "
        "print('ok')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert proc.stdout.strip() == "ok"
