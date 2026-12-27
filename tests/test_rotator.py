"""`ij.plugin.filter.Rotator` and `ImageProcessor.rotate` against ij1 1.54p.

THE EVIDENCE
============
`docs/wayfinder/rotator-reference.tsv` — ij1 answering for itself under `jjs` with no Fiji
running, built by `tools/rotator_reference.js` and diffed by `tools/rotator_survey.py
--compare`. This file asserts the committed table three ways: that it was taken from ij1 and
not from this desktop, that PyFiji reproduces every cell it can, and that the `.java` lines
the prose cites still say what the prose says.

THE ONE DECISION THIS FILE IS ABOUT
===================================
~~*"`Image ▸ Transform ▸ Rotate... ` is a **`NeedsMechanism`** row on
`GenericDialog.addSlider`, not a built one, and everything under the dialog is built and
measured anyway."*~~ — **the row runs since
[#545](https://github.com/aseeber/PyFiji/issues/545)**, which measured a `java.awt.Scrollbar`
and found it `50 x 17` whatever is done to it. `MUTANTS_WORTH` below is what each decision
under the dialog is worth in cells; a mutant that moves nothing is a decision nothing grades.

WHAT IS NOT TESTED HERE
=======================
~~*"The dialog. `showDialog:149` refuses, so the reference's `row` and `setup` groups are
recorded and not compared."*~~ — the refusal is gone since
[#545](https://github.com/aseeber/PyFiji/issues/545) and the 304 cells are **still gated**,
which is a shortfall that ticket declares rather than hides.

**It is not #548's shape and that is the finding.** There, `grid_survey.GATED` was six
field names in a dict and paying the mechanism was a deletion, so 810 cells compared with
nothing re-measured. Here `rotator_survey._drive_row` is a **stub** — `return {"outcome":
"OK", "gated": True}` — and the 304 cells need a driver *written*: `showDialog` run to
completion, `dialogItemChanged` fired, and the five statics read back, which is what
`tools/rotator_reference.js` does on ij1's side. So a gated population is not one kind of
debt: it can be a predicate that a landing retires for free, or a body nobody has
transcribed, and only reading the driver tells you which. The assertion below pins the
count in the direction that fails when somebody writes it.

And `Math.sin`'s last bit. `image_processor.rotate_trig` is the account; the survey proves
the divergence is the only cause by re-driving with ij1's measured sine, and
`test_the_only_divergence_is_one_ulp_of_the_sine` is that proof asserted.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import rotator_survey as sv

from pyfiji.ij1 import (
    executer,
    generic_dialog,
    image_plus,
    image_processor,
    roi as roi_module,
    rotator,
    shape_roi,
)

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
BYTE_JAVA = IJ1 / "process" / "ByteProcessor.java"
SHORT_JAVA = IJ1 / "process" / "ShortProcessor.java"
FLOAT_JAVA = IJ1 / "process" / "FloatProcessor.java"
COLOR_JAVA = IJ1 / "process" / "ColorProcessor.java"
IP_JAVA = IJ1 / "process" / "ImageProcessor.java"
GD_JAVA = IJ1 / "gui" / "GenericDialog.java"
IJ_JAVA = IJ1 / "IJ.java"
ROTATOR_JAVA = IJ1 / "plugin" / "filter" / "Rotator.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"

#: The label, **with its trailing space**. `IJ_Props.txt:197` is
#: `transform06="Rotate... ",ij.plugin.filter.Rotator`; `:85` is the *selection* rotator at
#: the same visible label without the space. (It said `:84` until
#: [#447](https://github.com/aseeber/PyFiji/issues/447), which found the row one line up while
#: reading the same file for `Translate...` — see
#: `tests/test_translator.py::test_the_overlay_and_roi_citations_name_the_methods_they_quote`.)
LABEL = "Rotate... "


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


# --------------------------------------------------------------- the table itself
def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """#89's rule, in #426's sharper form: the witness is the preference **key set**.

    A JVM that loaded `IJ_Prefs.txt` measured this machine's options and not ij1's defaults,
    and `ij.io.Opener`'s static initialiser is one `Opener` away from doing it.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["prefs.loaded"] == "false"
    assert env["ij.instance"] == "false"
    assert env["thread"] == "Run$_rotator"
    assert env["rows.threw"] == "0"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """1,516 cells over 460 cases, in eight groups. Derived from the file, not counted here.

    The number is asserted so that a re-measurement that quietly dropped a group fails in
    this file rather than being read as agreement by `--compare`.
    """
    assert len(reference) == int(env["rows"]) == 1516
    assert int(env["rows.ok"]) == 460
    groups = {}
    for row in reference:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"statics": 7, "slider": 68, "background": 138, "gather": 193,
                      "trig": 50, "rotate": 756, "row": 288, "setup": 16}


