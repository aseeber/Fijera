"""TRANSCRIPTION — ij/gui/ShapeRoi.java, the selection whose geometry is a `java.awt.Shape`.

1,212 lines of ij1, and this module is the **constructor and the accessor** —
`ShapeRoi(Shape)` at `:91-97` and `getShape()` at `:1063-1065`. Built by
[#548](https://github.com/aseeber/PyFiji/issues/548) because `Analyze ▸ Tools ▸ Grid...`
stops on the first of them: `Grid.drawGrid:127` is `Roi roi = new ShapeRoi(shape)` and there
was nothing else in that method above it. The evidence is
`docs/wayfinder/grid-reference.tsv` — ij1 answering for itself under `jjs` with no Fiji
running — and the findings are `docs/wayfinder/grid-rows.md` §11.

A MODULE OF FUNCTIONS AND NOT A SUBCLASS, WHICH IS ADR 0007 §6
===============================================================
`ij1/image_roi.py`'s opening section is the ruling and it is quoted rather than re-argued:
a `super_class` walk over `ij-1.54p.jar` finds **eleven** `Roi` subclasses and the ADR
declines the tree entire, so *the state goes on the one `Roi` dataclass and the behaviour is
a module of functions over it*. The state here is **one** new field, `roi.shape`, and the
type constant it travels with was already there: `roi.COMPOSITE` has been `9` since #54, and
`ij1/roi.py:18-20` records that the constant *"was bolted on at 9 because `ShapeRoi` arrived
later"*. So this class is the one whose number this port has carried the longest with
nothing behind it, and what lands here is the thing behind it.

THE `GeneralPath` MOVES HOUSE, AND THE ABSENCE IS WHAT HAD LODGED IT ELSEWHERE
==============================================================================
`Path` below was `ij1/grid.py`'s until this commit, and that module's own docstring said why
in as many words: *"`GeneralPath` is here as `Path` below … because the path is ij1's **data**
and `ShapeRoi` is the absent **artefact**, and refusing at the container would have put every
coordinate this row computes out of reach."* That reasoning was right and it expires exactly
here. ij1's constructor is `shape = new GeneralPath(at.createTransformedShape(s))` — the
class that holds a path is the class that *builds* one — so a `shape_roi` importing the path
from a plugin would have been the dependency the wrong way round, and a `shape_roi` that
duck-typed its argument would have been declining to say what a shape is.

**It is still not a port of Java2D**, and the caveat moves with it: what is here is the
segment list, the `float` narrowing every coordinate takes, and the two `Path2D` rules the
constructor reads off a shape (`getBounds2D` and `getBounds`). There is no winding rule, no
`contains`, no `intersects`, no flattener and no rasteriser — and ADR 0015 is not invoked,
because this is not a module whose *target* is another implementation: it is ij1's data on
the way into an ij1 constructor, measured where ij1 measures it.

WHAT THE CONSTRUCTOR COSTS, AND WHERE THE CLAMP CAME FROM
==========================================================
`:91-97` is five statements and the first of them is a `super` call into a different class:

    public ShapeRoi(Shape s) {
        super(s.getBounds());
        AffineTransform at = new AffineTransform();
        at.translate(-x, -y);
        shape = new GeneralPath(at.createTransformedShape(s));
        type = COMPOSITE;
    }

`super(s.getBounds())` is `Roi(Rectangle)` → `Roi(int,int,int,int)` → `Roi(int,int,int,int,
int)`, and **that last one floors the size at one pixel** (`Roi.java:147-148`). PyFiji's
`Roi` is a dataclass with no `__init__`, so the floor is not free here and is transcribed in
`new` below — the same move `roi.of_doubles` makes for the `double` overload, and for the
same reason. The two lines after it (`:149-150`, the `xMax`/`yMax` cap) cannot fire: `:145`
is `setImage(null)` and `:312` sets both to `Integer.MAX_VALUE` when the argument is null, so
no ROI built through this door is ever clipped by them.

**The translate is by the integer origin and that is what makes the path readable back.**
`at.translate(-x, -y)` uses the fields the `super` call has just written, which are the
*floored* box of the shape, so `getShape()` hands back the path the caller built shifted to
its own origin and `roi.bounds_rect()` is the shift. `tools/grid_reference.js`'s `pathCells`
reads the path that way and `tools/grid_survey.py` undoes it the same way, which is how 810
cells that were gated on this class's absence became compared cells on the commit that built
it.

NOT TRANSCRIBED, AND THE FIRST GROUP IS ONE ABSENCE WITH FOUR NAMES
====================================================================
* **`or`, `and`, `xor`, `not` and `unaryOp`** (`:193-268`) — every one of them is
  `new Area(shape)` plus one `java.awt.geom.Area` method and then `shapeToRoi()`. ADR 0007 §6
  declines `Area`, and the two refusals in this tree that name `ShapeRoi.and` by that method
  name keep their sentences unchanged: `ij1/duplicator.py:706` (`cropRoi`'s edge clip, an
  **arm** of a built row) and `ij1/resizer.py:247`. Neither is a label, which is why the
  mechanism queue falls by one row rather than by three.

  **Three more sentences named *the class* and had to be corrected rather than kept**, which
  is the sharper half of the same point: `ij1/roi.py`'s two `float_polygon` arms now name
  `ShapeRoi.getFloatPolygon` and the flattener (the oval and the rounded rectangle),
  `ij1/roi_scaler.py:152` names the `AffineTransform` that `Path.translated` is not, and
  `ij1/orthogonal_views.py` names `setOverlay:777` instead of a missing class. A refusal that
  names a class rather than a statement goes stale the day the class lands; one that names
  the statement does not.
* **`roiToShape` and the `ShapeRoi(Roi)` constructor** (`:120-133`, `:269-354`) — the other
  door into this class, a twelve-way dispatch over `Roi`'s own types ending in
  `Ellipse2D`/`Polygon`/`Line2D` objects this port has none of. `Duplicator.cropRoi:684-687`
  is ij1's caller and `ij1/duplicator.py` refuses there already.
* **`shapeToRois`, `parsePath`, `getRois`, `shapeToRoi`, `trySimplify`, `guessType`,
  `createRoi`** (`:421-605`, `:793-930`) — the parser that turns a shape back into ij1's
  "classical" selections, with `MAXPOLY` and `forceTrace`/`forceAngle` deciding which of six
  types each sub-path becomes. Nothing in this port asks a shape what it would have been.
* **`getMask` and the `getFloatPolygon` family** (`:1034-1061`, `:1110-1199`) — a
  `PathIterator` **flattened** at `FILL_FLATNESS` and handed to `ij.process.PolygonFiller`.
  `ij1/plugin_filter_runner.py:304` and `ij1/polygon_filler.py:55` refuse by these names.
  The flattener is the thing: a cubic becomes line segments at a declared deviation, and
  guessing that subdivision would put a wrong pixel on every curve a `Circles` grid draws.
* **`draw(Graphics)`, `drawRoiBrush` and `drawPixels`** (`:932-1032`) — `g2d.draw` of an
  `AffineTransform`-ed shape, which is `docs/wayfinder/canvas-pixels.md`'s surface.
  `ij1/roi.draw_roi` refuses COMPOSITE and `roi.draw_pixels` refuses it at the end of its
  type ladder; **both sentences had to be corrected by this ticket** rather than left, see
  §11.3 of the rows doc. Neither is reachable from a click that draws a grid, because
  `ui/canvas.py` paints no overlay at all.
* **`getLength` and its five Bézier helpers** (`:621-729`), **`contains`/`containsPoint`**
  (`:606-620`), **`size`** (`:1203-1205`, which is `getPolygon().npoints` and therefore the
  flattener again), **`getShapeAsArray`/`makeShapeFromArray` and the `float[]` constructor**
  (`:135-154`, `:355-419`, `:751-774`) — the last of which is `RoiDecoder.getShapeRoi`'s
  door, refused at `ij1/roi_decoder.py:524-525`.

`clone`/`cloneShape` (`:156-191`) are the one omission that is not an absence: `roi.clone`
is `dataclasses.replace`, and a `Path` is immutable by use here — every method on it returns
a new one — so a shallow copy is a deep one for the only shape this port builds.
"""
from __future__ import annotations

