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

**And the vertical axis is now pixels too, from #19.** `GetWindowDC` + `BitBlt`
returns real pixels where `PrintWindow` returns black -- for any GDI-drawn window in
any process, which is #20's correction to what #19 wrote here -- so
`tools/menuband.py` builds a Win32 window with a menu bar, reproduces
AWT's owner-draw rule from `awt_MenuItem.cpp`, and captures what Windows paints.
`docs/wayfinder/menubar-native-609x20.png` is that band. So the surface this file
once called permanently unpicturable has a reference image after all, and the row
height, the background and every label's ink extent are asserted against it.

Deliberately no tolerance on what does not match exactly, following
`tests/test_toolbar_vs_fiji.py`: 8 of the band's 12180 pixels differ and all 8 are
subpixel fringe shades inside glyphs, because Qt's filter is not ClearType's. That
is reviewed on `tools/menuband.py --sheet`, not pinned to a number ADR 0001
declined to name.
"""
import os

import numpy as np
import pytest

pytest.importorskip("PySide6")
from PIL import Image                                  # noqa: E402
from PySide6.QtGui import QFontMetrics                 # noqa: E402

from pyfiji import fiji_menubar                        # noqa: E402
from pyfiji.ij1 import imagej, menus                   # noqa: E402
from pyfiji.ui.fonts import ij_font                    # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE = os.path.join(REPO, "docs", "wayfinder", "menubar-native-609x20.png")


@pytest.fixture(scope="module")
def bar(real_fonts):
    from pyfiji.ui.main_window import MainWindow
    win = MainWindow()
    win.ensurePolished()
    win.layout().activate()          # else menubar.height() is its pre-layout 21
    return win


@pytest.fixture(scope="module")
def band(bar):
    """PyFiji's menu row as pixels, through the real widget.

    `grab()` rather than `show()`, for the reason `tools/toolbar_diff.py` gives.
    """
    from PySide6.QtGui import QImage
    img = bar.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1]
    return arr[:bar.menubar.height(), :fiji_menubar.MENU_BAR_W].copy()


def _ink_rows(strip, background):
    diff = np.any(strip != np.array(background, np.uint8), axis=2)
    rows = np.nonzero(diff.any(axis=1))[0]
    return (int(rows.min()), int(rows.max())) if len(rows) else None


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
    with the menu bar *above* it, in the non-client region. So Fiji's window height
    and PyFiji's are not measuring the same thing: PyFiji's client necessarily
    includes what Fiji's excludes, which is why 609x77 is the right target rather
    than 609x57 (see ADR 0002's *Revised by #19*).
    """
    from pyfiji import fiji_status_bar
    from pyfiji.ij1 import toolbar
    assert fiji_menubar.CLIENT_SIZE == (609, 57)
    assert toolbar.TOOLBAR_H + fiji_status_bar.STATUS_H == fiji_menubar.CLIENT_SIZE[1]


# --------------------------------------------------------------------------
# Vertical: the footprint, and the labels inside it (#19)
# --------------------------------------------------------------------------
def test_the_menu_row_is_the_footprint_a_native_menu_bar_occupies(bar):
    """20 px, not the band's 19.

    A native menu bar costs a window the band *plus* a border row Windows draws
    below it and no Java API reports. Getting this wrong is easy in a specific way:
    `NONCLIENTMETRICS.iMenuHeight` is 19 and `GetSystemMetrics(SM_CYMENU)` is 20,
    and both are correct about different things. The footprint is what PyFiji has to
    match, because PyFiji's bar occupies client area where Fiji's occupies frame.
    """
    assert fiji_menubar.FOOTPRINT_H == 20
    assert (fiji_menubar.BAND_HEIGHT + fiji_menubar.BORDER_HEIGHT
            == fiji_menubar.FOOTPRINT_H)
    assert bar.menubar.height() == fiji_menubar.FOOTPRINT_H


