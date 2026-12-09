"""TRANSCRIPTION — ij/gui/Arrow.java, and the box a `BasicStroke` decides.

`Arrow extends Line`, so `RoiDecoder` builds one on the line arm (`:252-270`) and it
reports runtime type `5` — `LINE`. But it **overrides `getBounds`** (`Arrow.java:287-292`)
and the override does not return the endpoints' envelope:

    public Rectangle getBounds() {
        Roi roi = getShapeRoi();
        if (roi!=null) return roi.getBounds();
        else return super.getBounds();
    }

So an arrow's box depends on its head size, its style and its stroke width, and the four
arrows in `Image with Overlay` are wider and taller than their own endpoints by 2 to 30 px.
`getFloatBounds()` is *not* overridden and still reports the endpoints — the measurement
carries both columns, and they disagree on every one of the four.

## The chain, and where it stops being geometry we can write down

`getShapeRoi` (`:226-236`) is three steps:

1. `getPath()` (`:106-139`) — a `GeneralPath` of straight segments from `calculatePoints`.
   Two subpaths: the shaft, then the head as an open polyline.
2. `BasicStroke(strokeWidth, CAP_BUTT, JOIN_MITER).createStrokedShape(path)` — the
   *outline* of the stroked path, as a shape.
3. `ShapeRoi(path).or(ShapeRoi(strokedShape))` — an `Area` union, whose integer bounds
   become the ROI's `x`, `y`, `width`, `height`.

Only the box survives, and that is what makes this tractable: the union's bounding box is
the outward-rounded envelope of **every vertex of the stroked outline**, and the stroked
outline of a polyline under `CAP_BUTT`/`JOIN_MITER` has vertices in exactly two places —
the four corners of each segment's offset rectangle, and one miter point per interior join
that is within the miter limit. Nothing here rasterises, flattens or resolves a curve,
because there are no curves; `Area`'s exact bounds over a polygon are its vertices' extremes.

**The path's own vertices are inside that envelope**, since `CAP_BUTT` puts each endpoint
at the midpoint of its cap, so step 3's union does not widen step 2's box. Stated because
it is why the union can be skipped rather than because it is obvious.

## What is checked, and at what scale

`docs/wayfinder/roi-bounds-arrows.tsv` is **4620** cases from ij1's own `Arrow.getBounds`:
eleven endpoint pairs (the four in evidence plus four cardinal directions, a diagonal, an
arrow shorter than its own head, and a zero-length one), all five styles, seven head sizes,
six stroke widths, single and double. `tests/test_roi_bounds.py` §4 runs every one through
this module. Four cases would have been a model nobody checked — `BAR` and `HEADLESS` are
in the source and in no sample, and the miter limit only bites at a sharp join.

## The quirk worth naming: a double-headed arrow's box misses one head

`getBounds` calls `getShapeRoi()` **once**, and `getShapeRoi` knows nothing about
`doubleHeaded` — only `draw` and `drawPixels` do the `flipEnds()`/second-shape dance
(`:54-58`, `:262-278`). What `doubleHeaded` *does* reach is `calculatePoints`, which moves
the tail inward by `shaftWidth*2` (`:160-162`) to make room for the second head. So a
double-headed arrow reports a box that is **short by one arrowhead at the tail**, and
`Image with Overlay`'s ROI 9 is one: reported `96,214,91,121` against endpoints
`(93,340)-(186,215)`, so the drawn tail head at x=93 is 3 px outside its own bounds. That
is ij1's answer and it is what `img.ovl` records, so it is reproduced rather than fixed.
"""
from __future__ import annotations

import itertools
import math
import struct

# `Arrow.java:15` — `public static final int FILLED=0, NOTCHED=1, OPEN=2, HEADLESS=3,
# BAR=4;`
FILLED, NOTCHED, OPEN, HEADLESS, BAR = 0, 1, 2, 3, 4

#: `Arrow.java:16` — the names, in the same order, for a refusal or a dialog to use.
STYLES = ("Filled", "Notched", "Open", "Headless", "Bar")