def test_the_recipe_still_makes_the_pixels_the_oracle_measured(reference):
    """The join. Both sides build from the recipe and `in_md5` is what says they agree."""
    for name in sv.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in reference if r["specimen"] == name} - {"-"}
        assert want == {sv.digest(sv.build(name))}, name


def test_every_cell_of_the_reference_agrees(reference):
    """`--compare` as an assertion. Exits 0, and the split is what it printed."""
    assert sv.compare() == 0


def test_the_only_divergence_is_one_ulp_of_the_sine(reference):
    """Every disagreeing cell is `Math.sin(-PI/4)`'s last bit, and nothing else is hiding.

    The two `trig` cells are the divergence itself, bounded at one ulp — the JLS's own
    allowance for `Math.sin`. The seven `rotate` cells are re-driven with the pair the `trig`
    group measured and must then agree **exactly**, which is what makes the allowance a proof
    rather than a tolerance: a second defect in the same case would survive the substitution.
    """
    measured = sv.trig_table(reference)
    soft = []
    for row in reference:
        answers = sv.case_answers(row)
        if answers.get("gated") or row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], sv.MISSING)
        if sv.agrees(sv.unescape(row["value"]), got):
            continue
        soft.append(row)
        ulps = sv._libm_ulps(row, got)
        assert ulps is not None or sv._explained_by_libm(row, measured), (
            f"{row['group']}/{row['specimen']}/{row['state']}/{row['field']}")
    assert len(soft) == 9
    assert {float(r["angle"]) for r in soft} == {45.0}


def test_the_gated_cells_are_the_dialog_and_only_the_dialog(reference):
    """304 cells are gated, and they are the `row` and `setup` groups.

    The number is the mechanism's price for this row, and it is asserted so that building the
    slider fails here — which is the direction that matters, because a mechanism that landed
    without anyone re-running this survey would leave 304 measured cells ungraded.
    """
    gated = [r for r in reference if sv.case_answers(r).get("gated")]
    assert len(gated) == 304
    assert {r["group"] for r in gated} == {"row", "setup"}


# --------------------------------------------------------------- ij1's own source
def test_the_full_turn_guard_is_on_two_of_the_four_classes():
    """`angle%360==0` returns early in `ByteProcessor` and `ColorProcessor` and nowhere else.

    An ij1 upgrade that added the line to the other two would fail here rather than leave
    `image_processor.rotate`'s first section describing a tree that had moved on.
    """
    assert "if (angle%360==0)" in java(BYTE_JAVA, 1054, 1057)
    assert "if (angle%360==0)" in java(COLOR_JAVA, 1037, 1040)
    assert "%360" not in java(SHORT_JAVA, 741, 762)
    assert "%360" not in java(FLOAT_JAVA, 666, 682)


def test_the_short_arm_is_the_one_that_does_not_give_its_bicubic_copy_a_background():
    """Three classes call `ip2.setBackgroundValue` and `ShortProcessor` does not."""
    assert "ip2.setBackgroundValue(getBackgroundValue())" in java(BYTE_JAVA, 1059, 1062)
    assert "ip2.setBackgroundValue(getBackgroundValue())" in java(FLOAT_JAVA, 683, 685)
    assert "setBackgroundValue" not in java(SHORT_JAVA, 743, 746)


def test_the_inverted_lut_line_is_below_the_bicubic_copy_and_not_above_it():
    """`:1066` writes `bgColor` **after** `:1060-1062` has already copied it into `ip2`.

    Line numbers, because the finding *is* the order: the bicubic arm's edges see 255 and the
    other two arms see 0, and nothing but the position of two statements says so.
    """
    body = java(BYTE_JAVA, 1054, 1070).split("\n")
    copy_at = next(i for i, l in enumerate(body) if "ip2.setBackgroundValue" in l)
    inverted_at = next(i for i, l in enumerate(body) if "isInvertedLut()" in l)
    assert copy_at < inverted_at


