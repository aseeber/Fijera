"""SCAFFOLDING — the Line Width window, Qt over `ij1/line_width_adjuster.py`.

Scaffolding rather than measured, and `ui/command_finder.py`'s distinction applies word for
word: everything that decides *content* is transcribed and lives next door — the slider's
range, the clamp the text field feeds, what the checkbox is allowed to show, what a new width
does to the selection under it. What is here is Qt assembling those into a window, and
**the window's own pixels have no reference**. ij1's is an AWT `Frame` holding one `Panel`
laid out by a `GridBagLayout` (`LineWidthAdjuster.java:41-67`) and `pack()`ed, and nothing has
captured what that comes out as at scale 1.0 on Windows. The ticket that built this said so in
as many words: a frame's pixels against Fiji's are [#201](https://github.com/aseeber/PyFiji/issues/201)'s
shape, not [#406](https://github.com/aseeber/PyFiji/issues/406)'s.

So the four `GridBagConstraints` numbers below are transcribed constants that nothing yet
grades, and the arrangement around them is Qt's. They are constants and not literals for one
reason: when somebody does drive this window and capture it, the thing they will be comparing
against is those four numbers, and a measurement that has to start by finding them in a layout
call is one nobody takes.

THE WORKER THREAD IS HERE AND NOT IN `ij1/`, WHICH IS THE ONE PLACEMENT WORTH ARGUING
=====================================================================================
`LineWidthAdjuster` implements `Runnable` and its `run()` (`:107-119`) is a `wait()`/`notify()`
loop on the frame's own monitor. ij1's stated reason is *"Separate thread that does the
potentially time-consuming processing"* (`:106`) — a slider dragged across 300 values would
otherwise run 300 `updateWideLine`s on the event thread.

Both of that loop's wakers are widget events (`adjustmentValueChanged` at `:86-90`,
`textValueChanged` at `:92-102`) and one of its three statements is a widget call
(`tf.setText` at `:114`). The two statements that are **not** — `Line.setWidth` and
`updateRoi` — are `line_width_adjuster.apply_width`, next door. Putting the loop there instead
would mean a seam per waker and a seam for the echo, three hops to move a number the widget
already has; putting it here costs one signal, `_set_text`, and that one exists because Qt
forbids touching a `QLineEdit` from a worker at all where AWT merely tolerated it (ADR 0009).

**The thread is a daemon and ij1's is not.** AWT's ends because `System.exit` ends it; a
Python worker parked on `Condition.wait()` would keep the interpreter alive after the last
window closed, which is a hang rather than a divergence. `close()` below sets `done` and
notifies, so the normal path still joins in ij1's own order and the daemon flag only covers
an interpreter that never got there.
"""
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QGridLayout, QLineEdit, QScrollBar

from pyfiji.ij1 import gui, imagej, line, line_width_adjuster
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `LineWidthAdjuster.java:42`, `int margin = IJ.isMacOSX()?5:0` — ADR 0001 pins the target at
#: Windows, so it is 0 and the mac arm is named rather than branched on.
MARGIN = 0

#: `:48`'s `c.ipadx = 100`, which `GridBagLayout` adds to the slider's *preferred* width. The
#: slider is the only widget given any, and it is why a window holding a scrollbar, a
#: four-column field and a checkbox is as wide as it is.
SLIDER_IPADX = 100

#: The three `Insets(margin, left, margin, right)` of `:49`, `:55` and `:62`, in the order the
#: widgets are added. `GridBagConstraints.insets` is outside-the-cell padding, so the gap
#: between the slider and the field is `5 + 5` and between the field and the checkbox
#: `15 + 25`.
INSETS = ((15, 5), (5, 15), (25, 5))

#: `:56`, `new TextField(""+Line.getWidth(), 4)` — four **columns**, an AWT width measured in
#: `getFontMetrics().charWidth('0')` rather than in pixels. Qt has no column unit; the field's
#: width is set from the font's `'0'` advance for that reason, which is the same arithmetic
#: AWT does and not an approximation of it.
TEXT_FIELD_COLUMNS = 4


