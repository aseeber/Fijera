"""Tests for the remaining 13 `ij.plugin.Selection` arguments (`21/21`) and `RoiRotator`."""
from __future__ import annotations

import hashlib
import math
import re
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (
    edm,
    executer,
    image_plus,
    image_processor,
    image_roi,
    macro,
    prefs,
    roi as roi_module,
    roi_decoder,
    roi_enlarger,
    roi_rotator,
    selection,
    shape_roi,
    undo,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from tools import command_survey as cs

NEW_MENU_LABELS = {
    "Restore Selection": "restore",
    "Fit Spline": "spline",
    "Fit Circle": "circle",
    "Fit Rectangle": "rect",
    "Interpolate": "interpolate",
    "Properties... ": "properties",
    "Rotate...": "rotate",
    "Translate... ": "translate",
    "Make Band...": "band",
    "To Bounding Box": "tobox",
    "Line to Area": "toarea",
    "Area to Line": "toline",
}


def _drive(label: str, options: str = "pyfiji-suppresses-the-dialog") -> None:
    threading.current_thread().name = "Run$_test_selection_remaining"
    macro.set_options(options)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def _cell_kv(cell: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in cell.split("; "):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def _roi_str(roi) -> str:
    if roi is None:
        return "none"
    box = f"{roi.type}:{roi.x},{roi.y},{roi.width},{roi.height}"
    if roi.type == roi_module.RECTANGLE:
        return box
    mask = roi_module.get_mask(roi)
    digest = hashlib.sha256(mask.tobytes()).hexdigest()[:8]
    return f"{box}:{digest}"


def _make_8bit(w: int = 64, h: int = 64, title: str = "img.tif", arr=None):
    if arr is None:
        arr = np.zeros((h, w), dtype=np.uint8)
    imp = image_plus.ImagePlus.from_array(title, arr)
    WindowManager.set_current_image(imp)
    return imp


@pytest.fixture
def clean_env(app):
    from pyfiji.ij1 import translator
    saved_tx_off = translator.X_OFFSET
    saved_ty_off = translator.Y_OFFSET
    saved_show = image_plus.show_listener
    saved_band = selection.band_size
    saved_smooth = selection.smooth
    saved_adjust = selection.adjust
    saved_tx = selection.translate_x
    saved_ty = selection.translate_y
    saved_angle = roi_rotator.default_angle
    saved_center = roi_rotator.rotate_around_image_center
    saved_prev = roi_module.previous_roi
    saved_listeners = list(roi_module._listeners)
    WindowManager.reset()
    prefs.reset()
    undo.Undo.reset()
    roi_module.previous_roi = None
    roi_module._listeners.clear()
    selection.band_size = 15
    selection.smooth = False
    selection.adjust = False
    selection.translate_x = 0.0
    selection.translate_y = 0.0
    roi_rotator.default_angle = 15.0
    roi_rotator.rotate_around_image_center = False
    image_plus.show_listener = lambda imp: (WindowManager.set_current_image(imp), "win")[1]
    executer.register_menu_rows()
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    yield
    macro.reset_abort()
    IJ.logs.clear()
    IJ.get_error_message()
    undo.Undo.reset()
    prefs.reset()
    roi_module._listeners[:] = saved_listeners
    roi_module.previous_roi = saved_prev
    selection.band_size = saved_band
    selection.smooth = saved_smooth
    selection.adjust = saved_adjust
    selection.translate_x = saved_tx
    selection.translate_y = saved_ty
    roi_rotator.default_angle = saved_angle
    roi_rotator.rotate_around_image_center = saved_center
    translator.X_OFFSET = saved_tx_off
    translator.Y_OFFSET = saved_ty_off
    image_plus.show_listener = saved_show
    WindowManager.reset()


@pytest.fixture
def staged(request, clean_env, tmp_path):
    which = request.param
    cs.precondition(which, tmp_path / which)
    executer.register_menu_rows()
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    return WindowManager.current_image


# ===========================================================================
# 1. Registration & complete 21/21 coverage
# ===========================================================================

def test_all_twenty_one_selection_arguments_are_built_and_unbuilt_is_empty(clean_env):
    assert selection.UNBUILT_ARGUMENTS == ()
    assert len(selection.MENU_ROWS) == 20
    assert set(selection.BUILT_LABELS) == set(selection.MENU_ROWS)
    for label, arg in NEW_MENU_LABELS.items():
        factory, reg_arg = executer.COMMANDS[label]
        assert factory is selection.Selection
        assert reg_arg == arg
        assert executer.is_built(factory, label) is True

    # Unknown argument still refuses cleanly
    imp = _make_8bit(32, 32)
    imp.roi = roi_module.Roi(4, 4, 8, 8)
    with pytest.raises(NotTranscribed, match="none of them"):
        selection.Selection().run("nosuchthing")

    # All 21 Selection.java:29-84 arguments are registered or handled
    src = cs.ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "Selection.java"
    if src.exists():
        body = "\n".join(src.read_text(encoding="utf-8", errors="replace").splitlines()[28:84])
        args = set(re.findall(r'arg\.equals\("(\w+)"\)', body))
        assert len(args) == 21
        assert set(selection.MENU_ROWS.values()) | {"enlarge"} == args


# ===========================================================================
# 2. Committed command-effects.tsv parity (specimens a and b)
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
@pytest.mark.parametrize("label", [
    "Fit Circle",
    "Fit Rectangle",
    "Interpolate",
    "Rotate...",
    "Make Band...",
    "Area to Line",
])
def test_roi_producing_rows_match_committed_effects(staged, request, label):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == label)
    expected = _cell_kv(row[f"after_{which}"])

    _drive(label)

    assert staged.roi is not None
    assert _roi_str(staged.roi) == expected["img.roi"]
    assert undo.Undo.what == int(expected["undo"]) == undo.ROI
    assert IJ.get_error_message() is None
    assert IJ.logs == []
    assert not macro.aborted()


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_to_bounding_box_matches_committed_effects(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "To Bounding Box")
    expected = _cell_kv(row[f"after_{which}"])

    _drive("To Bounding Box")

    assert _roi_str(staged.roi) == "0:32,32,16,16"
    assert undo.Undo.what == int(expected["undo"]) == undo.ROI
    assert not macro.aborted()


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
@pytest.mark.parametrize("label", ["Restore Selection", "Properties... ", "Translate... "])
def test_silent_rows_match_committed_effects(staged, request, label):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == label)
    assert row[f"after_{which}"] == "-"

    _drive(label)

    assert _roi_str(staged.roi) == "0:32,32,16,16"
    assert undo.Undo.what == undo.FILTER
    assert not macro.aborted()


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
@pytest.mark.parametrize("label,msg_prefix", [
    ("Fit Spline", "Spline Fit: Polygon or polyline selection required"),
    ("Line to Area", "Line to Area: Line selection required"),
])
def test_threw_rows_match_committed_effects(staged, request, label, msg_prefix):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == label)
    assert row[f"outcome_{which}"] == "THREW"
    assert msg_prefix in row[f"after_{which}"]

    _drive(label)

    assert macro.aborted()
    assert msg_prefix in IJ.logs[-1]


