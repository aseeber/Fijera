"""`ij.plugin.LUT_Editor` and `Image ▸ Color ▸ Edit LUT...`.

THE EVIDENCE
============
Three tables, taken by three instruments, and two of them existed before this file did.

`docs/wayfinder/command-effects.tsv:175` — the row driven by a **running** Fiji on ADR 0014's
two specimens, months earlier. Its after-side is three fields: `img.dmin`, `img.dmax`,
`img.thr`.

`docs/wayfinder/lut-editor-reference.tsv` — ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/lut_editor_reference.js` and diffed by
`tools/lut_editor_survey.py --compare`.

`src/pyfiji/ij1/lut_editor.py` — this port, driven here.

§1 is the three of them agreeing on the same six numbers, and on a seventh the running Fiji
could not see.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Edit LUT...` is **built**, and a click on it in the application refuses. Those are not in
tension: `executer.is_built` asks what the *recorded* click does, and the recorded click was
driven under macro options, where `GenericDialog.showDialog` disposes the dialog unpainted
(`GenericDialog.java:1506-1512`) and `applyLUT` runs. §5 asserts both halves — the macro arm
completing and the shown arm raising — because either one alone is the wrong claim.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import lut_editor_survey as sv  # noqa: E402

from pyfiji.ij1 import executer, lut_editor, macro, shortfall, spline_fitter  # noqa: E402
from pyfiji.ij1.image_plus import NO_THRESHOLD  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
LE_JAVA = IJ1 / "plugin" / "LUT_Editor.java"
SF_JAVA = IJ1 / "measure" / "SplineFitter.java"
CC_JAVA = IJ1 / "gui" / "ColorChooser.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"

#: `IJ_Props.txt` `color11`. The ellipsis is part of the label and there is no trailing space.
LABEL = "Edit LUT..."

#: The reference's own size, so a table that silently lost a group fails here rather than
#: passing every comparison it still has. Read off `docs/wayfinder/lut-editor-env.tsv`, which
#: the oracle writes.
REFERENCE_ROWS = 427


def java(path, first, last):
    """A 1-based inclusive line slice of an ij1 source file."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


@pytest.fixture(scope="module")
def effects_row():
    """`command-effects.tsv`'s row for this label, through the survey's own accessor.

    Not a second reader: `sv.effects_row` and `sv.cells` are the pair `--compare` would use,
    and a fixture that opened the file itself would let this file and the tool drift into
    disagreeing about which row `Edit LUT...` is.
    """
    row = sv.effects_row()
    assert row["label"] == LABEL
    assert row["klass"] == "ij.plugin.LUT_Editor"
    assert row["tier"] == "specimen-dependent"
    return row


def ref(reference, group, case, field):
    for row in reference:
        if row["group"] == group and row["case"] == case and row["field"] == field:
            return sv.unescape(row["value"])
    raise AssertionError(f"no {group}/{case}/{field} in the reference")


def macro_arm(imp):
    """`run`'s macro arm, driven the way `command_effects.js` drove it.

    Macro options are what make `GenericDialog.showDialog` dispose rather than show
    (`:1509-1512`), and `ij1/macro.py` gates them per thread exactly as ij1 does — so this is
    ij1's own suppression mechanism and not a harness hook. `docs/agents/measuring.md`'s
    *"a harness that suppresses a prompt has answered it on the user's behalf"*: the answer
    here is **OK**, because `wasCanceled` stays false.
    """
    from pyfiji.ij1.window_manager import WindowManager

    previous = WindowManager.current_image
    macro.set_options("dummy ")
    try:
        WindowManager.set_temp_current_image(imp)
        lut_editor.LUT_Editor().run("")
    finally:
        WindowManager.set_temp_current_image(previous)
        macro.set_options(None)


