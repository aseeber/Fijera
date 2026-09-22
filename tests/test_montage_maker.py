"""`Image ▸ Stacks ▸ Make Montage...`: twenty statements of pixel work and a histogram (#374).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 1,908 cells over 83 cases, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per case, so a
  failure names the drive rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand and
  that no reference row states in one place: the ground is chosen by a histogram of twelve
  rows that may not exist, the border bars are drawn in the *foreground* colour, an inverting
  LUT changes no pixel of either, a grid smaller than the slice range silently drops the rest,
  and a montage of one slice divides by zero where Java answers NaN.
- **Against ij1's source** — the shape of the class: its dead local, the two absences, and the
  `this.fontSize` that writes a static.
- **Against the menu** — the row is registered, at the props entry the survey names, and the
  class it registers is this module's.

`ChannelSplitter.split`'s hyperstack arm is the other half of the ticket and its tests are in
`tests/test_hyperstack_rows.py` and `tests/test_image_color_rows.py`, which is where that
absence has been asserted since #317: the arm is `ChannelSplitter`'s, and this row is only the
first caller that walked into it.
"""
from __future__ import annotations

import io
import math
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import montage_survey as ms                                          # noqa: E402

from pyfiji.ij1 import executer, image_plus, macro, prefs, toolbar   # noqa: E402
from pyfiji.ij1 import montage_maker as mm                           # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REFERENCE = ms.read_reference()
ENV = ms.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "MontageMaker.java")

#: The reference's rows, gathered into the drives that produced them. A case is what the survey
#: caches; testing per case rather than per row keeps 1,908 assertions to 83 drives.
CASES: dict[tuple, list] = {}
for _row in REFERENCE:
    CASES.setdefault(ms.case_key(_row), []).append(_row)
CASE_KEYS = list(CASES)


def java_lines():
    return io.open(JAVA, encoding="utf-8", newline="").read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    The four toolbar constants are here because this row **reads** them into a pixel digest —
    `makeMontage2` fills the ground with `Toolbar.getBackgroundColor()` under one arm and with
    `Toolbar.getBackgroundValue()` under another — so a test that left one moved would change
    the montage of every test after it. `prefs` is reset and never loaded, for the same reason:
    `Toolbar.foregroundColor` is `Prefs.getColor(Prefs.FCOLOR, Color.white)` at its declaration.
    """
    saved = image_plus.show_listener
    colours = (toolbar.FOREGROUND_COLOR, toolbar.BACKGROUND_COLOR,
               toolbar.FOREGROUND_VALUE, toolbar.BACKGROUND_VALUE)
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    mm.reset()
    yield
    image_plus.show_listener = saved
    (toolbar.FOREGROUND_COLOR, toolbar.BACKGROUND_COLOR,
     toolbar.FOREGROUND_VALUE, toolbar.BACKGROUND_VALUE) = colours
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    mm.reset()


def stack_of(name: str):
    """One of the reference's own specimens, registered as the current image."""
    imp = ms.image(name)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    return imp


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no `ImageJ` instance, no preferences read — and none left behind.

    `prefs.loaded` is not hygiene on this row: `Toolbar`'s static initialiser reads
    `Prefs.getColor` for both of its colours (`Toolbar.java:102-103`) and those two colours are
    written into the ground of every montage in the table, so a JVM that had loaded this
    machine's `IJ_Prefs.txt` would have put the team's toolbar into 1,080 pixel digests.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["rows.threw"] == "0"
    assert ENV["toolbar.foreground"] == "java.awt.Color[r=255,g=255,b=255]"
    assert ENV["toolbar.background"] == "java.awt.Color[r=0,g=0,b=0]"
    assert int(ENV["rows"]) == len(REFERENCE)


@pytest.mark.parametrize("name", ms.SPECIMEN_ORDER)
def test_every_specimen_still_builds_the_pixels_the_reference_measured(name):
    """`in_md5` is the join, so it is checked before any answer is compared.

    A rule edited after the reference was taken would otherwise diff PyFiji's answer about one
    stack against ij1's answer about another, and every disagreement would point at the wrong
    statement.
    """
    want = {r["in_md5"] for r in REFERENCE if r["specimen"] == name} - {"-"}
    assert want == {ms.digest(ms.build(name))}


