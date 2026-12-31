"""`ij.plugin.filter.BackgroundSubtracter`, `class RollingBall`, and two statics of
`java.awt.Color` ([#411](https://github.com/aseeber/PyFiji/issues/411)).

THE EVIDENCE
============

`docs/wayfinder/background-subtracter-reference.tsv` is ij1 1.54p answering for itself under
`jjs` with no Fiji running — 3,105 cells over 603 cases, written by
`tools/background_subtracter_reference.js` and diffed cell for cell by
`tools/background_subtracter_survey.py --compare`. Everything below either reads that table,
reads ij1's own source, or drives the row.

Nothing here restates the survey's arithmetic: the comparison functions are imported from it,
which is `tests/test_rotator.py`'s rule and the reason a mutation has one place to be caught.

THE ONE DECISION THIS FILE IS ABOUT
====================================

**Which statements are load-bearing and which are speed.** This class is 829 lines of
decisions that all look alike — a `1.999f` where a `2f` would do, a `-3` that delays a square
root, a `/3` over three directions, three literal repeats in a nine-pass loop — and a digest
over one image cannot tell a decision from a habit. `MUTANTS_WORTH` deletes them one at a
time and counts, and the one zero in it is an answer rather than a gap.

WHAT IS NOT TESTED HERE
=======================

**The `Process all N images?` box.** A stack in front of this row reaches
`ij.setup_dialog`'s `NotTranscribed`, which belongs to `IJ` and is asserted there.

**The preview thread.** `showDialog:102` adds a preview checkbox and
`plugin_filter_runner` refuses the *tick*, not the widget; a fresh checkbox is always off
(`GenericDialog.java:597`), so no click reaches it.

**`java.awt.Color` against its own source.** There is none: the JRE this repository measures
with ships `jre` and no `src.zip`, so `java_color`'s two functions are graded by the `hsb`
group's 6,856-colour sweep, its six hue probes and the `brightness` group's round
trips, under ADR 0015.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import background_subtracter_survey as sv

from pyfiji.ij1 import (
    background_subtracter as bs,
    color_processor,
    executer,
    generic_dialog,
    java_color,
    macro,
    plugin_filter,
    prefs,
)
from pyfiji.ij1.image_processor import Plane

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
BS_JAVA = IJ1 / "plugin" / "filter" / "BackgroundSubtracter.java"
ROTATOR_JAVA = IJ1 / "plugin" / "filter" / "Rotator.java"
MACRO_JAVA = IJ1 / "Macro.java"
FLOAT_JAVA = IJ1 / "process" / "FloatProcessor.java"
SHORT_JAVA = IJ1 / "process" / "ShortProcessor.java"
COLOR_JAVA = IJ1 / "process" / "ColorProcessor.java"


def java(path: pathlib.Path, first: int, last: int) -> str:
    """Lines `first..last` of an ij1 source file, 1-based and inclusive."""
    with open(path, encoding="utf-8", newline="") as _fh:
        lines = _fh.read().split("\n")
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


# ---------------------------------------------------------------- the table itself
def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """#89's rule in #426's sharper form, plus one this class needs on top of it.

    `prefs.keysAfter == 0` is not decoration here. `showDialog:119` is
    `Prefs.set("bs.background", lightBackground)` on the `Macro.getOptions()==null` arm, so a
    single `row` case that slipped its options string would have written a key into the JVM
    — and the same arm is the one on which `GenericDialog` shows a window rather than
    disposing. One number witnesses both.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["prefs.loaded"] == "false"
    assert env["ij.instance"] == "false"
    assert env["thread"] == "Run$_bgsub"
    assert env["rows.threw"] == "0"
    assert env["rows.raised"] == "4"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """The shape of the table, so that a group silently emptying is a failure here."""
    assert len(reference) == int(env["rows"]) == 3105
    assert int(env["rows.ok"]) == 599
    groups: dict[str, int] = {}
    for row in reference:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"statics": 11, "ball": 108, "filter3": 36, "lineslide": 400,
                      "resample": 110, "rollball": 120, "paraboloid": 184,
                      "background": 711, "brightness": 40, "hsb": 72, "row": 1217,
                      "npasses": 96}


def test_every_case_key_is_unique_so_one_drive_grades_one_case(reference):
    """A case is a drive and `case_answers` memoises it, so two cases sharing a key would be
    **one** drive graded twice — a hole with no symptom.

    It has happened once already on this table: `LINE_COEFFS` held a literal `0.01` and a
    `0.5/50.0`, which `Double.toString` prints identically, and twenty cells of the
    `lineslide` group were answered by a drive belonging to another coefficient. They agreed,
    because the inputs were in fact the same; the next pair would not have.
    """
    seen: dict[tuple, set] = {}
    for row in reference:
        key = sv.case_key(row)
        fields = seen.setdefault(key, set())
        assert row["field"] not in fields, f"{key} spends {row['field']} twice"
        fields.add(row["field"])
    assert len(seen) == 603


