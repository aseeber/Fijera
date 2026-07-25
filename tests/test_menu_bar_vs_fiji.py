"""Assert PyFiji's menu bar against the geometry Windows gave Fiji's.

A third kind of comparison, alongside the two the repo already had. Widget
references (`toolbar-fiji-609x31.png`) are ij1 components painting themselves;
renderer references (`text-java2d-*.png`) are Java2D driven directly. Neither can
reach the menu bar, because it is a native `java.awt.MenuBar` that Windows lays out
and draws in the window's non-client area. So the target here is neither pixels nor
Java's own numbers: it is `GetMenuItemRect` on the real `HMENU`, pinned in
`pyfiji.fiji_menubar` and re-measurable with `tools/native_menubar.py`.

**What makes this assertable at all** is that GDI's advance widths for Arial at a
15 px em are *identical* to Java2D's `FontMetrics.stringWidth` -- so the item
widths reduce to a label width the tests can compute plus a padding the native bar
was measured to use. Without that equivalence there would be nothing here but a
hard-coded snapshot.

Deliberately not asserted: the row height. The native band is 19 px and PyFiji's
row is 21, which is https://github.com/aseeber/PyFiji/issues/19 -- an open decision
about what the window's height should even mean, since Fiji's menu bar is outside
its client area and PyFiji's is inside it.
"""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtGui import QFontMetrics                 # noqa: E402

from pyfiji import fiji_menubar                        # noqa: E402
from pyfiji.ij1 import menus                           # noqa: E402
from pyfiji.ui.fonts import ij_font                    # noqa: E402


@pytest.fixture(scope="module")
def bar(real_fonts):
    from pyfiji.ui.main_window import MainWindow
    win = MainWindow()
    win.ensurePolished()
    win.menubar.adjustSize()
    return win


def test_item_widths_equal_the_native_bars_item_for_item(bar):
    """The headline. Every top-level item is the same width Windows made it.

    This needed both halves of #17 and neither alone: before it the bar totalled
    433 against native's 436, but only because `PreferNoHinting`'s too-wide
    advances were cancelling a 6 px padding where Windows uses 7. Correcting the
    advances on their own would have taken it to 420 -- further away while being
    more correct, which is the kind of thing an aggregate total hides and an
    item-by-item assertion does not.
    """
    got = [bar.menubar.actionGeometry(a).width() for a in bar.menubar.actions()]
    assert tuple(got) == fiji_menubar.ITEM_WIDTHS


def test_label_advances_equal_java2ds_and_gdis(bar):
    """Qt measures ij1's eight labels exactly as Java2D and GDI do.

    Asserted per label rather than on the joined string, because that is how a menu
    bar renders and how the native bar measures. `tests/test_text_vs_java2d.py`
    allows one pixel on the joined 15 px sample; the slack is entirely the space
    glyph, and there are no spaces in a menu label.
    """
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    got = {s: fm.horizontalAdvance(s) for s in fiji_menubar.LABEL_WIDTHS}
    assert got == fiji_menubar.LABEL_WIDTHS


def test_each_item_is_its_label_plus_the_measured_padding(bar):
    """The structure behind the first test, asserted separately so a failure says
    *which* half broke -- the font's advances or the stylesheet's padding."""
    for action in bar.menubar.actions():
        label = action.text()
        width = bar.menubar.actionGeometry(action).width()
        assert width == fiji_menubar.LABEL_WIDTHS[label] + fiji_menubar.ITEM_PADDING_X


def test_menu_bar_stays_narrower_than_the_toolbar(bar):
    """436 against 609. Not a coincidence to be grateful for -- it is what makes the
    *toolbar* determine the window width, which is what `Toolbar.java:163` says ij1
    does. Widening the padding to match native moved this 3 px closer to the limit,
    so it is worth an assertion rather than an assumption.
    """
    assert fiji_menubar.TOTAL_ITEM_WIDTH == 436
    assert bar.menubar.sizeHint().width() <= 609


def test_the_native_bar_is_not_part_of_fijis_client_area():
    """A boundary worth pinning because it makes an obvious comparison wrong.

    Fiji's client rect is 609x57 -- the toolbar's 31 plus the status panel's 26 --
    with the 19 px menu band *above* it, in the non-client region. So Fiji's window
    height and PyFiji's are not measuring the same thing, and the 609x78 in
    `tests/test_main_window.py` should not be read as disagreeing with 57 by 21.
    """
    from pyfiji import fiji_status_bar
    from pyfiji.ij1 import toolbar
    assert fiji_menubar.CLIENT_SIZE == (609, 57)
    assert toolbar.TOOLBAR_H + fiji_status_bar.STATUS_H == fiji_menubar.CLIENT_SIZE[1]
