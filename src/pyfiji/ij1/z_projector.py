"""TRANSCRIPTION — ij/plugin/ZProjector.java, the six projections of a z-stack.

`Image ▸ Stacks ▸ Z Project...` (`IJ_Props.txt`'s `stacks12`, no argument), and the
second half of milestone 2. **All six methods are here**, not only the Max the
Destination names, for the reason #29 built both of `Converter`'s branches: the
evidence exists for all six. `docs/wayfinder/zproject-reference.tsv` carries a plane
digest per method, measured from the team's own Fiji, so each method costs one small
expression and buys one byte-for-byte assertion. Five committed digests nothing
diffed against would have been five reference assets going stale.

**And they are not six variations on one loop.** Three different precision regimes
live inside this one command, which is the part that would have been got wrong by
writing "project in float64 and round":

    AVG, SUM      accumulate into a **float32** array; AVG then divides by a
                  **float32** of the slice count (`AverageIntensity`, `:701-735`)
    SD            accumulates `sum` and `sum2` into **double** arrays and takes
                  `sqrt(((n*sum2 - sum*sum)/n)/(n-1))` (`StandardDeviation`,
                  `:812-867`)
    MEDIAN        does not use a `RayFunction` at all: it converts to float, sorts
                  per pixel and averages the middle pair for an even count
                  (`doMedianProjection`, `:618-652`)

and then `makeOutputImage` (`:550-586`) writes `(short)(value + 0.5f)` — round half
**up**, in float32, followed by a **truncating** narrowing cast.

WHICH METHODS CHANGE THE OUTPUT TYPE, AND THE TWO THAT SURPRISE
==============================================================

For a 16-bit input, measured (#35) rather than reasoned about:

    16-bit out    AVG, MAX, MIN
    32-bit out    SUM, SD, MEDIAN

Both this command's own ticket and the map said *"AVG/SUM/SD change the output type
where MAX/MIN/MEDIAN keep it"*, and it is wrong at both ends. `makeOutputImage`
restores the input type for **AVG** as well as MAX and MIN (`:558-574`); only SUM and
SD hand back the `FloatProcessor` itself (`:360-368`). And **MEDIAN** converts to
float and converts back only `if (imp.getBitDepth()==8)` (`:639-640`), so it is the
one method whose output type depends on the input depth asymmetrically: float from
16-bit, byte from 8-bit.

Two title prefixes do not match their constants either: `SD_METHOD` writes **`STD_`**
and `MEDIAN_METHOD` writes **`MED_`** (`:612-613`).

WHAT THIS COMMAND DOES *NOT* DO, AND THE TICKET SAID IT DID
==========================================================

**It never polls the escape flag.** [#39](https://github.com/aseeber/PyFiji/issues/39)
inherited *"ADR 0009's thread and escape polling, since `ZProjector` loops over
slices and a 17 x 4302 x 2862 projection is long enough to want cancelling"* — and
`escape` and `abort` appear nowhere in `ZProjector.java`'s 869 lines. A Z projection
in Fiji cannot be cancelled; it reports progress and runs to the end. So polling here
would be a **divergence dressed as a transcription**, which is ADR 0008's phrase for
the mistake, and the absence is the fidelity. What ADR 0009 does supply is the
thread: this runs on `executer.do_command`'s, which is why the status and progress
calls below go through the Marshal and why `show` has to hop back.

**And it neither sets up nor resets undo.** ADR 0010 expected a projection to *say*
it cannot be undone; ij1 does something quieter. `ZProjector` calls neither
`Undo.setup` nor `Undo.reset` — but `projImage.show()` reaches
`WindowManager.setCurrentWindow`, whose `Undo.reset()` (`WindowManager.java:48`) is
the line that empties the slot. So the previous image's undo really does disappear
when a projection opens, by the general rule that undo does not survive switching
windows, and not by anything this command does. One global slot, and ADR 0010 already
holds why.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * ~~**The hyperstack branch** (`doHyperStackProjection`, `:414-464`)~~ — **BUILT BY
    [#368](https://github.com/aseeber/PyFiji/issues/368)**, and its remaining calls
    (`doHSRGBProjection` `:523-531`, `projectHyperStackRois` `:490-521`, and
    `projectRGBHyperStackRois` `:467-487`) are now transcribed alongside it.
  * ~~**RGB** (`doRGBProjection`, `:232-288`)~~ — now transcribed over `ChannelSplitter`
    and `RGBStackMerge`. Still unbuilt in `run2`: `simpleComposite`'s
    `IJ.run(projImage, "Grays")` (`:181-182`) — the three-argument `IJ.run` door.
  * ~~**32-bit input's AVG special case** (`doAverageFloatProjection`, `:655-681`)~~ —
    now transcribed (double accumulator, skipping NaNs).
  * ~~`setSmartRecording`, `Recorder.scriptMode` and `recordCall` (`:164-196`)~~ — wired.
  * `IJ.register` (`:187`), which pins a class against ij1's own classloader.
  * ~~`Overlay` projection (`:398-521`)~~ — `projectStackRois`, `projectHyperStackRois`,
    and `projectRGBHyperStackRois` are now transcribed over `ij1.overlay.Overlay`.

`IJ.showMessageWithCancel` for an inverting LUT (`:150-153`) **was on that list and is
paid** — [#167](https://github.com/aseeber/PyFiji/issues/167) transcribed the call as
what it is, four lines over a `GenericDialog`, and
[#194](https://github.com/aseeber/PyFiji/issues/194) wired this row to it. Under macro
options the box is built and disposed without being shown and the answer is **OK**
(`GenericDialog.java:1509-1512`), so the projection proceeds — the arm every reference
in this repo is taken on, measured as `docs/wayfinder/message-box.tsv`'s `ZProjection box`
row. Windowed, `lutMessage` carries **two newlines**, so the dialog reaches
`ij.gui.MultiLineLabel` and `GenericDialog.layout` refuses by name. That is the whole of
what this row still owes, and it is a geometry absence shared with
`LutApplier.applyRGBStack` rather than anything of ZProjector's own.
"""
from __future__ import annotations

import time
from dataclasses import replace

import numpy as np

from pyfiji.ij1 import (
    channel_splitter,
    composite_image,
    float_processor,
    generic_dialog,
    image_stack,
    prefs,
    rgb_stack_merge,
)
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

# ZProjector.java:18-25 — the six methods, and the order is the Choice's order.
AVG_METHOD = 0
MAX_METHOD = 1
MIN_METHOD = 2
SUM_METHOD = 3
SD_METHOD = 4
MEDIAN_METHOD = 5
METHODS = ("Average Intensity", "Max Intensity", "Min Intensity", "Sum Slices",
           "Standard Deviation", "Median")

# :29-31 — the processor-type tags, which decide what `makeOutputImage` writes.
BYTE_TYPE = 0
SHORT_TYPE = 1
FLOAT_TYPE = 2

#: `makeTitle`'s six prefixes, `:607-614`. **`STD_` for SD and `MED_` for MEDIAN**,
#: which are the two that do not follow their constants' names.
TITLE_PREFIXES = ("AVG_", "MAX_", "MIN_", "SUM_", "STD_", "MED_")

#: :33-36. Shown by `IJ.showMessageWithCancel`, which `ij.IJ` has — see `run2`.
#: **Three lines and not one.** #194 was raised calling this message single-line and sizing
#: the ticket on the difference; `message-box.tsv`'s `message newlines` row reads **two**
#: newlines off `ZProjector.lutMessage` itself, which is what sends the dialog to
#: `ij.gui.MultiLineLabel` and is the whole of why the windowed arm still refuses. Read off
#: ij1's own static rather than off this constant, because a transcription that had dropped
#: a newline would have agreed with itself.
LUT_MESSAGE = (
    "Stacks with inverting LUTs may not project correctly.\n"
    "To create a standard LUT, invert the stack (Edit/Invert)\n"
    "and invert the LUT (Image/Lookup Tables/Invert LUT).")

