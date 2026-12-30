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

Now updated with quadratic/cubic curve flattening (`get_float_polygon`),
`make_shape_from_array` / `get_shape_as_array` / `from_array`, curved subpath flattening
and `get_length` in `parse_path`, `create_roi`'s `LINE` arm, and `WIND_NON_ZERO`
scanline rasterization in `get_mask`.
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

#: `java.awt.geom.Path2D.WIND_EVEN_ODD` and `WIND_NON_ZERO`. Here as of
#: [#621](https://github.com/aseeber/PyFiji/issues/621), because `ThresholdToSelection.java:402`
#: builds its path `new GeneralPath(GeneralPath.WIND_EVEN_ODD)` and a `Path` that forgot which
#: rule it was built under could not be filled correctly by anything.
#:
#: **Nothing here implements a winding rule**, and the field is not decoration either: the one
#: reader is `get_mask` below, whose filler is `ij.process.PolygonFiller`, and a scan-line
#: filler's crossing **parity** *is* the even-odd rule. So the constant is checked rather than
#: obeyed — `get_mask` refuses a `WIND_NON_ZERO` path by name, because filling one that way
#: would silently drop every hole.
WIND_EVEN_ODD = 1
WIND_NON_ZERO = 0

#: `:775` — `final static int ALL_ROIS=0, ONE_ROI=1, GET_LENGTH=2` and the pseudo segment type
#: `parsePath` uses to break its own loop. Transcribed whole although `shape_to_roi` reaches
#: only `ONE_ROI`: `getRois` (`ALL_ROIS`) and `getLength` (`GET_LENGTH`) are named absences
#: below, and a reader checking `parse_path` against `:793-930` needs all three to be here.
ALL_ROIS = 0
ONE_ROI = 1
GET_LENGTH = 2
NO_SEGMENT_ANY_MORE = -1

#: `java.awt.geom.PathIterator`'s five segment types, which `Path` below spells as letters.
#: `parse_path` switches on the **number**, as ij1's `nCoords` and its switch both do.
SEG_MOVETO, SEG_LINETO, SEG_QUADTO, SEG_CUBICTO, SEG_CLOSE = 0, 1, 2, 3, 4

#: `Path`'s letters to `PathIterator` segment numbers.
_SEG_TYPE = {"M": SEG_MOVETO, "L": SEG_LINETO, "Q": SEG_QUADTO, "C": SEG_CUBICTO, "Z": SEG_CLOSE}


_F32_STRUCT = struct.Struct("f")
_F32_PACK = _F32_STRUCT.pack
_F32_UNPACK = _F32_STRUCT.unpack


