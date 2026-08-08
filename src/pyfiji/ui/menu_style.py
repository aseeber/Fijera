"""SCAFFOLDING in structure, MEASURED in content — AWT's classic owner-drawn drop-down,
reproduced through Qt (#20).

Qt cannot be styled into this. Not "it would be fiddly" — the appearance is not
reachable from a palette or a stylesheet, because it is not a *theme*: it is what
Windows draws when an application opts out of theming, and AWT opts out of theming
unconditionally. `AwtMenu::AddItem` (awt_Menu.cpp:235) sets `MF_OWNERDRAW` on every
item with no condition attached, which takes Windows off the themed menu path
entirely. So Fiji's drop-downs are 1990s Windows menus on a Windows 11 desktop —
hard-edged full-bleed highlight, 1 px grey border, etched separator, embossed
disabled text — and [ADR 0006](../../../docs/adr/0006-classic-menu-appearance.md)
decides PyFiji reproduces that rather than writing it off as a platform artefact.

Every number here is pinned and commented in `pyfiji.fiji_menubar`; this module is
the drawing rule, transcribed from `AwtMenuItem::DrawSelf`'s `IsTopMenu()`-false
branch. It draws no part of an item Windows itself draws in the real thing: the
separator and the submenu arrow come from `MF_SEPARATOR` and `MF_POPUP` rather than
from the owner-draw callback, so they are reproduced here from the captured pixels
instead of from that source.

**The accelerator column comes from two different kinds of evidence (#21).** Its text
is `fiji_menubar.accelerator_text`, measured out of Fiji's own JVM, because AWT keeps
it in a Java field where no Win32 query reaches — and *not* Qt's
`QKeySequence::toString(NativeText)`, which is per-OS and so barred by ADR 0001. Its
position is the rule below, `TA_RIGHT` at `textRect.right - checkWidth`, read from
source; no real drop-down could be opened here and a `PopupMenu`'s items never carry a
shortcut at all, so what checks it is the owner-draw probe in `tools/menupopup.py`,
where Windows supplies the item rectangle and the popup width and only these eight
lines are ours.

**The scroll-arrow bands are here, and this is the one part of the popup Qt has a
control element for (#24).** Where a menu *goes* was not reachable from a style at all;
what a popup taller than the monitor looks like mostly is. `SH_Menu_Scrollable` decides
whether Qt keeps one column or wraps into two, `PM_MenuVMargin` opens the 20 px band the
first row starts after, and `CE_MenuScroller` draws the arrow. The one thing that is not
reachable is *when*: Qt's scroller overlays the items rather than sitting outside them, so
`PM_MenuScrollerHeight` is 0 and `pyfiji.ui.menu` calls `CE_MenuScroller` itself once the
items are down. See `SCROLLER_HEIGHT`, which is where that trade is written out.

**Where a menu goes is not here** — neither a submenu against its parent item nor a
drop-down against its bar item. Both are positions rather than paints, and neither is
reachable from a style at any rate: Qt's screen fitting is inside `QMenuPrivate::popup`
and the menu bar's sideways shift inside `QMenuBarPrivate::popupAction`, with no metric
or hint in front of either. See `pyfiji.ui.menu`, which applies
`fiji_menubar.submenu_origin` and `dropdown_origin` on the widget. This module still
draws the arrow that says a submenu exists; that is the only part of it a style can own.

**And the check mark is here now, measured rather than extracted (#22).** ~~Still not
implemented, because still not measured.~~ It was measured all along — the checked
`16-bit` row of the popup capture #20 committed carries all 21 pixels of it, and
`fiji_menubar.POPUP_CHECK_GLYPH` is those pixels. See `_check`. The glyph is Java's and
not Windows' (`DrawCheck` blits a `CHECK_BITMAP` out of `awt.dll`), which is why it is a
pixel loop here rather than a path, and why its colour follows the label's without the
emboss. Qt's own `PE_IndicatorMenuCheckMark` is unreachable from this class and would
have been the wrong glyph anyway: 38 antialiased pixels against 21.
"""
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOptionMenuItem

from pyfiji import fiji_menubar

_ITEM = QStyleOptionMenuItem.MenuItemType

