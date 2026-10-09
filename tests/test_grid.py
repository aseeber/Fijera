"""`ij.plugin.Grid` and `Analyze ▸ Tools ▸ Grid...`.

THE EVIDENCE
============
Two tables, taken by two instruments that never met.

`docs/wayfinder/grid-reference.tsv` — ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/grid_reference.js` and diffed by
`tools/grid_survey.py --compare`.

`docs/wayfinder/command-effects.tsv:374` — the same row driven by a **running** Fiji on
ADR 0014's two specimens, recorded long before this ticket. Its `img.ovl` term is the only
thing that row moves, and §2 below reproduces both cells from a JVM that never drew
anything.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Grid...` is a **`NeedsMechanism`** row on `ij.gui.ShapeRoi`, and the refusal is at
`drawGrid:127` — one statement *above* the dialog the user would cancel it from. So PyFiji's
refusal is a smaller effect than ij1's at the same point, and the asymmetry is in the user's
favour twice over: ij1 has already replaced the overlay, and on one entry state it has
already destroyed it.

WHAT IS NOT TESTED HERE
=======================
`showDialog:184-192`'s cancel arm as a statement. `gd.wasCanceled()` is false under macro
options and true only behind a shown dialog, which is the `desktop` lock. What is tested is
the *precondition* the cancel reads — `imp.getOverlay()` and `gridOnEntry` after the arm
above it has run — which is what decides the branch a cancel would take.
"""
from __future__ import annotations

import io
import pathlib
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import command_survey as cs  # noqa: E402
import grid_survey as sv  # noqa: E402
import mechanism_reach as mr  # noqa: E402

from pyfiji.ij1 import (  # noqa: E402
    duplicator, executer, generic_dialog, grid, macro, overlay as overlay_module, prefs,
    roi as roi_module, shape_roi, shortfall, window_manager,
)

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
GRID_JAVA = IJ1 / "plugin" / "Grid.java"
OVERLAY_JAVA = IJ1 / "gui" / "Overlay.java"
SHAPEROI_JAVA = IJ1 / "gui" / "ShapeRoi.java"
TOOLS_JAVA = IJ1 / "util" / "Tools.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"

#: `IJ_Props.txt:366`, and **no trailing space**.
LABEL = "Grid..."
MENU_PATH = "Analyze > Tools > Grid..."

#: `docs/wayfinder/command-effects.tsv:374`, the `img.ovl` term on each specimen. Written out
#: here so that §2 compares two independent readings rather than one value fetched twice, and
#: re-derived from the table itself in `test_the_two_cells_are_still_what_command_effects_
#: records`. The running Fiji's spelling carries no ROI names; the `jjs` reference's does, so
#: the join is the type and the box.
CELL_A = "img.ovl=2;0:4,4,8,8;9:0,0,64,64"
CELL_B = "img.ovl=2;0:4,4,8,8;9:0,0,96,64"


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
    """The class's one static, the thread's name, the options table and the preference.

    `save_area_per_point` is a module global for the reason ij1's is a static, so a test that
    left it set would give the next one a `getSettings` ij1 would not have run.
    """
    name = threading.current_thread().name
    area = grid.save_area_per_point
    stored = prefs._session.pop(prefs.GRID_OPTIONS.name, None)
    try:
        yield
    finally:
        threading.current_thread().name = name
        macro.set_options(None)
        window_manager.WindowManager.set_temp_current_image(None)
        grid.save_area_per_point = area
        prefs._session.pop(prefs.GRID_OPTIONS.name, None)
        if stored is not None:
            prefs._session[prefs.GRID_OPTIONS.name] = stored


@pytest.fixture
def staged(request, tmp_path, sample_row_state):
    """One specimen's precondition, no row run — `tests/test_selection_rows.py`'s fixture.

    `cs.precondition` builds the image `command_effects.js` drove this row on, including the
    `ovl=1:4,4,8,8` the cell was recorded against, which is the entry state §3's finding is
    about: one ROI of the user's own, and `drawGrid`'s null arm would destroy it.
    """
    which = getattr(request, "param", "a")
    cs.precondition(which, tmp_path / which)
    return window_manager.WindowManager.current_image


def _drive_click(label):
    """One row, on the arm `command_effects.js` drove every row on.

    The thread name is what makes `Macro.getOptions()` answer at all (`Macro.java:86-95`),
    and the options string carries no key any of this dialog's six labels would match — so
    every `get_next_choice` and `get_next_number` reads its own field back.
    """
    threading.current_thread().name = "Run$_test_grid"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def cells(reference, group, specimen=None, state=None, door=None):
    """Every `field -> value` the reference recorded for one drive."""
    out = {}
    for row in reference:
        if row["group"] != group:
            continue
        if specimen is not None and row["specimen"] != specimen:
            continue
        if state is not None and row["state"] != state:
            continue
        if door is not None and row["door"] != door:
            continue
        out[row["field"]] = row["value"]
    return out


# ---------------------------------------------------------------------------
# 1. the row, the class it waited on, and the vocabulary it took with it
# ---------------------------------------------------------------------------

