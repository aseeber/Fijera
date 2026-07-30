"""TRANSCRIPTION — ij/process/TypeConverter.java, one pixel type to another.

Only the 16-bit-to-8-bit path is here, which is the one milestone 1 needs
(`docs/wayfinder/first-milestones.md`). `TypeConverter` also converts float and
RGB to byte, byte and float to short, and anything to float and RGB; each is a
separate method and none is reachable from `Image ▸ Type ▸ 8-bit` on a 16-bit
image.

THE SAME ARITHMETIC APPEARS TWICE IN ij1, AND THAT IS LOAD-BEARING
==================================================================

`TypeConverter.convertShortToByte` (`:53-63`) and
`ShortProcessor.create8BitImage` (`ShortProcessor.java:125-145`) contain the same
seven lines. One exports pixels, the other draws them — so **converting a 16-bit
image to 8-bit yields exactly the bytes that were already on screen.** That is
not a coincidence worth relying on silently: `tests/test_convert.py` asserts the
two agree, so if either drifts upstream the suite says which.

`short_processor.to_display` is the drawing one and stays where it is. This
module is cited to `TypeConverter.java` because that is the file a reader of
`Converter` arrives from, and the transcription rule in `ij1/__init__.py` is one
module per ij1 source file.

There is a **third** formula in the same method, and `Converter` makes sure it is
never the one used: with a threshold set and a red LUT, `create8BitImage` scales
by `255.0/(max-min+1)` and clamps to **254** rather than 255
(`ShortProcessor.java:133-135`). `Converter.convert` resets the threshold before
converting (`Converter.java:51-52`), so the export never takes it — but the
screen can be showing it at the moment of the click, which is why `to_display`
carries the branch and this does not.
"""
from __future__ import annotations

import numpy as np


def convert_short_to_byte(pixels16, dmin, dmax, do_scaling=True):
    """TypeConverter.convertShortToByte, TypeConverter.java:49-73.

    ij1's scaling branch, verbatim:

        int value, min=(int)ip.getMin(), max=(int)ip.getMax();
        double scale = 256.0/(max-min+1);
        for (int i=0; i<size; i++) {
            value = (pixels16[i]&0xffff)-min;
            if (value<0) value = 0;
            value = (int)(value*scale+0.5);
            if (value>255) value = 255;
            pixels8[i] = (byte)value;
        }

    Five details, each of which changes pixels:

      * **`256.0/(max-min+1)`, not `255.0/(max-min)`.** Both the 256 and the +1
        are real. `255/(max-min)` shifts every level by up to one step.
      * **`min`/`max` are the *display* range**, not the data range —
        `ShortProcessor.getMin` returns what `setMinAndMax` stored and only falls
        back to `findMinAndMax` when nothing has (`ShortProcessor.java:248-256`).
        So where Brightness/Contrast was left decides the exported bytes. This is
        the single most consequential fact about the conversion.
      * **`(int)` on the display range is a *truncation*, and it is not the only
        rounding in the path.** `ShortProcessor.setMinAndMax` has already applied
        `Math.round` when storing it (`:272-273`), so a range set to 10.4..200.6
        is stored as 10..201 and arrives here as 10..201 — not 10..200, which
        truncating the original floats would give. The round happens on the way
        in; see `image_plus.ImagePlus.set_display_range`.
      * **`+0.5` then truncate is round-half-up**, not banker's rounding and not
        `numpy.round`, which rounds halves to even. 2.5 must become 3, not 2.
      * **The clamps are one-sided and on opposite sides of the multiply**:
        negatives are clamped to 0 *before* scaling, overflow to 255 *after*.
        Collapsing them into a single `clip(0, 255)` at the end **changes nothing
        while `scale > 0`** — a value below `min` scales to something negative and
        clips to 0 either way — and changes 4000 of 4001 pixels when `scale < 0`.
        A negative scale needs `max < min`, which is reachable:
        `ShortProcessor.setMinAndMax` has **no `max<min` guard** where
        `ByteProcessor`'s returns early without storing anything
        (`ByteProcessor.java:434-435`). So the order is transcribed because it is
        ij1's, and it earns that on one narrow path rather than on every pixel;
        `tests/test_convert.py` pins both halves of that sentence.

    `do_scaling=False` is ij1's other branch (`:64-72`): no arithmetic at all,
    just a truncation of every value above 255. It is unreachable from the menu in
    1.54p — `ImageConverter.doScaling` is hard-coded `true` at
    `ImageConverter.java:15` with the Prefs-backed initialiser commented out on
    the line above — but `ImageConverter.setDoScaling` is public API and macros
    call it, so the branch is transcribed rather than dropped.
    """
    a = np.asarray(pixels16)
    if not do_scaling:
        # TypeConverter.java:64-72 — note there is no lower clamp at all here,
        # and none is needed: the source is unsigned.
        return np.minimum(a.astype(np.int64), 255).astype(np.uint8)
    lo, hi = int(dmin), int(dmax)
    scale = 256.0 / (hi - lo + 1)
    v = a.astype(np.int64) - lo
    np.clip(v, 0, None, out=v)                  # before the multiply
    v = (v * scale + 0.5).astype(np.int64)      # round-half-up, then truncate
    np.clip(v, None, 255, out=v)                # and after it
    return v.astype(np.uint8)