def test_the_float_processor_has_its_own_copy_of_the_bicubic_gather():
    """`FloatProcessor.java:1001-1016` is `ImageProcessor.java:2032-2047` with `get` -> `getf`.

    The whole of `image_processor._gather_samples`. Asserted as a *diff of two slices* rather
    than as a pair of greps, because the claim is that the two methods are otherwise
    identical — an upgrade that changed only the base would otherwise pass two greps and
    leave the port reading bit patterns again.
    """
    base = java(IP_JAVA, 2032, 2047).replace("ip2.get(u,v)", "SAMPLE")
    over = java(FLOAT_JAVA, 1001, 1016).replace("ip2.getf(u,v)", "SAMPLE")
    assert base.split() == over.split()
    assert "Float.floatToIntBits" in java(FLOAT_JAVA, 309, 311)


def test_the_slider_asks_what_the_row_called_its_field():
    """`GenericDialog.java:890-891` compares the caller's label against the literal `Angle:`.

    One customer in ij1's tree and it is this row (`Rotator.java:149`).
    """
    assert '"Angle:".equals(label)' in java(GD_JAVA, 889, 892)
    assert 'gd.addSlider("Angle:", -90, 90, angle, 0.1)' in java(ROTATOR_JAVA, 149, 149)


def test_only_the_zero_decimal_format_is_half_up():
    """`IJ.java:124` adjusts `df[0]` and no other, which is what `ij.d2s` now transcribes.

    This assertion exists because the docstring it corrects cited `:113-117` — seven lines
    short of the line that contradicted it — and a citation whose range stops early is a
    citation that reads as checked.
    """
    block = java(IJ_JAVA, 113, 124)
    assert "df[0].setRoundingMode(RoundingMode.HALF_UP);" in block
    assert block.count("setRoundingMode") == 1

    from pyfiji.ij1.ij import d2s
    assert d2s(2.5, 0) == "3"        # HALF_UP, measured
    assert d2s(-2.5, 0) == "-3"      # away from zero
    assert d2s(0.25, 1) == "0.2"     # df[1] keeps HALF_EVEN


def test_the_rgb_bicubic_arm_leaves_into_filter_rgb():
    """`ColorProcessor.java:1040-1043`, and `setRGB:578` is what forces the alpha byte."""
    assert "filterRGB(RGB_ROTATE, angle)" in java(COLOR_JAVA, 1040, 1043)
    assert "0xff000000 |" in java(COLOR_JAVA, 575, 579)
    assert "r.setBackgroundValue((bgColor&0xff0000)>>16)" in java(COLOR_JAVA, 713, 715)


def test_the_label_carries_a_trailing_space_and_the_selection_rotator_does_not():
    """`IJ_Props.txt` keeps two `Rotate...` rows apart with a character nobody can see."""
    with open(PROPS, encoding="utf-8", newline="") as _fh:
        props = _fh.read()
    assert 'transform06="Rotate... ",ij.plugin.filter.Rotator' in props
    assert 'selection16="Rotate...",ij.plugin.Selection("rotate")' in props
    assert LABEL in rotator.MENU_ROWS


# --------------------------------------------------------------- the row
def test_the_row_is_declared_as_a_command_and_not_as_a_gap():
    """`executer._register_module`'s invariant: no module declares a label in both.

    The polarity flipped with [#545](https://github.com/aseeber/PyFiji/issues/545), which
    built `GenericDialog.add_slider`. **The trailing space is what this asserts hardest**:
    a gap-to-row conversion rewrites the dictionary the label keys, and `"Rotate... "` and
    `"Rotate..."` are two menu rows in two submenus backed by two classes. A conversion
    that dropped the character would have registered `Edit > Selection`'s row against
    `ij.plugin.filter.Rotator` and collided with nothing, silently.
    """
    assert not hasattr(rotator, "MENU_GAPS")
    assert rotator.MENU_ROWS == {LABEL: ""}
    assert rotator.MENU_COMMAND is rotator.Rotator
    assert rotator.BUILT_LABELS == (LABEL,)


