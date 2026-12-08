"""Tests for the five `ij.plugin.Selection` Cluster A commands:

- `"add"`     (`Add to Manager`)
- `"inverse"` (`Make Inverse`)
- `"mask"`    (`Create Mask`)
- `"ellipse"` (`Fit Ellipse`)
- `"hull"`    (`Convex Hull`)
"""
from __future__ import annotations

import math
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    executer,
    image_plus,
    image_processor,
    image_statistics,
    macro,
    prefs,
    roi as roi_module,
    roi_decoder,
    roi_manager,
    selection,
    shape_roi,
    undo,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.roi_manager import RoiManagerWindow
from tools import command_survey as cs


CLUSTER_A_ROWS = {
    "Add to Manager": "add",
    "Fit Ellipse": "ellipse",
    "Convex Hull": "hull",
    "Create Mask": "mask",
    "Make Inverse": "inverse",
}


def _drive(label: str) -> None:
    threading.current_thread().name = "Run$_test_selection_cluster_a"
    macro.set_options("pyfiji-suppresses-the-dialog")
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


def _make_8bit_image(w: int = 64, h: int = 64, title: str = "img.tif", arr=None):
    if arr is None:
        arr = np.zeros((h, w), dtype=np.uint8)
    imp = image_plus.ImagePlus.from_array(title, arr)
    WindowManager.set_current_image(imp)
    return imp


@pytest.fixture
def clean_env(app):
    saved_show = image_plus.show_listener
    WindowManager.reset()
    roi_manager.reset_statics()
    roi_manager.show_listener = lambda manager: RoiManagerWindow(manager)
    image_plus.show_listener = lambda imp: (WindowManager.set_current_image(imp), "win")[1]
    prefs.reset()
    undo.Undo.reset()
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
    image_plus.show_listener = saved_show
    roi_manager.show_listener = None
    roi_manager.reset_statics()
    WindowManager.reset()


@pytest.fixture
def staged(request, clean_env):
    which = request.param
    planes, _labels, _range = cs.specimen_planes(which)
    arr = planes if isinstance(planes, np.ndarray) else np.stack(planes, axis=0)
    imp = image_plus.ImagePlus.from_array("s.tif", arr)
    imp.roi = roi_module.Roi(32, 32, 16, 16, type=roi_module.RECTANGLE)
    imp.overlay = [roi_module.Roi(4, 4, 8, 8, type=roi_module.RECTANGLE)]
    if which == "a":
        imp.set_threshold(51.0, 199.0, image_processor.NO_LUT_UPDATE)
    else:
        imp.set_threshold(61259.0, 62009.0, image_processor.NO_LUT_UPDATE)
    WindowManager.set_current_image(imp)
    undo.Undo.setup(undo.FILTER, imp)
    return imp


# ===========================================================================
# 1. Menu registration and run() dispatch ordering
# ===========================================================================

def test_cluster_a_menu_registration_and_unbuilt_partition():
    for label, arg in CLUSTER_A_ROWS.items():
        factory, registered_arg = executer.COMMANDS[label]
        assert factory is selection.Selection
        assert registered_arg == arg
        assert label in selection.BUILT_LABELS
        assert arg not in selection.UNBUILT_ARGUMENTS
    # Batch 6 (B6-6) built all remaining Selection arms.
    assert len(selection.UNBUILT_ARGUMENTS) == 0
    assert len(set(selection.UNBUILT_ARGUMENTS) | set(selection.MENU_ROWS.values())) == 20


def test_add_runs_above_null_image_check_while_other_cluster_arms_call_no_image(clean_env):
    WindowManager.set_current_image(None)
    selection.Selection().run("add")
    assert WindowManager.get_frame(roi_manager.WINDOW_TITLE) is not None
    assert IJ.get_error_message() is None

    for arg in ("ellipse", "hull", "mask", "inverse"):
        IJ.get_error_message()
        selection.Selection().run(arg)
        # IJ.no_image() produces "There are no images open." error message
        assert IJ.get_error_message() is not None


