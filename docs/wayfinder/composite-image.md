# `CompositeImage` — the divergence was in the files, and the work was in the window

[#52](https://github.com/aseeber/PyFiji/issues/52) opened with a measurement rather than a
build: four of `File ▸ Open Samples`' six composite rows left `img.lut` at the grayscale ramp
`256:f3a25aa9` and two moved it to `256:42d2067b`, and
[#51](https://github.com/aseeber/PyFiji/issues/51) recorded that as *"not yet explicable from
source"*. It offered one candidate — that `CompositeImage`'s constructor installs channel 1's
LUT when the stack is channels-only and leaves the processor alone when it carries a z or t
axis — flagged as unverified.

**The candidate is refuted, and nothing about the divergence is `CompositeImage`'s doing.**
It is a property of the six files, readable out of the cached bytes with no Fiji and no code.

## The measurement

| row | photometric | ColorMap tag | `LUTs` in IJMetadata | `mode=` | `img.lut` |
| --- | --- | --- | --- | --- | --- |
| `Confocal Series` | MINISBLACK | — | — | `composite` | absent → grey |
| `Mitosis (5D stack)` | MINISBLACK | — | — | `composite` | absent → grey |
| `Organ of Corti (4D stack)` | MINISBLACK | — | — | `composite` | absent → grey |
| `HeLa Cells (48-bit RGB)` | RGB | — | — | `composite` | absent → grey |
| `Fluorescent Cells` | **PALETTE** | **red ramp** | — | `composite` | **`256:42d2067b`** |
| `Neuron (5 channels)` | MINISBLACK | — | **5, first red** | **`color`** | **`256:42d2067b`** |

Two mechanisms, and they are independent:

1. **`Fluorescent Cells` is red before the wrap exists.** Its TIFF is `PHOTOMETRIC.PALETTE`
   with a ColorMap whose entries are `r = 0..255, g = b = 0`, and
   `FileOpener.createColorModel` (`FileOpener.java:509-514`) hands that palette to the
   reader. `CompositeImage` never touches it.
2. **`Neuron (5 channels)` is red because it is the only one saying `mode=color`.**
   `CompositeImage.updateImage` has exactly one line that puts a channel's LUT on the front
   processor:

   ```java
   if (mode!=COMPOSITE) {                              // :225
       if (newChannel) {
           LUT cm = lut[currentChannel];
           if (mode==COLOR) ip.setLut(cm);             // :227-228
   ```

   COMPOSITE never reaches the branch; GRAYSCALE reaches it and skips the `setLut`. So two
   of the three modes leave the reader's palette exactly where it was.

**§4 is refuted by *why*, not by *which* — and getting that right matters.** §4 predicts
exactly the same six answers this explanation does: it says the constructor installs channel
1's LUT for a channels-only stack, and the three grey rows all carry z or t, so it predicts
grey for them too. A first draft of this document claimed *"if COMPOSITE installed channel 1's
LUT then `Confocal Series` would be red too"*, which §4 never asserted. On the six rows the
two accounts are observationally identical; the refutation has to come from somewhere else.

It comes from two places, and both are checkable:

* **The gate in `updateImage` has no z or t term in it.** `if (mode!=COMPOSITE)` … `if
  (mode==COLOR)` is the whole condition — the stack's shape is not consulted, so a
  channels-only COMPOSITE stack with no file palette stays grey. That is constructible and
  `test_only_color_mode_puts_a_channels_lut_on_the_front_processor` constructs it: three
  channels, three planes, COMPOSITE, and the ramp survives. §4 predicts red.
* **`Fluorescent Cells` is red before the constructor runs at all.** Its palette is a
  ColorMap tag the reader installs, so attributing that row's colour to the wrap is wrong
  about the mechanism whatever the outcome.

So the two red rows being the two channels-only rows is a coincidence of these six files, and
§4 gets the right answer for the wrong reason on both of them.

And `256:42d2067b` cannot tell the mechanisms apart, which is worth knowing before trusting
a digest: it is the digest of a red ramp, and `Fluorescent Cells`' ColorMap,
`Neuron`'s first channel LUT and `createLutFromColor(Color.red)` all produce the same 768
bytes. Three different routes, one hash.

## What the ticket actually had to build

With the gate neutralised, **five of the six matched every key except `img.win`** before a
line of new code existed — ADR 0012's reader and #50's seam already carried both palettes.
The three that missed missed by 22 or 44 px of frame *height*.

That is `StackWindow.addScrollbars`: a hyperstack gets **one selector per non-degenerate
C/Z/T axis**, and both the harness and `ui/stack_window.py` assumed one band per stack.

| row | dims | selectors | band |
| --- | --- | --- | --- |
| `Mitosis (5D stack)` | 2,5,51 | **3** — c, z, t | 66 |
| `Confocal Series` | 2,25,1 | **2** — c, z | 44 |
| `Organ of Corti (4D stack)` | 4,15,1 | **2** — c, z | 44 |
| `Fluorescent Cells` | 3,1,1 | 1 — one `c` bar | 22 |
| `Neuron (5 channels)` | 5,1,1 | 1 — one `c` bar | 22 |

### The gate in front of it is `openAsHyperStack`, not the dimensions

```java
nSlices = stackSize;                                        // :54
hyperStack = imp.getOpenAsHyperStack();                     // :56
int nDimensions = 2+(dim[2]>1?1:0)+(dim[3]>1?1:0)+(dim[4]>1?1:0);
if (nDimensions<=3 && dim[2]!=nSlices) hyperStack = false;  // :59-60
if (hyperStack) { nChannels = dim[2]; nSlices = dim[3]; nFrames = dim[4]; }
```

`nChannels` and `nFrames` are fields initialised to **1** and assigned only inside that
block, while `nSlices` starts at the whole stack size. So with the flag shut the answer is
always one bar spanning every plane, whatever `getDimensions()` says — an image with
dimensions `(2, 25, 1)` opened without the flag gets one bar of 50, not two.

Two lines set the flag, and **only one of them survives the samples path**:

* `FileOpener.setCalibration`'s `hyperstack=` header line (`:479-481`), inside the product
  test — and **not on `ImagePlus(String)`'s copy list** (`ImagePlus.java:143-156`), so for
  every `File ▸ Open Samples` row it is gone by the time `URLOpener` looks.
* `CompositeImage`'s own `if (channels!=stackSize) setOpenAsHyperStack(true)` (`:96-97`),
  which is therefore the one that decides each row's band.

`Fluorescent Cells` shows why both are needed: its header has no `hyperstack=` line and its
channels equal its stack size, so neither fires — and the odd-looking `:85`
(`if (stackSize==dim[2] && imp.isComposite()) label = 'c'`) exists for exactly that shape,
correcting a letter the ternary above it would have made `'t'`.

**Three of the four assignments to `hyperStack` turn it off and only the first can change the
selector set.** `:66` catches a stack that is all z, which `:59-60` has always caught first;
`:67` catches a triple that does not multiply out, and by then the three locals have already
been assigned from it. Both are transcribed as citations, with the reason each is dead.

## Two palette stores, and the reference that insisted on them

`ImagePlus.luts[]` is `CompositeImage.lut[]` — what the channels are *blended* through.
`ImagePlus.color_model` is `ImageProcessor.cm` — what a single plane is *drawn* through, and
what `img.lut` measures.

A first draft made `luts[]` do both jobs, reasoning from ADR 0007 that the two collapse the
way ij1's three copies of the display *range* do. **ADR 0012's own `composite.tif` refuted
it** — `mode=composite`, and `tiff-reference.tsv` records both halves of the same image:

| key | value | what it is |
| --- | --- | --- |
| `fi.channelLuts[0] md5` | `e3f44161…` | the file's saved channel 1 LUT, green |
| `imp ch1 lut md5` | `e3f44161…` | `getChannelLut(1)` — the same |
| `fi.lutSize` | `0` | no ColorMap, so the processor got the grey ramp |
| `imp isInvertedLut` | `false` | `getProcessor().isInvertedLut()` — the ramp's answer |

The range collapses because ij1's three copies serve one semantic. The palettes do not, and
the specimen that says so was commissioned two tickets earlier for an unrelated reason.

Two reads moved with the split, both to `color_model`: `lutStr`'s digest, and
`ZProjector.java:150`'s inverting-LUT check, which is `imp.getProcessor().isInvertedLut()`
and had been reading channel 1's.

## The RGB48 read, and the label fork inside it

`FileOpener.java:116-137` turns three interleaved 16-bit samples per pixel into a
three-channel stack labelled `Red`/`Green`/`Blue` with `setDimensions(3, 1, 1)`. `img.px` for
`HeLa Cells (48-bit RGB)` — `7c7d4c79` — is what says the de-interleave is right rather than
merely plausible; the dimensions are asserted separately, because stacking the same three
planes as *slices* gives the identical digest.

**The labels are a real fork and hela-cells sits on it.** The arm lives in `FileOpener.open`,
which never enters `openStack` — so `:285-288`'s `fi.sliceLabels` are not applied, and
hela-cells carries exactly **one** label, `"Red"`. Taking the other path would have produced
`|Red|null|null` where Fiji records `|Red|Green|Blue`. The single label goes to the
`Slice_Label` *prop* instead (`:167-168`), which `img.prop` cannot see because
`getProperties()` returns ij1's other map.

Three arms of that method are unreachable here and are transcribed as citations with the
reason: the `planar` guards, because `_file_type` never returns `RGB48_PLANAR`; the fourth
`Gray` channel and its `resetDisplayRanges` companion, because the only tag route to `RGB48`
is `TiffDecoder.java:456-459`'s `spp 3` and the `spp 4` branch beside it (ij1's own comment:
`//assume cmyk`) is not transcribed.

## Three wrap sites, three different gates

| site | gate | default mode |
| --- | --- | --- |
| `URLOpener.java:42-43` | `fi.fileType==RGB48` — **ignores the channel count** | `IJ.COMPOSITE`, hard-coded; the description is not consulted |
| `URLOpener.java:44-50` | `nChannels>1` **and** a `mode=` in the description | `IJ.COLOR` |
| `Opener.makeComposite` (`:1101-1115`) | `nChannels>1` and (`openAsHyperStack` or a `mode=`) and not already composite and not packed RGB | `IJ.COLOR` |
| `FileOpener.java:138-142` | none — the RGB48 arm wraps unconditionally | **`IJ.COMPOSITE`** |

The two defaults disagreeing is reachable rather than theoretical: `FileOpener` honours
`mode=color` on a 48-bit RGB TIFF, `ImagePlus(String)`'s copy drops the wrap, and
`URLOpener`'s first arm re-wraps it as COMPOSITE.

`opener.set_calibration` used to stand in for the third of these with `imp.composite = True`
for any multi-channel image — which is neither of ij1's rules, and a mutation reducing the
real gate back to that survived the suite until a test for the other three conjuncts existed.

## What is still not built

**The blend.** `updateComposite` (`ImageProcessor.java:2732-2805`) combines the channels'
8-bit indices through their LUTs into one RGB raster, and PyFiji has no renderer for it.
That is wider than this ticket and predates it: no palette is drawn today, so
`blobs.gif`'s inverting LUT would be wrong too. #52 is the first ticket to put colour
images on screen, so it is the first place the gap is visible rather than latent.

> **[#63](https://github.com/aseeber/PyFiji/issues/63) narrowed this and did not close
> it.** `ui/canvas.py` used to build every `QImage` as `Format_Grayscale8`; it now picks
> the format from ij1's own colour model, so a `DirectColorModel` image draws as
> `Format_RGB32` and a real RGB image reaches the screen. The `IndexColorModel` row is
> still `Format_Grayscale8` — the index drawn as the grey, which is right only for the
> default ramp. So what remains is **exactly the palette**, on one line
> (`ui.canvas.QIMAGE_FORMAT`), and `Format_Indexed8` with `setColorTable` is the shape
> that closes it. See [`canvas-pixels.md`](canvas-pixels.md) §7 and §9.

**`HeLa Cells (48-bit RGB)` still does not open.** Its overlay holds a `TextRoi`, which #54
decided refuses the whole open rather than opening without it, so the row waits on
[#60](https://github.com/aseeber/PyFiji/issues/60)'s AWT font metrics. #52's own criterion
predicted `File ▸ Open Samples` going from 11 rows open to 17; it went to **16**, with 20
refusing rather than 19, and that row is the difference.

**Two of #52's criteria are therefore partial rather than met, and it is worth saying which.**

* *"`HeLa Cells (48-bit RGB)` is asserted on every key except `img.ovl`"* — its cell has 23
  keys and **9** are asserted, at the reader seam. The other 14 need the row to open. #52's
  body also says *"only `img.lut` and `img.ovl` wait"*, and `img.lut` was never in that cell
  at all: the row ends on the grayscale ramp, so the reference omits the key.
  `test_every_key_of_helas_cell_is_asserted_or_named` is the total version — every key is
  either compared or on a list with a reason, so the gap has a shape rather than a sample.
* *"`refuse_composite`'s first arm … gets a test against a real row"* — the arm is live and a
  real *file* reaches it (`hela-cells.tif`, through `FileOpener`'s wrap inside `_open_tiff`,
  asserted end to end on a constructed RGB48 TIFF as well), but no `File ▸ Open Samples`
  **row** does, because the read raises on the overlay before `URLOpener` is reached. hela is
  the only RGB48 row, so that criterion cannot be met until #60 lands.

## One defect found on the way

`read_header` exploded a single slice label into one label per character: tifffile unwraps a
one-element `Labels` list to a bare string, and `tuple("Red")` is `('R', 'e', 'd')`. No
earlier specimen had exactly one label with more than one slice, so `apply_slice_labels` had
never been handed the shape. hela-cells is that file.
