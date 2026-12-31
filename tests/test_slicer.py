"""`Image ▸ Stacks ▸ Reslice [/]...`: a resampled stack, and three statements ij1 got wrong (#386).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 1,229 cells over 92 drives, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per drive, so a
  failure names the click rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand: that a
  Top reslice at half spacing duplicates rows where a Left one at the same spacing
  interpolates, that a time-lapse hyperstack comes out as one picture repeated, and that the
  megabyte estimate multiplies a selection's height by the image's height.
- **Against ij1's source** — the three statements those findings are: `:481`'s operator
  precedence, `:250`'s loop-invariant subscript and `:741`'s dead store, read out of the
  pinned 1.54p tree rather than quoted from memory.
- **Against the menu** — the row is registered, at the props entry the survey names, and the
  class it registers is this module's.

`tools/slicer_survey.py` is imported rather than re-implemented, so the suite and the
`--compare` arm cannot drift.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import slicer_survey as ss

from pyfiji.ij1 import (
    executer,
    generic_dialog,
    image_plus,
    image_processor,
    macro,
    prefs,
    slicer as sl,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager

LABEL = "Reslice [/]..."
REFERENCE = ss.read_reference()
ENV = ss.read_env()
ROOT = pathlib.Path(__file__).resolve().parent.parent
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "Slicer.java"
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The reference's rows, gathered into the drives that produced them. Testing per drive rather
#: than per row keeps 1,229 assertions to 92 clicks.
DRIVES: dict[tuple, list] = {}
for _row in REFERENCE:
    DRIVES.setdefault(ss.case_key(_row), []).append(_row)
DRIVE_KEYS = list(DRIVES)


def java_lines():
    with open(JAVA, encoding="utf-8", newline="") as _fh:
        return _fh.read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    `slicer.reset()` is here because `showDialog:281-285` reads the four statics back on any
    click that is not a macro, and `test_a_click_writes_the_statics_a_macro_leaves_alone`
    takes that arm. `prefs` is reset and never loaded, because bit 29 of `prefs.options` is
    this row's own and #89's rule says the file must not decide it.
    """
    saved = (image_plus.show_listener, generic_dialog.measurer,
             generic_dialog.show_listener)
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    sl.reset()
    yield
    (image_plus.show_listener, generic_dialog.measurer,
     generic_dialog.show_listener) = saved
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    sl.reset()


def cell(group, specimen, cal, roi, options, field):
    """One recorded value, by the five columns that name it."""
    for row in REFERENCE:
        if (row["group"] == group and row["specimen"] == specimen and row["cal"] == cal
                and row["roi"] == roi and row["options"] == options
                and row["field"] == field):
            return ss.unescape(row["value"])
    raise AssertionError(f"no reference cell {group}/{specimen}/{cal}/{roi}/{options}/{field}")


