"""TRANSCRIPTION — ij/process/ShortProcessor.java, 16-bit pixels to screen.

`create8BitImage` is the drawing half; `copy_bits` and `set_pixels_from_float` at the
foot of the module are the Image Calculator half ([#86](https://github.com/aseeber/PyFiji/issues/86)),
and the one word that separates this file's `copyBits` from `ByteProcessor`'s is the
finding `docs/wayfinder/image-calculator.md` §1 is about.
"""

import numpy as np

from pyfiji.ij1 import float_processor, image_plus, image_processor, shortfall


def to_display(img16, dmin, dmax):
    """ShortProcessor.create8BitImage, ShortProcessor.java:125 — apply the
    display range and produce the 8-bit image actually drawn.

    Two things to keep exactly:

      scale = 256.0/(max-min+1)     NOT 255/range. The +1 and the 256 both
                                    matter; using 255/range shifts every grey
                                    level by up to one step, which is visible as
                                    banding on a smooth gradient.
      value*scale + 0.5             then clamp to 255 — round-half-up, applied
                                    after scaling, not before.

    The display range is a LUT rewrite and never a pixel change (trap #2): the
    16-bit data is untouched, so widening the range back recovers everything.
    8-bit and 32-bit use two *different* formulas, not this one.
    """
    scale = 256.0 / (dmax - dmin + 1)
    v = img16.astype(np.int32) - int(dmin)
    np.clip(v, 0, None, out=v)
    v = (v * scale + 0.5).astype(np.int32)
    return np.clip(v, 0, 255).astype(np.uint8)


def set_pixels_from_float(pixels32):
    """`ShortProcessor.setPixels(int channelNumber, FloatProcessor fp)`,
    ShortProcessor.java:1236-1252 — `ByteProcessor`'s at a wider clamp.

        value = fPixels[i] + 0.5f;
        if (value<0f) value = 0f;
        if (value>65535f) value = 65535f;
        pixels[i] = (short)value;

    The `+ 0.5f` is still in **float32**, which matters more here: `65535f` is exactly
    representable but a float32 cannot separate 65534.5 from 65534.6, so the rounding
    happens at the precision of the buffer and not of the arithmetic that filled it.

    Reached by `copy_bits`' `temporaryFloat` arm and by nothing else here —
    `TypeConverter` has no non-scaling float-to-short branch that calls it, unlike the
    8-bit side. The reference's `a16 / a32` MULTIPLY and DIVIDE rows are what assert it,
    and they exist because #86's transcription pass found the first fourteen pairs had no
    16-bit destination against a 32-bit source.
    """
    value = float_processor.java_float(np.asarray(pixels32)) + np.float32(0.5)   # :1246
    value = np.where(value < np.float32(0), np.float32(0), value)                # :1247
    value = np.where(value > np.float32(65535), np.float32(65535), value)        # :1248
    return (float_processor.java_int(value) & 0xFFFF).astype(np.uint16)          # :1249


