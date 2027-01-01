"""TRANSCRIPTION — ij/ImagePlus.java, with one declared internal divergence.

**Behaviour here is ij1's, cited line by line. The internal layout is not.**

ij1 carries dimension order and meaning in conventions: `nChannels`/`nSlices`/
`nFrames` as fields, XYCZT ordering by agreement, `getStackIndex` arithmetic
written out, and an `ImageStack` holding a flat `Object[]` of pixel arrays
(`ImageStack.java:16`) that `getProcessor` wraps on demand (`:246`). PyFiji keeps
one canonical **(nT, nZ, nC, H, W)** source instead, per ADR 0007. Two things
follow, and both are why the divergence is worth having:

  * **`c*z*t != stackSize` cannot happen.** ij1 treats that as a repairable
    accident: `setDimensions` silently collapses to `(1, stackSize, 1)`
    (`ImagePlus.java:1264-1270`) and `verifyDimensions` mutates the fields on
    every `getDimensions()` call (`:1351-1364`). Here the shape *is* the source's
    shape, so there is nothing to repair and no `verify_dimensions` at all.
  * **The index arithmetic is derived rather than transcribed.** ij1's
    `getStackIndex` is exactly a C-order flat index into (nT, nZ, nC), so
    `np.ravel_multi_index` computes it and the tests assert the two agree across
    a sweep of shapes instead of trusting a hand-copied formula.

The divergence is confined to layout. Anything observable — the clamping in
`getStackIndex`, `setMinAndMax(0, 0)` meaning *reset*, `reset_display_range`'s
three-way precedence, the one-based positions — is reproduced, and cited.

**There is no processor object.** ij1's `getProcessor` returns an
`ImageProcessor`; PyFiji's `short_processor` and friends are free functions over
arrays, so `plane()` returns the 2-D array itself. Nothing is lost: the canvas
paints one 2-D slice at a time by construction, which is why `ui/canvas.py` has
always taken a plain array.
"""
from __future__ import annotations

import collections
import copy
import decimal
import math
import sys
import threading
from collections.abc import Callable
from typing import Any

import numpy as np

from pyfiji.ij1 import prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.lut import Lut, grayscale

# ImageProcessor.NO_THRESHOLD, ImageProcessor.java:48.
NO_THRESHOLD = -808080.0

#: `ImagePlus.java:58` — `protected static final int OPENED=0, CLOSED=1, UPDATED=2,
#: SAVED=3`, the four ids `notify_listeners` switches on.
#:
#: **`SAVED` is the one of the four that reaches nothing in ij1**, which is measured and not
#: an opinion: `ImagePlus.notifyListeners`' `SAVED` arm (`:3062-3065`) has
#: `listener.imageSaved(imp)` **commented out** and calls it only on an
#: `ij.ImageListenerAdapter`, and `grep -rn "ImageListenerAdapter" ij/` over the whole 1.54p
#: tree answers with that class's own file and those two lines and nothing else — the adapter
#: has no subclass in ij1. `ij.ImageListener` itself declares three methods and has
#: `//default void imageSaved(ImagePlus imp) { }` commented out at `ImageListener.java:15`.
#: So `ImagePlus.setFileInfo:920`'s `notifyListeners(SAVED)` is a live call into an arm that
#: can select no listener, and `EventListener.imageSaved` overrides nothing and is never
#: called. The id is transcribed because the switch has four cases; see `notify_listeners`.
OPENED, CLOSED, UPDATED, SAVED = 0, 1, 2, 3

#: `ImagePlus.listeners` (`ImagePlus.java:90`), `private static Vector` — the `ImageListener`
#: registry, and **the busiest of ij1's four**: nine statements in this file and one in
#: `CompositeImage` fire into it. A module global for `clipboard`'s reason, which is ij1's
#: `static`; `image_plus.add_image_listener` is spelled out at every call site so a
#: `from ... import` cannot bind the value instead of the slot.
_listeners: list = []

#: `ImagePlus.show`'s only way to open a window: set by `ui/`, taking the
#: `ImagePlus` and returning the window (which `show` keeps as `imp.win`).
#: Module-level rather than per-image, unlike `repaint_listener` — ij1's `show`
#: constructs the window itself, so there is no per-image seam to hang it on and
#: the *application* is what supplies one. `ui/main_window` installs it beside
#: the Marshal wiring, and `ui/command_thread` is what makes the call safe from a
#: command's own thread.
show_listener: Callable[[ImagePlus], Any] | None = None

#: `ImagePlus.java:85` — `private static Calibration globalCalibration;` (ADR 0007 §7).
_GLOBAL_CALIBRATION = None


def get_global_calibration():
    """ImagePlus.getGlobalCalibration / getStaticGlobalCalibration, ImagePlus.java:2762-2769."""
    return _GLOBAL_CALIBRATION


def set_global_calibration(cal):
    """ImagePlus.setGlobalCalibration, ImagePlus.java:2753-2759."""
    global _GLOBAL_CALIBRATION
    _GLOBAL_CALIBRATION = None if cal is None else cal.copy()


def new_window(imp):
    """`new StackWindow(imp)` / `new ImageWindow(imp)` **as a statement of its own**, which
    is not `show()` and cannot be spelled as one.

    ij1 writes both, a dozen lines apart, and they are different doors:
    `ImagePlus.show:493` returns at once for an image that already has a window, where the
    constructor's whole `:107-131` arm exists *because* it does. So a caller that means
    `new StackWindow(imp2)` and writes `imp2.show()` gets a silent no-op on exactly the
    input the statement was written for. `ij.plugin.HyperStackConverter` has both spellings
    four statements apart (`:226-229`) and the batch-mode arm is the one that is `show()`.

    This port has no class name to write here — `ui/main_window.open_image` picks between
    `ImageWindow` and `StackWindow` by stack size, which is where ij1's `ImagePlus.show`
    picks too (`:509-515`) and where #38 put the choice — so the seam is the one `show()`
    already uses and what this adds is *not consulting `isVisible()` first*. For every
    caller in this tree the two spellings agree on the class anyway: `new StackWindow` is
    reached only for an image whose stack is longer than one.

    **`imp.win` is not assigned here**, where `show()` assigns it at `:509-515`, and the
    difference is `ImageWindow.java:105`: `imp.setWindow(this)` is a statement of the
    *constructor*, which `ui/main_window.open_image` is the body of, and it runs **before**
    `:125`'s `previousWindow.close()`. An assignment on this line would run after it, and
    would therefore put the window back on an image whose `flush()` had just nulled it —
    turning `:122`'s lock from the thing that makes the replacement survivable into
    decoration. `tests/test_hyperstack_rows.py` drives exactly that control.

    Returns whatever the listener returned.
    """
    if show_listener is None:
        raise RuntimeError(
            "new StackWindow(imp) has no way to open a window: "
            "image_plus.show_listener is unset. Install ui/main_window "
            "(the application does) or call open_image directly (a test does).")
    return show_listener(imp)


#: `ImagePlus.java:89`'s `private static ImagePlus clipboard` — **the internal clipboard,
#: and it is one image for the whole application** ([#304](https://github.com/aseeber/PyFiji/issues/304)).
#:
#: A module global rather than a class attribute because that is what ij1's `static` is and
#: because `getClipboard`/`resetClipboard` (`:3027-3035`) are its only two public doors; a
#: class attribute would let `self.clipboard = x` shadow it on one image and read as the
#: static everywhere the tests look. `image_plus.clipboard` is spelled out at every site for
#: the same reason `window_manager.WindowManager` is: a `from ... import clipboard` binds the
#: value, not the slot, and would go stale the first time a `Copy` ran.
#:
#: `command_survey.snapshot` watches it as the `clip` key and `command_effects.js:1618-1622`
#: is the accessor it reproduces; it was one of the fourteen keys PyFiji could not answer
#: until this existed.
#:
#: **`ImagePlus.paste()` (`:2939-2992`) is transcribed as of
#: [#527](https://github.com/aseeber/PyFiji/issues/527), and it is one of its two arms.**
#: The ruling this comment used to carry — *"`Edit > Paste` refuses at the row rather than
#: half-running, so this method would have no door and no caller"* — was right about the
#: clicked arm and wrong that the method had nothing to do: `:2970`'s `if (IJ.isMacro())`
#: splits it in half, and `tools/command_effects.js` drives every row through `IJ.run`, so
#: the arm `command-effects.tsv:95` measured is the **macro** one — a plain `copyBits` into
#: the selection with no floating anything.
#:
#: **The clicked arm arrived at [#642](https://github.com/aseeber/PyFiji/issues/642)** and
#: the refusal moved one class down: `paste` now calls `roi.start_paste(clipboard, self)` and
#: `Undo.setup(Undo.PASTE, self)` exactly as `:2988-2989` do, and `Roi.start_paste` refuses
#: an image that has a **window**, naming `ImageCanvas.paint:221`'s `updatePaste` as what is
#: missing. So this slot is read by both arms now, and the thing a reader of this comment
#: most needs to know is that *which* arm refuses has changed from "the clicked one" to "the
#: shown one" — a headless click on an unshown image pastes.
clipboard = None


def get_clipboard():
    """ImagePlus.getClipboard, ImagePlus.java:3027-3030 — the slot, or `None`.

    A function rather than a bare read of the global because ij1's is a method and because
    every reader outside this module wants the *current* value; see the global's comment.
    """
    return clipboard                                           # :3029


def reset_clipboard():
    """ImagePlus.resetClipboard, ImagePlus.java:3032-3035 — empty the slot.

    `Edit > Options > Reset...`' second choice, and the reference's `reset()` calls it
    between every pair of rows (`command_effects.js:2026`) — which is why `Copy`'s and
    `Paste`'s recorded cells are empty rather than absent: the harness re-fills the slot
    with the identical crop immediately afterwards (`:2232`, `imp.copy(false)`).
    """
    global clipboard

    clipboard = None                                           # :3034


#: `ImageProcessor.java:73-74`, `private static int overRed, overGreen=255, overBlue;` and
#: `underRed, underGreen, underBlue=255`. Green above the band and blue below it, two static
#: triples whose only writers are `setOverColor`/`setUnderColor` (`:2832-2839`) and whose
#: only callers in ij1's tree are `Image ▸ Color ▸ Edit LUT...`' *Over/Under* arm — nothing
#: in PyFiji writes either, so they are constants here and `Over/Under` thresholding paints
#: the colours a freshly launched ImageJ paints.
OVER_COLOR = (0, 255, 0)
UNDER_COLOR = (0, 0, 255)


def _painted_palette(base_palette, lut_update, t1: int, t2: int):
    """`ImageProcessor.setThreshold`'s three painting loops, ImageProcessor.java:533-577.

    One 256×3 table out of another, with the band `t1..t2` inclusive replaced:

        RED_LUT              pure red inside, the base outside
        BLACK_AND_WHITE_LUT  Prefs.blackBackground's foreground inside, its complement out
        OVER_UNDER_LUT       the base inside, OVER_COLOR above the band, UNDER_COLOR below

    **The band is indexed by the threshold levels themselves**, `(int)minThreshold` and
    `(int)maxThreshold`, and a 256-entry table is indexed by them with no clamp — which is
    exactly why `ShortProcessor` and `FloatProcessor` do not use this loop for anything but
    `OVER_UNDER`, and why they scale into 0-255 before they do.

    Written with numpy slices where ij1 writes three `for` loops, because every one of the
    three assigns a constant to a contiguous run; `tests/test_image_plus.py` drives all three
    against a per-entry transcription of the loops so the vectorisation is checked rather
    than asserted.
    """
    from pyfiji.ij1.image_processor import BLACK_AND_WHITE_LUT, RED_LUT

    out = np.array(base_palette, dtype=np.uint8, copy=True)
    lo = max(0, min(255, t1))
    hi = max(-1, min(255, t2))
    inside = slice(lo, hi + 1)
    if lut_update == RED_LUT:                                  # :534-544
        out[inside] = (255, 0, 0)
    elif lut_update == BLACK_AND_WHITE_LUT:                    # :545-558
        foreground = 255 if prefs.black_background() else 0
        out[inside] = foreground
        out[:lo] = 255 - foreground
        out[hi + 1:] = 255 - foreground
    else:                                                      # :559-577
        out[:lo] = UNDER_COLOR
        out[hi + 1:] = OVER_COLOR
    return out


def _threshold_palette(base_palette):
    """`ImageProcessor.getThresholdColorModel`, ImageProcessor.java:2962-2973.

        System.arraycopy(reds, 0, r, 0, 255);   // 0..254, not 0..255
        ...
        r[255] = (byte)255;
        // g[255] = (byte)0; //unchanged

    *"A color model based on the colors of the input from 0 to 254 (inclusive). Entry 255 is
    red, for showing the thresholded areas."* The two commented-out lines are ij1's own and
    are load-bearing by omission: `g` and `b` are **fresh** `byte[256]`, so entry 255 comes
    out `(255,0,0)` because the other two channels were never copied into.

    This is the palette a 16- or 32-bit threshold installs, and it is not
    `_painted_palette(…, RED_LUT, …)`: the band has already been mapped into the display
    range by then, so the red belongs at the top of the table rather than at the levels.
    """
    out = np.zeros((256, 3), dtype=np.uint8)
    out[:255] = np.asarray(base_palette, dtype=np.uint8)[:255]   # :2966-2968
    out[255] = (255, 0, 0)                                       # :2969
    return out


def _grayscale_palette():
    """`ImageProcessor.getDefaultColorModel`, ImageProcessor.java:2668-2681 — the grey ramp.

    `ij1/lut.py` builds the same table for an unset `Lut`; this is the spelling the two
    threshold overrides reach at `ShortProcessor.java:1157` and `FloatProcessor.java:1086`,
    where the palette they install when the mode is **not** `RED_LUT` is the default rather
    than the image's own — so a `B&W` threshold on a 16-bit image discards a colour LUT.

    Delegates to `lut.grayscale()` rather than building a second ramp, which is `join_keys`'
    rule: a second copy of a table is how the two go out of step.
    """
    return grayscale().palette


# ImagePlus.java:32-45 — the five image types. A closed set, and not derivable
# from a numpy dtype: uint8 backs both GRAY8 and COLOR_256, so the tag carries
# information the array does not. ij1 dispatches on the processor's Java *class*
# plus this field (`getBitDepth`, ImagePlus.java:1376-1392).
GRAY8 = 0
GRAY16 = 1
GRAY32 = 2
COLOR_256 = 3
COLOR_RGB = 4

#: `ImagePlus.flattenTitle` (ImagePlus.java:48), the title `flatten` puts on the carrier
#: it paints. **It is read as well as written**: `ImageCanvas.drawOverlay:296` compares the
#: canvas's image title against it to set its `flattening` flag, so the string is a
#: protocol between two classes and not a placeholder. Measured rather than read off the
#: source — `docs/wayfinder/flatten-reference.tsv`'s `statics` group asks the JVM.
FLATTEN_TITLE = "flatten~canvas"

#: `ImagePlus.antialiasRendering` (ImagePlus.java:99), **true**, and the one static that
#: decides whether `flatten` is reproducible at all. ij1's only writer is
#: `setAntialiasRendering` (`:3447-3449`); PyFiji has no macro function table to reach
#: it from, so this is a constant here and the branch at `:3233-3234` reads one way.
#: See `raster_painter` for what the `true` costs.
ANTIALIAS_RENDERING = True

DTYPE = {
    GRAY8: np.uint8,
    GRAY16: np.uint16,
    GRAY32: np.float32,
    COLOR_256: np.uint8,
    COLOR_RGB: np.uint32,      # ij1 uses int[] packed 0xAARRGGBB
}

# ImagePlus.java:1394-1395 — "RGB images actually use 32 bits per pixel" but
# report 24, so this is not `dtype.itemsize * 8`.
BIT_DEPTH = {GRAY8: 8, GRAY16: 16, GRAY32: 32, COLOR_256: 8, COLOR_RGB: 24}

# ImagePlus.setDefault16bitRange, ImagePlus.java:3193-3197 — the legal values.
# Anything else falls back to 0 rather than raising.
LEGAL_16BIT_RANGES = (0, 8, 10, 12, 14, 15, 16)

#: `"FFT of "` — the prefix `FFT.doForwardTransform` puts on its output window
#: (`FFT.java:279`, `ij1/fft.py:599`) and the one `revert` strips back off (`:2322-2323`).
#: ij1 writes the literal in one place and its **length** in the other, as
#: `getTitle().substring(7)`, so a reader checking the two for agreement has to count — the
#: constant is what makes `len()` the count here. `file_saver.py:870` is the third site,
#: testing it with `in` rather than `startswith`.
FFT_TITLE_PREFIX = "FFT of "


#: The types whose processor stores its display range as `int`. `ShortProcessor`
#: (`:272-273`) and `ByteProcessor` (`ByteProcessor.java:436-437`) both apply
#: `Math.round` to whatever `setMinAndMax` is handed; `FloatProcessor` keeps a
#: float. So the quantisation is a property of the pixel type and not of one
#: class, which is why this is a set rather than a special case — see
#: `ImagePlus.set_display_range`.
INTEGER_RANGE_TYPES = frozenset({GRAY8, GRAY16, COLOR_256})

#: And `ColorProcessor` **truncates** where those two round: `this.min = (int)min`
#: (`ColorProcessor.java:168-169`). A third rule, not a second — #55 found it because
#: `Cardio (RGB DICOM)`'s window tags give `-0.5` and `254.5` and Fiji records
#: `img.dmin=0 img.dmax=254`, where `Math.round` would have given `0` and `255`. See
#: `color_processor.set_min_and_max`, its only transcribed caller.
TRUNCATED_RANGE_TYPES = frozenset({COLOR_RGB})

#: And the fourth rule: `FloatProcessor.setMinAndMax` is `min = (float)minimum`
#: (`FloatProcessor.java:128-129`), so a 32-bit image quantises its range to **float32**
#: where the other three quantise to an integer. Not a rounding rule but a *precision*
#: one, and it is the reason this is a third set rather than a "does it round" flag:
#: `docs/wayfinder/canvas-pixels-cast.tsv` measures `1.0E40` coming back as `Infinity`
#: and `16777217` as `16777216`. See `float_processor` for what then reads it.
FLOAT32_RANGE_TYPES = frozenset({GRAY32})

#: And a fifth rule that is not about quantisation at all: **which processors treat
#: `setMinAndMax(0, 0)` as "reset" rather than as a range.** `ShortProcessor.java:268-271`
#: and `FloatProcessor`'s equivalent intercept the pair and call `resetMinAndMax()`;
#: `ByteProcessor` and `ColorProcessor` store it. Measured per processor in
#: `docs/wayfinder/convert32-reference.tsv`'s `sentinel` group, because the obvious reading
#: is that the sentinel belongs to `ImagePlus.setDisplayRange` — which is one line with no
#: test in it (`ImagePlus.java:3117-3120`).
#:
#: **`CompositeImage` bypasses it entirely.** Its `setDisplayRange` override writes
#: `lut[c].min = min; lut[c].max = max` unconditionally after calling the processor
#: (`CompositeImage.java:683-690`), so a composite's stored range is 0/0 even where the
#: processor reset — and ADR 0007 keeps PyFiji's range on the LUT, so the sentinel has to be
#: skipped for a composite rather than applied to it.
RESET_SENTINEL_TYPES = frozenset({GRAY16, GRAY32})

# ---------------------------------------------------------------------------
# The two colour models a drawn image can carry, `ImagePlus.getImage`'s real product.
# ---------------------------------------------------------------------------
# ij1 gets these from polymorphism: `getImage` calls `ip.createImage()` and each
# processor wraps its own buffer in its own `ColorModel`. There is no processor object
# here (ADR 0007), so the pair travels as a value — and it has to be a *pair*, because
# the buffer alone does not say how to read it. #63 is where that stopped being
# theoretical: `display_image` used to return 8-bit bytes and nothing else, which is the
# wrong shape for an RGB image whose pixels are packed 32-bit ints.

#: `ImageProcessor.getDefaultColorModel`, ImageProcessor.java:2668-2681 — a 256-entry
#: `IndexColorModel` over `r[i]=g[i]=b[i]=i`. What `ByteProcessor`, `ShortProcessor` and
#: `FloatProcessor` all hand over, so the buffer is one byte per pixel and the byte is an
#: **index** into a palette that happens to be the grey ramp by default.
INDEX_COLOR_MODEL = "IndexColorModel"

#: `ColorProcessor.createColorModel`, ColorProcessor.java:60-62 —
#: `new DirectColorModel(24, 0xff0000, 0xff00, 0xff)`. Four bytes per pixel, no palette,
#: and `hasAlpha()` is **false**, so the top byte is ignored rather than blended. The
#: masks and that flag are read off the real object in
#: `docs/wayfinder/canvas-pixels-env.tsv`.
DIRECT_COLOR_MODEL = "DirectColorModel"

#: What `display_image` returns: the buffer, and which of the two above says how to read
#: it. A named tuple rather than a bare pair so a caller that unpacks it in the wrong
#: order fails at the name instead of drawing garbage.
DisplayImage = collections.namedtuple("DisplayImage", "pixels color_model")


def java_round(x) -> int:
    """`java.lang.Math.round` — floor(x + 0.5), which is round-**half-up**.

    Not Python's `round`, which rounds halves to even: `round(2.5)` is 2 where
    `Math.round(2.5)` is 3. `CONTEXT.md`'s ninth standing caution exists because
    this has been got wrong three times, and it reaches pixels here — a display
    range of 200.5 quantising down instead of up changes the scale factor and so
    every exported byte.
    """
    return int(math.floor(float(x) + 0.5))


#: `java.lang.Long`'s and `Integer`'s ranges, which `java_round_to_int` needs both of.
LONG_MIN, LONG_MAX = -(2 ** 63), 2 ** 63 - 1
_INT32 = 2 ** 32


def java_round_to_int(x) -> int:
    """`(int)Math.round(double)` — **two** narrowings, and both bite on an infinity.

    `ByteProcessor.setMinAndMax:436-437` and `ShortProcessor.setMinAndMax:272-273` are both
    this expression, and #86 is what made a non-finite argument reachable: a float
    Image Calculator DIVIDE writes `±Infinity` where the divisor is zero, and
    `byte_processor.copy_bits`' `temporaryFloat` arm then hands the resulting plane's range
    to `setMinAndMax`. `java_round` alone raises `OverflowError` on it, which is Python's
    answer and not ij1's.

    Java's, per JLS §15.14 and `Math.round`'s contract:

        Math.round(+Infinity)  ->  Long.MAX_VALUE   then (int) ->  -1
        Math.round(-Infinity)  ->  Long.MIN_VALUE   then (int) ->   0
        Math.round(NaN)        ->  0                then (int) ->   0

    So a byte destination whose float intermediate ran from `-Infinity` to `+Infinity`
    stores the display range **(0, -1)** — an inverted range ij1 arrives at by two
    truncations rather than by any decision. Note the order: `if (max<min) return` runs
    *before* the rounding (`ByteProcessor.java:434-435`), and `+Infinity < -Infinity` is
    false, so the guard does not catch it.

    Unobservable in the 1040-row reference, which records no display range — and
    transcribed rather than clamped because the alternative is a crash on
    `a8 / a32` Divide, which is a row the reference *does* have.
    """
    x = float(x)
    if math.isnan(x):
        rounded = 0
    elif x == math.inf:
        rounded = LONG_MAX
    elif x == -math.inf:
        rounded = LONG_MIN
    else:
        rounded = int(math.floor(x + 0.5))
        rounded = min(max(rounded, LONG_MIN), LONG_MAX)   # Math.round saturates too
    # `(int)` of a `long` keeps the low 32 bits, two's complement.
    return ((rounded + 2 ** 31) % _INT32) - 2 ** 31


def java_round_to_int_array(values):
    """`java_round_to_int` over a whole array — **one rule, two spellings**, pinned.

    `ShortProcessor.process`'s MULT arm is `(int)Math.round(v1*value)` per pixel
    (`ShortProcessor.java:507`), and a 512x512 slice is a quarter of a million of them, so
    the scalar above is not the shape the caller wants. Two spellings of one rule is how
    they drift — `CONTEXT.md`'s caution about exactly that — so
    `test_the_vectorised_java_round_agrees_with_the_scalar_one` sweeps both over the same
    inputs, including every non-finite one, rather than trusting this docstring.

    Kept **here** and not in `short_processor` because the rule is `java.lang.Math`'s and
    the file it belongs beside is the one that already states it. The array form is not a
    separate transcription; it is this module's own scalar, vectorised.
    """
    products = np.asarray(values, dtype=np.float64)
    out = np.zeros(products.shape, dtype=np.int64)
    nan = np.isnan(products)
    # `Math.round` saturates rather than wrapping, and the two comparisons are `>=`/`<=`
    # against `Long.MAX_VALUE`/`Long.MIN_VALUE` *as doubles* — both of which round to 2**63
    # exactly, so `+Infinity` and `2**63` take the same branch. That is Java's answer too:
    # its `else` arm is a `(long)` narrowing, which the JLS saturates.
    high = ~nan & (products >= float(LONG_MAX))
    low = ~nan & (products <= float(LONG_MIN))
    out[high] = LONG_MAX
    out[low] = LONG_MIN
    middle = ~(nan | high | low)
    out[middle] = np.floor(products[middle] + 0.5).astype(np.int64)
    # `(int)` of a `long` keeps the low 32 bits, as above. Done in `int64` so the modulo is
    # exact; `np.int32(...)` would be an implementation-defined cast rather than a wrap.
    return (((out + 2 ** 31) % _INT32) - 2 ** 31).astype(np.int64)


def java_int_cast(value: float) -> int:
    """`(int)aDouble` — JLS §5.1.3's narrowing conversion, which `int()` is not.

    Three arms, and Python's `int()` gets one of them right:

      * **truncation is toward zero**, which `int()` also does — `3.9` is `3` and `-3.9` is
        `-3`, not `-4`;
      * **NaN is 0**, where `int(float("nan"))` raises `ValueError`;
      * **out of range saturates** at `Integer.MAX_VALUE`/`MIN_VALUE` rather than growing a
        bignum, so `(int)Double.POSITIVE_INFINITY` is `2147483647`.

    **Here rather than in a caller, because it had three homes and was about to get a
    fourth.** It arrived as `xy_coordinates.java_int_cast`
    ([#408](https://github.com/aseeber/PyFiji/issues/408)) — this body, and its tests at
    `tests/test_xy_coordinates.py:567-571` are still the ones that pin all three arms — and
    `ij.plugin.StackReducer` needed the same cast for `StackReducer.java:50`'s
    `factor = (int) gd.getNextNumber()`
    ([#390](https://github.com/aseeber/PyFiji/issues/390)). Importing it out of a *row's*
    module would have made `xy_coordinates` a utility provider, and copying it would have
    been the shape [#141](https://github.com/aseeber/PyFiji/issues/141),
    [#168](https://github.com/aseeber/PyFiji/issues/168) and
    [#198](https://github.com/aseeber/PyFiji/issues/198) each found *after* it had drifted.
    This module is where `java_round`, `java_round_to_int`, `java_double_string` and
    `java_float_string` already live, so it is where a Java-semantics scalar belongs.

    **Two private spellings are left standing and that is a debt, not an oversight.**
    `grouped_z_projector._java_int:251` and `montage_maker._java_int:156` are the same
    paragraph of the JLS written twice more, each covering only the NaN arm on the argument
    that a dialog's numeric field cannot produce an infinity — which is wrong, because
    `Tools.parseDouble` parses the literal `Infinity`. Collapsing them is a ticket of its
    own: both have measured references keyed to their own modules and neither is this row's.
    """
    if value != value:                                              # NaN
        return 0
    if value == float("inf"):
        return 0x7FFFFFFF
    if value == float("-inf"):
        return -0x80000000
    return int(value)


def java_double_string(x) -> str:
    """`java.lang.Double.toString`, which is not Python's `repr`.

    Here because `FileSaver.getDescriptionString` builds an ImageJ TIFF header by string
    concatenation — `sb.append("min="+min+"\\n")` and eight more like it — so **every
    number in that header is this function's output** and a difference of one character
    is a different file. It sits beside `java_round` for the same reason those do: a
    `java.lang` primitive the port needs, kept where its siblings are.

    Three rules, and only the third is hard:

    * `NaN`, `Infinity`, `-Infinity` are spelled out (and `-0.0` keeps its sign).
    * `1e-3 <= |x| < 1e7` prints as a decimal with **at least one digit after the
      point**, so `38294.0` and not `38294`. Python agrees on the digits here and
      disagrees on the boundary: `repr` switches to exponent form below `1e-4`, where
      Java switches below `1e-3`, so `5e-4` is `0.0005` to Python and `5.0E-4` to Java.
    * Outside that range, `d.dddEexp` — mantissa always with a point, exponent with no
      `+` and no zero padding: `1.0E-4`, `6.499999744E9`, `1.7976931348623157E308`.
      Python's `repr` gives `0.0005`, `6499999744.0` and `1.7976931348623157e+308`, so
      the digits are reused and the shape is rebuilt.

    **THE DIGITS CAN DISAGREE, AND ONE CASE IS MEASURED.** Both languages aim for the
    shortest decimal that round-trips and Java 8's `FloatingDecimal` does not always
    achieve it (JDK-4511638, fixed only in JDK 19). The smallest double subnormal is the
    demonstration: `Double.toString(Double.MIN_VALUE)` is **`4.9E-324`** in this JVM
    — measured, not read — where `repr` gives `5e-324` and this function therefore
    returns `5.0E-324`. So the transcription is exact over every value in evidence and
    known-wrong at the bottom of the subnormal range.

    Two E-notation values are asserted against ij1 in
    `docs/wayfinder/tiff-writer-reference.tsv` — `g32small`'s `6.499999926745659E-6` and
    `g32huge`'s `6.499999744E9` — plus every decimal-range number in the other 74 rows.
    Reaching the divergence needs a 32-bit image whose display range is a subnormal, and
    `docs/wayfinder/tiff-writer.md` §7 records it as the residue rather than clamping the
    function into a refusal that no real image would fire.

    **`dicom._java_number` is a different function on purpose**, not a duplicate to be
    merged: it serves `Float.toString` as well, and there the gap is not exotic —
    `Float.toString(Float.MIN_VALUE)` is `1.4E-45` where shortest-float32 is `1e-45`, and
    `ct.dcm.tif` really carries that string. So it refuses E notation where this returns
    it, which is the right answer for each caller's evidence.
    """
    x = float(x)
    if math.isnan(x):
        return "NaN"
    if x == math.inf:
        return "Infinity"
    if x == -math.inf:
        return "-Infinity"
    if x == 0.0 or 1e-3 <= abs(x) < 1e7:
        s = repr(x)
        return s if "." in s or "e" in s else s + ".0"
    # The E-notation form, rebuilt from `repr`'s digits. `Decimal(repr(x))` is exact and
    # carries the digit tuple and a base-10 exponent; the printed exponent is that plus
    # the number of digits left of the mantissa's point.
    #
    # `.normalize()` is not cosmetic: `repr(1e7)` is `10000000.0`, whose digit tuple ends
    # in the zero the `.0` contributed, and without it the mantissa comes out
    # `1.00000000` where Java writes `1.0`. Java's form is the shortest that round-trips,
    # so trailing zeros never survive there.
    d = decimal.Decimal(repr(x)).normalize()
    sign, digits, exponent = d.as_tuple()
    mantissa = str(digits[0]) + "." + ("".join(str(v) for v in digits[1:]) or "0")
    return f"{'-' if sign else ''}{mantissa}E{len(digits) - 1 + exponent}"


def java_float_string(x) -> str:
    """`java.lang.Float.toString`, which is `java_double_string` at 24 bits of significand.

    Here for the same reason its sibling above is: a `java.lang` primitive a port needs,
    kept where its siblings are. Its reader is `ij1/xy_coordinates.py`, whose 32-bit arm
    prints every pixel it writes as `x+"\\t"+y+"\\t"+v` with `v` a **float**
    (`XYCoordinates.java:118`) — so `String.valueOf(float)` decides the bytes of the file,
    and a `Double.toString` of the widened value would print `0.10000000149011612` where
    ij1 prints `0.1`.

    The three rules are `java_double_string`'s unchanged — the spelled-out specials, a
    decimal with at least one digit after the point over `1e-3 <= |x| < 1e7`, and
    `d.dddEexp` outside it. What differs is only **which digits**: the shortest decimal
    that round-trips to the same *float32*, which is what `numpy.format_float_positional`
    over an `np.float32` answers and what `repr(float(np.float32(v)))` does not — the
    widening happens first there and the shortest double is a different string.
    `ij1/convolver.py:908-916` is that mistake, kept: its one reader has only ever been
    handed `1.0`, both spellings agree there, and changing it would move a module #408
    does not measure. Named as residue rather than fixed under cover of another ticket.

    **JAVA 8 DOES NOT ALWAYS PRINT THE SHORTEST, AND THE GAP IS MEASURED HERE RATHER THAN
    READ.** `docs/wayfinder/xy-coordinates-env.tsv` carries `Float.toString` for 24 chosen
    bit patterns as ij1's own JVM answered them, and this function reproduces **21**. The
    three it does not are all the same defect, JDK-4511638, fixed only in JDK 19 and so
    live in the Zulu 8 the fidelity target runs on — Java emits one digit more than a
    round-trip needs:

        00000001  Float.MIN_VALUE   Java `1.4E-45`        shortest `1.0E-45`
        00800000  Float.MIN_NORMAL  Java `1.17549435E-38` shortest `1.1754944E-38`
        4ceb79a3  123456792.0       Java `1.23456792E8`   shortest `1.2345679E8`

    That is the same divergence `java_double_string` records at `Double.MIN_VALUE`, and it
    is stated as a limit rather than patched: three hard-coded bit patterns would be a
    table nobody could extend, and the defect is a property of the JVM's algorithm rather
    than of these three values.

    **And no value any specimen writes reaches it.** All 220 floats the reference's four
    32-bit cases print are reproduced exactly, which is why `xy-coordinates-reference.tsv`
    has no gated cell while three `env.float.*` cells do. `docs/wayfinder/
    xy-coordinates-rows.md` §6 has the reading.
    """
    f = np.float32(x)
    if np.isnan(f):
        return "NaN"
    if f == np.float32(np.inf):
        return "Infinity"
    if f == np.float32(-np.inf):
        return "-Infinity"
    wide = float(f)
    # The shortest decimal that round-trips to this **float32**. `trim="0"` keeps one digit
    # after the point, which is Java's rule for the decimal form and harmless for the other.
    digits = np.format_float_positional(f, unique=True, trim="0")
    if wide == 0.0 or 1e-3 <= abs(wide) < 1e7:
        return digits
    # The E-notation form, rebuilt from those digits — `java_double_string`'s comment has
    # the reason `.normalize()` is not cosmetic.
    d = decimal.Decimal(digits).normalize()
    sign, tuple_digits, exponent = d.as_tuple()
    mantissa = str(tuple_digits[0]) + "." + ("".join(str(v) for v in tuple_digits[1:]) or "0")
    return f"{'-' if sign else ''}{mantissa}E{len(tuple_digits) - 1 + exponent}"


def shorten_slice_label(label: str | None, max_chars: int = 60) -> str | None:
    """`ImageStack.getShortSliceLabel(n, max)`'s **rules**, ImageStack.java:283-293.

    Given one stored label, the shortened form ij1 shows. Three rules, and the middle one
    is easy to miss:

      * `\\n` at index 0 returns **None**, not the empty string (`:285`), so a label that
        begins with a newline is no label at all; further along it truncates (`:286-287`).
      * A 4-character tail starting `.` is dropped as an extension — but only if the last
        character is **not a digit** (`:289-290`), so `slice.tif` loses its suffix and
        `scan.001` keeps it.
      * The `max` truncation is **silent** here (`:291-292`). The single-image branch of
        `createSubtitle` appends `...` when it truncates (`ImageWindow.java:338`); this one
        does not.

    A function rather than a method, because ADR 0007 gives the same question two stores.
    `ImagePlus.short_slice_label` asks it of `slice_labels`, which is the canonical copy,
    and `image_stack.Stack.get_short_slice_label` asks it of the adapter's own list —
    ij1 has only the second, because its `ImagePlus` has no such method and every caller
    goes through `getStack()`. [#388](https://github.com/aseeber/PyFiji/issues/388) is
    where the second door arrived: `StackEditor.convertStackToImages:266` holds a stack.

    `max_chars` is ij1's second parameter (`:281`) and every caller in the tree takes the
    60 the one-argument overload passes (`:274`); it is a parameter here so the default is
    ij1's own rather than a literal repeated in two methods.
    """
    if label is None:                                     # :283
        return None
    newline = label.find("\n")
    if newline == 0:                                      # :285
        return None
    if newline > 0:                                       # :286-287
        label = label[:newline]
    if len(label) > 4 and label[-4] == "." and not label[-1].isdigit():
        label = label[:-4]                                # :289-290
    return label[:max_chars]                              # :291-292


def type_for_dtype(dtype) -> int:
    """The image type a dtype implies, where it implies one at all.

    `uint8` is ambiguous — GRAY8 and COLOR_256 share it — so this returns GRAY8
    and an indexed-colour image has to say so. That ambiguity is the reason the
    tag exists; see the module docstring.
    """
    dtype = np.dtype(dtype)
    for t in (GRAY8, GRAY16, GRAY32, COLOR_RGB):
        if dtype == np.dtype(DTYPE[t]):
            return t
    raise ValueError(f"no ij1 image type for dtype {dtype}")


# ---------------------------------------------------------------------------
# PlaneSource — stands in for ij.ImageStack
# ---------------------------------------------------------------------------

class PlaneSource:
    """Where planes come from. Stands in for `ij.ImageStack`.

    ij1 models laziness as a **substitutable slice provider**:
    `VirtualStack extends ImageStack` (`VirtualStack.java:13`) and overrides the
    pixel fetch. That seam is reproduced here rather than invented, and it is
    reachable from the UI — `Import Image Sequence`'s dialog carries a "Use
    virtual stack" checkbox (`FolderOpener.java:603`), which is milestone 2's
    entry point.

    Subclasses declare `shape` as (nT, nZ, nC, H, W) and `dtype`, and return a
    2-D plane. Whether that plane is a view or a fresh array is the subclass's
    business; `ArrayPlanes` returns a view, so nothing copies.
    """

    @property
    def shape(self) -> tuple[int, int, int, int, int]:
        raise NotImplementedError

    @property
    def dtype(self):
        raise NotImplementedError

    def plane(self, t: int, z: int, c: int) -> np.ndarray:
        """One 2-D plane, all indices **zero-based**.

        Zero-based deliberately, against ij1's one-based positions: this is the
        storage layer, and the one-based convention belongs to the facade above,
        where it is observable. Mixing the two is how off-by-ones get in.
        """
        raise NotImplementedError

    def reshaped(self, nT: int, nZ: int, nC: int) -> PlaneSource:
        """The same planes, re-cut into (nT, nZ, nC) — `ImagePlus.setDimensions`.

        A pure re-labelling, not a reordering: ij1's `setDimensions` changes three
        integers over a flat `ImageStack` whose order never moves
        (`ImagePlus.java:1349-1362`). It works here for the same reason
        `stack_index` is derivable — the canonical axes are in ij1's own stack
        order, c fastest and t slowest, so C-order reshaping *is* the relabelling.
        """
        raise NotImplementedError

    def is_virtual(self) -> bool:
        """isVirtual, ImageStack.java:381-383 — `return false`, **and it is the question**.

        ij1 asks `imp.getStack().isVirtual()`; this port asks `imp.planes.is_virtual()`,
        and the reason is `image_stack.stack_of`, which builds a *resident* `Stack` view
        over the plane source and therefore answers ij1's base-class `false` for an image
        whose planes are on disk. ADR 0007 put the laziness seam here, so the predicate
        belongs here too — `virtual_stack.VirtualStack` and `FilePlanes` are the two
        overrides, and `file_saver` and `hyper_stack_converter` are the readers.

        Added by [#581](https://github.com/aseeber/PyFiji/issues/581). Before it those
        readers tested `isinstance(imp.planes, FilePlanes)` and one of them tested
        `imp.planes.__class__.__name__ == "FilePlanes"` — both of which went silently
        false the moment a second lazy source existed.
        """
        return False


class ArrayPlanes(PlaneSource):
    """Planes out of one in-memory array. The default.

    Promotes 2-D and 3-D input to the canonical five axes. The 3-D rule is ij1's
    own: an unlabelled stack is `nSlices=stackSize, nChannels=1, nFrames=1`
    (`ImagePlus.java:1358-1362`), so a bare 3-D array becomes a z-stack rather
    than a time series.
    """

    def __init__(self, arr):
        arr = np.asarray(arr)
        if arr.ndim == 2:
            arr = arr[None, None, None, :, :]
        elif arr.ndim == 3:
            arr = arr[None, :, None, :, :]
        elif arr.ndim != 5:
            raise ValueError(
                "expected a 2-D plane, a 3-D z-stack, or a canonical 5-D "
                f"(nT, nZ, nC, H, W) array; got {arr.ndim} dimensions")
        self._arr = arr

    @property
    def shape(self):
        return self._arr.shape

    @property
    def dtype(self):
        return self._arr.dtype

    @property
    def array(self) -> np.ndarray:
        """The whole 5-D array, for callers that genuinely need it — a
        projection reducing over z, statistics over a stack. Not the way to
        reach one plane."""
        return self._arr

    def plane(self, t, z, c):
        return self._arr[t, z, c]                 # a view; nothing copies

    def reshaped(self, nT, nZ, nC):
        h, w = self._shape_hw()
        return ArrayPlanes(self._arr.reshape(nT, nZ, nC, h, w))

    def _shape_hw(self):
        return self._arr.shape[3], self._arr.shape[4]


class FilePlanes(PlaneSource):
    """Planes read from disk on demand — ij1's `VirtualStack`.

    `paths` is in canonical order, so index `i` is the plane whose one-based
    stack index is `i + 1`. That is the same ordering `ImagePlus.stack_index`
    produces, which is what lets a folder of single-plane files be addressed
    without a separate index table.

    Nothing is cached. ij1 does not cache either — `VirtualStack.getProcessor`
    re-reads every time — so a slice the user scrolls back to is read again.
    """

    def __init__(self, paths, shape, dtype, read):
        nT, nZ, nC, h, w = shape
        if len(paths) != nT * nZ * nC:
            raise ValueError(f"{len(paths)} paths for {nT * nZ * nC} planes")
        self._paths = tuple(paths)
        self._shape = (nT, nZ, nC, h, w)
        self._dtype = np.dtype(dtype)
        self._read = read

    @property
    def shape(self):
        return self._shape

    @property
    def dtype(self):
        return self._dtype

    @property
    def paths(self):
        return self._paths

    def plane(self, t, z, c):
        nT, nZ, nC, h, w = self._shape
        i = int(np.ravel_multi_index((t, z, c), (nT, nZ, nC)))
        arr = np.asarray(self._read(self._paths[i]))
        if arr.shape != (h, w):
            raise ValueError(f"{self._paths[i]}: expected {(h, w)}, "
                             f"got {arr.shape}")
        return arr

    def reshaped(self, nT, nZ, nC):
        h, w = self._shape[3], self._shape[4]
        return FilePlanes(self._paths, (nT, nZ, nC, h, w), self._dtype,
                          self._read)

    def is_virtual(self) -> bool:
        """`VirtualStack.isVirtual` — true, for the same reason that override is true.

        One path per plane is the *folder* shape, which is what ij1's `VirtualStack` is
        for; `virtual_stack.VirtualStack` is the other one, keyed on a `FileInfo` per
        slice so that a multi-IFD TIFF is one path at many offsets. Two lazy sources, one
        predicate.
        """
        return True


# ---------------------------------------------------------------------------
# ImagePlus
# ---------------------------------------------------------------------------

#: ImagePlus.java:77 — `private static int currentID = -1`. Every image gets a
#: **negative** id, counting down, so the first is -2 and no id is ever 0 or
#: positive. `ij1/undo.py` relies on that: it uses 0 as its empty value, exactly
#: as `Undo.java:115` does, and only a real id can therefore match.
_current_id = -1


def _next_id() -> int:
    """ImagePlus.setID, ImagePlus.java:166-168 — `ID = --currentID`.

    NOT transcribed: `setTemporary` (`:171-176`), which hands the counter back and
    uses `-Integer.MAX_VALUE` for every temporary image. Nothing in PyFiji makes
    one, and `WindowManager.getImage(id)` — the other reason ij1 needs ids at all —
    is still fog on the map along with the `Window` menu.
    """
    global _current_id
    _current_id -= 1
    return _current_id


class ImagePlus:
    """ij1's central image type: planes, dimensions, display range, ROI, title.

    One display range and one LUT **per channel** (`luts`), which is where
    `CompositeImage` puts them (`CompositeImage.java:26`). A plain image is the
    `nC == 1` case of the same store rather than a different arrangement, and
    `composite` decides only whether a set reaches one entry or all of them —
    see `set_display_range`.
    """

    def __init__(self, title, planes, image_type=None, luts=None,
                 calibration=None, composite=False):
        if not isinstance(planes, PlaneSource):
            planes = ArrayPlanes(planes)
        self.planes = planes
        self.title = title
        #: ImagePlus.java:52's `protected ImageStack stack`, and it is a **cache** rather
        #: than the truth: ADR 0007 makes `planes` the store, and `getStack()` builds a
        #: `Stack` view over it once and keeps it (`:1783`). `image_stack.stack_of` is
        #: that method; nothing else here reads this field, and both `set_processor` and
        #: `set_stack` clear it because ij1's assign it. It exists because
        #: `RGBStackMerge.mergeChannels(images, false)` **deletes slices from the stack it
        #: was handed**, and with a fresh view per call that damage would land on a
        #: throwaway — see `image_stack.stack_of`.
        self._stack = None
        # **First**, because `stack_size()` reads it and `__init__` calls that.
        #: ImagePlus.java:78, assigned by every constructor through `setID()`.
        #: Identity, not a handle: `Undo` compares it to know whether the image in
        #: front is the one its buffer belongs to (`Undo.java:56, 124`).
        self.id = _next_id()
        if image_type is None:
            image_type = type_for_dtype(planes.dtype)
        elif np.dtype(planes.dtype) != np.dtype(DTYPE[image_type]):
            raise ValueError(
                f"image type {image_type} is {np.dtype(DTYPE[image_type])}, "
                f"but the planes are {np.dtype(planes.dtype)}")
        self.image_type = image_type
        nC = planes.shape[2]
        self.luts = list(luts) if luts is not None else [grayscale()
                                                        for _ in range(nC)]
        if len(self.luts) != nC:
            raise ValueError(f"{len(self.luts)} LUTs for {nC} channels")
        #: `ImageProcessor.cm`, seeded from the stack's (`ImageStack.java:316-325`
        #: passes `cm` into every processor it builds). **A second palette store, and
        #: `color_model` is where the argument for it is.** Seeded from `luts[0]`
        #: because at construction the two really are the same thing — the reader
        #: installs one colour model and both read it — and they diverge only once
        #: `composite_image.setup_luts` gives each channel its own.
        self._color_model = Lut(self.luts[0].palette)
        self._calibration = calibration
        self.ignore_global_calibration = False
        self._in_global_cal_set_image = False
        self.composite = composite
        #: `CompositeImage.java:33` — `int mode = COLOR`, one of `composite_image`'s
        #: three. **`None` until something wraps the image**, where ij1's field exists
        #: (already holding COLOR) on an object that only comes into being by being
        #: wrapped — so the two agree wherever the value can be read, and `None` says
        #: *"not a composite"* rather than *"a composite with no mode"*. #52 added it,
        #: and `composite_image.wrap` is the only writer.
        self.display_mode = None
        #: `CompositeImage.java:37`'s `boolean customLuts`, and it decides whether a
        #: saved TIFF carries per-channel LUTs at all: `FileSaver.saveAsTiffStack` calls
        #: `saveDisplayRangesAndLuts`, whose second half is gated on
        #: `hasCustomLuts()` — `customLuts && mode!=GRAYSCALE` (`:728-730`).
        #:
        #: **It means "somebody chose these", not "these are per-channel".** ij1 sets it
        #: in exactly three places: `setChannelLut` in both arities (`:658`, `:675`), the
        #: copy constructor (`:620`), and `setupLuts` **only** for a channel whose LUT
        #: came out of a file's private tag 50839 (`:160`). A composite whose channel
        #: LUTs are the default red/green/blue that `setupLuts` invents leaves it false —
        #: which is why the reference's `hyper` specimen writes a `luts` metadata block
        #: and `rgb48`, built the same way but never assigned a LUT, does not.
        self.custom_luts = False
        #: **Whether this image's processor is an `IntProcessor` rather than a
        #: `ColorProcessor`** — signed 32-bit pixels in the same packed `int[]`. Added by
        #: [#93](https://github.com/aseeber/PyFiji/issues/93), whose `NewImage.createIntImage`
        #: is the only thing in the tree that produces one.
        #:
        #: Not an invented concept: ij1 stores the same bit under the same name on
        #: `ImageStack` (`ImageStack.java:24`) and reads it at `getProcessor:320-323` to
        #: decide which of the two classes to build over an `int[]`. What ij1 gets from the
        #: runtime class of `imp.ip`, PyFiji needs a field for, because ADR 0007 stores a
        #: plane as a numpy array and `uint32` cannot say which reading of its bits is meant.
        #:
        #: It is a **different** bit from `image_stack.Stack.signed_int`, and they disagree on
        #: purpose: `NewImage.createStack:73-74` sets the stack's only for `slices>1`, so a
        #: single-plane signed-int image has `imp.signed_int` true and its stack's false —
        #: measured, in `docs/wayfinder/new-image-reference.tsv`'s `signedint` column.
        #:
        #: The one observable it decides today is the palette: `IntProcessor`'s constructor
        #: calls `makeDefaultColorModel()` (`IntProcessor.java:20`), so a signed-int image
        #: carries the grey ramp where a `ColorProcessor` carries a `DirectColorModel` and no
        #: palette at all.
        self.signed_int = False
        #: `ImagePlus.java:91` — `private boolean openAsHyperStack`. Set by the `hyperstack=`
        #: header line (`FileOpener.java:479-481`) and by `CompositeImage.java:95-96`'s
        #: `channels!=stackSize`, and read by `StackWindow.addScrollbars` (`:56`), which
        #: is the *only* thing it decides here: whether the stack splits into one
        #: selector per axis or stays one selector of every plane. #52 added it because
        #: three of its rows are 22 or 44 px taller for having two or three.
        self.open_as_hyperstack = False
        #: `ImagePlus.java:68` — `protected boolean dimensionsSet`, written in exactly one
        #: place (`:1290`, the four-argument `setDimensions`) and read in exactly one
        #: (`CompositeImage.java:62`). It is a fact about **history**, not about shape:
        #: *did anybody declare the axes?* — which is why ADR 0007 can carry it even though
        #: the three dimensions themselves are the plane source's and cannot contradict the
        #: data. `custom_luts` above is the same kind of bit, and its comment says the same
        #: thing: it means *somebody chose these*.
        #:
        #: [#357](https://github.com/aseeber/PyFiji/issues/357) is what made it observable.
        #: `composite_image.wrap`'s docstring called `:62-63` an arm with no case, on the
        #: grounds that all three of #43's call sites require more than one channel;
        #: `Image ▸ Color ▸ Make Composite`'s `:47` arm hands the constructor a
        #: **single-channel** stack, and then whether it comes back as `2,1,1` or `1,2,1`
        #: is exactly this flag. Measured, one specimen digest under two shapes: `g8z2`
        #: answers `2,1,1` and `g8t3` answers `1,1,3`.
        self.dimensions_set = False
        # ImagePlus.java:99 — `private int[] position = {1,1,1}`, one-based.
        self._position = [1, 1, 1]
        #: `ImagePlus.java:83`'s `private int currentSlice`, a **second** store of where we
        #: are — the flat index, which only sometimes agrees with the triple above. See
        #: `set_current_slice`; #94 is where the disagreement became observable.
        self._current_slice = 1
        #: **ij1's three dimension *fields*, while they disagree with the plane source**, or
        #: `None` while there is nothing to disagree about.
        #:
        #: ADR 0007 has no such fields — `n_channels`/`n_slices`/`n_frames` are the plane
        #: source's own shape, so `dimensions()`'s docstring says *"there is nothing to
        #: repair here"*. ij1 does have them, and `verifyDimensions` repairs them **lazily**,
        #: from the four getters only (`ImagePlus.java:1281`, `:1291`, `:1301`, `:1340`). So
        #: between a `setStack(String, ImageStack)` that changed the stack's size and the next
        #: dimension *read*, ij1's `nSlices` is stale — and `setCurrentSlice` (`:1826-1828`)
        #: reads those raw fields rather than the getters.
        #:
        #: [#388](https://github.com/aseeber/PyFiji/issues/388) is the row that made it
        #: necessary. `ij.plugin.StackEditor.addSlice` is `setStack(null, stack); setSlice(n+1)` with
        #: nothing in between, so on ij1 `nSlices` is still the **old** count when
        #: `setCurrentSlice` asks whether one axis spans the stack — none does, and the
        #: position is left where it was. `docs/wayfinder/command-effects.tsv:177` records
        #: `img.slice=1>2` with `img.pos` **unmoved** at `1,1,1` on specimen a, which is that
        #: and nothing else.
        #:
        #: Written by `image_stack.set_stack` and read by `set_current_slice`, which
        #: **consumes** it. ij1's fields persist until a getter repairs them where this lasts
        #: one call; the difference is visible only to a caller that runs `setCurrentSlice`
        #: twice after one `setStack` with no dimension read between, and no row does.
        #: `dimensions`, `set_dimensions` and `set_position` clear it too, because all three
        #: are routes ij1 repairs through.
        self._stale_dimensions = None
        self.roi = None
        #: `ImagePlus.java:95`'s `private Overlay overlay`, backed by `self._overlay`
        #: through the `overlay` property below (ADR 0007 #650 addendum, Ruling R2):
        #: `None` stays `None`, an `ij1.overlay.Overlay` is kept verbatim (`is` identity
        #: preserved), and any bare `list` assigned is wrapped in `Overlay(val)`.
        self._overlay = None
        #: `ImagePlus.java:96`'s `private boolean hideOverlay`, written by
        #: `Image ▸ Overlay ▸ Hide Overlay` and read by `get_hide_overlay` below.
        #: Here because `Duplicator` guards all four of its overlay copies on it (#94).
        self.hide_overlay = False
        #: One label per plane in canonical order, or None. ij1 keeps these on the
        #: `ImageStack` (`ImageStack.setSliceLabel`) and this module stands in for
        #: it (ADR 0007); they are user-visible in the image window's subtitle and
        #: an ij1-written TIFF carries them in private tag 50839 (ADR 0012).
        self.slice_labels = None
        #: `ImagePlus.java:82`'s `private Properties properties` — the map
        #: `setProperty`/`getProperty` use, and **null until the first `setProperty`**,
        #: which is a state `getProperties()` can return and `Concatenator` counts
        #: (`Concatenator.java:183`, `:197`). `info` below is a view over its one
        #: long-standing entry.
        #:
        #: Untyped values on purpose: ij1 puts an `Integer`, a `String[]` and a
        #: `Properties[]` in here (`Concatenator.java:196-198`) and only `Info` is ever a
        #: string. Not to be confused with `props` below, which is the *other* map.
        self._properties: dict[str, object] | None = None
        #: `ImagePlus.java:104`'s `private Properties imageProperties` — the map `setProp`
        #: writes and `getProp` reads, **not** the one `setProperty`/`getProperty` use
        #: (`:82`). ij1 really has two, and they are not interchangeable: `Info` lives in
        #: the *other* one (which `info` above stands in for), and `getPropertiesAsArray`
        #: — the thing an ImageJ TIFF's `prop` metadata block is built from
        #: (`FileSaver.java:119`) — flattens **this** one. So a saved file carries these
        #: and not `Info`, and `Image ▸ Show Info...` prints both.
        #:
        #: A dict rather than a `Properties`, so the order is insertion order where ij1's
        #: is a `Hashtable`'s bucket order — see `file_saver._properties_as_array`, which
        #: is where that divergence becomes bytes.
        self.props: dict[str, str] = {}
        #: `ImagePlus.java:3509-3511`'s `hasImageStack()`, which is `stack!=null` — a
        #: **question about the session, not about the image**. `getStack()` creates that
        #: field lazily and caches it (`:1769-1786`), so an image acquires a stack the
        #: first time anybody asks for one.
        #:
        #: It is here because `FileSaver.saveAsTiff(path)` gates on it (`:104-108`): the
        #: slice label it copies into the saved file is one `getStack()` **derived** from
        #: the title and the `Info` property, so whether a single-image TIFF carries a
        #: `labl` metadata block depends on what touched the image earlier. ADR 0007 has
        #: no separate stack object to be null, so the flag is transcribed directly, seeded
        #: from `stack_size() > 1` (ij1's `ImagePlus(String, ImageStack)` constructor) and
        #: set by `materialise_stack()`. `docs/wayfinder/tiff-writer-reference.tsv` has both
        #: states — `singlemeta` and `derivedlbl` — and they differ by 56 bytes.
        self.has_stack = self.stack_size() > 1
        self.changes = False        # ImagePlus.java:50 — closing prompts to save
        # ImagePlus.java:62-64 — see the lock section on why this is three fields.
        self._locked = False
        self._locked_count = 0
        self._locking_thread = None
        self._lock_mutex = threading.RLock()
        # ImageProcessor.java:47-48 — the threshold lives on the processor in ij1.
        # See `is_threshold` for what asks, and `set_threshold` for the writer.
        self.min_threshold = NO_THRESHOLD
        self.max_threshold = NO_THRESHOLD
        #: `ImageProcessor.java:107`'s `protected int lutUpdateMode`, and **the value is
        #: Java's default for an `int` rather than a choice ij1 makes** — the field has no
        #: initialiser, so it is 0, which is `RED_LUT`. That is not decoration:
        #: `reset_binary_threshold` fires only in `NO_LUT_UPDATE`, so an image nobody has
        #: thresholded is protected from it by an accident of the language.
        #:
        #: Imported locally because `image_processor` imports this module — the same cycle
        #: `processor()` breaks the same way.
        from pyfiji.ij1.image_processor import RED_LUT
        self.lut_update_mode = RED_LUT
        #: `ImageProcessor.java:90-92`'s `baseCM` and `rLUT1`/`gLUT1`/`bLUT1`, which
        #: [#555](https://github.com/aseeber/PyFiji/issues/555) gave this port because
        #: **one measured cell turns on them**. ADR 0007's #154 addendum put the threshold
        #: *pair* here and said the three painting modes refuse by name; the four lines of
        #: `ThresholdAdjuster.java:452-453` then turned out to decide an outcome from
        #: `baseCM`'s nullity alone (`getCurrentColorModel() != getColorModel()` is `cm !=
        #: baseCM`), and `command-effects.tsv:158` records the two halves: the 8-bit
        #: specimen is auto-thresholded and the 16-bit one is not.
        #:
        #: `base_color_model` is `None` until a painting `set_threshold` forks the palette
        #: and `reset_threshold` puts it back; `_lut1` is the **unpainted** palette that
        #: fork captured, kept because ij1 keeps it and because `ShortProcessor`'s and
        #: `FloatProcessor`'s overrides rebuild the painted palette from it on every call
        #: rather than from the current one.
        self.base_color_model = None
        self._lut1 = None
        #: Set by the UI to whatever should redraw when a command finishes;
        #: `repaint_window` calls it. `ImagePlus.repaintWindow` is a no-op when
        #: `win==null` (`ImagePlus.java:1466-1469`), and so is this.
        self.repaint_listener = None
        #: ImageWindow.java:58's `running2`, relocated — see the animation section.
        #: The window still owns the *repaint*; `animate_listener` carries it, and is
        #: set only by a window that has an animation selector, which is ij1's
        #: `animationSelector!=null`.
        self.animating = False
        self.animate_listener = None
        #: Set by a window that has slice sliders. See `_set_sliders_enabled`:
        #: locking an image greys them out in ij1, and that is visible.
        self.sliders_enabled_listener = None
        # ImagePlus.java:104 — setDefaultDisplayRange's pair, per image.
        self._default_min = 0.0
        self._default_max = 0.0
        #: ImagePlus.java:73's `private FileInfo fileInfo`, set by `setFileInfo`
        #: (`:916-925`) and read back through `original_file_info` below. `None` until
        #: a reader attaches one, which is the state `Z Project...`'s output and every
        #: `ImagePlus.from_array` are in — and it is why `img.fi` reads `none` for
        #: 54 rows of #43's effect reference.
        self.file_info = None
        #: ImagePlus.java:72's `private String url`, set by the `ImagePlus(String
        #: pathOrURL)` constructor when the argument was a URL (`:154-155`). ij1 has
        #: **two** places a URL can live and they are filled by different code:
        #: this one by that constructor, and `fileInfo.url` by whoever opened the
        #: bytes. `original_file_info` is where the two meet.
        self.url = None
        #: ImagePlus.java:55's `protected ImageWindow win`, held **opaquely**. `show` puts whatever
        #: `show_listener` returns here and nothing in `ij1/` calls into it; it
        #: exists so `is_visible` can reproduce `show`'s own guard rather than a
        #: flag standing in for one. `repaint_listener` above is the same shape of
        #: dependency — a callable `ui/` owns — one step less opaque.
        self.win = None
        #: ImagePlus.java:94's `private ImageCanvas flatteningCanvas`. Non-null only
        #: between `flatten`'s `:3220` and `:3237`, and on the throwaway carrier rather
        #: than on the image being flattened — `get_canvas` is the one reader.
        self.flattening_canvas = None
        #: ImagePlus.java:102's `public boolean setIJMenuBar = Prefs.setIJMenuBar`.
        #: **Renamed with a leading underscore** — ij1 spells the field and its setter the
        #: same, and Python would have `setIJMenuBar(false)` shadow the method;
        #: `image_canvas._hide_zoom_indicator` is the same pair for the same reason and
        #: #597's `Recorder` rename is the rule. `set_ij_menu_bar` below is the method.
        #:
        #: **False**, and it is a platform reading rather than a preference:
        #: `Prefs.java:170` is `public static boolean setIJMenuBar = IJ.isMacOSX();` — not
        #: a key in the preferences file at all, so there is nothing for `ij1/prefs.py` to
        #: load and nothing a user can change. ADR 0001's target is Windows, where it is
        #: false, which means `show:533`'s `IJ.wait(25)` never fires in Fiji on this
        #: desktop either and the line already named inert there is inert in ij1 too.
        #: `Orthogonal_Views.calibrate:201`/`:210` therefore set to false a flag that was
        #: already false — transcribed because the statement is there, measured because
        #: the reference reads it back.
        self._set_ij_menu_bar = False
        #: `ImagePlus.java:103` — `private Plot plot`. Written by `set_plot` when a
        #: `Plot` is shown (`Plot.show:1643`) and read back by `get_plot`.
        self._plot = None

    # -- classmethod --------------------------------------------------------
    @classmethod
    def from_array(cls, title, arr, **kw):
        """The common case: a 2-D plane or a 3-D z-stack already in memory."""
        return cls(title, ArrayPlanes(arr), **kw)

    @classmethod
    def from_awt_image(cls, title, awt):
        """`new ImagePlus(String, Image)` -> `setImage(Image)`, ImagePlus.java:622-672.

        **The one seam both JDK-decoded routes go through**, which is the whole reason it
        is here and not two copies inside `opener`. `openJpegOrGif` and
        `openUsingImageIO` differ in *which* decoder ran and in whether an alpha image
        was composited first; from this line on they are the same code, and the
        representation ij1 ends up with is decided by exactly four facts about the image
        (`awt_image.AwtImage`) and by nothing about the format.

        THE BUFFEREDIMAGE PRELUDE IS THE HALF A SOURCE READING DROPS
        ===========================================================
        `Opener`'s dispatch is usually cited as the `LookUpTable` block at `:657-663`, and
        for the **Toolkit** route that is the whole of it: `Toolkit.createImage` returns a
        `sun.awt.image.ToolkitImage`, which is not a `BufferedImage`, so `:623`'s
        `instanceof` fails and the prelude is skipped entirely.

        `ImageIO.read` returns one, so the prelude runs — and it is what keeps a 16-bit
        PNG at sixteen bits::

            if (bi.getType()==TYPE_USHORT_GRAY) { setProcessor(null, new ShortProcessor(bi)); return; }
            else if (bi.getType()==TYPE_BYTE_GRAY) { setProcessor(null, new ByteProcessor(bi)); return; }

        Both of those constructors take the **raster's own DataBuffer** with no
        `PixelGrabber` in the path (`ShortProcessor.java:36-45`, `ByteProcessor.java:73-82`)
        and pass `cm = null`, so the processor has no colour model and synthesises the
        default grey ramp when asked — which is why `p-gry8` and `p-gry16` both record
        `256:f3a25aa9` while carrying no palette at all.

        MULTI-BAND BUFFEREDIMAGE SPLITTING
        ==================================
        `:632-638`'s multi-band arm — `nBands>1 && !rgb` — splits `(H, W, n_bands)`
        pixels into one stack slice per band (`GRAY16` when `uint16`, `GRAY32` when
        float, else `GRAY8`), matching `convertToImageProcessor(bi, b)` (`:680-699`).
        All currently measured JDK specimens arrive in `RGB_TYPES` or single-band.
        """
        from pyfiji.ij1 import awt_image
        from pyfiji.ij1.color_processor import pack_rgb
        from pyfiji.ij1.lut import Lut

        if awt.bi_type is not None:                            # :623
            if awt.n_bands > 1 and awt.bi_type not in awt_image.RGB_TYPES:   # :632-638
                arr = np.asarray(awt.pixels)
                stack = np.ascontiguousarray(np.moveaxis(arr, -1, 0))
                if arr.dtype == np.uint16:
                    img_type = GRAY16
                elif np.issubdtype(arr.dtype, np.floating):
                    img_type = GRAY32
                    stack = stack.astype(np.float32, copy=False)
                else:
                    img_type = GRAY8
                    stack = stack.astype(np.uint8, copy=False)
                return cls.from_array(title, stack, image_type=img_type)
            if awt.bi_type == awt_image.TYPE_USHORT_GRAY:      # :639-641
                return cls.from_array(title, awt.pixels, image_type=GRAY16)
            if awt.bi_type == awt_image.TYPE_BYTE_GRAY:        # :642-644
                return cls.from_array(title, awt.pixels, image_type=GRAY8)

        # :657-659 — `LookUpTable(image)` grabs a **1x1** rectangle just to read the
        # ColorModel (`LookUpTable.java:15-23`), so an `IndexColorModel` of *any* size
        # sends the image down the 8-bit path: 2 entries and 256 behave alike.
        if awt.palette is None:                                # mapSize == 0
            # :660-661 — `ColorProcessor(image)`, a PixelGrabber into an `int[]`.
            return cls.from_array(title, pack_rgb(awt.pixels), image_type=COLOR_RGB)
        # :662-663 — `ByteProcessor(image)`, which keeps the palette **indices** and
        # then rebuilds the `IndexColorModel` without its transparent entry
        # (`ByteProcessor.java:38-48`). That rebuild is `new IndexColorModel(8, mapSize,
        # reds, greens, blues)` — same size, same triples, only the transparency
        # forgotten — so it moves no key of the observable and `awt.transparent` is
        # simply not carried past here. Measured: `i-trans.gif` has
        # `tk.lut == ij.lut == 256:c267d12e`.
        return cls.from_array(title, awt.pixels, image_type=GRAY8,
                              luts=[Lut(awt.palette)])

    @classmethod
    def from_path_or_url(cls, path_or_url):
        """ImagePlus(String pathOrURL), ImagePlus.java:132-158.

            boolean isURL = pathOrURL.indexOf("://")>0;
            if (isURL) imp = opener.openURL(pathOrURL);
            else       imp = opener.openImage(pathOrURL);
            if (imp!=null) {
                if (imp.getStackSize()>1) setStack(imp.getTitle(), imp.getStack());
                else setProcessor(imp.getTitle(), imp.getProcessor());
                setCalibration(imp.getCalibration());
                properties = imp.getProperties();
                setFileInfo(imp.getOriginalFileInfo());
                setDimensions(...); setOverlay(...); setRoi(...);
                if (isURL) this.url = pathOrURL;
                setID();
            }

        A **classmethod and not a constructor**, for the reason `from_array` is one:
        `__init__` takes planes, and this one has to open something before it has any.
        Returns `None` where ij1 leaves a hollow `ImagePlus` with no processor — which
        is ij1's real behaviour and a worse one, since the caller then gets an object
        that throws on almost every method.

        `indexOf("://")>0` is the same `>0` as `url_opener.image_url`'s, and the same
        defect: a string *starting* with `://` reports 0 and is treated as a path.

        **THE COPY LIST IS THE BEHAVIOUR, and the display range is not on it.** That
        is not an omission at either end. `setStack` hands over the *same*
        `ImageStack`, and an `ImageStack` carries both the range and the palette on the
        processors inside it, so the outer image reads the inner one's through shared
        state rather than through an assignment. ADR 0007 moved the range onto the
        `ImagePlus` as one `Lut` per channel — so the equivalent of sharing the stack
        is passing `luts` **by reference**, which is what the constructor call below
        does, and the range and the LUT ride along exactly as ij1's do. An explicit
        `set_display_range(*imp.display_range())` here would be worse than redundant:
        `display_range` substitutes 0..255 for an *unset* 8-bit range, so re-setting it
        would turn an image whose range nothing had chosen into one whose range
        something had.

        **`composite` is deliberately not carried**, and #50 is where that paid off.
        ij1's outer image is a plain `ImagePlus` — the `CompositeImage` wrap happens
        *after* this returns, in `URLOpener` at `:42-51`, and its second arm re-derives
        the decision from `getNChannels()>1` plus a `mode=` in the description. Copying
        the reader's flag here would pre-empt that gate with a different rule: ADR 0007's
        flag is set for *any* multi-channel image (`opener.set_calibration`), where ij1's
        gate needs the description too — so `url_opener.refuse_composite` would have
        inherited the wrong condition rather than transcribing ij1's.

        **`slice_label_prop` is NOT carried, and #55 is where that was measured.** ij1 copies
        `properties = imp.getProperties()` (`:149`) — the map `Info` lives in — and says
        nothing about `imageProperties`, which is where `setProp` writes and so where
        `Slice_Label` lives (`:1525-1537`). So this copy **drops** the prop, and
        `ImagePlus.getStack()` then falls to its `getTitle()+"\\n"+info` arm for a one-slice
        image (`:1776-1780`).

        That is not a fine distinction: it is the whole of `CT (16-bit DICOM)`'s `img.labels`,
        and it makes the same row answer differently through two doors. Opened directly,
        `new Opener().openImage("ct.dcm.zip")` keeps the prop and labels the slice
        `ct.dcm\\n…`; opened through `File ▸ Open Samples`, which comes through here, the prop
        is gone and the label is `ct.dcm.tif\\n…`. Both measured in one launch —
        `docs/wayfinder/dicom-reference.tsv` has a `[menu]` block for exactly this — because
        no reading of the source settled which arm the reference had recorded.

        `setID` happens in `__init__`.
        """
        from pyfiji.ij1 import opener

        is_url = path_or_url.find("://") > 0                  # :138
        imp = (opener.open_url(path_or_url) if is_url          # :139-140
               else opener.open_image(path_or_url))            # :141-142
        if imp is None:                                        # :143
            return None
        out = cls(imp.title, imp.planes, image_type=imp.image_type,
                  luts=imp.luts, calibration=imp.calibration)  # :144-148
        # `setStack`/`setProcessor` hand over the same `ImageStack`, whose `cm` is what
        # every processor it builds carries — so the front processor's colour model does
        # ride across, where `compositeImage` and `openAsHyperStack` do not.
        out._color_model = imp._color_model                    # :144-147
        # `:149` is `properties = imp.getProperties()` — an assignment of the **map**, so
        # the two images share one, and an image that never had a property leaves this
        # null rather than acquiring an empty map. `out.info = imp.info` was the same
        # thing while `info` was a field and is not now: it would route through
        # `set_property`, which allocates before it tests for null (#91).
        out._properties = imp.get_properties()                 # :149 — `properties`
        # `slice_label_prop` is deliberately absent: `imageProperties` is not on the copy
        # list. See the docstring — it is a whole key of two rows' cells.
        out.slice_labels = imp.slice_labels
        out.file_info = imp.file_info                          # :150
        out.set_dimensions(imp.n_channels, imp.n_slices, imp.n_frames)   # :151
        out.overlay = imp.overlay                              # :152
        out.roi = imp.roi                                      # :153
        if is_url:                                             # :154-155
            out.url = path_or_url
        return out

    # -- dimensions --------------------------------------------------------
    @property
    def width(self):
        return self.planes.shape[4]

    @property
    def height(self):
        return self.planes.shape[3]

    @property
    def n_channels(self):
        return self.planes.shape[2]

    @property
    def n_slices(self):
        return self.planes.shape[1]

    @property
    def n_frames(self):
        return self.planes.shape[0]

    def dimensions(self):
        """ImagePlus.getDimensions, ImagePlus.java:1339-1349 — (w, h, nC, nZ, nT).

        ij1 calls `verifyDimensions()` first, which *repairs* the fields when
        they contradict the stack size. There is nothing to repair here: the
        shape is the source's own, so the invariant holds by construction rather
        than by correction. That absence is the point of ADR 0007.

        **There is one thing to repair, and #388 found it**: `_stale_dimensions`, which
        stands in for the interval in which ij1's fields have not been repaired yet. `:1340`
        calls `verifyDimensions()` and that call **writes the fields back**, so a
        `getDimensions()` is one of the four things that ends the interval. Clearing it here
        is that write.
        """
        self._stale_dimensions = None                     # :1340, `verifyDimensions()`
        return (self.width, self.height,
                self.n_channels, self.n_slices, self.n_frames)

    def set_dimensions(self, nC, nZ, nT):
        """ImagePlus.setDimensions, ImagePlus.java:1349-1362 — c, z, t in that order.

        ij1 sets three integers and calls `verifyDimensions`, which *repairs* them
        when the product disagrees with the stack size — quietly making an
        unlabelled stack `nSlices=stackSize, nChannels=1, nFrames=1`. Here there is
        nothing to repair and so nothing to trust: the product must equal the
        stack, and a caller who has it wrong gets an error rather than a silent
        reinterpretation. `Opener` tests the product before calling
        (`FileOpener.java:477`), so the guard is never the thing that fires in
        normal use.

        The planes are relabelled, not moved — see `PlaneSource.reshaped`. Argument
        order is ij1's own `(nChannels, nSlices, nFrames)`, which is the reverse of
        the canonical axis order; keeping ij1's order here and the array's order
        there is deliberate, because both appear in citations.

        **The count is the plane source's and not `stack_size()`'s**, which is a distinction
        that only exists as of #90: `getStackSize()` answers 1 for an image whose stack a
        destructive merge has emptied, and this guard is PyFiji's own invariant about the
        *data* rather than a transcription of anything ij1 reads. Calling the getter here
        would make `set_dimensions` refuse a legitimate reshape of a merged source's image.
        """
        n = self.n_channels * self.n_slices * self.n_frames
        if nC * nZ * nT != n:
            raise ValueError(
                f"{nC}x{nZ}x{nT} is {nC * nZ * nT} planes, but the stack has {n}")
        # ij1 assigns the three fields and then calls `verifyDimensions()` (`:1349-1350`),
        # which is the third of the four routes that end the stale interval — and the only
        # one that ends it by *setting* the fields rather than by repairing them. See
        # `_stale_dimensions`.
        self._stale_dimensions = None
        self.planes = self.planes.reshaped(nT, nZ, nC)
        if len(self.luts) != nC:
            # One LUT per channel is ADR 0007's invariant; re-cutting the axes can
            # change how many channels there are, so the store follows.
            base = self.luts[0]
            self.luts = [base.copy() for _ in range(nC)]
        self._position = [1, 1, 1]
        self._current_slice = 1
        # `:1290`, and it is the **last** statement of the four-argument overload — after
        # the `updateWin` block, so an image whose dimensions were set by a caller that
        # asked for no window still carries the flag. One writer, one reader
        # (`CompositeImage.java:62`); see the field.
        self.dimensions_set = True

    def stack_size(self):
        """ImagePlus.getStackSize, ImagePlus.java:1238-1246 — and it can **lie**.

            if (stack==null || oneSliceStack)
                return 1;
            else {
                int slices = stack.size();
                if (slices<=0) slices = 1;
                return slices;
            }

        `nC * nZ * nT` is the answer whenever the stack agrees with the shape, which is
        every case until something deletes slices out from under it — and
        `RGBStackMerge.mergeChannels(images, false)` does exactly that
        (`RGBStackMerge.java:308-309`). Then `stack.size()` is 0 and the `slices<=0` clamp
        turns it into **1**, so a three-slice image whose slices a merge has just eaten
        reports a stack size of 1 rather than 0 or 3. Measured, #90's `srcstacksizes`
        column: `3 -> 1` on every `keep=false` row with a stack in it.
        """
        # `stack==null` is the no-cache case, and `nC*nZ*nT` is ADR 0007's shape — which
        # is what `oneSliceStack`'s `return 1` amounts to for a single-plane image.
        if self._stack is None:
            return self.n_channels * self.n_slices * self.n_frames
        return max(self._stack.size(), 1)                       # :1242-1244

    def image_stack_size(self):
        """ImagePlus.getImageStackSize, ImagePlus.java:1249-1257 — **`stack_size` without
        the lie**, and here the two are one answer.

            if (stack==null)
                return 1;
            else {
                int slices = stack.size();
                if (slices==0) slices = 1;
                return slices;
            }

        ij1 keeps two stack-size methods and they differ by exactly two things: the
        `oneSliceStack` short-circuit, which this one has not got, and `slices<=0` against
        `slices==0`, which can only differ for a negative size no `ImageStack` produces. So
        the whole of the difference is `oneSliceStack` — a field ADR 0007 has no equivalent
        of, because the count lives in the shape and a cached stack is a view of it.

        **PyFiji's two bodies are therefore identical, and that is a divergence rather than
        a duplication.** ij1 answers `1` here and `1` there for a one-slice cached stack, so
        no *reachable* image tells them apart either; the field's effect is to make
        `getStackSize` answer 1 for an image whose stack has more in it, which needs
        `setStack` to have left the flag set and it does not. Declared as its own method
        anyway, because `StackPlotter.run:37` calls this one and not the other, and a
        transcription that silently redirected the call would make that reading
        unrecoverable.

        [#389](https://github.com/aseeber/PyFiji/issues/389), which is the first row to read
        it. `docs/wayfinder/stack-plotter-reference.tsv`'s `dims` group records both answers
        and `oneSliceStack` beside them on all ten of its specimens.
        """
        if self._stack is None:                                 # :1250-1251
            return self.n_channels * self.n_slices * self.n_frames
        return max(self._stack.size(), 1)                       # :1253-1255

    # -- the property map --------------------------------------------------
    def set_prop(self, key, value) -> None:
        """ImagePlus.setProp, ImagePlus.java:1525-1537.

            if (key==null) return;
            if (value==null || value.length()==0) imageProperties.remove(key);
            else { imageProperties.setProperty(key, value); ... }

        **An empty string deletes**, which is not the same as storing one — and it is
        observable in a saved TIFF, where a stored empty value would be a `prop` entry
        with a zero byte count and a deleted one is no entry at all. A null key is a
        silent no-op rather than an error.

        The `CompositeProjection` special case (`:1534-1535`) calls
        `Channels.updateChannels()`, a dialog refresh with no PyFiji counterpart and no
        effect on the stored value.
        """
        if key is None:                                            # :1526-1527
            return
        if value is None or value == "":                           # :1530-1531
            self.props.pop(key, None)
        else:                                                      # :1532-1533
            self.props[key] = value

    def get_prop(self, key):
        """ImagePlus.getProp, ImagePlus.java:1512-1518 — `imageProperties`, not `properties`."""
        return self.props.get(key)

    def get_numeric_prop(self, key: str) -> float:
        """ImagePlus.getNumericProp, ImagePlus.java:1572-1577."""
        from pyfiji.ij1 import results_table

        if not self.props:                                         # :1573-1574
            return math.nan
        val = self.get_prop(key)                                   # :1576
        if val is None:
            return math.nan
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return float(val)
        return results_table.parse_double(str(val), math.nan)      # :1576

    @property
    def slice_label_prop(self):
        """`getProp("Slice_Label")` — the entry `getStack()` reads before `Info`.

        A view of `props` rather than a field of its own, because ij1 has one map and two
        spellings of the same state would be two things to keep in step. `FolderOpener`
        sets it when an import came out one slice long (`FolderOpener.java:425-431`), so
        the single file behind a one-slice stack is named where a longer one names
        nothing; `opener` sets it from a length-one `sliceLabels` in a TIFF's private tag
        (`FileOpener.java:162-163`).

        Distinct from `slice_labels`: ij1 reads this only in `ImagePlus.getStack()`, to
        label the stack it builds for an image that has none (`:1776-1781` — **`:1487`
        until #55, which was wrong and is the rule `slice_label` transcribes**), so on a
        stack that already exists it is inert and merely recorded. Measured null for the
        milestone's 17-slice import (`import-quirks.tsv`).
        """
        return self.props.get("Slice_Label")

    @slice_label_prop.setter
    def slice_label_prop(self, value):
        self.set_prop("Slice_Label", value)

    # -- `properties`, the other map ----------------------------------------
    def set_property(self, key, value):
        """setProperty, ImagePlus.java:1664-1671 — and **a null value removes the key**.

            if (properties==null) properties = new Properties();
            if (value==null) properties.remove(key);
            else properties.put(key, value);

        The allocation happens **before** the null test, so `setProperty(key, null)` on an
        image that has never had a property leaves it with an *empty* map rather than a
        null one — and `getProperties()` can then answer non-null with nothing in it.
        `Concatenator` is what makes that observable: it puts every source's
        `getProperties()` into the result's `Stacks Properties` array (`:183`, `:197`), so
        the difference between null and empty is a slot in a committed reference row.

        A `Hashtable` in ij1, so a null **key** would throw and a null value could not be
        stored — which is the whole reason the remove arm exists.
        """
        if self._properties is None:                               # :1665-1666
            self._properties = {}
        if value is None:                                          # :1667-1668
            self._properties.pop(key, None)
        else:                                                      # :1669-1670
            self._properties[key] = value

    def get_property(self, key):
        """getProperty, ImagePlus.java:1652-1657 — null when the map itself is null."""
        if self._properties is None:                               # :1653-1654
            return None
        return self._properties.get(key)                           # :1656

    def get_properties(self):
        """getProperties, ImagePlus.java:1674-1676 — *"May return null"*, and it does.

        ij1 hands back the map itself, not a copy, which is how
        `ImagePlus(String pathOrURL)`'s `properties = imp.getProperties()` (`:149`) leaves
        two images sharing one map. Transcribed as the same aliasing rather than a copy.
        """
        return self._properties

    # -- reading a key out of the metadata ----------------------------------
    def get_string_property(self, key):
        """getStringProperty(String), ImagePlus.java:1441-1460 — **three sources, in order**.

            if (key==null) return null;
            if (isDicomTag(key)) return DicomTools.getTag(this, key);
            if (getStackSize()>1) {
                String label = getStack().getSliceLabel(getCurrentSlice());
                if (label!=null && label.indexOf('\\n')>0) { ... }
            }
            Object obj = getProperty("Info");
            if (obj==null || !(obj instanceof String)) return null;
            return getStringProperty(key, (String)obj);

        ij1's own javadoc calls it *"the string value from the "Info" property string"*, and
        that is the third of the three: a DICOM tag, then the **current slice's** label, then
        `Info`. The middle one is why the method is not a lookup — on a stack, the answer
        depends on which slice is showing.

        **The DICOM arm delegates to `ij1/dicom_tools.py`** (`DicomTools.getTag(this, key)`,
        `ImagePlus.java:1445`), checking the current slice's label (`\n`-delimited tag dump)
        first when stacked and falling back to `"Info"`.

        `ij.plugin.StackMaker` is the first caller (`StackMaker.java:55`), and **two of the
        three sources are statically unreachable from it**: `xMontage` is eight characters,
        and `StackMaker.run:24-26` has just returned on `getStackSize()>1`.
        """
        from pyfiji.ij1 import dicom_tools, image_stack

        if key is None:                                            # :1442-1443
            return None
        if self._is_dicom_tag(key):                                # :1444
            return dicom_tools.get_tag(self, key)                  # :1445
        if self.stack_size() > 1:                                  # :1446
            stack2 = image_stack.stack_of(self)                    # :1447
            label = stack2.get_slice_label(self.current_slice)     # :1448
            if label is not None and label.find("\n") > 0:         # :1449
                value = self._string_property(key, label)          # :1450
                if value is not None:                              # :1451
                    return value                                   # :1452
        obj = self.get_property("Info")                            # :1455
        if obj is None or not isinstance(obj, str):                # :1456-1457
            return None
        return self._string_property(key, obj)                     # :1459

    def _is_dicom_tag(self, key):
        """isDicomTag(String), ImagePlus.java:1462-1472 — nine characters and a comma.

            if (key.length()!=9 || key.charAt(4)!=',') return false;
            key = key.toLowerCase();
            for (int i=0; i<9; i++) {
                char c = i!=4?key.charAt(i):'0';
                if (!(Character.isDigit(c)||(c=='a'||...||c=='f'))) return false;
            }

        A shape test and not a dictionary lookup: `0018,0050` passes and so does `ffff,ffff`.
        The comma's own position is skipped by substituting `'0'` for it rather than by
        skipping the index, which is why the loop runs nine times and not eight.

        **`str.isdecimal` and not `str.isdigit`.** `Character.isDigit` is true for exactly the
        Unicode decimal digits, which is what `isdecimal` tests; `isdigit` additionally admits
        superscripts, so `"¹²³4,5678"` would be a DICOM tag here and is not one in ij1.
        `image_properties.py`'s `Character.isLetter` note is the same reading one method over.
        """
        if len(key) != 9 or key[4] != ",":                         # :1463-1464
            return False
        key = key.lower()                                          # :1465
        for i in range(9):                                         # :1466
            c = key[i] if i != 4 else "0"                          # :1467
            if not (c.isdecimal() or c in "abcdef"):               # :1468
                return False                                       # :1469
        return True                                                # :1471

    def _string_property(self, key, info):
        """getStringProperty(String, String), ImagePlus.java:1485-1501 — **three spellings**.

        `key: ` first, then `key = `, then `key=` — ij1's own comments call the second
        *"Bio-Formats metadata"* and the third *"'=' with no spaces"*, which is the one
        `ij.plugin.MontageMaker` writes (`MontageMaker.java:244`).

        **The value is the rest of the line**, not a token: everything from the character
        after the key up to the next newline, or to the end of the string when there is
        none. So `xMontage=4 ` answers `"4 "` and `info` one frame up hands that to a parser.
        A key that ends the string exactly answers `""` rather than `None` (`:1494-1495`),
        which is a *found* empty value and is why the two cannot be collapsed.
        """
        index1 = self._find_key(info, key + ": ")                  # :1487
        if index1 < 0:                                             # :1488
            index1 = self._find_key(info, key + " = ")             # :1489
        if index1 < 0:                                             # :1490
            index1 = self._find_key(info, key + "=")               # :1491
        if index1 < 0:                                             # :1492
            return None                                            # :1493
        if index1 == len(info):                                    # :1494
            return ""                                              # :1495
        index2 = info.find("\n", index1)                           # :1496
        if index2 == -1:                                           # :1497
            index2 = len(info)                                     # :1498
        return info[index1:index2]                                 # :1499-1500

    def _find_key(self, s, key):
        """findKey(String, String), ImagePlus.java:1506-1516 — ij1's own *"words merely
        ending with 'key' don't qualify"*.

            int i = s.indexOf(key);
            if (i<0) return -1;
            while (i>0 && Character.isLetterOrDigit(s.charAt(i-1)))
                i = s.indexOf(key, i+key.length());
            if (i>=0) return i + key.length();
            else return -1;

        **The guard is one character wide and it is a letter-or-digit test, not a word
        boundary.** `MyxMontage=1` does not match `xMontage=`, and neither does `4xMontage=`;
        `-xMontage=` does, because a hyphen is neither. The loop exits on `i==-1` through its
        own `i>0` conjunct, so the `-1` falls out of the bottom without a second test.

        `str.isalpha` is `Character.isLetter` and `str.isdecimal` is `Character.isDigit` —
        see `_is_dicom_tag` on why the second is not `str.isdigit`.
        """
        i = s.find(key)                                            # :1507
        if i < 0:                                                  # :1508
            return -1                                              # :1509
        while i > 0 and (s[i - 1].isalpha() or s[i - 1].isdecimal()):   # :1510
            i = s.find(key, i + len(key))                          # :1511
        if i >= 0:                                                 # :1512
            return i + len(key)                                    # :1513
        return -1                                                  # :1515

    @property
    def info(self):
        """`getProperty("Info")` — what `Image ▸ Show Info...` prints above ij1's own
        dimension block (`ImagePlus.java:1655`), and where a TIFF's `fi.info` lands
        (`FileOpener.java:290-291`).

        A view over `_properties` rather than a field of its own, for the reason
        `slice_label_prop` is a view over `props`: ij1 has one map per spelling and two
        homes for one entry would be two things to keep in step. It was a plain field until
        #91, which needed the map — `Concatenator` writes three other keys into it and
        counts whether a source has any at all.
        """
        return None if self._properties is None else self._properties.get("Info")

    @info.setter
    def info(self, value):
        self.set_property("Info", value)

    # -- flattening and refilling `props` ----------------------------------
    def properties_as_array(self):
        """getPropertiesAsArray, ImagePlus.java:1580-1592 — `(k, v, k, v, ...)`.

            if (imageProperties==null || imageProperties.size()==0) return null;
            for (Enumeration en=imageProperties.keys(); ...) { props[i++]=key; props[i++]=value; }

        A flat tuple of alternating keys and values, in the `Properties` object's own
        enumeration order — **which is a `Hashtable`'s, and it reaches the file.** The `prop`
        entries of an ImageJ TIFF's private tag 50839 come out in exactly this order, so
        "unspecified" is not a licence to use insertion order: `tiff-writer-reference.tsv`'s
        `stack8lbl` specimen sets `alpha` then `beta` and ij1 writes `beta|two|alpha|one`.

        So `hashtable_order` reproduces it, and PyFiji's dict is the *insertion* record the
        enumeration is computed from. See that function for the three things it depends on.

        **It lived in `file_saver` until #94**, which needed it for `createImagePlus` — one
        of `Duplicator`'s four doors flattens the map and refills it on the output
        (`Duplicator.java:267`, `:310`, `:380`), and a copy whose *insertion* order differs
        from the original's would write a differently ordered `prop` block after one round
        trip. It is a method of `ImagePlus` in ij1 and now here too; `file_saver` calls it.
        """
        if not self.props:                                         # :1581-1582
            return ()
        out = []
        for key in hashtable_order(list(self.props)):              # :1585-1590
            out.append(key)
            out.append(self.props[key])
        return tuple(out)

    def set_properties(self, props):
        """setProperties, ImagePlus.java:1617-1628 — **and the first line is the finding.**

            imageProperties = null;
            if (props==null) return;
            for (int i=0; i<props.length; i+=2) setProp(props[i], props[i+1]);

        **The map is cleared before the null test**, so `setProperties(null)` is not "leave
        it alone" — it is *"remove every property"*. `Duplicator` passes
        `imp.getPropertiesAsArray()` (`:267`, `:310`, `:380`) and that method returns
        **null** for an image with no properties (`:1581-1582`), so the two compose into a
        no-op for the common case and into a wipe for a target that had properties of its
        own. Nothing in `Duplicator` reaches the second, because its targets are one line old
        — but `createImagePlus` calls it too, and there the order matters: `Info` goes into
        the *other* map (`:2653-2655`) and survives this, which is why the two copies are not
        interchangeable.

        The loop steps by two with no length check, so an odd-length array raises in ij1 as
        well; the exception class is what differs, and no caller in the tree passes one.
        """
        self.props = {}                                            # :1618
        if props is None:                                          # :1619-1620
            return
        for i in range(0, len(props), 2):                          # :1622-1627
            self.set_prop(props[i], props[i + 1])

    # -- the lazily built stack --------------------------------------------
    def has_image_stack(self) -> bool:
        """ImagePlus.hasImageStack, ImagePlus.java:3509-3511 — `return stack!=null`.

        See `has_stack` in `__init__` for why this is state rather than a derivation, and
        `file_saver.save_as_tiff` for the one thing that reads it.
        """
        return self.has_stack

    def set_has_stack(self) -> None:
        """`stack = theStack` — the **constructor's** door, `ImagePlus.java:129-135`.

        `new ImagePlus(String, ImageStack)` makes `stack` non-null whatever its size, and
        stores no label. That is the whole difference from `materialise_stack`, which is
        `getStack()`'s door and derives one; the two were one method until #94, where a
        one-plane `ImageStack` handed to the constructor grew a label out of its `Info` that
        ij1 never gives it.
        """
        self.has_stack = True                                  # :131

    def materialise_stack(self) -> None:
        """`ImagePlus.getStack()`'s side effect, ImagePlus.java:1769-1786.

        ij1's getter *builds* the stack, caches it and sets `oneSliceStack`; every caller
        that wanted only to read a slice has also changed the image. ADR 0007 leaves
        nothing to build — `PlaneSource` already is the stack — so what is left of that
        method is the flag, and this is the one line of it that outlives the call.

        Named as a mutation on purpose. `tools/tiff_writer_survey.py`'s `derivedlbl` specimen
        is the caller reproducing a session in which something already asked.

        **And the derived label is stored here rather than re-derived on every read**, which is
        #94's correction. ij1 computes it once, inside the `stack==null` arm, and hands it to
        `addSlice` (`:1776-1781`) — so afterwards it is an ordinary stack label and nothing
        distinguishes it from one a file supplied. Deriving it on each read instead made it
        *permanent*: an image built from a one-slice `ImageStack` (`:129-135`, where `stack` is
        never null) would grow a label out of its `Info` that ij1 never gives it, which is what
        `Concatenator`'s `inf8` source measures. So the flag and the label move together, and
        `set_has_stack` is the other door — the constructor's, which stores no label.
        """
        if not self.has_stack and self.stack_size() == 1:      # :1771
            label = self.derived_slice_label()                 # :1776-1780
            if label is not None and self.slice_labels is None:
                self.slice_labels = (label,)                   # :1781
        self.has_stack = True                                  # :1783-1785

    def slice_label(self, n):
        """`ImageStack.getSliceLabel(n)`, **including where a one-slice label comes from**.

        ADR 0007 folded `ImageStack` into this class, so `getStack().getSliceLabel(n)` is one
        call here. The half worth transcribing is the one that has no stack to read from:
        `ImagePlus.getStack()`'s `if (stack==null)` branch invents a label for the one-slice
        stack it builds (`ImagePlus.java:1771-1786`), and it does so in three steps::

            String label = getProp("Slice_Label");                        // :1776
            if (label==null) {
                String info = (String)getProperty("Info");
                label = info!=null?getTitle()+"\\n"+info:null; // DICOM metadata   // :1778-1779
            }
            s.addSlice(label, ip2);                                       // :1781

        **The comment on `:1779` is ij1's own and it names the case.** A DICOM's whole tag
        dump is its `Info` property (`DICOM.java:161`), so the label of a single-frame study
        is the title, a newline, and every tag — which is why `Cardio (RGB DICOM)`'s
        `img.labels` and `img.prop` are two digests over one string. #55 is the first ticket
        with a row that reaches the second arm; `CT (16-bit DICOM)` reaches the first, because
        the TIFF it was converted into carries that same label back in private tag 50839 and
        `FileOpener.java:162-163` puts a length-one `sliceLabels` into the prop.

        The three arms are ordered and the order is the finding: a `Slice_Label` prop
        **wins over** `Info`. Getting that backwards gives an image with both a prop and an
        `Info` the wrong label, and both DICOM rows have both.

        **Read-only as of #94** — the derivation moved to `derived_slice_label` and is applied
        once, by `materialise_stack`. This method answers the store, plus that derivation
        for an image that has not been asked for a stack yet: `getStack()` is the only thing in
        ij1 that derives, so an image whose `stack` is already non-null has whatever labels its
        stack holds and no more.
        """
        if self.has_stack or self.stack_size() > 1 or self.slice_labels is not None:
            labels = self.slice_labels or ()
            return labels[n - 1] if n - 1 < len(labels) else None
        return self.derived_slice_label()

    def set_slice_label(self, label, n):
        """`ImageStack.setSliceLabel(String, int)`, ImageStack.java:253-256 — and it is
        **silent**.

            if (n>=1 && n<=nSlices) label[n-1] = sliceLabel;

        A guard, not a raise, unlike `getSliceLabel`'s — the pair `slice_label` reads for is
        two spellings of one bounds check four lines apart in ij1, and a caller that writes
        past the end gets no complaint. `image_stack.Stack` carries the same method for the
        adapter's side of ADR 0007; this is the door on the canonical store, beside the getter,
        and the two agree because `stack_of` and `set_stack` are the bridge.

        **A written `None` is stored, and that is not the same as no labels.** `slice_labels`
        being `None` means *this image has no label store*, which sends `slice_label` to
        `derived_slice_label` — so writing `None` into every slot by clearing the attribute
        would let a one-slice image's `Info` **re-derive** the label the caller just removed.
        `SimpleCommands.removeStackLabels` is the caller that makes it observable
        (`simple_commands.py`), and ij1 has the same distinction for the same reason: its array
        holds an explicit `null`, and only a null *array* means there is nothing to read.

        The store materialises on first write for a stack that had no labels at all, since
        that is what ij1's array already is — allocated with the stack, all entries null.
        """
        if not 1 <= n <= self.stack_size():                     # :254
            return
        labels = list(self.slice_labels or [None] * self.stack_size())
        labels[n - 1] = label
        self.slice_labels = labels

    def derived_slice_label(self):
        """The label `getStack()`'s `stack==null` arm invents, ImagePlus.java:1776-1780.

        Split out of `slice_label` by #94 so that `materialise_stack` can store it the way ij1
        does. The three arms and their order are documented there; this is the pair of them
        that does not read the store.
        """
        if self.slice_label_prop is not None:                       # :1776
            return self.slice_label_prop
        if self.info is not None:                                   # :1778-1779
            return f"{self.title}\n{self.info}"
        return None

    def short_slice_label(self, n=None):
        """ImageStack.getShortSliceLabel, ImageStack.java:281-294.

        **Lives here rather than on a stack class** because ADR 0007 folded ij1's
        `ImageStack` into `PlaneSource` plus this class, and the labels came with it.

        Three rules, and the middle one is easy to miss:

          * `\\n` at index 0 returns **None**, not the empty string (`:285`), so a
            label that begins with a newline is no label at all; further along it
            truncates (`:286-287`).
          * A 4-character tail starting `.` is dropped as an extension — but only if
            the last character is **not a digit** (`:289-290`), so `slice.tif` loses
            its suffix and `scan.001` keeps it.
          * The 60-char truncation is **silent** here (`:291-292`). The single-image
            branch of `createSubtitle` appends `...` when it truncates
            (`ImageWindow.java:338`); this one does not.

        Returns None when there is no label, which is what the milestone's own import
        produces — #35 measured `FolderOpener`'s labels as empty, and #36 saw the
        subtitle come back without a `(label)` term because of it.

        **The three rules moved out to `shorten_slice_label` in
        [#388](https://github.com/aseeber/PyFiji/issues/388)**, and the store lookup is all
        that is left here. `ij.plugin.StackEditor.convertStackToImages` asks the same
        question of an `image_stack.Stack` rather than of an image, and ADR 0007 gives those
        two different label stores — so the rules had to stop being a method body before
        there could be a second door onto them without a second copy of them.
        """
        if n is None:
            n = self.current_slice
        labels = self.slice_labels
        if not labels or not (1 <= n <= len(labels)):
            return None
        return shorten_slice_label(labels[n - 1])

    def short_title(self):
        """ImagePlus.getShortTitle, ImagePlus.java:1176-1189 — **and the two arms disagree**.

            String title = getTitle().trim();
            int index = title.lastIndexOf('.');
            boolean fileName = index>0;
            if (fileName) {
                title = title.substring(0, index);
                title = title.replaceAll(" ","");
            } else {
                index = title.indexOf(' ');
                if (index>-1 && !fileName)
                    title = title.substring(0, index);
            }

        **A title that looks like a file name loses its extension and *every* space; one
        that does not loses everything from its first space on.** So `blobs 2.tif` is
        `blobs2` and `blobs 2` is `blobs`, which is not the same rule applied twice — it is
        two rules chosen by whether a dot appears anywhere past index 0. `.tif` alone has
        its dot at index 0, so `fileName` is false and the whole name survives.

        `lastIndexOf`, so `a.b.tif` keeps `a.b`; and no length test on the tail, so
        `mask.something` loses `.something` entire. `short_slice_label` above is the
        neighbouring rule with the 4-character-and-not-a-digit test, and the pair is worth
        reading together: two extension-strippers in one class that agree on almost nothing.

        One caller, `EDM.run:216` (`edm.EDM.run`), which builds `"EDM of "+shortTitle` for
        an output window — reachable only through `EDM.setOutputType`, so the title is
        transcribed and unasserted against a running Fiji. `docs/wayfinder/edm-rows.md` §4.
        """
        title = self.title.strip()                          # :1177
        index = title.rfind(".")                            # :1178
        if index > 0:                                       # :1179-1182
            return title[:index].replace(" ", "")
        index = title.find(" ")                             # :1184-1186
        if index > -1:
            return title[:index]
        return title                                        # :1188

    def n_dimensions(self):
        """ImagePlus.getNDimensions, ImagePlus.java:1301-1308 — 2 to 5.

        Counts only axes longer than 1, so a 5-D array of shape (1, 17, 1, h, w)
        is three-dimensional.
        """
        return 2 + sum(1 for n in (self.n_channels, self.n_slices,
                                   self.n_frames) if n > 1)

    def is_hyperstack(self):
        """ImagePlus.isHyperStack, ImagePlus.java:1296-1298."""
        return self.n_dimensions() > 3

    # -- the index arithmetic ----------------------------------------------
    def stack_index(self, c, z, t):
        """ImagePlus.getStackIndex, ImagePlus.java:1916-1924 — one-based.

        ij1 writes the arithmetic out:

            return (frame-1)*nChannels*nSlices + (slice-1)*nChannels + channel;

        which is precisely the C-order flat index into (nT, nZ, nC), plus one.
        So it is derived here rather than copied, and `tests/test_image_plus.py`
        asserts the two agree across a sweep of shapes.

        The **clamping is transcribed**, because it is observable: ij1 silently
        pulls each coordinate into range rather than raising
        (`ImagePlus.java:1917-1922`), so `stack_index(99, 1, 1)` on a
        single-channel image is the first plane and not an error.
        """
        c = min(max(c, 1), self.n_channels)
        z = min(max(z, 1), self.n_slices)
        t = min(max(t, 1), self.n_frames)
        flat = np.ravel_multi_index(
            (t - 1, z - 1, c - 1),
            (self.n_frames, self.n_slices, self.n_channels))
        return int(flat) + 1

    def position_from_index(self, n):
        """ImagePlus.convertIndexToPosition, ImagePlus.java:1948-1957 — (c, z, t).

        The inverse, and ij1 *raises* here rather than clamping (`:1949-1950`) —
        the asymmetry with `getStackIndex` is ij1's, not a slip.
        """
        if n < 1 or n > self.stack_size():
            raise ValueError(f"n out of range: {n}")
        t, z, c = np.unravel_index(
            n - 1, (self.n_frames, self.n_slices, self.n_channels))
        return int(c) + 1, int(z) + 1, int(t) + 1

    # -- position ----------------------------------------------------------
    @property
    def position(self):
        """(c, z, t), one-based — ij1's `position` field, ImagePlus.java:99."""
        return tuple(self._position)

    def set_position(self, c, z, t):
        """ImagePlus.setPosition, ImagePlus.java:1853-1878. Clamps, as ij1 does.

        **Writes both stores**, because ij1's does: `setSlice(index)` and then
        `updatePosition(c, z, t)` (`:1870-1871`). See `set_current_slice` on why they are two.
        """
        # ij1 clamps through `getNChannels()`/`getNSlices()`/`getNFrames()` (`:1856-1861`),
        # and each of those repairs the fields — so reaching this method is one of the four
        # ways the stale interval ends. See `_stale_dimensions`.
        from pyfiji.ij1.composite_image import COLOR

        old_c = self._position[0]
        self._stale_dimensions = None
        self._position = [min(max(c, 1), self.n_channels),
                          min(max(z, 1), self.n_slices),
                          min(max(t, 1), self.n_frames)]
        self._current_slice = self.stack_index(*self._position)   # :1870
        if (self.composite and self.display_mode == COLOR
                and self.win is not None and self._position[0] != old_c):
            self._color_model = self.luts[self._position[0] - 1]
            self.base_color_model = None
            self._lut1 = None

    def set_current_slice(self, n):
        """`setCurrentSlice(int)`, ImagePlus.java:1823-1829 — **and it only sometimes agrees
        with `position`.**

            currentSlice = slice;
            int stackSize = getStackSize();
            if (nChannels==stackSize) updatePosition(currentSlice, 1, 1);
            if (nSlices==stackSize)   updatePosition(1, currentSlice, 1);
            if (nFrames==stackSize)   updatePosition(1, 1, currentSlice);

        **Three `if`s and not one `if/else if/else`, and no fallback.** A flat index is turned
        back into a `(c, z, t)` triple only when *one* axis spans the whole stack; for a real
        hyperstack — 1×3×2, say — none of the three tests holds and the triple is **left where
        it was**. So `setSlice(3)` on such an image moves `currentSlice` to 3 and leaves
        `getZ()` answering 1, and the two stores mean different things until something calls
        `setPosition`.

        PyFiji derived `current_slice` from `position` until #94, which is one store where ij1
        has two — right for every specimen whose stack is one axis (`st8`, `tser`, `cmp1`) and
        wrong for the three that are not. What made it visible is that `Duplicator` reads
        **both**: `duplicateHyperstack` takes its range from `imp.getSlice()` (the *triple*,
        `:568`) while `run(String)`'s tail restores `imp.getCurrentSlice()` (the *index*,
        `:113`). So a click on `Image ▸ Duplicate...` over slice 3 of a 1×3×2 hyperstack
        duplicates **z1t1** and not z3t1 — measured, `labels='z1t1'` in the reference's `cmd`
        and `intr` rows, and PyFiji answered z3t1 with one store.

        Note ij1 writes `currentSlice` **unclamped** here; `getCurrentSlice()` is where the
        `<1` and `>stackSize` repairs happen (`:1816-1820`), so a stale index is corrected on
        the way out rather than on the way in.
        """
        self._current_slice = n                                   # :1824
        # **The raw fields, not the getters** — `:1826-1828` reads `nChannels`/`nSlices`/
        # `nFrames` directly and never calls `verifyDimensions`, so a stack whose size has
        # just changed under a `setStack(String, ImageStack)` is compared against the
        # dimensions it had *before*. See `_stale_dimensions`, and read it before
        # `stack_size()` below: that call goes through the shape and would end the interval.
        fields = self._stale_dimensions
        self._stale_dimensions = None
        size = self.stack_size()
        n_channels, n_slices, n_frames = (
            fields if fields is not None
            else (self.n_channels, self.n_slices, self.n_frames))
        if n_channels == size:                                    # :1826
            self._position = [n, 1, 1]
        if n_slices == size:                                      # :1827
            self._position = [1, n, 1]
        if n_frames == size:                                      # :1828
            self._position = [1, 1, n]

    def set_slice(self, n):
        """ImagePlus.setSlice, ImagePlus.java:1966 — the flat index, and *sometimes* the
        position with it.

        The triple is `set_current_slice`'s business and it updates it only when one axis
        spans the stack — see that method, which is where #94's hyperstack rows live. Reading
        this as "position from a flat index" is what a single store makes it look like.

        **The display range survives**, which is not obvious from ij1's storage:
        `setSlice` swaps the pixel array into the *existing* processor
        (`ip.setPixels(pixels)`) rather than building a new one, so the
        processor's min/max carry over. Here it survives because the range never
        lived on the plane in the first place.

        **It repaints.** `setSlice` ends in `updateAndRepaintWindow()` (`:2020`) and
        moves the slider on the way (`:2010`), which is why a slice change needs no
        second call from whoever made it — and why the animation loop can drive the
        window from its own thread through the one marshalled seam that already
        exists rather than touching a widget. `set_position` deliberately does *not*
        repaint: `set_stack` calls it to clamp, and a conversion that repainted per
        slice would repaint 17 times for one command.

        **And it installs the channel LUT on the front processor, in COMPOSITE mode only**
        (`:2005-2009`)::

            if (compositeImage && getCompositeMode()==IJ.COMPOSITE && ip!=null) {
                int channel = getC();
                if (channel>0 && channel<=getNChannels())
                    ip.setLut(((CompositeImage)this).getChannelLut(channel));
            }

        The pair to `color_model`'s COLOR arm, and the opposite condition on both axes: this
        one needs no window and runs on **COMPOSITE**, that one needs a window and runs on
        **COLOR**. `GRAYSCALE` gets neither. #94's `cmp1` specimen — COMPOSITE, `setSlice(2)`
        — is the row that made the absence visible: ij1 answers channel 2's LUT for its front
        palette and PyFiji answered the ramp.

        `getChannelLut(channel)` **raises** for an out-of-range channel where the no-argument
        form clamps, which is why the guard at `:2007` is there rather than being redundant
        with `set_position`'s own clamp.

        **`:1971`'s range guard is a guard and not a clamp**, and until
        [#303](https://github.com/aseeber/PyFiji/issues/303) it was missing here. ij1 wraps
        the whole body in `if (n>=1 && n<=stack.size())` and does *nothing at all* — no
        store, no repaint — for an index outside it. PyFiji stored it: `set_current_slice`
        writes `currentSlice` unclamped by design (that is ij1's, `:1824`), so `setSlice(0)`
        left `_current_slice` at 0 **and** wrote `position` to `[1, 0, 1]` through the
        one-axis-spans-the-stack arm, a triple no `stack_index` can produce. Reading
        `current_slice` repaired the index on the way out (`:1816-1820`) and left the triple
        wrong, so the two stores disagreed until something called `set_position`.
        Unobservable while nothing called this method out of range, and `Animator.run`'s
        `:30-38` branch is what calls it out of range: `Previous Slice [<]` on an image
        PyFiji has not shown is `setSlice(getCurrentSlice()-1)`, which at slice 1 is
        `setSlice(0)`. `image_window.show_slice` has carried the same test (`:219`) all
        along, which is why the `StackWindow` arm of that row never showed it.

        Not transcribed, and named here rather than left silent: `:1967`'s early return —
        `stack==null || (n==currentSlice && ip!=null)` — repaints and skips the body. Every
        `ImagePlus` here always has a processor and ADR 0007 leaves no null stack, so the
        arm PyFiji would take is the `n==currentSlice` one, and the difference between
        taking it and falling through is that the fall-through re-installs the composite
        channel LUT below before repainting. Both end at the same repaint with the same
        `currentSlice`, and `get_channel_lut` for an unchanged channel returns what is
        already there.
        """
        if not 1 <= n <= self.stack_size():               # :1971
            return
        # `:1972-1975` — `Roi roi = getRoi(); if (roi!=null) roi.endPaste();`, built at
        # [#642](https://github.com/aseeber/PyFiji/issues/642). **Unguarded in ij1**, where
        # `trimProcessor:1000` asks `getPasteMode()!=NOT_PASTING` first: `endPaste`'s own
        # null test does the work, so the two spellings agree and are both transcribed as
        # ij1 writes them. The statement is here rather than at the top because ij1 puts it
        # inside `:1971`'s range test — a `setSlice` to an index the stack does not have
        # leaves a floating paste floating.
        roi = self.roi                                    # :1973
        if roi is not None:                               # :1974
            roi.end_paste(self)                           # :1975
        old_c = self._position[0]
        self.set_current_slice(n)                         # :1995
        from pyfiji.ij1.composite_image import COLOR, COMPOSITE, get_channel_lut

        if self.composite and self.display_mode == COMPOSITE:      # :2005
            channel = self.position[0]                             # :2006
            if 0 < channel <= self.n_channels:                     # :2007
                self._color_model = get_channel_lut(self, channel)  # :2008
        elif (self.composite and self.display_mode == COLOR
              and self.win is not None and self._position[0] != old_c):
            self._color_model = self.luts[self._position[0] - 1]
            self.base_color_model = None
            self._lut1 = None
        self.repaint_window()                             # :2020

    @property
    def current_slice(self):
        """`getCurrentSlice()`, ImagePlus.java:1815-1821 — the flat index, **its own field**.

            if (currentSlice<1) setCurrentSlice(1);
            if (currentSlice>getStackSize()) setCurrentSlice(getStackSize());
            return currentSlice;

        Derived from `position` until #94, which is the collapse `set_current_slice` explains.
        The two repairs are ij1's and they are why `setCurrentSlice` can store an unclamped
        index: a stack that shrank under the image is corrected here, on the read.
        """
        if self._current_slice < 1:                                # :1816-1817
            self.set_current_slice(1)
        if self._current_slice > self.stack_size():                # :1818-1819
            self.set_current_slice(self.stack_size())
        return self._current_slice                                 # :1820

    # -- pixels ------------------------------------------------------------
    def plane(self, c=None, z=None, t=None):
        """The 2-D plane at (c, z, t), defaulting to the current **slice**.

        Stands in for `ImagePlus.getProcessor` — see the module docstring on why
        there is no processor object. A view when the planes are in memory.

        **The default is the flat index and not the triple**, which matters only where the two
        disagree — see `set_current_slice`. ij1's `ip` is whatever `setSlice` last pointed at
        (`ip.setPixels(stack.getPixels(currentSlice))`, `:1997-1999`), so the *pixels* follow
        `currentSlice` while `getZ()` can still be answering 1. `Duplicator.crop` reads the
        pixels and `duplicateHyperstack` reads the triple, from the same image, in the same
        click: 20 rows of the reference disagreed on which plane came out until the default
        moved here.
        """
        pc, pz, pt = self.position_from_index(self.current_slice)
        c, z, t = (c or pc), (z or pz), (t or pt)
        c = min(max(c, 1), self.n_channels)
        z = min(max(z, 1), self.n_slices)
        t = min(max(t, 1), self.n_frames)
        return self.planes.plane(t - 1, z - 1, c - 1)

    def processor(self, c=None, z=None, t=None):
        """`ImagePlus.getProcessor`, ImagePlus.java:960-990 — the four fields, gathered.

        Returns an `image_processor.Plane`: the same 2-D view `plane()` gives, plus the
        display range, the colour model and the **calibration table** — which is the one
        line of ij1's method that changes numbers:

            Calibration cal = getCalibration();
            if (cal.calibrated())
                ip.setCalibrationTable(cal.getCTable());
            else
                ip.setCalibrationTable(null);

        `:982-985`, and it is why a signed 16-bit image's `Image Calculator` result starts
        at -32768 rather than at 0. Nothing before #86 needed it, because nothing before
        #86 converted a *source* image on its way into an operation.

        **The range is passed as `None` when unset, not as the derived answer.** ij1's
        `minMaxSet` is a flag on the processor and `getMin()` scans when it is false, so a
        `Plane` that carried the scan's answer would look like a range somebody had set —
        and `create_processor`'s byte arm branches on exactly that distinction
        (`ByteProcessor.java:139-140`'s `baseCM!=null`).

        NOT TRANSCRIBED, and none of the four decides a pixel here:
        ~~`ip.setRoi(roi.getBounds())`~~/`resetRoi` (`:975-979`) — struck by
        [#527](https://github.com/aseeber/PyFiji/issues/527), which made this module a live
        caller of `image_processor.set_roi`. The old reading, *"PyFiji has no processor-level
        ROI"*, was never quite the claim: the rectangle is a **parameter** in this port where
        ij1 stores it on the processor, so what `getProcessor` does not do is *carry* one,
        and `paste`'s non-rectangular arm passes `roi.bounds_rect()` to the call that clips
        it. The reason this method still skips the two lines is unchanged and is the other
        half of the old sentence — Image Calculator operates on whole planes, and a `Plane`
        has nowhere to put a roi;
        `setLineWidth` (`:980-981`), which is drawing; `setProgressBar` (`:982-983`); and
        the `Recorder.imageUpdated` call (`:986-989`), which needs a macro recorder.
        """
        from pyfiji.ij1 import image_processor

        lut = self.lut
        dmin, dmax = (lut.min, lut.max) if lut.is_set else (None, None)
        # **`ImageProcessor.setLut`'s own test for "a range was set"** (`:1113-1119`)::
        #
        #     if (min2!=0.0 || max2!=0.0) setMinAndMax(min2, max2);
        #
        # so a LUT carrying 0/0 leaves the processor's `minMaxSet` alone, and the processor
        # answers its type's default. That is the one place ij1's two stores of the range
        # visibly disagree and ADR 0007 has one: `CompositeImage.setChannelLut(lut, c)`
        # installs a colour LUT wholesale, min/max included (`:668`), and
        # `LUT.createLutFromColor` leaves both at 0 — so `getDisplayRangeMin()` answers 0
        # while `getProcessor().getMin()` still answers 0 **and getMax() 255**. #94 measured
        # it 17 times: `Duplicator.crop` on the `cmp8`/`cmpgs` specimens comes back 0/255
        # where a collapsed store answers 0/0.
        if dmin == 0.0 and dmax == 0.0:
            dmin = dmax = None
        cal = self.calibration
        # A `None` colour model is one something assigned — `Duplicator.crop`'s GRAYSCALE arm
        # (`:322-323`) is the first, and ij1 answers the materialised grey ramp for it
        # (`ImageProcessor.getColorModel`, `:159-166`). Carried as `None` here so the
        # distinction survives to whoever asks; `duplicator_survey._palette` is where it is
        # turned back into the ramp for comparison.
        cm = self.color_model
        return image_processor.Plane(
            self.plane(c, z, t), self.image_type, dmin, dmax,
            palette=None if cm is None else cm.palette,
            c_table=cal.c_table() if cal.calibrated() else None)      # :982-985

    def get_statistics(self, m_options: int | None = None, n_bins: int = 256,
                       hist_min: float = 0.0, hist_max: float = 0.0):
        """`getStatistics()` (`:1092-1094`), `getStatistics(int)` (`:1123-1125`),
        `getStatistics(int,int)` (`:1129-1131`) and `getStatistics(int,int,double,double)`
        (`:1136-1161`) — four overloads collapsed into one signature, as ij1 collapses them
        into one body.

        [#508](https://github.com/aseeber/PyFiji/issues/508) built it for `Analyzer.measure`
        (`Analyzer.java:282`), which is the only caller in this port's tree. The default
        word is ij1's `AREA+MEAN+STD_DEV+MODE+MIN_MAX+RECT` (`:1093`); `Analyzer` passes
        its own.

        **The whole of what this method adds to `ImageStatistics.getStatistics` is the
        selection**, and three of its five statements are about a processor state PyFiji's
        `Plane` does not carry: `setRoi`/`resetRoi` (`:1142-1150`), `setHistogramSize`
        (`:1151`, `:1159`) and `setHistogramRange` (`:1157`, `:1160`). Here the rectangle
        and the mask are *arguments* — `image_statistics.get_statistics`' shape, which
        `z_axis_profiler._roi_rect` is the other caller of — so there is no state to put
        back and the two restoring statements have nothing to restore.

        ~~*"Three arms are named rather than built"*~~ — **two are built as of
        [#569](https://github.com/aseeber/PyFiji/issues/569)**, which is the ticket that
        found a caller: `HistogramPlot.draw:69` passes all three arguments and a 16-bit
        click passes a *range*, so the sentence *"they are both zero at every site"* was
        true of the tree and false of the next row to land.

        * `:1139-1140`'s `convertToShort(false)` for a bin count that is not 256 on an
          8-bit or RGB image — built. **`false` is the whole of it**: the conversion is
          unscaled, so an 8-bit pixel keeps its value and only the *container* widens,
          which is what lets `ShortStatistics` read a bin count `ByteStatistics` and
          `ColorStatistics` hard-code at 256 and never ask for.
        * `:1153-1156`'s calibrated histogram range for `GRAY16` — built, as
          `cal.get_raw_value` on both ends, which is the identity on an uncalibrated
          image and is why it was invisible until a calibrated 16-bit row asked.
        * `:1146-1150`'s one-point `PointRoi` arm, *"needed to be consistent with
          ImageProcessor.getStatistics()"*, is still named: `ij1/roi.py` has the `POINT`
          type constant and no `PointRoi` class, so `roi.size()` has nothing to answer.

        `roi2.isArea()` is the gate on the rectangle (`:1144-1145`): a **line** selection
        leaves the processor's roi as the whole plane, which is why a line measurement's
        statistics are the image's and its length is the number `saveResults` writes.
        """
        from pyfiji.ij1 import image_processor, image_statistics, plugin_filter_runner
        from pyfiji.ij1.measurements import AREA, MEAN, MIN_MAX, MODE, RECT, STD_DEV

        if m_options is None:                                 # :1093
            m_options = AREA + MEAN + STD_DEV + MODE + MIN_MAX + RECT
        plane = self.processor()                              # :1137
        bit_depth = self.bit_depth()                          # :1138
        if n_bins != 256 and bit_depth in (8, 24):            # :1139-1140
            plane = image_processor.convert_to_short(plane, False)
        roi2 = self.roi                                       # :1141
        rect = None                                           # :1142-1143, resetRoi
        if roi2 is not None and roi2.is_area():               # :1144-1145
            rect = roi2.bounds_rect()
        mask = plugin_filter_runner.mask_of(self)             # the other half of setRoi
        cal = self.calibration                                # :1152
        if self.image_type == GRAY16 and not (                # :1153-1156
                hist_min == 0.0 and hist_max == 0.0):
            hist_min = cal.get_raw_value(hist_min)
            hist_max = cal.get_raw_value(hist_max)
        threshold = (
            (self.min_threshold, self.max_threshold)
            if self.is_threshold() else None
        )
        return image_statistics.get_statistics(               # :1158
            plane, m_options, cal, rect, mask, n_bins, hist_min, hist_max,
            threshold=threshold)

    def get_raw_statistics(self):
        """`getRawStatistics()`, `:1111-1117` — **the same five statements as
        `get_statistics`, minus two bits and a calibration.**

        ij1 writes it as its own method rather than as a call into the one above, and the
        diff is exactly three things:

        * the option word is `AREA+MEAN+MODE+STD_DEV+MIN_MAX` (31) with **no `RECT`**, so
          nothing asks for the bounding rectangle's own four numbers;
        * the calibration is **`null`**, which is what *raw* means here — the histogram
          and the mean come back in the processor's own units with no `cTable` applied;
        * there is no `nBins` and so none of `:1139-1140`'s `convertToShort`, none of
          `:1151`'s `setHistogramSize` and none of `:1153-1157`'s `GRAY16` range — the
          three arms `get_statistics` names rather than builds are not in this method at
          all.

        The roi half is `get_statistics`' own, statement for statement: `isArea()` gates
        the rectangle (`:1112-1113`), everything else is `resetRoi` (`:1114-1115`), and
        `plugin_filter_runner.mask_of` is the other half of `ip.setRoi(roi)` — it gates on
        `is_area()` too, so a line selection measures the whole plane here exactly as it
        does there.

        [#556](https://github.com/aseeber/PyFiji/issues/556) built it for its one caller
        in this tree, `RankFilters.showDialog:129`, where `stats.stdDev` is the upper bound
        of the *Threshold* slider. `#545` priced the whole of `Remove Outliers...` as
        `GenericDialog.addSlider` and was wrong about this one clause; the mechanism
        `ImagePlus.getRawStatistics` was split off for it and retires here.

        **In ij1 this getter has callers all over `ij.plugin.filter` and here it has one.**
        `mechanism_reach`'s `NARROW` note (`:2085-2086`) says so and uses it as that
        tuple's control — the name is narrow in *this* tree and broad in ij1's, which is
        the one direction a reach table keyed on the port cannot see.
        """
        from pyfiji.ij1 import image_statistics, plugin_filter_runner
        from pyfiji.ij1.measurements import AREA, MEAN, MIN_MAX, MODE, STD_DEV

        roi2 = self.roi                                       # :1112
        rect = None                                           # :1114-1115, resetRoi
        if roi2 is not None and roi2.is_area():               # :1112-1113
            rect = roi2.bounds_rect()
        mask = plugin_filter_runner.mask_of(self)             # the other half of setRoi
        return image_statistics.get_statistics(               # :1116
            self.processor(), AREA + MEAN + MODE + STD_DEV + MIN_MAX, None, rect, mask)

    def bit_depth(self):
        """ImagePlus.getBitDepth, ImagePlus.java:1376-1396. 24 for RGB, not 32."""
        return BIT_DEPTH[self.image_type]

    def bytes_per_pixel(self):
        """ImagePlus.getBytesPerPixel, ImagePlus.java:1401-1407 — **and it is not
        `bit_depth()/8`**.

            case GRAY16: return 2;
            case GRAY32: case COLOR_RGB: return 4;
            default: return 1;

        RGB is 24 bits and **four** bytes, because ij1 stores it one `int` per pixel with the
        alpha byte unused — so the obvious arithmetic is wrong by a third on exactly the type
        where a size estimate matters most. `COLOR_256` falls to the `default`, one byte, as
        `GRAY8` does.

        [#317](https://github.com/aseeber/PyFiji/issues/317) is the first caller:
        `HyperStackReducer.run` reads it at `:38` to price the dialog's `(nMB)` label. Written
        as ij1's switch rather than derived from `BIT_DEPTH`, because the two disagree.
        """
        if self.image_type == GRAY16:                     # :1403
            return 2
        if self.image_type in (GRAY32, COLOR_RGB):        # :1404
            return 4
        return 1                                          # :1405

    def display_image(self):
        """The image actually drawn — `ImagePlus.getImage`, ImagePlus.java:597-601::

            public Image getImage() {
                if (img==null && ip!=null)
                    img = ip.createImage();
                return img;
            }

        **`createImage`, not `create8BitImage`** — that is #63's first acceptance
        criterion and it took a reflection probe rather than a reading, because the
        obvious answer is wrong for the type that matters most.
        `docs/wayfinder/canvas-pixels-env.tsv` lists every declared method of all six
        processors:

            ImageProcessor    create8BitImage/0 createImage/0
            ByteProcessor     create8BitImage/0 createBufferedImage/0 createImage/0
            ShortProcessor    create8BitImage/0 create8BitImage/1 ...
            FloatProcessor    create8BitImage/0 create8BitImage/1 ...
            ColorProcessor                      createBufferedImage/0 createImage/0
            IntProcessor      create8BitImage/0 create8BitImage/1 ...

        `ColorProcessor` **does not declare `create8BitImage` at all**. The base is a
        stub returning null (`ImageProcessor.java:2808`), and invoked on a
        `ColorProcessor` by reflection it does return null — so an error message naming
        `create8BitImage` for image type 4, which is what this method used to raise,
        cited a method that does not exist for that type. `FloatProcessor.createImage`
        *does* reach one, but the **private** `create8BitImage(boolean)` at `:190-207`;
        the no-arg override at `:211-212` is `TypeConverter`'s door
        (`TypeConverter.java:78,97`) and is refused by name in `float_processor`.

        ij1 gets the per-type behaviour from polymorphism, so the dispatch here is
        explicit — and it has to exist somewhere, because **the four types use four
        different formulas** and not one formula with a bit depth substituted:

            16-bit  rescales the samples      `256.0/(max-min+1)`, `+0.5`
            8-bit   remaps the 256-entry LUT  `256.0*(i-min)/(max-min)`, no `+0.5`
            32-bit  rescales the samples      `255.0/(max-min)`, `+0.5`, and Java's casts
            RGB     **nothing at all**

        **The RGB arm has no arithmetic, and that is a finding rather than a shortcut.**
        `createBufferedImage` (`ColorProcessor.java:68-80`) wraps the packed `int[]` in a
        `DataBufferInt` and a `DirectColorModel` and hands it over; no display range is
        consulted. Driven both ways in `canvas-pixels-env.tsv`: writing the private
        `min`/`max` fields to 0..64 leaves `0xffaabbcc` exactly where it was, where
        `setMinAndMax(0, 64)` moves it to `0xffffffff` — because that method rewrites the
        **pixels** through a 256-entry table (`:181-185`), which is #55's finding and now
        also its reason. There is no palette in this path to remap, so a window can only
        be applied by baking it in, and by the time the canvas sees the array it already
        is. `color_processor.set_min_and_max` is where that happens.

        Returns a `DisplayImage`, not a bare array: the buffer alone does not say how to
        read it, and one of the two is four bytes per pixel where the other is one.
        """
        from pyfiji.ij1 import byte_processor, float_processor, short_processor
        from pyfiji.ij1.image_processor import (
            BLACK_AND_WHITE_LUT,
            NO_LUT_UPDATE,
            RED_LUT,
        )

        plane = self.plane()
        if self.image_type == COLOR_RGB:
            # `:68-80` — the pixels, untouched. Not even a copy: `DataBufferInt` wraps
            # the same array, which is why `ColorProcessor.applyTable` writing in place
            # is visible on screen without anything being rebuilt.
            return DisplayImage(plane, DIRECT_COLOR_MODEL)
        painted = self.base_color_model is not None and self.is_threshold()
        if self.image_type in (GRAY8, COLOR_256):
            if painted:
                # `ByteProcessor.createImage`: painted threshold LUT already indexes raw
                # 0..255 pixel values directly, so avoid B&C double-mapping through `ramp`.
                return DisplayImage(np.asarray(plane, dtype=np.uint8), INDEX_COLOR_MODEL)
            lo, hi = self.display_range()
            return DisplayImage(byte_processor.to_display(plane, lo, hi),
                                INDEX_COLOR_MODEL)
        lo, hi = self.display_range()
        if self.image_type == GRAY32:
            if painted and self.lut_update_mode < NO_LUT_UPDATE:
                if self.lut_update_mode == BLACK_AND_WHITE_LUT:
                    # `FloatProcessor.createImage` (:172-179): always 255 in-range, 0 outside.
                    disp = np.where(
                        (plane >= self.min_threshold) & (plane <= self.max_threshold),
                        np.uint8(255), np.uint8(0))
                    return DisplayImage(disp, INDEX_COLOR_MODEL)
                if self.lut_update_mode == RED_LUT:
                    # `FloatProcessor.create8BitImage(true)` (:192-206): maxValue=254, in-range=255.
                    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                        scale = 255.0 / (hi - lo) if hi != lo else float("inf")
                        v = plane.astype(np.float64) - float(lo)
                        np.maximum(v, 0.0, out=v)
                        ival = float_processor.java_int(v * scale + 0.5)
                    disp = np.clip(ival, 0, 254).astype(np.uint8)
                    disp[(plane >= self.min_threshold) & (plane <= self.max_threshold)] = 255
                    return DisplayImage(disp, INDEX_COLOR_MODEL)
            return DisplayImage(float_processor.to_display(plane, lo, hi),
                                INDEX_COLOR_MODEL)
        if self.image_type == GRAY16:
            if painted and self.lut_update_mode < NO_LUT_UPDATE:
                t1 = java_int_cast(self.min_threshold)
                t2 = java_int_cast(self.max_threshold)
                if self.lut_update_mode == BLACK_AND_WHITE_LUT:
                    # `ShortProcessor.createImage` (:105-113): always 255 in-range, 0 outside.
                    disp = np.where((plane >= t1) & (plane <= t2),
                                    np.uint8(255), np.uint8(0))
                    return DisplayImage(disp, INDEX_COLOR_MODEL)
                if self.lut_update_mode == RED_LUT:
                    # `ShortProcessor.create8BitImage(true)` (:132-146): scale=255/(max-min+1), cap 254.
                    min2, max2 = java_int_cast(lo), java_int_cast(hi)
                    denom = max2 - min2 + 1
                    scale = 255.0 / denom if denom > 0 else 0.0
                    v = plane.astype(np.int32) - min2
                    np.clip(v, 0, None, out=v)
                    disp = np.clip((v * scale + 0.5).astype(np.int32), 0, 254).astype(np.uint8)
                    disp[(plane >= t1) & (plane <= t2)] = 255
                    return DisplayImage(disp, INDEX_COLOR_MODEL)
            return DisplayImage(short_processor.to_display(plane, lo, hi),
                                INDEX_COLOR_MODEL)
        # **This is unreachable, and here is what would make it fire** (thirty-third
        # caution: state the threshold, never "cannot happen"). All five of ij1's image
        # types are handled above, and `DTYPE` is the closed set — so this needs a
        # *sixth* type, which means someone adding one to `ImagePlus.java:32-45`'s
        # constants. `ij.process.IntProcessor` is the standing candidate: it has a
        # `createImage` and a `create8BitImage` of its own (see the `env` reference) and
        # no `imageType` constant, so it arrives as GRAY32 today.
        raise NotImplementedError(                       # pragma: no cover — see above
            f"ImagePlus.getImage: no createImage transcription for image type "
            f"{self.image_type}; ij1's five are {sorted(DTYPE)}. Note this names "
            f"createImage and NOT create8BitImage: ColorProcessor does not declare "
            f"create8BitImage at all (ImageProcessor.java:2808's stub returns null), and "
            f"FloatProcessor's no-arg override is TypeConverter's door, not the canvas's")

    # -- display range -----------------------------------------------------
    @property
    def lut(self):
        """The current channel's LUT, and so its display range."""
        return self.luts[self.position[0] - 1]

    def get_luts(self):
        """ImagePlus.getLuts, `:410-420`, **with `CompositeImage.getLuts` (`:575-587`) as a
        branch** — ADR 0007 makes composite a mode, so an override is an `if`.

            // ImagePlus:410            // CompositeImage:575
            ImageProcessor ip2 = ...    int channels = getNChannels();
            LUT lut = ip2.getLut();     LUT[] luts = new LUT[channels];
            LUT[] luts = new LUT[1];    for (i…) luts[i] = (LUT)lut[i<len?i:0].clone();
            luts[0] = lut;

        **The two arms answer different *lengths*, and that is the whole of what the one
        caller reads.** `HyperStackConverter.convertStackToHS:213-214` asks for them and
        then throws the answer away whenever `luts.length < nChannels` — so for a plain
        image, whose answer is always exactly one, the array is discarded for every
        channel count the branch above it allows (`:212` needs `nChannels>1`), and for a
        composite it is never discarded, because `:575-587` pads from `lut[0]` and cannot
        return a short array. A reader who took `:216-217`'s `setLuts` for the normal case
        has it backwards: **the palettes survive a conversion only when the source was
        already a composite**, and a plain stack cut into channels gets `setupLuts`' fresh
        ones.

        The plain arm's one entry is `getProcessor().getLut()`, which is
        `new LUT(getColorModel(), getMin(), getMax())` (`ImageProcessor.java:1204-1210`) —
        `get_color_model`'s palette, which is the **unthresholded** one, beside the display
        range. Not `self.lut`: that is `luts[c]`, the per-channel store, and the two differ
        on exactly the images `color_model`'s docstring separates.

        Both arms **clone**, as ij1's composite arm does explicitly and its plain arm does
        by constructing a new `LUT`; a caller that mutated what came back would otherwise
        be writing into the image's own palette store.
        """
        from pyfiji.ij1.composite_image import setup_luts

        if self.composite:                                   # CompositeImage:575
            channels = self.n_channels                       # :576
            if not self.luts:                                # :577-578
                setup_luts(self, channels)
            stored = self.luts
            return [stored[i if i < len(stored) else 0].copy()     # :580-585
                    for i in range(channels)]
        lo, hi = self.display_range()                        # ImageProcessor:1206
        return [Lut(self.get_color_model().palette.copy(), lo, hi)]

    @property
    def color_model(self):
        """`getProcessor().getColorModel()` — the palette the canvas draws through.

        **Not `luts[c]`, and `composite.tif` is the specimen that separates them.** That
        file is `mode=composite` with two per-channel LUTs saved in private tag 50839, and
        #28's reference records both halves of the same image: `imp ch1 lut md5` is
        `fi.channelLuts[0]`'s digest — a green ramp — while `imp isInvertedLut`, which is
        `getProcessor().isInvertedLut()`, is **false**, because `fi.lutSize` is 0 and the
        front processor kept the grayscale ramp its reader gave it. Two palettes, one
        image, both measured.

        ij1 keeps them in two places for that reason: `CompositeImage.lut[]` (`:26`) is
        what the channels are *blended* through and `ImageProcessor.cm` is what a single
        plane is *drawn* through. ADR 0007 collapsed the display **range** into one store
        because all three of ij1's copies serve one semantic; the palettes do not, and #52
        found that out by making `luts[]` do both and failing this reference.

        The one line that moves it is `CompositeImage.updateImage`'s COLOR arm::

            if (mode!=COMPOSITE) {                           // :226
                if (newChannel) {
                    LUT cm = lut[currentChannel];
                    if (ip!=null && !(ip instanceof ColorProcessor)) {   // :230
                        if (mode==COLOR) ip.setLut(cm);      // :231-232

        COMPOSITE never reaches the branch and GRAYSCALE reaches it and skips the
        `setLut`, so **only COLOR mode follows the channel** — read here rather than
        assigned on every position change, which is the same answer with nothing to keep
        in sync. That single line is why `Neuron (5 channels)`' `img.lut` is red and the
        four `mode=composite` rows' is the grayscale ramp (#52).

        **And it is gated on there being a window, which #94 measured.** `updateImage` is
        reached from `CompositeImage.getImage()` (`:100-104`) and `updateAndDraw`, both of
        which want a canvas — so a COLOR composite that has never been shown still carries
        whatever palette its stack gave it. The reference's `cmp8` row proves it: its
        `Duplicator.run(imp)` output's front palette is the grey ramp, and `:258` builds that
        output's stack out of `imp.getProcessor().getColorModel()`, so the *input's* front
        palette was the ramp too — with channel 1's cyan sitting in `luts[0]` all along.
        Ungated, this getter answered cyan for forty cells of that table, and #91 had already
        worked around the same eagerness by excluding composites from its `palette` column
        (`test_copy_luts_leaves_the_front_processors_palette_alone`). The gate is the
        condition ij1's line has, rather than an exception to it.

        The other half of the same pair is in `set_slice`: **COMPOSITE** mode installs the
        channel LUT on the front processor without any window at all (`:2005-2009`), which is
        why `cmp1` — a COMPOSITE specimen whose recipe ends `setSlice(2)` — answers channel
        2's LUT here where `cmp8` answers the ramp. Two modes, two mechanisms, opposite
        conditions.
        """
        from pyfiji.ij1.composite_image import COLOR

        if self.base_color_model is not None:
            return self._color_model
        if self.composite and self.display_mode == COLOR and self.win is not None:
            return self.luts[self.position[0] - 1]           # :226, :231-232
        return self._color_model

    @color_model.setter
    def color_model(self, lut):
        """`ImageProcessor.setLut`, `ImageProcessor.java:1214-1221`.

        **A set is overridden in COLOR mode**, because the getter derives that case from
        `luts[c]` rather than storing it. That is ij1's behaviour and not a shortcut: the
        next `updateImage` with a channel change does `ip.setLut(lut[currentChannel])`
        again (`CompositeImage.java:231-232`), so whatever a caller put there is replaced
        the moment the canvas repaints.
        """
        self._color_model = lut

    def display_range(self):
        """ImagePlus.getDisplayRangeMin/Max, ImagePlus.java:3126-3134.

        Falls back to the data when unset, as `ShortProcessor.getMin` does
        (`:248-256`: `if (!minMaxSet) findMinAndMax()`). Note *which* data: ij1
        walks the **current plane only**, not the whole stack, because
        `findMinAndMax` runs on one processor's `pixels`.

        **The fallback is per pixel type, and two types have none.**
        `ByteProcessor.java:20` and `ColorProcessor.java:18` are both
        `int min=0, max=255` — plain field initialisers whose `getMin` returns the
        field with no `findMinAndMax` behind it — where `ShortProcessor.getMin`
        scans when unset (`:248-256`). So an 8-bit or RGB image's range is 0..255
        whatever its pixels are, and only 16- and 32-bit derive.

        This is the same absence `reset_display_range` already documents for the
        *reset* path (`ByteProcessor.resetMinAndMax` is `setMinAndMax(0, 255)`,
        `:476-478`), and #29 pinned it there. It belongs here too, and until #31
        nothing had noticed: the fallback was reachable only through an image
        somebody had built by hand, since nothing could yet *open* an 8-bit or an
        RGB file. For RGB it is not merely a rule but the only sane answer — those
        pixels are packed `0xFFrrggbb` ints, so their extent is an artifact of the
        packing rather than a brightness.

        **It is the *fallback* that is per type, not the answer.** `setMinAndMax` on
        a `ByteProcessor` or a `ColorProcessor` stores what it is given like any
        other, so an explicitly set range is honoured on every type — the
        difference is only what an *unset* one falls back to. Getting that wrong
        the other way makes `Brightness/Contrast` a no-op on 8-bit images, and it
        is what a mutation caught here: returning 0..255 before consulting the LUT
        passed every test and silently ignored every deliberate range.

        One consequence for whoever transcribes `ContrastAdjuster` further: ij1's
        `min`/`max` are `int` on these two types where every other processor's are
        `double`, so `setMinAndMax` **quantises** on them alone.

        > **"Truncates" was the wrong verb and #55 corrected it.** `ByteProcessor.java:436-437`
        > and `ShortProcessor.java:272-273` both apply `Math.round`; only
        > `ColorProcessor.java:168-169` truncates with a bare `(int)`. Three rules, not two —
        > and `Cardio (RGB DICOM)`'s `img.dmax=254` is the specimen that separates them,
        > because its window tags give `254.5` and rounding would have recorded `255`. See
        > `TRUNCATED_RANGE_TYPES` and `color_processor.set_min_and_max`.

        > **And the derived answer is not `plane.min()`.** #63 found the third rule in
        > this method: `FloatProcessor.findMinAndMax` **skips NaN** (`:92-115`), where
        > `numpy`'s `.min()` propagates it. One NaN pixel therefore made the whole range
        > NaN, the scale NaN and every drawn pixel 0 — a float image with a single bad
        > sample came up black. `float_processor.find_min_and_max` is the transcription
        > and `docs/wayfinder/canvas-pixels-nan.tsv` is the measurement, at four NaN
        > positions plus the all-NaN plane, whose range really is NaN in ij1 too.
        > `ShortProcessor.findMinAndMax` needs no such care: a `short` cannot be NaN.
        """
        from pyfiji.ij1 import float_processor

        lut = self.lut
        if lut.is_set:
            return lut.min, lut.max
        if self.image_type in (GRAY8, COLOR_256, COLOR_RGB):
            return 0.0, 255.0
        p = self.plane()
        if self.image_type == GRAY32:
            return float_processor.find_min_and_max(p)
        return float(p.min()), float(p.max())

    def set_display_range(self, lo, hi):
        """ImagePlus.setDisplayRange, ImagePlus.java:3117-3120.

        **`(0, 0)` means reset on two of the four processors, not on the method.**
        `ShortProcessor` intercepts it before storing (`:268-271`) and so does
        `FloatProcessor`; `ByteProcessor` and `ColorProcessor` **store** it. That
        sentinel is behaviour, so it is reproduced even though `Lut.min is None`
        would express "unset" directly.

        > **#92 corrected this from "the method" to "two processors".** The reset
        > used to run for every type, which silently made a deliberate 0..0 range
        > on an 8-bit or RGB image mean "the data range" — and on RGB that is not
        > even a range question, because `ColorProcessor.setMinAndMax` bakes a
        > 256-entry table into the pixels (`:181-185`, #91's finding). Measured
        > per processor in `docs/wayfinder/convert32-reference.tsv`'s `sentinel`
        > group: byte answers `0/0`, short and float answer their data range, and
        > colour answers `0/0` **with its front pixel rewritten to `0xffffffff`**.
        > `StackConverter.convertToGray32:221` reaches `setDisplayRange(0, 0)` for
        > a calibrated composite whose channel-1 LUT is unranged, so which arm
        > runs is load-bearing rather than a curiosity.

        The **broadcast** is the ADR 0007 decision made visible: ij1 stores one
        range on one processor and swaps pixel arrays through it, so for a
        non-composite image a single range covers every slice, channels included.
        Only `CompositeImage` makes it per-channel (`CompositeImage.java:26`), so
        `composite` decides whether this reaches one LUT or all of them.

        **An integer-typed image quantises the range on the way in.**
        `ShortProcessor.setMinAndMax` stores `(int)Math.round(minimum)`
        (`:272-273`), so a 16-bit image asked for 10.4..200.6 holds 10..201 — and
        since the conversion scales by `256.0/(max-min+1)`, storing the floats
        instead would scale by 256/191 where ij1 scales by 256/192 and produce
        different bytes for every pixel. Measured against Fiji at rung 1:
        `docs/wayfinder/eight-bit-conversion.md`'s `*_set_frac` rows.
        """
        if (lo == 0 and hi == 0 and not self.composite
                and self.image_type in RESET_SENTINEL_TYPES):
            # **`resetMinAndMax`, not `resetDisplayRange`** — the sentinel is inside
            # `ShortProcessor.setMinAndMax` (`:268-271`) and `FloatProcessor`'s, so it
            # reaches the *processor's* reset and not `ImagePlus`'s three-way one. Those
            # differ: `ImagePlus.resetDisplayRange` consults `defaultMin`/`defaultMax` and
            # the 16-bit-range preference first.
            self.reset_min_and_max()
            return
        self._store_range(lo, hi)
        # **AND IT CLEARS THE THRESHOLD ON THREE PROCESSORS OF FOUR**, which this method
        # did not do until [#554](https://github.com/aseeber/PyFiji/issues/554).
        # `ImagePlus.setDisplayRange` is a one-statement delegation to `ip.setMinAndMax`
        # (`ImagePlus.java:3124-3126`), and three of that method's four overrides end on the
        # threshold: `ByteProcessor:472` assigns `minThreshold = NO_THRESHOLD` outright,
        # `ShortProcessor:276` and `FloatProcessor:132` both call `resetThreshold()`.
        # `ColorProcessor` is the fourth and the exception — `:161-185` bakes a 256-entry
        # table into the pixels and never touches `minThreshold` — which is the **same
        # partition** `reset_min_and_max` above carries and for the same reason.
        #
        # #414 found that partition by measuring `Bandpass Filter...`'s cell and wrote it
        # onto `reset_min_and_max` alone; it was never carried the one method along, and
        # nothing noticed for 140 tickets because every caller of this method until now was
        # on a row whose committed cell has no `img.thr` term. #554's does:
        # `command-effects.tsv:155-157` reads `img.thr=51-199>none` on the 8-bit specimen
        # and `61259-62009>none` on the 16-bit one, and
        # `ContrastAdjuster.setupNewImage:365` -> `setMinAndMax(imp,min2,max2)` -> here is
        # the only statement on any of the three rows that can do it.
        if self.image_type != COLOR_RGB:      # ImageProcessor.java:500 — `{}`, no override
            self.reset_threshold()

    def _store_range(self, lo, hi):
        """Write a display range to the target LUTs, quantising if the pixel type
        does. The one place the rounding lives, so no caller can skip it."""
        if self.image_type in INTEGER_RANGE_TYPES:
            lo, hi = java_round(lo), java_round(hi)
        elif self.image_type in TRUNCATED_RANGE_TYPES:
            # `(int)` on a Java double truncates toward zero, which `int()` matches.
            lo, hi = int(lo), int(hi)
        elif self.image_type in FLOAT32_RANGE_TYPES:
            # `min = (float)minimum`, FloatProcessor.java:128-129 — a *precision*
            # quantisation rather than a rounding one, and the only arm where an
            # in-range argument can come back as an infinity. `float_processor.java_float`
            # is the one place that cast lives, because it is the same JLS §5.1.3
            # conversion the pixel array goes through.
            from pyfiji.ij1 import float_processor
            lo, hi = (float(v) for v in float_processor.java_float([lo, hi]))
        targets = ([self.position[0] - 1] if self.composite
                   else range(self.n_channels))
        for i in targets:
            self.luts[i].min = float(lo)
            self.luts[i].max = float(hi)

    def set_default_display_range(self, lo, hi):
        """ImagePlus.setDefaultDisplayRange, ImagePlus.java:3166-3169."""
        self._default_min, self._default_max = float(lo), float(hi)

    def reset_display_range(self):
        """ImagePlus.resetDisplayRange, ImagePlus.java:3157-3164.

        Three-way, in this order:

            if (defaultMin!=0.0 || defaultMax!=0.0)
                setDisplayRange(defaultMin, defaultMax);
            else if (imageType==GRAY16 && default16bitDisplayRange>=8
                     && default16bitDisplayRange<=16
                     && !(getCalibration().isSigned16Bit()))
                ip.setMinAndMax(0, Math.pow(2,default16bitDisplayRange)-1);
            else
                ip.resetMinAndMax();

        The middle branch is `Edit > Options > Appearance`'s "16-bit range",
        which is **session-scoped** — `ContrastAdjuster.set16bitRange` writes no
        preference at all (see `prefs.DEFAULT_16BIT_RANGE`). It defaults to 0, so
        the ordinary path is the third: the full data range.

        And the third branch is `resetMinAndMax` — the plane's **true min and
        max**, which is *not* `contrast_adjuster.auto_range`. Auto's histogram
        walk is what the B&C window's Auto button does; opening an image does
        this. Two different numbers, and conflating them changes what a 16->8-bit
        conversion exports.

        **That third branch is per pixel type, and an 8-bit image does not scan
        its data at all.** `ByteProcessor.resetMinAndMax` is
        `setMinAndMax(0, 255)` (`ByteProcessor.java:476-478`) where
        `ShortProcessor`'s and `FloatProcessor`'s call `findMinAndMax`
        (`:282-286`, `FloatProcessor.java:138-142`). So resetting the range of an
        image PyFiji has just converted gives 0..255 and not the converted
        plane's 3..247 — which is what Fiji shows, and what the `dispmax_after`
        column of `docs/wayfinder/convert-reference.tsv` records for all 17 rows.
        Treating the branch as one rule made this wrong for every 8-bit image.

        **And the 32-bit arm is a fourth rule, not the 16-bit one.**
        `FloatProcessor.findMinAndMax` walks the array with `if (value<min) ... else if
        (value>max)` and an `if (!Float.isNaN(value))` guard around both
        (`FloatProcessor.java:100-117`), so a plane holding a NaN still reports the extremes
        of the values that are not — where `ndarray.min()` propagates it and answers NaN for
        both ends. `float_processor.find_min_and_max` is that loop, and `display_range`'s
        *derive* path above has always used it; this one did not, so an image that had been
        through a reset reported `nan..nan` where one that had not reported the real range.
        Found by [#368](https://github.com/aseeber/PyFiji/issues/368)'s float specimen, whose
        `f32` sum projection carries both a NaN and an infinity —
        `grouped-z-project-reference.tsv`'s `m=3` rows say `4.0` and `Infinity`.
        """
        if self._default_min != 0.0 or self._default_max != 0.0:
            self.set_display_range(self._default_min, self._default_max)
            return
        r = prefs.get(prefs.DEFAULT_16BIT_RANGE)
        if (self.image_type == GRAY16 and 8 <= r <= 16
                and not self.calibration.is_signed_16bit()):
            self.set_display_range(0, 2 ** r - 1)
            return
        if self.image_type in (GRAY8, COLOR_256):
            self._store_range(0, 255)
            return
        from pyfiji.ij1 import float_processor

        p = self.plane()
        if self.image_type == GRAY32:        # FloatProcessor.java:100-117
            self._store_range(*float_processor.find_min_and_max(p))
            return
        self._store_range(float(p.min()), float(p.max()))

    def reset_min_and_max(self):
        """`ImageProcessor.resetMinAndMax`, which is **not** `resetDisplayRange` above.

        Four overrides:

            ByteProcessor.java:476-478      setMinAndMax(0, 255) — no scan
            ShortProcessor.java:282-286     findMinAndMax()
            FloatProcessor.java:138-142     findMinAndMax(), skipping NaN
            ColorProcessor                  inherits the base, which is a no-op

        `ImageCalculator.doOperation:268-269` calls this one and not the `ImagePlus`
        method, so the default-16-bit-range branch and the `defaultMin`/`defaultMax` pair
        that `reset_display_range` carries do **not** apply — a 16-bit calculator result
        gets the data range even on an install whose `Appearance` says 0..4095.

        **Three of the four are one line here, and the fourth is not.** `display_range`
        derives 0..255 for byte and scans for 16- and 32-bit, so clearing the stored range
        produces exactly what `ByteProcessor`, `ShortProcessor` and `FloatProcessor` store.
        `ColorProcessor` is the exception and it took a mutation to find: **it does not
        override the method at all**, and the base is an empty body — so an RGB processor's
        range is *left alone*, where clearing it would answer 0..255. Reachable and
        observable: `Cardio (RGB DICOM)` opens at 0..254 because `DICOM.run` applies its
        window tags (`color_processor.set_min_and_max`), and an in-place Image Calculator on
        it must not quietly widen that to 255. The docstring above listed the empty body
        correctly and the code cleared anyway, which is precisely the drift a second
        spelling invites; `test_reset_min_and_max_is_the_processors_method_and_not_resetDisplayRange`
        now pins all four arms.

        **AND THE THREE THAT DO OVERRIDE IT CLEAR THE THRESHOLD**, which this method did not
        until [#414](https://github.com/aseeber/PyFiji/issues/414). `ShortProcessor:282-286`
        and `FloatProcessor:138-142` both end `resetThreshold()` outright, and
        `ByteProcessor:476-478` reaches it the long way — `setMinAndMax(0,255)` ends
        `minThreshold = NO_THRESHOLD` (`ByteProcessor.java:472`). The fourth is the same
        exception as above: `ColorProcessor` does not override, the base body is empty, and a
        colour image's threshold is left alone.

        It is observable on a row and was measured before it was transcribed:
        `command-effects.tsv:320` is `Process ▸ FFT ▸ Bandpass Filter...` and one of its two
        moved terms is `img.thr=51-199>none` on the 8-bit specimen and `61259-62009>none` on
        the 16-bit one — and `FFTFilter.filter:147`'s `ip.resetMinAndMax()` is the **only**
        statement on that row that can do it. `unsharp_mask.run`'s header is the same shape
        one submenu over, where two different lines clear one cell and the flag word picks
        which; here there is one line and it had been doing half its job.
        """
        if self.image_type == COLOR_RGB:
            return                        # ImageProcessor.java:500 — `{}`, and no override
        for lut in self.luts:
            lut.min = None
            lut.max = None
        self.reset_threshold()            # ByteProcessor.java:472 and the two `resetThreshold`s

    # -- ROI and threshold, as `Converter` uses them -----------------------
    def ok_to_delete_roi(self):
        """ImagePlus.okToDeleteRoi, ImagePlus.java:2218-2233 — **`true` unless it asks.**

            if (roi!=null && (roi instanceof PointRoi) && getWindow()!=null
                    && ((PointRoi)roi).promptBeforeDeleting()) {
                ... GenericDialog "Delete Points?" with Keep/Delete labels ...
                if (gd.wasOKed()) return false;
            }
            return true;

        Three terms before the dialog and the interesting one is the **window**: a command
        run on an image with no window never prompts, so the same call is silent in a macro
        driving a hidden image and modal on a click. `Resizer.run:33-34` is a caller and
        asks *before* it checks for an area selection, so a multi-point selection reaches
        the prompt through `Image ▸ Adjust ▸ Size...` and is refused as *"Area selection
        required"* one line later if the user keeps it.

        **The prompt is inverted**: `setOKLabel("Keep")` / `setCancelLabel("Delete")`, so
        *OK* means *do not proceed* and the method returns false. A reader who took
        `wasOKed()` for consent would have the answer backwards.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.roi import POINT

        if (self.roi is not None and self.roi.type == POINT
                and self.win is not None and self.roi.prompt_before_deleting(imp=self)):
            npoints = len(self.roi.xs)                            # :2220
            counters = self.roi.get_n_counters()                  # :2221
            suffix = "s" if counters > 1 else ""
            msg = (f"Delete this multi-point selection "
                   f"({npoints} points, {counters} counter{suffix})?")  # :2222
            gd = GenericDialog("Delete Points?")                  # :2223
            gd.add_message(
                msg + "\nRestore using Edit>Selection>Restore Selection.")  # :2224
            gd.add_help(                                          # :2225, PointToolOptions.java:18-35
                "<html><h1>Point Tool</h1><font size=+1><ul>"
                "<li> Click on a point and drag to move it.<br>"
                "<li> Alt-click, or control-click, on a point to delete it.<br>"
                "<li> To delete multiple points, create an area<br>selection while holding down the alt key.<br>"
                "<li> Press 'alt+y' (<i>Edit&gt;Selection&gt;Properties</i> plus<br>alt key) to display the counts in a results table.<br>"
                "<li> Press 'm' (<i>Analyze&gt;Measure</i>) to list the counter<br>and stack position associated with each point.<br>"
                "<li> To measure a subset of the points, move them<br>to an overlay, create a selection and then use<br><i>Image&gt;Overlay&gt;Measure Overlay</i>.<br>"
                "<li> Use <i>File&gt;Save As&gt;Tiff</i> or <i>File&gt;Save As&gt;Selection</i><br>to save the points and counts.<br>"
                "<li> Press 'F' (<i>Image&gt;Overlay</i>&gt;Flatten</i>) to create an<br>RGB image with embedded markers for export.<br>"
                "<li> Hold the shift key down and points will be<br>constrained to a horizontal or vertical line.<br>"
                "<li> Use <i>Edit&gt;Selection&gt;Select None</i> to delete a<br>multi-point selection.<br>"
                "<li> Switch to the multi-point tool and use<br><i>Edit&gt;Selection&gt;Restore Selection</i> to restore<br>a deleted multi-point selection.<br>"
                "</ul> <br></font>"
            )
            gd.set_ok_label("Keep")                               # :2226
            gd.set_cancel_label("Delete")                         # :2227
            gd.show_dialog()                                      # :2228
            if gd.was_oked:                                       # :2229
                return False                                      # :2230
        return True                                               # :2232

    def delete_roi(self):
        """ImagePlus.deleteRoi, ImagePlus.java:2189-2204.

        **The range read `:1710-1723` until
        [#538](https://github.com/aseeber/PyFiji/issues/538)**, and `:1710` is
        `new PixelGrabber(img,x,y,1,1,false)` inside `getPixel`'s `COLOR_256` arm — four
        hundred and seventy-nine lines from this method, in a different method, about a
        different thing. It was wrong from the day the method was written and nothing could
        read it; the emitter is what made somebody open the file. `set_title` two hundred
        lines down was wrong the same way and was found the same way, which is two in one
        commit and the second pair this port has had — the rule stays
        `tools/line_citations.py`'s: **grep the signature, never count off a window.**

        `Converter.convert` deletes the ROI before converting and puts it back
        afterwards (`Converter.java:49-50, 141-142`), so a selection survives a
        type change. ij1 also saves it to `Roi.previousRoi` so `Edit ▸ Selection ▸
        Restore Selection` can recover it; there is no such command here yet, so
        the save is not reproduced and the round trip through `Converter` is.

        **`roi.notifyListeners(DELETED)` (`:2199`) is built as of #538 and is one of the two
        `RoiListener` firing sites this port can reach**, the other being
        `Roi.set_stroke_width`. The ROI bus is the thinnest of the four here and the reason
        is structural rather than an omission: of its sixteen firing sites in ij1, eleven are
        in `nudge`, `nudgeCorner` and `handleMouseDrag` on `Roi` and its four subclasses —
        drag and arrow-key handlers this port has none of, on a `PolygonRoi`/`EllipseRoi`/
        `Line`/`RotatedRectRoi` family it has none of either (`ij1/roi.py` is one class
        discriminated by `type`) — and three more are in `ImagePlus.setRoi`,
        `createNewRoi` and `restoreRoi`, which do not exist here. So **`CREATED` has no
        publisher at all**: `Monitor Events...` can hear a selection changed and a selection
        deleted and cannot hear one made, which is a fact about where this port's selections
        come from (an assignment to `imp.roi`) and not about the registry.

        `:2192`'s `saveRoi` stays absent for the `previousRoi` reason above; `:2193-2197`'s
        `RoiManager` deselect because `ij.plugin.frame.RoiManager` is its own
        `command_survey` mechanism name; and `:2201-2203`'s `ip.resetRoi()` and `draw()`
        were absent before this ticket and stay absent, named here rather than quietly
        inherited. The notify is `:2198-2199`'s, **above** the `roi = null` it announces, so
        the listener is handed the selection that is going — which is what lets
        `EventListener.roi_modified` print its title at all.
        """
        from pyfiji.ij1 import roi as roi_module

        if self.roi is None:                                   # :2190-2191
            return
        # `:2192`'s saveRoi and `:2193-2197`'s RoiManager deselect — see the docstring.
        if self.roi is not None:                               # :2198
            # ij1 passes nothing: `Roi.notifyListeners` reads its own `imp` back reference
            # (`Roi.java:2890`), which this port's value-object `Roi` does not carry, so the
            # image is handed over here instead. `Roi.notify_listeners` is where that is
            # argued.
            self.roi.notify_listeners(roi_module.DELETED, self)   # :2199
        self.roi = None                                        # :2200
        # `:2201-2202`'s ip.resetRoi() and `:2203`'s draw() — see the docstring.

    def set_roi(self, new_roi, update_display=True):
        """`ImagePlus.setRoi(Roi)` and `setRoi(Roi,boolean)`, `ImagePlus.java:2043-2095` —
        **the method `paste`'s own docstring said this port did not have.**

            if (newRoi==null) { deleteRoi(); return; }
            if (IJ.recording()) { ... recorder.imageUpdated(this); }
            Rectangle bounds = newRoi.getBounds();
            if (newRoi.isVisible()) { ...clone if it belongs to another image... }
            if (bounds.width==0 && bounds.height==0
                    && !(newRoi.getType()==Roi.POINT||newRoi.getType()==Roi.LINE)) {
                deleteRoi(); return; }
            roi = newRoi;
            if (ip!=null) { ip.setMask(null); if (roi.isArea()) ip.setRoi(bounds);
                            else ip.resetRoi(); }
            roi.setImage(this);
            if ((roi instanceof PointRoi) && ((PointRoi)roi).addToOverlay()) { ... }
            if (updateDisplay) draw();
            if (roi!=null) roi.notifyListeners(RoiListener.CREATED);

        **ONE DEFAULT ARGUMENT FOR TWO OVERLOADS AND IT IS SAFE**, because `:2043-2045` is
        literally `setRoi(newRoi, true)` — there is no second body to lose. The *other*
        pair, `setRoi(int,int,int,int)` and `setRoi(Rectangle)`, is `set_roi_rect` below,
        kept apart for the reason `window_manager.get_image_by_title` is: Python has no
        overloading and the argument means a different thing.

        **`:2058`'s `isVisible()` IS `ic!=null` (`Roi.java:2362-2364`)**, the canvas back
        reference — and this port's `Roi` is a value object with no canvas and no image,
        which `delete_roi` above already argues. So the whole `:2058-2072` block is
        skipped here on every call: the `Arrow`-under-construction early return, the
        cross-image `clone()` and `setImage(null)`. The clone is the one with teeth —
        ij1 copies a selection that is showing on *another* image rather than moving it,
        and a port that assigned would alias two images to one `Roi`. It costs nothing
        today because the only way a `Roi` becomes visible in ij1 is through a canvas, and
        **every** caller here hands over a selection it has just built.

        **The zero-size test at `:2073` is not `isVisible`-guarded and runs**, which is
        where `IJ.makeRectangle(x,y,0,0)` turns into a `deleteRoi`, and the `POINT||LINE`
        exemption is what lets a single point survive a zero-area bounding box.

        **`CREATED` HAS A PUBLISHER NOW.** `delete_roi`'s paragraph above said *"`CREATED`
        has no publisher at all"* and named this method as one of the three missing firing
        sites; `:2094` is it, and [#612](https://github.com/aseeber/PyFiji/issues/612)
        built it because `IJ.makeRectangle` needed `setRoi`. So `Monitor Events...` can
        hear a selection made, and the remaining two sites (`createNewRoi`, `restoreRoi`)
        are still absent.

        NOT TRANSCRIBED, four of them and each for a reason already written down:
        `:2053-2056`'s `Recorder.imageUpdated`, which has no recorder window to reach;
        `:2078-2084`'s `ip.setMask(null)` / `ip.setRoi(bounds)` / `ip.resetRoi()`, the
        processor's own ROI rectangle, which ADR 0007 passes as an argument instead of
        latching (`image_processor.crop` takes the rect); `:2085`'s `roi.setImage(this)`,
        the back reference this `Roi` does not carry; and `:2086-2090`'s `PointRoi`
        `addToOverlay` arm, which needs the `PointRoi` subclass `roi_decoder` refuses on
        the way in. `:2091-2092`'s `draw()` is `self.draw()` and is built.
        """
        from pyfiji.ij1 import roi as roi_module

        if new_roi is None:                                    # :2049-2052
            self.delete_roi()
            return
        # `:2053-2056`'s Recorder — see the docstring.
        bounds = new_roi.bounds_rect()                         # :2057
        # `:2058-2072` — `isVisible()` is `ic!=null` and this Roi has no canvas.
        if (bounds[2] == 0 and bounds[3] == 0                  # :2073
                and new_roi.type not in (roi_module.POINT, roi_module.LINE)):
            self.delete_roi()                                  # :2074
            return                                             # :2075
        self.roi = new_roi                                     # :2077
        # `:2078-2085` and `:2086-2090` — see the docstring.
        if update_display:                                     # :2091
            self.draw()                                        # :2092
        if self.roi is not None:                               # :2093
            # The image is handed over for `delete_roi`'s reason: ij1's
            # `Roi.notifyListeners` reads its own `imp` back reference and this one has
            # none.
            self.roi.notify_listeners(roi_module.CREATED, self)   # :2094

    def set_roi_rect(self, x, y, width, height):
        """`ImagePlus.setRoi(int,int,int,int)` and `setRoi(Rectangle)`,
        `ImagePlus.java:2098-2105` — **two overloads and one of them is the other's
        argument list unpacked.**

            public void setRoi(int x, int y, int width, int height) {
                setRoi(new Rectangle(x, y, width, height));
            }
            public void setRoi(Rectangle r) {
                setRoi(new Roi(r.x, r.y, r.width, r.height));
            }

        So the int form builds a `java.awt.Rectangle` only to take it apart again one
        statement later, which is a allocation ij1 makes and this port does not; the
        observable is identical and the `Rectangle` overload has no caller here.
        """
        from pyfiji.ij1 import roi as roi_module

        self.set_roi(roi_module.Roi(x, y, width, height))      # :2099, :2104

    def save_roi(self):
        """ImagePlus.saveRoi, ImagePlus.java:2245-2259 — **the slot `Restore Selection` reads.**

            Roi roi2 = roi;
            if (roi2!=null) {
                roi2.endPaste();
                Rectangle r = roi2.getBounds();
                if ((r.width>0 || r.height>0)) {
                    Roi.setPreviousRoi(roi2);
                    if (IJ.debugMode) IJ.log("saveRoi: "+roi2);
                }
                if ((roi2 instanceof PointRoi) && ((PointRoi)roi2).promptBeforeDeleting()) {
                    PointRoi.savedPoints = (PointRoi)roi2.clone();
                    ...
                }
            }

        **It is `setCurrentWindow`'s second statement about the outgoing image and the only
        one of the two that does anything here**, which is the pair worth reading together:
        `trimProcessor` above it is a whole-body named absence (there is no processor-level
        snapshot to drop), and this one writes a module-level slot that has had a writer
        since [#314](https://github.com/aseeber/PyFiji/issues/314) and still has no reader.
        So switching windows in PyFiji now arms `Edit ▸ Selection ▸ Restore Selection` exactly
        as it does in ij1 — `roi.previous_roi`'s own comment is the ruling that writing the
        value is this method's job and reading it is `ij.plugin.Selection`'s.

        **`r.width>0 || r.height>0` is a disjunction and the mistake is to read it as an
        area test.** A `Line` selection one of whose ends is directly above the other has
        `width==0` and a positive height, and ij1 saves it; what the guard actually rejects
        is the degenerate `0x0` box, which is what a click that made no selection leaves
        behind. An `and` here would silently drop every axis-aligned line in the tree.

        **`endPaste` is called before the box is read and that order is ij1's**, not an
        accident of the transcription: in ij1 `endPaste` runs `updatePaste()`, which blits
        the floating clipboard image down, so a selection read afterwards is the one the
        paste settled on. That order was *unobservable* here from
        [#304](https://github.com/aseeber/PyFiji/issues/304) to
        [#642](https://github.com/aseeber/PyFiji/issues/642), because `Roi.end_paste` was
        inert; the ruling at the time was to write it ij1's way rather than collapse it, and
        this is the landing that makes the choice pay. **What it buys is still not the box**:
        `updatePaste` moves pixels and not geometry, so the four numbers `:2249` reads are
        the same either way. What it buys is `Undo` — `end_paste` re-arms `Undo.FILTER`
        (`Roi.java:1774`), so a selection saved by `saveRoi` leaves an undo slot naming the
        paste rather than whatever was in it before.

        NOT transcribed, and named rather than dropped:

        * **`:2252`'s and `:2256`'s `IJ.debugMode` logs** — `image_writer.py:90`'s rule, a
          flag with no writer here.
        * **`:2254-2257`'s `PointRoi` arm.** ADR 0007 §6 gives this port one `Roi` class
          discriminated by `type`, so `instanceof PointRoi` would be `self.roi.type ==
          roi.POINT` — but the second conjunct, `promptBeforeDeleting()`, reads a
          `PointRoi` field (`PointRoi.java:69`) that no class here declares, and
          `PointRoi.savedPoints` is a second static slot with no reader in this tree at
          all. Writing the first half of a conjunction whose second half cannot be asked
          would be a branch no test could enter — `analyzer.reset_counter`'s rule.
        """
        from pyfiji.ij1 import roi as roi_module

        roi2 = self.roi                                        # :2246
        if roi2 is None:                                       # :2247
            return
        roi2.end_paste(self)                                   # :2248
        _, _, width, height = roi2.bounds_rect()               # :2249
        if width > 0 or height > 0:                            # :2250
            roi_module.set_previous_roi(roi2)                  # :2251
            # `:2252`'s debug log — see the docstring.
        # `:2254-2257`'s PointRoi arm — see the docstring.

    @property
    def overlay(self):
        """`ImagePlus.getOverlay()`, `ImagePlus.java:3413-3415` — `ij1.overlay.Overlay` or `None`."""
        return self._overlay

    @overlay.setter
    def overlay(self, value):
        if value is None:
            self._overlay = None
            return
        from pyfiji.ij1.overlay import Overlay

        self._overlay = value if isinstance(value, Overlay) else Overlay(value)

    def get_overlay(self):
        """`ImagePlus.getOverlay()`, `ImagePlus.java:3413-3415`."""
        return self._overlay                                     # :3414

    def set_overlay(self, overlay):
        """setOverlay(Overlay), ImagePlus.java:3379-3385 — **and it un-hides.**

            this.overlay = overlay;
            setHideOverlay(false);
            ImageCanvas ic = getCanvas();
            if (ic!=null)
                ic.repaintOverlay();

        **This docstring said the opposite for fifty-odd tickets, and the line range it cited
        was another method's.** The words were *"ij1 also clears `hideOverlay` here? It does
        not — and that absence is worth recording"*, under `:3315-3325`, which in the pinned
        1.54p tree is the middle of `flattenImage`. `setOverlay(Overlay)` is at `:3379` and
        its second statement is `setHideOverlay(false)`.
        [#288](https://github.com/aseeber/PyFiji/issues/288) found it because
        `OverlayCommands.addSelection` and `.remove` both end in this call and both have a
        watched `hideovl` cell — `docs/wayfinder/image-census.pristine.a.tsv:235`.

        A prose absence outliving what it described is `tools/silent_arms.py`'s subject and
        `CONTEXT.md`'s hundred-and-thirteenth caution; what makes this one worse than the
        `maximum_finder` case that tool was built for is that the sentence was a **positive
        claim about ij1's source**, checkable by reading four lines, and `line_citations`
        cannot reach it: its gate 3 wants a string literal in the statement and a docstring's
        header range carries none.

        Under ADR 0007's #650 addendum (Ruling R2), `self.overlay` stores `ij1.overlay.Overlay`
        (wrapping any bare list assigned to it while keeping an `Overlay` instance verbatim),
        and `ui/canvas.py` paints both overlay ROIs and their labels.
        """
        self.overlay = overlay                                 # :3380
        self.set_hide_overlay(False)                           # :3381

    def set_hide_overlay(self, hide) -> None:
        """setHideOverlay, ImagePlus.java:3417-3422 — the writer this field had no row for.

            hideOverlay = hide;
            ImageCanvas ic = getCanvas();
            if (ic!=null && ic.getOverlay()!=null)
                ic.repaint();

        `Image ▸ Overlay ▸ Hide Overlay` and `Show Overlay` are the two rows that call it
        directly ([#288](https://github.com/aseeber/PyFiji/issues/288),
        `OverlayCommands.java:275` and `:282`); `setOverlay` above and `toggleOverlay` below
        are the two that call it in passing, and it was the second pair that made the field
        wrong rather than merely unwritten.

        NOT TRANSCRIBED: the repaint (`:3419-3421`). `ImageCanvas` here is geometry — it has
        no `getOverlay` and `ui/canvas.py` draws no overlay — so the guard's second conjunct
        has nothing to answer and the arm taken is the one that repaints nothing. The
        observable this row is measured on is the **field**: `hideovl 0>1`, watched by
        `tools/image_census.py` and by nothing in `command-effects.tsv`, which is why all
        three of the trio's cells there read `-`.
        """
        self.hide_overlay = bool(hide)                         # :3418

    def toggle_overlay(self) -> bool:
        """toggleOverlay, ImagePlus.java:3428-3444 — `Image ▸ Overlay ▸ Toggle Overlay`.

            if (getOverlay()!=null)
                setHideOverlay(!hideOverlay);
            else {
                RoiManager rm = RoiManager.getInstance();
                if (rm!=null) { ... }
            }
            return hideOverlay;

        **The `else` is the ROI Manager's show-all list and PyFiji reaches it with `rm` null
        every time**, because there is no `ij.plugin.frame.RoiManager` here at all — which is
        the state ij1 is in whenever that window is closed, and the arm ij1 then takes is to
        do nothing and return the field unchanged. Named rather than dropped: the day a ROI
        Manager lands, this is a branch and not a comment. `Image ▸ Overlay ▸ From ROI
        Manager` and `To ROI Manager` are the two rows that refuse by naming that class, so
        the absence is already priced one module over
        ([#288](https://github.com/aseeber/PyFiji/issues/288)).

        Both arms of the toggle are measured, which is why `image_census.BOTH_ARMS` holds this
        row and not its two siblings: pristine is `hideovl 0>1` and armed is `1>0`.
        """
        if self.overlay is not None:                           # :3429
            self.set_hide_overlay(not self.hide_overlay)       # :3430
        return self.hide_overlay                               # :3443

    def get_hide_overlay(self) -> bool:
        """getHideOverlay, ImagePlus.java:3424-3426 — `return hideOverlay`.

        **`Duplicator` reads it on all four doors and never writes it**, and it is the one
        input that decides whether the overlay travels at all: every copy is guarded by
        `overlay!=null && !imp.getHideOverlay()`. So an image with a hidden overlay duplicates
        to an image with **no** overlay — the hiding is not copied, the overlay is dropped.
        Two rows of the reference differ in nothing else.

        The writer is `Image ▸ Overlay ▸ Hide Overlay` (`set_hide_overlay` above), and it
        landed with that row in [#288](https://github.com/aseeber/PyFiji/issues/288). Before
        it the field was read on four `Duplicator` doors and written by nothing, which is why
        `set_overlay`'s missing `setHideOverlay(false)` could sit there unobserved.
        """
        return self.hide_overlay

    def is_inverted_lut(self):
        """ImagePlus.isInvertedLut, ImagePlus.java:1688-1690 — `ip!=null && ip.isInvertedLut()`.

        Reads `color_model`, which is `getProcessor().getColorModel()`'s store here, and
        answers **False** for the default grey ramp — which is also what ij1 says, because
        `lut.Lut.is_inverted`'s ascending-step rule finds a step in the identity ramp at
        every entry. So `None` and the ramp agree and the `None` arm is not a shortcut.

        `ip!=null` is ij1's "no processor yet" guard, which an `ImagePlus` here never has:
        the planes are the image. Two callers so far, and both are `MaximumFinder`'s
        (`:170`, `:208`), where the answer decides whether the row searches for maxima or
        minima — so a wrong `False` would silently invert a scientific result rather than
        show anything.
        """
        cm = self.color_model
        if cm is None:
            return False
        return cm.is_inverted()

    def is_pseudo_color_lut(self):
        """ImageProcessor.isPseudoColorLut, ImageProcessor.java:351-356 — the two gates.

            IndexColorModel icm = getIndexColorModel();
            if (icm==null) return false;
            if (getMinThreshold()!=NO_THRESHOLD) return true;

        Then the palette statistic, which is `lut.Lut.is_pseudo_color`. The split follows
        what each half reads: the gates are processor state, the statistic is the palette,
        and only the second is a property a `Lut` can answer alone.

        **`getMinThreshold()!=NO_THRESHOLD` returns true before the palette is looked at**,
        so a thresholded image is pseudo-colour whatever it is painted with. Nothing in
        PyFiji sets a threshold yet — `is_threshold`'s docstring — which is the reason to
        transcribe the gate rather than fold it away: it silently changes which arm every
        8-bit conversion takes on the day `Image ▸ Adjust ▸ Threshold` lands.

        `icm==null` is ij1's "this processor has no palette", which a PyFiji image never
        has; the `None` arm is kept for the same reason `is_inverted_lut` keeps its own.
        """
        cm = self.color_model
        if cm is None:
            return False
        if self.min_threshold != NO_THRESHOLD:
            return True
        return cm.is_pseudo_color()

    def is_threshold(self):
        """ImagePlus.isThreshold, ImagePlus.java:3060-3062.

        **It has a second reader that acts on it, as of
        [#392](https://github.com/aseeber/PyFiji/issues/392)**, and the sentence that used
        to stand here — *always False for now, nothing in PyFiji sets a threshold* — is no
        longer either half of true. `thresholder.py:428` sets one, and
        `image_statistics._limit_to_threshold` reads this method as the second half of
        ij1's `limitToThreshold && ip.isThreshold()` (`StackStatistics.java:36`, `:168`,
        `:250`): with the `LIMIT` measurement bit set, a `True` here restricts every
        statistic `Image ▸ Stacks ▸ Statistics` reports to the thresholded band.

        `Converter` is the other caller and asks only so the reset is not quietly lost.
        `Image ▸ Adjust ▸ Threshold` is still unbuilt, so the door a *user* reaches this
        through is `ij.plugin.Thresholder`'s and not the adjuster's.
        """
        return self.min_threshold != NO_THRESHOLD

    def is_color_lut(self):
        """ImageProcessor.isColorLut, ImageProcessor.java:328-347 — the gate, then the palette.

            IndexColorModel icm = getIndexColorModel();
            if (icm==null) return false;
            … return isColor;

        Split the way `is_pseudo_color_lut` above is split, and for the same reason: the
        `icm==null` half is processor state and the loop is a statistic a `Lut` can answer —
        `lut.Lut.is_color`, which says why it is **not** the negation of `is_grayscale`.

        One caller, `Thresholder.applyThreshold:227`: `convertToMask && ip.isColorLut()`
        replaces the palette with the default grey ramp before the mask's table is applied.
        Both of #154's specimens answer `False` there, which is why the reference's LUT digest
        is the *inverting* ramp `:247` installs and not the default one.
        """
        cm = self.color_model
        if cm is None:
            return False
        return cm.is_color()

    def current_color_model(self):
        """`ImageProcessor.getCurrentColorModel`, ImageProcessor.java:179-182 — **`cm`**.

            if (cm==null) makeDefaultColorModel();
            return cm;

        Three lines, and the reason they are a public method at all is a single caller:
        `ThresholdAdjuster.setup:452-453` compares this against `getColorModel()` to decide
        whether the image arrived with a threshold it should keep. `color_model` above is
        this port's `cm` and `get_color_model` below is `getColorModel`, so the comparison
        that decides half of `command-effects.tsv:158` is `is not` between the two.

        **It is `_color_model` and not the `color_model` property**, which derives a COLOR
        composite's answer from `luts[c]`. ij1's `getCurrentColorModel` reads the field with
        no such derivation, and a composite never reaches `ThresholdAdjuster.setup` anyway
        (`:430-431` returns null for one).
        """
        return self._color_model                             # :181

    def get_color_model(self):
        """`ImageProcessor.getColorModel`, ImageProcessor.java:158-165 — **`baseCM` first**.

            if (cm==null) makeDefaultColorModel();
            if (baseCM!=null) return baseCM;
            else return cm;

        The one method in ij1 that reads `baseCM`, and so the one that makes a *painted*
        processor still answer with the palette it had before the red went on. Every reader
        of a LUT that is not about the threshold overlay wants this and not `cm` — which is
        why `ThresholdPlot.setHistogram:1079` takes its histogram colours from here and the
        bars stay the image's grey ramp while the plot's rectangle is red.
        """
        if self.base_color_model is not None:                # :162-163
            return self.base_color_model
        return self._color_model                             # :164

    def set_threshold(self, min_threshold, max_threshold, lut_update):
        """ImageProcessor.setThreshold — **the writer, and ij1 has four of it**.

            ImageProcessor.java:510-580    the base, which paints
            ByteProcessor.java:480-486     super(), then clamp to 0..255
            ShortProcessor.java:1129-1162  its own body; no NO_LUT_UPDATE early return
            FloatProcessor.java:1061-1092  the same shape as ShortProcessor's

        [#555](https://github.com/aseeber/PyFiji/issues/555) built all four. Until then this
        was `:510-521` and a refusal, on the reading that the painting modes are *"the
        threshold display layer, a mechanism of its own"* (ADR 0007's #154 addendum). That
        reading was right about what they are and wrong about whether a row could run
        without them: `ThresholdAdjuster` passes `lutColor` — `RED_LUT` on a fresh
        preferences file — on **every** path, so the refusal was the whole window's.

        **What the painting is, measured rather than guessed at:** `rLUT2` is a 256-entry
        copy of `rLUT1` with the thresholded band replaced, and `cm` becomes an
        `IndexColorModel` over it. `RED_LUT` puts pure red inside the band; `BLACK_AND_WHITE`
        puts `Prefs.blackBackground`'s foreground inside and its complement outside;
        `OVER_UNDER` keeps the band and paints below it blue and above it green (`:73-74`'s
        `overGreen=255`, `underBlue=255`, two static triples nothing in this port writes).

        **And the fork is what `:452-453` reads.** `baseCM` is assigned here and nowhere
        else, so *"has this image's palette ever been painted"* is exactly *"is
        `base_color_model` non-`None`"* — which is why the 16-bit specimen of
        `command-effects.tsv:158` keeps its threshold and the 8-bit one does not. The
        difference is **one early return**: `:521-522` leaves an 8-bit image unpainted under
        `NO_LUT_UPDATE` and `ShortProcessor.java:1129` has no such line, so a 16-bit image
        forks `baseCM` on a call that changes no pixel and no palette a user can see.

        `lut_update` is required rather than defaulted, even though ij1's two-argument
        overload (`:503-505`) passes `NO_LUT_UPDATE`. A default would let the one argument
        that decides whether the palette changes be omitted by accident, and the overload has
        no caller here.

        **The `ColorProcessor` early return is transcribed and is not dead.** ij1 silently
        declines to threshold an RGB image, so `Apply LUT` on one keeps whatever threshold it
        had — `Thresholder.applyThreshold:204-213` is the arm that would reach it, and that
        arm is refused.
        """
        if self.image_type == COLOR_RGB:                     # :511-512
            return
        if self.image_type == GRAY16:
            self._set_threshold_16(min_threshold, max_threshold, lut_update)
        elif self.image_type == GRAY32:
            self._set_threshold_32(min_threshold, max_threshold, lut_update)
        else:
            self._set_threshold_base(min_threshold, max_threshold, lut_update)
            self._clamp_threshold_8()                        # ByteProcessor.java:482-485

    def _clamp_threshold_8(self):
        """ByteProcessor.setThreshold's tail, ByteProcessor.java:480-486.

            super.setThreshold(minThreshold, maxThreshold, lutUpdate);
            if (this.minThreshold<0.0 && this.minThreshold!=NO_THRESHOLD) this.minThreshold = 0.0;
            if (this.maxThreshold>255.0) this.maxThreshold = 255.0;

        The whole of the 8-bit override: the base does the work and this clamps the pair it
        stored. **`NO_THRESHOLD` is -808080.0, which is below zero**, so the second conjunct
        is what stops the sentinel being clamped to 0 and turning *no threshold* into *a
        threshold at black* — and it is the reason this is a separate statement rather than
        a `max(0.0, …)`.

        `COLOR_256` takes it too. ij1's 8-bit-colour image is a `ByteProcessor` with a
        palette, so the override is the same object's.
        """
        if self.min_threshold < 0.0 and self.min_threshold != NO_THRESHOLD:
            self.min_threshold = 0.0                         # :483
        if self.max_threshold > 255.0:                       # :484-485
            self.max_threshold = 255.0

    def _set_threshold_base(self, min_threshold, max_threshold, lut_update):
        """ImageProcessor.setThreshold's body, ImageProcessor.java:510-580."""
        from pyfiji.ij1.image_processor import NO_LUT_UPDATE

        self.min_threshold = float(min_threshold)            # :513
        self.max_threshold = float(max_threshold)            # :514
        self.lut_update_mode = lut_update                    # :516
        if self.min_threshold == NO_THRESHOLD:               # :517-520
            self.reset_threshold()
            return
        if lut_update == NO_LUT_UPDATE:                      # :521-522
            return
        self._fork_base_lut()                                # :523-531
        self._color_model = Lut(                             # :578
            _painted_palette(self._lut1, lut_update,
                             java_int_cast(self.min_threshold),   # :532-533
                             java_int_cast(self.max_threshold)),
            self._color_model.min, self._color_model.max)

    def _set_threshold_16(self, min_threshold, max_threshold, lut_update):
        """ShortProcessor.setThreshold, ShortProcessor.java:1129-1162 — **and no early
        return for `NO_LUT_UPDATE`**, which is the whole of `command-effects.tsv:158`'s
        second half.

            if (minThreshold==NO_THRESHOLD) { resetThreshold(); return; }
            if (minThreshold<0.0) minThreshold = 0.0;
            if (maxThreshold>65535.0) maxThreshold = 65535.0;
            int min2=(int)getMin(), max2=(int)getMax();
            if (max2>min2) {
                if (lutUpdate==OVER_UNDER_LUT) { ...scale to 0-255 and call super... }
                else { lutUpdateMode = lutUpdate; ...fork...; cm = RED_LUT ? threshold : default }
            } else
                super.resetThreshold();
            this.minThreshold = Math.round(minThreshold);
            this.maxThreshold = Math.round(maxThreshold);

        Three things here are not in the base and each is observable:

        * the clamps are on the **argument** and the base's are on the stored field, so the
          `Math.round` two lines down rounds a clamped number;
        * `OVER_UNDER` is handed to the base *scaled into 0-255*, because the base's palette
          arithmetic indexes a 256-entry table with a raw threshold level — the one mode
          whose painting a 16-bit image cannot do for itself;
        * the painted palette is `getThresholdColorModel(rLUT1,…)`, which is **not** the
          base's `RED_LUT` table: it paints entry **255 only**, red, and copies 0..254
          through. A 16-bit image's red overlay is the top of the display range rather than
          the thresholded band, because the band has already been mapped by the range.

        `max2>min2` is `(int)getMin()` against `(int)getMax()`, so a 16-bit image whose
        display range is narrower than one grey level resets instead of thresholding.
        """
        from pyfiji.ij1.image_processor import OVER_UNDER_LUT, RED_LUT

        if min_threshold == NO_THRESHOLD:                    # :1130-1133
            self.reset_threshold()
            return
        min_threshold = float(min_threshold)
        max_threshold = float(max_threshold)
        if min_threshold < 0.0:                              # :1134
            min_threshold = 0.0
        if max_threshold > 65535.0:                          # :1135
            max_threshold = 65535.0
        dmin, dmax = self.display_range()
        min2, max2 = java_int_cast(dmin), java_int_cast(dmax)       # :1136
        if max2 > min2:                                      # :1137
            if lut_update == OVER_UNDER_LUT:                 # :1138-1142
                min_t = (min_threshold - dmin) / (dmax - dmin) * 255.0
                max_t = (max_threshold - dmin) / (dmax - dmin) * 255.0
                self._set_threshold_base(min_t, max_t, lut_update)
            else:
                self.lut_update_mode = lut_update            # :1144
                self._fork_base_lut()                        # :1145-1153
                self._color_model = Lut(
                    _threshold_palette(self._lut1) if lut_update == RED_LUT  # :1154-1155
                    else _grayscale_palette(),               # :1157, getDefaultColorModel
                    self._color_model.min, self._color_model.max)
        else:
            self.reset_threshold()                           # :1159, super.resetThreshold
        self.min_threshold = float(java_round(min_threshold))       # :1160
        self.max_threshold = float(java_round(max_threshold))       # :1161

    def _set_threshold_32(self, min_threshold, max_threshold, lut_update):
        """FloatProcessor.setThreshold, FloatProcessor.java:1061-1092 — `ShortProcessor`'s
        body with **three lines missing and one changed**.

        Missing: the two clamps (a float threshold has no 0 and no 65535 to clamp to) and
        the `(int)` casts around the display range, so the `max>min` test is on the doubles
        themselves. Changed: the pair is stored unrounded (`:1089-1090`), which is the only
        reason a float image can hold a threshold between two integers at all.

        Everything else — the `OVER_UNDER` detour through the base, the fork, the
        `getThresholdColorModel` palette and the `resetThreshold` on a collapsed range — is
        the same statement in the same order. The two are transcribed as two functions
        rather than one parameterised one because ij1 has them as two bodies and the
        differences are what a reader comes here for.
        """
        from pyfiji.ij1.image_processor import OVER_UNDER_LUT, RED_LUT

        if min_threshold == NO_THRESHOLD:                    # :1062-1065
            self.reset_threshold()
            return
        min_threshold = float(min_threshold)
        max_threshold = float(max_threshold)
        dmin, dmax = self.display_range()
        if dmax > dmin:                                      # :1066
            if lut_update == OVER_UNDER_LUT:                 # :1067-1071
                min_t = (min_threshold - dmin) / (dmax - dmin) * 255.0
                max_t = (max_threshold - dmin) / (dmax - dmin) * 255.0
                self._set_threshold_base(min_t, max_t, lut_update)
            else:
                self.lut_update_mode = lut_update            # :1073
                self._fork_base_lut()                        # :1074-1082
                self._color_model = Lut(
                    _threshold_palette(self._lut1) if lut_update == RED_LUT  # :1083-1084
                    else _grayscale_palette(),               # :1086
                    self._color_model.min, self._color_model.max)
        else:
            self.reset_threshold()                           # :1088
        self.min_threshold = min_threshold                   # :1089
        self.max_threshold = max_threshold                   # :1090

    def _fork_base_lut(self):
        """`if (rLUT1==null) { … baseCM = cm; … }`, ImageProcessor.java:523-531.

        The same nine lines appear verbatim in `ShortProcessor.java:1145-1153` and
        `FloatProcessor.java:1074-1082`; ij1 has them three times and this port has them
        once, which is the file's one deliberate de-duplication and is safe because all
        three bodies are identical including the `rLUT1==null` guard.

        **The guard is what makes a second `setThreshold` keep the *original* palette.**
        Without it the painted palette would become the next call's base and the red would
        accumulate; with it `base_color_model` is written exactly once per threshold and
        `reset_threshold` has one thing to put back.

        `makeDefaultColorModel()` (`:524-525`) has no counterpart: `__init__` seeds
        `_color_model` from `luts[0]`, so `cm` is never null here.
        """
        if self._lut1 is None:                               # :523
            cm = self.color_model
            self.base_color_model = cm                       # :526
            self._lut1 = cm.palette                          # :528-529

    def reset_threshold(self):
        """ImageProcessor.resetThreshold, ImageProcessor.java:777-785.

        > **The citation here read `:598-602` from #154 until
        > [#555](https://github.com/aseeber/PyFiji/issues/555)**, and
        > `range_citations.DEBT`'s `ImageProcessor.resetThreshold@598-602` was the entry
        > #235 opened for it — *"179 lines from the cited start"*. The method moved and the
        > sentence did not; it is paid now, and the debt entry is retired with it.

            minThreshold = NO_THRESHOLD;
            if (baseCM!=null) { cm = baseCM; baseCM = null; }
            rLUT1 = rLUT2 = null;
            inversionTested = false;

        **ij1 clears `minThreshold` alone**, and `maxThreshold` keeps whatever it held —
        which is invisible because `isThreshold()` reads only the minimum, so the pair is
        never read again while it is stale. Both are cleared here, and saying that is the
        honest version: the divergence is one field nothing can observe, and leaving a live
        maximum behind a dead minimum would be a state PyFiji has no `getMaxThreshold`
        caller to justify.

        > **[#555](https://github.com/aseeber/PyFiji/issues/555) gave the method its second
        > half.** The sentence that stood here said *"`baseCM` is only ever set by one of
        > the painting arms `set_threshold` refuses, so there is nothing here to put back"* —
        > true while they refused, and the first thing that would have gone wrong when they
        > stopped: a window whose `Reset` button left the red on.

        `inversionTested` is a cache `image_processor.set_color_model` already names as
        having no counterpart, and `rLUT2` is rebuilt from `rLUT1` on every paint, so of
        ij1's four statements this port has three fields' worth.
        """
        self.min_threshold = NO_THRESHOLD                    # :777
        self.max_threshold = NO_THRESHOLD
        if self.base_color_model is not None:                # :778-781
            self._color_model = self.base_color_model
            self.base_color_model = None
        self._lut1 = None                                    # :782

    def scale_and_set_threshold(self, lower, upper, lut_update):
        """ImageProcessor.scaleAndSetThreshold, ImageProcessor.java:752-779.

            int bitDepth = getBitDepth();
            if (bitDepth!=8 && lower!=NO_THRESHOLD) {
                double min = getMin(), max = getMax();
                if (max>min) {
                    if (lower==0.0) { if (bitDepth==32) lower = Math.min(min, -1e30); }
                    else lower = min + (lower/255.0)*(max-min);
                    if (upper==255.0) { if (bitDepth==16) upper = 65535;
                                        else if (bitDepth==32) upper = Math.max(max, 1e30); }
                    else upper = min + (upper/255.0)*(max-min);
                } else lower = upper = min;
            }
            setThreshold(lower, upper, lutUpdate);

        Takes the sliders' 0-255 and writes actual levels, and **the two ends are not
        symmetric**: a `lower` of exactly 0.0 and an `upper` of exactly 255.0 are read as
        *the full range of the type* rather than as positions in the display range, so a
        16-bit image auto-thresholded to `98-255` comes out `…-65535` and not `…-dmax`.
        `ThresholdAdjuster`'s own module docstring uses that fact as corroboration: had the
        16-bit specimen been auto-thresholded, its upper bound could not have stayed at
        62009.

        **8-bit is untouched** — the first conjunct — because for a `ByteProcessor` the
        slider coordinate and the pixel value are the same number. That is the same
        asymmetry `threshold_adjuster.scale_down` carries and `scale_up` does not.

        `lower==NO_THRESHOLD` short-circuits to `setThreshold`, which resets.
        """
        bit_depth = self.bit_depth()                         # :753
        if bit_depth != 8 and lower != NO_THRESHOLD:         # :754
            minimum, maximum = self.display_range()          # :755-756
            if maximum > minimum:                            # :757
                if lower == 0.0:                             # :758-760
                    if bit_depth == 32:
                        lower = min(minimum, -1e30)
                else:                                        # :761-762
                    lower = minimum + (lower / 255.0) * (maximum - minimum)
                if upper == 255.0:                           # :763-768
                    if bit_depth == 16:
                        upper = 65535
                    elif bit_depth == 32:
                        upper = max(maximum, 1e30)
                else:                                        # :769-770
                    upper = minimum + (upper / 255.0) * (maximum - minimum)
            else:                                            # :771-772
                lower = upper = minimum
        self.set_threshold(lower, upper, lut_update)         # :774

    def set_auto_threshold(self, method):
        """ImagePlus.setAutoThreshold, ImagePlus.java:3179-3182 — **two lines, one of them
        a delegation**.

            public void setAutoThreshold(String method) {
                IJ.setAutoThreshold(this, method);
            }

        The public door, and the one `ThresholdAdjuster.autoSetLevels:509` opens. Everything
        is in `ij.set_auto_threshold`, which is where ij1 puts it too — including the
        `ThresholdAdjuster.setMethod` write that makes a macro's method name outlive the
        call.
        """
        from pyfiji.ij1.ij import IJ

        IJ.set_auto_threshold(self, method)                  # :3181

    def auto_threshold_from_options(self, options: str):
        """ImageProcessor.setAutoThreshold(String), ImageProcessor.java:594-613, **plus** the
        `Method` overload at `:631-681` that it tails into.

            boolean darkBackground = method.contains("dark");
            noReset = method.contains("no-reset");
            histogram16 = method.contains("16") && getBitDepth()==16;
            addOne = !method.contains("16");
            int lut = RED_LUT;
            if (method.contains("b&w")) lut = BLACK_AND_WHITE_LUT;
            if (method.contains("over")) lut = OVER_UNDER_LUT;
            if (method.contains("no-lut")) lut = NO_LUT_UPDATE;
            int index = method.indexOf(" ");
            if (index!=-1) method = method.substring(0, index);
            setAutoThreshold(method, darkBackground, lut);
            noReset = false;

        **Every option is a substring test on the whole string**, which is why they can be
        written in any order and why `"16-bit"` sets `histogram16` and clears `addOne`
        through two separate tests of `"16"`. `"Default dark no-reset"` — what
        `ThresholdAdjuster.autoSetLevels` builds on a fresh preferences file — therefore
        means: dark background, do not reset the display range, 256 bins, add one to the
        threshold, paint red.

        `noReset`, `histogram16` and `addOne` are `private` fields of the processor
        (`ImageProcessor.java:78-80`) used as hidden parameters between these two methods and
        cleared on the way out. They are locals and arguments here: ADR 0007's value object
        has nowhere to put a field whose whole lifetime is one call, and the clearing
        statement (`:612`) proves ij1 wants the same.

        **Three arms of the `Method` overload are not reached from `ThresholdAdjuster` and
        are built anyway**, because the option string is user-typable through
        `IJ.setAutoThreshold` and a silently-wrong branch is worse than a loud one: the
        non-byte conversion (`:636-647`), the inverted-LUT swap (`:660-671`) and the
        `histogram16` arm's `setThreshold` instead of `scaleAndSetThreshold` (`:674-678`).
        The last is the one that matters most — a 16-bit histogram's threshold is already an
        actual level, so scaling it would square the range.
        """
        from pyfiji.ij1.image_processor import (
            BLACK_AND_WHITE_LUT,
            NO_LUT_UPDATE,
            OVER_UNDER_LUT,
            RED_LUT,
        )

        if options is None:                                  # :595-596
            raise ValueError("Null method")
        dark_background = "dark" in options                  # :597
        no_reset = "no-reset" in options                     # :598
        histogram16 = "16" in options and self.bit_depth() == 16     # :599
        add_one = "16" not in options                        # :600
        lut = RED_LUT                                        # :601
        if "b&w" in options:                                 # :602-603
            lut = BLACK_AND_WHITE_LUT
        if "over" in options:                                # :604-605
            lut = OVER_UNDER_LUT
        if "no-lut" in options:                              # :606-607
            lut = NO_LUT_UPDATE
        index = options.find(" ")                            # :608
        name = options[:index] if index != -1 else options   # :609-610
        self._auto_threshold(name, dark_background, lut, no_reset, histogram16, add_one)

    def _auto_threshold(self, name, dark_background, lut_update,
                        no_reset, histogram16, add_one):
        """ImageProcessor.setAutoThreshold(Method,boolean,int), ImageProcessor.java:631-681.

        The histogram is taken from a **byte** processor: a 16- or 32-bit image is reduced
        through `convertToByte(true)` first (`:641`), which is why the seventeen algorithms
        only ever see 256 bins and why `scaleAndSetThreshold` is needed to put the answer
        back. `histogram16` is the exception and skips the whole block.

        `!noReset || lutUpdate==OVER_UNDER_LUT` (`:639`) is the display-range reset the
        *Don't reset range* checkbox turns off — and `OVER_UNDER` overrides the checkbox,
        because that mode paints the two tails and needs the range to contain them.

        **The roi is the processor's, not the image's.** `ij.set_auto_threshold` puts it
        there (`IJ.java:1496`), and it is load-bearing: on the 8-bit specimen of
        `command-effects.tsv:158` the whole plane answers 128 and the recorded roi answers
        97, which is the difference between the cell and a number that looks like one.
        """
        from pyfiji.ij1 import auto_thresholder, image_statistics, plugin_filter_runner
        from pyfiji.ij1.image_processor import OVER_UNDER_LUT, convert_to_byte
        from pyfiji.ij1.measurements import AREA, MEAN, MIN_MAX, MODE, STD_DEV

        if self.image_type == COLOR_RGB:                     # :632-633
            return
        not_byte_data = self.image_type not in (GRAY8, COLOR_256)   # :635
        if not_byte_data and not histogram16:                # :636
            # `:639-640` runs **before** the processor is read, so the conversion two
            # statements down scales by the range this reset may just have widened.
            if not no_reset or lut_update == OVER_UNDER_LUT:  # :639-640
                self.reset_min_and_max()
            # `:634`'s `double min=0.0, max=0.0` and `:643`'s assignment to them have no
            # reader in the remaining fifty lines. Dead in ij1, absent here.
            plane = convert_to_byte(self.processor(), True)  # :644
        else:
            plane = self.processor()

        rect = None
        roi2 = self.roi                                      # the roi IJ.java:1496 installed
        if roi2 is not None and roi2.is_area():
            rect = roi2.bounds_rect()
        mask = plugin_filter_runner.mask_of(self)
        stats = image_statistics.get_statistics(             # :650
            plane, AREA + MEAN + MODE + STD_DEV + MIN_MAX, None, rect, mask)
        histogram = [int(v) for v in stats.histogram]        # :653
        if histogram16 and stats.histogram16 is not None:    # :654-655
            histogram = [int(v) for v in stats.histogram16]
        threshold = auto_thresholder.get_threshold(          # :656
            name, histogram, subtract_one=add_one)           # :652
        tmax = 255.0                                         # :658
        if len(histogram) > 256:                             # :659-660
            tmax = 65535.0
        inverted = self.is_inverted_lut()
        if dark_background:                                  # :661
            if inverted:                                     # :662-663
                lower, upper = 0.0, float(threshold)
            else:                                            # :664-665
                lower, upper = threshold + (1 if add_one else 0), tmax
        else:                                                # :666
            if inverted:                                     # :667-668
                lower, upper = threshold + (1 if add_one else 0), tmax
            else:                                            # :669-670
                lower, upper = 0.0, float(threshold)
        if histogram16:                                      # :673-674
            self.set_threshold(lower, upper, lut_update)
        else:
            if lower > 255:                                  # :676
                lower = 255
            self.scale_and_set_threshold(lower, upper, lut_update)      # :677

    def set_binary_threshold(self):
        """ImageProcessor.setBinaryThreshold, ImageProcessor.java:818-829 — the invisible one.

            if (!(this instanceof ByteProcessor)) return;
            double t1=255.0, t2=255.0;
            boolean invertedLut = isInvertedLut();
            if ((invertedLut&&ij.Prefs.blackBackground) || (!invertedLut&&!ij.Prefs.blackBackground)) {
                t1 = 0.0;
                t2 = 0.0;
            }
            setThreshold(t1, t2, ImageProcessor.NO_LUT_UPDATE);

        The pair `reset_binary_threshold` removes, written from the other end: a degenerate
        range at one value with `NO_LUT_UPDATE`, so nothing is painted and `is_threshold()`
        is nonetheless true.

        **The condition is `EDM`'s `background255` spelled a second time** — the same
        `(invertedLut && blackBackground) || (!invertedLut && !blackBackground)` as
        `EDM.setup:137`, so the threshold lands on the value the *background* holds and the
        marked range is the background rather than the objects. Two sites, one rule, and
        `test_edm` asserts they agree because that is how they would drift.

        The `ByteProcessor` guard is a bit-depth test in class form, as everywhere else in
        this file; `set_threshold` refuses `COLOR_RGB` on its own account one line in, so
        the guard here is what keeps a 16-bit image out.

        One caller, `EDM.run:192` (`edm.EDM.run`), the watershed arm — which is why the
        threshold `Process ▸ Binary ▸ Watershed` leaves behind survives the runner's
        `resetBinaryThreshold` (`PlugInFilterRunner.java:122-123` skips it for
        `KEEP_THRESHOLD`, and `watershed` is the one argument that sets that flag).
        """
        from pyfiji.ij1 import prefs
        from pyfiji.ij1.image_processor import NO_LUT_UPDATE

        if self.image_type not in (GRAY8, COLOR_256):        # :820
            return
        inverted_lut = self.is_inverted_lut()                # :822
        background_is_zero = ((inverted_lut and prefs.black_background())
                              or (not inverted_lut and not prefs.black_background()))
        value = 0.0 if background_is_zero else 255.0         # :821, :823-826
        self.set_threshold(value, value, NO_LUT_UPDATE)      # :828

    def reset_binary_threshold(self):
        """ImageProcessor.resetBinaryThreshold, ImageProcessor.java:831-838.

            if (minThreshold==maxThreshold && lutUpdateMode==NO_LUT_UPDATE)
                resetThreshold();

        ij1's own comment calls what it removes *"the invisible threshold set by the
        MakeBinary and Convert to Mask commands"* — `Thresholder`'s `setThreshold(fcolor,
        fcolor, NO_LUT_UPDATE)` (`:254`, `:327`), a degenerate range at the mask's
        foreground value that marks a binary image without painting anything.

        **Both terms are needed and each has a case.** `min==max` is false for an ordinary
        threshold, so a user's own `51-199` survives; `NO_LUT_UPDATE` is false for a
        processor nobody thresholded, whose pair is `NO_THRESHOLD`/`NO_THRESHOLD` and so
        *equal* — see `lut_update_mode` in `__init__` for why the second term is what saves
        that case.

        Two callers, and they disagree on one specimen: `Thresholder.applyThreshold:154`
        clears a leftover mask threshold before making a new one, and
        `PlugInFilterRunner:122-123` clears the one the filter just set — but only when the
        processor it is holding is still the image's. See
        `plugin_filter_runner.PlugInFilterRunner._one_slice` for how that identity is
        expressed here and `docs/wayfinder/thresholder.md` for the cell it decides.
        """
        from pyfiji.ij1.image_processor import NO_LUT_UPDATE

        if (self.min_threshold == self.max_threshold
                and self.lut_update_mode == NO_LUT_UPDATE):
            self.reset_threshold()

    # -- calibration -------------------------------------------------------
    @staticmethod
    def get_global_calibration():
        """ImagePlus.getGlobalCalibration, ImagePlus.java:2762-2764."""
        return _GLOBAL_CALIBRATION

    @staticmethod
    def set_global_calibration(cal):
        """ImagePlus.setGlobalCalibration, ImagePlus.java:2753-2759."""
        set_global_calibration(cal)

    @staticmethod
    def get_static_global_calibration():
        """ImagePlus.getStaticGlobalCalibration, ImagePlus.java:2767-2769."""
        return _GLOBAL_CALIBRATION

    @property
    def calibration(self):
        """ImagePlus.getCalibration, ImagePlus.java:2729-2740.

        Returns a copy of `_GLOBAL_CALIBRATION` bound to `self` when a global
        calibration is active and `ignore_global_calibration` is false; otherwise
        returns this image's local calibration, creating a default if `None`.
        """
        if (_GLOBAL_CALIBRATION is not None
                and not self.ignore_global_calibration
                and not self._in_global_cal_set_image):       # :2731
            gc = _GLOBAL_CALIBRATION.copy()                   # :2732
            self._in_global_cal_set_image = True
            try:
                gc.set_image(self)                            # :2733
            finally:
                self._in_global_cal_set_image = False
            return gc                                         # :2734
        if self._calibration is None:                         # :2736
            self._calibration = Calibration(                  # :2737
                bit_depth=BIT_DEPTH[self.image_type])
        return self._calibration                              # :2738

    @calibration.setter
    def calibration(self, cal):
        self._calibration = cal

    def get_calibration(self):
        """ImagePlus.getCalibration, ImagePlus.java:2729-2740."""
        return self.calibration

    def get_local_calibration(self):
        """ImagePlus.getLocalCalibration, ImagePlus.java:2773-2777."""
        if self._calibration is None:                         # :2774
            self._calibration = Calibration(                  # :2775
                bit_depth=BIT_DEPTH[self.image_type])
        return self._calibration                              # :2776

    def set_ignore_global_calibration(self, ignore):
        """ImagePlus.setIgnoreGlobalCalibration, ImagePlus.java:2779-2781."""
        self.ignore_global_calibration = bool(ignore)         # :2780

    def set_calibration(self, cal):
        """ImagePlus.setCalibration, ImagePlus.java:2743-2750.

            if (cal==null) calibration = null;
            else {
                calibration = cal.copy();
                calibration.setImage(this);
            }

        **It installs a copy, so the caller's object and the image's part company here.**
        `ImageConverter.convertToGray32` relies on that in a way that is easy to read past:
        it passes the very calibration it took off the image at the start (`:176`, `:187`),
        which by then has already been disabled in place by `setProcessor`'s `setType` — so
        the copy is of a cleared calibration, and `setImage` clears it again. Two routes to
        the same state, and the reference's `live` group measures both.

        `cal=None` sets the local field to `None`, and the next read via `calibration`
        rebuilds a default one (`:2736-2737`) when no global calibration is active.
        """
        if cal is None:                                       # :2744-2745
            self._calibration = None
            return
        self._calibration = cal.copy()                        # :2747
        self._calibration.set_image(self)                     # :2748

    # -- Duplicate..., and the two wrappers the plugin calls (#94) -----------
    def duplicate(self):
        """ImagePlus.duplicate, ImagePlus.java:2521-2527 — **and the bracket is the point.**

            Roi roi = getRoi();
            deleteRoi();
            ImagePlus imp2 = (new Duplicator()).run(this);
            setRoi(roi);
            return imp2;

        **Eleven of smFRETanalyzer's thirteen `Duplicator` call sites are this method**, and
        what it adds over `Duplicator.run(imp)` is three lines that make the selection
        invisible to the duplication and then put it back. So `imp.duplicate()` is *always*
        the whole plane, whatever is selected, where `Duplicator().run(imp)` crops — the
        opposite of what the names suggest.

        `deleteRoi()` and `setRoi(roi)` both touch the **source**, so a caller watching the
        source sees the selection blink. The reference's `srcroi` column is what says it came
        back; on the `crop()` path below it never left.
        """
        from pyfiji.ij1.duplicator import Duplicator

        roi = self.roi                                        # :2522
        self.delete_roi()                                     # :2523
        imp2 = Duplicator().run(self)                         # :2524
        self.roi = roi                                        # :2525, setRoi(roi)
        return imp2

    def create_hyper_stack(self, title, channels, slices, frames, bit_depth):
        """ImagePlus.createHyperStack, ImagePlus.java:2668-2687 — **an empty hyperstack, and
        ADR 0007 fills it where ij1 leaves holes**.

            int size = channels*slices*frames;
            ImageStack stack2 = new ImageStack(width, height, size); // create empty stack
            ImageProcessor ip2 = null;
            switch (bitDepth) { case 8: ip2 = new ByteProcessor(width, height); ... }
            stack2.setPixels(ip2.getPixels(), 1); // can't create ImagePlus will null 1st image
            ImagePlus imp2 = new ImagePlus(title, stack2);
            stack2.setPixels(null, 1);
            imp2.setDimensions(channels, slices, frames);
            imp2.setCalibration(getCalibration());
            imp2.setOpenAsHyperStack(true);
            return imp2;

        ij1's own comment says the method *"has been replaced by IJ.createHyperStack()"*, and
        the two are not interchangeable: `IJ.createHyperStack` wraps its result in a
        `CompositeImage` at `IJ.COMPOSITE` and copies no calibration, where this one does
        neither and does. `HyperStackReducer.run:56` is the only caller in ij1 and
        [#317](https://github.com/aseeber/PyFiji/issues/317) is what brought it here.

        **THE THREE-LINE NULL DANCE IS THE DIVERGENCE, AND IT IS OBSERVABLE IN EXACTLY ONE
        PLACE.** `new ImageStack(w,h,size)` allocates `size` **null** slots; one real plane is
        pushed into slot 1 only because `new ImagePlus(title, stack)` refuses an empty first
        slice, and the very next line takes it out again. So ij1 hands back an image whose
        every slot is null. ADR 0007's dense 5-D volume has no null plane, so what comes back
        here is `size` **zeroed** planes.

        The one reader of the difference is `HyperStackReducer.reduce`'s fork at
        `HyperStackReducer.java:112-115`:

            if (stack2.getPixels(n2)!=null)
                stack2.getProcessor(n2).insert(ip, 0, 0);
            else
                stack2.setPixels(ip.getPixels(), n2);

        With nulls ij1 takes `setPixels` and the reduced image **aliases** the source's pixel
        arrays; with zeros it takes `insert` and copies. **The pixels are identical either
        way** — `reduce` visits every one of the `size` slots exactly once and inserts a plane
        of the full width and height at `(0,0)`, so the copy overwrites everything the zeros
        held. What changes is whether a later write to the source shows through, and on this
        method's one path it cannot be seen: `run` reaches here only with `keep` false, and
        `:77-80` closes the source two statements after `reduce` returns.

        **`run`'s other arm already takes the `insert` branch in ij1 too** — `:50`'s
        `IJ.createImage` allocates real black planes — so the fork is live in ij1 between its
        own two arms, and PyFiji collapses it to the arm a click takes.

        `new ImagePlus(title, stack2)` sets no dimensions of its own, which is why `:2683`
        follows; here `image_stack.image_of` builds the flat run and `set_dimensions` re-cuts
        it, so the pair is the same two statements.
        """
        from pyfiji.ij1 import image_stack

        size = channels * slices * frames                     # :2670
        # `:2671-2681` — the empty stack, the one typed processor and the two `setPixels`
        # calls that put it in and take it out. One `image_stack.create` here, and the
        # divergence it stands for is the docstring above. `create` raises on a bit depth
        # that is not 8/16/24/32, which is `:2678`'s `IllegalArgumentException`.
        stack2 = image_stack.create(self.width, self.height, size, bit_depth)
        imp2 = image_stack.image_of(title, stack2)            # :2682
        imp2.set_dimensions(channels, slices, frames)         # :2683
        imp2.set_calibration(self.calibration)                # :2684
        imp2.open_as_hyperstack = True                        # :2685
        return imp2                                           # :2686

    def crop(self):
        """ImagePlus.crop, ImagePlus.java:2549-2551 — one line, and **not `Image ▸ Crop`**.

            return (new Duplicator()).crop(this);

        `Image ▸ Crop`'s command class is `ij.plugin.Resizer` at the argument `crop`, and
        `Resizer` never calls this method: it reads the ROI bounds itself, sets
        `interpolationMethod = ImageProcessor.NONE` and resizes in place
        (`Resizer.java:70-74`). So the two things called "crop" are different code with
        different outcomes — this one **returns a new image** and leaves the source alone,
        `Resizer` **replaces** the source's pixels.

        smFRETanalyzer calls this twice per frame, to split one frame into two channels with
        `setRoi` + `crop()`. That is why `Image ▸ Duplicate...` carries thirteen call sites
        and `Image ▸ Crop` carries none — the finding `docs/wayfinder/smfret-calls.md` §"the
        row is `Duplicate...`, not `Crop`" is about.

        **No ROI bracket**, unlike `duplicate()` above: the selection is left in place and
        `Duplicator.crop` reads it, so this one crops.
        """
        from pyfiji.ij1.duplicator import Duplicator

        return Duplicator().crop(self)                        # :2550

    def crop_options(self, options):
        """ImagePlus.crop(String), ImagePlus.java:2559-2584 — **a five-way parse.**

            if (options==null || options.contains("stack"))  return new Duplicator().run(this);
            else if (options.contains("whole")) { save roi; roi=null; crop(); restore; }
            else if (options.contains("slice") || stackSize==1)  return crop();
            else { split on " -"; if (length!=2) return crop();
                   parse both; if either NaN return crop();
                   clamp; if (s1>s2) {s1=1; s2=stackSize;}
                   return new Duplicator().run(this, (int)s1, (int)s2); }

        Python cannot overload on the argument list, so the string form gets its own name.
        Four things about it, and three are easy to read past:

        * **`null` and `"stack"` both mean `run(imp)`** — the *whole* stack. So the default
          for a method called `crop` is not to crop the slice at all.
        * **`"whole-slice"` writes the private `roi` field directly** (`:2564-2570`) rather
          than calling `deleteRoi()`, and puts it back the same way. That is the only route
          to *"this slice, uncropped"* and it bypasses whatever `deleteRoi` would have done.
        * **`"slice"` is also what a single-image call takes**, because the condition is
          `options.contains("slice") || stackSize==1` — so on a one-slice image every option
          but `stack`/`whole` lands here, including a range and a typo.
        * **A bad range falls back to `crop()`**, three separate ways: not two tokens, either
          token not a number, or — after clamping — `s1>s2`, which resets to the whole stack
          rather than falling back. Four inputs, three of them silent.

        `Tools.split(options, " -")` splits on **either** a space or a dash, so `"2 3"` and
        `"2-3"` are the same request and `"-2-3"` is three tokens and a fallback.
        """
        from pyfiji.ij1 import prefs
        from pyfiji.ij1.duplicator import Duplicator, split

        stack_size = self.stack_size()                         # :2560
        if options is None or "stack" in options:               # :2561-2562
            return Duplicator().run(self)
        if "whole" in options:                                  # :2563-2570
            save_roi = self.roi
            if save_roi is not None:
                self.roi = None                                # :2566, the field
            imp2 = self.crop()                                 # :2567
            if save_roi is not None:
                self.roi = save_roi                            # :2569
            return imp2
        if "slice" in options or stack_size == 1:               # :2571-2572
            return self.crop()
        rng = split(options, " -")                              # :2574
        if len(rng) != 2:                                       # :2575-2576
            return self.crop()
        s1 = prefs.parse_double(rng[0])                         # :2577
        s2 = prefs.parse_double(rng[1])                         # :2578
        if math.isnan(s1) or math.isnan(s2):                    # :2579-2580
            return self.crop()
        if s1 < 1:                                              # :2581
            s1 = 1.0
        if s2 > stack_size:                                     # :2582
            s2 = float(stack_size)
        if s1 > s2:                                             # :2583
            s1, s2 = 1.0, float(stack_size)
        return Duplicator().run(self, int(s1), int(s2))         # :2584

    def trim_processor(self):
        """ImagePlus.trimProcessor, ImagePlus.java:995-1004 — **and it stopped being a named
        absence at [#642](https://github.com/aseeber/PyFiji/issues/642).**

            ImageProcessor ip2 = ip;
            if (!locked && ip2!=null) {
                if (IJ.debugMode) IJ.log(title + ": trimProcessor");
                Roi roi2 = getRoi();
                if (roi2!=null && roi2.getPasteMode()!=Roi.NOT_PASTING)
                    roi2.endPaste();
                ip2.setSnapshotPixels(null);
            }

        Its whole job is to drop the processor's **snapshot** — the undo buffer
        `ImageProcessor.snapshot()` fills — before a conversion throws the processor away.
        This method's body used to be empty, under a sentence that was accurate when it was
        written: *"PyFiji has no processor-level snapshot: `ij1/undo.py` keeps its copy on
        `Undo` itself"*. It has one now, in exactly one place — `Roi.paste_snapshot`, which
        is where ADR 0007 puts `snapshotPixels` for the one pair of statements that produces
        and consumes it (`Roi.start_paste`'s docstring is the argument). So both halves of
        ij1's body have a counterpart: `:1000-1001`'s guarded `endPaste` and `:1002`'s
        `setSnapshotPixels(null)` — **the same two statements in the same order**, over the
        one field instead of over the processor.

        **`locked` gates the whole body**, which is worth recording: `Converter.run` locks
        the image before calling `convert` (`Converter.java:28`), so on the menu path
        `trimProcessor` does *nothing at all* — the snapshot survives a conversion driven by
        a click and is dropped by one driven by a script. That asymmetry is now observable
        rather than merely recorded: a floating paste survives `Image ▸ Type ▸ 8-bit` and
        does not survive the same conversion from a script, which is ij1's behaviour and not
        an accident to fix (ADR 0005).

        `:997`'s `IJ.debugMode` log is `image_writer.py:90`'s rule, a flag with no writer
        here. `ip2!=null` is the `self.planes is not None` test.
        """
        if self.locked:                                        # :996
            return
        # `:997`'s debug log — see the docstring.
        roi2 = self.roi                                        # :998
        from pyfiji.ij1 import roi as roi_module

        if roi2 is not None and roi2.get_paste_mode() != roi_module.NOT_PASTING:   # :1000
            roi2.end_paste(self)                               # :1001
        if roi2 is not None:
            # `:1002`, `ip2.setSnapshotPixels(null)`. ij1 nulls the processor's buffer; this
            # port keeps the one snapshot it has on the selection, so this is the same
            # statement over the field that holds it. An image with no selection has no
            # snapshot anywhere, which is why the null test is on `roi2` rather than on `ip`.
            roi2.paste_snapshot = None

    # -- Image ▸ Overlay ▸ Flatten, ImagePlus.java:3205-3243 (#526) ----------

    def create_image_plus(self):
        """ImagePlus.createImagePlus, ImagePlus.java:2649-2665 — **a carrier with no pixels.**

            ImagePlus imp2 = new ImagePlus();
            imp2.setType(getType());
            imp2.setCalibration(getCalibration());
            ... Info, properties, a cloned FileInfo with directory and url nulled ...

        `new ImagePlus()` is the no-argument constructor, so the result has a null
        processor and `getWidth()` is **0**. That zero is not incidental:
        `flatten` builds the flattening canvas on this object and
        `ImageCanvas.paint:222` forks on `imageWidth!=0`, so the carrier's emptiness is
        what keeps `flatten` off `paintDoubleBuffered` — see `image_canvas.paint`.

        `duplicator.create_image_plus` is the *other* transcription of this method and
        they are not duplicates: that one is this call plus the `setStack`/`setProcessor`
        every `Duplicator` caller follows it with, so it never produces the empty state,
        which is the only state `flatten` wants.

        ~~NOT TRANSCRIBED: the `FileInfo` clone at `:2658-2663`~~ — **it is, as of
        [#614](https://github.com/aseeber/PyFiji/issues/614), and the reason the old
        sentence gave is why it had to be.** That sentence was *"`flatten` throws its
        carrier away sixteen statements later, so nothing can read it"*, which was a
        statement about `flatten` being the only caller. `Orthogonal_Views.run:86`/`:89` is
        the second, its two carriers become the row's two output windows, and
        `command-effects.tsv:186` records `img.fi=s.tif|-` on the front one — the file name
        kept and the directory nulled, which is exactly the three statements of the clone.
        One cell, and it is the only evidence in this tree that `:2660-2661` null two
        fields rather than one.
        """
        empty = np.zeros((1, 1, 1, 0, 0), dtype=DTYPE[self.image_type])
        imp2 = ImagePlus("", empty, self.image_type)           # :2650-2651
        imp2.set_calibration(self.calibration)                 # :2652
        info = self.get_property("Info")                       # :2653-2655
        if info is not None:
            imp2.set_property("Info", info)
        imp2.set_properties(self.properties_as_array())        # :2656
        fi = self.original_file_info()                         # :2657
        if fi is not None:                                     # :2658
            # `(FileInfo)fi.clone()` — a **shallow** field copy, which is what
            # `Object.clone` gives and what `copy.copy` gives.
            # `duplicator.create_image_plus` is the other transcription of these six
            # lines and is character-identical; the two stay apart because that one is
            # this call *plus* the `setStack` every `Duplicator` caller follows it with.
            fi = copy.copy(fi)                                 # :2659
            fi.directory = None                                # :2660
            fi.url = None                                      # :2661
            imp2.file_info = fi                                # :2662, `setFileInfo`
        return imp2

    def copy_scale(self, imp):
        """ImagePlus.copyScale, ImagePlus.java:2690-2693.

            if (imp!=null && globalCalibration==null)
                setCalibration(imp.getCalibration());
        """
        if imp is not None and _GLOBAL_CALIBRATION is None:    # :2691
            self.set_calibration(imp.calibration)              # :2692

    def set_point_scale(self, roi2, overlay2):
        """ImagePlus.setPointScale, ImagePlus.java:3343-3359."""
        ic = self.get_canvas()                                 # :3344
        if ic is None:                                         # :3345-3346
            return
        scale = 1.0 / ic.get_magnification()                   # :3347
        if scale == 1.0:                                       # :3348-3349
            return
        from pyfiji.ij1 import roi as roi_module

        if roi2 is not None and roi2.type == roi_module.POINT:  # :3350-3351
            roi2.set_flatten_scale(scale)
        if overlay2 is not None:                               # :3352-3358
            for r in overlay2:
                if r is not None and r.type == roi_module.POINT:
                    r.set_flatten_scale(scale)

    def flatten(self):
        """ImagePlus.flatten, ImagePlus.java:3211-3243 — the overlay and the selection,
        painted over the displayed image into an RGB copy.

        Eighteen statements, and the one that decides whether this method can exist at all
        is `:3233-3234`::

            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,
                antialiasRendering?VALUE_ANTIALIAS_ON:VALUE_ANTIALIAS_OFF);

        with `antialiasRendering` defaulting to `true` (`:99`). A faithful flatten has to
        match **Java2D's rasteriser**, and
        [#526](https://github.com/aseeber/PyFiji/issues/526) decided which shapes it can by
        measuring them: `docs/wayfinder/flatten-reference.tsv` drives this method over
        twenty selections in a JVM with no Fiji in it and commits every flattened raster
        whole. The partition is sharp and it is not about ij1 at all -- it is Java2D's
        default `KEY_STROKE_CONTROL`, `STROKE_NORMALIZE`, snapping thin axis-aligned
        strokes onto pixel centres. `raster_painter` holds the table and the refusals.

        **A rectangle is exact, and it is the shape every measured cell carries**: ADR
        0014's fixed precondition is `ovl=1:4,4,8,8` with `roi=32,32,16,16`, and
        `docs/wayfinder/command-effects.tsv:244` is the running Fiji's answer for the row
        this method gates.

        What is skipped and why:

        * `:3212`'s `IJ.debugMode` log line, which five other modules also decline.
        * `:3225`'s `IJ.wait(100)`, reached only when the image has a window. PyFiji's
          `delete_roi` repaints synchronously, so the wait is for a repaint that has
          already happened -- and `getWindow()!=null` is the condition, which this
          transcription keeps so the arm is a statement with a false guard rather than an
          omission.
        * `:3241`'s `setProperties(getPropertiesAsArray())`, which is kept.

        `:3215`'s `crop("whole-slice")` is why a stack flattens to one plane, and is the
        reason `command-effects.tsv:244` records `img.n=17>1` on its input and `img.n=1`
        on its output.
        """
        from pyfiji.ij1 import image_canvas as image_canvas_module, roi as roi_module
        from pyfiji.raster_painter import RasterPainter

        imp_copy = self
        if self.stack_size() > 1:                              # :3214-3215
            imp_copy = self.crop_options("whole-slice")
        imp2 = imp_copy.create_image_plus()                    # :3216
        imp2.set_overlay(imp_copy.overlay)                     # :3217
        imp2.title = FLATTEN_TITLE                             # :3218
        ic2 = image_canvas_module.ImageCanvas(imp2)            # :3219
        imp2.flattening_canvas = ic2                           # :3220
        imp2.roi = self.roi                                    # :3221
        overlay2 = self.overlay                                # :3222
        # `:3223-3226` — **an overlay deletes the selection**, unless the selection is a
        # point. So the two can never both be drawn, and the `gray-sel` half of the
        # reference is the only half that measures handles.
        if overlay2 and imp2.roi is not None and imp2.roi.type != roi_module.POINT:
            imp2.delete_roi()                                  # :3224
            if self.get_window() is not None:                  # :3225
                from pyfiji.ij1.ij import IJ

                IJ.wait(100)
        self.set_point_scale(imp2.roi, overlay2)               # :3227
        ic = self.get_canvas()                                 # :3228
        if ic is not None:                                     # :3229-3230
            ic2.show_all_list = ic.show_all_list
        painter = RasterPainter(self.width, self.height)       # :3231-3232
        painter.set_antialias(ANTIALIAS_RENDERING)             # :3233-3234
        painter.buffer[:] = self.display_argb()                # :3235
        ic2.paint(painter)                                     # :3236
        imp2.flattening_canvas = None                          # :3237
        imp3 = ImagePlus("Flat_" + self.title,                 # :3238
                         painter.buffer.reshape(1, 1, 1, self.height, self.width).copy(),
                         COLOR_RGB)
        imp3.copy_scale(self)                                  # :3239
        imp3.set_property("Info", self.get_property("Info"))   # :3240
        imp3.set_properties(self.properties_as_array())        # :3241
        return imp3

    def flatten_stack(self):
        """ImagePlus.flattenStack, ImagePlus.java:3252-3290 — flatten all slices of a stack
        or HyperStack in place onto an RGB stack.
        """
        from pyfiji.ij1.image_converter import ImageConverter

        composite = self.composite                             # :3254
        if self.bit_depth() != 24:                             # :3255
            ImageConverter(self).convert_to_rgb()              # :3256
        overlay1 = self.overlay                                # :3257
        roi_manager_overlay = None                             # :3258
        roi_manager_show_all_mode = not prefs.get(prefs.SHOW_ALL_SLICE_ONLY)  # :3259
        ic = self.get_canvas()                                 # :3260
        if ic is not None:                                     # :3261
            roi_manager_overlay = ic.show_all_list             # :3262
        self.set_overlay(None)                                 # :3263
        if roi_manager_overlay is not None:                    # :3264
            from pyfiji.ij1 import roi_manager

            rm = roi_manager.get_instance()                    # :3265
            if rm is not None:                                 # :3266
                rm.run_command("show none")                    # :3267
        overlay2 = overlay1 if overlay1 is not None else roi_manager_overlay  # :3269
        if composite and overlay2 is None:                     # :3270
            return                                             # :3271
        if overlay2 is None or len(overlay2) == 0:             # :3272
            raise RuntimeError("A non-empty overlay is required")  # :3273
        out_arr = np.empty(self.planes.shape, dtype=DTYPE[COLOR_RGB])  # :3274
        show_all = False if overlay1 is not None else roi_manager_show_all_mode  # :3275
        if self.is_hyperstack():                               # :3276
            z_count = self.n_slices                            # :3277
            for z in range(1, z_count + 1):                    # :3278
                for t in range(1, self.n_frames + 1):          # :3279
                    self._flatten_image(out_arr, t - 1, z - 1,
                                        z + (t - 1) * z_count,
                                        overlay2, show_all, z=z, t=t)  # :3280-3281
        else:                                                  # :3284
            for s in range(1, self.stack_size() + 1):          # :3285
                t_idx, z_idx = divmod(s - 1, max(self.n_slices, 1))
                self._flatten_image(out_arr, t_idx, z_idx, s,
                                    overlay2, show_all)        # :3286
        self.set_stack(None, ArrayPlanes(out_arr), COLOR_RGB)  # :3289

    def _flatten_image(self, out_arr, t_idx, z_idx, slice_num, overlay, show_all,
                       *, z=None, t=None):
        """ImagePlus.flattenImage, ImagePlus.java:3295-3331 — flatten overlay on one slice."""
        slice_2d = np.asarray(self.planes.plane(t_idx, z_idx, 0))  # :3296
        imp1 = ImagePlus("temp", ArrayPlanes(slice_2d[None, None, None, :, :]), COLOR_RGB)  # :3297
        w = imp1.width                                         # :3298
        h = imp1.height                                        # :3299
        ovl_copy = [r.clone() for r in overlay]
        for r in ovl_copy:                                     # :3300-3301
            if z is None:
                roi_position = r.position                      # :3302
                if not (roi_position == 0 or roi_position == slice_num or show_all):  # :3304
                    r.set_location_double(float(w), float(h))  # :3305
            else:
                c_pos = r.c_position()                         # :3322
                z_pos = r.z_position()                         # :3323
                t_pos = r.t_position()                         # :3324
                if not (((c_pos == 1 or c_pos == 0)
                         and (z_pos == z or z_pos == 0)
                         and (t_pos == t or t_pos == 0)) or show_all):  # :3325
                    r.set_location_double(float(w), float(h))  # :3326
        imp1.set_overlay(ovl_copy)                             # :3307
        imp2 = imp1.flatten()                                  # :3308
        out_arr[t_idx, z_idx, 0, :, :] = imp2.planes.plane(0, 0, 0)  # :3309

    def display_argb(self):
        """`g.drawImage(getImage(), 0, 0, null)` into a `TYPE_INT_ARGB` buffer — the one
        statement of `flatten` that moves pixels rather than drawing chrome
        (`ImagePlus.java:3233-3234`).

        `display_image` already does the per-type dispatch and hands back either packed
        RGB or an 8-bit index array with the palette it is read through; this is the blit
        that resolves the second case, which Java2D does inside `drawImage` by consulting
        the `IndexColorModel`. The alpha byte is set because the destination is
        `TYPE_INT_ARGB` and `drawImage` of an opaque source writes opaque pixels.
        """
        pixels, model = self.display_image()
        if model == DIRECT_COLOR_MODEL:
            return (np.asarray(pixels, dtype=np.uint32) | 0xFF000000).astype(np.uint32)
        palette = self.color_model.palette
        rgb = palette[np.asarray(pixels, dtype=np.intp)]
        return (0xFF000000
                | (rgb[..., 0].astype(np.uint32) << 16)
                | (rgb[..., 1].astype(np.uint32) << 8)
                | rgb[..., 2].astype(np.uint32)).astype(np.uint32)

    # -- the internal clipboard, ImagePlus.java:2882-3041 (#304) -------------
    #
    # Five methods and one static, and the static is the whole subsystem: `Edit > Copy`,
    # `Edit > Cut`, `Edit > Paste`, `File > New > Internal Clipboard` and
    # `Reset... > Clipboard` all read or write `image_plus.clipboard` and nothing else does.
    # `paste()` was the fifth and was absent until
    # [#527](https://github.com/aseeber/PyFiji/issues/527) — see the module-level
    # `clipboard` global for which half of it that ticket built.

    def cut(self):
        """ImagePlus.cut, ImagePlus.java:2884-2886 — `copy(true)`, and nothing else."""
        self.copy(True)                                        # :2885

    def copy(self, cut=False):
        """ImagePlus.copy(boolean), ImagePlus.java:2897-2934 — the crop that fills the slot.

        The clipboard is **the ROI's crop of the current slice**, never the stack: `ip` is
        `getProcessor()`, which is one plane, and `ip.crop()` is `set_roi`'s intersection of
        it with `self.roi`. With no selection `crop` takes the whole plane, which is the
        `Copy` docstring's *"the entire image if there is no selection"* falling out of
        `set_roi`'s default rather than being a branch.

        **`roi==null` is set by the method for a non-area selection** (`:2899-2900`), so a
        line or a point copies the whole plane *and* leaves the clipboard's own roi unset —
        two consequences of one assignment, and the second is what `showInternalClipboard`
        reads later.

        THE CUT ARM, AND THE TWO CALLS THAT ARE ONE HERE
        ================================================
        `:2914-2924` is `snapshot(); setColor(bg); fill(); if non-rect { getMask();
        reset(getMask()) }`. The snapshot exists so `reset(mask)` can put the unmasked
        pixels back, which means the pair *is* a masked fill — and `image_processor.fill`
        takes a mask, so PyFiji writes it as one. The snapshot is still taken, because on a
        16- or 32-bit plane `snapshot()` **fixes the display range** as a side effect
        (`image_processor.snapshot`'s own finding) and dropping it would make a cut on an
        autoscaled 16-bit image report a different range from ij1's.

        `setColor(Toolbar.getForegroundColor())` at `:2921` — note the brace, it is outside
        the non-rectangle `if` and inside the `cut` one — sets the processor's *drawing*
        colour back after the fill. NOT TRANSCRIBED: a frozen `Plane` has no `fgColor`
        field, so the value that line would store has no home and no reader
        (`image_processor.color_value` returns it to the one call site instead). It moves no
        pixel; it is here so the line is not read as skipped.

        THE STATUS LINE IS ARITHMETIC AND IS TRANSCRIBED
        ===============================================
        `:2925-2933`'s `k` is `w*h*bytesPerPixel/1024` in **Java integer division**, and
        `bytesPerPixel` is 1/2/4 by type with `COLOR_256` falling through to 1 — so a
        16x16 8-bit crop reports `Copy: 0k`. Kept because it is the only thing either row
        writes to the status bar and `IJ.statuses` is asserted.

        NOT TRANSCRIBED: `Recorder.recordCall` (`Clipboard.java:59-64`) — PyFiji has no
        macro recorder, and `ij1/macro.py` is the options table rather than an interpreter.
        """
        from pyfiji.ij1 import image_processor, macro, toolbar, undo
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.plugin_filter_runner import mask_of
        from pyfiji.ij1.roi import RECTANGLE

        global clipboard

        roi = self.roi                                         # :2898
        if roi is not None and not roi.is_area():              # :2899-2900
            roi = None
        if cut and roi is None and not IJ.is_macro():          # :2901-2904
            IJ.error("Edit>Cut", "This command requires an area selection")
            return
        batch_mode = macro.is_batch_mode()                     # :2905
        msg = "Cut" if cut else "Copy"                         # :2906
        if not batch_mode:                                     # :2907
            IJ.show_status(msg + "ing...")
        ip = self.processor()                                  # :2908
        rect = None if roi is None else roi.bounds_rect()
        ip2 = image_processor.crop(ip, rect)                   # :2910
        clipboard = ImagePlus.from_array(                      # :2911
            "Clipboard", ip2.pixels, image_type=ip2.image_type,
            luts=None if ip2.palette is None else [Lut(ip2.palette)])
        if ip2.dmin is not None and ip2.dmax is not None:
            # `createProcessor` carried the range (`image_processor.crop`'s own note), and
            # the clipboard is built from that processor, so it carries it too.
            clipboard.set_display_range(ip2.dmin, ip2.dmax)
        if roi is not None:                                    # :2912-2913
            clipboard.roi = roi.clone()
        if cut:
            snapped, _ = image_processor.snapshot(ip)          # :2915
            value = image_processor.color_value(               # :2916
                snapped, toolbar.BACKGROUND_COLOR)
            mask = mask_of(self) if roi is not None and roi.type != RECTANGLE else None
            filled = image_processor.fill(snapped, rect, value, mask)   # :2917-2920
            self.plane()[...] = filled.pixels
            # `:2921`'s `setColor(Toolbar.getForegroundColor())` — see the docstring.
            undo.Undo.setup(undo.FILTER, self)                 # :2922
            self.repaint_window()                              # :2923, updateAndDraw
        bytes_per_pixel = 1                                    # :2925
        if clipboard.image_type == GRAY16:                     # :2927
            bytes_per_pixel = 2
        elif clipboard.image_type in (GRAY32, COLOR_RGB):      # :2928
            bytes_per_pixel = 4
        if not batch_mode:                                     # :2930-2933
            k = (clipboard.width * clipboard.height * bytes_per_pixel) // 1024
            IJ.show_status(f"{msg}: {k}k")

    def paste(self):
        """ImagePlus.paste(), ImagePlus.java:2939-2992 — **two arms, and the reference took
        the first one.**

            if (IJ.isMacro()) { ... ip.copyBits(clipboard.getProcessor(), ..., pasteMode); }
            else if (roi!=null) { roi.startPaste(clipboard); Undo.setup(Undo.PASTE, this); }

        `:2970`'s fork is the whole shape of this method, and which arm a reader thinks ran
        decides what they believe the row's cell measured. `tools/command_effects.js` drives
        every row through `IJ.run`, which sets `macroRunning` (`IJ.java:324-327`), so
        `command-effects.tsv:95` is the **macro** arm — and the cell says so itself rather
        than only by inference: its `pre` carries `undo=FILTER` on both specimens and its
        `after` is `-`, where the clicked arm's `Undo.setup(Undo.PASTE, this)` at `:2989`
        would have moved that term to `undo=PASTE`. An empty `after` is normally no evidence
        at all (`command-effects.md:441-442`, *"`after=-` is never a passing grade"*); here
        one absent **key** is a positive reading, because the other arm writes it
        unconditionally.

        WHY THE CELL IS EMPTY, WHICH IS A PROPERTY OF THE HARNESS AND NOT OF THE ROW
        ===========================================================================
        `reset()` fills the clipboard with `imp.copy(false)` of the very selection it then
        leaves on the image (`command_effects.js:2232`, after `setRoi(32,32,16,16)` at
        `:2210`). So `cr` and `r` are the same 16x16 rectangle, `:2956`'s
        `cr.width!=r.width || cr.height!=r.height` is false, no new selection is created,
        and `:2979` blits the identical bytes back to the rectangle they came from with
        `pasteMode` still `Blitter.COPY` (`Roi.java:171`). Nothing moves — an *identity arm*,
        which is how `docs/wayfinder/empty-cells.tsv:14` files it, and that row's `discharge`
        column is the decomposition this method is graded by: a clipboard differing in
        **content** moves the pixels, one differing in **size** takes `:2956`'s true arm and
        moves the selection, and the clicked arm is the residue the cell cannot reach.

        `:2942-2943`'s `cType`/`iType` are **dead locals** — assigned from `getType()` on both
        images and read by nothing in the fifty lines below them. Named here rather than
        written, which is `blitter._region`'s ruling for `xSrcBase`/`ySrcBase`: four copies of
        one unread local are a thing a reader of the Java should be told about once.

        THE SIZE TEST AT :2956 COMPARES SIZES AND NOT PLACES
        ===================================================
        `cr.width!=r.width || cr.height!=r.height` — so a selection **moved** since the copy,
        but the same shape, pastes into where it is *now*, and the centring arm does not fire.
        That is the difference between this method and the one a reader expects, and it is
        what makes the reference's cell empty rather than merely unchanged: the harness never
        moves the selection between the copy and the paste, so the two readings agree there
        and disagree everywhere else.

        The centring arm itself reads the **canvas**, not the image: `srcRect` is the visible
        part at the current zoom (`:2959`), so where an off-screen paste lands depends on
        where the user had scrolled to. With no window — every headless drive, and both of
        `Benchmark`'s calls — `ic` is null and `srcRect` is the whole image, which is the only
        arm this port can produce and the one both specimens take.

        `xoffset`/`yoffset` (`:2977-2978`) are non-zero only for a clipboard whose stored
        selection has a **negative** origin. `ImagePlus.copy` clones the source roi whole
        (`:2913`) and a `Roi` is not clipped by being assigned to an image — only
        `ImageProcessor.setRoi` intersects (`image_processor.set_roi`) — so the pair is
        reachable and is asserted by construction in `tests/test_clipboard.py` rather than
        argued to be dead.

        THE NON-RECTANGULAR PATH IS A SNAPSHOT AND A MASKED RESTORE
        ==========================================================
        `:2975` and `:2980-2985` are `snapshot(); copyBits(...); setMask(m); setRoi(bounds);
        reset(getMask())` — blit the whole bounding box, then put back every pixel whose mask
        entry is zero. PyFiji has all three halves already and none of them on a `Plane`:
        `image_processor.snapshot` returns the pixels beside the range side effect,
        `image_processor.set_roi`/`set_roi_mask` are `setRoi(int,int,int,int)`'s two halves,
        and `plugin_filter_runner._reset_outside_mask` is `reset(ImageProcessor)`. So this
        arm is assembled from four calls where ij1 writes five statements, and the ordering
        is ij1's: the mask is set **before** the rectangle, so a selection hanging off an
        edge keeps the part of its mask that is still on the image.

        **`roi.getMask()` is `plugin_filter_runner.mask_of`, which refuses the polygon
        family.** A rectangle has no mask in ij1 either and an oval is built; a polygon,
        freehand, traced or composite selection raises by `PolygonRoi.getMask()`'s name. That
        refusal is reached through this method for the first time, and it is the right one —
        what is missing is the rasteriser's arm, not anything about pasting. It is asked for
        **before** the blit where ij1 asks at `:2981`, which is this method's one divergence
        and is argued at the line: the call is pure in ij1 and raising in this port, so
        keeping ij1's order would leave a refusing row with the bounding box already
        written.

        `ip.snapshot()` on a 16- or 32-bit plane **fixes the display range** as a side effect
        (`image_processor.snapshot`), and ADR 0007 keeps the range on the image, so the arm
        carries it back with `set_display_range` — `image_calculator._apply_range`'s reason,
        applied to a method that takes no `resetMinAndMax`. `copy_bits`' own return carries
        the range `ShortProcessor.setPixels(1, fp)` stores on the `MULTIPLY`/`DIVIDE`-from-32-bit
        path, which `Edit > Paste Control...` can select and `Image > Calculator...` cannot.

        `setRoi` IS STILL AN ASSIGNMENT HERE, AND THE REASON HAS CHANGED
        ================================================================
        `:2965` and `:2967` are `setRoi(Roi)` and `setRoi(int,int,int,int)`. This section
        used to say *"PyFiji has neither method"*, which was true until
        [#612](https://github.com/aseeber/PyFiji/issues/612) built both — `set_roi` and
        `set_roi_rect`, because `IJ.makeRectangle` needed them — and the sentence named its
        own expiry: *"the day `ImagePlus.setRoi` is transcribed, these are two of its call
        sites."* They are, and they stay assignments, which is a **declared debt** rather
        than an oversight.

        **Switching them would change what this row does**, which is #613's rule
        (`composite_converter:38` switched because its argument was provably null;
        `hyper_stack_converter:234` did not because the image had a window). `set_roi`
        calls `draw()` and fires `RoiListener.CREATED`; both are observable here —
        `tests/test_paste_controller.py` counts repaints through `imp.repaint_listener`,
        and ij1 would repaint **twice** where this repaints once at `:2986`. So the pair of
        observables the old sentence named as missing is now measurable, and measuring it
        is `Edit ▸ Paste`'s ticket and not this one.

        The third of `setRoi`'s observables is still unreachable from here either way: the
        `bounds.width==0 && bounds.height==0` arm at `:2073-2076`, which no clipboard can
        reach because a crop is at least 1x1.

        **THE CLICKED ARM IS BUILT AS OF
        [#642](https://github.com/aseeber/PyFiji/issues/642), AND HALF OF IT IS.** `:2988`'s
        `roi.startPaste(clipboard)` and `:2989`'s `Undo.setup(Undo.PASTE, this)` are both
        here; `Roi.start_paste` then refuses an image that has a **window**, because showing
        a floating paste is `ImageCanvas.paint:221`'s `roi.updatePaste()` on every repaint
        and this port's canvas does not do it. So the arm a click on a *shown* image takes
        still raises, by the canvas's name and one statement deeper, and the arm a
        windowless image takes — `Benchmark.java:42`'s `IJ.createImage`, and every headless
        drive — runs. The sentence this paragraph replaced said *"the canvas behaviour
        between the two is what is missing, not the three methods"*, which was right about
        the canvas and wrong about the three methods: `startPaste`, `updatePaste` and
        `endPaste` were missing too, and the pixel arithmetic in them is the whole of what a
        windowless paste is.

        NOT TRANSCRIBED: `paste(int,int)` and `paste(int,int,String)` (`:2996-3025`), the two
        overloads that take a location — no row and no transcribed statement calls either.
        """
        from pyfiji.ij1 import image_processor, roi as roi_module, undo as undo_module
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.plugin_filter_runner import _reset_outside_mask, mask_of
        from pyfiji.ij1.undo import Undo

        if clipboard is None:                                  # :2940-2941
            return
        # `:2942-2943` — `cType`/`iType`. Dead locals; see the docstring.
        w = clipboard.width                                    # :2944
        h = clipboard.height                                   # :2945
        c_roi = clipboard.roi                                  # :2946
        r = None                                               # :2947
        cr = None                                              # :2948
        roi = self.roi                                         # :2949
        if roi is not None:                                    # :2950-2951
            r = roi.bounds_rect()
        if c_roi is not None:                                  # :2952-2953
            cr = c_roi.bounds_rect()
        if cr is None:                                         # :2954-2955
            cr = (0, 0, w, h)
        if r is None or cr[2] != r[2] or cr[3] != r[3]:        # :2956
            # `:2958` is `ImageCanvas ic = win!=null?ic = win.getCanvas():null` — an
            # assignment to `ic` *inside* the conditional that initialises `ic`, which Java
            # allows and which is a typo rather than a trick: the inner assignment is
            # redundant with the outer one. Written here as the plain conditional it means.
            # `self.get_canvas()` is the same two reads and is not used, because ij1 spells
            # the window test at this line rather than calling its own accessor.
            ic = self.win.get_canvas() if self.win is not None else None      # :2958
            src_rect = (ic.get_src_rect() if ic is not None                   # :2959
                        else (0, 0, self.width, self.height))
            x_center = (self.width // 2 if w >= self.width                    # :2960
                        else src_rect[0] + src_rect[2] // 2)
            y_center = (self.height // 2 if h >= self.height                  # :2961
                        else src_rect[1] + src_rect[3] // 2)
            if c_roi is not None and c_roi.type != roi_module.RECTANGLE:      # :2962
                # `:2963`'s `cRoi.setImage(this)` has no counterpart here (ADR 0007 §6):
                # PyFiji's `Roi` carries no back-reference to an image (`ij1/roi.py`'s field
                # list), which is the same absence `Roi.set_location`'s docstring records
                # from the other side. ij1 sets it so the *float* `setLocation` can clip
                # against the image; the integer one below does not read it.
                c_roi.set_location(x_center - w // 2, y_center - h // 2)      # :2964
                self.roi = c_roi                                             # :2965, setRoi
            else:
                self.roi = roi_module.Roi(x_center - w // 2,                 # :2967
                                          y_center - h // 2, w, h)
            roi = self.roi                                     # :2968
        if IJ.is_macro():                                      # :2970
            paste_mode = roi_module.get_current_paste_mode()   # :2972
            non_rect = roi.type != roi_module.RECTANGLE        # :2973
            # `:2981`'s `roi.getMask()`, **asked here rather than there**, and the move is
            # the one divergence in this method. ij1 asks after the blit; the call is pure —
            # `OvalRoi.getMask` rasterises from the roi's own width and height and ij1
            # caches the answer — so the order is unobservable there and decisive here,
            # because PyFiji's `mask_of` *raises* for the polygon family. Asking after
            # `copyBits` would leave a refusing row with the whole bounding box already
            # written into the image and nothing to put back.
            mask = mask_of(self) if non_rect else None
            ip = self.processor()                              # :2974
            snapshot_pixels = None
            if non_rect:                                       # :2975
                ip, snapshot_pixels = image_processor.snapshot(ip)
            r = roi.bounds_rect()                              # :2976
            x_offset = -cr[0] if cr[0] < 0 else 0              # :2977
            y_offset = -cr[1] if cr[1] < 0 else 0              # :2978
            out = image_processor.copy_bits(ip, clipboard.processor(),       # :2979
                                            r[0] + x_offset, r[1] + y_offset,
                                            paste_mode)
            if non_rect:                                       # :2980
                # `:2981` is above, with the comment that says why.
                # `:2982-2983`, in ij1's order: the mask is installed first and the
                # rectangle's intersection then clips or drops it.
                rect = image_processor.set_roi(out, r)
                mask = image_processor.set_roi_mask(out, r, mask)
                if mask is not None:                           # `reset(null)` returns
                    out = _reset_outside_mask(out, snapshot_pixels, rect, mask)   # :2984
            self.plane()[...] = out.pixels
            if out.dmin is not None and out.dmax is not None:
                # ADR 0007: ij1's `ip` *is* the range's home and this one is the image's
                # own processor, so a range fixed inside `copyBits` or `snapshot` is an
                # effect on the image. `image_calculator._apply_range` is the precedent.
                #
                # **`_store_range` and NOT `set_display_range`, which
                # [#554](https://github.com/aseeber/PyFiji/issues/554) found with the
                # committed cell.** What fixes the range here is `ShortProcessor.snapshot`'s
                # `snapshotMin=(int)getMin()` (`:190-198`) reaching `findMinAndMax` — a
                # method that assigns `min`/`max` and `minMaxSet` and **does not touch the
                # threshold**. `setMinAndMax` is a different method that ends in
                # `resetThreshold()`, and `set_display_range` is that one. Routing a found
                # range through it clears a threshold ij1 keeps: `command-effects.tsv:95`
                # is `Edit ▸ Paste`, its cell is the empty one, and the 16-bit specimen
                # carries `thr=61259-62009` all the way through — which is exactly the
                # assertion that caught it when #554 gave `set_display_range` the
                # `resetThreshold` it had been missing since #29.
                self._store_range(out.dmin, out.dmax)
            self.update_and_draw()                             # :2986
        elif roi is not None:                                  # :2987
            # `:2988-2989`, built at [#642](https://github.com/aseeber/PyFiji/issues/642).
            # `start_paste` refuses an image that has a window, by the canvas's name; the
            # windowless arm — every headless drive and both of `Benchmark`'s calls — is the
            # whole of ij1's two statements. See the docstring and `Roi.start_paste`.
            roi.start_paste(clipboard, self)                   # :2988
            Undo.setup(undo_module.PASTE, self)                # :2989
        self.changes = True                                    # :2991

    def copy_to_system(self):
        """ImagePlus.copyToSystem, ImagePlus.java:3039-3041 — one line into the plugin.

        `Clipboard.copyToSystem(this)` (`:3040`), which is `clipboard.copy_to_system(imp)`
        here. Kept as a method because it is `Edit > Copy to System`'s recorded script call
        and because the one-line delegation is the whole of ij1's.
        """
        from pyfiji.ij1 import clipboard as clipboard_plugin

        clipboard_plugin.copy_to_system(self)                  # :3040

    # -- replacing the pixels ----------------------------------------------
    def set_image(self, imp):
        """ImagePlus.setImage(ImagePlus), ImagePlus.java:701-742 — ij1's *"Replaces this
        image with the specified ImagePlus."*

        **The wholesale replacement `commands.NOT_TRANSCRIBED['revert']` named for four
        tickets**, and `ij.io.FileOpener.revertToSaved:346` is its only caller inside ij1
        that a menu row reaches. Fourteen things move: the stack, the dimensions, the
        composite flag and its LUTs, the palette, the title, the calibration, the overlay,
        both property maps, the `FileInfo` and the hyperstack flag.

        Three of them are not obvious from the method's name:

        * **the properties are read first and written last** (`:705-707`, `:733`,
          `:740-741`). `newProperties` is a *clone* taken before anything moves, because
          `setStack` can reach code that writes into the live map; the two writes at the end
          then refill both of ij1's maps — `properties` (the `Hashtable` `Info` lives in)
          and `imageProperties` (the string map a TIFF's `prop` block comes out of);
        * **`setProperty("Info", imp.getProperty("Info"))` at `:740` allocates the map even
          when the value is null** (`setProperty:1665-1668` tests for null *after* the
          allocation), so an image reverted to a file with no `Info` ends with a non-null
          **empty** `properties` where it had null before. That is exactly what
          `docs/wayfinder/command-effects.tsv:87` records as `img.prop=none>0:e3b0c442` —
          zero keys and the digest of the empty string, which a null map prints as `none`;
        * **a source that is on screen is duplicated first** (`:708-709`), so reverting from
          an image somebody has open copies rather than aliases. `IJ.openImage` returns an
          unshown image, so the revert path never takes that arm.

        `PlotWindow` (`:734-738`) is not transcribed: `ij.gui.Plot` is a declared mechanism
        and no window here is a plot window.
        """
        properties = imp.get_properties()                          # :705
        if properties is not None:                                 # :706
            properties = dict(properties)                          # :707
        if imp.get_window() is not None:                           # :708
            imp = imp.duplicate()                                  # :709
        planes = imp.planes                                        # :710
        if imp.is_hyperstack():                                    # :711
            self.open_as_hyperstack = True                         # :712
        luts = None                                                # :713
        if imp.composite and self.composite:                       # :714
            if imp.display_mode != self.display_mode:              # :715
                self.display_mode = imp.display_mode               # :716
            luts = list(imp.luts)                                  # :717
        # `imp.getProcessor().getLut()` (`:719`) — the **front processor's** palette, which
        # `color_model` is and `luts[c]` is not; that getter's docstring is the whole of
        # why the two are separate stores here.
        lut = None if imp.composite else imp.color_model           # :719
        self.set_stack(None, planes.reshaped(imp.n_frames, imp.n_slices,
                                             imp.n_channels), imp.image_type)   # :720
        self.composite = imp.composite                             # :721
        if luts is not None:                                       # :722
            self.luts = luts                                       # :723
            self.display_mode = imp.display_mode                   # :724
            self.update_and_draw()                                 # :725
        elif lut is not None:                                      # :726
            # ij1 sets the processor's LUT alone here; ADR 0007 keeps one palette per
            # channel in `luts` and the front processor's in `_color_model`, and `set_stack`
            # above rebuilt the first from the new plane count — so both are assigned, which
            # is what `new ImageStack(w, h, cm)` plus `ip.setLut(cm)` does on ij1's side.
            self.luts = [Lut(each.palette) for each in imp.luts]
            self.color_model = lut                                 # :727
            self.update_and_draw()                                 # :728
        self.set_title(imp.title)                                  # :730
        self.set_calibration(imp.calibration)                      # :731
        self.set_overlay(imp.overlay)                              # :732
        self._properties = properties                              # :733
        self.file_info = imp.original_file_info()                  # :739
        self.set_property("Info", imp.get_property("Info"))        # :740
        self.set_properties(imp.properties_as_array())             # :741

    def revert(self):
        """ImagePlus.revert, ImagePlus.java:2293-2331 — ij1's *"Implements the File/Revert
        command."*

        `ij.plugin.Commands.revert:50-56` is the only caller and `Menus.java:134` is the row,
        so this method **is** `File ▸ Revert`. What it does, in order: the virtual-stack
        shortcut, four guards, save the ROI, trim the processor, `new
        FileOpener(fi).revertToSaved(this)`, three repairs, put the ROI back, and clear
        `changes`.

        **The ROI survives and the overlay does not**, which is the shape of
        `docs/wayfinder/command-effects.tsv:87`: `img.roi` is absent from the diff because
        `:2311-2314` clones it and `:2326` puts it back, while `img.ovl` goes to `none`
        because `setImage` replaced it with the file's. The threshold goes the same way as
        the overlay, through `set_stack`'s unconditional `reset_threshold`.

        **A virtual stack is reverted by re-reading the current slice** (`:2295-2300`) and
        nothing else — it sets `currentSlice = 0` so that `setSlice` cannot take its
        already-there early return, which is the one line that makes the shortcut work.

        **The prompt at `:2307-2310` cannot fire here**, and on four counts rather than one:
        `ij!=null` is false for the reason `ij1/commands.py` gives about `IJ.getInstance()`,
        `IJ.isMacro()` is true on every row the effect reference drives, and `changes` and
        `Interpreter.isBatchMode()` are the two a caller could change. The first conjunct is
        the one that holds unconditionally in this port, so the dialog is unreachable rather
        than suppressed.

        Three lines after the revert are named and not spelt:

        * `:2318-2319`, `Prefs.useInvertingLut` and `invertLookupTable()`. The **same two
          lines** as `ImagePlus.show:504-505`, declared there for the same reason: the bit
          is clear on the team's install (`prefs.USE_INVERTING_LUT_BIT`) so the condition
          cannot currently be true, and `invertLookupTable` (`:539-552`) inverts the palette
          *and* every slice's pixels.
        * `:2325`, `ContrastAdjuster.update()` — a static whose body is
          `if (instance!=null) instance.doUpdate()`, and this port opens no B&C window.
        `:2330`, `notifyListeners(UPDATED)`, is built as of
        [#538](https://github.com/aseeber/PyFiji/issues/538) and is the **unguarded** one of
        the four `UPDATED` sites this port reaches: `:301`, `:330` and `:1211` each test
        `listeners.size()>0` first and this does not, so a revert walks an empty registry
        where an `updateAndDraw` does not. The asymmetry is ij1's and is the clearest
        statement in the four files of what ij1 thinks an emitter costs — it guards the two
        calls a filter makes per slice and leaves alone the one a user makes once.
        """
        import copy

        from pyfiji.ij1.file_info import UNKNOWN
        from pyfiji.ij1.file_opener import FileOpener
        from pyfiji.ij1.ij import IJ

        if self.stack_size() > 1 and isinstance(self.planes, FilePlanes):   # :2295
            this_slice = self._current_slice                       # :2296
            self._current_slice = 0                                # :2297
            self.set_slice(this_slice)                             # :2298
            return                                                 # :2299
        fi = self.original_file_info()                             # :2301
        is_file_info = fi is not None and fi.file_format != UNKNOWN   # :2302
        if not is_file_info and self.url is None:                  # :2303
            return                                                 # :2304
        if fi.directory is None and self.url is None:              # :2305
            return                                                 # :2306
        # `:2307-2310` — the *Revert?* prompt, unreachable; see the docstring.
        save_roi = None                                            # :2311
        if self.roi is not None:                                   # :2312
            # `:2313`, built at [#642](https://github.com/aseeber/PyFiji/issues/642) with
            # the floating paste itself. The order is ij1's and it is load-bearing here in
            # a way `save_roi`'s is not: `:2314` **clones** the selection, and a clone made
            # before `endPaste` would carry the clipboard into the copy that outlives the
            # revert. `Roi.clone` clears `listeners_notified` and nothing else (`:850`), so
            # ending the paste first is what keeps `saveRoi` from being a second live
            # handle on it.
            self.roi.end_paste(self)                               # :2313
            save_roi = copy.copy(self.roi)                         # :2314
        self.trim_processor()                                      # :2316
        FileOpener(fi).revert_to_saved(self)                       # :2317
        # `:2318-2319`, `Prefs.useInvertingLut` and `invertLookupTable()` — see the docstring
        # and `show`'s own treatment of the same two lines.
        if self.get_property("FHT") is not None:                   # :2320
            self._properties.pop("FHT", None)                      # :2321
            if self.title.startswith(FFT_TITLE_PREFIX):            # :2322
                self.set_title(self.title[len(FFT_TITLE_PREFIX):])   # :2323
        if save_roi is not None:                                   # :2326
            self.roi = save_roi
        self.repaint_window()                                      # :2327
        IJ.show_status("")                                         # :2328
        self.changes = False                                       # :2329
        self.notify_listeners(UPDATED)                             # :2330

    def set_processor(self, title, arr, image_type=None):
        """ImagePlus.setProcessor, ImagePlus.java:754-771 + setProcessor2 :773-815.

        The single-image path: replace the plane and take the type from it. ij1
        derives the type from the processor's Java *class* (`:793-801`), which is
        the one thing that cannot be transcribed directly — PyFiji has no
        processor object — so the caller passes it, defaulting to what the dtype
        implies. `uint8` is ambiguous between GRAY8 and COLOR_256, which is why
        the parameter exists at all.

        Observable behaviour reproduced: `title=None` leaves the title unchanged
        (`:774`), a single-image call resets the current slice to 1 (`:767-768`),
        and the ROI is dropped only when the dimensions change (`:792`).

        **`notifyListeners(UPDATED)` at `:778-779` is built as of
        [#538](https://github.com/aseeber/PyFiji/issues/538)**, and it is the one of the
        nine `ImagePlus` firing sites that **no docstring here had named** — the other eight
        were each written down as absent when their method was transcribed, and this one was
        passed over in silence, which is `tools/silent_arms.py`'s subject reached from the
        side it cannot see: there was no sentence to go stale. It is guarded by
        `getWindow()!=null` and not by `listeners.size()>0`, so it is the *only* `UPDATED`
        site of the three reachable here that pays for an empty registry, and it is also the
        earliest: it fires with `this.ip` replaced and the stack, the type and the dimensions
        still those of the outgoing image.
        """
        arr = np.asarray(arr)
        if arr.ndim != 2:
            raise ValueError(f"expected a 2-D plane, got {arr.ndim} dimensions")
        dimensions_changed = (arr.shape != (self.height, self.width))
        if title is not None:
            self.title = title
        if image_type is None:
            image_type = type_for_dtype(arr.dtype)
        # `:778`'s test is `getWindow()!=null` and is read off `win` here, which `show`
        # assigns and `is_visible` already reads — not off `repaint_listener`, which is
        # `draw()`'s seam and which `update_and_draw`'s docstring maps `:328`'s `win!=null`
        # onto. The two agree on every image this port makes; they are two spellings because
        # ij1 writes two, and a statement is partly *which* call it makes.
        if self.win is not None:                             # :778
            self.notify_listeners(UPDATED)                   # :779
        self.planes = ArrayPlanes(arr)
        self._stack = None                  # :52's field, assigned by :765
        self._set_type(image_type)
        if dimensions_changed:
            self.roi = None
        self._position = [1, 1, 1]
        self._current_slice = 1

    def set_stack(self, title, planes, image_type=None):
        """ImagePlus.setStack, ImagePlus.java:824-852.

        The stack path, which is what `StackConverter` calls. The current slice is
        **preserved** unless it would fall off the end of the new stack
        (`:843-845`), which is how a conversion leaves the user looking at the
        slice they were on.

        **And a composite whose bit depth changed has its channel ranges rebuilt**
        (`:861-869`):

            if (bitDepth1!=0 && bitDepth1!=getBitDepth()) compositeChanges = true;
            if (compositeChanges && (this instanceof CompositeImage)) {
                this.compositeImage = getStackSize()!=getNSlices();
                ((CompositeImage)this).completeReset();
                if (bitDepth1!=0 && bitDepth1!=getBitDepth())
                    ((CompositeImage)this).resetDisplayRanges();
            }

        which is every 32-bit conversion of a composite. `completeReset` clears ij1's
        per-channel processor cache and its LUT array — PyFiji has neither, ADR 0007's plane
        source being the cache — so what is left is `resetDisplayRanges`, and that one is
        observable: `StackConverter.convertToGray32:219` may put the *old* LUTs straight back
        over it, so a composite's post-conversion range depends on which of the two ran last.
        `docs/wayfinder/convert32-reference.tsv`'s `cmp8` and `cmp8cal` rows are the pair that
        separates them.

        **THE THREE THINGS `setProcessor2` DOES THAT THIS USED TO DROP** ([#353]).
        `setStack` ends at `setProcessor2(title, newIP, newStack)` (`:852`), and the
        processor it hands over is `newStack.getProcessor(currentSlice)` (`:846`) — a
        processor `ImageStack.getProcessor` has just built, carrying a colour model and a
        display range and nothing else (`ImageStack.java:307-335`). So:

        * **the ROI goes when the slices are a different size** (`:792`, the same line
          `set_processor` above already transcribes);
        * **the threshold goes unconditionally**, because in ij1 it is a field of the
          processor that was replaced and a freshly built one has none. ADR 0007 keeps it
          on the image here, so what is a consequence of the swap there has to be an
          assignment here — `reset_threshold`, and it is the only one of the three that
          fires whether or not anything about the shape changed;
        * **the window re-packs** (`:879-880`), which is `update_image` on whichever of
          the three implementations of #295's window protocol is installed.

        All three are `Image ▸ Transform ▸ Bin...`'s recorded cell, and it is the row that
        found them: `command-effects.tsv:224` moves `img.roi`, `img.thr` and `img.win` and
        nothing else besides the dimensions and the pixels, on both specimens.

        **`sliderChange` (`:835-842`) is a named absence**, and so is the window
        *replacement* at `:867-878`. The first asks the window how many scrollbars it has
        and takes this same branch when a stack crosses the one-slice boundary in either
        direction; the second swaps a plain window for a `StackWindow` when a single image
        becomes a stack. ~~*"which is a constructor `ij1/` has no toolkit to call"*~~ — it
        has one as of [#580](https://github.com/aseeber/PyFiji/issues/580): `new_window`
        above is `new StackWindow(imp)` and `ui/image_window.ImageWindow
        .replace_previous_window` is the arm it would take. So what keeps `:867-878` out is
        no longer a missing seam but a missing **oracle**: neither arm is reachable from a
        row that keeps the slice count on both sides of one, so nothing in
        `command-effects.tsv` grades it, and an unreachable arm built to no measurement is
        the shape `ij1/file_opener.py`'s rule turns away. A bin with a z-factor equal to the
        stack's depth is the shortest route to the first.
        """
        if not isinstance(planes, PlaneSource):
            planes = ArrayPlanes(planes)
        if planes.shape[0] * planes.shape[1] * planes.shape[2] == 0:
            raise ValueError("Stack is empty")
        # `:847`, and **before** the assignment, because it compares the incoming slices
        # against the sizes this image still holds.
        dimensions_changed = (self.width > 0 and self.height > 0
                              and (planes.shape[4] != self.width
                                   or planes.shape[3] != self.height))
        if title is not None:
            self.title = title
        if image_type is None:
            image_type = type_for_dtype(planes.dtype)
        bit_depth1 = self.bit_depth()       # :825
        c, z, t = self.position
        self.planes = planes
        self._stack = None                  # :52's field, assigned by :838
        self._set_type(image_type)
        if dimensions_changed:
            self.roi = None                 # :792
        self.reset_threshold()              # :846, ImageStack.java:307-335
        self.set_position(c, z, t)          # clamps, so an overrun lands on the last
        if self.composite and bit_depth1 != 0 and bit_depth1 != self.bit_depth():
            # :864-868 — and **both** calls are observable. `completeReset` nulls the LUT
            # array, which the next read rebuilds from the *default* channel colours, so a
            # composite that is not handed its old LUTs back comes out red/green whatever it
            # went in as. See `composite_image.complete_reset`.
            from pyfiji.ij1 import composite_image
            composite_image.complete_reset(self)
            composite_image.reset_display_ranges(self)
        if self.win is not None and dimensions_changed:      # :862, :879-880
            self.win.update_image(self)

    def set_type_to_color256(self):
        """ImagePlus.setTypeToColor256, ImagePlus.java:1422-1430.

            if (imageType==ImagePlus.GRAY8) {
                ImageProcessor ip2 = getProcessor();
                if (ip2!=null && !ip2.isThreshold() && ip2.isColorLut() && !ip2.isPseudoColorLut()) {
                    imageType = COLOR_256;
                    typeSet = true;
                }
            }

        **The only way an image becomes `COLOR_256` after construction**, and the four-term
        guard is why `ImageConverter.convertRGBtoIndexedColor` can leave a quantised image at
        `GRAY8`: a median cut that happened to produce a grey palette, or one applied to an
        image carrying a threshold, does not get the type. `setProcessor2:794-795` answers
        `GRAY8` for every `ByteProcessor` whatever its palette, so without this call the
        distinction would not exist at all — `png_writer`'s header has the same collapse
        read from the other side, where `Duplicator` *declines* to make this call and a
        duplicate of a `COLOR_256` image comes back `GRAY8`.

        `ip2!=null` is ij1's "no processor yet" guard, which an `ImagePlus` here never has.
        Built by [#606](https://github.com/aseeber/PyFiji/issues/606), whose
        `GifWriter.java:91` reaches it once per slice.
        """
        if self.image_type == GRAY8:                             # :1423
            if (not self.is_threshold() and self.is_color_lut()   # :1425
                    and not self.is_pseudo_color_lut()):
                self.image_type = COLOR_256                       # :1426

    def _set_type(self, image_type):
        """ImagePlus.setType, ImagePlus.java:1409-1420 — the type, the calibration, the LUTs.

            int previousType = imageType;
            imageType = type;
            if (imageType!=previousType) {
                if (win!=null) Menus.updateMenus();
                getLocalCalibration().setImage(this);
            }
            typeSet = true;

        **The `setImage` call is conditional and #92 is what made that matter.**
        `Calibration.setImage` disables the density calibration for a 32-bit or RGB image
        (`Calibration.java:290-294`), and it runs **only when the type actually changed** —
        so replacing a 16-bit image's pixels with another `ShortProcessor` leaves a
        calibration alone where converting it to 32-bit clears it. Both measured, in
        `docs/wayfinder/convert32-reference.tsv`'s `live` group.

        The consequence reaches further than the field: `ImageConverter.convertToGray32`
        holds the calibration in a local taken *before* the conversion, and
        `imp.getCalibration()` returns the **live object** rather than a copy — so that
        local's `calibrated()` answers true before `setProcessor` and false after, with no
        assignment anywhere. `StackConverter.convertToGray32` reads it on both sides of the
        line and gets both answers (`:197` and `:220`), and `IJ.setMinAndMax`'s
        `getRawValue` at the end of the conversion is the identity because of it.

        This used to assign `calibration.bit_depth` directly, which got the field right and
        the function wrong.

        A type change can change the channel count (a conversion never does, but
        `RGB Stack` does), so the LUT list is resized to match rather than assumed
        to still fit. New channels get a grayscale LUT, which is
        `ImageProcessor.makeDefaultColorModel`'s ramp.
        """
        if np.dtype(self.planes.dtype) != np.dtype(DTYPE[image_type]):
            raise ValueError(
                f"image type {image_type} is {np.dtype(DTYPE[image_type])}, "
                f"but the planes are {np.dtype(self.planes.dtype)}")
        previous_type = self.image_type                      # :1412
        self.image_type = image_type                         # :1413
        if image_type != previous_type:                      # :1414
            # :1417 — `getLocalCalibration()`, so the *image's own* calibration and never
            # the global one. `Menus.updateMenus()` at `:1416` is guarded by `win!=null` and
            # is what moves the check mark in `Image ▸ Type`; `Converter.convert` calls it
            # again unconditionally at `:145`, so nothing here is owed it.
            self.get_local_calibration().set_image(self)     # :1417
        nC = self.planes.shape[2]
        while len(self.luts) < nC:
            self.luts.append(grayscale())
        del self.luts[nC:]

    # -- lock --------------------------------------------------------------
    # ImagePlus.java:62-64,186-249. **The lock is a counter owned by a thread, not
    # a flag** — which #29 could not tell, because there was only ever one thread
    # and every field below collapses to `locked` when that is true. #32 made a
    # menu command a real thread, so all three fields now do something:
    #
    #   * `_locked`         — ImagePlus.java:62, the answer `is_locked()` gives.
    #   * `_locked_count`   — :63, so the **same** thread can lock a nested call's
    #                        worth of times and the first `unlock` does not undo
    #                        the outer one.
    #   * `_locking_thread` — :64, so `is_locked_by_another_thread()` can be asked
    #                        at all; `Executer.runCommand` asks it (`:141`).
    #
    # `synchronized` on all three methods is an `RLock` here. It is not decoration:
    # two threads racing `lock()` on the same image is exactly the state the lock
    # exists to prevent, and without the mutex both can see `_locked` false.
    @property
    def locked(self):
        """ImagePlus.isLocked, :242-244."""
        return self._locked

    def lock(self):
        """ImagePlus.lock, :186-188 — the loud form, via `_lock(True)`."""
        return self._lock(True)

    def lock_silently(self):
        """ImagePlus.lockSilently, :193-195.

        Same lock, no beep and no status line. ij1 has this because a *poll* for
        the lock is not a failure a user should hear about.
        """
        return self._lock(False)

    def _lock(self, loud):
        """ImagePlus.lock(boolean), :197-222.

        Three outcomes, and the middle one is the one a flag cannot express:

          * unlocked → take it, `count = 1`, remember the thread, and **grey out
            the stack sliders** (`:216-217`). That is a visible effect of locking,
            not a bookkeeping detail; `ui/image_window.py` is what shows it.
          * locked **by this thread** → `count += 1` and return **True**. A nested
            lock succeeds, so a command that locks and calls another that locks is
            not a deadlock.
          * locked by another thread → beep, `"<title>" is locked` in the status
            bar, and return False. ij1 also waits 500 ms when a macro is running
            (`:210-211`), which PyFiji has no interpreter to be running — the one
            line of this method not transcribed, and named here rather than
            silently dropped.
        """
        with self._lock_mutex:
            if self._locked:
                if threading.current_thread() is self._locking_thread:
                    self._locked_count += 1
                    return True
                if loud:
                    from pyfiji.ij1.ij import IJ
                    IJ.beep()
                    IJ.show_status(f'"{self.title}" is locked')
                return False
            self._locked = True
            self._locked_count = 1
            self._locking_thread = threading.current_thread()
            self._set_sliders_enabled(False)
            return True

    def unlock(self):
        """ImagePlus.unlock, :228-239 — decrement, or release and re-enable.

        The guard is `currentThread()==lockingThread && lockedCount>1`, so an
        unlock from the *wrong* thread releases the lock outright rather than
        decrementing someone else's count. That is ij1's behaviour and it is what
        makes `Executer.run`'s error handler work: it unlocks the current image
        from whatever thread caught the exception (`Executer.java:77-78`).
        """
        with self._lock_mutex:
            if (threading.current_thread() is self._locking_thread
                    and self._locked_count > 1):
                self._locked_count -= 1
                return
            self._locked = False
            self._locked_count = 0
            self._locking_thread = None
            self._set_sliders_enabled(True)

    def is_locked_by_another_thread(self):
        """ImagePlus.isLockedByAnotherThread, :247-249."""
        return self._locked and threading.current_thread() is not self._locking_thread

    def _set_sliders_enabled(self, enabled):
        """`((StackWindow)win).setSlidersEnabled(...)`, :216-217 and :235-236.

        ij1 reaches into the window; PyFiji cannot, because `ij1/` imports no
        toolkit. So this is a listener the window installs, in the same shape as
        `repaint_listener`. `win instanceof StackWindow` is the `is not None`
        check: a single image has no sliders to disable, and PyFiji only sets the
        listener from a window that has one.
        """
        if self.sliders_enabled_listener is not None:
            self.sliders_enabled_listener(enabled)

    # -- animation ---------------------------------------------------------
    # `running2` is `public boolean` on **ImageWindow** (ImageWindow.java:58), read
    # there by `createSubtitle` (`:323`) and written only by
    # `StackWindow.setAnimate` (StackWindow.java:342-346). It is here instead for the
    # reason `_set_sliders_enabled` is: `Animator`'s loop condition is
    # `while (swin.getAnimate())` (Animator.java:176), so the flag has to be readable
    # from `ij1/`, which holds no window. Same relocation, same seam — and the
    # *repaint* still belongs to the window, which is what `animate_listener` is for.

    def set_animate(self, b):
        """StackWindow.setAnimate, StackWindow.java:342-346.

            if (running2!=b && animationSelector!=null)
                animationSelector.updatePlayPauseIcon();
            running2 = b;

        **The two lines are in the other order here, deliberately.** `Icon.paint`
        asks `stackWindow.getAnimate()`, so ij1's order only draws the right branch
        because `repaint()` posts to the event queue and cannot run before the
        assignment. PyFiji's listener is a plain call — the Marshal's
        `AutoConnection` delivers a same-thread emit *directly* — so repainting first
        would draw the stale branch whenever this is called on the GUI thread, which
        is every test. The flag moves first and the notification follows.

        The `animationSelector!=null` guard is the window's: a window with no
        animation selector has no icon to repaint, and installs no listener.
        """
        changed = self.animating != b
        self.animating = b                                # :345
        if changed and self.animate_listener is not None:  # :343-344
            self.animate_listener(b)

    def get_animate(self):
        """StackWindow.getAnimate, StackWindow.java:348-350."""
        return self.animating

    # -- showing -----------------------------------------------------------
    def is_visible(self):
        """ImagePlus.isVisible, ImagePlus.java:935-937 — `win!=null && win.isVisible()`.

        PyFiji tests only the first half. ~~*"because nothing closes an image window yet:
        `File ▸ Close` is not built"*~~ — it is, as of
        [#501](https://github.com/aseeber/PyFiji/issues/501), and the sentence's *conclusion*
        survives its reason: `win.isVisible()` is the second half and what makes it
        unnecessary here is that `flush()` nulls `win` (`ImagePlus.java:2503`) on the way out
        of `ImageWindow.close`, so a closed image reaches the first half's `None` rather than
        a window that would have to be asked. A window that exists is still a window on
        screen; what has changed is that a closed image no longer has one.

        The half that is genuinely missing is a *hidden* window — `setVisible(false)` with
        the field still set — and nothing in this port produces one: `ImagePlus.hide` nulls
        the field too.
        """
        return self.win is not None

    def get_window(self):
        """ImagePlus.getWindow, ImagePlus.java:930-932 — `return win;`, and no more.

        The field has been here since #39 and was read only by `is_visible` and
        `get_canvas`, both of which reach through it. `ij.plugin.WindowOrganizer` is the
        first caller that wants the window *itself*
        ([#326](https://github.com/aseeber/PyFiji/issues/326)): its `getWindow(int id)`
        (`WindowOrganizer.java:124-130`) is `WindowManager.getImage(id)` and then this,
        and the `null` it can return is the whole reason all four arms test for one.

        **Held opaquely, exactly as `show()` says.** What comes back satisfies the protocol
        `ij1/image_window.ImageWindow` and `ui/image_window.ImageWindow` both implement
        (#295) — neither is the other's approximation — so a command can move it and raise
        it without `ij1/` knowing which one it has. Nine methods at #295, twelve after
        [#326](https://github.com/aseeber/PyFiji/issues/326)'s three `java.awt` calls, and
        **thirteen** since [#501](https://github.com/aseeber/PyFiji/issues/501) added
        `close()` — the first member that is not a question about geometry, and the first
        that `ij1/` *calls* on a path a menu row takes rather than reading for a number.
        """
        return self.win

    def get_canvas(self):
        """ImagePlus.getCanvas, ImagePlus.java:948-950.

            return win!=null?win.getCanvas():flatteningCanvas;

        **`flatteningCanvas` is live, and it arrived where this docstring said it would**
        ([#526](https://github.com/aseeber/PyFiji/issues/526)). It is a field `flatten()`
        sets on the *copy* it is painting (`:3220`) and clears seventeen lines later
        (`:3237`), so it is non-null only inside `Image ▸ Overlay ▸ Flatten`. Every other
        caller still sees the `win` arm, and the one that does not is `setPointScale`
        (`:3344`) — which asks `this`, not the copy, so it reads `None` too. The field is
        therefore written, read by this line, and observed by nothing else in the port.

        **Asked of the window and never held here**, which is the whole of the
        contract `ij.plugin.Zoom` depends on: an image that has never been shown has
        no canvas, so all eight `Image ▸ Zoom` rows return silently rather than
        refusing. Holding a canvas on the `ImagePlus` would make them act on a picture
        nobody is looking at — and would make `is_visible` and this disagree.

        What comes back is an `image_canvas.ImageCanvas`: the numbers, not the widget.
        `ui/image_window.ImageWindow.get_canvas` returns the state its Qt canvas holds,
        and `image_window.ImageWindow` returns the one a test built — see
        [#295](https://github.com/aseeber/PyFiji/issues/295).
        """
        return (self.flattening_canvas if self.win is None
                else self.win.get_canvas())                    # :949

    def show(self, status_message=""):
        """ImagePlus.show, ImagePlus.java:492-537 — open a window for this image.

        The no-argument `show()` is `:486-488` and delegates here with an empty status
        message, which is why `status_message` defaults to `""` rather than to None.

        **The first thing any command needed that `ui/` owned.** Until #39 every
        window on screen was opened by the entry point, so `ui/main_window.open_image`
        was reachable from `__main__` and from tests and from nowhere else;
        `Z Project...` makes a *new* image and has to display it, and ij1 does that
        here. So the seam goes where ij1's method is, and `show_listener` is what
        `ui/` installs — the same pattern as `IJ.status_listener` and
        `repaint_listener`.

        **The window class is chosen by the stack size** (`:509-515`), which is the
        choice #38 had already put in `open_image` because that was the only place a
        window was made. It stays there: the branch needs the two Qt classes, so
        reproducing it here would mean `ij1/` naming them. What this method owns is
        *that a window is opened at all*, and the guard in front of it.

        The listener returns the window and it is kept as `self.win`, which is
        ij1's own field (`:75`) — held opaquely, never called into, and read only by
        `is_visible`. That is what makes the `:493` guard reproducible rather than a
        flag standing in for one.

        Four lines transcribed here that do nothing yet, each because the condition
        cannot currently be true rather than because it was skipped:

          * `:504-505`, `Prefs.useInvertingLut` — clear on the team's install
            (`prefs.USE_INVERTING_LUT_BIT`), and it would invert an 8-bit image's LUT
            on the way to the screen.
          * `:522-525`, the GRAY16 default-range branch. Note the condition is
            `default16bitDisplayRange!=0`, which is **not** `resetDisplayRange`'s own
            `8<=r<=16` test — a range of 3 would take this branch and then do
            nothing inside it. The preference is session-scoped and defaults to 0
            (`prefs.DEFAULT_16BIT_RANGE`), so neither fires.
          * `:526-532`, restoring a non-1 position after showing a stack. A freshly
            imported or projected image is at `1,1,1`.
          * `:533-534`, `IJ.wait(25)` for the menu bar. PyFiji's menu bar is not
            per-window.

        **The batch-mode branch (`:496-503`) is transcribed as of #94**, because it is the
        arm every headless measurement of a command's *output* goes through::

            if ((IJ.isMacro() && ij==null) || Interpreter.isBatchMode()) {
                if (isComposite()) ((CompositeImage)this).reset();
                ImagePlus imp = WindowManager.getCurrentImage();
                if (imp!=null) imp.saveRoi();
                WindowManager.setTempCurrentImage(this);
                Interpreter.addBatchModeImage(this);
                return;
            }

        `setTempCurrentImage(this)` is the whole observable: a command that ends in
        `imp2.show()` leaves its result as the current image and a caller reads it back off
        `WindowManager` — which is what `Duplicator.run(String)`'s 62 reference rows do, and
        what keeps `Prefs.useInvertingLut` at `:504` out of reach on that path.
        ~~*"Only the **second** disjunct is reachable here: `IJ.isMacro()` is `macroRunning
        || Interpreter.getInstance()!=null` and PyFiji has no interpreter, so a PyFiji
        `executer.run` sets `macroRunning` but is not headless — the two halves cannot both
        be true."*~~ — **both disjuncts are live as of
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, and the first is the one
        that matters: a macro running `newImage` with no `MainWindow` installed is
        `IJ.isMacro()` (the interpreter's static `instance`, built at #578) **and**
        headless (`show_listener is None`, which is this port's `ij==null`), so it takes
        the batch path exactly as ij1 does rather than reaching the raise below. Measured
        by `macro-reference.tsv`'s `builtin:batch_roundtrip`, where ij1 returns quietly
        and this port threw.

        Two lines inside it stay absent: `CompositeImage.reset()` (the `cip[]` cache ADR
        0007's plane source replaces) and `saveRoi` on the outgoing image (`Roi.state`, the
        same gap `set_current_image` names). ~~*"and `addBatchModeImage` (`ij1/macro.py`
        says why)"*~~ — **built by
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is `:501`, *below*
        `:500`'s `setTempCurrentImage`. The order is the whole of how a batch macro's
        images stay reachable: the temp current image is the one the next statement acts
        on and the table is what `WindowManager.getIDList` concatenates, so
        `selectWindow("ramp")` can find an image that has never had a window.

        **`notifyListeners(OPENED)` (`:535`) is built as of
        [#538](https://github.com/aseeber/PyFiji/issues/538)** and is the last statement of
        the method in ij1 too. It is **below** the batch-mode return at `:502`, which is the
        half worth keeping in mind: an image shown head-less — every image a reference drive
        or this suite makes — takes `:500`'s `setTempCurrentImage` and announces nothing, so
        `Image opened:` is a line about a *window*, not about an image existing.

        NOT transcribed: `waitTillActivated` (`:520-521`); and the overlay and ROI hand-off
        (`:516-518`), which need a canvas `ij1/` cannot reach.
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.window_manager import WindowManager

        if self.is_visible():                             # :493
            return
        self.win = None                                   # :495
        from pyfiji.ij1.ij import IJ as _IJ

        # `ij==null` is `show_listener is None`, which is the same test
        # `Interpreter.run_with_argument:289` uses for `IJ.getInstance()==null`.
        if (_IJ.is_macro() and show_listener is None) or macro.is_batch_mode():   # :496
            from pyfiji.ij1.interpreter import Interpreter

            # `:497`'s `CompositeImage.reset()` and `:498-499`'s outgoing `saveRoi` — see
            # the docstring.
            WindowManager.set_temp_current_image(self)     # :500
            Interpreter.add_batch_mode_image(self)         # :501
            return                                        # :502
        if show_listener is None:
            raise RuntimeError(
                "ImagePlus.show has no way to open a window: "
                "image_plus.show_listener is unset. Install ui/main_window "
                "(the application does) or call open_image directly (a test does).")
        from pyfiji.ij1.ij import IJ  # as `_lock` does; see its call site

        self.win = show_listener(self)                    # :509-515
        IJ.show_status(status_message)                    # :519
        self.notify_listeners(OPENED)                     # :535

    # -- the two ways an image leaves the screen ---------------------------
    def close(self):
        """ImagePlus.close, ImagePlus.java:473-483 — and **which arm depends on a window**.

            ImageWindow win = getWindow();
            if (win!=null) win.close();
            else {
                if (WindowManager.getCurrentImage()==this)
                    WindowManager.setTempCurrentImage(null);
                deleteRoi();
                Interpreter.removeBatchModeImage(this);
            }

        `Concatenator.concatenateHyperstacks` calls it on every source when `keep` is false
        (`Concatenator.java:307-311`), and `RGBStackMerge.mergeStacks` at `:213`. Both
        reach the **`win==null`** arm for an image nobody showed, which is every image a
        headless suite or a `jjs` reference builds — so the observable part is that the
        image stops being the current one.

        What is not here: `deleteRoi` is transcribed as clearing the field.
        ~~*"`Interpreter.removeBatchModeImage` has no counterpart (`ij1/macro.py` is
        deliberately only the options protocol)"*~~ — **built by
        [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is `:481` and the
        last statement of the arm. It does more than drop a row: `:2206` re-points the
        temp current image at `getLastBatchModeImage()`, so closing the image a batch
        macro is standing on hands it the one it selected before that rather than
        `None` — which is the difference between `run("Close")` inside `setBatchMode(true)`
        leaving a usable current image and leaving none.

        **The `win!=null` arm was the manager half of `ImageWindow.close()` until
        [#501](https://github.com/aseeber/PyFiji/issues/501) and is now the one statement ij1
        writes**: `win.close()`, on whichever of the three implementations of #295's window
        protocol this image was shown through. What moved out of here and into that method is
        `WindowManager.remove_image` — and what came with it is `flush()` below, which is why
        `win` is no longer nulled on this line: ij1 nulls it at `ImagePlus.java:2503`, inside
        the flush, and the one caller that needs it nulled without one is `hide()`.

        The preference write `image.loc` (`ImageWindow.java:458`, `measuring.md` §1) is still
        the part `ij1/` cannot own; `image_window.save_location_reached` is the predicate
        that says when ij1 would reach it, and it says *never, on a macro-driven row*.
        """
        from pyfiji.ij1.window_manager import WindowManager

        if self.win is not None:                          # :474-476
            self.win.close()
            return
        from pyfiji.ij1.interpreter import Interpreter

        if WindowManager.current_image is self:           # :478-479
            WindowManager.set_current_image(None)
        self.roi = None                                   # :480, `deleteRoi()`
        WindowManager.remove_image(self)
        Interpreter.remove_batch_mode_image(self)         # :481

    def set_ij_menu_bar(self, b):
        """ImagePlus.setIJMenuBar, ImagePlus.java:3494-3496 — one assignment.

        The field is `:102`'s `public boolean setIJMenuBar = Prefs.setIJMenuBar`, and its one
        reader in 1.54p is `show:533`: `if (setIJMenuBar) IJ.wait(25);` — the pause that lets
        a freshly-shown window install ImageJ's menu bar on itself, which is what macOS needs
        and Windows does not. `show`'s own docstring already names `:533-534` as a
        transcribed-but-inert line *"PyFiji's menu bar is not per-window"*, so writing this
        field changes nothing anybody can see here.

        **Transcribed because the caller is a statement of a row that runs**
        ([#614](https://github.com/aseeber/PyFiji/issues/614)):
        `Orthogonal_Views.calibrate:201`/`:210` set it false on each derived view, which
        is a plug-in declining the pause for two windows it is about to move. Two of the
        eighteen cells `docs/wayfinder/orthogonal-views-reference.tsv`'s `calibrate` group
        measures are `yz.menuBar`/`xz.menuBar`, and they have been a **constant** on this
        port's side of that comparison because there was no field to read — see
        `orthogonal_views_survey._cal_cells`. Now there is.

        The no-argument reader (`:3498-3500`) is `setIJMenuBar && Prefs.setIJMenuBar`, two
        flags ANDed; it is not transcribed, because `show:533` is the only caller and that
        line is already named as inert.
        """
        self._set_ij_menu_bar = b

    def set_plot(self, plot):
        """ImagePlus.setPlot(Plot), ImagePlus.java:3521-3523 — attach the `Plot` behind a plot image."""
        self._plot = plot                                       # :3522

    def get_plot(self):
        """ImagePlus.getPlot(), ImagePlus.java:3525-3527 — the attached `Plot`, or None."""
        return self._plot                                       # :3526

    def hide(self):
        """ImagePlus.hide, ImagePlus.java:456-471 — **not `close`**, and the pair matters.

            if (win==null) { img = null; Interpreter.removeBatchModeImage(this); return; }
            boolean unlocked = lockSilently();
            Overlay overlay2 = getOverlay();
            changes = false;
            win.close();
            win = null;
            setOverlay(overlay2);
            if (unlocked) unlock();

        `Concatenator.createHypervol` calls this on every consumed source (`:187`) where
        `concatenateHyperstacks` calls `close()` (`:310`) — **one class, two paths, two ways
        of getting rid of the same image**. The visible difference is the overlay: `hide`
        reads it, closes the window, and puts it back, so an overlay survives a hide and
        does not survive a close.

        For an image with no window this is three lines and PyFiji has none of them: `img`
        is the AWT cache ADR 0007 has no field for, and `removeBatchModeImage` has no
        interpreter. So the honest transcription of the arm the row's programmatic door
        reaches is a **no-op**, and saying so is the point — a caller cannot tell a hidden
        never-shown image from an untouched one, which is exactly ij1's answer too.

        **THE LOCK CAME DUE.** ~~*"transcribed rather than skipped even though nothing here
        observes it: `lockSilently` is the poll form (`:193-195`), so the pair is a no-op net
        of itself"*~~ — it is not, and
        [#501](https://github.com/aseeber/PyFiji/issues/501) is the ticket that made it
        observable. `win.close()` ends in `imp.flush()`
        (`ImageWindow.java:462-463`), and `flush` returns on its first line when the image is
        **locked** (`:2488`). So `:462`'s `lockSilently` is the whole reason a hidden image
        survives being hidden: without it, `hide()` and `close()` would be the same
        destruction and `Concatenator.createHypervol`'s `:187` would empty every source it
        consumed. The pair is a no-op net of itself for the *lock*, and not for what happens
        between the two halves — which is what a poll-form lock is for.

        `StackEditor.convertStackToImages` is the same span from the other side: it locks at
        `:250` and unlocks at `:309`, **after** the `win.close()` at `:306`, and a port that
        unlocked first would blank all seventeen windows it had just opened. One field, two
        classes, and in both of them the lock is the guard on `flush`.

        `:465` is `win.close()` and not `close()`, which is one call apart and no longer the
        same call: `close()`'s window arm delegates here, but ij1 writes the window's method
        directly and then nulls the field itself at `:466` — a statement `close()` has not
        got, because there the flush does it.
        """
        if self.win is None:                              # :457-461
            from pyfiji.ij1.interpreter import Interpreter

            Interpreter.remove_batch_mode_image(self)     # :459
            return
        unlocked = self.lock_silently()                   # :462
        overlay2 = self.overlay                           # :463
        self.changes = False                              # :464
        if hasattr(self.win, "close"):
            self.win.close()                              # :465
        else:
            from pyfiji.ij1.window_manager import WindowManager

            WindowManager.remove_image(self)
        self.win = None                                   # :466
        # `:467` is `setOverlay(overlay2)` and not a field assignment, which was the second
        # site #288's `set_overlay` finding corrected: ij1's `hide()` therefore **un-hides**
        # the overlay it puts back, so an image hidden with its overlay hidden comes back
        # with the overlay showing. Nothing here could observe it until this ticket, because
        # the field had no writer.
        self.set_overlay(overlay2)                        # :467
        if unlocked:                                      # :468
            self.unlock()

    def flush(self):
        """ImagePlus.flush, ImagePlus.java:2486-2510 — **what `close()` does to the image and
        `hide()` does not.**

            notifyListeners(CLOSED);
            if (locked || ignoreFlush) return;
            ip = null;
            if (roi!=null) roi.setImage(null);
            roi = null;
            if (stack!=null && stack.viewers(-1)<=0) { ...null every slice...; }
            setStackNull();
            img = null;
            win = null;
            if (roi!=null) roi.setImage(null);
            roi = null;
            properties = null;
            overlay = null;
            flatteningCanvas = null;

        `ImageWindow.close` is the only caller in ij1 (`ImageWindow.java:462-463`) and this
        port's only caller too, so **the difference between `close()` and `hide()` is this
        method plus one lock** — see `hide` above, where the lock is the guard and where the
        sentence that had called the lock inert is retired.

        THE GUARD IS ONE FIELD HERE AND TWO IN ij1
        ==========================================
        `locked` is transcribed and `ignoreFlush` is not, and the reason is written down one
        module over: `ij1/channel_splitter.py`'s `run` docstring rules that ADR 0007 gives
        every plane its own array off a numpy view, so *"there is no flush to suppress"* —
        and this method is that ruling's evidence, because the two statements `setIgnoreFlush`
        exists to defend (`:2492-2497`, nulling the stack's slice slots) are exactly the two
        with no counterpart below. ij1's two writers are `ChannelSplitter.java:20` and
        `Commands.save:62-64`; neither has anything to protect here.

        WHAT ADR 0007 CANNOT NULL, AND WHY THAT IS NOT A HALF-TRANSCRIPTION
        ==================================================================
        `ip`, `img`, the stack's slice arrays and `stack` itself are **four names for two
        things this port has one of**. `planes` is the plane source: it is the stack, it is
        the processor's pixels, and every dimension getter reads its shape. ij1 can null the
        pixels and keep `getWidth()` answering because width and height are separate `int`
        fields (`ImagePlus.java:70-71`); nulling `planes` here would take the dimensions with
        it, which is *more* destruction than ij1 performs, not less. So the plane source
        stands and the divergence is stated: a flushed `ImagePlus` still answers
        `processor()` here and throws in ij1.

        Nothing observes it. Every caller of `close()` in this tree drops the image on the
        next statement — `Commands.closeImage`, `StackEditor.convertStackToImages:309`'s
        `unlock`, `ChannelSplitter.splitRGB:41` — and `WindowManager` has already forgotten
        it by the time this runs.

        `setStackNull()` (`:905-912`) is `has_stack = False` here plus one arm with no field
        to key on: its `oneSliceStack` branch copies the one slice label into the
        `Slice_Label` prop, and ADR 0007 keeps that flag as `has_stack` alone —
        `materialise_stack` is where the pair is described.

        `notify_listeners(CLOSED)` (`:2487`) is above the guard, so ij1 announces a close it
        then declines to perform — **a locked image announces a close it does not have**,
        and that statement is built as of
        [#538](https://github.com/aseeber/PyFiji/issues/538), above the guard where ij1
        writes it rather than below it where it would be tidier. It is the one firing site
        in the four registries whose *position* relative to a return is the observable:
        move it one line down and a locked image stops saying anything.
        """
        self.notify_listeners(CLOSED)                     # :2487
        if self.locked:                                   # :2488
            return
        # `:2489` — `ip = null`, and `:2492-2501`'s stack teardown. See the docstring.
        self.roi = None                                   # :2490-2491, :2504-2505
        self.has_stack = False                            # `setStackNull`, :2502 -> :910
        self.win = None                                   # :2503
        self._properties = None                           # :2506
        self.overlay = None                               # :2508
        # `:2509`'s `flatteningCanvas` is the field `get_canvas` already names as absent.

    # -- title -------------------------------------------------------------
    def set_title(self, title):
        """ImagePlus.setTitle, ImagePlus.java:1192-1213.

        **The range read `:1184-1200` until
        [#538](https://github.com/aseeber/PyFiji/issues/538)**, which is the tail of
        `getShortTitle` in the pinned 1.54p tree and stops three lines before the statement
        this method is now most interesting for. Found by building the emitter: a line
        number nobody reads is a claim with no oracle, which is `set_location`'s finding one
        module over and this is the fourth site to repeat it.

        `Converter.run` calls `imp.setTitle(imp.getTitle())` — the same string
        back — for one reason, stated in its own comment at `Converter.java:31`:
        *"updates size in Window menu"*. The title is unchanged; what the call is
        for is the side effect. Reproduced as a listener call rather than dropped,
        because the `Window` menu's size column is a real surface and dropping the
        call would leave it stale with nothing to point at.

        **And that same call is why `:1209`'s `titleChanged` test is transcribed rather
        than folded away.** `Converter` passes the title back unchanged, so `titleChanged`
        is `False` and this bus stays quiet — which is the difference between *"the window
        menu needs repainting"* and *"the image changed"*, and ij1 reports only the second.
        An `Image updated:` line therefore means a **renamed** image here, which is the one
        of the three `UPDATED` sites whose name says the least about what happened.
        `:1199-1207`'s window-title rebuild is `repaint_window`'s, as it was — **and it
        runs one statement later here than in ij1**, which is forced rather than chosen:
        ij1 composes the window's caption from the *parameter* at `:1207`
        (`win.setTitle(title+virtual+global+scale)`) and only then assigns the field at
        `:1210`, while `repaint_window` re-reads `self.title` through `ui/image_window`. So
        the field has to be written before the repaint or the window would be laid out with
        the name it is losing. The comparison at `:1209` is taken before the assignment, as
        ij1's is, because `this.title` is its left operand.
        """
        if title is None:                                      # :1193-1194
            return
        title_changed = title != self.title                    # :1209
        self.title = title                                     # :1210
        self.repaint_window()                                  # :1195-1208, moved; see above
        if title_changed and _listeners:                       # :1211
            self.notify_listeners(UPDATED)                     # :1212

    # -- where the bytes are going ------------------------------------------
    def get_file_info(self):
        """ImagePlus.getFileInfo, ImagePlus.java:2380-2447 — what a writer is handed.

        The one method that turns an image into the `FileInfo` `TiffEncoder` and
        `ImageWriter` read, and the *only* place the file type is decided. Named
        `get_file_info` rather than `file_info` because that attribute already exists and
        holds a different thing — `setFileInfo`'s stored original, read back through
        `original_file_info` below. ij1 has the same two and tells them apart the same
        way.

        THE PALETTE DECIDES THE FILE TYPE, AND IT ASKS TWO QUESTIONS
        ===========================================================
        An 8-bit image is `COLOR8` rather than `GRAY8` when::

            boolean customLut = !lut.isGrayscale() || (ip!=null&&!ip.isDefaultLut());

        — two tests joined by `or`, and **neither implies the other**. A colour palette
        fails the first; the *inverting* ramp passes the first and fails the second,
        because white-to-black is grey at every entry and is not the identity. So an
        inverted 8-bit image is written as a 768-entry colour map plus
        `PhotometricInterpretation = 0`, and the reference's `g8lut` and `g8inv` rows
        differ in exactly that byte at the same file size.

        The 16- and 32-bit arms use the same expression and do **less** with it: they
        call `addLut` only when it is true, where the 8-bit arm calls `addLut`
        unconditionally and uses the expression only to pick the type. That is why a
        plain `g8` row carries `lutSize=256` with no ColorMap tag in the file, and it is
        the asymmetry a shared helper would have flattened.

        `COLOR_RGB` consults nothing — `fileType = RGB` and no palette. Reachable in
        ij1 through a `DirectColorModel`, which has no map at all; PyFiji's
        `color_model` for an RGB image is the grayscale ramp `__init__` seeded it with,
        and the arm never asks.

        RGB48 IS THREE GRAY16 SLICES WITH A LABEL, AND THAT IS THE WHOLE TEST
        ====================================================================
        `:2420-2424` is `compositeImage && fi.nImages==3 && "Red".equals(getSliceLabel(1))`.
        Nothing about bit depth beyond GRAY16, nothing about the other two labels, and a
        composite whose first slice is called anything else is plain 16-bit. The
        reference's `rgb48` specimen is that shape and its `fi_type` is 12; relabel slice
        1 and it would be 2.

        `intelByteOrder` IS SET FALSE HERE AND OVERWRITTEN IMMEDIATELY
        =============================================================
        `:2388` hard-codes it, and `TiffEncoder`'s constructor assigns
        `Prefs.intelByteOrder` over the top (`TiffEncoder.java:34`). Transcribed rather
        than dropped so that a reader who greps for the field finds both writers, and
        because `ImageWriter` really does read `fi.intelByteOrder` — for a caller that
        builds a `FileInfo` by hand and never goes through `TiffEncoder`, this false is
        the value in force.

        `pixelDepth` IS COPIED ONLY FOR A STACK
        =======================================
        `:2399-2400`, and it is not a shortcut: a single-image `FileInfo` keeps
        `pixelDepth = 1.0` whatever the calibration says, which is what stops
        `getDescriptionString` writing a `spacing=` line for one plane. `pixelWidth` and
        `pixelHeight` come from the separate `cal.scaled()` gate above it, so an image
        can carry a depth in its calibration, no width in its `FileInfo`, and no unit.

        NOT TRANSCRIBED: the `FHT` and `Plot` properties, which are `FileSaver`'s
        business rather than this method's, and `getImageStackSize()`. ij1 uses the
        second for a composite (`:2385-2386`) because `stack.getSize()` can exceed
        `nChannels*nSlices*nFrames`; ADR 0007 made the plane source *be* the dimensions,
        so `stack_size()` is the only answer PyFiji has and the two lines collapse.
        """
        from pyfiji.ij1 import file_info
        from pyfiji.ij1.calibration import DEFAULT_VALUE_UNIT

        fi = file_info.FileInfo()
        fi.width = self.width                                      # :2382
        fi.height = self.height                                    # :2383
        fi.n_images = self.stack_size()                            # :2384-2386
        fi.white_is_zero = self.color_model.is_inverted()          # :2387
        fi.intel_byte_order = False                                # :2388
        if fi.n_images == 1:                                       # :2389-2392
            fi.pixels = self.plane()
        else:
            fi.pixels = [self.plane(*self.position_from_index(i))
                         for i in range(1, fi.n_images + 1)]
        cal = self.calibration
        if cal.scaled():                                           # :2394-2398
            fi.pixel_width = cal.pixel_width
            fi.pixel_height = cal.pixel_height
            fi.unit = cal.unit
        if fi.n_images > 1:                                        # :2399-2400
            fi.pixel_depth = cal.pixel_depth
        fi.frame_interval = cal.frame_interval                     # :2401
        if cal.calibrated():                                       # :2402-2405
            fi.calibration_function = cal.function
            fi.coefficients = tuple(cal.coefficients or ())
            fi.value_unit = cal.value_unit
        elif cal.value_unit != DEFAULT_VALUE_UNIT:                 # :2406-2407
            fi.value_unit = cal.value_unit

        # `createLut()` (`:2411`) is `new LookUpTable(getProcessor().getColorModel())`,
        # which is `color_model` here and not `luts[c]` — see that property on why the
        # two are different stores. ij1's second test is guarded by `ip!=null`; PyFiji
        # has no null processor to reach, so the guard is the `and` that never fails.
        lut = self.color_model
        custom_lut = not lut.is_grayscale() or not lut.is_default()
        if self.image_type in (GRAY8, COLOR_256):                  # :2410-2418
            fi.file_type = (file_info.COLOR8
                            if self.image_type == COLOR_256 or custom_lut
                            else file_info.GRAY8)
            _add_lut(lut, fi)                                      # :2417, unconditional
        elif self.image_type == GRAY16:                            # :2419-2432
            if (self.composite and fi.n_images == 3
                    and self.slice_label(1) == "Red"):             # :2420-2422
                fi.file_type = file_info.RGB48
            else:
                fi.file_type = file_info.GRAY16_UNSIGNED
            if not self.composite and custom_lut:                  # :2427-2431
                _add_lut(lut, fi)
        elif self.image_type == GRAY32:                            # :2433-2439
            fi.file_type = file_info.GRAY32_FLOAT
            if not self.composite and custom_lut:
                _add_lut(lut, fi)
        elif self.image_type == COLOR_RGB:                         # :2441-2443
            fi.file_type = file_info.RGB
        # `default:` at `:2444` — no assignment, so `fi.fileType` keeps the
        # constructor's GRAY8. Unreachable: `DTYPE` is the closed set of five types and
        # all five are above. See `display_image` for what would open it.
        return fi

    # -- where the bytes came from -----------------------------------------
    def original_file_info(self):
        """ImagePlus.getOriginalFileInfo, ImagePlus.java:2461-2469.

            if (fileInfo==null & url!=null) {
                fileInfo = new FileInfo();
                fileInfo.width = width;
                fileInfo.height = height;
                fileInfo.url = url;
                fileInfo.directory = null;
            }
            return fileInfo;

        **`&` and not `&&`** — a bitwise and on two booleans, so both operands are
        evaluated where `&&` would short-circuit. It makes no difference to the answer
        here (neither side has an effect) and it is transcribed as the single `and`
        Python has, with the difference recorded rather than hidden: a reader chasing
        a null-pointer through this line in ij1 should know the second test always
        runs.

        The lazy branch is how an image opened *from a URL* with no reader-supplied
        `FileInfo` still names its source. Not reachable on the warm sample path —
        `open_zip` attaches one — and kept because it is the only thing that makes
        `url` and `file_info` one question rather than two.
        """
        if self.file_info is None and self.url is not None:
            from pyfiji.ij1.opener import FileInfo

            self.file_info = FileInfo(directory=None, url=self.url)
        return self.file_info

    def draw(self):
        """`ImagePlus.draw()`, ImagePlus.java:285-289 — *"Draws the image. If there is an ROI,
        its outline is also displayed."*

            public void draw() {
                if (win!=null)
                    win.getCanvas().repaint();
            }

        **One seam serves this and `repaint_window` below, and the reduction is stated rather
        than hidden.** ij1 has two methods because it has two components: this one repaints
        the `ImageCanvas` and `repaintWindow` repaints the whole `ImageWindow`, chrome and
        sliders included. PyFiji's `repaint_listener` reaches `ui/image_window`, which
        re-reads the pixels and lays the window out again — so a `draw()` here does slightly
        more work than ij1's and produces the same picture. The two are kept as two methods
        anyway, because which one a transcribed statement calls is part of what that statement
        *is*, and a later `ui/` that separates them needs the call sites already sorted.

        `if (win!=null)` (`:287`) is the `repaint_listener is not None` test: an image that
        was never shown draws nothing, which is how a headless `IJ.run(imp, ...)` gets through
        a filter that calls this.

        Built by [#406](https://github.com/aseeber/PyFiji/issues/406) for
        `LineWidthAdjuster.updateRoi` (`:127`, `:140`), which is the first transcribed
        statement in this port to call it.
        """
        if self.repaint_listener is not None:                 # :287
            self.repaint_listener(self)                       # :288

    def update_and_draw(self):
        """`ImagePlus.updateAndDraw()`, ImagePlus.java:310-333 — **and on this port it is
        `draw()`, for three separate reasons rather than as a simplification.**

            if (win==null) { img = null; return; }                          :311-314
            if (stack!=null && !stack.isVirtual() && currentSlice>=1 ...) {  :315
                if (stack.size()>1 && win!=null && !(win instanceof StackWindow)) {
                    setStack(stack); return; }                               :316-319
                Object pixels = stack.getPixels(currentSlice);               :320
                if (ip!=null && pixels!=null && pixels!=ip.getPixels())      :321
                    { ip.setPixels(pixels); ip.setSnapshotPixels(null); }    :323-324
            }
            if (win!=null) { win.getCanvas().setImageUpdated();
                             if (listeners.size()>0) notifyListeners(UPDATED); }
            draw();                                                          :333

        * **The `win==null` arm and `draw()` test the same seam.** `draw()` is
          `if (win!=null) win.getCanvas().repaint()` (`:285-289`), which here is
          `repaint_listener is not None` — so an image that was never shown draws nothing
          either way, and `img = null` at `:312` clears an AWT cache ADR 0007 replaced with
          a view built on demand.
        * **`:320-324` cannot fire here.** It exists to copy the current slice's pixels onto
          `ip` when the stack and the processor have drifted into two arrays; ADR 0007 makes
          `planes` the single store and `processor()` a view over it, so there is no second
          array for `pixels != ip.getPixels()` to notice.
        * **`:316-319` is `ui/`'s.** Adding a scroll bar when a stack has grown past one
          slice under a plain `ImageWindow` is a window rebuild, and `pyfiji.ui`'s repaint
          re-reads the image's shape every time rather than patching a widget in.

        **`notifyListeners(UPDATED)` (`:330`) is built as of
        [#538](https://github.com/aseeber/PyFiji/issues/538)**, and it is one of the two
        sites in `ImagePlus` where ij1 guards the call on `listeners.size()>0` — the other
        is `draw(int,int,int,int)` at `:301`, and the only other guarded site in the four
        registries is `setTitle:1211`. That guard is ij1's own answer to what an emitter
        costs the code that fires it: this method runs once per filter per slice, and the
        test it is paid with is a `len()` on an empty list. The guard is reproduced rather
        than dropped, because dropping it would make a method ij1 guards cost more here than
        there — see the `--durations` note in `tests/test_event_listener.py`.

        Both halves of the enclosing `if (win!=null)` (`:328-331`) are the same seam as
        `draw()`'s: `repaint_listener is not None`. So an image nobody showed updates nothing
        and announces nothing, which is what keeps this off every head-less filter run.

        Built by [#433](https://github.com/aseeber/PyFiji/issues/433) for
        `Shadows.update` (`Shadows.java:53`), which is the first transcribed statement in
        this port to call it.
        """
        if self.repaint_listener is not None:                 # :328
            if _listeners:                                    # :330
                self.notify_listeners(UPDATED)                # :330
        self.draw()                                           # :333

    def repaint_window(self):
        """ImagePlus.repaintWindow, ImagePlus.java:1466-1469 — no-op with no window."""
        if self.repaint_listener is not None:
            self.repaint_listener(self)

    def notify_listeners(self, event_id):
        """`ImagePlus.notifyListeners(int)`, ImagePlus.java:3043-3070 — **the one of ij1's
        four buses that does not run on the caller's thread.**

            protected void notifyListeners(final int id) {
                if (temporary) return;
                final ImagePlus imp = this;
                EventQueue.invokeLater(new Runnable() { public void run() {
                    for (int i=0; i<listeners.size(); i++) {
                        ImageListener listener = (ImageListener)listeners.elementAt(i);
                        switch (id) {
                            case OPENED:  listener.imageOpened(imp);  break;
                            case CLOSED:  listener.imageClosed(imp);  break;
                            case UPDATED: listener.imageUpdated(imp); break;
                            case SAVED:   //listener.imageSaved(imp);
                                if (listener instanceof ImageListenerAdapter)
                                    ((ImageListenerAdapter)listener).imageSaved(imp);
                                break;
                        }
                    }
                }});
            }

        THE `invokeLater` IS WHY `edt()` IS A CONSTANT, WHICH IS THE WHOLE FINDING
        ========================================================================
        `EventListener.edt()` (`EventListener.java:71-73`) is
        `EventQueue.isDispatchThread()?" (EDT)":" (not EDT)"` and is called from exactly the
        four methods this bus dispatches to. Those four bodies run **inside** the `Runnable`
        above, which the event queue runs **on** the dispatch thread by construction — so
        `isDispatchThread()` is true every time it is asked and `" (not EDT)"` is a string
        ij1 cannot print. The suffix is not a report about where the image changed; it is a
        report about where this method put the callback, and the answer never varies.

        That is the ruling `ij1/event_listener.image_event`'s docstring left to *"whoever
        builds the emitters"*, and it is taken by measurement rather than by convenience.
        The answer is `True`, it is decided in `event_listener.edt` where ij1 decides it —
        the listener asks, this method does not tell it — and the formatter keeps both arms
        because `edt()` has both. The interface stays one argument wide for the same reason:
        `ImageListener.imageOpened(ImagePlus)` takes the image and nothing else.

        **PyFiji calls the listeners inline, which is a declared divergence and ADR 0009
        §4's own rule** — *"`ij1/` calls its listeners synchronously, as ij1 does"*, with the
        hop to the GUI thread living in `ui/command_thread`. What ij1 buys with `invokeLater`
        is the EDT guarantee, and the guarantee is reproduced as its result. What it also
        buys is **ordering**, and that is not reproduced: ij1 runs the callbacks after the
        firing method has returned to the event loop, and this runs them before the next
        statement. One call site makes the difference reachable rather than theoretical —
        `flush()` fires `CLOSED` and then nulls the image, so an ij1 listener is handed an
        already-flushed `ImagePlus` and a PyFiji one is handed an intact one. Neither reads
        anything the flush moves (`title` survives it), which is why the divergence is
        stated here rather than worked around.

        ADR 0009's Context says ij1 *"marshals in exactly one place"* and names
        `StackWindow.setSlidersEnabled`. This is a second place. The two are different in
        kind — that one defers a **widget** touch AWT forbids off the event thread, this one
        defers a **third-party callback** — and amending an ADR is not this ticket's to do,
        so the conflict is recorded on
        [#538](https://github.com/aseeber/PyFiji/issues/538) and the sentence left standing.

        NOT TRANSCRIBED: `:3044-3045`'s `if (temporary) return`. `setTemporary`
        (`ImagePlus.java:171-176`) has no counterpart here — `ImagePlus.__init__`'s docstring
        has named it absent since #35 — so there is no field for the guard to read and no
        image in this port that could set it.
        """
        i = 0                                                      # :3049
        while i < len(_listeners):                                 # :3049
            listener = _listeners[i]                               # :3050
            if event_id == OPENED:                                 # :3052
                listener.image_opened(self)                        # :3053
            elif event_id == CLOSED:                               # :3055
                listener.image_closed(self)                        # :3056
            elif event_id == UPDATED:                              # :3058
                listener.image_updated(self)                       # :3059
            # `:3061-3065`, the `SAVED` arm: `listener.imageSaved(imp)` is commented out in
            # ij1 and the live statement selects an `ImageListenerAdapter`, of which the
            # 1.54p tree has no instance. Transcribed as the arm that selects nothing —
            # see `SAVED` at the top of this module for the grep that says so.
            i += 1                                                 # :3049

    def window_title(self, mag=1.0):
        return title_bar(self.title, mag)

    def __repr__(self):
        w, h, nC, nZ, nT = self.dimensions()
        return (f"<ImagePlus {self.title!r} {w}x{h} "
                f"c={nC} z={nZ} t={nT} {self.bit_depth()}-bit>")

    def __enter__(self) -> ImagePlus:
        """Python context-manager protocol; returns `self`."""
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        """Python context-manager protocol; closes the image on exit."""
        self.close()

    def __array__(self, dtype=None, copy=None) -> np.ndarray:
        """NumPy array interface protocol (compatible with NumPy 1.24+ and 2.0+).

        Returns a 2-D `(H, W)` array for single planes, `(N, H, W)` for stacks, and
        appends a trailing size-3 `uint8` RGB axis for `COLOR_RGB` images.
        """
        planes = self.planes
        if isinstance(planes, ArrayPlanes):
            arr5d = planes.array
            nT, nZ, nC, h, w = arr5d.shape
            if nT == 1 and nZ == 1 and nC == 1:
                view = arr5d[0, 0, 0]
            elif nT == 1 and nC == 1:
                view = arr5d[0, :, 0]
            elif nZ == 1 and nC == 1:
                view = arr5d[:, 0, 0]
            elif nT == 1 and nZ == 1:
                view = arr5d[0, 0, :]
            else:
                try:
                    view = np.reshape(arr5d, (nT * nZ * nC, h, w), copy=False)
                except TypeError:
                    try:
                        view = arr5d.view()
                        view.shape = (nT * nZ * nC, h, w)
                    except AttributeError as exc:
                        if copy is False:
                            raise ValueError(
                                "Unable to create a zero-copy NumPy view of non-contiguous stack"
                            ) from exc
                        view = arr5d.reshape(nT * nZ * nC, h, w)
                except ValueError as exc:
                    if copy is False:
                        raise ValueError(
                            "Unable to create a zero-copy NumPy view of non-contiguous stack"
                        ) from exc
                    view = arr5d.reshape(nT * nZ * nC, h, w)
        else:
            if copy is False:
                raise ValueError(
                    "Unable to create a zero-copy NumPy view of a virtual/non-array ImagePlus"
                )
            nT, nZ, nC, h, w = planes.shape
            arr5d = np.empty((nT, nZ, nC, h, w), dtype=planes.dtype)
            for t in range(nT):
                for z in range(nZ):
                    for c in range(nC):
                        arr5d[t, z, c] = planes.plane(t, z, c)
            if nT == 1 and nZ == 1 and nC == 1:
                view = arr5d[0, 0, 0]
            elif nT == 1 and nC == 1:
                view = arr5d[0, :, 0]
            elif nZ == 1 and nC == 1:
                view = arr5d[:, 0, 0]
            elif nT == 1 and nZ == 1:
                view = arr5d[0, 0, :]
            else:
                view = arr5d.reshape(nT * nZ * nC, h, w)

        if self.image_type == COLOR_RGB:
            pixels = np.asarray(view, dtype=np.uint32)
            bytes_view = pixels[..., None].view(np.uint8)
            view = bytes_view[..., 2::-1] if sys.byteorder == "little" else bytes_view[..., 1:4]

        target_dtype = np.dtype(dtype) if dtype is not None else None
        if copy is True:
            return np.array(view, dtype=target_dtype, copy=True)
        if copy is False:
            if target_dtype is not None and target_dtype != view.dtype:
                raise ValueError(
                    f"Unable to convert ImagePlus dtype {view.dtype} to {target_dtype} with copy=False"
                )
            return view
        if target_dtype is not None and target_dtype != view.dtype:
            return view.astype(target_dtype)
        return view


def add_image_listener(listener):
    """`ImagePlus.addImageListener(ImageListener)`, ImagePlus.java:3072-3074.

        listeners.addElement(listener);

    Module-level over the module global because ij1's is `static` over a `static`: one
    registry for the application, which is what makes `Orthogonal_Views` hear about an image
    it never opened.
    """
    _listeners.append(listener)                                      # :3073


def remove_image_listener(listener):
    """`ImagePlus.removeImageListener(ImageListener)`, ImagePlus.java:3076-3078.

        listeners.removeElement(listener);

    The membership test is `Vector.removeElement`'s `false`-on-absent; `ij.Ij
    .remove_event_listener` carries the argument for all four registries.
    """
    if listener in _listeners:                                       # Vector.removeElement
        _listeners.remove(listener)                                  # :3077


def get_listeners():
    """`ImagePlus.getListeners()`, ImagePlus.java:3080-3082 — `return listeners`.

    **ij1 hands out the live `Vector`, not a copy**, so a caller can empty the registry
    through a getter; the list is returned here for the same reason, because narrowing it to
    a copy would be a different method. `logImageListeners` (`:3086-3096`), its one ij1
    neighbour, is not transcribed: it is a debug dump that asks `li instanceof Window` of
    each entry and PyFiji's listeners are not windows.
    """
    return _listeners                                                # :3081


#: `Hashtable`'s no-argument capacity, which is what `new Properties()` builds
#: (`Properties extends Hashtable` and its constructor is `super()`), and the load factor
#: that decides when it grows. A property map has to exceed 8 entries before the capacity
#: moves, which no PyFiji image comes near.
_HASHTABLE_CAPACITY = 11
_HASHTABLE_LOAD_FACTOR = 0.75


def _java_string_hash(s: str) -> int:
    """`java.lang.String.hashCode` — `s[0]*31^(n-1) + s[1]*31^(n-2) + ... + s[n-1]`.

    Over UTF-16 code **units** and wrapping at 32 bits, signed. Specified in the Javadoc
    rather than merely implemented, so it is stable across JVMs — which is what makes the
    enumeration order below reproducible at all.

    `s.encode("utf-16-be")` is what makes "code units" exact for a character above the
    BMP, where Python's iteration gives one code point and Java's gives two surrogates.
    """
    h = 0
    raw = s.encode("utf-16-be")
    for i in range(0, len(raw), 2):
        h = (h * 31 + (raw[i] << 8) + raw[i + 1]) & 0xFFFFFFFF
    return h - (1 << 32) if h >= (1 << 31) else h


def hashtable_order(keys):
    """The order `Hashtable.keys()` enumerates in, for a table built by insertion.

    Three things decide it and all three are specified, not incidental:

    * **the bucket**, `(hash & 0x7FFFFFFF) % capacity` (`Hashtable.put`);
    * **the direction**, which is buckets from the **top of the table downward** —
      `Hashtable.Enumerator` starts at `index = table.length` and decrements;
    * **within a bucket, newest first**, because `put` prepends to the chain.

    Capacity starts at 11 and doubles-plus-one when `count > capacity*0.75`, rehashing
    every entry — so the order changes shape at nine properties. Reproduced rather than
    approximated because it is what an ImageJ TIFF's `prop` block is ordered by; see
    `ImagePlus.properties_as_array`.

    This is a *derivation from insertion order*, so it needs `keys` in the order they were
    put. A dict gives that; ij1's own `Hashtable` does not, which is the one direction
    this cannot be checked in.
    """
    capacity = _HASHTABLE_CAPACITY
    while len(keys) > capacity * _HASHTABLE_LOAD_FACTOR:
        capacity = capacity * 2 + 1
    buckets: dict[int, list[str]] = {}
    for key in keys:
        index = (_java_string_hash(key) & 0x7FFFFFFF) % capacity
        buckets.setdefault(index, []).insert(0, key)               # prepend
    out = []
    for index in range(capacity - 1, -1, -1):                      # top downward
        out.extend(buckets.get(index, ()))
    return out


def _add_lut(lut, fi):
    """ImagePlus.addLut, ImagePlus.java:2449-2454.

        fi.lutSize = lut.getMapSize();
        fi.reds = lut.getReds(); ... getGreens(); ... getBlues();

    Four fields in ij1 because `IndexColorModel` hands out three separate arrays; one
    `(lut_size, 3)` array plus the size here, because `TiffEncoder.writeColorMap` reads
    all three by the same index (`TiffEncoder.java:359-363`). `lut_size` is still its
    own field: `TiffEncoder` asks `fi.lutSize>0` of images whose palette is absent.
    """
    fi.lut_size = len(lut.palette)
    fi.palette = lut.palette


def title_bar(name, mag):
    """ImagePlus.setTitle, ImagePlus.java:1192 — the window title.

    The magnification is appended only when it is not 100%, and the digit rule is
    `digits = 0 if percent > 100 or percent is integral else 1`. So 200% prints
    as "(200%)", 50% as "(50%)", and 33.333% as "(33.3%)".
    """
    if mag == 1.0:
        return name
    pct = mag * 100
    digits = 0 if (pct > 100 or pct == int(pct)) else 1
    return f"{name} ({pct:.{digits}f}%)"
