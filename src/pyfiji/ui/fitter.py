"""SCAFFOLDING — the Curve Fitter window, Qt over `ij1/fitter.py`.

Scaffolding rather than measured, and `ui/line_width_adjuster.py`'s distinction applies word
for word: everything that decides *content* is transcribed and lives next door — which items
the `Choice` holds and in what order, what the text area opens with, what the *Fit* button
parses and fits, what the *Apply* button does to an image — and what is here is Qt assembling
those into a window. **The window's own pixels have no reference.** ij1's is an AWT `Frame`
with a `BorderLayout`: a `Panel` of a `Choice`, three `Button`s and a `Checkbox` in the
default `FlowLayout` to the north, and a `TextArea` of 15 by 30 characters in the centre
(`Fitter.java:45-72`), `pack()`ed and centred. Nothing has captured what that comes out as at
scale 1.0 on Windows, and a frame's pixels against Fiji's are
[#201](https://github.com/aseeber/PyFiji/issues/201)'s shape rather than
[#588](https://github.com/aseeber/PyFiji/issues/588)'s.

THE FIT THREAD IS HERE AND NOT IN `ij1/`, AND THE REASON IS NEW
===============================================================
`ui/line_width_adjuster.py` put its worker here because two of the loop's three statements
were widget calls. This window's thread is here for the opposite reason: **ij1's fit thread
touches the text area and Qt forbids it.**

`Fitter.java:249-257` starts a `Thread` whose whole body is `doFit(fitType)`, and `doFit`'s
first statement is `getData()`, whose first three are `textArea.selectAll()`,
`textArea.getText()` and `textArea.select(0,0)` (`:147-150`). AWT tolerates that from a
non-event thread; Qt does not tolerate it at all. So the three widget calls are marshalled
back to the GUI thread through `_text_requested`/`_select_requested` and the arithmetic runs
on the worker, which is the same split ADR 0009 draws everywhere else — and it leaves
`ij1/fitter.Fitter.get_data` reading exactly as ij1's does, four statements in ij1's order.

**The thread is a daemon and ij1's is not**, `ui/line_width_adjuster.py`'s reason: a Python
worker outliving the last window is a hang where an AWT one is ended by `System.exit`.

`thread.setPriority(Thread.currentThread().getPriority())` (`:256`) has no counterpart.
Python's `threading` has no priority at all, and the statement is ij1 declining to *lower* the
priority rather than raising it — a fit started from a command thread inherits that thread's
priority, which is what it would have had anyway.

WHY THE TEXT AREA IS A `QPlainTextEdit`
=======================================
`ui/editor.py:39-42` settled this for the eight-label Editor and the argument is the same one
sentence shorter here: `QTextEdit` is a rich-text widget whose `toPlainText()` is a
*rendering* of a document, and an AWT `TextArea` is a character buffer. The six `(x, y)` pairs
are parsed back out of it by `fitter.parse_data`, so the round trip has to be the one a
character buffer makes.

`TextArea.SCROLLBARS_VERTICAL_ONLY` (`:68`) is the fourth argument and it is literal:
horizontal scrolling is off, which in AWT means the text **wraps**. Qt's equivalent is
`QPlainTextEdit.WidgetWidth`, and it is the one place this file differs from
`ui/generic_dialog.py`'s text areas, which pass `NoWrap`.
"""
import threading

from PySide6.QtCore import Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from pyfiji.ij1 import fitter, fonts as ij1_fonts, gui, imagej
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.generic_dialog import _imagej_screen
from pyfiji.ui.plug_in_frame import PlugInFrame