# ===========================================================================
# 3. Restore Selection ("restore")
# ===========================================================================

def test_restore_selection_restores_centers_and_checks_fit(clean_env):
    imp = _make_8bit(64, 64)
    imp.roi = roi_module.Roi(10, 12, 20, 14)
    events = []

    class Listener:
        def roi_modified(self, image, event_id):
            events.append((image, event_id))

    roi_module.add_roi_listener(Listener())
    _drive("Select All")
    assert imp.roi.bounds_rect() == (0, 0, 64, 64)

    _drive("Restore Selection")
    assert imp.roi.bounds_rect() == (10, 12, 20, 14)
    assert any(ev[1] == roi_module.MODIFIED for ev in events)

    # Off-screen previous ROI is centered onto target image
    roi_module.set_previous_roi(roi_module.Roi(100, 100, 20, 10))
    _drive("Restore Selection")
    assert imp.roi.bounds_rect() == (22, 27, 20, 10)

    # Exact image-sized previous ROI moves to (0, 0)
    roi_module.set_previous_roi(roi_module.Roi(5, 5, 64, 64))
    _drive("Restore Selection")
    assert imp.roi.bounds_rect() == (0, 0, 64, 64)

    # Too-large rectangle that starts outside and has no mask does not overwrite current ROI
    imp.roi = roi_module.Roi(1, 1, 5, 5)
    roi_module.set_previous_roi(roi_module.Roi(80, 80, 100, 100))
    _drive("Restore Selection")
    assert imp.roi.bounds_rect() == (1, 1, 5, 5)


