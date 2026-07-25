"""SCAFFOLDING — the main window, standing in for ij.ImageJ.

ij1's is an AWT Frame with a BorderLayout: toolbar in Center, status panel in
South, and the menu bar attached as the frame's **native** menu bar. PyFiji's is
drawn by Qt instead — the one knowing divergence in ADR 0002, accepted because
the toolkits that give a real Win32 menu bar provably cannot set ij1's 15 pt menu
font.
"""
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenuBar, QVBoxLayout, QWidget

from pyfiji import fiji_menubar
from pyfiji.ij1 import imagej, menus
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.menu import Ij1Menu
from pyfiji.ui.menu_style import Ij1MenuStyle
from pyfiji.ui.status_bar import StatusBar
from pyfiji.ui.toolbar import Toolbar

# ADR 0005: the title is the single deliberate divergence from Fiji's window.
# Fiji's reads "(Fiji Is Just) ImageJ"; PyFiji names itself, so that the two stay
# distinguishable in the taskbar while both are installed during a swap.
WINDOW_TITLE = "PyFiji"

# Qt's default QMenuBar item padding is far wider than Win32's — about 34.6 px
# per item. With the correct Arial-at-15-px font (ADR 0003) the default gives a
# bare sizeHint of exactly 609, which is coincidentally ij1's toolbar width and
# therefore exactly at the limit: one Qt style change or a longer menu label and
# the menu bar starts driving the window.
#
# Tightening keeps the **toolbar** determining the window width, which is what ij1
# does (Toolbar.java:163 sets the toolbar's preferred size, and the frame packs
# around it). tests/test_main_window.py guards both the resulting 609 and the fact
# that the menu bar stays under it.
#
# The horizontal 7 px is not a taste: Fiji's menu bar is a native Win32 menu, and
# every one of its items measured exactly its label width plus 14 px — 7 a side.
# See pyfiji.fiji_menubar, which pins the measurement. With that padding and the
# hinting rule in pyfiji.ui.fonts, PyFiji's item widths equal the native bar's
# 37 39 54 69 65 62 67 43 item for item.
#
# Getting there needed both halves. Before #17 the bar totalled 433 against
# native's 436 — but only because too-wide advances were cancelling too-small
# padding; correcting the advances alone would have taken it to 420.
#
# The vertical is asymmetric, 1 px over 2, and every term is derived rather than
# tuned (#19).
#
# 20 px rather than 19, because a native menu bar costs a window the band *plus* a
# border row below it. At 20 PyFiji's toolbar sits at frame-relative y 51, which is
# Fiji's own `Frame.getInsets().top`. See pyfiji.fiji_menubar for all three
# independent confirmations of that 20.
#
# Within it, a styled QMenuBar puts the text cell's top at `padding-top` and the
# baseline at `padding-top + ascent` — exactly the arithmetic
# `AwtMenuItem::DrawSelf` uses, where `y` is the cell top and `TextOut` is TA_TOP so
# the baseline falls at `y + tmAscent`. AWT centres a 17 px cell in the 19 px band,
# giving a cell top of 1, so `padding-top` is 1 and the remainder of the footprint
# is below. With that, PyFiji's label ink lands on the native band's rows exactly,
# every label, both edges.
#
# THE BACKGROUND IS LOAD-BEARING, NOT DECORATION. Without `background-color` on the
# **item**, Qt takes a different paint path and rasterises the same font into 250 ink
# pixels instead of 287, one row short — measured, and it is what made the labels
# look unmatchable at any padding. The bar's own background does not substitute: with
# it alone the labels land at rows 3..12 instead of 4..14. So both rules are needed,
# the item's for the glyphs and the bar's for the 173 px to the right of the last item.
#
# WHICH IS WHY THERE IS A `:selected` RULE. A background on the item applies in every
# state, so without this the highlight under a hovered menu is painted over with the
# band colour and there is no feedback at all — measured, not feared.
#
# #20 replaced `palette(...)` here with the measured pair. Qt's palette highlight is
# (0,103,192); `AwtMenuItem::DrawSelf` reads `COLOR_HIGHLIGHT`, which is (0,120,215) on
# the target desktop. See pyfiji.fiji_menubar for why that is pinned rather than read
# from `GetSysColor` at run time even though a user can theme it.
#
# THE BORDER ROW IS THE ITEM'S MARGIN, NOT ITS PADDING. The item's background covers
# every row inside its border box, so keeping the footprint's 20th row as padding
# stretched the highlight over it — and the native highlight stops at the band: measured
# across all 19 band rows at both edges of a selected item, with the border row below
# staying the band colour. Margin is outside the background, so the item paints 19 rows
# and the bar's own background shows through for the 20th. Identical to before while
# resting, since both rows are the same colour then, and correct while selected.
#
# `padding-bottom` on `QMenuBar` does not work for this: it is not added to the bar's
# height, so the row simply vanished and the footprint became 19.
#
# ADR 0002 recorded 723 px for the untightened case; that was measured with the
# 15-*point* font the bake-off used, before ADR 0003 established pixel sizing.
_PAD_TOP = fiji_menubar.LABEL_CELL_TOP_Y                    # 1
_PAD_BOTTOM = (fiji_menubar.BAND_HEIGHT                     # 1
               - fiji_menubar.LABEL_CELL_H - _PAD_TOP)
