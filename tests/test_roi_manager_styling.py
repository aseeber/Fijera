"""Unit and macro-level tests for RoiManager styling, options, and translate (B25-1)."""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import colors, interpreter, prefs, roi_manager
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import LINE, OVAL, POLYGON, RECTANGLE, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_env():
    """Reset WindowManager, RoiManager statics, and Prefs around each test."""
    WindowManager.reset()
    roi_manager.reset_statics()
    prefs.reset()
    yield
    roi_manager.reset_statics()
    WindowManager.reset()
    prefs.reset()


def _make_imp(name="test.tif", width=64, height=64, slices=1):
    imp = ImagePlus.from_array(
        name, np.zeros((1, slices, 1, height, width), dtype=np.uint8)
    )
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def test_pyside6_is_never_imported_by_headless_styling():
    """ADR 0009: ij1/ never imports PySide6 when running styling, options, or translate."""
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import interpreter, prefs, roi_manager\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = ImagePlus.from_array('t.tif', np.zeros((1, 1, 1, 32, 32), dtype=np.uint8))\n"
        "WindowManager.add_image(imp)\n"
        "WindowManager.set_current_image(imp)\n"
        "imp.set_roi(Roi(4, 4, 10, 10))\n"
        "rm = roi_manager.RoiManager()\n"
        "rm.run_command('Add', 'red', 2)\n"
        "rm.run_command('set color', '#00ff00')\n"
        "rm.run_command('set line width', '3')\n"
        "rm.run_command('set fill color', 'blue')\n"
        "rm.run_command('associate', 'false')\n"
        "rm.run_command('usenames', 'true')\n"
        "rm.translate(2, 3)\n"
        "interpreter.Interpreter().run(\n"
        "    'setBatchMode(true); roiManager(\"Add\", \"cyan\", 2); '\n"
        "    'roiManager(\"Set Color\", \"red\"); roiManager(\"Associate\", \"true\");'\n"
        ")\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 was imported!'\n"
    )
    res = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr + res.stdout


def test_run_command_three_arg_add_decodes_color_and_line_width():
    """`runCommand(String, String, double)` (RoiManager.java:2543-2551)."""
    imp = _make_imp()
    rm = roi_manager.RoiManager()

    imp.set_roi(Roi(2, 3, 10, 12))
    assert rm.run_command("Add", "red", 2) is True
    r0 = rm.get_roi(0)
    assert r0.stroke_color == colors.RED
    assert r0.stroke_width == 2.0

    imp.set_roi(Roi(4, 5, 8, 8))
    assert rm.run_command("Add", "#112233", 2.6) is True
    r1 = rm.get_roi(1)
    assert r1.stroke_color == (0x11, 0x22, 0x33)
    assert r1.stroke_width == 3.0

    imp.set_roi(Roi(6, 7, 8, 8))
    assert rm.run_command("Add", "0x445566", 1) is True
    assert rm.get_roi(2).stroke_color == (0x44, 0x55, 0x66)

    imp.set_roi(Roi(8, 9, 8, 8))
    assert rm.run_command("Add", "not-a-color", 4) is True
    r3 = rm.get_roi(3)
    assert r3.stroke_color == colors.CYAN
    assert r3.stroke_width == 4.0

    imp.set_roi(Roi(10, 11, 8, 8))
    assert rm.run_command("Add", None, 3) is True
    r4 = rm.get_roi(4)
    assert r4.stroke_color is None
    assert r4.stroke_width == 3.0


def test_set_properties_dialog_arm_refuses_and_empty_returns(monkeypatch):
    """`setProperties` returns early when n == 0 and opens its GenericDialog when n > 0 (`B28-3`)."""
    from pyfiji.ij1 import generic_dialog

    rm = roi_manager.RoiManager()
    assert rm.set_properties() is None  # :1513, n == 0 returns before showDialog

    shown = []
    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda s: len(s) * 7))
    monkeypatch.setattr(generic_dialog, "show_listener", shown.append)
    rm.add_roi(Roi(1, 1, 5, 5))
    rm.set_properties()
    assert len(shown) == 1


