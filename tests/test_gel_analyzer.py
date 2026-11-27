"""Seven rows, one submenu, and the mechanism the title names is not the one that gates them — #290.

`ij.plugin.GelAnalyzer` reads like a plotting ticket: `ProfilePlot`, a drawing context on an
`ImageProcessor`, a `Plots` window with a mouse-handling canvas, `Toolbar` as an object. Every
one of those is absent from PyFiji, and **four of the seven rows cannot reach any of them**,
because `plotLanes` is entered only with `nLanes > 0` and `nLanes` is written by
`selectFirstLane` alone. From the state `docs/wayfinder/command-effects.tsv` recorded, those
four land in a guard whose entire body is `IJ.showMessage`.

So this file asserts the ticket's finding from three directions rather than restating it:

* **the reference** — `Select Next Lane` is one of exactly two rows in 424 whose outcome is
  `TIMED OUT`, and the other one times out for the opposite reason;
* **the module** — the four unbuilt arguments, driven from the reference's own precondition,
  each raise the *same* sentence, and it names a message box;
* **the source** — `show` is six lines with five call sites, and the four rows reach four of
  them.

The three rows that run are asserted the way `test_simple_commands.py` asserts its four: the
cell where there is one, and ij1's source for the arm no cell covers. `Select First Lane` is
the only row of the seven whose observable PyFiji can produce at all, and
`Gel Analyzer Options...` is the first built row in the tree whose whole observable is a key
`command_survey.PRODUCED` cannot answer — which is said out loud below rather than hidden
behind a passing `observable()` call.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, gel_analyzer, generic_dialog,    # noqa: E402
                        macro, prefs, roi as roi_module, simple_commands,
                        stack_inserter)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "GelAnalyzer.java").read_text(encoding="utf-8")

#: `run`'s body alone, `GelAnalyzer.java:46-141`. Sliced rather than searched whole, because
#: the file's two helper classes carry `arg`-like strings of their own.
RUN_BODY = JAVA.split("public void run(String arg)")[1].split("\tvoid showDialog()")[0]

#: This module's own source, so the two dispatch chains are compared rather than either being
#: retyped into a test.
PORT = pathlib.Path(gel_analyzer.__file__).read_text(encoding="utf-8")

#: The rows a click runs. Not trusted — `test_there_is_no_split_any_more` derives the
#: same partition from the module's own declarations and from the inventory.
#: **Four since [#509](https://github.com/aseeber/PyFiji/issues/509)**, which built
#: `IJ.showMessage` and so built `GelAnalyzer.show` — the six-line method the tests below were
#: written to prove was the whole gap for four rows. Exactly one of the four left, which is
#: the split this file measured being read back a year of tickets later.
BUILT = ("Gel Analyzer Options...", "Select First Lane", "Reset", "Select Next Lane",
         "Plot Lanes", "Re-plot Lanes", "Label Peaks")

#: The three that refuse, and the argument each one carries.
GAPS = (("Plot Lanes", "plot"), ("Re-plot Lanes", "replot"), ("Label Peaks", "label"))

#: The one that left, kept as a pair so the tests that drove it can go on driving it — a row
#: that *runs* needs more assertions than one that refuses, not fewer.
LANDED = ("Select Next Lane", "next")

#: The options string the reference drove every row with was non-empty on purpose —
#: `Macro.setOptions("")` removes the thread's entry and `getOptions()` answers null, which is
#: the *click* arm. This is a non-empty string carrying none of the three checkbox keys
#: (`uncalibrated`, `label`, `invert`), so it reaches the same arm `tools/command_effects.js`
#: did without borrowing that file's absolute path.
REFERENCE_ARM = "path=o.tif"


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's fourteen statics.

    Every one of them is `static` in ij1 and module-level here, so a leaked `n_lanes` or a
    leaked `gel` changes what the *next* test's click does — which is exactly the property
    `select_first_lane` and `reset` are about, and therefore the one a fixture must not
    let leak.
    """
    saved = {name: getattr(gel_analyzer, name) for name in _STATICS}
    saved_x = list(gel_analyzer.x)
    yield
    for name, value in saved.items():
        setattr(gel_analyzer, name, value)
    gel_analyzer.x[:] = saved_x
    macro.set_options(None)
    #: `tests/test_binner.py`'s pair. The reset is the leak-*out* half — `sample_row_state`
    #: now clears the flag on the way in as well, but only for a file that requests it, and
    #: four of this file's rows end in `IJ.error` on the arms where no notice is reached.
    macro.reset_abort()


_STATICS = ("_statics_loaded",
            "save_id", "n_lanes", "save_n_lanes", "first_rect", "plots_canvas",
            "ip_lanes", "gel", "plot_height", "options", "uncalibrated_od",
            "label_with_percentages", "outline_lanes", "invert_peaks",
            "vertical_scale_factor", "horizontal_scale_factor", "overlay",
            "is_vertical", "show_lane_dialog")


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


# ---------------------------------------------------------------------------
# 1. The seven rows are one module's, and the split is three and four
# ---------------------------------------------------------------------------

def test_this_class_owns_all_seven_rows_and_none_answers_notbuilt():
    """**The ticket, at the level the survey can see it.**

    Before this ticket all seven rows answered `NotBuilt` — *"ij1 answers this row with
    `ij.plugin.GelAnalyzer`"* — which was true and is now a lie, because the class is
    transcribed and what four of them lack is underneath it.

    Counted off the inventory rather than off `MENU_ROWS`, so the class's own declaration
    cannot be the thing that decides how many rows it has.
    """
    ours = {r["label"] for r in cs.leaves() if r["klass"] == "ij.plugin.GelAnalyzer"}
    declared = set(gel_analyzer.MENU_ROWS)
    assert len(ours) == 7, "the inventory's own count of this class's rows"
    assert declared == ours, "every row this class backs is declared by this module"
    for label in sorted(ours):
        factory, _ = executer.COMMANDS[label]
        assert factory.__name__ != "NotBuilt", f"{label} still names the class"


def test_there_is_no_split_any_more_and_the_table_that_held_it_is_gone():
    """**#290's split, read back after [#509](https://github.com/aseeber/PyFiji/issues/509).**

    `BUILT_LABELS` is the whole of `MENU_ROWS` and there is no `MENU_GAPS`. That is a stronger
    statement than the old *"the two halves do not overlap"*, and it is the one this class
    turned out to owe: #290 split four rows two ways, filing `Select Next Lane` behind a
    message box and the other three behind `ij.gui.ProfilePlot`, while the module docstring
    directly above the table said all four land in a guard whose whole body is `show(msg)`.
    Both statements were in the same file for ten tickets and nothing could compare them.
    Building `show` settled it: all four run.

    What the old test guarded — a `BUILT_LABELS` that quietly dropped a row, leaving it
    registered and reported unbuilt by `command_survey.is_built` — is still guarded, now from
    the only side left.
    """
    assert set(gel_analyzer.BUILT_LABELS) == set(gel_analyzer.MENU_ROWS) == set(BUILT)
    assert getattr(gel_analyzer, "MENU_GAPS", None) is None
    assert {label for label, _ in GAPS} <= set(gel_analyzer.MENU_ROWS), (
        "GAPS names three rows that now run, kept so the tests that drove them still can")
    assert not set(gel_analyzer.MENU_ROWS) & set(executer.MECHANISM_GAPS)
    for label in gel_analyzer.MENU_ROWS:
        factory, arg = executer.COMMANDS[label]
        assert factory is gel_analyzer.GelAnalyzer, label
        assert executer.is_built(factory, label), label


def test_every_arm_sentence_names_a_mechanism_a_line_and_never_this_class():
    """`MECHANISM_GAPS`' rule from #95, applied to the five sentences that outlived the table.

    A gap that said `GelAnalyzer` would be `NotBuilt` wearing another class's name, and a gap
    with no line number would be a claim nobody can check against the source. **The rule does
    not weaken when the sentences stop being row-keyed** — that is exactly when it matters
    most, because an arm with no label is in no queue and `command_survey` never reads it.
    """
    # **Six until [#561](https://github.com/aseeber/PyFiji/issues/561)**, which built
    # `GenericDialog.setOKLabel` for a row in another menu and struck `"ok-label"`. The one
    # key of the six a row could reach is the one that left, so the five that remain are
    # exactly the set the clause above is about: arms with no label, in no queue, that
    # `command_survey` never reads.
    assert len(gel_analyzer.NOT_TRANSCRIBED) == 5
    for key, mechanism in gel_analyzer.NOT_TRANSCRIBED.items():
        assert "GelAnalyzer.java:" in mechanism, f"{key} cites no line"
        assert not re.search(r"\bij\.plugin\.GelAnalyzer\b", mechanism), (
            f"{key} names the class it is registered from")
        for cited in re.findall(r"GelAnalyzer\.java:(\d+)", mechanism):
            assert 1 <= int(cited) <= JAVA.count("\n") + 1, cited
    assert not any("showMessage" in m for m in gel_analyzer.NOT_TRANSCRIBED.values()), (
        "#509 built it; no sentence here may wait on it")


# ---------------------------------------------------------------------------
# 2. The evidence: four rows, one message box
# ---------------------------------------------------------------------------

def test_select_next_lane_is_one_of_the_two_timed_out_rows_in_the_whole_reference():
    """**305 seconds on both specimens**, and the reason is a modal box nothing dismissed.

    Derived over the whole reference rather than read off this row, because the claim being
    made is that a `TIMED OUT` outcome is *rare* — one that turned up on forty rows would say
    something about the harness instead. Two rows in 424, and they time out for opposite
    reasons: this one opened something that never closed, and `Start Animation` started
    something that never stopped.

    It is also why this row's tier is `(not measured)`: there is no cell to reproduce, which
    is the honest reason it is a gap rather than an unproven build.
    """
    timed_out = {r["label"] for r in cs.effects() if r["outcome"] == "TIMED OUT"}
    assert timed_out == {"Select Next Lane", "Start Animation [\\]"}
    row = ROWS["Select Next Lane"]
    assert row["outcome_a"] == row["outcome_b"] == "TIMED OUT"
    assert int(row["ms_a"]) > 300_000 and int(row["ms_b"]) > 300_000
    assert row["tier"] == "", "no tier at all, which is what `(not measured)` prints from"


def test_the_other_three_gaps_recorded_no_observable_on_either_specimen():
    """`Plot Lanes`, `Re-plot Lanes` and `Label Peaks` all ran and all moved nothing.

    That is consistent with a plot being drawn into a window the instrument does not watch
    **and** with the guard at `:124-127` firing, so the cell alone cannot tell the two apart —
    #148's argument, and the reason the next test drives the module rather than reading a cell.
    """
    for label in ("Plot Lanes", "Re-plot Lanes", "Label Peaks"):
        row = ROWS[label]
        assert row["outcome_a"] == row["outcome_b"] == "OK", label
        assert (row["after_a"], row["after_b"]) == ("-", "-"), label
        assert row["tier"] == "invariant", label


@pytest.mark.parametrize("label,arg", GAPS + (LANDED,))
def test_all_four_rows_still_land_on_the_same_six_line_method(label, arg, staged, capsys):
    """**The finding, driven rather than argued — and the fix is what made it checkable.**

    One image, one rectangular selection, no lane selected — the reference's own precondition
    — and each of the four arguments reaches `show`. Before
    [#509](https://github.com/aseeber/PyFiji/issues/509) that was asserted by catching one
    sentence four times, which proved only that the four arrived at one *method*. Now it is
    asserted by catching the line `show` prints, which proves **which of its callers** each
    one came through: `:125` and `:95` pass different strings, so three of these take the
    no-first-lane guard and `Re-plot Lanes` takes the earlier one at `:94-97`.

    `Plot Lanes` is still the one that would surprise a reader of the class: its `:133` arm is
    never tested, because `:124-127` returns first. **That is why building the notice freed
    all four and not one.** #290 filed three of them behind `ij.gui.ProfilePlot` and this
    test's own predecessor had already measured that none of the three reaches it; the arms
    that want the plotter are below a `return` no row of the 422 gets past.
    """
    expected = (gel_analyzer.NO_REPLOT_DATA_NOTICE if arg == "replot"
                else gel_analyzer.FIRST_LANE_NOTICE)
    gel_analyzer.GelAnalyzer().run(arg)
    assert capsys.readouterr().out == expected + "\n", label
    assert gel_analyzer.NOTICE_TITLE not in expected, (
        "the caption is show's own and IJ.java:817 drops it")
    assert not IJ.logs and not macro.aborted(), "a notice, not an error"


@pytest.mark.parametrize("key", ("plot", "replot", "label", "percent", "draw"))
def test_the_five_arms_that_still_refuse_are_reachable_from_no_row(key, staged, capsys):
    """The other half of the test above, and the reason this class is a `silent_arms` subject.

    Every one of these five raises, and **no label reaches any of them**: `plot` and `replot`
    want `plotLanes`, `percent` and `label` want a `plotsCanvas` only `plotLanes` assigns, and
    `draw` wants the drawing context. Driving the argument is the only way to see them at all
    — which is what makes `tools/silent_arms.py`'s `ROW_EXPOSURE` the instrument that owns
    this class now, and `command_survey`'s queue the one that no longer can.

    **`ok-label` is the sixth and is deliberately not here**, because a label does reach it:
    `Select First Lane` raises it on a selection more than twice as wide as it is tall. It is
    `GenericDialog.setOKLabel` and not a message box, so #509 did not touch it, and it is the
    control that says this parametrisation is about reachability rather than about the table.
    """
    sentence = gel_analyzer.NOT_TRANSCRIBED[key]
    if key in ("plot", "replot", "label"):
        # Reached only through the row, which returns at the notice first.
        gel_analyzer.GelAnalyzer().run(key)
        assert capsys.readouterr().out, f"{key} printed a notice instead of refusing"
    else:
        with pytest.raises(NotTranscribed, match=re.escape(sentence[:40])):
            gel_analyzer._refuse(key)


def test_the_message_box_gated_three_classes_and_now_gates_none_of_them():
    """The module docstring's claim about *whose* queue this row joined, derived — and then
    the whole queue emptying.

    This test has been rewritten three times and each rewrite is the record of a ticket.
    #147 left `simple_commands` holding the only `IJ.showMessage` gap in the tree; #290 made
    `Select Next Lane` the second, from a different class; #336 made `Insert...` the third,
    and wrote down that the growing set is *"the first arrival whose sibling row is evidence
    for the ruling rather than more of it"* — `Montage to Stack...` runs because
    `ij.plugin.StackMaker` spelled the same guard with `IJ.error`.

    **[#509](https://github.com/aseeber/PyFiji/issues/509) is the fourth, and it took the set
    to zero.** The three classes' sentences had been accumulating evidence that
    `IJ.showMessage` was a window; what they were actually accumulating is the fact that three
    separate tickets had each read `ij.py`'s ruling about `ij.gui.MessageDialog` as a ruling
    about the method, one of them by quoting another. The sibling-row argument from #336 is
    the half that survives — `error` and `showMessage` really are different channels — and it
    is now the reason the notice had to be *built* rather than redirected.

    Kept asserting zero rather than deleted, because the useful thing about this test was
    always that it fails when the set changes.
    """
    behind = {label for label, mechanism in executer.MECHANISM_GAPS.items()
              if "showMessage" in mechanism}
    assert behind == set()
    assert "Select Next Lane" in gel_analyzer.MENU_ROWS
    assert "About This Submenu..." in simple_commands.MENU_ROWS
    assert "Insert..." in stack_inserter.MENU_ROWS


def test_show_is_one_line_with_six_call_sites_and_the_rows_reach_four_of_them():
    """Off ij1's source, because the count is what makes the gap small rather than deep.

    Six calls of `GelAnalyzer.show` — and **eight of the name**, because `PlotsCanvas` calls
    `rt.show("Results")` twice. Counting the name rather than the receiver would put this
    method at eight and quietly fold in the *other* mechanism `Label Peaks` waits on, so the
    two are separated here rather than in prose.

    Of the six, four are what the unbuilt rows reach; `:110` needs a non-rectangular
    selection, which the precondition did not supply, and `:412` is `outlineLanes`, whose
    argument no row carries.
    """
    lines = JAVA.splitlines()
    ours = [n for n, line in enumerate(lines, 1) if re.match(r"^\s*show\(\"", line)]
    theirs = [n for n, line in enumerate(lines, 1) if re.match(r"^\s*rt\.show\(", line)]
    assert ours == [81, 95, 110, 125, 224, 412], "the call sites of GelAnalyzer.show"
    assert theirs == [561, 638], "and ResultsTable.show, which is not this method"
    assert 'IJ.showMessage("Gel Analyzer", msg)' in JAVA, "and the body is one line"


def test_replot_can_never_reach_its_own_body_in_any_state():
    """`saveNLanes` is written at `:382` alone, inside `plotLanes` — so while `Plot Lanes`
    refuses, this row's guard is a certainty rather than a likelihood.

    Asserted against the Java rather than by driving, because the claim is about *every*
    state and a drive can only visit one. The port is checked in the same breath: nothing here
    assigns `save_n_lanes` except `run`'s two resets and the arm behind `_refuse`.
    """
    writes = re.findall(r"saveNLanes\s*=[^=]", JAVA)
    assert len(writes) == 3, "two zeroing writes and :382 — the `==0` test is not one"
    assert "saveNLanes = nLanes;" in JAVA, ":382, inside plotLanes"
    ported = [line.split("#")[1].strip() for line
              in re.findall(r"^ +save_n_lanes = .*$", PORT, re.M)]
    assert ported == [":60", ":211"], (
        "the port writes it at ij1's two zeroing sites and nowhere else, because the "
        "third one is inside plotLanes and plotLanes is not built")


# ---------------------------------------------------------------------------
# 3. Gel Analyzer Options..., and the cell no whole-cell comparison can check
# ---------------------------------------------------------------------------

