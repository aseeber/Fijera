"""SCAFFOLDING — the main window, standing in for ij.ImageJ.

ij1's is an AWT Frame with a BorderLayout: toolbar in Center, status panel in
South, and the menu bar attached as the frame's **native** menu bar. PyFiji's is
drawn by Qt instead — the one knowing divergence in ADR 0002, accepted because
the toolkits that give a real Win32 menu bar provably cannot set ij1's 15 pt menu
font.
"""
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenuBar, QVBoxLayout, QWidget

from pyfiji.ij1 import imagej, menus
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.status_bar import StatusBar
from pyfiji.ui.toolbar import Toolbar

# ADR 0005: the title is the single deliberate divergence from Fiji's window.
# Fiji's reads "(Fiji Is Just) ImageJ"; PyFiji names itself, so that the two stay
# distinguishable in the taskbar while both are installed during a swap.
WINDOW_TITLE = "PyFiji"

# Qt's default QMenuBar item padding is far wider than Win32's — about 34.6 px
# per item against a tightened 12.6. With the correct Arial-at-15-px font
# (ADR 0003) the default padding gives a bare sizeHint of exactly 609, which is
# coincidentally ij1's toolbar width and therefore exactly at the limit: one Qt
# style change or a longer menu label and the menu bar starts driving the window.
#
# Tightening brings it to 433 px so the **toolbar** always determines the window
# width, which is what ij1 does (Toolbar.java:163 sets the toolbar's preferred
# size, and the frame packs around it). tests/test_main_window.py guards both the
# resulting 609 and the fact that the menu bar stays under it.
#
# ADR 0002 recorded 723 px for the untightened case; that was measured with the
# 15-*point* font the bake-off used, before ADR 0003 established pixel sizing.
MENUBAR_STYLESHEET = (
    "QMenuBar { padding: 0px; margin: 0px; spacing: 0px; }"
    "QMenuBar::item { padding: 2px 6px; margin: 0px; }"
)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(WINDOW_TITLE)
        self.setStyleSheet(f"background-color: rgb{imagej.BACKGROUND};")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.menubar = QMenuBar()
        self.menu_font = ij_font(menus.menu_font_size())
        self.menubar.setFont(self.menu_font)
        self.menubar.setStyleSheet(MENUBAR_STYLESHEET)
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
            m = self.menubar.addMenu(name)
            m.setFont(self.menu_font)
            for label in items:
                if label == "-":
                    m.addSeparator()
                elif label.endswith(">"):
                    sub = m.addMenu(label[:-1])
                    sub.setFont(self.menu_font)
                    for si in menus.SUBMENU_ITEMS.get(label, ["(contents)"]):
                        sub.addAction(si)
                else:
                    txt, _, sc = label.rpartition(" ^")
                    act = QAction(txt or label, self)
                    if txt:      # "^^X" in the table means Ctrl+Shift+X
                        mods = "Ctrl+Shift+" if sc.startswith("^") else "Ctrl+"
                        act.setShortcut(QKeySequence(mods + sc.lstrip("^")))
                    m.addAction(act)

    def set_status(self, s):
        self.status_bar.set_status(s)

    def open_image(self, img16, name):
        from pyfiji.ui.image_window import ImageWindow
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        w.show()
        return w