def test_the_toolbar_starts_where_fijis_does_within_the_window_frame(bar):
    """The whole point of the 20, and the one assertion that ties it to Fiji.

    Fiji's own `Frame.getInsets().top` is 51: 31 px of caption and border, then the
    footprint. PyFiji's frame contributes the same 31, so its toolbar has to begin
    20 px into the client area for the two windows to line up row for row.
    """
    assert (fiji_menubar.FRAME_INSET_TOP
            == fiji_menubar.FRAME_CAPTION_H + fiji_menubar.FOOTPRINT_H == 51)
    assert bar.toolbar.y() == fiji_menubar.FOOTPRINT_H


def test_the_band_background_is_windows_colour_and_not_ij1s(band):
    """(240,240,240), not ij1's (237,237,237).

    The menu bar is Windows' surface: `AwtMenuItem::DrawSelf` fills every item with
    `GetSysColor(COLOR_MENUBAR)` and Windows paints the rest of the row to match.
    Asserted against ij1's background too, because `MainWindow`'s own stylesheet
    cascades into its children -- so the way this regresses is by someone removing
    the menu bar's colour and not noticing the row went three levels darker.
    """
    assert fiji_menubar.BAND_BACKGROUND == (240, 240, 240)
    assert fiji_menubar.BAND_BACKGROUND != imagej.BACKGROUND
    corners = [tuple(int(v) for v in band[y, x])
               for y in (0, band.shape[0] - 1)
               for x in (0, fiji_menubar.TOTAL_ITEM_WIDTH + 1, band.shape[1] - 1)]
    assert set(corners) == {fiji_menubar.BAND_BACKGROUND}


def test_label_baseline_is_the_arithmetic_awt_uses(bar):
    """Baseline at band row 15, and derived rather than fitted.

    `AwtMenuItem::DrawSelf` centres a `tmHeight`-tall cell in the band and calls
    `TextOut`, which is TA_TOP, so the baseline is the cell top plus `tmAscent`.
    Qt's own metrics have to agree for the padding to land it there, and they do --
    which is the fact that makes the vertical axis reproducible at all.
    """
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    assert (fm.height(), fm.ascent()) == (fiji_menubar.LABEL_CELL_H,
                                          fiji_menubar.LABEL_ASCENT) == (17, 14)
    assert fiji_menubar.LABEL_CELL_TOP_Y == 1
    assert fiji_menubar.LABEL_BASELINE_Y == 15


def test_label_ink_rows_equal_the_native_bands_row_for_row(bar, band):
    """The headline of the vertical axis: every label starts and ends on the native
    band's own rows.

    Both edges, which is worth saying because for most of #19 it looked like only
    one could be had -- an unbackgrounded styled item makes Qt rasterise the same
    font into 250 ink pixels instead of 287, a row short, and no padding fixes that.
    Setting the item's `background-color` fixes it, so the colour in
    `MENUBAR_STYLESHEET` is load-bearing rather than cosmetic.
    """
    for action in bar.menubar.actions():
        geo = bar.menubar.actionGeometry(action)
        rows = _ink_rows(band[:, geo.left():geo.left() + geo.width()],
                         fiji_menubar.BAND_BACKGROUND)
        assert rows == fiji_menubar.LABEL_INK_ROWS[action.text()], action.text()


def test_labels_without_a_descender_stop_at_the_baseline(bar):
    """A structural check on the pinned extents, so a typo in the table cannot
    quietly agree with itself. Four labels carry a descender -- Image, Analyze,
    Plugins, Help -- and reach row 17; the other four stop the row above the
    baseline."""
    descending = {label for label in fiji_menubar.LABEL_WIDTHS
                  if set(label) & set("gyp")}
    assert descending == {"Image", "Analyze", "Plugins", "Help"}
    for label, (_, bottom) in fiji_menubar.LABEL_INK_ROWS.items():
        expected = (fiji_menubar.LABEL_DESCENDER_Y if label in descending
                    else fiji_menubar.LABEL_BASELINE_Y - 1)
        assert bottom == expected, label


