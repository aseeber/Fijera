"""Why each empty cell in `command-effects.tsv` is empty, per row, in a closed vocabulary.

[#148](https://github.com/aseeber/PyFiji/issues/148). **82 of the 424 rows of
`docs/wayfinder/command-effects.tsv` recorded no observable at all** — the 41-key snapshot
taken before the row and the one taken after it are identical, on **both** specimens, so the
cell reads `-`. ADR 0014:152-155 says an invariant row's evidence *is* the effect reference.
For these rows there is no cell to be evidence.

`CONTEXT.md`'s fifteenth caution is the reason that matters: **an empty cell is not evidence
of inertness, it is absence of evidence**, and the reference has already been caught by
exactly this shape — `Edit ▸ Options ▸ Reset...` recorded `-` while arming
`Prefs.resetPreferences()`.

    python tools/empty_cells.py           # the report: the counts per kind, and the tail
    python tools/empty_cells.py --rows    # the per-row table
    python tools/empty_cells.py --check   # presence, vocabulary, population, digest
    python tools/empty_cells.py --write   # re-derive the asset from the committed references

THE RULE, IN ONE SENTENCE
=========================
> **A row whose reference cell is empty closes on a per-row `kind` naming *why* it is empty,
> drawn from a closed vocabulary, because the discharge differs by kind — and the kind is
> authored from ij1's source, never derived from the cell.**

That last clause is not a caveat, it is the measured finding this table exists because of.
[#147](https://github.com/aseeber/PyFiji/issues/147) found five different causes for an empty
cell inside one class, and recorded that **`Fonts...` and `Rename...` have identical cells**:
telling them apart took reading `SimpleCommands:65-68` against `:109`. So no query over the
committed TSVs can produce the `kind` column, and `--check` says so out loud rather than
letting a green check read as a verified ruling.

#185's re-take filled `Fonts...`' cell, so that particular pair is no longer in the population --
and the claim is stronger without it. **78 rows share the cell `-` on both specimens and it
carries five different kinds**, so the ambiguity is the rule rather than an anecdote, and
`tests/test_empty_cells.py` now *derives* an ambiguous cell instead of naming two rows. A named
example is one edit from vanishing; the claim was never about those two rows.

WHAT `--check` ASSERTS, AND WHAT IT CANNOT
==========================================
It asserts **presence, vocabulary and population** — three things a query *can* settle:

* every row of the population carries a `kind`, and no authored ruling names a row outside it;
* every `kind` is one of `KINDS` and every `sub` one of that kind's own `SUBS`;
* the population is the query it claims to be — a 83rd empty cell, or a named row whose cell
  has *stopped* being empty, turns the check red instead of widening the table in silence.

**And a third of this table's evidence has one named defect behind it** — measured by
[#177](https://github.com/aseeber/PyFiji/issues/177), which found that the harness's dialog
dismisser parks its sweep thread in `Window.doDispose` at corpus row 340 and never sweeps again, so
every row after it was measured with nothing answering a modal box. `tools/settle_and_sweep.py`
owns the count and `--downstream` lists the rows; the number is not spelled here, because a figure
written in two files is a figure that drifts. Nothing there says a ruling below is wrong — the four
`GelAnalyzer` rows are the ones to watch, since all four are still labelled `sampling race` below
from before [#177](https://github.com/aseeber/PyFiji/issues/177) /
[#187](https://github.com/aseeber/PyFiji/issues/187) proved their modal `MessageDialog` IS showing
(`state=0/1/0`, `isShowing() == true`) and went unanswered solely because the dismisser thread died
at row 340 (`Measure...`'s `JFileChooser`) rather than because of a 120 ms sampling race — so a
re-take of the reference is owed those cells, and a ruling discharged by it is a ruling that was
about the instrument.

It cannot assert that a `kind` is **right**. Every run says so. The one cross-check that was
available — asserting the derivable kinds against `recorded-defaults.tsv`, so a row ruled
`run-order artefact` must appear in `recorded_defaults.CONTROL_MISSES` — was weighed for #148
and not taken, on the grounds that a partial mechanical check over the 26 rows
[#155](https://github.com/aseeber/PyFiji/issues/155) re-drove reads as coverage of all 81. The
rulings for those 26 cite the measurement in their `why` instead.

THE POPULATION IS A QUERY, IN THREE PARTS
==========================================
1. **The 82 rows of `command-effects.tsv` whose cell is empty on both specimens**, less the
   one `CONTROL` row (`<no command>`, which is the precondition measuring itself and not a
   menu row), so **81**. 65 are `OK`, 12 are `NO INSTRUMENT` and 4 are `NOT RUN`, and those
   three plus the control are the 82. (Said *"the 81 rows ... less the one CONTROL row"*,
   which computes 80 and contradicted line 3 of this docstring and the 65+12+4 on this one
   — #152, and it is the only residue of that ticket's fifth claim: the breakdown itself was
   already published by #148 and 77 and 79 are out of circulation.)
2. **Nothing from the ROI popup**, and that is a correction this file made before the tool it
   was about agreed with it. `command_survey --pane backlog` reported three `<roipopup>` rows
   under the tier `(no reference row)` — and all three *have* a reference row. `backlog_rows`
   joined the reference on **label**, and a popup row's label is not its command's label:
   `Add to Overlay` is `OverlayCommands("add")`, whose row is `Add Selection...`; `Add to ROI
   Manager` is `Selection("add")`, whose row is `Add to Manager`. `roi-popup.tsv`'s own
   `at_path` column is the join, and it resolves **all eight** popup items. Two of the three
   carry a *non-empty* cell, so they were never candidates here at all; the third,
   `ROI Properties... `, is `Selection("properties")` and its cell is one of the 81 already.

   **Fixed by [#165](https://github.com/aseeber/PyFiji/issues/165)** — `command_survey`
   joins both references on the path now and redirects the popup through `at_path`, so that
   tier is empty over the whole backlog. This paragraph's arithmetic is unchanged by it, which
   is the useful part: `unmeasured()` was already doing the right join, so the two tools
   agreed on the answer while one of them printed the wrong table. They are still two
   independent joins on purpose — the point of a witness is that it does not import the thing
   it witnesses.
3. **The other two `(no reference row)` rows are install-contributed and already delegated
   out** — `Memory & Threads...` and `Compile and Run...`, both on `sc.fiji.compat`, which
   [#151](https://github.com/aseeber/PyFiji/issues/151) rules out of scope by name.

So the *genuinely unmeasured* ij1 population is **empty**, and `check_every_row_is_measured`
is the assertion that keeps it that way — it joins on `(klass, arg)` through `at_path`, which
is the join the label-only version got wrong.

THE FREE CONTROL
================
The reference carries the observable twice: `after_*` is the post-state and `obs_*` is the
`pre>post` pair. They are written by different code and 14 rows spell the same non-empty
observable differently. **Both predicates select the same 82 rows**, which is a control on the
population costing nothing, and `--check` asserts it — because a population derived from one
of two columns is a population that can move when the other one does.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
INVENTORY = ROOT / "docs" / "wayfinder" / "command-inventory.tsv"
POPUP = ROOT / "docs" / "wayfinder" / "roi-popup.tsv"
ASSET = ROOT / "docs" / "wayfinder" / "empty-cells.tsv"

#: The one jar this project transcribes, as `command_survey.IJ1_JAR_PREFIX` spells it. A leaf
#: whose class lives anywhere else is the plugin arm's and not this map's work.
IJ1_JAR = "ij-"

#: Set by `--write`. Pinned here so a hand-edited asset fails the check.
DIGEST = "dcd9ffde1dd82cda978ad894de4e2ec06a66ccf34c0224b3be63c3e30dcff8fa"

#: The harness's own control row: the precondition measured against itself, so its empty cell
#: is the *instrument* working rather than a row doing nothing. Excluded by name.
CONTROL = "<no command>"

#: The closed vocabulary, in **precedence order** — the kind is the first one that fits.
#:
#: The order is the whole of the rule, because more than one can describe a row and only one
#: names the thing a build ticket has to act on. A row whose cell is not reproducible (2) has
#: no evidence to argue about, so that outranks every reading of what ij1 did; a row whose
#: *other* arm was measured (3) outranks an argument from source, because a measurement is
#: available; and (4) outranks (5) only when ij1 did **real work** the keys cannot see — if the
#: work was itself a no-op given the input, the kind is `identity arm` even though some
#: unwatched channel like the status bar was written. That last clause decides real rows.
KINDS: tuple[str, ...] = (
    "never measured",
    "run-order artefact",
    "the fork's other arm",
    "instrument gap",
    "identity arm",
    "true no-op",
)

#: The sub-cause vocabulary, per kind. A kind with no sub takes the empty string, and `--check`
#: holds every row to its own kind's set — which is what stops `sub` becoming free text.
SUBS: dict[str, tuple[str, ...]] = {
    "never measured": ("no reference row", "deliberately excluded"),
    "run-order artefact": ("a static the class keeps", "a singleton window already open",
                           "a preference key created by an earlier row",
                           # These two are the only subs here backed by a *second table* rather
                           # than by a reading, and both were found by #148's refutation pass
                           # inside `build/cef/` — the effect reference's own earlier runs, which
                           # nothing had diffed against the committed one. `Fonts...` reads
                           # `wins=Results>Results|Fonts` in `run2-prefsdrift.tsv` on pass **b**
                           # only, which is #163's mechanism verbatim; `About This Submenu...`
                           # reads `dlg=MessageDialog["About Plugins" Submenu]` in *both*
                           # `smoke2.tsv` and `smoke3.tsv` at 202/104 ms and 169/189 ms, where the
                           # committed cell is empty at 2155/1083 ms.
                           #
                           # **#177 measured both and they went opposite ways, which is what a
                           # second table can and cannot do.** `Fonts...` left this kind entirely:
                           # the pass-b reading is an artefact of the two-pass instrument #185
                           # retired, and the live cause is a 60 ms settle against a 179-298 ms
                           # window, so it is `instrument gap / sampling race`. `About This
                           # Submenu...` stayed, and its sub is now exactly right for a reason
                           # nobody had: the two smoke runs are 19-row subsets that never reach
                           # corpus row 340, where the dismisser's sweep thread parked itself for
                           # the rest of every 424-row launch. So a second table told the truth
                           # about the cell and nothing about the cause, twice.
                           "a first invocation differs from a later one",
                           "another run of the same instrument recorded a cell"),
    "the fork's other arm": ("Process Stack? answered No", "a checkbox read false",
                             "a dialog default accepted"),
    "instrument gap": ("sampling race", "unwatched subsystem", "unwatched channel",
                       "outside the JVM"),
    "identity arm": ("wrote back what was there", "the guarded write was skipped",
                     "inert on this data", "nothing of the kind to act on"),
    "true no-op": ("",),
}

#: `-` in the `kind` column: the row has an observable, so this rule does not reach it.
HAS_A_CELL = "-"

COLUMNS = (
    "label", "paths", "klass", "arg", "outcome", "tier",
    "kind", "sub", "citation", "discharge", "why",
)

# ---------------------------------------------------------------- the authored rulings
#: Per row: `(kind, sub, citation, discharge, why)`. **Authored from ij1's source**, one entry
#: per row of the population, and the only hand-written thing in this file. #148 read all of
#: them; each ruling was then put to an independent reader instructed to refute it, on two
#: lenses — *a watched key would have moved* and *the precedence is wrong* — and the ones that
#: survived are here with what the refutation pass changed noted in `why` where it changed
#: anything.
RULINGS: dict[str, tuple[str, str, str, str, str]] = {
    "Fonts...": (
        # MOVED BACK TO `instrument gap` BY #177, and the kind that was right about the OLD design
        # is what made it wrong about this one. #148's refutation pass moved this row here from
        # `instrument gap` because the cell it prescribed already existed in
        # `build/cef/run2-prefsdrift.tsv` -- on pass b only, which is a run-order reading. That
        # reading is real and it is an artefact of the single-JVM two-pass design #185 replaced:
        # the window pass a started is still up when pass b snapshots. One specimen per launch
        # drives the row once, so nothing about invocation order is left, and what remains is
        # measured: the command returns in 0-3 ms and its window arrives 179-298 ms later, against
        # a settle that was a flat 60 ms. `sampling race` is the sub for exactly that.
        "instrument gap",
        "sampling race",
        "SimpleCommands.java:64-69; NonBlockingGenericDialog.java:22-31",
        "#156. The snapshot must wait on work the row spawned — join the started thread, or settle "
        "until WindowManager's non-image window count stops changing — and then record "
        "wins=Results>Results|Fonts. The re-driven round must first null ij.plugin.Text's static gd "
        "(Text.java:13, :24), or the second pass measures the gd.toFront() arm... [THE FIRST HALF "
        "IS DONE AND THE SECOND HALF IS RETIRED (#177). The settle is now a condition rather than a "
        "constant — stable for 3 samples at 40 ms on the non-image window count, the showing-dialog "
        "count and the sighting count, bounded at 3 s (command_effects.js) — and it catches this "
        "window in 199-262 ms, three drives of three. Nulling Text.gd is unnecessary under #185's "
        "two launches: each drives the row once, so the static is null by construction. And the "
        "prescribed CELL is wrong: `wins` moved in 2 of 6 measured drives, both of them a second "
        "or third invocation in one JVM, because the dismisser destroys the window while ij1's "
        "registry can keep the title. The term that arrives 6 of 6 is "
        "dlg=NonBlockingGenericDialog[Fonts] — the same term its seven tool-window siblings "
        "already carry. docs/wayfinder/settle-and-sweep.tsv; the re-take is a ticket of its own.]",
        "SimpleCommands:68 starts a Thread and returns (the row cost 6 ms and 1 ms), and that thread "
        "is not named Run$_*, so Macro.getOptions() is null on it and Text.java:49's "
        "newNonBlockingDialog really puts a window up — after enumerating every system font family "
        "(Text.java:50). wins is the key that would have moved and it can (Interactive Interpreter... "
        "records wins=Results>Results|Interactive Interpreter), but the window only... [#148's "
        "refutation pass moved this from `instrument gap`: Lens B: kind 2 fits and precedes 4. The "
        "cell the ruling proposes to build ALREADY EXISTS, measured: build/cef/run2-prefsdrift.tsv "
        "records this row as obs_a='-' and obs_b='wins=Results>Results|Fonts' (2/1 ms) — the exact "
        "string the discharge asks for, and on...] [AND #177 MOVED IT BACK, BY MEASURING THE "
        "LATENCY: the row costs 0-3 ms and its window arrives 179-298 ms later, six drives of six, "
        "against a 60 ms settle. So the cell was a coin flip and the record shows the flips — 2 of "
        "the 6 full-walk readings of this reference caught the dialog and 4 recorded '-'. The pass-b "
        "reading above is a run-order artefact OF THE INSTRUMENT #185 retired, not of the row.]",
    ),   # SimpleCommands fonts
    "Cache Sample Images ": (
        "instrument gap",
        "outside the JVM",
        "URLOpener.java:28-29,152-183 (dir at :156, write at :169-175); PluginInstaller.java:169-186",
        "ANSWERED BY #176, AND THE FIFTH DOOR TURNED OUT TO BE GREPPABLE. The instrument asked "
        "for here is built and committed. `docs/wayfinder/samples-cache.tsv` carries the per-file "
        "name, length and digest of IJ.getDirectory(\"imagej\")+\"samples\" three times -- before "
        "the walk, straight after this row, and at the end -- beside getSampleImageNames()'s own "
        "list at :185-204; `docs/wayfinder/write-census.tsv` records this row making 36 writes "
        "into <samples> on the command thread, measured by a SecurityManager whose "
        "checkWrite(String) is handed the destination. THE CELL STAYS EMPTY ON PURPOSE and that "
        "is the correction to this discharge: the reading is a second table rather than a key, "
        "because a `samples` term would tier all 424 rows on the state of the install. "
        "Three things the discharge did not ask for. (1) THE ROW IS NOT ALONE: `AVI... ` writes "
        "51 times into java.io.tmpdir through javax.imageio, which no scan over ij1 can see, and "
        "`Measure...` reaches java.io.File.canWrite outside W through the DirectoryChooser its "
        "first line opens, without writing a byte. (2) A checkWrite COUNT IS A COUNT OF GATES: "
        "canWrite, createTempFile, setWritable and setReadOnly all go through it, so the "
        "recorder names its own caller out of getClassContext() and the split is `via`. (3) THE "
        "DOOR HAS A STATIC QUERY AFTER ALL -- a class holding a writer AND one of "
        "IJ.getDirectory's fourteen literal keys, 14 classes over 352 files, 45 candidate rows "
        "narrowing to this one. tools/write_census.py --check owns all of it; "
        "docs/wayfinder/the-fifth-door.md is the record.",
        "cacheSampleImages downloads every File>Open Samples entry and writes each one under "
        "IJ.getDirectory(\"imagej\")+\"samples\" (:156, :173-175) -- several seconds of real "
        "network and disk work, and the two figures this sentence used to name were the "
        "pre-#185 ones, so read `ms` off the reference instead. `files` is the only key that "
        "could have shown it and it lists just the harness's working directory W, not the Fiji "
        "install; the per-image counter goes to the status bar (:167) and the byte counter to "
        "the progress bar. [MEASURED BY #176: 36 files, 66,067,704 bytes, and the write is "
        "IDEMPOTENT -- every digest agrees before and after -- into a directory neither "
        "Fiji manifest tracks, which is what licenses driving the row at all.]",
    ),   # URLOpener cache
    "Text Window": (
        "instrument gap",
        "unwatched subsystem",
        "ij/plugin/NewPlugin.java:27-32,66-68,71-74,88,99-100; "
        "ij/plugin/frame/Editor.java:133-135,340; ij/WindowManager.java:221-231,294-301; "
        "ij1-patcher-1.2.6.jar...",
        "#172 BUILT THE TERM, MEASURED THIS ROW AND CORRECTED THE SHAPE ASKED FOR HERE. "
        "`window_census.js`'s `unregStr` is the term: java.awt.Window.getWindows() filtered on "
        "isShowing(), with WindowManager used only to take windows OUT, so failing to register "
        "is what puts a window IN it. Driven in this reference's own row order the cell reads "
        "`unreg=none>net.imagej.legacy.plugin.DefaultLegacyEditor$1[New_.ijm]` "
        "(docs/wayfinder/window-census.order.tsv). Two corrections to the spelling above: NOT "
        "`isVisible` as a field, because getWindows() never forgets a disposed window and an "
        "unfiltered census grows monotonically (measured: 4 entries to 22 in one launch while "
        "the showing set fell to 2); and NOT `class is not ij.*`, because the exclusion is "
        "WindowManager membership, which is what nothing can hide from. It is not a key of "
        "command_effects.js yet: KEYS is the anchor command_effects_join.py parses every "
        "after_all with, so it costs three launches. #202 owns that and has the body to paste.",
        "NewPlugin.java:27-32 takes the TEXT_FILE arm (name=\"Untitled.txt\"), :66-68 shows no dialog "
        "is reached because arg is \"text\" and not \"text+dialog\", and :74 builds the buffer. The key "
        "that would have moved is `wins`, which is nothing but WindowManager.getNonImageTitles() over "
        "nonImageList (:221-231, filled at :293-301); in the measured Fiji the ed.create(name,text) "
        "call at NewPlugin.java:100 is the one ij1-patcher's... [citation corrected by the refutation "
        "pass: Lens A. `wins`/`nwin` are fed by nonImageList.add in WindowManager.java:294-301, and "
        "an Editor registers itself there from its CONSTRUCTOR...]"
        "[CORRECTED BY #172: it does not register. ij1-patcher replaces NewPlugin.createMacro's "
        "body and its .ijm arm returns before the constructor, so Editor.java:135 is never "
        "reached; a 2 ms sampler over the whole call never saw `wins` non-empty, and the six "
        "sibling rows whose name is not .ijm after the patcher's .txt rewrite all do register.]",
    ),   # NewPlugin text
    "Image": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, SimpleCommands.java:220-222, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"image\") "
        "resolved at build time (IJ.java:1893-1898) plus SimpleCommands.java:257, and it is the "
        "one of the seven whose argument is state-dependent: the tier reads invariant only "
        "because both specimens were saved to the same <tmp>/s.tif, and the IJ.noImage() and "
        "\"No file is associated with front image\" arms (:224-231) are unmeasured. "
        "cell carries the resolved directory instead of nothing. PyFiji's side then asserts that "
        "vector and the no-wait property under #158 (one...",
        "run() routes every showdir* arg to showDirectory (:55-56), which resolves IJ.getDir(\"image\") "
        "from the specimen's originalFileInfo — the precondition opened both specimens from "
        "<tmp>/s.tif, so the path is non-null and exists — and then hands the directory to "
        "Desktop.open (:257), whose whole product is an explorer.exe window outside the JVM. The keys "
        "that COULD have moved are dlg (the MessageDialog IJ.error would raise at :228...",
    ),   # SimpleCommands showdirImage
    "Plugins": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, IJ.java:1868-1869, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"plugins\") "
        "plugins directory. PyFiji asserts the same vector under #158's launcher; until then the "
        "row's evidence is IJ.java:1868-1869 plus SimpleCommands.java:257, and empty_cells.py must "
        "carry the reason rather than the blank.",
        "showDirectory(\"plugins\") takes IJ.getDirectory's Menus.getPlugInsPath() arm "
        "(IJ.java:1868-1869), which exists on this install, so control reaches Desktop.open (:257) "
        "and an explorer.exe window is the entire effect. dlg would have moved had the folder been "
        "missing (IJ.error at :230/:235) or had Desktop.open thrown (:262); the empty cell shows "
        "neither happened, and no watched key covers a spawned process.",
    ),   # SimpleCommands showdirPlugins
    "Macros": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, IJ.java:1870-1871, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"macros\") "
        "directory; #158 owns the port-side launcher whose assertion is the vector and the no-wait "
        "property, not a screenshot. Record the exclusion-free-but-blind status in "
        "tools/empty_cells.py.",
        "The \"macros\" arm returns Menus.getMacrosPath() (IJ.java:1870-1871), an existing folder, so "
        "Desktop.open (:257) spawns the file browser and nothing inside the JVM changes. dlg is the "
        "key that would have moved on a missing folder or a Desktop.open throw (:230, :235, :262), "
        "and it did not.",
    ),   # SimpleCommands showdirMacros
    "LUTs": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, IJ.java:1872-1877, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"luts\") "
        "directory. #158's launcher is where PyFiji asserts it. empty_cells.py must state that this "
        "cell is absence of evidence, not a no-op.",
        "The \"luts\" arm builds Prefs.getImageJDir()+\"luts\"+sep (IJ.java:1872-1877); the folder exists "
        "in C:\\Utility\\Fiji.app, so the row reaches Desktop.open (:257) and its only product is an "
        "explorer.exe window. dlg would have recorded the IJ.error MessageDialog on the null-path or "
        "not-exists arms (:230, :235) — the empty cell rules those out.",
    ),   # SimpleCommands showdirLuts
    "ImageJ": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, IJ.java:1884-1885, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"imagej\") "
        "resolved at build time plus SimpleCommands.java:257. #158 asserts the vector plus "
        "no-wait. Until then the row closes on IJ.java:1884-1885 and SimpleCommands.java:257.",
        "\"imagej\" resolves to Prefs.getImageJDir() (IJ.java:1884-1885) and Desktop.open (:257) opens "
        "the install folder in Explorer — a process, not a JVM object, so none of the 41 keys can see "
        "it. dlg (IJ.error at :230/:235/:262) and log (IJ.debugMode at :239) are the only keys in "
        "reach and neither fired.",
    ),   # SimpleCommands showdirImageJ
    "temp": (
        "instrument gap",
        "outside the JVM",
        "SimpleCommands.java:55-56, IJ.java:1890-1892, SimpleCommands.java:254-257",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. This row closes on IJ.getDir(\"temp\") "
        "directory). #158 owns PyFiji's detached launcher and the vector/no-wait assertions. "
        "empty_cells.py records kind and reason so the blank is never read as inert.",
        "\"temp\" returns java.io.tmpdir (IJ.java:1890-1892, the isMacintosh override not taken on "
        "Windows) and the existing directory goes to Desktop.open (:257), which spawns Explorer. The "
        "watched dlg term would have carried the IJ.error dialog if the folder were missing or "
        "Desktop.open threw; it is empty, so the substantive work happened entirely outside the JVM.",
    ),   # SimpleCommands showdirTemp
    "Page Setup...": (
        "instrument gap",
        "unwatched subsystem",
        "Printer.java:52-62 (the product writes), :63 and GenericDialog.java:1184",
        "ANSWERED BY #174, and the kind is confirmed rather than moved. "
        "`docs/wayfinder/options-census.pristine.a.tsv` reads `printer` = `ct=1>0` on this row in "
        "both specimens, so the row does write and no watched key sees it. The witness is the "
        "seven statics by reflection (`printerStr` in tools/options_census.js) and reset() must "
        "write all seven back — `restoreStatics()` is that code and the `<reset+restore>` row is "
        "the proof rather than the claim. Both arms are measured: the other one sets six of the "
        "seven and leaves `center` alone, which is the one field...",
        "No watched key exists for this row's product: :52-62 commit seven private statics "
        "(scaling, drawBorder, center, label, printSelection, rotate, actualSize) that govern "
        "File ▸ Print, and on drive a `center` genuinely flipped true→false, which #155's "
        "recorded strings witness (a: \"scale=100 center\", b: \"scale=100\") and reset() does "
        "not restore. The only keys this class can ever move are `log` (a PrinterException logged "
        "at :77)... [MEASURED BY #174: the `center` flip is now read off the private field "
        "directly rather than inferred from #155's recorded strings, identically in all four "
        "launches. `printer` leaks past reset(), so a key over it would publish the walk's "
        "history on the 337 rows after 86. Two details a build wants: `scaling` starts at 100 "
        "(Printer.java:15) and :55 writes it, `fontSize` is an eighth static this row never "
        "touches, and the `Print` half of enableYesNoCancel cannot fire under macro options "
        "because wasOKed() returns `wasOKed || macro` (GenericDialog.java:1183-1185).]",
    ),   # filter.Printer setup
    "Print...": (
        "never measured",
        "deliberately excluded",
        "Printer.java:29-31, Printer.java:69-79",
        "tools/empty_cells.py must carry excluded()'s reason as data "
        "(tools/command_effects.js:371-374) so the four NOT RUN placeholders can never be mistaken "
        "for measured blanks. If Print... is ever built, its ticket needs a modal instrument that "
        "reaches NATIVE dialogs (the java.awt.Window dismisser cannot) plus a virtual/PDF printer...",
        "No cell exists: the harness refused to drive this row, because setup returns "
        "DOES_ALL+NO_CHANGES and run(ip) calls print(imp) (:29-31), where the guard 'if "
        "(IJ.macroRunning() || pj.printDialog())' (:73) makes the very door that suppresses dialogs "
        "skip the confirmation a click gets and submit pj.print() to the configured printer. The "
        "observed run also never returned — the print driver's native 'Save Print Output As' window "
        "is...",
    ),   # filter.Printer print
    "Quit": (
        "never measured",
        "deliberately excluded",
        "Commands.java:43-45, ImageJ.java:700-706, ImageJ.java:864",
        "Record the exclusion and its reason as data in tools/empty_cells.py so the NOT RUN "
        "placeholder is distinguishable from a measured '-'. A build ticket for Quit closes on source "
        "(Commands.java:43-45 plus ImageJ.quit's thread and Prefs.savePreferences at ImageJ.java:864) "
        "and must run any live assertion in a throwaway subprocess...",
        "No cell exists at all: Commands' \"quit\" arm calls ImageJ.quit() (:43-45), which starts a "
        "'Quit' thread (ImageJ.java:700-706) that tears the JVM down and, via savePreferences "
        "(ImageJ.java:864), rewrites IJ_Prefs.txt — so the harness excluded it rather than losing the "
        "whole launch and the reference's own foundation. Every watched key would have vanished with "
        "the JVM, not merely stayed still.",
    ),   # Commands quit
    "Copy": (
        "identity arm",
        "wrote back what was there",
        "Clipboard.java:27-28,51-54; ImagePlus.java:2910-2913",
        "No instrument needed: `Edit > Cut` is the same method with cut=true and its measured cell "
        "(`img.px=d3ad2131>b120b4b1`, `clip` absent) is the control — it shows the copy half "
        "invisible on this precondition and the cut half visible. Assert from source that a clipboard "
        "of different content moves `clip` (:2910-2913 has no guard)...",
        "`clip` is watched and already reads `16x16:8:<digest>` before the row, because reset() "
        "itself ends with `imp.copy(false)` (command_effects.js:1371, and `clip=16x16` in `pre_a`); "
        "copy(false) re-crops the same roi on the same slice of unchanged pixels, so `clipboard = new "
        "ImagePlus(\"Clipboard\", ip.crop())` at :2910-2911 rebuilds a byte-identical clipboard and the "
        "digest does not move. cut=false, so the fill+Undo.setup block at...",
    ),   # Clipboard copy
    "Paste": (
        "identity arm",
        "wrote back what was there",
        "ImagePlus.java:2956, 2979; Clipboard.java:84-89",
        "Assert the other arm from source — a clipboard whose crop differs in content moves img.px, "
        "and one differing in size takes :2956's true arm and moves img.roi (`setRoi(xCenter-w/2, "
        "...)` at :2967). Then record the residue this cell cannot reach: the clicked arm at "
        ":2987-2990 does `roi.startPaste(clipboard)` +...",
        "The internal clipboard holds exactly this roi's pixels (reset()'s `imp.copy(false)`), so at "
        ":2956 `cr.width!=r.width||cr.height!=r.height` is false and no new roi is created (img.roi "
        "stays `0:32,32,16,16`), and the macro arm's `ip.copyBits(clipboard.getProcessor(), r.x, r.y, "
        "pasteMode)` at :2979 blits identical bytes back to the same rectangle with pasteMode still "
        "Blitter.COPY (Roi.java:72), so img.px does not move either...",
    ),   # Clipboard paste
    "Restore Selection": (
        "run-order artefact",
        "a static the class keeps",
        "ImagePlus.java:2268-2273; Roi.java:2701-2707; ImagePlus.java:2245-2251",
        "#163. Either pin the order (state that this row's cell is only meaningful after Select "
        "All/Select None in the same JVM) or make it reproducible — set `Roi.setPreviousRoi(null)` in "
        "reset() and re-drive, which turns the cell into the null-previousRoi case and says out loud "
        "which of the two causes it is. PyFiji's own restore must...",
        "img.roi is the key: restoreRoi assigns `roi = (Roi)pRoi.clone()` at :2273, so a "
        "`Roi.previousRoi` with different bounds or type moves it (Select All's own cell, "
        "`img.roi=0:32,32,16,16>0:0,0,64,64`, is that same key moving). `Roi.previousRoi` is a static "
        "that reset()'s closeEverything does not restore (command_effects.js:1254-1284), and the two "
        "rows immediately above this one in the same submenu both save the precondition's...",
    ),   # Selection restore
    "Properties... ": (
        "identity arm",
        "wrote back what was there",
        "RoiProperties.java:102-104, 276-279, 305; Selection.java:68",
        "ANSWERED by #173 and the answer reverses the ruling: the widening was built and the cell "
        "is STILL empty. `docs/wayfinder/image-census.pristine.a.tsv` and `.b.tsv` drive this row "
        "with `img.roi` widened to "
        "class/name/position/group/stroke/fill/strokeWidth/cornerDiameter live, and it moves "
        "nothing on either specimen. So the emptiness was never the instrument's, and nothing "
        "here is owed to #202. What a build ticket owes is the OTHER arm, which is now measured "
        "too: `image-census.armed.*.tsv` dresses the roi first (name, stroke, fill, sw=3, pos=2, "
        "grp=4, corner=6) and exactly ONE term moves — `fill=0xff0000ff>null`. That is the "
        "macro-forced `fillc=\"none\"` at :102-104 clearing a real fill colour, measured, and the "
        "six other dressed terms survive. A port must reproduce that one write and no others.",
        "Every field default is read off the roi itself (:65-101), so under macro options each "
        "write puts back what was there — `setName(null)` on a null name, `setStrokeColor(null)`, "
        "`setFillColor(null)` (fillc forced to \"none\" at :102-104, and the roi's fill was "
        "already null) — while the width write at :276 and the position/group writes at :317/:345 "
        "are skipped by their unchanged-value guards. Two things the cell cannot say, and... "
        "[#148's refutation pass moved this from `identity arm`: Refuted on precedence, and the "
        "ruling refutes itself: kind 5 requires that 'the instrument WAS watching the key that "
        "would have moved on other input', and the ruling's own why says img.roi 'is type+bounds "
        "only ... so even a real change of...] [CORRECTED BY #173: the reclassification back to "
        "`identity arm` is now a measurement rather than a reading. #148's refutation moved this "
        "off kind 5 because kind 5 requires that the instrument WAS watching the key that would "
        "have moved, and `img.roi` was not. #173 built the widened key and drove the row: it "
        "moves nothing. So kind 5's condition is satisfied the only way it can be -- the key that "
        "would have moved on other input (measured in the armed arm: `roi`) did not move here. "
        "Kind 4 is refuted by its own precedence clause, which admits it only when ij1 did real "
        "work the keys cannot see, and there is no work: `Roi.setFillColor(Color)` also writes "
        "null into the `strokeColor` FIELD, so even the coupling is invisible against a bare "
        "roi.]",
    ),   # Selection properties
    "Translate... ": (
        "identity arm",
        "wrote back what was there",
        "Selection.java:1082-1083, 1093, 1096-1099; GenericDialog.java:1195-1204",
        "Assert the other arm against the source — Roi.setLocation (Roi.java:273-275,255-267) is an "
        "unguarded write of x,y, so any nonzero offset moves img.roi's bounds; no cell exists for it "
        "and none is needed. Then close the second, un-taken path separately: the "
        "`options.contains(\"interpolation=\")` fork at :1074 delegates to `Image >...",
        "The X/Y offset fields default to the statics `translateX`/`translateY` (:26-27, read at "
        ":1082-1083), which are 0.0 and can never move under the harness because :1096 only writes "
        "them when `options==null`; the options string names no `x=`/`y=` key, so "
        "GenericDialog.getNextNumber returns those defaults (:1195-1204) and "
        "`roi.setLocation(r.getX()+0, r.getY()+0)` at :1093 writes 32,32 onto a roi already at 32,32 "
        "— img.roi is...",
    ),   # Selection translate
    "Specify...": (
        "identity arm",
        "wrote back what was there",
        "SpecifyROI.java:54-57,151-166,218-221,143-148; GenericDialog.java:1573-1580",
        "Drive `width=8 height=8 x=0 y=0` and assert img.roi moves to 0:0,0,8,8 per :143-148, and "
        "drive `slice=5` and assert img.slice moves per :218-219; also assert the oval arm (`oval` -> "
        "OvalRoi at :144-145) which changes img.roi's type term and adds a mask digest. No cell "
        "exists for any of these, so SpecifyROI.java:143-148 is the...",
        "drawRoi() DID run — with e==null every newWidth/newHeight/newXY guard (:171,:177,:183,:192) "
        "is skipped, so :220-221 falls through to drawRoi and imp.setRoi(new Roi(32,32,16,16)) "
        "replaces the selection — but run() had just copied width/height/xRoi/yRoi off the existing "
        "roi's own bounds (:54-57) and the macro-mode fields read those defaults back, so img.roi's "
        "`type:x,y,w,h` digest is byte-identical. img.slice held for the same...",
    ),   # SpecifyROI
    "Image to Selection...": (
        "instrument gap",
        "unwatched channel",
        "OverlayCommands.java:235-241; gui/Roi.java:145,165; tools/command_effects.js:852-861",
        "ANSWERED by #173, and the discharge's own alternative is refuted. `roiStr()` sharpened "
        "to carry the roi's CLASS is what buys this row a cell — "
        "`docs/wayfinder/image-census.pristine.a.tsv` reads `0:32,32,16,16/Roi/name=null/...` "
        "before and `0:32,32,16,16/ImageRoi/name=second/stroke=0xff000000/...` after, on both "
        "specimens, while `roi0` (today's digest, carried verbatim in the same table) does NOT "
        "move. Dropping the `type != RECTANGLE` guard at command_effects.js:856 buys NOTHING: "
        "`Roi(32,32,16,16).getMask()` and `ImageRoi(32,32,ip).getMask()` are both null, so the "
        "digest would gain no term on either side. Measured from the other direction as well — "
        "`image-census.armed.*.tsv` sets an `OvalRoi` precondition and `roi0` then DOES move, so "
        "the guard matters only when the roi being replaced is non-rectangular, which the "
        "reference's precondition never is. The widening is not gated on #202; it restates "
        "`img.roi` in 114 committed cells, none of them one of the nine.",
        "The createImageRoi arm really installs a new ImageRoi holding \"second\"'s 16x16 pixels "
        "as the image's selection (:235-241), replacing the precondition's plain Roi — but "
        "img.roi cannot see it. roiStr() records getType()+bounds and only adds a mask digest "
        "when the type is NOT RECTANGLE, and ImageRoi's constructor calls "
        "super(x,y,ip.getWidth(),ip.getHeight()) (ImageRoi.java:27-28), which types it RECTANGLE. "
        "x,y come from the... [citation corrected by the refutation pass: The kind is right but "
        "the sub is outside the closed vocabulary: kind 4 admits only \"sampling race\", "
        "\"unwatched subsystem\", \"unwatched channel\", \"outside the...] [MEASURED BY #173: the "
        "reading holds and the cell now exists. The class term also picks up two things the "
        "ruling did not predict: the ImageRoi is NAMED after the source image (`name=second`) and "
        "carries a black strokeColor, neither of which a directly-constructed `ImageRoi` has -- "
        "so OverlayCommands.java:235-241 sets both, and a port owes them.]",
    ),   # OverlayCommands image-roi
    "Colors...": (
        "identity arm",
        "wrote back what was there",
        "Colors.java:61-66; Roi.java:71",
        "No cell exists for the other arm, so assert it against source: drive `foreground=red "
        "background=blue selection=green` and require `fg`=0xffff0000, `bg`=0xff0000ff and "
        "Roi.getColor()==green, from Colors.java:58-72 plus getColor's name table (:109-130). Also "
        "pin the reference-equality quirk the port must reproduce: an RGB-equal...",
        "The three Choices are seeded with the names of the *current* colours (:27-32) and "
        "`path=<tmp>/o.tif` carries no foreground=/background=/selection= key, so getNextChoice hands "
        "the same names back and getColor maps them to Color.white/Color.black/Color.yellow (:61-63). "
        "`fg` and `bg` (Toolbar.get*Color().getRGB()) are exactly what would have moved, and did not, "
        "because :64-65 compare by reference and reset() installed those very...",
    ),   # Colors
    "Conversions...": (
        "instrument gap",
        "unwatched subsystem",
        "Options.java:186; ImageConverter.java:15,385-388; Prefs.java:603-637",
        "ANSWERED BY #174, and the digest this discharge asked for is REFUSED: "
        "`Prefs.saveOptions` does not move on the bare arm at all, because the field that moves "
        "is `ImageConverter.doScaling` — `conv` reads `scale=1>0` in "
        "`docs/wayfinder/options-census.pristine.a.tsv`. Two of the four `Prefs` writes are "
        "outside `saveOptions` too: `calibrateConversions` is commented out of both halves "
        "(Prefs.java:600,633) and `fullRange16bitInversions` is in neither list. So the witness "
        "is three terms and not one — `conv`, `prefsx` and `opts`...",
        "ij1 did real work on the first pass and no key can see it: ImageConverter.doScaling "
        "starts `true` (ImageConverter.java:15) and Options.java:186 wrote `false`, because every "
        "checkbox reads false under `path=<tmp>/o.tif`. #155's re-drive is the proof rather than "
        "an inference — the Recorder captures the checkbox's *pre-macro* state "
        "(GenericDialog.java:1344-1346), and it read `scale` on pass a and nothing on pass b, "
        "i.e. the... [MEASURED BY #174: the pre-macro inference is confirmed by reflection, "
        "`doScaling` 1>0 in all four launches. And the term this discharge names would NOT have "
        "given the row a cell: `Prefs.saveOptions` is blind to doScaling, to ColorProcessor's "
        "three weights, to calibrateConversions and to fullRange16bitInversions, which is four of "
        "this row's five writes. The other arm is driven too: WEIGHTED 0>1 and the weights to "
        "0.299/0.587/0.114 (Options.java:195). docs/wayfinder/the-options-census.md section 2.]",
    ),   # Options conv
    "DICOM...": (
        "identity arm",
        "wrote back what was there",
        "Options.java:206-221; Prefs.java:122",
        "ANSWERED BY #174, and the other arm is DRIVEN rather than asserted from source: "
        "`docs/wayfinder/options-census.armed.a.tsv` sends `open ignore fixed rotate flip ` and "
        "reads ROTATE_YZ, FLIP_XZ, IGNORE_RESCALE_SLOPE and FIXED_DICOM_SCALING all 0>1 in "
        "`opts`, plus `dcmf=0>1` in `prefsx`. The identity arm is confirmed by measurement: the "
        "bare arm moves nothing across all ten terms, in both specimens. And the options-statics "
        "term #156 owned would have given this row four of its five fields...",
        "All five writes at :217-221 are false-over-false, measured two independent ways: the "
        "pristine fixture map's prefs.options=549601296 and prefs.options2=2 have "
        "ROTATE_YZ(1<<24), FLIP_XZ(1<<25), IGNORE_RESCALE_SLOPE(1<<11) and "
        "FIXED_DICOM_SCALING(1<<13) all clear, and Prefs.openDicomsAsFloat is never loaded from "
        "preferences at all (Prefs.java:122 — only Options.java:217 writes it, only "
        "DICOM.java:116 reads it); and #155's... [MEASURED BY #174: the two independent "
        "deductions are confirmed by driving both arms. `openDicomsAsFloat` is one of three "
        "public statics on `Prefs` that `saveOptions` does not pack, which is why the census "
        "carries a separate `prefsx` term for it — a digest over saveOptions is not even a "
        "complete reading of Prefs.]",
    ),   # Options dicom
    "Line Width...": (
        "identity arm",
        "wrote back what was there",
        "Options.java:97,103-104; Roi.java:73",
        "Assert the other arm from source, since no cell exists: `line=7` must leave "
        "Line.getWidth()==7 and call ip.setLineWidth(7) (Options.java:103-109), with "
        "Line.java:613-623's clamp asserted at both ends (w<1 becomes 1; w>500 becomes max(500, "
        "current image width, current image height)). Also assert the two guards that make this...",
        "The numeric field is seeded from Line.getWidth() at :97 and :104 writes it straight back; "
        "`path=<tmp>/o.tif` has no `line=` key so getNextNumber returns that same default, and "
        "Roi.lineWidth is still its initialiser 1 (Roi.java:73) at this point in the walk. The "
        "nearest watched key is `img.roi`, and it would not have moved on any input — roiStr records "
        "the roi's type, bounds and mask digest, never a default stroke width — and...",
    ),   # Options line
    "Misc...": (
        "instrument gap",
        "unwatched subsystem",
        "Options.java:78; Prefs.java:603-637; LogStream.java:105-118",
        "ANSWERED BY #174: the bare arm's one moving bit is RUN_SOCKET_LISTENER 1>0, decoded off "
        "Prefs.java's own constants in `docs/wayfinder/options-census.pristine.a.tsv`, and the "
        "armed arm sends `divide=0 use hide require move run enhanced reverse non-blocking debug "
        "` and moves `opts`, `ijx` and `divzero` together. Two cautions for the build, both "
        "measured: IJ.setDebugMode is not a field write (it calls LogStream.redirectSystem, so "
        "the restore is the setter), and a checkbox token at the END of an options string never "
        "matches...",
        "Exactly one of the nine settings actually moved, and it is invisible: the pristine map's "
        "prefs.options=549601296 has RUN_SOCKET_LISTENER (1<<22) set, so Options.java:78 wrote "
        "Prefs.runSocketListener true-to-false. #155's re-drive proves the flip rather than "
        "deducing it — the Recorder's pre-macro capture (GenericDialog.java:1344-1346) read "
        "`divide=Infinity run` on pass a and `divide=Infinity` on pass b, so the box was "
        "already... [MEASURED BY #174: the RUN_SOCKET_LISTENER flip is read off the field in all "
        "four launches. The `divide=Infinity` half of this discharge's arm is the IDENTITY arm — "
        "Infinity is what FloatBlitter.divideByZeroValue already holds, so `divide=0` is what "
        "moves it. And IJ.debugMode is the one term of ten that something puts back mid-walk "
        "without being any row or any reset: it survives one reset and is false by the next row's "
        "before-value while hideProcessStackDialog, set by the same method, is not. "
        "the-options-census.md section 4 names the three callers and declines to pick one.]",
    ),   # Options misc
    "Plots...": (
        "run-order artefact",
        "a static the class keeps",
        "Profiler.java:86,96; PlotWindow.java:50,64,778-787; Prefs.java:519",
        "Add a plot-defaults term to the snapshot — "
        "PlotWindow.plotWidth/plotHeight/getDefaultFontSize/noTicks/autoClose/listValues/interpolate, "
        "Prefs.verticalProfile, Prefs.autoLivePlots, ProfilePlot.getFixedMin/getFixedMax — and "
        "restore all of them in reset() (they are exactly the 'plugin's own static fields' reset() "
        "declares it does...",
        "This row DID change state: the macro-mode checkboxes read FALSE, so :86 set "
        "PlotWindow.noTicks from false to true and :96 set PlotWindow.interpolate from true to false "
        "(declared defaults at PlotWindow.java:64 and :50). No watched key can see it — these are "
        "PlotWindow statics, and the only path into the watched prefs map is "
        "PlotWindow.savePreferences (:778-787) called from Prefs.savePreferences at quit "
        "(Prefs.java:519), which... [#148's refutation pass moved this from `instrument gap`: Lens B: "
        "a higher-numbered kind was chosen where kind 2 applies, and the ruling's own evidence is the "
        "proof. PlotWindow.noTicks (PlotWindow.java:64) and PlotWindow.interpolate (:50) are statics "
        "the class keeps, and command_effects.js's reset() restores no...]",
    ),   # Profiler set
    "Roi Defaults...": (
        "identity arm",
        "wrote back what was there",
        "RoiDefaultsDialog.java:46-53,57,62-67,40-41; Roi.java:1870; "
        "GenericDialog.java:1509-1510,1573-1580",
        "Drive the row with `group=1 name=foo` and assert prefs reads (+group.names=...) per "
        "Roi.java:1868-1870, which is the arm that proves the instrument was watching. Separately "
        "record that Roi.setColor/setDefaultStrokeWidth/setDefaultGroup reach NO watched key at all "
        "(unwatched statics), so the colour/width/group arms need a...",
        "The listener does run once in macro mode (showDialog:1509-1510 disposes, "
        "dispose->finalizeRecording:1577-1580 calls dialogItemChanged(gd,null)), and every read "
        "returns the field's own default: getNextChoice gives back the name of the colour already in "
        "Roi.ROIColor (:46-48), getNextNumber gives back (int)Roi.getDefaultStrokeWidth() which is "
        "the bare static 0.0 (Roi.java:79), and group==currentGroup sends :57 down the else arm...",
    ),   # ij.gui.RoiDefaultsDialog
    "Rounded Rect Tool...": (
        "instrument gap",
        "unwatched channel",
        "RectToolOptions.java:36-37,60,64; GenericDialog.java:870; "
        "Roi.java:2071-2089,1962-1966,2112-2114; Toolbar.java:1035-1046",
        "ANSWERED by #173 for the roi half, with one correction. The widened `img.roi` moves on "
        "both specimens in both arms: `stroke=null>0xffffff00` and `sw=0>1`, exactly the clamp "
        "and the yellow the ruling predicted (docs/wayfinder/image-census.pristine.a.tsv). The "
        "correction is `cornerDiameter` — the discharge asks for it as one of four widened terms, "
        "and it does NOT move, in any of the four launches. `image-census.armed.*.tsv` drives "
        "this row with `corner=20` in the options string and the EXISTING roi's cornerDiameter "
        "stays 0: the arc size lands in the `toolbar.arc.size` preference "
        "(Toolbar.java:1035-1040), which the existing 42 keys already read, and not on the "
        "selection. So `corner` is the one widened roi term inert across all nine rows, and a "
        "re-take must not price it as load-bearing.",
        "The listener fires once via dispose->finalizeRecording and really does mutate the "
        "specimen's Roi: the slider clamped the roi's own strokeWidth of 0 up to its minimum of 1 "
        "(GenericDialog.java:870), so :60 takes Roi.setStrokeWidth(1) past the `strokeWidth==0f "
        "&& usingDefaultStroke` early return (Roi.java:2074) and installs a BasicStroke, and :64 "
        "sets strokeColor from null to yellow (Colors.decode(\"yellow\",null)). img.roi cannot... "
        "[MEASURED BY #173: the clamp and the colour are confirmed as cells. `fillColor` stays "
        "null throughout, so of the four terms the discharge names only two move.]",
    ),   # RectToolOptions
    "Startup...": (
        "identity arm",
        "the guarded write was skipped",
        "Startup.java:35-39,51; command_effects.js:904-916",
        "ANSWERED BY #174, by exactly the re-drive this discharge prescribed. "
        "`docs/wayfinder/options-census.armed.a.tsv` deletes the file and the row writes it back "
        "at 0 bytes (`startup` reads `->0b`); `docs/wayfinder/options-census.pristine.a.tsv` "
        "leaves it in place at 0 bytes and the row moves nothing (`0b>0b`). So the gap is proved "
        "for the absent-file arm and the `identity arm` kind is confirmed for the committed cell, "
        "and the two were never in conflict. The term is a digest of the ONE path rather than a "
        "`files` term over IJ.getDirectory(\"macros\"): a whole-directory key is bigger for no "
        "extra row...",
        "On its first invocation the row wrote a file and the instrument was looking elsewhere: "
        "getStartupMacro() returned null (Startup.java:43-47 — IJ.openAsString answers \"Error: "
        "file not found\", IJ.java:2233-2234) while gd.getNextText() returned \"\" "
        "(GenericDialog.java:1476-1482, no `text1` key in `path=<tmp>/o.tif`), so :35's "
        "`!macro.equals(macro2)` passed and :36-38 ran the empty macro through the Interpreter "
        "and created... [#148's refutation pass moved this from `instrument gap`: Lens B: the "
        "ruling's own residual doubt resolves against it, so the wrong kind was picked. The file "
        "write it rests on did NOT happen in the launch that produced the committed cell. "
        "C:/Utility/Fiji.app/macros/RunAtStartup.ijm is 0 bytes with mtime 2026-07-28...] "
        "[MEASURED BY #174: the residual doubt resolves in this ruling's favour, and it is now a "
        "reading rather than an mtime. IJ.openAsString returns \"\" for a 0-byte file, not "
        "\"Error: file not found\", so getStartupMacro() answers \"\" and :35's guard holds; with "
        "the file deleted the same row writes. Both readings, all four launches. The instrument "
        "backs the file up before the walk and restores it in a finally, because the armed arm "
        "deletes a file inside the Fiji install.]",
    ),   # Startup
    "Wand Tool...": (
        "identity arm",
        "wrote back what was there",
        "WandToolOptions.java:24-27,34,52-53,60-62; Prefs.java:183; GenericDialog.java:1573-1580",
        "Call WandToolOptions.setStart(x,y) then drive with a tolerance and assert img.roi moves via "
        "IJ.doWand (:61-62); and drive with the specimen's threshold cleared so showCheckbox is true "
        "at :34 and `enable` set, asserting img.roi=none plus wins gaining \"Threshold\" per :55-58. "
        "Neither arm has a measured cell today.",
        "The listener ran (dispose->finalizeRecording) and each value it wrote was the one already "
        "there: tolerance came back 0.0 from its own slider default, mode came back \"Legacy\" (:14), "
        "and Prefs.smoothWand was set false, which is a bare static's default (Prefs.java:183) never "
        "loaded from the table. img.roi is the key that would have moved, through IJ.doWand at :62, "
        "but run() zeroed startx/starty at :25-26 because the specimen's...",
    ),   # WandToolOptions
    "Reset... ": (
        "never measured",
        "deliberately excluded",
        "Options.java:28-29,258-260; Prefs.java:215,527-532,547-548; IJ.java:876-881; "
        "GenericDialog.java:1509-1511",
        "A ticket cannot close this by running the row; it must measure the deferred write. "
        "Concretely: drive it in a disposable JVM whose Prefs.getPrefsDir() resolves into a throwaway "
        "home, then exit through ImageJ.quit() (ImageJ.java:864) rather than Runtime.halt(0), and "
        "assert from the parent process that the throwaway IJ_Prefs.txt...",
        "No cell exists: the harness wrote NOT RUN after an earlier launch proved the row destroys "
        "the measurement's own foundation. And re-running it would still leave the cell empty, which "
        "is why the exclusion is not the whole answer: reset() at :259-260 only ARMS a Prefs static "
        "(Prefs.java:215, set at :547-548); the IJ_Prefs map itself is untouched, so `prefs` — the "
        "one watched key that could carry it — legitimately cannot move...",
    ),   # Options reset
    "Coordinates...": (
        "identity arm",
        "wrote back what was there",
        "Coordinates.java:103-106,111-114,115,122-123,126,130,136; Calibration.java:206-229",
        "Drive `left=0 right=32 top=0 bottom=16` and assert img.cal's pixelWidth/pixelHeight move per "
        ":111-112, and drive `x_unit=mm` and assert img.cal's 4th term moves per :126-128. Note in "
        "the ticket that the origin arm (:113-115, :92-93, :100) is invisible by construction — "
        "extending img.cal with xOrigin/yOrigin/zOrigin/invertY is...",
        "run() reads its own fields after showDialog, and on a `1,1,1,pixel,0,0,20` specimen each "
        "default is the calibration's own number, so :111-112 recompute pixelWidth=(xr- "
        "xl)/bounds.width=16/16=1.0 and pixelHeight=1.0, and :119 recomputes "
        "pixelDepth=numSlices/numSlices=1.0 — img.cal's first three terms are rewritten with what was "
        "already there. The unit terms cannot move either: the string fields read back \"pixel\" and "
        "SAME_AS_X...",
    ),   # Coordinates
    "Properties...": (
        "identity arm",
        "wrote back what was there",
        "ImageProperties.java:126 (setDimensions(1,17,1)/(1,16,1) — ImagePlus.java:1275-1280 computes "
        "updateWin=false, newSingleImage=false, and :1278-1280 rewrite the same numbers), :148-157...",
        "Assert the other arms against ij1's source — no cell exists for them: `channels=17 slices=1 "
        "frames=1` passes :122's product test and moves img.dims via ImagePlus.java:1278-1280, and "
        "`pixel_width=2` takes :161 and moves img.cal. The port's test owes (a) this arm leaving "
        "img.dims and the whole Calibration byte-identical, and (b)...",
        "img.dims and img.cal were both watching: :123 really calls imp.setDimensions(1,17,1) on "
        "specimen a and (1,16,1) on b — the recorded strings confirm those are the defaults read back "
        "— and ImagePlus.java:1275-1277 computes updateWin=false and newSingleImage=false, so the "
        "three field writes at :1278-1280 store the numbers already there. Every calibration write is "
        "likewise its own value (:160-163 writes pixelWidth/Height/Depth... [citation corrected by "
        "the refutation pass: The ruling names an arm ij1 provably did not take. It says \"Every "
        "calibration write is likewise its own value (:160-163 writes pixelWidth/Height/Depth 1.0 "
        "over...]",
    ),   # filter.ImageProperties
    "Previous Slice [<]": (
        "identity arm",
        "the guarded write was skipped",
        "Animator.java:317-319; ImagePlus.java:1967-1971",
        "ANSWERED by #303, both halves, in the port and against ij1's source rather than by a "
        "re-drive: `tests/test_stack_window.py` drives `previous` at slice 5 and asserts "
        "`img.slice`/`img.pos` decrement to 4 and 1,4,1, and drives it at slice 1 for the clamp "
        "(Animator.java:317-318). One correction the port made to the ruling below, and it is "
        "about ImagePlus and not about this row: `setSlice`'s `n>=1 && n<=stack.size()` guard "
        "(:1971) was MISSING from PyFiji, unobservably, until `Animator.run`'s :30-38 branch was "
        "built -- that branch calls setSlice(getCurrentSlice()-1) with no clamp of its own, so "
        "`previous` on an image PyFiji has not shown is setSlice(0). Assert the non-identity arm "
        "against ij1's source, no new instrument. The measured `Next Slice [>]` cell stands as the...",
        "`prefs.options2=2` in the fixture leaves `Prefs.reverseNextPreviousOrder` false "
        "(Prefs.java:591), so `previous` takes `previousSlice()` (Animator.java:74), which decrements "
        "slice 1 to 0 and then clamps it back to 1 at :317-318 before `swin.showSlice(1)`; "
        "`ImagePlus.setSlice` then returns at :1967 because `n==currentSlice`, doing only a repaint. "
        "`img.slice` and `img.pos` are exactly the keys that would have moved — the sibling...",
    ),   # Animator previous
    "Set Slice...": (
        "identity arm",
        "wrote back what was there",
        "Animator.java:384-388; GenericDialog.java:1195-1204",
        "ANSWERED by #303, in the port: `tests/test_stack_window.py` drives the row with the "
        "field left alone and asserts the identity, then types a 7 into it -- which is what "
        "GenericDialog.java:1203's `text==original` test separates -- and asserts `img.slice`/"
        "`img.pos` move to 7 and 1,7,1. The macro-default path is asserted by the first of the "
        "two. One thing the port found that this ruling does not name: the range is in the "
        "FIELD LABEL and nowhere else (Animator.java:384), so a 99 reaches setSlice and is "
        "dropped by ImagePlus.java:1971 -- the row neither clamps nor complains. Cheapest "
        "measured upgrade, still unpaid: re-drive this row under #155's recorded-defaults mode...",
        "The non-hyperstack arm builds `Set Slice` with its numeric field defaulted to `slice`, which "
        "`Animator.java:41` set to `imp.getCurrentSlice()`; the options string carries no `slice=` "
        "term, so `Macro.getValue` at GenericDialog.java:1197 returns the field's own text and "
        ":1203-1204 yields the default, making `imp.setSlice(1)` a write of the value already there "
        "(ImagePlus.java:1967). `img.slice`/`img.pos` were watched and did...",
    ),   # Animator set
    "Stop Animation": (
        "identity arm",
        "nothing of the kind to act on",
        "Animator.java:84-86; StackWindow.java:342-345",
        "ANSWERED by #173: the other arm is measured, not asserted from source. "
        "`docs/wayfinder/image-census.armed.a.tsv` calls `swin.setAnimate(true)` before the row "
        "and `StackWindow.getAnimate()` reads `1>0` — on both specimens. The pristine arm reads "
        "`0>0` in the same table's `.pristine.*` pair, which is this row's committed cell and why "
        "it is empty. `img.anim` is therefore a NEW KEY and it is gated on #202's three-launch "
        "re-take, along with `img.hide` and `img.fit`. One correction to the discharge's framing: "
        "the 517 ms is not the animation — `ms` is 517-520 in ALL FOUR launches, arm regardless, "
        "so it is the `IJ.wait(500+1000/animationRate)` and nothing else, and a port that stops "
        "an animation instantly still owes the wait.",
        "`reset()` builds a fresh `StackWindow` every row (command_effects.js:1337-1344) and the "
        "precondition never starts an animation, so `running2` is already false: "
        "`setAnimate(false)` writes false over false at StackWindow.java:345 and the guard at "
        ":343 skips the only side effect, the play/pause icon. What follows is "
        "`IJ.wait(500+1000/animationRate)` — 517 ms because the pristine fixture carries "
        "`fps=60.0`, read once into the... [MEASURED BY #173: `running2` really is already false, "
        "and the other arm really does clear it. Note `getAnimate()` returns a third reading and "
        "not a false when there is no stack window at all, which a key must encode rather than "
        "collapse.]",
    ),   # Animator stop
    "Magic Montage Tools": (
        "instrument gap",
        "unwatched channel",
        "SimpleCommands.java:206-211; MacroInstaller.java:166-183 (the toolbar install, with :179-180 "
        "the only door to `tool` and it is shut); MacroInstaller.java:125-126 with :306-320 (:313...",
        "ANSWERED BY #175, with one prediction exact, one confirmed and one HALF RIGHT. "
        "`docs/wayfinder/menu-census.mr.a.tsv` drives this row from a pristine control and "
        "reads FIVE surfaces moving, not three: `popup` 13 items — 25, exactly "
        "MagicMontageTools.txt's own `commands` array (18 labels and 7 separators); `macros` "
        "12  — 16, because `resetMenu` truncates to MACROS_MENU_COMMANDS=7 first and the five "
        "Fiji startup-set items below it are LOST as well as nine gained; `shortcuts` 57/1 — "
        "62/0, so F1-F5 arrive AND the startup set's `j` macro shortcut goes; and `menutool`, "
        "which no discharge named — the three Fiji startup MENU tools' own popups (20, 19 and "
        "52 items) are emptied IN PLACE and a 25-item one appears at slot 20. The half-right "
        "one is `seven new tool slots`: seven tools do go in, but `addMacroTool(name, mi, 0)` "
        "calls `resetTools()` first (Toolbar.java:1826-1830), so slots 15-20 are OVERWRITTEN "
        "and only 21 is new — the filled count is n7 — n8, `nExtraTools` stays 0, and the "
        "toolbar never grows, so `frame` holds at 625x116 and there is no pack(). `tool` is "
        "confirmed unchanged at `0:rectangle`. Eight terms leak past reset() from index 198, "
        "which is 225 downstream cells each; `restoreStatics()` in tools/menu_census.js puts "
        "every one back in all four launches. See `python tools/menu_census.py --rows`.",
        "With shift up (:206) the row installs the whole macro set: seven macro tools into "
        "the toolbar's slots (MacroInstaller:166-176), a wholesale replacement of the image "
        "popup menu (:122-123, Menus.getPopupMenu().removeAll()), and items plus F1-F5 "
        "shortcuts into Plugins>Macros (:156-158, addShortcut) — none of those surfaces is "
        "among the 41 keys, and the toolbar's macro-tool slots are explicitly not watched. "
        "tool is watched and is... [citation corrected by the refutation pass: The "
        "classification survives both lenses; the citation and the sub do not. Lens A, "
        "checked hard and found nothing: with toolCount=7 (MagicMontageTools.txt has...] "
        "[MEASURED BY #175, and the correction is that `resetTools()` makes this a "
        "REPLACEMENT rather than an addition: the toolbar ends with eight filled slots and "
        "not fourteen, and `\"More Tools\"` at 22 survives because the loop is `i < "
        "getNumTools()-1`. Two surfaces the sub did not reach: `Toolbar.menus[i]`, whose "
        "three startup popups are emptied in place, and `Menus.getMacroShortcuts()`, which "
        "goes 1 — 0. And the row that would repair four of the five is `Help ▸ Refresh Menus` "
        "at corpus index 421, which re-installs the startup macro set (Menus.java:1710) 222 "
        "rows too late — so this row needs the real restore and not the walk's own later "
        "row.]",
    ),   # SimpleCommands magic
    "Set Label...": (
        "identity arm",
        "the guarded write was skipped",
        "SimpleCommands.java:149-150",
        "Re-drive with label=x and commit the cell (img.labels plus img.prop gaining Slice_Label); "
        "assert the third arm from source too — an empty string passes :150 because \"\" does not equal "
        "\"A1\", takes :151-152 and stores null, giving a different img.labels digest again. That is "
        "the mutant :150's guard must kill, and it is why a port...",
        "The specimens' slices carry labels (\"A\"+z and \"B\"+z, command_effects.js:1179 and :1199), so "
        ":141 reads \"A1\"/\"B1\", :146 seeds the field with it and — no label= key in the options — :149 "
        "returns the same string, which makes :150's !label2.equals(label) false and skips all three "
        "writes at :153-155. img.labels and img.prop are both watched and both move when the string "
        "differs, as Remove Slice Labels' img.labels=b59b3f49>fd546989...",
    ),   # SimpleCommands set
    "Hyperstack to Stack": (
        "identity arm",
        "nothing of the kind to act on",
        "HyperStackConverter.java:297-298; ImagePlus.java:1296-1298,3107-3108",
        "No cell exists for the other arm, so ij1's source is the evidence: assert from :299-312 that "
        "a composite/hyperstack input creates a second window and re-dimensions the stack, and pin "
        "the :297-298 early return in PyFiji at the source tier so the empty cell is reproduced by "
        "the guard rather than by an unimplemented body. If a...",
        "Both specimens are plain single-channel stacks (64x64x17 and 96x64x16, c=1,t=1), so "
        "getNDimensions()==3 and isHyperStack() is false (ImagePlus.java:1296-1298), and neither is a "
        "CompositeImage so isComposite() is false (:3107-3108); convertHSToStack returns at :298 "
        "before touching the image — hence 0 ms and 1 ms. The instrument was watching the keys that "
        "move on other input: the reached body does...",
    ),   # HyperStackConverter hstostack
    "Rename...": (
        "identity arm",
        "wrote back what was there",
        "SimpleCommands.java:109-112; GenericDialog.java:1315-1316",
        "Assert the other arm off the source (ImagePlus.setTitle renames the window and "
        "WindowManager's entry, so img.title/titles/front all move), then make the cell exist: re- "
        "drive the row through the same door with title=x using #155's re-drive mode and commit "
        "img.title=s.tif>x; titles=second|s.tif>second|x; front=s.tif>x.",
        "SimpleCommands:109 seeds the string field with imp.getTitle(), and because the options "
        "string carries no title= key GenericDialog:1316's Macro.getValue returns that default, so "
        ":112 writes \"s.tif\" onto \"s.tif\". img.title is one of the 41 keys — with titles, front and "
        "img.win moving alongside it — so the empty cell is a real negative, not blindness.",
    ),   # SimpleCommands rename
    "Original Scale": (
        "identity arm",
        "the guarded write was skipped",
        "ImageCanvas.java:991-994",
        "Assert the other arm from source, no new instrument: drive `in` then `orig` and assert "
        "ImageCanvas.java:995-1002 restores `img.mag` to `initialMagnification` and repacks "
        "`img.win`. Separately assert the `initialMagnification<1` case (an image too large for the "
        "screen), where the same guard holds at a value other than 1 — that...",
        "`Zoom.java:115` calls `unzoom(imp)`, and `ImageCanvas.unzoom()` compares the current "
        "magnification against `imp.getWindow().getInitialMagnification()`; both are 1.0 here, "
        "because 64x64 and 96x64 fit the screen so `ImageWindow.java:230-232` leaves "
        "`initialMagnification` at its declared 1 (ImageWindow.java:27), so :993-994 returns before "
        "`setSize`, `setMagnification`, `pack` or `repaint`. `img.mag`/`img.win` are watched and...",
    ),   # Zoom orig
    "View 100%": (
        "identity arm",
        "the guarded write was skipped",
        "ImageCanvas.java:1006-1008",
        "Assert the other arm from source, no new instrument: drive `in` first (its cell proves "
        "`img.mag`/`img.win` move), then `100%`, and assert the zoom-out loop and `adjustSourceRect` "
        "at ImageCanvas.java:1009-1029 return `img.mag` to 1 and repack `img.win`. Cover the "
        "`magnification<1.0` half too, which needs an image large enough...",
        "Both specimens fit the screen, so `ImageWindow.java:230-232` never lowers "
        "`initialMagnification` and the pre-state records `mag=1`; `zoom100Percent()` therefore "
        "returns at ImageCanvas.java:1007-1008 before touching magnification, srcRect, canvas size or "
        "the window. `img.mag` and `img.win` are watched and did move for the sibling arms — `In [+]` "
        "recorded `img.mag=1>1.5`, `Maximize` `1>20.46875` — so this empty cell is a real...",
    ),   # Zoom 100%
    "Scale to Fit": (
        "instrument gap",
        "unwatched channel",
        "Zoom.java:264,269-270; ImageCanvas.java:85,1769; ImageCanvas.java:751-753 (the "
        "consumer); ImageCanvas.java:781,784-785 (the inert magnification half)",
        "ANSWERED by #173, both arms. `ImageCanvas.getScaleToFit()` reads `0>1` in "
        "`docs/wayfinder/image-census.pristine.a.tsv` and `.b.tsv`, so the flip is measured "
        "rather than argued; and the second-invocation arm (Zoom.java:264-267) reads `1>0` in "
        "`image-census.armed.*.tsv`, which the discharge called reachable only with the flag "
        "already set — it is, and setting it directly is how. `img.fit` is a NEW KEY and gated on "
        "#202. It is not a 42nd key: `sysclip` was the 42nd, added by #156 in the same ticket "
        "that wrote this discharge, so the count in the sentence above was stale the day it was "
        "typed. Four new keys are wanted here and `unreg` from #172 is a fifth.",
        "`ic.getScaleToFit()` is false on a fresh canvas (ImageCanvas.java:85, with :109's "
        "`setScaleToFit(true)` commented out), so the else arm runs and `setScaleToFit(true)` "
        "really flips the flag false>true — persistent work that survives the row and changes "
        "`resizeCanvas` behaviour at ImageCanvas.java:751-753, yet no key among the 41 reads it "
        "(`img.mag` reads only `magnification`). The magnification half genuinely is inert:... "
        "[citation corrected by the refutation pass: The trace and the kind survive, but the sub "
        "is wrong and it is the sub a build ticket keys off. What I confirmed: "
        "ImageCanvas.java:85 declares `private boolean...] [MEASURED BY #173: false>true "
        "confirmed on both specimens, and the reverse confirmed by driving the row against a "
        "canvas already in the mode.]",
    ),   # Zoom scale
    "Hide Overlay": (
        "instrument gap",
        "unwatched channel",
        "OverlayCommands.java:275-277; ImagePlus.java:3417-3419",
        "ANSWERED by #173. `imp.getHideOverlay()` reads `0>1` here "
        "(`docs/wayfinder/image-census.pristine.a.tsv`), and the trio does separate on that key "
        "alone — across both arms and both specimens no row of the three moves anything else. The "
        "three cells: hide `0>1` then inert; `Show Overlay` inert then `1>0`; `Toggle Overlay` "
        "`0>1` then `1>0`, the only one of the three that moves either way. `img.hide` is a NEW "
        "KEY, gated on #202's re-take.",
        "hide() really flips ImagePlus.hideOverlay from false (reset()'s imp.setOverlay() forced "
        "it false via ImagePlus.java:3381) to true, and no watched key reads that field: img.ovl "
        "is ovlStr(), which calls imp.getOverlay() — a getter setHideOverlay never touches "
        "(ImagePlus.java:3413-3414) — so it still reports \"1;0:4,4,8,8\". The only consequence "
        "of the write is ic.repaint() at :3420-3421, i.e. what gets painted, which is outside... "
        "[MEASURED BY #173: the flip is confirmed and so is `img.ovl`'s blindness to it -- the "
        "widened overlay digest in the same table does not move on this row either, so the field "
        "needs its own key and no widening reaches it.]",
    ),   # OverlayCommands hide
    "Show Overlay": (
        "identity arm",
        "wrote back what was there",
        "OverlayCommands.java:282-283; ImagePlus.java:3381,3417-3418; ImageCanvas.java:1521-1523",
        "PARTLY ANSWERED by #173, and the part it answers is the one that needed a key. With "
        "`hideOverlay` set true first, :282 is a real write: `img.hide` reads `1>0` in "
        "`docs/wayfinder/image-census.armed.a.tsv` and `.b.tsv` — so the arm exists and the key "
        "is what makes it visible. The pristine arm reads `0>0`, which is this row's committed "
        "cell. STILL OWED, and #173 did not reach it: the `imp.getOverlay()==null` plus "
        "RoiManager arm at :284-288, which is the one that would move `roiman`/`wins`/`front` -- "
        "keys the reference already has, so that arm needs a precondition and not an instrument.",
        "show()'s only unconditional act is imp.setHideOverlay(false) at :282, and hideOverlay "
        "was ALREADY false — reset()'s imp.setOverlay(ov) calls setHideOverlay(false) at "
        "ImagePlus.java:3381 — so the value written equals the value already there and even "
        "ic.repaint() is skipped (ic.getOverlay() is the canvas's own list, null here). The "
        "guarded branch at :283 that WOULD move watched keys (roiman, wins, front via "
        "rm.toFront() and... [citation corrected by the refutation pass: The kind survives but "
        "the ruling's stated mechanism does not, so as written it cannot be defended from the "
        "source. It claims \"even ic.repaint() is skipped...] [MEASURED BY #173 in part: the "
        "inert write is confirmed (`0>0` in the pristine arm, both specimens) and so is the real "
        "one (`1>0` armed). The claim about `ic.repaint()` being skipped is still not defended -- "
        "a repaint is not observable from any accessor this repo has, which is what the "
        "refutation pass above says.]",
    ),   # OverlayCommands show
    "Toggle Overlay": (
        "instrument gap",
        "unwatched channel",
        "OverlayCommands.java:306; ImagePlus.java:3428-3430",
        "ANSWERED by #173, and the second reading was taken a better way than the discharge asked "
        "for. `img.hide` reads `0>1` from this precondition "
        "(`docs/wayfinder/image-census.pristine.a.tsv`) and `1>0` with the field set true first "
        "(`image-census.armed.*.tsv`) — so the flip, not a constant, is what toggle does. The "
        "discharge asked for a SECOND toggle in the same JVM; that would have measured the flip "
        "and the invocation count at once, which is the confound #185 spent a ticket removing "
        "from this reference. A precondition gets the same reading with every pass still its "
        "row's first. `img.hide` is a NEW KEY, gated on #202.",
        "toggleOverlay() takes the getOverlay()!=null arm (:3429) and calls "
        "setHideOverlay(!hideOverlay) = setHideOverlay(true) — a genuine false->true flip, unlike "
        "Show's inert write. No watched key reads hideOverlay: img.ovl digests imp.getOverlay()'s "
        "size and per-roi type:bounds only, and that list is untouched. The RoiManager else-arm "
        "at :3431-3441 is unreachable here (overlay non-null), so this row's whole effect lives "
        "in a field... [MEASURED BY #173: the flip is confirmed in both directions, and it is the "
        "ONLY term that moves on this row -- the widened roi and overlay digests hold, so the "
        "effect really does live in that one field.]",
    ),   # OverlayCommands toggle
    "Labels...": (
        "identity arm",
        "wrote back what was there",
        "OverlayLabels.java:84-87",
        "Assert the other arm against ij1's source — but note it needs an instrument too: :93-100 "
        "write only Overlay label fields and the Analyzer.drawLabels static, none of which the 41 "
        "keys sample. So the build ticket is two-part: (a) from source, show that a changed colour, "
        "font size or checkbox makes :84-86 true and drives :93-100... [TAKEN BY #318, which "
        "discharged the row as a REFUSAL rather than a build. (a) is in ij1/overlay_labels.py's "
        "docstring: :88-92 forces showLabels true and ticks checkbox 0 on a colour or size change "
        "the user never asked for, and :99 rewrites the font on changes that are not the font's. "
        "(b) stays unmeasured and is not this row's to take -- the instrument that would see it is "
        "image_census's ovllab column (#173) and reading it is a Fiji launch. What the ruling rests "
        "on is :25-35: the precondition carries an overlay, so the measured arm binds the IMAGE's "
        "list, and that is the arm ADR 0007 section 6 left without the five properties :47-52 "
        "reads.]",
        "dialogItemChanged DOES run in macro mode — showDialog() takes the macro arm and calls "
        "dispose() (GenericDialog.java:1509-1510), which calls finalizeRecording(), which invokes the "
        "first DialogListener once (GenericDialog.java:1948, 1577-1580) — but every value it read "
        "back equalled the value already in place, so `changes` at :84-86 was false and the entire "
        "write block :87-111 (overlay.drawLabels, Analyzer.drawLabels...",
    ),   # OverlayLabels
    "Measure Overlay": (
        "identity arm",
        "the guarded write was skipped",
        "OverlayCommands.java:83",
        "Assert the other arm against ij1's source: an overlay element whose centroid falls inside "
        "the ROI (or no ROI at all, making roi0 null at :66-67 and stats null at :79) reaches :86 and "
        "appends a row, moving rt, rtn and rthead. No cell exists for it — OverlayCommands.java:83 "
        "read against ROI_X/ROI_Y=32,32 and the overlay's 4,4,8,8...",
        "The centroid-containment guard at :83 rejected the overlay's only element, so "
        "IJ.run(imp,\"Measure\",\"\") at :86 never ran and rt/rtn/rthead never moved. roi0 is the "
        "precondition's RECTANGLE (32,32,16,16), which isArea() so it survives :66-67; the overlay "
        "element is Roi(4,4,8,8), whose CENTROID stats give xCentroid/yCentroid ~8, and "
        "roi0.contains(8,8) is false because the two are disjoint by construction. img.roi is also...",
    ),   # OverlayCommands measure
    "Overlay Options...": (
        "the fork's other arm",
        "a checkbox read false",
        "RoiProperties.java:245-246; OverlayCommands.java:415",
        "ANSWERED by #173 for both writes, and both are unguarded. The pristine arm moves exactly "
        "two terms on both specimens (`docs/wayfinder/image-census.pristine.a.tsv`): "
        "`Analyzer.drawLabels` `1>0`, read by reflection because it is a private static with a "
        "setter and no getter; and the Overlay's own label state `lnb>lnB`, i.e. "
        "`getDrawBackgrounds()` false>true with "
        "`getDrawLabels`/`getDrawNames`/`getLabelColor`/`getLabelFont` all holding. With both "
        "writes pre-applied the row moves NOTHING (`image-census.armed.*.tsv`), which is what "
        "says they are unguarded. TWO THINGS FOLLOW. (1) `Analyzer.drawLabels` LEAKS PAST "
        "`reset()` — it is a static, and `reset()`'s `restorePrefs()` restores the in-memory "
        "`ijPrefs` Properties, not Java statics. All four launches read `1` on a control row "
        "before the walk and `0` on a sentinel after it, so a `img.drawlab` key would read `0` on "
        "the 178 rows that follow this one for a reason that is not theirs. #202 must extend "
        "`reset()` and not only `KEYS`. (2) The `apply=true` arm is STILL unmeasured, and it is "
        "the one arm of the nine #173 did not reach.",
        "Three real writes land, none of them in the 41 keys. RoiProperties:245 calls "
        "Analyzer.drawLabels(false), flipping a static whose default is true (Analyzer.java:19); "
        ":246 calls overlay.drawBackgrounds(true) on the image's live Overlay, whose default is "
        "false (Overlay.java:17) — and img.ovl's ovlStr() records only size and per-roi "
        "type:bounds, never the label flags, colour or font; and OverlayCommands:415 replaces the "
        "plugin's... [#148's refutation pass moved this from `instrument gap`: Precedence is "
        "wrong: kind 3 fits and beats kind 4. The \"Apply\" checkbox added at "
        "RoiProperties.java:166 is read at :237 and, under the macro options string "
        "\"path=<tmp>/o.tif\", getNextBoolean's macro arm returns false because the key \"apply\" "
        "is absent — a...] [MEASURED BY #173: the two writes named here are confirmed as cells, "
        "and the third (OverlayCommands:415) is not reached -- so the `why` is right that three "
        "writes are described and only two land under this options string. The kind and sub are "
        "LEFT AS #148 SET THEM: #173's data says nothing about which arm the `apply` checkbox "
        "chose, and re-opening a precedence call on an argument rather than a measurement is what "
        "this table exists to refuse. The unmeasured arm has its own ticket.]",
    ),   # OverlayCommands options
    "Find Maxima...": (
        "identity arm",
        "nothing of the kind to act on",
        "ij/plugin/filter/MaximumFinder.java:776-786 (:779 decides),698-699,765,506,587-606",
        "Assert the POINT_SELECTION arm on a specimen that actually has maxima — "
        "`xyCoordinates.addPoint` at :765, the `npoints<15 && getSize()<3` and `npoints==1` size "
        "rules at :781-784, and `imp.setRoi(points)` at :785 — against "
        "tools/find_maxima_reference.js, which was built for exactly this and whose specimens are "
        "non-degenerate...",
        "The row ran the whole search with prominence=10 and output=Point Selection (the recorded "
        "options say so) and both specimens yielded **zero** qualifying maxima, so `if (imp!=null && "
        "npoints>0)` at :779 was false and `imp.setRoi(points)` at :785 — the write that would have "
        "moved `img.roi` off `0:32,32,16,16` — never happened. Re-computing the harness's own "
        "specimen formulas confirms it: on a, `(4x+7y+11)%256` gives two local...",
    ),   # filter.MaximumFinder
    "Remove Outliers...": (
        "identity arm",
        "wrote back what was there",
        "ij/plugin/filter/RankFilters.java:582-588 (:583,:585 decide),513,122,127-133,160; "
        "ij/plugin/filter/PlugInFilterRunner.java:124-126",
        "Assert `filterLine`'s OUTLIERS branch against ij1 source on data that actually contains an "
        "outlier — both signs of `minMaxOutliersSign` (:254-255, i.e. Bright and Dark, and the "
        "inverted-LUT flip), the cheap `v*sign+threshold < max` pre-test at :583 that decides whether "
        "the median is computed at all, and the replacement at...",
        "The filter ran in full — radius 2 (21-point kernel, from `lastRadius[OUTLIERS]<=0 ? 2` at "
        ":122), threshold 50 and Bright (the sliders' own defaults, read back through "
        "`dialogItemChanged` when `dispose()` calls `finalizeRecording`) — and not one pixel "
        "qualified, so `values[]` held the input at every position and `writeLineToPixels` at :513 "
        "wrote the roi's bytes back byte-identical. `img.px` is the watched key that would have...",
    ),   # filter.RankFilters outliers
    "Reciprocal": (
        "identity arm",
        "the guarded write was skipped",
        "ij/plugin/filter/ImageMath.java:116-127 (:117 decides),121-127; "
        "ij/plugin/filter/PlugInFilterRunner.java:116-118,124-126",
        "Assert the 32-bit arm — the roi-bounded `value==0f ? NaN : 1f/value` loop at "
        "ImageMath:121-127, including that it walks `ip.getRoi()` and not the whole plane — against "
        "ij1 source on a purpose-built 32-bit float specimen, because no reference cell witnesses it. "
        "The refusal itself (non-32-bit sets `canceled` and moves nothing) is...",
        "`ImageMath:117` asks `ip.getBitDepth()!=32`; specimen a is 8-bit and specimen b 16-bit, so "
        "both set `canceled = true` and return at :118-119, and the roi loop at :121-127 that would "
        "write `1/v` (or NaN for v==0) through `ip.setf` never runs. `img.px` is the watched key that "
        "would have moved, and on a 32-bit input it would have moved for all 256 roi pixels. Not `the "
        "fork other arm`: the row reaches `IJ.setupDialog` (:475) and...",
    ),   # filter.ImageMath reciprocal
    "Abs": (
        "identity arm",
        "the guarded write was skipped",
        "ij/plugin/filter/ImageMath.java:130-135 (:131 decides),132-133; "
        "ij/process/ImageProcessor.java:2212; ij/process/ShortProcessor.java:612...",
        "Assert the taken arm — `ip.abs()` then `ip.resetMinAndMax()` at ImageMath:132-133 — against "
        "ij1 source on a 32-bit float specimen and on a signed-16-bit calibrated specimen, since the "
        "effect reference witnesses neither. Pair it with the refusal: a byte/unsigned-short input "
        "must set `canceled` and leave `img.px`, `img.dmin`...",
        "`ImageMath:131` asks `(ip instanceof FloatProcessor) || "
        "imp.getCalibration().isSigned16Bit()`; specimen a is an uncalibrated ByteProcessor and "
        "specimen b an uncalibrated unsigned ShortProcessor, so both take the `else canceled = true` "
        "arm at :135 and neither `ip.abs()` nor `ip.resetMinAndMax()` at :132-133 runs. `img.px` and "
        "`img.dmin`/`img.dmax` are the watched keys that would have moved — on b, `resetMinAndMax` "
        "would have...",
    ),   # filter.ImageMath abs
    "FFT Options...": (
        "the fork's other arm",
        "a checkbox read false",
        "FFT.java:51-56,506,515-516; GenericDialog.java:1347-1350",
        "READ AGAIN BY #324, WHICH TRANSCRIBED THE CLASS AND FOUND THE ARM THIS RULING WANTS MEASURED "
        "IS NOT THE ONE THAT BLOCKS: the row refuses in PyFiji before either arm, on GridBagLayout's "
        "column-growth pass, because every widget of this dialog is gridwidth 2 and none of its "
        "fields is a label/field pair (ij1/fft.py's header, ij1/generic_dialog.py:604-619). So the "
        "prescription stands but its priority is second — the mechanism has to land before a "
        "measured `do path=` cell can be compared to anything. Still worth taking: re-drive through "
        "#155's machinery with `do path=<tmp>/o.tif` (and separately `raw`, `fourier`, `complex`, "
        "`reuse`) and record that cell; macro-fork.tsv already tiers this row `checkbox` / `one arm "
        "of two` with sites at FFT.showDialog:497-506. What #324 did close is the *empty* half: the "
        "macro arm is transcribed and reproduces this cell, since GenericDialog.show_dialog returns "
        "at :1509-1512 before it lays anything out. tests/test_fft.py asserts both halves.",
        "With Macro.getOptions() non-null every checkbox is read from the options string, which "
        "carries only `path=`, so getNextBoolean returns false (GenericDialog.java:1347-1350); "
        "`iDoFFT` is false at FFT.java:516 and run() returns at :56 without transforming anything. "
        "The ticked arm sets arg=\"fft\" and runs doForwardTransform, opening an \"FFT of ...\" window — "
        "nimg, titles, nwin and front all move. Both `!IJ.isMacro()` guards...",
    ),   # FFT options
    "Set Measurements...": (
        "instrument gap",
        "unwatched subsystem",
        "Analyzer.java:242-244 (the product write into systemMeasurements), :246 (rt.reset() "
        "skipped — IJ.java:639-641), :248 (the line that decides: old==new on any arm that "
        "re-ticks the current...",
        "ANSWERED BY #174: `meas` in `docs/wayfinder/options-census.pristine.a.tsv` reads "
        "`m=19/p=3/ri=0/rt=/rtgt=0>m=0/p=3/ri=0/rt=None/rtgt=0`, so TWO fields move on the bare "
        "arm — systemMeasurements 19>0 and redirectTitle empty>None. isRedirectImage() is "
        "`redirectTarget != 0` (Analyzer.java:313-315) rather than a question about windows, and "
        "the armed arm moves it 0>1 with `redirect=second`. reset() must restore all four plus "
        "drawLabels, which is #173's term on this same class...",
        "This row's product is `systemMeasurements` — a private static that no watched key reads "
        "(the `measurements` preference is only written by Analyzer.savePreferences at exit, so "
        "`prefs` cannot see it either), and on drive a it really changed, from AREA|MEAN|MIN_MAX "
        "to 0, which #155's recorded strings witness directly (a: \"area mean min redirect=None "
        "decimal=3\", b: \" redirect=None decimal=3\"). The keys that WERE watching —... "
        "[citation corrected by the refutation pass: Lens A survives: I traced the drive-a path "
        "and no watched key moves. :246's !IJ.isResultsWindow() is false (IJ.java:639-641 — "
        "textPanel!=null because the...] [MEASURED BY #174: the drive-a change is confirmed by "
        "reflection, and the recorded string this ruling quotes is the IDENTITY arm rather than a "
        "second reading — AREA+MEAN+MIN_MAX is 19, which is this desktop's own "
        "systemMeasurements, so :248's old==new holds for `area mean min`. The armed arm adds "
        "`perimeter` and reads m=19>147, p=3>5. `meas` leaks past reset() and would publish the "
        "walk's history on the 72 rows after 351.]",
    ),   # filter.Analyzer set
    "Set Scale...": (
        "identity arm",
        "wrote back what was there",
        "ScaleDialog.java:92-96 and :109-112",
        "Assert the other arm against source, since no cell exists for it: `distance=16 known=4 "
        "unit=cm` fails :92 and takes :98-107 (IJ.macroRunning() makes the scaleChanged term moot), "
        "giving pixelWidth=0.25 and unit=cm, so :109 fires and img.cal moves. The port's test owes "
        "(a) this arm leaving the Calibration value-identical AND...",
        "img.cal's pixelWidth/pixelHeight/pixelDepth/getUnit() terms were watching. The dialog's "
        "Known distance default is 0 (the image is uncalibrated, so :50-62 is skipped and only "
        "`measured` is filled from the RECTANGLE roi's 16-pixel side — hence the recorded "
        "\"distance=16 known=0 unit=pixel\"), so :92's `known<=0.0` sends the row into the reset arm, "
        "which writes 1.0/1.0/1.0 and \"pixel\" onto a Calibration that already holds exactly...",
    ),   # filter.ScaleDialog
    "Calibrate...": (
        "identity arm",
        "the guarded write was skipped",
        "Calibrator.java:193 and :195 (the in-place writes on the image's live Calibration — "
        "ImagePlus.java:2729-2740), :196 (the line that decides: !cal.equals(calOrig) is false), :197 "
        "(the skipped...",
        "Assert the other arm against source, since no cell exists for it: with `function=[Straight "
        "Line]` and x/y text, Calibrator.java:151-171 fits and Calibration.java:273-278 stores "
        "function!=NONE, so :195 fires and img.cal's getFunction() term moves. The port's test owes "
        "(a) the None arm leaving getCalibration() value-identical AND...",
        "img.cal carries `getFunction()`, so it was watching exactly the value this command exists to "
        "write. choiceIndex is 0 (\"function=None\" is the recorded default, and no `function=` key is "
        "in the options), so :192's setFunction(NONE,...) falls into Calibration.java:269-270's "
        "disableDensityCalibration on an image whose function is already NONE with null coefficients, "
        "and :194's setValueUnit writes back the same \"Gray Value\" that... [citation corrected by the "
        "refutation pass: The kind is right but every Calibrator line number is wrong and the line "
        "that DECIDES is not cited. Actual source: :193...]",
    ),   # filter.Calibrator
    # #177/#187: labelled `sampling race` in empty-cells.tsv before #177 proved `IJ.showMessage` is
    # visible (`state=0/1/0`, `isShowing() == true`) and went unanswered only because the dismisser
    # thread parked at corpus row 340 (`Measure...` -> `JFileChooser` -> `Window.doDispose`).
    "Select Next Lane": (
        "instrument gap",
        "sampling race",
        "GelAnalyzer.java:87-91,124-127; IJ.java:804-813",
        "#163. Re-drive the six Analyze > Gels rows in a fresh JVM, once with `Select First Lane` "
        "immediately preceding and once without, and adopt the drive cell (`dlg=MessageDialog[Gel "
        "Analyzer]`) as this row's evidence. #163 must also correct its own attribution while doing "
        "it: `recorded_defaults.CONTROL_MISSES` says the class \"keeps...",
        "The term that would have moved is `dlg`: :87-91 zeroes nLanes because reset() hands the row "
        "a freshly reopened specimen whose ImagePlus ID cannot equal saveID (ImagePlus.setID:166-168 "
        "only ever decrements), so :124-127 refuses through IJ.showMessage, which puts up a modal "
        "MessageDialog (IJ.java:811) that the harness's daemon dismisser clicked away. The reference "
        "cell carries no dlg term, yet #155's re-drive of this row with... [#148's refutation pass "
        "moved this from `run-order artefact`: Two of the ruling's factual claims check out: "
        "ImagePlus.java:166-167 is `ID = --currentID` from a -1 seed (:77) so a freshly reopened "
        "specimen can never carry the previous row's saveID, command_effects.js:1332-1338 reopens the "
        "specimen with IJ.openImage every...]",
    ),   # GelAnalyzer next
    # #177/#187: unanswered by the dead-dismisser park at row 340, not a sampling race.
    "Plot Lanes": (
        "instrument gap",
        "sampling race",
        "GelAnalyzer.java:87-91,124-127; IJ.java:811",
        "#163, with `Select Next Lane`: re-drive the Gels rows in a fresh JVM in both orders and "
        "adopt the drive cell. The ticket must also state which branch the cell describes — a build "
        "that transcribes :133-138 (plotLanes) cannot be asserted against a cell produced by "
        ":124-127, so the row needs either the refusal cell...",
        "`dlg` is the term that would have moved: the row never reaches its own arm at :133-138 "
        "because :87-91 zeroes nLanes on the freshly reopened specimen and :124-127 refuses with a "
        "modal MessageDialog. The empty cell is its own proof of that branch — had nLanes been non- "
        "zero, plotLanes:381-391 would have opened a Plots window and set the toolbar's colour and "
        "tool, moving nimg, nwin, titles, front, fg and tool at once. #155's... [#148's refutation "
        "pass moved this from `run-order artefact`: The path is read correctly -- :87-91 zeroes "
        "nLanes on the fresh ImagePlus, :124-127 refuses, and :133-138 is never entered, so the "
        "counterfactual the ruling offers (plotLanes at :361-395 would show a Plots window at :381 "
        "and move nimg/nwin/titles/front, plus...]",
    ),   # GelAnalyzer plot
    # #177/#187: unanswered by the dead-dismisser park at row 340, not a sampling race.
    "Re-plot Lanes": (
        "instrument gap",
        "sampling race",
        "GelAnalyzer.java:93-97; GelAnalyzer.java:382; IJ.java:811",
        "#163, with the other three Gels rows: adopt the drive cell. Concretely for this row the "
        "ticket must reach :98-99, which needs a precondition where a plot already happened in the "
        "same JVM (saveNLanes>0 and gel still open) — a re-drive of `Select First Lane` + `Plot "
        "Lanes` + `Re-plot Lanes` without a teardown between them...",
        "`dlg` again: :94 finds saveNLanes==0 — plotLanes:382 is its only writer and no row in this "
        "population reaches plotLanes — so :95 shows the modal \"data needed to re-plot the lanes is "
        "not available\" MessageDialog and returns before nLanes=saveNLanes and plotLanes(gel,true) at "
        ":98-99. The reference cell is `-` while #155's re-drive of the same row with the same "
        "options string recorded `dlg=MessageDialog[Gel Analyzer]` on both... [#148's refutation pass "
        "moved this from `run-order artefact`: The source reading holds: saveNLanes is written only "
        "at :211 (to 0) and :382 (inside plotLanes, never reached), so :94 is true and :95 shows the "
        "modal message before :98-99 can run -- and the cited :382 is indeed its only non-zero "
        "writer. The kind does not...]",
    ),   # GelAnalyzer replot
    "Reset": (
        "instrument gap",
        "unwatched subsystem",
        "GelAnalyzer.java:66-70; ImageCanvas.java:1529-1535; ImagePlus.java:456-468",
        "Assert the other arm from source, since no cell exists for it: with the gel image still open "
        "— `Select First Lane` then `Reset` with no teardown between — :66-70 clears THAT image's "
        "overlay through ImageCanvas:1529-1535, so PyFiji's Reset must move img.ovl from the lane "
        "overlay to none and repaint. The ticket must (a)...",
        "img.ovl is the watched key that would have moved: :68's `ic.setDisplayList(null)` is "
        "ImageCanvas:1529-1535, whose null arm calls `imp.setOverlay(null)` on the gel image. The "
        "write was skipped because `gel` is the previous row's specimen, which "
        "reset()/closeEverything closed — ImagePlus.hide:456-468 nulls `win`, so getCanvas() at :67 "
        "returns the null flatteningCanvas and gel.draw() at :69 is a no-op "
        "(ImagePlus.java:286-288)... [#148's refutation pass moved this from `identity arm`: The "
        "named key is wrong, which is the whole basis of the kind. img.ovl is read as ovlStr(imp) at "
        "tools/command_effects.js:1026 where imp is WindowManager.getCurrentImage() (:938) -- the "
        "freshly reopened specimen. `gel` is the PREVIOUS row's ImagePlus (set at...]",
    ),   # GelAnalyzer reset
    # #177/#187: unanswered by the dead-dismisser park at row 340, not a sampling race.
    "Label Peaks": (
        "instrument gap",
        "sampling race",
        "GelAnalyzer.java:79-85,124-127; IJ.java:811",
        "#163: adopt the drive cell, and record WHICH message the dialog carried — the drive's `dlg=` "
        "term names only the class and title, so it cannot tell :81 from :125, and a PyFiji port of "
        "labelPeaks() would pass either. The instrument owes a message-text term (or a `log` "
        "redirect) for MessageDialog before this row can be asserted...",
        "`dlg` is the term. plotsCanvas is assigned only at :393, inside plotLanes, which no row in "
        "this population reaches, so :79's `plotsCanvas!=null` is false, the label arm at :80-84 is "
        "skipped entirely and the row falls through to the generic refusal at :124-127 — a modal "
        "MessageDialog. Both arms end in a dialog anyway (:81 would show \"There are no peak area "
        "measurements.\"), so no watched key can separate them. The reference... [#148's refutation "
        "pass moved this from `run-order artefact`: The branch reading is right (plotsCanvas is "
        "written only at GelAnalyzer.java:393/:395 inside plotLanes, so :79's guard is false and the "
        "row falls through :87-91, past the rectangle gate at :108-112 that the precondition "
        "satisfies, to the refusal at :124-127...]",
    ),   # GelAnalyzer label
    "Run...": (
        "run-order artefact",
        "a first invocation differs from a later one",
        "ij/plugin/Macro_Runner.java:33-39,151; ij/io/OpenDialog.java:38-41,46",
        "#155 re-drive: point `path=` at a one-line .ijm (print + newImage) and record the click "
        "arm's cell, which is where every effect of this row lives. Correct macro-fork.tsv at the "
        "same time: its reference_arm `open-dialog=cancelled` is read off OpenDialog.java:64-77, the "
        "three-argument constructor, and does not hold for this...",
        "The row's entire effect is \"run whatever macro the operator picked\", and the chooser at "
        "Macro_Runner.java:34 was not answered by an operator: OpenDialog's two-argument constructor "
        "falls back to the harness's own options term at OpenDialog.java:41, so no file dialog ever "
        "showed and the file handed to :39 was the reference's 224-byte o.tif — I ran that "
        "constructor under `path=<tmp>/o.tif` on a Run$_ thread and it returned... [#148's refutation "
        "pass moved this from `the fork's other arm`: Lens A, and I measured it. The ruling stops at "
        "the chooser and never follows the file it admits was handed to :39. With path=<tmp>/o.tif "
        "the OpenDialog does return o.tif (OpenDialog.java:37-41, verified), and Macro_Runner.java:39 "
        "then calls runMacroFile...]",
    ),   # Macro_Runner
    "Startup Macros...": (
        "instrument gap",
        "unwatched subsystem",
        "ij/plugin/Commands.java:46-47,154-163,167; ij/io/Opener.java:86,139-141; "
        "ij/plugin/frame/Editor.java:135",
        "#172: measured as `...DefaultLegacyEditor$1[New_.ijm]>...[StartupMacros.fiji.ijm]`, and "
        "the TITLE CHANGE is the whole cell -- `Text Window` opened that editor 372 rows earlier "
        "and the reset cannot close it, so this row's before-value is row 4's residue. The "
        ".txt/.ijm pin this discharge asked for is unnecessary: the measured title is "
        "StartupMacros.fiji.ijm, which is :161-163 resolving and :154-159 missing, said by a "
        "launch instead of by a folder listing. And the one thing #172 refused: with the editor "
        "DISPOSED first this row leaves a dirty untitled buffer instead of opening its file, so "
        "extending the reset to reach the Script Editor would put row 4's residue into this cell "
        "rather than removing it. #202 lands the key.",
        "Commands.java:46-47 dispatches to openStartupMacros(); the install's macros folder holds "
        "only StartupMacros.fiji.ijm, so :154-159 both miss and :161-163 resolves the path, and :167 "
        "calls IJ.open. In bare ij1 that lands on Opener.java:139-141 (`new Editor(path); "
        "ed.open(...)`) and Editor.java:135 would make `wins` read `Results|StartupMacros.fiji.ijm`; "
        "ij1-patcher inserts `if (isText($1) && IJ._hooks.openInEditor($1)) return;`...",
    ),   # Commands startup
    "Add Shortcut... ": (
        "instrument gap",
        "unwatched subsystem",
        "ij/plugin/Hotkeys.java:14-15,37,41,63,71-74; ij/Menus.java:1482-1483,1520-1524,1684-1691",
        "#163. Re-drive this row three ways in a controlled order in a fresh JVM — first invocation "
        "alone, second invocation, and after another row has installed a shortcut — and record the "
        "cell for each; that settles whether pass b took `Menus:1482`'s COMMAND_IN_USE arm (in which "
        "case the instrument missed a modal...",
        "`Hotkeys.command`/`shortcut` are statics (:14-15) that are the *dialog defaults* on the next "
        "invocation (:41), and `Menus.pluginsTable`/`shortcuts`/`pluginsPrefs` accumulate across rows "
        "— none of which reset() restores; so the very first guard in `Menus.installPlugin` (:1482 "
        "`if (commandInUse(command)) return COMMAND_IN_USE`) flips on a second invocation and "
        "`Hotkeys:74`'s `IJ.showMessage` puts a modal `MessageDialog` on... [#148's refutation pass "
        "moved this from `run-order artefact`: The ruling's own mechanism is refuted by the reference "
        "it cites. It argues the cell depends on run order because pass b hits "
        "Menus.installPlugin:1482 COMMAND_IN_USE and Hotkeys:74 puts a modal MessageDialog on screen "
        "-- but neither pass recorded a dlg= term...]",
    ),   # Hotkeys install
    "Remove Shortcut...": (
        "instrument gap",
        "unwatched subsystem",
        "ij/Menus.java:1529-1543 (:1534 decides),1684-1691,603,633; "
        "ij/plugin/Hotkeys.java:89-92,96-105,112-117,121-124",
        "ANSWERED BY #174, and the population question with it: this row is outcome=OK and the "
        "census drives it directly, so nothing had to widen past NO INSTRUMENT. `shortcuts` in "
        "`docs/wayfinder/options-census.pristine.a.tsv` reads `n=4>n=3` and the armed arm's "
        "`remove ` reads `n=4>n=0`, so both arms are measured. The term is `Menus.pluginsPrefs` "
        "itself and not the plugin keys, because savePreferences only writes them at exit — and "
        "reset() must refill the Vector IN PLACE, since savePreferences and installPlugins both "
        "close over that object...",
        "The measuring machine's IJ_Prefs already carries three installed shortcuts "
        "(`plugin00..02` = `*Z Project...[u]`, `*Tile[J]`, `*PNG...[0]`, per "
        "docs/wayfinder/ij-prefs-audit.md:31-33), installed at startup by `Menus.installPlugins` "
        "(:603,633), so `getShortcuts()` is non-null and the `IJ.showMessage(\"No shortcuts "
        "found.\")` arm at Hotkeys:90-92 is never taken; the \"Remove all 3\" checkbox reads "
        "FALSE in macro mode, so one... [CORRECTED BY #174, twice, and both corrections are about "
        "which entry. There are FOUR installed shortcuts and not three: plugin03 is `h,\"*recent "
        "commands[9]\",fiji.util.Recent_Commands`, which Fiji installs and stock ij1 does not, "
        "and the citation above reads three of the four lines ij-prefs-audit.md has (:31-34, not "
        ":31-33). And the entry removed is NOT the Vector's first: getNextChoice() returns the "
        "Choice's selected item, java.awt.Choice.select(\"\") is a no-op for an absent item, and "
        "getShortcuts() sorts CASE_INSENSITIVE_ORDER (Hotkeys.java:182-196) — so index 0 is "
        "`*PNG...` and plugin02 is what goes. Same count, different entry, and only the measured "
        "mechanism predicts which.]",
    ),   # Hotkeys remove
    "Control Panel...": (
        "instrument gap",
        "unwatched subsystem",
        "ControlPanel.java:73-82,715,738,953; WindowManager.java:221-231",
        "#172: measured as `unreg=...>...|javax.swing.JFrame[Control Panel]`, and again on a "
        "SECOND invocation -- ControlPanel is nobody's singleton (:715 builds a new JFrame per "
        "call), so this is the only one of the six whose cell is not first-invocation-only, and "
        "it is why the census is a LIST rather than a set. `sub` corrected from `unwatched "
        "channel`: the cause is a window no key watches, which is `Text Window`'s cause and not "
        "a channel. #202 lands the key. The `.Control_Panel.@Main` half of this discharge is "
        "untouched and still owed.",
        "run() -> load() (:64-66,:73-82) builds the whole menu tree and opens a real Swing window: "
        "`pFrame=new JFrame(title)` (:715) shown by setVisible() (:738). The keys that would have "
        "moved are `wins` and `nwin`, but both read WindowManager's nonImageList "
        "(WindowManager.java:221-231) and ControlPanel never calls WindowManager.addWindow — its only "
        "WindowManager call is setWindow (:953), which writes the unwatched...",
    ),   # ControlPanel
    "Search...": (
        "the fork's other arm",
        "a dialog default accepted",
        "macros/Search.txt:24,33-34,38-39; SimpleCommands.java:116",
        "Drive the row with _=<text> search=Macros through IJ.run and commit the resulting log/wins "
        "cell as the other arm. Two riders: searchArg is not a run-order hazard — pass b re-enters "
        "with \"[aborted]\" (Macro_Runner.java:173) and split(\"[aborted]\",\"|\") has length 1, not 4, so "
        "Search.txt:13's guard leaves every default alone — and...",
        "SimpleCommands:116 hands the macro searchArg (null, so \"\" at Macro_Runner.java:71), "
        "Search.txt:24's string field therefore defaults to \"\" and the harness's options carry no _= "
        "key, and :38-39 exits before any directory is walked — so print() at :90-91 and :99, the "
        "only thing this row can put into a watched key (log, plus the Log window in wins), never "
        "runs. The other arm, the same door with a non-empty search string, writes...",
    ),   # SimpleCommands search
    "Reset...": (
        "the fork's other arm",
        "a dialog default accepted",
        "SimpleCommands.java:73-81; GenericDialog.java:1407-1415",
        "Drive this row twice more through the same door — reset=Clipboard and reset=[Undo Buffer] — "
        "and commit the two cells (clip and undo respectively); the static choiceIndex (:18, :76) "
        "needs no reset because with no reset= key the write is idempotent at 0. Then assert the "
        "taken arm's own second arm from source: on a locked image...",
        "With no reset= key in the options string, getNextChoiceIndex re-selects the dialog's own "
        "default item and returns 0 (GenericDialog:1411-1415), so :78 takes unlock(); the other two "
        "arms are not empty — case 1 clears the watched clip (ImagePlus.resetClipboard, "
        "clip=16x16:...>none) and case 2 clears the watched undo (Undo.setup(NOTHING,null), undo=1>0, "
        "the same move Display LUTs records). #147 read this row as an identity arm...",
    ),   # SimpleCommands reset
    "Macro": (
        "instrument gap",
        "unwatched subsystem",
        "ij/plugin/NewPlugin.java:33-35,66-68,71-74,83-86,88,99-100; "
        "ij/plugin/frame/Editor.java:133-135,340; ij/WindowManager.java:221-231,294-301; "
        "ij1-patcher-1.2.6.jar...",
        "#172: measured as `...[StartupMacros.fiji.ijm]>...[New_.ijm]` in this reference's own "
        "row order, so the cell arrives -- and its before-value is row 376's residue, which "
        "makes it a reading of the walk as much as of the click. The NewPlugin.java:88 residue "
        "this discharge asked to settle IS SETTLED, and the answer is the opposite of the "
        "premise: :88 never runs. ij1-patcher replaces NewPlugin.createMacro's whole body, and "
        "its `.ijm` arm returns before `new Editor(...)`; a 2 ms sampler over every call of both "
        "arms never saw `wins` non-empty, and the six sibling NewPlugin rows whose name is NOT "
        ".ijm after the patcher's .txt rewrite all do register -- Script.js, My_Plugin.java, "
        "Filter_Plugin.java, Plugin_Frame.java, Prototype_Tool.java and Untitled, nine of nine "
        "explained by one rewritten method body. window_census.py --check holds that join. #202 "
        "lands the key.",
        "NewPlugin.java:33-35 takes the MACRO arm (name=\"Macro.ijm\"), :66-68 reaches no dialog, "
        ":83-86 adds RUN_BAR and INSTALL_BUTTON, and :100 is the ed.create(name,text) call "
        "ij1-patcher replaces with `if (name.endsWith(\".ijm\") && IJ._hooks.createInEditor(name,text)) "
        "return;`. `wins` is the key that would have moved — Editor.java:135's "
        "WindowManager.addWindow is the only line that feeds it (WindowManager.java:221-231) — and "
        "Fiji's... [citation corrected by the refutation pass: Lens A, same defect. The ruling says "
        "\"Editor.java:135's WindowManager.addWindow is the only line that feeds it\" and then treats "
        ":100 as the patched site — but...]"
        "[CORRECTED BY #172: it does not register. ij1-patcher replaces NewPlugin.createMacro's "
        "body and its .ijm arm returns before the constructor, so Editor.java:135 is never "
        "reached; a 2 ms sampler over the whole call never saw `wins` non-empty, and the six "
        "sibling rows whose name is not .ijm after the patcher's .txt rewrite all do register.]",
    ),   # NewPlugin macro
    "Macro Tool": (
        "run-order artefact",
        "a singleton window already open",
        "ij/plugin/NewPlugin.java:36-38,66-68,71-74,88,89-90,99-100; "
        "ij/plugin/frame/Editor.java:133-135,334-338,340; ij/WindowManager.java:221-231,294-301; "
        "ij1-patcher-1.2.6.jar...",
        "#172 MEASURED THAT THE TERM DOES NOT DISCHARGE THIS ROW, which is why the kind moved. "
        "Driven in this reference's own row order with the census live it still reads `-`: "
        "`Macro` ran at 400 and left the Script Editor's selected tab titled New_.ijm, which is "
        "what this row's tab is titled too. From a clean precondition it reads `...[*New_.ijm]` "
        "-- the Script Editor's modified-buffer star, earned by the 615-byte template -- so the "
        "discrimination exists and is ONE CHARACTER wide. Getting it needs the editor closed "
        "between rows, and #172 refused that: a disposed Script Editor makes `Startup Macros...` "
        "stop opening its file. `kind` corrected from `instrument gap` because with the gap "
        "closed this cell is still empty and the cause that survives is the shared window; the "
        "template assertion this discharge asked for is still owed and is now the row's only "
        "route.",
        "NewPlugin.java:36-38 takes the TEMPLATE arm (name=\"Circle_Tool.txt\"), :89-90 reads the "
        "615-byte template out of ij-1.54p.jar's macros/Circle_Tool.txt, and :100 hands it to the "
        "call ij1-patcher replaces — the replacement rewrites \".txt\" to \".ijm\" so createInEditor "
        "fires here too. `wins` would have moved through Editor.java:135, the only feeder of "
        "WindowManager.getNonImageTitles() (:221-231); the Script Editor buffer that got... [citation "
        "corrected by the refutation pass: Lens A, same defect: NewPlugin.java:88 constructs the "
        "Editor before :100, and Editor.java:133-135 registers it in nonImageList at construction...]"
        "[CORRECTED BY #172: it does not register. ij1-patcher replaces NewPlugin.createMacro's "
        "body and its .ijm arm returns before the constructor, so Editor.java:135 is never "
        "reached; a 2 ms sampler over the whole call never saw `wins` non-empty, and the six "
        "sibling rows whose name is not .ijm after the patcher's .txt rewrite all do register.]",
    ),   # NewPlugin macro-tool
    "Help": (
        "instrument gap",
        "outside the JVM",
        "BrowserLauncher.java:60-65, BrowserLauncher.java:91-95, BrowserLauncher.java:98-100",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. The URL is the fidelity claim and it is the arg "
        "column already (BrowserLauncher.java:92), asserted port-side under #158, not this row's "
        "cell — the URL string is the fidelity claim worth asserting. #158 BUILT IT AND THE DOOR IS "
        "NOT ONE: these 5 leave through Runtime.exec and Show Folder's 7 through Desktop.open, "
        "and this row WAITS — :98-100 blocks, ~150 ms measured, which is this cell's own ms_b. So "
        "the no-wait property asked for here is this row's opposite; the vector is the assertion "
        "and the wait discipline is read off the arm (ij1/outside.py).",
        "run() passes the non-empty URL straight to openURL (:64), whose Windows arm builds \"rundll32 "
        "url.dll,FileProtocolHandler <url>\" and calls Runtime.getRuntime().exec (:91-95), then "
        "waitFor/exitValue (:98-100) — the whole effect is a child process and the browser it starts. "
        "Nothing in the 41 keys covers a process; the guard at :61 cannot have short-circuited it "
        "because the static 'error' field is declared at :56 and never...",
    ),   # BrowserLauncher https://docs.openmicroscopy.org/latest/bio-formats/users/index.html
    "Main Window [enter]": (
        "instrument gap",
        "outside the JVM",
        "WindowOrganizer.java:15-16,165-169; ImageJ.java:674-683",
        "#172 REFUSED THE ORDERING KEY THIS DISCHARGE ASKED FOR, BY MEASUREMENT. With the "
        "specimen genuinely active and the main window genuinely behind it, this row was driven "
        "twice and `Show All` twice, in both arms, and every one of getActiveWindow(), "
        "getFocusedWindow(), per-window isVisible/isShowing/isActive/isFocused, the getWindows() "
        "array's length and its ORDER read identically before and after -- the focus_before and "
        "focus_after columns of docs/wayfinder/window-census.order.tsv and .reset.tsv. The array "
        "is CREATION order, not z-order: over 22 windows in one launch no index ever permuted "
        "and every new window appended at the end. So ij.toFront() is a request to the native "
        "window manager and no in-JVM accessor reports the answer, which is `sub` = outside the "
        "JVM, the same category as BrowserLauncher's five rows. The claim that one term also "
        "gives `Show All`, `Cascade` and `Tile` cells is refuted for Show All in a row of the "
        "same table. [#204 PRICED THE SIXTH DOOR AND DECLINED IT, AND THIS ROW IS THE WHOLE "
        "REASON IT WOULD HAVE EXISTED. A `toFront` entry in outside_jvm.DOORS admits 41 rows to "
        "buy this one: ten of the 41 have an empty cell and nine of those ten are empty for a "
        "cause this table already names, so the door's product is agreement on a row the reading "
        "already got right, and it costs six new QUERY_FOUND names whose cells are FULL. "
        "docs/wayfinder/the-sixth-door.tsv is the population and `outside_jvm.py --raises` is "
        "the price. What the question became instead is a native z-order reading, kept as a "
        "SECOND TABLE the way #176 kept samples-cache.tsv rather than as a 43rd key -- one "
        "desktop-locked launch reaching this row, Show All, Cascade and Tile together, and this "
        "cell stays empty when it lands.]",
        "arg \"imagej\" takes the :15-16 arm straight into showImageJ, whose entire body is "
        "`ij.toFront()` on a non-null IJ.getInstance() (:166-168), and the main window really was "
        "behind the specimen — the precondition ends with `imp.getWindow().toFront()`. The raise is "
        "real work no key records: `front` is WindowManager.getCurrentImage(), which toFront does not "
        "touch, `wins`/`nwin` read nonImageList membership rather than z-order, and...",
    ),   # WindowOrganizer imagej
    "ImageJ Website...": (
        "instrument gap",
        "outside the JVM",
        "BrowserLauncher.java:62-63, BrowserLauncher.java:91-95",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. The IJ.URL2 substitution at :62-63 is what this row "
        "turns on, and it is read from source rather than from a spawn — it "
        "proves the default IJ.URL2 substitution at :62-63 happened. #158's launcher asserts that "
        "same vector in PyFiji. Until then the row closes on source, with the kind recorded in "
        "tools/empty_cells.py.",
        "The empty argument takes the default arm — theURL = IJ.URL2 (:62-63) — and then the Windows "
        "exec of rundll32 (:91-95) spawns the system browser; the substantive work is a child process "
        "no watched key spans. dlg would have moved only on the Linux 'Could not find a browser' arm "
        "(:118), which is unreachable here, and an IOException would have shown as THREW instead of "
        "an empty cell.",
    ),   # BrowserLauncher
    "Dev. Resources...": (
        "instrument gap",
        "outside the JVM",
        "BrowserLauncher.java:60-65, BrowserLauncher.java:91-100",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. The URL is the arg column. #158 BUILT IT: PyFiji asserts "
        "that vector, and the wait is ij1's own (:98-100) rather than the no-wait this line asked "
        "for — the evidence column below said so already. Record the kind and the reason in "
        "tools/empty_cells.py so this row is not closed on a blank.",
        "The URL argument is non-empty so :62-63 is skipped and openURL's Windows arm execs rundll32 "
        "and waits for it (:91-100); the browser it opens is outside the JVM and outside the 41 keys. "
        "The only keys within reach are dlg/log on the Linux and error arms, none of which runs on "
        "this desktop.",
    ),   # BrowserLauncher http://imagej.net/ij/developer/index.html
    "Macro Functions...": (
        "instrument gap",
        "outside the JVM",
        "BrowserLauncher.java:60-65, BrowserLauncher.java:91-100",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. The URL is the arg column. #158 owns the port- "
        "side launcher and asserts the vector without launching a browser. empty_cells.py carries the "
        "kind.",
        "Same door as the other four: run() -> openURL -> Runtime.getRuntime().exec of rundll32 with "
        "the URL, then waitFor (:91-100). The work is a spawned process; no watched key — not front, "
        "not wins, not prefs — can observe it, and the empty cell only tells us exec did not throw.",
    ),   # BrowserLauncher https://wsr.imagej.net/developer/macro/functions.html
    "Update ImageJ...": (
        "never measured",
        "deliberately excluded",
        "ImageJ_Updater.java:16-19, ImageJ_Updater.java:78-82",
        "Record the exclusion reason as data in tools/empty_cells.py "
        "(tools/command_effects.js:352-353) so the placeholder is not read as a measured blank; note "
        "that the same class at arg=menus IS measured, so the exclusion is keyed on the argument, not "
        "the class. Any build ticket asserts against ImageJ_Updater.java:78-82 in a sandbox...",
        "No cell exists: at the empty argument run() skips the 'menus' arm (:16-19) and walks the "
        "update path that ends in Prefs.savePreferences(), saveJar over the running ij-1.54p.jar and "
        "System.exit(0) (:78-82), so the harness excluded it. Nothing about this is a no-op — the JVM "
        "and the jar the whole reference rests on would be gone, which no watched key would survive "
        "to report.",
    ),   # ImageJ_Updater
    "Release Notes...": (
        "instrument gap",
        "outside the JVM",
        "BrowserLauncher.java:60-65, BrowserLauncher.java:91-100",
        "#156 ANSWERED IT AND REFUSED THE CAPTURE: a SecurityManager sees checkExec(cmd=rundll32) and AWTPermission showWindowWithoutWarningBanner, so the JVM's only hook names the door and never the destination, and a process census misses Desktop.open on an already-open folder entirely. The URL is the arg column. #158 BUILT IT, as two doors "
        "rather than one launcher: PyFiji asserts the argument vector plus the wait ij1 actually "
        "takes (:98-100), not the no-wait this line asked for. tools/empty_cells.py "
        "records the kind so the blank is never taken as evidence of inertness.",
        "run() forwards the URL to openURL, whose Windows arm spawns rundll32 (:91-95) and blocks on "
        "it (:98-100); the browser window that results is outside the JVM entirely. dlg/log would "
        "have moved on the error arms only, and the static 'error' guard at :56/:61 is never set, so "
        "nothing suppressed the work.",
    ),   # BrowserLauncher https://wsr.imagej.net/notes.html
    "Refresh Menus": (
        "instrument gap",
        "unwatched subsystem",
        "ij/plugin/ImageJ_Updater.java:17-19,183-190; ij/Menus.java:1705-1713",
        "ANSWERED BY #175, and the `MN_GETHMENU` read this discharge asked for is NOT NEEDED. "
        "AWT builds the native HMENU FROM the `java.awt.MenuBar` (Menus.java:859), so the "
        "native side cannot carry a label the Java side lacks: the label-path digest is a "
        "walk over getMenuCount()/getMenu(i)/getItem(j).getLabel() inside the harness's own "
        "launch, with no Win32 and no desktop lock, and `menu_census.py --check` joins it to "
        "the eight top-level items `tools/native_menubar.py` already measured off the real "
        "HMENU. The second half of the discharge is CONFIRMED and worse than it reads: "
        "nothing re-adds the SciJava rows, because ij1-patcher's `runAfterRefreshMenus()` "
        "iterates `LegacyPostRefreshMenus` plugins and no jar of the 548 in this install "
        "declares one. So the row is destructive and answers OK — `menubar` 8/108/1144 — "
        "8/95/1018 (126 leaves and 13 submenus gone), `cmds` 917 — 812 (105 commands gone "
        "until restart), and `winmenu` 10 — 6, which drops the OPEN IMAGES from the Window "
        "menu. Two design facts a key must have: record ij1's two counts plus a digest that "
        "EXCLUDES the Window menu, because ij1 writes each open image's size into that label "
        "and a whole-bar digest is therefore specimen-dependent by construction (`menubar` "
        "differs across specimens and `menubarx` does not); and leave this row where it is, "
        "at index 421 of 424, where its six leaking terms reach two cells.",
        "ImageJ_Updater.java:17-19 takes the `menus` early return into updateMenus(), which "
        "at :189 calls Menus.updateImageJMenus(): :1706 drops the jar/macro caches, :1708 "
        "rebuilds the entire menu bar, :1710 re-installs the startup macro set (writing the "
        "toolbar's macro-tool slots), :1711 resets the class loader and :1713 reports through "
        "IJ.showStatus. That is 3228 ms / 1377 ms of real work whose every landing place is "
        "off the list —... [MEASURED BY #175: the real work is 373-548 ms across four "
        "launches rather than the 3228 ms / 1377 ms recorded here, and the row opens a MODAL "
        "box titled `Message` that the committed reference records as `dlg=-` — reported to "
        "#187 rather than ruled here. Three landing places, all off the list: a NEW MenuBar "
        "object worn by the frame (`mbgen` gen1 — gen2), `Menus.getCommands()` losing 105 "
        "entries, and `MacroInstaller.instance`. And one arm the harness cannot drive: "
        "`IJ.run` sets IJ.macroRunning for the whole command (IJ.java:324-327) while "
        "`Executer.run()` — what a CLICK uses — does not, so MacroInstaller.java:112 parks "
        "the startup set's AutoRun program on the click path and not on this one. Driven both "
        "ways in the same launch, four out of four.]"    ),   # ImageJ_Updater menus
    "About This Submenu...": (
        "run-order artefact",
        "another run of the same instrument recorded a cell",
        "SimpleCommands.java:130-135; IJ.java:804-818; MessageDialog.java:48",
        "#156. Re-drive this one row with the dismisser's dlg= term live and commit the cell as "
        "dlg=MessageDialog[\"About Plugins\" Submenu] — the exact value docs/wayfinder/command- "
        "effects.md:315 already claims for this row while the committed cell reads '-'. The term "
        "demonstrably works elsewhere (Insert... records... [THE VALUE IS RIGHT AND THE DISCHARGE "
        "WOULD HAVE BEEN RIGHT FOR THE WRONG REASON (#177). Measured under the harness's own "
        "dismisser: 3 drives of 3 record exactly that string, at 102-176 ms. But re-driving THIS "
        "ROW ALONE records it only because corpus row 340 has not run — Process > Batch > "
        "Measure..., whose Swing JFileChooser is where the sweep thread parks in "
        "EventQueue.invokeAndWait inside Window.doDispose (Window.java:1210) and never sweeps "
        "again. This row is corpus row 423, so it was measured with nothing answering its box, and "
        "so were the 84 rows after 340 in every launch. hideDialog now posts the hide to the EDT; "
        "the cell arrives on a re-take of both halves, which is a ticket of its own. "
        "docs/wayfinder/the-settle-and-the-sweep.md; tools/settle_and_sweep.py --check.]",
        "The whole arm is one IJ.showMessage, whose ij!=null branch builds a modal java.awt.Dialog "
        "and blocks in MessageDialog.java:48's show() until it is dismissed; a MessageDialog is never "
        "registered with WindowManager, and wins/nwin/front read WindowManager only "
        "(command_effects.js:927-944), so no watched key can hold it. The 2155 ms / 1083 ms runtime "
        "is that block — an arm in this class that really does nothing costs 1-7 ms. The... [#148's "
        "refutation pass moved this from `instrument gap`: Lens B: a lower kind applies, and the "
        "evidence is in this repo. The dlg= instrument is not missing — it recorded THIS row: "
        "build/cef/smoke2.tsv and build/cef/smoke3.tsv both carry "
        "obs_a=obs_b=dlg=MessageDialog[\"About Plugins\" Submenu] at 202/104 ms and...] [THE KIND "
        "AND SUB SURVIVE #177 AND THE MECHANISM IS NOW MEASURED, and it is not a race: the "
        "dismisser had stopped running 83 rows earlier. Those two smoke runs are 19-row subsets "
        "that never reach corpus row 340, which is why they have the cell and every 424-row walk "
        "does not — 5 full-walk readings, and in ALL FIVE the last row carrying a dlg= term is 340 "
        "itself. `another run of the same instrument recorded a cell` is exactly right, and what "
        "differs between the runs is which rows ran first. The 2155/1083 ms this ruling reads as "
        "the modal block is that, released by accident: the same row reads 1114, 1185, 1320, 2164 "
        "and TIMED OUT across five runs of one design.]",
    ),   # SimpleCommands about
}

# ---------------------------------------------------------------- the population, as a query

#: Rows whose cell **stopped being empty**, and whether that was a fix. #185 re-took the effect
#: reference one specimen per launch and the population went 81 to 78: three cells filled, none
#: emptied. The pin above was written so that would fail loudly, and it did.
#:
#: Kept as a record rather than deleted, and **checked**, because "the cell filled" and "the row
#: is now measured" are different claims and only one of them is good news. `check()` asserts each
#: of these is absent from the population and that the reference's cell for it is really non-empty,
#: so a row cannot quietly come back and a ruling cannot be retired for a row still owed one.
LEFT = {
    "Copy to System": (
        "DISCHARGED. The ruling prescribed a system-clipboard key plus a re-drive on both "
        "specimens, and the re-take is that re-drive: `sysclip=text:404dd7b1>image:16x16:3cbc0a77` "
        "on launch a and `text:25f7407c>image:16x16:ef51ed10` on launch b. The cell was empty "
        "because the OS clipboard already held what the row was about to write, so the write "
        "moved nothing -- an empty cell for the wrong reason, which is the shape map #140's fog "
        "patch names. #156 derived both digests from source before either was measured and both "
        "are now measured. **THE PRE-VALUES ABOVE ARE CORRECTED, AND THE CORRECTION IS ITSELF "
        "EVIDENCE (#178).** This entry used to quote `text:df8a414f` on launch a and "
        "`image:16x16:3cbc0a77` on launch b, which are the first of #185's two runs rather than "
        "the committed one. Both runs agree on the half of the cell the specimen decides and "
        "disagree on the half the desktop supplies, which is what `tools/unreset_channel.py` is "
        "about: the pre-value is not a measurement of this row."
    ),
    "Home": (
        "NOT A FIX, and it is the census's own instance. The cell filled with "
        "`sysclip=text:404dd7b1>ERR:IllegalStateException`: reading the Windows clipboard lost a "
        "race with whatever else held it, so a row whose whole point is that its effect leaves the "
        "JVM acquired an observable that is a reading of the desktop. "
        "`cell_reproducibility.CENSUS` classes it `a channel outside the JVM` -- the same channel "
        "as `Copy to System` above, arriving through a different door. The `instrument gap` this "
        "row's ruling named is untouched."
    ),
}

#: The row count `population()` must return. Pinned so a re-run of the effect reference that
#: emptied a cell, or filled one, fails loudly rather than widening or narrowing the table in
#: silence — which is exactly the failure `CONTEXT.md`'s ninety-fourth caution describes.
POPULATION = 79

#: The population's own split by the reference's `outcome` column. Three numbers rather than one
#: because they have three different owners: `OK` is #148's, `NO INSTRUMENT` is
#: [#156](https://github.com/aseeber/PyFiji/issues/156)'s, and `NOT RUN` is the harness's own
#: exclusion list. A row moving between them is a finding, not a rounding.
#: **#185 added a fourth bucket, and it is the interesting one.** The re-take left four rows'
#: cells exactly as empty as they were and moved their *outcome* from `OK` to `TIMED OUT`: the
#: `GelAnalyzer` family, whose modal `IJ.showMessage` (`state=0/1/0`, `isShowing() == true`) went
#: unanswered -- not because the dismisser cannot see `MessageDialog`, as initially suspected, but
#: because [#177](https://github.com/aseeber/PyFiji/issues/177) and
#: [#187](https://github.com/aseeber/PyFiji/issues/187) proved the dismisser sweep thread already
#: parked dead inside `Window.doDispose` at corpus row 340 (`Measure...`'s `JFileChooser`). The
#: command thread therefore blocks for the full per-command timeout and returns having changed
#: nothing. `OK` with an empty cell claims *the command did nothing*; `TIMED OUT` with an empty
#: cell says *the instrument could not measure it*, which is a better-labelled unknown rather than a
#: regression -- and ADR 0014 already named these four rows as its blind spot. They keep no tier,
#: because `TIMED OUT` is not a measured outcome.
#: **CORRECTED BY [#188](https://github.com/aseeber/PyFiji/issues/188), and the arithmetic above is
#: the correction:** only ONE of the four reads `TIMED OUT` in the committed table. `Plot Lanes`,
#: `Re-plot Lanes` and `Label Peaks` read `OK`, and #188 recovered why by inverting
#: `cell_reproducibility`'s digest -- all three timed out on #185's *discarded* first run and
#: returned on the second, so their outcome is itself a draw. `Select Next Lane` timed out on both.
#: What that changes for a build ticket: `TIMED OUT` with an empty cell is not *the instrument could
#: not measure this*; here the empty cell REPRODUCED and the outcome did not, which is why all three
#: are discharged `nothing until a mechanism lands` in `docs/wayfinder/sampled-cells.tsv` and their
#: `invariant` tier is a coin through the gate rather than through a term.
OUTCOMES: dict[str, int] = {"OK": 63, "NO INSTRUMENT": 11, "NOT RUN": 4, "TIMED OUT": 1}

#: Every ij1-backed leaf the inventory holds. Pinned because `check_every_row_is_measured`'s
#: claim is *"nothing ij1 backs is unmeasured"*, and that claim is only as good as the
#: denominator it is made over.
IJ1_LEAVES = 396


def _read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8").lstrip("﻿")
    return list(csv.DictReader(text.splitlines(), delimiter="\t"))


def effects(path: pathlib.Path = EFFECTS) -> list[dict[str, str]]:
    return _read_tsv(path)


def empty_by_obs(row: dict[str, str]) -> bool:
    """The `pre>post` pair is `-` on both specimens."""
    return row["obs_a"] == HAS_A_CELL and row["obs_b"] == HAS_A_CELL


def empty_by_after(row: dict[str, str]) -> bool:
    """The post-state alone is `-` on both specimens — the free control on `empty_by_obs`.

    Written by different code in `command_effects.js` and demonstrably not the same string
    everywhere: 14 rows spell the same non-empty observable differently across the two
    columns. That the two predicates select the *same* rows is therefore a fact about the
    instrument and not a tautology, and it costs nothing to assert.
    """
    return row["after_a"] == HAS_A_CELL and row["after_b"] == HAS_A_CELL


def population(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Every row of the effect reference with no observable, less the harness's control row."""
    return [r for r in (rows if rows is not None else effects())
            if empty_by_obs(r) and r["label"] != CONTROL]


