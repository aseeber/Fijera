# Two rows, one digest: `ij.plugin.Resizer`'s cells grade a crop twice and the interpolation not at all

`ij.plugin.Resizer` backs exactly two rows — `Image ▸ Crop` and
`Image ▸ Adjust ▸ Size...` ([#377](https://github.com/aseeber/PyFiji/issues/377)). Both run
as of that ticket, both are `specimen-dependent`, and no new mechanism name was declared.

**No Fiji was launched and no reference was built.** The ticket's *What it owes* asks for one
purpose-built reference, because the class holds a specimen-dependent row.
[#353](https://github.com/aseeber/PyFiji/issues/353) bought `Binner`'s the same way — by
reading, against a digest already in `command-effects.tsv` — and this ticket does too, with
one difference that has to be stated rather than left to be found: **there the committed
digest graded the whole computation, and here it grades one arm of five.** §2 is that
accounting, and §4 is what stands in for the rest.

`jjs` was not available to the session that built this (the bundled JRE is outside its
reach), so the alternative to reading was nothing at all rather than a measurement.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `Crop` | `crop` | specimen-dependent | `OK` on a and b | seven keys, one a stack digest |
| `Size...` | `(none)` | specimen-dependent | `OK` on a and b | the same seven keys |

`command-effects.tsv:213` (`Crop`) and `:160` (`Size...`), both `after` columns:

    Crop      a  img.w=16; img.h=16; img.px=47619af4; img.roi=none; img.ovl=0;
                 img.thr=none; img.win=1564,137,218,114
    Size...   a  img.w=16; img.h=16; img.px=47619af4; img.roi=none; img.ovl=1;2:4,4,8,8;
                 img.thr=none; img.win=1564,137,218,114

**The same output digest, on the same specimen, from two different rows** — and `7015b643`
for both on specimen b. That is not a coincidence and it is the shortest description of the
class:

* `Crop` sets `interpolationMethod = NONE` and resizes to the selection's own bounds
  (`Resizer.java:70-74`);
* `Size...`'s default click on a **stack** does the same thing, because `:81-84` forces the
  width and height fields back to `origWidth`/`origHeight` for any stack, and `origWidth` is
  the **selection's** width — `:43-45` reads `ip.getRoi()`, not the image;
* and `ImageProcessor.resize(w,h)` opens with
  `if (roiWidth==dstWidth && roiHeight==dstHeight) return crop();`

so both rows arrive at the same three lines of `crop()`. ADR 0014's precondition carries a
16x16 selection and both specimens are stacks, which is what makes the recorded arm of
`Size...` a crop.

The recorded macros agree: `recorded-macros.tsv:56-57` is
`run("Size...", "width=16 height=16 depth=17 constrain average interpolation=Bilinear")`
for a and `"width=16 height=16 depth=16 interpolation=Bilinear"` for b. Sixteen by sixteen,
on a 64x64 and a 96x64 image.

## 2. What the oracle reaches, and what it does not

`tools/command_survey.specimen_planes` builds both specimens from `command_effects.js`'s own
formula and `stack_digest` is the harness's own `stackDigest`, so the comparison is
arithmetic on this side against eight hex characters Fiji recorded on the other.
`tests/test_resizer.py::test_the_whole_cell_matches_fijis_own` is the shipped form: seven
keys, four cells, `cs.observable(keys) == recorded`. It agreed on the first run of all four.

Re-derive it with:

```bash
.venv/Scripts/python.exe -m pytest -q tests/test_resizer.py
```

What those four cells grade, in full:

| built for this ticket | reached by a recorded cell? |
| --- | --- |
| `ImageProcessor.resize(w,h)`'s crop shortcut (`:898-899`) | **yes**, by both rows |
| `StackProcessor.resize`'s slice loop | **yes**, 17 and 16 slices |
| `Overlay.crop(Rectangle)` / `Overlay.scale` | **yes**, one term each |
| `RoiScaler.scale`'s rectangle arm | **yes**, as `img.ovl`'s type |
| `Undo.saveOverlay` | called; the store has no reader (§7) |
| `ImagePlus.okToDeleteRoi` | **yes**, as a `return true` |
| the bilinear gather (`:930-948`) | no |
| the nearest-neighbour gather (`:946`) | no |
| `DownsizeTable` + `FloatProcessor.downsize` | no |
| `resize(w,h,useAveraging)`'s averaging arm | no |
| `zScale` / `resizeZ` / `zScaleHyperstack` | no — built anyway, §7.1 |

Five of the eleven are unreached, and the four rows' agreement says nothing about them. That
is the honest reading of *"bought by reading"* in this case, and §4 is the reading.

## 3. The one term the two rows differ on, and it is a class change

    Crop      img.ovl=1;0:4,4,8,8 > 0
    Size...   img.ovl=1;0:4,4,8,8 > 1;2:4,4,8,8

`ovlStr` is `size` then `type:x,y,w,h` per ROI (`command_effects.js:1237-1245`), so the
precondition's overlay is **one rectangle** (type 0) at `4,4,8,8` and:

* `Crop` takes `:168-173`, which crops the overlay to the selection's bounds. `4,4,8,8` does
  not intersect `32,32,16,16`, so `Overlay.crop` keeps nothing and installs an **empty**
  overlay — `0` in the cell, where an absent one would read `none`.
* `Size...` takes `:174-177`, which scales it by `newWidth/origWidth` — **1.0**, because
  `origWidth` is the selection's 16 — through `RoiScaler.scale`. Nothing moves, and the
  type changes from 0 to 2.

`RoiScaler.java:108-109` is why:

```java
if (type==Roi.RECTANGLE)
    type = Roi.POLYGON;
if (type==Roi.RECTANGLE && poly.npoints>4) // rounded rectangle
    type = Roi.FREEROI;
```

**Scaling a rectangle by 1.0 returns a polygon at the same bounds**, and the second `if` is
dead: `type` has already been reassigned, so its first conjunct is false for every input.
A rounded rectangle *does* produce more than four points, so the author's intent is legible
and the ordering defeats it. `tests/test_resizer.py::test_the_rounded_rectangle_line_is_
unreachable_and_stays_that_way` pins it, so that reordering the two lines — which is what a
reader who spotted the dead code would do — breaks a test rather than a row.

Two more things fall out of `Overlay.scale` (`Overlay.java:343-353`), neither of them in the
cell:

* **the position is put back by hand**, because `RoiScaler`'s `copyAttributes` does not copy
  one — and `setPosition(int)` zeroes the (c,z,t) triple, so an overlay ROI addressed by
  channel, slice and frame comes out of a resize addressed by *every* plane;
* **a hidden overlay is thrown away** (`:178-179`'s `else`), and so is nothing at all:
  `setOverlay(null)` is where the arm lands for an image with no overlay, which is the
  commonest input there is.

## 4. The arithmetic no cell reaches, graded statement by statement

### 4.1 `DownsizeTable`, worked on paper

For a 2:1 bilinear downsize (`srcSize=8, srcOrigin=0, srcLength=8, dstSize=4`),
`DownsizeTable.java:55-103` gives `scale=2`, `kernelSize=2`,
`srcIndex(d) = -0.5 + (d+0.5)*2`, and for the first destination pixel:

    src -1  ->  s=0 (edge repeat), w = kernel(0 - (-0.75)) = 0.25   slot 0
    src  0  ->  s=0,              w = kernel(0 - (-0.25)) = 0.75   slot 0 again
    src  1  ->  s=1,              w = kernel(0 -   0.25)  = 0.75   slot 2
    src  2  ->  s=2,              w = kernel(0 -   0.75)  = 0.25   slot 4
    sum = 2.0  ->  normalised 0.5, 0.375, 0.125

The out-of-bounds source is **replaced by the edge pixel** (`:76-78`) and lands in the same
slot, which is why the first weight is 0.5 rather than 0.375 — a downsized edge is a mean of
real samples and not of a zero. Applied to a `0..7` ramp:

    dst 0 = 0.625    dst 1 = 2.5    dst 2 = 4.5    dst 3 = 6.375

and the 8-bit answer is **`1 3 5 6`** where a box average gives `1 3 5 7`. `setPixels` adds
0.5 and truncates, so `6.375` lands on 6. One grey level, decided by a kernel nobody chose
from the dialog: *Average when downsizing* says nothing about which kernel, and the answer
is the **Interpolation** choice's.

### 4.2 `NONE` means two different things in one method

`kernel()`'s `NONE` arm returns a constant 1 (`DownsizeTable.java:120-121`), so an averaging
downsize by *None* is a **box filter**, while `resize(w,h)` with the same constant
subsamples by truncation. A 2x2 block of an `x + 8y` ramp averages to `16y + 2x + 4.5` and
subsamples to `16y + 2x`. A reader who took `NONE` for *nearest neighbour* everywhere would
have the averaging arm wrong by half a block.

### 4.3 The centre nudge is measured against the image, not the selection

    if (interpolationMethod!=NONE) {
        if (dstWidth!=width) dstCenterX+=xScale/4.0;

`width` is the **image's** and `xScale` is `dstWidth/roiWidth`, so the same selection resized
to the same size takes the nudge or does not depending on a dimension that is not in the
arithmetic. An 8-wide image whose 4-wide selection is resized to 8 skips it; a 16-wide image
whose 4-wide selection is resized to 8 takes it, and every sample moves a quarter of a
destination pixel — `20 25 30 …` becomes `18 23 28 …` on the same row of pixels.

`ColorProcessor` spells the same guard as `==BILINEAR` rather than `!=NONE`
(`ColorProcessor.java:996`); the two agree only because its bicubic arm has already
returned.

### 4.4 Four casts, no two alike

    ByteProcessor.java:1042    (byte)((int)(v+0.5)&255)    masked, never clamped
    ShortProcessor.java:958    (short)(v+0.5)              likewise
    FloatProcessor.java:944    (float)v
    ColorProcessor.java:969    +0.5 per channel, then `0xff000000 |` the packing

The two integer masks cannot bite for an interpolation of in-range samples, and are
transcribed as the casts rather than as the clamps a reader would add (the **bicubic** arms
of the same two files do clamp — `:1017-1019` and `:930-937`). The RGB one is the reachable
finding: **a bilinear resize forces the alpha byte opaque**, where the nearest-neighbour arm
copies the packed int whole and keeps it. `Binner`'s RGB arm leaves alpha at *zero* through
`createProcessor`, so three commands in this tree disagree about the same byte.

### 4.5 The display range travels, and it is not a rescan

`resize(w,h,useAveraging)`'s averaging arm goes through float, one channel at a time, and
ends in `ip2.setPixels(channel, fp2)` → `setMinAndMax(fp2.getMin(), fp2.getMax())`.
`FloatProcessor.createProcessor` copies `getMin()`/`getMax()` unconditionally, so every
intermediate carries the range `toFloat` fixed **from the source** — and the destination ends
up with it. A 16-bit image downsized with averaging keeps its old display range rather than
autoscaling to its own new extremes, by exactly the amount the averaging pulled them in.

Nothing in `resize` spells any of that: it is what `to_float`, `create_processor` and
`set_pixels` already do, and `test_an_averaging_downsize_takes_the_sources_display_range_and
_not_a_rescan` is the assertion.

### 4.6 A constant plane does not downsize to a constant, quite

`36.999996185302734` is what a 9x9 plane of 37 gives at one of sixteen output pixels under
the bilinear kernel. `DownsizeTable` normalises in `float` (`:98`'s
`(float)(weights[i]/sum)`) and `downsize1D` accumulates in `float`, so that pixel's weights
sum to one ulp under 1.0. A `float64` accumulator would have produced a *cleaner* number and
a different one from Fiji's on every downsized 32-bit image, which is the whole reason
`binner._accumulate` exists too.

## 5. Five statics, and both rows write them

`newWidth`, `newHeight`, `constrain`, `averageWhenDownsizing` and `interpolationMethod` are
`private static` (`:15-19`), so:

* the dialog opens on the last size **any** image was resized to, and `Crop` writes it
  (`:72-73`) — so cropping to 16x16 and then opening `Size...` on a fresh image offers 16x16
  rather than half of it;
* `Crop` restores `interpolationMethod` (`:69`, `:194`) and restores neither of the other
  two;
* `setAverageWhenDownsizing` (`:407-409`) assigns `this.averageWhenDownsizing` on a
  **static** field, which Java allows and warns about — so `Scaler`'s
  `new Resizer().setAverageWhenDownsizing(false)` (`Scaler.java:161-163`) leaves the
  `Size...` dialog's checkbox cleared for the rest of the session.

`tools/static_writers.py:295-306` already recorded two of the five as ij1 statics a menu row
writes, with the note that `crop`'s argument skips every read of them.

## 6. `Size...` is one arm of two, and `Crop` is not

`docs/wayfinder/macro-fork.tsv:160` files `Size...` as *one arm of two* at four fork points
(`checkbox@Resizer.run:98`, `:99`, `get-options@Resizer.run:130`,
`macro-running@Resizer.run:102`). The reference drove the macro arm and so does
`tests/test_resizer.py`.

**The widget arm refuses, under both measurers**, at
[#324](https://github.com/aseeber/PyFiji/issues/324)'s `GridBagLayout` column-growth pass:

    real measurer   a Checkbox spanning 2 columns needs 181.0px where they give 173.0px
    zero measurer   a Panel spanning 2 columns needs 43px where they give 42px

Two different widgets reach it — the *Average when downsizing* checkbox under ij1's own font
and the units `Panel` under a zero-width device — so the verdict is measurer-independent
where the *cell* that carries it is not. That is `Bin...`'s finding inverted: that dialog
laid out under the font and refused under the zero device. This is the **fourth** dialog to
reach that pass, after #302's, #308's and #353's single-image arm.

`Crop` builds no dialog at all, so it is the one row of the two that completes end to end
through the widget path — `test_crop_needs_no_dialog_and_so_runs_on_both_arms` drives it with
the measurer installed and no macro options, which is the state a click is in.

## 7. Not transcribed, and one divergence that is not a refusal

### 7.1 A refusal that was a false claim, and the tool that said so

The first draft of `ij1/resizer.py` refused `zScale` (`:214-248`) and both of its private
halves — `resizeZ` and `zScaleHyperstack` — naming the ij1 image constructor and four
methods around it as absences. **`tools/claim_audit.py` rejected the sentence**, on its
narrowest term: it reported one line of that docstring as a claim about
CompositeImage.copyLuts, which `ij1/composite_image.py` transcribes and no live refusal
table names.

Checking the other four the same way found the constructor itself at `ij.py:1076`,
`ImagePlus.set_dimensions` at `image_plus.py:951`, `stack_index` at `:1395` and the
CompositeImage constructor as `composite_image.wrap`. **Every one of the five was already
here**; the refusal was a sentence about the wrong tree, and it is now three transcribed
methods with tests.

It matters because the arm is *reachable*: `run("Size...", "depth=8")` reads the Depth field
off the macro options and `:198`'s `z2 != z1` is then true, so a refusal would have failed a
macro Fiji answers. **The dialog cannot reach it** — its Depth field defaults to the stack's
own count — which is exactly the shape a *"no measured cell reaches it"* argument gets
wrong, and the reason `claim_audit`'s finding was worth more than the reading behind it.

Three dead locals came out of the same reading: `inPlace` (`:219` and `:251`), `stackSize`
and `bitDepth` (`:221-222`) are computed and never used, so the `IN_PLACE` flag `run` packs
into the method argument at `:199` decides nothing anywhere. The one place a packed flag
*is* read is `SCALE_T` (`:252`), and `:260-261` overrides even that for a one-slice
hyperstack.

### 7.2 What does refuse

Four arms raise with the mechanism named, and none is on the route either recorded click
takes: the `ShapeRoi.and` intersection for a selection that leaves the image (`:48-64`),
`resizeLinearly` for a one-pixel-wide image, the **bicubic gather**, and two of
`RoiScaler.scale`'s subclass doors. The bicubic one is narrower than *"bicubic is not
transcribed"*: `image_processor.cubic` is here and `DownsizeTable` uses it, so a bicubic
averaging downsize in both directions runs and only the upsizing gather refuses.

### 7.3 Three that are silent rather than raised

Each says which arm the code takes instead:

* **`Scaler.record`** (`:211`) — its own first line is `if (!Recorder.scriptMode()) return;`
  and PyFiji has no macro recorder, so the row's last statement reaches nothing here. The
  same silence ij1 has with the Recorder closed.
* **`imp.draw()` (`:184`) and `imp.updateAndDraw()` (`:209`)**, both repaints.
  `updateAndDraw` re-points the cached processor at the current slice's array first, which
  ADR 0007 makes a no-op because the image's planes *are* the stack; the repaint belongs to
  `ui/`. The state either statement is about has already happened.
* **`textValueChanged`/`updateFields`/`itemStateChanged`** (`:367-405`) keep the width and
  height fields in the constrained ratio *while the user types*, through
  `GenericDialog.getNumericFields`/`getCheckboxes` and AWT listeners `generic_dialog` does
  not have. The arm taken instead is `:138-143`, which recomputes `newHeight` from
  `newWidth` after the dialog closes whatever the field said — so the ratio is enforced
  either way and what the absence costs is the live echo, not the answer.

And one **divergence** worth naming here rather than in a docstring, because it is a
difference in behaviour and not a missing arm:

> **`image_stack.set_stack` does not carry the new stack's display range where ij1's
> `setStack` does.** In ij1 the range lives on the processor, `ImageStack.getProcessor`
> applies the stack's `min`/`max` to the one it builds (`ImageStack.java:329-330`), and
> `setProcessor2` then makes that processor the image's. ADR 0007 keeps the range on the
> image, and `set_stack` leaves it alone. **Neither row's cell can see it**: on both
> specimens every path preserves the range unchanged, and `Crop` re-asserts it explicitly at
> `:207-208` for 16- and 32-bit. What would see it is an averaging downsize of a 16-bit
> image through a *different* caller — and there PyFiji's answer is the image's old range,
> which on this path is the same number. Recorded rather than fixed, because fixing it
> touches every caller of `set_stack` (`Binner`, `Thresholder`, `RGBStackMerge`,
> `Concatenator`) and none of their references asked for it.

One more, on the same seam and smaller: an **8-bit** averaging downsize ends in
`ByteProcessor.setMinAndMax(0, 255)`, which in ij1 *bakes* a near-identity ramp into the
colour model (`ByteProcessor.java:433-472`, where `index = (int)(256.0*i/255)` sends entry
254 to 255). PyFiji keeps the palette and the range apart and applies `byte_processor.ramp`
at draw time, so the drawn pixels agree and a palette digest would not. No measured cell
reaches it.
