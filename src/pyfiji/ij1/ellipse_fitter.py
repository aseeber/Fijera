"""TRANSCRIPTION — ij/process/EllipseFitter.java, best-fitting ellipse and moments.

Best-fitting ellipse of concentration (Bob Rodieck) equating second-order central
moments of an ROI (or its mask) with area equalization.
"""
from __future__ import annotations

import math

import numpy as np

HALFPI = 1.5707963267949  # EllipseFitter.java:69


class EllipseFitter:
    """`ij.process.EllipseFitter`, `EllipseFitter.java:67-344`."""

    def __init__(self) -> None:
        self.x_center = 0.0
        self.y_center = 0.0
        self.major = 0.0
        self.minor = 0.0
        self.angle = 0.0
        self.theta = 0.0
        self.x_coordinates = None
        self.y_coordinates = None
        self.n_coordinates = 0
        self.bit_count = 0
        self.xsum = 0.0
        self.ysum = 0.0
        self.x2sum = 0.0
        self.y2sum = 0.0
        self.xysum = 0.0
        self.n = 0.0
        self.xm = 0.0
        self.ym = 0.0
        self.u20 = 0.0
        self.u02 = 0.0
        self.u11 = 0.0
        self.record = False
        self._mask = None
        self._left = 0
        self._top = 0
        self._width = 0
        self._height = 0

    def fit(self, plane, stats=None, rect=None, mask=None) -> None:
        """`EllipseFitter.fit(ImageProcessor, ImageStatistics)`, `:110-119`."""
        from pyfiji.ij1 import image_processor

        left, top, width, height = image_processor.set_roi(plane, rect)
        self._left = left
        self._top = top
        self._width = width
        self._height = height
        if mask is None:
            self._mask = None
        else:
            keep = image_processor.set_roi_mask(plane, rect, mask)
            arr = None if keep is None else np.asarray(keep)
            self._mask = arr if (arr is not None and arr.shape == (height, width)) else None
        self._get_ellipse_param()

    def _get_ellipse_param(self) -> None:
        """`getEllipseParam()`, `:121-190`."""
        sqrt_pi = 1.772453851                                       # :122
        if self._mask is None:                                     # :126-141
            self.major = (self._width * 2) / sqrt_pi
            self.minor = (self._height * 2) / sqrt_pi
            self.angle = 0.0
            self.theta = 0.0
            if self.major < self.minor:
                self.major, self.minor = self.minor, self.major
                self.angle = 90.0
                self.theta = math.pi / 2.0
            self.x_center = self._left + self._width / 2.0
            self.y_center = self._top + self._height / 2.0
            return

        self._compute_sums()                                        # :143
        self._get_moments()                                         # :144
        m4 = 4.0 * abs(self.u02 * self.u20 - self.u11 * self.u11)  # :145
        if m4 < 0.000001:                                           # :146-147
            m4 = 0.000001
        a11 = self.u02 / m4                                         # :148
        a12 = self.u11 / m4                                         # :149
        a22 = self.u20 / m4                                         # :150
        xoffset = self.xm                                           # :151
        yoffset = self.ym                                           # :152

        tmp = a11 - a22                                             # :154
        if tmp == 0.0:                                              # :155-156
            tmp = 0.000001
        self.theta = 0.5 * math.atan(2.0 * a12 / tmp)               # :157
        if self.theta < 0.0:                                        # :158-159
            self.theta += HALFPI
        if a12 > 0.0:                                               # :160-161
            self.theta += HALFPI
        elif a12 == 0.0:                                            # :162-170
            if a22 > a11:
                self.theta = 0.0
                a22, a11 = a11, a22
            elif a11 != a22:
                self.theta = HALFPI
        tmp = math.sin(self.theta)                                  # :171
        if tmp == 0.0:                                              # :172-173
            tmp = 0.000001
        z = a12 * math.cos(self.theta) / tmp                        # :174
        self.major = math.sqrt(1.0 / abs(a22 + z))                  # :175
        self.minor = math.sqrt(1.0 / abs(a11 - z))                  # :176
        denom = math.pi * self.major * self.minor
        scale = math.sqrt(self.bit_count / denom) if denom != 0.0 else float("inf")  # :177
        self.major = self.major * scale * 2.0                       # :178
        self.minor = self.minor * scale * 2.0                       # :179
        self.angle = 180.0 * self.theta / math.pi                   # :180
        if self.angle == 180.0:                                     # :181-182
            self.angle = 0.0
        if self.major < self.minor:                                 # :183-187
            self.major, self.minor = self.minor, self.major
        self.x_center = self._left + xoffset + 0.5                  # :188
        self.y_center = self._top + yoffset + 0.5                   # :189

    def _compute_sums(self) -> None:
        """`computeSums()`, `:192-220`."""
        self.xsum = 0.0
        self.ysum = 0.0
        self.x2sum = 0.0
        self.y2sum = 0.0
        self.xysum = 0.0
        self.bit_count = 0
        mask = self._mask
        if mask is None:
            return
        nz = mask != 0
        xs_all = np.arange(self._width, dtype=np.int64)
        for y in range(self._height):
            row_nz = nz[y]
            if not row_nz.any():
                continue
            row_xs = xs_all[row_nz]
            bitcount_of_line = int(row_xs.size)
            x_sum_of_line = int(row_xs.sum())
            self.x2sum += float((row_xs * row_xs).sum())
            self.xsum += x_sum_of_line
            self.ysum += bitcount_of_line * y
            ye = float(y)
            xe = float(x_sum_of_line)
            self.xysum += xe * ye
            self.y2sum += ye * ye * bitcount_of_line
            self.bit_count += bitcount_of_line

    def _get_moments(self) -> None:
        """`getMoments()`, `:222-241`."""
        if self.bit_count == 0:
            return
        self.x2sum += 0.08333333 * self.bit_count
        self.y2sum += 0.08333333 * self.bit_count
        self.n = float(self.bit_count)
        x1 = self.xsum / self.n
        y1 = self.ysum / self.n
        x2 = self.x2sum / self.n
        y2 = self.y2sum / self.n
        xy = self.xysum / self.n
        self.xm = x1
        self.ym = y1
        self.u20 = x2 - (x1 * x1)
        self.u02 = y2 - (y1 * y1)
        self.u11 = xy - x1 * y1

    def draw_ellipse(self, plane=None, value: float = 0.0, line_width: int = 1):
        """`EllipseFitter.drawEllipse(ImageProcessor)`, `EllipseFitter.java:267-328`."""
        from pyfiji.ij1 import image_processor
        from pyfiji.ij1.image_plus import java_round_to_int

        if self.major == 0.0 and self.minor == 0.0:              # :268-269
            return plane
        xc = java_round_to_int(self.x_center)                     # :270
        yc = java_round_to_int(self.y_center)                     # :271
        max_y = plane.height                                      # :272
        txmin = [0] * max_y                                       # :276
        txmax = [0] * max_y                                       # :277

        sint = math.sin(self.theta)                               # :280
        cost = math.cos(self.theta)                               # :281
        rmajor2 = 1.0 / self._sqr(self.major / 2.0)               # :282
        rminor2 = 1.0 / self._sqr(self.minor / 2.0)               # :283
        g11 = rmajor2 * self._sqr(cost) + rminor2 * self._sqr(sint)   # :284
        g12 = (rmajor2 - rminor2) * sint * cost                   # :285
        g22 = rmajor2 * self._sqr(sint) + rminor2 * self._sqr(cost)   # :286
        k1 = -g12 / g11                                           # :287
        k2 = (self._sqr(g12) - g11 * g22) / self._sqr(g11)        # :288
        k3 = 1.0 / g11                                            # :289
        ymax = int(math.floor(math.sqrt(abs(k3 / k2))))           # :290
        if ymax > max_y:                                          # :291-292
            ymax = max_y
        if ymax < 1:                                              # :293-294
            ymax = 1
        ymin = -ymax                                              # :295
        for y in range(ymax + 1):                                 # :297-303
            rad = k2 * self._sqr(y) + k3
            j2 = math.sqrt(rad) if rad >= 0.0 else math.nan       # :299
            j1 = k1 * y                                           # :300
            txmin[y] = java_round_to_int(j1 - j2)                 # :301
            txmax[y] = java_round_to_int(j1 + j2)                 # :302

        pen = None if self.record else image_processor._Pen(       # :309-327
            plane, image_processor.fill_value(plane, value), line_width
        )

        def _emit(px: int, py: int, *, move: bool = False) -> None:
            if self.record:                                       # :304-307, :312-315, :321-324
                self.x_coordinates[self.n_coordinates] = px
                self.y_coordinates[self.n_coordinates] = py
                self.n_coordinates += 1
            elif move:                                            # :309
                pen.move_to(px, py)
            else:                                                 # :317, :326
                pen.line_to(px, py)

        _emit(xc + txmin[ymax - 1], yc + ymin, move=True)         # :304-309
        for y in range(ymin, ymax):                               # :310-318
            x = txmax[-y] if y < 0 else -txmin[y]                 # :311
            _emit(xc + x, yc + y)                                 # :312-317
        for y in range(ymax, ymin, -1):                           # :319-327
            x = txmin[-y] if y < 0 else -txmax[y]                 # :320
            _emit(xc + x, yc + y)                                 # :321-326
        if self.record:
            return plane
        return plane.like(pen.pixels)

    def make_roi(self, plane=None) -> None:
        """`EllipseFitter.makeRoi(ImageProcessor)`, `EllipseFitter.java:332-340`."""
        if plane is None:
            raise ValueError("plane must not be None")
        self.record = True                                        # :333
        size = plane.height * 3                                   # :334
        self.x_coordinates = [0] * size                           # :335
        self.y_coordinates = [0] * size                           # :336
        self.n_coordinates = 0                                    # :337
        try:
            self.draw_ellipse(plane)                              # :338
        finally:
            self.record = False                                   # :339

    @staticmethod
    def _sqr(x: float) -> float:
        return x * x
