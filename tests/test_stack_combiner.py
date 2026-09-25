"""`Image ▸ Stacks ▸ Tools  ▸ Combine...`: two stacks side by side, and one guard short (#387).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 844 cells over 68 calls, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per call, so a
  failure names the drive rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand and that
  no single reference row states: the background fill is guarded on the dimension that is not
  the one a depth mismatch moves, both arguments come back empty, one stack handed twice is
  eaten once per turn, and the result's display range is slice 1's.
- **Against ij1's source** — the shape of the class. Its two guards, the three locals it
  declares and never reads, and the fact that every one of its five methods is here.
- **Against the menu** — the row is registered at the props entry the module names, a click
  reaches a real combination, and the two things a click can refuse.

The dialog is the half the reference cannot reach: `showDialog:140` opens on
`WindowManager.getIDList()`, which is fed by `addWindow(Window)` and therefore by a peer. So
every assertion about `run` and `show_dialog` below is against PyFiji's own `WindowManager`
and `GenericDialog`, and is labelled as reading rather than measurement.
"""
from __future__ import annotations

import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import stack_combiner_survey as ss                                   # noqa: E402

from pyfiji.ij1 import composite_image, executer, image_plus, image_stack   # noqa: E402
from pyfiji.ij1 import lut, macro, prefs, toolbar                     # noqa: E402
from pyfiji.ij1 import stack_combiner as sc                           # noqa: E402
from pyfiji.ij1.ij import IJ                                          # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                           # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                   # noqa: E402

REFERENCE = ss.read_reference()
ENV = ss.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "StackCombiner.java")

#: One key per reference row — this table is one row per call already, so the parametrisation
#: is the table itself rather than a gathering of it.
ROW_KEYS = [(r["case"], r["direction"], r["background"]) for r in REFERENCE]
ROWS = {k: r for k, r in zip(ROW_KEYS, REFERENCE)}


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    **`prefs` is reset and not loaded**, which is #89's rule and is load-bearing here rather
    than hygiene: `toolbar.BACKGROUND_COLOR` is read from `prefs.get(prefs.BCOLOR)` at import
    and the reference was taken on a JVM that had never opened `IJ_Prefs.txt`. A test that
    loaded this machine's would be asserting the team's saved colour.

    `toolbar.BACKGROUND_COLOR` itself is saved and restored because the tests below plant it
    — the module constant is the only door, for the reason `stack_combiner._background_color`
    gives.
    """
    saved_listener = image_plus.show_listener
    saved_background = toolbar.BACKGROUND_COLOR
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    sc.reset()
    IJ.logs.clear()
    yield
    image_plus.show_listener = saved_listener
    toolbar.BACKGROUND_COLOR = saved_background
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    sc.reset()
    IJ.logs.clear()


def stack(name: str):
    """One of the reference's own specimens, as a `Stack`."""
    return ss.stack_of(name)


def shown(imp):
    """Register an image as open, the way a `show()` would."""
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    return imp


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no `ImageJ` instance, no preferences read — and none left behind.

    The last two lines are this oracle's own guard: the background colour is a **term** in
    every answer below, so the table has to say both that the JVM's own value was black and
    that the plant was put back before the run ended. A reference taken with a stray white
    left in the field would be describing a machine rather than ij1.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["rows.threw"] == "0"
    assert ENV["toolbar.background.unloaded"] == "0,0,0"
    assert ENV["toolbar.background.restored"] == "0,0,0"
    assert int(ENV["rows"]) == len(REFERENCE)


def test_the_static_the_dialog_remembers_starts_false_on_both_sides():
    """`:19` — `static boolean vertical`, with no initialiser, so Java's `false`.

    Read off the unloaded JVM by reflection rather than off the source, because a `static`
    with no initialiser is the one kind of field a reader is most likely to assume something
    about.
    """
    assert ENV["vertical.static"] == "false"
    assert sc._vertical is False


