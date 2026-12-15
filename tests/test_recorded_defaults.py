"""What a click's dialogs answer, held to the asset and to the script that wrote it.

[#155](https://github.com/aseeber/PyFiji/issues/155) re-drives 92 named rows with the `Recorder`
on, so ij1 writes down the default each dialog widget carries, and then drives each row
with those arguments and diffs the observable against the committed cell. `tools/command_effects.js`
took the measurement; `tools/recorded_defaults.py` plans it, rules on it and re-reads it.

THREE TIERS, AND THE SECOND IS WHERE THIS TICKET'S RISK LIVES
=============================================================
1. **The assets agree with themselves** — the scope is the query it claims to be, the verdicts
   partition, and every `rec_*` re-derives from the committed macro lines. Offline.
2. **The instrument discriminates, and the control fires.** A re-drive that quietly reproduced
   the reference for a *harness* reason would report `covers the click arm` for all 92 rows and
   look like a result. So `recorded_options` is fired at every shape `Recorder.saveCommand` can
   write, in both directions, and the table's own control — the rows driven with the reference's
   own options string, which must land on the reference's own cell — is asserted to exist and to
   pass. An empty control is a finding, not a pass.
3. **The two spellings of one contract agree.** The plan directory and the plan file name are
   named in a `.py` and in a `.js`, and a contract spelt twice is a contract that drifts.
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import macro_fork as mfk
import recorded_defaults as rd

REPO = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO / "tools" / "command_effects.js"

#: The scope, and both halves of it. 90 rows reach a `checkbox` or `checkbox-group` site at
#: `verdict=one arm of two` and `outcome=OK`; the seven invariant `IJ.setupDialog` rows of
#: `the-macro-fork.md` §6 are the other half, and two of them (`Reciprocal`, `Abs`) have no
#: checkbox at all — which is why the union is 92 and not 90.
#: 89 until #164, and the fourteen it lost are the whole of that ticket: `macro_fork` had been
#: treating a method *named* `showDialog` as one the framework calls, so every `addCheckbox` inside
#: one was attributed to every row of the class. `recorded_defaults.SCOPE_UNFORKED` names them by
#: class with the guard each one cannot pass, and `check()` holds every entry to two independent
#: reasons -- the source scan and #155's own `differs` column.
CHECKBOX_ROWS = 75
SEVEN = 7
#: 92 until #185 re-took the effect reference: the scope is a query filtered to `outcome=OK`, and
#: the four `GelAnalyzer` rows came back `TIMED OUT`, so the query stopped asking for them. They are
#: still measured and still in the asset -- `recorded_defaults.SCOPE_LEFT` names them, and `check()`
#: asserts each is in the table and out of the plan. So the asset is 92 rows and the plan is 88, and
#: the difference is exactly that set.
#:
#: **91 until #164, and 77 now.** Fourteen rows left and **none joined**, which is the half of
#: #164's brief that says do not widen the scope silently. The asset still holds its 92 measured
#: rows, so the difference is now `SCOPE_LEFT` (1) plus `SCOPE_UNFORKED` (14).
SCOPE_ROWS = 77


# ---------------------------------------------------------------- tier 1: the assets
def test_scope_is_the_query_and_not_a_list():
    """Every planned row is in scope for a reason `macro-fork.tsv` still says out loud."""
    rows = mfk.load()
    by_label = {r["label"]: r for r in rows}
    planned = rd.scope()
    assert len(planned) == SCOPE_ROWS
    assert len({label for label, _ in planned}) == SCOPE_ROWS, "a label planned twice"

    checkbox = seven = 0
    for label, passes in planned:
        row = by_label[label]
        families = set(row["families"].split("+")) if row["families"] != "-" else set()
        in_checkbox = (row["verdict"] == "one arm of two" and row["outcome"] == "OK"
                       and bool(families & rd.SCOPE_FAMILIES))
        in_seven = (row["tier"] == "invariant" and row["outcome"] == "OK"
                    and "setup-dialog" in families)
        assert in_checkbox or in_seven, f"{label!r} is planned for no reason"
        checkbox += in_checkbox
        seven += in_seven
        assert ("stack" in passes) == in_seven, f"{label!r}'s stack pass does not match the seven"
    # 90 checkbox rows before #185, 89 after it, and 75 after #164. #185's one was a `GelAnalyzer`
    # row that came back `TIMED OUT`, so the `outcome == "OK"` clause stopped selecting it; its
    # three siblings timed out on the re-take's *first* run and returned on the second -- see
    # `cell_reproducibility.CENSUS` -- so which of the four leaves is a coin and the committed
    # reference is one toss of it. #164's fourteen are a different kind of departure: their outcome
    # did not move at all, their *reach* did, and they leave because the checkbox they were charged
    # with sits behind a guard their argument cannot pass.
    #
    # **The seven `setup-dialog` rows are untouched through both**, which is what says neither
    # movement is the family query drifting: every one of those 24 sites is in a method the
    # framework really does call, so the fix that took fourteen rows out of the checkbox arm could
    # not touch this one.
    assert (checkbox, seven) == (CHECKBOX_ROWS, SEVEN)


def test_the_plan_is_in_the_references_own_order():
    """Not sorted: a plan in reference order re-drives rows in the order the cells were measured."""
    order = [r["label"] for r in mfk._read_tsv(rd.EFFECTS)]
    planned = [label for label, _ in rd.scope()]
    assert planned == [label for label in order if label in set(planned)]


def test_the_seven_are_the_macro_forks_seven():
    """The stack pass goes to §6's population and to nothing else."""
    stacked = {label for label, passes in rd.scope() if "stack" in passes}
    assert stacked == {"Remove Outliers...", "Options...", "Reciprocal", "Abs",
                       "Show Circular Masks...", "Image Calculator...", "Analyze Particles..."}


def test_a_trailing_space_in_a_label_survives_the_plan(tmp_path):
    """`Table... ` is a real row and ij1 disambiguates it from `Table...` by that space alone.

    The plan is `label<TAB>passes` precisely so the label needs no trimming, and
    `command_effects.js:readPlan` splits on the first tab for the same reason.
    """
    path = rd.write_plan("record", tmp_path)
    lines = path.read_text(encoding="utf-8").splitlines()[2:]
    assert "Table... \trecord,drive" in lines


