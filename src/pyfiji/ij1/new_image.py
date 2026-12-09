"""TRANSCRIPTION — ij/gui/NewImage.java, `File ▸ New ▸ Image...` and five creators.

**The row and its call sites share a mechanism rather than a class**, which is what
[#93](https://github.com/aseeber/PyFiji/issues/93) was raised to say. `File ▸ New ▸ Image...`
is `ij.plugin.Commands("new")`, whose whole body is `new NewImage()` (`Commands.java:18-22`) —
the dialog. `smFRETSpotFinder`'s three calls are `IJ.createImage(title, "16-bit black", w, h,
1)`, a **separate static** (`IJ.java:2297-2322`) that parses a type string into a bit depth and
an options bitfield. Both doors end in `createImage` below, which is nobody's `klass` in
`command-inventory.tsv`, so no earlier row's build could have reached it.

WHAT THE FILLS ACTUALLY ARE
==========================

The four names on the dialog's `Fill with:` choice are not four ways of writing a pixel value.

  **Black**  Zero — except in RGB, where it is `0xff000000`, so a black RGB plane is opaque
             and a black anything-else is empty (`:187-190`).
  **White**  255 in 8-bit and `-1` in RGB, and in 16- and 32-bit it is **not a pixel value at
             all**: the pixels stay at zero and `ip.invertLut()` runs instead
             (`:298-299`, `:346-347`). The image reads white and holds nothing.
  **Ramp**   Four different formulas, one per creator, and the RGB one goes through a `(byte)`
             cast that nothing in the source comments on (`:195`).
  **Noise**  A Gaussian round a mid-grey offset, drawn from `ImageProcessor`'s **shared static**
             `Random` — so it is reproducible if and only if somebody seeded it. Four of the
             five creators reach a seedable stream and `createIntImage` does not, because it
             builds its own `Random` (`:265-271`).

**And a stack's slices are not four copies of its first plane.** `createStack` fills slice 1
from the processor it was handed and every other slice from a **fresh zeroed array**, copying
the first slice's pixels forward only `if (fill==FILL_WHITE||fill==FILL_RAMP)` (`:108-109`). So
a black RGB stack is opaque on slice 1 and transparent on every other one, and a noise stack
draws fresh noise per slice. `image_stack.create`'s docstring has carried the RGB half of that
since #88, measured from the other end; this is the method it was measuring.

TWO CREATORS DEREFERENCE THE NULL THEY JUST ASSIGNED
====================================================

`createShortImage` and `createFloatImage` both end

    if (slices>1) { boolean ok = createStack(...); if (!ok) imp = null; }
    imp.getProcessor().setMinAndMax(0, 65535);          // :303-305 / :351-354

so when `createStack` refuses — which it does when `CHECK_AVAILABLE_MEMORY` is set and the
request will not fit — the next line throws **NullPointerException** instead of the null the
other three creators return. Measured, in `docs/wayfinder/new-image-reference.tsv`'s `mem`
group: the 8-bit and RGB rows answer `NULL` and the 16- and 32-bit rows answer
`THREW java.lang.NullPointerException at ij.gui.NewImage.createShortImage:305` and `:354`.

It is exactly the two creators that push a **default display range** afterwards, which is why
the defect is where it is rather than anywhere: the other three have nothing after the guard.
Reproduced rather than repaired — ADR 0005 says Fiji's defects get reproduced — and the
transcription keeps ij1's line order so that the raise happens for ij1's reason. Python's
`AttributeError` stands in for the `NullPointerException`.

WHAT IS REFUSED AND WHY
=======================

* **`open()` and `IJ.newImage()`** (`:371-383`). Both end in `imp.show()`, so the difference
  from `createImage` is a window, a `WindowManager.checkForDuplicateName = true` and a status
  line. `open` is transcribed to the point of the show and refuses there, because everything
  before it is already under assertion and a stub that silently skipped the show would be a
  command that appears to work.
* **`createStack`'s `OutOfMemoryError` arm** (`:114-117`) is a **declared divergence**, not a
  refusal. There is no JVM heap here: `IJ.max_memory` reports physical RAM (its own docstring
  says so) and numpy raises `MemoryError`, which is not an `Error` ij1 would catch. What is
  transcribed is `trim()`'s rule and the `if (stack.size()>1)` that follows it, both of which
  are arithmetic — see `image_stack.trim`, pinned over twelve slice counts in
  `docs/wayfinder/new-image-oom.tsv`.
* **The `label` arm of `IJ.createImage`'s seven-argument door** goes on into
  `HyperStackMaker.labelHyperstack`, which fills each plane black and draws 24 px text into it
  (`HyperStackMaker.java:102-131`). **Not a font mechanism, which is what this bullet said
  until [#370](https://github.com/aseeber/PyFiji/issues/370) transcribed the class**:
  `ImageProcessor.drawString` rasterises through a `BufferedImage` and a `Graphics2D`
  (`ImageProcessor.java:1439-1467`), so the gap is `java.awt.Graphics2D`'s own rasterisation —
  the mechanism `Image ▸ Color ▸ Show LUT` waits on. The refusal lives in
  `hyper_stack_maker.label_hyperstack`, the method ij1 calls, rather than in `ij.py` where the
  call is.

The `Noise` fill's own irreducible half is `createIntImage`, and it is a fact about ij1 rather
than a gap: `fillNoiseInt` constructs `new Random()` so **no seed can reach it**. Its rows
carry `note=UNSEEDABLE` in the reference and their pixels are not compared; every other column
of those rows is.
"""
from __future__ import annotations

import time

import numpy as np

from pyfiji.ij1 import (byte_processor, color_processor, float_processor, image_processor,
                        image_stack, java_random, short_processor)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.image_plus import ImagePlus

# ---------------------------------------------------------------------------
# NewImage.java:14-17. **These are not `ImagePlus`'s type constants** — `NewImage.RGB` is 3
# where `ImagePlus.COLOR_RGB` is 4, and `NewImage.GRAY32` is 2 where `ImagePlus.GRAY32` is 2
# only by coincidence. `open()` is the one method that takes a `NewImage` type; every other
# door takes a *bit depth*, which is the conversion `open`'s first four lines perform.
# ---------------------------------------------------------------------------
GRAY8_TYPE, GRAY16_TYPE, GRAY32_TYPE, RGB_TYPE = 0, 1, 2, 3

#: `:15-16`. `FILL_RANDOM` is an alias of `FILL_NOISE` and not a fifth fill.
FILL_BLACK = 1
FILL_RAMP = 2
FILL_NOISE = 3
FILL_RANDOM = 3
FILL_WHITE = 4
CHECK_AVAILABLE_MEMORY = 8
SIGNED_INT = 16

#: `:17` — `private static final int OLD_FILL_WHITE=0`, and it is the reason the dialog works.
#: `openImage` passes the `Fill with:` choice **index** as the whole options word (`:451`), so
#: the four indices 0..3 have to mean White, Black, Ramp, Noise — and `FILL_WHITE` is 4. The
#: alias at zero is what makes index 0 white; see `get_fill`.
OLD_FILL_WHITE = 0

#: `:19-23`, the five preference keys. `savePreferences` writes all five on quit and the five
#: `Prefs.getInt` field initialisers read them at class-load time. `prefs` holds the keys.
TYPE_KEY = "new.type"
FILL_KEY = "new.fill"
WIDTH_KEY = "new.width"
HEIGHT_KEY = "new.height"
SLICES_KEY = "new.slices"

#: `:31-32`, the two `Choice` lists, in ij1's order. `types` indexes on the `NewImage` type
#: constants above and `fill` on the *raw* choice index, which `get_fill` then remaps.
TYPES = ("8-bit", "16-bit", "32-bit", "RGB")
FILLS = ("White", "Black", "Ramp", "Noise")