class FitterWindow(PlugInFrame):
    """`Analyze ▸ Tools ▸ Curve Fitting...`, the constructor's widget half.

    `Fitter.java:41-78` is the constructor and `ij1/fitter.Fitter.run` is the door;
    everything from `:43`'s `WindowManager.addWindow` to `:77`'s `IJ.register` is here, in
    ij1's own order, with `:76`'s `show()` left to `ui/main_window._build_plug_in_frame`.

    **It holds no state of its own.** The three statics are `ij1/fitter.py`'s module globals
    and the two data arrays are the `Fitter`'s instance fields, which is the arrangement
    `ui/roi_manager.py` has: the model exists before the frame and the frame is built around
    it. What is on this object is widgets, the fit thread, and two signals that exist because
    a worker may not touch a widget.
    """

    #: `textArea.selectAll()`/`select(0,0)`/`setText("")`/`append(...)` made from the fit
    #: thread, which Qt forbids. A signal on the window rather than a `Marshal` seam, for
    #: `ui/line_width_adjuster._set_text_requested`'s reason: nothing in `ij1/` emits it and
    #: nothing outside this file connects to it.
    _select_requested = Signal(int, int)
    _text_requested = Signal(str)

    def __init__(self, model, parent=None):
        super().__init__(fitter.WINDOW_TITLE, parent)            # :42, super("Curve Fitter")

        #: The `ij.plugin.frame.Fitter` this frame is the body of. ij1 has no such field
        #: because the frame *is* the object; see the class docstring.
        self.model = model
        model.window = self

        WindowManager.add_window(self)                           # :43
        # `:44`'s `addKeyListener(this)` and the `keyPressed` it feeds (`:284-287`) forward
        # ESC to `IJ.getInstance().keyPressed(e)`, the main window's key handling, which
        # `ij1/line_width_adjuster.py` has named absent since #406. Nothing to hang it on.

        # -- the north panel, :45-64 ---------------------------------------
        panel = QWidget(self)                                    # :45
        row = QHBoxLayout(panel)                                 # :45, default FlowLayout
        row.setContentsMargins(0, 0, 0, 0)

        self.fit = QComboBox(panel)                              # :46
        self.fit.addItems(list(fitter.choice_items()))           # :47-49
        self.fit.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.fit.currentTextChanged.connect(                     # :50
            self.model.item_state_changed)
        row.addWidget(self.fit)                                  # :51

        self.buttons = {}
        for label in fitter.BUTTONS:                             # :52-61
            button = QPushButton(label, panel)
            button.setFont(ij_font(imagej.UI_FONT_SIZE))
            # `:53`, `:57`, `:60` — one `ActionListener` for all three, told apart by
            # `e.getSource()`. The label is the identity here because `fitter.BUTTONS` is the
            # tuple both sides index, and because AWT's `getActionCommand()` for a `Button`
            # *is* its label.
            button.clicked.connect(
                lambda _checked, name=label: self.model.action_performed(name))
            self.buttons[label] = button
            row.addWidget(button)                                # :55, :58, :61

        self.settings = QCheckBox(fitter.SETTINGS_CHECKBOX, panel)               # :62
        self.settings.setFont(ij_font(imagej.UI_FONT_SIZE))
        self.settings.setChecked(False)                          # :62, the second argument
        row.addWidget(self.settings)                             # :63

        # -- the centre, :65-72 --------------------------------------------
        self.text_area = QPlainTextEdit(self)                    # :68
        # `TextArea.SCROLLBARS_VERTICAL_ONLY` — see the module docstring.
        self.text_area.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        # `:69`, `new Font("Monospaced", Font.PLAIN, 12)`. `ij1/fonts.py` is what resolves
        # that logical family on the target desktop — `monospaced.plain.alphabetic=Courier
        # New` out of the JDK's own font configuration (ADR 0003) — so the preference list is
        # `MONO_FONT_FAMILIES` and not a literal.
        self.text_area.setFont(ij_font(fitter.TEXT_AREA_FONT[1],
                                       ij1_fonts.MONO_FONT_FAMILIES))            # :69
        # `:70`'s `if (IJ.isLinux()) textArea.setBackground(Color.white)` is ADR 0001's
        # Windows arm, so there is nothing to set.
        self.text_area.setPlainText(fitter.demo_text())          # :71, append(text)

        layout = QVBoxLayout(self)                               # :45, BorderLayout
        layout.addWidget(panel)                                  # :64, add("North", panel)
        layout.addWidget(self.text_area)                         # :72, add("Center", ...)

        self._select_requested.connect(self._select)
        self._text_requested.connect(self._set_text)

        # `:73`'s `GUI.scale(this)` is ADR 0001's 1.0 scale, so it is the identity.
        self._pack()                                             # :74
        self._center()                                           # :75
        IJ.register(fitter.Fitter)                               # :77
        # `:76`'s `show()` is `ui/main_window._build_plug_in_frame`, for the reason that file
        # gives: the suite builds these windows and never paints on anybody's desktop.

        #: The fit thread's latch, `ui/line_width_adjuster.worker_idle`'s precedent: set when
        #: a fit started by `start_fit` has finished, so a test can wait for one rather than
        #: sleep. The application never waits.
        self.fit_done = threading.Event()
        #: What the fit raised, or `None`. ij1's thread has no `UncaughtExceptionHandler`, so
        #: a throw out of `doFit` reaches the JVM's default handler and prints a stack trace
        #: to the console; a console is not an observable, and `Fitter.plot` raises by name on
        #: this port for every successful fit. `_fit_worker` is where the two places it goes
        #: instead are argued — this field for a test, and `IJ.log` for a user.
        self.fit_error = None
        self._fit_thread = None

    # -- geometry, :74-75 --------------------------------------------------
    def _pack(self):
        """`pack()`, Fitter.java:74 — over AWT's character grid, not Qt's content hint.

        A `java.awt.TextArea` is sized from its `(rows, columns)` and **ignores its content**,
        which `ij1/generic_dialog.text_area_size` records as a measurement rather than a
        reading: twenty `W`s and twenty newlines come out the same size. A window packed
        around a `QPlainTextEdit`'s own `sizeHint` would therefore be the size of six lines of
        numbers rather than of fifteen empty ones.

        **`generic_dialog.text_area_size` is not the function to call here, and it is worth
        saying why rather than quietly not calling it.** Its two tables are keyed on a *pixel
        size* and were swept for the one family `addTextAreas` uses — `TEXT_AREA_FONT` there
        is `SansSerif 14`, and `docs/wayfinder/awt-peer-metrics.tsv` has no Monospaced row at
        all. This window's area is `Monospaced 12` (`Fitter.java:69`), so a call with
        `font=("Monospaced", 12)` would return `PEER_TEXTAREA_CHAR_WIDTHS[12]`, which is
        SansSerif's 7 px, and present a wrong number as a measured one.

        So the per-character width and row height come from Qt's metrics for the font this
        area actually has, inside AWT's own formula and AWT's own measured `+20` pad. That
        makes this window's text-area peer a **scaffolding** figure, which is what the module
        docstring says of every pixel here; the gap it names is one measurement —
        `tools/awt_dialog_peers.js` sweeping a second family.

        `setResizable` is never called, so unlike `ui/sync_windows.py` this window stays
        user-resizable — which is ij1's behaviour and the reason there is no `setFixedSize`
        below the `adjustSize`.
        """
        from pyfiji.ij1.generic_dialog import PEER_TEXTAREA_PAD

        metrics = self.text_area.fontMetrics()
        char_width = metrics.horizontalAdvance("0")
        row_height = metrics.height()
        self.text_area.setMinimumSize(
            fitter.TEXT_AREA_COLUMNS * char_width + PEER_TEXTAREA_PAD,
            fitter.TEXT_AREA_ROWS * row_height + PEER_TEXTAREA_PAD)
        self.adjustSize()                                        # :74

    def _center(self):
        """`GUI.centerOnImageJScreen(this)`, Fitter.java:75.

        **Unconditional**, where `ui/line_width_adjuster._center` stands for an ij1 pair that
        reads a saved location first: `:75` has no `Prefs.getLocation` above it and no
        `close()` override below it, so this window centres on every click and remembers
        nothing. That is the one thing the three rows of this submenu do three different
        ways, and `ij1/fitter.py`'s header is where the comparison is written down.
        """
        screen = _imagej_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        loc = gui.center((self.frameGeometry().width(), self.frameGeometry().height()),
                         (area.x(), area.y(), area.width(), area.height()))
        if loc is not None:
            self.move(*loc)

    # -- what `ij1/fitter.Fitter` asks the widgets -------------------------
    def selected_fit(self):
        """`fit.getSelectedItem()`, Fitter.java:231 and :248 — the `Choice`'s current item."""
        return self.fit.currentText()

    def show_settings(self):
        """`settings.getState()`, Fitter.java:95 and :102 — the checkbox."""
        return self.settings.isChecked()

    def get_text(self):
        """`textArea.getText()`, Fitter.java:148.

        `toPlainText()` and not `toHtml()`, which is the whole reason this is a
        `QPlainTextEdit`; see the module docstring.
        """
        return self.text_area.toPlainText()

    def select_all(self):
        """`textArea.selectAll()`, Fitter.java:147 and :212."""
        if threading.current_thread() is not threading.main_thread():
            self._select_requested.emit(0, -1)
            return
        self.text_area.selectAll()

    def select(self, start, end):
        """`textArea.select(int,int)`, Fitter.java:150 — the caret home, selecting nothing."""
        if threading.current_thread() is not threading.main_thread():
            self._select_requested.emit(start, end)
            return
        self._select(start, end)

    def _select(self, start, end):
        """The GUI-thread end of both selection calls.

        `end` of `-1` is `selectAll`; otherwise a character range, which for the one call
        site (`select(0,0)`) is an empty selection at the top.
        """
        if end < 0:
            self.text_area.selectAll()
            return
        cursor = self.text_area.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        self.text_area.setTextCursor(cursor)

    def set_text(self, text):
        """`textArea.setText(String)`, Fitter.java:213."""
        if threading.current_thread() is not threading.main_thread():
            self._text_requested.emit(text)
            return
        self._set_text(text)

    def _set_text(self, text):
        """The GUI-thread end of `set_text`."""
        self.text_area.setPlainText(text)

    def append(self, text):
        """`textArea.append(String)`, Fitter.java:71 and :220.

        `insertPlainText` at the end rather than `appendPlainText`, which inserts a *block*
        and would add a newline of its own — the call site already supplies one (`:220`'s
        `s+"\\n"`), so the block form would double every line break in an opened file.
        """
        if threading.current_thread() is not threading.main_thread():
            self._text_requested.emit(self.get_text() + text)
            return
        cursor = self.text_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)

    # -- the fit thread, :249-257 ------------------------------------------
    def start_fit(self, fit_type_code):
        """`new Thread(new Runnable(){ doFit(fitType); }, "CurveFitting").start()`, :249-257.

        The window starts it rather than `ij1/fitter.Fitter.action_performed`, for the reason
        the module docstring gives. The `Event` is cleared before the thread starts and set in
        a `finally`, so a test that waits on it cannot pass on a fit that threw before it
        began.
        """
        self.fit_done.clear()
        self.fit_error = None
        self._fit_thread = threading.Thread(target=self._fit_worker,
                                            args=(fit_type_code,),
                                            name="CurveFitting", daemon=True)    # :249-255
        self._fit_thread.start()                                 # :257
        return self._fit_thread

    def _fit_worker(self, fit_type_code):
        """`Runnable.run()`, Fitter.java:251-253 — `doFit(fitType)` and nothing else.

        The `try` is **not** ij1's `:246-262` catch, which guards the `start()` and not the
        run (see `ij1/fitter.Fitter.action_performed`). ij1's fit thread has no
        `UncaughtExceptionHandler` at all, so a throw out of `doFit` reaches the JVM's default
        one and prints a stack trace to the **console** — and this port has no console window.

        So it goes two places instead, and both are named rather than implied. `fit_error` is
        the field a test reads, because a console is not an observable. `IJ.log` is where a
        user sees it, which is a **divergence**: ij1 would not put it there. It is the nearest
        observable this port has, it is where `doFit:119` wrote the fit's own result one
        statement earlier, and on this port the throw is not hypothetical — `Fitter.plot`
        raises by name on every successful fit until `CurveFitter.getPlot` is built. A silent
        thread would make the one absence a user meets invisible, which is the failure
        `ij1/ij.py`'s `error` docstring rules out for dialogs in as many words.
        """
        try:
            self.model.do_fit(fit_type_code)                     # :252
        except BaseException as error:                           # noqa: BLE001
            self.fit_error = error
            IJ.log(str(error))
        finally:
            self.fit_done.set()
