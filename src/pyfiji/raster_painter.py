"""NOT A TRANSCRIPTION — a `Painter` that draws into an ARGB raster instead of at a toolkit.

The third implementation of `pyfiji.painter.Painter`, beside `pyfiji.ui.painter.QtPainter`
and the tests' `RecordingPainter`, and the only one whose output is **pixels a command
returns** rather than pixels a viewer looks at. `ImagePlus.flatten` is its one caller:
`ImagePlus.java:3231-3232` makes a `TYPE_INT_ARGB` `BufferedImage` and takes its
`Graphics2D`, and this class is that pair.

So this is the one place `pyfiji.ij1` names a Painter implementation, which `painter.py`'s
seam otherwise forbids. It is not an exception to the rule: ij1's own `flatten` names
`BufferedImage` and `Graphics2D` in its own body, and a transcription that hid the
construction would be hiding a statement rather than an adapter.

WHAT IT DRAWS, AND WHY THE REST RAISES
======================================

`flatten` sets `KEY_ANTIALIASING` to ON (`antialiasRendering` defaults to `true`,
`ImagePlus.java:99`) and leaves `KEY_STROKE_CONTROL` at Java2D's default, which is
`STROKE_NORMALIZE`. **The two together are what decide whether a shape is reproducible**,
and `docs/wayfinder/flatten-reference.tsv`'s `java2d` group measures the answer one
primitive at a time rather than reasoning about it ([#526](https://github.com/aseeber/PyFiji/issues/526)):

| primitive          | colours, AA off | colours, AA on | reproducible |
| ------------------ | --------------- | -------------- | ------------ |
| `drawRect`         | 2               | **2**          | yes          |
| `fillRect`         | 2               | **2**          | yes          |
| axis-aligned line  | 2               | **2**          | yes          |
| `BasicStroke(3)`   | 2               | **2**          | yes          |
| `BasicStroke(2)`   | 2               | 8              | no           |
| 45° line           | 2               | 7              | no           |
| any other line     | 2               | 18             | no           |
| `drawOval`         | 2               | 14             | no           |
| `drawPolygon`      | 2               | 44             | no           |
| `drawRoundRect`    | 2               | 9              | no           |
| `drawString`       | 2               | 32             | no           |

Two colours means every drawn pixel is the pen colour at full coverage — integer drawing
reproduces it exactly, and the measurement says the antialiased result is **byte-identical
to the un-antialiased one**, which is `STROKE_NORMALIZE` snapping a thin axis-aligned
stroke back onto pixel centres. More than two means Java2D blended coverage into the
result, and reproducing that would mean reproducing Java2D's rasteriser.

The odd/even split on stroke width is the same mechanism seen from the other side: an odd
width centres on a pixel and an even one centres on a pixel *boundary*, so
`BasicStroke(2)` straddles and blends where `BasicStroke(3)` does not.

Every primitive in the right-hand column raises `NotTranscribed`, and it raises **where
Java2D would have drawn** rather than ahead of time. That costs nothing, because the buffer
is a local of `flatten`: an exception discards it whole, so there is no half-inked image for
anybody to see — which is the hazard #527 paid for by asking `getMask()` before a blit
rather than during one, and is not a hazard here for a reason worth writing down rather
than re-deriving.
"""
from __future__ import annotations

import numpy as np

from pyfiji.painter import Painter

#: `java.awt.image.BufferedImage.TYPE_INT_ARGB`'s opaque alpha. `ColorProcessor` drops the
#: byte again at the other end (`ColorProcessor.java:30-41`), so it is carried rather than
#: used: a raster that never writes it would still answer every question this class is
#: asked, and would stop being a transcription of `:3231`.
OPAQUE = 0xFF000000


def _not_transcribed(what: str, measured: str):
    from pyfiji.ij1.shortfall import NotTranscribed

    return NotTranscribed(
        f"Java2D's antialiased coverage of {what} is not transcribed. "
        f"ImagePlus.flatten:3233-3234 sets KEY_ANTIALIASING to ON and leaves "
        f"KEY_STROKE_CONTROL at STROKE_NORMALIZE, and under those two hints "
        f"docs/wayfinder/flatten-reference.tsv measures {measured} -- a blended edge, "
        f"not a pen colour at full coverage, so reproducing it means reproducing "
        f"Java2D's rasteriser rather than its coordinates")


