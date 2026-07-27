"""SCAFFOLDING — the image canvas, standing in for ij.gui.ImageCanvas.

Paints one 2D slice at a time. That is not a simplification pending a data model:
ij1's canvas paints a single slice by construction — ImagePlus.getImage() returns
the current slice even for a hyperstack — so this contract survived the data model
arriving (ADR 0007) and survives the type changing under it (#29).

**It takes an `ImagePlus`, not an array.** It used to take a bare `uint16` plane,
which was fine while nothing could change an image's type; `Image ▸ Type ▸ 8-bit`
can, so the canvas has to be able to ask what type it is now. The bytes to draw
come from `imp.display_plane()`, which does the per-type dispatch in the
transcription layer.
"""
import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from pyfiji.ij1 import image_canvas, roi
from pyfiji.ui.painter import QtPainter


class Canvas(QWidget):
    def __init__(self, win, imp):
        super().__init__()
        self.win = win
        self.imp = imp
        self.ih, self.iw = imp.height, imp.width
        self.mag = 1.0
        self.src = [0, 0, self.iw, self.ih]
        self.roi = None                       # image coords (x, y, w, h)
        self._drag_from = None
        self._qimg = None
        self._rebuild()
        self.setMouseTracking(True)

    def _rebuild(self):
        """Rebuild the drawn bytes from the image's current type and range.

        For 16-bit this is a LUT rewrite and never a pixel change (trap #2) — the
        source samples are untouched, so widening the range recovers everything.
        **After a conversion it is a pixel change**, because the conversion already
        rewrote the samples; that is the whole point of `Image ▸ Type ▸ 8-bit` and
        why this has to be re-run rather than merely repainted.
        """
        disp = np.ascontiguousarray(self.imp.display_plane())
        self._disp = disp                     # keep the buffer alive for QImage
        self._qimg = QImage(disp.data, self.iw, self.ih, disp.strides[0],
                            QImage.Format_Grayscale8)

    def refresh_pixels(self):
        """Re-read the image after a command changed it, and repaint."""
        self.ih, self.iw = self.imp.height, self.imp.width
        self._rebuild()
        self.update()

    def fit(self, dst_w, dst_h):
        self.setFixedSize(dst_w, dst_h)

    def paintEvent(self, _):
        qp = QPainter(self)
        # Smooth zooming OUT, nearest-neighbour zooming IN, nothing at 1.0.
        if self.mag < 1.0 and image_canvas.SMOOTH_BELOW_1X:
            qp.setRenderHint(QPainter.SmoothPixmapTransform, True)
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        qp.drawImage(QRect(0, 0, dw, dh), self._qimg, QRect(sx, sy, sw, sh))
        if self.roi:
            # Antialiasing MUST be off here. A 1 px axis-aligned line on integer
            # coordinates straddles two pixel rows at 50% each, and #FFFF00 at
            # 50% coverage renders as olive rather than yellow.
            qp.setRenderHint(QPainter.Antialiasing, False)
            rx, ry, rw, rh = self.roi
            roi.draw_roi(QtPainter(qp),
                         image_canvas.screen_x(sx, rx, self.mag),
                         image_canvas.screen_x(sy, ry, self.mag),
                         int(rw * self.mag), int(rh * self.mag), self.mag)
        if sw < self.iw or sh < self.ih:
            self._zoom_indicator(qp)

    def _zoom_indicator(self, qp):
        """ImageCanvas.drawZoomIndicator — a 64 px box in the top-left showing
        which part of the image the canvas is looking at."""
        size = 64
        w = int(size * self.iw / max(self.iw, self.ih))
        h = int(size * self.ih / max(self.iw, self.ih))
        qp.setPen(QPen(QColor(128, 128, 128), 1))
        qp.setBrush(Qt.NoBrush)
        qp.drawRect(10, 10, w, h)
        sx, sy, sw, sh = self.src
        qp.setPen(QPen(QColor(*roi.ROI_COLOR), 1))
        qp.drawRect(10 + int(w * sx / self.iw), 10 + int(h * sy / self.ih),
                    max(1, int(w * sw / self.iw)), max(1, int(h * sh / self.ih)))

    # -- interaction ------------------------------------------------------
    def zoom(self, factor_up, cx=None, cy=None):
        new = (image_canvas.higher_zoom(self.mag) if factor_up
               else image_canvas.lower_zoom(self.mag))
        if new == self.mag:
            return
        cx = self.width() // 2 if cx is None else cx
        cy = self.height() // 2 if cy is None else cy
        ox = image_canvas.off_screen_x(self.src[0], cx, self.mag)
        oy = image_canvas.off_screen_x(self.src[1], cy, self.mag)
        self.mag = new
        self.src = list(image_canvas.adjust_source_rect(
            new, ox, oy, self.width(), self.height(), self.iw, self.ih))
        self.win.refresh()
        self.update()

    def pan(self, dx, dy):
        self.src[0] = max(0, min(self.src[0] + dx, self.iw - self.src[2]))
        self.src[1] = max(0, min(self.src[1] + dy, self.ih - self.src[3]))
        self.update()

    def wheelEvent(self, e):
        # ImageWindow.java:646-685 — ctrl or shift zooms, otherwise it pans.
        rot = -1 if e.angleDelta().y() > 0 else 1
        if e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            self.zoom(rot < 0, e.position().x(), e.position().y())
        else:
            self.pan(0, rot * max(self.ih // 200, 1))

    def mousePressEvent(self, e):
        self._drag_from = (
            image_canvas.off_screen_x2(self.src[0], e.position().x(), self.mag),
            image_canvas.off_screen_x2(self.src[1], e.position().y(), self.mag))

    def mouseMoveEvent(self, e):
        ox = image_canvas.off_screen_x(self.src[0], e.position().x(), self.mag)
        oy = image_canvas.off_screen_x(self.src[1], e.position().y(), self.mag)
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            self.win.app.set_status(
                f"x={ox}, y={oy}, value={self.imp.plane()[oy, ox]}")
        if self._drag_from and (e.buttons() & Qt.LeftButton):
            x0, y0 = self._drag_from
            x1 = image_canvas.off_screen_x2(self.src[0], e.position().x(), self.mag)
            y1 = image_canvas.off_screen_x2(self.src[1], e.position().y(), self.mag)
            self.roi = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            self.update()

    def mouseReleaseEvent(self, _):
        self._drag_from = None
