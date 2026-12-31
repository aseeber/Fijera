"""TRANSCRIPTION — ij/plugin/filter/GaussianBlur.java, the whole class.

`Process ▸ Filters ▸ Gaussian Blur...` (`IJ_Props.txt`'s `filters02`, no argument), and
the seven `ImageProcessor.blurGaussian(double)` calls
[smFRETanalyzer](https://github.com/aseeber/PyFiji/issues/78) makes. Reference:
`docs/wayfinder/gaussian-blur-reference.tsv`, 544 rows measured from ij1 1.54p itself;
findings in `docs/wayfinder/gaussian-blur.md` (#87).

THE TIGHTEST PAIR IN THE SET, WHICH IS WHY THERE IS NO SUBSTITUTION QUESTION
===========================================================================

`ImageProcessor.blurGaussian(sigma)` (`ImageProcessor.java:2883-2888`) is `resetRoi()`,
then `GaussianBlur.blurGaussian(this, sigma)` (`:164`), which computes

    double accuracy = (ip instanceof ByteProcessor||ip instanceof ColorProcessor)?0.002:0.0002;

and calls the four-argument `blurGaussian(ip, sigmaX, sigmaY, accuracy)`. The menu row's
`run(ImageProcessor)` at `:132-137` computes **that same expression, character for
character**, and calls the same method. So this row's build is also the implementation of
all seven of the plugin's calls, and `scipy.ndimage.gaussian_filter` is not a candidate:
its kernel is not this kernel, its edge rule is not this edge rule, and it does not
accumulate in float32. The `door` group of the reference is what turns that from a source
reading into an assertion — five entry points, one answer.

**The row runs, and one arm of it is named.** `GaussianBlur implements
ExtendedPlugInFilter`, so a click goes through `PlugInFilterRunner` — built at #106 — and
`showDialog`'s `GUI.newNonBlockingDialog` resolves to the plain `GenericDialog` this repo
has had since #86, which [#145](https://github.com/aseeber/PyFiji/issues/145) measured
rather than assumed. What the row still refuses is `IJ.setupDialog`, and only with a stack
in front of it; `MENU_ROWS` below carries the whole of that reasoning.

~~*"The row itself still refuses ... `executer.MECHANISM_GAPS` carries the label"*~~ until
#153. Three false sentences at `:25-30`, and **the file's own correction was already at
`:1057`**, in the `#:` block above `MENU_ROWS` — a thousand lines down, and the same file.
That is the shape this docstring is now the specimen for: `MECHANISM_GAPS`
is the live answer, a second copy of it is prose, and the two moved apart at #145 without
anything going red. `tools/claim_audit.py`'s row gate is what goes red now, and it found
this sentence through `MENU_ROWS` rather than through any label the sentence names.

FLOAT32 IS THE WHOLE OF THE FIDELITY PROBLEM
============================================

Every pixel of the answer comes out of `convolveLine`'s

    float result = input[i]*kern0;
    for (int k=1; k<kRadius; k++)
        result += kern[k] * (input[i-k] + input[i+k]);

in Java `float`, so each `+` and each `*` rounds to 24 bits **in that order**. A float64
accumulation of the same kernel is a different number, and `wide32` (1e7 beside 1.0) is
the specimen that says so — not because float32 cannot hold `1e7 + 1` (it can, the ulp
there is exactly 1.0) but because it cannot hold `1e7 + 0.2`, and a *weighted* term is a
fraction of a count.

So this transcription **vectorises across lines and never across the accumulation**. The
outer loop of every one of ij1's three line kernels is over *lines* — rows for the x
pass, columns for the y pass — and lines are independent, which is why ij1 hands them to
`Prefs.getThreads()` workers. numpy gets that loop; the loops *inside* a line stay loops,
because reordering them would change the arithmetic. Where a within-line loop is
uniform in `i` (`convolveLine`'s middle region, `upscaleLine`) the `i` loop is vectorised
too, which is safe for the same reason: the per-element operation order is unchanged.

The `threads` group of the reference is the control for that claim, not an argument for
it: the same blur at 1, 2, 3 and 8 threads comes back byte-identical, so a
single-threaded transcription is measuring the same function.

NO `ImageProcessor`, SO THE ROI AND THE SNAPSHOT ARE ARGUMENTS
=============================================================

[ADR 0007](../../../docs/adr/0007-image-data-model.md) put an axis-labelled numpy core
under `ImagePlus` instead of a processor object, and `#86` added
`image_processor.Plane` — the pixels plus the four fields a *coercion* reads. `Plane`
says of itself that it has *"no ROI, no mask, no snapshot"*, and this class needs two of
those three. Rather than widen `Plane` (which would put a mutable roi on a frozen value
object shared by four blitter paths), they travel as keyword arguments, the way
`maximum_finder.find_maxima` takes its roi and mask:

    roi        `ip.getRoi()`, an `(x, y, width, height)` tuple. **`None` means the full
               image**, which is what `resetRoi()` leaves behind and what
               `ImageProcessor.blurGaussian(sigma)` therefore always passes.
    snapshot   `ip.getSnapshotPixels()`, an array of the plane's own dtype, or `None`.
               `blurGaussian` takes one itself when `!calledAsPlugin`; the menu row
               leaves it to `PlugInFilterRunner` and **throws** without one, which is
               `NullSnapshot` below and four measured rows.

THE MASK IS ABSENT AND SAYS SO
==============================

`setup` returns `SUPPORTS_MASKING`, which asks `PlugInFilterRunner` to restore the
pixels inside a non-rectangular roi's bounding box but outside the roi itself.
`GaussianBlur` never looks at the mask — `blur1Direction` reads only `getRoi()` — so the
masking is entirely the runner's, and with no runner there is nothing here to build.
`resetOutOfRoi` is the part the filter does itself, and it is about the rows *above and
below* the rectangle, which the runner would not have touched.

THE ONE THING THAT CANNOT BE REPRODUCED IS NOT A GAP IN THE TRANSCRIPTION
========================================================================

Which of two NaNs comes out of `a + b` is the only part of Java's float arithmetic the
JLS leaves open (*"the result is a NaN"*), and on x86 the answer is the operand that
happened to be in the destination register. **ij1 gives both answers for the same
expression**, which is what settled this: on the `nanline` case of the reference's
`lines` group, `result += kern[k]*v` with `result` holding `0xffc00000` and the term
holding `0x7fc0dead` comes out as `0x7fc0dead` at output index 6 and as `0xffc00000` at
index 9. One method, one line of source, one run — so the payload is a property of the
JIT's register allocation and not of the algorithm.

That means every attempt to reproduce it is pinning a JIT artefact, and two were tried
before this was understood: swapping the numpy operands (which fixed `convolveLine` and
broke `upscaleLine`) and applying *"the first operand's NaN wins"* explicitly (which
matched at index 9 and not at index 6). The arithmetic below is therefore written the way
it reads, and `--compare` excludes `out_md5`/`probe` from exactly the rows whose *own*
output carries more than one distinct NaN payload — a rule, not a list, so a future
specimen is covered by it. Those rows are still asserted on the NaN **count**, on every
finite pixel, and on a digest that canonicalises the payloads.

Twelve of 544 rows, all `nan32` or `nanline`. #89's `0.0/0.0` finding is the same shape
one level down:
a NaN's *bits* are the platform's, so a reference row that depends on them is measuring
the platform.

WHAT IS NOT HERE
================

* **`showDialog`** — a `GenericDialog` with a preview checkbox and a `DialogListener`,
  reached only through `PlugInFilterRunner`. `NotTranscribed`, by name.
* **The progress bar's 110 ms sampling.** `blur1Direction` checks
  `System.currentTimeMillis()` every 32 lines and calls `IJ.showProgress` if more than
  110 ms have passed (`:290-297`), so *which* fractions are reported is a property of how
  fast the machine is. The `pass`/`nPasses` arithmetic around it is deterministic and is
  transcribed; the sampling is named here and left out. See §7 of the findings.
* **`sigmaScaled`** is transcribed but needs an `ImagePlus` for its calibration, so
  `run` refuses rather than guessing when asked for it without one.
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, NO_THRESHOLD
from pyfiji.ij1.shortfall import NotTranscribed as _CommandNotTranscribed

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `Double.MAX_VALUE`, `makeGaussianKernel`'s seed for the edge-correction slope
#: (`:527`). A sentinel rather than a bound: the first candidate always beats it.
DOUBLE_MAX = 1.7976931348623157e308

#: `blur1Direction`'s two local constants, `:224-225`. `MIN_DOWNSCALED_SIGMA` is a
#: `double` and `UPSCALE_K_RADIUS` an `int`, and both appear in the *decision* to
#: downscale as well as in the arithmetic that follows it.
UPSCALE_K_RADIUS = 2
MIN_DOWNSCALED_SIGMA = 4.0

#: `setup`'s base return value, `:47` — `DOES_ALL|SUPPORTS_MASKING|KEEP_PREVIEW`.
#: `SNAPSHOT` is added conditionally; see `GaussianBlur.setup`. The bits are
#: `plugin_filter`'s, which exists because #89 wrote one of them down wrong.
SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING
               | plugin_filter.KEEP_PREVIEW)

#: `sigmaS`/`sigmaScaledS`, `:39-40` — the static pair `showDialog` remembers between
#: invocations, which is why a fresh `GaussianBlur()` starts at sigma 2 and not 0. Kept
#: as module state for the same reason `maximum_finder.EXCLUDE_ON_EDGES` is: a static
#: that a dialog writes is a static a later call reads, and hiding that behind a default
#: argument would make the coupling invisible.
SIGMA_S = 2.0
SIGMA_SCALED_S = False


class NotTranscribed(_CommandNotTranscribed):
    """A branch of ij1 that is deliberately not built, naming what it would need.

    Subclasses `shortfall.NotTranscribed` for the reason
    `maximum_finder.NotTranscribed` gives at length: `Executer.run` re-raises a shortfall
    by identity, so a same-named sibling would be filed as an ij1 exception report
    instead. Reachable as of #106 — `Gaussian Blur...`'s click now gets as far as
    `show_dialog`, which is where this is raised.
    """


class NullSnapshot(RuntimeError):
    """ij1's own `NullPointerException` out of `resetOutOfRoi`, reproduced on purpose.

    `blurGaussian:177-178` snapshots only when `!calledAsPlugin`, and `:190-191` then
    calls `resetOutOfRoi`, which does `System.arraycopy(snapshot, ...)` with the
    `getSnapshotPixels()` it was never given. So the *menu row's* own `run(ip)`, handed a
    processor with an interior roi and no snapshot, throws — and does so after having
    already blurred the pixels.

    Four rows of the reference's `roi` group are that throw, measured rather than
    reasoned about. Raised as its own class so `--compare` can match ij1's `THREW`
    against a transcription instead of against an accident: any *other* exception from
    this module is a bug and propagates.
    """


# `make_gaussian_kernel` is pure in its arguments and the blur paths ask for the same few
# `(sigma, accuracy, max_radius)` thousands of times. Bounded; cleared when full.
_KERNEL_CACHE: dict = {}


def _ieee_div(a: float, b: float) -> float:
    """Java's `double / double`, which is IEEE 754 and does not raise.

    Python's `/` raises `ZeroDivisionError` where Java returns an infinity or a NaN, and
    `make_gaussian_kernel` reaches it: `-0.5*i*i/sigma/sigma` at `sigma == 0` is
    `0.0/0.0`. That call is legal — `makeGaussianKernel` is public and the guard that
    keeps a zero sigma away from it is one level up in `blurFloat` — so the reference has
    44 rows at `sigma == 0` and a transcription that raised there would be answering a
    different question.

    numpy's float64 division is the IEEE one; the `errstate` suppresses the warning
    rather than the value, exactly as `float_processor.java_float` does for the
    float32 overflow that Java also permits.
    """
    # A nonzero divisor is the overwhelming case and plain double division is already
    # IEEE there (overflow gives an infinity, a NaN operand gives that NaN, nothing
    # raises), so it skips the `errstate` enter/exit that dominated this function. A zero
    # divisor still goes through numpy so the sign bit of the resulting NaN is numpy's.
    b = float(b)
    if b != 0.0:
        return float(a) / b
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.float64(a) / np.float64(b))


def accuracy_for(image_type: int) -> float:
    """`(ip instanceof ByteProcessor||ip instanceof ColorProcessor)?0.002:0.0002`.

    Written twice in ij1 — `:132-133` in the menu row's `run` and `:163` in the
    two-argument `blurGaussian` — and #78's pair check is that the two spellings are the
    same expression. One function here, so they cannot drift.

    **`COLOR_256` goes with `GRAY8`**, and that is the one thing a reader gets wrong: an
    8-bit image with a colour LUT is still a `ByteProcessor`, so it takes the *coarse*
    0.002 accuracy. The test is on the class, not on how the pixels are displayed.
    """
    if image_type in (GRAY8, COLOR_256, COLOR_RGB):
        return 0.002
    return 0.0002


# ---------------------------------------------------------------------------
# The three kernels. All arithmetic is `double` and every store is a `(float)`,
# exactly where ij1 puts the cast — which is the only reason a float32 kernel
# convolved in float32 lands on ij1's bytes.
# ---------------------------------------------------------------------------

def make_gaussian_kernel(sigma: float, accuracy: float, max_radius: int):
    """`makeGaussianKernel`, GaussianBlur.java:518-556 — and every branch matters.

    Returns `(kernel, running_sum)`, two float32 arrays of length `kRadius`.
    `kernel[i]` is one side of a normalised Gaussian; `running_sum[i]` is the sum over
    every kernel value beyond `i`, *including the ones a clamped radius never computed*,
    which is what lets `convolveLine` replace the out-of-image tail with one
    multiplication by the edge pixel.

    Four branches, and the reference's `kernel` group sweeps all of them over 11 sigmas
    x 4 accuracies x 4 maximum radii:

      * **`maxRadius` is raised to 50 before it is used** (`:520`), *"too small maxRadius
        would result in inaccurate sum"*. So a 5-pixel-wide line still gets a 50-radius
        budget, and `tiny8` is the specimen that reaches it.
      * **The edge correction is guarded by `kRadius > 3`** (`:524`) as well as by
        `kRadius < maxRadius`. Below sigma ~0.5 the kernel is too short to correct, so
        the raw exponential is what convolves — the discontinuity at the cutoff the
        correction exists to remove is simply there.
      * **The correction walks *down* from the periphery and breaks on the first
        increase** (`:525-533`), so `r` ends either at the break or at `kRadius/2`, and
        the value of `r` decides how many entries get replaced by the polynomial.
      * **The normalisation has two arms** (`:538-544`): a clamped radius cannot be
        summed honestly, so ij1 uses the analytic `sigma*sqrt(2*PI)` instead. That is the
        arm every `maxradius=5` and `maxradius=50` row at a large sigma takes, and it
        makes the kernel deliberately *not* sum to one over its computed part.

    `sigma == 0` gives an all-NaN kernel — `-0.5*0*0/0/0` is `0.0/0.0` — and the reference
    records it, because the guard that makes it unreachable is one level up in
    `blurFloat` (`:206-211`) and a transcription that special-cased it here would have
    moved the guard.
    """
    # Keyed on the argument *types* too: a float32 sigma does its arithmetic in float32
    # under NumPy 2, so `2`, `2.0` and `np.float32(2)` are not the same question. Zero
    # (either sign) and NaN are never cached. Callers get copies; the function is public.
    # Avoid unqualified `.clear()`/`.copy()` method calls here so `port_barrier` does not
    # resolve them by name to refusing ij1 methods.
    global _KERNEL_CACHE
    cacheable = sigma == sigma and accuracy == accuracy and sigma != 0
    if cacheable:
        key = (type(sigma), sigma, type(accuracy), accuracy, type(max_radius), max_radius)
        if key in _KERNEL_CACHE:
            hit0, hit1 = _KERNEL_CACHE[key]
            return np.array(hit0, copy=True), np.array(hit1, copy=True)
    # `(int)Math.ceil(sigma*Math.sqrt(-2*Math.log(accuracy)))+1`, :519
    k_radius = int(math.ceil(sigma * math.sqrt(-2 * math.log(accuracy)))) + 1
    if max_radius < 50:                                             # :520
        max_radius = 50
    if k_radius > max_radius:                                       # :521
        k_radius = max_radius
    kernel = np.zeros(k_radius, dtype=np.float32)
    running = np.zeros(k_radius, dtype=np.float32)
    for i in range(k_radius):                                       # :523
        # `-0.5*i*i/sigma/sigma` — `((-0.5*i)*i)/sigma)/sigma`, left to right in double,
        # then one `(float)` on the way into the array. Both divisions go through
        # `_ieee_div` because a zero sigma is a legal argument here.
        arg = _ieee_div(_ieee_div(-0.5 * i * i, sigma), sigma)
        kernel[i] = np.float32(math.exp(arg) if arg == arg else arg)

    r = k_radius
    if k_radius < max_radius and k_radius > 3:                      # :524
        sqrt_slope = DOUBLE_MAX                                     # :525
        while r > k_radius // 2:                                    # :527
            r -= 1                                                  # :528
            a = math.sqrt(float(kernel[r])) / (k_radius - r)         # :529
            if a < sqrt_slope:                                      # :530
                sqrt_slope = a
            else:
                break                                               # :533
        for r1 in range(r + 2, k_radius):                           # :534
            # `(kRadius-r1)*(kRadius-r1)` is **int** arithmetic before it meets the
            # slope, and the two multiplications by `sqrtSlope` are separate — so this
            # is `((n*n) * s) * s` and not `n*n*(s*s)`.
            kernel[r1] = np.float32((k_radius - r1) * (k_radius - r1)
                                    * sqrt_slope * sqrt_slope)      # :535

    if k_radius < max_radius:                                       # :538
        total = float(kernel[0])                                    # :539
        for i in range(1, k_radius):
            # `2*kernel[0][i]` is a **float** multiplication that then widens into the
            # double accumulator, not a double one.
            total += float(np.float32(2) * kernel[i])                # :541
    else:
        total = sigma * math.sqrt(2 * math.pi)                       # :543

    rsum = 0.5 + 0.5 * float(kernel[0]) / total                      # :545
    for i in range(k_radius):                                        # :546
        v = float(kernel[i]) / total                                 # :547
        kernel[i] = np.float32(v)                                    # :548
        rsum -= v                                                    # :549
        running[i] = np.float32(rsum)                                # :550
    if cacheable:
        if len(_KERNEL_CACHE) >= 1024:
            _KERNEL_CACHE = {}
        _KERNEL_CACHE[key] = (np.array(kernel, copy=True), np.array(running, copy=True))
    return kernel, running


def make_downscale_kernel(unit_length: int) -> np.ndarray:
    """`makeDownscaleKernel`, GaussianBlur.java:373-388 — `final static private`.

    Three `unitLength` long, centred on `unitLength*3/2` (**integer** division, so the
    centre of an even-length kernel is off by half a sample), two quadratic pieces:
    `0.75-x*x` out to x = 1/2 and `0.125+0.5*(x-1)*(x-2)` beyond it. Each is divided by
    `unitLength` so the kernel sums to one.

    **Index 0 is not always written.** The second loop stops at `(unitLength*3+1)/2`, so
    for an even `unitLength` the lowest index is never assigned and stays at Java's
    array-initialisation zero — the reference records `00000000` there for every even
    unit and a non-zero value for every odd one, which is why this is a measured row
    rather than a symmetry to assume.

    Reached by reflection in the reference because it is private; nothing in ij1's public
    surface exposes it, and rebuilding it in the generator would have measured the
    generator.
    """
    mid = unit_length * 3 // 2                                      # :374
    kernel = np.zeros(3 * unit_length, dtype=np.float32)            # :375
    for i in range(0, unit_length // 2 + 1):                        # :376
        x = i / unit_length                                         # :377
        v = np.float32((0.75 - x * x) / unit_length)                 # :378
        kernel[mid - i] = v                                         # :379
        kernel[mid + i] = v                                         # :380
    for i in range(unit_length // 2 + 1, (unit_length * 3 + 1) // 2):   # :382
        x = i / unit_length                                         # :383
        v = np.float32((0.125 + 0.5 * (x - 1) * (x - 2)) / unit_length)  # :384
        kernel[mid - i] = v                                         # :385
        kernel[mid + i] = v                                         # :386
    return kernel


def make_upscale_kernel(unit_length: int) -> np.ndarray:
    """`makeUpscaleKernel`, GaussianBlur.java:406-421 — `final static private`.

    Four `unitLength` long, the convolution of four unit squares: `2/3 - x*x*(1-x/2)`
    inside one downscaled pixel and `(2-x)^3/6` outside it. Index 0 is set to zero
    explicitly (`:409`) and then never touched, because the kernel runs over `[-2, +2)`
    and the closed end is not in the array.

    Not normalised to one and not meant to be: `upscaleLine` applies four taps whose
    weights already sum to `unitLength`, and the division happened in the downscale.
    """
    kernel = np.zeros(4 * unit_length, dtype=np.float32)            # :407
    mid = 2 * unit_length                                           # :408
    kernel[0] = 0                                                   # :409
    for i in range(unit_length):                                    # :410
        x = i / unit_length                                         # :411
        v = np.float32(2. / 3. - x * x * (1 - 0.5 * x))              # :412
        kernel[mid + i] = v                                         # :413
        kernel[mid - i] = v                                         # :414
    for i in range(unit_length, 2 * unit_length):                   # :416
        x = i / unit_length                                         # :417
        v = np.float32((2. - x) * (2. - x) * (2. - x) / 6.)          # :418
        kernel[mid + i] = v                                         # :419
        kernel[mid - i] = v                                         # :420
    return kernel


# ---------------------------------------------------------------------------
# The three line kernels. Each takes a 2-D `(nlines, length)` float32 array in
# place of ij1's `(pixels, pixel0, pointInc)` triple: ij1 walks one line with a
# stride, and the stride is exactly what a numpy view expresses. See the module
# docstring on why the *inner* loops stay loops.
# ---------------------------------------------------------------------------

def convolve_lines(inp: np.ndarray, out: np.ndarray, kernel, read_from: int,
                   read_to: int, write_from: int, write_to: int) -> None:
    """`convolveLine`, GaussianBlur.java:466-509, over every line at once.

    `inp` and `out` have shape `(nlines, length)`. IJ1's left-edge loop runs from
    `write_from` up to `first_part = min(len(kernel[0]), length)` before the next loop
    checks `write_to` (:475-490). A narrow ROI near the left edge can therefore write
    past `write_to`. The full write slice is `out[:, write_from:max(first_part, write_to)]`.

    `read_from` and `read_to` describe which part of the input the caller filled.
    IJ1 always reads `first` and `last` from the ends of the cache array (:469-470).
    When `readFrom > 0`, the caller leaves element 0 of the cache at zero. IJ1 weights
    that zero by `kernSum` as though it were the edge pixel. The `roi` group measures
    this effect, described in §5 of the findings.

    Three regions, and they are three regions rather than one because the out-of-image
    rule (*"out-of-image pixels have a value equal to the nearest edge pixel"*) is
    expressed as a **running sum**: instead of adding `first` once per missing tap, ij1
    adds `kernSum[i]*first` once. The middle region has no missing taps and so no such
    term, which is why it is worth its own loop.

    The two edge regions differ in two characters, and both are transcribed:

        region 1 (:480)   result += kernSum[i]*first;            unconditional
        region 3 (:499)   if (i<kRadius) result += kernSum[i]*first;
        region 1 (:481)   if (i+kRadius>length)  ...             strictly greater
        region 3 (:500)   if (i+kRadius>=length) ...             or equal

    So a pixel at exactly `i+kRadius == length` picks up the `last` term in region 3 and
    not in region 1. The regions are disjoint, so only one of the two rules ever applies
    to a given pixel.

    **The two edge regions are deliberately not factored together**, though eight of their
    lines are the same. ij1 writes them out, the difference between them is those four
    characters, and a shared helper with two flags would put the finding in a parameter
    list. The mutation pass then showed the difference is not observable at all — see the
    findings doc's §10 — which is a reason to keep the two spellings visible rather than to
    merge them: the *reason* they agree is a property of the kernel's normalisation, not of
    the code.
    """
    n_lines, length = inp.shape                                     # :468
    if n_lines == 0 or length == 0:
        return
    kern, kern_sum = kernel
    kern = np.ascontiguousarray(kern, dtype=np.float32)
    kern_sum = np.ascontiguousarray(kern_sum, dtype=np.float32)
    use_native = (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and inp.dtype == np.float32
        and out.dtype == np.float32
        and inp.ndim == 2
        and out.ndim == 2
        and inp.strides[0] % 4 == 0
        and inp.strides[1] % 4 == 0
        and out.strides[0] % 4 == 0
        and out.strides[1] % 4 == 0
        # Keep NumPy's NaN payload selection for both pixels and edge weights.
        and not np.isnan(kern).any()
        and not np.isnan(kern_sum).any()
        and not np.isnan(inp).any()
    )
    # The native loop saves each line for exact in-place writes, which is only
    # safe without a snapshot when rows are disjoint (e.g. C-contiguous).
    # Broadcast/zero-stride or shifted views can overwrite later lines.
    if np.may_share_memory(inp, out) and not (use_native and inp is out and inp.flags.c_contiguous):
        inp = np.array(inp, copy=True, order="C")
    if use_native:
        _fijera_accel.gaussian_blur_lines(
            inp, out, kern, kern_sum, int(write_from), int(write_to),
        )
        return
    kern0 = kern[0]                                                 # :454
    k_radius = len(kern)                                            # :457
    first_part = k_radius if k_radius < length else length          # :458

    # L2-resident line tiling with preallocated `out=` buffers (0-ULP bit-exact float32 order).
    tile = 32 if n_lines > 32 else n_lines
    with np.errstate(invalid="ignore", over="ignore"):
        for r0 in range(0, n_lines, tile):
            r1 = r0 + tile if r0 + tile < n_lines else n_lines
            inp_t = inp[r0:r1]
            out_t = out[r0:r1]
            first = inp_t[:, 0:1]                                   # :451
            last = inp_t[:, length - 1:length]                      # :452
            i = write_from                                          # :462

            # --- region 1: while the sum would include pixels < 0, :463-473
            if first_part > i:
                result = inp_t[:, i:first_part] * kern0             # :464
                result += kern_sum[i:first_part] * first            # :465
                t0 = max(i, length - k_radius + 1)
                if t0 < first_part:
                    result[:, t0 - i:] += (
                        kern_sum[length - first_part:length - t0][::-1] * last)
                v = np.empty_like(result)
                for k in range(1, k_radius):                        # :467
                    v[:] = 0.0                                      # :468
                    l0 = i if i >= k else k                         # :469
                    if l0 < first_part:
                        v[:, l0 - i:] += inp_t[:, l0 - k:first_part - k]
                    r1_e = first_part if first_part <= length - k else length - k  # :470
                    if r1_e > i:
                        v[:, :r1_e - i] += inp_t[:, i + k:r1_e + k]
                    v *= kern[k]
                    result += v                                     # :471
                out_t[:, i:first_part] = result                     # :473
                i = first_part

            # --- region 2: only pixels within the line, the easy case, :475-481
            i_end_inside = (length - k_radius) if (length - k_radius) < write_to else write_to
            if i_end_inside > i:                                    # :476
                result = inp_t[:, i:i_end_inside] * kern0           # :477
                tmp = np.empty_like(result)
                for k in range(1, k_radius):                        # :478
                    np.add(
                        inp_t[:, i - k:i_end_inside - k],
                        inp_t[:, i + k:i_end_inside + k],
                        out=tmp,
                    )
                    tmp *= kern[k]
                    result += tmp                                   # :479
                out_t[:, i:i_end_inside] = result                   # :480
                i = i_end_inside

            # --- region 3: while the sum would include pixels >= length, :482-493
            if write_to > i:
                result = inp_t[:, i:write_to] * kern0               # :483
                h1 = write_to if write_to < k_radius else k_radius  # :484
                if h1 > i:
                    result[:, :h1 - i] += kern_sum[i:h1] * first
                t0 = max(i, length - k_radius)                      # :485
                if t0 < write_to:
                    result[:, t0 - i:] += (
                        kern_sum[length - write_to:length - t0][::-1] * last)
                v = np.empty_like(result)
                for k in range(1, k_radius):                        # :486
                    v[:] = 0.0                                      # :487
                    l0 = i if i >= k else k                         # :488
                    if l0 < write_to:
                        v[:, l0 - i:] += inp_t[:, l0 - k:write_to - k]
                    r1_e = write_to if write_to <= length - k else length - k  # :489
                    if r1_e > i:
                        v[:, :r1_e - i] += inp_t[:, i + k:r1_e + k]
                    v *= kern[k]
                    result += v                                     # :490
                out_t[:, i:write_to] = result                       # :492


def downscale_lines(lines: np.ndarray, cache: np.ndarray, kernel: np.ndarray,
                    reduce_by: int, unscaled0: int, length: int,
                    new_length: int) -> None:
    """`downscaleLine`, GaussianBlur.java:340-357, over every line at once.

    Writes `cache`, which is `(nlines, new_length)`. Reads `lines`, clamping every index
    to the line's own ends — ij1's `pixels[p<pixel0 ? pixel0 : (p>pLast ? pLast : p)]`,
    which is the out-of-image rule again.

    **The accumulation order into `cache` is the whole of this method's subtlety**, and
    it is why the loop runs from `-1` to `new_length` inclusive rather than over the
    cache's own indices. Each output element is touched three times, in this order:

        cache[j]  = sum2   at xout = j-1      an assignment, so no clearing is needed
        cache[j] += sum1   at xout = j
        cache[j] += sum0   at xout = j+1

    Every index in `[0, new_length)` is assigned before it is added to, which is what
    lets ij1 reuse one `cache1` array for every line a thread handles without clearing
    it — and what lets this reproduce the same float32 rounding by doing the writes in
    the same order.

    The three sums come from one pass over the input, each against a different third of
    the kernel: ij1's own comment says the alternative *"accesses each pixel in the
    pixels array 3 times, more cache misses"*, and the commented-out equivalent is still
    in the file below `:359`. The two are not bit-identical — they sum in different
    orders — so the live one is the one transcribed.
    """
    # `p` walks continuously across the whole `xout` loop, so the input index is a
    # closed form of (xout, x) rather than a running variable: at `xout == -1, x == 0`
    # ij1 starts at `unscaled0 - reduceBy*3/2` (**integer** division, `:341`) and then
    # advances one input pixel per inner step.
    base = unscaled0 - reduce_by * 3 // 2                           # :341
    xout_count = new_length + 2
    sum0 = np.zeros((lines.shape[0], xout_count), dtype=np.float32)  # :345
    sum1 = np.zeros((lines.shape[0], xout_count), dtype=np.float32)
    sum2 = np.zeros((lines.shape[0], xout_count), dtype=np.float32)
    p_base = base + np.arange(xout_count) * reduce_by
    with np.errstate(invalid="ignore", over="ignore"):
        for x in range(reduce_by):                                  # :346
            p = np.clip(p_base + x, 0, length - 1)
            v = lines[:, p]                                         # :347
            sum0 = sum0 + v * kernel[x + 2 * reduce_by]             # :348
            sum1 = sum1 + v * kernel[x + reduce_by]                 # :349
            sum2 = sum2 + v * kernel[x]                             # :350
        if new_length > 0:
            cache[:, :] = sum2[:, :new_length]                      # :354
            cache[:, :] = cache + sum1[:, 1:new_length + 1]         # :353
            cache[:, :] = cache + sum0[:, 2:new_length + 2]         # :352


def upscale_lines(cache: np.ndarray, lines: np.ndarray, kernel: np.ndarray,
                  reduce_by: int, unscaled0: int, write_from: int,
                  write_to: int) -> None:
    """`upscaleLine`, GaussianBlur.java:394-403, over every line at once.

    Four taps per output pixel, summed **left to right**: Java evaluates
    `a + b + c + d` as `((a+b)+c)+d`, and in float32 that is not the same number as any
    other grouping. The tap indices are integer arithmetic on `xout - unscaled0`, which
    is positive for every reachable `xout` (`unscaled0` is `readFrom - 3*reduceBy`), so
    the `/` is a floor and the `%` is non-negative — which matters, because Java's `/`
    truncates toward zero and would differ from a floor for a negative numerator.
    """
    xout = np.arange(write_from, write_to)
    t = xout - unscaled0 + reduce_by - 1
    xin = t // reduce_by                                            # :396
    x = reduce_by - 1 - t % reduce_by                               # :397
    with np.errstate(invalid="ignore", over="ignore"):
        r = cache[:, xin - 2] * kernel[x]                           # :398
        r = r + cache[:, xin - 1] * kernel[x + reduce_by]           # :399
        r = r + cache[:, xin] * kernel[x + 2 * reduce_by]           # :400
        r = r + cache[:, xin + 1] * kernel[x + 3 * reduce_by]       # :401
        lines[:, xout] = r                                          # :398


def reset_out_of_roi(pixels: np.ndarray, snapshot, roi, radius: int) -> None:
    """`resetOutOfRoi`, GaussianBlur.java:565-582 — `public static`, and it is a copy.

    The x pass processes `ceil(5*sigmaY)` extra lines above and below the roi rectangle,
    because the y pass will need them; this puts them back. `PlugInFilterRunner` restores
    what is inside the bounding rectangle and outside a non-rectangular roi, and nothing
    at all outside the rectangle — hence a method here.

    **Only the roi's own columns are restored** (`roi.width` per row), not the whole row,
    because those are the only columns the x pass wrote.

    Raises `NullSnapshot` where ij1 raises `NullPointerException`: see that class.
    """
    x0, y0_roi, w, h = roi
    if snapshot is None:
        raise NullSnapshot(
            "resetOutOfRoi reads getSnapshotPixels(), and blurGaussian only takes a "
            "snapshot when !calledAsPlugin — the menu row leaves it to "
            "PlugInFilterRunner")
    height = pixels.shape[0]
    y0 = y0_roi - radius                                            # :569
    if y0 < 0:                                                      # :570
        y0 = 0
    pixels[y0:y0_roi, x0:x0 + w] = snapshot[y0:y0_roi, x0:x0 + w]    # :571-572
    y_end = y0_roi + h + radius                                     # :573
    if y_end > height:                                              # :574
        y_end = height
    pixels[y0_roi + h:y_end, x0:x0 + w] = snapshot[y0_roi + h:y_end, x0:x0 + w]


class GaussianBlur:
    """`GaussianBlur implements ExtendedPlugInFilter, DialogListener`.

    The instance state ij1 carries, and every field is here for a reason a caller can
    see: `sigma`/`sigma_scaled` are what the dialog would have set, `called_as_plugin`
    decides who takes the snapshot, and `n_passes`/`pass_` are the progress bar's.
    """

    def __init__(self, sigma: float | None = None, sigma_scaled: bool | None = None,
                 called_as_plugin: bool = False, imp=None):
        #: `:41-44` — the instance fields are initialised **from the statics**, which is
        #: why a fresh instance blurs by 2.0 rather than by 0.
        self.sigma = SIGMA_S if sigma is None else sigma
        self.sigma_scaled = SIGMA_SCALED_S if sigma_scaled is None else sigma_scaled
        self.imp = imp
        #: `:47` — a **field** in ij1, and `setup` mutates it rather than returning a
        #: local, which is why `showDialog:105` can hand `IJ.setupDialog` a conditional
        #: `SNAPSHOT` it never computed itself. #145 needed the field for that one line.
        self.flags = SETUP_FLAGS
        self.has_scale = False                                       # :49
        self.n_passes = 2                                            # :50
        self.n_channels = 1                                          # :51
        self.pass_ = 0                                               # :52
        self.no_progress = False                                     # :53
        #: `:54` — set by `showDialog`, so a *plugin* leaves it false and a *menu row*
        #: sets it true. The one field that changes whether `blurGaussian` throws.
        self.called_as_plugin = called_as_plugin
        #: The fractions `showProgress` computed, in order. ij1 hands these to
        #: `IJ.showProgress`; kept as a list because the arithmetic is deterministic and
        #: worth asserting even though the 110 ms sampling above it is not.
        self.progress: list[float] = []

    # -------------------------------------------------------------- the row's own
    def setup(self, arg: str, imp) -> int:
        """`setup`, GaussianBlur.java:63-71 — and `SNAPSHOT` is **conditional**.

            if (roiRect.y > 0 || roiRect.y+roiRect.height < imp.getDimensions()[1])
                flags |= SNAPSHOT;

        So the filter asks for a snapshot only when there are rows *above or below* the
        roi for `resetOutOfRoi` to put back. A roi that spans the full height gets no
        snapshot flag — and `blurGaussian`'s own `hasRoi` test agrees with it, because
        that one also looks only at the height.

        `getDimensions()[1]` is the height. Read that way rather than `getHeight()` in
        ij1, and transcribed as the height for the same reason: they are the same number.
        """
        self.imp = imp
        self.flags = flags = SETUP_FLAGS
        if imp is not None and imp.roi is not None:
            # `getBoundingRect()` is the **integer** rectangle, so `roi.y`/`roi.height`
            # and not `roi.bounds`, which is the subpixel form and is `None` for a
            # rectangle anyway (`roi.Roi`'s docstring).
            roi = imp.roi
            if roi.y > 0 or roi.y + roi.height < imp.dimensions()[1]:
                flags |= plugin_filter.SNAPSHOT
        self.flags = flags
        return flags

    def show_dialog(self, imp, command, pfr):
        """`showDialog`, GaussianBlur.java:75-104 — **built by #145**, and the guard is why.

        This refused until #145 and named `GUI.newNonBlockingDialog`. What the reading
        missed is that the factory has an **else-arm**: `Prefs.nonBlockingFilterDialogs`
        is bit 12 of `options2`, ij1's own default sets bit 1 alone, and the team's file
        says `prefs.options2=2` — so `GUI.newNonBlockingDialog(command, imp)` returns
        `new GenericDialog(title)`, which is the dialog PyFiji has built since #86.
        `gui.new_non_blocking_dialog` is the guard, with all three of its conjuncts and
        the non-blocking arm as a named absence; its docstring lists the six behavioural
        differences between the arms and why none of them can reach a cell.

        Two things happen before the dialog and both are macro compatibility:

          * **`nChannels` comes off the processor, not the ImagePlus** (`:79`), so an RGB
            image reports 3 and `setNPasses(1)` (`:80`) turns into `n_passes == 6`.
          * **`radius=` is rewritten to `sigma=`** (`:81-86`) and `sigma` is then divided
            by 2.5 on the way out (`:100`). A pre-1.38u macro said `radius`, meaning 2.5
            sigma, so the two halves are one rule split across the method — and the
            division is guarded by `oldMacro`, not by the presence of `sigma=`.

        Then `:96-99`: `sigmaS`/`sigmaScaledS` are updated **only when `options` is
        `None`**, which is ij1's own "interactive use" test — a macro leaves the remembered
        defaults alone. `IJ.register` (`:102`) has nothing to do here for the reason
        `image_math.ImageMath.setup` gives.

        The return is `IJ.setupDialog(imp, flags)` (`:103`), so a click with a stack in
        front refuses by name at the *Process all N images?* box and a single image runs —
        see `ij.setup_dialog`, which is also the arm the reference recorded.
        """
        from pyfiji.ij1 import gui, image_processor, macro
        from pyfiji.ij1.ij import setup_dialog

        global SIGMA_S, SIGMA_SCALED_S

        self.called_as_plugin = True                                  # :76
        options = macro.get_options()                                 # :77
        old_macro = False                                             # :78
        self.n_channels = image_processor.get_n_channels(imp.processor())   # :79
        self.set_n_passes(1)                                          # :80
        if options is not None and "radius=" in options:              # :81-86
            old_macro = True
            macro.set_options(options.replace("radius=", "sigma="))
        gd = gui.new_non_blocking_dialog(command, imp)                 # :86
        self.sigma = abs(self.sigma)                                   # :87
        gd.add_numeric_field("Sigma (Radius):", self.sigma, 2)         # :88
        # `:89-94`. The test is on the **plural** form, so an uncalibrated image — whose
        # `unit` is the singular `"pixel"` — reads `"pixels"` and gets no checkbox. That is
        # what both of ADR 0014's specimens are, so `hasScale` is false in every recorded
        # cell and `sigmaScaled` is force-cleared at `:93`.
        if imp.calibration is not None and imp.calibration.get_units() != "pixels":
            self.has_scale = True
            gd.add_checkbox(f"Scaled Units ({imp.calibration.get_units()})",
                            self.sigma_scaled)
        else:
            self.sigma_scaled = False                                 # :93
        gd.add_preview_checkbox(pfr)                                  # :95
        gd.add_dialog_listener(self)                                   # :96
        gd.show_dialog()                                               # :97
        if gd.was_canceled:                                            # :98
            return plugin_filter.DONE
        if options is None:                                            # :99-102
            SIGMA_S = self.sigma
            SIGMA_SCALED_S = self.sigma_scaled
        if old_macro:                                                  # :103
            self.sigma /= 2.5
        # `IJ.register(this.getClass())` at `:104` protects the two statics above from the
        # garbage collector; module state outlives the process here.
        return setup_dialog(imp, self.flags)                           # :105

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged`, GaussianBlur.java:107-115 — and it **vetoes**.

            sigma = gd.getNextNumber();
            if (sigma < 0 || gd.invalidNumber()) return false;
            if (hasScale) sigmaScaled = gd.getNextBoolean();
            return true;

        Returning false is what `notifyListeners` walks: it disables the OK button and the
        preview checkbox and skips every later listener, the runner included
        (`GenericDialog.java:1852-1857`). So a negative sigma is not clamped the way
        `MaximumFinder`'s tolerance is (`:160`) — it stops the dialog being OK-able at all,
        and `:87`'s `Math.abs` is therefore only ever reached by a *macro* value or by the
        remembered static.

        **`hasScale` and not `imp.calibration`**, because the field records whether the
        checkbox was added: reading a boolean the dialog does not hold would take the next
        checkbox's value or raise, and the two disagree exactly when the calibration
        changed under a live dialog.
        """
        self.sigma = gd.get_next_number()                              # :108
        if self.sigma < 0 or gd.invalid_number:                        # :109-110
            return False
        if self.has_scale:                                             # :111-112
            self.sigma_scaled = gd.get_next_boolean()
        return True                                                    # :114

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses`, GaussianBlur.java:117-120 — `2 * nChannels * nPasses`.

        The factor of two is the two filter directions and `nChannels` is 3 for RGB, so
        the runner's *"one pass per slice"* becomes six for an RGB stack slice. Progress
        only; no pixel depends on it.
        """
        self.n_passes = 2 * self.n_channels * n_passes
        self.pass_ = 0

    def show_progress(self, show: bool) -> None:
        """`showProgress(boolean)`, GaussianBlur.java:589-591 — `noProgress = !show`.

        `ImageProcessor.blurGaussian(sigma)` calls this with `false` (`:2886`), so none
        of the plugin's seven calls report progress at all.
        """
        self.no_progress = not show

    def _show_progress(self, percent: float) -> None:
        """`showProgress(double)`, GaussianBlur.java:584-588.

        `percent = (pass + percent)/nPasses` then `IJ.showProgress(percent)`. The
        division by `nPasses` is why a filter that under-reports its pass count reports
        a fraction above one; ij1's `ProgressBar` clamps, this records.
        """
        if self.no_progress:
            return
        self.progress.append((self.pass_ + percent) / self.n_passes)

    # -------------------------------------------------------------- the doors
    def run(self, plane, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, GaussianBlur.java:128-137 — the menu row's own arm.

        `mask` is `plugin_filter_runner`'s keyword and is **unread**, which is ij1's own
        arrangement: `blurGaussian:176-193` names `getRoi()` three times and `getMask()`
        never, and `SUPPORTS_MASKING` in `SETUP_FLAGS` makes the *runner* put the pixels
        outside an irregular shape back afterwards (`processOneImage:271-275`). Accepted
        rather than omitted because the contract is the runner's and a filter that refused
        the keyword could not be clicked — #145 is where that stopped being hypothetical.

            double sigmaX = sigmaScaled ? sigma/imp.getCalibration().pixelWidth : sigma;
            double sigmaY = sigmaScaled ? sigma/imp.getCalibration().pixelHeight : sigma;
            double accuracy = (ip instanceof ByteProcessor || ...) ? 0.002 : 0.0002;
            Rectangle roi = ip.getRoi();
            blurGaussian(ip, sigmaX, sigmaY, accuracy);

        **`Rectangle roi` at `:135` is assigned and never read** — dead in ij1 and absent
        here rather than kept as a comment-shaped stub. The roi that matters is the one
        `blurGaussian` reads back off the processor, which is this method's `roi`
        argument.

        `sigmaScaled` divides by the calibration, so a scaled sigma on an anisotropic
        image is the one way the two axes differ without a caller asking for it.

        **AND IT CLEARS THE IMAGE'S THRESHOLD, WHICH IS HALF THIS ROW'S RECORDED CELL.**
        `img.thr=none` is one of the two keys in `command-effects.tsv`'s `Gaussian Blur...`
        cell, on **both** specimens, and it does not come from the runner: the precondition
        sets `thr=51-199` on A and `61259-62009` on B, min never equals max, so
        `PlugInFilterRunner:123`'s `resetBinaryThreshold` is a no-op (its guard is
        `minThreshold==maxThreshold && lutUpdateMode==NO_LUT_UPDATE`,
        `ImageProcessor.java:835-838`). It comes from **`setPixels(int, FloatProcessor)`**,
        which `blurGaussian:187` calls once per channel and which ends `setMinAndMax(...)`
        in three of its four overrides — and each of those three clears the threshold:

            ByteProcessor.java:471    `minThreshold = NO_THRESHOLD;`  inline, last line
            ShortProcessor.java:276   `resetThreshold();`
            FloatProcessor.java:132   `resetThreshold();`  (and `:141`, via resetMinAndMax)
            ColorProcessor            **no setMinAndMax at all** — see `set_pixels`

        `Multiply...` and `Divide...` are the control, and it is a controlled comparison
        already sitting inside the committed reference: same runner, same precondition,
        flags differing only in `PARALLELIZE_STACKS`, `ip.multiply()` writing in place
        instead of through `setPixels` — and their cells carry **no `img.thr` term**. So
        the mechanism is `setPixels`' trailing `setMinAndMax` and nothing else.

        **It lands on the `ImagePlus` because ADR 0007 put the threshold there.** `Plane`
        is frozen and carries no threshold ([ADR 0007](docs/adr/0007-image-data-model.md)),
        so the assignment cannot live in `image_processor.set_pixels` where ij1's is; it
        lives here, in the method that holds the `ImagePlus`. `plugin_filter_runner.py:447`
        already records `:123` as a named absence and that stays true — the two are
        different lines with the same effect, and only one of them fires on this data.
        A `blur_gaussian` called with a bare `Plane` and no `ImagePlus` cannot do it, which
        is the one case this seam cannot cover and `ImageProcessor.blurGaussian`'s own
        callers are all of them.
        """
        if self.sigma_scaled:
            if self.imp is None:
                # `GaussianBlur.java:132-133`: `sigma / imp.getCalibration().pixelWidth`
                # throws `NullPointerException` when `imp == null`; Python transcribes
                # the null-image dereference as `AttributeError` (cf. `new_image.py`).
                raise AttributeError(
                    "'NoneType' object has no attribute 'calibration' — ij1 throws "
                    "NullPointerException at GaussianBlur.java:132-133 when "
                    "sigmaScaled divides by imp.getCalibration().pixelWidth with no "
                    "ImagePlus (call setup(arg, imp) first)")
            cal = self.imp.calibration
            sigma_x = self.sigma / cal.pixel_width                   # :132
            sigma_y = self.sigma / cal.pixel_height                  # :133
        else:
            sigma_x = sigma_y = self.sigma
        accuracy = accuracy_for(plane.image_type)                    # :135-136
        out = self.blur_gaussian(plane, sigma_x, sigma_y, accuracy, roi=roi,
                                 snapshot=snapshot)                  # :137
        if self.imp is not None and plane.image_type != COLOR_RGB:
            # ByteProcessor.java:471 / ShortProcessor.java:276 / FloatProcessor.java:132,
            # reached from blurGaussian:187's `ip.setPixels(i, fp)`. `maxThreshold` is
            # deliberately left alone: both spellings clear the *minimum* only, and
            # `isThreshold()` reads the minimum, which is what makes the cell `none`.
            self.imp.min_threshold = NO_THRESHOLD
        return out

    def blur(self, plane, radius: float, roi=None, snapshot=None):
        """`blur(ip, radius)`, GaussianBlur.java:145-152 — `@Deprecated`, and still live.

            Rectangle roi = ip.getRoi();
            if (roi.height!=ip.getHeight() && ip.getMask()==null)
                ip.snapshot();
            blurGaussian(ip, 0.4*radius, 0.4*radius, 0.01);

        `0.4*radius` is the pre-1.38r radius convention — 2.5 sigma — and `0.01` is a
        hard-coded accuracy coarser than either of the two the modern doors compute. So
        this door is a *different filter*, not a different spelling of the same one, and
        the `deprec` group of the reference records it.

        The snapshot condition differs from `blurGaussian`'s in one term: it also asks
        `getMask()==null`, so a non-rectangular roi gets no snapshot here on the grounds
        that the runner will have taken one. PyFiji has no mask
        (`maximum_finder` says the same of its own), so the mask is `None` and the
        condition reduces to the height test — recorded rather than silently dropped.
        """
        from pyfiji.ij1 import image_processor

        height = plane.pixels.shape[0]
        if roi is not None and roi[3] != height:                     # :147
            if snapshot is None:
                plane, snapshot = image_processor.snapshot(plane)     # :148
        return self.blur_gaussian(plane, 0.4 * radius, 0.4 * radius, 0.01, roi=roi,
                                  snapshot=snapshot)                 # :149

    def blur_gaussian(self, plane, sigma_x: float, sigma_y: float | None = None,
                      accuracy: float | None = None, roi=None, snapshot=None):
        """`blurGaussian`, GaussianBlur.java:160-166 **and** :175-194 in one method.

        The two-argument form is three lines::

            public void blurGaussian(ImageProcessor ip, double sigma) {
                double accuracy = (ip instanceof ByteProcessor||...)?0.002:0.0002;
                blurGaussian(ip, sigma, sigma, accuracy);
            }

        so a Python default of `sigma_y = sigma_x` and `accuracy = accuracy_for(...)`
        *is* that overload rather than an approximation of it — which is what lets one
        method serve both of the doors #78's pair check is about.

        The four-argument body, `:175-194`:

          * **`hasRoi` tests the height and never the width** (`:176`). So a full-height
            column selection is not a roi as far as the snapshot and `resetOutOfRoi` are
            concerned — while `blur1Direction` still restricts what it *writes* to the
            roi's columns. Both halves are measured; `roi` group, third shape.
          * `nPasses` is recomputed only `if (nPasses<=1)` (`:179`), and a fresh instance
            has 2, so the line is unreachable except after `setNPasses(0)`.
          * **The channel loop reuses one FloatProcessor** (`:181-188`). For a
            `FloatProcessor` source `toFloat` returns *the processor itself*, so the blur
            is in place and `setPixels` finds the arrays identical; for the other three it
            is a converted copy. That difference is what makes a 32-bit image's display
            range come back **post-blur** and a 16-bit image's **pre-blur** — see
            `image_processor.set_pixels`.
          * `Thread.currentThread().isInterrupted()` twice (`:183`, `:186`), which is the
            preview being retyped. Nothing here can be interrupted; absent.

        Returns the `Plane` — mutated pixels in place, as ij1 does, but the display range
        is a field of a frozen value object, so the return value is where it arrives.
        """
        from pyfiji.ij1 import image_processor

        if sigma_y is None:                                          # :164-165
            sigma_y = sigma_x
        if accuracy is None:
            accuracy = accuracy_for(plane.image_type)                # :163

        height, width = plane.pixels.shape
        full = (0, 0, width, height)
        rect = full if roi is None else tuple(roi)
        has_roi = rect[3] != height and sigma_x > 0 and sigma_y > 0   # :176
        if has_roi and not self.called_as_plugin:                    # :177
            if snapshot is None:
                # **Not a copy — `snapshot()` fixes a 16- or 32-bit processor's display
                # range as a side effect**, and that is what decides whether the range
                # this call reports is the pre-blur or the post-blur one. See
                # `image_processor.snapshot`.
                plane, snapshot = image_processor.snapshot(plane)     # :178
        if self.n_passes <= 1:                                       # :179
            self.n_passes = (image_processor.get_n_channels(plane)
                             * (2 if sigma_x > 0 and sigma_y > 0 else 1))
        fp = None
        out = plane
        for i in range(image_processor.get_n_channels(plane)):       # :181
            fp = image_processor.to_float(out, i, fp)                 # :182
            self.blur_float(fp, sigma_x, sigma_y, accuracy, roi=rect)  # :184
            out = image_processor.set_pixels(out, i, fp)              # :187
        if has_roi:                                                  # :189
            reset_out_of_roi(out.pixels, snapshot, rect,
                             int(math.ceil(5 * sigma_y)))            # :190
        return out

    def blur_float(self, fp, sigma_x: float, sigma_y: float, accuracy: float,
                   roi=None):
        """`blurFloat`, GaussianBlur.java:205-212 — two directions, one asymmetry.

            if (sigmaX > 0)
                blur1Direction(ip, sigmaX, accuracy, true, (int)Math.ceil(5*sigmaY));
            if (sigmaY > 0)
                blur1Direction(ip, sigmaY, accuracy, false, 0);

        **The x pass is told about `sigmaY`** — its `extraLines` is `ceil(5*sigmaY)`,
        the reach of the *other* direction's kernel — and the y pass gets zero, because
        by then the extra lines have served their purpose. So a roi'd blur is not
        symmetric in the two axes even when the sigmas are equal, and swapping the two
        calls would change the answer.

        A sigma of exactly 0 skips its direction entirely, which is the guard that keeps
        `make_gaussian_kernel`'s all-NaN `sigma == 0` kernel unreachable from here.
        """
        rect = roi if roi is not None else (0, 0, fp.pixels.shape[1],
                                            fp.pixels.shape[0])
        if sigma_x > 0:                                               # :206
            self.blur_1_direction(fp.pixels, sigma_x, accuracy, True,
                                  int(math.ceil(5 * sigma_y)), rect)  # :207
        if sigma_y > 0:                                               # :209
            self.blur_1_direction(fp.pixels, sigma_y, accuracy, False, 0, rect)
        return fp

    def blur_1_direction(self, pixels: np.ndarray, sigma: float, accuracy: float,
                         x_direction: bool, extra_lines: int, roi) -> None:
        """`blur1Direction`, GaussianBlur.java:221-317 — the arithmetic of the class.

        ij1 walks one line at a time with `(pixel0, pointInc, lineInc)`; a numpy view
        expresses that stride directly, so the x pass works on `pixels` and the y pass on
        `pixels.T` — a **view**, so the writes land in the same buffer. Everything below
        is then in "line coordinates" and the two directions share one body, exactly as
        ij1's do.

        The downscale decision, `:243-248`:

            doDownscaling = sigma > 2*MIN_DOWNSCALED_SIGMA + 0.5      -- i.e. > 8.5
            reduceBy = min((int)floor(sigma/MIN_DOWNSCALED_SIGMA), length)

        Both bounds are measured: the reference sweeps sigma at **8.5 and 8.6** so the
        `>` is pinned rather than assumed, and `tiny8` is 5 pixels wide so the `length`
        clamp is reached. Downscaling is not an approximation of the direct path — it is
        a different filter that ij1 corrects for by shrinking sigma (`:253-255`,
        subtracting the 1/3 and 1/4 variances the two resamplings add), and the two paths
        do not agree to the last bit. That is why the reference sweeps across the
        boundary instead of near it.

        The one thing here that is *not* ij1's structure: the cache arrays. ij1 allocates
        `cache1`/`cache2` **per thread** and reuses them across every line that thread
        handles, so their elements outside `[readFrom, readTo)` keep whatever the
        previous line left — and, for the non-downscaled path, keep the zeros the array
        was created with, because nothing ever writes there. This allocates one
        `(nlines, newLength)` cache and zeroes it, which agrees with ij1 wherever the
        stale values are unread. `upscaleLine`'s taps provably never reach `cache2[0]`
        or its last element; if they did, the `sweep` group's large sigmas would
        disagree, which is the check that claim gets rather than an argument.
        """
        lines_all = pixels if x_direction else pixels.T
        height, width = pixels.shape
        length = width if x_direction else height                    # :230
        line_from_a = (roi[1] if x_direction else roi[0]) - extra_lines   # :233
        line_from = 0 if line_from_a < 0 else line_from_a            # :234-236
        line_to_a = ((roi[1] + roi[3] if x_direction else roi[0] + roi[2])
                     + extra_lines)                                  # :237
        line_bound = height if x_direction else width                # :239
        line_to = line_bound if line_to_a > line_bound else line_to_a
        write_from = roi[0] if x_direction else roi[1]                # :241
        write_to = (roi[0] + roi[2]) if x_direction else (roi[1] + roi[3])   # :242

        do_downscaling = sigma > 2 * MIN_DOWNSCALED_SIGMA + 0.5       # :245
        reduce_by = (min(int(math.floor(sigma / MIN_DOWNSCALED_SIGMA)), length)
                     if do_downscaling else 1)                        # :246-248
        # `sigma*sigma/(reduceBy*reduceBy) - 1./3. - 1./4.` — the downscale contributes a
        # variance of 1/3 and the upscale 1/4, both in downscaled pixels, and all three
        # add to the sigma the caller asked for.
        sigma_gauss = (math.sqrt(sigma * sigma / (reduce_by * reduce_by)
                                - 1. / 3. - 1. / 4.)
                       if do_downscaling else sigma)                  # :253-255
        max_length = (((length + reduce_by - 1) // reduce_by
                       + 2 * (UPSCALE_K_RADIUS + 1)) if do_downscaling
                      else length)                                    # :256-258
        gauss_kernel = make_gaussian_kernel(sigma_gauss, accuracy, max_length)
        k_radius = len(gauss_kernel[0]) * reduce_by                   # :260
        read_from = 0 if write_from - k_radius < 0 else write_from - k_radius   # :261
        read_to = length if write_to + k_radius > length else write_to + k_radius
        new_length = (((read_to - read_from + reduce_by - 1) // reduce_by
                       + 2 * (UPSCALE_K_RADIUS + 1)) if do_downscaling
                      else length)                                    # :264-266
        unscaled0 = read_from - (UPSCALE_K_RADIUS + 1) * reduce_by     # :267
        downscale_kernel = make_downscale_kernel(reduce_by) if do_downscaling else None
        upscale_kernel = make_upscale_kernel(reduce_by) if do_downscaling else None

        if line_to > line_from:
            lines = lines_all[line_from:line_to]
            n = line_to - line_from
            from pyfiji.ij1 import prefs as _prefs
            n_threads = min(8, max(1, int(_prefs.get_threads())))
            if not do_downscaling and n * length >= 256 * 256 and n >= n_threads * 16 and n_threads > 1:
                import concurrent.futures

                band_h = (n + n_threads - 1) // n_threads
                bands = [(b0, min(b0 + band_h, n)) for b0 in range(0, n, band_h)]

                def _blur_band(b0: int, b1: int) -> None:
                    sub_lines = lines[b0:b1]
                    c1 = np.zeros((b1 - b0, new_length), dtype=np.float32)
                    c1[:, read_from:read_to] = sub_lines[:, read_from:read_to]
                    convolve_lines(c1, sub_lines, gauss_kernel, read_from, read_to,
                                   write_from, write_to)

                with concurrent.futures.ThreadPoolExecutor(max_workers=len(bands)) as pool:
                    futs = [pool.submit(_blur_band, b0, b1) for b0, b1 in bands]
                    for fut in futs:
                        fut.result()
            else:
                cache1 = np.zeros((n, new_length), dtype=np.float32)      # :283
                if do_downscaling:
                    cache2 = np.zeros((n, new_length), dtype=np.float32)  # :284
                    downscale_lines(lines, cache1, downscale_kernel, reduce_by,
                                    unscaled0, length, new_length)        # :298
                    convolve_lines(cache1, cache2, gauss_kernel, 0, new_length, 1,
                                   new_length - 1)                        # :299
                    upscale_lines(cache2, lines, upscale_kernel, reduce_by, unscaled0,
                                  write_from, write_to)                   # :300
                else:
                    cache1[:, read_from:read_to] = lines[:, read_from:read_to]   # :303-305
                    convolve_lines(cache1, lines, gauss_kernel, read_from, read_to,
                                   write_from, write_to)                  # :306
        self._show_progress(1.0)                                      # :315
        self.pass_ += 1                                               # :316
        if self.pass_ > self.n_passes:                                # :317
            self.pass_ = 1

#: `Menus.java:214`, no argument — and **`MENU_GAPS` until #145**, where it said
#: *"a non-blocking GenericDialog"* and was wrong about the mechanism rather than about the row.
#:
#: `showDialog` does build a `GUI.newNonBlockingDialog`, and that factory has an **else-arm**
#: (`GUI.java:291-292`) returning the plain `GenericDialog` PyFiji has had since #86. Three
#: conjuncts pick it — `Prefs.nonBlockingFilterDialogs`, a non-null image, a *displayed* image —
#: and the first is bit 12 of `options2`, which ij1's own `defaultOptions` leaves clear and the
#: team's `prefs.options2=2` leaves clear. So the mechanism was never owed; what was owed was
#: reading the second half of a two-line factory. `gui.new_non_blocking_dialog` holds the guard
#: and the six behavioural differences between the arms.
#:
#: **What the row still refuses is `IJ.setupDialog`, and only with a stack in front**
#: (`ij.setup_dialog`) — the *Process all N images?* box, which `IJ.java:1256`'s `stackSize>1`
#: guard keeps out of a single-plane click entirely. That is `image_calculator`'s shape exactly:
#: a working row with one arm named. The reference's own cells were recorded on the macro arm at
#: `IJ.java:1266`, which is transcribed, so the committed digests are reproducible either way.
MENU_ROWS = {"Gaussian Blur...": ""}                      # IJ_Props.txt filters02
MENU_COMMAND = GaussianBlur
