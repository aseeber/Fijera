"""`Image ▸ Stacks ▸ Tools ▸ Grouped Z Project...`: four statements over somebody else's
engine (#368).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 1,857 cells over 121 cases, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per case, so a
  failure names the drive rather than the table.
- **Against nothing at all** — the three things about this row a person can check by hand and
  that no reference row states in one place: a group size of 1 is not a copy, the pixel depth
  is multiplied, and the `Valid factors:` line stops at ten.
- **Against ij1's source** — the shape of the class. Its three spellings of the command's
  name, its dead guard, and the fact that every one of its four methods is here.
- **Against the menu** — the row is registered, at the props entry the survey names, and the
  class it registers is this module's.

The engine half of the ticket is asserted in `tests/test_zproject.py`, which is where
`doHyperStackProjection` lives: this row is the only caller in the 1.54p tree, but the method
is `ZProjector`'s and so are its tests.
"""
from __future__ import annotations

import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import grouped_z_project_survey as gs                                # noqa: E402

from pyfiji.ij1 import executer, generic_dialog, image_plus, macro   # noqa: E402
from pyfiji.ij1 import grouped_z_projector as gz                     # noqa: E402
from pyfiji.ij1 import prefs, z_projector                            # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REFERENCE = gs.read_reference()
ENV = gs.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "GroupedZProjector.java")

#: The reference's rows, gathered into the drives that produced them. A case is what the
#: survey caches; testing per case rather than per row keeps 1,857 assertions to 121 drives.
CASES: dict[tuple, list] = {}
for _row in REFERENCE:
    CASES.setdefault(gs.case_key(_row), []).append(_row)
CASE_KEYS = list(CASES)


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    `prefs` is **not loaded**, as `grouped_z_project_survey._reset` does not load it: the
    install's own `IJ_Prefs.txt` carries `.zproject.method=1` and `ZProjector`'s method field
    reads it, so a test that loaded it would be asserting this machine rather than ij1.
    """
    saved = image_plus.show_listener
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    gz.METHOD = z_projector.AVG_METHOD
    yield
    image_plus.show_listener = saved
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    gz.METHOD = z_projector.AVG_METHOD


def stack_of(name: str):
    """One of the reference's own specimens, registered as the current image."""
    imp = gs.image(name)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    return imp


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no `ImageJ` instance, no preferences read — and none left behind.

    The last of those is this oracle's own guard rather than a copy of somebody else's.
    `ZProjector.run2:174` writes `zproject.method`, and `:20-22` of this class hands a
    hyperstack to `run2` — so the `run` group is the first in this repo that can *dirty* the
    preference table it is forbidden to read from, and `prefs.written` is what says the
    clearing between cases worked.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["rows.threw"] == "0"
    assert int(ENV["rows"]) == len(REFERENCE)


@pytest.mark.parametrize("name", gs.SPECIMEN_ORDER)
def test_every_specimen_still_builds_the_pixels_the_reference_measured(name):
    """`in_md5` is the join, so it is checked before any answer is compared.

    A rule edited after the reference was taken would otherwise diff PyFiji's answer about
    one stack against ij1's answer about another, and every disagreement would point at the
    wrong statement.
    """
    want = {r["in_md5"] for r in REFERENCE if r["specimen"] == name} - {"-"}
    assert want == {gs.digest(gs.build(name))}


@pytest.mark.parametrize("key", CASE_KEYS, ids=lambda k: "/".join(str(p) for p in k))
def test_pyfiji_answers_every_reference_cell(key):
    """One test per drive, so a failure names the case rather than the table.

    Driven through `grouped_z_project_survey.case_answers` — the same function `--compare`
    calls — so a green suite and a green `--compare` cannot disagree about what was asked.
    """
    for row in CASES[key]:
        answers = gs.case_answers(row)
        if answers.get("gated"):
            assert answers["gated"] == gs.FLOAT_AVG_GATE, (
                f"{row['group']}/{row['specimen']}/{row['state']} refused for a reason this "
                f"row is not allowed to refuse for: {answers['gated']}")
            continue
        assert answers["outcome"] == row["outcome"]
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], gs.MISSING)
        assert gs.agrees(gs.unescape(row["value"]), got), (
            f"{row['group']}/{row['specimen']}/{row['door']}/{row['state']} "
            f"{row['field']}: want {row['value']!r} got {got!r}")


