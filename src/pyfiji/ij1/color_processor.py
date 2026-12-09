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

`setMinAndMax(min, max, channels)` (`:165-185`), `applyTable(lut, channels)` (`:644-679`), and
`snapshot()`/`reset()`/`caSnapshot` (`:188-229`) are also transcribed for `ContrastAdjuster`
(`Color Balance...` and RGB slider/Apply undo). On a freshly opened reader processor where
no snapshot has been taken, `reset()` remains a no-op.
"""
from __future__ import annotations

import weakref

import numpy as np

from pyfiji.ij1 import image_plus, image_processor

_ca_snapshots: weakref.WeakKeyDictionary[object, dict] = weakref.WeakKeyDictionary()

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


def get_hsb(plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """getHSB(byte[],byte[],byte[]), ColorProcessor.java:444-457 — **and it truncates.**

        c = pixels[i];
        r = (c&0xff0000)>>16;  g = (c&0xff00)>>8;  b = c&0xff;
        hsb = Color.RGBtoHSB(r, g, b, hsb);
        H[i] = (byte)((int)(hsb[0]*255.0));           // :453
        S[i] = (byte)((int)(hsb[1]*255.0));           // :454
        B[i] = (byte)((int)(hsb[2]*255.0));           // :455

    **`(int)` and not `Math.round`**, so a brightness of 200/255 comes back as 199 whenever
    the quotient lands a hair below the integer — and the byte overload is the only one that
    does this: `getHSB(float[],float[],float[])` at `:460-474` stores `hsb[i]` whole. ij1 has
    two methods of one name and one of them loses a level per component.
    `BackgroundSubtracter.java:177` calls the **byte** one.

    `*255.0` is a `double` multiply on a `float` operand, so the widening happens before the
    truncation and the answer is not `(int)(hsb[0]*255.0f)`. `java_int` is the cast.

    The alpha byte is not read, exactly as `get_rgb` does not read it — so the round trip
    through `set_hsb` comes back opaque.
    """
    from pyfiji.ij1 import java_color
    from pyfiji.ij1.float_processor import java_int

    def _byte(component):
        widened = np.asarray(component, dtype=np.float64) * 255.0
        return (java_int(widened) & 0xFF).astype(np.uint8)

    red, green, blue = get_rgb(plane)                    # :449-451
    hue, saturation, brightness = java_color.rgb_to_hsb(red, green, blue)   # :452
    return _byte(hue), _byte(saturation), _byte(brightness)


def _as_rgb_plane(pixels):
    if isinstance(pixels, image_processor.Plane):
        return pixels
    return image_processor.Plane(
        pixels=np.asarray(pixels, dtype=np.uint32),
        image_type=image_plus.COLOR_RGB,
    )


def _build_hsb_stack(width: int, height: int, image_type: int,
                     h: np.ndarray, s: np.ndarray, b: np.ndarray):
    """Build the 3-slice Hue/Saturation/Brightness stack for `getHSBStack` / `getHSB32Stack`."""
    from pyfiji.ij1 import image_stack, lut

    cm = lut.grayscale()                                       # :484 / :501
    stack = image_stack.Stack(width, height, image_type,
                              palette=cm.palette)              # :485 / :502
    stack.add_slice(h, "Hue")                                  # :486 / :503
    stack.add_slice(s, "Saturation")                           # :487 / :504
    stack.add_slice(b, "Brightness")                           # :488 / :505
    return stack                                               # :489 / :506


def get_hsb_stack(pixels):
    """getHSBStack, ColorProcessor.java:477-490 — 3-slice 8-bit stack (Hue, Saturation, Brightness)."""
    plane = _as_rgb_plane(pixels)
    height, width = plane.pixels.shape                         # :478-479
    h, s, b = get_hsb(plane)                                   # :483
    return _build_hsb_stack(width, height, image_plus.GRAY8, h, s, b)


def get_hsb32_stack(pixels):
    """getHSB32Stack, ColorProcessor.java:494-507 — 3-slice 32-bit float stack (Hue, Saturation, Brightness)."""
    from pyfiji.ij1 import java_color

    plane = _as_rgb_plane(pixels)
    height, width = plane.pixels.shape                         # :495-496
    red, green, blue = get_rgb(plane)                          # :465-467
    h, s, b = java_color.rgb_to_hsb(red, green, blue)          # :468-471, :500
    return _build_hsb_stack(width, height, image_plus.GRAY32, h, s, b)


def set_hsb(hue, saturation, brightness) -> np.ndarray:
    """setHSB(byte[],byte[],byte[]) (`ColorProcessor.java:583-591`) and
    setHSB(float[],float[],float[]) (`:594-597`).

        hue        = (float)((H[i]&0xff)/255.0);
        saturation = (float)((S[i]&0xff)/255.0);
        brightness = (float)((B[i]&0xff)/255.0);
        pixels[i] = Color.HSBtoRGB(hue, saturation, brightness);

    **The division is `double` and the narrowing comes after it** for byte inputs, where
    `RGBtoHSB`'s own `((float) cmax) / 255.0f` divides in `float`. Floating-point inputs
    (`float32` / `float64`) take `:594-597` instead and pass straight through to
    `Color.HSBtoRGB` unclamped without dividing by `255.0`.

    Returns the packed plane rather than writing one, which is ADR 0007's shape; every pixel
    is opaque because `HSBtoRGB` ORs `0xff000000` in.
    """
    from pyfiji.ij1 import java_color
    from pyfiji.ij1.float_processor import java_float

    def _float(component):
        arr = np.asarray(component)
        if np.issubdtype(arr.dtype, np.floating):
            return java_float(arr)                             # :596
        return java_float((arr.astype(np.int64) & 0xFF).astype(np.float64) / 255.0)  # :586-588

    return java_color.hsb_to_rgb(_float(hue), _float(saturation), _float(brightness))


def get_brightness(plane: image_processor.Plane) -> image_processor.Plane:
    """getBrightness, ColorProcessor.java:510-524 — brightness plane as GRAY32 float32.

    Extracts R, G, B without alpha (`:517-519`), computes HSB via `Color.RGBtoHSB`
    (`:520`), and returns `Plane(b.astype(np.float32), GRAY32)` (`:523`).
    """
    from pyfiji.ij1 import java_color

    plane = _as_rgb_plane(plane)
    red, green, blue = get_rgb(plane)                         # :517-519
    _, _, brightness = java_color.rgb_to_hsb(red, green, blue)  # :520-521
    return image_processor.Plane(
        np.ascontiguousarray(brightness, dtype=np.float32),
        image_plus.GRAY32)                                    # :523


def set_brightness(plane: image_processor.Plane,
                   fp: image_processor.Plane) -> image_processor.Plane:
    """setBrightness(FloatProcessor), ColorProcessor.java:600-618.

    Validates `brightness.size == r.size`, raising `ValueError("fp is wrong size")`
    otherwise (`:605-606`), clamps brightness to `[0.0, 1.0]` in `float32` (`:614-615`),
    repacks via `Color.HSBtoRGB` (`:616`, forcing alpha `0xff`), and returns
    `plane.like(packed)`.
    """
    from pyfiji.ij1 import java_color

    plane = _as_rgb_plane(plane)
    red, green, blue = get_rgb(plane)                         # :609-611
    brightness = np.asarray(
        fp.pixels if isinstance(fp, image_processor.Plane) else fp,
        dtype=np.float32)                                     # :604
    if brightness.size != red.size:                           # :605
        raise ValueError("fp is wrong size")                  # :606
    brightness = brightness.reshape(red.shape)
    hue, saturation, _ = java_color.rgb_to_hsb(red, green, blue)  # :612
    bvalue = np.where(brightness < np.float32(0.0), np.float32(0.0), brightness)  # :614
    bvalue = np.where(bvalue > np.float32(1.0), np.float32(1.0), bvalue)          # :615
    packed = java_color.hsb_to_rgb(hue, saturation, bvalue)   # :616
    return plane.like(packed)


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

    `(int)` on a Java double truncates toward zero — and when `max == min` (`0.0, 0.0` or
    `100.0, 100.0`), `256.0 * v / 0.0` yields `NaN` (cast to `0`) or `±Infinity` (saturated
    to `Integer.MAX_VALUE`/`MIN_VALUE` and clamped to `255`/`0`), which `java_int` reproduces.
    """
    from pyfiji.ij1 import float_processor

    lo = int(float_processor.java_int(float(minimum)))         # :168 — `(int)`, not round
    v = np.arange(TABLE_SIZE, dtype=np.float64) - lo           # :172
    with np.errstate(divide="ignore", invalid="ignore"):
        scaled = 256.0 * v / (float(maximum) - float(minimum))  # :174 — the *doubles* divide
    v_int = float_processor.java_int(scaled)
    return np.clip(v_int, 0, 255).astype(np.uint32)            # :175-178


