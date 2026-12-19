"""Unit and macro-level tests for RoiManager commands (B26-2)."""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    executer,
    generic_dialog,
    image_canvas,
    interpreter,
    macro,
    measurements,
    prefs,
    roi_manager,
    text_panel,
    text_window,
    toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import OVAL, POLYLINE, RECTANGLE, Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_env():
    """Reset IJ1 statics and listeners around each test."""
    saved_fg = toolbar.FOREGROUND_COLOR
    saved_bg = toolbar.BACKGROUND_COLOR
    saved_meas = analyzer.get_measurements()
    WindowManager.reset()
    roi_manager.reset_statics()
    interpreter.Interpreter.instance = None
    prefs.reset()
    analyzer.set_results_table(None)
    analyzer._load_statics()
    macro.set_options(None)
    macro.reset_abort()
    IJ.set_macro_running(False)
    IJ.set_text_panel(None)
    IJ.error_message = None
    generic_dialog.measurer = lambda: (lambda text, font=None: len(text) * 7)
    generic_dialog.show_listener = None
    text_window.show_listener = None
    yield
    toolbar.FOREGROUND_COLOR = saved_fg
    toolbar.BACKGROUND_COLOR = saved_bg
    analyzer.set_measurements(saved_meas)
    analyzer.set_results_table(None)
    analyzer._load_statics()
    IJ.set_text_panel(None)
    IJ.set_macro_running(False)
    IJ.error_message = None
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    text_window.show_listener = None
    macro.set_options(None)
    macro.reset_abort()
    interpreter.Interpreter.instance = None
    roi_manager.reset_statics()
    WindowManager.reset()
    prefs.reset()


def _install_results_window():
    """Install a headless Results TextWindow listener."""
    opened = []

    class _ResultsWin:
        def __init__(self, title, headings, lines, width, height):
            self.title = title
            self.text_panel = text_panel.TextPanel(title)
            if headings:
                self.text_panel.set_column_headings(headings)
            for line in lines:
                self.text_panel.append(line)
            WindowManager.add_window(self)
            opened.append(self)

        def get_title(self):
            return self.title

        def to_front(self):
            pass

        def get_text_panel(self):
            return self.text_panel

        def set_column_headings(self, headings):
            self.text_panel.set_column_headings(headings)

        def update_display(self):
            pass

        def scroll_to_top(self):
            pass

        def append(self, s):
            self.text_panel.append(s)

        def close(self):
            WindowManager.remove_window(self)
            if self.title == "Results":
                IJ.set_text_panel(None)

    text_window.show_listener = _ResultsWin
    return opened


class _HeadlessImageWin:
    """Minimal headless window wrapper exposing an ImageCanvas via get_canvas()."""

    def __init__(self, ic):
        self._ic = ic

    def get_canvas(self):
        return self._ic

    def get_title(self):
        return self._ic.imp.title if self._ic.imp is not None else ""