def test_the_plan_names_its_phase_and_refuses_any_other(tmp_path):
    """Two phases, two launches, and the script throws on a plan that names neither.

    The one-loop shape — record a row then immediately drive it — is the shape the control refused:
    a drive pass that follows two record passes of the same row is that row's *third* invocation in
    the JVM, and the committed cell it is diffed against is a *first*.
    """
    for phase in rd.PHASES:
        head = rd.write_plan(phase, tmp_path).read_text(encoding="utf-8").splitlines()
        assert head[1] == f"#phase {phase}"
    with pytest.raises(ValueError):
        rd.write_plan("both", tmp_path)
    text = SCRIPT.read_text(encoding="utf-8")
    assert 'no `#phase record` or `#phase drive`' in text
    assert 'if (plan.phase === "record") {' in text


# ---------------------------------------------------------------- tier 2: the instrument
#: Every shape `Recorder.saveCommand` can write for a row, and what the extraction owes each. The
#: four non-`run` shapes are not failures: `saveCommand` rewrites `Open...`/`URL...` into
#: `open(path)` (`:585`), every Save As row into `saveAs(fmt, path)` (`:591-598`), `Image...` into
#: `newImage(...)` (`:600`), and the four window-toggling rows into a commented-out `//run(...)`
#: (`:652-653`). A row whose own code calls `IJ.run` also loses its line.
SHAPES = [
    (["run(\"Median...\", \"radius=2 stack\");"], "Median...", "radius=2 stack"),
    (["run(\"Select None\");"], "Select None", ""),
    (["open(\"<tmp>/o.tif\");"], "Open...", None),
    (["saveAs(\"Tiff\", \"<tmp>/o.tif\");"], "Save", None),
    (["//run(\"Threshold...\");"], "Threshold...", None),
    ([], "Median...", None),
    # The rename table: the line carries ij1's name, the caller asks by the menu's.
    (["run(\"Duplicate...\", \"title=x\");"], "Duplicate Image...", "title=x"),
    (["run(\"Add Shortcut... \", \"command=[Blobs]\");"], "Add Shortcut by Name... ",
     "command=[Blobs]"),
    # A nested command's line is not the outer row's, even when it is the only one.
    (["run(\"Select None\");"], "Median...", None),
    # Last match wins: `Executer.run` calls `saveCommand` after `runCommand` returns, so the
    # outer row's own line is the last one a nested command could not have written.
    (["run(\"Median...\", \"radius=1\");", "run(\"Median...\", \"radius=2 stack\");"],
     "Median...", "radius=2 stack"),
    # A bracketed value holding a separator, which is why the macro asset is long-format.
    (["run(\"Scale Bar...\", \"location=[Lower Right] color=White\");"], "Scale Bar...",
     "location=[Lower Right] color=White"),
    # An escaped quote inside the options, which the pattern has to carry rather than stop at.
    (["run(\"Label...\", \"format=[Text] text=[say \\\"hi\\\"]\");"], "Label...",
     "format=[Text] text=[say \\\"hi\\\"]"),
    # Leading whitespace, which `saveCommand` really does write: its non-ascii warning line is
    # indented two spaces (`Recorder.java:687`), so a reader that does not strip loses any line ij1
    # chose to indent. The pattern is anchored, so the strip is what makes the anchor safe.
    (["  run(\"Median...\", \"radius=2\");"], "Median...", "radius=2"),
    (["	run(\"Median...\", \"radius=2\");"], "Median...", "radius=2"),
]


@pytest.mark.parametrize("lines,label,want", SHAPES)
def test_recorded_options_reads_every_shape_savecommand_writes(lines, label, want):
    assert rd.recorded_options(lines, label) == want


def test_a_ticked_checkbox_is_a_bare_key_and_an_unticked_one_is_a_blank():
    """`recordCheckboxOption` is the whole instrument, and its two arms look like this.

    `GenericDialog.java:1261-1269`: a box whose `cb.getState()` is true records its label as a bare
    key, a false one records `" "` if nothing else has been recorded yet. So a row whose every
    widget defaulted clear yields `" "` and one with a defaulted-ticked box yields the key — and
    `drive_string` has to tell those apart, because the first adds nothing to the reference's own
    string and the second does.

    Note the arm it does **not** have: nothing records the macro-computed value. That is why this
    instrument reads widget defaults and not clicks — see the module docstring.
    """
    clear = rd.recorded_options(['run("Conversions...", " ");'], "Conversions...")
    ticked = rd.recorded_options(['run("Text Window", "name=Untitled menu");'], "Text Window")
    assert clear == " "
    assert rd.drive_string(clear) == rd.OPTIONS_SHOWN, "a blank must add nothing"
    assert rd.drive_string(ticked) == f"{rd.OPTIONS_SHOWN} name=Untitled menu"


def test_drive_string_changes_exactly_one_variable():
    """The reference's own options stay in front, so the only difference is what a click adds."""
    assert rd.drive_string(None) == rd.OPTIONS_SHOWN
    assert rd.drive_string("") == rd.OPTIONS_SHOWN
    assert rd.drive_string("   ") == rd.OPTIONS_SHOWN
    driven = rd.drive_string("radius=2 stack")
    assert driven.startswith(rd.OPTIONS_SHOWN + " ")
    assert driven[len(rd.OPTIONS_SHOWN) + 1:] == "radius=2 stack"


#: A row that added nothing and reproduced the cell; one that added a key and reproduced it; one
#: that added a key and did not. The three verdicts, and the fourth is the unmeasured outcome.
def _row(**kw):
    base = {"label": "X", "klass": "k", "outcome": "OK", "differs": "both",
            "after_a": "a", "after_b": "b",
            "drive_a": f"{rd.OPTIONS_SHOWN} k", "drive_b": f"{rd.OPTIONS_SHOWN} k",
            "stack_after_a": "-", "note": ""}
    base.update(kw)
    return base


def test_the_three_verdicts_and_the_unmeasured_one():
    cell = {"after_a": "a", "after_b": "b"}
    assert rd.verdict(_row(), cell) == "covers the click arm"
    assert rd.verdict(_row(after_a="moved"), cell) == "diverges"
    assert rd.verdict(_row(differs="neither"), cell) == "no fork after all"
    # The two that leave the fork open, and they are different findings: nothing was recorded at
    # all, against recorded into a macro shape this cannot feed back.
    assert rd.verdict(_row(differs="nothing recorded"), cell) == "the Recorder is silent"
    assert rd.verdict(_row(differs="no run line"), cell) == "recorded another shape"
    assert rd.verdict(_row(outcome="TIMED OUT"), cell) == "not measured"
    assert rd.verdict(_row(), None) == "not measured"
    # Both after-sides are compared, not just a: a row that matches on the 8-bit specimen and moves
    # on the 16-bit one diverges, and the mutation pass is what noticed no case pinned that.
    assert rd.verdict(_row(after_b="moved"), cell) == "diverges"
    # `THREW` is measured: a row that refuses by name has an observable, and the reference tiers it.
    assert rd.verdict(_row(outcome="THREW"), cell) == "covers the click arm"
    assert rd.verdict(_row(outcome="NO INSTRUMENT"), cell) == "covers the click arm"
    for row in (_row(), _row(after_a="moved"), _row(differs="neither")):
        assert rd.verdict(row, cell) in rd.VERDICTS