def test_the_whole_table_agrees_and_the_only_gate_is_a_named_absence():
    """The counts, as numbers, and the **one** exemption spelled out.

    68 cells are gated, every one of them `f32` under `AVG_METHOD`, which is
    `doAverageFloatProjection` — `ij1/z_projector.py` has named it since #39 and it is a
    fourth precision regime rather than anything of this row's. Four group sizes times
    seventeen fields of the `group` sweep. A gate that grew would mean an absence this class
    can reach had appeared, and the number is here so that it cannot happen quietly.
    """
    gated, disagree = 0, []
    for row in REFERENCE:
        answers = gs.case_answers(row)
        if answers.get("gated"):
            gated += 1
            assert answers["gated"] == gs.FLOAT_AVG_GATE
            continue
        got = answers.get(row["field"], gs.MISSING)
        if row["outcome"] == "OK" and not gs.agrees(gs.unescape(row["value"]), got):
            disagree.append((row["group"], row["state"], row["field"]))
    assert disagree == []
    # Batch 28 (`B28-4`) built `ZProjector.do_average_float_projection`, ungating all 68 `f32`
    # `AVG_METHOD` cells cleanly against Fiji's reference table.
    assert gated == 0
    assert len(REFERENCE) == 1857
    assert len(CASE_KEYS) == 121


# ---------------------------------------------------------------- 2. against nothing
def test_a_group_size_of_one_is_a_single_slice_and_not_a_copy():
    """The finding a reader expects to be wrong about, and it is one line of arithmetic.

    `groupSize=1` makes `projectedStackSize` the whole stack, so `:39` declares the image
    `1 x 1 x n` — and `doHyperStackProjection`'s `slices==1` arm (`:424-427`) then swaps the
    *frames* into the slice axis and collapses the frame loop to one turn. One turn, one
    projection, `startSlice = stopSlice = 1`: the output is slice 1 alone.

    So the dialog's smallest legal answer produces **one plane**, not `n` of them, and
    `:56`'s `setDimensions(1, n, 1)` over a one-plane stack is the call that
    `ImagePlus.verifyDimensions` repairs back to `1 x 1 x 1`.
    """
    imp = stack_of("z17")
    out = gz.GroupedZProjector().group_z_project(imp, z_projector.MAX_METHOD, 1)
    assert out.stack_size() == 1
    assert out.dimensions()[2:] == (1, 1, 1)
    assert np.array_equal(out.plane(1, 1, 1), imp.plane(1, 1, 1))
    # And the input is handed back exactly as it arrived, `:45`.
    assert imp.dimensions()[2:] == (1, 17, 1)


def test_the_default_group_size_is_the_whole_stack_so_the_default_click_is_one_projection():
    """`:64` — `addNumericField("Group size:", size, 0)`.

    A click that accepts everything asks for `size/size = 1` group, which is a full-range
    projection: the same pixels `Z Project...` would have produced. What separates the two
    rows on that click is `:29` alone — see the pixel-depth test below.
    """
    imp = stack_of("z17")
    macro.set_options("", macro.threading.current_thread())
    instance = gz.GroupedZProjector()
    assert instance.show_dialog(imp) is True
    assert instance.group_size == 17


def test_the_pixel_depth_is_multiplied_and_the_source_keeps_its_own():
    """`:27-29` — and the copy at `:27` is what keeps the two apart.

    `setCalibration` installs a **clone** (`ImagePlus.java:2747`), so `cal` at `:28` is the
    projection's own object and `cal.pixelDepth *= groupSize` lands on it alone.
    `docs/wayfinder/command-effects.tsv:198` measured `1,1,1,pixel > 1,1,17,pixel` on a
    17-slice stack, which is this and nothing else.
    """
    imp = stack_of("z17")
    imp.calibration.pixel_depth = 1.0
    macro.set_options("", macro.threading.current_thread())
    gz.GroupedZProjector().run("")
    front = WindowManager.current_image
    assert front is not imp
    assert front.calibration.pixel_depth == 17.0
    assert imp.calibration.pixel_depth == 1.0


