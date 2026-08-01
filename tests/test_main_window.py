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
