"""Assert PyFiji's drop-downs against the native popup #20 measured.

The fourth surface to get a platform reference, and the one where the *reason* for
the appearance matters as much as the numbers. Fiji's drop-downs are classic
Windows menus rather than Windows 11 themed ones, because `AwtMenu::AddItem` sets
`MF_OWNERDRAW` on every item unconditionally and that takes Windows off the themed
path. Measured A/B in one process with `IsAppThemed()` returning 1 both times:
plain string items give a (229,229,229) border over (249,249,249), owner-draw items
give (160,160,160) over (240,240,240). ADR 0006 decides PyFiji reproduces the
classic look; `pyfiji.ui.menu_style` is the drawing rule and
`pyfiji.fiji_menubar` holds the numbers.

**What the target is here.** Not a reference image — an open popup, and the
geometry Windows laid out inside it, read with `MN_GETHMENU` plus
`GetMenuItemRect` while it was up. Confirmed on the **real Fiji** rather than only
on a probe: same item height, same separator height, same 3 px client inset, same
border colour, and the emboss visible on a disabled item. `tools/menupopup.py`
re-measures it.

So these tests compare PyFiji's rendered popup against numbers measured from Fiji,
not against yesterday's output.

**The accelerator column has a second, weaker reference (#21), and the last section
uses it.** No AWT `PopupMenu` item can carry an accelerator —
`WMenuItemPeer.readShortcutLabel` nulls the field unless the peer's parent chain
reaches a `WMenuBarPeer`, which is JDK 6288578 suppressing them in popups on purpose
— and nothing on this desktop opens a drop-down. So the target there is an owner-draw
probe of our own: Windows lays the items out and grants the width, and the eight lines
of `DrawSelf` that place the string are transcribed. The column's *contents* are the
firmer half, measured out of Fiji's own JVM. One thing stays unasserted for want of a
measurement: the check-mark glyph, which is a resource inside `awt.dll`.
"""
import numpy as np
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt                            # noqa: E402
from PySide6.QtGui import (QColor, QFontMetrics, QImage,  # noqa: E402
                           QKeySequence, QPainter)
from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem   # noqa: E402

from pyfiji import fiji_menubar                          # noqa: E402
from pyfiji.ij1 import imagej, menus                     # noqa: E402
from pyfiji.ui.fonts import ij_font                      # noqa: E402
from pyfiji.ui.menu import Ij1Menu                    # noqa: E402
from pyfiji.ui.menu_style import Ij1MenuStyle, _split    # noqa: E402


@pytest.fixture(scope="module")
def win(real_fonts):
    from pyfiji.ui.main_window import MainWindow
    w = MainWindow()
    w.ensurePolished()
    w.layout().activate()            # else menubar.height() is its pre-layout 21
    return w


#: The QAction wrappers have to outlive the fixture, not just the loop inside it.
#: PySide deletes a QMenu along with the wrapper that handed it over, so a menu taken
#: from an action that goes out of scope is a dead C++ object by the time a test reads
#: it -- which surfaces as `Internal C++ object already deleted` from `actionGeometry`
#: rather than as anything to do with menus.
_KEEP_ALIVE = []


@pytest.fixture(scope="module")
def popups(win):
    """Every drop-down, laid out and rendered."""
    out = []
    actions = win.menubar.actions()
    _KEEP_ALIVE.extend(actions)
    for action in actions:
        menu = action.menu()
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        img = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
        arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
            img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
        out.append((action.text(), menu, arr))
    return out


def _live(menu):
    """Actions Qt actually laid out. A trailing or repeated separator gets a null
    rect from `SH_Menu_CollapseSeparators`, which is Qt's own behaviour and nothing
    to do with the style -- `pyfiji.ij1.menus` is scaffolding and its Window table
    ends with a separator."""
    return [a for a in menu.actions() if menu.actionGeometry(a).height() > 0]


def _request(menu, action):
    """What AWT would have asked Windows for, for this item."""
    fm = menu.fontMetrics()
    label, accel = _split(action.text())
    if not accel:
        seq = action.shortcut()
        accel = "" if seq.isEmpty() else seq.toString(QKeySequence.NativeText)
    return fiji_menubar.popup_item_width(
        fm.horizontalAdvance(label),
        fm.horizontalAdvance(accel) if accel else None)


def _ink(strip, background):
    diff = np.any(strip != np.array(background, np.uint8), axis=2)
    if not diff.any():
        return None
    rows, cols = np.nonzero(diff)
    return int(rows.min()), int(rows.max()), int(cols.min()), int(cols.max())


def _draw_item(text, *, selected=False, enabled=True, submenu=False, width=None):
    """One item through the style, at the measured item size.

    `QStyle.drawControl` directly rather than opening a menu, for the reason
    `test_a_hovered_menu_is_still_distinguishable` gives: driving Qt's own
    selection on a menu that has never been shown is not safe here.

    `width` overrides the derived one, for the accelerator tests: an item in a real
    popup is as wide as the *widest* item, not as wide as its own request, and the
    accelerator's column is a function of that width.
    """
    style = Ij1MenuStyle()
    font = ij_font(menus.MENU_FONT_SIZE)
    if width is None:
        width = fiji_menubar.popup_item_width(
            QFontMetrics(font).horizontalAdvance(_split(text)[0]))
        width += fiji_menubar.POPUP_WIDTH_PAD
    img = QImage(width, fiji_menubar.POPUP_ITEM_H, QImage.Format_RGB32)
    img.fill(Qt.magenta)                    # so an unpainted pixel is obvious
    painter = QPainter(img)
    opt = QStyleOptionMenuItem()
    opt.rect = img.rect()
    opt.text = text
    opt.font = font
    opt.fontMetrics = QFontMetrics(font)
    opt.menuItemType = (QStyleOptionMenuItem.MenuItemType.SubMenu if submenu
                        else QStyleOptionMenuItem.MenuItemType.Normal)
    if selected:
        opt.state |= QStyle.StateFlag.State_Selected
    if enabled:
        opt.state |= QStyle.StateFlag.State_Enabled
    style.drawControl(QStyle.ControlElement.CE_MenuItem, opt, painter, None)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :width, 2::-1].copy()
    assert not (arr == np.array((255, 0, 255), np.uint8)).all(axis=2).any(), \
        "the style left pixels unpainted"
    return arr


# --------------------------------------------------------------------------
# The colour table, and where each colour is reachable
# --------------------------------------------------------------------------
def test_the_colour_table_is_the_one_drawself_reads():
    """`DrawSelf` lines 369-399 and 441-447, resolved on the target desktop.

    Pinned rather than read from `GetSysColor`, which does not exist on the other two
    platforms ADR 0001 has to render identically. `HIGHLIGHT` is the one value here
    whose source a user can theme, so it is the one line a re-measure may legitimately
    contradict -- see the comment on it.
    """
    assert fiji_menubar.HIGHLIGHT == (0, 120, 215)
    assert fiji_menubar.HIGHLIGHT_TEXT == (255, 255, 255)
    assert fiji_menubar.MENU_TEXT == (0, 0, 0)
    assert fiji_menubar.GRAY_TEXT == (109, 109, 109)
    assert fiji_menubar.EMBOSS_HIGHLIGHT == (255, 255, 255)
    assert fiji_menubar.EMBOSS_SHADOW == (160, 160, 160)
    assert fiji_menubar.EMBOSS_OFFSET == (1, 1)