#: `:14`'s four `NewImage` types to the bit depths every other door speaks, which is
#: `open`'s `:372-375`. Written as a table because ij1 writes it as three `if`s with a
#: default and the table is the same fact without the fall-through.
BIT_DEPTH_FOR_TYPE = {GRAY8_TYPE: 8, GRAY16_TYPE: 16, GRAY32_TYPE: 32, RGB_TYPE: 24}


def get_fill(options: int) -> int:
    """getFill, NewImage.java:126-133 — **mask to three bits, then two remaps**.

        int fill = options&7;
        if (fill==OLD_FILL_WHITE) fill = FILL_WHITE;
        if (fill==7||fill==6||fill==5) fill = FILL_BLACK;
        return fill;

    The mask is what makes the two flag bits — `CHECK_AVAILABLE_MEMORY` at 8 and `SIGNED_INT`
    at 16 — independent of the fill, so `FILL_RAMP|CHECK_AVAILABLE_MEMORY` is still a ramp.
    Measured exhaustively over 0..17 in the reference's `getfill` group, which is cheaper than
    choosing which values to trust: 0 and 4 both give 4, 5, 6 and 7 all give 1, and 8..15
    repeat 0..7.

    The **zero** remap is load-bearing and the 5/6/7 one is not. Zero is how the dialog's
    `Fill with:` index reaches `FILL_WHITE` (see `OLD_FILL_WHITE`); 5, 6 and 7 are values no
    door of ij1's produces, so that line can only be reached by a caller writing a raw
    options word. Both are transcribed; only the first has a caller.
    """
    fill = options & 7                                    # :127
    if fill == OLD_FILL_WHITE:                            # :128
        fill = FILL_WHITE                                 # :129
    if fill in (7, 6, 5):                                 # :130
        fill = FILL_BLACK                                 # :131
    return fill                                           # :132


def get_size(width: int, height: int) -> int:
    """getSize, NewImage.java:362-369 — the two-gigapixel guard, **and it errors rather than
    raising**.

        long size = (long)width*height;
        if (size>Integer.MAX_VALUE) { IJ.error("Image is too large. …"); return -1; }
        else return (int)size;

    `(long)width*height` is a **long** multiply, so it cannot overflow the way an int one
    would — the cast is on the first operand and Java promotes the second. Every creator then
    does `if (size<0) return null`, so an over-large request is a null and a logged error, not
    an exception; `createImage`'s only `throw` is the invalid bit depth.

    The boundary is measured: 46340² is 2147395600 and passes, 46341² is 2147488281 and does
    not.

    **AND THE `IJ.error(None, …)` BELOW IS A DIVERGENCE, NOT A TRANSCRIPTION**
    ([#351](https://github.com/aseeber/PyFiji/issues/351)). The sentence that stood here said
    *"`IJ.error` with a null title, so it does not abort a macro"*, reading `abortMacro =
    title!=null` (`IJ.java:843`) as the whole of the overload. It is not: `NewImage.java:365`
    calls the **one-argument** `IJ.error`, whose last statement is `Macro.abort()`
    (`IJ.java:828`), so ij1 aborts the macro here and PyFiji does not. `ij.Ij.error` carries
    the corrected reading and the two cells that measure it.

    **Left as it is on purpose.** Passing the message as a single positional would fix it in
    one character, and it would re-verdict `File ▸ New ▸ Image...` — #294's row and its
    `command-effects` cell — which is that ticket's to move and not this one's. Named here
    rather than changed, which is `docs/wayfinder/the-claim-and-the-row.md`'s rule for a
    divergence found from outside the row that owns it.
    """
    size = int(width) * int(height)                       # :363
    if size > float_processor.INT_MAX:                    # :364
        IJ.error(None, "Image is too large. ImageJ does not support\n"
                       "single images larger than 2 gigapixels.")      # :365
        return -1                                         # :366
    return size                                           # :368


# ---------------------------------------------------------------------------
# The five creators. Each is *fill the first plane, then build a stack if asked* — and the
# ways they differ are the findings, so the shape is deliberately repeated rather than
# factored into one parameterised function. #86's habit: put the transcription where the
# implementation is, so a divergence between two of them is structural.
# ---------------------------------------------------------------------------

def create_byte_image(title, width, height, slices, options) -> "ImagePlus | None":
    """createByteImage, NewImage.java:135-169 — 8-bit, and the plainest of the five.

        case FILL_WHITE: for (i) pixels[i] = (byte)255;
        case FILL_BLACK: break;
        case FILL_RAMP:  ramp[i] = (byte)((i*256.0)/width);  then one row copied down
        case FILL_NOISE: fillNoiseByte(ip);

    **The ramp is a `(byte)` of a double.** `(i*256.0)/width` for `i` in `0..width-1` reaches
    255.0 only as `width` grows, and the cast truncates rather than rounding — so width 4 gives
    `0,64,128,192` and width 3 gives `0,85,170`. Measured at widths 1, 3, 4, 7, 255, 256 and
    257, which is where the truncation and the divisor can be told apart.

    `FILL_BLACK` is a bare `break` — the array is already zeroed — so black and *no fill at
    all* are the same code path here and differ in RGB. That asymmetry is the whole reason
    `create_rgb_image` cannot delegate to this one.

    No display range is pushed afterwards, unlike the short and float creators, so an 8-bit
    new image reports `ByteProcessor.java:20`'s field initialiser: 0..255 whatever the pixels
    are.
    """
    fill = get_fill(options)                              # :136
    size = get_size(width, height)                        # :137
    if size < 0:                                          # :138
        return None
    pixels = np.zeros((height, width), dtype=np.uint8)    # :139
    if fill == FILL_WHITE:                                # :142
        pixels[...] = 255                                 # :143-144
    elif fill == FILL_BLACK:                              # :146
        pass                                              # :147 — the array is already zero
    elif fill == FILL_RAMP:                               # :148
        pixels[...] = _byte_ramp(width)                   # :149-157
    elif fill == FILL_NOISE:                              # :159
        pixels = _fill_noise_byte(pixels)                 # :160
    imp = ImagePlus(title, pixels)                        # :163
    if slices > 1:                                        # :164
        ok = create_stack(imp, pixels, slices, GRAY8_TYPE, options)   # :165
        if not ok:                                        # :166
            imp = None
    return imp                                            # :168


def _byte_ramp(width: int) -> np.ndarray:
    """`:149-157` — one row computed, then copied into every row.

        byte[] ramp = new byte[width];
        for (int i=0; i<width; i++) ramp[i] = (byte)((i*256.0)/width);
        for (y) for (x) pixels[offset++] = ramp[x];

    The two loops are one broadcast here. `(byte)` of a double is a Java narrowing to `int`
    and then to `byte`, so `float_processor.java_int` first and `& 0xFF` after — which for
    this expression's non-negative, in-range values is the same as a plain truncation, and is
    written as the cast anyway because that is what the line says.
    """
    i = np.arange(width, dtype=np.float64)
    return (float_processor.java_int(i * 256.0 / width) & 0xFF).astype(np.uint8)


def _fill_noise_byte(pixels: np.ndarray) -> np.ndarray:
    """fillNoiseByte, NewImage.java:171-174 — `ip.add(127); ip.noise(31);`

    Two calls and two facts. `add` on a `ByteProcessor` is `ImageProcessor`'s **LUT** path
    (see `image_processor.process_table`), and `noise` is a rejection loop round the 127 this
    just wrote — so the distribution is a Gaussian truncated at 0 and 255 rather than clipped,
    and 127 is chosen so that 31 is about four sigma from either end.
    """
    return byte_processor.noise(byte_processor.add(pixels, 127), 31)   # :172-173