def test_the_recipe_still_makes_the_pixels_the_oracle_measured(reference):
    """The join. A recipe edit grades PyFiji against the wrong image and looks like a defect
    in the transcription, so this fails before `compare` gets a chance to mislead."""
    for name in sv.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in reference if r["specimen"] == name} - {"-"}
        assert want == {sv.digest(sv.build(name))}, name


def test_every_cell_of_the_reference_agrees():
    """`--compare` as an assertion. Exits 0, and the split is what it printed."""
    sv._CASES.clear()
    assert sv.compare() == 0


def test_the_four_raised_cases_are_one_defect_of_ij1_and_it_is_named(reference):
    """`enlargeImage` reads `sPixels[-1]` whenever the shrunken image is one pixel across.

    `makeInterpolationArrays:704` clamps the small index at `smallLength-2`, which is `-1`
    for `smallLength == 1`, and there is no matching clamp below zero. So an image thinner
    than its shrink factor throws — reachable from the menu with a radius above 100 on an
    image under eight pixels wide, and reachable at the **default** radius on nothing.

    Asserted as a set rather than a count, because a fifth `RAISED` case would otherwise be
    invisible: three of these four are the same specimen at three different doors, and the
    fourth is a radius that came out of `rolling=abc` as a NaN.
    """
    raised = {(r["group"], r["specimen"], r["door"], r["state"])
              for r in reference if r["outcome"] == "RAISED"}
    assert raised == {
        ("resample", "flat8", "shrink+enlarge", "k8"),
        ("resample", "tiny8", "shrink+enlarge", "k8"),
        ("background", "flat8", "rollingBallBackground", "c0l0p0s1"),
        ("row", "flat8", "setup+showDialog+run", "rolling=abc"),
    }
    assert {r["value"] for r in reference if r["outcome"] == "RAISED"} == {
        "java.lang.ArrayIndexOutOfBoundsException"}


# ---------------------------------------------------------------- ij1's own source
def test_the_shrink_table_is_four_rungs_and_every_boundary_is_inclusive():
    """`:781-793`. The `<=` is what makes radius 10 and radius 10.0001 different images."""
    block = java(BS_JAVA, 781, 793)
    assert "if (radius<=10)" in block
    assert "} else if (radius<=30) {" in block
    assert "} else if (radius<=100) {" in block
    assert block.count("shrinkFactor = ") == 4
    assert block.count("arcTrimPer = ") == 4
    # And the boundaries are where the reference sweeps, on both sides of each.
    radii = sorted({float(r["radius"]) for r in sv.read_reference()
                    if r["group"] == "ball"})
    for boundary in (10.0, 30.0, 100.0):
        assert boundary in radii
        assert any(boundary < x < boundary + 0.001 for x in radii), boundary


def test_the_field_assigned_to_itself_is_ij1s_and_is_transcribed_as_a_comment():
    """`:809` is `this.shrinkFactor = shrinkFactor;` inside `buildRollingBall`, where
    `shrinkFactor` is not a parameter — so both sides of the assignment are the same field
    and the statement does nothing. Kept as a comment in `build_rolling_ball` rather than as
    code, the way `rotator.setup`'s unread `bitDepth` is kept as a field."""
    assert "this.shrinkFactor = shrinkFactor;" in java(BS_JAVA, 802, 812)
    assert "buildRollingBall(double ballradius, int arcTrimPer)" in java(BS_JAVA, 802, 802)
    with open(ROOT / "src" / "pyfiji" / "ij1" / "background_subtracter.py",
              encoding="utf-8", newline="") as _fh:
        source = _fh.read()
    assert "# `:809` — `this.shrinkFactor = shrinkFactor;`, the field assigned to itself." \
        in source


def test_tools_getminmax_is_assigned_and_never_read():
    """`:536` scans the whole image into a local nothing ever looks at.

    The one statement in this class with no effect at all — no field assigned, no argument
    passed — and the transcription is a sentence rather than a call. Asserted by counting the
    name in the **whole file**: one occurrence is a declaration with no reader.
    """
    with open(BS_JAVA, encoding="utf-8", newline="") as _fh:
        whole = _fh.read()
    assert "double[] minmax = Tools.getMinMax(pixels);" in java(BS_JAVA, 530, 540)
    assert whole.count("minmax") == 1


def test_the_two_setoptions_overloads_disagree_about_the_empty_string():
    """`Macro.java:97-103` against `:105-112`, and PyFiji held the first rule for both.

    The one-argument form removes the thread's entry for `""`; the two-argument form stores
    it, so `getOptions()` comes back `" "` and the dialog takes its macro branch. That is not
    the same program as a click, and the `row` group's `(empty)` case is where the
    difference shows.
    """
    one = java(MACRO_JAVA, 97, 103)
    two = java(MACRO_JAVA, 105, 112)
    assert 'options.equals("")' in one
    assert 'equals("")' not in two
    assert "Need a non-null thread instance" in two
    # And PyFiji's one function is both, keyed on whether a thread was named.
    import threading

    macro.set_options("", threading.current_thread())
    try:
        assert macro.get_options() == " "
    finally:
        macro.set_options(None, threading.current_thread())
    macro.set_options("")
    assert macro.get_options() is None
    with pytest.raises(RuntimeError):
        macro.set_options("x", None)