# ---------------------------------------------------------------------------
# §1 The three instruments agree, and the fourth field is why the cell is short
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("specimen,column", [("a", "after_a"), ("b", "after_b")])
def test_the_running_fijis_own_three_fields_come_back_out_of_this_port(
        effects_row, reference, specimen, column):
    """`command-effects.tsv:175` → `lut-editor-reference.tsv` → this port, on all three."""
    driven = sv.cells(effects_row[column])
    assert set(driven) == {"img.dmin", "img.dmax", "img.thr"}

    imp = sv.specimen(specimen)
    macro_arm(imp)
    lo, hi = imp.display_range()
    mine = {"img.dmin": sv._num(lo), "img.dmax": sv._num(hi), "img.thr": sv.thr_str(imp)}
    assert mine == driven
    for field, key in (("post.dmin", "img.dmin"), ("post.dmax", "img.dmax"),
                       ("post.thr", "img.thr")):
        assert ref(reference, "row", specimen, field) == driven[key]


@pytest.mark.parametrize("specimen", ["a", "b", "fire", "cal"])
def test_the_palette_this_row_installs_is_the_one_it_replaced(reference, specimen):
    """Why `img.lut` is not in the committed cell's union, asserted rather than explained.

    `applyLUT:428` is `new IndexColorModel(8, 256, reds2, greens2, blues2)` over the **same**
    three arrays `setup:127-129` read out, so `command_effects.js`' `lutStr` digests identical
    bytes on both passes and the field never enters `afterSide`'s union. An absence in a
    committed table is exactly the kind of thing a later reader takes for an oversight —
    `docs/agents/measuring.md`'s *"a filter in the walk becomes a silence in the output"*.
    """
    assert ref(reference, "row", specimen, "post.lut") == \
        ref(reference, "row", specimen, "pre.lut")

    imp = sv.specimen(specimen)
    before = sv.lut_str(imp)
    macro_arm(imp)
    assert sv.lut_str(imp) == before == ref(reference, "row", specimen, "post.lut")


def test_the_threshold_goes_and_the_two_specimens_lose_it_at_different_statements(reference):
    """8-bit loses it at `applyLUT`; 16-bit has already lost it at `:31`.

    The cell reads the same on both — `img.thr=…>none` — and the statement is not the same
    one. `:30`'s test is `bitDepth!=8`, so specimen a never enters the reset at all and still
    holds `51-199` when the panel is constructed; specimen b's
    `ShortProcessor.resetMinAndMax:282-286` ends `resetThreshold()` and has already cleared
    it there. The distinction is not about which processor clears — `ByteProcessor`'s
    `setMinAndMax(0,255)` clears too (`ByteProcessor.java:472`) — it is about which arm runs.
    """
    assert ref(reference, "row", "a", "reset.thr") == "51-199"
    assert ref(reference, "row", "b", "reset.thr") == "none"

    for name, expected in (("a", 51.0), ("b", NO_THRESHOLD)):
        imp = sv.specimen(name)
        if imp.bit_depth() != 8:                          # :30, exactly as `run` asks it
            imp.reset_min_and_max()                       # :31
        assert imp.min_threshold == expected
    # And the reset a `ByteProcessor` *would* do clears it, which is why the sentence above
    # is about the guard and not about the processor.
    imp = sv.specimen("a")
    imp.reset_min_and_max()
    assert imp.min_threshold == NO_THRESHOLD


def test_the_sixteen_bit_arm_moves_the_display_range_to_slice_ones_data(reference):
    """`60000..65535 → 61000..62294`, which is slice **one** and not the stack.

    `ShortProcessor.findMinAndMax` walks one processor's pixels, and specimen b's first slice
    is `61000 + ((x*5 + y*13) % 2000)` over 96×64 — where `x*5+y*13` tops out at 1294, so the
    modulo is the identity and the range is exactly `61000..62294`. Slice 2 holds a 65535.
    """
    assert (ref(reference, "row", "b", "reset.dmin"),
            ref(reference, "row", "b", "reset.dmax")) == ("61000", "62294")
    imp = sv.specimen("b")
    imp.reset_min_and_max()
    assert imp.display_range() == (61000.0, 62294.0)
    assert int(imp.planes.array[0, 1].max()) == 65535


