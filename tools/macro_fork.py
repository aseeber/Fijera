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
used to carry is three sites — `structural_overlap()`, and every one of them is named in
`OVERLAP`'s own comment. What is *not* fixed is one level in: the guard walk runs inside the
methods where ij1 dispatches (`_GUARD_OWNERS`), and 23 dispatch tests sit outside them, where a
statement in a guarded branch still reads as reached by the whole method. `GUARD_SHAPES` counts
them and `report()` prints both, because a limit nobody reads is the same as no limit.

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
fork at all, so their invariant cells are unconditional. `SETUP_DIALOG_ROWS` is **76**.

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
"""
from __future__ import annotations

import argparse
import collections
import csv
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
DIGEST = "98f005f16f80df482cd406013de83be972f3c05a3197451a16ec2115a802b0ab"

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
BASIS_COUNTS = {"structural": 459, "arg": 103, "class-level": 28, "via": 125}

#: Where a site's method is reached both unconditionally and under a guard, pinned. See
#: `structural_overlap()`. It was **94 attributions over 24 sites in 9 classes** before #164 fixed
#: the structural seed, 24 over 12 in 5 before #179 read guards per statement, three sites before
#: #190 stopped reading a declaration as a call, and it is now **two** — small enough to name,
#: which is the point: every one is explained, and each remaining one is a *different* open
#: defect rather than this one's residue.
#:
#: * `ij.plugin.filter.Printer.print` is genuinely called both ways — unguarded from
#:   `run(ImageProcessor)` (`:31`), which is the framework's own signature, and again from
#:   `setup`'s `equals:setup` branch (`:65`). `structural` is the true answer and the per-arg
#:   entry is redundant rather than wrong.
#: * `ij.plugin.Compiler.open` is **the `else` of an argument dispatch chain**, and it is
#:   [#225](https://github.com/aseeber/PyFiji/issues/225) rather than
#:   [#190](https://github.com/aseeber/PyFiji/issues/190). `run(String arg)` tests `edit` and
#:   `options` and then falls to a bare `else` that calls `compileAndRun(arg)` (`:40`), which
#:   calls `open` (`:52`). No `arg.equals` gates either line, so both read as reached by every row
#:   — while the branch is in truth guarded by the *negation* of the two literals above it.
#:   `Compiler.showDialog`, which this comment used to name beside it, is gone: that one **was**
#:   #190, and `_self_calls` removed it.
#:
#: `Concatenator`'s entry, which this comment named before that, is gone too: its guard came from
#: `macro = !arg.equals("")`, a negated test on an assignment, and `_guard_tests` now reads
#: neither shape as a branch condition.
OVERLAP = {"attributions": 4, "sites": 2, "classes": 2}

#: What the guard reader read and what it refused, over the row-backing classes, pinned. See
#: `guard_shapes()`. Every decision `_guard_tests` documents is a decision about a shape, and this
#: is the population each was taken on — a `union for a disjunction` that is exact because two
#: lines parenthesise their pair expires the day a third line does not.
#:
#: `outside_owner` is #179's own residue and the one figure here that is not about a decision: 23
#: dispatch tests sit in methods that are not guard owners, where this walk computes no guard at
#: all, so a statement in one of their branches still reads as reached by the whole method.
GUARD_SHAPES = {"tests": 287, "guards": 265, "dropped_negated": 4, "dropped_assignment": 8,
                "dropped_argument": 1, "dropped_comment": 1, "two_tests_and": 2,
                "outside_owner": 23}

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
#: falls on one row, `ROI Manager...`, whose 14 `class-level` attributions would become
#: `structural` claims — `delete`, `open`, `saveOne`, `saveMultiple`, `multiMeasure`,
#: `multiCrop`, `removePositions` and `scale`, every one of them a button handler that a click on
#: the menu row does not run. The tool would read as *more* resolved (`class-level` 28 to 14) and
#: be less correct, which is the one direction this table exists to refuse.
#:
#: **The cause is one edge and it is measured**: `RoiManager.runCommand(String cmd)` is a second
#: dispatcher with `run(String arg)`'s exact shape, `setOverlay:2913` calls it with the literal
#: `"show all"`, and `_GUARD_OWNERS` does not hold it — so every branch's helper is a free edge.
#: Cutting `runCommand`'s edges alone takes the constructor's reach from 8 fork-site methods to
#: **0**; undoing the overload collapse alone takes it to 6, and the inherited-name collision at
#: `showWindow:132` (`add("Center", scrollPane)` is `Container.add`, not this class's `add`) takes
#: it to 8 — that is, moves nothing. So when this pin reaches zero the seed is takeable, and until
#: then it is not: [#226](https://github.com/aseeber/PyFiji/issues/226).
CTOR_SEED_PRICE = {"attributions": 14, "rows": 1, "classes": 1}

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


def _signature(line: str):
    """`_SIGNATURE` behind a cheap guard, so a 6000-line file is scanned once and quickly."""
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
    if pattern is None or _LINE_COMMENT.match(line):
        return ()
    matches = list(pattern.finditer(line))
    if not matches:
        return ()
    if not _is_condition(line, matches[0].start()):
        return ()
    return tuple(f"{m.group('kind')}:{m.group('lit')}" for m in matches
                 if not _negated(line[:m.start()]))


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
    """
    if _signature(line):
        return set()
    return {m.group("name") for m in _SELF_CALL.finditer(line)}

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
_GUARD_OWNERS = frozenset({"run", "setup", "showDialog"})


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
    return out


