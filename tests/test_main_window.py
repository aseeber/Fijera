"""The one measurement the toolkit decision rests on.

ADR 0002 chose Qt partly because its menu bar, unlike Tk's and wx's, is
*tunable*: Qt's default QMenuBar item padding forces the main window to 723 px
against ij1's 609, and the two-line stylesheet in pyfiji.ui.main_window brings it
back to exactly 609. That number is the evidence for the whole choice, and a
stylesheet edit could silently undo it, so it is asserted here rather than left to
a screenshot nobody re-takes.

Widgets are constructed but never shown, so this displays nothing.

The width assertion needs a real font database — see the `real_fonts` fixture in
conftest.py, and the note there about why the offscreen platform cannot provide one.
"""
import pytest

pytest.importorskip("PySide6")

from pyfiji import fiji_menubar, fiji_status_bar          # noqa: E402
from pyfiji.ij1.toolbar import TOOLBAR_H, TOOLBAR_W      # noqa: E402
from pyfiji.ui.main_window import MainWindow              # noqa: E402


def test_main_window_client_width_matches_ij1(real_fonts):
    win = MainWindow()
    assert win.width() == TOOLBAR_W == 609


def test_main_window_client_height_is_the_three_rows_it_should_be(real_fonts):
    """609x77, and every term of the 77 is measured (#19).

    PyFiji's client area necessarily *includes* the menu bar, where Fiji's excludes
    it — a native menu bar is non-client on Windows. So this does not disagree with
    Fiji's 609x57: it is that 57 plus the 20 px a native menu bar occupies above it.
    Asserted as a sum rather than as the literal 77, so a change to any one row says
    which row moved.
    """
    win = MainWindow()
    assert (fiji_menubar.FOOTPRINT_H, TOOLBAR_H, fiji_status_bar.STATUS_H) == (20, 31, 26)
    assert win.height() == (fiji_menubar.FOOTPRINT_H + TOOLBAR_H
                            + fiji_status_bar.STATUS_H) == 77


def test_menu_bar_fits_inside_the_toolbar_width(real_fonts):
    """The stylesheet's actual job. Without it the hint exceeds 609 and the
    window grows to fit the menu bar rather than the toolbar."""
    win = MainWindow()
    assert win.menubar.sizeHint().width() <= TOOLBAR_W


def test_toolbar_widget_is_exactly_the_transcribed_size(app):
    win = MainWindow()
    assert (win.toolbar.width(), win.toolbar.height()) == (609, 31)


def test_all_eight_top_level_menus_are_present(app):
    win = MainWindow()
    titles = [a.text() for a in win.menubar.actions()]
    assert titles == ["File", "Edit", "Image", "Process", "Analyze",
                      "Plugins", "Window", "Help"]


def test_menu_bar_is_drawn_by_qt_not_native(app):
    """The one knowing divergence in ADR 0002, asserted so it stays a documented
    choice rather than becoming a surprise. A native Win32 menu bar would not be
    a child widget with a height of its own."""
    win = MainWindow()
    assert win.menubar.height() > 0
    assert win.menubar.parent() is win


def test_the_tenth_checkbox_is_not_swept_by_the_type_update(app):
    """`Menus.updateMenus` (`Menus.java:1234-1290`) clears ij1's **nine named fields** —
    `gray8Item` through `HSB32Item` — and sets one from the current image's type.
    `Help ▸ Examples ▸ Autorun Examples` is the tenth `CheckboxMenuItem` in the tree and is
    not among them, so a type change must not touch it.

    **This is the bug #70 exposed by building the tenth.** `_fill` read `item.checkbox` to
    decide both *"make this checkable"* and *"put it in the type map"*, and until there was a
    checkbox outside `Image ▸ Type` the two questions had the same answer. Mutation testing
    kept it honest: dropping the `menus.type_items()` test survived everything else.
    """
    from pyfiji.ij1 import imagej, menus, prefs
    win = MainWindow()
    assert set(win._type_actions) == set(menus.type_items())
    assert len(win._type_actions) == 9
    assert "Autorun Examples" not in win._type_actions

    autorun = [a for a in _all_actions(win) if a.text() == "Autorun Examples"]
    assert len(autorun) == 1
    autorun = autorun[0]
    assert autorun.isCheckable()
    # Set it, then show a 16-bit image's type: ij1 would leave it alone.
    imagej.item_state_changed("Autorun Examples", True)
    autorun.setChecked(True)
    win._check_type_row("16-bit")
    assert autorun.isChecked() is True
    assert win._type_actions["16-bit"].isChecked() is True
    assert win._type_actions["8-bit"].isChecked() is False
    prefs.reset()


