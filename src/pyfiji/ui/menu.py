"""Where a drop-down's submenu goes, which Qt gets nearly right (#23).

SCAFFOLDING in structure, MEASURED in content: the rule itself is
`pyfiji.fiji_menubar.submenu_origin`, measured from Fiji's own popup; this module is
only the hook that applies it.

**Qt's rule and Windows' are the same shape, and differ in two places.** Both align a
submenu with the parent item that opened it — `QMenu::internalDelayedPopup`
(qmenu.cpp:3671-3686) offsets by the submenu's first action so the two items line up,
which is Windows' *client top = item top* stated in Qt's own terms, and both mirror the
submenu to the parent's left when there is no room to the right. Measured on this
desktop, Qt's flip lands on exactly the same pixel as Windows'. What diverges:

* **One pixel horizontally.** Qt places the submenu at `actionRect.right() +
  PM_SubMenuOverlap` with `right()` *inclusive*, and `QCommonStyle` returns
  `-PM_MenuPanelWidth`, which for this style is 1. Windows puts the submenu's client
  left on the parent item's right, so the offset wants to be `1 -
  POPUP_CLIENT_INSET` = −2.
* **Everything, when the submenu does not fit below.** Qt pushes it to the *bottom of
  the screen* (qmenu.cpp:2494-2498); Windows aligns its client bottom with the parent
  item's bottom. Measured 233 px apart on a 1440-tall screen, and it is not a rare
  case: Fiji's `Image > Lookup Tables` has 52 items.

The second one cannot be reached through the style at all — Qt's screen fitting is
inside `QMenuPrivate::popup` with no metric or hint in front of it — so both are done
here instead, in one place, from one rule.

**`showEvent` is the hook because it runs before the window is mapped.**
`QWidgetPrivate::show_helper` sends the show event and *then* calls `show_sys()`, under
a comment saying so (qwidget.cpp:8128), so moving the popup here costs no flicker.
By that point Qt has already sized the menu, which is deliberate: the size stays Qt's,
including any clamping it did, and only the position is ours.

**One interaction is not exercised and is recorded rather than claimed.** Qt's *sloppy
submenu* tracking — the diagonal region that keeps a submenu open while the pointer
travels towards it — is set up in `internalDelayedPopup` from the parent action's rect,
before this move happens. A one-pixel horizontal shift cannot matter to it; the
mirrored case moves the submenu by hundreds of pixels, and whether the sloppy region
follows is untested, because testing it needs synthetic mouse movement. Windows has the
same geometry and its own hit-testing copes, so the worst case is a submenu that closes
a little eagerly when the pointer cuts a corner — a behaviour, not an appearance.
"""
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMenu

from pyfiji import fiji_menubar


class Ij1Menu(QMenu):
    """A drop-down that places its submenus where Windows would.

    Pass `parent_menu` when this menu *is* a submenu — the menu it hangs off. A menu
    with no `parent_menu` is left entirely to Qt, which is the right default: where a
    top-level drop-down sits against its menu-bar item is a separate question and has
    never been measured, so this must not silently answer it.
    """

    def __init__(self, title="", parent=None, parent_menu=None):
        super().__init__(title, parent)
        self.parent_menu = parent_menu

    def showEvent(self, event):
        super().showEvent(event)
        origin = self._windows_origin()
        if origin is not None:
            self.move(*origin)

    def _windows_origin(self):
        """`fiji_menubar.submenu_origin` for this menu, or None to leave Qt's answer.

        None rather than a guess in three cases: no parent menu recorded; the parent
        item having no rect, which is Qt's way of saying this menu is not in that menu
        after all; and a computed position that falls off the top or left of the
        monitor. That last one is the honest boundary — past it Windows clamps the popup
        and draws scroll arrows, which is a different surface with its own ticket, and
        putting the menu somewhere unreachable would be worse than Qt's answer.

        Deliberately a function of widget state and nothing else — no check that the
        parent is on screen — so it can be asserted without showing a window, which the
        test suite never does. The only caller is `showEvent`, and a submenu is only
        ever shown while its parent is up.
        """
        parent = self.parent_menu
        if parent is None:
            return None
        rect = parent.actionGeometry(self.menuAction())
        if rect.isEmpty():
            return None
        top_left = parent.mapToGlobal(rect.topLeft())
        item = (top_left.x(), top_left.y(),
                top_left.x() + rect.width(), top_left.y() + rect.height())
        pg = parent.geometry()
        # Windows flips at the *monitor* edge, not the desktop's, and the monitor that
        # counts is the parent popup's.
        screen = QGuiApplication.screenAt(pg.topLeft()) or parent.screen()
        if screen is None:
            return None
        sg = screen.geometry()
        x, y = fiji_menubar.submenu_origin(
            (pg.left(), pg.top(), pg.left() + pg.width(), pg.top() + pg.height()),
            item, (self.width(), self.height()),
            (sg.left(), sg.top(), sg.left() + sg.width(), sg.top() + sg.height()))
        if x < sg.left() or y < sg.top():
            return None
        return x, y