def test_the_popup_field_and_the_band_are_separately_sourced():
    """Equal here and *not* the same system colour, which is the whole point.

    `DrawSelf` line 382 reads `COLOR_MENUBAR` only under `IsTopMenu()`; a popup reads
    `COLOR_MENU`. They happen to match on this desktop, and are kept as two constants
    so the coincidence is recorded rather than depended on -- a themed desktop can move
    one without the other, and then this equality is what changes.

    Asserted against ij1's own window background too, which is a third value again and
    the one that actually leaked: MainWindow's stylesheet used to cascade (237,237,237)
    into every popup.
    """
    assert fiji_menubar.POPUP_BACKGROUND == fiji_menubar.BAND_BACKGROUND
    assert fiji_menubar.POPUP_BACKGROUND != imagej.BACKGROUND
    assert imagej.BACKGROUND == (237, 237, 237)


def test_the_item_height_comes_from_javas_metrics_and_the_width_from_gdis(real_fonts):
    """26 px, and the reason it is 26 is #18's divergence reaching the pixels.

    `MeasureSelf` returns `FontMetrics.getHeight() + getHeight()/3` -- Java's 20, so
    26 -- and a popup honours it where the menu bar discards it. The *width* in the
    same function comes from GDI's `getMFStringSize`, whose `tmHeight` is 17. So one
    item is measured by two font systems, and asserting both numbers here is what
    stops someone "fixing" the 26 to agree with the 17 it sits next to.
    """
    assert fiji_menubar.POPUP_ITEM_H == 20 + 20 // 3 == 26
    assert fiji_menubar.LABEL_CELL_H == 17
    assert QFontMetrics(ij_font(menus.MENU_FONT_SIZE)).height() == 17


def test_the_check_gutter_is_adjusted_down_from_the_system_metric():
    """13, not `SM_CXMENUCHECK`'s 15.

    `AdjustCheckWidth` maps 15 -> 13 on everything from Vista on. Worth its own test
    because the gutter sets three things at once -- the label's x, the accelerator
    column's right edge and the measured item width -- so using the unadjusted value
    is wrong in three places and only by 2 px in each.
    """
    assert fiji_menubar.SM_CXMENUCHECK == 15
    assert fiji_menubar.POPUP_CHECK_GUTTER == 13
    assert fiji_menubar.POPUP_TEXT_X == fiji_menubar.POPUP_CHECK_GUTTER


# --------------------------------------------------------------------------
# The width formula, against the two popups it was measured from
# --------------------------------------------------------------------------
def test_the_width_formula_reproduces_both_measured_popups():
    """The 36 is a constant because two popups with different content agree on it.

    Fiji's own `PopupMenu` was granted 147 px for a widest request of 111, and the
    owner-draw probe 221 for 185. One of those alone would leave 36 indistinguishable
    from that popup's arithmetic.
    """
    assert fiji_menubar.popup_width([111]) == 147
    assert fiji_menubar.popup_width([185]) == 221
    assert fiji_menubar.POPUP_WIDTH_PAD == 36


def test_the_item_request_is_measureselfs_arithmetic():
    """Label advance plus one gutter, and an accelerator adds its advance plus a
    second gutter -- `MeasureSelf` lines 573-580. The second gutter is what reserves
    the right-hand column the accelerator is drawn `TA_RIGHT` into."""
    assert fiji_menubar.popup_item_width(98) == 98 + 13 == 111
    assert fiji_menubar.popup_item_width(79, 80) == 79 + 13 + 80 + 13 == 185


def test_every_drop_down_is_as_wide_as_awt_would_have_asked_for(popups):
    """The headline. Every popup's item width is `max(request) + 36`.

    Note what this rules out, and would not have caught as a total: Qt adds the
    widest accelerator in the menu *on top of* whatever the style returns, where AWT
    puts each accelerator inside its own item's width. Those coincide only when the
    widest label and the widest accelerator are the same item, which in these eight
    menus they never are -- so the naive version is 36 to 85 px too wide, per menu.
    """
    for name, menu, _ in popups:
        live = _live(menu)
        want = fiji_menubar.popup_width([_request(menu, a) for a in live
                                         if not a.isSeparator()])
        got = {menu.actionGeometry(a).width() for a in live}
        assert got == {want}, f"{name}: {sorted(got)} against {want}"


def test_no_item_is_dropped_from_a_drop_down(popups):
    """A regression with teeth: `updateActionRects` skips an item whose style size is
    empty, and a `QSize` is empty when a dimension is `<= 0`. Subtracting Qt's
    accelerator term drove narrow items negative, and they silently disappeared --
    `Type` computed -1 in the Image menu and was simply not there. Asserted as a
    count so a vanished item cannot hide behind geometry that still adds up."""
    for name, menu, _ in popups:
        missing = [a.text() for a in menu.actions()
                   if menu.actionGeometry(a).height() == 0 and not a.isSeparator()]
        assert not missing, f"{name}: {missing}"


