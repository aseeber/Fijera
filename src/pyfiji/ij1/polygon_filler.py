"""TRANSCRIPTION — ij/process/PolygonFiller.java, the scan-line polygon mask.

The first rasteriser in PyFiji, and it arrived for one caller:
`MaximumFinder.deleteParticle` (`:1101-1114`) hands a wand-traced outline to
`new PolygonRoi(..., Roi.TRACED_ROI)` and then fills `ip.getMask()`. That mask is
this class — `PolygonRoi.getMask` (`PolygonRoi.java:1236-1251`) builds a
`PolygonFiller`, calls `setPolygon(xp, yp, nPoints)` and returns
`pf.getMask(width, height)`.

WHAT THIS IS *NOT*: THE OVAL MASK, WHICH IS `oval_mask.py`
==========================================================

[#96](https://github.com/aseeber/PyFiji/issues/96) asked what a class below the command
level gets in place of an `ImageProcessor`, and one of its open questions was
`Roi.getMask()` — the thing `plugin_filter_runner.mask_of` refused for a non-rectangular
selection. It split that question and filed the oval half as
[#121](https://github.com/aseeber/PyFiji/issues/121). **This settles neither half**, and
the difference is worth stating so nobody reads it as settled:

  * `OvalRoi.getMask` is *not* this. It walks the ellipse analytically
    (`OvalRoi.java:403-425`), and a polygon approximation of an oval would disagree
    with it.
  * `Roi.getMask()` on the base rectangle returns **null**, which is the case
    `mask_of` already answers.
  * What this settles is *one* subclass' mask — a traced polygon with integer
    vertices, which is the only kind `deleteParticle` makes. The float arm of
    `buildEdgeTable` (`:121-150`), which is what a spline or sub-pixel polygon
    needs, was a named absence below until
    [#426](https://github.com/aseeber/PyFiji/issues/426) and is now built; the
    **spline** half of `PolygonRoi.getMask`'s three-way choice still is not, because
    nothing here fits a spline.

So the honest summary is that #96's rasteriser question is now **one case smaller**,
not answered.

> **RE-POINTED (#121).** The first bullet — *"`OvalRoi.getMask` is not this"* — is right,
> #96 measured how right, and the oval
> half is now built — [`oval_mask.py`](oval_mask.py), byte-identical across 153 boxes to
> `(y-cy)²/(h/2)² + (x-cx)²/(w/2)² <= 1` at `cx=(w-1)/2`, `cy=(h-1)/2`. It is **not** a
> second rasteriser: it is a per-pixel predicate, and its whole risk is that centre.
> Which sharpens what *this* file is — the polygon arm is the one with real rasterisation
> in it, and the oval arm never was.
>
> **The two are wired together in one place, and it is a measurement rather than a
> definition.** `ImageProcessor.fillOval` (`:1338-1343`) is `new OvalRoi(...).getPolygon()`
> handed to `fillPolygon` — so ij1's own oval *fill* is `oval_mask`'s array traced by
> `wand.py` and refilled by this class, a round trip whose fixed point
> `docs/wayfinder/plugin-mechanisms.md` §1 measured box by box. Nothing calls that route
> here yet; when something does, this is the sentence that says the identity was checked
> rather than assumed.
>
> What is still open is `PolygonRoi.getMask()` itself, which is three choices this class
> does not make: which arm a given roi takes, how the mask's box is sized for a vertex list
> that is **not** a wand outline (`traced_polygon_mask` below settles that for a traced one
> and says so), and `ShapeRoi` for a composite. `mask_of`'s refusal names all three.

THE CONVENTIONS THAT DECIDE EVERY BOUNDARY PIXEL — AND WHICH OF THEM THIS CALLER USES
====================================================================================

ij1's own header explains two, and a transcription that ignores either is wrong at the
edges of a *general* polygon:

  * **Outline coordinates and pixel coordinates differ by half a pixel.** Pixel (0,0)
    is the square between (0,0) and (1,1), so a vertex at x=3 is the *left edge* of
    pixel 3. `ex` therefore carries `x1 + 0.5*slope + 1e-8` (`:115`): the x of the edge
    at the *centre* of row `y1`, not at its top.
  * **The `1e-8` shifts the boundary a hair left**, so a point exactly on a boundary
    rounds inside on the right and outside on the left.

**Neither of them does anything for the only caller, and this paragraph claimed the
opposite until the mutation pass said otherwise.** A wand-traced outline is
**rectilinear**: every edge runs along a pixel boundary, so it is either horizontal —
dropped at `:106` — or vertical, and a vertical edge has `slope == 0`. Measured across all
36 traced polygons the seven specimens produce: the set of distinct `eslope` values is
exactly `{0.0}`. That one fact makes **seven** of this class's mechanisms inert here:

  * `0.5*slope` is 0, so the half-pixel shift adds nothing;
  * `ex` is therefore an integer plus `1e-8`, and `(int)(k + 1e-8 + 0.5) == k` with the
    whisker, without it, and with it pointing the other way — all three agree;
  * `updateXCoordinates` adds 0 each row, so `ex` never moves;
  * so `sortActiveEdges` is never re-entered from `:228`, the order being already sorted;
  * and the two clamps `x1 > width` and `y < min(height, yMax+1)` sit exactly on their
    bounds, because `traced_polygon_mask` sizes the mask from the same vertices.

They are transcribed anyway, because they are the class and the float arm will need them —
but they are named here as **inert for this caller** rather than defended as load-bearing.
That distinction is the honest one: a second caller with a diagonal edge reaches all
seven, and `docs/wayfinder/watershed.md` records what such a caller would be.

> **THE SECOND CALLER ARRIVED, AND IT HAS DIAGONAL EDGES**
> ([#426](https://github.com/aseeber/PyFiji/issues/426)). `Edit ▸ Fill` on a wide straight
> line is `Roi.convertLineToArea` (`Roi.java:2751`), which builds a `RotatedRectRoi` out of
> four **float** vertices at whatever angle the line was dragged at — so `eslope` is no
> longer `{0.0}`, `updateXCoordinates` moves `ex` every row, and `sortActiveEdges` is
> re-entered from `:228`. All seven of the mechanisms above are live on that path, and
> `docs/wayfinder/filler-reference.tsv`'s `row`/`fill`/`wideline` cell is what grades them:
> the paragraph above predicted the caller and this is it.

`(int)(ex + 0.5)` is Java's cast, which truncates **toward zero**, and Python's `int()`
on a float does the same — so the rounding needs no helper. It is not `round`, and for
the negative `ex` a leftward slope can produce, truncation and floor differ.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **`fill(ip, r)`** (`:159-161`), which draws into an `ImageProcessor` rather than
    returning a mask. `deleteParticle` takes the mask route.
  * **`printEdges`/`printActiveEdges`** (`:276-289`), two `IJ.log` debug dumps.
  * **`sedge`, the sorted edge table.** ij1 allocates it, fills it with `0..edges-1`
    and never sorts it — its own comment at `:41` says "currently not used". It is
    transcribed as the identity it is, because `activateEdges` and
    `shiftXValuesAndActivate` both walk `sedge[i]` rather than `i`, and a reader
    checking those loops against ij1 needs the indirection to be there.
"""
from __future__ import annotations

