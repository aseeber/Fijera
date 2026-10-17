"""`ij.plugin.StackPlotter` and `Image ▸ Stacks ▸ Tools  ▸ Plot XY Profile`.

THE EVIDENCE
============
Two tables, taken by two methods.

`docs/wayfinder/stack-plotter-reference.tsv` — ij1 1.54p answering for itself under `jjs`
with no Fiji running, built by `tools/stack_plotter_reference.js` and diffed by
`tools/stack_plotter_survey.py --compare`. It is the first reference in this tree that
drives an `ImagePlus.show()`: `Interpreter.setBatchMode(true)` sends it into the batch image
table instead of a `StackWindow`, which is what lets the output plots be read back as
pixels with no window on anybody's screen.

`docs/wayfinder/command-effects.tsv:203` — the same row driven by a **running** Fiji on
ADR 0014's two specimens, recorded long before this ticket. Its `img.w=696; img.h=405` is
the plot geometry, and §5 reproduces it from a JVM that never drew a window.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Plot XY Profile` is a **`NeedsMechanism`** row on `ij.gui.ProfilePlot` — the third class to
name that mechanism, after `gel_analyzer` (#290) and `profiler` (#325) — and the refusal is
at `StackPlotter.java:65`, the second statement of the loop. The first statement is
`imp.setPosition(...)`, so the row has moved the user's image before it stops, and §4 is
that measurement rather than a sentence.

WHAT IS NOT TESTED HERE
=======================
The plot pixels, the output window and `ProfilePlot`'s own arithmetic. All three are below
the refusal; the reference records them (groups `run` and `ylimits`, 350 of its 671 cells)
for whoever pays the mechanism, and `--compare` gates them.
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import stack_plotter_survey as sv  # noqa: E402

from pyfiji.ij1 import (  # noqa: E402
    executer, macro, profile_plot, shortfall, stack_plotter, window_manager,
)
from pyfiji.ij1.ij import IJ  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SP_JAVA = IJ1 / "plugin" / "StackPlotter.java"
IMP_JAVA = IJ1 / "ImagePlus.java"
IJ_JAVA = IJ1 / "IJ.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"

#: `IJ_Props.txt:178`, key `tools_08`. **No trailing space on the label**; the submenu it
#: hangs under has one — `Image > Stacks > Tools ` — which is the props file's own spelling
#: and `docs/wayfinder/command-inventory.tsv:368` is where the pair is read off.
LABEL = "Plot XY Profile"

#: `docs/wayfinder/command-effects.tsv:203`, the plot's own size on both of ADR 0014's
#: specimens. Written out here so §5 compares two independent readings rather than one value
#: fetched twice, and re-derived from the table itself in
#: `test_the_plot_size_is_still_what_command_effects_records`.
RUNNING_FIJI_PLOT = ("696", "405")


def java(path: pathlib.Path, first: int, last: int) -> str:
    """Lines `first..last` of an ij1 source file, 1-based and inclusive."""
    lines = io.open(path, encoding="utf-8", newline="").read().split("\n")
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


@pytest.fixture(autouse=True)
def _clean():
    """The globals a drive here can move, restored.

    `macro.reset_abort` is the one that matters and it is **sticky**: both error arms pass a
    title, so `IJ.error` reaches `Macro.abort()` (`IJ.java:852`) and nothing clears the flag.
    A test that left it set would make every later `macro.aborted()` read true for a reason
    two files away — which is exactly what §3 is about, so leaving it would also hide it.
    """
    macro.reset_abort()
    profile_plot.reset()
    before = len(IJ.logs)
    yield
    macro.reset_abort()
    profile_plot.reset()
    IJ.last_error_message = None
    window_manager.WindowManager.set_temp_current_image(None)
    del IJ.logs[before:]


def drive(imp):
    """`run("")` through the door `IJ.getImage` reads, and what it left behind.

    Returns `(plugin, refusal)` where `refusal` is the `NotTranscribed` the loop raised, or
    `None` when the row took one of the two error exits.
    """
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = stack_plotter.StackPlotter()
    try:
        plugin.run("")
    except shortfall.NotTranscribed as exc:
        return plugin, exc
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
    return plugin, None


# ===========================================================================
# 1. The table itself
# ===========================================================================

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """Eleven env cells, and every one is a way the measurement could have been this
    machine's instead of ij1's.

    `batch.mode` is here and is in no earlier reference of this shape, because no earlier
    one turned it on. `false` at the end says the oracle put it back — a run that left it on
    would make the *next* instrument in a shared JVM silently stop showing windows, which is
    a hazard that looks like success.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.loaded"] == "false"          # #89 — no IJ_Prefs.txt was read
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"           # no Fiji, no window, no lock
    assert env["windows.open"] == "0"
    assert env["batch.mode"] == "false"
    assert env["thread"] == "Run$_stack_plotter"
    assert env["rows.threw"] == "0"
    assert env["rows.raised"] == "0"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """The census, read off the table rather than off a sentence."""
    assert len(reference) == int(env["rows"]) == 671
    assert int(env["rows.ok"]) == 46
    assert int(env["specimens"]) == len(sv.SPECIMENS) == 10
    assert int(env["guardSpecimens"]) == 2
    assert int(env["walkSpecimens"]) == 7
    assert int(env["plotSpecimens"]) == 8
    groups: dict[str, int] = {}
    for row in reference:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"statics": 6, "dims": 120, "extent": 80, "guard": 24,
                      "walk": 91, "ylimits": 156, "run": 194}


