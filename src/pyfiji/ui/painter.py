"""SCAFFOLDING — the Qt adapter for `pyfiji.painter.Painter`.

Small, and deliberately so: everything it does is translate Java drawing
semantics into Qt calls. Qt turned out to need almost no correction — its integer
`drawRect`/`drawEllipse` overloads already use java.awt's corner-to-corner
convention, spanning w+1 pixels. That one-to-one mapping is part of why Qt won
the bake-off; the wx adapter needed a +1 on every rectangle and every line.

Two real corrections, both found by diffing against Fiji's own pixels rather than
by reading a contract: stroke normalisation (see `_stroke`) and greyscale text
(see `text_antialias_on`).
"""
from contextlib import contextmanager

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygon, QPolygonF

from pyfiji.ui.fonts import ij_font

# Java2D's default is `BasicStroke()`: 1.0 wide, CAP_SQUARE, JOIN_MITER, and it is
# what `STROKE_WIDTH` below stands in for.
#
# **"ij1 never replaces it at gui.scale 1.0" was wrong**, and #38 found the
# exception: `ScrollbarWithLabel.Icon` builds `new BasicStroke((float)(2*SCALE))`
# in a field initialiser (`ScrollbarWithLabel.java:152`) and sets it before every
# animating repaint (`:195`), at every scale. The claim held for the *toolbar* —
# `Toolbar.setStrokeWidth` (`Toolbar.java:303-309`) really does only call setStroke
# when dscale>1.0 — and generalising one surface's rule to "the chrome" is what made
# it false. Hence `set_stroke_width`.
#
# The width is 1.001 rather than 1.0 on purpose. Qt's raster engine has a fast
# path for pens of width <= 1 that lays down one pixel per *scanline* whatever the
# angle: a 45-degree line comes out as two pixels at 44% each, total coverage
# 0.88, where the true geometry of a 1 px-wide stroke at 45 degrees is 1/cos45 =
# 1.414. Any width above 1 goes through the real stroker instead. 1.001 is
# geometrically indistinguishable from 1.0 and escapes the fast path.
#
# CAP_SQUARE is not cosmetic either: the triangle marker's apex is a zero-length
# line (`m(2,2); d(2,2)`, Toolbar.java:481), which renders as a single pixel under
# a square cap and vanishes entirely under a flat one.
STROKE_WIDTH = 1.001


@contextmanager
def text_antialias_on(widget):
    """Paint a widget through an alpha-capable buffer, so Qt renders text in
    greyscale — Java2D's `VALUE_TEXT_ANTIALIAS_ON`.

    **ij1 is subpixel almost everywhere, and this is the exception.**
    `Java2.setAntialiasedText(g, true)` sets `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
    (Java2.java:26 — the greyscale line above it is commented out) and twenty files
    call it, the image window's info line among them. Only five sites ask for
    greyscale, and they name it literally: `Toolbar.java:294`,
    `MultiLineLabel.java:105` (GenericDialog messages, skipped on Linux),
    `ImageCanvas.java:406` (overlay labels, and only when the font is over 12 px),
    `LutViewer.java:50`, `MemoryMonitor.java:50`. So Qt's default subpixel output
    is *correct* for PyFiji's other text and this is opt-in per surface, matching
    ij1's own per-call-site structure. Do not reach for a global switch.

    **A buffer rather than a render hint, because no hint works.** In Qt 6's raster
    engine the glyph format is chosen from the paint device's format, not from
    `QPainter`: `QFont.NoSubpixelAntialias`, `QFont.PreferAntialias` and even
    `setRenderHint(TextAntialiasing, False)` all leave the output byte-identical.
    `Format_ARGB32`, `Format_RGB888` and `Format_Grayscale8` give greyscale;
    `Format_RGB32` and `Format_ARGB32_Premultiplied` give subpixel, and a widget's
    backing store is one of those two. `Grayscale8` also costs 23% of the ink on
    every *stroke*, so `ARGB32` is the one to use.

    Measured on the toolbar against `docs/wayfinder/toolbar-fiji-609x31.png`: the
    `>>` glyphs go from 91 colour-fringed pixels to none and from +6.2% ink to
    -0.3%, the Developer slot's ink extent becomes exact, and every non-text pixel
    including all 2318 bevel pixels is unchanged. One full repaint of the 609x31
    strip goes from 2.07 ms to 2.24 ms.

    **The comparison must run through this same path.** Rendering the *diff* into
    an ARGB32 image while the widget keeps painting into its backing store would
    make the test pass while the screen still fringed. `tools/toolbar_diff.py`
    grabs the real widget for exactly that reason.
    """
    dpr = widget.devicePixelRatioF()
    buf = QImage(QSize(round(widget.width() * dpr), round(widget.height() * dpr)),
                 QImage.Format_ARGB32)
    buf.setDevicePixelRatio(dpr)
    buf.fill(0)
    qp = QPainter(buf)
    try:
        yield qp
    finally:
        qp.end()
        out = QPainter(widget)
        out.drawImage(QPoint(0, 0), buf)
        out.end()


