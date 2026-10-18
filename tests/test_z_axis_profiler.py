"""`Image ▸ Stacks ▸ Plot Z-axis Profile` — [#409](https://github.com/aseeber/PyFiji/issues/409),
landed by [#587](https://github.com/aseeber/PyFiji/issues/587).

~~The row is answered by a **named refusal**, and the whole of this file is the case that the
name is the right one and that the transcription under it is graded rather than asserted.~~
**The row runs**, and what this file is now is the case that it runs *correctly*: 384 cells
of ij1 measuring itself, and `command-effects.tsv:189`'s two `img.px` digests off a running
Fiji, reproduced.

    docs/wayfinder/z-axis-profile-reference.tsv    384 cells, ij1 measuring itself under jjs
    docs/wayfinder/z-axis-profile-env.tsv          what the run was, and that it stayed clean
    docs/wayfinder/z-axis-profile-rows.md          the findings

**Twenty-six of those cells were gated when they were measured and ungated on this landing**,
and all twenty-six agreed on the first comparison. The one still-reachable refusal is a
*line* selection, which `:231` routes to `getLineStatistics` and `ij.gui.Line.getPixels`.

`tools/z_axis_profiler_survey.py` is imported rather than re-implemented, so the suite and
the `--compare` arm cannot drift — `tests/test_fractal_box_counter.py`'s arrangement and its
reason.
"""
from __future__ import annotations

import csv
import hashlib
import math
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
def test_the_row_is_a_built_row_and_both_declarations_say_so():
    """~~The ticket's finding, as the click makes it.~~ ~~The ticket's finding **undone by
    paying it**~~ — **the row runs**, and the declaration is what says so to `executer`.

    `tests/test_zproject.py` picked this row as its `NotBuilt` specimen *because* of
    `ij.gui.Plot` — 4,440 lines, and the furthest-away class of the five rows left in this
    submenu. #409 found a nearer absence three methods above it:
    `ZAxisProfiler.java:252` is `analyzer.saveResults(stats, roi)`, whose first statement is
    `if (rt.getColumnHeading(LAST_HEADING)==null) reset()` and whose `reset` is
    `rt.setDefaultHeadings()`.

    [#508](https://github.com/aseeber/PyFiji/issues/508) built that and the loop ran, so the
    click landed on `:105` — the constructor #409 set out to find. #570 built the
    constructor, #579 found `Plot XY Profile` wanted four more statements, and
    [#587](https://github.com/aseeber/PyFiji/issues/587) found this row wanted the fourth
    word of `setStyle`'s string.

    **`MENU_GAPS` is gone rather than empty**, which is `stack_plotter.py`'s arrangement
    from one landing earlier: a single-label module whose one label runs has nothing to
    derive a gap table from. `executer._register_module` reads it with a `getattr` default,
    so the absence is the declaration.
    """
    assert zap.MENU_ROWS == {LABEL: ""}
    assert zap.MENU_COMMAND is zap.ZAxisProfiler
    assert not hasattr(zap, "MENU_GAPS"), "the one label runs; there is no gap to derive"
    outcome, _detail = executer.COMMANDS[LABEL]
    assert outcome is not executer.NeedsMechanism