def test_every_ungated_cell_of_the_reference_agrees(reference):
    """`--compare`'s own exit status, as a test — and the gate is two groups, not a list.

    321 of 671 cells compared and 350 gated, both keyed on one statement: `:65` is the
    refusal and `run` and `ylimits` are wholly below it. §6 of the rows doc argues why that
    is a boundary rather than an exemption.
    """
    assert sv.compare() == 0
    assert set(sv.GATED) == {"run", "ylimits"}
    gated = sum(1 for r in reference if r["group"] in sv.GATED)
    assert gated == 350
    assert len(reference) - gated == 321


# ===========================================================================
# 2. The row is a mechanism gap, and it is the third class on this mechanism
# ===========================================================================

def test_the_row_is_a_mechanism_gap_and_the_props_file_keys_it():
    """`MENU_GAPS` and no `MENU_ROWS` — `executer._register_module`'s invariant."""
    props = io.open(PROPS, encoding="utf-8", newline="").read()
    assert 'tools_08="Plot XY Profile",ij.plugin.StackPlotter' in props
    assert set(stack_plotter.MENU_GAPS) == {LABEL}
    assert not hasattr(stack_plotter, "MENU_ROWS")
    assert not hasattr(stack_plotter, "MENU_COMMAND")
    outcome, detail = executer.COMMANDS[LABEL]
    assert outcome is executer.NeedsMechanism
    assert detail == stack_plotter.NOT_TRANSCRIBED_SENTENCE


def test_the_sentence_leads_with_the_mechanism_the_queue_matches_on():
    """`command_survey.MECHANISM_NAMES` matches on the name, so the name goes first.

    And the sentence is this row's rather than a copy of `profiler`'s: what it adds is the
    `setPosition` one statement above, which is §4.

    **The leading name moved with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and
    the clause that made this sentence its own is what moved it. `ij.gui.ProfilePlot`'s
    constructor landed, so the loop at `:57-69` -- the thing this row stopped *inside* -- now
    runs to its end on both specimens, and the wall is `:77`'s `plot.getSize()` one statement
    past it. The `setPosition` clause stays because it is still true and is still what a
    reader of this row needs: the image has been moved before anything raises. So §4's
    finding survives its own mechanism being paid, which is the strongest form it has had.
    """
    sentence = stack_plotter.NOT_TRANSCRIBED_SENTENCE
    assert sentence.startswith("ij.gui.Plot,")
    assert "StackPlotter.run:77" in sentence
    assert "imp.setPosition" in sentence


