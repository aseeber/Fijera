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
firmer half, measured out of Fiji's own JVM. ~~One thing stays unasserted for want of a
measurement: the check-mark glyph, which is a resource inside `awt.dll`.~~ **The glyph is
asserted now, and it never wanted a measurement — the measurement was in the reference
all along (#22).** Its 21 pixels are the checked `16-bit` row of the same capture, so the
last section here diffs PyFiji's against Fiji's own rather than against a transcription of
`check.bmp`.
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
    """Actions Qt actually laid out.

    Written for the collapse #27 has since turned off: a plain `QMenu` still gives a null
    rect to a leading, trailing or repeated separator, and `pyfiji.ij1.menus` is scaffolding
    whose `Window` table ends with one. For an `Ij1Menu` this is now every action, which is
    the finding rather than a reason to drop the helper — several tests below compare it
    against `actions()` on purpose.
    """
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
        width += fiji_menubar.popup_width_pad()      # one item, so no separator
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
# The width formula, and the two terms Windows' pad is made of (#26)
# --------------------------------------------------------------------------
#: `tools/menupopup.py --width-probe`, as name -> (widest item request, whether the popup
#: has a row Windows measures itself, granted client width). One case is one popup, and the
#: names say what each one changes against the case above it.
WIDTH_PROBE = {
    "nine labels, one separator": (111, True, 147),
    "nine labels, no separator": (111, False, 125),
    "nine labels, five separators": (111, True, 147),
    "three wide labels": (155, False, 169),
    "...and a separator": (155, True, 191),
    "...and a STRING row instead": (155, True, 191),
    "...and an MF_POPUP item": (155, False, 169),
    "...and a checked item": (155, False, 169),
    "...and twelve more rows": (155, False, 169),
    "accelerators on some items": (206, False, 220),
    "accelerators on every item": (215, False, 229),
    "one item 'A', no separator": (41, False, 55),
    "one item 'A', separator": (41, True, 77),
    "one item 'Adjust', no separator": (53, False, 67),
    "one item 'Adjust', separator": (53, True, 89),
    "one item 'a disabled item', no separator": (111, False, 125),
    "one item 'a disabled item', separator": (111, True, 147),
    "one item 'Brightness/Contrast...', no separator": (155, False, 169),
    "one item 'Brightness/Contrast...', separator": (155, True, 191),
}

#: The same probe with a real `MF_POPUP` child opened by `MN_OPENHIERARCHY`, as
#: (parent has a separator, child has one) -> (parent client, child client). The parent's
#: widest request is 111 throughout and the child's 155.
WIDTH_CROSS = {(False, False): (125, 169), (False, True): (125, 191),
               (True, False): (147, 169), (True, True): (147, 191)}


def test_the_width_pad_is_two_terms_and_not_one():
    """Windows adds 14, and 22 more to a popup that has a separator in it.

    Every popup measured for this project, and they no longer need two rules between them:
    Fiji's own `PopupMenu` 111 -> 147 and the accelerator probe 206 -> 242 both have a
    separator; Fiji's 70-row submenu 175 -> 189 does not.

    The single 36 that stood here was not carelessly derived, and how it survived is worth
    keeping: it was measured on two popups that *both* had a separator, and the test that
    confirmed it at a second request asserted `popup_width([185]) == 221` -- arithmetic, and
    185 was never a measurement at all but the request ADR 0006 computed for a popup that
    could not carry accelerators. A pad measured once and re-derived once reads exactly like
    a pad measured twice.
    """
    assert fiji_menubar.POPUP_WIDTH_PAD == 14
    assert fiji_menubar.POPUP_SEPARATOR_WIDTH_PAD == 22
    assert fiji_menubar.popup_width([111], separator=True) == 147
    assert fiji_menubar.popup_width([206], separator=True) == 242
    assert fiji_menubar.popup_width([175]) == 189
    # and the pair that isolates it: the same nine labels, separator taken out
    assert fiji_menubar.popup_width([111]) == 125


def test_the_probe_sweep_reproduces_every_width_windows_granted():
    """All nineteen cases, each changing one thing against a fixed item set.

    What they rule out, every one of them by measurement rather than by argument: an
    `MF_POPUP` item's arrow column, an accelerator column on some items or on all of them,
    a checked item's gutter, the row count, the request's magnitude, and how many
    separators there are. What they rule *in* is broader than a separator -- a plain
    `MF_STRING` row does it too, and a separator is simply the only row AWT ever leaves for
    Windows to measure.
    """
    for name, (request, separator, granted) in WIDTH_PROBE.items():
        assert fiji_menubar.popup_width([request], separator) == granted, name


def test_the_separator_term_widens_the_popup_rather_than_flooring_it():
    """A flat 22 px at every magnitude, which is what says it is not a minimum width.

    The distinction is the whole shape of the rule: a separator with a large intrinsic
    width would pin a narrow popup and leave a wide one alone, so the two hypotheses agree
    on the case it was first seen in and disagree everywhere else. Measured from 41 to 206.
    """
    pairs = [(request, granted) for request, separator, granted in WIDTH_PROBE.values()
             if separator]
    assert len({granted - request for request, granted in pairs}) == 1
    assert len({request for request, _ in pairs}) >= 4      # not one magnitude repeated
    assert min(granted for _, granted in pairs) < max(request for request, _ in pairs)


def test_each_popup_gets_the_pad_its_own_rows_earn():
    """The 2x2 cross, which is here because Fiji's own evidence cannot settle it.

    Fiji's two popups differ in *two* ways at once -- a `PopupMenu` with a separator got 36
    and a submenu without one got 14 -- so on that evidence alone "is a submenu" explains
    the difference as well as "has a separator" does. A parent and a real `MF_POPUP` child,
    with the separator put in one, the other, both or neither, separates them: each popup
    depends only on its own rows, and being a submenu costs nothing.
    """
    for (parent_sep, child_sep), (parent, child) in WIDTH_CROSS.items():
        assert fiji_menubar.popup_width([111], parent_sep) == parent
        assert fiji_menubar.popup_width([155], child_sep) == child


def test_the_item_request_is_measureselfs_arithmetic():
    """Label advance plus one gutter, and an accelerator adds its advance plus a
    second gutter -- `MeasureSelf` lines 573-580. The second gutter is what reserves
    the right-hand column the accelerator is drawn `TA_RIGHT` into."""
    assert fiji_menubar.popup_item_width(98) == 98 + 13 == 111
    assert fiji_menubar.popup_item_width(79, 80) == 79 + 13 + 80 + 13 == 185


def test_every_drop_down_is_as_wide_as_awt_would_have_asked_for(popups):
    """The headline. Every popup's item width is `max(request)` plus Windows' own pad.

    Note what this rules out, and would not have caught as a total: Qt adds the
    widest accelerator in the menu *on top of* whatever the style returns, where AWT
    puts each accelerator inside its own item's width. Those coincide only when the
    widest label and the widest accelerator are the same item, which in these eight
    menus they never are -- so the naive version is 36 to 85 px too wide, per menu.

    The separator term is per popup (#26), so it is read off each menu rather than passed
    in: seven of these eight have a separator and `Plugins` does not, which is the case the
    old single pad drew 22 px too wide.

    Read off `actions()` and not off `_live`, which used to be the difference between 248
    and 226 px on the `Window` menu: Qt dropped its trailing separator from the layout and
    Windows charges 22 px for it either way. #27 turned Qt's collapse off, so the two lists
    now agree here — the reading stays because it is the one that is right for both, and
    `test_a_separator_widens_a_drop_down_by_the_measured_amount` still exercises the
    disagreement on a plain `QMenu`, which collapses.
    """
    for name, menu, _ in popups:
        live = _live(menu)
        want = fiji_menubar.popup_width(
            [_request(menu, a) for a in live if not a.isSeparator()],
            any(a.isSeparator() for a in menu.actions()))
        got = {menu.actionGeometry(a).width() for a in live}
        assert got == {want}, f"{name}: {sorted(got)} against {want}"


def test_a_separator_widens_a_drop_down_by_the_measured_amount(real_fonts):
    """The term through Qt's own layout, not just through the arithmetic.

    Two menus of the same items, one with a separator, and the widths must differ by
    exactly `POPUP_SEPARATOR_WIDTH_PAD`. This is the assertion a style that ignored the
    term would fail -- `test_every_drop_down_...` would still pass if `_has_separator` were
    stubbed to a constant, because then both sides of it would be wrong together.
    """
    from PySide6.QtWidgets import QMenu
    widths = []
    for separator in (False, True):
        menu = QMenu()
        menu.setStyle(Ij1MenuStyle())
        menu.setFont(ij_font(menus.MENU_FONT_SIZE))
        for label in ("Brightness/Contrast...", "Window/Level...", "Color Balance..."):
            menu.addAction(label)
        if separator:
            menu.addSeparator()
        _KEEP_ALIVE.append(menu)
        menu.resize(menu.sizeHint())
        widths.append(menu.width())
    assert widths[1] - widths[0] == fiji_menubar.POPUP_SEPARATOR_WIDTH_PAD
    # ...and both against Windows: the probe was granted 169 and 191 for these labels.
    inset = 2 * fiji_menubar.POPUP_CLIENT_INSET
    assert widths == [WIDTH_PROBE["three wide labels"][2] + inset,
                      WIDTH_PROBE["...and a separator"][2] + inset]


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


def test_the_check_mark_sits_in_the_gutter_the_labels_leave_empty():
    """Where the glyph goes, which is all #20 read out of this row.

    `16-bit` is checked, and its ink starts at column 2 -- inside the 13 px gutter,
    where every unchecked label starts at 13. #20 stopped here and split the glyph out
    as a licensing question, which it was; what it did not notice is that the same row
    carries all 21 pixels of the thing. See the last section, which asserts them.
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
    assert fiji_menubar.popup_width(requests, separator=True) == 242


def test_the_width_pad_survives_a_real_accelerator_column():
    """#20 measured the pad with no accelerator rendered; this is with one.

    Windows only ever sees the integer `WM_MEASUREITEM` returns, so it cannot know an
    accelerator is inside it — but that was an argument, and this is the measurement.
    Granted 242 for a widest request of 206, and this popup's item 3 is a separator, so it
    is a `separator=True` case (#26). The accelerator column is separately ruled out as a
    cause of the 22 in `WIDTH_PROBE`, which holds it on some items and then on all of them.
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
    assert any(label == "-" for label, _, _ in ACCEL_ITEMS)
    assert fiji_menubar.popup_width(requests, separator=True) == ACCEL_ITEM_W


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


def test_a_menu_told_no_parent_at_all_is_left_to_qt(popups):
    """`Ij1Menu`'s own default, which both rules are opt-ins to.

    Neither rule may be guessed at from a menu that was not told what it hangs off, so
    the class stays usable as a plain `QMenu` and declines to move.
    """
    orphan = Ij1Menu("Adjust")
    assert orphan.parent_menu is None and orphan.parent_bar is None
    assert orphan._windows_origin() is None


def test_a_submenu_too_tall_to_mirror_goes_to_the_monitors_bottom(popups):
    """The third fallback, which #23's cases never reached and #24 measured (#24).

    When mirroring would put the submenu off the top of the monitor, Windows pins its
    window bottom to the monitor's bottom. This used to return None and let Qt's answer
    stand — correct by accident, since Qt lands on the same pixel — and the rule now says
    so out loud. Reached live at 1280 px, which is what PyFiji's `Image > Type` measures
    at 49 items, and it is where Fiji's 53-row `File ▸ Import` lands too.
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
    assert sub._windows_origin() == (
        menu.mapToGlobal(item.topRight()).x() + 1 - inset, screen[3] - sub.height())


# --------------------------------------------------------------------------
# Where a top-level drop-down goes (#25)
# --------------------------------------------------------------------------
#: Measured on **Fiji's own menu bar**, and the only rung-1 route to it is a person's
#: index finger: `AwtMenu::AddItem` passes the peer pointer as `lpNewItem` under
#: `MF_OWNERDRAW`, so no Fiji menu item's label is a *string* in the `HMENU` and
#: `SC_KEYMENU` has no mnemonic to match. `WM_NCLBUTTONDOWN`/`HTMENU` and `SC_MOUSEMENU`
#: do nothing when sent, and #23's `MN_*` messages address a popup window that does not
#: exist until a menu is already open. Re-measurable with `tools/menupopup.py
#: --dropdown`, which parks Fiji low enough that one click reaches both branches.
#:
#: Each entry is (bar item rect, drop-down window rect, label, items, separators), right
#: and bottom exclusive, on the same (0, 0, 2560, 1440) monitor as `FIJI_SUBMENU`. The
#: item counts are `docs/wayfinder/fiji-vs-imagej1.md`'s, gathered for another reason
#: entirely, and they predict both heights exactly — see the height test.
FIJI_DROPDOWN = {
    # `Window` at 180 px still fits below the band with the frame near the screen bottom.
    "below": ((1886, 1168, 1953, 1187), (1886, 1187, 2134, 1367), "Window", 8, 2),
    # `Plugins` at 1168 px cannot, and flips above it by exactly its own height.
    "above": ((1824, 1168, 1886, 1187), (1824, 0, 2040, 1168), "Plugins", 46, 2),
    # The SAME menu, one row taller, in the branch that fits neither way — and it slides
    # clear of its own bar item rather than covering it. #108, measured three times on
    # three separate passes at (1886, 246). Note the input no longer exists: `Plugins` was
    # 46 rows when the row above was measured and 47 once `TurboReg_-2.0.1.jar` was
    # installed (#105), which is the only reason this branch is reachable in this tree.
    "fits neither": ((1824, 1168, 1886, 1187), (1886, 246, 2102, 1440), "Plugins", 47, 2),
}

#: The two clamps, from `tools/menupopup.py --dropdown-probe` rather than from Fiji:
#: reaching one needs the menu bar within a drop-down's width of a monitor edge, which is
#: not a place anybody's Fiji window is. Rung 2 — Windows lays out and places, and only
#: the request is AWT's, reproduced with `MF_OWNERDRAW` item widths.
PROBE_DROPDOWN = {
    # A 100 px drop-down whose item ends 36 px short of the monitor's right edge.
    "clamped right": ((2481, 71, 2524, 90), (2460, 90, 2560, 200)),
    # The frame dragged off the left, so the item's own left is negative.
    "clamped left": ((-92, 71, -55, 90), (0, 90, 100, 200)),
}

#: The one place a menu bar of our own and AWT's disagree, and it is a **measurement**
#: rather than a residue (#108). In the fits-neither branch the probe's drop-down keeps
#: the bar item's left edge and covers it; Fiji's slides clear to the item's right edge.
#: `dropdown_origin` follows Fiji, so this case is the rule's own known divergence and is
#: asserted as one — never fed to the tests that say the rule reproduces a reading.
#: `tools/menupopup.py --dropdown-sweep` is the thirteen cases that bound it.
PROBE_COVERS_ITS_ITEM = ((124, 531, 178, 550), (124, 134, 224, 1440))


def _dropdown_case(table, name):
    item, popup = table[name][0], table[name][1]
    return item, popup, (popup[2] - popup[0], popup[3] - popup[1])


def _popup_height(items, separators):
    """What a drop-down of `items` rows, `separators` of them separators, measures."""
    return ((items - separators) * fiji_menubar.POPUP_ITEM_H
            + separators * fiji_menubar.POPUP_SEPARATOR_H
            + 2 * fiji_menubar.POPUP_CLIENT_INSET)


@pytest.mark.parametrize("case", list(FIJI_DROPDOWN))
def test_dropdown_origin_reproduces_where_windows_put_fijis(case):
    """One rule, and the real application's own numbers on the other side of it."""
    item, popup, size = _dropdown_case(FIJI_DROPDOWN, case)
    assert fiji_menubar.dropdown_origin(item, size, FIJI_MONITOR) == popup[:2]


@pytest.mark.parametrize("case", list(PROBE_DROPDOWN))
def test_dropdown_origin_reproduces_the_probes_three_remaining_branches(case):
    """The branches Fiji's own window cannot be put in a position to reach."""
    item, popup, size = _dropdown_case(PROBE_DROPDOWN, case)
    assert fiji_menubar.dropdown_origin(item, size, FIJI_MONITOR) == popup[:2]


def test_a_drop_downs_window_abuts_the_bar_where_a_submenus_client_abuts_its_item():
    """The finding that stops this being `submenu_origin` rotated.

    Both rules put the popup against the item that opened it, but in different frames of
    reference, and the difference is one `POPUP_CLIENT_INSET`. A submenu's *client* meets
    its parent item, which is why the two *windows* overlap by 6 px. A drop-down's
    *window* meets the band, so its client stands 3 px clear of it and nothing overlaps.
    Asserted side by side, because either one alone reads as arbitrary.
    """
    inset = fiji_menubar.POPUP_CLIENT_INSET
    item, popup, _ = _dropdown_case(FIJI_DROPDOWN, "below")
    assert popup[1] == item[3]                          # window abuts
    assert popup[1] + inset == item[3] + inset          # so the client is an inset clear
    assert popup[0] == item[0]

    sub_parent, sub_item, sub_child = FIJI_SUBMENU["fits"]
    assert sub_child[0] + inset == sub_item[2]          # client abuts
    assert sub_parent[2] - sub_child[0] == 2 * inset    # so the windows overlap


def test_a_drop_down_that_will_not_fit_below_flips_to_the_items_top():
    """The vertical fallback, and that it is the item's edge rather than the monitor's.

    `Plugins` is 1168 px and the band was 1187 px down a 1440-tall screen, so Windows had
    1168 px above and 253 below. It put the drop-down's window *bottom* on the item's
    *top* — not on the monitor's bottom, which would have covered the bar.
    """
    item, popup, size = _dropdown_case(FIJI_DROPDOWN, "above")
    assert popup[3] == item[1]
    assert item[3] + size[1] > FIJI_MONITOR[3]          # would not have fitted below
    assert popup[3] != FIJI_MONITOR[3]                  # and it is not the screen edge


def test_a_drop_down_that_fits_neither_way_slides_clear_of_its_own_bar_item():
    """The third branch, on Fiji, and the *x* is the finding rather than the y (#108).

    With no room below or above, Windows pins the drop-down to the monitor's bottom — and
    moves it sideways so it does not cover the bar item that opened it. The window's left
    takes the item's **right**, so the shift is exactly the item's own width, 62 px here.

    **This test used to assert the opposite, and it was wrong in a way worth recording.**
    It read `popup[0] == item[0]` off the probe, called this *"the branch Qt gets wrong"*,
    and pinned 54 px as what `qmenubar.cpp:309-325` *would have* added. Qt shifts by the
    bar item's width in this branch, which is the same direction and the same magnitude as
    what Windows is now measured doing — so on this one branch Qt was right and the
    override was the defect. The rule is what changed, not the reading; see
    `test_where_a_menu_bar_of_our_own_and_awts_disagree`.
    """
    item, popup, size = _dropdown_case(FIJI_DROPDOWN, "fits neither")
    assert popup[0] == item[2], "the item's right edge"
    assert popup[0] - item[0] == item[2] - item[0] == 62, "shifted by the item's width"
    assert popup[3] == FIJI_MONITOR[3]
    assert item[3] + size[1] > FIJI_MONITOR[3]         # no room below
    assert item[1] - size[1] < FIJI_MONITOR[1]         # nor above
    # It clears the item outright rather than merely moving: nothing overlaps.
    assert popup[0] >= item[2] and popup[2] > item[2]


def test_where_a_menu_bar_of_our_own_and_awts_disagree():
    """The one divergence in this whole rule, and it is measured rather than left over.

    A `MF_POPUP`-then-owner-draw menu bar of our own, driven at Fiji's own parked `y` with
    Fiji's own item rect and Fiji's own 1194 px drop-down, keeps the item's **left** edge
    and covers the item. Fiji's slides clear. Ten menu-bar cases of `tools/menupopup.py
    --dropdown-sweep` rule out the `HMENU`'s shape, both ways of creating the item, the
    height the bar item requests and the gesture; three more drive Windows' positioner.

    What names the *move* is Windows' own positioner: `TrackPopupMenuEx` handed the bar item
    as `TPMPARAMS.rcExclude` puts the popup at 1886 — Fiji's pixel, from Fiji's item rect —
    and the same call with **no** exclude rect puts it at 1824. So the exclusion is what
    slides it, with a control saying so, and AWT's drop-down is excluded from its item where
    ours is not. It does not name *when*: that call slides right even when the popup fits
    above, where Fiji keeps the left edge, and its `y` is the work area's rather than the
    monitor's. One branch of two, one coordinate of two.

    `dropdown_origin` follows Fiji, because Fiji is the fidelity target (ADR 0001) and the
    probe is an instrument. That makes this case a *deliberate* disagreement, so it is
    asserted here as one and kept out of the parametrized "the rule reproduces this" tests
    — where it would otherwise read as the rule being broken.
    """
    item, popup = PROBE_COVERS_ITS_ITEM
    size = (popup[2] - popup[0], popup[3] - popup[1])
    assert item[3] + size[1] > FIJI_MONITOR[3]         # the same branch
    assert item[1] - size[1] < FIJI_MONITOR[1]
    assert popup[0] == item[0], "the probe keeps the item's left edge"
    assert popup[3] == FIJI_MONITOR[3], "and agrees with Fiji about the y"
    rule = fiji_menubar.dropdown_origin(item, size, FIJI_MONITOR)
    assert rule == (item[2], popup[1]), "the rule follows Fiji, so it disagrees here"
    assert rule[0] - popup[0] == item[2] - item[0] == 54, "by the item's width, again"


@pytest.mark.parametrize("case", ["clamped right", "clamped left"])
def test_a_drop_down_is_clamped_into_the_monitor_at_either_edge(case):
    """The horizontal fallbacks, which are the monitor's edges and not the item's.

    Worth pinning as a negative: a classic Windows menu might have right-*aligned* the
    drop-down to its item instead, and on the measured case the two answers are 21 px
    apart. It clamps.
    """
    item, popup, size = _dropdown_case(PROBE_DROPDOWN, case)
    if case == "clamped right":
        assert popup[2] == FIJI_MONITOR[2]
        assert item[0] + size[0] > FIJI_MONITOR[2]     # would have overflowed
        assert popup[0] != item[2] - size[0]           # and it is not item-aligned
    else:
        assert popup[0] == FIJI_MONITOR[0]
        assert item[0] < FIJI_MONITOR[0]               # the item itself is off-screen


@pytest.mark.parametrize("case", list(FIJI_DROPDOWN))
def test_the_measured_drop_down_heights_are_their_item_counts_alone(case):
    """A free confirmation of three popup constants, at two sizes 6.5x apart.

    Both drop-downs came out at exactly the height their item count predicts from
    `POPUP_ITEM_H`, `POPUP_SEPARATOR_H` and `POPUP_CLIENT_INSET` — 180 px and 1168 px —
    using counts `docs/wayfinder/fiji-vs-imagej1.md` gathered to compare Fiji with ij1.
    Nothing about this ticket needed it, which is what makes it evidence: three numbers
    pinned from a 239 px popup hold on one nearly five times taller.
    """
    _, popup, size = _dropdown_case(FIJI_DROPDOWN, case)
    _, _, _, items, separators = FIJI_DROPDOWN[case]
    assert size[1] == _popup_height(items, separators)


def test_fijis_own_window_drop_down_is_the_width_pyfiji_asks_for():
    """#21's accelerator chain, confirmed at rung 1 by a capture taken for #25.

    #21 pinned `Ctrl+Close Bracket` from Fiji's JVM and then had to check the *width* it
    implies against a probe of our own, because no real drop-down could be opened. This
    ticket opened one, and `Window` -- the menu that carries that accelerator -- came back
    **248 px** wide, which is exactly what PyFiji lays out. So `accelerator_text`,
    `ACCEL_ADVANCES`, `popup_item_width`, `popup_width` and `POPUP_WIDTH_PAD` compose to
    the real application's own number and not merely to a reproduction of its request.

    The width and not the height: PyFiji's `Window` table is scaffolding with fewer rows
    than Fiji's. The width is set by the widest item, and that item is `Show All` plus its
    accelerator -- so this test depends on the scaffolding still carrying that one row,
    which is a dependency worth naming rather than discovering.
    """
    from pyfiji.ui.main_window import MainWindow
    _, popup, _ = _dropdown_case(FIJI_DROPDOWN, "below")
    assert FIJI_DROPDOWN["below"][2] == "Window"
    win = MainWindow()
    win.ensurePolished()
    win.layout().activate()
    _KEEP_ALIVE.extend([win] + win.menubar.actions())
    menu = next(a.menu() for a in win.menubar.actions() if a.text() == "Window")
    assert any("Show All" in a.text() for a in _live(menu))
    menu.resize(menu.sizeHint())
    assert menu.width() == popup[2] - popup[0] == 248


# --------------------------------------------------------------------------
# Which separators get a row of their own (#27)
# --------------------------------------------------------------------------
#: Fiji's own `Window` drop-down, row for row, out of the menu dump #8 took from the
#: running application with nothing open — the state a teammate sees on launch. Two
#: adjacent separators, because ij1 ends the menu with `addSeparator()` (`Menus.java:240`,
#: and `WINDOW_MENU_ITEMS` is 6 counting it) and Fiji's legacy bridge opens its own block
#: with a second one.
#:
#: **`Console` is a bridge row, and calling it a runtime window-list entry was a misreading
#: this comment carried from #27 until somebody checked.** The inventory measured it as
#: `generator=scijava` with `command:org.scijava.ui.swing.console.ShowConsole` — a static
#: row of the legacy bridge, `fiji_bridge_rows.tsv` line 145 with 144's separator ahead of
#: it — so #71 built it, and on an install PyFiji shows all eight of these rows in this
#: order (`tests/test_bridge_rows.py`). The runtime window list is a different mechanism
#: that nothing here reaches: `Menus.java:1362-1440`, indexing off `WINDOW_MENU_ITEMS`.
#:
#: Kept as a constant all the same, because these tests want Fiji's *shape* — which
#: separators earn a row — with no install and nothing built, which is the one thing
#: `menus.menu_bar()` cannot hand them.
FIJI_WINDOW_ROWS = ("Show All", "Main Window [enter]", "Put Behind [tab]", "Cascade",
                    "Tile", "-", "-", "Console")

#: What Windows laid out for each separator position, from `tools/menupopup.py
#: --separator-probe`: labels -> (rows laid out, window height). Rung 2 — Windows lays the
#: popup out and `GetMenuItemRect` reports it, and only the request is ours. Rung 1 is the
#: captured `Window` drop-down below, which is one of these cases in the real application.
SEPARATOR_PROBE = {
    ("8-bit", "16-bit", "32-bit", "-"): (4, 93),
    ("8-bit", "-", "-", "16-bit"): (4, 76),
    ("-", "8-bit", "16-bit"): (3, 67),
    ("8-bit", "-", "-", "-"): (4, 59),
    FIJI_WINDOW_ROWS: (8, 180),
}


def _rows_qt_would_lay_out(labels):
    """`QMenuPrivate::getLastVisibleAction` drops trailing separators; then
    `updateActionRects` skips one that follows another, with `previousWasSeparator`
    initialised **true** so a leading one goes as well. Transcribed so the test can say
    what Qt's answer would have been rather than only that it differs."""
    last = len(labels) - 1
    while last >= 0 and labels[last] == "-":
        last -= 1
    keep, previous_was_separator = [], True
    for label in labels[:last + 1]:
        if previous_was_separator and label == "-":
            continue
        previous_was_separator = (label == "-")
        keep.append(label)
    return keep


def _row_heights(labels):
    return [fiji_menubar.POPUP_SEPARATOR_H if l == "-" else fiji_menubar.POPUP_ITEM_H
            for l in labels]


def _menu_of(labels, cls=Ij1Menu):
    menu = cls()
    menu.setStyle(Ij1MenuStyle())
    menu.setFont(ij_font(menus.MENU_FONT_SIZE))
    for label in labels:
        menu.addSeparator() if label == "-" else menu.addAction(label)
    _KEEP_ALIVE.append(menu)
    menu.resize(menu.sizeHint())
    return menu


def test_fijis_own_window_drop_down_has_two_etches_nine_pixels_apart():
    """Rung 1, out of an asset that had been in the tree since #25 unexamined.

    The whole ticket turns on whether Windows really draws a separator Qt would collapse,
    and the answer was already photographed: `menubar-dropdown-641x215.png` is Fiji's own
    `Window` drop-down, and it carries **two** etches one `POPUP_SEPARATOR_H` apart. No
    launch, no probe, no person — the same lesson as the toolbar reference, that an asset
    nobody looks at is not yet evidence.

    Walking `FIJI_WINDOW_ROWS` down from the captured frame and landing on both etches is
    the assertion: it can only come out right if the row list, both row heights and the
    inset are all right, and it ends exactly on the frame's inner bottom.
    """
    import os
    path = "docs/wayfinder/menubar-dropdown-641x215.png"
    if not os.path.exists(path):
        pytest.skip(f"{path} is not in the tree")
    from PIL import Image
    arr = np.asarray(Image.open(path).convert("RGB"))
    border = np.array(fiji_menubar.POPUP_BORDER, np.uint8)

    # The drop-down's own frame: the only full-width runs of border colour in the strip.
    width = FIJI_DROPDOWN["below"][1][2] - FIJI_DROPDOWN["below"][1][0]
    full = [y for y in range(arr.shape[0])
            if int((arr[y] == border).all(axis=1).sum()) == width]
    top, bottom = full[0], full[-1]
    columns = np.nonzero((arr[top] == border).all(axis=1))[0]
    left = int(columns.min())
    assert (width, bottom - top + 1) == (248, 180), "not the pinned 248x180 drop-down"

    # A separator is a border row then a white one, inset 1 px inside the 3 px frame.
    inset = fiji_menubar.POPUP_CLIENT_INSET + fiji_menubar.POPUP_SEPARATOR_INSET_X
    span = slice(left + inset, left + width - inset)

    def spans(y, colour):
        return bool((arr[y, span] == np.array(colour, np.uint8)).all(axis=1).all())

    etch, white = fiji_menubar.POPUP_SEPARATOR_ETCH
    found = [y for y in range(top + 1, bottom)
             if spans(y, etch[1]) and spans(y + 1, white[1])]

    # ...and where `FIJI_WINDOW_ROWS` says they are, walked from the frame.
    y, want = top + fiji_menubar.POPUP_CLIENT_INSET, []
    for label, height in zip(FIJI_WINDOW_ROWS, _row_heights(FIJI_WINDOW_ROWS)):
        if label == "-":
            want.append(y + etch[0])
        y += height
    assert found == want, f"etch rows {found} against {want}"
    assert len(found) == 2 and found[1] - found[0] == fiji_menubar.POPUP_SEPARATOR_H
    assert y - 1 == bottom - fiji_menubar.POPUP_CLIENT_INSET, "rows overran the frame"


@pytest.mark.parametrize("labels", list(SEPARATOR_PROBE))
def test_windows_lays_out_every_separator_wherever_it_sits(labels):
    """Windows has no collapsing rule, so the row list and the item list are one list.

    Measured over the three positions Qt treats specially — trailing, repeated and
    leading — plus a triple and Fiji's own rows, which come out at the **180 px** #25
    measured off the real drop-down. `popup_height` needed no change to predict any of
    them, which is the finding stated as an absence.
    """
    rows, window = SEPARATOR_PROBE[labels]
    assert rows == len(labels), "Windows dropped a row"
    assert fiji_menubar.popup_height(_row_heights(labels)) == window


def test_pyfijis_two_etches_are_fijis_own_pixels(real_fonts):
    """The ticket's claim against the real application's pixels, not just its geometry.

    PyFiji, fed Fiji's own eight rows, comes out **248x180** — the drop-down's measured
    size — and 95.5% of the capture's pixels are exactly equal. What is asserted is the
    part with no rasteriser wiggle room in it, per #14's rule: **both separator rows and
    the whole frame are pixel-identical**, 0 differing pixels across 18 rows of etch and
    six of border. The residual is entirely glyph interiors, which is antialiasing
    coverage and stays for eyes on the committed sheet with deliberately no tolerance.

    Fed the measured rows rather than taken from `pyfiji.ij1.menus`, which has no window
    list — see `FIJI_WINDOW_ROWS`. So this tests the *rule*, on the real application's
    rows, against the real application's pixels.
    """
    import os
    path = "docs/wayfinder/menubar-dropdown-641x215.png"
    if not os.path.exists(path):
        pytest.skip(f"{path} is not in the tree")
    from PIL import Image
    # Where in the strip the drop-down is, from `FIJI_DROPDOWN['below']` and the asset's
    # own layout: the band is above it, so the popup's top is the band's footprint.
    asset = np.asarray(Image.open(path).convert("RGB"))
    left, top = 342, 27
    width, height = 248, 180
    fiji = asset[top:top + height, left:left + width]

    labels = tuple("Show All\tCtrl+Close Bracket" if row == "Show All" else row
                   for row in FIJI_WINDOW_ROWS)
    menu = _menu_of(labels)
    mine = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
    mine = np.frombuffer(mine.constBits(), np.uint8, mine.sizeInBytes()).reshape(
        mine.height(), mine.bytesPerLine() // 4, 4)[:, :mine.width(), 2::-1].copy()
    assert mine.shape == fiji.shape == (height, width, 3)

    differs = np.any(mine != fiji, axis=2)
    inset = fiji_menubar.POPUP_CLIENT_INSET
    assert not differs[:inset].any() and not differs[height - inset:].any(), \
        "the frame is not Fiji's"
    y = inset
    for label, row in zip(labels, _row_heights(labels)):
        if label == "-":
            assert not differs[y:y + row].any(), f"the separator at y={y} is not Fiji's"
        y += row
    # And the residual is glyphs and nothing else, so a regression that moved a row would
    # not hide inside it: every differing pixel is inside an item's text band.
    assert differs.sum() < differs.size // 20, f"{differs.sum()} pixels differ"


@pytest.mark.parametrize("labels", list(SEPARATOR_PROBE))
def test_pyfiji_lays_out_the_rows_windows_did(labels, real_fonts):
    """The same five popups through Qt, which is what the property buys.

    Heights only: these labels are the probe's, so the widths are not a claim about
    anything, and `test_every_drop_down_is_as_wide_as_awt_would_have_asked_for` owns that.
    """
    rows, window = SEPARATOR_PROBE[labels]
    menu = _menu_of(labels)
    assert len(_live(menu)) == rows
    assert [menu.actionGeometry(a).height() for a in menu.actions()] == _row_heights(labels)
    assert menu.height() == window


def test_qt_collapses_these_rows_until_it_is_told_not_to(real_fonts):
    """The Qt behaviour this leans on, pinned so a version that changes it fails loudly.

    Also pins the *mechanism*, which the ticket had wrong and this repo repeated twice: it
    is `QMenu::separatorsCollapsible`, a widget property defaulting to true, and **not** a
    style hint — Qt 6 has no `SH_Menu_CollapseSeparators`, so a style could not have
    reached it. `QMenuPrivate::collapsibleSeparators` is what `getLastVisibleAction` and
    `updateActionRects` read.
    """
    from PySide6.QtWidgets import QMenu
    assert not hasattr(QStyle.StyleHint, "SH_Menu_CollapseSeparators")
    assert QMenu().separatorsCollapsible() is True
    assert Ij1Menu().separatorsCollapsible() is False

    plain = _menu_of(FIJI_WINDOW_ROWS, cls=QMenu)
    collapsed = _rows_qt_would_lay_out(FIJI_WINDOW_ROWS)
    assert len(_live(plain)) == len(collapsed) == len(FIJI_WINDOW_ROWS) - 1
    assert plain.height() == fiji_menubar.popup_height(_row_heights(collapsed)) == 171
    # 9 px short of Fiji's 180, and `Console` a row too high with it.
    assert SEPARATOR_PROBE[FIJI_WINDOW_ROWS][1] - plain.height() == \
        fiji_menubar.POPUP_SEPARATOR_H


def test_a_hidden_row_is_still_not_a_row(real_fonts):
    """`Ij1Menu._rows` reads Qt's rects and drops the empty ones, and #27 took away the
    only thing that used to produce one.

    A surviving mutation is what found this: with the collapse off, deleting the
    `isEmpty()` filter changed nothing anywhere in the suite, because no menu it builds
    has a null rect any more. The filter is not dead, though — Qt gives one to a hidden
    action too, and the clamp reads these rows to decide whether a popup scrolls, so an
    invisible row counted as 26 px would shorten a popup that did not need it. So this
    exercises what the collapse used to, on the state that still reaches it.
    """
    menu = _menu_of(("Cascade", "-", "Tile", "Console"))
    hidden = menu.actions()[-1]
    hidden.setVisible(False)
    menu.resize(menu.sizeHint())
    assert [a.text() for a in menu.actions() if a.isVisible()] != \
        [a.text() for a in menu.actions()]
    assert len(menu._rows()) == 3
    assert menu.height() == fiji_menubar.popup_height(_row_heights(("x", "-", "y")))


def test_the_rows_that_stopped_collapsing_are_still_unfocusable(real_fonts):
    """What the property does *not* reach, checked rather than assumed.

    Qt skips separators in keyboard navigation by `isSeparator()` and not by rect, so
    giving them rects cannot make them selectable — but a trailing separator that became
    focusable would be a real regression, so this drives the keys instead of reasoning
    about them. Both menus visit the two real items only.
    """
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QMenu
    for cls in (Ij1Menu, QMenu):
        menu = _menu_of(("Cascade", "-", "-", "Tile", "-"), cls=cls)
        seen = []
        for _ in range(4):
            menu.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key_Down,
                                         Qt.NoModifier))
            action = menu.activeAction()
            seen.append(None if action is None else action.text())
        assert seen == ["Cascade", "Tile", "Cascade", "Tile"], f"{cls.__name__}: {seen}"


def test_the_width_term_does_not_move_when_the_rows_do(real_fonts):
    """#26's regression guard, because the two findings touch the same menus.

    The separator term is charged per *popup* off `actions()`, so it cannot depend on
    whether Qt laid the separator out — and now that PyFiji's separators all get rows, a
    reading that had quietly switched to the layout would still look right on `Window`.
    Two menus of the same rows, one collapsing and one not: same width, different height.
    """
    from PySide6.QtWidgets import QMenu
    rows = ("Brightness/Contrast...", "Window/Level...", "-")
    kept, dropped = _menu_of(rows), _menu_of(rows, cls=QMenu)
    assert kept.width() == dropped.width()
    assert kept.height() - dropped.height() == fiji_menubar.POPUP_SEPARATOR_H
    inset = 2 * fiji_menubar.POPUP_CLIENT_INSET
    assert kept.width() == WIDTH_PROBE["...and a separator"][2] + inset


def test_pyfijis_own_window_drop_down_draws_its_trailing_separator(popups):
    """The change reaching the application, not just a menu a test built.

    `pyfiji.ij1.menus` is the one place PyFiji's own tables carry an edge separator, and it
    is the same one ij1 has: `Window` ends with a `-`. Its height is now every row in the
    table, so the etch at the bottom is drawn. It is still 9 px short of Fiji's 180 and 26
    more short of it than that, and **that is ij1's own behaviour with no install rather
    than a missing mechanism**: Fiji's `Console` row and the separator before it are two
    rows of the legacy bridge's table (`fiji_bridge_rows.tsv` 144-145), the bridge ships
    inside the install, and ADR 0017 §4 makes a row an install does not supply simply
    absent. This suite runs bare, so it reads the shorter menu; `tests/test_bridge_rows.py`
    reads all eight against the install. Stated rather than papered over, since #26's lesson
    is that a number nobody has provenance for gets quoted back — which is exactly how
    *"runtime entries the scaffolding has no mechanism for"* outlived #71 building the row.
    """
    menu = next(m for name, m, _ in popups if name == "Window")
    rows = menus.menu_rows("Window")
    table = [row if isinstance(row, str) else row[0] for row in rows]
    assert table[-1] == "-", "the scaffolding Window table no longer ends with a separator"
    assert [a.isSeparator() for a in _live(menu)] == [l == "-" for l in table]
    assert menu.height() == fiji_menubar.popup_height(_row_heights(table))
    assert menu.height() < SEPARATOR_PROBE[FIJI_WINDOW_ROWS][1]


@pytest.fixture(scope="module")
def bar_win(real_fonts):
    """A MainWindow of this section's own, because these tests move the *window*.

    Every other section reads the shared `win` without caring where it is; these cannot,
    since a drop-down's position is a function of the bar item's screen rect.
    """
    from pyfiji.ui.main_window import MainWindow
    w = MainWindow()
    w.ensurePolished()
    w.layout().activate()
    _KEEP_ALIVE.extend([w] + w.menubar.actions())
    return w


def _bar_item(bar_win, index, at, height=None):
    """Move the window to `at` and return (menu, the item's *band* rect, Qt's rect).

    The band and not the footprint, which is the whole of Qt's vertical error: a
    `QMenuBar` action rect is 20 px including the border row below the band, and Windows
    hangs the drop-down off the 19 px band. Both are returned so a test can assert the
    difference rather than assume it.
    """
    bar = bar_win.menubar
    bar_win.move(*at)
    action = bar.actions()[index]
    menu = action.menu()
    hint = menu.sizeHint()
    menu.resize(hint.width(), height or hint.height())
    rect = bar.actionGeometry(action)
    top_left = bar.mapToGlobal(rect.topLeft())
    band = (top_left.x(), top_left.y(),
            top_left.x() + rect.width(), top_left.y() + fiji_menubar.BAND_HEIGHT)
    return menu, band, rect


def test_every_pyfiji_drop_down_knows_its_menu_bar(win, popups):
    """The wiring, which is what makes the rule reachable at all.

    A drop-down built with `addMenu(str)` is a plain QMenu and takes Qt's placement. All
    eight have to be `Ij1Menu`s that were told the bar, and none may have been told a
    parent *menu* as well — the two rules are chosen by which parent is set, so a menu
    holding both would silently take the submenu branch.
    """
    assert len(popups) == 8
    for name, menu, _ in popups:
        assert isinstance(menu, Ij1Menu), name
        assert menu.parent_bar is win.menubar, name
        assert menu.parent_menu is None, name


def test_pyfijis_drop_down_hangs_off_the_band_and_not_the_footprint(bar_win):
    """The ordinary case, and the one-pixel divergence stated as the test's own subject.

    `_windows_origin` has to land on the band's bottom row. Qt's own answer is
    `actionRect.bottomLeft() + QPoint(0, 1)`, which is one lower because the action rect
    carries `BORDER_HEIGHT` that the band does not — so the assertion is not just "the
    rule holds" but "it holds against the rect Windows uses, not the rect Qt uses".
    """
    screen = _screen_for_cases()
    for index in range(8):
        menu, band, rect = _bar_item(bar_win, index, (screen[0] + 240, screen[1] + 240))
        origin = menu._windows_origin()
        assert origin == (band[0], band[3]), index
        qts_answer = band[1] + rect.height()
        assert qts_answer - origin[1] == fiji_menubar.BORDER_HEIGHT == 1, index


def test_pyfijis_drop_down_flips_above_when_it_will_not_fit_below(bar_win):
    """The vertical fallback on PyFiji's own widget, asserted as the invariant."""
    screen = _screen_for_cases()
    menu, band, _ = _bar_item(bar_win, 2, (screen[0] + 240, screen[3] - 200))
    origin = menu._windows_origin()
    assert origin is not None
    assert band[3] + menu.height() > screen[3]              # would not fit below
    assert origin[1] + menu.height() == band[1]             # so it flipped to the top
    assert origin[0] == band[0]


def test_pyfijis_drop_down_that_fits_neither_way_slides_clear_of_its_item(bar_win):
    """The same branch on PyFiji's own widget, at whatever the live screen's size is.

    A drop-down taller than the room above *and* below the bar goes to the monitor's
    bottom and to the bar item's right edge — so the shift is the item's own width, read
    off the live action rect rather than pinned, since this runs on whatever monitor the
    suite finds.

    **The assertion is the reverse of what it was**: this test used to be called
    `..._is_not_shifted_sideways` and pinned Qt's sideways shift as *refused*. #108
    measured Fiji doing the shift, so what is checked now is that PyFiji does it too, by
    exactly the item's width.
    """
    screen = _screen_for_cases()
    height = (screen[3] - screen[1]) - 200
    middle = screen[1] + (screen[3] - screen[1]) // 2
    menu, band, rect = _bar_item(bar_win, 2, (screen[0] + 240, middle), height=height)
    origin = menu._windows_origin()
    assert origin is not None
    assert band[3] + menu.height() > screen[3]              # no room below
    assert band[1] - menu.height() < screen[1]             # nor above
    assert origin == (band[2], screen[3] - menu.height())
    assert origin[0] - band[0] == rect.width(), "by the bar item's width"


def test_pyfijis_drop_down_is_clamped_into_the_monitor(bar_win):
    """Both horizontal fallbacks, on the live screen rather than on pinned numbers."""
    screen = _screen_for_cases()
    menu, band, _ = _bar_item(bar_win, 7, (screen[0] + 240, screen[1] + 240))
    width = menu.width()
    # Far enough right that `Help`'s drop-down overflows while its item does not.
    offset = band[0] - (screen[0] + 240)
    menu, band, _ = _bar_item(bar_win, 7,
                              (screen[2] - offset - width // 2, screen[1] + 240))
    origin = menu._windows_origin()
    assert band[0] + menu.width() > screen[2]              # would have overflowed
    assert origin == (screen[2] - menu.width(), band[3])

    menu, band, _ = _bar_item(bar_win, 0, (screen[0] - 120, screen[1] + 240))
    origin = menu._windows_origin()
    assert band[0] < screen[0]                             # the item itself is off-screen
    assert origin == (screen[0], band[3])


def test_a_drop_down_is_never_placed_at_a_height_the_monitor_cannot_hold(bar_win):
    """The height case no longer reaches this rule at all, and that is worth asserting.

    Before #24 a drop-down taller than the monitor got `None` from `_windows_origin` and
    kept Qt's position. It cannot arise now: `_clamp_to_monitor` shortens the popup first,
    and `dropdown_origin`'s answer for the clamped height is always on the monitor. Both
    halves are checked here -- that the unclamped height would have gone off-screen, and
    that the clamp never produces one.
    """
    screen = _screen_for_cases()
    height = (screen[3] - screen[1]) + 200
    menu, band, _ = _bar_item(bar_win, 2, (screen[0] + 240, screen[1] + 240),
                              height=height)
    off_screen = fiji_menubar.dropdown_origin(band, (menu.width(), height), screen)
    assert off_screen[1] < screen[1]                    # what it used to decline over
    granted = fiji_menubar.scrolled_popup_height(
        [fiji_menubar.POPUP_ITEM_H] * 200, screen[3] - screen[1])
    assert granted <= screen[3] - screen[1]
    on_screen = fiji_menubar.dropdown_origin(band, (menu.width(), granted), screen)
    assert on_screen[1] >= screen[1] and on_screen[0] >= screen[0]


# --------------------------------------------------------------------------
# A popup taller than the monitor (#24)
# --------------------------------------------------------------------------
#: Measured with `tools/menupopup.py --scroll-probe`: rows, separator indices, the height
#: asked for, and the window height, client height and vertical inset Windows granted.
#: The fourth case is the one that says the rule counts *rows* and not pixels, because its
#: rows are two different heights; the first two are the boundary either side of one row.
SCROLL_PROBE = {
    "fits whole": (55, (), 1436, 1436, 1430, 3),
    "exactly the monitor": (63, tuple(range(4, 63, 5)), 1440, 1440, 1434, 3),
    "one row too many": (56, (), 1462, 1418, 1378, 20),
    "far too many": (200, (), 5206, 1418, 1378, 20),
    "mixed row heights": (70, tuple(range(3, 70, 4)), 1537, 1432, 1392, 20),
}

#: Rung 1, from `tools/menupopup.py --scroll` against Fiji's own 70-row AWT submenu on a
#: 2560x1440 monitor. `docs/wayfinder/menupopup-scrolled-211x1434.png` is its own pixels.
FIJI_SCROLLED = {
    "parent": (1556, 4, 1709, 227), "item": (1559, 198, 1706, 224),
    "window": (195, 1418), "at": (1703, 22), "client": (189, 1378),
    "inset": (3, 20), "rows": 70, "visible": 53, "asked": 1826,
}

#: The other measured branch of `submenu_origin`'s third row, at 53 rows: a popup that
#: *fits* the monitor whole (1384 px on 1440) and still cannot be mirrored. Windows put it
#: at the monitor's bottom, exactly as it does a clamped one, which is what makes the third
#: row one rule and not two.
PROBE_MIRROR_FAILS = {"parent": (240, 40, 376, 211), "item": (243, 121, 373, 147),
                      "size": (183, 1384), "origin": (370, 56)}

SCROLL_MONITOR = (0, 0, 2560, 1440)
SCROLL_REFERENCE = "docs/wayfinder/menupopup-scrolled-211x1434.png"
#: The margin `scrolled_asset` puts round the capture, so a test can index the popup.
SCROLL_ASSET_MARGIN = 8


def _scroll_rows(count, separators=()):
    return [fiji_menubar.POPUP_SEPARATOR_H if i in separators
            else fiji_menubar.POPUP_ITEM_H for i in range(count)]


def _scroll_reference():
    import os
    if not os.path.exists(SCROLL_REFERENCE):
        pytest.skip(f"{SCROLL_REFERENCE} is not in the tree")
    img = QImage(SCROLL_REFERENCE).convertToFormat(QImage.Format_RGB32)
    # `.copy()`, and not for tidiness: `constBits()` hands out a view of memory the
    # QImage owns, and reading it after the QImage is collected is an access violation
    # rather than an exception.
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), -1, 4)
    arr = arr[:, :img.width(), 2::-1].copy()
    m = SCROLL_ASSET_MARGIN
    return arr[m:img.height() - m, m:img.width() - m]


@pytest.mark.parametrize("case", sorted(SCROLL_PROBE))
def test_scrolled_popup_height_reproduces_every_case_windows_granted(case):
    """The clamp against all four measured requests, the boundary row included."""
    count, separators, asked, window, _, _ = SCROLL_PROBE[case]
    rows = _scroll_rows(count, separators)
    assert fiji_menubar.popup_height(rows) == asked
    assert fiji_menubar.scrolled_popup_height(
        rows, SCROLL_MONITOR[3] - SCROLL_MONITOR[1]) == window


def test_the_clamp_is_against_the_monitor_and_not_the_work_area():
    """One measurement decides this, and getting it wrong would be invisible in code.

    A 1436 px popup was granted whole on a monitor 1440 tall whose *work area* is 1392,
    so a scrolled Windows menu covers the taskbar. Qt asks `availableGeometry()` for some
    things and the full screen for popups; the clamp has to take the monitor.
    """
    from PySide6.QtGui import QGuiApplication
    rows = _scroll_rows(55)
    monitor = SCROLL_MONITOR[3] - SCROLL_MONITOR[1]
    assert fiji_menubar.scrolled_popup_height(rows, monitor) == 1436
    screen = QGuiApplication.primaryScreen()
    if screen.availableGeometry().height() >= screen.geometry().height():
        pytest.skip("this screen has no reserved area, so the two cannot be told apart")
    assert fiji_menubar.popup_height(rows) > screen.availableGeometry().height()
    assert (fiji_menubar.scrolled_popup_height(rows, monitor)
            == fiji_menubar.popup_height(rows))


def test_a_popup_exactly_the_monitors_height_is_granted_whole():
    """The boundary itself, and the only request that can settle which way it falls.

    51 items and 12 separators is 1440 px on a 1440-tall monitor. Windows granted all of
    it with the ordinary 3 px inset and no arrows, so the test is `<= monitor` and not
    `< monitor` — a difference no other measured case can see, because none of them lands
    on the boundary exactly.
    """
    count, separators, asked, window, _, inset = SCROLL_PROBE["exactly the monitor"]
    monitor = SCROLL_MONITOR[3] - SCROLL_MONITOR[1]
    rows = _scroll_rows(count, separators)
    assert asked == monitor == window
    assert inset == fiji_menubar.POPUP_CLIENT_INSET      # no arrow band
    assert fiji_menubar.scrolled_popup_height(rows, monitor) == monitor


def test_the_clamp_keeps_whole_rows_where_a_pixel_rule_would_not():
    """The mixed-height case, and it is here to rule out the obvious wrong rule.

    "Fill the monitor minus two bands" would have granted 1400 px of client. Windows
    granted 1392 - sixteen whole 26+26+26+9 groups - because the seventeenth row would
    have overflowed by 18 px. Any rule stated in pixels gets this popup wrong.
    """
    band = fiji_menubar.POPUP_SCROLL_BAND
    count, separators, _, window, client, inset = SCROLL_PROBE["mixed row heights"]
    rows = _scroll_rows(count, separators)
    monitor = SCROLL_MONITOR[3] - SCROLL_MONITOR[1]
    granted = fiji_menubar.scrolled_popup_height(rows, monitor)
    assert granted == window and granted - 2 * band == client and inset == band
    used, taken = 0, 0
    for height in rows:
        if used + height > client:
            break
        used, taken = used + height, taken + 1
    assert used == client and taken == 64          # an exact sum of leading rows
    assert used + rows[taken] > monitor - 2 * band  # and one more would not fit
    assert monitor - 2 * band != client             # so the pixel rule differs


def test_scrolled_popup_height_reproduces_fijis_own_clamped_submenu():
    """Rung 1: the same arithmetic against the real application's own popup."""
    rows = _scroll_rows(FIJI_SCROLLED["rows"])
    band = fiji_menubar.POPUP_SCROLL_BAND
    assert fiji_menubar.popup_height(rows) == FIJI_SCROLLED["asked"]
    granted = fiji_menubar.scrolled_popup_height(
        rows, SCROLL_MONITOR[3] - SCROLL_MONITOR[1])
    assert granted == FIJI_SCROLLED["window"][1]
    assert granted - 2 * band == FIJI_SCROLLED["client"][1]
    assert FIJI_SCROLLED["client"][1] == (FIJI_SCROLLED["visible"]
                                          * fiji_menubar.POPUP_ITEM_H)
    assert FIJI_SCROLLED["inset"][1] == band
    assert FIJI_SCROLLED["inset"][0] == fiji_menubar.POPUP_CLIENT_INSET   # x unchanged


@pytest.mark.parametrize("case", ("fiji clamped", "probe fits but cannot mirror"))
def test_submenu_origin_reaches_the_monitors_bottom_on_both_measured_cases(case):
    """The third fallback, one clamped popup and one that fits the monitor whole.

    Both are the same rule, and having both is the point: the fallback is not "what to do
    when a popup was clamped", it is "what to do when neither the item's top nor its
    bottom leaves room" - which a 1384 px popup on a 1440 monitor reaches with no clamping
    at all.
    """
    if case == "fiji clamped":
        pinned, size, want = (FIJI_SCROLLED, FIJI_SCROLLED["window"],
                              FIJI_SCROLLED["at"])
    else:
        pinned, size, want = (PROBE_MIRROR_FAILS, PROBE_MIRROR_FAILS["size"],
                              PROBE_MIRROR_FAILS["origin"])
    parent, item = pinned["parent"], pinned["item"]
    assert fiji_menubar.submenu_origin(parent, item, size, SCROLL_MONITOR) == want
    assert want[1] == SCROLL_MONITOR[3] - size[1]                 # the monitor's bottom
    inset = fiji_menubar.POPUP_CLIENT_INSET
    assert item[1] - inset + size[1] > SCROLL_MONITOR[3]          # no room below
    assert item[3] + inset - size[1] < SCROLL_MONITOR[1]          # nor above


def test_the_arrow_bands_in_fijis_own_capture_are_the_pinned_geometry():
    """The two bands read off Fiji's own pixels, against the constants pinned from them,
    so the numbers cannot drift away from the picture that justifies them."""
    arr = _scroll_reference()
    band = fiji_menubar.POPUP_SCROLL_BAND
    assert arr.shape[:2] == (FIJI_SCROLLED["window"][1], FIJI_SCROLLED["window"][0])
    field = fiji_menubar.POPUP_BACKGROUND
    centre = fiji_menubar.POPUP_SCROLL_ARROW_CENTRE_X
    width = fiji_menubar.POPUP_SCROLL_ARROW_W
    rows = fiji_menubar.POPUP_SCROLL_ARROW_ROWS

    def ink(y):
        return [x for x in range(1, arr.shape[1] - 1)
                if tuple(int(v) for v in arr[y, x]) != field]

    for down, top in ((False, fiji_menubar.POPUP_SCROLL_ARROW_UP_TOP),
                      (True, fiji_menubar.POPUP_SCROLL_ARROW_DOWN_TOP)):
        base = arr.shape[0] - band if down else 0
        for i in range(rows):
            half = (width // 2 - i) if down else i
            got = ink(base + top + i)
            assert got, (down, i)
            assert min(got) <= centre - half and max(got) >= centre + half, (down, i)
        # one row past each end of the glyph is plain field, so the box is 5 rows not 6
        for offset in (top - 1, top + rows + 1):
            if 0 < offset < band - 1:
                assert not ink(base + offset), (down, offset)


def test_the_disabled_up_arrow_is_the_emboss_awt_uses_for_a_disabled_label():
    """Measured, and it is the finding rather than a convenience.

    The popup is scrolled to the top, so its *up* arrow has nothing to reach and Windows
    draws it embossed - the shape in `EMBOSS_SHADOW` over a copy offset by `EMBOSS_OFFSET`
    in `EMBOSS_HIGHLIGHT`, which is `awt_MenuItem.cpp:441-447`'s rule for a disabled label
    arriving from Windows' own menu code instead. The *down* arrow in the same capture is
    solid `MENU_TEXT`, which is what says the difference is the state and not the glyph.
    """
    arr = _scroll_reference()
    band = fiji_menubar.POPUP_SCROLL_BAND
    rows = fiji_menubar.POPUP_SCROLL_ARROW_ROWS
    up_top = fiji_menubar.POPUP_SCROLL_ARROW_UP_TOP
    dx, dy = fiji_menubar.EMBOSS_OFFSET

    def colours(band_top, first, count):
        found = set()
        for y in range(band_top + first, band_top + first + count):
            for x in range(1, arr.shape[1] - 1):
                pixel = tuple(int(v) for v in arr[y, x])
                if pixel != fiji_menubar.POPUP_BACKGROUND:
                    found.add(pixel)
        return found

    assert colours(0, up_top, rows) == {fiji_menubar.EMBOSS_SHADOW}
    assert colours(arr.shape[0] - band,
                   fiji_menubar.POPUP_SCROLL_ARROW_DOWN_TOP,
                   rows) == {fiji_menubar.MENU_TEXT}

    # The highlight copy shows only on the one row the shadow copy does not cover, and
    # that row is the shadow's own base shifted by EMBOSS_OFFSET -- which is what makes
    # this the emboss rule rather than two unrelated triangles.
    def pixels_of(y, colour):
        return [x for x in range(1, arr.shape[1] - 1)
                if tuple(int(v) for v in arr[y, x]) == colour]

    highlight = pixels_of(up_top + rows - 1 + dy, fiji_menubar.EMBOSS_HIGHLIGHT)
    shadow = pixels_of(up_top + rows - 1, fiji_menubar.EMBOSS_SHADOW)
    assert highlight and shadow
    assert [x - dx for x in highlight] == shadow


def _scrolling_menu(rows=70, parent_at=None):
    """A parent popup and a submenu long enough to overflow, shown but never mapped.

    `Qt::WA_DontShowOnScreen` is the whole trick, and it buys two things at once. The real
    `showEvent` runs — so these tests exercise the hook rather than calling
    `_clamp_to_monitor` by hand — and `isVisible()` is true, which is what makes
    `QMenu::changeEvent`'s `resize(sizeHint())` fire and the two-pass relayout observable.
    No platform window is created, so the file's standing rule holds: nothing is shown.
    That rule is not only tidiness here. `popup()` makes Windows raise 0x8001010d on this
    desktop — an outgoing call during an input-synchronous call — which faulthandler prints
    as a fatal exception in the middle of an otherwise passing run.
    """
    screen = _screen_for_cases()
    style = Ij1MenuStyle()
    _KEEP_ALIVE.append(style)          # setStyle does not take ownership
    parent = Ij1Menu("Image")
    parent.setStyle(style)
    parent.setFont(ij_font(15))
    for label in ("8-bit", "16-bit", "32-bit", "Adjust"):
        parent.addAction(label)
    parent.resize(parent.sizeHint())
    parent.move(*(parent_at or (screen[0] + 1556, screen[1] + 4)))
    child = Ij1Menu("Adjust", parent_menu=parent)
    child.setStyle(style)
    child.setFont(ij_font(15))
    for i in range(rows):
        child.addAction(f"Brightness/Contrast... {i}")
    parent.addMenu(child)
    child.resize(child.sizeHint())
    _KEEP_ALIVE.extend([parent, child])
    return parent, child, screen


def _show_unmapped(menu):
    """Run `menu`'s real `showEvent` without putting a window on the screen."""
    menu.setAttribute(Qt.WA_DontShowOnScreen, True)
    menu.show()
    return menu


def test_pyfijis_clamped_popup_is_the_geometry_windows_gave_fijis(real_fonts):
    """The whole thing through the real `showEvent`, against Fiji's own popup's numbers.

    One column and not two is the headline: Qt's default for a menu this tall is to wrap,
    which on the measured case is 310 px wide against Windows' 157 and pinned to the top
    of the screen rather than its bottom. Then the height, the position, where the first
    row starts, how many rows fit, and which arrow is live.
    """
    band = fiji_menubar.POPUP_SCROLL_BAND
    parent, child, screen = _scrolling_menu()
    assert len({child.actionGeometry(a).x() for a in child.actions()}) == 2, \
        "Qt no longer wraps a too-tall menu into columns; the fix may be moot"

    _show_unmapped(child)
    assert child.scrolling
    rows = child._rows()
    assert len({rect.x() for rect in rows}) == 1                   # one column
    # ...and one column wide, which is a separate claim: a single relayout pass leaves
    # the *rects* in one column while the widget keeps the width the wrapped layout
    # asked for -- 310 px round a 157 px column, measured.
    assert child.width() == rows[0].width() + 2 * fiji_menubar.POPUP_CLIENT_INSET
    # And Fiji's own width, which #24 left 22 px out and #26 closed: these 70 rows have
    # no separator among them, so the pad is 14 and not 36.
    assert child.width() == FIJI_SCROLLED["window"][0]
    expected = fiji_menubar.scrolled_popup_height(
        [rect.height() for rect in rows], screen[3] - screen[1])
    assert child.height() == expected
    assert child.geometry().y() == screen[3] - expected             # monitor's bottom
    assert rows[0].top() == band                                   # first row after it
    inside = sum(1 for rect in rows if rect.bottom() <= child.height() - band - 1)
    assert inside == (expected - 2 * band) // fiji_menubar.POPUP_ITEM_H
    # scrolled to the top: nothing above, so the up arrow is the embossed one
    assert child._can_scroll(False) is False
    assert child._can_scroll(True) is True


def test_pyfijis_arrow_bands_are_fijis_own_pixels(real_fonts):
    """The two bands, diffed against the real application's capture column by column.

    Over the **whole** width now: #24 could only compare the shared columns, because
    PyFiji's popup came out 217 px against Fiji's 195 and this test had to state that as a
    known divergence. #26 found the missing rule -- these 70 rows have no separator, so
    Windows' pad is 14 and not 36 -- and the two popups are now the same width, which turns
    a comparison over most of the band into one over all of it, border included.
    """
    reference = _scroll_reference()
    band = fiji_menubar.POPUP_SCROLL_BAND
    _parent, child, _screen = _scrolling_menu()
    _show_unmapped(child)
    img = child.grab().toImage().convertToFormat(QImage.Format_RGB32)
    mine = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), -1, 4)
    mine = mine[:, :img.width(), 2::-1].copy()
    assert mine.shape == reference.shape
    for name, sl in (("top", slice(0, band)), ("bottom", slice(-band, None))):
        a, b = reference[sl], mine[sl]
        assert (a == b).all(), (name, np.argwhere(~(a == b).all(axis=2))[:8])


