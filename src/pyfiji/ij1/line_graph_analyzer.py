"""TRANSCRIPTION — ij/plugin/filter/LineGraphAnalyzer.java, and `Analyze ▸ Tools ▸ Analyze Line Graph`.

Two hundred and sixty lines, and the row is a **measurement**: it reads a digitised line
graph column by column, decides which run of foreground pixels continues which curve, and
plots every curve it separated as its own data set. Michael Schmid rewrote it in 2022-07-19
to *"follow the curves"* — the class comment says so — and that rewrite is the whole of what
is here, because the tracer is the row.

| ij1 | here |
| --- | --- |
| `setup(arg, imp)` `:25-28` | `LineGraphAnalyzer.setup` |
| `run(ip)` `:30-32` | `LineGraphAnalyzer.run` |
| `analyze(imp)` `:37-181` | `plot_data` + `LineGraphAnalyzer.analyze` |
| `addPoint(...)` `:187-200` | `add_point` |
| `extrapolated(arr, x, ex)` `:207-222` | `extrapolated` |
| `class Extrapolator` `:227-260` | `Extrapolator` |
| `MAX_EXTRAPOLATE`, `MAX_Y_JUMP` `:21-22` | `MAX_EXTRAPOLATE`, `MAX_Y_JUMP` |
| `ij.util.Tools.rank(double[])` `Tools.java:285-302` | `rank` |
| `ij.util.FloatArray` | a Python `list` — see `add_point` |

WHERE THE ROW STOPS, AND WHY IT IS THE LAST STATEMENT AND NOT AN EARLY ONE
==========================================================================

`:164` is `new Plot(WindowManager.getUniqueName("Line Graph"), xLabel, yLabel)` and `:180` is
`plot.show()`. `ij.gui.Plot` is 4,440 lines and PyFiji has none of it —
`ij1/profiler.py:103-116` hosts the only two members of it this tree holds, and says why
there is no `plot.py`. So `plot_data` below computes **every number those seventeen
statements would draw**, down to and including the three arguments `:164` evaluates before
the constructor is entered, and raises there.

`docs/wayfinder/line-graph-reference.tsv` grades all of it against ij1's own answer: 20
specimens, 63 rows, and the 43 of them that are arrays are compared by md5 over the raw
IEEE-754 bytes.

**Not a `MENU_GAPS` value.** `ij1/fractal_box_counter.py:190-193` states the rule and this is
the second row under it: `command_survey.MECHANISM_NAMES` is the vocabulary for a row that
refuses **at the door**, and this one does not — the click runs `:37-163` in full. The row
one submenu over that *did* take the door is `ij1/z_axis_profiler.py`, and the difference is
where the first absence sits: `ZAxisProfiler.java:252` reaches
`ResultsTable.setDefaultHeadings` in the middle of the arithmetic, so nothing downstream of
it is reachable and the door is the honest place to stop. Here the only absence is the
drawing.

**And `docs/wayfinder/command-effects.tsv:368`'s two cells are therefore not reproduced**,
which is worth stating plainly rather than leaving for a reader to notice. Both are `OK` with
`titles=second|s.tif|Line Graph-1` — ij1 put a plot window up on both specimens — and PyFiji
raises instead. A `MENU_GAPS` entry would not have reproduced them either; it would have
refused one statement into `run` and made the tracer unreachable from a click as well. The
trade is stated the way `fractal_box_counter` states its own: the cells were already out of
reach, and this way 315 graded cells of the row's arithmetic are not.

THE TRACER, IN THE ORDER A COLUMN MEETS IT
==========================================

For each `x` of the roi's bounds, `:61-77` walks down the column and records every **run** of
foreground pixels as a `(yLo, yHi)` pair. Then `:85-137` decides which run continues which
curve:

  1. `:86-93` counts, for every curve, how many of its last `MAX_EXTRAPOLATE` entries are
     missing, and `Tools.rank` orders the curves by that count — so a curve with recent
     points is offered a continuation first.
  2. `:97` extrapolates that curve to this `x` from the slope of a linear regression over its
     last ten points, and `:100-115` scores every run against the extrapolation.
  3. `:117-118` gives the best run to the curve and blanks it, so no run joins two curves.
  4. `:121-134` hands whatever is left to a curve that has been silent for more than
     `MAX_EXTRAPOLATE` columns, or starts a new one.

`:138-142` then forgets the last known y-range of every curve that got no point this column,
which is what makes `:106`'s `overlap` term mean *8-connected to the previous column* rather
than *to whenever this curve was last seen*.

THE SCORE IS NOT A DISTANCE, AND THE TWO TERMS PULL DIFFERENT WAYS
==================================================================

`:104` is

    distance = Math.sqrt(distance*distance + tolerance*tolerance) - tolerance;

where `tolerance` is the run's own thickness plus one. For a one-pixel run that is
`sqrt(d²+1)-1`; for a seven-pixel run it is `sqrt(d²+64)-8`, which is **0.06** at `d=1` and
1.0 at `d=4`. So a thick run forgives a far extrapolation and a thin one does not, and the
class's own comment — *"better score if in or near (yLo-yHi) range"* — is the whole of the
reading. `:109` then multiplies by `0.2` when the run overlaps the curve's previous range,
which is a fifth of a score that is already small.

NOT TRANSCRIBED
===============

`ij.gui.Plot` (`:164`, `:177`, `:179`, `:180`) — `PLOT_ABSENT`, the only absence on this row.

`IJ.showProgress` has no call here at all, which is unusual for a filter that walks every
pixel of an image; the class does its own progress reporting nowhere.
"""
from __future__ import annotations