def _all_actions(win):
    """Every leaf `QAction` on the bar, for a test that has to find one row by label."""
    out = []

    def walk(menu):
        for act in menu.actions():
            if act.isSeparator():
                continue
            sub = act.menu()
            walk(sub) if sub is not None else out.append(act)

    for act in win.menubar.actions():
        if act.menu() is not None:
            walk(act.menu())
    return out


# --------------------------------------------------------------------------
# The image canvas's right-click popup (#72)
# --------------------------------------------------------------------------

def _canvas(win):
    """One image window on `win`, and its canvas. Built, registered, never shown."""
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus
    imp = ImagePlus("popup.tif", np.zeros((8, 8), np.uint8))
    win.open_image(imp, show=False)
    return win.image_windows[-1].canvas


def _press(canvas, button):
    """A press at canvas (4, 5), carrying the global point the handler reads.

    Both positions, deliberately: `mousePressEvent` uses `globalPosition()` for the popup
    and `position()` for the drag anchor, and a synthetic event built with only one of them
    would let either be read as the other without failing.
    """
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    local = QPointF(4, 5)
    at = canvas.mapToGlobal(QPoint(4, 5))
    return QMouseEvent(QEvent.Type.MouseButtonPress, local, QPointF(at),
                       button, button, Qt.KeyboardModifier.NoModifier)


def test_the_window_installs_a_popup_and_it_is_ij1s_props_one_with_no_install(app):
    """`ImageJ.java:164`'s statement, in the order `ImageJ` has it.

    With no install nothing declares a `Popup Menu`, so what stands is ij1's props-built
    popup: eleven rows, ten named and one separator. A `MainWindow` that reached
    `install_popup_menu` *after* the macro set would show these on the team's install too —
    a divergence no count would catch — so the order is asserted through its outcome.
    """
    from pyfiji.ij1 import menus
    win = MainWindow()
    popup = menus.popup_menu()
    assert popup is not None, "the window installs one, as ImageJ's constructor does"
    assert popup.item_count == 11
    assert [i.label for i in popup.items][:3] == [
        "Show Info...", "Properties...", "Rename..."]
    qt = win.image_popup()
    assert len([a for a in qt.actions() if not a.isSeparator()]) == 10
    assert [a.isSeparator() for a in qt.actions()].count(True) == 1
    assert [a.text() for a in qt.actions()][:2] == ["Show Info...", "Properties..."]


def test_the_popup_widget_is_built_once_and_kept(app):
    """`Menus.popup` is a single static (`Menus.java:53`) and every canvas shows *it*.

    Two widgets would be two objects where ij1 has one, and `installPopupMenu`'s
    `removeAll()` would then edit whichever half a caller happened to be holding.
    """
    win = MainWindow()
    assert win.image_popup() is win.image_popup()


def test_a_right_button_press_raises_the_popup_and_starts_no_selection(app, monkeypatch):
    """`ImageCanvas.mousePressed`'s first branch (`:1127-1131`), and it **returns**.

    Driven through the canvas's own handler with a synthetic event: what is under test is
    the branch and its early return, so the assertions are that the popup was asked for at
    the right *screen* point and that no drag anchor was left behind.
    """
    from PySide6.QtCore import QPoint, Qt
    win = MainWindow()
    canvas = _canvas(win)
    asked = []
    monkeypatch.setattr(win, "show_image_popup",
                        lambda c, x, y: asked.append((c, x, y)))
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    at = canvas.mapToGlobal(QPoint(4, 5))
    assert asked == [(canvas, at.x(), at.y())]
    assert canvas._drag_from is None, "a popup click must not anchor a selection"