def copy_bits(dst, src, xloc, yloc, mode):
    """`ShortProcessor.copyBits`, ShortProcessor.java:449-461.

    Line for line `ByteProcessor.copyBits` with **two words changed**, and both change
    pixels:

        ip = ip.convertToShort(false);      // ByteProcessor passes `true`
        new ShortBlitter(this).copyBits(..) // and a blitter that overflows int32

    **`false` is the finding.** A 16-bit destination does *not* scale its source by the
    source's display range, where an 8-bit one does. So `a16 / a8` copies the byte values
    straight in and `a8 / a16` rescales — the same two images, opposite directions, two
    different arithmetics, and neither file carries a comment about the other.

    A 32-bit source therefore **truncates** into 16 bits rather than rescaling
    (`type_converter.convert_float_to_short`'s second arm): the reference's `a16 / a32`
    `Copy` row records `1e6` arriving as 65535 and `-1000.5` as 0.

    `temporaryFloat` is the same two modes on the same condition (`:452`), so MULTIPLY
    and DIVIDE with a 32-bit source escape both the truncation and the int32 overflow.
    """
    from pyfiji.ij1 import blitter, image_processor

    temporary_float = (src.bit_depth == 32
                       and mode in (blitter.MULTIPLY, blitter.DIVIDE))       # :452
    if temporary_float:
        ip_float = image_processor.convert_to_float_processor(dst)           # :454
        blitter.float_blit(ip_float.pixels, src.pixels, xloc, yloc, mode)    # :455
        dst.pixels[...] = set_pixels_from_float(ip_float.pixels)             # :456
        # `:1251` — `setMinAndMax(fp.getMin(), fp.getMax())`, which
        # `ShortProcessor.java:265-273` rounds and which has **no `max<min` guard**
        # where `ByteProcessor`'s returns early. `ImageCalculator.doOperation:268-269`
        # then resets it, because a ShortProcessor is not a ByteProcessor — so on this
        # path the stored range never reaches a pixel.
        lo, hi = ip_float.range()
        return dst.like(dst.pixels, dmin=float(image_plus.java_round_to_int(lo)),
                        dmax=float(image_plus.java_round_to_int(hi)))
    converted = image_processor.convert_to_short(src, False)                 # :458
    blitter.short_blit(dst.pixels, converted.pixels, xloc, yloc, mode)       # :459
    return dst


def add(pixels, value):
    """`add(int)` -> `process(ADD, value)`, ShortProcessor.java:600 and :479-565.

    **`ShortProcessor` redeclares `add`, and that is the whole reason this exists.**
    `ImageProcessor.process` is `private`, so an inherited `add` would take the 8-bit
    256-entry LUT path and clamp a 16-bit image to 255 — see
    `image_processor.process_table`. The two-line redeclaration at `:600-601` is what
    routes it here instead.

    The ADD arm, with the offset the signed-16-bit case needs:

        int offset = isSigned16Bit()?32768:0;
        v1 = (pixels[i]&0xffff) - offset;
        case ADD: v2 = v1 + intValue;
        v2 += offset;
        if (v2 < 0) v2 = 0;
        if (v2 > 65535) v2 = 65535;
        pixels[i++] = (short)v2;

    **`offset` cancels for ADD** — subtracted from the pixel and added back to the result — so a
    signed image adds exactly as an unsigned one does. A first draft took `signed_16_bit` as a
    parameter and set the offset from it, arguing that the cancellation is a property of ADD
    rather than of `process`; #93's mutation pass then showed the parameter **cannot change an
    answer**, because a mutant that set the offset unconditionally to 32768 survived. That is
    `CONTEXT.md`'s fortieth caution from the other side: a condition PyFiji adds needs the same
    justification as a divergence, and one that no input can distinguish has none. So the
    parameter is gone and the cancellation is stated instead.

    It stays a fact worth knowing rather than a fact worth encoding, because ij1's offset is
    **not** inert in general: `INVERT` and `GAMMA` read `min2`/`max2`, which are offset too, and
    there the signed and unsigned arms genuinely differ. This function serves ADD alone.

    **`process` reads `getMin()` and `getMax()` before the switch** (`:481-484`) even for ADD,
    which triggers `findMinAndMax` on a processor whose range is unset — so `add` has a
    *side effect* on `minMaxSet` that ADD's own arithmetic never uses. It is invisible on the
    one path here, because `createShortImage` overwrites the range with `setMinAndMax(0,
    65535)` at `:305` regardless; the range is therefore not returned from this function, and
    the caller that needs the scan does it itself.
    """
    # `:482`'s `offset` is not written: for ADD it is subtracted at `:492` and added back at
    # `:557`, so the two lines are the identity whichever arm ij1 took. See the docstring.
    v1 = np.asarray(pixels, dtype=np.int64)               # :492
    v2 = v1 + int(value)                                  # :505
    return np.clip(v2, 0, 65535).astype(np.uint16)        # :558-562