def _make_imp(name="test.tif", width=32, height=32, slices=1, channels=1, frames=1):
    arr = np.zeros((frames, slices, channels, height, width), dtype=np.uint8)
    imp = ImagePlus.from_array(name, arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def test_pyside6_is_never_imported_by_headless_commands():
    """ADR 0009: ij1/ never imports PySide6 when running B26-2 RoiManager commands."""
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import interpreter, roi_manager, text_panel, text_window, toolbar\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "class _Win:\n"
        "    def __init__(self, title, headings, lines, w, h):\n"
        "        self.title = title\n"
        "        self.tp = text_panel.TextPanel(title)\n"
        "        if headings: self.tp.set_column_headings(headings)\n"
        "        for ln in lines: self.tp.append(ln)\n"
        "        WindowManager.add_window(self)\n"
        "    def get_title(self): return self.title\n"
        "    def to_front(self): pass\n"
        "    def get_text_panel(self): return self.tp\n"
        "    def set_column_headings(self, h): self.tp.set_column_headings(h)\n"
        "    def update_display(self): pass\n"
        "    def scroll_to_top(self): pass\n"
        "    def append(self, s): self.tp.append(s)\n"
        "    def close(self): WindowManager.remove_window(self)\n"
        "text_window.show_listener = _Win\n"
        "arr = np.zeros((1, 2, 1, 32, 32), dtype=np.uint8)\n"
        "arr[0, 0, 0, 2:6, 2:6] = 50\n"
        "arr[0, 1, 0, 2:6, 2:6] = 100\n"
        "imp = ImagePlus.from_array('t.tif', arr)\n"
        "WindowManager.add_image(imp)\n"
        "WindowManager.set_current_image(imp)\n"
        "rm = roi_manager.get_roi_manager()\n"
        "imp.set_roi(Roi(2, 2, 4, 4))\n"
        "rm.run_command('add')\n"
        "rm.set_selected_indexes([0])\n"
        "imp.set_roi(Roi(2, 2, 4, 4))\n"
        "rm.run_command('update')\n"
        "rm.run_command('rename', 'cell_a')\n"
        "rm.run_command('sort')\n"
        "rm.run_command('list')\n"
        "rm.run_command('remove slice info')\n"
        "toolbar.FOREGROUND_COLOR = (255, 255, 255)\n"
        "rm.run_command('draw')\n"
        "rm.run_command('fill')\n"
        "rm.run_command('label')\n"
        "rm.run_command('show all with labels')\n"
        "rm.run_command('show all without labels')\n"
        "imp2 = ImagePlus.from_array('flat.tif', np.zeros((1, 1, 1, 16, 16), dtype=np.uint8))\n"
        "WindowManager.add_image(imp2)\n"
        "WindowManager.set_current_image(imp2)\n"
        "imp2.set_roi(Roi(2, 2, 6, 6))\n"
        "rm.flatten()\n"
        "WindowManager.set_current_image(imp)\n"
        "interpreter.Interpreter().run(\n"
        "    'setBatchMode(true); roiManager(\"multi-measure measure_all one\");'\n"
        ")\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 was imported!'\n"
    )
    res = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr + res.stdout


def test_run_command_verbs_and_ladder_invariants():
    """RUN_COMMAND_VERBS (all 30 verbs) and _RUN_COMMAND_LADDER (empty as of `B30-4`) stay disjoint."""
    verbs = set(roi_manager.RUN_COMMAND_VERBS)
    ladder = set(roi_manager._RUN_COMMAND_LADDER)
    assert verbs.isdisjoint(ladder)
    assert len(verbs) + len(ladder) == 30
    assert ladder == set()
    assert {"and", "or", "combine", "xor"} <= verbs
    assert set(roi_manager.BUTTON_REFUSALS) == set()
    assert set(roi_manager.POPUP_METHODS) == set()


def test_show_all_with_and_without_labels_and_show_overlay():
    """`show all with labels` / `without labels` update states and Overlay.draw_labels."""
    imp = _make_imp()
    ic = image_canvas.ImageCanvas(imp)
    imp.win = _HeadlessImageWin(ic)

    rm = roi_manager.get_roi_manager()
    rm.add_roi(Roi(2, 2, 8, 8))
    rm.add_roi(Roi(12, 12, 6, 6))
    imp.set_roi(Roi(1, 1, 4, 4))

    assert rm.run_command("show all with labels") is True
    assert rm.labels_state is True
    assert rm.show_all_state is True
    assert imp.roi is None
    assert ic.show_all_list is not None
    assert ic.show_all_list.get_draw_labels() is True

    assert rm.run_command("show all without labels") is True
    assert rm.labels_state is False
    assert rm.show_all_state is True
    assert ic.show_all_list is not None
    assert ic.show_all_list.get_draw_labels() is False

    # Macro calls through Interpreter
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("Show All with labels");'
    )
    assert rm.labels_state is True
    assert ic.show_all_list.get_draw_labels() is True

    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("Show All without labels");'
    )
    assert rm.labels_state is False
    assert ic.show_all_list.get_draw_labels() is False

    # OverlayCommands > Show Overlay now completes end-to-end when >1 ROI in manager.
    imp.set_overlay(None)
    executer.run("Show Overlay")
    assert rm.labels_state is True
    assert ic.show_all_list.get_draw_labels() is True