def f32(value: float) -> float:
    """One `double` through a `float`, which is what every coordinate of a `GeneralPath` is.

    `GeneralPath` is `Path2D.Float` (`GeneralPath.java`'s whole class), so `moveTo(double,
    double)` narrows on the way in and a reader of `Grid.drawLines:92` — `float xoff =
    (float)(xstart+i*tileWidth)` — is looking at the *second* narrowing of the same number.
    `ij1/arrow.py` carries the same helper for the same reason and names the pixel it costs.

    Public here where it was `grid._f32`, because two modules read it now and a private name
    crossing a module boundary is a name that has outgrown its underscore.
    """
    return _F32_UNPACK(_F32_PACK(value))[0]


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

    def __init__(self, winding=WIND_NON_ZERO):
        self.segments: list[tuple] = []
        #: `GeneralPath(int rule)`'s argument. `WIND_NON_ZERO` is `Path2D`'s own default and
        #: is what `ij1/grid.py`'s `new GeneralPath()` (`Grid.java:88`, no argument) gets;
        #: `ThresholdToSelection.java:402` passes `WIND_EVEN_ODD` explicitly. See the
        #: constants above for the one reader.
        self.winding = winding

    def append_polygon(self, xs, ys, n):
        """`GeneralPath.append(Polygon, false)`, which is `ThresholdToSelection.java:405`.

        `java.awt.Polygon`'s `PathIterator` is a `moveTo`, `npoints-1` `lineTo`s and a
        `closePath` — and `Path2D.append(PathIterator, connect=false)` copies them unchanged,
        so one polygon is one closed subpath and the `connect` argument decides nothing here.

        **A zero-point polygon appends nothing**, which is `PolygonPathIterator`'s
        constructor: `if (poly.npoints == 0) index = 1`, and `isDone()` is `index > npoints`,
        so the iterator is finished before it starts. `Outline.get_polygon` can return a
        one-point polygon (a two-point outline whose wraparound test is trivially collinear),
        and that one *does* append — a `moveTo` and a `closePath` — which is why the guard
        below is `n <= 0` and not `n < 3`.

        The coordinates are `int` on the way in and `float` on the way out, because
        `Path2D.Float.moveTo(double,double)` narrows: every integer an image coordinate can
        be is exact in a `float` up to 2^24, so the narrowing costs nothing at any image size
        this port can open and is applied anyway, by `move_to`/`line_to`.
        """
        if n <= 0:
            return
        self.move_to(xs[0], ys[0])
        for i in range(1, n):
            self.line_to(xs[i], ys[i])
        self.close_path()

    def move_to(self, x, y):
        self.segments.append(("M", f32(x), f32(y)))

    def line_to(self, x, y):
        self.segments.append(("L", f32(x), f32(y)))

    def quad_to(self, x1, y1, x2, y2):
        self.segments.append(("Q", f32(x1), f32(y1), f32(x2), f32(y2)))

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
        first = True
        x1 = x2 = y1 = y2 = 0.0
        for seg in self.segments:
            n = len(seg)
            if n == 3:
                x = seg[1]
                y = seg[2]
                if first:
                    x1 = x2 = x
                    y1 = y2 = y
                    first = False
                else:
                    if x < x1:
                        x1 = x
                    elif x > x2:
                        x2 = x
                    if y < y1:
                        y1 = y
                    elif y > y2:
                        y2 = y
            elif n > 1:
                for i in range(1, n, 2):
                    x = seg[i]
                    y = seg[i + 1]
                    if first:
                        x1 = x2 = x
                        y1 = y2 = y
                        first = False
                    else:
                        if x < x1:
                            x1 = x
                        elif x > x2:
                            x2 = x
                        if y < y1:
                            y1 = y
                        elif y > y2:
                            y2 = y
        if first:
            return 0.0, 0.0, 0.0, 0.0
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
        path.

        **The winding rule travels with the copy**, which is `new GeneralPath(Shape)`'s own
        behaviour: `Path2D.Float(Shape, AffineTransform)` takes `s.getPathIterator(at)` and
        that iterator reports the source path's `getWindingRule()`. A transform cannot change
        a winding rule, and a `translated` that dropped it would turn every hole of a
        `ThresholdToSelection` path into solid pixels at `get_mask`.
        """
        out = Path(self.winding)
        segs = self.segments
        if len(segs) >= 64:
            all_mlz = True
            for seg in segs:
                if len(seg) not in (1, 3):
                    all_mlz = False
                    break
            if all_mlz:
                import numpy as np

                xs = [seg[1] for seg in segs if len(seg) == 3]
                ys = [seg[2] for seg in segs if len(seg) == 3]
                if xs:
                    # Match `f32(seg[i] + dx)` bit-for-bit: float64 add then float32 narrow.
                    with np.errstate(over="ignore", invalid="ignore"):
                        tx = (np.asarray(xs, dtype=np.float64) + float(dx)).astype(np.float32).tolist()
                        ty = (np.asarray(ys, dtype=np.float64) + float(dy)).astype(np.float32).tolist()
                    k = 0
                    out_segs = []
                    append = out_segs.append
                    for seg in segs:
                        if len(seg) == 3:
                            append((seg[0], tx[k], ty[k]))
                            k += 1
                        else:
                            append(seg)
                    out.segments = out_segs
                    return out
        out_segs = out.segments
        for seg in segs:
            op = seg[0]
            if op == "Z":
                out_segs.append(seg)
                continue
            if len(seg) == 3:
                out_segs.append((op, f32(seg[1] + dx), f32(seg[2] + dy)))
                continue
            coords = []
            for i in range(1, len(seg), 2):
                coords.append(f32(seg[i] + dx))
                coords.append(f32(seg[i + 1] + dy))
            out_segs.append((op, *coords))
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


def from_array(shape_array):
    """`ShapeRoi(float[] shapeArray)`, `ShapeRoi.java:135-153`."""
    if shape_array is None:
        return None
    shape = make_shape_from_array(shape_array)               # :137
    if shape is None:
        return None
    return new(shape)                                        # :138-152


def make_shape_from_array(array):
    """`ShapeRoi.makeShapeFromArray(float[])`, `ShapeRoi.java:355-385`."""
    if array is None:                                        # :356
        return None
    s = Path(winding=WIND_EVEN_ODD)                          # :357
    idx = 0                                                  # :358
    length = len(array)
    while idx < length:                                      # :360-383
        seg_type = int(array[idx])
        idx += 1
        nc = n_coords(seg_type)
        if idx + nc > length:
            break
        if seg_type == SEG_MOVETO:
            s.move_to(array[idx], array[idx + 1])
        elif seg_type == SEG_LINETO:
            s.line_to(array[idx], array[idx + 1])
        elif seg_type == SEG_QUADTO:
            s.quad_to(array[idx], array[idx + 1], array[idx + 2], array[idx + 3])
        elif seg_type == SEG_CUBICTO:
            s.curve_to(array[idx], array[idx + 1], array[idx + 2],
                       array[idx + 3], array[idx + 4], array[idx + 5])
        elif seg_type == SEG_CLOSE:
            s.close_path()
        idx += nc
    return s


def get_shape_as_array(roi):
    """`ShapeRoi.getShapeAsArray()`, `ShapeRoi.java:751-773`."""
    if roi.shape is None:                                    # :758
        return None
    xb, yb = f32(x_base(roi)), f32(y_base(roi))              # :752
    arr: list[float] = []
    for seg in roi.shape.segments:                           # :762
        st = _SEG_TYPE[seg[0]]
        arr.append(float(st))                                # :764
        for i in range(1, len(seg), 2):                      # :767-768
            arr.append(f32(seg[i] + xb))
            arr.append(f32(seg[i + 1] + yb))
    return arr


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


# ---------------------------------------------------------------------------------------
# The parser — `trySimplify` and what is under it, built by #621
#
# `ThresholdToSelection.java:412` is `shape.trySimplify()` and it was the last statement of
# that class with nothing here behind it. What follows is `shapeToRoi` → `parsePath(ONE_ROI)`
# → `guessType` → `createRoi`, in ij1's own order, plus `getMask` and the `getFloatPolygon`
# it runs on. The module docstring's NOT TRANSCRIBED list is amended rather than appended to:
# `makeShapeFromArray` and `getLength` are still absent and are named at the statements
# that would reach them.
# ---------------------------------------------------------------------------------------


def x_base(roi):
    """`Roi.getXBase()`, Roi.java:2605-2610 — the float origin, or the integer one.

        if (bounds!=null) return bounds.x; else return x;

    Here rather than on `roi.Roi` because this module is the only caller: every `ShapeRoi`
    this port builds comes through `new` above, which sets `bounds` to nothing, so the two
    answers coincide today. Transcribed as the fork it is anyway — `createRoi` adds this to
    every vertex (`:572-573`) and `get_mask` subtracts it (`:1056`), and a reader checking
    either against ij1 needs to see which of the two origins is being used.
    """
    return roi.bounds[0] if roi.bounds is not None else roi.x


def y_base(roi):
    """`Roi.getYBase()`, Roi.java:2612-2617. See `x_base`."""
    return roi.bounds[1] if roi.bounds is not None else roi.y


def n_coords(segment_type):
    """`nCoords(int)`, ShapeRoi.java:400-414 — how many floats a segment carries.

    Two for a move or a line, four for a quadratic, six for a cubic, **zero for a close** —
    and that last one is what makes `parse_path`'s `if n_coords > 0` the statement that
    decides a closed subpath has as many vertices as it has corners rather than one more.

    ij1 throws `RuntimeException("Invalid Segment Type: ...")` on anything else; a
    `ValueError` is the nearest thing here with the same contract.
    """
    if segment_type in (SEG_MOVETO, SEG_LINETO):
        return 2
    if segment_type == SEG_QUADTO:
        return 4
    if segment_type == SEG_CUBICTO:
        return 6
    if segment_type == SEG_CLOSE:
        return 0
    raise ValueError(f"Invalid Segment Type: {segment_type}")


def all_integer(values):
    """`allInteger(float[])`, ShapeRoi.java:1207-1211 — `a[i] != (int)a[i]` for every element.

    The cast truncates toward zero, so `-3.0` is integral and `-3.5` is not, which is what
    `(int)` gives and what `float.is_integer()` gives; they agree on every finite value. On a
    NaN they do not — `(int)NaN` is 0 in Java and `float('nan').is_integer()` is False here —
    and the difference cannot be reached, because `parse_path` tests `isnan(uncal_length)`
    first and a NaN coordinate can only come from a curve.
    """
    return all(float(v).is_integer() for v in values)


def _java_div(numerator, denominator):
    """`double / double` with Java's answer for a zero divisor, which Python raises on.

    `guess_type`'s `polygonLength/(nSegments*Math.sqrt(nSegments))` divides by zero when the
    subpath has no vertices at all, and Java gives `NaN` for `0.0/0.0` and an infinity
    otherwise — both of which compare `>= 2` to a definite answer, where Python stops with a
    `ZeroDivisionError`. The branch is reachable only from an empty subpath, which no path
    this port builds contains; it is written out because *"cannot happen"* and *"raises a
    different exception than ij1"* are two different claims and only the first is true.
    """
    if denominator == 0.0:
        if numerator == 0.0:
            return float("nan")
        return math.copysign(float("inf"), numerator) * math.copysign(1.0, denominator)
    return numerator / denominator


def guess_type(n_segments, polygon_length, horizontal_vertical_int_only, force_trace,
               closed, force_angle=False, self_force_trace=False):
    """`guessType`, ShapeRoi.java:528-553 — *"the rules of conversion from
    `java.awt.geom.GeneralPath` to `ij.gui.Roi`"*.

    ij1's own comment on `longEdges` is the rule nobody would guess: *"For more segments,
    they should be longer to qualify for a polygon with handles: the threshold for the
    average segment length is 4.0 for 4 segments, 16.0 for 64 segments, 32.0 for 256
    segments"* — `polygonLength/(nSegments*sqrt(nSegments)) >= 2`.

    **This is the statement that decides the type of `Create Selection`'s whole cell.**
    `command-effects.tsv:112` records `9:…` on the 8-bit specimen and `4:…` on the 16-bit
    one, and `4` is `TRACED_ROI` — the arm at `:546-547`, taken because a traced outline of
    a noisy threshold has thousands of one-pixel edges and `longEdges` is therefore false.
    A region whose outline is four long sides takes `:544-545` instead and comes back a plain
    `RECTANGLE`.

    `forceAngle` and `this.forceTrace` are ij1 instance fields with public setters
    (`setForceAngle`, `setForceTrace`) that nothing in this port calls; they are parameters
    here, defaulting to ij1's own `false`, rather than module state nobody writes.
    """
    roi_type = roi_module.RECTANGLE                                     # :529
    if math.isnan(polygon_length):                                      # :530
        roi_type = roi_module.COMPOSITE                                 # :531
    else:
        long_edges = _java_div(                                         # :535
            polygon_length, n_segments * math.sqrt(n_segments)) >= 2
        if n_segments < 2:                                              # :536
            roi_type = NO_TYPE                                          # :537
        elif n_segments == 2:                                           # :538
            roi_type = NO_TYPE if closed else roi_module.LINE           # :539
        elif n_segments == 3 and not closed and force_angle:            # :540
            roi_type = roi_module.ANGLE                                 # :541
        elif (n_segments == 4 and closed and horizontal_vertical_int_only
                and long_edges and not force_trace and not self_force_trace):   # :542
            roi_type = roi_module.RECTANGLE                             # :543
        elif (closed and horizontal_vertical_int_only
                and (not long_edges or force_trace or self_force_trace)):       # :544
            roi_type = roi_module.TRACED_ROI                            # :545
        elif n_segments <= MAXPOLY or long_edges:                       # :546
            roi_type = roi_module.POLYGON if closed else roi_module.POLYLINE    # :547
        else:
            roi_type = roi_module.FREEROI if closed else roi_module.FREELINE    # :549
    return roi_type                                                     # :552


def create_roi(roi, x_points, y_points, roi_type):
    """`createRoi`, ShapeRoi.java:562-589 — *"creates a 'classical' (non-Shape) Roi object"*.

    The two statements before the switch are `Tools.addToArray(xPoints, (float)getXBase())`
    and its `y` twin, which put the subpath's selection-relative coordinates back into image
    coordinates. They are the mirror of the `ShapeRoi(Shape)` constructor's translate, and
    `new` above is where that translate is.

    **Two of the five arms are built and three refuse by name.** `RECTANGLE` and `TRACED_ROI`
    are the two a `ThresholdToSelection` path can produce — every vertex is an integer pixel
    corner, so `guess_type` reaches `:542` or `:544` and never the float arms — and the three
    left want `ij.gui.Line` and `ij.gui.PolygonRoi`'s **float** constructor
    (`PolygonRoi.java:148-158` and `makePolygonRelative:1552-1566`), which is a sub-pixel
    `bounds` and a vertex store relative to it. `ij1/roi.py:2240-2258` has that arithmetic for
    one caller (`line_area_mask`) and does not have the constructor, which is the difference
    between an arm this port could reach and one it has.

    The `RECTANGLE` arm's four `(int)` casts truncate toward zero and are **not** the
    bounding box of the vertices rounded: `(int)max - (int)min` can differ from
    `(int)(max-min)` and ij1 writes the first.
    """
    if roi_type == NO_TYPE or roi_type == roi_module.COMPOSITE:         # :563
        return None
    if (not x_points or not y_points
            or len(x_points) != len(y_points)):                         # :565
        return None
    xb, yb = f32(x_base(roi)), f32(y_base(roi))
    x_points = [f32(v + xb) for v in x_points]                          # :567, Tools.addToArray
    y_points = [f32(v + yb) for v in y_points]                          # :568
    if roi_type == roi_module.RECTANGLE:                                # :571
        x_min, x_max = min(x_points), max(x_points)                     # :572-573
        y_min, y_max = min(y_points), max(y_points)
        return roi_module.Roi(int(x_min), int(y_min),                   # :574-575
                              int(x_max) - int(x_min), int(y_max) - int(y_min))
    if roi_type == roi_module.TRACED_ROI:                               # :577
        return _polygon_roi(roi_module.to_int_r(x_points),              # :578
                            roi_module.to_int_r(y_points), roi_type)
    if roi_type in (roi_module.POLYGON, roi_module.FREEROI,             # :580
                    roi_module.POLYLINE, roi_module.FREELINE,
                    roi_module.ANGLE):
        if all_integer(x_points) and all_integer(y_points):
            return roi_module.polygon_roi_from_points(
                roi_module.to_int_r(x_points),
                roi_module.to_int_r(y_points),
                roi_type,
                sub_pixel=False,
            )
        return roi_module.polygon_roi_from_points(
            x_points, y_points, roi_type, sub_pixel=True,
        )
    if roi_type == roi_module.LINE and len(x_points) >= 2:              # :576
        return roi_module.line_roi(x_points[0], y_points[0], x_points[1], y_points[1])
    return None


def _polygon_roi(xs, ys, roi_type):
    """`new PolygonRoi(int[], int[], int, int)` reduced to its three load-bearing lines.

    `finishPolygon` (`PolygonRoi.java:569-584`) takes `new Polygon(xp, yp, n).getBounds()` and
    keeps it; `java.awt.Polygon.getBounds()` is `width = maxX - minX` and **not** `+1`, which
    is right for vertices that are pixel *corners* and would be wrong for a point list.
    `ij1/polygon_filler.traced_polygon_mask` is the same three lines for the other caller and
    its docstring is the longer account; this one does not build a mask, so the two are not
    the same function.

    PyFiji's `Roi.xs`/`ys` are **absolute image pixels** (`roi.Roi`'s own docstring) where
    `PolygonRoi` stores them relative to the box, so the subtraction ij1 makes at `:583` is
    not made here — `command_survey.roi_string` is the reader that makes it instead.
    """
    x0, y0 = min(xs), min(ys)
    return roi_module.Roi(x0, y0, max(xs) - x0, max(ys) - y0, type=roi_type,
                          xs=tuple(xs), ys=tuple(ys))


def _cplength(x0, y0, cx1, cy1, cx2, cy2, x2, y2):
    """`ShapeRoi.cplength`, `ShapeRoi.java:633-637`."""
    return (math.hypot(cx1 - x0, cy1 - y0)
            + math.hypot(cx2 - cx1, cy2 - cy1)
            + math.hypot(x2 - cx2, y2 - cy2))


def _qplength(x0, y0, cx, cy, x2, y2):
    """`ShapeRoi.qplength`, `ShapeRoi.java:640-643`."""
    return math.hypot(cx - x0, cy - y0) + math.hypot(x2 - cx, y2 - cy)


def _cbez_length(x0, y0, cx1, cy1, cx2, cy2, x2, y2, maxerror=MAXERROR):
    """`ShapeRoi.cBezLength`, `ShapeRoi.java:662-673`."""
    cl = math.hypot(x2 - x0, y2 - y0)
    pl = _cplength(x0, y0, cx1, cy1, cx2, cy2, x2, y2)
    if (pl - cl) / 2.0 > maxerror:
        x12 = (x0 + cx1) * 0.5
        y12 = (y0 + cy1) * 0.5
        cx = (cx1 + cx2) * 0.5
        cy = (cy1 + cy2) * 0.5
        x21 = (cx2 + x2) * 0.5
        y21 = (cy2 + y2) * 0.5
        cx12 = (x12 + cx) * 0.5
        cy12 = (y12 + cy) * 0.5
        cx21 = (cx + x21) * 0.5
        cy21 = (cy + y21) * 0.5
        mx = (cx12 + cx21) * 0.5
        my = (cy12 + cy21) * 0.5
        return (_cbez_length(x0, y0, x12, y12, cx12, cy12, mx, my, maxerror)
                + _cbez_length(mx, my, cx21, cy21, x21, y21, x2, y2, maxerror))
    return 0.5 * pl + 0.5 * cl


def _qbez_length(x0, y0, cx, cy, x2, y2, maxerror=MAXERROR):
    """`ShapeRoi.qBezLength`, `ShapeRoi.java:682-694`."""
    cl = math.hypot(x2 - x0, y2 - y0)
    pl = _qplength(x0, y0, cx, cy, x2, y2)
    if (pl - cl) / 2.0 > maxerror:
        x1c = (x0 + cx) * 0.5
        y1c = (y0 + cy) * 0.5
        cx2 = (cx + x2) * 0.5
        cy2 = (cy + y2) * 0.5
        mx = (x1c + cx2) * 0.5
        my = (y1c + cy2) * 0.5
        return (_qbez_length(x0, y0, x1c, y1c, mx, my, maxerror)
                + _qbez_length(mx, my, cx2, cy2, x2, y2, maxerror))
    return (2.0 * pl + cl) / 3.0


def parse_path(roi, task, rois, imp=None):
    """`parsePath`, `ShapeRoi.java:793-930`."""
    segments = roi.shape.segments if roi.shape is not None else []
    if not segments:                                                    # :794
        return 0.0
    pw, ph = 1.0, 1.0                                                   # :796
    cal = None
    if imp is not None and getattr(imp, "calibration", None) is not None:  # :797-801
        cal = imp.calibration
        pw = cal.pixel_width
        ph = cal.pixel_height
    xb, yb = f32(x_base(roi)), f32(y_base(roi))                         # :802-803
    x_points: list = []                                                 # :805-806
    y_points: list = []
    shape_array: list[float] = []                                       # :807
    get_length = task == GET_LENGTH                                     # :808
    n_sub_paths = 0                                                     # :809
    hor_vert_only = True                                                # :810
    closed = False                                                      # :811
    fcoords = [0.0] * 6                                                 # :813
    coords = [0.0] * 6                                                  # :814
    start_cal_x = start_cal_y = 0.0                                     # :815-816
    last_cal_x = last_cal_y = 0.0                                       # :817-818
    path_length = 0.0                                                   # :819
    total_length = 0.0                                                  # :820
    uncal_length = 0.0                                                  # :821
    done = False                                                        # :822
    index = 0
    while True:                                                         # :823
        if done:                                                        # :824
            seg_type = NO_SEGMENT_ANY_MORE
        else:
            segment = segments[index]
            seg_type = _SEG_TYPE[segment[0]]
            fcoords = list(segment[1:]) + [0.0] * (6 - (len(segment) - 1))
        count = 0                                                       # :825
        if not done:                                                    # :826
            count = n_coords(seg_type)                                  # :827
            if get_length:                                              # :828-831
                for k in range(count):
                    coords[k] = fcoords[k] * (pw if k % 2 == 0 else ph)
            index += 1                                                  # :834
            done = index >= len(segments)                               # :835
        if (seg_type == NO_SEGMENT_ANY_MORE
                or (seg_type == SEG_MOVETO and len(x_points) > 0)):     # :839
            closed = closed or (len(x_points) > 0                       # :841
                                and x_points[0] == x_points[-1]
                                and y_points[0] == y_points[-1])
            xpf = list(x_points)                                        # :842-843
            ypf = list(y_points)
            if (math.isnan(uncal_length)                                # :844-845
                    or not all_integer(xpf) or not all_integer(ypf)):
                hor_vert_only = False
            force_trace = get_length and ((not done) or n_sub_paths > 0)    # :846
            roi_type = guess_type(len(x_points), uncal_length,          # :847
                                  hor_vert_only, force_trace, closed)
            made = None                                                 # :848
            if roi_type == roi_module.COMPOSITE and rois is not None:   # :849-850
                sub_shape = make_shape_from_array(shape_array)
                holder = roi_module.Roi(0, 0, 1, 1, type=roi_module.COMPOSITE, shape=sub_shape)
                sxp, syp, _ = get_float_polygon(holder, FLATNESS, False, False, False)
                made = roi_module.polygon_roi_from_points(
                    sxp, syp, roi_module.FREEROI, sub_pixel=True)
            elif roi_type != NO_TYPE:                                   # :851-852
                made = create_roi(roi, xpf, ypf, roi_type)              # :854
            if rois is not None and made is not None:                   # :856
                rois.append(made)
            if task == ONE_ROI:                                         # :858
                if len(rois) > 1:                                       # :859
                    rois.clear()                                        # :860
                    rois.append(roi)                                    # :861
                    return 0.0                                          # :862
            if get_length and made is not None and not math.isnan(uncal_length):  # :863-867
                path_length = made.get_length(cal=cal)
            total_length += path_length                                 # :869
        if seg_type == NO_SEGMENT_ANY_MORE:                             # :871
            return total_length if get_length else 0                    # :872
        closed = False                                                  # :874
        if seg_type == SEG_MOVETO:                                      # :876
            x_points.clear()                                            # :877
            y_points.clear()                                            # :878
            shape_array.clear()
            n_sub_paths += 1                                            # :880
            path_length = 0                                             # :881
            start_cal_x = coords[0]                                     # :882
            start_cal_y = coords[1]                                     # :883
            closed = False                                              # :884
            hor_vert_only = True                                        # :885
        elif seg_type == SEG_LINETO:                                    # :887
            path_length += math.sqrt((last_cal_y - coords[1]) ** 2      # :888
                                     + (last_cal_x - coords[0]) ** 2)
        elif seg_type == SEG_QUADTO:                                    # :890
            if get_length:
                path_length += _qbez_length(
                    last_cal_x, last_cal_y, coords[0], coords[1], coords[2], coords[3]
                )
            uncal_length = float("nan")                                 # :895
        elif seg_type == SEG_CUBICTO:                                   # :896
            if get_length:
                path_length += _cbez_length(
                    last_cal_x, last_cal_y,
                    coords[0], coords[1], coords[2], coords[3], coords[4], coords[5],
                )
            uncal_length = float("nan")                                 # :901
        elif seg_type == SEG_CLOSE:                                     # :903
            path_length += math.sqrt((last_cal_x - start_cal_x) ** 2    # :904
                                     + (last_cal_y - start_cal_y) ** 2)
            fcoords[0] = x_points[0]                                    # :905
            fcoords[1] = y_points[0]                                    # :906
            closed = True                                               # :907
        if len(x_points) > 0 and seg_type in (SEG_LINETO, SEG_CLOSE):   # :912
            dx = f32(fcoords[0] - x_points[-1])                         # :913
            dy = f32(fcoords[1] - y_points[-1])                         # :914
            uncal_length += math.sqrt(dx * dx + dy * dy)                # :915
            if dx != 0.0 and dy != 0.0:                                 # :916
                hor_vert_only = False
        if count > 0:                                                   # :918
            x_points.append(fcoords[count - 2])                         # :919
            y_points.append(fcoords[count - 1])                         # :920
            last_cal_x = coords[count - 2]                              # :921
            last_cal_y = coords[count - 1]                              # :922
        shape_array.append(float(seg_type))                             # :925
        for k in range(0, count, 2):                                    # :926-927
            shape_array.append(f32(fcoords[k] + xb))
            shape_array.append(f32(fcoords[k + 1] + yb))


def shape_to_roi(roi):
    """`shapeToRoi`, ShapeRoi.java:501-511 — *"attempts to convert this ShapeRoi into a single
    non-composite Roi"*.

        PathIterator pIter = shape.getPathIterator(new AffineTransform());
        ArrayList rois = new ArrayList();
        parsePath(pIter, ONE_ROI, rois);
        if (rois.size() == 1) return (Roi)rois.get(0); else return null;

    **The identity transform is not a no-op in Java and is one here.** `getPathIterator(new
    AffineTransform())` hands back the segments with an identity applied — `Path2D`'s iterator
    checks `at == null || at.isIdentity()` and copies the coordinates either way — so what
    `parse_path` walks is the segment list, which is what `Path.segments` is.

    `rois.size() == 1` is true in two different ways and both are ij1's: one subpath that
    became a classical roi, **or** `parse_path`'s `ONE_ROI` bail, which clears the list and
    puts `this` in it. So this returns the `ShapeRoi` itself for a multi-subpath shape, and
    `try_simplify`'s `null` test never sees it.
    """
    if roi.shape is None or not isinstance(roi.shape, Path):            # :502
        return None
    rois: list = []                                                     # :504
    parse_path(roi, ONE_ROI, rois)                                      # :506
    return rois[0] if len(rois) == 1 else None                          # :507-510


def get_rois(roi):
    """`getRois`, ShapeRoi.java:468-495 — converts this `ShapeRoi` into a list of `Roi`s.

    Parses each subpath of `roi.shape` via `parse_path(roi, ALL_ROIS, rois)`.
    `savedRois` (`:421-425`, `:471-472`) is deprecated and has no caller in PyFiji,
    and `roi.shape` is always a `Path` (`GeneralPath`) rather than `Rectangle2D.Double`,
    `Ellipse2D.Double`, `Line2D.Double`, or `Polygon` (`:474-486`).
    """
    if roi.shape is None or not isinstance(roi.shape, Path):            # :469, :486
        return []                                                       # :470
    rois: list = []                                                     # :473
    parse_path(roi, ALL_ROIS, rois)                                     # :492
    return rois                                                         # :494


def shape_to_rois(roi):
    """Alias for `get_rois`, matching `ShapeRoi.java`'s `@see #shapeToRois()` javadoc."""
    return get_rois(roi)