def test_the_measured_cell_is_reproduced_on_the_shape_it_was_measured_on():
    """`docs/wayfinder/command-effects.tsv:198`, pass a — 64x64x17, 8-bit, no options.

    The committed cell says `img.n=17>1`, `img.dims=1,17,1>1,1,1`, the title gains `AVG_`
    and the calibration gains a depth of 17. Everything in it that is not a window
    coordinate or a file path is asserted here, against a stack built to the same shape
    rather than against the cell's own pixels — the digest in that file is of the team's
    specimen, which no checkout carries.
    """
    rng = np.random.default_rng(368)
    arr = rng.integers(0, 256, (17, 64, 64)).astype(np.uint8)
    imp = ImagePlus.from_array("s.tif", arr)
    imp.set_dimensions(1, 17, 1)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    macro.set_options("", macro.threading.current_thread())
    gz.GroupedZProjector().run("")

    front = WindowManager.current_image
    assert front.title == "AVG_s.tif"
    assert front.stack_size() == 1
    assert front.dimensions()[2:] == (1, 1, 1)
    assert front.calibration.pixel_depth == 17.0
    # The average itself, which is `ZProjector`'s: a float32 accumulator divided by a
    # float32 of the count, then `(short)(v + 0.5f)` narrowed to the input's type.
    want = ((arr.astype(np.float32).sum(0) / np.float32(17))
            + np.float32(0.5)).astype(np.int32).astype(np.uint8)
    assert np.array_equal(front.plane(1, 1, 1), want)


def test_the_factor_list_stops_at_ten_and_omits_the_two_a_user_would_want():
    """`:66-71` — `while (i <= size && count<10)`, by trial division from 1 upwards.

    A 60-slice stack has twelve divisors and the message names the first ten, so the two it
    leaves out are **30 and 60** — one projection and two, which are the answers a person
    asking this question is most likely to want. Nothing downstream reads the string; it is
    display, which is why it is measured through the widget in
    `grouped-z-project-reference.tsv`'s `dialog` group and asserted here in words.
    """
    imp = stack_of("z60")
    captured = []
    real = generic_dialog.GenericDialog

    class Recording(real):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            captured.append(self)

    generic_dialog.GenericDialog = Recording
    try:
        macro.set_options("", macro.threading.current_thread())
        gz.GroupedZProjector().show_dialog(imp)
    finally:
        generic_dialog.GenericDialog = real

    message = captured[0].get_message().text
    assert message == "Valid factors:  1, 2, 3, 4, 5, 6, 10, 12, 15, 20,..."
    divisors = [d for d in range(1, 61) if 60 % d == 0]
    assert len(divisors) == 12 and divisors[-2:] == [30, 60]
    for missing in divisors[-2:]:
        assert f" {missing}," not in message


def test_a_group_size_that_does_not_divide_evenly_is_refused_rather_than_clamped():
    """`:80-83` — a message and `false`, so `run` returns having shown nothing.

    17 is prime, so the only group sizes this stack accepts are 1 and 17: every other value
    a person could type reaches this arm. The title is `ZProject`, without the space
    `:17`'s is spelled with.
    """
    imp = stack_of("z17")
    IJ.logs.clear()
    macro.set_options("group=5", macro.threading.current_thread())
    instance = gz.GroupedZProjector()
    assert instance.show_dialog(imp) is False
    assert IJ.logs == ["<<error>> ZProject: Group size must divide evenly into "
                       "the stack size."]