import math
from functools import cmp_to_key

import numpy as np

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.float_processor import java_float
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, NO_THRESHOLD
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:21` — `maximum extrapolation in x (pixels) to find the same curve`. Read off ij1's own
#: bytecode by `tools/line_graph_reference.js`, which reflects the `static final` and writes
#: it to `docs/wayfinder/line-graph-env.tsv` as `max.extrapolate`; `javac` inlines the
#: constant at its four use sites, so the field is the only place a reader can check it.
MAX_EXTRAPOLATE = 10

#: `:22` — `maximum jump in y (pixels) for continuation of the curve`. Same provenance,
#: `max.y.jump`. The two are equal in 1.54p and they are **not** the same quantity: one is a
#: count of columns and the other is a score in pixels, so a specimen cannot tell them apart
#: by their value and `tests/test_line_graph_analyzer.py`'s mutants have to move them apart.
MAX_Y_JUMP = 10

#: `setup`'s return, `:27`. `DOES_ALL` is the five type bits summed and `NO_CHANGES` is 128 —
#: `plugin_filter`'s header has the reading of why that is not `0x20`.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES

#: `-Float.MAX_VALUE` and `Float.MAX_VALUE`, `:48-49`. A **float** constant widened to double,
#: not `Double.MAX_VALUE`: the thresholds it fills are the open end of a half-infinite range,
#: and any pixel value that could exceed it is already `Infinity`.
FLOAT_MAX = 3.4028234663852886e38

#: `:164-180`, as one sentence.
#:
#: **Not a `MENU_GAPS` value**: the row is registered and runs, and this string is raised from
#: inside `analyze` rather than from the registry. `command_survey.MECHANISM_NAMES` is the
#: vocabulary for a row that refuses at the door and this one does not — see the module
#: docstring's second section, and `ij1/fractal_box_counter.py:190-193` for the ruling.
PLOT_ABSENT = (
    "ij.gui.Plot, which LineGraphAnalyzer.java:164 constructs from a unique window name and "
    "the two axis labels and then spends five statements on -- addPoints once per curve at "
    ":177, setLimitsToFit at :179 and show at :180. 4,440 lines, and ij1/profiler.py's "
    "MIN_FRAMEWIDTH pair is the whole of the class this tree has. plot_data above has "
    "already computed all three of the constructor's arguments and every array :177 would be "
    "handed, so what is missing is the drawing and not the tracing")


def _refuse():
    """One raiser, so a caller of `analyze` and a click on the row say the same sentence."""
    raise NotTranscribed(f"PyFiji has no {PLOT_ABSENT} yet")


# --------------------------------------------------------------------- the two ij.util parts
def _compare_double(a: float, b: float) -> int:
    """`Double.compareTo`, which is **not** `<`: it orders NaN last and `-0.0` below `0.0`.

    `Tools.rank` sorts boxed `Double`s, so this is the comparator that actually runs. Neither
    special case can arise from `analyze`'s two call sites — both rank arrays of counts — and
    both are transcribed because a comparator written as `a - b` is how the next caller finds
    out the hard way. `folder_opener.rank` is the same method's `String[]` overload, hosted at
    *its* one reader for the reason `file_saver.py:117` gives: `ij.util.Tools` has no module
    in this package.
    """
    if a < b:
        return -1
    if a > b:
        return 1
    abits = _double_bits(a)
    bbits = _double_bits(b)
    return 0 if abits == bbits else (-1 if abits < bbits else 1)


def _double_bits(v: float) -> int:
    """`Double.doubleToLongBits`, as an ordered key — NaN collapses to one value."""
    if math.isnan(v):
        return 0x7FF8000000000000
    return int(np.float64(v).view(np.int64))


def rank(values) -> list[int]:
    """`Tools.rank(double[])`, Tools.java:285-302 — the indices that sort `values` ascending.

        Arrays.sort(indexes, new Comparator<Integer>() {
            public int compare(final Integer o1, final Integer o2) {
                return data[o1].compareTo(data[o2]);
            }
        });

    **`Arrays.sort(Object[], Comparator)` is stable**, so equal counts keep their original
    order — and in `analyze` that is load-bearing twice over. At `:94` it means the oldest
    curve is offered a continuation first among curves that are equally recent; at `:160` it
    means that two curves with the same number of points are labelled `y1` and `y2` in the
    order they were created. Python's `sorted` is stable for the same reason, so the
    comparator is the only part that has to be written out.
    """
    order = list(range(len(values)))
    return sorted(order, key=cmp_to_key(lambda i, j: _compare_double(values[i], values[j])))


def _f32(v: float) -> float:
    """A Java `(float)` cast, as a scalar — `float_processor.java_float` over one number.

    `ij.util.FloatArray` stores `float[]`, so every value this module puts in one is narrowed
    on the way in and widened back to double on the way out. The specimens in
    `docs/wayfinder/line-graph-reference.tsv` are all half-integers and none of them rounds,
    which is exactly why the cast is written rather than assumed: the first calibrated image
    whose `pixelWidth` is not a power of two would round, and a port that had dropped the
    narrowing would disagree in the last bit of a cell nobody reads.
    """
    return float(java_float(v))


def _java_min(a: float, b: float) -> float:
    """`Math.min(float,float)`, which is **NaN-propagating** where Python's `min` is not.

    Python's `min(a, b)` returns `a` unless `b < a`, and every comparison with NaN is false —
    so `min(nan, 3.0)` is `nan` and `min(3.0, nan)` is `3.0`, where Java answers NaN for
    both. The naive spelling therefore agrees on **one argument order and not the other**,
    which is worse than disagreeing on both: `:107`'s two arguments are subtractions that a
    transcription could have written either way round.

    `:107` can be handed a NaN: `:118` blanks `yValuesLo` at the index a curve just claimed
    and the `j` loop at `:100` walks every index including that one. The score built on it is
    NaN either way and `:111`'s three tests all fail, so the value never decides anything —
    which `tests/test_line_graph_analyzer.py`'s `Math.min replaced by Python's` mutant
    measures at **0 cells of 315**, and the statement is transcribed anyway.
    """
    if math.isnan(a) or math.isnan(b):
        return math.nan
    return a if a <= b else b


def _java_div(a: float, b: float) -> float:
    """IEEE-754 double division, which Python raises on and Java does not.

    `Extrapolator.extrapolate` divides by a variance that is **zero whenever it has one
    point**, and the statement below it is written for exactly that: `Double.isNaN(slope)` is
    the one-point case. So `0.0/0.0` is reached on the first column of every new curve, and a
    `ZeroDivisionError` there would be a port-only failure on the commonest input there is.
    """
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return math.nan
        return math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


# --------------------------------------------------------------------- the pixel values
def pixel_values(plane) -> np.ndarray:
    """`ip.getPixelValue(x, y)` over the whole plane, as `:64` reads it.

        ByteProcessor.java:313-321     `cTable==null ? value&0xff : cTable[value&0xff]`
        ShortProcessor.java:396-404    the same over `&0xffff`
        FloatProcessor.java:395-400    the float itself
        ColorProcessor.java:402-413    the brightness, `r/3 + g/3 + b/3` by default

    `image_processor._pixel_value` is the same four overrides at a **gather**, written for
    `getInterpolatedValue`'s two callers; this is the whole array, because `:59-77` visits
    every pixel of the roi's bounds exactly once and a gather of `w*h` indices would be the
    same work with an index array built first. `maximum_finder._pixel_values` is the third
    spelling and the one this is closest to — it omits the `cTable` arm, which the `calfun`
    specimen reaches and its own row never does.

    The result is narrowed to float32 because ij1's is a `float`, and the comparison at `:65`
    widens it back. A `double` array would compare a value ij1 never held.
    """
    from pyfiji.ij1 import image_processor

    if plane.image_type == COLOR_RGB:
        return java_float(image_processor.color_pixel_value(
            plane, *np.meshgrid(np.arange(plane.pixels.shape[1]),
                                np.arange(plane.pixels.shape[0]))))
    if plane.image_type == GRAY32:
        return java_float(plane.pixels)
    if plane.c_table is None:
        return java_float(plane.pixels)
    table = np.asarray(plane.c_table, dtype=np.float64)
    return java_float(table[plane.pixels.astype(np.int64)])


def thresholds(imp, plane) -> tuple[float, float]:
    """`:44-50` — the pair `:65` tests against, and the branch a click almost never takes.

        double minThreshold = ip.getMinThreshold();
        double maxThreshold = ip.getMaxThreshold();
        if (minThreshold == ImageProcessor.NO_THRESHOLD) {
            double midValue = cal.getCValue(0.5*(ip.getMin() + ip.getMax()));
            minThreshold = invertedLut ? midValue : -Float.MAX_VALUE;
            maxThreshold = invertedLut ? Float.MAX_VALUE : midValue;
        }

    **`ip.getMin()` is four different methods and only two of them scan the pixels.**
    `ByteProcessor.java:20` and `ColorProcessor.java:18` are `int min=0, max=255` field
    initialisers, so an 8-bit graph's midpoint is **127.5 whatever is in it**; `ShortProcessor`
    and `FloatProcessor` scan, so a 16-bit graph's midpoint is halfway between its own
    darkest and lightest pixel. `Plane.range` is that rule and this reads it.

    `cal.getCValue` then puts the midpoint through the density calibration, which is what
    makes the comparison at `:65` — against `getPixelValue`, itself calibrated — an
    apples-to-apples one on a calibrated image. Both halves move together or neither does.

    ADR 0007's seam and not an absence: `:44-45` reads the threshold off the **processor** and
    `Plane` carries none, but `analyze` is handed the whole `ImagePlus` and `imp.min_threshold`
    is the same number. `z_axis_profiler._thresholds:160-168` is the precedent and this is the
    second caller on it.
    """
    min_threshold = float(imp.min_threshold)                          # :44
    max_threshold = float(imp.max_threshold)                          # :45
    if min_threshold == NO_THRESHOLD:                                 # :46
        low, high = plane.range()                                     # ip.getMin(), getMax()
        mid_value = imp.calibration.get_c_value(0.5 * (low + high))   # :47
        inverted = imp.is_inverted_lut()                              # :39
        min_threshold = mid_value if inverted else -FLOAT_MAX          # :48
        max_threshold = FLOAT_MAX if inverted else mid_value           # :49
    return min_threshold, max_threshold


# --------------------------------------------------------------------- the tracer's two helpers
class Extrapolator:
    """`:227-260` — a running linear regression that is asked for one value ahead.

    ij1's own comment: *"Extrapolation is based on the first point added and the slope of a
    linear regression over all points added"*. The **first** point and not the fit's own
    intercept, so the line the extrapolation rides is pinned to a measured pixel rather than
    to the regression's y-axis crossing — which for ten points near `x=300` are two very
    different numbers.

    An instance is created once at `:58` and cleared per call at `:208`, which ij1's comment
    says is to avoid garbage. Kept as a class here rather than folded into `extrapolated`
    because the clear-and-refill is the only reason the fields are not locals, and a reader
    who found them as locals would not know that.
    """

    def __init__(self):
        self.counter = 0                                              # :228
        self.sum_x = 0.0                                              # :229
        self.sum_y = 0.0
        self.sum_xy = 0.0
        self.sum_x2 = 0.0
        self.first_x = 0.0                                            # :230
        self.first_y = math.nan

    def clear(self) -> None:
        """`:233-239`. **`firstX` is not cleared**, and it cannot matter: `firstY` is, and
        every read of `firstX` at `:258` is guarded by `counter>0`, which only `add` sets and
        which writes `firstX` on the same call."""
        self.counter = 0
        self.sum_x = 0.0
        self.sum_y = 0.0
        self.sum_xy = 0.0
        self.sum_x2 = 0.0
        self.first_y = math.nan

    def add(self, x: float, y: float) -> None:
        """`:241-249` — the four sums, and the first point remembered by an `isNaN` test."""
        self.counter += 1
        self.sum_x += x
        self.sum_y += y
        self.sum_xy += x * y
        self.sum_x2 += x * x
        if math.isnan(self.first_y):                                  # :245
            self.first_x = x
            self.first_y = y

    def extrapolate(self, x: float) -> float:
        """`:254-259` — and the `slope=0` arm is the one-point case, spelled as a NaN test.

            double slope=(sumXY-sumX*sumY/counter)/(sumX2-sumX*sumX/counter);
            if (Double.isNaN(slope) && Math.abs(x-firstX) <= 3) slope=0;
            return firstY + slope*(x-firstX);

        With one point the denominator is exactly zero and the numerator is too, so the
        quotient is NaN — and **`Math.abs(x-firstX) <= 3` is what decides whether a
        one-point curve is extended at all**. Three columns on, a curve that has been seen
        once is extrapolated flat; four columns on it answers NaN and `:111`'s guard sends the
        run to `:121`'s fallback instead. That is the only place in the class where the
        allowed gap is three rather than `MAX_EXTRAPOLATE`, and nothing names the number.
        """
        if self.counter <= 0:                                         # :255
            return math.nan
        slope = _java_div(self.sum_xy - self.sum_x * self.sum_y / self.counter,
                          self.sum_x2 - self.sum_x * self.sum_x / self.counter)
        if math.isnan(slope) and abs(x - self.first_x) <= 3:          # :257
            slope = 0.0
        return self.first_y + slope * (x - self.first_x)              # :258


def add_point(y_data_all, curve_lo, curve_hi, n: int, x: int,
              y_lo: float, y_hi: float) -> None:
    """`:187-200` — the run's midpoint into curve `n`, with NaN for every column it missed.

        if (n < 0) { yDataAll.add(new FloatArray()); n = yDataAll.size()-1; ... }
        FloatArray arr = yDataAll.get(n);
        for (int i=arr.size(); i<x; i++) arr.add(Float.NaN);
        arr.add(0.5f*(yLo + yHi));

    **`n < 0` is how a curve is born**, so the same four lines create and extend; `:133` is
    the only caller that passes it. The NaN fill is what makes a curve's index `x - xStart`
    rather than its own count, and it is why `docs/wayfinder/line-graph-reference.tsv`'s
    `nans` column is a graded cell of its own: the `dashed` specimen's one curve is 45 long
    with 15 NaNs, and a port that had appended instead of filling would have had 30 and the
    same first and last value.

    `ij.util.FloatArray` is a Python `list` here. It is a growable `float[]` with `add`,
    `get`, `set`, `size` and `clear` and nothing else this class uses, so a module for it
    would be `particle_analyzer.py:341`'s rejected trade — and `toArray`'s copy is what a
    Python slice already is.
    """
    if n < 0:                                                         # :188
        y_data_all.append([])
        n = len(y_data_all) - 1
        curve_lo.append(y_lo)                                         # :191
        curve_hi.append(y_hi)
    arr = y_data_all[n]
    while len(arr) < x:                                               # :195-196
        arr.append(math.nan)
    arr.append(_f32(0.5 * (y_lo + y_hi)))                             # :197
    curve_lo[n] = y_lo                                                # :198
    curve_hi[n] = y_hi


def extrapolated(arr, x: int, extrapolator: Extrapolator) -> float:
    """`:207-222` — where curve `arr` would be at column `x`, or NaN if it may not be asked.

        for (int i=0, ix=x-1; ix>=0; ix--) {
            if (ix >= arr.size()) continue;
            double y = arr.get(ix);
            if (Double.isNaN(y) && ix < x-MAX_EXTRAPOLATE && i==0) return Float.NaN;
            if (ix < x-MAX_EXTRAPOLATE) break;
            if (!Double.isNaN(y)) { extrapolator.add(ix, y); i++; }
        }

    **The `i==0` test makes the first guard unreachable**, and reading why is the point of
    transcribing it. `i` counts points already fed to the extrapolator, so `i==0` means
    nothing has been; but the loop breaks at `ix < x-MAX_EXTRAPOLATE` on the very next
    statement, so the only way to reach the guard with `ix` already below that bound is to
    have skipped `continue` for every index in between — which `ix >= arr.size()` does, for a
    curve that stopped short. So the guard fires exactly for *a curve whose last ten columns
    are all past the end of its own array*, and answers NaN rather than regressing over
    whatever is older. The `break` on the line below would have returned NaN too, through
    `counter<=0`; what the guard adds is the case where an older point exists.

    Counted down rather than up, because `:209`'s `ix--` runs even on the `continue` — a
    Python `for` over `range` would too, and a `while` is written instead so the three exits
    read in ij1's order.
    """
    extrapolator.clear()                                              # :208
    i = 0
    ix = x - 1
    while ix >= 0:
        if ix >= len(arr):                                            # :210
            ix -= 1
            continue
        y = arr[ix]
        if math.isnan(y) and ix < x - MAX_EXTRAPOLATE and i == 0:     # :212-213
            return math.nan
        if ix < x - MAX_EXTRAPOLATE:                                  # :214-215
            break
        if not math.isnan(y):                                         # :216-219
            extrapolator.add(ix, y)
            i += 1
        ix -= 1
    return _f32(extrapolator.extrapolate(x))                          # :221


# --------------------------------------------------------------------- the row
class PlotData:
    """What `:162-178` hands `ij.gui.Plot`, as one object — the title, the labels, the arrays.

    A value object where ij1 has a `Plot` it is filling, for `z_axis_profiler.plot_title`'s
    reason: a string built inside a method that raises cannot be graded, and
    `docs/wayfinder/line-graph-reference.tsv` grades all five of these.
    """

    __slots__ = ("title", "x_label", "y_label", "x_values", "curves")

    def __init__(self, title, x_label, y_label, x_values, curves):
        self.title = title
        self.x_label = x_label
        self.y_label = y_label
        self.x_values = x_values
        #: `[(label, y_values)]` in `:168`'s order, so `curves[0]` is `y1`.
        self.curves = curves


def plot_data(imp) -> PlotData | None:
    """`analyze(ImagePlus)`, LineGraphAnalyzer.java:37-178 — everything below the `Plot`.

    Returns `None` for `:144-145`'s early return, which is the one way a click on this row
    finishes without a window: an image with no foreground pixel inside the roi never sets
    `xStart`, so `xData` is empty and the method returns before the plot is named. The
    `empty` specimen is that row of the reference and it reads `outcome=NONE`.

    **`height` is the image's and not the roi's** (`:43`), so `:175`'s flip is about the whole
    image even when the selection is a strip in the middle of it; the `roi` specimen is what
    grades that, and a port that had used `rect.height` would agree on every other row.
    """
    cal = imp.calibration                                             # :38
    roi = getattr(imp, "roi", None)                                   # :40
    plane = imp.processor()                                           # :41
    if roi is not None:                                               # ip.setRoi(imp.getRoi())
        rx, ry, rw, rh = roi.bounds_rect()                            # :42
    else:
        rx, ry, rw, rh = 0, 0, imp.width, imp.height
    height = imp.height                                               # :43
    min_threshold, max_threshold = thresholds(imp, plane)             # :44-50
    values = pixel_values(plane)

    x_start = -1                                                      # :51
    x_data: list[float] = []                                          # :52
    y_data_all: list[list[float]] = []                                # :53
    y_lo: list[float] = []                                            # :54
    y_hi: list[float] = []
    curve_lo: list[float] = []                                        # :56
    curve_hi: list[float] = []
    extrapolator = Extrapolator()                                     # :58

    for x in range(rx, rx + rw):                                      # :59
        last_is_foreground = False                                    # :60
        for y in range(ry, ry + rh):                                  # :61
            is_foreground = False                                     # :62
            if roi is None or roi.contains(x, y):                     # :63
                value = float(values[y, x])                           # :64
                is_foreground = min_threshold <= value <= max_threshold   # :65
            if is_foreground:                                         # :67
                if not last_is_foreground:                            # :68
                    y_lo.append(float(y))                             # :69
                    last_is_foreground = True
                    if x_start < 0:                                   # :71
                        x_start = x
            elif last_is_foreground:                                  # :73
                y_hi.append(float(y - 1))                             # :74
                last_is_foreground = False
        if len(y_lo) > len(y_hi):                                     # :78-79
            y_hi.append(float(ry + rh - 1))

        if x_start >= 0:                                              # :81
            x_data.append(_f32(cal.get_x(x)))                         # :82-83
        if len(y_lo) > 0:                                             # :85
            missing = [0.0] * len(y_data_all)                         # :86
            for n in range(len(y_data_all)):                          # :87
                arr = y_data_all[n]
                ix = x - x_start - 1                                  # :89
                while ix >= 0 and ix >= x - x_start - MAX_EXTRAPOLATE:
                    if ix >= len(arr) or math.isnan(arr[ix]):         # :90-91
                        missing[n] += 1
                    ix -= 1
            ranks = rank(missing)                                     # :94
            for i in range(len(ranks)):                               # :95
                n = ranks[i]                                          # :96
                y_extrapolated = extrapolated(y_data_all[n], x - x_start, extrapolator)
                min_distance = 1.7976931348623157e308                 # :98 Double.MAX_VALUE
                j_of_min_dist = -1                                    # :99
                for j in range(len(y_lo)):                            # :100
                    y_value = _f32(0.5 * (y_lo[j] + y_hi[j]))         # :101
                    distance = abs(y_extrapolated - y_value)          # :102
                    tolerance = _f32(_f32(y_hi[j] - y_lo[j]) + 1)     # :103
                    distance = (math.sqrt(distance * distance         # :104
                                          + tolerance * tolerance) - tolerance)
                    overlap = math.nan                                # :105
                    if not math.isnan(curve_lo[n]):                   # :106
                        overlap = _java_min(_f32(curve_hi[n] - y_lo[j]),   # :107
                                            _f32(y_hi[j] - curve_lo[n]))
                        if overlap >= -1:                             # :108
                            distance *= 0.2                           # :109
                    if (distance < min_distance                       # :111
                            and (distance <= MAX_Y_JUMP or overlap > -1)):
                        min_distance = distance                       # :112
                        j_of_min_dist = j
                if j_of_min_dist >= 0:                                # :116
                    add_point(y_data_all, curve_lo, curve_hi, n, x - x_start,
                              y_lo[j_of_min_dist], y_hi[j_of_min_dist])   # :117
                    y_lo[j_of_min_dist] = math.nan                    # :118
            for j in range(len(y_lo)):                                # :121
                if not math.isnan(y_lo[j]):                           # :122
                    for n in range(len(y_data_all)):                  # :123
                        arr = y_data_all[n]
                        if len(arr) < x - x_start - MAX_EXTRAPOLATE:  # :125
                            add_point(y_data_all, curve_lo, curve_hi, n,
                                      x - x_start, y_lo[j], y_hi[j])  # :126
                            y_lo[j] = math.nan                        # :127
                            break                                     # :128
                if not math.isnan(y_lo[j]):                           # :132
                    add_point(y_data_all, curve_lo, curve_hi, -1,     # :133
                              x - x_start, y_lo[j], y_hi[j])
            y_lo.clear()                                              # :135
            y_hi.clear()
        for n in range(len(y_data_all)):                              # :138
            if len(y_data_all[n]) < x - x_start:                      # :140
                curve_lo[n] = math.nan                                # :141

    if len(x_data) == 0:                                              # :144-145
        return None

    maxlen = 0                                                        # :147
    for n in range(len(y_data_all)):                                  # :148
        if len(y_data_all[n]) > maxlen:
            maxlen = len(y_data_all[n])

    points = [0.0] * len(y_data_all)                                  # :152
    for n in range(len(y_data_all)):                                  # :153
        for ix in range(len(y_data_all[n])):                          # :155
            if not math.isnan(y_data_all[n][ix]):                     # :156
                points[n] += 1
    ranks = rank(points)                                              # :160

    x_label = f"X ({cal.get_units()})"                                # :162
    y_label = f"Y ({cal.get_y_unit()})"                               # :163
    title = WindowManager.get_unique_name("Line Graph")               # :164
    x_array = list(x_data)                                            # :165
    if len(x_array) > maxlen:                                         # :166-167
        x_array = x_array[:maxlen]

    curves: list[tuple[str, list[float]]] = []
    for i in range(len(ranks) - 1, -1, -1):                           # :168
        n = ranks[i]                                                  # :169
        y_array = list(y_data_all[n])                                 # :170
        for j in range(len(y_array)):                                 # :171
            if cal.scaled():                                          # :172
                y_array[j] = _f32(cal.get_y_with_height(y_array[j], height))   # :173
            else:
                y_array[j] = _f32(height - 1 - y_array[j])            # :175
        curves.append((f"y{len(ranks) - i}", y_array))                # :177
    return PlotData(title, x_label, y_label, x_array, curves)


class LineGraphAnalyzer:
    """`ij.plugin.filter.LineGraphAnalyzer`, `LineGraphAnalyzer.java:20-262`.

    ij1's own doc: *"Implements ImageJ's Analyze/Tools/Analyze Line Graph command. Assumes the
    graph is thresholded or dark on white. Only analyzes pixels inside the ROI"* — and the
    second sentence is the interesting one, because `:63` asks `roi.contains(x,y)` where `:59`
    already bounded the walk by the roi's **bounds**. For a rectangular selection the two say
    the same thing; for any other kind the box is the loop and the shape is the filter.

    **A non-rectangular selection is a named absence and not a measured cell.** `roi.contains`
    here is `Roi.java:1525-1532`, the bounding box, which is what a rectangle's answer is;
    ij1's `OvalRoi`, `PolygonRoi` and `ShapeRoi` override it and `ij1/roi.py` has one class
    carrying a `type`. So the reference's `roi` specimen is a rectangle, and an oval selection
    would be traced through its box here and through its outline there. `roi.contains`'
    docstring already states the rule; this is the first row where it decides a pixel.
    """

    def __init__(self):
        self.imp = None                                               # :23

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, LineGraphAnalyzer.java:25-28 — two statements.

            this.imp = imp;
            return DOES_ALL|NO_CHANGES;

        `arg` is unread and the flag word is a literal with no branch. **The `imp` stored here
        is ij1's own field and not an ADR 0007 seam**: `run(ip)` discards its argument and
        passes `imp` to `analyze`, so the processor the runner hands in is never read and a
        `run` reached without a `setup` fails on `None`.
        """
        self.imp = imp                                                # :26
        return SETUP_FLAGS                                            # :27

    def run(self, plane, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, LineGraphAnalyzer.java:30-32 — one statement.

            analyze(imp);

        **The `ImageProcessor` the framework spent a `setup` negotiating is thrown away.**
        `DOES_ALL` says every type is acceptable and `NO_CHANGES` says nothing will be
        written, and then the body ignores the argument and re-reads the image through
        `imp.getProcessor()` at `:41` — so the five type bits buy the row nothing but the
        right to be clicked, and the filter is a `PlugIn` wearing a `PlugInFilter`'s
        interface. `ij1/fractal_box_counter.run` is the same shape with the opposite
        outcome: it reads `ip` on every line.

        `plane`, `roi`, `mask` and `snapshot` are `plugin_filter_runner`'s and all four are
        unread — accepted rather than omitted for `gaussian_blur.run`'s reason, that a filter
        which refused the keyword could not be clicked. Returns `None`, which `NO_CHANGES`
        makes legal.
        """
        self.analyze(self.imp)                                        # :31

    def analyze(self, imp):
        """`analyze(ImagePlus)`, `:37-181` — the tracer, and then the class PyFiji has not got.

        `plot_data` is `:38-178`; this is `:144-145`'s early return and `:164`'s constructor.
        A caller who wants the numbers calls `plot_data` and is handed all of them; a click
        gets here and raises, because what a click is for is the window.
        """
        data = plot_data(imp)
        if data is None:                                              # :144-145
            return
        _refuse()                                                     # :164


#: `Analyze ▸ Tools ▸ Analyze Line Graph`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:360` is
#: `tools03="Analyze Line Graph",ij.plugin.filter.LineGraphAnalyzer`, so the label reaches the
#: menu through the props table `menus.py` already reads and this file adds no item to it.
#:
#: **No `BUILT_LABELS`** — one label, so there is nothing to disambiguate;
#: `salt_and_pepper.MENU_ROWS` states the rule.
#:
#: **And no `MENU_GAPS`**, which is the decision this file is about and the module docstring's
#: second section is the argument: the row runs, the tracer is reachable from a click and
#: graded cell by cell, and the arm that needs `ij.gui.Plot` raises from inside `analyze` with
#: the citation `PLOT_ABSENT` carries. `ij1/fractal_box_counter.py:848-851` is the ruling.
MENU_ROWS = {
    "Analyze Line Graph": "",                          # IJ_Props.txt:360 tools03
}
MENU_COMMAND = LineGraphAnalyzer