def _methods(lines: list[str]) -> dict[str, tuple[int, int]]:
    """`name -> (first line, last line)` for every method whose body opens on its own line.

    Overloads collapse onto one name, widening that name's body to the union — which again
    errs towards a larger reach. A method whose signature wraps across lines is missed and its
    sites then attribute to the enclosing name, so `_enclosing` and this agree by construction:
    both anchor on `_SIGNATURE`.

    **What the union costs is now measured rather than assumed**, because
    [#190](https://github.com/aseeber/PyFiji/issues/190) was asked to price not doing it before
    taking a cheaper fix. Over the 155 row-backing classes the unions swallow **544** whole methods
    of some other name in **28** classes and gain **11 814** lines over their own bodies — and a
    walk keyed on one span per *signature* instead lands on the identical table: `structural` 459,
    `arg` 103, the same two rows moved, and `guard_at` identical at 800, because a guard closes on
    brace depth before a union span leaves the method that set it. So the collapse is 59
    method-memberships of extra reach against 50 for the declaration edge alone, and **not one of
    the extra nine reaches a fork site**.

    It is load-bearing in two places, both of them asserted rather than argued: `entry_methods`
    relies on one matching overload making the whole name an entry point
    (`ij.plugin.filter.ScaleDialog` declares `setup(String, ImagePlus)` and a helper `setup()`),
    and `reach`'s one-writer-per-line note for `guard_at` is a fact about these unions overlapping.
    Undoing it is [#225](https://github.com/aseeber/PyFiji/issues/225), where it is half of a pair
    that cannot be measured one at a time.
    """
    spans: dict[str, tuple[int, int]] = {}
    for name, _, lo, hi in _method_spans(lines):
        was_lo, was_hi = spans.get(name, (lo, hi))
        spans[name] = (min(was_lo, lo), max(was_hi, hi))
    return spans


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

    One matching overload makes the name an entry point, because `_methods` collapses overloads
    onto one span. That is a widening — `ij.plugin.filter.ScaleDialog` declares both
    `setup(String, ImagePlus)` and a helper `setup()`, and the union span puts the helper's body
    inside the structural set — and widening is the direction that cannot hide a fork. The
    opposite case is measured and handled by construction: `ij.plugin.frame.ContrastAdjuster`
    declares `setup()` and `setup(ImagePlus)`, *neither* the framework's, so `setup` is not an
    entry point there at all.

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
    #: `line number -> the guard active on that line`, for lines inside a guard owner. A line
    #: absent from this map is gated by nothing, which is what makes a site in an entry method
    #: `structural` rather than merely un-analysed.
    guard_at: dict[int, str]