def test_update_clone_and_no_clone_and_error_guards():
    """`update(clone)` (`:622-651`) handles errors, cloning, position, and update2."""
    rm = roi_manager.get_roi_manager()

    # No image open -> error
    assert rm.update(True) is False
    assert IJ.get_error_message() == "There are no images open."

    imp = _make_imp(slices=3)
    imp.set_slice(2)
    # No selection -> error
    assert rm.update(True) is False
    assert IJ.get_error_message() == "The active image does not have a selection."

    # Selection present, nothing selected in list, not showing all -> error
    imp.set_roi(Roi(4, 4, 10, 10))
    assert rm.update(True) is False
    assert IJ.get_error_message() == "Exactly one item in the list must be selected."

    # With canvas show_all_list set, index < 0 succeeds without updating list
    ic = image_canvas.ImageCanvas(imp)
    ic.show_all_list = []
    imp.win = _HeadlessImageWin(ic)
    assert rm.update(True) is True

    # Add an entry, modify selection, update(True) via action_performed("Update")
    rm.add_roi(Roi(1, 1, 5, 5))
    orig_name = rm.get_name(0)
    rm.set_selected_indexes([0])
    new_roi = Roi(8, 9, 12, 14)
    imp.set_roi(new_roi)
    rm.action_performed("Update")

    stored = rm.get_roi(0)
    assert stored is not new_roi  # cloned
    assert stored.bounds_rect() == (8, 9, 12, 14)
    assert stored.name == orig_name
    assert new_roi.name == orig_name
    assert stored.position == 2  # set_position_from_image on slice 2

    # update2 (clone=False) stores the ROI object itself without cloning
    live_roi = Roi(2, 3, 6, 6)
    imp.set_roi(live_roi)
    assert rm.run_command("update2") is True
    assert rm.get_roi(0) is live_roi

    # Macro roiManager("Update")
    imp.set_roi(Roi(5, 5, 7, 7))
    interpreter.Interpreter().run('setBatchMode(true); roiManager("Update");')
    assert rm.get_roi(0).bounds_rect() == (5, 5, 7, 7)


def test_rename_macro_and_prompt_for_name_and_alt_add():
    """`rename` (`:653-680`) and `prompt_for_name` (`:690-699`) via button, macro, and alt-Add."""
    imp = _make_imp(slices=4)
    rm = roi_manager.get_roi_manager()

    # No selection -> error
    assert rm.rename("abc") is False
    assert IJ.get_error_message() == "Exactly one item in the list must be selected."

    rm.add_roi(Roi(4, 4, 8, 8))
    rm.set_selected_indexes([0])
    same_name = rm.get_name(0)
    assert rm.rename(same_name) is False

    # Rename with 14-char slice-prefixed label updates roi.position when not hyperstack
    imp.set_roi(Roi(4, 4, 8, 8))
    assert rm.run_command("rename", "0003-0008-0008") is True
    assert rm.get_name(0) == "0003-0008-0008"
    assert rm.get_roi(0).name == "0003-0008-0008"
    assert rm.get_roi(0).position == 3
    assert imp.roi.name == "0003-0008-0008"
    assert rm.get_selected_index() == 0

    # Rename... button opens GenericDialog("ROI Manager") with "Rename As:"
    seen = []

    def _ok_listener(gd):
        seen.append(gd.title)
        gd.string_field[0].text = "from_dialog"
        gd.was_canceled = False

    generic_dialog.show_listener = _ok_listener
    rm.action_performed("Rename...")
    assert seen == ["ROI Manager"]
    assert rm.get_name(0) == "from_dialog"

    # Canceled Rename... leaves name unchanged
    def _cancel_listener(gd):
        gd.was_canceled = True

    generic_dialog.show_listener = _cancel_listener
    rm.action_performed("Rename...")
    assert rm.get_name(0) == "from_dialog"

    # Alt-click Add reaches prompt_for_name
    def _alt_add_listener(gd):
        gd.string_field[0].text = "alt_named"
        gd.was_canceled = False

    generic_dialog.show_listener = _alt_add_listener
    imp.set_roi(Roi(10, 10, 4, 4))
    assert rm.add(False, True) is True
    assert rm.get_name(1) == "alt_named"

    # Macro roiManager("Rename", ...)
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("select", 1); roiManager("Rename", "macro_name");'
    )
    assert rm.get_name(1) == "macro_name"