def test_the_row_no_longer_names_a_mechanism_and_the_queue_agrees():
    """The landing read from the queue's end, and from the retired name's.

    `GenericDialog.addSlider` was this row's mechanism from
    [#431](https://github.com/aseeber/PyFiji/issues/431) to #545, and it leaves
    `MECHANISM_NAMES` and `mechanism_reach.SITES` together — the two-way vocabulary check
    means a name can only leave both files or neither.

    Asserted in four places a stale claim would survive: the label is out of the live
    queue, the sentence object is gone from the dialog class, the name is out of the
    vocabulary, and **any live refusal that still spells `addSlider` says it is built**.

    That last clause is #549's rule as an assertion rather than as a habit, and it is
    deliberately *not* "no refusal mentions the method". Two sentences legitimately still
    do: `image_math`'s says `getGammaValue`'s slider lays out and the row stops three
    modules later, and `generic_dialog.TEXT_AREAS_ABSENT`'s neighbour does the same for its
    own peer. **A refusal naming a built thing is a false red only when it names it as the
    obstacle**, so what is checked is that every such sentence cites the ticket that built
    it — which is the cheapest available proxy for "this clause was re-read after the
    landing" and the one thing a sentence left stale cannot have.
    """
    import command_survey as cs

    live = cs.live_refusals()
    assert LABEL not in live, "the row runs"
    assert not hasattr(generic_dialog.GenericDialog, "SLIDER_ABSENT")
    assert "GenericDialog.addSlider" not in dict(cs.MECHANISM_NAMES)
    for label, sentence in sorted(live.items()):
        if "addSlider" not in sentence:
            continue
        assert "#545" in sentence, (
            f"{label}'s refusal still names addSlider as an obstacle", sentence)
        assert cs.mechanism_named(sentence) != "GenericDialog.addSlider"


def test_the_dialog_is_built_whole_and_the_slider_is_its_first_row():
    """~~*"Four statements of `showDialog` run and the fifth raises."*~~ — all of them run.

    Driven rather than read, which is `convolver.py`'s rule, and now driven **past** the
    statement this test used to stop at. `:149`'s slider, `:150`'s grid-lines field,
    `:151`'s interpolation choice and `:152`'s background checkbox all become cells, and
    the slider's is the nested `GridBagLayout` panel
    [#545](https://github.com/aseeber/PyFiji/issues/545) built.

    Driven under macro options so the method completes without a text measurer:
    `GenericDialog.show_dialog` returns at `:1509-1512` before `layout`, which is the arm
    every committed cell of this row was measured on (#502). The click arm wants
    `generic_dialog.measurer`, which `ui/` supplies and which the layout test below sets
    for itself.
    """
    from pyfiji.ij1 import macro

    imp = _image()
    r = rotator.Rotator()
    r.setup("", imp)
    macro.set_options("angle=30")
    try:
        r.show_dialog(imp, LABEL, None)
    finally:
        macro.set_options(None)
    assert r.gd is not None                      # `:148` ran
    assert r.pfr is None                         # `:139`, with the runner absent

    kinds = [c.kind for c in r.gd.cells]
    assert kinds[0] == "Label" and kinds[1] == "Panel", "the slider is label + panel"
    panel = r.gd.cells[1]
    assert panel.bag is True, "its own GridBagLayout, `:1003-1005`"
    assert [c.kind for c in panel.children] == ["Scrollbar", "TextField"]
    # the one statement in `addSlider` with a single customer in ij1's tree (`:890-891`)
    assert panel.children[1].text == "15.00", "`Angle:` buys a second decimal place"
    assert r.gd.slider_scales == [10.0] and r.gd.slider_digits == [2]


def test_a_macro_naming_no_interpolation_is_given_nearest_neighbour():
    """`showDialog:144-145` appends ` interpolation=None` — so a macro and a click differ.

    The static default is `BILINEAR` (`:24`) and this is the one statement that overrides it
    for an options string. Asserted through `Macro.setOptions`, which is where the rewriting
    lands, rather than through the return value it does not have.
    """
    from pyfiji.ij1 import macro

    imp = _image()
    r = rotator.Rotator()
    r.setup("", imp)
    macro.set_options("angle=30")
    try:
        r.show_dialog(imp, LABEL, None)
        # **Two spaces, and both are ij1's.** `Macro.setOptions` stores the string with a
        # trailing space, so `:145`'s `macroOptions+" interpolation=None"` concatenates onto
        # one — and the result goes back through `setOptions`, which adds another. Measured:
        # `rotator-reference.tsv`'s `row` group has this exact string.
        assert macro.get_options() == "angle=30  interpolation=None "
    finally:
        macro.set_options(None)


