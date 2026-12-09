"""Tests for B30-4: ShapeRoi booleans, RoiManager AND/OR/Combine/XOR, restore_centered, and PySide6 isolation."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import image_canvas, interpreter, macro, roi as roi_module, roi_manager, shape_roi
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import COMPOSITE, LINE, OVAL, POINT, POLYGON, RECTANGLE, Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_env():
    """Reset IJ1 statics cleanly around each test."""
    WindowManager.reset()
    roi_manager.reset_statics()
    interpreter.Interpreter.instance = None
    macro.set_options(None)
    macro.reset_abort()
    IJ.set_macro_running(False)
    IJ.last_error_message = None
    yield
    IJ.set_macro_running(False)
    IJ.last_error_message = None
    macro.set_options(None)
    macro.reset_abort()
    interpreter.Interpreter.instance = None
    roi_manager.reset_statics()
    WindowManager.reset()


def _roi_pixel_set(r: Roi | None) -> set[tuple[int, int]]:
    """Return the exact set of integer image pixels ``(x, y)`` covered by ``r``."""
    if r is None:
        return set()
    mask = roi_module.get_mask(r)
    if mask is None:
        return {
            (x, y)
            for y in range(r.y, r.y + r.height)
            for x in range(r.x, r.x + r.width)
        }
    ys, xs = np.nonzero(mask > 0)
    return {(r.x + int(x), r.y + int(y)) for y, x in zip(ys, xs, strict=False)}


def _make_imp(width: int = 64, height: int = 64) -> ImagePlus:
    arr = np.zeros((1, 1, 1, height, width), dtype=np.uint8)
    imp = ImagePlus.from_array("test.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def test_shape_roi_booleans_overlapping_and_disjoint_rectangles():
    r1 = Roi(10, 12, 20, 16)
    r2 = Roi(20, 18, 20, 16)
    p1 = _roi_pixel_set(r1)
    p2 = _roi_pixel_set(r2)

    inter = shape_roi.and_(r1, r2)
    assert inter is not None
    assert inter.type == RECTANGLE
    assert inter.bounds_rect() == (20, 18, 10, 10)
    assert _roi_pixel_set(inter) == (p1 & p2)

    union = shape_roi.or_(r1, r2)
    assert union is not None
    assert _roi_pixel_set(union) == (p1 | p2)
    assert union.bounds_rect() == (10, 12, 30, 22)

    sym = shape_roi.xor_(r1, r2)
    assert sym is not None
    assert _roi_pixel_set(sym) == (p1 ^ p2)

    diff = shape_roi.not_(r1, r2)
    assert diff is not None
    assert _roi_pixel_set(diff) == (p1 - p2)

    # Disjoint rectangles
    d1 = Roi(4, 4, 10, 10)
    d2 = Roi(30, 20, 12, 8)
    assert shape_roi.and_(d1, d2) is None

    disjoint_or = shape_roi.or_(d1, d2)
    assert disjoint_or is not None
    assert disjoint_or.type == COMPOSITE
    assert _roi_pixel_set(disjoint_or) == (_roi_pixel_set(d1) | _roi_pixel_set(d2))
    parts = shape_roi.get_rois(disjoint_or)
    assert len(parts) == 2
    assert {r.bounds_rect() for r in parts} == {(4, 4, 10, 10), (30, 20, 12, 8)}

    disjoint_xor = shape_roi.xor_(d1, d2)
    assert disjoint_xor is not None
    assert disjoint_xor.type == COMPOSITE
    assert _roi_pixel_set(disjoint_xor) == (_roi_pixel_set(d1) ^ _roi_pixel_set(d2))

    # Identical rectangles -> XOR is empty (None)
    assert shape_roi.xor_(d1, d1.clone()) is None
    assert shape_roi.not_(d1, d1.clone()) is None


def test_shape_roi_concentric_holes_polygons_and_lines():
    outer = Roi(10, 10, 24, 24)
    inner_oval = Roi(15, 15, 14, 14, type=OVAL)
    po = _roi_pixel_set(outer)
    pi = _roi_pixel_set(inner_oval)

    ring_not = shape_roi.not_(outer, inner_oval)
    assert ring_not is not None
    assert ring_not.type == COMPOSITE
    assert ring_not.bounds_rect() == (10, 10, 24, 24)
    assert _roi_pixel_set(ring_not) == (po - pi)

    ring_xor = shape_roi.xor_(outer, inner_oval)
    assert ring_xor is not None
    assert ring_xor.type == COMPOSITE
    assert _roi_pixel_set(ring_xor) == (po ^ pi)

    # Polygon diamond intersected with a rectangle
    poly = Roi(10, 10, 20, 20, type=POLYGON, xs=(20, 30, 20, 10), ys=(10, 20, 30, 20))
    clip = Roi(15, 10, 15, 15)
    pp = _roi_pixel_set(poly)
    pc = _roi_pixel_set(clip)
    poly_and = shape_roi.and_(poly, clip)
    assert poly_and is not None
    assert _roi_pixel_set(poly_and) == (pp & pc)

    # Line ROI converted to area via convert_line_to_area
    line = Roi(5, 10, 10, 1, type=LINE, bounds=(5.0, 10.0, 15.0, 10.0), stroke_width=2.0)
    rect = Roi(8, 8, 10, 6)
    line_union = shape_roi.or_(line, rect)
    assert line_union is not None
    pl = _roi_pixel_set(roi_module.convert_line_to_area(line))
    assert _roi_pixel_set(line_union) == (pl | _roi_pixel_set(rect))


def test_roi_manager_tables_emptied_and_boolean_commands():
    assert roi_manager.POPUP_METHODS == {}
    assert roi_manager._RUN_COMMAND_LADDER == {}
    assert len(roi_manager.RUN_COMMAND_VERBS) == 30
    assert {"and", "or", "combine", "xor"} <= set(roi_manager.RUN_COMMAND_VERBS)

    imp = _make_imp(64, 64)
    rm = roi_manager.get_roi_manager()

    # 0 ROIs: silent no-op
    rm.and_()
    rm.combine()
    rm.xor()
    assert imp.roi is None
    assert IJ.get_error_message() is None

    # 1 ROI: error guard when < 2
    rm.add_roi(Roi(8, 8, 16, 16))
    rm.and_()
    assert "More than one item" in (IJ.get_error_message() or "")
    IJ.last_error_message = None
    rm.xor()
    assert "More than one item" in (IJ.get_error_message() or "")
    IJ.last_error_message = None
    rm.combine()
    assert "More than one item" in (IJ.get_error_message() or "")
    IJ.last_error_message = None
    macro.reset_abort()

    # Add 2nd overlapping ROI and 3rd disjoint ROI
    rm.add_roi(Roi(16, 12, 16, 16))
    rm.add_roi(Roi(44, 44, 8, 8))

    # Explicit selection indices [0, 1] via run_command
    rm.set_selected_indexes([0, 1])
    assert rm.run_command("and") is True
    assert imp.roi is not None
    assert imp.roi.bounds_rect() == (16, 12, 8, 12)

    assert rm.run_command("or") is True
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) | _roi_pixel_set(rm.get_roi(1))
    )

    assert rm.run_command("combine") is True
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) | _roi_pixel_set(rm.get_roi(1))
    )

    assert rm.run_command("xor") is True
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) ^ _roi_pixel_set(rm.get_roi(1))
    )

    # action_performed popup items
    rm.action_performed("AND")
    assert imp.roi is not None and imp.roi.bounds_rect() == (16, 12, 8, 12)
    rm.action_performed("OR (Combine)")
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) | _roi_pixel_set(rm.get_roi(1))
    )
    rm.action_performed("XOR")
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) ^ _roi_pixel_set(rm.get_roi(1))
    )

    # All-ROIs default (no selection -> includes disjoint ROI 2 -> empty AND clears imp.roi)
    rm.deselect()
    assert rm.run_command("and") is True
    assert imp.roi is None

    # All-ROIs XOR across all 3 ROIs
    assert rm.run_command("xor") is True
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0))
        ^ _roi_pixel_set(rm.get_roi(1))
        ^ _roi_pixel_set(rm.get_roi(2))
    )


def test_roi_manager_booleans_macro_and_point_rois():
    imp = _make_imp(64, 64)
    rm = roi_manager.get_roi_manager()
    rm.add_roi(Roi(10, 10, 20, 20))
    rm.add_roi(Roi(20, 20, 20, 20))
    rm.add_roi(Roi(4, 4, 8, 8))

    interpreter.Interpreter().run(
        'setBatchMode(true);'
        'roiManager("Select", newArray(0, 1));'
        'roiManager("AND");'
    )
    assert imp.roi is not None
    assert imp.roi.bounds_rect() == (20, 20, 10, 10)

    interpreter.Interpreter().run(
        'setBatchMode(true);'
        'roiManager("Select", newArray(0, 1));'
        'roiManager("Combine");'
    )
    assert _roi_pixel_set(imp.roi) == (
        _roi_pixel_set(rm.get_roi(0)) | _roi_pixel_set(rm.get_roi(1))
    )

    # Point + Area AND filters points inside area
    rm.reset()
    rm.add_roi(Roi(10, 10, 10, 10))
    pts = roi_module.polygon_roi_from_points([12, 30, 15], [12, 30, 18], POINT, sub_pixel=False)
    rm.add_roi(pts)
    rm.and_()
    assert imp.roi is not None
    assert imp.roi.type == POINT
    assert (imp.roi.xs, imp.roi.ys) == ((12, 15), (12, 18))

    # All-Point combine merges points
    rm.reset()
    rm.add_roi(roi_module.polygon_roi_from_points([5], [6], POINT, sub_pixel=False))
    rm.add_roi(roi_module.polygon_roi_from_points([15], [16], POINT, sub_pixel=False))
    rm.combine()
    assert imp.roi is not None
    assert imp.roi.type == POINT
    assert (imp.roi.xs, imp.roi.ys) == ((5, 15), (6, 16))


def test_roi_manager_restore_centered_static_toggle():
    assert roi_manager.restore_centered is False
    imp = _make_imp(64, 64)
    ic = image_canvas.ImageCanvas(imp)
    ic.set_source_rect((10, 10, 40, 40))
    imp.win = type("_Win", (), {"get_canvas": lambda self: ic})()

    rm = roi_manager.get_roi_manager()
    assert rm.restore_centered is False
    rm.add_roi(Roi(2, 2, 10, 10))

    roi_manager.RoiManager.restore_centered(True)
    assert roi_manager.restore_centered is True
    assert rm.restore_centered is True

    assert rm.restore(imp, 0, True) is True
    assert imp.roi is not None
    # Centered on src_rect (10, 10, 40, 40): x = 10 + 20 - 5 = 25, y = 25
    assert imp.roi.bounds_rect() == (25, 25, 10, 10)

    roi_manager.RoiManager.restore_centered(False)
    assert roi_manager.restore_centered is False
    assert rm.restore_centered is False


def test_subprocess_headless_no_pyside6():
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "src")
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import interpreter, roi_manager, shape_roi\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.roi import OVAL, Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = ImagePlus.from_array('s.tif', np.zeros((1, 1, 1, 64, 64), dtype=np.uint8))\n"
        "WindowManager.add_image(imp)\n"
        "WindowManager.set_current_image(imp)\n"
        "r1 = Roi(8, 8, 24, 24)\n"
        "r2 = Roi(14, 14, 12, 12, type=OVAL)\n"
        "ring = shape_roi.not_(r1, r2)\n"
        "assert ring is not None and ring.bounds_rect() == (8, 8, 24, 24)\n"
        "rm = roi_manager.get_roi_manager()\n"
        "rm.add_roi(r1)\n"
        "rm.add_roi(r2)\n"
        "rm.run_command('xor')\n"
        "assert imp.roi is not None\n"
        "roi_manager.RoiManager.restore_centered(True)\n"
        "assert roi_manager.restore_centered is True\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 imported!'\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr + proc.stdout