def test_the_row_runs_and_the_props_file_keys_it():
    """`MENU_ROWS` and no `MENU_GAPS` — `executer._register_module`'s invariant, swapped.

    The declaration a mechanism landing moves, and it is a swap rather than an addition
    because gaps and rows share one `claimed` dict: a module naming `Grid...` in both would
    collide with itself at import and raise `MisdeclaredRows`.
    """
    props = io.open(PROPS, encoding="utf-8", newline="").read()
    assert 'tools09="Grid...",ij.plugin.Grid' in props
    assert grid.MENU_ROWS == {LABEL: ""}
    assert grid.MENU_COMMAND is grid.Grid
    assert not hasattr(grid, "MENU_GAPS")
    assert not hasattr(grid, "NOT_TRANSCRIBED_SENTENCE")
    assert LABEL not in executer.MECHANISM_GAPS
    # `classify_row`'s whole `runs` branch, spelled out rather than called: that function
    # wants an inventory row and `cs.pyfiji_rows()` boots `prefs` itself, which this module
    # has already done at import. What it asks of a registered command is these two lines.
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is grid.Grid
    assert argument == ""
    assert factory.__name__ not in cs.REFUSALS
    assert cs.is_built(factory, LABEL)
    assert not LABEL.endswith(" "), "IJ_Props.txt:366 spells it without a trailing space"


def test_the_mechanism_name_retired_with_the_row_and_the_arms_that_keep_it_are_not_labels():
    """The vocabulary entry leaves in both tables, and the five sentences that stay do not.

    `command_survey.MECHANISM_NAMES` makes an undeclared mechanism red and a declared one
    with no live refusal *dead vocabulary*, so the name has to go on the commit that frees
    its last label — and `mechanism_reach.SITES` is bound to that table in both directions,
    so its key goes with it.

    **What does not go is the class's other absences.** `ij1/duplicator.py:706` has refused
    `cropRoi`'s edge clip on `ShapeRoi.and` since #94, and four more sentences name this class
    elsewhere; every one of them is an **arm** of a row that runs, under its own exception,
    so none is a `MENU_GAPS` label and none could have kept the entry alive. A mechanism name
    is bought by a label — #535's rule — and this is the reading of it from the other end.
    """
    assert "ij.gui.ShapeRoi" not in dict(cs.MECHANISM_NAMES)
    assert "ij.gui.ShapeRoi" not in mr.SITES
    assert cs.mechanism_named("PyFiji has no ij.gui.ShapeRoi yet") is None
    live = {label for label, sentence in executer.MECHANISM_GAPS.items()
            if "ShapeRoi" in sentence}
    assert live == set()
    source = io.open(ROOT / "src" / "pyfiji" / "ij1" / "duplicator.py",
                     encoding="utf-8", newline="").read()
    assert '"ShapeRoi.and, through java.awt.geom.Area "' in source
    assert not hasattr(shape_roi, "and_"), (
        "the boolean operators are named in shape_roi's docstring and not built; "
        "java.awt.geom.Area is what ADR 0007 §6 declines")


def test_a_click_now_reaches_the_statement_the_row_waited_on():
    """`Grid.drawGrid:127`, and both arms of the method it is in.

    Two calls, one object: the same method deletes on a `None` and builds a `COMPOSITE` on a
    path. That is the whole of what made this row's stopping point unusual, and it is asserted
    here rather than described because the two arms are three lines apart in ij1.

    **The empty path is the one input where `Roi.java:147-148`'s floor fires.**
    `new GeneralPath().getBounds()` is `(0, 0, 0, 0)` and `super(s.getBounds())` turns that
    into a one-pixel box; `Grid` cannot produce it, because `linesV` and `linesH` are at least
    one on every arm that reaches a builder.
    """
    assert "new ShapeRoi(shape)" in java(GRID_JAVA, 127, 127)
    imp = sv._image("a")
    plugin = grid.Grid()
    plugin.imp = imp
    plugin.draw_grid_shape(None)                 # the null arm returns
    assert imp.overlay is None
    plugin.draw_grid_shape(grid.Path())          # the shape arm builds one
    assert len(imp.overlay) == 1
    built = imp.overlay[0]
    assert built.type == roi_module.COMPOSITE
    assert built.name == grid.GRID
    assert built.bounds_rect() == (0, 0, 1, 1)
    assert shape_roi.get_shape(built).segments == []


def test_the_constructor_is_the_bounds_the_shift_and_the_type():
    """`ShapeRoi(Shape)`, ShapeRoi.java:91-97 — four statements and all four are asserted.

    `super(s.getBounds())` takes the integer box, `at.translate(-x,-y)` shifts the stored path
    to its own origin, and `type = COMPOSITE` overwrites the `RECTANGLE` the `super` call made.
    The shift is what makes `getShape()` readable back: `tools/grid_reference.js:331-333` reads
    the path off a real `ShapeRoi` the same way, which is why `path.*` compares at all.
    """
    assert "super(s.getBounds());" in java(SHAPEROI_JAVA, 92, 92)
    assert "at.translate(-x, -y);" in java(SHAPEROI_JAVA, 94, 94)
    assert "type = COMPOSITE;" in java(SHAPEROI_JAVA, 96, 96)
    path = grid.Path()
    path.move_to(4.0, 6.0)
    path.line_to(14.0, 26.0)
    built = shape_roi.new(path)
    assert built.bounds_rect() == (4, 6, 10, 20)
    assert built.type == roi_module.COMPOSITE
    assert shape_roi.get_shape(built).segments == [("M", 0.0, 0.0), ("L", 10.0, 20.0)]
    assert path.segments == [("M", 4.0, 6.0), ("L", 14.0, 26.0)], (
        "the constructor transforms a copy; ij1's AffineTransform does too")