def test_snapshot_is_what_freezes_a_float_processors_display_range():
    """`FloatProcessor.snapshot:243-251` reads `getMin()`/`getMax()`, and `getMin:145-148`
    **caches** what it scans.

    So a 32-bit image's window is pinned to the pre-filter extremes by the act of taking a
    snapshot — and `rollingBallBackground` takes one only when it is going to subtract
    (`:207-208`). One boolean, two display ranges, and neither of them is in this class's own
    arithmetic. The 16-bit arm reaches the same state by a different getter,
    `ShortProcessor.toFloat:1231`'s `fp.setMinAndMax(getMin(), getMax())`.
    """
    assert "snapshotMin=(float)getMin();" in java(FLOAT_JAVA, 243, 251)
    assert "snapshotMax=(float)getMax();" in java(FLOAT_JAVA, 243, 251)
    assert "if (!minMaxSet) findMinAndMax();" in java(FLOAT_JAVA, 144, 148)
    assert "fp.setMinAndMax(getMin(), getMax());" in java(SHORT_JAVA, 1222, 1234)
    assert "if (!minMaxSet) findMinAndMax();" in java(SHORT_JAVA, 247, 251)
    # And the guard that decides which of the two ranges a 32-bit image ends with.
    assert "(ip instanceof FloatProcessor) && !calledAsPlugin && !createBackground" \
        in java(BS_JAVA, 207, 208)


def test_the_mean_literal_is_eight_threes_and_is_a_third():
    """`:746` is `(v1+v2+v3)*0.33333333f`, and **eight threes is a third**, bit for bit.

    The literal looks like a decision and is not one: the decimal sits well inside
    `0x3EAAAAAB`'s rounding interval, so `np.float32(0.33333333)` and
    `np.float32(1)/np.float32(3)` are the same number. `gaussian_blur.BLUR_MORE_SCALE` is the
    same shape of literal in another ij1 class with the same finding — eight ones is a ninth
    — which is two independent truncations landing on the reciprocal for one reason: eight
    significant digits is more than a float32's 7.2.

    The decision **beside** it is real, and `MUTANTS_WORTH` counts it: the sum associates
    left to right, and the other association is a different number.
    """
    assert "(v1+v2+v3)*0.33333333f" in java(BS_JAVA, 744, 748)
    assert bs.MEAN_THIRD == np.float32(1) / np.float32(3)
    assert (int(bs.MEAN_THIRD.view(np.int32))
            == int((np.float32(1) / np.float32(3)).view(np.int32)))
    # Seven digits would not have landed there, which is what makes the agreement a fact
    # about how many digits were typed rather than about decimal thirds.
    assert np.float32(0.3333333) != np.float32(1) / np.float32(3)


def test_the_presmoothing_is_a_maximum_on_one_arm_and_a_mean_on_the_other():
    """`:287-292` against `:534-535`, and the shift only exists on the first.

    The paraboloid arm runs a 3x3 **maximum** to remove dust, measures the average rise it
    caused and subtracts it back at the end; the ball arm runs the mean alone and subtracts
    nothing. So *Disable smoothing* costs two different things on the two algorithms, and
    `filter3x3`'s return value exists for exactly one of them.
    """
    paraboloid = java(BS_JAVA, 286, 292)
    ball = java(BS_JAVA, 525, 551)
    assert "filter3x3(fp, MAXIMUM)" in paraboloid
    assert "filter3x3(fp, MEAN)" in paraboloid
    assert "MAXIMUM" not in ball
    assert "filter3x3(fp, MEAN)" in ball
    assert "pixels[i] -= shiftBy;" in java(BS_JAVA, 312, 314)
    assert "shiftBy" not in ball


def test_the_macro_rewrite_is_unconditional_where_rotators_is_guarded():
    """`:87` against `Rotator.java:141-146` — the only two rows in this port that edit the
    options string a macro handed them, and they edit it differently.

    This one is a bare `replaceAll` over the whole string, so `white` becomes `light`
    wherever it appears; `Rotator`'s is behind an `indexOf` and rewrites one token. The
    `row` group drives `whitewash` to record which of the two shapes this is.
    """
    here = java(BS_JAVA, 85, 94)
    there = java(ROTATOR_JAVA, 140, 147)
    assert 'Macro.setOptions(options.replaceAll("white", "light"));' in here
    assert "indexOf" not in here
    assert "indexOf" in there
    # And the six parameters a macro is reset to are literals, not the statics.
    assert "radius = 50;" in here
    assert "lightBackground = false;" in here