def test_a_hovered_menu_is_the_highlight_awt_asks_for(bar):
    """The regression the band colour nearly shipped, now with the colour named.

    A `background-color` on `QMenuBar::item` applies in *every* state, so setting it
    for the resting band silently painted over the highlight under a hovered menu -- a
    menu bar with no feedback at all. #19 could only assert "not the band colour"; #20
    measured what it should be. `AwtMenuItem::DrawSelf` reads `COLOR_HIGHLIGHT`, which
    is (0,120,215) here against Qt's palette highlight of (0,103,192) -- close enough
    to look deliberate and wrong by ADR 0001's standard.

    The vertical extent of that highlight is asserted in
    `tests/test_menu_popup_vs_fiji.py`, which also covers the drop-downs sharing this
    colour table.

    Drawn through the style the way `QMenuBar::paintEvent` does. `setActiveAction` on
    a bar that has never been shown tries to open the popup and segfaults, so do not
    reach for it here.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem

    action = bar.menubar.actions()[0]
    geo = bar.menubar.actionGeometry(action)
    img = QImage(geo.width(), bar.menubar.height(), QImage.Format_RGB32)
    img.fill(Qt.magenta)
    painter = QPainter(img)
    opt = QStyleOptionMenuItem()
    opt.initFrom(bar.menubar)
    opt.rect = img.rect()
    opt.text = action.text()
    opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
    opt.palette = bar.menubar.palette()
    opt.state |= QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_Sunken
    bar.menubar.style().drawControl(
        QStyle.ControlElement.CE_MenuBarItem, opt, painter, bar.menubar)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :geo.width(), 2::-1].copy()
    values, counts = np.unique(arr.reshape(-1, 3), axis=0, return_counts=True)
    present = {tuple(int(v) for v in v_) for v_ in values}
    dominant = tuple(int(v) for v in values[int(np.argmax(counts))])
    assert dominant == fiji_menubar.HIGHLIGHT
    assert fiji_menubar.HIGHLIGHT_TEXT in present
    # The magenta fill survives on exactly one row -- the 20th. The item's bottom row of
    # the footprint is a *margin*, outside the background it paints, which is how the
    # highlight comes out band-tall like the native one instead of covering the border
    # row too. In the real widget the bar's own background fills it.
    untouched = (arr == np.array((255, 0, 255), np.uint8)).all(axis=2)
    assert not untouched[:fiji_menubar.BAND_HEIGHT].any(), "the item was not painted"
    assert untouched[fiji_menubar.BAND_HEIGHT].all(), "the border row was painted over"


# --------------------------------------------------------------------------
# The reference image, so the pinned numbers stay honest against it
# --------------------------------------------------------------------------
def test_the_reference_band_is_the_pinned_size_and_colour():
    if not os.path.exists(REFERENCE):
        pytest.skip(f"no reference at {REFERENCE}")
    ref = Image.open(REFERENCE).convert("RGB")
    assert ref.size == (fiji_menubar.MENU_BAR_W, fiji_menubar.FOOTPRINT_H)
    arr = np.asarray(ref)
    assert tuple(int(v) for v in arr[0, -1]) == fiji_menubar.BAND_BACKGROUND


def test_the_pinned_ink_rows_are_the_references_own(bar):
    """`LABEL_INK_ROWS` is measured, so it has to keep agreeing with the asset it
    was measured from -- the map's rule that a reference nobody diffs against is not
    evidence, applied to a table of numbers rather than to a picture."""
    if not os.path.exists(REFERENCE):
        pytest.skip(f"no reference at {REFERENCE}")
    arr = np.asarray(Image.open(REFERENCE).convert("RGB"))
    left = 0
    for label, width in zip(fiji_menubar.LABEL_WIDTHS, fiji_menubar.ITEM_WIDTHS):
        rows = _ink_rows(arr[:, left:left + width], fiji_menubar.BAND_BACKGROUND)
        assert rows == fiji_menubar.LABEL_INK_ROWS[label], label
        left += width