# ---------------------------------------------------------------------------
# 2. the join back to a running Fiji
# ---------------------------------------------------------------------------

def test_the_reference_reproduces_the_overlay_a_running_fiji_left(reference):
    """`command-effects.tsv:374` from a JVM that never drew anything.

    The effect reference recorded `ovl=1:4,4,8,8` going in and two ROIs coming out, the
    second a `COMPOSITE` spanning the whole image. The `run` group's precondition is that
    same single ROI and its answer is that same pair — and the type is `9`, which is
    `Roi.COMPOSITE` and therefore a `ShapeRoi` and therefore the refusal.
    """
    got_a = cells(reference, "run", "a", "lines")
    got_b = cells(reference, "run", "b", "lines")
    assert got_a["overlay"] == "2;0:4,4,8,8:-;9:0,0,64,64:|GRID|"
    assert got_b["overlay"] == "2;0:4,4,8,8:-;9:0,0,96,64:|GRID|"
    assert got_a["roi.type"] == str(roi_module.COMPOSITE) == "9"
    assert got_a["roi.name"] == grid.GRID == "|GRID|"
    assert got_a["roi.stroke"] == "65535", "Colors.getColor(\"Cyan\", …) is 0x00ffff"


def test_the_two_cells_are_still_what_command_effects_records():
    """The literals above, re-derived from the table rather than trusted.

    The running-Fiji spelling has no ROI names in it, so the join is the count, the type and
    the box — which is exactly the part both instruments can see.
    """
    rows = io.open(EFFECTS, encoding="utf-8", newline="").read().split("\n")
    row = next(r for r in rows if r.startswith("Grid...\t"))
    assert CELL_A in row and CELL_B in row
    for cell, jjs in ((CELL_A, "2;0:4,4,8,8:-;9:0,0,64,64:|GRID|"),
                      (CELL_B, "2;0:4,4,8,8:-;9:0,0,96,64:|GRID|")):
        stripped = ";".join(part.rsplit(":", 1)[0] for part in jjs.split(";"))
        assert cell == "img.ovl=" + stripped


def test_pyfiji_computes_the_same_grid_and_now_leaves_the_same_object(reference):
    """PyFiji's own answer for the recorded click, object included.

    Every number that produced that `0,0,64,64` box is here — the tile, the offsets, the two
    counts and the path — and the box itself, which is `ShapeRoi.java:92`'s
    `super(s.getBounds())`. **What used to be missing was the object**, and the last assertion
    is the one this ticket added: the `overlay` cell is the running Fiji's own, read off an
    `ImagePlus` whose overlay a PyFiji click filled.
    """
    answers = sv._drive_run({"group": "run", "specimen": "a", "door": "run",
                             "state": "lines"})
    want = cells(reference, "run", "a", "lines")
    assert float(want["tileWidth"]) == answers["tileWidth"] == 512.0 / 72.0
    assert (answers["xstart"], answers["ystart"]) == (4, 4)
    assert (answers["linesV"], answers["linesH"]) == (9, 9)
    assert answers["nodes"] == want["nodes"] == "81"
    assert answers["roi.box"] == want["roi.box"] == "0,0,64,64"
    assert answers["path.md5"] == want["path.md5"]
    assert "_gated" not in answers, "the `lines` state has no gate left at all"
    assert answers["overlay"] == want["overlay"] == "2;0:4,4,8,8:-;9:0,0,64,64:|GRID|"
    assert answers["roi.type"] == want["roi.type"] == str(roi_module.COMPOSITE)
    assert answers["roi.name"] == want["roi.name"] == grid.GRID
    assert answers["roi.stroke"] == want["roi.stroke"] == "65535"
    assert answers["roi.strokeWidth"] == want["roi.strokeWidth"] == "0.0"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_committed_cell_is_what_a_pyfiji_click_leaves_on_both_specimens(staged, request):
    """#150's landing rule: the row runs and its `command-effects.tsv` cell is asserted.

    Driven the way `command_effects.js` drove every row — macro options set and the thread
    renamed so `Macro.getOptions()` answers — against the reference precondition's own
    single overlay ROI. The cell is pulled out of the committed TSV and compared, and then
    compared to a literal, so neither the cell nor the drive can rot alone.

    **This is the arm where ij1's own listener runs twice** (§5), and the `|GRID|` name is
    what keeps that from leaving two grids: `drawGrid:140`'s `overlay.remove(GRID)` takes out
    every match before `:143` adds one.
    """
    which = request.node.callspec.params["staged"]
    before = sv._overlay_cell(staged)
    assert before == "1;0:4,4,8,8:-"
    _drive_click(LABEL)
    want = (CELL_A if which == "a" else CELL_B).split("=", 1)[1]
    got = ";".join(part.rsplit(":", 1)[0]
                   for part in sv._overlay_cell(staged).split(";"))
    assert got == want
    assert got == ("2;0:4,4,8,8;9:0,0,64,64" if which == "a"
                   else "2;0:4,4,8,8;9:0,0,96,64")
    grid_roi = staged.overlay[overlay_module.get_index(staged.overlay, grid.GRID)]
    assert grid_roi.type == roi_module.COMPOSITE
    assert grid_roi.stroke_color == grid.CYAN
    assert len(shape_roi.get_shape(grid_roi).segments) == 36