def _snapshot_state(target) -> dict:
    """Return the per-image/plane snapshot record (`snapshotPixels` and `caSnapshot`)."""
    state = _ca_snapshots.get(target)
    if state is None:
        state = {"pixels": None, "ca_snapshot": False}
        _ca_snapshots[target] = state
    return state


def _target_pixels(target) -> np.ndarray:
    """Front RGB pixel buffer for an `ImagePlus` or `Plane`."""
    if hasattr(target, "plane") and callable(target.plane):
        return target.plane()
    return target.pixels


def ca_snapshot(target, value: bool | None = None) -> bool:
    """`ColorProcessor.caSnapshot()` / `caSnapshot(boolean)`, ColorProcessor.java:222-229."""
    state = _snapshot_state(target)
    if value is not None:
        state["ca_snapshot"] = bool(value)                       # :223
    return bool(state["ca_snapshot"])                            # :228


def snapshot(target) -> np.ndarray:
    """`ColorProcessor.snapshot()`, ColorProcessor.java:188-195 — copy pixels and clear `caSnapshot`."""
    state = _snapshot_state(target)
    pixels = np.asarray(_target_pixels(target), dtype=np.uint32)
    snap = np.array(pixels, dtype=np.uint32, copy=True)          # :191-193
    state["pixels"] = snap
    state["ca_snapshot"] = False                                 # :194
    return snap