def multiply(pixels, value, signed_16_bit=False):
    """`multiply(double)` -> `process(MULT, value)`, ShortProcessor.java:603 and :479-563.

    The MULT arm, with the offset:

        int offset = isSigned16Bit()?32768:0;
        v1 = (pixels[i]&0xffff) - offset;
        case MULT: v2 = (int)Math.round(v1*value);
        v2 += offset;
        if (v2 < 0) v2 = 0;
        if (v2 > 65535) v2 = 65535;
        pixels[i++] = (short)v2;

    **`signed_16_bit` is a parameter here where `add` above does not have one, and the reason
    is the arithmetic rather than a preference.** For ADD the offset is subtracted from the
    pixel and added back to the result, so it cancels and #93's mutation pass proved no input
    could distinguish it — the parameter went. For MULT the multiplication happens *between*
    those two lines, so `(p - 32768)*v + 32768` is not `p*v`: a signed image's zero is 32768
    and the product is taken about that zero instead of about 0. Measured on the same two
    specimens with and without the table (#95's `mult` and `signed` groups), where
    `multiply(0)` returns all-zeros unsigned and all-**32768** signed.

    So this is `CONTEXT.md`'s fortieth caution satisfied rather than dodged: the condition
    earns its place because a reference row separates its two branches.

    **Both narrowings are live.** `Math.round` returns a `long` and the assignment truncates
    it to `int`, so `multiply(1e6)` on a pixel of 32768 gives a product of 3.2768e10, a long
    of 32768000000, and an `int` of -1591738368 — which the clamp lifts to **0**, not to
    65535. Two of #95's `wide16` rows are that exact fall, and `image_plus.java_round_to_int`
    is the expression; the array form is used here because a slice is a quarter of a million
    pixels and the rule must not be written twice.

    `process` also reads `getMin()` and `getMax()` before the switch (`:481-484`), which MULT
    never uses but which caches a range on a processor whose `minMaxSet` was false. That
    side effect *is* observable — a 16-bit multiply leaves the display range describing the
    **pre**-multiply pixels — and it belongs to the caller rather than here, so
    `image_processor.multiply` reads the range before delegating. `FloatProcessor.process`
    reads them only for INVERT, so the same call on a 32-bit image rescans afterwards; the
    two are the same specimen and the same argument in #95's `mult` group.
    """
    offset = 32768 if signed_16_bit else 0                # :483
    v1 = np.asarray(pixels, dtype=np.int64) - offset      # :492
    # `errstate` because `0 * Infinity` is an invalid operation and Java's answer to it is
    # NaN, which `java_round_to_int_array` then sends to 0 exactly as `Math.round` does. Only
    # the warning is unwanted; no value changes.
    with np.errstate(invalid="ignore"):
        v2 = image_plus.java_round_to_int_array(v1 * float(value))   # :507
    v2 = v2 + offset                                      # :557
    return np.clip(v2, 0, 65535).astype(np.uint16)        # :558-562


