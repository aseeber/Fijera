# `Process ▸ Binary`'s nine `ij.plugin.filter.Binary` rows

[#412](https://github.com/aseeber/PyFiji/issues/412). The code is
`src/pyfiji/ij1/binary.py`, `binary_processor.py`, `flood_filler.py` and
`byte_processor.py`'s new filter block; the assertions are `tests/test_binary_rows.py`.

`Erode`, `Dilate`, `Open`, `Close-`, `Median`, `Outline`, `Fill Holes`, `Skeletonize` and
`Options...` — nine of the submenu's fifteen rows, on one class. The other six are
`ij.plugin.Thresholder`'s two, already built, and `ij.plugin.filter.EDM`'s four, built by
[#351](https://github.com/aseeber/PyFiji/issues/351).

---

## 1. Eighteen measured cells, and not one of them contains a pixel this class wrote

`docs/wayfinder/command-effects.tsv:284-291` records the eight operational rows as `THREW`
on **both** specimens. The two arms do not agree about why, and the difference is two
methods wide:

| specimen | what stopped it | where |
| --- | --- | --- |
| a, 64x64x17 8-bit | `8-bit binary (0 and 255 only) image required.` | `Binary.showDialog:82-84` |
| b, 96x64x16 16-bit | `"Erode" requires an image of type: … 8-bit grayscale …` | `PlugInFilterRunner.java:420-426` |

Arm b **never reaches this class's own code**. `PlugInFilterRunner` calls `setup`
(`plugin_filter_runner.py:400`), takes the `DOES_8G | DOES_8C` in the returned flags to
`check_image_plus` (`:403`), and stops there — so `showDialog` is not called and the
message is the *runner's*, with the command name interpolated into it. Arm a passes that
check (8-bit is 8-bit) and stops one method later on `((ByteProcessor)ip).isBinary()`,
because the specimen carries a 51-199 threshold and intermediate greys.

So **the same eight rows refuse in two different places on the two specimens**, which is
what makes them specimen-dependent at all, and the sixteen cells between them say nothing
whatever about morphology. This is `edm.py`'s shape one class over — #351 found all four of
its rows stopping at `EDM.setup:130` — with the same consequence and the same remedy:
`Make Binary` and `Convert to Mask` are built (`thresholder.MENU_ROWS`) and produce exactly
an 8-bit plane of 0 and 255, so the far side of the guard is one click away and the rows are
answered by transcribing the class rather than by naming what is missing behind it.

Both refusals are reproduced exactly — message, abort flag, and nothing moved in
`command_survey.PRODUCED` — in `tests/test_binary_rows.py` §2, against the preconditions
`command_survey.precondition` rebuilds. The runner's message is built there out of
`PlugInFilterRunner.java:420-425` at test time rather than typed, so what is asserted is
ij1's own string.

**Two declared divergences, both inherited.** PyFiji's log line is `<<error>> <msg>` where
the cell reads `(Fiji Is Just) ImageJ: <msg>` — the app name is `imagej-legacy`'s patch and
is nowhere in the pinned tree — and `Macro canceled` is a thrown `RuntimeException` there
and `macro.aborted()` here. `edm.EDM.setup` declared the same two.

---

## 2. The ninth row's cell is one preference key, and it is invariant for two reasons

`Options...` is the only row of the nine the reference records as `OK`, at the **invariant**
tier, and its whole effect on both specimens is

    prefs=(+.binary.count=1)

That is `showDialog:75` — `Prefs.set(COUNT_KEY, count)` — and nothing else. No pixel, no
window, no log line. The `+` is the sweep saying the key was not in the team's
`IJ_Prefs.txt` before the click, which is checkable and checked: `grep binary
docs/wayfinder/ij-prefs-fixture.txt` finds nothing, so the 1 in that cell is ij1's own
default written straight back out.

**Why it is invariant is the part worth writing down.** `setup`'s options arm has three
tests and all three return the same `NO_IMAGE_REQUIRED` (`Binary.java:42-46`): no image, not
a `ByteProcessor`, not binary. Specimen a fails the third and specimen b fails the second —
two different reasons converging on one exit — and the runner then nulls `imp`
(`plugin_filter_runner.py:405-406`). So `showDialog`'s `if (imp!=null)` block at `:64-69`
never ran on either specimen, and **the dialog both cells measure has five widgets, not
eight**: two numeric fields, two checkboxes and the *EDM output:* choice, with no *Do:*
choice, no preview checkbox and no dialog listener.

`docs/wayfinder/macro-fork.tsv:284-291` attributes all nine rows to the same five
`showDialog` sites. Its verdict column is right on both counts — `refused` for the eight,
`one arm of two` for `Options...` — and its *sites* are a static reading of the class: an
attribution to lines eight of the rows never reached and to three widgets the ninth did not
build.

### One dialog site is missing from that attribution, and it is the only one outside `showDialog`

`Binary.java:47-48` runs `IJ.getNumber("Radius:", medianRadius)` for the `median` argument
alone, **in `setup`**. `setup` is called at `plugin_filter_runner.py:400` and
`check_image_plus` at `:403`, so on the 16-bit specimen the *Radius:* prompt is built and
disposed and *then* the row is refused for its bit depth. `Median` is therefore the one row
of the nine whose dialog is asked before the type check, and its cell records only the type
refusal — under macro options `show_dialog` disposes without showing, `invalid_number` is
false, and the default comes back.

`macro-fork.tsv` does not list it. Not repaired here: moving that reference is an edit with
its own blast radius and this is a reading of it, not a defect in this class. `IJ.getNumber`
itself is new (`ij.Ij.get_number`) and had no caller in PyFiji before this ticket.

**And the dialog could not have supplied it anyway.** `Binary.java:18`'s *Do:* choice offers
`Nothing`, `Erode`, `Dilate`, `Open`, `Close`, `Outline`, `Fill Holes`, `Skeletonize` — no
`Median`. So the one row whose parameter lives outside `Binary Options` is also the one the
preview cannot produce.

---

## 3. Two tables that look like each other and are not

The menu registers nine arguments; the *Do:* choice offers seven operations. They disagree
in three ways and no two of them are the same rows:

* **one label**: the choice says `Close` where the menu draws `Close-`, and lower-casing it
  lands on exactly the menu's `close` — so that row disagrees about its label and agrees
  about its argument;
* **two arguments**: `Fill Holes` and `Skeletonize` are drawn identically by both and
  lower-case to `fill holes` and `skeletonize` where the menu registers `fill` and `skel`.
  That is the whole reason `run:127-131` matches those two with `startsWith` and the other
  five with `equals`;
* **one row in neither direction**: `Median`, above.

`dialogItemChanged:109` is where the choice becomes an argument (`arg =
operation.toLowerCase()`), so a transcription that normalised the two tables onto each other
would make `Fill Holes` unreachable from the preview and `fill` unreachable from the menu.
Asserted in `tests/test_binary_rows.py` §1 against `IJ_Props.txt` and `Binary.java:18`.

---

## 4. `Prefs.padEdges` has five sites in all of ij1 and not one of them is a save

    Binary.java:62        a checkbox default
    Binary.java:97        that checkbox's answer
    Prefs.java:116        public static boolean padEdges;      (no initialiser)
    ByteProcessor.java:693, :697   the two arms of filterEdge's branch

No load line, no save line, no bit in either options word. So it is one dialog's field
consumed by one method, and it dies with the JVM.

**That is half of why `Options...`' cell moves one key and not three.** Its dialog carries
two checkboxes: *Black background*, which is `prefs.BLACK_BACKGROUND_BIT`, a loaded member
of `prefs.options`; and *Pad edges when eroding*, which is this, and which has no name in
the file to move. The third parameter, *Count (1-8)*, is `.binary.count` and is the one that
appears.

`prefs.pad_edges` is therefore a module-level `bool` and not a `Key` or a `Bit` — the shape
`prefs.disable_undo` already has, and for the same stated reason: either carrier would claim
a provenance ij1 does not have. Unlike `disable_undo` it is cleared by `prefs.reset()`,
because its writer is a **built row** rather than a macro function PyFiji cannot run.

**What the branch decides.** `filterEdge:693-705` is three-way and asymmetric:

| condition | a read off the edge answers |
| --- | --- |
| `(!padEdges && ERODE) \|\| DILATE` | background |
| `padEdges && ERODE` | foreground |
| anything else | the nearest pixel (replication) |

`DILATE` takes the first arm *whatever the preference says* — `|| type==DILATE` sits outside
the `padEdges` test — so the checkbox labelled *when eroding* really does mean when eroding,
and `Close-` (dilate then erode) feels it on its second half only. Both halves are asserted.

---

## 5. Three things about the morphology a reader will guess wrong

**`Median` is a mean.** `median:169-173` is `RankFilters.MEAN`, not `MEDIAN`, followed by
`threshold(128,255)`. On an image of 0 and 255 a mean over the kernel thresholded at 128 *is*
a majority vote of the neighbourhood, so the row's label is right about the effect and wrong
about the mechanism — and the two part company on ties. It is the single line of this class
most likely to be ported wrong, and `tests/test_binary_rows.py` §7 asserts it from both ends:
the Java says `MEAN`, and the arm's output equals the mean pipeline on a specimen where the
mean and the median disagree.

The `threshold(128,255)` after it is the **two-argument** override,
`byte_processor.threshold_two`, which is whole-array and roi-blind. So a `Median` inside a
selection filters the selection and re-thresholds the whole plane.

**A larger *Count* erodes less.** `ByteProcessor.filter`'s erode arm takes the background
only when **at least** `count` of the eight neighbours are background, so raising the count
makes the operation weaker — the opposite of what *Count (1-8)* suggests. Asserted as a
monotone chain over all eight values, because a transcription that inverted the comparison
would still pass a single-count check.

**`Open` is not `iterations` open operations.** `run:134-140` calls `doIterations` twice and
`doIterations` carries the loop, so *Open* at `iterations == 2` is two erosions followed by
two dilations and not two erode/dilate pairs. At 1 the two readings coincide, which is why
the assertion runs at 2 and 3 as well.

Three smaller ones, all transcribed and all asserted: `skel` is the only argument that calls
`ip.resetRoi()` (`:130`), so `Skeletonize` ignores the selection and the other six honour it;
`Binary.outline` inverts the pixels either side of `BinaryProcessor.outline` because that
method hard-codes *white is background* and `Prefs.blackBackground` has no other way in; and
`BinaryProcessor.process` has **no `filterEdge`** where `ByteProcessor.filter` has four, so
`Outline` leaves the image's one-pixel border exactly as it found it.

`thin`'s two details are the ones that break a port: `bgColor` is `-1` and not `255`, because
`p5 = pixels2[offset]` has no `&0xff` and the whole method compares signed bytes; and the
neighbourhood index is a **clockwise** walk from the top-left (`p4` carries 128, `p6` carries
8), where raster order would give them 8 and 16. A table written for one indexing and read
with the other is a different function at almost every entry. `BinaryProcessor` also carries
a **second** 256-entry table for *"stuck"* pixels, run to exhaustion after the first; a
skeletonize that stops at one table is a different function on most images.

---

## 6. What is still owed: no reference holds ij1's own morphology

**Every one of the eighteen measured cells stopped at a guard, so no committed reference
contains a single pixel `Binary` produced.** The ticket priced itself at *"1 purpose-built
reference"*, and this landing does not carry one.

The reason is a boundary rather than a judgement: the reference would be a
`tools/binary_reference.js` run as

    "C:/Utility/Fiji.app/java/win64/.../jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/binary_reference.js

which is the no-lock door `tools/rank_filters_reference.js` and thirty other instruments use
(`tools/fiji_locks.py --census`'s *needs no lock* group), and the unattended session that
resolved #412 is denied out-of-tree execution at the permission layer. It needs neither the
`fiji-session` nor the `desktop` lock and it is a *ticket*, not a hazard.

Until it is taken, the morphology has three oracles and they are stated for what they are:

1. **The two thinning tables are re-extracted from `build/ij1src` at test time** and compared
   against the transcription, so 512 digits nobody can proof-read have an external check
   rather than a claim. So is `thin`'s bit-weight table, read out of the Java's own
   `index |= n` lines.
2. **A second implementation.** `tests/test_binary_rows.py::_filter_scalar` is
   `ByteProcessor.filter`'s scalar `p1..p9` walk written straight from the Java, and the
   shipped vectorised form is compared against it over six specimens x two operations x three
   counts x four rois x both `padEdges`. That is not as good as ij1's bytes and it is not
   nothing: the vectorised form's first draft disagreed with it on every image, because the
   nine shifted views were one column too wide.
3. **Properties that a truncated algorithm fails** — a one-pixel plus sign survives
   skeletonize unchanged and a block does not, skeletonize and fill are idempotent, and the
   erode strength is monotone in the count.

What none of the three can tell you is whether the *reading* of the Java is right. That is
what the jjs run would settle, and it is what this document owes.

**A smaller thing left standing.** `docs/wayfinder/macro-fork.tsv`'s site list for this class
misses `IJ.getNumber` at `Binary.java:48` — see §2. It is a reference edit, not a code fix,
and it belongs with whoever next re-derives that table.