import math
import struct

from pyfiji.ij1 import roi as roi_module

#: `ShapeRoi.java:24-45` — the five constants the class declares, transcribed whole although
#: only the type is reached from here. `NO_TYPE` is `128` and is **not** a `Roi` type at all:
#: it is `guessType`'s "none of the above" sentinel, in a namespace `ij1/roi.py`'s eleven
#: types, five states and six listener ids are already three of. The other four are the
#: parser's and the flattener's tolerances, and each of them is named in a refusal above.
NO_TYPE = 128
MAXERROR = 1.0e-3
FLATNESS = 0.1
FILL_FLATNESS = 0.01
MAXPOLY = 10

#: `:46` — `private static final int OR=0, AND=1, XOR=2, NOT=3`, the selector `unaryOp` reads.
#: Transcribed beside the four methods that are refused above so that a reader who comes here
#: from `duplicator.crop_roi`'s sentence finds the whole shape of what is missing in one
#: place: four public names, one private method, and one `java.awt.geom.Area` under all five.
OR = 0
AND = 1
XOR = 2
NOT = 3


def f32(value: float) -> float:
    """One `double` through a `float`, which is what every coordinate of a `GeneralPath` is.

    `GeneralPath` is `Path2D.Float` (`GeneralPath.java`'s whole class), so `moveTo(double,
    double)` narrows on the way in and a reader of `Grid.drawLines:92` — `float xoff =
    (float)(xstart+i*tileWidth)` — is looking at the *second* narrowing of the same number.
    `ij1/arrow.py` carries the same helper for the same reason and names the pixel it costs.

    Public here where it was `grid._f32`, because two modules read it now and a private name
    crossing a module boundary is a name that has outgrown its underscore.
    """
    return struct.unpack("f", struct.pack("f", value))[0]