# ---------------------------------------------------------------------------
# §2 Every cell of the reference
# ---------------------------------------------------------------------------
def test_the_reference_is_the_size_its_own_env_table_says(reference, env):
    assert len(reference) == int(env["rows"]) == REFERENCE_ROWS
    assert env["prefs.loaded"] == "false"
    assert env["prefs.gained"] == "-"


def test_every_group_the_reference_has_is_one_this_survey_answers(reference):
    """A group the survey cannot answer raises rather than being skipped, and a group that
    vanished from the table would leave `port_answer`'s branch untested — so the membership
    is asserted in both directions."""
    assert {row["group"] for row in reference} == {
        "literal", "row", "zone", "ramp", "invert", "scale", "spline", "index", "apply",
        "cancel", "updatelut"}


def test_pyfiji_agrees_with_ij1_on_every_cell(reference):
    differ = [(row, sv.port_answer(row)) for row in reference
              if sv.port_answer(row) != sv.unescape(row["value"])]
    assert differ == []


# ---------------------------------------------------------------------------
# §3 The three scaling methods, and the test that makes two of them one-way
# ---------------------------------------------------------------------------
def test_shrinking_is_replication_whatever_scale_using_says(reference):
    """`scale:328` is `newSize<mapSize || scaleMethod.equals(choices[0])`.

    So the dispatch answers the replication digest for all three choices when the map is
    shrinking, and the reference records the by-name call beside it to show they differ.
    """
    replication = ref(reference, "scale", "Replication/256->128", "digest")
    for method in ("Replication", "Interpolation", "SplineFitting"):
        case = f"{method}/256->128"
        assert ref(reference, "scale", case, "dispatch.digest") == replication
    assert ref(reference, "scale", "Interpolation/256->128", "digest") != replication


def test_the_spline_arm_divides_by_zero_when_asked_to_shrink_and_answers_black(reference):
    """`xValues` collides for `newSize<mapSize`, `evalSpline:195` divides by the difference,
    and `Math.round(NaN)` is 0 — so every channel of the result is zero.

    Measured on the by-name call, which is the only way to reach it: the test above is why no
    caller does. `spline_fitter._jdiv` is the divergence that lets the port answer at all
    instead of raising `ZeroDivisionError`.
    """
    for case in ("SplineFitting/256->128", "SplineFitting/256->64"):
        assert ref(reference, "scale", case, "head") == "0:0,0,0 1:0,0,0 2:0,0,0"
        assert ref(reference, "scale", case, "outcome") == "OK"
    reds, greens, blues = sv.seed_bytes()
    lut_editor.scale_using_spline_fitting(reds, greens, blues, 128, 256)
    assert reds[:8] == [0] * 8


def test_the_fitter_is_exact_on_a_straight_line_and_flat_on_a_constant(reference):
    """Two knot sets whose answer is knowable without the algorithm.

    A natural cubic through evenly spaced collinear knots is the line itself, and one through
    identical values is that value — including outside the knots, where `evalSpline` does not
    clamp. Both are in the reference; asserting them here is a positive control on the
    transcription that does not depend on the table being right.
    """
    fitter = spline_fitter.SplineFitter([0, 1, 2, 3], [0, 10, 20, 30], 4)
    assert fitter.eval_spline([0, 1, 2, 3], [0, 10, 20, 30], 4, 15) == 150.0
    assert ref(reference, "spline", "0@15", "value") == "150.0"
    flat = spline_fitter.SplineFitter([0, 1, 3, 7, 15], [5] * 5, 5)
    assert flat.eval_spline([0, 1, 3, 7, 15], [5] * 5, 5, 0.5) == 5.0


