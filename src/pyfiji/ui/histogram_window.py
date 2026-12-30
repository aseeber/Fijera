"""TRANSCRIPTION — the Qt half of ij/gui/HistogramWindow.java's `setup:193-227`.

An `ImageWindow` with a button row under it.

`ij1/histogram_window.py` is the other half and holds everything that is arithmetic: the
eleven fields the constructor copies, which buttons the row gets, and
`getResultsTable`. This is `setup:193-227` — a `Panel` with a right-aligned `FlowLayout`,
three to five `TrimmedButton`s and two `Label`s — plus the `super(plot)` the ij1-layer
class cannot make, because `ij1/` may not import Qt (ADR 0002).

**The second ImageWindow subclass in the port**, after `ui/stack_window.StackWindow`, and
it reuses that one's structure for the same reason ij1 does: `ImageLayout` is shared and
knows nothing about what is below the canvas, so a subclass fills `self.selectors` and
`set_slider_height` and the base class lays it out. `StackWindow` puts scrollbars there;
this puts one panel.

ALL FIVE BUTTONS ARE WIRED
=========================
A click on `Analyze ▸ Histogram` or on `Analyze ▸ Distribution...` draws the picture and
shows the window; all five controls (`List`, `Copy`, `Log`, `Live`, `RGB`) dispatch through
`histogram_window.HistogramWindow.action_performed`. `Copy` installs a system clipboard
listener (`QGuiApplication.clipboard().setText`) on `ij1/histogram_window.copy_text_listener`,
and `Live` connects a Qt `Signal(bool)` to update the button's bold/red active state on
the GUI thread while stopping the background thread and listeners on `close()` / `_dispose()`.

`TrimmedButton` is a `QPushButton` here for `ui/channels.py`'s reason, word for word: the
class subtracts a trim from its minimum width, `setup:198` computes that trim as
`IJ.isMacOSX()?6:0`, and ADR 0001 pins the platform at Windows — so the trim is 0 and the
class is an AWT `Button`.
"""
import shiboken6
from PySide6.QtCore import Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from pyfiji.ij1 import histogram_window
from pyfiji.ui import theme
from pyfiji.ui.image_window import ImageWindow


def _copy_to_clipboard(text: str) -> None:
    """Copy histogram text onto the system clipboard (`HistogramWindow.java:544-545`)."""
    clipboard = QGuiApplication.clipboard()
    if clipboard is not None:
        clipboard.setText(text)

#: `:218-219` — `new Label(" ")` twice, the *value* and *count* readout
#: `mouseMoved:233-246` writes into. A single space, which is what gives them a height
#: before anything is hovered.
BLANK_LABEL = " "


