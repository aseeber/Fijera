"""`Image ▸ Stacks ▸ Tools  ▸ Reduce...`: every n-th slice, and one axis rescaled of two (#390).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 572 cells over 44 calls, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per call, so a
  failure names the drive rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand and that no
  single reference row states: the T arm rescales nothing, `Calibration.scaled()` cannot see the
  frame interval, the progress fraction passes 1.0 on every hyperstack including the identity
  reduction, `reduceStack` reports no progress at all, and a zero raises through one door and
  would hang through the other.
- **Against ij1's source** — the shape of the class. The `VirtualStack` block this port replaces
  with a comment, the two locals it declares and never reads, the commented-out `:93` that is
  the only reader of one of them, and the fact that every one of its four methods is here.
- **Against the menu** — the row is registered at the props entry the module names, a click
  reaches a real reduction, and the two things a click can refuse.

Unlike `tests/test_stack_combiner.py`, the reference here reaches `run`: `GenericDialog`
`dispose()`s instead of showing when `Macro.getOptions()` answers, so the click is measured and
not read. What is *not* measured is `reduceStack` with a zero factor, which is an unbounded loop
— `docs/wayfinder/stack-reducer-rows.md` §5 — and every assertion about it below is against
ij1's source.
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import stack_reducer_survey as ss                                    # noqa: E402

from pyfiji.ij1 import executer, image_stack, macro, prefs           # noqa: E402
from pyfiji.ij1 import stack_reducer as sr                           # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import java_int_cast                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REFERENCE = ss.read_reference()
ENV = ss.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "StackReducer.java")

#: One key per reference row — the table is one row per call already, so the parametrisation is
#: the table itself rather than a gathering of it.
CASE_NAMES = [r["case"] for r in REFERENCE]
ROWS = {r["case"]: r for r in REFERENCE}


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after — **and the static too, here**.

    `stack_reducer._factor` is `StackReducer.java:11`'s `private static int factor`, and a test
    process outlives a click where ij1's JVM does not. Tier 1's own driver does **not** reset it
    between cases (that is the whole of §6 of the rows doc), so this fixture resets it around
    each *test*: `ss.all_answers` runs one ordered pass inside the first test that asks for it
    and is memoised, so the fixture cannot reach inside that pass.

    **`prefs` is reset and not loaded**, which is #89's rule and is load-bearing rather than
    hygiene: `prefs.load(None)` runs ij1's own search and finds the install's real
    `IJ_Prefs.txt`. The oracle records `prefs.keysBefore`/`keysAfter` so the pair is checkable.
    """
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    sr.reset()
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.last_error_message = None
    yield
    WindowManager.reset()
    macro.reset()
    sr.reset()
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.last_error_message = None


# ---------------------------------------------------------------------------
# Tier 1 — against the committed reference
# ---------------------------------------------------------------------------