def test_the_control_is_only_claimed_where_the_reference_string_was_driven():
    """`reproduces` is `None` unless the row was driven with `OPTIONS` and nothing more.

    That is what makes it a control rather than a restatement: a row whose drive string differs
    from the reference's cannot say whether the harness still reproduces the reference.
    """
    cell = {"after_a": "a", "after_b": "b"}
    plain = _row(drive_a=rd.OPTIONS_SHOWN, drive_b=rd.OPTIONS_SHOWN, differs="neither")
    assert rd.reproduces(plain, cell) is True
    assert rd.reproduces(_row(**{**plain, "after_b": "moved"}), cell) is False
    assert rd.reproduces(_row(), cell) is None, "a row that added a key has no control"
    assert rd.reproduces(plain, None) is None
    # The gate is `differs`, computed in the JVM from the raw strings, and not the redacted
    # `drive_*` columns: a row whose recorded options were real but whose redaction blanked them
    # would look like a control while its pass carried extra keys.
    faked = _row(drive_a=rd.OPTIONS_SHOWN, drive_b=rd.OPTIONS_SHOWN, differs="both")
    assert rd.reproduces(faked, cell) is None, "the redacted columns must not grant a control"
    for silent in ("nothing recorded", "no run line"):
        assert rd.reproduces(_row(**{**plain, "differs": silent}), cell) is True


def test_the_writeback_detector_needs_both_terms():
    """`rec_a != rec_b` alone is not the signal, and neither is `differs` alone.

    A checkbox default is specimen-independent, so two passes recording different arguments means
    the row wrote its own macro answer back into the static its default came from —
    `Options.java:174` reads `ImageConverter.getDoScaling()` and `:186` writes it from
    `getNextBoolean()`, which under macro options is false. Both terms are required: equal strings
    are no writeback whatever `differs` says, and `both`/`neither` means the two passes agree.
    """
    assert rd.wrote_back_its_own_default(_row(rec_a="scale", rec_b=" ", differs="a only"))
    assert not rd.wrote_back_its_own_default(_row(rec_a="scale", rec_b="scale", differs="both"))
    assert not rd.wrote_back_its_own_default(_row(rec_a=" ", rec_b=" ", differs="neither"))
    assert not rd.wrote_back_its_own_default(_row(rec_a="x", rec_b="y", differs="both"))


def test_the_dlg_tolerance_is_named_and_narrow():
    """One term of the observable is a race, and the tolerance for it may not reach any other.

    `command_effects.js`'s dismisser polls for a showing `Dialog`, so whether it *sees* one that ij1
    opens and closes inside a poll interval is timing. The modulo reading exists for that and must
    not forgive a real difference.
    """
    cell = {"after_a": "wins=Results|B&C; undo=0", "after_b": "wins=Results; undo=1"}
    plain = _row(differs="neither", after_a=cell["after_a"], after_b=cell["after_b"])
    assert rd.reproduces_modulo_dlg(plain, cell) is True

    # A `dlg=` term gained on one side and lost on the other: both forgiven, both still reported.
    gained = _row(**{**plain, "after_a": cell["after_a"] + "; dlg=ContrastAdjuster[B&C]"})
    lost = _row(**{**plain, "after_b": "wins=Results"})
    assert rd.reproduces(gained, cell) is False
    assert rd.reproduces_modulo_dlg(gained, cell) is True
    assert rd.reproduces_modulo_dlg(lost, cell) is False, "only the dlg term is forgiven"

    # And it is a term, not a substring: a pixel digest that happens to contain `dlg` is untouched.
    assert rd.without_dlg("img.px=dlg12345; undo=0") == "img.px=dlg12345; undo=0"
    assert rd.without_dlg("undo=0; dlg=X[y]") == "undo=0"
    assert rd.without_dlg("dlg=X[y]; undo=0") == "undo=0"
    assert rd.reproduces_modulo_dlg(plain, None) is None


def test_the_same_specimen_twice_is_the_control_that_isolates_run_order():
    """`again` varies one thing: whether the row has run before. Everything else varies two.

    `None` where the pass was not taken, so a row without the control cannot accidentally claim it.
    """
    assert rd.invocation_order_moves_it(_row(again_after="moved")) is True
    assert rd.invocation_order_moves_it(_row(again_after="a")) is False
    assert rd.invocation_order_moves_it(_row(again_after="-")) is None
    assert rd.invocation_order_moves_it(_row()) is None, "no again column means no claim"


def test_the_again_control_predicted_four_corrections_and_got_three_and_a_coin():
    """The `again` set is spent, and this is the assertion that says it was right.

    This test used to read the four rows off `command-effects.tsv` and assert each was tiered
    `specimen-dependent` on a difference `after_b` did not have -- which is what made the control
    worth a pass. The control found that invocation order alone moves the observable, #163 built
    its screen on that, and #185 re-took the reference one specimen per launch.

    **Three of the four are `invariant` now, and the fourth is a coin.** `Color Balance...`
    corrected on the first of #185's two re-take runs and did not on the second, with nothing
    changed between them -- the only field its two launches disagree on is `dlg`, and whether a
    120 ms sweep catches a dialog is not a measurement. So the control's diagnosis holds for all
    four and the *tier* settled for three; `run_order_tiers.SETTLED` carries those three and
    `KNOWN` carries the fourth with that reason. Neither table was changed to make any of it so.
    """
    cells = rd.effects_by_label()
    settled = [l for l in rd.AGAIN if l != "Color Balance..."]
    for label in settled:
        assert cells[label]["tier"] == "invariant", label
        assert cells[label]["after_a"] == cells[label]["after_b"], label
    assert len(settled) == 3
    assert cells["Color Balance..."]["tier"] == "specimen-dependent"
    assert set(rd.AGAIN) <= {label for label, _ in rd.scope()}
    for label, passes in rd.scope():
        assert ("again" in passes) == (label in rd.AGAIN), label


