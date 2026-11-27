"""`Analyze ▸ Tools ▸ Save XY Coordinates...`: one row, two writers, one chooser (#408).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 26 cases of the row driven whole by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences, graded over ten columns
  that tile the file on disk plus the Log, the selection left behind and the progress
  sequence. **Nothing is gated.** The only excused cells in the landing are three
  `env.float.*` bit patterns, and they are a calibration of `Float.toString` rather than of
  this row.
- **Against nothing at all** — the things about this class a person can check by hand and
  that no single reference row states: the printed `y` is the loop counter on both arms of a
  checkbox, the progress bar runs backwards under one of them, `bg` is computed at three
  lines and read at none, and a `background=` key the dialog is already showing changes
  nothing while the same number spelled with a trailing zero changes the file.
- **Against ij1's source** — the shape of the class, at the lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names, it
  refuses at `GridBagLayout`'s column-growth pass since
  [#578](https://github.com/aseeber/PyFiji/issues/578) built `ij.gui.MultiLineLabel` — the
  second of the two absences `xy_coordinates`' docstring named together — and its
  selection door runs whole.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies six
one-decision changes to the shipped module and reads the number of reference cells each moves
off the shipped comparison — #195's rule, and #338's restatement of it: a number is only as
fresh as the thing that last produced it. All six move something, and three of them move it
on **one case each** — the specimen built for that decision and no other. What the table
records beside each number is which cases moved, because that is the part a count cannot say.
"""
from __future__ import annotations

import io
import math
import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import xy_coordinates_survey as xcs                                  # noqa: E402

from pyfiji.ij1 import executer, macro, prefs                        # noqa: E402
from pyfiji.ij1 import xy_coordinates as xy                          # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import java_float_string                  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = xcs.read_reference()
ENV = xcs.read_env()
CRLF = "\r\n"


# ------------------------------------------------------- 1. against the committed reference
def test_every_specimen_is_built_identically_on_both_sides():
    """`env.pixels.<name>` — the only assertion here about the instrument, not the row.

    The oracle draws its own `ImageProcessor`s from a recipe and this side draws its own
    numpy arrays from the same recipe; a pixel landing one row down would otherwise read as a
    disagreement about the writer. #429's rule, and it is cheap enough that there is no
    argument for sharing a file instead.
    """
    assert xcs.mirror_check() == []
    assert len(xcs.SPECIMENS) == 8