def test_gethsb_truncates_and_its_float_overload_does_not():
    """`ColorProcessor.java:453-455` against `:469-471`.

    Two methods of one name: the byte one stores `(byte)((int)(hsb[i]*255.0))` and loses a
    level whenever the quotient lands a hair below an integer; the float one stores the
    component whole. `BackgroundSubtracter.java:177` calls the byte one, so the RGB arm of
    this row pays the truncation on every pixel — and `setHSB` **rounds** on the way back
    (`Color.HSBtoRGB`'s `(int)(x*255.0f+0.5f)`), so the round trip is not the identity.
    """
    assert "H[i] = (byte)((int)(hsb[0]*255.0));" in java(COLOR_JAVA, 443, 457)
    assert "H[i] = hsb[0];" in java(COLOR_JAVA, 459, 474)
    assert "ip.getHSB(H, S, B);" in java(BS_JAVA, 170, 181)
    # Measured rather than reasoned: `(3, 21, 39)` comes back `(3, 22, 39)`, one level up
    # on the middle channel, because the truncation lost a level and the round put back
    # more than it lost.
    from pyfiji.ij1.image_plus import COLOR_RGB

    packed = color_processor.pack_rgb(np.array([[[3, 21, 39]]], dtype=np.uint8))
    hue, saturation, brightness = color_processor.get_hsb(Plane(packed, COLOR_RGB))
    back = color_processor.set_hsb(hue, saturation, brightness)
    assert int(packed[0, 0]) == 0xFF031527
    assert int(back[0, 0]) == 0xFF031627


def test_the_paraboloid_progress_bar_can_never_fill():
    """`setNPasses:756` multiplies by `DIRECTION_PASSES+2` when presmoothing, and
    `slidingParaboloidFloatBackground` increments `pass` **once** for the two `filter3x3`
    calls (`:291`).

    So the denominator is one larger than the numerator can reach and a presmoothed
    paraboloid's bar stops at `(n-1)/n`. Off by one, in ij1, and only visible as a bar that
    never quite fills — which is why it is asserted against the source rather than against a
    screenshot.
    """
    assert "nPasses*= (doPresmooth) ? DIRECTION_PASSES+2 : DIRECTION_PASSES;" \
        in java(BS_JAVA, 755, 757)
    assert java(BS_JAVA, 287, 292).count("pass++") == 1
    assert java(BS_JAVA, 366, 382).count("pass++") == 1


def test_the_interpolation_index_is_clamped_at_one_end_only():
    """`:704` clamps the small index at the top and nothing clamps it at the bottom, which is
    the whole of `test_the_four_raised_cases_are_one_defect_of_ij1_and_it_is_named`.

    ij1's own javadoc at `:651-654` calls the top end *"actually extrapolation"*; the bottom
    end it does not mention, because `(i - shrinkFactor/2)/shrinkFactor` cannot go below zero
    in Java — the numerator is negative and the division truncates toward it.
    """
    block = java(BS_JAVA, 701, 709)
    assert "if (smallIndex >= smallLength-1) smallIndex = smallLength - 2;" in block
    assert "< 0" not in block
    assert "int smallIndex = (i - shrinkFactor/2)/shrinkFactor;" in block
    # Java truncates toward zero; Python floors. Both spellings, on the boundary case.
    assert bs._idiv(-2, 4) == 0
    assert -2 // 4 == -1


def test_the_two_deprecated_doors_are_misspelled_and_hard_code_three_arguments():
    """`:147-154`, the two `public` methods this transcription leaves out.

        /** Depracated. For compatibility with previous ImageJ versions */
        public void subtractRGBBackround(ColorProcessor ip, int ballRadius) {…}
        public void subtractBackround(ImageProcessor ip, int ballRadius) {…}

    Each is one line into the door below it with `createBackground=false`,
    `useParaboloid=false` and `correctCorners=true` hard-coded — a shape a caller can ask for
    directly — and both are spelled `Backround`, with the `g` missing, in an API that has kept
    the typo because renaming it would break the callers it exists for. So is the javadoc
    above them, twice: `Depracated`.
    """
    block = java(BS_JAVA, 147, 155)
    assert "public void subtractRGBBackround(ColorProcessor ip, int ballRadius)" in block
    assert "public void subtractBackround(ImageProcessor ip, int ballRadius)" in block
    assert block.count("Depracated") == 2
    with open(BS_JAVA, encoding="utf-8", newline="") as _fh:
        whole = _fh.read()
    assert "subtractBackground" not in whole
    assert not hasattr(bs.BackgroundSubtracter, "subtract_backround")


# ---------------------------------------------------------------- the row
def test_the_row_is_registered_and_it_is_the_menus_own_label():
    """`Menus.java:206` is `addPlugInItem(process, "Subtract Background...", ...)` — a
    hard-coded item of the `Process` menu and not an `IJ_Props.txt` row, which is why the
    label here carries no props citation."""
    assert bs.MENU_ROWS == {"Subtract Background...": ""}
    assert bs.MENU_COMMAND is bs.BackgroundSubtracter
    factory, argument = executer.COMMANDS["Subtract Background..."]
    assert factory is bs.BackgroundSubtracter
    assert argument == ""
    assert executer.is_built(factory, "Subtract Background...")


