"""`Image ▸ Stacks ▸ 3D Project...`: a rotating volume, and two statements ij1 got wrong (#376).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 2,124 cells over 59 clicks and four groups, measured
  by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per
  drive, so a failure names the click rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand: that the
  same single image projects about X and about Y and throws about Z, that a hyperstack click
  projects the frame *after* the current one, and that 360° and 350° at a 10° increment
  produce the same number of projections.
- **Against ij1's source** — the two statements those findings are: `:177`'s one-based frame
  in a zero-based loop and `:704-705`'s z range beside the two commented-out lines it
  replaced, read out of the pinned 1.54p tree rather than quoted from memory.
- **Against the menu** — the row is registered, at the props entry the module names, and the
  class it registers is this module's.

`tools/projector_survey.py` is imported rather than re-implemented, so the suite and the
`--compare` arm cannot drift.
"""
from __future__ import annotations

import io
import math
import pathlib
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import projector_survey as ps                                       # noqa: E402

from pyfiji.ij1 import executer, image_plus, macro, prefs            # noqa: E402
from pyfiji.ij1 import projector as pj                               # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

LABEL = "3D Project..."
REFERENCE = ps.read_reference()
ENV = ps.read_env()
ROOT = pathlib.Path(__file__).resolve().parent.parent
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "Projector.java"

#: The reference's rows, gathered into the drives that produced them. Testing per drive rather
#: than per row keeps 2,052 assertions to 59 clicks plus the two groups that are not clicks.
DRIVES: dict[tuple, list] = {}
for _row in REFERENCE:
    if _row["group"] in ("project", "source"):
        DRIVES.setdefault(ps.case_key(_row), []).append(_row)
DRIVE_KEYS = list(DRIVES)


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    `projector.reset()` is here because `showDialog:152-161` writes all ten statics on
    **every** click — there is no `!macroRunning` arm, where `Slicer.showDialog:328-333` has
    one — so a test that did not reset would read the last one's answers. `prefs` is reset and
    never loaded, because `doRGBProjections:232-233` clears bit 11 of `prefs.options` and #89's
    rule says the file must not decide it.
    """
    saved = image_plus.show_listener
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    pj.reset()
    yield
    image_plus.show_listener = saved
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    pj.reset()
    ps._CASES.clear()


def cell(group, specimen, cal, roi, options, field) -> str:
    """One recorded value, by its five coordinates — the reference read as a table."""
    for row in REFERENCE:
        if (row["group"] == group and row["specimen"] == specimen and row["cal"] == cal
                and row["roi"] == roi and row["options"] == options
                and row["field"] == field):
            return ps.unescape(row["value"])
    raise AssertionError(f"no reference cell {group}/{specimen}/{cal}/{roi}/{options}/{field}")


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no `ImageJ` instance, no preferences read — and none left behind.

    `prefs.loaded` is not hygiene on this row either: `doRGBProjections` brackets its three
    projections in `Prefs.useInvertingLut = false` with no `finally`, so a JVM that had loaded
    this machine's `IJ_Prefs.txt` would have measured the team's answer for the flag the RGB
    arm restores. `useInvertingLut.unloaded` records what an unloaded one answers.

    **`cases.threw` is a finding and `rows.threw` is a failure**, which is the one thing this
    env table has that no other in this family does. Two of the fifty-nine clicks raise
    `ArithmeticException` out of ij1's own arithmetic; none of the 2,124 rows failed to be
    written.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["thread"] == "Run$_project"
    assert ENV["rows.threw"] == "0"
    assert ENV["cases.threw"] == "2"
    assert ENV["useInvertingLut.unloaded"] == "false"
    assert int(ENV["rows"]) == len(REFERENCE) == 2124
    assert int(ENV["cases.driven"]) == int(ENV["cases"]) == 59


@pytest.mark.parametrize("name", ps.SPECIMEN_ORDER)
def test_the_specimen_rule_still_makes_what_the_reference_measured(name):
    """The join. Both sides build from `value_at`, and `in_md5` is what says they agree."""
    want = {r["in_md5"] for r in REFERENCE if r["specimen"] == name} - {"-"}
    assert want == {ps.digest(ps.build(name))}


@pytest.mark.parametrize("key", DRIVE_KEYS, ids=[
    "/".join(k).replace(" ", "_") for k in DRIVE_KEYS])
def test_every_recorded_cell_of_one_drive_agrees(key):
    """One click, every field ij1 recorded of it — or the absence it stops at."""
    answers = ps.case_answers(DRIVES[key][0])
    if answers.get("gated"):
        assert answers["gated"] in [name for _needle, name in ps._GATES]
        return
    for row in DRIVES[key]:
        assert answers["outcome"] == row["outcome"], row
        got = answers.get(row["field"], ps.MISSING)
        assert ps.agrees(ps.unescape(row["value"]), got), (row["field"], row["value"], got)


@pytest.mark.parametrize("group", ("statics", "hyper"))
def test_the_two_groups_that_are_not_clicks_agree(group):
    """`statics` is the class's memory before anything; `hyper` is what the arm reads first."""
    for row in REFERENCE:
        if row["group"] != group:
            continue
        got = ps.case_answers(row).get(row["field"], ps.MISSING)
        assert ps.agrees(ps.unescape(row["value"]), got), (row["specimen"], row["field"], got)


