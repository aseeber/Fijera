---
status: accepted
date: 2026-07-26
deciders: aseeber
supersedes:
superseded-by:
---

# 7. PyFiji keeps ij1's image API over an axis-labelled core

## Context

[#6](https://github.com/aseeber/PyFiji/issues/6) asked what the core domain types are and what backs them — and it had a fork inside it. The team's install is Fiji/ImageJ2 2.14.0 wrapping ij1 1.54p in legacy mode, so the *windows* are ij1's while the architecture beneath them is the one ImageJ2 built to replace ij1's. Either could sit under PyFiji's windows.

**One fact reframes the whole question: the data model is invisible.** [ADR 0005](0005-fiji-window-target.md)'s rule that Fiji's defects get reproduced rather than improved on is a rule about *pixels*. Nothing here reaches a pixel except through behaviour, so the model is free to be better as long as everything observable — on screen, and in exported pixel values — is identical.

Three things found while looking, each of which moved the decision:

**ij1's own storage is closer to numpy than its API is.** `ImageStack` holds `Object[] stack` of *flat pixel arrays* (`ImageStack.java:16`), not processors; `getProcessor(n)` wraps one on demand (`:246-273`). A 3-D array is a more faithful model of ij1's storage than a list of processor objects would be.

**ij1's convention-encoded dimensions are a repaired invariant, not an enforced one.** `setDimensions` silently collapses to `(1, stackSize, 1)` when `c×z×t ≠ stackSize` (`ImagePlus.java:1264-1270`), and `verifyDimensions()` mutates the fields on every `getDimensions()` call (`:1351-1364`). ij1 needs both because the fields can disagree with the data. That is the class of bug axis labels make impossible.

**And ij1's stack index is already a C-order flat index.** `getStackIndex` is

```java
return (frame-1)*nChannels*nSlices + (slice-1)*nChannels + channel;
```

(`ImagePlus.java:1916-1924`) — which for a C-ordered array of shape `(nT, nZ, nC, H, W)` is the 0-based flat index of `(t, z, c)` plus one, exactly. `convertIndexToPosition` (`:1948-1957`) is the matching `unravel_index`. So one particular axis order makes the arithmetic free rather than transcribed.

## Decision

**ij1's `ImagePlus` API over an axis-labelled core, in `src/pyfiji/ij1/image_plus.py`, with the internal divergence declared in the module docstring.**

Seven parts.

### 1. The shape: ij1's API, an axis-labelled core

Transcription talks only to the facade — `dimensions()`, `stack_index()`, `plane()`, `set_display_range()` — so reproducing ij1 behaviour stays a direct translation, which matters because every ij1 class in [the UI inventory](../wayfinder/imagej1-ui-inventory.md) talks `ImagePlus`. Underneath, one canonical source rather than fields plus convention.

ImageJ2's model outright was rejected on a narrower ground than "too big": Fiji's own windows cannot display a sixth axis. The slice scrollbars are C/Z/T, `getNDimensions()` returns 2 to 5, and ij1's answer to a non-CZT axis is to flatten it into the stack index — `VirtualStack.indexes` exists to "translate non-CZT hyperstack slice numbers". An open axis vocabulary would have no display path.

### 2. Canonical `(nT, nZ, nC, H, W)`, always five axes

Degenerate axes are kept at length 1, so a plain 2-D image is `(1, 1, 1, H, W)`. Readers write into a preallocated canonical array — which is what assembling a folder of single-plane files does anyway — so no transpose ever happens.

`stack_index` therefore *derives* ij1's arithmetic through `np.ravel_multi_index` rather than restating it, and `tests/test_image_plus.py` asserts the two agree across every position of eight shapes including three degenerate ones. The **clamping is still transcribed**, because it is observable: ij1 pulls each coordinate into range silently where `convertIndexToPosition` raises, and that asymmetry is ij1's.

A *recorded* arbitrary order was the alternative, and it buys zero-copy from any reader — relevant because `bioformats.stackOrder` is a setting in the team's own prefs, so on-disk order varies. It was rejected because the copy is avoidable at assembly time, while the cost is permanent: every consumer would handle the general case and the index arithmetic would stop being free.

**`verify_dimensions` does not exist**, and its absence is the point. The shape is the source's own, so `c×z×t` cannot contradict the stack size.

### 3. Display range and LUT: one per-channel store, broadcast when not composite

ij1 keeps one semantic value in three places — `ImageProcessor.min/max` (what the canvas reads), `ImageStack.min/max` (what seeds a freshly built processor, `ImageStack.java:268-269`), and `LUT.min/max` (`LUT.java:11`). They serve a single semantic: `setSlice` swaps the pixel array into the *existing* processor rather than building a new one, so **for a non-composite image one range covers every slice, channels included.** Only `CompositeImage` makes it per-channel, through its own `lut[]` (`CompositeImage.java:26`).

So PyFiji stores a list of `Lut` of length `nC` and `set_display_range` **broadcasts to every entry unless `composite`**. That reproduces ij1's observable behaviour exactly while leaving one place to look, and makes composite a *mode* rather than a subclass with its own store.

> **The collapse holds for the range and not for the palette**, which
> [#52](https://github.com/aseeber/PyFiji/issues/52) found by trying it. The argument above
> is an argument about the *range*: ij1's three copies of it serve one semantic, so one
> store is faithful. The palette is two semantics — `CompositeImage.lut[]` is what channels
> are blended through, `ImageProcessor.cm` is what a single plane is drawn through — and a
> `mode=composite` image holds different values in each. ADR 0012's `composite.tif` records
> both for one file (`imp ch1 lut md5` the file's green channel LUT, `imp isInvertedLut` the
> grayscale ramp's `false`), so the divergence is measured rather than argued.
> `ImagePlus.color_model` is the second store, and it holds the one line —
> `CompositeImage.java:227-228`, COLOR mode's `ip.setLut(cm)` — that connects them.
>
> Composite is still a mode and not a subclass; what it gained is `display_mode`, one of
> ij1's three, in `ij1/composite_image.py`.

Two behaviours travel with it. `set_display_range(0, 0)` means **reset**, not an empty range (`ShortProcessor.java:268-271`). And an unset range falls back to the **current plane's** min and max, not the stack's, because `findMinAndMax` walks one processor's pixels.

`reset_display_range` keeps ij1's three-way precedence (`ImagePlus.java:3157-3164`): the per-image default pair, then the session 16-bit range, then the plane's true min and max. **That third branch is `resetMinAndMax` and not `contrast_adjuster.auto_range`** — Auto's histogram walk is the B&C button; opening an image does the plain data range. Two different numbers, and conflating them changes what a 16→8-bit conversion exports.

### 4. Bit depth: dtype plus an explicit type tag

`uint8` cannot distinguish GRAY8 from COLOR_256, so the tag carries information the array does not. ij1 has the same problem and answers it the same way, dispatching on the processor's Java *class* plus `imageType` (`ImagePlus.java:1376-1396`). RGB reports **24** bits while backed by 32 (`:1394-1395`), so bit depth is a table and not `itemsize * 8`.

### 5. Numeric backing: a plane provider, ndarray-backed by default

`PlaneSource.plane(t, z, c)` returns a 2-D plane; `ArrayPlanes` returns a **view**, so nothing copies and the canvas stays cheap. `FilePlanes` reads on demand.

This mirrors where ij1 puts laziness — `VirtualStack extends ImageStack` (`VirtualStack.java:13`) — and the seam is reachable from the UI rather than speculative: `Import Image Sequence`'s dialog carries a **"Use virtual stack"** checkbox (`FolderOpener.java:603`), and that dialog is milestone 2's entry point. The fixture makes the stakes concrete: all 68 planes eager is 1.67 GB, one channel's 17 planes is 419 MB.

`dask` was rejected for now — it adds a dependency, gives up zero-copy views into `QImage`, and applies chunked-graph machinery to data that fits in RAM. A lazy `PlaneSource` can be dask-backed later without the model changing.

### 6. ROIs: value objects in integer pixel space

**Coordinates are integer image pixels, never calibrated** — calibration applies at measurement time. `Roi.java:30-45` pins two conventions half a pixel apart in the one class: for **area** ROIs an integer coordinate is the pixel's top-left corner; for **line and point** ROIs it is the pixel centre. Subpixel resolution lives in a parallel `bounds`, and rectangles and non-rotated ovals do not support it at all.

A PyFiji `Roi` holds **no back-pointer**, where ij1's holds `imp`, `imageID` *and* `ic` (`Roi.java:91-94`) because it draws itself. The image owns the Roi, the canvas resolves screen coordinates, and `draw_roi` is handed the result — which is the pattern `ij1/roi.py` already had under test. An overlay Roi carries its own one-based `channel`/`slice`/`frame` (`Roi.java:117`), zero meaning every plane.

The image holds one active `roi` and one `overlay`. `overlay` is a list of `Roi`; ij1's `Overlay` class adds label, font and background properties that are not transcribed, and saying so beats inventing half of one.

### 7. Preferences: a registry whose `persisted` is computed

`src/pyfiji/ij1/prefs.py` replaces ij1's ~90 public statics with `Key(name, default, load, save, note)`, and **`persisted` is derived from a live load *and* a live save site both existing** — [`CONTEXT.md`](../../CONTEXT.md)'s tenth caution encoded in the type rather than in a comment. A key with a load and no save cannot claim to persist.

**No file is read.** Whether PyFiji reads `~/.imagej/IJ_Prefs.txt`, writes one, and which of the team's 196 keys are behaviour rather than window geometry stays a fog patch on the map. Every key serves its default, which is what ij1 serves on a machine with no prefs file.

`Calibration` is one object on the image, and **ij1's `static globalCalibration` becomes application state** rather than class state, because `Analyze ▸ Set Scale`'s Global checkbox makes it user-visible.

## Consequences

**Everything a milestone needs from the model exists and is tested.** 57 tests, and seven mutations of the load-bearing rules were each caught by a named test rather than by a count.

**One `TRANSCRIPTION` module's internals are PyFiji's design.** `ij1/image_plus.py` declares the divergence in its docstring and keeps every observable behaviour cited. That is the same arrangement [ADR 0002](0002-gui-toolkit.md) has for the non-native menu bar: a knowing divergence, named where someone reading the module will see it.

**`image_plus.py` stands in for two ij1 source files**, `ij/ImagePlus.java` and `ij/ImageStack.java`, which bends the one-module-per-file rule. It bends it because the stack is no longer a separate object — it is a `PlaneSource` — so a separate module would name a thing that does not exist. `ij1/__init__.py` records it.

**The package now has two source pins.** New modules cite **1.54p**, the release ADR 0005 fixes the spec at and the tree they were read against; older modules cite 1.54u and run one release ahead. Bumping the whole package to 1.54p is the right end state and is a re-checking job.

**A fourth and fifth session-scoped setting were found on the way**, both looking like preferences and neither persisted: `Prefs.autoContrast` (declared `Prefs.java:154`, read and written by the Appearance dialog, settable from macros, and never loaded or saved anywhere) and the "16-bit range" choice (`ContrastAdjuster.set16bitRange`, `:1005-1013`, which touches no `Prefs` at all). Both move the display range and therefore what a conversion exports. So the count of *persisted* preferences known to reach milestone 1's pixel values stays at **one**, `useInvertingLut`, and it is absent from the team's file.

**What this does not decide.** Whether a preferences file is read at all; how much of ij1's density calibration is needed; `CompositeImage`'s blending modes; the **eleven** `Roi` subclasses beyond the rectangle already drawn (~~"~40"~~ until [#152](https://github.com/aseeber/PyFiji/issues/152) counted them — see the addendum below); and ~~whether a lazy `PlaneSource` is ever built, which waits on someone ticking the checkbox~~ — **built by [#581](https://github.com/aseeber/PyFiji/issues/581)**, and not through the checkbox. `File ▸ Import ▸ TIFF Virtual Stack...` is what reached it first, and the two differ in a way §5 did not anticipate: a folder is **one path per plane**, which is what `FilePlanes` is, and a multi-IFD TIFF is **one path at many offsets**, which needed a second subclass. `ij1/virtual_stack.py` is `ij.VirtualStack` as a `PlaneSource`, exactly where §5 said ij1 puts laziness; `FolderOpener`'s checkbox still waits, on `VirtualStack.getProcessor`'s names arm.

## Addendum, #154: the threshold has a home; **processor identity does not, and cannot**

[Thresholder: Apply LUT, Make Binary and Convert to Mask are one
row](https://github.com/aseeber/PyFiji/issues/154) is the first ticket whose *observable* turns on
what §5's value object gives up, and it is worth recording because the ticket expected to have to
amend this ADR and did not.

**The row.** `ij.plugin.Thresholder` marks a binary image with an invisible degenerate threshold —
`setThreshold(255, 255, NO_LUT_UPDATE)`. `PlugInFilterRunner:122-123` then calls
`resetBinaryThreshold()` on the processor it captured at `:99`, *before* the filter ran. On the
8-bit specimen that object is still the image's, so the reset lands and the recorded cell reads
`img.thr=none`; on the 16-bit one `Thresholder.applyShortOrFloatThreshold:317` replaced the stack, so
ij1 is holding a detached `ShortProcessor` and the cell keeps `img.thr=255-255`. **Same value, same
call, opposite outcome, and the only difference is which object is still being held.**

**Two things were added, and neither amends anything.** `ImageProcessor`'s third threshold field —
`lutUpdateMode` (`:107`) — plus `set_threshold`, `reset_binary_threshold` and `is_color_lut`, all on
the `ImagePlus`, where §5 and §7 already keep the pair. The sentence in `image_processor.Plane`'s
docstring that says *"no threshold"* is a sentence about **`Plane`**, and none of this is on `Plane`.
`set_threshold`'s three painting modes refuse by name: they build a second palette and install it,
which is the threshold *display* layer and a mechanism of its own.

**And the aliasing has no home to be given one.** The ticket offered a per-slice threshold as the
alternative to a guard, on the grounds that it might be the cheaper answer in the end. It is not an
answer at all: `processor()` (`image_plus.py:1483`) builds a **fresh frozen `Plane` on every call**, so
`ip == imp.getProcessor()` has no counterpart here at any level. Storing the threshold per slice
relocates the pair and leaves the identity exactly as unexpressible — the alias is *identity*, not
storage, and this ADR gave that up deliberately in exchange for `replace()`, `like()` and a value
object no caller can mutate behind another's back.

**So the rule, and the rule is what the aliasing is a proxy for.** ij1's captured processor is
detached from the image precisely when the work replaced the image's **plane store** — and the store
*is* an object PyFiji keeps, with `set_stack` and `set_processor` as its only mutators, which are the
only two ways ij1's `ip` goes detached. `plugin_filter_runner.resets_binary_threshold` is that rule,
and its soundness is an argument rather than a definition: a filter that kept the store while
replacing the processor would escape it, and no such path exists in ij1 because `ip` is rebuilt *from*
the store. The argument is written at the line, and the control that stops the rule collapsing into a
constant is `test_hardcoding_either_answer_breaks_exactly_one_cell` — hardcode either literal and one
of the two specimens fails.

**One extension to a contract, for the same reason.** PyFiji's `PlugInFilter.run` returns a `Plane`
because `Plane` is frozen, and returning `None` with `NO_CHANGES` clear is a contract error.
`LutApplier` on a thresholded image is the exception: the work is `Thresholder`'s, against the
`ImagePlus`, so the pixels are already there — and on the 16-bit specimen handing the captured plane
back would push 16-bit samples into the 8-bit store the conversion just installed.
`changes_the_image_itself` is a declaration on the filter rather than a special case in the runner,
so the reason lives with the filter that has it. In ij1 the distinction does not arise, because
`run(ImageProcessor)` is `void` and the processor *is* the image's — which is this ADR showing through
a contract rather than through a field.

`docs/wayfinder/thresholder.md` is the working. `CONTEXT.md`'s ninety-ninth caution is the general
rule: when a transcription cannot express an identity, name the rule that stands in for it at the
line, and give it a control.

## Addendum, #152: the subclass count was **eleven**, and this ADR was where the four copies came from

[Six committed claims the frontier survey found
wrong](https://github.com/aseeber/PyFiji/issues/152). §"What this does not decide" above said
*"the ~40 `Roi` subclasses"*. A `super_class` walk over `ij-1.54p.jar` finds **eleven** —
`ImageRoi`, `Line`, `OvalRoi`, `PolygonRoi`, `ShapeRoi` and `TextRoi` extending `Roi`, plus
`Arrow` through `Line` and `EllipseRoi`, `FreehandRoi`, `PointRoi` and `RotatedRectRoi` through
`PolygonRoi`. `tools/class_census.py` is the census; the number is not restated here.

**The number is not the finding. The spread is.** The ticket named four documents. The sweep
found **eight**: this ADR, `roi.py`, `oval_mask.py`, `polygon_filler.py`, `roi_encoder.py`,
`docs/wayfinder/find-maxima.md`, `docs/wayfinder/roi-encoder.md` and
`tools/find_maxima_survey.py` — and every one of the seven is downstream of this line, because
each cites this ADR's refusal of the subclass tree in the same breath. So the defect is
`CONTEXT.md`'s thirty-second caution running the *other* way from its usual shape: not a census
copied into a file that does not own it, but **a decision's supporting figure copied along with
the decision it supports**. The decision was right and needed no number at all. Declining the
subclass tree does not depend on how many there are; the estimate rode along, was never load
bearing anywhere, and was therefore never checked by anything for a year.

**Which is why the count is worth an oracle even though nothing computed on it.** A figure that
decides nothing is a figure no assertion will ever catch, and a plan built on 40 over-scopes the
ROI work by 3.6x the moment somebody does try to compute on it. `tools/class_census.py --check`
holds it now, and the sites above are listed in that tool's `CLAIMS` table so a move takes them
all red at once. `docs/wayfinder/the-stale-count.md` is the working, including the measured
argument for why the general form of this check cannot exist.

**A trap this addendum has to name, because two elevens are now in play.** `Roi` has eleven
subclasses *and* eleven type constants (`Roi.java:51-52`), and they are unrelated counts that
agree by accident — the ADR's §5 value object carries the constant, not the class. `roi.py`'s
docstring spells the distinction out at the one place both are in view, and cites this file's own
note that `COMPOSITE` was added after `ShapeRoi` as the proof they move independently.

## Addendum, #650 (Ruling R2, #646): an image's overlay is ij1's Overlay, not a bare list

[Ruling R2](https://github.com/aseeber/PyFiji/issues/646) amends §6's last sentence: an image's
`overlay` is no longer a bare `list` of `Roi` with no properties. It is `ij1/overlay.Overlay` —
a `list` subclass transcribing `ij/gui/Overlay.java:1-572` whole, carrying all nine backing
fields (`label`, `drawNames`, `drawBackgrounds`, `labelColor`, `labelFont`, `scalableLabels`,
`isCalibrationBar`, `selectable`, `draggable`) and their methods (`create`, `duplicate`, `crop`,
`scale`, `rotate`, `measure`, `fill`, `draw_labels`, `draw_names`, `draw_backgrounds`,
`set_label_color`, `set_label_font`, `set_label_font_size`, `selectable`, `set_draggable`,
`scalable_labels`, `to_string`, `update_table_overlay`, `create_stack_overlay`).

**What changes for callers.** `ImagePlus.overlay` is now a property that preserves `None`, keeps
an `Overlay` instance verbatim (`is` identity intact), and wraps any bare `list` assigned to it
in `Overlay(val)`. Because `Overlay` subclasses `list`, existing callers that iterate, index,
slice, check truthiness, or compare `imp.overlay == [Roi(...)]` continue to work unchanged,
while callers that read or write overlay properties (`OverlayLabels`, `ImageCanvas`,
`ui/canvas.py`, and downstream sites migrating to `Overlay` methods) hold the real object.

**What does not change.** Everything else in §6 stands: `Roi` remains a single value-object
class in integer pixel space carrying a `type` and `subtype` (no back-pointers, no `Roi`
subclass tree), and the eleven `Roi` subclasses named in the #152 addendum remain declined.
