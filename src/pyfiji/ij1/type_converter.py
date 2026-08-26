"""TRANSCRIPTION — ij/process/TypeConverter.java, one pixel type to another.

**All eight per-pair conversions and all four public dispatchers**, as of
[#86](https://github.com/aseeber/PyFiji/issues/86). Until then only the 16-bit-to-8-bit
path was here, which is the one milestone 1 needed
(`docs/wayfinder/first-milestones.md`) — and it stayed the only one because
`Image ▸ Type ▸ 8-bit` on a 16-bit image reaches no other. `Process ▸ Image Calculator...`
reaches **all eight**, because every `copyBits` coerces its source first and the four
processors coerce differently; `docs/wayfinder/image-calculator.md` §1 is the finding and
this module is where it lands.

The four public methods take and return an `image_processor.Plane`, because ij1's take
and return an `ImageProcessor` and the fields they read off it — display range, colour
model, calibration table — are exactly what a bare array cannot carry. The two functions
that predate #86 keep their array signatures: `image_converter` calls them and their
arguments are already the fields ij1 reads.

**Two of the eight needed the reference widened to reach them**, and that is the whole
argument for a `jjs` instrument over a Fiji launch: `convertFloatToShort` and
`convertToShort`'s RGB arm are both a 16-bit *destination* with a source of another type,
and the 14 pairs #86 first measured had no such pair. Adding `a16 / a32` and `a16 / rgb`
cost one four-second re-run with no window and no `IJ_Prefs.txt` in reach, so the two
arms are asserted rather than named as gaps.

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

from pyfiji.ij1 import float_processor, lut
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.image_processor import Plane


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
#: the only thing that moves it.
#:
#: **This used to say *"nothing PyFiji builds calls it"*, and that stopped being true**
#: when [#224](https://github.com/aseeber/PyFiji/issues/224) built
#: `Edit ▸ Options ▸ Conversions...`: its *Weighted RGB conversions* checkbox writes
#: `color_processor.set_weighting_factors`, so the live factors can now be
#: 0.299/0.587/0.114 while this constant goes on being thirds. That is a **shortfall with a
#: name and not a stale comment**: ij1 reads `rWeight`/`gWeight`/`bWeight` here
#: (`TypeConverter.java:95-117`, whose weights come from `ColorProcessor.getWeightingFactors`
#: at `:103`, with a per-processor `getRGBWeights` override at `:104-105`),
#: PyFiji reads a literal, and every RGB-to-grey conversion
#: is wrong for a user who ticked that box.
#:
#: Not fixed here, because it is one line of code and a reference nobody has taken —
#: `docs/wayfinder/open-samples-digests.tsv`'s RGB rows were all measured with the factors
#: at their default, so switching to the live values would move committed pixels with
#: nothing to check them against. `options.NOT_TRANSCRIBED['weights']` is where the row
#: that stores the setting names this, and reading
#: `color_processor.weighting_factors()` is what closes it.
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


def convert_float_to_byte(plane, do_scaling=True):
    """TypeConverter.convertFloatToByte, TypeConverter.java:76-89 — **two arms**.

        if (doScaling) {
            byte[] pixels8 = ip.create8BitImage();
            ByteProcessor bp = new ByteProcessor(ip.getWidth(), ip.getHeight(), pixels8);
            bp.setColorModel(ip.getColorModel());
            return bp;
        } else {
            ByteProcessor bp = new ByteProcessor(width, height);
            bp.setPixels(0, (FloatProcessor)ip);
            bp.setColorModel(ip.getColorModel());
            bp.resetMinAndMax();        //don't take min&max from ip
            return bp;
        }

    **The scaling arm is `create8BitImage()`, which is already transcribed** — as
    `float_processor.to_display`, the method the canvas reaches. `float_processor`'s own
    docstring used to call the no-argument `create8BitImage()` override at `:211-212` a
    named absence *"reached by `Image ▸ Type ▸ 8-bit` and not by the canvas"*; #86 is the
    caller that makes it live, and it turns out to be the same three lines under a
    different name. So the display range of a 32-bit **source** decides an 8-bit
    Image Calculator's answer, and nothing in the option string mentions it.

    The non-scaling arm is `ByteProcessor.setPixels(int, FloatProcessor)` and it is
    `byte_processor.set_pixels_from_float` — a different rounding rule (`+0.5f` in
    **float32**, then two clamps) and no range at all. `convertToRGB` is the only caller
    that could reach it and it hard-codes `doScaling=true` (`ImageProcessor.java:2500`),
    so on every path Image Calculator takes this argument is true. Transcribed because
    `ImageConverter.setDoScaling(false)` is public API, exactly as
    `convert_short_to_byte`'s own `do_scaling=False` arm is.
    """
    from pyfiji.ij1 import byte_processor

    if do_scaling:                                          # :77-81
        lo, hi = plane.range()
        pixels8 = float_processor.to_display(plane.pixels, lo, hi)
        return Plane(pixels8, GRAY8, palette=plane.palette)
    # :83-87. `resetMinAndMax` on a ByteProcessor is `setMinAndMax(0,255)`
    # (`ByteProcessor.java:476-478`), which is `Plane`'s unset answer for the type — so
    # it is spelled as leaving the range unset rather than as storing 0..255, and the
    # comment ij1 puts on that line is *"don't take min&max from ip"*.
    pixels8 = byte_processor.set_pixels_from_float(plane.pixels)
    return Plane(pixels8, GRAY8, palette=plane.palette)


def convert_rgb_to_float(packed):
    """TypeConverter.convertRGBToFloat, TypeConverter.java:123-139.

        pixels32[i] = (float)(r*rw + g*gw + b*bw);

    `convert_rgb_to_byte` above is the same weighted sum **plus `0.5` and a truncating
    `(byte)` cast**; this one has neither, so it is not that function widened. Measured
    at `(1,0)` of the `a8 / rgb` rows with `32-bit`: `17.33333396911621`, which is
    `52/3` narrowed to float32 — the byte path gives 17 there and the difference is the
    missing half.
    """
    a = np.asarray(packed)
    rw, gw, bw = RGB_WEIGHTS
    r = ((a >> 16) & 0xFF).astype(np.float64)
    g = ((a >> 8) & 0xFF).astype(np.float64)
    b = (a & 0xFF).astype(np.float64)
    return float_processor.java_float(r * rw + g * gw + b * bw)


def convert_byte_to_short(pixels8):
    """TypeConverter.convertByteToShort, TypeConverter.java:159-165.

        pixels16[i] = (short)(pixels8[i]&0xff);

    No scaling, no range, no clamp — an 8-bit source into a 16-bit destination keeps its
    own numbers. Which is the asymmetry `docs/wayfinder/image-calculator.md` §1 names:
    the *other* direction, a 16-bit source into an 8-bit destination, is scaled by the
    source's display range.
    """
    return np.asarray(pixels8).astype(np.uint16)


def convert_float_to_short(plane, do_scaling=True):
    """TypeConverter.convertFloatToShort, TypeConverter.java:168-189.

        double min = ip.getMin(), max = ip.getMax();
        if ((max-min)==0.0) scale = 1.0; else scale = 65535.0/(max-min);
        for (...) {
            if (doScaling) value = (pixels32[i]-min)*scale; else value = pixels32[i];
            if (value<0.0) value = 0.0;
            if (value>65535.0) value = 65535.0;
            pixels16[i] = (short)(value+0.5);
        }

    Four things this does not share with any sibling:

    * **`scale` is computed whether or not it is used** and the `(max-min)==0` guard
      returns `1.0` rather than an infinity — so unlike `float_processor.to_display`,
      which divides by zero and lets IEEE answer, a collapsed range here is a no-op.
    * **`65535.0/(max-min)`**, with no `+1` in the divisor and no `256`. A fifth
      display-range formula, and none of the four in `float_processor`'s docstring.
    * **Both clamps are on the same side of the multiply** — after it, unlike
      `convert_short_to_byte`, whose lower clamp is before.
    * **`(short)(value+0.5)` is round-half-up then a truncating narrowing cast**, so
      65535.0 stays 65535 only because the clamp got there first.

    `ShortProcessor.copyBits` passes `doScaling=false` (`ShortProcessor.java:458`), so
    Image Calculator takes the second arm and `scale` is dead on this path — which is
    also why a 32-bit source into a 16-bit destination **truncates** rather than
    rescaling. The `a16 / a32` pair of the reference is what asserts it.
    """
    a = float_processor.java_float(plane.pixels).astype(np.float64)
    lo, hi = plane.range()
    scale = 1.0 if (hi - lo) == 0.0 else 65535.0 / (hi - lo)    # :174-177
    value = (a - lo) * scale if do_scaling else a               # :180-183
    # `if (value<0.0)` and `if (value>65535.0)` are both false for NaN, which then
    # reaches `(short)(NaN+0.5)` — Java's narrowing cast of a NaN is 0.
    value = np.where(value < 0.0, 0.0, value)                   # :184
    value = np.where(value > 65535.0, 65535.0, value)           # :185
    return (float_processor.java_int(value + 0.5) & 0xFFFF).astype(np.uint16)   # :186


def convert_byte_to_float(pixels8, c_table=None):
    """TypeConverter.convertByteToFloat, TypeConverter.java:211-225.

        if (cTable!=null && cTable.length==256)
            pixels32[i] = cTable[pixels8[i]&255];
        else
            pixels32[i] = pixels8[i]&255;

    **The length test is a second condition and not a sanity check**: a calibration
    table built for a 16-bit image is 65536 long (`Calibration.java:389`), so handing one
    to an 8-bit plane silently takes the uncalibrated arm rather than raising or
    truncating.
    """
    a = np.asarray(pixels8)
    if c_table is not None and len(c_table) == 256:              # :216
        return float_processor.java_float(np.asarray(c_table)[a])
    return float_processor.java_float(a.astype(np.float64))      # :221


def convert_short_to_float(pixels16, c_table=None):
    """TypeConverter.convertShortToFloat, TypeConverter.java:231-245 — the same shape
    at 65536, and **the one conversion a signed-16-bit image depends on**.

    `ImagePlus.getProcessor` installs the table whenever `cal.calibrated()`
    (`ImagePlus.java:982-985`), and a signed 16-bit calibration is `STRAIGHT_LINE` with
    coefficients `(-32768.0, 1.0)` — so `cTable[0]` is `-32768f` and the reference's
    `signed16 / b16` rows start there. Without the table those rows would come back at 0
    and every one of the 65 would be wrong in the same direction, which is the kind of
    agreement that reads as correct.
    """
    a = np.asarray(pixels16)
    if c_table is not None and len(c_table) == 65536:            # :235
        return float_processor.java_float(np.asarray(c_table)[a])
    return float_processor.java_float(a.astype(np.float64))      # :240


# ---------------------------------------------------------------------------
# TypeConverter.java:33-46, :142-156, :192-205 and :248-255 — the four public
# methods, each a `switch` over the constructor's type dispatch (`:20-27`).
# ---------------------------------------------------------------------------

def convert_to_byte(plane, do_scaling):
    """TypeConverter.convertToByte, TypeConverter.java:33-46.

    `case BYTE: return ip` — **the same object, not a copy** (`:35-36`), which no other
    arm is. `ByteProcessor.copyBits` relies on it: an 8-bit source into an 8-bit
    destination costs no array.
    """
    if plane.image_type in (GRAY8, COLOR_256):                  # :35-36
        return plane
    if plane.image_type == GRAY16:                              # :37-38
        lo, hi = plane.range()
        pixels8 = convert_short_to_byte(plane.pixels, lo, hi, do_scaling)
        # `:63` passes `getCurrentColorModel()` and `:71` passes `getColorModel()`;
        # the two differ only when a threshold has installed a display LUT, which
        # PyFiji has no thresholds to install.
        return Plane(pixels8, GRAY8, palette=plane.palette)
    if plane.image_type == GRAY32:                              # :39-40
        return convert_float_to_byte(plane, do_scaling)
    # :41-42 — `convertRGBToByte` ignores `doScaling` for a ColorProcessor, because its
    # first branch tests `getNChannels()==1` and that is hard-coded 3
    # (`ColorProcessor.java:1418-1421`). And `:116` passes the colour model as **null**,
    # so the result carries the default grey ramp; see `convert_rgb_to_byte`.
    return Plane(convert_rgb_to_byte(plane.pixels), GRAY8, palette=None)


def convert_to_short(plane, do_scaling):
    """TypeConverter.convertToShort, TypeConverter.java:142-156.

    **The RGB arm is two conversions and it reassigns the instance field** (`:151-152`):

        case RGB:
            ip = convertRGBToByte();
            return convertByteToShort();

    So an RGB source into a 16-bit destination goes through the *weighted 8-bit mean*
    first and arrives capped at 255 — it is not an RGB-to-16-bit conversion at all. The
    reassignment is what makes the second call see the byte pixels, and a transcription
    that called `convertByteToShort` on the original would read three samples as one
    packed int.
    """
    if plane.image_type in (GRAY8, COLOR_256):                  # :144-145
        return Plane(convert_byte_to_short(plane.pixels), GRAY16,
                     palette=plane.palette)
    if plane.image_type == GRAY16:                              # :146-147
        return plane
    if plane.image_type == GRAY32:                              # :148-149
        return Plane(convert_float_to_short(plane, do_scaling), GRAY16,
                     palette=plane.palette)
    grey = convert_rgb_to_byte(plane.pixels)                    # :151
    return Plane(convert_byte_to_short(grey), GRAY16, palette=None)      # :152


def convert_to_float(plane, c_table=None):
    """TypeConverter.convertToFloat, TypeConverter.java:192-205.

    `case FLOAT: return ip` (`:198-199`) — the same object again, and it is why
    `convertToFloatProcessor` needs its `duplicate()`
    (`image_processor.convert_to_float_processor`).

    `case RGB: return convertRGBToFloat()` (`:200-201`) — **no calibration table**, and
    none is possible: an RGB plane has no index to look up.
    """
    if plane.image_type in (GRAY8, COLOR_256):                  # :194-195
        return Plane(convert_byte_to_float(plane.pixels, c_table), GRAY32,
                     palette=plane.palette)
    if plane.image_type == GRAY16:                              # :196-197
        return Plane(convert_short_to_float(plane.pixels, c_table), GRAY32,
                     palette=plane.palette)
    if plane.image_type == GRAY32:                              # :198-199
        return plane
    return Plane(convert_rgb_to_float(plane.pixels), GRAY32,    # :200-201
                 palette=plane.palette)


def convert_to_rgb(plane):
    """TypeConverter.convertToRGB, TypeConverter.java:248-255.

        if (type==RGB) return ip;
        else {
            ImageProcessor ip2 = ip.convertToByte(doScaling);
            return new ColorProcessor(ip2.createImage());
        }

    **Two conversions, and the second goes through the colour model.**
    `ip2.createImage()` draws the 8-bit plane through its `IndexColorModel`, and
    `new ColorProcessor(Image)` grabs the result back as packed `0xFFrrggbb` — so the
    palette decides the answer. On the grey ramp every entry is `r=g=b=i` and the round
    trip is the identity, which is why `rgb / a8` records the same pixels a plain
    grey-to-grey copy would; on an inverting LUT it would not.

    `doScaling` is **true** for every caller (`ImageProcessor.java:2500`), so the 8-bit
    step is scaled by the source's display range.
    """
    from pyfiji.ij1 import color_processor

    if plane.image_type == COLOR_RGB:                           # :249-250
        return plane
    ip2 = convert_to_byte(plane, True)                          # :252
    palette = lut.grayscale().palette if ip2.palette is None else ip2.palette
    # `createImage()` then `new ColorProcessor(Image)`: index -> palette entry ->
    # packed int. `pack_rgb` writes the `0xff` alpha the `PixelGrabber` reads back.
    return Plane(color_processor.pack_rgb(np.asarray(palette)[ip2.pixels]),
                 COLOR_RGB)