def test_a_left_button_press_still_anchors_a_selection(app, monkeypatch):
    """The other side of the same branch: the popup arm must not swallow the ROI drag."""
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _canvas(win)
    asked = []
    monkeypatch.setattr(win, "show_image_popup",
                        lambda c, x, y: asked.append((c, x, y)))
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    assert asked == []
    assert canvas._drag_from is not None
    # A press that is never released leaves the long-click timer armed (#104), and a live
    # timer outliving its test raised a real popup on somebody's desktop 1000 ms later —
    # `Windows fatal exception: code 0x8001010d`. Release, as a real mouse does.
    canvas.mouseReleaseEvent(_press(canvas, Qt.LeftButton))


def test_the_magnifier_is_the_one_tool_with_no_popup(app, monkeypatch):
    """`toolID!=Toolbar.MAGNIFIER` (`:1128`), through the real toolbar widget.

    The gate needs the strip index turned into ij1's tool id — the magnifier is index 9 and
    id 11 — so this exercises `toolbar.tool_id` as well as the predicate. With the
    magnifier selected a right click zooms *out* in ij1 instead, which is why that one tool
    has its own use for the button.
    """
    from PySide6.QtCore import Qt
    from pyfiji.ij1 import toolbar as ij1_toolbar
    win = MainWindow()
    canvas = _canvas(win)
    asked = []
    monkeypatch.setattr(win, "show_image_popup",
                        lambda c, x, y: asked.append((c, x, y)))
    assert ij1_toolbar.tool_id(9) == ij1_toolbar.MAGNIFIER == 11
    win.toolbar.current = 9
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    assert asked == []
    win.toolbar.current = 0
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    assert len(asked) == 1
    # **The magnifier's press falls through to the long click**, which is ij1's own
    # behaviour and not an oversight: `:1243`'s timer is scheduled after the tool switch,
    # and the only tool the timer excludes at fire time is the **hand** (`:1266`). So a
    # magnifier long-press does raise a popup in ij1. Released here for the reason the
    # left-press test above is — see `test_no_test_leaves_the_long_click_armed`.
    canvas.mouseReleaseEvent(_press(canvas, Qt.RightButton))


def test_showing_the_popup_records_the_canvas_that_raised_it(app, monkeypatch):
    """`add(popup)` (`:1331`) — the re-parent both listeners read the image back off.

    ij1 asks the popup for its parent and casts it to an `ImageCanvas`
    (`ImageJ.java:370-372`, `MacroRunner.java:151-155`); `_popup_parent` is that parent.
    The `popup_at` call is intercepted because showing a QMenu installs a pointer grab, and
    the placement it would use is asserted in `test_menu_popup_vs_fiji.py`.
    """
    win = MainWindow()
    canvas = _canvas(win)
    raised = []
    monkeypatch.setattr(win.image_popup(), "popup_at",
                        lambda x, y: raised.append((x, y)))
    win.show_image_popup(canvas, 700, 400)
    assert raised == [(700, 400)]
    assert win._popup_parent is canvas


def test_a_props_popup_row_runs_against_the_image_it_was_raised_over(app, monkeypatch):
    """`ImageJ.actionPerformed`'s popup arm (`:369-373`) — the only place in the whole
    program that passes `Executer` an image.

    So a popup command acts on the image the popup was raised over rather than on whatever
    window happens to be current, and `do_command`'s `imp` parameter finally has a caller.
    """
    from pyfiji.ij1 import executer, menus
    win = MainWindow()
    canvas = _canvas(win)
    sent = []
    monkeypatch.setattr(executer, "do_command",
                        lambda label, imp=None: sent.append((label, imp)))
    win._popup_parent = canvas
    item = next(i for i in menus.popup_menu().items if i.label == "Rename...")
    assert item.listener == menus.LISTENER_IMAGEJ
    win._run_popup_row(item)
    assert sent == [("Rename...", canvas.imp)]