def test_this_is_the_one_built_row_whose_cell_the_instrument_cannot_check_at_all():
    """**Said out loud, because the alternative is a test that passes having watched nothing.**

    The module docstring's first draft called this *the first* built row whose observable
    `PRODUCED` cannot answer, and deriving it refuted that: **eight** built rows have a cell
    naming an unanswerable key. What is true — and what makes this row's evidence weaker than
    most of theirs — is that three of the eight carry answerable keys *beside* the unanswerable
    ones, so `observable()` still compares something on them. This row's cell is one key and
    that key is `prefs`.

    **Six and eight with [#304](https://github.com/aseeber/PyFiji/issues/304), and the two that
    joined are the two rows that ticket built which cross to the operating system.**
    `Copy to System`'s cell is `sysclip` alone and `System Clipboard`'s a-half is `wins` alone,
    so both are *blind* as well as unanswerable — which is not a gap #304 left but the reason
    ADR 0014's #211 addendum ruled neither cell an assertion target. Both rows are asserted
    against something else and `tests/test_clipboard.py` says which: the writer against #188's
    after-value, the reader against a clipboard the test sets itself.

    So the interesting figure here is no longer the total but the **blind** list, and the
    lesson this test carries is now sharper than when it was written: a row can be built, and
    correctly built, and still have a cell this instrument cannot grade — and the honest
    response is a different assertion rather than a wider `PRODUCED`. `sysclip` is the key that
    proves it, because producing it is refused by ruling and not by absence.

    Derived over the whole reference rather than listed, so a ninth row of this shape arriving
    makes the docstring's claim fail here instead of quietly becoming untrue.

    **The ninth arrived with [#328](https://github.com/aseeber/PyFiji/issues/328), and it did
    exactly what the sentence above predicted.** `Process ▸ Noise ▸ Remove NaNs...` is built,
    and its measured cell is `wins=Results|Log; log=RankFilters: "Remove NaNs" requires a
    32-bit image` — the fourth row of the `("log", "threw", "wins")` shape and the second
    reason to read the `blind` list rather than the total.

    It is also the most useful of the nine, because the key this instrument cannot answer is
    carrying the evidence for something else: ADR 0014's harness drove that row on an 8-bit
    specimen, so what it recorded is `setup`'s wrong-depth arm (`RankFilters.java:95`) — the
    one arm `tools/rank_filters_reference.js` deliberately does **not** call, because in ij1 it
    is a `MessageDialog` and a `jjs` oracle that opened one would take the `desktop` lock. So
    the arm the purpose-built reference had to leave out is the arm the *effect* reference
    measured, character for character, and `tests/test_rank_filters.py::test_the_wrong_depth_
    arm_is_an_error_and_not_an_exception` asserts the same string from the other end. An
    unanswerable cell is not an unevidenced row.

    **The tenth and eleventh arrived together with
    [#327](https://github.com/aseeber/PyFiji/issues/327)**, and they are the sharpest case
    this list has of the sentence above. `Analyze > Summarize` and `Analyze > Clear Results`
    are built, and each one's cell is `rtn`, `rthead` and `rt` -- the three observables
    `command_effects.js` reads off `Analyzer.getResultsTable()`. None of the three is in
    `PRODUCED`, so both rows are *blind* to this instrument as well as unanswerable, and the
    blind list goes six to eight.

    And both cells are checked, character for character, by
    `tests/test_analyzer.py::test_summarize_reproduces_the_measured_cell` and its `clear`
    partner -- which recompute the harness's own SHA-256 over `getRowAsString` and compare the
    eight hex characters. So this is the second reason to read the `blind` list rather than
    the total, and it is stronger than `Remove NaNs...`'s: there the unanswerable key carried
    evidence for something else, here it carries evidence for *itself*, graded elsewhere.

    What would make `PRODUCED` grow to cover them is not a gap being closed but a decision:
    this instrument would have to seed the system table the way `command_effects.js:2234-2239`
    does before every comparison, which is a per-row precondition it does not have and #327
    did not add.

    **Three more arrived with [#324](https://github.com/aseeber/PyFiji/issues/324)** —
    `Swap Quadrants`, `Inverse FFT` and `Redisplay Power Spectrum`. All three are the
    `("log", "threw", "wins")` shape, which goes four to six; the first of the three is
    **not** blind, because its cell carries `img.px` beside the three keys and that one is
    produced.

    **Four more arrived at once with [#351](https://github.com/aseeber/PyFiji/issues/351)**, and
    they take the `("log", "threw", "wins")` shape from six to **ten** — the largest single move
    this list has taken, and the first time one ticket has added four. `Distance Map`,
    `Ultimate Points`, `Voronoi` and `Watershed` are built, and every one of their cells is a
    window, a log line and a throw: `EDM.setup:131`'s `IJ.error("8-bit binary image (0 and 255)
    required.")` on both reference specimens, with no pixel key at all because nothing moved.

    So this is the third and cleanest reason to read the `blind` list rather than the total, and
    it is the inverse of `Swap Quadrants`': that row is graded on `img.px` *because* it moved
    pixels, and these four are graded on `img.px` being **absent** —
    `tests/test_edm.py::test_every_row_reproduces_the_measured_cell_on_both_specimens` drives
    the reference's own precondition, recomputes `command_survey.stack_digest`, and asserts it
    against the digest in `command-effects.a.tsv`'s full census while the merged table's diff
    stays empty of it. An unanswerable cell can be the strongest evidence a row has, and four
    rows of one class arriving on this list at once is not a widening of `PRODUCED` either.

    **Eighteen to nineteen with [#321](https://github.com/aseeber/PyFiji/issues/321), and the
    row it adds is the shortest cell on the list.** `Find Commands...`' whole recorded
    observable is `wins=Results|Command Finder` — one key, and it is the one this instrument
    cannot answer — so the row is unanswerable *and* blind, on a cell that is right rather than
    thin: what the click does is open a window, and `wins` is where a window shows.

    It is graded from the other end. `tests/test_utilities_rows.py`'s
    `test_the_main_window_installs_the_seam_and_the_row_opens_the_real_finder` drives the row
    against a real `MainWindow` and asserts the window's title and its membership of
    `WindowManager`'s non-image list, which is what `wins` is read off
    (`tools/command_effects.js:1518`). So this is the fourth reason to read the `blind` list
    rather than the total, and the first where the unanswerable key is answered by a **Qt**
    assertion instead of a recomputed digest or a log line.

    **Nineteen to twenty with [#372](https://github.com/aseeber/PyFiji/issues/372), and it
    is the fifth reason to read the `blind` list rather than the total.**
    `File ▸ Import ▸ LUT... `'s cell is `wins=Results|Log; log=LUT Reader: …` — two keys,
    neither answerable, so the row is unanswerable *and* blind on a cell that is right
    rather than thin: what the click does is refuse, and a refusal is a log line in a window.

    It too is graded from the other end, and by a route none of the four above used: not a
    recomputed digest, not a Qt assertion, but the **reference's own escaping** applied to
    this side's message. `tests/test_lut_loader.py::test_the_recorded_log_is_this_modules
    _own_message` takes `lut_loader.ERROR_BODY`, applies `command_effects.js:652-664`'s path
    collapse and `:1599`'s newline escape, and compares the result to the recorded `log=`
    value byte for byte. So an unanswerable key can be answered by *deriving the reference's
    serialisation* rather than by producing the key — which is the strongest form this list's
    own argument has taken, and still not a reason to widen `PRODUCED`.

    **Twenty to twenty-five with [#365](https://github.com/aseeber/PyFiji/issues/365), and
    the `blind` list does not move at all** — which is the sixth reason to read the split and
    the first time five rows have arrived without adding one blind cell. `8-bit Color`,
    `RGB Stack`, `HSB Stack`, `HSB (32-bit)` and `Lab Stack` all carry the same cell:
    `wins`, `log` and `threw` are unanswerable, and `undo`, `img.roi` and `img.thr` are not.
    So all five land where `Swap Quadrants` is — unanswerable and **not** blind — and the
    three keys `PRODUCED` does have are asserted through `cs.observable` in
    `tests/test_converter_rows.py::test_the_five_refuse_exactly_as_fiji_does`.

    The unanswerable half is graded there by #372's route rather than a new one: the recorded
    `log=` value is rebuilt from `converter.SUPPORTED_CONVERSIONS` through
    `command_effects.js:1597-1602`'s collapse and cap, and `macro.aborted()` answers the
    `threw=` term. **One string is the evidence for ten cells**, because the five rows record
    the same after-side on both specimens. Five rows of one class arriving at once is the
    second instance of #324's shape and, again, not a reason to widen `PRODUCED`.

    **Twenty-five to twenty-eight with [#331](https://github.com/aseeber/PyFiji/issues/331),
    and all three new rows are blind.** #351's four are the precedent for a ticket every one
    of whose built rows lands on both lists — `Distance Map`, `Ultimate Points`, `Voronoi`
    and `Watershed` are all here — so this is the second of that kind and not the first.
    `Text Image... ` and `XY Coordinates... ` record `wins` and `log`;
    `Stack From List...` records `wins`, `log` and `threw`. Every one of the three is a row
    whose measured behaviour *is* a refusal message, so a cell with nothing answerable in it
    is the right cell for all three — `Remove NaNs...`' case again, three rows at once.

    The seventh reason to read the split is in those two `log=` values, which are **the same
    string**: `Text Reader: Line 2 is not the same length as the first line.` is recorded for
    both `Text Image... ` and `XY Coordinates... `, because `XY_Reader.run:18` delegates to
    `TextReader` and never reaches a message of its own. #365 made one string the evidence for
    ten cells of **one** class; this is one string for four cells of **two** classes, and the
    second class contributes nothing to it. `tests/test_import_rows.py` §3 grades it by #372's
    route — the reference's own escaping applied to this side's message — and §5 does the same
    for `Stack From List...`, whose `log=` carries 158 bytes of the harness's TIFF read back
    as a file path.

    Read the split rather than the total, because it is the cleanest statement of what this
    list means. `Swap Quadrants` is graded here on the key that matters —
    `test_swap_quadrants_reproduces_the_measured_cell` compares
    `command_survey.stack_digest` against the cell's own eight hex characters — and the three
    keys it cannot answer are the *absence* of a log line and the *absence* of a throw, which
    is `Remove NaNs...`' case with the sign flipped. The other two rows' whole measured
    behaviour **is** the log line: both are `IJ.error("FFT", "Frequency domain image
    required")`, so a cell with nothing answerable in it is exactly the right cell for them,
    and `tests/test_fft.py::test_the_two_frequency_domain_rows_are_the_measured_error` asserts
    that string on both specimens from the other end. Four rows in three tickets have now
    demonstrated the docstring's claim, and none of them has been a reason to widen
    `PRODUCED`.

    **Twenty-eight to thirty-one with [#335](https://github.com/aseeber/PyFiji/issues/335),
    and all three new rows are blind** -- so this is the *third* ticket every one of whose
    built rows lands on both lists, after #351's four and #331's three, and the first where
    the reason is written into ADR 0014's specimen set rather than into the classes.
    `Split Channels`, `Arrange Channels...` and `Stack to RGB` each record `wins`, `log` and
    `threw` and nothing else, because neither specimen is multichannel, RGB or a
    2-or-3-slice stack: the whole measured behaviour of all three *is* a refusal message,
    which is `Remove NaNs...`' case for the third time and three rows at once for the second.

    The eighth reason to read the split is that these three are the eleven-shape's largest
    single arrival -- `("log", "threw", "wins")` goes 11 to 14 -- and that all three reach it
    through **two** different `IJ.error` overloads. `Split Channels` and
    `Arrange Channels...` pass a title and abort from the two-argument body;
    `Stack to RGB` passes one argument, so its recorded log line carries the application's
    own name in front of the message. Same shape, same three keys, two routes -- and
    `tests/test_image_color_rows.py` grades all three against the recorded strings.

    **Thirty-one to thirty-two with [#314](https://github.com/aseeber/PyFiji/issues/314), and
    the one new row is blind** -- `Straighten...`, on `("log", "threw", "wins")`, which takes
    the eleven-shape to fifteen. It is a *fourth* ticket whose every built row that has a cell
    lands on both lists, after #351's four, #331's three and #335's three, and the arithmetic
    is different from all three: the ticket built **three** rows and only one of them reaches
    here, because `Scale... `'s cell is `undo` and `img.roi` -- both answerable -- and
    `Specify...`'s cell is `-`, which this loop skips before it reaches the key test.
    So a submenu ticket can put one row on this list out of three, where the three above put
    all of theirs on it.

    The ninth reason to read the split is that `Straighten...`'s reason is **#335's** and not
    its own class's: the whole measured behaviour is `IJ.error("Straightener", "Line, or
    rotated rectangle, selection required")`, reached because ADR 0014's precondition sets a
    *rectangle* and 260 lines of spline resampling sit behind a type guard seventeen lines in.
    That is the specimen set deciding the cell for the second ticket running, one submenu over,
    and `tests/test_selection_rows.py` §4 grades the string on both specimens from the other
    end.

    **Thirty-two to thirty-four with [#316](https://github.com/aseeber/PyFiji/issues/316), and
    only *one* of the two new rows is blind** -- the first ticket since #324 to split its own
    arrivals across the two lists rather than putting all of them on both. `Color Threshold...`
    records `("log", "threw", "wins")` and takes the eleven-shape to sixteen; `Canvas Size...`
    records `prefs` beside `img.thr`, so it is unanswerable and **not** blind, which is
    `Swap Quadrants`' case arriving a second time and from a different key.

    The tenth reason to read the split is that `prefs` is the **first** key to put a row on
    this list for a reason that is neither a window nor a message. Every earlier unanswerable
    key here is something PyFiji has no *object* for -- a window list, a log, a thrown
    exception, a `ResultsTable`. `prefs` is different in kind: `ij1/prefs.py` holds the value
    and answers `prefs.get(prefs.RESIZER_ZERO)` correctly, and what `PRODUCED` lacks is the
    *snapshot-and-diff over the whole file* the reference takes. So this row is on the list
    because of a shape of the instrument rather than a gap in the port, and
    `tests/test_adjust_rows.py`'s own cell test asserts that half directly instead --
    the first time a ticket has had to split a cell into two graders for that reason.

    **Thirty-four to thirty-six with [#393](https://github.com/aseeber/PyFiji/issues/393), and
    both new rows are blind** -- `Make Substack...` and `Make Subset...`, one class at one
    argument, on `("log", "threw", "wins")`, which takes the eleven-shape to **eighteen**. It
    is a fifth ticket every one of whose built rows lands on both lists, after #351's four,
    #331's three, #335's three and #314's one-of-three; and it is the first whose two arrivals
    are one behaviour rather than two, because `ij.plugin.SubstackMaker` answers both menu
    paths off bare props entries and `cell-reproducibility.tsv:201`/`:212` give the pair one
    `run_one_digest`.

    The eleventh reason to read the split is that these two are the first rows here whose cell
    is blind for a reason that is **neither** the row's measured behaviour being a refusal nor
    a gap in `PRODUCED`. `Remove NaNs...`, the FFT pair, #335's three and `Straighten...` are
    all rows whose whole behaviour *is* an error message, and rightly so. These two are rows
    whose behaviour is to build a substack, and what the reference recorded is the **parser**
    failing -- because `showDialog:156` ships the `Slices:` field empty and the macro fork's
    reference arm reads an absent key back as the widget's own text, so `Integer.valueOf("")`
    throws before the command starts. So the cell is blind because the instrument's own
    suppression arm cannot reach this dialog's subject, which is a third reason for a row to
    be on this list and the first that says something about the harness rather than about
    either the port or the class. `docs/wayfinder/substack-maker-rows.md` §2, and
    `tests/test_substack_maker.py` grades both cells by asserting their *silence* -- 29
    produced keys, none moved -- because there is no answerable key left over to compare.

    **Thirty-six to thirty-seven with [#320](https://github.com/aseeber/PyFiji/issues/320), and
    the one new row is blind** -- `Install...`, and it is the **shortest cell this list has
    ever held**: `("threw",)`, one key, where `Find Commands...`' single-key `("wins",)` was
    the record and the eighteen-shape carries three. It is a sixth ticket every one of whose
    built rows lands on both lists, after #351's four, #331's three, #335's three, #314's
    one-of-three and #393's two -- and the arithmetic is #314's, because the ticket built one
    row of three and the other two are `MECHANISM_GAPS` entries this loop never reaches.

    The twelfth reason to read the split is that this row's cell is blind for a **fourth**
    reason, and the fourth one is the harness's *dismisser* rather than its suppression.
    #393's two were the macro fork's reference arm feeding a parser a field ij1 ships empty;
    this one never reaches a parser at all. `MacroInstaller.showDialog:387` is `OpenDialog`'s
    **three**-argument constructor, which reads a title-keyed option and has no `path=`
    fallback, so a real `java.awt.FileDialog` went on screen, the sweep's dismisser cancelled
    it, `OpenDialog.open:185` set `Macro.abort`, and `IJ.run`'s `testAbort` threw on the way
    out. So the whole cell is an artefact of the instrument having to answer a question only a
    person can -- *which file?* -- and the row's own work is ungraded by any cell.
    `docs/wayfinder/macros-rows.md` §3 reads it against `Run...`, whose cell is `-` because the
    **two**-argument constructor took `path=` and opened the harness's own file; the pair is
    the only place in this repo where one ticket's two cells differ by a constructor.
    `tests/test_macros_rows.py` grades both by shape.

    **Thirty-seven to thirty-eight with [#406](https://github.com/aseeber/PyFiji/issues/406),
    and the one new row joined this list by starting to work.** Every arrival above is a row a
    ticket *built*; `Image ▸ Adjust ▸ Line Width... ` was on the tree already, refusing, and
    crossed onto this list the moment `cs.is_built` began answering yes for it. So the list's
    own membership rule is doing exactly what it says — *built rows whose cell this instrument
    cannot check* — and the thirteenth reading is that the two halves of that phrase move
    independently: nothing about the cell changed.

    Its cell is `("wins",)`, a window and nothing else, which ties the record `Find Commands...`
    held alone. Those two rows reached the same shape from opposite ends: that one is
    `ij.plugin.CommandFinder`, whose window `ui/` had drawn since #15 and whose row #321
    registered on finding nothing missing, and this one is `ij.plugin.frame.LineWidthAdjuster`,
    whose window did not exist until #406 built the superclass it stops at. What makes both
    blind is neither of those — `wins` is `WindowManager.getNonImageTitles()` joined by `|` and
    `cs.PRODUCED` holds no window at all — so the instrument's gap is one window short of
    every row that opens one, and `tests/test_plug_in_frame.py` grades this cell instead, by
    deriving the reference's own **delta** out of `obs_a`.

    **Thirty-eight to forty-seven with [#412](https://github.com/aseeber/PyFiji/issues/412),
    and all nine arrivals are blind** — the largest single move this list has had, and the
    first ticket every one of whose rows lands on it with nothing answerable beside any of
    them. `ij.plugin.filter.Binary`'s eight operational rows take the eighteen-shape to
    twenty-six, and `Options...` takes `("prefs",)` from one row to two.

    The fourteenth reading is the one this ticket is the clearest case of anywhere in the
    file: **`command_survey.observable` and the destination oracle can disagree completely
    about a ticket and both be right.** `destination_check.py` reads nine rows discharged and
    the backlog falls by nine — its largest single fall — while this instrument's answer is
    that it cannot check a single one of the eighteen cells involved. Neither is wrong.
    `PRODUCED` is 29 image-and-window keys and the cells here are made of `log`, `threw`,
    `wins` and `prefs`; what the rows did is measured, it is simply measured in channels this
    census does not carry. `tests/test_binary_rows.py` §2 and §3 grade them against
    `IJ.logs`, `macro.aborted()` and `prefs.get`, and its §2 adds the half this list *can*
    contribute: a full `snapshot()` before against after, asserting that every one of the 29
    keys stayed put. A blind cell and an unmoved snapshot together say more than either.

    **Forty-seven to forty-nine with [#333](https://github.com/aseeber/PyFiji/issues/333) and
    fifty with [#337](https://github.com/aseeber/PyFiji/issues/337)**, and the fifteenth
    reading is `Images to Stack`'s: its cell is the `("log", "threw", "wins")` shape a
    twenty-ninth time, which is now more than half this list. What that shape has always meant
    is *ij1's own guard answered the row*, and this one adds the sharpest instance of why the
    census cannot grade such a cell: the evidence the row's ticket actually turns on is a
    **suffix the log line does not have** (`ImagesToStack.java:70`), and there is no key for an
    absent substring in `cs.PRODUCED` or anywhere else. `tests/test_images_to_stack.py` grades
    it by producing the presence instead — two stacks open, same refusal, longer line.

    **Fifty-one to fifty-two with [#432](https://github.com/aseeber/PyFiji/issues/432)**, and the
    sixteenth reading is the sharpest thing this list has to say about the word *unanswerable*.
    `Salt and Pepper` arrives on the `unanswerable` side and **not** on `blind`: its cell is
    `wins`, `log`, `threw` and `img.px`, and `img.px` **is** in `cs.PRODUCED`. So the census can
    answer exactly one of its four keys — and that one key is the one
    `docs/wayfinder/sampled-cells.tsv:13` forbids any ticket to assert, because
    `ij.plugin.filter.SaltAndPepper` draws from a `Random` a field initialiser created and no
    seed can reach.

    **Answerable and assertable are different properties, and this is the first row where they
    point in opposite directions.** Every earlier entry here is unanswerable because the census
    carries no channel for what the row did; this one is unanswerable in three channels and
    *misleading* in the fourth. `tests/test_salt_and_pepper.py` grades the row against 185
    purpose-built reference rows instead, seeded by reflection into the field ij1 makes
    unreachable — and the one cell of that table that is a second reading of `img.px` is the
    `unseeded` group's, whose committed value is the word `differ`.

    Its `after_b` half is worth a line of its own, because it is the only corroboration from a
    running Fiji that this row's flag word is load-bearing: on the 16-bit specimen the Log
    carries *"Salt and Pepper" requires an image of type: 8-bit grayscale, 8-bit color*, which
    is `PlugInFilterRunner`'s type check answering `DOES_8G+DOES_8C`. The reference reaches the
    same declaration from underneath, as the `ClassCastException` at `SaltAndPepper.java:27`
    that fires when nothing checks first.

    **Fifty-two to fifty-three with [#392](https://github.com/aseeber/PyFiji/issues/392)**, and
    the seventeenth reading is the plainest one this list has: `Statistics` is the first built
    row whose **entire** observable is the Results table. Its cell is `rtn`, `rthead` and `rt`,
    all three of them keys `cs.PRODUCED` has no channel for, so it lands on `blind` as well —
    and unlike every other blind entry here, nothing was lost in the recording. The row did
    exactly what it does; this instrument simply does not read tables.

    That is a different absence from `Montage to Stack...`'s, three entries down, where the
    cell is a notice call the census cannot speak. Here the census can see the table *moved*
    (`rtn=2>3` in the `obs_a` column) and cannot see what it moved to, which is the one thing
    the row is for. `tests/test_stack_statistics.py` grades it against 2,570 reference cells
    instead, `col.Voxels` through `col.Median` among them — so the reading is not that the row
    is ungraded, it is that **the cell and the grading are in different instruments**, and this
    list is the place that says which rows that is true of.

    **Fifty-three to fifty-four with [#330](https://github.com/aseeber/PyFiji/issues/330), and
    the eighteenth reading is that this list now holds *both* rows of one mechanism.**
    `Paste Control...`' whole recorded observable is `wins=Results|Paste Control` -- one key,
    the one this instrument cannot answer -- so it is unanswerable and blind on a cell that is
    right rather than thin, which is `Find Commands...`' case exactly and `Line Width... `'s.

    That third `("wins",)` cell is the reading. `Line Width... ` is the thirteenth entry above
    and this is the second row in the port to run on `ij.plugin.frame.PlugInFrame`, so **every
    row of that mechanism that is built lands here**, and will, because what a `PlugInFrame`
    row does is open a window and `wins` is where a window shows. So this is the first list
    entry whose arrival was *predictable from the mechanism* rather than from the class or the
    specimen set -- #316's `prefs` entry is the nearest, and that one is a shape of the
    instrument where this is a shape of the row.

    **Fifty-four to fifty-five with [#428](https://github.com/aseeber/PyFiji/issues/428), and
    the nineteenth reading is the first where the row is built and the cell is `THREW`.**
    `Fractal Box Count...` carries `wins`, `log` and `threw` on both specimens and nothing else
    — the Log window opening, the message in it, and the `Macro canceled` a one-argument
    `IJ.error` throws. `log` and `threw` are keys `cs.PRODUCED` has no channel for and `wins`
    is the one the entry above is about, so the row is unanswerable in all three and lands on
    `blind` too.

    What is new is that the cell is a **refusal that this port reproduces exactly** rather than
    a window this instrument cannot look into. Every entry above is a row that did its work
    where the census could not watch; this one is a row that did not do its work at all, on
    both specimens, for two different reasons — `ip.isBinary()` on pass a and
    `PlugInFilterRunner`'s type check on pass b — and the census cannot read either sentence
    because it reads no text. So the list has gained an entry whose grading is not *elsewhere*
    in the sense the four entries above mean: `tests/test_fractal_box_counter.py` asserts both
    halves of this very cell out of `command-effects.tsv` and then reproduces the first of them
    against a real `run`. A cell can be unanswerable to the instrument that recorded it and
    still be the row's own evidence.

    It too is graded from the other end, by `Find Commands...`' route rather than a new one:
    `tests/test_paste_controller.py` §1 derives the reference's own delta out of the `obs_a`
    cell and drives the row against a real `PasteControllerWindow`, asserting
    `WindowManager.get_non_image_titles()` -- which is literally what `wins` is read off
    (`tools/command_effects.js:1518`). And #330's own finding is one this list cannot see at
    all: `PasteController.java:46` writes `ij.gui.Roi`'s paste-mode static, and **no key of
    this census reads it**, so the row would produce this same cell with the statement deleted.
    An unanswerable cell is not an unevidenced row; an *answerable* one is not a complete one
    either.

    **Fifty-five to fifty-six with [#387](https://github.com/aseeber/PyFiji/issues/387), and
    the twentieth reading is the entry above's inverse: the same three keys, and *not* blind.**
    `Combine...` carries `wins`, `log` and `threw` — the three `cs.PRODUCED` has no channel for
    — beside **fifteen** it does have, because pass a is a real combination and the census read
    its pixels, its labels, its title, its window and its undo state. #428's row was
    unanswerable in all three keys it had; this one is unanswerable in three of eighteen.

    So the list now spans the whole range of *how much* of a cell an unanswerable key spoils,
    and the reading the two entries make together is that the two questions are independent: a
    row can be blind because its cell is thin (`Paste Control...`), blind because its cell is a
    refusal (`Fractal Box Count...`), or merely unanswerable because three of eighteen keys
    are windows and text. The `log` here is `error()`'s own sentence and the `threw` beside it
    on pass b is `Macro canceled` — the bit-depth refusal at `StackCombiner.java:24-27`, which
    means this row's two passes are a combination and a rejection and the instrument can read
    fifteen keys of the first and none of the second.
    """
    unanswerable, blind = [], []
    for row in cs.effects():
        label = row["label"]
        if label not in executer.COMMANDS:
            continue
        factory, _ = executer.COMMANDS[label]
        if not cs.is_built(factory, label):
            continue
        for which in ("after_a", "after_b"):
            if row[which] in ("-", ""):
                continue
            keys = {key for key, _ in cs.cell_keys(row[which])}
            if keys and not keys <= set(cs.PRODUCED):
                unanswerable.append(label)
                if not keys & set(cs.PRODUCED):
                    blind.append(label)
            break

    # **56 -> 60 with [#482](https://github.com/aseeber/PyFiji/issues/482)**, and the four are
    # the rows that ticket turned green: `Tiff...`, `Selection...`, `XY Coordinates...` and
    # `Results...`. Every one of their cells carries `files=`, which is one of the thirteen
    # keys `cs.PRODUCED` refuses — so this list grows by exactly the size of that landing, and
    # none of the four is *blind*, because each cell also carries keys the serialiser answers.
    #
    # Worth reading as the shape of the debt rather than as four more rows: a ticket that
    # builds a **writer** adds to this list by construction, because what a writer moves is
    # the directory and that is the key nothing here produces. `tests/test_save_dialog.py`
    # derives `Tiff...`'s `files=` term by hand for exactly that reason.
    #
    # **60 -> 61 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, and the one row
    # is `Plugins ▸ Shortcuts ▸ List Shortcuts`, whose whole cell is `wins=`. So the sentence
    # above generalises the way a one-instance reading usually does not: **a ticket that
    # builds a *window* adds to this list by construction too**, for the identical reason a
    # writer does — what a window moves is `WindowManager.getNonImageTitles()`, and that is a
    # key `cs.PRODUCED` refuses. `tests/test_text_window.py` §5 derives that row's `wins=`
    # delta by hand, exactly as `tests/test_save_dialog.py` derives `Tiff...`'s `files=`.
    #
    # Two landings, two mechanisms, one shape: the keys this serialiser cannot produce are the
    # keys that live *outside* the image, and both of the mechanisms paid so far move one.
    #
    # **61 -> 62 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, and the one row is
    # `Plugins ▸ Shortcuts ▸ List Commands`, whose whole cell is `wins=` — the same key and the
    # same construction as #483's row one entry above. So the generalisation holds a second
    # time with nothing new in it, which is the outcome a one-instance reading is supposed to
    # be checked for and usually is not.
    #
    # The one thing it adds: #483 built the *window class* and #493 built the *method that
    # shows a table in one*, two different mechanisms, and the row each freed lands here for
    # the identical reason. A key outside the image does not care which mechanism moved it.
    #
    # **62 -> 69 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, seven rows at
    # once, and it is the **largest single arrival this figure has had**. Every one of the
    # seven is `wins=` and nothing else -- six `Plugins > New` rows and
    # `Plugins > Macros > Edit...` -- so the generalisation this pin is about (*a key outside
    # the image is a key the instrument cannot answer, whichever mechanism moved it*) holds a
    # third time and holds over a whole class rather than over one row.
    #
    # What seven at once adds to #483's one and #493's one: the rows arrive from **two**
    # classes on one mechanism, and `Edit...`'s cell is a `THREW` whose `after` column carries
    # no state term at all. So the blind set now contains a row whose reference never reached
    # the arm the port runs -- a shape neither earlier arrival had, and the reason
    # `tests/test_editor.py` §5 drives that arm separately instead of grading it here.
    # **69 -> 75 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, six rows, and it
    # ties #495's seven for the largest arrival while splitting across the two lists where
    # every earlier arrival landed wholly on one. All six carry `files=`, which `PRODUCED`
    # has no channel for; only two carry it *alone*. The note beside `LUT...` in the `blind`
    # literal below is the argument and is not repeated here.
    # **75 -> 76 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, one row —
    # `Image > Color > Color Picker...` — and it is #483's and #493's entry a **third** time
    # with one thing in it that is new. The cell is `wins=Results|CP; dlg=ColorPicker[CP]`, so
    # **two** of its keys are outside the image rather than one: `wins` is the
    # `getNonImageTitles()` key those two entries generalised over, and `dlg` is the
    # dismisser's own sighting of a showing `java.awt.Dialog` — a key that is not a property of
    # the application at all but of the *instrument watching it*, which is why no serialiser
    # could ever produce it. So the generalisation holds a third time and sharpens: a key
    # outside the image does not care which mechanism moved it, and some of these keys are
    # outside the *program*.
    # **76 -> 77 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, one row --
    # `Image > Hyperstacks > Reduce Dimensionality...` -- and it is the first arrival here
    # whose row started running because of a **measurement** rather than a build. Nothing
    # was transcribed for it: ij1's own guard at `run:32-34` returns above the dialog on
    # both committed specimens, and the only thing refusing the row was a `MENU_GAPS` entry
    # naming a layout pass the macro arm never reaches.
    #
    # Its cell is `wins=Results|Log; log=Reducer: HyperStack required ; threw=...Macro
    # canceled`, so all three of its keys are outside `PRODUCED` and it is **blind**. That
    # makes it the fourth shape this list has collected -- a writer's row, a window's row,
    # a dismisser's sighting, and now an **error** row: what the click does is log and
    # abort, and neither is a property of the image. `tests/test_hyperstack_rows.py` is
    # where the three terms are compared, by hand, for the reason every entry in this list
    # has to be compared by hand.
    # **77 -> 79 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, two rows, and the pair
    # is the sharpest illustration this list has of *which* of a ticket's rows reach it.
    # That ticket freed four labels. `temp` and `Image` do not arrive, because their
    # cells are `-` on both specimens -- `File > Show Folder`'s effect leaves the JVM and
    # the instrument recorded `NO INSTRUMENT` -- so a row with no cell cannot have an
    # unanswerable key. `Home` arrives on a cell that is *noise*: `sysclip=` on one
    # specimen and `sysclip=text:...>ERR:IllegalStateException` on the other, the system
    # clipboard another row contaminated, which is the key this list was invented for
    # (`Internal Clipboard`, the docstring's fifth reading). `File > Save As > Image
    # Sequence... ` arrives on `log=`, `prefs=` and `threw=`, none of them in `PRODUCED`.
    #
    # So one ticket put two rows here for two unrelated reasons and kept two out for a
    # third, and none of the three is about the mechanism it paid. An unanswerable key is
    # a property of the *cell*, which is what this pin has said eleven ways and is here
    # saying by the rows that did not arrive.
    #
    # **79 -> 80 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the one that
    # arrives is `Edit ▸ Options ▸ Compiler...` on `prefs=`. The row started running without
    # anything being built: its `MENU_GAPS` entry named a widget `generic_dialog.layout`
    # refuses and `GenericDialog.showDialog` returns above `layout` under macro options, so
    # the cell was taken past it. Its whole cell is `prefs=(+.javac.target=8)`, and `prefs`
    # is not one of the 29 keys `snapshot` answers, so the row joins this list on the day it
    # joins the built population.
    #
    # Worth one line because it is the **first arrival here from a row that was re-measured
    # rather than transcribed**, and it sharpens what this pin is about: an unanswerable key
    # is a property of the cell, and a row can acquire one by nothing changing about the cell
    # at all. `tests/test_compiler_rows.py` grades the cell the only way it can be graded —
    # the value read back out of the preference and matched against the committed string.
    # **80 -> 81 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, and the one that
    # arrives is `Analyze ▸ Measure` on `rtn`/`rthead`/`rt`. Three unanswerable keys in one
    # cell, which no earlier arrival here has had, and they are unanswerable for the reason
    # `command_survey`'s `OBSERVABLE_KEYS` note gives: `snapshot` does not produce them. **The
    # state exists** — `ij1/results_table.py` has had it since #96 and `ij1/analyzer.py` since
    # #327 — so this is the `clip` case before #304 closed it and not the `sysclip` case that
    # never will be: a key the port could answer and the serialiser has not been taught.
    #
    # Worth one line because it is the strongest entry this pin has for *"an unanswerable key
    # is a property of the serialiser as well as of the cell"*. `tests/test_analyzer.py`
    # grades all three by hand — `rtn`, `rthead` and the `rt` digest, against both specimens —
    # so the row is measured whole while this list says it cannot be, and the two are both
    # right about different instruments.
    # **81 -> 82 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, and it is the
    # first arrival here on a `dlg=` term. `Image ▸ Stacks ▸ Tools  ▸ Insert...`'s whole cell
    # is `dlg=MessageDialog[Stack Inserter]`, and `dlg` is not one of `PRODUCED`'s keys — it
    # is one of `command_effects.js:1799`'s three `EXTRA_KEYS`, read off the reference JVM's
    # own window registry by `dialogsSeen()`.
    #
    # **This is a third kind of unanswerable, and the sharpest one.** The `files=` and `wins=`
    # entries above are keys outside the image that the serialiser *could* be taught; `sysclip`
    # is noise another row contaminated. This one is neither: `dlg=` is unanswerable because a
    # headless PyFiji **does not and should not produce it**. `IJ.java:816-817` builds no
    # dialog when there is no application, so a port that filled this key would be reporting a
    # window ij1 also would not have opened. The row reproduces every other term of its cell —
    # all of them `-` — and `tests/test_stacks_tools_rows.py` grades what it writes instead.
    #
    # The ticket's other five rows do **not** arrive, and that is worth one line: their cells
    # are empty on both specimens, so there is no key to be unable to answer. Five rows landing
    # with no effect on this figure and one landing with one is the cleanest statement this pin
    # has that it measures the *cell* and not the row.
    # **82 -> 86 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, four rows, and
    # **all four are blind** -- so this is the fifth ticket every one of whose arrivals lands
    # on both lists, after #351's four, #331's three, #335's three and #412's nine.
    #
    # What makes it the sharpest entry this pin has is the row that does **not** arrive. The
    # ticket built five and `Results to Image` is absent, because every key its cell moves is
    # inside `PRODUCED` -- it is an *image* in a *window*, which is the half of the serialiser
    # this port has had since #51. The four that arrive are the four whose cells are
    # `rtn`/`rthead`/`rt` or `wins`, and they arrive for **three different reasons**:
    #
    #   * `Image to Results` and `Results... ` are #327's case exactly -- a key the port could
    #     answer and the serialiser has not been taught. The reason is no longer *no
    #     `ResultsTable`*: `command_survey.precondition` does not seed the system table, so
    #     every row's `rt=2` pre-state would compare against an empty one, and seeding it is a
    #     change to all 424 rows. `tests/test_simple_commands.py` grades `Image to Results`'
    #     three keys by hand on both specimens.
    #   * `Table... `' whole cell is `wins`, which is refused by **ruling** (#326) and not by
    #     absence -- the `Find Commands...` case, and the second row on this list whose entire
    #     observable is one unanswerable key.
    #   * `Save XY Coordinates...`' cell is `files`, which no `PRODUCED` key has ever covered,
    #     and the row arrives here on the commit that **stopped it refusing**: #507 had filed
    #     it behind `ResultsTable.saveAs` on a measurement taken with a `zlib.crc32` against a
    #     four-byte SHA-256 prefix, and #516 ran the comparison the cell is written in and got
    #     Fiji's own digests on both specimens. So a row can arrive on this list carrying the
    #     strongest evidence in the ticket, which is the docstring's claim at its limit:
    #     `tests/test_xy_coordinates.py` grades 2,800 bytes and `44123408` by hand.
    #
    # One ticket, four arrivals, three reasons, and a fifth row that is the only one here the
    # serialiser can read whole. Read the split rather than the total.
    # **86 -> 87 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one arrival and
    # a reason this list has had before only from the other side: `File > Save` started
    # running, and its whole observable is `files=` plus `img.chg`. `files` is not in
    # `command_survey.PRODUCED`, so the row lands here the moment it runs -- a built row whose
    # cell no whole-cell comparison can read.
    #
    # **And it is the first arrival whose key the port could now answer.** #517 made the
    # staged working directory Fiji's own bytes, so a `files=` term is derivable where it was
    # not; what keeps the row here is that nobody has put the key in `PRODUCED`, which moves
    # every row's observable and is its own measurement. So this entry records a blindness
    # that has stopped being necessary rather than one that is -- which the docstring's rule
    # does not distinguish, and should be read here rather than inferred from the total.
    # **87 -> 88 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, one arrival of
    # three rows that started running -- and the two that do **not** arrive are the point.
    # `List Elements` lands here because its whole observable is `wins`, which is
    # `getNonImageTitles()` and has never been in `PRODUCED`; `Add Image...` stays off because
    # both its keys (`undo`, `img.ovl`) are inside it, and `Image to Selection...` stays off
    # because its cell is `-` and an empty cell names no key at all.
    #
    # So one landing produced all three shapes this list distinguishes, on one class: a row
    # the serialiser reads whole, a row whose cell is empty, and a row whose entire cell is
    # one key the serialiser has never answered. **And the third is answered anyway** --
    # `tests/test_overlay_commands.py` reads `WindowManager.get_non_image_titles()` directly
    # and grades the transition the cell records, which is the `Table... ` and
    # `Find Commands...` shape with a window that actually opens. An unanswerable cell is not
    # an unevidenced row, and this is the clearest single-ticket demonstration of it the list
    # has: three rows, three readings, one of them this list cannot see.
    # **88 -> 89 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one arrival of
    # two rows that started running, and the pair repeats the split the entry above found on
    # one class: `NaN Background` lands here because its whole cell is `wins`, `log` and
    # `threw` and none of the three is in `PRODUCED`, while `Measure Overlay` stays off
    # because its cell is `-` and an empty cell names no key at all.
    #
    # **The two unanswerable keys are not equally unanswerable, and this is the first row
    # where that shows.** `wins` is a registry `command_survey.snapshot` could answer and
    # does not; `log` and `threw` are the *harness's* record of a JVM-side exception and of
    # ij1's Log window, and PyFiji's equivalents (`IJ.logs`, `macro.abort`) are a different
    # shape rather than an unimplemented one. So this row would stay on this list even if
    # `wins` landed in `PRODUCED` tomorrow -- `tests/test_image_math.py` grades it by
    # re-escaping `IJ.logs`' last line into the reference's own rendering of a newline, which
    # is the `Table... ` reading applied to a channel the serialiser is not for.
    # **89 -> 90 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, one arrival out
    # of two rows that started running, and the split is the same one the two entries above
    # found — `Add Shortcut by Name... ` lands because its whole cell is `wins`, `log` and
    # `threw`, and `Add Shortcut... ` stays off because its cell is `-` on both specimens.
    #
    # **The row that stays off is the one this pin should be read against, and for a reason
    # no entry above has.** `Add Shortcut... `'s cell is empty *and its row is not*: it
    # installs a menu row, an accelerator, a command-table entry and a `Menus.pluginsPrefs`
    # receipt, and the harness watches none of the four. So this list's silence about it is
    # right by its own rule (an empty cell names no key) and is **not** the usual reading of
    # that silence, which is *the serialiser read everything there was*. The receipt is
    # watched by `tools/options_census.js`'s `shortcuts` term, which drives seven rows and
    # not this one, so no committed reference anywhere recorded what the row wrote.
    # `tests/test_live_menu_bar.py` asserts the cell as the invariance it is and the install
    # against the model beside it. An unanswerable cell is not an unevidenced row; an
    # **empty** one need not be either.
    # **90 -> 91 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, one arrival out
    # of two rows that started running, and the split is the same one the three entries above
    # found a **fourth** time: `Enlarge...` lands because its cell carries `prefs`, which no
    # `PRODUCED` key covers, and `Properties...` stays off because its cell is `-` on both
    # specimens.
    #
    # **It is `Save XY Coordinates...`' shape and not `Add Shortcut... `'s**, which is the
    # distinction the entry above drew. `prefs` is unanswerable in the `files` sense — the
    # harness reads `IJ_Prefs.txt`'s key count and a digest of the file, which is a *shape*
    # this port's session-scoped `prefs` (ADR 0011) has no counterpart for rather than a
    # serialiser that has not been taught. And the row is not unevidenced: the cell's two
    # keys are the two `RoiEnlarger.run:33-34` writes, and
    # `tests/test_selection_rows.py::test_enlarge_reproduces_its_whole_committed_cell_on_both
    # _specimens` compares both against `prefs.get`. An unanswerable cell is not an
    # unevidenced row, for the fifth time.
    # **91 -> 93 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, and it is the
    # first entry in this ledger where **both** of a landing's rows arrive. `Text File... `
    # lands because its whole cell is `wins=`, and `Text...` because its cell is `wins=`,
    # `log=` and `threw=` — the three keys the entry above calls *not equally unanswerable*,
    # all on one row.
    #
    # So the split the four entries above record — a cell with an unanswerable key arrives, an
    # empty cell does not — holds a fifth time without supplying a counter-example, and what is
    # new is that neither of these two cells is empty. That is the population this pin exists
    # to bound: a row that runs and whose cell the serialiser cannot read is the row a reader
    # should check by hand, and both of these are graded by hand — `tests/test_import_rows.py`
    # §9 derives the `wins=` delta off the reference's own `obs` term, and
    # `tests/test_save_as_rows.py` §9 reproduces the `log=` line through the reference's own
    # rendering of a newline. An unanswerable cell is not an unevidenced row, for the sixth and
    # seventh times.
    # **93 -> 96 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the largest
    # arrival this list has had since #412's nine, and **all three** of the landing's rows
    # arrive — on the *same* key, `wins`, which the entry above calls a registry `snapshot`
    # could answer and does not. Every one of these cells opens a window called `ROI Manager`,
    # so a landing that opens a window puts its whole set here by construction, and that is a
    # reading no earlier entry could take: the first six entries above are about cells, and
    # this one is about a **window class**.
    #
    # **Only one of the three is blind, and the split is the sharpest this list has.** The
    # three cells are drawn from one row of the reference apiece and they partition the
    # question: `ROI Manager...` is `wins` plus `roiman`, `To ROI Manager` is those two plus
    # `img.roi` and `img.ovl`, and `From ROI Manager` is `wins`, `log` and `threw` — nothing
    # the serialiser answers. So one mechanism, three rows, three different distances from
    # `PRODUCED`, and `roiman` **is** in `PRODUCED`, which is why two of the three keep an
    # answerable key despite every one of them being about the same window.
    #
    # **96 -> 98 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and the entry
    # above repeats exactly: both of that landing's rows arrive, both on `wins`, because both
    # open a window and `wins` is the key a registry `snapshot` could answer and does not. Two
    # tickets running have now put their whole set here by construction.
    #
    # **The split is the opposite of #537's and that is the reading.** Those three rows sat at
    # three different distances from `PRODUCED`; these two sit at the *same* one — `wins` is
    # the only unanswerable key either cell carries, and neither touches an image at all. So a
    # window landing contributes rows here whether its windows do anything or not, and the
    # size of the arrival measures the number of **windows**, never the depth of the rows.
    # **98 -> 99 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, one arrival —
    # `Monitor Events...`, whose cell is `wins=Results|Log; log=EventListener started \n`.
    # Both of its keys are the `log=`/`wins=` pair #528's two rows brought in, so the split
    # this ledger records holds a sixth time with no new *kind* of key.
    #
    # **And this row is the sharpest case the ledger has of why an unanswerable cell is not
    # an unevidenced row** — it is the first where the cell is unanswerable *and* the row is
    # under-determined by it even when read by hand. `:19`'s log line is the last statement of
    # `EventListener.run`, so a method that logged and did nothing else would reproduce both
    # keys exactly; what distinguishes the row from that stub is the four registry
    # subscriptions, which no cell has a key for and no serialiser could grow one for.
    # `tests/test_utilities_rows.py` asserts the registries beside the line for that reason,
    # and `tests/test_event_listener.py` grades what they then hear. An unanswerable cell is
    # not an unevidenced row, for the eighth time, and here it is not even a *sufficient* one.
    # **99 -> 100 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and the
    # arrival is `ZIP...`: a row that started running whose cell carries a `files=` key,
    # which `command_survey.PRODUCED` refuses by name. It joins this set the ordinary
    # way and is the one member of it whose unanswerable key is nonetheless **graded** --
    # `tests/test_zip_output_stream.py` reads the `files=` term by hand, including the
    # digest, by recovering the clock Fiji stamped into the archive. So an unanswerable
    # cell is not an ungradeable one either, which is a second reading this ledger had
    # no case of: every earlier member is unanswerable because no serialiser could emit
    # the key, and this one is unanswerable for the same reason and answered anyway.
    # **100 -> 101 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and the
    # arrival is `Synchronize Windows` — a window row whose **only** unanswerable key is
    # `wins`, which is #535's pair exactly and the seventh time this ledger's split has
    # held with no new *kind* of key. What it adds to the #538 entry above is that entry's
    # own argument at a larger size: the cell is `wins=Results|Synchronize Windows` and
    # nothing else, so a class that opened an empty frame with the right title would
    # reproduce it whole — and what distinguishes the row from that stub is a broadcast no
    # cell has a key for, because `command_survey.snapshot` records **one** image's state
    # and this row's behaviour is a relation between two. `tests/test_sync_windows.py`
    # grades it against `SyncWindows.java:153-214` read beside `StackWindow.java:149-166`,
    # which is weaker than a reference and is the strongest thing there is here.
    # An unanswerable cell is not an unevidenced row, for the ninth time.
    # **101 -> 104 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, three
    # arrivals at once and all three one class — `Brightness/Contrast...`,
    # `Window/Level...` and `Color Balance...`. Their unanswerable keys are `wins` and
    # `dlg`, which is #535's pair plus the window term #499 added, so the split holds an
    # eighth time with no new *kind* of key.
    #
    # What three-at-once adds is the #538 and #547 argument given a case where the
    # **stub** is shared. One empty dialog with the right title would reproduce any one of
    # these cells; one empty dialog with a `setTitle` would reproduce all three, because
    # ij1's own class is one object at three titles. So the distance between the cell and
    # the row is not three distances here, it is one — and what closes it is
    # `tests/test_contrast_adjuster.py`'s §2, which drives all nine ordered pairs of the
    # singleton door and is the only evidence in the tree that the three rows are the same
    # window rather than three. An unanswerable cell is not an unevidenced row, for the
    # tenth time, and here three rows are evidenced by one assertion none of their cells
    # could have asked for.
    # **104 -> 105 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one arrival,
    # and its unanswerable keys are `wins` and `dlg` again -- so the split holds a **ninth**
    # time with still no new *kind* of key, which is now the longest run this assertion has.
    #
    # What one-at-a-time adds back to the entry above is the control it could not have: there
    # the stub was shared and the distance between three cells and three rows was one
    # distance, and here it is one cell, one row and one distance, with `img.thr` as a third
    # key that is **not** unanswerable. `Threshold...` is therefore the first row on this list
    # whose cell carries a term a stub could not fake -- `51-199 > 98-255` is
    # `auto_thresholder.default_iso_data` over the specimen's roi histogram -- and it is still
    # counted here, because `wins` and `dlg` are unanswerable whatever else the cell holds.
    # An unanswerable cell is not an unevidenced row for the eleventh time, and this is the
    # first time the same cell is both.
    # **105 -> 107 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, two arrivals,
    # and they are the two rows that landed: `Process ▸ Batch ▸ Measure...` and
    # `Convert...`. Their unanswerable keys are `dlg` and `threw` — and `threw` is the first
    # **new kind** of key this list has gained since the run the entry above calls the
    # longest it has had, which ends at nine.
    #
    # It is a new kind in the way that matters: `dlg` and `wins` are unanswerable because
    # `PRODUCED` has no serialiser for a window, where `threw` is unanswerable because this
    # port **deliberately does not throw** — `Macro.abort()` unwinds only on a macro
    # interpreter's thread (`ij1/macro.py`) and the reference harness drove both rows from
    # one. So the cell records an exception and the row records a flag, and no widening of
    # `PRODUCED` could close that: it is a ruling, like `sysclip`, and not an absence.
    # `tests/test_batch_rows.py` §8 and `tests/test_directory_chooser.py` §3 are the
    # different assertions the docstring's rule asks for, and they assert `macro.aborted()`.
    # **107 -> 108 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, one
    # arrival — `Image ▸ Stacks ▸ Label...` — and its unanswerable key is `prefs`, the
    # oldest kind on this list and the one the whole section opened on. So the run of
    # entries with no new *kind* of key restarts at one after #561 ended it at nine.
    #
    # **What this arrival is worth is the other two keys.** The cell is
    # `undo`, `prefs` and `img.px`, so two of three are answerable and the row is
    # unanswerable and emphatically **not** blind — and the answerable one is a digest of
    # every pixel of a seventeen-slice stack, reproduced on both specimens. That is the
    # far end of the range the docstring's last paragraph was describing: this list now
    # holds rows whose cell is *nothing but* an unanswerable key (`Gel Analyzer
    # Options...`, `prefs` alone) and a row whose single unanswerable key sits beside the
    # strongest cell any row here has. The same `prefs` key, at both extremes, and the
    # distance between them is the whole argument for reading the split rather than the
    # total.
    #
    # And `prefs` is unanswerable here for the ordinary reason rather than a ruling:
    # `dialogItemChanged:164`'s `Prefs.set("label.format", format)` is written and
    # `tests/test_stack_labeler.py` asserts it off `prefs._session` directly, because
    # ADR 0011 keeps PyFiji out of the file and `PRODUCED` has no serialiser for the
    # table. A different assertion, which is what the docstring's rule asks for.
    # **108 -> 109 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, one arrival —
    # `File ▸ Save As ▸ PNG...` — and its unanswerable key is `files=`, which
    # `command_survey.PRODUCED` refuses by name. That is `ZIP...`'s key arriving by `ZIP...`'s
    # route a second time, so there is still no new *kind* on this list.
    #
    # **What the second instance settles is the reading #546 could only state once.** That
    # entry called `ZIP...` *the one member whose unanswerable key is nonetheless graded* —
    # true, and a sample of one. `tests/test_png_writer.py` reads this row's `files=` term by
    # hand too, digest included (`o.tif 1350:00803d13` and `733:8b1c84d0`), and it does so
    # **without** the trick that made ZIP's possible: there the grading had to recover the
    # clock Fiji stamped into the archive, and here the bytes are a function of the image
    # alone. So the pair now bounds the claim rather than illustrating it — `files=` is
    # unanswerable because no serialiser can emit a file, and whether a *ticket* can answer it
    # anyway depends on whether the format's bytes depend on anything but the image.
    #
    # **109 -> 110 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one arrival
    # — `Process ▸ Math ▸ Macro...` — and its unanswerable key is **`prefs=`**, which is a
    # third route onto this list and the first that is not a file. `ImageMath.java:257` is
    # `Prefs.set(MACRO_KEY, macro)` on every successful click, and `command_survey.PRODUCED`
    # has no serialiser for the preference table because ADR 0011 keeps PyFiji out of the
    # file at all.
    #
    # So it arrives by the route the `label.format` paragraph above describes rather than
    # by `ZIP...`'s, and it is **graded the same way**: `tests/test_macro_language.py`
    # reads `prefs.get(prefs.MATH_MACRO)` directly and asserts the cell's own
    # `(+.math.macro=v=v+50*sin(d/10))` term beside it. Two kinds of unanswerable key, both
    # answered by hand, and the difference is only which table the serialiser lacks.
    # **110 -> 111 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and the
    # arriving row is a *newly built* one rather than a newly unanswerable key:
    # `Analyze > Tools > Curve Fitting...` runs, and its cell's only term is `wins`, which
    # `command_survey.PRODUCED` rules out for good (`:4685-4692` — the reference's launch
    # had a `Results` window this port cannot have, so producing it compares a name against
    # a name it can never equal). So this population grows whenever a **window** row lands,
    # and it says nothing about that row's evidence: `tests/test_fitter.py` asserts the live
    # `WindowManager.get_non_image_titles()` instead, which is the same claim minus the one
    # title the reference can have and this port cannot.
    # **111 -> 112 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one arrival
    # — `Image ▸ Stacks ▸ Measure Stack...` — and it carries **three** unanswerable keys,
    # `rt`, `rthead` and `rtn`, with **no new kind** among them: six built rows already
    # share exactly that triple — `Results... `, `Statistics`, `Image to Results`,
    # `Measure`, `Summarize` and `Clear Results`, derived rather than listed from memory —
    # because `cs.precondition` does not seed the system table and so the three stay
    # outside `PRODUCED` for every row at once. The seventh instance is the first to arrive
    # by a *macro*.
    #
    # **And it is the sharpest case yet of unanswerable-is-not-unevidenced**, because the
    # hand grading here is strictly stronger than anything the serialiser could have done:
    # `tests/test_macro_language.py` reads all three terms off a live table on both
    # specimens, and `rt` is every column of all seventeen rows rendered through
    # `getRowAsString`. So this row is unanswerable in three of five keys and graded on all
    # five — the two that `PRODUCED` does answer, `img.slice` and `img.pos`, being the
    # weaker half of the cell rather than the stronger.
    # 112 -> 113 with [#597](https://github.com/aseeber/PyFiji/issues/597): `Record...`
    # started running, and its cell's only key is `wins`, which this instrument cannot
    # check. So a row joining this count is a row that LANDED -- the count rises when the
    # port gets better, which is this file's own reading of what `unanswerable` measures.
    # 113 -> 114 with [#599](https://github.com/aseeber/PyFiji/issues/599), and **three
    # rows landed to move it by one**, which is the entry above read at a larger size.
    # `Capture Screen`, `Capture Delayed...` and `Capture Image` all started running; only
    # one of the three joins this count, because the other two cells carry terms this
    # instrument can check. So the count is of *cells with an unanswerable key* and not of
    # rows that landed, and the first landing of more than one row at a time is what makes
    # that legible -- the same distinction `silent_arms.ROW_EXPOSURE` drew on the same
    # commit from the other side, where three rows moved a pin by three.
    # 114 -> 116 with [#605](https://github.com/aseeber/PyFiji/issues/605), and **two
    # rows landed to move it by two** -- the clean counterexample to the entry above.
    # `Macro... ` and `Virtual Stack...` both carry `log=` and `threw=`, which this
    # instrument cannot check, and neither carries a second key that it can; where
    # #599's three capture rows split 1/2 because two of them had checkable terms.
    # So the ratio is a property of the cells and nothing else, and the pair of entries
    # now brackets it: three rows moving it by one, and two moving it by two.
    # **116 -> 117 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and the arrival is this population's own rule
    # working: a row that starts running joins the set of *built* rows, and
    # `Interactive Interpreter...`' cell carries `wins=`, which this list counts as
    # unanswerable because the reference's precondition has a `Results` window up that
    # this port may not. The row's `wins=` term **is** asserted, as a delta, in
    # `tests/test_interactive_interpreter.py` -- so the population grows on a landing
    # that added an oracle, which is the clearest statement available that this count
    # measures the *key* and not whether anybody checked it.
    # **117 -> 118 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, the same
    # rule a second consecutive time and with the sharpest possible contrast: `Gif...`
    # joins the *built* rows and its cell carries `files=`, which this list counts as
    # unanswerable -- on the very landing that graded that term whole, length and digest,
    # on both specimens. So a row whose `files=` is the strongest oracle in this tree
    # enters the population named for keys nobody can check, because the population is
    # keyed on `PRODUCED` and `files` has never been in it.
    # **118 -> 119 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, the same rule
    # a third consecutive time and with the sharpest contrast yet: `Open Next` joins the
    # *built* rows and its whole cell is `dlg=`, which this list counts as unanswerable --
    # on the landing that asserted that exact term, class and title, on both specimens, in
    # `tests/test_file_rows.py`. The two entries above each had one unanswerable key beside
    # answerable ones; this row's cell has **nothing else in it**, so a row can enter a
    # population named for keys nobody can check while being, key for key, completely
    # checked. The population is keyed on `PRODUCED` and `dlg` has never been in it.
    # **119 -> 120 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, the same
    # rule a fourth consecutive time and on a cell that is **almost entirely answerable**:
    # `Display LUTs` joins the built rows with twenty-four keys, nineteen of which that
    # ticket asserts against `command-effects.tsv:174` character for character. The key
    # that puts it here is `prefs`, which `PRODUCED` has never carried -- so a row this
    # tree grades nineteen ways enters the population named for keys nobody can check, on
    # the strength of one preference write by `Canvas Size...`. The three entries above
    # walked this rule from *one unanswerable key beside answerable ones* to *nothing but
    # an unanswerable key*; this one is the other end of that range, and the population is
    # still keyed on `PRODUCED` and still cannot see any of it.
    #
    # **120 -> 121 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, the same rule
    # a fifth consecutive time, and on the cell that is the **most** answerable of the five:
    # `Jpeg...` enters this population with six keys, every one of which that ticket asserts
    # against `command-effects.tsv:72` -- `files=` included, byte for byte on both specimens.
    # The key that puts it here is `files`, which `PRODUCED` deliberately does not carry
    # (`tests/test_png_writer.py` calls it *the one exclusion, named*), so a row whose whole
    # cell is checked lands in a population named for keys nobody can check. That is this
    # rule's sharpest statement yet: the population is keyed on `PRODUCED`, and `PRODUCED`
    # is a list of what the *sweep* can derive, not a list of what anybody has graded.
    #
    # **121 -> 122 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, the same
    # rule a sixth consecutive time, and this entry is the *other* end from #628's. That
    # cell was the most answerable of the five and every key of it was asserted; this one's
    # is `File ▸ Import ▸ AVI...`, whose whole recorded observable is two keys -- `wins` and
    # `log` -- and **neither is in `PRODUCED`**, with the `log` value carrying two stack
    # frames from inside a JDK build (`java.io.RandomAccessFile.open0(Native Method)`) that
    # nothing written in Python can produce. So the population now spans a cell checked key
    # for key and a cell that is unanswerable twice over, and the membership test did not
    # change: it is still *does this cell name a key `PRODUCED` does not carry*, and it
    # still says nothing about how much of the cell anybody has graded. **The row is built
    # and the cell is not reproducible**, which is the distinction this population exists to
    # keep and the only one it can make.
    #
    # **122 -> 123 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, the same
    # rule a seventh consecutive time, and the arrival is the **purest specimen the
    # population has ever had**: `Help ▸ Examples ▸ Open as Panel`'s whole recorded
    # observable is `prefs`, one key, which `PRODUCED` does not carry — and that ticket
    # asserts the cell **whole**, rebuilt from the two values the port leaves in the table
    # rather than matched piecewise. #628's arrival was a six-key cell checked byte for
    # byte and #637's was two keys neither of which anything here can produce; this one is a
    # one-key cell that is **fully graded and entirely outside `PRODUCED`**. So the span of
    # this population now runs from *checked and answerable by the sweep* through *checked
    # and invisible to it* to *unanswerable twice over*, and the membership test still says
    # only the one thing: does this cell name a key `PRODUCED` does not carry.
    #
    # **123 -> 124 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, the same
    # rule an eighth consecutive time, and the arrival is #649's shape one commit later and
    # one step further out: `Plugins > Utilities > ImageJ Properties`' whole recorded
    # observable is `wins`, one key, which `PRODUCED` does not carry — and this cell is the
    # first in the population that **could not be graded whole even in principle**. Four of
    # the window's eighty lines carry an absolute user path, so `tools/redaction_sweep.py`
    # forbids committing a reference for its text to this repository at all; what #648
    # asserts instead is the window's *shape*, and the cell's one key.
    #
    # So the span runs from *checked and answerable by the sweep* (#628) through *checked
    # and invisible to it* (#649) to *unanswerable twice over* (#637) and now to
    # *ungradable by this repository's own rules*. The membership test still says only the
    # one thing, and it is worth noticing that it has now admitted a row for a reason that
    # has nothing to do with `PRODUCED`'s contents and everything to do with another
    # ratchet: the two happen to agree here, and nothing derives that they must.
    #
    # **124 -> 125 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, the same
    # rule a ninth consecutive time, and the arrival is the **inverse** of the three
    # above it. `Plugins > Utilities > Monitor Memory...`' whole recorded observable is
    # `prefs`, one key, which `PRODUCED` does not carry -- and unlike #648's, this cell
    # is not ungradable: its one term reproduces exactly, and its value is derivable
    # from `gui.center` with no screen at all. The row is here because the *instrument*
    # cannot check the key, not because nothing can.
    #
    # So the span the entry above described -- *checked and answerable* through
    # *unanswerable twice over* to *ungradable by this repository's own rules* -- gets
    # a fourth point that sits back at the near end while still being admitted. The
    # membership test says only the one thing, and this is the clearest evidence yet
    # that the one thing is about `PRODUCED`'s vocabulary and not about evidence: a
    # cell this repository grades twice over, by its term and by its arithmetic, is in
    # the same list as one it is forbidden to take a reference for.
    #
    # **125 -> 126 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, the same
    # rule a tenth consecutive time, and `Plugins > Utilities > Benchmark` is the **widest**
    # arrival this list has taken: four of its five cell terms are unanswerable here --
    # `rtn`, `rthead` and `rt` are the system `ResultsTable` after a 5000x5000 drive and
    # `clip` is that image's clipboard digest -- where every arrival above it brought one
    # term or two. The fifth, `wins=Benchmark Results`, is asserted by
    # `tests/test_utilities_rows.py`.
    #
    # **And the span gets a fifth point that is new in kind.** The four above run from
    # *checked and answerable* to *ungradable by this repository's own rules*, and all four
    # are about what a **reference** may record. This one is about what a **test budget**
    # can drive: `Benchmark.java:42` alone is ~105 s on this box and the 62 operations after
    # it are three particle analyses, twelve blurs at sigma 40, eighteen rotations and
    # fourteen scalings over 25,000,000 pixels. Nothing forbids the measurement and nothing
    # about it is undecided; it is simply too expensive -- and the membership test cannot
    # tell that from the other four either.
    # **126 -> 128 with Batch 5**, two more built rows whose cells hold keys outside `PRODUCED`.
    # **128 -> 135 with Batch 6**, seven more newly built rows whose cells hold keys outside `PRODUCED`.
    # **135 -> 136 with Batch 11 (`B11-3`)**, `Arrow Tool...` joined (`prefs`, `tool`).
    # **136 -> 138 with Batches 22–23**, `Install... ` (`B22-1`) and `Labels...` (`B23-1`) joined.
    # **138 -> 139 with PR #660 (#652)**, `Threads` joined (`wins=Results|Threads` only).
    assert len(unanswerable) == 139, "built rows with an unanswerable key in their cell"
    assert sorted(blind) == [
                             # **`AVI...` arrives with
                             # [#637](https://github.com/aseeber/PyFiji/issues/637)** and
                             # sorts to the **head**, the second arrival in this list's
                             # history to land anywhere but the middle after #515's. Its
                             # committed cell is `wins=Results>Results|Log` and a `log=`
                             # holding ij1's own error text, and neither key is in
                             # `PRODUCED` -- so the row is built, the cell is two keys, and
                             # the serialiser can answer none of it. The `log` value is the
                             # harder half and it is harder than *unproduced*: two of its
                             # four lines are JVM stack frames of the JDK's native file
                             # open, which no Python transcription can emit. Blind for
                             # `Interactive Interpreter...`' reason with one more thing
                             # behind it.
                             "AVI...",
                             "Add Shortcut by Name... ",
                             "Appearance...",
                             "Arrange Channels...",
                             # Batch 11 (`B11-3`): `Arrow Tool...` carries `prefs` and `tool`.
                             "Arrow Tool...",
                             # #535's two, and **both are blind**: each cell is a window, a
                             # `log=none` and nothing else, so there is no second key for the
                             # serialiser to answer. They sort either side of `Clear Results`
                             # and are written in sorted position rather than appended, which
                             # is this list's convention and the reason it reads as a set.
                             "Channels Tool...",
                             "Clear Results",
                             # #412's nine, and **all nine of them are blind** -- see the
                             # docstring's fourteenth reading. The largest single arrival this
                             # list has had, and the first ticket every one of whose rows
                             # lands on it.
                             "Close-",
                             # **#499's one**, and it is the fifty-sixth. `Color Picker...`
                             # carries `wins=` and `dlg=` and nothing else, so it is blind for
                             # the reason #483's and #493's rows were -- and for a second
                             # reason neither of theirs had, which the paragraph above the
                             # count states: `dlg=` is the dismisser's own sighting and not a
                             # fact about the application at all.
                             "Color Picker...",
                             "Color Threshold...",
                             # **#535's second**, and it sorts three entries away from its
                             # twin because this list is keyed on the label and the two labels
                             # share nothing. `Commands...`' cell is `wins=` alone — no `dlg=`,
                             # because a `java.awt.Frame` is not what the dismisser sights —
                             # so it is blind on strictly less than `Color Picker...` above it.
                             "Commands...",
                             # **#507's one, and it is the fifty-seventh.** `Compiler...`
                             # carries `prefs=` and nothing else, and `prefs` is outside
                             # `PRODUCED`, so the row is blind on the whole of its cell the
                             # day it joins the built population. The arrival is this list's
                             # first from a row that was **re-measured rather than
                             # transcribed**: nothing about the cell changed and nothing was
                             # built — the row's `MENU_GAPS` entry named a widget
                             # `generic_dialog.layout` refuses, and
                             # `GenericDialog.showDialog` returns above `layout` under macro
                             # options, so the cell had always been taken past it.
                             "Compiler...",
                             "Concatenate...",
                             # **#561's two**, and both are blind: `Convert...`'s cell is
                             # `wins`, `log` and `threw`, and `Measure...`'s is `dlg` and
                             # `threw` with no `log` at all. Neither has an answerable key,
                             # and `threw` is the first key on this list that is
                             # unanswerable by **ruling** rather than by absence — see the
                             # count's own entry above. They sort either side of `Copy to
                             # System` and `Measure` and are written in sorted position
                             # rather than appended, which is this list's convention.
                             "Convert...",
                             "Copy to System",
                             # **#588's one.** `Curve Fitting...`'s cell is `wins` and
                             # nothing else, so it arrives for `Line Width... `'s reason and
                             # not for a new one — and that is the point of recording it:
                             # a `PlugInFrame` row is blind **by construction**, because the
                             # only term a window-opening click moves is the one term
                             # `cs.PRODUCED` rules out for good. Every future member of this
                             # list that comes off the `a non-image top-level window` queue
                             # will arrive the same way.
                             "Curve Fitting...",
                             # **#352's one, and its two siblings are the finding.** That
                             # ticket built three rows and only `Custom Filter...` lands here:
                             # `FD Math...` and `FFT` both produce a window, and every key of
                             # their cells -- 22 of them, `img.px` included -- is in
                             # `cs.PRODUCED`. So a ticket whose rows this instrument can check
                             # **entirely** is the first since this list was written, and it is
                             # the direct inverse of #412's nine, which were all blind.
                             "Custom Filter...",
                             "Dilate",
                             "Distance Map",
                             # **#495's seven, and they are the largest single arrival this
                             # list has had** -- six `Plugins > New ` rows and this one.
                             # Every cell is `wins=` and nothing else, which is the shape the
                             # `Line Width... ` / `List Shortcuts` / `List Commands` note
                             # below calls *"every built path to a window adds one"*: here one
                             # path adds **seven**, because `ij.plugin.frame.Editor` is a
                             # window seven rows of two classes construct.
                             #
                             # `Edit...` is the odd one and is worth its own clause: its cell
                             # is `THREW java.lang.RuntimeException: Macro canceled` with no
                             # state term at all, so it is blind for a reason none of the
                             # other six shares -- the reference cancelled a chooser and never
                             # reached the window. A row whose reference took a different arm
                             # from the one the port runs is a first on this list.
                             "Edit...",
                             "Erode", "Fill Holes",
                             "Find Commands...",
                             "Fit Spline",
                             # **[#537](https://github.com/aseeber/PyFiji/issues/537)'s one of
                             # three**, and it is the only row of that landing that is blind.
                             # `Image ▸ Overlay ▸ From ROI Manager`'s cell is `wins=`, `log=`
                             # and `threw=` — the `("log", "threw", "wins")` shape again —
                             # because **ij1 itself refused the row**: `getInstance2()` was
                             # null under the harness, `OverlayCommands.java:358-361` put up
                             # *"ROI Manager is not open"* and aborted the macro. So this is
                             # the first entry here whose blindness is on a cell that records
                             # a **refusal rather than an effect**, and the row is graded by
                             # reproducing that refusal: `tests/test_roi_manager.py` asserts
                             # both arms, the error one against this cell and the move one
                             # against a manager the test opens itself. Its two siblings are
                             # unanswerable and **not** blind, because `roiman` is in
                             # `PRODUCED` and their cells carry it.
                             "From ROI Manager",
                             "Gel Analyzer Options...",
                             # **[#500](https://github.com/aseeber/PyFiji/issues/500)'s two**, and they sort
                             # apart, which is the only reason they are annotated twice.
                             # `Home` is `File > Show Folder > Home`, and its cell is pure
                             # *contamination*: `sysclip=` on one specimen and
                             # `sysclip=text:...>ERR:IllegalStateException` on the other,
                             # the system clipboard a different row left behind. So the
                             # fifty-seventh entry here is a row whose only recorded key is
                             # one no row of its own class touches -- the strongest form of
                             # this list's own argument that an unanswerable cell is not an
                             # unevidenced row, because here it is not even an *observation*
                             # of the row.
                             #
                             # Its two siblings `temp` and `Image` are **not** here: both
                             # cells are `-` on both specimens, so the three rows one ticket
                             # freed out of one submenu split two ways on this list.
                             "Home",
                             "Image Sequence...",
                             # **[#500](https://github.com/aseeber/PyFiji/issues/500)'s other one**, with the
                             # trailing space -- `File > Save As > Image Sequence... `, not
                             # the `File > Import` row directly above it. Its cell is
                             # `log=`, `prefs=` and `threw=`, and the `prefs=` term is the
                             # thing worth recording: a preference **write** is a key
                             # `PRODUCED` has no channel for, so a row whose whole effect is
                             # one key of `IJ_Prefs.txt` is blind to this instrument even
                             # though every character of that key is a string ij1 composes.
                             # `tests/test_save_as_rows.py` is where the three terms are
                             # compared, by hand, for the reason every entry here is.
                             "Image Sequence... ",
                             # **#337's one, and it is the ticket's whole row.** Its cell is
                             # the `("log", "threw", "wins")` shape a twenty-ninth time and
                             # the reading is in the docstring: what the row's answer turns on
                             # is a suffix the log line does **not** carry, and an absence has
                             # no key here at all.
                             # **#516's four, and they are the only four of its five built rows that reach
                             # this list** -- `Results to Image`'s whole cell is inside `PRODUCED`. The
                             # reasons differ per row and the pin's own entry above has them; what the
                             # four share is that none of their cells is about an *image*, which is the
                             # only half of the serialiser this port has.
                             "Image to Results",
                             # **[#648](https://github.com/aseeber/PyFiji/issues/648)'s one**,
                             # and it sorts between `Image to Results` and `Images to Stack`
                             # because `J` precedes `s`. Its whole cell is one `wins=` term,
                             # which is `Line Width... `'s reason below — and it is the first
                             # entry here that could not be graded whole **even if somebody
                             # tried**: four of this window's eighty lines carry an absolute
                             # user path, so `tools/redaction_sweep.py` forbids committing a
                             # reference for its text to this repository. `Insert...` below
                             # is the entry whose key the port *must not* learn to answer;
                             # this is the entry whose answer the port may not *keep*.
                             "ImageJ Properties",
                             "Images to Stack",
                             "Input/Output...",
                             # **#509's one, and it is the ticket's landing row for this
                             # list.** `Insert...`'s whole cell is `dlg=MessageDialog[Stack
                             # Inserter]`, so it is unanswerable *and* blind: one key, not in
                             # `PRODUCED`, with nothing answerable beside it. It is the first
                             # entry here whose key the port **must not** learn to answer —
                             # `IJ.java:816-817` opens no dialog with no application, so a
                             # `dlg=` term from a headless PyFiji would be a report of a
                             # window ij1 would not have opened either.
                             "Insert...",
                             "Install...",
                             # Batch 22 (`B22-1`): `Plugins > Install... ` joined.
                             "Install... ",
                             # **[#607](https://github.com/aseeber/PyFiji/issues/607)'s one, and the purest instance of
                             # `Line Width... `'s reason this list holds**: the cell
                             # for this row is a single `wins=` term, so there is no
                             # image for the serialiser to be blind about -- the row
                             # is in this list because its cell names no image at all.
                             "Interactive Interpreter...",
                             "Inverse FFT", "JavaScript",
                             # **#494's two, and they are two of six** — the only two of the
                             # six plain-bytes `File ▸ Save As` rows that reach this list.
                             # All six are *unanswerable*, because every one of their cells
                             # carries `files=` and `PRODUCED` has no channel for a
                             # directory listing; only these two are **blind**, because
                             # `saveAsLut` and `saveAsText` are the two of the six with no
                             # `updateImp` call, so their cells are `files=` and nothing
                             # else. The other four carry `titles`, `front`, `img.title`,
                             # `img.chg` and `img.fi` beside it and `observable()` compares
                             # all five.
                             #
                             # So one ticket put six rows on `unanswerable` and two on
                             # `blind`, and **what separates them is a property of ij1's
                             # source rather than of this instrument**: which arms call
                             # `updateImp`. Every earlier entry here is blind because of
                             # what the census cannot see; these two are blind because the
                             # row genuinely moved nothing the census watches, and
                             # `tests/test_plain_writers.py` asserts that partition from the
                             # committed cells directly.
                             "LUT...",
                             "LUT... ",
                             # #406's one -- see the docstring's thirteenth reading.
                             "Line Width... ",
                             "Line to Area",
                             # **#483's one, and it is `Line Width... `'s twin one mechanism
                             # later.** Both cells are `wins=` and nothing else, because both
                             # rows' whole observable is that a window appeared -- and `wins=`
                             # is the key `cs.PRODUCED` refuses, so a mechanism ticket that
                             # frees a *window* row lands here by construction. Two of the
                             # seven window classes under `a non-image top-level window` have
                             # now been built and each has put exactly one row on this list,
                             # which is the narrowest possible confirmation of the sentence
                             # above `unanswerable` and the reason it is worth having.
                             #
                             # **#493's one is the label directly below, and it is the first
                             # pair on this list from one *window* rather than one class.**
                             # `List Commands` is `ij.text.TextWindow` again, reached through
                             # `ResultsTable.show`'s non-Results arm instead of through
                             # `CommandLister.showList` — so the sentence above needs
                             # widening a second time: it is not *every built window class
                             # adds a label*, it is **every built path to a window adds one**,
                             # and one class can be the end of several.
                             # **[#519](https://github.com/aseeber/PyFiji/issues/519)'s one,
                             # and it is the *third* path to `ij.text.TextWindow` on this
                             # list** — `CommandLister.showList` for `List Shortcuts`,
                             # `ResultsTable.show`'s non-Results arm for `List Commands`, and
                             # now `OverlayCommands.listRois`, which ends in that same arm.
                             # So the widened sentence above holds a second time: one class,
                             # three paths, three labels, and the class was built once.
                             "List Commands", "List Elements", "List Shortcuts",
                             # **[#605](https://github.com/aseeber/PyFiji/issues/605)'s
                             # two**, and they are the first pair on this list to arrive
                             # from one class on one commit while being blind for the
                             # *same* reason: each cell is `wins=Results|Log`, a `log=`
                             # line and a `threw=`, so the only keys are the two this
                             # instrument cannot answer and the window list, which it can
                             # — and the window list is identical for both. Note the
                             # trailing space on `Macro... `, which is `IJ_Props.txt`'s
                             # `batch03` and sorts it before `Make Subset...`.
                             "Macro... ",
                             "Make Subset...", "Make Substack...",
                             # **#508's one**, and it is the first row here whose three
                             # unanswerable keys name state the port *has*. Every other blind
                             # row on this list is blind because its cell is about the
                             # instrument, the operating system, or an error — this one is
                             # blind because `command_survey.snapshot` has never produced
                             # `rtn`/`rthead`/`rt` and `cs.precondition` emits `rt=none`, both
                             # of which were written when PyFiji had no `ResultsTable` and
                             # neither of which has been re-read since #96 built one.
                             # `tests/test_analyzer.py` observes all three by hand and matches
                             # the committed cell on both specimens, which is what makes the
                             # row's blindness a statement about the serialiser.
                             "Measure",
                             # #561's second — `Process ▸ Batch ▸ Measure...`, which sorts
                             # immediately after `Analyze ▸ Measure` and is the only row on
                             # this list whose cell carries a `dlg` term and **no** `log`
                             # one. See `Convert...` above.
                             "Measure...",
                             "Median",
                             "Merge Channels...",
                             # **#336's one, and the ticket's *other* row is why it is here
                             # alone.** `Image > Stacks > Tools ` had two invariant rows and
                             # only `Montage to Stack...` is built, because the arm its
                             # reference measured is `IJ.error` and its sibling's is
                             # `IJ.showMessage`. So the fifteenth reading of this list is the
                             # narrowest yet: a cell this instrument cannot check at all is
                             # what a row looks like when ij1's own guard answered it, and
                             # which of two such rows lands here is decided by which notice
                             # call PyFiji can speak rather than by anything in the cell.
                             # **#538's one, and it is the first row on this list whose cell
                             # is unanswerable *and* insufficient.** `Monitor Events...` has
                             # `wins=Results|Log; log=EventListener started \n`, both of
                             # them keys this instrument cannot read — and even read by hand
                             # the cell cannot tell the row from a one-line stub, because
                             # `:19`'s log line is the last statement of `EventListener.run`
                             # and the four registry subscriptions above it have no key in
                             # any cell. Sixteenth reading: a cell this instrument cannot
                             # check at all is sometimes a cell **nobody** can check the row
                             # against, and the answer is a test that asserts the state the
                             # observable does not carry (`tests/test_utilities_rows.py`).
                             "Monitor Events...",
                             # **#657's one, and it sorts next to #538's for the same
                             # reason the two rows sit next to each other in the
                             # menu.** `Monitor Memory...`'s whole cell is
                             # `prefs=(+.memory.loc=1152,318)`, a key `PRODUCED` does
                             # not carry -- so the instrument can read none of it,
                             # and that is the whole of why it is here. **Unlike every
                             # entry above, the cell itself is not weak**: its term is
                             # reproduced by a test and its value is derived from
                             # `gui.center` with no screen at all. The neighbour two
                             # lines up is *unanswerable and insufficient*; this one is
                             # unanswerable and fully sufficient, which is the pair
                             # this list needed to show that its membership says
                             # nothing whatever about evidence.
                             "Monitor Memory...",
                             "Montage to Stack...",
                             # **#518's one**, and it takes this list's commonest shape
                             # (`log`, `threw`, `wins`) from a row whose *mechanism was
                             # refuted* rather than built — the first on this list to arrive
                             # that way. `Montage to Stack...` above is the entry to read it
                             # against: both are ij1 answering with a notice rather than
                             # doing the thing. What is new is the **channel**, and it is
                             # why this row would stay blind under every widening anybody
                             # has proposed for `PRODUCED`: `wins` is a registry the
                             # serialiser could answer and does not, where `threw` is the
                             # harness's record of a JVM-side exception and `log` is ij1's
                             # Log window — PyFiji's `macro.abort` and `IJ.logs` are a
                             # different shape rather than an unimplemented one, which is
                             # why `tests/test_image_math.py` grades the row by re-escaping
                             # `IJ.logs`' last line instead.
                             "NaN Background",
                             "Open",
                             # **#620's one, and it is the only `("dlg",)` cell on this
                             # list** — `Open Next`'s whole effect cell is
                             # `dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]` with every
                             # other term `-`. Blind as well as unanswerable, like the two
                             # `Analyzer` rows above, and sharper than either: there the
                             # unanswerable keys carried evidence for something else, and
                             # here the key is the *whole* measurement and is asserted
                             # class and title in `tests/test_file_rows.py`. So this is the
                             # strongest instance of the docstring's claim that an
                             # unanswerable cell is not an unevidenced row — the cell has
                             # one key, this instrument cannot answer it, and it is checked.
                             "Open Next",
                             # **#649's one, and it is the fourth `("prefs",)` cell here** —
                             # beside `Options...` below it and two others. All four are rows
                             # whose entire observable is a preference, which is the key this
                             # instrument has never carried; what makes this one the sharpest
                             # of the four is that its cell is asserted **whole**, rebuilt
                             # from the values the port leaves in the table rather than
                             # matched term by term. A cell can be outside `PRODUCED` and
                             # still be the most completely graded cell in its class.
                             "Open as Panel",
                             "Options...", "Outline",
                             # **#330's one, and it is the third `("wins",)` cell here** --
                             # see the docstring's eighteenth reading. `Line Width... ` above
                             # is the other `ij.plugin.frame.PlugInFrame` row, so both rows of
                             # that mechanism are on this list and both for the same reason:
                             # what the click does is open a window.
                             "Paste Control...",
                             "Plugin", "Plugin Filter", "Plugin Frame", "Plugin Tool",
                             "Point Tool...", "Proxy Settings...",
                             # **#597's one**, and it is the third row of
                             # `ij.plugin.frame.PlugInFrame` to join this list for the same
                             # reason the two above it did: the whole of its committed cell
                             # is `wins=Results|Recorder`, a window and nothing beside it,
                             # so there is no second key for the serialiser to answer.
                             "Record...",
                             "Redisplay Power Spectrum",
                             # #502's one, and the note is beside the count above.
                             "Reduce Dimensionality...",
                             "Remove NaNs...",
                             # **#482's three of four, and the fourth is the reading.** That
                             # ticket built `ij.io.SaveDialog` and turned four rows green;
                             # three of them land here because their whole observable is a
                             # file on disk and `files=` is one of the thirteen keys
                             # `cs.PRODUCED` refuses. The fourth, `Tiff...`, does **not**:
                             # saving a TIFF renames the window, so its cell carries
                             # `titles`, `front`, `img.title`, `img.chg` and `img.fi` beside
                             # the `files=` — five answerable keys — and
                             # `tests/test_save_dialog.py` compares them whole and derives
                             # the sixth by hand.
                             #
                             # So a writer's row is blind here **unless the write is also
                             # visible in the image**, which is the sharpest statement this
                             # list has of what it is measuring: not whether a row works, but
                             # whether anything it did reaches the serialiser.
                             "Results...",
                             "Results... ",
                             "Save XY Coordinates...",
                             "Selection...",
                             # **#433's one of nine, and the eight that are missing is the
                             # reading.** `ij.plugin.filter.Shadows` discharged nine rows and
                             # only `Shadows Demo` lands here — the eight directional rows'
                             # cells are `img.px` and nothing else, which `cs.PRODUCED`
                             # carries, so this instrument can check them **entirely**. That
                             # makes it the second ticket after #352's to put most of its
                             # rows outside this list, and the first to do it with eight;
                             # #412's nine, a class of the same size one submenu over, were
                             # blind to a row. The split is the tier boundary exactly: eight
                             # specimen-dependent rows moved pixels, and the one invariant
                             # row met a guard and logged a sentence.
                             "Shadows Demo",
                             # Batch 5 (B5-6): `Show Info...` ran; cell carries `wins`/`log` outside PRODUCED.
                             "Show Info...",
                             "Skeletonize", "Split Channels",
                             "Stack From List...",
                             "Stack to RGB",
                             # **#392's one, and it is the first row on this list whose whole
                             # observable is the Results table** -- see the docstring's
                             # seventeenth reading.
                             "Statistics",
                             "Straighten...", "Summarize",
                             # **#547's one**, and it is the blindest cell on this list: a
                             # single `wins=` term and no second key at all, which is
                             # `Channels Tool...`' shape two hundred lines above without even
                             # the `log=none`. See the ledger beside the count for why the
                             # row is nonetheless over-determined by what the cell cannot
                             # carry — a broadcast between two images, where `snapshot`
                             # records one.
                             "Synchronize Windows",
                             # #494's second — see the note at `LUT...` above. The pair is
                             # adjacent in the submenu and not in this sorted list, which is
                             # why the argument lives in one place.
                             "Table... ",
                             # **#528's two, and they sort apart**: `Text File... ` lands
                             # between `Text...` and `Text Image...` on the trailing space,
                             # and `Text...` one line above it. Both are this list's commonest
                             # shapes — `wins` alone, and `log`/`threw`/`wins`.
                             "Text File... ",
                             "Text Image...",
                             "Text Image... ", "Text Window...", "Text...",
                             # PR #660 (#652): `Threads` joined (`wins=Results|Threads`).
                             "Threads",
                             "Ultimate Points",
                             # #605's second, and the other half of `ij.plugin.BatchProcessor`
                             # — see the note beside `Macro... ` sixty rows up. One class,
                             # two labels, two blind cells that differ only in the sentence
                             # inside `log=`, which is the key neither of them can answer.
                             "Virtual Stack...",
                             "Voronoi", "Watershed",
                             "XY Coordinates...", "XY Coordinates... "], (
        # **Forty-eight, and this message said forty-six while the list held forty-seven** --
        # found by [#493](https://github.com/aseeber/PyFiji/issues/493) while adding the
        # forty-eighth. A number in an assertion *message* is the one number in a test nothing
        # can check, which is CLAUDE.md's rule about a sentence never being the thing that
        # produced a figure, arriving inside the ratchets rather than in prose around them.
        # **Fifty-five as of [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the
        # number is retyped here for the fourth time -- which is the point of the paragraph
        # above. Nothing can check it, so it is written beside the list it is a count of and
        # corrected by whoever moves the list.
        # **Fifty-eight as of [#509](https://github.com/aseeber/PyFiji/issues/509)**, retyped a
        # fifth time, and the arrival is `Insert...` — one `dlg=` term with nothing beside it.
        # **Sixty-two as of [#516](https://github.com/aseeber/PyFiji/issues/516)**, retyped a
        # sixth time, and four arrivals at once -- the largest this message has had to
        # absorb. The paragraph above says nothing can check this number and that whoever
        # moves the list corrects it; four at once is the first time that instruction has
        # been worth more than one retyping, because a reader comparing 58 to a list of 62
        # would have had to count to find out which.
        # **Sixty-three as of [#519](https://github.com/aseeber/PyFiji/issues/519)**, retyped
        # a seventh time, and the arrival is `List Elements` -- one `wins` term with nothing
        # beside it, which is this list's commonest shape and its third from one window
        # class.
        # **Sixty-four as of [#518](https://github.com/aseeber/PyFiji/issues/518)**, retyped
        # an eighth time, and the arrival is `NaN Background` -- `log`, `threw` and `wins`,
        # the three-key shape counted below.
        # **Sixty-five as of [#515](https://github.com/aseeber/PyFiji/issues/515)**, retyped a
        # ninth time, and the arrival is `Add Shortcut by Name... ` -- `log`, `threw` and
        # `wins` again, the same three-key shape as the entry above and from the same cause,
        # an `IJ.error` with a title. It sorts to the **head** of this list, which is the
        # first time an arrival has had to be inserted anywhere but the middle and is worth
        # the half-line: a reader diffing this literal for the new name will not find it
        # where every previous one went.
        # **Sixty-seven as of [#528](https://github.com/aseeber/PyFiji/issues/528)**, retyped
        # a tenth time, and **two** arrive on one commit for the second time in this list's
        # history. `Text File... ` is `wins` alone, this list's commonest shape; `Text...` is
        # `log`, `threw` and `wins`, the three-key shape counted below and the same
        # `IJ.error`-with-a-title cause as the two entries above.
        #
        # They do **not** sort adjacently, which is the reading the #515 entry's half-line
        # was reaching for from the other side: `Text...` sorts after `Text Window...` and
        # `Text File... ` before `Text Image...`, because the trailing space is part of the
        # key. A reader diffing this literal for two new names will find them five lines apart
        # on a landing that treated them as one piece of work.
        # **Seventy-four as of [#537](https://github.com/aseeber/PyFiji/issues/537)**, and the
        # number is retyped from `len(blind)` rather than from the last entry plus one,
        # because it had **not** been retyped since #528 and had drifted by six. The arrival
        # is `From ROI Manager`, one of that ticket's three rows and the only blind one of the
        # three. See the §shape note below for what the other two did instead.
        # **Seventy-six as of [#535](https://github.com/aseeber/PyFiji/issues/535)**, retyped
        # from `len(blind)` for the entry above's reason. The two arrivals are
        # `Channels Tool...` and `Commands...`, and they are **both** blind where #537's three
        # rows produced one — a window row whose cell touches no image has nothing for the
        # serialiser to answer, so a landing of pure windows contributes its whole set.
        # **Eighty as of [#561](https://github.com/aseeber/PyFiji/issues/561)**, retyped from
        # `len(blind)` and **drifted by two again**: the literal said seventy-six and the
        # derivation answered seventy-eight before this ticket's two arrivals. That is the
        # third time this number has been found stale by somebody who had to read the list to
        # add to it, after #537's six and #535's. The arrivals are `Convert...` and
        # `Measure...`, both blind, and the drift is #555's `Threshold...` and one other
        # landing that moved the list without retyping the sentence under it.
        # **Eighty-one as of [#588](https://github.com/aseeber/PyFiji/issues/588)**, retyped
        # from `len(blind)` as the two entries above instruct — and **it had not drifted**:
        # the literal said eighty and the derivation answered eighty before this ticket's
        # one arrival, which is the first clean reading after three consecutive stale ones.
        # The arrival is `Curve Fitting...`, blind for `Line Width... `'s reason and not a
        # new one.
        # **Eighty-two as of [#607](https://github.com/aseeber/PyFiji/issues/607)**, retyped
        # from `len(blind)` as the three entries above instruct — and **it had not drifted**
        # for the second consecutive reading, which is the first time this literal has been
        # found clean twice running after being stale three times. The arrival is
        # `Interactive Interpreter...`, blind for the purest version of `Line Width... `'s
        # reason: its committed cell is a single `wins=` term and nothing else, so there is
        # no image for the serialiser to answer about at all.
        # **Eighty-three as of [#637](https://github.com/aseeber/PyFiji/issues/637)**,
        # retyped from `len(blind)` as the four entries above instruct -- and **it had not
        # drifted** for the third consecutive reading. The arrival is `AVI...`, whose cell
        # is `wins` and `log` and nothing else; see the head of the literal above for why
        # its `log` is the hardest value in this list.
        "and eighty-three with nothing answerable beside it")
    # `Swap Quadrants` is the one of #324's three that is unanswerable and **not** blind, and
    # asserting it here rather than in prose is what keeps the split a reading: its cell
    # carries `img.px` beside the three keys this instrument cannot answer.
    assert "Swap Quadrants" in unanswerable and "Swap Quadrants" not in blind
    shapes = {label: tuple(sorted(k for k, _ in cs.cell_keys(ROWS[label]["after_a"])))
              for label in blind}
    # **30 -> 31 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, and the
    # arrival sharpens what the shape *is* rather than only how common it is.
    # `Reduce Dimensionality...` is the first row to take this shape from a guard of ij1's
    # own -- `run:32-34`'s `IJ.error("Reducer", "HyperStack required")` -- rather than from
    # a transcription stopping somewhere. So the shape is not *PyFiji refused*, it is
    # *ij1 declined and said so*, and the two are indistinguishable to this instrument
    # because `log`, `threw` and `wins` are all outside the image either way.
    # **31 -> 32 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, and
    # `NaN Background` arrives by the same route the entry above records — ij1's own guard,
    # `ImageMath.java:182-186`'s *"Thresholded 32-bit float image required"* — but from a row
    # whose mechanism was **refuted** rather than paid. So the shape now has three origins:
    # a transcription stopping, ij1 declining on a row PyFiji built, and ij1 declining on a
    # row PyFiji was wrong to think it could not build. This instrument cannot tell any of
    # the three apart, which is the point of counting them.
    # **32 -> 33 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, and
    # `Add Shortcut by Name... ` arrives by the **first** of the three routes above and not
    # the second: `IJ.error("Command not found:…")` at `Hotkeys.java:57` is ij1 declining,
    # but it declines on an input the *harness* produced — under macro options
    # `getNextString` returns `""`, so the three-probe ladder is being asked for a command
    # with no name. A click supplies one and the row installs. So the shape has a fourth
    # origin, and it is the only one that is an artefact of how the reference was driven
    # rather than a fact about the row: `tests/test_live_menu_bar.py` drives the same method
    # with a `command=` key and watches it install.
    # **33 -> 34 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, and `Text...`
    # arrives by the **second** route — ij1 declining on an input nothing about the harness
    # produced. `TextWriter.saveText:26`'s `IJ.error("Save As Text", …)` fires because the
    # front window is an `ImageWindow` on both of the reference's preconditions, which is a
    # fact about the session and not about the options string. So this shape now has a
    # specimen of each of its four origins, and the pair with `Add Shortcut by Name... ` one
    # entry above is the cleanest contrast it has: two rows, one shape, one driven into its
    # error by the harness and one that would have reached it from any click.
    #
    # Its sibling `Text File... ` is **not** in this count — `('wins',)` alone — so a landing
    # of two rows split across the two commonest shapes on this list.
    # **34 -> 35 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, and
    # `From ROI Manager` arrives by the **second** route, ij1 declining on an input nothing
    # about the harness produced: `getInstance2()` is null because no manager was open in the
    # reference's session, which is a fact about the session exactly as `Text...`'s front
    # window was. What is new is that the port **reproduces this one deliberately** — the arm
    # is transcribed and `tests/test_roi_manager.py` drives it — where the four origins above
    # are all cells a built row happened to land on. A fifth origin, then, and the first where
    # the shape is the *answer the port was built to give*.
    #
    # The message below said *sixty-seven* and the derived `blind` list is **seventy-four**:
    # the hand count was last retyped at #528 and six landings have added to the literal since
    # without touching it. That is exactly the drift the paragraph above predicts — *nothing
    # can check this number and whoever moves the list corrects it* — caught here only because
    # this ticket had to read the list to add to it, which is not a mechanism.
    # **36 -> 38 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and both
    # arrivals are this shape by the **first** route — the harness's own options string
    # driving ij1 into an error arm. `Macro... ` reaches `:84` with an empty input field
    # and `Virtual Stack...` reaches `:102` with an empty text area, and both are empty
    # because the reference accepted a dialog whose fields had nothing to seed them with.
    # So the commonest shape on this list gains two at once for the first time, and the
    # numerator and denominator move together (36/114 -> 38/116) for the first time as
    # well — every earlier landing moved one or the other.
    # **38 -> 40 with Batch 6**, two more `("log", "threw", "wins")` cells arrived (`Fit Spline`, `Line to Area` or newly unmasked rows).
    # **40 -> 41 with Batch 22 (`B22-1`)**, `Install... ` joined with `("log", "threw", "wins")`.
    assert list(shapes.values()).count(("log", "threw", "wins")) == 41, (
        # **The denominator is seventy-six as of #535 and the numerator did not move**: both of
        # that ticket's arrivals are `("wins",)` or `("dlg", "wins")`, neither of which is this
        # shape. So the ratio falls 35/74 to 35/76 on a landing that added two rows to the
        # list, and the *assertion* could not have told — which is the drift the paragraph
        # above predicts, caught a second time and for the second time only because somebody
        # had to read the list to add to it.
        #
        # **35/76 -> 36/79 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, which
        # is the first landing to move the **numerator** since this count was written, and the
        # first where the two arrivals split: `Convert...` is `("log", "threw", "wins")` and
        # `Measure...` is `("dlg", "threw")` — a shape nothing else on this list has, because
        # it is the only blind row whose cell holds a window and **no** log line. (Eighty and
        # not seventy-eight: the denominator was two stale when this ticket read it, which the
        # `blind` assertion's own entry records and which this paragraph keeps catching and
        # still has no mechanism for.)
        "thirty-six of the eighty are one shape — a window, a log line and a throw")
    # #412's eight operational rows are eight of that twenty-six, which is the whole of the
    # jump from eighteen: a class whose measured evidence is a refusal produces exactly this
    # shape, and this is the third ticket in a row to add to it. The ninth is `Options...`,
    # whose cell is a **preference alone** — the second such on this list, and the pair is
    # what makes that shape a shape rather than an accident.
    #
    # **2 -> 3 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the third is
    # `Compiler...` at `prefs=(+.javac.target=8)`. Worth the line because of *how* it arrived:
    # the two above landed when somebody transcribed an arm, and this one landed when somebody
    # drove a row that had been running all along behind a `MENU_GAPS` entry naming a widget
    # its cell never reached. A shape that was a shape because two rows shared it is now one a
    # re-measurement can produce too, which is the strongest form this list has of *the cell
    # decides and the transcription does not*.
    #
    # **3 -> 4 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, and the fourth is
    # `Open as Panel` at `prefs=(+.Control_Panel.Help.Examples=…,~.Control_Panel.@Main=…)`.
    # It arrived a **third** way — not by an arm being transcribed and not by a re-measured
    # row turning out to have been running, but by a *ruling* changing: the row's three
    # statements were all buildable and ADR 0011 forbade the file the third one's effect
    # lands in. So this shape now has three independent production routes and the one thing
    # they share is the cell. It is also the only member whose cell carries **two** keys of
    # the same kind and a `~` alongside a `+`, which is the one preference cell in the
    # reference that records a value *moving* rather than appearing.
    #
    # **4 -> 5 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, and the
    # fifth is `Monitor Memory...` at `prefs=(+.memory.loc=1152,318)` -- the third
    # route again, a *ruling* changing, back to back with the fourth and under two
    # clauses of the same issue. Two consecutive arrivals by a route that had one
    # instance is what turns it from an anecdote into a route.
    #
    # **And it is the first member whose cell's VALUE this repository can derive.**
    # `1152,318` is `gui.center` over AWT's packed frame on ADR 0001's desktop, so
    # the one number in it falls out of a function built at #36. Every member above
    # carries a value only a drive could have produced; this one carries a value a
    # reader can check with arithmetic, and it is in the same shape class as all of
    # them -- which is this list's own claim (*the cell decides and the transcription
    # does not*) extended one step: the cell decides, and what produced the cell's
    # contents does not either.
    # **5 -> 9 with Batch 6 (`B6-7`, `B6-8`)**: `Appearance...`, `Input/Output...`, `Point Tool...`, `Proxy Settings...` carry `("prefs",)`.
    assert list(shapes.values()).count(("prefs",)) == 9
    assert shapes["Compiler..."] == ("prefs",), "#507's, and the third of the three"
    assert shapes["Options..."] == ("prefs",), "a preference alone, as two other rows are"
    # #320's, and the shortest cell this list has ever held: a throw and nothing else, where
    # `Find Commands...` below held the previous record with a window alone. Its reason is the
    # sweep's **dismisser** rather than its suppression — see the docstring's twelfth reading.
    assert shapes["Install..."] == ("threw",), "and this one is a throw alone"
    # #406's, and it is the **second** row on this list whose whole cell is a window: the
    # record `Find Commands...` set alone is now shared, and the two got there by opposite
    # routes. That row is `ij.plugin.CommandFinder`, whose window `ui/` had drawn since #15 and
    # whose row was registered in #321 because nothing was missing; this one is
    # `ij.plugin.frame.LineWidthAdjuster`, whose window did not exist at all until #406 built
    # the superclass it stops at. Same cell, same blindness, and the reason the instrument
    # cannot answer either is the same in both: `wins` is a title list and `PRODUCED` has no
    # window in it.
    assert shapes["Line Width... "] == ("wins",), "a window alone, as `Find Commands...` is"
    # **#330's, and the third `("wins",)` cell turns the pair into a *class*.** The two above
    # got here by opposite routes and that made them a coincidence worth stating; this one is
    # `ij.plugin.frame.PasteController`, the second row to run on the frame `Line Width... `
    # runs on, so the shape is now predictable from the mechanism rather than from either
    # class. Every built `PlugInFrame` row will land here, because what the click does is open
    # a window and `PRODUCED` has no window in it — see the docstring's eighteenth reading.
    assert shapes["Paste Control..."] == ("wins",), "and the third, from the same mechanism"
    # **#483's, and it is the first from a *different* mechanism.** The three above are one
    # window class between them — `ij.plugin.frame.PlugInFrame`, directly or through the
    # `CommandFinder` whose frame `ui/` had already drawn. This one is `ij.text.TextWindow`,
    # the second of the seven classes under `a non-image top-level window`, and it lands on the
    # same shape by the same route: the click's whole observable is that a window appeared, and
    # `PRODUCED` has no window in it.
    #
    # So the prediction the entry above made from one mechanism — *every built window row will
    # land here* — is confirmed across two, which is the difference between a rule about
    # `PlugInFrame` and a rule about **windows**. Five window classes remain; each will add a
    # label to this list on the day it lands.
    #
    # **[#493](https://github.com/aseeber/PyFiji/issues/493) added a fifth and it is the same
    # class again**, which is the correction the prediction needed: `List Commands` reaches
    # `ij.text.TextWindow` through `ResultsTable.show` where `List Shortcuts` reaches it
    # through `CommandLister.showList`. So *five window classes remain; each will add a label*
    # is an undercount in a direction nobody had considered — a class already built can add
    # more labels whenever a **new path to it** lands, and this list counts paths.
    assert shapes["List Shortcuts"] == ("wins",), "and the first from a second window class"
    assert shapes["List Commands"] == ("wins",), "and the first from a second path to one"
    #
    # **Five become eleven with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the
    # six arrivals are one path: `ij.plugin.frame.Editor`, the third of the seven classes,
    # reached from `NewPlugin.createMacro` by six rows. So the corrected prediction -- *this
    # list counts paths, and a class already built can add more labels whenever a new path to
    # it lands* -- meets its opposite case: **one path can add six labels**, because a path is
    # a call site and a call site can have many rows above it. Neither the original rule (one
    # class, one label) nor #493's correction (one path, one label) survives; what does is the
    # shape, which is that a window row's whole observable is `wins=` and `PRODUCED` has no
    # window in it.
    #
    # `Edit...` is **not** here and it is the seventh row this ticket freed: its cell is a
    # `THREW`, so its shape is not `("wins",)`. A row can be blind for two different reasons
    # and only one of them is a window.
    #
    # **[#535](https://github.com/aseeber/PyFiji/issues/535) adds exactly one**, `Commands...`,
    # on a landing that opened **two** windows — and the one it did not add is the reading.
    # `Channels Tool...` is a `ij.plugin.frame.PlugInDialog`, so its cell carries `dlg=` beside
    # `wins=` and its shape is not `("wins",)` at all; `Commands...` is a `PlugInFrame`, which
    # the dismisser does not sight, so `wins=` is its whole cell. **This list is keyed on which
    # AWT superclass the reference could see, not on what the row does** — the two rows here
    # are the same work, one ticket, one afternoon, and they land on opposite sides of it.
    # Read against #495's six-from-one-path above: that entry showed the count was not about
    # classes, and this one shows the *membership* is not about rows.
    assert sorted(label for label, shape in shapes.items() if shape == ("wins",)) == [
        "Commands...",
        # **[#588](https://github.com/aseeber/PyFiji/issues/588)'s one.**
        # `Curve Fitting...` is the third `PlugInFrame` on this list after `Commands...` and
        # `Synchronize Windows`, and the third time the entries around it say the same
        # thing: a `PlugInFrame` is invisible to the dismisser, so `wins=` is the whole cell
        # whatever the window contains. The work here is a `Choice` over twenty-six fit
        # names, three buttons, a text area, a least-squares regression and an eleven-line
        # Log entry, and the shape is `("wins",)` exactly as `Commands...`'s is.
        "Curve Fitting...", "Find Commands...",
        # **[#648](https://github.com/aseeber/PyFiji/issues/648)'s one**, and it is the
        # **first arrival here whose window is an `ij.text.TextWindow` the reference DID
        # sight** -- `wins=Results|Properties` names it, where `Commands...`, `Record...`
        # and `Synchronize Windows` are `PlugInFrame`s the dismisser cannot see. So the
        # entry below's rule (*this list is keyed on which AWT superclass the reference
        # could see*) holds and says something new: a `TextWindow` is sighted and its row
        # still lands here, because `PRODUCED` has no window in it either way. Being
        # invisible to the dismisser was never the cause; it was one of two routes to the
        # same shape, and this is the fifth path to `ij.text.TextWindow` on this list after
        # `CommandLister.showList`, `ResultsTable.show`'s non-Results arm,
        # `OverlayCommands.listRois` and `TextWindow`'s fourth constructor.
        "ImageJ Properties",
        # **[#607](https://github.com/aseeber/PyFiji/issues/607)'s one**, and it is the
        # **seventh path to `ij.plugin.frame.Editor`** on this list — #495 put six here
        # through `NewPlugin.createMacro`, and this one arrives through
        # `SimpleCommands.openInteractiveModeEditor:214-218`, a second call site to the same
        # constructor. So the entry above (*one path can add six labels*) gains its
        # complement: a class already on this list adds a seventh label when a seventh path
        # to it lands, 112 tickets later, with the class unchanged. `PRODUCED` still has no
        # window in it, which is why the shape is `("wins",)` for a row whose whole
        # behaviour afterwards is an interpreter.
        "Interactive Interpreter...",
        "JavaScript", "Line Width... ",
        "List Commands",
        # **[#519](https://github.com/aseeber/PyFiji/issues/519)'s one**, and it is the
        # *third* path to `ij.text.TextWindow` on this list, after `CommandLister.showList`
        # and `ResultsTable.show`'s non-Results arm reached from `openTable`:
        # `OverlayCommands.listRois` ends in the same arm with a title of its own. One class,
        # three paths, three labels, and the class was built once — which is #493's
        # correction (*one path, one label*) holding for a fourth time and #495's (*one path,
        # six labels*) still being the only counterexample to the count rather than to the
        # rule.
        "List Elements", "List Shortcuts",
        "Paste Control...", "Plugin", "Plugin Filter", "Plugin Frame", "Plugin Tool",
        # **[#597](https://github.com/aseeber/PyFiji/issues/597)'s one**, and it is the entry
        # below read a third time, with the work larger again: `Recorder` is a `PlugInFrame`,
        # so the dismisser does not sight it and `wins=` is the whole cell — over a 1,029-line
        # class, a writer wired into `Executer` and every `GenericDialog` in the tree, and a
        # grading pass against 75 committed macro lines. Three arrivals now, at `Commands...`,
        # `Synchronize Windows` and here, and the depth of the work behind them spans two
        # orders of magnitude while the cell stays one key. The entry below says this list is
        # keyed on which AWT superclass the reference could see and on nothing else; this is
        # the strongest evidence it has.
        "Record...",
        # **Batch 5 (`B5-6`)**: `Show Info...` ran; its cell carries `wins` alone.
        "Show Info...",
        # **[#547](https://github.com/aseeber/PyFiji/issues/547)'s one**, and it is the entry
        # above read a second time: `Synchronize Windows` is a `PlugInFrame`, so the dismisser
        # does not sight it, so `wins=` is the whole cell. What makes it worth a line beside
        # `Commands...` is that the **work** is the opposite size — a list, eight widgets, two
        # registry subscriptions and a broadcast between two images — and the shape is
        # identical. So this list is keyed on which AWT superclass the reference could see and
        # on nothing else, which the entry above measured across one ticket and this one
        # measures across two of wildly different depth.
        "Synchronize Windows",
        # **#516's one**, and it is the first arrival on this list whose window is a *table*
        # rather than a frame: `openTable`'s `rt.show(name)` takes `ResultsTable.show`'s
        # non-Results arm, which builds a `TextWindow` of its own, so the row's whole
        # observable is `wins=Results|o.tif`. The shape is the same and the path is new --
        # #493's correction (*one path, one label*) holding for a path nobody had counted.
        "Table... ",
        # **#528's one**, and it is the **fourth** path to `ij.text.TextWindow` on this list
        # — `TextWindow`'s own *fourth constructor*, reached from `TextFileReader.run:15`.
        # The three above it are `CommandLister.showList`, `ResultsTable.show`'s non-Results
        # arm and `OverlayCommands.listRois`; all three go through `create`, and this one does
        # not. So #493's correction (*one path, one label*) holds a fifth time, and for the
        # first time the path is a constructor of the class rather than a caller of one.
        #
        # Its sibling `Text...` is **not** here: its cell is `log`, `threw` and `wins`, which
        # is the `Edit...` reading two paragraphs up a second time — a row can be blind for two
        # reasons and only one of them is a window.
        "Text File... ",
        "Text Window...",
        # PR #660 (#652): `Threads` (`wins=Results|Threads`, four-arg String TextWindow).
        "Threads"]
    # #331's two `TextReader` rows join `LUT... ` in the same shape **without** the throw,
    # and the distinction is which `IJ.error` a row reaches: `Stack From List...`'s aborts the
    # macro and `Text Reader`'s does not, on cells recorded in the same sweep.
    # **Three -> four with [#538](https://github.com/aseeber/PyFiji/issues/538)**, and the
    # fourth is `Monitor Events...` — the same `log`-and-`wins`-without-a-throw shape as
    # `LUT... ` and the two `TextReader` rows, reached a fourth way. The three above it log
    # because a *window* they opened wrote a line; this one logs because the row's whole
    # product is the line, and the window in `wins=` is the Log window that line created. So
    # the shape is the same and the causality is inverted, which is as far as a key tuple can
    # see and exactly as far as this ledger claims to.
    # **Four -> five with [#637](https://github.com/aseeber/PyFiji/issues/637)**, and the
    # fifth is `AVI...` -- the same `log`-and-`wins`-without-a-throw shape, reached a fifth
    # way and the first that is an **error**. The four above log because a window wrote a
    # line or because the line is the row's whole product; this one logs because
    # `AVI_Reader.run:309` calls `error(exceptionMessage(e))` and `IJ.error` with a title
    # writes to the Log rather than throwing, on a path the dismisser supplied and
    # `new RandomAccessFile` could not open. So a *failure* and a *product* land in the same
    # tuple, which is further than the two readings above and still exactly as far as a key
    # tuple can see.
    assert list(shapes.values()).count(("log", "wins")) == 5, (
        "and five are a window and a log line with no throw")
    assert shapes["Text Image... "] == shapes["XY Coordinates... "] == ("log", "wins")
    assert shapes["Gel Analyzer Options..."] == ("prefs",), "and this one is not that shape"
    # #321's, and the shortest cell on the list: a window and nothing else, where the ten
    # above carry a log line and a throw with theirs.
    assert shapes["Find Commands..."] == ("wins",), "and this one is a window alone"
    # **Two to three with [#392](https://github.com/aseeber/PyFiji/issues/392)**, and the third
    # is the first of them that *writes* the table rather than clearing or summarising it:
    # #327's pair are `Clear Results` and `Summarize`, whose cells are this shape because the
    # table they leave behind is the whole effect. `Statistics` adds a row to it. So the shape
    # is not "a row that manages the results table" — it is **any** row whose only observable
    # is that table, and this instrument reads all three the same way, which is not at all.
    # **Three to four with [#508](https://github.com/aseeber/PyFiji/issues/508)**, and the
    # fourth is `Analyze ▸ Measure` — the row the other three were named around. #327's pair
    # clear and summarise the table, #392's `Statistics` adds a row to it, and this one is
    # what all four exist for: the command the table is *called* the Results of. So the shape
    # finally has its canonical member, and the sentence above holds unchanged — it is any row
    # whose only observable is that table, and this instrument reads all four the same way,
    # which is not at all.
    # **Four to six with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and the two
    # that arrive are the first members of this shape that **read a file into** the table
    # rather than writing, clearing or summarising one already there: `Results... ` is
    # `Opener.openResultsTable("")` and `Image to Results` is `createTableFromImage`. The
    # sentence this shape has carried through three movements -- *it is any row whose only
    # observable is that table* -- holds a fourth time and is now paid for from both
    # directions, which is as much as a shape of this kind can be asked to prove.
    #
    # The sixth member is the one worth naming beside them. `Table... ` is the same ticket's
    # row, reads the same file through the same two statics, and is **not** here: its
    # `show(name)` takes `ResultsTable.show`'s other arm, so its observable is `wins` and it
    # is on the `("wins",)` list above instead. Two rows, one class, one call, two shapes --
    # and what separates them is a string, which is why `openResultsTable` and `openTable`
    # are two statics in ij1 and not one with an argument.
    assert list(shapes.values()).count(("rt", "rthead", "rtn")) == 6, (
        "and six are the system results table read three ways")


