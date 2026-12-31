"""TRANSCRIPTION — ij/plugin/filter/BackgroundSubtracter.java, and `Process ▸ Subtract
Background...`.

Eight hundred and twenty-nine lines of ij1, **twenty-one methods** and a second class — and
the row is one call to `rollingBallBackground`, which is **two whole algorithms behind one
checkbox** ([#411](https://github.com/aseeber/PyFiji/issues/411)).

    setup(arg, imp)                       the `final` arm, and nothing else            :74-80
    showDialog(imp, command, pfr)         six widgets, and a `replaceAll` on the macro :82-122
    dialogItemChanged(gd, e)              five reads and one veto                      :124-134
    run(ip)                               the fork, and a preview-only rescale         :137-145
    rollingBallBrightnessBackground(..)   getHSB, the grey algorithm, setHSB           :170-181
    rollingBallBackground(..)             the public door: per channel, then subtract  :198-265
    slidingParaboloidFloatBackground(..)  nine passes in six directions                :271-316
    filter1D(fp, direction, ..)           the line geometry of those six              :320-382
    lineSlideParabola(..)                 the parabola itself, and the edge estimate   :403-480
    correctCorners(fp, ..)                eight lines and a `/3`                      :486-519
    rollingBallFloatBackground(..)        invert, smooth, shrink, roll, enlarge        :525-551
    shrinkImage(ip, shrinkFactor)         a minimum filter that also decimates        :554-579
    rollBall(ball, fp)                    the ring-buffer sweep                        :593-649
    enlargeImage(small, fp, shrink)       bilinear, and an index that truncates        :655-689
    makeInterpolationArrays(..)           that index                                   :701-709
    filter3x3(fp, type) / filter3(..)     rows then columns, and a `double` total      :718-749
    setNPasses(n) / showProgress(p)       the pass arithmetic                          :752-765
    class RollingBall(radius)             the shrink table and the ball patch          :773-829

The two of the twenty-one that are not in that table are `subtractRGBBackround` (`:148-150`)
and `subtractBackround` (`:152-154`), each one line and each a 2008 compatibility shim for a
caller ij1 no longer has — and both are spelled `Backround`, with the `g` missing, in a
`public` API that has kept the typo for seventeen years because renaming it would break the
callers it exists for. Absent here rather than transcribed: they hard-code
`createBackground=false`, `useParaboloid=false` and `correctCorners=true` into the public door
below, which is a shape a caller can ask for directly.

`docs/wayfinder/background-subtracter-rows.md` is the findings and
`tools/background_subtracter_reference.js` is the oracle.

THE ROW RUNS, AND THE DEFAULT RGB CLICK COST A DOOR OUTSIDE ij1
===============================================================

Nothing in `showDialog` is a mechanism this port lacks: `new GenericDialog(command)`,
`addNumericField(…, 1, 6, "pixels")`, four `addCheckbox`, `addPreviewCheckbox`,
`addDialogListener`, `addHelp` and `IJ.setupDialog` are all built. What was not built is
under `run:138-139`: an RGB image with *Separate colors* **unticked** — the static default
(`:51`) — goes through `rollingBallBrightnessBackground`, which is
`ColorProcessor.getHSB`, the grey algorithm on the brightness byte, and
`ColorProcessor.setHSB`. `ij1/converter.py` has named those two as absences since #61.
`ij1/java_color.py` is `java.awt.Color`'s half of them, and it is the third module in this
tree whose subject is not ij1 (ADR 0015).

FLOAT32 IS THE WHOLE OF THE FIDELITY PROBLEM, AGAIN
====================================================

Everything below `toFloat` is `float[]`, and `gaussian_blur.py`'s rule applies unchanged:
**vectorise across lines and never across an accumulation.** Two places in this class are
accumulations and both are transcribed as loops:

* `lineSlideParabola` (`:403-480`) is sequential by construction — the parabola's second
  touching point decides where the next one starts — so it is a Python loop over `np.float32`
  scalars and not an array expression.
* `filter3`'s `shiftBy` (`:731-749`) is a **`double`** running total of `float`
  differences, summed along each line and then across `width + height` lines in a fixed
  order (`:723-726`). `sum(...)` over a Python list is that order; `np.sum` is pairwise and
  is not.

Everything else is exactly vectorisable, and one of them needs an argument rather than an
assertion — see `roll_ball`.

WHAT THE SELECTION DOES, WHICH IS NOTHING
==========================================

`flags` (`:70`) is `DOES_ALL|FINAL_PROCESSING|KEEP_PREVIEW|PARALLELIZE_STACKS` and carries
**no `SUPPORTS_MASKING`**; `run(ip)` never reads `ip.getRoi()`, and neither does anything it
calls — every method sizes itself off `fp.getWidth()`/`getHeight()`. So a selection in front
of this row is handed to the filter by `PlugInFilterRunner` and ignored, and the whole image
moves. `command-effects.tsv:346` drove it with `roi=32,32,16,16` on both specimens and
recorded a whole-image `img.px` change for exactly that reason.

AND THE DISPLAY RANGE MOVES THROUGH A SECOND `setup`
=====================================================

The subtract arm writes the source's own `pixels` array (`:225-261`) and never calls
`setPixels`, so it moves no range and clears no threshold. What moves them is
`FINAL_PROCESSING`: the runner calls `setup("final", imp)` a second time and `:76` is
`imp.getProcessor().resetMinAndMax()`. That is where `command-effects.tsv:346`'s
`img.dmin=60000>18` and `img.thr=61259-62009>none` come from — a different statement, in a
different call, from the one that moved the pixels.

NOT TRANSCRIBED, and each is named rather than approximated:

* **`Thread.currentThread().isInterrupted()`** at `:368`, `:537`, `:539`, `:541`, `:545` and
  the 100 ms sampling at `:605-610`. PyFiji runs a filter on the calling thread and
  `IJ.escape_pressed` is its escape hatch; there is no thread to interrupt, so the guards are
  absent rather than stubbed — `gaussian_blur.py`'s ruling on the same five lines.
* **`IJ.showProgress`** (`:764`). `show_progress` records the fraction, as
  `rank_filters.show_progress` does, because a progress bar is a window and the fractions are
  what a reference can grade.
* **`IJ.register`** (`:109`), which protects the statics from the garbage collector and has
  nothing to do in Python — `image_math.ImageMath.setup`'s ruling.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import image_processor, macro, plugin_filter, prefs
from pyfiji.ij1.float_processor import java_float, java_int
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `Float.MAX_VALUE`, the sentinel `rollBall` fills unprocessed pixels with (`:616`) and the
#: one `lineSlideParabola` starts its minimum at (`:404`).
FLOAT_MAX = float(np.finfo(np.float32).max)

#: `:49` — `private static double staticRadius = 50`. The rolling ball radius a click starts
#: from, and the one a **macro** is reset to at `:88` whatever the last click left behind.
STATIC_RADIUS = 50.0

#: `:50`'s value once something has asked for it. `None` means nobody has, which is not a
#: state ij1 has — see `static_light_background`.
_STATIC_LIGHT_BACKGROUND = None

#: `:51` — `private static boolean staticSeparateColors`. **Unticked**, so the default RGB
#: click takes `rollingBallBrightnessBackground` and the HSB detour, not the per-channel one.
STATIC_SEPARATE_COLORS = False

#: `:52` — `private static boolean staticCreateBackground`, *"don't subtract the background
#: (e.g., for processing the background before subtracting)"*.
STATIC_CREATE_BACKGROUND = False

#: `:53` — `private static boolean staticUseParaboloid`. Unticked, so a click rolls a ball.
STATIC_USE_PARABOLOID = False

#: `:54` — `private static boolean staticDoPresmooth = true`. The dialog offers its
#: **negation** (`:101`'s *Disable smoothing*), so the box a user sees is unticked and the
#: field behind it is true.
STATIC_DO_PRESMOOTH = True

#: `:64` — `private final static int MAXIMUM = 0, MEAN = 1`, `filter3x3`'s two types.
MAXIMUM, MEAN = 0, 1

#: `:65-66` — the six directions `filter1D` knows. Six names and **nine passes**, because
#: three of them are run twice (`:299-307`).
X_DIRECTION, Y_DIRECTION = 0, 1
DIAGONAL_1A, DIAGONAL_1B, DIAGONAL_2A, DIAGONAL_2B = 2, 3, 4, 5

#: `:299-307`, the nine `filter1D` calls in the order they are made. **Three directions are
#: run twice** and ij1's comments at `:301` and `:306` say why — *"redo for better accuracy"*:
#: the parabola's hull depends on what the previous pass left, so a second pass in a direction
#: already done is not idempotent. Named as data rather than written out nine times, because
#: `test_background_subtracter` deletes the repeats and counts what moves.
PASS_ORDER = (X_DIRECTION, Y_DIRECTION, X_DIRECTION, DIAGONAL_1A, DIAGONAL_1B,
              DIAGONAL_2A, DIAGONAL_2B, DIAGONAL_1A, DIAGONAL_1B)

#: `:410` — `float curvatureTest = 1.999f*coeff2`, with ij1's own reason in the comment:
#: *"not 2: numeric scatter of 2nd derivative"*. A point whose second difference is exactly
#: the parabola's curvature is kept by the 0.05% slack and dropped without it.
CURVATURE_SLACK = np.float32(1.999)

#: `:441` — `recalculateLimitNow = -3`, so the expensive `Math.sqrt` bound at `:443-447` is
#: recomputed three iterations **after** the slope improves rather than immediately. A speed
#: decision over a safe upper bound, so deleting it should move nothing — which is a
#: measurement and not an argument; see `MUTANTS_WORTH`.
SEARCH_LIMIT_DELAY = -3

#: How `filter_1d` batches the independent lines of one pass: the longest line it gathers into
#: a dense slope table, and the most `lines x length x length` cells one table may hold. Past
#: either, the pass runs `line_slide_parabola` line by line, as ij1 does.
BATCH_MAX_LENGTH = 128
BATCH_MAX_CELLS = 1 << 20

#: `roll_ball` windows a shrunken image of at most this many pixels in bands, and walks a
#: larger one a ball offset at a time. Measured, not ij1's: the two are bit-identical.
ROLL_BALL_WINDOW_CELLS = 1 << 8

#: A float32 scratch strip fits in 256 KiB unless a single line is longer.
FLOAT_STRIP_CELLS = 1 << 16

#: `:514-517` — `corners[i]/3`, and the three is the number of **directions** each corner was
#: estimated from (its two edges and its diagonal), not a constant of the geometry.
CORNER_DIRECTIONS = np.float32(3)

#: `:67` — `private final static int DIRECTION_PASSES = 9`. Nine, and `filter1D` is called
#: nine times at `:299-307`; the constant is what `setNPasses` multiplies by and it agrees
#: with the call count only because somebody kept the two in step by hand.
DIRECTION_PASSES = 9

#: `:70` — `DOES_ALL|FINAL_PROCESSING|KEEP_PREVIEW|PARALLELIZE_STACKS`. An **instance**
#: field in ij1 because `showDialog:111` ORs `SNAPSHOT` into it for a 32-bit image that is
#: being subtracted from; the three other paths keep this number.
SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.FINAL_PROCESSING
               | plugin_filter.KEEP_PREVIEW | plugin_filter.PARALLELIZE_STACKS)

#: `:746` — `(v1+v2+v3)*0.33333333f`, eight threes. **And eight threes *is* a third**, bit for
#: bit: `np.float32(0.33333333)` and `np.float32(1)/np.float32(3)` are the same `0x3EAAAAAB`,
#: because the decimal sits well inside that float32's rounding interval. So this literal is
#: the one number in the class that is not a decision, and
#: `tests/test_background_subtracter.py::test_the_mean_literal_is_eight_threes_and_is_a_third`
#: is what says so rather than a reader's arithmetic.
#:
#: `gaussian_blur.BLUR_MORE_SCALE` is the same shape of literal with the same finding — eight
#: ones is a ninth — so two independently typed truncations in two ij1 classes both land on
#: the reciprocal, and the reason is the same: eight significant decimal digits is more than a
#: float32's 7.2, so the shortest-round-trip spelling of the exact quotient is shorter than
#: what either author typed. Kept as ij1's literal and not as a division, because the day a
#: kernel is typed with **seven** digits that stops being true.
#:
#: **The accumulation order beside it *is* a decision.** `(v1+v2+v3)` associates left to
#: right in Java, so the sum is `(v1+v2)+v3` with two float32 roundings in that order, and
#: `MUTANTS_WORTH["the_mean_sums_right_to_left"]` counts what the other association moves.
MEAN_THIRD = np.float32(0.33333333)

#: `:96-101`, the six labels in the order `dialogItemChanged` reads them back. *Separate
#: colors* is offered only for an RGB image (`:98`), which is why the listener's read of it is
#: behind the same test (`:129`).
RADIUS_LABEL = "Rolling ball radius:"
LIGHT_LABEL = "Light background"
SEPARATE_LABEL = "Separate colors"
CREATE_LABEL = "Create background (don't subtract)"
PARABOLOID_LABEL = "Sliding paraboloid"
DISABLE_SMOOTHING_LABEL = "Disable smoothing"

#: `:96` — `gd.addNumericField("Rolling ball radius:", radius, 1, 6, "pixels")`, the
#: five-argument overload. One decimal, six columns (four on Windows, ADR 0001) and a units
#: label whose leading space is ij1's.
RADIUS_DIGITS, RADIUS_COLUMNS, RADIUS_UNITS = 1, 6, "pixels"

#: `:105` — the help URL, `IJ.URL2 + "/docs/menus/process.html#background"`.
HELP_PATH = "/docs/menus/process.html#background"


def static_light_background() -> bool:
    """`:50` — `private static boolean staticLightBackground = Prefs.get("bs.background", true)`.

    **A static field initialiser that reads a preference**, which makes the checkbox's opening
    state a fact about the machine rather than about ij1. `prefs.BS_BACKGROUND` is the key and
    [#328](https://github.com/aseeber/PyFiji/issues/328) is the ticket that pinned it,
    including the half nobody expects: `RankFilters.java:35` reads the same name into its own
    field and **never writes it**, so `Process ▸ Filters ▸ Top Hat...` opens with whatever
    *this* row last agreed to and cannot change it back.

    **This is a function where the other five statics are module constants, and the asymmetry
    is `prefs.load`'s.** ij1 reads the key when the class loads; PyFiji's `executer` imports
    every command module to build the menu, and `prefs.load` refuses to arrive after a
    preference has been served from its default (`prefs.PrefsLoadedTooLate`, ADR 0017). So the
    read is deferred to the first ask, which is `BackgroundSubtracter.__init__` — the same
    place `rank_filters.RankFilters.__init__` puts its read of the same key, and for the same
    reason.
    """
    global _STATIC_LIGHT_BACKGROUND
    if _STATIC_LIGHT_BACKGROUND is None:
        _STATIC_LIGHT_BACKGROUND = bool(prefs.get(prefs.BS_BACKGROUND))
    return _STATIC_LIGHT_BACKGROUND


def _set_static_light_background(value: bool) -> None:
    """`:114`'s `staticLightBackground = lightBackground`, as a function because the field
    behind it is lazy. `rotator._set_angle`'s shape."""
    global _STATIC_LIGHT_BACKGROUND
    _STATIC_LIGHT_BACKGROUND = bool(value)


def _quiet():
    """numpy's warnings off for arithmetic ij1 does unguarded.

    Three of this class's expressions overflow or produce a NaN on the `f32` specimen and ij1
    checks for neither: `Float.POSITIVE_INFINITY - Float.POSITIVE_INFINITY` is a NaN in Java
    exactly as it is here, and a `float` product of two large numbers is an infinity in both.
    The answers agree cell for cell; the only difference is that numpy says so out loud.
    Suppressed rather than special-cased, which is `float_processor.java_float`'s ruling on
    the same `RuntimeWarning`.
    """
    return np.errstate(over="ignore", invalid="ignore")


def _idiv(numerator: int, denominator: int) -> int:
    """Java's `/` on two `int`s, which **truncates toward zero** where Python's `//` floors.

    Two statements in this class divide a possibly-negative numerator and both change the
    answer if `//` is used instead:

        :703   int smallIndex = (i - shrinkFactor/2)/shrinkFactor;
        :814   xtrim = (int)(arcTrimPer*smallballradius)/100;

    The first is the one that moves pixels. For `shrinkFactor == 4` and `i == 0` the numerator
    is `-2`, and Java's answer is `0` where Python's is `-1` — so a floored transcription
    reads `sPixels[-1]`, which in Python is the **last** element of the row rather than an
    exception, and the first two columns of every enlarged background come from the wrong end
    of the small image. `docs/wayfinder/background-subtracter-rows.md` counts what that moves.
    """
    return -((-numerator) // denominator) if numerator < 0 else numerator // denominator


class RollingBall:
    """`class RollingBall`, BackgroundSubtracter.java:773-829 — **package-private, and it is
    the class that decides whether the image is shrunk at all.**

        if (radius<=10)       { shrinkFactor = 1; arcTrimPer = 24; }
        else if (radius<=30)  { shrinkFactor = 2; arcTrimPer = 24; }
        else if (radius<=100) { shrinkFactor = 4; arcTrimPer = 32; }
        else                  { shrinkFactor = 8; arcTrimPer = 40; }

    **Four rungs and the boundaries are `<=`**, so radius 10 shrinks by 1 and radius 10.0001
    shrinks by 2 — a step change in the answer between two radii a slider cannot tell apart.
    The default is 50, which is the third rung.

    `buildRollingBall` then divides the radius by the shrink factor, **floors it at 1**
    (`:811-812`), trims a percentage off each end of the patch and rounds:

        smallballradius = ballradius/shrinkFactor;   if (<1) = 1;
        rsquare  = smallballradius*smallballradius;
        xtrim    = (int)(arcTrimPer*smallballradius)/100;
        halfWidth= (int)Math.round(smallballradius - xtrim);
        width    = 2*halfWidth+1;
        data[p]  = temp>0. ? (float)Math.sqrt(temp) : 0f;

    Three things a reading gets wrong:

    * **`this.shrinkFactor = shrinkFactor;` at `:809` assigns the field to itself.** It is
      inside `buildRollingBall`, where `shrinkFactor` is not a parameter, so the name resolves
      to the field and the statement is a no-op. Transcribed as the comment it is.
    * **`(int)(arcTrimPer*smallballradius)/100` truncates twice**, once to an `int` before the
      division and once by the division — so at radius 50 it is `(int)(32*12.5)/100` =
      `400/100` = 4 and not `int(32*12.5/100) = 4`; the two agree here and disagree wherever
      the product's fraction matters.
    * **The patch floor is `0f` and not `-Float.MAX_VALUE`**, and ij1's own comment at `:825`
      says the better value gives different results than earlier versions. So the corners of
      the square patch are flat zero, which makes the ball a ball only inside its inscribed
      circle.

    `data` is kept as a `(width, width)` `float32` array rather than the flat `float[]`,
    because every reader of it is a 2-D window.
    """

    def __init__(self, radius: float):
        if radius <= 10:                                     # :781-783
            self.shrink_factor, arc_trim_per = 1, 24
        elif radius <= 30:                                   # :784-786
            self.shrink_factor, arc_trim_per = 2, 24
        elif radius <= 100:                                  # :787-789
            self.shrink_factor, arc_trim_per = 4, 32
        else:                                                # :790-793
            self.shrink_factor, arc_trim_per = 8, 40
        self.build_rolling_ball(radius, arc_trim_per)        # :794

    def build_rolling_ball(self, ballradius: float, arc_trim_per: int) -> None:
        """`buildRollingBall(double, int)`, :802-827."""
        # `:809` — `this.shrinkFactor = shrinkFactor;`, the field assigned to itself.
        smallballradius = ballradius / self.shrink_factor    # :810
        if smallballradius < 1:                              # :811-812
            smallballradius = 1.0
        rsquare = smallballradius * smallballradius          # :813
        xtrim = _idiv(_jint(arc_trim_per * smallballradius), 100)                # :814
        half_width = _round_half_up(smallballradius - xtrim)                     # :815
        self.width = 2 * half_width + 1                      # :816
        x = np.arange(self.width, dtype=np.int64) - half_width                   # :821-822
        temp = rsquare - (x * x)[None, :] - (x * x)[:, None]                     # :823
        self.data = java_float(np.where(temp > 0.0, np.sqrt(np.maximum(temp, 0.0)), 0.0))


def _round_half_up(value: float) -> int:
    """`(int)Math.round(double)`, which is `(int)floor(x + 0.5)` and **not** Python's
    banker's rounding.

    `:815`'s operand is positive on every reachable radius, so the two differ on exact halves
    alone — and `smallballradius - xtrim` is `12.5 - 4` at the **default** radius 50, which is
    exactly such a half. Python's `round(8.5)` is 8; Java's `Math.round(8.5)` is 9, so the
    ball is 19 pixels wide rather than 17 and every default click depends on it.

    `NaN` is `0` and not an exception, which is `Math.round`'s own contract and is reachable:
    `rolling=abc` gives `dialogItemChanged` a NaN radius, the veto at `:126` cannot stop the
    field being written, and `RollingBall(NaN)` takes the last rung and builds a 1x1 patch.
    """
    if math.isnan(value):                                    # Math.round(NaN) == 0
        return 0
    if math.isinf(value):
        # `Math.round` saturates the `long`, and `(int)` then keeps its low 32 bits.
        return -1 if value > 0 else 0
    return ((int(math.floor(value + 0.5)) + 2 ** 31) % 2 ** 32) - 2 ** 31


# --------------------------------------------------------------- the common 3x3 filter
def filter3(pixels: np.ndarray, length: int, pixel0: int, inc: int, filter_type: int):
    """`filter3(float[], int, int, int, int)`, :731-749 — one line, and **the reads run ahead
    of the writes.**

        float v3 = pixels[pixel0];  float v2 = v3;  float v1;
        for (int i=0, p=pixel0; i<length; i++,p+=inc) {
            v1 = v2;  v2 = v3;
            if (i<length-1) v3 = pixels[p+inc];
            if (type == MAXIMUM) {
                float max = v1 > v3 ? v1 : v3;
                if (v2 > max) max = v2;
                shiftBy += max - v2;
                pixels[p] = max;
            } else
                pixels[p] = (v1+v2+v3)*0.33333333f;
        }

    The only element read after the loop has written anything is `pixels[p+inc]`, which is
    one **ahead** of the element being written — so no write is ever read back and this is a
    pure three-tap filter over the untouched line. That is what makes it vectorisable at all;
    an in-place filter whose window trailed would not be.

    **Both ends duplicate rather than reflecting or zero-padding**: `v2` and `v3` are
    initialised to `pixels[pixel0]` so the first output is `f(a0, a0, a1)`, and `v3` stops
    being refreshed at `i == length-1` so the last is `f(a[n-2], a[n-1], a[n-1])`.

    **`shiftBy` is only accumulated on the `MAXIMUM` arm**, so `filter3x3(fp, MEAN)` returns
    a `0.0` that `:290`'s caller discards — the `MEAN` pass has no shift to correct for
    because a mean of a neighbourhood is not biased upward the way a maximum is.

    Returns the `double` shift; mutates `pixels` in place, as ij1 does.
    """
    # `filter3x3` holds the one `_quiet()` for all of its lines; the overflow and
    # `inf - inf` arithmetic below is unguarded in ij1 exactly as it is here.
    line = pixels[pixel0:pixel0 + length * inc:inc]
    # One padded copy of the line: `v1`, `v2`, `v3` are its three shifted views, the first
    # and last element repeated (:737 with :733-734's priming, :739's `if (i<length-1)`).
    padded = np.empty(length + 2, dtype=np.float32)
    padded[1:-1] = line
    padded[0] = padded[1]
    padded[-1] = padded[-2]
    v1 = padded[:-2]
    v2 = padded[1:-1]
    v3 = padded[2:]
    if filter_type == MAXIMUM:                               # :740
        largest = np.where(v1 > v3, v1, v3)                  # :741
        largest = np.where(v2 > largest, v2, largest)        # :742
        line[:] = largest                                    # :744
        # `shiftBy += max - v2` in **`double`**, left to right along the line.
        # `np.add.accumulate` is that sequential order exactly; `np.sum` is pairwise
        # and is a different number.
        return float(np.add.accumulate(largest - v2, dtype=np.float64)[-1])      # :743
    line[:] = (v1 + v2 + v3) * MEAN_THIRD                    # :746
    return 0.0


def filter3x3(pixels: np.ndarray, width: int, height: int, filter_type: int) -> float:
    """`filter3x3(FloatProcessor, int)`, :718-728 — rows, then columns, then a `double` mean.

        for (int y=0; y<height; y++) shiftBy += filter3(pixels, width,  y*width, 1, type);
        for (int x=0; x<width;  x++) shiftBy += filter3(pixels, height, x, width, type);
        return shiftBy/width/height;

    **Separable, and the column pass reads the row pass's output** — so this is a 3x3 filter
    only in the sense that two 1-D passes compose into one, and for `MAXIMUM` that composition
    *is* the 3x3 maximum while for `MEAN` it is a 3x3 **tent** (weights 1/9, 2/9 … via
    `0.33333333` twice) and not a box.

    The returned shift is therefore the sum over `width + height` lines of a per-line total,
    divided twice. `:288` casts it to `float` on the way into `shiftBy`; that cast is the
    caller's.
    """
    shift_by = 0.0
    with _quiet():
        if filter_type == MEAN and pixels.dtype == np.float32 and width * height >= FLOAT_STRIP_CELLS:
            # Batch the independent lines, keeping filter3's (v1 + v2) + v3
            # order and duplicating the end pixels on both axes. Match the
            # scratch strides to the pass so column batches stay contiguous.
            grid = pixels.reshape(height, width)
            buf = np.empty(max(width, height, FLOAT_STRIP_CELLS), dtype=np.float32)
            for lines, order in ((grid, "C"), (grid.T, "F")):
                batch = buf.size // lines.shape[1]
                for first in range(0, len(lines), batch):
                    src = lines[first:first + batch]
                    dst = buf[:src.size].reshape(src.shape, order=order)
                    np.add(src[:, 0], src[:, 0], out=dst[:, 0])
                    np.add(src[:, :-1], src[:, 1:], out=dst[:, 1:])
                    dst[:, :-1] += src[:, 1:]
                    dst[:, -1] += src[:, -1]
                    np.multiply(dst, MEAN_THIRD, out=src)
            return 0.0
        for y in range(height):                              # :723-724
            shift_by += filter3(pixels, width, y * width, 1, filter_type)
        for x in range(width):                               # :725-726
            shift_by += filter3(pixels, height, x, width, filter_type)
    return shift_by / width / height                         # :727


# --------------------------------------------------------------- the sliding paraboloid
def line_slide_parabola(pixels: np.ndarray, start: int, inc: int, length: int,
                        coeff2, cache: np.ndarray, next_point: np.ndarray,
                        corrected_edges):
    """`lineSlideParabola(...)`, :403-480 — **the one method here that cannot be vectorised.**

    A parabola of fixed curvature is slid up against the line from below; the points it
    touches stay, and everything between two touchings is replaced by the parabola. Which
    point it touches second depends on which it touched first, so the loop is a chain and not
    a map.

    Three decisions the source states and a reader would not guess:

    * **`curvatureTest = 1.999f*coeff2`, not `2f`** (`:410`), with ij1's own reason in the
      comment: *"not 2: numeric scatter of 2nd derivative"*. The pre-pass at `:413-423` keeps
      only points whose local second difference is small enough for the parabola to reach, and
      a point exactly at the parabola's curvature is kept by the 0.05% slack.
    * **The search limit is recalculated three iterations *after* the slope improves**
      (`recalculateLimitNow = -3` at `:441`, tested `== 0` at `:443`), because
      `Math.sqrt` is dearer than a few extra comparisons. It is a speed decision that changes
      no answer — and `docs/wayfinder/background-subtracter-rows.md` counts what deleting it
      moves, which is zero.
    * **`nextPoint` is a linked list in an `int[]`** (`:418-425`): `nextPoint[i]` is the next
      candidate after `i`, `nextPoint[length-1]` is `Integer.MAX_VALUE`, and that sentinel is
      what stops `:435`'s loop rather than a bound.

    The edge estimate at `:458-478` runs only when `correctedEdges` is non-null, which is
    `correctCorners`' eight calls and nothing else. It fits a line through the two outermost
    touched points and lets a 6th-order polynomial dip below it (`:467-473`) so that vignetting
    is not mistaken for a corner particle — ij1's `1/4 of the image` assumption is the two
    tests at `:459-460`.

    `pixels`, `cache` and `next_point` are flat arrays indexed exactly as ij1 indexes them, so
    `inc` may be negative — `correctCorners` passes `1-width` and `-1-width`. Every scalar is
    a `np.float32`, because the slope comparison at `:438` is a `float` comparison and a
    `double` one picks a different second point.
    """
    coeff2 = np.float32(coeff2)
    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and pixels.ndim == 1
        and pixels.dtype == np.float32
        and pixels.flags.c_contiguous
        and length >= 1
    ):
        want_edges = corrected_edges is not None
        edges = _fijera_accel.line_slide_parabola(
            pixels, int(start), int(inc), int(length),
            float(coeff2), float(np.float32(CURVATURE_SLACK)),
            int(SEARCH_LIMIT_DELAY), want_edges,
        )
        if want_edges:
            corrected_edges[0] = np.float32(edges[0])
            corrected_edges[1] = np.float32(edges[1])
        return corrected_edges
    first_corner = length - 1                                # :406
    last_corner = 0                                          # :407
    curvature_test = CURVATURE_SLACK * coeff2                # :410

    # `:413-423` over the whole line at once. The points are read (:414) and cached (:415);
    # `:416`'s running minimum skips a NaN, which is what `np.fmin` does; and `:417-419`'s
    # test is the same float32 second difference on every interior point, each one linking
    # `lastpoint` to `i-1` (:418-419), with `lastpoint` starting at 0 and `:424` closing the
    # chain at `length-1`.
    along_line = start + inc * np.arange(length)
    line_values = pixels[along_line].astype(np.float32, copy=False)
    cache[:length] = line_values                             # :415
    with np.errstate(all="ignore"):
        min_value = np.fmin.reduce(line_values, initial=np.float32(FLOAT_MAX))   # :416
        middle = line_values[1:-1]
        kept = np.flatnonzero(((middle + middle) - line_values[:-2]) - line_values[2:]
                              < curvature_test) + 1          # :417-419
    chain = np.concatenate(([0], kept, [length - 1]))        # :405, :424
    next_point[chain[:-1]] = chain[1:]                       # :418, :424
    next_point[length - 1] = _INT_MAX                        # :425
    next_list = next_point[:length].tolist()
    cache_list = list(line_values)                           # np.float32 scalars

    i1 = 0                                                   # :427
    while i1 < length - 1:                                   # :428
        v1 = cache_list[i1]                                  # :429
        min_slope = np.float32(FLOAT_MAX)                    # :430
        i2 = 0                                               # :431
        search_to = length                                   # :432
        recalculate_limit_now = 0                            # :433
        j = next_list[i1]                                    # :435
        while j < search_to:
            v2 = cache_list[j]                               # :436
            slope = (v2 - v1) / (j - i1) + coeff2 * (j - i1)                     # :437
            if slope < min_slope:                            # :438
                min_slope = slope                            # :439
                i2 = j                                       # :440
                recalculate_limit_now = SEARCH_LIMIT_DELAY   # :441
            if recalculate_limit_now == 0:                   # :443
                b = float(np.float32(0.5) * min_slope / coeff2)                  # :444
                # `i1+(int)(b+Math.sqrt(…)+1)`, and ij1's own comment at `:445` is
                # *"(numeric overflow may make this negative)"* — so the `int` add wraps and
                # `:446`'s `maxSearch > 0` is the guard that catches it. Python's `int` does
                # not wrap, so the wrap is spelled: `_java_int_add`.
                max_search = _java_int_add(i1, _jint(
                    b + _jsqrt(b * b + float((v1 - min_value) / coeff2)) + 1))   # :445
                if max_search < search_to and max_search > 0:                    # :446
                    search_to = max_search
            j = next_list[j]
            recalculate_limit_now += 1
        if i2 <= i1:
            # Not ij1's, and not a divergence either: `i2` keeps its `0` initialiser only
            # when **every** candidate slope compared false, which needs `cache[i1]` to be
            # NaN — and `:454`'s `i1 = i2` then puts the loop back where it started. ij1
            # spins here forever. A hang is the one failure a reference cannot record, so
            # this says so instead; no specimen reaches it, and
            # `docs/wayfinder/background-subtracter-rows.md` is where that is argued.
            raise RuntimeError(
                "BackgroundSubtracter.lineSlideParabola:428-455 cannot advance from point "
                f"{i1} of {length}: every candidate slope was NaN, which ij1 answers with "
                "an infinite loop")
        if i1 == 0:                                          # :449
            first_corner = i2
        if i2 == length - 1:                                 # :450
            last_corner = i1
        if i2 - i1 > 4:                                      # :452-453, the long fills at once
            offsets = np.arange(1, i2 - i1, dtype=np.float32)
            pixels[along_line[i1 + 1:i2]] = v1 + offsets * (min_slope - offsets * coeff2)
        else:
            p = start + (i1 + 1) * inc                       # :452
            for j2 in range(i1 + 1, i2):                     # :452-453
                pixels[p] = v1 + (j2 - i1) * (min_slope - (j2 - i1) * coeff2)
                p += inc
        i1 = i2                                              # :454

    if corrected_edges is not None:                          # :458
        if 4 * first_corner >= length:                       # :459
            first_corner = 0
        if 4 * (length - 1 - last_corner) >= length:         # :460
            last_corner = length - 1
        v1 = np.float32(cache[first_corner])                 # :461
        v2 = np.float32(cache[last_corner])                  # :462
        # `(v2-v1)/(lastCorner-firstCorner)` — a **float division by an int**, and the two
        # corners are equal whenever the line was flat enough that the parabola touched only
        # its ends. Java then divides by zero in `float`, which is an infinity and not an
        # exception; the polynomial below carries it and the corner comes back non-finite.
        # Reproduced rather than guarded: `np.errstate` is what keeps numpy quiet about it.
        with np.errstate(divide="ignore", invalid="ignore"):
            slope = (v2 - v1) / (last_corner - first_corner)                     # :463
            value0 = v1 - slope * first_corner                                   # :464
            coeff6 = np.float32(0.0)                                             # :465
            mid = np.float32(0.5) * (last_corner + first_corner)                 # :466
            for i in range((length + 2) // 3, (2 * length) // 3 + 1):            # :467
                dx = (i - mid) * np.float32(2.0) / (last_corner - first_corner)  # :468
                poly6 = dx * dx * dx * dx * dx * dx - np.float32(1.0)            # :469
                if np.float32(cache[i]) < value0 + slope * i + coeff6 * poly6:   # :470
                    coeff6 = -(value0 + slope * i - np.float32(cache[i])) / poly6  # :471
            dx = (first_corner - mid) * np.float32(2.0) / (last_corner - first_corner)
            corrected_edges[0] = (value0 + coeff6 * (dx * dx * dx * dx * dx * dx
                                                     - np.float32(1.0))
                                  + coeff2 * first_corner * first_corner)        # :475
            dx = (last_corner - mid) * np.float32(2.0) / (last_corner - first_corner)
            corrected_edges[1] = (value0 + (length - 1) * slope
                                  + coeff6 * (dx * dx * dx * dx * dx * dx - np.float32(1.0))
                                  + coeff2 * (length - 1 - last_corner)
                                  * (length - 1 - last_corner))                  # :477
    return corrected_edges


#: `Integer.MAX_VALUE`, `nextPoint`'s stop sentinel at `:425`.
_INT_MAX = 2 ** 31 - 1


def _jint(value: float) -> int:
    """A Java `(int)` cast of a `double`, as a Python `int`. `float_processor.java_int`'s
    scalar door — NaN is 0, `±Infinity` saturates, and the truncation is toward zero."""
    v = float(value)
    if v != v:
        return 0
    if v >= 2147483647.0:
        return 2147483647
    if v <= -2147483648.0:
        return -2147483648
    return int(v)


def _jsqrt(value: float) -> float:
    """`Math.sqrt(double)`, which answers **NaN** for a negative argument where Python raises.

    Reachable here: `(v1 - minValue)/coeff2` is non-negative on any line whose minimum was
    actually found, and is a large negative number on a line whose every point is NaN —
    `minValue` then keeps its `Float.MAX_VALUE` start, because `v < minValue` is false for a
    NaN. `(int)NaN` is 0, which `_jint` is.
    """
    if value != value or value < 0.0:
        return float("nan")
    return math.sqrt(value)


def _java_int_add(left: int, right: int) -> int:
    """`int + int` with Java's two's-complement wraparound, which Python's `+` has not."""
    return ((left + right + 2 ** 31) % 2 ** 32) - 2 ** 31


def filter_1d(pixels: np.ndarray, width: int, height: int, direction: int, coeff2,
              cache: np.ndarray, next_point: np.ndarray) -> None:
    """`filter1D(FloatProcessor, int, float, float[], int[])`, :320-382 — **the geometry, and
    it is six different line families out of one switch.**

        X_DIRECTION   nLines=height  lineInc=width  pointInc=1        length=width
        Y_DIRECTION   nLines=width   lineInc=1      pointInc=width    length=height
        DIAGONAL_1A   nLines=width-2 lineInc=1      pointInc=width+1  length=min(h, w-i)
        DIAGONAL_1B   startLine=1 nLines=height-2 lineInc=width  pointInc=width+1
                                                                     length=min(w, h-i)
        DIAGONAL_2A   startLine=2 nLines=width   lineInc=1      pointInc=width-1
                                                                     length=min(h, i+1)
        DIAGONAL_2B   nLines=height-2 lineInc=width pointInc=width-1  length=min(w, h-i)
                      and `startPixel += width-1`

    **Three of the six do not start at line 0 and two of them stop short of the last**, with
    ij1's own reason at `:343`: *"the algorithm makes no sense for lines shorter than 3
    pixels"*. So the three shortest diagonals in each corner are never processed at all, and
    the background there is whatever the x and y passes left — which is why the corners need
    `correctCorners` and the edges do not.

    **`DIAGONAL_2A`'s `startLine = 2` and `DIAGONAL_2B`'s `startLine = 0` are asymmetric**
    (`:354` against `:360`), where `1A`/`1B` are `0` and `1`. `2B` then compensates by adding
    `width-1` to every start pixel (`:372`), so it walks the anti-diagonals from the right
    edge; `2A` walks them from the top edge and needs two lines of head start because a
    length of `i+1` is below three until `i` is 2.

    `pass` is incremented once per call (`:381`) and is the progress bar's numerator; there is
    no progress bar here, so the counter lives on the plugin object and `show_progress` reads
    it.
    """
    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and pixels.ndim == 1
        and pixels.dtype == np.float32
        and pixels.flags.c_contiguous
        and direction in (X_DIRECTION, Y_DIRECTION, DIAGONAL_1A, DIAGONAL_1B,
                          DIAGONAL_2A, DIAGONAL_2B)
    ):
        _fijera_accel.filter1d_parabola(
            pixels, int(width), int(height), int(direction),
            float(np.float32(coeff2)), float(np.float32(CURVATURE_SLACK)),
            int(SEARCH_LIMIT_DELAY),
        )
        return
    start_line = 0                                           # :324
    n_lines = 0                                              # :325
    line_inc = 0                                             # :326
    point_inc = 0                                            # :327
    length = 0                                               # :328
    if direction == X_DIRECTION:                             # :330-335
        n_lines, line_inc, point_inc, length = height, width, 1, width
    elif direction == Y_DIRECTION:                           # :336-341
        n_lines, line_inc, point_inc, length = width, 1, width, height
    elif direction == DIAGONAL_1A:                           # :342-346
        n_lines, line_inc, point_inc = width - 2, 1, width + 1
    elif direction == DIAGONAL_1B:                           # :347-352
        start_line, n_lines, line_inc, point_inc = 1, height - 2, width, width + 1
    elif direction == DIAGONAL_2A:                           # :353-358
        start_line, n_lines, line_inc, point_inc = 2, width, 1, width - 1
    elif direction == DIAGONAL_2B:                           # :359-364
        start_line, n_lines, line_inc, point_inc = 0, height - 2, width, width - 1

    starts = []
    lengths = []
    for i in range(start_line, n_lines):                     # :366
        start_pixel = i * line_inc                           # :371
        if direction == DIAGONAL_2B:                         # :372
            start_pixel += width - 1
        if direction == DIAGONAL_1A:                         # :374
            length = min(height, width - i)
        elif direction == DIAGONAL_1B:                       # :375
            length = min(width, height - i)
        elif direction == DIAGONAL_2A:                       # :376
            length = min(height, i + 1)
        elif direction == DIAGONAL_2B:                       # :377
            length = min(width, height - i)
        starts.append(start_pixel)
        lengths.append(length)

    # The lines of one pass share no pixel, so ij1's sequential `:379` calls can be answered
    # together. The chain of `lineSlideParabola:428-455` stays a chain, walked below in
    # ij1's order over Python floats that are exactly the `float` values; what is lifted out
    # of it is the arithmetic that does not depend on the chain — the second differences
    # (`:418`), the slope of every pair (`:437`), the `(v1-minValue)/coeff2` term (`:445`)
    # and the parabola fill (`:452-453`) — each one the same float32 operation, in the same
    # order, on the whole pass at once. A pass the table cannot hold, or one that meets a
    # non-finite value or a line whose every slope fails `:438` (ij1 spins there; the loop
    # below raises), is handed unchanged to `line_slide_parabola` from the first line not yet
    # written. `cache` and `next_point` are scratch that every call refills before reading,
    # and the batch does not touch them.
    done = 0
    n_total = len(starts)
    max_length = max(lengths) if lengths else 0
    coeff2_32 = np.float32(coeff2)
    coeff2_py = float(coeff2_32)
    if (n_total and min(lengths) >= 3 and max_length <= BATCH_MAX_LENGTH
            and pixels.ndim == 1 and coeff2_py != 0.0):
        curvature_test = CURVATURE_SLACK * coeff2_32         # :410
        search_delay = SEARCH_LIMIT_DELAY                    # :441
        half = np.float32(0.5)
        step = max(1, BATCH_MAX_CELLS // (max_length * max_length))
        columns = np.arange(max_length)
        gap = columns.astype(np.float32)[None, :] - columns.astype(np.float32)[:, None]
        curve_gap = coeff2_32 * gap                          # :437's `coeff2*(j-i1)`
        with np.errstate(all="ignore"):
            while done < n_total:
                stop_line = min(n_total, done + step)
                n_batch = stop_line - done
                lens = np.array(lengths[done:stop_line])
                # Positions past a line's end repeat its last pixel, so the minimum and the
                # finiteness test below see nothing that is not on the line.
                index = (np.array(starts[done:stop_line])[:, None]
                         + point_inc * np.minimum(columns[None, :], (lens - 1)[:, None]))
                gathered = pixels[index].astype(np.float32, copy=False)
                if not np.isfinite(gathered).all():
                    break
                min_value = gathered.min(axis=1)             # :416
                middle = gathered[:, 1:-1]
                chain_mask = np.zeros(gathered.shape, dtype=bool)
                chain_mask[:, 1:-1] = ((((middle + middle) - gathered[:, :-2])
                                        - gathered[:, 2:] < curvature_test)
                                       & (columns[None, 1:-1] < (lens - 1)[:, None]))  # :418
                chain_mask[:, 0] = True                      # :405
                chain_mask[np.arange(n_batch), lens - 1] = True  # :424
                counts = chain_mask.sum(axis=1).tolist()
                chain_columns = np.nonzero(chain_mask)[1].tolist()
                slopes = gathered[:, None, :] - gathered[:, :, None]                 # :437
                slopes /= gap
                slopes += curve_gap
                limit_terms = ((gathered - min_value[:, None]) / coeff2_32).tolist()  # :445
                fill_line = []
                fill_i1 = []
                fill_i2 = []
                fill_slope = []
                stuck = False
                offset = 0
                for line in range(n_batch):
                    chain = chain_columns[offset:offset + counts[line]]
                    offset += counts[line]
                    line_slopes = slopes[line]
                    line_terms = limit_terms[line]
                    length = lengths[done + line]
                    i1 = 0                                   # :427
                    at = 0
                    while i1 < length - 1:                   # :428
                        row = line_slopes[i1].tolist()
                        min_slope = FLOAT_MAX                # :430
                        i2 = 0                               # :431
                        search_to = length                   # :432
                        recalculate_limit_now = 0            # :433
                        for j in chain[at + 1:]:             # :435
                            if j >= search_to:
                                break
                            slope = row[j]                   # :437
                            if slope < min_slope:            # :438
                                min_slope = slope            # :439
                                i2 = j                       # :440
                                recalculate_limit_now = search_delay  # :441
                            if recalculate_limit_now == 0:   # :443
                                # `:444` — `0.5f*minSlope` is exact in float32 unless the
                                # slope is a tiny subnormal-range number; the quotient is
                                # then one float32 rounding of the exact double one.
                                if 0.0 < min_slope < 1e-37 or -1e-37 < min_slope < 0.0:
                                    b = float(half * np.float32(min_slope) / coeff2_32)
                                else:
                                    b = float(np.float32(0.5 * min_slope / coeff2_py))
                                # `:445` — `_jsqrt`, `_jint` and `_java_int_add` spelled
                                # out, as this runs once per slope improvement.
                                root = b * b + line_terms[i1]
                                root = b + (math.sqrt(root) if root >= 0.0
                                            else float("nan")) + 1
                                if root != root:
                                    max_search = i1
                                elif root >= 2147483647.0:
                                    max_search = ((i1 + 2147483647 + 2 ** 31) % 2 ** 32) - 2 ** 31
                                elif root <= -2147483648.0:
                                    max_search = ((i1 - 2147483648 + 2 ** 31) % 2 ** 32) - 2 ** 31
                                else:
                                    max_search = i1 + int(root)
                                if max_search < search_to and max_search > 0:         # :446
                                    search_to = max_search
                            recalculate_limit_now += 1
                        if i2 <= i1:
                            stuck = True
                            break
                        if i2 - i1 > 1:                      # :452
                            fill_line.append(line)
                            fill_i1.append(i1)
                            fill_i2.append(i2)
                            fill_slope.append(min_slope)
                        at = chain.index(i2, at + 1)
                        i1 = i2                              # :454
                    if stuck:
                        break
                if stuck:
                    break
                if fill_line:                                # :452-453
                    first = np.array(fill_i1)
                    interior = np.array(fill_i2) - first - 1
                    segment = np.repeat(np.arange(len(first)), interior)
                    along = (np.arange(int(interior.sum()))
                             - (np.cumsum(interior) - interior)[segment] + 1)
                    line_of = np.array(fill_line)[segment]
                    along_f = along.astype(np.float32)
                    pixels[index[line_of, first[segment] + along]] = (
                        gathered[line_of, first[segment]]
                        + along_f * (np.array(fill_slope, dtype=np.float32)[segment]
                                     - along_f * coeff2_32))
                done = stop_line
    elif (n_total and min(lengths) >= 3 and max_length > BATCH_MAX_LENGTH
            and pixels.ndim == 1 and coeff2_py != 0.0):
        # Chunked/banded line batching for > 128 px lines (e.g. 512..2048+): keeps
        # per-batch memory bounded by `BATCH_MAX_CELLS` via a sliding band of width
        # `BATCH_MAX_LENGTH` (`128`), falling back to a sparse tail scan only when the
        # parabolic search bound extends beyond the band.
        curvature_test = CURVATURE_SLACK * coeff2_32         # :410
        half = np.float32(0.5)
        band_w = BATCH_MAX_LENGTH
        d_arr = np.arange(1, band_w, dtype=np.float32)
        curve_d = coeff2_32 * d_arr
        step = max(1, BATCH_MAX_CELLS // (max_length * band_w))
        columns = np.arange(max_length)
        with np.errstate(all="ignore"):
            while done < n_total:
                stop_line = min(n_total, done + step)
                n_batch = stop_line - done
                lens = np.array(lengths[done:stop_line])
                index = (np.array(starts[done:stop_line])[:, None]
                         + point_inc * np.minimum(columns[None, :], (lens - 1)[:, None]))
                gathered = pixels[index].astype(np.float32, copy=False)
                if not np.isfinite(gathered).all():
                    break
                min_value = gathered.min(axis=1)             # :416
                middle = gathered[:, 1:-1]
                chain_mask = np.zeros(gathered.shape, dtype=bool)
                chain_mask[:, 1:-1] = ((((middle + middle) - gathered[:, :-2])
                                        - gathered[:, 2:] < curvature_test)
                                       & (columns[None, 1:-1] < (lens - 1)[:, None]))  # :418
                chain_mask[:, 0] = True                      # :405
                chain_mask[np.arange(n_batch), lens - 1] = True  # :424

                v2_masked = np.where(chain_mask, gathered, np.float32(np.inf))
                padded_v2 = np.pad(v2_masked, ((0, 0), (0, band_w - 1)),
                                   constant_values=np.float32(np.inf))
                win = np.lib.stride_tricks.sliding_window_view(padded_v2, band_w, axis=1)
                band_slopes = (win[:, :, 1:] - gathered[:, :, None]) / d_arr + curve_d  # :437
                best_k = np.argmin(band_slopes, axis=2)
                best_slope = np.take_along_axis(
                    band_slopes, best_k[:, :, None], axis=2)[:, :, 0]
                best_k_l = best_k.tolist()
                best_slope_l = best_slope.tolist()

                limit_terms = (gathered - min_value[:, None]) / coeff2_32  # :445
                b_arr = (half * best_slope / coeff2_32).astype(np.float64)
                disc = b_arr * b_arr + limit_terms
                root_arr = b_arr + np.sqrt(np.where(disc >= 0.0, disc, np.nan)) + 1.0
                within_band = (
                    (best_slope < FLOAT_MAX)
                    & ((columns[None, :] + band_w >= lens[:, None])
                       | ((root_arr > 0.0) & (root_arr < 2147483647.0)
                          & (root_arr <= band_w - 1)))
                ).tolist()
                limit_terms_l = limit_terms.tolist()

                fill_line = []
                fill_i1 = []
                fill_i2 = []
                fill_slope = []
                stuck = False
                for line in range(n_batch):
                    ln = lengths[done + line]
                    bk = best_k_l[line]
                    bs_row = best_slope_l[line]
                    wb = within_band[line]
                    i1 = 0                                   # :427
                    while i1 < ln - 1:                       # :428
                        min_slope = bs_row[i1]
                        i2 = i1 + 1 + bk[i1] if min_slope < FLOAT_MAX else 0
                        if not wb[i1]:
                            if min_slope < FLOAT_MAX:
                                if 0.0 < min_slope < 1e-37 or -1e-37 < min_slope < 0.0:
                                    b = float(half * np.float32(min_slope) / coeff2_32)
                                else:
                                    b = float(np.float32(0.5 * min_slope / coeff2_py))
                                root = b * b + limit_terms_l[line][i1]
                                root = b + (math.sqrt(root) if root >= 0.0
                                            else float("nan")) + 1
                                if root != root:
                                    max_search = i1
                                elif root >= 2147483647.0:
                                    max_search = ((i1 + 2147483647 + 2 ** 31) % 2 ** 32) - 2 ** 31
                                elif root <= -2147483648.0:
                                    max_search = ((i1 - 2147483648 + 2 ** 31) % 2 ** 32) - 2 ** 31
                                else:
                                    max_search = i1 + int(root)
                                search_to = min(ln, max_search) if max_search > 0 else ln
                            else:
                                search_to = ln
                            tail_start = i1 + band_w
                            if tail_start < search_to:
                                mask_t = chain_mask[line, tail_start:search_to]
                                if mask_t.any():
                                    tj = np.flatnonzero(mask_t) + tail_start
                                    df = (tj - i1).astype(np.float32)
                                    sl = ((gathered[line, tj] - gathered[line, i1]) / df
                                          + coeff2_32 * df)
                                    rel = int(np.argmin(sl))
                                    cand = float(sl[rel])
                                    if cand < min_slope:
                                        min_slope = cand
                                        i2 = int(tj[rel])
                        if i2 <= i1:
                            stuck = True
                            break
                        if i2 - i1 > 1:                      # :452
                            fill_line.append(line)
                            fill_i1.append(i1)
                            fill_i2.append(i2)
                            fill_slope.append(min_slope)
                        i1 = i2                              # :454
                    if stuck:
                        break
                if stuck:
                    break
                if fill_line:                                # :452-453
                    first = np.array(fill_i1)
                    interior = np.array(fill_i2) - first - 1
                    segment = np.repeat(np.arange(len(first)), interior)
                    along = (np.arange(int(interior.sum()))
                             - (np.cumsum(interior) - interior)[segment] + 1)
                    line_of = np.array(fill_line)[segment]
                    along_f = along.astype(np.float32)
                    pixels[index[line_of, first[segment] + along]] = (
                        gathered[line_of, first[segment]]
                        + along_f * (np.array(fill_slope, dtype=np.float32)[segment]
                                     - along_f * coeff2_32))
                done = stop_line
    for i in range(done, n_total):
        line_slide_parabola(pixels, starts[i], point_inc, lengths[i], coeff2,
                            cache, next_point, None)         # :379


def correct_corners(pixels: np.ndarray, width: int, height: int, coeff2,
                    cache: np.ndarray, next_point: np.ndarray) -> None:
    """`correctCorners(FloatProcessor, float, float[], int[])`, :486-519 — **eight lines and a
    division by three.**

    Each corner is reached by three lines — the two edges through it and the 45-degree
    diagonal from it — and each line's `correctedEdges` estimate is *added* into the same
    slot, so `corners[i]` holds a sum of three and `:514-517` compares the pixel against
    `corners[i]/3`. The mean is taken at the comparison and never stored.

    **The diagonal's curvature is doubled** (`:505`, `coeff2diag = 2 * coeff2`) because its
    step is `sqrt(2)` pixels — the same factor `slidingParaboloidFloatBackground:279` applies
    to its four diagonal passes, spelled twice in one class.

    **The corner is only ever lowered** (`:514-517` is `if (pixels[c] > corners[i]/3)`), so a
    corner that is already below the estimate is left alone and the correction can never
    invent brightness.

    `diagLength = Math.min(width, height)` (`:504`) is the whole diagonal and not the part of
    it inside the image, which for a non-square image means the short side decides.
    """
    corners = [np.float32(0.0)] * 4                          # :490
    edges = [np.float32(0.0), np.float32(0.0)]               # :491
    line_slide_parabola(pixels, 0, 1, width, coeff2, cache, next_point, edges)     # :492
    corners[0] = edges[0]                                    # :493
    corners[1] = edges[1]                                    # :494
    line_slide_parabola(pixels, (height - 1) * width, 1, width, coeff2,
                        cache, next_point, edges)            # :495
    corners[2] = edges[0]                                    # :496
    corners[3] = edges[1]                                    # :497
    line_slide_parabola(pixels, 0, width, height, coeff2, cache, next_point, edges)  # :498
    corners[0] += edges[0]                                   # :499
    corners[2] += edges[1]                                   # :500
    line_slide_parabola(pixels, width - 1, width, height, coeff2,
                        cache, next_point, edges)            # :501
    corners[1] += edges[0]                                   # :502
    corners[3] += edges[1]                                   # :503
    diag_length = min(width, height)                         # :504
    coeff2diag = np.float32(2) * np.float32(coeff2)          # :505
    line_slide_parabola(pixels, 0, 1 + width, diag_length, coeff2diag,
                        cache, next_point, edges)            # :506
    corners[0] += edges[0]                                   # :507
    line_slide_parabola(pixels, width - 1, -1 + width, diag_length, coeff2diag,
                        cache, next_point, edges)            # :508
    corners[1] += edges[0]                                   # :509
    line_slide_parabola(pixels, (height - 1) * width, 1 - width, diag_length, coeff2diag,
                        cache, next_point, edges)            # :510
    corners[2] += edges[0]                                   # :511
    line_slide_parabola(pixels, width * height - 1, -1 - width, diag_length, coeff2diag,
                        cache, next_point, edges)            # :512
    corners[3] += edges[0]                                   # :513
    for index, position in enumerate((0, width - 1, (height - 1) * width,
                                      width * height - 1)):  # :514-517
        third = corners[index] / CORNER_DIRECTIONS
        if pixels[position] > third:
            pixels[position] = third


def sliding_paraboloid_float_background(pixels: np.ndarray, width: int, height: int,
                                        radius: float, invert: bool, do_presmooth: bool,
                                        correct_corners_flag: bool):
    """`slidingParaboloidFloatBackground(...)`, :271-316 — nine passes and a shift.

        float coeff2     = 0.5f/radius;      // the parabola with the ball's apex curvature
        float coeff2diag = 1.f/radius;       // the same, for a sqrt(2) step
        if (invert) pixels[i] = -pixels[i];
        if (doPresmooth) { shiftBy = (float)filter3x3(fp, MAXIMUM); filter3x3(fp, MEAN); }
        if (correctCorners) correctCorners(fp, coeff2, cache, nextPoint);
        filter1D(X); filter1D(Y); filter1D(X);                        // X twice
        filter1D(1A); filter1D(1B); filter1D(2A); filter1D(2B);
        filter1D(1A); filter1D(1B);                                   // and 1A/1B twice
        if (invert)          pixels[i] = -(pixels[i] - shiftBy);
        else if (doPresmooth) pixels[i] -= shiftBy;

    **The presmoothing here is a 3x3 *maximum* followed by a 3x3 mean**, where the rolling
    ball arm (`:534-535`) does the mean alone. The maximum is a dust filter and it biases the
    whole image upward, so its mean bias is measured and subtracted back out at the end — that
    is what `shiftBy` is and why `filter3x3` returns a number at all.

    **The shift is undone on two of the three paths and not the third**: inverted images get
    `-(p - shiftBy)` whether or not they were presmoothed, so an inverted un-presmoothed image
    is negated about a `shiftBy` that is still `0` — the same answer, reached through a
    different expression. A non-inverted un-presmoothed image takes neither arm.

    **`coeff2diag` is `1/radius`, which is `2 * coeff2` and not `sqrt(2) * coeff2`**: the
    parabola's coefficient scales with the *square* of the step, so a `sqrt(2)` step doubles
    it. `correctCorners:505` spells the same factor the other way.

    Returns the `shiftBy` the caller has no use for, so a test can read it.
    """
    coeff2 = np.float32(0.5) / np.float32(radius)            # :278
    coeff2diag = np.float32(1.0) / np.float32(radius)        # :279
    cache = np.zeros(max(width, height), dtype=np.float32)   # :276
    next_point = np.zeros(max(width, height), dtype=np.int64)                    # :277

    if invert:                                               # :282-284
        # `pixels[i] = -pixels[i]`, a **sign-bit flip** and not a multiply by -1: the two
        # agree on every finite value and a multiply is free to mint a different NaN.
        pixels[:] = -pixels
    shift_by = np.float32(0.0)                               # :286
    if do_presmooth:                                         # :287
        shift_by = java_float(filter3x3(pixels, width, height, MAXIMUM))         # :288
        filter3x3(pixels, width, height, MEAN)               # :290
    if correct_corners_flag:                                 # :293
        correct_corners(pixels, width, height, coeff2, cache, next_point)        # :294
    for direction in PASS_ORDER:                             # :299-307
        coefficient = coeff2 if direction in (X_DIRECTION, Y_DIRECTION) else coeff2diag
        filter_1d(pixels, width, height, direction, coefficient, cache, next_point)
    if invert:                                               # :309-311
        pixels[:] = -(pixels - shift_by)
    elif do_presmooth:                                       # :312-314
        pixels -= shift_by
    return float(shift_by)


# --------------------------------------------------------------- the rolling ball
def shrink_image(pixels: np.ndarray, width: int, height: int, shrink_factor: int):
    """`shrinkImage(FloatProcessor, int)`, :554-579 — **a minimum, not a mean.**

        int sWidth  = (width+shrinkFactor-1)/shrinkFactor;
        int sHeight = (height+shrinkFactor-1)/shrinkFactor;
        … min over the shrinkFactor x shrinkFactor block, clipped at the image edge …

    Each small pixel is the **minimum** of its block, which is the whole point: the ball rolls
    under the surface, so decimating by anything that could raise a pixel would let the
    background climb over an object. The last row and column of blocks are partial whenever
    `shrinkFactor` does not divide the size, and `j<shrinkFactor&&y<height` is the clip.

    Returns `(small, sWidth, sHeight)`. Java's `Float.MAX_VALUE` start means an all-NaN block
    comes back as `Float.MAX_VALUE`, because `thispixel<min` is false for a NaN — `np.fmin`
    is that comparison and `np.minimum` is not.
    """
    s_width = (width + shrink_factor - 1) // shrink_factor   # :558
    s_height = (height + shrink_factor - 1) // shrink_factor                     # :559
    grid = pixels.reshape(height, width)
    # Pad the partial last row and column of blocks with `Float.MAX_VALUE`, the value the
    # minimum starts from, then reduce every `shrinkFactor` x `shrinkFactor` block at once.
    padded = np.full((s_height * shrink_factor, s_width * shrink_factor),
                     np.float32(FLOAT_MAX), dtype=np.float32)
    padded[:height, :width] = grid
    blocks = padded.reshape(s_height, shrink_factor, s_width, shrink_factor)
    small = np.fmin.reduce(blocks, axis=(1, 3),
                           initial=np.float32(FLOAT_MAX))                        # :564-574
    return small.reshape(-1), s_width, s_height


def roll_ball(ball: RollingBall, pixels: np.ndarray, width: int, height: int) -> None:
    """`rollBall(RollingBall, FloatProcessor)`, :593-649 — **a ring buffer, and why it can be
    a plain maximum instead.**

    ij1 reads each line of the input into a `ballWidth`-deep cache exactly once, and
    *destroys* the line it just read by filling it with `-Float.MAX_VALUE` (`:613-617`). The
    same array is then both the source (through the cache) and the accumulator. The
    transcription below finishes all the minima before overwriting any source row. The
    equivalence follows from three properties:

    * **Nothing is read before it is cached.** The window for ball centre `y` spans rows
      `y-radius .. y+radius`, and row `k` is cached when `y == k-radius`, so every row of the
      window was cached at or before this centre.
    * **Nothing is written before it is sentinelled.** The write window is the same span, and
      a row enters it only at the centre that caches it.
    * **The ring never aliases.** The span is `2*radius+1 == ballWidth` rows and the slot is
      `k % ballWidth`, so the rows in flight occupy `ballWidth` distinct slots.

    So the output is `max` over every ball position covering a pixel of `z + zBall`, and `z`
    is `min` over the covered source pixels of `src - zBall`. Both reductions are
    order-independent, which is what licenses the vectorised window below.

    **NaN is not order-independent in general and is here.** `if (z > zReduced)` and
    `if (pixels[p] < zMin)` are both false when either side is NaN, so a NaN source pixel is
    *skipped* by the minimum — `np.fmin`, not `np.minimum` — and the accumulator, which starts
    at `-Float.MAX_VALUE` and is only ever assigned a non-NaN `zMin`, never becomes NaN at
    all. The strict comparison in the second pass keeps the first value on a tie.
    """
    z_ball = np.asarray(ball.data, dtype=np.float32)         # :597
    ball_width = ball.width                                  # :598
    radius = ball_width // 2                                 # :599
    src = np.asarray(pixels, dtype=np.float32).reshape(height, width)            # :614
    # Ball centre (y, x) is stored at `[y + radius, x + radius]` of `z_grid`, which spans every
    # centre `-radius .. height+radius-1`. Ball offset (by, bx) over centre (y, x) covers pixel
    # (y - radius + by, x - radius + bx), so the pixel (py, px) sees centre `py + 2*radius - by`
    # — a plain shifted window `z_grid[2*radius - by :][:height]`, one per ball offset.
    # Small images use a `sliding_window_view`, a band of rows at a time: the first
    # over `src` padded with NaN (which `np.fmin` skips, as it skips a NaN source pixel), the
    # second over `z_grid` against the ball turned through 180 degrees (`2*radius - by`).
    if height * width <= ROLL_BALL_WINDOW_CELLS:
        out = np.full((height, width), np.float32(-FLOAT_MAX), dtype=np.float32)  # :616
        padded = np.full((height + 4 * radius, width + 4 * radius), np.nan, dtype=np.float32)
        padded[2 * radius:2 * radius + height, 2 * radius:2 * radius + width] = src
        windows = np.lib.stride_tricks.sliding_window_view(padded, (ball_width, ball_width))
        z_flipped = z_ball[::-1, ::-1]
        z_grid = np.empty((height + 2 * radius, width + 2 * radius), dtype=np.float32)  # :624
        band = max(1, (1 << 20) // ((width + 2 * radius) * ball_width * ball_width))
        with _quiet():
            for g0 in range(0, height + 2 * radius, band):   # :604, :620
                z_grid[g0:g0 + band] = np.fmin.reduce(
                    windows[g0:g0 + band] - z_ball, axis=(2, 3),
                    initial=np.float32(FLOAT_MAX))           # :633-635
            reach = np.lib.stride_tricks.sliding_window_view(z_grid, (ball_width, ball_width))
            for p0 in range(0, height, band):
                cand = np.max(reach[p0:p0 + band] + z_flipped, axis=(2, 3))      # :640
                out[p0:p0 + band] = np.where(out[p0:p0 + band] < cand,
                                             cand, out[p0:p0 + band])            # :641-642
        pixels[:] = out.reshape(-1)
        return
    if (
        pixels.ndim != 1
        or not pixels.flags.writeable
        or np.shares_memory(src, z_ball)
    ):
        src = np.array(src, dtype=np.float32, copy=True)
    z_grid = np.full((height + 2 * radius, width + 2 * radius), np.float32(FLOAT_MAX),
                     dtype=np.float32)                       # :624
    strip_h = min(height, max(1, FLOAT_STRIP_CELLS // width))
    buf = np.empty((strip_h, width), dtype=np.float32)
    mask = np.empty((strip_h, width), dtype=bool)
    # Adjacent source strips overlap in z_grid. For a given centre, increasing
    # source row is increasing by, so ties see the same order across a seam.
    with _quiet():
        for y in range(0, height, strip_h):
            strip = src[y:y + strip_h]
            tmp = buf[:len(strip)]
            for by, levels in enumerate(z_ball):             # :604, :620
                y_off = y + 2 * radius - by
                rows = z_grid[y_off:y_off + len(strip)]
                for bx, level in enumerate(levels):          # :623, :627
                    x_off = 2 * radius - bx
                    z_view = rows[:, x_off:x_off + width]
                    np.subtract(strip, level, out=tmp)
                    np.fmin(z_view, tmp, out=z_view)         # :633-635
        for y in range(0, height, strip_h):
            out = src[y:y + strip_h]
            out.fill(-FLOAT_MAX)                             # :616
            tmp = buf[:len(out)]
            take = mask[:len(out)]
            for by, levels in enumerate(z_ball):
                y_off = y + 2 * radius - by
                rows = z_grid[y_off:y_off + len(out)]
                for bx, level in enumerate(levels):
                    x_off = 2 * radius - bx
                    np.add(rows[:, x_off:x_off + width], level, out=tmp)         # :640
                    np.less(out, tmp, out=take)
                    np.copyto(out, tmp, where=take)          # :641-642
    pixels[:] = src.reshape(-1)


def make_interpolation_arrays(length: int, small_length: int, shrink_factor: int):
    """`makeInterpolationArrays(int[], float[], int, int, int)`, :701-709 — **and the index is
    a Java integer division.**

        int smallIndex = (i - shrinkFactor/2)/shrinkFactor;
        if (smallIndex >= smallLength-1) smallIndex = smallLength - 2;
        smallIndices[i] = smallIndex;
        float distance = (i + 0.5f)/shrinkFactor - (smallIndex + 0.5f);
        weights[i] = 1f - distance;

    `i - shrinkFactor/2` is **negative** for the first half-block of every row, and Java's
    `/` truncates toward zero — so `(-2)/4` is `0` and the first block's pixels all
    interpolate from small pixels 0 and 1. Python's `//` floors it to `-1`, which indexes the
    *last* small pixel instead of raising, so the defect is silent. `_idiv` is the cast.

    **The clamp is only at the top end** (`:704`), so the weight at the right-hand edge goes
    above 1 and the interpolation becomes an extrapolation — ij1's own javadoc at `:651-654`
    says so: *"At the edges, it is actually extrapolation."* There is no matching clamp at
    `smallIndex < 0`, which is what makes the `_idiv` decision reach the pixels.

    **`smallLength - 2` is `-1` when the small image is one pixel wide**, and `sPixels[-1]`
    then throws. Reachable: an image narrower than `shrinkFactor`, which needs a radius above
    100 on an image under 8 pixels wide. The reference records ij1's exception for it.
    """
    small_indices = np.array(
        [_idiv(i - shrink_factor // 2, shrink_factor) for i in range(length)],
        dtype=np.int64)                                      # :702-703
    small_indices = np.minimum(small_indices, small_length - 2)  # :704-705, the top clamp
    distance = ((np.arange(length).astype(np.float32) + np.float32(0.5))
                / np.float32(shrink_factor)
                - (small_indices.astype(np.float32) + np.float32(0.5)))          # :706
    weights = np.float32(1.0) - distance                     # :707
    return small_indices, weights


def enlarge_image(small: np.ndarray, small_width: int, small_height: int,
                  pixels: np.ndarray, width: int, height: int,
                  shrink_factor: int) -> None:
    """`enlargeImage(FloatProcessor, FloatProcessor, int)`, :655-689 — bilinear, in two
    passes, with **one row of the small image kept between them.**

        line1[x] = sPixels[xi[x]]*xw[x] + sPixels[xi[x]+1]*(1-xw[x]);   // the first line
        for (y) {
            if (ySmallLine0 < ySmallIndices[y]) { swap(line0, line1); ySmallLine0++;
                sYPointer = (ySmallIndices[y]+1)*smallWidth;  … refill line1 … }
            pixels[y*width+x] = line0[x]*weight + line1[x]*(1-weight);
        }

    **`ySmallLine0` is advanced by one per swap and the new line is read from
    `ySmallIndices[y]+1`**, which are the same number only because `ySmallIndices` never
    skips a value — it climbs by at most 1 per output row, since `shrinkFactor >= 1`. A
    shrink factor that could skip would desynchronise the cursor from the pointer and ij1
    would read the wrong row without noticing.

    The arithmetic is float32 throughout: two products and a sum per pixel, and `1f - weight`
    is computed before the multiply.
    """
    x_indices, x_weights = make_interpolation_arrays(width, small_width, shrink_factor)
    y_indices, y_weights = make_interpolation_arrays(height, small_height, shrink_factor)
    grid = small.reshape(small_height, small_width)
    out = pixels.reshape(height, width)

    def _x_line(row: int) -> np.ndarray:
        source = grid[row]
        if int(x_indices.min()) < 0:
            # `sPixels[-1]`, which Java throws on and numpy silently reads from the other
            # end of the row. Reachable: a small image one pixel wide makes
            # `makeInterpolationArrays:704` clamp every index to `smallLength-2 == -1`.
            raise IndexError(
                "BackgroundSubtracter.enlargeImage:671 indexes sPixels[-1]: the shrunken "
                f"image is {small_width}x{small_height} and makeInterpolationArrays:704 "
                "clamps the small index at smallLength-2. ij1 throws "
                "ArrayIndexOutOfBoundsException here")
        # (the caller's `_quiet()` is in force)
        return (source[x_indices] * x_weights                # :671-672
                + source[x_indices + 1]
                * (np.float32(1.0) - x_weights))

    with _quiet():
        line1 = _x_line(0)                                   # :670-672
        # `new float[width]`, which is **zero-filled** — and it is read unswapped whenever
        # `ySmallIndices[0]` is not above the `-1` that `ySmallLine0` starts at, which happens
        # exactly when the small image is one row tall. `np.empty_like` here is uninitialised
        # memory and the reference caught it on `tiny8` at a shrink factor of 4.
        line0 = np.zeros_like(line1)
        y_small_line0 = -1                                   # :673
        y_list = y_indices.tolist()
        one_minus_y = np.float32(1.0) - y_weights
        for y in range(height):                              # :674
            if y_small_line0 < y_list[y]:                    # :675
                line0, line1 = line1, line0                  # :676-678
                y_small_line0 += 1                           # :679
                line1 = _x_line(y_list[y] + 1)               # :680-683
            out[y] = line0 * y_weights[y] + line1 * one_minus_y[y]               # :686-687


def rolling_ball_float_background(pixels: np.ndarray, width: int, height: int,
                                  radius: float, invert: bool, do_presmooth: bool,
                                  ball: RollingBall) -> None:
    """`rollingBallFloatBackground(...)`, :525-551 — five statements, and **one of them is
    dead.**

        if (invert)      pixels[i] = -pixels[i];
        if (doPresmooth) filter3x3(fp, MEAN);
        double[] minmax = Tools.getMinMax(pixels);        // :536 — never read
        FloatProcessor smallImage = shrink ? shrinkImage(fp, ball.shrinkFactor) : fp;
        rollBall(ball, smallImage);
        if (shrink) enlargeImage(smallImage, fp, ball.shrinkFactor);
        if (invert)      pixels[i] = -pixels[i];

    **`Tools.getMinMax` at `:536` scans the whole image and throws the answer away.** It is
    the one statement in this class with no effect at all — no field is assigned, no argument
    is passed — and it is transcribed as this sentence rather than as a call, the way
    `rotator.setup`'s unread `bitDepth` is transcribed as a field.

    **The presmoothing is a mean and nothing is subtracted afterwards**, where the paraboloid
    arm's maximum-then-mean measures and removes its own bias (`:287-292`, `:312-314`). So the
    two algorithms disagree about what *Disable smoothing* costs: unticked, the ball arm
    simply works on a smoother image and the paraboloid arm works on a smoother image *and*
    shifts the result back down.

    **The inversion is undone without the shift**, unlike the paraboloid's `-(p - shiftBy)`.
    """
    shrink = ball.shrink_factor > 1                          # :528
    if invert:                                               # :531-533
        pixels[:] = -pixels
    if do_presmooth:                                         # :534-535
        filter3x3(pixels, width, height, MEAN)
    # `:536` — `double[] minmax = Tools.getMinMax(pixels);`, assigned and never read.
    if shrink:                                               # :538
        small, s_width, s_height = shrink_image(pixels, width, height, ball.shrink_factor)
        roll_ball(ball, small, s_width, s_height)            # :540
        enlarge_image(small, s_width, s_height, pixels, width, height,
                      ball.shrink_factor)                    # :543-544
    else:
        roll_ball(ball, pixels, width, height)               # :540
    if invert:                                               # :547-549
        pixels[:] = -pixels


# --------------------------------------------------------------- the public doors
def invert_polarity(inverted_lut: bool, light_background: bool) -> bool:
    """`:200-201` — *the* boolean, and it is a disjunction written as one.

        boolean invertedLut = ip.isInvertedLut();
        boolean invert = (invertedLut && !lightBackground) || (!invertedLut && lightBackground);

    Which is `invertedLut != lightBackground`. Spelled as ij1 spells it and named as a
    function because it is the single decision the whole class turns on: the algorithm only
    ever removes a **dark** background, and everything else is two negations that may cancel.
    An inverted-LUT image with *Light background* ticked is subtracted exactly as a normal
    image with the box clear.
    """
    return ((inverted_lut and not light_background)
            or (not inverted_lut and light_background))


def rounding_offset(invert: bool, top: float):
    """`:224`, `:235` and `:246` — `invert ? top+0.5f : 0.5f`, at three magnitudes.

    The half is the **round** that `(short)`/`(byte)` truncation would otherwise lose; the
    whole is the **re-inversion**, folded into the same add so that an inverted subtraction
    is `max - (value - background)` without ever spelling `max`. One ternary doing two jobs,
    which is why removing either half moves cells: see `MUTANTS_WORTH`.

    `top` is `65535` for a `ShortProcessor` and `255` for the other two integer arms; the
    float arm has no offset at all, because it neither rounds nor clamps.
    """
    return np.float32(top + 0.5) if invert else np.float32(0.5)


def rolling_ball_background(plane, radius: float, create_background: bool,
                            light_background: bool, use_paraboloid: bool,
                            do_presmooth: bool, correct_corners_flag: bool, *,
                            called_as_plugin: bool = False, snapshot=None):
    """`rollingBallBackground(ImageProcessor, double, 5 booleans)`, :198-265 — the door every
    arm of the row goes through, and **the polarity is a disjunction of two booleans.**

        boolean invertedLut = ip.isInvertedLut();
        boolean invert = (invertedLut && !lightBackground) || (!invertedLut && lightBackground);

    which is `invertedLut != lightBackground` written out, and it is the whole of what
    *Light background* means: the algorithm always removes a *dark* background, and a light
    one is a dark one seen through two negations that may cancel. An 8-bit image with an
    inverted LUT and the box ticked is therefore subtracted **the same way** as a normal image
    with the box clear — the LUT is a display property and it reaches the pixels here.

    **The rounding offset is the same boolean again, at a different magnitude** (`:224`,
    `:235`, `:246`): `65535.5f`/`255.5f` when inverted and `0.5f` otherwise. The half is the
    round; the whole is the re-inversion, folded into the same add so that an inverted
    subtraction is `max - (value - background)` without ever spelling `max`.

    **The float arm is the only one that does not write the source's own array.** For every
    other type the background lives in a separate `FloatProcessor` and `:225-261` walks the
    source; for a `FloatProcessor`, `toFloat` returns `this` (`FloatProcessor.java:1121`), so
    the background *is* the image and the original survives only in the snapshot — which is
    why `showDialog:110-111` adds `SNAPSHOT` to the flags for exactly that case.

    `called_as_plugin` is ij1's own field (`:71`, set in `showDialog:84`) and it decides who
    took that snapshot: the method itself when the class is used as a library (`:207-208`), or
    `PlugInFilterRunner` when it is used as a row.

    Returns a new `Plane`; the input is not modified.
    """
    from pyfiji.ij1 import rank_filters

    work = plane.like(np.array(plane.pixels, copy=True))
    inverted_lut = rank_filters.is_inverted_lut(work)        # :200
    invert = invert_polarity(inverted_lut, light_background)                     # :201
    ball = None
    if not use_paraboloid:                                   # :203
        ball = RollingBall(radius)
    fp = None
    width, height = work.width, work.height
    for channel in range(image_processor.get_n_channels(work)):                  # :205
        if work.image_type == GRAY16:
            # **`toFloat` freezes the source's display range, through a getter.**
            # `ShortProcessor.toFloat:1231` is `fp.setMinAndMax(getMin(), getMax())`, and
            # `ShortProcessor.getMin:248-251` is `if (!minMaxSet) findMinAndMax();` — a read
            # that *caches*. So a 16-bit image's window is pinned to the **pre-filter**
            # extremes by the act of asking for them, and the subtraction that follows cannot
            # move it. `Plane.range()` is pure, so the caching is spelled here.
            frozen = work.range()
            work = work.like(work.pixels, dmin=frozen[0], dmax=frozen[1])
        fp = image_processor.to_float(work, channel, fp)     # :206
        if work.image_type == GRAY32 and not create_background:
            # **And for a 32-bit image the statement that freezes it is `snapshot()`.**
            # `FloatProcessor.snapshot:246-247` is `snapshotMin=(float)getMin()` and
            # `snapshotMax=(float)getMax()`, and `FloatProcessor.getMin:145-148` caches what
            # it scans. `createBackground` takes no snapshot, so a *created* 32-bit
            # background rescans and a *subtracted* one does not — one boolean, two display
            # ranges, and neither of them is in this class's own arithmetic.
            frozen = work.range()
            work = work.like(work.pixels, dmin=frozen[0], dmax=frozen[1])
            if called_as_plugin:                             # :207
                if snapshot is None:
                    raise ValueError(
                        "BackgroundSubtracter.rollingBallBackground:219 reads "
                        "fp.getSnapshotPixels() on a 32-bit image that is being subtracted "
                        "from, and showDialog:110-111 is what makes PlugInFilterRunner take "
                        "that snapshot -- this call was given none")
                original = java_float(np.asarray(snapshot).reshape(height, width))
            else:
                original = np.array(fp.pixels, dtype=np.float32, copy=True)      # :208
        # to_float owns its buffer or returns our private work plane, whose
        # original values have already been snapshotted for subtraction.
        values = np.ascontiguousarray(fp.pixels, dtype=np.float32).reshape(-1)
        if use_paraboloid:                                   # :209-210
            sliding_paraboloid_float_background(values, width, height, radius, invert,
                                                do_presmooth, correct_corners_flag)
        else:                                                # :211-212
            rolling_ball_float_background(values, width, height, radius, invert,
                                          do_presmooth, ball)
        background = fp.like(values.reshape(height, width))
        if create_background:                                # :214-215
            work = image_processor.set_pixels(work, channel, background)
            continue
        bg_pixels = background.pixels                        # :217
        if work.image_type == GRAY32:                        # :218-221
            with _quiet():
                work = work.like(java_float(original - bg_pixels))
        elif work.image_type == GRAY16:                      # :223-233
            offset = rounding_offset(invert, 65535)          # :224
            if width > 0 and height > 0:
                # Reuse the finished background and bound java_int's cast buffers.
                strip_h = max(1, FLOAT_STRIP_CELLS // width)
                for y in range(0, height, strip_h):
                    target = work.pixels[y:y + strip_h]
                    value = bg_pixels[y:y + strip_h]
                    np.subtract(target, value, out=value, dtype=np.float32)
                    value += offset
                    np.clip(value, np.float32(0), np.float32(65535), out=value)  # :228-230
                    target[:] = java_int(value)              # :232
        elif work.image_type in (GRAY8, COLOR_256):          # :234-244
            offset = rounding_offset(invert, 255)            # :235
            value = java_float(work.pixels.astype(np.float32) - bg_pixels) + offset
            value = np.where(value < np.float32(0), np.float32(0), value)        # :239
            value = np.where(value > np.float32(255), np.float32(255), value)    # :241
            work.pixels[:] = java_int(value).astype(np.uint8)                    # :243
        else:                                                # :245-261
            offset = rounding_offset(invert, 255)            # :246
            shift = 16 - 8 * channel                         # :248
            byte_mask = 255 << shift                         # :250
            reset_mask = 0xFFFFFFFF ^ (255 << shift)         # :251
            sample = ((work.pixels & byte_mask) >> shift).astype(np.float32)     # :255
            value = java_float(sample - bg_pixels) + offset
            value = np.where(value < np.float32(0), np.float32(0), value)        # :256
            value = np.where(value > np.float32(255), np.float32(255), value)    # :258
            work.pixels[:] = ((work.pixels & reset_mask)
                              | (java_int(value).astype(np.uint32) << shift))    # :259
    return work


def rolling_ball_brightness_background(plane, radius: float, create_background: bool,
                                       light_background: bool, use_paraboloid: bool,
                                       do_presmooth: bool, correct_corners_flag: bool):
    """`rollingBallBrightnessBackground(ColorProcessor, …)`, :170-181 — **six lines, and the
    default RGB click is all six of them.**

        byte[] H = new byte[width*height]; … ip.getHSB(H, S, B);
        ByteProcessor bp = new ByteProcessor(width, height, B, null);
        rollingBallBackground(bp, radius, …);
        ip.setHSB(H, S, (byte[])bp.getPixels());

    The hue and the saturation are carried through untouched and only the brightness byte is
    subtracted, which is what *"keeping the hue of each pixel unchanged"* in the javadoc means
    — and it is the opposite bargain from *Separate colors*, which subtracts three independent
    backgrounds and can move the hue anywhere.

    **The `ByteProcessor` is built with a `null` colour model** (`:178`), so
    `isInvertedLut()` on it is false whatever the `ColorProcessor` was — a `ColorProcessor`
    has no index colour model to invert in the first place. So the `invert` disjunction inside
    the call is `lightBackground` alone on this path, and `rank_filters.is_inverted_lut`
    agrees because `Plane.palette` is `None`.

    **Two lossy conversions bracket the work.** `getHSB` truncates each component to a byte
    and `setHSB` rounds it back, so the round trip is not the identity and an RGB image loses
    colour resolution to this row even where the background was flat. `ij1/java_color.py`'s
    docstring is the argument; the `brightness` group is the measurement.
    """
    from pyfiji.ij1 import color_processor

    hue, saturation, brightness = color_processor.get_hsb(plane)                 # :177
    # `new ByteProcessor(width, height, B, null)` — a **null** colour model, so no palette.
    bp = image_processor.Plane(brightness, GRAY8)        # :178
    bp = rolling_ball_background(bp, radius, create_background, light_background,
                                 use_paraboloid, do_presmooth, correct_corners_flag)  # :179
    return plane.like(color_processor.set_hsb(hue, saturation, bp.pixels))       # :180


class BackgroundSubtracter:
    """`BackgroundSubtracter implements ExtendedPlugInFilter, DialogListener` — six parameters
    and each is an instance copy of a static (`:55-60`).

    The copies exist so that a macro can change the parameters without changing what the next
    click offers: `showDialog:112-120` writes the statics back **only** when
    `Macro.getOptions()` is null. The same bargain `RankFilters.showDialog:148-157` makes, and
    the opposite of `Rotator`'s, which writes them on every pass.
    """

    def __init__(self):
        self.radius = STATIC_RADIUS                          # :55
        self.light_background = static_light_background()    # :56
        self.separate_colors = STATIC_SEPARATE_COLORS        # :57
        self.create_background = STATIC_CREATE_BACKGROUND    # :58
        self.use_paraboloid = STATIC_USE_PARABOLOID          # :59
        self.do_presmooth = STATIC_DO_PRESMOOTH              # :60
        self.is_rgb = False                                  # :62
        self.previewing = False                              # :63
        self.n_passes = DIRECTION_PASSES                     # :68
        self.pass_ = 0                                       # :69
        self.flags = SETUP_FLAGS                             # :70
        self.called_as_plugin = False                        # :71
        #: The fractions `showProgress` computed, in order — `rank_filters`' arrangement.
        self.progress: list[float] = []

    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, :74-80 — **two lines, and one of them is the second
        call.**

            if (arg.equals("final")) { imp.getProcessor().resetMinAndMax(); return DONE; }
            else return flags;

        `FINAL_PROCESSING` is in the flags (`:70`), so `PlugInFilterRunner` calls `setup`
        again with `"final"` once every slice is done — and *that* is the call that moves the
        display range and clears the threshold. The pixels were changed by `run`; the window
        is changed here, four hundred lines away and one method call later.

        **There is no `imp == null` guard**, unlike `Convolver.setup:44-45`'s `IJ.noImage()`.
        The `"final"` arm dereferences `imp` immediately, and the runner never reaches it
        without one.
        """
        if arg == "final":                                   # :75
            imp.reset_min_and_max()                          # :76
            return plugin_filter.DONE                        # :77
        return self.flags                                    # :79

    def show_dialog(self, imp, command: str, pfr) -> int:
        """`showDialog(ImagePlus, String, PlugInFilterRunner)`, :82-122.

        **`Macro.setOptions(options.replaceAll("white", "light"))` at `:87` is the finding.**
        It is a plain regular-expression replacement over the *whole* options string, so:

        * the pre-1.48 keyword `white` becomes `light` and an old macro keeps working, which
          is what it is for;
        * and **every other occurrence of those five letters is rewritten too**. A string like
          `rolling=50 stack white` is fine; a hypothetical `rolling=50 name=whiteboard` would
          come back `name=lightboard`. No key of this dialog takes a string, so nothing in
          ij1's own tree can be corrupted by it — but the rewrite is unconditional, unlike
          `Rotator.showDialog:142`'s guarded `indexOf`, and the two rows are the only two in
          this port that edit a macro's own options.

        **A macro also resets all six parameters to literals** (`:88-93`) rather than reading
        the statics, so a scripted run never inherits the last click — and one of those
        literals disagrees with its static: `lightBackground = false` at `:89` where `:50`
        reads the preference, which on a fresh install is **true**. So *Light background* is
        ticked for a click and clear for a macro that does not say otherwise, and the two arms
        of this row subtract opposite polarities by default.

        `:110-111` is the only place the flags move: a 32-bit image that is being subtracted
        from needs its original, so `SNAPSHOT` is added — and only then, because
        *Create background* overwrites the image with the background and has nothing to
        subtract.
        """
        from pyfiji.ij1 import generic_dialog, ij as ij_module
        from pyfiji.ij1.ij import setup_dialog

        global STATIC_RADIUS, STATIC_SEPARATE_COLORS
        global STATIC_CREATE_BACKGROUND, STATIC_USE_PARABOLOID, STATIC_DO_PRESMOOTH

        self.is_rgb = imp.processor().image_type == COLOR_RGB                    # :83
        self.called_as_plugin = True                         # :84
        options = macro.get_options()                        # :85
        if options is not None:                              # :86
            macro.set_options(options.replace("white", "light"))                 # :87
            self.radius = 50.0                               # :88
            self.light_background = False                    # :89
            self.separate_colors = False                     # :90
            self.create_background = False                   # :91
            self.use_paraboloid = False                      # :92
            self.do_presmooth = True                         # :93
        gd = generic_dialog.GenericDialog(command)           # :95
        gd.add_numeric_field(RADIUS_LABEL, self.radius, RADIUS_DIGITS,
                             RADIUS_COLUMNS, RADIUS_UNITS)   # :96
        gd.add_checkbox(LIGHT_LABEL, self.light_background)  # :97
        if self.is_rgb:                                      # :98
            gd.add_checkbox(SEPARATE_LABEL, self.separate_colors)
        gd.add_checkbox(CREATE_LABEL, self.create_background)                    # :99
        gd.add_checkbox(PARABOLOID_LABEL, self.use_paraboloid)                   # :100
        gd.add_checkbox(DISABLE_SMOOTHING_LABEL, not self.do_presmooth)          # :101
        gd.add_preview_checkbox(pfr)                         # :102
        gd.add_dialog_listener(self)                         # :103
        self.previewing = True                               # :104
        gd.add_help(ij_module.URL2 + HELP_PATH)              # :105
        gd.show_dialog()                                     # :106
        self.previewing = False                              # :107
        if gd.was_canceled:                                  # :108
            return plugin_filter.DONE
        if imp.processor().image_type == GRAY32 and not self.create_background:  # :110
            self.flags |= plugin_filter.SNAPSHOT             # :111
        if options is None:                                  # :112
            STATIC_RADIUS = self.radius                      # :113
            _set_static_light_background(self.light_background)                  # :114
            STATIC_SEPARATE_COLORS = self.separate_colors    # :115
            STATIC_CREATE_BACKGROUND = self.create_background                    # :116
            STATIC_USE_PARABOLOID = self.use_paraboloid      # :117
            STATIC_DO_PRESMOOTH = self.do_presmooth          # :118
            prefs.set(prefs.BS_BACKGROUND, self.light_background)                # :119
        return setup_dialog(imp, self.flags)                 # :121

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged(GenericDialog, AWTEvent)`, :124-134.

            radius = gd.getNextNumber();
            if (radius <= 0.0001 || gd.invalidNumber()) return false;
            lightBackground = gd.getNextBoolean();
            if (isRGB) separateColors = gd.getNextBoolean();
            createBackground = gd.getNextBoolean();
            useParaboloid = gd.getNextBoolean();
            doPresmooth = !gd.getNextBoolean();

        **The veto returns before reading the checkboxes**, so a radius of zero leaves the
        five booleans at whatever the last valid pass set them to — the dialog's widgets and
        the object's fields are out of step for as long as the number is bad. `RankFilters`
        reads its widgets first and vetoes afterwards (`RankFilters.java:180-190`); the two
        orders are observable through the statics after a cancelled preview.

        **`0.0001` and not `0`**, so a radius of `1e-5` is refused where `1e-3` is accepted —
        a threshold with no comment, and the smallest accepted radius makes `coeff2` 5000 and
        the ball's `smallballradius` its `1` floor.

        `doPresmooth` is the **negation** of the checkbox, because the widget is labelled
        *Disable smoothing* (`:101`).
        """
        self.radius = gd.get_next_number()                   # :125
        if self.radius <= 0.0001 or gd.invalid_number:       # :126
            return False                                     # :127
        self.light_background = gd.get_next_boolean()        # :128
        if self.is_rgb:                                      # :129
            self.separate_colors = gd.get_next_boolean()
        self.create_background = gd.get_next_boolean()       # :130
        self.use_paraboloid = gd.get_next_boolean()          # :131
        self.do_presmooth = not gd.get_next_boolean()        # :132
        return True                                          # :133

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :137-145 — the fork, and a rescale nobody but a preview sees.

            if (isRGB && !separateColors)
                rollingBallBrightnessBackground((ColorProcessor)ip, …);
            else
                rollingBallBackground(ip, …);
            if (previewing && (ip instanceof FloatProcessor || ip instanceof ShortProcessor))
                ip.resetMinAndMax();

        **`isRGB` is set in `showDialog` and nowhere else** (`:83`), so a caller that reaches
        `run` without the dialog — which is every API caller — takes the second arm whatever
        the processor is. The field is the dialog's memory of the image, not a test of the
        argument.

        **The preview rescale is on the processor and the final one is on the ImagePlus**:
        `:143` here against `setup:76`. Two `resetMinAndMax` calls for one row, one per pass
        kind, and only the second survives a completed click.

        `roi` and `mask` are accepted and **not read** — this row ignores the selection; the
        module docstring is the account.
        """
        if self.is_rgb and not self.separate_colors:         # :138-139
            out = rolling_ball_brightness_background(
                plane, self.radius, self.create_background, self.light_background,
                self.use_paraboloid, self.do_presmooth, True)
        else:                                                # :140-141
            out = rolling_ball_background(
                plane, self.radius, self.create_background, self.light_background,
                self.use_paraboloid, self.do_presmooth, True,
                called_as_plugin=self.called_as_plugin, snapshot=snapshot)
        if self.previewing and out.image_type in (GRAY32, GRAY16):               # :142-144
            out = image_processor.reset_min_and_max(out)     # :143
        return out

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses(int)`, :752-759 — **the count is multiplied twice and never added to.**

            if (isRGB && separateColors) nPasses *= 3;
            if (useParaboloid) nPasses *= (doPresmooth) ? DIRECTION_PASSES+2 : DIRECTION_PASSES;
            this.nPasses = nPasses;  pass = 0;

        `DIRECTION_PASSES+2` is the nine `filter1D` calls plus the two `filter3x3` ones — but
        `slidingParaboloidFloatBackground` increments `pass` **once** for the pair of
        `filter3x3` calls (`:291`), so the denominator is one larger than the numerator can
        ever reach and a presmoothed paraboloid's progress bar stops at `(n-1)/n`. Off by one,
        in ij1, and only visible as a bar that never quite fills.

        **The rolling ball arm multiplies by nothing**, so a ball's `nPasses` is the slice
        count and `rollingBallFloatBackground` increments `pass` once per channel (`:550`).
        """
        if self.is_rgb and self.separate_colors:             # :753-754
            n_passes *= 3
        if self.use_paraboloid:                              # :755-756
            n_passes *= (DIRECTION_PASSES + 2) if self.do_presmooth else DIRECTION_PASSES
        self.n_passes = n_passes                             # :757
        self.pass_ = 0                                       # :758

    def show_progress(self, percent: float) -> None:
        """`showProgress(double)`, :761-765 — recorded rather than drawn.

            if (nPasses <= 0) return;
            percent = (double)pass/nPasses + percent/nPasses;
            IJ.showProgress(percent);

        `nPasses <= 0` is the suppression `rank_filters.show_progress` has as `== 0`; this one
        is `<=`, because `setNPasses` multiplies and a zero slice count stays zero.
        """
        if self.n_passes <= 0:                               # :762
            return
        self.progress.append(self.pass_ / self.n_passes + percent / self.n_passes)   # :763


#: `Process ▸ Subtract Background...`, and it is **not** an `IJ_Props.txt` row: `Menus.java:206`
#: is `addPlugInItem(process, "Subtract Background...", "ij.plugin.filter.BackgroundSubtracter",
#: 0, false)`, a hard-coded item of the Process menu, which `menus.py:3318` already puts on
#: screen. One row, one class, no argument — `setup`'s only argument test is for the `"final"`
#: string the runner feeds back, which is not a menu argument.
MENU_ROWS = {"Subtract Background...": ""}
MENU_COMMAND = BackgroundSubtracter