#: `Arrow.java:28` — `private static Stroke defaultStroke = new BasicStroke();` and
#: `getShape`/`getShapeRoi` build `new BasicStroke(w, CAP_BUTT, JOIN_MITER)`. A
#: `BasicStroke` with no miterlimit argument takes **10.0f**
#: (`java.awt.BasicStroke`'s two- and three-argument constructors), and that is the
#: number the bevel fallback below compares against. Not ij1's constant — the JDK's
#: default, reached by ij1 declining to pass one.
#:
#: **NO ARROW CAN REACH IT, AND THE THRESHOLD IS THE WAY TO SAY THAT.** The sharpest join
#: an `Arrow` can produce is `|μ| = 2.9241` — `NOTCHED`, whose tip and base half-angles are
#: fixed at 20 and 120 degrees by `calculatePoints` — measured over 120 directions × 9
#: lengths × 5 styles × 10 head sizes × 9 stroke widths × single/double. So the bevel arm is
#: **structurally** unreachable from this class rather than merely unreached by the
#: specimens, which is a stronger statement and a different one.
#:
#: Stated as the gap (2.9241 against 10) rather than as *"cannot fire"*, per `CONTEXT.md`'s
#: thirty-third caution: a threshold says when to look again and a verdict does not. A
#: `Line`, a `PolygonRoi` or any future caller of `stroked_bounds` can make a spike, so the
#: arm is live code — and `tests/test_roi_bounds.py` drives it on a synthetic chain so it is
#: exercised while no arrow needs it.
MITER_LIMIT = 10.0

#: The measurement above, so the claim is a number a test can fail on rather than prose.
SHARPEST_ARROW_MITER = 2.9241

#: `Arrow.java:23` — `private double headSize = 10;  // 0-30`. The comment is the range
#: `RoiDecoder` half-enforces; see `head_size_from_bytes`.
DEFAULT_HEAD_SIZE = 10.0


def calculate_points(x1, y1, x2, y2, style=FILLED, head_size=DEFAULT_HEAD_SIZE,
                     stroke_width=2.0, double_headed=False):
    """`Arrow.calculatePoints`, `Arrow.java:143-216`. Returns the five `(x, y)` points.

    Indexed as ij1 indexes them into its `float[10]`: `0` tail, `1` head-back, `2` left
    point, `3` head tip, `4` right point.

    **float32, because ij1's array is `float[]`.** Every one of the five is written through
    a `(float)` cast (`:160-212`), so the values that reach `getPath` have been rounded to
    single precision while the trigonometry that produced them ran in double. Reproduced by
    rounding each component at the same point — `_f32` — rather than carrying doubles
    through, because a coordinate landing within 1e-7 of an integer is exactly where
    `Math.ceil` in the caller changes its answer.

    `getXBase()`/`getYBase()` are 0 for a `Line` built from absolute coordinates
    (`Line.java`'s `x1R = x1d - x` with `x = 0`), so `x1d..y2d` are the arguments
    unchanged and the base terms at `:153-156` are transcribed as the identity they are.

    The length cascade at `:147-152` is six statements and each one matters:

        double length = 8+10*shaftWidth*0.5;    // 8 + 5*w, not 8 + 10*w
        length = length*(headSize/10.0);        // headSize 0 kills the head entirely
        length -= shaftWidth*1.42;
        if (style==NOTCHED) length*=0.74;
        if (style==OPEN)    length*=1.32;
        if (length<0.0 || style==HEADLESS) length=0.0;

    The `-= shaftWidth*1.42` runs **before** the two style multipliers, so a wide shaft
    with a small head can drive `length` negative and the last line clamps it — which is
    the `length>0` else-arm at `:175-178`, where the tip sits on the endpoint itself.
    """
    shaft_width = float(stroke_width)
    length = 8 + 10 * shaft_width * 0.5                              # :147
    length = length * (head_size / 10.0)                             # :148
    length -= shaft_width * 1.42                                     # :149
    if style == NOTCHED:                                             # :150
        length *= 0.74
    if style == OPEN:                                                # :151
        length *= 1.32
    if length < 0.0 or style == HEADLESS:                            # :152
        length = 0.0

    x1d, y1d, x2d, y2d = float(x1), float(y1), float(x2), float(y2)
    dx, dy = x2d - x1d, y2d - y1d
    arrow_length = math.sqrt(dx * dx + dy * dy)
    # ij1 divides unguarded (`:159`), so a zero-length arrow gives NaN in Java too. Python
    # raises instead of producing NaN, so the degenerate case is named rather than allowed
    # to differ: ij1's `getShapeRoi` catches the resulting exception and `getBounds` falls
    # through to `super.getBounds()`. `None` is that fall-through, and the caller takes it.
    if arrow_length == 0.0:
        return None
    dx, dy = dx / arrow_length, dy / arrow_length

    pts = [[0.0, 0.0] for _ in range(5)]
    if double_headed and style != HEADLESS:                          # :160-162
        pts[0] = [_f32(x1d + dx * shaft_width * 2.0), _f32(y1d + dy * shaft_width * 2.0)]
    else:                                                            # :163-166
        pts[0] = [_f32(x1d), _f32(y1d)]

    if length > 0:                                                   # :167-174
        factor = 1.3 if style == OPEN else 1.42
        pts[3] = [_f32(x2d - dx * shaft_width * factor),
                  _f32(y2d - dy * shaft_width * factor)]
        if style == BAR:                                             # :171-174
            pts[3] = [_f32(x2d - dx * shaft_width * 0.5),
                      _f32(y2d - dy * shaft_width * 0.5)]
    else:                                                            # :175-178
        pts[3] = [_f32(x2d), _f32(y2d)]

    # `:179` — the angle is taken from the **float32** tail and tip, not from the doubles.
    alpha = math.atan2(pts[3][1] - pts[0][1], pts[3][0] - pts[0][0])
    sl = 0.0
    if style in (FILLED, HEADLESS):                                  # :182-188
        tip = math.radians(20.0)
        base = math.radians(90.0)
        pts[1] = [_f32(pts[3][0] - length * math.cos(alpha)),
                  _f32(pts[3][1] - length * math.sin(alpha))]
        sl = length * math.sin(base) / math.sin(base + tip)
    elif style == NOTCHED:                                           # :189-195
        tip = math.radians(20)
        base = math.radians(120)
        pts[1] = [_f32(pts[3][0] - length * math.cos(alpha)),
                  _f32(pts[3][1] - length * math.sin(alpha))]
        sl = length * math.sin(base) / math.sin(base + tip)
    elif style == OPEN:                                              # :196-201
        tip = math.radians(25)
        pts[1] = list(pts[3])
        sl = length
    elif style == BAR:                                               # :202-208
        tip = math.radians(90)
        pts[1] = list(pts[3])
        sl = length
    else:
        raise ValueError(f"Arrow style {style} is not one of {STYLES}")

    pts[2] = [_f32(pts[3][0] - sl * math.cos(alpha + tip)),          # :211-212
              _f32(pts[3][1] - sl * math.sin(alpha + tip))]
    pts[4] = [_f32(pts[3][0] - sl * math.cos(alpha - tip)),          # :216-217
              _f32(pts[3][1] - sl * math.sin(alpha - tip))]          # :214-215
    return [(p[0], p[1]) for p in pts]


