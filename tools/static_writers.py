"""Which statics a driven row writes and a later row inherits — #189, and no launch was needed.

    python tools/static_writers.py            # the report
    python tools/static_writers.py --write    # rebuild docs/wayfinder/static-writers.tsv
    python tools/static_writers.py --check    # the census still holds
    python tools/static_writers.py --arm      # the arithmetic, both values of the flag

`docs/agents/measuring.md` carries the rule this acts on, written for
[#163](https://github.com/aseeber/PyFiji/issues/163) before any instance existed: *a reference row
whose plugin keeps its decision in a private static needs that static as a column, per pass.*
[#185](https://github.com/aseeber/PyFiji/issues/185)'s re-take produced the instance. This module
answers what the reference does about it, and **the answer is not a column.**

THE MEASUREMENT, AND IT REPRODUCES FROM THE BYTES
--------------------------------------------------
`Image ▸ Type ▸ 8-bit` on the 16-bit specimen records `img.px=95e1f19c>1bffa7ef` in the committed
reference and `95e1f19c>e7290977` in the one it replaced — same input digest, same display range on
both sides (`img.dmin=60000>0`, `img.dmax=65535>255`), different output. Every step between the two
is arithmetic, so **which flag produced which digest is answerable with no Fiji at all**:
`buildSpecimenB` is 16 stated formulas, `reset()`'s undoable edit is one pixel, `stackDigest` is
sha256 over the slices' bytes, and `StackConverter.convertToGray8` reads the display range once and
calls `TypeConverter.convertShortToByte` per slice. `eight_bit()` does that and lands on both
committed digests exactly:

    doScaling=true   -> e7290977    the reference this one replaced
    doScaling=false  -> 1bffa7ef    the committed reference

So the cause is `ImageConverter.doScaling` — proved, not read — and the before-value `95e1f19c`
falls out of the same model, which is what licenses trusting it.

**And the committed cell is a blank white stack.** With `doScaling=false`,
`convertShortToByte`'s else-arm is `value = px & 0xffff; if (value > 255) value = 255`, and every
value in specimen b sits at or above 60000. `1bffa7ef` is the digest of 98 304 bytes of `0xFF`,
which `check()` asserts. A transcription asked to match that cell would be asked to reproduce the
harness.

THE WRITE AND THE READ WERE IN DIFFERENT JVMs, WHICH IS THE SHARPER FACT
------------------------------------------------------------------------
`Edit ▸ Options ▸ Conversions...` is table row 130 and `8-bit` is 145, so the obvious story is *15
rows earlier in the same sweep*. That is not what happened. `command-effects-env.tsv` at the old
reference's commit records **132 rows already recorded before this launch** — the two controls plus
130 labels — so the launch that measured `8-bit` began at table row 133, skipped `Conversions...` as
already done, and carried the JVM default. The current reference has **0** on both halves, so its
`Conversions...` and its `8-bit` are in one JVM and the write landed.

**A resume boundary is therefore a silent precondition change**, and the value a cell records
depends on where a multi-launch sweep happened to break. `resume_boundaries()` reads both numbers
off the committed env tables rather than restating them, and `findings()` fires if either moves.

THE EXPOSURE IS MEASURED RATHER THAN ARGUED, AND IT IS ONE ROW
--------------------------------------------------------------
That boundary is a natural experiment nobody designed. Every static a row at table position <= 132
wrote was **absent** from the launch that recorded rows 133-424 of the old reference and **present**
in the current one: 292 rows measured under two different values of the same flags, same specimen,
same precondition, same order. `experiment()` takes every row whose `img.px` after-value moved
between the two references, keeps the ones in the tail, and subtracts
`cell_reproducibility`'s committed census of cells that do not reproduce across two sweeps of one
specimen. The residue is **one cell**: `8-bit`'s.

The subtraction is a committed table and not a judgement, which is the whole reason this reads as a
measurement. `Add Noise`, `Add Specified Noise...` and `Salt and Pepper` moved because ij1 does not
seed its `Random` ([#188](https://github.com/aseeber/PyFiji/issues/188), `sampled_cells`); `Capture
Screen` and `Capture Delayed...` moved because they digest the desktop. None of the five is
attributable to a static and none of the five had to be argued away by hand.

**And the attribution of the residue is by construction, not by elimination.** Two writes sit in
the old reference's already-recorded prefix, `Conversions...`'s and `Page Setup...`'s, and the
arithmetic above names which one moved the cell.

THE POPULATION, AND WHY IT NEEDS NO REACHABILITY
-------------------------------------------------
#189 asked whether to wait on [#164](https://github.com/aseeber/PyFiji/issues/164) and
[#179](https://github.com/aseeber/PyFiji/issues/179), which are open against `arg_reach`'s
soundness. It does not have to: the reference's own `klass` column already names the class each row
sends to, so the write side is a scan of *named* files and not a reachability question. Three
narrowings, each of them a count:

1. **A checkbox is the only widget whose macro value is not the identity.** `GenericDialog`'s six
   other readers pass the widget's own text as `Macro.getValue`'s default, so an absent key reads
   back what the dialog was showing. `getNextBoolean` reads `cb.getState()` and **discards** it
   (`GenericDialog.java:1340-1354`), and no key of the harness's options string can match — so
   every checkbox of every dialog in the reference read `false`. `command_effects.js`'s `OPTIONS`
   header is the authority. That is why this scan is checkbox-only: an argument, not an omission.
2. **A write only changes something if the static's default is not already false.** The scan reads
   the field's initialiser out of the tree, and most of the writes are the identity.
3. **A write only escapes its row if a different row can read it.** A static declared in another
   class is read from wherever that class is reached; a static declared in the writer's own class
   is read only inside it, so it escapes exactly when the class holds another driven label.
   **"Another driven label" means another label in THIS reference**, which #223 made explicit as
   the `holds` column: fifteen writes are confined because their class has one row in this sweep,
   not because ij1 makes them so.

`unmeasured` NAMED THE EVIDENCE AND SAID NOTHING ABOUT THE WRITE
----------------------------------------------------------------
Eleven of the escaping writes carried that one word, and
[#223](https://github.com/aseeber/PyFiji/issues/223) asked what each of them actually owes. Four
things came back, and three of them changed the census rather than only its wording.

**Two of the eleven were not writes.** `Thresholder.java:183-184` assigns to method-*locals*
declared at `:166-167`, which shadow the private statics of the same name; the compiled class has
one `putstatic` in `<clinit>` and no `getstatic` anywhere. So a sixth of the population was an
artefact of this scan, and `changing` went 28 -> 26 — **down**, which is the direction a census is
least likely to notice on its own. `_LOCAL` and `SHADOWED` are the fix and its pin.

**Three more were already measured, in the writer's own cell.** `GelAnalyzer.java:160-162` folds
its three flags into one `options` integer and `:165` does `Prefs.set("gel.options", options)`, so
the value lands in the preferences table — which the reference records. Row 363's own cell reads
`prefs=(+.gel.options=0)`, and the `0` *is* the three flags. `escapes_to_prefs` derives that, and
the clause beside it holds the reading to the committed cell rather than to the source alone.

**And the obvious derivation for the rest is refuted by this census's own control.** The bounded
question #223 proposed — which later rows' classes *name* the field — returns **zero** for
`ImageConverter.doScaling`, the write proved above to have moved a cell 292 rows downstream, and
zero for `Printer.center` as well. `doScaling` is a `private static` read through `getDoScaling()`:
no file names it, so no scan for the name can find its readers. A bound that scores both known
answers as unreachable is not a bound, and shipping it would have replaced `unmeasured` with
something worse — a derived-*looking* claim that is false. The six remaining verdicts are
therefore authored, in `AUTHORED`, with the control asserted by `findings()`'s `bound` clause so
the licence for authoring them cannot rot quietly.

**The second axis is `HOLDS`, and it is the finding that generalises.** Nine of the eleven
verdicts, reviewed adversarially, stated a property of *the application* where only a property of
*this sweep* had been shown: a different menu order or a different specimen flips them. Only
`HyperStackConverter.splitRGB` is closed under any row set, because its one reader is a
re-invocation of the writer's own command. That distinction had no column, so it could not be
seen — including for the fifteen `confined to its own row` rows, whose scope is decided by how
many labels the class happens to have *in this reference*.

WHAT THIS SCAN CANNOT SEE, NAMED RATHER THAN LEFT TO BE DISCOVERED
------------------------------------------------------------------
* **One level.** A write at the row's own class is found, including `Cls.setX(gd.getNextBoolean())`
  where the setter is elsewhere. A static a *callee* writes from a dialog of its own is not.
* **The click arm.** This is a census of what the harness's arm wrote. A click writes whatever the
  user ticked, so the population is the same and the values are not.
* **Fiji's jars.** The scan is the pinned ij1 tree; a plugin static is out of reach, and
  `install_drift` is the tool that knows what is installed.
* **Reflection, and a write outside a `run`/dialog method.** `Straightener.java:63-68` sets
  `doScaling` false and back to true around a composite stack conversion, which is a write this
  scan attributes to no checkbox because there is none — it is listed in `HAND_WRITES` so the
  reader meets it here rather than believing the census is the whole of the write side.
* **Which arg reaches the write, where the dispatch is not a chain.** A class whose `run(String
  arg)` tests `arg.equals("x")` and calls a method gives the write a label; otherwise every label
  of the class carries it, which over-counts the exposure and never under-counts it — **and that
  second half is now a property rather than a coincidence, which is what #233 changed.** It is
  true when a *wrong* attribution can only be the empty one, and it was not: an attribution comes
  from looking the enclosing method's name up in the dispatch map, and both readings of that
  sentence used to answer with things that are not method names at all. See below.

THE SAFE DIRECTION WAS A COINCIDENCE, AND IT HAD THREE CHANNELS RATHER THAN ONE
--------------------------------------------------------------------------------
[#233](https://github.com/aseeber/PyFiji/issues/233) asked whether `_METHOD` matching `if (` and
`for (` lines as methods costs anything, given that all eleven writes it mis-reads come out with
`arg=''` and fall back to *every label of the class carries this write*. The answer is that the
direction is what mattered and the direction was not guaranteed. An attribution is
`dispatch[_enclosing(...)]`, so a *wrong* name that happens to be a key attributes the write to
one label and drops the rest — which under-counts, in the one direction the bullet above says
this scan never fails in. Three channels, all three now closed, and **not one committed cell,
column or verdict moved**: the census is row-for-row what it was, and `PINS` did not move.

1. **The enclosing method.** `_METHOD` reads 2779 matches over the reference's classes, 793 of
   them with a name of two characters or fewer, and **938 that are not a method opening at all**.
   The reason a keyword blacklist cannot fix it is the shape rather than the list: its leading
   `(?:public|…|\\w)` eats the keyword's first character, so `if (` arrives as the name `f`,
   `switch (` as `witch` and `while (` as `hile`, and **927 of the 938 would survive
   `macro_fork._NOT_A_METHOD` as written**. `_enclosing` walks braces instead. `regex_reading()`.
2. **The collision, and the tree holds one.** `NewPlugin.java:71` is `else if (…) {`, from which
   `_METHOD` reads the name `if` — and `NewPlugin`'s dispatch map held exactly one key, also `if`,
   because `_DISPATCH` crossed a line to find an identifier and a `(`. Nothing was mis-attributed
   only because no write sits in that branch. 150 of the raw map's 192 entries over these classes
   name no method the class declares; `dispatch_map` drops them, so the collision can no longer be
   formed rather than merely not being formed today. `dispatch_split()`.
3. **One method, two args.** `{method: arg}` let the last `arg.equals` win, so a method reached
   from two labels kept one of them. `ij.plugin.Binary`'s `doIterations` (`open`, `close`) and
   `ij.plugin.Zoom`'s `waitUntilActivated` are the two sites; neither class holds a write, so this
   too was inert. The map carries a set now, and `DISPATCH_KEYS` pins the two.

**And `_method_start` walks raw braces**, counting the ones inside comments and string literals
too. 15 of the reference's 154 classes have such a brace and **none of them moves a write site's
window**, so #223's shadow reading is unaffected — `raw_brace_sites()` is that zero, asserted, so
a `SHADOWED` pin that moved because a comment gained a brace could not read as a source change.

WHAT THE REFERENCE SHOULD DO, AND IT IS NOT A COLUMN
-----------------------------------------------------
**Refused: a column per static.** It costs a third re-take — a new snapshot key restates
`after_all` on every row — and it buys a value a build ticket must not build against. Recording
`doScaling=false` beside `img.px=1bffa7ef` makes the cell *legible* and leaves it *unusable*: a
transcription reproduces what a click does, and a click has `true`. ADR 0014 already names
`ImageCalculator`'s four statics as needing columns, and they need the same thing this one does.

**The fix is at the precondition, and the count is what makes it bounded.** `reset()` already
restores one class's statics by reflection — `resetWindowCascade()` over `ImageWindow`'s
`xbase/count/xloc/yloc` — so the mechanism exists and has a precedent in the same function.
#163 priced resetting as unbounded, and that was a claim about resetting *every plugin's cached
copy of a preference*, which is a larger set than this one. This census is the smaller set: the
statics a **driven row** changes. Read the size off `report()`.

**But it must not ride #209's re-take.** Changing the precondition costs a drive, and bundling the
owed ones is the obvious economy. It is the wrong one here:
[#209](https://github.com/aseeber/PyFiji/issues/209)'s re-drive *is* the measurement of what the
dismisser fix changed, and a drive carrying two precondition changes cannot attribute a moved cell
to either of them. So this is a drive of its own, after that one, and the cost is stated rather
than optimised into somebody else's control.

**And for `8-bit` specifically the reference is not the evidence anyway.** ADR 0014's rule is that a
`specimen-dependent` row owes a purpose-built reference, and `Image ▸ Type ▸ 8-bit` has one:
`docs/wayfinder/convert-reference.tsv`, 23 plane digests from milestone 1, taken with the flag at
its startup value. The contaminated cell is not what that row is built against and never was.

TWO COMMITTED CLAIMS THIS FOUND WRONG, AND THEY ARE WHY NOBODY SAW IT
----------------------------------------------------------------------
`src/pyfiji/ij1/prefs.py`'s `DO_SCALING` note read *"Never written."* and
`src/pyfiji/ij1/image_converter.py`'s header read *"nothing writes it"*, both meaning nothing
*persists* it and both reading as nothing assigns it. `Options.java:186` assigns it, and the
reference has the measured consequence. Both are corrected in place, and `check()`'s `spelled`
clause greps for the old wording so the correction cannot be undone quietly.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import csv
import functools
import hashlib
import io
import pathlib
import re
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
EFFECTS = WAYFINDER / "command-effects.tsv"
ENV_JOINED = WAYFINDER / "command-effects-env.tsv"
ENV_HALVES = (WAYFINDER / "command-effects-env.a.tsv", WAYFINDER / "command-effects-env.b.tsv")
CENSUS = WAYFINDER / "cell-reproducibility.tsv"
ASSET = WAYFINDER / "static-writers.tsv"
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

#: The commit whose `command-effects.tsv` this reference replaced. It is the other arm of the
#: natural experiment, and it is named rather than copied into the tree: `git show` is how
#: `caution_numbers` already reads a committed past state.
OLD_REF = "72eb309"

#: The row of the old reference's env table that says the sweep resumed, and the field both
#: current halves must read 0 on. A resume boundary is a precondition change nothing else records.
RESUMED = "rows already recorded before this launch"

COLUMNS = ("writer", "klass", "arg", "target", "site", "default", "wrote",
           "scope", "named_by", "rows_after", "covered", "verdict", "holds", "instead")

#: What a write's reach is, in three values. `its own row` is the harmless case and it is the
#: majority; the other two are what the census is for.
SCOPES = ("outside its class", "its class's other rows", "its own row")

#: Closed, because a verdict a reader has to interpret is the defect #171 landed on.
#:
#: **`unmeasured` split into three by [#223](https://github.com/aseeber/PyFiji/issues/223)**, and
#: the split is the ticket's whole answer: *unmeasured* named the state of the evidence and said
#: nothing about the write, so eleven rows carried one word for four different situations. What
#: replaced it says which.
VERDICTS = (
    "confined to its own row",
    "measured: a later cell moved",
    "measured: no later cell moved",
    "recorded in the writer's own cell",
    "no later reader",
    "read by a later row, no term can carry it",
)

#: **How strong a verdict is**, and it is a separate axis on purpose. Nine of the eleven verdicts
#: #223 reviewed stated a property of *the application* where only a property of *this sweep* had
#: been shown -- a different row order, or a different specimen, would flip them. Folding that
#: into `VERDICTS` would have doubled it; naming it here keeps both closed and lets a reader see
#: at a glance which claims survive the reference being re-taken.
HOLDS = ("the application", "this sweep's order", "this sweep's specimen", "-")

#: The six writes whose verdict is **authored**, with the reason it may be, keyed by target. The
#: licence is `HAND_WRITES`': each is a reading a scan cannot do, and the alternative is a scan
#: that would be unsound in the direction that matters.
#:
#: **The scan cannot do it, and the census's own control is the proof.** The obvious derivation --
#: which later rows' classes *name* the field -- returns **zero** for `ImageConverter.doScaling`,
#: the one write this census records as having moved a cell 292 rows downstream. `doScaling` is a
#: `private static` read through `getDoScaling()`, so no file names it and no scan for the name
#: can see its readers; `Printer.center`, the other measured write, also scores zero. A bound
#: that scores both known answers as unreachable is not a bound, and shipping it as a verdict
#: would have retired `unmeasured` for something worse: a derived-looking claim that is false.
#: `named_by` is kept as a column so the reading is visible and so is its zero.
AUTHORED = {
    "HyperStackConverter.splitRGB": (
        "no later reader", "the application",
        "the only reader is convertStackToHS (HyperStackConverter.java:164), entered only from "
        "run(\"stacktohs\") -- the writer's OWN command -- so the reader set is closed under any "
        "row set, not merely under this one. convertHSToStack (:296) never names it."),
    "Resizer.constrain": (
        "no later reader", "this sweep's order",
        "the one later Resizer row is Crop, whose arg takes Resizer.java:69-74 and skips every "
        "read (:80, :98, :128, :134, and :138's explicit `!crop && constrain`). The field is "
        "private static and no other class names Resizer's fields, so depth 2 adds nothing. "
        "Order-bounded: a second non-crop Resizer row after :158 would reopen it."),
    "Resizer.averageWhenDownsizing": (
        "read by a later row, no term can carry it", "this sweep's specimen",
        "TWO later rows reach a read, which is what the one-level scan misses. Crop (depth 1) "
        "falls into Resizer.java:152-153's StackProcessor.resize, and Scale... at row 214 "
        "(depth 2) does `new Resizer().setAverageWhenDownsizing(...)` at Scaler.java:161-163 "
        "into zScale, which reads the static at :294/:321/:357. Nothing moves because neither "
        "row downsizes on this specimen -- give the sweep a smaller target and it would."),
    "Prefs.intelByteOrder": (
        "read by a later row, no term can carry it", "this sweep's order",
        "the write is a real flip: Prefs.java:94 defaults it TRUE. Row 396 reads it at depth 1 "
        "(JavaProperties.java:111) into the Properties window, whose text the reference records "
        "only as a title in `wins`. TiffEncoder.java:27 and FileSaver.java:494/531 make `files` "
        "able to carry it, and no row in this order writes a TIFF after row 132 -- so this is "
        "unrecorded by the row order, not un-recordable."),
    "PlotWindow.interpolate": (
        "no later reader", "this sweep's specimen",
        "row 355 Plot Profile reaches ProfilePlot.java:185's "
        "`ip.setInterpolate(PlotWindow.interpolate)` at depth 2, and it would move img.px -- but "
        "only for a LINE roi, and the sweep's single precondition carries a rectangle. That row "
        "is already tiered specimen-dependent, which is the same fact from the other side."),
    "Prefs.showAllSliceOnly": (
        "no later reader", "this sweep's order",
        "every read (ImagePlus.java:3259, ImageCanvas.java:331 and :1664, PointRoi.java:224) "
        "gates overlay painting rather than recorded state, and no row after 368 reaches one. "
        "Order-bounded and prep-bounded both: the reads are live in the application."),
}

#: Statics a menu row's class writes with no checkbox in sight, so the checkbox scan cannot find
#: them. Authored, and the reason it may be authored is that each is a *balanced* write -- set and
#: restored inside one method -- so it changes nothing a later row can read unless the method
#: throws between the two. Named here so the census is not mistaken for the whole write side.
HAND_WRITES = {
    "ij/plugin/Straightener.java:63-68":
        "ImageConverter.setDoScaling(false) then (true) around a composite stack conversion. "
        "`Straighten...` is table row 120 and THREW on both halves before reaching the composite "
        "branch, so it wrote nothing either way -- but an exception between the two lines would "
        "leave the flag false for every row after it.",
    "ij/macro/Functions.java:2960":
        "restoreSettings() writes ImageConverter.setDoScaling from saveSettings()'s copy. Macro "
        "language only: no menu row reaches it, and `Functions.java:4779` is the "
        "setOption(\"ScaleConversions\") writer, also macro-only.",
}

#: The one row of the reference this census has a measured consequence for, and what a build
#: ticket reads instead of its cell. Both digests are DERIVED by `eight_bit()`; neither is spelled.
MEASURED_ROW = "8-bit"
MEASURED_FIELD = "ImageConverter.doScaling"
PURPOSE_BUILT = "docs/wayfinder/convert-reference.tsv"

#: The two rows #189 named beside `8-bit` as having "moved the same way". They did not, and the
#: refutation is the experiment: both cells are byte-identical across a 292-row window in which the
#: flag differed, so neither reads it. Held here so the refutation is checked and not merely told.
REFUTED = ("Plot Profile", "Analyze Line Graph")

#: The old wordings, so a correction cannot be quietly undone. Each is a claim this ticket measured
#: false, and all three are the same conflation: *not persisted* is not *not assigned*, and *not
#: true at startup* is not *never true*. A pair rather than a dict, because one file carried two.
SPELLED = (
    ("src/pyfiji/ij1/prefs.py", "Never written."),
    ("src/pyfiji/ij1/image_converter.py", "nothing writes it"),
    ("src/pyfiji/ij1/image_converter.py", "cannot be true in 1.54p"),
)

#: The specimen `command_effects.js` writes for pass b, as 16 formulas rather than as a file.
#: `buildSpecimenB` (`command_effects.js`), and the numbers are the reference's own.
SPEC_B = {"w": 96, "h": 64, "n": 16, "dmin": 60000, "dmax": 65535}

#: **`changing` 28 -> 26 and `outliving` 13 -> 11 by
#: [#223](https://github.com/aseeber/PyFiji/issues/223)**, and the two rows that left were never
#: writes: `Thresholder.java:183-184` assigns to method-*locals* that shadow the statics of the
#: same name (`_LOCAL`, `SHADOWED`). Both were among the eleven this census called `unmeasured`,
#: so a sixth of that population was an artefact of the scan rather than a gap in the evidence.
#: The pins move DOWN here, which is the direction a census is least likely to notice.
#:
#: **`writes` joined them in [#233](https://github.com/aseeber/PyFiji/issues/233), and it joined
#: them because it was the one figure with no oracle.** #223 moved `changing` and `outliving`
#: down by two and corrected both in ADR 0014's table in the same commit -- and left the row
#: *above* them, `checkbox writes to a static boolean`, reading 113 when the scan derives 111.
#: The two shadowed sites came out of that total as well. Nothing could see it: the total was
#: printed by `report()` and pinned nowhere, so the ADR was the only place it was written down
#: and the ADR is prose. See `adr_figures`.
PINS = {"writes": 111, "changing": 26, "outliving": 11, "covered": 2, "residue": 1,
        "identity": 85}

#: **What `_METHOD` read, pinned so the reading it replaced stays refutable** (#233). Every value
#: is `regex_reading()`'s; the two the ticket measured are `matches` and `short`, and the two that
#: decided the fix are `unfiltered` -- a keyword list cannot catch a fragment of a keyword -- and
#: `collisions`, the single site in the reference's classes where a bogus name is also a dispatch
#: key. That site is `NewPlugin.java:71`, and it carries no write, so the module's
#: *never-under-counts* claim was true by coincidence for as long as it stood.
REGEX_READING = {"matches": 2779, "short": 793, "bogus": 938, "nested": 69, "unfiltered": 927,
                 "moved": 29, "collisions": 1}

#: What `dispatch_map`'s two narrowings cost, and both are zero against the committed census.
#: `ghost` is 150 of 192 raw entries: nearly four fifths of what `_DISPATCH` reads over these
#: classes names no method they declare. `collapsed` is the other channel -- one method reached
#: from two args -- and it is pinned rather than only fixed, because a third entry appearing in a
#: class that *does* hold a write would be a live under-count.
DISPATCH_KEYS = {"declared": 42, "ghost": 150,
                 "collapsed": ("Binary.doIterations", "Zoom.waitUntilActivated")}

#: ADR 0014's figures table, by the phrase each row opens with. The ADR is where these five
#: numbers are quoted for a reader who never runs the tool, which is what made #223's stale 113
#: invisible -- so the table is read back and compared rather than maintained by hand.
ADR = ROOT / "docs" / "adr" / "0014-evidence-tiers.md"
ADR_FIGURES = (("checkbox writes to a", "writes"),
               ("of those, the **identity**", "identity"),
               ("writes that change something", "changing"),
               ("writes that outlive the row that made them", "outliving"),
               ("covered by the natural experiment", "covered"))

_FIELD = re.compile(
    r"^[ \t]*(?:public|protected|private)?[ \t]*static[ \t]+(?:final[ \t]+)?"
    r"(?:volatile[ \t]+)?boolean[ \t]+([A-Za-z_$]\w*)[ \t]*(=[^;]*)?;", re.M)
_BOOL = re.compile(r"(\w+(?:\.\w+)?)\s*=\s*gd\.getNextBoolean\(\)")
_SETCALL = re.compile(r"(\w+)\.(set[A-Z]\w*)\s*\(\s*gd\.getNextBoolean\(\)\s*\)")
_SETTER = re.compile(r"static\s+\w+\s+(set[A-Z]\w*)\s*\([^)]*\)\s*\{([^}]*)\}")

#: **The superseded reading of *which method is this line in*, kept because its refutation is a
#: measurement** ([#233](https://github.com/aseeber/PyFiji/issues/233)). `_enclosing` used to
#: return the last match of this before the write; it now walks braces, and this pattern is here
#: only so `regex_reading()` can re-derive what that cost. Do not point anything at it again --
#: `REGEX_READING` says why in six numbers, and the sharp one is `unfiltered`.
_METHOD = re.compile(r"^[ \t]{1,2}(?:public|protected|private|void|static|\w)[\w \t<>\[\],$]*?"
                     r"([A-Za-z_$]\w*)[ \t]*\([^;{)]*\)[ \t]*\{", re.M)

#: `arg.equals("x")` and the name of what the arm calls. **The captured name is now required to be
#: a method the class declares** (#233): 150 of this pattern's 192 entries over the reference's
#: classes name neither a declared method nor anything else -- `Animator`'s `e <- 'next'`,
#: `Clipboard`'s `y <- 'copy'` -- because `[^;{]*` will cross most of a line to reach an
#: identifier and a `(`. They were inert only because no `_enclosing` answer could equal them,
#: which was a property of the *other* regex rather than of this one. See `dispatch_split`.
_DISPATCH = re.compile(r'arg\.equals\("([^"]+)"\)[^;{]*\{?\s*([A-Za-z_$]\w*)\s*\(')
_ASSIGNED = re.compile(r"(\w+)\s*=")

#: A comment or a string/char literal, so a `{` inside one cannot move the brace walk. Leftmost
#: alternation is what makes the order right rather than lucky: at a `"` the string arm is tried
#: first, so `"http://x"` is a literal and not the start of a comment, and at a `/` the comment
#: arms are tried first, so `// "unclosed` is a comment and not an unterminated string.
_LITERAL = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)

#: A method header, read **backwards from its opening brace** rather than forwards from a line
#: start. The `$` anchor is the whole of the precision: the name has to be followed by a parameter
#: list, an optional `throws`, and then the `{` itself.
_HEADER = re.compile(r"([A-Za-z_$]\w*)[ \t]*\([^;{}]*\)[ \t\r\n]*(?:throws[\w ,.\r\n\t]*)?$")

#: A name no method may have. **Depth is what really refuses these** -- a control statement's
#: brace is at depth 3 or deeper inside a method, and `method_openings` only asks about depth 2 --
#: so this is the second lock and not the first. It is worth having because the first one is a
#: brace count, and a construct the mask does not know about would move it by exactly one.
#:
#: A keyword list works *here* and could not have been bolted onto `_METHOD`, which is the whole
#: of `REGEX_READING["unfiltered"]`: reading backwards from the brace, `else if (x) {` offers the
#: name `if`, intact and refusable. Reading forwards from a line start, `_METHOD`'s leading `\\w`
#: has already eaten the `i` and offers `f`.
_NOT_A_METHOD = frozenset({"if", "for", "while", "switch", "catch", "return", "new", "else", "do",
                           "synchronized", "try"})

#: A newline, so a count of them can be written inside an f-string chain without escaping.
_NL = chr(10)

#: `Prefs.set(KEY, VAR)` -- the second argument is what `escapes_to_prefs` traces back to the
#: field. A literal second argument (a number, a string) cannot carry a flag and does not match.
_PREFS_SET = re.compile(r"Prefs\.set\s*\([^,]+,\s*([A-Za-z_$]\w*)\s*\)")

#: A **method-local declaration** of a name, which shadows a static of the same name for the rest
#: of the method. `(?:boolean|int|double|String)\s+NAME\s*[=;]` -- a type in front of the name is
#: what separates a declaration from an assignment, and it is the whole of the check.
#:
#: **This exists because the scan had two false positives and nothing could see them**
#: ([#223](https://github.com/aseeber/PyFiji/issues/223)). `Thresholder.java:23-24` declares
#: `private static boolean fill1/fill2`, and `:166-167` declares method-*local* `boolean fill1`
#: and `boolean fill2` inside `applyThreshold`; the assignment the census recorded at `:183-184`
#: binds to the locals. Confirmed in the shipped bytecode: the only instruction touching either
#: field in the whole class is a `putstatic` in `<clinit>`, and there is no `getstatic` anywhere.
#: So the census carried two rows for writes that do not happen, and both were among the eleven
#: it called `unmeasured` -- an unmeasured write that is not a write at all.
_LOCAL = r"\b(?:boolean|int|long|double|float|String)\s+%s\s*[=;]"
_PX = re.compile(r"img\.px=([0-9a-f]+)>([0-9a-f]+)")


class Refusal(RuntimeError):
    """A derivation that cannot be completed, raised rather than papered over with a default."""


#: Memo for the three expensive reads: ~600 source files, and two `git show`es. `findings()` runs
#: the whole derivation twice over -- once for the census and once for the pins -- and a test
#: module calls it per clause, so without this the suite pays the tree read thirty times. Clear it
#: with `_CACHE.clear()` if a test needs a re-read; nothing here may be mutated in place.
_CACHE: dict = {}


# ------------------------------------------------------------------ the arithmetic, no launch
def specimen_b() -> list:
    """`buildSpecimenB` then `reset()`'s one undoable pixel edit, as `short[]` per slice.

    The formulas are `command_effects.js`'s. `reset()` reads `ip.get(0, 1)` and writes
    `(was + 1) % 65536` on slice 1, which is index `1 * width + 0` in row-major order.
    """
    w, h, n = SPEC_B["w"], SPEC_B["h"], SPEC_B["n"]
    out = []
    for z in range(1, n + 1):
        px = [0] * (w * h)
        for y in range(h):
            for x in range(w):
                px[y * w + x] = (61000 + ((x * 5 + y * 13) % 2000)) if z == 1 \
                    else (60000 + ((x * 5 + y * 13 + z * 29) % 5536))
        if z == 2:
            px[0], px[1] = 65535, 60000
        out.append(px)
    out[0][w] = (out[0][w] + 1) % 65536
    return out


def digest_short(slices: list) -> str:
    """`stackDigest` over a 16-bit stack: sha256 of the big-endian shorts, first four bytes."""
    md = hashlib.sha256()
    for px in slices:
        md.update(struct.pack(f">{len(px)}H", *px))
    return md.hexdigest()[:8]


def digest_byte(slices: list) -> str:
    md = hashlib.sha256()
    for px in slices:
        md.update(bytes(px))
    return md.hexdigest()[:8]


def convert_short_to_byte(slices: list, scaling: bool) -> list:
    """`TypeConverter.convertShortToByte`, both arms, under `StackConverter`'s one display range.

    `StackConverter.convertToGray8` reads `ip.getMin()/getMax()` ONCE from the current processor
    and calls `setMinAndMax(min, max)` on every slice before converting it, so one range covers the
    stack. That is why the reference's `img.dmin=60000` and `img.dmax=65535` are enough.
    """
    lo, hi = SPEC_B["dmin"], SPEC_B["dmax"]
    scale = 256.0 / (hi - lo + 1)
    out = []
    for px in slices:
        if scaling:
            row = []
            for v in px:
                value = v - lo
                if value < 0:
                    value = 0
                value = int(value * scale + 0.5)
                row.append(255 if value > 255 else value)
        else:
            row = [255 if v > 255 else v for v in px]
        out.append(row)
    return out


def eight_bit() -> dict:
    """`{"before": d, True: d, False: d, "flat": bool}` for `8-bit` on specimen b, from the bytes.

    The `before` digest is the point of trusting the other two: it is the same model producing a
    value the reference committed independently, so a model that reproduced only the after-values
    could be wrong in a way that cancelled.
    """
    slices = specimen_b()
    unscaled = convert_short_to_byte(slices, False)
    return {
        "before": digest_short(slices),
        True: digest_byte(convert_short_to_byte(slices, True)),
        False: digest_byte(unscaled),
        "flat": all(v == 255 for px in unscaled for v in px),
    }


# ------------------------------------------------------------------ the tables
def rows(path: pathlib.Path = EFFECTS) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _git_show(relative: str) -> str:
    """One committed file at `OLD_REF`. `caution_numbers` already reads a past state this way."""
    key = "git:" + relative
    if key not in _CACHE:
        proc = subprocess.run(["git", "show", OLD_REF + ":" + relative],
                              cwd=str(ROOT), capture_output=True, encoding="utf-8")
        if proc.returncode or not proc.stdout:
            raise Refusal(f"could not read {relative} at {OLD_REF}: {(proc.stderr or '')[:200]}")
        _CACHE[key] = proc.stdout
    return _CACHE[key]


def old_rows() -> list:
    """The replaced reference, out of git. Raises rather than returning an empty experiment."""
    text = _git_show("docs/wayfinder/command-effects.tsv")
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def env(path: pathlib.Path) -> dict:
    with open(path, encoding="utf-8", newline="") as handle:
        return {r["what"]: r["value"] for r in csv.DictReader(handle, delimiter="\t")}


def old_env() -> dict:
    text = _git_show("docs/wayfinder/command-effects-env.tsv")
    return {r["what"]: r["value"] for r in csv.DictReader(io.StringIO(text), delimiter="\t")}


def resume_boundaries() -> dict:
    """`{"old": n, "a": n, "b": n}` -- rows each launch found already recorded.

    The old reference's number is the boundary the experiment turns on and the two halves' must be
    zero, or the current reference has a resume boundary of its own and its cells are not one JVM's.
    """
    out = {"old": int(old_env()[RESUMED])}
    for half, path in zip("ab", ENV_HALVES, strict=False):
        out[half] = int(env(path)[RESUMED])
    return out


def census_labels() -> set:
    """The labels `cell_reproducibility` records as not reproducing across two sweeps."""
    with open(CENSUS, encoding="utf-8", newline="") as handle:
        return {r["label"] for r in csv.DictReader(handle, delimiter="\t")
                if r["reproduces"] == "no"}


def experiment() -> dict:
    """The natural experiment the old reference's resume boundary left behind.

    `tail` is the rows the old reference measured in a JVM that had skipped every row before the
    boundary; `moved` is those whose pixel after-value differs between the two references; `residue`
    is what is left once `cell_reproducibility`'s committed census of irreproducible cells is
    subtracted. The subtraction is a table, which is what makes this a measurement.
    """
    if "experiment" in _CACHE:
        return _CACHE["experiment"]
    old, new = old_rows(), rows()
    if [r["label"] for r in old] != [r["label"] for r in new]:
        raise Refusal("the two references do not hold the same labels in the same order, so the "
                      "positional comparison the experiment rests on is not available")
    boundary = resume_boundaries()["old"]
    moved, tail = [], 0
    for i, (a, b) in enumerate(zip(old, new, strict=False)):
        if i + 1 <= boundary:
            continue
        tail += 1
        for key in ("obs_a", "obs_b"):
            pa, pb = _PX.search(a[key]), _PX.search(b[key])
            if pa and pb and pa.group(2) != pb.group(2):
                moved.append((i + 1, a["label"], key))
    irreproducible = census_labels()
    residue = [m for m in moved if m[1] not in irreproducible]
    _CACHE["experiment"] = {"boundary": boundary, "tail": tail, "moved": moved,
                            "residue": residue}
    return _CACHE["experiment"]


# ------------------------------------------------------------------ the tree-side scan
def sources() -> dict:
    """`{simple class name: text}` over the pinned tree. Raises if the tree is not unpacked."""
    if "sources" not in _CACHE:
        if not TREE.is_dir():
            raise Refusal(f"no ij1 source tree at {TREE.relative_to(ROOT).as_posix()}; unpack build/ij1src/ij154p.tar.gz")
        _CACHE["sources"] = {p.stem: p.read_text(encoding="utf-8", errors="replace")
                             for p in TREE.rglob("*.java")}
    return _CACHE["sources"]


@functools.cache
def _statics_of(name: str, body: str) -> tuple:
    """`(((class, field), initialiser text), ...)` for one file body -- immutable, so shareable."""
    return tuple(((name, match.group(1)),
                  (match.group(2) or "").strip().lstrip("=").strip() or "<none>")
                 for match in _FIELD.finditer(body))


def boolean_statics(text: dict) -> dict:
    """`{(class, field): initialiser text}` for every `static boolean` in the tree."""
    out = {}
    for name, body in text.items():
        out.update(_statics_of(name, body))
    return out


@functools.cache
def _bool_writes(body: str) -> tuple:
    """`((target, offset), ...)` of every `target = gd.getNextBoolean()` in `body`, one pass."""
    return tuple((m.group(1), m.start()) for m in _BOOL.finditer(body))


@functools.cache
def _set_calls(body: str) -> tuple:
    """`((owner, setter, offset), ...)` of every `Owner.setX(gd.getNextBoolean())` in `body`."""
    return tuple((m.group(1), m.group(2), m.start()) for m in _SETCALL.finditer(body))


@functools.cache
def _setter_fields(body: str) -> tuple:
    """`((setter, (assigned names...)), ...)` for every static setter declared in `body`."""
    return tuple((name, tuple(_ASSIGNED.findall(inner))) for name, inner in _SETTER.findall(body))


@functools.cache
def _names(body: str, needle: str) -> bool:
    """Whether `body` contains `needle`, remembered per pair so a census asks each file once."""
    return needle in body


@functools.cache
def _depth2_openings(body: str) -> tuple:
    """Offsets of every `{` taking the raw brace depth to 2, ascending, from one pass over `body`."""
    depth = 0
    out = []
    for i, ch in enumerate(body):
        if ch == "{":
            depth += 1
            if depth == 2:
                out.append(i)
        elif ch == "}":
            depth -= 1
    return tuple(out)


def _method_start(body: str, pos: int) -> int:
    """Where the method containing `pos` opens, by **brace depth** rather than by regex.

    `_METHOD` cannot be reused here and that is worth a sentence, because reusing it is the
    obvious thing to do and it silently does not work: over `Thresholder.java` it matches 23
    "methods", four of which are called `f` -- they are `if (` and `for (` lines that satisfy its
    shape. `_enclosing` tolerates that, since a wrong method name only mis-attributes a dispatch
    argument. A shadow window built on it is **wrong in the dangerous direction**: the nearest
    bogus match before `Thresholder.java:183` is at `:174`, so the window opens after the local
    declaration at `:166` and the shadowing becomes invisible. That is exactly how the two false
    positives survived, and it is why this walks braces instead.

    Depth 1 is the class body, so the last 1 -> 2 transition before `pos` is the method's `{`.
    Returns 0 where the file is not shaped that way, which widens the window rather than
    narrowing it -- the safe direction for a check whose population is pinned.
    """
    openings = _depth2_openings(body)
    at = bisect.bisect_left(openings, pos)
    return openings[at - 1] if at else 0


def _shadowed(body: str, field: str, pos: int) -> bool:
    """Whether a method-local declaration of `field` precedes `pos` inside the same method.

    The window is the enclosing method, and a declaration carrying `static` is the field itself
    rather than a local -- both halves are load-bearing. Without the window, the field's own
    declaration would read as shadowing every assignment in the class; without the `static` test,
    it would do so inside the method too.

    `findings()`'s `shadow` clause pins the population, so a third site arriving -- or one of
    these two ceasing to be shadowed -- is a finding rather than a silent exclusion.
    """
    window = body[_method_start(body, pos):pos]
    for match in re.finditer(_LOCAL % re.escape(field), window):
        line_start = window.rfind("\n", 0, match.start()) + 1
        if "static" not in window[line_start:match.start()]:
            return True
    return False


#: The writes the shadow check removes, by site. Pinned rather than merely excluded, because an
#: exclusion nothing counts is how a scan quietly narrows: if a third one appears, or one of
#: these two stops being shadowed, `findings()` says so.
SHADOWED = ("Thresholder.java:183", "Thresholder.java:184")


def _blank(body: str) -> str:
    """Comments and literals replaced by spaces, **every offset preserved**.

    Length-preserving is load-bearing: the walk's answers are character offsets into the real
    body, and `_site_offset` counts newlines in it. Newlines are kept for the same reason.
    """
    return _LITERAL.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), body)


def method_openings(body: str) -> tuple:
    """`((offset of the `{`, name or None), ...)` for every **depth 1 -> 2** brace in the class.

    Depth 1 is the class body, so a depth-2 `{` is a method's, a constructor's, a `static {`
    block's, or a field initialiser's -- and `_HEADER` returns a name only for the ones shaped
    like a declaration, `_NOT_A_METHOD` refusing the shapes that survive it. A method of a
    *nested* class opens at depth 3 and is deliberately not one of these: `_method_start` already
    answers the outer method for such a site, so the two readings agree by construction rather
    than by coincidence. `REGEX_READING["nested"]` counts them -- `ZProjector`'s `RayFunction`
    implementations and `ScaleBar`'s inner configuration class are most of them.
    """
    return tuple((offset, name) for offset, depth, name in _braces(body) if depth == 2)


def _header_name(src: str, i: int) -> str | None:
    """The declared name whose body opens at `src[i]`, or `None` if that `{` is not one.

    **The 400 characters are a bound and not a filter**, and widening them is an equivalent
    mutant: `$` already requires the match to end at the brace, so a longer left context can only
    offer starts that fail. A first draft also cut `head` back to the previous `;`, `{` or `}`,
    which reads like the load-bearing half for the same reason and is not one -- #233's mutation
    pass could construct no input it changed, and a defence nothing can exercise is one nobody can
    tell from a deletion, so it went and `$` says it alone.
    """
    head = src[max(0, i - 400):i]
    match = _HEADER.search(head)
    name = match.group(1) if match else None
    return None if name in _NOT_A_METHOD else name


def _braces(body: str) -> tuple:
    """`((offset, depth, declared name or None), ...)` for every `{` outside a literal."""
    src = _blank(body)
    out = []
    depth = 0
    for i, ch in enumerate(src):
        if ch == "{":
            depth += 1
            out.append((i, depth, _header_name(src, i)))
        elif ch == "}":
            depth -= 1
    return tuple(out)


def _openings(simple: str) -> tuple:
    """`method_openings` per class, memoised -- the walk is a character loop over the whole file."""
    memo = _CACHE.setdefault("openings", {})
    if simple not in memo:
        memo[simple] = method_openings(sources()[simple])
    return memo[simple]


def declared_methods(simple: str) -> frozenset:
    """Every name `method_openings` reads off a depth-2 declaration in `simple`."""
    return frozenset(name for _, name in _openings(simple) if name)


def _enclosing(simple: str, pos: int) -> str | None:
    """The method containing `pos`, by the brace walk rather than by `_METHOD`.

    **This is the fix [#233](https://github.com/aseeber/PyFiji/issues/233) landed**, and the
    reason is not that the old reading was untidy. `_enclosing`'s answer is looked up in the
    dispatch map, so a bogus name that *collides* with a key attributes the write to one label
    when every label of the class carries it -- an **under-count**, in the one direction this
    module's docstring says it never fails in. The tree holds the collision: `NewPlugin.java:71`
    is `else if (...) {`, from which `_METHOD` reads the name `if`, and `NewPlugin`'s dispatch map
    held exactly one key, `if`. Nothing was mis-attributed because no write sits in that branch,
    so the safety was a coincidence and not a property. `regex_reading()` re-derives all of it.
    """
    found = None
    for start, name in _openings(simple):
        if start >= pos:
            break
        found = name
    return found


def dispatch_map(simple: str, body: str) -> dict:
    """`{method: frozenset(args)}` -- which of the class's own methods each `arg` value calls.

    Two narrowings over the raw `_DISPATCH.findall`, both of them #233's and both zero-diff over
    the committed census, which is exactly why they are worth stating rather than assuming:

    1. **The method has to be one the class declares.** Otherwise the map carries 150 keys that
       are fragments of the line the pattern crossed to find an identifier. They were harmless
       only because the *other* regex could not return them.
    2. **A method reached from two args keeps both.** `{method: arg}` let the last one win, so
       `ij.plugin.Binary`'s `doIterations` -- called from `open` and from `close` -- would have
       attributed a write in it to one of the two rows and dropped the other. That is an
       under-count, and `COLLAPSED` pins the two sites it could happen at.
    """
    declared = declared_methods(simple)
    out: dict = collections.defaultdict(set)
    for arg, method in _DISPATCH.findall(body):
        if method in declared:
            out[method].add(arg)
    return {method: frozenset(args) for method, args in out.items()}


def _carriers(mine: list, args: frozenset) -> list:
    """The labels an attributed write is carried by: every row whose own arg reaches the method.

    `in` and not `==`, which is `dispatch_map`'s second narrowing arriving at the place it
    matters. A method two labels dispatch to is carried by both, and picking one of them would
    under-count the exposure -- silently, in the direction this module's docstring says it never
    fails in. No write in the reference sits in such a method today; `DISPATCH_KEYS["collapsed"]`
    names the two places one could.
    """
    return [row for row in mine if row[2] in args]


def regex_reading() -> dict:
    """What `_METHOD` reads over the reference's classes, beside what the brace walk reads.

    The refutation, derived rather than told -- `SPELLED`'s idiom applied to a *reading* instead
    of to a wording. Six numbers, and each answers one of #233's questions:

    * `matches`/`short` reproduce the ticket's own measurement, so this function is checkable
      against the issue that asked for it;
    * `bogus` is the honest denominator: a match whose `{` is not a depth-2 opening at all, and
      `nested` is the part of it that is a real declaration one class deeper -- `ZProjector`'s
      `RayFunction` implementations, `ScaleBar`'s inner configuration class. Those are the ones
      the walk drops on purpose, since `_method_start` answers the outer method for such a site;
      the rest are keyword fragments;
    * `unfiltered` is the one that decides where the fix goes. `macro_fork` runs the same kind of
      regex behind `_NOT_A_METHOD`, and a reader will reach for that list first. It cannot work
      here: `_METHOD`'s leading `(?:...|\\w)` **eats the keyword's first character**, so `if (`
      arrives as the name `f`, `switch (` as `witch`, `while (` as `hile`. The keyword never
      arrives intact, so no keyword list can refuse it, and the shape has to change instead;
    * `moved` is how many of the census's writes the two readings disagree about;
    * `collisions` is the under-count channel: a bogus name that is also a dispatch key.
    """
    if "regex" in _CACHE:
        return _CACHE["regex"]
    text = sources()
    got = {"matches": 0, "short": 0, "bogus": 0, "nested": 0, "unfiltered": 0,
           "moved": 0, "collisions": 0}
    keywords = frozenset({"if", "for", "while", "switch", "catch", "return", "new", "else", "do"})
    for klass in sorted(labels_by_class()):
        simple = klass.rsplit(".", 1)[-1]
        body = text.get(simple)
        if body is None:
            continue
        real = {offset for offset, _ in _openings(simple)}
        # `> 2` rather than `>= 2` is the honest spelling and not a narrowing: the loop below
        # already skips every depth-2 opening as `real`, so the two read the same. #233's
        # mutation pass records it as equivalent rather than leaving it to be re-found.
        deep = {offset for offset, depth, name in _braces(body) if depth > 2 and name}
        dispatch = dispatch_map(simple, body)
        raw = {method for _arg, method in _DISPATCH.findall(body)}
        for match in _METHOD.finditer(body):
            got["matches"] += 1
            got["short"] += len(match.group(1)) <= 2
            if (match.end() - 1) in real:
                continue
            got["bogus"] += 1
            got["unfiltered"] += match.group(1) not in keywords
            got["nested"] += (match.end() - 1) in deep
            # The channel, and it is the raw map that matters: a bogus name colliding with a key
            # the *declared-method* filter would have dropped is still an under-count for anyone
            # who reverts either half of this fix.
            got["collisions"] += match.group(1) in raw or match.group(1) in dispatch
    for write in checkbox_writes():
        simple = write["klass"].rsplit(".", 1)[-1]
        body = text[simple]
        pos = _site_offset(body, write) + 1
        old = None
        for match in _METHOD.finditer(body):
            if match.start() >= pos:
                break
            old = match.group(1)
        got["moved"] += old != _enclosing(simple, pos)
    _CACHE["regex"] = got
    return got


def dispatch_split() -> dict:
    """`{"declared": n, "ghost": n, "collapsed": (...)}` over the reference's classes.

    `ghost` is what `dispatch_map`'s first narrowing drops and `collapsed` is what its second
    keeps. Both are pinned because both are currently inert, and an inert channel nobody counts
    is the state #233 was filed to end.
    """
    text = sources()
    declared = ghost = 0
    collapsed = []
    for klass in sorted(labels_by_class()):
        simple = klass.rsplit(".", 1)[-1]
        body = text.get(simple)
        if body is None:
            continue
        names = declared_methods(simple)
        for _arg, method in _DISPATCH.findall(body):
            if method in names:
                declared += 1
            else:
                ghost += 1
        for method, args in sorted(dispatch_map(simple, body).items()):
            if len(args) > 1:
                collapsed.append(f"{simple}.{method}")
    return {"declared": declared, "ghost": ghost, "collapsed": tuple(sorted(collapsed))}


def raw_brace_sites() -> list:
    """Write sites where `_method_start`'s **raw** brace walk disagrees with a masked one.

    `_method_start` counts every `{` in the file, including the ones inside a string literal or a
    comment, and #223's shadow window is cut with it. Over the reference's classes 15 of 154 have
    literal braces that move the walk -- and **none of them moves a write site's window**, which
    is why the raw walk is still what `_shadowed` uses. This is that zero, asserted: a `SHADOWED`
    pin that changed because a comment gained a brace would otherwise read as a source change.
    """
    out = []
    for write in checkbox_writes():
        simple = write["klass"].rsplit(".", 1)[-1]
        body = sources()[simple]
        pos = _site_offset(body, write) + 1
        masked = max([offset for offset, _ in _openings(simple) if offset < pos] or [0])
        if _method_start(body, pos) != masked:
            out.append(write["site"])
    return out


def adr_figures(path: pathlib.Path | None = None) -> dict:
    """`{key: number}` read back out of ADR 0014's table, or `{}` if the table is gone.

    A row is `| <phrase ...> | <integer> |`, so the reading is the markup and not a line number.
    A phrase `ADR_FIGURES` names but the file no longer carries is left out of the dict, which is
    what makes a *missing* row a finding rather than a silent pass.

    `None` rather than `ADR` as the default, so the path is resolved when this is **called**: a
    default argument binds at definition and a test pointing `ADR` at a bent table would have
    been read past silently -- which is the same shape of defect as the stale figure itself.
    """
    path = ADR if path is None else path
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not line.startswith("|") or not line.rstrip().endswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 2 or not cells[1].isdigit():
            continue
        for phrase, key in ADR_FIGURES:
            if cells[0].startswith(phrase):
                out[key] = int(cells[1])
    return out


def labels_by_class(table: list | None = None) -> dict:
    """`{fq class: [(table position, label, arg)]}` in table order, from the reference itself."""
    table = rows() if table is None else table
    out = collections.defaultdict(list)
    for i, row in enumerate(table):
        if row["klass"] not in ("-", ""):
            out[row["klass"]].append((i + 1, row["label"], row["arg"]))
    return out


def checkbox_writes(table: list | None = None) -> list:
    """Every write of the harness's unticked checkbox to a `static boolean`, one per site.

    The write side, and the whole of what a scan can be sound about. `changing` is the narrowing
    that matters -- a write whose target already defaults to `false` changes nothing.
    """
    if table is None and "writes" in _CACHE:
        return _CACHE["writes"]
    text = sources()
    statics = boolean_statics(text)
    out = []
    for klass, mine in sorted(labels_by_class(table).items()):
        simple = klass.rsplit(".", 1)[-1]
        body = text.get(simple)
        if body is None:
            continue
        dispatch = dispatch_map(simple, body)
        sites = []
        for owner, setter, offset in _set_calls(body):
            setters = dict(_setter_fields(text.get(owner, "")))
            for field in setters.get(setter, ()):
                if (owner, field) in statics:
                    sites.append((owner, field, offset))
        for target, offset in _bool_writes(body):
            owner, field = target.split(".", 1) if "." in target else (simple, target)
            if (owner, field) not in statics:
                continue
            # **A bare name may be a local, and then this is not a write to the static.** Only
            # an unqualified target can be shadowed: `Prefs.intelByteOrder = ...` names the
            # owner and cannot bind to anything else. See `_LOCAL`.
            if "." not in target and _shadowed(body, field, offset):
                continue
            sites.append((owner, field, offset))
        for owner, field, pos in sorted(set(sites)):
            method = _enclosing(simple, pos)
            args = dispatch.get(method) or frozenset()
            arg = "+".join(sorted(args)) if args else None
            writers = _carriers(mine, args) if args else []
            site_line = body[:pos].count("\n") + 1
            out.append({
                "klass": klass,
                "owner": owner,
                "field": field,
                "target": f"{owner}.{field}",
                "site": f"{simple}.java:{site_line}",
                "method": method,
                "arg": arg if arg is not None else "",
                "default": statics[(owner, field)],
                "cross": owner != simple,
                "writers": writers or list(mine),
                "attributed": bool(writers),
                "siblings": len(mine),
                # **A count of files that NAME `Owner.field`, and that is all it is.** It was
                # called `readers`, which claimed more than it can deliver: it is 0 for both of
                # this census's measured writes, including the one that moved a cell. A private
                # static read through a getter has no namer at all. Kept because a non-zero value
                # is a genuine lower bound on where to look, and renamed so it stops reading as
                # an answer. See `AUTHORED`.
                "named_by": sum(1 for name, other in text.items()
                                if name != owner and _names(other, owner + "." + field)),
            })
    if table is None:
        _CACHE["writes"] = out
    return out


def changing(writes: list | None = None) -> list:
    """The writes that change something: the static's default is not already false."""
    writes = checkbox_writes() if writes is None else writes
    return [w for w in writes if w["default"] not in ("false", "<none>")]


def escapes_to_prefs(write: dict) -> bool:
    """Whether the writing method also hands the value to the preferences table.

    `GelAnalyzer.java:156-158` writes three statics, `:160-162` fold them into one `options`
    integer and `:165` does `Prefs.set(OPTIONS, options)`. The value is then in `ijPrefs`, which
    the reference records as its `prefs` term -- so the write is **recorded in the writer's own
    row's cell**, and calling it `unmeasured` was wrong about all three.

    **The field has to reach the value, and "the method calls `Prefs.set`" is not that test.**
    The first version asked only the weaker question and it caught `Prefs.intelByteOrder` too --
    `Options.io()` does `Prefs.set("options.ext", extension)`, an unrelated preference in the
    same method, and the writer's cell carries a `prefs` term for it. Both halves would have
    looked like corroboration. So the test is two-step: find `Prefs.set(KEY, VAR)` in the method,
    then require a line naming BOTH the field and `VAR` -- which is `if (invertPeaks) options |=
    INVERT;` and nothing in `io()`.
    """
    body = sources().get(write["klass"].rsplit(".", 1)[-1])
    if body is None:
        return False
    start = _method_start(body, _site_offset(body, write))
    window = body[start:_method_end(body, start)]
    for match in _PREFS_SET.finditer(window):
        var = match.group(1)
        for line in window.split("\n"):
            if write["field"] in line and re.search(rf"\b{re.escape(var)}\b", line) \
                    and "Prefs.set(" not in line:
                return True
    return False


def _method_end(body: str, start: int) -> int:
    """Where the method opened at `start` closes, by brace depth. `_method_start`'s other half."""
    depth = 0
    for i in range(start, len(body)):
        if body[i] == "{":
            depth += 1
        elif body[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(body)


def _site_offset(body: str, write: dict) -> int:
    """The character offset of the write's recorded line, so the method window can be found."""
    line = int(write["site"].rsplit(":", 1)[-1])
    out = 0
    for _ in range(line - 1):
        out = body.find("\n", out) + 1
    return out


def scope_of(write: dict) -> str:
    if write["cross"]:
        return "outside its class"
    return "its class's other rows" if write["siblings"] > 1 else "its own row"


# ------------------------------------------------------------------ the asset
def build() -> list:
    """One row per changing write, with its reach, its exposure and its verdict."""
    table = rows()
    total = len(table)
    exp = experiment()
    # The residue decides the verdict and nothing else: whether a cell downstream of a covered
    # write actually moved. `findings()`'s `residue` clause is what holds it to being one row --
    # asserting that here would make the clause untestable, which is a clause nothing can tell
    # from a deletion.
    _residue = {label for _, label, _ in exp["residue"]}
    out = []
    for write in changing(checkbox_writes(table)):
        scope = scope_of(write)
        position, label, _ = write["writers"][0]
        covered = position <= exp["boundary"]
        if scope == "its own row":
            verdict = "confined to its own row"
            # **`this sweep's order`, not `the application`.** `scope_of` says "its own row" when
            # the class holds one label -- and it counts labels *in this reference*. A menu that
            # gave the class a second row would move fifteen of these without a line of ij1
            # changing. #223's whole finding is that this distinction was invisible.
            holds = "this sweep's order"
            instead = ("nothing: the write cannot outlive the row that made it, so no later cell "
                       "reads it")
        elif escapes_to_prefs(write):
            verdict = "recorded in the writer's own cell"
            holds = "the application"
            instead = ("nothing: the flag is folded into a preference the writer's own row "
                       "already records in its `prefs` term, so the value is committed and no "
                       "later row is needed to expose it")
        elif not covered:
            # **`get`, not `[...]`, and the fallback is the alarm.** A new escaping write outside
            # the experiment's prefix needs a human ruling; crashing here would be loud but would
            # take `--check` down with it, so the row ships with the least-committal legal verdict
            # and an `instead` that says it is unruled. `findings()`'s `authored` clause is what
            # turns that into a red.
            verdict, holds, instead = AUTHORED.get(
                write["target"],
                ("no later reader", "-",
                 "NOTHING HAS RULED THIS: the write escapes its row and sits outside the "
                 "experiment's prefix, and AUTHORED does not name it. The verdict beside it is a "
                 "placeholder, not a finding."))
        elif write["target"] == MEASURED_FIELD:
            verdict = "measured: a later cell moved"
            holds = "this sweep's order"
            instead = PURPOSE_BUILT + ", which was taken at the flag's startup value"
        else:
            verdict = "measured: no later cell moved"
            holds = "this sweep's order"
            instead = ("nothing: the two references disagreed about this flag over the tail and "
                       "no cell there moved that is not already named irreproducible")
        out.append({
            "writer": label,
            "klass": write["klass"],
            "arg": write["arg"] or "-",
            "target": write["target"],
            "site": write["site"],
            "default": write["default"],
            "wrote": "false",
            "scope": scope,
            "named_by": write["named_by"],
            "rows_after": total - position,
            "covered": "yes" if covered else "no",
            "verdict": verdict,
            "holds": holds,
            "instead": instead,
        })
    out.sort(key=lambda r: (r["writer"], r["target"]))
    return out


def render(entries: list) -> str:
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(str(e[c]) for c in COLUMNS) for e in entries)
    return "\n".join(lines) + "\n"


def committed(path: pathlib.Path = ASSET) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write() -> int:
    entries = build()
    with open(ASSET, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(render(entries))
    print(f"wrote {ASSET.relative_to(ROOT).as_posix()}  ({len(entries)} writes)")
    return 0


# ------------------------------------------------------------------ the corrected claims
def spelled() -> list:
    """`[(file, phrase, present)]` -- the state of each corrected wording, not its complaint.

    A predicate rather than a formatter, so the complaint lives in `findings()` where
    `check_clauses` can enumerate it. A clause in a helper is a clause nothing counts.
    """
    out = []
    for name, phrase in SPELLED:
        path = ROOT / name
        if not path.exists():
            out.append((name, phrase, None))
            continue
        out.append((name, phrase,
                    phrase in path.read_text(encoding="utf-8", errors="replace")))
    return out


# ------------------------------------------------------------------ the report
def counts(entries: list | None = None) -> dict:
    entries = build() if entries is None else entries
    writes = checkbox_writes()
    exp = experiment()
    return {
        "writes": len(writes),
        "identity": len(writes) - len(changing(writes)),
        "changing": len(entries),
        "outliving": sum(1 for e in entries if e["scope"] != "its own row"),
        "covered": sum(1 for e in entries if e["covered"] == "yes"),
        "tail": exp["tail"],
        "moved": len(exp["moved"]),
        "residue": len(exp["residue"]),
        "classes": len({e["klass"] for e in entries}),
    }


def report() -> str:
    entries = build()
    n = counts(entries)
    arm = eight_bit()
    bounds = resume_boundaries()
    out = [f"static-writers: {n['writes']} checkbox writes to a static across the reference's classes; "
           f"{n['identity']} are the",
           f"identity because the static already defaulted to false. {n['changing']} change something, over {n['classes']} "
           f"classes,",
           f"and {n['outliving']} of those escape the row that made them.", ""]
    out.append("THE MEASUREMENT, from the bytes and with no launch:")
    out.append(f"  {'doScaling=true'!s:<14} -> {arm[True]}   before-value {arm['before']}, reproduced from the same model")
    out.append(f"  {'doScaling=false'!s:<14} -> {arm[False]}   {('every pixel clamped to 255' if arm['flat'] else '?')}")
    out.append("")
    out.append(f"THE EXPERIMENT nobody designed: the replaced reference resumed after {bounds['old']} rows, so "
               f"its")
    out.append(f"last launch never ran the writers before that point. {n['tail']} rows were measured under "
               f"two")
    out.append(f"values of those flags; {n['moved']} pixel cells moved; {n['residue']} survives subtracting "
               f"cell_reproducibility's")
    out.append(f"census of cells that do not reproduce. Both halves of the current reference read "
               f"{bounds['a']} there,")
    out.append("which is what makes their cells one JVM's.")
    out.append("")
    for verdict in VERDICTS:
        mine = [e for e in entries if e["verdict"] == verdict]
        if not mine:
            continue
        out.append(f"  {verdict}  ({len(mine)})")
        for e in mine:
            out.append(f"      {e['writer'][:23]!s:<24} {e['target']!s:<34} {e['site']!s:<26} +{int(e['rows_after'])} rows")
        out.append("")
    reading = regex_reading()
    split = dispatch_split()
    out.append("THE ATTRIBUTION, and #233's three closed channels: the superseded regex reading "
               "of")
    out.append(f"which method a line is in makes {reading['matches']} matches over these classes, {reading['bogus']} of them not a "
               f"method")
    out.append(f"at all and {reading['unfiltered']} beyond what a keyword list could refuse; the two readings disagree "
               f"about")
    out.append(f"{reading['moved']} of the {n['writes']} writes, and {reading['collisions']} bogus name is also a dispatch key. Of the raw dispatch "
               f"map's")
    out.append(f"{split['declared'] + split['ghost']} entries, {split['ghost']} name no method their class declares. Reached from more than one "
               f"arg:")
    out.append(f"  {', '.join(split['collapsed']) or 'none'}")
    out.append("")
    out.append("A write absent from this census is not certified harmless: the scan is one level "
               "deep,")
    out.append("checkbox-only, and blind to Fiji's jars. HAND_WRITES names the writes with no "
               "checkbox.")
    return "\n".join(out)


def arm_report() -> str:
    arm = eight_bit()
    table = {r["label"]: r for r in rows()}
    committed_after = _PX.search(table[MEASURED_ROW]["obs_b"])
    out = [f"The arithmetic for {MEASURED_ROW!r} on specimen b, with no Fiji:", ""]
    out.append(f"  input digest committed by the reference   {committed_after.group(1)}")
    out.append(f"  input digest this model computes          {arm['before']}")
    out.append("")
    out.append(f"  doScaling=true   {arm[True]}")
    out.append(f"  doScaling=false  {arm[False]}")
    out.append("")
    out.append(f"  the committed after-value                 {committed_after.group(2)}")
    out.append(f"  every unscaled pixel clamps to 255        {arm['flat']}")
    return "\n".join(out)


def findings(entries: list | None = None) -> list:
    """Every complaint, tagged before the first colon so a test can address one clause.

    The tags are `asset`, `measured`, `model`, `arm`, `flat`, `boundary`, `resume`, `residue`,
    `tail`, `refuted`, `vocabulary`, `dead`, `spelled`, `hand-write`, `bound`, `shadow`,
    `authored`, `prefs`, `regex`, `dispatch`, `window`, `adr` and `pin`.
    """
    entries = committed() if entries is None else entries
    bad = []
    fresh = build()

    if [tuple(e[c] for c in COLUMNS) for e in entries] != \
            [tuple(str(e[c]) for c in COLUMNS) for e in fresh]:
        bad.append(f"asset: {ASSET.name} no longer matches what the scan derives. Run --write "
                   f"and say what moved.")

    arm = eight_bit()
    table = {r["label"]: r for r in rows()}
    got = _PX.search(table[MEASURED_ROW]["obs_b"]) if MEASURED_ROW in table else None
    if got is None:
        bad.append(f"measured: {MEASURED_ROW!r} no longer carries a pixel term on the b half, so "
                   f"the arithmetic has nothing to land on")
    else:
        if got.group(1) != arm["before"]:
            bad.append(f"model: the committed input digest is {got.group(1)} and this model "
                       f"computes {arm['before']}, so the specimen or the precondition has moved "
                       f"and neither after-value is trustworthy")
        if got.group(2) != arm[False]:
            bad.append(f"arm: {MEASURED_ROW!r}'s committed after-value is {got.group(2)} and the "
                       f"unscaled arm computes {arm[False]}. Either the reference was re-taken or "
                       f"the conversion changed.")
        if arm[True] == arm[False]:
            bad.append(f"arm: both values of the flag compute {arm[True]}, so the arithmetic no "
                       f"longer discriminates and every claim above rests on it")
    if not arm["flat"]:
        bad.append(f"flat: the unscaled arm is no longer uniformly 255, so {MEASURED_ROW!r}'s "
                   f"committed cell is not the blank stack this module says it is")

    bounds = resume_boundaries()
    if bounds["old"] <= 0:
        bad.append(f"boundary: the replaced reference reads {bounds['old']} rows already "
                   f"recorded, so there is no resume boundary and the experiment has no two arms")
    for half in "ab":
        if bounds[half] != 0:
            bad.append(f"resume: half {half} of the current reference resumed after "
                       f"{bounds[half]} rows, so its cells are not one JVM's and this census "
                       f"cannot attribute them")

    exp = experiment()
    if len(exp["residue"]) != 1 or exp["residue"][0][1] != MEASURED_ROW:
        bad.append(f"residue: the experiment's residue is {[m[1] for m in exp['residue']]} and "
                   f"the census is built on it being {MEASURED_ROW!r} alone")
    if exp["tail"] + exp["boundary"] != len(rows()):
        bad.append(f"tail: {exp['tail']} rows after the boundary plus {exp['boundary']} before it "
                   f"is not the reference's {len(rows())}")

    irreproducible = census_labels()
    for label in REFUTED:
        if label in irreproducible:
            continue
        old = {r["label"]: r for r in old_rows()}
        if label not in old or label not in table:
            bad.append(f"refuted: {label!r} is in neither reference, so #189's claim about it "
                       f"cannot be refuted here")
        elif old[label]["obs_b"] != table[label]["obs_b"]:
            bad.append(f"refuted: {label!r}'s b-half cell moved between the two references after "
                       f"all, so the refutation of #189's claim that it reads the flag is gone")

    for entry in entries:
        if entry["verdict"] not in VERDICTS:
            bad.append(f"vocabulary: {entry['writer']!r} carries verdict {entry['verdict']!r}, "
                       f"which VERDICTS does not name")
        if entry["scope"] not in SCOPES:
            bad.append(f"vocabulary: {entry['writer']!r} carries scope {entry['scope']!r}, which "
                       f"SCOPES does not name")
    for verdict in VERDICTS:
        if not any(e["verdict"] == verdict for e in entries):
            bad.append(f"dead: VERDICTS names {verdict!r} and no write claims it")
    for scope in SCOPES:
        if not any(e["scope"] == scope for e in entries):
            bad.append(f"dead: SCOPES names {scope!r} and no write claims it")

    for name, phrase, present in spelled():
        if present is None:
            bad.append(f"spelled: {name} is gone from the tree, so a correction this ticket made "
                       f"cannot be checked")
        elif present:
            bad.append(f"spelled: {name} still says {phrase!r}, which Options.java:186-191's "
                       f"write sites refute")

    for site in sorted(HAND_WRITES):
        if not (TREE / site.split(":", 1)[0]).exists():
            bad.append(f"hand-write: {site} names a file the tree does not hold")

    for entry in entries:
        if entry["holds"] not in HOLDS:
            bad.append(f"vocabulary: {entry['writer']!r} carries holds {entry['holds']!r}, which "
                       f"HOLDS does not name")

    # -- #223's clauses ---------------------------------------------------------------------
    # **The control that refutes the scan-as-bound**, asserted rather than told. If either
    # measured write ever gains a namer, the argument in `AUTHORED` for authoring six verdicts
    # weakens and somebody should re-open the question rather than inherit the answer.
    for entry in fresh:
        if entry["verdict"].startswith("measured:") and int(entry["named_by"]) != 0:
            bad.append(f"bound: {entry['target']} is measured AND named by "
                       f"{entry['named_by']} file(s), so a scan for the name is no longer "
                       f"refuted by this census's own control and AUTHORED owes a re-reading")

    shadowed = []
    statics = boolean_statics(sources())
    for klass, _mine in sorted(labels_by_class().items()):
        simple = klass.rsplit(".", 1)[-1]
        body = sources().get(simple)
        if body is None:
            continue
        for target, offset in _bool_writes(body):
            # **Only a site the check actually REMOVES belongs here.** Most shadowed targets are
            # plain locals that were never statics, so the scan would have skipped them anyway;
            # counting those made the clause fire with 18 sites and say nothing. The population
            # is sites where a static of that name exists AND a local shadows it -- the ones
            # where the census would otherwise have carried a write that does not happen.
            if "." in target or (simple, target) not in statics:
                continue
            if _shadowed(body, target, offset):
                shadowed.append(f"{klass.rsplit('.', 1)[-1]}.java:{body[:offset].count(_NL) + 1}")
    if tuple(sorted(shadowed)) != tuple(sorted(SHADOWED)):
        bad.append(f"shadow: the local-shadowing check removes {sorted(shadowed)} and SHADOWED "
                   f"pins {sorted(SHADOWED)}. An exclusion nothing counts is how a scan narrows.")

    unruled = sorted(e["target"] for e in fresh if "NOTHING HAS RULED THIS" in e["instead"])
    if unruled:
        bad.append(f"authored: {unruled} escape their row, sit outside the experiment's prefix, "
                   f"and AUTHORED does not rule them. A write nothing has ruled is the state "
                   f"`unmeasured` used to hide.")
    if set(AUTHORED) - {e["target"] for e in fresh}:
        bad.append(f"authored: AUTHORED names {sorted(set(AUTHORED) - {e['target'] for e in fresh})}"
                   f", which the census no longer holds")

    # The half `escapes_to_prefs` cannot assume: that the writer's own row really records a
    # `prefs` term. Without this the verdict would rest on a source reading alone.
    table = {r["label"]: r for r in rows()}
    for entry in fresh:
        if entry["verdict"] != "recorded in the writer's own cell":
            continue
        row = table.get(entry["writer"])
        if row is None or "prefs=" not in (row["after_a"] + row["after_b"]):
            bad.append(f"prefs: {entry['writer']!r} is said to record {entry['target']} in its "
                       f"own cell, and that cell carries no prefs term")

    # -- #233's clauses ---------------------------------------------------------------------
    reading = regex_reading()
    if reading != REGEX_READING:
        bad.append(f"regex: the superseded _METHOD reading measures {reading} and REGEX_READING "
                   f"pins {REGEX_READING}. The refutation is a measurement, so a reading that "
                   f"moved is a finding rather than a re-pin.")

    split = dispatch_split()
    if split != DISPATCH_KEYS:
        bad.append(f"dispatch: dispatch_map's split is {split} and DISPATCH_KEYS pins "
                   f"{DISPATCH_KEYS}. A ghost key nobody counts is inert only for as long as no "
                   f"enclosing-method answer can equal it.")

    raw = raw_brace_sites()
    if raw:
        bad.append(f"window: {raw} sit behind a brace inside a comment or a literal, so "
                   f"_method_start's raw walk and a masked one disagree about which method holds "
                   f"them -- and #223's shadow window is cut with the raw one.")

    live = counts(fresh)
    figures = adr_figures()
    for _phrase, key in ADR_FIGURES:
        if figures.get(key) != live.get(key):
            bad.append(f"adr: ADR 0014's table says {key} is {figures.get(key)!r} and the scan "
                       f"derives {live.get(key)!r}. #223 corrected two rows of that table and "
                       f"left the total above them, which is how this one went stale.")

    for name, want in sorted(PINS.items()):
        if live.get(name) != want:
            bad.append(f"pin: {name} is {live.get(name)!r} and PINS says {want!r}")
    return bad


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="rebuild the committed census")
    parser.add_argument("--check", action="store_true", help="the census still holds")
    parser.add_argument("--arm", action="store_true",
                        help="the conversion arithmetic for both values of the flag")
    args = parser.parse_args(argv)

    if args.write:
        return write()
    if args.arm:
        print(arm_report())
        return 0
    if not ASSET.exists():
        print(f"REFUSING: no census at {ASSET.name}; run --write")
        return 1
    if args.check:
        bad = findings()
        for line in bad:
            print("  " + line)
        n = counts()
        print(f"ok {n['changing']} changing writes, {n['outliving']} escaping their row, {n['covered']} covered by the experiment, "
              f"residue {n['residue']}"
              if not bad else f"{len(bad)} finding(s)")
        return 1 if bad else 0
    print(report())
    return 0


if __name__ == "__main__":
    sys.exit(main())