def test_the_pre_1_46_boolean_is_rewritten_to_bilinear():
    """`:142-143`, the other arm — and `replaceAll` replaces every occurrence."""
    from pyfiji.ij1 import macro

    imp = _image()
    r = rotator.Rotator()
    r.setup("", imp)
    macro.set_options("angle=30 interpolate")
    try:
        r.show_dialog(imp, LABEL, None)
        assert macro.get_options() == "angle=30 interpolation=Bilinear  "
    finally:
        macro.set_options(None)


def test_the_word_without_its_leading_space_matches_neither_branch():
    """`:142`'s `indexOf(" interpolate")` misses a string that **begins** `interpolate`.

    So `run("Rotate... ", "interpolate angle=12")` gets ` interpolation=None` appended and
    rotates with nearest neighbour while saying the opposite. Measured, because a reading of
    `:142-145` that dropped the leading space would have called this Bilinear.
    """
    from pyfiji.ij1 import macro

    imp = _image()
    r = rotator.Rotator()
    r.setup("", imp)
    macro.set_options("interpolate angle=12")
    try:
        r.show_dialog(imp, LABEL, None)
        assert macro.get_options() == "interpolate angle=12  interpolation=None "
    finally:
        macro.set_options(None)


def test_a_line_selection_is_not_a_selection_and_still_allows_enlarging():
    """`setup:33-34` nulls a line roi, which decides `canEnlarge` at `:43`.

    Three shapes and the middle one is the finding: a line across the whole image leaves
    *Enlarge image* offered, and a two-pixel rectangle in a corner takes it away.
    """
    from pyfiji.ij1 import roi as roi_module

    for shape, want in (("none", True), ("all", True), ("inner", False), ("line", True)):
        imp = _image()
        if shape == "all":
            imp.roi = roi_module.Roi(0, 0, imp.width, imp.height)
        elif shape == "inner":
            imp.roi = roi_module.Roi(3, 2, 6, 5)
        elif shape == "line":
            imp.roi = roi_module.Roi(0, 0, 5, 5, type=roi_module.LINE)
        r = rotator.Rotator()
        r.setup("", imp)
        assert r.can_enlarge is want, shape


def test_enlarge_canvas_sizes_image_via_ij_run():
    """`enlargeCanvas` now runs end-to-end via `IJ.run` (`B31-3`)."""
    from pyfiji.ij1 import image_plus, window_manager

    executer.register_menu_rows()
    imp = image_plus.ImagePlus("rot", np.zeros((10, 12), dtype=np.uint8))
    window_manager.WindowManager.add_image(imp)
    old_angle = rotator.ANGLE
    try:
        rotator._set_angle(30.0)
        r = rotator.Rotator()
        r.imp = imp
        r.enlarge_canvas()
        assert imp.width > 12 and imp.height > 10
    finally:
        rotator._set_angle(old_angle)
        window_manager.WindowManager.remove_image(imp)


