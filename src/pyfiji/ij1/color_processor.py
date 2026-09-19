"""TRANSCRIPTION — ij/process/ColorProcessor.java, the display range on packed RGB.

**A third rule for the display range, and #55's `Cardio (RGB DICOM)` is what found it.**
[ADR 0012](../../../docs/adr/0012-reader-packages.md) established that an RGB image's range
is a fixed `0..255`, from `ColorProcessor.java:18` — `protected int min=0, max=255`, a field
initialiser with no `findMinAndMax` behind it. That is true of the *fallback* and was true
of everything reachable then, because nothing could open an RGB file whose format carries a
window and a level. `Cardio (RGB DICOM)` does, `DICOM.run` applies it
(`DICOM.java:144-154`), and the row records `img.dmax=254`.

Two things separate this processor from the other three, and both are visible in that 254:

* **It truncates.** `this.min = (int)min` (`:168-169`), where `ByteProcessor.java:436-437`
  and `ShortProcessor.java:272-273` are both `(int)Math.round(...)`. The window tags give
  `-0.5` and `254.5`; rounding would store `0..255` and be indistinguishable from the
  fallback. So `254` is the truncation's own witness, and it is the only reason this row is
  evidence rather than a coincidence.
* **It rewrites the pixels.** `ByteProcessor` remaps the 256 colour-table entries and leaves
  `pixels` alone; `ShortProcessor` rescales into a separate 8-bit display buffer. A
  `ColorProcessor` has no palette to remap, so `setMinAndMax` builds a 256-entry table and
  runs it over all three samples of every pixel in place (`:181-185` into `applyTable`,
  `:629-642`). The stored range and the stored pixels both move.

**On this one file the table is the identity, and that has to be said out loud.** The map is
`(int)(256.0*(i - (int)min)/(max - min))` with the *doubles* in the divisor — `255.0` here —
so it is `(int)(256.0*i/255.0)`, which is `i` for every `i` in `0..254` and clamps `255` back
to `255`. `img.px` therefore agrees with a plain planar de-interleave and says **nothing**
about whether the window was applied. `img.dmax` is the only key that witnesses it.

NOT TRANSCRIBED, and each is a branch this row does not reach:

* **`setMinAndMax(min, max, channels)`** (`:165-185` at anything but 7) and the
  seven-way `applyTable(lut, channels)` fan-out (`:644-...`). `Channels`' per-sample
  contrast reaches it; no reader does, and `setMinAndMax(double,double)` hard-codes 7
  (`:161-163`).
* **`reset()`/`snapshot()`** (`:188-201`). `setMinAndMax` calls `reset()` first so a second
  application remaps from the original rather than from the already-remapped pixels — but
  `snapshotPixels` is null on a freshly read processor, so the call is a no-op on every path
  that opens a file. It becomes load-bearing the moment a filter has taken a snapshot, which
  is `Undo`'s territory and not a reader's.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_plus, image_processor

#: `LUT`'s size, and `applyTable`'s three lookups are all into 256 entries.
TABLE_SIZE = 256

#: `ColorProcessor.java:26` — `rWeight=1d/3d, gWeight=1d/3d, bWeight=1d/3d`, three
#: `private static double`s with a field initialiser and no preference behind them.
#:
#: **`Prefs.loadOptions` can move them at startup and does not read them back**
#: (`Prefs.java:562-564`): the WEIGHTED bit sets 0.299/0.587/0.114 and a clear bit leaves
#: the initialiser standing, so a saved *false* is indistinguishable from never having been
#: written. That asymmetry is why `prefs.WEIGHTED_COLOR` is a record and this list is the
#: value — see that key's note for the whole argument.
DEFAULT_WEIGHTS = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)

#: ITU-R BT.601's luma coefficients, which is what *Weighted RGB conversions* means.
#: `Options.java:195` and `Prefs.java:564` both spell them, and they must agree.
WEIGHTED_WEIGHTS = (0.299, 0.587, 0.114)

#: The live statics. A module-level list and **not** a `prefs` key, which is the one place
#: this module departs from `image_converter.get_do_scaling`'s precedent and does so on
#: purpose: `doScaling` went to `prefs` because a `prefs` key already existed to record why
#: it is session-scoped, and these have ij1's own home on this class plus a *thread-local*
#: sibling (`setRGBWeights`, `:1368-1373`) that a preference store has no shape for. Two
#: stores for one value is the hazard both notes are about; here the class is the one store.
_weights = list(DEFAULT_WEIGHTS)


def weighting_factors() -> tuple[float, float, float]:
    """ColorProcessor.getWeightingFactors, ColorProcessor.java:1359-1365.

    ij1 hands back a fresh `double[3]` every call, so a caller cannot write through the
    return value; a tuple is that property spelled in Python rather than a copy that has to
    be remembered.

    **`Options.conversions` compares the result to `1d/3d` with `==`** (`Options.java:171`),
    not with a tolerance — the commented-out `:172` directly beneath it is the tolerant
    version somebody wrote and did not use. So the checkbox reads *ticked* for any weights
    that are not exactly thirds, and `0.3333333333333333` typed by hand would tick it. That
    is ij1's behaviour and the reason `DEFAULT_WEIGHTS` is `1.0 / 3.0` rather than a
    literal.
    """
    return tuple(_weights)


def set_weighting_factors(r: float, g: float, b: float) -> None:
    """ColorProcessor.setWeightingFactors, ColorProcessor.java:1348-1352.

    Three assignments and no validation: ij1 does not require the weights to sum to 1, and
    `Edit ▸ Options ▸ Conversions...` only ever writes one of two triples.
    """
    _weights[:] = [float(r), float(g), float(b)]


def weighted() -> bool:
    """`Options.java:170-171`'s `weighted`, which is not a field anywhere.

    The dialog derives the *Weighted RGB conversions* checkbox's state from the live
    factors rather than from `Prefs.weightedColor`, and so does
    `Functions.java:2961-2963` after a macro has changed them. Two independent sites
    recompute it the same way, which is what makes this a derivation worth naming instead
    of a boolean worth storing.
    """
    return weighting_factors() != DEFAULT_WEIGHTS


def pack_rgb(arr):
    """`(..., 3)` uint8 -> `(...)` uint32, ij1's packed `0xFFrrggbb`.

    `ColorProcessor(Image)` grabs into an `int[]` through a `PixelGrabber`
    (`ColorProcessor.java:30-41`) and `createColorModel` gives it
    `new DirectColorModel(24, 0xff0000, 0xff00, 0xff)`. The alpha byte is whatever the
    grabber filled, which for an opaque source is `0xff` — the same layout
    `FileOpener.java:120` writes explicitly as `0xFF000000 | r | g | b` on the TIFF read
    side, and the same one `command_effects.js` digests when it widens each `int`
    big-endian into `FF RR GG BB`.

    Shape-agnostic on purpose: `opener` calls it with `(nZ, H, W, 3)` planes and
    `ImagePlus.from_awt_image` with a single `(H, W, 3)` frame.
    """
    r = arr[..., 0].astype(np.uint32) << 16
    g = arr[..., 1].astype(np.uint32) << 8
    b = arr[..., 2].astype(np.uint32)
    return np.uint32(0xFF000000) | r | g | b


def get_rgb(plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """getRGB, ColorProcessor.java:527-538 — the three colour bytes, and only three.

        for (int i=0; i < width*height; i++) {
            c = pixels[i];
            R[i] = (byte)((c&0xff0000)>>16);          // :531
            G[i] = (byte)((c&0xff00)>>8);             // :532
            B[i] = (byte)(c&0xff);                    // :533
        }

    **The alpha byte is not among them, and this is where it is lost.** `getChannel(4)`
    exists (`:547-557`) and nothing that splits a colour image calls it, so every round
    trip through `getRGB`/`setRGB` comes back opaque — `Filters3D`'s RGB filter, ij1's
    `Split Channels`, `CompositeConverter`'s stack arm and `RGBStackMerge`'s
    `getPixels` RGB arm all share the loss.
    """
    packed = np.asarray(plane.pixels, dtype=np.uint32)
    return ((packed >> 16 & 0xFF).astype(np.uint8),          # :531
            (packed >> 8 & 0xFF).astype(np.uint8),           # :532
            (packed & 0xFF).astype(np.uint8))                # :533


def get_channel(plane, channel: int) -> np.ndarray:
    """getChannel, ColorProcessor.java:547-557 — one of **four**, one-based.

        int shift = 16 - 8*(channel-1);
        if (channel==4) shift = 24;

    So 1, 2, 3 are red, green, blue and **4 is the alpha byte** — the one `getRGB` cannot
    reach. `RGBStackMerge.getPixels` calls it with `color+1` for `color` in 0..2
    (`RGBStackMerge.java:438`), so the merge never asks for 4 either; it is here because
    naming the reachable-but-unused arm is cheaper than a paragraph saying it exists.
    """
    if channel < 1 or channel > 4:
        raise ValueError(f"channel must be 1..4, got {channel}")
    shift = 24 if channel == 4 else 16 - 8 * (channel - 1)
    packed = np.asarray(plane.pixels, dtype=np.uint32)
    return (packed >> shift & 0xFF).astype(np.uint8)


def set_rgb(red, green, blue) -> np.ndarray:
    """setRGB, ColorProcessor.java:575-579 — and the alpha is a literal.

        pixels[i] = 0xff000000 | ((R[i]&0xff)<<16) | ((G[i]&0xff)<<8) | B[i]&0xff;

    Every voxel written through here is **opaque**, whatever the source was. `Gaussian
    Blur...` keeps the alpha because `ColorProcessor.setPixels` writes one channel at a
    time through `resetMask` — two RGB filters in one menu, two answers about the same
    byte (#87, #88).
    """
    return (np.uint32(0xFF000000)
            | (red.astype(np.uint32) << 16)
            | (green.astype(np.uint32) << 8)
            | blue.astype(np.uint32))


def ramp(minimum: float, maximum: float) -> np.ndarray:
    """`ColorProcessor.setMinAndMax`'s table, `ColorProcessor.java:168-179`, verbatim::

        this.min = (int)min;
        this.max = (int)max;
        int v;
        int[] lut = new int[256];
        for (int i=0; i<256; i++) {
            v = i-this.min;
            v = (int)(256.0*v/(max-min));
            if (v < 0) v = 0;
            if (v > 255) v = 255;
            lut[i] = v;
        }

    **The numerator uses the truncated `int` and the denominator uses the untruncated
    `double`s**, and mixing those up is the difference between the identity and a table that
    moves every pixel. With `-0.5`/`254.5` the numerator subtracts `0` and the divisor is
    `255.0`; using the truncated pair would divide by `254` instead and shift 254 values.

    `(int)` on a Java double truncates toward zero, so `int(...)` on a non-negative quotient
    is right — and `v` can only be negative before the clamp, where the clamp takes over.
    """
    lo = int(minimum)                                       # :168 — `(int)`, not round
    v = np.arange(TABLE_SIZE, dtype=np.float64) - lo        # :172
    v = (256.0 * v / (maximum - minimum)).astype(np.int64)  # :174 — the *doubles* divide
    return np.clip(v, 0, 255).astype(np.uint32)             # :175-178


def apply_table(pixels: np.ndarray, table: np.ndarray) -> np.ndarray:
    """`ColorProcessor.applyTable(int[] lut)`, `ColorProcessor.java:629-642`.

        c = pixels[i];
        r = lut[(c&0xff0000)>>16];
        g = lut[(c&0xff00)>>8];
        b = lut[c&0xff];
        pixels[i] = 0xff000000 + (r<<16) + (g<<8) + b;

    The alpha byte is **re-imposed** rather than preserved — `0xff000000 +` — so a pixel
    that arrived with a different alpha loses it. Every ij1 reader packs `0xff` already, so
    this is invisible on any path a file takes, and it is transcribed as the assignment it
    is rather than as a mask.

    ij1 walks the roi rectangle (`roiX`/`roiY`/`roiWidth`/`roiHeight`); PyFiji has no
    processor-level roi, and every caller here is a whole-image one. Named rather than
    silently whole-image: `Brightness/Contrast` on a selection would need it.
    """
    r = table[(pixels >> 16) & 0xFF]
    g = table[(pixels >> 8) & 0xFF]
    b = table[pixels & 0xFF]
    return (0xFF000000 | (r << 16) | (g << 8) | b).astype(np.uint32)


def process(pixels: np.ndarray, op: int, value: float) -> np.ndarray:
    """`ImageProcessor.process(op,value)` on a `ColorProcessor` — one table, three samples.

    `ColorProcessor` redeclares neither `process` nor any arithmetic method except `set`, so
    it takes the inherited 256-entry LUT and runs it over the red, green and blue bytes of
    every pixel through `apply_table` above. **One table, not three**, so no arm of
    `Process ▸ Math` can treat the channels differently even in principle — an RGB
    `Square Root` takes the square root of each sample independently and an RGB `AND...`
    masks all three with the same bits.

    `set` is the exception and it is `set_value` below rather than an arm here, because
    `ColorProcessor.set(double)` (`:317-322`) is its own override that never reaches a table.
    """
    table = image_processor.process_table(op, value)
    # `uint32` because `apply_table` ORs `0xFF000000` in, which does not fit the `int32`
    # `process_table` returns — the table's own values are 0..255 either way.
    return apply_table(pixels, table.astype(np.uint32))


def set_value(pixels: np.ndarray, value: float) -> np.ndarray:
    """`set(double)`, ColorProcessor.java:317-322 — **the one arm that is not the table**.

        int saveColor = fgColor;
        fgColor = (int)value;
        fill();
        fgColor = saveColor;

    Every other `ImageProcessor` arithmetic method on this class goes through the clamped
    256-entry LUT; this one borrows the *fill colour* and writes it whole. Three consequences,
    and the reference's `rgb` rows carry all three:

      * **There is no 0..255 clamp.** `ip.set(1e6)` writes the `int` 1000000 — `0x000F4240`
        — into every pixel, so the plane comes back green-ish with an alpha of 0, where the
        same call on an 8-bit image writes 255. `Process ▸ Math ▸ Set...`'s prompt says
        `Value (0-255): ` on an RGB image (`ImageMath.java:459-461`) and **nothing enforces
        it**; the prompt is the whole of the range check.
      * **The alpha byte is not re-imposed.** `fill()` (`ColorProcessor.java:682-688`) assigns
        `pixels[i] = fgColor` directly rather than going through `applyTable`'s
        `0xff000000 + …`, so a `set` is the one `Process ▸ Math` row on an RGB image that can
        leave the alpha at 0 — which is the exact opposite of what `multiply` below does to
        the same specimen's transparent pixel.
      * **`(int)value` is the JLS narrowing**, so `set(nan)` writes 0 and `set(inf)` writes
        `Integer.MAX_VALUE` — `0x7fffffff`, alpha 127.

    `fgColor` is saved and restored, so the fill colour a later draw uses is untouched; PyFiji
    has no drawing state to disturb, and the pair of lines is named here rather than modelled.
    """
    from pyfiji.ij1 import float_processor

    fg = int(float_processor.java_int(float(value)))       # :319
    return np.full(pixels.shape, fg & 0xFFFFFFFF, dtype=np.uint32)   # :686


def multiply(pixels: np.ndarray, value: float) -> np.ndarray:
    """`ImageProcessor.multiply(double)` on a `ColorProcessor` — `:2178` into `process(MULT)`.

    Like `ByteProcessor`, `ColorProcessor` redeclares neither `multiply` nor `process`, so the
    inherited one-liner reaches the **256-entry LUT** and `applyTable` above runs it over all
    three samples of every pixel. One table, three channels — not three tables — so an RGB
    multiply cannot scale the channels differently even in principle.

    **`multiply(1.0)` is not a no-op here**, and that is the sharpest thing on this path. The
    LUT is the identity, but `applyTable` writes `0xff000000 + (r<<16) + (g<<8) + b`, so a
    pixel that arrived with alpha 0 comes back with alpha 255. Measured: #95's `rgb` specimen
    carries one `0x00ffffff` pixel and every `mult` row of that specimen returns it as
    `0xffffffff`, including the `value=1` row. `apply_table`'s docstring says the alpha is
    re-imposed rather than preserved; this is the call that makes it observable.
    """
    return process(pixels, image_processor.MULT, value)


def set_min_and_max(imp, minimum: float, maximum: float) -> None:
    """`ColorProcessor.setMinAndMax(double, double)`, `ColorProcessor.java:161-186`.

    Both halves in one call, because ij1 has them in one method and splitting them is how a
    caller ends up storing a range it never applied. The order is ij1's: the range is stored
    **first** (`:168-169`) and the table reads the stored, truncated `this.min` back
    (`:173`) — so a version that built the table before truncating would divide the wrong
    numerator.

    The truncation appears twice because ij1's method uses it twice: `ImagePlus._store_range`
    carries it as the pixel type's rule, beside `ByteProcessor`'s and `ShortProcessor`'s
    rounding — which is what makes `Brightness/Contrast` on an RGB image right for free — and
    `ramp` re-derives it for the numerator, exactly as `:173` reads `this.min` back.

    **The alpha byte is forced opaque**, because `applyTable` writes
    `0xff000000 + (r<<16) + (g<<8) + b` (`:638`) — and at the default range that is the
    *whole* of the effect, because the table is the identity there: `(int)(256.0*i/255)` is
    `i` for every `i < 255` (the quotient is `i + i/255`, still short of `i+1`) and 256 for
    255, which the clamp brings back. So a caller that arrives at 0..255 — which is what a
    `ColorProcessor` reports, and so what `Concatenator.createHypervol` always passes —
    changes nothing but the transparency. #91 found that from the other end: it is the one
    row of `concatenator-reference.tsv` where PyFiji and ij1 first disagreed.

    **`if (max<min) return`** (`:166`) is the only guard here. Note what is *absent*:
    `ShortProcessor.java:268-271`'s `(0,0)` reset sentinel, which PyFiji's
    `ImagePlus.set_display_range` applies to every type. That divergence predates this module
    and stays: `DICOM` reaches this only under `windowWidth>0.0` (`DICOM.java:144`), which
    makes `max` strictly greater than `min`, so no transcribed caller can pass `0,0`.
    """
    if imp.image_type != image_plus.COLOR_RGB:
        raise ValueError(f"ColorProcessor.setMinAndMax on image type {imp.image_type}; "
                         "ij1 dispatches this per processor class and the other three "
                         "are byte_processor/short_processor's")
    if maximum < minimum:                                   # :166
        return
    imp.set_display_range(minimum, maximum)                 # :168-169, truncating
    table = ramp(minimum, maximum)                          # :168-179
    # `reset()` at `:181` — a no-op with no snapshot, see the module docstring.
    #
    # **The front plane only, and #91 is why.** ij1 reaches this through
    # `imp.getProcessor()`, which is the *current slice's* processor — so on a stack the edit
    # lands on one plane and the rest keep their pixels. This wrote the whole volume until
    # #91, which was the same thing for its one caller (a single-plane DICOM) and wrong for
    # `Concatenator.createHypervol`'s `:199`: measured, a two-slice RGB concatenation comes
    # back with slice 1's alpha forced and slice 2's intact.
    front = imp.plane()
    front[...] = apply_table(front, table)                  # :183 applyTable(lut)


def is_grayscale(packed) -> bool:
    """ColorProcessor.isGrayscale, ColorProcessor.java:1391-1401 — `r==g==b` everywhere.

        for (int i=0; i<pixels.length; i++) {
            c = pixels[i];
            r = (c&0xff0000)>>16; g = (c&0xff00)>>8; b = c&0xff;
            if (r!=g || r!=b) return false;
        }
        return true;

    **A full scan with no sampling and no tolerance**, which is what makes
    `convertGrayJpegTo8Bits` a decision about the file rather than about the format: three
    of the eleven `File ▸ Open Samples` JPEGs are three-component files whose every pixel
    happens to be grey, and four others are three-component and are not. One differing
    pixel anywhere declines the conversion, so the row's recorded `img.bd` is a property
    of this loop.

    `pixels.length` and not `width*height` — identical for a processor with no ROI, which
    is every one on this path, and the distinction is `setRoi`'s rather than a reader's.
    """
    a = np.asarray(packed)
    r = (a >> 16) & 0xFF
    g = (a >> 8) & 0xFF
    b = a & 0xFF
    return bool(np.all(r == g) and np.all(r == b))


def copy_bits(dst, src, xloc, yloc, mode):
    """`ColorProcessor.copyBits`, ColorProcessor.java:620-625 — the fourth coercion.

        ip = ip.convertToRGB();
        new ColorBlitter(this).copyBits(ip, xloc, yloc, mode);

    **`convertToRGB()` hard-codes `doScaling=true`** (`ImageProcessor.java:2499-2502`),
    so an RGB destination scales its source by the source's display range exactly as an
    8-bit one does — and then draws the scaled bytes through the source's *colour model*
    (`TypeConverter.java:252-253`). Two steps, and the second is the one a reader misses:
    an inverting LUT would make `rgb / a8` come out inverted.

    No `temporaryFloat` arm and no float route at all. `ImageCalculator.doOperation`
    compensates for that at `:266-267` — `if (floatResult && rgb) ip1 = ip1.convertToFloat()`
    converts the **result** rather than an input, which is why `a8 / rgb` with `32-bit`
    gives a 32-bit answer and `rgb / a8` with `32-bit` gives a 24-bit one.

    The import is inside the call because `type_converter` — which `image_processor`
    reaches — imports this module for `pack_rgb`, the packing
    `new ColorProcessor(Image)` performs.
    """
    from pyfiji.ij1 import blitter, image_processor

    converted = image_processor.convert_to_rgb(src)                           # :623
    blitter.color_blit(dst.pixels, converted.pixels, xloc, yloc, mode)       # :624
    return dst


def set_channel(packed, channel: int, byte_pixels) -> np.ndarray:
    """setChannel, ColorProcessor.java:563-572 — one sample in, **the others untouched**.

        int shift = 16 - 8*(channel-1);
        if (channel==4) shift=24;
        int resetMask = 0xffffffff^(255<<shift);
        pixels[i] = (pixels[i]&resetMask) | ((bPixels[i]&255)<<shift);

    `get_channel`'s inverse, and the difference from `set_rgb` is the whole point of having
    both: `set_rgb` writes a literal `0xff000000` alpha over every pixel (`:578`), where this
    masks out one byte and leaves the other three — **alpha included**. So a three-call
    round trip through `set_channel` preserves an alpha of 0 and one call to `set_rgb`
    destroys it, and both are reachable from `ColorProcessor` in the same session.

    `NewImage.fillNoiseRGB` is the caller that matters here (`:262`): it builds three
    `ByteProcessor`s, offsets and noises each, and writes them into channels 1, 2 and 3 — so
    the alpha byte of an RGB noise fill is whatever the plane already had. On the path
    `createRGBImage` takes, that is **zero**, because the pixels came from `new int[size]`
    and the `FILL_NOISE` arm never runs the `0xff000000` loop the `FILL_BLACK` arm does. The
    reference's `bd=24 fill=NOISE` rows are the witness: their first-row values are all below
    `0x01000000`, so every pixel is fully transparent.
    """
    if channel < 1 or channel > 4:
        raise ValueError(f"channel must be 1..4, got {channel}")
    shift = 24 if channel == 4 else 16 - 8 * (channel - 1)      # :567-568
    reset_mask = np.uint32(0xFFFFFFFF) ^ (np.uint32(255) << np.uint32(shift))   # :569
    out = np.asarray(packed, dtype=np.uint32) & reset_mask                      # :571
    return out | (np.asarray(byte_pixels, dtype=np.uint32) << np.uint32(shift))


def convolve3x3(pixels, kernel, roi=None):
    """`convolve3x3(int[])`, ColorProcessor.java:1105-1189 — **the odd one of the four.**

    The other three overrides share fourteen lines of pointer arithmetic and differ only in
    their arithmetic; this one differs in *which pixels it writes* and in *what it does to
    the quotient*, and both differences are visible on any RGB image.

    **It writes the interior and nothing else.** The loops are `for (y=yMin; y<=yMax)` and
    `for (x=xMin; x<=xMax)` (`:1122`, `:1134`), and those four are `setRoi`'s clamped
    bounds — `max(roiX,1) … min(roiX+roiWidth-1, width-2)` (`ImageProcessor.java:881-884`),
    i.e. the roi **intersected with the one-pixel-inset rectangle**. So the border ring of
    an RGB image survives a `Shadows` row untouched, where on an 8-, 16- or 32-bit image
    the same row rewrites it from a replicated edge. Neighbours are then read with no
    bounds test at all (`:1136-1140`), which is safe precisely because of that inset.

    **There is no rounding term.** `rsum /= scale` (`:1151`, `:1164`, `:1177`) against
    `sum = (sum+scale/2)/scale` in the byte and short arms — so the same kernel over the
    same grey values gives a different answer through an RGB image than through an 8-bit
    one, off by one wherever the remainder passes half. Java's `/` truncates toward zero,
    which `float_processor.java_int_div` is; `shadows-reference.tsv`'s `mean9` and `neg4`
    kernels on the `rgb` specimen are the measurement.

    **Alpha is not convolved, it is replaced.** `:1181-1184` writes
    `0xff000000 | ...`, so a pixel that arrived transparent leaves opaque — the same
    asymmetry `set_channel` above is about, from the other side.

    `p1`, `p4` and `p7` are initialised to `0` at `:1124`, `:1127` and `:1130`, and every
    one of the three is overwritten by `p1=p2` on the first pass of the inner loop. Dead in
    ij1 and absent here rather than carried as a comment-shaped stub. So is the green
    channel's `else if(gsum<0)` (`:1166`) against red's and blue's two plain `if`s: three
    spellings, one behaviour, because a sum cannot be both above 255 and below 0.

    `showProgress((double)(y-roiY)/roiHeight)` every `roiHeight/25` rows (`:1186-1187`, with
    a final `showProgress(1.0)` at `:1189`) is the progress bar, which PyFiji records rather
    than draws everywhere else; it is left out
    here because `ColorProcessor.showProgress` writes to `ij.IJ`'s bar through a
    `progressBar` field this transcription has no instance of, and inventing a recorder for
    it would put a third spelling of the progress contract in the tree.
    """
    from pyfiji.ij1 import float_processor

    k = [int(v) for v in kernel]
    if len(k) != 9:
        raise ValueError(f"convolve3x3 wants nine coefficients, got {len(k)}")
    scale = sum(k)                                           # :1111-1113
    if scale == 0:                                           # :1114
        scale = 1
    src = np.asarray(pixels, dtype=np.uint32)                # :1118, getPixelsCopy
    out = np.array(src, dtype=np.uint32, copy=True)
    height, width = src.shape
    roi_x, roi_y, roi_w, roi_h = ((0, 0, width, height) if roi is None
                                  else tuple(int(v) for v in roi))
    # `ImageProcessor.java:881-884` — the interior, and it is the roi's intersection with
    # it rather than the roi. `byte_processor._roi_bounds` is the same four lines for the
    # class that reaches them through `filter`.
    x_min, x_max = max(roi_x, 1), min(roi_x + roi_w - 1, width - 2)
    y_min, y_max = max(roi_y, 1), min(roi_y + roi_h - 1, height - 2)
    if x_max < x_min or y_max < y_min:
        return out
    window = [src[y_min - 1 + dy:y_max + dy, x_min - 1 + dx:x_max + dx]
              for dy in (0, 1, 2) for dx in (0, 1, 2)]       # :1136-1140
    packed = np.full(window[4].shape, 0xFF000000, dtype=np.uint32)          # :1181
    for shift in (16, 8, 0):                                 # red, green, blue
        total = np.zeros(window[4].shape, dtype=np.int64)
        for coefficient, values in zip(k, window):           # :1142-1150 and its twins
            channel = ((values >> np.uint32(shift)) & np.uint32(0xFF)).astype(np.int64)
            total = float_processor.java_int_sum(
                total + float_processor.java_int_sum(coefficient * channel))
        total = float_processor.java_int_div(total, scale)   # :1151, no rounding term
        total = np.clip(total, 0, 255).astype(np.uint32)     # :1152-1153
        packed |= total << np.uint32(shift)                  # :1182-1184
    out[y_min:y_max + 1, x_min:x_max + 1] = packed           # :1181
    return out

