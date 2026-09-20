"""TRANSCRIPTION — `java.awt.Color.RGBtoHSB` and `HSBtoRGB`, which are **not ij1 classes**.

The third module here whose target is another implementation rather than ij1, after
`ij1/awt_image.py` and `ij1/java_random.py` — so
[ADR 0015](../../../docs/adr/0015-evidence-for-another-implementation.md) governs it and its
evidence bar is the same: the answer comes out of the *other* implementation and is diffed,
never modelled. `docs/wayfinder/background-subtracter-reference.tsv`'s `hsb` group is that
diff.

WHY THIS ARRIVED WITH `Subtract Background...`
==============================================

`BackgroundSubtracter.run:138-139` sends an RGB image through
`rollingBallBrightnessBackground` whenever *Separate colors* is unticked — and that box's
static default is `false` (`BackgroundSubtracter.java:51`), so **the default RGB click is the
HSB one**. `:177` is `ip.getHSB(H, S, B)` and `:180` is `ip.setHSB(H, S, byte[])`, and both
`ColorProcessor.java:444-456` and `:583-591` are a loop around one of these two statics.
`ij1/converter.py` has named `ColorProcessor.getHSBStack`/`setHSB` as absences since #61; this
is the arithmetic under them, arriving because a row needed it rather than because a list did.

**There is no `src.zip` beside the JRE this repository measures with.** The bundled JDK is
`zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64` and its directory holds exactly one entry, `jre` — so
unlike every ij1 method in this tree, these two have **no line number to cite**. What stands in
for one is the measurement: the `hsb` group drives `Color.RGBtoHSB` and `Color.HSBtoRGB` over a
37,000-colour lattice under `jjs` and digests the answer, and the `brightness` group drives the
whole round trip through real `ColorProcessor`s. A transcription whose citation is a
measurement is what ADR 0015 is for.

THREE THINGS THE TWO METHODS DO NOT SHARE
==========================================

* **The forward one divides in `float` and the backward one divides in `double`.**
  `RGBtoHSB`'s brightness is `((float) cmax) / 255.0f`; `ColorProcessor.setHSB(byte[],…)` is
  `(float)((H[i]&0xff)/255.0)` (`ColorProcessor.java:586-588`) — a `double` quotient narrowed
  afterwards. Two roundings against one, on the same 1/255 ladder. Kept apart here rather than
  folded, because folding them is exactly the edit a reader would make.
* **The round trip is not the identity and cannot be.** `getHSB` stores each component as
  `(byte)((int)(hsb[i]*255.0))` — a **truncation**, not a round (`ColorProcessor.java:453-455`)
  — while `HSBtoRGB` ends in `(int)(x*255.0f+0.5f)`, which does round. So an RGB image that
  goes out through `getHSB` and back through `setHSB` unchanged does not generally come back
  the same colour, and `Subtract Background...` on an RGB image pays that cost on every pixel
  whether or not the background moved anything.
* **`HSBtoRGB` forces the alpha byte opaque** (`0xff000000 | …`), the same literal
  `ColorProcessor.setRGB:578` carries and the same one `image_processor.rotate`'s RGB bicubic
  arm was found to spend. An alpha-0 pixel does not survive a brightness background.

A NOTE ON THE `switch` WITH NO `default`
========================================

`HSBtoRGB` switches on `(int) h` for `h` in `[0, 6)` and handles cases 0..5. `r`, `g` and `b`
are initialised to `0` above it, so a seventh sector would come back **black** rather than
raising — and the sector cannot be reached from a finite hue, because `hue - floor(hue)` is
strictly below 1 and `0.99999994f * 6.0f` rounds to `5.9999996f`. The arm is transcribed as the
zero it is; `test_background_subtracter` asserts it is unreachable rather than asserting the
colour.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1.float_processor import java_float, java_int

#: `0xff000000`, the alpha `HSBtoRGB` ORs into every answer.
OPAQUE = np.uint32(0xFF000000)

_F255 = np.float32(255.0)
_F1 = np.float32(1.0)
_F6 = np.float32(6.0)


def rgb_to_hsb(r, g, b):
    """`Color.RGBtoHSB(int, int, int, float[])` — three `int`s in, three `float`s out.

        int cmax = (r > g) ? r : g;  if (b > cmax) cmax = b;
        int cmin = (r < g) ? r : g;  if (b < cmin) cmin = b;
        brightness = ((float) cmax) / 255.0f;
        saturation = cmax != 0 ? ((float) (cmax - cmin)) / ((float) cmax) : 0;
        if (saturation == 0) hue = 0;
        else {
            float redc   = ((float) (cmax - r)) / ((float) (cmax - cmin));
            float greenc = ((float) (cmax - g)) / ((float) (cmax - cmin));
            float bluec  = ((float) (cmax - b)) / ((float) (cmax - cmin));
            if      (r == cmax) hue = bluec - greenc;
            else if (g == cmax) hue = 2.0f + redc - bluec;
            else                hue = 4.0f + greenc - redc;
            hue = hue / 6.0f;
            if (hue < 0) hue = hue + 1.0f;
        }

    **`saturation == 0` and `cmax == cmin` are the same condition and only one of them is
    tested.** The quotient `(cmax-cmin)/cmax` is zero exactly when the numerator is, because
    every operand is a small integer widened to `float` and a non-zero numerator over a
    numerator-or-larger denominator cannot round to zero — so the guard against dividing by
    `cmax - cmin` is a test of a *different* expression that happens to be equivalent. The
    grey ramp is what exercises it, and `flat8` is in the specimen list for that reason.

    **The sector test is `==` on the integers, not on the floats**, so a tie between two
    channels is broken by the order `r`, then `g`, then blue-by-default — `(255, 255, 0)`
    takes the `r == cmax` arm and gets `bluec - greenc = 1 - 0`, a sixth, and not the
    `2 + redc - bluec` the green arm would have given. Two arms, one colour, one answer, and
    the asymmetry is ordering rather than arithmetic.

    Takes and returns arrays: `r`, `g`, `b` are integer arrays of the same shape and the
    answer is three `float32` arrays. Scalars go through `np.asarray` and come back 0-d.
    """
    r = np.asarray(r, dtype=np.int64)
    g = np.asarray(g, dtype=np.int64)
    b = np.asarray(b, dtype=np.int64)
    cmax = np.where(r > g, r, g)
    cmax = np.where(b > cmax, b, cmax)
    cmin = np.where(r < g, r, g)
    cmin = np.where(b < cmin, b, cmin)

    brightness = java_float(cmax.astype(np.float32) / _F255)
    span = (cmax - cmin).astype(np.float32)
    # `cmax != 0` guards the division; the zero arm is a literal `0` and not a quotient.
    safe_max = np.where(cmax == 0, np.int64(1), cmax).astype(np.float32)
    saturation = np.where(cmax == 0, np.float32(0), span / safe_max).astype(np.float32)

    # Every `else` branch below divides by `cmax - cmin`, which is zero exactly where
    # `saturation` is — so the denominator is replaced there and the answer discarded by the
    # outer `where`. That is numpy's cost for a branch Java simply does not enter.
    safe_span = np.where(span == np.float32(0), _F1, span)
    redc = ((cmax - r).astype(np.float32) / safe_span).astype(np.float32)
    greenc = ((cmax - g).astype(np.float32) / safe_span).astype(np.float32)
    bluec = ((cmax - b).astype(np.float32) / safe_span).astype(np.float32)
    hue = np.where(
        r == cmax, (bluec - greenc).astype(np.float32),
        np.where(g == cmax,
                 ((np.float32(2.0) + redc).astype(np.float32) - bluec).astype(np.float32),
                 ((np.float32(4.0) + greenc).astype(np.float32) - redc).astype(np.float32)))
    hue = (hue.astype(np.float32) / _F6).astype(np.float32)
    hue = np.where(hue < np.float32(0), (hue + _F1).astype(np.float32), hue)
    hue = np.where(saturation == np.float32(0), np.float32(0), hue).astype(np.float32)
    return hue, saturation.astype(np.float32), brightness


def hsb_to_rgb(hue, saturation, brightness):
    """`Color.HSBtoRGB(float, float, float)` — one packed `0xffRRGGBB` per triple.

        if (saturation == 0) { r = g = b = (int) (brightness * 255.0f + 0.5f); }
        else {
            float h = (hue - (float) Math.floor(hue)) * 6.0f;
            float f = h - (float) Math.floor(h);
            float p = brightness * (1.0f - saturation);
            float q = brightness * (1.0f - saturation * f);
            float t = brightness * (1.0f - (saturation * (1.0f - f)));
            switch ((int) h) { case 0: … case 5: }
        }
        return 0xff000000 | (r << 16) | (g << 8) | (b << 0);

    **`Math.floor` is a `double` method and the cast back to `float` is exact**, because the
    floor of a `float` is an integer a `float` already holds — so the two `(float)Math.floor`
    casts are noise in the source and not in the arithmetic. `np.floor` on a `float32` array
    is the same value.

    **`p`, `q` and `t` are computed on every path** and three of the six sectors use only two
    of them; Java evaluates all three before the switch. Reproduced as three arrays for the
    same reason the `where` above keeps its discarded branch: a transcription that computed
    them lazily would be a different program with the same answer, and the reference grades
    the answer.

    The three `(int)(x*255.0f+0.5f)` stores are Java narrowing casts — `java_int` — and they
    are the **round** that `ColorProcessor.getHSB`'s truncation is not.
    """
    hue = java_float(hue)
    saturation = java_float(saturation)
    brightness = java_float(brightness)

    grey = java_int((brightness * _F255).astype(np.float32) + np.float32(0.5))

    h = ((hue - np.floor(hue).astype(np.float32)).astype(np.float32) * _F6).astype(np.float32)
    f = (h - np.floor(h).astype(np.float32)).astype(np.float32)
    p = (brightness * (_F1 - saturation).astype(np.float32)).astype(np.float32)
    q = (brightness
         * (_F1 - (saturation * f).astype(np.float32)).astype(np.float32)).astype(np.float32)
    t = (brightness
         * (_F1 - (saturation * (_F1 - f).astype(np.float32)).astype(np.float32)
            ).astype(np.float32)).astype(np.float32)

    def _byte(x):
        return java_int((x * _F255).astype(np.float32) + np.float32(0.5))

    v_b, p_b, q_b, t_b = _byte(brightness), _byte(p), _byte(q), _byte(t)
    sector = java_int(h)
    zero = np.zeros_like(v_b)

    # `switch ((int) h)` with the six cases in order, and `default` is the `r = g = b = 0`
    # the declarations above the switch left standing.
    red = np.select(
        [sector == 0, sector == 1, sector == 2, sector == 3, sector == 4, sector == 5],
        [v_b, q_b, p_b, p_b, t_b, v_b], default=zero)
    green = np.select(
        [sector == 0, sector == 1, sector == 2, sector == 3, sector == 4, sector == 5],
        [t_b, v_b, v_b, q_b, p_b, p_b], default=zero)
    blue = np.select(
        [sector == 0, sector == 1, sector == 2, sector == 3, sector == 4, sector == 5],
        [p_b, p_b, t_b, v_b, v_b, q_b], default=zero)

    achromatic = saturation == np.float32(0)
    red = np.where(achromatic, grey, red)
    green = np.where(achromatic, grey, green)
    blue = np.where(achromatic, grey, blue)

    packed = ((red.astype(np.int64) << 16) | (green.astype(np.int64) << 8)
              | blue.astype(np.int64))
    return (np.uint32(packed & 0xFFFFFFFF) | OPAQUE).astype(np.uint32)
