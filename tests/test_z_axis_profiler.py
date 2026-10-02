"""`Image ▸ Stacks ▸ Plot Z-axis Profile` — [#409](https://github.com/aseeber/PyFiji/issues/409).

The row is answered by a **named refusal**, and the whole of this file is the case that the
name is the right one and that the transcription under it is graded rather than asserted.

    docs/wayfinder/z-axis-profile-reference.tsv    348 cells, ij1 measuring itself under jjs
    docs/wayfinder/z-axis-profile-env.tsv          what the run was, and that it stayed clean
    docs/wayfinder/z-axis-profile-rows.md          the findings

`tools/z_axis_profiler_survey.py` is imported rather than re-implemented, so the suite and
the `--compare` arm cannot drift — `tests/test_fractal_box_counter.py`'s arrangement and its
reason.
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import z_axis_profiler_survey as zs                              # noqa: E402

from pyfiji.ij1 import analyzer, executer, image_statistics      # noqa: E402
from pyfiji.ij1 import image_stack, macro, measurements          # noqa: E402
from pyfiji.ij1 import z_axis_profiler as zap                    # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                  # noqa: E402

LABEL = "Plot Z-axis Profile"

#: The reference, read once. `csv.DictReader` on the committed TSV is the same door
#: `--compare` uses.
REFERENCE = list(csv.DictReader(
    (pathlib.Path(__file__).resolve().parent.parent
     / "docs" / "wayfinder" / "z-axis-profile-reference.tsv")
    .open(encoding="utf-8", newline=""), delimiter="\t"))

ENV = dict(
    (r["key"], r["value"]) for r in csv.DictReader(
        (pathlib.Path(__file__).resolve().parent.parent
         / "docs" / "wayfinder" / "z-axis-profile-env.tsv")
        .open(encoding="utf-8", newline=""), delimiter="\t"))


# --------------------------------------------------------------------- the row
def test_the_row_answers_a_click_and_the_mechanism_is_the_plot_again():
    """~~The ticket's finding, as the click makes it.~~ The ticket's finding **undone by
    paying it**, which is a different and better-evidenced statement.

    `tests/test_zproject.py` picked this row as its `NotBuilt` specimen *because* of
    `ij.gui.Plot` — 4,440 lines, and the furthest-away class of the five rows left in this
    submenu. #409 found a nearer absence three methods above it:
    `ZAxisProfiler.java:252` is `analyzer.saveResults(stats, roi)`, whose first statement is
    `if (rt.getColumnHeading(LAST_HEADING)==null) reset()` and whose `reset` is
    `rt.setDefaultHeadings()`.

    [#508](https://github.com/aseeber/PyFiji/issues/508) built that and the loop runs, so
    the click lands on `:105` — the constructor #409 set out to find. **The detour was
    right about the order and wrong about nothing**, and what it bought is 78 reference
    cells that used to be gated and now agree, which is in the test below.

    Both doors say it, and they say the same sentence because `MENU_GAPS` is derived from
    `NOT_TRANSCRIBED` rather than typed again.
    """
    with pytest.raises(NotTranscribed, match=r"ij\.gui\.Plot"):
        executer.Executer(LABEL).run()
    assert zap.MENU_GAPS[LABEL] is zap.NOT_TRANSCRIBED["plot"]
    assert not hasattr(zap, "MENU_ROWS"), "a row that raises on slice 1 does not run"
    assert not hasattr(zap, "MENU_COMMAND")


def test_the_class_door_refuses_where_the_row_door_does_and_with_the_profile_finished():
    """`getPlot()` on a real stack, driven the way `run:41-47` drives it.

    ~~The refusal arrives with the *first* slice's statistics already computed~~ — it
    arrives with **every** slice's mean computed, as of
    [#508](https://github.com/aseeber/PyFiji/issues/508), which is the whole shape of this
    absence now and the reason the next test can say how wide it is. Asserted as the array
    rather than only as the raise: a port that refused one statement earlier would still
    satisfy the `pytest.raises` and would have no profile to show for it.
    """
    zs._reset()
    imp = zs.image("z8", "raw", "none")
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    lo, hi = zap._thresholds(imp)
    values = instance.get_z_axis_profile(imp, lo, hi)
    assert len(values) == imp.stack_size()
    assert values[0] == 16.5 and values[-1] == 58.5
    with pytest.raises(NotTranscribed, match=r"ij\.gui\.Plot"):
        instance.get_plot()


def test_the_guard_above_the_profile_is_the_stack_size_and_nothing_else():
    """`run:42-45` — *"This command requires a stack."*, and it is a click's only other exit.

    Driven through `run` rather than `getPlot`, because `run` is the one method no reference
    cell reaches: the oracle stops at `getPlot` (`plot.show()` builds a `java.awt.Frame` and
    this desktop is not the loop's to write on), so the guard is transcription carrying a
    citation and this is the assertion that makes it true.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    zs._reset()
    one = zs.image("one", "raw", "none")
    WindowManager.set_current_image(one)
    IJ.last_error_message = None
    assert zap.ZAxisProfiler().run("") is None
    assert IJ.get_error_message() == "This command requires a stack."
    WindowManager.reset()


# --------------------------------------------------------------------- the reference
def test_every_cell_the_reference_carries_is_answered_or_gated_and_none_disagrees():
    """`--compare`, run as a test: 348 cells, and the figures are read off the run.

    The three counts below are the ticket's whole claim about coverage, and they are
    asserted in both directions — a pin that only rises is not a pin.
    """
    zs._CASES.clear()
    compared = agreed = 0
    gated: dict[str, int] = {}
    for row in REFERENCE:
        answers = zs.case_answers(row)
        if zs.is_gated(row, answers):
            gated[answers["gated"]] = gated.get(answers["gated"], 0) + 1
            continue
        compared += 1
        assert answers["outcome"] == row["outcome"], row
        got = answers.get(row["field"], zs.MISSING)
        assert zs.agrees(zs.unescape(row["value"]), got), (row, got)
        agreed += 1
    assert len(REFERENCE) == 348
    assert compared == agreed == 314
    # ~~**Three absences on one row, in the order a click meets them.**~~ Still three, and
    # the third is a different one: the line selection reaches `ij.gui.ProfilePlot` at
    # `:265`, the density calibration reaches `image_statistics`' cTable guard at `:251`,
    # and everything else now runs the loop whole and reaches `ij.gui.Plot` at `:105`.
    # One case each for the first two, twenty-six for the third.
    #
    # **[#508](https://github.com/aseeber/PyFiji/issues/508) moved 78 cells from gated to
    # agreeing and left 34 gated**, which is the sharpest statement of what building
    # `ResultsTable.setDefaultHeadings` bought: the `profile` group's three `y` fields are
    # the measured means of every slice, bit for bit against ij1's `float[]`, over 26 cases
    # of calibration, selection and macro option. The fourth field of the group,
    # `firstTime.after`, is still gated — `getPlot:141` writes it thirty-six statements
    # below the constructor the row now stops at — so this is also the first time the gate
    # has had to be read **per field** rather than per group (`z_axis_profiler_survey.
    # is_gated`).
    assert gated == {"ij.gui.Plot": 26,
                     "ij.gui.ProfilePlot": 4,
                     "ij.measure.Calibration's cTable": 4}
    assert sum(gated.values()) == 34


def test_the_run_that_made_the_reference_measured_ij1_and_not_this_machine():
    """#89's rule, and on this row it decides every cell of the `profile` group.

    `Analyzer.getMeasurements()` is `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`, and
    `getZAxisProfile:223` reads it into the option word every `ImageStatistics` call on this
    path is made with. **19** is `AREA+MEAN+MIN_MAX` (`Analyzer.java:40`), so the committed
    table is ij1's default and not whatever the team last ticked in *Set Measurements*.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["rows.threw"] == "0"
    assert ENV["analyzer.measurements"] == "19"
    assert measurements.AREA + measurements.MEAN + measurements.MIN_MAX == 19
    # And the thread rename, which is what kept the hyperstack dialog off this screen.
    assert ENV["thread"] == "Run$_zaxis"


# --------------------------------------------------------------------- how wide the gate is
#: The two cases whose profile PyFiji could **not** compute even with the heading write paid,
#: and the absence each one is waiting on instead. Everything else in the table is one
#: statement away. Read off `test_the_gate_is_one_statement_wide` below.
OTHER_ABSENCES = {("z8", "raw", "line", "(none)"): "ij.gui.ProfilePlot",
                  ("z8", "dense", "none", "(none)"): "the cTable"}


def _shadow_profile(key):
    """`getZAxisProfile`'s loop with its fifth statement left out, for one case.

    **This function exists to measure the width of a refusal and it does not belong in
    `src/`.** `ij1/z_axis_profiler.py` raises where ij1 calls `saveResults`, because that is
    where the click stops and a transcription that stepped over the statement would be
    claiming an arm the port does not have. What a *test* may do is run the other four
    statements and ask how much of the answer they already are — which is the difference
    between *"the row refuses"* and *"the row refuses on bookkeeping it throws away"*, and
    only the second is a finding.

    Everything here is `ij1/z_axis_profiler.py`'s own code path: the shape decision, the
    stack index, the roi rectangle and mask, and `image_statistics.get_statistics` with the
    image's calibration. The one line that is not is the missing `saveResults`.
    """
    specimen, cal, roi, options = key
    zs._reset()
    imp = zs.image(specimen, cal, roi)
    macro.set_options("" if options == "(none)" else options, threading.current_thread())
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    if imp.is_hyperstack():
        time_profile, n = instance.hyperstack_profile_shape(imp)
    else:
        n = instance.z_axis_profile_shape(imp)
        time_profile = instance.time_profile
    stack = image_stack.stack_of(imp)
    word = analyzer.get_measurements() | measurements.MEAN       # :223, :226
    c, z, t = imp.position
    values = []
    for i in range(1, n + 1):
        if imp.is_hyperstack():
            index = imp.stack_index(c, z, i) if time_profile else imp.stack_index(c, i, t)
        else:
            index = i
        stats = image_statistics.get_statistics(
            stack.get_processor(index), word, imp.calibration,
            zap._roi_rect(imp.roi), zap._roi_mask(imp))
        values.append(np.float32(stats.mean))
    return zs._bits_of(values)


def test_the_gate_is_one_statement_wide_on_twenty_six_of_the_twenty_eight_cases():
    """**What paying `ResultsTable.setDefaultHeadings` would buy, measured.**

    The mechanism queue's promise is *green the day it lands*, and `ij1/profiler.py` is the
    file that recorded the promise being **false** for a row — sixteen `gd.` calls above the
    widget it names build a dialog that cannot be laid out either way. So a row filing under
    a mechanism owes the other reading too, and here it is the good one: with the heading
    write paid, twenty-six of the twenty-eight measured profiles come out **bit for bit**
    ij1's, and the two that do not are the two other absences this row carries.

    `y.bits` is raw `Float.floatToRawIntBits`, so this is an exact claim and not a
    tolerance.
    """
    want = {zs.case_key(r): r["value"] for r in REFERENCE
            if r["group"] == "profile" and r["field"] == "y.bits"}
    assert len(want) == 28
    exact, elsewhere = [], {}
    for key, value in want.items():
        try:
            got = _shadow_profile(key)
        except NotTranscribed as exc:
            elsewhere[key] = zs._gate_reason(str(exc))
            continue
        if got == value:
            exact.append(key)
        else:
            elsewhere[key] = "ij.gui.ProfilePlot"
    assert len(exact) == 26
    assert set(elsewhere) == set(OTHER_ABSENCES)
    # The `line` case is the one that *runs* and answers something else: ij1 sends a line
    # selection through `ProfilePlot.getProfile` (`:265-266`) and measures the interpolated
    # one-row `FloatProcessor`, where the rectangle's statistics measure the bounding box.
    # So it is a wrong answer and not a missing one, which is why `get_line_statistics`
    # refuses by name instead of falling through to the box.
    assert elsewhere[("z8", "raw", "line", "(none)")] == "ij.gui.ProfilePlot"
    assert "cTable" in elsewhere[("z8", "dense", "none", "(none)")]


def test_the_line_arm_refuses_by_name_rather_than_measuring_the_bounding_box():
    """`getLineStatistics`, `:262-269` — the fourth statement is `new ProfilePlot(imp)`.

    The test above measures what falling through would cost; this is the assertion that the
    port does not. `ij.gui.ProfilePlot` is the same constructor `Analyze ▸ Plot Profile`
    waits on and `mechanism_reach.SITES` already points at.
    """
    zs._reset()
    imp = zs.image("z8", "raw", "line")
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    with pytest.raises(NotTranscribed, match=r"ij\.gui\.ProfilePlot"):
        instance.get_plot()


def test_the_calibration_guard_is_the_table_and_not_the_object():
    """#409's second finding, at the row that found it.

    `image_statistics._setup` refused on `cal is not None` until this ticket, and ij1's four
    statistics constructors branch on `cal.getCTable()` — which `makeCTable` leaves null for
    every image that is not *density* calibrated. Seven of the eight calibration recipes in
    the reference hand the statistics a real `Calibration` and are answered; the eighth is
    `dense`, and it is the only one that refuses.
    """
    zs._reset()
    spatial = zs.image("z8", "depth", "none")
    assert spatial.calibration.scaled()
    assert spatial.calibration.c_table() is None
    plane = image_stack.stack_of(spatial).get_processor(1)
    stats = image_statistics.get_statistics(plane, measurements.MEAN,
                                            spatial.calibration, None, None)
    # Graded against the oracle's own first value for this case rather than against a hand
    # number — the mean of slice 1 with the whole plane selected is what `y.first` is.
    want = [r["value"] for r in REFERENCE
            if r["group"] == "profile" and r["field"] == "y.first"
            and zs.case_key(r) == ("z8", "depth", "none", "(none)")]
    assert stats.mean == pytest.approx(float(want[0]))
    # `setup:183-184` — `roiWidth = rw*pw`, the scaled extent.
    assert stats.roi_width == pytest.approx(spatial.width * 0.5)

    zs._reset()
    dense = zs.image("z8", "dense", "none")
    assert dense.calibration.c_table() is not None
    with pytest.raises(NotTranscribed, match=r"cTable"):
        image_statistics.get_statistics(
            image_stack.stack_of(dense).get_processor(1), measurements.MEAN,
            dense.calibration, None, None)


# --------------------------------------------------------------------- the mutants
#
# Six decisions in `getPlot`'s x axis, its title and the shape methods, each deleted and the
# `plot` group re-diffed. **The counts are read off the run**, which is #338's lesson twice
# over: a figure taken from a scratch probe rather than from the shipped derivation was wrong
# by the time the tool ran, and a mutant that moves zero cells is a decision the table cannot
# see.
def _mutant_cells(target, name, value) -> int:
    """How many of the 224 `plot` cells move when one decision is deleted.

    **The patch is put back before the count is returned**, and that is not tidiness: the
    first draft of this harness used `monkeypatch.setattr`, whose undo runs at *teardown*,
    so the second mutant measured itself on top of the first and the fourth measured itself
    on top of three. Every count in `MUTANTS_WORTH` was wrong and none of them was zero,
    which is the failure mode that looks like success.
    """
    original = getattr(target, name)
    setattr(target, name, value)
    zs._CASES.clear()
    moved = 0
    try:
        for row in REFERENCE:
            if row["group"] != "plot":
                continue
            answers = zs.case_answers(row)
            got = answers.get(row["field"], zs.MISSING)
            if not zs.agrees(zs.unescape(row["value"]), got):
                moved += 1
    finally:
        setattr(target, name, original)
        zs._CASES.clear()
    return moved


#: The unpatched methods, bound before any `monkeypatch.setattr` can replace them — two of
#: the mutants below delegate to the real one and a late lookup would find themselves.
_REAL_X_AXIS = zap.ZAxisProfiler.x_axis


def _x_axis_without_the_float_cast(self, imp, length):
    """`x_axis` with `:76`, `:85` and `:96`'s `(float)` narrowings left in `double`."""
    label = ("Frame" if (self.showing_dialog and zap.choice == zap.CHOICES[0]) else "Slice")
    cal = imp.calibration
    factor, origin = 1.0, -1.0
    if cal.scaled():
        if self.time_profile:
            factor = cal.frame_interval
            if factor == 0:
                factor = 1
            else:
                origin = 0
            label = "Frame" if cal.frame_interval == 0 else f"[{cal.get_time_unit()}]"
        else:
            factor = cal.pixel_depth
            if factor == 0:
                factor = 1
            else:
                origin = cal.z_origin
            label = "Slice" if cal.pixel_depth == 0 else f"[{cal.get_z_unit()}]"
    return [(i - origin) * factor for i in range(length)], label, factor, origin


def _x_axis_with_a_zero_origin(self, imp, length):
    """`:73`'s `origin = -1` written as `0`, and nothing else touched."""
    x, label, factor, origin = _REAL_X_AXIS(self, imp, length)
    if origin != -1.0:
        return x, label, factor, origin
    from pyfiji.ij1 import float_processor
    return ([float(float_processor.java_float(i * factor)) for i in range(length)],
            label, factor, 0.0)


def _x_axis_ignoring_the_dialog(self, imp, length):
    """`:70` with its `showingDialog` term deleted, so the label opens at `Slice` always."""
    saved = self.showing_dialog
    self.showing_dialog = False
    try:
        return _REAL_X_AXIS(self, imp, length)
    finally:
        self.showing_dialog = saved


def _z_shape_without_the_slice_term(self, imp):
    """`:215`'s `slices==1 && frames>1` written as `frames>1`."""
    stack = image_stack.stack_of(imp)
    if self.first_time:
        self.time_profile = imp.n_frames > 1
    return stack.size()


def _title_from_the_image_alone(imp):
    """`:99-102`'s selection branch deleted, so every title is the `:103` one."""
    return f"{imp.title}-0-0"


#: `(name, how many of the 224 `plot` cells the deletion moves)`. **Read off the run below**,
#: which is #338's lesson: the first five numbers written here were guesses and every one of
#: them was wrong, including the one that was zero for the wrong reason.
MUTANTS_WORTH = {
    "the (float) narrowing on the x axis": 6,
    "origin = -1 rather than 0": 16,
    "the showingDialog term in :70's label": 1,
    "slices==1 in :215's timeProfile": 0,
    "the selection branch of the title": 5,
}


def test_each_decision_the_table_grades_moves_at_least_one_cell():
    """Five deletions, five counts — and **one of them is zero, provably rather than by luck.**

    `getZAxisProfile:215` is `timeProfile = slices==1 && frames>1`, and deleting the first
    conjunct moves nothing. That is not a hole in the table: in 1.54p `isHyperStack()` is
    `getNDimensions()>3` (`ImagePlus.java:1296-1297`) and `getNDimensions` counts two plus
    one for each of `nChannels`, `nSlices`, `nFrames` above 1 — so **an image with two axes
    above one is a hyperstack and never reaches this method.** Reaching it with `frames>1`
    therefore forces `slices==1`, and the conjunct is implied by the caller's own fork at
    `:62-65`. No specimen can tell the two spellings apart, because no such image exists.

    The one that is *not* zero and looks as though it should be is `:70`'s
    `showingDialog && choice.equals("time") ? "Frame" : "Slice"`, which survives on exactly
    one case: `hyper` **uncalibrated**, answered *time*. `:74`'s block overwrites the label
    on every scaled image, so the ternary is only observable where `cal.scaled()` is false —
    and the dialog only opens on a four-dimensional image. One corner of four, and the table
    has it because the `hyper raw profile=time` case was written for the size it changes
    rather than for the label.

    The two largest counts are the two numbers a reader would assume: `origin` starts at
    **-1**, so a one-based x axis is the *default* and a calibrated z axis is the exception,
    and the `(float)` narrowings at `:76`, `:85` and `:96` are visible because `depth` and
    `frame` are spelled `1.3` and `0.3` rather than as round numbers.
    """
    counts = {
        "the (float) narrowing on the x axis": _mutant_cells(
            zap.ZAxisProfiler, "x_axis", _x_axis_without_the_float_cast),
        "origin = -1 rather than 0": _mutant_cells(
            zap.ZAxisProfiler, "x_axis", _x_axis_with_a_zero_origin),
        "the showingDialog term in :70's label": _mutant_cells(
            zap.ZAxisProfiler, "x_axis", _x_axis_ignoring_the_dialog),
        "slices==1 in :215's timeProfile": _mutant_cells(
            zap.ZAxisProfiler, "z_axis_profile_shape", _z_shape_without_the_slice_term),
        "the selection branch of the title": _mutant_cells(
            zap, "plot_title", _title_from_the_image_alone),
    }
    assert counts == MUTANTS_WORTH


# --------------------------------------------------------------------- the vocabulary
def test_the_mechanism_sentence_names_exactly_one_declared_name():
    """The row door against `command_survey.MECHANISM_NAMES`, which is where it is ranked.

    Two names in that tuple mentioned a results table — `a displayed ResultsTable` (the
    window, #290) and `ResultsTable.setDefaultHeadings` (the sparse heading write, #327) —
    and the first was **earlier** in the tuple, so `mechanism_named` would have picked it for a
    sentence carrying either phrase. This row waits on the write, so its sentence had to carry
    neither of the first name's two phrases, and `test_command_registry`'s disjointness
    assertion is the ratchet that kept it that way.

    **[#493](https://github.com/aseeber/PyFiji/issues/493) retired the earlier name**, so
    nothing precedes this one any more and the ordering constraint is discharged. The two
    `not in` assertions below stay, and are worth more than they were: that commit added
    **four** names to the tuple, so a sentence matching exactly one yesterday is not a sentence
    matching exactly one today, and the `== [...]` above is what says which.

    **The name this row's sentence carries is `ij.gui.Plot` as of
    [#508](https://github.com/aseeber/PyFiji/issues/508)**, which retired
    `ResultsTable.setDefaultHeadings` by building it and declared this one in its place —
    so the assertion below is the one that would catch a sentence that moved and a tuple
    that did not.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey as cs

    sentence = zap.MENU_GAPS[LABEL]
    matched = [name for name, pattern in cs.MECHANISM_NAMES
               if re.search(pattern, sentence)]
    assert matched == ["ij.gui.Plot"]
    assert "displayed ResultsTable" not in sentence
    assert "system ResultsTable" not in sentence


def test_the_absence_below_the_row_is_named_and_is_not_in_the_gap_table():
    """`ij.gui.Plot` and `ij.gui.ProfilePlot`, ~~declared and deliberately not declared~~ —
    the first is the gap table's entry now and the second is still only declared.

    A live refusal sentence must match exactly one pattern, so a row door naming two
    mechanisms is red whichever one is picked (#324 and #325 both put the second absence in
    the module header for this reason). The keys are here so a reader finding a bare exit at
    `:105` or `:265` does not have to guess whether the absence had been read.

    **Three keys became two with [#508](https://github.com/aseeber/PyFiji/issues/508)**,
    which built `profile`'s subject outright. The module did not gain a key for the row it
    still cannot finish — it *reused* one it had been carrying for four tickets, which is
    what a correctly-read second absence looks like when the first is paid.
    """
    assert set(zap.NOT_TRANSCRIBED) == {"plot", "line"}
    assert set(zap.MENU_GAPS.values()) == {zap.NOT_TRANSCRIBED["plot"]}
    assert "ij.gui.Plot," in zap.NOT_TRANSCRIBED["plot"]
    assert "ij.gui.ProfilePlot" in zap.NOT_TRANSCRIBED["line"]
    # `profiler.py` holds the two members of `ij.gui.Plot` this port has; nothing here
    # declares a third, and `Y_AXIS_LABEL` is a constructor argument rather than a field.
    assert zap.Y_AXIS_LABEL == "Mean"
    assert not hasattr(zap, "MIN_FRAMEWIDTH")


def test_the_statics_are_the_ones_the_oracle_read_off_the_class():
    """`:15-16`, and `choice` is a **static**: the hyperstack dialog writes it at `:166`.

    Asserted against the reference rather than against the source, because the point of the
    `statics` group is that these are ij1's values and not a reading of ij1's source.
    """
    want = {r["field"]: r["value"] for r in REFERENCE if r["group"] == "statics"}
    assert want["choices.length"] == "2"
    assert (want["choices[0]"], want["choices[1]"]) == zap.CHOICES
    assert want["choice.initial"] == zap.CHOICES[0]
    assert want["firstTime.initial"] == "true"
    zs._reset()
    assert zap.choice == zap.CHOICES[0]
    assert analyzer.get_measurements() == 19
