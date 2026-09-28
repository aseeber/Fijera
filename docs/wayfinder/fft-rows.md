# Five rows, and the silent one was the expensive one

`ij.plugin.FFT` backs five rows of `Process ▸ FFT` and
[#324](https://github.com/aseeber/PyFiji/issues/324) is the ticket for all five. Three of them
run as of that ticket, two refuse by name, and **the row the generated ticket body flagged as
the cheap one is one of the two that refuse**. That inversion is the finding; everything below
is how it was read.

No Fiji was launched and no reference was built. `docs/wayfinder/command-effects.tsv:316-323`
already held a measured cell for every one of the five, on both of ADR 0014's specimens, and
`tests/test_fft.py` compares PyFiji against those cells directly.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `FFT` | `fft` | specimen-dependent | `OK` | a 16x16 8-bit `FFT of s.tif`, `img.px=132896f8` (a), `76962490` (b) |
| `Inverse FFT` | `inverse` | invariant | `THREW` | `log=FFT: Frequency domain image required`, both specimens |
| `Redisplay Power Spectrum` | `redisplay` | invariant | `THREW` | the same line, both specimens |
| `FFT Options...` | `options` | invariant | `OK` | **empty** — `after` and `obs` are both `-` |
| `Swap Quadrants` | `swap` | specimen-dependent | `THREW` | `img.px=d3ad2131>4f892ae8` on a; `Swap Quadrants: Image must be square` on b |

Read from the top, that table looks like a class that owes a transform engine before it can
answer anything: `ij/process/FHT.java` is 662 lines and PyFiji has none of them. Read a second
time, three of the five outcomes are **the whole of what ij1 does** on any image PyFiji can
put in front of them:

* `Inverse FFT` and `Redisplay Power Spectrum` both end at `imp.getProperty("FHT")` answering
  null — `FFT.java:91-93` and `:451-453`, two copies of one `IJ.error`. That property has
  exactly **one** writer in the whole of ij1, `doForwardTransform`'s `:290`, so no image
  PyFiji can produce carries one. `tests/test_fft.py` asserts the count off `FFT.java` rather
  than arguing it.
* `Swap Quadrants` is four crops and four inserts (`:458-477`).

So the engine gates one row of five. The other four were the ticket's to answer, and three of
them do.

## 2. The swap agreed with the cell on the first run

`command_survey.precondition("a", …)` builds specimen a in PyFiji — 64x64x17 8-bit, selection
at `32,32,16,16` — and `command_survey.stack_digest` is the harness's own `stackDigest`, one
running SHA-256 over every slice in stack order. Driving `FFT().run("swap")` against it:

    before  d3ad2131      the left half of the cell's own `img.px=d3ad2131>4f892ae8`
    after   4f892ae8      the cell

Specimen b is 96x64, so `:69`'s `imp.getWidth()==imp.getHeight()` is false, `:73`'s titled
`IJ.error` runs, and the digest does not move: `95e1f19c` before and after, with
`log=Swap Quadrants: Image must be square`. Both halves matched with no adjustment.

**Two things the digest cannot say**, which is why `tests/test_fft.py` does not stop there.

*The selection survives.* ij1's `swapQuadrants` calls `ip.setRoi` four times and
`ip.resetRoi()` once, on the **processor**. ADR 0007 gave `Plane` no ROI and
`image_processor.crop(plane, rect)` takes its rectangle directly, so the pair collapses to one
call and there is nothing to reset — and the cell agrees, because `obs_a` is `img.px=…` and
nothing else. A transcription that had reached for `ImagePlus.roi` instead would have cleared
the selection and still got every pixel right.

*An odd width keeps its middle row and column.* `size = ip.getWidth()/2` is Java integer
division and `run`'s only guard is `width==height`, so a 5x5 image is a legal subject with
`size == 2`: the outer 4x4 moves and row 2 and column 2 stay. Nothing in ij1 says so — the
arithmetic is the only place it is written down, and specimen a is 64 wide so no cell in the
reference takes that arm. It is swept instead: nine sizes by four pixel types, against a
permutation rule spelled out in the test rather than imported from the module.

## 3. The dead `new FHT` on a row that runs

`swapQuadrants(ImageStack)` is three lines and the first is

    FHT fht = new FHT(new FloatProcessor(1, 1));       // :480

and `fht` is never read again. **A transcription that took that line literally would raise
`NotTranscribed` out of a row the reference measured as `OK`** — which is the usual defect of
this project inverted: `the-claim-and-the-row.md` collects refusals wider than the absence
behind them, and this would have been an absence transcribed into a row that does not reach
it.

It is harmless in ij1, and that is the other half of the argument rather than a hope:
`FHT(ImageProcessor)` is a `FloatProcessor` copy and a `resetRoi` (`FHT.java:46-49`) with no
power-of-two check in it at all — `powerOf2Size` is a separate method (`:57-61`) and nothing
on this path calls it. So a 1x1 `FloatProcessor` builds without complaint and the object is
discarded. `fft.swap_quadrants_stack` omits the line and `tests/test_fft.py` asserts both
directions: the constructor is in ij1's text, and the variable it binds appears nowhere else
in the method.

## 4. `FFT Options...`: every widget built, and the dialog still cannot be drawn

The ticket body's `silent` column said *1 of the 5 moved nothing on either specimen* and added
that this *may be cheaper than its row count suggests*. It is the opposite.

`showDialog` (`:485-524`) is `setInsets`, one `addMessage`, six `addCheckbox` calls and
`addHelp`. Every one of those is transcribed. Every answer it reads back is a
`getNextBoolean`. Clicking it raises:

    a Label spanning 2 columns needs 90px where they give 0px; GridBagLayout's
    column-growth pass is not transcribed because no measured ij1 dialog reaches it

ij1 gives **every** widget of a `GenericDialog` `gridwidth = 2` except a label/field pair
(`GenericDialog.java:558` for a checkbox, and `addMessage`'s own), and
`ij1/generic_dialog.arrange_grid` takes each column's width from *the widest single-column
cell in it*. A dialog with no `addNumericField`, `addStringField` or `addChoice` therefore has
no single-column cell at all, both columns come out 0 px wide, and the refusal fires on the
first spanning cell it reaches. **The refusal is a property of the dialog's shape, not of its
font**: a measurer that returns 0 for every string still leaves `setInsets(0, 20, 0)`'s 20 px
against a 0 px column, and `tests/test_fft.py` asserts that arm too.

`arrange_grid` raises rather than inventing a distribution rule, which is its own ruling and
not #324's to overturn: closing the gap wants a **measured** dialog geometry, and every dialog
[`dialog-position.md`](dialog-position.md) measures has fields in it.

### The claim this falsified, and the row that already owned it

`arrange_grid`'s docstring said *"Nothing measured reaches that — the button panel is 111 px
inside a 226 px span"*. It is false, and it was false before this ticket:
`overlay_commands._remove_existing_dialog` builds a `No Selection` dialog out of one message
and one checkbox (`overlay_commands.py:467-470`) and needs **279 px** where its columns give
0. That is `Image ▸ Overlay ▸ Add Selection...`, a row `overlay_commands.BUILT_LABELS` names
and whose own docstring says *"The row is still built"*.

#324 does not re-verdict it — that row is
[#288](https://github.com/aseeber/PyFiji/issues/288)'s — so the reading is written down
instead, in three places that fail if either half moves: the struck sentence in
`arrange_grid`, the corrected paragraph naming both rows, and
`tests/test_fft.py::test_add_selections_no_selection_dialog_reaches_the_same_absence`.

**The lesson is about the `silent` predicate and not about this dialog.** A `silent` cell says
the harness's arm moved nothing. `FFT Options...`' arm moved nothing because
`Macro.getOptions()` was non-null and every checkbox read false, so `iDoFFT` was false at
`:516` and `run` returned at `:56`. That is a fact about the harness's click, and it implies
nothing whatever about what the row costs.

## 5. Two names, and the second one's promise is a floor

| row | mechanism | why that name |
| --- | --- | --- |
| `FFT` | `ij.process.FHT` | `newFHT(ip)` at `:101` is the first absent collaborator on the path |
| `FFT Options...` | `GridBagLayout's column-growth pass` | the layout above, named for the pass because `java.awt.GridBagLayout` is not an ij1 class |

Three absences stand on the `fft` arm, in the order a click meets them: `GUI.
showCompositeAdvisory` (`:60-63`, composite images only, and `ij1/gui.py` has named it
*NOT TRANSCRIBED* since #29), `ij.process.FHT` (`:101`, every image), and
`ij.process.ImageStatistics` — twice, at `pad`'s `:348` for a padded border's fill value and
at `:289` for `ps.getStats().mean`, two statements after the window is shown.

So **`ij.process.FHT` landing does not turn this row green**, and the mechanism queue's
standing sentence — *one row here is one row that runs the day that mechanism lands* — is a
floor rather than a promise. `FFT`'s refusal sentence says the second absence out loud, and
`tests/test_fft.py` asserts both citations against `FFT.java`, because a sentence naming a
second gap is worth exactly as much as the citation under it.

### Corrected by [#352](https://github.com/aseeber/PyFiji/issues/352): the floor held, the
### reason did not, and the name is gone from the table

The prediction above came true — `ij.process.FHT` landing did not, by itself, turn the row
green. The stated cause was wrong by the time it was tested. #327 and #329 built
`ij1/image_statistics.py` in the interval, so when #352 transcribed the transform the `fft`
arm had **no absent mechanism left at all**, only untranscribed lines, and the row was built
in the same commit out of `pad` and `doForwardTransform`. `ij.process.FHT` then had no row
refusing on it and left `MECHANISM_NAMES` by that table's own rule, 35 names to 34, taking
`mechanism_reach.SITES`' key and six rows of `mechanism-reach.tsv` with it.

The half of the paragraph above that survives is the one worth keeping: *a sentence naming a
second gap is worth exactly as much as the citation under it* — and the citation under this
one stayed true of `FFT.java` while the conclusion drawn from it rotted, because nothing
refused on the second name and so nothing checked it. `docs/wayfinder/fft-invariant-rows.md`
§6.

`ij.process.ImageStatistics` is deliberately **not** in `command_survey.MECHANISM_NAMES`.
[#327](https://github.com/aseeber/PyFiji/issues/327) put that rule in words — a name in that
table with no row refusing on it *first* is dead vocabulary — and read the same class name off
`ij.plugin.filter.Analyzer` to find it was not the gate there either. Two tickets running have
now priced the statistics engine and neither could declare it, which is what a mechanism
sitting behind every other mechanism looks like from the queue.

## 6. Two things reproduced because they are ij1's, not PyFiji's

**A null dereference.** `doComplexInverseTransform`'s first statement is
`stack.getSliceLabel(1).equals("Real")` (`:540`) — the label is the *receiver*, and
`ImageStack.getSliceLabel` returns the stored `String`, which is null for a slice nothing
labelled. So opening two images as a stack and clicking `Inverse FFT` throws
`NullPointerException` in Fiji before the guard it looks like can return.
`ij1/new_image.py`'s ruling is that an `AttributeError` stands in for one, and `!=` on `None`
would not raise, so the comparison is spelled through the attribute Java's `.equals` needs.

**A static the row leaves behind.** The fork at `:486-492` and `:517-523` is guarded by
`IJ.isMacro()`, which is `macroRunning || Interpreter.getInstance()!=null`
(`IJ.java:440-442`) — and `Macro.setOptions` on a thread sets **neither**. So the reference's
own arm took the *interactive* fork of the statics while `GenericDialog` took the *macro* fork
of its own reads, and all five came back false. `displayFFT` starts **true** (`:29`), so one
scripted click leaves that Fiji session unable to show a `FFT of...` window at all. That is
[#222](https://github.com/aseeber/PyFiji/issues/222)'s shape measured on a sixth class, and
`fft.reset()` is what keeps it from leaking between tests.

## 7. What #324 left behind

* **The transform engine, and it is not priced at one row.** `FHT.transform` is a Fast Hartley
  transform over a square power-of-two float array; `getPowerSpectrum` is a log scale and a
  quadrant swap. Both are transcribable arithmetic with no absent collaborator, and behind
  them `ij.process.ImageStatistics` still gates `Process ▸ FFT ▸ FFT`. Three other classes
  behind `Process ▸ FFT` name `FHT` in their own source — `ij.plugin.filter.FFTFilter`,
  `ij.plugin.filter.FFTCustomFilter` and `ij.plugin.FFTMath` — so the engine is not one row's
  either way, and `command_survey.MECHANISM_NAMES`' own note on #327 records that *three other
  tickets* name the statistics engine as what stands between PyFiji and a measurement. The
  engine wants its own ticket, and it wants it ahead of the transform's.
* **`arrange_grid`'s column-growth pass**, which is now two rows' and needs a measured dialog
  geometry rather than a rule. `Image ▸ Overlay ▸ Add Selection...` is the row to re-verdict
  when it lands, and it is #288's.
* **`GUI.showCompositeAdvisory`**, unchanged since #29 and still the only absence on the `fft`
  arm that a composite image alone can reach.

## 8. The submenu's last `NotBuilt` row, and it is not this doc's

`fft10="Make Circular Selection...",ij.plugin.CircularRoiMaker` is the tenth props line of
this submenu and was the last one PyFiji showed without an answer.
[#355](https://github.com/aseeber/PyFiji/issues/355) answered it, and the answer is §4's
shape one row over rather than §1's: another `NeedsMechanism`, this time on
`GenericDialog.addSlider` — `java.awt.Scrollbar`, which
`docs/wayfinder/awt-peer-metrics.tsv` has no row for and `Rotate... ` and `Translate...`
already wait on.

**So `Process ▸ FFT` has nine rows, seven running and two in the mechanism queue**, and the
two are `FFT Options...` from §4 and this one. Neither is anybody's to build.

What makes the new row worth a pointer here rather than a line is that its refusal is the
**second** statement of its dialog and the first one is an unguarded `drawRoi()`: ij1 has
already replaced the user's selection when it reaches the widget PyFiji lacks. Every other
row in this tree that refuses at `addSlider` refuses before anything visible happens.
`docs/wayfinder/circular-roi-maker-rows.md` §1 is the ruling and this paragraph is the
pointer to it.
