# `ij.plugin.StackEditor` — three rows, two answers, one mechanism boundary

[#388](https://github.com/aseeber/PyFiji/issues/388). `Image ▸ Stacks ▸ Add Slice`,
`▸ Delete Slice` and `▸ Stack to Images` are one class at three arguments
(`IJ_Props.txt:147`, `:148`, `:154`). Two are transcribed and run; the third refuses by
naming `ij.gui.ImageWindow.close`. No Fiji was launched and no reference was taken: every
figure below comes off `docs/wayfinder/command-effects.tsv` and the pinned 1.54p tree.

The module is `src/pyfiji/ij1/stack_editor.py`; the evidence is
`tests/test_stack_editor.py`.

---

## 1. The split is 2/1 and it is not about the class

`Add Slice` and `Delete Slice` are stack edits. Both are four statements of bookkeeping
around one call — `stack.addSlice(null, ip, n)` or `stack.deleteSlice(n)` — and both hand
the result back through `setStack(null, stack)`.

`Stack to Images` is a **window-lifecycle** command wearing the same class. It opens one
window per slice and then closes the one it started from (`StackEditor.java:304-306`):

    ImageWindow win = imp.getWindow();
    if (win!=null)
        win.close();

Everything above that line is buildable today — `getShortSliceLabel`, the
`label.contains("/")` guard, `getTitle`'s four-digit counter, `ImagePlus.setCalibration`,
the per-slice `Info` property, the overlay split by `roi.getPosition()`. The close is not,
and the recorded cell is what makes that decisive rather than a matter of taste:

| specimen | `nimg` | `nwin` | `titles` |
| --- | --- | --- | --- |
| a | 2 → 18 | 2 → 18 | `second\|s.tif` → `second\|A1…A17` |
| b | 2 → 17 | 2 → 17 | `second\|s.tif` → `second\|B1…B16` |

Seventeen windows opened **and one taken away**. A transcription that stopped at the last
`show()` would match sixteen of the cell's seventeen keys and leave `s.tif` on the screen —
`command_survey`'s window stand-in cannot see a window that is still there, and a user can
see nothing else. `CONTEXT.md`'s thirty-fifth caution is that exact shape.

So the row joins the queue behind `ij.gui.ImageWindow.close`, which `ij1/commands.py` has
named for `File ▸ Close` and `File ▸ Close All` since
[#305](https://github.com/aseeber/PyFiji/issues/305). **Three rows, two files, one method,
and neither file knew about the other.** Two of the three — this one and `Close All` — clear
`imp.changes` before closing (`StackEditor.java:303`, `Commands.java:124-125`), so they need
the teardown and never the `YesNoCancelDialog` save prompt at `ImageWindow.java:438`; only
`File ▸ Close` can reach the dialog.

That is the reading worth carrying out of this ticket: **a class ticket's rows can sit on
two sides of a mechanism boundary that has nothing to do with the class.** The backlog moves
by two where three rows were discharged, and both numbers are right.

---

## 2. What the two running rows needed

Four things, three of them one line of ij1 each.

**`ImageStack.addSlice(String, ImageProcessor, int)`** (`ImageStack.java:147-160`), as
`image_stack.Stack.insert_slice_processor`. Its `n` is a **zero-based array index** in a
class where every other index is one-based, so the new slice becomes slice `n+1`. That
off-by-one *is* the Alt-click behaviour: `StackEditor.java:42` passes `n-1` under
`IJ.altKeyDown()` and inserts in front of the current slice instead of after it. ij1 appends
and then rotates, and the port does the same rather than using `list.insert`, because the
append is what runs `convertType`, the width/height padding and the `nSlices==0` colour-model
capture.

**`ImagePlus.verifyDimensions`** (`ImagePlus.java:1351-1364`), as
`image_stack.verify_dimensions`. `setStack(null, stack)` sets no dimensions at all, so the
only thing that makes a 17-slice image an 18-slice image is ij1's repair firing on the next
`getNSlices()`. `Add Slice`'s cell is `img.dims=1,17,1 > 1,18,1` and there is no
`setDimensions` anywhere on the route.

**`ImagePlus.setStack(ImageStack, int, int, int)`** (`:893-902`), as
`image_stack.set_stack_dimensions` — the four-argument door the two hyperstack arms need,
because the repair cannot tell which axis grew.

**`IJ.selectWindow(int)`** (`IJ.java:1575-1613`), as `ij.IJ.select_window`, for
`StackEditor.java:48`. §5 is what it cost.

---

## 3. `Add Slice`'s cell contradicts itself between specimens, and the source picks a side

`img.pos` is in both passes of `Add Slice` and they **disagree**:

| specimen | slices | `img.slice` | `img.pos` |
| --- | --- | --- | --- |
| a | 17 → 18 | 1 → 2 | 1,1,1 — **unmoved** |
| b | 16 → 17 | 1 → 2 | 1,1,1 → **1,2,1** |

Same command, same arm, two plain z-stacks. No deterministic implementation reproduces both.
PyFiji answers **a**, for two reasons that are on the record rather than on taste.

**a is derivable and b is not.** `ImagePlus.setCurrentSlice` (`:1823-1829`) turns a flat index
back into a `(c, z, t)` triple only when one axis spans the stack — and it reads ij1's raw
`nChannels`/`nSlices`/`nFrames` **fields**, not the four getters. `verifyDimensions` repairs
those fields only from the getters (`:1281`, `:1291`, `:1301`, `:1340`). `StackEditor.addSlice`
is `setStack(null, stack); setSlice(n+1)` with nothing between them (`:44-45`), so the field
still holds the *old* count when `setCurrentSlice` asks: `nSlices` is 17 against a stack of
18, no axis spans it, and the triple is left where it was. That is a, statement for statement.
For b to read `1,2,1` something must have called a repairing getter inside that interval, and
nothing in the synchronous path does — the only candidates are on the event dispatch thread.

**a was measured twice and b once.** `docs/wayfinder/cell-reproducibility.tsv:177` records
`Add Slice` as reproducing, and `tools/cell_reproducibility.py` ran its two sweeps on
**specimen a** (its own docstring says so, and `RUN_TWO` is `command-effects.a.tsv`). Specimen
b has one sample and no derivation behind it.

`ImagePlus._stale_dimensions` is the seam that reproduces the interval. ADR 0007 makes
PyFiji's dimensions the plane source's shape, so they can never be stale; the interval is
handed to the image by `image_stack.set_stack` when the repair moved the triple, read once by
`set_current_slice`, and ended by `dimensions()`, `set_dimensions` or `set_position` — the
three routes through which ij1 repairs. **`Add Slice`'s cell is the whole reason the field
exists**: it has one writer (`image_stack.set_stack`), one reader (`set_current_slice`) and
three clears, and no other row in the tree asks `setCurrentSlice` a question whose answer
depends on ij1's repair not having run.

`test_add_slice_leaves_the_position_where_specimen_a_did` asserts b's six agreeing keys, b's
recorded `img.pos`, a's recorded `img.pos`, and PyFiji's answer — so the divergence is a
reading of the reference rather than a silent six-of-seven.

---

## 4. `ImageStack`'s two label doors were transcribed the wrong way round

`getShortSliceLabel` is unwritable without knowing what `getSliceLabel` does out of range,
because `:282-283` is its whole bounds check:

    String shortLabel = getSliceLabel(n);
    if (shortLabel==null) return null;

One null test standing for both *out of range* and *unlabelled*. In the pinned tree:

| method | ij1 1.54p | PyFiji, before #388 |
| --- | --- | --- |
| `getSliceLabel` (`:262-267`) | `return null` | `raise IndexError` |
| `setSliceLabel` (`:296-300`) | `throw new IllegalArgumentException` | silent `return` |

**Both inverted**, and `tests/test_concatenator.py` pinned the inversion as a finding —
*"`:254` guards where `:264` throws"* — quoting a body that is not either method's. Three
methods in that class do throw `outOfRange`: `addSlice(String, ImageProcessor, int)`
(`:148-149`), `deleteSlice` (`:164-165`) and `setSliceLabel`. A bounds check spelled four ways
in one class is what produced a confident wrong reading of two of them.

**The getter is corrected; the setter is not.** Its behaviour has three readers that are not
this ticket's — `tests/test_simple_commands.py:301-302` and `tests/test_new_image.py:1011-1012`
both write past the end of a one-slice image and require the silence, and
`ImagePlus.set_slice_label` is a second door on the same store with the same body.
`ij.plugin.SimpleCommands`' `Remove Slice Labels` is the row whose evidence would move with
it. Every caller in the tree writes in range, which is why nothing has observed it — and is
why it is written down in `image_stack.Stack.set_slice_label`'s own docstring rather than left
to be rediscovered. **It wants a ticket.**

---

## 5. Building `IJ.selectWindow` moved a refusal sentence one call further down

`StackEditor.addSlice:48` is `if (id!=0) IJ.selectWindow(id);`, and `id` is non-zero only for
a **single-plane** image (`:38-39`) — ij1's own comment says it *"prevents macros from
failing"*, because a one-slice image becoming a stack has its window replaced by a
`StackWindow` (`ImagePlus.java:867-871`) and the id is how the row gets back to it.

The method's `while (true)` is an `if` in the port, and that is a finding rather than a
shortcut. ij1 spins because AWT delivers window activation on the event dispatch thread:
`toFront()` posts a request and some later event sets `currentWindow`. PyFiji has no such
delivery — `WindowManager.current_image` is written by `set_current_image` and by nothing
else — so the value the loop re-reads **cannot change between two iterations of the calling
thread**. A loop whose condition is loop-invariant has two outcomes and both are reachable in
one pass.

The two outcomes are two callers:

* `StackEditor.addSlice` passes the id of the image it has just edited, which is the current
  image, so the first arm is taken and the whole call is `win.toFront()`.
* `WindowManager.putBehind` (`:500-517`) passes a **different** image's id, so the poll never
  agrees and the timeout arm is what runs — `WindowManager.setCurrentWindow`, which PyFiji
  does not have.

`Image ▸ Put Behind [tab]` is that second caller, and its `MENU_GAPS` sentence named
`IJ.selectWindow` until this commit. **Nothing about that row changed and its sentence had to
be rewritten anyway**, because building the thing a refusal names moves the refusal one call
down rather than retiring it. `tools/claim_audit.py` cannot catch this shape: it asks whether
the *named method* is absent, and the named method was — right up until the commit that
corrected the sentence. The same lesson #365 recorded from the other direction, where a
refusal's sentence was about a caller.

**[#613](https://github.com/aseeber/PyFiji/issues/613) built the one call further down**, so
this section's prediction is now closed and the two outcomes above are two *built* arms. The
part of it worth keeping is the loop reading, which turns out to have a second half this
section did not reach: if the poll's image has **no window**, both of `:1607`'s and
`:1609`'s tests stay false for ever and **ij1's `while(true)` has no exit at all**. That is a
live hang in 1.54p, reachable from `IJ.selectWindow(id)` alone, and the unrolled
transcription answers in one pass — so *"a loop whose condition is loop-invariant has two
outcomes and both are reachable in one pass"* was understated: it has three, and the third
is the one ij1 cannot reach the end of. `tests/test_stack_editor.py` asserts both arms.

---

## 6. What no cell reaches, and why it was built anyway

The two hyperstack arms, `StackEditor.java:73-160` and `:162-234`. ADR 0014's specimens are
both plain z-stacks, so `isHyperStack()` and `isComposite()` are false on both and every
measured pass takes the plain arm.

They are transcribed regardless, and `ij.plugin.Resizer`'s `zScale` is the precedent:
[#377](https://github.com/aseeber/PyFiji/issues/377) drafted a refusal for that arm naming
five absences and **every one of the five was already in the tree**. The same test here finds
`generic_dialog.GenericDialog`, `ImagePlus.stack_index`, `ImagePlus.set_position`,
`composite_image.get_channel_lut`/`set_channel_lut`/`lut_from_color` and
`macro.get_options`/`set_options` all present. The arms are also **reachable from a built
row**: `File ▸ Open Samples ▸ Mitosis (5D stack)` is in `executer.OPEN_SAMPLES_BUILT`.

`tests/test_stack_editor.py` §4 grades them by reading, with the index arithmetic worked on
paper. Four places a careful reader would write something else:

1. **The two dialogs do not offer the same list.** `Add` offers `channel`/`slice`/`frame`
   whatever the image is (`:80`); `Delete` offers only the axes that have more than one entry
   (`:169-174`). So `choices[0]` is `channel` for one and can be `slice` for the other, and
   that fall-through is where the shared default rule (`default_choice`) differs between them.
2. **The default's two tests are ordered and a 5-D image turns on the order.** It has
   `slices>1` *and* `frames>1`; the first test fails on `slices==1`, so it lands on `slice`.
   Reversing them gives a 5-D image the same answer a t-series gets.
3. **`Add ▸ channel`'s loop floor differs by one between a prepend and an append** (`:124-128`).
   `minIndex` is 1 normally and **0** for a prepend, because `addSlice(…, 0)` is the only index
   that writes `stack[0]` and a prepended channel has to land ahead of channel 1. `c1` is set
   to 0 on the same branch, which is what puts the new white LUT at index 0.
4. **The delete arms subtract `i` from a single `getStackIndex`** (`:199`, `:206`, `:214`)
   rather than recomputing it per channel — correct only because `getStackIndex` lays channels
   out adjacent and contiguous, and the outer walks run **backwards** so an index computed for
   one volume survives the next one growing or shrinking.

**Both dialogs refuse to lay out under the widget arm.** `generic_dialog.arrange_grid` raises
`GridBagLayout's column-growth pass` ([#324](https://github.com/aseeber/PyFiji/issues/324)) for
each of them, under any measurer, so the arms §4 drives are the macro arms — the same split
`tests/test_resizer.py` §7 pins for `Image ▸ Adjust ▸ Size...`.

**And there are two ways of making a blank slice in one class.** `addSlice` uses
`ip.createProcessor(width, height)`, whose rules are per subclass; the hyperstack arms use
`getProcessor(1).duplicate()` filled with 0, which carries slice 1's palette and display range
whatever they are. The difference is observable for a 16- or 32-bit stack, where
`createProcessor` carries `getMin()`/`getMax()` unconditionally.

---

## 7. The macro shim, and the one fork site this class has

`docs/wayfinder/macro-fork.tsv:178` files `Delete Slice` at
`arg:get-options@StackEditor.deleteHyperstackChannelSliceOrFrame:180` with both arms `unread`,
because no plain stack reaches the method. Driven, it rewrites the options three ways
(`:181-188`):

| given | becomes | why |
| --- | --- | --- |
| `delete` (bare) | `delete=frame` | `:182-183` |
| any string with no `delete` key | `delete=slice` | `:184-185` |
| nothing, on a composite whose stack is all channels | `delete=channel` | `:187-188` |

So **the row's answer to an option-less macro depends on the image**. All three arms are
guarded by `IJ.isMacro()`, which reads `macroRunning` — a flag `IJ.run` brackets itself in and
a thread name does not set — so the shim is reachable only through `executer.run`, which is
what the test drives.

---

## 8. Not done

* **`ImageStack.setSliceLabel` still diverges**, §4. It wants a ticket, and the ticket is
  `ij.plugin.SimpleCommands`' because `Remove Slice Labels` is the row whose evidence moves.
* **`ij.gui.ImageWindow.close` now has three rows behind it**, §1. Whoever takes it has to
  build the widget half as well as the `ij1/` half — `ij1/image_plus.close` already does the
  manager half, and a close that only removed the image from the manager would leave the
  widget on screen, which is the whole reason this row refuses rather than nearly working.
* ~~**`ij.plugin.ImagesToStack`** — `convertImagesToStack` (`:236-238`) is two lines that
  construct it. It has no row on *this* class (`Image ▸ Stacks ▸ Images to Stack` is that class
  in its own right, `IJ_Props.txt:153`), so what is absent is a class rather than an arm and
  naming a mechanism for it would put something in the queue with no row behind it.~~
  **Done by [#337](https://github.com/aseeber/PyFiji/issues/337)**, which built that class for
  the row it backs in its own right — so the arm here became one statement and
  `stack_editor.convert_images_to_stack` is it. Nothing on either running row's route
  changed: `run`'s ladder has no fourth arm, so this is still a public entry point nothing in
  PyFiji calls. `docs/wayfinder/images-to-stack-rows.md`.
* **`ImagePlus.setIJMenuBar`** (`:286`) is reached only by the refusing row, and its whole
  reach is `ImagePlus.show`'s `IJ.wait(25)` and the AWT menu bar a window installs on macOS.
  ADR 0001 pins the platform to Windows.