def try_simplify(roi):
    """`trySimplify`, ShapeRoi.java:518-521 — the last statement of
    `ThresholdToSelection.getRoi`.

        Roi roi = shapeToRoi();
        return (roi==null) ? this : roi;

    *"an ij.gui.Roi object, which is either the non-composite roi, or this ShapeRoi (if such a
    conversion is not possible) or null if this is an empty roi"* — and the javadoc's third
    case cannot happen through `shapeToRoi`, which answers `null` only for a shape that is not
    a `GeneralPath` or a `rois` list of some size other than one.

    **`copyAttributes` is ij1's own caveat and is not called here**: its javadoc says *"for
    showing as a Roi, one should apply copyAttributes"*, and `ThresholdToSelection:412` does
    not — so the stroke colour, fill colour and name of the composite are dropped on the floor
    by ij1 too, and a port that copied them would be the one diverging.
    """
    if roi is None:
        return None
    simplified = shape_to_roi(roi)                                      # :519
    return roi if simplified is None else simplified                    # :520


def _roi_bool_mask(roi):
    """Rasterize ``roi`` into ``(x, y, mask_bool)`` or ``None`` if empty."""
    import numpy as np

    if roi is None:
        return None
    if roi.is_line():                                                   # :270-271
        roi = roi_module.convert_line_to_area(roi)
        if roi is None:
            return None
    if roi.type == roi_module.POINT:                                    # :310-323
        xs = roi.xs if roi.xs else (roi.x,)
        ys = roi.ys if roi.ys else (roi.y,)
        if not xs or not ys:
            return None
        ixs = [int(math.floor(v)) for v in xs]
        iys = [int(math.floor(v)) for v in ys]
        x0, y0 = min(ixs), min(iys)
        w = max(ixs) - x0 + 1
        h = max(iys) - y0 + 1
        mask = np.zeros((h, w), dtype=bool)
        for px, py in zip(ixs, iys, strict=False):
            mask[py - y0, px - x0] = True
        return x0, y0, mask
    if roi.width <= 0 or roi.height <= 0:
        return None
    if roi.type == roi_module.COMPOSITE and (
            roi.shape is None or not roi.shape.segments):
        return None
    if roi.type == roi_module.RECTANGLE and roi.corner_diameter == 0:   # :286
        return roi.x, roi.y, np.ones((roi.height, roi.width), dtype=bool)
    raw_mask = roi_module.get_mask(roi)
    if raw_mask is None:
        return None
    mask = np.asarray(raw_mask) > 0
    if not np.any(mask):
        return None
    return roi.x, roi.y, mask


