"""SCAFFOLDING — the toolbar widget.

A pure painting surface: it owns no appearance of its own and forwards everything
to `pyfiji.ij1`. The progress bar moved to `pyfiji.ui.status_bar`, where the rest
of the status row now lives.
"""
from PySide6.QtCore import QRect
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from pyfiji import fiji_toolset
from pyfiji.ij1 import imagej, toolbar
from pyfiji.ui import theme
from pyfiji.ui.painter import QtPainter, text_antialias_on


class Toolbar(QWidget):
    def __init__(self, app_win, toolset=None):
        super().__init__()
        self.app_win = app_win
        # The toolset a teammate sees. ADR 0005 makes Fiji's the target, so it is
        # the default rather than something a caller has to opt into.
        #
        # **It is a seed now and was a constant**
        # ([#615](https://github.com/aseeber/PyFiji/issues/615)): `toolbar.seed_slots`
        # writes it into `ij1`'s own `names[]`/`icons[]`, which `Toolbar.installStartupTools`
        # fills in a running Fiji, and everything below reads those arrays instead. The
        # change is not bookkeeping — `Image ▸ Stacks ▸ Tools ▸ Magic Montage Tools` calls
        # `resetTools` and overwrites all seven slots, and a painter reading a module
        # constant could not show that.
        self.toolset = fiji_toolset.MACRO_TOOLS if toolset is None else toolset
        toolbar.seed_slots(self.toolset)
        # `Toolbar.current` is `static` and initialised to `RECTANGLE` at class load, so ij1
        # gets this for free once per JVM. Here `current` is a property over that module
        # state and a second `MainWindow` in one process would inherit the first's
        # selection, which is the shape #614 found in `Marshal`: a singleton outliving the
        # window it belongs to. A fresh application starts on the rectangle.
        self.current = 0
        self.setFixedSize(toolbar.TOOLBAR_W, toolbar.TOOLBAR_H)
        self.setMouseTracking(True)
        # `Toolbar.java:142` — `instance = this`, in ij1's own constructor, which is what
        # makes `Toolbar.getInstance()` answer at all. `toolbar.repaint_tool` is the one
        # caller `ij1/` has for it; see `toolbar.repaint_listener` for why the far end
        # takes a rectangle rather than this object.
        toolbar.repaint_listener = self.repaint_button

    @property
    def current(self):
        """The selected tool as a **strip index**, over ij1's `Toolbar.current`.

        ij1's field is `static` (`Toolbar.java:260-261` reads it from a static method with
        no instance) and holds an **id**; this property is the one translation, so the id
        space lives in `ij1/toolbar.py` where `MacroInstaller.install:180`'s
        `getToolId()>=CUSTOM1` guard can read it. Every caller here and in `ui/canvas.py`
        speaks indices and keeps doing so.
        """
        return toolbar.tool_index(toolbar.get_tool_id())

    @current.setter
    def current(self, index):
        # `setTool2`'s assignment alone — see `toolbar.set_current`. The guarded
        # `Toolbar.setTool` is not what a click on the strip takes: ij1's own mouse
        # handler reaches `setTool2` through `setTool(toolID(x))`, and the arms `setTool`
        # adds (the `Action Tool` return, the `Spare tool` write) are for callers that
        # name a tool rather than point at one.
        toolbar.set_current(toolbar.tool_id(index))

    def repaint_button(self, x, y, w, h):
        """`Toolbar.repaintTool`'s far end — `toolbar.repaint_listener`.

        A repaint *request* where ij1 paints on the spot, because a `QPainter` on a widget
        is only legal inside `paintEvent`. Qt clips `paintEvent` to the region it schedules,
        so `draw_toolbar` below walks all twenty-one slots and writes this one button's
        pixels — which is what `drawButton(g, tool)` does in ij1.
        """
        self.update(QRect(x, y, w, h))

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
            p = QtPainter(
                qp, color_resolver=theme.toolbar_color_resolver(theme.current_theme()))
            # draw_toolbar sets its own font where ij1 does (the 19 px ">>"); this
            # is the strip's baseline face for anything that does not.
            p.set_font(imagej.UI_FONT_SIZE)
            # Read off the slot arrays every paint rather than cached at construction: a
            # macro set installed by a menu row rewrites all seven, and `repaint_toolbar`
            # is how `MacroInstaller.install:182` asks for the strip back.
            toolbar.draw_toolbar(p, self.current,
                                 macro_tools=toolbar.macro_tool_icons())

    def _status_for(self, t):
        """ij1 has two status sources: the hard-coded strings for the built-ins
        and the tool's own name for a custom slot (Toolbar.showMessage checks
        `names[tool]!=null` first, Toolbar.java:617)."""
        name = toolbar.name_at(t)
        if name is not None:
            return toolbar.macro_tool_status(name)
        if t < len(toolbar.TOOL_STATUS):
            return toolbar.TOOL_STATUS[t]
        return None

    def mousePressEvent(self, e):
        t = toolbar.tool_at(e.position().x())
        if t is None or t == toolbar.MORE_TOOLS_INDEX:
            return
        if t in toolbar.TOOL_ICONS or toolbar.name_at(t) is not None:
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
