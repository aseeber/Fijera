"""Where a menu goes: a drop-down against its bar item (#25), a submenu against its
parent item (#23). Qt gets both nearly right and neither exactly.

SCAFFOLDING in structure, MEASURED in content: the rules themselves are
`pyfiji.fiji_menubar.dropdown_origin` and `submenu_origin`, measured from Fiji's own
menu bar and its own popup; this module is only the hook that applies them.

**One class, two rules, chosen by which parent it was given.** A menu is a drop-down if
it was told its menu *bar* and a submenu if it was told its parent *menu*; told neither,
it is left entirely to Qt. That is not symmetry for its own sake — the two rules cannot
be derived from each other, because they are stated in different coordinates. A
submenu's *client* abuts its parent item, so the two windows overlap by their two
`POPUP_CLIENT_INSET` frames; a drop-down's *window* abuts the bar, so its client stands
one inset clear of the band. See the two functions for the measurements.

**Qt's rules are the same shape as Windows' and diverge in four places, one per axis
per surface.** For a drop-down, `QMenuBarPrivate::popupAction` (qmenubar.cpp:286) uses
`actionRect.bottomLeft() + QPoint(0, 1)`, which is Windows' rule exactly — but against
the wrong rect and with one extra branch:

* **One pixel vertically, always.** A `QMenuBar` action rect is the full 20 px
  `FOOTPRINT_H`, including the border row below the band, where Windows hangs the
  drop-down off the 19 px `BAND_HEIGHT`. So Qt lands a pixel low on every drop-down.
* **By the bar item's width horizontally, when the drop-down fits neither below the
  item nor above it.** `qmenubar.cpp:309-325` shifts it sideways by `actionWidth`;
  Windows keeps the item's left edge and pins the popup to the monitor's bottom, which
  Qt then does too (qmenu.cpp:2494-2498) — so the y agrees and only the x is wrong.
  Not a rare branch: Fiji's `Plugins` is **1168 px**, which fits below the bar only
  while the main window is near the top of the screen, and never on a 1080-tall display.

Qt agrees on everything else — the x in the ordinary case, both monitor clamps, and the
flip above the item. For a submenu, `internalDelayedPopup` (qmenu.cpp:3671-3686) lines
the two items up as Windows does, and its flip (qmenu.cpp:2532-2537) lands on exactly
the same pixel; it is one pixel out horizontally, where `PM_SubMenuOverlap` wants
`1 - POPUP_CLIENT_INSET`, and **140 px** out when the submenu will not fit below,
going to the bottom of the *screen* where Windows goes to the bottom of the *item*.

Three of the four cannot be reached through the style at all — Qt's screen fitting and
the menu bar's sideways shift are inside `QMenuPrivate::popup` and
`QMenuBarPrivate::popupAction`, with no metric or hint in front of either — so all four
are done here instead, in one place, from two rules.

**`showEvent` is the hook because it runs before the window is mapped.**
`QWidgetPrivate::show_helper` sends the show event and *then* calls `show_sys()`, under
a comment saying so (qwidget.cpp:8128), so moving the popup here costs no flicker.
By that point Qt has already sized the menu, which is deliberate: the size stays Qt's,
including any clamping it did, and only the position is ours.

**One interaction is not exercised and is recorded rather than claimed.** Qt's *sloppy
submenu* tracking — the diagonal region that keeps a submenu open while the pointer
travels towards it — is set up in `internalDelayedPopup` from the parent action's rect,
before this move happens. A one-pixel shift cannot matter to it; the mirrored case moves
the submenu by hundreds of pixels, and whether the sloppy region follows is untested,
because testing it needs synthetic mouse movement. Windows has the same geometry and its
own hit-testing copes, so the worst case is a submenu that closes a little eagerly when
the pointer cuts a corner — a behaviour, not an appearance.
"""
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMenu

from pyfiji import fiji_menubar


class Ij1Menu(QMenu):
    """A menu that puts itself where Windows would, given what it hangs off.

    Pass `parent_bar` when this menu is a top-level drop-down — the `QMenuBar` it sits
    in — and `parent_menu` when it is a submenu — the menu it hangs off. A menu told
    neither is left entirely to Qt, which keeps this class usable as a plain `QMenu` and
    makes the two rules opt-in rather than guessed at.
    """

    def __init__(self, title="", parent=None, parent_menu=None, parent_bar=None):
        super().__init__(title, parent)
        self.parent_menu = parent_menu
        self.parent_bar = parent_bar

    def showEvent(self, event):
        super().showEvent(event)
        origin = self._windows_origin()
        if origin is not None:
            self.move(*origin)

    def _windows_origin(self):
        """Where Windows would put this menu, or None to leave Qt's answer standing.

        None rather than a guess whenever the answer would be invented: no parent
        recorded; the parent item having no rect, which is Qt's way of saying this menu
        is not in that parent after all; no screen to measure against; and a computed
        position that falls off the top or left of the monitor. That last one is the
        honest boundary — past it Windows clamps the popup's *height* and draws its own
        scroll arrows, which is a different surface with its own ticket, and putting the
        menu somewhere unreachable would be worse than Qt's answer.

        Deliberately a function of widget state and nothing else — no check that the
        parent is on screen — so it can be asserted without showing a window, which the
        test suite never does. The only caller is `showEvent`, and a menu is only ever
        shown while whatever it hangs off is up.
        """
        if self.parent_bar is not None:
            return self._clamped(self._dropdown_origin())
        if self.parent_menu is not None:
            return self._clamped(self._submenu_origin())
        return None

    def _clamped(self, origin):
        """`origin` unless it leaves the monitor's top-left, where Qt's answer is safer."""
        if origin is None:
            return None
        (x, y), screen = origin
        if x < screen[0] or y < screen[1]:
            return None
        return x, y

    def _dropdown_origin(self):
        bar = self.parent_bar
        rect = bar.actionGeometry(self.menuAction())
        if rect.isEmpty():
            return None
        top_left = bar.mapToGlobal(rect.topLeft())
        screen = self._screen(top_left, bar)
        if screen is None:
            return None
        # BAND_HEIGHT and not `rect.height()`: Qt's action rect is the whole 20 px
        # footprint, border row included, and Windows hangs the drop-down off the 19 px
        # band. Taking the rect's own height is exactly Qt's one-pixel error.
        item = (top_left.x(), top_left.y(),
                top_left.x() + rect.width(), top_left.y() + fiji_menubar.BAND_HEIGHT)
        return fiji_menubar.dropdown_origin(
            item, (self.width(), self.height()), screen), screen

    def _submenu_origin(self):
        parent = self.parent_menu
        rect = parent.actionGeometry(self.menuAction())
        if rect.isEmpty():
            return None
        top_left = parent.mapToGlobal(rect.topLeft())
        item = (top_left.x(), top_left.y(),
                top_left.x() + rect.width(), top_left.y() + rect.height())
        pg = parent.geometry()
        # Windows flips at the *monitor* edge, not the desktop's, and the monitor that
        # counts is the parent popup's.
        screen = self._screen(pg.topLeft(), parent)
        if screen is None:
            return None
        return fiji_menubar.submenu_origin(
            (pg.left(), pg.top(), pg.left() + pg.width(), pg.top() + pg.height()),
            item, (self.width(), self.height()), screen), screen

    @staticmethod
    def _screen(point, widget):
        """The monitor rect `point` lands on, as an exclusive (l, t, r, b), or None."""
        screen = QGuiApplication.screenAt(point) or widget.screen()
        if screen is None:
            return None
        g = screen.geometry()
        return (g.left(), g.top(), g.left() + g.width(), g.top() + g.height())