def test_the_nine_rows_the_prediction_got_wrong_cannot_reach_the_site():
    """The offline prediction was nine; the source says **one**, and the measurement said so first.

    `NewPlugin:158` is `addCheckbox("Menu Bar", true)` — the only literal `true` among the tree's
    eight that a reference row reaches. The prediction attributed it to all nine `NewPlugin` rows
    because `macro_fork` treated a method *named* `showDialog` as one the framework calls, which is
    right for an `ExtendedPlugInFilter` and wrong for a plain `PlugIn` whose `showDialog` is a
    helper. `NewPlugin.run` calls it only under `arg.equals("text+dialog") || type==TABLE`.

    **This test said "two of the nine" until #164 and that was one too many.** The reading was
    right about the source and never checked the arguments: `type==TABLE` is set by
    `arg.equals("table")`, and *no `NewPlugin` row carries `table`* — the menu row that does,
    `Table... `, is filed under `ij.plugin.SimpleCommands` in the reference, and reaches `NewPlugin`
    through `Executer.java:174`'s label-keyed `IJ.runPlugIn`. So one of the nine reaches `:158`, and
    a tenth row reaches it from outside the class by a hand-off no basis in this tool can see —
    `scan_handoffs` resolves a *fully-qualified target* and `Executer` is not a row's class. That
    blind spot is #142's hand-off resolution, named here because this is where it costs something.

    Asserted against the source *and* now against the tool, because the tool agrees: the reading
    was the evidence that the fix was worth making, and the fix is what makes the two agree.
    """
    path = mfk.TREE / "plugin" / "NewPlugin.java"
    if not path.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    calls = [i for i, ln in enumerate(lines) if "showDialog()" in ln and "public" not in ln
             and "gd." not in ln]
    assert len(calls) == 1, "NewPlugin no longer calls its own showDialog exactly once"
    guard = lines[calls[0] - 1]
    assert 'arg.equals("text+dialog")' in guard and "type==TABLE" in guard

    # The gate: `showDialog` is not an entry point here, and the guard `arg_reach` always found is
    # now the only way in. `run` stays one, so the seed narrowed rather than emptied.
    assert mfk.entry_methods(lines) == frozenset({"run"})
    per_arg, structural = mfk.arg_reach(lines)
    assert "showDialog" not in structural
    assert per_arg['equals:text+dialog'] >= {"showDialog"}

    # And per row: exactly one of the nine reaches the site, on the `arg` basis, and it is the one
    # whose argument is the guard's literal. Read off the asset, so this holds with no tree too.
    rows = [r for r in mfk.load() if r["klass"] == "ij.plugin.NewPlugin"]
    assert len(rows) == 9
    reaching = {r["arg"]: r for r in rows if "NewPlugin.showDialog" in r["sites"]}
    assert set(reaching) == {"text+dialog"}
    assert all(part.startswith("arg:") for part in reaching["text+dialog"]["sites"].split("|")
               if "NewPlugin.showDialog" in part)
    assert "table" not in {r["arg"] for r in rows}, \
        "a NewPlugin row now carries `table`, so `type==TABLE` reaches showDialog for it too"

    # #155 measured it before the reading was corrected, and this is the row-for-row agreement.
    driven = {r["label"]: r["differs"] for r in rd.load()}
    assert driven["Text Window..."] == "both"
    assert {driven[r["label"]] for r in rows
            if r["arg"] != "text+dialog"} == {"nothing recorded"}


# ---------------------------------------------------------------- tier 3: the two spellings
def test_no_nashorn_instrument_holds_a_nul_byte():
    """A NUL in source makes `grep -I` skip the whole file, which has cost this repo before.

    `docs/agents/measuring.md` records it as the reason a redaction leak in
    `tools/slice_reference.js` was invisible to every grep ever run — there the NULs are deliberate
    (PNM header specimens) and the sweep reads bytes instead. Here one arrived by accident: a
    whitespace-only string literal in `command_effects.js` was written as a NUL, and `tsv()`'s C0
    collapse mapped it back to a space on disk, so the data was right and the source was not.
    `NO_LINE = String.fromCharCode(32)` is the fix; this is the ratchet.

    Scoped to the files this ticket touches plus every `tools/*.js`, with the one file that holds
    NULs on purpose named rather than excluded by a pattern.
    """
    deliberate = {"slice_reference.js"}
    offenders = []
    for path in sorted((REPO / "tools").glob("*.js")):
        if path.name in deliberate:
            assert b"\x00" in path.read_bytes(), \
                f"{path.name} is listed as holding NULs on purpose and no longer does"
            continue
        if b"\x00" in path.read_bytes():
            offenders.append(path.name)
    assert not offenders, f"NUL byte(s) in {offenders}"


def test_the_plan_directory_is_the_same_path_in_both_files():
    """`RD_DIR` in the script and `PLAN_DIR` here, or the launch reads a plan nobody wrote."""
    text = SCRIPT.read_text(encoding="utf-8")
    match = re.search(r'var RD_DIR = REPO \+ "(/[^"]+)";', text)
    assert match, "command_effects.js no longer declares RD_DIR"
    assert match.group(1) == "/" + rd.PLAN_DIR.relative_to(REPO).as_posix()


def test_the_plan_file_name_is_the_same_in_both_files():
    text = SCRIPT.read_text(encoding="utf-8")
    assert f'RD_DIR + "/{rd.PLAN_NAME}"' in text


def test_the_options_string_is_the_scripts_own_redacted():
    """`OPTIONS_SHOWN` is what `path()` makes of `command_effects.js:OPTIONS`.

    The script builds `"path=" + W + "/o.tif"` and redacts `W` to `<tmp>`, so this constant is
    that value and not a guess at it. A drift here would make every `drive_*` comparison and the
    whole control silently vacuous, because `reproduces` tests string equality against it.
    """
    text = SCRIPT.read_text(encoding="utf-8")
    assert 'var OPTIONS = "path=" + W + "/o.tif";' in text
    assert 't = t.split(W).join("<tmp>");' in text
    assert rd.OPTIONS_SHOWN == "path=<tmp>/o.tif"


def test_macro_lines_are_redacted_inside_their_literals():
    """`path()` collapses to the end of a *line*; a macro line needs the end of a *literal*.

    The first smoke launch turned `//setThreshold(51, 199);` into a bare `<elsewhere>` because
    `//s` matches the UNC pattern at line start, taking the method name and the closing `");` with
    a path that was not there. There is no Python counterpart to assert against — the redaction
    runs inside the JVM — so what is asserted here is that the confinement exists and that the
    unbalanced-quote case still falls back to redacting the whole line, which is the direction that
    fails towards *more* redaction.
    """
    text = SCRIPT.read_text(encoding="utf-8")
    assert "function redactMacroLine(line) {" in text
    body = text[text.index("function redactMacroLine(line) {"):]
    body = body[:body.index("\n}\n") + 3]
    assert "if (parts.length % 2 === 0) return path(line);" in body
    assert "for (var i = 1; i < parts.length; i += 2) parts[i] = path(parts[i]);" in body
    assert "out.shown.push(redactMacroLine(raw[i]));" in text, \
        "recordPass no longer redacts its committed lines through the confined path"