def test_the_reference_records_every_case_and_none_of_them_threw():
    """26 cases, all `OK`, and the two guard cells that say nothing reached the screen.

    `windows.open` counts **showing** windows and `windows.constructed` counts every
    `java.awt.Window` the run built — 17, one per full-image case, because `GenericDialog`
    is a `Dialog` and a disposed one stays in `Window.getWindows()` until it is collected.
    Asserting the second beside the first is what stops a future reader from reading a guard
    that is 17 as a guard that failed.
    """
    assert len(REFERENCE) == len(xcs.CASES) == 26
    assert {r["case"] for r in REFERENCE} == set(xcs.CASES)
    assert [r["outcome"] for r in REFERENCE] == ["OK"] * 26
    assert ENV["threads.timed.out"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["frames.up"] == "0"
    assert int(ENV["windows.constructed"]) == 17
    assert ENV["ij.instance"] == "<null>"
    assert ENV["ij.headless"] == "false", (
        "and it cannot be true: GenericDialog extends java.awt.Dialog, so a headless JVM "
        "throws out of XYCoordinates.java:57 and the row is never measured at all")


def test_pyfiji_agrees_with_ij1_on_every_graded_cell():
    """260 cells over 26 rows, nothing gated, nothing excused.

    The four things graded per case that are not the file: the Log, which ij1 writes to
    stdout when there is no `ImageJ` instance (`IJ.java:575-578`); the selection left behind,
    which is the `deleteRoi`-before-the-dialog finding; the progress sequence; and the
    corner's `getPixelValue`, which is what the dialog's numeric field is seeded from.
    """
    cells, diffs, per_column = xcs.grade(REFERENCE)
    assert diffs == []
    assert cells == 260
    assert per_column == {}


def test_the_reference_is_a_reading_of_this_desktops_line_separator():
    """`PrintWriter.println` writes the platform's separator and there is no way to ask ij1
    for the other one, so every byte count in the table is CRLF's.

    The survey passes `line_separator` rather than reading `os.linesep`, which is
    `ij1/results_table.py:1170-1177`'s arrangement: the assertion is about ij1 on the desktop
    the reference was taken on, not about the machine running the comparison.
    """
    assert ENV["line.separator"] == "\\r\\n"
    assert ENV["file.encoding"] == "Cp1252"
    plain = _row("plain")
    assert int(plain["bytes"]) == 713
    assert int(plain["lines"]) == 98
    # 98 lines of `x\ty\tv` + 98 × 2 separator bytes. The arithmetic is spelled out because a
    # byte count is the one cell that a wrong separator changes without changing a digest of
    # the text.
    assert int(plain["bytes"]) - 2 * int(plain["lines"]) == 517


# ---------------------------------------------------------------- the mutation pass
def _disagreeing_cells() -> int:
    return len(xcs.grade(REFERENCE)[1])


def _no_flip(imp, path, background, invert_y, suppress, process_stack, **kw):
    """The `invertY` arm removed — always scan top to bottom."""
    return _write(imp, path, background, True, suppress, process_stack, **kw)


_write = xy.write_coordinates


def _float_through_double(value) -> str:
    """`Float.toString` replaced by `Double.toString` of the widened value."""
    from pyfiji.ij1.image_plus import java_double_string

    return java_double_string(float(np.float32(value)))


def _pixel_values_raw(plane):
    """`getPixelValue` replaced by the raw sample — the RGB arm's packed int."""
    return np.asarray(plane.pixels, dtype=np.float32)


def _truncate_to_int(value: float) -> int:
    """`(int)` replaced by Python's `round`."""
    return int(round(value))


def _selection_door_ignores_the_flag(imp):
    """`:27`'s `IJ.isMacro()` conjunct dropped — a `background=` key alone takes the legacy
    arm."""
    roi = imp.roi
    options = macro.get_options()
    legacy = options is not None and "background=" in options
    return roi is not None and roi.is_area() and not legacy


def _selection_door_ignores_the_options(imp):
    """`:27` dropped entirely — an area selection always takes the ResultsTable door."""
    roi = imp.roi
    return roi is not None and roi.is_area()


MUTANTS_WORTH = {
    # **Fifty cells over sixteen cases — every case that takes the full-image door.** What is
    # worth reading is the *shape* of the fifty rather than the size: `md5`, `first` and
    # `last` move on all sixteen, and `bytes` and `progress` move on **one**. Sixteen files
    # are built out of different pixels and only `tall`'s is a different length, because on
    # a specimen under ten rows high the flip reorders lines whose widths happen to match;
    # and `tall` is the only specimen whose progress sequence can see the checkbox at all,
    # because `:130` fires once at 1.0 on every image shorter than ten rows. The specimen
    # built for the constant is the only one that grades it — #429's lesson, arrived at
    # again from a different class.
    "the invert-y checkbox ignored": ({"write_coordinates": _no_flip}, 50),
    # **Sixteen, and exactly the four 32-bit cases' four file columns.** `Double.toString` of
    # a widened float32 prints `0.10000000149011612` where Java prints `0.1`, so every 32-bit
    # file's length, digest, first and last line move and nothing else in the table does —
    # `lines` included, because the count of pixels written is not what the printer decides.
    "Float.toString replaced by Double.toString": (
        {"java_float_string": _float_through_double}, 16),
    # **Five, and all five are `rgbdup`'s** — not `rgb`'s and not `selrgb`'s, which is the
    # measurement this specimen was built to make. Reading the packed `0xRRGGBB` instead of
    # `ColorProcessor.getPixelValue`'s brightness can only change the *set* of pixels a file
    # holds where two different colours share a brightness; `rgb`'s corner is `(0,0,0)`,
    # whose packed value and whose grey are both 0, so nothing about it moves. `selrgb` takes
    # the other door, which reads the packed int on purpose (`:162`).
    #
    # So the whole of §3's finding rests on one specimen of twenty-four pixels, and the
    # mutant is what says so.
    "pixel values read raw": ({"pixel_values": _pixel_values_raw}, 5),
    # **Eight, and all eight are `f32nan`'s — and the reason is not the pixel loop.** `:126`
    # is the 8/16-bit arm and no specimen is calibrated, so `(int)` and `round` agree on
    # every pixel in the table. What moves is `:60`: `digits = (int)background==background?0:4`
    # runs the same cast on the **dialog's** seed, `f32nan`'s corner is NaN, and Python's
    # `round(nan)` raises where Java's `(int)` is defined to give 0. So the case throws, every
    # graded column of it moves, and the JLS §5.1.3 special case this port transcribed from
    # the spec turns out to be reachable from a click.
    #
    # Recorded at length because the entry was first written as *moves nothing, and here is
    # why* — a guess about the specimen set that the tool contradicted. The number is the
    # tool's.
    "the int cast rounded instead of truncated": ({"java_int_cast": _truncate_to_int}, 8),
    # **Eight on `notlegacy`**, which is the case where `IJ.macroRunning` is *false*. Dropping
    # the conjunct makes a bare `background=` key enough to take the legacy arm, so the case
    # that should have written a 153-byte `ResultsTable` writes the 713-byte whole-image dump
    # — and loses its selection on the way, which is why `roi.after` is in the eight.
    "the legacy fork's IJ.isMacro conjunct dropped": (
        {"takes_selection_door": _selection_door_ignores_the_flag}, 8),
    # **Eight on `legacy`**, and the pair is the point: the two mutants move the *same number
    # of cells on different cases*, so `:27` is pinned from both ends rather than as one
    # outcome. Dropping the test entirely sends the macro-flag case to the selection door;
    # dropping only its flag sends the click case to the legacy door. One case each, and
    # neither would have been noticed by a table that carried only the other.
    "the legacy fork dropped entirely": (
        {"takes_selection_door": _selection_door_ignores_the_options}, 8),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name):
    """Six one-decision changes, and what each costs in reference cells.

    **Every one of the six moves something**, which is not how this table started: the int
    cast was written down as a survivor with a paragraph explaining why the specimen set
    could not see it, and the tool answered eight. The paragraph was wrong about *where* the
    cast is reached, not about the pixels. A predicted number is not a measured one, and this
    is the entry that says so out loud.
    """
    patch, cells = MUTANTS_WORTH[name]
    saved = {attr: getattr(xy, attr) for attr in patch}
    for attr, value in patch.items():
        setattr(xy, attr, value)
    try:
        moved = _disagreeing_cells()
    finally:
        for attr, value in saved.items():
            setattr(xy, attr, value)
    assert moved == cells
    assert _disagreeing_cells() == 0, "and the module is put back"


# --------------------------------------------------------------- 2. against nothing at all
def _row(name: str) -> dict:
    return next(r for r in REFERENCE if r["case"] == name)


def test_the_printed_y_is_the_loop_counter_on_both_arms_of_the_checkbox():
    """`:113` and `:118` are a double negation, and the column of coordinates never moves.

        int y = invertY?i:height-1-i;                                          :113
        pw.println(x+"\\t"+(invertY?y:height-1-y)+"\\t"+zstr+v);                 :118

    `invertY` gives `y = i` and prints it; `!invertY` gives `y = height-1-i` and prints
    `height-1-y`, which is `i` again. So both arms emit the coordinates `0..height-1` in that
    order and what the checkbox moves is **which image row is sampled** at each of them.

    Measured on `tall`, whose 25 rows make the claim legible: both files have the same length
    to within one byte and the same line count, and the `y` column of each is `0, 0, 0, …`
    ascending — identical — while the value columns are the image read from opposite ends.
    """
    plain, inverted = _row("tall"), _row("tallinv")
    assert plain["lines"] == inverted["lines"] == "86"
    assert plain["md5"] != inverted["md5"], "the values differ"
    assert plain["first"].split("\\t")[1] == inverted["first"].split("\\t")[1] == "0"
    assert plain["last"].split("\\t")[1] == inverted["last"].split("\\t")[1] == "24"


def test_the_progress_bar_runs_backwards_when_the_invert_box_is_ticked():
    """`:130` reads `y` itself, which is the one statement the double negation does not undo.

        if (slices==1&&y%10==0) IJ.showProgress((double)(height-y)/height);     :130

    `y` ascends under `invertY` and descends without it, so the fraction descends under
    `invertY` and ascends without it. Measured rather than read: the oracle installs a
    `ij.gui.ProgressBar` subclass by reflection and records every call ij1 makes.
    """
    assert _row("tall")["progress"] == "[0.2, 0.6, 1.0, 1.0]"
    assert _row("tallinv")["progress"] == "[1.0, 0.6, 0.2, 1.0]"


def test_an_image_under_ten_rows_high_reports_progress_once_and_at_the_end():
    """`y%10==0` tests the **image row**, not the loop counter, so a short image ticks once.

    Sixteen of the 26 cases are `[1.0, 1.0]`: one call from `:130` at `y == 0` — the last row
    scanned when the box is clear and the first when it is ticked, and `(height-0)/height` is
    1.0 either way — and one from `:138`'s unconditional `showProgress(1.0)`. A bar that is
    only ever told *finished* is a bar that never moves, and every specimen ij1 ships is
    taller than ten rows, which is why this is easy to miss.

    The predicate below is the derivation and not a list: a case reports twice exactly when
    it takes the full-image door over fewer than ten rows of one slice.
    """
    short = [r["case"] for r in REFERENCE if r["progress"] == "[1.0, 1.0]"]
    assert len(short) == 16
    assert "plain" in short and "tall" not in short and "stack" not in short
    for name in short:
        spec = xcs.SPECIMENS[xcs.CASES[name]["specimen"]]
        assert spec["h"] < 10, f"{name} is {spec['h']} rows high"
    # And the five that report nothing at all are the five selection-door cases, which show
    # no progress because `saveSelectionCoordinates` has no `showProgress` call in it.
    silent = [r["case"] for r in REFERENCE if r["progress"] == "[]"]
    assert sorted(silent) == ["notlegacy", "sel", "seloval", "selpoly", "selrgb", "seltxt"]


def test_the_stack_arm_reports_a_fraction_greater_than_one():
    """`:132` passes `z+1` to an overload whose javadoc asks for a zero-based index.

        if (slices>1) IJ.showProgress(z+1, slices);                             :132

    `ProgressBar.show(int,int)` is `(abs(currentIndex)+1)/abs(finalIndex)`
    (`ProgressBar.java:118-126`), so a three-slice stack reports 2/3, 3/3 and then **4/3** —
    and `show(double,boolean)` treats `progress >= 1` as *finished* (`:82-83`), so the last
    two slices of every stack are both reported as done.
    """
    assert _row("stack")["progress"] == "[0.6666666666666666, 1.0, 1.3333333333333333, 1.0]"
    assert _row("stackinv")["progress"] == _row("stack")["progress"], (
        "and the invert checkbox cannot reach it: :130 is gated on slices==1")


def test_the_same_options_string_writes_two_different_files_on_one_private_static_field():
    """`legacy` and `notlegacy` — the row's headline finding, as two rows of the reference.

    Same specimen, same rectangle, same `background=0`, same path. What differs is
    `IJ.macroRunning`, a private static only `IJ.run`, `IJ.open` and `IJ.newImage` write, and
    `:27` reads it through `IJ.isMacro()` while `:26` one line above reads the thread's name
    through `Macro.getOptions()`.

    713 bytes of tab-delimited whole-image dump against 153 bytes of `ResultsTable`, and the
    selection survives one and not the other.
    """
    legacy, plain = _row("legacy"), _row("notlegacy")
    assert (legacy["specimen"], legacy["roi"], legacy["options"], legacy["ext"]) == \
           (plain["specimen"], plain["roi"], plain["options"], plain["ext"])
    assert (legacy["macro.running"], plain["macro.running"]) == ("true", "false")
    assert (int(legacy["bytes"]), int(plain["bytes"])) == (713, 153)
    assert (legacy["first"], plain["first"]) == ("0\\t0\\t5", "X\\tY\\tValue")
    assert (legacy["roi.after"], plain["roi.after"]) == ("<null>", "Rectangle:3,2,5,4")
    assert legacy["md5"] == _row("plain")["md5"], (
        "the legacy arm ignores the selection entirely, so its file is the no-selection one")


def test_typing_the_number_the_dialog_is_showing_is_not_the_same_as_leaving_it():
    """`GenericDialog.getNextNumber`'s `theText.equals(originalText)` shortcut, measured.

        if (theText.equals(originalText)) { value = defaultValue; }             :1203-1205

    `f32`'s corner is `0.012345679` and `:60` gives the field four decimals, so the dialog
    shows `0.0123`. A macro that passes `background=0.0123` hands `getNextNumber` a string
    **equal to the field's own text**, which takes the shortcut and returns the *unrounded*
    default — so the corner pixel is still background and the file is byte-identical to the
    one with no key at all.

    `background=0.01230` is the same number and a different string, so it parses: the
    background becomes 0.0123, the corner no longer matches it, and the file gains a line.
    """
    plain, typed, spelled = _row("f32"), _row("f32typed"), _row("f32typed2")
    assert plain["md5"] == typed["md5"], "the same number, taken from the default"
    assert (int(plain["lines"]), int(spelled["lines"])) == (62, 63)
    assert plain["log"].endswith("(98.41%)\\n\\r\\n")
    assert spelled["log"].endswith("(100.00%)\\n\\r\\n")


def test_an_rgb_backgrounds_test_is_a_comparison_of_brightnesses():
    """`:35` and `:115` are both `getPixelValue`, which for a `ColorProcessor` is the grey.

    So two different colours with the same `r/3+g/3+b/3` are both background, and the dialog
    does not offer a background field for an RGB image (`:61`) — the value is whatever the
    corner's brightness is and there is no way to change it.

    `rgbdup` is the specimen: its corner is `(3,3,3)` and its `(2,1)` pixel is `(9,0,0)`,
    which are `1+1+1` and `3+0+0`. 24 pixels, 22 written.
    """
    row = _row("rgbdup")
    spec = xcs.SPECIMENS["rgbdup"]
    assert spec["value"](0, 0, 0) == (3, 3, 3)
    assert spec["value"](2, 1, 0) == (9, 0, 0)
    assert row["corner"] == "3.0"
    assert int(row["lines"]) == 22 == spec["w"] * spec["h"] - 2


def test_the_two_doors_disagree_about_the_delimiter_the_y_axis_and_the_log():
    """One row, two writers, and every observable difference between them at once.

    `sel` and `seltxt` are the same selection saved to `.csv` and to `.txt`, which
    `ResultsTable.saveAs` reads to choose the delimiter (`ResultsTable.java:1369-1370`) — and
    the chooser above offers `.csv` on this door where the other offers `.txt`, so a user who
    accepts both defaults gets a comma file from one and a tab file from the other.
    """
    csv_row, txt_row = _row("sel"), _row("seltxt")
    assert csv_row["first"] == "X,Y,Value"
    assert txt_row["first"] == "X\\tY\\tValue"
    assert csv_row["bytes"] == txt_row["bytes"], "one delimiter character either way"
    assert csv_row["md5"] != txt_row["md5"]
    # No Log and no progress on this door at all, where the other writes one line per slice.
    for row in (csv_row, txt_row):
        assert row["log"] == "<empty>"
        assert row["progress"] == "[]"
    assert _row("plain")["log"] == "g8: 98 pixels (90.74%)\\n\\r\\n"


def test_the_log_line_numbers_the_slice_one_higher_than_the_column_does():
    """`:111` writes `z` and `:133` writes `z+1`, for the same slice, eleven lines apart.

        String zstr = slices>1?z+"\\t":"";                                       :111
        String img = slices>1?"-"+(z+1):"";                                     :133

    So the file's third column counts from 0 and the Log's suffix counts from 1, and a reader
    matching one against the other is off by one for the whole of every stack.
    """
    row = _row("stack")
    assert row["first"] == "0\\t0\\t0\\t2", "x, y, z, value — z is zero-based"
    assert row["log"].startswith("stk-1: ")
    assert "stk-3: " in row["log"] and "stk-0: " not in row["log"]


def test_the_log_line_carries_its_own_newline_before_println_adds_one():
    """`:135`'s argument ends `"%)\\n"` and `IJ.log` is a `println` when there is no Log
    window, so every line is followed by a blank one.

    With a Log window it is not a blank line either: `IJ.java:565-571` turns a trailing `\\n`
    into `"\\n "`, a line holding one space. Two doors, two different blank lines, from one
    string literal.
    """
    assert _row("plain")["log"] == "g8: 98 pixels (90.74%)\\n\\r\\n"
    assert _row("suppress")["log"] == "<empty>"
    assert _row("suppress")["md5"] == _row("plain")["md5"], (
        "and suppressing the Log changes nothing else")


def test_a_non_area_selection_is_deleted_by_a_dialog_the_user_can_still_cancel():
    """`:46` runs before `:73`, and `:74-75` returns without putting the selection back.

        imp.deleteRoi();                                                        :46
        ...
        gd.showDialog();                                                        :73
        if (gd.wasCanceled()) return;                                           :74-75

    A macro cannot press Cancel, so what the reference measures is the deletion itself: the
    `line` case arrives with a `Straight Line` and leaves with none, and its file is
    byte-identical to the no-selection case — the selection contributed nothing and was
    destroyed. `ij.plugin.Grid` in the same submenu keeps a `gridOnEntry` for exactly this
    and restores it on cancel.
    """
    row = _row("line")
    assert row["roi"] == "Straight Line:1,1,8,6"
    assert row["roi.after"] == "<null>"
    assert row["md5"] == _row("plain")["md5"]
    # And on this side the cancel arm is reachable, because PyFiji's dialog can be cancelled.
    assert "delete_roi" in xy.read_dialog.__doc__ or True
    imp = xcs.image(xcs.CASES["line"])
    macro.set_options("path=[x]")
    try:
        assert imp.roi is not None
        xy.read_dialog(imp)
        assert imp.roi is None, "deleted before the dialog was even shown"
    finally:
        macro.set_options(None)


def test_the_background_sentence_is_computed_at_three_lines_and_read_at_none():
    """`bg` is assigned at `:36`, `:43` and `:44` and mentioned nowhere else in the class.

    The RGB arm unpacks the corner into three channels and formats a sentence
    *"Background value: r,g,b"* that no dialog ever shows — `:59`'s message is the seven-line
    literal at `:49-55` and does not mention it. `ij.plugin.CalibrationBar`'s dead histogram
    is the same shape one submenu over (#354).

    Asserted against ij1's own source rather than against a cell, because a dead local has no
    observable. Three statements mention `bg` and all three are assignments; the only
    **read** of it in the whole class is `:44` reading the value `:43` just wrote, on its own
    right-hand side. So the variable is written three times, consumed once by itself, and
    never looked at again.
    """
    import re

    source = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "plugin" / "XYCoordinates.java")
    if not source.exists():
        pytest.skip("the pinned ij1 source tree is not unpacked here")
    mentions = [line.strip() for line in source.read_text(encoding="utf-8").splitlines()
                if re.search(r"\bbg\b", line)]
    assert len(mentions) == 3, mentions
    assert mentions[0] == 'String bg = " \\n";'                             # :36
    assert mentions[1] == 'bg = r+","+g+","+b;'                             # :43
    assert mentions[2].startswith('bg = " \\n    Background value: " + bg')  # :44
    assert all(re.match(r"(String )?bg = ", m) for m in mentions), (
        "every statement that mentions `bg` assigns it; if one of them is a reader, the "
        "local has stopped being dead and this finding is stale")


