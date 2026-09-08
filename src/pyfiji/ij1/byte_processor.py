"""TRANSCRIPTION — ij/process/ByteProcessor.java, 8-bit pixels to screen.

**The display range does not touch 8-bit pixels — it rewrites the LUT.**
`ByteProcessor.setMinAndMax` remaps the 256 colour-table entries and leaves
`pixels` alone (`ByteProcessor.java:433-473`), where `ShortProcessor` rescales
every sample into a separate 8-bit buffer. Same user-visible effect, different
mechanism, and a **different formula**:

    8-bit   index = (int)(256.0*(i-min)/(max-min))       ByteProcessor.java:461
    16-bit  value = (int)((v-min)*256.0/(max-min+1)+0.5) ShortProcessor.java:132,140

No `+1` in the denominator and no `+0.5` before the truncation. So the two are
not one formula with a bit depth substituted, and `short_processor.to_display` is
not reusable here — which is what its docstring has always said.

Milestone 1 only ever sees the identity case: `Converter` leaves an 8-bit image
with a 0..255 range, and `ramp(0, 255)` is the identity for every value (255 maps
to 256 and clamps back). The general form is transcribed anyway, because the
moment Brightness/Contrast is applied to a converted image it is what draws.

NOT TRANSCRIBED: the `rLUT1`/`rLUT2` double-buffering (`:438-448`) is ij1 caching
the base table so a second `setMinAndMax` remaps from the original rather than
from the already-remapped one. PyFiji keeps the base LUT in `lut.Lut` and derives
the ramp on demand, so there is nothing to invalidate — the observable behaviour
is the same and the cache has no observable behaviour of its own.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import float_processor, image_plus, image_processor


def ramp(dmin, dmax):
    """ByteProcessor.setMinAndMax's index map, ByteProcessor.java:449-470.

    Returns the 256 base-LUT indices, so `base_lut[ramp(lo, hi)]` is the colour
    table ij1 would install. ij1's loop, verbatim:

        for (int i=0; i<256; i++) {
            if (i<min) { ... rLUT1[0] ... }
            else if (i>max) { ... rLUT1[255] ... }
            else {
                index = i-this.min;
                index = (int)(256.0*index/(max-min));
                if (index < 0) index = 0;
                if (index > 255) index = 255;
                ... rLUT1[index] ...
            }
        }

    Two details that look like slips and are not:

      * **The comparisons use the unrounded arguments while the subtraction uses
        the rounded fields.** `i<min` and `i>max` test the `double` parameters,
        but `index = i-this.min` reads the `int` field `setMinAndMax` has just
        stored via `Math.round` (`:436-437`). With `min=10.4` the value 10 takes
        the `i<min` branch, so the discrepancy is invisible here — but it is the
        source's shape and reproducing it costs one extra variable.
      * **`max<min` returns without doing anything** (`:434-435`), leaving the
        previous table installed. `ShortProcessor` has no such guard.
    """
    lo_i, hi_i = int(round(dmin)), int(round(dmax))
    if dmax < dmin:
        raise ValueError("max<min; ij1 returns early and leaves the LUT alone")
    i = np.arange(256)
    span = hi_i - lo_i
    if span == 0:
        # ij1 divides by zero here and Java yields +/-Infinity, which the two
        # clamps then pull to 0 or 255 — so the table is a hard step rather than
        # an error. Reproduced deliberately: `numpy` would warn and produce nan.
        idx = np.where(i < lo_i, 0, 255)
    else:
        idx = (256.0 * (i - lo_i) / span).astype(np.int64)
    idx = np.clip(idx, 0, 255)
    idx = np.where(i < dmin, 0, idx)
    idx = np.where(i > dmax, 255, idx)
    return idx.astype(np.uint8)


def to_display(img8, dmin=0.0, dmax=255.0):
    """The 8-bit greyscale actually drawn, for a grayscale base LUT.

    A LUT rewrite and never a pixel change (trap #2), so this is a lookup rather
    than arithmetic on the samples: `ramp()` already is the table, and for a
    grayscale base LUT the index *is* the grey.
    """
    return ramp(dmin, dmax)[np.asarray(img8)]


def set_pixels_from_float(pixels32):
    """`ByteProcessor.setPixels(int channelNumber, FloatProcessor fp)`,
    ByteProcessor.java:1263-1280.

        value = fPixels[i] + 0.5f;
        if (value<0f) value = 0f;
        if (value>255f) value = 255f;
        pixels[i] = (byte)value;

    **`+ 0.5f` in float32, not float64**, and the clamps are on the *rounded* value
    rather than on the raw one — so a pixel at 255.4 clamps to 255 by the second test and
    not by the cast. `channelNumber` is ignored, as ij1's own javadoc says: it exists so
    the signature matches `ColorProcessor.toFloat`.

    Two callers, and #86 is what made either reachable:

    * `ByteProcessor.copyBits`'s `temporaryFloat` arm (`:493-496`) — MULTIPLY or DIVIDE
      with a 32-bit source, computed in float and narrowed back here. That is the arm the
      reference's `a8 / a32` rows assert.
    * `TypeConverter.convertFloatToByte`'s non-scaling branch
      (`TypeConverter.java:83-87`), which nothing on this path reaches — see there.

    **The absence of a range is what separates it from a conversion.** `create8BitImage`
    scales by the display window; this does not scale at all, so a float value of 300
    becomes 255 where the conversion would have mapped the window's top to 255. Two ways
    for a float to become a byte, in the same class, four hundred lines apart.
    """
    value = float_processor.java_float(np.asarray(pixels32)) + np.float32(0.5)   # :1274
    value = np.where(value < np.float32(0), np.float32(0), value)                # :1275
    value = np.where(value > np.float32(255), np.float32(255), value)            # :1276
    # `(byte)` of a float is `(int)` then the low eight bits; every value is now in
    # 0..255, so `java_int` and a mask agree — and `java_int` is what says NaN is 0.
    return (float_processor.java_int(value) & 0xFF).astype(np.uint8)             # :1277


def is_binary(pixels):
    """`ByteProcessor.isBinary`, ByteProcessor.java:1281-1288 — **the only override**.

        for (int i=0; i<width*height; i++) {
            if (pixels[i]!=0 && pixels[i]!=(byte)255)
                return false;
        }
        return true;

    `ImageProcessor.isBinary` is a flat `return false` (`ImageProcessor.java:2841-2844`)
    and this is the one class that overrides it, so *"8-bit binary"* is one predicate and
    not two: the bit depth is carried by which override runs, and only this body ever
    inspects a pixel. `image_processor.is_binary` is that dispatch.

    **A raw loop over the whole array, so neither the roi nor a mask narrows it** — the
    bound is `width*height` and not the roi rectangle, which is why `EDM.setup`'s guard
    (`EDM.java:130-133`) refuses a thresholded specimen whose *selection* happens to hold
    only 0 and 255. And no `ImageStatistics`: `ip.getStatistics()` is nowhere on this path,
    so a 17-slice stack is judged on its displayed slice alone.
    """
    values = np.asarray(pixels)
    return bool(((values == 0) | (values == 255)).all())


def copy_bits(dst, src, xloc, yloc, mode):
    """`ByteProcessor.copyBits`, ByteProcessor.java:488-500 — **the coercion, in full**.

        boolean temporaryFloat = ip.getBitDepth()==32 && (mode==Blitter.MULTIPLY || mode==Blitter.DIVIDE);
        if (temporaryFloat) {
            FloatProcessor ipFloat = this.convertToFloatProcessor();
            new FloatBlitter(ipFloat).copyBits(ip, xloc, yloc, mode);
            setPixels(1, ipFloat);
        } else {
            ip = ip.convertToByte(true);
            new ByteBlitter(this).copyBits(ip, xloc, yloc, mode);
        }

    Twelve lines, and `docs/wayfinder/image-calculator.md` §1 and §2 are both about them.

    **`convertToByte(true)` — scaled.** So an 8-bit destination's answer depends on the
    **display range of the source**, which is not an argument to Image Calculator and
    appears nowhere in `ImageCalculator.java`. `ShortProcessor.copyBits` passes `false` on
    the corresponding line. One word, two files, no comment on either.

    **`temporaryFloat` is two of the fifteen modes on a condition about the *source*.**
    So multiplying an 8-bit image by a 32-bit one is computed in float and narrowed back,
    while *adding* them scales the source to 0..255 first — a different route through the
    whole method for MULTIPLY and DIVIDE and the same route for the other thirteen. A
    transcription with one coercion per destination type is right thirteen times out of
    fifteen, which is the kind of wrong that passes a spot check.

    **The blitter is constructed directly, so `FloatBlitter`'s own conversion is skipped
    twice over.** `new FloatBlitter(ipFloat).copyBits(ip, ...)` bypasses
    `FloatProcessor.copyBits`, and `ip` is a `FloatProcessor` already — `temporaryFloat`
    said so — so `FloatBlitter.java:38-39` is dead on this path as well as on the other.

    Returns the destination plane. `dst.pixels` is mutated in place either way, because
    both `ByteBlitter`'s array and `setPixels`' are the processor's own; the return value
    carries the display range `setPixels` stores and the argument cannot.
    """
    from pyfiji.ij1 import blitter, image_processor

    temporary_float = (src.bit_depth == 32
                       and mode in (blitter.MULTIPLY, blitter.DIVIDE))       # :491
    if temporary_float:
        ip_float = image_processor.convert_to_float_processor(dst)           # :493
        blitter.float_blit(ip_float.pixels, src.pixels, xloc, yloc, mode)    # :494
        dst.pixels[...] = set_pixels_from_float(ip_float.pixels)             # :495
        # `setPixels`' last line is `setMinAndMax(fp.getMin(), fp.getMax())`
        # (`:1279`), and `ByteProcessor.setMinAndMax` rounds
        # (`ByteProcessor.java:436-437`) after returning early when `max<min`
        # (`:434-435`).
        lo, hi = ip_float.range()
        if hi < lo:                                                         # :434-435
            return dst
        return dst.like(dst.pixels, dmin=float(image_plus.java_round_to_int(lo)),
                        dmax=float(image_plus.java_round_to_int(hi)))
    converted = image_processor.convert_to_byte(src, True)                   # :497
    blitter.byte_blit(dst.pixels, converted.pixels, xloc, yloc, mode)        # :498
    return dst


def apply_table(pixels, table):
    """applyTable, ByteProcessor.java:504-512 — one lookup per pixel, in place.

        for (int i=lineEnd; --i>=lineStart;)
            pixels[i] = (byte)lut[pixels[i]&0xff];

    The loop counts **down** and the ROI is the whole plane on every path here, so the order
    is unobservable and one numpy index expresses it. `(byte)` of a table already clamped to
    0..255 by `process` cannot truncate, so the cast is not a second rule.
    """
    return np.asarray(table, dtype=np.int64)[pixels].astype(np.uint8)


def process(pixels, op, value):
    """`ImageProcessor.process(op,value)` on a `ByteProcessor` — the table, then the lookup.

    Two lines, and both of them are somebody else's: `image_processor.process_table` is the
    256-entry switch and `apply_table` above is `:504-512`. This exists so that the *pair* has
    one name, because `ByteProcessor` reaches thirteen `Process ▸ Math` arms through exactly
    this pair and writing it out thirteen times is how two spellings of one rule begin.

    `add` and `multiply` below are the two arms that had callers before
    [#307](https://github.com/aseeber/PyFiji/issues/307) and they keep their own docstrings,
    because what those record is not the arithmetic but *which* of ij1's two routes an 8-bit
    image takes and why — a `private` method that is not inherited. They delegate here.
    """
    return apply_table(pixels, image_processor.process_table(op, value))


def add(pixels, value):
    """`ImageProcessor.add(int)` on a `ByteProcessor` — `:2167` into `process(ADD, value)`.

    **`ByteProcessor` does not redeclare `add`, so this is `ImageProcessor`'s LUT path**, not
    a per-pixel add: a 256-entry table is built and clamped, then applied. For the one caller
    here — `NewImage.fillNoiseByte`'s `ip.add(127)` on a zeroed plane — table and arithmetic
    agree, so nothing distinguishes them. They part company at the clamp, and the specimen
    that shows it is any plane already near 255. See `image_processor.process_table` for why
    the private `process` decides which of two paths `add` takes on which subclass.
    """
    return process(pixels, image_processor.ADD, value)


def multiply(pixels, value):
    """`ImageProcessor.multiply(double)` on a `ByteProcessor` — `:2178` into `process(MULT)`.

    `ByteProcessor` redeclares neither `multiply` nor `process`, so this is the inherited
    one-liner reaching the **256-entry LUT** exactly as `add` above does, and for the same
    reason: `process` is `private`, so it is not overridable and the subclass would have had
    to redeclare `multiply` to escape it. `ShortProcessor` and `FloatProcessor` both do;
    `ByteProcessor` and `ColorProcessor` do not.

    That is not a detail. **The table is built over 0..255 and clamped there**, so
    `multiply(100)` on an 8-bit image sends every pixel above 2 to 255, where the same call on
    a 16-bit image reaches 25500. Both are in #95's reference on the *same* ramp, which is
    what makes the sentence an assertion rather than a claim about a private method.

    `threshold(190)` followed by `multiply(1.0/255.0)` — the smFRET call site — gives exactly
    0 and 1 here too, not only on the 16-bit processor the ticket's own reasoning named:
    `round(0/255)` is 0 and `round(255/255)` is 1, and the LUT has no opinion about which type
    produced the 255. See `docs/wayfinder/image-math.md` §4.
    """
    return process(pixels, image_processor.MULT, value)


def threshold_two(pixels, level1, level2):
    """`threshold(int,int)`, ByteProcessor.java:1174-1182 — **the whole plane, not the roi**.

        for (int i=0; i<width*height; i++) {
            int value = (pixels[i]&0xff);
            if (value<level1 || value>level2) pixels[i] = 0;
            else pixels[i] = (byte)255;
        }

    `i<width*height` and no `roiX`/`roiY` in sight, where `applyTable` three hundred lines
    above walks the roi rectangle. **Two methods on one class, one respecting a selection and
    one not** — measured rather than assumed: #95's `roi` group sets the same rectangle on the
    same specimen and calls both, and the three thresholded outputs are identical whatever the
    rectangle was.

    ij1 overrides this only here. `ImageProcessor.java:2280-2281` is an empty body with the
    javadoc *"Only works with 8-bit images"*, and that is the literal truth: the other three
    subclasses inherit the empty one.

    **`level2` is inclusive and it does discriminate** — for the levels ij1's own two-argument
    caller passes. What is *not* observable is `threshold(int)`'s choice of 255 for it: `value`
    came out of a `uint8`, so `v > 255` and `v > 999` are both always false, and #95's mutation
    pass has a survivor that says so. Named as redundant rather than tested, because killing it
    would mean asserting the argument of an internal call (#68's rule).
    """
    v = np.asarray(pixels, dtype=np.int64)
    return np.where((v < level1) | (v > level2), 0, 255).astype(np.uint8)   # :1177-1180


def threshold(pixels, level):
    """`threshold(int)`, ByteProcessor.java:1187-1189 — `threshold(level+1, 255)`.

    **The `+1` is the whole method**, and it makes two levels behave in ways a reader would
    not predict from the javadoc's *"less than or equal to 'level' to 0"*:

    * `threshold(255)` is `threshold(256, 255)` — a window with **nothing** in it, since no
      byte is both `>=256` and `<=255`. Every pixel goes to 0.
    * `threshold(-1)` is `threshold(0, 255)`, which is every byte, so every pixel goes to 255.

    Both are in #95's reference. The method is abstract at `ImageProcessor.java:2285` and has
    **no menu row at all**: across 1.54p the only `.threshold(` call site is `Binary.java:172`
    and it uses the two-argument form, so this is plugin-only API — which is why
    `docs/wayfinder/smfret-calls.md` reaches it through a plugin's own source rather than
    through the command inventory.
    """
    return threshold_two(pixels, level + 1, 255)                            # :1188


def noise(pixels, standard_deviation):
    """noise, ByteProcessor.java:872-893 — **a rejection loop, so the draw count is data**.

        do {
            ran = (int)Math.round(rnd.nextGaussian()*standardDeviation);
            v = (pixels[i] & 0xff) + ran;
            inRange = v>=0 && v<=255;
            if (inRange) pixels[i] = (byte)v;
        } while (!inRange);

    Three things this cannot be written as, and each is a way to get it wrong:

    * **Not a clamp.** An out-of-range sum is *rejected and redrawn*, so the result is a
      truncated Gaussian and not a clipped one. A clamp would pile probability mass on 0 and
      255; this piles none, and the two differ on every specimen with a pixel near an end.
    * **Not vectorised.** The number of draws behind pixel *i* depends on pixel *i*'s value,
      so the stream cannot be sliced up front — pixel order *is* the draw order. Hence the
      Python loop, which is honest about what ij1 does rather than fast.
    * **No `resetMinAndMax` at the end**, where `ShortProcessor.noise:1199` and
      `FloatProcessor.noise:755` both have one. A `ByteProcessor`'s range is a field
      initialiser with no scan behind it (`ByteProcessor.java:20`), so there is nothing to
      rescan — the asymmetry is real and it is not an omission.

    `Math.round(double)` is `floor(x + 0.5)` and returns a long, so a gaussian of exactly
    -0.5 rounds **up** to 0 rather than to -1. `image_plus.java_round_to_int` is that rule.
    """
    rnd = image_processor._reseed()                       # :873-877
    out = np.array(pixels, dtype=np.uint8, copy=True)
    flat = out.reshape(-1)
    for i in range(flat.size):
        while True:
            ran = image_plus.java_round_to_int(
                rnd.next_gaussian() * standard_deviation)  # :885
            v = int(flat[i]) + ran                        # :886
            if 0 <= v <= 255:                             # :887
                flat[i] = v                               # :888
                break                                     # :889
    return out
