"""SCAFFOLDING in structure, MEASURED in content — where a menu goes, and how tall.

A drop-down against its bar item (#25), a submenu against its parent item (#23), a popup at
the cursor (#72), and any of them clamped to the monitor with scroll arrows (#24). Qt gets
all four nearly right and none of them exactly.

Both halves of that first line are load-bearing: the rules themselves are
`pyfiji.fiji_menubar.dropdown_origin`, `submenu_origin`, `cursor_popup_origin` and
`scrolled_popup_height`, measured from Fiji's own menu bar and its own popups; this module
is only the hook that applies them, plus the two arrow bands Qt will not draw on its own.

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
* **Nowhere at all, when the drop-down fits neither below the item nor above it — and
  this is the one place Qt turns out to be *right*.** `qmenubar.cpp:309-325` shifts it
  sideways by `actionWidth` and `qmenu.cpp:2494-2498` pins it to the monitor's bottom.
  This paragraph used to say Windows keeps the item's **left** edge there, which
  [#108](https://github.com/aseeber/PyFiji/issues/108) measured to be wrong for a
  *clicked* drop-down (it slides clear of the item, which is what `rcExclude` is for) and
  [#114](https://github.com/aseeber/PyFiji/issues/114) refined again (when the slide would
  overrun the monitor it **mirrors** about the item rather than clamping). Both of those
  are what Qt already does: `qt-menu-origins.tsv` has three shown drop-downs in that arm,
  two distinct menus, and Qt wanted the identical pixel on both axes each time. So the
  branch is not a divergence at all, and `dropdown_origin` serves it because the same
  expression serves the two branches that *are*.
  Not a rare branch either: Fiji's `Plugins` is **1194 px**, which fits below the bar only
  while the main window is near the top of the screen, and never on a 1080-tall display.

Qt agrees on everything else — the x in the ordinary case, both monitor clamps, and the
flip above the item. For a submenu, `internalDelayedPopup` (qmenu.cpp:3671-3686) lines
the two items up as Windows does, and its horizontal mirror lands on exactly the same
pixel; it is one pixel out horizontally in the ordinary case, where `PM_SubMenuOverlap`
wants `1 - POPUP_CLIENT_INSET`, and **26 to 603 px** out when the submenu will not fit
below, going to the bottom of the *screen* where Windows goes to the bottom of the *item*.

**Those four are now readings of shown windows and not only of Qt's source**
([#115](https://github.com/aseeber/PyFiji/issues/115)). `tools/qt_origins.py` opens 609
popups of PyFiji's own tree over seven parks and reads back where each window ended up,
Qt's `geometry()` and Windows' `GetWindowRect` agreeing on every one: **the one-pixel
vertical error is 53 of the 56 drop-downs, the one-pixel horizontal one is 374 of the 375
ordinary submenus, and the biggest divergence anywhere in this tree is 603 px** at the
corner where both submenu fallbacks fire at once. Every one of the 609 landed where the
rules say. See `docs/wayfinder/menu-geometry.md` §6e for what the round could *not*
witness, which is the more useful half.

Three of the four cannot be reached through the style at all — Qt's screen fitting and
the menu bar's sideways shift are inside `QMenuPrivate::popup` and
`QMenuBarPrivate::popupAction`, with no metric or hint in front of either — so all four
are done here instead, in one place, from two rules.

**And when neither rule can be honoured because the popup is too tall, the answer is a
different height rather than a different position (#24).** Windows shortens the popup to
two 20 px arrow bands plus whole rows and then places *that* by the ordinary rule — so
neither rule needed a new branch, and `_clamp_to_monitor` runs first so both get the right
`size`. Qt would instead **wrap into two columns**: 310 px wide against Windows' 157 on
the measured case, pinned to the top of the screen rather than its bottom. Not a subtle
divergence and not a rare one — Fiji's `Plugins` is 1168 px, which overflows any 1080-tall
display. Four style metrics and one paint make it exact; `pyfiji.ui.menu_style` carries
the two that are trades rather than measurements.

**And one rule that is neither a position nor a height, but a row count (#27).** Qt
declines to lay out a leading, trailing or repeated separator; Windows draws all three,
measured. That is not a corner: Fiji's `Window` drop-down ends with two adjacent
separators and a `Console` row, and its own captured pixels
(`docs/wayfinder/menubar-dropdown-641x215.png`) carry both etches 9 px apart inside the
180 px #25 measured. So `__init__` turns the collapse off, and every separator earns a
row. See the comment there for why it is a property rather than a style hint.

**`showEvent` is the hook because it runs before the window is mapped.**
`QWidgetPrivate::show_helper` sends the show event and *then* calls `show_sys()`, under
a comment saying so (qwidget.cpp:8128), so moving the popup here costs no flicker.
By that point Qt has already sized the menu, which is deliberate: the size stays Qt's,
including any clamping it did, and only the position is ours.

**And that paragraph is now a measurement rather than a reading of `qwidget.cpp`** (#115).
The `move()` issued here survives `show_sys()`: on all 609 shown popups Windows had the
window at the pixel this rule asked for, none of them moved after the show event, and not
one was re-clamped to Qt's own answer. `tools/qt_origins.py --check` re-takes the whole
round AFK in one command.

**One interaction is not exercised and is recorded rather than claimed.** Qt's *sloppy
submenu* tracking — the diagonal region that keeps a submenu open while the pointer
travels towards it — is set up in `internalDelayedPopup` from the parent action's rect,
before this move happens. A one-pixel shift cannot matter to it; the mirrored case moves
the submenu by hundreds of pixels, and whether the sloppy region follows is untested,
because testing it needs synthetic mouse movement. Windows has the same geometry and its
own hit-testing copes, so the worst case is a submenu that closes a little eagerly when
the pointer cuts a corner — a behaviour, not an appearance.
"""
from PySide6.QtCore import QEvent, QPoint, QRect
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QStyleOptionMenuItem

