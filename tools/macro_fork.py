"""What an invariant cell in `command-effects.tsv` proves, per row, and what it does not.

`tools/command_effects.js:245` drives every row as `IJ.run(label, "path=<tmp>/o.tif")`, and
the harness's own comment calls that *"the whole dialog suppression"*. It is also a **fork in
ij1's own code**, and the reference recorded one side of it: `Macro.getOptions()` answers
`"path=… "` under `IJ.run` and **null** under a click, because `Executer` names its thread
after the command (`Executer.java:47`, `new Thread(this, cmd)`) and `Macro.getOptions` returns
null unless the thread name starts with `Run$_` (`Macro.java:86-95`).

So an invariant cell is evidence about **one arm**. This tool says which arm, per row, by
scanning the ij1 tree for every place that arm can diverge and joining the sites to the 424
rows of the effect reference.

    python tools/macro_fork.py              # the report: families, the census, the 78
    python tools/macro_fork.py --rows       # the per-row table
    python tools/macro_fork.py --sites      # the fork-site catalogue, with methods
    python tools/macro_fork.py --else       # the terminal-`else` regions and what each negates
    python tools/macro_fork.py --outside    # the dispatch tests outside a guard owner, ruled
    python tools/macro_fork.py --check      # digest + shape, and re-derive where the tree is
    python tools/macro_fork.py --write      # re-derive from build/ij1src

`--check` needs no ij1 source and no Fiji: it verifies the committed asset's shape and digest.
Where a source tree *is* present it also re-derives and diffs, which is the only thing that
can catch an asset edited by hand or a tree that has moved. Same split as
`tools/dicom_dictionary.py`, and for the same reason.

THE RULING, IN ONE SENTENCE
===========================
> **An invariant cell proves the row's behaviour under a click that accepts every dialog
> default, leaves every checkbox as the macro layer reads it — which is *unticked*, not
> defaulted — and answers "No" to "Process Stack?". It proves nothing about the other arm of
> any of those three.**

The three clauses are not equally severe, and separating them is the whole of this tool.

WHY FIVE OF THE SEVEN DIALOG READERS ARE NOT A FORK
====================================================
`GenericDialog` latches `macro = Macro.getOptions()!=null` in its constructor (`:120-121`),
and `showDialog()` then does `dispose()` instead of `setVisible(true)` (`:1509-1512`). Every
`getNext*` reads the options string instead of the widget. But **how** it reads decides
whether there is a fork at all:

* `getNextNumber` (`:1197`), `getNextString` (`:1316`), `getNextChoice` (`:1391`),
  `getNextChoiceIndex` (`:1411`), `getNextRadioButton` (`:1450`) and `getNextText`
  (`:1482,1486`) all call `Macro.getValue(macroOptions, label, <the widget's own text>)`.
  An absent key yields **the widget's default**, which is exactly what a click on OK yields.
  **No fork.** Five readers, and they are why ~200 suppressed dialogs are not ~200 open
  questions.
* `getNextBoolean` (`:1340-1354`) is the exception, and it is not a rounding error:

      boolean state = cb.getState();            // the click's answer
      if (macro) {
          String key = Macro.trimKey(label);
          state = isMatch(macroOptions, key+" ");   // false unless the key is PRESENT
      }

  The widget's default is **read and then thrown away**. A checkbox ij1 ships checked reads
  `false` under any options string that does not name it. And `isMatch` (`:1357-1372`) skips a
  position whose preceding character is `=`, so no key of `path=<tmp>/o.tif` can match:
  **every checkbox of every dialog in the run read false.** That is the general form of the
  `Set Measurements...` instance — all 24 of its checkboxes recorded false — which was found
  once and not generalised.

WHY THE `setupDialog` ARM IS THE SHARPEST CASE
===============================================
`IJ.setupDialog` (`IJ.java:1247-1285`) forks **before** it can reach its `YesNoCancelDialog`:

    int stackSize = imp.getStackSize();
    if (stackSize>1) {
        String macroOptions = Macro.getOptions();
        if (imp.isComposite() && ((CompositeImage)imp).getMode()==IJ.COMPOSITE) {
            if (macroOptions==null || !macroOptions.contains("slice"))
                return flags | PlugInFilter.DOES_STACKS;
        }
        if (macroOptions!=null) {
            if (macroOptions.indexOf("stack ")>=0)
                return flags | PlugInFilter.DOES_STACKS;
            else
                return flags;
        }
        if (hideProcessStackDialog)
            return flags;
        ... YesNoCancelDialog ...

`PlugInFilterRunner:95` then does `doStack = slices>1 && (flags&DOES_STACKS)!=0`. The
reference's options string contains no `stack ` and both specimens are stacks (17 and 16
slices), so every row that reaches it was measured processing **one plane of a stack** and the
`DOES_STACKS` arm has zero reference rows out of 424.

**How many rows is that? 78, and not the 90 #144 asked about — which is the ticket's own point.**
90 rows sit on one of the 20 classes holding a site; the twelve that drop out are all
`ij.plugin.OverlayCommands`, whose site is in `flatten()` (`:327`) and whose other twelve
arguments never call it. All twelve are invariant, so the invariant count is **14**, not 26 — and
of those, **seven** both ran and are invariant, which is the entire population the `DOES_STACKS`
question can cost. `arg_reach` below is what draws that line, and `--check` pins both numbers so
this paragraph cannot go stale the way the count it replaces did.

Four things about that fork which a reading of the quoted five lines alone gets wrong, and
each changes what the ruling can say:

1. **The `flags` arm is not a macro artefact.** Three conditions reach it — options present
   without `stack `, `IJ.hideProcessStackDialog` true, and a user clicking **No** — and all
   three `return flags`, the same statement. So the reference's cells are not *"half a
   behaviour"*: they are the No arm, exactly, and ij1 itself takes that arm under a
   preference the user owns (`Options.java:38,74`, Edit ▸ Options ▸ Misc...). This is the
   single most load-bearing correction here, and it is why the answer is a ruling rather than
   a re-measurement.
2. **`hideProcessStackDialog` therefore does not buy the missing arm.** The ticket asked
   whether it *"removes the launch entirely"*. It removes the *dialog*, and lands on the arm
   the reference already has. It is a control, not an instrument.
3. **The fork has three arms, and the third goes the other way.** For a **composite** image in
   `COMPOSITE` mode the same options string returns `flags|DOES_STACKS`, because the composite
   test is above the `macroOptions!=null` test and asks for `"slice"`, which this string has
   no more than it has `"stack "`. Neither specimen is composite, so the reference recorded the
   non-composite reading of a two-way fork that is three-way.
4. **The `stackSize==1` control is real and was not used.** Below 2 slices the whole block is
   skipped and a click and a macro cannot differ. A single-slice specimen makes a `setupDialog`
   row's cell unconditional, at the cost of measuring nothing about stacks.

WHAT THE REFERENCE ALREADY WITNESSES, AND THE CONTROL THAT MAKES IT EVIDENCE
============================================================================
`command_effects.js` runs an always-on dismisser that records every showing `Dialog` into the
observable as `dlg=<class>[<title>]`. **Nine of the 424 rows carry a `dlg=` and not one of
them is a "Process Stack?" dialog.** By itself that is an absence, and `measuring.md` is
explicit that an absence needs an asset that could have shown the presence — so the load is
carried by one row: `Open Next` recorded `dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]`,
because `NextImageOpener`'s `YesNoCancelDialog` has no macro escape at all. The dismisser
demonstrably sees a `YesNoCancelDialog` when one appears, and it saw none for the 78. The
committed reference therefore *already contained* the measurement that all 78 took the macro
arm; what it lacked was the control beside it.

WHAT THIS TOOL DOES NOT DECIDE
===============================
`get-options` and `macro-running` are published as families with their sites and **no
ruling**, because each site is its own reading and there are 74 and 43 of them. Rows land in
the `needs a reading` bucket rather than being folded into either verdict. A count that
implies completeness it does not have is `CONTEXT.md`'s hundred-and-thirty-second caution,
and this file is downstream of the ticket that wrote it.

The reach of a site is decided per **statement** since #179, and what is left of the bound it
used to carry is **one** site — `structural_overlap()`, named in `OVERLAP`'s own comment, and not
a defect: `ij.plugin.filter.Printer.print` really is called both ways.

THE LIMIT WAS 23 AND IT WAS TWO LIMITS
=======================================
[#212](https://github.com/aseeber/PyFiji/issues/212). #179 left a residue and reported it as one
number: 23 dispatch tests sat outside the methods where ij1 dispatches, where the walk computed no
guard at all. **Only 12 of the 23 are the row's argument.** `guard_shapes` reads every line of a
class against the **class-wide** pattern — the union of every entry method's parameter name with
every field the argument is stored in — so a helper's own `String arg` parameter counted as a
dispatch test, and so did `ij.plugin.Colors.getColors:271`'s `for (String arg: moreColors)` loop
variable. A number that names a limit was measuring something looser than the limit.

The split decides the fix. A **field** is one variable in every method of its class, so the walk
reads it wherever it finds it and there is no call to resolve: `guard_at` is now written in every
method, against `_outside_pattern`, and all 12 of `ij.plugin.filter.ImageMath.dialogItemChanged`'s
tests are guards. **It moves zero attributions**, because no fork site is in that method — and the
population it closes is not decoration: `OUTSIDE_SHARE` is **222 of the 478 fork sites and 200 of
the 585 non-`via` attributions**, so a third of this table stands on the fact that nobody has yet
written a dispatch test over one of them.

A **parameter** is not, and the eleven that remain are ruled one by one in `NAME_SCOPE_RULINGS`
rather than left as a count. Reading them would mean reading a helper's parameter as the row's
argument, which is interprocedural, and `PASS_THROUGH_PRICE` is what it would buy: **one
attribution, and a correct one** — `ij.plugin.MeasurementsWriter.run(String path)` calls
`save(path)` unchanged and `save:39`'s `SaveDialog` is inside `if (path.equals(""))` — against two
readings the same tree already makes false. `ij.plugin.SimpleCommands.run:56` calls
`showDirectory(arg.replace("showdir", ""))` and the callee reassigns the parameter at `:221`, so
`arg.equals("image")` at `:224` is a test on a third value and would refuse all 24 of the class's
rows from any site in the branch. Narrowing is the direction that hides a fork, so the road is
priced and not taken. `--outside` names all 23 and `report()` prints both halves, because a limit
nobody reads is the same as no limit — and a limit that is two limits is worse, since the number
covers for whichever half nobody looked at.

`_shadows` is the other half of *a field is one variable*: `ij.plugin.AVI_Reader` stores the
argument in a field called `path` and then takes a `String path` parameter in five other methods,
where the name is a different variable again. `SHADOWED_FIELDS` is that population.

A DISPATCH CHAIN'S LAST BRANCH IS GUARDED BY WHAT THE OTHERS SPENT
==================================================================
[#225](https://github.com/aseeber/PyFiji/issues/225). `else` is a guard and this file could not
spell it: `ij.plugin.Compiler.run` tests `edit` and `options` and falls to a bare `else`, and
`ij.plugin.filter.Filler.setup` runs five branches out and ends the same way. `_NEGATION` is the
third guard shape — one prefix, because De Morgan makes the complement of a `||` guard a negation
of the whole thing rather than a second combinator — and `terminal_else_regions()` names all 12
places it fires. It is the **only** reading here that takes reach away rather than adding it, so
its refusals are counted too: `_sole_test` will not spend a link that tests something besides the
argument, since negating a guard that admits too many refuses too many and a refused row loses a
site ij1 gives it.

The same ticket stopped the walk reading a name's overloads as one span (`_walk_spans` against
`_methods`), and the two are one commit because each masked the other: `Compiler.open` was reached
without a guard down both paths, so removing either alone moved nothing at all. `SPAN_UNION` is
what the collapse would cost if it came back and `CONTEXT.md`'s hundred-and-forty-fourth caution
is what the pair is a specimen of.

WHY `showDialog` IS NOT AN ENTRY POINT, AND WHAT THAT COST
==========================================================
[#164](https://github.com/aseeber/PyFiji/issues/164): the framework calls a **signature**, not a
name. `PlugInFilterRunner:61-63` calls `showDialog` behind `instanceof ExtendedPlugInFilter`, and
`:48` calls `setup` on a `PlugInFilter` — so a plain `PlugIn` whose `showDialog()` is a private
helper under an `arg` guard, or whose `setup()` is one, had every site in it read as reached by
every row of the class. `ij.plugin.NewPlugin` is the worked case: `run(arg)` calls `showDialog()`
only under `arg.equals("text+dialog")` (`:66-67`), so eight of its nine rows cannot reach
`:158`'s `addCheckbox("Menu Bar", true)` — and `arg_reach` *found* that guard and `_basis` threw
it away. `_FRAMEWORK_SIGNATURES` is the fix and `_GUARD_OWNERS` is the half that is not the fix:
dropping `showDialog` from the first must not drop it from the second, or `ij.plugin.filter.ImageMath`
loses the stored-field gate that keeps nineteen rows narrow.

WHAT A SITE'S *LINE* SAYS THAT ITS METHOD CANNOT
================================================
[#179](https://github.com/aseeber/PyFiji/issues/179): the framework calls a **method**, and ij1
writes fork sites into the branches *inside* it. `ij.plugin.filter.Transformer.setup:22` is
`return IJ.setupDialog(imp, DOES_ALL+NO_UNDO)` under
`if (arg.equals("fliph") || arg.equals("flipv"))`, and `Rotate 90 Degrees Right` and `Left` are
backed by that class and cannot reach the line. `_basis` therefore asks two questions where it
used to ask one: what reaches the **method**, and what the guard at the site's own **line**
admits. **35 attributions over 7 sites in 5 classes went away and 8 changed basis from
`structural` to `arg`** — the second kind being the half a partition of rows cannot see, which is
what `BASIS_COUNTS` is for. Two rows changed verdict, both from `one arm of two` to
`no fork site`, which is the *stronger* answer: `Rotate 90 Degrees Right` and `Left` reach no
fork at all, so their invariant cells are unconditional. `SETUP_DIALOG_ROWS` is **75** — 76 until
#225 read `Filler.setup`'s terminal `else` and `Label` joined them.

The other half of that ticket is why it is one ticket. `pattern.search(line)` kept the **first**
literal of a guard, so `arg.equals("fliph") || arg.equals("flipv")` read as `equals:fliph` alone.
While reach came from the method that was invisible — a guard only ever widened a helper's reach,
and every helper here was reached by some arm. The moment a guard decides a *statement* it
becomes a false exclusion, and `Flip Vertically` would have read as unable to reach a line ij1
admits it to. Same for three shapes that are not guards at all and were equally harmless before:
a negated test, a test on an assignment's right-hand side, and a test passed as an argument.
`_guard_tests` holds all four readings and `GUARD_SHAPES` holds the population each was measured
on. **None of those three moves a cell today** — 0 attributions were added — and they are in
because the population that matters is the lines a site could land on, not the cells that moved.

**23 rows moved and none of them gained a claim.** Nine left `one arm of two` for
`needs a reading`, which is the tool admitting it cannot resolve a site it used to attribute; six
left it for `no fork site`, which is *stronger* evidence — those rows reach no fork at all, so
their invariant cell is unconditional rather than one arm of two. Three kept the verdict with the
basis corrected `structural` to `arg`, four were already `refused` and one already `not measured`.
The `setup-dialog` figures did not move at all: 78 of 90, 14 invariant, 7 at risk, all four
unchanged, because every one of those 24 sites is in a method the framework really does call.
THE GUARD MODEL IS RECURSIVE, AND THREE CAUSES IN SERIES
=========================================================
[#226](https://github.com/aseeber/PyFiji/issues/226). `_GUARD_OWNERS` is not the wrong shape — it
names the methods a chain on **the row's** argument can live in, and that is the right answer to
that question. What the walk had no second question for is ij1's other kind of dispatcher: a method
that dispatches on a string of its own, handed to it as a **literal** by another method of the
class. `RoiManager.runCommand(String cmd)` is `run(String arg)`'s exact shape and `setOverlay:2913`
calls it with `"show all"`, so every branch's helper was a free edge and the constructor read as
reaching `delete`, `open`, `saveOne`, `saveMultiple`, `multiMeasure` and `removePositions`.

So a dispatcher is any method that tests its own first `String` parameter (`_dispatch_methods`), and
a literal at a call site gates its branches as the row's argument gates `run`'s. `DISPATCH_LITERALS`
is the population: **10 edges over 5 classes**, the ticket's own figure member for member, and it
splits **8 / 2** with the halves moving reach in opposite directions — 8 into a non-owner
(`RoiManager.runCommand` x4, `Recorder.record` x2, `RoiManager.multiMeasure`, `Compiler.open`), where
gating narrows, and 2 into `run` itself, where `edges()` already held a guard owner to its free
edges and gating widens. A call passing anything but a literal keeps every edge it had.

**Three causes, in series on one path, and the ticket predicted they were independent.** Priced one
at a time over the fork-site methods the constructor's closure reaches: none of them 6, the
collision alone 6, the guard closing alone 6, the literal alone **2**, literal + guard closing
**0**. The collision measures zero in every pair — two other paths out of `showWindow` reach the
same place — which by the hundred-and-forty-fourth caution is a latent cause and not a discharge.
And the literal alone leaves **2** rather than the ticket's predicted 0; reading that residue is
what found the third cause, which is `_guard_walk` closing a guard at the depth the *line* is
entered with rather than the depth its branch keyword sits at. See `braced_else_guards()`,
`GUARD_CLOSINGS` and the hundred-and-forty-ninth caution.

`_self_calls` and `_inherited_call` are the other two rules, and measuring their population before
choosing a rule is what found it was **two** populations: 3 edges over 2 classes by the
literal-first-argument oracle, of which `ContrastAdjuster:1081` is a name inside
`Recorder.recordString("setMinAndMax("+…)` and not a call at all. That defect is seven times larger
— `IN_STRING_CALLS`, 21 edges over 8 classes — and what is left of the real collision is
`NAME_COLLISIONS`, 2 edges over 1 class, both `RoiManager.showWindow`'s `java.awt.Container.add`.

**The seed is taken and the pin is kept.** `reach`'s default is
`entry_methods(lines) | constructor_seed(lines)`; the framework instantiates a plugin before it
calls `run(arg)`, so the constructor is unconditional for every row of every class. It adds 87
method names to the summed structural closure across the 155 and moves **no attribution** —
`ctor_seed_price()` is 0 and the asset is byte-identical. The price function now compares the two
seed *readings* rather than the shipped one against a counterfactual, so it stays derivable and goes
red on the event the argument turns on. What did **not** move: `BASIS_COUNTS`, `SITE_COUNTS`,
`GUARD_SHAPES`, `SPAN_UNION`, `NO_ENTRY`, `PASS_THROUGH_PRICE`, `OUTSIDE_SHARE`, `SHADOWED_FIELDS`
and `DIGEST`. What did: `OVERLAP` 2 -> 10 and `TERMINAL_ELSE.calling_out` 4 -> 5, both of them the
guard fix showing itself in a second census and both read against the java before re-pinning.

The twelve `NO_ENTRY` rows keep `class-level` and do **not** take the `no fork site` verdict the
ticket expected. `class-level` says *nothing here decides whether this row reaches these sites*;
`no fork site` is a positive claim that it reaches none, and the constructor's closure is not
exhaustive — a user who clicks the window ij1 shows reaches every button handler by a route no
static walk of this class follows.
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import hashlib
import pathlib
import re
import sys
import typing

ROOT = pathlib.Path(__file__).resolve().parent.parent
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
ASSET = ROOT / "docs" / "wayfinder" / "macro-fork.tsv"

#: Wherever an unpacked `ij-1.54p` source tree happens to be. Not committed — 5.9 MB, and
#: `docs/agents/measuring.md` §2 says how to fetch it. `--write` needs it; `--check` degrades
#: to the digest without it. `tools/dicom_dictionary.py` set this precedent.
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: `tools/macro_fork_arms.js`'s output: `IJ.setupDialog`'s return value across every arm it has,
#: measured under `jjs` in seconds with no Fiji and no dialog. The `setup-dialog` family's ruling
#: is the only one in `FAMILIES` that is a *measurement* rather than a reading, and this is it.
ARMS = ROOT / "docs" / "wayfinder" / "macro-fork-arms.tsv"

#: What the arms reference has to say, or the ruling above it has lost its evidence. Keyed on the
#: case name so a re-run that renames a case fails loudly; the values are the two integers ij1
#: returned, which is what a reading of five lines cannot supply.
ARMS_EXPECTED = {
    "stack-harness": ("15", "false"),        # the arm every one of the 78 rows recorded
    "stack-opt-stack": ("47", "true"),       # the Yes arm, through the same door
    "stack-hide": ("15", "false"),           # hideProcessStackDialog lands where the reference is
    "composite-harness": ("47", "true"),     # the third arm, and it goes the other way
    "composite-slice": ("15", "false"),      # …unless the options name `slice`
    "single-slice": ("15", "false"),         # the free control
    "single-no-options": ("15", "false"),    # and it holds with no options at all
}

# ---------------------------------------------------------------- the families
#: One entry per way the harness's options string can change what ij1 does.
#:
#: `arms` is the ruling and it is a **reading**, made once per family and cited, never per
#: row — a per-row ruling is a typed list, and ADR 0014:147 is what that costs. `differ`
#: means a click can reach a state the reference did not record; `coincide` means the two
#: paths provably end on the same statement; `unruled` means nobody has read the sites yet
#: and the rows say so.
#:
#: `sites` is derived from the tree, so a caller ij1 adds in a later version appears here
#: without anybody remembering to add it — and `--check` pins the count, so it appears as a
#: red check demanding the reading rather than as a silently wider table.
FAMILIES: tuple[tuple[str, str, str, str], ...] = (
    (
        "setup-dialog", r"IJ\.setupDialog\s*\(", "differ",
        "IJ.java:1247-1285 forks on Macro.getOptions() before its YesNoCancelDialog; "
        "the reference took `return flags` (one plane), a click can answer Yes "
        "(flags|DOES_STACKS, the whole stack)",
    ),
    (
        "checkbox", r"\.addCheckbox\s*\(", "differ",
        "GenericDialog.java:1340-1354 — getNextBoolean reads cb.getState() and then "
        "discards it under macro options, answering isMatch(options, key) instead; no key "
        "of `path=<tmp>/o.tif` can match, so every checkbox read false",
    ),
    (
        "checkbox-group", r"\.addCheckboxGroup\s*\(", "differ",
        "addCheckboxGroup fills the same `checkbox` vector getNextBoolean reads "
        "(GenericDialog.java:620-660), so its members fork identically",
    ),
    (
        "preview-checkbox", r"\.addPreviewCheckbox\s*\(", "coincide",
        "GenericDialog.java:606-612 is addCheckbox(label, false, true) — the default is "
        "false, which is also what the macro arm reads, so the two agree",
    ),
    (
        "save-dialog", r"new\s+SaveDialog\s*\(", "differ",
        "SaveDialog.java:63 isMacro() takes the `path=` key, so the reference wrote to the "
        "harness's own file with no dialog; a click gets a save dialog",
    ),
    (
        "open-dialog", r"new\s+OpenDialog\s*\(", "differ",
        "OpenDialog.java:64-77 checks only a *title*-keyed option and has no `path=` "
        "fallback, so the dialog showed and the dismisser cancelled it; a click picks a file",
    ),
    (
        "directory-chooser", r"new\s+DirectoryChooser\s*\(", "differ",
        "DirectoryChooser has the same title-keyed-only escape as OpenDialog, so the "
        "dismisser cancelled; a click picks a folder",
    ),
    (
        "yes-no-cancel", r"new\s+YesNoCancelDialog\s*\(", "differ",
        "YesNoCancelDialog has no macro escape at all, so it showed and the dismisser "
        "cancelled — which is one of three answers a click has",
    ),
    (
        "get-options", r"Macro\.getOptions\s*\(\s*\)", "unruled",
        "74 sites, each its own reading; published with the sites and no verdict rather "
        "than folded into one",
    ),
    (
        "macro-running", r"IJ\.macroRunning\s*\(\s*\)", "unruled",
        "IJ.run sets macroRunning and a click does not (IJ.java:325-326), so this is the "
        "same instrument artefact reached through a different flag; 43 sites, unread",
    ),
)

#: Families whose arms provably coincide, and so are not a fork. Derived from FAMILIES so the
#: two cannot disagree.
COINCIDE = frozenset(name for name, _, arms, _ in FAMILIES if arms == "coincide")
DIFFER = frozenset(name for name, _, arms, _ in FAMILIES if arms == "differ")
UNRULED = frozenset(name for name, _, arms, _ in FAMILIES if arms == "unruled")

# There was a `NOT_A_ROWS_CLASS` guard here, excluding `GenericDialog`, `NonBlockingGenericDialog`,
# `PlugInFilterRunner`, `Macro` and `IJ` from the row join — on the argument that they are the
# *mechanism* and would put every row in every family. **A mutation pass deleting it survived**, and
# measuring said why: **no row's `klass` is any of the five** (0 each, over 156 distinct row
# classes) and **no class hands off to one** (0 edges). A menu row is never backed by a dialog. So
# the guard suppressed nothing and was decoration — `docs/agents/measuring.md`: *count how many of
# your specimens exercise the branch that does something, and if the answer is zero, the branch is
# decoration.* Deleting it leaves the asset byte-identical, which is the proof.

#: A row whose outcome is one of these never reached its own body, so it is not evidence
#: about any arm. `command-effects.md` owns the outcome vocabulary.
NOT_MEASURED = frozenset({"CONTROL", "NOT RUN", "NO INSTRUMENT", "TIMED OUT"})

#: The verdict buckets. A partition of the 424 rows; `--check` asserts the sum.
VERDICTS = (
    "one arm of two",
    "needs a reading",
    "no fork site",
    "arms coincide",
    "refused",
    "not measured",
)

#: SHA-256 of the committed asset, so `--check` is offline. Regenerate with `--write`.
DIGEST = "8cd2e8d4fc5dacb25f70588bd45b3d9f12f12447d3d8c1c7bf467dbbe7f58aa7"

#: The site counts this tree produced, per family. Pinned so a re-fetched or bumped ij1 tree
#: that has grown a caller fails loudly instead of widening the table in silence — which is
#: the failure `is_built`'s docstring had and nothing read.
#: `checkbox` is 245 and not the tree's 261 `addCheckbox` calls: 16 pass a literal `false`,
#: which is what the macro arm reads too, so `scan_sites` drops them.
SITE_COUNTS = {
    "setup-dialog": 24, "checkbox": 245, "checkbox-group": 8, "preview-checkbox": 14,
    "save-dialog": 25, "open-dialog": 33, "directory-chooser": 1, "yes-no-cancel": 11,
    "get-options": 74, "macro-running": 43,
}

#: Site attributions per basis, pinned. The ratchet #157 needed and did not have: the defect it
#: fixed moved ten rows and one site from `structural` to `arg` or to nothing at all, and a
#: partition of *rows* cannot see that — every one of the ten kept its verdict. Read off the
#: committed asset, so this clause runs with no ij1 source tree.
#: `structural` shrinking is the direction the tool wants; it growing means a gate stopped firing.
#: **504/94 until #179 read the guard at a site's LINE rather than at its method.** 35
#: attributions went away and 8 more changed basis to `arg`, over six classes, and only two rows
#: changed verdict — which is the whole reason this dict is here and not derived from `VERDICTS`.
#: **461/102 until #190 stopped reading a declaration as a call** (`_self_calls`). Two
#: attributions went away over one class and **no row changed verdict**, so this dict is the only
#: ratchet in the repo that saw the fix at all: `Compiler...`'s `checkbox@showDialog:273` went
#: from `structural` to `arg`, which is the same site on stronger evidence, and `Edit...` lost it
#: outright, which is the site it never reached. 537 edges went with them and 535 changed nothing,
#: because a spurious edge only shows up where it lands on a fork site.
#: **459/103 until #225 gave the terminal `else` of a dispatch chain a guard and stopped the walk
#: reading a name's overloads as one span.** Seven attributions moved, over two classes, and the
#: two halves are not symmetric — which is the finding, because the ticket predicted they would
#: be. The terminal `else` alone moves **five**, all of them `ij.plugin.filter.Filler.setup:53`;
#: the overload collapse alone moves **zero**; together they move seven, because the last two are
#: `ij.plugin.Compiler.open:219`, which is reached by *both* defects and so is masked by either.
BASIS_COUNTS = {"structural": 452, "arg": 105, "class-level": 28, "via": 125}

#: Where a site's method is reached both unconditionally and under a guard, pinned. See
#: `structural_overlap()`. It was **94 attributions over 24 sites in 9 classes** before #164 fixed
#: the structural seed, 24 over 12 in 5 before #179 read guards per statement, three sites before
#: #190 stopped reading a declaration as a call, two after it, and it is now **one** — which is
#: where the shrinking stops, because what is left is not a defect:
#:
#: * `ij.plugin.filter.Printer.print` is genuinely called both ways — unguarded from
#:   `run(ImageProcessor)` (`:31`), which is the framework's own signature, and again from
#:   `setup`'s `equals:setup` branch (`:65`). `structural` is the true answer and the per-arg
#:   entry is redundant rather than wrong.
#:
#: **Every entry this comment used to carry beside it has been explained and removed, and the
#: last two went together.** `ij.plugin.Compiler.open` was reached without a guard by two
#: different paths — the terminal `else` of the argument chain (`run:36` falls to
#: `compileAndRun(arg)` at `:40`, which calls `open` at `:52`) and the overload collapse
#: (`edit()`'s body sat inside `run`'s union span and calls `open` at `:45`). Removing either
#: alone left the other, so each measured zero here and this dict did not move; removing both is
#: [#225](https://github.com/aseeber/PyFiji/issues/225). `Compiler.showDialog` was #190's
#: declaration edge, and `Concatenator`'s entry was a negated test on an assignment, which
#: `_guard_tests` stopped reading as a branch condition.
#:
#: A **growing** entry is the finding to read: it means a gated site went back to being
#: structural for the whole class.
#:
#: **It grew, 2 to 10, and [#226](https://github.com/aseeber/PyFiji/issues/226) is the one case
#: where growing is not that.** The eight arrivals are `ij.plugin.filter.Analyzer.resetCounter`,
#: reached from `setup:104` inside `} else if (arg.equals("clear")) {` and from `reset:305`
#: unguarded. The guarded call is the *new* reading: `:102`'s braceless `if (IJ.macroRunning())`
#: used to close the branch guard, so `:104` read as free and the method was structural **only**.
#: Now it is known to be reached both ways, which is what this dict counts. `structural` is still
#: the true answer — `reset()` really does call it with no test on `arg` — so the per-arg entry is
#: redundant rather than wrong, exactly as `Printer.print` has been. **No attribution moved and
#: the asset is byte-identical**, which is the check that the growth is a wider *reading* and not
#: a lost gate.
OVERLAP = {"attributions": 10, "sites": 3, "classes": 2}

#: The terminal `else` of an argument dispatch chain, pinned. See `terminal_else_regions()`, which
#: names every one. [#225](https://github.com/aseeber/PyFiji/issues/225) asked for this population
#: derived rather than listed, so a re-fetched tree that grows one is a finding rather than a
#: silent widening — and the direction matters more here than anywhere else in this file, because
#: a negation **takes reach away** and a wrong one hides a fork.
#:
#: `calling_out` is 4 of the 12, and it is why this is not the ticket's own figure of nine regions
#: over six classes: that probe modelled the `else` as an **edge** in the call graph and counted
#: only the regions that call a method of the class. Eight of these reach a fork site *directly*,
#: on the statement `_basis` has read since #179 — `ij.plugin.filter.Filler.setup:52`, whose body
#: is one `return IJ.setupDialog(imp, …)` and no call at all, is the specimen, and is why the
#: terminal `else` alone moves five attributions where that probe measured none.
#: **`calling_out` is 5 since [#226](https://github.com/aseeber/PyFiji/issues/226)**, and the
#: arrival is `ij.plugin.filter.Transformer.run:56` — a braced `} else {` whose second body line is
#: `rotateOverlay(-90)` at `:58`. The region used to end at `:57` because the guard closed on the
#: body's second line, so the census reported a region that calls nothing where ij1 writes a call
#: into it. The negation is sound and is the one this file cares about most: `:47`'s
#: `if (arg.equals("right"))` under `:44`'s `right || left` makes the `else` exactly
#: `Rotate 90 Degrees Left`, so `rotateOverlay(-90)` belongs to that row and to no other. The
#: region count did not move, which is the assurance that no *new* negation was invented — only
#: an existing one now covers the lines it always governed.
TERMINAL_ELSE = {"regions": 12, "calling_out": 5, "classes": 11}

#: What `_methods`' union of a name's overloads *would* cost the walk, pinned. See
#: `span_union_price()`. [#225](https://github.com/aseeber/PyFiji/issues/225) stopped the walk
#: reading it, and this is the road back, held the way #191 holds `CTOR_SEED_PRICE`: a decision is
#: only as durable as the number it was taken on. It grows when a re-fetched tree adds an overload
#: with another method between its occurrences — `ij.plugin.Compiler` is exactly that shape,
#: `run(String arg)` at `:31` and a second top-level class's `run()` at `:318`.
#:
#: `swallowings` 544 and `methods` 376 are one population counted two ways, and the pair is a
#: correction: `_methods`' docstring quoted #190's *"544 whole methods"*, and 544 is the number of
#: `(union span, method it swallows)` **pairs** — 376 distinct methods, some of them inside two or
#: three unions at once. `lines` reproduces that probe's 11 814 exactly.
SPAN_UNION = {"swallowings": 544, "methods": 376, "classes": 28, "lines": 11814}

#: What the guard reader read and what it refused, over the row-backing classes, pinned. See
#: `guard_shapes()`. Every decision `_guard_tests` documents is a decision about a shape, and this
#: is the population each was taken on — a `union for a disjunction` that is exact because two
#: lines parenthesise their pair expires the day a third line does not.
#:
#: `outside_owner` was #179's own residue, reported as one number — 23 — and as *the limit*. It is
#: **11**, and [#212](https://github.com/aseeber/PyFiji/issues/212) is the ticket that found out
#: why: the census applies the class-wide pattern to every line of the class, so it counted a
#: helper's own `String arg` parameter and even a `for (String arg: moreColors)` loop variable as a
#: test on the row's argument. **12 of the 23 were the class's stored field** — all of
#: `ij.plugin.filter.ImageMath.dialogItemChanged:480-495` — and the walk reads those now, which is
#: `outside_field`. The other 11 are ruled one by one in `NAME_SCOPE_RULINGS`, and the road that
#: would read them is priced in `PASS_THROUGH_PRICE`.
#:
#: The pair moves `tests` 287 -> 299 and `guards` 265 -> 272 with it, because a line the walk reads
#: is a line this census counts. **`outside_owner` did not move when #225 stopped the walk
#: collapsing overloads**, which is still worth saying because it could have: a helper swallowed by
#: a union `run` span read as inside a guard owner and now reads as its own non-owner method. None
#: of the 544 swallowings holds a dispatch test.
#:
#: `refused_negation` is #225's, and it counts a *looseness* rather than a drop — see
#: `guard_shapes()`. 17 of the 272 guards are conditions holding a dispatch test **and** something
#: else, so a terminal `else` below one of them leaves its literal admitted rather than negating
#: it. `ij.plugin.filter.Filler.setup:49` is the specimen and the reason the reading exists. It did
#: not move with #212: all seven of `dialogItemChanged`'s new guards are nothing but argument tests.
GUARD_SHAPES = {"tests": 299, "guards": 272, "dropped_negated": 4, "dropped_assignment": 8,
                "dropped_argument": 1, "dropped_comment": 1, "two_tests_and": 2,
                "outside_field": 12, "outside_owner": 11, "refused_negation": 17}

#: Why each method in `outside_owner`'s residue tests a variable that is not the row's argument,
#: keyed `Class.method`. See `outside_owner_tests()`, which derives the population, and
#: `PASS_THROUGH_PRICE`, which prices reading them anyway.
#:
#: A ruling per **method** and not per class, because the question is about one scope. `--check`
#: goes red both ways: a residue method with no entry here is a reading nobody has done, and an
#: entry naming a method no longer in the residue is a ruling about a line that has moved.
NAME_SCOPE_RULINGS = {
    "ij.plugin.Colors.getColors":
        "`arg` is the loop variable of `for (String arg: moreColors)` in a static varargs helper "
        "(:270), so it is not the row's argument under any reading; the class's one row has no "
        "fork site either way",
    "ij.plugin.Hotkeys.installHotkey":
        "`arg` IS the row's argument — `run:19` passes it unchanged and there is no other call — "
        "but :32 is `boolean byName = arg.equals(\"install2\");`, an assignment, which "
        "`_guard_tests` refuses inside a guard owner too, so it gates nothing wherever it is read",
    "ij.plugin.MacroInstaller.installFile":
        "`path` is this helper's parameter and the class's only call passes a local of "
        "`installStartupMacros` (:568), not the row's argument; :248 is an assignment besides",
    "ij.plugin.MacroInstaller.installFromIJJar":
        "called on a fresh instance from `installFromJar:275`, so the parameter is that method's "
        "and not the row's; :294's condition is joined with `|| installMacros` and so is not a "
        "statement about the argument either way",
    "ij.plugin.Macro_Runner.runMacroFile":
        "the first parameter is spelled `name` exactly as `run`'s is, and `run` passes a LOCAL "
        "`path` into it (:39, :61) while `runMacroFromIJJar:221` passes its own; :74 is the "
        "`_CONDITION_CONTEXT` specimen this file already names",
    "ij.plugin.MeasurementsWriter.save":
        "the one place a helper's parameter really is the row's argument, unchanged, from the "
        "class's single call (`run:13`) — and reading it is the whole of `PASS_THROUGH_PRICE`",
    "ij.plugin.SimpleCommands.showDirectory":
        "`run:56` calls `showDirectory(arg.replace(\"showdir\", \"\"))` and the callee reassigns "
        "the parameter at :221, so the name holds a third value; reading `equals:image` here "
        "would refuse all 24 of the class's rows",
    "ij.plugin.ZProjector.run2":
        "`arg` is the row's argument, passed unchanged from `run:137`, but :179's condition is "
        "`arg.equals(\"\") && projImage!=null`, so it is not a statement about the argument alone",
}

#: How much of this table is a site in a method that is not a guard owner, pinned. See
#: `outside_owner_share()`. **222 of the 478 sites and 200 of the 585 non-`via` attributions**, and
#: that is the argument for #212's change being worth taking while it moves nothing: the region the
#: walk did not cover is a third of the answer, and what kept it correct was that no dispatch test
#: happened to land in it. Read against `sum(SITE_COUNTS.values())` and `BASIS_COUNTS`, both pinned
#: above, so the fractions are two derived numbers rather than a sentence.
OUTSIDE_SHARE = {"sites": 222, "attributions": 200}

#: What reading a helper's own parameter as the row's argument would move, pinned. See
#: `pass_through_price()`. One attribution, and it is a **correct** one, against two false
#: narrowings the tree already holds — which is why the road is priced rather than taken.
#: Reaching zero does not make it takeable; it means the one right answer has gone too.
PASS_THROUGH_PRICE = {"attributions": 1, "rows": 1, "classes": 1}

#: Where a method declares its own copy of the field the argument was stored in, pinned. See
#: `shadowed_fields()`. Five spans of `ij.plugin.AVI_Reader`, which is what makes `_shadows` a
#: branch this tree exercises rather than a defence nobody can reach — the test #233 applied
#: before deleting one. Growing means another class has the shape and a guard there would have
#: been read off the wrong variable.
SHADOWED_FIELDS = {"spans": 5, "classes": 1}

#: The row-backing classes the framework reaches with **no entry method at all**, pinned. See
#: `no_entry_classes()`. Made visible by [#164](https://github.com/aseeber/PyFiji/issues/164),
#: which turned the entry test from a name match into a signature match, and ruled by
#: [#191](https://github.com/aseeber/PyFiji/issues/191). Every one is an `ij.plugin.frame` class
#: whose `run(String arg)` is inherited and empty, so its unconditional path is the
#: **constructor** — and `supers` is **2** rather than 1, which is the figure a derived reading
#: earns: nine of the twelve extend `PlugInFrame` and three extend `PlugInDialog`, and #191's own
#: ticket named only the first. A thirteenth class, or a superclass whose inherited `run` stops
#: being empty, is a finding rather than a silent widening.
NO_ENTRY = {"classes": 12, "rows": 12, "supers": 2, "with_a_site": 4}

#: What making the constructor a framework entry point **would** move, pinned. See
#: `ctor_seed_price()`. This is the price of the road
#: [#191](https://github.com/aseeber/PyFiji/issues/191) did not take, and it is pinned rather
#: than written down because a decision not to change something is only as durable as the reason
#: for it — `CONTEXT.md`'s hundred-and-forty-fifth caution.
#:
#: The constructor **is** the framework's unconditional call for those twelve, so seeding the
#: structural closure there would be right if the closure were sound. It is not: the whole price
#: falls on one row, `ROI Manager...`, whose `class-level` attributions would become `structural`
#: claims — `delete`, `open`, `saveOne`, `saveMultiple`, `multiMeasure` and `removePositions`,
#: every one of them a button handler that a click on the menu row does not run. The tool would
#: read as *more* resolved and be less correct, which is the one direction this table exists to
#: refuse.
#:
#: **The cause is one edge and it is measured**: `RoiManager.runCommand(String cmd)` is a second
#: dispatcher with `run(String arg)`'s exact shape, `setOverlay:2913` calls it with the literal
#: `"show all"`, and `_GUARD_OWNERS` does not hold it — so every branch's helper is a free edge.
#: Cutting `runCommand`'s edges alone takes the constructor's reach from 8 fork-site methods to
#: **0**; undoing the overload collapse alone takes it to 6, and the inherited-name collision at
#: `showWindow:132` (`add("Center", scrollPane)` is `Container.add`, not this class's `add`) takes
#: it to 8 — that is, moves nothing. So when this pin reaches zero the seed is takeable, and until
#: then it is not: [#226](https://github.com/aseeber/PyFiji/issues/226).
#:
#: **14 until #225, and the sentence above is why the pin is worth having.** That ticket undid the
#: overload collapse for its own reasons and this fell out with it: the reach went to exactly the
#: 6 fork-site methods #191 predicted, and the price to 11 attributions — `multiCrop:1352,1353`
#: and `scale:2411` are the three that left, all three of them false. So a road not taken got
#: cheaper by three without anybody costing it again, which is the whole argument for pinning a
#: counterfactual and is `CONTEXT.md`'s hundred-and-forty-fifth caution paying for itself once.
#: **0 since [#226](https://github.com/aseeber/PyFiji/issues/226), which is the ticket that took
#: the seed.** This no longer prices a road not taken; it prices the *difference between the two
#: readings*, and `reach`'s default is now the second of them. See `ctor_seed_price()` for why it
#: is kept rather than retired, and `constructor_seed()` for what shipped.
#:
#: **14 until #225, 11 until #226, 0 after it**, and the three causes were in **series on one
#: path** rather than in parallel — which is the finding, because the ticket predicted the
#: opposite. `RoiManager()` calls `showWindow:102`, which calls `add("Center", scrollPane):132`
#: (`java.awt.Container.add`, not this class's), which reaches `addRoi:352`, `updateShowAll:424`,
#: `setOverlay:2026` and finally `runCommand("show all"):2913`, whose every branch was a free edge.
#: Cutting the collision alone moves nothing because two other paths out of `showWindow` reach the
#: same place; gating the dispatcher alone leaves **2** fork-site methods rather than the ticket's
#: predicted 0, because `runCommand`'s branches are braced and `_guard_walk` was losing a braced
#: guard on the body's second line. All three, and it is 0.
CTOR_SEED_PRICE = {"attributions": 0, "rows": 0, "classes": 0}

#: Every string literal handed into a second dispatcher, pinned. See `dispatch_literals()`, which
#: names all ten. The ticket's own figure, reproduced member for member.
#:
#: `owner` is the half that runs the other way and it is why this is one dict rather than two
#: numbers: 8 of the 10 enter a method `_GUARD_OWNERS` does not hold, where gating **narrows**, and
#: 2 enter `run` itself, where `edges()` already restricted a guard owner to its free edges and
#: gating **widens**. A rule whose two halves move reach in opposite directions cannot be checked
#: by a total, so the split is pinned with it.
DISPATCH_LITERALS = {"edges": 10, "classes": 5, "owner": 2}

#: Calls `_inherited_call` refuses as not this class's, pinned. See `name_collisions()`. Both are
#: `ij.plugin.frame.RoiManager.showWindow`'s `add("Center"/"East", …)`. **Growing is the direction
#: to read**, because this rule takes an edge away and a narrowing is what lets a fork hide: a new
#: entry is a call somebody must confirm is really inherited before the refusal stands.
NAME_COLLISIONS = {"edges": 2, "classes": 1}

#: Method names spelled inside a string literal and read as a call before
#: [#226](https://github.com/aseeber/PyFiji/issues/226), pinned. See `in_string_calls()`. **21 over
#: 8**, seven times `NAME_COLLISIONS`, and the reason the two are separate pins although one oracle
#: caught both: a name in a string is not a call at all, so no reading of the callee's parameters
#: is involved and no class has to be confirmed by eye.
IN_STRING_CALLS = {"edges": 21, "classes": 8}

#: What `_guard_walk`'s closing-depth fix covers that the pre-#226 reading did not, pinned. See
#: `braced_else_guards()` and `GUARD_CLOSINGS`. **71 lines over 11 classes and zero attributions**
#: — #212's shape exactly, and the same argument for taking it: the region was read as unguarded,
#: which is the widening direction, and nothing was mis-attributed only because no site of this
#: tree lands on one of the 71. What it *did* cost is the recursive guard, which reads those very
#: lines.
BRACED_ELSE_GUARDS = {"lines": 71, "classes": 11}

COLUMNS = (
    "label", "paths", "klass", "arg", "outcome", "tier",
    "families", "sites", "reference_arm", "click_arm", "stack1", "dlg", "wrote", "verdict",
)

# ---------------------------------------------------------------- the tree scan

#: A Java method signature at the start of a line, opening its body on the same line. Used to
#: name the *enclosing method* of a site, which is what decides reachability for the
#: `setup-dialog` family: `PlugInFilterRunner` calls `setup` unconditionally (`:48`) and
#: `showDialog` unconditionally for an `ExtendedPlugInFilter` (`:61-63`), so a site in either
#: is reached by every row the class backs — while a site in an ordinary method is not.
#:
#: The return type is `[\w<>\[\].,]+` with **no space in the class** and at most one further
#: word after it. Allowing a space there made the pattern ambiguous with the `\s+` that follows
#: — both could match the same character — and a long non-matching line then backtracked
#: exponentially: the first draft of this tool did not finish in two minutes. `_signature`
#: pre-filters on the cheap facts (ends in `{`, contains `(`), which is what keeps the scan
#: linear.
#:
#: **It already matches a constructor, which is the opposite of what
#: [#191](https://github.com/aseeber/PyFiji/issues/191)'s ticket assumed.** The modifier group is
#: optional, so `public RoiManager() {` is read with `public` as the return type and `RoiManager`
#: as the name: **309** of this tree's constructors are spans, in 138 of its 352 files and 32 of
#: them in 20 row-backing classes. What a constructor is *not* is an **entry point**, and that is
#: `entry_methods` below — a different decision, taken separately, and the one #191 actually
#: turned on. Only a constructor with no access modifier is invisible here, because then there is
#: no word in front of the name for the return type to eat: 17 occurrences in 12 files, none of
#: them in the twelve classes `no_entry_classes` names.
_SIGNATURE = re.compile(
    r"^\s*(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?(?:synchronized\s+)?"
    r"(?:[\w<>\[\].,]+ )+(?P<name>\w+)\s*\((?P<args>[^)]*)\)\s*(?:throws [\w, ]+)?\{\s*$"
)


@functools.lru_cache(maxsize=65536)
def _signature(line: str):
    """`_SIGNATURE` behind a cheap guard, so a 6000-line file is scanned once and quickly.

    A pure function of the exact line text, and a `re.Match` is read-only, so the result is
    cached on the string itself: the same few hundred Java sources are scanned again and again.
    """
    stripped = line.rstrip()
    if not stripped.endswith("{") or "(" not in stripped or ";" in stripped:
        return None
    return _SIGNATURE.match(line)
_NOT_A_METHOD = frozenset({"if", "for", "while", "switch", "catch", "return", "new", "else", "do"})

#: The three ways one ij1 class hands a row to another. #146 measured 131 such sites in 41
#: classes backing 121 of the 424 rows, so a fork site behind a hand-off is exactly the
#: per-arm gap this ticket exists to close, and ignoring it would rebuild the file-level
#: bound the ticket is complaining about.
_HANDOFF = re.compile(
    r"""IJ\.(?:runPlugIn|run|doCommand)\s*\(\s*"(?P<target>[^"]+)"""
)

#: How a row's own argument is tested inside an entry method. ij1's dispatch is a chain of
#: these, and the branch body is usually a single unbraced call, so the literal is what connects
#: an arg to the helper method that holds the fork site.
#: The **kind** of test is captured, not only the literal: `arg.equals("image")` does not admit
#: `image-roi` and `arg.startsWith("showdir")` does admit `showdir0`. Matching every literal as
#: a prefix would have widened `SimpleCommands`' `showdir` branch correctly and `OverlayCommands`'
#: `image` branch wrongly — and `image`/`image-roi` happen to have a branch each, so the wrong
#: rule produced the right answer here and would not elsewhere.
#:
#: The **variable** is not part of the pattern. It is read off the signature being scanned, by
#: `dispatch_names`, and spliced in by `_arg_test`. Hardcoding it as `arg` is what #157 was filed
#: on: `ij.plugin.Commands` is `run(String cmd)` (`Commands.java:17`), so the class read as
#: having no gate at all and all eight of its methods as reached by all ten of its rows.
#:
#: **Nor is the *context*, and [#190](https://github.com/aseeber/PyFiji/issues/190) asked whether it
#: has to be — the answer is that #179 already made it so, and the counts are `GUARD_SHAPES`.**
#: #190 raised `macro = !arg.equals("")` (`Concatenator:44`) as a spurious guard, on the ground
#: that a spurious guard *narrows*. It is not one any more: `_guard_tests` refuses four line
#: shapes that are not branch conditions, and the census says how often — **4** negated, **8**
#: on an assignment's right-hand side, **1** passed as an argument and **1** in a comment, 14
#: lines over the row-backing classes. This pattern stays context-free deliberately, because the
#: accept rule lives in `_is_condition` as an **allowlist**: an unread shape then reads as *no
#: guard* and widens, which is the direction that cannot hide a fork. Deciding it here would
#: make it a denylist.
_ARG_TEST_TAIL = (r'\s*\.\s*(?P<kind>equals|equalsIgnoreCase|startsWith|contains)'
                  r'\s*\(\s*"(?P<lit>[^"]*)"')

#: The entry methods that receive the row's **plugin argument**, and therefore name the variable
#: a dispatch chain tests: `PlugIn.run(String)` and `PlugInFilter.setup(String, ImagePlus)`.
#: `showDialog` is deliberately absent although it is an entry point below —
#: `ExtendedPlugInFilter.showDialog(imp, command, pfr)` is handed the **command label**, which
#: `PlugInFilterRunner` keeps as a constructor parameter separate from `arg` (`:44-46`) and passes
#: at `:63`. A gate read off `command` would test a menu label against the `arg` column and admit
#: nothing at all, which is a *narrowing* error and so the direction that can hide a fork.
_DISPATCH_ENTRIES = frozenset({"run", "setup"})

#: A `String` field declared at class level. Needed because a class can take the argument in one
#: entry method and dispatch on it in another: `ij.plugin.filter.ImageMath` does `this.arg = arg`
#: in `setup` (`:45-46`) and reads the field in `showDialog` (`:436-458`), and dropping that gate
#: would widen nineteen rows.
_STRING_FIELD = re.compile(r"^\s*(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?"
                           r"String\s+(?P<name>\w+)\s*[=;,]")

#: `<field> = <param>;` or `this.<field> = <param>;` — how the argument reaches such a field.
_STORED_IN = r"(?:this\s*\.\s*)?(?P<field>\w+)\s*=\s*%s\s*;"


def _arg_test(names: set[str]) -> re.Pattern | None:
    """The dispatch-chain pattern for a set of variable names, or `None` for no names.

    The word boundary is the load-bearing half: without it `myarg.equals("x")` reads as a
    gate on `arg`, and a spurious gate narrows reach. The alternation is sorted for a stable
    pattern and nothing more — a first draft claimed the order stopped `arg` shadowing an
    `argument` that shares its prefix, and that is not true, because `re` backtracks out of
    the short alternative when the tail fails. The mutation pass is what said so.
    """
    if not names:
        return None
    alternation = "|".join(sorted(re.escape(n) for n in names))
    return re.compile(r"\b(?:" + alternation + r")" + _ARG_TEST_TAIL)

#: A line whose first non-blank characters open a comment. The whole-line test and **not** a strip
#: at the first `//`, because 17 lines of this tree carry `//` inside a test's own literal —
#: `Editor.java:524`'s `code.startsWith("// include ")` and six spellings of
#: `startsWith("http://")` among them — so a strip would cut a live test in half. The one
#: commented-out dispatch test in a row-backing class (`ij.plugin.filter.ImageMath:49`) is a whole
#: line, and `guard_shapes` pins that population so the cheap rule is only used while it holds.
_LINE_COMMENT = re.compile(r"^\s*//")

#: What a dispatch test may sit to the right of and still be a **branch condition**: the open
#: parenthesis of an `if`/`while`, or a boolean operator joining it to another term. An allowlist
#: and not a list of exclusions, because a shape nobody has read then reads as *no guard*, and no
#: guard leaves the branch open — the widening direction, which cannot hide a fork. Measured over
#: the 155 row-backing classes: of 287 dispatch tests inside a guard owner, the character to the
#: left of one — after `_statement_stem` takes off any prefix negation — is an `if`'s paren 258
#: times, a `|` 11 and a `&` 9. The other nine are the two shapes below plus the one comment.
#:
#: Applied to the **first** test on the line and not to each one, which is the difference between
#: reading a statement and reading a neighbour. `ij.plugin.Macro_Runner:56` is why:
#: `boolean fullPath = name.startsWith("/") || name.startsWith("\\") || …` is an assignment, and
#: its second term sits behind a `||` like any conjunct of a real condition. Per test, that line
#: yields a guard from a statement that gates nothing.
_CONDITION_CONTEXT = ("(", "&", "|")


def _negated(prefix: str) -> bool:
    """Whether a test at the end of `prefix` sits under a `!`, its own or a group's.

    Three spellings, all of them in this tree: `!arg.equals("")` (`URLOpener:27`),
    `macro = !arg.equals("")` (`Concatenator:45`), and `!(IJ.isMacro()&&arg.equals("none"))`
    (`Selection:36`), where the `!` is on a group two terms wide. So the walk keeps a stack of the
    parentheses still open and asks whether **any** of them was negated, rather than looking at the
    character next door.

    Negation is not modelled anywhere else in this file, so a negated test states nothing about
    the row and the branch is left open. That is a widening, and it is the fix to a narrowing:
    `URLOpener:27`'s guard read as admitting the empty argument *alone* when ij1 admits every
    argument but it.
    """
    stack: list[bool] = []
    bang = False
    for ch in prefix:
        if ch == "!":
            bang = True
            continue
        if ch == "(":
            stack.append(bang)
            bang = False
            continue
        if ch == ")":
            if stack:
                stack.pop()
            bang = False
            continue
        if not ch.isspace():
            bang = False
    return bang or any(stack)


def _guard_tests(line: str, pattern: re.Pattern | None) -> tuple[str, ...]:
    """Every `kind:literal` on `line` that gates a branch, as one guard's alternatives.

    **All of them and not the first.** `arg.equals("fliph") || arg.equals("flipv")`
    (`Transformer:22`) is one guard admitting either, and keeping only `fliph` read
    `Flip Vertically` as unable to reach a line ij1 admits it to — invisible while a site's basis
    came from its *method*, and a false exclusion the moment it comes from its line, which is why
    the two halves of #179 are one ticket.

    **A conjunction is treated the same way, and in this tree that is exact rather than merely
    safe.** Nine lines hold two tests; the two that also hold an `&&` join the pair inside a
    parenthesised group — `isTextRoi && (arg.equals("draw") || arg.equals("fill")) && …`,
    `Filler:24` and `:59` — so admitting either is what ij1 does. No line in the tree joins two
    tests with a top-level `&&`, which would want admits-*all*; `guard_shapes` pins that at two
    lines so the decision is re-read if it stops being free. Union either way, because a guard
    admitting too few **drops** a site, and a dropped site is a fork nobody can see.

    Four readings that are not branch conditions, each dropped rather than believed, and each
    harmless while the basis was per method:

    * a **negated** test — 4, `_negated` above.
    * a test on an **assignment's** right-hand side — 8, `Resizer:26`'s
      `boolean crop = arg.equals("crop");`. The branch is the `if (crop)` further down, on a local
      this walk does not follow, so the assignment gates nothing at all.
    * a test passed as an **argument** — 1, `LutLoader:64`'s `showLut(fi, arg.equals(""));`.
      `showLut` is called unconditionally with a flag, and reading the flag as a gate charged the
      call to the one row whose argument is empty and dropped it from every other.
    * a test inside a **comment** — 1, `_LINE_COMMENT` above.
    """
    if pattern is None or '"' not in line or _LINE_COMMENT.match(line):    # a test quotes a literal
        return ()
    matches = list(pattern.finditer(line))
    if not matches:
        return ()
    if not _is_condition(line, matches[0].start()):
        return ()
    return tuple(f"{m.group('kind')}:{m.group('lit')}" for m in matches
                 if not _negated(line[:m.start()]))


#: A line that **opens a branch**, with the closing brace of the branch before it allowed in
#: front: `if (`, `} else if (`, `else {`, and a bare `else` with its body on the next line are
#: all of ij1's spellings. `else if` is told from `else` by the tail, because the chain reader in
#: `reach` needs the difference — an `else if` continues a chain and a plain `else` terminates it.
#:
#: Anchored at the start of the line, which is exact for ij1's formatting and deliberately narrow:
#: a branch this does not recognise leaves the chain reader with nothing to negate, so the else
#: reads as ungated and the site stays `structural` — the reading this file had before #225 and
#: the direction that cannot hide a fork.
_BRANCH = re.compile(r"^\s*(?:\}\s*)*(?P<head>else\s+if|else|if)\b\s*(?P<tail>.*)$")


def _branch_opener(line: str) -> str | None:
    """`"if"`, `"else if"`, `"else"`, or `None` for a line that opens no branch.

    `else if` is normalised to two words however ij1 spaced it, and an `if` that is a **word
    inside** something else cannot reach here because the match is anchored. The one shape that
    needs care is `else` followed by an `if` on the *next* line, which Java allows and this tree
    does not use: it would read as a terminal `else` and negate the chain one branch early, which
    widens the else's guard rather than narrowing it. `terminal_else_regions()` is the census that
    would show it arriving.
    """
    if "if" not in line and "else" not in line:
        return None
    m = _BRANCH.match(line)
    if not m:
        return None
    head = m.group("head")
    return "else if" if head.startswith("else") and head != "else" else head


#: What may be left of a branch condition once its argument tests are struck out, for the
#: condition to still be **only** a statement about the argument: the grouping parentheses and
#: Java's `or`. Anything else — a conjunct, a comparison, a call — means the branch can be false
#: for reasons that say nothing about the argument.
_ONLY_ARG = frozenset("()| \t")


def _sole_test(line: str, pattern: re.Pattern | None) -> bool:
    """Whether `line`'s branch condition is **nothing but** tests on the row's argument.

    Asked of a dispatch chain's links and of nothing else, because it is the one place where
    `_guard_tests`' union-for-a-conjunction reading flips direction. That reading is stated as
    safe on the ground that *"a guard admitting too few drops a site"* — true while a guard is
    read positively, and **false under the negation** a terminal `else` needs: negating a guard
    that admits too many refuses too many, and the site is dropped from a row that reaches it.

    `ij.plugin.filter.Filler.setup:49` is the specimen and it cost this reading a rewrite.
    `} else if (roi!=null && roi.getType()==Roi.POINT && arg.equals("fill")) {` yields
    `equals:fill` like any other link, so a chain that spends it puts `fill` in the negation and
    `Fill` stops reaching `:53` — which ij1 runs for exactly that row, whenever the selection is
    not a point. The link is refused instead: its literal stays admitted by the `else`, which is
    the widening direction and the one that cannot hide a fork.

    A condition that wraps across lines has no closing parenthesis here and is refused for the
    same reason. A disjunction of non-argument terms (`if (foo || arg.equals("x"))`) is refused
    too, although negating it would be sound — `terminal_else_regions()` counts the refusals so
    the looseness is a number rather than a shrug.
    """
    if pattern is None:
        return False
    m = _BRANCH.match(line)
    if not m or not m.group("tail").startswith("("):
        return False
    tail = m.group("tail")
    depth = 0
    for i, ch in enumerate(tail):
        depth += (ch == "(") - (ch == ")")
        if depth == 0:
            condition = tail[1:i]
            break
    else:
        return False
    residue = pattern.sub("", condition)
    return bool(condition) and set(residue) <= _ONLY_ARG


def _line_depth(line: str, depth: int) -> int:
    """The brace depth a line's own statement sits at, which is not the depth it is entered with.

    `} else {` is entered at the depth of the `if`'s **body** and its `else` belongs to the `if`:
    without this, a chain whose branches are braced never matches its own terminal `else` and
    #225's negation fires only on ij1's unbraced chains. Only the braces *before* the first other
    character count, so a line that closes a block and opens an unrelated one is read at the depth
    it closes to.
    """
    if "}" not in line:
        return depth
    closing = 0
    for ch in line:
        if ch.isspace():
            continue
        if ch != "}":
            break
        closing += 1
    return depth - closing


def _statement_stem(line: str, at: int) -> str:
    """The statement context to the left of a test at `at`, with prefix negation stripped.

    A trailing `!` is not context, it is an operator applied to the test: `ij.plugin.Concatenator:45`'s
    `macro = !arg.equals("")` is an **assignment** whose right-hand side happens to be negated, and
    `ij.plugin.Animator:31`'s `… && !arg.equals("options")` is a **condition** whose term happens to
    be. Stripping it first is what lets `_is_condition` and `guard_shapes` agree about which of the
    two readings stopped a line — and they must, because one of them is the census that reports the
    other's decisions.
    """
    stem = line[:at].rstrip()
    while stem.endswith("!"):
        stem = stem[:-1].rstrip()
    return stem


def _is_condition(line: str, at: int) -> bool:
    """Whether the test starting at `at` is in a **branch condition** at all.

    `_CONDITION_CONTEXT`, and see its comment for why this is asked of the line's first test only.
    An empty left context is a condition: ij1 wraps long conditions, and a continuation line
    beginning with the test carries its operator on the line above.
    """
    stem = _statement_stem(line, at)
    return not stem or stem[-1] in _CONDITION_CONTEXT


#: How `_guard_tests` spells a guard with more than one alternative, and how `_admits` reads it
#: back. Java's own operator, so the guard column reads like the line it came from. Safe as a
#: separator because no test literal in the tree contains it — `tests/test_macro_fork.py` is where
#: that is measured rather than assumed.
_ALTERNATIVE = "||"

#: How a **terminal `else`** of an argument dispatch chain is spelled, and the third guard shape in
#: this file. [#225](https://github.com/aseeber/PyFiji/issues/225) asked whether the negation is a
#: new shape or whether `_admits` grows a sense of the chain, and the answer is that it is one
#: prefix, because De Morgan makes it one: the else of `if (arg.equals("edit")) … else if
#: (arg.equals("options")) … else …` admits every argument that **no** literal above it admits,
#: which is `not(` the `||` guard those literals already spell `)`. So the negation wraps a whole
#: guard rather than sitting on each alternative, `_guard_tests` is untouched, and `_admits` grows
#: one line rather than a second combinator.
#:
#: Unambiguous by construction: a guard always begins with one of `_ARG_TEST_TAIL`'s four kinds,
#: so no un-negated guard can begin with this prefix, and no *literal* can either — a literal is
#: never the head of the string. `tests/test_macro_fork.py` plants the round trip.
_NEGATION = "not:"

#: A call to a method of *this* class: a bare name followed by `(`, not preceded by a `.`.
#: Deliberately loose **inside a method body** — an over-wide edge there makes an arg's reach
#: larger, which widens the `one arm of two` bucket rather than shrinking it, so the error is in
#: the direction that does not let a fork hide. `--sites` prints the reach so the looseness is
#: inspectable.
#:
#: That argument is about a *body* and it was written as if it were about a line, which is
#: [#190](https://github.com/aseeber/PyFiji/issues/190): applied to a **declaration** the same
#: looseness narrows, because an edge out of `void showDialog() {` reads as a call from whatever
#: span the line falls in, and a spurious *unguarded* edge is what puts a gated site back in the
#: structural set. So the rule is restated rather than dropped, and `_self_calls` is where the
#: restatement lives.
_SELF_CALL = re.compile(r"(?<![\w.])(?P<name>[a-z]\w*)\s*\(")


@functools.lru_cache(maxsize=65536)
def _self_calls_cached(line: str) -> frozenset[str]:
    """`_self_calls` as an immutable frozenset, cached per source line."""
    if "(" not in line or _signature(line):
        return frozenset()
    quoted = _string_spans(line)
    if not quoted:
        return frozenset(m.group("name") for m in _SELF_CALL.finditer(line))
    return frozenset(m.group("name") for m in _SELF_CALL.finditer(line)
                     if not any(lo < m.start("name") < hi for lo, hi in quoted))


def _self_calls(line: str) -> set[str]:
    """The methods of this class `line` calls, with a **declaration** calling nothing.

    `_SELF_CALL` cannot tell `showDialog();` from `public void showDialog() {`: in both the name
    is preceded by a space rather than a dot. Over the 155 row-backing classes that misreading
    is **537 edges in 29 classes, every one of them a declaration read as a call to itself** —
    not one is some other name appearing on a signature line, which is what makes the shape a
    single one and this predicate the whole of the fix.

    Skipping the line is safe on its own terms and not a heuristic: a Java method signature
    cannot contain a call, and `_signature` requires the line to *end* in `{` and hold no `;`,
    so a one-line body (`void f() { g(); }`) is not matched here and keeps both of its edges.
    That leaves the one-liner's own name still reading as a call to itself — the residue this
    predicate does not clear, 258 such declarations in the tree of which 62 hold a call
    (`tools/mechanism_reach.py`'s `ONE_LINERS`), and none of them reaches a fork site.

    **A name inside a string literal is not a call**, which is
    [#226](https://github.com/aseeber/PyFiji/issues/226)'s smallest rule and its largest
    population. `_SELF_CALL` refuses a preceding word character or dot, and a quote is neither, so
    `Recorder.recordString("run(\\"HSB Stack\\");\\n")` read as an edge to this class's `run`. That
    is **21 edges over 8** of the 155 row-backing classes, `IN_STRING_CALLS` — seven times the
    inherited-name collision it was found beside, and a different defect: the text is not a call at
    all, so no reading of the callee's parameter types is involved. `ij.plugin.BatchProcessor`
    writes seven of them and `ij.plugin.frame.ColorThresholder` eight, both of them assembling
    macro source as text. A spurious edge **widens**, so this narrows, and it narrows exactly where
    Java would not compile a call.
    """
    return set(_self_calls_cached(line))


#: A Java string literal, with `\\"` escaped inside it. Used three ways and in one direction each:
#: `_string_spans` masks a name inside one out of `_self_calls`, `_literal_calls` reads the one a
#: call passes as its first argument, and `_inherited_call` asks whether any declared overload
#: could accept that literal at all.
_STRING_LITERAL = re.compile(r'"(?:[^"\\]|\\.)*"')


def _string_spans(line: str) -> list[tuple[int, int]]:
    """The `(start, end)` of every string literal on `line`, half-open over the quotes."""
    if '"' not in line:
        return []
    return [(m.start(), m.end()) for m in _STRING_LITERAL.finditer(line)]


#: A call whose **first** argument is a string literal: `runCommand("show all")`. The name is
#: matched exactly as `_SELF_CALL` matches it, so the two agree about what a call is, and the
#: literal is the group `dispatch_literals()` carries into the callee as a guard.
_LITERAL_CALL = re.compile(r'(?<![\w.])(?P<name>[a-z]\w*)\s*\(\s*"(?P<lit>(?:[^"\\]|\\.)*)"')


def _literal_calls(line: str) -> dict[str, frozenset[str]]:
    """`method name -> the string literals it is passed as a first argument on this line`.

    Several literals for one name is possible in principle and does not occur in this tree; where
    it did, `reach` admits a branch that **any** of them admits, which is the widening reading and
    so the one that cannot hide a fork.

    A call inside a string literal is excluded on the same terms as `_self_calls`, and it has to
    be: `ij.plugin.frame.ColorThresholder:664` writes
    `"  if (filter[i]==\\"stop\\")  run(\\"Invert\\");\\n"`, which spells a literal call to `run`
    inside a literal.
    """
    return dict(_literal_calls_cached(line))


@functools.lru_cache(maxsize=65536)
def _literal_calls_cached(line: str) -> tuple[tuple[str, frozenset[str]], ...]:
    """`_literal_calls` as nested immutable tuples, so no caller can mutate a cached entry."""
    if '"' not in line or "(" not in line:
        return ()
    quoted = _string_spans(line)
    out: dict[str, set[str]] = collections.defaultdict(set)
    for m in _LITERAL_CALL.finditer(line):
        if any(lo < m.start("name") < hi for lo, hi in quoted):
            continue
        out[m.group("name")].add(m.group("lit"))
    return tuple((name, frozenset(lits)) for name, lits in out.items())


#: The declared first-parameter types a Java `String` literal can be passed to. `Object` and
#: `CharSequence` are widening conversions; `Comparable` and `Serializable` are interfaces `String`
#: implements. None of the four is the first parameter of any overload this rule fires on today —
#: they are here so the rule refuses to fire rather than guessing, because refusing a real
#: self-call **narrows** reach and narrowing is the direction that hides a fork.
_STRING_COMPATIBLE = frozenset({"String", "Object", "CharSequence", "Comparable", "Serializable"})


def _inherited_call(name: str, literal: bool, overloads: dict[str, list[tuple[str, ...]]]) -> bool:
    """Whether `name(<a string literal>, ...)` is a call to something this class does not declare.

    [#226](https://github.com/aseeber/PyFiji/issues/226)'s second rule. `_self_calls` matches a
    **name** and nothing else, so `add("Center", scrollPane)` in
    `ij.plugin.frame.RoiManager.showWindow:132` — which is `java.awt.Container.add(String,
    Component)` — reads as a call to this class's `add`. **Arity does not discriminate it**: two of
    the three declared overloads take two arguments, as the call does. The argument's *type* does,
    where it is a literal, because a string literal's type is exactly `String`: if no declared
    overload can accept one first, Java is not calling this class's method and the edge is not a
    self-call. That is an oracle rather than a heuristic — it fires only on a literal, and a
    literal's type is not inferred, it is spelled.

    The population was measured **before** the rule was chosen, which is the ticket's own fourth
    criterion, and measuring it is what found that it was two populations: three edges over two
    classes by this oracle, of which `ij.plugin.frame.ContrastAdjuster:1081`'s `setMinAndMax` is a
    name inside `Recorder.recordString("setMinAndMax("+…)` and not a call at all. `_self_calls`
    now refuses that one for its own reason, so what is left here is **2 edges over 1 class**,
    `NAME_COLLISIONS`, and both are `RoiManager.add`.

    A no-argument overload cannot accept a literal either, so it does not save the name; a varargs
    or `_STRING_COMPATIBLE` first parameter does, and the rule then declines to fire.
    """
    if not literal:
        return False
    declared = overloads.get(name)
    if not declared:
        return False
    for types in declared:
        if not types:
            continue
        first = types[0]
        if first in _STRING_COMPATIBLE or first.endswith("..."):
            return False
    return True


def _overloads(lines: list[str]) -> dict[str, list[tuple[str, ...]]]:
    """`method name -> the declared parameter types of each of its overloads`.

    Per **occurrence**, so a name declared three times has three entries — which is what
    `_inherited_call` needs, since one overload accepting a `String` first is enough to make the
    call this class's own.
    """
    out: dict[str, list[tuple[str, ...]]] = collections.defaultdict(list)
    for name, params, _, _ in _method_spans(lines):
        out[name].append(_param_types(params))
    return dict(out)


def _node_name(node: str | tuple[str, str]) -> str:
    """The method a call-graph node names, whether or not it carries a literal."""
    return node[0] if isinstance(node, tuple) else node


def _without(nodes: set, owner: str) -> set:
    """`nodes` less every node naming `owner`, so a method's self-recursion is not an edge.

    The plain-name subtraction this replaces could not see `(owner, literal)`, and a dispatcher
    that calls itself with a literal is a shape ij1 has: `RoiManager.runCommand(ImagePlus, String)`
    delegates to `runCommand(cmd)` — with a variable there, but the guard is written for the
    literal case rather than against this tree's luck.
    """
    if not nodes:
        return nodes
    return {n for n in nodes if _node_name(n) != owner}


def _edges_on(line: str, names: set[str], overloads: dict[str, list[tuple[str, ...]]],
              dispatchers: dict[str, set[str]]) -> set[str | tuple[str, str]]:
    """The call-graph nodes `line` opens, as a name or as `(dispatcher, literal)`.

    One function so the reach walk and every census that reports a population read the same
    rule — the three refusals `_self_calls`, `_inherited_call` and the literal split are applied
    here and nowhere else, so a census that re-derived them would be a second reading of the same
    lines.
    """
    called = _self_calls_cached(line) & names
    if not called:
        return set()
    lits_tuple = _literal_calls_cached(line)
    if not lits_tuple:
        return set(called)
    lits = dict(lits_tuple)
    out: set[str | tuple[str, str]] = set()
    for name in called:
        passed = lits.get(name, frozenset())
        if _inherited_call(name, bool(passed), overloads):
            continue
        if name in dispatchers and passed:
            out.update((name, one) for one in passed)
        else:
            out.add(name)
    return out

#: What the framework calls unconditionally, keyed on the **signature** and not on the name. A
#: site in one of these, or in a method reachable from one with no `arg` test in the way, is
#: reached by every row the class backs. Four call sites, all of them casts:
#: `IJ.java:216,244` do `((PlugIn)thePlugIn).run(arg)`; `PlugInFilterRunner:48,162` do
#: `((PlugInFilter)theFilter).setup(arg, imp)`; `:87,254,266,340,457` do
#: `((PlugInFilter)theFilter).run(ip)`; and `:61-63` does
#: `((ExtendedPlugInFilter)theFilter).showDialog(imp, command, this)` — that last one **behind an
#: `instanceof`**, which is the whole of #164.
#:
#: A **name** is not an entry point, and the prose this replaces said so in its own last clause
#: (*"`:61-63` calls `showDialog` for any `ExtendedPlugInFilter`"*) while the code below it
#: matched by name. `ij.plugin.NewPlugin` declares `showDialog()` as a private helper its `run`
#: calls under `arg.equals("text+dialog")` (`:66-67`), and `ij.plugin.Clipboard` declares
#: `setup()` as one while implementing `PlugIn` and not `PlugInFilter`. Under a name match every
#: site in either is `structural` — reached by every row of the class — which is #144's own
#: complaint reproduced by the tool written to answer it.
#:
#: The signature is the sounder test **and** the cheaper one, and the two were measured against
#: each other before this was chosen: over the 155 row-backing classes with a source file, asking
#: `implements ExtendedPlugInFilter` transitively and asking for this parameter list disagree on
#: **0** classes, for `showDialog` and for `setup` alike. So the pick is on grounds other than the
#: answer. It is per *method* rather than per class, so it needs no tree-wide `extends` closure —
#: and a closure that missed a link would drop a genuine entry point, which **narrows** reach and
#: is the direction that lets a fork hide. The interface is a proxy for the signature anyway: a
#: class implementing `ExtendedPlugInFilter` with some other `showDialog` does not compile.
#: `tests/test_macro_fork.py` asserts the two agree over the real tree, so the proxy stays checked.
_FRAMEWORK_SIGNATURES: frozenset[tuple[str, tuple[str, ...]]] = frozenset({
    ("run", ("String",)),                                            # PlugIn.run
    ("run", ("ImageProcessor",)),                                    # PlugInFilter.run
    ("setup", ("String", "ImagePlus")),                              # PlugInFilter.setup
    ("showDialog", ("ImagePlus", "String", "PlugInFilterRunner")),   # ExtendedPlugInFilter
})

#: The methods a dispatch chain on the row's **own argument** can live in. A different question
#: from `_FRAMEWORK_SIGNATURES` above, and conflating the two into one `_ENTRY_METHODS` is what
#: #164 is: dropping `showDialog` from the framework set must not also stop `arg_reach` splitting
#: its calls, or `ij.plugin.filter.ImageMath` loses the gate `dispatch_names` exists to find —
#: it takes the argument in `setup`, stores it with `this.arg = arg` (`:45-46`) and dispatches on
#: the field in `showDialog` (`:436-458`). `ImageMath` **is** an `ExtendedPlugInFilter`, so its
#: `showDialog` is in both sets; a plain `PlugIn`'s guarded helper is in this one only, which is
#: exactly the distinction the name match could not draw.
#:
#: Matched by name, deliberately: a guard is a fact about the *body*, so an overload that is not
#: the framework's still dispatches on a field the framework's overload stored. Being wrong here
#: widens a guard's reach, and `edges` below only ever *narrows* with it.
#:
#: Since [#212](https://github.com/aseeber/PyFiji/issues/212) this set decides the **call graph**
#: only. The statement-level guard is computed in every method, and what a method outside this set
#: is read against is `_outside_pattern` — the stored field and nothing else, because a field is
#: one variable in every method of its class and a parameter is not.
_GUARD_OWNERS = frozenset({"run", "setup", "showDialog"})

def _dispatch_methods(lines: list[str]) -> dict[str, set[str]]:
    """`method name -> the names of its own first `String` parameter`, for every method that
    **tests** that parameter in its own body.

    [#226](https://github.com/aseeber/PyFiji/issues/226)'s first rule, and the answer to its
    question. `_GUARD_OWNERS` names the methods a chain on **the row's** argument can live in and
    it is not the wrong shape — it is the answer to a different question. What was missing is that
    ij1 has a *second* kind of dispatcher: a method that dispatches on a string of its own, which
    some other method of the class hands it as a **literal**. `ij.plugin.frame.RoiManager`'s
    `runCommand(String cmd)` is `run(String arg)`'s exact shape, and `setOverlay:2913` calls it
    with `"show all"`.

    So the guard model **is** recursive, and this is the population it is recursive over: a
    dispatcher is any method that tests its own first `String` parameter, wherever it is declared
    and whatever it is called. The literal at a call site then gates the callee's branches exactly
    as the row's argument gates `run`'s — the reading `arg_reach` already computes one level up.

    Keyed on a **name** with the parameter names unioned across its overloads, because everything
    downstream of `reach` is keyed on a name and ij1 spells the same dispatcher's parameter the
    same way in each overload here (`runCommand` is `cmd` in all three). A union widens the test
    pattern, and a wider pattern finds more guards, which **narrows** the reach out of a
    dispatcher — so `DISPATCH_LITERALS` pins the population rather than leaving the union to
    argument.
    """
    out: dict[str, set[str]] = collections.defaultdict(set)
    for name, params, lo, hi in _method_spans(lines):
        var = _first_string_param(params)
        if not var:
            continue
        pattern = _arg_test({var})
        for k in range(lo, min(hi, len(lines))):
            if _LINE_COMMENT.match(lines[k]):
                continue
            if _guard_tests(lines[k], pattern):
                out[name].add(var)
                break
    return dict(out)


#: How `reach` reads a method that is **not** a guard owner, for the statement-level guard.
#:
#: * `"field"` — the shipped reading since #212: only a `String` field the plugin argument was
#:   stored into, and only where that method does not shadow it (`_shadows`). A field is the same
#:   variable wherever it is read, so there is no call to resolve and nothing to get wrong.
#: * `"name"` — the counterfactual: the class-wide pattern, every entry method's parameter name as
#:   well. That is the reading `guard_shapes`' own `outside_owner` census implied before #212 split
#:   it, and `pass_through_price()` is what it would move. It is **not** taken; see
#:   `NAME_SCOPE_RULINGS`.
#: * `"none"` — the pre-#212 reading, no guard outside an owner at all. Kept so a test can restore
#:   it, the way `_walk_spans` is kept for the collapse #225 removed.
OUTSIDE_READINGS = ("field", "name", "none")


def _class_name(path: pathlib.Path) -> str:
    return "ij." + path.relative_to(TREE).with_suffix("").as_posix().replace("/", ".")


def _enclosing(lines: list[str], index: int) -> tuple[str, int]:
    """The name and line of the method containing `lines[index]`, or `("?", 0)`.

    A backward scan for the nearest signature, which is wrong for a site inside an anonymous
    inner class and right for all 24 `setup-dialog` sites — checked by eye against the list
    `--sites` prints. The name is used only to report *which* method holds a site; no verdict
    is computed from it, so a miss shows up as a `?` in a column rather than as a wrong arm.

    A **constructor** is one of the names this can return, since `_SIGNATURE` matches one — which
    is worth saying because #191 expected the opposite. No site in this tree is in one (0 of the
    committed asset's `sites` cells name `Class.Class`), so the column has never shown it.
    """
    for j in range(index, -1, -1):
        m = _signature(lines[j])
        if m and m.group("name") not in _NOT_A_METHOD:
            return m.group("name"), j + 1
    return "?", 0


def _method_spans(lines: list[str]) -> list[tuple[str, str, int, int]]:
    """`(name, parameter list, first line, last line)` per method **occurrence**, 1-based.

    One entry per signature rather than per name, which is what separates this from `_methods`
    below: the reach walk wants one span per name, while `dispatch_names` needs the individual
    signature — `run(String cmd)` and `run(ImageProcessor ip)` are one span and two different
    answers to *what is this method's argument called*.
    """
    return list(_method_spans_cached(tuple(lines)))


@functools.lru_cache(maxsize=4096)
def _method_spans_cached(lines: tuple[str, ...]) -> tuple[tuple[str, str, int, int], ...]:
    """`_method_spans` on an immutable key; the list wrapper hands each caller a fresh copy."""
    out: list[tuple[str, str, int, int]] = []
    i = 0
    while i < len(lines):
        m = _signature(lines[i])
        if not m or m.group("name") in _NOT_A_METHOD:
            i += 1
            continue
        depth, j = 0, i
        while j < len(lines):
            depth += lines[j].count("{") - lines[j].count("}")
            if depth == 0 and j > i:
                break
            j += 1
        out.append((m.group("name"), m.group("args"), i + 1, j + 1))
        i = j + 1
    return tuple(out)


def _methods(lines: list[str]) -> dict[str, tuple[int, int]]:
    """`name -> (first line, last line)`, a name's overloads **unioned** into one span.

    This is the *name-level* answer and it is no longer the walk's unit: `_walk_spans` below is,
    since [#225](https://github.com/aseeber/PyFiji/issues/225). What is left here is the closure's
    vocabulary — `calls`, `guarded`, `structural` and `per_arg` are all keyed on a name, because
    `_enclosing` names a site's method and nothing else, so a per-signature *answer* would have no
    site to attach to. The union of the spans is what stopped being read.

    **What the union cost is `span_union_price()`**, which is the census #225 turned from a
    sentence into a reading: 544 whole methods of some other name swallowed in 28 classes, 11 814
    lines of excess span. [#190](https://github.com/aseeber/PyFiji/issues/190) priced *stopping*
    it at nothing — `structural` 459 and `arg` 103 either way — and that measurement was right and
    was not the whole story, because the collapse is half of a pair whose other half was masking
    it. Both are `ij.plugin.Compiler.open`; see `_walk_spans` and `reach`.

    A method whose signature wraps across lines is missed and its sites then attribute to the
    enclosing name, so `_enclosing` and this agree by construction: both anchor on `_SIGNATURE`.
    """
    spans: dict[str, tuple[int, int]] = {}
    for name, _, lo, hi in _method_spans(lines):
        was_lo, was_hi = spans.get(name, (lo, hi))
        spans[name] = (min(was_lo, lo), max(was_hi, hi))
    return spans


def _walk_spans(lines: list[str]) -> list[tuple[str, int, int]]:
    """`(name, first line, last line)` per method **occurrence** — what `reach` walks, since #225.

    One line of code and the whole of the second defect in
    [#225](https://github.com/aseeber/PyFiji/issues/225). Walking `_methods`' union instead put
    every method declared *between* two overloads inside the first one's body:
    `ij.plugin.Compiler` declares `run(String arg)` at `:31` and — in a second top-level class in
    the same file — `run()` at `:318`, so the union was `:31-322` and `edit()`'s own call to
    `open` at `:45` was read as a call from `run`, under whatever guard state `run`'s dispatch
    chain had left live. `span_union_price()` is how big that is across the tree.

    Kept as its own function rather than inlined **so it can be put back**: the two defects #225
    removed masked each other, each measuring zero alone, and the only way a test can still say so
    is to restore one at a time. `tests/test_macro_fork.py` swaps this and `_branch_opener` for
    their pre-#225 readings and asserts the site goes back to `structural` under either.
    """
    return [(name, lo, hi) for name, _, lo, hi in _method_spans(lines)]


def _first_string_param(params: str) -> str | None:
    """The name of a parameter list's first parameter, when its type is exactly `String`.

    `String[] versions` and `ImagePlus... args` are not the plugin argument and come back
    `None`; a leading `final` is dropped, since it says nothing about the type.
    """
    first = params.split(",")[0].strip()
    words = [w for w in first.split() if w != "final"]
    return words[1] if len(words) == 2 and words[0] == "String" else None


def _param_types(params: str) -> tuple[str, ...]:
    """The declared types of a parameter list, in order, for matching `_FRAMEWORK_SIGNATURES`.

    A leading `final` is dropped and a generic argument list is cut, so `final Vector<String> v`
    is `Vector`. Varargs keep their ellipsis: `ij.plugin.Concatenator`'s `run(ImagePlus... images)`
    comes back `("ImagePlus...",)` and is **not** `PlugInFilter.run(ImageProcessor)`, which is the
    point — `run` carries 19 distinct signatures across the 155 row-backing classes and only two
    of them are the framework's.
    """
    out = []
    for part in params.split(","):
        words = [w for w in part.strip().split() if w != "final"]
        if words:
            out.append(words[0].split("<")[0])
    return tuple(out)


def entry_methods(lines: list[str]) -> frozenset[str]:
    """The method **names** in `lines` that the framework calls with none of the row's logic between.

    One matching overload makes the whole **name** an entry point. The reason used to be that
    `_methods` collapsed overloads onto one span, and since
    [#225](https://github.com/aseeber/PyFiji/issues/225) it is not — `_walk_spans` walks each
    signature's own body — but the answer is the same, because everything downstream is keyed on
    a name: `_enclosing` gives a site its method's *name*, `reach` closes over names, and
    `_method_basis` asks whether a name is in the structural set. `ij.plugin.filter.ScaleDialog`
    declares both `setup(String, ImagePlus)` and a helper `setup()`, and the helper is inside the
    structural set either way. That is a widening, and widening is the direction that cannot hide
    a fork. The opposite case is measured and handled by construction:
    `ij.plugin.frame.ContrastAdjuster` declares `setup()` and `setup(ImagePlus)`, *neither* the
    framework's, so `setup` is not an entry point there at all.

    **The constructor is deliberately not in this set, and #191 priced the alternative rather
    than arguing it.** Twelve row-backing classes declare no entry method at all — see
    `no_entry_classes` — and for those the framework's unconditional call *is* the constructor,
    so this is the honest place to put it. Adding it moves `structural` 459 to 473 and
    `class-level` 28 to 14, all of it on the one row `ROI Manager...`, and every one of the 14 is
    false: they are button handlers reached through a second dispatcher the walk cannot see. The
    figure is `ctor_seed_price()` and the reason is `CTOR_SEED_PRICE`, which is a pin so that the
    day the reason expires the check fails instead of the comment going stale.
    """
    return frozenset(name for name, params, _, _ in _method_spans(lines)
                     if (name, _param_types(params)) in _FRAMEWORK_SIGNATURES)


#: A class declaration, named only. Deliberately **not** `_CLASS_DECL`, which requires an
#: `extends` clause because `_superclass` is the only thing that wanted it: reusing it here would
#: have returned `None` for every class that declares no superclass — most of the tree — and
#: `constructor_seed` would then be quietly empty for them. That is a *narrowing*, so nothing
#: would have gone red; `tests/test_macro_fork.py` measures the name against `path.stem` over all
#: 155 row-backing classes, which is what caught it.
_CLASS_NAME = re.compile(r"^\s*(?:public\s+|final\s+|abstract\s+)*class\s+(?P<name>\w+)\b")


def _own_class(lines: list[str]) -> str | None:
    """The simple name of the file's own top-level class, or `None`.

    The **first** class declaration, which is the public one the file is named for. A second
    top-level class further down — `ij.plugin.Compiler` has one — declares its own constructor
    under its own name, and that name is not this one, so the seed cannot pick it up by accident.
    `tests/test_macro_fork.py` measures this against `path.stem` over all 155 row-backing classes,
    because the seed is only sound while the two agree.

    **Block comments are tracked rather than ignored**, and that is not defensive: the word
    *class* in prose reaches this pattern. `ij.plugin.MacroInstaller:16` is
    `class to install macros in menus and by the ImageJ class to install macros at startup. */`,
    a javadoc continuation line, and it yields the class name `to` one line above the real
    declaration. The whole-tree measurement is what found it — a wrong name makes
    `constructor_seed` empty, which is a *narrowing*, so nothing else would have gone red.
    """
    in_comment = False
    for line in lines:
        text = line
        if in_comment:
            end = text.find("*/")
            if end < 0:
                continue
            text, in_comment = text[end + 2:], False
        while True:
            start = text.find("/*")
            if start < 0:
                break
            end = text.find("*/", start + 2)
            if end < 0:
                text, in_comment = text[:start], True
                break
            text = text[:start] + " " + text[end + 2:]
        if _LINE_COMMENT.match(text):
            continue
        m = _CLASS_NAME.match(text)
        if m:
            return m.group("name")
    return None


def constructor_seed(lines: list[str]) -> frozenset[str]:
    """The class's own constructor, where it declares one, as a name for the structural seed.

    **The seed [#191](https://github.com/aseeber/PyFiji/issues/191) priced and declined and
    [#226](https://github.com/aseeber/PyFiji/issues/226) takes.** The framework instantiates a
    plugin and *then* calls `run(arg)` — `IJ.runPlugIn` does `newInstance()` before the cast at
    `IJ.java:216,244` — so the constructor is executed unconditionally for every row of every
    class, not only for the twelve `no_entry_classes` names. It was refused because the closure out
    of it was unsound, not because the seed was wrong: `RoiManager`'s constructor read as reaching
    `delete`, `open`, `saveOne`, `saveMultiple`, `multiMeasure` and `removePositions`, every one a
    button handler a click on the menu row does not run.

    All three causes of that are gone — `_guard_walk`'s braced-`else` guard, `_dispatch_methods`'
    recursive literal and `_inherited_call`'s collision — and `ctor_seed_price()`, the pin #191
    left behind, is **0**. The price stays derived rather than retired, because a pin that is
    checked only until it is acted on is a pin nobody can use afterwards: it now compares the two
    *readings* rather than the shipped one against a counterfactual, so it goes red exactly when
    ij1 grows an edge from a constructor to a fork site — which is the event the whole argument
    turns on.
    """
    own = _own_class(lines)
    return frozenset({own}) & set(_methods(lines)) if own else frozenset()


def dispatch_names(lines: list[str]) -> tuple[dict[str, set[str]], set[str]]:
    """What *this* class calls the plugin argument: per entry method, and as a stored-in field.

    ij1 does not agree with itself about the name. Of the 155 classes backing a row, 102 spell
    `run(String arg)`, and **nine** spell it something else — eight names, `path` twice:
    `cmd`, `path`, `theURL`, `args`, `name`, `urlOrName`, `initialSearch`, `operation`.
    `ij.plugin.Commands` is `run(String cmd)`, which is the specimen #157 was filed on.

    The second element is not an embellishment. `ij.plugin.filter.ImageMath` takes the argument
    in `setup(String arg, ImagePlus imp)`, stores it with `this.arg = arg` (`:45-46`), and
    dispatches on the **field** in `showDialog` (`:436-458`); reading only the signature of the
    method being scanned would drop that gate and widen nineteen rows, which is the opposite of
    this ticket's direction. So a `String` field the parameter is assigned to counts too — and a
    **local** of the same shape does not, because a spurious gate narrows reach and narrowing is
    what lets a fork hide.
    """
    spans = _method_spans(lines)
    inside: set[int] = set()
    for _, _, lo, hi in spans:
        inside.update(range(lo, hi + 1))
    fields = {m.group("name")
              for n, line in enumerate(lines, start=1) if n not in inside
              for m in (_STRING_FIELD.match(line),) if m}

    params: dict[str, set[str]] = collections.defaultdict(set)
    for name, args, _, _ in spans:
        if name in _DISPATCH_ENTRIES:
            var = _first_string_param(args)
            if var:
                params[name].add(var)

    stored: set[str] = set()
    for name, _, lo, hi in spans:
        for var in params.get(name, ()):
            pattern = re.compile(_STORED_IN % re.escape(var))
            for k in range(lo, min(hi, len(lines))):
                m = pattern.search(lines[k])
                if m and m.group("field") in fields:
                    stored.add(m.group("field"))
    return dict(params), stored


#: A local or parameter of type `String` declared inside a method body, including the loop variable
#: of an enhanced `for`. Spliced with a field's name by `_shadows` to ask whether that method reads
#: the field at all. `final` is allowed in front because Java allows it on both.
_SHADOW_DECL = r"\bString\s+%s\s*[=;:,)]"


def _shadows(lines: list[str], lo: int, hi: int, field: str) -> bool:
    """Whether the method occurrence `lo..hi` declares its own `field`, hiding the class's.

    The one narrowing this file does that has nothing to do with a guard: `ij.plugin.AVI_Reader`
    stores the row's argument in a field called `path` (`run:303`) and then declares
    `String path` as a **parameter** of five other methods — `openVirtual:354`, two `open`
    overloads at `:364` and `:377`, `readAVI:558` and `openAndReadHeader:628`. In those five the
    name is a different variable, so a test on it says nothing about the row, and reading one as a
    guard would refuse rows from a site ij1 admits them to. `SHADOWED_FIELDS` is the population and
    it is 5 spans in 1 class, so this is a branch the tree exercises rather than a defence nobody
    can reach — which is the test #233 applied before deleting one.

    Declarations only, and a plain assignment (`path = sd.getDirectory()+file`) is deliberately
    **not** one: assigning to the field is still the field.

    The parameter list is read off the signature line rather than passed in, so this answers for
    whatever span the walk is on — including the union span a test restores to check #225's
    collapse, which has a signature at its first line and no parameter list of its own.
    """
    pattern = re.compile(_SHADOW_DECL % re.escape(field))
    signature = _signature(lines[lo - 1]) if 0 < lo <= len(lines) else None
    if signature and re.search(r"\bString\s+" + re.escape(field) + r"\b", signature.group("args")):
        return True
    return any(pattern.search(lines[k]) for k in range(lo, min(hi, len(lines))))


def _outside_pattern(lines: list[str], lo: int, hi: int, stored: set[str], reading: str,
                     every: re.Pattern | None) -> re.Pattern | None:
    """The dispatch-test pattern for a method occurrence that is not a guard owner.

    One function so the walk, the census and the counterfactual cannot disagree about what
    *outside a guard owner* means — the three read the same rule with a different `reading`, which
    is `OUTSIDE_READINGS`. `every` is the class-wide pattern, passed in rather than rebuilt so the
    caller that already has it pays for it once.
    """
    if reading == "none":
        return None
    if reading == "name":
        return every
    return _arg_test({f for f in stored if not _shadows(lines, lo, hi, f)})


#: Where a guard's closing depth is read, which is `_guard_walk`'s one reading and #226's fix.
#:
#: * `"statement"` — the shipped reading: `_line_depth`'s `here`, the depth the branch keyword
#:   itself sits at, which is what the chain bookkeeping has used since #225.
#: * `"entered"` — the pre-#226 reading, the depth the *line* is entered with. The two differ only
#:   where a line closes a block and opens one, which is `} else if (cond) {`. Kept so a test can
#:   restore it and `braced_else_guards()` can price it, the way `OUTSIDE_READINGS` keeps `"none"`.
GUARD_CLOSINGS = ("statement", "entered")


def _guard_walk(lines: list[str], lo: int, hi: int, pattern: re.Pattern | None,
                closing: str = "statement",
                ) -> typing.Iterator[tuple[int, str | None, str | None]]:
    """Per line of one method occurrence: `(index, the guard live on it, a negation opened here)`.

    The state machine, extracted so that the walk and the census that reports it cannot disagree —
    `reach` reads the guard, `terminal_else_regions` reads the third element, and a census that
    re-derived the chain would be a second reading of the same lines, which is what
    `docs/agents/measuring.md` calls a count with nothing asserting it.

    Two states, and the chain is the one [#225](https://github.com/aseeber/PyFiji/issues/225)
    added. `guard` is the branch condition live at the current line and closes on brace depth,
    unchanged since #179. `chain` is the literals the dispatch chain at `chain_depth` has already
    **spent**, so that a terminal `else` can be guarded by their negation instead of by nothing —
    which is what `ij.plugin.Compiler.run:36` needed and no guard in this file could spell.

    A branch at the chain's own depth that is not a link breaks the chain, so a later `else` has
    nothing to negate. That is the tightened reading the ticket was told to take, and it is the
    difference between these regions and its first probe's, which let an `else` inherit any test
    above it in the method and attributed nineteen of its twenty moved cells to
    `ij.plugin.filter.ImageMath:464` — an `else` on `if (gd!=null && gd.wasCanceled())`, which has
    nothing to do with the argument.

    **A guard closes at `here` and not at `depth`, which is
    [#226](https://github.com/aseeber/PyFiji/issues/226).** The two differ on exactly one shape and
    it is the commonest branch in ij1: `} else if (cond) {` closes the previous link and opens its
    own on one line, so `line.count("{") - line.count("}")` is zero and `after == depth`. Setting
    `guard_depth = depth` therefore cleared the guard on the branch body's **second** line — the
    first survived only because `opened` is true on the branch line itself. `_line_depth` already
    computes the depth the line's own statement sits at, and the chain bookkeeping above has used
    it since #225; the guard did not. `ij.plugin.frame.RoiManager.runCommand:2287-2291` is the
    specimen: `showAll(LABELS)` at `:2289` read as gated by nothing while sitting inside
    `else if (cmd.equals("show all with labels"))`.

    A lost guard is the **widening** direction — an unguarded line is reached by every row of the
    class — so it could not hide a fork, and it moved **no attribution at all** on this tree. What
    it moved is 71 lines over 11 of the 155 row-backing classes, `BRACED_ELSE_GUARDS`, and the
    reason it is a fix rather than a tidy-up is that the recursive guard of
    `dispatch_literals()` reads those very lines: without it `runCommand("show all")` reaches
    `save`, `saveOne`, `getIndexes` and `setProperties` through branch bodies that read as
    unguarded, and `ctor_seed_price()` cannot reach zero.

    The index is 0-based into `lines`, matching `reach`'s own convention; the signature line is
    not walked.
    """
    end = min(hi, len(lines))
    if pattern is None:
        for k in range(lo, end):
            yield k, None, None
        return
    guard: str | None = None
    guard_depth = 0
    depth = 0
    chain: list[str] = []
    chain_depth = 0
    for k in range(lo, end):
        line = lines[k]
        here = _line_depth(line, depth)
        closes_at = here if closing == "statement" else depth
        opens = _branch_opener(line)
        test = _guard_tests(line, pattern)
        opened = bool(test)
        negation: str | None = None
        if test:
            # Only a link that is *nothing but* argument tests is spent into the chain. The
            # positive guard on this line is unaffected and stays the union it has been since
            # #179; what a refused link costs is that its literal is still admitted by the
            # terminal `else`, which is wider and cannot hide a fork. `_sole_test`.
            spend = list(test) if _sole_test(line, pattern) else []
            if opens == "else if" and chain and chain_depth == here:
                chain = chain + spend
            else:
                chain, chain_depth = spend, here
            guard, guard_depth = _ALTERNATIVE.join(test), closes_at
        elif opens == "else" and chain and chain_depth == here:
            negation = _NEGATION + _ALTERNATIVE.join(chain)
            guard, guard_depth = negation, closes_at
            chain, opened = [], True
        elif opens is not None and chain_depth == here:
            chain = []
        yield k, guard, negation
        after = depth + line.count("{") - line.count("}")
        if guard is not None and after <= guard_depth and not opened:
            guard = None
        depth = after


class Reach(typing.NamedTuple):
    """What one class's source says about which of its rows reach what, at both resolutions.

    `per_arg` and `structural` are per **method**; `guard_at` is per **line**, and a site needs
    both — which is the whole of [#179](https://github.com/aseeber/PyFiji/issues/179). `_basis`
    is the only place the two are combined, so a caller cannot get half the answer by accident.
    """

    #: `guard -> the methods that guard can reach`, closed over self-calls.
    per_arg: dict[str, set[str]]
    #: The methods no test on the row's argument gates, closed over self-calls from the framework's
    #: own entry points.
    structural: set[str]
    #: `line number -> the guard active on that line`, over **every** method since
    #: [#212](https://github.com/aseeber/PyFiji/issues/212) — a guard owner read against its own
    #: parameter and any stored field, anything else against the stored field alone. A line absent
    #: from this map is gated by nothing, which is what makes a site in an entry method
    #: `structural` rather than merely un-analysed.
    guard_at: dict[int, str]


#: The answer for a class whose source file is not in the tree: no gate, no structural closure,
#: no guarded line. Every site on such a class then falls to `class-level`, which is the bound
#: this table publishes rather than hides.
_NO_REACH = Reach({}, set(), {})


def _while_module_unchanged(fn):
    """`fn`, answering a repeated call from a copy of the first answer while no module global
    has been rebound.

    Five censuses ask `reach` the same question of the same class, and each walks every line of it
    again. The answer is a function of the arguments and of this module's own helpers, so the memo
    is dropped the moment any global's identity changes -- a test that swaps `_walk_spans` or a
    pin reaches the real function with its swap in place. Strong refs are held beside the
    identities so a freed object's address cannot be reused by a later swap. Every hit is a fresh
    `Reach` of fresh containers, so no caller can taint another through its result.
    """
    module = globals()
    state: list = [(), (), {}]                   # identities, refs, answers

    @functools.wraps(fn)
    def wrapper(lines, entries=None, outside="field", closing="statement"):
        refs = tuple(module.values())
        ids = tuple(map(id, refs))
        if ids != state[0]:
            state[:] = [ids, refs, {}]
        key = (tuple(lines), None if entries is None else frozenset(entries), outside, closing)
        answers = state[2]
        if key not in answers:
            answers[key] = fn(lines, entries, outside, closing)
        found = answers[key]
        return Reach({lit: set(ms) for lit, ms in found.per_arg.items()},
                     set(found.structural), dict(found.guard_at))
    return wrapper


@_while_module_unchanged
def reach(
    lines: list[str], entries: frozenset[str] | None = None, outside: str = "field",
    closing: str = "statement",
) -> Reach:
    """`arg literal -> the methods that literal can reach`, the methods every arg reaches, and
    the guard active at each line.

    ij1 dispatches a command's argument as a chain of `else if (arg.equals("x")) doThing();`,
    so the connection between an argument and the code that runs is the **helper name in that
    branch**, not a brace. This walks the entry methods, attributes each self-call to whichever
    literal guards it, then closes over self-calls so a helper's helper is attributed too. The
    variable the chain tests comes from `dispatch_names` — the signature, per class — because
    ij1 spells it nine different ways and a hardcoded `arg` finds no gate in `Commands` at all.

    A site in a method that no arg literal guards is reached by every row the class backs, and
    those methods come back as the second element. That is the `structural` basis: it is what
    makes the `setup-dialog` rows exact rather than a class-level bound, because every one of the
    24 sites is in a framework entry method or in a method reached from one with no arg test
    between.

    `entries` is the structural **seed** — the names the framework calls with none of the row's
    logic in the way — and defaults to `entry_methods(lines)`, the signature test. `build` passes
    the same thing; a caller who knows better may override it. Note what the default is *not*:
    it is not the guard-owner set, and #164 is the one bug that distinction was hiding. The
    default is derived from the snippet rather than fixed, so a planted case gets the right seed
    from its own signatures and cannot silently inherit a wider one.

    The third element is the statement-level answer, and it is the same walk: while the guard is
    live, every line it covers is recorded against it. That costs one dict write per line and it
    is what lets `_basis` refuse a site whose *statement* the row cannot reach even though it
    reaches the method — `Transformer.setup:22` is inside `setup`, which the framework calls for
    every row of the class, and inside `if (arg.equals("fliph") || arg.equals("flipv"))`, which
    two of its four rows fail.

    **What the walk's unit is, is `_walk_spans`, and it is one span per signature since
    [#225](https://github.com/aseeber/PyFiji/issues/225).** The vocabulary above is unchanged —
    `calls`, `guarded`, `structural` and `per_arg` are still keyed on a **name**, because
    `_enclosing` gives a site its method's name and nothing finer — but a method declared between
    two overloads is no longer walked as part of the first one's body. The guard itself is
    `_guard_walk`, which is also where the chain lives: a terminal `else` is guarded by the
    negation of the literals its chain already spent, so `Compiler.run:36` is a guard now rather
    than a hole.

    **Where the walk runs is every method, and what it reads outside a guard owner is `outside`**
    ([#212](https://github.com/aseeber/PyFiji/issues/212)). The default is the stored field, which
    is the same variable in every method of the class and so needs no call resolved; the other two
    readings are the counterfactual and the pre-#212 hole, both in `OUTSIDE_READINGS`. Only
    `guard_at` widens: `calls`, `guarded` and `free` are still written for a guard owner alone, so
    the call graph and the structural closure are bit-identical to what they were and this
    parameter can only ever take a **statement** away.
    """
    occurrences = _walk_spans(lines)
    names = {name for name, _, _ in occurrences}
    entries = (entry_methods(lines) | constructor_seed(lines)
               if entries is None else frozenset(entries))
    params, stored = dispatch_names(lines)
    overloads = _overloads(lines)
    dispatchers = _dispatch_methods(lines)

    # The second dispatcher's own split, computed against **its** parameter rather than the row's.
    # A call `D("lit")` then reaches D's unguarded callees plus the callees under a guard that
    # literal admits, and nothing else — the same reading `guarded`/`free` gives a guard owner one
    # level up, which is what makes the model recursive. #226.
    d_free: dict[str, set[str | tuple[str, str]]] = collections.defaultdict(set)
    d_guarded: dict[str, dict[str, set[str | tuple[str, str]]]] = collections.defaultdict(dict)
    for owner, lo, hi in occurrences:
        if owner not in dispatchers:
            continue
        for k, guard, _ in _guard_walk(lines, lo, hi, _arg_test(dispatchers[owner]), closing):
            called = _without(_edges_on(lines[k], names, overloads, dispatchers), owner)
            if not called:
                continue
            if guard is None:
                d_free[owner] |= called
            else:
                d_guarded[owner].setdefault(guard, set()).update(called)
    # One pattern per guard owner, from that method's own parameter plus any field the argument is
    # stored in. Every other method reads `_outside_pattern`, which is the stored field alone —
    # another method's *parameter* name is another variable, and #212's ruling on the eleven places
    # this tree spells one is `NAME_SCOPE_RULINGS`.
    tests = {owner: _arg_test(params.get(owner, set()) | stored)
             for owner in _GUARD_OWNERS & names}
    every = _arg_test(set().union(*params.values(), stored) if (params or stored) else set())
    calls: dict[str, set[str | tuple[str, str]]] = {name: set() for name in names}
    guarded: dict[str, set[str | tuple[str, str]]] = collections.defaultdict(set)
    free: set[str | tuple[str, str]] = set()
    guard_at: dict[int, str] = {}

    for owner, lo, hi in occurrences:
        pattern = (tests.get(owner) if owner in _GUARD_OWNERS
                   else _outside_pattern(lines, lo, hi, stored, outside, every))
        for k, guard, _ in _guard_walk(lines, lo, hi, pattern, closing):
            called = _without(_edges_on(lines[k], names, overloads, dispatchers), owner)
            calls[owner] |= called
            if called and owner in _GUARD_OWNERS:
                (guarded[guard] if guard is not None else free).__ior__(called)
            if guard is not None:
                # One writer per line, and since #225 by construction rather than by measurement:
                # `_walk_spans` yields one span per signature and `_method_spans` resumes after the
                # brace that closes each, so no two spans overlap at all. It was a measured fact
                # about the union before that — two guard owners' spans could overlap where a name's
                # overloads had a third method between them — and `tests/test_macro_fork.py` still
                # checks it over the whole tree, because a fact that became free is worth knowing
                # if it stops being.
                guard_at[k + 1] = guard

    # A guard owner's own edges are split, so the closure must not walk the guarded ones out of
    # it — the first draft seeded `close` with `run` and followed `calls["run"]`, which holds
    # every branch's helper, so the structural set swallowed the whole class and the `arg` basis
    # never fired once in 424 rows. A zero in a column that should not be zero is the only reason
    # that was visible; `--check` now pins it.
    #
    # The restriction is keyed on `_GUARD_OWNERS` and not on `entries`, which is the half of #164
    # that is not the seed: `ij.plugin.NewPlugin`'s `showDialog` stops being an entry point and
    # stays a guard owner, so the closure that reaches it *through* `run`'s
    # `equals:text+dialog` branch still cannot walk out of it into some other branch's helper.
    # Keying on `entries` would have swapped one widening for another.
    # A node reached through a literal is expanded by that literal and not by the callee's whole
    # body: #226's recursive guard. A node reached any other way is expanded as it always was, and
    # a call passing a variable therefore keeps every edge — narrowing on an argument nobody can
    # read is the direction that hides a fork, so the rule fires only where the literal is spelled.
    def edges(node: str | tuple[str, str]) -> set[str | tuple[str, str]]:
        if isinstance(node, tuple):
            name, literal = node
            out = set(d_free.get(name, ()))
            for guard, callees in d_guarded.get(name, {}).items():
                if _admits(guard, literal):
                    out |= callees
            return out
        return free & calls[node] if node in _GUARD_OWNERS else calls[node]

    def close(seed: set[str | tuple[str, str]]) -> set[str]:
        seen, stack = set(seed), list(seed)
        while stack:
            for nxt in edges(stack.pop()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return {_node_name(n) for n in seen}

    return Reach({lit: close(items) for lit, items in guarded.items()},
                 close(entries & names), guard_at)


def arg_reach(
    lines: list[str], entries: frozenset[str] | None = None
) -> tuple[dict[str, set[str]], set[str]]:
    """`reach`'s **method-level** two thirds, which is what a caller asking about a method wants.

    Kept as its own name because that is the question `tools/mechanism_reach.py` and two other
    test modules ask, and because the pair is what #157 and #164 moved. A caller asking about a
    **site** wants `reach` and `_basis`: a method-level answer alone cannot tell a statement in a
    guarded branch from the branch it is in, which is #179.
    """
    found = reach(lines, entries)
    return found.per_arg, found.structural


def scan_sites(tree: pathlib.Path = TREE) -> dict[str, list[tuple[str, int, str]]]:
    """Every fork site in the tree, as `family -> [(class, line, method), ...]`.

    A `checkbox` site whose default argument is the literal `false` is dropped: the macro arm
    reads false too, so those two paths end on the same value and the row is not forked by it.
    That is the one place the scan reads an *argument* rather than a call, and it is worth it —
    16 of the 261 sites are literal `false`, and counting them would put rows in the fork
    bucket for a checkbox whose answer nobody can disagree about.
    """
    patterns = [(name, re.compile(pat)) for name, pat, _, _ in FAMILIES]
    found: dict[str, list[tuple[str, int, str]]] = {name: [] for name, _, _, _ in FAMILIES}
    for path in sorted(tree.rglob("*.java")):
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        klass = _class_name(path)
        for name, pat in patterns:
            if not pat.search(text):
                continue
            for i, line in enumerate(lines):
                for match in pat.finditer(line):
                    if name == "checkbox" and _checkbox_default(lines, i, match.end()) == "false":
                        continue
                    method, _ = _enclosing(lines, i)
                    found[name].append((klass, i + 1, method))
    return found


def _checkbox_default(lines: list[str], index: int, after: int) -> str:
    """The second argument of an `addCheckbox(` call, as source text.

    One continuation line is joined, because ij1 wraps long `addCheckbox` calls. Bracket
    depth is tracked rather than splitting on `,`, so `addCheckbox(l, (f & M)!=0)` is not cut
    inside its own parentheses.
    """
    rest = lines[index][after:]
    if rest.count("(") + 1 > rest.count(")") and index + 1 < len(lines):
        rest += " " + lines[index + 1].strip()
    depth, args, current = 1, [], ""
    for ch in rest:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
            if depth == 0:
                break
        if depth == 1 and ch == ",":
            args.append(current.strip())
            current = ""
            continue
        current += ch
    args.append(current.strip())
    return args[1] if len(args) > 1 else "?"


def scan_handoffs(tree: pathlib.Path = TREE) -> dict[str, set[str]]:
    """`class -> the ij1 classes it names in an IJ.runPlugIn/run/doCommand`.

    Only a fully-qualified `ij.…` target is kept, and only where that class exists in the
    tree: `IJ.run("Select None")` names a *label*, which needs the command table to resolve
    and is #142's hand-off resolution, not this tool's.
    """
    classes = {_class_name(p) for p in tree.rglob("*.java")}
    edges: dict[str, set[str]] = {}
    for path in sorted(tree.rglob("*.java")):
        text = path.read_text(encoding="utf-8", errors="replace")
        targets = {m.group("target") for m in _HANDOFF.finditer(text)} & classes
        if targets:
            edges[_class_name(path)] = targets - {_class_name(path)}
    return {k: v for k, v in edges.items() if v}


# ---------------------------------------------------------------- the per-row join


#: How a site's reachability from *this* row was decided. Printed per site, because the
#: difference between them is the whole difference between this table and the file-level bound
#: the ticket is complaining about — #141's lesson, applied to a reachability claim instead of
#: a count: a bound that is not a column is a bound nobody reads.
BASES = ("structural", "arg", "class-level", "via")


def _admits(guard: str, arg: str) -> bool:
    """Whether a guard from `reach` lets a row with argument `arg` through.

    Java semantics, per kind, and nothing looser: `equals` is equality,
    `equalsIgnoreCase` is case-folded equality, `startsWith` is a prefix and `contains` is a
    substring. The empty literal is `equals("")`, which is how ij1 spells *no argument*.

    A guard may hold several alternatives joined by `_ALTERNATIVE`, and then **any** of them
    admitting is enough — see `_guard_tests` for why that is the reading even where the line
    spells `&&`.

    A guard under `_NEGATION` is the terminal `else` of a dispatch chain and admits exactly the
    arguments the rest of it refuses (#225). It is the one guard in this file whose sense is
    **all**, not **any**, and it gets there by negating the any rather than by a second
    combinator: `not(a || b)` is `!a && !b`.
    """
    if guard.startswith(_NEGATION):
        return not _admits(guard[len(_NEGATION):], arg)
    return any(_admits_one(one, arg) for one in guard.split(_ALTERNATIVE))


def _admits_one(guard: str, arg: str) -> bool:
    """One `kind:literal` alternative of a guard."""
    kind, _, literal = guard.partition(":")
    if kind == "equals":
        return arg == literal
    if kind == "equalsIgnoreCase":
        return arg.lower() == literal.lower()
    if kind == "startsWith":
        return arg.startswith(literal)
    return literal in arg


def _method_basis(arg: str, method: str, per_arg: dict[str, set[str]],
                  structural: set[str]) -> str:
    """Which of `BASES` covers **the method** `method`, for a row whose argument is `arg`.

    Returns `""` when this row provably does **not** reach the method — it is guarded by some
    other command's argument. That is the case that makes the table per-arm: all 24
    `SimpleCommands` rows share a class, and the first draft attributed one branch's checkbox
    to every one of them.

    Half an answer for a **site**, which has a line as well as a method: see `_basis`.
    """
    if method in structural:
        return "structural"
    if any(method in names and _admits(guard, arg) for guard, names in per_arg.items()):
        return "arg"
    if any(method in names for names in per_arg.values()):
        return ""
    return "class-level"


def _basis(arg: str, method: str, line: int, r: Reach) -> str:
    """Which of `BASES` covers **a site** at `line` in `method`, for the row `arg` backs.

    Two constraints, and #179 is the second one. The method's own reach comes first, unchanged
    (`_method_basis`); then the guard active at the site's **line** narrows it. A site is
    therefore `structural` only where nothing gates its statement either — which is the sentence
    this file's own docstring used to have to disclaim.

    A guard can only ever take reach away here, never add it, and there are two ways it lands:

    * the row's argument fails the guard, so the row does not reach the *statement* even though it
      reaches the method — 35 attributions over 7 sites in 5 classes, `Rotate 90 Degrees Right`
      on `Transformer:22` the specimen the ticket was filed on.
    * the row's argument satisfies it, in which case the site is reached **because of the
      argument** and its basis is `arg` rather than `structural`. That reclassification is the
      half a partition of rows cannot see, which is what `BASIS_COUNTS` is for.

    A site under no guard in an entry method stays `structural`, and that is a claim rather than
    a default: `entry_methods` reads the framework's own **signature**, so the framework reaches
    the method with none of the row's logic in the way, and a statement in it that no test on the
    row's argument gates is reached by every row the class backs. `Filler:53` is the worked case —
    the last `else` of a five-branch chain, structural for all five of the class's rows while
    `:39`, `:41` and `:48` each belong to one.
    """
    basis = _method_basis(arg, method, per_arg=r.per_arg, structural=r.structural)
    guard = r.guard_at.get(line)
    if not basis or guard is None:
        return basis
    if not _admits(guard, arg):
        return ""
    return "arg" if basis == "structural" else basis


class OutsideTest(typing.NamedTuple):
    """One line outside a guard owner holding at least one dispatch test, and what it is."""

    klass: str
    method: str
    #: The line, 1-based.
    at: int
    #: `kind:literal` per match on the line, in source order.
    tests: tuple[str, ...]
    #: Whether the statement walk reads them — true exactly for an unshadowed stored field.
    read: bool
    #: Why not, for a line the walk does not read. `""` when it does.
    why: str


#: What a line outside a guard owner is, when the walk does not read it. Two reasons and they are
#: different findings: a **name** is a variable this method declares or receives that is merely
#: spelled like some entry method's parameter, and a **shadow** is the class's own stored field
#: hidden by a local declaration of the same name. `NAME_SCOPE_RULINGS` rules the first per method;
#: `SHADOWED_FIELDS` is the population of the second.
#:
#: `_WHY_SHADOW` is the reason no line in this tree gives today: `SHADOWED_FIELDS` names five spans
#: of `ij.plugin.AVI_Reader` that would give it the moment ij1 wrote a test on `path` in one of
#: them, and a planted fixture in `tests/test_macro_fork.py` is what keeps the reading checked
#: until then. That is not the same as a defence nothing can exercise — `_shadows` itself decides
#: five real spans; what has never happened is one of them also holding a test.
_WHY_NAME = "a name spelled like an entry method's parameter, in another scope"
_WHY_SHADOW = "the stored field is shadowed by this method's own declaration"


def _outside_reading(
    lines: list[str], stored: set[str], every: re.Pattern
) -> typing.Iterator[tuple[int, str, re.Pattern | None, list, list]]:
    """`(index, method, the pattern the walk reads there, its matches, every match)` per line
    outside a guard owner that holds at least one class-wide dispatch test.

    The single reading behind `guard_shapes`' two outside keys and behind `outside_owner_tests`,
    for the reason `_guard_walk` is the single reading behind `reach` and `terminal_else_regions`:
    a census that re-derived the split would be a second reading of the same lines, and two
    readings of one thing is how the two disagree.

    A line inside no method span at all — a field initialiser, say — comes back with the method
    named `"?"` and no pattern, which is the honest answer: there is no branch there to guard.
    """
    covered: dict[int, tuple[str, int, int]] = {}
    for name, lo, hi in _walk_spans(lines):
        for k in range(lo, min(hi, len(lines))):
            covered.setdefault(k, (name, lo, hi))
    for k, line in enumerate(lines):
        found = list(every.finditer(line))
        if not found:
            continue
        name, lo, hi = covered.get(k, ("?", 0, 0))
        if name in _GUARD_OWNERS:
            continue
        pattern = _outside_pattern(lines, lo, hi, stored, "field", every) if lo else None
        yield k, name, pattern, (list(pattern.finditer(line)) if pattern else []), found


def outside_owner_tests(tree: pathlib.Path = TREE) -> list[OutsideTest]:
    """Every dispatch test outside a guard owner, over the row-backing classes, with its ruling.

    [#212](https://github.com/aseeber/PyFiji/issues/212)'s population, **derived rather than
    quoted** — and deriving it is what split it. #179 left one number, 23, and reported it as *the
    limit*: dispatch tests in methods where no guard is computed. It was two populations and the
    census could not tell them apart, because `guard_shapes` applies the **class-wide** pattern —
    the union of every entry method's parameter name with every stored field — to every line of
    the class, so a helper's own `String arg` parameter counted as a test on the row's argument.

    * **12 are the class's stored field**, all of them `ij.plugin.filter.ImageMath`'s
      `dialogItemChanged` (`:480-495`), which reads the field `setup` stored at `:45`. A field is
      one variable in every method of its class, so the walk reads them now and `read` is true.
    * **11 are a different variable that shares a name**, over seven methods in seven classes, and
      `NAME_SCOPE_RULINGS` rules each. The purest is `ij.plugin.Colors.getColors:271`, where `arg`
      is the loop variable of `for (String arg: moreColors)` inside a static varargs helper.

    Printed by `--outside` and summarised by `report()`, because a limit nobody reads is the same
    as no limit — and a limit that turns out to be two limits is worse, since the number covers
    for whichever half nobody looked at.
    """
    out: list[OutsideTest] = []
    for klass, lines in _row_backing(tree):
        params, stored = dispatch_names(lines)
        every = _arg_test(set().union(*params.values(), stored) if (params or stored) else set())
        if every is None:
            continue
        for k, name, _, read, found in _outside_reading(lines, stored, every):
            spell = tuple(f"{m.group('kind')}:{m.group('lit')}" for m in found)
            if read:
                out.append(OutsideTest(klass, name, k + 1, spell, True, ""))
                continue
            why = _WHY_SHADOW if any(_shadows_here(lines, k, f) for f in stored) else _WHY_NAME
            out.append(OutsideTest(klass, name, k + 1, spell, False, why))
    return out


def _shadows_here(lines: list[str], index: int, field: str) -> bool:
    """Whether the method occurrence containing `lines[index]` shadows `field`. See `_shadows`."""
    for _name, lo, hi in _walk_spans(lines):
        if lo <= index + 1 <= hi:
            return _shadows(lines, lo, hi, field)
    return False


def guard_shapes(tree: pathlib.Path = TREE) -> dict[str, int]:
    """What the guard reader read, and what it refused to read, over the row-backing classes.

    A census of **lines** rather than of sites, because every decision `_guard_tests` makes is
    made once for a shape and then applies to whatever site lands on it. Pinning the census is how
    a decision taken on a measured population gets re-taken when the population changes: `union
    for a disjunction` is exact because the tree's two `&&` lines parenthesise their pair, and
    that sentence expires the day a third one appears.

    `outside_field` and `outside_owner` are the two halves of what #179 left as one number and
    called *the limit*, split by [#212](https://github.com/aseeber/PyFiji/issues/212). It was 23;
    **12 of the 23 were the class's own stored field** and the walk reads those now
    (`outside_field`), and the other **11 are a variable that merely shares a name** with some
    entry method's parameter (`outside_owner`), because this census applies the class-wide pattern
    to every line and cannot see a scope. `outside_owner_tests()` names all 23 and
    `NAME_SCOPE_RULINGS` rules the residue method by method; `outside_owner` growing is a dispatch
    test the walk still cannot read, and it owes a ruling rather than a re-pin.

    `refused_negation` is [#225](https://github.com/aseeber/PyFiji/issues/225)'s, and it counts a
    *looseness* rather than a drop: a branch condition holding a dispatch test **and** something
    else is still a guard, and is refused only as a link a terminal `else` may negate
    (`_sole_test`). Every refusal leaves its literal admitted by that `else`, so this figure is
    the size of the widening the negation deliberately keeps.

    **Inside a guard owner** every figure here is taken with the **class-wide** pattern rather
    than the owner's own, which is what makes this a census of lines: a condition testing one entry
    method's parameter and another's would read as pure here and be refused by the walk. No line
    in this tree does that — `tests/test_macro_fork.py` measures the two readings against each
    other over all 272 guard lines and finds zero disagreements — and saying which reading a
    number is taken under is cheaper than discovering later that two numbers were never the same
    question. **Outside one** it cannot be, and #212 is why: the class-wide pattern is exactly what
    cannot tell a field from a parameter that shares its name, so those lines are counted with
    `_outside_reading`'s own pattern, which is the walk's.
    """
    counts: dict[str, int] = dict.fromkeys(
        ("tests", "guards", "dropped_negated", "dropped_assignment", "dropped_argument",
         "dropped_comment", "two_tests_and", "outside_field", "outside_owner",
         "refused_negation"), 0)
    for _klass, lines in _row_backing(tree):
        params, stored = dispatch_names(lines)
        owner_of: dict[int, str] = {}
        for owner, lo, hi in _walk_spans(lines):
            for k in range(lo, min(hi, len(lines))):
                owner_of.setdefault(k, owner)
        every = _arg_test(set().union(*params.values(), stored) if params or stored else set())
        if every is None:
            continue
        outside = {k: (pattern, read, found)
                   for k, _, pattern, read, found in _outside_reading(lines, stored, every)}
        for k, line in enumerate(lines):
            pattern = every
            found = list(every.finditer(line))
            if not found:
                continue
            if owner_of.get(k) not in _GUARD_OWNERS:
                mine, read, _ = outside[k]
                counts["outside_field"] += len(read)
                counts["outside_owner"] += len(found) - len(read)
                if not read:
                    continue
                # The walk reads these, so the census counts them like an owner's — with the
                # pattern the walk uses, which is the field alone. A line holding one test on the
                # field and one on a same-named local would charge the second to `outside_owner`
                # and the first to everything below, which is the only honest split available to a
                # per-line census. No line in this tree is that shape.
                pattern, found = mine, read
            if _LINE_COMMENT.match(line):
                counts["tests"] += len(found)
                counts["dropped_comment"] += len(found)
                continue
            counts["tests"] += len(found)
            live = _guard_tests(line, pattern)
            if not _is_condition(line, found[0].start()):
                # Not a condition at all, so no test on the line is one. An argument and an
                # assignment are told apart only to say which it was; the counts are what make the
                # two sentences in `_guard_tests` checkable rather than remembered.
                stem = _statement_stem(line, found[0].start())
                counts["dropped_assignment" if stem[-1] == "=" else "dropped_argument"] += len(found)
                continue
            counts["dropped_negated"] += len(found) - len(live)
            if live:
                counts["guards"] += 1
                if not _sole_test(line, pattern):
                    counts["refused_negation"] += 1
            if len(live) > 1 and "&&" in line:
                counts["two_tests_and"] += 1
    return counts


def structural_overlap(tree: pathlib.Path = TREE) -> tuple[int, int, int, dict[str, int]]:
    """`(attributions, sites, classes, families)` where **both** bases hold for one method.

    The residue of deciding reach per method rather than per statement: a site whose method is
    in the structural closure *and* in some argument's set. `_basis` tests `structural` first and
    that stays right — with a correct seed a method in both is genuinely called both ways, which
    `ij.plugin.Concatenator` is the worked case of: `run(String arg)` calls `showDialog()`
    unguarded at `:46`, and the `equals:` beside it comes from `macro = !arg.equals("")`, an
    assignment the guard pattern reads as a test. So structural is the true answer there and the
    per-arg entry is the spurious one.

    **This cannot be read off the committed asset, and that is the whole of why #164's defect was
    silent.** `structural` is decided per `(class, method)` and does not consult `arg`, so every
    row of a class agrees on it; a site is never structural for one row and `arg` for another.
    Measured: the overlap read off `macro-fork.tsv` alone is 0 attributions, before the fix and
    after it. It takes the tree, so it is printed by `report()` and pinned by `--check` only
    where the tree is present — the same split the site counts already have.

    It replaces a figure this file used to quote from #157 — *36 attributions over 7 sites in 5
    classes, four of them setup-dialog*. Four readings of that sentence were tried against the
    pre-fix table and none reproduces it (the nearest are 94/24/9 and 90/22/8, neither with a
    `setup-dialog` attribution in it), so it is a count measured against a table since re-taken
    twice — `docs/wayfinder/the-stale-count.md`'s own failure, in this file. A reading cannot go
    stale that way.
    """
    sites = scan_sites(tree)
    by_class: dict[str, list[tuple[str, int, str]]] = collections.defaultdict(list)
    for family, entries in sites.items():
        for klass, line, method in entries:
            by_class[klass].append((family, line, method))

    reaches = {}
    for klass in by_class:
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        reaches[klass] = (reach(path.read_text(encoding="utf-8", errors="replace").splitlines())
                          if path.exists() else _NO_REACH)

    attributions = 0
    keys: set[tuple[str, int]] = set()
    classes: set[str] = set()
    families: collections.Counter = collections.Counter()
    for row in _read_tsv(EFFECTS):
        found = reaches.get(row["klass"], _NO_REACH)
        for family, line, method in by_class.get(row["klass"], ()):
            if _basis(row["arg"], method, line, found) != "structural":
                continue
            if any(method in names for names in found.per_arg.values()):
                attributions += 1
                keys.add((row["klass"], line))
                classes.add(row["klass"])
                families[family] += 1
    return attributions, len(keys), len(classes), dict(families)


class ElseRegion(typing.NamedTuple):
    """One terminal `else` of an argument dispatch chain, and what the negation over it says."""

    klass: str
    method: str
    #: The line the `else` is on, 1-based.
    at: int
    #: The guard `_guard_walk` opened here, `_NEGATION` and all.
    negates: str
    #: The methods of this class the region calls, which is how it reaches a fork site indirectly.
    calls: tuple[str, ...]


def _row_backing(tree: pathlib.Path) -> list[tuple[str, list[str]]]:
    """The row-backing classes whose source is in `tree`, each with its lines. One reading of
    `command-effects.tsv`'s `klass` column, shared by the three censuses that walk it."""
    out = []
    for klass in sorted({r["klass"] for r in _read_tsv(EFFECTS) if r["klass"] != "-"}):
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        if path.exists():
            out.append((klass, path.read_text(encoding="utf-8", errors="replace").splitlines()))
    return out


def terminal_else_regions(tree: pathlib.Path = TREE) -> list[ElseRegion]:
    """Every terminal `else` the negation guard fires on, over the row-backing classes.

    The population [#225](https://github.com/aseeber/PyFiji/issues/225) was told to derive rather
    than list, so a re-fetched tree that grows one is a `--check` finding rather than a silent
    widening. It is read straight off `_guard_walk`, which is the walk itself — the alternative
    was a second reading of the same lines, and two readings of one thing is how the two disagree.

    **It is not the ticket's nine.** That figure came from a probe that modelled the terminal
    `else` as an **edge** in the call graph and counted the regions that call out; this counts the
    regions a **guard** is now live over, which is #179's mechanism and reaches a site directly as
    well as through a call. Four of these twelve call out, and the eight that do not are exactly
    what the edge reading could not see — `ij.plugin.filter.Filler.setup:52` among them, whose
    body is `return IJ.setupDialog(imp, …)` and no call at all.
    """
    out: list[ElseRegion] = []
    for klass, lines in _row_backing(tree):
        params, stored = dispatch_names(lines)
        names = {name for name, _, _ in _walk_spans(lines)}
        tests = {owner: _arg_test(params.get(owner, set()) | stored)
                 for owner in _GUARD_OWNERS & names}
        every = _arg_test(set().union(*params.values(), stored) if (params or stored) else set())
        for owner, lo, hi in _walk_spans(lines):
            # Every method, since #212, and read exactly as `reach` reads it: a census that
            # covered fewer methods than the walk would under-report the one guard here that
            # **removes** reach, which is the direction that hides a fork.
            pattern = (tests.get(owner) if owner in _GUARD_OWNERS
                       else _outside_pattern(lines, lo, hi, stored, "field", every))
            if pattern is None:
                continue
            current: int | None = None
            for k, guard, negation in _guard_walk(lines, lo, hi, pattern):
                if negation is not None:
                    out.append(ElseRegion(klass, owner, k + 1, negation, ()))
                    current = len(out) - 1
                elif current is not None and guard != out[current].negates:
                    current = None
                if current is None:
                    continue
                called = (_self_calls(lines[k]) & names) - {owner}
                if called:
                    out[current] = out[current]._replace(
                        calls=tuple(sorted(set(out[current].calls) | called)))
    return out


def span_union_price(tree: pathlib.Path = TREE) -> dict[str, int]:
    """What `_methods`' union of a name's overloads would cost the walk, if the walk still read it.

    The counterfactual [#225](https://github.com/aseeber/PyFiji/issues/225) removed, kept as a
    reading for the same reason #191's `CTOR_SEED_PRICE` is one: a road not taken is only as
    durable as the number it was measured on, and this is the road *back*. It grows when a
    re-fetched tree adds an overload with a method between its occurrences, which is the shape
    `ij.plugin.Compiler` is — `run(String arg)` at `:31` and a second top-level class's `run()`
    at `:318`, with everything between them swallowed.

    **`swallowings` is 544 and `methods` is 376, and the difference is the correction.**
    `_methods`' docstring said *"the unions swallow 544 whole methods of some other name"* from
    #190's probe, and 544 is the number of `(union span, method it swallows)` **pairs**: 376
    distinct methods, some of them inside two or three unions at once. `lines` is 11 814, counted
    inclusively, and that figure is reproduced exactly.
    """
    out = dict.fromkeys(("swallowings", "methods", "classes", "lines"), 0)
    classes: set[str] = set()
    for klass, lines in _row_backing(tree):
        occurrences = _method_spans(lines)
        union = _methods(lines)
        for name, _, lo, hi in occurrences:
            inside = sum(1 for other, (ulo, uhi) in union.items()
                         if other != name and ulo < lo and hi < uhi)
            out["swallowings"] += inside
            out["methods"] += bool(inside)
            if inside:
                classes.add(klass)
        for name, (ulo, uhi) in union.items():
            own: set[int] = set()
            for other, _, lo, hi in occurrences:
                if other == name:
                    own |= set(range(lo, hi + 1))
            out["lines"] += len(set(range(ulo, uhi + 1)) - own)
    out["classes"] = len(classes)
    return out


#: A class declaration naming a superclass, for the one question `no_entry_classes` asks of it:
#: *whose empty `run` is this class inheriting?* Only the file's own top-level class is wanted, so
#: the caller matches `name` against the file stem and an inner class never answers.
_CLASS_DECL = re.compile(r"^\s*(?:public\s+|final\s+|abstract\s+)*class\s+(?P<name>\w+)"
                         r"(?:\s*<[^>]*>)?\s+extends\s+(?P<super>[\w.]+)")


def _superclass(lines: list[str], simple: str) -> str:
    """The simple name of class `simple`'s declared superclass, or `""` where it declares none.

    Keyed on the file's **own** top-level class and not on the first `extends` in the file: an
    outer class that extends nothing would otherwise answer with an inner class's superclass. No
    class in this tree does that, and #191's mutation pass named the check as a survivor for
    exactly that reason — so it is a function with a planted case rather than a line in a loop.
    """
    for line in lines:
        m = _CLASS_DECL.match(line)
        if m and m.group("name") == simple:
            return m.group("super").rsplit(".", 1)[-1]
    return ""


def _empty_body(lines: list[str], lo: int, hi: int) -> bool:
    """Whether the method spanning `lo..hi` — 1-based, as `_method_spans` gives them — is `{}`.

    The first line of a span is the signature and the last is the closing brace, so the body is
    `lines[lo:hi - 1]`. Its own function because #191's mutation pass killed the off-by-one here
    and **survived `return True`**: the reading needed a case where the answer is `False`, and no
    superclass in this tree gives one, so the false case is planted.
    """
    return not any(line.strip() for line in lines[lo:hi - 1])


def no_entry_classes(effects: pathlib.Path = EFFECTS,
                     tree: pathlib.Path = TREE) -> dict[str, str]:
    """Row-backing class -> the superclass it inherits an entry method from, for the classes that
    declare none.

    The query is one line — a class for which `entry_methods()` is empty — and it is
    a **derived** reading rather than a list, which is the whole of what
    [#191](https://github.com/aseeber/PyFiji/issues/191) asked for here: a thirteenth such class
    arrives as a failing check instead of as a silent omission from a table.

    The framework instantiates the class and calls `run(String)`; where the class declares no
    entry method at all, that `run` is the superclass's and the class's unconditional path is its
    **constructor**. So the superclass is the other half of the answer and is returned with it —
    `empty_inherited_runs` is what then reads whether the inherited body is in fact empty, rather
    than this file asserting that it is.
    """
    out: dict[str, str] = {}
    for klass in sorted({r["klass"] for r in _read_tsv(effects) if r["klass"] != "-"}):
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            # unfired on this tree, and kept rather than deleted: `_NO_REACH`'s docstring models
            # a row-backing class whose source file is absent, and `build` and
            # `structural_overlap` both continue past one. A reading that raised where those two
            # continue would crash `--check` instead of reporting. #191's mutation pass named
            # this as a survivor and this comment is the reason, per
            # `docs/agents/testing-instruments.md`.
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if entry_methods(lines):
            continue
        out[klass] = _superclass(lines, path.stem)
    return out


def empty_inherited_runs(effects: pathlib.Path = EFFECTS,
                         tree: pathlib.Path = TREE) -> dict[str, tuple[int, bool]]:
    """Superclass simple name -> `(the line its `run(String)` opens on, whether the body is empty)`.

    One entry per superclass `no_entry_classes` names, `(0, False)` where the class declares no
    `run(String)` at all. **A reading, because the claim it replaces was an assertion**: #191's
    own body says *"`PlugInFrame.run(String arg)` is `{}`"*, and every one of the twelve rows'
    verdicts rests on that being true — which `docs/agents/measuring.md` says to make the output
    of something. It is true, at `PlugInFrame:27` and at `PlugInDialog:29`, and the reading is
    what will notice if a bumped tree gives either one a body.
    """
    out: dict[str, tuple[int, bool]] = {}
    for name in sorted(set(no_entry_classes(effects, tree).values())):
        found = (0, False)
        for path in sorted(tree.rglob(name + ".java")):
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for method, params, lo, hi in _method_spans(lines):
                if (method, _param_types(params)) != ("run", ("String",)):
                    continue
                found = (lo, _empty_body(lines, lo, hi))
        out[name] = found
    return out


def ctor_seed_price(effects: pathlib.Path = EFFECTS,
                    tree: pathlib.Path = TREE) -> dict[str, int]:
    """`{attributions, rows, classes}` on which the two seed **readings** disagree.

    A counterfactual until [#226](https://github.com/aseeber/PyFiji/issues/226), which is the
    ticket that reached zero and took the seed. It is deliberately **not** retired with it: what it
    compares is the framework-signature reading against the signature-plus-constructor reading, and
    that comparison is the same question whichever one ships. `reach`'s default is now the second,
    so this measures what the shipped reading adds — 0 — and it goes red on exactly the event the
    whole argument turns on, ij1 growing an edge from a constructor to a fork site.

    Retiring it because the road was taken is the failure mode `CONTEXT.md`'s hundred-and-
    forty-fifth caution names from the other side: a decision is only as durable as the number it
    was taken on, and that is as true after the decision as before. Reaching zero was the signal
    #191 said would make the seed takeable; growing again means a dispatcher this walk cannot see.

    Only the class's own sites are counted. A `via:` attribution comes from the hand-off join and
    not from any basis, so it cannot move; and a site whose basis is already `structural` cannot
    gain from a second seed, which is why the whole price falls on classes that have none.
    """
    sites = scan_sites(tree)
    by_class: dict[str, list[tuple[str, int, str]]] = collections.defaultdict(list)
    for family, entries in sites.items():
        for klass, line, method in entries:
            by_class[klass].append((family, line, method))

    now: dict[str, Reach] = {}
    seeded: dict[str, Reach] = {}
    for klass in by_class:
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            now[klass] = seeded[klass] = _NO_REACH
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        entries = entry_methods(lines)
        now[klass] = reach(lines, entries)
        seeded[klass] = reach(lines, entries | constructor_seed(lines))

    attributions = 0
    rows: set[str] = set()
    classes: set[str] = set()
    for row in _read_tsv(effects):
        klass, arg = row["klass"], row["arg"]
        for _family, line, method in by_class.get(klass, ()):
            if _basis(arg, method, line, now[klass]) == _basis(arg, method, line, seeded[klass]):
                continue
            attributions += 1
            rows.add(row["label"])
            classes.add(klass)
    return {"attributions": attributions, "rows": len(rows), "classes": len(classes)}


def pass_through_price(effects: pathlib.Path = EFFECTS,
                       tree: pathlib.Path = TREE) -> dict[str, int]:
    """`{attributions, rows, classes}` that would move if a helper's own parameter were read.

    The counterfactual [#212](https://github.com/aseeber/PyFiji/issues/212) declined, kept for the
    reason `CTOR_SEED_PRICE` and `SPAN_UNION` are: a road not taken is only as durable as the
    number it was measured on. The road is `OUTSIDE_READINGS`' `"name"` — read every method
    against the class-wide pattern, which is the reading `outside_owner`'s own census implied
    before #212 split it.

    **It is one attribution, and it is right**, which is what makes the decision a decision:
    `ij.plugin.MeasurementsWriter.run(String path)` calls `save(path)` unchanged from its only
    call site (`:13`), `save:38` tests `if (path.equals(""))`, and the class's one fork site —
    `new SaveDialog` at `:39` — is inside that branch. The class's one row has argument `""`, so
    the site goes `structural` to `arg`: the same claim on better evidence.

    **What it rests on is wrong twice over in the same tree**, and neither costs anything today
    only because the classes have no fork site:
    `ij.plugin.SimpleCommands.run:56` calls `showDirectory(arg.replace("showdir", ""))` and the
    callee reassigns the parameter at `:221`, so `arg.equals("image")` at `:224` is a test on a
    third value and would refuse all 24 of the class's rows; and
    `ij.plugin.Colors.getColors:271`'s `arg` is the loop variable of `for (String arg: moreColors)`
    in a static varargs helper, which is not the row's argument under any reading at all.

    So the price of the road is one correct reclassification against two false narrowings that are
    one committed fork site away from mattering, and a narrowing is the direction that hides a
    fork. Reaching zero does not make it takeable — that would only mean the one right answer had
    gone too. `NAME_SCOPE_RULINGS` is where the ruling per method lives.
    """
    sites = scan_sites(tree)
    by_class: dict[str, list[tuple[str, int, str]]] = collections.defaultdict(list)
    for family, entries in sites.items():
        for klass, line, method in entries:
            by_class[klass].append((family, line, method))

    now: dict[str, Reach] = {}
    wider: dict[str, Reach] = {}
    for klass in by_class:
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            now[klass] = wider[klass] = _NO_REACH
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        now[klass] = reach(lines)
        wider[klass] = reach(lines, outside="name")

    attributions = 0
    rows: set[str] = set()
    classes: set[str] = set()
    for row in _read_tsv(effects):
        klass, arg = row["klass"], row["arg"]
        for _family, line, method in by_class.get(klass, ()):
            if _basis(arg, method, line, now[klass]) == _basis(arg, method, line, wider[klass]):
                continue
            attributions += 1
            rows.add(row["label"])
            classes.add(klass)
    return {"attributions": attributions, "rows": len(rows), "classes": len(classes)}


class LiteralEdge(typing.NamedTuple):
    """One self-call carrying a string literal into a method that dispatches on it."""

    klass: str
    #: The method the call is written in.
    caller: str
    #: The line, 1-based.
    at: int
    #: The dispatcher being called.
    callee: str
    #: The literal it is handed.
    literal: str
    #: Whether the callee is also a `_GUARD_OWNERS` name, which decides the rule's **direction**.
    owner: bool


def dispatch_literals(tree: pathlib.Path = TREE) -> list[LiteralEdge]:
    """Every literal handed into a second dispatcher, over the row-backing classes.

    [#226](https://github.com/aseeber/PyFiji/issues/226)'s population, derived rather than listed
    so a re-fetched tree that grows one is a finding. **10 edges over 5 classes**, and the ticket's
    own figure reproduces member for member — which is worth saying, because #227 found a ticket
    whose total agreed and whose membership did not.

    **The 10 split 8 / 2 and the two halves run in opposite directions**, which is the fact a bare
    count hides:

    * **8 into a method that is not a guard owner** — `RoiManager.runCommand` five times,
      `Recorder.record` twice, `RoiManager.multiMeasure` once, `Compiler.open` once. There the walk
      followed *every* branch's helper, so gating **narrows**, and narrowing is the direction that
      hides a fork. It is taken anyway because the literal is spelled: `_admits` is asked the same
      question about `"show all"` that it is asked about a row's `arg`, and a literal is not
      inferred.
    * **2 into `run` itself** — `Commands.closeImage:144` calls `run("Close")` and
      `Selection.invert:677` calls `run("all")`. There `edges()` already restricted a guard owner
      to its **free** edges, so the branch the literal names was *missing*, and gating **widens**.
      Both are corrections toward the same reading and neither moves an attribution on this tree.

    A call passing anything but a literal is untouched, which is why this is a population and not a
    rule about `runCommand`: `RoiManager.runCommand:2341`'s `open(Opener.makeFullPath(name))` keeps
    every edge it had.
    """
    out: list[LiteralEdge] = []
    for klass, lines in _row_backing(tree):
        dispatchers = _dispatch_methods(lines)
        names = {name for name, _, _ in _walk_spans(lines)}
        overloads = _overloads(lines)
        for k, line in enumerate(lines):
            if _signature(line) or _LINE_COMMENT.match(line):
                continue
            for name, literals in _literal_calls(line).items():
                if name not in dispatchers or name not in names:
                    continue
                if _inherited_call(name, True, overloads):
                    continue
                caller, _ = _enclosing(lines, k)
                if caller == name:
                    continue
                for literal in sorted(literals):
                    out.append(LiteralEdge(klass, caller, k + 1, name, literal,
                                           name in _GUARD_OWNERS))
    return out


def name_collisions(tree: pathlib.Path = TREE) -> list[tuple[str, str, int, str]]:
    """`(class, method, line, name)` for every call `_inherited_call` refuses.

    [#226](https://github.com/aseeber/PyFiji/issues/226)'s second population, and the ticket asked
    for it measured **before** the rule was chosen. Measuring is what found it was two populations
    sharing an oracle: three edges over two classes, of which `ContrastAdjuster:1081` is a name
    inside a string literal rather than an inherited method, and is refused by `_self_calls` for
    its own reason now. What this counts is the real collision — **2 edges over 1 class**, both
    `ij.plugin.frame.RoiManager.showWindow`'s `add(String, Component)`, which is
    `java.awt.Container`'s and not this class's.

    Growing is the direction to read: this rule **removes** an edge, so a new entry is a self-call
    somebody has to confirm really is inherited before the narrowing is allowed to stand.
    """
    out: list[tuple[str, str, int, str]] = []
    for klass, lines in _row_backing(tree):
        names = {name for name, _, _ in _walk_spans(lines)}
        overloads = _overloads(lines)
        for k, line in enumerate(lines):
            if _signature(line) or _LINE_COMMENT.match(line):
                continue
            lits = _literal_calls(line)
            for name in sorted(_self_calls(line) & names):
                if _inherited_call(name, bool(lits.get(name)), overloads):
                    method, _ = _enclosing(lines, k)
                    out.append((klass, method, k + 1, name))
    return out


def in_string_calls(tree: pathlib.Path = TREE) -> list[tuple[str, str, int, str]]:
    """`(class, method, line, name)` for every method name spelled **inside a string literal**.

    [#226](https://github.com/aseeber/PyFiji/issues/226)'s largest population and smallest rule:
    **21 edges over 8** of the 155 row-backing classes, seven times the inherited-name collision
    it was found beside. `ij.plugin.BatchProcessor.itemStateChanged` writes seven of them and
    `ij.plugin.frame.ColorThresholder.generateMacro` eight, both assembling macro source as text —
    `Recorder.recordString("run(\\"HSB Stack\\");\\n")` read as an edge to this class's `run`.

    Derived by asking `_self_calls` the same question twice, once with the string spans masked and
    once without, so this census and the walk cannot disagree about what a call is.
    """
    out: list[tuple[str, str, int, str]] = []
    for klass, lines in _row_backing(tree):
        names = {name for name, _, _ in _walk_spans(lines)}
        for k, line in enumerate(lines):
            if _signature(line) or _LINE_COMMENT.match(line):
                continue
            quoted = _string_spans(line)
            if not quoted:
                continue
            hidden = {m.group("name") for m in _SELF_CALL.finditer(line)
                      if any(lo < m.start("name") < hi for lo, hi in quoted)}
            for name in sorted(hidden & names):
                method, _ = _enclosing(lines, k)
                out.append((klass, method, k + 1, name))
    return out


def braced_else_guards(tree: pathlib.Path = TREE) -> dict[str, int]:
    """`{lines, classes}` a guard covers under `"statement"` and did not under `"entered"`.

    What [#226](https://github.com/aseeber/PyFiji/issues/226)'s one-word fix to `_guard_walk`
    moved, priced the way `SPAN_UNION` and `PASS_THROUGH_PRICE` price a reading: by running both
    and diffing, so the number cannot be a sentence about the past. **71 lines over 11 of the 155
    row-backing classes**, and **zero attributions** — no site of this tree sits on one of the 71.

    That is the same shape as #212 and it is why the fix is worth taking while it moves nothing:
    a guard that vanishes on a branch body's second line reads as an unguarded line, so the region
    was **widening** and could not hide a fork. What it could do, and did, is stop the recursive
    guard from resolving: `RoiManager.runCommand`'s branches are braced, so without this every one
    of them read as free and `ctor_seed_price()` could not reach zero.

    `ij.plugin.filter.ImageMath` gains 17 and `ij.plugin.NewPlugin` 16, which are the two classes
    whose dispatch chains this tree braces most.
    """
    lines_gained = 0
    classes = 0
    for _, lines in _row_backing(tree):
        before = len(reach(lines, closing="entered").guard_at)
        after = len(reach(lines).guard_at)
        if after != before:
            classes += 1
            lines_gained += after - before
    return {"lines": lines_gained, "classes": classes}


def outside_owner_share(effects: pathlib.Path = EFFECTS,
                        tree: pathlib.Path = TREE) -> dict[str, int]:
    """`{sites, attributions}` whose enclosing method is **not** a guard owner.

    The size of the region the statement walk did not cover before
    [#212](https://github.com/aseeber/PyFiji/issues/212), and the reason a change that moves zero
    attributions is not decoration. A third of this table sits in a method where no guard was
    computed at all; nothing is mis-attributed there only because no one of those sites happens to
    be under a dispatch test, and one commit to ij1 is all that separates the two states.

    Read against `sum(SITE_COUNTS.values())` and against `BASIS_COUNTS` without `via` — a `via:`
    attribution comes from the hand-off join and has no basis, so it has no enclosing method here.
    """
    sites = scan_sites(tree)
    by_class: dict[str, list[tuple[str, int, str]]] = collections.defaultdict(list)
    n_sites = 0
    for family, entries in sites.items():
        for klass, line, method in entries:
            by_class[klass].append((family, line, method))
            n_sites += method not in _GUARD_OWNERS

    reaches: dict[str, Reach] = {}
    for klass in by_class:
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        reaches[klass] = (reach(path.read_text(encoding="utf-8", errors="replace").splitlines())
                          if path.exists() else _NO_REACH)

    attributions = 0
    for row in _read_tsv(effects):
        klass, arg = row["klass"], row["arg"]
        for _family, line, method in by_class.get(klass, ()):
            if method not in _GUARD_OWNERS and _basis(arg, method, line, reaches[klass]):
                attributions += 1
    return {"sites": n_sites, "attributions": attributions}


def shadowed_fields(tree: pathlib.Path = TREE) -> dict[str, int]:
    """`{spans, classes}` where a method declares its own copy of the field the argument is in.

    The population `_shadows` was decided on. Every one is `ij.plugin.AVI_Reader`: it stores the
    row's argument in a field called `path` and then takes a `String path` **parameter** in five
    other methods, so reading the field's pattern in those five would test a different variable
    and refuse rows from a site ij1 admits them to.

    A guard owner's own `setup(String arg, ImagePlus imp)` shadows the field it is about to
    assign — ten of the row-backing classes do — and is deliberately **not** counted: the walk
    reads a guard owner against its own parameter anyway, and there the two names hold the same
    value. What this counts is the case where the walk would otherwise have nothing but the field.
    """
    spans, classes = 0, set()
    for klass, lines in _row_backing(tree):
        _, stored = dispatch_names(lines)
        for name, lo, hi in _walk_spans(lines):
            if name in _GUARD_OWNERS:
                continue
            if any(_shadows(lines, lo, hi, field) for field in stored):
                spans += 1
                classes.add(klass)
    return {"spans": spans, "classes": len(classes)}


def build(
    effects: pathlib.Path = EFFECTS, tree: pathlib.Path = TREE
) -> list[dict[str, str]]:
    """The asset: one row per effect row, with the fork sites *that row's argument* reaches.

    Three joins, in order of how much they prove:

    1. The row's own class, with `arg_reach` deciding whether the site is `structural` (every
       row of the class reaches it) or gated by an argument that is or is not this row's.
    2. One hop of hand-off, marked `via:` and never better than `class-level`, because
       resolving it needs the arg-gate of the *edge* as well as of the site. #142 owns that.
    3. The reference's own observables, which witness two arms directly — see `_wrote`.

    One hop and not a closure: the depth is in the `sites` column, so a reader follows `via:`
    rather than trusting a number.
    """
    sites = scan_sites(tree)
    handoffs = scan_handoffs(tree)
    by_class: dict[str, list[tuple[str, str, int, str]]] = collections.defaultdict(list)
    for family, entries in sites.items():
        for klass, line, method in entries:
            by_class[klass].append((family, klass, line, method))

    reaches: dict[str, Reach] = {}
    for klass in by_class:
        path = TREE / (klass[len("ij."):].replace(".", "/") + ".java")
        reaches[klass] = (reach(path.read_text(encoding="utf-8", errors="replace").splitlines())
                          if path.exists() else _NO_REACH)

    rows = []
    for row in _read_tsv(effects):
        klass, arg = row["klass"], row["arg"]
        found = reaches.get(klass, _NO_REACH)
        reached = []
        for family, owner, line, method in by_class.get(klass, ()):
            basis = _basis(arg, method, line, found)
            if basis:
                reached.append((family, owner, line, method, basis))
        for target in sorted(handoffs.get(klass, ())):
            for family, owner, line, method in by_class.get(target, ()):
                reached.append((family, owner, line, method, "via"))
        wrote = _wrote(row)
        families = sorted({f for f, _, _, _, _ in reached})
        rows.append({
            "label": row["label"],
            "paths": row["paths"],
            "klass": klass,
            "arg": arg,
            "outcome": row["outcome"],
            "tier": row["tier"],
            "families": "+".join(families) or "-",
            "sites": _sites_column(reached),
            "reference_arm": _arm(families, "reference", wrote),
            "click_arm": _arm(families, "click", wrote),
            "stack1": _stack1(families, reached),
            "dlg": _dlg(row),
            "wrote": wrote,
            "verdict": verdict(row["outcome"], reached, wrote),
        })
    return rows


def _wrote(row: dict[str, str]) -> str:
    """Whether the reference's observable names the harness's own `o.tif`.

    A **measured** witness of the `path=` arm, and it is what catches the family a source scan
    misses: `Save As ▸ Tiff...` is `ij.plugin.filter.Writer`, which constructs no `SaveDialog`
    itself — `FileSaver` does, one ordinary Java call away — so the scan reports no site and
    the observable reports the file. `SaveDialog.isMacro()` takes the `path=` key
    (`SaveDialog.java:63`), so a row that wrote there took an arm a click cannot: a click gets
    a save dialog and a filename of its own. Cheaper than widening the scan to every call
    between two ij1 classes, and stronger, because it is a reading of what happened.
    """
    return "o.tif" if "o.tif" in row["obs_a"] or "o.tif" in row["obs_b"] else "-"


def _sites_column(reached: list[tuple[str, str, int, str, str]]) -> str:
    """`basis:family@Class.method:line` per site, `|`-joined.

    One function so `--rows | grep 'structural:setup-dialog@'` and the asset agree on the
    spelling; a key spelled one way in a summary and another beside the rows is what #141's
    group key was made single-valued to prevent.
    """
    if not reached:
        return "-"
    parts = []
    for family, klass, line, method, basis in sorted(reached):
        short = klass.rsplit(".", 1)[-1]
        parts.append(f"{basis}:{family}@{short}.{method}:{line}")
    return "|".join(parts)


def _arm(families: list[str], side: str, wrote: str) -> str:
    """What each side of the fork did, as a `;`-joined sentence per family.

    Terse on purpose: the citation lives in `FAMILIES` and the module docstring, once, and a
    column that restated it would be a second place for it to go stale. The `o.tif` witness
    adds its own term, because a row can take the `path=` arm with no site in its own class.
    """
    said = []
    for family in families:
        if family in COINCIDE:
            said.append(f"{family}=same")
        elif family in UNRULED:
            said.append(f"{family}=unread")
        elif side == "reference":
            said.append(f"{family}={_REFERENCE_ARM[family]}")
        else:
            said.append(f"{family}={_CLICK_ARM[family]}")
    if wrote != "-":
        said.append("path=wrote <tmp>/o.tif" if side == "reference" else "path=a chosen file")
    return ";".join(said) or "-"


#: The two sides, per differing family, in the fewest words that stay unambiguous.
_REFERENCE_ARM = {
    "setup-dialog": "one plane",
    "checkbox": "all unticked",
    "checkbox-group": "all unticked",
    "save-dialog": "wrote path=",
    "open-dialog": "cancelled",
    "directory-chooser": "cancelled",
    "yes-no-cancel": "cancelled",
}
_CLICK_ARM = {
    "setup-dialog": "whole stack, or one plane",
    "checkbox": "the shipped defaults",
    "checkbox-group": "the shipped defaults",
    "save-dialog": "a save dialog",
    "open-dialog": "a chosen file",
    "directory-chooser": "a chosen folder",
    "yes-no-cancel": "yes, no or cancel",
}


def _stack1(families: list[str], reached: list[tuple[str, str, int, str, str]]) -> str:
    """Whether the free `stackSize==1` control removes this row's fork.

    It removes exactly one family's. `IJ.setupDialog`'s whole block is under `if (stackSize>1)`
    (`IJ.java:1256`), so below two slices a click and a macro cannot differ — at the cost of
    measuring nothing about stacks, which is why it is a control and not the answer. The
    control is only worth naming where the `setup-dialog` site is *decided*: behind a `via:` or
    a `class-level` basis the row may not reach `setupDialog` at all, and promising a control
    for a fork nobody has confirmed is the shape of claim this ticket exists to stop.
    """
    decided = {f for f, _, _, _, b in reached if b in ("structural", "arg")}
    if "setup-dialog" not in decided:
        return "n/a"
    others = sorted(f for f in decided if f in DIFFER and f != "setup-dialog")
    return "removes the fork" if not others else "leaves " + "+".join(others)


def _dlg(row: dict[str, str]) -> str:
    """The dismisser's own witness for this row, from the effect reference's observables.

    A measured column, not a derived one: it is what makes the absence of a "Process Stack?"
    dialog across the 90 into evidence rather than silence. See the module docstring.
    """
    seen = re.findall(r"dlg=([^;]+)", row["obs_a"]) + re.findall(r"dlg=([^;]+)", row["obs_b"])
    return seen[0].strip() if seen else "-"


def verdict(
    outcome: str, reached: list[tuple[str, str, int, str, str]], wrote: str
) -> str:
    """Which of `VERDICTS` this row is in. The order of the tests is the ruling.

    Outcome first, because a row that never reached its own body is not evidence about any arm
    and folding it in would inflate whichever bucket it landed in.

    Then the **basis** gate, which is the point of the whole table: `one arm of two` is claimed
    only where a differing family was reached on a `structural` or `arg` basis, or where an
    observable witnesses the arm. A `class-level` or `via:` site is a lead and lands in
    `needs a reading` — it is the file-level bound the ticket calls out, and putting it in its
    own bucket is the difference between a measurement and the bound wearing a measurement's
    clothes.
    """
    if outcome in NOT_MEASURED:
        return "not measured"
    if outcome == "THREW":
        return "refused"
    decided = {f for f, _, _, _, b in reached if b in ("structural", "arg")}
    if any(f in DIFFER for f in decided) or wrote != "-":
        return "one arm of two"
    if reached:
        return "needs a reading" if not decided or any(
            f in UNRULED for f in decided) else "arms coincide"
    return "no fork site"


# ---------------------------------------------------------------- asset I/O


def _read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8").lstrip("﻿")
    return list(csv.DictReader(text.splitlines(), delimiter="\t"))


def load(path: pathlib.Path = ASSET) -> list[dict[str, str]]:
    """The committed asset. No source tree needed."""
    return _read_tsv(path)


def load_arms(path: pathlib.Path = ARMS) -> dict[str, dict[str, str]]:
    """`tools/macro_fork_arms.js`'s measured arms, keyed on case name.

    The trailing `#` row is the environment line — `ijPrefs` before and after, the thread name,
    and `Macro.getOptions`' trailing space — and it is dropped from the mapping and checked
    separately, because it is a statement about the *instrument* and not about an arm.
    """
    return {r["case"]: r for r in _read_tsv(path) if not r["case"].startswith("#")}


def render(rows: list[dict[str, str]]) -> str:
    out = ["\t".join(COLUMNS)]
    for row in rows:
        out.append("\t".join(row[c] for c in COLUMNS))
    return "\n".join(out) + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- panes


def report(rows: list[dict[str, str]], sites: dict | None = None) -> str:
    out = [f"macro-fork: {len(rows)} rows of docs/wayfinder/command-effects.tsv", ""]
    counts = collections.Counter(r["verdict"] for r in rows)
    out.append("verdict".ljust(20) + "rows")
    for v in VERDICTS:
        out.append(f"{v:20s}{counts[v]:4d}")
    out.append(f"{'':20s}{'----':>4}")
    out.append(f"{'':20s}{sum(counts.values()):4d}")

    out.append("\nfamilies reached, by row (a row can be in several)")
    fam = collections.Counter()
    for row in rows:
        if row["families"] != "-":
            for f in row["families"].split("+"):
                fam[f] += 1
    for name, _, arms, _ in FAMILIES:
        out.append(f"  {name:20s} {fam[name]:4d} rows   arms {arms}")

    out.append("\nreachability basis, by site (the bound this table refuses to hide)")
    basis = collections.Counter()
    for row in rows:
        if row["sites"] != "-":
            for part in row["sites"].split("|"):
                basis[part.split(":", 1)[0]] += 1
    for name in BASES:
        pin = BASIS_COUNTS.get(name)
        flag = "" if basis[name] == pin else f"  <-- pinned {pin}"
        out.append(f"  {name:14s} {basis[name]:5d} sites{flag}")
    out.append("  `structural` is decided per STATEMENT since #179: a site in a gated branch of a")
    out.append("  method the framework does call belongs to that branch's rows, not to the class.")
    out.append("  What is left is a method reached both ways, and eleven dispatch tests on a")
    out.append("  variable that is not the row's argument. Neither can be read off the asset, so")
    out.append("  both are printed here from the tree or nowhere.")
    if sites is not None:
        attributions, keys, klasses, fams = structural_overlap()
        pin = (OVERLAP["attributions"], OVERLAP["sites"], OVERLAP["classes"])
        flag = "" if (attributions, keys, klasses) == pin else f"  <-- pinned {pin}"
        out.append(f"  reached both ways: {attributions} attributions over {keys} sites in "
                   f"{klasses} classes{flag}")
        out.append(f"               {fams}")
        shapes = guard_shapes()
        bad = {k: v for k, v in shapes.items() if GUARD_SHAPES.get(k) != v}
        out.append("  the guard reader, by line: " + ", ".join(
            f"{k}={v}" for k, v in shapes.items())
            + (f"  <-- pinned {GUARD_SHAPES}" if bad else ""))
        out.append(f"  THE LIMIT, AND IT WAS TWO: {shapes['outside_field']} dispatch tests outside "
                   f"a guard owner are the class's")
        out.append("  own stored field and the statement walk reads them since #212; "
                   f"{shapes['outside_owner']} are a variable")
        out.append("  that merely shares a name with an entry method's parameter, and stay out. "
                   "`--outside`")
        out.append("  names all of them with the ruling on each.")
        share = outside_owner_share()
        flag = "" if share == OUTSIDE_SHARE else f"  <-- pinned {OUTSIDE_SHARE}"
        out.append(f"  and the region that widening covers is not small: {share['sites']} of "
                   f"{sum(SITE_COUNTS.values())} sites and")
        out.append(f"  {share['attributions']} of "
                   f"{sum(v for k, v in BASIS_COUNTS.items() if k != 'via')} attributions are in "
                   f"a method that is not a guard owner{flag}")
        price = pass_through_price()
        flag = "" if price == PASS_THROUGH_PRICE else f"  <-- pinned {PASS_THROUGH_PRICE}"
        out.append(f"  reading those {shapes['outside_owner']} anyway would move "
                   f"{price['attributions']} attribution(s) over {price['rows']} row(s) in "
                   f"{price['classes']} class(es){flag},")
        out.append("  and it would be right once and wrong twice — see `pass_through_price`.")
        shadow = shadowed_fields()
        flag = "" if shadow == SHADOWED_FIELDS else f"  <-- pinned {SHADOWED_FIELDS}"
        out.append(f"  the field the walk must NOT read: {shadow['spans']} non-owner spans in "
                   f"{shadow['classes']} class declare their own{flag}")
        regions = terminal_else_regions()
        got = (len(regions), sum(1 for r in regions if r.calls), len({r.klass for r in regions}))
        pin = (TERMINAL_ELSE["regions"], TERMINAL_ELSE["calling_out"], TERMINAL_ELSE["classes"])
        flag = "" if got == pin else f"  <-- pinned {pin}"
        out.append(f"  the terminal `else` of a chain, guarded by the negation since #225: "
                   f"{got[0]} regions,")
        out.append(f"               {got[1]} calling out, over {got[2]} classes{flag}. "
                   f"`--else` names them.")
        out.append("  THE ONE THAT TAKES REACH AWAY: every other reading in this file widens when")
        out.append("  it is wrong. A negation narrows, so a wrong one hides a fork rather than")
        out.append(f"  inventing one, and {shapes['refused_negation']} guards are refused as links "
                   f"to keep it wide.")
        price = span_union_price()
        flag = "" if price == SPAN_UNION else f"  <-- pinned {SPAN_UNION}"
        out.append(f"  the collapse this walk stopped reading (#225): {price['swallowings']} "
                   f"swallowings of {price['methods']} methods")
        out.append(f"               in {price['classes']} classes, {price['lines']} lines of "
                   f"excess span{flag}")

    setup = [r for r in rows if "setup-dialog" in r["families"].split("+")]
    tiers = collections.Counter(r["tier"] or "(not measured)" for r in setup)
    outs = collections.Counter(r["outcome"] for r in setup)
    owners = {r["klass"] for r in setup}
    bound = [r for r in rows if r["klass"] in owners and r not in setup]
    out.append("\nthe class-level bound against the per-arm answer")
    out.append(f"  rows on a class that holds an IJ.setupDialog site: {len(setup) + len(bound)}")
    out.append(f"  rows whose own argument reaches one:                {len(setup)}")
    out.append("  the difference, per row (all the bound holds):")
    for row in bound:
        out.append(f"    {row['label'][:26]:26s} arg={row['arg']:12s} "
                   f"{row['klass'].rsplit('.', 1)[-1]:18s} {row['tier'] or '(not measured)'}")

    out.append(f"\nsetup-dialog: {len(setup)} rows on {len(owners)} classes")
    out.append(f"  tiers    {dict(tiers)}")
    out.append(f"  outcomes {dict(outs)}")
    out.append(f"  rows whose stackSize==1 control removes the fork outright: "
               f"{sum(1 for r in setup if r['stack1'] == 'removes the fork')}")
    at_risk = [r for r in setup if r["tier"] == "invariant" and r["outcome"] == "OK"]
    out.append(f"\n  THE POPULATION AT RISK: {len(at_risk)} rows are invariant, ran, and recorded")
    out.append("  the `flags` arm. That is the whole of what the DOES_STACKS question can cost the")
    out.append("  invariant tier, and it is the number a scheduling decision needs.")
    for row in at_risk:
        out.append(f"    {row['label'][:26]:26s} {row['klass'].rsplit('.', 1)[-1]:20s} "
                   f"{row['stack1']}")
    out.append(f"\nthe path= arm, witnessed by the observable rather than by the scan: "
               f"{sum(1 for r in rows if r['wrote'] != '-')} rows")

    out.append("\nIJ.setupDialog's arms, measured (tools/macro_fork_arms.js, jjs, no Fiji)")
    out.append(f"  {'case':20s}{'options':30s}{'returned':>9s}  DOES_STACKS")
    for case, row in load_arms().items():
        mark = "  <- the reference's arm" if case == "stack-harness" else ""
        out.append(f"  {case:20s}{row['options'][:29]:30s}{row['returned']:>9s}  "
                   f"{row['does_stacks']:5s}{mark}")

    dlg = [r for r in rows if r["dlg"] != "-"]
    out.append(f"\nthe dismisser's witness: {len(dlg)} rows recorded a dialog")
    for row in dlg:
        out.append(f"  {row['label'][:30]:30s} {row['dlg'][:56]}")
    out.append("  none of them is a \"Process Stack?\" dialog, and `Open Next` is the control "
               "that makes that an\n  observation: a YesNoCancelDialog IS visible to this "
               "instrument when one appears.")

    if sites is not None:
        out.append("\nsite counts, this tree")
        for name, _, _, _ in FAMILIES:
            n = len(sites[name])
            pin = SITE_COUNTS[name]
            flag = "" if n == pin else f"  <-- pinned {pin}"
            out.append(f"  {name:20s} {n:4d}{flag}")
    return "\n".join(out)


def report_else(regions: list[ElseRegion]) -> str:
    """The terminal-`else` regions, one per line, with the negation spelled out.

    Printed rather than summarised because this is the one guard in the file that **removes**
    reach: `TERMINAL_ELSE` says how many there are and a count cannot be read against the java,
    while `not:equals:clear||equals:draw||equals:label||equals:outside` beside
    `Filler.setup:52` can. A ruling on a new region is a reading of five lines of ij1, and this
    is what makes those five lines findable.
    """
    out = [f"terminal `else` of an argument dispatch chain: {len(regions)} regions, "
           f"{sum(1 for r in regions if r.calls)} calling out, "
           f"over {len({r.klass for r in regions})} classes", ""]
    for r in sorted(regions):
        calls = f"  calls {' '.join(r.calls)}" if r.calls else ""
        out.append(f"  {r.klass}.{r.method}:{r.at}")
        out.append(f"      admits every argument but {r.negates[len(_NEGATION):]}{calls}")
    out.append("")
    out.append("A region admits an argument its chain never spent, which is why a link holding a")
    out.append("test AND something else is refused rather than negated (`_sole_test`): negating a")
    out.append("guard that admits too many refuses too many, and a refused row loses a site it")
    out.append("reaches. `ij.plugin.filter.Filler.setup:49` is the specimen.")
    return "\n".join(out)


def report_outside(tests: list[OutsideTest]) -> str:
    """Every dispatch test outside a guard owner, one per line, with its ruling.

    Printed rather than summarised for the reason `report_else` is: the number this replaces was
    **23** and it was two populations, and no count could have said so. A reader who can see
    `ij.plugin.Colors.getColors:271` beside `equals:None` can see in one line that `arg` there is a
    loop variable; a reader given 23 cannot.
    """
    read = [t for t in tests if t.read]
    residue = [t for t in tests if not t.read]
    out = [f"dispatch tests outside a guard owner: "
           f"{sum(len(t.tests) for t in read) + sum(len(t.tests) for t in residue)} tests on "
           f"{len(tests)} lines", ""]
    out.append("READ by the statement walk since #212 — the class's own stored field, which is "
               "one variable")
    out.append(f"in every method of the class: {sum(len(t.tests) for t in read)} tests on "
               f"{len(read)} lines")
    for t in sorted(read):
        out.append(f"  {t.klass}.{t.method}:{t.at}   {' '.join(t.tests)}")
    out.append("")
    out.append(f"NOT READ: {sum(len(t.tests) for t in residue)} tests on {len(residue)} lines, "
               f"over {len({(t.klass, t.method) for t in residue})} methods")
    for key in sorted({f"{t.klass}.{t.method}" for t in residue}):
        out.append(f"  {key}")
        for t in sorted(residue):
            if f"{t.klass}.{t.method}" == key:
                out.append(f"      :{t.at}  {' '.join(t.tests)}")
        ruling = NAME_SCOPE_RULINGS.get(key)
        out.append(f"      -> {ruling if ruling else 'UNRULED — read it against the java'}")
    out.append("")
    out.append("Reading these would be reading a helper's own parameter as the row's argument, "
               "which is")
    out.append("interprocedural and gets two of these wrong in this tree. `pass_through_price()` "
               "is what")
    out.append("it would move: one attribution, and a correct one, against two false narrowings "
               "that")
    out.append("cost nothing today only because their classes hold no fork site.")
    return "\n".join(out)


def report_sites(sites: dict[str, list[tuple[str, int, str]]]) -> str:
    out = []
    for name, _, arms, why in FAMILIES:
        entries = sites[name]
        out.append(f"=== {name}  ({len(entries)} sites, arms {arms})")
        out.append(f"    {why}")
        if name in UNRULED or len(entries) > 40:
            classes = collections.Counter(k for k, _, _ in entries)
            out.append(f"    {len(classes)} classes; the ten with the most sites:")
            for klass, n in classes.most_common(10):
                out.append(f"      {n:3d}  {klass}")
        else:
            for klass, line, method in entries:
                out.append(f"      {klass}.{method}:{line}")
        out.append("")
    return "\n".join(out)


#: [#155](https://github.com/aseeber/PyFiji/issues/155)'s measured answer for the rows it re-drove.
#: Read as a **file** rather than by importing the module that writes it, because that module imports
#: this one -- the same reason `fiji_locks.measured_need` reads `session-need.tsv` by hand.
REDRIVEN = ROOT / "docs" / "wayfinder" / "recorded-defaults.tsv"


def settled() -> dict[str, str]:
    """`label -> #155's verdict`, or `{}` when the re-drive has not been taken in this tree.

    **This does not touch the `verdict` column and must not.** That column is a *source* fact --
    what a committed cell is evidence *for* -- and `tools/recorded_defaults.py:scope()` derives its
    92-row population from it. Folding a measurement in would make the asset a hybrid of reading and
    measurement, and would make that scope query circular: the rows measured would change the rows
    to measure. So the measurement rides beside the verdict in `--rows`, where a ticket author
    reading the queue sees both, and `the-macro-fork.md` §9 says why the count does not move.
    """
    if not REDRIVEN.exists():
        return {}
    out = {}
    lines = REDRIVEN.read_text(encoding="utf-8").splitlines()
    if not lines:
        return {}
    head = lines[0].split("\t")
    for line in lines[1:]:
        cells = dict(zip(head, line.split("\t"), strict=False))
        label = cells.get("label")
        if label is None:
            continue
        # The verdict is `recorded_defaults`'s to compute, so what is carried here is the raw
        # `differs` reading plus whether the observable moved -- enough for a queue reader, and it
        # cannot drift out of step with a ruling this module does not own.
        out[label] = cells.get("differs", "?")
    return out


def report_rows(rows: list[dict[str, str]]) -> str:
    measured = settled()
    extra = ("redriven",) if measured else ()
    out = ["\t".join(tuple(COLUMNS) + extra)]
    for row in rows:
        cells = [row[c] for c in COLUMNS]
        if measured:
            cells.append(measured.get(row["label"], "-"))
        out.append("\t".join(cells))
    return "\n".join(out)


def check(argv_quiet: bool = False) -> int:
    """Shape and digest off the committed asset; re-derive and diff where the tree is here."""
    findings = []
    rows = load()
    effects = _read_tsv(EFFECTS)
    if len(rows) != len(effects):
        findings.append(f"asset has {len(rows)} rows, command-effects.tsv has {len(effects)}")
    if [r["label"] for r in rows] != [r["label"] for r in effects]:
        findings.append("asset labels are not command-effects.tsv's labels, in order")
    bad = [r["verdict"] for r in rows if r["verdict"] not in VERDICTS]
    if bad:
        findings.append(f"verdicts outside the partition: {sorted(set(bad))}")
    counts = collections.Counter(r["verdict"] for r in rows)
    if sum(counts[v] for v in VERDICTS) != len(rows):
        findings.append("the verdict buckets do not partition the rows")

    basis = collections.Counter(part.split(":", 1)[0]
                                for r in rows if r["sites"] != "-"
                                for part in r["sites"].split("|"))
    if dict(basis) != BASIS_COUNTS:
        findings.append(
            f"reachability basis counts are {dict(basis)}, BASIS_COUNTS pins {BASIS_COUNTS} — a "
            f"row can change basis without changing verdict, which is how #157's defect stayed "
            f"green; read what moved and say why")

    arms = load_arms()
    for case, (returned, does_stacks) in ARMS_EXPECTED.items():
        got = arms.get(case)
        if got is None:
            findings.append(f"macro-fork-arms.tsv has no case {case!r}; re-run "
                            f"tools/macro_fork_arms.js under jjs")
        elif (got["returned"], got["does_stacks"]) != (returned, does_stacks):
            findings.append(f"arm {case}: measured returned={got['returned']} "
                            f"does_stacks={got['does_stacks']}, expected {returned}/{does_stacks}")
    # Read as raw text, not through the DictReader: the env row is deliberately narrower than
    # the header (it is `key=value` pairs, not an arm), so `csv` pads it with `None` and joining
    # those raises. The row is the probe's own self-report and belongs to the instrument.
    env = [ln for ln in ARMS.read_text(encoding="utf-8").splitlines() if ln.startswith("#")]
    if not env or "disagreements=0" not in env[0]:
        findings.append("macro-fork-arms.tsv's env row does not say disagreements=0 — the probe "
                        "predicted each arm before running it and the predictions no longer hold")
    if env and "prefs_ijPrefs_before=0\tprefs_ijPrefs_after=0" not in env[0]:
        findings.append("macro-fork-arms.tsv's env row no longer reports ijPrefs empty on both "
                        "sides, so the arms were measured against some install's preferences")

    text = ASSET.read_text(encoding="utf-8")
    if digest(text) != DIGEST:
        findings.append(f"asset digest {digest(text)} != pinned {DIGEST}; "
                        f"re-run tools/macro_fork.py --write and commit both")

    if TREE.exists():
        sites = scan_sites()
        for name, _, _, _ in FAMILIES:
            if len(sites[name]) != SITE_COUNTS[name]:
                findings.append(
                    f"{name}: tree has {len(sites[name])} sites, SITE_COUNTS pins "
                    f"{SITE_COUNTS[name]} — read the new ones and rule on them")
        attributions, keys, klasses, _ = structural_overlap()
        got = {"attributions": attributions, "sites": keys, "classes": klasses}
        if got != OVERLAP:
            findings.append(
                f"methods reached both ways: {got}, OVERLAP pins {OVERLAP} — this is one of the "
                f"two bounds the asset cannot show, so it is checked here or nowhere; read what "
                f"moved. Growing means a gated site went back to being structural for the whole "
                f"class")
        no_entry = no_entry_classes()
        seen = {klass for entries in sites.values() for klass, _, _ in entries}
        got = {"classes": len(no_entry),
               "rows": sum(r["klass"] in no_entry for r in effects),
               "supers": len(set(no_entry.values())),
               "with_a_site": len(seen & set(no_entry))}
        if got != NO_ENTRY:
            findings.append(
                f"row-backing classes with no framework entry method: {got}, NO_ENTRY pins "
                f"{NO_ENTRY} — the framework's unconditional path for these is the constructor, "
                f"and #191 ruled it out of the structural seed on a measured price. A new one "
                f"needs that ruling read, not inherited")
        for name, (at, empty) in sorted(empty_inherited_runs().items()):
            if empty:
                continue
            where = f"at :{at}" if at else "nowhere in this tree"
            findings.append(
                f"{name}.run(String) is {where} and its body is not empty, so the classes that "
                f"inherit it do have an unconditional path through it and every verdict resting "
                f"on #191's reading is out of date")
        price = ctor_seed_price()
        if price != CTOR_SEED_PRICE:
            findings.append(
                f"the two seed readings now disagree on {price}, CTOR_SEED_PRICE pins "
                f"{CTOR_SEED_PRICE} — read what moved. #226 took the constructor seed on this "
                f"reaching zero, so growing means ij1 has an edge from a constructor to a fork "
                f"site that the recursive guard cannot resolve, and the seed is charging a row "
                f"for code a click does not run")
        literals = dispatch_literals()
        got = {"edges": len(literals), "classes": len({e.klass for e in literals}),
               "owner": sum(e.owner for e in literals)}
        if got != DISPATCH_LITERALS:
            findings.append(
                f"literals handed into a second dispatcher: {got}, DISPATCH_LITERALS pins "
                f"{DISPATCH_LITERALS} — the recursive guard fires on each of these, and its two "
                f"halves move reach in OPPOSITE directions, so read `owner` before the total. A "
                f"new non-owner edge narrows, which is the direction that hides a fork")
        collisions = name_collisions()
        got = {"edges": len(collisions), "classes": len({c[0] for c in collisions})}
        if got != NAME_COLLISIONS:
            findings.append(
                f"calls refused as not this class's: {got}, NAME_COLLISIONS pins "
                f"{NAME_COLLISIONS} — this rule REMOVES an edge, so a new entry has to be read "
                f"against the java and confirmed inherited before the narrowing stands: "
                f"{sorted(f'{k}.{m}:{n} {c}' for k, m, n, c in collisions)}")
        in_string = in_string_calls()
        got = {"edges": len(in_string), "classes": len({c[0] for c in in_string})}
        if got != IN_STRING_CALLS:
            findings.append(
                f"method names spelled inside a string literal: {got}, IN_STRING_CALLS pins "
                f"{IN_STRING_CALLS} — `_self_calls` refuses these, and the population is pinned "
                f"because it is the largest of #226's three and the one nobody was looking for. "
                f"Shrinking means ij1 stopped assembling macro source as text somewhere")
        braced = braced_else_guards()
        if braced != BRACED_ELSE_GUARDS:
            findings.append(
                f"lines a guard covers under `statement` and not under `entered`: {braced}, "
                f"BRACED_ELSE_GUARDS pins {BRACED_ELSE_GUARDS} — #226's one-word fix to "
                f"`_guard_walk`, priced by running both readings. It moved no attribution and it "
                f"is what lets the recursive guard resolve a braced dispatch chain at all")
        regions = terminal_else_regions()
        got = {"regions": len(regions), "calling_out": sum(1 for r in regions if r.calls),
               "classes": len({r.klass for r in regions})}
        if got != TERMINAL_ELSE:
            findings.append(
                f"terminal `else` regions of a dispatch chain: {got}, TERMINAL_ELSE pins "
                f"{TERMINAL_ELSE} — every one of these carries a guard that **removes** reach, so "
                f"a new one is the one shape in this file that can hide a fork. Read it against "
                f"the java before re-pinning: `python tools/macro_fork.py --else` names them")
        price = span_union_price()
        if price != SPAN_UNION:
            findings.append(
                f"the overload collapse would now cost {price}, SPAN_UNION pins {SPAN_UNION} — "
                f"this is the road #225 did not take, pinned so the reason cannot expire in "
                f"silence. Reaching zero means the tree no longer declares a method between two "
                f"overloads and the union would be free; growing means the walk avoids more")
        shapes = guard_shapes()
        if shapes != GUARD_SHAPES:
            findings.append(
                f"the guard reader's census is {shapes}, GUARD_SHAPES pins {GUARD_SHAPES} — every "
                f"reading in `_guard_tests` was decided on one of these populations, so read the "
                f"lines that moved before re-pinning. `two_tests_and` growing means a line may "
                f"want admits-ALL, which is the one direction that can hide a fork")
        outside = outside_owner_tests()
        residue = {f"{t.klass}.{t.method}" for t in outside if not t.read}
        for key in sorted(residue - set(NAME_SCOPE_RULINGS)):
            findings.append(
                f"{key} holds a dispatch test the statement walk does not read and "
                f"NAME_SCOPE_RULINGS has no ruling for it — read the java and say which variable "
                f"it is, the way #212 ruled the other {len(NAME_SCOPE_RULINGS)}. An unruled "
                f"residue entry is the half of `outside_owner` that used to be a bare count")
        for key in sorted(set(NAME_SCOPE_RULINGS) - residue):
            findings.append(
                f"NAME_SCOPE_RULINGS rules {key}, which is no longer in `outside_owner`'s "
                f"residue — either the walk reads it now or the line has moved, and a ruling "
                f"about a line nobody can find is what #212 replaced")
        price = pass_through_price()
        if price != PASS_THROUGH_PRICE:
            findings.append(
                f"reading a helper's own parameter as the row's argument would now move {price}, "
                f"PASS_THROUGH_PRICE pins {PASS_THROUGH_PRICE} — the road #212 declined, priced "
                f"so the reason cannot expire in silence. Reaching zero does NOT make it "
                f"takeable: the one attribution it moves is the correct one")
        share = outside_owner_share()
        if share != OUTSIDE_SHARE:
            findings.append(
                f"sites in a method that is not a guard owner: {share}, OUTSIDE_SHARE pins "
                f"{OUTSIDE_SHARE} — this is the size of the region #212's walk widened into, and "
                f"the reason a change that moved no attribution was worth taking. Growing means "
                f"more of the table rests on the statement walk reading the right variable there")
        shadow = shadowed_fields()
        if shadow != SHADOWED_FIELDS:
            findings.append(
                f"methods declaring their own copy of the stored field: {shadow}, "
                f"SHADOWED_FIELDS pins {SHADOWED_FIELDS} — `_shadows` keeps the statement walk "
                f"off those, and a new one is a method where a guard would otherwise have been "
                f"read off the wrong variable")
        fresh = render(build())
        if fresh != text:
            findings.append("re-deriving from build/ij1src does not reproduce the asset")
    else:
        # unfireable: a NOTE, and `hard` below excludes it from the exit code on purpose. It fires
        # only where TREE is absent, and every test that reaches check() skips exactly there.
        findings.append(f"NOTE no source tree at {TREE.relative_to(ROOT).as_posix()}; "
                        f"checked the digest and the shape only")

    hard = [f for f in findings if not f.startswith("NOTE")]
    if not argv_quiet:
        for f in findings:
            print(f)
        print(f"\n{len(hard)} finding(s)")
    return 1 if hard else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", action="store_true", help="the per-row table")
    ap.add_argument("--sites", action="store_true", help="the fork-site catalogue")
    ap.add_argument("--else", dest="terminal_else", action="store_true",
                    help="the terminal-`else` regions, with what each one negates")
    ap.add_argument("--outside", action="store_true",
                    help="the dispatch tests outside a guard owner, with the ruling on each")
    ap.add_argument("--check", action="store_true", help="shape, digest, and re-derive")
    ap.add_argument("--write", action="store_true", help="re-derive from build/ij1src")
    args = ap.parse_args(argv)

    if args.check:
        return check()
    if args.write:
        if not TREE.exists():
            print(f"no source tree at {TREE}; see docs/agents/measuring.md §2")
            return 1
        rows = build()
        text = render(rows)
        ASSET.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}: {len(rows)} rows")
        print(f"digest {digest(text)}")
        print(f"site counts {{{', '.join(f'{k!r}: {len(v)}' for k, v in scan_sites().items())}}}")
        return 0
    if args.sites:
        if not TREE.exists():
            print(f"no source tree at {TREE}; see docs/agents/measuring.md §2")
            return 1
        print(report_sites(scan_sites()))
        return 0
    if args.terminal_else:
        if not TREE.exists():
            print(f"no source tree at {TREE}; see docs/agents/measuring.md §2")
            return 1
        print(report_else(terminal_else_regions()))
        return 0
    if args.outside:
        if not TREE.exists():
            print(f"no source tree at {TREE}; see docs/agents/measuring.md §2")
            return 1
        print(report_outside(outside_owner_tests()))
        return 0
    if args.rows:
        print(report_rows(load()))
        return 0
    print(report(load(), scan_sites() if TREE.exists() else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