def test_set_color_fill_color_and_line_width_selected_vs_all():
    """`_run_command_two` styling verbs apply via `get_indexes()` and `Roi` setters."""
    rm = roi_manager.RoiManager()
    rm.add_roi(Roi(1, 1, 10, 10, type=RECTANGLE))
    rm.add_roi(Roi(2, 2, 10, 10, type=RECTANGLE))
    rm.add_roi(Roi(0, 0, 5, 5, type=LINE, xs=(0, 5), ys=(0, 5)))

    # Select only index 1: only ROI 1 changes.
    rm.set_selected_indexes([1])
    assert rm.run_command("set color", "#ff8000") is True
    assert rm.get_roi(0).stroke_color is None
    assert rm.get_roi(1).stroke_color == (255, 128, 0)
    assert rm.get_roi(2).stroke_color is None

    # Deselect all -> applies to all ROIs via get_indexes().
    rm.deselect()
    assert rm.run_command("set line width", "3") is True
    for r in rm.get_rois_as_array():
        assert r.stroke_width == 3.0
        assert r.scale_stroke_width is True

    # Invalid color string decodes to CYAN; invalid width string parses to 0; negative skipped.
    assert rm.run_command("set color", "invalidcolor") is True
    for r in rm.get_rois_as_array():
        assert r.stroke_color == colors.CYAN

    assert rm.run_command("set line width", "-5") is True
    assert rm.get_roi(0).stroke_width == 3.0
    assert rm.run_command("set line width", "notanumber") is True
    assert rm.get_roi(0).stroke_width == 0.0

    # Fill color clears stroke_color on area ROIs, keeps stroke_color on LINE ROIs.
    rm.run_command("set color", "red")
    assert rm.run_command("set fill color", "blue") is True
    assert rm.get_roi(0).fill_color == colors.BLUE
    assert rm.get_roi(0).stroke_color is None
    assert rm.get_roi(1).fill_color == colors.BLUE
    assert rm.get_roi(1).stroke_color is None
    assert rm.get_roi(2).fill_color == colors.BLUE
    assert rm.get_roi(2).stroke_color == colors.RED

    # Subsequent set color clears fill_color (:1574 passes fillColor=null).
    rm.set_selected_indexes([0])
    rm.run_command("set color", "green")
    assert rm.get_roi(0).stroke_color == colors.GREEN
    assert rm.get_roi(0).fill_color is None
    assert rm.get_roi(1).fill_color == colors.BLUE


def test_set_properties_updates_image_roi_shows_all_and_repaints():
    """`RoiManager.java:1601-1621` updates imp.roi, triggers showAll on lw>1, and calls draw."""
    imp = _make_imp()
    draws = []
    imp.repaint_listener = lambda img: draws.append(img)

    rm = roi_manager.RoiManager()
    rm.add_roi(Roi(2, 2, 10, 10))
    imp.set_roi(Roi(2, 2, 10, 10))
    draws.clear()

    rm.run_command("set color", "magenta")
    assert imp.roi.stroke_color == colors.MAGENTA
    assert len(draws) == 1

    # When roi is None, showing_all is False, and line_width > 1 -> showAll(SHOW_ALL)
    # sets imp.overlay (when get_canvas() is None) and repaints.
    imp.delete_roi()
    draws.clear()
    assert imp.overlay is None
    rm.run_command("set line width", "2")
    assert imp.overlay is not None
    assert len(imp.overlay) == 1
    assert len(draws) >= 1


def test_associate_and_usenames_commands():
    """`associate` (:2376-2379) and `usenames` (:2384-2391) update Prefs and redraw."""
    imp = _make_imp()
    draws = []
    imp.repaint_listener = lambda img: draws.append(img)

    rm = roi_manager.RoiManager()
    assert prefs.show_all_slice_only is True
    assert rm.run_command("associate", "false") is True
    assert prefs.show_all_slice_only is False
    assert rm.run_command("associate", "true") is True
    assert prefs.show_all_slice_only is True

    assert prefs.use_names_as_labels is False
    assert rm.run_command("usenames", "true") is True
    assert prefs.use_names_as_labels is True
    assert len(draws) == 0  # labels_state is False

    overlay = rm.new_overlay()
    assert overlay.get_draw_names() is True

    rm.labels_state = True
    assert rm.run_command("usenames", "false") is True
    assert prefs.use_names_as_labels is False
    assert len(draws) == 1
    assert rm.new_overlay().get_draw_names() is False