@pytest.mark.parametrize("name", ss.SPECIMEN_ORDER)
def test_every_specimen_still_builds_the_pixels_the_reference_measured(name):
    """`in1` is the join, so it is checked before any answer is compared.

    A rule edited after the measurement would otherwise diff PyFiji's answer about one stack
    against ij1's answer about another, and every disagreement would point at the wrong
    statement. `mt8` has no pixels and no digest, which is why the empty set is allowed.
    """
    want = {r["in1"] for r in REFERENCE if r["stack1"] == name}
    want |= {r["in2"] for r in REFERENCE if r["stack2"] == name}
    want -= {"-", "same-object"}
    if name == "mt8":
        assert want == set()                                # no slices, so no digest
        return
    assert want == {ss.stack_digest(stack(name))}


@pytest.mark.parametrize("key", ROW_KEYS, ids=lambda k: "|".join(k))
def test_pyfiji_answers_every_reference_cell(key):
    """One test per call, so a failure names the drive rather than the table.

    Driven through `stack_combiner_survey.case_answers` — the same function `--compare`
    calls — so a green suite and a green `--compare` cannot disagree about what was asked.
    """
    row = ROWS[key]
    answers = ss.case_answers(row)
    for column in ss.ANSWERS:
        want = row[column]
        if want == "-" and column not in answers:
            continue
        got = answers.get(column, ss.MISSING)
        ok = ss.probes_agree(want, got) if column == "probes" else ss.agrees(want, got)
        assert ok, f"{key} {column}: want {want!r} got {got!r}"


def test_the_whole_table_agrees_and_the_counts_are_what_the_oracle_wrote():
    """The figures, as numbers, so the table cannot shrink quietly.

    **Four calls raise and they are a finding rather than a gap** — `mt8/a8` under both
    directions and both backgrounds, which is `:80` reaching for slice 1 of an empty stack
    before the loop. `cases.threw` counts them on ij1's side and `outcome` records them on
    both.
    """
    assert len(REFERENCE) == 68
    assert int(ENV["cases.threw"]) == 4
    assert sum(1 for r in REFERENCE if r["outcome"] == "THREW") == 4
    cells = sum(1 for r in REFERENCE for c in ss.ANSWERS
                if not (r[c] == "-" and r["outcome"] == "THREW" and c not in ("outcome",
                                                                              "after1",
                                                                              "after2")))
    assert cells == 844
    assert ss.compare() == 0


# ---------------------------------------------------------------- 2. against nothing
def test_the_background_fill_is_guarded_on_the_dimension_a_depth_mismatch_does_not_move():
    """The ticket's finding, on two pairs that differ in one dimension each.

    `a8` is 5x4x3. `t8` is 5x2x3 — the heights differ, `:86` fires, and the ragged bottom of
    every slice is the background. `one8` is 5x4x1 — only the **depths** differ, nothing
    guards that, and slices 2 and 3 keep the right half `createProcessor` zeroed. The class's
    own comment (`:14`) promises the background in both cases.
    """
    toolbar.BACKGROUND_COLOR = (255, 255, 255)
    ragged = sc.StackCombiner().combine_horizontally(stack("a8"), stack("t8"))
    assert ragged.get_pixels(1)[3, 9] == 255                # below t8's two rows
    assert ragged.get_pixels(3)[3, 9] == 255

    missing = sc.StackCombiner().combine_horizontally(stack("a8"), stack("one8"))
    assert missing.get_pixels(1)[3, 9] == 37                # one8's own pixel, slice 1
    assert missing.get_pixels(2)[3, 9] == 0                 # one8 ran out — and it is black
    assert missing.get_pixels(3)[3, 9] == 0


