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
        self._aa = False

    def set_antialias(self, on):
        """Qt is the only bake-off candidate that could switch this per
        primitive, which is exactly what Java2D's ANTIALIAS_ON plus the default
        STROKE_NORMALIZE produces: crisp 1 px bevels and smoothed diagonal icon
        strokes in the same pass."""
        self._aa = bool(on)
        self.qp.setRenderHint(QPainter.Antialiasing, on)

    def _crisp(self, draw):
        """Run `draw` with antialiasing off, then restore.

        This is STROKE_NORMALIZE. Java2D's default KEY_STROKE_CONTROL snaps thin
        axis-aligned strokes onto the pixel grid even while ANTIALIAS_ON is set,
        so ij1 gets crisp horizontals and smoothed diagonals from a single pass.
        Qt has no equivalent hint: with Antialiasing on it centres a 1 px pen on
        the coordinate, so a horizontal line at y=24 spreads over rows 23 and 24
        at about 60% coverage each.

        Measured, not theorised. ij1's "more modes" triangle renders as pure
        (150,0,0) in `docs/wayfinder/toolbar-fiji-609x31.png`; before this,
        PyFiji drew the same triangle as a four-row smear of 170-209. Every
        axis-aligned line inside the antialiased icon pass had the same problem.
        The bevels escaped it only because draw_toolbar turns antialiasing off
        for that pass entirely.
        """
        if not self._aa:
            draw()
            return
        self.qp.setRenderHint(QPainter.Antialiasing, False)
        try:
            draw()
        finally:
            self.qp.setRenderHint(QPainter.Antialiasing, True)

    def set_color(self, rgb):
        self._c = QColor(*rgb)
        self.qp.setPen(QPen(self._c, 1))
        self.qp.setBrush(self._c)

    def fill_rect(self, x, y, w, h):
        self.qp.fillRect(x, y, w, h, self._c)

    def draw_line(self, x1, y1, x2, y2):
        if x1 == x2 or y1 == y2:
            self._crisp(lambda: self.qp.drawLine(x1, y1, x2, y2))
        else:
            self.qp.drawLine(x1, y1, x2, y2)

    def draw_rect(self, x, y, w, h):
        def go():
            self.qp.setBrush(Qt.NoBrush)
            self.qp.drawRect(x, y, w, h)
            self.qp.setBrush(self._c)
        # Every edge is axis-aligned, so a rectangle is never a diagonal case.
        self._crisp(go)

    def draw_oval(self, x, y, w, h):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawEllipse(x, y, w, h)
        self.qp.setBrush(self._c)

    def fill_oval(self, x, y, w, h):
        self.qp.drawEllipse(x, y, w, h)

    def draw_polyline(self, pts):
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawPolyline(QPolygon([QPoint(x, y) for x, y in pts]))
        self.qp.setBrush(self._c)

    def draw_polygon(self, pts):
        # Qt's drawPolygon closes the path, as java.awt's drawPolygon does; the
        # NoBrush is what makes it an outline rather than fill_polygon.
        self.qp.setBrush(Qt.NoBrush)
        self.qp.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))
        self.qp.setBrush(self._c)

    def fill_polygon(self, pts):
        self.qp.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))

    def set_font(self, pixel_size, bold=False):
        # ij_font, never QFont(family, size): the latter reads size as points.
        self.qp.setFont(ij_font(pixel_size, bold=bold))

    def draw_string(self, s, x, y):
        # Qt's drawText(x, y, s) takes a baseline, same as java.awt drawString.
        self.qp.drawText(x, y, s)