def create_short_image(title, width, height, slices, options) -> "ImagePlus | None":
    """createShortImage, NewImage.java:274-307 — 16-bit, and **white is an inverted LUT**.

        case FILL_WHITE: case FILL_BLACK: break;
        case FILL_RAMP:  ramp[i] = (short)(((i*65536.0)/width)+0.5);
        case FILL_NOISE: fillNoiseShort(ip);
        if (fill==FILL_WHITE) ip.invertLut();
        …
        imp.getProcessor().setMinAndMax(0, 65535);

    Three things a reading gets wrong here and a measurement does not.

    * **White and black share a `break`.** Both leave the pixels at zero; what makes one white
      is the `invertLut()` two lines down. So a 16-bit white image's stack digest is
      *identical* to a black one's and only its palette differs — which is what the
      reference's `invlut` and `palette` columns are for.
    * **The ramp rounds where the byte ramp truncates.** `+0.5` before the `(short)`, so width
      4 gives `0,16384,32768,49152` and the arithmetic is not the byte version scaled up.
    * **`setMinAndMax(0, 65535)` is unconditional.** Every 16-bit new image reports 0..65535,
      including a noise fill whose own `resetMinAndMax` has just scanned real values — so
      `short_processor.noise`'s returned range is computed and then thrown away, and this is
      the line that throws it.

    And `:303-305` is the null dereference the module docstring describes: the range is pushed
    **after** the `if (!ok) imp = null`, so a memory refusal raises here rather than returning.
    """
    fill = get_fill(options)                              # :275
    size = get_size(width, height)                        # :276
    if size < 0:                                          # :277
        return None
    pixels = np.zeros((height, width), dtype=np.uint16)   # :278
    if fill in (FILL_WHITE, FILL_BLACK):                  # :281-282
        pass                                              # both leave the pixels at zero
    elif fill == FILL_RAMP:                               # :283
        pixels[...] = _short_ramp(width)                  # :284-293
    elif fill == FILL_NOISE:                              # :294
        # `short_processor.noise`'s second return value is `resetMinAndMax`'s scan (`:1199`),
        # and `:305` below overwrites it on every path — so it is dropped here, named in
        # `new-image.md` §4, and asserted nowhere because no reference column can see it.
        pixels = _fill_noise_short(pixels)[0]             # :295
    imp = ImagePlus(title, pixels)                        # :300
    if fill == FILL_WHITE:                                # :298
        # `:298-299` runs **before** the `new ImagePlus`, on the processor. PyFiji has no
        # processor object, so the palette is installed on the image — which is the same
        # store (`ImagePlus._color_model` is seeded from `luts[0]`) and the same moment,
        # because nothing between the two lines reads a colour model.
        imp.luts[0] = image_processor.invert_lut(imp.luts[0])          # :299
        imp.color_model = imp.luts[0]
    if slices > 1:                                        # :301
        ok = create_stack(imp, pixels, slices, GRAY16_TYPE, options)   # :302
        if not ok:                                        # :303
            imp = None
    # **:305, and it is outside the guard above.** ij1 throws NullPointerException here on a
    # memory refusal; Python raises AttributeError, for the same reason at the same line.
    imp.set_display_range(0, 65535)                       # :305
    return imp                                            # :306


def _short_ramp(width: int) -> np.ndarray:
    """`:284-293` — `(short)(((i*65536.0)/width)+0.5)`, so it **rounds**.

    The `+0.5` inside the cast is round-half-up for these non-negative values, and it is the
    one place the four ramps disagree about more than their scale: byte truncates, short
    rounds, float divides exactly and RGB truncates through a `(byte)`. `(short)` is a Java
    narrowing, so the low sixteen bits.
    """
    i = np.arange(width, dtype=np.float64)
    return (float_processor.java_int(i * 65536.0 / width + 0.5) & 0xFFFF).astype(np.uint16)


def _fill_noise_short(pixels: np.ndarray):
    """fillNoiseShort, NewImage.java:309-312 — `ip.add(32767); ip.noise(7940);`

    `add` here is **ShortProcessor's own**, because `ShortProcessor` redeclares it (`:600`) to
    escape `ImageProcessor`'s private 8-bit `process`; see `image_processor.process_table`.
    7940 is about a quarter of 32767, so the rejection loop almost never fires — the opposite
    end of the same trade the byte fill's 31-from-127 makes.
    """
    return short_processor.noise(short_processor.add(pixels, 32767), 7940)   # :310-311


def create_float_image(title, width, height, slices, options) -> "ImagePlus | None":
    """createFloatImage, NewImage.java:322-356 — 32-bit, and **the one fill that keeps its own
    range**.

        case FILL_WHITE: case FILL_BLACK: break;
        case FILL_RAMP:  ramp[i] = (float)((i*1.0)/width);
        case FILL_NOISE: fillNoiseFloat(ip);
        if (fill==FILL_WHITE) ip.invertLut();
        …
        if (fill!=FILL_NOISE) imp.getProcessor().setMinAndMax(0.0, 1.0);

    The `if (fill!=FILL_NOISE)` at `:353` is the difference from `createShortImage`, whose
    equivalent line is unconditional — and it is what makes a 32-bit noise fill the only new
    image in ij1 that reports a range derived from its pixels. Measured: every other 32-bit row
    of the reference reads `0/1` and the noise rows read things like
    `-2.0202746391296387/2.2163100242614746`.

    The ramp runs 0..1 exclusive rather than 0..65535, so width 4 gives `0,0.25,0.5,0.75` — and
    `(float)((i*1.0)/width)` is a double divide narrowed once, not a float divide.

    `:351-354` is the second null dereference: like the short creator, the range is pushed
    after the `if (!ok) imp = null`.
    """
    fill = get_fill(options)                              # :323
    size = get_size(width, height)                        # :324
    if size < 0:                                          # :325
        return None
    pixels = np.zeros((height, width), dtype=np.float32)  # :326
    if fill in (FILL_WHITE, FILL_BLACK):                  # :329-330
        pass
    elif fill == FILL_RAMP:                               # :331
        pixels[...] = _float_ramp(width)                  # :332-341
    elif fill == FILL_NOISE:                              # :342
        pixels, _ = float_processor.noise(pixels, 1)      # :343 — fillNoiseFloat, :358-360
    imp = ImagePlus(title, pixels)                        # :348
    if fill == FILL_WHITE:                                # :346
        imp.luts[0] = image_processor.invert_lut(imp.luts[0])          # :347
        imp.color_model = imp.luts[0]
    if slices > 1:                                        # :349
        ok = create_stack(imp, pixels, slices, GRAY32_TYPE, options)   # :350
        if not ok:                                        # :351
            imp = None
    if fill != FILL_NOISE:                                # :353
        # Outside the null guard, exactly as `:305` is — so this raises on a memory refusal
        # for every fill **except** noise, where the guard skips the only dereference and the
        # null is returned. The 32-bit creator therefore throws or returns null **depending on
        # the fill**, which no other creator does.
        imp.set_display_range(0.0, 1.0)                   # :354
    return imp                                            # :355


def _float_ramp(width: int) -> np.ndarray:
    """`:332-341` — `(float)((i*1.0)/width)`, a double divide narrowed once.

    `i*1.0` is the widening; the division is in double and only the store is float32. Doing it
    in float32 throughout would differ wherever `i/width` is not exactly representable, which
    is most widths — #88's caution about reading the type of every subexpression.
    """
    i = np.arange(width, dtype=np.float64)
    return float_processor.java_float(i * 1.0 / width)