# ---------------------------------------------------------------- 1. the reference
def test_the_reference_is_the_run_its_env_table_describes():
    """No Fiji, no `ImageJ` instance, no preferences read — and none left behind.

    `prefs.loaded` is not hygiene on this row. `Prefs.avoidResliceInterpolation` is bit 29 of
    `prefs.options` and `Slicer.java:29` reads it into the field that decides whether a
    reslice interpolates at all, so a JVM that had loaded this machine's `IJ_Prefs.txt` would
    have measured the team's answer. The env table also records what an **unloaded** JVM
    answers, which is `false` where the shipped word is `true` — the divergence the survey's
    docstring accounts for and the reason the `statics` group plants the bit rather than
    reading it.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == "0"
    assert ENV["prefs.written"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["thread"] == "Run$_reslice"
    assert ENV["rows.threw"] == "0"
    assert ENV["avoidResliceInterpolation.unloaded"] == "false"
    assert int(ENV["rows"]) == len(REFERENCE) == 1256
    assert int(ENV["cases.driven"]) == int(ENV["cases"]) == 47


@pytest.mark.parametrize("name", ss.SPECIMEN_ORDER)
def test_the_specimen_rule_still_makes_what_the_reference_measured(name):
    """The join. Both sides build from `value_at`, and `in_md5` is what says they agree."""
    want = {r["in_md5"] for r in REFERENCE if r["specimen"] == name} - {"-"}
    assert want == {ss.digest(ss.build(name))}


@pytest.mark.parametrize("key", DRIVE_KEYS, ids=[
    "/".join(k).replace(" ", "_") for k in DRIVE_KEYS])
def test_every_recorded_cell_of_one_drive_agrees(key):
    """One click, every field ij1 recorded of it."""
    for row in DRIVES[key]:
        answers = ss.case_answers(row)
        assert answers["outcome"] == row["outcome"], row
        got = answers.get(row["field"], ss.MISSING)
        assert ss.agrees(ss.unescape(row["value"]), got), (row["field"], row["value"], got)


def test_the_compare_arm_counts_what_the_suite_counts():
    """`--compare` run as a test, with the totals pinned **in both directions**.

    A pin that only rises is not a pin: the gated count is asserted to be **zero** as well as
    the agreement count to be everything, because this is the first survey in this family
    whose row has no reachable absence at all and a gate appearing here would be a silent
    change of subject.
    """
    ss._CASES.clear()
    assert ss.compare() == 0
    groups: dict[str, int] = {}
    for row in REFERENCE:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"reslice": 663, "size": 18, "source": 564, "statics": 11}
    assert len(ss._CASES) == 47


# ---------------------------------------------------------------- 2. by hand
def test_a_top_reslice_at_half_spacing_duplicates_where_a_left_one_interpolates():
    """**The row's finding, as two cells of one specimen at one spacing.**

    `output=0.5` from the *Top* answers `out.p1eq2 = true` — output slices 1 and 2 hold the
    same pixels, because `getOrthoLine` truncated `y1 = 0.0` and `y1 = 0.5` to the same row.
    The same spacing from the *Left* answers `false`, because `(int)x1==x1` fails at `x = 0.5`
    and `getLine` interpolates between two columns instead.

    Neither is a rounding difference: one picture has each source row twice and the other has
    a new value in every column. And the plain click at spacing 1 answers `false` from both
    starts, which is what says the pair is about the spacing and not about the axis.
    """
    assert cell("reslice", "z8", "raw", "none", "output=0.5", "out.p1eq2") == "true"
    assert cell("reslice", "z8", "raw", "none", "output=0.5 start=Left",
                "out.p1eq2") == "false"
    assert cell("reslice", "z8", "raw", "none", "(none)", "out.p1eq2") == "false"
    assert cell("reslice", "z8", "raw", "none", "start=Left", "out.p1eq2") == "false"
    # And the shapes, so that the pair cannot be read as two different amounts of work: five
    # rows at half spacing is ten output slices and six columns is twelve.
    assert cell("reslice", "z8", "raw", "none", "output=0.5", "out.n") == "10"
    assert cell("reslice", "z8", "raw", "none", "output=0.5 start=Left", "out.n") == "12"


def test_the_ortho_statement_is_java_operator_precedence_and_not_a_typo():
    """`Slicer.java:481`, read out of the pinned tree, and its truth table.

    The source line has no parentheses at all, so `&&` binds first. `_is_ortho` is that
    reading; the table below is the four inputs that separate it from the one a reader
    supplies, `((int)x1==x1 && (int)y1==y1) && (x1==x2 || y1==y2)`.
    """
    assert java_line(481) == "boolean ortho = (int)x1==x1&&(int)y1==y1&&x1==x2||y1==y2;"
    # A fractional horizontal cut — the Top arm at half spacing. ij1 says ortho; the
    # parenthesised reading says it is not, because `(int)y1 != y1`.
    assert sl._is_ortho(0.0, 0.5, 6.0, 0.5) is True
    # A fractional vertical cut — the Left arm at half spacing. Both readings say no.
    assert sl._is_ortho(0.5, 0.0, 0.5, 5.0) is False
    # Integer vertical: both say yes.
    assert sl._is_ortho(1.0, 0.0, 1.0, 5.0) is True
    # An oblique line: neither.
    assert sl._is_ortho(0.0, 0.0, 5.0, 3.0) is False


def test_the_time_lapse_arm_copies_one_slice_into_every_frame():
    """`Slicer.java:250` subscripts with `z`, which the loop above it pinned at 1.

    The sibling method has the same statement with its own loop variable (`:208`), so the two
    are one line apart in intent and four in effect: a time-lapse hyperstack's reslice is its
    **first** output slice repeated once per frame.

    Asserted three ways, because one of them alone would be a guess. The source line is what
    ij1 ships; `z = 1;` above it is what makes the subscript constant; and the reference's
    `tlap` digest is what a run of it produces — two distinct pictures over eight planes,
    where the four the reslice computed exist and are thrown away.
    """
    assert java_line(250) == "stack2.setPixels(tmp2Stack.getPixels(z), n2);"
    assert java_line(230) == "int z = 1;"
    assert java_line(247) == "for (int t=1; t<=frames2; t++) {"
    # The sibling, three lines up in the file above it, with `z` as its loop variable.
    assert java_line(205) == "for (int z=1; z<=slices2; z++) {"
    assert java_line(208) == "stack2.setPixels(tmp2Stack.getPixels(z), n2);"

    ss._reset()
    imp = ss.image("tlap", "raw", "none")
    macro.set_options("", threading.current_thread())
    WindowManager.set_current_image(imp)
    sl.Slicer().run("")
    out = WindowManager.current_image
    assert out.stack_size() == 8
    planes = [out.plane(*out.position_from_index(n)) for n in range(1, 9)]
    # Two channels, four frames, and each channel's four frames are one picture.
    assert all(np.array_equal(planes[0], planes[i]) for i in (2, 4, 6))
    assert all(np.array_equal(planes[1], planes[i]) for i in (3, 5, 7))
    assert not np.array_equal(planes[0], planes[1])
    assert len({p.tobytes() for p in planes}) == 2


def test_the_megabyte_estimate_multiplies_a_selections_height_by_the_images():
    """`Slicer.java:741` assigns `width` twice and `height` never.

    So the *Output size:* message a click builds at `showDialog:304` is the selection's
    **height** times the image's height times the stack depth — which for a 700x500 selection
    of a 1024x768x16 stack is 6MB where the honest product is 5. The `size` group is the only
    place either number is readable, because ij1 rounds to megabytes and every pixel specimen
    in this table answers 0.
    """
    assert java_line(738) == "width = r.width;"
    assert java_line(739) == "width = r.height;"
    assert "height" not in java_line(739).split("=")[0]
    honest = round(700 * 500 * 16 / 1048576)
    shipped = round(500 * 768 * 16 / 1048576)
    assert (honest, shipped) == (5, 6)
    assert cell("size", "big8", "raw", "rect", "1.0/1.0/0", "size") == str(shipped)
    # With no selection the arithmetic is the image's own and the dead store cannot show.
    assert cell("size", "big8", "raw", "none", "1.0/1.0/0", "size") == str(
        round(1024 * 768 * 16 / 1048576))


def test_the_preference_this_row_reads_has_no_other_reader_in_the_whole_tree():
    """`Prefs.avoidResliceInterpolation` is bit 29, and its whole user interface is this dialog.

    Two sites outside `Prefs.java` in the pinned 1.54p tree and both are this class: `:29`
    reads it into the field initialiser and `:328` writes it back from the *Avoid
    interpolation* checkbox. Re-derived by walking the tree rather than trusted, because a
    count in prose about ij1 has no oracle unless the count is a grep.
    """
    sites = []
    for path in sorted(IJ1.rglob("*.java")):
        with open(path, encoding="utf-8", errors="replace", newline="") as _fh:
            text = _fh.read()
        if "avoidResliceInterpolation" in text and path.name != "Prefs.java":
            sites.append(path.name)
    assert sites == ["Slicer.java"]
    assert java_line(29) == "private boolean nointerpolate = Prefs.avoidResliceInterpolation;"
    assert java_line(328) == "Prefs.avoidResliceInterpolation = nointerpolate;"
    assert prefs.AVOID_RESLICE_INTERPOLATION_BIT.position == 29
    assert prefs.AVOID_RESLICE_INTERPOLATION_BIT.mask & prefs.OPTIONS_DEFAULT


def test_a_macro_writes_none_of_the_four_statics():
    """`showDialog:327-333` is inside `if (!macroRunning)`.

    The reference's `source` group says it over forty-seven clicks: `start=Left` leaves
    `startAtS` at *Top* and `flip` leaves `flipS` false, so a session of scripted reslices
    leaves the dialog's whole memory where class loading did.
    """
    assert cell("source", "z8", "raw", "none", "start=Left", "startAtS.after") == "Top"
    assert cell("source", "z8", "raw", "none", "flip", "flipS.after") == "false"
    assert cell("source", "z8", "raw", "none", "rotate", "rotateS.after") == "false"
    assert cell("source", "z8", "raw", "none", "avoid", "avoid.after") == "false"
    assert java_line(327) == "if (!macroRunning) {"
    assert java_line(328) == "Prefs.avoidResliceInterpolation = nointerpolate;"
    assert java_line(333) == "}"


@pytest.mark.parametrize("width_of", [
    lambda text, font=None: 0,
    lambda text, font=None: 7 * len(text),
    lambda text, font=None: 12 * len(text),
], ids=["zero", "crude", "wide"])
def test_the_click_arm_of_the_dialog_stops_in_generic_dialogs_layout(width_of):
    """**The `!macroRunning` half of `showDialog` cannot be laid out by this port**, and the
    absence is `generic_dialog`'s rather than this module's.

    `:297-303` adds a two-column message at a left inset of 32 above two one-column widgets,
    which is exactly the shape `GenericDialog`'s `layout` refuses: *"GridBagLayout's
    column-growth pass is not transcribed because no measured ij1 dialog reaches it"*. It is
    reached here, and it is reached **before** `:314`'s `showDialog()` — so a person clicking
    *Reslice* in PyFiji is answered by that sentence and never gets as far as `drawLine`'s.

    Asserted over three measurers, including one that returns zero for every string, because
    a claim that depended on the font metrics would be a claim about this machine. The three
    disagree about *how many* pixels are short and agree that some are.
    """
    ss._reset()
    imp = ss.image("z8", "raw", "none")
    instance = sl.Slicer()
    instance.imp = imp
    seen = []
    generic_dialog.measurer = lambda: width_of
    generic_dialog.show_listener = lambda gd: (
        seen.append(gd.client_size), setattr(gd, "was_canceled", True))
    assert macro.get_options() is None                     # the click arm
    assert instance.show_dialog(imp) is False
    assert len(seen) == 1 and seen[0][0] > 0 and seen[0][1] > 0


def test_the_statics_write_the_click_arm_would_reach_is_transcribed_and_correct():
    """`:328-332`, driven directly — the five assignments the layout above stops short of.

    Not a reference row and it cannot be one: ij1 takes this arm only for a dialog a human
    pressed OK on. So it is asserted against ij1's source and against its own effect, which
    for the preference means the packed word `prefs.bit` reads back.
    """
    ss._reset()
    assert prefs.bit(prefs.AVOID_RESLICE_INTERPOLATION_BIT) is False
    sl._write_avoid_reslice_interpolation(True)
    assert prefs.bit(prefs.AVOID_RESLICE_INTERPOLATION_BIT) is True
    assert sl.Slicer().nointerpolate is True
    sl._write_avoid_reslice_interpolation(False)
    assert prefs.bit(prefs.AVOID_RESLICE_INTERPOLATION_BIT) is False
    assert sl.Slicer().nointerpolate is False
    assert [java_line(n) for n in range(329, 333)] == [
        "startAtS = startAt;", "rotateS = rotate;", "flipS = flip;",
        "sliceCountS = sliceCount;"]


def test_the_two_guards_answer_in_ij1s_own_words():
    """`run:62-70` — a size and a shape, and the first one lets a bare single image through."""
    ss._reset()
    one = ss.image("one", "raw", "hline")
    WindowManager.set_current_image(one)
    macro.set_options("", threading.current_thread())
    assert sl.Slicer().run("") is None
    assert IJ.get_error_message() == "Stack required"
    assert cell("reslice", "one", "raw", "hline", "(none)", "out") == "null"

    ss._reset()
    oval = ss.image("z8", "raw", "oval")
    WindowManager.set_current_image(oval)
    macro.set_options("", threading.current_thread())
    assert sl.Slicer().run("") is None
    assert IJ.get_error_message() == "Line or rectangular selection required"

    # And the same single image with no selection at all reslices, into a one-row stack.
    assert cell("reslice", "one", "raw", "none", "(none)", "out.h") == "1"
    assert cell("reslice", "one", "raw", "none", "(none)", "out.n") == "4"


def test_the_one_raise_is_where_ij1_asks_the_canvas_for_a_graphics_context():
    """`drawLine:664-672`, and ij1's own null guard stands in front of it.

    `run:438-439` calls it only under `!IJ.isMacro()`, and `:666-667` returns when the source
    has no canvas — which is every image in this table and every image a scripted caller
    builds. So the raise needs a window in front of it, which is the one input that reaches it.
    """
    ss._reset()
    imp = ss.image("z8", "raw", "none")
    instance = sl.Slicer()
    assert imp.get_canvas() is None
    assert instance.draw_line(0.0, 0.0, 6.0, 0.0, imp) is None

    class _Canvas:
        pass

    class _Window:
        def get_canvas(self):
            return _Canvas()

    imp.win = _Window()
    # B36-3 transcribed `Slicer.draw_line` (PREVIEW_ABSENT retired).
    assert not hasattr(sl, "PREVIEW_ABSENT")
    assert instance.draw_line(0.0, 0.0, 6.0, 0.0, imp) is None


def test_the_two_new_gathers_are_four_overrides_and_not_one():
    """`get_interpolated_pixel` and `get_interpolated_value` differ on three things.

    The colour arm is the sharpest: `ColorProcessor.getInterpolatedPixel` is **nearest
    neighbour** (`ColorProcessor.java:360-366`) and `getInterpolatedRGBPixel` beside it is
    bilinear, so `Slicer.getLine:625-628` asking for the second by name is a decision and not
    a spelling. Asserted on a two-by-two whose bilinear answer cannot be any of its corners.
    """
    plane = image_processor.Plane(
        np.array([[0x00FF0000, 0x0000FF00], [0x000000FF, 0x00FFFFFF]], dtype=np.uint32),
        image_plus.COLOR_RGB)
    nearest = image_processor.get_interpolated_pixel(plane, np.array([0.6]), np.array([0.6]))
    # `(int)(0.6+0.5)` is 1, so the nearest arm reads (1,1) — white — as a brightness.
    assert nearest[0] == pytest.approx(255.0)
    bilinear = image_processor.get_interpolated_rgb_pixel(
        plane, np.array([0.5]), np.array([0.5]))
    assert int(bilinear[0]) & 0xFF000000 == 0xFF000000            # alpha forced, :969
    assert int(bilinear[0]) & 0xFFFFFF not in (0xFF0000, 0x00FF00, 0x0000FF, 0xFFFFFF)

    grey = image_processor.Plane(np.array([[0.0, 4.0], [8.0, 12.0]], dtype=np.float32),
                                 image_plus.GRAY32)
    # Inside: the plain bilinear.
    assert image_processor.get_interpolated_value(
        grey, np.array([0.5]), np.array([0.5]))[0] == pytest.approx(6.0)
    # Outside by more than a pixel: **0.0**, not a clamp (`ImageProcessor.java:2010-2011`).
    assert image_processor.get_interpolated_value(
        grey, np.array([-1.5]), np.array([0.0]))[0] == 0.0
    # Within the one-pixel edge band: `getEdgeValue` clamps the index, so `x=-0.5` reads
    # column 0 twice and the fraction is floored to zero (`:2018-2019`).
    assert image_processor.get_interpolated_value(
        grey, np.array([-0.5]), np.array([0.0]))[0] == pytest.approx(0.0)
    assert image_processor.get_interpolated_value(
        grey, np.array([-0.5]), np.array([1.0]))[0] == pytest.approx(8.0)


# ---------------------------------------------------------------- 3. the mutants
#
# Five decisions, each deleted and the group that owns it re-diffed. **The counts are read off
# the run**, which is #338's lesson: a figure taken from a scratch probe rather than from the
# shipped derivation is wrong by the time the tool runs.
def _mutant_cells(target, name, value, group: str) -> int:
    """How many cells of one group move when one decision is deleted.

    **The patch is put back before the count is returned**, and that is not tidiness: with
    `monkeypatch.setattr`, whose undo runs at *teardown*, the second mutant would measure
    itself on top of the first.
    """
    original = getattr(target, name)
    setattr(target, name, value)
    ss._CASES.clear()
    moved = 0
    try:
        for row in REFERENCE:
            if row["group"] != group:
                continue
            answers = ss.case_answers(row)
            got = answers.get(row["field"], ss.MISSING)
            if not ss.agrees(ss.unescape(row["value"]), got):
                moved += 1
    finally:
        setattr(target, name, original)
        ss._CASES.clear()
    return moved


def _ortho_as_a_reader_parenthesises_it(x1, y1, x2, y2):
    """`((int)x1==x1 && (int)y1==y1) && (x1==x2 || y1==y2)` — the layout's reading."""
    return (int(x1) == x1 and int(y1) == y1) and (x1 == x2 or y1 == y2)


