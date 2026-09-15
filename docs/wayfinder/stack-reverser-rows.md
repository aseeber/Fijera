# `ij.plugin.StackReverser` — two rows, one behaviour, and a tier that is not about the specimens

[#391](https://github.com/aseeber/PyFiji/issues/391). `Image ▸ Stacks ▸ Tools ▸ Reverse` and
`Image ▸ Transform ▸ Flip Z` are one class at one argument (`IJ_Props.txt:181` `tools_11`,
`:194` `transform03`, both bare class names). Both run. No Fiji was launched, no `jjs` was
run and no reference was taken: every figure below comes off `docs/wayfinder/command-effects.tsv`,
`docs/wayfinder/macro-fork.tsv`, `docs/wayfinder/cell-reproducibility.tsv` and the pinned
1.54p tree.

The module is `src/pyfiji/ij1/stack_reverser.py`; the evidence is
`tests/test_stack_reverser.py`.

| | before | after |
| --- | --- | --- |
| rows this class backs that are answered | 0 of 2 | **2 of 2** — both run |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0**, and §2 is the argument |
| committed cells asserted | 0 | **4** — two rows × two specimens, all agreeing first run |
| backlog rows | 247 | **245** |
| tickets | 84 | **83** (60 class, 23 submenu × tier) |

## 1. Two rows that are the same click, and three instruments say so

ij1's class comment is the whole specification and it names both rows:

    /** This plugin implements the Image/Transform/Flip Z and
        Image/Stacks/Tools/Reverse commands. */

`run` never reads `arg` (`StackReverser.java:10-21`), and both props entries are bare class
names, so both labels arrive with `""` and reach one statement — `flipStack(imp)` at `:20`.
That is a claim about ij1, and the committed tables check it three separate ways:

| table | `Reverse` | `Flip Z` |
| --- | --- | --- |
| `command-effects.tsv:206` / `:219`, `after_a` | `img.px=620ba656; img.labels=6ae6850a; img.thr=none` | identical |
| `command-effects.tsv:206` / `:219`, `after_b` | `img.px=be4775af; img.labels=038c141e; img.thr=none` | identical |
| `macro-fork.tsv:206` / `:219`, `verdict` | `no fork site` | `no fork site` |
| `cell-reproducibility.tsv:206` / `:219`, `run_one_digest` | `b78d46e7b01cb50e` | `b78d46e7b01cb50e` |

The third row matters more than it looks. `cell_reproducibility.fingerprint` is
`sha256(outcome + NUL + obs)` (`tools/cell_reproducibility.py:186-193`), taken in a **second
JVM** on a second sweep of specimen a — so the two rows sharing one digest is the *whole*
observable agreeing, not only the three keys this ticket asserts, and it is not an artefact
of the run that produced the cells.

**`no fork site` is the one that changes what the cells are worth.** ADR 0014's #144 addendum
rules that an invariant cell normally records one arm of two — the arm that accepts every
dialog default and answers *No* to *Process Stack?*. This class builds no dialog, reads no
preference and calls no `IJ.setupDialog`, so `macro_fork` files both rows as reaching no fork
site at all. The cells are a **click**, outright. That is why `tests/test_stack_reverser.py`'s
`ran` fixture sets no macro options string where `tests/test_binner.py`'s and
`tests/test_hyper_stack_maker.py`'s both do: there is no arm one could select, and setting one
would be apparatus pretending to reproduce a condition with nothing to act on. That the reason
is read off `macro-fork.tsv` rather than inferred from the source is the difference between
this and simply not bothering.

**The backlog moves by exactly two**, because nothing here refuses — #377's and #370's shape
rather than #331's, #335's, #340's or #314's, where three, three, nought and three moved
against seven, six, four and four rows discharged.
`BACKLOG_GROUPS` does not move: `Image ▸ Transform @ specimen-dependent`
keeps seven rows over four classes and `Image ▸ Stacks ▸ Tools  @ specimen-dependent` keeps
four over four, and unlike #340's and #314's groups neither survives on a `NeedsMechanism`
row — both are left holding plainly unbuilt ones.

## 2. The tier is a fact about digests, and no purpose-built reference is owed

Both rows are tiered `specimen-dependent`. ADR 0014:165-169 prices that at *"a purpose-built
reference whose specimens separate candidate rules"*, and #142's second clause
(ADR 0014:479-484) is what made this a class ticket. **The reference was not taken, and the
argument is that the tier here is measured on the wrong axis to imply one.**

The class's entire rule is `n-i+1`, at `StackReverser.java:33-34`:

    for (int i=1; i<=n; i++) {
        stack2.setPixels(stack.getPixels(i), n-i+1);
        stack2.setSliceLabel(stack.getSliceLabel(i), n-i+1);
    }

A permutation whose only free parameter is the slice count. It has no branch on bit depth, no
branch on dimensions, no arithmetic that could round differently at 16 bits than at 8. What
*is* specimen-dependent is `img.px`, which is a digest of the pixels — and that differs
between any two specimens for any row that writes pixels at all. The tier is correctly
measured and it is telling us about the observable rather than about the rule.

So the question a purpose-built reference would answer is already answered, and ADR 0014:92-99's
own four rules for choosing the two specimens are why. Each of them separates a rival:

* **`stack_digest` is one SHA-256 over the concatenation in stack order**
  (`tools/command_survey.py:3529-3546`), so the slice order is *inside* the answer. An
  off-by-one in `n-i+1`, a rotation, or a stack assembled forwards all miss `620ba656`. The
  digest's own docstring says it is *"able to catch a stack assembled backwards"*, which is
  the property this row needs read in the other direction.
* **Odd against even separates the fixed point.** Specimen a is 17 slices and specimen b is
  16, so a leaves slice 9 where it was and b leaves nothing where it was. A reversal spelled
  as a pairwise swap with the loop bound short by one agrees with the correct rule on a's
  midpoint and disagrees with it everywhere on b. `test_an_odd_stack_has_one_fixed_point_and_an_even_stack_has_none`
  asserts that property directly, over the two counts the cells were measured at.
* **8-bit against 16-bit separates the byte order.** `bytes_of` lays a `short[]` out
  big-endian because `ByteBuffer.allocate` does (`command_survey.py:3505-3527`), and
  specimen b grades it **twice** — once on the precondition digest `95e1f19c` and once on
  `be4775af`.
* **`img.labels` is a second, independent order.** `labels_digest` hashes `"|A1"…"|A17"` down
  the stack, so a transcription that reversed the pixels and left the labels fails one digest
  and passes the other, and the converse likewise. ij1 writes `:33` and `:34` as two
  statements; the reference grades them apart.

**`ij.plugin.Binner` is the standing precedent and it is a stronger one than this row needs.**
`Image ▸ Transform ▸ Bin...` is specimen-dependent (`command-effects.tsv:224`), has forty
lines of real averaging arithmetic, and `tools/` holds no `binner_reference.js`; what it has
is `tests/test_binner.py` asserting both committed cells. A row whose arithmetic is a
permutation is a weaker case for a reference than one whose arithmetic is a mean.

**What would overturn this.** A cell that moved a key `command_survey.PRODUCED` cannot
answer — a display range in calibrated units, a composite's channel LUTs — would need a
reference, because no committed table would be grading it. §5 is the one term of this class's
behaviour in that position today, and it is covered by a test against the source rather than
against a cell, which is a weaker artefact and is written down as one.

## 3. `img.thr` is the third key and it is not this class's doing

`img.thr=51-199>none` on specimen a and `61259-62009>none` on b. Nothing in
`StackReverser.java` mentions a threshold. The term is `imp.setStack(stack2)` at `:37`:
`setStack` ends at `setProcessor2(title, newStack.getProcessor(currentSlice), newStack)`
(`ImagePlus.java:846,852`), and the processor `ImageStack.getProcessor` has just built carries
a colour model and a display range and nothing else (`ImageStack.java:307-335`). In ij1 the
threshold is a field of the processor that was replaced; ADR 0007 keeps it on the image here,
so what is a consequence of the swap there is an assignment in `ImagePlus.set_stack` —
`reset_threshold()`, unconditional.

That line was put there by `Image ▸ Transform ▸ Bin...` (#353), one submenu over, and its own
docstring names the three things `setProcessor2` does that `set_stack` had dropped. Two of
the three are invisible here — the ROI goes only when the slices change size and the window
re-packs only then too — and the third is a third of this row's whole observable. **A class
ticket can be graded on a line another class's ticket paid for**, which is the cheerful half
of #142's *"a shared file is not a shared line"*.

## 4. The three keys are also a claim about the twenty-six it does not name

A three-key `after` is an assertion by omission: the ROI stayed, the overlay stayed, the slice
stayed, the dimensions stayed, the display range stayed, the window stayed the size it was.
`test_the_whole_cell_matches_fijis_own` cannot see any of that, because it only ever asks for
the keys the cell lists — so `test_nothing_the_reference_can_see_moved_but_those_three_keys`
diffs all 29 of `command_survey.PRODUCED` across the row and requires the moved set to be
exactly the cell's.

It is green, and it is the test that would have caught the transcription this row most
plausibly could have had: `image_stack.set_stack` re-derives the dimensions through
`verify_dimensions` and clamps the current slice, and a reversal that had gone through
`Stack.of` or rebuilt the image would have moved `img.dims`, `img.slice` or `img.win` without
touching any of the three keys the cell names.

## 5. The read-and-restore pair, which both specimens grade as the identity

`flipStack` opens by reading the display range through the calibration and closes by putting
it back:

    Calibration cal = imp.getCalibration();
    double min = cal.getCValue(imp.getDisplayRangeMin());
    double max = cal.getCValue(imp.getDisplayRangeMax());
    ...
    IJ.setMinAndMax(imp, min, max);

`IJ.setMinAndMax` converts back with `getRawValue` (`IJ.java:1404-1412`), so a calibrated
image's range survives the swap in the units the user reads. **Both of ADR 0014's specimens
are uncalibrated**, so both conversions are the identity, and neither cell carries an
`img.dmin` or `img.dmax` term — a transcription that dropped both `getCValue` calls would
pass all four cells. `test_a_calibrated_image_keeps_its_range_in_calibrated_units` is the one
that does not, and it is asserted against `Calibration.get_c_value`'s own transcription rather
than against a measurement, which is the weaker artefact §2 promised to name.

ADR 0007 keeps the display range as one pair on the image, so `:29` and `:30`'s two getters
are one PyFiji call; the two `getCValue` conversions stay two statements because ij1's are.

## 6. `ImageStack.setPixels` — the one member this row needed and PyFiji lacked

`flipStack:31` builds `new ImageStack(imp.getWidth(), imp.getHeight(), n)`, the
three-argument constructor at `ImageStack.java:36-42`, which allocates `n` **null** slots and
names no bit depth. Every one of them is filled exactly once by the loop, so no reader ever
meets a null — which is why ij1 wrote a new stack where an in-place pairwise swap would have
been the obvious spelling, and why the pixel arrays are **moved rather than copied**:
`stack.getPixels(i)` hands over the slice's own array and `setPixels` stores that same
reference. A 17-slice reversal allocates one `Object[17]` and no pixels.

`Stack.set_pixels` (`src/pyfiji/ij1/image_stack.py`) is the transcription, and the arm worth
naming is `:225-226`:

    stack[n-1] = pixels;
    if (this.bitDepth==0)
        setBitDepth(pixels);

A one-shot: `bitDepth` is written only from 0, so a caller handing a `float[]` to an 8-bit
stack is left with the contradiction rather than silently re-typed. PyFiji's `Stack` holds an
**image type** where ij1 holds a bit depth, and the two lose the same pair in the same
direction — ij1's private `setBitDepth(Object)` is a four-way `instanceof` over the array
class (`:76-87`) and cannot tell an indexed 8-bit stack from a grey one, and
`image_plus.type_for_dtype` says so in its own docstring. `image_type is None` **is** ij1's
`bitDepth == 0`, which `Stack.__init__` already documented before this ticket needed it.

`setColorModel`/`getColorModel` at `:36` are not new methods here: `Stack.palette` **is**
`ImageStack.java:22`'s `ColorModel cm` and its own field note says so, so the pair is a field
read and a field write, which is how `Stack.duplicate` already spells it.

## 7. What no cell reaches, and the one arm that is refused

Neither specimen is a single image, a hyperstack, or a composite, so four statements that can
end the call are ungraded by any committed cell. Three are built and one refuses.

* **`run:12-14`, the one-slice guard.** `IJ.error("Flip Z", "This command requires a stack")`.
  **The title is a literal and it is `"Flip Z"` on both errors**, so a click on
  `Image ▸ Stacks ▸ Tools ▸ Reverse` over a single image reports a failure under the *other*
  row's name. Transcribed as written. `IJ.error` with a non-null title also calls
  `Macro.abort` (`IJ.java:852-853`), which **sets a flag and does not unwind** on any thread
  PyFiji can name (`Macro.java:71-78`, and `ij1/macro.py`'s reading of it), so the row returns
  normally and there is no `threw` to expect. `Edit ▸ Selection ▸ Straighten...` is the row
  whose cell records the other side of that, because the reference's JVM did unwind.
* **`run:16-18`, the hyperstack guard.** Same shape, same literal title.
* **`flipStack:26-27`, the class's own `n==1` early return**, which `run:12` has already made
  unreachable *through a row*. `flipStack` is public and has no other caller in the pinned
  tree, so the audience ij1 wrote that guard for is a plugin holding an `ImagePlus`; it is
  kept and driven through that door in `test_flip_stacks_own_one_slice_return_is_unreachable_from_the_row`,
  so the statement is not dead code wearing a comment claiming otherwise.
* **`flipStack:38-41`, the composite arm — refused**, in `stack_reverser.COMPOSITE_SETUP_ABSENT`.

### Why the composite arm is a refusal at the arm and not a `MENU_GAPS` entry

`((CompositeImage)imp).reset()` is `setMode` plus `setup(nChannels, getImageStack())`
(`CompositeImage.java:630-635`), and `setup` (`:130-145`) fills `cip[]` — ij1's array of
per-channel processors, one pulled out of the stack per channel and given that channel's LUT.
`src/pyfiji/ij1/composite_image.py` records in three places that `cip[]` has no counterpart
here, because ADR 0007 makes the plane source the cache. What `reset` would leave observable
is `setupLuts` and a reposition to slice 1, and neither is worth a second class's two methods
on an arm nothing reaches.

It is a raise rather than a gap for `straightener.SPLINE_ABSENT`'s reason: **both rows are
built**, their measured clicks complete at `:42`, and a `MENU_GAPS` sentence would put an
entry in `command_survey.MECHANISM_NAMES`' queue with no refused row behind it.

**And nothing can reach it.** `run:16-18` turns away every hyperstack before `flipStack` is
called, so the only composite that could arrive is a **single-channel** one — `isComposite()`
asks `nChannels>=1` (`ImagePlus.java:3107-3109`) where `isHyperStack()` asks
`getNDimensions()>3` (`:1296-1308`), and those two agree on every image but that one. Then
`composite_image.wrap` has **eight** call sites in this tree and not one of them can produce
that image:

| site | why not |
| --- | --- |
| `opener.make_composite` | `c>1` (`Opener.java:1103-1104`) |
| `ij.create_image` | `channels>1` (`IJ.java:2347`) |
| `ij.create_hyper_stack` | `channels>1` (`IJ.java:2367`) |
| `concatenator.concat` | `channels>1` (`Concatenator.java:296`) |
| `duplicator.run`'s crop arm | `last_c > first_c` (`Duplicator.java:428`) |
| `duplicator.run`'s whole-image arm | copies a source that is already composite (`Duplicator.java:271-272`) |
| `composite_converter`, multi-slice | sets three channels (`CompositeConverter.java:116`) |
| `composite_converter`, single-slice | wraps an RGB image, which `isComposite()` excludes |

The sixth closes the property rather than introducing it, which is what makes the table an
induction and not a list. `test_the_composite_arm_refuses_by_naming_what_it_wants` builds the
image through `composite_image.wrap` directly and is the branch's only reader — the point
being that the refusal is what a caller meets the day one of those eight gates changes.

**The raise lands after the reversal, because `:37` is above `:38`.** That is ij1's statement
order and it is left alone: the raise costs the image its `setMinAndMax` restore, which is a
smaller divergence than reordering statements to make a refusal tidy.

## 8. What the three pins moved, and one of them for a reason worth reading

`port_barrier` goes 165 → 166 modules, 194 → **195** refusing defs, and `WHOLE_BODY_REFUSALS`
holds at 53. The single arrival is `StackReverser.flip_stack`, a **branch** refusal of the
shape #314's entry describes: the method reverses the whole stack and hands it back before it
reaches the arm it refuses, so a reader taking the raise for the method's answer would have
the row exactly backwards.

What it adds to that entry is a case the ledger has not had. #314 bought four rows with three
modules and five arriving refusals; #370 bought two with one module and a net **−1**, one
refusal having moved into the class that owns it and one having stopped existing; this buys
two with one and a net +1, and **the refusal is on an arm no image PyFiji can construct today
can walk into**. So the second pin can rise for a branch nothing reaches, and a rise in it is
not by itself coverage lost.

`silent_arms`' `ROW_EXPOSURE` goes 94 → **96**, both of this class's rows, because the module
carries the block marker and neither row is in `MECHANISM_GAPS`. That is #335's, #388's and
#370's kind of upper bound rather than #314's — the absence sits on an arm no specimen can
select — with one sharpening those three did not have: here it is not that no *specimen* has
the right image, it is that **no door in the tree builds one**, which §7's table derives
rather than asserts.

## 9. Not done

* **`CompositeImage.setup` and `CompositeImage.reset`** — §7. `cip[]` is the piece with no
  counterpart; `setup_luts` and `set_position` are both here already, so what the arm actually
  costs is a ruling on whether ij1's render cache should have a PyFiji spelling at all. That is
  `composite_image.py`'s question and not this row's.
* **`Image ▸ Stacks ▸ Tools  @ specimen-dependent`'s other four rows** —
  `ij.plugin.StackCombiner` ([#387](https://github.com/aseeber/PyFiji/issues/387)),
  `GroupedZProjector` ([#368](https://github.com/aseeber/PyFiji/issues/368)),
  `StackPlotter` ([#389](https://github.com/aseeber/PyFiji/issues/389)) and
  `StackReducer` ([#390](https://github.com/aseeber/PyFiji/issues/390)), one ticket each.
  Every one of them writes a stack and three of them build one, so `Stack.set_pixels` and the
  null-slot constructor form are now there for them.
* **`Image ▸ Transform @ specimen-dependent`'s other seven** — `ij.plugin.filter.Transformer`'s
  four, `Rotator`, `Translator`, and `SimpleCommands`' `Image to Results`, which is waiting on
  a mechanism.
* **`src/pyfiji/ij1/__init__.py`'s prose census has no entry for this module either**, and
  none for `fft.py`, `rank_filters.py`, `maximum_finder.py`, `window_organizer.py`,
  `printer.py`, `profiler.py`, `edm.py`, #340's three or #314's three. #351 ruled that adding a
  line per ticket hides the lapse, so the only thing that moves is the count, derived by
  `import-rows.md` §8's one-liner: **138 modules under `src/pyfiji/ij1`, 76 of them unnamed**.
  #370 read 131 and 69. Fifth consecutive iteration to record that it wants its own ticket.