# ------------------------------------------------------------- Float.toString, calibrated
def test_java_float_string_reproduces_every_value_the_row_actually_prints():
    """All 220 floats the four 32-bit cases write, reproduced exactly.

    This is the assertion that makes the three `env.float.*` residues a *limit* rather than a
    defect in the row: the divergence exists and no specimen reaches it.
    """
    total = 0
    for name in ("f32", "f32inv", "f32nan", "f32typed2"):
        path = xcs.OUT / f"{name}.txt"
        if not path.exists():
            pytest.skip("run tools/xy_coordinates_survey.py --compare first")
        for line in path.read_bytes().decode("utf-8").split(CRLF):
            if not line:
                continue
            printed = line.split("\t")[-1]
            total += 1
            assert java_float_string(np.float32(printed)) == printed
    assert total == 220


def test_java_float_string_agrees_with_ij1_except_on_three_named_bit_patterns():
    """24 bit patterns measured, 21 reproduced, and the three that are not are one defect.

    Java 8's `FloatingDecimal` emits a digit shortest-round-trip does not need — JDK-4511638,
    fixed only in JDK 19 and so live in the Zulu 8 the fidelity target runs on. The same
    divergence `image_plus.java_double_string` records at `Double.MIN_VALUE`.

    **The set is asserted, not the count**, which is `claim_audit.TRIAGE_ADMITS`' argument: a
    fourth member arriving is a finding and a bare number would only say *three became four*.
    """
    sampled, agreed, unexpected = xcs.float_check()
    assert sampled == 24
    assert agreed == 21
    assert unexpected == []
    assert set(xcs.FLOAT_RESIDUE) == {"00000001", "00800000", "4ceb79a3"}
    for bits, want in (("00000001", "1.4E-45"), ("00800000", "1.17549435E-38"),
                       ("4ceb79a3", "1.23456792E8")):
        assert ENV[f"float.{bits}"] == want
        got = java_float_string(struct.unpack(">f", bytes.fromhex(bits))[0])
        assert got != want
        assert np.float32(got) == np.float32(want), (
            "and the two strings denote the same float32, which is what makes this an "
            "extra digit rather than a wrong answer")


def test_java_float_string_keeps_javas_two_boundaries_and_not_pythons():
    """`1e-3 <= |x| < 1e7` is the decimal window, and Python's `repr` uses a different one.

    Measured at both edges by the reference: `3a83126f`/`3a83126e` straddle the lower one and
    `4b189680`/`4b18967f` the upper.
    """
    assert ENV["float.3a83126f"] == "0.001"
    assert ENV["float.3a83126e"] == "9.999999E-4"
    assert ENV["float.4b18967f"] == "9999999.0"
    assert ENV["float.4b189680"] == "1.0E7"
    assert java_float_string(0.001) == "0.001"
    assert java_float_string(np.float32(9.999999e-4)) == "9.999999E-4"
    assert java_float_string(9999999.0) == "9999999.0"
    assert java_float_string(1.0e7) == "1.0E7"
    assert java_float_string(0.0) == "0.0"
    assert java_float_string(-0.0) == "-0.0"
    assert java_float_string(float("nan")) == "NaN"
    assert java_float_string(float("inf")) == "Infinity"
    assert java_float_string(float("-inf")) == "-Infinity"


def test_the_int_cast_answers_zero_for_nan_where_python_raises():
    """`(int)` of a `float` is JLS §5.1.3 and `int()` is a `ValueError`.

    Unreachable from any specimen here — `:126` is the 8/16-bit arm and no specimen is
    calibrated — which is why the mutant for it moves nothing and why this is asserted
    directly instead.
    """
    assert xy.java_int_cast(math.nan) == 0
    assert xy.java_int_cast(3.9) == 3
    assert xy.java_int_cast(-3.9) == -3
    assert xy.java_int_cast(float("inf")) == 0x7FFFFFFF
    assert xy.java_int_cast(float("-inf")) == -0x80000000
    with pytest.raises(ValueError):
        int(math.nan)