def test_a_popup_that_fits_is_left_exactly_as_it_was(real_fonts):
    """The other side of the branch, because the clamp must not touch an ordinary popup.

    Eight rows is what Fiji's `Window` menu has, and it has to come out at `popup_height`
    with the 3 px inset and no band — the scroll path changes four style metrics, so a menu
    that wrongly thought it was scrolling would be 34 px taller.
    """
    _parent, child, _screen = _scrolling_menu(rows=8)
    _show_unmapped(child)
    assert child.scrolling is False
    rows = child._rows()
    assert child.height() == fiji_menubar.popup_height(
        [rect.height() for rect in rows])
    assert rows[0].top() == fiji_menubar.POPUP_CLIENT_INSET


def test_the_same_menu_scrolls_or_not_by_the_monitor_it_lands_on(real_fonts):
    """Decided per show and not latched, which is what a mixed-display team needs.

    A 40-row popup is 1046 px: it scrolls on a 900-tall screen and fits a 1440-tall one, and
    the same menu shown on both in either order has to get both answers. Latching it would
    leave a popup on the taller screen with 20 px reserved at each end and two arrows drawn
    with nothing to reach. Nobody's display is measured yet -- that is the map's *HiDPI in
    practice* entry -- so this is the case to be robust about rather than to assume away.
    """
    band = fiji_menubar.POPUP_SCROLL_BAND
    inset = fiji_menubar.POPUP_CLIENT_INSET
    _parent, child, _screen = _scrolling_menu(rows=40)
    _show_unmapped(child)
    natural = fiji_menubar.popup_height(child._row_heights())
    for height, scrolls in ((natural - 200, True), (natural + 200, False),
                            (natural - 200, True)):
        child._clamp_to_monitor((0, 0, 2560, height))
        assert child.scrolling is scrolls, height
        assert child._rows()[0].top() == (band if scrolls else inset), height
        assert child.height() == fiji_menubar.scrolled_popup_height(
            child._row_heights(), height), height