# ---------------------------------------------------------------------------
# 3. the arm that never builds a ShapeRoi is the arm that deletes
# ---------------------------------------------------------------------------

def test_the_clear_arm_dispatches_on_a_count_of_everybody_s_rois(reference):
    """**The finding.** `drawGrid:120` is `overlay.size()>1`.

    Four entry states, and the answer is not monotonic in the number of ROIs: one of the
    user's own is destroyed and two of the user's own survive. The precondition
    `command-effects.tsv:374` recorded this row against is the first of those.
    """
    assert "if (overlay.size()>1)" in java(GRID_JAVA, 120, 120)
    assert "imp.setOverlay(null);" in java(GRID_JAVA, 124, 124)
    for specimen in ("a", "b"):
        one = cells(reference, "overlay", specimen, "one", "drawGrid(null)")
        two = cells(reference, "overlay", specimen, "two", "drawGrid(null)")
        assert one["overlay"] == "null" and one["overlay.null"] == "true"
        assert two["overlay.null"] == "false"
        assert two["overlay"].startswith("2;0:4,4,8,8:-;0:14,4,8,8:-")


def test_cancel_cannot_restore_what_the_same_statement_nulled(reference):
    """`showDialog:186` is guarded on the overlay `:124` has already made null.

    `cancel.restorable` is the conjunction that guard tests, measured after the arm above it
    ran. It is **false** for the one-ROI entry on both specimens — so the row's own undo path
    is unreachable exactly where it is needed.
    """
    assert "if (overlay!=null && gridOnEntry!=null)" in java(GRID_JAVA, 186, 186)
    assert "drawGrid(null);" in java(GRID_JAVA, 191, 191)
    for specimen in ("a", "b"):
        assert cells(reference, "overlay", specimen, "one",
                     "drawGrid(null)")["cancel.restorable"] == "false"
        assert cells(reference, "overlay", specimen, "two",
                     "drawGrid(null)")["cancel.restorable"] == "true"


def test_a_whole_grid_none_click_destroys_the_users_overlay_and_pyfiji_agrees(reference):
    """The same finding through the row rather than through the statement.

    `grid=None` reaches `drawGrid:258`'s `drawGrid(null)` and the click completes. **It was
    the one path of this row PyFiji could execute end to end**, which is what made the
    refusal protective rather than merely absent — and #548 bought the defect with the
    mechanism: the last two lines are the row a user actually clicks, destroying the ROI the
    reference says ij1 destroys.
    """
    want = cells(reference, "overlay", "a", "one", "run/None")
    assert want["overlay"] == "null"
    assert want["cancel.restorable"] == "false"
    got = sv._drive_overlay({"group": "overlay", "specimen": "a", "door": "run/None",
                             "state": "one"})
    assert got["overlay"] == want["overlay"]
    assert got["overlay.null"] == want["overlay.null"] == "true"
    # And the row a user actually clicks gets there now, through `Executer`.
    imp = sv._image("a")
    sv._entry_overlay(imp, 1, False)
    window_manager.WindowManager.set_temp_current_image(imp)
    threading.current_thread().name = "Run$_test_grid"
    macro.set_options("grid=None")
    try:
        executer.run(LABEL)
    finally:
        macro.set_options(None)
        window_manager.WindowManager.set_temp_current_image(None)
    assert imp.overlay is None, "the user's own ROI, removed by a row asked to remove a grid"


# ---------------------------------------------------------------------------
# 4. six names, five constants, two of them the same number
# ---------------------------------------------------------------------------

def test_circles_and_none_are_the_same_constant_and_types_has_six_entries(reference):
    """`Grid.java:17-18`, measured rather than read.

    `types[NONE]` is `"Circles"`. Nothing indexes by `NONE` — `drawGrid:247-258` dispatches
    on five `types[...]` strings and lets `"None"` fall to the `else` — so the collision
    changes no answer, which is a thing only a table that carries more than the row observes
    can say.
    """
    assert "CIRCLES=4, NONE=4" in java(GRID_JAVA, 17, 17)
    statics = cells(reference, "statics")
    assert statics["types.length"] == "6"
    assert statics["CIRCLES"] == statics["NONE"] == "4"
    assert statics["types[CIRCLES]"] == statics["types[NONE]"] == "Circles"
    assert statics["CIRCLES==NONE"] == "true"
    assert (grid.CIRCLES, grid.NONE) == (4, 4)
    assert grid.TYPES[grid.NONE] == "Circles"
    assert len(grid.TYPES) == 6
    assert grid.TYPES[-1] == "None", "the sixth name has no constant"


