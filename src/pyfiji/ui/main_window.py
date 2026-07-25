"""SCAFFOLDING — the main window, standing in for ij.ImageJ.

ij1's is an AWT Frame with a BorderLayout: toolbar in Center, status panel in
South, and the menu bar attached as the frame's **native** menu bar. PyFiji's is
drawn by Qt instead — the one knowing divergence in ADR 0002, accepted because
the toolkits that give a real Win32 menu bar provably cannot set ij1's 15 pt menu
font.
"""
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenuBar, QVBoxLayout,
                               QWidget)

from pyfiji.ij1 import fonts, imagej, menus
from pyfiji.ui.toolbar import ProgressBar, Toolbar

# Qt's default QMenuBar item padding is wider than Win32's and pushes the main
# window to 723 px against ij1's 609. Tightening it brings the client width to
# exactly 609 — probed, not assumed, and the probe is preserved at
# prototypes/toolkit-bakeoff/probe_menufont.py with its result in
# shots/menufont-probe-qt.json. This stylesheet IS the fidelity fix; changing it
# changes the window's width, and tests/test_main_window.py guards the number.
MENUBAR_STYLESHEET = (
    "QMenuBar { padding: 0px; margin: 0px; spacing: 0px; }"
    "QMenuBar::item { padding: 2px 6px; margin: 0px; }"
)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ImageJ")
        self.setStyleSheet(f"background-color: rgb{imagej.BACKGROUND};")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.menubar = QMenuBar()
        self.menubar.setFont(QFont(fonts.MENU_FONT_FAMILY, menus.MENU_FONT_SIZE))
        self.menubar.setStyleSheet(MENUBAR_STYLESHEET)
        self._build_menus()
        v.addWidget(self.menubar)

        self.toolbar = Toolbar(self)
        v.addWidget(self.toolbar)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.status = QLabel("")
        self.status.setFont(QFont(fonts.UI_FONT_FAMILY,
                                  imagej.STATUS_FONT_SIZE - 2))
        row.addWidget(self.status, 1)
        self.pbar = ProgressBar()
        row.addWidget(self.pbar)
        v.addLayout(row)

        self.setFixedSize(self.sizeHint())
        self.image_windows = []

    def _build_menus(self):
        for name, items in menus.MENUS:
            m = self.menubar.addMenu(name)
            m.setFont(QFont(fonts.MENU_FONT_FAMILY, menus.MENU_FONT_SIZE))
            for label in items:
                if label == "-":
                    m.addSeparator()
                elif label.endswith(">"):
                    sub = m.addMenu(label[:-1])
                    sub.setFont(QFont(fonts.MENU_FONT_FAMILY,
                                      menus.MENU_FONT_SIZE))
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
        self.status.setText(s)

    def open_image(self, img16, name):
        from pyfiji.ui.image_window import ImageWindow
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        w.show()
        return w