def _trace_bool_mask(gx0, gy0, out_mask):
    """Trace a boolean mask at ``(gx0, gy0)`` back into an IJ1 ``Roi`` or ``None``."""
    import numpy as np

    from pyfiji.ij1 import image_plus, threshold_to_selection
    from pyfiji.ij1.image_processor import Plane

    if not np.any(out_mask):
        return None
    plane = Plane(
        np.where(out_mask, np.uint8(255), np.uint8(0)),
        image_plus.GRAY8,
    )
    roi = threshold_to_selection.convert(plane, 255.0, 255.0)
    if roi is None:
        return None
    bx, by, _, _ = roi.bounds_rect()
    roi.set_location(bx + gx0, by + gy0)
    return try_simplify(roi)


def unary_op(r1, r2, op):
    """`unaryOp(ShapeRoi, int)`, ShapeRoi.java:216-239 — 2D boolean set operation.

    Rasterizes ``r1`` and ``r2`` onto their common integer bounding box, applies ``op``
    (``OR``, ``AND``, ``XOR``, or ``NOT``), traces the resulting mask via
    ``threshold_to_selection.convert``, shifts back to image coordinates, and simplifies
    via ``try_simplify``. Returns ``None`` when the resulting region is empty.
    """
    import numpy as np

    if op not in (OR, AND, XOR, NOT):
        raise ValueError(f"Invalid ShapeRoi boolean op: {op}")

    b1 = _roi_bool_mask(r1)
    b2 = _roi_bool_mask(r2)

    if op == AND:                                                       # :226
        if b1 is None or b2 is None:
            return None
        x1, y1, m1 = b1
        x2, y2, m2 = b2
        h1, w1 = m1.shape
        h2, w2 = m2.shape
        gx0 = max(x1, x2)
        gy0 = max(y1, y2)
        gx1 = min(x1 + w1, x2 + w2)
        gy1 = min(y1 + h1, y2 + h2)
        if gx1 <= gx0 or gy1 <= gy0:
            return None
        out_mask = (
            m1[gy0 - y1:gy1 - y1, gx0 - x1:gx1 - x1]
            & m2[gy0 - y2:gy1 - y2, gx0 - x2:gx1 - x2]
        )
    elif op == NOT:                                                     # :228
        if b1 is None:
            return None
        if b2 is None:
            return (_trace_bool_mask(b1[0], b1[1], b1[2])
                    if r1.is_line() else try_simplify(r1.clone()))
        x1, y1, m1 = b1
        x2, y2, m2 = b2
        h1, w1 = m1.shape
        h2, w2 = m2.shape
        gx0, gy0 = x1, y1
        ox0 = max(x1, x2)
        oy0 = max(y1, y2)
        ox1 = min(x1 + w1, x2 + w2)
        oy1 = min(y1 + h1, y2 + h2)
        if ox1 <= ox0 or oy1 <= oy0:
            return (_trace_bool_mask(x1, y1, m1)
                    if r1.is_line() else try_simplify(r1.clone()))
        out_mask = m1.copy()
        out_mask[oy0 - y1:oy1 - y1, ox0 - x1:ox1 - x1] &= ~m2[
            oy0 - y2:oy1 - y2, ox0 - x2:ox1 - x2
        ]
    else:                                                               # :225, :227 (OR / XOR)
        if b1 is None and b2 is None:
            return None
        if b1 is None:
            return (_trace_bool_mask(b2[0], b2[1], b2[2])
                    if r2.is_line() else try_simplify(r2.clone()))
        if b2 is None:
            return (_trace_bool_mask(b1[0], b1[1], b1[2])
                    if r1.is_line() else try_simplify(r1.clone()))
        x1, y1, m1 = b1
        x2, y2, m2 = b2
        h1, w1 = m1.shape
        h2, w2 = m2.shape
        gx0 = min(x1, x2)
        gy0 = min(y1, y2)
        gx1 = max(x1 + w1, x2 + w2)
        gy1 = max(y1 + h1, y2 + h2)
        gw, gh = gx1 - gx0, gy1 - gy0
        g1 = np.zeros((gh, gw), dtype=bool)
        g2 = np.zeros((gh, gw), dtype=bool)
        g1[y1 - gy0:y1 - gy0 + h1, x1 - gx0:x1 - gx0 + w1] = m1
        g2[y2 - gy0:y2 - gy0 + h2, x2 - gx0:x2 - gx0 + w2] = m2
        out_mask = (g1 | g2) if op == OR else (g1 ^ g2)

    return _trace_bool_mask(gx0, gy0, out_mask)