def test_the_sixth_name_reaches_the_else_and_nothing_else_does(reference):
    """The dispatch is on the string, which is what hides the collision.

    Every one of the six drawing cases is measured: five leave a path and `none` leaves the
    overlay arm's answer.
    """
    for state, drawn in (("lines", True), ("hlines", True), ("crosses", True),
                         ("points", True), ("circles", True), ("none", False)):
        got = cells(reference, "once", "a", state)
        assert ("path.n" in got) is drawn, state
        assert (got["roi.box"] != "null") is drawn, state
    plugin = grid.Grid()
    plugin.type = "Squares"
    assert plugin.grid_path() is None, "an unknown type reaches :257-258 too"


# ---------------------------------------------------------------------------
# 5. the node count counts nodes that are not on the image
# ---------------------------------------------------------------------------

def test_centering_an_exact_tile_puts_a_whole_column_off_the_image(reference):
    """`:228` rounds a zero remainder to zero and `:237`'s `+1` then counts one column too
    many.

    64 nodes become 81 on the same tile, and the extra column stands at `x == width`. With
    `Crosses` the arms make it visible in the box: `-3,-3,70,70` on a 64-pixel square.
    """
    plain = cells(reference, "once", "a", "area64")
    centred = cells(reference, "once", "a", "carea64")
    assert float(plain["tileWidth"]) == float(centred["tileWidth"]) == 8.0
    assert (plain["xstart"], plain["nodes"]) == ("4", "64")
    assert (centred["xstart"], centred["nodes"]) == ("0", "81")
    assert int(centred["linesV"]) * 8 == 72, "the ninth column stands at x == width == 64"
    crosses = cells(reference, "once", "a", "ccross")
    assert crosses["roi.box"] == "-3,-3,70,70"
    assert crosses["nodes"] == "81"


def test_horizontal_lines_counts_a_tiling_it_never_draws(reference):
    """`drawHorizontalLines` uses `linesH` and `:237` computes `linesV` anyway.

    The second reading of the same finding, and the one that needs no off-image column: the
    status line's node count for a `Horizontal Lines` grid is a product of which one factor
    was drawn.
    """
    lines = cells(reference, "once", "a", "lines")
    hlines = cells(reference, "once", "a", "hlines")
    assert hlines["nodes"] == lines["nodes"] == "81"
    assert int(hlines["path.n"]) * 2 == int(lines["path.n"]), "half the segments"
    assert hlines["linesV"] == "9", "computed, and drawn by nothing"


# ---------------------------------------------------------------------------
# 6. two floors, one `else if`
# ---------------------------------------------------------------------------

def test_crosses_has_its_own_minimum_and_the_else_makes_the_two_exclusive(reference):
    """`:212-215`, and the pair that separates them is one word of the options string.

    The same area, the same image, two types: `Lines` draws a 14x14 grid and `Crosses`
    refuses. That is `minArea = 50.0` against `minArea = 16.0`, and it is a measured pair
    rather than a reading of the `else`.
    """
    assert "minArea<50.0" in java(GRID_JAVA, 212, 212)
    assert "else if (minArea<16)" in java(GRID_JAVA, 214, 214)
    lines = cells(reference, "once", "a", "lsmall")
    crosses = cells(reference, "once", "a", "xsmall")
    assert lines["areaPerPoint"] == crosses["areaPerPoint"] == "20.0"
    assert lines["nodes"] == "196" and lines["path.n"] == "56"
    assert crosses["nodes"] == "0" and "path.n" not in crosses
    assert crosses["tileWidth"] == "0.0", "the gate returns before :224-226 assign"


def test_the_nine_by_nine_default_is_refused_on_a_small_image(reference):
    """`:168`'s default divided by 81 lands under `:214-215`'s floor of 16.

    A 12x12 image asks for 1.78 square units per point and gets nothing at all — so the
    row's own default is unreachable on any image of fewer than 1,296 pixels, which is the
    `tiny` specimen's whole job.
    """
    got = cells(reference, "once", "tiny", "lines")
    assert got["areaPerPoint"] == "1.7777777777777777"
    assert got["nodes"] == "0" and got["roi.box"] == "null" and "path.n" not in got
    assert (12 * 12) / 81 < 16 <= (36 * 36) / 81


# ---------------------------------------------------------------------------
# 7. the random arm, and the second listener call
# ---------------------------------------------------------------------------

def test_the_seeded_stream_is_java_util_random_and_the_row_reads_two_of_it(reference):
    """`ij1/java_random.Random` against ij1's own, for this row's four draws.

    `Grid.java:19` seeds from the wall clock, so the reference reseeds; without that there is
    no repeatable answer to compare and this arm would be excluded by name the way #221
    excludes seven terms of another cell.
    """
    assert "new Random(System.currentTimeMillis())" in java(GRID_JAVA, 19, 19)
    for row in reference:
        if row["group"] != "random":
            continue
        got = sv._drive_random(row)
        assert sv.agrees(row["value"], got[row["field"]]), row["state"] + " " + row["field"]