@pytest.mark.parametrize("which", ["a", "b"])
def test_gel_analyzer_options_writes_the_three_keys_the_reference_recorded(which, staged):
    """The cell, key for key and value for value, on both specimens.

    `+.gel.hscale=1.0,+.gel.options=0,+.gel.vscale=1.0` — three keys **added** (the `+`), and
    the `0` is the arm `docs/wayfinder/macro-fork.tsv:365` calls *"checkbox=all unticked"*.
    """
    cell = ROWS["Gel Analyzer Options..."][f"after_{which}"]
    macro.set_options(REFERENCE_ARM)
    executer.run("Gel Analyzer Options...")
    written = {".gel.options": prefs.get(prefs.GEL_OPTIONS),
               ".gel.vscale": prefs.get(prefs.GEL_VSCALE),
               ".gel.hscale": prefs.get(prefs.GEL_HSCALE)}
    recorded = dict(re.findall(r"\+(\.gel\.\w+)=([\d.]+)", cell))
    assert set(recorded) == set(written), "the cell names exactly these three keys"
    for key, value in recorded.items():
        assert written[key] == float(value), key


def test_the_measured_arm_and_the_default_arm_differ_by_ten(staged):
    """#144's fork as an integer, and `macro-fork.tsv:365` is what says both arms exist.

    Under macro options every `getNextBoolean` reads a bare key's **presence** and finds none,
    so all three flags clear and `options` is 0. A real click gets `Macro.getOptions()==null`,
    the dialog shows its own defaults — `PERCENT+INVERT` — and the same three lines write 10.
    Ten apart, from one row, and only one of the two is in `command-effects.tsv`.
    """
    fork = [line.split("\t") for line
            in (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
                / "macro-fork.tsv").read_text(encoding="utf-8").splitlines()]
    header, rows = fork[0], fork[1:]
    row = next(r for r in rows if r[0] == "Gel Analyzer Options...")
    assert row[header.index("reference_arm")] == "checkbox=all unticked"
    assert row[header.index("click_arm")] == "checkbox=the shipped defaults"

    macro.set_options(REFERENCE_ARM)
    executer.run("Gel Analyzer Options...")
    assert gel_analyzer.options == 0, "the arm the reference measured"

    prefs.reset()
    gel_analyzer.reset_statics()
    gel_analyzer._load_statics()
    macro.set_options(None)
    executer.run("Gel Analyzer Options...")
    assert gel_analyzer.options == gel_analyzer.PERCENT | gel_analyzer.INVERT == 10