def or_(r1, r2):
    """`ShapeRoi.or(ShapeRoi)`, ShapeRoi.java:193 — union of ``r1`` and ``r2``."""
    return unary_op(r1, r2, OR)                                         # :193


def and_(r1, r2):
    """`ShapeRoi.and(ShapeRoi)`, ShapeRoi.java:200 — intersection of ``r1`` and ``r2``."""
    return unary_op(r1, r2, AND)                                        # :200


def xor_(r1, r2):
    """`ShapeRoi.xor(ShapeRoi)`, ShapeRoi.java:208 — symmetric difference of ``r1`` and ``r2``."""
    return unary_op(r1, r2, XOR)                                        # :208


def not_(r1, r2):
    """`ShapeRoi.not(ShapeRoi)`, ShapeRoi.java:214 — set difference ``r1`` minus ``r2``."""
    return unary_op(r1, r2, NOT)                                        # :214


def _pt_seg_dist_sq(x1, y1, x2, y2, px, py):
    """`Line2D.ptSegDistSq` for De Casteljau flattening."""
    x2 -= x1
    y2 -= y1
    px -= x1
    py -= y1
    dotprod = px * x2 + py * y2
    if dotprod <= 0.0:
        projlen_sq = 0.0
    else:
        px = x2 - px
        py = y2 - py
        dotprod = px * x2 + py * y2
        projlen_sq = 0.0 if dotprod <= 0.0 else (dotprod * dotprod) / (x2 * x2 + y2 * y2)
    len_sq = px * px + py * py - projlen_sq
    return 0.0 if len_sq < 0.0 else len_sq


