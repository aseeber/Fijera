# One row, and the engine under it had only ever been graded through an 8-bit log scale

`ij.plugin.filter.FFTFilter` backs one row — `Process ▸ FFT ▸ Bandpass Filter...` — and
[#414](https://github.com/aseeber/PyFiji/issues/414) is its ticket. The row runs. The evidence
is `docs/wayfinder/fft-filter-reference.tsv`: 293 rows measured by
`tools/fft_filter_reference.js` under `jjs -cp ij-1.54p.jar` with no Fiji, no file opened and
no window shown, and 1,391 compared cells of which **none disagree**.

The interesting part of the ticket is not the row.

## 1. The transform engine had one measured cell and it was 8-bit

`ij1/fht.py` is 922 lines of Fast Hartley transform and it landed with
[#352](https://github.com/aseeber/PyFiji/issues/352). Exactly one measured cell has stood
behind it since: `command-effects.tsv:316`, `Process ▸ FFT ▸ FFT`, which
`tests/test_fft.py::test_the_forward_row_runs_and_its_digest_is_the_cell_a_running_fiji_recorded`
compares digest for digest. That cell is a **16×16 8-bit power spectrum** — a log scale and a
quadrant swap over a 64×64 transform, 256 grey levels, forward only.

[`fft-invariant-rows.md`](fft-invariant-rows.md)'s *What is left* named the gap that leaves, in
as many words: whether `makeSinCosTables`' tables agree with ij1's **entry for entry**, rather
than agreeing after an 8-bit log scaling has quantised the difference away. And
`inverseTransform` had never been reached by anything at all — `Inverse FFT` refuses on an
absent property, and #352's own row (`command-effects.tsv:321`) is `THREW` on a guard in
`getFilter` eleven statements above its first `transform()`.

The `filter` group is 208 rows and every one of them is a forward transform, a filter bank and
an inverse transform, digested byte for byte at **float** precision. They agreed on the first
run. What #352 wrote was right; what is new is that something says so with no log scale in
between.

Two things fell out of *asking*, and neither is in this class:

| where | what was wrong | what said so |
| --- | --- | --- |
| `float_processor.find_min_and_max` | `finite.max()` for `if (value>max)` — a tie between `-0.0` and `+0.0` went the wrong way | the four `bank`/`tol100` rows, where ij1 answers `-0.0` |
| `ImagePlus.reset_min_and_max` | cleared the display range and not the threshold | `command-effects.tsv:320`'s `img.thr=51-199>none` |

Both are shared modules that this ticket had no business touching until the reference asked a
question only they could answer. The second one is the sharper of the two: **it is a watched
term of the row's own measured cell, and the cell has been in the tree since #86.** Nothing
read it against a row that reaches `ip.resetMinAndMax()` until now, because no earlier row did.

## 2. The row is a fixed point on any flat region, and one index says why

`filterLargeSmall`'s loops start at `j=1` and `col=1`, and its three meeting points are
`maxN/2`, `rowmid` and `maxN/2 + rowmid`. **Index 0 is never written.** The zero-frequency term
passes through the filter bank untouched, so a region whose pixels are all equal — whose whole
transform is one coefficient at index 0 — inverse-transforms back to itself exactly.

Thirteen of the 208 `filter` rows are `out_md5 == in_md5` for that reason, and which thirteen is
decided by the *tail* rather than by the transform:

* with **Autoscale after filtering** clear, a flat region comes back bit-identical;
* with it set, it does not — `ContrastEnhancer.stretchHistogram` is handed a zero-width range
  and `convertToByte(true)` then divides by it.

So *"a bandpass filter does nothing to a flat image"* is true of this class only when the first
checkbox is clear. `tests/test_fft_filter.py` drives a delta-at-DC over zeros at four transform
sizes and eight parameter sets and asserts that exactly one pixel is non-zero afterwards.

## 3. `saturate` separates nothing here, and that needed its own group

`default` and `nosat` give the same output digest on **all 26** of the `filter` group's
specimen-and-rectangle keys. A parameter that never changes an output cannot be shown by that
table to be reached at all, so the `scale` group drives
`ContrastEnhancer.stretchHistogram(imp2, saturate?1.0:0.0)` on an input with an outlier in it,
where the two thresholds land on different histogram bins.

It separates at three transform sizes of four. The fourth is the useful one:
`getMinAndMax` computes `threshold = (int)(pixelCount*saturated/200.0)`, and 64 pixels over 200
is **0** in integer arithmetic — so on an 8×8 input `saturated=1.0` and `saturated=0.0` are
the same request. A specimen set of small images alone would have reported the parameter dead.

The `filter` group's identity is therefore a fact about bandpass output, which is smooth, and
not about the call.

## 4. `FloatProcessor.getMin()` rescans, and ADR 0007's `Plane` is that behaviour exactly

The `bank` group's `range` column was written expecting a divergence.
`new FloatProcessor(w, h, pixels, null)` ends in `findMinAndMax()`, so the obvious reading is
that a range is *stored* there — and `filterLargeSmall` then mutates the array without touching
it, which would make `getMin()` afterwards the range of the **input**. ADR 0007's `Plane`
derives its range from the pixels on every read and has nowhere to keep a stale one.

The first `--compare` run said otherwise on all 32 rows. ij1's max is the *post*-filter max, and
on the eight `tol100` rows it is `-0.0`, which no pre-filter array contains. So the guard on
`FloatProcessor.getMin()` is `fixedScale || !minMaxSet`, and the constructor's `findMinAndMax()`
sets `min`/`max` without setting `minMaxSet`: **a float processor that has never been through
`setMinAndMax` rescans on every read.** That is `Plane`'s rule, and this is the first thing in
the tree to say so.

The processors that *do* store a range are the ones something called `setMinAndMax` on, and
`createProcessor` is the one that matters here — which is why the `tile` group's ranges are the
**source's** on both sides and agreed from the first run.

## 5. `-0.0` is a measurement and not a curiosity

ij1's `findMinAndMax` is `if (value<min) min=value; else if (value>max) max=value;` — both
comparisons strict. `+0.0 > -0.0` is false in Java, so a scan that meets `-0.0` before `+0.0`
ends with `max = -0.0` and the sign survives into the display range. `numpy.ndarray.max` has no
such rule; `finite[argmax]` does, because numpy returns the **first** index attaining the
maximum and reaches it by the same `>`.

The specimen that found it is `tol100`: `toleranceDia = 100` makes `sharpness` zero, every
`Math.exp(-k*0)` is 1, every `(1 - factStripes)` is 0, and the bank multiplies the entire
transform by zero except index 0. What is left is one value and a grid of signed zeros — which
is the only input that can tell the two rules apart, and it arrived from a parameter chosen for
a different reason.

## 6. What the row refuses, and it is the arm `Custom Filter...` refuses too

24-bit. `filter:65` is `((ColorProcessor)ip2).getBrightness()` and `:137` is
`((ColorProcessor)ip).setBrightness((FloatProcessor)ip2)` — a pair `ij1/color_processor.py` does
not have. Both sites raise `NotTranscribed` through one `_refuse`, the label stays built, and
the click runs on 8-bit, 16-bit and 32-bit.

Forty of the 208 `filter` rows are PyFiji refusals and **every one of them is the `rgb`
specimen** — eight parameter sets by five rectangles, which is the whole of that specimen's
share of the table. So the refusal is complete on the depth it names and absent everywhere else,
which is what makes it a mechanism rather than a gap in a transcription. ij1 answered all forty,
so what is missing is priced.

`command-effects.tsv:320` is `OK` on both measured specimens — 8-bit and 16-bit — so **neither
cell reaches the refusal**. A `MENU_GAPS` entry would have refused the click at the door and
made both cells unreachable, which is #428's finding one submenu over and the reason the
refusal lives inside a `MENU_ROWS` entry.

## 7. What the reference will not do

`filterLargeSmall:400-404` ends `new ImagePlus("Filter", f).show()` when `displayFilter` is set
**and** `slice==1`. That is a window on somebody's desktop, and
`tools/fft_filter_reference.js` is in `fiji-locks.md`'s *neither* bucket — it would leave that
bucket the moment the branch ran. So the static is never set true there, `--measure` refuses a
table whose `displayFilter.set` cell is anything but `false`, and the branch is asserted in
`tests/test_fft_filter.py` instead, with `ImagePlus.show` recorded rather than performed.

Two things about it are readable without running it and both are asserted: the guard is
`slice==1` as well as the static, so a stack shows **one** filter window and not one per slice;
and what it shows is the `filter` array — the accumulated multiplier, which `filterLargeSmall`
maintains in step and otherwise never reads — and not the transform.

This is the one place in the row where the test is the evidence and the reference is
deliberately silent. It is the second instrument to decline a call for a reason of its own after
#428's box size of `0`, and the reasons are different in kind: that one would not have returned,
and this one would have been seen.

## 8. A hand-written list of absent methods was wrong in three of six names

`ij1/fft_filter.py` carried `NOT_TRANSCRIBED_HERE` from #352 until this ticket — a tuple naming
what the file had not transcribed:

    "setup", "run", "showDialog", "filterLargeSmall", "setSignedDouble", "makeFilter"

`FFTFilter` declares seven methods. **Three of those six are not among them**: `showDialog`,
`setSignedDouble` and `makeFilter` do not exist in this class. And the tuple missed `filter`,
`showStatus` and `showBandpassDialog` — three of the four it was supposed to be about.

Nothing read it, so nothing could say. It is the same failure `CLAUDE.md`'s own running total
keeps recording one level up: *a number is only as fresh as the thing that last produced it, and
a sentence is never that thing.* The repair is the same one — derive it. The reference's
`statics` group is now `getDeclaredMethods()` sorted, one row per method,
`fft_filter_survey.METHOD_MAP` is the claim, and `tests/test_fft_filter.py` is the reader.

`filterIndex` (`:23`) is the other half of the same lesson and the opposite shape: a `private
static int` that is **declared and read nowhere in the class**. It is transcribed as
`fft_filter.FILTER_INDEX` so the `statics` group has a PyFiji side to compare, and the test
asserts the class file contains the name exactly once.

## 9. A module can back no row for six landings

`ij1/fft_filter.py` has been in the package since #352 holding `tileMirror` and nothing else,
with no `MENU_ROWS` and no `MENU_GAPS` — which `executer._register_module` reads as registering
nothing. So `Bandpass Filter...` classified `NotBuilt` against a class the tree already had a
third of, and `port_barrier.MODULES` counted the file the whole time.

#339 found that *a row can be answered with no module at all*. This is the same seam from the
other side, and neither direction is visible in any count the tree keeps.

`tileMirror` itself had never been measured: it was written for `FFTCustomFilter`, whose cell
stops eleven statements above it. The `tile` group's 18 rows are its first evidence, and they
found one thing — **ij1's `tileMirror` reads its rectangle off the processor** (`:169` is
`ip.crop()`), so the tile is the *selection* and not the image. `fft_custom_filter.new_fht` calls
it without a rectangle, which is faithful only for an image with no selection; that is written
down in `tile_mirror`'s docstring rather than fixed here, because it is #352's row and its cell
never reaches the call.

## 10. What `--compare` costs and what it grades

    .venv/Scripts/python.exe tools/fft_filter_survey.py --write-synth
    .venv/Scripts/python.exe tools/fft_filter_survey.py --measure      # jjs, neither lock
    .venv/Scripts/python.exe tools/fft_filter_survey.py --compare

293 rows, 1,391 cells, 0 disagree, 40 rows refused and every one of them 24-bit.

The reference grades `filter(ImageProcessor)` by reflection with the statics set by hand.
`tests/test_fft_filter.py` §2 grades something else and it is the destination oracle: a real
click, `Executer` → `PlugInFilterRunner` → `setup` → `GenericDialog`'s macro fork → `run` →
`FHT` → the bank → `ContrastEnhancer` → `copyBits` → the write-back, against
`command-effects.tsv:320`'s two cells. Both specimens reproduce every watched term — `img.px`,
`img.thr` on both, and `img.dmin`/`img.dmax` on the 16-bit one.

**The options string is what picks the arm.** `tools/command_effects.js` gives every row
`path=<tmp>/o.tif`, and `getNextBoolean` answers `isMatch(options, key+" ")` while discarding
the widget's state (`GenericDialog.java:1340-1354`) — so **every checkbox of that run read
false**. The measured cell is the autoscale-**off** arm, which is the reference's `noscale`
parameter set. A test that drove `recorded-macros.tsv`'s string instead would be grading a
different arm and would disagree by a whole `ContrastEnhancer`.