def test_the_three_flags_are_a_packed_word_and_outline_has_no_writer(staged):
    """`OUTLINE` is the one bit `showDialog` can neither set nor clear.

    There is no fourth checkbox, so `outline_lanes` is decided entirely by the file and
    survives every click. Asserted because a reader counting four constants against three
    checkboxes would reasonably assume the dialog owns all four.
    """
    assert len(re.findall(r"options \|= ", JAVA)) == 3, "OD, PERCENT and INVERT — not OUTLINE"
    prefs.set(prefs.GEL_OPTIONS, float(gel_analyzer.OUTLINE))
    gel_analyzer.reset_statics()
    gel_analyzer._load_statics()
    assert gel_analyzer.outline_lanes is True
    macro.set_options(REFERENCE_ARM)
    executer.run("Gel Analyzer Options...")
    assert gel_analyzer.outline_lanes is True, "the dialog cannot clear it"
    assert gel_analyzer.options == 0, "and it is not carried into the written word either"


def test_a_typed_zero_is_clamped_before_the_write_and_again_in_plot_lanes():
    """Two guards on one value, `:163-164` and `:319-320`, and only the first is reachable.

    Kept because a port that folded them together could not say the second was redundant —
    `simple_commands.show_directory`'s rule for ij1's duplicated guards.
    """
    assert JAVA.count("if (verticalScaleFactor==0.0) verticalScaleFactor=1.0;") == 2
    assert JAVA.count("if (horizontalScaleFactor==0.0) horizontalScaleFactor=1.0;") == 2