def _f32(v):
    """A Java `(float)` cast. `struct` because Python has only float64."""
    return struct.unpack("<f", struct.pack("<f", v))[0]


def subpaths(points, style=FILLED):
    """`Arrow.getPath`, `Arrow.java:106-139` — as the two polylines it actually draws.

        path.moveTo(tail);      path.lineTo(headback);
        path.moveTo(headback);
        if (style==OPEN) path.moveTo(left); else path.lineTo(left);
        path.lineTo(tip); path.lineTo(right); path.lineTo(headback);

    A `moveTo` starts a new subpath, so `OPEN` has **three** where the others have two —
    and that is not cosmetic: a subpath boundary is a `CAP_BUTT` end rather than a
    `JOIN_MITER` join, and a miter at the head-back of an open arrowhead would stick out
    where a butt cap does not.

    The `outline` branch above these lines (`:116-127`) computes `headShaftRatio` and
    changes **no point**; it only feeds `getOutlineWidth`, which `draw` uses for a stroke
    width. So `outline` cannot move `getBounds` — measured across the sweep, and the
    reason it is not a parameter here.
    """
    tail, headback, left, tip, right = points
    if style == OPEN:
        return [[tail, headback], [headback], [left, tip, right, headback]]
    return [[tail, headback], [headback, left, tip, right, headback]]