def test_the_reference_is_the_run_its_env_table_describes():
    """The nine cells that say this table measured ij1 rather than this desktop."""
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["ij.version"] == "1.54p"
    assert ENV["ij.instance"] == "false"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.keysAfter"] == "0"
    assert ENV["threads.timed.out"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["frames.up"] == "0"
    assert int(ENV["rows"]) == len(REFERENCE) == int(ENV["cases"])


def test_there_is_no_constructed_window_cell_and_the_absence_is_the_reading():
    """**`windows.constructed` is deliberately not a column**, and this pins the absence.

    #408's env table carries it beside `windows.open` and reads it as *the number of dialogs
    the run built*. This oracle builds twelve on every run and four runs of it answered 12, 9,
    11 and 6, because `java.awt.Window.getWindows()` holds a disposed window until it is
    **collected**. A cell whose value is the garbage collector's would churn the committed
    table on every re-measure and would say nothing about the screen, so what says that —
    `isShowing()`, which is `windows.open` — is the only one here.
    """
    assert "windows.constructed" not in ENV
    assert ENV["windows.open"] == "0"


def test_the_static_the_dialog_remembers_starts_at_two_on_both_sides():
    """`:11`'s field initialiser, read off the JVM and off the module."""
    assert ENV["factor.static.initial"] == "2"
    assert sr._factor == 2
    assert java_line(11) == "private static int factor = 2;"


@pytest.mark.parametrize("name", ss.SPECIMEN_ORDER)
def test_every_specimen_still_builds_the_pixels_the_reference_measured(name):
    """The join, per specimen — `build` here against `buildSpecimen` there.

    Two spellings of one recipe, and a reference that graded only the reducer would report a
    plane landing one slice over as a disagreement about the reducer.
    """
    assert ss.digest(name) == ENV[f"pixels.{name}"]


@pytest.mark.parametrize("name", CASE_NAMES)
def test_pyfiji_answers_every_reference_cell(name):
    """One test per call, through `stack_reducer_survey.all_answers`.

    The **same** memoised pass `--compare` reads, so a green suite and a green `--compare`
    cannot disagree about what was asked — and, more to the point here, cannot disagree about
    the order the cases ran in, which `memory2` depends on.
    """
    row = ROWS[name]
    mine = ss.all_answers()[name]
    for column in ss.ANSWERS:
        assert mine.get(column, ss.MISSING) == row[column], f"{name} {column}"


def test_the_whole_table_agrees_and_the_counts_are_what_the_oracle_wrote():
    assert len(REFERENCE) == 44
    assert len(ss.CASES) == 44
    assert int(ENV["cases.threw"]) == 3
    assert sum(1 for r in REFERENCE if r["outcome"] == "THREW") == 3
    assert int(ENV["rows.threw"]) == 0
    assert len(REFERENCE) * len(ss.ANSWERS) == 572
    assert ss.compare() == 0


def test_the_three_doors_are_all_driven():
    """A table that measured only the public methods would never reach `:20`'s refusal."""
    doors = {c["door"] for c in ss.CASES.values()}
    assert doors == {"stack", "hyper", "run", "run.noimage"}
    assert sum(1 for c in ss.CASES.values() if c["door"] == "stack") == 13
    assert sum(1 for c in ss.CASES.values() if c["door"] == "hyper") == 15
    assert sum(1 for c in ss.CASES.values() if c["door"].startswith("run")) == 16


# ---------------------------------------------------------------------------
# Tier 2 — against nothing at all
# ---------------------------------------------------------------------------

def test_the_z_arm_rescales_the_depth_and_the_t_arm_rescales_nothing():
    """§1 — one specimen, one boolean apart, and only one of the two moves a number."""
    z = ss.all_answers()["hcal.z2"]
    t = ss.all_answers()["hcal.t2"]
    assert z["cal"] == "0.5,0.5,4.0,micron,0.5,sec"
    assert t["cal"] == "0.5,0.5,2.0,micron,0.5,sec"
    assert z["size"] == "16" and t["size"] == "12"
    assert z["scaled"] == t["scaled"] == "true"
    # `frameInterval` is not mentioned anywhere in the class, so the T arm's own axis is the
    # one number neither arm touches.
    assert "frameInterval" not in io.open(JAVA, encoding="utf-8").read()


def test_scaled_cannot_see_the_frame_interval_so_a_movie_is_not_calibrated():
    """§2 — `tcal8` is a six-frame movie with a frame interval and `scaled()` says false."""
    before = ss.image("tcal8")
    assert before.calibration.frame_interval == 0.5
    assert before.calibration.scaled() is False
    after = ss.all_answers()["tcal8.f2"]
    assert after["scaled"] == "false"
    assert after["cal"] == "1.0,1.0,1.0,pixel,0.5,sec"
    assert after["size"] == "3" and after["dims"] == "1,1,3"


def test_the_progress_fraction_passes_one_on_every_hyperstack_including_the_identity():
    """§3 — the source index against the destination count, plus `show(int,int)`'s `+1`."""
    last = {name: float(ss.all_answers()[name]["progress"].strip("[]").split(", ")[-2])
            for name in ("hzt.z1", "hzt.z2", "hzt.z3", "s8.hyper2")}
    assert last["hzt.z1"] == 25 / 24
    assert last["hzt.z2"] == 25 / 16
    assert last["hzt.z3"] == 21 / 8
    assert last["s8.hyper2"] == 2.0
    # and `:102`'s reset is the last call on every one of them
    for name in last:
        assert ss.all_answers()[name]["progress"].endswith(", 1.0]")


def test_one_of_the_two_methods_reports_no_progress_at_all():
    """§3's other half — `:62` is guarded on `virtual` and `:91` is not."""
    assert ss.all_answers()["s8.f2"]["progress"] == "[]"
    assert ss.all_answers()["s8.hyper2"]["progress"] == "[0.5, 1.0, 1.5, 2.0, 1.0]"
    assert image_stack.Stack(4, 3, None).is_virtual() is False


def test_a_zero_factor_raises_through_one_door_and_would_hang_through_the_other():
    """§4 — and the second half is asserted against the source, because it cannot be run."""
    for name in ("hzt.f0z", "hzt.f0t"):
        assert ss.all_answers()[name]["outcome"] == "THREW"
        # the image is untouched: the division is before the loop
        assert ss.all_answers()[name]["size"] == "24"
    assert java_line(83).startswith("int slices2 = slices/zfactor")
    assert java_line(84).startswith("int frames2 = frames/tfactor")
    # `reduceStack`'s loop is `i+=factor` with no guard, so a zero never terminates. Read, not
    # run: `docs/wayfinder/stack-reducer-rows.md` §5 says why no case drives it.
    assert java_line(61) == "for (int i=1; i<=n; i+=factor) {"
    assert "i+=factor" in java_line(61)
    source = io.open(JAVA, encoding="utf-8").read()
    assert "factor = (int) gd.getNextNumber();" in source
    assert "factor<1" not in source and "factor==0" not in source


def test_the_cast_at_fifty_is_the_java_one_and_a_word_in_the_field_becomes_a_zero():
    """§4 — `getNextNumber` answers NaN and JLS §5.1.3 makes it 0, where `int()` raises."""
    assert java_int_cast(float("nan")) == 0
    with pytest.raises(ValueError):
        int(float("nan"))
    answer = ss.all_answers()["run.hzt.nan"]
    assert answer["outcome"] == "THREW"
    assert 'Value or variable name: "abc"' in answer["log"]
    assert answer["factor.after"] == "0"


def test_the_factor_is_memory_and_survives_a_case_that_raised():
    """§6 — two ordered cases, and three more that inherit a zero."""
    assert ss.all_answers()["memory1"]["factor.after"] == "3"
    assert ss.CASES["memory2"]["options"] == "suppress"
    assert ss.all_answers()["memory2"]["factor.after"] == "3"
    # six slices reduced by the factor nobody named on this click
    assert ss.all_answers()["memory2"]["size"] == "2"
    for name in ("run.one8", "run.hcomp", "run.noimage"):
        assert ss.all_answers()[name]["factor.after"] == "0"


def test_both_halves_of_the_refusal_log_and_neither_touches_the_image():
    """§7 — a one-slice image and a composite that is nothing but channels."""
    for name, size in (("run.one8", "1"), ("run.hcomp", "3")):
        answer = ss.all_answers()[name]
        assert answer["log"] == "Stack or hyperstack required\\r\\n"
        assert answer["size"] == size
    assert ss.all_answers()["run.noimage"]["log"] == "There are no images open\\r\\n"
    # and the specimen nothing was current for is untouched
    assert ss.all_answers()["run.noimage"]["size"] == "7"


def test_a_reduction_keeps_the_front_of_each_group_and_carries_the_label():
    """Front-anchored, `1, 1+f, 1+2f …`, and `getSliceLabel` goes across with the plane."""
    assert ss.all_answers()["s8.f3"]["labels"] == "src-1|src-4|src-7"
    assert ss.all_answers()["s8.f3"]["probes"] == "1=0 2=51 3=102"
    # a factor at or above the size leaves exactly one slice
    assert ss.all_answers()["s8.f7"]["size"] == "1"
    assert ss.all_answers()["s8.f10"]["size"] == "1"
    assert ss.all_answers()["s8.f10"]["labels"] == "src-1"


def test_the_three_shapes_a_hyperstack_can_have_pick_the_axis_three_ways():
    """`showDialog:39-42` — a question, a forced answer, and an initialiser."""
    # depth and frames both above one: the checkbox is offered and defaults to T
    assert ss.all_answers()["run.hzt.t"]["dims"] == "2,3,2"
    assert ss.all_answers()["run.hzt.z"]["dims"] == "2,2,4"
    # depth only: `:42` writes the field, no checkbox is built, and the key cannot be given
    assert ss.CASES["run.hz"]["options"] == "reduction=2"
    assert ss.all_answers()["run.hz"]["dims"] == "2,3,1"
    # frames only: neither arm fires and `:12`'s false decides it
    assert ss.all_answers()["run.ht"]["dims"] == "2,1,3"


def test_the_round_up_keeps_the_first_slice_of_a_short_last_group():
    """`:83-84` — four frames at factor five come back as one frame, not zero."""
    assert ss.all_answers()["hzt.t5"]["dims"] == "2,3,1"
    assert ss.all_answers()["hzt.t5"]["size"] == "6"
    assert ss.all_answers()["hzt.z3"]["dims"] == "2,1,4"


# ---------------------------------------------------------------------------
# Tier 3 — against ij1's source
# ---------------------------------------------------------------------------

def test_the_virtual_stack_block_is_the_six_lines_the_port_replaces_with_a_comment():
    """§5 — the absence is checked against the pinned source rather than asserted."""
    assert java_line(24) == "if (!hyperstack && (stack instanceof VirtualStack)) {"
    assert java_line(25) == "int previousSize = stack.size();"
    assert java_line(26) == "((VirtualStack)stack).reduce(factor);"
    assert java_line(27) == "if (stack.size()<previousSize)"
    assert java_line(28) == "return;"
    assert java_line(29) == "}"
    port = io.open(pathlib.Path(sr.__file__), encoding="utf-8").read()
    # the call is named in prose and is not a statement
    assert "((VirtualStack)stack).reduce(factor);" in port
    assert "stack.reduce(" not in port
    assert not hasattr(image_stack.Stack, "reduce")


def test_the_two_declared_locals_nothing_reads_are_still_there():
    """`:43` and `:86`, and `:93` — the one statement that reads the second — is commented."""
    assert java_line(43) == "int n = stack.size();"
    assert java_line(86) == "int count = 1;"
    assert java_line(93).startswith("//IJ.log(count++")
    source = io.open(JAVA, encoding="utf-8").read()
    # `count` appears exactly twice: its declaration and the commented log
    assert source.count("count") == 2
    port = io.open(pathlib.Path(sr.__file__), encoding="utf-8").read()
    assert "_n = stack.size()" in port
    assert "_count = 1" in port


def test_the_same_index_is_computed_twice_one_line_apart():
    """`:90` and `:92`, with `:94` reading the first — the pass's one equivalent mutant."""
    assert java_line(90) == "int i = imp.getStackIndex(c, z, t);"
    assert java_line(92) == "ImageProcessor ip = stack.getProcessor(imp.getStackIndex(c, z, t));"
    assert java_line(94) == "stack2.addSlice(stack.getSliceLabel(i), ip);"
    port = io.open(pathlib.Path(sr.__file__), encoding="utf-8").read()
    assert port.count("imp.stack_index(c, z, t)") == 2


def test_the_only_calibration_statement_in_the_class_names_the_depth():
    """§1 and §2, read off the source: one `pixelDepth`, two `scaled()`, no `frameInterval`."""
    source = io.open(JAVA, encoding="utf-8").read()
    assert source.count("pixelDepth") == 2          # :71 and :100
    assert source.count("cal.scaled()") == 2        # the guard on each
    assert "frameInterval" not in source
    assert java_line(71) == "if (cal.scaled()) cal.pixelDepth *= factor;"
    assert java_line(100) == "if (cal.scaled()) cal.pixelDepth *= zfactor;"


def test_every_method_the_class_declares_is_here():
    """Four, derived from the source's tab-prefixed signatures rather than listed twice."""
    signatures = [line.strip() for line in java_lines()
                  if line.startswith("\tpublic ") and line.rstrip().endswith("{")]
    assert signatures == [
        "public void run(String arg) {",
        "public boolean showDialog(ImageStack stack) {",
        "public void reduceStack(ImagePlus imp, int factor) {",
        "public void reduceHyperstack(ImagePlus imp, int factor, boolean reduceSlices) {",
    ]
    for name in ("run", "show_dialog", "reduce_stack", "reduce_hyperstack"):
        assert callable(getattr(sr.StackReducer, name))


# ---------------------------------------------------------------------------
# Tier 4 — against the menu
# ---------------------------------------------------------------------------

def test_the_row_is_registered_at_the_props_entry_the_module_names():
    props = (pathlib.Path(sr.__file__).parent / "IJ_Props.txt")
    lines = io.open(props, encoding="utf-8").read().splitlines()
    assert lines[178] == 'tools_09="Reduce...",ij.plugin.StackReducer'
    assert sr.MENU_ROWS == {"Reduce...": ""}
    assert sr.MENU_COMMAND is sr.StackReducer
    assert executer.COMMANDS["Reduce..."] == (sr.StackReducer, "")
    assert executer.is_built(sr.StackReducer, "Reduce...") is True
    # one label, so no `BUILT_LABELS` is owed
    assert not hasattr(sr, "BUILT_LABELS")


def test_a_click_reaches_a_real_reduction():
    imp = ss.image("s8")
    WindowManager.set_temp_current_image(imp)
    macro.set_options("reduction=3")
    sr.StackReducer().run("")
    macro.set_options(None)
    stack = image_stack.stack_of(imp)
    assert stack.size() == 3
    assert list(stack.labels) == ["src-1", "src-4", "src-7"]
    assert sr._factor == 3
    assert IJ.logs == []


def test_a_click_with_no_image_says_so_and_a_click_on_one_slice_refuses():
    sr.StackReducer().run("")
    assert IJ.logs == ["<<error>> No Image: There are no images open"]
    IJ.logs.clear()
    IJ.last_error_message = None
    imp = ss.image("one8")
    WindowManager.set_temp_current_image(imp)
    macro.set_options("reduction=2")
    sr.StackReducer().run("")
    macro.set_options(None)
    assert IJ.logs == ["<<error>> Stack or hyperstack required"]
    assert image_stack.stack_of(imp).size() == 1