def test_the_macro_arm_runs_the_listener_twice_and_only_random_can_tell(reference):
    """`GenericDialog.dispose` calls the first listener again, so the stream advances.

    Fifteen of the seventeen cases leave the same state either way; `random` and `both` do
    not, and those are the only two whose `run` cells are gated. The `once` group is the
    ungated reading of the same arithmetic — so the two groups' offsets differ by exactly the
    second pair of draws.
    """
    once = cells(reference, "once", "a", "random")
    ran = cells(reference, "run", "a", "random")
    stream = cells(reference, "random", state="tile=7.111063528627322")
    assert once["xstart"] != ran["xstart"]
    assert (once["xstart"], once["ystart"]) == (stream["xstart.first"], stream["ystart.first"])
    assert (ran["xstart"], ran["ystart"]) == (stream["xstart.second"], stream["ystart.second"])
    gated = sv._drive_run({"group": "run", "specimen": "a", "door": "run",
                           "state": "random"})["_gated"]
    assert set(sv.SECOND_CALL_FIELDS) <= set(gated)
    assert all(gated[f] is sv.SECOND_CALL for f in sv.SECOND_CALL_FIELDS)


def test_random_clears_centered_and_the_widget_write_is_guarded(reference):
    """`:206-210` — the field first, the `Checkbox` second and only when there is one.

    Under macro options `:177-181` never runs, so both handles are null and `:209` is
    skipped. That null is ij1's own on this arm and not PyFiji's shortfall.
    """
    both = cells(reference, "once", "a", "both")
    assert both["centered"] == "false" and both["randomOffset"] == "true"
    assert cells(reference, "statics")["centerCheckbox.initial"] == "null"
    assert "if (centerCheckbox!=null)" in java(GRID_JAVA, 208, 208)


# ---------------------------------------------------------------------------
# 8. the preference, both ends
# ---------------------------------------------------------------------------

def test_the_stored_none_is_rewritten_to_lines_on_the_way_in(reference):
    """`:267-268`, and it is a guard against this class's own `:182`.

    A session that ended on *None* opens the next dialog on *Lines* — the one setting this
    row declines to restore, because restoring it would delete the overlay before the dialog
    appeared.
    """
    got = cells(reference, "settings", state="none", door="getSettings")
    assert got["prefs"].startswith("None,") and got["type"] == "Lines"
    mine = sv._drive_settings({"group": "settings", "specimen": "-",
                               "door": "getSettings", "state": "none"})
    assert mine["type"] == "Lines" and mine["color"] == "Orange"


def test_the_dash_is_what_keeps_a_no_flag_session_from_being_dropped(reference):
    """`:282-283` and `:265`, read together through `Tools.split`.

    `Tools.split` is a `StringTokenizer` and drops empty tokens, so without the placeholder a
    no-flag preference would split to **two** fields and fail the `length>=3` guard — losing
    the colour and the type as well as the flags. Measured at both ends.
    """
    saved = cells(reference, "settings", state="plain", door="saveSettings")
    assert saved["prefs"] == "Lines,Cyan,-"
    assert duplicator.split("Lines,Cyan,", ",") == ["Lines", "Cyan"]
    assert len(duplicator.split("Lines,Cyan,-", ",")) == 3
    short = cells(reference, "settings", state="short", door="getSettings")
    assert short["type"] == "Lines" and short["color"] == "Cyan"
    assert short["areaPerPoint"] == "0.0", "the guard failed, so :269 never ran"


def test_the_area_is_the_one_setting_that_does_not_survive_a_jvm(reference):
    """`:269` reads a static and `:285` writes it; neither touches a file.

    Three of the dialog's four settings round-trip through `IJ_Prefs.txt` and the fourth
    round-trips through a `private static double` that starts at `0.0` — which is exactly
    what `showDialog:167` tests for.
    """
    got = cells(reference, "settings", state="default", door="getSettings")
    assert got["prefs"] == "absent" and got["areaPerPoint"] == "12.5"
    saved = cells(reference, "settings", state="all", door="saveSettings")
    assert saved["saveAreaPerPoint"] == "37.25"
    assert saved["prefs"] == "Points,Blue,bold centered random "
    assert prefs.GRID_OPTIONS.name == ".grid.options"
    assert prefs.GRID_OPTIONS.default == "Lines,Cyan,-"
    assert prefs.GRID_OPTIONS.timing == prefs.CALL_SITE


def test_the_macro_arm_reaches_neither_end_of_the_preference(reference):
    """`:150-151` and `:44-45` are both behind `!isMacro`.

    So a scripted click can neither read the stored settings nor write them back, which the
    `run` group records as a `saveAreaPerPoint` that did not move.
    """
    for state in ("lines", "bold", "none"):
        got = cells(reference, "run", "a", state)
        assert got["isMacro"] == "true"
        assert got["saveAreaPerPoint"] == "0.0"


# ---------------------------------------------------------------------------
# 9. the path, and the two narrowings under it
# ---------------------------------------------------------------------------

def test_every_coordinate_goes_through_a_float(reference):
    """`GeneralPath` is `Path2D.Float`, so `moveTo(double,double)` narrows on the way in.

    The measured tail of the default grid on specimen `a` is a coordinate no `double` would
    have produced: `ystart + 8*tileHeight` is `60.888888888888886` and the path holds
    `60.88889` — seven significant figures, which is `Float.toString`'s answer and not
    `Double.toString`'s.
    """
    got = cells(reference, "once", "a", "lines")
    assert got["path.tail"] == "L 64.0 60.88889"
    exact = 4 + 8 * (512.0 / 72.0)
    assert repr(exact) == "60.888888888888886"
    # `shape_roi.float_text` and `shape_roi.f32`, which were `grid._format_float` and
    # `grid._f32` until #548 moved `Path` to the class that builds one. Public names now,
    # because two modules read them and an underscore that crosses a module boundary is an
    # underscore that has stopped meaning anything.
    assert shape_roi.float_text(exact) == "60.88889"
    assert shape_roi.f32(exact) != exact
    assert grid.Path is shape_roi.Path and grid.f32 is shape_roi.f32


