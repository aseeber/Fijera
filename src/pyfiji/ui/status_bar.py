"""SCAFFOLDING — the status row, laid out the way Fiji lays it out.

Absolute child geometry rather than a QHBoxLayout, and that is deliberate. Fiji's
is an AWT `Panel` with explicitly-set bounds, and one of those bounds — an 870 px
label inside a 609 px panel — is not expressible as a layout at all. ADR 0005
reproduces Fiji's defects, so the faithful route is also the simpler one: place
each child at its measured position and let the later siblings paint over the
label's overhang, as AWT does.

The 1 px error this replaces is worth recording: the previous QHBoxLayout produced
a 19 px row where ij1's panel is 20 and Fiji's is 26, because the height came from
Qt's sizeHint rather than from a measured constant.

**The label's baseline inside that box is the one thing here Qt is trusted to place,
and it is checked rather than trusted (#18).** Fiji's is a Swing `JLabel`, so its
baseline comes from Java2D's composite `FontMetrics` — 14 in this 18 px box — while
`AlignVCenter` computes it from Qt's, which are 2 px shorter in the ascent and 3 px
shorter in the height. Those two errors cancel, at every box height from 13 to 32 px.
`tests/test_text_vs_java2d.py` asserts PyFiji's ink against Swing's own pixels, so
the day the cancellation stops holding it fails there rather than looking fine.

Two widgets here are Fiji's, not ij1's, and both are chrome-only for now — ADR 0005
wires their behaviour to the command table and the long-operation machinery, and
neither of those exists yet. Tracked in
[#15](https://github.com/aseeber/PyFiji/issues/15).

**Clicking this row throws away the undo buffer, and that is ij1's behaviour rather
than an accident** — `ImageJ.mousePressed` calls `Undo.reset()` (`ImageJ.java:404`)
and the listener is registered on `statusLine` and `progressBar` (`:181, 185`), *not*
on the toolbar and not on the frame, so picking a tool does not do it. It is the one
`Undo.reset()` site that lives in `ui/` rather than in `ij1/`, because it is a widget
event; docs/adr/0010-undo.md is the decision to keep it and `ij1/undo.py` lists the
other three.

The same handler does two more things, both absent and both named here rather than
discovered later: `System.gc()` unless `Prefs.noClickToGC` (`:405-406`), and
`IJ.showStatus(version() + IJ.freeMemory())` (`:407`) — which is the *visible* half,
and the reason anyone clicks here on purpose. It needs a version string and a memory
readout PyFiji does not have; it belongs with the rest of this row's behaviour in
[#15](https://github.com/aseeber/PyFiji/issues/15).
"""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QLineEdit, QProgressBar, QWidget

from pyfiji import fiji_status_bar as fsb
from pyfiji.ij1 import imagej, progress_bar, toolbar
from pyfiji.ij1.undo import Undo
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.painter import QtPainter


class ProgressBar(QWidget):
    """ij1's own progress bar — ij/gui/ProgressBar.java, drawn by the transcription."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.progress = None
        self.setFixedSize(progress_bar.PROGRESS_W, progress_bar.PROGRESS_H)

    def paintEvent(self, _):
        qp = QPainter(self)
        progress_bar.draw_progress_bar(QtPainter(qp), self.progress)


class SearchBar(QLineEdit):
    """Fiji's injected search field (`SearchBarHacker`), chrome only.

    The placeholder text is measured; the font and frame are not — Swing's
    JTextField defaults were never captured, so this is the UI face and Qt's
    default frame, and it is the one part of this row not backed by a measurement.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(fsb.SEARCH_PLACEHOLDER)
        self.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.setGeometry(fsb.SEARCH_X, fsb.SEARCH_Y, fsb.SEARCH_W, fsb.SEARCH_H)


class TaskMonitor(QProgressBar):
    """Fiji's injected task monitor (`TaskMonitorButtonHacker`), chrome only.

    Idle it is an empty progress bar, which is what Fiji's looks like almost all
    of the time — so this is pixel-honest until something is actually running.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextVisible(False)
        self.setRange(0, 100)
        self.setValue(0)
        self.setGeometry(fsb.TASK_X, fsb.TASK_Y, fsb.TASK_W, fsb.TASK_H)


class StatusBar(QWidget):
    """The whole row: ij1's label and progress bar, plus Fiji's two."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(toolbar.TOOLBAR_W, fsb.STATUS_H)

        # Added first so the three right-hand widgets paint over its overhang,
        # which is what AWT's z-order does with Fiji's 870 px label.
        self.label = QLabel("", self)
        self.label.setFont(ij_font(imagej.STATUS_FONT_SIZE))
        self.label.setGeometry(fsb.LABEL_X, fsb.LABEL_Y, fsb.LABEL_W, fsb.LABEL_H)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.pbar = ProgressBar(self)
        self.pbar.move(fsb.PROGRESS_X, fsb.PROGRESS_Y)

        self.search = SearchBar(self)
        self.task = TaskMonitor(self)

        # ImageJ.java:181, 185 — `statusLine.addMouseListener(this)` and
        # `progressBar.addMouseListener(this)`. An event filter rather than a
        # subclass so the two widgets stay exactly what they were; a filter is what
        # `addMouseListener` is, an observer bolted on from outside.
        self.label.installEventFilter(self)
        self.pbar.installEventFilter(self)

    def eventFilter(self, _watched, event):
        """ImageJ.mousePressed, ImageJ.java:403-410 — the undo reset only.

        **Which widgets this covers is the install list above, not a test in here**,
        which is what makes it the same shape as `addMouseListener`: ij1 attaches the
        listener to two of this panel's children and Fiji's injected search field is
        a third that never gets one. A `watched in (...)` guard was here first and a
        mutation showed it could never fire — a filter only receives events for the
        widgets it is installed on — so it was scoping nothing and reading as though
        it were.

        Returns False so the press still reaches the widget. `addMouseListener`
        observes; it does not consume.
        """
        if event.type() == QEvent.MouseButtonPress:
            Undo.reset()                                  # ImageJ.java:404
        return False

    def set_status(self, s):
        self.label.setText("" if s is None else s)