def float_text(value: float) -> str:
    """`java.lang.Float.toString(float)` — the shortest decimal that round-trips **as a
    float**, which is not Python's shortest decimal for the same number as a double.

    `repr(1.0)` is `1.0` on both sides and `repr(f32(0.1))` is `0.10000000149011612` here
    against `0.1` in Java. `numpy.float32.__repr__` gives Java's answer for every value in
    `docs/wayfinder/grid-reference.tsv`, because both are the same "shortest decimal that
    recovers these 32 bits" rule.

    Was `grid._format_float`; `ij1/convolver.py:908` has a different function under that name
    and the two were never related, which is the second reason this one is spelled for what
    it produces rather than for what it does.
    """
    import numpy as np

    text = repr(np.float32(value))
    if text.startswith("np.float32(") and text.endswith(")"):    # numpy >= 2
        text = text[len("np.float32("):-1]
    if "." not in text and "e" not in text and "E" not in text and "n" not in text:
        text += ".0"
    return text


class Path:
    """`java.awt.geom.GeneralPath`, reduced to what a `ShapeRoi` and its one builder need.

    **Not a port of Java2D**; the module docstring's second section is the account, and it
    arrived here from `ij1/grid.py` with the class whose absence had kept it there. What this
    class has is the segment list, the float narrowing each coordinate takes, and the two
    rules `ShapeRoi(Shape)` reads off a shape — `getBounds2D` and `getBounds`. It has no
    winding rule, no `contains`, no `intersects` and no rasteriser.

    Segments are `(op, *coords)` with `op` in `M`, `L`, `C`, `Z`, which is
    `PathIterator.SEG_MOVETO`, `SEG_LINETO`, `SEG_CUBICTO` and `SEG_CLOSE` — the four kinds
    `Grid`'s `drawLines`, `drawCrosses` and `drawCircles` between them produce, and the four
    `tools/grid_reference.js` reads back off a real `ShapeRoi`'s `getShape()`.
    """

    def __init__(self):
        self.segments: list[tuple] = []

    def move_to(self, x, y):
        self.segments.append(("M", f32(x), f32(y)))

    def line_to(self, x, y):
        self.segments.append(("L", f32(x), f32(y)))

    def curve_to(self, x1, y1, x2, y2, x3, y3):
        self.segments.append(("C", f32(x1), f32(y1), f32(x2), f32(y2),
                              f32(x3), f32(y3)))

    def close_path(self):
        self.segments.append(("Z",))

    def coordinates(self):
        """Every stored coordinate pair, control points included.

        `Path2D.Float.getBounds2D` walks the flat `floatCoords` array, so a cubic's two
        control points are inside the box whether or not the curve reaches them — which is
        why a `Circles` grid's box is the square through the control points and not the
        circle's."""
        for seg in self.segments:
            for i in range(1, len(seg), 2):
                yield seg[i], seg[i + 1]

    def bounds_2d(self):
        """`Path2D.Float.getBounds2D()` — min and max over the coordinate array, in `float`.

        The width and height are `float` subtractions and are widened afterwards, which is
        what `bounds` below has to reproduce: `(double)(x2f-x1f)` is not `(double)x2f -
        (double)x1f`.
        """
        xs = []
        ys = []
        for x, y in self.coordinates():
            xs.append(x)
            ys.append(y)
        if not xs:
            return 0.0, 0.0, 0.0, 0.0
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        return x1, y1, f32(x2 - x1), f32(y2 - y1)

    def bounds(self):
        """`Rectangle2D.Float.getBounds()` — floor the origin, ceiling the far corner.

            double x1 = Math.floor(x);        double y1 = Math.floor(y);
            double x2 = Math.ceil(x + width); double y2 = Math.ceil(y + height);

        The far corner is `x + width` and **not** the maximum the walk found, so the float
        subtraction above is inside the ceiling. For the integral coordinates `Grid` produces
        the two agree; for a `Circles` grid on a calibrated image they need not.

        **An empty path answers `(0, 0, 0, 0)` and not an empty rectangle**, which is
        `Rectangle2D`'s own `if (isEmpty()) return new Rectangle()`. That is the one input
        where `new` below has to clamp, and `Grid` cannot produce it — `linesV` and `linesH`
        are at least one on every arm that reaches a builder, including the `NaN` one.
        """
        x, y, w, h = self.bounds_2d()
        if w < 0 or h < 0:
            return 0, 0, 0, 0
        x1 = math.floor(x)
        y1 = math.floor(y)
        x2 = math.ceil(x + w)
        y2 = math.ceil(y + h)
        return int(x1), int(y1), int(x2 - x1), int(y2 - y1)

    def translated(self, dx, dy):
        """`AffineTransform.translate(dx,dy).createTransformedShape(this)` back into a
        `GeneralPath` — `ShapeRoi.java:93-95`, which is the only transform this port applies.

        The shift is a whole number of pixels and the intermediate is a `Path2D.Double`, so
        the arithmetic is exact and the narrowing happens once, on the way back into the float
        path."""
        out = Path()
        for seg in self.segments:
            if seg[0] == "Z":
                out.segments.append(seg)
                continue
            coords = []
            for i in range(1, len(seg), 2):
                coords.append(f32(seg[i] + dx))
                coords.append(f32(seg[i + 1] + dy))
            out.segments.append((seg[0], *coords))
        return out

    def text(self) -> str:
        """The canonical spelling `tools/grid_reference.js` digests, one segment per `;`."""
        return ";".join(" ".join([seg[0]] + [float_text(v) for v in seg[1:]])
                        for seg in self.segments)


