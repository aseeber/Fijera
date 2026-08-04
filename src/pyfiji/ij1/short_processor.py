"""TRANSCRIPTION — ij/process/ShortProcessor.java, 16-bit pixels to screen.

`create8BitImage` is the drawing half; `copy_bits` and `set_pixels_from_float` at the
foot of the module are the Image Calculator half ([#86](https://github.com/aseeber/PyFiji/issues/86)),
and the one word that separates this file's `copyBits` from `ByteProcessor`'s is the
finding `docs/wayfinder/image-calculator.md` §1 is about.
"""

import numpy as np

from pyfiji.ij1 import float_processor, image_plus, image_processor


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