import math

import numpy as np


class PolygonFiller:
    """`PolygonFiller`, both arms. One instance per mask, as ij1's caller does.

    ij1 reuses a `PolygonFiller` across calls and `allocateArrays` only grows — which
    matters because `buildEdgeTable` writes `ex[edges]` for a running `edges` and leaves
    the tail holding the *previous* polygon's values. Nothing reads past `edges`, so the
    stale tail is unobservable; `PolygonRoi.getMask` makes a fresh filler anyway.
    """

    def __init__(self):
        self.x = None
        self.y = None
        self.xf = None           # the float arm's vertices (`:33-34`)
        self.yf = None
        self.x_offset = 0.0      # `:35-36`, the fractional part of the polygon's position
        self.y_offset = 0.0
        self.n = 0
        self.edges = 0
        self.active_edges = 0
        self.ex = None           # x at the current row, `double`
        self.ey1 = None          # upper y
        self.ey2 = None          # lower y
        self.eslope = None       # inverse slope dx/dy
        self.sedge = None
        self.aedge = None
        self.y_min = 0
        self.y_max = 0

    def set_polygon(self, x, y, n):
        """`setPolygon(int[], int[], int)`, `:62-66`. The arrays are **not copied**."""
        self.x = x
        self.y = y
        self.n = n

    def set_polygon_float(self, xf, yf, n, x_offset=0.0, y_offset=0.0):
        """`setPolygon(float[], float[], int, double, double)`, `:70-77`.

        **`x = y = null` is the first statement**, and it is not tidiness: it is what
        `buildEdgeTable` switches on (`:103`, `if (x != null)`). So the two `setPolygon`
        overloads are one field's worth of state and a filler that had been given integer
        vertices answers float ones after this call, which is why this sets them to `None`
        rather than leaving them.

        The offsets are the **fractional** part of the polygon's position:
        `PolygonRoi.getMask` passes `getXBase()-x` and `getYBase()-y` (`:1243-1245`), the
        difference between the float bounds and the integer box the mask is built at.

        Here as of [#426](https://github.com/aseeber/PyFiji/issues/426), which is the first
        caller with a sub-pixel polygon: `Roi.convertLineToArea` on a straight line builds a
        `RotatedRectRoi` out of four `float` vertices (`RotatedRectRoi.java:81-98`), and
        `Edit ▸ Fill` on a wide line selection is the menu row that reaches it.
        """
        self.x = self.y = None                                     # `:71`
        self.xf = xf
        self.yf = yf
        self.n = n
        self.x_offset = x_offset
        self.y_offset = y_offset

    def allocate_arrays(self, n):
        """`allocateArrays`, `:80-89`.

        `aedge` is length `n` here as it is there, and that length is what bounds
        `activateEdges`' shift — a polygon whose active-edge count reached `n` would
        raise here and throw `ArrayIndexOutOfBoundsException` there. Kept the same size
        rather than made generous, because a mask that silently grew an array would hide
        the same bug.
        """
        if self.ex is None or n > len(self.ex):
            self.ex = [0.0] * n
            self.ey1 = [0] * n
            self.ey2 = [0] * n
            self.sedge = [0] * n
            self.aedge = [0] * n
            self.eslope = [0.0] * n

    def build_edge_table(self):
        """`buildEdgeTable`, `:96-156` — one entry per non-horizontal side.

        `polyStart` is 0 throughout on the integer arm; the float arm below is what moves
        it, and the closing index `iplus1` reads as ij1's either way.

        **Both arms are here as of [#426](https://github.com/aseeber/PyFiji/issues/426)**,
        and the differences between them are three and none of them is the coordinate type:

          * the float arm skips a side **that never reaches row 0** (`y1<=0 && y2<=0`,
            `:133`), where the integer arm skips only horizontals;
          * it rounds each end to a pixel row **before** testing for a horizontal, so two
            float ends 0.4 apart are one horizontal side there and two sloping ones here;
          * `ex` is `x1f + (y1 - y1f + 0.5)*slope` rather than `x1 + 0.5*slope`, which is
            the same half-pixel shift measured from the **rounded** row rather than from
            the vertex.

        The `1e-8` on both is ij1's and is a tie-break, not a rounding: it pushes a vertex
        that lands exactly on a pixel boundary to the right of it.
        """
        self.y_min = 0x7FFFFFFF                                  # Integer.MAX_VALUE
        self.y_max = -0x80000000                                 # Integer.MIN_VALUE
        self.edges = 0
        poly_start = 0                                           # `:100`
        for i in range(self.n):
            iplus1 = poly_start if i == self.n - 1 else i + 1     # `:102`
            if self.x is None:                                    # `:121`, the float arm
                if math.isnan(self.xf[iplus1]):                   # `:122-123`
                    iplus1 = poly_start
                if math.isnan(self.xf[i]):                        # `:124-127`
                    poly_start = i + 1
                    continue
                y1f = self.yf[i] + self.y_offset                  # `:128-129`
                y2f = self.yf[iplus1] + self.y_offset
                x1f = self.xf[i] + self.x_offset
                x2f = self.xf[iplus1] + self.x_offset
                y1 = math.floor(y1f + 0.5)                        # `:130`, Math.round
                y2 = math.floor(y2f + 0.5)                        # `:131`
                if y1 == y2 or (y1 <= 0 and y2 <= 0):             # `:133-134`
                    continue
                if y1 > y2:                                       # `:135-142`
                    y1, y2 = y2, y1
                    y1f, y2f = y2f, y1f
                    x1f, x2f = x2f, x1f
                slope = (x2f - x1f) / (y2f - y1f)                 # `:143`
                self.ex[self.edges] = x1f + (y1 - y1f + 0.5) * slope + 1e-8   # `:144`
                self.ey1[self.edges] = y1
                self.ey2[self.edges] = y2
                self.eslope[self.edges] = slope
                if y1 < self.y_min:
                    self.y_min = y1
                if y2 > self.y_max:
                    self.y_max = y2
                self.edges += 1                                    # `:151`
                continue
            y1 = self.y[i]
            y2 = self.y[iplus1]
            x1 = self.x[i]
            x2 = self.x[iplus1]
            if y1 == y2:                                          # `:106-107`
                continue                                          # ignore horizontals
            if y1 > y2:                                           # `:108-113`
                y1, y2 = y2, y1
                x1, x2 = x2, x1
            slope = (x2 - x1) / (y2 - y1)                          # `:114`, a double
            self.ex[self.edges] = x1 + 0.5 * slope + 1e-8          # `:115`
            self.ey1[self.edges] = y1
            self.ey2[self.edges] = y2
            self.eslope[self.edges] = slope
            if y1 < self.y_min:
                self.y_min = y1
            if y2 > self.y_max:
                self.y_max = y2
            self.edges += 1                                        # `:151`
        for i in range(self.edges):                                # `:153-154`
            self.sedge[i] = i
        self.active_edges = 0

    def get_mask(self, width, height):
        """`getMask`, `:164-168` — a `(height, width)` uint8 array of 0 and 255."""
        mask = np.zeros((height, width), dtype=np.uint8)
        self.fill_byte_processor_mask(mask, width, height)
        return mask

    def fill_byte_processor_mask(self, mask, width, height):
        """`fillByteProcessorMask`, `:171-199` — the scan-line loop itself.

        Two lines that look like slips and are not:

          * **`if (yMin != 0)`** at `:180`, not `if (yMin < 0)`. So a polygon starting at
            row 7 also calls `shiftXValuesAndActivate(7)` — which activates every edge
            with `ey1 < 7 <= ey2`, of which there are none, and then sorts an empty list.
            The call is a no-op for every polygon whose top is inside the mask, and the
            branch is transcribed rather than collapsed because the `yMin < 0` case is
            real and reaches it by the same door.
          * **`x1 > width` clamps to `width`**, not `width-1` (`:190`), because the inner
            loop is `x < x2` — a half-open span. Clamping to `width-1` would drop the
            last column of every polygon that runs off the right edge.
        """
        self.allocate_arrays(self.n)
        self.build_edge_table()
        y_start = self.y_min if self.y_min > 0 else 0               # `:179`
        if self.y_min != 0:                                        # `:180-181`
            self.shift_x_values_and_activate(y_start)
        flat = mask.reshape(-1)
        for y in range(y_start, min(height, self.y_max + 1)):       # `:183`
            self.remove_inactive_edges(y)                          # `:184`
            self.activate_edges(y)                                 # `:185`
            offset = y * width
            for i in range(0, self.active_edges, 2):               # `:187`
                x1 = int(self.ex[self.aedge[i]] + 0.5)             # `:188-190`
                if x1 < 0:
                    x1 = 0
                if x1 > width:
                    x1 = width
                x2 = int(self.ex[self.aedge[i + 1]] + 0.5)         # `:191-193`
                if x2 < 0:
                    x2 = 0
                if x2 > width:
                    x2 = width
                flat[offset + x1:offset + x2] = 255                # `:194-195`
            self.update_x_coordinates()                            # `:197`

    def shift_x_values_and_activate(self, y_start):
        """`shiftXValuesAndActivate`, `:205-214` — catch up the edges a clipped top skipped."""
        for i in range(self.edges):
            index = self.sedge[i]
            if self.ey1[index] < y_start <= self.ey2[index]:       # `:208`
                self.ex[index] += self.eslope[index] * (y_start - self.ey1[index])
                self.aedge[self.active_edges] = index
                self.active_edges += 1
        self.sort_active_edges()

    def update_x_coordinates(self):
        """`updateXCoordinates`, `:217-230` — one row of slope, and re-sort only if needed."""
        x1 = -1.7976931348623157e308                               # -Double.MAX_VALUE
        sorted_ = True
        for i in range(self.active_edges):
            index = self.aedge[i]
            x2 = self.ex[index] + self.eslope[index]
            self.ex[index] = x2
            if x2 < x1:
                sorted_ = False
            x1 = x2
        if not sorted_:
            self.sort_active_edges()

    def sort_active_edges(self):
        """`sortActiveEdges`, `:233-243` — a selection sort, and it is **not stable**.

        `for (int j=i; ...)` starts at `i`, and the swap is unconditional, so two edges
        with equal `ex` can exchange places. That is invisible in the mask — a zero-width
        span is empty either way — and is transcribed literally because the *order* of
        `aedge` is what pairs edge `i` with edge `i+1` in the fill loop.
        """
        for i in range(self.active_edges):
            minimum = i
            for j in range(i, self.active_edges):
                if self.ex[self.aedge[j]] < self.ex[self.aedge[minimum]]:
                    minimum = j
            self.aedge[minimum], self.aedge[i] = self.aedge[i], self.aedge[minimum]

    def remove_inactive_edges(self, y):
        """`removeInactiveEdges`, `:246-257`. Note `y >= ey2` retires an edge, so the
        row containing an edge's lower vertex is *not* filled by it — which is the
        horizontal-boundary convention the header states."""
        i = 0
        while i < self.active_edges:
            index = self.aedge[i]
            if y < self.ey1[index] or y >= self.ey2[index]:
                for j in range(i, self.active_edges - 1):
                    self.aedge[j] = self.aedge[j + 1]
                self.active_edges -= 1
            else:
                i += 1

    def activate_edges(self, y):
        """`activateEdges`, `:260-273` — an insertion sort by `ex`, so the list stays sorted."""
        for i in range(self.edges):
            edge = self.sedge[i]
            if y == self.ey1[edge]:
                index = 0
                while (index < self.active_edges
                       and self.ex[edge] > self.ex[self.aedge[index]]):
                    index += 1
                for j in range(self.active_edges - 1, index - 1, -1):
                    self.aedge[j + 1] = self.aedge[j]
                self.aedge[index] = edge
                self.active_edges += 1