#: Zero, and both halves of that are deliberate (#24).
#:
#: Qt's scroller *overlays* the bottom of the item area and clips the items to it, where
#: Windows reserves a band outside them — so a non-zero value here would eat a row and
#: put the arrow 20 px inside the popup's edge. Zeroing it makes Qt reserve nothing,
#: clip nothing and draw nothing, and `pyfiji.ui.menu.Ij1Menu` paints both bands itself
#: over the top; the space they occupy comes from `PM_MenuVMargin` instead.
#:
#: It costs nothing behaviourally, which is not luck but is a coincidence worth naming.
#: Qt's hover test is `pos.y() >= height - scrollerHeight - fw - vmargin` (qmenu.cpp
#: ~1330), and with 0 + 1 + 19 that is exactly `height - POPUP_SCROLL_BAND` — the band.
#: Both arrows scroll on hover, and `scrollMenu`'s two `- vmargin` corrections then put
#: the last row's bottom exactly on the client bottom. Asserted, so a Qt that moves
#: either fails loudly.
SCROLLER_HEIGHT = 0

#: Big enough to fail qmenu.cpp:1183's `if (q->height() < screen.height() - df*2 - 1)`,
#: which otherwise *grows* a scrolling popup upward on the first scroll until it fills
#: the monitor. Windows keeps the window still and moves only the content.
#:
#: Derived rather than picked: the clamp fills whole rows, so it leaves at most
#: `POPUP_ITEM_H - 1` px of the monitor unused, and half of that rounded up always
#: fails the guard. Only returned while scrolling, where `Ij1Menu` sets the geometry
#: itself, so nothing else Qt computes from this metric survives to be seen.
SCROLL_DESKTOP_FRAME = fiji_menubar.POPUP_ITEM_H // 2


def _scrolling(widget):
    """Whether `widget` is an `Ij1Menu` laid out as a scrolling popup.

    `getattr` rather than `isinstance` on purpose: these metrics are asked for every
    `QMenu` in the application, and a plain one has to keep Qt's answers.
    """
    return bool(getattr(widget, "scrolling", False))


def _split(text):
    """Qt packs an accelerator into the item text after a tab; AWT keeps it in a
    separate `shortcutLabel` field. Same two strings, different carriage."""
    label, _, accel = text.partition("\t")
    return label, accel


def _has_separator(menu):
    """Whether this popup contains a separator, which Windows charges 22 px for (#26).

    Asked of the popup rather than of the item, because that is how Windows works it out:
    the pad goes on the widest *item* request, and every item then gets the popup's width.
    So the answer is the same for every item in the menu and has to be, or the items would
    come out different widths.

    Qt draws everything itself, so a separator is the only row PyFiji has that stands for
    the one Windows measures — see `fiji_menubar.POPUP_SEPARATOR_WIDTH_PAD`, where the
    broader predicate is recorded.

    From `actions()` and not from the laid-out rows, and it could not be done the other way
    even deliberately: `actionGeometry` calls `updateActionRects`, which calls this style
    back, so asking about geometry from inside `sizeFromContents` recurses until the stack
    goes. Tried, as a mutation.

    #26 gave a second reason that #27 has since retired, and it is worth recording because
    the mechanism it named was wrong. Qt used to drop a leading, trailing or repeated
    separator from the *layout* while Windows charged for it anyway, so the row list would
    have given the wrong width — and the comment here blamed a
    `SH_Menu_CollapseSeparators` style hint, which does not exist. It is
    `QMenu::separatorsCollapsible`, a widget property, and `pyfiji.ui.menu.Ij1Menu` now
    turns it off, so the two lists agree. Reading `actions()` is still the only thing that
    works, and it now also holds for a plain `QMenu` this style is installed on, which
    would still collapse.
    """
    if menu is None:
        return False
    return any(action.isSeparator() for action in menu.actions())


def _tab_width(menu):
    """The term Qt adds to every item's width on top of the style's, reproduced so it
    can be subtracted back off.

    `QMenuPrivate::updateActionRects` does `max_column_width += tabWidth`, where
    `tabWidth` is the widest accelerator *anywhere in the menu*. AWT does not work that
    way: `MeasureSelf` puts each accelerator inside its own item's width, so the popup
    is as wide as the widest **item** — not as the widest label plus the widest
    accelerator from some other item. The two agree only when both maxima belong to the
    same item, which in ij1's menus they usually do not, and the gap is tens of pixels.

    Subtracting here rather than fighting the layout keeps the algebra exact: Qt takes
    the maximum over items of `request + 36 - T` and then adds `T` back, which is
    `max(request) + 36` whatever `T` is. Only the maximum is used, so what the narrow
    items report on the way through does not reach the pixels — **but it must still be
    positive**. `updateActionRects` guards its assignment with `if (!sz.isEmpty())`, and
    a `QSize` is empty when either dimension is `<= 0`, so an item whose subtraction
    went negative kept a null rect and vanished from the menu entirely. Measured: with
    `Ctrl+Shift+P` in the Image menu, `Type` computed 31 + 13 + 36 - 81 = -1 and simply
    was not there. Hence the clamp in `sizeFromContents`.

    The *widest* item can never be the clamped one, which is what keeps the popup width
    exact and matters more now the pad can be as small as 14 (#26): whichever item owns the
    widest accelerator asks for at least `T + 2 * POPUP_CHECK_GUTTER`, so the maximum
    request is at least `T + 26` and comes out at 40 or more after the subtraction.
    """
    if menu is None:
        return 0
    fm = menu.fontMetrics()
    widest = 0
    for action in menu.actions():
        _, accel = _split(action.text())
        if not accel:
            seq = action.shortcut()
            accel = "" if seq.isEmpty() else seq.toString(QKeySequence.NativeText)
        if accel:
            widest = max(widest, fm.horizontalAdvance(accel))
    return widest