def process(pixels, op, value, signed_16_bit=False, dmin=0.0, dmax=0.0):
    """`process(int,double)`, ShortProcessor.java:479-565 — **the whole switch, per pixel**.

    `ShortProcessor` overrides `process` (`:479`, `protected` rather than
    `ImageProcessor`'s `private`) and redeclares every arithmetic method that would
    otherwise reach the inherited 256-entry LUT, so this is the method thirteen of
    `Process ▸ Math`'s rows land in on a 16-bit image. `add` and `multiply` above are its two
    named arms, kept as separate functions because they had callers before this one existed
    and because their docstrings carry #93's and #95's findings; both now delegate here, so
    there is one loop rather than three.

    THE FOUR VALUES READ BEFORE THE LOOP, AND WHY TWO OF THEM ARE PARAMETERS
    ======================================================================

        double range = getMax()-getMin();
        int offset = isSigned16Bit()?32768:0;
        int min2 = (int)getMin() - offset;
        int max2 = (int)getMax() - offset;
        int intValue = (int)value;

    `getMin()`/`getMax()` are the **display range**, not the pixel extremes, and reading them
    is not free: `ShortProcessor.getMin` scans and caches when `minMaxSet` is false
    (`:248-256`). A `Plane` cannot know whether its range was set, so `dmin`/`dmax` arrive
    here already resolved by `image_processor.process`, which calls `Plane.range()` — the
    transcription of exactly that scan-or-read — before delegating. That is the same
    arrangement `multiply` already documents, generalised: the *caller* owns the read
    because the side effect on `minMaxSet` is the caller's to carry.

    **`range` is a `double` and `min2`/`max2` are `int`s of the same two numbers**, which is
    not redundancy: `GAMMA` uses `range` and `LOG`/`EXP` use `max2`, so a display range of
    `10.7 .. 100.2` gives `range = 89.5` and `max2 = 100`. GAMMA has no caller here (see
    `image_processor.TABLE_OPS`) so `range` is unused and absent; `min2` and `max2` are not.

    **`offset` is the signed-16-bit shift and it does not cancel outside ADD.** `v1` is the
    pixel minus it and `v2 += offset` puts it back, so for a sum the two lines are the
    identity — #93 proved no input could distinguish them — but `MULT`, `LOG`, `SQR` and the
    rest take their expression *about the shifted zero*, and `min2`/`max2` are shifted with
    it. `multiply` above says the same thing for one arm; here it is the general rule.

    THE ARMS THAT ARE NOT PER-PIXEL EXPRESSIONS
    ==========================================

    Three deserve reading before they are trusted:

      * **`LOG` divides by `Math.log(max2)`** (`:527`), so a display range whose top is 1
        divides by zero and every non-zero pixel becomes `(int)Infinity` —
        `Integer.MAX_VALUE`, which the clamp lifts to 65535. A top of 0 gives `log(0)` and a
        NaN, whose `(int)` is 0. Both are Java's answers and both are reproduced rather than
        guarded, because a guard here would be PyFiji's opinion.
      * **`EXP` multiplies by `Math.log(max2)/max2`** (`:530`), the same scale inverted, so
        the pair round-trips a pixel through the *display* range where the 8-bit table
        round-trips it through 0..255. That is the one place the two implementations of one
        menu row differ in kind rather than in width.
      * **`SQR` widens to `double` first** — `double d1 = v1; v2 = (int)(d1*d1)` (`:533-535`)
        — so 65535 squared is 4.29e9, which overflows `int` and **saturates** to
        `Integer.MAX_VALUE` under JLS §5.1.3 rather than wrapping. `wide16` carries 65535 and
        its `sqr` row is that cell.

    `MINIMUM` and `MAXIMUM` compare `v1` against the **`double`** `value` and assign the
    `int` — `if (v1<value) v2 = intValue` (`:539-543`) — so a fractional bound and its
    truncation are two different numbers in one line, exactly as the 8-bit table does it.
    """
    if op not in image_processor.TABLE_OPS and op != image_processor.ABS:
        raise shortfall.NotTranscribed(
            f"ShortProcessor.process's op {op} (:479-565): INVERT (:495-497), FILL "
            f"(:498-500) and GAMMA (:518-523) have no caller in PyFiji")

    offset = 32768 if signed_16_bit else 0                 # :483
    # `min2` (`:484`) and `range` (`:481`) are read here by ij1 and **not** here, because
    # the only two arms that use them are `INVERT` and `GAMMA` and neither has a caller.
    # Named rather than computed and discarded: a variable no arm reads is a line a reader
    # has to prove inert, and `dmin` is still a parameter because it is half of what
    # `Plane.range()` had to resolve for `max2`.
    max2 = int(float_processor.java_int(float(dmax))) - offset             # :485
    int_value = int(float_processor.java_int(float(value)))                # :487

    v1 = np.asarray(pixels, dtype=np.int64) - offset       # :492

    if op == image_processor.SET:                          # :502
        v2 = np.full(v1.shape, int_value, dtype=np.int64)
    elif op == image_processor.ADD:                        # :505
        # `int` arithmetic, so it wraps rather than widening — `float_processor
        # .java_int_sum`, and the `arms` group's two 16-bit `add` rows at `inf` are where a
        # transcription that stayed in `int64` comes back all-65535 instead of all-0.
        v2 = float_processor.java_int_sum(v1 + int_value)
    elif op == image_processor.MULT:                       # :507
        # `errstate` because `0 * Infinity` is an invalid operation and Java's answer to it
        # is NaN, which `java_round_to_int_array` then sends to 0 exactly as `Math.round`
        # does. Only the warning is unwanted; no value changes.
        with np.errstate(invalid="ignore"):
            v2 = image_plus.java_round_to_int_array(v1 * float(value))
    elif op == image_processor.AND:                        # :510
        v2 = v1 & int_value
    elif op == image_processor.OR:                         # :513
        v2 = v1 | int_value
    elif op == image_processor.XOR:                        # :516
        v2 = v1 ^ int_value
    elif op == image_processor.LOG:                        # :524-528
        with np.errstate(divide="ignore", invalid="ignore"):
            scale = np.float64(max2) / np.log(np.float64(max2))
            v2 = np.where(v1 <= 0, 0,
                          float_processor.java_int(np.log(np.maximum(v1, 1)) * scale))
    elif op == image_processor.EXP:                        # :530
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            scale = np.log(np.float64(max2)) / np.float64(max2)
            v2 = float_processor.java_int(np.exp(v1 * scale))
    elif op == image_processor.SQR:                        # :533-535
        d1 = v1.astype(np.float64)
        v2 = float_processor.java_int(d1 * d1)
    elif op == image_processor.SQRT:                       # :537
        with np.errstate(invalid="ignore"):
            v2 = float_processor.java_int(np.sqrt(v1.astype(np.float64)))
    elif op == image_processor.ABS:                        # :539
        v2 = float_processor.java_int(np.abs(v1.astype(np.float64)))
    elif op == image_processor.MINIMUM:                    # :541-545
        v2 = np.where(v1 < float(value), int_value, v1)
    else:                                                  # MAXIMUM, :546-550
        v2 = np.where(v1 > float(value), int_value, v1)

    # `v2 += offset` is `int` arithmetic too (`:557`), and it is not inert on a signed image
    # whose arm saturated: `SQR` on 65535 gives `Integer.MAX_VALUE`, and 32768 past that
    # wraps negative, which the clamp reads as 0 rather than as 65535.
    v2 = float_processor.java_int_sum(np.asarray(v2, dtype=np.int64) + offset)   # :557
    return np.clip(v2, 0, 65535).astype(np.uint16)         # :558-562


