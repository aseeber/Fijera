# `PlugInFilterRunner` — the door between a click and a `PlugInFilter`

[#106](https://github.com/aseeber/PyFiji/issues/106).
[ADR 0014](../adr/0014-evidence-tiers.md) measured this as *"the single largest mechanism at
105 rows across 33 classes"*, and it was the last one of that size unbuilt:
`ij1/plugin_filter.py` held the twenty capability bits with **nothing that read them**, and
four transcribed filters had their arithmetic asserted against some three thousand reference
cells while every one of their menu rows still refused.

`Process ▸ Find Maxima...` now runs. It is the **first `PlugInFilter` row a click can
reach** — every registered row before it was a `PlugIn`, so `Executer` called
`plugin.run(arg)` and there was nothing else to call.

Reference: `pfr-reference.tsv` (122 rows), `pfr-trace.tsv` (236 call records),
`pfr-env.tsv`. **1781 cells compared, all agreeing; 8 rows recorded and not compared, each
with its reason named.** Tools: `tools/pfr_reference.js`, `tools/pfr_survey.py --compare`,
`tests/test_plugin_filter_runner.py`.

---

## 1. The instrument is a filter, and that is the whole reason this was measurable

Everything a runner does is decided by the flag word `setup()` returns. PyFiji's four
transcribed filters return **five** distinct words between them, all `DOES_ALL`-based, so
driving the runner through them would have left most of its routing unreached — and would
have mixed two questions: *is the routing right* and *is the filter right*.

Nashorn implements a Java interface from an object literal, so

```js
new PlugInFilter() { setup: function (arg, imp) { return FLAGS; },
                     run:   function (ip)      { steps.push(...); } }
```

is a real `ij.plugin.filter.PlugInFilter` that the real `PlugInFilterRunner` constructor
drives. **The flag word becomes a swept parameter and the filter becomes the recorder.**
`tools/pfr_survey.py` builds the same filter in Python against PyFiji's runner, so the
synthetic filter is the test double on *both* sides — which is what makes
`CONVERT_TO_FLOAT`, `STACK_REQUIRED`, `FINAL_PROCESSING` and `NO_UNDO_RESET` discriminated
cell by cell rather than branches that exist because the source has them.

This is a sixth measuring technique and `docs/agents/measuring.md` now carries it: where
technique 3 runs ij1's code under `jjs`, this one hands ij1 a **collaborator** written in
JavaScript and records what ij1 asks it for.

## 2. What the runner does with each bit, measured

| flag | what the reference shows |
| --- | --- |
| the five `DOES_*` | a 6×5 truth table, all thirty cells. `DOES_8C` passes in **none** — see §5 |
| `DONE` | `setup` only; the image is never even locked |
| `NO_IMAGE_REQUIRED` | `imp` is nulled and the filter gets `run(null)` — one call, no processor |
| `ROI_REQUIRED` / `STACK_REQUIRED` | refuse with their own strings, before the lock |
| `DOES_STACKS` | one `run` per slice, each with `snap=null` however the flags read |
| `PARALLELIZE_STACKS` | same three calls, in a **racing** order — §7 |
| `PARALLELIZE_IMAGES` | clears `PARALLELIZE_STACKS`, then splits the roi by CPU count — §7 |
| `CONVERT_TO_FLOAT` | one `run` per channel, the processor arriving as a `FloatProcessor` |
| `SUPPORTS_MASKING` | forces a snapshot **even under `NO_CHANGES`** — §4 |
| `SNAPSHOT` | a whole-plane snapshot, not a roi-sized one |
| `NO_CHANGES` | no snapshot, no undo slot, `imp.changes` stays false |
| `NO_UNDO` | the pair that separates undo slot 1 from 0 — §6 |
| `NO_UNDO_RESET` | only discriminates against a slot that already holds something — §6 |
| `FINAL_PROCESSING` | a **second** `setup`, with `"final"`, after the run |
| `KEEP_PREVIEW` | the preview thread's, and named rather than built — §8 |

## 3. `imp.lock()` is re-entrant per thread, and the row that looked like the refusal wasn't

`ImagePlus.lock()` allows the **same thread** to lock again (`ImagePlus.java:197-202`,
`lockedCount++`). So a lock taken in the measuring script and a runner driven from the same
script both succeed, and the row recorded the *success* path while reading like the refusal.

Two rows now, and the pair is what says which is which: `locked same thread` runs the filter,
`locked other thread` stops after `setup`. Finding this cost one row and would otherwise have
frozen a wrong claim about the one line that keeps a filter off a busy image.

## 4. The mask is not the masking flag's, and that is a wider gap than it looks

`SUPPORTS_MASKING` asks the runner to restore the pixels inside a non-rectangular roi's
bounding box but outside the roi itself. The obvious reading is that the mask is therefore
only needed when the flag is set.

**The reference's `oval` row disproves it.** `SUPPORTS_MASKING` clear, `NO_CHANGES` set — and
`run(ip)` still receives `mask=7x6:001110011111...`, because ij1's `ip.setRoi(roi)` puts the
roi's mask on the processor and every filter can read it. `MaximumFinder` does
(`getMaskArray()` at `:551`).

So **no PyFiji filter could run with an oval or polygon selection at all** until
`Roi.getMask()` existed — a rasteriser PyFiji had none of, and
[#96](https://github.com/aseeber/PyFiji/issues/96)'s `fillOval`-against-`skimage.draw.disk`
sub-question was the same one. Four of the eight uncompared rows were that, and the
rectangular case was already complete: ij1 answers `mask=null` there too, which is the pair
that says which half is built.

> **The oval half landed with [#121](https://github.com/aseeber/PyFiji/issues/121)**, and
> the four rows left the declared list by being **compared** rather than reworded: 1781
> cells → **1857, still 0 disagreeing**. `oval`, `masking oval`, `write masking` and `write
> masking no snapshot flag`. Four rows remain declared, behind four gaps, and none of them
> is a mask.
>
> Two things fell out of comparing them that the paragraph above could not have predicted.
> `write masking`'s `out_md5` is the **first end-to-end check of `ip.reset(mask)`** — the
> reset at `:271-275` had been carrying arithmetic no reference could reach.
>
> And `ip.setRoi(roi)` turns out to do **two** things, where `prepareProcessor` reads as if
> it does one. `roi.getMask()` is the size of the roi's own bounds while the rectangle is
> `getBounds()` *intersected with the image*, so an off-edge selection presents a mismatched
> pair — and the same method reconciles them, cropping the mask to the intersection
> (`ImageProcessor.java:866-873`) and dropping it outright if it still disagrees
> (`:878-879`). Both are now `image_processor.set_roi_mask`, the other half of the method
> `set_roi` was already half of. This was invisible while `mask_of` refused: PyFiji built
> the rectangle and the mask from the same roi independently, which is right for every
> selection inside the image and hands a filter a too-large mask for one that is not.
>
> The consequence for the reset's own **size guard** — `Mask size (WxH) != ROI size (WxH)`,
> which all four overrides raise — is that it **cannot fire through the runner**. It is
> transcribed because ij1 asserts it anyway and a caller assembling the pair by hand reaches
> it; it is *not* the off-edge case, and a reading that assumed otherwise would have left
> `set_roi_mask` unwritten and the real divergence in place.
>
> The **polygon** half is still open and still has no ticket. What is missing is named more
> precisely than *"a rasteriser"* now, since `polygon_filler.py` is one: it is
> `PolygonRoi.getMask()`'s own choices — which of its two arms a given roi takes, how it
> sizes its box for a vertex list that is not a wand outline, and `ShapeRoi` for a
> composite.

One thing worth keeping: `doMasking` and `SNAPSHOT` share one condition (`:243`), so a
masking filter is snapshotted **even when it declared `NO_CHANGES`** — the runner needs the
original pixels to put back. `masking oval` records exactly that.

## 5. `DOES_8C` passes in none of the thirty gate cells, and it is `ImagePlus`'s fault

`ImagePlus.imageType` starts at `GRAY8` and `setProcessor`'s `ByteProcessor` arm leaves it
there. So a `ByteProcessor` whose `isColorLut()` is **true** — verified, on a palette running
`r=i, g=255-i, b=5i` — still answers `getType() == GRAY8`. `COLOR_256` is only ever
*assigned*, by `ImageConverter`, `FileOpener` or `Opener` reading an indexed file.

The specimen was called `c256` for one run of the reference. PyFiji reproduced a real
`COLOR_256` faithfully enough to disagree with ij1 in **both directions at once** —
`DOES_8G` passing where ij1 refused and `DOES_8C` refusing where ij1 passed. A cell wrong in
both directions is the one a spot check cannot see, and the 6×5 sweep found it because it
runs every row (ADR 0014's *"every row, not one per code path"*). The specimen is now `lut8`,
which is what it is.

## 6. Two undo rows that could not have discriminated, and one that could not have been read

`NO_UNDO_RESET` and the `Undo.reset()` at `:120` both **clear** a slot, so a row that starts
with an empty one records `0` either way and freezes nothing. `write stack clears undo` and
`write stack keeps undo` load the slot first, and come back 0 against 1 —
`CONTEXT.md`'s fifteenth caution, on a measurement that reads like a finding.

`prior undo slot` was worse. Its first version built its own row by hand instead of going
through the reference's one row-builder, and got two columns wrong: `in_md5` held the *undo
type* and `title` was omitted. A hand-made row cannot disagree with the reference's own
format — it can only be believed. It goes through `drive` now like every other row.

## 7. Two things whose answer is the measuring machine's, and only one is built

* **`PARALLELIZE_STACKS`** starts `threads-1` background threads and does the rest on the
  calling thread (`:139-149`). ij1's own run recorded slices **3, 1, 2** — the main thread
  reached its slice before the two it had just started reached theirs. The *set* of calls is
  the invariant; the order is the scheduler's, so those two rows are compared as a multiset
  with the reason named. Built, because the answer does not depend on the split.
* **`PARALLELIZE_IMAGES`** is not built, and the reason is not the threads. ij1 splits the
  roi into row bands and hands each a **shallow** `ImageProcessor` clone — every band writes
  into one shared pixel array, which a returned frozen `Plane` cannot do. And the number of
  bands is `Prefs.getThreads()`, so the observable *is* the core count: the reference records
  **27** `run` calls for three slices on a 24-core box and would record a different number
  anywhere else.

## 8. The preview is half built on purpose, and the half that exists is the wiring

`set_dialog`, `dialog_item_changed` and `GenericDialog.add_preview_checkbox` are all
transcribed; the background thread is not. Two reasons that agree:

* `setDialog`'s guard is `getPreviewCheckbox() != null` (`:589-591`), so a dialog without one
  never registers and `dialogItemChanged` returns true at its first line. Every dialog PyFiji
  built before #106 is that case, and an untouched preview checkbox costs nothing — which is
  what let `Find Maxima...` be wired at all.
* What the preview would *show* for that row is a `PointRoi`: `dialogItemChanged` forces
  `outputType = POINT_SELECTION` while previewing (`MaximumFinder.java:161`). So the thread
  would drive a filter whose preview output cannot be drawn. Ticking the box refuses by name.

## 9. `finalizeRecording` is not bookkeeping, and `MaximumFinder` is the proof

`GenericDialog.dispose()` calls `finalizeRecording()` (`:1948`), which calls the **first**
dialog listener with a null event (`:1580`). Its javadoc frames that as recording: *"For
plugins that read their input only via dialogItemChanged, call it at least once, then stop
recording."*

For `MaximumFinder` it decides an output type. `dialogItemChanged` sets `outputType` from
`dialogOutputType` at `:161` and then overwrites `dialogOutputType` from the Choice at
`:169` — so **one** call leaves `outputType` holding the value the field had before the
dialog, which on a fresh session is `POINT_SELECTION` whatever the user or the macro asked
for. It takes two calls for the answer to catch up: `dispose()` supplies the first, with
`previewing` still true, and `showDialog:151` the second with it false.

Found by the reference, not by reading. PyFiji asked for `Single Points` and got the
`PointRoi` refusal while the reference had an output image — one call against ij1's two.

## 10. The Prominence field always shows two decimals, and the zero arm is unreachable

```java
:130  String unit = (imp.getCalibration()!=null) ? ...getValueUnit() : null;
:131  int digits = (ip instanceof FloatProcessor || unit != null) ? 2 : 0;
:132  if (unit.equals("Gray Value")) unit = null;
```

`:131` reads `unit` and `:132` then **discards** it. `Calibration.getValueUnit()` defaults to
`"Gray Value"` and `imp.getCalibration()` is never null, so `unit != null` is always true and
the field carries two decimals on an 8-bit image. `digits = 0` cannot be reached.

`:132` also dereferences `unit` with no null check, one line after a ternary that can make it
null — ij1's own latent NPE, unreachable here because PyFiji's `Calibration` is never None.

The reference recorded a 0-digit dialog for one run, because that group swept `digits` as a
parameter instead of deriving it: two dialogs ij1 cannot build. Fixed, and `digits` is now a
recorded column so the derivation stays visible.

## 11. An RGB maxima search reads the weighted grey, not the packed int

`ColorProcessor.getPixelValue` is `r/3 + g/3 + b/3` (`:402-415`, three `double` statics).
`findMaxima` reads pixel *values*, so passing `0xRRGGBB` puts the maxima wherever the red
channel happens to peak.

`maxima rgb`'s output mask disagreed while every other maxima row agreed — the one shape a
single specimen could not have shown. `maximum_finder._pixel_values` is the conversion, and
`setWeights()`'s override (`Edit ▸ Options ▸ Conversions`) is named rather than read.

## 12. `Prefs.blackBackground` decides an observable, and its two defaults disagree

`MaximumFinder.run:229-230` inverts the output mask's LUT when the bit is **clear** — so
whether a user sees black points on white or white on black turns on a preference.

The bit is in ij1's own `defaultOptions` (`Prefs.java:553`), so a real Fiji reads **true**.
A JVM that never called `Prefs.load` keeps the field's *declaration*, which is `false` — and
`tools/pfr_reference.js` runs in exactly such a JVM. Same hazard `ij1/prefs.py` records for
`intelByteOrder`, one bit over, and the second time it has changed a **measured observable**
rather than a field nobody read. Both values are swept and the field restored per row.

`Prefs.disableUndo` beside it is *not* a preference at all: no load line, no save line, no
bit. Its only writer in ij1 is the macro function `setOption("DisableUndo", …)`, so `False`
is what every session starts with and `:108`'s `||` is decided by `NO_UNDO` alone.

## 13. The runner made a latent bug live, in code that had been reviewed twice

`Executer.run` re-raises PyFiji's shortfall **by identity** — `except NotTranscribed: raise`
above `except Exception` — so a same-named sibling class is caught by the second arm and
filed as an *ij1 exception report*, traceback and all, instead of reaching
`report_shortfall`'s two sentences.

`maximum_finder.NotTranscribed(Exception)` and `gaussian_blur.NotTranscribed(RuntimeError)`
were both such siblings. `generic_dialog.py` already carried the warning; nothing had tested
it, because **nothing could get from a click to either module** until the runner existed.
Both now subclass `shortfall.NotTranscribed`, and two of `MaximumFinder.run`'s
refusals are one click away — one of them the dialog's default output type.
[#107](https://github.com/aseeber/PyFiji/issues/107) spent the other, `Segmented Particles`,
which leaves the default one as the only output-type refusal a click can reach.

## 14. Paying a mechanism off does not empty the queue behind it

`executer.MECHANISM_GAPS` held five rows all naming `PlugInFilterRunner`, and
`test_menus.py` asserted `set(values) == {"PlugInFilterRunner"}` with the comment that a
second name *"would be a finding, not a regression"*.

It is a finding, arrived at from the inside. One row left the table; the other four
**re-formed behind two further mechanisms**:

| row | waits on |
| --- | --- |
| `Tiff...` | `ij.io.SaveDialog` — `Writer` is a plain `PlugInFilter`, so a click reaches `Writer.run` and the no-argument `saveAsTiff()` has nowhere to ask for a path |
| `Gaussian Blur...`, `Multiply...`, `Divide...` | `GUI.newNonBlockingDialog` — all three `showDialog`s build one, and refuse one step *earlier* than `Tiff...`. **Wrong, and [#145](https://github.com/aseeber/PyFiji/issues/145) is the correction**: the factory's else-arm returns the plain `GenericDialog` PyFiji has, so all three run. What they refuse now is `IJ.setupDialog`, and only with a stack in front |

**That difference is why `Find Maxima...` was the tracer bullet.** Its dialog is an ordinary
blocking `GenericDialog` (`MaximumFinder.java:129`), which PyFiji already shows.

So the count of waiting rows went 5 → 4, not 5 → 0, and ADR 0014's 105 is one row in and 104
to go. Read that as the honest arithmetic of paying a mechanism: the queue re-forms one class
deeper.

## 15. Where PyFiji's runner diverges, and it is one interface

ij1's runner is written against a **mutable** `ImageProcessor`: `ip.snapshot()`,
`ip.setRoi(roi)`, `ip.getMask()`, `ip.setPixels(i, fp)`, `ip.reset(mask)`.
[ADR 0007](../adr/0007-image-data-model.md) declined that object, and #96 was open on what a
class below the command level gets instead. #106 did not decide that, and #96 has since
answered it without moving anything here: a caller gets free functions over numpy, and the only
mechanisms PyFiji builds below the command level are the ones that decide a byte an output
carries (ADR 0020's #96 addendum, [`plugin-mechanisms.md`](plugin-mechanisms.md)). So this
section takes the shape the four transcribed filters already have and makes it the mechanism's
interface:

```
setup(arg, imp) -> flags
show_dialog(imp, command, pfr) -> flags        # ExtendedPlugInFilter only
set_n_passes(n)
run(plane, *, roi, mask, snapshot) -> Plane | None
```

`run` **returns** the new plane where ij1's mutates `ip`, and `None` means nothing changed.
`None` and `NO_CHANGES` must agree and the runner checks it: ij1 sets `ipChanged` from the
**flags** (`:264`), never from anything the filter said, so a filter clearing `NO_CHANGES`
and returning nothing would leave the image marked dirty with no pixels to write. That
raises, because it is a contract error rather than a divergence.

Two of the four filters keep narrower `run` signatures and are **not** widened:
`image_math.run(plane)` and `gaussian_blur.run(plane, roi, snapshot)` both refuse inside
`show_dialog`, one step earlier, so widening them would add parameters nothing passes.
`plugin_filter_runner.REACHABLE_FILTERS` is asserted, so the day one of those dialogs lands
the test says what has to move.

## 16. What is not built, each named where it is refused

The preview thread (§8); `PARALLELIZE_IMAGES` (§7); `Roi.getMask()` for a non-rectangular
selection (§4); `prepareProcessor`'s per-slice threshold carry (`:214-222`) and
`resetBinaryThreshold`, both wanting a threshold *pair* PyFiji does not model;
`ip.setLineWidth(Line.getWidth())` (`:190`), which is drawing; `roi.endPaste()` (`:56`), the
clipboard; `Undo`'s `ColorProcessor`-and-a-B&C-window exception (`:109`), whose second term
is always false here; `win.running`/`running2` (`:173-177`); and `IJ.showTime`'s string
(`:167`), which carries a wall clock and which ij1 itself skips in batch mode.

On `MaximumFinder`'s side: the `PointRoi` and `imp.saveRoi()`, the `ResultsTable`,
`useMinThreshold`'s `getMinThreshold()`, `IJ.showMessageWithCancel`'s threshold warning,
~~the watershed half~~ (**built by [#107](https://github.com/aseeber/PyFiji/issues/107)**, so
`Segmented Particles` is the third output type this row can draw — see
[`watershed.md`](watershed.md)), and `ip.invert()` for 16-bit, 32-bit and RGB — where the
16-bit rule needs
`Prefs.fullRange16bitInversions` and `ImagePlus.getDefault16bitRange`, and the 32-bit one
depends on the **display range**. Only the 8-bit `255 - v` is measured, so guessing the
others would put an unmeasured value beside a measured one.

## 17. What the mutation pass earned, twice

ADR 0014 keeps the mutation pass **per batch over the shared plumbing** rather than per row,
on the argument that a table compared cell-by-cell against a measured reference already
discriminates on every cell. A mechanism is that shared plumbing: what a runner does is
*decide*, and a decision has no cells. `build/mutate106.py` is 63 mutants over the routing,
the row's door and the dialog half.

It paid for itself in two different currencies.

**It asked for four reference rows**, each of which no reading would have suggested, because
each is a flag combination no *existing* row happened to reach:

| row | the mutant it kills |
| --- | --- |
| `ext setup done` | deleting the `DONE` check at `:49`. For a plain filter the second check at `:82` catches it, so the first is redundant — it only matters for an **extended** filter, where it decides whether `showDialog` is called at all |
| `single does_stacks` | `doStack = slices>1 && DOES_STACKS` losing the `slices>1` term. Every other row that sets the flag has three slices |
| `convert to float f32` | `CONVERT_TO_FLOAT && !(ip instanceof FloatProcessor)` losing its second term |
| `refuse wrong type both 8 bit` | `wrongType` listing the two 8-bit lines in the other order. It needs a **16-bit** image: on an 8-bit one `DOES_8G` accepts and there is no message at all |

**And it found a line that had never been executed.** `notifyListeners`'s
`previewCheckbox.setEnabled(everythingOk)` (`:1870`) was transcribed as
`self.preview_checkbox.enabled = everything_ok`, and `Cell` is `__slots__`-ed — so the
assignment raised `AttributeError`. The mutant of that line survived because *nothing had
run it*, which is the signal a survivor is actually for. `Cell.enabled` exists now.

**And it found the one piece of Duplicated Code in the change, by making the duplicate the
thing under test.** `:130-133`'s digit-and-unit derivation was written twice — once inline in
`MaximumFinder.show_dialog`, once in the survey's `dialog` rows — so the reference compared
the *survey's* copy against ij1 while the code a click runs went unchecked. Two mutants of
the live copy survived. `maximum_finder.prominence_field` is the extraction: one function,
called by both, asserted directly, and both mutants now die. **50 of 63.**

The thirteen that remain are all provably indistinguishable, in three kinds:

**The arm is refused, so the branch has no observable** — five mutants, each behind a
`NotTranscribed`: `PARALLELIZE_IMAGES` clearing `PARALLELIZE_STACKS`; the masking snapshot at
`:243`; `COLOR_256`'s row of the type table (§5 — no specimen is one); `SEGMENTED`'s result
name; and the light-background test's `invertedLut && !lightBackground` arm, which needs an
image with an inverting LUT and no specimen has one.

**The difference is not in the observable** — six. The thread split (`PARALLELIZE_STACKS`
ignored, and the clamp to `slicesToDo`): a single-threaded loop makes the *same* calls, and
their order is compared as a multiset by design because ij1's own order is a race (§7).
Handing a stack slice `self.snapshot_pixels`, which is `None` on that path. `CONVERT_TO_FLOAT`
converting an f32 plane again — `to_float` on a `GRAY32` plane is the identity and
`get_n_channels` is 1, so the call count and the trace are unchanged under `NO_CHANGES`.
`disable_density_calibration` on a specimen that carries no density calibration. And
`doStack` losing its `slices>1` term: for a `NO_CHANGES` filter the two paths differ only in
`Undo.reset()` against a slot already at 0. The last two would fall to a *writing* row and
are the two worth adding if this list is ever revisited.

**The transcription is redundant** — two, and both are findings rather than slack. Testing
`show_dialog` **and** `set_n_passes` for `ExtendedPlugInFilter` where either alone would do:
no filter has one without the other, and the pair is kept because ij1's interface declares
both. And `:161`'s `previewing ? POINT_SELECTION : dialogOutputType` — §9's two-call sequence
makes the ternary redundant *on the macro path*, because the first call's answer is
overwritten by the second. It matters only in a live preview, which is unbuilt.

## 18. The measuring mistake this ticket made, and the control that would not have caught it

The reference's header documented `Interpreter.batchMode = true` across five paragraphs and
**the assignment was never written**. Eight groups of measurement ran with
`ImagePlus.show()`'s batch arm never taken: seventeen real `ImageWindow`s opened on the
desktop every run, `WindowManager.imageList` accumulated across rows, and the recorded output
titles came back `g8 Maxima-1` … `g8 Maxima-10` — a sequence that says nothing about the row
it is on.

`pfr-env.tsv` records `Interpreter.batchMode`. **Recording was not enough**: it is read at
the *end* of the run, so it would have published `false` beside every row measured under the
wrong regime, and been believed. The invariant is now **asserted** where it is established
and again before the files are written.

And the first version of that assertion fired on the wrong thing.
`WindowManager.getImageCount()` is `imageList.size() + Interpreter.getBatchModeImageCount()`
plus a `1` for a temp current image with neither (`WindowManager.java:133-139`) — so under
batch mode it counts the images that were deliberately *not* given windows. It reported two
windows where there were none. A check that fires on the wrong thing is worse than no check,
because its message names a cause; the guard reads `imageList` now, which is the window list
and nothing else.

---

Verification: whole suite green apart from two pre-existing `File ▸ Open Recent` popup-geometry
failures that fail identically on an unmodified tree (the recorded row width tracks the user's
remembered paths); `pfr_survey --compare` 1781 of 1781; `command_survey --check`,
`redaction_sweep --check` and `install_drift --check` clean.