_PAD_X = fiji_menubar.ITEM_PADDING_X // 2                   # 7
_BAND = f"rgb{fiji_menubar.BAND_BACKGROUND}"

MENUBAR_STYLESHEET = (
    f"QMenuBar {{ padding: 0px; margin: 0px; spacing: 0px;"
    f" background-color: {_BAND}; }}"
    f"QMenuBar::item {{ padding: {_PAD_TOP}px {_PAD_X}px {_PAD_BOTTOM}px {_PAD_X}px;"
    f" margin: 0px 0px {fiji_menubar.BORDER_HEIGHT}px 0px;"
    f" background-color: {_BAND}; }}"
    f"QMenuBar::item:selected {{ background-color: rgb{fiji_menubar.HIGHLIGHT};"
    f" color: rgb{fiji_menubar.HIGHLIGHT_TEXT}; }}"
)

# THE DROP-DOWNS MUST NOT BE STYLED BY A STYLESHEET AT ALL — not even for their
# background. Any rule matching `QMenu`, however narrow, makes Qt paint menu *items*
# itself and silently stop calling the style's `drawControl`, while still calling its
# `sizeFromContents`. That failure mode is nasty precisely because it half-works: the
# item heights come out at the measured 26 and 9, the separator looks etched because
# `QCommonStyle` draws an etched one too, and only the label's position gives it away
# — 4 px right and 1 px low, which reads as a font bug rather than as a style that is
# never consulted.
#
# So MainWindow's own background is scoped to MainWindow instead of cascading. The
# toolbar and status bar paint their own (`pyfiji.ij1.toolbar`, `progress_bar`), so the
# cascade was only ever reaching places that did not need it — and one that must not
# have it, since ij1's (237,237,237) is not a popup's (240,240,240).
WINDOW_STYLESHEET = f"MainWindow {{ background-color: rgb{imagej.BACKGROUND}; }}"


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(WINDOW_TITLE)
        self.setStyleSheet(WINDOW_STYLESHEET)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.menubar = QMenuBar()
        self.menu_font = ij_font(menus.menu_font_size())
        self.menubar.setFont(self.menu_font)
        self.menubar.setStyleSheet(MENUBAR_STYLESHEET)
        # Held on the instance because `setStyle` does not take ownership: let this go
        # out of scope and the popups revert mid-session.
        self.menu_style = Ij1MenuStyle()
        self._build_menus()
        v.addWidget(self.menubar)

        self.toolbar = Toolbar(self)
        v.addWidget(self.toolbar)

        # Absolute geometry, measured from Fiji — see pyfiji.fiji_status_bar. The
        # status font is ImageJ.java:179's 13 px, applied inside StatusBar; no
        # fudge, since the earlier `- 2` only compensated for point sizing making
        # everything 4/3 too large.
        self.status_bar = StatusBar()
        v.addWidget(self.status_bar)
        self.pbar = self.status_bar.pbar
        self.status = self.status_bar.label

        self.setFixedSize(self.sizeHint())
        self.image_windows = []

    def _build_menus(self):
        for name, items in menus.MENUS:
            # Ij1Menu rather than addMenu(str) here too: a top-level drop-down has to
            # know its *bar*, because Windows hangs it off the bar item's 19 px band
            # where Qt measures the 20 px footprint — and shifts it sideways by the
            # item's width when it fits neither below nor above. See pyfiji.ui.menu.
            m = Ij1Menu(name, self, parent_bar=self.menubar)
            self.menubar.addMenu(m)
            m.setFont(self.menu_font)
            m.setStyle(self.menu_style)
            for label in items:
                if label == "-":
                    m.addSeparator()
                elif label.endswith(">"):
                    # Ij1Menu rather than addMenu(str): a submenu has to know the menu
                    # it hangs off, because Windows places it against that menu's *item*
                    # and Qt's own answer is a pixel out horizontally and much further
                    # out when the submenu will not fit below. See pyfiji.ui.menu.
                    sub = Ij1Menu(label[:-1], self, parent_menu=m)
                    m.addMenu(sub)
                    sub.setFont(self.menu_font)
                    sub.setStyle(self.menu_style)
                    for si in menus.SUBMENU_ITEMS.get(label, ["(contents)"]):
                        sub.addAction(si)
                else:
                    txt, _, sc = label.rpartition(" ^")
                    if not txt:
                        m.addAction(QAction(label, self))
                        continue
                    # "^^X" in the table means Ctrl+Shift+X
                    shift = sc.startswith("^")
                    key = sc.lstrip("^")
                    # The accelerator's *text* is AWT's, not Qt's. Qt appends
                    # `QKeySequence::toString(NativeText)` only when the text carries no
                    # tab of its own, so writing the tab here displaces it — and
                    # NativeText is per-OS, which ADR 0001 forbids. The QAction keeps
                    # the real sequence, so key handling is untouched. See
                    # `fiji_menubar.accelerator_text`.
                    act = QAction(
                        f"{txt}\t{fiji_menubar.accelerator_text(key, shift)}", self)
                    act.setShortcut(QKeySequence(
                        ("Ctrl+Shift+" if shift else "Ctrl+") + key))
                    m.addAction(act)

    def set_status(self, s):
        self.status_bar.set_status(s)

    def open_image(self, img16, name):
        from pyfiji.ui.image_window import ImageWindow
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        w.show()
        return w
