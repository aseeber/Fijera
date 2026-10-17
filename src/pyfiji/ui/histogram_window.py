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

FOUR OF THE FIVE BUTTONS ARE BUILT AND NOT WIRED, AND THAT IS THE ROW'S SHAPE
=============================================================================
A click on `Analyze ▸ Histogram` draws the plot and shows the window; of the five controls
under it, `List` runs and the other four are four separate absences, each named in
`ij1/histogram_window.NOT_TRANSCRIBED`. They are **built** rather than omitted because
`setup:196` and `:208-217` decide the row's width from the source image and the stack
flag, so a window with the buttons left out is a different size and a different picture —
and `command-effects.tsv:356`'s `img.win=1576,153,326,334` is a committed cell about
exactly that. Pressing one raises by name through
`histogram_window.HistogramWindow.action_performed`, which is `ij1/`'s own refusal and not
a Qt one.

`TrimmedButton` is a `QPushButton` here for `ui/channels.py`'s reason, word for word: the
class subtracts a trim from its minimum width, `setup:198` computes that trim as
`IJ.isMacOSX()?6:0`, and ADR 0001 pins the platform at Windows — so the trim is 0 and the
class is an AWT `Button`.
"""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from pyfiji.ij1 import histogram_window
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ui.image_window import ImageWindow

#: `:218-219` — `new Label(" ")` twice, the *value* and *count* readout
#: `mouseMoved:233-246` writes into. A single space, which is what gives them a height
#: before anything is hovered.
BLANK_LABEL = " "


class HistogramWindow(ImageWindow):
    """HistogramWindow, HistogramWindow.java:57-71 and `setup:193-227`.

    `plot` is the `ij1.histogram_plot.HistogramPlot`, which **is** the `ImagePlus` the base
    class shows — ij1's `super(plot)` passes the same object for the same reason.
    """

    def __init__(self, app, plot, src_imp):
        super().__init__(app, plot)                           # :58, super(plot)
        #: The ij1-layer window: the copied fields and `getResultsTable`. Held rather than
        #: mixed in, so the arithmetic stays importable without Qt.
        self.window = histogram_window.HistogramWindow(plot, src_imp)             # :59-69
        self._add_buttons()                                   # :70, setup(srcImp)
        self._place()                                         # :222, pack()
        self.refresh()

    def _add_buttons(self):
        """`setup(ImagePlus)`, `:193-227` — the panel, the buttons and the two labels.

        `FlowLayout(FlowLayout.RIGHT, hgap, 0)` is a trailing stretch and a spacing here;
        the two `Label`s at `:218-219` are **not added to the panel** in ij1 — they are
        fields the window draws into through `drawValueAndCount:248`, which paints on the
        *canvas* and not on a widget. They are built anyway, as ij1 builds them, and they
        are the one part of this method with no visible effect until `Live` is wired.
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
            button.clicked.connect(                           # :200, addActionListener
                lambda _checked=False, name=label: self._pressed(name))
            row.addWidget(button)
            self.buttons.append(button)
        column.addLayout(row)
        self.value = QLabel(BLANK_LABEL, panel)               # :218
        self.count = QLabel(BLANK_LABEL, panel)               # :219
        self.value.hide()
        self.count.hide()
        panel.adjustSize()
        self.selectors.append(panel)                          # :220, add(buttons)
        from pyfiji.ij1 import image_window as iw
        self.set_slider_height(panel.height() + iw.VGAP)

    def _pressed(self, label):
        """`actionPerformed`, `:436-466` — five buttons, five named absences.

        The raise is the ij1-layer class's, so the sentence a user sees is the one
        `tools/silent_arms.py` and `claim_audit` read out of `ij1/`.
        """
        try:
            self.window.action_performed(label)
        except NotTranscribed as exc:
            from pyfiji.ij1.ij import IJ
            IJ.show_status(str(exc))

    def get_results_table(self):
        """`getResultsTable()` — forwarded, because `HistogramPlot.show:373` asks the
        **window** for it and the window a plot is handed is this one."""
        return self.window.get_results_table()