def test_the_compare_arm_counts_what_the_suite_counts():
    """`--compare` run as a test, with the totals pinned **in both directions**.

    The gated count is asserted as a number rather than as *at most*: the two absences this
    row reaches are behind conditions no default click takes, and a gate appearing anywhere
    else would be a silent change of subject.
    """
    ps._CASES.clear()
    assert ps.compare() == 0
    groups: dict[str, int] = {}
    for row in REFERENCE:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"hyper": 45, "project": 939, "source": 1121, "statics": 19}
    assert len(ps._CASES) == 59


# ---------------------------------------------------------------- 2. by hand
def test_the_same_single_image_projects_about_x_and_y_and_throws_about_z():
    """**The row's first finding, as four cells of one 4×4 image.**

    X and Y answer with the same pixels — `out.md5` is one digest, because a single slice has
    nothing to rotate through and both arms reduce to the same copy. Z answers with
    `java.lang.ArithmeticException`, because `doOneProjectionZ:704-705` builds its z range out
    of the **slice count** where the other two build theirs out of the projection's own size,
    and one slice makes `zmax == zmin`.

    The fourth cell is what says the divide is the depth cue and not the axis: `interior=0`
    sets `depthCueInt` to 100, `:766`'s test goes false, and the same Z click on the same image
    produces pixels.
    """
    y = cell("project", "one", "raw", "none", "total=0 rotation=0", "out.md5")
    x = cell("project", "one", "raw", "none", "axis=X-Axis total=0 rotation=0", "out.md5")
    assert x == y
    assert cell("project", "one", "raw", "none",
                "axis=Z-Axis total=0 rotation=0", "out") == "java.lang.ArithmeticException"
    cued_off = cell("project", "one", "raw", "none",
                    "axis=Z-Axis interior=0 total=0 rotation=0", "out.md5")
    assert cued_off != y, "the z arm is a different projection when it does not divide"


def test_the_x_arm_collapses_too_and_the_evening_of_projwidth_is_what_saves_the_y_arm():
    """**All three arms can divide by zero, and they need different inputs to do it.**

    The first draft of this module said the Z arm was the only one that could, on the grounds
    that `projwidth` and `projheight` are at least the selection's own width and height. They
    are — and the halves are *integer* halves, so 1 halves to 0 and the range collapses anyway.

    One 4×4 single image, one one-pixel-tall selection, two axes:

    * about **X**, `projheight` is `(int)(sqrt(1+1)+0.5)` = 1 and the click **raises**;
    * about **Y**, the same volume under a one-pixel-*wide* selection has `projwidth` bumped
      from 1 to 2 by `:333-334` and the click produces a **2**-wide projection of a 1-wide
      selection — the bump visible in the output's own dimensions.

    So the evening nobody wrote a comment for is what stops the Y arm collapsing, and the third
    case is the control: seven slices under the same one-pixel-tall selection give `projheight`
    7 and the X arm is fine.
    """
    assert cell("project", "one", "raw", "thin",
                "axis=X-Axis total=0 rotation=0", "out") == "java.lang.ArithmeticException"
    assert cell("project", "one", "raw", "thin", "total=0 rotation=0", "out.h") == "1"
    assert cell("project", "one", "raw", "narrow", "total=0 rotation=0", "out.w") == "2"
    assert cell("project", "z8", "raw", "thin",
                "axis=X-Axis total=0 rotation=0", "out.h") == "7"
    assert ENV["cases.threw"] == "2", "exactly two of the fifty-nine clicks raise"