#: `:362` — `fp.subtract(sliceCount*32768.0)` for a signed 16-bit calibration.
SIGNED_16BIT_OFFSET = 32768.0


def method_from_prefs():
    """`private int method = (int)Prefs.get(METHOD_KEY, AVG_METHOD)`, `:27`.

    An **instance** field initialiser, so it is read afresh for every projection —
    `prefs.CALL_SITE`, and the reason a second run in one session opens on the first
    run's answer rather than on the file's. The cast is ij1's: the preference is a
    `double` because `Prefs.get(String,double)` is the overload called, and the field
    is an `int`.

    The team's file says 1, so their dialog opens on **Max Intensity** where a PyFiji
    reading nothing would offer Average.
    """
    return int(prefs.get(prefs.ZPROJECT_METHOD))


# ---------------------------------------------------------------------------
# The RayFunctions, ZProjector.java:687-867
# ---------------------------------------------------------------------------
# ij1 accumulates one slice at a time into an array it holds, so each of these is a
# small object with a `project_slice` and a `post_process` exactly as ij1's is. The
# per-slice loop is kept rather than collapsed into one numpy reduction over the
# whole stack for two reasons: `IJ.showStatus`/`showProgress` fire per slice
# (`:352-353`) and are observable, and a 17 x 4302 x 2862 stack in float32 is 837 MB
# where the accumulator is 49 MB.
#
# The dtypes below are the transcription's load-bearing part. Java's `float + int`
# promotes to **float**, not double, so `fpixels[i] += pixels[i]&0xffff` is a float32
# add — which numpy reproduces because `np.result_type(float32, uint16)` is float32
# and the accumulator is the output.

class RayFunction:
    """RayFunction, ZProjector.java:687-697 — `post_process` defaults to nothing."""

    def project_slice(self, plane):
        raise NotImplementedError

    def post_process(self):
        """`:695` — an empty body in ij1 too, overridden by two of the four."""


class AverageIntensity(RayFunction):
    """AverageIntensity, ZProjector.java:701-735 — and SUM's accumulator as well.

    `getRayFunction` returns this for **both** `AVG_METHOD` and `SUM_METHOD`
    (`:535-536`); what makes them differ is that `doProjection`'s SUM branch never
    calls `post_process` (`:360-364`). So Sum Slices is an average that was not
    divided, and one class really does serve two menu answers.

    `post_process` divides by `float fnum = num` (`:730`) — a float32 of the slice
    count, not a double. **The explicit `np.float32` there is a no-op in numpy**, which
    mutation testing showed: an in-place divide by a Python `int` keeps the float32
    accumulator's own dtype either way. It stays because it is what ij1 writes and
    because the *accumulator's* dtype is not a no-op at all — `np.zeros(..., float64)`
    there changes the projected bytes, and a reader who saw an untyped divide beside a
    typed `zeros` would have to work out which of the two mattered.
    """

    def __init__(self, shape, num):
        self.f = np.zeros(shape, dtype=np.float32)
        self.num = num

    def project_slice(self, plane):
        self.f += plane                                    # :719-722
        return self.f

    def post_process(self):
        self.f /= np.float32(self.num)                     # :729-733


class MaxIntensity(RayFunction):
    """MaxIntensity, ZProjector.java:739-772.

    Seeded with `-Float.MAX_VALUE` (`:747-748`), so a stack of one slice still
    reports that slice rather than zero.

    **`np.maximum` IS NOT `if (v > f) f = v`, AND THIS SAID IT WAS.** Until
    [#368](https://github.com/aseeber/PyFiji/issues/368) the line here was
    `np.maximum(self.f, plane, out=self.f)` under a docstring claiming the two are
    *"identical, because a tie leaves the same number either way"*. Both halves are wrong,
    and a 32-bit stack can tell:

    * **NaN.** `np.maximum` propagates it — one NaN anywhere in a ray makes the whole
      projected pixel NaN. ij1's three overloads never can: the float one tests
      `!Float.isNaN(pixels[i]) && pixels[i]>fpixels[i]` (`:767-769`), so a ray with a NaN
      in it projects to the maximum of the values that are *not* NaN.
    * **The signed-zero tie.** `+0.0 > -0.0` is false in Java, so `if (v>f)` keeps whichever
      the accumulator met **first**; `np.maximum(-0.0, +0.0)` answers `+0.0`. This is
      [#414](https://github.com/aseeber/PyFiji/issues/414)'s
      `float_processor.find_min_and_max` finding, one class over and found the same way —
      by writing a reference column expecting an agreement.

    `np.copyto(f, plane, where=plane > f)` is the statement itself: a strict comparison,
    written back only where it holds. NaN compares false against everything, so the
    explicit `isNaN` guard is reproduced by the comparison rather than by a second test —
    which is also why `MinIntensity` below, whose guard ij1 forgot, behaves identically.
    """

    def __init__(self, shape, num):
        self.f = np.full(shape, -np.finfo(np.float32).max, dtype=np.float32)

    def project_slice(self, plane):
        np.copyto(self.f, plane, where=plane > self.f)     # :758-762, :767-769
        return self.f


class MinIntensity(RayFunction):
    """MinIntensity, ZProjector.java:775-808 — the same, seeded `Float.MAX_VALUE`.

    Note ij1's own copy-paste: the class's closing comment says `end MaxIntensity`
    (`:808`), and its `projectSlice(float[])` is the one of the six that does **not**
    guard against NaN where `MaxIntensity`'s does (`:767` against `:803`).

    **And the missing guard changes nothing**, which is why it can be transcribed as the
    bare comparison: `NaN < anything` is false, so the unguarded `if (pixels[i]<fpixels[i])`
    already declines to take a NaN, and the accumulator — seeded at `Float.MAX_VALUE` and
    only ever assigned a value that compared less — can never hold one for the test to be
    fooled by. ij1's two overloads are the same function written twice. What is *not* the
    same function is `np.minimum`, which propagates NaN and resolves a `±0.0` tie the other
    way; see `MaxIntensity` for the whole account.
    """

    def __init__(self, shape, num):
        self.f = np.full(shape, np.finfo(np.float32).max, dtype=np.float32)

    def project_slice(self, plane):
        np.copyto(self.f, plane, where=plane < self.f)     # :794-798, :803-805
        return self.f