def test_a_macro_popup_row_reports_the_missing_interpreter_and_does_not_raise(app):
    """The macro arm, and it must not raise into a Qt event handler.

    ij1's `MacroInstaller.actionPerformed` starts a `MacroRunner`, so nothing propagates to
    its caller either. PyFiji's refusal is immediate, so it is reported through
    `executer.report_shortfall` — the same two sentences `Executer._run_reporting` uses on a
    command thread, which is the whole reason that function was split out.
    """
    from pyfiji.ij1 import macro_installer, menus
    win = MainWindow()
    canvas = _canvas(win)
    status, logged = [], []
    win.marshal.status.connect(status.append)
    win.marshal.log.connect(logged.append)
    menus.macro_names().append("Popup Menu")
    win._popup_parent = canvas
    item = menus.MenuItem("Capture Screen ", listener=macro_installer.LISTENER)
    assert win._run_popup_row(item) is None                    # returns, does not raise
    assert any("Capture Screen " in s for s in status), status
    assert any("macro interpreter" in s for s in logged), logged


# --------------------------------------------------------------------------
# The ROI popup, and the long press — the second and fourth doors (#104)
# --------------------------------------------------------------------------

def _roi_canvas(win, box=(2, 2, 4, 4)):
    """A canvas with a selection, so the ROI arm is reachable."""
    canvas = _canvas(win)
    canvas.roi = box
    return canvas


def test_the_roi_popup_is_eight_rows_and_three_send_something_else(app):
    """The widget's own rows, so what the survey walks is what is asserted. `data()` is
    `getActionCommand()` and it is what a click sends."""
    win = MainWindow()
    canvas = _roi_canvas(win)
    popup = win.roi_popup(canvas)
    acts = popup.actions()
    assert len(acts) == 8
    assert not any(a.isSeparator() for a in acts)
    assert [a.text() for a in acts] == [
        "ROI Properties... ", "Roi Defaults...", "Add to Overlay",
        "Add to ROI Manager", "Duplicate...", "Fit Spline", "Create Mask", "Measure"]
    assert [(a.text(), a.data()) for a in acts if a.data() != a.text()] == [
        ("ROI Properties... ", "Properties... "),
        ("Add to Overlay", "Add Selection..."),
        ("Add to ROI Manager", "Add to Manager")]


def test_the_roi_popup_is_one_per_canvas_where_the_image_popup_is_one_per_program(app):
    """`Menus.popup` is a static and `roiPopupMenu` is an instance field
    (`ImageCanvas.java:53` against `:90`), so two canvases share one of the first and
    have one each of the second."""
    win = MainWindow()
    a, b = _roi_canvas(win), _roi_canvas(win)
    assert a is not b
    assert win.roi_popup(a) is win.roi_popup(a)
    assert win.roi_popup(a) is not win.roi_popup(b)
    assert win.image_popup() is win.image_popup()


def test_a_right_click_inside_the_selection_gets_the_roi_popup(app, monkeypatch):
    """Through the canvas's own handler, so `popup_for`'s gate, `offScreenX` and the
    screen point are all in the path."""
    from PySide6.QtCore import QPoint, Qt
    win = MainWindow()
    canvas = _roi_canvas(win, (0, 0, 8, 8))
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append(("roi", x, y)))
    monkeypatch.setattr(win, "show_image_popup",
                        lambda c, x, y: asked.append(("image", x, y)))
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    at = canvas.mapToGlobal(QPoint(4, 5))
    assert asked == [("roi", at.x(), at.y())]


def test_a_right_click_outside_the_selection_gets_the_image_popup(app, monkeypatch):
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _roi_canvas(win, (6, 6, 2, 2))       # the press at (4, 5) misses it
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append("roi"))
    monkeypatch.setattr(win, "show_image_popup", lambda c, x, y: asked.append("image"))
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    assert asked == ["image"]


def test_alt_inside_the_selection_reaches_the_image_popup_instead(app, monkeypatch):
    """`!(e.isAltDown()||e.isShiftDown())` (`:1320`), through a real modifier on a real
    event rather than through the rule's own argument."""
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    win = MainWindow()
    canvas = _roi_canvas(win, (0, 0, 8, 8))
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append("roi"))
    monkeypatch.setattr(win, "show_image_popup", lambda c, x, y: asked.append("image"))
    at = canvas.mapToGlobal(QPoint(4, 5))
    canvas.mousePressEvent(QMouseEvent(
        QEvent.Type.MouseButtonPress, QPointF(4, 5), QPointF(at),
        Qt.RightButton, Qt.RightButton, Qt.KeyboardModifier.AltModifier))
    assert asked == ["image"]