def apply_table(pixels, table, rect=None):
    """`applyTable(int[])`, ShortProcessor.java:463-477 — **65536 entries, and a scan.**

        if (lut.length!=65536)
            throw new IllegalArgumentException("lut.length!=65536");
        ...
                v = lut[pixels[i]&0xffff];
                pixels[i] = (short)v;
        ...
        findMinAndMax();

    Two things separate this from `byte_processor.apply_table`, and both are observable:

      * **The table is 65536 long and the guard is a throw**, not a clamp. ij1 raises
        `IllegalArgumentException` on any other length, so a caller that built a 256-entry
        ramp for a 16-bit image finds out at the door.
      * **`findMinAndMax()` at `:476`, which the byte override does not have** — so
        applying a table to a 16-bit image *moves its display range* and applying one to an
        8-bit image cannot. `threshold` above is the same asymmetry at `:1209` and says so
        in the same words.

    **The scan ignores the roi where the mapping does not.** `findMinAndMax` walks
    `size = width*height` (`:73`) while the mapping walks
    `roiY..roiY+roiHeight` (`:468-470`), so a table applied inside a selection reports the
    extremes of the *whole* plane afterwards. That is why `rect` selects the mapping and
    the returned pair is over the full result.

    Returned rather than applied, for `threshold`'s reason: `findMinAndMax` returns early
    when `fixedScale` is set (`:71-72`) and only the caller knows whether a range was set.
    On every path `ij.plugin.ContrastEnhancer` reaches this from, it is not — `normalize`
    is called *before* any `setMinAndMax` (`ContrastEnhancer.java:144`) and `equalize`
    follows its table with a `resetMinAndMax` (`:287`) — so that caller applies the pair.
    """
    table = np.asarray(table, dtype=np.int64)
    if table.size != 65536:                               # :465-466
        raise ValueError("lut.length!=65536")
    out = np.array(pixels, copy=True)
    if rect is None:
        x, y, w, h = 0, 0, out.shape[1], out.shape[0]
    else:
        x, y, w, h = (int(v) for v in rect)
    box = out[y:y + h, x:x + w]
    # `(short)v` is a Java narrowing cast, so a table entry outside 0..65535 wraps rather
    # than saturating — `astype(np.uint16)` on an `int64` keeps the low sixteen bits, which
    # is the same rule. `ContrastEnhancer.normalize` builds entries in 0..65535 and cannot
    # reach it; `equalize`'s `Math.round(sum*scale)` is bounded by `range` and cannot
    # either. Transcribed as the cast because this is public API.
    out[y:y + h, x:x + w] = table[np.asarray(box, dtype=np.int64)].astype(np.uint16)
    return out, (float(out.min()), float(out.max()))      # :476


