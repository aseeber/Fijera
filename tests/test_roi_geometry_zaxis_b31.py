"""Batch 31 (`B31-4`) acceptance tests against ImageJ 1.54p oracle values:

- `RoiEnlarger.enlarge` / `enlarge255` (+3, -2) on polygon and composite ROIs + `black_background` restore
- `Roi.xor` and `Overlay.xor`
- `EllipseFitter.make_roi` recorded coordinates
- `Selection.interpolate` on a multi-subpath ring `ShapeRoi`
- `ZAxisProfiler` line, wide-line, and polyline stack profiling
- Zero `NotTranscribed` raises in `overlay.py`, `ellipse_fitter.py`, `z_axis_profiler.py`, and zero `PySide6` import
"""
from __future__ import annotations

import ast
import hashlib
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    ellipse_fitter,
    image_plus,
    macro,
    overlay as overlay_module,
    plot_window,
    prefs,
    roi as roi_module,
    roi_enlarger,
    selection,
    shape_roi,
    threshold_to_selection,
    z_axis_profiler,
)
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1_PKG = REPO_ROOT / "src" / "pyfiji" / "ij1"


def _mask_sig(roi) -> tuple[int, tuple[int, int, int, int], str]:
    mask = roi_module.get_mask(roi)
    if mask is None:
        return roi.type, roi.bounds_rect(), f"nomask({roi.width}x{roi.height})"
    cnt = int(np.count_nonzero(mask))
    digest = hashlib.sha256(mask.tobytes()).hexdigest()[:16]
    return roi.type, roi.bounds_rect(), f"cnt={cnt}:{digest}"


@pytest.fixture(autouse=True)
def _clean_env():
    saved_interp = plot_window.interpolate
    saved_bb = prefs.black_background()
    prefs.reset()
    macro.set_options(None)
    macro.reset_abort()
    WindowManager.reset()
    yield
    plot_window.interpolate = saved_interp
    prefs.set_black_background(saved_bb)
    prefs.reset()
    macro.set_options(None)
    macro.reset_abort()
    WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. RoiEnlarger distance-map enlarge & shrink
# ---------------------------------------------------------------------------

def test_roi_enlarger_polygon_and_composite_match_ij1_and_restore_black_background():
    assert not hasattr(roi_enlarger, "DISTANCE_MAP_ABSENT")

    poly = roi_module.polygon_roi_from_points(
        [10, 20, 20, 15, 10], [10, 10, 20, 15, 20], roi_module.POLYGON, sub_pixel=False
    )
    poly.name = "chevron"
    poly.stroke_color = (255, 0, 0)
    poly.set_stroke_width(2.0)

    assert _mask_sig(roi_enlarger.enlarge(poly, 3)) == (
        roi_module.TRACED_ROI, (7, 7, 16, 16), "cnt=214:a7759c14cac462c1"
    )
    assert _mask_sig(roi_enlarger.enlarge(poly, -2)) == (
        roi_module.TRACED_ROI, (12, 12, 6, 2), "cnt=7:1358acca3263da97"
    )

    prefs.set_black_background(False)
    e255 = roi_enlarger.enlarge255(poly, 3)
    assert prefs.black_background() is False
    assert _mask_sig(e255) == (
        roi_module.TRACED_ROI, (7, 7, 16, 16), "cnt=224:d146356d0222b84b"
    )
    assert e255.name == "chevron"
    assert e255.stroke_color == (255, 0, 0)
    assert e255.stroke_width == 2.0

    s255 = roi_enlarger.enlarge255(poly, -2)
    assert prefs.black_background() is False
    assert _mask_sig(s255) == (
        roi_module.TRACED_ROI, (12, 12, 6, 3), "cnt=10:c8abd76131601bc2"
    )
    assert poly.bounds_rect() == (10, 10, 10, 10)

    prefs.set_black_background(True)
    ring = shape_roi.not_(roi_module.Roi(10, 10, 20, 20), roi_module.Roi(16, 16, 8, 8))
    assert _mask_sig(roi_enlarger.enlarge(ring, 3)) == (
        roi_module.COMPOSITE, (7, 7, 26, 26), "cnt=652:56b8d783f722c3c5"
    )
    assert _mask_sig(roi_enlarger.enlarge(ring, -2)) == (
        roi_module.COMPOSITE, (12, 12, 16, 16), "cnt=112:ff5c5022e588971b"
    )
    assert _mask_sig(roi_enlarger.enlarge255(ring, 3)) == (
        roi_module.COMPOSITE, (7, 7, 26, 26), "cnt=660:5d84302f032ee822"
    )
    assert _mask_sig(roi_enlarger.enlarge255(ring, -2)) == (
        roi_module.COMPOSITE, (12, 12, 16, 16), "cnt=116:8d6cffa2b74bb7ef"
    )
    assert prefs.black_background() is True