def test_the_box_is_the_shift_the_shaperoi_constructor_applies(reference):
    """`ShapeRoi.java:91-97` — `super(s.getBounds())`, then `translate(-x,-y)`.

    What `getShape()` hands back is the path moved to its own origin, so the reference's
    `path.*` cells are the translated path and `roi.box` is the shift. A `Crosses` grid is
    the case where the shift is not zero.
    """
    assert "at.translate(-x, -y);" in java(SHAPEROI_JAVA, 94, 94)
    crosses = cells(reference, "once", "a", "ccross")
    assert crosses["roi.box"] == "-3,-3,70,70"
    # The first node is at (0,0) and `:78` is `moveTo(x-arm, y)`, so the path starts at
    # (-3,0) and the shift puts it at (0,3).
    assert crosses["path.head"] == "M 0.0 3.0"
    plugin = grid.Grid()
    plugin.imp = sv._image("a")
    plugin.tile_width = plugin.tile_height = 8.0
    plugin.lines_v = plugin.lines_h = 9
    plugin.xstart = plugin.ystart = 0
    path = plugin.draw_crosses()
    assert path.bounds() == (-3, -3, 70, 70)
    assert path.segments[0] == ("M", -3.0, 0.0)
    assert path.translated(3, 3).segments[0] == ("M", 0.0, 3.0)


def test_a_blank_area_field_falls_through_the_gate_and_is_stopped_two_statements_later():
    """`:216`, `:231-238` and `:239` — the one input that reaches all three as a `NaN`.

    Every comparison with `NaN` is false, so the *"too small"* gate does **not** fire; four
    `(int)` casts then see a `NaN` and answer `0`, which Python's own `int()` cannot do; and
    `invalidNumber()` at `:239` is the statement that actually prevents the draw. Driven
    rather than reasoned about, because the whole point is that the port must not raise where
    ij1 carries on.

    The reference cannot reach it — `getNextNumber` under macro options returns the printed
    default and never `NaN` — so this is a source-derived case and says so.
    """
    imp = sv._image("a")
    plugin = grid.Grid()
    plugin.imp = imp
    plugin.pixel_width = plugin.pixel_height = 1.0
    plugin.area_per_point = float("nan")
    plugin.type = grid.TYPES[grid.LINES]

    class _Blank:
        """A `GenericDialog` whose numeric field did not parse — `:1218-1220`'s state."""
        invalid_number = True
        was_oked = False

        def get_next_choice(self):
            return grid.TYPES[grid.LINES] if self._n() == 0 else "Cyan"

        def get_next_number(self):
            return float("nan")

        def get_next_boolean(self):
            return False

        def _n(self):
            self.seen = getattr(self, "seen", -1) + 1
            return self.seen

    assert plugin.dialog_item_changed(_Blank(), None) is True
    assert plugin.tile_width != plugin.tile_width, "sqrt(NaN) is NaN, not an error"
    assert (plugin.xstart, plugin.ystart) == (0, 0), "(int)NaN is 0 in Java and raises here"
    assert (plugin.lines_v, plugin.lines_h) == (1, 1), "(int)NaN + 1"
    assert imp.overlay is None, ":239 returned before :241"
    # The saturating end of the same conversion, reachable from `area=1e400`.
    assert grid._to_int(float("inf")) == 2147483647
    assert grid._to_int(float("-inf")) == -2147483648
    assert grid._round_to_int(float("nan")) == 0
    assert grid._round_to_int(2.5) == 3, "floor(x+0.5), where Python's round(2.5) is 2"
    assert round(2.5) == 2


def test_points_and_circles_differ_by_the_bold_multiplier_and_not_by_the_size(reference):
    """`:51`'s `R<1` floor swallows `drawCircles(0.01)` on every specimen here.

    So the two type names produce the same four-cubic circle of radius 1, and the only thing
    that separates them is `:52` — which tests `types[POINTS]` and is the one place in this
    class where `bold` moves a coordinate rather than a stroke.
    """
    assert "if (bold && type.equals(types[POINTS])) R*=1.5;" in java(GRID_JAVA, 52, 52)
    points = cells(reference, "once", "a", "points")
    circles = cells(reference, "once", "a", "circles")
    assert points["path.n"] == circles["path.n"]
    assert points["path.md5"] == circles["path.md5"], "R<1 floors both to 1.0"


# ---------------------------------------------------------------------------
# 10. the overlay helpers this row brought with it
# ---------------------------------------------------------------------------