def test_a_menu_wider_than_the_monitor_keeps_qts_position(real_fonts):
    """What is left of `_clamped` now that #24 has taken the height case away from it.

    Nothing too *tall* reaches `_windows_origin` any more: the clamp shortens it first, and
    both third fallbacks then land on the monitor. A popup **wider** than the monitor still
    computes a position off the left edge, and nothing has measured what Windows does with
    one, so that case keeps Qt's answer rather than a guess.
    """
    _parent, child, screen = _scrolling_menu(rows=8)
    child.resize((screen[2] - screen[0]) + 200, child.height())
    assert child._windows_origin() is None


# ---- the three Qt internals this leans on, pinned so an upgrade fails loudly ----
def test_qts_hover_band_is_exactly_the_arrow_band(real_fonts):
    """Why `PM_MenuScrollerHeight` can be 0 without costing hover-to-scroll.

    `QMenuPrivate::mouseEventTaken` treats a hover as a scroll when
    `pos.y() >= height - scrollerHeight - fw - vmargin`, and the mirror of that at the top.
    With the scroller height 0 that is `height - (fw + vmargin)` — and `fw + vmargin` is
    `POPUP_SCROLL_BAND` exactly, because the band is where the margin came from. So both
    arrows still scroll on hover even though Qt draws neither. A coincidence, and pinned
    here because the whole choice rests on it.
    """
    from pyfiji.ui import menu_style
    _parent, child, _screen = _scrolling_menu()
    _show_unmapped(child)
    pm = QStyle.PixelMetric
    style = child.style()
    scroller = style.pixelMetric(pm.PM_MenuScrollerHeight, None, child)
    frame = style.pixelMetric(pm.PM_MenuPanelWidth, None, child)
    vmargin = style.pixelMetric(pm.PM_MenuVMargin, None, child)
    assert scroller == menu_style.SCROLLER_HEIGHT == 0
    assert scroller + frame + vmargin == fiji_menubar.POPUP_SCROLL_BAND


