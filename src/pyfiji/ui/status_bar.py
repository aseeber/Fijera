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

**Fiji's two widgets are no longer chrome-only, and one of them was already right**
(#15, ADR 0013). The search field works: it carries its own measured look, clears its
prompt on focus as Fiji's does, and opens ij1's `CommandFinder` rather than SciJava's
Quick Search dialog. The task monitor does **nothing, on purpose** — see `TaskMonitor`.

**Clicking this row throws away the undo buffer, and that is ij1's behaviour rather
than an accident** — `ImageJ.mousePressed` calls `Undo.reset()` (`ImageJ.java:404`)
and the listener is registered on `statusLine` and `progressBar` (`:181, 185`), *not*
on the toolbar and not on the frame, so picking a tool does not do it. It is the one
`Undo.reset()` site that lives in `ui/` rather than in `ij1/`, because it is a widget
event; docs/adr/0010-undo.md is the decision to keep it and `ij1/undo.py` lists the
other three.

The same handler shows the version and memory readout (`:407`), which is the
*visible* half and the reason anyone clicks here on purpose. That is built now —
`imagej.click_status()` — and its absence used to be tracked in #15. The third thing
the handler does, `System.gc()` unless `Prefs.noClickToGC` (`:405-406`), is still
absent and deliberately so; `imagej.click_status` says why.
"""
import shiboken6
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import QLabel, QLineEdit, QProgressBar, QWidget

from pyfiji import fiji_status_bar as fsb
from pyfiji.ij1 import imagej, progress_bar, toolbar
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.undo import Undo
from pyfiji.ui import theme
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.painter import QtPainter


class ProgressBar(QWidget):
    """ij1's own progress bar — ij/gui/ProgressBar.java, drawn by the transcription."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.progress = None
        self.setFixedSize(progress_bar.PROGRESS_W, progress_bar.PROGRESS_H)
        self.setAccessibleName("Progress")

    def paintEvent(self, _):
        qp = QPainter(self)
        resolver = theme.progress_bar_color_resolver(theme.current_theme())
        progress_bar.draw_progress_bar(
            QtPainter(qp, color_resolver=resolver), self.progress)


class SearchBar(QLineEdit):
    """Fiji's injected search field (`SearchBarHacker`), working, with its own look.

    Every value here is measured — `pyfiji.fiji_status_bar` holds the dump — and two
    of them are mechanisms rather than colours:

    **The prompt is real text, not a placeholder.** Fiji's `getText()` returns
    `"Click here to search"` with the foreground set to grey and the field editable,
    so the string is content in the document. Qt's `setPlaceholderText` would look
    identical at rest and behave differently the moment there is a caret — it never
    becomes content, so it cannot be selected, and it reappears while the field still
    has focus. The focus handlers below are `SwingSearchBar$2`'s job, which is one of
    the four `FocusListener`s the measurement found on the field.

    **The face is Segoe UI, not ij1's.** FlatLaf themes Fiji's Swing surfaces, so
    this widget is set in a different font from the status label 447 px to its left.
    Transcribed rather than harmonised, per ADR 0005.

    **What opens the results is a divergence and it is ADR 0013's.** Fiji opens a
    SciJava `JDialog`; this emits `search_requested` and `ui/main_window` opens ij1's
    `CommandFinder`.

    Unmeasured, and so not claimed: whether Fiji opens its dialog on *focus* or on
    the first keystroke. `tools/searchbar.js` set the text programmatically, which
    does both at once, so the two cannot be separated from that run. Opening on a
    non-empty query is the choice here because it is the one that cannot surprise —
    a click that opens an 800 px window would be hard to miss if it were wrong.
    """

    search_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(ij_font(fsb.SEARCH_FONT_SIZE, fsb.SEARCH_FONT_FAMILIES))
        self.setAccessibleName("Search commands")
        self.setGeometry(fsb.SEARCH_X, fsb.SEARCH_Y, fsb.SEARCH_W, fsb.SEARCH_H)
        top, left, bottom, right = fsb.SEARCH_BORDER_INSETS
        self.setTextMargins(left, top, right, bottom)
        self._showing_prompt = False
        self.apply_theme(theme.current_theme())
        self._show_prompt()
        self.textEdited.connect(self._on_edited)

    def apply_theme(self, spec):
        """Repaint the field for `spec`: its fill, its selection and its current text."""
        palette = self.palette()
        palette.setColor(QPalette.Base, QColor(*spec.search_bg))
        palette.setColor(QPalette.Highlight, QColor(*spec.search_selection_bg))
        palette.setColor(QPalette.HighlightedText,
                         QColor(*spec.menubar_highlight_text))
        palette.setColor(QPalette.Text, QColor(*(
            spec.search_prompt_fg if self._showing_prompt else spec.search_text_fg)))
        self.setPalette(palette)

    def _show_prompt(self):
        """The greyed prompt, as content. Sets `_showing_prompt` first.

        Order matters: `setText` fires `textChanged`, and a handler that reads the
        flag has to see the new value. `textEdited` rather than `textChanged` is
        connected below for the same reason — it fires only for *user* edits, so
        programmatic prompt writes cannot be mistaken for a query.
        """
        self._showing_prompt = True
        self.setText(fsb.SEARCH_PLACEHOLDER)
        self._set_fg(theme.current_theme().search_prompt_fg)

    def _set_fg(self, rgb):
        palette = self.palette()
        palette.setColor(QPalette.Text, QColor(*rgb))
        self.setPalette(palette)

    def showing_prompt(self):
        """True while the field holds the prompt rather than a query."""
        return self._showing_prompt

    def focusInEvent(self, event):
        """`SwingSearchBar$2`'s focus-gained half — the prompt is cleared."""
        if self._showing_prompt:
            self._showing_prompt = False
            self.clear()
            self._set_fg(theme.current_theme().search_text_fg)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        """The focus-lost half — an empty field goes back to showing the prompt."""
        super().focusOutEvent(event)
        if not self.text():
            self._show_prompt()

    def _on_edited(self, text):
        if not self._showing_prompt and text:
            self.search_requested.emit(text)


class TaskMonitor(QProgressBar):
    """Fiji's injected task monitor (`TaskMonitorButtonHacker`) — inert, and correct.

    **This widget does nothing, and doing nothing is the transcription.** Measured
    against the running Fiji (`tools/taskmonitor.js`): through 6.1 seconds of a real
    ij1 stack filter, ij1's own 120×20 bar ran `showBar=true` with its `slowX`
    climbing 0.0042 → 0.9875 in per-slice steps, while this widget's `getValue()`
    stayed **0** and `isIndeterminate()` stayed **false** across all 55 samples, and
    the Tasks window's table stayed at **0 rows**.

    So an ij1 command is not a task in Fiji's sense. Fiji's monitor tracks SciJava
    `Task`s and legacy commands never create one — which means it is inert for every
    operation PyFiji has or plans, and an empty bar is what a teammate sees in Fiji
    while a conversion runs. Wiring this to `executer.do_command`'s thread would
    make PyFiji *differ* from the target on the one operation both can do.

    ADR 0013 is the decision. `tests/test_search_and_tasks.py` pins the value at 0
    across a command run, so if someone later gives this widget a job the test says
    what that costs rather than letting it pass as an improvement.

    Not reproduced: the click. Fiji's opens a 216×304 `Tasks` JFrame over a 2-column
    `JTable`, which is SciJava's Swing UI and out of scope by the same boundary that
    sent the search field to ij1's finder.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextVisible(False)
        self.setAccessibleName("Background tasks")
        self.setRange(0, 100)
        self.setValue(0)
        self.apply_theme(theme.current_theme())
        self.setGeometry(fsb.TASK_X, fsb.TASK_Y, fsb.TASK_W, fsb.TASK_H)

    def apply_theme(self, spec):
        palette = self.palette()
        palette.setColor(QPalette.Highlight, QColor(*spec.task_fg))
        palette.setColor(QPalette.Base, QColor(*spec.task_bg))
        self.setPalette(palette)


class StatusBar(QWidget):
    """The whole row: ij1's label and progress bar, plus Fiji's two."""

    search_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(toolbar.TOOLBAR_W, fsb.STATUS_H)
        self.setAccessibleName("Status bar")

        # Added first so the three right-hand widgets paint over its overhang,
        # which is what AWT's z-order does with Fiji's 870 px label.
        self.label = QLabel("", self)
        self.label.setFont(ij_font(imagej.STATUS_FONT_SIZE))
        self.label.setGeometry(fsb.LABEL_X, fsb.LABEL_Y, fsb.LABEL_W, fsb.LABEL_H)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.pbar = ProgressBar(self)
        self.pbar.move(fsb.PROGRESS_X, fsb.PROGRESS_Y)

        self.search = SearchBar(self)
        self.search.search_requested.connect(self.search_requested)
        self.task = TaskMonitor(self)

        # ImageJ.java:181, 185 — `statusLine.addMouseListener(this)` and
        # `progressBar.addMouseListener(this)`. An event filter rather than a
        # subclass so the two widgets stay exactly what they were; a filter is what
        # `addMouseListener` is, an observer bolted on from outside.
        self.label.installEventFilter(self)
        self.pbar.installEventFilter(self)
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_theme())

    def apply_theme(self, spec):
        """Dress the row for `spec`."""
        if not shiboken6.isValid(self):
            return
        palette = self.label.palette()
        palette.setColor(QPalette.WindowText, QColor(*spec.status_text))
        self.label.setPalette(palette)
        self.search.apply_theme(spec)
        self.task.apply_theme(spec)
        self.pbar.update()

    def eventFilter(self, _watched, event):
        """ImageJ.mousePressed, ImageJ.java:403-410.

        **Which widgets this covers is the install list above, not a test in here**,
        which is what makes it the same shape as `addMouseListener`: ij1 attaches the
        listener to two of this panel's children and Fiji's injected search field is
        a third that never gets one. A `watched in (...)` guard was here first and a
        mutation showed it could never fire — a filter only receives events for the
        widgets it is installed on — so it was scoping nothing and reading as though
        it were.

        The order is ij1's: the undo buffer goes first (`:404`), then the readout
        (`:407`). It matters only in that a status message about memory must not be
        what a reader takes for the reset's confirmation.

        Returns False so the press still reaches the widget. `addMouseListener`
        observes; it does not consume.
        """
        if event.type() == QEvent.MouseButtonPress:
            Undo.reset()                                  # ImageJ.java:404
            IJ.show_status(imagej.click_status())          # ImageJ.java:407
        return False

    def set_status(self, s):
        """The label, with the one substitution Fiji makes and ij1 does not.

        **An empty message shows the version line, measured (#62).** ij1's
        `ImageJ.showStatus` is `statusLine.setText(s)` and nothing else
        (`ImageJ.java:312-314`), so in stock ij1 an empty string blanks the label —
        confirmed at the same jar, `[]`. In Fiji the label comes back reading
        `(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; `, which is
        `ImageJ.version()`'s exact string, character for character against the value
        #15 got by calling that private method reflectively.

        It is a substitution and not a timer: a non-empty message sampled at 0, 1.5 s
        and 4 s never moved, while an empty one was replaced *immediately*, twice.
        `docs/wayfinder/dragdrop-status.tsv` holds both engines.

        ADR 0005 makes Fiji the target, so this is Fiji's behaviour with PyFiji's own
        honest string — the same title divergence `imagej.version` already carries.

        **Here rather than in `ij1/`, for two reasons.** A module named after an ij1
        source file must not hold a rule ij1 does not have; and in Fiji the swap
        happens between `IJ.showStatus` and the label, which is exactly this position
        in the chain. So `IJ.statuses` still records the `""` that
        `DragAndDrop.dragExit` wrote, and what a teammate sees is Fiji's.

        Every empty status is covered, not just drag-exit — `Executer.run`'s error
        handler clears the status the same way (`Executer.java:75`), and in Fiji that
        leaves the version line too.
        """
        text = imagej.version() if not s else s
        self.label.setText(text)
        # Mirror readouts wider than the unobstructed span onto the tooltip without
        # altering the measured 870x18 label geometry or Light-mode pixels.
        visible_w = fsb.PROGRESS_X - fsb.LABEL_X
        tip = text if self.label.fontMetrics().horizontalAdvance(text) > visible_w else ""
        self.label.setToolTip(tip)

    def focus_search(self):
        """What Fiji's `Plugins ▸ Utilities ▸ Focus Search Bar` does — Ctrl+L.

        Measured (`tools/searchbar.js`): in Fiji keycode **76** belongs to that row
        (`command:net.imagej.legacy.search.FocusSearchBar`), `Find Commands…` is left
        with `shortcut=none`, and `Commands…` keeps 276 (Ctrl+Shift+L). So Fiji does
        not so much take ij1's `L` as add a row that owns it, and ADR 0005 makes that
        the target.
        """
        self.search.setFocus(Qt.ShortcutFocusReason)