def test_the_selection_is_ignored_and_the_whole_image_moves():
    """`flags` (`:70`) carries no `SUPPORTS_MASKING` and `run(ip)` never reads `ip.getRoi()`.

    So the roi `PlugInFilterRunner` hands the filter is dropped and every pixel moves —
    which is what `command-effects.tsv:346` recorded, with `roi=32,32,16,16` on both
    specimens and a whole-image `img.px` change on both.
    """
    assert not bs.SETUP_FLAGS & plugin_filter.SUPPORTS_MASKING
    source = sv.plane("b8")
    subtracter = bs.BackgroundSubtracter()
    without = subtracter.run(source)
    withroi = subtracter.run(source, roi=(4, 4, 8, 8), mask=np.ones((8, 8), bool))
    assert sv.digest(without.pixels) == sv.digest(withroi.pixels)
    assert sv.digest(without.pixels) != sv.digest(source.pixels)


def test_the_veto_returns_before_the_checkboxes_are_read():
    """`:126-127` — a radius at or below `0.0001` returns `false` **before** the five
    `getNextBoolean` calls, so the object's booleans keep whatever the last valid pass set.

    `RankFilters.dialogItemChanged:180-190` reads its widgets first and vetoes afterwards, so
    the two classes leave their fields in different states after a rejected keystroke. Driven
    against a dialog under macro options, which is the only way to read a widget here without
    a window.
    """
    import threading

    subtracter = bs.BackgroundSubtracter()
    subtracter.create_background = True          # what a previous valid pass left
    macro.set_options("rolling=0 create", threading.current_thread())
    try:
        gd = generic_dialog.GenericDialog("Subtract Background...")
        gd.add_numeric_field(bs.RADIUS_LABEL, 50, 1, 6, "pixels")
        gd.add_checkbox(bs.LIGHT_LABEL, False)
        gd.add_checkbox(bs.CREATE_LABEL, False)
        gd.add_checkbox(bs.PARABOLOID_LABEL, False)
        gd.add_checkbox(bs.DISABLE_SMOOTHING_LABEL, False)
        gd.show_dialog()
        assert subtracter.dialog_item_changed(gd, None) is False
    finally:
        macro.set_options(None, threading.current_thread())
    assert subtracter.radius == 0.0
    # The veto returned at `:127`, so this is the value the test set and not the checkbox's.
    assert subtracter.create_background is True


def test_the_click_arm_writes_six_statics_and_one_preference(monkeypatch):
    """`:112-120`, **the one arm of `showDialog` no reference in this tree can drive.**

    It is reached only when `Macro.getOptions()` is null, and that is exactly the arm on
    which `GenericDialog.showDialog:1509-1512` calls `setVisible(true)` instead of
    `dispose()` — a modal window on somebody's screen, which is the `desktop` lock. So the
    oracle drives every `row` case under options and this test drives the arm with a stand-in
    listener, against the source rather than against a cell.

    What the arm does is write the six statics back **and** `Prefs.set("bs.background", ...)`
    — a session-scoped write here (ADR 0011 rules out writing the file), and the key
    `RankFilters.java:35` reads and never writes.
    """
    assert "if  (options==null) {" in java(BS_JAVA, 112, 120)
    assert 'Prefs.set("bs.background", lightBackground);' in java(BS_JAVA, 112, 120)

    # A narrow stand-in measurer: `arrange_grid` refuses when a checkbox wants more than
    # the two columns give, and ij1's real font is narrower than 7 px a character. Three is
    # enough to lay this dialog out, and the geometry is not what is under test —
    # `tests/test_generic_dialog.py` owns that.
    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda text: 3 * len(text)))
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    monkeypatch.setattr(bs, "STATIC_RADIUS", 50.0)
    bs._set_static_light_background(False)

    subtracter = bs.BackgroundSubtracter()
    subtracter.radius = 12.5
    subtracter.light_background = True
    subtracter.create_background = True
    imp = sv._image("b8", sv.plane("b8"))
    # The listener returns without pressing anything, so `dialog_item_changed` never runs and
    # the fields below are the ones set above -- which is what makes the six writes visible.
    flags = subtracter.show_dialog(imp, "Subtract Background...", None)

    assert flags == bs.SETUP_FLAGS
    assert bs.STATIC_RADIUS == 12.5
    assert bs.static_light_background() is True
    assert bs.STATIC_CREATE_BACKGROUND is True
    assert prefs.get(prefs.BS_BACKGROUND) is True
    bs._set_static_light_background(False)