def test_the_grid_lines_are_at_band_centres_and_the_division_is_float():
    """`drawGridLines(int)`, Rotator.java:113-136 — read off the Java rather than measured.

    `docs/wayfinder/rotator-reference.tsv` carries `gridLines` as a **field** on every drive
    and has no cell for the path this builds, because `run:76` calls it only on the preview
    pass. So the oracle here is the source: four `float` divisions, `2*lines` segments, the
    `ShapeRoi` box, and the two early returns.

    **The lines are at the centres of `lines` bands**, not at their edges — `xstart` is half
    a band in — which is the module's own finding and the thing a reader would get wrong.
    `24/4` gives `xinc 6` and `xstart 3`; `18/4` gives `yinc 4.5` and `ystart 2.25`, and that
    quarter-pixel is what the `float` division buys: `int/int` would have given `4`.
    """
    source = java(ROTATOR_JAVA, 113, 136)
    assert "float xinc = width/lines;" in source
    assert "float xstart = xinc/2f;" in source
    assert "roi.setStrokeWidth(0);" in source

    imp = image_plus.ImagePlus("b8", sv.build("b8"))
    assert (imp.width, imp.height) == (24, 18)
    r = rotator.Rotator()
    r.imp = imp

    # `:114-115` — a null overlay returns before anything is built.
    r.overlay = None
    assert r.draw_grid_lines(4) is None

    r.overlay = []
    r.draw_grid_lines(4)
    assert len(r.overlay) == 1
    grid_roi = r.overlay[0]
    assert grid_roi.name == rotator.GRID == "|GRID|"
    assert grid_roi.type == roi_module.COMPOSITE
    assert grid_roi.stroke_width == 0.0
    assert grid_roi.scale_stroke_width is False, "setStrokeWidth(0) sets no scale flag"
    assert grid_roi.bounds_rect() == (0, 0, 24, 18)
    segments = shape_roi.get_shape(grid_roi).segments
    assert len(segments) == 2 * 4 * 2, "a moveTo and a lineTo per line, in both axes"
    assert segments[0] == ("M", 3.0, 0.0) and segments[1] == ("L", 3.0, 18.0)
    assert segments[2] == ("M", 0.0, 2.25) and segments[3] == ("L", 24.0, 2.25)

    # `:116` removes every `|GRID|` before `:117`'s early return, so `lines=0` clears.
    r.draw_grid_lines(0)
    assert r.overlay == []


def test_set_n_passes_and_the_dead_field_are_both_transcribed():
    """`setNPasses` is empty in ij1 and `bitDepth` is written and never read."""
    r = rotator.Rotator()
    assert r.set_n_passes(3) is None
    imp = _image()
    r.setup("", imp)
    assert r.bit_depth == 8
    body = java(ROTATOR_JAVA, 28, 203)
    assert body.count("bitDepth") == 1        # the one write at `:31`


def _image():
    from pyfiji.ij1 import image_plus

    return image_plus.ImagePlus("b8", sv.build("b8"))


# --------------------------------------------------------------- the mutants
#: One deleted decision each, and the number of reference cells it moves. **Read off the
#: derivation below, not estimated** — `test_each_design_decision_moves_cells_and_this_is_how
#: _many` is what produces them, and a mutant worth 0 is a decision the reference does not
#: grade.
MUTANTS_WORTH = {
    "gather_reads_bits": 33,
    "bicubic_masks_instead_of_clamping": 53,
    "short_bicubic_edges_take_the_callers_background": 6,
    "byte_bicubic_edges_take_the_adjusted_background": 2,
    "full_turn_guard_on_all_four": 12,
    "signed_16_bit_background_unshifted": 32,
    "rgb_bicubic_alpha_not_forced": 22,
    "edge_test_is_strictly_less_than_zero": 60,
    "centre_is_the_rectangles_and_not_the_grids": 282,
    "bilinear_clamps_instead_of_masking": 0,
    "byte_background_unclamped": 10,
}