def test_the_script_never_writes_the_reference_table_in_redrive_mode():
    """The re-drive halts, and that is what keeps `command-effects.tsv` byte-identical.

    `tsvw` is opened in append mode near the top of the script, so a re-drive that fell through
    into the reference walk would add rows to the committed reference. The guarantee is
    structural: the branch ends in `Runtime.getRuntime().halt`, before the controls and the walk.
    """
    text = SCRIPT.read_text(encoding="utf-8")
    branch = text.index("if (plan !== null) {")
    controls = text.index("var CONTROLS = [")
    assert branch < controls
    assert "Runtime.getRuntime().halt(rdHalted ? 4 : 0);" in text[branch:controls]


def test_the_setup_dialog_recording_sites_are_below_the_macro_return():
    """#155's own premise, checked against the source: the Recorder cannot answer that fork.

    The ticket and `the-macro-fork.md` §9 both say `IJ.setupDialog` records `stack`/`slice`, so
    the recorded string would settle *Process Stack?* as well. Both sites are **after** the
    `macroOptions!=null` early return, so under the reference's door they are unreachable — which
    is why the seven get a third pass with `stack` appended instead.
    """
    tree = mfk.TREE / "IJ.java"
    if not tree.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    lines = tree.read_text(encoding="utf-8", errors="replace").splitlines()
    start = next(i for i, ln in enumerate(lines) if "public static int setupDialog" in ln)
    # A brace walk, not "the first line that is just `}`" — the method's own body closes half a
    # dozen inner blocks that way, and stopping at the first of them truncated the body above the
    # line under test, so the search raised `StopIteration` instead of failing with a reason.
    depth, end = 0, len(lines)
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0 and i > start:
            end = i
            break
    body = lines[start:end + 1]
    ret = next(i for i, ln in enumerate(body) if "if (macroOptions!=null) {" in ln)
    records = [i for i, ln in enumerate(body) if "Recorder.recordOption(" in ln]
    assert len(records) == 2, "setupDialog no longer has exactly two recording sites"
    assert all(i > ret for i in records), "a recording site is now reachable under macro options"


def test_process_stacks_focused_button_is_yes():
    """The arm a default-accepting dismissal reaches, and the reference does not hold it.

    `YesNoCancelDialog` has no OK — three buttons and the user picks one — so "accepts every
    dialog default" has no meaning there unless the focus is read. It is Yes at construction, Yes
    again on first paint, and `VK_ENTER` falls through to `yesPressed` unless Cancel or No holds
    focus. So the missing arm is the *likelier* click, not the rarer one.
    """
    path = mfk.TREE / "gui" / "YesNoCancelDialog.java"
    if not path.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    text = path.read_text(encoding="utf-8", errors="replace")
    assert "yesB.requestFocusInWindow();" in text
    assert "yesB.requestFocus();" in text
    assert re.search(r"noB\.isFocusOwner\(\)\) \{\s*closeDialog\(\);\s*\} else \{\s*"
                     r"yesPressed = true;", text), "VK_ENTER no longer falls through to Yes"


# ---------------------------------------------------------------- the measured asset
requires_asset = pytest.mark.skipif(not rd.ASSET.exists(),
                                    reason="#155's launch has not been taken in this tree")


@requires_asset
def test_the_table_is_the_scope_less_what_left_it_and_the_check_passes():
    """The asset is the scope query plus `SCOPE_LEFT`, and the difference is exactly that set.

    Asserted as a set difference rather than by count, because a row silently swapped for another
    would keep the count and change the table.
    """
    rows = rd.load()
    measured = [r["label"] for r in rows]
    planned = [label for label, _ in rd.scope()]
    unforked = {label for group, _ in rd.SCOPE_UNFORKED.values() for label in group}
    left = set(rd.SCOPE_LEFT) | unforked
    assert [l for l in measured if l not in left] == planned
    assert set(measured) - set(planned) == left
    # The two departures do not overlap, or one row would be excused twice and a stale entry in
    # either could hide behind the other.
    assert not (set(rd.SCOPE_LEFT) & unforked)
    assert rd.check(quiet=True) == 0


@requires_asset
def test_every_recorded_string_re_derives_from_the_committed_macro():
    """Two readers of one witness: the JVM's extraction and this module's must agree."""
    macros = rd.load_macros()
    for row in rd.load():
        for which in ("a", "b"):
            got = rd.recorded_options(macros[(row["label"], which)], row["label"])
            assert ("-" if got is None else got) == row[f"rec_{which}"], row["label"]


@requires_asset
def test_the_generator_control_exists_and_passes():
    """Rows driven with the reference's own options must land on the reference's own cell.

    Without this every other verdict is unreadable — a `diverges` could be the second entry in
    `command_effects.js` rather than the click's arguments — and an *empty* control is the same
    failure wearing a pass, so the count is asserted too.
    """
    cells = rd.effects_by_label()
    got = [rd.reproduces(r, cells.get(r["label"])) for r in rd.load()]
    assert got.count(True) > 0, "no row carries the control"
    assert got.count(None) + got.count(True) + got.count(False) == len(got)
    assert got.count(True) + got.count(False) == CONTROL_ROWS
    assert got.count(True) == CONTROL_REPRODUCES
    # Every miss is named with what differs, and nothing named still reproduces.
    missed = {r["label"] for r in rd.load()
              if rd.reproduces(r, cells.get(r["label"])) is False}
    assert missed == set(rd.CONTROL_MISSES), missed ^ set(rd.CONTROL_MISSES)
    # And no `diverges` verdict rests on a row whose control failed.
    diverged = {r["label"] for r in rd.load()
                if rd.verdict(r, cells.get(r["label"])) == "diverges"}
    assert not (diverged & missed), diverged & missed


@requires_asset
def test_the_verdicts_partition_the_table():
    cells = rd.effects_by_label()
    rows = rd.load()
    tally = collections.Counter(rd.verdict(r, cells.get(r["label"])) for r in rows)
    assert sum(tally[v] for v in rd.VERDICTS) == len(rows)
    assert tally["not measured"] == NOT_MEASURED
    assert {k: tally[k] for k in rd.VERDICTS} == VERDICT_ROWS