@pytest.mark.parametrize("key", CASE_KEYS, ids=lambda k: "/".join(str(p) for p in k))
def test_pyfiji_answers_every_reference_cell(key):
    """One test per drive, so a failure names the case rather than the table.

    Driven through `montage_survey.case_answers` — the same function `--compare` calls — so a
    green suite and a green `--compare` cannot disagree about what was asked.
    """
    for row in CASES[key]:
        answers = ms.case_answers(row)
        if answers.get("gated"):
            assert answers["gated"] == ms.LABEL_GATE, (
                f"{row['group']}/{row['specimen']}/{row['params']} refused for a reason this "
                f"row is not allowed to refuse for: {answers['gated']}")
            continue
        assert answers["outcome"] == row["outcome"]
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], ms.MISSING)
        assert ms.agrees(ms.unescape(row["value"]), got), (
            f"{row['group']}/{row['specimen']}/{row['door']}/{row['params']}/"
            f"{row['options']} {row['field']}: want {row['value']!r} got {got!r}")


def test_the_whole_table_agrees_and_the_only_gate_is_a_named_absence():
    """The counts, as numbers, and the **one** exemption spelled out.

    52 of 1,908 cells are gated and every one belongs to a case that ticked `Label slices`,
    which is `ImageProcessor.drawString` — the mechanism #335 named and seven refusals already
    end at. Twenty of them are the `montage` group's one labelled parameter set; the other
    thirty-two are the `dialog` group's `label font=18` case, which is a macro proving that
    `:91`'s forced `false` is a *default* and not a lock. A gate that grew would mean an
    absence this class can reach had appeared, and the number is here so it cannot happen
    quietly.
    """
    gated, disagree = 0, []
    for row in REFERENCE:
        answers = ms.case_answers(row)
        if answers.get("gated"):
            gated += 1
            assert answers["gated"] == ms.LABEL_GATE
            continue
        got = answers.get(row["field"], ms.MISSING)
        if row["outcome"] == "OK" and not ms.agrees(ms.unescape(row["value"]), got):
            disagree.append((row["group"], row["params"], row["field"]))
    assert disagree == []
    assert gated == 52
    assert len(REFERENCE) == 1908
    assert len(CASE_KEYS) == 83


# ---------------------------------------------------------------- 2. against nothing
def test_the_ground_is_chosen_by_a_histogram_of_rows_that_may_not_be_there():
    """`:179`'s `setRoi(0, stackHeight-12, stackWidth, 12)` on a stack nine rows high.

    There is no guard on the origin, and `ImageProcessor.setRoi` intersects rather than
    refusing (`:856-865`), so the rectangle is clipped to `0,0,12,9` and the histogram is taken
    over the whole slice. Asserted through `set_roi` directly, because the montage that comes
    out of it cannot tell a clipped read from a correct one — both answer *not white*.
    """
    from pyfiji.ij1 import image_processor

    imp = stack_of("s17")
    assert imp.height == 9
    assert image_processor.set_roi(imp.processor(), (0, imp.height - 12, imp.width, 12)) == (
        0, 0, 12, 9)
    assert mm._white_background(imp, imp.processor()) is False


def test_a_bright_bottom_twelve_rows_turns_the_ground_white_and_the_bars_black():
    """`:182`'s `stats.mode>=200`, on the one specimen tall enough for the ROI to fit.

    `tall8` is sixteen rows and its bottom twelve are flat at 210, so the mode is 210 and the
    background comes out white — which makes the **foreground** black, and the foreground is
    what `:228-237` fills the border bars with. Both halves are read off one montage.
    """
    imp = stack_of("tall8")
    assert imp.height == 16
    assert mm._white_background(imp, imp.processor()) is True
    out = mm.MontageMaker().make_montage2(imp, 3, 2, 1.0, 1, 5, 1, 2, False)
    plane = out.plane(1, 1, 1)
    # Cell (2,1) of a 3x2 grid holds no slice: five slices fill five cells, so the sixth is
    # untouched ground.
    assert plane[-1, -1] == 255
    # The first vertical bar sits at x = width = 6 and is two pixels wide.
    assert set(np.unique(plane[:, 6:8])) == {0}