def popup_join(path: pathlib.Path = POPUP) -> dict[str, str]:
    """Each ROI-popup item's label to the label of the command it sends.

    `roi-popup.tsv`'s `at_path` is a full menu path; its leaf is the command's own label. This
    is the join `command_survey.backlog_rows` did not do — it joined the reference on label
    alone, so three popup rows whose label differs from their command's reported as
    `(no reference row)` when all three have one.
    [#165](https://github.com/aseeber/PyFiji/issues/165) fixed that; the two joins stay
    separate because a witness that imports what it witnesses is not one.

    **The leaf and not the whole path, and that is safe only because of what the caller does
    with it.** `unmeasured()` asks *is this label in the reference at all*, a membership test
    against a set of labels — so an ambiguous leaf costs nothing. `command_survey` needs the
    row itself, so it keys on the full path: the inventory holds `Duplicate...` at two paths,
    and a leaf join there picks the *image* popup's row over `Image ▸ Duplicate...`.
    """
    return {r["label"]: r["at_path"].split(" > ")[-1]
            for r in _read_tsv(path) if r["kind"] == "item"}


def unmeasured(effects_rows: list[dict[str, str]] | None = None) -> list[str]:
    """ij1-backed rows the effect reference never walked. Measured, and it is empty.

    Two surfaces, two joins. An inventory leaf joins on its own label; a popup item joins on
    its `at_path` leaf, because a popup item is a second door onto a command that already has
    a row. Returned as a list rather than a count so a future non-empty answer names itself.
    """
    labels = {r["label"] for r in (effects_rows if effects_rows is not None else effects())}
    missing = [r["path"] for r in _read_tsv(INVENTORY)
               if r["kind"] == "item" and r["origin"].startswith(IJ1_JAR)
               and r["label"] not in labels]
    missing += [f"<roipopup> > {label}" for label, command in popup_join().items()
                if label not in labels and command not in labels]
    return missing