# ===========================================================================
# 4. Fit Spline ("spline")
# ===========================================================================

def test_fit_spline_polygon_polyline_trim_remove_and_straighten(clean_env):
    imp = _make_8bit(128, 128)
    poly = roi_module.polygon_roi_from_points([20, 60, 60, 20], [20, 20, 60, 60], roi_module.POLYGON)
    imp.roi = poly

    _drive("Fit Spline", "")
    assert imp.roi.is_spline_fit()
    assert len(imp.roi.x_spline) == 100
    assert imp.roi.size() == 100
    assert undo.Undo.what == undo.ROI
    mask = roi_module.get_mask(imp.roi)
    assert mask is not None and np.count_nonzero(mask) > 0

    # Remove spline fit
    _drive("Fit Spline", "remove")
    assert not imp.roi.is_spline_fit()
    assert imp.roi.size() == 4

    # Straightening spline on a polyline produces equidistant ~1px samples
    line_poly = roi_module.polygon_roi_from_points([10, 40, 80], [20, 50, 20], roi_module.POLYLINE)
    imp.roi = line_poly
    _drive("Fit Spline", "straighten")
    assert imp.roi.is_spline_fit()
    xs_f, ys_f = imp.roi.float_polygon()
    assert len(xs_f) > 50
    seg0 = math.hypot(xs_f[1] - xs_f[0], ys_f[1] - ys_f[0])
    assert math.isclose(seg0, 1.0, abs_tol=0.05)

    # FREEROI with > 3 points triggers trimPolygon and fits a spline
    free_xs = [20, 25, 30, 35, 40, 45, 50, 50, 45, 40, 35, 30, 25, 20, 20, 20]
    free_ys = [20, 20, 20, 20, 20, 20, 20, 30, 40, 40, 40, 40, 40, 40, 30, 25]
    imp.roi = roi_module.polygon_roi_from_points(free_xs, free_ys, roi_module.FREEROI, sub_pixel=False)
    _drive("Fit Spline", "")
    assert imp.roi.is_spline_fit()
    assert imp.roi.type == roi_module.POLYGON

    # Float FREELINE triggers trimFloatPolygon
    fl_xs = [float(x) + 0.25 for x in range(10, 60, 3)]
    fl_ys = [20.0 + 4.0 * math.sin(i * 0.4) for i in range(len(fl_xs))]
    imp.roi = roi_module.polygon_roi_from_points(fl_xs, fl_ys, roi_module.FREELINE, sub_pixel=True)
    _drive("Fit Spline", "")
    assert imp.roi.is_spline_fit()
    assert imp.roi.type == roi_module.POLYLINE

    # EllipseRoi returns early without error
    imp.roi = roi_module.Roi(20, 20, 20, 20, type=roi_module.FREEROI,
                             xs=(40.0, 30.0, 20.0, 30.0), ys=(30.0, 40.0, 30.0, 20.0),
                             subtype=roi_decoder.SUBTYPE_ELLIPSE)
    _drive("Fit Spline", "")
    assert not imp.roi.is_spline_fit()


# ===========================================================================
# 5. Interpolate ("interpolate")
# ===========================================================================

