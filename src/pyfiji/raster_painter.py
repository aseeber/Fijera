"""NOT A TRANSCRIPTION — a `Painter` that draws into an ARGB raster instead of at a toolkit.

The third implementation of `pyfiji.painter.Painter`, beside `pyfiji.ui.painter.QtPainter`
and the tests' `RecordingPainter`, and the only one whose output is **pixels a command
returns** rather than pixels a viewer looks at. It has two callers:
`ImagePlus.flatten` (`ImagePlus.java:3231-3232` makes a `TYPE_INT_ARGB` `BufferedImage` and
takes its `Graphics2D`, and this class is that pair) and `LutViewer.run`
(`LutViewer.java:48-49`, an `IJ.getInstance().createImage` and its `Graphics2D`).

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

EVERY ONE OF THOSE REFUSALS IS A PROPERTY OF THE HINT AND NOT OF THE PRIMITIVE
==============================================================================
The table's middle column is `KEY_ANTIALIASING` **ON**, which is `flatten`'s setting and
was the only setting this class had a caller for until
[#622](https://github.com/aseeber/PyFiji/issues/622). Its left-hand column is the same
eleven primitives with the hint OFF, and it reads **2 in every row** — the measurement is
already in the same file and nothing here had ever read it. `LutViewer.java:49-51` takes a
`Graphics2D` and sets exactly one rendering hint, `KEY_TEXT_ANTIALIASING`; `KEY_ANTIALIASING`
keeps Java2D's own default, which is `VALUE_ANTIALIAS_OFF`. So that caller's frame, its 255
polyline segments and its colour bar are all in the left-hand column, **including the
slanted lines `flatten` refuses**, and `antialias` — recorded and never read since #526 —
is the flag that tells the two apart.

What the AA-off arm needs that the AA-on arm never did is a line rasteriser with a slope.
`java2d/off/drawLine-h`, `/drawLine-diag` and `/drawLine-odd` are three measured 16x16
rasters of `drawLine(2,8,13,8)`, `(2,2,13,13)` and `(2,3,13,11)`, and all three are one
pixel per step of the major axis with the minor axis at `Math.round(i*minor/major)` —
`_bresenham` below is that expression and `tests/test_flatten.py` grades it against all
three rather than against an authored list.

**The `drawPolygon` row is three rasterisers and not one**, which is what
`tests/test_raster_painter_polygons_w2.py` measured when `draw_polyline`, `draw_polygon`,
`fill_polygon` and `fill_path` stopped refusing their whole body. With the hint OFF all
four are 2 colours, so:

| primitive                    | what draws here                     | what still refuses      |
| ---------------------------- | ----------------------------------- | ----------------------- |
| `drawPolyline`, `drawPolygon`| `_bresenham` per segment, any slope | AA ON; `BasicStroke(k>1)` on a slanted segment |
| `Graphics2D.fill(Shape)`     | `_fill_spans`, non-zero winding     | AA ON |
| `Graphics.fillPolygon`       | `_fill_spans`, even-odd             | AA ON; a slanted edge either way |

The third row is the finding: `fillPolygon(xs, ys, n)` and `fill(new Polygon(xs, ys, n))`
of the same vertices are **different rasters** — 12 of 400 pixels apart on the triangle
`(3,3),(16,5),(8,17)` with `KEY_ANTIALIASING` OFF — so ij1's `PolygonRoi.java:240` and its
`:281-290` `GeneralPath` are two pipelines, and only the one `fill_path` names is
transcribed. They were measured to agree on every pixel of an axis-aligned polygon, which
is the arm `fill_polygon` draws.

**Text is the one primitive the shape hint does not decide**, and it is the only one here
that is drawn from a table rather than from coordinates. `java2d/off/drawString` is 2
colours like everything else in that column — but it got there because the reference set no
text hint, so Java2D's `VALUE_TEXT_ANTIALIAS_DEFAULT` followed `KEY_ANTIALIASING` down.
`LutViewer.java:50` sets `KEY_TEXT_ANTIALIASING` to the greyscale `VALUE_TEXT_ANTIALIAS_ON`
**explicitly**, so its glyphs are antialiased on a `Graphics2D` whose shapes are not, and
the pair of hints is two flags here rather than one. The 32 colours the table records for
`drawString` on are every one of them a grey (`000000`, `494949`, `a2a2a2`, …, R=G=B in all
32), which is the same measurement from the other end: `flatten` leaves
`KEY_TEXT_ANTIALIASING` at `VALUE_TEXT_ANTIALIAS_DEFAULT`, that follows `KEY_ANTIALIASING`,
and the result is greyscale coverage rather than the `VALUE_TEXT_ANTIALIAS_LCD_HRGB` of
`Java2.java:26` that `ij1/glyph_pixels.txt` measured.

**So both callers resolved to the same table, and
[#629](https://github.com/aseeber/PyFiji/issues/629) measured it**:
`src/pyfiji/ij1/glyph_pixels_grey.txt`, every code point 32..255 at five sizes in two
styles, taken under `jjs` with the two hint settings driven against each other at **0
differing pixels of 1,658,880**. `draw_string` below composites from it and
`fonts.grey_blend` is the compositing rule, which is a formula and not a table — the exact
opposite of `text_blend.txt`'s own finding one rasteriser over, where Java2D gamma-corrects
and nothing fits.
"""
from __future__ import annotations

import math
from itertools import pairwise

import numpy as np

from pyfiji.painter import Painter

#: `java.awt.image.BufferedImage.TYPE_INT_ARGB`'s opaque alpha. `ColorProcessor` drops the
#: byte again at the other end (`ColorProcessor.java:30-41`), so it is carried rather than
#: used: a raster that never writes it would still answer every question this class is
#: asked, and would stop being a transcription of `:3231`.
OPAQUE = 0xFF000000

#: One scanline step of a `ShapeSpanIterator` edge, in 1/65536ths of a pixel — see
#: `RasterPainter._fill_spans` for the measurement that says the accumulator is fixed
#: point at all, and that its slope truncates toward zero.
_FX = 65536


