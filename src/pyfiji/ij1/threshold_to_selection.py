"""TRANSCRIPTION — ij/plugin/filter/ThresholdToSelection.java, the outline tracer.

427 lines of ij1, written and public-domained by Johannes Schindelin in June 2006, and the
class behind `Edit ▸ Selection ▸ Create Selection`. Built by
[#621](https://github.com/aseeber/PyFiji/issues/621), which is the ticket that found out
what it really costs: the whole of it is `getRoi:233-416`, **one pass over the image that
builds every outline at once**, and the two statements under it
(`new ShapeRoi(path)`, `shape.trySimplify()`) are `ij1/shape_roi.py`'s.

ij1's own callers are six: `ij.plugin.Selection` (`:653`, `:671`), `ij.gui.Roi`,
`ij.plugin.frame.ColorThresholder` (`:588-601`), `ij.plugin.RoiEnlarger` (`:232`, `:242`),
`ij.plugin.filter.ParticleAnalyzer` (`:917`) and the two interpolators. Of those,
`particle_analyzer`'s is the one this port had already walked to and stopped at, and
`roi_enlarger`'s and `color_thresholder`'s sentences are corrected on this commit rather
than left (§"where the other callers stand" below).

ONE PASS, TWO ROW BUFFERS, AND AN OUTLINE PER COLUMN BOUNDARY
==============================================================
`getRoi` walks `y` from `0` to `h` **inclusive** — one row past the image, so the bottom
edge of the last row of pixels gets closed — and `x` from `0` to `w` inclusive for the same
reason. It keeps:

* `prevRow` / `thisRow`, `boolean[w+2]` each, **swapped** rather than copied at `:246`, with
  `thisRow[x+1]` meaning *pixel (x, y) is selected*. The `+1` is what makes `thisRow[0]` and
  `thisRow[w+1]` free sentinels, so the loop never tests a bound;
* `outline[w+1]`, one slot per **column boundary**: `outline[x]` is the outline still open at
  the top-left corner of pixel (x, y) and `outline[x+1]` at its top-right;
* `xAfterLowerRightCorner` / `oAfterLowerRightCorner`, the pair that keeps an 8-connected
  NW–SE diagonal one polygon instead of a staircase of rectangles. ij1's own comment at
  `:224-231` is the explanation and it is not decoration: without it *"a one-pixel-wide line
  with angle between 0 and -90 deg would be converted to many separate rectangular
  segments"*.

Points go on so that **the inside is on the left** of each consecutive pair, which makes a
filled area run counterclockwise and a hole run clockwise; the `GeneralPath` is
`WIND_EVEN_ODD` (`:402`), so the winding is not what distinguishes them — the even-odd rule
is. That matters here because `shape_roi.get_mask` fills through
`ij.process.PolygonFiller`, whose scan-line crossing parity **is** the even-odd rule.

WHAT A `float` THRESHOLD HAS TO DO WITH ADR 0007, AND THE ONE DEVIATION THIS MODULE MAKES
==========================================================================================
ij1's `convert(ImageProcessor)` is five statements and two of them are
`min = (float)ip.getMinThreshold()` and `max = (float)ip.getMaxThreshold()` (`:43-44`).
**PyFiji has no processor-level threshold** — ADR 0007's #154 addendum put it on the
`ImagePlus`, and `ij1/image_statistics.py:196` and `ij1/z_axis_profiler.py:115` are two of
the refusals that name its absence. So those two statements cannot be transcribed where ij1
writes them, and `convert` below takes the pair as arguments instead.

**This is a deviation in where two numbers come from and in nothing else**, and it is the
smallest form the relocation can take: `run(imp)` below is ij1's `run(ImagePlus)` with the
reads put back (off `imp.min_threshold` / `imp.max_threshold`, which is where ADR 0007 keeps
them), and `particle_analyzer`'s caller passes `255, 255` because ij1's `:916` is literally
`mask.setThreshold(255, 255, NO_LUT_UPDATE)` one statement before `convert(mask)` — a write
and a read of the same two numbers across a field this port does not have. Naming the pair
is what makes that pair of statements one statement here rather than an absence.

The narrowing is kept: both are put through `float32` on the way in, because ij1's fields
are `float` and `selected` compares a `float` pixel against them. For an 8- or 16-bit
threshold the narrowing is exact and for a 32-bit one it need not be.

`selected` IS A PURE PREDICATE AND IS EVALUATED ONCE PER PIXEL, NOT ONCE PER TEST
=================================================================================
`:50-53` is `ip.getf(x,y)` compared against the two bounds, and `getRoi` calls it `w*h`
times — once per pixel, at `:249` and `:252`, each pixel read exactly once because the row
buffers are what the rest of the loop tests. This module computes the same predicate for the
whole plane in one `numpy` expression and indexes it. **That is an evaluation-order change
and not a behaviour change**: the predicate reads one pixel, writes nothing, and `>=`/`<=`
on `float32` is the same comparison element-wise as it is scalar — NaN included, which
answers false on both sides there and here.

`setup` keeps `DOES_8G|DOES_16|DOES_32|NO_CHANGES` (`:420`) for `PlugInFilterRunner` menu
gating, while `convert`/`run(ImagePlus)` accept any `ImageProcessor` directly and call
`ip.getf(x, y)` (`:50-53`). For `ColorProcessor`, `getf(x, y)` (`ColorProcessor.java:324-326`)
widens the signed 32-bit `int` `pixels[y*width+x]` (`ColorProcessor.java:15`) directly to
IEEE-754 `float32` rather than computing grayscale luminance.

NOT TRANSCRIBED, each named rather than dropped
===============================================
* **`ij1/plugin_filter_runner.py` is not the door.** `Selection.createSelectionFromMask` says
  `IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "")`, and `ij1/selection.py`
  instantiates the class and calls `setup`/`run` itself — the move `commands.py:384` already
  makes for `HyperStackMaker`, with the class string cited at the call. What is skipped is
  the runner's own arithmetic over `setup`'s flags: `IJ.setupDialog`'s *Process all 17
  slices?* fork (`NO_CHANGES` is set and the drive supplies macro options, so ij1's own answer
  is to return the flags unchanged), the snapshot `NO_CHANGES` suppresses, and the type
  rejection `DOES_8G|DOES_16|DOES_32` would do (`SETUP_FLAGS` preserves the flag mask for
  `PlugInFilterRunner`, and `selection.py` still rejects unthresholded RGB before reaching
  this class; `_values` below transcribes `ColorProcessor.getf` for direct `convert` calls).
* **`Outline.toString`** (`:195-209`), a debug dump with its own `nmax` elision.
* **`IJ.showStatus`/`IJ.showProgress`** are *made*, not refused — `PROGRESS_FRACTION_OUTLINING`
  and the `progressInc` arithmetic are both here — but `Thread.currentThread().isInterrupted()`
  (`:393`, `:406`) is **not**: ADR 0009 runs a row on a thread this port never interrupts, so
  the two `return null`s below are arms with no way in. They are written out and commented
  rather than silently dropped, because a reader diffing against `:392-397` would otherwise
  find four lines missing.

WHERE THE OTHER CALLERS STAND AFTER THIS COMMIT
================================================
* `ij1/particle_analyzer.py`'s `NOT_TRANSCRIBED["composite"]` is **paid** — the Composite
  ROIs checkbox of a row that already runs.
* `ij1/roi_enlarger.py`'s sentence said *"`ij.plugin.filter.ThresholdToSelection` is a class
  this tree holds no line of"*. It holds every line of it now; the sentence is corrected and
  the row still refuses, above it, on `ImageProcessor.invert` and `fill(Roi)`.
* `ij1/color_thresholder.py`'s bullet names `createSelection` *through* this class. The
  bullet keeps its subject and loses the implication that the class is what is missing: that
  window's `createSelection` is eight statements over four colour-space bands this port has
  none of.
* `ij1/benchmark.py` is the one whose **lead** this frees, and it does not move: `:101`
  reaches `ParticleAnalyzer` through a command string, which #615 established is not an edge
  in ij1's call graph, and the row's own walk stops above it on `ij.process.ImageStatistics`
  and `UnsharpMask`. The sentence's last clause is re-pointed and the lead is unchanged.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_plus, plugin_filter, shape_roi
from pyfiji.ij1.ij import IJ

#: `:25` — *"fraction of progress bar for the first phase (tracing outlines)"*. The one
#: constant this class declares, and the only reason the progress bar does not jump to 1.0
#: the moment the trace ends: the `GeneralPath` assembly at `:404-409` gets the last tenth.
PROGRESS_FRACTION_OUTLINING = 0.9

#: `setup`'s return, `:420` — `DOES_8G | DOES_16 | DOES_32 | NO_CHANGES`, off
#: `ij1/plugin_filter.py`'s own constants for `PlugInFilterRunner` menu gating.
#: `DOES_RGB` and `DOES_8C` are absent from the flag word, and `NO_CHANGES` is what tells
#: the runner not to snapshot 17 slices for a method that writes no pixel.
SETUP_FLAGS = (plugin_filter.DOES_8G | plugin_filter.DOES_16 | plugin_filter.DOES_32
               | plugin_filter.NO_CHANGES)

#: `Outline.GROW`, `:64` — *"default extra (spare) space when enlarging arrays (similar
#: performance with 6-20)"*. A capacity constant and nothing else: both arms of
#: `Outline.append(Outline)` produce the same point sequence, so none of the array
#: arithmetic below is observable in a polygon. It is transcribed because `needs` reads it
#: and because `first = last = GROW/2` is what makes a fresh outline able to grow leftwards.
GROW = 10


def collinear(x1, y1, x2, y2, x3, y3):
    """`Outline.collinear`, ThresholdToSelection.java:191-193 — *"whether three points are on
    one straight line"*.

        return (x2-x1)*(y3-y2) == (y2-y1)*(x3-x2);

    Integer arithmetic throughout, and the cross product rather than a slope, so there is no
    division and no vertical special case. Python's integers do not overflow where Java's
    `int` would; for coordinates bounded by an image's width and height the two agree, and
    the largest product either side can form on the biggest image this port has driven
    (5000x5000) is 2.5e7.
    """
    return (x2 - x1) * (y3 - y2) == (y2 - y1) * (x3 - x2)


class Outline:
    """`ThresholdToSelection.Outline`, :61-210 — *"a Cartesian polygon in progress"*.

    ij1's comment: *"The edges are supposed to be parallel to the x or y axis. It is
    implemented as a deque to be able to add points to both sides."* The deque is two `int[]`
    with `first` and `last` indices into them, and that is what is here — a `list` apiece and
    the same three integers — rather than a `collections.deque`, because `get_polygon` below
    compacts the arrays **in place** with index arithmetic that a deque has no spelling for.

    `append` and `prepend` each drop the previous point when the new one is collinear with
    it, so an outline running down a straight edge stays two points long however far it runs.
    That is the whole reason a 64x64 threshold produces a polygon with tens of vertices and
    not thousands.
    """

    def __init__(self):
        self.reserved = GROW                                  # :67
        self.x = [0] * self.reserved                          # :68
        self.y = [0] * self.reserved                          # :69
        self.first = self.last = GROW // 2                    # :70

    def needs(self, needed_at_begin, needed_at_end):
        """`needs`, :74-89 — *"makes sure that enough free space is available at the beginning
        and end of the list, by enlarging the arrays if required"*.

        `extraSpace` is `max(GROW, abs(x[last-1] - x[first]))`, ij1's own
        *"reserve more space for outlines that span large x range"*. Capacity only: see
        `GROW`'s comment on why none of it reaches a polygon.
        """
        if needed_at_begin > self.first or needed_at_end > self.reserved - self.last:
            extra_space = max(GROW, abs(self.x[self.last - 1] - self.x[self.first]))  # :76
            new_size = self.reserved + needed_at_begin + needed_at_end + extra_space  # :77
            new_first = needed_at_begin + extra_space // 2                            # :78
            new_x = [0] * new_size                                                    # :79
            new_y = [0] * new_size                                                    # :80
            count = self.last - self.first
            new_x[new_first:new_first + count] = self.x[self.first:self.last]          # :81
            new_y[new_first:new_first + count] = self.y[self.first:self.last]          # :82
            self.x = new_x                                                             # :83
            self.y = new_y                                                             # :84
            self.last += new_first - self.first                                        # :85
            self.first = new_first                                                     # :86
            self.reserved = new_size                                                   # :87

    def append(self, x, y):
        """`append(int,int)`, :92-102 — *"adds point x, y at the end of the list"*."""
        last = self.last
        xs = self.x
        ys = self.y
        if last - self.first >= 2:                                          # :93
            x1 = xs[last - 2]
            y1 = ys[last - 2]
            x2 = xs[last - 1]
            y2 = ys[last - 1]
            if (x2 - x1) * (y - y2) == (y2 - y1) * (x - x2):
                xs[last - 1] = x                                            # :94
                ys[last - 1] = y                                            # :95
                return
        if last >= self.reserved:                                           # :97
            self.needs(0, 1)
            last = self.last
            xs = self.x
            ys = self.y
        xs[last] = x                                                        # :98
        ys[last] = y                                                        # :99
        self.last = last + 1                                                # :100

    def prepend(self, x, y):
        """`prepend(int,int)`, :105-115 — *"adds point x, y at the beginning of the list"*.

        **The collinearity test reads the first two points in the other order**
        (`x[first+1]`, then `x[first]`, then the new point), which is the same *"inside on the
        left"* orientation looked at from the other end of the deque.
        """
        first = self.first
        xs = self.x
        ys = self.y
        if self.last - first >= 2:                                          # :106
            x1 = xs[first + 1]
            y1 = ys[first + 1]
            x2 = xs[first]
            y2 = ys[first]
            if (x2 - x1) * (y - y2) == (y2 - y1) * (x - x2):
                xs[first] = x                                               # :107
                ys[first] = y                                               # :108
                return
        if first <= 0:                                                      # :110
            self.needs(1, 0)
            first = self.first
            xs = self.x
            ys = self.y
        first -= 1                                                          # :111
        self.first = first
        xs[first] = x                                                       # :112
        ys[first] = y                                                       # :113

    def append_outline(self, o):
        """`append(Outline)`, :118-135 — *"merge with another Outline by adding it at the end.
        Thereafter, the other outline must not be used any more."*

        Two arms, and they differ in **whose array survives** and in nothing a polygon can
        see: the first borrows `o`'s array when ours is full and `o`'s has room in front, the
        second grows ours. Both leave the point sequence `ours ++ o's`.
        """
        size = self.last - self.first                                       # :119
        o_size = o.last - o.first                                           # :120
        if size <= o.first and o_size > self.reserved - self.last:          # :121
            o.x[o.first - size:o.first] = self.x[self.first:self.last]      # :122
            o.y[o.first - size:o.first] = self.y[self.first:self.last]      # :123
            self.x = o.x                                                    # :124
            self.y = o.y                                                    # :125
            self.first = o.first - size                                     # :126
            self.last = o.last                                              # :127
            self.reserved = o.reserved                                      # :128
        else:
            self.needs(0, o_size)                                           # :130
            self.x[self.last:self.last + o_size] = o.x[o.first:o.last]      # :131
            self.y[self.last:self.last + o_size] = o.y[o.first:o.last]      # :132
            self.last += o_size                                             # :133

    def prepend_outline(self, o):
        """`prepend(Outline)`, :138-155 — the same merge at the other end, leaving
        `o's ++ ours`."""
        size = self.last - self.first                                       # :139
        o_size = o.last - o.first                                           # :140
        if size <= o.reserved - o.last and o_size > self.first:             # :141
            o.x[o.last:o.last + size] = self.x[self.first:self.last]        # :142
            o.y[o.last:o.last + size] = self.y[self.first:self.last]        # :143
            self.x = o.x                                                    # :144
            self.y = o.y                                                    # :145
            self.first = o.first                                            # :146
            self.last = o.last + size                                       # :147
            self.reserved = o.reserved                                      # :148
        else:
            self.needs(o_size, 0)                                           # :150
            self.first -= o_size                                            # :151
            self.x[self.first:self.first + o_size] = o.x[o.first:o.last]    # :152
            self.y[self.first:self.first + o_size] = o.y[o.first:o.last]    # :153

    def get_polygon(self):
        """`getPolygon`, :157-188 — *"optimize out intermediate points of straight lines
        (created, e.g., by merging outlines)"*.

        A compaction in place with two cursors: `j` reads, `i` writes, and `last` falls by one
        for every point dropped. `append`/`prepend` already remove collinear points as they go,
        so the only ones left for this pass are the joins a merge made — which is why the
        method exists at all and why it is run **once**, at the moment the outline closes.

        Three statements after the loop are easy to read past and each decides a vertex:
        `:173-178` is the wraparound (the join between the last point and the first), and
        `:179-180` drops the **first** point when it is collinear across the seam, by moving
        `first` rather than by shifting anything.

        Returns `(xs, ys, n)` — `java.awt.Polygon`'s three fields, as the three things this
        port's callers want, because PyFiji has no `Polygon` class and `shape_roi.Path`'s
        `append_polygon` takes exactly this triple.
        """
        x, y = self.x, self.y
        first = self.first
        last = self.last
        j = first + 1                                                       # :159
        i = first + 1
        while i + 1 < last:                                                 # :160
            xj = x[j]
            yj = y[j]
            if (xj - x[j - 1]) * (y[j + 1] - yj) == (yj - y[j - 1]) * (x[j + 1] - xj):  # :161
                last -= 1                                                   # :163
                j += 1                                                      # the for's j++
                continue                                                    # :164
            if i != j:                                                      # :166
                x[i] = xj                                                   # :167
                y[i] = yj                                                   # :168
            i += 1                                                          # :170
            j += 1                                                          # the for's j++
        xj = x[j]
        yj = y[j]
        if (xj - x[j - 1]) * (y[first] - yj) == (yj - y[j - 1]) * (x[first] - xj):  # :173
            last -= 1                                                       # :174
        else:
            x[i] = xj                                                       # :176
            y[i] = yj                                                       # :177
        if last - first > 2:                                                # :179
            xf = x[first]
            yf = y[first]
            if (xf - x[last - 1]) * (y[first + 1] - yf) == (yf - y[last - 1]) * (x[first + 1] - xf):
                first += 1                                                  # :180
        self.first = first
        self.last = last
        count = last - first                                                # :182
        return (x[first:last],                                              # :183-187
                y[first:last], count)


def _values(plane):
    """`ip.getf(x,y)` for the whole plane at once, as `float32`.

    The three types `setup`'s `DOES_8G|DOES_16|DOES_32` admits are exactly the three whose
    `getf` is the stored sample widened: `ByteProcessor.getf` masks `&0xff`, `ShortProcessor`
    masks `&0xffff` and `FloatProcessor` returns the float. PyFiji's `Plane.pixels` is already
    `uint8`/`uint16`/`float32` (`image_processor.Plane`'s own docstring), so the mask is the
    dtype and the widening is the cast.

    **`COLOR_256` is the fourth type and it is `GRAY8` here**, which the refusal that used to
    stand in its place got wrong. An 8-bit indexed-colour image is a `ByteProcessor` carrying
    an `IndexColorModel`, `DOES_8G` admits it, and `ByteProcessor.getf` is
    `pixels[y*width+x]&0xff` whatever the colour model is (`ByteProcessor.java:266-268`) — the
    palette is a *display* table that `getf` never reads. So the only honest difference
    between a `GRAY8` plane and a `COLOR_256` one at this line is none, and the cast below
    serves both.

    **`COLOR_RGB` is a `ColorProcessor`**, whose `getf(x, y)` (`ColorProcessor.java:324-326`)
    returns `pixels[y*width+x]` directly where `pixels` is signed 32-bit `int[]`
    (`ColorProcessor.java:15`) — not grayscale luminance (`getPixelValue`). Reinterpreting
    the packed `uint32` pixels as signed `int32` and widening to `float32` matches Java's
    `(float)int` conversion (opaque `0xFF......` pixels map to `[-16777216.0, -1.0]`, and
    magnitudes above `2**24` round to nearest even).
    """
    if plane.image_type == image_plus.COLOR_RGB:
        return np.asarray(plane.pixels, dtype=np.uint32).view(np.int32).astype(np.float32)
    return np.asarray(plane.pixels).astype(np.float32)


class ThresholdToSelection:
    """ThresholdToSelection, ThresholdToSelection.java:19-427. `PlugInFilter`, five fields.

    ij1's `image`, `ip`, `min`, `max`, `w`, `h` and `showStatus` are seven, and three of them
    are the processor and its two threshold bounds — which ADR 0007 does not keep together.
    So `image` and `show_status` are the fields and the rest are arguments: `convert` takes
    its bounds (the module docstring's ADR 0007 section) and `w`/`h` come off the plane.

    **`ij.plugin.Selection` reaches this class through
    `IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "")`** (`Selection.java:653`,
    `:671`), the same door `commands.Commands.new_image`'s Alt arm takes for
    `HyperStackMaker` — a class name in a string, instantiated here rather than looked up,
    with the string cited at the call. The runner would call `setup` and then `run(ip)`, which
    is why both are here and why `run` is the method that sets `showStatus`.
    """

    def __init__(self):
        self.image = None
        #: `:24`. **`false` is the field's default and `run(ImageProcessor)` is the only
        #: thing that sets it** (`:28`), so the static `run(ImagePlus)` and a direct
        #: `convert` trace in silence. ij1's own asymmetry, and it is why
        #: `particle_analyzer`'s per-particle call does not write 1,886 status lines.
        self.show_status = False

    def setup(self, arg, imp):
        """`setup`, ThresholdToSelection.java:418-421.

            image = imp;
            return DOES_8G | DOES_16 | DOES_32 | NO_CHANGES;
        """
        self.image = imp                                                    # :419
        return SETUP_FLAGS                                                  # :420

    def run(self, ip):
        """`run(ImageProcessor)`, ThresholdToSelection.java:27-30 — the `PlugInFilter` arm.

            showStatus = true;
            image.setRoi(convert(ip));

        **`setRoi(null)` is not a no-op and is the row's whole behaviour on an image with
        nothing above the threshold**: `ImagePlus.setRoi(Roi, boolean)` with a null argument
        is `deleteRoi(); return;` (`ImagePlus.java:2088-2090`), so `Create Selection` on an
        empty threshold *clears* the rectangle the precondition staged rather than leaving
        it. The committed cell cannot show that — both specimens have thresholded pixels —
        and it is the one statement of this method a reader could take for a guard. The
        branch is written out and `tests/test_selection_create.py` drives it with the
        threshold moved above every pixel.

        **The non-null arm is an assignment and that is [#613](https://github.com/aseeber/PyFiji/issues/613)'s
        ruling, not an omission.** `ImagePlus.setRoi` does not exist in this port; its two
        statements beyond the assignment are a `draw()` and a `RoiListener.CREATED` notify,
        and #613 kept two existing call sites as assignments for exactly that reason —
        *"switching them would add a `draw()` and a `RoiListener.CREATED`"*. This is a third
        site under the same ruling, and `ImagePlus.delete_roi`'s own docstring is where the
        missing publisher is recorded.
        """
        self.show_status = True                                             # :28
        roi = self.convert(                                                 # :29
            ip, self.image.min_threshold, self.image.max_threshold)
        if roi is None:                                                     # ImagePlus:2088
            self.image.delete_roi()                                         # ImagePlus:2089
        else:
            self.image.roi = roi

    def convert(self, plane, min_threshold, max_threshold):
        """`convert(ImageProcessor)`, ThresholdToSelection.java:41-48. See `convert` below,
        which is this method with `show_status` as an argument instead of a field."""
        return convert(plane, min_threshold, max_threshold, self.show_status)

    def set_show_status(self, show_status):
        """`showStatus(boolean)`, ThresholdToSelection.java:424-426 — *"determines whether to
        show status messages and a progress bar"*.

        `ij.plugin.frame.ColorThresholder:594` is ij1's only caller and it passes `false`;
        nothing here calls it, and it is transcribed because a method with one argument and
        one assignment is cheaper to have than to explain.
        """
        self.show_status = show_status                                      # :425


def convert(plane, min_threshold, max_threshold, show_status=False):
    """`convert(ImageProcessor)`, ThresholdToSelection.java:41-48, with the threshold passed in.

        this.ip = ip;
        min = (float)ip.getMinThreshold();
        max = (float)ip.getMaxThreshold();
        w = ip.getWidth();
        h = ip.getHeight();
        return getRoi();

    *"Returns a selection created from the thresholded pixels in the specified image, or null
    if there are no thresholded pixels."* — so `None` is a value this returns and every caller
    tests for, not an error.

    The two threshold reads are arguments here; the module docstring's ADR 0007 section is the
    account, and `run` below is where they come off an `ImagePlus`.
    """
    values = _values(plane)
    min_threshold = np.float32(min_threshold)                               # :43
    max_threshold = np.float32(max_threshold)                               # :44
    selected = (values >= min_threshold) & (values <= max_threshold)        # :50-53
    return get_roi(selected, plane.width, plane.height, show_status)        # :45-47


def run(imp, show_status=False):
    """`run(ImagePlus)`, ThresholdToSelection.java:34-37 — the public static.

        ThresholdToSelection tts = new ThresholdToSelection();
        return tts.convert(imp.getProcessor());

    `imp.getProcessor()` and the processor's threshold are one object and two fields in ij1
    and two objects here, so the three reads are spelled out. `NO_THRESHOLD` on either bound
    is ij1's *"not thresholded"* sentinel; `Selection.createSelectionFromMask:651` is the
    statement that tests for it (`ip.isThreshold()`) before it ever gets here, which is why
    this method does not test again — it is ij1's `convert` reached through ij1's guard.
    """
    return convert(imp.processor(), imp.min_threshold, imp.max_threshold,
                   show_status)


def get_roi(selected, w, h, show_status=False):
    """`getRoi`, ThresholdToSelection.java:233-416 — the whole tracer, in ij1's own order.

    `selected` is the `w*h` boolean array `selected(x,y)` answers over; see the module
    docstring on why the predicate is evaluated for the plane rather than per call.

    The eight-way branch at `:264-310` (upper edge) and its mirror at `:326-382` (lower edge)
    are transcribed statement for statement, assertions included: ij1 throws
    `RuntimeException("assertion failed")` at `:309`, `:315`, `:380` and `:387`, and those are
    four places a defect in the port would surface loudly rather than as a wrong polygon. They
    are `AssertionError` here, which is the nearest thing with the same contract — *"this
    cannot happen"*, not *"this input is bad"*.
    """
    if show_status:                                                         # :234
        IJ.show_status("Converting threshold to selection")                 # :235
    polygons = []                                                           # :237
    progress_inc = max(h // 50, 1)                                          # :239
    sel_arr = np.asarray(selected, dtype=bool)
    if h <= 0 or w <= 0 or not sel_arr[:h, :w].any():
        if show_status and h > 0:
            for y in range(0, h + 1, progress_inc):
                IJ.show_progress(y * (PROGRESS_FRACTION_OUTLINING / h))
        return None

    # Padded sentinel grid so row `y` has `prev_row = sel[y]` and `this_row = sel[y + 1]`
    # with False sentinels at columns `0` and `w + 1` (:241-254).
    sel = np.zeros((h + 2, w + 2), dtype=bool)
    sel[1:h + 1, 1:w + 1] = sel_arr[:h, :w]
    # Only columns where `(this_row[x+1] != prev_row[x+1]) or (this_row[x+1] != this_row[x])`
    # enter any branch of :256-388; skipping unchanged runs is 0-ULP bit-exact.
    this_rows = sel[1:, 1:]
    active = (this_rows != sel[:-1, 1:]) | (this_rows != sel[1:, :-1])
    act_ys, act_xs = np.nonzero(active)
    row_counts = np.bincount(act_ys, minlength=h + 1).tolist()
    act_xs_list = act_xs.tolist()
    outline = [None] * (w + 1)                                              # :243
    cursor = 0

    for y in range(h + 1):                                                  # :245
        rc = row_counts[y]
        if rc:
            prev_row = sel[y].tolist()
            this_row = sel[y + 1].tolist()
            x_after_lower_right_corner = -1                                 # :247
            o_after_lower_right_corner = None                               # :248
            end_cursor = cursor + rc
            for x in act_xs_list[cursor:end_cursor]:                        # :250
                if this_row[x + 1]:                                         # :256
                    if not prev_row[x + 1]:                                 # :257
                        # Upper edge of a selected area — ij1's five cases at :258-263.
                        ox = outline[x]
                        ox1 = outline[x + 1]
                        if ox is None:                                      # :264
                            if ox1 is None:                                 # :265
                                o_new = Outline()
                                outline[x + 1] = outline[x] = o_new         # :266
                                o_new.append(x + 1, y)                      # :267
                                o_new.append(x, y)                          # :268
                            else:
                                outline[x] = ox1                            # :270
                                outline[x + 1] = None                       # :271
                                ox1.append(x, y)                            # :272
                        elif ox1 is None:                                   # :274
                            if x == x_after_lower_right_corner:             # :275
                                outline[x + 1] = ox                         # :276
                                outline[x] = o_after_lower_right_corner     # :277
                                o_after_lower_right_corner.append(x, y)     # :278
                                ox.prepend(x + 1, y)                        # :279
                            else:
                                outline[x + 1] = ox                         # :281
                                outline[x] = None                           # :282
                                ox.prepend(x + 1, y)                        # :283
                        elif ox1 is ox:                                     # :285
                            if (x < w - 1 and y < h and x != x_after_lower_right_corner
                                    and not this_row[x + 2] and prev_row[x + 2]):   # :286-287
                                outline[x] = None                           # :288
                                ox1.prepend(x + 1, y)                       # :290
                                x_after_lower_right_corner = x + 1          # :291
                                o_after_lower_right_corner = ox1            # :292
                            else:
                                polygons.append(ox.get_polygon())           # :295, MINUS
                                outline[x + 1] = None                       # :296
                                outline[x] = (o_after_lower_right_corner    # :297
                                              if x == x_after_lower_right_corner else None)
                        else:
                            ox.prepend_outline(ox1)                         # :300, merge
                            outline[x + 1] = None
                            try:
                                x1 = outline.index(ox1)                     # :301-306
                            except ValueError:
                                outline[x + 1] = ox1
                                raise AssertionError("assertion failed") from None  # :308-309
                            outline[x1] = ox                                # :303
                            outline[x] = (o_after_lower_right_corner        # :305
                                          if x == x_after_lower_right_corner else None)
                    if not this_row[x]:                                     # :312
                        # left edge
                        ox = outline[x]
                        if ox is None:                                      # :314
                            raise AssertionError("assertion failed")        # :315
                        ox.append(x, y + 1)                                 # :316
                else:                                                       # :318
                    if prev_row[x + 1]:                                     # :319
                        # Lower edge of a selected area — ij1's five cases at :320-325.
                        ox = outline[x]
                        ox1 = outline[x + 1]
                        if ox is None:                                      # :326
                            if ox1 is None:                                 # :327
                                o_new = Outline()
                                outline[x] = outline[x + 1] = o_new         # :328
                                o_new.append(x, y)                          # :329
                                o_new.append(x + 1, y)                      # :330
                            else:
                                outline[x] = ox1                            # :332
                                outline[x + 1] = None                       # :333
                                ox1.prepend(x, y)                           # :334
                        elif ox1 is None:                                   # :336
                            if x == x_after_lower_right_corner:             # :337
                                outline[x + 1] = ox                         # :338
                                outline[x] = o_after_lower_right_corner     # :339
                                o_after_lower_right_corner.prepend(x, y)    # :340
                                ox.append(x + 1, y)                         # :341
                            else:
                                outline[x + 1] = ox                         # :343
                                outline[x] = None                           # :344
                                ox.append(x + 1, y)                         # :345
                        elif ox1 is ox:                                     # :347
                            if (x < w - 1 and y < h and x != x_after_lower_right_corner
                                    and this_row[x + 2] and not prev_row[x + 2]):   # :349-350
                                outline[x] = None                           # :351
                                ox1.append(x + 1, y)                        # :353
                                x_after_lower_right_corner = x + 1          # :354
                                o_after_lower_right_corner = ox1            # :355
                            else:
                                polygons.append(ox.get_polygon())           # :357, PLUS
                                outline[x + 1] = None                       # :358
                                outline[x] = (o_after_lower_right_corner    # :359
                                              if x == x_after_lower_right_corner else None)
                        else:
                            if (x < w - 1 and y < h and x != x_after_lower_right_corner
                                    and this_row[x + 2] and not prev_row[x + 2]):   # :362-363
                                ox.append(x + 1, y)                         # :364
                                ox1.prepend(x + 1, y)                       # :365
                                x_after_lower_right_corner = x + 1          # :366
                                o_after_lower_right_corner = ox             # :367
                                outline[x] = None                           # :369
                            else:
                                ox.append_outline(ox1)                      # :371, merge
                                outline[x + 1] = None
                                try:
                                    x1 = outline.index(ox1)                 # :372-377
                                except ValueError:
                                    outline[x + 1] = ox1
                                    raise AssertionError("assertion failed") from None  # :379-380
                                outline[x1] = ox                            # :374
                                outline[x] = (o_after_lower_right_corner    # :376
                                              if x == x_after_lower_right_corner else None)
                    if this_row[x]:                                         # :384
                        # right edge
                        ox = outline[x]
                        if ox is None:                                      # :386
                            raise AssertionError("assertion failed")        # :387
                        ox.prepend(x, y + 1)                                # :388
            cursor = end_cursor
        if y % progress_inc == 0:                                           # :392
            # `:393`'s `Thread.currentThread().isInterrupted()` has no way in under ADR 0009;
            # see the module docstring.
            if show_status:                                                 # :394
                IJ.show_progress(y * (PROGRESS_FRACTION_OUTLINING / h))     # :395

    if len(polygons) == 0:                                                  # :399
        return None                                                         # :400
    if show_status:                                                         # :401
        IJ.show_status("Converting threshold to selection...")
    path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)                  # :402
    n_polys = len(polygons)
    progress_inc = max(n_polys // 10, 1)                                    # :403
    segs = path.segments
    exact_int_f32 = (w <= 16777216 and h <= 16777216)
    for i, (pxs, pys, n) in enumerate(polygons):                            # :404
        if n > 0:                                                           # :405
            if exact_int_f32:
                segs.append(("M", float(pxs[0]), float(pys[0])))
                if n > 1:
                    segs.extend(("L", float(pxs[k]), float(pys[k])) for k in range(1, n))
                segs.append(("Z",))
            else:
                fx = np.asarray(pxs[:n], dtype=np.float32).tolist()
                fy = np.asarray(pys[:n], dtype=np.float32).tolist()
                segs.append(("M", fx[0], fy[0]))
                if n > 1:
                    segs.extend(("L", fx[k], fy[k]) for k in range(1, n))
                segs.append(("Z",))
        # `:406`'s interrupt test, as above.
        if show_status and i % progress_inc == 0:                           # :407
            IJ.show_progress(PROGRESS_FRACTION_OUTLINING                    # :408
                             + i * (1.0 - PROGRESS_FRACTION_OUTLINING) / n_polys)

    shape = shape_roi.new(path)                                             # :411
    roi = shape_roi.try_simplify(shape)                                     # :412
    if show_status:                                                         # :413
        IJ.show_progress(1.0)                                               # :414
    return roi                                                              # :415