def test_get_index_searches_backwards_and_remove_takes_out_every_match():
    """`Overlay.java:82-88` and `:114-122` — the pair is not symmetric.

    Find one, remove two. `drawGrid:140` relies on the plural, because a macro click calls
    the listener twice and would otherwise leave two grids.
    """
    assert "for (int i=rois.length-1; i>=0; i--)" in java(OVERLAY_JAVA, 117, 117)
    assert "for (int i=size()-1; i>=0; i--)" in java(OVERLAY_JAVA, 84, 84)
    first = roi_module.Roi(0, 0, 4, 4)
    second = roi_module.Roi(8, 8, 4, 4)
    other = roi_module.Roi(4, 4, 4, 4)
    ovl = []
    overlay_module.add_named(ovl, first, grid.GRID)
    ovl.append(other)
    overlay_module.add_named(ovl, second, grid.GRID)
    assert overlay_module.get_index(ovl, grid.GRID) == 2, "the last match"
    assert overlay_module.get_index(ovl, "absent") == -1
    assert overlay_module.get_index(ovl, None) == -1
    overlay_module.remove_named(ovl, grid.GRID)
    assert ovl == [other]
    assert first.name == second.name == grid.GRID, "add_named renamed the caller's object"


def test_tools_split_is_cited_where_it_lives():
    """The stale range #367 corrected, and the arm this caller cannot reach.

    `Tools.java:96-108` is the tail of `getMinMax(float[])`; the two-argument `split` is at
    `:250`. The first statement of the real one is a newline test, and neither caller in this
    tree passes one.
    """
    assert "public static String[] split(String str, String delim)" in java(TOOLS_JAVA,
                                                                            250, 250)
    assert "getMinMax" not in java(TOOLS_JAVA, 250, 263)
    assert 'if (delim.equals("\\n"))' in java(TOOLS_JAVA, 251, 251)
    assert "Tools.java:250-263" in duplicator.split.__doc__


# ---------------------------------------------------------------------------
# 11. the reference itself
# ---------------------------------------------------------------------------

def test_the_reference_was_taken_without_a_desktop_and_without_this_machine(env):
    """`docs/agents/measuring.md` §3's three witnesses, plus this oracle's own fourth.

    `prefs.loaded` is read at **entry** here where every other reference reads it at exit,
    because the `settings` group writes `.grid.options` on purpose. `prefs.foreign` is what
    says each case removed the key it wrote.
    """
    assert env["ij.instance"] == "false"
    assert env["windows.open"] == "0"
    assert env["prefs.loaded"] == "false"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["prefs.written"] == "grid.options"
    assert env["rows.threw"] == "0"
    assert env["seed"] == str(sv.SEED) == "367"
    assert env["jar"] == "ij-1.54p.jar"


def test_the_specimen_and_case_recipes_are_mirrored(reference, env):
    """Two files spell the same seven specimens and seventeen cases; nothing else joins them.

    `--compare` fails on a broken mirror before it diffs a single answer, and this is the
    same check from the other side.
    """
    assert len(sv.SPECIMENS) == int(env["specimens"]) == 7
    assert len(sv.CASES) == int(env["cases"]) == 17
    assert len(sv.ENTRY_STATES) == int(env["entryStates"]) == 4
    assert len(sv.PREF_CASES) == int(env["prefCases"]) == 8
    assert len(sv.SAVE_CASES) == int(env["saveCases"]) == 4
    seen = {row["specimen"] for row in reference} - {"-"}
    assert seen == set(sv.SPECIMENS)


def test_pyfiji_agrees_with_every_ungated_cell(reference):
    """The whole diff, run inside the suite.

    **The gates are asserted as a set and not as a number**, because a count would pass a
    gate that moved to a different field. Six of them were `Grid.java:127` or below it and
    left with #548; what is left is `SECOND_CALL` alone, which is the macro arm's second
    listener call and is the module docstring's §5 — a divergence between two doors of this
    reference rather than anything PyFiji has not built.
    """
    assert sv.compare() == 0
    assert set(sv.GATED) == set(sv.SECOND_CALL_FIELDS)
    assert not {"roi.type", "roi.float", "roi.name", "roi.stroke", "roi.strokeWidth",
                "overlay"} & set(sv.GATED)


def test_the_once_doors_cut_is_restored_and_the_two_doors_differ_by_one_call():
    """`grid_survey._drive_prologue` replaces `GenericDialog.show_dialog` and puts it back.

    The instrument's own promise, asserted because its failure mode is silent and global: a
    `show_dialog` left monkeypatched would make every later test in this process read a
    dialog that cannot show, and nothing else in the suite would say why.

    The second half is the difference the cut exists to make. The `once` door runs
    `dialogItemChanged` **once** and the `run` door runs it **twice** — `:1510`'s dispose
    calls the first registered listener again — so on `random` the two doors see different
    offsets and on `lines` they see the same grid.
    """
    before = generic_dialog.GenericDialog.show_dialog
    sv._drive_prologue({"group": "once", "specimen": "a", "state": "lines"})
    assert generic_dialog.GenericDialog.show_dialog is before
    once = sv._drive_once({"group": "once", "specimen": "a", "door": "dialogItemChanged",
                           "state": "random"})
    run = sv._drive_run({"group": "run", "specimen": "a", "door": "run", "state": "random"})
    assert (once["xstart"], once["ystart"]) != (run["xstart"], run["ystart"])
    assert set(run["_gated"]) == set(sv.SECOND_CALL_FIELDS)