def test_a_roi_popup_row_acts_on_the_front_image_and_not_the_canvas_that_was_clicked(
        app, monkeypatch):
    """#104's measured divergence, reproduced through ij1's own test rather than as a
    special case: `item.getParent()==Menus.getPopupMenu()` is false for these rows, so
    `imp` is null and `Executer` falls back to the current image.

    The **control** is in the same test, because the claim is a difference: a row of the
    *image* popup, dispatched with the same canvas, does get the canvas's image.
    """
    from pyfiji.ij1 import image_canvas, menus
    win = MainWindow()
    canvas = _roi_canvas(win)
    sent = []
    monkeypatch.setattr("pyfiji.ij1.executer.do_command",
                        lambda cmd, imp=None: sent.append((cmd, imp)))
    win._run_popup_row(image_canvas.roi_popup_menu().items[7], canvas)
    assert sent == [("Measure", None)]
    sent.clear()
    image_row = next(i for i in menus.popup_menu().items if not i.separator)
    win._run_popup_row(image_row, canvas)
    assert sent == [(image_row.label, canvas.imp)]


def test_a_roi_popup_row_sends_its_action_command_and_not_its_label(app, monkeypatch):
    """`String cmd = e.getActionCommand()` (`ImageJ.java:358`). `Add to Overlay` is not a
    command anywhere; `Add Selection...` is."""
    from pyfiji.ij1 import executer, image_canvas
    win = MainWindow()
    canvas = _roi_canvas(win)
    sent = []
    monkeypatch.setattr("pyfiji.ij1.executer.do_command",
                        lambda cmd, imp=None: sent.append(cmd))
    win._run_popup_row(image_canvas.roi_popup_menu().items[2], canvas)
    assert sent == ["Add Selection..."]
    assert "Add to Overlay" not in executer.COMMANDS
    assert "Add Selection..." in executer.COMMANDS


def test_all_eight_roi_popup_rows_answer_and_none_of_them_is_a_dead_row(app):
    """Two different questions, and this surface passes both — which is what makes it the
    cheapest of the three to finish.

    *In the table* is `Menus.getCommands()`, i.e. is there a command by that name at all.
    The image popup has a row that fails this: `Duplicate Image...`, which ij1 renamed and
    never edited out of `IJ_Props.txt`, so ij1 itself answers *"Unrecognized command"*.

    *Answers* is `executer.answers`, i.e. does PyFiji have a mechanism behind it. Eight of
    eight, because every one of these commands is a second door onto a bar row this repo
    already built — so the surface adds eight leaves and no silent rows. Asserted as
    eight rather than as "all", so a row that stopped answering names itself.
    """
    from pyfiji.ij1 import executer, image_canvas, menus
    MainWindow()
    commands = [image_canvas.popup_item_command(i)
                for i in image_canvas.roi_popup_menu().items]
    assert [c for c in commands if c not in menus.get_commands()] == []
    assert sum(1 for c in commands if executer.answers(c)) == 8
    # The contrast, in the same test, because "none is dead" is only a claim if a dead one
    # is reachable to compare against.
    assert "Duplicate Image..." not in menus.get_commands()


# ---- the fourth door ----

def test_a_left_press_schedules_the_long_click_and_a_release_cancels_it(app):
    """`mousePressed`'s tail (`:1243-1269`) against `mouseReleased`'s first statement
    (`:1600-1602`). Without the cancel every press would raise a popup a second later,
    which is the difference between a long click and a click."""
    from PySide6.QtCore import Qt
    from pyfiji.ij1 import image_canvas
    win = MainWindow()
    canvas = _canvas(win)
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    assert canvas._press_timer.isActive()
    assert canvas._press_timer.interval() == image_canvas.LONG_CLICK_DELAY_MS == 1000
    canvas.mouseReleaseEvent(_press(canvas, Qt.LeftButton))
    assert not canvas._press_timer.isActive()