def create_rgb_image(title, width, height, slices, options) -> "ImagePlus | None":
    """createRGBImage, NewImage.java:176-214 — 24-bit, and **black is not zero**.

        case FILL_WHITE: pixels[i] = -1;
        case FILL_BLACK: pixels[i] = 0xff000000;
        case FILL_RAMP:  r = g = b = (byte)((i*256.0)/width);
                         ramp[i] = 0xff000000 | ((r<<16)&0xff0000) | ((g<<8)&0xff00) | (b&0xff);
        case FILL_NOISE: fillNoiseRGB(ip, true);

    **The `(byte)` cast and the three masks are one clamp written twice**, and #93's mutation
    pass is what established that rather than a reading. `r`, `g` and `b` are declared `int` and
    assigned a `(byte)` cast, so for `(i*256.0)/width >= 128` they go **negative**, and the masks
    put them back. Removing the cast survives — because then the values are already 0..255 and
    the masks have nothing to do. Removing the **red** mask survives too, for a different reason:
    the bits it would let through are 24-31, which the `0xff000000` in front has already set. So
    of the four lines, **two are redundant in the original**: the cast is redundant given the
    masks, and the red mask is redundant given the alpha. The green and blue masks are the
    load-bearing pair — dropping either smears sign bits into the neighbouring channel at every
    width above 1.

    Kept all four, because ij1 wrote them and a reader following a citation must land somewhere
    true (`CONTEXT.md`'s note on #68). **Not** asserted individually, for the same reason: a test
    that pinned the red mask would pass, name the wrong cause, and survive the mutation that
    matters. What is asserted is the packed value, over seven widths — width 4 gives
    `0xff000000, 0xff404040, 0xff808080, 0xffc0c0c0`, and the third and fourth are where the
    green and blue masks show.

    **And `FILL_NOISE` leaves the alpha byte at zero**, because it never runs the
    `0xff000000` loop and `fillNoiseRGB` writes channels 1, 2 and 3 through `setChannel`,
    which masks one byte and preserves the rest. So an RGB noise plane is fully transparent
    where an RGB black plane is fully opaque — measured, the `bd=24 fill=NOISE` rows'
    first-row values are all below `0x01000000`.

    No display range is pushed: `ColorProcessor.java:18`'s `int min=0, max=255` field
    initialiser answers for every RGB image, which is why this creator has nothing after its
    `if (!ok)` and therefore no null dereference.
    """
    fill = get_fill(options)                              # :177
    size = get_size(width, height)                        # :178
    if size < 0:                                          # :179
        return None
    pixels = np.zeros((height, width), dtype=np.uint32)   # :180
    if fill == FILL_WHITE:                                # :183
        pixels[...] = np.uint32(0xFFFFFFFF)               # :184-185 — `-1` as an int
    elif fill == FILL_BLACK:                              # :187
        pixels[...] = np.uint32(0xFF000000)               # :188-189
    elif fill == FILL_RAMP:                               # :191
        pixels[...] = _rgb_ramp(width)                    # :192-202
    elif fill == FILL_NOISE:                              # :204
        pixels = _fill_noise_rgb(pixels)                  # :205
    imp = ImagePlus(title, pixels)                        # :208
    if slices > 1:                                        # :209
        ok = create_stack(imp, pixels, slices, RGB_TYPE, options)      # :210
        if not ok:                                        # :211
            imp = None
    return imp                                            # :213


def _rgb_ramp(width: int) -> np.ndarray:
    """`:192-202` — one grey ramp packed into all three channels, through a `(byte)`.

    `r = g = b = (byte)((i*256.0)/width)` is a chain assignment whose value is the `byte`, so
    all three ints hold the same **sign-extended** value; the three masks then extract the low
    eight bits of each. Written here as the mask arithmetic rather than as `& 0xFF` once,
    because the equivalence is a property of the masks and not of the cast.
    """
    i = np.arange(width, dtype=np.float64)
    signed = (float_processor.java_int(i * 256.0 / width)
              .astype(np.int8).astype(np.int64))          # the `(byte)` cast, sign and all
    return (np.uint32(0xFF000000)
            | ((signed << 16) & 0xFF0000).astype(np.uint32)
            | ((signed << 8) & 0xFF00).astype(np.uint32)
            | (signed & 0xFF).astype(np.uint32))          # :196


def _fill_noise_rgb(pixels: np.ndarray) -> np.ndarray:
    """fillNoiseRGB, NewImage.java:248-263 — **three ByteProcessors, and the order matters**.

        rr.add(127); gg.add(127); bb.add(127);
        rr.noise(31); gg.noise(31); bb.noise(31);
        ip.setChannel(1,rr); ip.setChannel(2,gg); ip.setChannel(3,bb);

    All three `add`s happen before any `noise`, and **that ordering is inert** — `add` draws
    nothing, so interleaving them changes no answer and a mutant that does survives. What is not
    inert is the order of the three `noise` calls: all three draw from the **same** static
    generator, only the first sees a seed, and the other two continue the stream. So a
    transcription that seeded per channel would agree with ij1 on red and disagree on green and
    blue. Written in ij1's order anyway, with the redundancy named rather than collapsed.

    The `sp` argument is `IJ.showProgress` at seven points (`:254-261`) and is `true` from
    this caller. Progress is not part of an observable here — `IJ.show_progress` exists and
    nothing reads it back — so the calls are omitted rather than stubbed, and this sentence is
    the record of the omission.
    """
    height, width = pixels.shape
    zeros = np.zeros((height, width), dtype=np.uint8)
    rr = byte_processor.add(zeros, 127)                   # :255
    gg = byte_processor.add(zeros, 127)                   # :256
    bb = byte_processor.add(zeros, 127)                   # :257
    rr = byte_processor.noise(rr, 31)                     # :258
    gg = byte_processor.noise(gg, 31)                     # :259
    bb = byte_processor.noise(bb, 31)                     # :260
    out = color_processor.set_channel(pixels, 1, rr)      # :262
    out = color_processor.set_channel(out, 2, gg)
    return color_processor.set_channel(out, 3, bb)


def create_int_image(title, width, height, slices, options) -> "ImagePlus | None":
    """createIntImage, NewImage.java:216-246 — signed 32-bit, and **only two fills do anything**.

        switch (fill) {
            case FILL_RAMP:  … Integer.MIN_VALUE + i*inc …
            case FILL_NOISE: fillNoiseInt(new IntProcessor(width,height,pixels));
        }

    There is no `FILL_WHITE` and no `FILL_BLACK` arm, so both fall through the switch and leave
    the pixels at **zero** — where an RGB white is `-1` and an RGB black is `0xff000000`. Two
    of ij1's four fill names therefore mean *nothing at all* here, which is measured rather
    than inferred: the reference's `signed` group has identical digests for `WHITE`, `BLACK`
    and `OLD_WHITE`.

    **The ramp spans the whole signed range.** `inc = (MAX - MIN)/width` in double, then
    `(int)(MIN + i*inc)` — so width 4 gives `-2147483648, -1073741824, 0, 1073741823`, and the
    last is `MAX-…` short of `MAX` because the increment is a double the cast truncates.

    **The noise arm cannot be seeded *from ij1's door*.** `fillNoiseInt` (`:265-271`) builds
    `new Random()` rather than using `ImageProcessor`'s static, so `setRandomSeed` does not
    reach it and two runs of the same call differ — measured, and the reason those rows carry
    `UNSEEDABLE` in `docs/wayfinder/new-image-reference.tsv`, where the pixels of a signed-int
    noise image are still not compared. **That is a fact about the stream's seed, not about
    the arithmetic**, which is what the refusal that used to stand here mistook it for: the
    draw count, the `std` and the `(int)` narrowing are all fixed, so `fill_noise_int` below
    transcribes them and takes an optional `seed` **a test** may pass to pin them against
    `java.util.Random`. Production calls pass none and get `new Random()`'s arbitrary state.

    **`createStack` is called with `RGB` and not with a type of its own** (`:242`), which is
    what routes the `signedInt` flag through `stack.setOptions("32-bit int")` — see
    `image_stack.set_options`, and note that a single-plane image never reaches it.
    """
    fill = get_fill(options)                              # :217
    size = get_size(width, height)                        # :218
    if size < 0:                                          # :219
        return None
    pixels = np.zeros((height, width), dtype=np.uint32)   # :220
    if fill == FILL_RAMP:                                 # :223
        pixels[...] = _int_ramp(width)                    # :224-233
    elif fill == FILL_NOISE:                              # :236-238
        pixels[...] = (fill_noise_int(width, height).astype(np.int64)
                       & 0xFFFFFFFF).astype(np.uint32)
    # `IntProcessor(width,height,pixels)` calls `makeDefaultColorModel()` (`IntProcessor:20`),
    # so a signed-int image carries the **grey ramp** where a `ColorProcessor` carries a
    # `DirectColorModel` and no palette at all. PyFiji's default is that grey ramp already;
    # `signed_int` below is what records which of the two this is.
    imp = ImagePlus(title, pixels)                        # :240
    imp.signed_int = True
    if slices > 1:                                        # :241
        ok = create_stack(imp, pixels, slices, RGB_TYPE, options)      # :242
        if not ok:                                        # :243
            imp = None
    return imp                                            # :245