# ---------------------------------------------------------------- the asset


def build(rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """The population joined to its authored rulings, in the reference's own row order."""
    out = []
    for row in population(rows):
        kind, sub, citation, discharge, why = RULINGS.get(
            row["label"], ("", "", "", "", ""))
        out.append({
            "label": row["label"], "paths": row["paths"], "klass": row["klass"],
            "arg": row["arg"], "outcome": row["outcome"], "tier": row["tier"] or "(not measured)",
            "kind": kind, "sub": sub, "citation": citation,
            "discharge": discharge, "why": why,
        })
    return out


def render(rows: list[dict[str, str]]) -> str:
    out = ["\t".join(COLUMNS)]
    for row in rows:
        out.append("\t".join(row[c] for c in COLUMNS))
    return "\n".join(out) + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(path: pathlib.Path = ASSET) -> list[dict[str, str]]:
    return _read_tsv(path)


# ---------------------------------------------------------------- panes


def report(rows: list[dict[str, str]]) -> str:
    out = [f"empty-cells: {len(rows)} rows of docs/wayfinder/command-effects.tsv "
           f"recorded no observable at all", ""]
    counts = collections.Counter(r["kind"] for r in rows)
    out.append("  by kind, in precedence order:")
    for kind in KINDS:
        if counts[kind]:
            out.append(f"        {counts[kind]:3d}     {kind}")
    unruled = [r["label"] for r in rows if not r["kind"]]
    if unruled:
        out.append(f"        {len(unruled):3d}     (no ruling) -- {', '.join(unruled[:6])}")
    out.append("")
    out.append("  by sub-cause:")
    subs = collections.Counter((r["kind"], r["sub"]) for r in rows)
    for (kind, sub), n in sorted(subs.items(), key=lambda kv: (KINDS.index(kv[0][0])
                                                               if kv[0][0] in KINDS else 99,
                                                               -kv[1])):
        out.append(f"        {n:3d}     {kind} / {sub or '-'}")
    out.append("")
    out.append("  by the reference's own outcome:")
    for outcome, n in collections.Counter(r["outcome"] for r in rows).most_common():
        out.append(f"        {n:3d}     {outcome}")
    out.append("")
    out.append("  the kind is authored from ij1's source and no query can check it is right; "
               "--check asserts")
    out.append("  presence, vocabulary and population only.")
    return "\n".join(out)


def report_rows(rows: list[dict[str, str]]) -> str:
    widths = (34, 26, 16, 22, 34)
    head = ("label", "class", "arg", "kind", "sub")
    out = ["        " + "".join(h.ljust(w) for h, w in zip(head, widths, strict=False))]
    for row in rows:
        cells = (row["label"], row["klass"].replace("ij.plugin.", ""), row["arg"],
                 row["kind"] or "(no ruling)", row["sub"])
        out.append("        " + "".join(c[:w - 1].ljust(w) for c, w in zip(cells, widths, strict=False)))
    return "\n".join(out)


def check(quiet: bool = False) -> int:
    """Presence, vocabulary, population — and it says out loud what it cannot assert."""
    findings: list[str] = []
    raw = effects()
    pop = population(raw)

    # ---- the population is the query it claims to be
    if len(pop) != POPULATION:
        findings.append(f"the population is {len(pop)} rows, POPULATION pins {POPULATION} -- "
                        f"a cell has been filled or emptied; read the difference before repinning")
    by_obs = {r["label"] for r in raw if empty_by_obs(r)}
    by_after = {r["label"] for r in raw if empty_by_after(r)}
    if by_obs != by_after:
        findings.append(f"the free control fails: obs_* selects {len(by_obs)} rows and after_* "
                        f"{len(by_after)}, differing on {sorted(by_obs ^ by_after)}")
    counts = collections.Counter(r["outcome"] for r in pop)
    for outcome, n in OUTCOMES.items():
        if counts[outcome] != n:
            findings.append(f"outcome {outcome}: {counts[outcome]} rows, OUTCOMES pins {n}")
    if set(counts) - set(OUTCOMES):
        findings.append(f"outcomes outside OUTCOMES: {sorted(set(counts) - set(OUTCOMES))}")

    # ---- nothing ij1 backs is unmeasured
    leaves = [r for r in _read_tsv(INVENTORY)
              if r["kind"] == "item" and r["origin"].startswith(IJ1_JAR)]
    if len(leaves) != IJ1_LEAVES:
        findings.append(f"the inventory holds {len(leaves)} ij1-backed leaves, IJ1_LEAVES pins "
                        f"{IJ1_LEAVES}")
    never = unmeasured(raw)
    if never:
        findings.append(f"{len(never)} ij1-backed row(s) have no reference row at all, so their "
                        f"cell is absent rather than empty: {never}")

    # ---- presence, both ways
    labels = {r["label"] for r in pop}
    for label in sorted(labels - set(RULINGS)):
        findings.append(f"no ruling for {label!r}, whose cell is empty on both specimens")
    # `LEFT` is where a retired ruling goes, and it is checked in both directions: a row that has
    # left must really be out of the population and must really have a non-empty cell, or the
    # retirement is a deletion dressed as a finding.
    effects_by_label = {r["label"]: r for r in _read_tsv(EFFECTS)}
    for label, why in sorted(LEFT.items()):
        if label in labels:
            findings.append(f"LEFT names {label!r} and it is back in the population; its cell is "
                            f"empty on both specimens again, so the retirement was wrong")
        row = effects_by_label.get(label)
        if row is None:
            findings.append(f"LEFT names {label!r}, which the reference no longer holds at all")
        elif row["after_a"] in ("-", "") and row["after_b"] in ("-", ""):
            findings.append(f"LEFT names {label!r} as having filled and both its cells are empty")
        if label in RULINGS:
            findings.append(f"{label!r} is in LEFT and still has a ruling; retire one of them")
        if not why.startswith(("DISCHARGED", "NOT A FIX")):
            findings.append(f"LEFT's reason for {label!r} says neither DISCHARGED nor NOT A FIX, "
                            f"and the whole point of the record is which of the two it was")

    for label in sorted(set(RULINGS) - labels):
        findings.append(f"RULINGS names {label!r}, which is not in the population -- either its "
                        f"cell has stopped being empty (delete the ruling and say so) or the "
                        f"label has moved")

    # ---- the vocabulary is closed, per kind
    for label, (kind, sub, citation, discharge, _why) in sorted(RULINGS.items()):
        if kind not in KINDS:
            findings.append(f"{label!r}: kind {kind!r} is not one of KINDS")
            continue
        if sub not in SUBS[kind]:
            findings.append(f"{label!r}: sub {sub!r} is not one of {kind!r}'s SUBS")
        if not citation:
            findings.append(f"{label!r}: no citation -- the kind is authored from source and the "
                            f"line that decides is the whole of the evidence")
        if not discharge:
            findings.append(f"{label!r}: no discharge -- a kind with no discharge is a label")

    # ---- the asset re-derives
    if ASSET.exists():
        text = ASSET.read_text(encoding="utf-8")
        if digest(text) != DIGEST:
            findings.append(f"asset digest {digest(text)} != pinned {DIGEST}; re-run "
                            f"tools/empty_cells.py --write and commit both")
        if render(build(raw)) != text:
            findings.append("re-deriving from command-effects.tsv and RULINGS does not reproduce "
                            "the committed asset")
    else:
        findings.append(f"no asset at {ASSET.relative_to(ROOT).as_posix()}; run --write")

    hard = [f for f in findings if not f.startswith("NOTE")]
    if not quiet:
        for f in findings:
            print(f)
        print(f"\n{len(hard)} finding(s)")
        print("checked presence, vocabulary and population. NOT checked, and not checkable by "
              "any query: whether a kind is *right*.")
        print("#147 measured why -- 78 rows share the cell `-`/`-` and it carries five "
              "different kinds, so no query over the cell can produce the column.")
    return 1 if hard else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", action="store_true", help="the per-row table")
    ap.add_argument("--check", action="store_true",
                    help="presence, vocabulary, population, digest")
    ap.add_argument("--write", action="store_true", help="re-derive the asset")
    args = ap.parse_args(argv)

    if args.check:
        return check()
    if args.write:
        rows = build()
        text = render(rows)
        ASSET.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}: {len(rows)} rows")
        print(f"digest {digest(text)}")
        return 0
    if args.rows:
        print(report_rows(load() if ASSET.exists() else build()))
        return 0
    print(report(load() if ASSET.exists() else build()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
