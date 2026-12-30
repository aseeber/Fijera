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
    value = np.add(float_processor.java_float(np.asarray(pixels32)), np.float32(0.5))  # :1274
    if not isinstance(value, np.ndarray):
        value = np.array(value, dtype=np.float32)
    np.clip(value, np.float32(0), np.float32(255), out=value)                          # :1275-1276
    nans = np.isnan(value)
    if nans.any():
        value[nans] = np.float32(0)
    # Every value is now finite in 0..255 (with NaN zeroed as Java `(int)` does), so a
    # direct float32 -> uint8 truncation is bit-exact and avoids float64/int64 copies.
    return value.astype(np.uint8)                                                      # :1277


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


def noise(pixels, standard_deviation, roi=None):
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

    **`roi` arrived with [#427](https://github.com/aseeber/PyFiji/issues/427) and it is not
    cosmetic.** `:880-882` walks `roiY..roiY+roiHeight` and `roiX..roiX+roiWidth`, so a
    selection changes **which pixels are drawn for** and therefore *how many draws the
    shared stream gives up* — `Process ▸ Noise ▸ Add Noise` inside a 6x5 rectangle consumes
    30-odd gaussians where the whole plane consumes 384, and the next `noise` call in the
    session starts from wherever that left the generator. #93's caller passed no rectangle
    and needed none; this one is `SUPPORTS_MASKING` and does.
    """
    rnd = image_processor._reseed()                       # :873-877
    out = np.array(pixels, dtype=np.uint8, copy=True)
    height, width = out.shape
    x, y, w, h = ((0, 0, width, height) if roi is None
                  else tuple(int(v) for v in roi))
    for row in range(y, y + h):                           # :880
        for column in range(x, x + w):                    # :882
            while True:
                ran = image_plus.java_round_to_int(
                    rnd.next_gaussian() * standard_deviation)  # :885
                v = int(out[row, column]) + ran           # :886
                if 0 <= v <= 255:                         # :887
                    out[row, column] = v                  # :888
                    break                                 # :889
    return out


def convolve3x3(pixels, kernel, roi=None):
    """`convolve3x3(int[])`, ByteProcessor.java:514-557 — **rounds, then clamps.**

        int scale = 0;
        for (int i=0; i<kernel.length; i++) scale += kernel[i];   :522-523
        if (scale==0) scale = 1;                                  :524
        ...
        int sum = k1*v1 + k2*v2 + ... + k9*v9;                    :548-550
        sum = (sum+scale/2)/scale;   //add scale/2 to round       :551
        if (sum>255) sum = 255;                                   :552
        if (sum<0) sum = 0;                                       :553
        pixels[p] = (byte)sum;                                    :554

    **This is not the same method as `filter(int)` below**, although both are 3x3 and both
    walk the same pointers. `filter` has a `width==1` short circuit and hands its border
    ring to `filterEdge`; this one has neither, because its window clamps by construction
    (`image_processor.neighbourhood_3x3`). ij1 wrote the two separately and the difference
    is real: a 1-pixel-wide image goes through `filterEdge` under `filter` and through the
    ordinary loop here.

    **The rounding term is an integer division of a possibly negative `scale`**, and Java
    truncates toward zero — `float_processor.java_int_div` is the whole of that argument.
    On every kernel `ij.plugin.filter.Shadows` carries, `scale` is 1 and both divisions
    collapse; `shadows-reference.tsv`'s `kernels` group is what reaches them.

    `sum` is a Java `int` and Java `int` arithmetic wraps, so the accumulation goes through
    `float_processor.java_int_sum` term by term rather than being computed in `int64` and
    hoped over. Unreachable from an 8-bit image with a sane kernel — nine terms of at most
    255 each need a coefficient above 936,000 to overflow — and applied anyway, because the
    kernel is the caller's and nothing here bounds it.
    """
    from pyfiji.ij1 import float_processor, image_processor

    k = [int(v) for v in kernel]
    if len(k) != 9:
        raise ValueError(f"convolve3x3 wants nine coefficients, got {len(k)}")
    scale = sum(k)                                           # :522-523
    if scale == 0:                                           # :524
        scale = 1
    src = np.asarray(pixels, dtype=np.uint8)                 # :525, getPixelsCopy
    out = np.array(src, dtype=np.uint8, copy=True)
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if rw <= 0 or rh <= 0:
        return out
    total = np.zeros((rh, rw), dtype=np.int64)
    for coefficient, values in zip(k, window, strict=False):               # :548-550
        total = float_processor.java_int_sum(
            total + float_processor.java_int_sum(coefficient * values.astype(np.int64)))
    total = float_processor.java_int_div(
        total + float_processor.java_int_div(scale, 2), scale)        # :551
    out[ry:ry + rh, rx:rx + rw] = np.clip(total, 0, 255).astype(np.uint8)   # :552-554
    return out


# ---------------------------------------------------------------------------
# ByteProcessor.java:568-844 — the 3x3 neighbourhood filter and the four binary
# morphology doors that reach it. `Process ▸ Binary`'s Erode, Dilate, Open,
# Close-, Outline and Skeletonize all bottom out here
# ([#412](https://github.com/aseeber/PyFiji/issues/412)).
# ---------------------------------------------------------------------------

#: `ImageProcessor.java:58` — the six types every subclass's `filter(int)` shares.
#:
#: **They moved to `image_processor` on
#: [#427](https://github.com/aseeber/PyFiji/issues/427) and these are re-exports.** They
#: were declared here because this was the only class with a `filter` arm; that ticket gave
#: `ShortProcessor`, `FloatProcessor` and `ColorProcessor` one each, and a constant of
#: `ImageProcessor` that four subclasses must spell has exactly one right home. Kept
#: visible under this module's name as well because `tests/test_binary_rows.py` and
#: `_UNREAD_ARMS` below read them beside `ERODE`/`DILATE`, which really are this class's.
BLUR_MORE = image_processor.BLUR_MORE
FIND_EDGES = image_processor.FIND_EDGES
MEDIAN_FILTER = image_processor.MEDIAN_FILTER
MIN = image_processor.MIN
MAX = image_processor.MAX
CONVOLVE = image_processor.CONVOLVE

#: `ByteProcessor.java:15` — `static final int ERODE=10, DILATE=11`, **package-private and
#: only on this class**. The gap from `CONVOLVE`'s 5 to 10 is ij1's, not a transcription
#: artefact, and the two values are reachable from outside the package only through
#: `erode(count,background)` and `dilate(count,background)` below — which is why the
#: binary arms of the switch have no `ImageProcessor`-level name.
ERODE, DILATE = 10, 11

#: Empty as of B34-1: all five non-binary `filter` arms (`BLUR_MORE`, `FIND_EDGES`,
#: `MEDIAN_FILTER`, `MIN`, `MAX`) are now transcribed. Kept as an empty dict for API
#: stability.
_UNREAD_ARMS = {}

#: All five non-binary filter arms `filter_` computes. `filter_edge` computes
#: `BLUR_MORE`, `FIND_EDGES`, `MIN`, and `MAX` (plus binary `ERODE`/`DILATE`), while
#: `MEDIAN_FILTER` (and any unknown filter type) writes `0` on the 1-pixel edge ring per
#: `ByteProcessor.java:686, 706-776`.
_READ_ARMS = (BLUR_MORE, FIND_EDGES, MEDIAN_FILTER, MIN, MAX)


def _blur_more(p):
    """`case BLUR_MORE`, ByteProcessor.java:599-601 and :708-710 — *identical twice*.

        sum = (p1+p2+p3+p4+p5+p6+p7+p8+p9+4)/9;

    The `+4` is the rounding term for an integer division by 9 and it is **not** `/2` of the
    divisor: `9/2` is 4 in Java, so the constant ij1 writes out is `scale/2` computed by
    hand. Every term is a `&0xff` so the sum cannot be negative and Java's truncation toward
    zero and a floor are the same thing here — written with `java_int_div` anyway, because
    the short and float arms of this same switch are *not* integer divisions at all and the
    three read alike only if each says which it is.

    `p` is the nine neighbours in ij1's `p1 p2 p3 / p4 p5 p6 / p7 p8 p9` order, which is
    what both `filter_`'s window and `filter_edge`'s list are.
    """
    from pyfiji.ij1 import float_processor

    total = p[0] + p[1] + p[2] + p[3] + p[4] + p[5] + p[6] + p[7] + p[8]
    return float_processor.java_int_div(total + 4, 9)             # :600


_ISQRT_255_LUT: np.ndarray | None = None
_ORIG_JAVA_INT = None


def _find_edges(p):
    """`case FIND_EDGES`, ByteProcessor.java:602-607 and :711-716 — a 3x3 Sobel, clamped high.

        sum1 = p1 + 2*p2 + p3 - p7 - 2*p8 - p9;
        sum2 = p1 + 2*p4 + p7 - p3 - 2*p6 - p9;
        sum = (int)Math.sqrt(sum1*sum1 + sum2*sum2);
        if (sum> 255) sum = 255;

    **`(int)` of a `double`, so it truncates where `BLUR_MORE` above rounds** — the two arms
    of one switch disagree about that, and a transcription that reached for `round` on both
    would be wrong on exactly half the rows this backs. `float_processor.java_int` is the
    cast.

    **And there is no low clamp.** `sqrt` cannot be negative, so ij1 needs none; the byte
    store is a `(byte)sum` with `sum` already in 0..255. `_UNREAD_ARMS`' siblings below the
    16-bit and 32-bit versions of this arm clamp differently again — the short one clamps at
    65535 and computes in `double` throughout, and the float one **does not clamp at all**.
    """
    global _ISQRT_255_LUT, _ORIG_JAVA_INT
    from pyfiji.ij1 import float_processor

    if _ORIG_JAVA_INT is None:
        _ORIG_JAVA_INT = float_processor.java_int
    sum1 = p[0] + 2 * p[1] + p[2] - p[6] - 2 * p[7] - p[8]        # :603
    sum2 = p[0] + 2 * p[3] + p[6] - p[2] - 2 * p[5] - p[8]        # :604
    sq = sum1 * sum1 + sum2 * sum2
    if float_processor.java_int is _ORIG_JAVA_INT:
        if isinstance(sq, np.ndarray):
            if _ISQRT_255_LUT is None:
                import math
                _ISQRT_255_LUT = np.fromiter(
                    (math.isqrt(i) for i in range(65026)), dtype=np.uint8, count=65026
                )
            return _ISQRT_255_LUT[np.minimum(sq, 65025)]          # :605-606 (bit-exact 0..255)
        import math
        return min(math.isqrt(int(sq)), 255)                      # :605-606
    total = float_processor.java_int(np.sqrt(np.asarray(
        sq, dtype=np.float64)))                                   # :605
    return np.minimum(total, 255)                                 # :606


def _median(p):
    """`findMedian(int[])`, ByteProcessor.java:846-863 — 5th largest of 9 neighbours."""
    return np.partition(np.stack(p, axis=0), 4, axis=0)[4]


def _min(p):
    """`case MIN`, ByteProcessor.java:611-621 — 3x3 minimum."""
    return np.minimum.reduce(p)


def _max(p):
    """`case MAX`, ByteProcessor.java:622-632 — 3x3 maximum."""
    return np.maximum.reduce(p)


def _roi_bounds(pixels, roi):
    """`ImageProcessor.setRoi`'s `xMin`/`xMax`/`yMin`/`yMax`, ImageProcessor.java:881-884.

        xMin = Math.max(roiX, 1);
        xMax = Math.min(roiX + roiWidth - 1, width - 2);
        yMin = Math.max(roiY, 1);
        yMax = Math.min(roiY + roiHeight - 1, height - 2);

    **The interior, and it is the roi's intersection with it rather than the roi.** Every
    3x3 filter in ij1 loops these four and therefore never reads off the array: the border
    ring is handed to `filter_edge` instead, and a roi that does not touch the border does
    not reach `filter_edge` at all — the four guards at `:678-681` test exactly that.

    `roi=None` is `resetRoi()` (`ImageProcessor.java:952-957`), which sets the same four
    **directly** to `1`, `width-2`, `1`, `height-2` rather than through the clamp. The same
    numbers a full-plane rectangle gives, which is why one arm serves both.
    """
    height, width = pixels.shape
    if roi is None:                                          # :954
        return 1, width - 2, 1, height - 2
    roi_x, roi_y, roi_w, roi_h = (int(v) for v in roi)
    return (max(roi_x, 1), min(roi_x + roi_w - 1, width - 2),
            max(roi_y, 1), min(roi_y + roi_h - 1, height - 2))


def _edge_pixel(pixels2, x, y):
    """`getEdgePixel`, ByteProcessor.java:782-788 — **clamped**, i.e. edge replication."""
    height, width = pixels2.shape
    x = 0 if x <= 0 else (width - 1 if x >= width else x)     # :783-784
    y = 0 if y <= 0 else (height - 1 if y >= height else y)   # :785-786
    return int(pixels2[y, x])                                 # :787


def _edge_pixel_const(pixels2, value, x, y):
    """`getEdgePixel0`/`getEdgePixel1`, ByteProcessor.java:790-802 — **one body twice**.

    ij1 writes them out separately, one taking `background` and one `foreground`, and the
    bodies are identical: out of bounds answers the argument, in bounds answers the pixel.
    Folded into one here with the value as the parameter it already was, because two
    spellings of one body is how the two would drift — and the *choice* between them, which
    is the part that carries meaning, stays where ij1 has it, in `filter_edge`'s branch.
    """
    height, width = pixels2.shape
    if x < 0 or x > width - 1 or y < 0 or y > height - 1:      # :791 / :798
        return value
    return int(pixels2[y, x])                                 # :794 / :801


def _binary_step(p, centre_is, other_is, binary_count):
    """The body of the `ERODE` and `DILATE` arms, which are one rule at two polarities.

    `ByteProcessor.java:635-653` and `:654-672` are twenty lines each and differ only in
    which value is tested. Both read:

        if the centre already holds `centre_is`, keep it;
        otherwise count how many of the eight neighbours hold `centre_is`,
        and take it when that count reaches `binaryCount`, else take `other_is`.

    So an erode with `binaryCount == 1` removes any foreground pixel with a single
    background neighbour, and one with `binaryCount == 8` removes only pixels wholly
    surrounded by background — **the larger the count, the less an erode eats.** That is
    the opposite of what the dialog's *Count (1-8)* label suggests, and it is worth
    stating, because it is the one thing about this row a reader will guess backwards.

    `p` is the nine neighbours in ij1's own order — `p1 p2 p3 / p4 p5 p6 / p7 p8 p9`, the
    layout the javadoc at `:560-566` draws — so `p[4]` is the centre.
    """
    if p[4] == centre_is:
        return centre_is
    count = sum(1 for i in (0, 1, 2, 3, 5, 6, 7, 8) if p[i] == centre_is)
    return centre_is if count >= binary_count else other_is


def filter_edge(pixels, pixels2, filter_type, n, x, y, xinc, yinc,
                binary_count, binary_background, pad_edges):
    """`filterEdge`, ByteProcessor.java:684-780 — the border ring, `n` pixels of it.

    Walks `n` steps from `(x, y)` by `(xinc, yinc)`, reading the **pre-filter** copy
    `pixels2` and writing `pixels`, so it may be run before or after the interior loop
    without changing the answer. The write at `:777` is `pixels[x+y*width]` with **no
    bounds test**, where `ByteProcessor.drawPixel` has one; the walks stay inside because
    `filter_` derives every one of them from a clipped roi.

    **The three-way branch at `:693-705` is where `Prefs.padEdges` lives, and it is not
    symmetric between the two operations:**

        (!padEdges && ERODE) || DILATE    out of bounds reads BACKGROUND
        padEdges && ERODE                 out of bounds reads FOREGROUND
        anything else                     out of bounds reads the nearest pixel

    `DILATE` takes the first arm *whatever `padEdges` says* — the `|| type==DILATE` sits
    outside the `padEdges` test — so the checkbox labelled *Pad edges when eroding* really
    does mean when eroding, and `Close-` (dilate then erode) feels it on its second half
    only. With padding off an erode sees background beyond the edge and eats any object
    touching the border; with it on it sees foreground and the object survives.

    **The third arm is the one `Process ▸ Smooth` and `Process ▸ Find Edges` take**, and it
    was unreachable until [#427](https://github.com/aseeber/PyFiji/issues/427): `ERODE` and
    `DILATE` partition the first two between them, so while `Process ▸ Binary` was the only
    caller nothing replicated an edge here. `BLUR_MORE` and `FIND_EDGES` match neither test,
    so both fall through to `getEdgePixel`'s clamp — which means the border ring of a
    smoothed image is a mean over a window with **repeated** pixels in it and not a mean
    over five or six, and `filters-reference.tsv`'s `tiny8` rows are where that shows.
    """
    if filter_type == BLUR_MORE:                              # :701-704, :708-710
        if n <= 0:
            return
        height, width = pixels2.shape
        idx = np.arange(n, dtype=np.intp)
        xs = x + idx * xinc
        ys = y + idx * yinc
        xm = np.clip(xs - 1, 0, width - 1)
        x0 = np.clip(xs, 0, width - 1)
        xp = np.clip(xs + 1, 0, width - 1)
        ym = np.clip(ys - 1, 0, height - 1)
        y0 = np.clip(ys, 0, height - 1)
        yp = np.clip(ys + 1, 0, height - 1)
        total = (
            pixels2[ym, xm].astype(np.int32)
            + pixels2[ym, x0].astype(np.int32)
            + pixels2[ym, xp].astype(np.int32)
            + pixels2[y0, xm].astype(np.int32)
            + pixels2[y0, x0].astype(np.int32)
            + pixels2[y0, xp].astype(np.int32)
            + pixels2[yp, xm].astype(np.int32)
            + pixels2[yp, x0].astype(np.int32)
            + pixels2[yp, xp].astype(np.int32)
        )
        pixels[ys, xs] = ((total + 4) // 9).astype(pixels.dtype)
        return
    if filter_type == FIND_EDGES:                             # :701-704, :711-716
        if n <= 0:
            return
        height, width = pixels2.shape
        idx = np.arange(n, dtype=np.intp)
        xs = x + idx * xinc
        ys = y + idx * yinc
        xm = np.clip(xs - 1, 0, width - 1)
        x0 = np.clip(xs, 0, width - 1)
        xp = np.clip(xs + 1, 0, width - 1)
        ym = np.clip(ys - 1, 0, height - 1)
        y0 = np.clip(ys, 0, height - 1)
        yp = np.clip(ys + 1, 0, height - 1)
        p_edge = (
            pixels2[ym, xm].astype(np.int32),
            pixels2[ym, x0].astype(np.int32),
            pixels2[ym, xp].astype(np.int32),
            pixels2[y0, xm].astype(np.int32),
            pixels2[y0, x0].astype(np.int32),
            pixels2[y0, xp].astype(np.int32),
            pixels2[yp, xm].astype(np.int32),
            pixels2[yp, x0].astype(np.int32),
            pixels2[yp, xp].astype(np.int32),
        )
        pixels[ys, xs] = _find_edges(p_edge).astype(pixels.dtype)
        return
    fg = 255 - binary_background                              # :688
    bg = binary_background                                    # :689
    for _ in range(n):                                        # :692
        if (not pad_edges and filter_type == ERODE) or filter_type == DILATE:  # :693
            p = [_edge_pixel_const(pixels2, bg, x + dx, y + dy)                 # :694-696
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        elif pad_edges and filter_type == ERODE:                                # :697
            p = [_edge_pixel_const(pixels2, fg, x + dx, y + dy)                 # :698-700
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        else:                                                                   # :701
            p = [_edge_pixel(pixels2, x + dx, y + dy)                           # :702-704
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        if filter_type == BLUR_MORE:                          # :708-710
            value = int(_blur_more(p))
        elif filter_type == FIND_EDGES:                       # :711-716
            value = int(_find_edges(p))
        elif filter_type == MIN:                              # :716-726
            value = int(min(p))
        elif filter_type == MAX:                              # :727-737
            value = int(max(p))
        elif filter_type == ERODE:                            # :738-756
            value = _binary_step(p, bg, fg, binary_count)
        elif filter_type == DILATE:                           # :757-775
            value = _binary_step(p, fg, bg, binary_count)
        else:                                                 # :686 (MEDIAN_FILTER / default)
            value = 0
        pixels[y, x] = value                                  # :777
        x += xinc                                             # :778
        y += yinc


def filter_(pixels, filter_type, roi=None, binary_count=1, binary_background=0,
            pad_edges=False, pixels2=None):
    """`filter(int)`, ByteProcessor.java:568-682 — **the interior, then four edges**.

    Returns a new array; ij1 writes `pixels` in place while reading the copy `pixels2`
    (`:570`, `:675`), and the separation of the two is the whole reason the 3x3 answer does
    not depend on the scan order. `pixels2=None` makes that copy here.

    **`pixels2` is a parameter because `getPixelsCopy` is not always a copy.**
    `ImageProcessor.setSnapshotCopyMode(true)` (`ImageProcessor.java:2688-2690`) makes the
    *next* `getPixelsCopy` hand back the snapshot buffer itself and clear the flag
    (`ByteProcessor.java:401-410`) — one-shot, an allocation saved, and `Binary.run:122`
    sets it before every one of its arms. It is unobservable exactly when the snapshot
    still equals the pixels, which is the only state a `PlugInFilterRunner` call can be in:
    the runner snapshots before `run`, and `Binary` writes nothing before its first filter.
    `tests/test_binary_rows.py` §2 asserts that premise rather than assuming it, and this
    parameter is where a caller holding a *stale* snapshot would have to say so.

    **All seven filter arms are transcribed**: binary `ERODE`/`DILATE`, `BLUR_MORE`,
    `FIND_EDGES`, `MEDIAN_FILTER` (`:608-610`, writing `0` on the border ring in
    `filter_edge` because `:706-776` has no `MEDIAN_FILTER` case), `MIN`, and `MAX`. Any
    unknown filter type writes `0` in both interior and edge loops (`:575`, `:686`).

    **Sharpen is not here at all and that is the asymmetry worth knowing.**
    `ImageProcessor.sharpen()` (`:1639-1646`) is a nine-integer kernel and
    `convolve3x3(kernel)`, not a `filter` type — so of the three rows that look like one
    family in the menu, two go through this function's clamped `filterEdge` ring and one
    goes through `convolve3x3`'s replicated window, and the two disagree about the border of
    a 1-pixel-wide image. `docs/wayfinder/filters-rows.md` §3 is that comparison.
    """
    src = (np.array(pixels, dtype=np.uint8, copy=True) if pixels2 is None
           else np.asarray(pixels2, dtype=np.uint8))          # :570
    out = np.array(pixels, dtype=np.uint8, copy=True)
    height, width = out.shape
    roi_x, roi_y, roi_w, roi_h = ((0, 0, width, height) if roi is None
                                  else tuple(int(v) for v in roi))
    x_min, x_max, y_min, y_max = _roi_bounds(out, roi)
    fg = 255 - binary_background                              # :580
    bg = binary_background
    if width == 1:                                            # :571-574
        filter_edge(out, src, filter_type, roi_h, roi_x, roi_y, 0, 1,
                    binary_count, binary_background, pad_edges)
        return out
    if x_max >= x_min and y_max >= y_min:
        # `:581-596`'s sliding `p1..p9`, as nine shifted views of one array. ij1 carries
        # six of the nine across each step of `x` and reads three; the window is the same
        # 3x3 either way, and `_binary_step`'s docstring holds the rule they feed.
        win = [src[y_min - 1 + dy:y_max + dy, x_min - 1 + dx:x_max + dx]
               for dy in (0, 1, 2) for dx in (0, 1, 2)]
        if filter_type in _READ_ARMS:
            # **The interior is `xMin..xMax` and every neighbour of it is in bounds**, which
            # is what `_roi_bounds` computes and why these arms need no clamp here: the ring
            # where a neighbour would fall off the array is `filter_edge`'s, below.
            if filter_type == BLUR_MORE:
                out[y_min:y_max + 1, x_min:x_max + 1] = _blur_more(
                    [w.astype(np.int64) for w in win]).astype(np.uint8)       # :675
            elif filter_type == FIND_EDGES:
                out[y_min:y_max + 1, x_min:x_max + 1] = _find_edges(
                    [w.astype(np.int64) for w in win]).astype(np.uint8)       # :675
            elif filter_type == MEDIAN_FILTER:
                out[y_min:y_max + 1, x_min:x_max + 1] = _median(win)          # :608-610
            elif filter_type == MIN:
                out[y_min:y_max + 1, x_min:x_max + 1] = _min(win)             # :611-621
            else:
                out[y_min:y_max + 1, x_min:x_max + 1] = _max(win)             # :622-632
        elif filter_type in (ERODE, DILATE):
            centre_is, other_is = ((bg, fg) if filter_type == ERODE else (fg, bg))
            count = np.zeros(win[4].shape, dtype=np.int16)
            for i in (0, 1, 2, 3, 5, 6, 7, 8):                # :639-647 / :658-666
                count += (win[i] == centre_is)
            keep = win[4] == centre_is                        # :636 / :655
            taken = np.where(count >= binary_count, centre_is, other_is)  # :648-651/:667-670
            out[y_min:y_max + 1, x_min:x_max + 1] = np.where(keep, centre_is, taken)
        else:
            out[y_min:y_max + 1, x_min:x_max + 1] = 0         # :575, sum stays 0
    # `:678-681`. The first two start at the **roi's** corner and not at the image's, so a
    # roi whose left edge is column 1 has that column written twice — once by the interior
    # loop above and once here, with the edge rule winning. Transcribed as ij1 has it.
    if x_min == 1:                                            # :678
        filter_edge(out, src, filter_type, roi_h, roi_x, roi_y, 0, 1,
                    binary_count, binary_background, pad_edges)
    if y_min == 1:                                            # :679
        filter_edge(out, src, filter_type, roi_w, roi_x, roi_y, 1, 0,
                    binary_count, binary_background, pad_edges)
    if x_max == width - 2:                                    # :680
        filter_edge(out, src, filter_type, roi_h, width - 1, roi_y, 0, 1,
                    binary_count, binary_background, pad_edges)
    if y_max == height - 2:                                   # :681
        filter_edge(out, src, filter_type, roi_w, roi_x, height - 1, 1, 0,
                    binary_count, binary_background, pad_edges)
    return out


def erode(pixels, count=None, background=None, roi=None, pad_edges=False,
          pixels2=None, *, inverted_lut=False):
    """`erode()` (`:804-809`) and `erode(int count, int background)` (`:818-822`).

    When called with `count` and `background` (`erode(pixels, count, background, ...)`),
    runs binary `filter_(ERODE)`. When called without them (or with `inverted_lut=True/False`
    or `(pixels, roi)`), runs the greyscale 3x3 morphological erode
    `filter(isInvertedLut() ? MIN : MAX)`.
    """
    if background is None:
        if isinstance(count, bool):
            inverted_lut = count
        elif count is not None and roi is None:
            roi = count
        return filter_(pixels, MIN if inverted_lut else MAX, roi)             # :805-808
    return filter_(pixels, ERODE, roi, count, background, pad_edges, pixels2)   # :819-821


def dilate(pixels, count=None, background=None, roi=None, pad_edges=False,
           pixels2=None, *, inverted_lut=False):
    """`dilate()` (`:811-816`) and `dilate(int count, int background)` (`:824-828`).

    When called with `count` and `background`, runs binary `filter_(DILATE)`. Otherwise runs
    the greyscale 3x3 morphological dilate `filter(isInvertedLut() ? MAX : MIN)`.
    """
    if background is None:
        if isinstance(count, bool):
            inverted_lut = count
        elif count is not None and roi is None:
            roi = count
        return filter_(pixels, MAX if inverted_lut else MIN, roi)             # :812-815
    return filter_(pixels, DILATE, roi, count, background, pad_edges, pixels2)  # :825-827


def median_filter(pixels, roi=None):
    """`medianFilter()`, ByteProcessor.java:865-867 — `filter(MEDIAN_FILTER)`."""
    return filter_(pixels, MEDIAN_FILTER, roi)


def auto_threshold(pixels, roi=None):
    """`autoThreshold()`, ImageProcessor.java:2574-2582.

    Computes the 256-bin histogram via `image_statistics.get_histogram`, passes it to
    `auto_thresholder.ij_iso_data`, and returns `threshold(pixels, level)`.
    """
    from pyfiji.ij1 import auto_thresholder, image_statistics

    arr = np.asarray(pixels, dtype=np.uint8)
    plane = image_processor.Plane(arr, image_processor.GRAY8, None, None, None)
    hist = image_statistics.get_histogram(plane, rect=roi).tolist()
    level = auto_thresholder.ij_iso_data(hist)
    return threshold(arr, level)


def outline(pixels, inverted_lut, roi=None):
    """`outline()`, ByteProcessor.java:830-832 — `new BinaryProcessor(this).outline()`.

    One statement, and the whole of it is a delegation to a class whose constructor shares
    this one's pixel array by reference (`BinaryProcessor.java:13-17`). `inverted_lut` is
    the *parent's*, because `BinaryProcessor.process` reads `parent.isInvertedLut()` and
    not its own — the child was built with `super(w, h, pixels, colorModel)` and would
    answer the same, so ij1's indirection through `parent` is belt and braces. Passed
    explicitly here for `binary_processor.process`'s reason: a `Plane` is not a processor
    and has no parent to ask.
    """
    from pyfiji.ij1 import binary_processor

    return binary_processor.outline(pixels, inverted_lut, roi)


def skeletonize(pixels, foreground):
    """`skeletonize(int foreground)`, ByteProcessor.java:842-844.

    The no-argument `skeletonize()` at `:835-837` is the same delegation with the
    foreground read off the LUT (`BinaryProcessor.java:115-118`);
    `Binary.skeletonize:176-179` computes the same value itself and calls this overload, so
    the other one has no caller on any PyFiji path.
    """
    from pyfiji.ij1 import binary_processor

    return binary_processor.skeletonize(pixels, foreground)