def test_qt_is_stopped_from_growing_a_scrolling_popup(real_fonts):
    """Why `PM_MenuDesktopFrameWidth` is not 0 while scrolling.

    `QMenuPrivate::scrollMenu` only touches the popup's own geometry inside
    `if (q->height() < screen.height() - desktopFrame*2 - 1)`, and what it does there is
    grow the popup upward until it fills the monitor rather than scroll it. Windows keeps
    the window still and moves only the content. The clamp fills whole rows, so it can
    leave up to `POPUP_ITEM_H - 1` px of the monitor unused — half of that, rounded up,
    always fails the guard, which is where the value comes from.
    """
    from pyfiji.ui import menu_style
    _parent, child, screen = _scrolling_menu()
    _show_unmapped(child)
    monitor = screen[3] - screen[1]
    frame = child.style().pixelMetric(
        QStyle.PixelMetric.PM_MenuDesktopFrameWidth, None, child)
    assert frame == menu_style.SCROLL_DESKTOP_FRAME
    assert not child.height() < monitor - 2 * frame - 1
    # and it is enough for the worst clamp the rule can produce
    worst = monitor - (fiji_menubar.POPUP_ITEM_H - 1)
    assert not worst < monitor - 2 * frame - 1


def test_the_relayout_takes_two_passes_and_the_second_is_the_one_that_works(real_fonts):
    """Why `_clamp_to_monitor` sends the style change twice.

    `QMenu::changeEvent` dirties the action rects, calls `resize(sizeHint())`, and only
    *then* creates the scroller — so the first pass re-lays out with `d->scroll` still null
    and wraps into columns anyway. Two things are needed to see it. The menu must be
    visible to Qt, since that `resize` is guarded by `isVisible()`, which is what
    `WA_DontShowOnScreen` buys; and it must enter with no scroller yet, which is the state
    `QMenuPrivate::popup` really leaves behind. Setting `scrolling` before the first show
    produces exactly that — the hint is on and nothing has acted on it, which the first two
    assertions confirm is not enough on its own.

    A Qt that reorders those three statements makes the second event harmless. A Qt that
    needs a third breaks `test_pyfijis_clamped_popup_is_the_geometry_windows_gave_fijis`,
    which is where the consequence is asserted rather than the mechanism.
    """
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    _parent, child, _screen = _scrolling_menu()
    child.scrolling = True                     # the hint on, but no scroller created yet
    _show_unmapped(child)

    def columns():
        return len({child.actionGeometry(a).x() for a in child.actions()})

    assert columns() == 2, "the style hint alone now keeps one column; this is moot"
    QApplication.sendEvent(child, QEvent(QEvent.Type.StyleChange))
    assert columns() == 2, "one style change now suffices; the second is harmless"
    QApplication.sendEvent(child, QEvent(QEvent.Type.StyleChange))
    assert columns() == 1