def test_flatten_button_and_errors():
    """`flatten()` (`:1645-1654`) checks image/overlay/ROI and runs Flatten."""
    rm = roi_manager.get_roi_manager()

    # No image open -> IJ.noImage()
    rm.flatten()
    assert IJ.get_error_message() == "There are no images open"

    # Image with canvas and no overlay/ROI/showAll -> error
    imp = _make_imp(name="src.tif", width=24, height=24)
    ic = image_canvas.ImageCanvas(imp)
    imp.win = _HeadlessImageWin(ic)
    IJ.error_message = None
    rm.action_performed("Flatten [F]")
    assert IJ.get_error_message() == "Image does not have an overlay or ROI"

    # With ROI on image -> Flatten [F] produces RGB ImagePlus
    imp.set_roi(Roi(4, 4, 8, 8))
    rm.action_performed("Flatten [F]")
    flat = WindowManager.current_image
    assert flat is not imp
    assert flat.bit_depth() == 24
    assert flat.title == "src-1.tif"


def test_sort_case_insensitive_and_empty():
    """`sort()` (`:1802-1818`) sorts labels case-insensitively and preserves parallel ROIs."""
    rm = roi_manager.get_roi_manager()
    rm.sort()  # empty no-op
    assert rm.get_count() == 0

    for idx, name in enumerate(("zeta", "Beta", "alpha", "beta2")):
        rm.add_roi(Roi(idx, idx, 2, 2, name=name))
    rm.set_selected_indexes([0, 2])

    assert rm.run_command("sort") is True
    assert rm.list_model == ["alpha", "Beta", "beta2", "zeta"]
    assert [r.x for r in rm.get_rois_as_array()] == [2, 1, 3, 0]
    assert rm.get_selected_indexes() == []

    # Action and macro entry points
    rm.add_roi(Roi(9, 9, 2, 2, name="aardvark"))
    rm.action_performed("Sort")
    assert rm.list_model[0] == "aardvark"

    rm.add_roi(Roi(10, 10, 2, 2, name="AAA"))
    interpreter.Interpreter().run('setBatchMode(true); roiManager("Sort");')
    assert rm.list_model[0] == "AAA"


def test_list_rois_opens_table():
    """`list_rois()` (`:1034-1039`) shows Overlay Elements table for manager ROIs."""
    opened = _install_results_window()
    _make_imp(name="cells.tif")
    rm = roi_manager.get_roi_manager()
    rm.add_roi(Roi(2, 3, 4, 5, type=RECTANGLE, name="r1"))
    rm.add_roi(Roi(6, 7, 8, 9, type=OVAL, name="o1"))

    assert rm.run_command("list") is True
    assert len(opened) == 1
    win = opened[0]
    assert win.get_title() == "Overlay Elements of cells.tif"
    tp = win.get_text_panel()
    assert tp.get_line_count() == 2
    assert "r1" in tp.get_line(0)
    assert "Rectangle" in tp.get_line(0)
    assert "o1" in tp.get_line(1)
    assert "Oval" in tp.get_line(1)

    # Popup item and macro reuse the existing TextWindow
    rm.action_performed("List")
    assert tp.get_line_count() == 2
    interpreter.Interpreter().run('setBatchMode(true); roiManager("List");')
    assert tp.get_line_count() == 2