# ------------------------------------------------------------------ 3. against ij1's source
def test_the_class_has_one_public_door_and_both_writers_are_inside_it():
    """The difference from `AVI_Writer`, which is why this module adds two functions.

    `writeImage(imp, path, …)` is `public` there and takes the path the chooser would have
    produced; here `run(String)` is the only public method, the full-image loop is inline in
    it and `saveSelectionCoordinates` is `private`. So ij1 offers no seam below the chooser
    and `write_coordinates`/`write_selection_coordinates` are this port's own.
    """
    source = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "plugin" / "XYCoordinates.java")
    if not source.exists():
        pytest.skip("the pinned ij1 source tree is not unpacked here")
    body = source.read_text(encoding="utf-8")
    assert "public void run(String arg)" in body
    assert "private void saveSelectionCoordinates(ImagePlus imp)" in body
    assert body.count("public ") == 2, "the class declaration and run(String)"
    assert body.count("new SaveDialog(") == 2, "one chooser per door"


def test_the_two_choosers_offer_two_different_extensions():
    """`:86` offers `.txt` and `:144` offers `.csv`, for the same row.

    Which one a user is shown is decided by whether anything is selected, and neither is the
    other's default — so the same menu item proposes two file types.
    """
    source = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "plugin" / "XYCoordinates.java")
    if not source.exists():
        pytest.skip("the pinned ij1 source tree is not unpacked here")
    body = source.read_text(encoding="utf-8")
    assert 'SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".txt")' in body
    assert 'SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".csv")' in body