# --------------------------------------------------------------------------
# The check mark, which was in the reference all along (#22)
# --------------------------------------------------------------------------
# The glyph is a *measurement of Fiji*, not a transcription of `check.bmp`, so every
# assertion here diffs against the captured pixels rather than against a table someone
# typed. Four routes agree on those pixels exactly -- `awt.rc:36` declares
# `CHECK_BITMAP BITMAP DISCARDABLE "check.bmp"`, that file is 166 bytes of 26x26 1-bpp
# JDK source with 84 ink pixels, the resource in the `awt.dll` Fiji loads is the same
# bitmap, and GDI's own `StretchBlt` called the way `DrawCheck` calls it reproduces the
# captured row byte for byte. 84 is 4x21 because the 26x26 is a doubled 13x13. Only the
# cheapest of the four is a test, because it is the only one needing no JRE -- and ADR
# 0005 pins the install anyway, so there is no version for a re-run to catch drifting.

def _glyph_cell(colour=None):
    """The pinned glyph rendered into a bare `POPUP_ITEM_H` x gutter cell."""
    colour = colour or fiji_menubar.MENU_TEXT
    cell = np.tile(np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8),
                   (fiji_menubar.POPUP_ITEM_H, fiji_menubar.POPUP_CHECK_GUTTER, 1))
    top, _height = fiji_menubar.check_square()
    for dy, row in enumerate(fiji_menubar.POPUP_CHECK_GLYPH):
        for dx, on in enumerate(row):
            if on == "#":
                cell[top + dy, dx] = colour
    return cell