def test_interpolate_modes_and_edge_cases(clean_env):
    imp = _make_8bit(80, 80)
    imp.roi = roi_module.Roi(10, 10, 20, 20, type=roi_module.RECTANGLE, name="box")
    imp.roi.stroke_color = (1, 2, 3)
    imp.roi.set_stroke_width(2.0)

    # Default interval=1 -> FREEROI, preserves name and stroke
    _drive("Interpolate", "interval=1")
    assert imp.roi.type == roi_module.FREEROI
    assert imp.roi.name == "box"
    assert imp.roi.stroke_color == (1, 2, 3)
    assert imp.roi.stroke_width == 2.0
    assert len(imp.roi.xs) >= 75

    # Interval >= 8.0 turns rectangle into POLYGON
    imp.roi = roi_module.Roi(10, 10, 20, 20, type=roi_module.RECTANGLE)
    _drive("Interpolate", "interval=10 adjust")
    assert imp.roi.type == roi_module.POLYGON
    assert len(imp.roi.xs) == 9

    # Line interpolation uses endpoints and >= 8.0 produces POLYLINE
    imp.roi = roi_module.Roi(10, 10, 30, 0, type=roi_module.LINE, bounds=(10.0, 10.0, 40.0, 10.0))
    _drive("Interpolate", "interval=10")
    assert imp.roi.type == roi_module.POLYLINE
    assert len(imp.roi.xs) == 4

    # Smooth on FREEROI works without error
    imp.roi = roi_module.polygon_roi_from_points([10, 30, 30, 10], [10, 10, 30, 30], roi_module.FREEROI)
    _drive("Interpolate", "interval=2 smooth")
    assert imp.roi.type == roi_module.FREEROI

    # POINT ROI is a no-op
    pt = roi_module.Roi(5, 5, 1, 1, type=roi_module.POINT, xs=(5,), ys=(5,))
    imp.roi = pt
    _drive("Interpolate", "interval=2")
    assert imp.roi is pt

    # Multi-subpath ShapeRoi refuses cleanly
    path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    path.append_polygon([0, 40, 40, 0], [0, 0, 40, 40], 4)
    path.append_polygon([10, 20, 20, 10], [10, 10, 20, 20], 4)
    imp.roi = shape_roi.new(path)
    with pytest.raises(NotTranscribed, match="ShapeRoi.getRois"):
        threading.current_thread().name = "Run$_test_interp"
        macro.set_options("interval=2")
        try:
            selection.Selection().run("interpolate")
        finally:
            macro.set_options(None)


# ===========================================================================
# 6. Fit Circle ("circle") & Fit Rectangle ("rect")
# ===========================================================================

def test_fit_circle_pratt_line_and_errors(clean_env):
    imp = _make_8bit(120, 120)
    # Points on circle centered at (60, 60) radius 25
    angles = [0.0, 1.0, 2.2, 3.7, 5.1]
    xs = [int(round(60 + 25 * math.cos(a))) for a in angles]
    ys = [int(round(60 + 25 * math.sin(a))) for a in angles]
    imp.roi = roi_module.polygon_roi_from_points(xs, ys, roi_module.POLYLINE, sub_pixel=False)

    _drive("Fit Circle")
    assert imp.roi.type == roi_module.OVAL
    bx, by, bw, bh = imp.roi.bounds_rect()
    assert 34 <= bx <= 36 and 34 <= by <= 36
    assert 49 <= bw <= 51 and bw == bh

    # Fewer than 3 points rejected
    imp.roi = roi_module.Roi(10, 10, 20, 0, type=roi_module.LINE, bounds=(10.0, 10.0, 30.0, 10.0))
    _drive("Fit Circle")
    assert IJ.get_error_message() == "At least 3 points are required to fit a circle."

    # Collinear 3 points rejected
    IJ.get_error_message()
    imp.roi = roi_module.polygon_roi_from_points([10, 20, 30], [10, 20, 30], roi_module.POLYLINE, sub_pixel=False)
    _drive("Fit Circle")
    assert IJ.get_error_message() == "Points are collinear."