def test_translate_moves_selected_or_all_and_preserves_type_and_properties():
    """`translate(dx, dy)` (RoiManager.java:2509-2517)."""
    imp = _make_imp()
    draws = []
    imp.repaint_listener = lambda img: draws.append(img)

    rm = roi_manager.RoiManager()
    r_rect = Roi(10, 20, 8, 6, type=RECTANGLE, stroke_color=colors.RED, stroke_width=2.0, name="r1")
    r_oval = Roi(30, 40, 12, 10, type=OVAL, fill_color=colors.BLUE, name="o1", position=3)
    r_poly = Roi(
        5, 5, 10, 10, type=POLYGON, xs=(5, 15, 10), ys=(5, 5, 15),
        stroke_color=colors.GREEN, name="p1",
    )
    rm.add_roi(r_rect)
    rm.add_roi(r_oval)
    rm.add_roi(r_poly)

    # Translate selected subset only (indices 0 and 2).
    rm.set_selected_indexes([0, 2])
    rm.translate(5, -3)

    got0 = rm.get_roi(0)
    got1 = rm.get_roi(1)
    got2 = rm.get_roi(2)

    assert (got0.x, got0.y, got0.width, got0.height) == (15, 17, 8, 6)
    assert got0.type == RECTANGLE
    assert got0.stroke_color == colors.RED
    assert got0.stroke_width == 2.0
    assert got0.name == "r1"

    # Unselected ROI stays put.
    assert (got1.x, got1.y, got1.width, got1.height) == (30, 40, 12, 10)
    assert got1.type == OVAL
    assert got1.fill_color == colors.BLUE
    assert got1.position == 3

    # Polygon vertices also move.
    assert got2.type == POLYGON
    assert got2.xs == (10, 20, 15)
    assert got2.ys == (2, 2, 12)
    assert got2.stroke_color == colors.GREEN
    assert got2.name == "p1"
    assert len(draws) == 1

    # Deselect -> translates all ROIs.
    rm.deselect()
    rm.translate(-2, 4)
    assert (rm.get_roi(0).x, rm.get_roi(0).y) == (13, 21)
    assert (rm.get_roi(1).x, rm.get_roi(1).y) == (28, 44)
    assert rm.get_roi(2).xs == (8, 18, 13)
    assert rm.get_roi(2).ys == (6, 6, 16)
    assert len(draws) == 2

    # Fractional offset now runs via subpixel `Roi.translate` (`B32-4`).
    rm.translate(0.5, 1.0)
    assert rm.get_roi(0).float_bounds()[0] == pytest.approx(13.5)


def test_macro_roi_manager_styling_and_options():
    """End-to-end macro execution via `Interpreter` for Add(color, lw) and options."""
    imp = _make_imp()
    imp.set_roi(Roi(4, 4, 10, 10))

    macro_src = """
    setBatchMode(true);
    roiManager("Add", "red", 2);
    makeRectangle(20, 20, 12, 12);
    roiManager("Add", "#00ff88", 4);
    roiManager("select", 0);
    roiManager("Set Color", "yellow");
    roiManager("Set Line Width", "5");
    roiManager("select", 1);
    roiManager("Set Fill Color", "cyan");
    roiManager("Associate", "false");
    roiManager("UseNames", "true");
    """
    interpreter.Interpreter().run(macro_src)

    rm = roi_manager.get_roi_manager()
    assert rm.get_count() == 2
    assert rm.get_roi(0).stroke_color == colors.YELLOW
    assert rm.get_roi(0).stroke_width == 5.0
    assert rm.get_roi(1).fill_color == colors.CYAN
    assert rm.get_roi(1).stroke_color is None
    assert prefs.show_all_slice_only is False
    assert prefs.use_names_as_labels is True