def _pyfiji_gutter(checked="16-bit", disabled="a disabled item", selected=None):
    """One rendered popup of `FIJI_ITEMS`, and a function giving any item's gutter."""
    menu = Ij1Menu()
    menu.setStyle(Ij1MenuStyle())
    menu.setFont(ij_font(menus.MENU_FONT_SIZE))
    for label in FIJI_ITEMS:
        if label == "-":
            menu.addSeparator()
            continue
        action = menu.addAction(label)
        if label in ("8-bit", "16-bit", "32-bit", "8-bit Color") or label == checked:
            action.setCheckable(True)
            action.setChecked(label == checked)
        if label == disabled:
            action.setEnabled(False)
        if label == selected:
            menu.setActiveAction(action)
    _KEEP_ALIVE.append(menu)
    menu.resize(menu.sizeHint())
    image = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(
        image.height(), image.bytesPerLine() // 4, 4)[:, :image.width(), 2::-1].copy()

    def gutter(label):
        index = FIJI_ITEMS.index(label)
        origin = fiji_menubar.POPUP_CLIENT_INSET
        y = origin + sum(fiji_menubar.POPUP_SEPARATOR_H if i == FIJI_SEPARATOR
                         else fiji_menubar.POPUP_ITEM_H for i in range(index))
        return arr[y:y + fiji_menubar.POPUP_ITEM_H,
                   origin:origin + fiji_menubar.POPUP_CHECK_GUTTER]

    return gutter


def test_the_pinned_glyph_is_fijis_own_captured_pixels():
    """`POPUP_CHECK_GLYPH` against the row it was read off, byte for byte.

    The whole 26x13 gutter cell, not just the ink: 338 pixels, of which 21 are the mark
    and 317 are the item background the blit's white bits left alone. Asserting the
    background too is what makes this a check on `check_square` as well -- a glyph one
    row out would still have 21 pixels and would fail here.
    """
    arr = _fiji_popup()
    theirs = _fiji_cell(arr, FIJI_ITEMS.index("16-bit"))[
        :, :fiji_menubar.POPUP_CHECK_GUTTER]
    assert theirs.shape == (fiji_menubar.POPUP_ITEM_H,
                            fiji_menubar.POPUP_CHECK_GUTTER, 3)
    assert np.array_equal(theirs, _glyph_cell())
    assert sum(row.count("#") for row in fiji_menubar.POPUP_CHECK_GLYPH) == 21


def test_draw_checks_squaring_is_asymmetric_and_lands_where_the_capture_does():
    """awt_MenuItem.cpp:656-661, including the rounding that is easy to get wrong.

    `diff` is 13 for a 26 px item, so 6 comes off the bottom and 7 off the top and the
    square sits one row *below* centre. An even `diff` splits evenly, and an item
    shorter than the gutter is not squared at all -- `max(..., 0)` in the source.
    """
    assert fiji_menubar.check_square() == (7, 13)
    assert fiji_menubar.check_square(item_h=27, width=13) == (7, 13)   # diff 14, even
    assert fiji_menubar.check_square(item_h=13, width=13) == (0, 13)   # nothing to do
    assert fiji_menubar.check_square(item_h=10, width=13) == (0, 10)   # no squaring
    # the square is always the gutter's own width once the item is at least that tall
    for item_h in range(13, 40):
        top, height = fiji_menubar.check_square(item_h=item_h)
        assert height == fiji_menubar.POPUP_CHECK_GUTTER == len(
            fiji_menubar.POPUP_CHECK_GLYPH)
        assert top + height <= item_h


def test_pyfijis_check_mark_is_fijis_own_pixels(real_fonts):
    """Through the real widget and the real style, against the real application.

    Both rows: the checked one's gutter and an unchecked neighbour's, each 338 of 338.
    The unchecked one matters as much -- it is what says the style draws nothing when
    `checked` is false, which no amount of glyph fidelity would catch.
    """
    arr = _fiji_popup()
    gutter = _pyfiji_gutter()
    for label in ("16-bit", "32-bit"):
        theirs = _fiji_cell(arr, FIJI_ITEMS.index(label))[
            :, :fiji_menubar.POPUP_CHECK_GUTTER]
        assert np.array_equal(gutter(label), theirs), label
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    assert np.any(gutter("16-bit") != background, axis=2).sum() == 21
    assert not np.any(gutter("32-bit") != background)


def test_the_check_mark_takes_the_labels_colour_but_never_its_emboss(real_fonts):
    """`DrawCheck` runs before the emboss, and the emboss only re-draws the string.

    So a disabled checked row's mark is plain `GRAY_TEXT`, one colour and 21 pixels --
    where the tempting symmetry, embossing the glyph the way the label is embossed,
    would give two colours and up to 42. A selected row's mark takes `HIGHLIGHT_TEXT`,
    because the blit is monochrome with `SetBkMode(OPAQUE)` and so picks up whatever
    `SetTextColor` was last given.
    """
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    cases = {
        "8-bit": (dict(checked="8-bit"), fiji_menubar.MENU_TEXT),
        "a disabled item": (dict(checked="a disabled item"), fiji_menubar.GRAY_TEXT),
    }
    for label, (kw, colour) in cases.items():
        cell = _pyfiji_gutter(**kw)(label)
        ink = np.any(cell != background, axis=2)
        assert ink.sum() == 21, label
        assert {tuple(int(v) for v in p) for p in cell[ink]} == {colour}, label

    highlight = np.array(fiji_menubar.HIGHLIGHT, np.uint8)
    selected = _pyfiji_gutter(checked="8-bit", selected="8-bit")("8-bit")
    ink = np.any(selected != highlight, axis=2)
    assert ink.sum() == 21
    assert {tuple(int(v) for v in p) for p in selected[ink]} == \
        {fiji_menubar.HIGHLIGHT_TEXT}

    # The fourth state -- selected *and* disabled -- goes grey rather than
    # highlight-white, and it is the one combination the widget cannot produce:
    # `setActiveAction` on a disabled action is a no-op in Qt, so the row never
    # highlights. AWT's `DrawItem` does have the branch (`COLOR_GRAYTEXT` on
    # `COLOR_HIGHLIGHT`), so it is asserted where it is reachable, at the style.
    assert _pyfiji_gutter(checked="a disabled item",
                          selected="a disabled item")("a disabled item")[
        fiji_menubar.check_square()[0] + 3, 8].tolist() == \
        list(fiji_menubar.GRAY_TEXT), "the widget was expected not to highlight it"
    for state, colour in (
            (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_Enabled,
             fiji_menubar.HIGHLIGHT_TEXT),
            (QStyle.StateFlag.State_Selected, fiji_menubar.GRAY_TEXT)):
        image = QImage(fiji_menubar.POPUP_CHECK_GUTTER, fiji_menubar.POPUP_ITEM_H,
                       QImage.Format.Format_RGB32)
        image.fill(QColor(*fiji_menubar.POPUP_BACKGROUND))
        painter = QPainter(image)
        option = QStyleOptionMenuItem()
        option.rect = image.rect()
        option.state = state
        option.text = "8-bit"
        option.font = ij_font(menus.MENU_FONT_SIZE)
        option.checkType = QStyleOptionMenuItem.CheckType.NonExclusive
        option.checked = True
        Ij1MenuStyle().drawControl(QStyle.ControlElement.CE_MenuItem, option,
                                   painter, None)
        painter.end()
        cell = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(
            image.height(), image.bytesPerLine() // 4, 4)[
                :, :fiji_menubar.POPUP_CHECK_GUTTER, 2::-1]
        ink = np.any(cell != highlight, axis=2)
        assert ink.sum() == 21, colour
        assert {tuple(int(v) for v in p) for p in cell[ink]} == {colour}


def test_qts_own_check_mark_is_not_the_one_awt_draws(real_fonts):
    """Pinned so that reaching for `super()` here, or a Qt that changes, fails loudly.

    Qt's `PE_IndicatorMenuCheckMark` is 38 antialiased pixels in six colours where AWT's
    is 21 pure-black ones, a row higher and a column right, sharing only 16. It is also
    unreachable from `Ij1MenuStyle`, which paints `CE_MenuItem` itself -- so "accept Qt's
    own" was never the free option it looks like.
    """
    image = QImage(fiji_menubar.POPUP_CHECK_GUTTER, fiji_menubar.POPUP_ITEM_H,
                   QImage.Format.Format_RGB32)
    image.fill(QColor(*fiji_menubar.POPUP_BACKGROUND))
    painter = QPainter(image)
    option = QStyleOptionMenuItem()
    option.rect = image.rect()
    option.state = QStyle.StateFlag.State_Enabled | QStyle.StateFlag.State_On
    option.checkType = QStyleOptionMenuItem.CheckType.NonExclusive
    option.checked = True
    Ij1MenuStyle().drawPrimitive(
        QStyle.PrimitiveElement.PE_IndicatorMenuCheckMark, option, painter, None)
    painter.end()
    qt = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(
        image.height(), image.bytesPerLine() // 4, 4)[
            :, :fiji_menubar.POPUP_CHECK_GUTTER, 2::-1]

    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    theirs = np.any(_glyph_cell() != background, axis=2)
    qt_ink = np.any(qt != background, axis=2)
    assert qt_ink.sum() == 38 and theirs.sum() == 21
    assert (qt_ink & theirs).sum() == 16
    assert len({tuple(int(v) for v in p) for p in qt[qt_ink]}) == 6


def test_image_type_has_the_ten_rows_fijis_dump_recorded(real_fonts):
    """`Menus.java:164`'s separator, missing from the scaffolding table until #22.

    #8's dump of the running Fiji reads ten rows for `Image>Type` -- nine
    `CheckboxMenuItem`s and a `SEP` after `RGB Color` -- against the inventory's count of
    ten checkboxes, which is what hid it. Nine rows made the submenu 240 px where the
    pinned rule gives 249 for ten.
    """
    rows = menus.menu_rows("Image > Type")
    assert len(rows) == 10
    assert rows.index("-") == 5
    assert rows[4] == "RGB Color" and rows[6] == "RGB Stack"
    assert rows.count("-") == 1
    assert fiji_menubar.popup_height(_row_heights(rows)) == 249
    # and through the widget, so the row is one Qt lays out rather than only a table entry
    menu = _menu_of(tuple(rows))
    assert len([a for a in menu.actions() if menu.actionGeometry(a).height()]) == 10
    assert menu.sizeHint().height() == 249


# --------------------------------------------------------------------------
# Where a popup raised AT A POINT goes (#72)
# --------------------------------------------------------------------------
#: `docs/wayfinder/menupopup-origin.tsv`, read rather than pinned — four launches of
#: `tools/menupopup.py --origin` against `tools/menupopup_fiji.js`, each showing Fiji's own
#: `java.awt.PopupMenu` at a chosen point and reading the `#32768` window's rect back from
#: outside. The popup is 153x223 on a 2560x1440 monitor in every row.
#:
#: Read from the file for the reason `FIJI_SUBMENU` above is pinned and this is not: those
#: three rows came out of a driver that no longer runs unattended (a human's click), while
#: these are re-measurable in one command, so the file is the source and a copy here would
#: be a second one to drift.
def origin_reference():
    import csv
    import pathlib
    path = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
            / "menupopup-origin.tsv")
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    return {r["case"]: {k: int(v) for k, v in r.items() if k != "case"} for r in rows}