def new(shape):
    """`ShapeRoi(Shape)`, ShapeRoi.java:91-97 — the constructor `Grid.drawGrid:127` calls.

        super(s.getBounds());
        AffineTransform at = new AffineTransform();
        at.translate(-x, -y);
        shape = new GeneralPath(at.createTransformedShape(s));
        type = COMPOSITE;

    Returns a `roi.Roi` of type `COMPOSITE` whose `shape` is the argument **shifted to its own
    integer origin**, and whose box is that origin and the shape's integer size.

    **The floor at one pixel is `Roi.java:147-148` and is written out here**, because PyFiji's
    `Roi` is a dataclass with no constructor body and every clamp ij1 puts in one has to be
    somewhere. `roi.of_doubles` is the precedent and carries the identical pair of lines for
    the `double` overload. The `xMax`/`yMax` cap two lines below it is *not* written out: ij1
    reaches it through `setImage(null)`, which sets both to `Integer.MAX_VALUE`
    (`Roi.java:312`), so it is a clamp that cannot fire on this door rather than one this port
    declines.

    **`type` is assigned after the `super` call and overwrites `RECTANGLE`** (`:164`), which
    is worth a line because the dataclass's default is the same `RECTANGLE` and a reader could
    take the assignment for a no-op. It is not: `super(s.getBounds())` genuinely makes a
    rectangle first, and `:96` is the statement that makes it a composite. The order matters
    to nothing observable and is kept because ij1's is the order the field comments describe.

    **No `strokeColor`, no `name` and no stroke width** — all three arrive from the caller,
    which for the one row that calls this is `Grid.drawGrid:128`, `:136` and `:143`.
    """
    x, y, width, height = shape.bounds()                     # :92, s.getBounds()
    if width < 1:                                            # Roi.java:147
        width = 1
    if height < 1:                                           # Roi.java:148
        height = 1
    out = roi_module.Roi(x, y, width, height)                # :92, super(Rectangle)
    out.shape = shape.translated(-x, -y)                     # :93-95
    out.type = roi_module.COMPOSITE                          # :96
    return out


def get_shape(roi):
    """`ShapeRoi.getShape()`, ShapeRoi.java:1063-1065 — *"a reference to the Shape object"*.

        public Shape getShape() {
            return shape;
        }

    A function rather than a field read for `image_roi.get_processor`'s reason: ij1's javadoc
    says **reference** and means it, so a caller that mutates what it gets back mutates the
    selection. Nothing in this port mutates a `Path` — every method on one returns a new one —
    and naming the method is how that stays a property of the callers rather than an accident
    of there being no setter.

    `tools/grid_reference.js:331-333` is the one reader on the ij1 side
    (`roi.getShape().getPathIterator(null)`) and `tools/grid_survey.py` is the one here, so
    every `path.*` cell of `docs/wayfinder/grid-reference.tsv` is this method's answer on both
    sides of the diff.
    """
    return roi.shape