def test_a_32_bit_subtract_asks_for_a_snapshot_and_says_so_when_it_has_none():
    """`showDialog:110-111` adds `SNAPSHOT` for a 32-bit image that is being subtracted from,
    and `:219`'s `getSnapshotPixels()` is what spends it.

    A caller that sets `calledAsPlugin` and hands no snapshot is ij1's `NullPointerException`;
    here it is a `ValueError` that names the two lines, because a `None` dereference in
    Python would name neither.
    """
    from pyfiji.ij1.image_plus import GRAY32

    plane32 = Plane(np.arange(24, dtype=np.float32).reshape(4, 6), GRAY32)
    with pytest.raises(ValueError, match="getSnapshotPixels"):
        bs.rolling_ball_background(plane32, 5.0, False, False, False, True, True,
                                   called_as_plugin=True, snapshot=None)
    # And with one it runs, which is what the flag buys.
    out = bs.rolling_ball_background(plane32, 5.0, False, False, False, True, True,
                                     called_as_plugin=True,
                                     snapshot=np.array(plane32.pixels, copy=True))
    assert out.pixels.shape == plane32.pixels.shape


def test_the_hsb_switchs_seventh_sector_is_reachable_and_not_from_this_row(reference):
    """`HSBtoRGB` switches on `(int) h` for sectors 0..5 and `r`, `g` and `b` are `0` above
    it, so a seventh sector comes back **black** rather than raising.

    Whether that arm is reachable is a question about float32 and not about colour, and the
    answer is *yes, from one value*: for a hue one denormal below zero,
    `hue - (float)Math.floor(hue)` rounds to exactly `1.0f` and `*6.0f` is `6.0f`. The
    reference measures it — ij1 answers `0xff000000` for a fully saturated, fully bright
    colour at that hue, which is the only input in the sweep where saturation and brightness
    are both discarded.

    **And no route through this row can produce one.** `ColorProcessor.setHSB:586` is
    `(float)((H[i]&0xff)/255.0)`, a non-negative quotient, so the seventh sector is dead from
    `Subtract Background...` and live from `Color.getHSBColor`.
    """
    sector = {}
    for row in reference:
        if (row["group"] == "hsb" and row["door"] == "HSBtoRGB"
                and row["field"] == "packed"):
            sector[row["state"]] = row["value"]
    assert sector["belowZero"] == str(-16777216)              # 0xff000000, black
    assert sector["zero"] != sector["belowZero"]
    assert sector["justBelowOne"] != sector["belowZero"]
    # The row's own hues, which are what `setHSB` can make: every one lands below six.
    hues = np.asarray(np.arange(256, dtype=np.float64) / 255.0, dtype=np.float32)
    sectors = np.floor(((hues - np.floor(hues)).astype(np.float32)
                        * np.float32(6.0)).astype(np.float32))
    assert int(sectors.max()) <= 5
    # And the achromatic arm is the only route to a grey: `saturation == 0` exactly when
    # `cmax == cmin`, which the lattice's 256 greys exercise.
    value = np.arange(256)
    _hue, saturation, _brightness = java_color.rgb_to_hsb(value, value, value)
    assert not saturation.any()


def _naive_roll_ball(src, ball):
    """Minimize over a NaN-padded image, then raise every covered pixel."""
    h, w = src.shape
    pad = ball.width - 1
    padded = np.pad(src, pad, constant_values=np.nan)
    z = np.full((h + pad, w + pad), np.finfo(np.float32).max, dtype=np.float32)
    out = np.full_like(src, -np.finfo(np.float32).max)
    with np.errstate(over="ignore", invalid="ignore"):
        for (y, x), level in np.ndenumerate(ball.data):
            window = padded[y:y + h + pad, x:x + w + pad]
            z = np.fmin(z, window - level)
        for (y, x), level in np.ndenumerate(ball.data):
            candidate = z[pad - y:pad - y + h, pad - x:pad - x + w] + level
            out = np.where(out < candidate, candidate, out)
    return out


@pytest.mark.parametrize("shape,radius", [
    ((3, 5), 2), ((16, 16), 10), ((1, 257), 11),
    ((1, 300), 30), ((300, 1), 31), ((129, 257), 100), ((17, 23), 101),
    ((256, 257), 11), ((512, 512), 50), ((1024, 1024), 2),
])
def test_roll_ball_matches_padded_reference_bit_for_bit(shape, radius):
    ball = bs.RollingBall(radius)
    src = np.random.default_rng(radius).standard_normal(shape, dtype=np.float32)
    src.flat[:6] = [np.nan, -0.0, 0.0, np.finfo(np.float32).min, np.finfo(np.float32).max, np.nan]
    src.flat[-1] = -0.0
    expected = _naive_roll_ball(src, ball)
    bs.roll_ball(ball, src.ravel(), shape[1], shape[0])
    assert src.tobytes() == expected.tobytes()


@pytest.mark.parametrize("value", [np.nan, -0.0, 0.0, 42.5])
def test_roll_ball_constant_planes(value):
    ball = bs.RollingBall(50)
    src = np.full((257, 256), value, dtype=np.float32)
    expected = _naive_roll_ball(src, ball)
    bs.roll_ball(ball, src.ravel(), 256, 257)
    assert src.tobytes() == expected.tobytes()


