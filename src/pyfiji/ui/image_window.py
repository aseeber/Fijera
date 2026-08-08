"""SCAFFOLDING — one image's window, the Qt half of ij.gui.ImageWindow.

**Takes an `ImagePlus`.** It used to take a bare `uint16` plane and a name, which
was enough while nothing could change an image; `Image ▸ Type ▸ 8-bit` changes the
type, the subtitle and the drawn bytes, so the window has to hold the image and
re-read it.

**A stack gets a different class, not a flag.** ij1 has `StackWindow extends
ImageWindow` and picks between them where the image is shown
(`ImagePlus.java:511`); `ui/stack_window.py` is that subclass, and #38 chose the
subclass over a mode deliberately. What is left here is the plain-image window,
plus the three seams the subclass hangs off: `slider_height` (ij1's own field,
`ImageWindow.java:35`), the `selectors` list `_place` lays out, and the two
no-op hooks below.

**The no-ops are the transcription, not a gap.** ij1 guards its slider calls with
`win instanceof StackWindow` (`ImagePlus.java:216,235,2010`); here the base class
simply does nothing, which is the same branch reached the same way. A plain image
has no sliders to grey out and no selector to move, so *doing nothing* is the
correct behaviour rather than an unimplemented one — and it means the marshalled
connection can stay in one place.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from pyfiji.ij1 import fonts, image_plus, image_window
from pyfiji.ij1.ij import IJ
from pyfiji.ui.canvas import Canvas
from pyfiji.ui.command_thread import marshal
from pyfiji.ui.fonts import ij_font


class ImageWindow(QWidget):
    def __init__(self, app, imp):
        super().__init__()
        self.app = app
        self.imp = imp
        #: ImageWindow.java:35 — set by `StackWindow.addScrollbars` through
        #: `set_slider_height`, and 0 for a window that has no band.
        self.slider_height = 0
        #: The non-canvas components `ImageLayout` stacks below the image. Empty
        #: here; `StackWindow` fills it. The layout is ij1's *shared* one — it knows
        #: nothing about stacks — so the loop belongs on this class.
        self.selectors = []
        # ij1's `running2` (`ImageWindow.java:58`) is **not** here: it moved to the
        # `ImagePlus`, because `Animator`'s loop condition has to read it from `ij1/`.
        # `paintEvent` reads `imp.animating` for the subtitle branch that ij1 reads
        # `running2` for (`:323`). See `ImagePlus.set_animate`.
        self.canvas = Canvas(self, imp)
        self.canvas.setParent(self)
        iw, ih = imp.width, imp.height
        scr = QApplication.primaryScreen().availableGeometry()
        mag = image_window.initial_mag(iw, ih, scr.width(), scr.height())
        self.canvas.mag = mag
        self.canvas.fit(int(iw * mag), int(ih * mag))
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
        m.animate.connect(self._animate_changed)
        self.refresh()

    # -- ImageWindow.setSliderHeight, ImageWindow.java:738-740 -------------
    def set_slider_height(self, height):
        """The band's total, pushed here by `StackWindow.addScrollbars` (`:111-113`).

        ij1 uses this field for exactly one thing — reserving the band's height in
        `setLocationAndSize`'s zoom-fit (`ImageWindow.java:220`) — and it is 0 every
        time that runs, because `StackWindow` calls `super()` before
        `addScrollbars`. See `ij1/image_window.initial_mag`'s docstring. Here it is
        what `_place` adds to the window height, which is the use ij1 gets from
        `ImageLayout` recomputing the same sum.
        """
        self.slider_height = height

    def _repainted(self, imp):
        """`ImagePlus.repaintWindow`'s far end. One signal, every window."""
        if imp is self.imp:
            self.image_changed()

    def _sliders_enabled(self, imp, enabled):
        """`ImagePlus.java:216,235`'s **false** branch: not a StackWindow.

        Locking an image greys its slice sliders out and unlocking restores them, so
        a stack being converted *looks* busy rather than merely being unresponsive.
        A plain image has none, so ij1's `win instanceof StackWindow` skips it — and
        so does this. `StackWindow` overrides.
        """

    def update_slice_selector(self):
        """`ImagePlus.java:2010`'s **false** branch, for the same reason."""

    def _animate_changed(self, imp, animating):
        """`StackWindow.setAnimate`'s `animationSelector!=null` **false** branch.

        A plain image cannot animate — `Animator` refuses one outright
        (`Animator.java:26-27,31-38`) — so there is no icon to repaint.
        """

    def image_changed(self):
        """A command has altered the image: re-read type, pixels and subtitle."""
        self.update_slice_selector()
        self.canvas.refresh_pixels()
        self.refresh()

    def _place(self):
        """`ImageLayout.preferredLayoutSize` and `moveComponents`, in client coords.

        The canvas goes at `insets.left+hgap, insets.top+vgap`, where `insets.top`
        ALREADY includes the 11 px text gap — the info line is not a widget, so it
        does not participate in the layout. PyFiji's window is frameless, so the
        side insets contribute nothing and `insets.top` contributes only `textGap`.
        """
        cw, ch = self.canvas.width(), self.canvas.height()
        self.canvas.move(image_window.HGAP,
                         image_window.TEXT_GAP + image_window.VGAP)
        heights = [s.height() for s in self.selectors]
        for sel, y in zip(self.selectors,
                          image_window.selector_origins(ch, heights)):
            sel.setGeometry(image_window.HGAP, y,
                            image_window.selector_width(cw), sel.height())
        self.resize(cw + 2 * image_window.HGAP,
                    image_window.window_height(ch, self.slider_height))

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
                                          imp.stack_size(), imp.current_slice,
                                          imp.short_slice_label(),
                                          imp.animating))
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