def reset(target, mask=None, roi=None) -> None:
    """`ColorProcessor.reset()` (`:198-201`) and `reset(ImageProcessor mask)` (`:204-219`)."""
    state = _ca_snapshots.get(target)
    if state is None or state["pixels"] is None:                 # :199, :205
        return
    snap = state["pixels"]
    pixels = _target_pixels(target)
    if mask is None:                                             # :198-201
        if snap.shape == pixels.shape:
            np.copyto(pixels, snap)                              # :200
        return
    h, w = pixels.shape
    rx, ry, rw, rh = (0, 0, w, h) if roi is None else tuple(int(v) for v in roi)
    mask_arr = np.asarray(mask)
    if mask_arr.shape != (rh, rw):                               # :207
        raise ValueError("Mask size != ROI size")                # :208
    box_pix = pixels[ry:ry + rh, rx:rx + rw]
    box_snap = snap[ry:ry + rh, rx:rx + rw]
    outside = mask_arr == 0                                      # :214
    box_pix[outside] = box_snap[outside]                         # :215


def apply_table(pixels: np.ndarray, table: np.ndarray, roi=None) -> np.ndarray:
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

    Walks `roi` (`rx, ry, rw, rh`) when supplied, leaving outside pixels untouched.
    """
    if roi is None:
        r = table[(pixels >> 16) & 0xFF]
        g = table[(pixels >> 8) & 0xFF]
        b = table[pixels & 0xFF]
        return (0xFF000000 | (r << 16) | (g << 8) | b).astype(np.uint32)
    rx, ry, rw, rh = (int(v) for v in roi)
    out = np.array(pixels, dtype=np.uint32, copy=True)
    if rw <= 0 or rh <= 0:
        return out
    box = out[ry:ry + rh, rx:rx + rw]
    r = table[(box >> 16) & 0xFF]
    g = table[(box >> 8) & 0xFF]
    b = table[box & 0xFF]
    out[ry:ry + rh, rx:rx + rw] = (0xFF000000 | (r << 16) | (g << 8) | b).astype(np.uint32)
    return out


def apply_table_channels(pixels: np.ndarray, table: np.ndarray, channels: int,
                         roi=None) -> np.ndarray:
    """`ColorProcessor.applyTable(int[] lut, int channels)`, `ColorProcessor.java:644-679`."""
    h, w = pixels.shape
    rx, ry, rw, rh = (0, 0, w, h) if roi is None else tuple(int(v) for v in roi)
    out = np.array(pixels, dtype=np.uint32, copy=True)
    if rw <= 0 or rh <= 0:
        return out
    box = out[ry:ry + rh, rx:rx + rw]
    r_in = (box >> 16) & 0xFF
    g_in = (box >> 8) & 0xFF
    b_in = box & 0xFF
    if channels == 4:                                            # :650-653
        r, g, b = table[r_in], g_in, b_in
    elif channels == 2:                                          # :654-657
        r, g, b = r_in, table[g_in], b_in
    elif channels == 1:                                          # :658-661
        r, g, b = r_in, g_in, table[b_in]
    elif (channels & 6) == 6:                                    # :662-665
        r, g, b = table[r_in], table[g_in], b_in
    elif (channels & 5) == 5:                                    # :666-669
        r, g, b = table[r_in], g_in, table[b_in]
    elif (channels & 3) == 3:                                    # :670-673
        r, g, b = r_in, table[g_in], table[b_in]
    else:
        r = g = b = np.zeros_like(r_in, dtype=np.uint32)
    out[ry:ry + rh, rx:rx + rw] = (
        0xFF000000 | (r.astype(np.uint32) << 16)
        | (g.astype(np.uint32) << 8) | b.astype(np.uint32)
    ).astype(np.uint32)                                          # :675
    return out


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


def set_min_and_max(imp_or_plane, minimum: float, maximum: float,
                    channels: int = 7, roi=None):
    """`ColorProcessor.setMinAndMax(double, double)` (`:161-163`) and `(double, double, int)` (`:165-186`).

    Accepts either an `ImagePlus` (mutating its display range and front plane in place and
    returning `None`, as `DICOM`, `Concatenator`, and `ContrastAdjuster` call it) or an
    `image_processor.Plane` (returning a new `Plane` with truncated `dmin`/`dmax` and
    remapped `0xFFrrggbb` pixels, as `image_processor.set_min_and_max` dispatches it).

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
    `ImagePlus.set_display_range` applies to every type. On a `Plane` directly, `(0, 0)`
    likewise runs the `ColorProcessor` ramp (`lut[0]=0`, `lut[1..255]=255`) rather than
    resetting.
    """
    from pyfiji.ij1 import float_processor

    if isinstance(imp_or_plane, image_processor.Plane):
        plane = imp_or_plane
        if plane.image_type != image_plus.COLOR_RGB:
            raise ValueError(f"ColorProcessor.setMinAndMax on image type {plane.image_type}; "
                             "ij1 dispatches this per processor class and the other three "
                             "are byte_processor/short_processor's")
        if maximum < minimum:                               # :166
            return plane
        lo = float(int(float_processor.java_int(float(minimum))))  # :168
        hi = float(int(float_processor.java_int(float(maximum))))  # :169
        table = ramp(minimum, maximum)                      # :168-179
        if roi is not None:
            roi = image_processor.set_roi(plane, roi)
        px = np.asarray(plane.pixels, dtype=np.uint32)
        if channels == 7:                                   # :182-183
            remapped = apply_table(px, table, roi=roi)
        else:                                               # :184-185
            remapped = apply_table_channels(px, table, channels, roi=roi)
        return plane.like(remapped, dmin=lo, dmax=hi)

    imp = imp_or_plane
    if imp.image_type != image_plus.COLOR_RGB:
        raise ValueError(f"ColorProcessor.setMinAndMax on image type {imp.image_type}; "
                         "ij1 dispatches this per processor class and the other three "
                         "are byte_processor/short_processor's")
    if maximum < minimum:                                   # :166
        return
    imp.set_display_range(minimum, maximum)                 # :168-169, truncating
    table = ramp(minimum, maximum)                          # :168-179
    reset(imp)                                              # :181
    front = imp.plane()
    if roi is not None:
        roi = image_processor.set_roi(imp.processor(), roi)
    if channels == 7:                                       # :182-183
        front[...] = apply_table(front, table, roi=roi)
    else:                                                   # :184-185
        front[...] = apply_table_channels(front, table, channels, roi=roi)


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
        for coefficient, values in zip(k, window, strict=False):           # :1142-1150 and its twins
            channel = ((values >> np.uint32(shift)) & np.uint32(0xFF)).astype(np.int64)
            total = float_processor.java_int_sum(
                total + float_processor.java_int_sum(coefficient * channel))
        total = float_processor.java_int_div(total, scale)   # :1151, no rounding term
        total = np.clip(total, 0, 255).astype(np.uint32)     # :1152-1153
        packed |= total << np.uint32(shift)                  # :1182-1184
    out[y_min:y_max + 1, x_min:x_max + 1] = packed           # :1181
    return out


#: `ColorProcessor.java:690-692` — twelve `RGB_*` operations `filterRGB` dispatches on, and
#: **they are a different numbering from `ImageProcessor`'s six `filter` types**:
#: `RGB_NOISE=0` where `BLUR_MORE=0`, `RGB_FIND_EDGES=2` where `MEDIAN_FILTER=2`. Two
#: switches, two vocabularies, one class — so a value handed to the wrong one is a plausible
#: operation rather than an error, which is why both sets are named rather than inlined.
#:
#: All twelve `filterRGB` operations (`:699-810`) are transcribed in `filter_rgb`.
RGB_NOISE, RGB_MEDIAN, RGB_FIND_EDGES = 0, 1, 2
RGB_ERODE, RGB_DILATE, RGB_THRESHOLD, RGB_ROTATE = 3, 4, 5, 6
RGB_SCALE, RGB_RESIZE, RGB_TRANSLATE, RGB_MIN, RGB_MAX = 7, 8, 9, 10, 11

#: Empty as of B34-1: all twelve `filterRGB` arms are now wired into `filter_rgb`.
#: Kept as an empty dict for API stability.
_UNREAD_RGB_ARMS = {}


def filter_rgb(pixels, rgb_type, arg=0.0, roi=None, arg2=0.0, method=None,
               background=None):
    """`filterRGB(int,double,double)`, ColorProcessor.java:699-810 — **split, filter thrice,
    recombine**, and every one of those three steps loses or moves something.

        byte[] R,G,B = new byte[width*height]; getRGB(R, G, B);        :701-704
        Rectangle roi = new Rectangle(roiX, roiY, roiWidth, roiHeight);
        ByteProcessor r = new ByteProcessor(width, height, R, null); r.setRoi(roi);
        …                                                              :706-718
        case RGB_NOISE:       r.noise(arg); g.noise(arg); b.noise(arg);     :722-726
        case RGB_FIND_EDGES:  r.findEdges(); g.findEdges(); b.findEdges();  :732-736
        case RGB_SCALE:       r.scale(arg, arg2); ...                       :760-767
        case RGB_RESIZE:      r2 = r.resize(w, h); ... return ip2;          :768-782
        R = r.getPixels(); …; setRGB(R, G, B);                         :803-807

    **The alpha byte does not survive**, and it is lost twice over: `getRGB` reads three
    channels (`:531-533`) and `setRGB` writes `0xff000000 | …` (`:575-579`). So an RGB
    `Find Edges`, `Add Noise`, bicubic `Scale` or bicubic `Resize` returns an opaque image
    **over the whole plane**, selection or not — the split and the recombine ignore the roi
    entirely and only the three `ByteProcessor`s honour it.

    **`RGB_NOISE` draws red, then green, then blue, from one generator.**
    `ImageProcessor.rnd` is `protected static` (`:117`) and `seed` beside it, and
    `ByteProcessor.noise` sets `seed = Double.NaN` on its **first** line group — so a
    `setRandomSeed` before an RGB noise row seeds the *red* plane and the green and blue
    planes continue that stream. One seed, three planes, and the only reproducible thing is
    the triple. `java_random`'s module docstring is the account of the one-shot seed; this
    is its sharpest consequence, because here the three consumers are inside one menu click.

    **`RGB_FIND_EDGES` calls `r.findEdges()` and `RGB_MIN` calls `r.filter(MIN)`**, and the
    difference between those two spellings is a guard. `ByteProcessor` inherits
    `ImageProcessor.findEdges` (`:1648-1652`), which opens `if (width>1)`; `filter(int)` has
    no such test. So of the twelve arms, `RGB_FIND_EDGES` is the **only one whose per-plane
    call goes through a guarded wrapper** — `RGB_MEDIAN`, `RGB_MIN` and `RGB_MAX` all reach
    `filter` directly — and a one-pixel-wide RGB image therefore comes back from
    `Process ▸ Find Edges` untouched.

    **`setBackgroundValue` and `setInterpolationMethod` are set on all three planes
    (`:713-718`)** before the switch: `(bgColor&0xff0000)>>16`, `(bgColor&0xff00)>>8`,
    `bgColor&0xff`, and `interpolationMethod` (`BICUBIC` by default when reached from
    `ColorProcessor.scale`/`resize`). `RGB_SCALE` and `RGB_RESIZE` both read them through
    `ByteProcessor.getBicubicInterpolatedPixel`'s edge arm.

    `showProgress` at `:700`, `:720`, and once per plane, is left out for `convolve3x3`'s
    reason.

    Returns the packed plane (`RGB_RESIZE` builds a `(h, w)` plane rather than `(height,
    width)`).
    """
    from pyfiji.ij1 import byte_processor

    packed = np.asarray(pixels, dtype=np.uint32)
    plane = image_processor.Plane(pixels=packed, image_type=image_plus.COLOR_RGB)
    planes = list(get_rgb(plane))                                       # :704
    bg_color = image_processor.RGB_BACKGROUND if background is None else int(background)
    interp = image_processor.BICUBIC if method is None else method
    for index, channel in enumerate(planes):
        ch_bg = float((bg_color >> (16 - 8 * index)) & 0xFF)            # :713-715
        if rgb_type == RGB_NOISE:                                       # :722-726
            planes[index] = byte_processor.noise(channel, arg, roi=roi)
        elif rgb_type == RGB_MEDIAN:                                    # :727-731
            planes[index] = byte_processor.median_filter(channel, roi=roi)
        elif rgb_type == RGB_FIND_EDGES:                                # :732-736
            if channel.shape[1] > 1:
                # `r.findEdges()` and not `r.filter(FIND_EDGES)` — `ImageProcessor.java:1649`'s
                # guard, which the docstring above is about.
                planes[index] = byte_processor.filter_(
                    channel, image_processor.FIND_EDGES, roi=roi)
        elif rgb_type == RGB_THRESHOLD:                                 # :737-740
            planes[index] = byte_processor.auto_threshold(channel, roi=roi)
        elif rgb_type == RGB_ERODE:                                     # :741-745
            planes[index] = byte_processor.erode(channel, roi=roi)
        elif rgb_type == RGB_DILATE:                                    # :746-750
            planes[index] = byte_processor.dilate(channel, roi=roi)
        elif rgb_type == RGB_ROTATE:                                    # :751-759
            ch_plane = image_processor.Plane(channel, image_plus.GRAY8)
            planes[index] = image_processor.rotate(
                ch_plane, arg, rect=roi, method=interp, background=ch_bg).pixels
        elif rgb_type == RGB_SCALE:                                     # :760-767
            ch_plane = image_processor.Plane(channel, image_plus.GRAY8)
            planes[index] = image_processor.scale(
                ch_plane, arg, arg2, rect=roi, method=interp, background=ch_bg).pixels
        elif rgb_type == RGB_RESIZE:                                    # :768-782
            ch_plane = image_processor.Plane(channel, image_plus.GRAY8)
            planes[index] = image_processor.resize(
                ch_plane, int(arg), int(arg2), rect=roi, method=interp,
                background=ch_bg).pixels
        elif rgb_type == RGB_TRANSLATE:                                 # :783-789
            ch_plane = image_processor.Plane(channel, image_plus.GRAY8)
            planes[index] = image_processor.translate(
                ch_plane, arg, arg2, rect=roi, method=interp).pixels
        elif rgb_type == RGB_MIN:                                       # :790-794
            planes[index] = byte_processor.filter_(
                channel, image_processor.MIN, roi=roi)
        elif rgb_type == RGB_MAX:                                       # :795-799
            planes[index] = byte_processor.filter_(
                channel, image_processor.MAX, roi=roi)
    # `:803-807` / `:779-782` — `setRGB` sets `0xff000000` over the whole array.
    return set_rgb(*planes)                                             # :807


def scale_rgb_bicubic(plane: image_processor.Plane, x_scale: float, y_scale: float,
                      rect=None, background: float | None = None) -> image_processor.Plane:
    """`ColorProcessor.scale` with `BICUBIC` (`ColorProcessor.java:841-844`, `filterRGB(RGB_SCALE):760-767`)."""
    packed = filter_rgb(plane.pixels, RGB_SCALE, x_scale, roi=rect, arg2=y_scale,
                        method=image_processor.BICUBIC, background=background)
    return plane.like(packed)


def blur_more(pixels, roi=None):
    """`blurMore()`, ColorProcessor.java:1207-1253 — **the one 3x3 arm that is not split.**

    Its own javadoc says why: *"3x3 unweighted smoothing is implemented directly, does not
    convert the image to three ByteProcessors"*. So `Process ▸ Smooth` on an RGB image is
    the only one of the three 3x3 rows whose alpha byte question has a different answer from
    its neighbours' — and the answer is the *same*, because `:1249` writes
    `0xff000000 | …` as well. What differs is the **arithmetic**:

        int rsum = (p1 & 0xff0000) + … + (p9 & 0xff0000);              :1242-1243
        pixels[offset++] = 0xff000000
            | (((rsum+(4<<16))/9) & 0xff0000)
            | (((gsum+(4<<8))/9) & 0xff00)
            | ((bsum+4)/9;                                             :1249

    **The three channels are summed *in place* in the packed word** — red as multiples of
    65536, green as multiples of 256 — and the rounding term is shifted to match. That is
    the same `(sum+4)/9` the 8-bit arm computes (`ByteProcessor.java:600`) with both sides
    scaled by the same power of two, so it agrees exactly; the `& 0xff0000` after the
    division is what stops red's quotient from bleeding into green's bits, and it is needed
    because nine bytes at 255 plus 4 divided by 9 is 255 and the shifted arithmetic can
    carry. Transcribed per channel here rather than in the packed word, because the packed
    form buys nothing in numpy and the mask would then read as a clamp it is not.

    **It reads the pixels, not a copy** — the three row buffers (`:1211-1214`) are filled a
    row ahead of the writes, so every read is of an original row even though no
    `getPixelsCopy` is called. Worth naming because it is the only 3x3 method here that does
    not start with one, and a transcription that reused `out` as the source would be wrong
    by a row.

    The window is `image_processor.neighbourhood_3x3`: `prevRow` is
    `pixels[max(roiY-1,0)]` at the first iteration and `pixels[y-1]` afterwards, `nextRow`
    is `pixels[y+1]` or `thisRow` at the last row (`:1220-1223`), and the columns clamp
    through the `roiX==0 ? roiX : roiX-1` initialisation and the `if (x < width-1)` guard
    (`:1228-1238`). That is edge replication in both axes — the same rule the three grey
    `convolve3x3` overrides compute, and **not** the interior-only rule
    `ColorProcessor.convolve3x3` forty lines above computes. One class, two 3x3 window
    conventions, and which one a row gets depends on whether ij1 reached it through `filter`
    or through `convolve3x3`.
    """
    from pyfiji.ij1 import float_processor

    src = np.asarray(pixels, dtype=np.uint32)
    out = np.array(src, dtype=np.uint32, copy=True)
    window, (rx, ry, rw, rh) = image_processor.neighbourhood_3x3(src, roi)
    if rw <= 0 or rh <= 0:
        return out
    packed = np.full(window[4].shape, 0xFF000000, dtype=np.uint32)      # :1249
    for shift in (16, 8, 0):
        total = np.zeros(window[4].shape, dtype=np.int64)
        for values in window:                                           # :1242-1247
            total = total + ((values >> np.uint32(shift))
                             & np.uint32(0xFF)).astype(np.int64)
        total = float_processor.java_int_div(total + 4, 9)              # :1249
        packed |= total.astype(np.uint32) << np.uint32(shift)
    out[ry:ry + rh, rx:rx + rw] = packed
    return out


def filter_(pixels, filter_type, roi=None):
    """`filter(int)`, ColorProcessor.java:1194-1205 — **an `if`-chain whose `else` is a
    filter**.

        if (type == FIND_EDGES) filterRGB(RGB_FIND_EDGES, 0, 0);
        else if (type == MEDIAN_FILTER) filterRGB(RGB_MEDIAN, 0, 0);
        else if (type == MIN) filterRGB(RGB_MIN, 0, 0);
        else if (type == MAX) filterRGB(RGB_MAX, 0, 0);
        else blurMore();

    **There is no default arm and no `BLUR_MORE` test.** Four named types fall through to
    `blurMore()`, and so does everything else — `CONVOLVE`, a negative, a number nobody
    declared. `ShortProcessor.filter3x3` and `FloatProcessor.filter3x3` answer an unknown
    type by doing *nothing*; `ByteProcessor.filter` answers it by leaving `sum` at its
    initialiser and writing 0 over the interior; this one answers it by smoothing. Four
    classes, four behaviours for one wrong argument — which is why every caller of
    `image_processor.filter_` is a named type and this function refuses rather than
    imitating the fall-through.

    That refusal is the one place this transcription is **narrower** than ij1 on purpose.
    `Process ▸ Smooth` reaches `blurMore` through `BLUR_MORE`, which is the reachable half
    of the `else`; the unreachable half is a branch no menu row and no PyFiji caller can
    produce, and reproducing it would mean answering `MEDIAN_FILTER` with a mean.
    """
    from pyfiji.ij1 import shortfall

    if filter_type == image_processor.FIND_EDGES:                       # :1195-1196
        return filter_rgb(pixels, RGB_FIND_EDGES, 0.0, roi)
    if filter_type == image_processor.BLUR_MORE:                        # :1203, the else
        return blur_more(pixels, roi)
    if filter_type in (image_processor.MEDIAN_FILTER, image_processor.MIN,
                       image_processor.MAX):                            # :1197-1202
        rgb = {image_processor.MEDIAN_FILTER: RGB_MEDIAN,
               image_processor.MIN: RGB_MIN, image_processor.MAX: RGB_MAX}[filter_type]
        return filter_rgb(pixels, rgb, 0.0, roi)
    raise shortfall.NotTranscribed(
        f"ColorProcessor.filter (:1194-1205) has no default arm — filter type "
        f"{filter_type} would reach its else and be smoothed, which PyFiji will not do "
        f"on a caller's behalf")


def noise(pixels, standard_deviation, roi=None):
    """`noise(double)`, ColorProcessor.java:812-814 — one statement, `filterRGB(RGB_NOISE)`.

    **ij1's parameter is named `range` here and `standardDeviation` everywhere else**, and
    it is a standard deviation: the value goes straight to `ByteProcessor.noise`, whose
    rejection loop makes it one. The name is the only thing about this method that is not
    the other three classes'.
    """
    return filter_rgb(pixels, RGB_NOISE, standard_deviation, roi)       # :813


def find_edges(pixels, roi=None):
    """`findEdges()`, ColorProcessor.java:820-822 — `filterRGB(RGB_FIND_EDGES, 0.0)`.

    **An override, so `ImageProcessor.findEdges`' `if (width>1)` guard (`:1649-1652`) is not
    on this method — and it is back three lines later.** `filter_rgb`'s `RGB_FIND_EDGES` arm
    calls `r.findEdges()` on each of three `ByteProcessor`s, and *those* inherit the guarded
    one. So the override changes nothing a caller can see, and a one-pixel-wide RGB image is
    returned unfiltered exactly as an 8-bit one is.

    Recorded here rather than left implicit because the override is the sort of line a
    transcription reads as a deliberate exemption. It is not one; `filter_rgb`'s docstring
    has the comparison with `RGB_MIN`, which really does skip the guard, and
    `filters-reference.tsv`'s `columnRGB` rows are what settled it.
    """
    return filter_rgb(pixels, RGB_FIND_EDGES, 0.0, roi)                 # :821

