# 97 of smFRETanalyzer's 159 ij1 calls go where no menu row can answer

Findings from [Every ij1 call smFRETanalyzer makes, against the command inventory row by
row](https://github.com/aseeber/PyFiji/issues/78), on
[map #77](https://github.com/aseeber/PyFiji/issues/77).

**159 call sites, 44 distinct APIs**, enumerated from the four Java files of
[TJHaLab/smFRETanalyzer](https://github.com/TJHaLab/smFRETanalyzer) at `1.0.0-SNAPSHOT`
with comments and commented-out code stripped, then looked up in
`docs/wayfinder/command-inventory.tsv` (1065 leaves) and checked against `ij` 1.54p's own
source.

| bucket | APIs | call sites | what it means |
| --- | --- | --- | --- |
| **built** | 2 | 3 | PyFiji runs it today |
| **planned** | 12 | 49 | an inventory row exists — 11 distinct rows, one issue each |
| **mechanism** | 26 | 97 | an `ij.*` class **no row names**, so the rule has no answer |
| **no row** | 4 | 10 | nothing in ij1 — `scipy` / `h5py` / stdlib, or refused |

The map's rule — *look the operation up in the inventory; if it is a row PyFiji plans to
build, file an issue; if there is no row at all, `scipy`* — is a clean rule with two
buckets, and **61% of this plugin's ij1 traffic lands between them.** That is the finding
this ticket exists to deliver, and it is the reason the third column above is not a
rounding error.

## The rule works, and it works on the smaller half

Eleven distinct rows, verified pair by pair against 1.54p — the row's `klass` on the left,
the method the plugin actually calls on the right. The ticket warned that these are not the
same thing; on nine of the eleven they meet, and on two they do not.

| plugin's call | sites | row | row's class | do they meet? |
| --- | --- | --- | --- | --- |
| `MaximumFinder.getMaxima(ip, tol, true)` | 1 | `Process ▸ Find Maxima...` | `ij.plugin.filter.MaximumFinder` | yes — public overload, `MaximumFinder.java:263` |
| `ImageCalculator.run(a, b, opts)` | 5 | `Process ▸ Image Calculator...` | `ij.plugin.ImageCalculator` | yes — the static at `:95`, which the row's `run(String)` at `:31` also feeds |
| `ip.blurGaussian(sigma)` | 7 | `Process ▸ Filters ▸ Gaussian Blur...` | `ij.plugin.filter.GaussianBlur` | **yes, exactly** — see below |
| `Filters3D.filter(stack, MEAN, 1, 1, n)` | 1 | `Process ▸ Filters ▸ Mean 3D...` | `ij.plugin.Filters3D` arg `mean` | yes — same static, `Filters3D.java:75`, `MEAN=10` at `:16` |
| `FileSaver.saveAsTiff(path)` | 12 | `File ▸ Save As ▸ Tiff...` | `ij.plugin.filter.Writer` arg `tiff` | yes, through a dialog — see below |
| `RGBStackMerge.mergeChannels(imps, false)` | 1 | `Image ▸ Color ▸ Merge Channels...` | `ij.plugin.RGBStackMerge` | yes — the static at `:28` |
| `new Concatenator().concatenate(a, b, false)` | 1 | `Image ▸ Stacks ▸ Tools  ▸ Concatenate...` | `ij.plugin.Concatenator` | yes — the two-image overload at `:136` |
| `new ImageConverter(imp).convertToGray32()` | 4 | `Image ▸ Type ▸ 32-bit` | `ij.plugin.Converter` arg `32-bit` | **built** ([#92](https://github.com/aseeber/PyFiji/issues/92)) — and it was not the cheap row this column called it |
| `IJ.createImage(t, "16-bit black", w, h, 1)` | 3 | `File ▸ New ▸ Image...` | `ij.plugin.Commands` arg `new` | **no** — see below |
| `imp.duplicate()` | 11 | `Image ▸ Duplicate...` | `ij.plugin.Duplicator` | **built** ([#94](https://github.com/aseeber/PyFiji/issues/94)) — `ImagePlus.java:2521` is `(new Duplicator()).run(this)`, so it never crops |
| `imp.crop()` | 2 | `Image ▸ Duplicate...` | `ij.plugin.Duplicator` | **built** ([#94](https://github.com/aseeber/PyFiji/issues/94)) — and **not the obvious row**, see below |
| `ip.multiply(1.0/255.0)` | 1 | `Process ▸ Math ▸ Multiply...` | `ij.plugin.filter.ImageMath` arg `mul` | yes — `ImageMath.java:62` is `ip.multiply(mulValue)` |

### Gaussian Blur is the pair that most changes the map

`ImageProcessor.blurGaussian(double)` (`:2883`) is `resetRoi()`, then
`GaussianBlur.blurGaussian(this, sigma)` (`:164`), which computes

```java
double accuracy = (ip instanceof ByteProcessor||ip instanceof ColorProcessor)?0.002:0.0002;
```

and calls the four-argument `blurGaussian(ip, sigmaX, sigmaY, accuracy)` at `:176`. The
menu row's `run(ImageProcessor ip)` at `:132` computes **that same expression, character
for character**, and calls the same four-argument method.

So the row PyFiji plans to build *is* the implementation of all seven of the plugin's blur
calls. The port should not reach for `scipy.ndimage.gaussian_filter` here — there is a row,
and the row's arithmetic is the plugin's arithmetic. This retires most of the worry
[#83](https://github.com/aseeber/PyFiji/issues/83) carries about a port whose numbers are
"neither Fiji's nor evidenced": for the blur they can be Fiji's.

### `Save As ▸ Tiff...` reaches the plugin's method through a dialog, and through a second method

`Writer.java:22` is `new FileSaver(imp).saveAsTiff()` — the **no-argument** arm, which pops
a `SaveDialog` (`FileSaver.java:86-87`) and then calls either `saveAsTiff(path)` (`:98`) or
**`saveAsTiffStack(path)`** (`:181`) depending on `fi.nImages>1`. The plugin calls the path
arm directly, 12 times, and several of those images are stacks (the two background
estimates, the concatenated masks), so the row's build must cover both methods and the port
needs the path arm without the dialog. Building the row gives the port what it needs plus a
dialog it must bypass — not the other way round.

### `File ▸ New ▸ Image...` is not `IJ.createImage`'s row

The map's Notes said it was. `Commands.java:18-22` is:

```java
if (cmd.equals("new")) {
    if (IJ.altKeyDown()) IJ.runPlugIn("ij.plugin.HyperStackMaker", "");
    else new NewImage();
}
```

— the `NewImage` **constructor**, which is a dialog. `IJ.createImage(title, type, w, h,
depth)` (`IJ.java:2297-2322`) is a separate static that parses the type string into a
`bitDepth`, ORs in `NewImage.FILL_BLACK` and `CHECK_AVAILABLE_MEMORY`, and calls
`NewImage.createImage(...)`.

Both doors open onto **`ij.gui.NewImage`**, and `NewImage` appears in the inventory as
nobody's `klass`. So the row and the call share a mechanism rather than a class: building
`File ▸ New ▸ Image...` will produce `NewImage`, and the plugin's three
`IJ.createImage(..., "16-bit black", ...)` calls then need `IJ.createImage`'s option
mapping on top of it. Small, but it is one more thing than the map implied.

> **Built by [#93](https://github.com/aseeber/PyFiji/issues/93), and the option mapping was
> not the small part.** Findings in [`new-image.md`](new-image.md): the two doors disagree
> about the **default fill** (a bare `"8-bit"` is white and a bare `"16-bit"` is black), the
> menu row can reach neither `CHECK_AVAILABLE_MEMORY` nor `SIGNED_INT` because `openImage`
> passes a choice index as the whole options word, and two of the five creators throw
> `NullPointerException` on a memory refusal where the other three return null. The three
> call sites get zeros at a display range of 0..65535, and `slices=1` skips the arm that
> throws.

### `imp.crop()`'s row is `Duplicate...`, not `Crop`

`ImagePlus.crop()` (`:2549`) is `(new Duplicator()).crop(this)`. `Image ▸ Crop`'s class is
`ij.plugin.Resizer` arg `crop`, and `Resizer` takes its own path: it reads the ROI bounds,
sets `interpolationMethod = ImageProcessor.NONE` and resizes (`Resizer.java:70-74`). It
never calls `ImagePlus.crop`.

So the obvious row is the wrong row, and the right row is one already on the list for
`duplicate()`. This is the hazard the ticket named, and it happens to cost nothing here —
but a session that had looked up "crop" and filed `Image ▸ Crop` would have filed a row
that does not deliver the call.

**And the two wrappers are not two spellings of one call**
([#94](https://github.com/aseeber/PyFiji/issues/94)). `duplicate()` is `run(imp)` bracketed by
a `deleteRoi`/`setRoi` pair, so it **never crops**; `crop()` is `crop(imp)` with no bracket, so
it **always** does. Both differences live in `ImagePlus`, not in `Duplicator` — and the class
they call has **four** public doors that answer three different things about a selection
outside the image. Findings in [`duplicate.md`](duplicate.md).

## The mechanisms are the majority, and the rule is silent about them

Twenty-six APIs across **97 call sites** belong to `ij.*` classes that back no menu row at
all — so *"if there is no row, use scipy"* fires on them, and for most of them that is the
wrong answer, because they have ij1 semantics a Python library will not reproduce by
accident.

| mechanism | the plugin's use | sites | PyFiji today |
| --- | --- | --- | --- |
| **`ImageProcessor`** — `putPixel`, `getValue`, `setColor`, `setLineWidth`, `fillRect`, `fillOval`, `threshold`, `convertToShort` | draws the masks, reads the traces | 21 | **nothing.** `short_processor.py` / `float_processor.py` / `byte_processor.py` are display helpers (`to_display`, `find_min_and_max`) — there is no object whose pixels you can write |
| **`ImagePlus`** pixel surface — `getPixel`, `getProcessor`, `getStack`, `setRoi`, `updateAndDraw`, `setOverlay` | everything | 52 | `ImagePlus` exists, none of these do; it is planes and numpy arrays |
| **`ImageStack`** — construction, `addSlice`, `size` | assembles the two background stacks | 16 | no `image_stack.py` |
| **`ResultsTable`** — `open2`, `getCounter`, `getValue`, `incrementCounter`, `addValue`, `saveAs` | the spots CSV, written by stage 2 and read by stage 3 | 7 | nothing. **0 rows** carry `ResultsTable` as `klass`, confirming the map's call that it is a mechanism |
| **`Overlay`** + `Roi(x, y, w, h, cornerDiameter)` + `setStrokeColor` | draws the green spot circles | 4 | `ij1/roi.py`'s `Roi` is a read-only dataclass with `stroke_color`, decoded from TIFFs by [#60](https://github.com/aseeber/PyFiji/issues/60). No `Overlay` container, no rounded-rect constructor, nothing that builds a `Roi` from code |
| **`IJ.handleException`** | every `catch` in all three classes | 9 | executer has ADR 0009's error handler; no `handle_exception` |
| **`IJ.getDirectory("temp")`** | the TurboReg scratch files | 2 | **a named refusal on a built function** — `ij.py:117` lists it as *"the java.io.tmpdir system property"* and raises `NotTranscribed`. The cheapest unblock on this page |

> **The `PyFiji today` column is dated, and [#96](https://github.com/aseeber/PyFiji/issues/96)
> re-measured it.** Three cells expired while this ticket's own successor sat blocked on #79.
> `image_processor.py` now holds a **frozen** `Plane`, with `threshold(int)`, `multiply` and
> `convertToShort` built (#95); `image_stack.py` holds `Stack` with `add_slice`/`size` (#88,
> #91); and `overlay.py` exists — which *confirms* the row rather than contradicting it, since
> an overlay is a plain list of `Roi` by ADR 0007 §6. `ResultsTable`, `handle_exception` and
> the `"temp"` refusal are unchanged. The `cornerDiameter` cell is corrected in §3 below.
> Findings in [`plugin-mechanisms.md`](plugin-mechanisms.md).
>
> **And the `ImageProcessor` row expired a second time, at
> [#132](https://github.com/aseeber/PyFiji/issues/132).** `setColor`, `fillRect` and
> `fillOval` are built — `image_processor.fill_color`, `fill_rect` and `fill_oval`, the last
> composing `oval_mask`, `wand` and `polygon_filler` exactly as ij1 does. So of the eight
> methods that cell names, six are now here and the two left are `putPixel` and `getValue`,
> which stage 3 reads the traces with (the `ImageProcessor` row above is where the eight are
> named; the §3 this line used to point into has never been a numbered section of this
> document). `setLineWidth`
> is **not** built and will not be: `:1210-1213` clamps the width up to 1 and only `lineTo`
> and `drawDot` read it, so the plugin's `setLineWidth(0)` before each fill does nothing at
> all.
>
> **The `ImagePlus` pixel-surface row is confirmed rather than expired, at
> [#133](https://github.com/aseeber/PyFiji/issues/133).** The port reaches `getPixel` at four
> call sites — the two `spotFilterWithMask`s, the SNR loop and the prominence ring — and each
> is a bounds-checked numpy read of the plane it already has, which is what #96's *"the 52
> accessor sites get numpy"* decided. One line of it is arithmetic rather than plumbing:
> `ImageProcessor.getPixel` returns **0** off the image, and the prominence ring at radius 4
> walks off deliberately, where `Math.max(1, 0)` then makes the ratio the spot's own height. A
> port that clamped the coordinate would compare a spot against its neighbour instead. What
> *does* need PyFiji is what the accessor sits on: the same ticket found the overlap mask's
> display range — set by `threshold` and left stale by `multiply` — writing two bytes of
> `_spotf_masks.tif` (see [`image-math.md`](image-math.md) §5).

Three of these carry real fidelity risk and the rest are structural:

- **`fillOval` decides which spots survive.** `createSpotsNeighborhoodMask` fills
  `fillOval(x-r, y-r, 2r+1, 2r+1)` per spot and then a spot is kept or dropped on a single
  pixel's value. ij1's oval rasterisation and `skimage.draw.disk` will not agree at the
  boundary, and every disagreement is a spot that appears or vanishes. This one needs ij1's
  own algorithm, not a substitute.

  > **The risk is real and this paragraph names the wrong cause**
  > ([#96](https://github.com/aseeber/PyFiji/issues/96), which swept it). `fillOval` is
  > `OvalRoi.getMask()` painted, and that mask **is** the predicate `skimage` implements —
  > byte-identical across all **153 boxes** measured, square and oblong. There is no ij1
  > algorithm to transcribe. What disagrees is the **centre**: ij1's is `(w−1)/2`, half a
  > pixel left of the box's geometric middle, which is the reading ADR 0007 §6's
  > top-left-corner rule invites. Take the wrong one and **all 21** square diameters are
  > wrong, by 1 to 29 pixels — 9 on this call's own r=3 spot, times #79's 199 spots, and
  > silently. So the last sentence inverts: it needs ij1's own *convention*, and a
  > substitute algorithm is fine. `oval-mask.tsv` and `tests/test_oval_mask_reference.py`
  > pin it; findings in [`plugin-mechanisms.md`](plugin-mechanisms.md) §2.
- **`getValue` is not `getPixel`, and the plugin's author hit it.**
  `smFRETAnalyzer.measureTimeTraces` reads `getValue(x, y)` with the `getPixel(x,y)[0]`
  version left commented out two lines below — on a `FloatProcessor` (the traces are read
  after `convertToGray32`) `getPixel` returns the float's *bits* and `getValue` returns the
  float. Any port that picks the wrong one is wrong by a factor of ~10^38, silently.
- **`ip.threshold(190)` has no row and can never have one.** The one-argument
  `ImageProcessor.threshold(int)` is abstract at `:2285`, implemented by `ByteProcessor`
  (`:1187`) and `ShortProcessor` (`:1202`), and **`{}` — an empty body — on
  `FloatProcessor` (`:1105`) and `ColorProcessor` (`:1416`)**. Across all of 1.54p there is
  exactly **one** `.threshold(` call site, `Binary.java:172`, and it uses the *two*-argument
  form. So no Fiji menu command reaches this method at all: it is plugin-only API, and no
  inventory row will ever answer for it. `ShortProcessor`'s arm sets pixels to `0` or
  `(short)255`, which is why the `multiply(1.0/255.0)` on the next line yields exactly 1 and
  the masks compare cleanly against `0` and `1`.

  It also means the plugin is one image type away from a silent no-op. Had
  `overlapSumImage` come back 32-bit rather than 16-bit, `threshold(190)` would have done
  **nothing** and every mask would be uniform. It comes back 16-bit because
  `transformImagePlus` ends in `imp.convertToShort(false)` — which is what the
  `createOverlapMask` comment is groping at when it says 16-bit images "don't get
  auto-scaled when converted back from float32, but 8 bit images do, why IDK".

  > **Corrected by [#95](https://github.com/aseeber/PyFiji/issues/95), which built the pair
  > and measured it.** The paragraph above attributes the working mask to *`ShortProcessor`'s*
  > arm, as though 16-bit were what made it come out right. An **8-bit** image gives 0 and 1
  > as well: `round(0/255)` is 0, `round(255/255)` is 1, and `multiply`'s 256-entry LUT has no
  > opinion about which type produced the 255. The load-bearing fact is `threshold`'s **255**
  > rather than `65535`; the pixel type matters only in that two of the four types do not
  > threshold at all. The hazard in the second paragraph is unchanged and is now asserted —
  > [`image-math.md`](image-math.md) §3 has the four types side by side.

`ImageStack`, `ResultsTable` and `Overlay` carry no arithmetic risk, but `ResultsTable`'s
CSV *format* is a contract: stage 2 writes it with `saveAs` and stage 3 reads it back with
`open2`, and the reference run in
[#79](https://github.com/aseeber/PyFiji/issues/79) will produce ij1's version of that file.
If the port is asserted against that file, the format is part of the assertion.

> **Right, and #79's file makes the format concrete**
> ([#96](https://github.com/aseeber/PyFiji/issues/96)). `hel1_spotf_spots.csv` is 4144 bytes,
> **CRLF**, header `x,y,snr,prominence` with **no row-number column**, `x`/`y` written bare on
> all 199 rows and `snr`/`prominence` at exactly 3 decimal places with trailing zeros kept.
> That is `d2s`'s auto rule — integral values print through `d2s(n, 0)` — so a port reaching
> for `f"{v:.3f}"` writes `35.000` and loses the file at row 1, column 1.
>
> **Built as [`results_table.py`](../../src/pyfiji/ij1/results_table.py)**
> ([#122](https://github.com/aseeber/PyFiji/issues/122)), and the file round-trips byte for
> byte through it. The paragraph above is right except in one word: the rule is per
> **column**, not per value, so `prominence` row 24 holds exactly 2.0 and is written
> `2.000`. Findings in [`results-table.md`](results-table.md); the six call sites this row
> names are all built and `getCounter` is `get_counter`.
>
> **And `Overlay` does carry a byte risk after all**, which this line missed because the
> plugin's call sites do not show it: `FileSaver` serialises the overlay into
> `_spotf_qc_image.tif` through `ij.io.RoiEncoder`, which PyFiji **refuses by name**. The 199
> blobs decoded out of #79's file are stored type **1, rectangle**, with
> `roundedRectArcSize` **0** — so `cornerDiameter` is passed as zero, there is no rounded
> rectangle and no `OvalRoi` in the overlay at all, and the mechanism table's
> *"no rounded-rect constructor"* names something nothing needs.
>
> > **Built, and the last two sentences are wrong**
> > ([#123](https://github.com/aseeber/PyFiji/issues/123),
> > [#134](https://github.com/aseeber/PyFiji/issues/134)). `RoiEncoder` is
> > `ij1/roi_encoder.py` and nothing refuses. `roundedRectArcSize` is **8**:
> > `getSpotOverlay` calls `ij/gui/Roi.<init>(DDDDI)` with `(int)(2*size)` as its fifth
> > argument, read off the class file's constant pool. So there **is** a rounded rectangle
> > — every one of the 199 — and the mechanism table's *"no rounded-rect constructor"* named
> > something that was needed after all. `Roi.corner_diameter` and `roi.of_doubles` are it.
> > What held: stored type 1, the 8×8 bounds, the colours, and that no `OvalRoi` is in the
> > overlay. See [`roi-encoder.md`](roi-encoder.md) §2.

## Four things with no row, and no ij1 either

| what | the plugin's use | answer |
| --- | --- | --- |
| **TurboReg** — `IJ.runPlugIn("TurboReg_", …)` ×2 plus reflection | every affine fit and warp | **0 of 1065 rows**. Answered: the warp is `scipy.ndimage`, exactly; the fit is an intensity registration and not `skimage.transform`. [#84](https://github.com/aseeber/PyFiji/issues/84), [`affine-fit.md`](affine-fit.md) |
| **HDF5** — `HDF5Factory.configure(...).writer()` | the `.h5` output | `h5py` — **the substitution the bar cannot price.** A container's bytes are its writer's, so this row is judged on its seven datasets rather than on a digest. [#137](https://github.com/aseeber/PyFiji/issues/137), [`hdf5-writer.tsv`](hdf5-writer.tsv), [`the-bar.md`](the-bar.md) §3 |
| **`LittleEndianDataOutputStream`** (Guava) | the `.traces` output | `struct` |
| **Jackson `ObjectMapper`** | `_mapping.json` and `_spotf_finding.json`, read and written | `json` |

SciJava's `LogService`, `UIService`, `@Parameter` and the declared-and-never-used
`OpService` are not ij1 and not the port's business either — they are the host contract,
[#81](https://github.com/aseeber/PyFiji/issues/81) and
[#82](https://github.com/aseeber/PyFiji/issues/82).

## Two facts the later tickets should take from here rather than re-measure

**The third command's `headless = true` is not true of its own code.** All three classes
declare `private final boolean isHeadless = GraphicsEnvironment.isHeadless()`.
`smFRETChannelMapper` guards its two `ui.show` calls with it (`:337`) and
`smFRETSpotFinder` guards its one (`:598`). **`smFRETAnalyzer` never reads the field** — its
two `ui.show` calls at `:291-292` are unguarded. So of the five `ui.show` sites, three are
guarded and two are not, in the class that also declares `headless = true`. The map's
headless fog should not assume the plugin is consistent about it.

**The parameter counts, since a draft of these tickets got them wrong twice.** 25
`@Parameter` fields: 5 + 15 + 5. Seven are injected services (`LogService` ×3, `UIService`
×3, `OpService` ×1), leaving **18 user parameters** — 3, 13 and 2 — of which **4 are
`File`**. Twelve `saveAsTiff` call sites write 12 of the 15 files a full run produces, and
**seven** of those files exist only because `diagnostic_mode = true` is hard-coded in all
three classes.

## What was filed

Eleven issues, not twelve, because `duplicate()` and `crop()` share `Image ▸ Duplicate...`.
Each is labelled `ready-for-agent` and carries the pair check for its own row. They are
ordinary PyFiji row tickets: they belong to whichever milestone takes them, and the port
waits on them or does not, which is
[#83](https://github.com/aseeber/PyFiji/issues/83)'s decision rather than this ticket's.

| row | sites | issue |
| --- | --- | --- |
| `File ▸ Save As ▸ Tiff...` | 12 | [#89](https://github.com/aseeber/PyFiji/issues/89) **— built** |
| `Image ▸ Duplicate...` | 13 | [#94](https://github.com/aseeber/PyFiji/issues/94) **— built** |
| `Process ▸ Filters ▸ Gaussian Blur...` | 7 | [#87](https://github.com/aseeber/PyFiji/issues/87) **— built** |
| `Process ▸ Image Calculator...` | 5 | [#86](https://github.com/aseeber/PyFiji/issues/86) **— built** |
| `Image ▸ Type ▸ 32-bit` | 4 | [#92](https://github.com/aseeber/PyFiji/issues/92) **— built** |
| `File ▸ New ▸ Image...` | 3 | [#93](https://github.com/aseeber/PyFiji/issues/93) **— built** |
| `Process ▸ Find Maxima...` | 1 | [#85](https://github.com/aseeber/PyFiji/issues/85) |
| `Process ▸ Filters ▸ Mean 3D...` | 1 | [#88](https://github.com/aseeber/PyFiji/issues/88) **— built** |
| `Image ▸ Color ▸ Merge Channels...` | 1 | [#90](https://github.com/aseeber/PyFiji/issues/90) **— built** |
| `Image ▸ Stacks ▸ Tools  ▸ Concatenate...` | 1 | [#91](https://github.com/aseeber/PyFiji/issues/91) **— built** |
| `Process ▸ Math ▸ Multiply...` | 1 | [#95](https://github.com/aseeber/PyFiji/issues/95) |

> **Two of the eleven have landed.**
> [#85](https://github.com/aseeber/PyFiji/issues/85) built `MaximumFinder`'s maxima half —
> the plugin's own overload, which is what the pair check above rests on — and left the
> row refusing for want of a `PlugInFilterRunner`.
> [#86](https://github.com/aseeber/PyFiji/issues/86) built `Process ▸ Image Calculator...`
> whole, row and static both: 1040 measured cells, all five option strings the plugin uses,
> and the in-place arm the `"add"` call in the per-spot loop needs. Findings in
> `docs/wayfinder/image-calculator.md`. The port's decision is still
> [#83](https://github.com/aseeber/PyFiji/issues/83)'s.

**Three of the eleven, and the third is the largest.**
[#89](https://github.com/aseeber/PyFiji/issues/89) built `FileSaver.saveAsTiff(path)` and
`saveAsTiffStack(path)` — **both** arms this page said the row's build must cover — against
80 reference rows carrying every byte of every file. So the twelve call sites that write 12
of the 15 files a full run produces have their method, and **PyFiji can write a file**,
which it could not before. The *row* still refuses: `Writer` is a `PlugInFilter`, so a click
waited on `PlugInFilterRunner` and, behind it, on `ij.io.SaveDialog` — which is this page's
own reading, *"the port needs the path arm without the dialog"*, landing exactly as
predicted. [#106](https://github.com/aseeber/PyFiji/issues/106) has since built the runner,
so what is behind it is all that is left; `executer.MECHANISM_GAPS` is the live answer. Findings in `docs/wayfinder/tiff-writer.md`; the biggest of them is that the
byte order is a **preference** whose loaded default is big-endian, so a port that assumed
little-endian would have written 12 files nothing agreed with.

**Four of the eleven, and the fourth is the tightest pair on the page.**
[#87](https://github.com/aseeber/PyFiji/issues/87) built `GaussianBlur`, and the `door`
group of its 546-row reference turns *"yes, exactly"* above from a source read into an
assertion: `ip.blurGaussian(sigma)`, the two- and four-argument `blurGaussian` and the menu
row's own `run(ip)` return the same digest on the same pixels at every sigma and every
pixel type. So the seven blur calls **have their implementation**, and this page's claim
that the port *"should not reach for `scipy.ndimage.gaussian_filter` here"* is now backed by
6504 agreeing cells rather than by a reading of two expressions. The row refused at
`PlugInFilterRunner` for the third time, which was the same mechanism all three built
filters waited on — until #106 built it and re-pointed all five rows at what is one step
further in, a different mechanism per class. Findings in `docs/wayfinder/gaussian-blur.md`; the largest of them is that
`snapshot()` is not read-only, so whether a blurred 32-bit image reports its pre- or
post-blur display range depends on whether the user had a selection.

**Five of the eleven, and the fifth is the only row of the five a click can run.**
[#88](https://github.com/aseeber/PyFiji/issues/88) built `Filters3D` whole — the static
this page pairs and the five menu rows that share it — against 734 reference rows and
13946 agreeing cells. `Filters3D implements PlugIn`, so unlike the three filters before it
the row needs no `PlugInFilterRunner` and `Process ▸ Filters ▸ Mean 3D...` is the first
row of that submenu a user can click.

Two of this page's own words needed correcting. It calls the call *"a z-only mean with x/y
radius 1"*; at n=30 the ellipsoid is the 61-voxel z line **plus** four in-plane arms at the
centre slice, 65 cells, and a z-only mean is `(0, 0, 30)` — a different filter, and both
are reference rows. And the plugin's `FIXME` about the x/y radius has an answer: a radius
of 0.5 builds a 27-cell box with **one** cell in it, so it is the identity, and 0.9 is too.

Findings in `docs/wayfinder/filters3d.md`; the largest of them is that
`ArrayUtil.getVariance` squares in **float32** before accumulating in float64, so the
variance of three 1e7-scale voxels whose true variance is 1/3 comes back as -1046224 —
negative, six orders out, and straight into a 32-bit pixel that has no clamp. The FIXME's
second question is answered too: ij1 does not pad edge slices, it **shrinks the divisor**,
which is why no `scipy.ndimage` mode is a substitute for this one call.

**Six of the eleven, and the sixth is the one whose argument has a hole in it.**
[#90](https://github.com/aseeber/PyFiji/issues/90) built `RGBStackMerge` whole — the static
this page pairs (`mergeChannels(imps, false)`) and the seven-Choice dialog behind
`Image ▸ Color ▸ Merge Channels...` — against 109 reference rows and 2053 agreeing cells.
Another plain `PlugIn`, so another row a click reaches, and the first of `Image ▸ Color`.

The **null green channel** this page flagged as *"the part to get right"* turned out to be
exactly that, and for a reason a reading misses: `mergeHyperstacks` compacts the array while
reading `defaultColors` at the **original** index, so `[target, null, source]` is red and
**blue** rather than red and green. `[target, source]` has identical pixels and a different
channel-2 palette, and the reference has both rows.

Two things the port needs to know about its own call. **It empties the stacks of all three
images it was given**, because `keep` is false — and `getStackSize()` then answers 1 rather
than 0, so nothing the class offers can see the damage. And a merge of two images of
different bit depths **rescales the second into the first's depth** silently, through
`ImageStack.addSlice`'s `convertType`; the *row* refuses such a pair and the static does
not. Both channels here are `convertToGray8`'d first, so this call is clear of the second —
which is a property of the caller and not of the method.

Findings in `docs/wayfinder/rgb-stack-merge.md`. It also closed half of #88's remaining
refusal: `Filters3D.filterHyperstack`'s multi-channel arm waited on `ChannelSplitter.split`
alone from #90, and [#335](https://github.com/aseeber/PyFiji/issues/335) then built that
too — so what the arm waits on now is `ij.plugin.HyperStackReducer`, one call further in.

**Seven of the eleven, and the seventh is a contract between two of the plugin's three
commands.** [#91](https://github.com/aseeber/PyFiji/issues/91) built `Concatenator` whole —
the two-image overload this page pairs (`concatenate(a, b, false)`), the array overload the
menu row drives, and `concatenateHyperstacks`, which ij1 documents as obsolete and still
dispatches to — against 123 reference rows and 3295 agreeing cells. Another plain `PlugIn`,
so another row a click reaches, and the first of `Image ▸ Stacks ▸ Tools `.

This page said *"slice order is load-bearing"*, and it is; what it did not say is that the
**slice count** is too. `createHypervol` ends in `setDimensions(1, stackSize, total/stackSize)`
with `stackSize` the *first* image's, so the two masks come back as a **two-frame hyperstack
whose `getNSlices()` is 1**. An index into the stack finds both; a `setSlice`/`getNSlices`
reading does not. Whether `loadMasks` relies on one or the other is
[#83](https://github.com/aseeber/PyFiji/issues/83)'s decision, and the fact is on the record
either way — a port that answered `1/2/1` would look right on the pixels and write a
different TIFF header.

**Eight of the eleven, and this page called it *"the cheapest row on the list"*.**
[#92](https://github.com/aseeber/PyFiji/issues/92) built `Image ▸ Type ▸ 32-bit` against
**174 reference rows** and 5576 cells. The prediction it rests on was right — `ij1/converter.py`,
`ij1/image_converter.py`, `ij1/type_converter.py` and Undo's `TYPE_CONVERSION` slot were all in
place, and the pixel arithmetic needed nothing new. It is the **display range** that made the
ticket: `convertToGray32` reads it through `Calibration.getCValue` before converting and writes
it back through `IJ.setMinAndMax`, whose first act is `getRawValue`, and those cancel only if
the calibration survives — which it does not, because `setType` disables it for a 32-bit image.
Six modules of the shared layer moved, `ij1/curve_fitter.py` is new, and two latent divergences
came out: `Calibration.c_table` answered 65,536 entries whatever the bit depth (so a calibrated
**8-bit** image would have converted to raw values), and `disable_density_calibration` did not
reset `valueUnit`.

The check this page asked for — *"the plugin converts a single-slice `ImagePlus` built from a
stack processor, which is `ImageConverter`'s path and not `StackConverter`'s"* — turned out to
be the wrong distinction for this row, and usefully so. **`32-bit` is the one label in
`Image ▸ Type` whose *stack* path also goes through `ImageConverter`** (`Converter.java:76-77`);
every other type calls `StackConverter` directly. So both of the plugin's shapes reach the same
method, and the two doors differ by `ImageConverter`'s own type guard and the `IJ.setMinAndMax`
that corrects the range. Findings in `docs/wayfinder/thirty-two-bit-conversion.md`.

**Seven of the eleven rows are built**, and the seventh is the largest of them:
[#94](https://github.com/aseeber/PyFiji/issues/94) built `Image ▸ Duplicate...` and all four
of `Duplicator`'s public doors against 545 measured rows, so the **thirteen** call sites
`duplicate()` and `crop()` reach — the most of any row on this page — have their methods and
the row runs on a click, from the menu bar and from both popups. Findings in
[`duplicate.md`](duplicate.md).

Three were open tickets when this was written — [#93](https://github.com/aseeber/PyFiji/issues/93)
`File ▸ New ▸ Image...`, [#95](https://github.com/aseeber/PyFiji/issues/95)
`Process ▸ Math ▸ Multiply...` — plus
[#85](https://github.com/aseeber/PyFiji/issues/85)'s `Process ▸ Find Maxima...`, whose class was
transcribed and whose row waited on a `PlugInFilterRunner`. All three have since landed, and
`Find Maxima...` runs on a click ([#106](https://github.com/aseeber/PyFiji/issues/106)). What
any of these rows waits on **now** is `executer.MECHANISM_GAPS`, which is the live answer and
which this page deliberately does not restate — the habit
[#124](https://github.com/aseeber/PyFiji/issues/124) exists to make mechanical, and this
sentence was one of the five it found on its first run.

Two more the port needs. **The call empties both masks' stacks**, third instance of the
caution #88 raised and #90 sharpened — and `getStackSize()` again answers 1 rather than 0.
And **a macro click gets the plain z-stack**, because `Open as 4D_image` keys as `open` and
`getNextBoolean` reads a bare key's presence rather than a default: the same door-decides-the-
format shape #90 found one menu away.

Findings in `docs/wayfinder/concatenator.md`.

And one new map ticket, because the mechanism column above is a hole in the map's rule
rather than an answer to it:
[What a plugin gets below the command level, where PyFiji has no ImageProcessor at
all](https://github.com/aseeber/PyFiji/issues/96).

> **Answered, and it filed three more ordinary rows rather than a category.** The third
> bucket is a test — *does the mechanism decide a byte in an output the reference can
> check?* — and everything it selects turns out to have a PyFiji consumer refusing already,
> so the residue joins the eleven above rather than the map. `oval_mask`
> ([#121](https://github.com/aseeber/PyFiji/issues/121), §2's convention), `results_table`
> as a **format** ([#122](https://github.com/aseeber/PyFiji/issues/122)), and
> **`RoiEncoder`** ([#123](https://github.com/aseeber/PyFiji/issues/123), **built**) — which no census of the
> plugin's call sites could have found, because `FileSaver` calls it on the plugin's behalf. The 52
> accessor sites get numpy, and the `getValue`/`getPixel` trap leaves with the API it
> belongs to. Findings in [`plugin-mechanisms.md`](plugin-mechanisms.md); the decision is
> ADR 0020's #96 addendum.

## What this does not say

The inventory is **one install on one day** with this team's update sites, and
[#71](https://github.com/aseeber/PyFiji/issues/71) established it is the weakest measured
thing in the repo. Every *"no row"* above means **not on this team's menu bar**, never *not
in ij1* — and the `ImageProcessor` cluster proves the distinction matters, since those
classes are ij1 through and through while no row names them.