#: The hints a refusal names when the caller is not asked — `flatten`'s, because it was
#: this class's only caller when the sentence was written and it is still the only one that
#: sets `KEY_ANTIALIASING`. A refusal raised from an instance names that instance's hints
#: instead (`RasterPainter.hints`): a sentence citing a statement its own caller never
#: executed is a citation nobody can check, and with two callers that is now reachable.
FLATTEN_HINTS = ("ImagePlus.flatten:3233-3234 sets KEY_ANTIALIASING to ON and leaves "
                 "KEY_STROKE_CONTROL at STROKE_NORMALIZE")


def _not_transcribed(what: str, measured: str, hints: str = FLATTEN_HINTS):
    from pyfiji.ij1.shortfall import NotTranscribed

    return NotTranscribed(
        f"Java2D's antialiased coverage of {what} is not transcribed. "
        f"{hints}, and under those hints "
        f"docs/wayfinder/flatten-reference.tsv measures {measured} -- a blended edge, "
        f"not a pen colour at full coverage, so reproducing it means reproducing "
        f"Java2D's rasteriser rather than its coordinates")


def _bresenham(x1: int, y1: int, x2: int, y2: int):
    """Java2D's un-antialiased `drawLine`, one pixel per step of the major axis.

    Derived from the measurement rather than from `sun.java2d.loops.DrawLine`, because the
    loop is native and the reference is in the tree: `java2d/off/drawLine-h`,
    `/drawLine-diag` and `/drawLine-odd` are 16x16 rasters of `drawLine(2,8,13,8)`,
    `(2,2,13,13)` and `(2,3,13,11)`, and the third is the one with information in it —
    its twelve pixels step `0,1,1,2,3,4,4,5,6,7,7,8` against `Math.round(i*8/11)` of
    `0,1,1,2,3,4,4,5,6,7,7,8`. `(2*i*minor + major) // (2*major)` is that expression in
    integers, half rounding **up**, which is `Math.round`'s rule and not Python's.

    ~~**"The half-integer step is refused rather than guessed."**~~ —
    **[#657](https://github.com/aseeber/PyFiji/issues/657) measured it, and the expression
    above turned out to be the answer already.** A tie needs
    `2*i*minor % (2*major) == major`, which none of the three lines above produces, so this
    raised rather than guessing, and the sentence named the one caller that could not reach
    one: *"`LutViewer`'s polyline steps `dx=1` between consecutive LUT entries, where `i` is
    0 or 1."* `MemoryMonitor`'s plot also steps `dx=1` and reaches a tie on **every segment
    whose vertical delta is even**, because there `dx=1` makes the *y* axis major and `i`
    runs to `|dy|`. One sentence, two callers, opposite conclusions from the same clause —
    the major axis is what differs and the clause did not name it.

    Five specimens in the same table are the answer:

        java2d/off/drawLine-tie       (2,3)-(3,7)    dx=1  dy=4   tie at i=2, step 1
        java2d/off/drawLine-tie-up    (2,11)-(3,7)   dx=1  dy=-4  tie at i=2, step 1
        java2d/off/drawLine-tie-flat  (3,2)-(7,3)    dx=4  dy=1   tie at i=2, step 1
        java2d/off/drawLine-tie-34    (2,2)-(6,5)    dx=4  dy=3   tie at i=2, step 2
        java2d/off/drawLine-tie-neg   (3,3)-(2,7)    dx=-1 dy=4   tie at i=2, step 1

    **The fifth is the only one that decides anything.** The other four have a non-negative
    minor delta, where *round half away from zero* and *round half toward +infinity* agree;
    `drawLine-tie-neg` separates them, and its measured pen is `(3,3) (3,4) (2,5) (2,6)
    (2,7)` — the tie steps **away from zero**. So the rule is a magnitude rounded up and then
    signed, which is what the three lines below already were, and the whole of the fix was
    deleting the guard in front of them.

    Two things did **not** change, and both are why the refusal was right to be narrow.
    `draw_line` still refuses every slanted line while `KEY_ANTIALIASING` is on — the same
    five specimens measure 10 or 11 colours each with the hint on against 2 with it off — and
    the three rows above are byte-identical across the re-measure, so this extends the
    reference rather than correcting it.
    """
    dx, dy = x2 - x1, y2 - y1
    ax, ay = abs(dx), abs(dy)
    major, minor = (ax, ay) if ax >= ay else (ay, ax)
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    points = []
    for i in range(major + 1):
        step = (2 * i * minor + major) // (2 * major)
        if ax >= ay:
            points.append((x1 + sx * i, y1 + sy * step))
        else:
            points.append((x1 + sx * step, y1 + sy * i))
    return points


