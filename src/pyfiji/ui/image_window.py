"""SCAFFOLDING — one image's window, standing in for ij.gui.ImageWindow.

**Takes an `ImagePlus`.** It used to take a bare `uint16` plane and a name, which
was enough while nothing could change an image; `Image ▸ Type ▸ 8-bit` changes the
type, the subtitle and the drawn bytes, so the window has to hold the image and
re-read it.

THE SLICE SCROLLBAR IS SCAFFOLDING, AND NOW THE MEASUREMENT EXISTS
==================================================================

ij1 uses a **different class** for a stack — `ij.gui.StackWindow` extends
`ImageWindow` and adds AWT `Scrollbar`s. Its geometry **has now been measured**
against the running Fiji ([#36](https://github.com/aseeber/PyFiji/issues/36),
`docs/wayfinder/stack-window.md`): the band is **22 px** — a 17-px selector plus
`VGAP` — with a 12×17 play-pause icon west of the bar, and the total is a *sum*
over selectors rather than a constant. This widget does not use any of that yet;
applying it is [#38](https://github.com/aseeber/PyFiji/issues/38)'s work. What is
here is a `QScrollBar` sized to the canvas so that
opening the milestone-1 fixture shows both of its slices and the `1/2` in the
subtitle, rather than silently showing plane 1 as though the file had one image.
`docs/wayfinder/first-milestones.md` already assigns the slice scrollbar to
**milestone 2**, which is where its fidelity work belongs; do not read this widget
as a transcription of `StackWindow`, and do not cite any of its dimensions.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QScrollBar, QWidget

from pyfiji.ij1 import fonts, image_plus, image_window
from pyfiji.ij1.ij import IJ
from pyfiji.ui.canvas import Canvas
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font

#: Not ij1's, and now known to be wrong: Fiji's band is **22** (17 + `VGAP`), and
#: it is a sum over the selectors rather than one number. See the class docstring.
#: `tests/test_stack_window_reference.py` asserts this 16 against the measured 22 so
#: the gap cannot be forgotten; that test is where #38 starts.
SCROLLBAR_HEIGHT = 16


class ImageWindow(QWidget):
    def __init__(self, app, imp):
        super().__init__()
        self.app = app
        self.imp = imp
        self.canvas = Canvas(self, imp)
        self.canvas.setParent(self)
        iw, ih = imp.width, imp.height
        scr = QApplication.primaryScreen().availableGeometry()
        mag = image_window.initial_mag(iw, ih, scr.width(), scr.height())
        self.canvas.mag = mag
        self.canvas.fit(int(iw * mag), int(ih * mag))
        self.slider = None
        if imp.stack_size() > 1:
            self.slider = QScrollBar(Qt.Horizontal, self)
            self.slider.setRange(1, imp.stack_size())
            self.slider.setValue(imp.current_slice)
            self.slider.setPageStep(1)
            self.slider.valueChanged.connect(self._slice_changed)
        self._place()
        self.setStyleSheet(
            f"background-color: rgb{image_window.IMAGE_WINDOW_BG};")
        # `ImagePlus.repaintWindow` and `StackWindow.setSlidersEnabled` are the
        # image's own two listener seams, and since #32 a command raises both from
        # its worker thread — so they arrive through the Marshal's signals rather
        # than as direct calls. `install_image` is what points the ImagePlus at
        # them; see `ui/command_thread.py`.
        #
        # **ij1 marshals this one too**, and it is the only place it marshals
        # anything: `setSlidersEnabled` wraps its body in `EventQueue.invokeLater`
        # (`StackWindow.java:117-127`) because AWT will not have a `Scrollbar`
        # enabled off the event thread, where it tolerates `statusLine.setText`.
        m = marshal()
        m.repaint.connect(self._repainted)
        m.sliders_enabled.connect(self._sliders_enabled)
        self.refresh()

    def _repainted(self, imp):
        """`ImagePlus.repaintWindow`'s far end. One signal, every window."""
        if imp is self.imp:
            self.image_changed()

    def _sliders_enabled(self, imp, enabled):
        """`StackWindow.setSlidersEnabled`, StackWindow.java:117-127.

        Locking an image greys its slice sliders out and unlocking restores them, so
        a stack being converted *looks* busy rather than merely being unresponsive.
        A single image has no sliders, which is ij1's `win instanceof StackWindow`
        guard and here is `self.slider is None`.
        """
        if imp is self.imp and self.slider is not None:
            self.slider.setEnabled(enabled)

    def _slice_changed(self, n):
        self.imp.set_slice(n)
        self.canvas.refresh_pixels()
        self.update()                        # the subtitle carries the slice number

    def image_changed(self):
        """A command has altered the image: re-read type, pixels and subtitle."""
        if self.slider is not None and self.imp.stack_size() != self.slider.maximum():
            self.slider.setRange(1, self.imp.stack_size())
        self.canvas.refresh_pixels()
        self.refresh()

    def _place(self):
        cw, ch = self.canvas.width(), self.canvas.height()
        # ij1's ImageLayout puts the canvas at insets.left+hgap, insets.top+vgap,
        # where insets.top ALREADY includes the 11 px text gap — the info line is
        # not a widget, so it does not participate in the layout.
        self.canvas.move(image_window.HGAP,
                         image_window.TEXT_GAP + image_window.VGAP)
        extra = 0
        if self.slider is not None:
            self.slider.setGeometry(image_window.HGAP,
                                    image_window.TEXT_GAP + image_window.VGAP + ch,
                                    cw, SCROLLBAR_HEIGHT)
            extra = SCROLLBAR_HEIGHT
        self.resize(cw + 2 * image_window.HGAP,
                    ch + extra + image_window.TEXT_GAP + 2 * image_window.VGAP)

    def refresh(self):
        self._place()
        self.setWindowTitle(image_plus.title_bar(self.imp.title, self.canvas.mag))
        self.update()

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.fillRect(self.rect(), QColor(*image_window.IMAGE_WINDOW_BG))
        # SUBPIXEL ON PURPOSE — do not route this through
        # `pyfiji.ui.painter.text_antialias_on`. ImageWindow.drawInfo calls
        # Java2.setAntialiasedText(g, true) (ImageWindow.java:298), which sets
        # VALUE_TEXT_ANTIALIAS_LCD_HRGB (Java2.java:26), not the greyscale
        # VALUE_TEXT_ANTIALIAS_ON that the toolbar asks for. Qt's default on
        # Windows is subpixel, so this line is already what ij1 draws. An earlier
        # comment here cited MultiLineLabel.java:95, which is a different surface
        # (GenericDialog's message text) and is one of the five greyscale ones.
        qp.setRenderHint(QPainter.TextAntialiasing, True)
        # 12 px, and it is an absence rather than a literal: at gui.scale 1.0
        # ImageWindow.drawInfo sets no font and inherits the Graphics default,
        # which the JDK fixes at Dialog 12. An earlier version used 9.
        qp.setFont(ij_font(fonts.INFO_LINE_FONT_SIZE))
        qp.setPen(QColor(*image_window.IMAGE_WINDOW_FG))
        imp = self.imp
        qp.drawText(5, image_window.TEXT_GAP,
                    image_window.subtitle(imp.width, imp.height, imp.bit_depth(),
                                          imp.stack_size(), imp.current_slice))
        c = self.canvas
        if image_window.draws_border(c.width(), c.height()):
            qp.setPen(QColor(*image_window.IMAGE_WINDOW_FG))
            qp.drawRect(c.x() - 1, c.y() - 1, c.width() + 1, c.height() + 1)

    def keyPressEvent(self, e):
        # ij1 forwards an image window's keys to the main window's handler —
        # `ImageWindow.java:98` and `ImageCanvas.java:107` both `addKeyListener(ij)` —
        # so Escape typed over an image reaches the same flag as Escape typed over
        # the main window. Handled here rather than delegated because PyFiji's own
        # zoom and pan keys below are this window's, not ij1's.
        if e.key() == Qt.Key_Escape:
            IJ.set_escape_pressed()
            return
        k = e.text()
        if k in "+=":
            self.canvas.zoom(True)
        elif k == "-":
            self.canvas.zoom(False)
        elif e.key() == Qt.Key_Left:
            self.canvas.pan(-10, 0)
        elif e.key() == Qt.Key_Right:
            self.canvas.pan(10, 0)
        elif e.key() == Qt.Key_Up:
            self.canvas.pan(0, -10)
        elif e.key() == Qt.Key_Down:
            self.canvas.pan(0, 10)