def _setf_without_the_half(plane, values):
    """`setf` with `(byte)(value+0.5f)` written `(byte)value` — truncation for rounding."""
    from pyfiji.ij1.float_processor import java_float, java_int

    if plane.image_type == image_plus.GRAY32:
        return java_float(values)
    if plane.image_type == image_plus.GRAY16:
        return (java_int(java_float(values)) & 0xFFFF).astype(np.uint16)
    if plane.image_type == image_plus.COLOR_RGB:
        return (java_int(values) & 0xFFFFFFFF).astype(np.uint32)
    return (java_int(java_float(values)) & 0xFF).astype(np.uint8)


def _ortho_line_including_the_first_column(self, ip, x1, y1, x2, y2, data):
    """`getOrthoLine` with `x1>0` written `x1>=0` — the bound a reader expects."""
    from pyfiji.ij1.float_processor import java_int_div

    w, h = ip.width, ip.height
    check_bounds = (x1 < 0 or x1 > w or y1 < 0 or y1 > h
                    or x2 < 0 or x2 > w or y2 < 0 or y2 > h)
    dx, dy = x2 - x1, y2 - y1
    n = max(abs(dx), abs(dy))
    if data is None:
        data = np.zeros(n, dtype=np.float32)
    xinc, yinc = int(java_int_div(dx, n)), int(java_int_div(dy, n))
    xs = x1 + xinc * np.arange(n)
    ys = y1 + yinc * np.arange(n)
    if self.rgb:
        data[:n] = (sl._get_pixel(ip, xs, ys) & 0xFFFFFF).astype(np.uint32).view(np.float32)
    elif check_bounds:
        inside = (xs >= 0) & (xs < ip.width) & (ys >= 0) & (ys < ip.height)
        safe_x, safe_y = np.clip(xs, 0, ip.width - 1), np.clip(ys, 0, ip.height - 1)
        data[:n] = np.where(inside, sl._getf(ip, safe_x, safe_y), 0.0).astype(np.float32)
    else:
        data[:n] = sl._getf(ip, xs, ys)
    return data