def test_remove_positions_channel_slice_frame_and_dialog():
    """`remove_positions` (`:1828-1897`) strips slice label prefixes and clears C/Z/T."""
    rm = roi_manager.get_roi_manager()
    rm.remove_positions(roi_manager.SLICE)  # empty no-op

    imp = _make_imp(slices=3)
    imp.set_slice(2)
    imp.set_roi(Roi(4, 4, 8, 8))
    rm.run_command("add")
    assert rm.get_name(0) == "0002-0008-0008"
    assert rm.get_roi(0).position == 2

    assert rm.run_command("remove slice info") is True
    assert rm.get_name(0) == "0008-0008"
    assert rm.get_roi(0).name == "0008-0008"
    assert rm.get_roi(0).position == 0

    # Hyperstack ROI positions
    hs_imp = _make_imp(name="hs.tif", channels=2, slices=3, frames=4)
    r_hs = Roi(1, 1, 4, 4, name="hs_roi")
    r_hs.set_position(2, 3, 4)
    rm.add_roi(r_hs)
    rm.set_selected_indexes([1])

    assert rm.run_command("remove channel info") is True
    assert (rm.get_roi(1).c_position(), rm.get_roi(1).z_position(),
            rm.get_roi(1).t_position()) == (0, 3, 4)

    interpreter.Interpreter().run('setBatchMode(true); roiManager("Remove Frame Info");')
    assert (rm.get_roi(1).c_position(), rm.get_roi(1).z_position(),
            rm.get_roi(1).t_position()) == (0, 3, 0)

    # Remove Positions... dialog on hyperstack:
    # Interactive click hits GenericDialog's unbuilt GridBagLayout column-growth pass;
    # with macro options set, show_dialog skips layout() and parses the checkboxes.
    r_hs2 = rm.get_roi(1)
    r_hs2.set_position(2, 3, 4)
    WindowManager.set_current_image(hs_imp)
    from pyfiji.ij1 import generic_dialog as gd_mod

    seen = []
    saved_listener = gd_mod.show_listener
    saved_measurer = gd_mod.measurer
    gd_mod.measurer = lambda: (lambda text, font=None: len(text) * 7)
    gd_mod.show_listener = lambda gd: (seen.append((gd.title, gd.client_size)),
                                       setattr(gd, "was_canceled", True))
    try:
        rm.action_performed("Remove Positions...")
    finally:
        gd_mod.show_listener = saved_listener
        gd_mod.measurer = saved_measurer
    assert len(seen) == 1 and seen[0][1][0] > 0 and seen[0][1][1] > 0

    macro.set_options("channels frames")
    try:
        rm.action_performed("Remove Positions...")
    finally:
        macro.set_options(None)
    assert (rm.get_roi(1).c_position(), rm.get_roi(1).z_position(),
            rm.get_roi(1).t_position()) == (0, 3, 0)


def test_draw_fill_label_and_polyline_fallback():
    """`draw_or_fill` (`:1465-1507`) renders DRAW, FILL, LABEL, and polyline fallback."""
    toolbar.FOREGROUND_COLOR = (200, 200, 200)
    toolbar.BACKGROUND_COLOR = (0, 0, 0)
    imp = _make_imp(width=32, height=32, slices=2)
    rm = roi_manager.get_roi_manager()

    # ROI 0: 12x12 rectangle at (2, 2) on slice 1
    r_rect = Roi(2, 2, 12, 12, type=RECTANGLE)
    r_rect.set_position(1)
    rm.add_roi(r_rect)

    # Show All is active before Draw; draw_or_fill turns it off
    rm.run_command("show all")
    assert rm.show_all_state is True

    rm.set_selected_indexes([0])
    assert rm.run_command("draw") is True
    assert rm.show_all_state is False
    assert imp.locked is False
    p1 = imp.plane(1, 1, 1)
    # Outline pixels are drawn; interior remains 0
    assert p1[2, 2] == 200
    assert p1[2, 14] == 200
    assert p1[14, 2] == 200
    assert p1[8, 8] == 0

    # Fill rectangle on slice 2
    p1[...] = 0
    r_rect2 = Roi(2, 2, 4, 4, type=RECTANGLE)
    r_rect2.set_position(2)
    rm.add_roi(r_rect2)
    rm.set_selected_indexes([1])
    rm.action_performed("Fill")
    p2 = imp.plane(1, 2, 1)
    assert np.all(p2[2:6, 2:6] == 200)
    assert p2[1, 1] == 0

    # Polyline with FILL falls back to DRAW (:1481-1482)
    p1[...] = 0
    r_poly = Roi(10, 10, 8, 8, type=POLYLINE, xs=(10, 18), ys=(10, 10))
    r_poly.set_position(1)
    rm.add_roi(r_poly)
    rm.set_selected_indexes([2])
    assert rm.run_command("fill") is True
    assert np.all(p1[10, 10:19] == 200)
    assert p1[12, 14] == 0

    # Label mode draws outline + label box/glyphs
    p1[...] = 0
    rm.set_selected_indexes([0])
    interpreter.Interpreter().run('setBatchMode(true); roiManager("Label");')
    assert p1[2, 2] == 200
    # Label "1" is drawn near center (8, 8) so interior pixels become non-zero
    assert np.any(p1[4:13, 4:13] > 0)