def _int_ramp(width: int) -> np.ndarray:
    """`:224-233` — `Integer.MIN_VALUE + i*inc` with `inc` a double.

        double inc = ((double)Integer.MAX_VALUE - (double)Integer.MIN_VALUE)/width;
        ramp[i] = (int)((double)Integer.MIN_VALUE + i*inc);

    Both ends widened to double before subtracting, so `inc` is `4294967295.0/width` and not
    an int overflow. The `(int)` cast then truncates toward zero, which is why the last entry
    falls short of `Integer.MAX_VALUE` rather than reaching it.
    """
    inc = (float(float_processor.INT_MAX) - float(float_processor.INT_MIN)) / width   # :225
    i = np.arange(width, dtype=np.float64)
    signed = float_processor.java_int(float(float_processor.INT_MIN) + i * inc)       # :227
    return (signed & 0xFFFFFFFF).astype(np.uint32)


def fill_noise_int(width: int, height: int, *, seed: int | None = None) -> np.ndarray:
    """fillNoiseInt, NewImage.java:265-271 — one `new Random()`, `n` draws, a `(int)` cast.

        Random rnd = new Random();
        int n = ip.getPixelCount();
        double std = ((double)Integer.MAX_VALUE - (double)Integer.MIN_VALUE)*0.12;
        for (int i=0; i<n; i++)
            ip.set(i, (int)(rnd.nextGaussian()*std));

    Three facts and one non-fact.

    * **The generator is local.** `new Random()` (`:266`) is not `ImageProcessor`'s static, so
      `ImageProcessor.setRandomSeed` cannot reach it and two runs of `File ▸ New ▸ Image...`
      with `32-bit (signed int)` + `Noise` differ. `seed` here is **a test's door and not
      ij1's**: it is keyword-only, defaults to `None`, and `None` is `new Random()` —
      `java_random.Random()`'s own arbitrary state. Passing one pins the stream against
      `java.util.Random(seed)`, which is how the arithmetic below is checked at all.
    * **`std` is the whole signed span times 0.12** (`:268`), both ends widened to `double`
      before subtracting exactly as `:225`'s ramp does, so it is `4294967295.0*0.12` and not
      `4294967294.0*0.12` and not an int overflow.
    * **The cast is Java's `d2i` and not numpy's** (`:270`): NaN to 0, out of range saturating
      at `Integer.MIN_VALUE`/`MAX_VALUE` rather than wrapping, truncation toward zero. A
      gaussian beyond ±4.1665 saturates, which happens roughly once in thirty thousand pixels
      — rare enough to miss by sampling and certain in a megapixel plane, which is why it goes
      through `float_processor.java_int` rather than `astype`.
    * The non-fact: `ip.set(i, …)` walks **`i` in raster order** over `getPixelCount()`
      (`:267`, `:269`), so pixel `(y, x)` is draw `y*width + x` and the reshape is the whole of
      the index arithmetic. There is no roi and no mask here, unlike `ByteProcessor.noise`.
    """
    rnd = java_random.Random(seed)                        # :266
    n = width * height                                    # :267 — ip.getPixelCount()
    std = ((float(float_processor.INT_MAX)
            - float(float_processor.INT_MIN)) * 0.12)     # :268
    draws = np.empty(n, dtype=np.float64)
    for i in range(n):                                    # :269
        draws[i] = rnd.next_gaussian() * std              # :270
    return float_processor.java_int(draws).astype(np.int32).reshape((height, width))


# ---------------------------------------------------------------------------
# createStack, and the memory check nothing but `IJ.createImage(title,type,…)` turns on.
# ---------------------------------------------------------------------------

#: `:43-46` — the bytes a pixel of each `NewImage` type occupies. RGB and GRAY32 are both 4,
#: which is why an RGB stack's memory estimate matches a float one's.
BYTES_PER_PIXEL = {GRAY8_TYPE: 1, GRAY16_TYPE: 2, GRAY32_TYPE: 4, RGB_TYPE: 4}