@requires_asset
def test_the_seven_carry_the_yes_arm():
    """A cell nothing else in the repo holds: the whole stack, not one plane of it."""
    stacked = {r["label"] for r in rd.load() if r["stack_after_a"] != "-"}
    assert stacked == {label for label, p in rd.scope() if "stack" in p}


#: Pinned once the launch is taken, so a re-run that loses a row fails rather than shrinking.
#: One row: `Animation Options...`, whose click arguments carry `start`, so both of its drive passes
#: spend the full per-command timeout before `quiesce` stops the animation and neither returns an
#: outcome a tier can be read from. The click's effect there really is *an animation is now running*,
#: which is what the reference records for `Start Animation [\]` too.
NOT_MEASURED = 1

#: The verdicts, pinned. `diverges` is the headline: rows whose committed cell describes a behaviour
#: a click does not produce. `the Recorder is silent` is the instrument's own limit and is the
#: largest bucket, which is worth more to a ticket author than a smaller one would have been.
#:
#: **Unmoved by #185, and that is worth a sentence.** Every verdict here is relative to a committed
#: cell and this table's drive pass was recorded against the *one-JVM* reference, so a re-take that
#: corrected nine tiers could easily have moved several of these. It moved none: the rows whose
#: reference cells changed are not the rows this table measures, except through `CONTROL_MISSES`,
#: where three verdicts did move and are explained.
VERDICT_ROWS = {
    "no fork after all": 3,
    "covers the click arm": 28,
    "diverges": 12,
    "the Recorder is silent": 44,
    "recorded another shape": 4,
    "not measured": 1,
}

#: The control: 51 rows driven with the reference's own options string, 42 reproducing its cell
#: exactly and 9 missing it — every one named in `recorded_defaults.CONTROL_MISSES` with what
#: differs. A control with no misses would be the stronger result; a control whose misses are
#: counted but unnamed would be the weaker one, and this is neither.
#:
#: **43 until #185, and the net of one hides three movements.** `New Hyperstack...` started
#: reproducing, which is the best single result either ticket produced: the reference moved to agree
#: with this table's own re-drive, having disagreed with it before. `Point Tool...` and
#: `Window/Level...` stopped, for the mirror reason -- the artefact they had reproduced by accident
#: is gone from the reference. So the control did not get worse; it got *older*, and the constant it
#: points at says which of the three is which.
CONTROL_ROWS = 51
CONTROL_REPRODUCES = 42

# ------------------------------------------------- tier 2b: the checks fire at a planted case
# **A guard that the committed data never trips cannot be killed by that data.** The mutation pass
# found exactly that: six mutants that delete a `--check` finding survived, because `--check` reports
# no hard findings against a healthy table and so removing a test for an illness nobody has changes
# nothing. Each of these plants the illness. `check` is driven through monkeypatched readers rather
# than a filesystem fixture, because what is under test is its decision-making and not its IO.
def _plant(monkeypatch, rows, *, scope=None, macros=None, cells=None, digest=None, misses=None,
           scope_left=None, scope_unforked=None, forks=None):
    """Point `recorded_defaults.check` at a hand-built table and run it quietly.

    `CONTROL_MISSES` is emptied by default: it names the real rows that miss their cell, and a
    planted table has none of them, so leaving it in place would fire the stale-name guard on every
    case below and every one would pass for the wrong reason. That guard gets its own planted case.

    `SCOPE_LEFT` is emptied for exactly the same reason, and #185 is why it exists: it names the four
    `GelAnalyzer` rows the scope query stopped asking for when their outcome became `TIMED OUT`. A
    planted table holds none of them either, so its guard would fire on every case here. It also
    gets its own planted case.

    `SCOPE_UNFORKED` is emptied on the same rule, and #164 is why: it names fourteen real rows whose
    argument cannot reach a checkbox. `forks` stands in for `macro_fork.load()`, which its guard
    reads for the *reason* — without it a planted case could only ever assert bookkeeping, which is
    the failure `SCOPE_LEFT`'s own comment describes.
    """
    labels = [r["label"] for r in rows]
    monkeypatch.setattr(rd, "CONTROL_MISSES", {} if misses is None else misses)
    monkeypatch.setattr(rd, "SCOPE_LEFT", {} if scope_left is None else scope_left)
    monkeypatch.setattr(rd, "SCOPE_UNFORKED", {} if scope_unforked is None else scope_unforked)
    if forks is not None:
        monkeypatch.setattr(mfk, "load", lambda path=None: forks)
    monkeypatch.setattr(rd, "load", lambda path=None: rows)
    monkeypatch.setattr(rd, "scope", lambda: scope if scope is not None
                        else [(label, "record,drive") for label in labels])
    monkeypatch.setattr(rd, "load_macros", lambda path=None: macros if macros is not None else {
        (label, which): [f'run("{label}", "{r[f"rec_{which}"]}");']
        for r in rows for which in "ab" for label in [r["label"]]
        if r[f"rec_{which}"] not in ("-",)})
    monkeypatch.setattr(rd, "effects_by_label", lambda path=None: cells if cells is not None else {
        r["label"]: {"after_a": r["after_a"], "after_b": r["after_b"]} for r in rows})
    monkeypatch.setattr(rd, "DIGEST", digest if digest is not None else "")
    monkeypatch.setattr(rd, "ENV", rd.ENV)
    return rd.check(quiet=True)


def _healthy(label="Median...", rec="radius=2"):
    drive = rd.drive_string(rec)
    return {"label": label, "paths": "-", "klass": "k", "arg": "", "outcome": "OK",
            "tier": "invariant", "differs": "both" if rec.strip() else "neither",
            "rec_a": rec, "drive_a": drive, "pre_a": "-", "outcome_a": "OK", "ms_a": "1",
            "after_a": "x", "obs_a": "x",
            "rec_b": rec, "drive_b": drive, "pre_b": "-", "outcome_b": "OK", "ms_b": "1",
            "after_b": "x", "obs_b": "x",
            "stack_outcome_a": "-", "stack_after_a": "-", "stack_obs_a": "-",
            "stack_outcome_b": "-", "stack_after_b": "-", "stack_obs_b": "-",
            "again_outcome": "-", "again_after": "-", "again_obs": "-", "note": ""}


def test_check_passes_a_healthy_planted_table(monkeypatch):
    """The baseline: if this failed, every assertion below would pass for the wrong reason."""
    rows = [_healthy(), _healthy("Mean...", " ")]
    assert _plant(monkeypatch, rows) == 0