class LineWidthAdjusterWindow(PlugInFrame):
    """`Image ▸ Adjust ▸ Line Width... `, and the first window built on
    `ui/plug_in_frame.PlugInFrame`.

    ij1's layout, west to east (`:41-67`): the scrollbar, a four-column text field showing the
    same number, and a *Spline fit* checkbox. `LineWidthAdjuster.java:29-84` is the
    constructor this is the second half of — `ij1/line_width_adjuster.LineWidthAdjuster.run`
    is the first half and the door a click opens.
    """

    #: `tf.setText(""+value)` (`:114`), which the worker thread makes and Qt forbids it to.
    #: A signal on the window itself rather than a `Marshal` seam, because it is not one:
    #: `ui/command_thread.Marshal` holds *what `ij1/` can tell the outside world*, and this is
    #: one widget of one window echoing another widget of the same window. Nothing in `ij1/`
    #: emits it and nothing outside this file connects to it.
    _set_text_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(line_width_adjuster.WINDOW_TITLE, parent)   # :30

        WindowManager.add_window(self)                     # :35

        width = line.get_width()

        self.slider = QScrollBar(Qt.Horizontal, self)      # :37
        self.slider.setAccessibleName("Line width slider")
        # `new Scrollbar(HORIZONTAL, Line.getWidth(), 1, 1, sliderRange+1)` — value,
        # visibleAmount, minimum, maximum, so the reachable values are 1..300.
        # `ui/stack_window.ScrollbarWithLabel` carries the whole account of why
        # `setRange(min, max)` is the same reachable set and a different thumb.
        self.slider.setRange(1, line_width_adjuster.SLIDER_RANGE)
        self.slider.setValue(width)
        self.slider.setSingleStep(1)                       # :69, setUnitIncrement(1)
        # `:38`'s `GUI.fixScrollbar` is a Windows-8 AWT workaround `ij1/gui.py` already names
        # as not transcribed; `:39`'s `setFocusable(false)` is the blink fix, and Qt's default
        # is already `NoFocus` — `ScrollbarWithLabel` measured that.
        self.slider.setFocusPolicy(Qt.NoFocus)             # :39
        self.slider.valueChanged.connect(self._adjustment_value_changed)   # :68

        self.text = QLineEdit(str(width), self)            # :56
        self.text.setAccessibleName("Line width value")
        self.text.setFont(ij_font(imagej.UI_FONT_SIZE))
        advance = self.text.fontMetrics().horizontalAdvance("0")
        self.text.setFixedWidth(advance * TEXT_FIELD_COLUMNS
                                + self.text.textMargins().left()
                                + self.text.textMargins().right() + 8)
        self.text.textChanged.connect(self._text_value_changed)      # :57

        self.checkbox = QCheckBox("Spline fit", self)      # :63
        self.checkbox.setAccessibleName("Spline fit")
        self.checkbox.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.checkbox.setChecked(line_width_adjuster.is_spline_fit())
        self.checkbox.toggled.connect(self._item_state_changed)      # :64

        grid = QGridLayout(self)                           # :43-45
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(0)
        for column, (widget, (left, right)) in enumerate(
                zip((self.slider, self.text, self.checkbox), INSETS, strict=False)):
            grid.addWidget(widget, 0, column)              # :52, :59, :65
            grid.setColumnMinimumWidth(column, widget.sizeHint().width() + left + right)
        grid.setColumnMinimumWidth(
            0, self.slider.sizeHint().width() + SLIDER_IPADX + sum(INSETS[0]))
        grid.setColumnStretch(0, 1)                        # `ipadx` is the slider's alone

        self.adjustSize()                                  # :72, pack()
        self._center()                                     # :77
        self.setFixedSize(self.size())                     # :78, setResizable(false)

        # -- the Runnable half, :80-81 and :107-119 -------------------------
        self._value = width
        self._set_text = False
        self._done = False
        self._wake = threading.Condition()
        #: Set by the worker after each pass, so a test can wait for one rather than sleep.
        #: `ui/command_finder.last_thread`'s precedent: the application never waits.
        self.worker_idle = threading.Event()
        self._set_text_requested.connect(self.text.setText)
        self._thread = threading.Thread(target=self._worker,
                                        name="LineWidthAdjuster", daemon=True)   # :80
        self._thread.start()                               # :81
        # `:82`'s `setup()` is empty in ij1; `:83`'s `addKeyListener(IJ.getInstance())` is the
        # main window's key handling, which `ij1/line_width_adjuster.py` names as absent.

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, LineWidthAdjuster.java:77.

        ij1's `:73-76` reads `Prefs.getLocation(LOC_KEY)` first and centres only when there
        is no saved point; this port always takes the else-arm. That absence is written up
        in `ij1/line_width_adjuster.py`, with the evidence that it costs the committed cell
        nothing — and with the correction
        [#657](https://github.com/aseeber/PyFiji/issues/657) made to it, which is that the
        location family now exists and this window does not call it.

        **`ui/memory_monitor.MemoryMonitorWindow` is the sibling that does**, and its
        `__init__` is this method's two-armed form: `prefs.get_location` first, `_center`
        only when that answers `None`. The two files are three lines apart in shape and
        the difference is one ADR clause.

        `GUI.centerOnImageJScreen(win)` is `center(win, IJ.getInstance())` (`GUI.java:38-40`),
        i.e. `gui.center` against the screen the **main window** is on —
        `ui/generic_dialog.place` is the same call for a dialog and `_imagej_screen` is shared
        with it rather than copied.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- the two listeners that feed the loop, :86-102 ---------------------
    def _adjustment_value_changed(self, value):
        """`adjustmentValueChanged(AdjustmentEvent)`, LineWidthAdjuster.java:86-90.

            value = slider.getValue();
            setText = true;
            notify();

        `synchronized` on the method plus `notify()` on the instance is one monitor; the
        `Condition` here is that monitor, and holding it across all three statements is what
        `synchronized` did.
        """
        with self._wake:
            self._value = value                            # :87
            self._set_text = True                          # :88
            self._wake.notify()                            # :89

    def _text_value_changed(self, text):
        """`textValueChanged(TextEvent)`, LineWidthAdjuster.java:92-102.

        The parse, the two returns and the clamp are `line_width_adjuster.parse_text_width`,
        which says why `-1` is both a sentinel and a legal width. What is left here is the
        three statements behind ij1's `if`: move the slider, store the value, wake the thread.

        **`setText` is not set on this arm**, which is ij1's and is the difference between the
        two listeners: a width typed into the field must not be echoed back into the field
        while the user is still typing it. `slider.setValue` at `:98` *would* re-enter
        `_adjustment_value_changed` and set it — in AWT as well as here — except that a value
        it already holds emits nothing, which is Qt's `valueChanged` contract and AWT's
        `setValue` behaviour both.
        """
        width = line_width_adjuster.parse_text_width(text)
        if width is None:                                  # :95, :97
            return
        with self._wake:
            self.slider.setValue(width)                    # :98
            self._value = width                            # :99
            self._wake.notify()                            # :100

    def _item_state_changed(self, selected):
        """`itemStateChanged(ItemEvent)`, LineWidthAdjuster.java:184-209 — the decision is
        `ij1/line_width_adjuster.item_state_changed` and what is here is `setState`.

        The write is guarded because it re-enters: `setChecked` emits `toggled`, so an
        unguarded assignment of `False` onto a box the user just ticked would call this again
        with `False` and settle only because the second call agrees. Qt does not emit for a
        state the box already holds, so the guard is the same one ij1 gets for free from
        AWT's `setState` — stated because it is load-bearing and invisible.
        """
        state = line_width_adjuster.item_state_changed(selected)
        if state != self.checkbox.isChecked():
            self.checkbox.setChecked(state)                # :188, :193

    # -- Runnable.run, :107-119 -------------------------------------------
    def _worker(self):
        """`run()`, LineWidthAdjuster.java:107-119 — the loop, on its own thread.

            while (!done) {
                synchronized(this) {
                    try {wait();} catch(InterruptedException e) {}
                    if (done) return;
                }
                if (setText) tf.setText(""+value);
                setText = false;
                Line.setWidth(value);
                updateRoi();
            }

        Transcribed statement for statement. The `wait()` releases the monitor and the two
        statements after the `synchronized` block run **outside** it, which is ij1's and
        matters: `updateRoi` can take as long as an image is big, and holding the monitor
        across it would block the very listener that is supposed to be able to overtake it.

        `catch(InterruptedException e) {}` has no counterpart — Python's `Condition.wait` is
        not interruptible in that sense — and `if (done) return` inside the block is the exit
        `close()` arranges.
        """
        while not self._done:                              # :108
            with self._wake:                               # :109
                self._wake.wait()                          # :110
                if self._done:                             # :112
                    return
            if self._set_text:                             # :114
                self._set_text_requested.emit(str(self._value))
            self._set_text = False                         # :115
            line_width_adjuster.apply_width(self._value)   # :116-117
            self.worker_idle.set()

    # -- PlugInFrame.close's override, :154-177 ---------------------------
    def close(self):
        """`close()`, LineWidthAdjuster.java:153-177 — ij1's own *"Overrides close() in
        PlugInFrame."*

        `super.close()` first (`:155`) — hide plus `WindowManager.removeWindow` — then the
        statics, then the thread. `ij1/line_width_adjuster.closed` is the statics half and it
        is the one statement that outlives the window; `done` and `notify` are the two here,
        and they are what lets the worker fall out of `:112` instead of parking forever.

        `Prefs.saveLocation` (`:158`) and the `Recorder` bracket (`:166-175`) are named
        absences — see the ij1 module.
        """
        super().close()                                    # :155
        line_width_adjuster.closed()                       # :156
        with self._wake:
            self._done = True                              # :157
            self._wake.notify()                            # :176

    def window_activated(self):
        """`windowActivated(WindowEvent)`, LineWidthAdjuster.java:179-182.

            super.windowActivated(e);
            checkbox.setState(isSplineFit());

        The reason `ui/plug_in_frame.PlugInFrame.window_activated` is a method and not the Qt
        handler: this is the override, and it is why activation is a seam a subclass can
        extend. What it does is re-read the front image's selection — a user who brings this
        window forward after selecting a different ROI sees the checkbox follow.
        """
        super().window_activated()                         # :180
        self.checkbox.setChecked(line_width_adjuster.is_spline_fit())   # :181
