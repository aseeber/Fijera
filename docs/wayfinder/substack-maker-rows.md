# `ij.plugin.SubstackMaker` — two rows, one click, and a cell that measures the parser failing

[#393](https://github.com/aseeber/PyFiji/issues/393). `ij.plugin.SubstackMaker` backs two
rows in two submenus and nothing else:

| row | props | tier | outcome | cell |
| --- | --- | --- | --- | --- |
| `Image ▸ Stacks ▸ Tools  ▸ Make Substack...` | `IJ_Props.txt:176` `tools_06` | invariant | `THREW` | `command-effects.tsv:201` |
| `Image ▸ Hyperstacks ▸ Make Subset...` | `IJ_Props.txt:189` `hyperstacks05` | invariant | `THREW` | `command-effects.tsv:212` |

Both props entries are a **bare class name**, so both arguments are `""` and `run` never
reads `arg`. The transcription is `src/pyfiji/ij1/substack_maker.py`; the evidence is
`tests/test_substack_maker.py`.

The short version, and each half has its own section below:

1. **The two rows are one click** and three tables say so, the third in a second JVM.
2. **Both committed cells are the parse failing**, and no options string the reference could
   have passed would have made them anything else.
3. **The command's own work is ungraded by any cell** — `stackList` and `stackRange` are
   transcribed against ij1's source and tested here.
4. **Both rows are built, and both refuse two arms**: one named in this module, one two files
   away, and the second stops every windowed click.
5. **`Make Subset...` refuses on exactly the images its submenu is named for.**
6. **`duplicator.create_image_plus` had the wrong axis** and nothing could see it until a
   caller arrived that does not overwrite the answer.

---

## 1. Two rows that are the same click, and three instruments say so

`command-effects.tsv:201` and `:212` carry identical `pre_a`, `pre_b`, `outcome_a`,
`outcome_b`, `after_a`, `after_b`, `obs_a` and `obs_b`. The after-side is one string on both
specimens for both rows:

    wins=Results|Log; log=Substack Maker: Invalid input string:   \n   \n   "" \n ;
    threw=java.lang.RuntimeException: Macro canceled

`cell-reproducibility.tsv:201` and `:212` then give both rows **one** `run_one_digest`,
`cecdad65557b88e0`. That digest is `sha256(outcome + NUL + obs)` truncated, so two rows
sharing one is the **whole observable** agreeing rather than the three keys the cell names —
and it was taken in a second JVM, so the identity is not an artefact of one sweep.

`ij.plugin.StackReverser` ([#391](https://github.com/aseeber/PyFiji/issues/391)) is the
standing precedent for one class answering two menu paths at one argument, and #370's
`ij.plugin.HyperStackMaker` is the other. What this one adds is the witness: #391 read the
identity off `command-effects.tsv` and confirmed it with a fingerprint; here the fingerprint
is the *only* thing that could have said so, because every term of both cells is a log line
and an exception and none of the 29 keys `command_survey.PRODUCED` answers is in either.

`test_the_two_rows_cells_are_identical_and_three_instruments_say_so` asserts this from the
tables' side, before anything is driven, because it is the premise one module with one `run`
rests on — ADR 0014:149-151's rule for cross-*specimen* identity, applied to cross-*row*.

## 2. Both cells are the parse failing, and the reference could not have measured anything else

The chain is four statements long and no part of it is this class's arithmetic:

1. `command_effects.js:2333` calls `IJ.redirectErrorMessages(true)` and `:2334` runs the row
   with `OPTIONS = "path=<tmp>/o.tif"` (`:517`).
2. `Macro.getOptions()` answers, so `showDialog:144`'s `isMacro` is true and the
   `GenericDialog` built at `:153` takes its macro arm — `dispose()` and no window
   (`GenericDialog.java:1509-1512`).
3. `getNextString()` for `Slices:` finds no `slices=` key in the options and returns the
   field's **own default**, which `:156` ships as `""`.
4. `makeSubstack("")` reaches `Integer.valueOf("")` at `:127`; the `catch (Exception e)` at
   `:133` turns it into `IJ.error("Substack Maker", "Invalid input string:  \n \n  \"\"")`.

The throw is then **one frame above the command**. `IJ.error`'s non-null title sets
`Macro.abort` (`IJ.java:843`, `:852-853`) and `Macro.abort()` raises only on a thread whose
name ends `Macro$` (`Macro.java:71-78`) — the harness's ends `Run$_`. What raises is
`IJ.run`'s own `testAbort()` at `IJ.java:329`, calling `IJ.abort` at `:2477-2480`, which
throws `RuntimeException(Macro.MACRO_CANCELED)` because the ImageJ window exists. So the
`threw=` term belongs to the door the reference used and not to `SubstackMaker`, which is why
`tests/test_substack_maker.py` asserts it as `macro.aborted()` rather than as an exception.

**And there is no options string that would have made this cell anything else.** The macro
fork's reference arm reads every absent key back as the widget's own text
(`docs/wayfinder/the-macro-fork.md`), this dialog's one text field ships empty, and
`Integer.valueOf("")` throws. `macro-fork.tsv:201`/`:212` file both rows as
`checkbox+get-options` with three sites — `showDialog:143`, `:157`, `:158` — and verdict
`refused`. The `Slices:` field is not a fourth site, because an absent key is not a fork.

### The cell cannot be serialised, and there is no remainder

`command_survey.PRODUCED` is the 29 of 42 keys PyFiji has state for. These cells name three
it does not: `wins` (a Log window appeared), `log` (the Log's text) and `threw`, which is not
in `OBSERVABLE_KEYS` at all. So `cs.observable` raises `Unmeasured` — the property it exists
for — and **every other cell this repository has graded that way had produced keys left
over**. `tests/test_converter_rows.py`'s five refusal cells had `undo`, `img.roi` and
`img.thr`; these have none.

That makes the assertion the other shape, and the stronger one. The cell's *silence* is its
whole content, so `test_the_row_moves_nothing_the_reference_can_see` compares a full
`snapshot()` before against a full `snapshot()` after and requires that **not one** of the 29
moved. The three named terms are then asserted from the live state:

| term | asserted as | what it rests on |
| --- | --- | --- |
| `log=` | rebuilt from `SubstackMaker.java:135`'s format string | `command_effects.js:1597-1602` |
| `threw=` | `macro.aborted()` | `IJ.java:843,852-853` + `:329,2477-2480` |
| `wins=Results\|Log` | `len(IJ.logs) == 1` | `IJ.java:846`'s redirect arm |

**The three spaces are the part worth checking.** ij1's message is
`"Invalid input string:  \n \n  \"\""` — two spaces, newline, one space, newline, two
spaces — and `command_effects.js`'s `replace(/[\r\n]+/g, " \\n ")` matches each newline
alone, because a space breaks the run. Each becomes ` \n `, the literal spaces add to the
ones the replacement brings, and the recorded value is `:   \n   \n   "" \n `. A
transcription that had written a blank line instead of *newline, space, newline* comes out
with two spaces where the cell has three, and `recorded_log()` is the function that says so.

## 3. The command's own work is ungraded by any committed cell

`stackList` (`:181-220`) and `stackRange` (`:223-264`) are where this class extracts slices,
and no cell of `command-effects.tsv` reaches either. That is structural, per §2, and not an
oversight of the sweep — so the two methods are held to ADR 0014's tier-1 bar instead: read
off ij1's source, cited line by line, and tested on stacks built in `tests/test_substack_maker.py`.
Four things came out of the reading that a reader of the class would not expect, and each is
a test:

* **The list keeps the order of listing.** ij1's class comment says *"in the order of listing
  or range"* and `7,9,2` is the input that separates it from a sorted implementation.
* **`indexOf("-")>=1` and not `>=0`**, so a leading minus is not a range: `-5` falls to the
  **list** parser, parses as `-5`, and dies asking the stack for slice -5. One error message,
  two causes — and `1-99` on a 17-slice stack is a third, reported as a parse error about a
  string that parsed perfectly, after 17 crops have been built and thrown away.
* **The message quotes the remainder, not what was typed.** `:124` reassigns the `userInput`
  **parameter** as the list parser consumes it, so `7,9,x` reports *Invalid input string:
  "x"* and `7,x,9` reports *"x,9"*. The range arm reads into two new locals at `:95-96` and
  does not. Neither committed cell shows it, both having been driven with a string that has
  no comma in it.
* **`2--3` fails silently.** It is a range; `rngEnd` is `"-3"`; its own `indexOf("-")` is
  **0**, which `:101`'s `>=1` rejects, so there is no increment and `last` is -3. The loop
  never turns, `stack2` stays null, and `run:47`'s `imp2!=null` swallows the null. No
  substack, no error, no log line — the one input in this grammar that says nothing.

### Two near-duplicate methods that differ in four places

`stackList` and `stackRange` are not one method with a flag, because `makeSubstack:93`'s
`indexOf("-")` forks before either is called. They differ here:

| | `stackList` | `stackRange` |
| --- | --- | --- |
| the slice number | `numList[i]-j` (`:190`) | `i-j` (`:234`) |
| the crop | guarded by `!methodCall \|\| !delete` (`:194`) | unconditional (`:238`) |
| progress | none | `stack.size()>400 \|\| isVirtual()` (`:230`) |
| calibration | none | `setCalibration` (`:260`) |

**The second row is the sharp one.** `SubstackMaker.run(imp, "delete 2-4")` and
`SubstackMaker.run(imp, "delete 2,3,4")` name the same three slices by two spellings, and
only the list arm reaches the guard — which is false for a static `delete` call, so the
source's own full-size planes are handed over uncropped while the range arm crops to the
selection. Same input, two sizes, decided by which parser the string went through.

The fourth row is text and not effect: `createImagePlus` has already copied the calibration
(`ImagePlus.java:2649-2666`), so both methods end calibrated and only one says so. Preserved
rather than smoothed, because a reader comparing the two should see ij1's shape.

**`j` assumes an ascending list.** It counts the slices already removed, so `3,5,7` with
*Delete* ticked removes exactly 3, 5 and 7 — while `7,9,2` removes 7 and 9 and then asks for
slice `2-2`, which is slice **0**, which `deleteSlice` rejects. The run ends in *Invalid
input string* with two slices already gone and no substack built. ij1 does not sort, so that
is what a user gets.

## 4. Both rows are built, and both refuse two arms

The two refusals sit at very different distances from a user and only one of them is this
module's own raise.

**`run:38` — `ij.plugin.SubHyperstackMaker`.** Every hyperstack and every composite is handed
to a second `PlugIn` with its own three-field *Subhyperstack Maker* dialog (`:37-47`), its own
list parser (`parseList`, `:143-183` — a different grammar from `SubstackMaker`'s, splitting
on `\s*,\s*` and reading each token's two dashes separately) and its own per-channel LUT and
display-range copy (`:115-131`). That is a class this ticket would have had to transcribe
rather than a statement it leaves out, and no committed cell reaches it — neither of ADR
0014's specimens is a hyperstack or a composite.
`substack_maker.SUBHYPERSTACK_MAKER_ABSENT` is the sentence.

**`:155` — `ij.gui.MultiLineLabel`, and this one stops every windowed click.** The message at
`:155` carries a newline, so `addMessage` builds a `MultiLineLabel`
(`GenericDialog.java:794-795`) — a `Canvas` whose height is its own line count — and
`generic_dialog.layout` refuses by name, **before** `show_listener` is consulted. So a click
loads the statics at `:150-151` and can never reach the store at `:168-171`.

Both rows are nevertheless `runs` rather than `NeedsMechanism`, and the precedent is not
argued from: `ij.plugin.ZProjector`'s windowed arm refuses on the same class for the same
reason (`z_projector.LUT_MESSAGE`, two newlines) and `z_projector.MENU_ROWS` declares no gap;
`ij.plugin.LutApplier` is the second customer. This class is the third, so
`ij.gui.MultiLineLabel` gains a customer rather than `command_survey.MECHANISM_NAMES` gaining
a 35th entry — it is in none of the 34 today, because no row is declared against it.

**Where that meets #317's ruling.** That ticket wrote down *"the verdict for a row whose
dialog cannot be laid out is `NeedsMechanism`, even when its cell is reproducible"*, and
`Reduce Dimensionality...` is the case: its dialog refuses **and** its measured cell is an
error, so the row cannot work on any image. This class's macro arm does the command's whole
work — `slices=2-4` builds and shows the substack — so refusing the rows outright would turn
away the one arm that works and the two cells that are reproduced. The ruling holds and its
boundary is where the macro arm goes.

## 5. `Make Subset...` refuses on exactly the images its submenu is named for

`IJ_Props.txt:189` binds `Image ▸ Hyperstacks ▸ Make Subset...` to `ij.plugin.SubstackMaker`,
and `SubstackMaker.run:37-39` hands every hyperstack and every composite to
`SubHyperstackMaker`. So the row whose label describes the *second* class is registered
against the *first*, and the only images it was put in that submenu for are the ones
`run:37` turns away.

That is the reachability half, and it is derived rather than asserted:
`test_a_hyperstack_refuses_and_names_the_class_it_wants` drives the refusal through
`IJ.create_hyper_stack` (`IJ.java:2367`), which is a door the tree really has, and
`test_the_refusal_is_reached_by_either_row_and_by_the_composite_half_too` reaches it again
through `composite_image.wrap` for the `||`'s other half — a single-channel composite is
composite and not a hyperstack (`ImagePlus.java:3107-3109` against `:1296-1308`), so the
disjunction is doing work rather than repeating itself.

**This is the nearest a refusal here has been to a user since #316.**
`stack_reverser.COMPOSITE_SETUP_ABSENT` sits on a branch no door in the tree can build an
image for; `Color Threshold...` sits on every RGB image; this one sits on every image its own
submenu is about. Building both rows is still right — `Make Subset...` on a plain stack does
the work, and both committed cells are taken on a plain stack — but the row's label is a
promise the port does not yet keep, and this paragraph is what a reader meets the day
`SubHyperstackMaker` lands.

## 6. `duplicator.create_image_plus` had the wrong axis for eight tickets

`create_image_plus(imp, title, stack)` transcribes `createImagePlus()` plus the
`setStack(title, stack2)` every caller follows it with, and ij1's `setProcessor2` gives a
fresh image `nChannels=1, nSlices=stackSize, nFrames=1` (`ImagePlus.java:794-822`). The line
spelled the volume's depth into the **first** of the canonical `(nT, nZ, nC, H, W)` axes, so
it produced `nFrames=n, nSlices=1`.

**Nothing could see it.** Three of `Duplicator`'s four stack doors set the dimensions on the
next line — `:270`, `:383-386`, `:425` — and ij1 has those lines for its own reasons, so the
wrong shape was assigned and immediately replaced every time. `binner.shrink`'s `else` arm
(`Binner.java:93-94`) does not, and `Image ▸ Transform ▸ Bin...` on an 8-slice stack answered
`nSlices=1, nFrames=8` before this ticket. `SubstackMaker` is the second caller without one,
because ij1's class has no `setDimensions` outside `makeSubstack:137-138`.

The fix is one statement: hand `ArrayPlanes` the 3-D volume and let its own promotion rule —
which is `ImagePlus.java:1358-1362`, *an unlabelled stack is a z-stack* — do the labelling.
`test_a_substack_of_a_plain_stack_is_a_z_stack_without_any_setDimensions` is the oracle, and
it asserts the helper directly as well as through the row, so a future caller cannot lose it
again.

**And `makeSubstack:137-138` is the one place ij1 does re-label.** `hasFrames` is
`getNFrames()==getStackSize()`, read over the *source* at `:80` and applied to the *result* at
`:138`: a t-series yields a substack of frames and a z-stack yields a substack of slices. It
is false for both of ADR 0014's specimens, whose `img.dims` are `1,17,1` and `1,16,1`, so no
committed cell grades it either.

## 7. Two divergences and five dead branches, named rather than left

* **A mid-delete failure leaves the image half-updated.** `:206`'s `imp.setStack(stack)` is
  below the loop, so a `deleteSlice` that lands and an `IllegalArgumentException` on the next
  pass leave ij1's image genuinely shorter and PyFiji's with a shortened `Stack` over an
  unreconciled `planes` array — ADR 0007 makes the planes the source and
  `image_stack.set_stack` the reconciliation, and that is the statement the `catch` skipped.
  The only input that reaches it is a list that goes back on itself with *Delete* ticked.
  Named rather than repaired: repairing it would put a statement in the transcription that
  ij1 does not have.
* **`:51`'s class name is unqualified.** ij1 prints `stack.getClass().getName()`, so a user
  sees `ij.plugin.FileInfoVirtualStack`; PyFiji's `Stack` subclasses are unqualified. Dead
  either way — see below.
* **`isVirtual` is `return false` for every stack in the tree.** `ImageStack.java:381-383` is
  the base-class answer and PyFiji has no `Stack` subclass that overrides it, derived over
  the live class in `test_every_virtual_stack_branch_is_dead_because_no_Stack_answers_true`.
  That kills `:184`, `:226`, `:50-51` and both `setDisplayRange` calls at `:217-218` and
  `:261-262`.
* **`:230`'s progress threshold is above both specimens.** 400 slices or a virtual stack,
  against 17 and 16, so `IJ.showProgress(i,last)` at `:233` is dead through both rows. The
  `IJ.showProgress(1,1)` at `:134` is not, and it is the **two-argument** overload — whose
  fraction is `(|current|+1)/|final|` (`ProgressBar.java:118-126`), so it reports **2.0** and
  not 1.0.
* **`Recorder.recordCall` at `:175` is a measured no-op.** `recordCall(String)` returns at
  `Recorder.java:370-371` unless `recordingEnabled() && scriptMode`, and both are false with
  no Recorder frame — the reading `ij1/concatenator.py` and `ij1/coordinates.py` already
  measured. It is also the class's own advertisement for `run(ImagePlus,String)`, which has
  **no caller in the pinned tree**: `SubstackMaker` appears in no other `.java` file of
  ImageJ-1.54p.

## 8. What the pins moved

| pin | before | after | why |
| --- | --- | --- | --- |
| `test_menus.BACKLOG_ROWS` | 241 | **239** | two rows discharged, neither a `NeedsMechanism` |
| `test_menus.TICKETS` | 83 | **82** | `TICKETS_BY_CLASS` 60 → 59, `BY_SUBMENU` held at 23 |
| `test_menus.BACKLOG_GROUPS` | — | unmoved | both groups still hold unbuilt rows of other classes |
| `port_barrier.MODULES` | 179 | **180** | one module |
| `port_barrier.REFUSING_DEFS` | 211 | **212** | one `def` that can refuse — `run`, at `:38` |
| `port_barrier.WHOLE_BODY_REFUSALS` | 60 | unmoved | `run` is six statements past its raise |
| `silent_arms.ROW_EXPOSURE` | 100 | **102** | one module, two rows, neither in `MECHANISM_GAPS` |
| `destination_check --undischarged` | 146 | **144** | |
| `command_survey.MECHANISM_NAMES` | 34 | unmoved | no row is declared against either refusal |

**`ROW_EXPOSURE` is an under-statement here, which is new.** Every entry above it in
`silent_arms.py` is an upper bound — the absence sits on an arm no specimen, or no image in
the tree, can select. These two rows are exposed to `SUBHYPERSTACK_MAKER_ABSENT`, which any
hyperstack walks into, *and* to `ij.gui.MultiLineLabel`, which every windowed click walks
into and which this pin cannot see at all because the raise is in another file. One pin, two
directions, and nothing in the number says which.

## 9. Not done

* **`ij.plugin.SubHyperstackMaker`** — §4 and §5. 185 lines, its own dialog, its own parser
  and its own LUT copy, and it is what `Image ▸ Hyperstacks ▸ Make Subset...` is named for.
  Its own ticket; nothing in `command-inventory.tsv` registers it as a row, so it would be
  raised as a mechanism rather than as a submenu.
* **`ij.gui.MultiLineLabel`** — the third row now waiting on it, after `Z Project...` and
  `Apply LUT`. `generic_dialog.layout` is where it is refused and `docs/wayfinder/generic-dialog.md`
  is where the geometry is written down; three customers is the first time it has had enough
  to be worth ranking.
* **The three lines `stackList:208-211` and `stackRange:251-254` spend on the scroll bar.**
  `ij1/image_window.ImageWindow` has no slice selector, so the cast and null check are a named
  absence at this layer. PyFiji reaches the same repaint one line earlier —
  `image_stack.set_stack` calls `win.update_image` when the dimensions moved
  (`image_plus.py:2983-2984`) and `ui/image_window.update_image` ends in
  `update_slice_selector` — so nothing is lost and nothing is transcribed either.
* **`Image ▸ Stacks ▸ Tools  @ invariant`'s remaining rows** —
  `ij.plugin.StackCombiner` ([#387](https://github.com/aseeber/PyFiji/issues/387)),
  `GroupedZProjector` ([#368](https://github.com/aseeber/PyFiji/issues/368)),
  `StackPlotter` ([#389](https://github.com/aseeber/PyFiji/issues/389)),
  `StackReducer` ([#390](https://github.com/aseeber/PyFiji/issues/390)) and
  [#336](https://github.com/aseeber/PyFiji/issues/336)'s two, one ticket each.
* **`src/pyfiji/ij1/__init__.py`'s prose census has no entry for this module either**, and
  none for `fft.py`, `rank_filters.py`, `maximum_finder.py`, `window_organizer.py`,
  `printer.py`, `profiler.py`, `edm.py`, #340's three, #314's three, #301's four or #329's
  three. [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per
  ticket hides the lapse, so the only thing that moves is the count, derived by
  `import-rows.md` §8's one-liner: **152 modules under `src/pyfiji/ij1`, 90 of them unnamed**.
  #317 read 148 and 86. Sixth consecutive iteration to record that it wants its own ticket.
