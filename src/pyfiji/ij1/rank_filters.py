"""TRANSCRIPTION — ij/plugin/filter/RankFilters.java, and the ten menu rows it backs.

`Process ▸ Filters ▸` Mean, Minimum, Maximum, Variance, Median, Top Hat and Show
Circular Masks; `Process ▸ Noise ▸` Despeckle, Remove NaNs and Remove Outliers. One
class, ten rows, two submenus — which is why [#328](https://github.com/aseeber/PyFiji/issues/328)
was a class ticket rather than two submenu ones.

**All ten run, and the tenth took three tickets and two mechanism names to get here.**
`Remove Outliers...` was never stopped by the arithmetic — `OUTLIERS` shares `filterLine`
with everything else here and the reference's `outliers` group is 24 rows of it agreeing
with ij1 — and it was stopped by **two statements of its dialog, not one**. ~~#307 filed
it under `GenericDialog.addSlider` (`:127`, `:132`)~~, #545 built that widget and the row
did not move, because `:129` is `imp.getRawStatistics()` and `:131` is the only source of
the *Threshold* slider's upper bound. #556 built that door — six lines at
`ImagePlus.java:1111-1117`, `image_plus.get_raw_statistics` — and the module has no
`MENU_GAPS` and no `_refuse` left.

That sequence is this file's own evidence for #545's rule: **a refusal that names the
obstacle a static walk can see, rather than the one that binds the row, is a sentence
that goes stale the day the visible one is paid.** Two of `addSlider`'s five labels had
one. The retirement note on `NOT_TRANSCRIBED` below keeps both sentences, because the
second was written *knowing* the first had been wrong and still had to be paid separately.

WHAT IS MEASURED AND WHAT IS READ
=================================

`docs/wayfinder/rank-filters-reference.tsv` is 459 rows of ij1 1.54p answering for
itself under `jjs` with no Fiji running, built by `tools/rank_filters_reference.js` and
diffed cell for cell by `tools/rank_filters_survey.py --compare`. Twelve groups: the
kernel geometry, the cache pointers, Hoare's find, `isInvertedLut`, the five-filter
sweep, `REMOVE_NAN`, the outliers door, `OPEN`/`CLOSE`, the four top-hat corners, an
roi, the thread control and `setup`'s flags.

**Two arms are transcribed from source and are not in that table**, and the reason is
this loop's own: both put a window on somebody's desktop, which
`docs/agents/measuring.md` refuses.

  * `showMasks()` (`:919-936`) ends in `new ImagePlus("Masks", stack).show()`.
  * `setup`'s wrong-depth arm (`:95`) and its else arm (`:104`) call `IJ.error`, which is
    `IJ.showMessage` → `new MessageDialog(...)` in a JVM with no macro running.

PyFiji can build both — `ij.IJ.error` records rather than draws (`ij.py:794-826`) and
`ImagePlus.show` goes through `show_listener` — so the absence is in the *evidence* and
not in the rows. `tests/test_rank_filters.py` pins each against the source instead, and
says so in as many words.

THE THREE THINGS A REIMPLEMENTATION GETS WRONG WITH THE REFERENCE IN FRONT OF IT
================================================================================

**1. Mean and variance are a running sum, and the order is the answer.** `getAreaSums`
runs once per line (`:545`); every x after that is `addSideSums` (`:561`), subtracting
the column that left and adding the column that arrived. The accumulator is a `double`
and the inputs are `float`, so the *values* would be the same either way — but the
*rounding* is not, and 21 cells of the reference say so. Variance then takes
`sums[1] - sums[0]*sums[0]/kNPoints` (`:570`), the cancelling form, and `:572`'s
`if (value < 0) value = 0` is ij1 admitting it. A transcription that recomputed the area
sum at each x is right about the arithmetic and wrong in the last bits of a float row —
`f32`'s, and not `wide32`'s, which was built for this and cancels exactly
(`docs/wayfinder/rank-filters.md` §4).

**2. `values` *is* the pixel array for a float image** (`:420`), so a float filter reads
back what this same line already wrote. `MEDIAN` uses it as its guess (`:577`) and
`REMOVE_NAN` uses it as the thing being tested (`:591`); for every other type `values` is
a scratch line of `roi.width` and the pixels are only written at `:513`. Two data flows
in one method, chosen by a type test.

**3. `MIN` does not exist.** `minMaxOutliersSign` is `-1` for it (`:253`) and every
comparison is `cache[p]*sign` (`:673`), so a minimum is a maximum of negated values put
back through `max*sign` at `:541`. The same field carries the outlier polarity XORed with
the LUT (`:255`) and the top-hat polarity XORed with the background (`:257-261`), which
is why one `float` decides three different questions and why `inv8` is a specimen.

WHY THIS IS SINGLE-THREADED
===========================

`doFiltering` runs `Prefs.getThreads()` workers over one shared cache with three atomics
and a `wait()`/`notifyAll()` monitor (`:427-516`). None of it decides a pixel: a line's
answer is read out of the cache, and the cache holds the same values for line y whoever
copied them there. That is an argument rather than a measurement, so the reference's
`threads` group measures it — the same filter at 1, 2, 3 and 8 threads, on a specimen
taller than every count and on one (`tiny8`, three rows) shorter than all but the first,
where `:324`'s `Math.min(roi.height, numThreads)` is the clamp. 36 rows, one answer.

WHAT IT COSTS, MEASURED
=======================

The inner loops are per pixel and per kernel point in Python, because that is what a
bit-for-bit transcription of a running sum and a Hoare partition is. Timed on this desktop
at 8-bit, single-threaded:

    mean, max, radius 2      ~2.2 us/pixel
    median,    radius 2      ~4.7 us/pixel
    median,    radius 5      ~13  us/pixel

which is linear in the pixel count and puts a 1024x1024 median at radius 2 at about five
seconds and at radius 5 at about fourteen. Slow beside ij1's threaded Java and not slow
enough to make a row unusable; written down rather than left to be discovered, and left
un-optimised because the first vectorisation that would help — recomputing an area sum
instead of carrying one — is the exact change `test_the_running_sum_is_carried_along_x_and_
not_recomputed` exists to refuse.

`docs/wayfinder/rank-filters.md` is the whole reading.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import image_processor, plugin_filter, shortfall
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.image_processor import Plane

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None


def _get_scipy_ndimage():
    """Return optional `scipy.ndimage` if available, respecting `sys.modules` blocks."""
    import sys as _sys

    if "scipy" in _sys.modules and _sys.modules["scipy"] is None:
        return None
    cached = _sys.modules.get("scipy.ndimage")
    if cached is not None:
        return cached
    if "scipy.ndimage" in _sys.modules:
        return None
    try:
        from scipy import ndimage as _nd
        return _nd
    except Exception:
        return None


def _median9_banded(pad: np.ndarray, offsets: list[tuple[int, int]],
                    out_2d: np.ndarray, roi_h: int, roi_w: int) -> None:
    """Bit-exact 19-compare median-of-9 sorting network in L2-resident row bands."""
    band = max(1, min(roi_h, (1 << 18) // max(1, roi_w)))
    (iy0, ix0), (iy1, ix1), (iy2, ix2), (iy3, ix3), (iy4, ix4), (
        iy5, ix5), (iy6, ix6), (iy7, ix7), (iy8, ix8) = offsets
    for y0 in range(0, roi_h, band):
        y1 = min(roi_h, y0 + band)
        bh = y1 - y0
        p0 = pad[y0 + iy0:y0 + iy0 + bh, ix0:ix0 + roi_w]
        p1 = pad[y0 + iy1:y0 + iy1 + bh, ix1:ix1 + roi_w]
        p2 = pad[y0 + iy2:y0 + iy2 + bh, ix2:ix2 + roi_w]
        p3 = pad[y0 + iy3:y0 + iy3 + bh, ix3:ix3 + roi_w]
        p4 = pad[y0 + iy4:y0 + iy4 + bh, ix4:ix4 + roi_w]
        p5 = pad[y0 + iy5:y0 + iy5 + bh, ix5:ix5 + roi_w]
        p6 = pad[y0 + iy6:y0 + iy6 + bh, ix6:ix6 + roi_w]
        p7 = pad[y0 + iy7:y0 + iy7 + bh, ix7:ix7 + roi_w]
        p8 = pad[y0 + iy8:y0 + iy8 + bh, ix8:ix8 + roi_w]
        # Sort 3 triples (9 compares -> 3 sorted triples (a0<=a1<=a2), (b0<=b1<=b2), (c0<=c1<=c2))
        t_lo = np.minimum(p0, p1)
        t_hi = np.maximum(p0, p1)
        a2 = np.maximum(t_hi, p2)
        t_mid = np.minimum(t_hi, p2)
        a0 = np.minimum(t_lo, t_mid)
        a1 = np.maximum(t_lo, t_mid)

        t_lo = np.minimum(p3, p4)
        t_hi = np.maximum(p3, p4)
        b2 = np.maximum(t_hi, p5)
        t_mid = np.minimum(t_hi, p5)
        b0 = np.minimum(t_lo, t_mid)
        b1 = np.maximum(t_lo, t_mid)

        t_lo = np.minimum(p6, p7)
        t_hi = np.maximum(p6, p7)
        c2 = np.maximum(t_hi, p8)
        t_mid = np.minimum(t_hi, p8)
        c0 = np.minimum(t_lo, t_mid)
        c1 = np.maximum(t_lo, t_mid)

        # max of mins (2 compares), min of maxes (2 compares)
        max_min = np.maximum(a0, b0)
        np.maximum(max_min, c0, out=max_min)
        min_max = np.minimum(a2, b2)
        np.minimum(min_max, c2, out=min_max)
        # median of medians (3 compares -> 4 ufuncs)
        m_lo = np.minimum(a1, b1)
        m_hi = np.maximum(a1, b1)
        med_med = np.maximum(m_lo, np.minimum(m_hi, c1))
        # median of (max_min, med_med, min_max) (3 compares -> 4 ufuncs)
        f_lo = np.minimum(max_min, med_med)
        f_hi = np.maximum(max_min, med_med)
        np.maximum(f_lo, np.minimum(f_hi, min_max), out=out_2d[y0:y1])

#: `:25-26`, and the two at the end have no `IJ_Props.txt` argument: `setup` cannot reach
#: `OPEN` or `CLOSE` (`:75-106`), so they are public API and nothing else. `TOP_HAT` runs
#: them both.
MEAN = 0
MIN = 1
MAX = 2
VARIANCE = 3
MEDIAN = 4
OUTLIERS = 5
DESPECKLE = 6
REMOVE_NAN = 7
OPEN = 8
CLOSE = 9
TOP_HAT = 10

#: `:29`. Only `lastRadius`'s length reads it.
HIGHEST_FILTER = TOP_HAT

BRIGHT_OUTLIERS = 0                                          # :27
DARK_OUTLIERS = 1                                            # :27
OUTLIER_STRINGS = ("Bright", "Dark")                         # :28

#: `:45`. `KEEP_PREVIEW` is `ExtendedPlugInFilter.java:70`'s `0x1000000`.
SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING
               | plugin_filter.KEEP_PREVIEW)

#: `:38-42` — the parameters ij1 remembers between invocations, **per filter type** for the
#: radius and globally for the rest. Java zero-initialises the array, and `:122` reads a
#: zero as *"use 2"*, so the first `Median...` of a session offers 2 and so does the first
#: `Mean...` — and changing one does not move the other. Module state outlives the process
#: here for the reason `gaussian_blur.SIGMA_S` gives.
LAST_RADIUS = [0.0] * (HIGHEST_FILTER + 1)
LAST_THRESHOLD = 50.0
LAST_WHICH_OUTLIERS = BRIGHT_OUTLIERS
LAST_LIGHT_BACKGROUND = False
LAST_DONT_SUBTRACT = False

#: The width and height of `Show Circular Masks...`' output, and the loop that fills it
#: (`:920`, `:923`). 99 slices: `for (double r=0.5; r<50; r+=0.5)`, and the accumulation is
#: exact because 0.5 is a power of two.
MASKS_SIZE = 150


#: **The base class and not a subclass of it**, which is `commands` and `overlay_commands`'
#: arrangement and the one `tests/test_refusal_hierarchy.py` keeps a closed list of. Eleven
#: modules narrow the sentence and this is not one of them: what refuses here is a widget and
#: a display restretch, both already sayable in `NotTranscribed`'s own words, so a subclass
#: would be a name with nothing behind it. The eleven that do narrow it each own a *format* or
#: an *algorithm* whose refusal a caller might reasonably catch on its own.
NotTranscribed = shortfall.NotTranscribed


#: **Empty, and it had two entries.** This is where the mechanisms this class waits on were
#: phrased as noun phrases that slot into `NeedsMechanism`'s *"PyFiji has no X yet"*
#: (`executer.py:895`). Both are retired and both are kept, because each is cited from
#: `docs/wayfinder/rank-filters.md` and from `tests/test_rank_filters.py` and because the
#: pair is the only place in this tree where the *same row* was mis-named twice over.
#:
#: **`"stretch"` was the second entry and [#358](https://github.com/aseeber/PyFiji/issues/358)
#: retired it.** It named `ij.plugin.ContrastEnhancer.stretchHistogram(ip, 0.5)`, which
#: `RankFilters.java:845` runs after a variance or a top-hat on anything that is not a
#: `ByteProcessor` or a `ColorProcessor` — so `Variance...` and `Top Hat...` ran end to end
#: and then refused on the restretch. `set_display_range` below calls that method now.
#:
#: **`"outliers"` was the first and [#556](https://github.com/aseeber/PyFiji/issues/556)
#: retired it, at its second spelling.** It read `GenericDialog.addSlider` from
#: [#307](https://github.com/aseeber/PyFiji/issues/307) to
#: [#545](https://github.com/aseeber/PyFiji/issues/545), whose own third clause already
#: recorded the real obstacle — *"the row also wants an ij.process.ImageStatistics nothing
#: in ij1/ builds; the slider is named because it is the one a walk of ij1's classes can
#: find"* — and then read, from #545 to #556:
#:
#:     ImagePlus.getRawStatistics (ImagePlus.java:1111-1117), which `Remove Outliers...`
#:     needs before it can draw its dialog at all: the threshold slider's upper bound is
#:     imp.getRawStatistics().stdDev (RankFilters.java:128-131), so :132's
#:     gd.addSlider("Threshold:", 0, maxValue, lastThreshold) cannot be given its range.
#:     The radius slider at :127 is built since #545 and is no longer what stops this. It
#:     is SIX LINES and every part of them is here -- ip.setRoi, ip.resetRoi and
#:     ImageStatistics.getStatistics(ip, AREA+MEAN+MODE+STD_DEV+MIN_MAX, null), all of
#:     which ij1/image_statistics.py transcribes -- so this is a door rather than a
#:     subsystem, and it is named as the door. The filter itself is here: rank(plane,
#:     radius, OUTLIERS, which, threshold) runs, and the reference's `outliers` group is
#:     24 rows of it agreeing with ij1
#:
#: **That second sentence priced itself correctly and the first did not**, which is the
#: pair's whole value: *six lines* was six lines, `image_plus.get_raw_statistics` is five
#: statements, and the row ran on the commit that wrote them. #545's sentence had priced
#: the same row as a widget, and the widget cost a jjs run, 89 new rows of
#: `awt-peer-metrics.tsv` and a recursion in `arrange_grid`. **An absent transcription is
#: cheap and an absent measurement is not, and the second sentence is what one looks like
#: when the writer has already been wrong about which it was.**
NOT_TRANSCRIBED: dict[str, str] = {}


# ---------------------------------------------------------------------------
# The kernel. `:848-917`, and the whole of the class's geometry.
# ---------------------------------------------------------------------------

def make_line_radii(radius: float) -> list[int]:
    """`makeLineRadii(double)`, :866-890 — the circular kernel as one flat int array.

        [0] left in line 0, [1] right in line 0, [2] left in line 1, ...
        length-2: nPoints, the number of pixels in the kernel area
        length-1: kernelRadius in x

    **The two snapping intervals are back-compatibility and nothing else** (`:867-870`):
    `[1.5, 1.75)` becomes 1.75 and `[2.5, 2.85)` becomes 2.85, *"this code creates the
    same sizes as the previous RankFilters"*. A transcription without them is correct at
    every other radius and wrong on exactly those two intervals, which is why the
    reference's `kernel` group brackets both from below, inside and above — 1.49, 1.5,
    1.74, 1.75 and 2.49, 2.5, 2.84, 2.85.

    `r2` is `(int)(radius*radius) + 1` (`:871`), so the kernel is defined by a **truncated**
    squared radius plus one; the `+1e-10` in both `sqrt` calls (`:872`, `:879`) is there so
    that an exact square does not fall to the integer below through float error.

    Returns a `list[int]` rather than a numpy array: every read of it is a scalar index in
    an inner loop, and the caching `int` is what those loops want.
    """
    if 1.5 <= radius < 1.75:                                 # :867-868
        radius = 1.75
    elif 2.5 <= radius < 2.85:                               # :869-870
        radius = 2.85
    r2 = int(radius * radius) + 1                            # :871
    k_radius = int(math.sqrt(r2 + 1e-10))                    # :872
    k_height = 2 * k_radius + 1                              # :873
    kernel = [0] * (2 * k_height + 2)                        # :874
    kernel[2 * k_radius] = -k_radius                         # :875
    kernel[2 * k_radius + 1] = k_radius                      # :876
    n_points = 2 * k_radius + 1                              # :877
    for y in range(1, k_radius + 1):                         # :878
        dx = int(math.sqrt(r2 - y * y + 1e-10))              # :879
        kernel[2 * (k_radius - y)] = -dx                     # :880
        kernel[2 * (k_radius - y) + 1] = dx                  # :881
        kernel[2 * (k_radius + y)] = -dx                     # :882
        kernel[2 * (k_radius + y) + 1] = dx                  # :883
        n_points += 4 * dx + 2                               # :884
    kernel[len(kernel) - 2] = n_points                       # :886
    kernel[len(kernel) - 1] = k_radius                       # :887
    return kernel


def k_height(line_radii) -> int:
    """`kHeight`, :893-895."""
    return (len(line_radii) - 2) // 2


def k_radius(line_radii) -> int:
    """`kRadius`, :898-900 — read out of the array rather than recomputed."""
    return line_radii[len(line_radii) - 1]


def k_n_points(line_radii) -> int:
    """`kNPoints`, :903-905."""
    return line_radii[len(line_radii) - 2]


def make_cache_pointers(line_radii, cache_width: int) -> list[int]:
    """`makeCachePointers`, :908-917 — the kernel as flat offsets into the cache stripe.

    Two entries per kernel line, and `cacheWidth` is the only place the cache's shape
    enters the arithmetic. `filterLine` then never sees a y at all: it walks these
    pointers in pairs and the stripe's ring geometry is somebody else's problem.
    """
    kr = k_radius(line_radii)
    kh = k_height(line_radii)
    pointers = [0] * (2 * kh)
    for i in range(kh):
        pointers[2 * i] = i * cache_width + kr + line_radii[2 * i]        # :913
        pointers[2 * i + 1] = i * cache_width + kr + line_radii[2 * i + 1]  # :914
    return pointers


# ---------------------------------------------------------------------------
# Hoare's find. `:790-815`, `public final static` and measurable on its own.
# ---------------------------------------------------------------------------

def find_nth_lowest_number(buf, buf_length: int, n: int):
    """`findNthLowestNumber(float[], int, int)`, :790-815 — Hoare's find, in place.

        while (l<m) {
            i=l; j=m;
            do {
                while (buf[i]<med) i++;
                while (med<buf[j]) j--;
                dum=buf[j]; buf[j]=buf[i]; buf[i]=dum;
                i++; j--;
            } while ((j>=n) && (i<=n));
            if (j<n) l=i;
            if (n<i) m=j;
            med=buf[n];
        }

    **It mutates its argument**, and nothing in ij1 reads that permutation back — the
    medians only want the return. Which is exactly why a transcription could get the
    partition wrong and never be caught by a filtered image, so the reference's `nth`
    group records the buffer afterwards as well as the value, over seven buffers
    including one with duplicates, one with both zeros and one carrying a NaN and an
    infinity. With a NaN in the buffer every comparison against it is false and the
    swap loop still terminates; that is measured rather than argued.

    Transcribed against a mutable sequence rather than against `list`, because
    `--compare` hands it the same `float32` array the reference handed Java.
    """
    l = 0                                                    # :794
    m = buf_length - 1                                       # :795
    med = buf[n]                                             # :796
    while l < m:                                             # :799
        i = l                                                # :800
        j = m                                                # :801
        while True:                                          # :802
            while buf[i] < med:                              # :803
                i += 1
            while med < buf[j]:                              # :804
                j -= 1
            dum = buf[j]                                     # :805-807
            buf[j] = buf[i]
            buf[i] = dum
            i += 1                                           # :808
            j -= 1
            if not (j >= n and i <= n):                      # :809
                break
        if j < n:                                            # :810
            l = i
        if n < i:                                            # :811
            m = j
        med = buf[n]                                         # :812
    return med                                               # :814


# ---------------------------------------------------------------------------
# The five kernel-area readers. `:666-783`.
#
# Every one of them walks `kernel` in **pairs** — ij1 writes `kernel[kk++]` inside the
# inner loop's initialiser and `kk++` in the outer update, so one outer step consumes two
# entries. Spelled here as a stride of two, which is the same walk without the
# side-effecting index.
# ---------------------------------------------------------------------------

def _get_area_max(cache, x_cache0: int, kernel, ignore_right: int, maximum: float,
                  sign: float) -> float:
    """`getAreaMax`, :670-678. `ignoreRight` is 1 when the right column is already counted."""
    for kk in range(0, len(kernel), 2):
        for p in range(kernel[kk] + x_cache0, kernel[kk + 1] + x_cache0 - ignore_right + 1):
            v = cache[p] * sign
            if maximum < v:
                maximum = v
    return maximum


def _get_side_max(cache, x_cache0: int, kernel, is_right: bool, sign: float) -> float:
    """`getSideMax`, :682-690 — one column, either the arriving or the departing one.

    `if (!isRight) xCache0--` (`:684`) is the whole of the asymmetry: the column that
    *leaves* is one to the left of the column the kernel's left edge now points at.
    """
    maximum = -3.4028234663852886e38                         # :683, -Float.MAX_VALUE
    if not is_right:                                         # :684
        x_cache0 -= 1
    for kk in range(1 if is_right else 0, len(kernel), 2):   # :685
        v = cache[x_cache0 + kernel[kk]] * sign
        if maximum < v:
            maximum = v
    return maximum


def _get_area_sums(cache, x_cache0: int, kernel, sums) -> None:
    """`getAreaSums`, :695-707 — the full sum and sum of squares, in `double`."""
    total = 0.0
    total2 = 0.0
    for kk in range(0, len(kernel), 2):
        for p in range(kernel[kk] + x_cache0, kernel[kk + 1] + x_cache0 + 1):
            v = cache[p]
            total += v
            total2 += v * v
    sums[0] = total
    sums[1] = total2


def _add_side_sums(cache, x_cache0: int, kernel, sums) -> None:
    """`addSideSums`, :712-725 — the departing column out, the arriving column in.

    **The order is the answer.** Per kernel line: subtract the value at `xCache0-1`, then
    add the value at `xCache0`, accumulating into a local `double` pair that is added to
    `sums` once at the end (`:722-723`). Any other association gives a different double,
    which is `wide32`'s whole job.
    """
    total = 0.0
    total2 = 0.0
    for kk in range(0, len(kernel), 2):
        v = cache[kernel[kk] + (x_cache0 - 1)]               # :715, leaving the area
        total -= v
        total2 -= v * v
        v = cache[kernel[kk + 1] + x_cache0]                 # :718, entering it
        total += v
        total2 += v * v
    sums[0] += total                                         # :722
    sums[1] += total2                                        # :723


#: Captured original so mutation tests monkeypatching `_add_side_sums` take `_filter_line`.
_ORIG_ADD_SIDE_SUMS = _add_side_sums


def _get_median(cache, x_cache0: int, kernel, above_buf, below_buf, k_points: int,
                guess: float) -> float:
    """`getMedian`, :729-752 — partition against a guess, then Hoare's find on one side.

    **Values equal to the guess go in neither buffer** (`:735-742`), so the third arm at
    `:750-751` — *neither side holds more than half* — returns the guess untouched. That
    is not a fallback: on a flat neighbourhood it is the whole computation, and `flat8` is
    the specimen that reaches it for every pixel.
    """
    n_above = 0
    n_below = 0
    for kk in range(0, len(kernel), 2):
        for p in range(kernel[kk] + x_cache0, kernel[kk + 1] + x_cache0 + 1):
            v = cache[p]
            if v > guess:
                above_buf[n_above] = v
                n_above += 1
            elif v < guess:
                below_buf[n_below] = v
                n_below += 1
    half = k_points // 2                                     # :745
    if n_above > half:                                       # :746
        return find_nth_lowest_number(above_buf, n_above, n_above - half - 1)
    if n_below > half:                                       # :748
        return find_nth_lowest_number(below_buf, n_below, half)
    return guess                                             # :751


def _get_nan_aware_median(cache, x_cache0: int, kernel, above_buf, below_buf,
                          k_points: int, guess: float) -> float:
    """`getNaNAwareMedian`, :757-783 — the same walk with `kNPoints` shrinking per NaN.

    Two things a reading misses. **`kNPoints` is a local here** (`:764` decrements the
    parameter), so the half it compares against is the count of non-NaN neighbours, not
    the kernel's size. And **a NaN guess swallows the whole neighbourhood**: every
    comparison against it is false, so `nAbove` and `nBelow` stay 0 and `:782` returns the
    guess — which is how `MEDIAN` on a float image leaves a NaN pixel NaN (`:577` seeds
    the guess from the pixel) while `REMOVE_NAN` does not (`:592` seeds it from the last
    finite pixel of the line).
    """
    n_above = 0
    n_below = 0
    for kk in range(0, len(kernel), 2):
        for p in range(kernel[kk] + x_cache0, kernel[kk + 1] + x_cache0 + 1):
            v = cache[p]
            if v != v:                                       # :763, Float.isNaN
                k_points -= 1                                # :764
            elif v > guess:
                above_buf[n_above] = v
                n_above += 1
            elif v < guess:
                below_buf[n_below] = v
                n_below += 1
    if k_points == 0:                                        # :775
        return math.nan
    half = k_points // 2                                     # :776
    if n_above > half:                                       # :777
        return find_nth_lowest_number(above_buf, n_above, n_above - half - 1)
    if n_below > half:                                       # :779
        return find_nth_lowest_number(below_buf, n_below, half)
    return guess                                             # :782


# ---------------------------------------------------------------------------
# The cache. `:599-664`.
# ---------------------------------------------------------------------------

def _read_line_to_cache(pixels, pixel_line_p: int, xmin_inside: int, width_inside: int,
                        cache, cache_line_p: int, pad_left: int, pad_right: int,
                        color_channel: int, image_type: int) -> None:
    """`readLineToCache`, :620-643 — one image line into the stripe, padded in x.

    The four type arms are `&0xff`, `&0xffff`, a straight copy and one RGB channel
    (`:634-637`: `shift = 16-8*colorChannel`), which is ij1 saying its `byte[]`/`short[]`
    are unsigned — `Plane`'s `uint8`/`uint16` already are.

    Then the two padding loops (`:639-642`): every cell to the left of the image holds the
    first inside pixel and every cell to the right holds the last. That is the class
    javadoc's *"out-of-image pixels are set to the value of the nearest edge pixel"* in
    the x direction, and a corner therefore appears in its own kernel `kRadius+1` times.

    The slice assignment is a bulk copy where ij1 writes a loop, and it changes nothing:
    every value that reaches the cache is exactly representable as a `float`, so the
    `double`s this list holds are the `float`s Java's array holds. Reading them as Python
    floats is what makes the inner loops fast enough to run in a test.
    """
    row = pixels[pixel_line_p + xmin_inside:pixel_line_p + xmin_inside + width_inside]
    start = cache_line_p + pad_left
    if image_type == COLOR_RGB:                              # :632-637
        shift = 16 - 8 * color_channel
        row = (row >> shift) & 255
    # Widening a signaling NaN quiets it in the comparison cache. Keep the
    # original float pixel intact when OUTLIERS does not replace it.
    with np.errstate(invalid="ignore"):
        cache[start:start + width_inside] = row.astype(np.float64).tolist()
    if pad_left > 0:                                         # :639-640
        cache[cache_line_p:start] = [cache[start]] * pad_left
    if pad_right > 0:                                        # :641-642
        end_in = start + width_inside
        cache[end_in:end_in + pad_right] = [cache[end_in - 1]] * pad_right


def _read_line_to_cache_or_pad(pixels, width: int, height: int, roi_y: int,
                               xmin_inside: int, width_inside: int, cache,
                               cache_width: int, cache_height: int, pad_left: int,
                               pad_right: int, color_channel: int, kh: int, y: int,
                               image_type: int) -> None:
    """`readLineToCacheOrPad`, :604-617 — the y half of the same padding rule.

    Below the image (`:615-616`) the stripe line is a copy of the cached line `height-1`,
    which is why `tiny8` at radius 5 is almost entirely padding. Above it (`:611-614`) the
    fill happens **once**, when `y==0` reads the first real line: every stripe line for a
    negative y down to `roiY-kHeight/2` is filled from line 0 in the same call, because
    the loop is inside the `y<height` arm rather than beside it.
    """
    line_in_cache = y % cache_height                         # :607
    if y < height:                                           # :608
        _read_line_to_cache(pixels, y * width, xmin_inside, width_inside, cache,
                            line_in_cache * cache_width, pad_left, pad_right,
                            color_channel, image_type)
        if y == 0:                                           # :611-614
            for prev_y in range(roi_y - kh // 2, 0):
                prev_line = cache_height + prev_y
                cache[prev_line * cache_width:(prev_line + 1) * cache_width] = \
                    cache[0:cache_width]
    else:                                                    # :615-616
        src = cache_width * ((height - 1) % cache_height)
        cache[line_in_cache * cache_width:line_in_cache * cache_width + cache_width] = \
            cache[src:src + cache_width]


def _write_line_to_pixels(values, pixels, pixel_p: int, length: int, color_channel: int,
                          image_type: int) -> None:
    """`writeLineToPixels`, :648-663 — float back to the pixel type, and **no clamping**.

    ij1's own comment is *"No checking for overflow/underflow"* (`:646-647`): the value is
    rounded with `+0.5f` in `float`, truncated toward zero by the `(int)` cast and then
    masked, so a mean that came out at 65535.7 on a 16-bit image would wrap to 0 rather
    than stick at the ceiling.

    **It cannot come out at 65535.7, and that was measured rather than assumed.** Adding
    a clamp here moves **no cell** of the 459-row reference — `tests/test_rank_filters.py
    ::test_the_missing_overflow_clamp_is_unreachable_from_every_row_this_class_backs` is
    that experiment — because none of the five filter types can leave the input's range:
    a mean, a median, a minimum and a maximum of values in `0..maxValue` are in
    `0..maxValue`, and a variance is clamped by ij1 itself at `:571`. The one arm that
    *can* exceed the range is the top-hat subtraction, and that one goes out through
    `ColorProcessor.setPixels`/`ByteProcessor.setPixels` (`:308`), which clamp. So the
    comment is true of the method and unreachable from all ten rows; transcribed without
    the clamp anyway, because a caller reaching `rank` with `OPEN` on a hand-made
    processor is outside what the reference measured.

    **The `+0.5f` is a `float` addition** and the cast is Java's float-to-int narrowing,
    which is a truncation with saturation at the int bounds and 0 for NaN;
    `float_processor.java_int` is that rule, already transcribed for
    `ColorProcessor.setPixels`.
    """
    from pyfiji.ij1 import float_processor

    rounded = float_processor.java_int(
        np.asarray(values[:length], dtype=np.float32) + np.float32(0.5))
    if image_type in (GRAY8, COLOR_256):                     # :649-652
        pixels[pixel_p:pixel_p + length] = (rounded & 0xFF).astype(np.uint8)
    elif image_type == GRAY16:                               # :653-656
        pixels[pixel_p:pixel_p + length] = (rounded & 0xFFFF).astype(np.uint16)
    else:                                                    # :657-662, RGB
        shift = 16 - 8 * color_channel
        reset_mask = 0xFFFFFFFF ^ (0xFF << shift)
        target = pixels[pixel_p:pixel_p + length]
        pixels[pixel_p:pixel_p + length] = (
            (target & reset_mask) | ((rounded.astype(np.uint32) & 0xFFFFFFFF) << shift))


# ---------------------------------------------------------------------------
# The line filter. `:528-597` — one method, six filter types, two data flows.
# ---------------------------------------------------------------------------

def _filter_line(values, width: int, cache, cache_pointers, k_points: int,
                 cache_line_p: int, roi, y: int, sums, median_buf1, median_buf2,
                 sign: float, max_value: float, is_float: bool, filter_type: int,
                 small_kernel: bool, sum_filter: bool, min_or_max: bool,
                 min_or_max_or_outliers: bool, threshold: float) -> None:
    """`filterLine`, :528-597.

    `fullCalculation` starts true and is reset to `smallKernel` at `:537`, so for a kernel
    with `kRadius >= 2` exactly one x per line takes the full path and every other x is
    incremental. For `kRadius < 2` there is no incremental path at all — the areas overlap
    too little for it to pay — and `smallKernel` is `:415`.

    The `sums[0]` NaN escape at `:562-563` is the one place the incremental path gives up:
    once a NaN has entered the running sum it can never leave, so the next x recomputes
    from scratch. Without it a single NaN would blank the rest of the line, and `nan32` is
    the specimen that would have shown it.
    """
    roi_x, _roi_y, roi_w, _roi_h = roi
    if filter_type == OUTLIERS:
        # Compute the two comparisons' common limit once per pixel in float32.
        # Java overflow gives infinity regardless of NumPy's caller error mode.
        sign_f = np.float32(sign)
        with np.errstate(over="ignore"):
            limits = np.array(cache[cache_line_p:cache_line_p + roi_w], dtype=np.float32)
            limits *= sign_f
            limits += np.float32(threshold)
    values_p = roi_x + y * width if is_float else 0          # :531
    maximum = 0.0                                            # :532
    first = cache[cache_line_p]
    median = 0.0 if first != first else first                # :533
    full_calculation = True                                  # :534
    for x in range(roi_w):                                   # :535
        if full_calculation:                                 # :536
            full_calculation = small_kernel                  # :537
            if min_or_max_or_outliers:                       # :538
                maximum = _get_area_max(cache, x, cache_pointers, 0,
                                        -3.4028234663852886e38, sign)
            if min_or_max:                                   # :540
                values[values_p] = maximum * sign            # :541
                values_p += 1
                continue                                     # :542
            if sum_filter:                                   # :544
                _get_area_sums(cache, x, cache_pointers, sums)
        else:
            if min_or_max_or_outliers:                       # :547
                new_points_max = _get_side_max(cache, x, cache_pointers, True, sign)
                if new_points_max >= maximum:                # :549
                    maximum = new_points_max
                else:
                    removed = _get_side_max(cache, x, cache_pointers, False, sign)
                    if removed >= maximum:                   # :553
                        maximum = _get_area_max(cache, x, cache_pointers, 1,
                                                new_points_max, sign)
                if min_or_max:                               # :556
                    values[values_p] = maximum * sign        # :557
                    values_p += 1
                    continue                                 # :558
            elif sum_filter:                                 # :560
                _add_side_sums(cache, x, cache_pointers, sums)
                if sums[0] != sums[0]:                       # :562-563
                    full_calculation = True
        if sum_filter:                                       # :566
            if filter_type == MEAN:                          # :567
                values[values_p] = np.float32(sums[0] / k_points)          # :568
            else:                                            # :569-573
                value = np.float32((sums[1] - sums[0] * sums[0] / k_points) / k_points)
                if value > max_value:                        # :571
                    value = max_value
                if value < 0:                                # :572
                    value = np.float32(0.0)
                values[values_p] = value                     # :573
        elif filter_type == MEDIAN:                          # :575
            if is_float:                                     # :576
                pixel = float(values[values_p])              # :577
                median = math.nan if pixel != pixel else pixel
                median = _get_nan_aware_median(cache, x, cache_pointers, median_buf1,
                                               median_buf2, k_points, median)
            else:                                            # :580
                median = _get_median(cache, x, cache_pointers, median_buf1, median_buf2,
                                     k_points, median)
            values[values_p] = median                        # :581
        elif filter_type == OUTLIERS:                        # :582
            v = cache[cache_line_p + x]                      # :583
            if limits[x] < np.float32(maximum):              # :584
                median = _get_median(cache, x, cache_pointers, median_buf1, median_buf2,
                                     k_points, median)
                if limits[x] < np.float32(median * sign_f):  # :586
                    v = median                               # :587
            if not is_float or not math.isnan(v):            # :589, preserve the input NaN bits
                values[values_p] = v
        elif filter_type == REMOVE_NAN:                      # :590
            pixel = float(values[values_p])
            if pixel != pixel:                               # :591
                values[values_p] = _get_nan_aware_median(
                    cache, x, cache_pointers, median_buf1, median_buf2, k_points, median)
            else:                                            # :593
                median = pixel                               # :594
        values_p += 1


def _do_filtering(pixels, image_type: int, width: int, height: int, roi, line_radii,
                  filter_type: int, sign: float, threshold: float,
                  color_channel: int) -> None:
    """`doFiltering`, :319-360 and :385-516, with one worker.

    The two methods are one loop here because the split is the thread pool's: `:319-360`
    allocates the cache and starts the workers, `:385-516` is what a worker runs, and with
    `numThreads == 1` the whole of the synchronisation (`:433-440`, `:461-487`, `:495-506`)
    is skipped by ij1 itself. What is left is `:489-494`'s read arm, which is the only one
    a single thread ever takes.

    `cacheHeight` is `kHeight` alone here, because `:331`'s `+ 2*numThreads` is the slack
    the other workers need. The ring geometry is unchanged: line y still lives at
    `y % cacheHeight`, the pointers still advance by `cacheWidth*(y-previousY)` modulo the
    cache length (`:457-459`), and `previousY` still starts at `kHeight/2 - cacheHeight`
    so that the first shift lands where the first line is.

    The progress bar is not here. `:444-455` samples the clock every 100 ms and asks
    `IJ.escapePressed()`; both are properties of the run rather than of the pixels, and
    `gaussian_blur`'s docstring gives the same reason for the same omission.
    """
    threshold = float(threshold)
    roi_x, roi_y, roi_w, roi_h = roi
    num_threads = min(roi_h, 1)                              # :324, one worker
    if num_threads == 0:                                     # :325-326
        return

    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and _add_side_sums is _ORIG_ADD_SIDE_SUMS
        and roi_w > 0
        and roi_h > 0
        and pixels.flags.c_contiguous
        and filter_type in (MEAN, MIN, MAX, VARIANCE, MEDIAN, OUTLIERS, REMOVE_NAN)
        # fijera-accel 0.1.0 evaluated OUTLIERS threshold comparisons in double;
        # require API_VERSION >= 2 so float32 arithmetic matches RankFilters.java:583-587.
        and (filter_type != OUTLIERS or getattr(_fijera_accel, "API_VERSION", 1) >= 2)
        # Multiple NaNs can propagate different payloads in C and Python. Use the
        # same ordered sum for both backends when a float plane contains NaNs.
        and not (image_type == GRAY32 and filter_type in (MEAN, VARIANCE)
                 and np.isnan(pixels).any())
        and (
            (image_type in (GRAY8, COLOR_256) and pixels.dtype == np.uint8)
            or (image_type == GRAY16 and pixels.dtype == np.uint16)
            or (image_type == GRAY32 and pixels.dtype == np.float32)
            or (image_type == COLOR_RGB and pixels.dtype == np.uint32)
        )
    ):
        max_val = math.nan if image_type == GRAY32 else float(_max_value(image_type))
        _fijera_accel.rank_filter_2d(
            pixels, image_type == COLOR_RGB, int(width), int(height),
            int(roi_x), int(roi_y), int(roi_w), int(roi_h),
            np.asarray(line_radii, dtype=np.int32), int(filter_type),
            float(sign), threshold, max_val, int(color_channel),
        )
        return

    kh = k_height(line_radii)                                # :328
    kr = k_radius(line_radii)                                # :329
    k_points = k_n_points(line_radii)                        # :395
    is_float = image_type == GRAY32                          # :418
    min_or_max = filter_type in (MIN, MAX)                   # :407

    # Vectorized bit-exact fast paths for MIN/MAX, MEAN (float & non-float), non-float
    # VARIANCE, MEDIAN (float without NaN/-0.0 & non-float), and non-float OUTLIERS over
    # the padded ROI; float VARIANCE, NaN-bearing float MEDIAN/MEAN, and REMOVE_NAN fall
    # through to _filter_line. All non-float fast paths write through _write_line_to_pixels.
    non_float_sum = (not is_float) and filter_type in (MEAN, VARIANCE)
    if image_type == GRAY16 and filter_type == VARIANCE:
        # Above 2**53 an exact integer sum of squares can differ from ImageJ's
        # successive double additions. Keep the ordered area and side sums (:695-723).
        non_float_sum = k_points * 65535**2 <= 2**53
    non_float_med = (not is_float) and filter_type == MEDIAN and (k_points & 1)
    float_mean = is_float and filter_type == MEAN and (_add_side_sums is _ORIG_ADD_SIDE_SUMS)
    float_med = is_float and filter_type == MEDIAN and (k_points & 1)
    non_float_outliers = (not is_float) and filter_type == OUTLIERS and (k_points & 1)
    if (min_or_max or non_float_sum or non_float_med or float_mean or float_med
            or non_float_outliers) and (roi_w > 0 and roi_h > 0):
        is_sym = all(line_radii[2 * i] == -line_radii[2 * i + 1]
                     and line_radii[2 * i] <= 0 for i in range(kh))
        if is_sym or non_float_med or float_med or float_mean:
            src_2d = pixels.reshape(height, width)
            if roi_x == 0 and roi_y == 0 and roi_w == width and roi_h == height:
                pad = np.pad(src_2d, kr, mode="edge") if kr > 0 else src_2d.copy()
            else:
                ys = np.clip(np.arange(roi_y - kr, roi_y + roi_h + kr), 0, height - 1)
                xs = np.clip(np.arange(roi_x - kr, roi_x + roi_w + kr), 0, width - 1)
                pad = src_2d[np.ix_(ys, xs)]
            if image_type == COLOR_RGB:                      # :632-637
                shift = 16 - 8 * color_channel
                pad = ((pad >> shift) & 255).astype(np.uint8)
            if float_mean:
                if np.isfinite(pad).all():
                    if k_points == 1:
                        src_2d[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = pad
                    elif kr < 2:
                        pad64 = pad.astype(np.float64, copy=False)
                        acc = np.zeros((roi_h, roi_w), dtype=np.float64)
                        for i in range(kh):
                            for dx in range(kr + line_radii[2 * i],
                                            kr + line_radii[2 * i + 1] + 1):
                                acc += pad64[i:i + roi_h, dx:dx + roi_w]
                        src_2d[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = (
                            acc / k_points).astype(np.float32)
                    else:
                        pad64 = pad.astype(np.float64, copy=False)
                        col_delta = np.zeros((roi_h, roi_w), dtype=np.float64)
                        acc0 = np.zeros(roi_h, dtype=np.float64)
                        for i in range(kh):
                            for dx in range(kr + line_radii[2 * i],
                                            kr + line_radii[2 * i + 1] + 1):
                                acc0 += pad64[i:i + roi_h, dx]
                        col_delta[:, 0] = acc0
                        if roi_w > 1:
                            total = np.zeros((roi_h, roi_w - 1), dtype=np.float64)
                            for i in range(kh):
                                l_off = kr + line_radii[2 * i]
                                r_off = kr + line_radii[2 * i + 1]
                                total -= pad64[i:i + roi_h, l_off:l_off + roi_w - 1]
                                total += pad64[i:i + roi_h, r_off + 1:r_off + roi_w]
                            col_delta[:, 1:] = total
                        np.cumsum(col_delta, axis=1, out=col_delta)
                        src_2d[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = (
                            col_delta / k_points).astype(np.float32)
                    return
            elif float_med:
                if (not np.isnan(pad).any()
                        and not (pad.view(np.uint32) == 0x80000000).any()):
                    offsets = [(i, dx) for i in range(kh)
                               for dx in range(kr + line_radii[2 * i],
                                               kr + line_radii[2 * i + 1] + 1)]
                    out_2d = np.empty((roi_h, roi_w), dtype=np.float32)
                    if k_points == 5:
                        band = max(1, min(roi_h, (1 << 18) // max(1, roi_w)))
                        (iy0, ix0), (iy1, ix1), (iy2, ix2), (iy3, ix3), (iy4, ix4) = offsets
                        for y0 in range(0, roi_h, band):
                            y1 = min(roi_h, y0 + band)
                            bh = y1 - y0
                            a = pad[y0 + iy0:y0 + iy0 + bh, ix0:ix0 + roi_w]
                            b = pad[y0 + iy1:y0 + iy1 + bh, ix1:ix1 + roi_w]
                            c = pad[y0 + iy2:y0 + iy2 + bh, ix2:ix2 + roi_w]
                            d = pad[y0 + iy3:y0 + iy3 + bh, ix3:ix3 + roi_w]
                            e = pad[y0 + iy4:y0 + iy4 + bh, ix4:ix4 + roi_w]
                            mn1 = np.minimum(a, b)
                            mx1 = np.maximum(a, b)
                            mn2 = np.minimum(c, d)
                            mx2 = np.maximum(c, d)
                            drop1 = mn1 < mn2
                            p1_lo = np.where(drop1, mn2, mn1)
                            p1_hi = np.where(drop1, mx2, mx1)
                            other = np.where(drop1, mx1, mx2)
                            p2_lo = np.minimum(other, e)
                            p2_hi = np.maximum(other, e)
                            out_2d[y0:y1] = np.minimum(np.maximum(p1_lo, p2_lo),
                                                       np.minimum(p1_hi, p2_hi))
                    elif k_points == 9:
                        _median9_banded(pad, offsets, out_2d, roi_h, roi_w)
                    else:
                        nd = _get_scipy_ndimage() if (roi_h * roi_w >= 4096 and kh == 2 * kr + 1) else None
                        if nd is not None:
                            fp = np.zeros((kh, 2 * kr + 1), dtype=bool)
                            for iy, ix in offsets:
                                fp[iy, ix] = True
                            out_2d = nd.median_filter(
                                pad, footprint=fp, mode="nearest"
                            )[kr:kr + roi_h, kr:kr + roi_w]
                        else:
                            band = max(1, min(roi_h, (1 << 20) // max(1, k_points * roi_w)))
                            half = k_points // 2
                            stack = np.empty((k_points, min(band, roi_h), roi_w), dtype=np.float32)
                            for y0 in range(0, roi_h, band):
                                y1 = min(roi_h, y0 + band)
                                bh = y1 - y0
                                s_view = stack[:, :bh, :]
                                for idx_o, (iy, ix) in enumerate(offsets):
                                    s_view[idx_o] = pad[y0 + iy:y0 + iy + bh, ix:ix + roi_w]
                                s_view.partition(half, axis=0)
                                out_2d[y0:y1] = s_view[half]
                    src_2d[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = out_2d
                    return
            elif non_float_outliers and is_sym:
                op = np.maximum if sign > 0.0 else np.minimum
                cur = pad[:, kr:kr + roi_w].copy()
                h_bands = [cur]
                for dx in range(1, kr + 1):
                    cur = op(cur, pad[:, kr - dx:kr - dx + roi_w])
                    cur = op(cur, pad[:, kr + dx:kr + dx + roi_w])
                    h_bands.append(cur)
                ext_2d = h_bands[line_radii[1]][0:roi_h].copy()
                for i in range(1, kh):
                    op(ext_2d, h_bands[line_radii[2 * i + 1]][i:i + roi_h], out=ext_2d)
                cy0 = kh // 2
                center = pad[cy0:cy0 + roi_h, kr:kr + roi_w]
                sign_f = np.float32(sign)
                threshold_f = np.float32(threshold)
                center_f = center.astype(np.float32)
                with np.errstate(over="ignore"):
                    cand = (center_f * sign_f + threshold_f) < (
                        ext_2d.astype(np.float32) * sign_f)
                out_2d = center.copy()
                if cand.any():
                    ys_c, xs_c = np.nonzero(cand)
                    offsets = [(i, dx) for i in range(kh)
                               for dx in range(kr + line_radii[2 * i],
                                               kr + line_radii[2 * i + 1] + 1)]
                    half = k_points // 2
                    nbrs = np.empty((k_points, ys_c.size), dtype=pad.dtype)
                    for idx_o, (iy, ix) in enumerate(offsets):
                        nbrs[idx_o] = pad[ys_c + iy, xs_c + ix]
                    med = np.partition(nbrs, half, axis=0)[half]
                    with np.errstate(over="ignore"):
                        repl = (center_f[ys_c, xs_c] * sign_f + threshold_f) < (
                            med.astype(np.float32) * sign_f)
                    if repl.any():
                        out_2d[ys_c[repl], xs_c[repl]] = med[repl]
                if roi_w == width:
                    _write_line_to_pixels(out_2d.reshape(-1), pixels, roi_y * width,
                                          roi_h * width, color_channel, image_type)
                else:
                    for ry in range(roi_h):
                        _write_line_to_pixels(out_2d[ry], pixels,
                                              roi_x + (roi_y + ry) * width, roi_w,
                                              color_channel, image_type)
                return
            elif min_or_max:
                if is_float:
                    if not (pad.view(np.uint32) == 0x80000000).any():
                        neg = sign < 0.0
                        work_pad = -pad if neg else pad
                        fmin_sent = np.float32(-3.4028234663852886e38)
                        cur = np.full_like(work_pad[:, kr:kr + roi_w], fmin_sent)
                        np.copyto(cur, work_pad[:, kr:kr + roi_w],
                                  where=(cur < work_pad[:, kr:kr + roi_w]))
                        h_bands = [cur]
                        for dx in range(1, kr + 1):
                            nxt = cur.copy()
                            left = work_pad[:, kr - dx:kr - dx + roi_w]
                            np.copyto(nxt, left, where=(nxt < left))
                            right = work_pad[:, kr + dx:kr + dx + roi_w]
                            np.copyto(nxt, right, where=(nxt < right))
                            cur = nxt
                            h_bands.append(cur)
                        out_2d = h_bands[line_radii[1]][0:roi_h].copy()
                        for i in range(1, kh):
                            cand = h_bands[line_radii[2 * i + 1]][i:i + roi_h]
                            np.copyto(out_2d, cand, where=(out_2d < cand))
                        if neg:
                            out_2d = -out_2d
                        src_2d[roi_y:roi_y + roi_h, roi_x:roi_x + roi_w] = out_2d
                        return
                else:
                    op = np.maximum if sign > 0.0 else np.minimum
                    cur = pad[:, kr:kr + roi_w].copy()
                    h_bands = [cur]
                    for dx in range(1, kr + 1):
                        cur = op(cur, pad[:, kr - dx:kr - dx + roi_w])
                        cur = op(cur, pad[:, kr + dx:kr + dx + roi_w])
                        h_bands.append(cur)
                    out_2d = h_bands[line_radii[1]][0:roi_h].copy()
                    for i in range(1, kh):
                        op(out_2d, h_bands[line_radii[2 * i + 1]][i:i + roi_h],
                           out=out_2d)
                    if roi_w == width:
                        _write_line_to_pixels(out_2d.reshape(-1), pixels, roi_y * width,
                                              roi_h * width, color_channel, image_type)
                    else:
                        for ry in range(roi_h):
                            _write_line_to_pixels(out_2d[ry], pixels,
                                                  roi_x + (roi_y + ry) * width, roi_w,
                                                  color_channel, image_type)
                    return
            elif non_float_sum:
                # Bit-exact non-float MEAN & VARIANCE via banded int64 1D horizontal
                # prefix sums over circular kernel spans (:566-573, :648-663).
                if k_points == 1:
                    if filter_type == MEAN:
                        out_2d = pad.astype(np.float32)
                    else:
                        out_2d = np.zeros((roi_h, roi_w), dtype=np.float32)
                else:
                    dx_rows: dict[int, list[int]] = {}
                    for i in range(kh):
                        dx_rows.setdefault(line_radii[2 * i + 1], []).append(i)
                    band = max(1, min(roi_h, (1 << 18) // max(1, roi_w)))
                    out_2d = np.empty((roi_h, roi_w), dtype=np.float32)
                    pad_w = roi_w + 2 * kr
                    max_val_f32 = np.float32(_max_value(image_type))
                    zero_f32 = np.float32(0.0)
                    is_var = filter_type == VARIANCE
                    for y0 in range(0, roi_h, band):
                        y1 = min(roi_h, y0 + band)
                        bh = y1 - y0
                        bh_p = bh + 2 * kr
                        p_strip = pad[y0:y1 + 2 * kr].astype(np.int64, copy=False)
                        cs1 = np.empty((bh_p, pad_w + 1), dtype=np.int64)
                        cs1[:, 0] = 0
                        np.cumsum(p_strip, axis=1, out=cs1[:, 1:])
                        acc1 = np.zeros((bh, roi_w), dtype=np.int64)
                        for dx, rows_i in dx_rows.items():
                            if dx == 0:
                                rsum = p_strip[:, kr:kr + roi_w]
                            else:
                                rsum = (cs1[:, kr + dx + 1:kr + dx + 1 + roi_w]
                                        - cs1[:, kr - dx:kr - dx + roi_w])
                            for iy in rows_i:
                                acc1 += rsum[iy:iy + bh]
                        if not is_var:
                            out_2d[y0:y1] = (acc1.astype(np.float64) / k_points).astype(np.float32)
                        else:
                            p_sq = p_strip * p_strip
                            cs2 = np.empty((bh_p, pad_w + 1), dtype=np.int64)
                            cs2[:, 0] = 0
                            np.cumsum(p_sq, axis=1, out=cs2[:, 1:])
                            acc2 = np.zeros((bh, roi_w), dtype=np.int64)
                            for dx, rows_i in dx_rows.items():
                                if dx == 0:
                                    rsum2 = p_sq[:, kr:kr + roi_w]
                                else:
                                    rsum2 = (cs2[:, kr + dx + 1:kr + dx + 1 + roi_w]
                                             - cs2[:, kr - dx:kr - dx + roi_w])
                                for iy in rows_i:
                                    acc2 += rsum2[iy:iy + bh]
                            s0 = acc1.astype(np.float64)
                            s1 = acc2.astype(np.float64)
                            val = ((s1 - (s0 * s0) / k_points) / k_points).astype(np.float32)
                            np.clip(val, zero_f32, max_val_f32, out=val)
                            out_2d[y0:y1] = val
                if roi_w == width:
                    _write_line_to_pixels(out_2d.reshape(-1), pixels, roi_y * width,
                                          roi_h * width, color_channel, image_type)
                else:
                    for ry in range(roi_h):
                        _write_line_to_pixels(out_2d[ry], pixels,
                                              roi_x + (roi_y + ry) * width, roi_w,
                                              color_channel, image_type)
                return
            else:
                # Integer MEDIAN: exact 6-compare network for k_points == 5 (r=1), else banded np.partition
                offsets = [(i, dx) for i in range(kh)
                           for dx in range(kr + line_radii[2 * i],
                                           kr + line_radii[2 * i + 1] + 1)]
                out_2d = np.empty((roi_h, roi_w), dtype=pad.dtype)
                if k_points == 5:
                    band = max(1, min(roi_h, (1 << 18) // max(1, roi_w)))
                    (iy0, ix0), (iy1, ix1), (iy2, ix2), (iy3, ix3), (iy4, ix4) = offsets
                    for y0 in range(0, roi_h, band):
                        y1 = min(roi_h, y0 + band)
                        bh = y1 - y0
                        a = pad[y0 + iy0:y0 + iy0 + bh, ix0:ix0 + roi_w]
                        b = pad[y0 + iy1:y0 + iy1 + bh, ix1:ix1 + roi_w]
                        c = pad[y0 + iy2:y0 + iy2 + bh, ix2:ix2 + roi_w]
                        d = pad[y0 + iy3:y0 + iy3 + bh, ix3:ix3 + roi_w]
                        e = pad[y0 + iy4:y0 + iy4 + bh, ix4:ix4 + roi_w]
                        mn1 = np.minimum(a, b)
                        mx1 = np.maximum(a, b)
                        mn2 = np.minimum(c, d)
                        mx2 = np.maximum(c, d)
                        drop1 = mn1 < mn2
                        p1_lo = np.where(drop1, mn2, mn1)
                        p1_hi = np.where(drop1, mx2, mx1)
                        other = np.where(drop1, mx1, mx2)
                        p2_lo = np.minimum(other, e)
                        p2_hi = np.maximum(other, e)
                        out_2d[y0:y1] = np.minimum(np.maximum(p1_lo, p2_lo),
                                                   np.minimum(p1_hi, p2_hi))
                elif k_points == 9:
                    _median9_banded(pad, offsets, out_2d, roi_h, roi_w)
                else:
                    nd = _get_scipy_ndimage() if (roi_h * roi_w >= 4096 and kh == 2 * kr + 1) else None
                    if nd is not None:
                        fp = np.zeros((kh, 2 * kr + 1), dtype=bool)
                        for iy, ix in offsets:
                            fp[iy, ix] = True
                        out_2d = nd.median_filter(
                            pad, footprint=fp, mode="nearest"
                        )[kr:kr + roi_h, kr:kr + roi_w]
                    else:
                        band = max(1, min(roi_h, (1 << 20) // max(1, k_points * roi_w)))
                        half = k_points // 2
                        stack = np.empty((k_points, min(band, roi_h), roi_w), dtype=pad.dtype)
                        for y0 in range(0, roi_h, band):
                            y1 = min(roi_h, y0 + band)
                            bh = y1 - y0
                            s_view = stack[:, :bh, :]
                            for idx_o, (iy, ix) in enumerate(offsets):
                                s_view[idx_o] = pad[y0 + iy:y0 + iy + bh, ix:ix + roi_w]
                            s_view.partition(half, axis=0)
                            out_2d[y0:y1] = s_view[half]
                if roi_w == width:
                    _write_line_to_pixels(out_2d.reshape(-1), pixels, roi_y * width,
                                          roi_h * width, color_channel, image_type)
                else:
                    for ry in range(roi_h):
                        _write_line_to_pixels(out_2d[ry], pixels,
                                              roi_x + (roi_y + ry) * width, roi_w,
                                              color_channel, image_type)
                return

    cache_width = roi_w + 2 * kr                             # :330
    cache_height = kh                                        # :331 with numThreads==1
    cache = [0.0] * (cache_width * cache_height)             # :333

    xmin = roi_x - kr                                        # :397
    xmax = roi_x + roi_w + kr                                # :398
    cache_pointers = make_cache_pointers(line_radii, cache_width)   # :399
    pad_left = -xmin if xmin < 0 else 0                      # :401
    pad_right = xmax - width if xmax > width else 0          # :402
    xmin_inside = xmin if xmin > 0 else 0                    # :403
    xmax_inside = xmax if xmax < width else width            # :404
    width_inside = xmax_inside - xmin_inside                 # :405

    min_or_max_or_outliers = min_or_max or filter_type == OUTLIERS   # :408
    sum_filter = filter_type in (MEAN, VARIANCE)             # :409
    median_filter = filter_type in (MEDIAN, OUTLIERS)        # :410
    sums = [0.0, 0.0] if sum_filter else None                # :411
    wants_buffers = median_filter or filter_type == REMOVE_NAN       # :412-413
    median_buf1 = [0.0] * k_points if wants_buffers else None
    median_buf2 = [0.0] * k_points if wants_buffers else None

    small_kernel = kr < 2                                    # :415

    max_value = math.nan if is_float else _max_value(image_type)   # :419
    values = pixels if is_float else np.zeros(roi_w, dtype=np.float32)  # :420

    previous_y = kh // 2 - cache_height                      # :424
    cache_len = len(cache)

    for y in range(roi_y, roi_y + roi_h):                    # :427-432
        step = cache_width * (y - previous_y)
        cache_pointers = [(p + step) % cache_len for p in cache_pointers]  # :457-458
        previous_y = y                                       # :459
        y_start_reading = max(roi_y - kh // 2, 0) if y == roi_y else y + kh // 2  # :490
        for y_new in range(y_start_reading, y + kh // 2 + 1):            # :491-494
            _read_line_to_cache_or_pad(pixels, width, height, roi_y, xmin_inside,
                                       width_inside, cache, cache_width, cache_height,
                                       pad_left, pad_right, color_channel, kh, y_new,
                                       image_type)
        cache_line_p = cache_width * (y % cache_height) + kr             # :508
        _filter_line(values, width, cache, cache_pointers, k_points, cache_line_p, roi,
                     y, sums, median_buf1, median_buf2, sign, max_value, is_float,
                     filter_type, small_kernel, sum_filter, min_or_max,
                     min_or_max_or_outliers, threshold)
        if not is_float:                                     # :512-513
            _write_line_to_pixels(values, pixels, roi_x + y * width, roi_w,
                                  color_channel, image_type)


# ---------------------------------------------------------------------------
# The doors. `:200-312`.
# ---------------------------------------------------------------------------

def _max_value(image_type: int) -> float:
    """`ImageProcessor.maxValue()` — **moved to `image_processor.max_value` by #358.**

    Read twice in this class: `:419`'s variance ceiling, where the float arm is `NaN`
    instead so that `:571`'s comparison is always false, and `:299`'s top-hat offset, which
    is guarded by `!(ip instanceof FloatProcessor)`. This docstring used to say *"read only
    twice"* full stop, and it stopped being true when `ij.plugin.ContrastEnhancer` arrived
    with a third reader (`ContrastEnhancer.java:38`) — so the rule now lives in the module
    that transcribes the class declaring it, and this is the alias its two call sites keep.
    """
    return image_processor.max_value(image_type)


def is_inverted_lut(plane: Plane) -> bool:
    """`ImageProcessor.isInvertedLut()`, ImageProcessor.java:299-318 — **not a reversal test**.

        for (int i=1; i<255; i++) {
            v1 = icm.getRed(i-1)+icm.getGreen(i-1)+icm.getBlue(i-1);
            v2 = icm.getRed(i)+icm.getGreen(i)+icm.getBlue(i);
            if (v1<v2) { hasAscendingStep = true; break; }
        }
        invertedLut = !hasAscendingStep;

    A LUT is *inverted* when it has **no ascending step at all**, which is weaker than
    descending: a flat LUT is inverted by this rule and so is one that only ever stays
    level or falls. And the loop stops at `i<255`, so the **last entry is never read** —
    a ramp that ascends only in its final step reads as inverted.

    `getIndexColorModel()` is null for a `ColorProcessor` and for the default grey ramp
    (`:303-304`), which is `Plane.palette is None` here, and the answer is then false.

    Three of this class's sign decisions are this one boolean: the outlier polarity XORed
    with `whichOutliers` (`:255`) and the top-hat polarity XORed with `lightBackground`
    (`:258-260`). The reference's `lut` group measures it on every specimen rather than
    taking it off the recipe, because a grey ramp and its reverse hold the same pixels.
    """
    if plane.palette is None or plane.image_type == COLOR_RGB:       # :303-304
        return False
    palette = np.asarray(plane.palette, dtype=np.int64)
    sums = palette[:, 0] + palette[:, 1] + palette[:, 2]
    for i in range(1, min(255, len(sums))):                  # :307
        if sums[i - 1] < sums[i]:                            # :310
            return False                                     # :311, hasAscendingStep
    return True                                              # :316


def is_multi_step_filter(filter_type: int) -> bool:
    """`isMultiStepFilter`, :62-64 — OPEN, CLOSE and TOP_HAT, and nothing else."""
    return OPEN <= filter_type <= TOP_HAT


def _reset_roi_boundary(pixels, snapshot, width: int, roi, roi1) -> None:
    """`resetRoiBoundary`, :818-834 — put back the margin the grown roi filtered.

    Three copies: the rows above `roi`, the left and right strips beside it, and the rows
    below. A multi-step filter is given a roi grown by `(kRadius, kHeight/2)` for its first
    pass (`:275-282`) so that the second pass sees correct data at the roi's own edge; this
    is what stops that growth from being visible in the image.
    """
    roi_x, roi_y, roi_w, roi_h = roi
    r1x, r1y, r1w, r1h = roi1
    for y in range(r1y, roi_y):                              # :822-823
        p = r1x + y * width
        pixels[p:p + r1w] = snapshot[p:p + r1w]
    left_width = roi_x - r1x                                 # :824
    right_width = r1x + r1w - (roi_x + roi_w)                # :825
    for y in range(roi_y, roi_y + roi_h):                    # :826-831
        p_l = r1x + y * width
        p_r = roi_x + roi_w + y * width
        if left_width > 0:
            pixels[p_l:p_l + left_width] = snapshot[p_l:p_l + left_width]
        if right_width > 0:
            pixels[p_r:p_r + right_width] = snapshot[p_r:p_r + right_width]
    for y in range(roi_y + roi_h, r1y + r1h):                # :832-833
        p = r1x + y * width
        pixels[p:p + r1w] = snapshot[p:p + r1w]


def _intersection(a, b):
    """`Rectangle.intersection`, which `:280` takes against the image bounds."""
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[0] + a[2], b[0] + b[2])
    y1 = min(a[1] + a[3], b[1] + b[3])
    return (x0, y0, x1 - x0, y1 - y0)


def rank(plane: Plane, radius: float, filter_type: int, which_outliers: int = 0,
         threshold: float = 50.0, light_background: bool = False,
         dont_subtract: bool = False, roi=None, mask=None, snapshot=None) -> Plane:
    """`rank(ImageProcessor, double, int, int, float, boolean, boolean)`, :242-312.

    The seven-argument door, which the three- and five-argument ones (`:215-217`,
    `:227-229`) fill in defaults for — `whichOutliers=0`, `threshold=50f`, both booleans
    false. All three are public API and `Binary.java:171` uses one of them.

    **`minMaxOutliersSign` is one field answering three questions** (`:253-261`), and this
    is the class's central trick:

        MIN, OPEN            -1, so a minimum is a maximum of negated values
        OUTLIERS             isInvertedLut() == (which == DARK) ? -1 : +1
        TOP_HAT              an inverted LUT XOR a light background decides it

    Everything downstream then compares `cache[p]*sign` and puts the answer back through
    `max*sign` (`:673`, `:541`), so there is no minimum code path to get wrong.

    **The multi-step filters run the whole thing twice** (`:284`, `:290`) with opposite
    signs — a grayscale open is a minimum then a maximum — and when the roi is a
    sub-image the first pass is given a roi grown by `(kRadius, kHeight/2)` and clipped to
    the image (`:275-282`), with `resetRoiBoundary` putting the margin back afterwards
    (`:292`). Top-hat then subtracts the opened image from the snapshot (`:296-309`) with
    an `offset` of `ip.maxValue()` for a non-float image whose sign came out `+1`.

    `roi`, `mask` and `snapshot` are arguments where ij1 reads them off the processor,
    which is `plugin_filter_runner`'s keyword contract and ADR 0007's consequence. `mask`
    is accepted and **unread**, exactly as ij1's is: `:244` fetches it only so that `:287`
    can put it back after the multi-step passes reset the roi, and `SUPPORTS_MASKING` in
    `SETUP_FLAGS` makes the *runner* restore the pixels outside an irregular shape.

    Returns a new `Plane`; ij1 mutates the processor in place, and the pixels here are a
    copy taken at the top for the same reason `Plane` is frozen.
    """
    out2d = np.array(plane.pixels, copy=True, order="C")
    pixels = out2d.reshape(-1)
    width = plane.width
    height = plane.height
    work = plane.like(out2d)
    if roi is None:                                          # :243, ip.getRoi()
        roi = (0, 0, width, height)
    roi = tuple(int(v) for v in roi)
    line_radii = make_line_radii(radius)                     # :246

    snapshot_required = ((filter_type == TOP_HAT and not dont_subtract)      # :248-249
                         or (is_multi_step_filter(filter_type)
                             and (roi[2] != width or roi[3] != height)))
    if snapshot_required and snapshot is None:               # :250-251
        snapshot = pixels.copy()
    if snapshot is not None:
        snapshot = np.asarray(snapshot).reshape(-1)

    sign = -1.0 if filter_type in (MIN, OPEN) else 1.0       # :253
    if filter_type == OUTLIERS:                              # :254-255
        sign = -1.0 if (is_inverted_lut(plane)
                        == (which_outliers == DARK_OUTLIERS)) else 1.0
    if filter_type == TOP_HAT:                               # :257-261
        inverted_lut = is_inverted_lut(plane)
        invert = ((inverted_lut and not light_background)
                  or (not inverted_lut and light_background))
        sign = 1.0 if invert else -1.0

    snap_plane = None
    is_image_part = roi[2] < width or roi[3] < height        # :265
    if filter_type == TOP_HAT and not dont_subtract:         # :267-270
        snap_plane = plane.create_processor(width, height)
        snap_plane.pixels[:] = snapshot.reshape(height, width)

    fp = None
    snap_fp = None
    roi1 = None
    for ch in range(image_processor.get_n_channels(plane)):  # :271
        filter_type1 = filter_type                           # :272
        pass_roi = roi
        if is_multi_step_filter(filter_type):                # :273
            filter_type1 = MIN if sign == -1.0 else MAX      # :274
            if is_image_part:                                # :275
                kr = k_radius(line_radii)                    # :276
                kh = k_height(line_radii)                    # :277
                grown = (roi[0] - kr, roi[1] - kh // 2,      # :278-279, Rectangle.grow
                         roi[2] + 2 * kr, roi[3] + 2 * (kh // 2))
                roi1 = _intersection(grown, (0, 0, width, height))       # :280
                pass_roi = roi1                              # :281
        _do_filtering(pixels, plane.image_type, width, height, pass_roi, line_radii,
                      filter_type1, sign, threshold, ch)     # :284
        if is_multi_step_filter(filter_type):                # :285
            filter_type2 = MAX if sign == -1.0 else MIN      # :289
            _do_filtering(pixels, plane.image_type, width, height, roi, line_radii,
                          filter_type2, -sign, threshold, ch)            # :290
            if is_image_part:                                # :291
                _reset_roi_boundary(pixels, snapshot, width, roi, roi1)  # :292

        if filter_type == TOP_HAT and not dont_subtract:     # :296
            offset = 0.0                                     # :297
            if sign == 1.0 and plane.image_type != GRAY32:   # :298-299
                offset = _max_value(plane.image_type)
            fp = image_processor.to_float(work, ch, fp)      # :300
            snap_fp = image_processor.to_float(snap_plane, ch, snap_fp)  # :301
            px = fp.pixels.reshape(-1)                       # :302
            snap_px = snap_fp.pixels.reshape(-1)             # :303
            for y in range(roi[1], roi[1] + roi[3]):         # :305-307
                p = y * width + roi[0]
                px[p:p + roi[2]] = (np.float32(snap_px[p:p + roi[2]])
                                    - np.float32(px[p:p + roi[2]])
                                    + np.float32(offset))
            image_processor.set_pixels(work, ch, fp)         # :308
            pixels = work.pixels.reshape(-1)
    return work


def set_display_range(plane: Plane) -> Plane:
    """`setDisplayRange(ImageProcessor)`, :843-846 — the `final` arm's whole body.

        if ((ip instanceof ByteProcessor) || (ip instanceof ColorProcessor)) return;
        new ContrastEnhancer().stretchHistogram(ip, 0.5);

    **The early return is the reason `Variance...` and `Top Hat...` are built rows.** An
    8-bit or RGB image reaches `:844` and stops there, so the two rows run end to end on
    every specimen ADR 0014 measured.

    > **RETIRED (#358).** A 16- or 32-bit image reaches `:845`, and until #358 that was a
    > `_refuse("stretch")` at the site — *"PyFiji has no
    > `ij.plugin.ContrastEnhancer.stretchHistogram(ip, 0.5)` yet"* — so the two rows ran
    > end to end and then refused on the restretch, with the filtered pixels already in
    > place. `contrast_enhancer.ContrastEnhancer.stretch_histogram_ip` is that method now,
    > graded cell for cell against `docs/wayfinder/contrast-enhancer-reference.tsv`'s
    > `stretch2` group, which measures this exact door — the two-argument overload — on
    > all twelve of that reference's specimens.
    >
    > `docs/wayfinder/rank-filters.md`'s pricing table said *"runs, refuses at the
    > restretch"* for both rows; it says what they do now.
    """
    from pyfiji.ij1 import contrast_enhancer

    if plane.image_type in (GRAY8, COLOR_256, COLOR_RGB):    # :844
        return plane
    return contrast_enhancer.ContrastEnhancer().stretch_histogram_ip(plane, 0.5)  # :845


def show_masks():
    """`showMasks()`, :919-936 — 99 slices of what `makeLineRadii` means.

    A 150x150 float stack, one slice per radius from 0.5 to 49.5 in steps of 0.5, each
    holding the kernel painted as 1.0 on a field of zeros and centred at
    `(w/2, h/2 - kHeight/2)`. The slice label is `"radius="+r+", size="+(2*kRadius+1)`
    (`:933`), where `r` is a `double` — so Java writes `radius=1.0` and not `radius=1`, and
    the accumulation is exact because 0.5 is a power of two.

    `new FloatProcessor(w,h,new int[w*h])` at `:924` is the **int-array** constructor, so
    the field starts at 0.0f rather than being uninitialised.

    **This arm is not in the reference table**, because `.show()` at `:935` puts a window
    on the screen and `docs/agents/measuring.md` will not take the `desktop` lock for one.
    It is transcribed from source and asserted against the source instead —
    `tests/test_rank_filters.py::test_show_circular_masks_paints_the_kernel_it_computes`
    rebuilds each slice from `make_line_radii`, which is the half that *is* measured.
    """
    from pyfiji.ij1 import image_stack

    w = MASKS_SIZE                                           # :920
    h = MASKS_SIZE
    stack = image_stack.Stack(w, h, None)                    # :921
    r = 0.5                                                  # :923
    while r < 50:
        pixels = np.zeros((h, w), dtype=np.float32)          # :924-925
        line_radii = make_line_radii(r)                      # :926
        kh = k_height(line_radii)                            # :927
        kr = k_radius(line_radii)                            # :928
        y0 = h // 2 - kh // 2                                # :929
        for i in range(kh):                                  # :930-932
            y = y0 + i
            pixels[y, w // 2 + line_radii[2 * i]:w // 2 + line_radii[2 * i + 1] + 1] = 1.0
        stack.add_slice_processor(Plane(pixels, GRAY32),     # :933
                                  f"radius={r}, size={2 * kr + 1}")
        r += 0.5
    imp = image_stack.image_of("Masks", stack)               # :935
    imp.show()
    return imp


# ---------------------------------------------------------------------------
# The PlugInFilter. `:73-206`.
# ---------------------------------------------------------------------------

class RankFilters:
    """`RankFilters implements ExtendedPlugInFilter, DialogListener`.

    The instance state ij1 carries. `filter_type` is what `setup` decided from the row's
    argument, `radius`/`threshold`/`which_outliers`/`light_background`/`dont_subtract` are
    what the dialog set, and `flags` is a **field** that `setup` and `dialog_item_changed`
    both mutate — which is how `showDialog:160` can hand `IJ.setupDialog` a
    `FINAL_PROCESSING` that neither of them returned.
    """

    def __init__(self, imp=None):
        from pyfiji.ij1 import prefs

        self.imp = imp                                       # :46
        self.filter_type = MEAN                              # :31, Java's int default
        self.radius = 0.0                                    # :32
        self.threshold = 0.0                                 # :33
        self.which_outliers = 0                              # :34
        #: `:35` — **a preference, and it is read at construction**. `Prefs.get("bs.
        #: background", true)` is `Process ▸ Subtract Background...`'s own checkbox, shared
        #: by name; on a fresh install and on the team's file it reads `true`, which the
        #: reference's env table records as `prefs.bsBackground`. The dialog then
        #: overwrites it from `lastLightBackground`, which is `false` (`:41`), so the field
        #: decides nothing for a menu click and everything for a caller that never opens a
        #: dialog.
        self.light_background = prefs.get(prefs.BS_BACKGROUND)
        self.dont_subtract = False                           # :36
        self.flags = SETUP_FLAGS                             # :45
        self.n_passes = 1                                    # :47
        self.pfr = None                                      # :48
        self.pass_ = 0                                       # :49
        self.previewing = False                              # :50
        #: `:52`. Read for `showDialog`'s stack arithmetic (`:171`) and for the worker
        #: count this transcription does not use; see the module docstring.
        self.num_threads = prefs.get_threads()
        #: The fractions `showProgress` computed, in order — `gaussian_blur`'s arrangement,
        #: and the 100 ms sampling above it (`:446`) is no more transcribable here.
        self.progress: list[float] = []

    # ------------------------------------------------------------ the row's own
    def setup(self, arg: str, imp) -> int:
        """`setup`, :73-114 — eleven arms, and two of them never return a filter type.

        Nine argument strings choose a `filterType`; `masks` runs the whole row and
        returns `DONE` (`:100-102`); `final` is not an argument any row carries but the
        one `PlugInFilterRunner` feeds back when `FINAL_PROCESSING` is set (`:98-99`).
        The else arm (`:103-105`) is an `IJ.error` for a macro that misspelled one.

        **`variance` sets `FINAL_PROCESSING` here and `tophat` sets it in the dialog**
        (`:83` against `:191-196`), because the top-hat arm can be turned off by the
        *Don't subtract* checkbox and the variance arm cannot.

        The `nan` guard at `:94` is a **bit-depth** test on the ImagePlus, so an API caller
        that passes `imp=null` skips it entirely and can run `REMOVE_NAN` on anything —
        which the reference's `flags` group records from both sides.

        `:107-112` adds `SNAPSHOT`, and only for a multi-step filter whose roi does not
        contain the whole image. ij1 writes that as `!roi.getBounds().contains(new
        Rectangle(width, height))` with the comment *"actually tested: NOT (Roi>=image)"*,
        which is the containment test the other way round and is transcribed as such.
        """
        from pyfiji.ij1.ij import IJ

        self.imp = imp                                       # :74
        if arg == "mean":                                    # :75-76
            self.filter_type = MEAN
        elif arg == "min":                                   # :77-78
            self.filter_type = MIN
        elif arg == "max":                                   # :79-80
            self.filter_type = MAX
        elif arg == "variance":                              # :81-83
            self.filter_type = VARIANCE
            self.flags |= plugin_filter.FINAL_PROCESSING
        elif arg == "median":                                # :84-85
            self.filter_type = MEDIAN
        elif arg == "outliers":                              # :86-87
            self.filter_type = OUTLIERS
        elif arg == "despeckle":                             # :88-89
            self.filter_type = DESPECKLE
        elif arg == "tophat":                                # :90-91
            self.filter_type = TOP_HAT
        elif arg == "nan":                                   # :92-97
            self.filter_type = REMOVE_NAN
            if imp is not None and imp.bit_depth() != 32:
                IJ.error("RankFilters", '"Remove NaNs" requires a 32-bit image')
                return plugin_filter.DONE
        elif arg == "final":                                 # :98-99
            set_display_range(imp.processor())
        elif arg == "masks":                                 # :100-102
            show_masks()
            return plugin_filter.DONE
        else:                                                # :103-105
            IJ.error("RankFilters", "Argument missing or undefined: " + arg)
            return plugin_filter.DONE
        if is_multi_step_filter(self.filter_type) and imp is not None:   # :107
            roi = imp.roi                                    # :108
            if roi is not None and not _contains(              # :109
                    (roi.x, roi.y, roi.width, roi.height),
                    (0, 0, imp.width, imp.height)):
                self.flags |= plugin_filter.SNAPSHOT         # :111
        return self.flags                                    # :113

    def show_dialog(self, imp, command, pfr) -> int:
        """`showDialog`, :116-177 — and `Despeckle` never sees a dialog at all.

        `:117-119` rewrites `DESPECKLE` to `MEDIAN` with radius 1 and skips the whole
        block, which is why `Process ▸ Noise ▸ Despeckle` is the one row of the ten that
        asks the user nothing. It still falls through to `IJ.setupDialog` at `:160`, so a
        stack in front of it still reaches the *Process all N images?* box.

        The remembered radius is per filter type and a zero means two (`:122`), so the
        first `Median...` of a session offers 2 and so does the first `Mean...`.

        **`Remove Outliers...` is the only arm that builds no numeric field**, and the
        fork is written as ij1 writes it — two consecutive `if`s on the same value
        (`:123`, `:125`) rather than one `if/else`, because `:124` and `:127` place
        *different widgets at the same grid row* and a reader who collapsed them would
        lose that `Radius` and `Radius:` are two different labels.

        `:128-131` is the whole of what [#556](https://github.com/aseeber/PyFiji/issues/556)
        paid for: the *Threshold* slider's upper bound is `lastThreshold*2` **or** the
        image's own standard deviation, whichever is larger, so the slider's span is a
        property of the pixels in front of it. `imp.get_raw_statistics()` is
        `ImagePlus.java:1111-1117` and the three tickets that got it here are on
        `NOT_TRANSCRIBED` above. **The bound is read from `LAST_THRESHOLD` and not from
        `self.threshold`** (`:128`, `:132`), so a second `Remove Outliers...` in one
        session opens at the first one's answer and with a span computed from it.

        `:126` computes `int digits = imp.getType()==GRAY32 ? 2 : 0` and never uses it.
        Dead in ij1 and absent here rather than kept as a comment-shaped stub —
        `gaussian_blur.run`'s ruling on `:135`'s unread `Rectangle roi`.

        **`addChoice` is handed a `list` where ij1 hands an array** (`:133`):
        `OUTLIER_STRINGS` is a tuple because it is module state ij1 declares `final`, and
        `add_choice` stores what it is given into a `Cell.items` the dialog widget then
        indexes — so the copy is deliberate and not a conversion for the call's sake.

        `:148-157` writes the remembered parameters back **only when `Macro.getOptions()`
        is null**, which is ij1's own *interactive use* test: a macro leaves the defaults
        alone. `IJ.register` (`:147`) protects those statics from the garbage collector and
        has nothing to do here, for the reason `image_math.ImageMath.setup` gives.
        """
        from pyfiji.ij1 import gui, ij as ij_module, macro
        from pyfiji.ij1.ij import setup_dialog

        global LAST_THRESHOLD, LAST_WHICH_OUTLIERS
        global LAST_LIGHT_BACKGROUND, LAST_DONT_SUBTRACT

        if self.filter_type == DESPECKLE:                    # :117-119
            self.filter_type = MEDIAN
            self.radius = 1.0
        else:
            gd = gui.new_non_blocking_dialog(command, imp)   # :121
            remembered = LAST_RADIUS[self.filter_type]       # :122
            self.radius = 2 if remembered <= 0 else remembered
            if self.filter_type != OUTLIERS:                 # :123
                gd.add_numeric_field("Radius", self.radius, 1, 6, "pixels")  # :124
            if self.filter_type == OUTLIERS:                 # :125-134
                gd.add_slider("Radius:", 0.5, 25, self.radius, 0.5)          # :127
                max_value = LAST_THRESHOLD * 2               # :128
                stats = imp.get_raw_statistics()             # :129
                if stats.std_dev > max_value:                # :130
                    max_value = stats.std_dev                # :131
                gd.add_slider("Threshold:", 0, max_value, LAST_THRESHOLD)    # :132
                gd.add_choice("Which outliers", list(OUTLIER_STRINGS),       # :133
                              OUTLIER_STRINGS[LAST_WHICH_OUTLIERS])
                gd.add_help(ij_module.URL2 + "/docs/menus/process.html#outliers")  # :134
            elif self.filter_type == REMOVE_NAN:             # :135-136
                gd.add_help(ij_module.URL2 + "/docs/menus/process.html#nans")
            elif self.filter_type == TOP_HAT:                # :137-139
                gd.add_checkbox("Light Background", LAST_LIGHT_BACKGROUND)
                gd.add_checkbox("Don't subtract (grayscale open)", LAST_DONT_SUBTRACT)
            gd.add_preview_checkbox(pfr)                     # :141
            gd.add_dialog_listener(self)                     # :142
            self.previewing = True                           # :143
            gd.show_dialog()                                 # :144
            self.previewing = False                          # :145
            if gd.was_canceled:                              # :146
                return plugin_filter.DONE
            if macro.get_options() is None:                  # :148-157
                LAST_RADIUS[self.filter_type] = self.radius
                if self.filter_type == OUTLIERS:
                    LAST_THRESHOLD = self.threshold
                    LAST_WHICH_OUTLIERS = self.which_outliers
                elif self.filter_type == TOP_HAT:
                    LAST_LIGHT_BACKGROUND = self.light_background
                    LAST_DONT_SUBTRACT = self.dont_subtract
        self.pfr = pfr                                       # :159
        self.flags = setup_dialog(imp, self.flags)           # :160
        if self.flags & plugin_filter.DOES_STACKS:           # :161
            size = imp.width * imp.height                    # :162
            roi = imp.roi                                    # :163
            if roi is not None:                              # :164-167
                size = roi.width * roi.height
            work_to_do = size * float(self.radius)           # :168
            if self.filter_type in (MEAN, VARIANCE):         # :169
                work_to_do *= 0.5
            elif self.filter_type == MEDIAN:                 # :170
                work_to_do *= self.radius * 0.5
            if work_to_do < 1e6 and imp.stack_size() >= 2 * self.num_threads:   # :171
                self.num_threads = 1                         # :172
                self.flags |= plugin_filter.PARALLELIZE_STACKS               # :173
        return self.flags                                    # :176

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged`, :179-198 — it **vetoes**, and it moves a flag.

        Returning false disables the OK button and the preview checkbox and skips every
        later listener including the runner (`GenericDialog.java:1852-1857`), so an
        out-of-range radius is not clamped — the dialog simply cannot be OK-ed.

        **The ceiling is per filter type**: 100 for median, outliers and remove-NaNs, 1000
        for everything else (`:188`). A median's cost grows with the *square* of the radius
        where a mean's does not, which is the same asymmetry `:170` prices.

        `:191-196` is the only place `FINAL_PROCESSING` moves after `setup`: *Don't
        subtract* is a grayscale open, which keeps the display range, and a top-hat
        restretches it.
        """
        self.radius = gd.get_next_number()                   # :180
        if self.filter_type == OUTLIERS:                     # :181-183
            self.threshold = gd.get_next_number()
            self.which_outliers = gd.get_next_choice_index()
        elif self.filter_type in (TOP_HAT, OPEN, CLOSE):     # :184-187
            self.light_background = gd.get_next_boolean()
            self.dont_subtract = gd.get_next_boolean()
        max_radius = 100 if self.filter_type in (MEDIAN, OUTLIERS, REMOVE_NAN) else 1000
        if (gd.invalid_number or self.radius < 0 or self.radius > max_radius   # :189
                or (self.filter_type == OUTLIERS and self.threshold < 0)):
            return False                                     # :190
        if self.filter_type == TOP_HAT:                      # :191
            if self.dont_subtract:                           # :192-193
                self.flags &= ~plugin_filter.FINAL_PROCESSING
            else:                                            # :194-195
                self.flags |= plugin_filter.FINAL_PROCESSING
        return True                                          # :197

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :200-206 — the row's own arm.

            rank(ip, radius, filterType, whichOutliers, (float)threshold,
                 lightBackground, dontSubtract);
            if (IJ.escapePressed()) ip.reset();
            else if (previewing && (flags&FINAL_PROCESSING)!=0) setDisplayRange(ip);

        `(float)threshold` at `:201` is a **narrowing**, and it is the only place the
        dialog's `double` becomes the `float` `filterLine` compares against.

        The `ip.reset()` arm restores the runner's snapshot; **with no snapshot `reset()` is
        a no-op** in all four processors (`ByteProcessor.java:175-178`,
        `ColorProcessor.java:198-201`, `FloatProcessor.java:253-260`,
        `ShortProcessor.java:200-207`), so the filtered `result` stands. The preview arm
        needs a live dialog.
        """
        from pyfiji.ij1.ij import IJ

        result = rank(plane, self.radius, self.filter_type, self.which_outliers,
                      float(np.float32(self.threshold)), self.light_background,
                      self.dont_subtract, roi=roi, mask=mask, snapshot=snapshot)   # :201
        if IJ.escape_pressed():                              # :202-203
            if snapshot is None:
                return result       # reset() is a no-op without a snapshot
            return plane.like(np.asarray(snapshot).reshape(plane.pixels.shape).copy())
        if self.previewing and (self.flags & plugin_filter.FINAL_PROCESSING):   # :204-205
            set_display_range(result)
        return result

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses`, :941-944. `nPasses == 0` suppresses the progress bar (`:947`)."""
        self.n_passes = n_passes
        self.pass_ = 0                                       # :943

    def show_progress(self, percent: float, rgb: bool) -> None:
        """`showProgress`, :946-951 — and **RGB triples the denominator**.

        `nPasses2 = rgb ? nPasses*3 : nPasses` (`:948`), so a filter that reported one pass
        for an RGB image reports a third of the bar per channel. Recorded rather than
        drawn, for `gaussian_blur.show_progress`' reason.
        """
        if self.n_passes == 0:                               # :947
            return
        n_passes2 = self.n_passes * 3 if rgb else self.n_passes          # :948
        self.progress.append(self.pass_ / n_passes2 + percent / n_passes2)


def _contains(outer, inner) -> bool:
    """`Rectangle.contains(Rectangle)`, which `:109` asks of the roi's bounds.

    An empty rectangle contains nothing, which is `java.awt.Rectangle`'s own first test
    and the reason this is a function rather than four comparisons inline.
    """
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    if ow <= 0 or oh <= 0 or iw <= 0 or ih <= 0:
        return False
    return ix >= ox and iy >= oy and ix + iw <= ox + ow and iy + ih <= oy + oh


#: The ten rows, from `IJ_Props.txt`: `filters03`-`filters09` and `filters18` for the
#: `Process ▸ Filters` seven, `noise05`-`noise07` for the `Process ▸ Noise` three.
#:
#: **`Remove Outliers...` joined at [#556](https://github.com/aseeber/PyFiji/issues/556)**
#: and the module has had no `MENU_GAPS` since. It sat in that dict from
#: [#328](https://github.com/aseeber/PyFiji/issues/328), under two different mechanism
#: names, and a label may be claimed by only one of the two (`executer._claim`) — so the
#: move is a deletion there and an insertion here, on one commit, and `BUILT_LABELS` picks
#: it up for free because it is derived.
MENU_ROWS = {
    "Mean...": "mean",                                       # IJ_Props.txt:326 filters04
    "Minimum...": "min",                                     # :327 filters05
    "Maximum...": "max",                                     # :328 filters06
    "Variance...": "variance",                               # :330 filters08
    "Median...": "median",                                   # :325 filters03
    "Despeckle": "despeckle",                                # :251 noise05
    "Remove Outliers...": "outliers",                        # :252 noise06
    "Remove NaNs...": "nan",                                 # :253 noise07
    "Top Hat...": "tophat",                                  # :331 filters09
    "Show Circular Masks...": "masks",                       # :340 filters18
}
MENU_COMMAND = RankFilters

#: Every row in `MENU_ROWS`, because every one of them is built. A label in `MENU_ROWS`
#: and not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