class Ij1MenuStyle(QProxyStyle):
    """The drop-down half of ij1's native menus. Install on the application.

    A proxy style rather than a stylesheet because two of the rules cannot be
    expressed as one: the disabled label is drawn *twice*, and the separator is an
    etch rather than a line. Once a custom `drawControl` is needed for those, the
    rest belongs beside them rather than split across two mechanisms.
    """

    # ---- metrics ---------------------------------------------------------
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_Menu_Scrollable:
            # Off by default, which is what makes a too-tall menu wrap into two
            # columns. On for a menu that has told us it is scrolling, which is the
            # only way to get Qt to keep one column at all. See `_scrolling`.
            return 1 if _scrolling(widget) else 0
        return super().styleHint(hint, option, widget, returnData)

    def pixelMetric(self, metric, option=None, widget=None):
        pm = QStyle.PixelMetric
        if metric == pm.PM_MenuPanelWidth:
            return fiji_menubar.POPUP_BORDER_W
        if metric == pm.PM_MenuHMargin:
            return fiji_menubar.POPUP_PADDING
        if metric == pm.PM_MenuVMargin:
            # The top and bottom insets, and the *only* knob that moves where Qt puts
            # the first row: `updateActionRects`' `base_y` is `vmargin + fw`. Windows
            # opens a 20 px arrow band there once it has to scroll (#24).
            return (fiji_menubar.POPUP_SCROLL_BAND - fiji_menubar.POPUP_BORDER_W
                    if _scrolling(widget) else fiji_menubar.POPUP_PADDING)
        if metric == pm.PM_MenuScrollerHeight and _scrolling(widget):
            return SCROLLER_HEIGHT
        if metric == pm.PM_MenuDesktopFrameWidth and _scrolling(widget):
            return SCROLL_DESKTOP_FRAME
        return super().pixelMetric(metric, option, widget)

    def sizeFromContents(self, contents, option, size, widget=None):
        if contents == QStyle.ContentsType.CT_Menu:
            # The host style adds a pixel here -- measured, 308 in and 309 out -- and it
            # lands on the right edge alone, giving 4 px of inset there against 3 on the
            # left. Windows' own popup is symmetric: client 147 in a 153 window, 3 px
            # every side. So this passes the computed size through untouched.
            return size
        if (contents == QStyle.ContentsType.CT_MenuItem
                and isinstance(option, QStyleOptionMenuItem)):
            if option.menuItemType == _ITEM.Separator:
                return QSize(size.width(), fiji_menubar.POPUP_SEPARATOR_H)
            label, accel = _split(option.text)
            fm = option.fontMetrics
            # `MeasureSelf`'s request, plus what Windows adds to the widest of them.
            # Added to *every* item rather than to the popup, because Qt takes the
            # widest item as the content width and then gives every item that width --
            # which is what Windows does too, so the two agree by the time anything is
            # drawn. See `fiji_menubar.popup_width`, whose pad this is spelling out
            # per item: the separator term is a property of the popup, so it has to be
            # asked of `widget` and not of this item.
            request = fiji_menubar.popup_item_width(
                fm.horizontalAdvance(label),
                fm.horizontalAdvance(accel) if accel else None)
            pad = (fiji_menubar.popup_width_pad(_has_separator(widget))
                   - _tab_width(widget))
            # Clamped at 1: a non-positive width makes Qt drop the item. See
            # `_tab_width`, which is where the subtraction and the trap are explained.
            return QSize(max(1, request + pad), fiji_menubar.POPUP_ITEM_H)
        return super().sizeFromContents(contents, option, size, widget)

    # ---- the frame -------------------------------------------------------
    def drawPrimitive(self, element, option, painter, widget=None):
        pe = QStyle.PrimitiveElement
        if element == pe.PE_PanelMenu:
            painter.fillRect(option.rect, QColor(*fiji_menubar.POPUP_BACKGROUND))
            return
        if element == pe.PE_FrameMenu:
            # 1 px, and drawn on the rect's own edge: `drawRect` spans w+1 pixels, so
            # the bottom-right has to come in by one or the border lands outside.
            painter.setPen(QColor(*fiji_menubar.POPUP_BORDER))
            painter.drawRect(option.rect.adjusted(0, 0, -1, -1))
            return
        super().drawPrimitive(element, option, painter, widget)

    # ---- the items -------------------------------------------------------
    def drawControl(self, element, option, painter, widget=None):
        if (element == QStyle.ControlElement.CE_MenuScroller
                and isinstance(option, QStyleOptionMenuItem)):
            self._scroll_band(option, painter)
            return
        if (element != QStyle.ControlElement.CE_MenuItem
                or not isinstance(option, QStyleOptionMenuItem)):
            super().drawControl(element, option, painter, widget)
            return
        rect = option.rect
        if option.menuItemType == _ITEM.Separator:
            self._separator(rect, painter)
            return

        state = QStyle.StateFlag
        selected = bool(option.state & state.State_Selected)
        enabled = bool(option.state & state.State_Enabled)
        painter.fillRect(rect, QColor(*(fiji_menubar.HIGHLIGHT if selected
                                        else fiji_menubar.POPUP_BACKGROUND)))

        # awt_MenuItem.cpp:411-425, and in this order: the check goes down after the
        # fill and before the string. It takes `crText`, which is the colour the *label*
        # would have had were it not embossed — so it inverts on a selected row and greys
        # on a disabled one, but is never drawn twice. Kept separate from the label's pen
        # below rather than shared, because the emboss is exactly what does not apply.
        if (option.checkType != QStyleOptionMenuItem.CheckType.NotCheckable
                and option.checked):
            self._check(rect, painter,
                        fiji_menubar.HIGHLIGHT_TEXT if selected and enabled
                        else (fiji_menubar.MENU_TEXT if enabled
                              else fiji_menubar.GRAY_TEXT))

        # The painter arrives carrying the *application's* font, not the menu's, so
        # without this every label renders in Segoe UI 9pt while measuring as Arial 15
        # px — which looks like a one-row baseline error rather than a wrong typeface.
        painter.setFont(option.font)
        label, accel = _split(option.text)
        x = rect.left() + fiji_menubar.POPUP_TEXT_X
        baseline = rect.top() + fiji_menubar.POPUP_BASELINE_Y
        if not enabled and not selected:
            # awt_MenuItem.cpp:441-447. Two draws, and the offset copy goes down
            # first so the shadow copy sits on top of it.
            dx, dy = fiji_menubar.EMBOSS_OFFSET
            painter.setPen(QColor(*fiji_menubar.EMBOSS_HIGHLIGHT))
            painter.drawText(x + dx, baseline + dy, label)
            painter.setPen(QColor(*fiji_menubar.EMBOSS_SHADOW))
        elif selected:
            painter.setPen(QColor(*(fiji_menubar.HIGHLIGHT_TEXT if enabled
                                    else fiji_menubar.GRAY_TEXT)))
        else:
            painter.setPen(QColor(*fiji_menubar.MENU_TEXT))
        painter.drawText(x, baseline, label)

        if accel:
            # TA_RIGHT at `textRect.right - checkWidth`. Win32's RECT.right is
            # exclusive where Qt's right() is inclusive, hence the +1.
            edge = rect.right() + 1 - fiji_menubar.POPUP_CHECK_GUTTER
            painter.drawText(edge - option.fontMetrics.horizontalAdvance(accel),
                             baseline, accel)
        if option.menuItemType == _ITEM.SubMenu:
            self._arrow(rect, painter, selected, enabled)

    def _check(self, rect, painter, colour):
        """One check mark, `fiji_menubar.POPUP_CHECK_GLYPH`, where AWT blits it (#22).

        A pixel loop rather than a path, because the glyph is a 1-bpp bitmap and not a
        stroke: `DrawCheck` `StretchBlt`s it with `SRCCOPY`, so every pixel is either
        the text colour or the background and there is nothing to antialias. Drawing it
        as two diagonals instead would be a different glyph that happens to look like
        this one — the ink is 3 px thick on the long arm and 2 on the short, which is
        what halving a doubled 26x26 hand-drawn asset gives you.

        `Qt`'s own `PE_IndicatorMenuCheckMark` is never reached: `drawControl` paints
        `CE_MenuItem` itself. That is deliberate — Qt's mark is 38 antialiased pixels
        against these 21, a row higher and a column right, sharing only 16 of them.
        """
        top, _ = fiji_menubar.check_square(rect.height(),
                                          fiji_menubar.POPUP_CHECK_GUTTER)
        painter.setPen(QColor(*colour))
        for dy, row in enumerate(fiji_menubar.POPUP_CHECK_GLYPH):
            y = rect.top() + top + dy
            for dx, cell in enumerate(row):
                if cell == "#":
                    painter.drawPoint(rect.left() + dx, y)

    def _scroll_band(self, option, painter):
        """One 20 px scroll-arrow band, as `CE_MenuScroller` (#24).

        Qt never calls this, because `PM_MenuScrollerHeight` is 0 — `pyfiji.ui.menu`
        invokes it directly for both bands after the items are painted. Implemented as
        the control element Qt *would* have used rather than as a private helper, so it
        stays the right answer if a later Qt reaches it on its own.

        `option.rect` is the whole band in the popup's own coordinates, `State_DownArrow`
        picks the direction and `State_Enabled` says there is something that way. The fill
        skips the popup's border row on the band's outer edge and one column each side, so
        the frame `PE_FrameMenu` drew survives; every other pixel here is this band's.
        """
        rect, state = option.rect, option.state
        down = bool(state & QStyle.StateFlag.State_DownArrow)
        border = fiji_menubar.POPUP_BORDER_W
        painter.fillRect(rect.adjusted(border, 0 if down else border,
                                       -border, -border if down else 0),
                         QColor(*fiji_menubar.POPUP_BACKGROUND))

        top = rect.top() + (fiji_menubar.POPUP_SCROLL_ARROW_DOWN_TOP if down
                            else fiji_menubar.POPUP_SCROLL_ARROW_UP_TOP)
        centre = rect.left() + fiji_menubar.POPUP_SCROLL_ARROW_CENTRE_X
        rows = []
        for i in range(fiji_menubar.POPUP_SCROLL_ARROW_ROWS):
            half = (fiji_menubar.POPUP_SCROLL_ARROW_W // 2 - i) if down else i
            rows.append((top + i, half))
        if state & QStyle.StateFlag.State_Enabled:
            self._triangle(painter, rows, centre, (0, 0), fiji_menubar.MENU_TEXT)
        else:
            # Windows' own disabled glyph, and it is the emboss `awt_MenuItem.cpp`
            # uses for a disabled label: the highlight copy goes down first so the
            # shadow copy sits on top of it. Measured on the up arrow of a popup
            # scrolled to the top, where there is nothing above to reach.
            self._triangle(painter, rows, centre, fiji_menubar.EMBOSS_OFFSET,
                           fiji_menubar.EMBOSS_HIGHLIGHT)
            self._triangle(painter, rows, centre, (0, 0),
                           fiji_menubar.EMBOSS_SHADOW)

    @staticmethod
    def _triangle(painter, rows, centre, offset, colour):
        dx, dy = offset
        painter.setPen(QColor(*colour))
        for y, half in rows:
            painter.drawLine(centre - half + dx, y + dy, centre + half + dx, y + dy)

    def _separator(self, rect, painter):
        """Windows' etch: two rows inside a 9 px item, inset 1 px each side."""
        painter.fillRect(rect, QColor(*fiji_menubar.POPUP_BACKGROUND))
        inset = fiji_menubar.POPUP_SEPARATOR_INSET_X
        for row, colour in fiji_menubar.POPUP_SEPARATOR_ETCH:
            painter.setPen(QColor(*colour))
            painter.drawLine(rect.left() + inset, rect.top() + row,
                             rect.right() - inset, rect.top() + row)

    def _arrow(self, rect, painter, selected, enabled):
        """A solid triangle in the measured 4x7 box, widening then narrowing.

        The box is measured; the triangle inside it is inferred from the box, which
        makes this the softest thing in the module -- flagged in
        `fiji_menubar.POPUP_ARROW_W` too so it is not read as pixel evidence.
        """
        top, bottom = fiji_menubar.POPUP_ARROW_ROWS
        right = rect.right() - fiji_menubar.POPUP_ARROW_RIGHT_INSET
        left = right - fiji_menubar.POPUP_ARROW_W + 1
        rows = bottom - top + 1
        colour = (fiji_menubar.HIGHLIGHT_TEXT if selected and enabled
                  else fiji_menubar.EMBOSS_SHADOW if not enabled
                  else fiji_menubar.MENU_TEXT)
        painter.setPen(QColor(*colour))
        for i in range(rows):
            width = min(i + 1, rows - i, fiji_menubar.POPUP_ARROW_W)
            painter.drawLine(left, rect.top() + top + i,
                             left + width - 1, rect.top() + top + i)