def test_an_inverting_lut_flips_the_decision_and_changes_no_pixel():
    """`:183-184` against `ByteProcessor.setColor`, and the two cancel exactly.

    The flip turns `whiteBackground` off for an inverted palette, so the `Color` chosen is
    black instead of white — and `getBestIndex(black)` on a descending ramp is **255**, which
    is what `getBestIndex(white)` answers on an ascending one. Same byte, opposite intent, and
    the difference is entirely in the LUT the montage carries out with it.
    """
    plain = mm.MontageMaker().make_montage2(stack_of("tall8"), 3, 2, 1.0, 1, 5, 1, 2, False)
    mm.reset()
    inverted = mm.MontageMaker().make_montage2(stack_of("inv8"), 3, 2, 1.0, 1, 5, 1, 2, False)
    assert np.array_equal(plain.plane(1, 1, 1), inverted.plane(1, 1, 1))
    assert plain.is_inverted_lut() is False
    assert inverted.is_inverted_lut() is True


def test_a_grid_smaller_than_the_slice_range_drops_the_rest_without_saying_so():
    """`:219-224` — the `break`, which is the only thing that stops the loop early.

    Seventeen slices into a `2 x 2` grid montages four of them and returns; nothing is logged
    and no field of the result records that thirteen were lost. `IJ.logs` is asserted empty
    because *silence* is the finding.
    """
    imp = stack_of("s17")
    IJ.logs.clear()
    out = mm.MontageMaker().make_montage2(imp, 2, 2, 1.0, 1, 17, 1, 0, False)
    assert (out.width, out.height) == (24, 18)
    assert IJ.logs == []
    # The four cells are slices 1..4 of the source, pasted whole.
    for i, (row, col) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1)), start=1):
        cell = out.plane(1, 1, 1)[row * 9:(row + 1) * 9, col * 12:(col + 1) * 12]
        assert np.array_equal(cell, imp.plane(1, i, 1))


def test_the_scale_truncates_twice_and_the_cells_are_not_half_a_cell():
    """`:162-163` — `(int)(stackWidth*scale)` on each axis separately.

    A 12x9 slice at 0.5 gives 6x4, not 6x4.5, so the montage is 30x8 for a 5x2 grid and every
    cell has lost half a row. The montage's own size is exact arithmetic over the two truncated
    numbers, which is why the result is not `(int)(montageSize*scale)` either.
    """
    imp = stack_of("s17")
    out = mm.MontageMaker().make_montage2(imp, 5, 4, 0.5, 1, 17, 1, 0, False)
    assert (out.width, out.height) == (30, 16)


def test_a_montage_of_one_slice_divides_by_zero_and_java_does_not_mind():
    """`:225`'s `(double)(slice-first)/(last-first)` with `first==last`.

    The cast is on the numerator, so the expression is a `double` division: `0.0/0` is NaN in
    Java and `IJ.showProgress` takes it. Python's `/` raises, and `first==last` is a value
    `:124-127` lets past every one of its three clamps — so `first=3 last=3` is a montage of one
    slice that ij1 completes and PyFiji threw out of until this was measured.
    """
    assert math.isnan(mm._java_ratio(0, 0))
    assert mm._java_ratio(1, 0) == math.inf
    assert mm._java_ratio(-1, 0) == -math.inf
    imp = stack_of("s17")
    out = mm.MontageMaker().make_montage2(imp, 3, 2, 1.0, 3, 3, 1, 0, False)
    assert (out.width, out.height) == (36, 18)
    # One slice placed, in the first cell, and five cells of ground behind it.
    assert np.array_equal(out.plane(1, 1, 1)[0:9, 0:12], imp.plane(1, 3, 1))
    assert set(np.unique(out.plane(1, 1, 1)[9:, 12:])) == {0}


def test_the_calibration_is_divided_on_a_copy_so_the_source_keeps_its_own():
    """`:169` and `:239-243` — `setCalibration` installs a clone (`ImagePlus.java:2747`).

    `cal.scaled()` is the **spatial** test, so it is true of `cal8` and of no other specimen in
    the table; at half scale the montage's pixel becomes twice the source's, and the source's
    own pixel size does not move.
    """
    imp = stack_of("cal8")
    assert imp.calibration.scaled() is True
    out = mm.MontageMaker().make_montage2(imp, 3, 2, 0.5, 1, 6, 1, 0, False)
    assert (out.calibration.pixel_width, out.calibration.pixel_height) == (1.0, 0.5)
    assert (imp.calibration.pixel_width, imp.calibration.pixel_height) == (0.5, 0.25)
    # `:243`'s divide does not touch the depth, which is the axis a montage has none of.
    assert out.calibration.pixel_depth == 2.0