class QtPainter:
    """Wraps a live QPainter. Cheap to construct — one per paintEvent is fine."""

    def __init__(self, qp: QPainter, *, color_resolver=None):
        self.qp = qp
        # `(rgb, aa) -> rgb`, or None for the classic palette (zero overhead, same
        # pixels). `pyfiji.ui.theme` supplies one for the dark theme.
        self._color_resolver = color_resolver
        self._c = QColor(0, 0, 0)
        self._aa = False
        self._w = STROKE_WIDTH

    def set_antialias(self, on):
        """ij1 turns KEY_ANTIALIASING on for the whole toolbar pass
        (Toolbar.java:293-294) and still gets crisp bevels, because Java2D's
        default KEY_STROKE_CONTROL is STROKE_NORMALIZE. `_stroke` is how that is
        reproduced, so callers toggle this to say *what kind of geometry* they are
        drawing, not to work around a rasteriser."""
        self._aa = bool(on)
        self.qp.setRenderHint(QPainter.Antialiasing, on)

    def _stroke(self, normalized, plain):
        """Java2D's STROKE_NORMALIZE, which Qt has no rendering hint for.

        Java2D snaps stroke geometry onto the pixel grid even with ANTIALIAS_ON,
        so one pass gives crisp axis-aligned lines *and* smoothed diagonals. Its
        effect is to centre a 1 px stroke on pixel centres: an axis-aligned line
        then covers exactly one row, and a 45-degree line covers 0.207/1.000/0.207
        across three columns. Qt centres the pen on the coordinate itself, which
        is a pixel *corner*, so both come out spread across two pixels.

        Adding 0.5 to every coordinate reproduces both halves at once. Measured
        against `docs/wayfinder/toolbar-fiji-609x31.png`: the Line tool's diagonal
        matches Java2D within +/-1 per channel, including the two 4%-coverage
        pixels its square cap leaves past the endpoint.

        Only the antialiased path needs it. With antialiasing off, integer
        coordinates and a width-1 pen already match Java2D exactly — all 20 bevel
        frames are pixel-identical to Fiji's — so that path is left alone.
        """
        if not self._aa:
            plain()
            return
        pen = QPen(self._c, self._w)
        pen.setJoinStyle(Qt.MiterJoin)      # Qt defaults to Bevel, Java to Miter
        pen.setCapStyle(Qt.SquareCap)       # Qt's default too, and load-bearing:
        # a 2-wide square cap inks one pixel past each endpoint, which is what makes
        # the animating icon's bars span rows 2-12 from a line drawn 3 to 11.
        self.qp.setPen(pen)
        try:
            normalized()
        finally:
            self.qp.setPen(QPen(self._c, 1))

    def set_stroke_width(self, width):
        """`setStroke(new BasicStroke(width))`. `_stroke` applies it.

        The 1.001 fudge in `STROKE_WIDTH` is only needed for width 1 — Qt's
        one-pixel-per-scanline fast path is what it escapes — so a caller asking for
        2 gets 2 and goes through the real stroker anyway.
        """
        self._w = STROKE_WIDTH if width == 1 else float(width)

    def set_color(self, rgb):
        if self._color_resolver is not None:
            rgb = self._color_resolver(rgb, self._aa)
        self._c = QColor(*rgb)
        self.qp.setPen(QPen(self._c, 1))
        self.qp.setBrush(self._c)

    # -- fills: never normalized. java.awt's fillRect/fillPolygon cover whole
    # -- pixels with no antialiasing, and so do Qt's, so they already agree.
    def fill_rect(self, x, y, w, h):
        self.qp.fillRect(x, y, w, h, self._c)

    def fill_oval(self, x, y, w, h):
        self.qp.drawEllipse(x, y, w, h)

    def fill_polygon(self, pts):
        self.qp.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))

    def fill_path(self, pts):
        # `fillPath` and not `drawPolygon`: the latter uses the pen as well as the
        # brush, so it fills *and* outlines. See the protocol's docstring for what
        # that costs. QPainterPath takes floats, and no 0.5 goes on them.
        path = QPainterPath()
        path.moveTo(QPointF(*pts[0]))
        for x, y in pts[1:]:
            path.lineTo(QPointF(x, y))
        path.closeSubpath()
        self.qp.fillPath(path, self._c)

    # -- strokes: normalized when antialiasing is on.
    def draw_line(self, x1, y1, x2, y2):
        self._stroke(
            lambda: self.qp.drawLine(QPointF(x1 + .5, y1 + .5),
                                     QPointF(x2 + .5, y2 + .5)),
            lambda: self.qp.drawLine(x1, y1, x2, y2))

    def draw_rect(self, x, y, w, h):
        # The normalized path must build a QRectF explicitly: PySide6 resolves
        # drawRect(float, float, float, float) to the *integer* overload, which
        # silently drops the 0.5 and smears every edge over two rows. Caught when
        # slot 0 regressed from an exact match.
        self._stroke(lambda: self._outline(lambda: self.qp.drawRect(
                                 QRectF(x + .5, y + .5, w, h))),
                     lambda: self._outline(lambda: self.qp.drawRect(x, y, w, h)))

    def draw_oval(self, x, y, w, h):
        self._stroke(lambda: self._outline(lambda: self.qp.drawEllipse(
                                 QRectF(x + .5, y + .5, w, h))),
                     lambda: self._outline(lambda: self.qp.drawEllipse(x, y, w, h)))

    def draw_polyline(self, pts):
        self._stroke(lambda: self._outline(lambda: self.qp.drawPolyline(
                                 self._polyf(pts))),
                     lambda: self._outline(lambda: self.qp.drawPolyline(
                                 self._poly(pts))))

    def draw_polygon(self, pts):
        # Qt's drawPolygon closes the path, as java.awt's drawPolygon does; the
        # NoBrush is what makes it an outline rather than fill_polygon.
        self._stroke(lambda: self._outline(lambda: self.qp.drawPolygon(
                                 self._polyf(pts))),
                     lambda: self._outline(lambda: self.qp.drawPolygon(
                                 self._poly(pts))))

    def _outline(self, draw):
        self.qp.setBrush(Qt.NoBrush)
        draw()
        self.qp.setBrush(self._c)

    @staticmethod
    def _poly(pts):
        return QPolygon([QPoint(x, y) for x, y in pts])

    @staticmethod
    def _polyf(pts):
        return QPolygonF([QPointF(x + .5, y + .5) for x, y in pts])

    def set_font(self, pixel_size, bold=False):
        # ij_font, never QFont(family, size): the latter reads size as points.
        self.qp.setFont(ij_font(pixel_size, bold=bold))

    def draw_string(self, s, x, y):
        # Qt's drawText(x, y, s) takes a baseline, same as java.awt drawString.
        # No 0.5 offset: text positioning is the font engine's, not the stroker's.
        self.qp.drawText(x, y, s)

    def draw_round_rect(self, x, y, w, h, arc_w, arc_h):
        """`Graphics.drawRoundRect`, normalized when antialiasing is on."""
        self._stroke(
            lambda: self._outline(lambda: self.qp.drawRoundedRect(
                QRectF(x + 0.5, y + 0.5, w, h), arc_w / 2.0, arc_h / 2.0)),
            lambda: self._outline(lambda: self.qp.drawRoundedRect(
                x, y, w, h, arc_w / 2.0, arc_h / 2.0)),
        )

    def fill_round_rect(self, x, y, w, h, arc_w, arc_h):
        """`Graphics.fillRoundRect` with no outline stroke."""
        old_pen = self.qp.pen()
        self.qp.setPen(Qt.NoPen)
        try:
            self.qp.drawRoundedRect(QRectF(x, y, w, h), arc_w / 2.0, arc_h / 2.0)
        finally:
            self.qp.setPen(old_pen)

    def draw_image(self, src_argb, sx1, sy1, dw, dh, opacity=1.0):
        """Alpha-composite an `0xAARRGGBB` `uint32` array onto `self.qp`."""
        arr = np.ascontiguousarray(src_argb, dtype=np.uint32)
        h, w = arr.shape[:2]
        qimg = QImage(arr.data, w, h, w * 4, QImage.Format_ARGB32).copy()
        old_opacity = self.qp.opacity()
        self.qp.setOpacity(old_opacity * opacity)
        try:
            self.qp.drawImage(QRectF(sx1, sy1, dw, dh), qimg)
        finally:
            self.qp.setOpacity(old_opacity)