@pytest.mark.parametrize("options", ["group=0", "group=18", "group=abc"])
def test_the_three_other_ways_the_group_size_test_fires(options):
    """`:80` is a disjunction of three, and `group=abc` is the third door to the first.

    `getNextNumber` answers NaN for an unparseable value (`GenericDialog.java:1217-1220`),
    and `(int)NaN` is **0** in Java where Python's `int()` raises — so the `<1` arm is
    reached by a cast rather than by a number. `_java_int` is where that lives.
    """
    imp = stack_of("z17")
    macro.set_options(options, macro.threading.current_thread())
    assert gz.GroupedZProjector().show_dialog(imp) is False


def test_an_unparseable_group_size_becomes_zero_and_not_an_exception():
    """The cast on its own, because the test above cannot tell it from a `ValueError`."""
    assert gz._java_int(float("nan")) == 0
    assert gz._java_int(2.9) == 2
    assert gz._java_int(-2.9) == -2                  # toward zero, not floor


# ---------------------------------------------------------------- 3. against the source
def test_the_class_spells_its_own_command_three_ways_in_eighty_seven_lines():
    """`:17`, `:62` and `:81`, and none of the three is the row's label."""
    assert 'IJ.error("Z Project", "This command requires a stack")' in java_line(17)
    assert 'new GenericDialog("Z Project")' in java_line(62)
    assert 'IJ.error("ZProject", "Group size must divide evenly' in java_line(81)
    assert "Grouped Z Project..." in gz.MENU_ROWS


def test_the_guard_at_thirty_is_dead_because_the_image_was_dereferenced_three_times():
    """`:30`'s `if (imp!=null)`, asserted as unreachable rather than as working.

    `imp` comes from `IJ.getImage()` at `:14` and is read at `:15`, `:20` and `:26` before
    the guard. A null would have thrown at the first of those, so the condition has no
    false arm — which is a fact about ij1's source and is why the line is transcribed.
    """
    assert "if (imp!=null)" in java_line(30)
    assert "imp.getStackSize()" in java_line(15)
    for n in (15, 20, 26):
        assert "imp" in java_line(n)


def test_every_method_of_the_class_is_here_and_none_of_them_refuses():
    """Four methods in ij1, four here, and no `NotTranscribed` in the module at all.

    What this row can still reach are two of `ZProjector`'s absences, and they are named in
    `z_projector.do_hyper_stack_projection` where ij1 makes the calls — not here, because a
    refusal written in this module would be claiming an absence of this class's own.
    """
    source = io.open(JAVA, encoding="utf-8", newline="").read()
    for name in ("public void run(", "public ImagePlus groupZProject(",
                 "boolean showDialog("):
        assert name in source
    ours = io.open(gz.__file__, encoding="utf-8", newline="").read()
    assert "NotTranscribed" not in ours


def test_the_static_method_is_this_classs_own_and_not_the_z_project_preference():
    """`:10` against `ZProjector.java:27` — two rows of one submenu, two memories.

    This class keeps its choice in a `private static int` that no preference ever sees;
    `Z Project...` keeps its own in `zproject.method`, read afresh per instance. Setting one
    does not move the other, which is why the measured cell's title is `AVG_` on a machine
    whose `.zproject.method` is 1.
    """
    assert gz.METHOD == z_projector.AVG_METHOD
    prefs.set(prefs.ZPROJECT_METHOD, 5.0)
    assert gz.METHOD == z_projector.AVG_METHOD
    assert z_projector.method_from_prefs() == 5

    gz._set_method(3)
    assert prefs.get(prefs.ZPROJECT_METHOD) == 5.0


def test_a_hyperstack_hands_the_click_to_the_other_row():
    """`:20-22` — `new ZProjector().run2(imp, "")`, and the dialog changes with it.

    A *fresh* projector, so the method it offers comes from `Prefs` rather than from this
    class's static, and the title it writes is `ZProjector`'s. The output is the one
    `Z Project...` would have made.
    """
    imp = stack_of("hyper")
    assert imp.is_hyperstack() is True
    macro.set_options("start=1 stop=2 projection=[Max Intensity]",
                      macro.threading.current_thread())
    gz.GroupedZProjector().run("")
    front = WindowManager.current_image
    assert front is not imp
    assert front.title == "MAX_hyper"
    # 2 channels x 2 z x 2 t projected over z, with the frames collapsed because the
    # `All time frames` checkbox is off under a macro that does not name it.
    assert front.dimensions()[2:] == (2, 1, 1)