def test_the_float_door_of_the_fitter_is_the_same_arithmetic_at_a_different_type():
    """Why `spline_fitter.py` transcribes one constructor of three.

    `initSpline(int[],…)` (`:41-90`) and `initSpline(float[],…, closed)` (`:92-164`) are the
    same twenty lines with the element type swapped; the second additionally wraps the knots
    when `closed`. Read off the source rather than asserted, so the claim in that module's
    docstring cannot drift away from the file it is about.
    """
    int_body = java(SF_JAVA, 62, 86)
    float_body = java(SF_JAVA, 136, 160)
    assert int_body == float_body
    assert "if (closed) {" in java(SF_JAVA, 93, 93)
    assert "private void initSpline(int[] x, int[] y, int n)" in java(SF_JAVA, 41, 41)


# ---------------------------------------------------------------------------
# §4 The ramp's single precision, and the wrap the clamp does not cover
# ---------------------------------------------------------------------------
def test_the_ramp_is_computed_at_float_and_not_at_double():
    """`float difference` (`:157`) and `float rstep` (`:160`) make the step 32-bit.

    Most ramps cannot tell the two apart — every case in the reference agrees either way, and
    a transcription at double would have passed all 427 cells. The smallest witness is a
    search over `(start, end, length)`: **0 → 2 over 82 entries**, where entry 41 is
    `0.99999994` at single precision and exactly `1.0` at double, so the byte written is 0 or
    1 depending on the width. The case is unreachable from either ADR 0014 specimen and the
    ramp is not reachable from a click at all, so this test is the *only* thing in the tree
    that would notice — which is why it spells the witness rather than trusting the table.
    """
    panel = lut_editor.ColorPanel(sv.specimen("a"))
    panel.colors[0] = (0, 0, 0)
    panel.colors[81] = (2, 2, 2)                          # difference = 81-0+1 = 82
    panel.initial_c, panel.final_c = 0, 81
    panel.color_ramp()

    start, end, difference = 0, 2, 82.0
    at_double = int(start + 41 * ((end - start) / difference))
    assert at_double == 1
    assert panel.reds[41] & 255 == 0
    assert float(np.float32(41) * (np.float32(end - start) / np.float32(difference))) \
        == 0.9999999403953552


def test_the_ramp_swaps_its_two_ends_in_place(reference):
    """`:152-156` writes the swap back into the fields, so whoever reads them next sees the
    ordered pair and not the one the drag produced."""
    assert (ref(reference, "ramp", "down", "initialC"),
            ref(reference, "ramp", "down", "finalC")) == ("0", "255")
    panel = lut_editor.ColorPanel(sv.specimen("a"))
    panel.colors[255] = (255, 255, 255)
    panel.colors[0] = (0, 0, 0)
    panel.initial_c, panel.final_c = 255, 0
    panel.color_ramp()
    assert (panel.initial_c, panel.final_c) == (0, 255)


def test_the_hit_test_has_no_bound_and_the_clamping_is_somewhere_else(reference):
    """`getMouseZone:144-149` is two integer divisions and a multiply-add.

    A point one cell past the grid answers 272, which is past the end of any map — the
    clamping is `mouseReleased:190-199`'s, on the refused arm, so the method itself is
    faithful only if it does *not* clamp.
    """
    assert ref(reference, "zone", "192,192", "index") == "272"
    assert lut_editor.get_mouse_zone(192, 192) == 272
    assert lut_editor.get_mouse_zone(5, 400) == 528
    # Java's `/` truncates toward zero where Python's `//` floors — unreachable from a menu
    # click and one line of divergence if it were left out.
    assert lut_editor.get_mouse_zone(-6, -6) == 0