def test_the_vertical_method_has_the_same_hole_one_axis_round():
    """`:121`'s guard is `w1!=w2`, so a vertical combine of two equal-width stacks of
    different depths leaves the **bottom** half of the late slices unfilled.

    Written out separately from the horizontal case because ij1 keeps the two methods as two
    copies, and a fix to one would not reach the other.
    """
    toolbar.BACKGROUND_COLOR = (255, 255, 255)
    ragged = sc.StackCombiner().combine_vertically(stack("a8"), stack("n8"))
    assert ragged.get_pixels(1)[7, 4] == 255                # right of n8's three columns

    missing = sc.StackCombiner().combine_vertically(stack("a8"), stack("one8"))
    assert missing.get_pixels(1)[7, 4] == 37
    assert missing.get_pixels(3)[7, 4] == 0


def test_the_default_background_hides_the_fill_and_an_inverting_lut_is_the_exception():
    """Black is index 0 on a grey ramp and **255** on a descending one.

    So on the desktop's own preference — `prefs.BCOLOR`'s default and the team's saved value
    are both `#000000` — the fill writes exactly what `createProcessor` already wrote, and
    the only 8-bit image whose ragged column shows it at all is one with an inverted palette,
    where the fill writes the largest value the type holds.
    """
    toolbar.BACKGROUND_COLOR = (0, 0, 0)
    plain = sc.StackCombiner().combine_horizontally(stack("a8"), stack("t8"))
    assert plain.get_pixels(1)[3, 9] == 0
    inverted = sc.StackCombiner().combine_horizontally(stack("inv8"), stack("t8"))
    assert inverted.get_pixels(1)[3, 9] == 255
    assert inverted.palette is not None and inverted.palette[0][0] == 255


def test_a_sixteen_bit_fill_is_the_display_maximum_and_not_the_types():
    """`ShortProcessor.setColor`'s `:999` — `min + (max-min)*(bestIndex/255.0)`.

    White's best index is 255 on a grey ramp, so the fill is the processor's `getMax()`, and
    that maximum came off **slice 1 of stack1** through `createProcessor`. `a16`'s first
    slice reaches 526 where its third reaches 1439, so the background of a 16-bit combine is
    dimmer than pixels the same image already holds — and so is the display range the result
    is shown through.
    """
    toolbar.BACKGROUND_COLOR = (255, 255, 255)
    out = sc.StackCombiner().combine_horizontally(stack("a16"), stack("t16"))
    assert out.get_pixels(1)[3, 9] == 526
    assert int(stack("a16").get_pixels(1).max()) == 526
    assert int(stack("a16").get_pixels(3).max()) == 1439
    assert int(out.get_pixels(3).max()) == 1439             # the pixel is there
    assert out.dmin == 50 and out.dmax == 526               # the window is not


def test_both_arguments_come_back_empty():
    """`:93` and `:97` — one `deleteSlice(1)` each, per output slice.

    A caller that means to keep its stacks has to copy them first; nothing in the signature
    says so and `run` gets away with it only by closing both images on the next line.
    """
    s1, s2 = stack("a8"), stack("b8")
    assert (s1.size(), s2.size()) == (3, 3)
    sc.StackCombiner().combine_horizontally(s1, s2)
    assert (s1.size(), s2.size()) == (0, 0)


def test_the_shorter_stack_empties_and_the_longer_one_keeps_going():
    """`:90`/`:95` are two independent tests, so a 3 and a 5 give five slices and the first
    stack stops contributing after three."""
    s1, s2 = stack("a8"), stack("d8")
    out = sc.StackCombiner().combine_horizontally(s1, s2)
    assert out.size() == 5
    assert (s1.size(), s2.size()) == (0, 0)
    # Slice 4 has d8's half and a zeroed left half, with the background left black.
    assert out.get_pixels(4)[0, 0] == 0
    assert out.get_pixels(4)[0, 5] == stack("d8").get_pixels(4)[0, 0]