def test_fit_rectangle_rotated_polygon_and_guards(clean_env):
    imp = _make_8bit(120, 120)
    # 30x10 rectangle rotated by 30 deg around (60, 60)
    ang = math.radians(30.0)
    ca, sa = math.cos(ang), math.sin(ang)
    corners = [(-15, -5), (15, -5), (15, 5), (-15, 5)]
    xs = [60.0 + x * ca - y * sa for x, y in corners]
    ys = [60.0 + x * sa + y * ca for x, y in corners]
    imp.roi = roi_module.polygon_roi_from_points(xs, ys, roi_module.POLYGON, sub_pixel=True)

    _drive("Fit Rectangle")
    assert imp.roi.type == roi_module.POLYGON
    assert imp.roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT
    assert imp.roi.type_as_string() == "Rotated Rectangle"
    _, _, _, _, width = roi_module.get_rotated_rect_params(imp.roi)
    assert math.isclose(width, 10.0, abs_tol=1e-4)

    # Straight Line rejected
    imp.roi = roi_module.Roi(10, 10, 20, 10, type=roi_module.LINE, bounds=(10.0, 10.0, 30.0, 20.0))
    _drive("Fit Rectangle")
    assert IJ.get_error_message() == "Area selection, point selection, or segmented or free line required"

    # Collinear points rejected (Selection.java:983 checks (x[i]-x[0])*(y[i]-y[0]) - (x[i]-x[1])*(y[i]-y[1]) == 0)
    IJ.get_error_message()
    imp.roi = roi_module.polygon_roi_from_points([10, 20, 30], [10, 10, 10], roi_module.POLYLINE, sub_pixel=False)
    _drive("Fit Rectangle")
    assert IJ.get_error_message() == "Points are colinear"


# ===========================================================================
# 7. Line to Area ("toarea") & Area to Line ("toline")
# ===========================================================================

def test_line_to_area_straight_and_polyline(clean_env):
    imp = _make_8bit(80, 80)
    line_roi = roi_module.Roi(10, 20, 30, 0, type=roi_module.LINE, bounds=(10.0, 20.0, 40.0, 20.0))
    line_roi.stroke_color = (255, 0, 0)
    line_roi.set_stroke_width(6.0)
    imp.roi = line_roi

    _drive("Line to Area")
    assert imp.roi.type == roi_module.POLYGON
    assert imp.roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT
    assert imp.roi.stroke_color == (255, 0, 0)
    assert imp.roi.stroke_width == 0.0
    assert roi_module.get_previous_roi() is not None
    assert undo.Undo.what == undo.ROI
    _, _, _, _, rw = roi_module.get_rotated_rect_params(imp.roi)
    assert math.isclose(rw, 6.0, abs_tol=1e-6)

    # Stepped polyline with stroke width 2 -> TRACED_ROI area via PolygonFiller + ThresholdToSelection
    poly_line = roi_module.polygon_roi_from_points(
        [10, 14, 18, 22, 26], [10, 12, 10, 12, 10], roi_module.POLYLINE, sub_pixel=False
    )
    poly_line.set_stroke_width(2.0)
    imp.roi = poly_line
    _drive("Line to Area")
    assert imp.roi is not None and imp.roi.is_area()
    assert imp.roi.type == roi_module.TRACED_ROI
    assert imp.roi.bounds_rect() == (10, 9, 17, 4)

    # Long-edge L-polyline simplifies to POLYGON in ShapeRoi.create_roi, which refuses by name
    l_line = roi_module.polygon_roi_from_points([10, 30, 30], [10, 10, 30], roi_module.POLYLINE, sub_pixel=False)
    l_line.set_stroke_width(4.0)
    imp.roi = l_line
    with pytest.raises(NotTranscribed, match="ShapeRoi.createRoi"):
        selection.Selection().run("toarea")


def test_area_to_line_types_and_guards(clean_env):
    imp = _make_8bit(64, 64)
    # Oval -> FREELINE
    imp.roi = roi_module.Roi(10, 10, 20, 16, type=roi_module.OVAL)
    _drive("Area to Line")
    assert imp.roi.type == roi_module.FREELINE

    # Spline-fitted POLYGON -> FREELINE
    poly = roi_module.polygon_roi_from_points([10, 30, 30, 10], [10, 10, 30, 30], roi_module.POLYGON)
    poly.fit_spline()
    imp.roi = poly
    _drive("Area to Line")
    assert imp.roi.type == roi_module.FREELINE

    # TRACED_ROI clamps vertices at image right/bottom border
    imp.roi = roi_module.polygon_roi_from_points([50, 64, 64, 50], [50, 50, 64, 64], roi_module.TRACED_ROI, sub_pixel=False)
    _drive("Area to Line")
    assert imp.roi.type == roi_module.FREELINE
    assert max(imp.roi.xs) < 64.0 and max(imp.roi.ys) < 64.0

    # Composite rejected
    path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    path.append_polygon([0, 20, 20, 0], [0, 0, 20, 20], 4)
    imp.roi = shape_roi.new(path)
    _drive("Area to Line")
    assert IJ.get_error_message() == "Composite selections cannot be converted to lines."

    # Line ROI rejected
    IJ.get_error_message()
    imp.roi = roi_module.Roi(5, 5, 10, 0, type=roi_module.LINE)
    _drive("Area to Line")
    assert IJ.get_error_message() == "Area selection required"