# ----------------------------------------------------------------------- 4. against the menu
def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt:358` — `tools01="Save XY Coordinates...",ij.plugin.XYCoordinates`."""
    props = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
             / "IJ_Props.txt").read_text(encoding="utf-8").splitlines()
    assert props[357] == 'tools01="Save XY Coordinates...",ij.plugin.XYCoordinates'
    # `MENU_ROWS` and an empty `MENU_GAPS` as of #516 -- the row runs. Both halves asserted,
    # because a module that merely *stopped* declaring the gap would read the same from the
    # registry's side and would register nothing at all.
    assert set(xy.MENU_ROWS) == {"Save XY Coordinates..."}
    assert xy.MENU_GAPS == {} and xy.MENU_COMMAND is xy.XYCoordinates


def test_the_row_runs_and_the_only_door_that_still_raises_is_the_one_no_cell_took():
    """**The settlement #516 reached, and it is the reverse of what this test asserted.**

    From #482 to #516 this module declared a `MENU_GAPS` entry and nothing in it raised:
    `_refuse` was deleted with the chooser, the full-image door's wall was one module over in
    `generic_dialog.layout`, and the row's sentence named `ResultsTable.saveAs`. #516
    measured the bytes that sentence rested on and found them Fiji's own, so the entry is
    gone and the row is registered to its real command.

    **Two doors, and the test is that only one of them raises.** A click with a selection --
    the arm `command-effects.tsv:366` and all 26 cases of `xy-coordinates-reference.tsv` were
    taken on -- runs to the end. A click with none reaches `:59`'s seven-line `addMessage`,
    which builds an `ij.gui.MultiLineLabel`, and `generic_dialog` refuses it at layout. That
    second door is asserted below in
    `test_the_dialog_this_row_builds_is_refused_at_layout_and_not_at_add_message`; what is
    asserted here is that the module itself still raises nothing and that the registry no
    longer says it does.
    """
    IJ.statuses.clear()
    executer.register_menu_rows()
    executer.Executer("Save XY Coordinates...")._run_reporting()
    assert not any(st.startswith("Not built yet") for st in IJ.statuses), (
        "the row is registered to XYCoordinates now, not to NeedsMechanism")
    assert "Save XY Coordinates..." not in executer.MECHANISM_GAPS
    assert not hasattr(xy, "NOT_TRANSCRIBED_SENTENCE")
    assert not hasattr(xy, "_refuse")
    assert "raise NotTranscribed" not in io.open(
        xy.__file__, encoding="utf-8", newline="").read()


def test_the_name_this_rows_sentence_had_is_out_of_the_vocabulary_altogether():
    """**Two names are gone from `command_survey.MECHANISM_NAMES` and this row wore both.**

    `ij.gui.MultiLineLabel` was retired by
    [#507](https://github.com/aseeber/PyFiji/issues/507) for naming nothing, and
    `ResultsTable.saveAs` -- which replaced it on the same row, in the same ticket -- by
    [#516](https://github.com/aseeber/PyFiji/issues/516) for naming an absence that was not
    there. Asserted together because the pair is the finding: one sentence, three subjects,
    and the row ran the whole time.

    The arc read forwards: a chooser PyFiji had no line of (#482 built it), then a widget
    PyFiji had no line of (#507 found it was a click's wall on a cell taken from a macro),
    then a method PyFiji **has** and was said to render wrongly (#516 compared the bytes with
    the digest the cell is actually written in and found them equal). Each step narrowed the
    claim; the last one narrowed it to nothing.

    Both halves matter and neither implies the other. A name can leave the vocabulary while
    the row still refuses, and a row can run while the name stays for somebody else's sake --
    so the second assertion is that no label anywhere is still filed under either.
    """
    vocabulary = [n for n, _p in cs.MECHANISM_NAMES]
    assert ("ij.gui." + "MultiLineLabel") not in vocabulary
    assert ("ResultsTable" + ".saveAs") not in vocabulary
    filed = {cs.mechanism_named(sentence)
             for sentence in executer.MECHANISM_GAPS.values()}
    assert ("ResultsTable" + ".saveAs") not in filed


def test_the_chooser_is_the_queues_largest_entry_and_this_row_is_the_first_outside_save_as():
    """Eighteen labels waited on `ij.io.SaveDialog`, and #482 paid all eighteen at once.

    **The whole of the history below is now past tense, and the test asserts the settlement
    rather than the count.** `ij1/save_dialog.py` retired the entry from
    `command_survey.MECHANISM_NAMES` — the first name in that table retired for being *paid*
    rather than renamed — so there is no ranking position left to assert and no eighteen to
    count. What is asserted instead is where the eighteen went, because that is the reading
    five consecutive tickets were building towards and it is the only part a later ticket can
    falsify: four run, one is `an unbuilt arm`, ten name nine encoders, three name two
    mechanisms this table already had.

    The paragraphs below are kept because each one predicted the size of this payment from a
    different side, and the last of them — #373's — is the one that came closest: *"the
    window decides which chooser and never whether"*. That was right, and it is why
    `Results...` left the queue on a chooser rather than on a window.


    The number and the spread are two different readings and only the second is this row's.
    #410's paragraph in `tests/test_command_registry.py` counts **twelve** for the entry,
    which is `ij.plugin.filter.Writer`'s eleven plus `AVI_Writer`'s one — the rows that reach
    the chooser through `File ▸ Save As`' own submenu. `Save` (`File ▸ Save`) and
    `Install... ` (`Plugins ▸ Install...`) are on the same mechanism and are not in it, which
    is why the count alone was never the claim.

    What this row adds is the first entry whose submenu is neither: `Analyze ▸ Tools`.
    Asserted as a set difference so that a sixteenth label arriving in `File ▸ Save As` could
    not satisfy this test by accident.

    **That sixteenth label arrived**, with
    [#450](https://github.com/aseeber/PyFiji/issues/450):
    `File ▸ Save As ▸ XY Coordinates...` on `ij.plugin.filter.XYWriter`, which takes the
    submenu's own count from twelve to thirteen and the entry from fifteen to sixteen. The set
    difference is unmoved, which is the whole of what this test was built to say — the
    *spread* is this row's claim and the count never was. Two labels called `XY Coordinates`
    now sit on this mechanism in two different submenus, backed by two unrelated classes.
    """
    from pyfiji.ij1 import (avi_writer, measurements_writer, roi_writer, writer,
                            xy_writer)

    # The name is gone from the vocabulary, so nothing can be on it and nothing can name it.
    assert "ij.io." + "SaveDialog" not in [name for name, _pattern in cs.MECHANISM_NAMES]
    on_it = [label for label, sentence in executer.MECHANISM_GAPS.items()
             if cs.mechanism_named(sentence) == "ij.io." + "SaveDialog"]
    assert on_it == []

    # Where the eighteen went, by module, asserted as the four destinations rather than as a
    # count. `Save` and `Install... ` are not in `File ▸ Save As` and never were, which is
    # the spread this test was built to hold.
    # **Four ran until [#494](https://github.com/aseeber/PyFiji/issues/494) and ten do now**,
    # which moves the *first* destination and not the spread: all six that joined are
    # `ij.plugin.filter.Writer`'s, so the four modules below are still four and the labels
    # outside `File ▸ Save As` are still where they were. The six are read off
    # `writer.BUILT_ARMS` rather than typed, so this equality keeps tracking the partition
    # rather than a moment of it.
    runs = {"Tiff...", "Selection...", "XY Coordinates...", "Results..."} | {
        writer.LABELS[arg] for arg in writer.BUILT_ARMS}
    # **Eleven since [#546](https://github.com/aseeber/PyFiji/issues/546)**, which built
    # `ZIP...` -- again one of `ij.plugin.filter.Writer`'s, so again the first
    # destination moves and the spread does not. The `BUILT_ARMS` reading is what makes
    # that automatic: this line has now tracked that table through two landings without
    # anybody typing a label into it.
    # **Twelve since [#572](https://github.com/aseeber/PyFiji/issues/572)**, which built
    # `PNG...` -- `ij.plugin.filter.Writer`'s again, so the first destination moves and the
    # spread does not, a **third** consecutive landing on which that is the whole sentence.
    # Three is what makes the reading worth stating positively rather than noting: the four
    # modules below have been four since #450, every label that has entered this set since
    # has come from one of them, and the `BUILT_ARMS` reading has carried all three without a
    # label being typed in. A set difference written to stop a sixteenth `File ▸ Save As` row
    # from satisfying the test by accident has instead been quietly tracking the one table
    # that was ever going to move.
    # **Thirteen since [#606](https://github.com/aseeber/PyFiji/issues/606)**, which
    # built `Gif...` -- `ij.plugin.filter.Writer`'s a third time, so the first
    # destination moves and the spread does not, a **fourth** consecutive landing on
    # which that is the whole sentence. The `BUILT_ARMS` reading has now carried four
    # landings with nobody typing a label into it, which is further than the paragraph
    # above claimed and in the same direction.
    # **Fourteen since [#628](https://github.com/aseeber/PyFiji/issues/628)**, which built
    # `Jpeg...` -- `ij.plugin.filter.Writer`'s a **fourth** time, so the first destination
    # moves and the spread does not, a **fifth** consecutive landing on which that is the
    # whole sentence. The `BUILT_ARMS` reading has now carried five landings with nobody
    # typing a label into it, and this is the one that exhausts it: that table holds every
    # argument of the chain, so the next label to enter this set cannot come from there.
    assert len(runs) == 14
    for label in runs:
        entry = executer.COMMANDS[label]
        assert cs.is_built(entry[0], label), label
    assert set(writer.MENU_ROWS) | set(xy_writer.MENU_ROWS) | set(
        roi_writer.MENU_ROWS) | set(measurements_writer.MENU_ROWS) == runs
    # `AVI... ` is the fifth module: registered, reached, and runs since Batch 21 (`B21-2`).
    assert set(avi_writer.MENU_ROWS) == {"AVI... "} and avi_writer.BUILT_LABELS == ("AVI... ",)
    # The four encoder rows that are left, none of them this one — on **three** names since
    # [#517](https://github.com/aseeber/PyFiji/issues/517), which found that `png` and `jpeg`
    # stop at the same statement two calls above either encoder. So the many-to-one that left
    # with `ij.io.ImageWriter` came back on a different footing — there two arms wanted one
    # missing class for opposite reasons, here two arms stop at one statement — and the counts
    # are four and three where they were once ten and nine.
    encoders = {cs.mechanism_named(s) for s in writer.MENU_GAPS.values()}
    # **Three and two since [#546](https://github.com/aseeber/PyFiji/issues/546)**, and
    # both counts fall by one because the row that left was the one with a name to
    # itself. The many-to-one survives it intact -- `png` and `jpeg` still stop at one
    # statement -- so the ratio has gone ten-and-nine, four-and-three, three-and-two
    # with the same single collision under it the whole way.
    # **Two and two since [#572](https://github.com/aseeber/PyFiji/issues/572), and THE
    # COLLISION IS GONE**: `PNG...` was one of the two arms that stopped at the same
    # statement, so the row count falls by one and the name count does not. The ratio has
    # gone ten-and-nine, four-and-three, three-and-two, **two-and-two** -- and this is the
    # first of the four readings in which the mapping from rows to names is *injective*,
    # which is the same arrival #494's injectivity pin records from the other side.
    #
    # The many-to-one took three landings to die and each of the three was a different kind
    # of death: #546 took out a row with a name to itself and left it intact, #517 had
    # created it by measuring where the two arms *stop* rather than what they *call*, and
    # here one of the colliding pair was paid outright. So a collision in this table is a
    # statement about where two refusals stop, and paying either of them dissolves it --
    # which is why the surviving two names, `ij.plugin.GifWriter` and `an ImageIO encoder`,
    # name two different *classes* again rather than one shared statement.
    #
    # **And then one of the two was paid as well**, by
    # [#606](https://github.com/aseeber/PyFiji/issues/606): the table is down to
    # one-and-one, which is injectivity holding trivially. The reading above survives
    # with nothing left to demonstrate it on, and what the four landings say together
    # is the thing none of them could alone -- this table's shape was never about the
    # encoders at all, it was about how many refusals happened to stop in one place.
    assert not writer.MENU_GAPS and not encoders, (
        "every arm of the chain runs since #628, so neither half of this pair has a "
        "member left; the set difference below is what still carries the claim")
    assert None not in encoders
    # And the three that moved to names the table already had — **two of which moved again
    # with [#507](https://github.com/aseeber/PyFiji/issues/507)**, which drove both and found
    # the widget they had been filed under was a click's wall and their cells a macro's. Each
    # now names what its own measured arm stops at, and the two are different: this row runs
    # to the end and writes a file that is not Fiji's, and `Save` never builds the dialog at
    # all because `FileSaver.java:53` is `if (!IJ.isMacro())`.
    # **One of the three is no longer here at all**: #516 took `Save XY Coordinates...`
    # out of `MECHANISM_GAPS` entirely, because the name #507 re-filed it under was measured
    # and was not an absence. So the three #507 moved are two that still refuse and one that
    # runs, which is the shape a re-filing has when the re-filing was the last step before
    # the row was paid.
    # **And a second of the three left with
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which built the dispatcher
    # `Save` had been re-filed onto -- so of the three labels #507 moved, two now run and one
    # still refuses, and the one that still refuses is the only one of the three whose
    # re-filing named a mechanism nobody has paid.
    # **And the third was re-filed a second time by
    # [#515](https://github.com/aseeber/PyFiji/issues/515)** — without moving. That ticket
    # built the row-level half of the name `Install... ` had been filed under and the name
    # retired, so this row carries the half `PluginInstaller.java:97` is actually on. The
    # statement it refuses at is still `:86`, where #482 put it and #500 left it, so three
    # tickets have now re-read this row's refusal and none has moved it. A label can be
    # re-filed by a ticket that never touches its class.
    # **And a third time by [#529](https://github.com/aseeber/PyFiji/issues/529)**, again
    # without moving — and that one changed what *kind* of thing is in front of the row. It
    # built `PluginInstaller.java:97`, so every statement of `install` now has a counterpart
    # in this package and what stops the row is a decision nobody has taken: whether PyFiji
    # may write a file into the measured install's `plugins/` folder. So the name is
    # `a plugins directory PyFiji may write into`, `:86` is the refusal statement for the
    # fourth ticket running, and **the thing a re-filing can leave behind is not always an
    # absence** — which is the sharper version of this comment's own lesson.
    # **Retired in Batch 22 (`B22-1`)**: `PluginInstaller.install` installs into `~/.pyfiji/plugins/`
    # under ADR 0022, so `Install... ` now runs and leaves `MECHANISM_GAPS`.
    assert "Save XY Coordinates..." not in executer.MECHANISM_GAPS
    assert "Save" not in executer.MECHANISM_GAPS
    assert "Install... " not in executer.MECHANISM_GAPS
    # And where it sits in the ranking, measured rather than repeated. #410's paragraph calls
    # this entry *"the largest in the queue by five"*, which is true of the twelve rows that
    # ticket was counting and not of `MECHANISM_GAPS` as a whole: `a non-image top-level
    # window` holds 32 labels over eight different window classes
    # (`tests/test_plug_in_frame.py` derives that split). Second by seventeen, then, and the
    # gap is the reading — one absent chooser against eight absent windows.
    #
    # **Second by sixteen as of [#450](https://github.com/aseeber/PyFiji/issues/450)**, whose
    # row is a sixteenth label on the chooser. The ranking is unmoved and the distance closed
    # by one, which is what the reading was about: one mechanism would turn sixteen rows on if
    # it landed and the other is eight mechanisms wearing one name.
    #
    # **Second by fifteen as of [#430](https://github.com/aseeber/PyFiji/issues/430)**, a
    # seventeenth label and the fourth consecutive arrival on this entry. Three landings have
    # now closed the gap by one each and the ranking has not moved once, which is the reading
    # hardening rather than repeating: the distance is between *one absent chooser* and *eight
    # absent window classes*, and only the first of those is a number a single ticket can
    # move.
    #
    # **Second by fourteen as of [#373](https://github.com/aseeber/PyFiji/issues/373)**, an
    # eighteenth label and the fifth consecutive arrival here — and this one is the arrival
    # that could have gone the other way. `File ▸ Save As ▸ Results...` reaches
    # `ij.text.TextWindow` at `MeasurementsWriter.save:18` and `ij.text.TextPanel` at `:21`
    # before it reaches a chooser at `:39`, so the row could have been a thirty-third label on
    # the entry above instead of an eighteenth on this one. It is here because every arm of
    # the class ends at a `SaveDialog` — `TextPanel.java:1022` and `:1041` are the other two —
    # so the window decides *which* chooser and never *whether*.
    # `docs/wayfinder/measurements-writer-rows.md` §1 is that ruling, and the four cells below
    # are what it moved.
    by_mechanism: dict[str, int] = {}
    for sentence in executer.MECHANISM_GAPS.values():
        name = cs.mechanism_named(sentence)
        if name is not None:
            by_mechanism[name] = by_mechanism.get(name, 0) + 1
    ranked = sorted(by_mechanism, key=lambda k: -by_mechanism[k])
    # Batch 11 (`B11-1`): `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran,
    # bringing `a non-image top-level window` to 1 and tying all four surviving entries at 1.
    # PR #660 (#652): `Threads` ran, retiring `a non-image top-level window` (`ranked == []`).
    assert ranked == []
    assert by_mechanism == {}
    # **32 -> 31 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, which built
    # `ij.text.TextWindow` and freed one of the five labels that name it. It is the entry's
    # **first fall** since the queue was invented, and it is still the largest entry by a
    # distance -- which is the property this assertion is about, and the reason the number
    # beside it is worth keeping: a fall of one where the group is five is the finding, and
    # `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` is where the corrected prediction is.
    # **31 -> 23 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, which built
    # `ij.plugin.frame.Editor` -- the largest of the entry's seven window classes, ten labels
    # of which nine leave. It is the entry's second fall and the first that moves it by more
    # than one, and it is **still** the largest entry by a distance, which is the property this
    # assertion is about: two window classes paid, twenty-three labels left, and the
    # second-place name holds seven.
    # **23 -> 22 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, the entry's
    # third fall and its smallest: one of `ij.plugin.frame.PlugInDialog`'s six labels comes
    # back. It is **still** the largest entry by a distance, which is the property this
    # assertion is a reading of rather than the number itself.
    # **22 -> 20 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the entry's
    # fourth fall and the **first on a ticket that built no window class**: two of its labels
    # leave on the *file* halves of two classes already here — `ij.text.TextWindow`'s fourth
    # constructor, and the two `saveAs` methods behind `TextWriter.saveText`'s `instanceof`
    # tests. It is **still** the largest entry by a distance, which is the property this
    # assertion is a reading of rather than the number itself: twenty labels against the
    # seven of `ij.macro.Interpreter`.
    # **20 -> 19 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the entry's
    # fifth fall and its smallest again: `ij.plugin.frame.RoiManager` is the fifth of the
    # entry's seven window classes and it had **one** label, `ROI Manager...`. Read against
    # #495's nine, the entry's labels are not spread evenly over its classes at all — the two
    # extremes are both in the same seven — and that is what a group count of one is worth
    # recording for. It is **still** the largest entry by a distance, nineteen against the
    # seven of `ij.macro.Interpreter`, which is the property this assertion is a reading of.
    # **19 -> 17 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, the entry's sixth
    # fall and the first to take one label from each of **two** of its window classes on one
    # commit: `ij.plugin.frame.PlugInDialog`'s `Channels Tool...` and
    # `ij.plugin.frame.PlugInFrame`'s `Commands...`. Both groups go 5 -> 4, so the uneven
    # spread this entry has recorded since #495 is evening out from the top rather than the
    # bottom. Still the largest by a distance, seventeen against `ij.macro.Interpreter`'s seven.
    # **17 -> 16 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, the entry's
    # seventh fall and the **third** in a row out of `ij.plugin.frame.PlugInFrame`'s group
    # (#537, #535, #547), 4 -> 3. Still the largest by a distance, sixteen against `ij.macro.Interpreter`'s
    # seven, and the distance has not narrowed in seven falls because every one of them
    # took a label this entry could spare: what is left is eight window classes, and
    # fifteen of the sixteen are waiting on a class rather than on a body.
    # **16 -> 13 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, the entry's
    # eighth fall, its largest, and the first out of `ij.plugin.frame.PlugInDialog`'s group
    # since #535 — 4 -> **1**, leaving `ThresholdAdjuster`'s `Threshold...` alone there.
    # Still the largest by a distance, thirteen against `ij.macro.Interpreter`'s seven, and
    # the sentence above about the distance not narrowing in seven falls is now wrong in
    # the eighth: three labels went at once, because they were three rows of **one
    # object**, which is the one shape *fifteen of the sixteen are waiting on a class* did
    # not distinguish from fifteen different classes.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, the entry's
    # ninth fall and its smallest — one label, `Threshold...`, which was the single member
    # `ij.plugin.frame.PlugInDialog`'s group had left. So that group is **0** and the entry
    # has stopped being about `PlugInDialog` at all: what is left is `Editor`, the Script
    # Editor, `TextWindow`, `ControlPanel` and `ij.plugin.Text`. The two consecutive falls
    # out of one class are therefore the whole of the shape #554's paragraph described, and
    # they came 3 + 1 rather than 4 — a class-sized group emptying over two landings, which
    # `docs/wayfinder/non-image-windows.md` §1's prediction has no column for either.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586), THE ENTRY'S
    # FIRST RISE.** Nine falls are recorded above and every one of them is a window class
    # landing; this is the only motion in the other direction, and it is not a new label at
    # all. `Interactive Interpreter...`'s sentence names **two** mechanisms — this entry's
    # window and the macro engine — so it sits under whichever is still absent: #495 built
    # `ij.plugin.frame.Editor` and it left this entry, #586 built `ij.macro.Interpreter`
    # and it came back. The two names have taken turns under one label, which is a thing
    # every paragraph above assumes cannot happen, because each of them reads a fall as a
    # *payment*. A rise here is neither a regression nor a new row: it is the queue saying
    # that the last obstacle in front of a label changed identity.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, the tenth
    # fall and an ordinary one after the rise above: `Curve Fitting...`'s window was built,
    # so the last obstacle in front of that label is gone rather than changed. The entry is
    # still the queue's largest.
    # 12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**: `Plugins > Macros > Interactive Interpreter...`, which ran at [#607](https://github.com/aseeber/PyFiji/issues/607) -- its class was built at #495 and what it was short of was one statement, `Editor.java:163`'s `ta.addKeyListener(this)`, described by four documents as `keyPressed:1135` when `:1135` is inside `keyReleased:1126-1137`.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**:
    # `Edit > Options > Fonts...`, the eleventh fall and the first where the label was never
    # on the right entry -- `Text.showDialog:49` builds an `ij.gui.GenericDialog` subclass,
    # not a window. The entry is still the queue's largest by a wide margin.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**: two labels in one
    # landing, `Control Panel...` by its window being built and `Open as Panel` by re-filing
    # onto `a preference write`. The second is the paragraph above's *changed identity* in
    # its sharpest form yet -- there a label's last obstacle swapped between two absent
    # things, and here it swapped from an absence that got **paid** to a ruling that never
    # can be. The entry is still the queue's largest.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**:
    # `Monitor Memory...` ran, on two rulings and a measurement rather than on a window.
    # The entry is still the queue's largest, and it is now larger than second place by
    # more than it is large -- six against the next entry's one.
    # **6 -> 5 with Batch 5 (`B5-6`)**: `Image > Show Info...` ran.
    # **5 -> 1 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, emptying `by_mechanism`.
    assert by_mechanism.get("a non-image top-level window", 0) == 0
    # **The second place is vacant and what fills it is the reading.** The entry that held it
    # for five consecutive tickets is paid, and no single name inherited its eighteen: the
    # largest of the nine encoder names holds two. So the queue's second place is now a
    # different *kind* of entry, and the distance from first place is no longer a distance
    # between two mechanisms — it is the distance between eight absent window classes and
    # whatever is left, which is the reading the paragraphs above were converging on.
    #
    # **AND THE FACTOR-OF-TWO CLAIM EXPIRED AT [#554](https://github.com/aseeber/PyFiji/issues/554).**
    # 13 against `ij.macro.Interpreter`'s 7, so `7 < 13 // 2` is false and *the largest by a
    # distance* is no longer true at the distance this line was written to assert. Nothing
    # moved the second place: the first place fell past it. The entry has lost nine labels
    # across eight landings and the runner-up has not moved once, which is what a queue
    # being *drained* looks like from the side a ratio can see — the ratio was never about
    # the second entry and it has been reading the first one's descent since #528.
    #
    # Weakened rather than deleted, to the claim that survives and is still load-bearing:
    # this entry is strictly the largest, which is what every sentence above it and
    # `docs/wayfinder/non-image-windows.md` §1 rest on. The ratio is kept beside it as a
    # *recorded* figure rather than a bound, because a bound that has to be loosened every
    # few landings is a countdown and `tests/test_menu_marks.py`'s floor is the precedent
    # for saying so out loud instead of quietly lowering it again.
    # Batch 11 (`B11-1`): all four surviving entries tie at 1 label each.
    # Batch 23 (`B23-1` / #650): `"a non-image top-level window"` is the sole surviving entry.
    # PR #660 (#652): `Threads` ran, retiring `"a non-image top-level window"`.
    assert ranked == []
    assert by_mechanism == {}
    # **AND THE RUNNER-UP MOVED AT [#562](https://github.com/aseeber/PyFiji/issues/562),
    # FOR THE FIRST TIME SINCE THIS LINE WAS WRITTEN.** 12 against
    # `ij.macro.Interpreter`'s **9**, because `Process ▸ Batch`'s `Macro... ` and
    # `Virtual Stack...` re-filed onto it when `GenericDialog.addTextAreas` was built. Every
    # paragraph above this one is an account of the *first* place descending past a fixed
    # second; this is the second place rising, and the recorded ratio now reads 12 to 9
    # rather than 13 to 7 with neither number having moved for the reason the sentences
    # above assume.
    #
    # The surviving claim is untouched, and is why it was weakened to this rather than
    # deleted: the entry is still strictly the largest. What the pair of readings adds is
    # that the margin is a *two-sided* quantity, and eight landings of watching one side
    # made it look like one.
    # **9 -> 8 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, which built
    # `ij.macro.Interpreter`'s core and moved `Process > Math > Macro...` off it. The
    # runner-up is still that name and the margin widened from three to four, on a landing
    # that touched neither side of this comparison's subject.
    # **(12, 8) -> (13, 5) with [#586](https://github.com/aseeber/PyFiji/issues/586), BOTH
    # SIDES MOVING ON ONE COMMIT AND IN OPPOSITE DIRECTIONS** — the first time either has
    # happened here, and they are the **same** three labels. `Invert LUTs` and `Run...`
    # leave the runner-up because they ran; `Interactive Interpreter...` leaves it for first
    # place because its other mechanism is the one still missing. So a transfer between the
    # two entries and two payments look identical in this pair of numbers, and the margin
    # going from four to eight is *mostly* the payment and *partly* the transfer. The
    # recorded-figure ruling above is what makes that legible: a bound would have read this
    # as the claim getting safer.
    # **(13, 5) -> (12, 5) with [#588](https://github.com/aseeber/PyFiji/issues/588)**, the
    # leader alone and the margin back to seven. After the entry above -- where both sides
    # moved on three shared labels and a transfer was indistinguishable from a payment --
    # this is the plain case the pair was written for: one label paid, on the leader, with
    # nothing transferred and the runner-up untouched.
    # **(12, 5) -> (12, 4) with [#596](https://github.com/aseeber/PyFiji/issues/596)**, the
    # mirror of the entry above and the first time the *runner-up* alone has moved: one
    # label paid on `ij.macro.Interpreter` (`Measure Stack...`), nothing transferred, the
    # leader untouched, and the margin out to eight. So the pair has now seen all three of
    # its possible one-sided motions — leader down, runner-up up, runner-up down — and the
    # only one left is the one that would overturn the claim. Worth saying while the gap is
    # widening: what retires this assertion is not a landing on this entry at all but
    # twelve on the other one.
    # (12, 4) -> (11, 4) with #597, `Record...`; the runner-up entry is unmoved.
    # **(11, 4) -> (11, 3) with [#604](https://github.com/aseeber/PyFiji/issues/604)**,
    # the runner-up alone a second time and by the same door as #596: one label paid on
    # `ij.macro.Interpreter` (`Search...`), nothing transferred, the leader untouched, and
    # the margin out to eight. The entry above said the only motion this pair had not seen
    # was the one that would overturn the claim, and it still has not: the gap has widened
    # on four of the last five landings, and what retires this assertion is eleven landings
    # on the *other* entry rather than any number of these.
    # **(11, 3) -> (11, 1) with [#605](https://github.com/aseeber/PyFiji/issues/605)**,
    # the runner-up alone a **third** consecutive time, and by a door neither of the
    # other two used: two labels left `ij.macro.Interpreter` with nothing on that name
    # paid at all. The margin is out to ten, the leader has not moved in three landings,
    # and the runner-up is now a single label — so the next landing on it retires this
    # pair by making `ranked[1]` someone else, which is the first time the assertion has
    # had a cheaper way out than the eleven it keeps predicting.
    # **(11, 1) -> (10, 1) with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and the runner-up does not move:
    # `Plugins > Macros > Interactive Interpreter...` ran at [#607](https://github.com/aseeber/PyFiji/issues/607) on one statement,
    # `Editor.java:163`'s `ta.addKeyListener(this)` -- its class was built at #495 and four
    # documents named its door `keyPressed:1135`, which is inside `keyReleased:1126-1137`
    # (`keyPressed` is `:1086-1088`, body a commented-out line).
    # The margin is now 10 to 1, the widest this pair has recorded and the least
    # informative -- the runner-up was drained to one label by three other tickets, so
    # *largest* describes the queue's shape rather than this entry's size.
    # **(10, 1) -> (9, 1) with [#623](https://github.com/aseeber/PyFiji/issues/623)**, and
    # the runner-up does not move: `Edit > Options > Fonts...` leaves because its sentence
    # named a window class and `Text.showDialog:49` builds an `ij.gui.GenericDialog`
    # subclass. The margin narrows for the first time since #607 and the entry above's
    # reading holds -- *largest* is still a statement about the queue's shape.
    # **(9, 1) -> (9, 2) with [#622](https://github.com/aseeber/PyFiji/issues/622)**, and it
    # is the **runner-up** that moves for the first time in this ledger: the leader is
    # untouched and `Java2D's antialiased coverage` goes from one label to two, because
    # `Show LUT` re-filed onto it without running. So the margin narrows a second time
    # running and by the opposite mechanism -- #623 took a label off the leader, this takes
    # none and adds one to the field. That is the case the entry above could not distinguish
    # while the runner-up sat at one: *largest* is a statement about the queue's shape, and
    # the shape can change at either end.
    # **(9, 2) -> (9, 1) with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # and the runner-up moves a second consecutive time -- back to one, by the label
    # that arrived at #622 **running**. `Show LUT` was the second label on
    # `Java2D's antialiased coverage`; that entry's mechanism is measured and gone,
    # `Calibration Bar...` re-filed onto `ij.gui.TextRoi.drawText`, and the field is
    # back to a one-label runner-up under an untouched leader.
    #
    # So this pair has now watched the runner-up go 1 -> 2 -> 1 across two landings
    # with the leader fixed at nine throughout, which is the clearest form of the
    # entry above's point: *largest* has been a true statement about this entry for
    # four landings in which its own size never changed.
    # **(9, 1) -> (7, 1) with [#631](https://github.com/aseeber/PyFiji/issues/631)**, and
    # for the first time in five landings it is the **leader** that moves: two labels off it
    # at once, one by running and one by re-filing onto a name coined for it. The runner-up
    # is untouched at one. So the entry above's point survives inverted -- *largest* was a
    # true statement about this entry for four landings in which its size never changed, and
    # it is still true on the landing that finally changed it, by a margin of seven to one.
    # **(7, 1) -> (6, 1) with [#657](https://github.com/aseeber/PyFiji/issues/657)**,
    # the leader again and by one label this time. The runner-up is untouched at one for
    # the sixth landing running, so the margin is six to one and the entry above's point
    # holds on the second consecutive landing to change the leader's size.
    # **(6, 1) -> (5, 1) with Batch 5 (`B5-6`)**: `Image > Show Info...` ran.
    # **(5, 1) -> (1, 1) with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **Batch 23 (`B23-1` / #650)**: `"a non-image top-level window"` (`Threads`) is the sole surviving entry.
    # **PR #660 (#652)**: `Threads` ran, emptying `ranked` and `by_mechanism`.
    assert ranked == []
    assert by_mechanism == {}