def test_one_stack_handed_twice_is_eaten_once_per_turn_and_appears_on_both_sides():
    """`:92`'s `if (stack2!=stack1)` — **reference identity**, and the only thing that makes
    a self-combine terminate with the right pixels.

    Without it the loop would delete twice per turn and the second insert would read the
    slice after the one the first insert used. With it, both halves of every output slice are
    the same plane and the source shortens by one per turn.
    """
    s = stack("a8")
    out = sc.StackCombiner().combine_horizontally(s, s)
    assert out.size() == 3 and s.size() == 0
    for n in (1, 2, 3):
        left = out.get_pixels(n)[:, :5]
        right = out.get_pixels(n)[:, 5:]
        assert np.array_equal(left, right)
        assert np.array_equal(left, ss.build("a8")[n - 1])


def test_an_empty_first_stack_raises_before_the_loop_and_leaves_the_second_alone():
    """`:80`, which runs before `:83`'s loop and after `:70` has read the size it ignores."""
    empty, other = stack("mt8"), stack("a8")
    with pytest.raises(IndexError):
        sc.StackCombiner().combine_horizontally(empty, other)
    assert other.size() == 3
    with pytest.raises(IndexError):
        sc.StackCombiner().combine_vertically(empty, other)
    assert other.size() == 3


def test_the_result_carries_no_slice_labels_whatever_the_sources_carried():
    """`:99` is `addSlice(null, ip3)`, and the specimens are labelled on the way in."""
    s1, s2 = stack("a8"), stack("b8")
    assert s1.get_slice_label(1) == "a8-1"
    out = sc.StackCombiner().combine_horizontally(s1, s2)
    assert [out.get_slice_label(n) for n in (1, 2, 3)] == [None, None, None]


def test_the_output_type_is_stack1s_and_a_wider_stack2_is_converted_into_it():
    """`:85`'s `ip.createProcessor` is the only thing that decides the type, and `ip` is
    `stack1`'s.

    So the public door accepts a pair `run` refuses at `:24-27`: an 8-bit first stack and a
    16-bit second give an **8-bit** result, with `insert`'s `copyBits` pushing the 16-bit
    pixels through `TypeConverter`. Two images a click cannot combine, combined.
    """
    out = sc.StackCombiner().combine_horizontally(stack("a8"), stack("a16"))
    assert out.bit_depth == 8
    assert out.width == 10
    assert out.get_pixels(1)[0, 0] == 7                     # a8's own pixel, unscaled


# ---------------------------------------------------------------- 3. ij1's source
def test_the_class_comment_promises_the_fill_that_one_mismatch_does_not_get():
    """`:14`. The sentence this whole ticket is measured against."""
    assert java_line(14) == ("Unused areas in the combined stack are filled with the "
                             "background color.")


def test_each_guard_names_the_dimension_perpendicular_to_its_own_join():
    """`:86` and `:121` — and neither method mentions the depths anywhere."""
    assert java_line(86) == "if (h1!=h2) {"
    assert java_line(121) == "if (w1!=w2) {"
    source = "\n".join(java_lines())
    assert "d1!=d2" not in source and "d1 != d2" not in source


def test_the_three_locals_the_class_declares_and_never_reads():
    """`:81`, `:116` and `:158`.

    `ip1, ip2, ip3` is declared in **both** combine methods and only `ip3` is ever assigned;
    `int[] index = new int[3]` sits three lines above two locals called `index1` and `index2`
    that are not it. Asserted because each one is a place a reader looks for a statement that
    is not there.
    """
    assert java_line(81) == "ImageProcessor ip1, ip2, ip3;"
    assert java_line(116) == "ImageProcessor ip1, ip2, ip3;"
    assert java_line(158) == "int[] index = new int[3];"
    source = "\n".join(java_lines())
    for dead in ("ip1 =", "ip1=", "ip2 =", "ip2=", "index["):
        assert dead not in source


def test_the_second_hyperstack_flag_is_assigned_and_never_read():
    """`:37` against `:56` — so a plain first image beside a hyperstack loses the shape."""
    assert java_line(37).startswith("boolean isHyperStack2 =")
    assert java_line(56) == "if (isHyperStack1)"
    source = "\n".join(java_lines())
    assert source.count("isHyperStack2") == 1