def test_multi_measure_wide_stacked_append_and_dialog():
    """`multi_measure` (`:1085-1266`) supports wide/stacked tables, append, dialog, and API."""
    opened = _install_results_window()
    arr = np.zeros((1, 3, 1, 16, 16), dtype=np.uint8)
    arr[0, 0, 0, 1:3, 1:3] = 10
    arr[0, 0, 0, 6:9, 6:9] = 20
    arr[0, 1, 0, 1:3, 1:3] = 30
    arr[0, 1, 0, 6:9, 6:9] = 40
    arr[0, 2, 0, 1:3, 1:3] = 50
    arr[0, 2, 0, 6:9, 6:9] = 60
    imp = ImagePlus.from_array("mm.tif", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    analyzer.set_measurements(measurements.AREA | measurements.MEAN)

    rm = roi_manager.get_roi_manager()
    rm.add_roi(Roi(1, 1, 2, 2, name="rA"))
    rm.add_roi(Roi(6, 6, 3, 3, name="rB"))

    # 1. One row per slice across all 3 slices (wide table)
    imp.set_slice(2)
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("multi-measure measure_all one");'
    )
    rt = analyzer.get_results_table()
    assert rt.size() == 3
    assert list(rt.get_column("Area(rA)")) == [4.0, 4.0, 4.0]
    assert list(rt.get_column("Mean(rA)")) == [10.0, 30.0, 50.0]
    assert list(rt.get_column("Area(rB)")) == [9.0, 9.0, 9.0]
    assert list(rt.get_column("Mean(rB)")) == [20.0, 40.0, 60.0]
    assert imp.current_slice == 2
    assert imp.roi is None  # Select None when >1 ROI
    assert imp.locked is False
    assert len(opened) >= 1

    # 2. Append to wide table
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("multi-measure one append");'
    )
    rt = analyzer.get_results_table()
    assert rt.size() == 4
    assert list(rt.get_column("Mean(rA)")) == [10.0, 30.0, 50.0, 30.0]

    # 3. Stacked table (onePerSlice=False) with measure_all and Slice column
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("multi-measure measure_all");'
    )
    rt2 = analyzer.get_results_table()
    assert rt2.size() == 6
    assert list(rt2.get_column("Slice")) == [1.0, 1.0, 2.0, 2.0, 3.0, 3.0]
    assert list(rt2.get_column("Mean")) == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]
    assert imp.current_slice == 2

    # 4. Append to stacked table (without measure_all -> measures current slice only, 2 rows)
    interpreter.Interpreter().run(
        'setBatchMode(true); roiManager("multi-measure append");'
    )
    rt2 = analyzer.get_results_table()
    assert rt2.size() == 8

    # 5. Public Python API multi_measure(imp) respects static _measure_all
    rt_single = rm.multi_measure(imp)
    assert rt_single.size() == 1
    assert list(rt_single.get_column("Mean(rA)")) == [30.0]
    assert imp.roi is None

    # 6. Multi Measure dialog via action_performed("Multi Measure"):
    # Interactive click hits GenericDialog's GridBagLayout column-growth pass and unlocks imp.
    from pyfiji.ij1 import generic_dialog as gd_mod

    seen_mm = []
    saved_listener = gd_mod.show_listener
    saved_measurer = gd_mod.measurer
    gd_mod.measurer = lambda: (lambda text, font=None: len(text) * 7)
    gd_mod.show_listener = lambda gd: (seen_mm.append((gd.title, gd.client_size)),
                                       setattr(gd, "was_canceled", True))
    try:
        rm.action_performed("Multi Measure")
    finally:
        gd_mod.show_listener = saved_listener
        gd_mod.measurer = saved_measurer
    assert len(seen_mm) == 1 and seen_mm[0][1][0] > 0 and seen_mm[0][1][1] > 0
    assert imp.locked is False

    # Macro-options-driven GenericDialog skips layout and sets Measure all + One row per slice.
    macro.set_options("measure one")
    try:
        rm.action_performed("Multi Measure")
    finally:
        macro.set_options(None)
    rt_dlg = analyzer.get_results_table()
    assert rt_dlg.size() == 3
    assert list(rt_dlg.get_column("Mean(rB)")) == [20.0, 40.0, 60.0]

    # Now static _measure_all is True, so multi_measure(imp) measures all 3 slices
    rt_api = rm.multi_measure(imp)
    assert rt_api.size() == 3
    assert list(rt_api.get_column("Mean(rA)")) == [10.0, 30.0, 50.0]
    assert imp.roi is None