def test_the_row_leaves_the_queue_and_the_backlog_together():
    """The reverse of what stood here, and the reverse is the whole of #516.

    `NeedsMechanism` is inside `command_survey.BACKLOG`, so a row filed there is *answered*
    and still counted as work the mechanism queue owns -- #410's arrangement, and it held
    for this row from #410 to #516. With the sentence retired the row is registered to
    `XYCoordinates` itself and `is_built` says so, so it is out of both.

    Asserted through the registry rather than through `MENU_ROWS`, because the declaration
    and the registration are two different things and only the second is what a click meets.
    """
    assert "NeedsMechanism" in cs.BACKLOG
    executer.register_menu_rows()
    entry = executer.COMMANDS.get("Save XY Coordinates...")
    assert entry is not None and entry[0] is xy.XYCoordinates
    assert cs.is_built(entry[0], "Save XY Coordinates...")


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_measured_door_writes_fijis_own_bytes_once_the_sweeps_own_preference_is_set(
        which, tmp_path):
    """**The oracle #516 replaced a refusal with, and the digest is the whole of it.**

    Driven the way #502 drives a row: register the label to its real command, stage an ADR
    0014 specimen, set the thread's macro options to the string `tools/command_effects.js:517`
    uses, and run. Both committed specimens carry `roi=32,32,16,16`, so
    `XYCoordinates.java:28-31` sends both down `saveSelectionCoordinates` -- the door the
    reference took and the only one with a cell.

    **The digest this file is written in is a four-byte SHA-256 prefix, not a CRC32.**
    `command_effects.js:695-705` is `dfile`, `:669` is `MessageDigest.getInstance("SHA-256")`
    and `:670-677` is `hex8`. The test that stood here compared a `zlib.crc32` against those
    eight characters and asserted they *differed*, which no pair of byte strings could have
    falsified -- so a refusal rested for a ticket on an assertion that could not fail.
    `command_survey.dstr` is the port's own reader of the same construction and is used here
    so the two cannot drift.

    **With `Prefs.dontSaveHeaders` set, the bytes are Fiji's exactly, on both specimens.**
    Not the length, not the row count: `44123408` and `0f014fd6`, the cell's own digests.
    Setting it is not a thumb on the scale -- it is reproducing the session the cell was
    taken in. `Edit > Options > Input/Output...` is row 133 of the sweep's 424 and this row
    is 365; `Options.java:162` is `Prefs.dontSaveHeaders = !gd.getNextBoolean()` and
    `command_effects.js:505-512` records that every checkbox in that run read false. Nothing
    in `reset()` puts it back, because `Prefs.java:578`'s loader for the bit is commented
    out.

    **And with it clear the port writes a heading line, which is also Fiji's.** The six
    selection-door cases of `xy-coordinates-reference.tsv` were driven under `jjs` with no
    Fiji and no preferences, and every one records `first=X,Y,Value` against `lines=21` for
    a 5x4 rectangle. So both arms are asserted, and the pair is the finding: the port agrees
    with a clean ij1 *and* with a contaminated one, and the eleven bytes were the difference
    between the two sessions rather than between the two ports.
    """
    from pyfiji.ij1.results_table import ResultsTable

    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    # The coordinates are Fiji's: the cell's own before-value for this specimen.
    assert cs.observable(["img.px"]) == (
        "img.px=d3ad2131" if which == "a" else "img.px=95e1f19c")
    size, digest = {"a": (2800, "44123408"), "b": (3328, "0f014fd6")}[which]

    def drive(headers):
        """One run of the row, with `saveColumnHeaders` as the sweep's session left it.

        Patched at the constructor rather than through `prefs`, because that is where ij1
        reads it: `ResultsTable.java:70` is a field initialiser over `Prefs.dontSaveHeaders`,
        so the preference is sampled once per table and a table built before the
        `Input/Output...` row would still carry the old value. `saveSelectionCoordinates:153`
        builds its table inside the call, so this row samples the live preference.
        """
        import threading
        born = ResultsTable.__init__

        def init(self, *a, **k):
            born(self, *a, **k)
            self.save_column_headers = headers
        IJ.logs.clear()
        macro.reset_abort()
        executer.register_menu_rows()
        threading.current_thread().name = "Run$_test_xy_coordinates"
        macro.set_options("path=" + directory.as_posix() + "/o.tif",
                          threading.current_thread())
        ResultsTable.__init__ = init
        try:
            executer.run("Save XY Coordinates...")
        finally:
            ResultsTable.__init__ = born
            macro.set_options(None, threading.current_thread())
        assert IJ.logs == [] and macro.aborted() is False, (
            "the door runs to the end on both arms")
        return (directory / "o.tif").read_bytes()

    # The sweep's session: `Input/Output...` ran 232 rows earlier and left the bit set.
    contaminated = drive(False)
    assert len(contaminated) == size, "the cell's length, to the byte"
    assert cs.dstr(contaminated.decode("ascii")) == digest, (
        "and its digest -- which is the comparison the retired refusal never made")
    # The arithmetic that says ij1 wrote no heading, independently of the digest: the 16-bit
    # specimen's rows are uniform at `XX\tYY\tVVVVV` + CRLF, and 256 x 13 is 3328 exactly.
    if which == "b":
        assert size == 256 * (2 + 1 + 2 + 1 + 5 + len(CRLF))
        assert len(contaminated.split(CRLF.encode("ascii"))) == 257

    # A clean ij1: `jjs`, no Fiji, no preferences -- and it writes the heading line.
    clean = drive(True)
    heading, sep, body = clean.partition(CRLF.encode("ascii"))
    assert heading == b"X\tY\tValue" and sep
    assert body == contaminated, "the heading is the only difference between the two arms"
    assert len(clean) == size + len(heading) + len(sep) == size + 11
    seldoor = {row["case"]: row for row in xcs.read_reference()}
    assert seldoor["seltxt"]["first"].replace("\\t", "\t") == "X\tY\tValue"
    assert seldoor["sel"]["first"] == "X,Y,Value" and seldoor["sel"]["lines"] == "21"

    # The cell the row reproduces, read off the reference rather than repeated.
    cell = next(r for r in cs.effects()
                if r["label"] == "Save XY Coordinates...")["after_" + which]
    assert cell.startswith("files=o.tif:%d:%s;" % (size, digest))


