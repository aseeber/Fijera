"""The Qt adapter for `pyfiji.painter.Painter`.

Small, and deliberately so: everything it does is translate Java drawing
semantics into Qt calls. Qt turned out to need almost no correction — its integer
`drawRect`/`drawEllipse` overloads already use java.awt's corner-to-corner
convention, spanning w+1 pixels. That one-to-one mapping is part of why Qt won
the bake-off; the wx adapter needed a +1 on every rectangle and every line.
"""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygon

from pyfiji.ui.fonts import ij_font


class QtPainter:
    """Wraps a live QPainter. Cheap to construct — one per paintEvent is fine."""

    def __init__(self, qp: QPainter):
        self.qp = qp
        self._c = QColor(0, 0, 0)

    def set_antialias(self, on):
        """Qt is the only bake-off candidate that could switch this per
        primitive, which is exactly what Java2D's ANTIALIAS_ON plus the default
        STROKE_NORMALIZE produces: crisp 1 px bevels and smoothed diagonal icon
        strokes in the same pass."""
        self.qp.setRenderHint(QPainter.Antialiasing, on)

    def set_color(self, rgb):
        self._c = QColor(*rgb)
        self.qp.setPen(QPen(self._c, 1))
        self.qp.setBrush(self._c)

    def fill_rect(self, x, y, w, h):
        self.qp.fillRect(x, y, w, h, self._c)

    def draw_line(self, x1, y1, x2, y2):
        self.qp.drawLine(x1, y1, x2, y2)

    def draw_rect(self, x, y, w, h):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawRect(x, y, w, h)
        self.qp.setBrush(self._c)

    def draw_oval(self, x, y, w, h):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawEllipse(x, y, w, h)
        self.qp.setBrush(self._c)

    def draw_polyline(self, pts):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawPolyline(QPolygon([QPoint(x, y) for x, y in pts]))
        self.qp.setBrush(self._c)

    def fill_polygon(self, pts):
        self.qp.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))

    def set_font(self, pixel_size, bold=False):
        # ij_font, never QFont(family, size): the latter reads size as points.
        self.qp.setFont(ij_font(pixel_size, bold=bold))

    def draw_string(self, s, x, y):
        # Qt's drawText(x, y, s) takes a baseline, same as java.awt drawString.
        self.qp.drawText(x, y, s)