class HistogramWindow(ImageWindow):
    """HistogramWindow, `setup:193-227` and the frame under it.

    **The constructor takes the finished `ij1` window**, which is
    [#598](https://github.com/aseeber/PyFiji/issues/598)'s change and is forced by that
    class having two doors with callers: `Analyze ▸ Histogram` reaches `:57-72` with a
    `HistogramPlot` and `Analyze ▸ Distribution...` reaches `:103-107` with a title, an
    image and an `ImageStatistics`. Only one of the two can be spelled as *"the plot"*, and
    the thing they have in common is the object the constructor produced. So `ij1/` runs
    the constructor — which is where the drawing is — and this wraps it.

    `window.imp` is the `ImagePlus` the base class shows: the plot itself on one path and
    the white canvas `NewImage.createRGBImage` made on the other, which is ij1's
    `super(…)` argument either way.
    """

    #: `win instanceof HistogramWindow`, as the protocol member
    #: `window_manager.is_histogram_or_plot_window` reads —
    #: [#613](https://github.com/aseeber/PyFiji/issues/613). `WindowManager.putBehind:512`
    #: is the one place in ij1 that asks an image window what kind it is, and it skips this
    #: class and `ij.gui.PlotWindow`. A class attribute and not an `isinstance`, because
    #: `ij1/` does not import `ui/` (ADR 0009) and this is the object `imp.get_window()`
    #: answers with for a histogram; `window_manager.is_frame`'s `IS_AWT_DIALOG` is the
    #: precedent and that function's docstring is where the rule is argued.
    #:
    #: **This port has no `PlotWindow` to carry the other half**, so today the attribute has
    #: one writer and `Put Behind` walks past exactly one of ij1's two skipped classes. The
    #: name is the disjunction's rather than this class's so that a future `ui/plot_window`
    #: sets the same flag instead of adding a second one nothing reads.
    IS_HISTOGRAM_OR_PLOT_WINDOW = True
    live_state_changed = Signal(bool)

    def __init__(self, app, window):
        #: The ij1-layer window: the fields, the drawing and `getResultsTable`. Held
        #: rather than mixed in, so the arithmetic stays importable without Qt.
        self.window = window                                  # :58-72 / :103-107, run
        self.live_button: QPushButton | None = None
        #: The last state `live_state_changed` carried, so a theme change can restyle
        #: the button without asking the model.
        self._live_active = False
        super().__init__(app, window.imp)                     # super(imp)
        self._live_connected = True
        self.live_state_changed.connect(self._update_live_button)
        self.window.live_state_listener = self.live_state_changed.emit
        if histogram_window.copy_text_listener is None:
            histogram_window.copy_text_listener = _copy_to_clipboard
        self._add_buttons()                                   # :71 / :160, setup(srcImp)
        self._place()                                         # :222, pack()
        self.refresh()

    def _add_buttons(self):
        """`setup(ImagePlus)`, `:193-227` — the panel, the buttons and the two labels.

        `FlowLayout(FlowLayout.RIGHT, hgap, 0)` is a trailing stretch and a spacing here;
        the two `Label`s at `:218-219` are **not added to the panel** in ij1 — they are
        fields the window draws into through `drawValueAndCount:248`, which paints on the
        *canvas* and not on a widget. They are built anyway, as ij1 builds them.
        """
        panel = QWidget(self)                                 # :195
        column = QVBoxLayout(panel)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        row = QHBoxLayout()                                   # :197
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(self.window.gap)                       # :196-197
        row.addStretch(1)                                     # FlowLayout.RIGHT
        self.buttons = []
        for label in self.window.labels:                      # :199-217
            button = QPushButton(label, panel)                # TrimmedButton(label, 0)
            button.setAccessibleName(f"Histogram {label.strip()}")
            button.clicked.connect(                           # :200, addActionListener
                lambda _checked=False, name=label: self._pressed(name))
            row.addWidget(button)
            self.buttons.append(button)
            if label == "Live":
                self.live_button = button
        column.addLayout(row)
        self.value = QLabel(BLANK_LABEL, panel)               # :218
        self.count = QLabel(BLANK_LABEL, panel)               # :219
        self.value.hide()
        self.count.hide()
        panel.adjustSize()
        self.selectors.append(panel)                          # :220, add(buttons)
        from pyfiji.ij1 import image_window as iw
        self.set_slider_height(panel.height() + iw.VGAP)

    def _update_live_button(self, active: bool) -> None:
        """`createListeners:708-712` / `removeListeners:720-724` — bold + red when live."""
        if not shiboken6.isValid(self):
            return
        if self.live_button is None or not shiboken6.isValid(self.live_button):
            return
        font = self.live_button.font()
        font.setBold(bool(active))
        self.live_button.setFont(font)
        self._live_active = bool(active)
        self._style_live_button(theme.current_theme())

    def _style_live_button(self, spec) -> None:
        if self.live_button is not None and shiboken6.isValid(self.live_button):
            self.live_button.setStyleSheet(
                spec.live_active_css if self._live_active else spec.live_inactive_css)

    def apply_theme(self, spec):
        """`ImageWindow`'s, plus the `Live` button's red/black, which is a stylesheet."""
        if not shiboken6.isValid(self):
            return
        super().apply_theme(spec)
        self._style_live_button(spec)

    def _pressed(self, label):
        """`actionPerformed`, `:566-582` — dispatch button click to ij1 window."""
        self.window.action_performed(label)

    def _cleanup_live(self):
        if getattr(self, "_live_connected", False):
            self._live_connected = False
            if shiboken6.isValid(self):
                try:
                    self.live_state_changed.disconnect(self._update_live_button)
                except (RuntimeError, TypeError):
                    pass
        if getattr(self, "window", None) is not None:
            self.window.live_state_listener = None

    def closeEvent(self, event):
        self._cleanup_live()
        if getattr(self, "window", None) is not None:
            self.window.close()
        super().closeEvent(event)

    def close(self):
        """Stop live tracking and close the histogram window."""
        self._cleanup_live()
        self.window.close()
        return super().close()

    def _dispose(self):
        """Stop live tracking, disconnect signals, and dispose of the widget."""
        self._cleanup_live()
        if getattr(self, "window", None) is not None:
            self.window.close()
        super()._dispose()

    def get_results_table(self):
        """`getResultsTable()` — forwarded, because `HistogramPlot.show:373` asks the
        **window** for it and the window a plot is handed is this one."""
        return self.window.get_results_table()
