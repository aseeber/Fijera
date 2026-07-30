# A colour image and a float image on screen

[#63](https://github.com/aseeber/PyFiji/issues/63). `ImagePlus.display_plane` transcribed
three of ij1's five image types and `ui/canvas.py` built every `QImage` as
`Format_Grayscale8`, so PyFiji could **read** a colour image and could not **show** one.
Both doors failed identically — `python -m pyfiji --open <file>` and a drop — and the
readers had been right the whole time.

Seven references, one probe, no Fiji launched:
[`tools/canvas_pixels_reference.js`](../../tools/canvas_pixels_reference.js) under `jjs`
with `ij-1.54p.jar` on the classpath, checked back by
[`tools/canvas_pixels_survey.py --check`](../../tools/canvas_pixels_survey.py) with no
Fiji and no JRE.

## 1. Criterion 1 was one question with two answers, and the reading is wrong

The ticket asks which of `create8BitImage` / `createImage` the canvas path reaches, "with
the other refused by name". Settled by reflection rather than by reading, because the
part that matters is an **absence**:

```
declares.ImageProcessor    create8BitImage/0 createImage/0
declares.ByteProcessor     create8BitImage/0 createBufferedImage/0 createImage/0
declares.ShortProcessor    create8BitImage/0 create8BitImage/1 createBufferedImage/0 …
declares.FloatProcessor    create8BitImage/0 create8BitImage/1 createBufferedImage/0 …
declares.ColorProcessor                      createBufferedImage/0 createImage/0
declares.IntProcessor      create8BitImage/0 create8BitImage/1 createBufferedImage/0 …
ColorProcessor.create8BitImage()   null
```

**`ColorProcessor` does not declare `create8BitImage` at all.** The base is a stub
returning null (`ImageProcessor.java:2808`) and four of the five subclasses override it;
invoked on a `ColorProcessor` by reflection it really does return null. So the message
`display_plane` used to raise — *"no create8BitImage transcription for image type 4"* —
cited a method that does not exist for that type.

The door is `ImagePlus.getImage()` (`:597-601`) → `ip.createImage()` for both new types,
and the 8-bit step exists only under `FloatProcessor`'s: `createImage` (`:157-186`)
reaches the **private** `create8BitImage(boolean)` at `:190-207`, where the no-arg
override at `:211-212` is `TypeConverter`'s door (`TypeConverter.java:78,97`) and is
refused by name in `ij1/float_processor.py`.

An absence needs an asset that could have shown the presence — CONTEXT.md's
thirty-fourth caution — which is why the `env` pane lists every declared method of all
six processors instead of asserting the one that is missing.

## 2. The RGB arm has no arithmetic, and that resolves #55 rather than contradicting it

`ColorProcessor.createImage` is four lines into `createBufferedImage` (`:68-80`), which
wraps the packed `int[]` in a `DataBufferInt` and a
`DirectColorModel(24, 0xff0000, 0xff00, 0xff)` and hands it over. **No display range is
consulted**, driven both ways rather than read:

| what was done to a 2×2 ColorProcessor | `createImage().getRGB(1,1)` |
| --- | --- |
| nothing | `ffaabbcc` |
| the private `min`/`max` fields written to 0..64 | `ffaabbcc` — unmoved |
| `setMinAndMax(0, 64)` | **`ffffffff`** |

#55 found that `ColorProcessor` alone **rewrites its pixels** where the other three remap
a palette or rescale into a buffer (`ColorProcessor.java:181-185`), and could say only
that it does. This says why it must: there is no LUT in this path to remap, so baking the
window into the pixels is the only place it can go. By the time the canvas sees the array
the range is already in it.

Two consequences the ticket's own body has backwards:

* the criterion *"the display range really is applied — asserted at a value the identity
  table cannot produce"* is **wrong for RGB**. A canvas-level range assertion there would
  assert something ij1's canvas path does not do; the range is `setMinAndMax`'s and #55
  already tests it.
* the split between the two halves is uneven. RGB is a de-interleave with **no**
  arithmetic; GRAY32 is all of it.

## 3. `img.px` and the windowless probe agree, and for RGB the agreement *is* the finding

`Cardio (RGB DICOM)`'s raster, by two doors:

```
img.px       = 2929a1bc     command_effects.js, inside a running Fiji that had SHOWN it
raster.sha256= 2929a1bc…    canvas_pixels_reference.js, jjs, no window in the JVM
```

Equal — and equal *because* `createImage` draws the pixel array itself, so there is no
stage between the reader and the screen for the two doors to disagree in. On the GRAY32
row they differ by construction: there the drawn buffer is 8-bit where the pixels are
floats. So this is not a general "the doors agree" check; it is §2's emptiness, measured a
third way.

## 4. The float formula is the fourth, not the 16-bit one with a wider type

```
8-bit    index = (int)(256.0*(i-min)/(max-min))        ByteProcessor.java:461
16-bit   value = (int)((v-min)*256.0/(max-min+1)+0.5)  ShortProcessor.java:132,140
32-bit   value = (int)((v-min)*255.0/(max-min)+0.5)    FloatProcessor.java:198,203
RGB      lut[i] = (int)(256.0*(i-(int)min)/(max-min))  ColorProcessor.java:174
```

`255.0/(max-min)` against `256.0/(max-min+1)`. At `float.tif`'s own 0.5..60.25 window
those are `255/59.75 = 4.26778` and `256/60.75 = 4.21399`, **1.26%** apart, which walks a
pixel's grey level further apart as the value climbs: 1 level at 10.0, 2 at 30.0 and 3 at
the top of the window. So the two look alike, are a plausible reuse, and disagree on **more
than half** of the 4096 pixels. That is asserted, not assumed — and the *number* is
computed rather than estimated, because a first draft of this paragraph said "1.5% … five
grey levels" from neither.

**And this is the only one of the four that has to reproduce Java's *casts* and not just
its arithmetic.** A float plane can hold NaN and both infinities; ij1 guards for neither,
so what `(int)` does there is behaviour. All of it is measured in
`canvas-pixels-sweep.tsv` — 25 contrived values × 7 ranges — because `float.tif` has no
NaN, no infinity and no degenerate range:

* **NaN draws 0** at all seven ranges. `value < 0.0` is false for a NaN, so it passes the
  clamp untouched, and Java's `(int)` of one is 0 where `astype(int32)` gives `INT_MIN`.
* **There is no lower clamp.** `if (ivalue>maxValue)` is the only bound and the store is
  `pixels8[i] = (byte)ivalue`, so a negative `ivalue` **wraps**. Unreachable on a sane
  range and reachable the moment `max < min`, which `FloatProcessor.setMinAndMax` does not
  guard where `ByteProcessor.java:434-435` does. At `(10, 5)`: 255.0 draws **50**, 256.0
  draws 255, and 1.0E30 draws **0** because `(int)` saturates to `INT_MIN` whose low byte
  is zero.
* **`max == min` divides by zero**, which Java answers with an infinity. `0.0 * Infinity`
  is NaN, so at `(5, 5)` a pixel below the range draws 0, one *at* it draws 0, and one
  above draws 255.
* **Truncation is toward zero**, not toward negative infinity: `-12494.5` becomes
  `-12494`, whose low byte is 50 and not 49.

## 5. `findMinAndMax` skips NaN, and `plane.min()` does not

`FloatProcessor.java:92-115` walks forward to the first non-NaN, seeds both bounds from
it, and every later comparison against a NaN is false. numpy's `.min()` propagates it, so
the range would be NaN, the scale NaN and **every drawn pixel 0** — a float image with one
bad sample coming up black. Measured at four NaN positions:

| plane | ij1's range | drawn |
| --- | --- | --- |
| `1,2,3,4` | 1.0 … 4.0 | 0, 85, 170, 255 |
| `NaN,2,3,4` | **2.0** … 4.0 | 0, 0, 128, 255 |
| `1,2,3,NaN` | 1.0 … **3.0** | 0, 128, 255, 0 |
| `1,NaN,3,4` | 1.0 … 4.0 | 0, 0, 170, 255 |
| `NaN,NaN,NaN,NaN` | **NaN … NaN** | 0, 0, 0, 0 |
| `1,Infinity,3,4` | 1.0 … **Infinity** | 0, 0, 0, 0 |

The all-NaN plane really does leave both at NaN in ij1 and draws 0 rather than raising, so
that is what `find_min_and_max` returns — a raise there would be PyFiji's rule and not
ij1's. `ShortProcessor.findMinAndMax` needs none of this: a `short` cannot be NaN.

**No file in the tree reaches this branch.** Every float specimen carries a *saved*
display range, so `display_range`'s derived arm is unexercised by any specimen and the
mutation putting it back to `plane.min()` survived the whole suite. A `Z Project` AVG over
a float stack is where a NaN arrives with no range set;
`test_an_unset_range_on_a_float_image_skips_NaN_through_display_range` builds the image
rather than finding it.

## 6. A fourth quantisation rule for the display range

`FloatProcessor.setMinAndMax` is `min = (float)minimum` (`:128-129`) — a **precision**
rule where the other three are rounding rules, and the only one where an in-range argument
comes back as an infinity:

| asked | stored |
| --- | --- |
| `0.5` / `60.25` | `0.5` / `60.25` |
| `0.1` / `0.2` | `0.10000000149011612` / `0.20000000298023224` |
| `-1.0E40` / `1.0E40` | **`-Infinity` / `Infinity`** |
| `16777217` / `16777219` | **`16777216`** / `1.677722E7` |

Four sets in `image_plus` now, one per pixel type's rule, and `_store_range` is the one
place any of them lives. `float_processor.java_float` is the one place the cast lives,
because the same JLS §5.1.3 conversion narrows the *pixels* — ij1's `pixels` is a
`float[]`, so both float entry points model a 32-bit array whatever they are handed.

## 7. The canvas: one row per colour model, not a branch

`ui/canvas.py` built `QImage(…, Format_Grayscale8)` — one buffer format for one kind of
pixel. ij1 gets the format from the `ColorModel` its processor wraps the buffer in, and
there are exactly two on this path, so `QIMAGE_FORMAT` is a two-row table:

| ij1's colour model | Qt format | bytes/px |
| --- | --- | --- |
| `IndexColorModel` (`ImageProcessor.java:2668-2681`, the grey ramp) | `Format_Grayscale8` | 1 |
| `DirectColorModel(24, 0xff0000, 0xff00, 0xff)` (`ColorProcessor.java:60-62`) | `Format_RGB32` | 4 |

**`Format_RGB32` and not `Format_ARGB32`**, and the difference is invisible in the buffer:
both are `0xffRRGGBB` in a 32-bit native-endian word, and only the second *blends* the top
byte. `DirectColorModel.hasAlpha()` is **false**, and `BufferedImage.getRGB` forces the
alpha to 0xff whatever the buffer holds — so no comparison against the reference can
witness what the reader packed, and a reader that left the alpha at 0 would pass every
raster assertion and come out invisible under `Format_ARGB32`. The alpha is therefore
asserted separately, and the reason the reference cannot see it is recorded with it.

`display_image` returns a `DisplayImage(pixels, color_model)` rather than a bare array:
the buffer alone does not say how to read it, and `Image ▸ Type ▸ 8-bit` on an RGB image
moves it from 4 bytes per pixel to 1 — so `_rebuild` builds a fresh `QImage` from the
colour model every time instead of reconfiguring one in place.

## 8. Evidence

* **`tests/test_canvas_pixels.py`** — 24 tests. The two 64×64 specimens are asserted
  **whole**, pixel for pixel, because a digest says only *different* where a raster says
  *which pixel*. `Cardio` is 1e6 pixels and carries a digest, 18 probes and 16 row-band
  digests instead: the probes are the six **signed** channel differences plus the nine
  geometric points, so a channel permutation moves at least one probe and a stride or
  origin error moves the geometric ones — six "brightest channel" scores would have
  collapsed onto the same white pixel and proved nothing.
* **`tests/test_drag_and_drop.py`** — `dcm.zip` and `float.tif` join the drop matrix, and
  `test_a_dropped_colour_image_reads_but_cannot_be_drawn_yet` is **replaced** by one that
  asserts the window. The matrix is now four specimens covering four of ij1's five *image
  types* rather than three *formats*, because the type is what decides whether the canvas
  can draw the result — a format matrix would have gone green on a drop that still could
  not be shown, which is exactly how the gap survived.
* **`paintEvent` is actually run.** Every other assertion here compares a buffer or a
  `QImage`, and every window is built `show=False` — which is the shape the thirty-fifth
  caution names, so a canvas whose paint path raised would pass all of them.
  `test_painting_the_real_canvas_puts_ij1s_raster_on_a_surface` renders the real `Canvas`
  into a `QPixmap` pre-filled magenta and asserts no pre-fill pixel survives, so the
  source rectangle, the magnification and the zoom-indicator branch are all in the
  comparison. Added after review pointed out that the file's own claim to test "the
  widget" stopped at the `QImage`.
* **31 of 31 mutations caught**, over four passes. The last two came *with* the render
  test above and are the reason it exists: *"`paintEvent` draws nothing at all"* and *"a
  one-pixel-narrow source rectangle"* both **survived the whole suite** while every
  assertion here stopped at the `QImage`. The three that needed a new test are worth
  naming because two of them were the same shape:
  * **`java_int`'s NaN arm is inert through `to_display`.** `INT_MIN` is `-2**31`, whose
    low byte is 0, and `to_display` ends in `& 0xFF` — so both spellings agree on every
    pixel of every image. Kept and tested on the *function's* own contract, because it
    claims to be Java's cast and the next caller will not end in a byte mask.
  * **The float32 narrowing needed an input ij1 cannot hold.** An infinity does not
    separate the spellings; `100.49999999` does, because float32 snaps it up to `100.5`
    and the `+0.5` sum reaches 101 where 64-bit precision truncates to 100.
  * **The derived range arm needed an image nobody has.** §5.

## 9. Two things beyond what the ticket asked, and one door that stays single

The ticket's *"What to build"* is three items — `display_plane`'s two missing arms, the
canvas's per-type format, and settling criterion 1. Two changes here are outside that list
and are here on purpose:

* **`FLOAT32_RANGE_TYPES` and `_store_range`'s `(float)` cast** (§6). Not asked for, and
  needed by criterion 4: `ip.min`/`ip.max` are what the drawn bytes are computed *from*,
  so a range stored at 64-bit precision draws a different picture from ij1's for any file
  whose header range is not float32-exact. `float.tif`'s 0.5..60.25 happens to be exact,
  which is why the pixel comparison passes either way and the `cast` pane exists.
* **`find_min_and_max`'s NaN skip** rewiring `display_range`'s derived arm (§5). Also not
  asked for, and **no file in the tree reaches it** — so it is the one addition here whose
  justification is a future caller (a float `Z Project`, a division) rather than a
  specimen. Stated rather than folded in quietly.

And one limit worth naming rather than leaving implied. **The RGB raster has two
independent doors (§3); the float raster has one.** No effect-reference cell is the same
quantity as an 8-bit buffer over float pixels, so `canvas-pixels-float.tsv`'s 4096 bytes
rest on this probe alone. What *does* have a second door is the display range they are
computed from: `tiff-reference.tsv` records `float  imp range  0.5..60.25`, written inside
a **running Fiji** a ticket earlier and for an unrelated purpose, from the ImageJ info
header rather than from tag 50838 (`fi.displayRanges` is null). So the single-door part is
the arithmetic's output, not its input, and
`test_the_float_specimens_display_range_was_recorded_by_a_running_fiji_too` pins the half
that is corroborated.

## 10. What this does not decide

* **The palette.** `Format_Grayscale8` draws the index as the grey, which is right only
  while the `IndexColorModel` is the default ramp. It is not the ramp for a `COLOR_256`
  image, for `blobs.gif`'s inverting LUT, or for any channel of a composite —
  `Format_Indexed8` with `setColorTable` is the shape that fixes it. The gap predates #63
  and is wider than it (`composite-image.md`, `ij1/composite_image.py`), and it is now
  named on the line of code that decides it.
* **The composite blend.** `updateComposite` (`ImageProcessor.java:2732-2805`) is still
  unbuilt.
* **The status bar's `value=`.** `ImageCanvas` shows an RGB pixel as `r,g,b` and a
  calibrated one through `ImagePlus.getValueAsString`; `canvas.mouseMoveEvent` prints the
  raw sample, so a colour image reads `value=4283782485`. Wrong, visible, and a separate
  transcription — `getValueAsString` carries the calibration function with it.
* **Thresholding.** `FloatProcessor.createImage`'s threshold arm caps at 254 and then
  overwrites the in-range pixels with 255. `Image ▸ Adjust ▸ Threshold` is not built, so
  `to_display` takes the `thresholding=False` shape and says so.
* **The RGB half of `Z Project`**, which `z_projector.py` already refuses by name, and
  `Image ▸ Type ▸ RGB Color`.
* **The JPEG, PNG, GIF and BMP decoders**, which are their own ticket and were blocked by
  this one. Worth carrying forward: a JPEG and most PNGs decode to `COLOR_RGB`, so they
  are drawable the day they are decoded, and **GIF** lands on `COLOR_256` — which draws,
  but through the grey ramp until the palette gap above is closed.