# ---------------------------------------------------------------------------
# 2. Roi.xor and Overlay.xor
# ---------------------------------------------------------------------------

def test_roi_xor_and_overlay_xor_match_ij1():
    r1 = roi_module.Roi(10, 10, 20, 20)
    r2 = roi_module.Roi(20, 15, 20, 20)
    ov = overlay_module.Overlay([r1, r2])

    x_ov = ov.xor([0, 1])
    assert _mask_sig(x_ov) == (
        roi_module.COMPOSITE, (10, 10, 30, 25), "cnt=500:d04e2465d4bdaac2"
    )
    x_roi = roi_module.Roi.xor([r1, r2])
    assert x_roi.equals(x_ov)
    assert x_roi.shape.segments == x_ov.shape.segments
    assert _mask_sig(x_roi) == _mask_sig(x_ov)
    assert roi_module.Roi.xor([]) is None
    assert roi_module.Roi.xor([None, None]) is None
    assert roi_module.Roi.xor([r1, r1.clone()]) is None

    surv = roi_module.Roi.xor([r1, r1.clone(), r2])
    assert _mask_sig(surv) == (
        roi_module.RECTANGLE, (20, 15, 20, 20), "nomask(20x20)"
    )


# ---------------------------------------------------------------------------
# 3. EllipseFitter.make_roi
# ---------------------------------------------------------------------------

def test_ellipse_fitter_make_roi_matches_ij1_coordinates():
    blank = Plane(np.full((20, 20), 255, dtype=np.uint8), GRAY8)

    ef_zero = ellipse_fitter.EllipseFitter()
    ef_zero.make_roi(blank)
    assert ef_zero.n_coordinates == 0
    assert len(ef_zero.x_coordinates) == 60
    assert ef_zero.record is False

    ef1 = ellipse_fitter.EllipseFitter()
    ef1.fit(blank, rect=(4, 5, 7, 5), mask=None)
    ef1.make_roi(blank)
    assert ef1.record is False
    assert ef1.n_coordinates == 9
    assert len(ef1.x_coordinates) == 60
    assert ef1.x_coordinates[:ef1.n_coordinates] == [4, 11, 12, 12, 12, 5, 4, 4, 4]
    assert ef1.y_coordinates[:ef1.n_coordinates] == [6, 6, 7, 8, 9, 10, 9, 8, 7]

    mask3 = np.full((3, 3), 255, dtype=np.uint8)
    ef2 = ellipse_fitter.EllipseFitter()
    ef2.fit(blank, rect=(4, 4, 3, 3), mask=mask3)
    ef2.make_roi(blank)
    assert ef2.n_coordinates == 5
    assert ef2.x_coordinates[:ef2.n_coordinates] == [4, 7, 8, 5, 4]
    assert ef2.y_coordinates[:ef2.n_coordinates] == [5, 5, 6, 7, 6]

    bp3 = Plane(np.zeros((30, 30), dtype=np.uint8), GRAY8)
    mask_l = np.zeros((6, 6), dtype=np.uint8)
    mask_l[:, :2] = 255
    mask_l[4:, :] = 255
    ef3 = ellipse_fitter.EllipseFitter()
    ef3.fit(bp3, rect=(5, 7, 6, 6), mask=mask_l)
    ef3.make_roi(bp3)
    assert ef3.n_coordinates == 9
    assert len(ef3.x_coordinates) == 90
    assert ef3.x_coordinates[:ef3.n_coordinates] == [4, 8, 9, 9, 10, 6, 5, 5, 4]
    assert ef3.y_coordinates[:ef3.n_coordinates] == [9, 9, 10, 11, 12, 13, 12, 11, 10]


