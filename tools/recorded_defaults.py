"""What a row's dialogs default to, measured with the Recorder on — #155.

[#144](https://github.com/aseeber/PyFiji/issues/144) ruled that every cell in
`docs/wayfinder/command-effects.tsv` is evidence about **one arm of a fork**: the harness drives
each row as `IJ.run(label, "path=<tmp>/o.tif")`, and `GenericDialog.getNextBoolean` reads the
checkbox's state and then throws it away for `isMatch(options, key+" ")`, which no key of that
string can satisfy. So **every checkbox of every dialog in the reference read false**, and
whether that matches a click depends on the widget's own default — which for **226** of the 261
`addCheckbox` sites is an expression, mostly a `Prefs.*` or a field. A source scan cannot settle
those. This is the launch that does.

THE INSTRUMENT IS ij1'S OWN, WHICH IS WHY IT IS ONE COMMAND PER ROW
-------------------------------------------------------------------
With a `Recorder` open and `recordInMacros` set, `getNextBoolean` calls `recordCheckboxOption(cb)`
**before** the macro override (`GenericDialog.java:1343-1345`), so the macro ij1 writes down carries
`cb.getState()` — **the default the plugin passed to `addCheckbox`** (`:562`). Run the row once that
way, re-drive with the recorded string, and diff the observable against the committed cell.

That is the widget's default and *not*, in general, "the state a click would have found": on the
macro arm the dialog is disposed unshown (`setVisible(true)` is `!macro`-only, `:1568`), so no click
occurs and nothing syncs a `Checkbox` from the options string. The two coincide for every row whose
plugin seeds the widget the same way on both arms — nearly all of them — and `Thresholder` is the
counterexample (`:60` against `:69`), which is why it is a *limit* of this instrument rather than a
coincidence. An earlier draft of this module said the stronger thing; `docs/wayfinder/
recorded-defaults.md` §1 and §3.3 carry the correction and the citations.

`tools/command_effects.js` has the other half: a second entry, taken when `redrive.txt` is in the
run directory, which re-drives a named row list and halts before the reference walk. It is in
that file rather than in a new one so the two observables are produced by the *same* `snapshot`,
`compare` and `reset` — #155 asks whether two measurements agree, and a copy of the machinery
would have made it a question about two implementations instead.

**TWO PHASES, IN TWO JVMs, AND THE CONTROL IS WHAT FORCED IT.** The obvious shape records a row's
click arguments and immediately drives them. It ran 33 rows and its own control refused it: four rows
whose drive string was the reference's own options did not reproduce the reference's cell, all four
coming back with an *empty* observable where the reference had a real one. `reset()` restores the
preferences map, the window cascade and the specimen — but a row's **first invocation in a JVM** can
create a preference key that was absent, or open a singleton window that is then already open. A
drive pass that follows two record passes of the same row is that row's **third** invocation, and the
committed cell is a **first**.

    .venv/Scripts/python.exe tools/recorded_defaults.py --plan --phase record
    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/command_effects.js
    .venv/Scripts/python.exe tools/recorded_defaults.py --plan --phase drive
    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/command_effects.js

ONE CLAUSE OF #155's OWN PREMISE IS WRONG, AND IT IS THE HALF ABOUT `IJ.setupDialog`
------------------------------------------------------------------------------------
#155 and `the-macro-fork.md` §9 both say `IJ.setupDialog` records `stack` when the user answers
Yes and `slice` when No (`IJ.java:1287,1291`), so the recorded string would settle *Process
Stack?* too. **Both sites sit below the `macroOptions!=null` early return** (`:1263-1268`). Under
the only door the reference has, `setupDialog` returns before either can run, and the Recorder is
silent about that fork by construction.

Nothing could have answered it, either, and that is the sharper half: *Process Stack?* is a
`YesNoCancelDialog`, which has no default to accept — three buttons, and the user picks one. What
it does have is a **focused** button, and it is **Yes** (`YesNoCancelDialog.java:63`,
`requestFocusInWindow`, re-asserted on first paint at `:124`, and `keyPressed`'s `VK_ENTER` falls
through to `yesPressed` unless Cancel or No holds focus, `:91-101`). So the arm a keyboard
dismissal reaches is `flags|DOES_STACKS` — the arm the reference does **not** hold — while the
cell it does hold is the one a user reaches by choosing No on purpose.

Hence the third pass: the seven rows of `the-macro-fork.md` §6 are also driven with `stack`
appended, which is the Yes arm by ij1's own construction, and the cell lands in
`stack_after_*`. That is a measurement the Recorder did not give and a reading could not.

WHAT `--check` ASSERTS WITHOUT A FIJI
-------------------------------------
The scope is a **query**, never a list: `macro-fork.tsv` filtered to the `checkbox` and
`checkbox-group` families at `verdict=one arm of two`, `outcome=OK`, plus the seven invariant
rows that reach `IJ.setupDialog`. So a row that changes family or verdict changes the scope, and
`--check` fails rather than quietly measuring yesterday's population.

`recorded_options` here is the **second implementation** of the extraction
`command_effects.js:recordedOptions` performs inside the JVM, and `--check` re-derives every
committed `rec_*` from the committed macro lines. Two readers of one witness is the assertion;
one reader would only be a claim.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import macro_fork as mfk                                                        # noqa: E402

EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
ASSET = ROOT / "docs" / "wayfinder" / "recorded-defaults.tsv"
MACROS = ROOT / "docs" / "wayfinder" / "recorded-macros.tsv"
#: One env table per phase, under the names `command_effects.js` actually writes. Committing a
#: renamed copy instead would have put a table in `docs/wayfinder/` that no instrument names — and
#: `tools/session_witness.py`'s census walks *from* the instruments, so an unnamed table is invisible
#: to it. `ENV` is the drive phase's, because that is the launch whose observables are the asset.
ENV = ROOT / "docs" / "wayfinder" / "recorded-defaults-env.drive.tsv"
ENV_RECORD = ROOT / "docs" / "wayfinder" / "recorded-defaults-env.record.tsv"

#: Where the plan and the tables live, and it is deliberately **not** `PYFIJI_RUN_DIR`.
#: `fiji_locks.run_dir` keys that on the launching process's pid, so a second launch would start
#: from an empty table and re-measure everything the first one had done -- and resume across
#: launches is what makes a 92-row sweep survivable. `command_effects.js:RD_DIR` is the same path
#: and `tests/test_recorded_defaults.py` asserts the two spellings agree. The *working* directory
#: stays per run, which is the half of #61's fix that applies.
PLAN_DIR = ROOT / "build" / "rd155"

#: The plan file's name. Its presence in `PLAN_DIR` is what switches `command_effects.js` from the
#: reference generator to the re-drive, so the name is a contract between the two files.
PLAN_NAME = "redrive.txt"

#: Rows this table **measured** that the scope query no longer selects, and why. The scope is a
#: query over `macro-fork.tsv` filtered to `outcome=OK`, so a row whose outcome moves leaves the
#: scope without anything here being re-driven -- and a measurement must not be deleted because a
#: derived query stopped asking for it.
#:
#: All four are the `GelAnalyzer` family, and [#185](https://github.com/aseeber/PyFiji/issues/185)
#: is why: its re-take found all four blocking for the full per-command timeout on both specimens,
#: on a modal `IJ.showMessage` the dismisser cannot see, so their reference outcome moved from `OK`
#: to `TIMED OUT`. Their cells are identical in both references -- empty -- so nothing about what
#: they change moved; only the label on the unknown did. Keeping them named rather than dropping
#: them is the difference between *"this row is out of scope"* and *"this row was never measured"*.
#:
#: `check()` asserts each is in the asset and out of the plan, so a row cannot sit here while the
#: query still wants it, and cannot be quietly dropped from the table either.
#: One row, and its three siblings are the reason the entry is worth reading. #185 ran the sweep
#: twice; on the first run all four `GelAnalyzer` rows hit the timeout and on the second only this
#: one did. `cell_reproducibility.CENSUS` classes the other three as `a modal the dismisser may not
#: see` -- so whether a row leaves this scope at all is, for that family, a coin. This entry is the
#: side of the coin the committed reference landed on.
SCOPE_LEFT = {
    "Select Next Lane": "TIMED OUT in the re-taken reference; see #185",
}

#: The fourteen rows [#164](https://github.com/aseeber/PyFiji/issues/164) took out of the scope,
#: named as **no longer forked** rather than dropped. The scope went 91 to 77 and **nothing joined
#: it**, which is the half of #164's `recorded_defaults` clause that says do not widen silently.
#:
#: Grouped by class because the reason is per class and one citation covers each group -- fourteen
#: near-identical sentences would be decoration, which is the trap `the-macro-fork.md` §8 names.
#: `macro_fork._ENTRY_METHODS` used to treat a method *named* `showDialog` as an entry point, so
#: every `addCheckbox` in one was attributed to every row of the class; the framework calls that
#: name only on an `ExtendedPlugInFilter` (`PlugInFilterRunner:61-63`) and none of these three
#: classes is one.
#:
#: **#155 had already measured the answer and nobody had read it.** All fourteen come back
#: `differs=nothing recorded` -- the Recorder saw no checkbox at all -- against 39 `both`, 2
#: `a only` and 3 `neither` among the 77 that stay. And the discrimination is inside one class:
#: `NewPlugin`'s ninth row, `Text Window...`, is the one whose argument *does* reach `:158`, and it
#: is the one that reads `both`. `check()` asserts that column per label, so this record is a live
#: cross-check between a source reading and a launch rather than a note about one.
SCOPE_UNFORKED = {
    "ij.plugin.NewPlugin": (
        ("Text Window", "Macro", "Macro Tool", "JavaScript",
         "Plugin", "Plugin Filter", "Plugin Frame", "Plugin Tool"),
        'run(arg) reaches showDialog() only under arg.equals("text+dialog") (NewPlugin.java:66-67), '
        'so these eight cannot reach :158\'s addCheckbox("Menu Bar", true); the ninth row, '
        '`Text Window...`, can and stays',
    ),
    "ij.plugin.GelAnalyzer": (
        ("Select First Lane", "Plot Lanes", "Re-plot Lanes", "Reset", "Label Peaks"),
        'run(arg) reaches showDialog() only under arg.equals("options") (GelAnalyzer.java:47-48), '
        'so these five cannot reach :147-149; `Gel Analyzer Options...` can and stays, and '
        '`Select Next Lane` is in SCOPE_LEFT above for a different reason',
    ),
    "ij.plugin.FFT": (
        ("FFT",),
        'run(arg) reaches showDialog() only under arg.equals("options") (FFT.java:51-52), so this '
        'row cannot reach :497-506; `FFT Options...` can and stays, and the class\'s other three '
        'rows THREW',
    ),
}

#: The two phases, which are two launches by design rather than by convenience — see the module
#: docstring. `record` writes strings and takes no snapshots; `drive` runs in a fresh JVM so that
#: each drive pass is its row's *first* invocation there, which is what the reference's own pass a is.
PHASES = ("record", "drive")

#: The record phase's output, which crosses the gap between the two launches. A working file under a
#: gitignored directory, not an asset: it holds the **raw** options strings, and the committed
#: columns are the redacted ones the recording launch produced beside them.
STRINGS = PLAN_DIR / "recorded-strings.tsv"

#: The harness's one options string, `command_effects.js:OPTIONS` with its working directory
#: redacted the way every committed column is. The `drive_*` column is this plus whatever the
#: Recorder added, so a reader can tell the two apart without opening the script.
OPTIONS_SHOWN = "path=<tmp>/o.tif"

#: The two fork families whose arms a source scan cannot settle, because the widget's default is
#: an expression at 226 of 261 sites. `preview-checkbox` is deliberately absent: its default is
#: the literal `false` at every one of its 14 sites (`addCheckbox(label, false, true)`), so its
#: arms coincide and #144 already ruled it.
SCOPE_FAMILIES = frozenset({"checkbox", "checkbox-group"})

#: The eight control rows that do **not** reproduce their committed cell, named with what differs.
#:
#: A control whose misses were merely counted would let a ninth arrive unread, so `--check` fails on
#: any miss that is not in here — and this table is the finding, not an exemption list. Every one is
#: a row whose observable depends on state `reset()` does not restore: it restores the preferences
#: map, the window cascade, the toolbar, the clipboard, the results table and the specimen, and it
#: does not restore a plugin's own statics or the singleton windows other rows have already opened.
#:
#: Read with `AGAIN` below, which proves the mechanism on four rows by varying only run order, this
#: is #155's second result: distinct rows of `command-effects.tsv` carry a cell that depends on
#: run history, and some of them are tiered `specimen-dependent` because of it.
#:
#: **The counts this comment used to give are deleted rather than corrected (#163).** They were the
#: 92 rows this instrument drove, and the reference has 424: `tools/run_order_tiers.py` screens all
#: of them offline and its `KNOWN` census is the population. #163 also ruled the cause — one missing
#: branch in `command_effects.js:1311`, which tests `PlugInFrame` where these classes are
#: `PlugInDialog`s — and the ceiling now prints beside the tier in `command_survey --pane tier`.
CONTROL_MISSES = {
    # -------------------------------------------------------------------------------------
    # #185 MOVED THE REFERENCE UNDER THIS TABLE, AND THAT ACCOUNTS FOR THE NEXT THREE ENTRIES.
    #
    # Every verdict here is *relative to a committed cell*, and the drive pass that produced them
    # was recorded against the one-JVM reference. #185 re-took that reference one specimen per
    # launch, so three rows changed side without anything in this table being re-driven:
    #
    #   `New Hyperstack...` LEFT this dict, and it is the best result either ticket produced. It
    #   was here because the reference said `specimen-dependent` and this table's own re-drive said
    #   `invariant`; #163 called that its one measured confirmation and noted nobody had read the
    #   cell. The re-taken reference now says `invariant` too. Two instruments, two days, two
    #   techniques, and neither was changed to make them agree -- `tests/test_run_order_tiers.py`
    #   asserts it, and `run_order_tiers.SETTLED` records it.
    #
    #   `Point Tool...` and `Window/Level...` ARRIVED, for the mirror-image reason. Both were
    #   reproducing while the reference carried a first-invocation artefact that this table's drive
    #   pass reproduced by accident -- the drive was also a first invocation of its row. With the
    #   artefact gone from the reference the two cells no longer match, and what differs is the
    #   term the re-take removed. Neither is a defect in this instrument; both are this table
    #   being older than the thing it diffs against.
    # -------------------------------------------------------------------------------------
    "Point Tool...":
        "the reference no longer carries the `prefs=` delta this run reproduces. #185's re-take "
        "made every pass a first invocation, so the reference's two cells agree and the row is "
        "`invariant`; this table's drive pass was recorded against the old reference, where pass a "
        "created `.point.size`/`.point.type` and pass b found them already set. The cells differ "
        "because the reference was corrected, not because this run is wrong -- and re-driving it "
        "would need a fresh record phase against the new reference.",
    "Window/Level...":
        "as `Point Tool...`: the reference's `wins=` term was the `ContrastAdjuster` singleton that "
        "pass b could not re-open, and #185's `PlugInDialog` branch plus one specimen per launch "
        "removed it. The row is `invariant` in the reference now and this table still holds the "
        "old cell's shape.",
    "Brightness/Contrast...":
        "the `dlg=` term alone, gained here. `ContrastAdjuster`'s dialog is opened and disposed "
        "inside one of the dismisser's poll intervals, so whether the daemon sees it is timing — "
        "and `Color Balance...` below lost the same term, which is the same class in the opposite "
        "direction and so is a race rather than a difference in behaviour.",
    "Color Balance...":
        "the `dlg=` term alone, lost here; the other direction of the same race.",
    "Select Next Lane":
        "gained `dlg=MessageDialog[Gel Analyzer]` on both specimens. `GelAnalyzer` keeps the lane "
        "it was started on in statics the precondition does not reset, so whether these rows "
        "complain depends on which rows ran before them — 74 here against ~300 in the reference. "
        "All four sibling rows moved together and in one direction, which is what distinguishes "
        "this from the race above.",
    "Plot Lanes": "as `Select Next Lane`.",
    "Re-plot Lanes": "as `Select Next Lane`.",
    "Label Peaks": "as `Select Next Lane`.",
    "Image Calculator...":
        "the row moved **nothing** here (`obs_a` is `-`) where the reference's cell shows the front "
        "window becoming `second`. **This reason used to say the reference recorded a full "
        "calculation, and #163 measured that it does not**: `5341e6b2` is `second`'s *untouched* "
        "digest (`Close` and `Put Behind [tab]` front the same window without touching a pixel and "
        "report it), and this row's cell agrees with `Put Behind [tab]`'s on all 17 shared fields "
        "on both passes while Put Behind carries one field more. The whole observable is "
        "`WindowManager.setCurrentWindow` at `ImageCalculator.java:249-251`, reached only when "
        "`createWindow` is false, and both operands default to the all-zero `second`, so `Add` is a "
        "no-op. So what differs here is the *front*, not an arithmetic result. Attributed to a named "
        "mechanism and not to a pass: `title1`, `title2`, `operator` and `createWindow` are private "
        "statics rewritten on every run (`:23-27`), so the row is run-history-dependent, and which "
        "pass flipped is unpinned because no column holds those statics. It is one of the seven, so "
        "its `stack_after_*` cell inherits the same doubt and is reported rather than relied on.",
}

#: The four rows that get a third drive pass on the **same** specimen, which is the control that
#: separates *invocation order* from *the specimens*.
#:
#: These are the four the first (one-loop) shape's control refused: driven with the reference's own
#: options string they returned an empty observable where the committed cell had a real one, and in
#: the reference's own table their `after_a` and `after_b` look like a first-invocation /
#: second-invocation pair rather than an 8-bit / 16-bit one — a preference key created
#: (`Point Tool...`: `prefs=(+.point.size=1,+.point.type=0)` then `prefs=-`) or a singleton window
#: opened (the three `ContrastAdjuster` rows: `wins=…|B&C` then `wins=…`).
#:
#: Every other pass in this table varies the specimen, so a difference has two candidate causes.
#: Driving specimen a a second time with the same string varies **only** whether the row has run
#: before. If `again_after` differs from `after_a`, invocation order changes the observable and the
#: reference's own a/b asymmetry has its cause; if it does not, the asymmetry is the specimens after
#: all and this ticket's reading of it is wrong. Either answer is worth one pass, which is why the
#: set is named here rather than argued in a document.
#:
#: **SPENT, AND KEPT AS THE MEASUREMENT THAT LICENSED THE RE-TAKE.** It answered: invocation order
#: does move the observable, which is what [#163](https://github.com/aseeber/PyFiji/issues/163)
#: built its screen on and what [#185](https://github.com/aseeber/PyFiji/issues/185) then acted on
#: by giving each specimen its own launch. A *new* re-drive needs no `again` pass, because the
#: reference's passes are now first invocations by construction and there is no a/b asymmetry left
#: to attribute. The four rows stay in the committed table rather than being deleted: the columns
#: are the evidence for a ruling that has already been taken, and #163's own finding was that a
#: control which isolates a cause does not supply the corrected reading -- so this cannot be
#: re-derived from the new reference either. Add rows here only if a *fresh* asymmetry appears.
#: `stack` is untouched by all of this: it is the seven rows of `the-macro-fork.md` §6 and the one
#: arm the Recorder cannot supply, which is orthogonal to how many specimens a launch drives.
AGAIN = ("Point Tool...", "Brightness/Contrast...", "Window/Level...", "Color Balance...")

#: A four-row smoke plan, chosen rather than sliced, so one cheap launch exercises every branch
#: the full sweep has before the rest of them are spent on it. `Text Window...` is the one row a
#: *reading* predicts will record a ticked box (`NewPlugin:158`, `addCheckbox("Menu Bar", true)`)
#: and it also reaches a `SaveDialog`, so it tests the `saveAs(...)`-instead-of-`run(...)` shape;
#:
#: **This entry named `Text Window` until #164 and that was the wrong row** — the reading it cites
#: is `NewPlugin.showDialog`, which `run(arg)` reaches only under `arg.equals("text+dialog")`
#: (`:66-67`), and `Text Window` is the `text` arm. The two are one ellipsis apart on the menu and
#: opposite sides of a guard. The measurement had already said so and this comment outranked it:
#: `Text Window` came back `differs=nothing recorded` while `Text Window...` came back `both`. So a
#: prediction was carried for two tickets beside the launch that refuted it, which is the
#: hundred-and-tenth caution — and it is the *smoke* row, the one chosen to exercise the branch it
#: was wrong about.
#: `Make Binary` is the class whose `Calculate threshold for each image` box is ticked for a
#: click and forced false for every macro ([#144](https://github.com/aseeber/PyFiji/issues/144)'s
#: sharpest fork, named by [#154](https://github.com/aseeber/PyFiji/issues/154) as unmeasured);
#: `Remove Outliers...` is one of the seven and so exercises the `stack` pass; `Conversions...`
#: is the dull case, a dialog of `Prefs.*`-defaulted checkboxes and nothing else.
SMOKE = ("Text Window...", "Make Binary", "Remove Outliers...", "Conversions...")

#: The verdicts, as a partition. `no fork after all` is not a weaker form of `covers the click
#: arm` — it is a *stronger* one, because the click's arguments turn out to be the string the
#: reference already used, so the cell describes the click by identity rather than by agreement.
#:
#: Two verdicts leave the fork **open**, and they are kept apart because their causes are
#: different and each is citable. `the Recorder is silent` is a `run("Label");` line with no
#: options: nobody asked the dialog, and `DIFFERS` below says why that happens to a whole family.
#: `recorded another shape` is a row whose arguments the Recorder *did* write down, in a macro
#: call this instrument cannot feed back — `open(path)`, `saveAs(fmt, path)`, `newImage(...)`, a
#: commented-out `//run(...)`, or a line a nested `IJ.run` stole.
VERDICTS = (
    "no fork after all",        # the Recorder added nothing: the click's options are the harness's
    "covers the click arm",     # it added keys, and the observable did not move
    "diverges",                 # it added keys, and the observable moved
    "the Recorder is silent",   # nothing recorded at all: the fork stays open
    "recorded another shape",   # recorded, but not as a run(...) line this can re-drive
    "not measured",             # a pass that did not return an outcome a tier can be read from
)

#: `command_effects.js:differsOf`'s five values, and the two that mean *no measurement* rather
#: than *no difference*.
#:
#: **`""` and `" "` are different answers.** A dialog read with every box clear records `" "`
#: (`GenericDialog.recordCheckboxOption`'s else arm sets `commandOptions` to one space); a row
#: where nothing at all was recorded leaves it null and `saveCommand` writes `run("Label");`. The
#: first says the click ticks nothing. The second says nobody asked.
#:
#: And the second has a cause worth naming. `showDialog()` calls `dispose()` **before** assigning
#: `recorderOn` (`GenericDialog.java:1509-1512`); `dispose()` calls `finalizeRecording()`
#: (`:1943-1951`); and that is where a filter's `dialogItemChanged` runs (`:1580`) — with `recorderOn`
#: still false. Under a click the order reverses and that pass *does* record.
#:
#: **The hole is narrower than the `preview-checkbox` family, and the measurement is what said so.**
#: It catches a listener-only plugin that does *not* re-read after `showDialog` returns —
#: `RankFilters`, `GaussianBlur`, `Grid`, all measured as `nothing recorded`. A plugin that
#: re-invokes its own listener afterwards records on the macro path from `:1511`, with the counters
#: already reset: `MaximumFinder:147,151` recorded `prominence=10 output=[Point Selection]` and
#: `Binary:71,77` recorded `iterations=1 count=1 black`. An earlier draft claimed the broad version
#: and would have predicted both of those record nothing.
DIFFERS = ("both", "a only", "b only", "neither", "nothing recorded", "no run line")


# ---------------------------------------------------------------- the scope, as a query
def scope() -> list[tuple[str, str]]:
    """`(label, passes)` for every row #155 re-drives, in `command-effects.tsv`'s own order.

    Two populations, and the ticket names both. The **checkbox family** is every row whose
    verdict is `one arm of two` and whose outcome is `OK` and which reaches a `checkbox` or
    `checkbox-group` site — 90 rows, and the reason this is a launch rather than a second
    reading. The **seven** are the invariant rows that ran and reach `IJ.setupDialog`
    (`the-macro-fork.md` §6), which are the whole population whose evidence the `DOES_STACKS`
    question can put in doubt; two of them (`Reciprocal`, `Abs`) have no checkbox at all, so the
    union is 92 rather than 90.

    Order is the reference's, not sorted: a plan in reference order re-drives rows in the order
    the cells they are diffed against were measured, which is the order the precondition was
    designed for.
    """
    rows = mfk.load()
    checkbox = {r["label"] for r in rows
                if r["verdict"] == "one arm of two" and r["outcome"] == "OK"
                and _families(r) & SCOPE_FAMILIES}
    seven = {r["label"] for r in rows
             if r["tier"] == "invariant" and r["outcome"] == "OK"
             and "setup-dialog" in _families(r)}
    out = []
    for r in rows:
        if r["label"] not in checkbox and r["label"] not in seven:
            continue
        passes = ["record", "drive"]
        if r["label"] in seven:
            passes.append("stack")
        if r["label"] in AGAIN:
            passes.append("again")
        out.append((r["label"], ",".join(passes)))
    return out


def _families(row: dict[str, str]) -> set[str]:
    return set(row["families"].split("+")) if row["families"] != "-" else set()


def _decided_families(row: dict[str, str]) -> set[str]:
    """The families a `macro-fork.tsv` row reaches on a basis that names **its own argument**.

    Narrower than `_families` above, which is the union over every site including the `via:` ones.
    A hand-off is never better than `class-level` (`macro_fork.build` step 2), so a row can keep
    `checkbox` in its `families` column while reaching no checkbox its argument decides -- which is
    exactly what the eight `NewPlugin` rows do after #164, and why `SCOPE_UNFORKED`'s clause could
    not be written against `_families`. Reading it off the `sites` column rather than re-deriving
    keeps this offline, which is what lets `--check` run with no ij1 tree.
    """
    if row["sites"] == "-":
        return set()
    out = set()
    for part in row["sites"].split("|"):
        basis, _, rest = part.partition(":")
        if basis in ("structural", "arg"):
            out.add(rest.split("@", 1)[0])
    return out


def write_plan(phase: str, directory: pathlib.Path | None = None,
               smoke: bool = False) -> pathlib.Path:
    """Write the plan for one phase and return its path.

    `phase` is `record` or `drive`, and the script refuses a plan that names neither — the two
    phases must be two launches, for the reason this module's docstring gives.

    `smoke` exists so one cheap launch exercises every branch before 92 rows are spent, and what
    it drops is written into the file's own comment line rather than left to be inferred — a
    bounded sweep that reads as a complete one is the failure map #140's Notes calls *no silent
    caps*.
    """
    if phase not in PHASES:
        raise ValueError(f"phase must be one of {PHASES}, not {phase!r}")
    rows = scope()
    kept = [(label, passes) for label, passes in rows if label in SMOKE] if smoke else rows
    directory = PLAN_DIR if directory is None else directory
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / PLAN_NAME
    head = "# tools/recorded_defaults.py --plan; #155. label<TAB>passes"
    if smoke:
        head += (f"  SMOKE: {len(kept)} chosen of {len(rows)} rows, "
                 f"{len(rows) - len(kept)} dropped -- see SMOKE in recorded_defaults.py")
    body = [head, f"#phase {phase}"] + [f"{label}\t{passes}" for label, passes in kept]
    path.write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")
    return path


# ---------------------------------------------------------------- the extraction, twice
#: `Recorder.saveCommand`'s four renames (`Recorder.java:565-583`), so a recorded line can be
#: matched back to the label that produced it. `Make Binary` -> `Convert to Mask` needs
#: `getStackSize()==1` and both specimens are stacks, so that arm cannot fire here; it is
#: transcribed anyway, because a reader matching by label needs to know the set is four.
RENAMES = {
    "Duplicate Image...": "Duplicate...",
    "Add Shortcut by Name... ": "Add Shortcut... ",
}

#: `command_effects.js:RUN_LINE`, in Python. A recorded macro line is `run("Label");` or
#: `run("Label", "options");` and nothing else — `saveCommand` writes both forms and quotes with
#: `"` only, escaping an inner quote as `\"`.
RUN_LINE = re.compile(r'^run\("((?:[^"\\]|\\.)*)"(?:,\s*"((?:[^"\\]|\\.)*)")?\);$')


def recorded_as(label: str) -> str:
    """The name `Recorder.saveCommand` writes for this label."""
    return RENAMES.get(label, label)


def recorded_options(lines: list[str], label: str) -> str | None:
    """The options out of a recorded macro, or `None` when there is no matching `run(...)` line.

    `None` is a **finding** rather than a failure, and four families produce it by construction:
    `saveCommand` rewrites `Open...`/`URL...` into `open(path)`, every Save As row into
    `saveAs(fmt, path)`, `Image...` into `newImage(...)`, and the four window-toggling rows into
    a commented-out `//run("...")`. A row whose own code calls `IJ.run` also loses its line,
    because the nested `setCommand` overwrites `commandName` and the nested `saveCommand` nulls
    it before the outer one looks (`Recorder.java:683`).

    Last match wins, for the same reason: `Executer.run` calls `saveCommand` **after**
    `runCommand` returns (`:66-68`), so the outer row's own line is the last one a nested command
    could not have written.
    """
    want = recorded_as(label)
    for line in reversed(lines):
        match = RUN_LINE.match(line.strip())
        if match is None or match.group(1) != want:
            continue
        return "" if match.group(2) is None else match.group(2)
    return None


def drive_string(rec: str | None, options: str = OPTIONS_SHOWN) -> str:
    """`command_effects.js:driveString`, in Python: the reference's options plus the click's.

    Driving `rec` alone would move **two** variables — it would also drop the `path=` stand-in
    the reference gives every row for the file a user would have chosen — and a cell that
    differed then would not say which change moved it.
    """
    if rec is None or not rec.strip():
        return options
    return f"{options} {rec.strip()}"


# ---------------------------------------------------------------- the tables
def _read_tsv(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def load(path: pathlib.Path = ASSET) -> list[dict[str, str]]:
    """The committed re-drive table. Measured inside a running Fiji; never re-derived."""
    return _read_tsv(path)


def load_macros(path: pathlib.Path = MACROS) -> dict[tuple[str, str], list[str]]:
    """`(label, which) -> the recorded macro lines, in order`. `[]` for a pass that recorded none.

    Long format rather than one joined cell, because a bracketed option value can hold any
    separator a join would use. A pass with nothing recorded is written as a single row at `n=0`
    with an empty line, so *recorded nothing* and *the rows went missing* read differently.
    """
    out: dict[tuple[str, str], list[str]] = {}
    for row in _read_tsv(path):
        key = (row["label"], row["which"])
        lines = out.setdefault(key, [])
        if row["n"] != "0":
            lines.append(row["line"])
    return out


def effects_by_label(path: pathlib.Path = EFFECTS) -> dict[str, dict[str, str]]:
    return {r["label"]: r for r in _read_tsv(path)}


# ---------------------------------------------------------------- the ruling, per row
def verdict(row: dict[str, str], cell: dict[str, str] | None) -> str:
    """One of `VERDICTS`, for one re-driven row against its committed cell.

    The comparison is on `after_*` and not on `obs_*`, for the reason `command_effects.js` gives
    at length: a *before* value belongs to the precondition, so comparing full diffs would report
    a difference for every row that touches the front image at all. `after_*` is the observable's
    after-side over the union of both passes' changed fields, which is the same projection the
    reference's own `tier` column is computed from.
    """
    if cell is None:
        return "not measured"
    if row["outcome"] not in ("OK", "THREW", "NO INSTRUMENT"):
        return "not measured"
    if row["differs"] == "nothing recorded":
        return "the Recorder is silent"
    if row["differs"] == "no run line":
        return "recorded another shape"
    if row["differs"] == "neither":
        return "no fork after all"
    same = (row["after_a"] == cell["after_a"] and row["after_b"] == cell["after_b"])
    return "covers the click arm" if same else "diverges"


def reproduces(row: dict[str, str], cell: dict[str, str] | None) -> bool | None:
    """Whether a row driven with the reference's *own* string reproduced the committed cell.

    This is the control that makes every other verdict readable, and it is free: a row whose
    recorded options add nothing is driven with `OPTIONS` exactly, so its drive pass re-measures
    the committed cell. If those rows reproduce, the second entry in `command_effects.js` still
    produces the reference; if they do not, no `diverges` verdict in the table means anything.

    `None` for a row that added something, which has no control of its own.

    **The gate is `differs`, not the `drive_*` columns**, and the difference is a soundness one.
    `differs` is computed in the JVM from the *raw* recorded strings — the ones actually driven —
    while `drive_*` is the redacted rendering. A row whose recorded options were non-blank but whose
    redaction blanked them would show `drive_a == OPTIONS_SHOWN` and read as a control it is not:
    the pass really did carry extra keys. `--check` still compares the `drive_*` columns, as a
    consistency assertion between the two renderings rather than as the gate.
    """
    if cell is None or row["differs"] not in ("neither", "nothing recorded", "no run line"):
        return None
    return row["after_a"] == cell["after_a"] and row["after_b"] == cell["after_b"]


#: The one term in the observable that is a **race** rather than a behaviour. `command_effects.js`'s
#: dismisser is a polling daemon: it records `dlg=<class>[<title>]` for a showing `java.awt.Dialog`
#: and then cancels it. Whether it *sees* a dialog that ij1 opens and closes inside one poll
#: interval is timing, so the term can appear in one run and not in another with nothing having
#: changed. Measured: two of this table's control rows differ from their committed cell in this term
#: and in nothing else — `Brightness/Contrast...` gained one the reference lacks and
#: `Color Balance...` lacks one the reference has, which is the same class in opposite directions
#: and so is the signature of a race rather than of a divergence.
DLG_TERM = re.compile(r"(?:^|; )dlg=[^;]*")


def without_dlg(after: str) -> str:
    """An `after` side with its `dlg=` term removed, for the modulo-race reading of the control.

    An after-side that was **only** a `dlg=` term becomes `-` and not the empty string, because `-`
    is how `command_effects.js:afterSide` spells *nothing changed* — and without that the tolerance
    silently failed to apply to exactly the rows where the raced term was the whole difference. Four
    `GelAnalyzer` rows showed it: `dlg=MessageDialog[Gel Analyzer]` against a committed `-`.
    """
    stripped = DLG_TERM.sub("", after).lstrip("; ")
    return stripped if stripped else "-"


def reproduces_modulo_dlg(row: dict[str, str], cell: dict[str, str] | None) -> bool | None:
    """`reproduces`, ignoring the `dlg=` term alone.

    Printed **beside** the strict reading rather than instead of it, and `--check` fails on a strict
    miss that is not a `dlg`-only one. A control that quietly grew a tolerance is a control that
    stops being one; a control whose one tolerance is named, counted and separately reported is
    still evidence. See `DLG_TERM`.
    """
    strict = reproduces(row, cell)
    if strict is None or strict is True:
        return strict
    return (without_dlg(row["after_a"]) == without_dlg(cell["after_a"])
            and without_dlg(row["after_b"]) == without_dlg(cell["after_b"]))


def wrote_back_its_own_default(row: dict[str, str]) -> bool:
    """Whether the two passes recorded **different** arguments, which has one cause here.

    Gated on `a only`/`b only` and **not** on `rec_a != rec_b` alone, because a recorded string
    carries numeric and choice fields as well as checkboxes and those *can* read the specimen:
    `Animation Options...` records `last=17` on the 17-slice specimen and `last=16` on the 16-slice
    one, which is the dialog reporting the image and not a defect at all. Both passes add something
    there, so `differs` is `both` and this predicate stays quiet.

    What `a only`/`b only` means is that one pass recorded a key and the other recorded nothing —
    and a *checkbox* default is specimen-independent, since it comes from a static or a field rather
    than from the image. So the cause is the macro arm reading the box as false and the row writing
    that false back into the very static its default came from, leaving pass b's box already clear.
    `Conversions...` is the worked case: `Options.java:174` builds the box from
    `ImageConverter.getDoScaling()` and `:186` assigns it from `getNextBoolean()`, so pass a records
    `scale` and pass b records a bare space.

    **This is not fixed, on purpose, and the reason matters more than the defect.** The fix would
    be to reload ij1's preference statics inside `reset()`, and `reset()` is the function that
    produced the committed cells. Changing it for the re-drive would make every comparison in this
    table a comparison between two preconditions, which is the one thing #155 cannot afford. The
    reference carries the same property and says so in its own env table: *"ij1's static caches of
    preference values are NOT restored, so a row that sets one still reaches the pass after it."*

    So `rec_a` is the reading — it is the first pass after a reset, exactly as the reference's own
    pass a is — and this predicate is how a reader tells which rows have a contaminated `rec_b`.
    What guards the rest is `reproduces`: if the static drift moved an observable, the rows driven
    with the reference's own string would miss the reference's own cell.
    """
    return row["rec_a"] != row["rec_b"] and row["differs"] in ("a only", "b only")


def invocation_order_moves_it(row: dict[str, str]) -> bool | None:
    """Whether driving the **same** specimen a second time changed the observable.

    `None` for a row with no `again` pass. `True` means invocation order alone moves the row's
    observable, which makes the reference's own pass-a/pass-b difference an artefact of run order
    rather than a fact about the specimens — and makes that row's `specimen-dependent` tier a
    reading of the harness. See `AGAIN` for why these four rows carry the control.
    """
    if row.get("again_after", "-") == "-":
        return None
    return row["again_after"] != row["after_a"]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- report
def report(rows: list[dict[str, str]]) -> str:
    cells = effects_by_label()
    out = [f"{len(rows)} re-driven row(s); scope is {len(scope())} by query", ""]
    tally: collections.Counter[str] = collections.Counter()
    control = collections.Counter()
    for row in rows:
        cell = cells.get(row["label"])
        tally[verdict(row, cell)] += 1
        got = reproduces(row, cell)
        if got is not None:
            control["reproduces" if got else "DOES NOT reproduce"] += 1
    out.append("verdict")
    for name in VERDICTS:
        out.append(f"  {tally[name]:4d}  {name}")
    out.append("")
    out.append("the generator control -- rows whose drive string is the reference's own")
    for name, count in control.most_common():
        out.append(f"  {count:4d}  {name}")
    raced = [r for r in rows if reproduces(r, cells.get(r["label"])) is False
             and reproduces_modulo_dlg(r, cells.get(r["label"])) is True]
    if raced:
        out.append(f"  of which {len(raced)} differ in the `dlg=` term and nothing else -- the "
                   f"dismisser's poll racing ij1's dispose, not a divergence:")
        for row in raced:
            out.append(f"      {row['label']!r}")
    out.append("")
    out.append("what the Recorder added")
    for name, count in collections.Counter(r["differs"] for r in rows).most_common():
        out.append(f"  {count:4d}  {name}")

    wrote_back = [r for r in rows if wrote_back_its_own_default(r)]
    if wrote_back:
        out += ["", f"rows whose own macro arm cleared the static its default came from "
                    f"({len(wrote_back)}); `rec_a` is the reading, `rec_b` is the writeback"]
        for row in wrote_back:
            out.append(f"  {row['label']!r:34s} a={row['rec_a']!r}  b={row['rec_b']!r}")

    diverged = [r for r in rows if verdict(r, cells.get(r["label"])) == "diverges"]
    if diverged:
        out += ["", "the divergences, named"]
        for row in diverged:
            out.append(f"  {row['label']!r}  {row['klass']}")
            out.append(f"      drove   {row['drive_a']}")
            out.append(f"      ref  a  {cells[row['label']]['after_a']}")
            out.append(f"      click a {row['after_a']}")
    again = [r for r in rows if invocation_order_moves_it(r) is not None]
    if again:
        out += ["", f"the same specimen driven twice ({len(again)} rows) -- the control that "
                    f"separates invocation order from the specimens"]
        for row in again:
            moved = invocation_order_moves_it(row)
            out.append(f"  {row['label']!r:26s} {'MOVES' if moved else 'same'}")
            out.append(f"      first  {row['after_a']}")
            out.append(f"      again  {row['again_after']}")

    stacked = [r for r in rows if r["stack_after_a"] != "-"]
    if stacked:
        out += ["", f"the Yes arm of Process Stack?, which the reference does not hold "
                    f"({len(stacked)} rows)"]
        for row in stacked:
            out.append(f"  {row['label']!r}")
            out.append(f"      No  a  {cells[row['label']]['after_a']}")
            out.append(f"      Yes a  {row['stack_after_a']}")
    return "\n".join(out)


def report_rows(rows: list[dict[str, str]]) -> str:
    cells = effects_by_label()
    head = ["label", "klass", "differs", "verdict", "reproduces", "rec_a", "rec_b"]
    out = ["\t".join(head)]
    for row in rows:
        cell = cells.get(row["label"])
        got = reproduces(row, cell)
        out.append("\t".join([row["label"], row["klass"], row["differs"],
                              verdict(row, cell),
                              "-" if got is None else ("yes" if got else "NO"),
                              row["rec_a"], row["rec_b"]]))
    return "\n".join(out)


# ---------------------------------------------------------------- check
def check(quiet: bool = False) -> int:
    """Shape, scope, the re-derived extraction and the control — all offline."""
    findings: list[str] = []
    if not ASSET.exists():
        print(f"no asset at {ASSET.relative_to(ROOT).as_posix()}; take the launch first "
              f"(see this module's docstring)")
        return 1
    rows = load()
    planned = scope()
    cells = effects_by_label()

    labels = [r["label"] for r in rows]
    # `SCOPE_LEFT` is subtracted from the measured side before the comparison, and checked
    # separately below. A row the query stopped asking for is not the same defect as a row the
    # table is missing, and folding them together would make the message unreadable in exactly the
    # case that matters.
    in_plan = [label for label, _ in planned]
    for label, why in sorted(SCOPE_LEFT.items()):
        if label in in_plan:
            findings.append(f"SCOPE_LEFT names {label!r} and the scope query still selects it; "
                            f"delete the entry ({why})")
        # The REASON rather than the bookkeeping: the query filters to `outcome=OK`, so a row that
        # left it must be a row the reference no longer records as OK. Checking that instead of
        # `label in labels` also keeps the clause meaningful against a planted table, which is what
        # the tier-2 tests drive -- a clause that fires on every plant is a clause those tests
        # cannot isolate anything through.
        got = cells.get(label)
        if got is None:
            findings.append(f"SCOPE_LEFT names {label!r}, which the reference does not hold")
        elif got["outcome"] == "OK":
            findings.append(f"SCOPE_LEFT names {label!r} and the reference records it OK, so the "
                            f"query should be asking for it again; delete the entry ({why})")
    # `SCOPE_UNFORKED` is the same subtraction for a different reason, and its clauses check the
    # reason from two independent directions: the source scan (`macro-fork.tsv` gives the row no
    # site in `SCOPE_FAMILIES`) and #155's own launch (`differs` says the Recorder saw no checkbox).
    # A row can only sit here if both say so, which is what makes it a cross-check rather than an
    # exemption list -- and if the fix that put it here is ever wrong, the second clause is what
    # goes red, because the measurement was taken before the reading was corrected.
    forks = {r["label"]: r for r in mfk.load()}
    unforked = {label: (klass, why)
                for klass, (group, why) in SCOPE_UNFORKED.items() for label in group}
    for label, (klass, why) in sorted(unforked.items()):
        if label in in_plan:
            findings.append(f"SCOPE_UNFORKED names {label!r} and the scope query still selects it; "
                            f"delete the entry ({why})")
        fork = forks.get(label)
        if fork is None:
            findings.append(f"SCOPE_UNFORKED names {label!r}, which macro-fork.tsv does not hold")
            continue
        if fork["klass"] != klass:
            findings.append(f"SCOPE_UNFORKED files {label!r} under {klass}, and the reference "
                            f"backs it with {fork['klass']}")
        reached = _decided_families(fork) & SCOPE_FAMILIES
        if reached:
            findings.append(f"SCOPE_UNFORKED names {label!r} and its own argument reaches "
                            f"{sorted(reached)} after all, so the query should be asking for it "
                            f"again ({why})")
        got = next((r for r in rows if r["label"] == label), None)
        if got is None:
            findings.append(f"SCOPE_UNFORKED names {label!r}, which the asset does not hold -- the "
                            f"point of naming it is that its measurement is kept, not dropped")
        elif got["differs"] != "nothing recorded":
            findings.append(
                f"SCOPE_UNFORKED says {label!r} reaches no checkbox and #155 measured "
                f"differs={got['differs']!r} -- a reading and a launch disagree, and the launch "
                f"came first; read {why}")
    labels = [label for label in labels
              if label not in SCOPE_LEFT and label not in unforked]
    if labels != in_plan:
        missing = sorted(set(in_plan) - set(labels))
        extra = sorted(set(labels) - set(in_plan))
        findings.append(
            f"the table is not the scope query, in order: {len(in_plan)} planned, "
            f"{len(rows)} measured"
            + (f"; unmeasured {missing}" if missing else "")
            + (f"; not in scope {extra}" if extra else ""))

    for row in rows:
        if row["label"] not in cells:
            findings.append(f"{row['label']!r} has no row in command-effects.tsv to diff against")
        if row["outcome"] == "NOT A ROW":
            findings.append(f"{row['label']!r} is in the plan and not on the menu bar")
        if row["outcome"] == "NOT RECORDED":
            findings.append(f"{row['label']!r} was driven with no strings from phase record; "
                            f"re-run --phase record for it")

    # The extraction, re-derived. `command_effects.js` did it inside the JVM against the same
    # lines; this is the other reader of the same witness.
    macros = load_macros()
    for row in rows:
        if row["outcome"] in ("NOT A ROW", "NOT RECORDED"):
            continue
        for which in ("a", "b"):
            key = (row["label"], which)
            if key not in macros:
                findings.append(f"recorded-macros.tsv has no pass {which} for {row['label']!r}")
                continue
            got = recorded_options(macros[key], row["label"])
            want = row[f"rec_{which}"]
            shown = "-" if got is None else got
            if shown != want:
                findings.append(
                    f"{row['label']!r} pass {which}: re-deriving the recorded options from the "
                    f"committed macro gives {shown!r}, the table says {want!r}")
            if drive_string(got) != row[f"drive_{which}"] and "redaction changed" not in row["note"]:
                findings.append(
                    f"{row['label']!r} pass {which}: drive string {row[f'drive_{which}']!r} is "
                    f"not OPTIONS plus the recorded options {shown!r}")

    bad = [verdict(r, cells.get(r["label"])) for r in rows]
    outside = sorted({v for v in bad if v not in VERDICTS})
    if outside:
        findings.append(f"verdicts outside the partition: {outside}")
    # `differs` drives both `verdict` and `reproduces`, so a value outside the set would silently
    # take a row out of the ruling and out of the control at the same time.
    stray = sorted({r["differs"] for r in rows if r["differs"] not in DIFFERS and r["differs"]})
    if stray:
        findings.append(f"`differs` values outside the set: {stray}")

    # The control, and it is the only finding here that would invalidate the whole table: these
    # rows were driven with the reference's own options string, so they must land on the
    # reference's own cell.
    missed = [r["label"] for r in rows if reproduces(r, cells.get(r["label"])) is False]
    unnamed = [label for label in missed if label not in CONTROL_MISSES]
    if unnamed:
        findings.append(
            f"{len(unnamed)} row(s) driven with the reference's own options string did NOT "
            f"reproduce the committed cell and are not named in CONTROL_MISSES, so no verdict in "
            f"this table is readable until each is explained: {unnamed}")
    stale = [label for label in CONTROL_MISSES if label not in missed]
    if stale:
        findings.append(
            f"CONTROL_MISSES names {len(stale)} row(s) that now reproduce; delete them and the "
            f"reason with them, or the table reads as a standing exemption: {stale}")
    if missed:
        findings.append(f"NOTE {len(missed)} of {sum(1 for r in rows if reproduces(r, cells.get(r['label'])) is not None)} "
                        f"control row(s) miss their committed cell, each named in CONTROL_MISSES "
                        f"with what differs — see that constant for why all of them are one finding")
    # And the verdicts that matter must not rest on a row whose control failed.
    overlap = sorted({r["label"] for r in rows
                      if verdict(r, cells.get(r["label"])) == "diverges"} & set(missed))
    if overlap:
        findings.append(f"{len(overlap)} row(s) are reported as `diverges` AND miss their control, "
                        f"so their divergence cannot be attributed to the click's arguments: "
                        f"{overlap}")
    controls = sum(1 for r in rows if reproduces(r, cells.get(r["label"])) is not None)
    if controls == 0:
        findings.append("no row was driven with the reference's own options, so the table has no "
                        "control on whether the second entry still produces the reference")

    if not ENV.exists():
        findings.append(f"no env table at {ENV.relative_to(ROOT).as_posix()}")
    else:
        env = dict(tuple(ln.split("\t")[:2]) for ln in
                   ENV.read_text(encoding="utf-8").splitlines()[1:] if "\t" in ln)
        if "re-drive" not in env.get("mode", ""):
            findings.append("the env table does not say the launch took the re-drive entry, so "
                            "the reference generator may have been the thing that ran")

    text = ASSET.read_text(encoding="utf-8")
    if DIGEST and digest(text) != DIGEST:
        findings.append(f"asset digest {digest(text)} != pinned {DIGEST}")

    hard = [f for f in findings if not f.startswith("NOTE")]
    if not quiet:
        for finding in findings:
            print(finding)
        print(f"\n{len(hard)} finding(s)")
    return 1 if hard else 0


#: The committed table's digest. A *measured* asset, so this is a ratchet against an edit rather
#: than a re-derivation check: `--write` does not exist here and cannot, because the only way to
#: produce these rows is a Fiji launch.
DIGEST = "aa95569f9311498784a012de5c104c85f3c269408d9e06158c0dc45d0d33c12c"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", action="store_true",
                    help=f"write build/rd155/{PLAN_NAME}, then launch tools/command_effects.js")
    ap.add_argument("--phase", choices=PHASES,
                    help="which phase the plan names; the two are two launches by design")
    ap.add_argument("--smoke", action="store_true",
                    help=f"plan only the {len(SMOKE)} chosen smoke rows; what is dropped is "
                         f"written into the plan file")
    ap.add_argument("--rows", action="store_true", help="the per-row table")
    ap.add_argument("--check", action="store_true", help="shape, scope, extraction and control")
    args = ap.parse_args(argv)

    if args.check:
        return check()
    if args.plan:
        if not args.phase:
            ap.error("--plan needs --phase record or --phase drive")
        path = write_plan(args.phase, smoke=args.smoke)
        rows = [r for r in scope() if not args.smoke or r[0] in SMOKE]
        seven = sum(1 for _, p in rows if "stack" in p)
        print(f"wrote {path}: phase {args.phase}, {len(rows)} row(s), "
              f"{seven} of them with the `stack` pass")
        if args.phase == "drive" and not STRINGS.exists():
            print(f"WARNING: {STRINGS.relative_to(ROOT).as_posix()} does not exist — the drive "
                  f"phase will refuse. Run --phase record first.")
        return 0
    if not ASSET.exists():
        print(f"no asset at {ASSET.relative_to(ROOT).as_posix()} yet; "
              f"{len(scope())} row(s) in scope by query")
        return 0
    if args.rows:
        print(report_rows(load()))
        return 0
    print(report(load()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
