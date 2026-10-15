"""TRANSCRIPTION — ij/process/Blitter.java and its four implementations.

`ij/process/ByteBlitter.java`, `ShortBlitter.java`, `FloatBlitter.java` and
`ColorBlitter.java` are here too. Five files in one module, for the reason
`image_window.py` holds four: `Blitter` is an **interface with 15 constants and one
method**, and each implementation is that one method. A module per file would be four
modules whose whole content is one `switch` and an import of the constants next door.

**And the arithmetic is what makes them one unit rather than four.** Read
`docs/wayfinder/image-calculator.md` first — the four are *not* one loop with a width
substituted, and the differences are the reason [#86](https://github.com/aseeber/PyFiji/issues/86)
measured 910 rows before a line of this was written.

WHERE THE TYPE COERCION IS *NOT*
================================

Nowhere here. Every `copyBits` on a processor converts its source **before** reaching a
blitter, and each converts differently — `byte_processor.copy_bits` and its three
siblings are where that lives. This module assumes both planes already have the
destination's dtype, and two consequences follow:

* **`ByteBlitter`'s `ColorProcessor` arm (`ByteBlitter.java:38-47`) is not transcribed
  and must not be.** It takes `pixels32[i] & 255` — the **blue** byte — where
  `ByteProcessor.copyBits` hands it a source that has already been through
  `convertToByte(true)`, which is the *weighted mean*. Measured side by side:

      ByteProcessor.copyBits(ColorProcessor, COPY)  ->  16, 49    the unweighted mean
      new ByteBlitter(bp).copyBits(cp, COPY)        ->   5, 15    the blue byte

  Image Calculator takes the first, so the arm is live only for a caller that
  constructs a `ByteBlitter` by hand. Transcribing it here would be a branch this
  command cannot reach with a plausible wrong answer waiting in it.
* **`FloatBlitter`'s `if (!(ip instanceof FloatProcessor)) ip = ip.convertToFloat()`
  (`:38-39`) is dead the same way** and harmlessly so: `FloatProcessor.copyBits` has
  already converted, so the test is always false. `ColorBlitter`'s `ByteProcessor` arm
  (`:38-47`) is the third of the three, and it agrees with what
  `ColorProcessor.copyBits` does — but it is still unreachable, because `convertToRGB`
  ran first.

TWO MODES NO CALLER HERE PASSES, AND FOUR DIFFERENT ANSWERS TO THEM
===================================================================

`ImageCalculator.getBlitterMode` (`:290-308`) maps its thirteen operators onto thirteen
of the fifteen constants. `COPY_INVERTED` and `COPY_TRANSPARENT` are the two left over,
and the four blitters disagree about them in a way worth recording rather than building:

    ByteBlitter     COPY_INVERTED inverts (`:64-67`); COPY_TRANSPARENT keeps the
                    destination where the source is `transparent`, a field
                    initialised to 255 (`:10, :68-77`)
    ShortBlitter    both fall through to a **plain copy** — `case COPY: case
                    COPY_INVERTED: case COPY_TRANSPARENT:` share one arm (`:46-49`)
    FloatBlitter    the same three-label arm (`:57-60`)
    ColorBlitter    COPY_TRANSPARENT is handled with COPY (`:56-73`) and
                    COPY_INVERTED reaches the arithmetic loop, where its `case` is a
                    bare `break` (`:88-89`) — so the pixel is **re-packed with alpha
                    forced to 0xff** and otherwise unchanged

Four behaviours for two constants, and the paragraph that used to follow said *"none of
them reachable from this command and none of them in the reference"* and refused all
eight cells: *"`blit` raises for both rather than guessing which of the four a future
caller wants; `Edit ▸ Paste`, `ImageMath` and `Toolbar`'s brush are the callers that
would settle it."*

**One of the eight has a caller now, and it is none of the three that sentence named**
([#407](https://github.com/aseeber/PyFiji/issues/407)).
`SurfacePlotter.makeSurfacePlot:221` is

    ip2.copyBits(ipProfile, ixstart, iystart-ybase, Blitter.COPY_TRANSPARENT);

once per row of the resized selection — 87 times at the shipped `Polygon Multiplier` —
and `ip2` is a `ByteProcessor` on every arm of that method, so the arm it settles is
`ByteBlitter`'s and only `ByteBlitter`'s. `drawAxis:353-362` is the second site and picks
its blitter off the type (`ByteBlitter` or `ColorBlitter`) after a
`setTransparentColor`; it sits below the row's refusal and is named in
`ij1/surface_plotter.py`'s `NOT_TRANSCRIBED` rather than built.

So `BYTE_REFUSED` is `COPY_INVERTED` alone and the other three blitters still refuse
both. The rule that produced the original refusal is unchanged and is what admits this
one: **an arm is built when a row reaches it**, and what expired is the premise that
nothing did. Four behaviours are still four; three of them are still unevidenced.

**`Edit ▸ Paste Control...` was already a door to the *constant* and is not a caller of
the *arm*.** `paste_controller.TRANSFER_MODES` item 3 selects `COPY_TRANSPARENT` into
`Roi.pasteMode`, and the blit that would consume it is `ImagePlus.paste`, which refused
under `a floating paste selection`. A mode a row can select and no row can execute is
not evidence about the arithmetic, which is why that row's comment did not retire this
refusal and `SurfacePlotter`'s did.

**[#527](https://github.com/aseeber/PyFiji/issues/527) built the consumer and moved no
tuple below, which is this paragraph's own rule holding in the harder direction.**
`ImagePlus.paste`'s macro arm is `ip.copyBits(clipboard.getProcessor(), ..., pasteMode)`
(`ImagePlus.java:2979`) with `pasteMode` read straight off `Roi.getCurrentPasteMode()`, so
*Transparent-white* and a 16-, 32-bit or RGB image now meet `SHORT_REFUSED`,
`FLOAT_REFUSED` and `COLOR_REFUSED` at run time instead of at a sentence. That is a mode a
row can select **and** execute — but it still produces no evidence about the arithmetic,
because what it would run is this module's `NotTranscribed` and not ij1's: no committed
cell drives `Paste` with a mode other than `Blitter.COPY` (`command-effects.tsv:95` and
`:96` are one row each and the second moves no key), so the eight cells are reachable and
seven are still unmeasured. An arm is built when a row reaches it, and *reaches* has to
mean a row whose answer somebody has written down.

THE RECTANGLE IS ONE COPY OF FOUR IDENTICAL ONES
================================================

All four blitters open with the same fifteen lines of `java.awt.Rectangle` work, and
`ColorBlitter` differs only in naming its locals `rect1`/`rect2`. `_region` below is
that once. It is the whole of how Image Calculator handles a size mismatch — `small8`
against `a8` writes the top-left 5x4 and leaves the other 28 pixels of the destination
alone — so it is asserted directly rather than only through a digest.

`xSrcBase` and `ySrcBase` are computed in all four and **read in none**: four copies of
one dead local. Named here so a reader of the Java does not go looking for the use.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import float_processor
from pyfiji.ij1.shortfall import NotTranscribed

# ---------------------------------------------------------------------------
# Blitter.java:5-50 — the fifteen modes, in the interface's own order. The value
# is what `ImageCalculator.getBlitterMode` returns and what every `switch` here
# dispatches on, so the numbers are load-bearing and not an enumeration of
# convenience: `Blitter.MULTIPLY` is 5 where `ImageCalculator`'s operator index
# for Multiply is 2.
# ---------------------------------------------------------------------------
COPY = 0                        # :8
COPY_INVERTED = 1               # :11
COPY_TRANSPARENT = 2            # :14
ADD = 3                         # :17
SUBTRACT = 4                    # :20
MULTIPLY = 5                    # :23
DIVIDE = 6                      # :26
AVERAGE = 7                     # :29
DIFFERENCE = 8                  # :32
AND = 9                         # :35
OR = 10                         # :38
XOR = 11                        # :41
MIN = 12                        # :44
MAX = 13                        # :47
COPY_ZERO_TRANSPARENT = 14      # :50

#: The two `ImageCalculator.getBlitterMode` never returns. See the module docstring
#: for the four different things the four blitters do with them.
#:
#: **A claim about `Image ▸ Calculator...`, not about this module** — which is what
#: `tests/test_paste_controller.py::test_this_window_is_the_only_menu_door_to_copy_transparent`
#: has been asserting since #330 and what `BYTE_REFUSED` below now makes visible in the
#: code: this tuple did not move when one of its two modes gained a transcription.
MODES_NOT_REACHED = (COPY_INVERTED, COPY_TRANSPARENT)

#: What **this module** refuses, per blitter. `MODES_NOT_REACHED` above is the pair one
#: command never asks for; this is the pair each of these four functions will not answer,
#: and since [#407](https://github.com/aseeber/PyFiji/issues/407) the two are not the same
#: tuple for `byte_blit`.
#:
#: `SurfacePlotter.makeSurfacePlot:221` reaches `ByteBlitter`'s `COPY_TRANSPARENT` arm
#: once per row of its resized selection, so that cell is measured and built; the other
#: seven have no caller and stay refused. Written as one table rather than as a literal at
#: each of the four call sites so that the next row to reach one moves a single tuple —
#: `paste_controller.TRANSFER_MODES`' reason, applied to a refusal instead of to a widget.
BYTE_REFUSED = (COPY_INVERTED,)
SHORT_REFUSED = MODES_NOT_REACHED
FLOAT_REFUSED = MODES_NOT_REACHED
#: `COLOR_REFUSED` lost `COPY_TRANSPARENT` at
#: [#563](https://github.com/aseeber/PyFiji/issues/563), for `byte_blit`'s own reason one
#: blitter along: `SurfacePlotter.drawAxis:357-362` reaches `ColorBlitter`'s arm whenever
#: the plot has been converted to RGB (`:252-253`, a non-grayscale LUT with
#: *Show Grayscale* ticked), and that became reachable the day `drawString` landed and the
#: three `Draw_Axis` cases came off `surface_plotter_survey.GATED`.
COLOR_REFUSED = (COPY_INVERTED,)

#: `ColorBlitter.java:11` — `private int transparent = 0xffffff`, white, which
#: `setTransparentColor` (`:21-22`) overwrites with `c.getRGB()&0xffffff`. A different
#: default from the byte blitter's below and for the same reason: an index there, a packed
#: RGB here. `SurfacePlotter.drawAxis:358-359` is the one caller that sets it, and it sets
#: it to black or white by `blackFill`.
DEFAULT_TRANSPARENT_RGB = 0xFFFFFF

#: `ByteBlitter.java:10` — `private int transparent = 255`, the field
#: `setTransparentColor` (`:20-22`) writes `ip.getBestIndex(c)` into and the only
#: `COPY_TRANSPARENT` arm reads. A **default**, not a constant: `SurfacePlotter:221` takes
#: it as it stands because `ByteProcessor.copyBits` builds a fresh blitter per call and
#: nothing sets it; `drawAxis:359` is the site that would not.
DEFAULT_TRANSPARENT = 255

#: `java.lang.Integer`'s range, which is what `ShortBlitter`'s MULTIPLY overflows.
_INT32 = 1 << 32
_INT32_MIN = -(1 << 31)


def _wrap_int32(a):
    """Java `int` arithmetic, which numpy's int64 is not.

    Only one arm of one blitter needs it — `ShortBlitter`'s MULTIPLY, where
    `(src&0xffff)*(dst&0xffff)` is an **int** multiply and 65535 squared is
    4,294,836,225. That does not fit, so it wraps negative and the guard on the very
    next line (`if (dst<0) dst = 0`) turns saturation into **zero**. Measured, at
    `(6,0)` of every 16-bit row of the reference: `65535*65535` gives 0 where ADD at
    the same pixel gives 65535, and `32767*65535` — 2,147,418,113, just under 2^31 —
    clamps normally to 65535.

    `ByteBlitter`'s MULTIPLY cannot reach this: 255 squared is 65025. So the two
    integer blitters are not one implementation with a width substituted, and this
    function is the difference.
    """
    return ((np.asarray(a, dtype=np.int64) - _INT32_MIN) % _INT32) + _INT32_MIN


def _region(dst_shape, src_shape, xloc, yloc):
    """The `Rectangle` prologue every blitter opens with, e.g. `ByteBlitter.java:31-54`.

        r1 = new Rectangle(srcWidth, srcHeight);
        r1.setLocation(xloc, yloc);
        r2 = new Rectangle(width, height);
        if (!r1.intersects(r2))
            return;
        ...
        r1 = r1.intersection(r2);

    Returns `(dst_view_slices, src_view_slices)` or `None` for the early return, where
    each is a pair of `slice`s over `[y, x]`.

    The index arithmetic inside the loop is what makes the two views different shapes
    of the same rectangle:

        srcIndex = (y-yloc)*srcWidth + (r1.x-xloc);
        dstIndex = y * width + r1.x;

    — so the source is read at `[y-yloc, r1.x-xloc ...]` and the destination written at
    `[y, r1.x ...]`, with **the source's own width as its stride**. A transcription that
    reshaped the source to the destination's width would agree on every same-size pair
    and disagree on all four `small8` rows.

    `Rectangle.intersects` is `!isEmpty() && !r.isEmpty() && ...`, so a zero-width plane
    returns early — unreachable from `ImageCalculator`, whose inputs are real images.
    """
    dh, dw = dst_shape[:2]
    sh, sw = src_shape[:2]
    # `Rectangle.intersection`, java/awt/Rectangle.java — max of the origins, min of
    # the far corners.
    x0 = max(xloc, 0)
    y0 = max(yloc, 0)
    x1 = min(xloc + sw, dw)
    y1 = min(yloc + sh, dh)
    if x1 <= x0 or y1 <= y0:                       # `!r1.intersects(r2)`
        return None
    dst_view = (slice(y0, y1), slice(x0, x1))
    src_view = (slice(y0 - yloc, y1 - yloc), slice(x0 - xloc, x1 - xloc))
    return dst_view, src_view


def _check_mode(mode, java, refused=MODES_NOT_REACHED):
    """Refuse the modes this blitter has no caller for, by name.

    `refused` is the blitter's own tuple — `BYTE_REFUSED` and its three siblings — and
    defaults to `MODES_NOT_REACHED` so that a fifth blitter added without a tuple refuses
    both rather than silently answering either.
    """
    if mode in refused:
        name = "COPY_INVERTED" if mode == COPY_INVERTED else "COPY_TRANSPARENT"
        raise NotTranscribed(
            f"Blitter.{name} in {java}: ImageCalculator.getBlitterMode "
            "(ImageCalculator.java:290-308) returns thirteen of the fifteen modes and "
            "never this one, and the four blitters answer it four different ways — see "
            "ij1/blitter.py's docstring")


def byte_blit(dst, src, xloc, yloc, mode, transparent=DEFAULT_TRANSPARENT):
    """`ByteBlitter.copyBits`, ByteBlitter.java:25-168, on two uint8 planes.

    `dst` is mutated in place, which is `pixels` being the processor's own array
    (`:17`). The source must already be 8-bit — see the module docstring on why the
    `ColorProcessor` arm above it is absent.

    Every clamp is ij1's, one-sided and on the side ij1 puts it:

        ADD          `if (dst>255) dst = 255`         no lower bound; none needed
        SUBTRACT     `if (dst<0) dst = 0`             no upper bound
        DIFFERENCE   `if (dst<0) dst = -dst`          an absolute value, not a clamp
        MULTIPLY     `if (dst>255) dst = 255`         255*255 = 65025, so no wrap
        DIVIDE       `if (src==0) dst = 255`          **255, not 0** — the one arm a
                                                     reader guesses wrong
        AVERAGE      `((src)+(dst))/2`                integer division, so it truncates

    **AND, OR and XOR read *signed* bytes** — `srcPixels[srcIndex++]&pixels[dstIndex]`
    with no `&255` on either side (`:132-149`). Java sign-extends both to `int`, and the
    low eight bits of the result are the same as the unsigned operation's, so `(byte)`
    puts back exactly what an unsigned spelling would. Transcribed as the unsigned form
    with this note rather than as two sign extensions and a mask that cannot matter.

    **`COPY_TRANSPARENT` is the one arm here that reads a field rather than only the two
    pixels** (`:68-77`, and `transparent` is `:10`). `SurfacePlotter:221` is its caller and
    takes the 255 default, so the pixels a plot keeps are the destination's wherever the
    profile strip is white — which is what `clearAboveProfile` writes above each row's
    silhouette and is the whole of how the plot occludes itself. `drawAxis:359`'s
    `setTransparentColor` is the other spelling and is why this is a parameter.
    """
    _check_mode(mode, "ByteBlitter.java:59-166", BYTE_REFUSED)
    region = _region(dst.shape, src.shape, xloc, yloc)
    if region is None:
        return
    d, s = region
    a = src[s].astype(np.int64)                    # `srcPixels[srcIndex]&255`
    b = dst[d].astype(np.int64)                    # `pixels[dstIndex]&255`
    if mode == COPY:                                                    # :60-63
        out = a
    elif mode == COPY_TRANSPARENT:                                      # :68-77
        out = np.where(a == transparent, b, a)
    elif mode == COPY_ZERO_TRANSPARENT:                                 # :78-87
        out = np.where(a == 0, b, a)
    elif mode == ADD:                                                   # :88-94
        out = np.minimum(a + b, 255)
    elif mode == AVERAGE:                                               # :95-100
        out = (a + b) // 2
    elif mode == SUBTRACT:                                              # :101-107
        out = np.maximum(b - a, 0)
    elif mode == DIFFERENCE:                                            # :108-114
        out = np.abs(b - a)
    elif mode == MULTIPLY:                                              # :115-121
        out = np.minimum(a * b, 255)
    elif mode == DIVIDE:                                                # :122-131
        # `src==0` first, so the division never runs on a zero — the guard is a
        # branch in ij1 and not a mask applied afterwards.
        out = np.where(a == 0, 255, b // np.where(a == 0, 1, a))
    elif mode == AND:                                                   # :132-137
        out = a & b
    elif mode == OR:                                                    # :138-143
        out = a | b
    elif mode == XOR:                                                   # :144-149
        out = a ^ b
    elif mode == MIN:                                                   # :150-157
        out = np.minimum(a, b)
    elif mode == MAX:                                                   # :158-165
        out = np.maximum(a, b)
    else:
        # `switch` with no `default`: an unknown mode leaves every pixel alone.
        return
    dst[d] = (out & 0xFF).astype(np.uint8)         # `(byte)dst`


def short_blit(dst, src, xloc, yloc, mode):
    """`ShortBlitter.copyBits`, ShortBlitter.java:23-144, on two uint16 planes.

    Not `byte_blit` with a wider clamp. Three differences, each measured:

    * **MULTIPLY overflows int32 and the overflow reaches the pixels.** See
      `_wrap_int32`; `if (dst<0) dst = 0` (`:93`) is what turns two bright images
      **black**.
    * **ADD, SUBTRACT and DIFFERENCE all carry both clamps** (`:60-89`) where
      `ByteBlitter` carries one each. Two of the six are unreachable: ADD's
      `if (dst<0)` cannot fire on a sum of two unsigned shorts, and DIFFERENCE's
      `if (dst>65535)` cannot fire on an absolute difference of two. Transcribed
      because they are ij1's lines and inert either way.
    * **DIVIDE's `src==0` arm returns 65535**, not 255 and not 0 (`:101-102`).

    `COPY`, `COPY_INVERTED` and `COPY_TRANSPARENT` share one arm here (`:46-49`) — a
    plain copy for all three. `blit`'s refusal covers the latter two, so the arm this
    reaches is `COPY` alone.
    """
    _check_mode(mode, "ShortBlitter.java:45-142", SHORT_REFUSED)
    region = _region(dst.shape, src.shape, xloc, yloc)
    if region is None:
        return
    d, s = region
    a = src[s].astype(np.int64)                    # `srcPixels[srcIndex]&0xffff`
    b = dst[d].astype(np.int64)                    # `pixels[dstIndex]&0xffff`
    if mode == COPY:                                                    # :46-49
        out = a
    elif mode == COPY_ZERO_TRANSPARENT:                                 # :50-59
        out = np.where(a == 0, b, a)
    elif mode == ADD:                                                   # :60-67
        out = np.clip(a + b, 0, 65535)
    elif mode == AVERAGE:                                               # :68-73
        out = (a + b) // 2
    elif mode == DIFFERENCE:                                            # :74-81
        out = np.minimum(np.abs(b - a), 65535)
    elif mode == SUBTRACT:                                              # :82-89
        out = np.clip(b - a, 0, 65535)
    elif mode == MULTIPLY:                                              # :90-97
        out = np.clip(_wrap_int32(a * b), 0, 65535)
    elif mode == DIVIDE:                                                # :98-107
        out = np.where(a == 0, 65535, b // np.where(a == 0, 1, a))
    elif mode == AND:                                                   # :108-113
        out = a & b
    elif mode == OR:                                                    # :114-119
        out = a | b
    elif mode == XOR:                                                   # :120-125
        out = a ^ b
    elif mode == MIN:                                                   # :126-133
        out = np.minimum(a, b)
    elif mode == MAX:                                                   # :134-141
        out = np.maximum(a, b)
    else:
        return
    dst[d] = (out & 0xFFFF).astype(np.uint16)      # `(short)dst`


def float_blit(dst, src, xloc, yloc, mode, divide_by_zero_value=None):
    """`FloatBlitter.copyBits`, FloatBlitter.java:32-140, on two float32 planes.

    **No clamping anywhere**, which is the whole difference from the two integer
    blitters: SUBTRACT can go negative, ADD can go to infinity, and DIVIDE by zero is
    IEEE-754's answer rather than a sentinel.

    `divide_by_zero_value` is `FloatBlitter.divideByZeroValue` (`:8`), a **public
    static** read from `Prefs.DIV_BY_ZERO_VALUE` at class load. `None` means *"ask
    `prefs`"*, which is the live path; it is a parameter so a test can drive the other
    arm, which no `IJ_Prefs.txt` in this repo reaches. The branch is:

        boolean useDBZValue = !Float.isInfinite(divideByZeroValue);
        if (useDBZValue && src==0.0) pixels[dstIndex] = divideByZeroValue;
        else                         pixels[dstIndex] = pixels[dstIndex]/src;

    so the *default* — `POSITIVE_INFINITY` — **disables** the special case, and the
    team's own file records exactly that default. Measured at the `a32/b32` rows:
    `-Infinity` at `(0,0)`, `Infinity` at `(6,0)` and `NaN` at `(3,0)`.

    **AND, OR and XOR truncate through Java's `(int)` cast** (`:104-121`), which is
    `float_processor.java_int` and not `astype`: NaN becomes 0 and out-of-range
    saturates to `Integer.MIN_VALUE`/`MAX_VALUE`. The result is then stored back into a
    `float[]`, so a large integer loses precision on the way out.

    Every arithmetic mode is computed in **float32**, because `pixels` is a `float[]`
    and `src`/`dst` are declared `float` (`:52`) — `(a+b)/2` in float64 and narrowed
    afterwards is a different number.
    """
    _check_mode(mode, "FloatBlitter.java:56-138", FLOAT_REFUSED)
    region = _region(dst.shape, src.shape, xloc, yloc)
    if region is None:
        return
    d, s = region
    a = float_processor.java_float(src[s])
    b = float_processor.java_float(dst[d])
    with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
        if mode == COPY:                                                # :57-60
            out = a
        elif mode == COPY_ZERO_TRANSPARENT:                             # :61-70
            out = np.where(a == 0.0, b, a)
        elif mode == ADD:                                               # :71-74
            out = a + b
        elif mode == AVERAGE:                                           # :75-80
            out = (a + b) / np.float32(2)
        elif mode == DIFFERENCE:                                        # :81-86
            # `dst = pixels-src; pixels = dst<0?-dst:dst` — a sign flip, and `<0` is
            # false for NaN, so a NaN difference stays NaN rather than being negated.
            diff = b - a
            out = np.where(diff < 0, -diff, diff)
        elif mode == SUBTRACT:                                          # :87-90
            out = b - a
        elif mode == MULTIPLY:                                          # :91-94
            out = a * b
        elif mode == DIVIDE:                                            # :95-103
            # Read here and not at the top: `prefs.get` records the read, and
            # `prefs.load` refuses to arrive after a value has been served — so a
            # blit of any other mode must not consult the preferences at all.
            if divide_by_zero_value is None:
                divide_by_zero_value = divide_by_zero()
            use_dbz = not np.isinf(np.float32(divide_by_zero_value))    # :51
            quotient = b / a
            if use_dbz:
                out = np.where(a == 0.0, np.float32(divide_by_zero_value), quotient)
            else:
                out = quotient
        elif mode == AND:                                               # :104-109
            out = float_processor.java_int(a) & float_processor.java_int(b)
        elif mode == OR:                                                # :110-115
            out = float_processor.java_int(a) | float_processor.java_int(b)
        elif mode == XOR:                                               # :116-121
            out = float_processor.java_int(a) ^ float_processor.java_int(b)
        elif mode == MIN:                                               # :122-129
            # `if (src<dst) dst = src` and not `np.minimum`: the comparison is false
            # for NaN on either side, so a NaN destination **stays** and a NaN source
            # is ignored. `np.minimum` propagates NaN and would differ on both.
            out = np.where(a < b, a, b)
        elif mode == MAX:                                               # :130-137
            out = np.where(a > b, a, b)
        else:
            return
        dst[d] = float_processor.java_float(out)


def color_blit_source(plane):
    """`ColorBlitter.copyBits`' own source conversion, ColorBlitter.java:38-49.

        if (ip instanceof ByteProcessor) {
            byte[] pixels8 = (byte[])ip.getPixels();
            ColorModel cm = ip.getColorModel();
            if (ip.isInvertedLut()) cm = ip.getDefaultColorModel();
            srcPixels = new int[size];
            for (int i=0; i<size; i++) srcPixels[i] = cm.getRGB(pixels8[i]&255);
        } else
            srcPixels = (int[])ip.getPixels();

    **Not `convertToRGB`, and the difference is the display range.**
    `ImageProcessor.convertToRGB` scales its source by `getMin()`/`getMax()`
    (`:2499-2502`, `doScaling` **true**); this maps each byte straight through the colour
    model with no scaling at all, so an 8-bit source whose display range is not 0..255
    comes out of the two differently.

    **And no committed cell would have caught it**, which is why the distinction is written
    here rather than left to the digests. `drawAxis`'s RGB arm was first drafted on
    `convert_to_rgb` and the three `fire`/`click` cells of
    `docs/wayfinder/surface-plotter-reference.tsv` reproduced **neither** before nor after
    the swap -- the two defects they were actually reporting were a missing mode in the
    copy block below and a little-endian digest in the survey. The scratch processor this
    row hands over is `0..255` by construction (`_label_box` fills it white and draws
    black), so the two conversions agree on it and the reference is **silent** on which is
    right. Transcribed from `:38-47` rather than chosen, and recorded as unevidenced.

    **This arm was documented as unreachable and is not**, which is the whole reason it is
    here: `ColorProcessor.copyBits` converts before it builds a blitter (`:623`), so no
    path through a processor ever hands this one a `ByteProcessor`.
    `SurfacePlotter.drawAxis:349-362` builds the blitter itself and hands it the scratch
    processor its own `drawString` drew into, which is a `ByteProcessor` whatever the
    destination is -- and that became reachable at
    [#563](https://github.com/aseeber/PyFiji/issues/563), when the row started drawing.

    **The inverted-LUT arm substitutes the default ramp rather than inverting the pixels**
    (`:41-42`), so a source with an inverting palette blits as though it had none.
    """
    import numpy as np

    from pyfiji.ij1 import image_plus, rank_filters

    if plane.image_type == image_plus.COLOR_RGB:                        # :48-49
        return plane.pixels
    values = plane.pixels.astype(np.int64) & 255                        # :46-47
    palette = plane.palette
    if palette is None or rank_filters.is_inverted_lut(plane):          # :40-42
        return (0xFF000000 | values * 0x010101).astype(np.uint32)
    lut = np.asarray(palette, dtype=np.int64)
    return (0xFF000000 | (lut[values, 0] << 16) | (lut[values, 1] << 8)
            | lut[values, 2]).astype(np.uint32)


def color_blit(dst, src, xloc, yloc, mode, transparent=DEFAULT_TRANSPARENT_RGB):
    """`ColorBlitter.copyBits`, ColorBlitter.java:26-138, on two packed-uint32 planes.

    **Three samples, each with its own copy of the arithmetic**, and the per-sample
    clamps are the byte blitter's rather than a packed-int operation:

        pixels[dstIndex++] = 0xff000000 + (r2<<16) + (g2<<8) + b2;

    `0xff000000 +` and not `|`, so **the alpha byte is re-imposed** on every mode that
    reaches the arithmetic loop and a source's own alpha never survives. Only the three
    copy modes (`:56-73`) preserve it, because they assign the packed int whole. Nothing
    on this path carries a non-opaque pixel — `color_processor.pack_rgb` writes `0xff`
    and `ColorProcessor`'s `PixelGrabber` reads it — so the difference is invisible
    here and transcribed because it is ij1's.

    **DIVIDE's zero arm is 255 per sample** (`:111-113`), like `ByteBlitter`'s and
    unlike `ShortBlitter`'s. **MULTIPLY clamps only at the top** (`:106-109`), and
    255*255 = 65025 cannot wrap. **SUBTRACT clamps only at the bottom** (`:97-100`).
    AVERAGE truncates per sample, so it is not the mean of the packed values.

    The source must already be packed RGB — `ColorProcessor.copyBits` converts, and the
    `ByteProcessor` arm at `:38-47` is therefore unreachable (module docstring).
    """
    _check_mode(mode, "ColorBlitter.java:87-134", COLOR_REFUSED)
    region = _region(dst.shape, src.shape, xloc, yloc)
    if region is None:
        return
    d, s = region
    a = src[s].astype(np.int64)
    b = dst[d].astype(np.int64)
    # `if (mode==COPY||mode==COPY_TRANSPARENT||mode==COPY_ZERO_TRANSPARENT)` (`:56`) --
    # **three modes, and this tuple held two of them until
    # [#563](https://github.com/aseeber/PyFiji/issues/563)**. That was consistent while
    # `COLOR_REFUSED` declined the third, and it became a silent wrong answer the moment it
    # did not: the mode fell past this block, matched none of the arithmetic arms below,
    # and left through `else: return` having drawn **nothing**. No exception, no refusal,
    # a blit that did not happen. Taking a mode out of a `*_REFUSED` tuple is therefore two
    # edits and not one, and the second is in a branch that reads as unrelated.
    if mode in (COPY, COPY_TRANSPARENT, COPY_ZERO_TRANSPARENT):         # :56-73
        # One block for all three, as ij1 has it, and `trancolor` is the only difference:
        # 0 for COPY_ZERO_TRANSPARENT and the `transparent` field for the other one.
        # `int trancolor = mode==COPY_ZERO_TRANSPARENT?0:transparent;` (`:60`).
        trancolor = 0 if mode == COPY_ZERO_TRANSPARENT else int(transparent) & 0xFFFFFF
        if mode == COPY:                                                # :61-64
            dst[d] = src[s]
        else:                                                           # :65-70
            dst[d] = np.where((a & 0xFFFFFF) == trancolor, b, a).astype(np.uint32)
        return
    r1, g1, b1 = (a >> 16) & 0xFF, (a >> 8) & 0xFF, a & 0xFF            # :80-82
    r2, g2, b2 = (b >> 16) & 0xFF, (b >> 8) & 0xFF, b & 0xFF            # :84-86
    if mode == ADD:                                                     # :90-93
        r2, g2, b2 = (np.minimum(r1 + r2, 255), np.minimum(g1 + g2, 255),
                      np.minimum(b1 + b2, 255))
    elif mode == AVERAGE:                                               # :94-96
        r2, g2, b2 = (r1 + r2) // 2, (g1 + g2) // 2, (b1 + b2) // 2
    elif mode == SUBTRACT:                                              # :97-100
        r2, g2, b2 = (np.maximum(r2 - r1, 0), np.maximum(g2 - g1, 0),
                      np.maximum(b2 - b1, 0))
    elif mode == DIFFERENCE:                                            # :101-105
        r2, g2, b2 = np.abs(r2 - r1), np.abs(g2 - g1), np.abs(b2 - b1)
    elif mode == MULTIPLY:                                              # :106-109
        r2, g2, b2 = (np.minimum(r1 * r2, 255), np.minimum(g1 * g2, 255),
                      np.minimum(b1 * b2, 255))
    elif mode == DIVIDE:                                                # :110-114
        r2 = np.where(r1 == 0, 255, r2 // np.where(r1 == 0, 1, r1))
        g2 = np.where(g1 == 0, 255, g2 // np.where(g1 == 0, 1, g1))
        b2 = np.where(b1 == 0, 255, b2 // np.where(b1 == 0, 1, b1))
    elif mode == AND:                                                   # :115-117
        r2, g2, b2 = r1 & r2, g1 & g2, b1 & b2
    elif mode == OR:                                                    # :118-120
        r2, g2, b2 = r1 | r2, g1 | g2, b1 | b2
    elif mode == XOR:                                                   # :121-123
        r2, g2, b2 = r1 ^ r2, g1 ^ g2, b1 ^ b2
    elif mode == MIN:                                                   # :124-128
        r2, g2, b2 = (np.minimum(r1, r2), np.minimum(g1, g2),
                      np.minimum(b1, b2))
    elif mode == MAX:                                                   # :129-133
        r2, g2, b2 = (np.maximum(r1, r2), np.maximum(g1, g2),
                      np.maximum(b1, b2))
    else:
        # An unknown mode still reaches `:135`, so the pixel is re-packed with its own
        # samples and an opaque alpha. Not a no-op, unlike the other three blitters'
        # missing `default` — and the arm `COPY_INVERTED` would take.
        pass
    # :135 — `0xff000000 +`, an addition, so a sample above 255 would carry into the
    # next byte. Every mode above bounds its samples at 255, which is what makes the
    # addition and an `or` agree here.
    dst[d] = (0xFF000000 + (r2 << 16) + (g2 << 8) + b2).astype(np.uint32)


def divide_by_zero() -> float:
    """`FloatBlitter.divideByZeroValue`, FloatBlitter.java:14-18 — the static block.

        divideByZeroValue = (float)Prefs.getDouble(Prefs.DIV_BY_ZERO_VALUE,
                                                  Float.POSITIVE_INFINITY);
        if (divideByZeroValue==Float.MAX_VALUE)
            divideByZeroValue = Float.POSITIVE_INFINITY;

    **The second line quietly rewrites one specific stored value into the sentinel that
    disables the whole branch.** `Float.MAX_VALUE` is what `Edit ▸ Options ▸ Misc...`
    writes for its own "infinity" choice, so a file saying `3.4028235E38` and one
    saying `Infinity` mean the same thing to `DIVIDE` — and any *other* finite value
    turns the special case on.

    A function rather than a module constant because the read is `prefs`', and
    `prefs.load` refuses to arrive after a value has been served: a constant evaluated
    at import would make importing this module a preference read.
    """
    from pyfiji.ij1 import prefs

    value = float_processor.java_float(prefs.get(prefs.DIV_BY_ZERO_VALUE))   # :15
    if value == np.finfo(np.float32).max:                                   # :16-17
        return float("inf")
    return float(value)