# ---------------------------------------------------------------------------
# 4. Selection.interpolate multi-subpath ShapeRoi
# ---------------------------------------------------------------------------

def test_selection_interpolate_multi_subpath_ring_matches_ij1():
    ring = shape_roi.not_(roi_module.Roi(10, 10, 30, 30), roi_module.Roi(18, 18, 14, 14))
    ring.name = "annulus"
    ring.stroke_color = (0, 255, 0)
    ring.set_stroke_width(2.0)

    imp = ImagePlus.from_array("ring.tif", np.zeros((50, 50), dtype=np.uint8))
    imp.set_roi(ring)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    macro.set_options("interval=2.0")
    selection.Selection().run("interpolate")
    macro.set_options(None)

    out = imp.roi
    assert out is not None
    assert _mask_sig(out) == (
        roi_module.COMPOSITE, (10, 10, 30, 30), "cnt=704:9a4de40eccd0ebd0"
    )
    assert len(shape_roi.get_rois(out)) == 2
    assert out.name == "annulus"
    assert out.stroke_color == (0, 255, 0)
    assert out.stroke_width == 2.0

    # Also verify a ThresholdToSelection-produced ring
    ring_arr = np.zeros((50, 50), dtype=np.uint8)
    ring_arr[10:40, 10:40] = 255
    ring_arr[18:32, 18:32] = 0
    tts_ring = threshold_to_selection.convert(Plane(ring_arr, GRAY8), 255.0, 255.0)
    imp.set_roi(tts_ring)
    macro.set_options("interval=2.0")
    selection.Selection().run("interpolate")
    macro.set_options(None)
    assert _mask_sig(imp.roi) == (
        roi_module.COMPOSITE, (10, 10, 30, 30), "cnt=704:9a4de40eccd0ebd0"
    )


# ---------------------------------------------------------------------------
# 5. ZAxisProfiler line, wide-line, and polyline arms
# ---------------------------------------------------------------------------

def _make_line_stack():
    stk = np.zeros((1, 3, 1, 20, 20), dtype=np.uint8)
    for s in range(1, 4):
        for y in range(20):
            for x in range(20):
                stk[0, s - 1, 0, y, x] = (s * 20 + x + y * 2) & 0xFF
    return ImagePlus.from_array("stk.tif", stk)


def test_z_axis_profiler_line_wide_line_and_polyline_match_ij1():
    imp = _make_line_stack()
    zap = z_axis_profiler.ZAxisProfiler()
    zap.imp = imp
    zap.is_plot_maker = True

    # Straight line (interpolate=False and True)
    line = roi_module.Roi(2, 3, 10, 5, type=roi_module.LINE, bounds=(2.0, 3.0, 12.0, 8.0))
    plot_window.interpolate = False
    st_no = zap.get_line_statistics(line, imp.processor(), 19, imp.calibration)
    assert (st_no.mean, st_no.min, st_no.max, st_no.pixel_count) == (38.0, 28.0, 48.0, 12)

    imp.set_roi(line)
    prof_no = zap.get_z_axis_profile(imp, -1.0, -1.0)
    assert prof_no == [38.0, 58.0, 78.0]

    plot_window.interpolate = True
    st_yes = zap.get_line_statistics(line, imp.processor(), 19, imp.calibration)
    assert st_yes.mean == pytest.approx(38.00000015894572, rel=0.0, abs=1e-12)
    assert (st_yes.min, st_yes.max, st_yes.pixel_count) == (28.0, 48.0, 12)

    # Wide straight line (stroke_width=3)
    wide = roi_module.Roi(2, 3, 10, 5, type=roi_module.LINE, bounds=(2.0, 3.0, 12.0, 8.0))
    wide.set_stroke_width(3.0)
    imp.set_roi(wide)
    st_wide = zap.get_line_statistics(wide, imp.processor(), 19, imp.calibration)
    assert st_wide.mean == pytest.approx(37.99999984105428, rel=0.0, abs=1e-12)
    assert (st_wide.min, st_wide.max, st_wide.pixel_count) == (28.0, 48.0, 12)
    prof_wide = zap.get_z_axis_profile(imp, -1.0, -1.0)
    assert prof_wide[0] == pytest.approx(np.float32(37.99999984105428))

    # Polyline (width=1 and width=3)
    pl1 = roi_module.polygon_roi_from_points([2, 8, 8], [3, 3, 12], roi_module.POLYLINE, sub_pixel=False)
    imp.set_roi(pl1)
    st_pl1 = zap.get_line_statistics(pl1, imp.processor(), 19, imp.calibration)
    assert (st_pl1.mean, st_pl1.min, st_pl1.max, st_pl1.pixel_count) == (37.4, 28.0, 50.0, 15)
    assert zap.get_z_axis_profile(imp, -1.0, -1.0) == [float(np.float32(37.4)), float(np.float32(57.4)), float(np.float32(77.4))]

    pl3 = roi_module.polygon_roi_from_points([2, 8, 8], [3, 3, 12], roi_module.POLYLINE, sub_pixel=False)
    pl3.set_stroke_width(3.0)
    imp.set_roi(pl3)
    st_pl3 = zap.get_line_statistics(pl3, imp.processor(), 19, imp.calibration)
    assert st_pl3.mean == pytest.approx(38.21795094013214, rel=0.0, abs=1e-12)
    assert (st_pl3.min, st_pl3.max, st_pl3.pixel_count) == (28.0, 52.0, 16)
    plot = zap.get_plot()
    assert plot is not None