def test_the_class_door_runs_where_the_row_door_does_and_with_the_profile_finished():
    """`getPlot()` on a real stack, driven the way `run:41-47` drives it.

    ~~The refusal arrives with the *first* slice's statistics already computed~~ ~~it
    arrives with **every** slice's mean computed~~ — **there is no refusal**: `get_plot`
    returns a `Plot` whose y values are the array below and whose shape is
    `CONNECTED_CIRCLES`, because `:106`'s `x.length<=60` is true for a seven-slice stack.

    The profile is still asserted as the array rather than only through the plot: the two
    `get_y_values` reads go through `PlotObject.y_values`, and a port that built the plot
    off the wrong array would agree with itself.
    """
    from pyfiji.ij1 import plot as plot_module

    zs._reset()
    imp = zs.image("z8", "raw", "none")
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    lo, hi = zap._thresholds(imp)
    values = instance.get_z_axis_profile(imp, lo, hi)
    assert len(values) == imp.stack_size()
    assert values[0] == 16.5 and values[-1] == 58.5
    plot = instance.get_plot()
    assert list(plot.get_y_values()) == values
    curve = plot.all_plot_objects[0]
    assert curve.shape == plot_module.CONNECTED_CIRCLES
    assert curve.color == zap.BLACK and curve.color2 == (128, 128, 128)
    assert curve.line_width == 1.0
    # `:138`'s blue line, which is the second and last object and is never drawn.
    line = plot.all_plot_objects[-1]
    assert line.type == plot_module.PlotObject.LINE_OBJ
    assert line.color == zap.BLUE and np.isnan(line.x)
    assert instance.first_time is False                            # :141


def test_the_long_stack_arm_is_reached_computed_and_then_thrown_away():
    """`:129-134`, the arm a stack of more than sixty slices takes — and `:135` undoes it.

    No committed cell and no reference case reaches this: both ADR 0014 specimens are 17 and
    16 slices and the oracle's eight synth specimens top out at twelve, so `:106`'s
    `x.length<=60` is true everywhere either side has measured. It is **built** anyway —
    everything it needs exists, `plot.get_drawing_frame()` included — because
    [#580](https://github.com/aseeber/PyFiji/issues/580) is the ticket that paid for a
    refusal whose reason was *nothing in this tree reaches it*, which is a fact about the
    tree and not about the code.

    What is asserted is the shape rather than the number, because the number would be this
    port's own arithmetic read back: **on a click the arm runs and its answer does not
    survive**, and on the second `getPlot()` of the same object — the `PlotMaker` path, where
    `PlotWindow`'s live thread asks again — it does. Two calls, one object, and `firstTime`
    is the only term that differs.
    """
    from pyfiji.ij1 import image_plus, plot as plot_module

    zs._reset()
    n, h, w = 61, 4, 5
    planes = np.fromfunction(lambda s, y, x: (s * 7 + x * 3 + y) % 256,
                             (n, h, w), dtype=int).astype(np.uint8)
    imp = image_plus.ImagePlus("long.tif", planes.reshape(1, n, 1, h, w),
                               image_plus.GRAY8)
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    first = instance.get_plot()
    # `:106` is false, so the curve keeps the constructor's `LINE` and no marker is drawn.
    assert first.all_plot_objects[0].shape == plot_module.LINE
    assert math.isnan(first.all_plot_objects[-1].x)              # :135-136
    assert instance.first_time is False                          # :141
    # The second call is the only caller that sees `firstTime` false, and it is the one the
    # three statements exist for: the x is finite now, and it is **not** `pos - 1 - origin`,
    # because `pos == 1` sends it through `:130-131`'s shift.
    second = instance.get_plot()
    line = second.all_plot_objects[-1]
    assert not math.isnan(line.x)
    assert line.x > (imp.current_slice - 1 - (-1.0)) * 1.0       # :128 before the shift
    assert line.x - 1.0 == pytest.approx(
        min(0.4, 61 * 0.7 / second.get_drawing_frame()[2]))      # :131