def test_the_info_property_is_the_two_keys_stack_maker_reads_back():
    """`:244` against `ij1/stack_maker.py:60-61`, which parses `xMontage=`/`yMontage=`.

    Written with the **parameters** rather than the statics, so a scripted caller that never
    touched the dialog still gets the grid it asked for — and it goes into the `properties`
    map, which is `get_property` here and not `get_prop`.
    """
    out = mm.MontageMaker().make_montage2(stack_of("s17"), 5, 4, 1.0, 1, 17, 1, 0, False)
    assert out.get_property("Info") == "xMontage=5\nyMontage=4\n"
    assert out.get_prop("Info") is None


def test_the_label_arm_refuses_by_name_and_the_montage_is_not_half_drawn():
    """`drawLabel` (`:267-280`), the one absence a click could reach — and cannot.

    `label` is unticked at `:15` and forced false under a macro at `:91`, so the refusal is
    reachable only from a scripted caller or from a macro that names the key. The sentence
    names `ImageProcessor.drawString` because that is where ij1 makes the call.
    """
    with pytest.raises(NotTranscribed, match="ImageProcessor.drawString") as raised:
        mm.MontageMaker().make_montage2(stack_of("s17"), 5, 4, 1.0, 1, 17, 1, 0, True)
    assert "getStringWidth" in str(raised.value)
    assert mm.LABEL is False, "`:15`'s shipped default, which no click here has moved"


def test_a_macro_can_set_the_border_the_dialog_default_was_forced_to_zero():
    """`:89-92` forces the *shown* defaults and `:121` still reads the macro's own key.

    So `run("Make Montage...", "border=4")` does produce a bordered montage, and `:144` puts
    the static back to 0 on the way out. Both halves, because the pair is what makes the
    forcing a default rather than a lock.
    """
    imp = stack_of("s17")
    macro.set_options("columns=5 rows=4 scale=1 border=4", macro.threading.current_thread())
    mm.MontageMaker().make_montage(imp)
    front = WindowManager.current_image
    assert (front.width, front.height) == (76, 48)
    assert mm.BORDER_WIDTH == 0
    assert mm.COLUMNS == 0, "`:147`, which is what makes the next macro call recompute"


def test_the_defaults_spread_the_remainder_over_the_columns_and_never_the_rows():
    """`:75-78` — `columns = rows = (int)sqrt(n)`, then the leftover goes to `columns`.

    Seventeen slices come out `5 x 4`: twenty cells for seventeen slices, and never `4 x 5`.
    Driven through the macro door because `columns`/`rows` are statics and this is the only
    call that writes them.
    """
    imp = stack_of("s17")
    macro.set_options("", macro.threading.current_thread())
    mm.MontageMaker().make_montage(imp)
    assert (mm.ROWS, mm.LAST) == (4, 17)
    assert WindowManager.current_image.width == 12 * 5


# ---------------------------------------------------------------- 3. against the source
def test_the_slice_count_at_one_sixty_one_is_assigned_and_never_read():
    """`:161`, the dead local — transcribed as a comment because Python would lint it.

    Asserted from the source rather than from behaviour: the claim is that the identifier
    appears once in the method and that the loop is bounded by the parameters instead.
    """
    assert "int nSlices = imp.getStackSize();" in java_line(161)
    body = "\n".join(java_lines()[157:246])
    assert body.count("nSlices") == 1
    assert "while (slice<=last)" in body


def test_the_two_setcolor_calls_bracket_the_fill_in_the_order_the_bars_depend_on():
    """`:191-199`, read as source, because the order is the finding and not the values.

    Background chosen, whole montage filled, **then** foreground chosen — so the last colour
    standing when `:228-237` fills the bars is the foreground one.
    """
    assert "montage.setColor(bgColor)" in java_line(192)
    assert "montage.fill();" in java_line(195)
    assert "montage.setColor(fgColor)" in java_line(197)
    assert "montage.fill();" in java_line(231)


def test_the_font_size_setter_writes_a_static_through_an_instance_qualifier():
    """`:282-284`'s `this.fontSize = fontSize` on a `private static int` (`:20`).

    Legal Java, silently class-wide, and a second `MontageMaker` in the same session sees it.
    Python has no spelling that would hide the difference, so the module writes the global.
    """
    assert "private static int fontSize" in "\n".join(java_lines()[12:21])
    assert "this.fontSize = fontSize;" in java_line(283)
    # Two instances, and the second reads what the first wrote — which is the whole content of
    # the qualifier being a lie.
    mm.MontageMaker().set_font_size(30)
    assert mm.FONT_SIZE == 30
    mm.MontageMaker().set_font_size(7)
    assert mm.FONT_SIZE == 7
    mm.reset()
    assert mm.FONT_SIZE == mm.DEFAULT_FONT_SIZE