# ---------------------------------------------------------------------------
# 6. AST zero-refusal checks and headless PySide6-free import check
# ---------------------------------------------------------------------------

def test_zero_not_transcribed_raises_in_completed_modules():
    assert z_axis_profiler.NOT_TRANSCRIBED == {}
    for mod_name in ("overlay.py", "ellipse_fitter.py", "z_axis_profiler.py"):
        tree = ast.parse((IJ1_PKG / mod_name).read_text(encoding="utf-8"))
        raises = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Raise)
            and isinstance(node.exc, ast.Call)
            and getattr(node.exc.func, "id", None) == "NotTranscribed"
        ]
        assert raises == [], f"{mod_name} still raises NotTranscribed: {raises}"


def test_no_pyside6_imported():
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import (\n"
        "    ellipse_fitter, image_plus, macro, overlay, roi, roi_enlarger,\n"
        "    selection, shape_roi, z_axis_profiler,\n"
        ")\n"
        "from pyfiji.ij1.image_processor import Plane\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "poly = roi.polygon_roi_from_points([10,20,20,10], [10,10,20,20], roi.POLYGON, sub_pixel=False)\n"
        "roi_enlarger.enlarge(poly, 2)\n"
        "roi_enlarger.enlarge255(poly, -1)\n"
        "ov = overlay.Overlay([roi.Roi(0,0,10,10), roi.Roi(5,5,10,10)])\n"
        "ov.xor([0, 1])\n"
        "bp = Plane(np.zeros((20, 20), np.uint8), image_plus.GRAY8)\n"
        "ef = ellipse_fitter.EllipseFitter()\n"
        "ef.fit(bp, rect=(4, 5, 7, 5))\n"
        "ef.make_roi(bp)\n"
        "ring = shape_roi.not_(roi.Roi(10,10,30,30), roi.Roi(18,18,14,14))\n"
        "imp = image_plus.ImagePlus.from_array('r', np.zeros((1, 2, 1, 50, 50), np.uint8))\n"
        "imp.set_roi(ring)\n"
        "WindowManager.add_image(imp); WindowManager.set_current_image(imp)\n"
        "macro.set_options('interval=2.0')\n"
        "selection.Selection().run('interpolate')\n"
        "macro.set_options(None)\n"
        "imp.set_roi(roi.Roi(2, 3, 10, 5, type=roi.LINE, bounds=(2.0, 3.0, 12.0, 8.0)))\n"
        "zap = z_axis_profiler.ZAxisProfiler()\n"
        "zap.imp = imp; zap.is_plot_maker = True\n"
        "zap.get_plot()\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 must not be imported'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