def test_the_invisible_line_is_the_whole_of_what_makes_the_canvas_24_bit():
    """`:135-138` — the one statement that decides this row's pixel type, both ways.

    `Plot.is_colored:1898-1912` walks every object for a triple whose channels are not all
    equal. On this plot there is exactly one: the blue of a line whose x is `NaN`, so
    `draw_plot_object:3206` returns before drawing it. Take the colour away and the same
    data draws on a `ByteProcessor`, which is what `Analyze ▸ Plot Profile` does
    (`command-effects.tsv:357`, `img.bd=8`) out of the same class.

    Driven rather than argued: the control sets the line's colour to black — the value every
    other object on the plot carries — and the canvas changes type under it.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8

    zs._reset()
    imp = zs.image("z8", "raw", "none")
    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True
    plot = instance.get_plot()
    assert plot.is_colored() is True
    assert plot.get_processor().image_type == COLOR_RGB
    zs._reset()
    instance = zap.ZAxisProfiler()
    instance.imp = zs.image("z8", "raw", "none")
    instance.is_plot_maker = True
    control = instance.get_plot()
    control.all_plot_objects[-1].color = zap.BLACK
    control.plot_drawn = False
    control.ip = None
    assert control.is_colored() is False
    assert control.get_processor().image_type == GRAY8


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
    """`--compare`, run as a test: ~~348~~ **384** cells, and the figures are read off the
    run.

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
    assert len(REFERENCE) == 384
    assert compared == agreed == 376
    # ~~**Three absences on one row, in the order a click meets them.**~~ ~~Still three~~ —
    # **two**, as of [#587](https://github.com/aseeber/PyFiji/issues/587): a line selection
    # reaches `ij.gui.ProfilePlot`'s line arms at `:265` and the density calibration reaches
    # `image_statistics`' cTable guard at `:251`. One case each.
    #
    # **[#508](https://github.com/aseeber/PyFiji/issues/508) moved 78 cells from gated to
    # agreeing and left 34 gated**, which is the sharpest statement of what building
    # `ResultsTable.setDefaultHeadings` bought: the `profile` group's three `y` fields are
    # the measured means of every slice, bit for bit against ij1's `float[]`, over 26 cases
    # of calibration, selection and macro option. The fourth field of the group,
    # `firstTime.after`, was still gated — `getPlot:141` writes it thirty-six statements
    # below the constructor the row then stopped at — so that was also the first time the
    # gate had to be read **per field** rather than per group
    # (`z_axis_profiler_survey.is_gated`).
    #
    # **#587 moves those 26 and adds 36 of its own**, and the 26 are the point: they were
    # recorded by #409's drive, three tickets before anything here could answer them, and
    # every one came out right on the first comparison. A single boolean per case — but a
    # boolean that is true only if `get_plot` reached its last statement, which is the
    # cheapest possible assertion that a method finished and the only one that was already
    # in the table.
    assert gated == {"ij.gui.ProfilePlot": 4,
                     "ij.measure.Calibration's cTable": 4}
    assert sum(gated.values()) == 8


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

    **And as of [#587](https://github.com/aseeber/PyFiji/issues/587) this row has no
    sentence at all.** The test is kept and inverted: the thing it protected against was a
    sentence matching two entries or none, and the only sentence this module still raises is
    `line`'s, which a click reaches through `:231`'s `roi.isLine()`. That one must match
    **zero** entries, because it is raised from a row the queue counts as *running* — a
    sentence that matched one would put a built row back in the mechanism queue.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey as cs

    sentence = zap.NOT_TRANSCRIBED["line"]
    matched = [name for name, pattern in cs.MECHANISM_NAMES
               if re.search(pattern, sentence)]
    assert matched == []
    assert "displayed ResultsTable" not in sentence
    assert "system ResultsTable" not in sentence
    assert "ij.gui.Plot" not in [name for name, _p in cs.MECHANISM_NAMES]


def test_the_absence_below_the_row_is_named_and_there_is_no_gap_table():
    """~~`ij.gui.Plot` and `ij.gui.ProfilePlot`, declared and deliberately not declared~~ —
    **one key, and it is the one a click reaches only through a line selection.**

    A live refusal sentence must match exactly one pattern, so a row door naming two
    mechanisms is red whichever one is picked (#324 and #325 both put the second absence in
    the module header for this reason). The key is here so a reader finding a bare exit at
    `:265` does not have to guess whether the absence had been read.

    **Three keys became two with [#508](https://github.com/aseeber/PyFiji/issues/508)**,
    which built `profile`'s subject outright; two became one with
    [#587](https://github.com/aseeber/PyFiji/issues/587), which built `plot`'s. The whole
    arc took four tickets and the dictionary never grew: each one paid a key and the key
    under it was already written.
    """
    assert set(zap.NOT_TRANSCRIBED) == {"line"}
    assert not hasattr(zap, "MENU_GAPS")
    assert "ij.gui.Line.getPixels" in zap.NOT_TRANSCRIBED["line"]
    # `ij1/plot.py` holds the class now; this module declares the two `java.awt.Color`
    # constants `:109`/`:137` name and the style string `:108` passes, and `Y_AXIS_LABEL`
    # is a constructor argument rather than a field.
    assert zap.Y_AXIS_LABEL == "Mean"
    assert zap.CONNECTED_STYLE == "black, gray, 1, connected"
    assert (zap.BLACK, zap.BLUE) == ((0, 0, 0), (0, 0, 255))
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


# =========================================================================
# The committed cell, out of this port's arithmetic
# =========================================================================

#: `tools/command_effects.js:482-497` — the one options string every row of
#: `command-effects.tsv` was driven with. This row reads none of it.
HARNESS_OPTIONS = zs.HARNESS_OPTIONS

EFFECTS = (pathlib.Path(__file__).resolve().parent.parent
           / "docs" / "wayfinder" / "command-effects.tsv")


def effects_terms(column):
    """`command-effects.tsv:189`'s observation column, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return {k.strip(): v.strip() for k, v in
                        (p.split("=", 1) for p in row[column].split(";") if "=" in p)}
    raise AssertionError(f"{LABEL} is not in command-effects.tsv")


def sha_digest(plane):
    """`command_effects.js:685-694`'s `bytesOf` for an `[I` array — **big-endian**.

    `int[]` goes through `ByteBuffer.asIntBuffer()`, which is Java's order and not this
    machine's, and all four bytes of every pixel are hashed. That is what makes the alpha
    byte of the canvas a term of this digest: `getBlankProcessor:2001` fills the array with
    the literal `0xffffff` and every pixel drawn over it carries `0xff` in the top byte.

    **Not** `z_axis_profiler_survey.digest`, which is the reference's MD5 over the same
    bytes. One plot, two committed digests, and no arithmetic relates them — so each is
    reproduced from the pixels rather than derived from the other.
    """
    return hashlib.sha256(
        np.asarray(plane.pixels, dtype=">u4").tobytes()).hexdigest()[:8]


@pytest.fixture
def _shown():
    """`image_plus.show_listener`, installed — and this row needs one.

    `Plot.show:1660` reaches `plot_window.open_window` on every path a test drives, because
    `ImageWindow.java:146`'s batch exemption names `HistogramWindow` and nothing else. So
    `ImagePlus.show` raises by name without a listener; `tests/test_plot.py`'s `_clean` is
    the same arrangement and its docstring has the finding.
    """
    from pyfiji.ij1 import image_plus, plot_window, profile_plot
    from pyfiji.ij1.window_manager import WindowManager

    previous = image_plus.show_listener
    seen = []

    def show(imp):
        seen.append(imp)
        WindowManager.add_image(imp)                          # ImageWindow.java:103
        WindowManager.set_current_image(imp)
        return object()

    image_plus.show_listener = show
    yield seen
    image_plus.show_listener = previous
    plot_window.reset()
    profile_plot.reset()
    WindowManager.set_temp_current_image(None)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    WindowManager.set_current_image(None)


@pytest.mark.parametrize("name,column,committed", [
    ("a", "after_a", "09358e6e"),
    ("b", "after_b", "108fdcd0"),
])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(name, column, committed,
                                                                  _shown):
    """**The headline.** `command-effects.tsv:189` recorded this row on a running Fiji long
    before `ij.gui.Plot` existed here; this port computes it, both specimens, every term the
    cell carries.

    `plot_window.no_ticks = True` is a **precondition of the cell** and not a setting this
    test chose. `Edit ▸ Options ▸ Plots...` is `command-effects.tsv:137`, fifty-two rows
    above this one in the same JVM, and `Profiler.java:86`'s `getNextBoolean` discards its
    checkbox's default under macro options ([#144](
    https://github.com/aseeber/PyFiji/issues/144)) — so every macro-driven click in that
    file after `:137` draws a plot with no tick marks. The next test is the control, and it
    reads both digests off ij1 rather than off this port.

    `img.prop=1:…` is **one** property where `Analyze ▸ Plot Profile`'s `:357` records two:
    `Plot.set_image_plus` writes `thePlot` on both, and `Profiler.run:28`'s `"Label"` is the
    other row's and not this one's.
    """
    from pyfiji.ij1 import plot as plot_module
    from pyfiji.ij1 import plot_window
    from pyfiji.ij1.window_manager import WindowManager

    zs._reset()
    plot_window.reset()
    plot_window.no_ticks = True                               # Profiler.java:86, via :137
    plot_window.interpolate = False                           # Profiler.java:96, same row
    imp = zs.cell_specimen(name)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    out = _shown[-1]
    driven = effects_terms(column)
    assert driven["img.px"] == sha_digest(out.processor()) == committed
    assert (out.width, out.height) == (int(driven["img.w"]),
                                       int(driven["img.h"])) == (696, 405)
    assert out.bit_depth() == int(driven["img.bd"]) == 24
    assert out.title == driven["img.title"] == "s.tif-32-32"
    assert out.get_property(plot_module.PROPERTY_KEY) is not None
    assert int(driven["img.prop"].split(":")[0]) == 1
    # `img.cal` is seven fields; the first two are `adjust_calibration`'s inverse scales and
    # are the whole range arithmetic read back without looking at a pixel.
    cal_terms = driven["img.cal"].split(",")
    assert repr(float(out.calibration.pixel_width)) == cal_terms[0]
    assert repr(float(out.calibration.pixel_height)) == cal_terms[1]
    # `img.roi=none; img.ovl=none; img.thr=none; img.fi=none` — the plot carries none of the
    # source's four, because `get_image_plus:1578` builds a new `ImagePlus` over the canvas.
    assert out.roi is None and driven["img.roi"] == "none"
    assert out.overlay is None and driven["img.ovl"] == "none"
    assert out.original_file_info() is None and driven["img.fi"] == "none"
    titles = [i.title for i in WindowManager.images]
    assert titles == ["s.tif", "s.tif-32-32"]
    assert driven["front"] == "s.tif-32-32"


@pytest.mark.parametrize("name", ["a", "b"])
def test_the_leaked_static_is_what_separates_the_cell_from_the_shipped_default(name,
                                                                               _shown):
    """The control for the test above, on both specimens and in both directions.

    With `PlotWindow.noTicks` at its **declared** value the same specimen produces a
    different plot — and **neither digest here is this port's**. Both come out of the
    reference's `cell` group, four cases of ADR 0014's two specimens driven through
    `ZAxisProfiler.run` under `Interpreter.batchMode` with the static at each of its two
    values. So the committed cell has a running Fiji at one end and ij1 under `jjs` at the
    other, and this port sits between them, which is the arrangement
    `tests/test_stack_plotter.py` §9 reached for `Plot XY Profile`.

    The two sides use different hashes over the same pixels — SHA-256 in
    `command_effects.js` and MD5 in `z_axis_profiler_reference.js` — so the committed cell
    is joined to the reference through this port's canvas and not through a shared digest.
    """
    from pyfiji.ij1 import plot_window
    from pyfiji.ij1.window_manager import WindowManager

    ref = {(r["specimen"], r["options"]): r["value"] for r in REFERENCE
           if r["group"] == "cell" and r["field"] == "pixels"}
    committed_md5 = ref[(name, "noTicks1")]
    shipped_md5 = ref[(name, "noTicks0")]
    assert committed_md5 != shipped_md5
    zs._reset()
    plot_window.reset()
    plot_window.no_ticks = False
    imp = zs.cell_specimen(name)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    out = _shown[-1]
    assert zs.digest(out.processor().pixels) == shipped_md5
    column = "after_a" if name == "a" else "after_b"
    assert sha_digest(out.processor()) != effects_terms(column)["img.px"]
