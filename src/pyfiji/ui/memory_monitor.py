"""SCAFFOLDING — the Memory window, Qt over `ij1/memory_monitor.py`.

Scaffolding rather than measured, in `ui/line_width_adjuster.py`'s sense: everything that
decides *content* is transcribed and lives next door — the ring buffer, the ceiling rule, the
polyline, the two format strings and the off-screen raster they are drawn into. What is here
is a frame holding a canvas, a timer, and the blit at the end of `PlotCanvas.paint`.

**This window's pixels are the first in the `PlugInFrame` family that a test can grade**, and
the reason is where `Graphics2D` went. `LineWidthAdjuster`'s window is three AWT widgets laid
out by a `GridBagLayout` and nothing has captured what that comes out as; this one draws its
whole content itself, into a `raster_painter.RasterPainter` that `ij1/memory_monitor.py` owns.
So the canvas below has no appearance of its own at all — `paintEvent` is one `drawImage` of
somebody else's array — and every pixel question about this row is answerable without Qt.

THE TIMER, WHICH IS THE ROW'S ONE DIVERGENCE OF MECHANISM
=========================================================
`MemoryMonitor.java:63-69` is a `while (!done)` loop on the thread `Executer` handed the
click. [#646](https://github.com/aseeber/PyFiji/issues/646) ruled it a repeating timer on the
GUI thread at ij1's own 50 ms; `memory_monitor.LOOP_DIVERGENCE` is the declaration and ADR
0009 is the rule it is taken under.

**It is a `QTimer` and not ADR 0009's `threading.Thread`, and the choice is about what the
loop does rather than about where ij1 put it.** `ui/line_width_adjuster`'s worker exists
because ij1's own stated reason for it is *"potentially time-consuming processing"* — a slider
dragged across 300 values. This loop's body is a 250-point polyline into a 90x250 array and a
`QWidget.update()`; run on a worker it would need a cross-thread signal per frame, twenty
times a second, to do work Qt would then have to marshal back. ADR 0009 decision 4 puts the
hop at the `ui/` boundary; a timer on the GUI thread is that boundary with no hop at all.

**The timer starts in `showEvent` and not in the constructor**, which is ij1's own order:
`show()` is `:54` and the loop is `:63`. In this port `show()` belongs to
`ui/main_window._build_plug_in_frame` and runs after the factory returns, so the constructor
is the wrong side of it. `ui/command_finder.CommandFinderWindow` registers from `showEvent`
for the same reason, and the arrangement has a second payoff `conftest` cares about: a window
the suite builds and never shows never ticks.

WHAT IS NOT HERE
================
* **`show()`** (`:54`) — `ui/main_window._build_plug_in_frame`'s, as for every `PlugInFrame`.
* **The three listener installs** (`:55-60`) — `ij1/memory_monitor.py`'s *WHAT IS NOT
  TRANSCRIBED* names all three, and the mouse one is R1's `System.gc` entry.
* **`PlotCanvas.update(Graphics)`** (`:122-124`) — AWT's flicker fix, overriding `update` so
  it does not clear before `paint`. Qt's `paintEvent` never clears, so there is nothing to
  suppress and `paintEvent` below is `:126-128` alone.
"""
import shiboken6
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QVBoxLayout, QWidget

from pyfiji.ij1 import gui, memory_monitor, prefs
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame


class PlotCanvas(QWidget):
    """`PlotCanvas`, MemoryMonitor.java:120-130 — ij1's own inner class, and it is four
    lines of which two are the method signature.

        public void paint(Graphics g) {
            g.drawImage(image, 0, 0, null);
        }

    A `QWidget` rather than a `QLabel` holding a pixmap, because `java.awt.Canvas` is a
    component with a `paint` and nothing else and the drawn thing is already a buffer.
    """

    def __init__(self, monitor, parent=None):
        super().__init__(parent)
        #: The `ij1/memory_monitor.MemoryMonitor` whose `RasterPainter` this blits. Held
        #: rather than handed the array, because `update_plot` reuses the same buffer every
        #: frame and a canvas holding the array would still be right — the reference is kept
        #: to the object so that the ownership reads the way ij1's does, where `image` is the
        #: outer class's field and the inner class reads it (`:17`, `:127`).
        self.monitor = monitor

    def paintEvent(self, event):
        """`paint(Graphics)`, MemoryMonitor.java:126-128.

        `Format_RGB32` and not `Format_ARGB32`: `RasterPainter._fill` writes an opaque alpha
        into every pixel it touches, and the pixels it has not touched are zero — which under
        `ARGB32` would be transparent black and under `RGB32` is the black the plot's own
        background is. The constructor fills white at `:51-52` before anything else, so no
        untouched pixel survives the first frame either way; the format is the one that makes
        the *first* paint, before any tick, show ij1's white rather than nothing.

        **The `QImage` wraps the array and does not copy it** — `ui/canvas.py:140` and
        `ui/color_picker.py:93` are the two precedents — so the next tick's drawing is
        visible without a second blit, which is what `ic.repaint()` at `:66` relies on.
        """
        if not shiboken6.isValid(self):
            return
        buffer = self.monitor.g.buffer
        image = QImage(buffer.data, memory_monitor.WIDTH, memory_monitor.HEIGHT,
                       4 * memory_monitor.WIDTH, QImage.Format_RGB32)
        painter = QPainter(self)
        painter.drawImage(0, 0, image)                     # :127
        painter.end()


