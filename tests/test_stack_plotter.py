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
~~`Plot XY Profile` is a **`NeedsMechanism`** row on `ij.gui.ProfilePlot` — the third class
to name that mechanism, after `gel_analyzer` (#290) and `profiler` (#325) — and the refusal
is at `StackPlotter.java:65`, the second statement of the loop.~~

**The row runs** as of [#579](https://github.com/aseeber/PyFiji/issues/579), and what this
file is now about is the **price** of the three names it refused under. §2 is the table:
`ij.gui.ProfilePlot` (337 lines), then `ij.gui.Plot` (4,440), and what it wanted was
`Plot.getSize` — `Plot.java:457-461`, five lines of which four are statements. A refusal
names a class and has no field for how much of it a row wants, so §2 asserts the method's
extent against ij1's own braces rather than against anybody's sentence.

§4 is the other half: the `setPosition` divergence #389 measured closed **by the row
finishing**, with nothing in `StackPlotter.run` changed.

WHAT IS NOT TESTED HERE
=======================
~~The plot pixels, the output window and `ProfilePlot`'s own arithmetic. All three are below
the refusal; the reference records them (groups `run` and `ylimits`, 350 of its 671 cells)
for whoever pays the mechanism, and `--compare` gates them.~~ Two of the three are tested:
`GATED` is empty, all 671 cells are compared, and §9 adds the running Fiji's own digest of
the whole output stack on both ADR 0014 specimens.

The **window** is still not. `command-effects.tsv:203`'s `img.win=1576,153,722,487` came off
a running Fiji and re-taking it needs the `desktop` lock; what is here is the image inside
it. And `ProfilePlot`'s three **line** arms are still absent — reachable now from inside a
row that otherwise completes, because `:24` tests *not null*.
"""
from __future__ import annotations

import hashlib
import io
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import stack_plotter_survey as sv  # noqa: E402
import surface_plotter_survey as sp  # noqa: E402

from pyfiji.ij1 import (  # noqa: E402
    executer, image_plus, image_stack, macro, plot_window, profile_plot, shortfall,
    stack_plotter, window_manager,
)
from pyfiji.ij1 import roi as roi_module  # noqa: E402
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

    **`image_plus.show_listener` is installed here as of
    [#579](https://github.com/aseeber/PyFiji/issues/579)**, because the row now reaches
    `output.show()` and that method has no headless arm outside batch mode — it raises a
    `RuntimeError` naming the seam rather than guessing one. `tests/test_plot.py`'s fixture
    is the shape and the reason is the same: this file asserts an image, and the stand-in is
    `command_survey._Window` without the geometry.

    **The oracle's side of the same statement is batch mode**, not a listener:
    `stack_plotter_survey._drive_run` sets `macro.batch_mode` because
    `tools/stack_plotter_reference.js` set `Interpreter.setBatchMode(true)`, and the two
    arms of `ImagePlus.show` are what the pair is measuring across. A click takes the arm
    this fixture installs; the reference took the other one; the plots are identical and
    `test_the_plot_size_is_still_what_command_effects_records` is where that is asserted.

    `plot_window.reset()` is in here for #222's reason and it is **load-bearing for §9**:
    `PlotWindow.noTicks` is a leaked static, the committed cell was taken with it set, and a
    test that left it set would silently hand the next file a different plot.
    """
    macro.reset_abort()
    profile_plot.reset()
    plot_window.reset()
    previous = image_plus.show_listener

    def show(imp):
        window_manager.WindowManager.add_image(imp)       # ImageWindow.java:103
        window_manager.WindowManager.set_current_image(imp)
        return object()

    image_plus.show_listener = show
    before = len(IJ.logs)
    yield
    image_plus.show_listener = previous
    macro.reset_abort()
    macro.batch_mode = False
    profile_plot.reset()
    plot_window.reset()
    IJ.last_error_message = None
    window_manager.WindowManager.set_temp_current_image(None)
    for imp in list(window_manager.WindowManager.images):
        window_manager.WindowManager.remove_image(imp)
    window_manager.WindowManager.set_current_image(None)
    del IJ.logs[before:]


def drive(imp):
    """`run("")` through the door `IJ.getImage` reads, and what it left behind.

    Returns `(plugin, refusal)` where `refusal` is the `NotTranscribed` a **line** selection
    would raise — `:24` tests *not null*, `ProfilePlot.java:56` admits any line, and
    `:72-79`'s dispatch is `profile_plot.NOT_TRANSCRIBED["line"]` — or `None`, which is
    every drive in this file, because every specimen carries a rectangle or no selection at
    all. The `except` is kept rather than deleted: that arm is reachable from a user's click
    inside a row that otherwise completes, and a helper that could not report it would turn
    a named refusal into an error.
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


def test_every_cell_of_the_reference_agrees_and_nothing_is_gated(reference):
    """`--compare`'s own exit status, as a test — and **the gate is empty**.

    ~~321 of 671 cells compared and 350 gated.~~ 671 compared, 671 agree, 0 gated. The two
    gates were keyed on a *group* rather than on a field because one statement — `:65`'s
    `new ProfilePlot(imp)` — stopped both groups entirely, so the ticket that paid it
    emptied the table in one move. A per-field gate would have had twelve entries to retire
    one at a time and no way to say they were one absence.

    **The 350 were recorded three tickets before this port could answer them.** #389 took
    them because the drive that produced the graded groups produced them anyway, and
    nothing in `ij1/stack_plotter.py` or `ij1/plot.py` was written against them. They came
    out right on the first comparison, which is what makes this a prediction and not a fit.
    """
    assert sv.compare() == 0
    assert sv.GATED == {}
    assert sum(1 for r in reference if r["group"] in sv.GATED) == 0
    assert len(reference) == 671
    # The 350 that were gated, named by their groups rather than by a number, so this line
    # says *which* cells stopped being an absence.
    assert sum(1 for r in reference if r["group"] in ("run", "ylimits")) == 350


# ===========================================================================
# 2. The row runs, and the mechanism it named for three tickets was five lines
# ===========================================================================

def test_the_row_is_a_built_row_and_the_props_file_keys_it():
    """`MENU_ROWS` and **no `MENU_GAPS`** — `executer._register_module`'s invariant read
    from the side where the gap dictionary empties.

    #141's rule is what moved: *a label in `MENU_ROWS` with a reachable `NotTranscribed` is
    a row whose measured arm runs*. This row has no reachable `NotTranscribed` at all on a
    rectangle, which is what both committed specimens carry.
    """
    props = io.open(PROPS, encoding="utf-8", newline="").read()
    assert 'tools_08="Plot XY Profile",ij.plugin.StackPlotter' in props
    assert set(stack_plotter.MENU_ROWS) == {LABEL}
    assert stack_plotter.MENU_ROWS[LABEL] == ""      # IJ_Props.txt sends no argument
    assert stack_plotter.MENU_COMMAND is stack_plotter.StackPlotter
    assert not hasattr(stack_plotter, "MENU_GAPS")
    assert not hasattr(stack_plotter, "NOT_TRANSCRIBED_SENTENCE")
    outcome, detail = executer.COMMANDS[LABEL]
    assert outcome is stack_plotter.StackPlotter
    assert detail == ""


def test_the_mechanism_this_row_named_for_three_tickets_was_five_lines_of_java():
    """**The finding, and it is a class rather than an incident.**

    A `MECHANISM_NAMES` entry records *which* class a row waits on and has no way to record
    *how much* of it. This row's refusal named

        #290   ij.gui.ProfilePlot    the class, 337 lines
        #570   ij.gui.Plot           the class, 4,440 lines
        #579   Plot.getSize          **five lines**, four of them statements

    and the last of the three is what the row actually wanted, plus `getProcessor`, which
    #570 had already built. Everything else `:71-91` asks for was in the tree.

    Asserted against ij1's own source rather than against a sentence: the method's extent is
    walked from its declaration to its closing brace, so this line goes red if a later
    1.54p ever grows it.

    **The span in the refusal was wrong too, and nothing could read it.** The sentence said
    `getSize:457-468`; `:462-470` is `setFrameSize`'s javadoc. `range_citations`' METHOD
    clause wants a dotted name immediately beside the span and `getSize:` is bare, so the
    citation lived in that tool's *"carry no claim any clause can read"* majority for three
    tickets. [#579](https://github.com/aseeber/PyFiji/issues/579)'s own body repeats it.
    """
    plot_java = io.open(IJ1 / "gui" / "Plot.java",
                        encoding="utf-8", newline="").read().split("\n")
    first = next(i for i, line in enumerate(plot_java, 1)
                 if line.strip() == "public Dimension getSize() {")
    assert first == 457
    depth, last = 0, None
    for i in range(first, len(plot_java) + 1):
        depth += plot_java[i - 1].count("{") - plot_java[i - 1].count("}")
        if depth == 0:
            last = i
            break
    assert last == 461, "getSize is :457-461 and the refusal said :457-468"
    # `:462-470` is **`setFrameSize`'s javadoc** and `:471` is its declaration, so the
    # refusal's span ran seven lines into a comment about a different method.
    assert "Sets the plot frame size" in "\n".join(plot_java[461:470])
    assert plot_java[470].strip() == "public void setFrameSize(int width, int height) {"
    body = [line.strip() for line in plot_java[first:last - 1] if line.strip()]
    assert body == ["if (ip == null)", "getBlankProcessor();",
                    "return new Dimension(ip.getWidth(), ip.getHeight());"]


def test_the_vocabulary_kept_the_name_for_one_ticket_and_then_lost_it():
    """~~`ij.gui.Plot` stays in `MECHANISM_NAMES` and loses one of its two labels.~~

    ~~Five labels over five sentences~~, ~~two over two~~, ~~**one over one**~~ — **none, as
    of [#587](https://github.com/aseeber/PyFiji/issues/587)**, and the derivation is what
    makes that readable: nothing here names the labels that left, so the set shrinks by
    re-deriving rather than by being edited down to fit. #431 got exactly this pair wrong by
    treating the smaller as the larger, and #447's correction was that a count of labels on
    a mechanism is read off `command_survey --pane mechanism`.

    ~~**The entry survives a landing that built 1,565 lines of its class**~~ — it survived
    that one and not the next. `Plot Z-axis Profile` waited on `setStyle`'s `"connected"`
    word turning the curve into `CONNECTED_CIRCLES`, which this file's own paragraph priced
    at *"about 230 statements of marker drawing"*; what the row reaches is the
    `CIRCLE`/`CONNECTED_CIRCLES` arms of `draw_shape` and `fill_shape`, **about fifteen**.
    The other seven shapes are still named.

    So the pattern survives the entry and must: `Curve Fitting...` is a live refusal that
    mentions `ij.gui.Plot` in passing and is filed on `a non-image top-level window`, which
    is why the entry was tightened to `ij\\.gui\\.Plot, which` in the first place. With the
    entry gone, a bare class name in that sentence has nothing to collide with — and the
    assertion below is that no live sentence uses the old entry's phrase at all.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import command_survey  # noqa: E402

    names = [name for name, _pattern in command_survey.MECHANISM_NAMES]
    assert "ij.gui.ProfilePlot" not in names, (
        "#570 retired it by building the class")
    assert "ij.gui.Plot" not in names, (
        "#587 retired it by building setStyle and the shape it selects")
    live = {label: detail for label, (outcome, detail) in executer.COMMANDS.items()
            if outcome is executer.NeedsMechanism
            and "ij.gui.Plot, which" in str(detail)}
    assert live == {}
    # **And no refusal in the registry names the class at all as of
    # [#588](https://github.com/aseeber/PyFiji/issues/588).** The one that did was
    # `Curve Fitting...`'s, whose sentence ended *"whose plot (:135-146) is an ij.gui.Plot
    # window of its own"* -- and that row runs, so the whole `MENU_GAPS` entry is gone. What
    # the class is still short of has not changed a line: `CurveFitter.getPlot` raises on
    # `Plot.setFrameSize`, `Plot.setLabel` and `Plot.addLabel` inside a module whose row
    # runs, which this query cannot see and is not meant to. A registry of refusals counts
    # **rows that stop**, and an absence behind a button is not one.
    mentions = {label for label, (outcome, detail) in executer.COMMANDS.items()
                if outcome is executer.NeedsMechanism and "ij.gui.Plot" in str(detail)}
    assert mentions == set()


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
# 4. The row walks the user's image, and now it puts it back
# ===========================================================================

def test_the_loops_first_statement_moves_the_image_and_the_second_builds_a_profile():
    """`:58-63` then `:65`, in that order — the order was the finding and is still true."""
    body = java(SP_JAVA, 57, 66)
    assert "imp.setPosition(i+1)" in body
    assert "imp.setPosition(channel,slice,i+1)" in body
    assert "imp.setPosition(channel,i+1,frame)" in body
    assert body.index("setPosition") < body.index("new ProfilePlot(imp)")


def test_the_divergence_closed_by_the_row_finishing_and_not_by_a_decision():
    """~~A PyFiji click leaves the image where the first iteration put it.~~ **It does not,
    on any of the four, and nothing in this method changed to make that so.**

    [#389](https://github.com/aseeber/PyFiji/issues/389) measured the port leaving `mid` at
    `(1,1,1)`, `deep` at `(1,7,1)` and `cz` at `(2,1,1)` — each one `i=0`'s position — and
    called it a property of *where the port stopped* rather than a bug. That reading is what
    this test now cashes: `:87-88` is unchanged, there is still no `finally` in the method,
    and the entry position comes back on all four because the row reaches `:87`.

    `st8` is still the case that makes the shape clear rather than the size: its entry
    position **is** `i=0`'s position, so it was green under the old reading and under this
    one, and it is the control that says the other three moved for a reason.

    ij1's own answer is `test_ij1_puts_every_one_of_those_positions_back`, which reads the
    `run` group — a group that was gated when these numbers were first written down.
    """
    for name, entry in (("st8", (1, 1, 1)), ("mid", (1, 4, 1)),
                        ("deep", (1, 7, 2)), ("cz", (2, 3, 1))):
        imp = sv._image(name)
        assert imp.position == entry
        _plugin, refusal = drive(imp)
        assert refusal is None, name
        assert imp.position == entry, name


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
# 7. What the reference records, and all of it is answered now
# ===========================================================================

def test_the_y_axis_of_every_plot_this_row_draws_contains_zero(reference):
    """`:55-56` declare `ymin`/`ymax` as `0` and `:67-68` move them only by `<` and `>`.

    So the accumulator can lower `ymin` and raise `ymax` and can do nothing else, and a
    stack whose profiles never come near zero gets a y-axis that starts there anyway.
    `st16` is the extreme: 60766.5 to 61306.5 of data on an axis from 0 to 61306.5, which is
    the whole signal in the top 0.9% of the plot.

    ~~Gated in `--compare`~~ — **compared**, 156 cells of it, so what this test adds to
    `--compare` is the *shape* of the agreement rather than the agreement: that `ymin` is
    `0.0` on every specimen, that no specimen's data reaches it, and that `zeroAnchored` is
    therefore true eight times out of eight. A port could agree cell for cell with a
    reference in which one specimen happened to contain zero and nobody would notice the
    seed had stopped mattering.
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

    ~~Recorded rather than fixed: the whole statement is below the refusal.~~
    **Reproduced rather than fixed**, which is the stronger form of the same decision: the
    port hands `setSlice` the same out-of-range index and `image_plus.set_slice`'s own
    range guard rejects it, so `deep` opens on 1 here for the reason it opens on 1 there.
    A port that had "corrected" `:86` to a frame index would have been right about what the
    author meant and wrong on this specimen, and `--compare` would have said so.
    """
    assert "output.setSlice(slice);" in java(SP_JAVA, 86, 86)
    run = {(r["specimen"], r["field"]): r["value"]
           for r in reference if r["group"] == "run"}
    assert run[("deep", "out.stackSize")] == "2"
    assert run[("deep", "slice")] == "7"              # the index :86 was handed
    assert run[("deep", "out.currentSlice")] == "1"   # and the one it kept
    for name in ("zt", "czt"):
        assert run[(name, "out.currentSlice")] == run[(name, "slice")], name
    # And the port's own answer for the one that matters, driven rather than read.
    imp = sv._image("deep")
    plugin, refusal = drive(imp)
    assert refusal is None
    out = window_manager.WindowManager.current_image
    assert (plugin.slice, out.stack_size(), out.current_slice) == (7, 2, 1)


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
    `Edit ▸ Options ▸ Plots...`: `:71-72` reads them, `:74` overwrites them and `:90` puts
    them back. ~~A PyFiji click never reaches any of the three.~~ **A click now makes all
    three**, so the `0.0` below has stopped being *the row never wrote them* and become
    *the row wrote them and gave them back* — and the second test is the one that matters,
    because it is the only save-and-restore pair in this method that survives every exit
    below it.

    The control is the other direction: a user's fixed axis has to come back **as it was**
    and not as zero, which `assert`ing zero on its own could never show.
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
    # `Edit ▸ Options ▸ Plots...` left a fixed axis behind; `:90` has to give it back.
    profile_plot.set_min_and_max(12.0, 34.0)
    drive(sv._image("mid"))
    assert (profile_plot.get_fixed_min(), profile_plot.get_fixed_max()) == (12.0, 34.0)


# ===========================================================================
# 8. `getSize` is not `getDrawingFrame`, and the refusal always said so
# ===========================================================================

def test_the_size_this_row_reads_is_the_image_and_not_the_data_box():
    """`:78` is `plot.getSize()` and the two rectangles differ by the margins.

    The refusal this row carried said *"the plot's own size including its margins, which is
    not `get_drawing_frame`'s rectangle"* for three tickets and nothing could check it,
    because both halves were absent. Both run now: 696x405 against 600x340, which is the
    four margins `make_margin_values` derives at the default 14 px font — 75 + 21 wide and
    17 + 48 tall.

    **And `getSize` draws nothing.** `:458-459` is `getBlankProcessor()`, not `draw()`, so
    the plot it is asked of still has `plot_drawn` false afterwards — which is why `:81`
    can build a *second* `Plot` from the same `ProfilePlot` and lose nothing.
    """
    imp = sv._image("st8")
    pp = profile_plot.ProfilePlot(imp)
    plot = pp.get_plot()
    assert plot.get_size() == (696, 405)
    assert plot.plot_drawn is False
    frame = plot.get_drawing_frame()
    assert (frame[2], frame[3]) == (600, 340)
    assert plot.left_margin + plot.right_margin == 696 - 600
    assert plot.top_margin + plot.bottom_margin == 405 - 340


# ===========================================================================
# 9. The committed cell, out of this port's arithmetic
# ===========================================================================

#: `tools/command_effects.js:482-497` — the one options string every row of
#: `command-effects.tsv` was driven with. This row reads none of it.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"


def adr0014_specimen(name):
    """ADR 0014's specimen, with the two preconditions this row reads.

    `tests/test_plot.py`'s `specimen`, repeated rather than imported: that file builds for
    `Analyze ▸ Plot Profile` and the two rows share a precondition and not a fixture, and a
    helper shared across test modules is how one row's specimen quietly becomes another's.
    The one-pixel edit at `(0, 1)` is `command_effects.js:2224-2227` arming `Undo`; it is
    outside `roi=32,32,16,16` on both specimens, so neither digest moves with it, and it is
    applied anyway because a specimen that drops a precondition on the argument that it does
    not matter has stopped being the cell's input.
    """
    planes = sp.specimen_pixels(name).copy()
    n, h, w = planes.shape
    image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
    was = int(planes[0, 1, 0])
    planes[0, 1, 0] = (was + 1) % (256 if name == "a" else 65536)
    imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    if name == "b":
        imp.set_display_range(60000, 65535)
    return imp


def effects_terms(column):
    """`command-effects.tsv:203`'s observation column, as a dict."""
    rows = io.open(EFFECTS, encoding="utf-8", newline="").read().split("\n")
    line = next(r for r in rows if r.startswith(LABEL + "\t"))
    header = io.open(EFFECTS, encoding="utf-8", newline="").read().split("\n")[0]
    cell = line.split("\t")[header.split("\t").index(column)]
    return {k.strip(): v.strip() for k, v in
            (p.split("=", 1) for p in cell.split(";") if "=" in p)}


def stack_digest(imp):
    """`command_effects.js:1212-1218`'s `stackDigest` — SHA-256 over every slice's own
    bytes, concatenated.

    **Not** `stack_plotter_survey._plot_digest`, which is the oracle's MD5 over four bytes
    per pixel. One 8-bit plot, two committed digests, no arithmetic relating them: the two
    instruments disagree on the hash, the stride and the byte order, so each is reproduced
    from the pixels rather than derived from the other.
    """
    md = hashlib.sha256()
    stack = image_stack.stack_of(imp)
    for i in range(1, stack.size() + 1):
        md.update(np.ascontiguousarray(stack.get_pixels(i)).tobytes())
    return md.hexdigest()[:8]


def labels_digest(imp):
    """`command_effects.js:1219-1225`'s `labelsDigest` — `"|" + getSliceLabel(i)` per
    slice, SHA-256, eight hex characters.

    Java prints a null label as the four characters `null`, so this cell is a digest of
    `"|null"` repeated once per slice and nothing else — which makes it a **slice count**
    and an assertion that `addSlice(ImageProcessor)` labelled none of them
    (`ImageStack.java:98-100`). It is the only term of this cell that can tell 17 plots
    from 16.
    """
    stack = image_stack.stack_of(imp)
    text = "".join("|" + ("null" if stack.get_slice_label(i) is None
                          else stack.get_slice_label(i))
                   for i in range(1, stack.size() + 1))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


@pytest.mark.parametrize("name,column,pixels,labels", [
    ("a", "after_a", "2b8ebc39", "fd546989"),
    ("b", "after_b", "25eeb370", "a1a43b6f"),
])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(name, column, pixels,
                                                                  labels):
    """**The headline.** `command-effects.tsv:203` recorded this row on a running Fiji long
    before any of these classes existed; this port computes it, both specimens, every term
    the cell carries.

    `plot_window.no_ticks = True` is a **precondition of the cell** and not a setting this
    test chose. `Edit ▸ Options ▸ Plots...` is `command-effects.tsv:137`, sixty-six rows
    above this one in the same JVM, and `Profiler.java:86`'s `getNextBoolean` discards its
    checkbox's default under macro options ([#144](
    https://github.com/aseeber/PyFiji/issues/144)) — so every macro-driven click in that
    file after `:137` draws a plot with no tick marks. The next test is the control.

    **`img.n` and `img.dims` are not in this cell and their absence is not an oversight**:
    the source stack is 17 planes and the output stack is 17 plots, and `img.dims` is
    `1,17,1` either way, so neither term moved. `img.labels` is what distinguishes them,
    and it is here.
    """
    plot_window.no_ticks = True                               # Profiler.java:86, via :137
    plot_window.interpolate = False                           # Profiler.java:96, same row
    imp = adr0014_specimen(name)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    out = window_manager.WindowManager.current_image
    driven = effects_terms(column)
    assert driven["img.px"] == stack_digest(out) == pixels
    assert driven["img.labels"] == labels_digest(out) == labels
    assert (out.width, out.height) == (int(driven["img.w"]),
                                       int(driven["img.h"])) == (696, 405)
    assert out.bit_depth() == int(driven["img.bd"]) == 8
    assert out.title == driven["img.title"] == stack_plotter.OUTPUT_TITLE
    # `img.roi=none; img.ovl=none; img.thr=none; img.fi=none` — the output carries none of
    # the source's four, because `:84` builds a new `ImagePlus` over the plot stack rather
    # than reusing anything of the image the row was clicked on.
    assert out.roi is None and driven["img.roi"] == "none"
    assert out.overlay is None and driven["img.ovl"] == "none"
    assert out.original_file_info() is None and driven["img.fi"] == "none"
    assert (out.display_range()[0], out.display_range()[1]) == (
        float(driven["img.dmin"]), float(driven["img.dmax"])) == (0.0, 255.0)
    # `titles=second|s.tif|Profile Plots; front=Profile Plots` — minus `second`, which is
    # this harness's other window and not this row's business.
    titles = [i.title for i in window_manager.WindowManager.images]
    assert titles == ["s.tif", stack_plotter.OUTPUT_TITLE]
    assert driven["front"] == stack_plotter.OUTPUT_TITLE


@pytest.mark.parametrize("name,committed", [("a", "2b8ebc39"), ("b", "25eeb370")])
def test_the_leaked_static_is_what_separates_the_cell_from_the_shipped_default(name,
                                                                               committed):
    """The control for the test above, on both specimens and in both directions.

    With `PlotWindow.noTicks` at its **declared** value the same specimen produces a
    different stack of plots. The shipped-default digest is not written down here and does
    not need to be: what the assertion needs is that the two differ and that only one of
    them is the committed cell.

    **And the other end of this pair is `tools/stack_plotter_survey.py --compare`**, which
    drives the whole row at the declared default and agrees with ij1's own `run` group on
    all 194 cells. So both readings are external measurements — a running Fiji with the
    static leaked, and ij1 under `jjs` without it — and this port sits between them. That
    is one better than `tests/test_plot.py` §1 manages for `Analyze ▸ Plot Profile`, where
    the control had to be re-measured on purpose.
    """
    plot_window.no_ticks = False
    imp = adr0014_specimen(name)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    shipped = stack_digest(window_manager.WindowManager.current_image)
    assert shipped != committed
    assert effects_terms("after_a" if name == "a" else "after_b")["img.px"] == committed