def _line_with_a_truncated_sample_count(self, ip, x1, y1, x2, y2, data):
    """`getLine:616` with `(int)Math.round(...)` written `(int)...` — the cast a reader writes.

    The hypotenuse of a 5 by 3 line is 5.83, so ij1 asks for **six** samples and truncation
    asks for five: one column narrower, every value at a different fraction along the line.
    """
    import math as _math

    dx, dy = x2 - x1, y2 - y1
    n = int(_math.sqrt(dx * dx + dy * dy))
    if data is None:
        data = np.zeros(n, dtype=np.float32)
    xinc, yinc = dx / n, dy / n
    rx, ry = x1, y1
    xs = np.empty(n, dtype=np.float64)
    ys = np.empty(n, dtype=np.float64)
    for i in range(n):
        xs[i], ys[i] = rx, ry
        rx += xinc
        ry += yinc
    data[:n] = self._sample(ip, xs, ys)
    return data


def _output_stack_size_repaired(self, in_spacing, out_spacing, count):
    """`getOutputStackSize` with `:741`'s dead store written as a reader would fix it."""
    from pyfiji.ij1 import roi as roi_module

    roi = self.imp.roi
    width, height = self.imp.width, self.imp.height
    if roi is not None:
        r = roi.bounds_rect()
        width, height = r[2], r[3]
    roi_type = roi.type if roi is not None else 0
    stack_size = self.imp.stack_size()
    if roi_type == roi_module.RECTANGLE:
        size = width * height * stack_size
        if out_spacing > 0 and not self.nointerpolate:
            size *= in_spacing / out_spacing
    else:
        size = self.g_length * count * stack_size
    bits = self.imp.bit_depth()
    if bits == 16:
        size *= 2
    elif bits in (24, 32):
        size *= 4
    return int(sl._java_round(size / 1048576.0))