class MemoryMonitorWindow(PlugInFrame):
    """`Plugins ▸ Utilities ▸ Monitor Memory...`, and the third window built on
    `ui/plug_in_frame.PlugInFrame`.

    `MemoryMonitor.java:28-70` is the constructor this is the second half of;
    `ij1.memory_monitor.MemoryMonitor.run` is the first half and the door a click opens.
    """

    def __init__(self, parent=None):
        super().__init__(memory_monitor.WINDOW_TITLE, parent)      # :29

        WindowManager.add_window(self)                             # :35

        #: `:17-26`, `:48-53` and `:61` — the fields, the off-screen image with its
        #: `Graphics2D`, and the ring buffer. One object where ij1 has none, because ij1's
        #: are fields of the frame and ADR 0009 keeps the arithmetic out of `ui/`.
        self.monitor = memory_monitor.MemoryMonitor()

        layout = QVBoxLayout(self)                                 # :37, BorderLayout
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.canvas = PlotCanvas(self.monitor, self)               # :38
        self.canvas.setFixedSize(memory_monitor.WIDTH,
                                 memory_monitor.HEIGHT)            # :39
        layout.addWidget(self.canvas)                              # :40, add(ic)

        # `:41`'s `setResizable(false)` and `:42`'s `pack()` are **swapped** here, and the
        # swap is Qt's grammar rather than a reordering of ij1's effect: `setFixedSize` needs
        # a size to fix and `adjustSize` is what computes one, where AWT's `setResizable` is
        # a flag the subsequent `pack` reads. `ui/line_width_adjuster` makes the same pair in
        # the same order for the same reason, and there ij1's own order already agrees.
        self.adjustSize()                                          # :42, pack()
        self.setFixedSize(self.size())                             # :41, setResizable(false)

        loc = prefs.get_location(memory_monitor.LOC_KEY)           # :43
        if loc is not None:                                        # :44
            self.move(*loc)                                        # :45
        else:
            self._center()                                         # :47

        # `:54`'s `show()` is `ui/main_window._build_plug_in_frame`'s; `:55-60`'s three
        # listener installs are named absences in `ij1/memory_monitor.py`.

        #: `:63-69`, the loop. Built here and **started in `showEvent`**, which is ij1's
        #: order: `show()` is `:54`. See the module docstring.
        self._timer = QTimer(self)
        self._timer.setInterval(memory_monitor.LOOP_WAIT_MS)       # :67, IJ.wait(50)
        self._timer.timeout.connect(self._tick)

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, MemoryMonitor.java:47.

        `ui/line_width_adjuster.LineWidthAdjusterWindow._center` statement for statement, and
        shared by name rather than by copy would need a mixin for two methods; the duplicate
        is declared instead, as `ui/paste_controller.py`'s third copy already is.

        **This is the arithmetic the committed cell is made of.** `command-effects.tsv:394`
        records `.memory.loc=1152,318`, and that pair is `gui.center` applied to AWT's frame
        size on ADR 0001's desktop: `(2560-256)//2 = 1152` and `(1392-120)//4 = 318`, where
        2560x1392 is `QScreen.availableGeometry()` and `QGraphicsConfiguration` both (see
        `gui.screen_bounds`) and 256x120 is 250x90 plus a non-resizable Win32 frame. So the
        cell's *value* is derivable without a screen, and what this port's own window writes
        there instead is its own Qt frame size through the same two divisions —
        `tests/test_memory_monitor.py` grades both halves.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- the loop, :63-69 --------------------------------------------------
    def showEvent(self, event):
        """`show()` at `:54` and the loop at `:63`, in that order.

        Qt sends `showEvent` from `show()`, so starting here puts the first tick exactly where
        ij1 puts it: after the window is up. `isActive()` guards a second `show` — a window
        re-shown after `close()` must not run two timers.
        """
        if not shiboken6.isValid(self):
            return
        if shiboken6.isValid(self._timer) and not self._timer.isActive():
            self._timer.start()                                    # :63
        super().showEvent(event)

    def _tick(self):
        """One pass of `:64-66`, then `:68`.

        `memory_monitor.MemoryMonitor.tick` is `updatePlot(); addText(); frames++`; the
        `ic.repaint()` between them is a widget's and is here. `:67`'s `IJ.wait(50)` is the
        timer's interval — `memory_monitor.MemoryMonitor.wait` is the statement, kept next
        door for the reader and for `IJ.waits`.

        **`update()` and not `repaint()`**, which is AWT's distinction in the other direction:
        `java.awt.Component.repaint()` *posts* a paint event and Qt's `repaint()` paints
        synchronously, so `update()` is the one with ij1's semantics. A synchronous repaint
        twenty times a second would also re-enter the event loop from a timer slot.
        """
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.canvas):
            if hasattr(self, "_timer") and shiboken6.isValid(self._timer):
                self._timer.stop()
            return
        if self.monitor.done:                                      # :63, while (!done)
            if shiboken6.isValid(self._timer):
                self._timer.stop()
            return
        self.monitor.tick()                                        # :64-65, :68
        self.canvas.update()                                       # :66, ic.repaint()

    def closeEvent(self, event):
        """Stop the 50 ms timer whenever the window closes via Qt/OS close events."""
        self.monitor.done = True
        if hasattr(self, "_timer") and shiboken6.isValid(self._timer):
            self._timer.stop()
        super().closeEvent(event)

    # -- PlugInFrame.close's override, :113-118 ----------------------------
    def close(self):
        """`close()`, MemoryMonitor.java:113-118 — ij1's own override.

            super.close();
            instance = null;
            Prefs.saveLocation(LOC_KEY, getLocation());
            done = true;

        Four statements in ij1's order. `super.close()` is `ui/plug_in_frame.PlugInFrame
        .close` — hide, then `WindowManager.removeWindow` — and `memory_monitor.closed()` is
        the static; `done = true` is the object's, so the window sets it on its monitor, which
        is `ij1/line_width_adjuster.closed()`'s division exactly.

        **`getLocation()` is read after `dispose()` and that is ij1's order, not an
        oversight.** An AWT frame keeps its bounds across a dispose and a Qt widget keeps them
        across a hide, so both read the position the window had. Transcribed in place rather
        than hoisted above `super.close()`, because hoisting it would be a repair of a
        sequence that is not broken.

        **`self.pos()` is the frame's top-left including decorations**, which is what
        `java.awt.Window.getLocation()` answers and what `_center` above sets. The two have to
        agree or a window would walk up and left by its own title bar on every close-and-open
        cycle.

        The timer is stopped after `done`, which is `:63`'s loop condition being read one last
        time: ij1's thread falls out of the `while` and this one stops being fired.
        """
        super().close()                                            # :114
        memory_monitor.closed()                                    # :115
        position = self.pos()
        prefs.save_location(memory_monitor.LOC_KEY,
                            (position.x(), position.y()))          # :116
        self.monitor.done = True                                   # :117
        if hasattr(self, "_timer") and shiboken6.isValid(self._timer):
            self._timer.stop()