def test_roll_ball_allocates_only_one_image_sized_grid():
    import tracemalloc

    ball = bs.RollingBall(2)
    pixels = np.zeros(1024 * 1024, dtype=np.float32)
    owned = not tracemalloc.is_tracing()
    if owned:
        tracemalloc.start()
    try:
        baseline, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        bs.roll_ball(ball, pixels, 1024, 1024)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        if owned:
            tracemalloc.stop()
    # Allow the expanded centre grid and strips, but no second full plane.
    assert peak - baseline < 2 * pixels.nbytes


def test_large_presmooth_matches_rows_then_columns_bit_for_bit():
    h, w = 257, 259
    src = np.random.default_rng(11).standard_normal(h * w, dtype=np.float32)
    src[::997] = np.nan
    src[-3:] = [-0.0, 0.0, np.finfo(np.float32).max]
    expected = src.copy()
    with np.errstate(over="ignore", invalid="ignore"):
        for y in range(h):
            bs.filter3(expected, w, y * w, 1, bs.MEAN)
        for x in range(w):
            bs.filter3(expected, h, x, w, bs.MEAN)
    assert bs.filter3x3(src, w, h, bs.MEAN) == 0.0
    assert src.tobytes() == expected.tobytes()


# ---------------------------------------------------------------- the mutants
#: One deleted decision each, and the number of reference cells it moves. **Read off the
#: derivation below, not estimated** — `test_each_design_decision_moves_cells_and_this_is_how
#: _many` is what produces them, and a mutant worth 0 is a decision the reference does not
#: grade.
MUTANTS_WORTH = {
    "the_index_division_floors": 1531,
    "the_shrunken_pixel_is_a_mean": 354,
    "math_round_is_pythons": 301,
    "the_corner_average_is_over_four": 216,
    "the_paraboloid_does_not_repeat_three_directions": 181,
    "the_rounding_offset_is_always_a_half": 80,
    "the_curvature_slack_is_gone": 58,
    "the_polarity_is_light_background_alone": 44,
    "get_hsb_rounds_instead_of_truncating": 30,
    "the_mean_sums_right_to_left": 24,
    "the_search_limit_is_recalculated_at_once": 0,
}


def _right_to_left_filter3(pixels, length, pixel0, inc, filter_type):
    """`filter3` with `v1 + (v2 + v3)` where `:746` associates `(v1+v2)+v3`."""
    line = pixels[pixel0:pixel0 + length * inc:inc]
    a = np.array(line, dtype=np.float32, copy=True)
    v1 = np.concatenate((a[:1], a[:-1]))
    v2 = a
    v3 = np.concatenate((a[1:], a[-1:]))
    with bs._quiet():
        if filter_type == bs.MAXIMUM:
            largest = np.where(v1 > v3, v1, v3)
            largest = np.where(v2 > largest, v2, largest)
            line[:] = largest
            return sum((largest - v2).tolist())
        line[:] = (v1 + (v2 + v3).astype(np.float32)).astype(np.float32) * bs.MEAN_THIRD
    return 0.0


def _mean_shrink(pixels, width, height, shrink_factor):
    """`shrinkImage` with the block's **mean** where ij1 takes its minimum (`:566-574`)."""
    s_width = (width + shrink_factor - 1) // shrink_factor
    s_height = (height + shrink_factor - 1) // shrink_factor
    grid = pixels.reshape(height, width)
    small = np.empty((s_height, s_width), dtype=np.float32)
    for y_small in range(s_height):
        y0 = shrink_factor * y_small
        rows = grid[y0:min(y0 + shrink_factor, height)]
        for x_small in range(s_width):
            x0 = shrink_factor * x_small
            block = rows[:, x0:min(x0 + shrink_factor, width)]
            small[y_small, x_small] = np.float32(block.mean())
    return small.reshape(-1), s_width, s_height


def _rounding_get_hsb(plane):
    """`getHSB` with `Math.round` where `ColorProcessor.java:453-455` truncates."""
    from pyfiji.ij1.float_processor import java_int

    red, green, blue = color_processor.get_rgb(plane)
    hue, saturation, brightness = java_color.rgb_to_hsb(red, green, blue)

    def _byte(component):
        widened = np.asarray(component, dtype=np.float64) * 255.0 + 0.5
        return (java_int(widened) & 0xFF).astype(np.uint8)

    return _byte(hue), _byte(saturation), _byte(brightness)