#: Read off the run. Each entry is `(target, attribute, replacement, group, cells)`.
#:
#: **`_line_int` is not in this table and the reason is a claim about the specimens**, not
#: about the decision: ij1's `Line.x1` is `(int)x1d` and `Roi.setIntBounds` beside it is
#: `floor(v+0.5)`, two different roundings of the same four numbers — and every line in
#: `makeRoi` has integer endpoints, on which the two agree. A mutant of it would read 0 cells,
#: and a zero that means *"no specimen asks"* is worth saying in a sentence rather than
#: pinning as a number. The input that would separate them is a sub-pixel line selection,
#: which `Line(double,double,double,double)` can build and no macro can record.
MUTANTS_WORTH = (
    # Six cells is three clicks, and only three of the forty-seven can tell the two readings
    # apart: the two `output=0.5` Top cuts and nothing else. Every click whose spacing is an
    # integer agrees under both parenthesisations, which is why the finding needed a
    # fractional spacing in the table before it could be measured at all.
    (sl, "_is_ortho", _ortho_as_a_reader_parenthesises_it, "reslice", 6),
    (sl, "_setf", _setf_without_the_half, "reslice", 7),
    # **One cell, and it is the whole reason the `vlong` case exists.** Every other selection
    # in the table keeps `checkBounds` false, or turns it on only by pushing the *fixed*
    # coordinate out of range — which zeroes the row under either bound. A line running off
    # the bottom of the image is the one shape that scans from zero with the test armed.
    (sl.Slicer, "get_ortho_line", _ortho_line_including_the_first_column, "reslice", 1),
    (sl.Slicer, "get_line", _line_with_a_truncated_sample_count, "reslice", 14),
    (sl.Slicer, "get_output_stack_size", _output_stack_size_repaired, "size", 7),
)