# ===========================================================================
# 2. Committed command-effects.tsv parity (specimens a and b)
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_fit_ellipse_matches_committed_effects(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "Fit Ellipse")
    expected = _cell_kv(row[f"after_{which}"])

    _drive("Fit Ellipse")

    assert staged.roi is not None
    assert cs.roi_string(staged.roi) == expected["img.roi"]
    assert staged.roi.type == roi_module.FREEROI
    assert staged.roi.subtype == roi_decoder.SUBTYPE_ELLIPSE
    assert len(staged.roi.xs) == 72
    assert undo.Undo.what == int(expected["undo"]) == undo.ROI
    assert IJ.get_error_message() is None
    assert IJ.logs == []


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_convex_hull_matches_committed_effects(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "Convex Hull")
    expected = _cell_kv(row[f"after_{which}"])

    _drive("Convex Hull")

    assert staged.roi is not None
    assert cs.roi_string(staged.roi) == expected["img.roi"]
    assert staged.roi.type == roi_module.POLYGON
    assert undo.Undo.what == int(expected["undo"]) == undo.ROI
    assert IJ.get_error_message() is None
    assert IJ.logs == []


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_make_inverse_matches_committed_effects(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "Make Inverse")
    expected = _cell_kv(row[f"after_{which}"])

    _drive("Make Inverse")

    assert staged.roi is not None
    assert cs.roi_string(staged.roi) == expected["img.roi"]
    assert staged.roi.type == roi_module.COMPOSITE
    assert undo.Undo.what == int(expected["undo"]) == undo.ROI
    assert IJ.get_error_message() is None
    assert IJ.logs == []


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_create_mask_matches_committed_effects_pixels(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "Create Mask")
    expected = _cell_kv(row[f"after_{which}"])

    # Reference Fiji run had Prefs.blackBackground = true (0->background, 255->foreground LUT).
    prefs.set_black_background(True)
    _drive("Create Mask")

    mask_imp = WindowManager.get_image_by_title("Mask")
    assert mask_imp is not None
    assert WindowManager.current_image is mask_imp
    assert mask_imp.bit_depth() == int(expected["img.bd"]) == 8
    assert mask_imp.stack_size() == int(expected["img.n"]) == 1
    assert mask_imp.title == expected["img.title"] == "Mask"
    assert (mask_imp.min_threshold, mask_imp.max_threshold) == (255.0, 255.0)
    assert cs.stack_digest(mask_imp) == expected["img.px"]
    assert IJ.get_error_message() is None
    assert IJ.logs == []


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_add_to_manager_matches_committed_effects(staged, request):
    which = request.node.callspec.params["staged"]
    row = next(r for r in cs.effects() if r["label"] == "Add to Manager")
    expected = _cell_kv(row[f"after_{which}"])

    _drive("Add to Manager")

    frame = WindowManager.get_frame(roi_manager.WINDOW_TITLE)
    assert frame is not None
    rm = frame.manager
    assert rm.get_count() == int(expected["roiman"]) == 1
    assert staged.roi is not None
    assert IJ.get_error_message() is None


# ===========================================================================
# 3. Fit Ellipse ("ellipse") edge cases & IJ1 math
# ===========================================================================

