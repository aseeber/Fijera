"""SCAFFOLDING — the toolbar and progress-bar widgets.

Both are pure painting surfaces: they own no appearance of their own and forward
everything to `pyfiji.ij1`.
"""
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from pyfiji.ij1 import imagej, progress_bar, toolbar
from pyfiji.ui.painter import QtPainter


class Toolbar(QWidget):
    def __init__(self, app_win):
        super().__init__()
        self.app_win = app_win
        self.current = 0
        self.setFixedSize(toolbar.TOOLBAR_W, toolbar.TOOLBAR_H)
        self.setMouseTracking(True)

    def paintEvent(self, _):
        qp = QPainter(self)
        # Toolbar.java:293-294 sets both hints. TEXT_ANTIALIASING is
        # unconditional in ij1; plain ANTIALIASING is toggled per primitive by
        # draw_toolbar through the adapter.
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        p = QtPainter(qp)
        # draw_toolbar sets its own font where ij1 does (the 19 px ">>"); this is
        # the strip's baseline face for anything that does not.
        p.set_font(imagej.UI_FONT_SIZE)
        toolbar.draw_toolbar(p, self.current)

    def mousePressEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is not None and t in toolbar.TOOL_ICONS:
            self.current = t
            self.update()
            self.app_win.set_status(toolbar.TOOL_STATUS[t])

    def mouseMoveEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is not None and t < len(toolbar.TOOL_NAMES):
            self.app_win.set_status(toolbar.TOOL_STATUS[t])


class ProgressBar(QWidget):
    def __init__(self):
        super().__init__()
        self.progress = None
        self.setFixedSize(progress_bar.PROGRESS_W, progress_bar.PROGRESS_H)

    def paintEvent(self, _):
        qp = QPainter(self)
        progress_bar.draw_progress_bar(QtPainter(qp), self.progress)
