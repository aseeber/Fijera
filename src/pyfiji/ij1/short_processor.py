"""TRANSCRIPTION — ij/process/ShortProcessor.java, 16-bit pixels to screen.

`create8BitImage` is the drawing half; `copy_bits` and `set_pixels_from_float` at the
foot of the module are the Image Calculator half ([#86](https://github.com/aseeber/PyFiji/issues/86)),
and the one word that separates this file's `copyBits` from `ByteProcessor`'s is the
finding `docs/wayfinder/image-calculator.md` §1 is about.
"""

import numpy as np

from pyfiji.ij1 import float_processor, image_plus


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