class RasterPainter(Painter):
    """`(Graphics2D)new BufferedImage(w, h, TYPE_INT_ARGB).getGraphics()`.

    `buffer` is `(h, w)` uint32 packed `0xAARRGGBB`, which is the layout
    `color_processor` already reads and writes, so `flatten`'s last statement is a
    constructor call and not a conversion.
    """

    def __init__(self, width: int, height: int, buffer=None):
        self.width = int(width)
        self.height = int(height)
        if buffer is None:
            buffer = np.zeros((self.height, self.width), dtype=np.uint32)
        self.buffer = buffer
        #: `Graphics.setColor`'s default is the component's foreground; every caller here
        #: sets one before drawing, and black is what an unset `Graphics` over a fresh
        #: `BufferedImage` reports.
        self._rgb = (0, 0, 0)
        #: `Graphics2D.setStroke(new BasicStroke())` — 1.0 wide (`painter.py`'s note on the
        #: cap and join, which only matters once a width other than 1 is drawn).
        self._stroke_width = 1
        #: Recorded and never read: the measurement above is that both settings produce the
        #: same bytes for every primitive this class implements, so honouring the flag
        #: would mean honouring it by doing nothing differently. Kept so a caller can be
        #: asserted to have set it, which `tests/test_flatten.py` does.
        self.antialias = False

    # -- state -------------------------------------------------------------
    def set_antialias(self, on: bool) -> None:
        self.antialias = bool(on)

    def set_color(self, rgb) -> None:
        self._rgb = (int(rgb[0]), int(rgb[1]), int(rgb[2]))

    def set_stroke_width(self, width: float) -> None:
        """`Graphics2D.setStroke(new BasicStroke(width))`, odd integers only.

        An even width is refused rather than approximated, because the measurement is that
        it is the case Java2D blends: `BasicStroke(2)` over `drawRect(4,4,8,8)` is 8
        colours with antialiasing on against 2 with it off, where `BasicStroke(3)` is 2
        either way.
        """
        if float(width) != int(width) or int(width) % 2 == 0:
            raise _not_transcribed(
                f"a {width} pixel stroke",
                "8 distinct colours for BasicStroke(2) against 2 for BasicStroke(3)")
        self._stroke_width = int(width)

    def set_font(self, pixel_size: int, bold: bool = False) -> None:
        raise _not_transcribed("a glyph", "32 distinct colours for drawString")

    # -- the primitives that reproduce --------------------------------------
    def fill_rect(self, x: int, y: int, w: int, h: int) -> None:
        """`Graphics.fillRect` — exactly `w` x `h` device pixels, clipped to the raster."""
        self._fill(int(x), int(y), int(w), int(h))

    def draw_rect(self, x: int, y: int, w: int, h: int) -> None:
        """`Graphics.drawRect` — the outline of a `w+1` x `h+1` box.

        With a stroke wider than one the band is centred on that outline, which is what
        makes the reproducible widths the odd ones: `BasicStroke(k)` over `drawRect(x,y,w,h)`
        inks the `(w+k) x (h+k)` box at `(x-(k-1)/2, y-(k-1)/2)` minus the `(w-k) x (h-k)`
        box inside it — 96 pixels for `k=3` on an 8x8 rectangle, which is what the
        `java2d/on/stroke3` row records.
        """
        x, y, w, h = int(x), int(y), int(w), int(h)
        k = self._stroke_width
        half = (k - 1) // 2
        ox, oy = x - half, y - half
        ow, oh = w + k, h + k
        ix, iy = x + half + 1, y + half + 1
        iw, ih = w - k, h - k
        if iw <= 0 or ih <= 0:
            self._fill(ox, oy, ow, oh)
            return
        self._fill(ox, oy, ow, k)                             # top band
        self._fill(ox, iy + ih, ow, k)                        # bottom band
        self._fill(ox, iy, k, ih)                             # left band
        self._fill(ix + iw, iy, k, ih)                        # right band

    def draw_line(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """`Graphics.drawLine`, inclusive of both endpoints, axis-aligned only."""
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        if x1 != x2 and y1 != y2:
            raise _not_transcribed(
                f"the line ({x1},{y1})-({x2},{y2})",
                "7 distinct colours for a 45 degree line and 18 for any other slope, "
                "against 2 for an axis-aligned one")
        if y1 == y2:
            lo, hi = min(x1, x2), max(x1, x2)
            self._fill(lo, y1, hi - lo + 1, 1)
        else:
            lo, hi = min(y1, y2), max(y1, y2)
            self._fill(x1, lo, 1, hi - lo + 1)

    # -- the primitives that do not ------------------------------------------
    def draw_oval(self, x: int, y: int, w: int, h: int) -> None:
        raise _not_transcribed("an ellipse", "14 distinct colours for drawOval")

    def fill_oval(self, x: int, y: int, w: int, h: int) -> None:
        raise _not_transcribed("an ellipse", "14 distinct colours for drawOval")

    def draw_polyline(self, pts) -> None:
        raise _not_transcribed("a polyline", "44 distinct colours for drawPolygon")

    def draw_polygon(self, pts) -> None:
        raise _not_transcribed("a polygon", "44 distinct colours for drawPolygon")

    def fill_polygon(self, pts) -> None:
        raise _not_transcribed("a polygon", "44 distinct colours for drawPolygon")

    def fill_path(self, pts) -> None:
        raise _not_transcribed("a path", "44 distinct colours for drawPolygon")

    def draw_string(self, s: str, x: int, y: int) -> None:
        raise _not_transcribed("a glyph", "32 distinct colours for drawString")

    # -- the one write --------------------------------------------------------
    def _fill(self, x: int, y: int, w: int, h: int) -> None:
        """Every primitive above lands here, so the clip is written once.

        `java.awt.Graphics` clips to the device silently — `rect-edge` is the specimen,
        a `Roi(0,0,16,16)` whose `drawRect` spans 17 pixels on a 16 pixel image and whose
        measured ink is **31** rather than 64: the right column and the bottom row fall off
        and the left column and the top row do not.
        """
        if w <= 0 or h <= 0:
            return
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        r, g, b = self._rgb
        self.buffer[y0:y1, x0:x1] = OPAQUE | (r << 16) | (g << 8) | b
