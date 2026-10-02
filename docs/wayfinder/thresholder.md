# Three rows, two menus, one observable — #154

**[Thresholder: Apply LUT, Make Binary and Convert to Mask are one
row](https://github.com/aseeber/PyFiji/issues/154)** built the three rows
[#146](https://github.com/aseeber/PyFiji/issues/146) found to be one class's, and answered the
ADR 0007 term that stood between them and their cells.

All six recorded cells reproduce byte for byte. `src/pyfiji/ij1/thresholder.py`,
`lut_applier.py`, `auto_thresholder.py`; the assertions are `tests/test_thresholder.py`.

## 1. The answer to the ADR 0007 term: **neither candidate as posed**

The ticket offered two. Transcribe the *consequence* — a guard in `PlugInFilterRunner` — or give
the threshold a **per-slice home**, which is an ADR 0007 amendment. It picked the second as the
one that might be *"cheapest ever"* even if not cheapest now.

**The second could not have worked, and that is the finding.** `ImagePlus.processor()` builds a
fresh frozen `image_processor.Plane` on **every call** (`image_plus.py:1537`). ij1's
`ip == imp.getProcessor()` is an identity between two *references*, and PyFiji has no such thing
at any level — ADR 0007 chose a value object, and `Plane` is frozen with `replace()`/`like()`
for its mutators. A per-slice threshold would have relocated the pair and left the aliasing
exactly as unexpressible: the alias is identity, not storage.

So the guard, and the guard's predicate is what the aliasing is a **proxy for**: ij1's captured
`ip` is detached from the image precisely when the work replaced the image's **plane store**, and
that store *is* an object PyFiji keeps. `set_stack` and `set_processor` are its only two
mutators, and they are the only two ways ij1's `ip` goes detached.

```python
def resets_binary_threshold(flags, store_at_capture, imp):
    if flags & plugin_filter.NO_CHANGES:      return False   # :122
    if flags & plugin_filter.KEEP_THRESHOLD:  return False   # :122
    return imp.planes is store_at_capture                    # the aliasing, as a rule
```

**What is owed for that, and is paid rather than waved past:** it is a rule standing in for an
identity. A filter that detached ij1's processor by any other means is covered, because
`setProcessor` swaps the store too; one that kept the store while replacing the processor would
not be, and no such path exists in ij1 — `ip` is rebuilt *from* the store, never held beside it.
That asymmetry is what makes the rule sound rather than merely convenient, and it is
`CONTEXT.md`'s **ninety-ninth** caution in general form.

**No ADR 0007 amendment; an addendum.** What the code needed was `ImageProcessor`'s third
threshold field — `lutUpdateMode` — plus `set_threshold`, `reset_binary_threshold` and
`is_color_lut` on the `ImagePlus`, where ADR 0007 already keeps the pair. ADR 0007's *"no
threshold"* is a sentence about `Plane`, and none of this is on `Plane`.

## 2. The discriminator, with the control that makes it evidence

`img.thr` across the four `Apply LUT` / `Make Binary` cells:

| | specimen A (8-bit) | specimen B (16-bit) |
| --- | --- | --- |
| `Make Binary` | `255-255` | `255-255` |
| `Apply LUT` | **`none`** | `255-255` |

Same value, same call, opposite outcome. `Thresholder` sets `255-255` with `NO_LUT_UPDATE` on
both arms (`:254`, `:327`); the 8-bit arm edits the existing planes so the store is unchanged and
the runner's reset lands, and the 16-bit arm calls `imp.setStack` (`:317`) so the runner is
holding something detached.

**Hardcoding either answer breaks exactly one cell**, which is the whole of the rule's evidence:

| `resets_binary_threshold` | `Apply LUT` A | `Apply LUT` B |
| --- | --- | --- |
| always `True` | ✓ | ✗ |
| always `False` | ✗ | ✓ |
| the plane-store rule | ✓ | ✓ |

Fiji recorded one of each, so **no constant satisfies both**. Without that control the guard
could be either literal and five of the six cells would still pass —
`test_hardcoding_either_answer_breaks_exactly_one_cell`.

## 3. What the discount actually buys — the second question #146 could not answer

ADR 0014 grants an invariant-tier row a discount — its evidence is already committed, so no new
reference is owed. #146 asked what that costs and declined to answer from a row whose subject
turned out to be another class. This ticket is the row it moved the question to, and the number
is measured rather than argued:

**38 mutants. 25 killed by the six cells alone. 35 killed by the test file. 3 survivors.**

So the cells alone are worth **two thirds** of the pass, and the 13 they cannot see split three
ways:

* **8 needed a test written for them** — the two seams (`resets_binary_threshold`'s flag terms,
  `reset_binary_threshold`'s mode term), `Lut.is_color`, `AutoThresholder`'s method order, the
  `mask`/`skip` argument pair, the `blackBackground` restore, and `:154`'s clearing of a previous
  mask. Every one is a *click-path or mechanism* behaviour, which is exactly the population
  [#144](https://github.com/aseeber/PyFiji/issues/144) said an invariant cell does not cover.
* **2 were coverage gaps the pass found, and both were tests that could not fail.**
  `reset_binary_threshold`'s mode term was asserted on a fresh image whose pair is already
  `NO_THRESHOLD`, so resetting and not resetting looked identical; and the `"skip"` argument was
  asserted by calling `Thresholder` directly rather than through `LutApplier`, which is the file
  that writes the string.
* **3 survive and should** — see §6.

**And one mutant deleted code instead of adding a test.** The explicit
`luts[0].min, max = 0, 255` after the 16-bit arm's `setStack` survived, because a fresh `Lut`
carries no range and `display_range`'s 8-bit fallback *is* `ByteProcessor.java:20`'s
`int min=0, max=255`. Two spellings of one rule, and the redundant one was the one that looked
load-bearing.

## 4. What #144 predicted, in one class

`convertStack:73-86` builds a real modal dialog — *Convert Stack to Binary*, two choices and
five checkboxes — and the reference disposed it under macro options. So **no cell here is
evidence for a click**, and the fork is not a technicality:

* **`Prefs.blackBackground` is false for the length of the conversion on an install where it is
  true.** `:100` assigns it from the fifth checkbox and `:139` puts it back, and under macro
  options `getNextBoolean` discards the widget's default and reads **false**. That is why
  `:246`'s `!invertedLut && !Prefs.blackBackground` is true and why every recorded LUT digest is
  the *inverting* ramp `256:6791bece`. A transcription that read the preference instead would
  take the other arm and produce a grey ramp with nothing to say it had.
* **The `Calculate threshold for each image` checkbox is ticked by default for a click** — the
  static behind it is declared `true` (`:32`) — and forced false for every macro (`:69`). So the
  arm a *user* reaches is `convertStackToBinary`, which is **refused**: it wants
  `AutoThresholder`'s seventeen algorithms and `setAutoThreshold`. The click path here is not
  merely unmeasured, it is partly unbuilt.
* Two further click-only lines: the `IJ.log` at `:248` and the five statics at `:107-112`.

The field a preference-reader would have used now has one accessor,
`prefs.black_background()`, and `MaximumFinder:229` was moved onto it. Two spellings of one
static is how they drift, and here they would have drifted *inside a single click*.

## 5. The `undo` difference is the same work through two doors

`Make Binary`'s cells carry `undo=0`; `Apply LUT`'s carry **no `undo` term at all**.

`Thresholder.java:123`'s `Undo.reset()` runs on both paths. `Thresholder` is a plain `PlugIn`,
so that is the last word and the slot ends empty. `LutApplier` is a `PlugInFilter`, so
`PlugInFilterRunner:116-118` re-arms `FILTER` because a snapshot was taken — and the cell has no
`undo` key because the slot ends **where the precondition left it**, not because nothing touched
it. Asserted on the live slot for that reason: *"the cell has no undo key"* is satisfied by a row
that does nothing at all.

**And it needed one extension to the runner's contract.** PyFiji's filters return a `Plane`
because `Plane` is frozen, and a filter clearing `NO_CHANGES` and returning `None` is a contract
error. `LutApplier` on a thresholded image is the exception and it is ij1's shape rather than a
gap: the work is `Thresholder`'s, against the `ImagePlus`, so the pixels are already there — and
on the 16-bit specimen returning the captured plane would push 16-bit samples into the 8-bit
store the conversion just installed. `changes_the_image_itself` is a declaration on the filter,
so the reason lives with the filter that has it.

## 6. Three mutants survive, and naming them is the point

None is reachable without building something this ticket is not for. Written down rather than
chased — a mutant no test can reach is a gap to record, not a test to invent.

* **`convert_stack:69`'s `use_local = False`.** Its only reader is `:76`'s checkbox default, and
  `getNextBoolean` discards a default under macro options; `:98` then overwrites the field.
  `True` would behave identically. Unobservable by construction, and #144's own finding is why.
* **`apply_threshold:229`'s `resetThreshold()`.** `:253-256` sets `255-255` unconditionally on
  every live path, so whatever this clears is written back four lines later. Reaching a run where
  it matters means reaching the legacy dialog, which is refused.
* **`LutApplier:29`'s `imp.unlock()`.** ij1's lock is a per-thread counter and both locks are on
  one thread, so the nested lock succeeds either way and `img.lock` ends 0. Testing it would mean
  locking from a second thread, which is a test of `ImagePlus.lock`.

## 7. What is refused, and what each refusal is waiting for

The named refusals across the two modules, ranked by how many rows sit behind the mechanism
each one names. ~~*Twelve*~~ — **eleven since
[#509](https://github.com/aseeber/PyFiji/issues/509)**, which built the display-range gate out
of the table below. The figure is a **hand count of this table's own named items and has no
derivation behind it**, so it is the kind that goes stale silently; `tools/port_barrier.py`'s
pins are what actually count refusals in the tree, and they moved on the same landing.

| refused | wants |
| --- | --- |
| `convert_stack_to_binary`, `auto_threshold_of`, `update_threshold`, the 16-bit auto arm | `AutoThresholder`'s 17 algorithms + `setAutoThreshold` |
| `set_threshold`'s `RED_LUT`/`B&W`/`over-under` arms, the `Create new stack` branch | the threshold **display** layer (the map's 76-row mechanism) |
| the legacy `Make Binary` dialog | the toolbar's colour state + `drawPixel` |
| ~~`LutApplier`'s display-range gate, `applyRGBStack`~~ — **neither refuses any more** | ~~the modal message-box host~~ (**not** 263 rows — see below) |
| `LutApplier`'s `COLOR_RGB` single-image arm (`:43-54`) | the `ColorProcessor` contrast snapshot + the B&C window |
| `LutApplier`'s table (`:55-102`) | `ContrastAdjuster`, `IJ.setupDialog`'s stack branch, `ip.reset(mask)` |
| `update_color_thresholded_image`, the RGB arm | ij1's Color Threshold plugin's two image properties |
| `create_mask` | `ImageProcessor.createMask` |
| `convert_to_byte` | nothing — it is ij1's own dead branch on every live path here |

**CORRECTION (#150).** The row above used to price the modal message-box host at **263 rows**,
map #140's largest mechanism. Measured per arm, it is not:
[#150](https://github.com/aseeber/PyFiji/issues/150) found that 250 of the 276 backlog rows
naming the family name only `IJ.error`/`IJ.showMessage` — a notice on a *failure* arm, which
`ij.Ij.error` already answers by storing `lastErrorMessage` and logging — and that of the 26
which ask a *question*, exactly one reaches it unconditionally on the row's own click arm. Both
refusals in that row were on **arms of rows that already run**, so neither was waiting on 263
rows' worth of anything. `docs/wayfinder/the-mechanism-queue.md` has the measurement.

**AND BOTH HAVE SINCE GONE, WHICH IS WHAT #150's PRICING PREDICTED.** `applyRGBStack` was
built by [#194](https://github.com/aseeber/PyFiji/issues/194) — the stack branch at `:45-46`
is `apply_rgb_stack` and it asks its question through `IJ.showMessageWithCancel`, the one
*question* arm #150 counted. The display-range gate went with
[#509](https://github.com/aseeber/PyFiji/issues/509), and it went for the sharper reason: it
had never been a message-box arm at all. `LutApplier.java:37-40` is `IJ.error`, which `ij.Ij`
has had since #92, so the refusal named a mechanism its own statement does not use and
**sat behind this row for as long as the row existed**, counted among the 250 notices rather
than spotted as one. Nothing in the tree compares a refusal's named mechanism against the call
the arm actually makes — `tools/claim_audit.py` asks the adjacent question, whether a refusal
names a *built* thing, and this one named a built thing without tripping it because the name it
gave was the family rather than the method. That instrument is the one this row is still owed.
What is left of `:43-54` is the single-image arm in the row below it.

## 8. What moved

| | before | after |
| --- | --- | --- |
| rows that do their work | 59 | **62** |
| backlog rows | 366 | 363 |
| backlog groups | 77 | **76** |
| tickets (`--pane tickets`) | 106 | **104** |

Three rows off `NotBuilt` and three onto `runs`, with no mechanism gap in between — the shape
#147's move did not have, at 24 and 4. One group emptied (`Image ▸ Lookup Tables @
specimen-dependent` had no other row), which is the first time that ratchet has fired; and both
lost tickets were *class* tickets, so #146's *"one row, zero edges"* was two classes.

## 9. Verification

```
python -m pytest tests/test_thresholder.py
python tools/command_survey.py --check
python tools/claim_audit.py --check
```

Nothing here needs a Fiji launch: every one of the six cells was already committed by
`command_effects.js`, which is ADR 0014's discount doing exactly what it promises — and §3 is
what it is worth.