def _mutate(monkeypatch, name):
    """Delete one decision from `image_processor`, for the duration of one test."""
    ip = image_processor
    if name == "gather_reads_bits":
        # The inherited `ImageProcessor` gather, which reads `ip2.get` — bit patterns on a
        # FloatProcessor. What a transcription that never noticed `FloatProcessor.java:1001`
        # would have shipped.
        def samples(plane):
            if plane.image_type == ip.GRAY32:
                bits = plane.pixels.view(np.int32).astype(np.int64)
                return np.where(np.isnan(plane.pixels),
                                np.int64(0x7FC00000), bits).astype(np.float64)
            return plane.pixels.astype(np.float64)
        monkeypatch.setattr(ip, "_gather_samples", samples)
    elif name == "bicubic_masks_instead_of_clamping":
        def cast(plane, values):
            if plane.image_type == ip.GRAY32:
                return values.astype(np.float32).astype(np.float64)
            ceiling = 0xFF if plane.image_type in (ip.GRAY8, ip.COLOR_256) else 0xFFFF
            return np.trunc(values + 0.5).astype(np.int64) & ceiling
        monkeypatch.setattr(ip, "_rotate_bicubic_cast", cast)
    elif name == "short_bicubic_edges_take_the_callers_background":
        monkeypatch.setattr(ip, "_rotate_background_for_edges",
                            lambda plane, bg: ip.rotate_background_value(plane, bg))
    elif name == "byte_bicubic_edges_take_the_adjusted_background":
        original = ip._rotate_background_for_edges

        def edges(plane, bg):
            if plane.image_type in (ip.GRAY8, ip.COLOR_256):
                return ip.rotate_background_value(plane, bg)
            return original(plane, bg)
        monkeypatch.setattr(ip, "_rotate_background_for_edges", edges)
    elif name == "full_turn_guard_on_all_four":
        monkeypatch.setattr(ip, "_ROTATE_GUARDED",
                            (ip.GRAY8, ip.COLOR_256, ip.COLOR_RGB, ip.GRAY16, ip.GRAY32))
    elif name == "signed_16_bit_background_unshifted":
        monkeypatch.setattr(ip, "_rotate_fill", lambda plane, bg: bg)
    elif name == "rgb_bicubic_alpha_not_forced":
        monkeypatch.setattr(ip, "_RGB_BICUBIC_ALPHA", 0)
    elif name == "edge_test_is_strictly_less_than_zero":
        monkeypatch.setattr(ip, "_BICUBIC_EDGE_LOW", -1)
    elif name == "centre_is_the_rectangles_and_not_the_grids":
        monkeypatch.setattr(ip, "_ROTATE_CENTRE_OFFSET", 0)
    elif name == "bilinear_clamps_instead_of_masking":
        def cast(plane, values):
            if plane.image_type == ip.COLOR_RGB:
                return values.astype(np.int64)
            if plane.image_type == ip.GRAY32:
                return values.astype(np.float32).astype(np.float64)
            ceiling = 255 if plane.image_type in (ip.GRAY8, ip.COLOR_256) else 65535
            return np.clip(np.trunc(values + 0.5).astype(np.int64), 0, ceiling)
        monkeypatch.setattr(ip, "_rotate_bilinear_cast", cast)
    elif name == "byte_background_unclamped":
        original = ip.set_background_value

        def setter(plane, value):
            if plane.image_type in (ip.GRAY8, ip.COLOR_256, ip.GRAY16):
                return float(ip.float_int(value))
            return original(plane, value)
        monkeypatch.setattr(ip, "set_background_value", setter)
    else:
        raise AssertionError(name)


def _cells_moved(reference, measured) -> int:
    """Cells that disagree and are **not** the declared `Math.sin` divergence.

    The libm exemption is applied here too, so an unmutated run is 0 and every number in
    `MUTANTS_WORTH` is that mutant's own worth rather than that mutant's plus seven. The
    re-drive inside `_explained_by_libm` runs with the mutant still in place, so a mutant
    that happens to touch the 45-degree cases is still counted for them.
    """
    moved = 0
    for row in reference:
        if row["group"] in ("row", "setup", "trig", "statics", "slider"):
            continue
        answers = sv._drive(row)
        if answers.get("gated") or row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], sv.MISSING)
        if sv.agrees(sv.unescape(row["value"]), got):
            continue
        if sv._libm_ulps(row, got) is not None or sv._explained_by_libm(row, measured):
            continue
        moved += 1
    return moved


def test_the_unmutated_tree_moves_nothing(reference):
    """The baseline every number in `MUTANTS_WORTH` is measured against."""
    assert _cells_moved(reference, sv.trig_table(reference)) == 0


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_each_design_decision_moves_cells_and_this_is_how_many(name, reference,
                                                               monkeypatch):
    """Delete one decision, count the cells that move. The count is the decision's worth.

    **A mutant worth 0 is reported and not excused.** `bilinear_clamps_instead_of_masking` is
    the one here: a bilinear interpolation of in-range samples cannot leave the range, so
    ij1's mask and the clamp a reader would write agree on every cell this table has — which
    is exactly why `image_processor._rotate_bilinear_cast` is written as the cast ij1 wrote
    and not as the clamp that would have been safe.
    """
    measured = sv.trig_table(reference)
    sv._CASES.clear()
    _mutate(monkeypatch, name)
    try:
        moved = _cells_moved(reference, measured)
    finally:
        sv._CASES.clear()
    assert moved == MUTANTS_WORTH[name], f"{name} moved {moved}"