def _origin_case(name):
    r = origin_reference()[name]
    point = (r["requested_x"], r["requested_y"])
    size = (r["window_r"] - r["window_l"], r["window_b"] - r["window_t"])
    monitor = (r["monitor_l"], r["monitor_t"], r["monitor_r"], r["monitor_b"])
    return point, size, monitor, (r["window_l"], r["window_t"])


def test_the_measurement_has_all_four_cases_it_needs():
    """Two interior points and two edges, which is what makes it a rule rather than a
    sample: one delta of zero could be a coincidence of that point, and one overrun could
    be either a clamp or a flip."""
    assert set(origin_reference()) == {"200,150", "-731,470", "edge", "corner"}


@pytest.mark.parametrize("case", ["200,150", "-731,470", "edge", "corner"])
def test_cursor_popup_origin_reproduces_where_windows_put_fijis(case):
    """One rule, four cases, Fiji's own numbers on the other side of it."""
    point, size, monitor, landed = _origin_case(case)
    assert fiji_menubar.cursor_popup_origin(point, size, monitor) == landed


@pytest.mark.parametrize("case", ["200,150", "-731,470"])
def test_an_interior_point_is_the_popups_window_top_left_exactly(case):
    """The rule in one sentence, stated in **window** coordinates like `dropdown_origin`
    and unlike `submenu_origin`: the popup's window top-left *is* the point.

    The second case asked through a **negative** component-relative x — `at = -731,470` on
    a frame at x=1552 — which is what also settles that AWT's component-to-screen
    conversion is a plain addition rather than anything clamped to the component's own
    bounds. That matters because ij1 hands `handlePopupMenu` a point inside a canvas that
    may be a few pixels wide.
    """
    point, _size, _monitor, landed = _origin_case(case)
    assert landed == point
    row = origin_reference()[case]
    assert (row["delta_x"], row["delta_y"]) == (0, 0)
    assert row["requested_x"] == row["component_x"] + row["at_x"]