def test_the_scope_left_guard_fires_in_three_directions(monkeypatch):
    """A row is exempt from the scope query only for a reason the reference still shows.

    #185 added the exemption and the guard together. Three ways the entry can go stale, and the
    third is the one that matters: the exemption's whole justification is that the reference no
    longer records the row `OK`, so an entry whose reason has expired would hold a row out of the
    query for nothing. Checking the *reason* rather than the bookkeeping is also what lets this
    clause survive a planted table at all.
    """
    rows = [_healthy(), _healthy("Mean...", " ")]
    timed_out = {r["label"]: {"tier": "invariant", "after_a": "x", "after_b": "x", "obs_a": "x",
                              "obs_b": "x", "outcome": "TIMED OUT"} for r in rows}
    one_row = [("Mean...", "record,drive")]

    # Out of the plan and not `OK` in the reference: the exemption holds.
    assert _plant(monkeypatch, rows, cells=timed_out, scope=one_row,
                  scope_left={"Median...": "planted"}) == 0
    # Still in the plan: the query has not stopped asking for it.
    assert _plant(monkeypatch, rows, cells=timed_out,
                  scope_left={"Median...": "planted"}) == 1
    # Named but absent from the reference entirely.
    assert _plant(monkeypatch, rows, cells=timed_out, scope=one_row,
                  scope_left={"Nobody's Row": "planted"}) == 1
    # Out of the plan but `OK` again: the reason has expired and the entry must go.
    back_to_ok = {**timed_out, "Median...": {**timed_out["Median..."], "outcome": "OK"}}
    assert _plant(monkeypatch, rows, cells=back_to_ok, scope=one_row,
                  scope_left={"Median...": "planted"}) == 1


def _fork(label, klass="ij.plugin.Planted", sites="via:checkbox@Other.helper:1"):
    """A `macro-fork.tsv` row shaped for `SCOPE_UNFORKED`'s guard, with `sites` as the dial."""
    return {"label": label, "klass": klass, "arg": "", "outcome": "OK", "tier": "invariant",
            "families": "checkbox", "sites": sites, "verdict": "needs a reading"}


def test_the_scope_unforked_guard_fires_in_four_directions(monkeypatch):
    """#164's departures, held to two independent reasons — the source scan and #155's launch.

    The point of the constant is that a row cannot sit there on bookkeeping alone. So each clause is
    planted: still in the plan, absent from the fork table, filed under the wrong class, reaching a
    checkbox its own argument decides after all, and — the one that matters most — measured by #155
    as having recorded a checkbox, which is a reading and a launch disagreeing with the launch
    first. Five directions for four clauses, because the reach clause has a positive and a negative.
    """
    rows = [_healthy("Median...", " "), _healthy("Mean...", " ")]
    one_row = [("Mean...", "record,drive")]
    entry = {"ij.plugin.Planted": (("Median...",), "planted")}
    forks = [_fork("Median..."), _fork("Mean...")]

    # Out of the plan, in the fork table, right class, no decided checkbox, `nothing recorded`.
    named = [{**r, "differs": "nothing recorded"} for r in rows]
    assert _plant(monkeypatch, named, scope=one_row, forks=forks,
                  scope_unforked=entry) == 0, "the exemption must hold before it can fail"
    # Still in the plan: the query has not stopped asking for it.
    assert _plant(monkeypatch, named, forks=forks, scope_unforked=entry) == 1
    # Named but absent from macro-fork.tsv entirely.
    assert _plant(monkeypatch, named, scope=one_row, forks=[_fork("Mean...")],
                  scope_unforked=entry) == 1
    # Filed under a class the reference does not back it with.
    assert _plant(monkeypatch, named, scope=one_row,
                  forks=[_fork("Median...", klass="ij.plugin.Elsewhere"), _fork("Mean...")],
                  scope_unforked=entry) == 1
    # Reaching a checkbox on its own argument after all: `arg:` rather than `via:`.
    assert _plant(monkeypatch, named, scope=one_row,
                  forks=[_fork("Median...", sites="arg:checkbox@Planted.showDialog:9"),
                         _fork("Mean...")],
                  scope_unforked=entry) == 1
    # And the strong one: #155 recorded a checkbox for it, so the reading that excused it is wrong.
    assert _plant(monkeypatch, rows, scope=one_row, forks=forks, scope_unforked=entry) == 1


def test_check_fails_when_the_table_is_not_the_scope(monkeypatch):
    """Isolated: the table is otherwise healthy, so only the scope guard can be what fires.

    The first draft planted a single row that also had no control, so `check` returned 1 either way
    and the mutant that deletes this guard survived. A test that asserts an exit code has to be the
    only reason for it.
    """
    rows = [_healthy("Median...", " "), _healthy("Mean...", " ")]
    assert _plant(monkeypatch, rows) == 0, "the baseline must be clean for this to isolate"
    assert _plant(monkeypatch, rows, scope=[("Median...", "record,drive"),
                                            ("Mean...", "record,drive"),
                                            ("Maximum...", "record,drive")]) == 1


def test_check_fails_on_an_empty_control(monkeypatch):
    """Every row added a key, so nothing was driven with the reference's own string."""
    rows = [_healthy(), _healthy("Mean...", "radius=3")]
    assert _plant(monkeypatch, rows) == 1


def test_check_fails_when_the_recorded_string_does_not_re_derive(monkeypatch):
    """The committed `rec_*` and the committed macro lines must be the same witness."""
    rows = [_healthy("Median...", " "), _healthy("Mean...", " ")]
    assert _plant(monkeypatch, rows) == 0, "the baseline must be clean for this to isolate"
    # The note suppresses the *drive-string* consistency finding, so the only guard left that can
    # fire is the re-derivation itself. Without that the mutant survived: two guards, one exit code.
    for row in rows:
        row["note"] = "a: redaction changed the recorded parse"
    macros = {(r["label"], w): [f'run("{r["label"]}", "radius=999");'] for r in rows for w in "ab"}
    assert _plant(monkeypatch, rows, macros=macros) == 1


def test_check_fails_on_a_label_the_menu_bar_does_not_back(monkeypatch):
    row = _healthy("Gone...", " ")
    row["outcome"] = "NOT A ROW"
    assert _plant(monkeypatch, [row, _healthy("Mean...", " ")]) == 1


def test_check_fails_on_a_differs_value_outside_the_set(monkeypatch):
    row = _healthy("Median...", " ")
    row["differs"] = "sometimes"
    assert _plant(monkeypatch, [row, _healthy("Mean...", " ")]) == 1


def test_check_fails_on_an_unnamed_control_miss(monkeypatch):
    """The finding that makes the whole table unreadable, so it is the one that must fire."""
    row = _healthy("Median...", " ")
    row["after_a"] = "moved"
    cells = {"Median...": {"after_a": "x", "after_b": "x"},
             "Mean...": {"after_a": "x", "after_b": "x"}}
    assert _plant(monkeypatch, [row, _healthy("Mean...", " ")], cells=cells) == 1