def create_stack(imp, first_plane, n_slices, ntype, options) -> bool:
    """createStack, NewImage.java:39-124 — **and slice 1 is the only one that is filled**.

        stack.addSlice(null, ip);                                  // :81
        for (int i=2; i<=nSlices; i++) {
            Object pixels2 = null;
            switch (type) { case GRAY8: pixels2 = new byte[width*height]; … }
            if (fill==FILL_NOISE) fillNoise…(new …Processor(w,h,pixels2));
            if (fill==FILL_WHITE||fill==FILL_RAMP)
                System.arraycopy(ip.getPixels(), 0, pixels2, 0, width*height);
            stack.addSlice(null, pixels2);
            if (IJ.escapePressed()) {IJ.beep(); break;};
        }
        …
        if (stack.size()>1) imp.setStack(null, stack);
        return true;

    Four things, and each one is a row of the reference that would otherwise agree by accident.

    * **The copy is conditional.** Only `FILL_WHITE` and `FILL_RAMP` copy slice 1 forward;
      `FILL_BLACK` leaves every other slice a fresh zeroed array. For three bit depths that is
      invisible because black *is* zero — and for RGB it is not, because RGB black is
      `0xff000000`. So slice 1 of a black RGB stack is opaque and every other slice is
      transparent, which is the fact `image_stack.create` has carried since #88.
    * **Noise is drawn per slice, before the copy.** So a noise stack's slices all differ, and
      the shared generator's position after the call depends on how many slices were asked
      for — which is why every reference row seeds rather than relying on order.
    * **The escape check is after the add**, so a stack always gains at least slice 2 before
      it can be interrupted.
    * **`if (stack.size()>1)`** guards the `setStack`, and **no input here can falsify it.** The
      loop runs only for `nSlices>1` and appends before it checks the escape, so the list always
      holds at least two — the guard's other arm is reachable only after `trim()` has cut a
      stack to one slice or none, which is the `OutOfMemoryError` path PyFiji does not have. A
      mutant relaxing it to `>= 1` survives, and the input that would kill it is a trimmed
      stack: stated as a threshold rather than as *"cannot fire"*, which is `CONTEXT.md`'s
      thirty-third caution.

    `size_threshold`, `big_stack` and `inc` are the progress-reporting half and **nothing reads
    them back**: `IJ.show_status` and `IJ.show_progress_index` have no observable in this
    reference, so a mutant swapping the noise threshold for the plain one survives. Transcribed
    because ij1 has them and because a progress line is user-visible in Fiji; named here because
    a reader who tested them would be asserting the harness.

    Returns `True` on success and `False` **only** from the memory check. The
    `catch(OutOfMemoryError)` path returns `True` with a short stack, which is a declared
    divergence here: there is no JVM heap to exhaust.
    """
    fill = get_fill(options)                              # :40
    width, height = imp.width, imp.height                 # :41-42
    bytes_per_pixel = BYTES_PER_PIXEL[ntype]              # :43-45
    size = width * height * n_slices * bytes_per_pixel    # :46
    # `fill==FILL_NOISE?10:250`, so a noise stack calls itself big ten times sooner — because
    # the fill is slow rather than because it is large.
    size_threshold = 10 if fill == FILL_NOISE else 250    # :47
    big_stack = size // (1024 * 1024) >= size_threshold   # :48
    size2 = f"{size // (1024 * 1024)}MB ({width}x{height}x{n_slices})"    # :49
    if options & CHECK_AVAILABLE_MEMORY:                  # :50
        if not _enough_memory(size, size2):
            return False                                  # :67
    slices = [np.asarray(first_plane)]                    # :71, :81 — addSlice(null, ip)
    signed_int = bool(options & SIGNED_INT)               # :72
    inc = n_slices // 40                                  # :75
    if inc < 1:                                           # :76
        inc = 1
    if big_stack:                                         # :77
        IJ.show_status(f"Allocating {size2}. Press 'Esc' to abort.")   # :78
    IJ.reset_escape()                                     # :79
    dtype = np.asarray(first_plane).dtype
    for i in range(2, n_slices + 1):                      # :82
        if (i % inc) == 0 and big_stack:                  # :83
            IJ.show_progress_index(i, n_slices)           # :84
        pixels2 = np.zeros((height, width), dtype=dtype)  # :86-107 — the four `new …[]`
        if fill == FILL_NOISE:                            # :88, :92, :96, :100
            pixels2 = _noise_for(ntype, pixels2, signed_int)
        if fill in (FILL_WHITE, FILL_RAMP):               # :108
            pixels2 = np.array(first_plane, copy=True)    # :109 — System.arraycopy
        slices.append(pixels2)                            # :110
        if IJ.escape_pressed():                           # :111
            IJ.beep()
            break
    IJ.show_status("")                                    # :118
    if big_stack:                                         # :119
        IJ.show_progress_index(n_slices, n_slices)        # :120
    if len(slices) > 1:                                   # :121
        imp.set_stack(None, np.stack(slices))             # :122
        if ntype == RGB_TYPE and signed_int:              # :73-74
            # **ij1 sets this on the empty stack at `:73-74`, before any slice is added**;
            # PyFiji has no stack until `set_stack` builds one, so the call moves here. Nothing
            # between the two points reads the flag — its only reader is
            # `ImageStack.getProcessor:320-323`, choosing `IntProcessor` over `ColorProcessor`
            # — so the two orders are observationally identical, and saying so is cheaper than
            # a stack object that exists only to carry a boolean.
            #
            # It is reached only for `slices>1`, which is why a single-plane signed-int image's
            # stack answers **false**: measured, in the reference's `signedint` column.
            image_stack.stack_of(imp).set_options("32-bit int")
    return True                                           # :123


def _noise_for(ntype, pixels2, signed_int):
    """`:88-105`'s four `fillNoise…` calls, on a **fresh** processor per slice.

    Each arm wraps the new zeroed array in a processor of the right class and noises it, so
    slice *n* is drawn from the generator's state after slice *n-1* — the shared static is
    what makes the slices differ. The RGB arm forks on `signedInt` (`:101-104`), and the
    `IntProcessor` half of that fork is the one whose generator is **not** the shared static:
    `fill_noise_int` builds a fresh `new Random()` per call (`:266`), so a signed-int noise
    stack's slices differ because each draw differs and not because one stream is advancing.
    """
    if ntype == GRAY8_TYPE:                               # :87-89
        return _fill_noise_byte(pixels2)
    if ntype == GRAY16_TYPE:                              # :91-93
        return _fill_noise_short(pixels2)[0]
    if ntype == GRAY32_TYPE:                              # :95-97
        return float_processor.noise(pixels2, 1)[0]
    if signed_int:                                        # :101-102
        height, width = np.asarray(pixels2).shape
        return (fill_noise_int(width, height).astype(np.int64)
                & 0xFFFFFFFF).astype(pixels2.dtype)
    return _fill_noise_rgb(pixels2)                       # :104


def _enough_memory(size: int, size2: str) -> bool:
    """`:50-70`, the `CHECK_AVAILABLE_MEMORY` arm — **gc once, then ask again**.

        long max = IJ.maxMemory();
        if (max>0) {
            long available = max - IJ.currentMemory();
            if (size>available) System.gc();
            available = max - IJ.currentMemory();          // re-read after the gc
            if (size>available) { IJ.error("Insufficient Memory", …); return false; }
        }

    `if (max>0)` means a platform that cannot report a ceiling **skips the check entirely**,
    which is the same `max>0` guard `IJ.freeMemory` uses before printing a percentage.

    **A declared divergence in the numbers, not in the rule.** `IJ.max_memory` here reports
    physical RAM rather than a `-Xmx`, because Python has no heap ceiling — its own docstring
    says so — and `IJ.current_memory` reports the process's resident set. So the arithmetic is
    ij1's and the two inputs are not, and the reference's `mem` group is evidence about the
    *rule* firing rather than about where it fires. Its committed message has every run of
    digits masked for exactly that reason: the numbers are one desktop's.

    There is no `gc()` to call. CPython's collector runs on refcount drops and
    `gc.collect()` would only chase cycles, so the second reading is taken without one and
    the omission is named here rather than stubbed — a `gc.collect()` would be a line
    claiming a mechanism it does not implement (`CONTEXT.md`'s twelfth caution).
    """
    from pyfiji.ij1 import ij

    max_bytes = ij.max_memory()                           # :51
    if max_bytes <= 0:                                    # :52
        return True
    available = max_bytes - ij.current_memory()           # :53-54
    if size > available:                                  # :55
        pass                                              # :56 — System.gc(), see above
    available = max_bytes - ij.current_memory()           # :57-58
    if size > available:                                  # :59
        IJ.error("Insufficient Memory",
                 "There is not enough free memory to allocate a \n"
                 + size2 + " stack.\n \n"
                 + f"Memory available: {available // (1024 * 1024)}MB\n"
                 + f"Memory in use: {ij.free_memory()}\n \n"
                 + 'More information can be found in the "Memory"\n'
                 + "sections of the ImageJ installation notes at\n"
                 + f'"{ij.URL2}/docs/install/".')          # :60-66
        return False                                      # :67
    return True


def create_image(title, width, height, n_slices, bit_depth, options) -> "ImagePlus | None":
    """createImage, NewImage.java:385-400 — the switch every door funnels through.

        case 8:  createByteImage …
        case 16: createShortImage …
        case 32: createFloatImage …
        case 24: (options&SIGNED_INT)!=0 ? createIntImage : createRGBImage
        default: throw new IllegalArgumentException("Invalid bitDepth: "+bitDepth);

    **Five creators behind four numbers**, with 24 forking on a flag — so `bitDepth` alone
    does not name the creator, which is the reason `create_int_image` is not reachable by any
    bit depth of its own.

    The `default` **throws** where every other failure returns null: an unmeasurable size is a
    logged error and a null (`get_size`), a memory refusal is a null or a
    `NullPointerException` depending on the creator, and a bad bit depth is an
    `IllegalArgumentException`. Three failure shapes in one method, measured over seven bad
    depths in the reference's `odd` group.
    """
    if bit_depth == 8:                                    # :388
        return create_byte_image(title, width, height, n_slices, options)
    if bit_depth == 16:                                   # :389
        return create_short_image(title, width, height, n_slices, options)
    if bit_depth == 32:                                   # :390
        return create_float_image(title, width, height, n_slices, options)
    if bit_depth == 24:                                   # :391
        if options & SIGNED_INT:                          # :392
            return create_int_image(title, width, height, n_slices, options)   # :393
        return create_rgb_image(title, width, height, n_slices, options)       # :395
    raise ValueError(f"Invalid bitDepth: {bit_depth}")     # :397