def test_fit_ellipse_tilted_polygon_and_property_transfer(clean_env):
    arr = np.zeros((80, 80), dtype=np.uint8)
    arr[15:45, 20:60] = 200
    imp = _make_8bit_image(80, 80, arr=arr)
    xs = (18, 52, 58, 28)
    ys = (12, 18, 44, 48)
    poly = roi_module.Roi(
        min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys),
        type=roi_module.POLYGON, xs=xs, ys=ys,
    )
    poly.stroke_color = (255, 0, 128)
    poly.set_stroke_width(2.5)
    imp.roi = poly

    stats = image_statistics.get_statistics(
        imp.processor(),
        image_statistics.CENTROID | image_statistics.ELLIPSE,
        None,
        rect=poly.bounds_rect(),
        mask=roi_module.get_mask(poly),
    )

    _drive("Fit Ellipse")

    ell = imp.roi
    assert ell is not None
    assert ell.type == roi_module.FREEROI
    assert ell.subtype == roi_decoder.SUBTYPE_ELLIPSE
    assert len(ell.xs) == 72
    assert ell.stroke_color == (255, 0, 128)
    assert ell.stroke_width == 2.5
    # Major endpoint at i=0 lies at xCentroid + (major/2)*cos(-angle)
    dx = stats.major * math.cos(stats.angle / 180.0 * math.pi) / 2.0
    dy = -stats.major * math.sin(stats.angle / 180.0 * math.pi) / 2.0
    assert math.isclose(ell.xs[0], stats.x_centroid + dx, rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(ell.ys[0], stats.y_centroid + dy, rel_tol=1e-9, abs_tol=1e-9)


def test_fit_ellipse_degenerate_1x1_and_error_cases(clean_env):
    imp = _make_8bit_image(32, 32)
    imp.roi = roi_module.Roi(5, 5, 1, 1, type=roi_module.RECTANGLE)
    _drive("Fit Ellipse")
    assert imp.roi is not None and len(imp.roi.xs) == 72
    assert IJ.get_error_message() is None

    # No ROI
    imp.delete_roi()
    _drive("Fit Ellipse")
    assert IJ.get_error_message() == "This command requires a selection"

    # Line ROI rejected
    IJ.get_error_message()
    imp.roi = roi_module.Roi(2, 2, 20, 10, type=roi_module.LINE, bounds=(2.0, 2.0, 22.0, 12.0))
    _drive("Fit Ellipse")
    assert IJ.get_error_message() == '"Fit Ellipse" does not work with line selections'


# ===========================================================================
# 4. Convex Hull ("hull") edge cases
# ===========================================================================

def test_convex_hull_concave_polygon_and_polyline_and_line_rejection(clean_env):
    imp = _make_8bit_image(64, 64)
    # L-shaped concave polygon (6 vertices -> hull removes interior reflex vertex (30, 30))
    xs = (10, 50, 50, 30, 30, 10)
    ys = (10, 10, 30, 30, 50, 50)
    poly = roi_module.Roi(10, 10, 40, 40, type=roi_module.POLYGON, xs=xs, ys=ys)
    poly.stroke_color = (0, 255, 0)
    poly.set_stroke_width(3.0)
    imp.roi = poly

    _drive("Convex Hull")
    hull = imp.roi
    assert hull is not None
    assert hull.type == roi_module.POLYGON
    assert hull.sub_pixel is True
    assert len(hull.xs) == 5
    assert (30.0, 30.0) not in set(zip(hull.xs, hull.ys))
    assert hull.stroke_color == (0, 255, 0)
    assert hull.stroke_width == 3.0

    # Polyline is allowed by Selection.java:550 (only straight Line is rejected)
    imp.roi = roi_module.Roi(
        5, 5, 40, 40, type=roi_module.POLYLINE,
        xs=(5, 25, 45, 20), ys=(5, 15, 5, 45),
    )
    _drive("Convex Hull")
    assert imp.roi is not None and imp.roi.type == roi_module.POLYGON
    assert IJ.get_error_message() is None

    # Straight Line rejected
    imp.roi = roi_module.Roi(1, 1, 10, 10, type=roi_module.LINE, bounds=(1.0, 1.0, 11.0, 11.0))
    _drive("Convex Hull")
    assert IJ.get_error_message() == "Area selection, point selection, or segmented or free line required"

    # No ROI rejected
    IJ.get_error_message()
    imp.delete_roi()
    _drive("Convex Hull")
    assert IJ.get_error_message() == "Selection required"


# ===========================================================================
# 5. Make Inverse ("inverse") edge cases & complement invariants
# ===========================================================================

def _full_image_mask(imp, roi) -> np.ndarray:
    canvas = np.zeros((imp.height, imp.width), dtype=bool)
    if roi is None or roi.width <= 0 or roi.height <= 0:
        return canvas
    m = roi_module.get_mask(roi)
    rx, ry, rw, rh = roi.x, roi.y, roi.width, roi.height
    x0 = max(0, rx)
    y0 = max(0, ry)
    x1 = min(imp.width, rx + rw)
    y1 = min(imp.height, ry + rh)
    if x1 <= x0 or y1 <= y0:
        return canvas
    if m is None:
        canvas[y0:y1, x0:x1] = True
    else:
        sub = m[(y0 - ry):(y1 - ry), (x0 - rx):(x1 - rx)] != 0
        canvas[y0:y1, x0:x1] = sub
    return canvas


def test_make_inverse_complement_and_double_inversion_across_area_types(clean_env):
    imp = _make_8bit_image(64, 48)
    # Single inversion succeeds and yields exact complement across all area types;
    # double inversion round-trips cleanly for RECTANGLE, while shape_roi.create_roi
    # raises NotTranscribed for single-subpath POLYGON/FREEROI on round-trip.
    rois = [
        (roi_module.Roi(10, 8, 20, 15, type=roi_module.RECTANGLE), True),
        (
            roi_module.Roi(
                10, 10, 20, 20, type=roi_module.TRACED_ROI,
                xs=(10, 30, 30, 20, 20, 10), ys=(10, 10, 20, 20, 30, 30),
            ),
            False,
        ),
        (roi_module.Roi(12, 10, 24, 18, type=roi_module.OVAL), False),
        (
            roi_module.Roi(
                10, 10, 30, 24, type=roi_module.POLYGON,
                xs=(10, 40, 35, 15), ys=(10, 14, 34, 30),
            ),
            False,
        ),
    ]
    for orig, supports_roundtrip in rois:
        orig.stroke_color = (10, 20, 30)
        imp.roi = orig
        orig_mask = _full_image_mask(imp, orig)

        _drive("Make Inverse")
        inv = imp.roi
        assert inv is not None
        assert inv.stroke_color == (10, 20, 30)
        inv_mask = _full_image_mask(imp, inv)
        assert np.array_equal(inv_mask, ~orig_mask)

        # Double inversion now succeeds across all area types (including composite/polygon).
        _drive("Make Inverse")
        inv2 = imp.roi
        assert inv2 is not None
        assert np.array_equal(_full_image_mask(imp, inv2), orig_mask)


def test_make_inverse_edge_flush_full_image_rounded_and_errors(clean_env):
    imp = _make_8bit_image(40, 30)

    # Edge-flush rectangles simplify to single RECTANGLE (Roi.getInverse / ShapeRoi.trySimplify)
    edge_cases = [
        (roi_module.Roi(0, 0, 15, 30, type=roi_module.RECTANGLE), (15, 0, 25, 30)),
        (roi_module.Roi(15, 0, 25, 30, type=roi_module.RECTANGLE), (0, 0, 15, 30)),
        (roi_module.Roi(0, 0, 40, 12, type=roi_module.RECTANGLE), (0, 12, 40, 18)),
        (roi_module.Roi(0, 12, 40, 18, type=roi_module.RECTANGLE), (0, 0, 40, 12)),
    ]
    for rect, expected_bounds in edge_cases:
        imp.roi = rect
        _drive("Make Inverse")
        assert imp.roi.type == roi_module.RECTANGLE
        assert imp.roi.bounds_rect() == expected_bounds

    # Full-image selection produces empty COMPOSITE ROI cleanly
    imp.roi = roi_module.Roi(0, 0, 40, 30, type=roi_module.RECTANGLE)
    _drive("Make Inverse")
    assert imp.roi.type == roi_module.COMPOSITE
    assert np.count_nonzero(_full_image_mask(imp, imp.roi)) == 0

    # Rounded rectangle inversion is now transcribed and complements the rounded mask.
    rounded = roi_module.Roi(5, 5, 20, 20, type=roi_module.RECTANGLE, corner_diameter=6)
    inv_rounded = rounded.get_inverse(imp)
    assert inv_rounded is not None
    assert np.array_equal(_full_image_mask(imp, inv_rounded), ~_full_image_mask(imp, rounded))

    # No ROI and non-area ROI errors
    imp.delete_roi()
    _drive("Make Inverse")
    assert IJ.get_error_message() == "This command requires a selection"

    IJ.get_error_message()
    imp.roi = roi_module.Roi(2, 2, 10, 10, type=roi_module.LINE, bounds=(2.0, 2.0, 12.0, 12.0))
    _drive("Make Inverse")
    assert IJ.get_error_message() == "Area selection required"


# ===========================================================================
# 6. Create Mask ("mask") edge cases
# ===========================================================================

def test_create_mask_or_merges_into_existing_mask_and_supports_line_and_point(clean_env):
    prefs.set_black_background(True)
    imp = _make_8bit_image(32, 32, title="src.tif")
    imp.roi = roi_module.Roi(4, 4, 6, 6, type=roi_module.RECTANGLE)
    _drive("Create Mask")
    mask1 = WindowManager.get_image_by_title("Mask")
    assert mask1 is not None
    assert int(np.count_nonzero(mask1.processor().pixels)) == 36

    # Re-focus source image with a line ROI and run Create Mask again -> OR-merges in-place
    WindowManager.set_current_image(imp)
    imp.roi = roi_module.Roi(20, 20, 5, 0, type=roi_module.LINE, bounds=(20.0, 20.0, 25.0, 20.0))
    _drive("Create Mask")
    assert WindowManager.get_image_by_title("Mask") is mask1
    data = mask1.processor().pixels
    assert int(data[5, 5]) == 255
    assert int(data[20, 22]) == 255


def test_create_mask_select_all_and_no_roi_delegate_to_threshold_and_copy_calibration(clean_env):
    prefs.set_black_background(False)
    word = prefs.get(prefs.OPTIONS)
    prefs.set(prefs.OPTIONS, word | prefs.USE_INVERTING_LUT_BIT.mask)

    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[2:6, 3:8] = 150
    imp = _make_8bit_image(16, 16, title="raw.tif", arr=arr)
    imp.calibration = calibration.Calibration()
    imp.calibration.pixel_width = 0.5
    imp.calibration.pixel_height = 0.5
    imp.calibration.set_unit("um")

    # No ROI + no threshold -> error
    _drive("Create Mask")
    assert IJ.get_error_message() == "Area selection, overlay or thresholded image required"

    # Overlay only (when not thresholded) -> creates Mask from overlay
    IJ.get_error_message()
    imp.overlay = [roi_module.Roi(1, 2, 4, 5, type=roi_module.RECTANGLE)]
    _drive("Create Mask")
    ov_mask = WindowManager.get_image_by_title("Mask")
    assert ov_mask is not None
    assert int(np.count_nonzero(ov_mask.processor().pixels)) == 20
    imp.overlay = None
    WindowManager.set_current_image(imp)

    # Select All + threshold -> lowercase "mask" image, inverted LUT since black_background=False
    imp.roi = roi_module.Roi(0, 0, 16, 16, type=roi_module.RECTANGLE)
    imp.set_threshold(100.0, 200.0, image_processor.NO_LUT_UPDATE)
    _drive("Create Mask")
    mask_imp = WindowManager.get_image_by_title("mask")
    assert mask_imp is not None
    expected_mask = np.where((arr >= 100) & (arr <= 200), np.uint8(255), np.uint8(0))
    assert np.array_equal(mask_imp.processor().pixels, expected_mask)
    assert mask_imp.is_inverted_lut() is True
    assert mask_imp.calibration.pixel_width == 0.5
    assert mask_imp.calibration.unit == "µm"
    # USE_INVERTING_LUT_BIT restored in finally
    assert prefs.bit(prefs.USE_INVERTING_LUT_BIT) is True


# ===========================================================================
# 7. Add to Manager ("add") edge cases
# ===========================================================================

def test_add_to_manager_cumulative_and_headless_and_no_roi(clean_env):
    imp = _make_8bit_image(48, 48)

    # With no ROI: opens ROI Manager, adds nothing
    _drive("Add to Manager")
    rm = WindowManager.get_frame(roi_manager.WINDOW_TITLE).manager
    assert rm.get_count() == 0

    # Add multiple ROI types sequentially without losing previous ones
    imp.roi = roi_module.Roi(2, 2, 10, 10, type=roi_module.RECTANGLE)
    _drive("Add to Manager")
    imp.roi = roi_module.Roi(12, 12, 14, 10, type=roi_module.OVAL)
    _drive("Add to Manager")
    imp.roi = roi_module.Roi(20, 20, 10, 10, type=roi_module.POLYGON, xs=(20, 30, 25), ys=(20, 20, 30))
    _drive("Add to Manager")
    assert rm.get_count() == 3

    # Existing RoiManager instance present without window (headless / batch instance)
    WindowManager.reset()
    roi_manager.reset_statics()
    roi_manager.show_listener = None
    headless_rm = roi_manager.RoiManager()
    roi_manager.instance = headless_rm
    imp2 = _make_8bit_image(32, 32)
    imp2.roi = roi_module.Roi(4, 4, 8, 8, type=roi_module.RECTANGLE)
    _drive("Add to Manager")
    assert headless_rm.get_count() == 1