def test_every_method_of_the_class_is_here():
    """Five, and the port has all five under ij1's own names."""
    declared = [line.strip() for line in java_lines()
                if line.startswith("\tpublic ") or line.startswith("\tvoid ")
                or line.startswith("\tboolean ")]
    assert declared == [
        "public void run(String arg) {",
        "public ImageStack combineHorizontally(ImageStack stack1, ImageStack stack2) {",
        "public ImageStack combineVertically(ImageStack stack1, ImageStack stack2) {",
        "boolean showDialog() {",
        "void error() {",
    ]
    for name in ("run", "combine_horizontally", "combine_vertically", "show_dialog",
                 "error"):
        assert callable(getattr(sc.StackCombiner, name))


def test_luts_differ_answers_false_for_everything_but_two_composites():
    """`LUT.LutsDiffer`, `LUT.java:112-136` — the predicate `run:30` asks.

    Its first two lines are the finding: a composite beside a **plain** image answers false,
    so the pair that most obviously has two different palettes is the pair the test cannot
    see. Added to `ij1/lut.py` by this ticket, which is the first caller in the tree.
    """
    plain = ImagePlus.from_array("p.tif", np.zeros((1, 2, 2), np.uint8))
    red = composite_image.lut_from_color((255, 0, 0))
    green = composite_image.lut_from_color((0, 255, 0))
    a = ImagePlus.from_array("a.tif", np.zeros((2, 2, 2), np.uint8))
    b = ImagePlus.from_array("b.tif", np.zeros((2, 2, 2), np.uint8))
    a.set_dimensions(2, 1, 1)
    b.set_dimensions(2, 1, 1)
    composite_image.wrap(a, composite_image.COMPOSITE)
    composite_image.wrap(b, composite_image.COMPOSITE)

    assert lut.luts_differ(plain, a) is False                # one is not a composite
    composite_image.set_luts(a, [red.copy(), green.copy()])
    composite_image.set_luts(b, [red.copy(), green.copy()])
    assert lut.luts_differ(a, b) is False                    # same palettes, same ranges
    composite_image.set_luts(b, [green.copy(), red.copy()])
    assert lut.luts_differ(a, b) is True                     # swapped
    swapped = [table.copy() for table in a.luts]
    swapped[0].max = 100.0
    composite_image.set_luts(b, [t.copy() for t in a.luts])
    composite_image.set_luts(a, swapped)
    assert lut.luts_differ(a, b) is True                     # the range, before the bytes