def open_image_window(title, width, height, n_slices, ntype, options):
    """open, NewImage.java:371-383 — `createImage`, then **show**.

        int bitDepth = 8;
        if (type==GRAY16) bitDepth = 16; else if (type==GRAY32) bitDepth = 32;
        else if (type==RGB) bitDepth = 24;
        long startTime = System.currentTimeMillis();
        ImagePlus imp = createImage(title, width, height, nSlices, bitDepth, options);
        if (imp!=null) {
            WindowManager.checkForDuplicateName = true;
            imp.show();
            IJ.showStatus(IJ.d2s(…, 2)+" seconds");
        }

    **Built, and it replaced a refusal whose reason was wrong.** The refusal said
    `WindowManager.checkForDuplicateName` was *"a static nothing resets"* and that the first
    `File ▸ New ▸ Image...` of a session would rename every later window. Reading
    `WindowManager.java:319-326` instead of reasoning about it says the opposite: the flag is
    cleared at `:325`, **outside** the `if`, by the next image added. It is a one-shot, the
    mechanism was three lines rather than a subsystem, and `window_manager` already had the
    unique-name grammar #94 measured. `measuring.md` §2's rule — *measure values, read rules* —
    is exactly the rule that was broken: this was a rule, and it was guessed.

    So what remains here is ij1's own three lines, and the interesting one is still the flag:
    it makes the *next* image added uniquify a title that collides, and `imp.show()` is what
    adds one. In batch mode `show()` returns before any window exists
    (`ImagePlus:496-502`), so the flag stays armed and the next *shown* image spends it —
    ij1's behaviour, not a divergence, and asserted in `window_manager`.

    **The elapsed-time status line is quantised to whole milliseconds**, because
    `System.currentTimeMillis()` is a long: ij1 divides an integer count of milliseconds by
    1000.0 and hands that to `d2s(…, 2)`. Written the same way rather than as a float
    subtraction, so the two decimal places round off the same value.
    """
    # `ij` for the module-level `d2s` (a `DecimalFormat`, not a method on `IJ`), the same
    # two-name import `_enough_memory` uses for `max_memory`.
    from pyfiji.ij1 import ij
    from pyfiji.ij1.window_manager import WindowManager

    bit_depth = 8                                         # :372
    if ntype == GRAY16_TYPE:                              # :373
        bit_depth = 16
    elif ntype == GRAY32_TYPE:                            # :374
        bit_depth = 32
    elif ntype == RGB_TYPE:                               # :375
        bit_depth = 24
    # `:376`. Whole milliseconds, as `System.currentTimeMillis()` gives them — see the docstring.
    start_millis = int(time.time() * 1000)                # :376
    imp = create_image(title, width, height, n_slices, bit_depth, options)     # :377
    if imp is None:                                       # :378
        # ij1 is `void` and simply falls out of the `if`; the image is returned here so a
        # caller can assert what was opened, which `openImage` above already relied on.
        return None
    WindowManager.check_for_duplicate_name = True          # :379
    imp.show()                                            # :380
    IJ.show_status(ij.d2s((int(time.time() * 1000) - start_millis) / 1000.0, 2)
                   + " seconds")                          # :381
    return imp


# ---------------------------------------------------------------------------
# The dialog, and the five statics it reads and writes.
# ---------------------------------------------------------------------------

#: `:25-30` — the six statics, held in a module dict rather than as module globals so that a
#: test can save and restore the whole set in one line and `savePreferences` can read them by
#: key. ij1's are `private static` fields of the class; the dict is the same lifetime and the
#: same visibility, and it is what makes the drift between a preference and a session value
#: legible: the *keys* are `prefs`' and the *values* are this session's.
#:
#: **All five numeric defaults come out of the file at class-load** and cannot be re-read (see
#: `prefs.NEW_TYPE`'s block comment), so this dict is populated once, from `prefs.get`, at
#: import — which is `NewImage`'s own timing. `name` is not a preference at all: `:25` is a
#: plain `private static String name = "Untitled"`, so it resets on every launch where the
#: other five persist.
STATICS = {
    "name": "Untitled",                                   # :25
    "width": None,
    "height": None,
    "slices": None,
    "type": None,
    "fill": None,
}


def _load_statics() -> None:
    """`:26-30`'s five `Prefs.getInt` field initialisers, run once.

    Separate from the dict above so that a test can put the statics back where it found them,
    and so that the *reading* is a call rather than an import side effect nobody can repeat.
    ij1 cannot repeat it — the fields initialise when the class loads and never again — which
    is why `prefs.NEW_TYPE.timing` is `CLASS_LOAD` and why `File ▸ New ▸ Image...` in a running
    Fiji ignores an edit to `IJ_Prefs.txt`.
    """
    from pyfiji.ij1 import prefs

    STATICS["width"] = prefs.get(prefs.NEW_WIDTH)          # :26
    STATICS["height"] = prefs.get(prefs.NEW_HEIGHT)        # :27
    STATICS["slices"] = prefs.get(prefs.NEW_SLICES)        # :28
    STATICS["type"] = prefs.get(prefs.NEW_TYPE)            # :29
    STATICS["fill"] = prefs.get(prefs.NEW_FILL)            # :30


_load_statics()


def save_preferences(props: dict) -> None:
    """savePreferences, NewImage.java:458-464 — five `prefs.put`, called on quit.

        prefs.put(TYPE, Integer.toString(staticType));
        prefs.put(FILL, Integer.toString(staticFillWith));
        prefs.put(WIDTH, …); prefs.put(HEIGHT, …); prefs.put(SLICES, …);

    Reached from `Prefs.savePreferences` at `Prefs.java:520`, which is the live save site every
    one of the five `prefs.Key`s cites. **Every value is a string**, because `Properties` holds
    strings — so the round trip is `int -> decimal -> int` and a hand-edited `1.7` in the file
    comes back through `parse_int` and not through the double overload.

    ADR 0011 says PyFiji does not write the preferences file, so nothing calls this in the
    application; it exists because the *shape* of what would be written is a measurable thing
    (the reference's `prefs` row) and because a key with no live save site is a session
    variable wearing a preference's name (`CONTEXT.md`'s tenth caution). Keeping the writer
    is what lets `prefs.NEW_TYPE.persisted` be true honestly.
    """
    props[TYPE_KEY] = str(STATICS["type"])                 # :459
    props[FILL_KEY] = str(STATICS["fill"])                 # :460
    props[WIDTH_KEY] = str(STATICS["width"])               # :461
    props[HEIGHT_KEY] = str(STATICS["height"])             # :462
    props[SLICES_KEY] = str(STATICS["slices"])             # :463