# ===========================================================================
# 8. Properties... ("properties"), Make Band... ("band"), To Bounding Box ("tobox")
# ===========================================================================

def test_properties_updates_roi_attributes_and_guards(clean_env):
    imp = _make_8bit(64, 64)
    imp.roi = roi_module.Roi(10, 10, 20, 20)
    _drive("Properties... ", "name=cell1 position=3 group=2 stroke=red width=4 fill=none")
    assert imp.roi.name == "cell1"
    assert imp.roi.position == 3
    assert imp.roi.group == 2
    assert imp.roi.stroke_color == (255, 0, 0)
    assert imp.roi.stroke_width == 4.0

    imp.delete_roi()
    _drive("Properties... ")
    assert IJ.get_error_message() == "This command requires a selection."


def test_make_band_guards_and_restores_globals(clean_env):
    imp = _make_8bit(64, 64)
    prefs.set_black_background(True)
    edm.set_output_type(edm.FLOAT)
    imp.roi = roi_module.Roi(24, 24, 16, 16)
    _drive("Make Band...", "band=5")
    assert imp.roi.type == roi_module.COMPOSITE
    assert prefs.black_background() is True
    assert edm.get_output_type() == edm.FLOAT

    # Width > 255 rejected
    imp.roi = roi_module.Roi(24, 24, 16, 16)
    _drive("Make Band...", "band=300")
    assert IJ.get_error_message() == "Cannot make bands wider that 255 pixels"

    # Width 0 -> unable to make band
    IJ.get_error_message()
    _drive("Make Band...", "band=0")
    assert IJ.get_error_message() == "Unable to make band"

    # Line ROI rejected
    IJ.get_error_message()
    imp.roi = roi_module.Roi(5, 5, 10, 0, type=roi_module.LINE)
    _drive("Make Band...", "band=5")
    assert IJ.get_error_message() == "Area selection required"


def test_to_bounding_box_converts_polygon_and_preserves_properties(clean_env):
    imp = _make_8bit(64, 64)
    poly = roi_module.polygon_roi_from_points([10, 40, 25], [15, 20, 45], roi_module.POLYGON, sub_pixel=False)
    poly.stroke_color = (0, 200, 255)
    poly.set_stroke_width(3.0)
    imp.roi = poly

    _drive("To Bounding Box")
    assert imp.roi.type == roi_module.RECTANGLE
    assert imp.roi.bounds_rect() == (10, 15, 30, 30)
    assert imp.roi.stroke_color == (0, 200, 255)
    assert imp.roi.stroke_width == 3.0


# ===========================================================================
# 9. Rotate... ("rotate"), RoiRotator, Translate... ("translate"), Enlarge ("enlarge")
# ===========================================================================