def traced_polygon_mask(xpoints, ypoints, npoints):
    """`new PolygonRoi(xp, yp, n, Roi.TRACED_ROI).getMask()`, and its bounds.

    Returns `(x, y, mask)` — the bounding rectangle's origin and a
    `(height, width)` uint8 mask of 0 and 255, where `width`/`height` are the
    rectangle's. **The whole of `PolygonRoi` this needs is three lines**, and this is why
    it lives here rather than as a `PolygonRoi` class in `roi.py`: PyFiji's `Roi` is a
    value object with no mask, `roi.py` names the eleven subclasses as absent, and inventing
    a partial `PolygonRoi` for one caller would be the shape
    [ADR 0007](../../../docs/adr/0007-image-data-model.md) declined for
    `ImageProcessor`.

    `finishPolygon` (`PolygonRoi.java:569-584`) is those three lines:

        Rectangle r = new Polygon(xp, yp, nPoints).getBounds();
        x = r.x;  y = r.y;  width = r.width;  height = r.height;
        for (...) { xp[i] -= x;  yp[i] -= y; }

    **`java.awt.Polygon.getBounds()` gives `width = maxX - minX`, not `+1`** — which is
    right here and would be wrong for a point list. The wand's vertices are pixel
    *corners*, so a region spanning pixels 3..7 traces vertices 3..8 and the rectangle is
    5 wide. A `+1` would put a phantom column of mask outside the traced region.

    **It also mutates the caller's arrays in place**, because the `TRACED_ROI` arm at
    `PolygonRoi.java:39-46` assigns `xp = xPoints` without copying while every other type
    copies. `Wand.autoOutline` overwrites `xpoints` from index 0 on its next call, so the
    aliasing costs ij1 nothing — and this function copies rather than relying on that,
    since a Python caller has no reason to expect its list to change.

    An empty outline (`npoints == 0`) is not reached: `deleteParticle` checks
    `wand.npoints == 0` first and logs instead (`:1103-1106`).
    """
    xs = [int(v) for v in xpoints[:npoints]]
    ys = [int(v) for v in ypoints[:npoints]]
    x0, y0 = min(xs), min(ys)
    width = max(xs) - x0
    height = max(ys) - y0
    pf = PolygonFiller()
    pf.set_polygon([v - x0 for v in xs], [v - y0 for v in ys], npoints)
    return x0, y0, pf.get_mask(width, height)