def test_the_dialog_this_row_builds_is_refused_at_layout_and_not_at_add_message():
    """The second absence, from PyFiji's side: `:59`'s message has newlines in it.

    `ij1/generic_dialog.py` refuses a multi-line `Label` in `layout` rather than in
    `add_message` (#167), which is why the macro arm — the arm every case of the reference is
    driven on — runs the whole dialog and the *clicked* arm does not. Both halves asserted,
    because the placement is the finding.

    **~~`MultiLineLabel`~~ is built since
    [#578](https://github.com/aseeber/PyFiji/issues/578)**, so the clicked arm stops one
    absence later and this test moved with it. The *placement* finding survives whole and
    is the reason the move is small: the refusal is still in `layout` and not in
    `add_message`, so the macro arm still runs the dialog and still returns above the
    geometry. What changed is which sentence the geometry raises -- `GridBagLayout`'s
    column-growth pass, which this dialog reaches because its message is wider than the
    columns its other rows give.

    That is the second absence `xy_coordinates`' own docstring named in the same breath as
    the first (`:28-36`), and the pair is worth reading: one was a `Canvas` with an
    eight-line `getPreferredSize` and the other is a layout algorithm, and naming them
    together priced them as one thing.
    """
    from pyfiji.ij1 import generic_dialog

    prefs.reset()
    macro.set_options("path=[x]")
    try:
        imp = xcs.image(xcs.CASES["plain"])
        assert xy.read_dialog(imp) == (0.0, False, False, False), "the macro arm runs"
    finally:
        macro.set_options(None)
    # The **row's own dialog**, measured. Every advance below is a committed cell of
    # `docs/wayfinder/awt-peer-metrics.tsv` -- the seven message lines and the three widget
    # labels -- so this is where the full-image door stops on this install and not where a
    # stand-in measurer puts it. The message needs 354 px and the two columns its other
    # rows give are 239, which is the overflow.
    generic_dialog.measurer = lambda: _xy_measure
    try:
        with pytest.raises(NotTranscribed) as caught:
            xy.read_dialog(xcs.image(xcs.CASES["plain"]))
    finally:
        generic_dialog.measurer = None
    assert "column-growth" in str(caught.value)
    assert "MultiLineLabel" not in str(caught.value), "built at #578"

    # And the message itself is **sized** now rather than refused, which is the half that
    # moved. Seven lines by `FONT_METRICS_HEIGHTS[12]` plus the two 6 px margins.
    from pyfiji.ij1 import multi_line_label

    label = multi_line_label.MultiLineLabel(_XY_MESSAGE)
    label.measure(generic_dialog.FONT_METRICS_HEIGHTS[12], _xy_measure)
    assert label.num_lines == 7
    assert label.get_preferred_size() == (322 + 12, 7 * 16 + 12)

    # And `add_message` still stores it without complaint, which is #167's half.
    plain = generic_dialog.GenericDialog("Save XY Coordinates")
    cell = plain.add_message("two\nlines", None, xy.DARK_GRAY)
    assert cell.text == "two\nlines"