def test_roi_rotator_across_roi_types_and_center(clean_env):
    imp = _make_8bit(100, 100)

    # Line rotated 90 degrees around its midpoint (50, 50)
    line_roi = roi_module.Roi(40, 50, 21, 1, type=roi_module.LINE, bounds=(40.0, 50.0, 60.0, 50.0))
    rot_line = roi_rotator.rotate(line_roi, 90.0)
    x1, y1, x2, y2 = roi_module.line_ends(rot_line)
    assert math.isclose(x1, 50.0, abs_tol=1e-5) and math.isclose(y1, 40.0, abs_tol=1e-5)
    assert math.isclose(x2, 50.0, abs_tol=1e-5) and math.isclose(y2, 60.0, abs_tol=1e-5)

    # RotatedRectRoi preserves subtype
    rrect = roi_module.make_rotated_rect_roi(30.0, 40.0, 70.0, 40.0, 10.0)
    rot_rrect = roi_rotator.rotate(rrect, 45.0)
    assert rot_rrect.subtype == roi_decoder.SUBTYPE_ROTATED_RECT

    # Oval -> FREEROI
    oval = roi_module.Roi(20, 20, 30, 20, type=roi_module.OVAL)
    rot_oval = roi_rotator.rotate(oval, 30.0)
    assert rot_oval.type == roi_module.FREEROI

    # Composite ShapeRoi rotates via AffineTransform
    path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    path.append_polygon([20, 40, 40, 20], [20, 20, 40, 40], 4)
    comp = shape_roi.new(path)
    rot_comp = roi_rotator.rotate(comp, 45.0)
    assert rot_comp.type == roi_module.COMPOSITE
    assert rot_comp.bounds_rect() != comp.bounds_rect()

    # ImageRoi delegates to image_roi.rotate
    im_roi = image_roi.new(10, 10, image_processor.Plane(np.zeros((8, 8), dtype=np.uint8), image_plus.GRAY8))
    roi_rotator.rotate(im_roi, 25.0)
    assert im_roi.angle == 25.0

    # Rotate around image center option
    imp.roi = roi_module.Roi(10, 10, 10, 10)
    _drive("Rotate...", "angle=90 rotate")
    # Center of (10,10,10,10) is (15,15); image center is (50,50); rotating (15,15) by +90 deg cw -> (85,15)
    rx, ry, rw, rh = imp.roi.bounds_rect()
    assert (rx, ry, rw, rh) == (80, 10, 10, 10)
    assert roi_module.get_previous_roi().bounds_rect() == (10, 10, 10, 10)


def test_rotate_with_grid_delegates_to_image_rotate(clean_env):
    imp = _make_8bit(16, 16)
    imp.processor().pixels[2:6, 2:10] = 200
    imp.roi = roi_module.Roi(2, 2, 8, 4)
    before = imp.processor().pixels.copy()
    _drive("Rotate...", "angle=90 grid=0 interpolation=None")
    assert not np.array_equal(imp.processor().pixels, before)


def test_translate_int_fractional_and_interpolation_delegation(clean_env):
    imp = _make_8bit(40, 40)
    imp.roi = roi_module.Roi(10, 12, 8, 6)
    _drive("Translate... ", "x=5 y=-3")
    assert imp.roi.bounds_rect() == (15, 9, 8, 6)
    assert imp.roi.sub_pixel is False

    # Fractional offset promotes to sub-pixel bounds
    _drive("Translate... ", "x=1.5 y=2.5")
    assert imp.roi.sub_pixel is True
    assert imp.roi.float_bounds() == (16.5, 11.5, 8.0, 6.0)

    # Interactive non-macro call persists translate_x / translate_y
    assert (selection.translate_x, selection.translate_y) == (0.0, 0.0)

    # Image > Transform > Translate... delegation when interpolation= is present
    imp = _make_8bit(16, 16)
    imp.processor().pixels[4:8, 4:8] = 180
    _drive("Translate... ", "x=2 y=1 interpolation=None")
    assert imp.processor().pixels[5, 6] == 180


def test_selection_enlarge_arm_arms_undo_and_calls_roi_enlarger(clean_env):
    imp = _make_8bit(64, 64)
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    undo.Undo.setup(undo.FILTER, imp)

    threading.current_thread().name = "Run$_test_selection_enlarge"
    macro.set_options("enlarge=10")
    try:
        selection.Selection().run("enlarge")
    finally:
        macro.set_options(None)

    assert imp.roi.bounds_rect() == (22, 22, 36, 36)
    assert undo.Undo.what == undo.ROI
    assert roi_module.get_previous_roi().bounds_rect() == (32, 32, 16, 16)

    imp.delete_roi()
    selection.Selection().run("enlarge")
    assert IJ.get_error_message() == "This command requires a selection"