def test_check_fails_on_a_digest_that_moved(monkeypatch):
    assert _plant(monkeypatch, [_healthy(), _healthy("Mean...", " ")],
                  digest="0" * 64) == 1


def test_the_smoke_plan_really_filters(tmp_path):
    """`--smoke` chooses four rows; a mutant that ignores the filter plans all 92."""
    full = rd.write_plan("record", tmp_path).read_text(encoding="utf-8").splitlines()[2:]
    smoke = rd.write_plan("record", tmp_path, smoke=True).read_text(encoding="utf-8").splitlines()[2:]
    assert len(smoke) == len(rd.SMOKE) < len(full)
    assert {line.split("	")[0] for line in smoke} == set(rd.SMOKE)


def test_check_fails_when_control_misses_names_a_row_that_now_reproduces(monkeypatch):
    """A named exemption that has healed must be deleted, or the table reads as a standing pass."""
    rows = [_healthy(), _healthy("Mean...", " ")]
    assert _plant(monkeypatch, rows, misses={"Mean...": "used to miss"}) == 1


def test_check_fails_when_a_divergence_also_misses_its_control(monkeypatch):
    """The scoping rule: a row whose harness fidelity is in question cannot be evidence about a click.

    Constructed rather than found — no row in the committed table is both, and that is the assertion
    `test_the_generator_control_exists_and_passes` makes. This is the guard that would catch one.
    """
    row = _healthy("Median...", "radius=2")     # added a key, so it can `diverge`
    row["after_a"] = "moved"
    cells = {"Median...": {"after_a": "x", "after_b": "x"},
             "Mean...": {"after_a": "x", "after_b": "x"}}
    # Force it into the control population as well, which is what makes the two claims collide.
    row["differs"] = "neither"
    assert _plant(monkeypatch, [row, _healthy("Mean...", " ")], cells=cells,
                  misses={"Median...": "planted"}) == 0  # named, so only the NOTE fires
    row["differs"] = "both"
    assert rd.verdict(row, cells["Median..."]) == "diverges"


# ------------------------------------------ tier 2c: the findings `check` has not yet been asked for
def _said(monkeypatch, capsys, rows, **kwargs):
    """`_plant`, loud: the findings `check` printed, so a test can name the sentence it expects.

    An exit code of 1 does not say *which* guard fired, and a planted table trips several at once
    (a missing cell also strands its verdict). Asserting the sentence is what isolates the clause.
    """
    real = rd.check
    monkeypatch.setattr(rd, "check", lambda quiet=False: real(quiet=False))
    capsys.readouterr()
    status = _plant(monkeypatch, rows, **kwargs)
    return status, capsys.readouterr().out


def _two_rows():
    return [_healthy(), _healthy("Mean...", " ")]


def test_the_unforked_guard_fires_on_a_row_the_asset_does_not_hold(monkeypatch, capsys):
    rows = [_healthy("Mean...", " ")]
    status, out = _said(monkeypatch, capsys, rows, scope=[("Mean...", "record,drive")],
                        forks=[_fork("Median..."), _fork("Mean...")],
                        scope_unforked={"ij.plugin.Planted": (("Median...",), "planted")})
    assert status == 1
    assert "SCOPE_UNFORKED names 'Median...', which the asset does not hold" in out


def test_check_fires_on_a_row_with_no_row_in_command_effects(monkeypatch, capsys):
    status, out = _said(monkeypatch, capsys, _two_rows(), cells={})
    assert status == 1
    assert "'Median...' has no row in command-effects.tsv to diff against" in out


def test_check_fires_on_a_row_not_on_the_menu_bar_by_sentence(monkeypatch, capsys):
    status, out = _said(monkeypatch, capsys, [{**_healthy(), "outcome": "NOT A ROW"}])
    assert status == 1
    assert "'Median...' is in the plan and not on the menu bar" in out


def test_check_fires_on_a_row_driven_with_no_recorded_strings(monkeypatch, capsys):
    status, out = _said(monkeypatch, capsys, [{**_healthy(), "outcome": "NOT RECORDED"}])
    assert status == 1
    assert "'Median...' was driven with no strings from phase record" in out


def test_check_fires_on_a_missing_macro_pass(monkeypatch, capsys):
    status, out = _said(monkeypatch, capsys, _two_rows(), macros={})
    assert status == 1
    assert "recorded-macros.tsv has no pass a for 'Median...'" in out
    assert "recorded-macros.tsv has no pass b for 'Median...'" in out


def test_check_fires_on_a_drive_string_that_is_not_the_options_plus_recorded(monkeypatch, capsys):
    rows = [{**_healthy(), "drive_a": "bogus"}, _healthy("Mean...", " ")]
    assert "redaction changed" not in rows[0]["note"]
    status, out = _said(monkeypatch, capsys, rows)
    assert status == 1
    assert "drive string 'bogus' is not OPTIONS plus the recorded options" in out


def test_check_fires_on_a_verdict_outside_the_partition(monkeypatch, capsys):
    monkeypatch.setattr(rd, "VERDICTS", set())
    status, out = _said(monkeypatch, capsys, _two_rows())
    assert status == 1
    assert "verdicts outside the partition:" in out


def test_check_fires_on_a_divergence_whose_control_missed(monkeypatch, capsys):
    monkeypatch.setattr(rd, "verdict", lambda r, c: "diverges")
    monkeypatch.setattr(rd, "reproduces", lambda r, c: False)
    status, out = _said(monkeypatch, capsys, _two_rows(),
                        misses={"Median...": "r", "Mean...": "r"})
    assert status == 1
    assert "are reported as `diverges` AND miss their control" in out


def test_check_fires_on_a_missing_env_table(monkeypatch, capsys):
    monkeypatch.setattr(rd, "ENV", rd.ROOT / "does-not-exist.tsv")
    status, out = _said(monkeypatch, capsys, _two_rows())
    assert status == 1
    assert "no env table at does-not-exist.tsv" in out


def test_check_fires_when_the_env_table_does_not_say_re_drive(monkeypatch, capsys, tmp_path):
    env = tmp_path / "env.tsv"
    env.write_text("key\tvalue\nmode\tgenerate\n", encoding="utf-8")
    monkeypatch.setattr(rd, "ENV", env)
    status, out = _said(monkeypatch, capsys, _two_rows())
    assert status == 1
    assert "the env table does not say the launch took the re-drive entry" in out
