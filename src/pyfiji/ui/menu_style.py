"""AWT's classic owner-drawn drop-down, reproduced through Qt (#20).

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

**Where a menu goes is not here** — neither a submenu against its parent item nor a
drop-down against its bar item. Both are positions rather than paints, and neither is
reachable from a style at any rate: Qt's screen fitting is inside `QMenuPrivate::popup`
and the menu bar's sideways shift inside `QMenuBarPrivate::popupAction`, with no metric
or hint in front of either. See `pyfiji.ui.menu`, which applies
`fiji_menubar.submenu_origin` and `dropdown_origin` on the widget. This module still
draws the arrow that says a submenu exists; that is the only part of it a style can own.

**Still not implemented, because still not measured.** The check-mark glyph: a
resource inside `awt.dll` rather than Windows', with its own ticket.
"""
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOptionMenuItem

from pyfiji import fiji_menubar

_ITEM = QStyleOptionMenuItem.MenuItemType


def _split(text):
    """Qt packs an accelerator into the item text after a tab; AWT keeps it in a
    separate `shortcutLabel` field. Same two strings, different carriage."""
    label, _, accel = text.partition("\t")
    return label, accel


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
    def pixelMetric(self, metric, option=None, widget=None):
        pm = QStyle.PixelMetric
        if metric == pm.PM_MenuPanelWidth:
            return fiji_menubar.POPUP_BORDER_W
        if metric in (pm.PM_MenuHMargin, pm.PM_MenuVMargin):
            return fiji_menubar.POPUP_PADDING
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
            # `MeasureSelf`'s request, plus the 36 px Windows adds to the widest of
            # them. Added to *every* item rather than to the popup, because Qt takes
            # the widest item as the content width and then gives every item that
            # width -- which is what Windows does too, so the two agree by the time
            # anything is drawn. See `fiji_menubar.popup_width`.
            request = fiji_menubar.popup_item_width(
                fm.horizontalAdvance(label),
                fm.horizontalAdvance(accel) if accel else None)
            # Clamped at 1: a non-positive width makes Qt drop the item. See
            # `_tab_width`, which is where the subtraction and the trap are explained.
            return QSize(max(1, request + fiji_menubar.POPUP_WIDTH_PAD
                             - _tab_width(widget)),
                         fiji_menubar.POPUP_ITEM_H)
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