class StandardDeviation(RayFunction):
    """StandardDeviation, ZProjector.java:812-867 — the one that uses **double**.

    `sum` and `sum2` are `double[]` and the per-pixel value is widened to a `double`
    before squaring (`:835-840`), which is what keeps `sum2` usable: a 16-bit value
    squared is up to 2^32, and 17 of them overflow float32's 24-bit significand long
    before they overflow a double's 53.

        stdDev = (n*sum2[i] - sum[i]*sum[i]) / n;
        if (stdDev>0.0) result[i] = (float)Math.sqrt(stdDev/(n-1.0));
        else result[i] = 0f;

    The **sum-of-squares form**, not a two-pass mean-then-deviation — so it is the
    numerically worse of the two textbook forms, and reproducing it is the point. The
    `stdDev>0.0` guard (`:858-861`) is what keeps a catastrophic cancellation on a
    near-constant ray away from `sqrt`.

    **Two of ij1's own conditions here are no-ops, provably**, and mutation testing is
    what showed it:

      * `stdDev>0.0` against `>=0.0` cannot differ. At exactly zero the `else` writes
        `0f` and the `then` would write `sqrt(0/(n-1))`, which is also `0f`; below zero
        both take the `else`. So the guard's whole job is keeping a negative away from
        `sqrt`, and the comparison it uses to do that is free to be either.
      * `num>1` against `num>=1` cannot differ either. One slice gives
        `(1*v² - v*v)/1`, and `v*v` is exact in float64 for any 16-bit value, so the
        variance is exactly 0 and the `then` branch writes 0 without ever reaching
        `n-1.0 == 0`.

    Written as a **mask** rather than `np.where` for the first of those reasons:
    `np.where` evaluates both arms, so it would compute `sqrt` of the negatives it is
    about to discard — a warning and a NaN in a branch nobody reads, and the clamp that
    silenced it made the guard look decorative when it is not.
    """

    def __init__(self, shape, num):
        self.f = np.zeros(shape, dtype=np.float32)
        self.num = num
        self.sum = np.zeros(shape, dtype=np.float64)       # :821-822
        self.sum2 = np.zeros(shape, dtype=np.float64)
        self._buf = np.empty(shape, dtype=np.float64)
        self._sq = np.empty(shape, dtype=np.float64)

    def project_slice(self, plane):
        np.copyto(self._buf, plane, casting="unsafe")      # :835-840, `double v`
        self.sum += self._buf
        np.multiply(self._buf, self._buf, out=self._sq)
        self.sum2 += self._sq
        return self.f

    def post_process(self):
        n = float(self.num)                                # :854
        self.f[:] = 0.0                                    # :861, :863 — the `else`
        if self.num > 1:                                   # :856
            # `errstate` and not a guard: `:857` is unconditional in ij1 and computes an
            # `Infinity - Infinity` for a float ray holding both, which is a NaN Java
            # produces silently and numpy warns about. `:858`'s comparison is what discards
            # it, on both sides — so the warning is about the language and not the answer.
            with np.errstate(invalid="ignore"):
                var = (n * self.sum2 - self.sum * self.sum) / n   # :857
                positive = var > 0.0                              # :858
            self.f[positive] = np.sqrt(var[positive] / (n - 1.0))  # :859


#: `getRayFunction`, `:533-547`. `MEDIAN_METHOD` is absent on purpose: it falls to
#: the `default` arm, which is `IJ.error("Z Project", "Unknown method.")` and a null
#: — and `doProjection` never asks, because it returns at `:320-323` first.
RAY_FUNCTIONS = {
    AVG_METHOD: AverageIntensity,
    SUM_METHOD: AverageIntensity,
    MAX_METHOD: MaxIntensity,
    MIN_METHOD: MinIntensity,
    SD_METHOD: StandardDeviation,
}


def java_float_order(planes):
    """`Arrays.sort(float[])`'s order, as an index — **not** `ndarray.sort`'s.

    `DualPivotQuicksort.sort(float[], ...)` is a total order over all 2^32 bit patterns and
    numpy's is not, in two ways that a 32-bit stack reaches and nothing else can:

    * **NaN payloads survive it.** Java's phase 1 *moves* every NaN to the end by swapping
      the value (`DualPivotQuicksort.java`, the `if (ak != ak)` loop), so the bits arrive
      intact; `ndarray.sort` canonicalises them — measured, `0x7FC0DEAD` in and `0x7FC00000`
      out. `grouped-z-project-reference.tsv`'s `f32` median probe is the cell that caught it,
      and the payload then survives `(a+b)/2f` on both sides because x86 propagates the NaN
      operand.
    * **`-0.0` sorts below `+0.0`.** Java's last phase walks each run of zeros and puts the
      negative ones first; numpy's comparison calls them equal and leaves whichever order the
      sort happened to produce. Only an odd slice count can show it — the middle element's
      *sign* — and no specimen in the reference has two zeros in one ray, so this half is
      transcribed rather than measured.

    The key is the standard monotonic map of IEEE-754 into unsigned integers:
    `i ^ ((i >> 31) | 0x80000000)`, under which `-0.0`'s `0x80000000` lands just below
    `+0.0`'s `0x00000000` and every NaN lands above `+Infinity`. `kind="stable"` because
    Java's NaN pass preserves the order it finds them in.
    """
    bits = planes.view(np.int32).astype(np.uint32)
    key = bits ^ ((bits.astype(np.int32) >> 31).astype(np.uint32) | np.uint32(0x80000000))
    return np.argsort(key, axis=0, kind="stable")


def median_of(planes, total_order=False):
    """`median(float[])`, ZProjector.java:645-652, over a whole plane at once.

        Arrays.sort(a);
        int middle = a.length/2;
        if ((a.length&1)==0) return (a[middle-1] + a[middle])/2f;
        else return a[middle];

    **`/2f`, so the even case is a float32 divide** of a float32 sum. What that pins
    is the *dtype the values are carried in*, not the choice of function: measured,
    `np.median` on a float32 array returns float32 and agrees with this on the pair
    `(16777216, 16777218)` where a float64 average would give 16777217 and float32
    gives 16777216. So `np.median` is a legitimate spelling of the same rule and this
    is written out for the reason the rest of the module is — the two casts are the
    transcription, and one that read `planes.astype(np.float64)` anywhere above would
    move the answer with nothing here to say so.

    **Sorts `planes` in place, as ij1 does.** `Arrays.sort(a)` mutates the array it is
    handed and `doMedianProjection` hands it the same `values` buffer for every pixel
    (`:627`, `:636`), so an out-of-place sort here would be the divergence — and on
    this stack it would also be 837 MB of it.

    `planes` is (n, h, w) float32; the values themselves came through
    `getPixelValue`, which for a `ShortProcessor` with no calibration function is the
    raw value widened to float (`ShortProcessor.getPixelValue`).

    **`total_order` is the sort and not the median**, and the caller passes it for a 32-bit
    input alone. `ndarray.sort` is `Arrays.sort(float[])` exactly whenever the array holds
    neither a NaN nor a negative zero, which an 8- or 16-bit stack widened to float never
    does — so the cheap path is the correct path for every stack this repo has measured, and
    `java_float_order` above is what a float input costs. The branch is on the *input's* bit
    depth rather than on a scan of the data, because a scan of a 17 x 4302 x 2862 stack is
    two more passes over 837 MB to answer a question the type already answers.
    """
    n = len(planes)
    if total_order:                                        # :646, in Java's own order
        planes = np.take_along_axis(planes, java_float_order(planes), axis=0)
    else:
        planes.sort(axis=0)                                # :646
    middle = n // 2                                        # :647
    if n % 2 == 0:                                         # :648-649
        return (planes[middle - 1] + planes[middle]) / np.float32(2)
    return planes[middle]                                  # :651


def make_output_plane(f, ptype):
    """makeOutputImage's pixel half, ZProjector.java:550-574.

        pixels16[i] = (short)(pixels[i]+0.5f);

    Two casts in one line and both matter. `+0.5f` is a **float32** add and then
    `(short)` is Java's narrowing conversion: truncate toward zero to an `int`, then
    keep the low 16 bits. So it is round-half-**up** — not `np.round`, which rounds
    half to **even** and disagrees on every value ending in .5. #35 quantified that
    on Fiji's own pixels: identical on the 17-slice average, **3,078,775 pixels
    different** on a two-slice one, because the mean of 17 integers has a fractional
    part that is a multiple of 1/17 and so never reaches .5.

    The `& 0xffff` reproduces the narrowing rather than clamping, because ij1 wraps:
    a value of 65,536 comes back as 0. Unreachable for these methods on a 16-bit
    input — every one of AVG, MAX and MIN is bounded by the input's own range — and
    written out because clamping would be a silent improvement on ij1.
    """
    if ptype == FLOAT_TYPE:
        return f                                           # :571-573
    rounded = (f + np.float32(0.5)).astype(np.int32)        # `(int)`, toward zero
    if ptype == BYTE_TYPE:
        return (rounded & 0xFF).astype(np.uint8)           # :559-564
    return (rounded & 0xFFFF).astype(np.uint16)            # :565-570