#: `ColorProcessor.java:26` — `private static double rWeight=1d/3d, gWeight=1d/3d,
#: bWeight=1d/3d`. Unweighted is the default and `ColorProcessor.setWeightingFactors` is
#: the only thing that moves it; nothing PyFiji builds calls it, so these three are the
#: live values and `getWeightingFactors` (`:1359-1365`) hands back exactly them.
RGB_WEIGHTS = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)


def convert_rgb_to_byte(packed):
    """TypeConverter.convertRGBToByte, TypeConverter.java:95-117 — the weighted loop.

        double rw=w[0], gw=w[1], bw=w[2];
        for (int i=0; i < width*height; i++) {
            c = pixels32[i];
            r = (c&0xff0000)>>16; g = (c&0xff00)>>8; b = c&0xff;
            pixels8[i] = (byte)(r*rw + g*gw + b*bw + 0.5);
        }
        return new ByteProcessor(width, height, pixels8, null);

    **The method's first branch is dead for a `ColorProcessor` and it takes a look to
    see why.** `:96` is `if (ip.getNChannels()==1 && doScaling)`, which would go to
    `create8BitImage` instead — but `ColorProcessor.getNChannels()` returns a hard-coded
    **3** (`ColorProcessor.java:1418-1421`), so a packed-RGB source can never satisfy it
    and the weighted loop below is the only reachable arm. Worth stating rather than
    silently omitting, because the two arms give different answers when a display range
    has been set: `create8BitImage` bakes the range in, this does not.

    **`cm = null` is the last argument and it is observable.** The returned
    `ByteProcessor` carries *no* colour model, so `getColorModel()` synthesises the
    default grey ramp and the row records `img.lut=256:f3a25aa9` — which for these three
    rows equals the precondition's palette, so the reference has no `img.lut` key at all.
    A transcription that copied the source's colour model over would have kept `direct`.

    **The result is exactly `r` where the pixels are grey, and that is arithmetic rather
    than luck.** `convertGrayJpegTo8Bits` only calls this when `ColorProcessor.isGrayscale`
    has scanned every pixel and found `r == g == b`, so the sum is `3 * (v/3) + 0.5`.
    The weights are not exactly representable, but `1/3` is the nearest double to a third
    and three of them sum to within 2^-52 of 1, so the total lands in
    `[v + 0.5 - eps, v + 0.5 + eps]` and Java's `(byte)` cast — a truncation toward zero,
    not a round — gives `v`. Verified against three measured rows rather than argued:
    `Dot Blot`, `TEM Filter` and `Centipede Drawing (45KB)` each come back at the
    reference's own `img.px`.
    """
    a = np.asarray(packed)
    rw, gw, bw = RGB_WEIGHTS
    r = ((a >> 16) & 0xFF).astype(np.float64)
    g = ((a >> 8) & 0xFF).astype(np.float64)
    b = (a & 0xFF).astype(np.float64)
    # `(byte)` of a double is `(int)` — truncation toward zero — and then the low eight
    # bits. Nothing here exceeds 255.5, so the mask cannot fire and `astype(np.uint8)`
    # after a truncation is the same operation.
    return (r * rw + g * gw + b * bw + 0.5).astype(np.int64).astype(np.uint8)