def stroked_bounds(points, stroke_width, style=FILLED):
    """The integer box `ShapeRoi.or` leaves behind — which is **not** the union's box.

    THE EXTRA PIXEL, AND IT IS A FLOAT32 ROUND TRIP RATHER THAN GEOMETRY
    ===================================================================
    The obvious model — outward-round the union's real extent — is right for an arrow
    pointing east and one pixel too narrow for the same arrow pointing west. Measured,
    for `(200,100)→(100,100)` with a 2 px shaft and a size-3 head:

        Area(path) ∪ Area(stroked)  spans x in [99.91619133974878, 200.0]
        its own getBounds()                       x=99  width=101
        ij1's Arrow.getBounds()                   x=99  width=102

    `ShapeRoi.unaryOp` (`ShapeRoi.java:216-239`) is where the pixel appears. It takes the
    union's `getBounds()` for the **origin**, then re-derives the **size** from the shape
    after a round trip that loses precision:

        Rectangle r = a1.getBounds();                      // 99, width 101
        at.translate(-r.x, -r.y);
        setShape(new GeneralPath(at.createTransformedShape(a1)));
        x = r.x;  y = r.y;                                 // size never re-read from r

    and `setShape` (`:1074-1083`) does `width = shape.getBounds().width`. **`GeneralPath`
    is `Path2D.Float`**, so every coordinate is rounded to float32 on the way in, and
    `Path2D.getBounds2D` then computes `width` as a float subtraction. Translating by
    `-99` turns an exact `200.0` far edge into `101.0` and a `99.916…` near edge into
    `0.916…`, and float32 cannot hold both to the precision their difference needs:

        float(0.916191339…) + float(101.0 - 0.916191339…) = 101.00000023841858

    which `Math.ceil` sends to 102. Pointing east the near edge translates to exactly
    `0.0`, the addition is exact, and the answer is 101. So the direction of the arrow
    decides whether the pixel appears, through nothing but where the fraction sits.

    This is `CONTEXT.md`'s twelfth caution with a geometry in it — a value that survives a
    narrower type only by luck — and it is reproduced rather than corrected because
    `img.ovl` records ij1's answer. 731 of the 4620 measured cases have it; a model
    without the round trip gets 3889 right and looks fine on the four arrows in evidence,
    three of which point west and one of which is diagonal.
    """
    xs, ys = [], []
    half = stroke_width / 2.0
    for chain in subpaths(points, style):
        _accumulate_chain(chain, half, xs, ys)
    if not xs:
        return None
    x, width = _axis(min(xs), max(xs))
    y, height = _axis(min(ys), max(ys))
    return x, y, width, height


def _axis(lo, hi):
    """One axis of `unaryOp`'s answer as `(origin, extent)`. See `stroked_bounds`.

    `origin` is `Rectangle2D.getBounds()`'s `floor` over the **double** extent — that is
    `r.x`, which `unaryOp` keeps. `extent` is the same method applied to the extent after
    a float32 round trip through `GeneralPath`, which is where the pixel comes from.
    """
    origin = math.floor(lo)
    near = _f32(lo - origin)                       # what GeneralPath stores
    far = _f32(hi - origin)
    extent = _f32(far - near)                      # Path2D.getBounds2D's subtraction
    # `math.floor(near)` is 0 whenever `near` is in [0, 1), which is every case a
    # `floor`-derived origin can produce — kept because it is `Rectangle2D.getBounds()`'s
    # own second term and because float32 rounding can carry `near` to exactly 1.0.
    return origin, math.ceil(near + extent) - math.floor(near)