def processor_type(image_type):
    """`:339-346` — which of the three pixel arrays a stack's processors hold.

    ij1 asks `stack.getProcessor(1) instanceof ByteProcessor` and so on, and
    **anything else is refused**: `IJ.error("Z Project", "Non-RGB stack required")`
    and no projection (`:343-346`). A COLOR_256 stack reaches that arm in ij1 because
    an indexed image is still a `ByteProcessor` — so it projects its *indices*, which
    is why the message says what it says.
    """
    return {GRAY8: BYTE_TYPE, COLOR_256: BYTE_TYPE,
            GRAY16: SHORT_TYPE, GRAY32: FLOAT_TYPE}.get(image_type)


class ZProjector:
    """ZProjector, ZProjector.java:17-869. `run(arg)` is the menu entry point."""

    def __init__(self, imp=None):
        """Both constructors, `:57-63`. `ZProjector(imp)` is `setImage(imp)` and nothing else.

        The two are one here because the argument is the whole difference, and the
        one-argument form has exactly one caller in the tree that is not a static helper:
        `GroupedZProjector.groupZProject:40`. It matters that it is `setImage` and not
        `setDefaultBounds` — **`isHyperstack` stays false** on an object built this way,
        whatever shape the image has, and that is what leaves the per-slice
        `IJ.showStatus`/`showProgress` at `:351-354` live inside a projection driven through
        `do_hyper_stack_projection`. See that method.
        """
        self.imp = None
        self.proj_image = None                             # :39
        self.start_slice = 1                               # :45
        self.stop_slice = 1                                # :47
        self.all_time_frames = True                        # :49
        self.method = method_from_prefs()                  # :27
        self.increment = 1                                 # :54
        self.slice_count = 0                               # :55
        self.color = ""                                    # :51
        self.is_hyperstack = False
        self.simple_composite = False
        if imp is not None:
            self.set_image(imp)                            # :62

    # -- the menu entry point ----------------------------------------------
    def run(self, arg):
        """ZProjector.run, ZProjector.java:131-138."""
        img = WindowManager.current_image
        if img is None:
            IJ.no_image()                                  # :134
            return
        self.run2(img, arg)

    def run2(self, img, arg):
        """ZProjector.run2, ZProjector.java:140-198 — the order is the transcription.

        Three things about that order are worth keeping straight.

        **The lock is taken after the dialog, not before** (`:162`). So the image is
        free while the user is deciding, and a second command can start and finish in
        that window. ij1's, and it is why `!imp.lock()` can fail here at all.

        **The two numbers are read before the choice** (`:167-173`), which is
        `GenericDialog`'s positional queue doing what its docstring warns about:
        swapping the two `addNumericField` calls would silently swap start and stop.

        **The preference is written on every run** (`:174`), before the projection
        rather than after, so it records what was asked for and not what succeeded.
        """
        self.imp = imp = img
        if imp.stack_size() == 1:                          # :144-147
            IJ.error("Z Project", "Stack required")
            return
        # `:150` is `imp.getProcessor().isInvertedLut()` — the front processor, not
        # channel 1's LUT. The two are the same on every plain image and differ on a
        # composite; #52 separated them and corrected this read.
        if imp.color_model.is_inverted():                  # :150-153
            # The title is `"ZProjection"` — not the `"Z Project"` this method's
            # own `IJ.error` uses eight lines up, and not the row's label either. ij1
            # spells them differently at `:151` and `:145`; copying the wrong one would
            # be invisible on every arm that does not show the box.
            if not IJ.show_message_with_cancel("ZProjection", LUT_MESSAGE):  # :151
                return                                     # :152

        self.set_default_bounds()                          # :155
        gd = self.build_control_dialog(self.start_slice, self.stop_slice)
        gd.show_dialog()                                   # :159
        if gd.was_canceled:                                # :160
            return

        if not imp.lock():                                 # :162
            return
        try:
            tstart = time.monotonic()                      # :163
            gd.set_smart_recording(True)                   # :164
            start_slice2 = self.start_slice                # :165
            stop_slice2 = self.stop_slice                  # :166
            self.set_start_slice(int(gd.get_next_number()))   # :167
            self.set_stop_slice(int(gd.get_next_number()))    # :168
            range_changed = (self.start_slice != start_slice2
                             or self.stop_slice != stop_slice2)   # :169
            start_slice2 = self.start_slice                # :170
            stop_slice2 = self.stop_slice                  # :171
            gd.set_smart_recording(False)                  # :172
            self.method = gd.get_next_choice_index()       # :173
            prefs.set(prefs.ZPROJECT_METHOD, float(self.method))    # :174
            if self.is_hyperstack:                         # :175-176
                # **The read is now real, as of #40.** The same condition the dialog
                # built the checkbox under, so the positional queue lines up: no
                # checkbox means no read, and reading one that was never added would
                # return `False` from an empty queue rather than raise.
                self.all_time_frames = (
                    gd.get_next_boolean()
                    if imp.n_frames > 1 and imp.n_slices > 1 else False)
            self.do_projection(True)                       # :177

            if arg == "" and self.proj_image is not None:  # :179
                elapsed = time.monotonic() - tstart        # :180
                # :183 — the status message `show()` displays. Not `IJ.showTime`:
                # that one prefixes the image title and this one does not.
                self.proj_image.show(
                    f"ZProjector: {d2s(elapsed, 2)} seconds")
        finally:
            imp.unlock()                                   # :186
        from pyfiji.ij1 import recorder

        if recorder.script_mode():                         # :188
            m = self._get_method_as_string()               # :189
            if self.is_hyperstack and self.all_time_frames:   # :190-191
                m = m + " all"
            rng = ""                                       # :192
            if range_changed:                              # :193-194
                rng = f",{start_slice2},{stop_slice2}"
            recorder.record_call(                          # :195
                f'imp = ZProjector.run(imp,"{m}"{rng});')
        return self.proj_image

    def _get_method_as_string(self):
        """getMethodAsString, ZProjector.java:200-210."""
        return {
            AVG_METHOD: "avg",
            MAX_METHOD: "max",
            MIN_METHOD: "min",
            SUM_METHOD: "sum",
            SD_METHOD: "sd",
            MEDIAN_METHOD: "median",
        }.get(self.method, "avg")

    # -- bounds and the dialog ---------------------------------------------
    def set_image(self, imp):
        """setImage, ZProjector.java:104-108 — the whole stack, for a scripted call."""
        self.imp = imp
        self.start_slice = 1
        self.stop_slice = imp.stack_size()

    def set_start_slice(self, n):
        """setStartSlice, ZProjector.java:110-114 — **silently ignores** out of range.

        Not a clamp and not an error: the field keeps its previous value. So a user
        who types 0 gets 1, because 1 is what `setDefaultBounds` left there.
        """
        if self.imp is None or n < 1 or n > self.imp.stack_size():
            return
        self.start_slice = n

    def set_stop_slice(self, n):
        """setStopSlice, ZProjector.java:116-120 — the same rule."""
        if self.imp is None or n < 1 or n > self.imp.stack_size():
            return
        self.stop_slice = n

    def set_method(self, proj_method):
        """setMethod, ZProjector.java:122-124 — an assignment, and **it does not validate**.

        The range check lives one method away, in `do_inner_projection`'s `:307-308`, which
        silently rewrites an out-of-range method to AVG rather than refusing it. So a caller
        that sets 99 gets an Average projection titled `AVG_` and no message —
        `GroupedZProjector.groupZProject:35-36` is the one caller in the tree that guards the
        value *before* this call, and it returns null instead.
        """
        self.method = proj_method

    def get_projection(self):
        """getProjection, ZProjector.java:127-129 — the most recent projection, or None.

        The field, not a copy. `GroupedZProjector` is the caller that made this method worth
        having in PyFiji: it drives `do_hyper_stack_projection` directly and then reads the
        result back, where `run2` returns it.
        """
        return self.proj_image                             # :128

    def set_default_bounds(self):
        """setDefaultBounds, ZProjector.java:212-230.

        `simpleComposite` is `channels==stackSize` (`:218`) — a stack that is *all*
        channels and no z — and it **turns `isHyperstack` back off** (`:219-220`), so
        a 4-channel single-slice image projects as a plain stack of four.

        **In PyFiji that clearing can never fire, and the reason is worth reading.**
        `channels==stackSize` forces `nZ == nT == 1`, which makes `getNDimensions` 3,
        which makes `isHyperStack()` false — so there is nothing left to clear. It is
        reachable in ij1 only through the other half of `:217`,
        `Interpreter.isBatchMode() && ...`, and PyFiji has no interpreter to ask.
        Mutation testing is what established that: replacing the branch with `if False`
        killed nothing, and no fixture could be built that would notice. Kept, because
        the line is ij1's and a macro interpreter would make it live;
        `simple_composite` itself is not dead — it is asserted directly.
        """
        imp = self.imp
        stack_size = imp.stack_size()
        self.is_hyperstack = imp.is_hyperstack()           # :217
        self.simple_composite = imp.n_channels == stack_size    # :218
        if self.simple_composite:
            self.is_hyperstack = False                     # :219-220
        self.start_slice = 1                               # :221
        if self.is_hyperstack:                             # :222-227
            n_slices = imp.n_slices
            self.stop_slice = n_slices if n_slices > 1 else imp.n_frames
        else:
            self.stop_slice = stack_size                   # :229

    def build_control_dialog(self, start, stop):
        """buildControlDialog, ZProjector.java:293-301 — three `add*` calls.

        The dialog #37 built and measured against Fiji's own: 226x128 client, nine
        components, every coordinate asserted. `digits=0` is passed explicitly
        (`:295-296`), which is the three-argument `addNumericField` and therefore a
        6-column field — 4 after Windows' `columns -= 2`.

        **`start` and `stop` are arguments ij1 then ignores**, reading its own fields
        instead (`:295-296` use `startSlice`/`stopSlice`, not the parameters). Kept as
        arguments because the signature is `protected` and #36 measured the dialog by
        calling it.
        """
        gd = generic_dialog.GenericDialog("ZProjection")    # :294
        gd.add_numeric_field("Start slice:", self.start_slice, 0)    # :295
        gd.add_numeric_field("Stop slice:", self.stop_slice, 0)      # :296
        gd.add_choice("Projection type", METHODS, METHODS[self.method])   # :297
        if self.is_hyperstack and self.imp.n_frames > 1 and self.imp.n_slices > 1:
            gd.add_checkbox("All time frames", self.all_time_frames)  # :298-299
        return gd

    # -- the projection ----------------------------------------------------
    def do_projection(self, handle_overlay=False):
        """doProjection(boolean), ZProjector.java:382-395 — the **outer** of ij1's two.

        Three statements: pick an arm, hand the overlay across, and **copy the input's
        calibration onto the result** (`:393-394`) — which is why a projected image keeps
        the pixel size and the signed-16-bit function of the stack it came from.

        The two `doProjection`s were one method here until
        [#368](https://github.com/aseeber/PyFiji/issues/368), because with the hyperstack
        arm refusing at the top there was nothing for the pair to disagree about. There is
        now: `do_hyper_stack_projection` calls the **inner** one per frame and per channel
        (`:439`), so a merged method would have copied the calibration and re-dispatched the
        hyperstack test `channels x frames` times. The names are
        `calibration.get_c_value`/`get_c_value_int`'s rule — Python has no overloading and
        the two differ in what they *do*, not only in arity.

        **No guard on a null `imp`**, and the inner has one (`:305-306`). ij1's asymmetry:
        this method reads `imp.getType()` at `:385` with nothing above it, so a null image
        is an NPE here and a quiet return one call down.

        No escape polling, and none is missing — see the module docstring.
        """
        if self.is_hyperstack:                             # :383-384
            self.do_hyper_stack_projection(self.all_time_frames)
        elif self.imp.image_type == COLOR_RGB:             # :385-386
            self.do_rgb_projection(handle_overlay)
        else:
            self.do_inner_projection()                     # :388
            overlay = self.imp.get_overlay()               # :389
            if handle_overlay and overlay is not None:     # :390
                self.proj_image.set_overlay(
                    self.project_stack_rois(overlay))      # :391
        if self.proj_image is not None:                    # :393-394
            # A *copy*, because ij1's `setCalibration` clones (`ImagePlus.java:2743-2750`)
            # and a shared object would make an `Image ▸ Properties...` on the projection
            # move the stack's pixel size too. `dataclasses.replace` is how `ij1/undo.py`
            # copies one (`undo.py:264`, `undo.py:318` — spelled out, because every other
            # bare `:NNN` in this module is a ZProjector.java line).
            self.proj_image.calibration = replace(self.imp.calibration)
        return self.proj_image

    def do_inner_projection(self):
        """doProjection(), ZProjector.java:304-376 — ij1's **no-argument** overload.

        The projection itself: the slice count, the `RayFunction` loop, and the three exits
        that decide the output type. Everything above it — which arm, the overlay, the
        calibration — is `do_projection`.

        **It is not private and it is not only reached through the outer.** `:439` calls it
        directly once per frame and per channel, with `startSlice`/`stopSlice` rewritten to a
        flat window of the stack each time, which is the whole mechanism of the hyperstack
        arm and of `Grouped Z Project...` under it.
        """
        imp = self.imp
        if imp is None:                                    # :305-306
            return
        if not (AVG_METHOD <= self.method <= MEDIAN_METHOD):    # :307-308
            self.method = AVG_METHOD
        if imp.bit_depth() == 24:                          # :309-312
            self.do_rgb_projection()
            return self.proj_image
        if imp.bit_depth() == 32 and self.method == AVG_METHOD:   # :313-316
            self.proj_image = self.do_average_float_projection(imp)
            return self.proj_image

        # :317-319 — the count is a loop over the same range, not arithmetic, so an
        # increment that overshoots still counts the slices actually visited.
        self.slice_count = len(range(self.start_slice, self.stop_slice + 1,
                                     self.increment))
        if self.method == MEDIAN_METHOD:                   # :320-323
            self.proj_image = self.do_median_projection()
        else:
            ptype = processor_type(imp.image_type)         # :339-346
            if ptype is None:
                IJ.error("Z Project", "Non-RGB stack required")
                return
            ray = RAY_FUNCTIONS[self.method](
                (imp.height, imp.width), self.slice_count)  # :326-328
            # Bit-exact fast path for 8/16-bit MAX/MIN over in-memory ArrayPlanes:
            # integer max/min has no NaN or signed-zero tie ambiguity.
            from pyfiji.ij1.image_plus import ArrayPlanes as _ArrayPlanes
            if (
                self.method in (MAX_METHOD, MIN_METHOD)
                and imp.image_type in (GRAY8, COLOR_256, GRAY16)
                and isinstance(imp.planes, _ArrayPlanes)
                and self.slice_count >= 1
            ):
                if not self.is_hyperstack:                     # :351-354
                    for n in range(self.start_slice, self.stop_slice + 1, self.increment):
                        IJ.show_status(f"ZProjection {self.color}: {n}/{self.stop_slice}")
                        IJ.show_progress_index(n - self.start_slice,
                                               self.stop_slice - self.start_slice)
                flat = imp.planes.array.reshape(-1, imp.height, imp.width)
                sl_vol = flat[self.start_slice - 1 : self.stop_slice : self.increment]
                res_int = sl_vol.max(axis=0) if self.method == MAX_METHOD else sl_vol.min(axis=0)
                ray.f = res_int.astype(np.float32)
            else:
                for n in range(self.start_slice, self.stop_slice + 1, self.increment):
                    if not self.is_hyperstack:                 # :351-354
                        IJ.show_status(f"ZProjection {self.color}: {n}/{self.stop_slice}")
                        IJ.show_progress_index(n - self.start_slice,
                                               self.stop_slice - self.start_slice)
                    ray.project_slice(self._slice(n))          # :355
            if self.method == SUM_METHOD:                  # :360-364
                f = ray.f
                if imp.calibration.is_signed_16bit():      # :361-362
                    f = f - np.float32(self.slice_count * SIGNED_16BIT_OFFSET)
                self.proj_image = self._float_image(f)
            elif self.method == SD_METHOD:                 # :365-368
                ray.post_process()
                self.proj_image = self._float_image(ray.f)
            else:                                          # :369-372
                ray.post_process()
                self.proj_image = self.make_output_image(ray.f, ptype)

        if self.proj_image is None:                        # :374-375
            IJ.error("Z Project", "Error computing projection.")
        return self.proj_image

    def do_hyper_stack_projection(self, all_time_frames):
        """doHyperStackProjection, ZProjector.java:414-464 — a loop over the flat stack.

        **It never projects along an axis.** The body is `channels x frames` calls to
        `do_inner_projection` with `startSlice` and `stopSlice` rewritten to a window of the
        *flat* stack index (`:435-436`), so every plane the arithmetic below selects is one
        ij1's own `getStackIndex` would have named — the reduction is the same one the plain
        row does, run once per (frame, channel) pair and stacked back up.

            startSlice = (frame-1)*channels*slices + (start-1)*channels + channel;
            stopSlice  = (frame-1)*channels*slices + (stop-1)*channels + channel;

        with `increment = channels` (`:429`), which is what makes the window step over the
        other channels rather than through them.

        **`start` and `stop` are read once, at the top** (`:415-416`), because the loop
        overwrites the fields it read them from. A transcription that read `self.start_slice`
        inside the loop would project the first window forever, and the answer would be right
        for a one-frame single-channel call — which is every call `Grouped Z Project...`'s
        own row makes with the dialog's defaults.

        **The `slices==1` swap** (`:424-427`) is the arm that makes a t-only stack projectable
        at all: with no z axis the *frames* become the thing to project over and the frame
        loop collapses to one turn. `GroupedZProjector` reaches it whenever the group size is
        1, which the dialog accepts — see `grouped_z_projector.show_dialog`.

        **Nothing here clears `is_hyperstack`, and nothing sets it.** `doProjection(boolean)`
        only arrives here with it true, but `GroupedZProjector` calls this method **directly**
        on a `ZProjector(imp)` whose constructor never touched the field (`:61-63`) — so the
        per-slice `IJ.showStatus`/`showProgress` at `:351-354` fire for the grouped row and
        stay silent for a hyperstack `Z Project...`. The same method, two different progress
        behaviours, decided by which door called it.
        """
        imp = self.imp
        start = self.start_slice                           # :415
        stop = self.stop_slice                             # :416
        first_frame = 1                                    # :417
        last_frame = imp.n_frames                          # :418
        if not all_time_frames:                            # :419-420
            first_frame = last_frame = imp.position[2]     # `imp.getFrame()`
        planes = []                                        # :421, `new ImageStack(w, h)`
        channels = imp.n_channels                          # :422
        slices = imp.n_slices                              # :423
        if slices == 1:                                    # :424-427
            slices = imp.n_frames
            first_frame = last_frame = 1
        frames = last_frame - first_frame + 1              # :428
        self.increment = channels                          # :429
        rgb = imp.bit_depth() == 24                        # :430
        first_range = None
        for frame in range(first_frame, last_frame + 1):   # :431
            # :432-433. **The status string carries no label**, unlike the inner loop's
            # `"ZProjection : n/stop"`: it is `"" + (frame-firstFrame) + "/" + ...`, so a
            # single-frame run writes a bare `0/0` to the status line.
            IJ.show_status(f"{frame - first_frame}/{last_frame - first_frame}")
            IJ.show_progress_index(frame - first_frame, last_frame - first_frame)
            for channel in range(1, channels + 1):         # :434
                self.start_slice = ((frame - 1) * channels * slices
                                    + (start - 1) * channels + channel)     # :435
                self.stop_slice = ((frame - 1) * channels * slices
                                   + (stop - 1) * channels + channel)       # :436
                if rgb:                                    # :437-438
                    self.do_hs_rgb_projection(imp)
                else:
                    self.do_inner_projection()             # :439
                # `:440` adds the **processor**, not the pixels — and a processor carries a
                # display range where ADR 0007's plane does not. `new ImagePlus(title,
                # stack)` below then reads its range off `stack.getProcessor(1)`, so what
                # travels is the *first* sub-projection's, and only when that one has a range
                # set at all (`minMaxSet`, which `Lut.is_set` is). Every method but MEDIAN
                # hands back a `FloatProcessor` that has never been through `setMinAndMax`,
                # so for those this carries nothing and the assembled image derives its own —
                # the same answer, since its first plane *is* that sub-projection's.
                if not planes and self.proj_image.lut.is_set:
                    first_range = self.proj_image.display_range()
                planes.append(self.proj_image.plane())     # :440

        # :442-443. Two statements, and the second is not a relabelling of a shape the first
        # already had: `from_array` over a list of planes is ij1's `new ImagePlus(title,
        # stack)`, which is `nSlices=n` by `ImagePlus.java:1359-1362`'s repair, and
        # `set_dimensions` then cuts it into `channels x 1 x frames`. The list is appended
        # frame-major and channel-minor, which is the C order of `(nT, nZ, nC)` exactly — so
        # the re-cut moves no pixels, which is what `PlaneSource.reshaped` is for.
        self.proj_image = ImagePlus.from_array(self.make_title(), np.stack(planes))
        self.proj_image.set_dimensions(channels, 1, frames)
        if first_range is not None:
            self.proj_image.set_display_range(*first_range)
        if channels > 1:                                   # :444-449
            # `new CompositeImage(projImage, 0)` — and **0 is not a mode**. The constructor's
            # first two lines clamp anything outside `COMPOSITE..GRAYSCALE` to `COLOR`
            # (`CompositeImage.java:45-46`), so a multi-channel projection comes up coloured
            # rather than blended, from an argument that looks like it means something.
            self.proj_image = composite_image.wrap(self.proj_image, 0)
            composite_image.copy_luts(self.proj_image, imp)       # :447
            if self.method in (SUM_METHOD, SD_METHOD):     # :448-449
                composite_image.reset_display_ranges(self.proj_image)
        if frames > 1:                                     # :450-451
            self.proj_image.open_as_hyperstack = True
        overlay = imp.get_overlay()                        # :454
        if overlay is not None:                            # :455
            self.start_slice = start                       # :456
            self.stop_slice = stop                         # :457
            if imp.image_type == COLOR_RGB:                # :458
                self.proj_image.set_overlay(
                    self.project_rgb_hyperstack_rois(overlay))  # :459
            else:
                self.proj_image.set_overlay(
                    self.project_hyperstack_rois(overlay))      # :461
        IJ.show_progress_index(1, 1)                       # :461

    def do_rgb_projection(self, handle_overlay=None):
        """doRGBProjection() (:232-234) and doRGBProjection(boolean) (:237-242)."""
        if handle_overlay is None:                         # :232-234
            self._do_rgb_projection_stack(image_stack.stack_of(self.imp))
            return
        self._do_rgb_projection_stack(image_stack.stack_of(self.imp))  # :238
        overlay = self.imp.get_overlay()                   # :239
        if handle_overlay and overlay is not None:         # :240
            self.proj_image.set_overlay(
                self.project_rgb_hyperstack_rois(overlay))  # :241

    def _do_rgb_projection_stack(self, stack):
        """doRGBProjection(ImageStack), ZProjector.java:244-288."""
        clip = (self.method == SUM_METHOD
                and self.imp.get_prop("ClipWhenSumming") == "true")  # :245
        channels = channel_splitter.split_rgb_stack(stack, True)     # :246
        red = image_stack.image_of("Red", channels[0])     # :247
        green = image_stack.image_of("Green", channels[1]) # :248
        blue = image_stack.image_of("Blue", channels[2])   # :249
        self.imp.unlock()                                  # :250
        save_imp = self.imp                                # :251
        self.imp = red                                     # :252
        self.color = "(red)"                               # :253
        self.do_inner_projection()                         # :253
        red2 = self.proj_image                             # :254
        self.imp = green                                   # :255
        self.color = "(green)"                             # :256
        self.do_inner_projection()                         # :256
        green2 = self.proj_image                           # :257
        self.imp = blue                                    # :258
        self.color = "(blue)"                              # :259
        self.do_inner_projection()                         # :259
        blue2 = self.proj_image                            # :260
        w, h, d = red2.width, red2.height, red2.stack_size()  # :261
        if self.method == SD_METHOD or (self.method == SUM_METHOD and not clip):  # :262
            rpixels = red2.plane()                         # :271
            gpixels = green2.plane()                       # :272
            bpixels = blue2.plane()                        # :273
            max_val = 0.0                                  # :266
            rmax = float_processor.find_min_and_max(rpixels)[1]  # :267
            if rmax > max_val:
                max_val = rmax
            gmax = float_processor.find_min_and_max(gpixels)[1]  # :268
            if gmax > max_val:
                max_val = gmax
            bmax = float_processor.find_min_and_max(bpixels)[1]  # :269
            if bmax > max_val:
                max_val = bmax
            with np.errstate(divide="ignore", invalid="ignore"):
                scale = np.float32(255.0 / max_val)        # :270
                rpixels *= scale                           # :275
                gpixels *= scale                           # :276
                bpixels *= scale                           # :277
            red2.reset_min_and_max()                       # :279
            green2.reset_min_and_max()                     # :279
            blue2.reset_min_and_max()                      # :279
        merge = rgb_stack_merge.RGBStackMerge()            # :282
        if clip:                                           # :283
            merge.set_scale_when_converting(False)         # :284
        stack2 = merge.merge_stacks(
            w, h, d,
            image_stack.stack_of(red2),
            image_stack.stack_of(green2),
            image_stack.stack_of(blue2),
            True,
        )                                                  # :285
        self.imp = save_imp                                # :286
        self.proj_image = image_stack.image_of(self.make_title(), stack2)  # :287

    def do_hs_rgb_projection(self, rgb_imp):
        """doHSRGBProjection, ZProjector.java:523-531."""
        stack = image_stack.stack_of(rgb_imp)              # :524
        stack2 = image_stack.Stack(stack.width, stack.height, None)  # :525
        for i in range(self.start_slice, self.stop_slice + 1):       # :526
            stack2.add_slice_processor(stack.get_processor(i))       # :527
        self.start_slice = 1                               # :528
        self.stop_slice = stack2.size()                    # :529
        self._do_rgb_projection_stack(stack2)              # :530

    def do_average_float_projection(self, imp):
        """doAverageFloatProjection, ZProjector.java:655-681 — double sum, ignoring NaNs."""
        w, h = imp.width, imp.height                       # :657-658
        sum_arr = np.zeros((h, w), dtype=np.float64)       # :662
        count = np.zeros((h, w), dtype=np.int32)           # :663
        for z in range(self.start_slice, self.stop_slice + 1, self.increment):  # :664
            c, z_pos, t = imp.position_from_index(z)       # :665
            plane = imp.plane(c, z_pos, t).astype(np.float32)  # :668
            valid = ~np.isnan(plane)                       # :669
            sum_arr[valid] += plane[valid].astype(np.float64)  # :670
            count[valid] += 1                              # :671
        with np.errstate(divide="ignore", invalid="ignore"):
            out = (sum_arr / count).astype(np.float32)     # :678
        return self._float_image(out)                      # :660, :679-680

    def project_stack_rois(self, overlay):
        """projectStackRois, ZProjector.java:398-412."""
        if overlay is None:                                # :399
            return None
        overlay2 = overlay.create()                        # :400
        for r in overlay.to_array():                       # :403
            s = r.position                                 # :404
            roi = r.clone()                                # :405
            if (self.start_slice <= s <= self.stop_slice) or s == 0:  # :406
                roi.set_position(s)                        # :407
                overlay2.add(roi)                          # :408
        return overlay2                                    # :411

    def project_rgb_hyperstack_rois(self, overlay):
        """projectRGBHyperStackRois, ZProjector.java:467-487."""
        if overlay is None:                                # :468
            return None
        frames = self.proj_image.n_frames                  # :469
        t1 = self.imp.position[2]                          # :470
        overlay2 = overlay.create()                        # :471
        for r in overlay.to_array():                       # :474
            c = r.c_position()                             # :475
            z = r.z_position() if r.hyperstack_position else 0  # :476
            t = r.t_position()                             # :477
            roi = r.clone()                                # :478
            if (self.start_slice <= z <= self.stop_slice) or z == 0 or c == 0 or t == 0:  # :479
                if frames == 1 and t != t1 and t != 0:     # :480
                    continue                               # :481
                roi.set_position(t)                        # :482
                overlay2.add(roi)                          # :483
        return overlay2                                    # :486

    def project_hyperstack_rois(self, overlay):
        """projectHyperStackRois, ZProjector.java:490-521."""
        if overlay is None:                                # :491
            return None
        t1 = self.imp.position[2]                          # :492
        channels = self.proj_image.n_channels              # :493
        slices = 1                                         # :494
        frames = self.proj_image.n_frames                  # :495
        overlay2 = overlay.create()                        # :496
        size = channels * slices * frames                  # :499
        for r in overlay.to_array():                       # :500
            c = r.c_position()                             # :501
            z = r.z_position()                             # :502
            t = r.t_position()                             # :503
            roi = r.clone()                                # :504
            if size == channels:                           # :505
                if (self.start_slice <= z <= self.stop_slice
                        and t == t1) or c == 0:            # :506
                    roi.set_position(c)                    # :507
                    overlay2.add(roi)                      # :508
            elif size == frames * channels:                # :511
                if self.start_slice <= z <= self.stop_slice:  # :512
                    roi.set_position(c, 1, t)              # :513
                elif z == 0:                               # :514
                    roi.set_position(c, 0, t)              # :515
                else:                                      # :516
                    continue
                overlay2.add(roi)                          # :517
        return overlay2                                    # :520

    def _slice(self, n):
        """`stack.getPixels(n)` — one plane by its one-based stack index.

        Returned as **float32**, because every `RayFunction.projectSlice` overload
        widens to float on the way in (`:714-727` and the three beside it) and doing
        it here keeps the accumulators from re-widening per operand. `StandardDeviation`
        widens again to double, which is what it does in ij1 too (`:835`).
        """
        c, z, t = self.imp.position_from_index(n)
        return self.imp.plane(c, z, t).astype(np.float32)

    def do_median_projection(self):
        """doMedianProjection, ZProjector.java:618-643.

        The one method with no `RayFunction`, because a median needs every slice at
        once rather than a running accumulator — so this is also the one that holds
        the whole stack in float32.

        **The output type is the asymmetric one.** `ip2` is a float processor
        throughout and is converted back only `if (imp.getBitDepth()==8)`
        (`:639-640`), so 16-bit in gives 32-bit float out. `convertToByte(false)` is
        *without* scaling — a straight clamp of the float values, not a range
        rescale.

        `IJ.showProgress` runs per **row** here (`:632`) rather than per slice,
        throttled to about 30 updates by `inc = Math.max(height/30, 1)` (`:630`).
        Reproduced as those same 30 calls: the work is one sort rather than a row
        loop, so the progress is emitted around it instead of inside it.

        **`convertToByte(false)` ROUNDS, AND THIS TRUNCATED.** `:639-640` reaches
        `TypeConverter.convertFloatToByte`'s unscaled arm, which is
        `ByteProcessor.setPixels(0, fp)` — `value = fPixels[i] + 0.5f`, clamped to
        `[0, 255]`, then `(byte)value` (`ByteProcessor.java:1268-1278`). So it is
        round-half-up in **float32** followed by a truncating cast, the same rule
        `make_output_plane` already carries for the other five methods, and it was a plain
        `np.clip(...).astype` here until [#368](https://github.com/aseeber/PyFiji/issues/368).
        The two rules agree on every median of an **odd** count, because that median is one
        of the samples and a byte sample is an integer; they disagree on half the pixels of
        an even one, where `(a+b)/2f` ends in `.5`. `grouped-z-project-reference.tsv`'s `t6`
        rows at group sizes 2 and 6 are where it showed, and its 1 and 3 are why nothing
        earlier caught it.

        `(byte)Float.NaN` is **0** in Java and neither clamp fires on a NaN — named rather
        than coded, because this arm is gated on an 8-bit input whose every median is a mean
        of values in `[0, 255]`.

        **THE DISPLAY RANGE OF A 32-BIT MEDIAN IS THE SOURCE'S, NOT THE MEDIAN'S**, and
        that is one line of ij1 nobody wrote. `ip2` is `slices[0].duplicate()` (`:625`) and
        `convertToFloat()` on a `FloatProcessor` **returns the same object** — so for a
        32-bit input the output processor is a duplicate of a processor
        `ImageStack.getProcessor` has already called `setMinAndMax` on, and `putPixelValue`
        clears nothing. The projection therefore displays under the first slice's range. For
        a 16-bit input `convertToFloat` builds a *new* `FloatProcessor`, which has never been
        through `setMinAndMax` and so rescans on every read
        ([#414](https://github.com/aseeber/PyFiji/issues/414)'s finding) — which is why #35
        measured *"the median plane's own"* on the team's 16-bit stack and why that reading,
        stated generally in `_image`, was true of every input this repo had until a float
        stack was projected.
        """
        imp = self.imp
        IJ.show_status("Calculating median...")            # :619
        # :621-624. Filled in place rather than `np.stack`ed from a list: the list
        # and the stack would both be 837 MB for this fixture, and `median_of` sorts
        # this array in place afterwards, so one allocation is the whole cost.
        indices = range(self.start_slice, self.stop_slice + 1, self.increment)
        planes = np.empty((self.slice_count, imp.height, imp.width),
                          dtype=np.float32)
        for i, n in enumerate(indices):
            planes[i] = self._slice(n)
        height = imp.height
        inc = max(height // 30, 1)                         # :630
        for y in range(0, height, inc):                    # :631-632
            IJ.show_progress_index(y, height - 1)
        out = median_of(planes, imp.bit_depth() == 32)     # :636
        if imp.bit_depth() == 8:                           # :639-640
            # `ByteProcessor.setPixels(0, fp)`, `ByteProcessor.java:1272-1277`.
            value = out + np.float32(0.5)
            np.clip(value, np.float32(0), np.float32(255), out=value)
            out = value.astype(np.uint8)                   # `(byte)`, toward zero
        IJ.show_progress_index(1, 1)                       # :641
        projected = self._image(out)                       # :642
        if imp.bit_depth() == 32:
            # `:625`'s duplicate carries a range and this is where it survives to — see the
            # docstring. Not `_image`'s business: every other method here builds its output
            # from a `FloatProcessor` of its own.
            projected.set_display_range(*imp.display_range())
        return projected

    def make_output_image(self, f, ptype):
        """makeOutputImage, ZProjector.java:550-586 — the input's type restored.

        `oip.resetMinAndMax()` (`:579`) is the line that makes the projection's
        display range its **own** data range rather than the source stack's: the
        imported stack shows 244..2966 and its max projection shows 255..2966.
        ij1's own comment says why it is called on non-byte processors too.
        """
        return self._image(make_output_plane(f, ptype))

    def _float_image(self, f):
        """SUM's and SD's exit: the `FloatProcessor` itself, `fp.resetMinAndMax()`
        first (`:363`, `:367`)."""
        return self._image(f)

    def _image(self, plane):
        """`new ImagePlus(makeTitle(), oip)` plus the reset the callers all do.

        The reset is `resetMinAndMax` on the *processor* in ij1, before the
        `ImagePlus` exists; PyFiji keeps the display range on the image, so it moves
        one line later and lands on the same numbers. Median is the exception that
        proves it is not decoration: `doMedianProjection` never calls
        `resetMinAndMax`, and the measured range is still the median plane's own
        (251..2964) rather than slice 1's (246..2964) — `FloatProcessor` recomputes
        it lazily. Measured on the fixture, because reading `setProcessor2` says
        neither.

        **The call is a no-op here**, and that is the same lazy recompute one layer
        down: `ImagePlus.display_range` already falls back to the plane's own min and
        max when no range has been set (`image_plus.py:617-659`), so a fresh image
        reports the reset's answer without the reset. Mutation testing showed it —
        deleting the line killed nothing, including the eight byte-for-byte cases.
        Kept because ij1 has it and because the fallback is per pixel type: an
        `ImagePlus` that had been *given* a range would need it.
        """
        imp = ImagePlus.from_array(self.make_title(), plane)
        imp.reset_display_range()
        return imp

    def make_title(self):
        """makeTitle, ZProjector.java:606-616.

        Ends in `WindowManager.makeUniqueName` (`:615`), so a second Max projection
        of the same stack is `MAX_<name>-1` rather than replacing the first — which
        `docs/wayfinder/zproject-reference.tsv`'s two extra cases record.
        """
        prefix = TITLE_PREFIXES[self.method] if 0 <= self.method < 6 else "AVG_"
        return WindowManager.make_unique_name(prefix + self.imp.title)

#: `IJ_Props.txt`'s `stacks12`, and the props file gives it **no argument** — one of the two rows
#: of the seventeen whose value is a bare class name with nothing in parentheses. So `run("")` is
#: the live path and `arg == ""` is what gates the `show` (`ZProjector.java:179`): a non-empty
#: argument means a caller wants the projection without a window.
MENU_ROWS = {"Z Project...": ""}                          # stacks12
MENU_COMMAND = ZProjector