@pytest.mark.parametrize("target,name,value,group,cells", MUTANTS_WORTH,
                         ids=[m[1] for m in MUTANTS_WORTH])
def test_the_mutants_each_move_the_cells_they_own(target, name, value, group, cells):
    """Deleting one decision moves this many recorded cells, and never zero."""
    assert _mutant_cells(target, name, value, group) == cells


# ---------------------------------------------------------------- 4. the menu
def test_the_row_is_registered_and_the_click_produces_a_stack():
    """The label ij1 draws, the class this module registers, and the door run through it."""
    assert sl.MENU_ROWS == {"Reslice [/]...": ""}
    assert sl.MENU_COMMAND is sl.Slicer
    assert not hasattr(sl, "MENU_GAPS"), "the row runs; it waits on no mechanism"
    assert not hasattr(sl, "BUILT_LABELS"), "one label, so no per-label table"
    assert executer.MECHANISM_GAPS.get(LABEL) is None

    ss._reset()
    imp = ss.image("z8", "raw", "none")
    WindowManager.set_current_image(imp)
    macro.set_options("", threading.current_thread())
    executer.Executer(LABEL).run()
    out = WindowManager.current_image
    assert out is not imp
    assert out.title == "Reslice of z8"
    assert (out.width, out.height, out.stack_size()) == (6, 7, 5)
    assert ss.digest(ss._volume(out)) == cell("reslice", "z8", "raw", "none", "(none)",
                                              "out.md5")