def threshold(pixels, level):
    """`threshold(int)`, ShortProcessor.java:1202-1210 — **`(short)255`, not 65535**.

        for (int i=0; i<width*height; i++) {
            if ((pixels[i]&0xffff)<=level) pixels[i] = 0;
            else pixels[i] = (short)255;
        }
        findMinAndMax();

    The `255` is the whole reason `Process ▸ Math ▸ Multiply...` is worth a ticket. A 16-bit
    threshold does not write the type's maximum, it writes 255 — so `imp.threshold(190)`
    followed by `imp.multiply(1.0/255.0)` yields exactly 0 and 1, and the smFRET plugin's
    masks compare cleanly against those two integers. Had it written 65535 the next line would
    have produced 257.

    Two more things, and one is a hazard:

    * **The roi is ignored.** `i<width*height`, where `process` two hundred lines above walks
      `roiX/roiY/roiWidth/roiHeight`. Asserted in #95's `roi` group rather than assumed.
    * **`findMinAndMax()` at `:1209`**, which `ByteProcessor.threshold` does not have — so a
      16-bit threshold *moves the display range* and an 8-bit one cannot. Returned as the
      second element rather than applied, because `findMinAndMax` returns early when
      `fixedScale` is set (`:71-72`) and only the caller knows whether a range was set.

    Two of the four implementations of this method are **empty bodies** —
    `FloatProcessor.java:1105` and `ColorProcessor.java:1416` — which is why
    `image_processor.threshold` is where the four-way asymmetry is written down.
    """
    out = np.where(np.asarray(pixels, dtype=np.int64) <= level,
                   0, 255).astype(np.uint16)              # :1204-1207
    # `:1209` — the scan, as a value. `findMinAndMax` reads the raw pixels and not the
    # calibration table (`:75-83`), so a signed image's range comes back unsigned too.
    return out, (float(out.min()), float(out.max()))


