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
