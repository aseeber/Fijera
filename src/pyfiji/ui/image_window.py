"""SCAFFOLDING — one image's window, standing in for ij.gui.ImageWindow."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from pyfiji.ij1 import fonts, image_plus, image_window
from pyfiji.ui.canvas import Canvas
from pyfiji.ui.fonts import ij_font


class ImageWindow(QWidget):
    def __init__(self, app, img16, name):
        super().__init__()
        self.app = app
        self.name = name
        self.canvas = Canvas(self, img16)
        self.canvas.setParent(self)
        ih, iw = img16.shape
        scr = QApplication.primaryScreen().availableGeometry()
        mag = image_window.initial_mag(iw, ih, scr.width(), scr.height())
        self.canvas.mag = mag
        self.canvas.fit(int(iw * mag), int(ih * mag))
        self._place()
        self.setStyleSheet(
            f"background-color: rgb{image_window.IMAGE_WINDOW_BG};")
        self.refresh()

    def _place(self):
        cw, ch = self.canvas.width(), self.canvas.height()
        # ij1's ImageLayout puts the canvas at insets.left+hgap, insets.top+vgap,
        # where insets.top ALREADY includes the 11 px text gap — the info line is
        # not a widget, so it does not participate in the layout.
        self.canvas.move(image_window.HGAP,
                         image_window.TEXT_GAP + image_window.VGAP)
        self.resize(cw + 2 * image_window.HGAP,
                    ch + image_window.TEXT_GAP + 2 * image_window.VGAP)

    def refresh(self):
        self._place()
        self.setWindowTitle(image_plus.title_bar(self.name, self.canvas.mag))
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
        ih, iw = self.canvas.img16.shape
        qp.drawText(5, image_window.TEXT_GAP,
                    image_window.subtitle(iw, ih, 16))
        c = self.canvas
        if image_window.draws_border(c.width(), c.height()):
            qp.setPen(QColor(*image_window.IMAGE_WINDOW_FG))
            qp.drawRect(c.x() - 1, c.y() - 1, c.width() + 1, c.height() + 1)

    def keyPressEvent(self, e):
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