def noise(pixels, standard_deviation):
    """noise, ShortProcessor.java:1178-1200 — `ByteProcessor`'s loop over a wider range.

        do {
            ran = (int)Math.round(rnd.nextGaussian()*standardDeviation);
            v = (pixels[i] & 0xffff) + ran;
            inRange = v>=0 && v<=65535;
            if (inRange) pixels[i] = (short)v;
        } while (!inRange);
        resetMinAndMax();

    Same rejection loop as the byte version and the same reason it cannot be vectorised — the
    draw count behind pixel *i* depends on pixel *i*. Two differences, and both are
    observable:

    * **The bound is 65535**, so with `fillNoiseShort`'s `sd=7940` from a base of 32767 a
      rejection is rare where the byte version's `sd=31` from 127 rejects often. The two fills
      therefore consume the shared stream at different rates, which is why the reference seeds
      every noise row rather than relying on a global order.
    * **`resetMinAndMax()` at `:1199`**, which a `ByteProcessor` does not have. Its effect on
      this path is then thrown away by `createShortImage:305`'s unconditional
      `setMinAndMax(0, 65535)` — so the *only* place it shows is a 16-bit noise fill's
      `iprange`, which the reference records as `0/65535` on every row. Transcribed as the
      returned range so the line has somewhere to be, with the note that its one caller
      overwrites it.
    """
    rnd = image_processor._reseed()                       # :1179-1183
    out = np.array(pixels, dtype=np.uint16, copy=True)
    flat = out.reshape(-1)
    for i in range(flat.size):
        while True:
            ran = image_plus.java_round_to_int(
                rnd.next_gaussian() * standard_deviation)  # :1191
            v = int(flat[i]) + ran                        # :1192
            if 0 <= v <= 65535:                           # :1193
                flat[i] = v                               # :1194
                break                                     # :1195
    return out, (float(out.min()), float(out.max()))      # :1199, resetMinAndMax


def convolve3x3(pixels, kernel, roi=None):
    """`convolve3x3(int[])` -> `filter3x3(CONVOLVE, kernel)`, ShortProcessor.java:643-645
    and :654-735 — **`ByteProcessor`'s arithmetic with one bound moved.**

        int sum = k1*v1 + k2*v2 + ... + k9*v9;                    :725-727
        sum = (sum+scale/2)/scale;   //scale/2 for rounding       :728
        if(sum>65535) sum = 65535;                                :729
        if(sum<0) sum = 0;                                        :730
        pixels[p] = (short)sum;                                   :731

    Line for line `ByteProcessor.java:548-554` with `0xff` widened to `0xffff` and 255 to
    65535, which is worth saying because the *other* two overrides are not: the float arm
    neither rounds nor clamps, and the RGB arm drops the rounding term. Four overrides,
    three arithmetics.

    **The switch this arm sits in is transcribed one arm deep.** `filter3x3`'s `BLUR_MORE`
    (`:688-699`) and `FIND_EDGES` (`:700-715`) back `Process ▸ Smooth` and
    `Process ▸ Find Edges`, which are separate backlog rows with references of their own
    that nobody has taken; computing them here would be building two rows' answers out of
    this one's evidence. `byte_processor._UNREAD_ARMS` names the same five one class over,
    and this is the second place that list is load-bearing.

    **The `int` accumulator is reachable here in a way it is not for 8-bit pixels.** Nine
    terms of up to 65535 need a coefficient above 3,641 to pass `Integer.MAX_VALUE`, which
    a caller may hand over — so the sum goes through `float_processor.java_int_sum` term by
    term and wraps where ij1 wraps.
    """
    k = [int(v) for v in kernel]
    if len(k) != 9:
        raise ValueError(f"convolve3x3 wants nine coefficients, got {len(k)}")
    scale = sum(k)                                           # :666-667
    if scale == 0:                                           # :668
        scale = 1
    src = np.asarray(pixels, dtype=np.uint16)                # :671, getPixelsCopy
    out = np.array(src, dtype=np.uint16, copy=True)
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if rw <= 0 or rh <= 0:
        return out
    total = np.zeros((rh, rw), dtype=np.int64)
    for coefficient, values in zip(k, window):               # :725-727
        total = float_processor.java_int_sum(
            total + float_processor.java_int_sum(coefficient * values.astype(np.int64)))
    total = float_processor.java_int_div(
        total + float_processor.java_int_div(scale, 2), scale)        # :728
    out[ry:ry + rh, rx:rx + rw] = np.clip(total, 0, 65535).astype(np.uint16)  # :729-731
    return out