# --------------------------------------------------------------------------
# The frame and the vertical rhythm, on rendered popups
# --------------------------------------------------------------------------
def test_the_frame_is_one_pixel_of_border_and_two_of_field_every_side(popups):
    """1 px (160,160,160) then 2 px of (240,240,240), symmetric -- measured on Fiji's
    own popup, whose client sat at (3,3) in a window 6 px larger each way.

    All four edges, because the one that went wrong went wrong on the right alone:
    the host style adds a pixel in `CT_Menu`, giving 4 px of inset there against 3
    on the left.
    """
    want = [fiji_menubar.POPUP_BORDER, fiji_menubar.POPUP_BACKGROUND,
            fiji_menubar.POPUP_BACKGROUND]
    for name, _, arr in popups:
        h, w = arr.shape[:2]
        edges = {
            "left": [tuple(int(v) for v in arr[h // 2, k]) for k in range(3)],
            "right": [tuple(int(v) for v in arr[h // 2, w - 1 - k]) for k in range(3)],
            "top": [tuple(int(v) for v in arr[k, w // 2]) for k in range(3)],
            "bottom": [tuple(int(v) for v in arr[h - 1 - k, w // 2]) for k in range(3)],
        }
        for side, got in edges.items():
            assert got == want, f"{name} {side}: {got}"


def test_the_popup_is_its_items_plus_the_frame(popups):
    """Both axes, so the inset cannot be right on one and absorbed on the other."""
    inset = 2 * fiji_menubar.POPUP_CLIENT_INSET
    assert fiji_menubar.POPUP_CLIENT_INSET == (fiji_menubar.POPUP_BORDER_W
                                              + fiji_menubar.POPUP_PADDING) == 3
    for name, menu, arr in popups:
        live = _live(menu)
        rows = sum(fiji_menubar.POPUP_SEPARATOR_H if a.isSeparator()
                   else fiji_menubar.POPUP_ITEM_H for a in live)
        assert arr.shape[0] == rows + inset, name
        assert arr.shape[1] == menu.actionGeometry(live[0]).width() + inset, name


def test_item_and_separator_heights_are_the_measured_ones(popups):
    """26 and 9, on every drop-down. The 9 is Windows' own: `AwtMenu::AddSeparator`
    uses a plain `MF_SEPARATOR` with no owner-draw flag, so that one row of a
    drop-down is the only part AWT does not draw."""
    for name, menu, _ in popups:
        for action in _live(menu):
            want = (fiji_menubar.POPUP_SEPARATOR_H if action.isSeparator()
                    else fiji_menubar.POPUP_ITEM_H)
            assert menu.actionGeometry(action).height() == want, f"{name} {action.text()}"


def test_the_separator_is_an_etch_and_not_a_line(popups):
    """Two rows inside the 9 -- (160,160,160) then white -- inset 1 px each side.

    Measured on Fiji's popup as cols 1..145 of a 147 px item. Qt's own separator is
    also two-toned, which is exactly why this needs asserting: it looked right at a
    glance for the whole stretch when the style was not being called at all.
    """
    for name, menu, arr in popups:
        seps = [a for a in _live(menu) if a.isSeparator()]
        for action in seps:
            geo = menu.actionGeometry(action)
            band = arr[geo.top():geo.top() + geo.height(),
                       geo.left():geo.left() + geo.width()]
            for row, colour in fiji_menubar.POPUP_SEPARATOR_ETCH:
                got = {tuple(int(v) for v in band[row, x])
                       for x in range(fiji_menubar.POPUP_SEPARATOR_INSET_X,
                                      band.shape[1]
                                      - fiji_menubar.POPUP_SEPARATOR_INSET_X)}
                assert got == {colour}, f"{name} separator row {row}: {sorted(got)}"
            inset = fiji_menubar.POPUP_SEPARATOR_INSET_X
            assert tuple(int(v) for v in band[3, inset - 1]) == \
                fiji_menubar.POPUP_BACKGROUND, f"{name}: etch not inset"


def _label_alone(label):
    """The same label, same font, same background, drawn at the pen the rule specifies.

    The reference for *placement*: it isolates what the style decides -- pen at
    `POPUP_TEXT_X`, baseline at `POPUP_BASELINE_Y` -- from what the font's rasteriser
    decides, which is tested against Java2D and GDI elsewhere. `QFontMetrics.leftBearing`
    is not usable for this: it reports +1 for `N` where the rendered ink starts on the
    pen column, because it is a design metric and this is a hinted, antialiased raster.
    """
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    width = fiji_menubar.POPUP_TEXT_X + fm.horizontalAdvance(label) + 4
    img = QImage(width, fiji_menubar.POPUP_ITEM_H, QImage.Format_RGB32)
    img.fill(QColor(*fiji_menubar.POPUP_BACKGROUND))
    painter = QPainter(img)
    painter.setFont(ij_font(menus.MENU_FONT_SIZE))
    painter.setPen(QColor(*fiji_menubar.MENU_TEXT))
    painter.drawText(fiji_menubar.POPUP_TEXT_X, fiji_menubar.POPUP_BASELINE_Y, label)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :width, 2::-1].copy()
    return _ink(arr, fiji_menubar.POPUP_BACKGROUND), width


def test_labels_sit_on_the_rows_gdi_puts_them_on(popups):
    """Every label's ink begins on row 7 and none of it passes row 20.

    Both numbers are `DrawSelf`'s arithmetic -- `y = (0 + 26 - 17) / 2` with a TA_TOP
    baseline at `y + 14` -- and both were then read off Fiji's own popup, which put
    `8-bit` at rows 7..17 and `Properties...` at 7..20.

    The *top* is a genuine invariant: every label starts at 7, on Fiji and here. The
    bottom is not a two-way choice between baseline and descender, which is what this
    test tried to assert first and what Arial's `Q` disproves -- its tail reaches row 18
    where a lowercase descender reaches 20, so there are at least three classes and a
    letter-set predicate would be inventing a taxonomy. Each label's exact bottom is
    pinned by `test_every_label_lands_where_the_pen_alone_would_put_it` instead; what
    belongs here is the range, plus the check that both measured extremes really occur
    so the range is not vacuous.
    """
    bottoms, checked = set(), 0
    for name, menu, arr in popups:
        for action in _live(menu):
            label, _ = _split(action.text())
            if action.isSeparator() or not label:
                continue
            (_, width) = _label_alone(label)
            geo = menu.actionGeometry(action)
            cell = arr[geo.top():geo.top() + geo.height(),
                       geo.left():geo.left() + width]
            ink = _ink(cell, fiji_menubar.POPUP_BACKGROUND)
            assert ink is not None, f"{name} {label}: no ink"
            top, bottom, _, _ = ink
            assert top == fiji_menubar.POPUP_INK_TOP_Y, f"{name} {label}: top {top}"
            assert (fiji_menubar.POPUP_BASELINE_Y - 1 <= bottom
                    <= fiji_menubar.POPUP_DESCENDER_Y), f"{name} {label}: bottom {bottom}"
            bottoms.add(bottom)
            checked += 1
    assert checked > 40, f"only {checked} labels examined"
    assert {fiji_menubar.POPUP_BASELINE_Y - 1,
            fiji_menubar.POPUP_DESCENDER_Y} <= bottoms, sorted(bottoms)


def test_every_label_lands_where_the_pen_alone_would_put_it(popups):
    """The columns, asserted against the font's own rendering at the same pen.

    This is what separates "the style places the text at x = rcItem.left + 13" from
    "the glyphs happen to look about right": the same string drawn standalone at
    column 13 has to occupy the same ink box, both edges, in every item.
    """
    checked = 0
    for name, menu, arr in popups:
        for action in _live(menu):
            label, _ = _split(action.text())
            if action.isSeparator() or not label:
                continue
            alone, width = _label_alone(label)
            geo = menu.actionGeometry(action)
            cell = arr[geo.top():geo.top() + geo.height(),
                       geo.left():geo.left() + width]
            assert _ink(cell, fiji_menubar.POPUP_BACKGROUND) == alone, \
                f"{name} {label}"
            checked += 1
    assert checked > 40, f"only {checked} labels examined"


# --------------------------------------------------------------------------
# The states
# --------------------------------------------------------------------------
def test_a_selected_item_is_the_full_highlight_edge_to_edge(real_fonts):
    """Hard-edged and full-bleed: `DrawSelf` fills `rcItem` and nothing insets it.

    No rounded corners, no margin, no gradient -- which is the visible substance of
    "classic rather than themed", and the thing Qt's own menu would get wrong in
    every one of those three ways.
    """
    arr = _draw_item("Show Info...", selected=True)
    corners = {tuple(int(v) for v in arr[y, x])
               for y in (0, arr.shape[0] - 1) for x in (0, arr.shape[1] - 1)}
    assert corners == {fiji_menubar.HIGHLIGHT}
    values, counts = np.unique(arr.reshape(-1, 3), axis=0, return_counts=True)
    assert tuple(int(v) for v in values[int(np.argmax(counts))]) == fiji_menubar.HIGHLIGHT
    assert fiji_menubar.HIGHLIGHT_TEXT in {tuple(int(v) for v in v_) for v_ in values}


def test_a_disabled_item_is_embossed_and_one_row_taller_for_it(real_fonts):
    """Both colours present, and the ink reaching a row lower than enabled.

    That extra row is the whole fingerprint of the emboss: `DrawSelf` draws the label
    twice, `COLOR_BTNHILIGHT` at +1,+1 and then `COLOR_BTNSHADOW` in place. Confirmed
    on Fiji's own popup, where `a disabled item` ran rows 7..18 against 7..17 for an
    enabled label with the same ascenders and no descender.
    """
    label = "a disabled item"
    on = _draw_item(label)
    off = _draw_item(label, enabled=False)
    present = {tuple(int(v) for v in p) for p in off.reshape(-1, 3)}
    assert fiji_menubar.EMBOSS_SHADOW in present
    assert fiji_menubar.EMBOSS_HIGHLIGHT in present
    top_on, bottom_on, left_on, _ = _ink(on, fiji_menubar.POPUP_BACKGROUND)
    top_off, bottom_off, left_off, _ = _ink(off, fiji_menubar.POPUP_BACKGROUND)
    assert (top_off, left_off) == (top_on, left_on)
    assert bottom_off == bottom_on + fiji_menubar.EMBOSS_OFFSET[1]


def test_a_disabled_selected_item_is_grey_on_the_highlight(real_fonts):
    """The one state `COLOR_GRAYTEXT` is reachable in, and it is barely legible.

    `ODS_SELECTED` decides the background before enablement does, and the emboss is
    skipped when selected, so line 373's grey lands on the saturated highlight. ADR
    0005 reproduces Fiji's defects rather than improving on them; this is one, and
    asserting it stops it being quietly "fixed" into something readable.
    """
    arr = _draw_item("Show Info...", selected=True, enabled=False)
    present = {tuple(int(v) for v in p) for p in arr.reshape(-1, 3)}
    assert fiji_menubar.GRAY_TEXT in present
    assert fiji_menubar.HIGHLIGHT in present
    assert fiji_menubar.HIGHLIGHT_TEXT not in present


def test_a_submenu_item_gets_an_arrow_in_the_measured_box(real_fonts):
    """4 columns ending 7 px short of the item's right edge, over rows 8..14.

    The box is measured; the triangle inside it is not, so this asserts the box and
    that it is filled -- deliberately not a glyph comparison, which would be pinning
    an inference.
    """
    arr = _draw_item("Adjust", submenu=True)
    right = arr.shape[1] - 1 - fiji_menubar.POPUP_ARROW_RIGHT_INSET
    left = right - fiji_menubar.POPUP_ARROW_W + 1
    top, bottom = fiji_menubar.POPUP_ARROW_ROWS
    box = arr[top:bottom + 1, left:right + 1]
    assert (box == np.array(fiji_menubar.MENU_TEXT, np.uint8)).all(axis=2).any()
    outside = arr[top:bottom + 1, right + 1:]
    assert (outside == np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)).all()


# --------------------------------------------------------------------------
# The bar's own states, which share the table
# --------------------------------------------------------------------------
def test_the_bars_highlight_is_band_tall_and_not_footprint_tall(win):
    """19 rows of highlight inside a 20 px footprint, with the border row untouched.

    Measured on the captured states band at both edge columns of a selected item.
    PyFiji gets it by making the item's 20th row a *margin* rather than padding, since
    margin sits outside the background the item paints.

    Asserted on **pixels**, not on `actionGeometry`, which reports the margin box and
    so says 20 whatever the background does -- the distinction this test exists for is
    invisible to it.
    """
    assert fiji_menubar.HIGHLIGHT_ROWS == (0, fiji_menubar.BAND_HEIGHT - 1) == (0, 18)
    bar = win.menubar
    assert bar.height() == fiji_menubar.FOOTPRINT_H
    action = bar.actions()[0]
    geo = bar.actionGeometry(action)
    img = QImage(geo.width(), bar.height(), QImage.Format_RGB32)
    # Pre-filled with the band colour because that is what sits behind the item in the
    # real widget -- the bar paints its own background first. The item turns out not to
    # touch this row at all, which is the stronger version of the same result.
    img.fill(QColor(*fiji_menubar.BAND_BACKGROUND))
    painter = QPainter(img)
    opt = QStyleOptionMenuItem()
    opt.initFrom(bar)
    opt.rect = img.rect()
    opt.text = action.text()
    opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
    opt.palette = bar.palette()
    opt.state |= QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_Sunken
    bar.style().drawControl(QStyle.ControlElement.CE_MenuBarItem, opt, painter, bar)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :geo.width(), 2::-1].copy()
    top, bottom = fiji_menubar.HIGHLIGHT_ROWS
    edges = {tuple(int(v) for v in arr[y, x])
             for y in (top, bottom) for x in (0, geo.width() - 1)}
    assert edges == {fiji_menubar.HIGHLIGHT}
    border = {tuple(int(v) for v in arr[fiji_menubar.BAND_HEIGHT, x])
              for x in range(geo.width())}
    assert border == {fiji_menubar.BAND_BACKGROUND}


# --------------------------------------------------------------------------
# Against Fiji's own popup, which is where every number above came from
# --------------------------------------------------------------------------
#: How to read `menupopup-fiji-169x239.png`: an 8 px margin round a 153x223 window
#: whose client began 3 px in, so item 0's top-left is (11, 11) and every item is
#: 147 px wide. Item 4 is the separator. The item list is the capture script's rather
#: than one of ij1's menus -- what it measures is the renderer, not the contents.
FIJI_POPUP = "menupopup-fiji-169x239.png"
FIJI_MARGIN, FIJI_ITEM_W, FIJI_SEPARATOR = 8, 147, 4
FIJI_ITEMS = ["8-bit", "16-bit", "32-bit", "8-bit Color", "-",
              "Show Info...", "Properties...", "a disabled item", "Adjust"]


def _fiji_popup():
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "docs", "wayfinder", FIJI_POPUP)
    if not os.path.exists(path):
        pytest.skip(f"no reference at {path}")
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"))


def _fiji_cell(arr, index):
    origin = FIJI_MARGIN + fiji_menubar.POPUP_CLIENT_INSET
    y = origin + sum(fiji_menubar.POPUP_SEPARATOR_H if i == FIJI_SEPARATOR
                     else fiji_menubar.POPUP_ITEM_H for i in range(index))
    height = (fiji_menubar.POPUP_SEPARATOR_H if index == FIJI_SEPARATOR
              else fiji_menubar.POPUP_ITEM_H)
    return arr[y:y + height, origin:origin + FIJI_ITEM_W]


def test_the_pinned_frame_is_fijis_own_popups():
    """Border, field and inset, read back off the capture the numbers came from.

    The row layout used to find each item is itself the claim: walking the items with
    26 and 9 and landing on ink at the expected rows every time is only possible if
    both heights are right, so this doubles as a check on them.
    """
    arr = _fiji_popup()
    margin = FIJI_MARGIN
    assert tuple(int(v) for v in arr[margin, margin]) == fiji_menubar.POPUP_BORDER
    for k in range(1, fiji_menubar.POPUP_CLIENT_INSET):
        assert tuple(int(v) for v in arr[margin + k, margin + FIJI_ITEM_W // 2]) == \
            fiji_menubar.POPUP_BACKGROUND
    # the 3 px diagonally outside the corner are the desktop behind: no shadow ring
    outside = {tuple(int(v) for v in arr[margin - 1 - k, margin - 1 - k])
               for k in range(3)}
    assert fiji_menubar.POPUP_BORDER not in outside


def test_every_label_in_fijis_popup_starts_on_the_pinned_row_and_column():
    """Row 7 and column 13 on the real thing, for every item that has a plain label.

    `16-bit` is excluded because it is the checked one and its check mark starts at
    column 2, and `Adjust` because `A` puts ink a column left of the pen -- both facts
    rather than exceptions, and both recorded here so the loop cannot quietly skip a
    label that regressed.
    """
    arr = _fiji_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    plain = {"8-bit", "32-bit", "8-bit Color", "Show Info...", "Properties...",
             "a disabled item"}
    seen = 0
    for index, label in enumerate(FIJI_ITEMS):
        if label not in plain:
            continue
        cell = _fiji_cell(arr, index)
        rows, cols = np.nonzero(np.any(cell != background, axis=2))
        assert rows.min() == fiji_menubar.POPUP_INK_TOP_Y, label
        assert cols.min() == fiji_menubar.POPUP_TEXT_X, label
        assert rows.max() <= fiji_menubar.POPUP_DESCENDER_Y, label
        seen += 1
    assert seen == len(plain)


def test_fijis_own_popup_shows_the_emboss():
    """The measurement the emboss rests on, rather than the source read alone.

    `a disabled item` has ascenders and no descender, so enabled it would stop at row
    17 like `8-bit` does. It reaches 18, and `EMBOSS_SHADOW` is the colour doing it.
    """
    arr = _fiji_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    disabled = _fiji_cell(arr, FIJI_ITEMS.index("a disabled item"))
    enabled = _fiji_cell(arr, FIJI_ITEMS.index("8-bit"))
    rows_off = np.nonzero(np.any(disabled != background, axis=2))[0]
    rows_on = np.nonzero(np.any(enabled != background, axis=2))[0]
    assert rows_on.max() == fiji_menubar.POPUP_BASELINE_Y - 1 == 17
    assert rows_off.max() == rows_on.max() + fiji_menubar.EMBOSS_OFFSET[1] == 18
    present = {tuple(int(v) for v in p) for p in disabled.reshape(-1, 3)}
    assert fiji_menubar.EMBOSS_SHADOW in present


def test_fijis_own_separator_is_the_pinned_etch():
    """Two rows, inset 1 px each side of a 147 px item -- cols 1..145 as measured."""
    arr = _fiji_popup()
    band = _fiji_cell(arr, FIJI_SEPARATOR)
    inset = fiji_menubar.POPUP_SEPARATOR_INSET_X
    for row, colour in fiji_menubar.POPUP_SEPARATOR_ETCH:
        got = {tuple(int(v) for v in band[row, x])
               for x in range(inset, FIJI_ITEM_W - inset)}
        assert got == {colour}, f"row {row}: {sorted(got)}"
    assert tuple(int(v) for v in band[3, 0]) == fiji_menubar.POPUP_BACKGROUND


def test_the_check_mark_sits_in_the_gutter_it_is_not_drawn_from():
    """The one thing measured here and deliberately not reproduced.

    `16-bit` is checked, and its ink starts at column 2 -- inside the 13 px gutter,
    where every unchecked label starts at 13. That is enough to pin *where* the glyph
    goes without pinning the glyph, which comes from a 26x26 1-bpp `CHECK_BITMAP`
    resource inside `awt.dll` and has its own ticket.
    """
    arr = _fiji_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    checked = _fiji_cell(arr, FIJI_ITEMS.index("16-bit"))
    cols = np.nonzero(np.any(checked != background, axis=2))[1]
    assert cols.min() < fiji_menubar.POPUP_CHECK_GUTTER
    assert cols.min() == 2
    unchecked = _fiji_cell(arr, FIJI_ITEMS.index("32-bit"))
    assert np.nonzero(np.any(unchecked != background, axis=2))[1].min() == \
        fiji_menubar.POPUP_TEXT_X


def test_the_states_reference_band_agrees_with_the_pinned_colours():
    """`tools/menuband.py --write` regenerates it; this keeps the numbers honest
    against the asset, the way `test_the_pinned_ink_rows_are_the_references_own`
    does for the resting band."""
    import os
    reference = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "docs", "wayfinder", "menubar-native-states-609x20.png")
    if not os.path.exists(reference):
        pytest.skip(f"no reference at {reference}")
    from PIL import Image
    arr = np.asarray(Image.open(reference).convert("RGB"))
    assert arr.shape[:2] == (fiji_menubar.FOOTPRINT_H, fiji_menubar.MENU_BAR_W)
    width = fiji_menubar.ITEM_WIDTHS[0]
    top, bottom = fiji_menubar.HIGHLIGHT_ROWS
    edges = {tuple(int(v) for v in arr[y, x])
             for y in (top, bottom) for x in (0, width - 1)}
    assert edges == {fiji_menubar.HIGHLIGHT}
    border = {tuple(int(v) for v in arr[fiji_menubar.BAND_HEIGHT, x])
              for x in range(width)}
    assert border == {fiji_menubar.BAND_BACKGROUND}
    disabled = arr[:, width:width + fiji_menubar.ITEM_WIDTHS[1]]
    present = {tuple(int(v) for v in p) for p in disabled.reshape(-1, 3)}
    assert {fiji_menubar.EMBOSS_HIGHLIGHT, fiji_menubar.EMBOSS_SHADOW} <= present


# --------------------------------------------------------------------------
# The accelerator column (#21)
# --------------------------------------------------------------------------
#: How to read `menupopup-accel-264x161.png`: `tools/menupopup.py --accel` builds an
#: owner-draw popup, `TrackPopupMenu`s it and photographs it through its own
#: `GetWindowDC`. Windows granted a 242 px client; item 3 is the separator. Neither
#: Fiji's own popup nor any menu-bar drop-down can supply this — a `PopupMenu` item
#: never carries a shortcut (`WMenuItemPeer.readShortcutLabel` nulls it when the peer
#: chain has no `WMenuBarPeer`, JDK 6288578) and nothing here opens a drop-down.
ACCEL_POPUP = "menupopup-accel-264x161.png"
ACCEL_MARGIN, ACCEL_ITEM_W, ACCEL_SEPARATOR = 8, 242, 3
ACCEL_ITEMS = [("Open...", "o", False), ("Open Next", "o", True),
               ("Show Info...", None, False), ("-", None, False),
               ("Show All", "]", False), ("a disabled item", "w", False)]

#: Where the label can no longer reach, so ink past it is the accelerator's. The
#: widest label here is `a disabled item` at 95 px from column 13.
ACCEL_SPLIT_X = 120


def _accel_popup():
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "docs", "wayfinder", ACCEL_POPUP)
    if not os.path.exists(path):
        pytest.skip(f"no reference at {path}")
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"))


def _accel_cell(arr, index):
    origin = ACCEL_MARGIN + fiji_menubar.POPUP_CLIENT_INSET
    y = origin + sum(fiji_menubar.POPUP_SEPARATOR_H if i == ACCEL_SEPARATOR
                     else fiji_menubar.POPUP_ITEM_H for i in range(index))
    height = (fiji_menubar.POPUP_SEPARATOR_H if index == ACCEL_SEPARATOR
              else fiji_menubar.POPUP_ITEM_H)
    return arr[y:y + height, origin:origin + ACCEL_ITEM_W]


def test_the_accelerator_strings_are_awts_and_not_qts():
    """`MenuShortcut.toString()`, measured in Fiji's own JVM through `jjs`.

    Qt cannot supply these for two independent reasons, and the second is the one that
    would have gone unnoticed. `getKeyText` spells punctuation out, so ij1's Window >
    Show All reads `Ctrl+Close Bracket` where `QKeySequence` reads `Ctrl+]` — 124 px
    against 36. And `QKeySequence::toString(NativeText)` is *per-OS* by design, which
    ADR 0001 forbids outright whatever the key is.
    """
    assert fiji_menubar.accelerator_text("o") == "Ctrl+O"
    assert fiji_menubar.accelerator_text("o", True) == "Ctrl+Shift+O"
    assert fiji_menubar.accelerator_text("5") == "Ctrl+5"
    assert fiji_menubar.accelerator_text("]") == "Ctrl+Close Bracket"
    assert fiji_menubar.accelerator_text("N1", True) == "Ctrl+Shift+NumPad-1"
    # A key ij1 cannot reach falls through to the character itself rather than
    # inventing a name: `convertShortcutToCode` returns 0 for punctuation, so no
    # `MenuShortcut` is ever built for one and there is nothing to be faithful to.
    assert fiji_menubar.accelerator_text("q") == "Ctrl+Q"


def test_the_pinned_accelerator_advances_are_the_fonts_own(real_fonts):
    """The same net `LABEL_WIDTHS` is: a hinting or font-substitution regression fails
    here instead of quietly agreeing with itself."""
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    for text, want in fiji_menubar.ACCEL_ADVANCES.items():
        assert fm.horizontalAdvance(text) == want, text


def test_kerning_is_off_because_neither_gdi_nor_java2d_kerns(real_fonts):
    """The bug #17 could not have found: all eight of its labels are single words.

    Qt kerns by default. `GetTextExtentPoint32` and `TextOut` do not, and Java2D only
    does with an explicit `TextAttribute.KERNING` that ij1 never sets. `Show All`
    carries a `" A"` pair, so with kerning on Qt measured 55 where GDI measures 56 —
    and the drop-down came out a pixel narrow for it. Asserted as the sum of the parts,
    which is what an unkerned advance *is*.
    """
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    for whole, parts in (("Show All", ("Show", " ", "All")),
                         ("Close All", ("Close", " ", "All"))):
        assert fm.horizontalAdvance(whole) == sum(
            fm.horizontalAdvance(p) for p in parts), whole
    assert fm.horizontalAdvance("Show All") == 56


def test_every_drop_down_carries_awts_accelerator_text(win):
    """No `QKeySequence` string reaches an item's label, in any menu.

    Qt appends `toString(NativeText)` to the text it lays out whenever that text has
    no tab of its own, so this is not a cosmetic check: an item that lost its explicit
    accelerator would silently fall back to Qt's spelling *and* to Qt's width.
    """
    seen = 0
    for action in win.menubar.actions():
        for item in action.menu().actions():
            if item.shortcut().isEmpty():
                continue
            label, accel = _split(item.text())
            assert accel, f"{label!r} has a shortcut but no explicit accelerator text"
            key = item.shortcut().toString(QKeySequence.PortableText).split("+")[-1]
            shift = "Shift" in item.shortcut().toString(QKeySequence.PortableText)
            assert accel == fiji_menubar.accelerator_text(key.lower(), shift), label
            seen += 1
    assert seen >= 20


def test_the_close_bracket_widens_the_window_menu_by_the_measured_amount(popups):
    """The one item in the target application where the two spellings disagree.

    Worth asserting the *consequence* rather than just the string: the accelerator is
    inside `MeasureSelf`'s width, and `Show All` is not the Window menu's widest label,
    so this is also the case Qt's own layout gets wrong — it would add the widest
    accelerator to the widest label, which here belong to different items.
    """
    menu = next(m for name, m, _ in popups if name == "Window")
    action = next(a for a in menu.actions() if _split(a.text())[0] == "Show All")
    assert _split(action.text())[1] == "Ctrl+Close Bracket"
    requests = [_request(menu, a) for a in _live(menu) if not a.isSeparator()]
    assert _request(menu, action) == max(requests)
    assert fiji_menubar.popup_width(requests) == 242


def test_the_width_pad_survives_a_real_accelerator_column():
    """#20 measured the 36 twice with no accelerator rendered; this is with one.

    Windows only ever sees the integer `WM_MEASUREITEM` returns, so it cannot know an
    accelerator is inside it — but that was an argument, and this is the measurement.
    Granted 242 for a widest request of 206.
    """
    arr = _accel_popup()
    assert arr.shape[:2] == (161, 264)
    window_w = arr.shape[1] - 2 * ACCEL_MARGIN
    assert window_w == ACCEL_ITEM_W + 2 * fiji_menubar.POPUP_CLIENT_INSET
    fm = QFontMetrics(ij_font(menus.MENU_FONT_SIZE))
    requests = [fiji_menubar.popup_item_width(
        fm.horizontalAdvance(label),
        fm.horizontalAdvance(fiji_menubar.accelerator_text(key, shift)) if key else None)
        for label, key, shift in ACCEL_ITEMS if label != "-"]
    assert max(requests) == 206
    assert fiji_menubar.popup_width(requests) == ACCEL_ITEM_W


def test_the_accelerator_ends_one_gutter_short_of_the_item_edge():
    """`DrawSelf` line 460: `TA_RIGHT` at `textRect.right - checkWidth`.

    `textRect` is `drawInfo.rcItem` verbatim — line 319, no inset — so the column is a
    function of the item rectangle and the check gutter alone, and both are measured.
    Win32's `RECT.right` is exclusive, so the last painted column is one less.
    """
    arr = _accel_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    want = ACCEL_ITEM_W - fiji_menubar.POPUP_CHECK_GUTTER - 1
    seen = 0
    for index, (label, key, _) in enumerate(ACCEL_ITEMS):
        if key is None:
            continue
        cell = _accel_cell(arr, index)[:, ACCEL_SPLIT_X:]
        cols = np.nonzero(np.any(cell != background, axis=2))[1]
        assert cols.max() + ACCEL_SPLIT_X == want == 228, label
        seen += 1
    assert seen == 4


def test_pyfijis_accelerator_lands_on_the_column_windows_drew():
    """PyFiji's own rendering against the probe's pixels, column for column.

    The one thing in the chain that could differ: GDI positions the string with
    `SetTextAlign(TA_RIGHT)` and Qt is given a left x computed from the advance. They
    agree only if Qt's advance is GDI's, which is what #17 established for labels and
    what `ACCEL_ADVANCES` keeps true for these strings.
    """
    arr = _accel_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    for index, (label, key, shift) in enumerate(ACCEL_ITEMS):
        if key is None:
            continue
        text = f"{label}\t{fiji_menubar.accelerator_text(key, shift)}"
        mine = _draw_item(text, enabled=index != len(ACCEL_ITEMS) - 1,
                          width=ACCEL_ITEM_W)[:, ACCEL_SPLIT_X:]
        native = _accel_cell(arr, index)[:, ACCEL_SPLIT_X:]
        for name, cell in (("pyfiji", mine), ("native", native)):
            assert np.any(cell != background), f"{label}: no {name} accelerator ink"
        m = np.nonzero(np.any(mine != background, axis=2))
        n = np.nonzero(np.any(native != background, axis=2))
        assert (m[1].min(), m[1].max()) == (n[1].min(), n[1].max()), label
        assert (m[0].min(), m[0].max()) == (n[0].min(), n[0].max()), label


def test_a_disabled_items_accelerator_is_drawn_once_and_not_embossed():
    """An asymmetry inside one item, and it is `DrawSelf`'s control flow showing.

    The emboss is lines 441-447 and draws the *label* twice; the shortcut is lines
    449-465 and draws once, in whatever colour the emboss's second `SetTextColor` left
    behind. So on `a disabled item` the label reaches row 18 and `Ctrl+W` — which has
    no descender either — stops at 17.
    """
    arr = _accel_popup()
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    cell = _accel_cell(arr, ACCEL_ITEMS.index(("a disabled item", "w", False)))
    label = np.nonzero(np.any(cell[:, :ACCEL_SPLIT_X] != background, axis=2))[0]
    accel = np.nonzero(np.any(cell[:, ACCEL_SPLIT_X:] != background, axis=2))[0]
    assert label.max() == fiji_menubar.POPUP_BASELINE_Y == 18
    assert accel.max() == fiji_menubar.POPUP_BASELINE_Y - 1 == 17
    present = {tuple(int(v) for v in p)
               for p in cell[:, ACCEL_SPLIT_X:].reshape(-1, 3)}
    assert fiji_menubar.EMBOSS_SHADOW in present
    assert fiji_menubar.EMBOSS_HIGHLIGHT not in present


# --------------------------------------------------------------------------
# Where a submenu goes (#23)
# --------------------------------------------------------------------------
#: The three cases, measured on **Fiji's own popup** — the strongest rung this map has,
#: because the parent is a real `java.awt.PopupMenu`, the child a real `java.awt.Menu`,
#: and Windows placed the child. Opened cross-process with `MN_SELECTITEM` +
#: `MN_OPENHIERARCHY` and no synthetic input; re-measurable with `tools/menupopup.py
#: --submenu`, and re-checkable without Fiji at all with `--submenu-probe`.
#:
#: Each entry is (parent window rect, parent item rect, child window rect), right and
#: bottom exclusive throughout, all on a monitor of (0, 0, 2560, 1440). The parent item
#: is index 8, `Adjust`, in every case; only where the popup opened and how long the
#: submenu was differ.
FIJI_MONITOR = (0, 0, 2560, 1440)
FIJI_SUBMENU = {
    # 5 items: 136 px of submenu with room below it.
    "fits": ((1556, 4, 1709, 227), (1559, 198, 1706, 224), (1703, 195, 1878, 331)),
    # 20 items: 526 px, opened from a popup Windows had already flipped upwards.
    "no room below": ((1556, 1077, 1709, 1300), (1559, 1271, 1706, 1297),
                      (1703, 774, 1898, 1300)),
    # The same 526 px submenu, from a popup 175 px short of the monitor's right edge.
    "no room right": ((2232, 4, 2385, 227), (2235, 198, 2382, 224),
                      (2040, 195, 2235, 721)),
}


def _fiji_case(name):
    parent, item, child = FIJI_SUBMENU[name]
    return parent, item, child, (child[2] - child[0], child[3] - child[1])


def _sub_and_parent(popups):
    """The first drop-down in the scaffolding table that has a submenu, and that
    submenu. Its own geometry is overwritten by every test that uses it, which is why
    they set it rather than assuming it."""
    menu = next(m for _, m, _ in popups
                if any(a.menu() is not None for a in _live(m)))
    return menu, next(a.menu() for a in _live(menu) if a.menu() is not None)


@pytest.mark.parametrize("case", list(FIJI_SUBMENU))
def test_submenu_origin_reproduces_where_windows_put_fijis(case):
    """One rule, three cases, and Fiji's own numbers on the other side of it."""
    parent, item, child, size = _fiji_case(case)
    assert fiji_menubar.submenu_origin(parent, item, size, FIJI_MONITOR) == child[:2]


def test_the_two_client_areas_abut_with_neither_gap_nor_overlap():
    """The whole rule in one sentence, and the 6 px window overlap explained.

    Two popups overlapping by 6 px looks like a deliberate tuck-under until you notice
    that 6 is `2 * POPUP_CLIENT_INSET` — the frames overlap exactly so far that the
    *client* areas meet. Nothing here is a chosen number.
    """
    parent, item, child, _ = _fiji_case("fits")
    inset = fiji_menubar.POPUP_CLIENT_INSET
    assert (child[0] + inset, child[1] + inset) == (item[2], item[1])
    assert parent[2] - child[0] == 2 * inset == 6


def test_a_submenu_with_no_room_below_is_mirrored_not_dropped_to_the_screen_edge():
    """The case Qt gets wrong, and by how much.

    Windows aligns the submenu's client *bottom* with the parent item's bottom — the
    fitting rule mirrored on the axis that ran out. Qt instead pushes the submenu's
    bottom to the bottom of the screen (`qmenu.cpp:2494-2498`), which for this measured
    case is 140 px lower. Not a rare branch: Fiji's `Image > Lookup Tables` has 52
    items, which overflows a 1080-tall screen.
    """
    parent, item, child, size = _fiji_case("no room below")
    inset = fiji_menubar.POPUP_CLIENT_INSET
    assert child[1] + size[1] - inset == item[3]
    assert child[1] + size[1] < FIJI_MONITOR[3]
    assert (FIJI_MONITOR[3] - size[1]) - child[1] == 140


def test_a_submenu_flips_at_the_monitor_edge_and_not_the_desktops():
    """The horizontal fallback, and the reason it is a monitor test.

    The submenu's *window* right edge takes the parent's *client* left edge. Measured
    with the parent 175 px from the primary monitor's right edge on a desktop that
    continues past it — Windows flipped rather than spilling across, so the bound is
    `MonitorFromWindow`'s and not `SM_CXVIRTUALSCREEN`'s.
    """
    parent, item, child, size = _fiji_case("no room right")
    inset = fiji_menubar.POPUP_CLIENT_INSET
    assert child[2] == parent[0] + inset
    assert item[2] - inset + size[0] > FIJI_MONITOR[2]      # would not have fitted
    assert child[0] < parent[0]                             # so it went left instead


def test_every_pyfiji_submenu_knows_the_menu_it_hangs_off(popups):
    """The wiring, which is what makes the rule reachable at all.

    A submenu built with `addMenu(str)` is a plain QMenu and takes Qt's placement; only
    an `Ij1Menu` that was told its parent can apply Windows'. The scaffolding table has
    submenus, so this asserts something rather than passing vacuously.
    """
    seen = 0
    for name, menu, _ in popups:
        for action in _live(menu):
            sub = action.menu()
            if sub is None:
                continue
            assert isinstance(sub, Ij1Menu), f"{name} > {action.text()}"
            assert sub.parent_menu is menu, f"{name} > {action.text()}"
            seen += 1
    assert seen >= 3


#: PyFiji's own three cases. Positions are PyFiji's rather than Fiji's, because PyFiji's
#: drop-down is 227 px wide where Fiji's popup was 153 and forcing Fiji's geometry onto
#: it would relayout every item and measure a window that does not exist. What transfers
#: between the two is the rule, not the numbers.
#:
#: Derived from the *live* primary screen rather than pinned, because `_windows_origin`
#: reads the live one: a hardcoded 2560x1440 would turn a smaller display into three
#: confusing failures instead of an honest skip.
PYFIJI_SUBMENU_CASES = ("fits", "no room right", "no room below")
SUBMENU_CASE_MIN_SCREEN = (1200, 1200)


def _screen_for_cases():
    from PySide6.QtGui import QGuiApplication
    g = QGuiApplication.primaryScreen().geometry()
    if g.width() < SUBMENU_CASE_MIN_SCREEN[0] or g.height() < SUBMENU_CASE_MIN_SCREEN[1]:
        pytest.skip(f"needs a screen of at least {SUBMENU_CASE_MIN_SCREEN}, "
                    f"this one is {g.width()}x{g.height()}")
    return (g.left(), g.top(), g.left() + g.width(), g.top() + g.height())


def _case_geometry(case, menu, sub, screen):
    """Where to put the parent, and how tall to make the submenu, to reach `case`.

    The mirrored case has to satisfy two inequalities at once — the submenu must not fit
    below the parent item, and must fit above it once mirrored — so its height is a third
    of the screen and the parent goes two thirds of the way down.
    """
    if case == "no room right":
        return (screen[2] - menu.width() - 10, screen[1] + 100), None
    if case == "no room below":
        height = (screen[3] - screen[1]) // 3
        return (screen[0] + 240, screen[3] - height + 60), height
    return (screen[0] + 240, screen[1] + 240), None


@pytest.mark.parametrize("case", PYFIJI_SUBMENU_CASES)
def test_pyfijis_submenu_lands_where_windows_would_put_it(popups, case):
    """PyFiji's own widget, asserted against the *invariant* of each branch.

    Deliberately not against `submenu_origin`'s return value, which would only restate
    the function: each case checks the geometric relationship Fiji's own popup was
    measured to have, so the hook has to be reading the right item rect and the right
    size to satisfy it.

    Driven by positioning the parent rather than by opening menus for real: showing a
    QMenu installs a popup grab, and a suite that steals the pointer is worse than one
    that asserts the arithmetic the hook actually runs. `_windows_origin` *is* what
    `showEvent` moves to, so nothing here is stubbed.
    """
    inset = fiji_menubar.POPUP_CLIENT_INSET
    screen = _screen_for_cases()
    menu, sub = _sub_and_parent(popups)
    menu.resize(menu.sizeHint())
    at, height = _case_geometry(case, menu, sub, screen)
    menu.move(*at)
    sub.resize(sub.sizeHint().width(), height or sub.sizeHint().height())
    item = menu.actionGeometry(sub.menuAction())
    top_left = menu.mapToGlobal(item.topLeft())
    item_right, item_top = top_left.x() + item.width(), top_left.y()
    item_bottom = item_top + item.height()
    origin = sub._windows_origin()
    assert origin is not None, case
    x, y = origin
    if case == "no room right":
        assert item_right - inset + sub.width() > screen[2]         # would not fit
        assert x + sub.width() == menu.x() + inset                  # so it mirrored
    else:
        assert x + inset == item_right
    if case == "no room below":
        assert item_top - inset + sub.height() > screen[3]          # would not fit
        assert y + sub.height() - inset == item_bottom              # so it mirrored
    else:
        assert y + inset == item_top


def test_a_top_level_drop_down_is_left_to_qt_on_purpose(popups):
    """The boundary of this change, asserted so it cannot drift into a silent answer.

    Where a drop-down sits against its *menu-bar* item is a separate question that has
    never been measured — Fiji's captured popup was shown at an explicit position, so it
    says nothing about it — and answering it by accident here would be worse than
    leaving Qt's placement in plain sight. Two halves: the top-level menus are plain
    QMenus, and an `Ij1Menu` with no parent recorded declines to move even so.
    """
    for name, menu, _ in popups:
        assert not isinstance(menu, Ij1Menu), name
    orphan = Ij1Menu("Adjust")
    assert orphan.parent_menu is None
    assert orphan._windows_origin() is None


def test_a_submenu_too_tall_to_mirror_keeps_qts_position(popups):
    """The one place the rule stops, and it stops by declining rather than by guessing.

    Mirroring a submenu taller than the space above its parent item would put it off the
    top of the monitor. Windows clamps and scrolls instead, which is a different surface
    and a different ticket, so `_windows_origin` returns None and Qt's answer stands.
    Reached live at 1280 px, which is what PyFiji's `Image > Type` measures at 49 items.
    """
    inset = fiji_menubar.POPUP_CLIENT_INSET
    screen = _screen_for_cases()
    menu, sub = _sub_and_parent(popups)
    menu.resize(menu.sizeHint())
    menu.move(screen[0] + 240, screen[3] - 340)
    sub.resize(sub.sizeHint().width(), (screen[3] - screen[1]) - 100)
    item = menu.actionGeometry(sub.menuAction())
    bottom = menu.mapToGlobal(item.topLeft()).y() + item.height()
    assert bottom + inset - sub.height() < screen[1]    # the mirror would go off-screen
    assert sub._windows_origin() is None