#: The answer for a class whose source file is not in the tree: no gate, no structural closure,
#: no guarded line. Every site on such a class then falls to `class-level`, which is the bound
#: this table publishes rather than hides.
_NO_REACH = Reach({}, set(), {})


def reach(
    lines: list[str], entries: frozenset[str] | None = None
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
    """
    spans = _methods(lines)
    names = set(spans)
    entries = entry_methods(lines) if entries is None else frozenset(entries)
    params, stored = dispatch_names(lines)
    # One pattern per guard owner, from that method's own parameter plus any field the argument is
    # stored in. Other methods get none: the loop below already discarded their guards, since
    # `guarded`/`free` are only written for an owner in `_GUARD_OWNERS`.
    tests = {owner: _arg_test(params.get(owner, set()) | stored)
             for owner in _GUARD_OWNERS & names}
    calls: dict[str, set[str]] = {name: set() for name in spans}
    guarded: dict[str, set[str]] = collections.defaultdict(set)
    free: set[str] = set()
    guard_at: dict[int, str] = {}

    for owner, (lo, hi) in spans.items():
        pattern = tests.get(owner)
        guard: str | None = None
        guard_depth = 0
        depth = 0
        for k in range(lo, min(hi, len(lines))):
            line = lines[k]
            test = _guard_tests(line, pattern)
            if test:
                guard = _ALTERNATIVE.join(test)
                guard_depth = depth
            called = (_self_calls(line) & names) - {owner}
            calls[owner] |= called
            if called and owner in _GUARD_OWNERS:
                (guarded[guard] if guard is not None else free).__ior__(called)
            if guard is not None and owner in _GUARD_OWNERS:
                # One writer per line in this tree: two guard owners' spans can overlap, because
                # `_methods` unions a name's overloads and a third method can sit between them, but
                # no line is then live under a guard in both. `tests/test_macro_fork.py` measures
                # that over the whole tree rather than this branching on it — a collision handler
                # no specimen exercises is decoration, and `docs/agents/measuring.md` says to
                # delete it.
                guard_at[k + 1] = guard
            after = depth + line.count("{") - line.count("}")
            if guard is not None and after <= guard_depth and not test:
                guard = None
            depth = after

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
    def edges(name: str) -> set[str]:
        return free & calls[name] if name in _GUARD_OWNERS else calls[name]

    def close(seed: set[str]) -> set[str]:
        seen, stack = set(seed), list(seed)
        while stack:
            for nxt in edges(stack.pop()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return seen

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
    """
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


def _basis(arg: str, method: str, line: int, r: "Reach") -> str:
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


def guard_shapes(tree: pathlib.Path = TREE) -> dict[str, int]:
    """What the guard reader read, and what it refused to read, over the row-backing classes.

    A census of **lines** rather than of sites, because every decision `_guard_tests` makes is
    made once for a shape and then applies to whatever site lands on it. Pinning the census is how
    a decision taken on a measured population gets re-taken when the population changes: `union
    for a disjunction` is exact because the tree's two `&&` lines parenthesise their pair, and
    that sentence expires the day a third one appears.

    `outside_owner` is this ticket's own residue and the reason it is counted here. The statement
    walk runs inside `_GUARD_OWNERS`, where ij1 dispatches; a test on the stored argument inside
    some *other* method — `ij.plugin.filter.ImageMath.dialogItemChanged:485` is the worked case,
    three literals on one line — gates statements this file still reads as reached by the whole
    method. Same shape as the defect #179 fixed, one level further in.
    """
    counts: dict[str, int] = dict.fromkeys(
        ("tests", "guards", "dropped_negated", "dropped_assignment", "dropped_argument",
         "dropped_comment", "two_tests_and", "outside_owner"), 0)
    classes = sorted({r["klass"] for r in _read_tsv(EFFECTS) if r["klass"] != "-"})
    for klass in classes:
        path = tree / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        params, stored = dispatch_names(lines)
        spans = _methods(lines)
        owner_of: dict[int, str] = {}
        for owner, (lo, hi) in spans.items():
            for k in range(lo, min(hi, len(lines))):
                owner_of.setdefault(k, owner)
        every = _arg_test(set().union(*params.values(), stored) if params or stored else set())
        if every is None:
            continue
        for k, line in enumerate(lines):
            found = list(every.finditer(line))
            if not found:
                continue
            if owner_of.get(k) not in _GUARD_OWNERS:
                counts["outside_owner"] += len(found)
                continue
            if _LINE_COMMENT.match(line):
                counts["tests"] += len(found)
                counts["dropped_comment"] += len(found)
                continue
            counts["tests"] += len(found)
            live = _guard_tests(line, every)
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
    """`{attributions, rows, classes}` that would move if the **constructor** were an entry point.

    A counterfactual, and it is here because #191 declined the change *on this number*. The seed
    itself is one line — `entry_methods(lines) | {the class's own simple name}` — and the
    constructor is genuinely the framework's unconditional call for the twelve classes
    `no_entry_classes` names, so what makes the change wrong is not the seed but the closure out
    of it. `CTOR_SEED_PRICE` records what that closure costs, `--check` holds it, and the day it
    reaches zero the seed is takeable without an argument.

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
        seeded[klass] = reach(lines, entries | (frozenset({path.stem}) & set(_methods(lines))))

    attributions = 0
    rows: set[str] = set()
    classes: set[str] = set()
    for row in _read_tsv(effects):
        klass, arg = row["klass"], row["arg"]
        for family, line, method in by_class.get(klass, ()):
            if _basis(arg, method, line, now[klass]) == _basis(arg, method, line, seeded[klass]):
                continue
            attributions += 1
            rows.add(row["label"])
            classes.add(klass)
    return {"attributions": attributions, "rows": len(rows), "classes": len(classes)}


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
    out.append("  What is left is a method reached both ways, and a guard walk that runs only")
    out.append("  where ij1 dispatches. Neither can be read off the asset, so both are printed")
    out.append("  here from the tree or nowhere.")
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
        out.append(f"  THE LIMIT: {shapes['outside_owner']} dispatch tests are in methods that "
                   f"are not guard owners,")
        out.append("  where no guard is computed at all — the same shape #179 fixed, one level in.")

    setup = [r for r in rows if "setup-dialog" in r["families"].split("+")]
    tiers = collections.Counter(r["tier"] or "(not measured)" for r in setup)
    outs = collections.Counter(r["outcome"] for r in setup)
    owners = {r["klass"] for r in setup}
    bound = [r for r in rows if r["klass"] in owners and r not in setup]
    out.append(f"\nthe class-level bound against the per-arm answer")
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
        cells = dict(zip(head, line.split("\t")))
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
                f"seeding the closure at the constructor would now move {price}, "
                f"CTOR_SEED_PRICE pins {CTOR_SEED_PRICE} — read what moved. Reaching zero is the "
                f"signal that the seed is takeable (#226); growing means another class has a "
                f"dispatcher this walk cannot see")
        shapes = guard_shapes()
        if shapes != GUARD_SHAPES:
            findings.append(
                f"the guard reader's census is {shapes}, GUARD_SHAPES pins {GUARD_SHAPES} — every "
                f"reading in `_guard_tests` was decided on one of these populations, so read the "
                f"lines that moved before re-pinning. `two_tests_and` growing means a line may "
                f"want admits-ALL, which is the one direction that can hide a fork")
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
    if args.rows:
        print(report_rows(load()))
        return 0
    print(report(load(), scan_sites() if TREE.exists() else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