from pyfiji import fiji_menubar


class Ij1Menu(QMenu):
    """A menu that puts itself where Windows would, given what it hangs off.

    Pass `parent_bar` when this menu is a top-level drop-down — the `QMenuBar` it sits
    in — and `parent_menu` when it is a submenu — the menu it hangs off. **A third case
    arrived with #72**: a menu raised through `popup_at` at a screen point, which is the
    image canvas's right-click popup and the one placement that hangs off no widget at
    all. A menu told none of the three is left entirely to Qt, which keeps this class
    usable as a plain `QMenu` and makes the rules opt-in rather than guessed at. The
    height clamp below is tied to the same condition on purpose: shortening a popup
    without also placing it would put it somewhere neither toolkit chose.
    """

    #: Set on the way through `showEvent` when this popup will not fit the monitor, and
    #: read by `Ij1MenuStyle` through four pixel metrics. A class attribute so a menu
    #: that never overflows never grows an instance one.
    scrolling = False

    #: The screen point this menu was raised **at**, set by `popup_at` and read by the
    #: third placement rule (#72). A class attribute at `None` for the same reason
    #: `scrolling` is one: a drop-down never has a point, and the third rule must not be
    #: reachable by a menu that was given a parent instead.
    point = None

    #: The labels of **this popup's** rows that a click will refuse and that a ticket could
    #: still discharge — `executer.owes_a_ticket`, asked once per row while the widgets are
    #: built ([#285](https://github.com/aseeber/PyFiji/issues/285)). `Ij1MenuStyle.drawControl`
    #: reads it and draws those labels in `menu_style.MARK_TEXT`.
    #:
    #: **Labels rather than actions, because a style is never handed the action.** Qt gives
    #: `drawControl` a `QStyleOptionMenuItem` and the widget, and nothing on the option names
    #: the `QAction` it was built from. A label is a key *within one popup* — every one of
    #: PyFiji's 527 leaf paths is unique and a path is a popup plus a label, so the only
    #: repeats inside a popup are separators, which the style answers before it gets here.
    #:
    #: A class attribute at empty for the reason `scrolling` and `point` are ones: this style
    #: is installed on the application, so it is asked about every `QMenu` in the program, and
    #: a plain one must cost nothing and draw AWT's colours. `getattr(widget, "marked", ())`
    #: at the read is the other half of that — the style is also installed on menus this class
    #: never made.
    marked = frozenset()

    def __init__(self, title="", parent=None, parent_menu=None, parent_bar=None):
        super().__init__(title, parent)
        # Windows has no collapsing rule: every separator appended is a 9 px row, wherever
        # it sits (#27). Qt drops a leading, a trailing and a repeated one -- and this is a
        # *property* rather than a style hint, which matters because three places in this
        # repo used to name a `SH_Menu_CollapseSeparators` that does not exist. The
        # behaviour is `QMenuPrivate::collapsibleSeparators`, read by
        # `getLastVisibleAction` for the trailing case and by `updateActionRects`
        # (`previousWasSeparator`, initialised true so a leading one goes too) for the
        # rest; `QMenu::setSeparatorsCollapsible` is the only way in.
        #
        # Here rather than in the style because it decides which rows *exist*, which is
        # behaviour and not paint -- the same split that put placement in this class and
        # the etch in `Ij1MenuStyle`. It costs nothing else: Qt skips separators in
        # keyboard navigation by `isSeparator()` and not by rect, so the extra rows are
        # still unfocusable, and the width term is unaffected. Both asserted.
        self.setSeparatorsCollapsible(False)
        self.parent_menu = parent_menu
        self.parent_bar = parent_bar

    def showEvent(self, event):
        screen = self._target_screen()
        if screen is not None:
            self._clamp_to_monitor(screen)
        super().showEvent(event)
        origin = self._windows_origin()
        if origin is not None:
            self.move(*origin)

    def popup_at(self, x, y):
        """Raise this menu at a screen point — `PopupMenu.show(component, sx, sy)`.

        The image canvas's door (#72), and the third of the three placements this class
        knows. `x, y` are **screen** coordinates where ij1's are the origin component's;
        AWT does that conversion inside `WPopupMenuPeer` and the measurement showed it is a
        plain addition, so the caller does it and this method takes the result. See
        `fiji_menubar.cursor_popup_origin` for the four rows that settle the rest.

        `QMenu.popup` rather than `exec`: ij1's `PopupMenu.show` returns to
        `handlePopupMenu` — on Windows the *toolkit* thread blocks inside
        `TrackPopupMenu`, not the caller — and `exec` would block PyFiji's Qt thread inside
        a mouse handler, which is a different program.
        """
        self.point = (x, y)
        self.popup(QPoint(x, y))

    # ---- taller than the monitor (#24) -----------------------------------
    def _clamp_to_monitor(self, screen):
        """Take Windows' height when Qt's will not fit, and its layout with it.

        Windows keeps two `POPUP_SCROLL_BAND` bands and whole rows in between; Qt would
        instead **wrap into two columns** — 310 px wide against Windows' 157 on the
        measured case, which is a different widget rather than a misplaced one. Turning
        `SH_Menu_Scrollable` on is the only thing that stops the wrap, and it is a style
        hint, so this sets `scrolling` and then makes Qt lay out again.

        **The event goes twice, and the order inside `QMenu::changeEvent` is why:** it
        dirties the action rects, calls `resize(sizeHint())`, and only *then* creates the
        scroller. So the first pass re-lays out with `d->scroll` still null and wraps
        anyway; the second finds the scroller there and keeps one column. Both happen
        before `QWidgetPrivate::show_helper` calls `show_sys()`, so no intermediate
        layout is ever mapped — the same property of `showEvent` the placement relies on.
        """
        monitor = screen[3] - screen[1]
        rows = self._row_heights()
        # Decided fresh on every show rather than latched, because the monitor can change
        # between two shows of the same menu and a popup left with its bands reserved on a
        # taller screen would draw two arrows with nothing to scroll to. The test is on the
        # height the popup would ask for *unclamped*, which is a function of its rows alone
        # and so gives the same answer whichever layout it is currently in.
        scrolling = fiji_menubar.popup_height(rows) > monitor
        if scrolling != self.scrolling:
            self.scrolling = scrolling
            for _ in range(2):
                QApplication.sendEvent(self, QEvent(QEvent.Type.StyleChange))
            rows = self._row_heights()
        granted = fiji_menubar.scrolled_popup_height(rows, monitor)
        if granted != self.height():
            self.resize(self.width(), granted)

    def _rows(self):
        """Every laid-out row's rect, in order, as Qt made them.

        Qt's own rects rather than the action list, because Qt decides which actions count
        as visible, and both the clamp and the arrows' state have to agree with the layout
        that will be painted rather than hold a second opinion about it.

        Since #27 turned the collapse off, the two lists agree for separators as well --
        which is the point, not a reason to stop reading the rects. A hidden action still
        gets a null rect, and this way the clamp keeps measuring what will be painted.
        """
        return [rect for rect in (self.actionGeometry(action)
                                  for action in self.actions())
                if not rect.isEmpty()]

    def _row_heights(self):
        return [rect.height() for rect in self._rows()]

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.scrolling:
            return
        band = fiji_menubar.POPUP_SCROLL_BAND
        painter = QPainter(self)
        for rect, down in ((QRect(0, 0, self.width(), band), False),
                           (QRect(0, self.height() - band, self.width(), band), True)):
            option = QStyleOptionMenuItem()
            option.initFrom(self)
            option.rect = rect
            option.menuItemType = QStyleOptionMenuItem.MenuItemType.Scroller
            option.state = QStyle.StateFlag.State_None
            if down:
                option.state |= QStyle.StateFlag.State_DownArrow
            if self._can_scroll(down):
                option.state |= QStyle.StateFlag.State_Enabled
            self.style().drawControl(QStyle.ControlElement.CE_MenuScroller, option,
                                     painter, self)

    def _can_scroll(self, down):
        """Whether there is anything that way, which is what decides the emboss.

        Qt keeps the answer in `QMenuPrivate::scroll->scrollFlags`, which is private, so
        this reads it off the layout instead: nothing is off the top exactly while the
        first row starts on the band's inner edge, and nothing is off the bottom exactly
        while the last row ends on the other one.

        Half measured, half symmetry, and worth saying which. Every capture of a real
        scrolled popup — the probe's and Fiji's — is of one scrolled to the **top**, so
        an *up* arrow with nothing above it being embossed is measured. The down arrow at
        the far end is the same rule mirrored, and is not.
        """
        rows = self._rows()
        if not rows:
            return False
        band = fiji_menubar.POPUP_SCROLL_BAND
        if down:
            return rows[-1].top() + rows[-1].height() > self.height() - band
        return rows[0].top() < band

    def _windows_origin(self):
        """Where Windows would put this menu, or None to leave Qt's answer standing.

        None rather than a guess whenever the answer would be invented: no parent
        recorded; the parent item having no rect, which is Qt's way of saying this menu
        is not in that parent after all; no screen to measure against; and a computed
        position that falls off the top or left of the monitor.

        That last one used to be reached by anything too tall to mirror, and #24 took the
        height case away from it: the popup is clamped to the monitor before this runs, so
        `submenu_origin`'s third fallback and `dropdown_origin`'s always land on it. What
        is left is a popup **wider** than the monitor, which nothing has measured, so it
        keeps the same answer — Qt's — rather than a guess.

        Deliberately a function of widget state and nothing else — no check that the
        parent is on screen — so it can be asserted without showing a window, which the
        test suite never does. The only caller is `showEvent`, and a menu is only ever
        shown while whatever it hangs off is up.

        **That design is what left this hop unread for seven tickets, and it is read now**
        ([#115](https://github.com/aseeber/PyFiji/issues/115)). The rule was measured
        against Windows and the wiring against the rule; nothing had asked a *shown*
        window where it ended up. `tools/qt_origins.py` does, on 609 popups of this tree
        over seven parks, and every one landed on this function's answer — 441 of them at a
        pixel Qt did not want, which is the half that makes it evidence. The suite still
        shows nothing: the reading is a committed reference (`qt-menu-origins.tsv`) and
        `tests/test_qt_origins.py` re-derives these rules from each row's own state.

        The other 168 are worth knowing about before trusting an arm: they are readings
        where **Qt's answer was the same pixel**, so they are compatible with this method
        doing nothing at all. Both `flip-left` fallbacks are like that horizontally and
        `dropdown_origin`'s third branch is on both axes — see `menu-geometry.md` §6e.
        """
        if self.parent_bar is not None:
            return self._clamped(self._dropdown_origin())
        if self.parent_menu is not None:
            return self._clamped(self._submenu_origin())
        if self.point is not None:
            return self._clamped(self._cursor_origin())
        return None

    def _clamped(self, origin):
        """`origin` unless it leaves the monitor's top-left, where Qt's answer is safer."""
        if origin is None:
            return None
        (x, y), screen = origin
        if x < screen[0] or y < screen[1]:
            return None
        return x, y

    def _target_screen(self):
        """The monitor this menu will land on, as an exclusive (l, t, r, b), or None.

        Its *parent's* monitor, not its own: a menu has no screen of its own until it is
        mapped, and Windows measures both the height clamp and the placement fallbacks
        against the monitor the thing it hangs off is on. Shared by the clamp and the two
        origin rules so they cannot disagree about which screen they meant.
        """
        if self.parent_bar is not None:
            rect = self.parent_bar.actionGeometry(self.menuAction())
            if rect.isEmpty():
                return None
            return self._screen(self.parent_bar.mapToGlobal(rect.topLeft()),
                                self.parent_bar)
        if self.parent_menu is not None:
            return self._screen(self.parent_menu.geometry().topLeft(),
                                self.parent_menu)
        if self.point is not None:
            # The monitor the *point* is on, which is what `TrackPopupMenu` chooses and
            # what both clamps in `cursor_popup_origin` are measured against. The `corner`
            # case pins that: a point 8 px off the monitor's left edge still landed on that
            # monitor's own left edge rather than on a neighbour.
            return self._screen(QPoint(*self.point), self)
        return None

    def _dropdown_origin(self):
        bar = self.parent_bar
        rect = bar.actionGeometry(self.menuAction())
        if rect.isEmpty():
            return None
        top_left = bar.mapToGlobal(rect.topLeft())
        screen = self._target_screen()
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
        # counts is the parent popup's — see `_target_screen`.
        screen = self._target_screen()
        if screen is None:
            return None
        return fiji_menubar.submenu_origin(
            (pg.left(), pg.top(), pg.left() + pg.width(), pg.top() + pg.height()),
            item, (self.width(), self.height()), screen), screen

    def _cursor_origin(self):
        """#72's rule, at the point `popup_at` was given."""
        screen = self._target_screen()
        if screen is None:
            return None
        return fiji_menubar.cursor_popup_origin(
            self.point, (self.width(), self.height()), screen), screen

    @staticmethod
    def _screen(point, widget):
        """The monitor rect `point` lands on, as an exclusive (l, t, r, b), or None."""
        screen = QGuiApplication.screenAt(point) or widget.screen()
        if screen is None:
            return None
        g = screen.geometry()
        return (g.left(), g.top(), g.left() + g.width(), g.top() + g.height())