class NewImage:
    """NewImage, NewImage.java:12-466 — the dialog half, which is the whole instance.

    `new NewImage()` is `openImage()` (`:35-37`), so the constructor *is* the command and the
    object exists only to carry the five `g*` fields between `showDialog` and `open`. PyFiji
    keeps them as instance attributes for the same reason and does the work in `open_image`,
    which `Commands.run("new")` calls — a constructor with side effects is ij1's shape and not
    one worth reproducing at a seam a test has to drive.
    """

    def __init__(self):
        # `:33` — `private int gwidth, gheight, gslices, gtype, gfill`, Java's implicit zeros.
        # They are read after `showDialog` returns false in exactly one case: never, because
        # `openImage` returns first. Zero-initialised anyway, because the reference reads them
        # on the rows where `showDialog` threw and records `0` for all five.
        self.gwidth = 0
        self.gheight = 0
        self.gslices = 0
        self.gtype = 0
        self.gfill = 0

    def show_dialog(self) -> bool:
        """showDialog, NewImage.java:402-445 — six fields, two clamps and an error.

            if (staticType<GRAY8|| staticType>RGB) staticType = GRAY8;
            if (staticFillWith<OLD_FILL_WHITE||staticFillWith>FILL_NOISE)
                staticFillWith = FILL_WHITE;
            GenericDialog gd = new GenericDialog("New Image...");
            gd.addStringField("Name:", name, 12);
            gd.addChoice("Type:", types, types[staticType]);
            gd.addChoice("Fill with:", fill, fill[staticFillWith]);
            gd.addNumericField("Width:", staticWidth, 0, 5, "pixels");
            gd.addNumericField("Height:", staticHeight, 0, 5, "pixels");
            gd.addNumericField("Slices:", staticSlices, 0, 5, "");
            gd.showDialog();
            if (gd.wasCanceled()) return false;
            …
            if (gslices<1) gslices = 1;
            if (gwidth<1 || gheight<1) { IJ.error("New Image", "Width and height must be >0");
                                         return false; }
            else { if (!IJ.isMacro()) { staticWidth = gwidth; … } return true; }

        **The two clamps are three lines apart and only one of them is safe.** `staticType`
        clamps to `GRAY8`, which is 0 and a legal index into a four-entry list. `staticFillWith`
        clamps to `FILL_WHITE`, which is **4** — and `fill` has four entries, so `fill[4]` at
        `:410` throws `ArrayIndexOutOfBoundsException` before the dialog is built. The static
        is left at 4, so every later open throws too, and `savePreferences` would write 4 into
        the file. Measured at -1, 4, 5 and 9 in `docs/wayfinder/new-image-dialog.tsv`.

        **The type parse is not the inverse of the list it was built from** (`:419-426`):
        `startsWith("8")`, `startsWith("16")`, `endsWith("RGB")||endsWith("rgb")`, else GRAY32.
        So `"32-bit"` reaches GRAY32 through the **else** rather than by being recognised, and
        the lowercase `rgb` arm cannot be produced by the dialog's own choice list at all —
        only by a macro options string. Both are rows.

        **`gfill` is the raw choice index**, from `getNextChoiceIndex` and not from a parse —
        so the `Fill with:` vocabulary is 0..3 where every other part of this file speaks
        `FILL_*`. `openImage` passes it on unchanged; `get_fill`'s zero alias is what reconciles
        them.

        **Three kinds of answer to bad input, in eight lines.** `slices<1` is clamped up to 1;
        `width<1` or `height<1` is an `IJ.error` and a false; a fractional field is
        **truncated** by `(int)gd.getNextNumber()`. So 0 slices is a one-plane image, 0 width is
        a refusal, and 7.9 is 7 — measured in the `clamp` and `truncate` groups.

        **`if (!IJ.isMacro())` guards the write-back** (`:436`), so a macro-driven new image
        does not move the dialog's remembered state and a clicked one does. The error path
        returns *before* the write-back, which is why a refused width leaves the previous
        width in place rather than storing the 0.
        """
        from pyfiji.ij1 import generic_dialog, prefs

        if STATICS["type"] < GRAY8_TYPE or STATICS["type"] > RGB_TYPE:     # :403
            STATICS["type"] = GRAY8_TYPE                                   # :404
        if STATICS["fill"] < OLD_FILL_WHITE or STATICS["fill"] > FILL_NOISE:   # :405
            # **This is the clamp that throws.** `FILL_WHITE` is 4 and `FILLS` has four
            # entries, so the `FILLS[...]` below raises `IndexError` where ij1 raises
            # `ArrayIndexOutOfBoundsException` — the same defect at the same line.
            STATICS["fill"] = FILL_WHITE                                   # :406
        gd = generic_dialog.GenericDialog("New Image...")                  # :407
        gd.add_string_field("Name:", STATICS["name"], 12)                  # :408
        gd.add_choice("Type:", TYPES, TYPES[STATICS["type"]])              # :409
        gd.add_choice("Fill with:", FILLS, FILLS[STATICS["fill"]])         # :410
        gd.add_numeric_field("Width:", STATICS["width"], 0, 5, "pixels")   # :411
        gd.add_numeric_field("Height:", STATICS["height"], 0, 5, "pixels")  # :412
        gd.add_numeric_field("Slices:", STATICS["slices"], 0, 5, "")       # :413
        gd.show_dialog()                                                   # :414
        if gd.was_canceled:                                                # :415
            return False                                                   # :416
        STATICS["name"] = gd.get_next_string()                             # :417
        s = gd.get_next_choice()                                           # :418
        if s.startswith("8"):                                              # :419
            self.gtype = GRAY8_TYPE                                        # :420
        elif s.startswith("16"):                                           # :421
            self.gtype = GRAY16_TYPE                                       # :422
        elif s.endswith("RGB") or s.endswith("rgb"):                       # :423
            self.gtype = RGB_TYPE                                          # :424
        else:                                                              # :425
            self.gtype = GRAY32_TYPE                                       # :426
        self.gfill = gd.get_next_choice_index()                            # :427
        self.gwidth = int(gd.get_next_number())                            # :428
        self.gheight = int(gd.get_next_number())                           # :429
        self.gslices = int(gd.get_next_number())                           # :430
        if self.gslices < 1:                                               # :431
            self.gslices = 1
        if self.gwidth < 1 or self.gheight < 1:                            # :432
            IJ.error("New Image", "Width and height must be >0")           # :433
            return False                                                   # :434
        if not IJ.is_macro():                                              # :436
            STATICS["width"] = self.gwidth                                 # :437
            STATICS["height"] = self.gheight                               # :438
            STATICS["slices"] = self.gslices                               # :439
            STATICS["type"] = self.gtype                                   # :440
            STATICS["fill"] = self.gfill                                   # :441
        return True                                                        # :443

    def open_image(self):
        """openImage, NewImage.java:447-455 — `showDialog`, then `open`.

            if (!showDialog()) return;
            try { open(name, gwidth, gheight, gslices, gtype, gfill); }
            catch(OutOfMemoryError e) { IJ.outOfMemory("New Image..."); }

        **`gfill` is passed where `open`'s signature says `options`** (`:451`), and that is the
        line the whole `OLD_FILL_WHITE` alias exists to make work: the argument is a raw choice
        index, 0..3, and `getFill` reads it as a three-bit options field. Two consequences the
        signature hides.

        * **The menu row never checks memory.** `CHECK_AVAILABLE_MEMORY` is bit 3 and a choice
          index cannot reach it, so a click that asks for more than the heap can hold gets
          `catch(OutOfMemoryError)` here rather than the *Insufficient Memory* dialog —
          which only `IJ.createImage(title,type,…)` can produce.
        * **The row can never sign an int.** `SIGNED_INT` is bit 4, so `createIntImage` is
          unreachable from the dialog whatever the user picks.

        The `catch` is a divergence for the reason `create_stack`'s is: there is no JVM heap
        and numpy raises `MemoryError`, which is not an `Error`. `IJ.outOfMemory` is itself
        absent (`ij.py`'s docstring says so, and it is one of `Undo`'s two reset sites), so the
        catch is named here rather than half-written.
        """
        if not self.show_dialog():                                         # :448
            return None                                                    # :449
        return open_image_window(STATICS["name"], self.gwidth, self.gheight,
                                 self.gslices, self.gtype, self.gfill)     # :451