def _flatten_quad(xp, yp, x1, y1, cx, cy, x2, y2, flat_sq, level=0, limit=10):
    if level < limit and _pt_seg_dist_sq(x1, y1, x2, y2, cx, cy) >= flat_sq:
        x1c = (x1 + cx) * 0.5
        y1c = (y1 + cy) * 0.5
        cx2 = (cx + x2) * 0.5
        cy2 = (cy + y2) * 0.5
        mx = (x1c + cx2) * 0.5
        my = (y1c + cy2) * 0.5
        _flatten_quad(xp, yp, x1, y1, x1c, y1c, mx, my, flat_sq, level + 1, limit)
        _flatten_quad(xp, yp, mx, my, cx2, cy2, x2, y2, flat_sq, level + 1, limit)
    else:
        xp.append(f32(x2))
        yp.append(f32(y2))


def _flatten_cubic(xp, yp, x1, y1, cx1, cy1, cx2, cy2, x2, y2, flat_sq, level=0, limit=10):
    d1 = _pt_seg_dist_sq(x1, y1, x2, y2, cx1, cy1)
    d2 = _pt_seg_dist_sq(x1, y1, x2, y2, cx2, cy2)
    if level < limit and max(d1, d2) >= flat_sq:
        x12 = (x1 + cx1) * 0.5
        y12 = (y1 + cy1) * 0.5
        cx = (cx1 + cx2) * 0.5
        cy = (cy1 + cy2) * 0.5
        x21 = (cx2 + x2) * 0.5
        y21 = (cy2 + y2) * 0.5
        cx12 = (x12 + cx) * 0.5
        cy12 = (y12 + cy) * 0.5
        cx21 = (cx + x21) * 0.5
        cy21 = (cy + y21) * 0.5
        mx = (cx12 + cx21) * 0.5
        my = (cy12 + cy21) * 0.5
        _flatten_cubic(xp, yp, x1, y1, x12, y12, cx12, cy12, mx, my, flat_sq, level + 1, limit)
        _flatten_cubic(xp, yp, mx, my, cx21, cy21, x21, y21, x2, y2, flat_sq, level + 1, limit)
    else:
        xp.append(f32(x2))
        yp.append(f32(y2))