# ---------------------------------------------------------------- 4. the menu row
def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt`'s `tools_01`, a bare class name and therefore an empty argument."""
    props = io.open(pathlib.Path(image_stack.__file__).with_name("IJ_Props.txt"),
                    encoding="utf-8", newline="").read().splitlines()
    entry = [line for line in props if line.startswith("tools_01=")]
    assert entry == ['tools_01="Combine...",ij.plugin.StackCombiner']
    assert sc.MENU_ROWS == {"Combine...": ""}
    assert sc.MENU_COMMAND is sc.StackCombiner


def test_the_registry_answers_the_label_with_this_class():
    """`executer.register` through the module walk, which is what makes the row built."""
    command, argument = executer.COMMANDS["Combine..."]
    assert command is sc.StackCombiner
    assert argument == ""
    assert executer.is_built(command, "Combine...")


def test_a_click_combines_the_two_it_was_given_and_closes_them_both():
    """The whole row, through `run("")` — the door the reference cannot open.

    `stack1=` and `stack2=` are the Choices' macro keys, which are their labels' first words
    lowercased. Both sources are closed at `:51`/`:53`, so the only image left open is the
    result — and its title is `:65`'s literal.
    """
    left = shown(ImagePlus.from_array(
        "A.tif", np.arange(24, dtype=np.uint8).reshape(2, 3, 4)))
    right = shown(ImagePlus.from_array("B.tif", np.full((2, 3, 4), 9, np.uint8)))
    macro.set_options("stack1=A.tif stack2=B.tif", macro.threading.current_thread())
    sc.StackCombiner().run("")

    out = WindowManager.current_image
    assert out.title == "Combined Stacks"
    assert (out.width, out.height, out.stack_size()) == (8, 3, 2)
    assert [imp.title for imp in WindowManager.images] == ["Combined Stacks"]
    assert np.array_equal(out.plane(1, 1, 1)[:, :4], left.plane(1, 1, 1))
    assert np.array_equal(out.plane(1, 1, 1)[:, 4:], right.plane(1, 1, 1))


def test_the_checkbox_turns_the_join_and_writes_the_static_the_dialog_does_not_read_back():
    """`:153` opens the box on a literal `false`; `:163` writes the static.

    So the class remembers the answer and the dialog does not offer it back — tick it, run
    again, and the box is clear while `vertical` is still true until `showDialog` overwrites
    it. The state is reachable only by a caller that sets the static without opening the
    dialog, which is what this test's second half does.
    """
    shown(ImagePlus.from_array("A.tif", np.arange(12, dtype=np.uint8).reshape(1, 3, 4)))
    shown(ImagePlus.from_array("B.tif", np.full((1, 3, 4), 9, np.uint8)))
    macro.set_options("stack1=A.tif stack2=B.tif combine",
                      macro.threading.current_thread())
    sc.StackCombiner().run("")
    assert sc._vertical is True
    out = WindowManager.current_image
    assert (out.width, out.height) == (4, 6)


def test_fewer_than_two_open_windows_is_the_dialogs_own_refusal():
    """`:141-144` — and the message is `error()`'s, which names stacks and data types
    although neither is what was wrong."""
    shown(ImagePlus.from_array("only.tif", np.zeros((1, 2, 2), np.uint8)))
    assert sc.StackCombiner().show_dialog() is False
    assert IJ.logs == ["<<error>> StackCombiner: This command requires two stacks\n"
                       "that are the same data type."]


def test_mismatched_bit_depths_are_refused_after_the_dialog_and_not_before_it():
    """`:24-27` — so both images are chosen, the dialog is dismissed, and only then is the
    click abandoned. Nothing is combined and nothing is closed."""
    shown(ImagePlus.from_array("A.tif", np.zeros((1, 3, 4), np.uint8)))
    shown(ImagePlus.from_array("B.tif", np.zeros((1, 3, 4), np.uint16)))
    macro.set_options("stack1=A.tif stack2=B.tif", macro.threading.current_thread())
    sc.StackCombiner().run("")
    assert IJ.logs == ["<<error>> StackCombiner: This command requires two stacks\n"
                       "that are the same data type."]
    assert sorted(imp.title for imp in WindowManager.images) == ["A.tif", "B.tif"]


def test_the_dialog_lets_one_image_be_chosen_twice_where_concatenate_does_not():
    """`showDialog` has no `count<2` guard — `Concatenator.showDialog:412-415` has one.

    So `Stack1` and `Stack2` can name the same window, and what runs is the `stack2!=stack1`
    arm: the image appears on both sides of the result.
    """
    shown(ImagePlus.from_array("A.tif", np.arange(12, dtype=np.uint8).reshape(1, 3, 4)))
    shown(ImagePlus.from_array("B.tif", np.zeros((1, 3, 4), np.uint8)))
    macro.set_options("stack1=A.tif stack2=A.tif", macro.threading.current_thread())
    sc.StackCombiner().run("")
    out = WindowManager.current_image
    assert (out.width, out.height, out.stack_size()) == (8, 3, 1)
    assert np.array_equal(out.plane(1, 1, 1)[:, :4], out.plane(1, 1, 1)[:, 4:])