def test_the_props_entry_is_the_one_the_survey_names():
    """`IJ_Props.txt`'s `stacks10`, a bare class name — so the argument is the empty string."""
    props = (ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'stacks10="Reslice [/]...",ij.plugin.Slicer' in props


def test_the_output_calibration_swaps_the_axes_it_says_it_swaps():
    """`reslice:129-172` — three arms, and the third is the one a non-square pixel reaches.

    A Top reslice of an image calibrated `0.5 x 0.5 x 1.3` keeps the width, makes the height
    the depth over `inputZSpacing/pixelWidth`, and makes the depth the old height times the
    output spacing. An **oblique line** over `1.0 x 2.0 x 1.0` takes neither of the first two
    and falls all the way back to `1,1,1 pixel`, which is the arm that gives up.
    """
    assert cell("reslice", "z8", "depth", "none", "(none)", "out.cal.pw") == "0.5"
    assert cell("reslice", "z8", "depth", "none", "(none)", "out.cal.unit") == "micron"
    assert cell("reslice", "z8", "aniso", "obliq", "slice_count=4", "out.cal.pw") == "1.0"
    assert cell("reslice", "z8", "aniso", "obliq", "slice_count=4", "out.cal.unit") == "pixel"
    # And `rotate` swaps the first two afterwards (`:169-172`).
    assert (cell("reslice", "z8", "depth", "none", "rotate", "out.cal.pw")
            == cell("reslice", "z8", "depth", "none", "(none)", "out.cal.ph"))


def test_the_dialogs_two_back_compat_rewrites_mean_different_things():
    """`showDialog:276-278` renames one key twice, and `input=` decides which rename happens.

    `slice=4` alone becomes `output=4` — an output **spacing** of four pixels, so one output
    slice out of a six-wide line. `slice=4 input=1` becomes `slice_count=4`, four slices at
    the default spacing. Same key, same value, four times the stack.
    """
    assert cell("reslice", "z8", "raw", "obliq", "slice=4", "out.n") == "1"
    assert cell("reslice", "z8", "raw", "obliq", "slice=4 input=1", "out.n") == "4"
    assert java_line(276) == 'if (macroOptions.indexOf("input=")!=-1)'
    assert java_line(277) == 'macroOptions = macroOptions.replaceAll("slice=", "slice_count=");'
    assert java_line(278) == 'macroOptions = macroOptions.replaceAll("slice=", "output=");'


def test_the_geometry_the_sweep_already_measured_on_two_real_specimens():
    """`command-effects.tsv:185` — the committed invariant-tier cell, reproduced.

    That sweep clicked this row on a running Fiji long before this ticket, on a 64x64x17
    8-bit image and a 96x64x16 16-bit one, both with `roi=32,32,16,16`, and recorded
    `img.w=16; img.h=17; img.n=16` for the first and `16/16/16` for the second. The
    reference above is purpose-built and small; this is the one reading of this row taken by
    a different instrument, on different specimens, through a real menu — so agreeing with
    it is a join the `jjs` table cannot make on its own.

    Only the geometry: the sweep's `img.px` is its own digest and this suite has no
    implementation of it.
    """
    for width, height, depth, dtype, want in (
            (64, 64, 17, np.uint8, (16, 17, 16)),
            (96, 64, 16, np.uint16, (16, 16, 16))):
        ss._reset()
        rng = np.arange(depth * height * width, dtype=np.int64) % 251
        imp = ImagePlus.from_array("s.tif",
                                   rng.reshape(depth, height, width).astype(dtype))
        from pyfiji.ij1 import roi as roi_module
        imp.roi = roi_module.Roi(32, 32, 16, 16)
        WindowManager.set_current_image(imp)
        macro.set_options("", threading.current_thread())
        sl.Slicer().run("")
        out = WindowManager.current_image
        assert (out.width, out.height, out.stack_size()) == want
        assert out.title == "Reslice of s"


@pytest.mark.parametrize("full_frame_roi", [False, True])
def test_single_row_reslice_owns_its_pixels(full_frame_roi):
    pixels = np.arange(12, dtype=np.uint16).reshape(3, 1, 4)
    imp = ImagePlus("raw", pixels.copy())
    if full_frame_roi:
        imp.set_roi_rect(0, 0, imp.width, imp.height)

    resliced = sl.Slicer().reslice_rect_or_line(imp)
    out = resliced.planes.array
    assert out.flags.c_contiguous
    np.testing.assert_array_equal(out, pixels[:, 0, :].reshape(1, 1, 1, 3, 4))
    out.fill(99)
    np.testing.assert_array_equal(imp.planes.array.reshape(pixels.shape), pixels)
    assert not np.shares_memory(out, imp.planes.array)


def test_an_rgb_reslice_drops_the_alpha_byte_every_source_pixel_had():
    """`getLine:627` masks with `0xffffff` and `putRow:517` never puts it back.

    The profile is a `float[]` whatever the pixel type, so an RGB sample travels through
    `Float.intBitsToFloat(rgbPixel&0xffffff)` — and `ColorProcessor.putPixel` stores the int it
    is handed (`ColorProcessor.java:378-381`) rather than re-forcing the alpha. So a reslice of
    an opaque RGB stack is a transparent one.
    """
    ss._reset()
    imp = ss.image("rgb", "raw", "none")
    source = ss._volume(imp)
    assert np.all(source.astype(np.uint32) & 0xFF000000 == 0)      # the specimen has none
    WindowManager.set_current_image(imp)
    macro.set_options("", threading.current_thread())
    sl.Slicer().run("")
    out = WindowManager.current_image
    assert out.bit_depth() == 24
    assert np.all(ss._volume(out).astype(np.uint32) & 0xFF000000 == 0)
    assert ss.digest(ss._volume(out)) == cell("reslice", "rgb", "raw", "none", "(none)",
                                              "out.md5")