def test_the_two_axes_run_out_differently_and_that_is_the_finding():
    """x **clamps** into the monitor, y **flips** about the point.

    Asserted as the two geometric invariants rather than as `cursor_popup_origin`'s return
    value, which would only restate the function: at the corner the popup's *right* edge is
    the monitor's right edge, while its *bottom* is the point that was asked for — not the
    monitor's bottom, which is where `dropdown_origin`'s third fallback goes. A clamp and a
    flip are indistinguishable until the popup is bigger than the gap, so this is the case
    that separates them.
    """
    point, size, monitor, landed = _origin_case("edge")
    width, height = size
    assert point[0] + width > monitor[2] and point[1] + height > monitor[3]  # neither fits
    assert landed[0] + width == monitor[2], "x slid to the monitor's edge"
    assert landed[1] + height == point[1], "y mirrored about the point"
    assert landed[1] != monitor[3] - height, "and not to the monitor's bottom"


def test_the_horizontal_clamp_has_both_sides():
    """`corner` is the other side of the same `min`/`max`: a point 8 px off the monitor's
    left edge puts the popup at that edge, with y left alone because there was room below.
    One axis moved per case, which is how each is attributable."""
    point, _size, monitor, landed = _origin_case("corner")
    assert point[0] < monitor[0]
    assert landed == (monitor[0], point[1])


def test_pyfijis_popup_lands_where_windows_would_put_it(popups):
    """PyFiji's own widget through the hook `showEvent` runs, at an interior point.

    Driven by setting `point` rather than by opening a popup for real: showing a QMenu
    installs a popup grab, and a suite that steals the pointer is worse than one that
    asserts the arithmetic the hook actually runs. `_windows_origin` *is* what `showEvent`
    moves to, so nothing here is stubbed.
    """
    screen = _screen_for_cases()
    menu = Ij1Menu("")
    menu.addAction("Rename...")
    menu.resize(menu.sizeHint())
    at = (screen[0] + 300, screen[1] + 200)
    menu.point = at
    assert menu._windows_origin() == at


def test_pyfijis_popup_flips_and_clamps_at_the_monitors_corner(popups):
    """The same widget in the branch Fiji's `edge` row measured."""
    screen = _screen_for_cases()
    menu = Ij1Menu("")
    for label in ("Rename...", "Duplicate...", "Original Scale"):
        menu.addAction(label)
    menu.resize(menu.sizeHint())
    at = (screen[2] - 20, screen[3] - 20)
    menu.point = at
    x, y = menu._windows_origin()
    assert x + menu.width() == screen[2]
    assert y + menu.height() == at[1]


def test_a_menu_given_a_point_takes_the_third_rule_and_a_parent_still_wins(popups):
    """The three placements are opt-ins and they do not blur into each other.

    A menu told a *parent* keeps the rule it was told even if something set a point on it,
    because `_windows_origin` tests the parents first — which is what stops the cursor rule
    reaching a submenu whose parent happens to be off-screen.
    """
    menu, sub = _sub_and_parent(popups)
    menu.resize(menu.sizeHint())
    menu.move(240, 240)
    sub.resize(sub.sizeHint())
    sub.point = (10, 10)
    assert sub._windows_origin() != (10, 10)
    orphan = Ij1Menu("")
    assert orphan.point is None
    assert orphan._windows_origin() is None