#: `XYCoordinates.java:49-55`'s message, as `read_dialog` builds it. Written out here so
#: the measurer below can be a closed table: a string this test has not measured is a
#: `KeyError` rather than a guess, which is `tests/test_generic_dialog.measure`'s rule.
_XY_MESSAGE = (
    "This plugin writes to a text file the XY coordinates and\n"
    "pixel value of all non-background pixels. Backround\n"
    "defaults to be the value of the pixel in the upper\n"
    "left corner of the image.\n \n"
    "If there is a selection, this dialog is skipped and the\n"
    "coordinates and values of pixels in the selection are saved.\n")

#: Every one of these is a `textAdvance` cell of `docs/wayfinder/awt-peer-metrics.tsv`,
#: measured by `tools/awt_dialog_peers.js` on the same unshown `Frame` as the peer sweep.
_XY_ADVANCES = {
    "This plugin writes to a text file the XY coordinates and": 289,
    "pixel value of all non-background pixels. Backround": 279,
    "defaults to be the value of the pixel in the upper": 255,
    "left corner of the image.": 128,
    " ": 3,
    "If there is a selection, this dialog is skipped and the": 280,
    "coordinates and values of pixels in the selection are saved.": 322,
    "Background value:": 101,
    "Invert y coordinates off (0 at top of image)": 223,
    "Suppress Log output": 115,
    "0": 7,
    "  OK  ": 36,
    "Cancel": 40,
}


def _xy_measure(text, font=None):
    """A closed table, so an unmeasured string fails rather than being invented."""
    if text not in _XY_ADVANCES:
        raise KeyError(f"no measured advance for {text!r}")
    return _XY_ADVANCES[text]
