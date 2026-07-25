"""SCAFFOLDING — the toolbar widget.

A pure painting surface: it owns no appearance of its own and forwards everything
to `pyfiji.ij1`. The progress bar moved to `pyfiji.ui.status_bar`, where the rest
of the status row now lives.
"""
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from pyfiji import fiji_toolset
from pyfiji.ij1 import imagej, toolbar
from pyfiji.ui.painter import QtPainter, text_antialias_on


class Toolbar(QWidget):
    def __init__(self, app_win, toolset=None):
        super().__init__()
        self.app_win = app_win
        self.current = 0
        # The toolset a teammate sees. ADR 0005 makes Fiji's the target, so it is
        # the default rather than something a caller has to opt into.
        self.toolset = fiji_toolset.MACRO_TOOLS if toolset is None else toolset
        self._icons = fiji_toolset.icons_for_draw_toolbar(self.toolset)
        self.setFixedSize(toolbar.TOOLBAR_W, toolbar.TOOLBAR_H)
        self.setMouseTracking(True)

    def paintEvent(self, _):
        # Toolbar.java:293-294 sets both hints. TEXT_ANTIALIASING is unconditional
        # in ij1; plain ANTIALIASING is toggled per primitive by draw_toolbar
        # through the adapter.
        #
        # The hint ij1 uses here is VALUE_TEXT_ANTIALIAS_ON — *greyscale*, and one
        # of only five sites in ij1 that ask for it rather than for the subpixel
        # LCD_HRGB that Java2.setAntialiasedText installs everywhere else. Qt has
        # no hint for that, so the buffer is how it is reached; see
        # `pyfiji.ui.painter.text_antialias_on`.
        with text_antialias_on(self) as qp:
            qp.setRenderHint(QPainter.TextAntialiasing, True)
            p = QtPainter(qp)
            # draw_toolbar sets its own font where ij1 does (the 19 px ">>"); this
            # is the strip's baseline face for anything that does not.
            p.set_font(imagej.UI_FONT_SIZE)
            toolbar.draw_toolbar(p, self.current, macro_tools=self._icons)

    def _status_for(self, t):
        """ij1 has two status sources: the hard-coded strings for the built-ins
        and the tool's own name for a custom slot (Toolbar.showMessage checks
        `names[tool]!=null` first, Toolbar.java:617)."""
        name = fiji_toolset.name_at(t, self.toolset)
        if name is not None:
            return toolbar.macro_tool_status(name)
        if t < len(toolbar.TOOL_STATUS):
            return toolbar.TOOL_STATUS[t]
        return None

    def mousePressEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is None or t == toolbar.MORE_TOOLS_INDEX:
            return
        if t in toolbar.TOOL_ICONS or t in self.toolset:
            self.current = t
            self.update()
            self.app_win.set_status(self._status_for(t))

    def mouseMoveEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is None:
            return
        s = self._status_for(t)
        if s is not None:
            self.app_win.set_status(s)