def test_a_hyperstack_click_projects_the_frame_after_the_current_one():
    """**The row's second finding, as two drives over one two-frame specimen.**

    `hyz1` sits at frame 1. *All time points* off projects one volume and *All time points* on
    projects both, first-frame-first — so if `:177` were zero-based the single projection and
    the first plane of the pair would be the same picture. They are not: one reads `0/99` and
    the other `0/55`.

    And the clamp that hides it. `ImagePlus.getStackIndex` pins `frame>nFrames` to `nFrames`,
    so the off-by-one asks for one past the end on the **last** frame and is handed the last
    frame back — `dupOverIsLast` is true for every hyperstack specimen the reference builds.
    """
    assert cell("project", "hyz1", "raw", "none",
                "total=0 rotation=0", "out.range1") == "0/99"
    assert cell("project", "hyz1", "raw", "none",
                "all total=0 rotation=0", "out.range1") == "0/55"
    assert cell("project", "hyz1", "raw", "none", "total=0 rotation=0", "out.n") == "1"
    assert cell("project", "hyz1", "raw", "none", "all total=0 rotation=0", "out.n") == "2"
    assert cell("hyper", "hyz1", "-", "-", "-", "getFrame") == "1"
    for specimen in ("hyz1", "hyz2", "hytl"):
        assert cell("hyper", specimen, "-", "-", "-", "dupOverIsLast") == "true"


def test_three_hundred_and_sixty_degrees_and_three_hundred_and_fifty_count_the_same():
    """`:296-297` exists to drop the projection that would repeat 0°, and it is measurable.

    A ten-degree increment over 360° counts 37 and then decrements; over 350° it counts 36 and
    does not. Both answer **36**, by two different roads — and the two repairs beside them,
    the zero increment and the negative one, answer 19 and 4.
    """
    assert cell("project", "z8", "raw", "none", "(none)", "out.n") == "36"
    assert cell("project", "z8", "raw", "none", "total=350 rotation=10", "out.n") == "36"
    assert cell("project", "z8", "raw", "none", "total=90 rotation=0", "out.n") == "19"
    assert cell("project", "z8", "raw", "none", "total=30 rotation=-10", "out.n") == "4"
    assert cell("project", "z8", "raw", "none", "total=0 rotation=0", "out.n") == "1"


def test_a_line_selection_projects_the_whole_image_and_an_oval_does_not():
    """`ImagePlus.getProcessor` installs the ROI on the processor only when it is an area.

    So `doProjections:303`'s `ip.getRoi()` is the image for a line and the bounds for an oval,
    and the projection's own width is what says which — the whole 6-wide image against the
    3-wide oval. The selection survives either way: `src.roi` is what the click was handed.
    """
    whole = cell("project", "z8", "raw", "none", "total=0 rotation=0", "out.w")
    assert cell("project", "z8", "raw", "line", "total=0 rotation=0", "out.w") == whole
    assert cell("project", "z8", "raw", "oval", "total=0 rotation=0", "out.w") != whole
    assert cell("source", "z8", "raw", "line", "total=0 rotation=0", "src.roi") == "5:1,1,4,3"


def test_the_dialog_writes_all_ten_statics_on_a_macro_driven_click():
    """`showDialog:152-161` has no `!macroRunning` arm, where `Slicer.showDialog:328-333` does.

    A scripted 3D Project therefore leaves the dialog remembering what the script used. Driven
    here rather than only read off the table, because the claim is about this module's global
    state and a reference cell cannot say the statics are the *same objects* the next click
    reads.
    """
    assert cell("statics", "-", "-", "-", "-", "projectionMethodS.initial") == "1"
    assert cell("source", "z8", "raw", "none",
                "projection=[Mean Value] total=0 rotation=0",
                "projectionMethodS.after") == "2"

    ps._reset()
    imp = ps.image("z8", "raw", "none")
    WindowManager.set_current_image(imp)
    macro.set_options("projection=[Nearest Point] axis=Z-Axis total=0 rotation=0",
                      threading.current_thread())
    pj.Projector().run("")
    assert pj.PROJECTION_METHOD_S == pj.NEAREST_POINT
    assert pj.AXIS_OF_ROTATION_S == pj.Z_AXIS
    assert pj.TOTAL_ANGLE_S == 0 and pj.ANGLE_INC_S == 0
    assert pj.Projector().projection_method == pj.NEAREST_POINT, "the next click inherits it"


