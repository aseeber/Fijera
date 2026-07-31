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
