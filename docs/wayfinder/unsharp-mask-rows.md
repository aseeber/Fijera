# `ij.plugin.filter.UnsharpMask` — one row, and it contains no filter

[#448](https://github.com/aseeber/PyFiji/issues/448). Measured by
`tools/unsharp_mask_reference.js` under `jjs -cp ij-1.54p.jar`, **no Fiji running, no file
opened and no dialog constructed** — 126 rows in `unsharp-mask-reference.tsv`, provenance in
`unsharp-mask-env.tsv`, compared cell for cell by
`.venv/Scripts/python.exe tools/unsharp_mask_survey.py --compare` and by
`tests/test_unsharp_mask.py`.

The row is `Process ▸ Filters ▸ Unsharp Mask...`, specimen-dependent, and its committed cell
is `docs/wayfinder/command-effects.tsv:331`: `OK` on both specimens with `img.px` moving and
`img.thr` going to `none`.

---

## 1. The class is ninety-nine lines and one of them is arithmetic

`UnsharpMask.java` has five methods. `setup` is `return flags`. `run` is one call. `showDialog`
is two numeric fields and a preview checkbox. `setNPasses` is a forward. What is left is
`sharpenFloat`, and past its call to `GaussianBlur` it is this:

    pixels[p] = (snapshotPixels[p] - weight*pixels[p])/(1f - weight);        # :56

So the sharpening is a blur this tree has had since [#87](https://github.com/aseeber/PyFiji/issues/87)
plus an affine combination of the blurred copy with the original. `1/(1-w)` is 2.5 at the
remembered weight of 0.6, which is why the filter *amplifies*: it adds a high-pass image and
rescales so that large structures keep the contrast they had.

**The blur is not the one the neighbouring row makes.** `:48` hard-codes an accuracy of
`0.01`, where `GaussianBlur.run` computes `0.0002` for a `FloatProcessor` and `0.002` for a
byte or colour one (`GaussianBlur.java:135-136`). *Unsharp Mask at sigma 1* and *Gaussian Blur
at sigma 1* are therefore different blurs, and every row of the `sharpen` group is measured at
`0.01` and no other number.

---

## 2. Why the oracle does not drive the dialog, and what that costs

Every reference in `fiji-locks.md`'s *neither* bucket before this one suppresses the dialog it
passes on the way — rename the thread, install an options string, and
`GenericDialog.showDialog:1509-1512` disposes instead of showing. This one does not construct
one at all, and the reason is that two of the three things behind it are reachable without it:

* the remembered defaults are `private static double sigma = 1.0` and `weight = 0.6`
  (`:20-21`), read off the fields by reflection — the `statics` group;
* the pre-1.38u rule is `String` and `double` work on either side of the dialog rather than
  through it: `options.replaceAll("gaussian=", "radius=")` at `:66` and `sigma /= 2.5` at
  `:79` — the `macro` group.

The third is `dialogItemChanged`, which reads two numbers off a live `GenericDialog`. It is
**not measured**, and `tests/test_unsharp_mask.py` pins its predicate against the pinned 1.54p
source text instead, saying in as many words that it is a reading rather than a measurement.
That is the honest answer for a class whose dialog holds two numeric fields and nothing else,
and it is the first time this bucket has answered *"what about the window"* with a named gap
instead of a suppression.

The env table's `prefs.loaded` is `false`, and on this oracle that is load-bearing twice over:
everything below the row reaches `GaussianBlur.blur1Direction`, which reads `Prefs.getThreads()`
at `GaussianBlur.java:277`. A run that had loaded this desktop's `IJ_Prefs.txt` would have
measured the team's thread count in all 126 rows without saying so.

---

## 3. The snapshot is a field in ij1 and a parameter here, and this row is the first to read it

`:51` is `fp.getSnapshotPixels()`. In ij1 the snapshot lives on the processor, so
`PlugInFilterRunner.java:252`'s `fp.snapshot()` and this read are one object seen twice.

[ADR 0007](../adr/0007-image-data-model.md) made `Plane` a frozen value with no snapshot field,
so `plugin_filter_runner` threads the array through `run(plane, *, roi, mask, snapshot)`. In
its `CONVERT_TO_FLOAT` arm it was **taking the snapshot and discarding it**:

    fp, _ = image_processor.snapshot(fp)          # the copy, thrown away
    returned = self._call(fp, roi_rect, mask, None)

That was invisible for as long as it was because `ij.plugin.filter.Convolver` is the only other
transcribed filter setting `CONVERT_TO_FLOAT`, and it refuses above the read. **This row is the
first line in the tree to ask for the array, and asking for it is what found the discard.**

`tests/test_unsharp_mask.py::test_the_runner_hands_the_filter_the_snapshot_it_takes_in_the_float_arm`
asserts on what the filter was *given* rather than on what came out, because a re-broken runner
would make `sharpen_float` raise and the failure would read as a crash rather than as a dropped
argument.

---

## 4. `hasRoi` tests the height and never the width, and that decides who snapshots

`sharpenFloat` builds its own `GaussianBlur` at `:47`, so `calledAsPlugin` is false and
`blurGaussian:177-179` takes a snapshot whenever `hasRoi`. And `hasRoi` is

    ip.getRoi().height != ip.getHeight() && sigmaX > 0 && sigmaY > 0     # :177

— the **height** only. So with no snapshot supplied from outside:

| roi | shape | what happens |
| --- | --- | --- |
| `inner` (3,2,7,6) | shorter than the image | the blur snapshots; `:51` reads the blur's copy |
| `point` (9,8,1,1) | shorter than the image | same |
| `column` (4,0,5,24) | **full height**, five columns wide | nothing snapshots; `:51` throws |

Measured: the `roi` group's `filter` state has one `THREW` and it is `column`. The two arms
agree on the pixels wherever both exist, because the blur's snapshot is taken before it blurs
anything and so holds the same values a caller's would.

This is why `unsharp_mask.sharpen_float` evaluates `blurGaussian`'s own condition one frame up
rather than reading a field back off a processor — the hoist is the one structural difference
from ij1 in the method, and it is cited with its line number so the two cannot drift silently.

The `nosnap` group is the same question with no roi at all: all four float specimens throw.
**That is what `PlugInFilter.SNAPSHOT` buys** — without it the filter does not compute something
subtly wrong, it does not compute.

---

## 5. One cell, two lines, and a bit of the flag word picks which

`command-effects.tsv:331` clears the image's threshold on both specimens. Every arm of this row
reaches a `setPixels(int, FloatProcessor)` whose trailing `setMinAndMax` clears the minimum
threshold (`ByteProcessor.java:471`, `ShortProcessor.java:276`, `FloatProcessor.java:132`;
`ColorProcessor` has no `setMinAndMax` at all). The question is whose processor it lands on:

* **8-bit, 16-bit, RGB** — `convertToFloat` is true, so the blur's `setPixels` clears a
  throwaway `FloatProcessor` and the one that reaches the image is
  `PlugInFilterRunner.java:260`'s. In this port that is `plugin_filter_runner`'s assignment.
* **32-bit** — `convertToFloat` is `(flags&CONVERT_TO_FLOAT)!=0 && !(ip instanceof FloatProcessor)`
  (`:241`), so the filter is handed the image's own processor and the blur's `setPixels` is the
  only one there is. In this port that is `unsharp_mask.UnsharpMask.run`'s assignment.

The `runner` group sets a threshold before the four lines and reads `getMinThreshold()` after,
on both arms, so this is a measurement rather than an inference. All six rows read `none`.

`gaussian_blur.GaussianBlur.run` reaches the same observable from the other side, on all four
types, because `Gaussian Blur...` declares no `CONVERT_TO_FLOAT` and filters the image's own
processor. **Two adjacent rows, one cell, two different lines.**

---

## 6. Only one of the two identities survives float32, and it is not the obvious one

The algebra of `(s - w*b)/(1-w)` gives two ways to get the input back:

* **`weight == 0`** — `(s - 0)/1`. Exact: a multiply by zero, a subtract of zero and a divide
  by one are exact in IEEE 754 for every finite operand. **Both rows return the input's digest.**
* **`sigma == 0`** — `blurFloat` skips both directions (`:206`, `:209`), so the blurred copy
  *is* the input and `(s - w*s)/(1-w)` is `s` in the reals. **Seven of its eight rows do not
  return the input**, because `0.6f*s` rounds, `s - that` rounds and `/0.4f` rounds. The one
  that agrees is `impulse32` at the default weight, by rounding luck on a specimen of 100s and
  zeros.

The `flat32` control says the same thing from the other side: a constant image is not recovered
at any positive sigma, because a float32 Gaussian of a constant is not that constant.

This is why `unsharp_mask._ieee_combine` spells the three temporaries out instead of writing one
expression. A float64 intermediate would round once rather than three times and would **pass**
the identity ij1 fails.

`weight == 1` is the other edge: the divisor is a float zero, which IEEE 754 answers with
infinities and NaNs rather than an exception. `sharpenFloat` clamps nothing — the clamp into
`[0, 0.99]` is at `showDialog:71-72`, above the dialog and not on this path.

---

## 7. What this row cost, against the row beside it

`Process ▸ Subtract Background...` ([#411](https://github.com/aseeber/PyFiji/issues/411)) is in
the same submenu, is also an `ExtendedPlugInFilter`, and cost 1,441 lines of module, 3,105
reference cells and a 6,856-colour sweep — because `BackgroundSubtracter` declares
`DOES_ALL|FINAL_PROCESSING|KEEP_PREVIEW|PARALLELIZE_STACKS` and handles RGB itself, reaching
`java.awt.Color.RGBtoHSB` for which this JRE ships no source.

`UnsharpMask` declares `CONVERT_TO_FLOAT` and therefore never sees a `ColorProcessor` at all.
Its module has no `raise NotTranscribed` in it — the only `port_barrier.MODULES` increment in
that tool's recorded history with none, so `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` both hold
while `MODULES` moves, which is the one combination the three pins had not yet shown.

(`1,441` and `3,105` are read off `wc -l src/pyfiji/ij1/background_subtracter.py` and
`docs/wayfinder/background-subtracter-reference.tsv`'s row count; they are hand counts of
another ticket's artefacts and will go stale if that module is edited.)

**One bit of the flag word is the whole difference in what the two rows cost.**

---

## 8. The named gap this landing did not close

`plugin_filter_runner._write_back:756-758` copies a filter's pixels into the `ImagePlus`'s plane
view and **not** its display range. ADR 0007's `Plane` is a value object and the range lives on
the image's LUT; ij1 has no such seam, because its processor *is* the image's.

It shows on exactly the two 32-bit `runner` rows, where ij1 reports the **pre-blur** range that
`ip.snapshot()` fixed (`FloatProcessor.java:243-251`) and this port re-scans the sharpened
pixels instead. The other four agree by arithmetic rather than by luck being fixed: an 8-bit
range is `ByteProcessor`'s 0..255 field initialisers, RGB's is `ColorProcessor`'s, and `imp16`'s
input already spans its type.

`unsharp_mask_survey.RUNNER_RANGE_RULE` excuses the column and
`tests/test_unsharp_mask.py::test_the_display_range_the_runner_does_not_write_back_is_a_named_gap_with_ij1s_values`
spells out both of ij1's values, so **the day `_write_back` carries a range that test fails and
says to delete the rule**. It is not this row's to fix: routing the display range through the
write-back would change what all 71 filter rows report, and the class whose one line of
arithmetic is the subject here is the wrong place to decide that.