def get_float_polygon(roi, flatness, separate_subpaths, add_point_for_close,
                      absolute_coord):
    """`getFloatPolygon(Shape, double, boolean, boolean, boolean)`, `ShapeRoi.java:1124-1169`."""
    if roi.shape is None:                                               # :1125
        return None
    xp: list = []                                                       # :1127-1128
    yp: list = []
    sub_path_start = 0                                                  # :1131
    flat_sq = flatness * flatness
    cur_x = cur_y = 0.0
    start_x = start_y = 0.0
    for segment in roi.shape.segments:                                  # :1132
        seg_type = _SEG_TYPE[segment[0]]                                # :1133
        if seg_type == SEG_MOVETO:                                      # :1135
            if (separate_subpaths and len(xp) > 0                       # :1136
                    and not math.isnan(xp[-1])):
                xp.append(float("nan"))                                 # :1137
                yp.append(float("nan"))                                 # :1138
            sub_path_start = len(xp)                                    # :1140
            cur_x, cur_y = segment[1], segment[2]
            start_x, start_y = cur_x, cur_y
            xp.append(cur_x)                                            # :1142, the fallthrough
            yp.append(cur_y)                                            # :1143
        elif seg_type == SEG_LINETO:                                    # :1141
            cur_x, cur_y = segment[1], segment[2]
            xp.append(cur_x)                                            # :1142
            yp.append(cur_y)                                            # :1143
        elif seg_type == SEG_QUADTO:
            _flatten_quad(xp, yp, cur_x, cur_y, segment[1], segment[2],
                          segment[3], segment[4], flat_sq)
            cur_x, cur_y = segment[3], segment[4]
        elif seg_type == SEG_CUBICTO:
            _flatten_cubic(xp, yp, cur_x, cur_y, segment[1], segment[2],
                           segment[3], segment[4], segment[5], segment[6], flat_sq)
            cur_x, cur_y = segment[5], segment[6]
        else:                                                           # :1145, SEG_CLOSE
            cur_x, cur_y = start_x, start_y
            if len(xp) > sub_path_start:
                is_closed = (xp[-1] == xp[sub_path_start]               # :1146
                             and yp[-1] == yp[sub_path_start])
                if add_point_for_close and not is_closed:               # :1147
                    xp.append(xp[sub_path_start])                       # :1148
                    yp.append(yp[sub_path_start])                       # :1149
                elif is_closed:                                         # :1150
                    xp.pop()                                            # :1151
                    yp.pop()                                            # :1152
            if (separate_subpaths and len(xp) > 0                       # :1154
                    and not math.isnan(xp[-1])):
                xp.append(float("nan"))                                 # :1155
                yp.append(float("nan"))                                 # :1156
    if absolute_coord:                                                  # :1163
        xb, yb = f32(x_base(roi)), f32(y_base(roi))
        xp = [f32(v + xb) for v in xp]                                  # :1164
        yp = [f32(v + yb) for v in yp]                                  # :1165
    n = len(xp)                                                         # :1167
    if n > 0 and math.isnan(xp[n - 1]):                                 # :1168
        n -= 1
    return xp, yp, n                                                    # :1169