def test_this_mechanism_already_had_two_classes_so_the_row_costs_the_vocabulary_nothing():
    """The claim the module docstring makes, derived rather than asserted.

    A row whose sentence named a mechanism `MECHANISM_NAMES` had not got would make
    `tools/command_survey.py --check` red; this one names the entry #290 added.

    ~~**Five labels over five sentences, and the rows doc says both.**~~ **Two over two since
    [#509](https://github.com/aseeber/PyFiji/issues/509)**, which took `Analyze ▸ Gels`' three
    out without paying this mechanism at all: `GelAnalyzer.java:124-127` returns on the
    no-first-lane guard above every arm that would construct a `ProfilePlot`, so #290 had
    filed three rows behind a class none of them reaches. The labels and the sentences are
    still counted separately — #431 got exactly this pair wrong by treating the smaller as the
    larger — and the document still reads them off this test rather than off a comment.

    **The count stayed honest through a departure because it is derived**, which is the
    property that matters here: nothing in this test names the three that left, so the set
    below shrank by re-deriving rather than by being edited down to fit.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import command_survey  # noqa: E402

    names = [name for name, _pattern in command_survey.MECHANISM_NAMES]
    # ~~**Two over two since #509.**~~ **ONE over one since
    # [#570](https://github.com/aseeber/PyFiji/issues/570), and the name is `ij.gui.Plot`**
    # -- `ij.gui.ProfilePlot` is not in the vocabulary at all any more. It retired with its
    # class **half built**: the constructor and both area arms landed, the three line arms
    # did not, and both of its labels stopped waiting on it anyway -- one by running and this
    # one by re-pointing one statement further down. The derivation is what makes that
    # readable here: the expression that shrank from five to two now answers under a
    # different key rather than being edited to fit.
    assert "ij.gui.ProfilePlot" not in names, (
        "#570 retired it by building the class; this row re-filed onto ij.gui.Plot")
    assert "ij.gui.Plot" in names
    live = {label: detail for label, (outcome, detail) in executer.COMMANDS.items()
            if outcome is executer.NeedsMechanism
            and "ij.gui.Plot, which" in str(detail)}
    assert LABEL in live
    # This row and `Plot Z-axis Profile`, which has named `ij.gui.Plot` since #508 and whose
    # own sentence got strictly smaller on the same commit: `:105`'s constructor and `:131`'s
    # getDrawingFrame both run now, and what is left is `setStyle` and a dotted line.
    assert set(live) == {LABEL, "Plot Z-axis Profile"}
    assert len(set(live.values())) == 2, "two labels, two sentences — not a shared one"


# ===========================================================================
# 3. The two exits PyFiji builds, and both of them abort a macro
# ===========================================================================

def test_the_no_selection_arm_errors_and_aborts():
    """`:24-27`, driven end to end. The title is what makes it an abort.

    `IJ.error(String,String)` sets `abortMacro = title!=null` (`IJ.java:843`) and calls
    `Macro.abort()` at `:852`. Both of this row's calls pass `"Stack Plotter"`, so a macro
    that asks for a plot of an unselected stack **stops** — it does not get a message and
    carry on. Measured as the reference's `guard`/`macro.abort` cell on both arms.
    """
    imp = sv._image("noroi")
    plugin, refusal = drive(imp)
    assert refusal is None
    assert IJ.get_error_message() == stack_plotter.NO_SELECTION
    assert macro.aborted() is True
    assert (plugin.channel, plugin.slice, plugin.frame, plugin.frames) == (1, 1, 1, 1)
    assert imp.position == (1, 1, 1)


def test_the_not_a_stack_arm_errors_and_aborts():
    """`:30-33`, and `getNDimensions()` is what decides it — not the stack size.

    A 1×1×1 image answers 2 and leaves here. So does a 5-D array whose every axis is 1,
    which is `ImagePlus.java:1301-1308` counting only the axes longer than one.
    """
    imp = sv._image("plane")
    plugin, refusal = drive(imp)
    assert refusal is None
    assert IJ.get_error_message() == stack_plotter.NOT_A_STACK
    assert macro.aborted() is True
    assert imp.n_dimensions() == 2
    assert (plugin.channel, plugin.slice, plugin.frame, plugin.frames) == (1, 1, 1, 1)


def test_the_selection_test_is_not_null_and_not_the_message_it_prints():
    """`:24` is `imp.getRoi() == null` and the message says *line or rectangular*.

    Nothing in this method narrows it: a point, a polygon or a freehand selection all pass
    `:24` and are `ProfilePlot`'s problem two dozen statements later. Asserted against the
    source text, because the narrowing that is missing cannot be measured by its absence.
    """
    assert "if (imp.getRoi() == null) {" in java(SP_JAVA, 24, 24)
    assert "Line or rectangular selection required" in java(SP_JAVA, 25, 25)
    assert stack_plotter.NO_SELECTION == "Line or rectangular selection required"


# ===========================================================================
# 4. The refusal is one statement below a write to the user's image
# ===========================================================================

def test_the_loops_first_statement_moves_the_image_and_the_second_refuses():
    """`:58-63` then `:65`, in that order — the order is the finding."""
    body = java(SP_JAVA, 57, 66)
    assert "imp.setPosition(i+1)" in body
    assert "imp.setPosition(channel,slice,i+1)" in body
    assert "imp.setPosition(channel,i+1,frame)" in body
    assert body.index("setPosition") < body.index("new ProfilePlot(imp)")


def test_a_pyfiji_click_leaves_the_image_where_the_first_iteration_put_it():
    """The divergence, measured on three specimens, and it is not a bug in the port.

    ij1 restores the entry position at `:87-88` — **below** `output.show()`, with no
    `try`/`finally` in the method — so every exit between `:58` and `:87` leaves the image
    on the last position the loop set. PyFiji's exit is `:65` on the first iteration.

    `st8` is the case that makes the shape clear rather than the size: its entry position
    *is* `i=0`'s position, so a click there moves nothing at all, and the divergence is a
    property of where the row stops and not of the fact that it stops.
    """
    for name, entry, left in (("st8", (1, 1, 1), (1, 1, 1)),
                              ("mid", (1, 4, 1), (1, 1, 1)),
                              ("deep", (1, 7, 2), (1, 7, 1)),
                              ("cz", (2, 3, 1), (2, 1, 1))):
        imp = sv._image(name)
        assert imp.position == entry
        _plugin, refusal = drive(imp)
        assert refusal is not None
        assert imp.position == left, name


def test_ij1_puts_every_one_of_those_positions_back(reference):
    """And the reference says so: `run`/`imp.position` is the entry triple on all eight.

    The two halves of §4 are one table apart — this row of the reference and the assertion
    above — which is what makes the divergence a measurement rather than a reading of the
    port's own code.
    """
    entries = {name: ",".join(str(v) for v in spec[8])
               for name, spec in sv.SPECIMENS.items()}
    seen = 0
    for row in reference:
        if row["group"] == "run" and row["field"] == "imp.position":
            assert row["value"] == entries[row["specimen"]], row["specimen"]
            seen += 1
    assert seen == 8


def test_the_restore_is_below_the_show_and_there_is_no_finally():
    """`:85-88`, and the absence is the point: nothing unwinds this method."""
    tail = java(SP_JAVA, 84, 90)
    assert tail.index("output.show()") < tail.index("imp.setPosition(slice)")
    assert "finally" not in java(SP_JAVA, 21, 91)
    assert "try" not in java(SP_JAVA, 21, 91)


# ===========================================================================
# 5. The dispatch: four arms, and only one of them plots over slices
# ===========================================================================

def test_the_special_case_at_45_is_the_only_way_plot_frames_goes_false(reference):
    """`dim==4 && length==1`, over four hyperstack specimens.

    A four-dimensional image with **one frame** is replotted over its slices; every other
    `dim>3` image is plotted over its frames whether it has more than one or not. `dim==5`
    never reaches the test, which is why `czt` — 2×3×4 — and `cz` — 3×4×1 — take different
    arms for a reason that has nothing to do with how many frames `czt` has.
    """
    extent = {(r["specimen"], r["field"]): r["value"]
              for r in reference if r["group"] == "extent"}
    assert extent[("cz", "plotFrames")] == "false"
    assert extent[("cz", "length")] == "4"          # getNSlices, not getNFrames
    for name in ("zt", "czt", "deep"):
        assert extent[(name, "plotFrames")] == "true", name
    assert extent[("czt", "dim")] == "5"
    assert extent[("cz", "dim")] == extent[("zt", "dim")] == "4"


def test_plot_extent_answers_what_ij1_answers_on_every_specimen(reference):
    """The port's own dispatch against the oracle's restatement, all ten specimens.

    `plot_extent` is a seam and not a transcription of any ij1 method — `run:29-50` has no
    name in Java — so this is the assertion that moving those five statements changed none
    of them.
    """
    want = {}
    for r in reference:
        if r["group"] == "extent":
            want.setdefault(r["specimen"], {})[r["field"]] = r["value"]
    for name, fields in want.items():
        imp = sv._image(name)
        plugin = stack_plotter.StackPlotter()
        if imp.roi is None:
            assert fields["guard"] == "noRoi"
            continue
        dim, length, plot_frames = plugin.plot_extent(imp)
        assert str(dim) == fields["dim"], name
        if dim < 3:
            assert fields["guard"] == "notStack"
            continue
        assert str(length) == fields["length"], name
        assert str(plot_frames).lower() == fields["plotFrames"], name
        assert str(plugin.channel) == fields["channel"], name
        assert str(plugin.slice) == fields["slice"], name
        assert str(plugin.frame) == fields["frame"], name
        assert str(plugin.frames) == fields["frames"], name


def test_the_chained_assignment_at_44_writes_both_halves():
    """`length = frames = imp.getNFrames()` — and `frames` is read once, at `:45`.

    A transcription that dropped it would be right about every observable this row produces
    and wrong about the object it leaves behind, which the reference's `guard` and `run`
    groups both read.
    """
    assert "length = frames = imp.getNFrames();" in java(SP_JAVA, 44, 44)
    imp = sv._image("czt")
    plugin = stack_plotter.StackPlotter()
    _dim, length, _pf = plugin.plot_extent(imp)
    assert plugin.frames == length == 4
    # `cz` is where the two part: `:47` reassigns `length` and leaves `frames` at 1.
    imp = sv._image("cz")
    plugin = stack_plotter.StackPlotter()
    _dim, length, _pf = plugin.plot_extent(imp)
    assert (plugin.frames, length) == (1, 4)


def test_the_plot_size_is_still_what_command_effects_records():
    """`docs/wayfinder/command-effects.tsv:203` on a running Fiji, and the oracle's `run`
    group with no window at all, agree on 696x405.

    That is the reading this reference buys: the plot the row builds is the same image
    whether a `PlotWindow` is wrapped around it or the batch table holds it.
    """
    rows = io.open(EFFECTS, encoding="utf-8", newline="").read().split("\n")
    line = next(r for r in rows if r.startswith("Plot XY Profile\t"))
    assert "img.w=696" in line and "img.h=405" in line
    reference_rows = sv.read_reference()
    sizes = {(r["field"], r["value"]) for r in reference_rows if r["group"] == "run"
             and r["field"] in ("out.w", "out.h")}
    assert sizes == {("out.w", RUNNING_FIJI_PLOT[0]), ("out.h", RUNNING_FIJI_PLOT[1])}


# ===========================================================================
# 6. `getImageStackSize`, `getStackSize`, and the field PyFiji has not got
# ===========================================================================

def test_the_row_calls_the_one_of_the_two_stack_sizes_that_ignores_one_slice_stack():
    """`:37` is `getImageStackSize()`, and `:50` reaches `getStackSize()` through
    `getCurrentSlice()`. Two methods, one row, and they differ by one field."""
    assert "length = imp.getImageStackSize();" in java(SP_JAVA, 37, 37)
    assert "slice = imp.getCurrentSlice();" in java(SP_JAVA, 50, 50)
    assert "if (stack==null || oneSliceStack)" in java(IMP_JAVA, 1239, 1239)
    assert "if (stack==null)" in java(IMP_JAVA, 1250, 1250)


def test_pyfijis_two_stack_sizes_are_one_answer_on_every_specimen(reference):
    """ADR 0007 leaves the count to the shape, so there is no `oneSliceStack` to differ by.

    The reference measured `false` for the field on all ten specimens, which is the claim
    `image_plus.image_stack_size`'s docstring makes: the difference is not merely unbuilt,
    it is unreachable from this row, because the one image where ij1's two methods disagree
    answers 2 to `getNDimensions()` and leaves at `:32`.
    """
    measured = {(r["specimen"], r["field"]): r["value"]
                for r in reference if r["group"] == "dims"}
    for name in sv.SPECIMENS:
        assert measured[(name, "oneSliceStack")] == "false", name
        imp = sv._image(name)
        assert imp.image_stack_size() == imp.stack_size()
        assert str(imp.image_stack_size()) == measured[(name, "imageStackSize")], name
        assert str(imp.stack_size()) == measured[(name, "stackSize")], name


# ===========================================================================
# 7. What the reference records and nothing here can yet answer
# ===========================================================================

def test_the_y_axis_of_every_plot_this_row_draws_contains_zero(reference):
    """`:55-56` declare `ymin`/`ymax` as `0` and `:67-68` move them only by `<` and `>`.

    So the accumulator can lower `ymin` and raise `ymax` and can do nothing else, and a
    stack whose profiles never come near zero gets a y-axis that starts there anyway.
    `st16` is the extreme: 60766.5 to 61306.5 of data on an axis from 0 to 61306.5, which is
    the whole signal in the top 0.9% of the plot.

    Gated in `--compare` — these are `ProfilePlot`'s numbers — so this asserts the recorded
    reference, which is what the mechanism will be graded against.
    """
    assert "double ymin = 0;" in java(SP_JAVA, 55, 55)
    assert "double ymax = 0;" in java(SP_JAVA, 56, 56)
    ylimits: dict[str, dict[str, str]] = {}
    for r in reference:
        if r["group"] == "ylimits":
            ylimits.setdefault(r["specimen"], {})[r["field"]] = r["value"]
    assert len(ylimits) == 8
    for name, fields in ylimits.items():
        assert fields["ymin"] == "0.0", name
        assert float(fields["dataMin"]) > 0.0, name
        assert fields["zeroAnchored"] == "true", name
        assert fields["ymax"] == fields["dataMax"], name
    assert float(ylimits["st16"]["dataMin"]) > 60000.0


def test_the_output_is_positioned_with_an_index_from_a_different_axis(reference):
    """`:86` is `output.setSlice(slice)` and on the `dim>3` arm `slice` is `imp.getSlice()`.

    That is a **z** index handed to a stack whose slices are **frames**. `deep` is nine
    slices and two frames, so `setSlice(7)` is refused by `ImagePlus.java:1971`'s range
    guard and the output opens on 1; `zt` and `czt` are in range by arithmetic accident and
    open on a plot that has nothing to do with the slice they name.

    Recorded rather than fixed: the whole statement is below the refusal.
    """
    assert "output.setSlice(slice);" in java(SP_JAVA, 86, 86)
    run = {(r["specimen"], r["field"]): r["value"]
           for r in reference if r["group"] == "run"}
    assert run[("deep", "out.stackSize")] == "2"
    assert run[("deep", "slice")] == "7"              # the index :86 was handed
    assert run[("deep", "out.currentSlice")] == "1"   # and the one it kept
    for name in ("zt", "czt"):
        assert run[(name, "out.currentSlice")] == run[(name, "slice")], name


def test_the_dead_null_test_at_66_is_named_rather_than_transcribed():
    """`if (pPlot[i] == null) return;` cannot fire — `new` does not return null in Java.

    Named in the module docstring rather than reproduced, because Python has no expression
    that reproduces a branch nothing can take. Asserted here so the naming cannot drift from
    the line it names.
    """
    assert "if (pPlot[i] == null) return;" in java(SP_JAVA, 66, 66)
    assert "`:66`'s `if (pPlot[i] == null) return;`" in stack_plotter.__doc__


def test_the_class_keeps_nothing_between_clicks():
    """Four `private int`s, no static — which is rare enough in ij1 to be worth asserting.

    The only state a second click inherits is `ProfilePlot`'s pair, and those belong to
    `Edit ▸ Options ▸ Plots...`: `:71-74` reads them, `:74` overwrites them and `:90` puts
    them back. A PyFiji click never reaches any of the three.
    """
    declarations = java(SP_JAVA, 16, 19)
    assert declarations.count("private int") == 4
    assert "static" not in java(SP_JAVA, 14, 20)
    fresh = stack_plotter.StackPlotter()
    assert (fresh.channel, fresh.slice, fresh.frame, fresh.frames) == (1, 1, 1, 1)
    imp = sv._image("mid")
    drive(imp)
    assert profile_plot.get_fixed_min() == 0.0
    assert profile_plot.get_fixed_max() == 0.0
