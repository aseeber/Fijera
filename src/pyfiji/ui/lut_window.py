"""TRANSCRIPTION — the Qt half of `LutViewer.java:142-149`, `LutWindow.addPanel`.

An `ImageWindow` with one button under it.

`ij1/lut_window.py` is the other half and holds everything that is arithmetic: the two
fields the constructor keeps, the `actionPerformed` test and `list`. This is `addPanel` —
a `Panel` with a right-aligned `FlowLayout`, one `Button` and a `pack()` — plus the
`super(imp, ic)` the ij1-layer class cannot make, because `ij1/` may not import Qt
(ADR 0002).

**The third `ImageWindow` subclass in the port**, after `ui/stack_window.StackWindow` and
`ui/histogram_window.HistogramWindow`, and it reuses the second one's structure for the
reason ij1 reuses `ImageWindow`'s: `ImageLayout` is shared and knows nothing about what is
below the canvas, so a subclass fills `self.selectors` and `set_slider_height` and the base
class lays it out.

WHAT IS DIFFERENT FROM ITS SIBLING, AND IT IS TWO THINGS
========================================================
`HistogramWindow.setup:198` builds `ij.gui.TrimmedButton`s and computes their trim from
`IJ.isMacOSX()`; `LutWindow.addPanel:145` builds a plain `java.awt.Button` and pads the
label with two spaces instead. ADR 0001 pins the platform at Windows, where the trim is 0,
so the two classes differ by the spaces and by nothing else — which is ij1's own
inconsistency and is reproduced rather than tidied.

And `addPanel` adds **no** `FlowLayout` gap argument (`:144` is
`new FlowLayout(FlowLayout.RIGHT)`), where `setup:197` passes one it computed. So the gap
here is AWT's default 5 and there is no image-dependent arithmetic behind it at all.

THE BUTTON IS WIRED, NOT DECLARED
=================================
`HistogramWindow`'s five controls are built and four of them raise by name. This one runs:
`list` builds a four-column `ResultsTable` and shows it, and a displayed `ResultsTable` has
been built since [#493](https://github.com/aseeber/PyFiji/issues/493).
"""
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from pyfiji.ij1 import lut_window
from pyfiji.ui.image_window import ImageWindow

#: `:144` — `new FlowLayout(FlowLayout.RIGHT)`, whose no-gap constructor is
#: `FlowLayout(align, 5, 5)`. The horizontal one is what spaces a single button from the
#: panel's right edge.
FLOW_GAP = 5


class LutWindow(ImageWindow):
    """LutWindow, `LutViewer.java:131-177` and the frame under it.

    **The constructor takes the finished `ij1` window**, which is
    `ui/histogram_window.HistogramWindow`'s shape and is taken here for a narrower reason
    than that class had: `ij1.lut_window.LutWindow` holds the *source* image's processor,
    which this layer has no other way to reach — `window.imp` is the 326 x 188 picture and
    has no `IndexColorModel` at all.
    """

    def __init__(self, app, window):
        #: The ij1-layer window: the two fields and `list`. Held rather than mixed in, so
        #: the arithmetic stays importable without Qt.
        self.window = window                                  # :136-140
        super().__init__(app, window.imp)                     # :137, super(imp, ic)
        self._add_panel()                                     # :139, addPanel()
        self._place()                                         # :149, pack()
        self.refresh()

    def _add_panel(self):
        """`addPanel()`, `:142-149` — the panel, the one button and the listener.

        `FlowLayout(FlowLayout.RIGHT)` is a trailing stretch and a 5 px gap here; `add(panel)`
        at `:148` is `ImageWindow`'s `BorderLayout` south slot, which is `self.selectors` in
        this port.
        """
        panel = QWidget(self)                                 # :143
        column = QVBoxLayout(panel)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        row = QHBoxLayout()                                   # :144, FlowLayout
        row.setContentsMargins(FLOW_GAP, 0, FLOW_GAP, 0)
        row.setSpacing(FLOW_GAP)
        row.addStretch(1)                                     # FlowLayout.RIGHT
        self.button = QPushButton(lut_window.BUTTON_LABEL, panel)        # :145
        self.button.clicked.connect(self._pressed)            # :146
        row.addWidget(self.button)                            # :147
        column.addLayout(row)
        panel.adjustSize()
        self.selectors.append(panel)                          # :148, add(panel)
        from pyfiji.ij1 import image_window as iw
        self.set_slider_height(panel.height() + iw.VGAP)

    def _pressed(self):
        """`actionPerformed`, `:152-156`.

        The label is what reaches the ij1 layer, because that is the identity ij1's `b==button`
        test has and this port has no AWT `Button` object to compare. One control, so the test
        cannot be ambiguous; `ui/histogram_window._pressed` passes a label for the same reason
        over five of them.
        """
        self.window.action_performed(lut_window.BUTTON_LABEL)