def get_length(roi, imp=None) -> float:
    """`ShapeRoi.getLength()`, `ShapeRoi.java:621-625` via `parse_path(GET_LENGTH)`."""
    if roi.shape is None:
        return 0.0
    return float(parse_path(roi, GET_LENGTH, None, imp=imp))


def _fill_non_zero_mask(xp, yp, n, x_off, y_off, width, height):
    """Scanline fill for `WIND_NON_ZERO` matching ImageJ's half-pixel center convention."""
    import numpy as np

    mask = np.zeros((height, width), dtype=np.uint8)
    edges = []
    sub_start = 0
    for i in range(n + 1):
        at_sep = (i == n) or math.isnan(xp[i]) or math.isnan(yp[i])
        if at_sep:
            if i - sub_start >= 2:
                x1 = xp[i - 1] - x_off
                y1 = yp[i - 1] - y_off
                x2 = xp[sub_start] - x_off
                y2 = yp[sub_start] - y_off
                if y1 != y2:
                    edges.append((x1, y1, x2, y2, 1 if y2 > y1 else -1))
            sub_start = i + 1
        else:
            if i > sub_start:
                x1 = xp[i - 1] - x_off
                y1 = yp[i - 1] - y_off
                x2 = xp[i] - x_off
                y2 = yp[i] - y_off
                if y1 != y2:
                    edges.append((x1, y1, x2, y2, 1 if y2 > y1 else -1))
    if not edges or width <= 0 or height <= 0:
        return mask
    for y in range(height):
        yc = y + 0.5
        crossings = []
        for x1, y1, x2, y2, wdir in edges:
            ymin, ymax = (y1, y2) if y1 < y2 else (y2, y1)
            if ymin <= yc < ymax:
                xc = x1 + (yc - y1) * (x2 - x1) / (y2 - y1) + 1e-8
                crossings.append((xc, wdir))
        if not crossings:
            continue
        crossings.sort(key=lambda item: item[0])
        winding = 0
        span_start = None
        for xc, wdir in crossings:
            prev_w = winding
            winding += wdir
            if prev_w == 0 and winding != 0:
                span_start = xc
            elif prev_w != 0 and winding == 0 and span_start is not None:
                x_lo = max(0, min(width, int(span_start + 0.5)))
                x_hi = max(0, min(width, int(xc + 0.5)))
                if x_hi > x_lo:
                    mask[y, x_lo:x_hi] = 255
                span_start = None
    return mask


def get_mask(roi):
    """`getMask`, `ShapeRoi.java:1034-1060` — byte mask for even-odd or non-zero winding."""
    if roi.shape is None:                                               # :1035
        return None
    from pyfiji.ij1.polygon_filler import PolygonFiller

    xp, yp, n = get_float_polygon(roi, FILL_FLATNESS, True, False, False)   # :1057
    x_off = f32(x_base(roi) - roi.x)
    y_off = f32(y_base(roi) - roi.y)
    if roi.shape.winding != WIND_EVEN_ODD:
        return _fill_non_zero_mask(xp, yp, n, x_off, y_off, roi.width, roi.height)
    filler = PolygonFiller()                                            # :1058
    filler.set_polygon_float(xp, yp, n, x_off, y_off)
    return filler.get_mask(roi.width, roi.height)                       # :1059