# ---------------------------------------------------------------------------
# §5 The row: built, and refusing a click
# ---------------------------------------------------------------------------
def test_the_row_is_registered_as_a_command_and_the_props_file_keys_it():
    assert lut_editor.MENU_ROWS == {LABEL: ""}
    assert lut_editor.MENU_COMMAND is lut_editor.LUT_Editor
    assert not hasattr(lut_editor, "MENU_GAPS")
    assert not hasattr(lut_editor, "BUILT_LABELS")
    assert executer.COMMANDS[LABEL][0] is lut_editor.LUT_Editor
    assert LABEL not in executer.MECHANISM_GAPS
    assert 'color11="Edit LUT...",ij.plugin.LUT_Editor' in PROPS.read_text(encoding="utf-8")


def test_the_row_is_built_and_no_longer_owes_a_ticket():
    """The two questions ADR 0021 keeps apart: `is_built` grades the recorded click, and
    `owes_a_ticket` decides whether the label is drawn red."""
    assert executer.is_built(lut_editor.LUT_Editor, LABEL)
    assert not executer.owes_a_ticket(LABEL)


def test_a_click_refuses_on_the_panel_and_a_macro_run_does_not():
    """Both halves, because either alone is the wrong claim.

    With no macro options the dialog would be shown, so `run` raises at the statement that
    would build the widget `:59` adds. With them, `showDialog` disposes and the row completes
    — and that is the arm `command-effects.tsv:175` is.
    """
    imp = sv.specimen("a")
    from pyfiji.ij1.window_manager import WindowManager

    previous = WindowManager.current_image
    try:
        WindowManager.set_temp_current_image(imp)
        with pytest.raises(shortfall.NotTranscribed) as caught:
            lut_editor.LUT_Editor().run("")
    finally:
        WindowManager.set_temp_current_image(previous)
    assert lut_editor.PANEL_ABSENT in str(caught.value)
    assert str(caught.value).startswith("PyFiji has no ")

    imp = sv.specimen("a")
    macro_arm(imp)                                    # no raise
    assert imp.min_threshold == NO_THRESHOLD


def test_the_dialog_and_the_colour_picker_behind_it_are_one_mechanism():
    """`ColorChooser.getColor` reaches `gd.addPanel` itself (`ColorChooser.java:45`).

    So the grid the row shows and the picker a click on the grid opens wait on the **same**
    door, and `PANEL_ABSENT` says so rather than naming two. Read off both sources, because
    the claim is about ij1 and not about this module.
    """
    assert "gd.addPanel(panel, GridBagConstraints.CENTER" in java(CC_JAVA, 45, 45)
    assert "gd.addPanel(panel, GridBagConstraints.CENTER" in java(LE_JAVA, 59, 59)
    assert "new ColorChooser(" in java(LE_JAVA, 202, 202)
    assert "ColorChooser.java:45" in lut_editor.PANEL_ABSENT
    assert "LUT_Editor.java:59" in lut_editor.PANEL_ABSENT


def test_the_three_guards_are_transcribed_and_neither_specimen_reaches_one():
    """`:22`, `:27` and `:37` are `IJ.showMessage`, and both ADR 0014 specimens pass all three.

    **The sentence was `MESSAGE_ABSENT` until
    [#509](https://github.com/aseeber/PyFiji/issues/509)**, and this module was that ticket's
    largest correction: three raise sites behind one sentence, whose comment quoted
    `contrast_enhancer.py`'s wording, which quoted `ij.py`'s ruling about
    `ij.gui.MessageDialog`. One misreading of a class for a method reached three sites through
    two hops. `IJ.java:816-817` is `System.out.println(msg)`, so all three are transcribed.

    What the old sentence got right is why it cost nothing to land: it was *not* a `MENU_GAPS`
    entry, for the same reason `PANEL_ABSENT` is not — the row is built, so a mechanism
    declared here would have been a name in the queue with no refused row behind it
    (`test_no_declared_mechanism_is_dead_vocabulary`). The last clause of it also stands and is
    why no reference cell moved: neither specimen reaches any of the three.
    """
    for line in (22, 27, 37):
        assert "IJ.showMessage(\"LUT Editor\"" in java(LE_JAVA, line, line)
    assert not hasattr(lut_editor, "MESSAGE_ABSENT"), "#509 built it"
    assert lut_editor.TITLE == "LUT Editor", "one caption for all three"
    for name in ("a", "b"):
        imp = sv.specimen(name)
        assert imp.bit_depth() in (8, 16)
        if imp.bit_depth() != 8:
            imp.reset_min_and_max()
        assert lut_editor.ColorPanel(imp).get_map_size() == 256