def test_a_right_press_schedules_nothing_because_it_returned_first(app, monkeypatch):
    """The popup branch returns at `:1131`, before the timer is scheduled."""
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _canvas(win)
    monkeypatch.setattr(win, "show_image_popup", lambda c, x, y: None)
    canvas.mousePressEvent(_press(canvas, Qt.RightButton))
    assert canvas._press_timer is None


def test_the_long_click_fires_on_an_unchanged_selection_and_keeps_it(app, monkeypatch):
    """Driven by calling the timer's body, not by waiting a second: what is under test is
    the wiring between the snapshot and the rule."""
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _roi_canvas(win, (0, 0, 8, 8))
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append("roi"))
    monkeypatch.setattr(win, "show_image_popup", lambda c, x, y: asked.append("image"))
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    canvas._long_click()
    assert asked == ["roi"], "the press was inside the selection"
    assert canvas.roi == (0, 0, 8, 8), "an existing selection is not deleted"


def test_the_long_click_deletes_a_selection_the_press_itself_made(app, monkeypatch):
    """`if (roi1==null) imp.deleteRoi()` (`:1265`) — the snapshot was empty and what the
    drag left is degenerate, so it is tidied away *and* the popup is raised."""
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _canvas(win)
    asked = []
    monkeypatch.setattr(win, "show_image_popup", lambda c, x, y: asked.append("image"))
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    canvas.roi = (4, 5, 0, 0)                   # a press that moved nowhere
    canvas._long_click()
    assert canvas.roi is None
    assert asked == ["image"]


def test_a_cursor_that_moved_between_press_and_fire_raises_nothing(app, monkeypatch):
    """`getCursorLoc` is in **image** coordinates, so this is the canvas's `_cursor` and
    not a screen point."""
    from PySide6.QtCore import Qt
    win = MainWindow()
    canvas = _roi_canvas(win, (0, 0, 8, 8))
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append("roi"))
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    canvas._cursor = (canvas._cursor[0] + 1, canvas._cursor[1])
    canvas._long_click()
    assert asked == []


def test_the_long_click_reads_the_press_point_and_not_a_live_qt_event(app, monkeypatch):
    """A `QMouseEvent` is Qt's for the duration of the handler only, and this fires a
    second later — so the press is captured as six numbers. Asserted by driving the timer
    after the event object is long gone and checking the popup still lands on the point."""
    from PySide6.QtCore import QPoint, Qt
    win = MainWindow()
    canvas = _roi_canvas(win, (0, 0, 8, 8))
    asked = []
    monkeypatch.setattr(win, "show_roi_popup", lambda c, x, y: asked.append((x, y)))
    canvas.mousePressEvent(_press(canvas, Qt.LeftButton))
    assert canvas._press_click[:2] == (4, 5)
    canvas._long_click()
    at = canvas.mapToGlobal(QPoint(4, 5))
    assert asked == [(at.x(), at.y())]


def test_no_test_leaves_the_long_click_armed(app):
    """A guard on the **suite**, not on the code, and it earned its place by firing.

    `_start_long_click` schedules a real `QTimer`, so a test that presses and never releases
    leaves one armed. The canvases outlive their tests — `WindowManager` holds them — so the
    timer eventually fires inside some *other* file's `processEvents`, by which time
    `monkeypatch` has put the real `show_image_popup` back: a popup menu appears on
    somebody's desktop and the run prints `Windows fatal exception: code 0x8001010d`, COM
    refusing a call-out during an input-synchronous call. The suite stays green throughout,
    which is what makes it worth an assertion rather than a habit.

    Two presses were leaking when this was written, and the second is the interesting one:
    the **magnifier** raises no popup and therefore falls through to the timer, exactly as
    ij1 does. Defined last in the file because it is a statement about everything above it.
    """
    import gc

    from pyfiji.ui.canvas import Canvas
    armed = [c for c in gc.get_objects()
             if isinstance(c, Canvas) and getattr(c, "_press_timer", None) is not None
             and c._press_timer.isActive()]
    assert armed == [], f"{len(armed)} canvas(es) left with the long click armed"
