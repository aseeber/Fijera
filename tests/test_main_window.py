"""The one measurement the toolkit decision rests on.

ADR 0002 chose Qt partly because its menu bar, unlike Tk's and wx's, is
*tunable*: Qt's default QMenuBar item padding forces the main window to 723 px
against ij1's 609, and the two-line stylesheet in pyfiji.ui.main_window brings it
back to exactly 609. That number is the evidence for the whole choice, and a
stylesheet edit could silently undo it, so it is asserted here rather than left to
a screenshot nobody re-takes.

Widgets are constructed but never shown, so this displays nothing.

The width assertion needs a real font database — see the skip guard below and the
note in conftest.py about why the offscreen platform cannot provide one.
"""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontInfo                       # noqa: E402
from PySide6.QtWidgets import QApplication                # noqa: E402

from pyfiji.ij1 import fonts, menus                       # noqa: E402
from pyfiji.ij1.toolbar import TOOLBAR_W                  # noqa: E402
from pyfiji.ui.fonts import ij_font                       # noqa: E402
from pyfiji.ui.main_window import MainWindow              # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def real_fonts(app):
    """Skip, loudly, when the platform cannot supply ij1's menu font.

    Without this the suite would quietly assert a fallback font's metrics and
    report a passing test that measured nothing.
    """
    f = ij_font(menus.menu_font_size())
    info = QFontInfo(f)
    if info.pixelSize() != menus.menu_font_size() or not info.family():
        pytest.skip(f"no font database: {fonts.UI_FONT_FAMILIES[0]} "
                    f"{menus.menu_font_size()}px resolved to "
                    f"{info.family()!r} at {info.pixelSize()}px")
    if info.family() not in fonts.UI_FONT_FAMILIES:
        pytest.skip(f"no metric-compatible face: resolved to {info.family()!r}")
    return f


def test_main_window_client_width_matches_ij1(real_fonts):
    win = MainWindow()
    assert win.width() == TOOLBAR_W == 609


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