def _mutate(monkeypatch, name: str) -> None:
    """One decision deleted, by the smallest edit that deletes it."""
    if name == "the_index_division_floors":
        monkeypatch.setattr(bs, "_idiv", lambda numerator, denominator:
                            numerator // denominator)
    elif name == "math_round_is_pythons":
        monkeypatch.setattr(bs, "_round_half_up", lambda value: int(round(value)))
    elif name == "the_mean_sums_right_to_left":
        monkeypatch.setattr(bs, "filter3", _right_to_left_filter3)
    elif name == "the_paraboloid_does_not_repeat_three_directions":
        monkeypatch.setattr(bs, "PASS_ORDER",
                            (bs.X_DIRECTION, bs.Y_DIRECTION, bs.DIAGONAL_1A,
                             bs.DIAGONAL_1B, bs.DIAGONAL_2A, bs.DIAGONAL_2B))
    elif name == "the_curvature_slack_is_gone":
        monkeypatch.setattr(bs, "CURVATURE_SLACK", np.float32(2.0))
    elif name == "the_corner_average_is_over_four":
        monkeypatch.setattr(bs, "CORNER_DIRECTIONS", np.float32(4))
    elif name == "the_polarity_is_light_background_alone":
        monkeypatch.setattr(bs, "invert_polarity",
                            lambda inverted_lut, light_background: light_background)
    elif name == "the_rounding_offset_is_always_a_half":
        monkeypatch.setattr(bs, "rounding_offset",
                            lambda invert, top: np.float32(0.5))
    elif name == "the_shrunken_pixel_is_a_mean":
        monkeypatch.setattr(bs, "shrink_image", _mean_shrink)
    elif name == "get_hsb_rounds_instead_of_truncating":
        monkeypatch.setattr(color_processor, "get_hsb", _rounding_get_hsb)
    elif name == "the_search_limit_is_recalculated_at_once":
        monkeypatch.setattr(bs, "SEARCH_LIMIT_DELAY", 0)
    else:
        raise AssertionError(f"unknown mutant {name!r}")


def _cells_moved(reference, reuse_cases: bool = False) -> int:
    """Reference cells PyFiji no longer answers, with the mutant installed.

    `reuse_cases` keeps the populated `sv._CASES` instead of clearing it first — only sound
    for the unmutated tree, whose answers `test_every_cell_of_the_reference_agrees` just
    cached. Every mutant run starts and ends with a clean cache.
    """
    if not reuse_cases:
        sv._CASES.clear()
    moved = 0
    try:
        for row in reference:
            try:
                answers = sv.case_answers(row)
            except Exception as exc:
                answers = {"outcome": f"{type(exc).__name__}"}
                sv._CASES[sv.case_key(row)] = answers
            if answers["outcome"] != row["outcome"]:
                moved += 1
                continue
            if row["outcome"] != "OK":
                continue
            if not sv.agrees(sv.unescape(row["value"]),
                             answers.get(row["field"], sv.MISSING)):
                moved += 1
    finally:
        sv._CASES.clear()
    return moved


def test_the_unmutated_tree_moves_nothing(reference):
    # `test_every_cell_of_the_reference_agrees` ran the same unmutated pass and left its
    # answers in `sv._CASES`; reuse them rather than driving all 3,105 rows again.
    assert _cells_moved(reference, reuse_cases=True) == 0


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_each_design_decision_moves_cells_and_this_is_how_many(name, reference, monkeypatch):
    """One decision deleted per run, and the count is reference cells that move.

    **`the_search_limit_is_recalculated_at_once` is a measured zero and is reported rather
    than excused.** `:441`'s `-3` waits three iterations after the slope improves before
    recomputing `:445`'s square-root bound, and the bound is an upper bound however stale the
    slope that produced it — so recomputing at once is a speed decision and not an answer
    decision, and the table says so. That is what separates it from a hole: a decision the
    reference cannot see would move zero cells too, and this one is *reachable* — every
    `lineslide`, `paraboloid` and paraboloid-armed `background` case runs through the
    statement.
    """
    _mutate(monkeypatch, name)
    moved = _cells_moved(reference)
    assert moved == MUTANTS_WORTH[name], f"{name} moved {moved}"


def test_rolling_ball_verifier_edge_cases():
    from pyfiji.ij1.image_processor import Plane, crop

    # 1. Empty GRAY16 crop must not divide by zero in stripped subtraction.
    empty = crop(Plane(np.array([[1]], dtype=np.uint16), bs.GRAY16), (2, 2, 1, 1))
    for light_bg in (False, True):
        out = bs.rolling_ball_background(empty, 1.0, False, light_bg, True, False, False)
        assert out.pixels.shape == (0, 0)

    # 2. Aliased ball.data buffer must not be corrupted during roll_ball.
    ball = bs.RollingBall(10)
    expected_ball = ball.data.copy()
    pixels_ref = expected_ball.ravel().copy()
    bs.roll_ball(ball, pixels_ref, 17, 17)
    bs.roll_ball(ball, ball.data.ravel(), 17, 17)
    assert np.array_equal(ball.data.ravel(), pixels_ref)
    assert float(ball.data[8, 8]) == 10.0

    # 3. Invalid 2-D input must not be mutated before raising ValueError.
    arr2d = np.zeros((17, 17), dtype=np.float32).T
    arr2d[8, 8] = 100.0
    with pytest.raises(ValueError):
        bs.roll_ball(bs.RollingBall(1), arr2d, 17, 17)
    assert float(arr2d[8, 8]) == 100.0