def test_the_three_keys_are_read_once_per_process_and_never_again():
    """`CLASS_LOAD`, and it is the difference from `.zproject.method`.

    `GelAnalyzer.java:30-36` are static field initialisers, so a second
    `Gel Analyzer Options...` in one session opens on the **first one's answer**. A key whose
    timing said `CALL_SITE` here would promise the file was re-read, which is the claim
    `ZProjector` can make and this class cannot.
    """
    for key in (prefs.GEL_OPTIONS, prefs.GEL_VSCALE, prefs.GEL_HSCALE):
        assert key.timing == prefs.CLASS_LOAD, key.name
        assert key.dotted, f"{key.name} is reached through Prefs.get(key,double)"
        assert key.parse is prefs.parse_double
        assert key.persisted, "ij1 writes all three on quit; ADR 0011 is why PyFiji does not"
    assert prefs.GEL_OPTIONS.default == 10.0, "PERCENT+INVERT, GelAnalyzer.java:30"


# ---------------------------------------------------------------------------
# 4. Select First Lane, the one row with an observable PyFiji can produce
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_select_first_lane_reproduces_both_of_fijis_cells(staged):
    """Every key the reference recorded, in its own order, as one string.

    One key on each specimen and it is `img.ovl`, so this row's whole observable is the
    overlay — and the two cells are **identical**, which is what makes the row invariant on a
    64x64 8-bit stack and a 96x64 16-bit one alike: the lane box is the selection's bounds and
    nothing about the pixels reaches it.
    """
    which, _ = staged
    cell = ROWS["Select First Lane"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["img.ovl"], "the whole of this row's observable"
    assert set(keys) <= set(cs.PRODUCED)
    executer.run("Select First Lane")
    assert cs.observable(keys) == cell


def test_the_overlay_is_replaced_and_not_appended_to(staged):
    """`:218`'s `overlay = null`, four lines before `updateRoiList` installs a new list.

    The precondition arrives with a one-ROI overlay at `4,4,8,8`; the cell shows one ROI
    afterwards, not two. A transcription that dropped `:218` would still produce a plausible
    overlay and would fail here — which is why the count is asserted as well as the bounds.
    """
    from pyfiji.ij1.window_manager import WindowManager
    imp = WindowManager.current_image
    assert len(imp.overlay) == 1 and imp.overlay[0].bounds_rect() == (4, 4, 8, 8)
    executer.run("Select First Lane")
    assert len(imp.overlay) == 1, ":218 cleared the list before :252 built a new one"
    assert imp.overlay[0].bounds_rect() == (32, 32, 16, 16)
    assert imp.overlay is gel_analyzer.overlay, "the static and the image share one list"


def test_the_aspect_test_is_java_integer_division(staged):
    """`rect.width/rect.height>=2` (`:172`), not `2.0`, so the boundary is exact.

    A 32x16 selection is horizontal and a 31x16 one is vertical, and there is nothing between
    them. Written as a test because the difference decides whether a click opens a dialog PyFiji
    cannot draw, so getting it wrong turns a working row into a refusing one for every
    selection between 2:1 and 3:1.
    """
    from pyfiji.ij1.window_manager import WindowManager
    imp = WindowManager.current_image

    imp.roi = roi_module.Roi(0, 0, 31, 16)
    executer.run("Select First Lane")
    assert gel_analyzer.is_vertical is True, "31//16 == 1"

    imp.roi = roi_module.Roi(0, 0, 32, 16)
    # A measurer, because [#578](https://github.com/aseeber/PyFiji/issues/578) built
    # `ij.gui.MultiLineLabel` and the wall moved below the measurer gate — see the test
    # below for the whole reading. What this one needs is only that the confirmation is
    # *reached*, which the refusal's identity is evidence of either way.
    previous = generic_dialog.measurer
    generic_dialog.measurer = lambda: (lambda text, font=None: 7 * len(text))
    try:
        with pytest.raises(NotTranscribed) as raised:
            executer.run("Select First Lane")
    finally:
        generic_dialog.measurer = previous
    assert "column-growth" in str(raised.value), "32//16 == 2, so the confirmation is reached"


def test_the_horizontal_arm_refuses_one_statement_later_than_it_used_to(staged):
    """~~*"`gd.setOKLabel("Yes")` (`:182`) is the one thing in this arm PyFiji cannot
    draw"*~~ — **[#561](https://github.com/aseeber/PyFiji/issues/561) built the setter and
    the arm still cannot be drawn, for a reason that was always underneath it.**

    That ticket needed `setOKLabel` for `Process ▸ Batch ▸ Convert...`'s *Convert* button, so
    `gel_analyzer.NOT_TRANSCRIBED["ok-label"]` became a false red and the five statements of
    `:180-185` are transcribed. ~~What stops the arm now is `:183`'s `showDialog`: the
    message at `:181` has newlines, which makes it an `ij.gui.MultiLineLabel`, and no
    measured reference dialog has one.~~

    **A third wall, and the same arm**
    ([#578](https://github.com/aseeber/PyFiji/issues/578)). `MultiLineLabel` is built, so
    the message is sized and the dialog reaches `GridBagLayout`'s **column-growth pass** —
    which was named in the same breath as the first wall at #167 and has never been
    reached until now, because the label refused above the measurer gate and hid it.

    So this arm has stopped at three different statements in three tickets without a
    single one of them being about `GelAnalyzer`, and the entry worth keeping is what the
    sequence shows about pricing: each wall was *visible* only once the one above it came
    down. The first two were named together; the third was named with the second.

    **The sentence this class owned is gone and nothing replaced it**, which is
    `ij1/calibrator.py`'s arrangement: the widget raises, so there is no second spelling to
    drift. The row stays in `BUILT_LABELS` because the click the reference measured still
    runs, which is `simple_commands.SimpleCommands.reset_clipboard`'s shape and did not move.

    **And a refusal moving one statement earlier is not the same as one being paid.** Before
    #561 the wall was at `:182` and the dialog was *"not the gap — `add_message` exists and
    the text is transcribed"*. That clause is still true of `add_message`, and false of
    `showDialog`: building the dialog is fine and laying it out is not.
    """
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.current_image.roi = roi_module.Roi(0, 0, 64, 8)
    # A measurer, because the wall moved **below** the measurer gate and a toolkit-free
    # test now has to get past it to see the real one. Crude on purpose and the assertion
    # says why: the dialog holds nothing but the message, so both its columns are 0 px and
    # the refusal reads *where they give 0px* whatever the message measures — the second
    # case below drives a measurer that returns 0 for everything and still refuses.
    previous = generic_dialog.measurer
    generic_dialog.measurer = lambda: (lambda text, font=None: 7 * len(text))
    try:
        with pytest.raises(NotTranscribed) as raised:
            executer.run("Select First Lane")
    finally:
        generic_dialog.measurer = previous
    message = str(raised.value)
    assert "column-growth" in message
    assert "where they give 0px" in message
    assert "MultiLineLabel" not in message, "built at #578"
    assert "setOKLabel" not in message, "built at #561"
    assert "ok-label" not in gel_analyzer.NOT_TRANSCRIBED
    assert "Select First Lane" in gel_analyzer.BUILT_LABELS

    # The text itself, rebuilt from ij1's six concatenated literals rather than compared
    # against a retyped copy — so the `"\n \n"` paragraph break `simple_commands`'
    # `ABOUT_PLUGINS_MESSAGE` warns about is asserted rather than eyeballed.
    literals = re.findall(r'"([^"]*)"', JAVA.split("String msg = ")[1].split(";")[0])
    assert len(literals) == 6, "GelAnalyzer.java:174-179"
    java = "".join(part.encode().decode("unicode_escape") for part in literals)
    assert java == gel_analyzer.HORIZONTAL_LANES_MESSAGE


def test_the_confirmation_is_a_one_shot_that_cancelling_does_not_spend():
    """`showLaneDialog = false` at `:185` sits **after** the cancel return at `:184`.

    So a cancelled confirmation asks again and an accepted one never does. Asserted off the
    source because the accepting arm is behind `setOKLabel` and cannot be driven here — which
    is the honest reason this is a source test rather than a behaviour one.
    """
    arm = JAVA.split("if (showLaneDialog) {")[1].split("isVertical = false;")[0]
    assert arm.index("if (gd.wasCanceled()) return;") < arm.index("showLaneDialog = false;")


# ---------------------------------------------------------------------------
# 5. Reset, and the guard that is not about the overlay
# ---------------------------------------------------------------------------

def test_reset_clears_the_lane_state_a_first_lane_put_there(staged):
    """The row's whole job, and its cell is empty because a fresh session has nothing to clear.

    Driven from a state `Select First Lane` built, which is the only state in which this row
    does anything — so the empty cell is asserted as *"nothing was there"* rather than as
    *"nothing happens"*.
    """
    executer.run("Select First Lane")
    assert (gel_analyzer.n_lanes, gel_analyzer.gel is not None) == (1, True)
    assert gel_analyzer.overlay is not None and gel_analyzer.save_id != 0

    # `:66`'s branch is taken from here and `command_survey._Window` has no `getCanvas`, so
    # the window is dropped first — see the next test for what that branch does and for why
    # the instrument cannot supply it.
    gel_analyzer.gel.win = None
    executer.run("Reset")
    assert gel_analyzer.n_lanes == 0                                # :59
    assert gel_analyzer.save_n_lanes == 0                           # :60
    assert gel_analyzer.save_id == 0                                # :61
    assert gel_analyzer.ip_lanes is None                            # :64
    assert gel_analyzer.overlay is None                             # :65


def test_reset_clears_the_images_overlay_only_when_it_has_a_canvas():
    """`:68`'s `if (ic!=null)`, and it is **the canvas's guard rather than the overlay's**.

    `ic.setDisplayList(null)` is `imp.setOverlay(null)` (`ImageCanvas.java:1529-1536`), so
    `Reset` does clear the image's overlay — but only for an image that has been shown, because
    `getCanvas()` answers null otherwise. The lane list in the *static* is cleared either way,
    so the two can disagree, and this is where that is written down.

    **Built here rather than staged, and the reason is an instrument gap worth recording.**
    `command_survey._Window` is a frame rectangle with no `getCanvas` at all, so
    `ImagePlus.get_canvas()` raises `AttributeError` on a specimen the reference staged — the
    one branch of this class that a `staged` fixture cannot drive. `Reset`'s own cell was
    measured with `gel` null (ms 0 and 1, nothing observable), so the reference never reached
    `:66` either; nothing is being asserted here that a cell could have covered.
    """
    import numpy as np

    from pyfiji.ij1 import image_canvas, image_plus, image_window
    from pyfiji.ij1.window_manager import WindowManager

    for shown, expected in ((False, 1), (True, None)):
        imp = image_plus.ImagePlus.from_array(
            "gel.tif", np.zeros((8, 8), np.uint8))
        imp.set_overlay([roi_module.Roi(1, 1, 2, 2)])
        if shown:
            imp.win = image_window.ImageWindow(imp)
            imp.win.canvas = image_canvas.ImageCanvas(imp, imp.win)
        gel_analyzer.gel = imp
        gel_analyzer.overlay = list(imp.overlay)
        WindowManager.set_temp_current_image(imp)          # :52's gate

        gel_analyzer.GelAnalyzer().run("reset")

        assert gel_analyzer.overlay is None, "the static is cleared either way"
        if expected is None:
            assert imp.overlay is None, ":68 fired, and setDisplayList(null) is setOverlay"
        else:
            assert len(imp.overlay) == expected, "no canvas, so :68 never ran"


def test_setdisplaylist_of_null_is_setoverlay_of_null():
    """The premise the arm above rests on, read off `ImageCanvas.java` rather than assumed.

    Three overloads carry the name and only the `Vector` one takes null; a port that reached
    for a different one would be clearing something else.
    """
    canvas = (IJ1 / "gui" / "ImageCanvas.java").read_text(encoding="utf-8")
    overloads = re.findall(r"public void setDisplayList\((\w+)", canvas)
    assert overloads == ["Vector", "Shape", "Roi"], "three overloads carry the name"
    arm = canvas.split("public void setDisplayList(Vector list) {")[1][:200]
    assert "} else\n\t\t\timp.setOverlay(null);" in arm, "and only this one takes null"


# ---------------------------------------------------------------------------
# 6. The dispatch, the two arguments no row carries, and the two dead fields
# ---------------------------------------------------------------------------

def test_the_dispatch_answers_every_argument_ij1s_own_chain_does():
    """Both chains read out of their own sources, so neither is retyped into this test.

    Nine arguments, and two of them — `percent` and `draw` — reach no menu row on any install:
    the `simple_commands.install`/`missing` shape, and here for the same reason, that a macro
    can still pass them.
    """
    ij1_args = set(re.findall(r'arg\.equals\("([\w-]+)"\)', RUN_BODY))
    port_args = set(re.findall(r'arg == "([\w-]+)"', PORT))
    assert ij1_args == port_args
    assert len(ij1_args) == 9
    assert ij1_args - set(gel_analyzer.MENU_ROWS.values()) - {a for _, a in GAPS} == {
        "percent", "draw"}


@pytest.mark.parametrize("arg,mechanism", [("draw", "ImageProcessor drawing context")])
def test_an_argument_no_row_carries_still_refuses_by_name(arg, mechanism, staged):
    """`draw`'s guard is unconditional (`:103`), so a macro reaches it and gets a sentence.

    `percent`'s is not — `:74` requires a `PlotsCanvas` — so that argument falls through
    exactly as it would in a Fiji with no plot window in front, which is asserted separately
    below rather than pretended into a refusal here.
    """
    with pytest.raises(NotTranscribed) as raised:
        gel_analyzer.GelAnalyzer().run(arg)
    assert mechanism in str(raised.value)


def test_percent_falls_through_because_the_canvas_it_guards_on_cannot_exist(staged, capsys):
    """`plots_canvas` is written by `plotLanes` alone, so `:74` never claims the argument.

    The fall-through is ij1's own behaviour with no plot window, so what a macro gets is the
    *next* guard's answer and not this arm's — and asserting that keeps
    `NOT_TRANSCRIBED["percent"]` honest about being unreachable today rather than silently
    inert.
    """
    assert gel_analyzer.plots_canvas is None
    assert len(re.findall(r"plotsCanvas\s*=", JAVA)) == 2, ":26's declaration and :393"
    gel_analyzer.GelAnalyzer().run("percent")
    assert capsys.readouterr().out == gel_analyzer.FIRST_LANE_NOTICE + "\n", (
        "the :124-127 guard, not the :74 arm")


def test_two_fields_are_written_and_never_read_in_ij1_itself():
    """`invertedLut` and the **static** `ipLanes`, and the second one hides behind a local.

    `outlineLanes`' `ipLanes` (`:420`) is a local declaration that shadows the static, so a
    grep for the name finds nine hits and a reader concludes the field is alive. Counting
    declarations is what separates them, and it is why `:115` is not transcribed at all while
    `ip_lanes` exists: one has a reader nowhere and no writer PyFiji reaches, the other has a
    writer this module runs.
    """
    assert len(re.findall(r"\binvertedLut\b", JAVA)) == 2, "the declaration and :115"
    assert "invertedLut = imp.isInvertedLut();" in JAVA
    assert "inverted_lut" not in PORT, ":115 is a named absence, not a write"

    assert "ImageProcessor ipLanes = ip.duplicate();" in JAVA, ":420, the shadowing local"
    assert len(re.findall(r"^\s*ipLanes = null;", JAVA, re.M)) == 3, ":64, :89 and :386"
    # Every remaining mention is inside `outlineLanes`, which declares its own `ipLanes` at
    # `:420`. Split there rather than grepping the file, because the two names are spelled
    # identically and only the scope tells them apart — which is the finding.
    before, inside = JAVA.split("ImageProcessor ipLanes = ip.duplicate();")
    reads = [n for n, line in enumerate(before.splitlines(), 1)
             if "ipLanes" in line and "ipLanes = null;" not in line
             and "static ImageProcessor ipLanes;" not in line]
    assert reads == [], "nothing outside outlineLanes so much as mentions the static"
    assert inside.count("ipLanes") >= 8, "and every live use is the local"


def test_an_unknown_argument_is_not_silently_ignored_here_and_that_is_ij1s(staged, capsys):
    """**The `else`-less chain does not mean an unknown argument does nothing** — and this
    class is where that shortcut fails.

    `image_math.run` and `simple_commands.run` both end in a bare fall-through, so an
    argument outside the table returns having done nothing. Here `:124-127` is a **guard and
    not an arm**: it tests `nLanes`, not `arg`, so every argument that gets past `:119`
    without a lane selected reaches the notice — including one no command table carries. Only
    with a first lane already selected does an unknown argument fall off the end at `:141`.

    Asserted in both directions, because the interesting half is the one a reader of the
    `else`-less chain would get wrong.
    """
    gel_analyzer.GelAnalyzer().run("nonesuch")
    assert capsys.readouterr().out == gel_analyzer.FIRST_LANE_NOTICE + "\n", (
        ":125, reached by an argument ij1 never has")

    executer.run("Select First Lane")
    before = cs.observable(sorted(cs.PRODUCED))
    assert len(before) > 200, "the precondition put real state in front of the row"
    gel_analyzer.GelAnalyzer().run("nonesuch")
    assert cs.observable(sorted(cs.PRODUCED)) == before, ":141, with a lane selected"


def test_options_is_the_one_row_that_needs_no_image(staged):
    """`:47-50` answers before `WindowManager.getCurrentImage()` at `:52`.

    Every other argument passes `IJ.noImage()` first, so `Gel Analyzer Options...` is the only
    one of the seven that works with nothing open — asserted by taking the image away, which is
    the only way to tell the order of two lines apart from reading them.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    assert WindowManager.current_image is None

    macro.set_options(REFERENCE_ARM)
    executer.run("Gel Analyzer Options...")
    assert prefs.get(prefs.GEL_OPTIONS) == 0.0, "the dialog ran with nothing open"

    IJ.logs.clear()
    executer.run("Reset")
    assert gel_analyzer.n_lanes == 0, "and :59-61 were never reached"
    assert any("no image" in entry.lower() for entry in IJ.logs), (
        "every other argument passes IJ.noImage() first")