def test_the_module_refuses_exactly_two_things_and_both_are_named():
    """Two `NotTranscribed`s, and neither is on the path of a shipped default.

    `drawLabel` is `java.awt.Graphics2D`'s rasterisation and `run`'s composite arm is
    `ImagePlus.getImage`. Counted from the module's own source so that a third one added later
    has to be argued for here.
    """
    ours = io.open(mm.__file__, encoding="utf-8", newline="").read()
    assert ours.count("raise shortfall.NotTranscribed") == 2
    assert "ImageProcessor.drawString" in mm.LABEL_ABSENT
    assert "ImagePlus.getImage" in mm.COMPOSITE_ABSENT
    for sentence in (mm.LABEL_ABSENT, mm.COMPOSITE_ABSENT):
        assert sentence and not sentence.endswith("."), (
            "both are read as *PyFiji has no {…} yet*, so both are bare noun phrases")


def test_the_two_refusals_of_run_are_about_a_size_and_a_shape():
    """`:25-28` and `:32-35` — and the second fires on a stack the first would have let past.

    `one` is a single image and `hyper5` is eight slices in a 2x2x2 hyperstack, so the second
    refusal is not a size test wearing a different message.
    """
    IJ.logs.clear()
    macro.set_options("", macro.threading.current_thread())
    mm.MontageMaker().run("")                                   # nothing in front
    single = stack_of("one")
    mm.MontageMaker().run("")
    five_d = stack_of("hyper5")
    assert five_d.stack_size() == 8
    mm.MontageMaker().run("")
    assert IJ.logs == ["<<error>> Make Montage: Stack required",
                       "<<error>> Make Montage: Stack required",
                       "<<error>> Make Montage: 5D hyperstacks are not supported"]
    assert WindowManager.current_image is five_d
    assert single.stack_size() == 1


def test_a_one_channel_hyperstack_is_montaged_as_an_ordinary_stack():
    """`:30-31` — `if (imp.getNChannels()==1) hyperstack = false`.

    A `1 x n x m` image answers `isHyperStack()` true and still comes through the plain arm, so
    `makeMontage` reads `getStackSize()` rather than `getNSlices()` and every plane is placed.
    """
    imp = ImagePlus.from_array("zt", np.zeros((2, 3, 1, 4, 5), dtype=np.uint8))
    imp.set_dimensions(1, 3, 2)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    assert imp.is_hyperstack() is True
    macro.set_options("", macro.threading.current_thread())
    maker = mm.MontageMaker()
    maker.run("")
    assert maker.hyperstack is False
    assert mm.SAVE_STACK_SIZE == 6, "the flat stack size, not getNSlices()"


def test_a_multi_channel_hyperstack_keeps_its_channels_and_loses_its_z():
    """`:249-261` — one montage per channel, merged, and the grid eats the z axis.

    This is also the row that narrowed `ChannelSplitter.split`'s hyperstack arm: the refusal
    there was wider than the absence, and `makeHyperstackMontage:250` is what walked into it.
    """
    imp = stack_of("hyperc")
    assert (imp.n_channels, imp.n_slices) == (2, 3)
    out = mm.MontageMaker().make_hyperstack_montage(imp, 2, 2, 1.0, 1, 0, False)
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 1, 1)
    assert (out.width, out.height) == (12, 10)
    assert out.title == "Montage"


# ---------------------------------------------------------------- 4. the menu row
def test_the_row_is_registered_at_the_props_entry_the_survey_names():
    """`IJ_Props.txt`'s `stacks09`, a bare class name and therefore an empty argument."""
    props = io.open(pathlib.Path(mm.__file__).with_name("IJ_Props.txt"),
                    encoding="utf-8", newline="").read().splitlines()
    entry = [line for line in props if line.startswith("stacks09=")]
    assert entry == ['stacks09="Make Montage...",ij.plugin.MontageMaker']
    assert mm.MENU_ROWS == {"Make Montage...": ""}
    assert mm.MENU_COMMAND is mm.MontageMaker


def test_the_registry_answers_the_label_with_this_class():
    """`executer.register` through the module walk, which is what makes the row built."""
    command, argument = executer.COMMANDS["Make Montage..."]
    assert command is mm.MontageMaker
    assert argument == ""
    assert executer.is_built(command, "Make Montage...")
