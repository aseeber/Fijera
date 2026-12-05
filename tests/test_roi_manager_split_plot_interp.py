"""Tests for RoiManager split, multi_plot, interpolate_rois, ShapeRoi.get_rois,
BinaryInterpolator, and RoiInterpolator (B27-2).
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    binary_interpolator,
    image_plus,
    interpreter,
    macro,
    prefs,
    profile_plot,
    roi as roi_module,
    roi_interpolator,
    roi_manager,
    shape_roi,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.image_stack import Stack
from pyfiji.ij1.roi import COMPOSITE, OVAL, POLYGON, RECTANGLE, TRACED_ROI, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_env():
    """Isolate IJ1 statics and image_plus.show_listener cleanly around every test."""
    saved_show_listener = image_plus.show_listener
    saved_vertical = prefs.vertical_profile
    macro.batch_mode = False
    WindowManager.reset()
    roi_manager.reset_statics()
    interpreter.Interpreter.instance = None
    prefs.reset()
    profile_plot.reset()
    macro.set_options(None)
    macro.reset_abort()
    IJ.set_macro_running(False)
    IJ.error_message = None
    IJ.statuses.clear()
    image_plus.show_listener = None
    yield
    image_plus.show_listener = saved_show_listener
    prefs.vertical_profile = saved_vertical
    macro.batch_mode = False
    profile_plot.reset()
    IJ.set_macro_running(False)
    IJ.error_message = None
    IJ.statuses.clear()
    macro.set_options(None)
    macro.reset_abort()
    interpreter.Interpreter.instance = None
    roi_manager.reset_statics()
    WindowManager.reset()
    prefs.reset()


def _make_imp(name="test.tif", width=64, height=64, slices=1):
    arr = np.zeros((1, slices, 1, height, width), dtype=np.uint8)
    imp = ImagePlus.from_array(name, arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def _make_two_blob_composite():
    """Build a COMPOSITE ShapeRoi from two disjoint squares via ThresholdToSelection."""
    arr = np.zeros((1, 1, 1, 40, 40), dtype=np.uint8)
    arr[0, 0, 0, 2:8, 2:8] = 255
    arr[0, 0, 0, 20:30, 20:30] = 255
    imp = ImagePlus.from_array("blobs.tif", arr)
    comp = threshold_to_selection.convert(imp.processor(), 255, 255)
    assert comp is not None and comp.type == COMPOSITE
    return imp, comp


def test_pyside6_is_never_imported():
    """ADR 0009: running split, multi_plot, and interpolate_rois never imports PySide6."""
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import image_plus, interpreter, roi_manager, threshold_to_selection\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "shown = []\n"
        "def _headless_show(imp):\n"
        "    shown.append(imp)\n"
        "    win = type('W', (), {'imp': imp, 'get_title': lambda s: imp.title})()\n"
        "    return win\n"
        "image_plus.show_listener = _headless_show\n"
        "arr = np.zeros((1, 5, 1, 40, 40), dtype=np.uint8)\n"
        "arr[0, 0, 0, 2:8, 2:8] = 255\n"
        "arr[0, 0, 0, 20:28, 20:28] = 255\n"
        "imp = ImagePlus.from_array('s.tif', arr)\n"
        "WindowManager.add_image(imp)\n"
        "WindowManager.set_current_image(imp)\n"
        "comp = threshold_to_selection.convert(imp.processor(), 255, 255)\n"
        "imp.set_roi(comp)\n"
        "rm = roi_manager.get_roi_manager()\n"
        "rm.run_command('split')\n"
        "assert rm.get_count() == 2\n"
        "rm.run_command('multi plot')\n"
        "assert any(p.title == 'Profiles' for p in shown)\n"
        "rm.run_command('reset')\n"
        "imp.set_slice(1)\n"
        "imp.set_roi(Roi(4, 4, 8, 8))\n"
        "rm.run_command('add')\n"
        "imp.set_slice(5)\n"
        "imp.set_roi(Roi(6, 6, 12, 12))\n"
        "rm.run_command('add')\n"
        "interpreter.Interpreter().run('setBatchMode(true); roiManager(\"Interpolate ROIs\");')\n"
        "assert rm.get_count() == 5\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 was imported!'\n"
    )
    res = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr + res.stdout


def test_run_command_verbs_and_ladder_partition():
    """RUN_COMMAND_VERBS (30) and _RUN_COMMAND_LADDER (0 as of `B30-4`) partition the 30 verbs."""
    verbs = set(roi_manager.RUN_COMMAND_VERBS)
    ladder = set(roi_manager._RUN_COMMAND_LADDER)
    assert len(roi_manager.RUN_COMMAND_VERBS) == 30
    assert len(roi_manager._RUN_COMMAND_LADDER) == 0
    assert verbs.isdisjoint(ladder)
    assert len(verbs) + len(ladder) == 30
    assert {"split", "multi plot", "interpolate rois", "and", "or", "combine", "xor"} <= verbs
    assert ladder == set()
    assert set(roi_manager.BUTTON_REFUSALS) == set()
    assert set(roi_manager.POPUP_METHODS) == set()


def test_shape_roi_get_rois_and_shape_to_rois():
    """ShapeRoi.get_rois / shape_to_rois parse multi-subpath Shapes via ALL_ROIS."""
    empty = Roi(0, 0, 1, 1, type=COMPOSITE)
    assert shape_roi.get_rois(empty) == []
    assert shape_roi.shape_to_rois(empty) == []

    # Manual two-rectangle Path
    p = shape_roi.Path()
    p.append_polygon([2, 2, 10, 10], [3, 11, 11, 3], 4)
    p.append_polygon([15, 15, 25, 25], [16, 26, 26, 16], 4)
    sr = shape_roi.new(p)
    rois = shape_roi.get_rois(sr)
    assert len(rois) == 2
    assert [r.bounds_rect() for r in rois] == [(2, 3, 8, 8), (15, 16, 10, 10)]
    assert all(r.type == RECTANGLE for r in rois)
    assert [r.bounds_rect() for r in shape_roi.shape_to_rois(sr)] == [
        (2, 3, 8, 8), (15, 16, 10, 10)
    ]

    # ThresholdToSelection composite with a jagged shape (>10 vertices -> TRACED_ROI + RECTANGLE)
    arr = np.zeros((48, 48), dtype=np.uint8)
    arr[2:8, 2:8] = 255
    arr[20:36, 20:36] = 255
    for k in range(21, 35, 2):
        arr[20, k] = 0
    from pyfiji.ij1.image_processor import Plane
    comp = threshold_to_selection.convert(Plane(arr, GRAY8), 255, 255)
    assert comp.type == COMPOSITE
    split_rois = shape_roi.get_rois(comp)
    assert len(split_rois) == 2
    assert split_rois[0].type == RECTANGLE
    assert split_rois[0].bounds_rect() == (2, 2, 6, 6)
    assert split_rois[1].type == TRACED_ROI

    # Curved segment flattens cleanly via makeShapeFromArray + getFloatPolygon (B35-2).
    curved = shape_roi.Path()
    curved.move_to(0, 0)
    curved.curve_to(1, 2, 3, 4, 5, 0)
    curved.close_path()
    curved_rois = shape_roi.get_rois(shape_roi.new(curved))
    assert len(curved_rois) == 1
    assert curved_rois[0].type == roi_module.FREEROI


def test_roi_manager_split_python_popup_and_macro():
    """RoiManager.split splits COMPOSITE selection into component ROIs in manager."""
    rm = roi_manager.get_roi_manager()
    rm.split()
    assert IJ.get_error_message() == "There are no images open."

    imp, comp = _make_two_blob_composite()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    rm.split()
    assert IJ.get_error_message() == "Image with composite selection required"

    imp.set_roi(Roi(1, 1, 5, 5))
    rm.split()
    assert IJ.get_error_message() == "Image with composite selection required"

    # Python API / run_command("split")
    imp.set_roi(comp)
    assert rm.run_command("split") is True
    assert rm.get_count() == 2
    assert [r.bounds_rect() for r in rm.get_rois_as_array()] == [
        (2, 2, 6, 6), (20, 20, 10, 10)
    ]

    # action_performed("Split")
    rm.reset()
    imp.set_roi(comp)
    rm.action_performed("Split")
    assert rm.get_count() == 2

    # Macro roiManager("Split")
    rm.reset()
    imp.set_roi(comp)
    interpreter.Interpreter().run('setBatchMode(true); roiManager("Split");')
    assert rm.get_count() == 2


def test_roi_manager_multi_plot_non_batch_and_batch():
    """RoiManager.multi_plot plots profiles for line, rect, and area ROIs."""
    shown = []
    image_plus.show_listener = lambda imp: (
        shown.append(imp),
        type("_Win", (), {"imp": imp, "get_title": lambda s: imp.title})(),
    )[1]

    rm = roi_manager.get_roi_manager()
    rm.multi_plot()
    assert IJ.get_error_message() == "There are no images open."

    arr = np.zeros((1, 3, 1, 32, 32), dtype=np.uint8)
    # Ramp intensity so profiles have distinct values
    for z in range(3):
        for x in range(32):
            arr[0, z, 0, :, x] = (x + 10 * z) % 255
    imp = ImagePlus.from_array("img.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    # Empty manager returns silently
    rm.multi_plot()
    assert shown == []

    # Add a rectangle ROI on slice 1, an oval (converted via Area to Line) on slice 2,
    # and a line ROI on slice 3
    imp.set_slice(1)
    rm.add_roi(Roi(2, 4, 10, 4))
    imp.set_slice(2)
    oval = Roi(4, 4, 8, 8, type=OVAL)
    oval.set_position(2)
    rm.add_roi(oval)
    imp.set_slice(3)
    line = Roi(2, 10, 11, 1, type=roi_module.LINE, bounds=(2.0, 10.0, 12.0, 10.0))
    line.set_position(3)
    rm.add_roi(line)

    imp.set_slice(2)
    assert rm.run_command("multi plot") is True
    assert len(shown) == 1
    plot_imp = shown[0]
    assert plot_imp.title == "Profiles"
    plot_obj = plot_imp.get_property("thePlot")
    assert len(plot_obj.all_plot_objects) == 3
    assert plot_obj.all_plot_objects[1].color == (0, 255, 0)    # Color.green
    assert plot_obj.all_plot_objects[2].color == (255, 0, 255)  # Color.magenta
    assert imp.current_slice == 2
    assert plot_imp.roi is None  # Select None ran

    # Fixed Y scale from ProfilePlot
    shown.clear()
    profile_plot.set_min_and_max(5.0, 100.0)
    rm.action_performed("Multi Plot")
    assert len(shown) == 1
    limits = shown[0].get_property("thePlot").get_limits()
    assert limits[2] == pytest.approx(5.0)
    assert limits[3] == pytest.approx(100.0)

    # More than 6 ROIs triggers grayscale palette ramp (:1276-1284)
    profile_plot.reset()
    rm.reset()
    for i in range(8):
        rm.add_roi(Roi(2 + i, 2, 6, 4))
    shown.clear()
    rm.multi_plot()
    assert len(shown) == 1
    assert len(shown[0].get_property("thePlot").all_plot_objects) == 8

    # Batch mode via macro Interpreter
    interp = interpreter.Interpreter()
    interp.run(
        'setBatchMode(true); roiManager("Multi Plot"); title = getTitle();'
    )
    assert interp.get_string_variable("title") == "Profiles"

    # Direct batch-mode call sets temp current image with XValues/YValues
    image_plus.show_listener = None
    macro.batch_mode = True
    try:
        rm.multi_plot()
        batch_plot_imp = WindowManager.current_image
        assert batch_plot_imp.title == "Profiles"
        assert batch_plot_imp.get_property("XValues") is not None
        assert batch_plot_imp.get_property("YValues") is not None
    finally:
        macro.batch_mode = False


def test_binary_interpolator_stack_and_rois():
    """BinaryInterpolator interpolates intermediate slices symmetrically via signed IDT."""
    bi = binary_interpolator.BinaryInterpolator()

    # Too few slices (< 3)
    small = Stack(16, 16, GRAY8)
    small.add_slice(np.zeros((16, 16), dtype=np.uint8))
    small.add_slice(np.zeros((16, 16), dtype=np.uint8))
    bi.run(small)
    assert IJ.get_error_message() == "Too few slices to interpolate!"

    # Not enough labeled slices (< 2)
    one_slice = Stack(16, 16, GRAY8)
    s0 = np.zeros((16, 16), dtype=np.uint8)
    s0[4:10, 4:10] = 255
    one_slice.add_slice(s0)
    one_slice.add_slice(np.zeros((16, 16), dtype=np.uint8))
    one_slice.add_slice(np.zeros((16, 16), dtype=np.uint8))
    bi.run(one_slice)
    assert IJ.get_error_message() == "Not enough to interpolate"

    # Interpolate a 4x4 square at slice 1 -> 12x12 square at slice 5
    stack = Stack(24, 24, GRAY8)
    p1 = np.zeros((24, 24), dtype=np.uint8)
    p1[10:14, 10:14] = 255
    p5 = np.zeros((24, 24), dtype=np.uint8)
    p5[6:18, 6:18] = 255
    stack.add_slice(p1)
    stack.add_slice(np.zeros((24, 24), dtype=np.uint8))
    stack.add_slice(np.zeros((24, 24), dtype=np.uint8))
    stack.add_slice(np.zeros((24, 24), dtype=np.uint8))
    stack.add_slice(p5)
    bi.run(stack)
    areas = [int((stack.get_pixels(z) > 0).sum()) for z in range(1, 6)]
    assert areas[0] == 16
    assert areas[4] == 144
    assert areas[0] < areas[1] < areas[2] < areas[3] < areas[4]

    # run(image, rois) error and success paths
    imp = _make_imp("bi.tif", width=32, height=32)
    bi.run(imp, [None, None, None])
    err = IJ.get_error_message() or ""
    assert "At least one selection required." in err

    rois = [
        None,
        Roi(10, 10, 10, 10, type=OVAL),
        None,
        Roi(4, 4, 22, 22, type=OVAL),
    ]
    bi.run(imp, rois)
    assert rois[1] is not None
    assert rois[2] is not None
    assert rois[3] is not None
    assert rois[1].bounds_rect()[2] < rois[2].bounds_rect()[2] < rois[3].bounds_rect()[2]


def test_roi_interpolator_and_roi_manager_interpolate_rois():
    """RoiInterpolator & RoiManager.interpolate_rois interpolate across Z slices."""
    rm = roi_manager.get_roi_manager()
    rm.interpolate_rois()
    assert "at least two ROIs" in (IJ.get_error_message() or "")

    imp = _make_imp("stack.tif", width=48, height=48, slices=5)

    # All ROIs on same slice -> error
    imp.set_slice(1)
    rm.add_roi(Roi(4, 4, 8, 8))
    rm.add_roi(Roi(20, 20, 8, 8))
    rm.interpolate_rois()
    assert "same slice" in (IJ.get_error_message() or "")

    # ROIs on slice 1 and slice 5 (translated+grown rectangles -> TRACED_ROI intermediate slices)
    rm.reset()
    imp.set_slice(1)
    imp.set_roi(Roi(4, 4, 8, 8))
    rm.run_command("add")
    imp.set_slice(5)
    imp.set_roi(Roi(6, 6, 12, 12))
    rm.run_command("add")

    assert rm.run_command("interpolate rois") is True
    assert rm.get_count() == 5
    assert IJ.statuses[-1] == "ROIs interpolated"

    positions = [r.position for r in rm.get_rois_as_array()]
    assert sorted(positions) == [1, 2, 3, 4, 5]
    # Check bounding boxes grow monotonically from slice 1 (8x8) to slice 5 (12x12)
    by_pos = {r.position: r for r in rm.get_rois_as_array()}
    assert by_pos[1].bounds_rect() == (4, 4, 8, 8)
    assert by_pos[5].bounds_rect() == (6, 6, 12, 12)
    assert 8 <= by_pos[2].bounds_rect()[2] <= by_pos[3].bounds_rect()[2] <= by_pos[4].bounds_rect()[2] <= 12
    assert by_pos[2].bounds_rect()[2] < by_pos[4].bounds_rect()[2]

    # action_performed("Interpolate ROIs") with OVAL ROIs
    rm.reset()
    imp.set_slice(1)
    imp.set_roi(Roi(14, 14, 12, 12, type=OVAL))
    rm.run_command("add")
    imp.set_slice(4)
    imp.set_roi(Roi(10, 10, 20, 20, type=OVAL))
    rm.run_command("add")
    rm.action_performed("Interpolate ROIs")
    assert rm.get_count() == 4

    # Macro roiManager("Interpolate ROIs") with POLYGON ROIs
    rm.reset()
    imp.set_slice(1)
    imp.set_roi(Roi(12, 12, 10, 10, type=POLYGON, xs=(12, 22, 22, 12), ys=(12, 12, 22, 22)))
    rm.run_command("add")
    imp.set_slice(3)
    imp.set_roi(Roi(14, 14, 16, 16, type=POLYGON, xs=(14, 30, 30, 14), ys=(14, 14, 30, 30)))
    rm.run_command("add")
    interpreter.Interpreter().run('setBatchMode(true); roiManager("Interpolate ROIs");')
    assert rm.get_count() == 3