def test_the_row_refuses_exactly_one_input_and_it_is_a_spacing():
    """`run:77-80` is the whole of this row's validation, and the hyperstack error beside it.

    A 200-unit slice spacing is refused with a message and no image; four dimensions with one
    z plane are refused with a different one. Everything else — a single image, an oval
    selection, a zero rotation, a negative spacing — goes through.
    """
    assert cell("project", "z8", "huge", "none", "(none)", "out") == "null"
    assert cell("source", "z8", "huge", "none", "(none)",
                "error") == "Z spacing (200) is too large."
    assert cell("project", "hytl", "raw", "none", "(none)", "out") == "null"
    assert cell("source", "hytl", "raw", "none", "(none)",
                "error") == "Hyperstack Z dimension must be greater than 1"
    assert cell("project", "z8", "negdep", "none", "total=0 rotation=0", "out.n") == "1"


def test_the_rgb_arm_restores_the_preference_it_cleared():
    """`doRGBProjections:232-233` and `:260`, with no `finally` between them.

    Three volumes go through `doProjections` between the clear and the restore, and the title
    the merge is given has **two spaces** — `"Projection of  "` — where every other arm writes
    `"Projections of "`.
    """
    assert cell("project", "rgb", "raw", "none",
                "total=0 rotation=0", "out.title") == "Projection of  rgb"
    assert cell("source", "rgb", "raw", "none",
                "total=0 rotation=0", "useInvertingLut.after") == "false"
    assert cell("project", "z8", "raw", "none",
                "total=0 rotation=0", "out.title") == "Projections of z8"


# ---------------------------------------------------------------- 3. against ij1's source
def test_the_off_by_one_is_a_one_based_frame_in_a_zero_based_loop():
    """`:172-177` and `:189`, read out of the pinned tree."""
    assert java_line(172) == "int f1 = 0;"
    assert java_line(173) == "int f2 = imp.getNFrames()-1;"
    assert java_line(177) == "f1 = f2 = imp.getFrame();"
    assert "f+1, f+1" in java_line(189)


def test_the_z_arms_range_replaced_two_lines_that_are_still_in_the_file():
    """`:702-705`, and the two lines X and Y still use."""
    assert java_line(702) == "//zmax = zcenter + projwidth/2;"
    assert java_line(703) == "//zmin = zcenter - projwidth/2;"
    assert java_line(704) == "zmax = (int)((nSlices-1)*sliceInterval+0.5) - zcenter;"
    assert java_line(705) == "zmin = -zcenter;"
    assert java_line(508) == "zmax = zcenter + projheight/2;"
    assert java_line(608) == "zmax = zcenter + projwidth/2;"


def test_the_two_smaller_readings_are_the_lines_this_module_cites():
    """`:333`'s one-sided evening and `:463`'s field read inside a method with a parameter."""
    assert java_line(333) == "if ((projwidth%2)==1)"
    assert java_line(263) == "private  ImagePlus doProjections(ImagePlus imp) {"
    assert java_line(463) == "ColorModel cm = imp.getProcessor().getColorModel();"
    assert java_line(786) == 'if (imp.getBitDepth()==16 || imp.getBitDepth()==32)'
    assert java_line(787) == 'IJ.run(imp, "8-bit", "");'


def test_the_java_class_is_the_length_this_module_claims():
    """870 lines. A module docstring carrying a count needs something that derives it."""
    assert len(java_lines()) == 870


# ---------------------------------------------------------------- 4. the mutants
#
# Nine decisions, each deleted and the whole reference re-diffed. **The counts are read off the
# run**, which is #338's lesson: a figure taken from a scratch probe rather than from the
# shipped derivation is wrong by the time the tool runs.
def _mutant_cells(target, name, value) -> int:
    """How many cells move when one decision is deleted.

    **The patch is put back before the count is returned**, and that is not tidiness: with
    `monkeypatch.setattr`, whose undo runs at *teardown*, the second mutant would measure
    itself on top of the first.
    """
    original = getattr(target, name)
    setattr(target, name, value)
    ps._CASES.clear()
    moved = 0
    try:
        for row in REFERENCE:
            answers = ps.case_answers(row)
            if answers.get("gated"):
                continue
            got = answers.get(row["field"], ps.MISSING)
            if not ps.agrees(ps.unescape(row["value"]), got):
                moved += 1
    finally:
        setattr(target, name, original)
        ps._CASES.clear()
    return moved


def _floor_dividing_idiv(a, b):
    """`_idiv` with Java's truncation written as Python's floor — the `//` a port reaches for."""
    if b == 0:
        raise ZeroDivisionError("/ by zero")
    return a // b


def _idiv_that_answers_zero(a, b):
    """`_idiv` with the zero divisor swallowed — the guard a port adds to stop a crash."""
    if b == 0:
        return 0
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def _clamping_byte(value: int) -> int:
    """`(byte)` written as a clamp — what a reader supplies when a sum might exceed 255."""
    return 0 if value < 0 else (255 if value > 255 else value)