def _bresenham_clipped(x1: int, y1: int, x2: int, y2: int,
                       min_x: int, max_x: int, min_y: int, max_y: int):
    """`_bresenham` restricted to `[min_x, max_x] x [min_y, max_y]`, in O(visible pixels).

    The result is exactly `[p for p in _bresenham(...) if p is in the box]`, but the
    index range `i` is solved analytically so an off-canvas segment 10**8 long costs
    nothing. Equal endpoints (which `_bresenham` cannot take) give the one pixel or none.
    """
    if min_x > max_x or min_y > max_y:
        return []
    if x1 == x2 and y1 == y2:
        return [(x1, y1)] if min_x <= x1 <= max_x and min_y <= y1 <= max_y else []
    if (max(x1, x2) < min_x or min(x1, x2) > max_x
            or max(y1, y2) < min_y or min(y1, y2) > max_y):
        return []
    dx, dy = x2 - x1, y2 - y1
    ax, ay = abs(dx), abs(dy)
    x_major = ax >= ay
    major, minor = (ax, ay) if x_major else (ay, ax)
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    if x_major:
        m1, sm, lo_m, hi_m = x1, sx, min_x, max_x
        n1, sn, lo_n, hi_n = y1, sy, min_y, max_y
    else:
        m1, sm, lo_m, hi_m = y1, sy, min_y, max_y
        n1, sn, lo_n, hi_n = x1, sx, min_x, max_x
    if sm > 0:
        i_lo, i_hi = lo_m - m1, hi_m - m1
    else:
        i_lo, i_hi = m1 - hi_m, m1 - lo_m
    i_lo, i_hi = max(i_lo, 0), min(i_hi, major)
    if minor == 0:
        if not lo_n <= n1 <= hi_n:
            return []
    else:
        if sn > 0:
            s_lo, s_hi = lo_n - n1, hi_n - n1
        else:
            s_lo, s_hi = n1 - hi_n, n1 - lo_n
        s_lo, s_hi = max(s_lo, 0), min(s_hi, minor)
        if s_lo > s_hi:
            return []
        # step = (2*i*minor + major) // (2*major) is non-decreasing in i.
        i_lo = max(i_lo, -((major - 2 * s_lo * major) // (2 * minor)))
        i_hi = min(i_hi, ((2 * s_hi + 1) * major - 1) // (2 * minor))
    points = []
    for i in range(i_lo, i_hi + 1):
        step = (2 * i * minor + major) // (2 * major)
        if x_major:
            px, py = x1 + sx * i, y1 + sy * step
        else:
            px, py = x1 + sx * step, y1 + sy * i
        if min_x <= px <= max_x and min_y <= py <= max_y:
            points.append((px, py))
    return points


def _flatten_cubic(x0: float, y0: float, x1: float, y1: float,
                   x2: float, y2: float, x3: float, y3: float,
                   flat_sq: float, out: list[tuple[float, float]],
                   depth: int = 0) -> None:
    """De Casteljau subdivision of one cubic Bezier arc to `flat_sq` tolerance."""
    dx, dy = x3 - x0, y3 - y0
    d2 = dx * dx + dy * dy
    if d2 == 0.0:
        f2 = max((x1 - x0) ** 2 + (y1 - y0) ** 2,
                 (x2 - x0) ** 2 + (y2 - y0) ** 2)
    else:
        c1 = (x1 - x0) * dy - (y1 - y0) * dx
        c2 = (x2 - x0) * dy - (y2 - y0) * dx
        f2 = max(c1 * c1, c2 * c2) / d2
    if f2 <= flat_sq or depth >= 10:
        out.append((x3, y3))
        return
    x01, y01 = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    x12, y12 = (x1 + x2) * 0.5, (y1 + y2) * 0.5
    x23, y23 = (x2 + x3) * 0.5, (y2 + y3) * 0.5
    x012, y012 = (x01 + x12) * 0.5, (y01 + y12) * 0.5
    x123, y123 = (x12 + x23) * 0.5, (y12 + y23) * 0.5
    x0123, y0123 = (x012 + x123) * 0.5, (y012 + y123) * 0.5
    _flatten_cubic(x0, y0, x01, y01, x012, y012, x0123, y0123, flat_sq, out, depth + 1)
    _flatten_cubic(x0123, y0123, x123, y123, x23, y23, x3, y3, flat_sq, out, depth + 1)


def _oval_polyline(x: int, y: int, w: int, h: int,
                   flatness: float = 0.5) -> list[tuple[float, float]]:
    """Java2D's 4-arc cubic Bezier approximation of `Ellipse2D(x, y, w, h)`, flattened."""
    k = 0.5522847498307933  # 4 * (sqrt(2) - 1) / 3 (`java.awt.geom.EllipseIterator`)
    pcv = 0.5 + k * 0.5
    ncv = 0.5 - k * 0.5
    ctrl = (
        (1.0, pcv, pcv, 1.0, 0.5, 1.0),
        (ncv, 1.0, 0.0, pcv, 0.0, 0.5),
        (0.0, ncv, ncv, 0.0, 0.5, 0.0),
        (pcv, 0.0, 1.0, ncv, 1.0, 0.5),
    )
    cx, cy = x + float(w), y + 0.5 * h
    pts: list[tuple[float, float]] = [(cx, cy)]
    flat_sq = flatness * flatness
    for c1x, c1y, c2x, c2y, ex, ey in ctrl:
        _flatten_cubic(cx, cy, x + c1x * w, y + c1y * h,
                       x + c2x * w, y + c2y * h, x + ex * w, y + ey * h,
                       flat_sq, pts)
        cx, cy = x + ex * w, y + ey * h
    return pts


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
        #: `RenderingHints.KEY_ANTIALIASING`, and **Java2D's own default is OFF** — which
        #: is what `LutViewer.java:49-51` leaves it at, because that caller sets only the
        #: text hint. `flatten` sets it ON (`ImagePlus.java:3233-3234`). Recorded and never
        #: read until #622, when the second caller arrived: it decides whether a slanted
        #: line is Bresenham or a blend, which is the whole of the table above.
        self.antialias = False
        #: `RenderingHints.KEY_TEXT_ANTIALIASING`, whose default is
        #: `VALUE_TEXT_ANTIALIAS_DEFAULT` — *follow `KEY_ANTIALIASING`*, which is `None`
        #: here rather than a second boolean so that the default is the deferral and not a
        #: guess at what it defers to. `flatten` never sets it; `LutViewer.java:50` does.
        self.text_antialias = None
        #: `Graphics.setFont`'s argument, `(pixel_size, bold)`. Recorded and read by
        #: nothing, because every `draw_string` this class is asked for raises before the
        #: face would be needed — kept so `set_font` is a statement and not a no-op.
        self._font = None

    # -- state -------------------------------------------------------------
    def set_antialias(self, on: bool) -> None:
        self.antialias = bool(on)

    def set_text_antialias(self, on: bool) -> None:
        """`KEY_TEXT_ANTIALIASING`, which is a *second* hint and not a view of the first.

        `LutViewer.java:50` is the one caller that sets it, and it sets it to the greyscale
        `VALUE_TEXT_ANTIALIAS_ON` while leaving `KEY_ANTIALIASING` at Java2D's OFF. Passing
        `False` here is `VALUE_TEXT_ANTIALIAS_OFF` and not a return to the default: once a
        caller has named the hint, the deferral is over.
        """
        self.text_antialias = bool(on)

    @property
    def hints(self) -> str:
        """The two rendering hints in force, spelled the way a refusal has to cite them.

        Derived rather than passed, so that a sentence this class raises is true of the
        `Graphics2D` it is standing in for whoever built it — the alternative was a
        constant naming `ImagePlus.flatten:3233-3234`, which was right for one caller and
        became a false citation the moment there were two.
        """
        shape = "ON" if self.antialias else "OFF, which is Java2D's own default"
        if self.text_antialias is None:
            text = ("KEY_TEXT_ANTIALIASING at VALUE_TEXT_ANTIALIAS_DEFAULT, which follows "
                    "it")
        else:
            text = ("KEY_TEXT_ANTIALIASING at VALUE_TEXT_ANTIALIAS_"
                    + ("ON" if self.text_antialias else "OFF"))
        return f"this Graphics2D has KEY_ANTIALIASING {shape} and {text}"

    def text_antialiased(self) -> bool:
        """What `KEY_TEXT_ANTIALIASING` resolves to, deferral included.

        `VALUE_TEXT_ANTIALIAS_DEFAULT` means *use the `KEY_ANTIALIASING` setting*, so an
        unset text hint under `flatten`'s ON gives antialiased glyphs — which is why
        `java2d/on/drawString` is 32 colours although that reference never named a text
        hint, and why `flatten` and `LutViewer` wait on the same missing table by two
        different routes.
        """
        return self.antialias if self.text_antialias is None else self.text_antialias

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

    def set_font(self, pixel_size: int, bold: bool = False, family: str = "SansSerif") -> None:
        """`Graphics.setFont`, which inks nothing and therefore refuses nothing.

        It raised until #622, and the raise was in the wrong statement: this class's own
        rule is that a primitive refuses **where Java2D would have drawn**, and
        `LutViewer.java:51` sets the font sixty-five lines before the first `drawString`.
        Keeping the raise here would have moved that row's refusal above its frame, its
        polyline and its colour bar — all of which are built.
        """
        self._font = (int(pixel_size), bool(bold), str(family))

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
        """`Graphics.drawLine`, inclusive of both endpoints.

        **Axis-aligned only while `KEY_ANTIALIASING` is ON**, which is `flatten`'s hint and
        was this class's only caller until #622: a 45 degree line is 7 colours there and any
        other slope is 18, so the slope is the thing that cannot be reproduced and the
        refusal names the measurement.

        With the hint OFF every slope is 2 colours — measured, in the same three rows of
        the same file — and `_bresenham` draws it. That is not a relaxation of the refusal;
        it is the refusal read with its condition attached, which is what `antialias` was
        recorded for.
        """
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        if x1 != x2 and y1 != y2 and self.antialias:
            raise _not_transcribed(
                f"the line ({x1},{y1})-({x2},{y2})",
                "7 distinct colours for a 45 degree line and 18 for any other slope, "
                "against 2 for an axis-aligned one")
        if y1 == y2:
            lo, hi = min(x1, x2), max(x1, x2)
            self._fill(lo, y1, hi - lo + 1, 1)
        elif x1 == x2:
            lo, hi = min(y1, y2), max(y1, y2)
            self._fill(x1, lo, 1, hi - lo + 1)
        else:
            for px, py in _bresenham_clipped(x1, y1, x2, y2, 0, self.width - 1,
                                             0, self.height - 1):
                self._fill(px, py, 1, 1)

    # -- the primitives that refuse when antialiased -------------------------
    def draw_oval(self, x: int, y: int, w: int, h: int) -> None:
        """`Graphics.drawOval` — crisp when `KEY_ANTIALIASING` is OFF, refused when ON.

        With `KEY_ANTIALIASING` OFF (`VALUE_ANTIALIAS_OFF`), Java2D rasterises the
        4-segment cubic Bezier of `Ellipse2D(x, y, w, h)` in two colours with no
        blending (`java2d/off/drawOval` in `docs/wayfinder/flatten-reference.tsv`
        records 24 pixels for `(4, 4, 8, 8)`, matched byte-for-byte here). With
        `KEY_ANTIALIASING` ON it blends 14 colours and stays refused.
        """
        if self.antialias:
            raise _not_transcribed("an ellipse", "14 distinct colours for drawOval",
                                   self.hints)
        x, y, w, h = int(x), int(y), int(w), int(h)
        if w < 0 or h < 0:
            return
        k = self._stroke_width
        half = (k - 1) // 2
        if w == 0 and h == 0:
            self._fill(x - half, y - half, k, k)
            return
        pts = _oval_polyline(x, y, w, h, flatness=0.5)
        for (ax, ay), (bx, by) in pairwise(pts):
            ix1, iy1 = int(math.floor(ax + 0.5)), int(math.floor(ay + 0.5))
            ix2, iy2 = int(math.floor(bx + 0.5)), int(math.floor(by + 0.5))
            if ix1 == ix2 and iy1 == iy2:
                self._fill(ix1 - half, iy1 - half, k, k)
            else:
                for px, py in _bresenham_clipped(
                        ix1, iy1, ix2, iy2, half - k + 1, self.width - 1 + half,
                        half - k + 1, self.height - 1 + half):
                    self._fill(px - half, py - half, k, k)

    def fill_oval(self, x: int, y: int, w: int, h: int) -> None:
        """`Graphics.fillOval` — crisp scanline fill when `KEY_ANTIALIASING` is OFF,
        refused when ON."""
        if self.antialias:
            raise _not_transcribed("an ellipse", "14 distinct colours for drawOval",
                                   self.hints)
        x, y, w, h = int(x), int(y), int(w), int(h)
        if w <= 0 or h <= 0:
            return
        pts = _oval_polyline(x, y, w, h, flatness=0.5)
        edges = list(pairwise(pts))
        for py in range(y, y + h + 1):
            xs: list[float] = []
            for (x1, y1), (x2, y2) in edges:
                if (y1 <= py < y2) or (y2 <= py < y1):
                    t = (py - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xl = math.ceil(xs[i])
                xr = math.ceil(xs[i + 1])
                if xr > xl:
                    self._fill(xl, py, xr - xl, 1)

    def draw_polyline(self, pts) -> None:
        """`Graphics.drawPolyline` — `n-1` `drawLine`s, open, both endpoints inclusive.

        Crisp at every slope with `KEY_ANTIALIASING` OFF, which is `LutViewer`'s hint and
        Java2D's own default. Measured against headless OpenJDK 8
        `Graphics2D.drawPolyline` at 0 differing pixels of 400 on a triangle, a 6-vertex
        staircase and a 2-point degenerate, `k=1` and `k=3`. `flatten`'s ON refuses --
        see `_draw_segments` for the caller that makes the axis-aligned case refuse too.
        """
        self._draw_segments(pts, False, "a polyline")

    def draw_polygon(self, pts) -> None:
        """`Graphics.drawPolygon` — `drawPolyline` plus the closing segment.

        `Polygon.java`'s own rule is that the path is closed by the caller's own last
        point back to its first, and with two points that draws the segment **twice**,
        once each way: `_bresenham` is not symmetric, so the union is one pixel wider
        than the polyline at the step — measured (`drawPolygon((4,4),(12,9))` inks 10
        pixels against `drawPolyline`'s 9) rather than reasoned about.
        """
        self._draw_segments(pts, True, "a polygon")

    def _draw_segments(self, pts, closed: bool, what: str) -> None:
        """The one body behind `draw_polyline` and `draw_polygon` (`:461-470`)."""
        pts = [(int(px), int(py)) for px, py in pts]
        if len(pts) < 2:
            # `drawPolyline`/`drawPolygon` with 0 or 1 points ink nothing: measured, a
            # blank 20x20 raster for `((5,5))` either way.
            return
        segs = list(pairwise(pts))
        if closed:
            segs.append((pts[-1], pts[0]))
        slanted = [s for s in segs if s[0][0] != s[1][0] and s[0][1] != s[1][1]]
        # **Every** polygon refuses while `KEY_ANTIALIASING` is ON, slanted or not, and
        # the axis-aligned case is the one that had to be measured twice to see why.
        # Java2D draws an axis-aligned polygon in 2 colours under either hint (a 6-vertex
        # staircase and a rectangle, 0 differing pixels across the hint) -- but the only
        # caller that hands this class one under `flatten`'s hint is
        # `roi.py:_draw_round_rect_painter`, whose stepped polygon is PyFiji's **stand-in**
        # for `Graphics.drawRoundRect`, and that row of the table above is 9 colours.
        # Drawing the stand-in crisply would answer `rect-round` with a shape ij1 never
        # drew (`tests/test_flatten.py`'s `rect-round` cells), which is the one thing a
        # refusal exists to prevent.
        if self.antialias:
            raise _not_transcribed(what, "44 distinct colours for drawPolygon",
                                   self.hints)
        k = self._stroke_width
        if slanted and k > 1:
            self._stroke_wide_segments(pts, closed, k)
            return
        half = (k - 1) // 2
        for (x1, y1), (x2, y2) in segs:
            if x1 == x2 and y1 == y2:
                # A repeated vertex is `drawLine(x,y,x,y)`, one pixel — and `_bresenham`
                # divides by its major axis, which is 0 here. `PolygonRoi`'s freehand
                # points arrive doubled often enough that this is reached rather than
                # guarded against in theory.
                self._fill(x1 - half, y1 - half, k, k)
                continue
            for px, py in _bresenham_clipped(
                    x1, y1, x2, y2, half - k + 1, self.width - 1 + half,
                    half - k + 1, self.height - 1 + half):
                self._fill(px - half, py - half, k, k)

    def _stroke_wide_segments(self, pts: list[tuple[int, int]], closed: bool, k: int) -> None:
        """Java2D `BasicStroke(k, CAP_SQUARE, JOIN_MITER, 10.0f)` under `VALUE_ANTIALIAS_OFF`.

        Shifts integer vertices by `(+0.25, +0.25)` (`NearestPixelQuarter`), offsets each
        segment by `+-k/2` with square end caps and miter joins (beveling when miter distance
        exceeds `10.0 * k/2`), and fills the resulting contour(s) with `WIND_NON_ZERO` sampled
        at pixel centers `(px + 0.5, py + 0.5)`. Verified at 0/43,904 differing pixels across
        open polylines and closed polygons against live JDK 8u322.
        """
        clean: list[tuple[float, float]] = [(pts[0][0] + 0.25, pts[0][1] + 0.25)]
        for px, py in pts[1:]:
            q = (px + 0.25, py + 0.25)
            if q != clean[-1]:
                clean.append(q)
        if closed and len(clean) > 1 and clean[-1] == clean[0]:
            clean.pop()
        if len(clean) == 1:
            half = (k - 1) // 2
            self._fill(int(pts[0][0]) - half, int(pts[0][1]) - half, k, k)
            return

        hw = k * 0.5
        miter_limit_sq = (10.0 * hw) ** 2
        n_pts = len(clean)
        seg_pairs = [(clean[i], clean[(i + 1) % n_pts]) for i in range(n_pts if closed else n_pts - 1)]

        # Precompute unit tangent (tx, ty) and left-normal offset (nx, ny) = (-hw*ty, hw*tx)
        seg_geom: list[tuple[tuple[float, float], tuple[float, float],
                             float, float, float, float]] = []
        for a, b in seg_pairs:
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length == 0.0:
                continue
            tx, ty = dx / length, dy / length
            nx, ny = -hw * ty, hw * tx
            seg_geom.append((a, b, tx, ty, nx, ny))
        if not seg_geom:
            return

        def _join_points(s_in, s_out, side: float) -> list[tuple[float, float]]:
            _a1, p, t1x, t1y, n1x, n1y = s_in
            _p2, _b2, t2x, t2y, n2x, n2y = s_out
            p1 = (p[0] + side * n1x, p[1] + side * n1y)
            p2 = (p[0] + side * n2x, p[1] + side * n2y)
            cross = t1x * t2y - t1y * t2x
            if abs(cross) <= 1e-12:
                dot = t1x * t2x + t1y * t2y
                if dot >= 0.0:
                    return [p1]
                return [p1, p2]
            is_outer = (cross * side) < -1e-12
            if not is_outer:
                return [p1, p, p2]
            # Intersect p1 + alpha * t1 == p2 + beta * t2
            rx, ry = p2[0] - p1[0], p2[1] - p1[1]
            alpha = (rx * t2y - ry * t2x) / cross
            mx, my = p1[0] + alpha * t1x, p1[1] + alpha * t1y
            if (mx - p[0]) ** 2 + (my - p[1]) ** 2 <= miter_limit_sq:
                return [p1, (mx, my), p2]
            return [p1, p2]

        contours: list[list[tuple[float, float]]] = []
        n_seg = len(seg_geom)
        if not closed:
            a0, _b0, t0x, t0y, n0x, n0y = seg_geom[0]
            _an, bn, tnx, tny, nnx, nny = seg_geom[-1]
            left: list[tuple[float, float]] = [(a0[0] - hw * t0x + n0x, a0[1] - hw * t0y + n0y)]
            right: list[tuple[float, float]] = [(a0[0] - hw * t0x - n0x, a0[1] - hw * t0y - n0y)]
            for i in range(n_seg - 1):
                left.extend(_join_points(seg_geom[i], seg_geom[i + 1], +1.0))
                right.extend(_join_points(seg_geom[i], seg_geom[i + 1], -1.0))
            left.append((bn[0] + hw * tnx + nnx, bn[1] + hw * tny + nny))
            right.append((bn[0] + hw * tnx - nnx, bn[1] + hw * tny - nny))
            contours.append(left + list(reversed(right)))
        else:
            left = []
            right = []
            for i in range(n_seg):
                s_in = seg_geom[i]
                s_out = seg_geom[(i + 1) % n_seg]
                left.extend(_join_points(s_in, s_out, +1.0))
                right.extend(_join_points(s_in, s_out, -1.0))
            contours.append(left)
            contours.append(list(reversed(right)))

        # Rasterize contours with WIND_NON_ZERO at pixel centers (px + 0.5, py + 0.5)
        edges: list[tuple[int, int, float, float, int]] = []
        for poly in contours:
            m = len(poly)
            if m < 3:
                continue
            for i in range(m):
                x1, y1 = poly[i]
                x2, y2 = poly[(i + 1) % m]
                if y1 == y2:
                    continue
                if y2 < y1:
                    x1, y1, x2, y2 = x2, y2, x1, y1
                    direction = -1
                else:
                    direction = 1
                ty = math.ceil(y1 - 0.5)
                by_i = math.ceil(y2 - 0.5)
                if by_i <= ty:
                    continue
                sl = (x2 - x1) / (y2 - y1)
                x0 = x1 + (ty + 0.5 - y1) * sl - 0.5
                edges.append((ty, by_i, x0, sl, direction))
        if not edges:
            return
        y_lo = max(0, min(e[0] for e in edges))
        y_hi = min(self.height, max(e[1] for e in edges))
        for py in range(y_lo, y_hi):
            xs = sorted(
                (x0 + (py - ty) * sl, d)
                for ty, by_i, x0, sl, d in edges if ty <= py < by_i
            )
            wind = 0
            start = 0.0
            for x, d in xs:
                if wind == 0:
                    start = x
                wind += d
                if wind == 0:
                    xl = math.ceil(start)
                    xr = math.ceil(x)
                    if xr > xl:
                        self._fill(xl, py, xr - xl, 1)

    def fill_polygon(self, pts) -> None:
        """`Graphics.fillPolygon` — `ShapeSpanIterator.c:appendPoly` + `addSegment` (`WIND_EVEN_ODD`).

        OpenJDK 8's `LoopPipe.fillPolygon` shifts integer vertices by `+0.25f`
        (`NearestPixelQuarter`), computes each non-horizontal edge's `slope` and `xstart` in
        32-bit `jfloat` (`xstart = (ax + 0.25f) + 0.25f * slope`), and steps scanlines with
        even-odd winding filling half-open `[ceil(xl), ceil(xr))`. Verified at 0/216,000
        differing pixels across 60 random slanted/concave/self-intersecting polygons and
        identical to `_fill_spans` on every axis-aligned polygon.
        """
        pts = [(int(px), int(py)) for px, py in pts]
        if len(pts) < 3:
            # Two points enclose no area and `fillPolygon` inks nothing: measured, a
            # blank raster for `((4,4),(12,9))`.
            return
        if self.antialias:                    # `_draw_segments` says why, not just slants
            raise _not_transcribed("a polygon", "44 distinct colours for drawPolygon",
                                   self.hints)
        f32 = np.float32
        edges = []
        for (x1, y1), (x2, y2) in [*pairwise(pts), (pts[-1], pts[0])]:
            if y1 == y2:
                continue
            (ax, ay), (bx, by) = ((x2, y2), (x1, y1)) if y2 < y1 else ((x1, y1), (x2, y2))
            sl = f32(bx - ax) / f32(by - ay)
            x0 = float(f32(f32(ax) + f32(0.25)) + f32(0.25) * sl) - 0.5
            edges.append((ay, by, x0, float(sl)))
        if not edges:
            return
        y_lo = max(0, min(e[0] for e in edges))
        y_hi = min(self.height, max(e[1] for e in edges))
        for py in range(y_lo, y_hi):
            xs = sorted(x0 + (py - ay) * sl_d for ay, by, x0, sl_d in edges if ay <= py < by)
            for i in range(0, len(xs) - 1, 2):
                xl = math.ceil(xs[i])
                xr = math.ceil(xs[i + 1])
                if xr > xl:
                    self._fill(xl, py, xr - xl, 1)

    def fill_path(self, pts) -> None:
        """`Graphics2D.fill(GeneralPath)` — `PolygonRoi.java:281-290`'s spline fill.

        The path is `moveTo` the first point, `lineTo` each of the rest and `lineTo`
        back to the first (`:281-287`), so its winding rule is `GeneralPath`'s own
        default, `WIND_NON_ZERO` — measured against `fillPolygon`'s even-odd on a
        pentagram, whose core is solid here and hollow there.

        With `KEY_ANTIALIASING` OFF the fill is two colours, and `_fill_spans` reproduces
        it at 0 differing pixels of 400 over a triangle, a pentagon, a concave notch, a
        bowtie, a pentagram, a staircase and a rectangle.
        """
        pts = [(int(px), int(py)) for px, py in pts]
        if len(pts) < 3:
            return
        if self.antialias:                    # `_draw_segments` says why, not just slants
            raise _not_transcribed("a path", "44 distinct colours for drawPolygon",
                                   self.hints)
        self._fill_spans(pts, nonzero=True)

    def _fill_spans(self, pts, nonzero: bool) -> None:
        """`sun.java2d.pipe.ShapeSpanIterator`'s un-antialiased spans, scanline by scanline.

        Three rules, each one measured rather than assumed, by driving the same vertices
        through headless OpenJDK 8 `Graphics2D` and diffing whole 20x20 rasters:

        * **The scanline is sampled at integer `y`, not at a pixel centre `y+0.5`.** The
          concave specimen `(2,2),(17,2),(17,17),(10,9),(2,17)` is the discriminator: its
          notch vertex sits at `y=9`, where integer sampling gives one zero-width crossing
          pair and a solid row, and centre sampling gives a two-pixel hole. Java2D draws
          the solid row.
        * **An edge spans `y1 <= y < y2`**, half-open at the bottom, which is why the row
          through the lowest vertex is blank.
        * **The crossing is a fixed-point accumulation, not a fresh interpolation.** The
          edge carries `dx/dy` truncated **toward zero** at 1/65536 and adds it once per
          scanline, so an inexact slope drifts away from the exact crossing by a fraction
          of 1/65536 — and that drift is visible: on `(16,5)-(8,17)` the exact crossing at
          `y=8` is 14.0 and Java2D inks pixel 14, which `ceil(14.0)` as an exclusive end
          would not. Interpolating afresh misses 3 of that triangle's rows.

        The span itself is then half-open on the pixel grid, `[ceil(xl), ceil(xr))`, which
        is `fill_oval:455-459`'s rule and the same one.
        """
        edges = []
        for (x1, y1), (x2, y2) in [*pairwise(pts), (pts[-1], pts[0])]:
            if y1 == y2:
                continue                      # a horizontal edge crosses no scanline
            up = y2 < y1
            (tx, ty), (bx, by) = ((x2, y2), (x1, y1)) if up else ((x1, y1), (x2, y2))
            edges.append((ty, by, tx * _FX, int((bx - tx) * _FX / (by - ty)),
                          -1 if up else 1))
        if not edges:
            return
        for py in range(max(0, min(e[0] for e in edges)),
                        min(self.height, max(e[1] for e in edges))):
            xs = sorted((x0 + (py - ty) * slope, d)
                        for ty, by, x0, slope, d in edges if ty <= py < by)
            spans = []
            if nonzero:                       # GeneralPath's WIND_NON_ZERO
                wind, start = 0, 0
                for x, d in xs:
                    if wind == 0:
                        start = x
                    wind += d
                    if wind == 0:
                        spans.append((start, x))
            else:                             # java.awt.Polygon's WIND_EVEN_ODD
                spans = [(xs[i][0], xs[i + 1][0]) for i in range(0, len(xs) - 1, 2)]
            for xl, xr in spans:
                a, b = -(-xl // _FX), -(-xr // _FX)
                self._fill(a, py, b - a, 1)

    def draw_string(self, s: str, x: int, y: int, *, angle: int = 0) -> None:
        """`Graphics.drawString(String,int,int)` — `x, y` is the pen at the **baseline**.

        All three callers normally arrive here with `text_antialiased()` true, by three
        different hints: `flatten` leaves `KEY_TEXT_ANTIALIASING` at its deferring default
        under a `KEY_ANTIALIASING` it sets ON; `LutViewer.java:50` names the greyscale
        `VALUE_TEXT_ANTIALIAS_ON` under a `KEY_ANTIALIASING` it leaves OFF; and
        `TextRoi.drawText:276` names `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:25`) under
        `flatten`'s ON — see below for why that third one is the same table. Measured over
        1,658,880 pixels, those two settings produce **0 differing pixels**
        (`glyph-grey-env.tsv`'s `hint.showlutVsFlatten`), so one table serves both and
        `fonts.glyph_pixels_grey` is it.

        The pen walks **every** character whether or not it has ink, which is
        `image_processor._text_glyphs`' rule and for its reason: a character skipped rather
        than advanced past is a wrong answer wearing a right one. Glyphs composite **in
        order** rather than as one merged coverage map, which is what Java2D does and what
        `tools/glyph_grey_reference.js` graded — 0 of 1,500 strings differ between a whole
        `drawString` and the per-glyph version at the running advance.

        ~~**"The un-antialiased arm still refuses, and it is declared rather than built: no
        caller reaches it, because `flatten` and `LutViewer` both resolve the hint to on."**~~
        — **a third caller arrived with a switch, and the un-antialiased arm is now built.**
        [#636](https://github.com/aseeber/PyFiji/issues/636) built `TextRoi.drawText`, whose
        `:276` is `Java2.setAntialiasedText(g, getAntiAlias())` and whose flag is
        `TextRoi.init:108`'s copy of the `antialiasedText` static — which
        `Edit ▸ Options ▸ Fonts...`'s *Antialiased* checkbox writes. Under
        `VALUE_TEXT_ANTIALIAS_OFF` on `TYPE_INT_ARGB` (with `KEY_ANTIALIASING` either ON or
        OFF), Java2D draws the same binary stencil `src/pyfiji/ij1/glyph_pixels.txt`'s
        `aa=false` rows already measured (0 differing glyphs of 2,240), walks the pen by
        `src/pyfiji/ij1/font_advances.txt` (0 differing advances of 2,240), decomposes whole
        strings at integer advances (0 differing strings of 1,500), and overwrites inked
        pixels with `OPAQUE | rgb` while leaving un-inked pixels untouched
        (`docs/wayfinder/drawstring-unantialiased-env.tsv`).

        **Those two callers also set a third value between them.** `Java2.java:25` is
        `VALUE_TEXT_ANTIALIAS_**LCD_HRGB**`, not `_ON` — and #629 measured that the two are
        one rasteriser on the `TYPE_INT_ARGB` surface `flatten` builds (0 differing pixels of
        1,658,880) and **47,230** apart on a `TYPE_INT_RGB` one, because
        `SurfaceData.canRenderLCDText` requires `Transparency.OPAQUE`. One table serves all
        three settings here for that measured reason and not by assumption.
        """
        from pyfiji.ij1 import fonts
        from pyfiji.ij1.shortfall import NotTranscribed

        if self._font is None:
            raise NotTranscribed(
                "PyFiji has no face for a Graphics2D whose setFont was never called: "
                "java.awt.Graphics starts at the component's font and this raster has no "
                "component, so there is nothing to read. Both callers set one "
                "(LutViewer.java:51, TextRoi.drawText) and a third would have to say what "
                "it inherits")
        size, bold, family = self._font
        style = "BOLD" if bold else "PLAIN"
        rot = fonts.cardinal_vertical_angle(angle)
        if rot is None:
            raise NotTranscribed(
                f"PyFiji has no rotated glyph raster for angle={angle} degrees")
        aa = self.text_antialiased()
        if rot != 0 and not aa:
            raise NotTranscribed(
                f"PyFiji has no un-antialiased rotated glyph stencil for "
                f"{family} {style} {size} at angle={rot} degrees: "
                f"src/pyfiji/ij1/glyph_rotated_grey.txt carries antialiased greyscale "
                f"coverage only")
        adv = fonts.advances(size, style, family)
        if aa:
            table = fonts.glyph_pixels_grey(size, style, family, angle=rot)
            kind, asset_name, survey = (
                "greyscale glyph coverage",
                "src/pyfiji/ij1/glyph_rotated_grey.txt" if rot != 0
                else "src/pyfiji/ij1/glyph_pixels_grey.txt",
                "tools/glyph_grey_survey.py --measure",
            )
        else:
            table = fonts.glyph_pixels(size, style, antialiased=False, family=family)
            kind, asset_name, survey = (
                "un-antialiased glyph stencil",
                "src/pyfiji/ij1/glyph_pixels.txt",
                "tools/glyph_pixels_survey.py --measure",
            )
        if table is None or adv is None:
            known = sorted(
                {k[1] for k in (fonts._load_grey() if aa else fonts._load_pixels())
                 if aa or not k[2]})
            raise NotTranscribed(
                f"PyFiji has no {kind} for {family} {style} {size} yet: "
                f"{asset_name} carries {', '.join(str(n) for n in known)} "
                f"and #18's rule is that a missing row is not the nearest one -- widening "
                f"it means running {survey} rather than interpolating")
        first, glyphs = table
        adv_first, widths = adv
        pen_x, pen_y = int(x), int(y)
        render = self._composite_glyph if aa else self._stamp_glyph
        for ch in s:
            i, j = ord(ch) - first, ord(ch) - adv_first
            if not (0 <= i < len(glyphs) and 0 <= j < len(widths)):
                raise NotTranscribed(
                    f"PyFiji has no {kind} for {ch!r} yet: "
                    f"{asset_name} carries code points "
                    f"{first} to {first + len(glyphs) - 1} and {s!r} reaches one outside "
                    f"it")
            if glyphs[i] is not None:
                render(glyphs[i], pen_x, pen_y)
            step = widths[j]
            if rot == 0:
                pen_x += step
            elif rot == 90:
                pen_y -= step
            else:
                pen_y += step

    def _stamp_glyph(self, glyph, pen: int, baseline: int) -> None:
        """One un-antialiased glyph's binary stencil over the raster, clipped, in the pen colour.

        Under `VALUE_TEXT_ANTIALIAS_OFF`, Java2D paints solid opaque ink (`OPAQUE | rgb`)
        where the stencil is 1 and leaves the destination pixel untouched where it is 0
        (`docs/wayfinder/drawstring-unantialiased-env.tsv`).
        """
        gx, gy, gw, gh, _greyscale, levels = glyph
        x0, y0 = pen + gx, baseline + gy
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(self.width, x0 + gw), min(self.height, y0 + gh)
        if dx1 <= dx0 or dy1 <= dy0:
            return
        block = np.frombuffer(levels, dtype=np.uint8).reshape(gh, gw)
        mask = block[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)] != 0
        r, g, b = self._rgb
        self.buffer[dy0:dy1, dx0:dx1][mask] = OPAQUE | (r << 16) | (g << 8) | b

    def _composite_glyph(self, glyph, pen: int, baseline: int) -> None:
        """One glyph's coverage over the raster, clipped, in the pen colour.

        Coverage 0 needs no special case: `grey_blend(0, bg, fg)` is
        `MUL8(fg,0) + MUL8(bg,255)`, and `MUL8(bg,255)` is `bg` for every `bg` in 0..255
        because `127 < 255` — so a blank subpixel of a glyph's bounding box is the identity
        and writing it back is the same answer as leaving it alone.
        """
        gx, gy, gw, gh, coverage = glyph
        x0, y0 = pen + gx, baseline + gy
        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(self.width, x0 + gw), min(self.height, y0 + gh)
        if dx1 <= dx0 or dy1 <= dy0:
            return
        from pyfiji.ij1 import fonts

        block = np.frombuffer(coverage, dtype=np.uint8).reshape(gh, gw)
        cov = block[sy0:sy0 + (dy1 - dy0), sx0:sx0 + (dx1 - dx0)].astype(np.int64)
        dst = self.buffer[dy0:dy1, dx0:dx1].astype(np.int64)
        out = dst.copy()
        for shift, ink in ((16, self._rgb[0]), (8, self._rgb[1]), (0, self._rgb[2])):
            channel = fonts.grey_blend(cov, (dst >> shift) & 0xFF, ink)
            out = (out & ~(0xFF << shift)) | (channel << shift)
        self.buffer[dy0:dy1, dx0:dx1] = out.astype(np.uint32)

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