def test_a_map_that_is_not_256_entries_long_stops_the_row_and_leaves_the_image(reference,
                                                                               capsys):
    """`:36-39` — the guard the `short` specimen is for, and what it does *not* do.

    **The reference's own verdict for this row is `refused`**, and that is ij1 being measured
    saying no, not PyFiji being unable to. Since
    [#509](https://github.com/aseeber/PyFiji/issues/509) the port says no the same way: it
    prints `MAP_SIZE_MESSAGE` and returns at `:38`, leaving the LUT where the reference leaves
    it. The `post.lut == pre.lut` assertion is unchanged and is the one that matters — a
    notice that carried on would move it, and a raise could never have told the two apart.
    """
    assert ref(reference, "row", "short", "mapSize") == "40"
    assert ref(reference, "row", "short", "verdict") == "refused"
    assert ref(reference, "row", "short", "post.lut") == ref(reference, "row", "short",
                                                             "pre.lut")
    imp = sv.specimen("short")
    before = sv.lut_str(imp)
    macro_arm(imp)
    assert capsys.readouterr().out == lut_editor.MAP_SIZE_MESSAGE + "\n"
    assert sv.lut_str(imp) == before


# ---------------------------------------------------------------------------
# §6 The literals, and the two lines of `paint` that would be wrong on screen
# ---------------------------------------------------------------------------
def test_paint_measures_two_of_its_edges_on_the_wrong_axis():
    """`:459` and `:468` read `entryWidth` where the axis is `y`.

    Invisible because both constants are 12 (`:93`), and it is the reason `ENTRY_WIDTH` and
    `ENTRY_HEIGHT` are two names here rather than one. `paint` is refused, so this is a
    reading about ij1 that the port records rather than reproduces — and it is asserted
    against the source so it cannot become a claim nobody re-checks.
    """
    assert "(y*entryWidth)+entryHeight);" in java(LE_JAVA, 459, 459)
    assert "(y*entryWidth));" in java(LE_JAVA, 468, 468)
    assert "static final int entryWidth=12, entryHeight=12;" in java(LE_JAVA, 93, 93)
    assert lut_editor.ENTRY_WIDTH == lut_editor.ENTRY_HEIGHT == 12


def test_the_scale_method_is_a_static_and_the_module_says_what_it_started_at(reference):
    """`:106` is `private static String scaleMethod = choices[1]`, so a `Set...` on one image
    decides the next one's default for the life of the session."""
    assert ref(reference, "literal", "scaleMethod", ":106") == "Interpolation"
    assert lut_editor.default_scale_method() == lut_editor.CHOICES[1]
    assert "private static String scaleMethod" in java(LE_JAVA, 106, 106)


def test_the_grid_is_sixteen_by_sixteen_whatever_the_map_size_is(reference):
    """`rows` and `columns` are plain fields nothing writes, so a 40-entry map is still drawn
    on a 256-cell grid with the tail in light grey (`:450-452`)."""
    assert ref(reference, "literal", "preferredSize", ":136-138") == "192x192"
    assert lut_editor.preferred_size() == lut_editor.minimum_size() == (192, 192)
    panel = lut_editor.ColorPanel(sv.specimen("short"))
    assert panel.get_map_size() == 40
    assert (lut_editor.ROWS, lut_editor.COLUMNS) == (16, 16)