def _identity_short(value: int) -> int:
    """`(short)` deleted — the buffers as plain ints."""
    return value


def _frame_repaired(imp) -> int:
    """`:177` with the `- 1` that would make it agree with `f1 = 0` three lines above."""
    return imp.position[2] - 1


def _z_extent_like_the_other_two_arms(n_slices, slice_interval, zcenter):
    """`:704-705` replaced by `:702-703`, the two lines still commented out above them.

    `projwidth/2` is not in scope here, so the repair is written as the thing those lines make
    true — a range that cannot collapse — with `zcenter` standing in for the half-width. What
    the mutant scores is *"the z arm stops taking its range off the slice count"*, which is the
    decision; the exact half-width is the arm's and not the finding's.
    """
    return (zcenter, -zcenter)


def _round_as_math_round(value: float) -> int:
    """`(int)(x+0.5)` written `Math.round(x)` — the same for positives and not for negatives."""
    return int(math.floor(value + 0.5))


def _roi_ignoring_is_area(imp):
    """`getProcessor`'s `ip.setRoi(roi.getBounds())` without the `roi.isArea()` beside it."""
    if imp.roi is None:
        return (0, 0, imp.width, imp.height)
    return imp.roi.bounds_rect()


def _no_evening(projwidth: int) -> int:
    """`:333-334` deleted — `projwidth` left odd where ij1 bumps it."""
    return projwidth


#: Read off the run. Each entry is `(target, attribute, replacement, cells)`.
#:
#: **Two of the nine read zero and they are here on purpose.** `_byte` and `_short` are ij1's
#: narrowing casts, and no cell of this reference reaches either: the module docstring's fifth
#: finding is why the depth cue cannot overflow a byte, and no z coordinate here reaches 16
#: bits. A zero that means *"the geometry forbids it"* is worth pinning, because the day a
#: specimen makes one of them non-zero is the day that paragraph needs rewriting.
MUTANTS = (
    # **The largest of the nine, and it is the one decision ij1 gives no reason for.** Every
    # specimen here has an odd `projwidth` before the bump, so deleting `:333-334` moves the
    # width of nearly every projection — and, on one degenerate selection, moves a click from
    # producing a 2-wide image to dividing by zero.
    (pj, "_even_width", _no_evening, 123),
    (pj, "_idiv", _floor_dividing_idiv, 11),
    (pj, "_idiv", _idiv_that_answers_zero, 2),
    (pj, "_z_extent", _z_extent_like_the_other_two_arms, 7),
    (pj, "_processor_roi", _roi_ignoring_is_area, 5),
    (pj, "_first_frame", _frame_repaired, 2),
    (pj, "_round_half_up", _round_as_math_round, 2),
    (pj, "_byte", _clamping_byte, 0),
    (pj, "_short", _identity_short, 0),
)


@pytest.mark.parametrize("target,name,value,cells", MUTANTS,
                         ids=[f"{m[1]}-{m[2].__name__}" for m in MUTANTS])
def test_the_mutants_each_move_the_cells_they_own(target, name, value, cells):
    """Deleting one decision moves this many recorded cells."""
    assert _mutant_cells(target, name, value) == cells


# ---------------------------------------------------------------- 5. the menu
def test_the_row_is_registered_and_the_click_produces_a_stack():
    """The label ij1 draws, the class this module registers, and the door run through it."""
    assert pj.MENU_ROWS == {LABEL: ""}
    assert pj.MENU_COMMAND is pj.Projector
    assert not hasattr(pj, "MENU_GAPS"), "the row runs; it waits on no mechanism"
    assert not hasattr(pj, "BUILT_LABELS"), "one label, so no per-label table"
    assert executer.MECHANISM_GAPS.get(LABEL) is None

    ps._reset()
    imp = ps.image("z8", "raw", "none")
    WindowManager.set_current_image(imp)
    macro.set_options("", threading.current_thread())
    executer.Executer(LABEL).run()
    out = WindowManager.current_image
    assert out is not imp
    assert out.title == "Projections of z8"
    assert (out.width, out.height, out.stack_size()) == (10, 5, 36)
    assert ps.digest(ps._volume(out)) == cell("project", "z8", "raw", "none", "(none)",
                                              "out.md5")


def test_the_props_entry_is_the_one_the_module_names():
    """`stacks13`, a quoted label and a bare class — so the argument is the empty string."""
    props = (ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'stacks13="3D Project...",ij.plugin.Projector' in props
    assert pj.MENU_ROWS[LABEL] == "", "no parentheses in the props value, so no argument"