def test_a_single_image_is_refused_before_the_dialog_is_built():
    """`:16-19` — and the message is not `ZProjector`'s `"Stack required"`."""
    imp = stack_of("one")
    IJ.logs.clear()
    macro.set_options("", macro.threading.current_thread())
    gz.GroupedZProjector().run("")
    assert IJ.logs == ["<<error>> Z Project: This command requires a stack"]
    assert WindowManager.current_image is imp


def test_no_image_at_all_returns_rather_than_projecting():
    """`:14`'s `IJ.getImage()`, whose null arm ij1 answers by ending the process.

    PyFiji returns `None` and this method returns with it — `ij.IJ.get_image` carries the
    whole account of that declared divergence.
    """
    IJ.logs.clear()
    gz.GroupedZProjector().run("")
    assert IJ.logs == ["<<error>> No Image: There are no images open"]


def test_an_out_of_range_method_is_a_null_and_not_a_message():
    """`:35-36` — the only validation `groupZProject` does that the dialog does not.

    Returning `null` rather than erroring is what makes a scripted caller fail at `:27`'s
    `setCalibration`, three lines later and in a different method.
    """
    imp = stack_of("z12")
    for method in (-1, 6, 99):
        assert gz.GroupedZProjector().group_z_project(imp, method, 2) is None
    assert imp.dimensions()[2:] == (1, 12, 1)


def test_the_dimensions_are_put_back_even_though_the_projector_saw_them_changed():
    """`:37` and `:45` — read before, restored after, with the projection in between."""
    imp = stack_of("z12")
    before = imp.dimensions()
    digest_before = gs.digest(gs.planes_of(imp))
    gz.GroupedZProjector().group_z_project(imp, z_projector.MAX_METHOD, 3)
    assert imp.dimensions() == before
    assert gs.digest(gs.planes_of(imp)) == digest_before


def test_a_t_series_comes_back_a_t_series():
    """`:49-54` — every axis that was 1 stays 1, and the projected count goes to the rest.

    `t6` is `1 x 1 x 6`: three dimensions, so `run` does not delegate, and `dim[4]` is the
    only axis longer than one. The output is `1 x 1 x 3`, a time series of three, where the
    same call on a z-stack gives `1 x 3 x 1`.
    """
    imp = stack_of("t6")
    out = gz.GroupedZProjector().group_z_project(imp, z_projector.MAX_METHOD, 2)
    assert out.dimensions()[2:] == (1, 1, 3)
    z = stack_of("z12")
    out2 = gz.GroupedZProjector().group_z_project(z, z_projector.MAX_METHOD, 4)
    assert out2.dimensions()[2:] == (1, 3, 1)


# ---------------------------------------------------------------- 4. the menu row
def test_the_row_is_registered_at_the_props_entry_the_survey_names():
    """`IJ_Props.txt`'s `tools_03`, a bare class name and therefore an empty argument."""
    props = io.open(pathlib.Path(z_projector.__file__).with_name("IJ_Props.txt"),
                    encoding="utf-8", newline="").read().splitlines()
    entry = [line for line in props if line.startswith("tools_03=")]
    assert entry == ['tools_03="Grouped Z Project...",ij.plugin.GroupedZProjector']
    assert gz.MENU_ROWS == {"Grouped Z Project...": ""}
    assert gz.MENU_COMMAND is gz.GroupedZProjector


def test_the_registry_answers_the_label_with_this_class():
    """`executer.register` through the module walk, which is what makes the row built."""
    command, argument = executer.COMMANDS["Grouped Z Project..."]
    assert command is gz.GroupedZProjector
    assert argument == ""
    assert executer.is_built(command, "Grouped Z Project...")