def _accumulate_chain(chain, half, xs, ys):
    """One subpath's stroked outline, as the points its outline has corners at.

    Transcribed from `sun.java2d.pisces.Stroker` — the OpenJDK renderer JDK 8 uses for
    `BasicStroke.createStrokedShape` (Marlin arrived in 9, Ductus is Oracle's). Two
    contributions, and they are the whole of `CAP_BUTT` + `JOIN_MITER`:

    * per segment, the four corners of its offset rectangle — `p ± half*n` and
      `q ± half*n`, from `computeOffset` (`Stroker.java:132-142`) and the two
      `emitLineTo` pairs at `:377-381`. `CAP_BUTT` adds no extension along the segment,
      so the endpoints need no special case.
    * per interior vertex, **one** miter point — not two. `drawJoin` (`:503-528`) decides
      the side from the turn direction:

          boolean cw = isCW(pdx, pdy, dx, dy);      // pdx*dy <= pdy*dx  (:152-157)
          drawMiter(pdx, pdy, x0, y0, dx, dy, omx, omy, mx, my, cw);

      and `drawMiter` (`:318-351`) negates all four offsets when `rev`, so the emitted
      point is `v - half*μ` when the turn is anticlockwise and `v + half*μ` when it is
      clockwise, with `μ = (n1+n2)/(1+n1·n2)`.

      **Emitting both is the error that looks right.** The other intersection is the
      inner corner where the two offset rectangles overlap, and for a *shallow* join it
      sits inside them and changes no bound — which is why a both-sides model gets 3889
      of 4620 cases and fails only where the arrowhead is sharp. At the tip of a
      size-3 head on a 15 px shaft the wrong side lands 3 px outside the box.

    The limit is `lenSq < miterLimitSq` with `miterLimitSq = (miterLimit*lineWidth2)²`
    (`:126-127`), so it is `|μ| < 10` — **strict**, and the bevel it falls back to adds
    no point the segment corners have not already contributed. A reversal drives the
    denominator to zero, and Pisces gets `±inf`/`NaN` out of `computeIntersection` there
    and fails the same comparison; the guard below is that outcome spelled positively.

    A zero-length segment (a repeated vertex, or a `chain` of one point as `OPEN`'s
    middle subpath is) has no offset — `computeOffset` returns `0,0` for `len==0` — so it
    contributes only its own position.
    """
    if len(chain) == 1:
        xs.append(chain[0][0])
        ys.append(chain[0][1])
        return

    directions, normals = [], []
    for (px, py), (qx, qy) in itertools.pairwise(chain):
        dx, dy = qx - px, qy - py
        seg = math.hypot(dx, dy)
        directions.append((dx, dy))
        if seg == 0.0:
            normals.append(None)
            xs.append(px)
            ys.append(py)
            continue
        nx, ny = -dy / seg, dx / seg
        normals.append((nx, ny))
        for cx, cy in ((px, py), (qx, qy)):
            xs.extend((cx + half * nx, cx - half * nx))
            ys.extend((cy + half * ny, cy - half * ny))

    # The joins: vertex i+1 sits between segments i and i+1.
    for i in range(len(normals) - 1):
        n1, n2 = normals[i], normals[i + 1]
        if n1 is None or n2 is None:            # `drawMiter`'s dx==0&&dy==0 early return
            continue
        if n1 == n2:                            # `mx==omx && my==omy` — collinear
            continue
        denom = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        # `denom == 0` is an exact reversal, where the offset lines are parallel and the
        # intersection is at infinity: Pisces gets `NaN`/`inf` out of `computeIntersection`
        # and fails `lenSq < miterLimitSq`, which is this `continue`. `denom < 0` is
        # unreachable for unit normals (`n1·n2 >= -1`), so the `<=` is one live half and
        # one arithmetic impossibility — spelled as one test because that is what the
        # comparison against the limit does downstream anyway.
        if denom <= 0.0:
            continue
        mx = (n1[0] + n2[0]) / denom
        my = (n1[1] + n2[1]) / denom
        if math.hypot(mx, my) >= MITER_LIMIT:
            continue
        (pdx, pdy), (dx, dy) = directions[i], directions[i + 1]
        # `isCW`, `:152-157`. Pisces' own offset is `(dy, -dx)`, the negative of the
        # normal above, so its `rev` branch and this sign are the same statement twice.
        sign = 1.0 if pdx * dy <= pdy * dx else -1.0
        vx, vy = chain[i + 1]
        xs.append(vx + sign * half * mx)
        ys.append(vy + sign * half * my)


def bounds(x1, y1, x2, y2, style=FILLED, head_size=DEFAULT_HEAD_SIZE,
           stroke_width=2.0, double_headed=False):
    """`Arrow.getBounds`, `Arrow.java:287-292`. `(x, y, width, height)`.

    **A zero-length arrow reports `0,0,0,0`, and it does not reach `super.getBounds()`.**
    `calculatePoints` divides by its own length (`:159`), which in Java yields `NaN` rather
    than throwing, so every point of the path is `NaN`; `createStrokedShape` of that path
    is *empty*, `Area` of it is empty, and `ShapeRoi.setShape` reads `(0,0,0,0)` off the
    empty shape's bounds. So `getShapeRoi` returns a non-null ShapeRoi at the origin and
    the `else` arm at `:291` is unreachable from here — measured, on all 420 zero-length
    cases in the sweep. Python raises where Java produces `NaN`, so the case is named
    rather than allowed to differ.
    """
    points = calculate_points(x1, y1, x2, y2, style, head_size, stroke_width,
                              double_headed)
    if points is None:
        return 0, 0, 0, 0
    box = stroked_bounds(points, float(stroke_width), style)
    return box if box is not None else (0, 0, 0, 0)
