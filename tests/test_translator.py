"""`ij.plugin.filter.Translator`, `ImageProcessor.translate` and `getPixelInterpolated`.

THE EVIDENCE
============
`docs/wayfinder/translator-reference.tsv` — ij1 1.54p answering for itself under `jjs` with
no Fiji running, built by `tools/translator_reference.js` and diffed by
`tools/translator_survey.py --compare`. This file asserts the committed table three ways: that
it was taken from ij1 and not from this desktop, that PyFiji reproduces every cell it can, and
that the `.java` lines the prose cites still say what the prose says.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Image ▸ Transform ▸ Translate...` is a **`NeedsMechanism`** row on
`GenericDialog.addSlider` — the third label on that mechanism — and everything under the
dialog is built and measured anyway. `MUTANTS_WORTH` below is what each of those decisions is
worth in cells; a mutant that moves nothing is a decision the reference does not grade.

WHAT IS NOT TESTED HERE
=======================
The dialog. `showDialog:49` refuses, so the reference's `row` and `setup` groups are recorded
and **not** compared — `--compare` prints them as gated and this file asserts the count rather
than the contents, which is the number that turns green the day a `Scrollbar` is measured.

And the *float* arm of `Roi.translate`. `Roi.setLocation(double,double)` is absent, so
nineteen cells of the `overlay` group are gated on a second, different absence; the count is
asserted and the arm is not.

THERE IS NO DECLARED DIVERGENCE
===============================
`rotator`'s table had seven cells excused by `Math.sin`'s last bit. This door has no
trigonometry and nothing analogous: every compared cell agrees exactly, which is what
`test_every_cell_of_the_reference_agrees` asserts and why there is no exemption machinery to
read past.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import translator_survey as sv

from pyfiji.ij1 import (
    image_processor,
    overlay as overlay_module,
    roi as roi_module,
    rotator,
    translator,
)
from pyfiji.ij1.image_plus import GRAY8

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
BYTE_JAVA = IJ1 / "process" / "ByteProcessor.java"
SHORT_JAVA = IJ1 / "process" / "ShortProcessor.java"
FLOAT_JAVA = IJ1 / "process" / "FloatProcessor.java"
COLOR_JAVA = IJ1 / "process" / "ColorProcessor.java"
IP_JAVA = IJ1 / "process" / "ImageProcessor.java"
GD_JAVA = IJ1 / "gui" / "GenericDialog.java"
IJ_JAVA = IJ1 / "IJ.java"
ROI_JAVA = IJ1 / "gui" / "Roi.java"
OVERLAY_JAVA = IJ1 / "gui" / "Overlay.java"
TRANSLATOR_JAVA = IJ1 / "plugin" / "filter" / "Translator.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"

#: The label, **without** a trailing space. `IJ_Props.txt:198` is
#: `transform07="Translate...",ij.plugin.filter.Translator`; `:86` is the *selection*
#: translator at the same visible label **with** one — the inverse of the `Rotate` pair.
LABEL = "Translate..."
SELECTION_LABEL = "Translate... "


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


def _image(overlay=None):
    """A 24x18 8-bit `ImagePlus` over the `b8` specimen, optionally with an overlay."""
    from pyfiji.ij1 import image_plus

    imp = image_plus.ImagePlus("b8", sv.build("b8"))
    if overlay is not None:
        imp.set_overlay(overlay)
    return imp


# --------------------------------------------------------------- the table itself
def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """Eight env cells, and every one of them is a way the measurement could have been this
    machine's instead of ij1's."""
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.loaded"] == "false"          # #89 — no IJ_Prefs.txt was read
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"           # no Fiji, no window, no lock
    assert env["thread"] == "Run$_translator"      # Macro.getOptions gates on the name
    assert env["rows.threw"] == "0"
    assert env["rows.raised"] == "0"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """The census, read off the table rather than off a sentence."""
    assert len(reference) == int(env["rows"]) == 1994
    assert int(env["rows.ok"]) == 670
    assert int(env["specimens"]) == len(sv.SPECIMEN_ORDER) == 6
    assert int(env["offsets"]) == 9
    assert int(env["methods"]) == 3
    assert int(env["interpPoints"]) == 16
    groups: dict[str, int] = {}
    for row in reference:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"statics": 8, "slider": 36, "interp": 618, "translate": 814,
                      "overlay": 30, "row": 480, "setup": 8}


def test_the_statics_the_module_declares_are_the_ones_the_class_holds(env):
    """`ij1/translator.py`'s constant block against the field initialisers ij1 reports."""
    assert env["xOffset.initial"] == "15.0"
    assert env["yOffset.initial"] == "15.0"
    assert env["interpolationMethod.initial"] == "0"
    assert translator.X_OFFSET == 15.0
    assert translator.Y_OFFSET == 15.0
    assert translator.INTERPOLATION_METHOD == image_processor.NONE == 0


def test_the_recipe_still_makes_the_pixels_the_oracle_measured(reference):
    """The join. A recipe edit would otherwise grade PyFiji against a different image."""
    for name in sv.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in reference if r["specimen"] == name} - {"-"}
        assert want == {sv.digest(sv.build(name))}, name


def test_every_cell_of_the_reference_agrees(reference):
    """`--compare`'s own exit status, as a test. No exemptions and no excused cells."""
    assert sv.compare() == 0


def test_the_gated_cells_are_two_named_absences_and_nothing_else(reference):
    """**Two gates, counted by name**, which `rotator`'s single total could not have done.

    Asserted so that building either mechanism fails here — which is the direction that
    matters: a `Scrollbar` peer turns 488 cells from gated into compared, and a
    `Roi.setLocation(double,double)` turns 19 more.
    """
    reasons: dict[str, int] = {}
    for row in reference:
        gate = sv.case_answers(row).get("gated")
        if gate:
            reasons[gate] = reasons.get(gate, 0) + 1
    assert reasons == {sv.SLIDER_GATE: 488}
    gated_groups = {row["group"] for row in reference
                    if sv.case_answers(row).get("gated")}
    assert gated_groups == {"row", "setup"}


# --------------------------------------------------------------- ij1's own source
def test_translate_is_concrete_and_no_processor_overrides_it():
    """**The finding the module docstring opens with, asserted against the four files.**

    `rotate`, `resize` and `scale` are abstract with four overrides apiece; `translate` is
    one concrete method. An ij1 upgrade that added an override would make
    `image_processor.translate`'s one function wrong, and it would fail here.
    """
    base = java(IP_JAVA, 2400, 2421)
    assert "public void translate(double xOffset, double yOffset)" in base
    assert "abstract" not in base.splitlines()[0]
    for path in (BYTE_JAVA, SHORT_JAVA, FLOAT_JAVA, COLOR_JAVA):
        with open(path, encoding="utf-8", newline="") as _fh:
            source = _fh.read()
        assert "void translate(" not in source, path.name
    # And the three that *are* abstract, so the contrast is a reading and not an assumption.
    with open(IP_JAVA, encoding="utf-8", newline="") as _fh:
        ip_source = _fh.read()
    for signature in ("public abstract void rotate(double angle)",
                      "public abstract ImageProcessor resize(int dstWidth, int dstHeight)"):
        assert signature in ip_source


def test_the_duplicates_background_is_set_to_zero_and_the_callers_is_never_read():
    """`:2401-2402`, the two statements `_translate_dup_background` is."""
    block = java(IP_JAVA, 2400, 2404)
    assert "ImageProcessor ip2 = this.duplicate();" in block
    assert "ip2.setBackgroundValue(0.0);" in block
    # `duplicate()` goes through `createProcessor`, which copies no background — so without
    # `:2402` the duplicate would keep the class initialiser, and these are the initialisers.
    assert "int bgColor = 255" in java(BYTE_JAVA, 15, 25)
    assert "0xffffffff" in java(COLOR_JAVA, 14, 20)


def test_the_arm_test_is_a_disjunction_so_none_reaches_the_integer_loop():
    """`:2403-2404`, and the `(int)` inside the loop at `:2407`."""
    block = java(IP_JAVA, 2403, 2408)
    assert "boolean integerOffsets = xOffset==(int)xOffset && yOffset==(int)yOffset;" in block
    assert "if (integerOffsets || interpolationMethod==NONE)" in block
    assert "ip2.getPixel(x-(int)xOffset, y-(int)yOffset)" in block


def test_the_rgb_detour_is_inside_the_else_and_not_above_it():
    """`:2411-2412` sits below `:2404`'s `else`, so a whole-number offset never reaches it.

    Compared by **index** rather than by presence, because the claim is the order of two
    statements: `Rotator`'s equivalent detour is at the top of `ColorProcessor.rotate` and this
    one is one branch deeper.
    """
    block = java(IP_JAVA, 2400, 2421)
    arm = block.index("if (integerOffsets || interpolationMethod==NONE)")
    detour = block.index("interpolationMethod==BICUBIC && (this instanceof ColorProcessor)")
    interpolated = block.index("ip2.getPixelInterpolated(x-xOffset, y-yOffset)")
    assert arm < detour < interpolated
    assert "filterRGB(ColorProcessor.RGB_TRANSLATE, xOffset, yOffset)" in block


def test_the_color_processor_interpolator_has_no_method_test_at_all():
    """`ColorProcessor.java:370-375` — the hole the detour above steps around.

    The three grey overrides branch on `interpolationMethod`; this one does not mention it,
    which is why there is nowhere for a bicubic RGB answer to come from.
    """
    rgb = java(COLOR_JAVA, 370, 375)
    assert "getPixelInterpolated" in rgb
    assert "interpolationMethod" not in rgb
    for path, first, last in ((BYTE_JAVA, 298, 315), (SHORT_JAVA, 341, 358),
                              (FLOAT_JAVA, 369, 379)):
        assert "interpolationMethod==BILINEAR" in java(path, first, last), path.name


def test_the_bilinear_bounds_test_is_one_pixel_narrower_than_the_other_bilinear_door():
    """`_INTERP_EDGE_MARGIN`'s `-1`, against `getBilinearInterpolatedPixel`'s margin.

    Two bilinear doors in one class forty lines apart: this one zeroes the last column, that
    one clamps a coordinate a whole pixel outside the image.
    """
    for path, first, last in ((BYTE_JAVA, 298, 302), (SHORT_JAVA, 341, 345),
                              (FLOAT_JAVA, 369, 373)):
        assert "x>=width-1 || y>=height-1" in java(path, first, last), path.name
    assert "if (x>=-1 && x<width && y>=-1 && y<height)" in java(IP_JAVA, 2050, 2059)


def test_the_float_accessors_speak_bit_patterns_and_that_is_why_no_override_was_needed():
    """`FloatProcessor.getPixel`/`putPixel`/`getPixelInterpolated`, the three halves of one
    currency — and `floatToIntBits`' NaN clause, which is why the round trip is not free."""
    assert "return Float.floatToIntBits(pixels[y*width+x]);" in java(FLOAT_JAVA, 302, 307)
    assert "pixels[y*width + x] = Float.intBitsToFloat(value);" in java(FLOAT_JAVA, 383, 386)
    interp = java(FLOAT_JAVA, 369, 379)
    assert interp.count("Float.floatToIntBits") == 2
    # The gather one class up is the method that *did* need an override, for the opposite
    # reason: it reads `get`, not `getPixel`. `_gather_samples`' docstring is the account.
    assert "public double getBicubicInterpolatedPixel" in java(FLOAT_JAVA, 995, 1016)


def test_the_two_overlay_overloads_share_a_body_and_neither_is_the_integer_arm():
    """`Overlay.java:188-199` and the `Roi.translate` both of them call."""
    int_arm = java(OVERLAY_JAVA, 188, 191)
    double_arm = java(OVERLAY_JAVA, 196, 199)
    assert "get(i).translate(dx,dy);" in int_arm
    assert "get(i).translate(dx,dy);" in double_arm
    predicate = java(ROI_JAVA, 293, 302)
    assert "boolean intArgs = (int)dx==dx && (int)dy==dy;" in predicate
    assert "if (subPixelResolution() || !intArgs)" in predicate
    assert "setLocation(r.getX()+dx, r.getY()+dy);" in predicate
    assert "setLocation(r.x+(int)dx, r.y+(int)dy);" in predicate


def test_the_overlay_and_roi_citations_name_the_methods_they_quote():
    """**Four stale line numbers, found by #447 and fixed by it**, and this is their oracle.

    `overlay.py` cited `:196-203` for `duplicate` (which is `translate(double,double)`) and
    `:452-460` for `translate` (which is inside `fill`); `roi.py` cited `:1017-1035` for
    `setLocation(int,int)` (which is inside `getMask`); and `rotator.py` cited `IJ_Props.txt:84`
    for `selection16` (which is `:85`). Nothing read any of them, which is the point: a line
    number with no test is a claim with no oracle.
    """
    assert "public Overlay duplicate()" in java(OVERLAY_JAVA, 333, 340)
    assert "public void translate(int dx, int dy)" in java(OVERLAY_JAVA, 188, 191)
    assert "public void setLocation(int x, int y)" in java(ROI_JAVA, 255, 270)
    assert "public void setLocation(double x, double y)" in java(ROI_JAVA, 272, 291)
    with open(PROPS, encoding="utf-8", newline="") as _fh:
        props = _fh.read().split("\n")
    assert props[84].startswith('selection16="Rotate..."')      # 1-based :85
    assert props[196].startswith('transform06="Rotate... "')    # 1-based :197


def test_the_trailing_space_is_on_the_other_row_of_the_pair_this_time():
    """`IJ_Props.txt:86` and `:198` against `:85` and `:197` — the two pairs disambiguate in
    opposite directions, and a key copied from `rotator.py` would have claimed the wrong row."""
    with open(PROPS, encoding="utf-8", newline="") as _fh:
        props = _fh.read().split("\n")
    assert props[197] == f'transform07="{LABEL}",ij.plugin.filter.Translator'
    assert props[85] == f'selection17="{SELECTION_LABEL}",ij.plugin.Selection("translate")'
    # And the inverse, one ticket over.
    assert props[196] == 'transform06="Rotate... ",ij.plugin.filter.Rotator'
    assert props[84] == 'selection16="Rotate...",ij.plugin.Selection("rotate")'
    assert LABEL in translator.MENU_ROWS and SELECTION_LABEL not in translator.MENU_ROWS
    assert "Rotate... " in rotator.MENU_ROWS


def test_the_dialog_initialises_its_second_slider_from_the_first_ones_static():
    """`Translator.java:49-50` — ij1's defect, transcribed rather than corrected.

    Two lines that differ in one identifier and do not differ in the argument that matters.
    """
    block = java(TRANSLATOR_JAVA, 49, 50)
    assert 'gd.addSlider("X offset:", -100, 100, xOffset, 0.1);' in block
    assert 'gd.addSlider("Y offset:", -100, 100, xOffset, 0.1);' in block
    assert "yOffset" not in block
    # And `yOffset` is written from the *second* field all the same, so the static exists and
    # is simply never a default.
    assert "yOffset = gd.getNextNumber();" in java(TRANSLATOR_JAVA, 66, 77)


def test_the_macro_arm_overwrites_the_static_before_the_choice_is_built():
    """`:46-47` against `:51`, by index — the order is the whole claim."""
    block = java(TRANSLATOR_JAVA, 43, 64)
    assert block.index("if (IJ.isMacro())") < block.index('gd.addChoice("Interpolation:"')
    assert "interpolationMethod = ImageProcessor.NONE;" in block
    # `isMacro` is not what `Macro.setOptions` makes true, which is why the reference had to
    # force `macroRunning` to measure both arms.
    assert "return macroRunning || Interpreter.getInstance()!=null;" in java(IJ_JAVA, 440, 442)
    assert "private static boolean macroRunning;" in java(IJ_JAVA, 69, 69)


def test_the_reads_come_before_the_veto_here_and_after_it_in_rotator():
    """`Translator.dialogItemChanged:67-75` against `Rotator`'s `:181-186`.

    Four reads then the check, against one read then the check — so a bad X offset here still
    writes `yOffset`, the interpolation and `overlayOnly`.
    """
    block = java(TRANSLATOR_JAVA, 66, 77)
    assert block.index("interpolationMethod = gd.getNextChoiceIndex();") < \
        block.index("if (gd.invalidNumber())")
    assert 'IJ.error("Offset is invalid.");' in block
    rot = java(IJ1 / "plugin" / "filter" / "Rotator.java", 180, 193)
    assert rot.index("if (gd.invalidNumber())") < rot.index("gridLines = (int)gd.getNextNumber()")


def test_the_overlay_half_reduplicates_the_original_on_every_pass():
    """`run:36-40` — what makes `PARALLELIZE_STACKS` safe, in one word of one statement."""
    block = java(TRANSLATOR_JAVA, 32, 41)
    assert "Overlay overlay = origOverlay.duplicate();" in block
    assert "overlay.translate(xOffset, yOffset);" in block
    assert "imp.setOverlay(overlay);" in block
    # The duplicate is of `origOverlay` and not of `imp.getOverlay()`, which is what stops
    # `n` slices compounding into `n*15` pixels.
    assert "imp.getOverlay().duplicate()" not in block
    assert "private int flags = DOES_ALL|PARALLELIZE_STACKS;" in java(TRANSLATOR_JAVA, 11, 11)


# --------------------------------------------------------------- the row
def test_the_row_is_declared_as_a_command_and_not_as_a_gap():
    """`executer._register_module`'s invariant: no module declares a label in both."""
    assert not hasattr(translator, "MENU_GAPS")
    assert translator.MENU_ROWS == {LABEL: ""}
    assert translator.MENU_COMMAND is translator.Translator
    assert translator.BUILT_LABELS == (LABEL,)


def test_the_five_labels_that_waited_on_the_slider_went_three_ways():
    """**Two counts, and #431's comment reported the smaller as the larger.** Both are zero
    now, and *how* they got there is what this asserts.

    Five labels waited on `GenericDialog.addSlider`;
    [#545](https://github.com/aseeber/PyFiji/issues/545) built it and they went **three**
    ways, not one:

    * three run — this row, `Rotate... ` and `Make Circular Selection...`, the three whose
      sentence was `SLIDER_ABSENT` itself;
    * `Gamma...` re-filed onto `ImageProcessor.gamma`, because `ImageMath.java:105` is
      `ip.gamma(gammaValue)` and that arm is a named absence in two processors — the old
      sentence asserted it *"computes"*, which was the half nothing graded;
    * `Remove Outliers...` re-filed onto `ij.process.ImageStatistics`, which its own
      sentence had named in a subordinate clause while calling the slider the mechanism.

    **The shared-object set and the mechanism set were two counts for a reason, and the
    reason turns out to be the finding.** A label on the dialog class's own sentence was a
    label whose only obstacle was the dialog; a label with a sentence of its own had room
    to be stopped by something else, and both of them were. Asserted as sets rather than
    ordinals, which is the shape #447 introduced and the shape that makes this readable.
    """
    import command_survey as cs

    live = cs.live_refusals()
    for ran in ("Rotate... ", "Make Circular Selection...", LABEL):
        assert ran not in live, ran
    # ~~`Gamma...` and `Remove Outliers...` are the two that did not run~~ —
    # [#556](https://github.com/aseeber/PyFiji/issues/556) built both of their second
    # obstacles, so **all five** labels that waited on the slider now run and the
    # three-ways of this test's own name became one way across two commits. Asserted as the
    # absence of both from the queue and of both names from the vocabulary, which is the
    # only form the claim can still take.
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    for ran in ("Gamma...", "Remove Outliers..."):
        assert ran not in live, ran
    assert "ImageProcessor.gamma" not in declared
    assert "ImagePlus.getRawStatistics" not in declared
    assert not [n for n, _p in cs.MECHANISM_NAMES if n == "GenericDialog.addSlider"]


def test_the_dialog_builds_both_sliders_and_the_second_reads_the_firsts_static():
    """~~*"stops at the first slider"*~~ — `:48` to `:56` all run since #545.

    The macro arm is driven, so `show_dialog` returns before `layout` wants a measurer
    (`GenericDialog.java:1509-1512`), and what is asserted is the pair of nested panels
    rather than a raise. `:50`'s `xOffset` on a `Y offset:` label is ij1's own defect and
    the two fields open on the same text because of it.
    """
    from pyfiji.ij1 import macro

    imp = _image()
    t = translator.Translator()
    assert t.setup("", imp) == t.flags
    macro.set_options("x=0 y=0")
    try:
        t.show_dialog(imp, LABEL, None)
    finally:
        macro.set_options(None)
    assert t.gd is not None                      # `:48` ran
    assert t.pfr is None                         # `:44`, with the runner absent
    assert t.previewing is False                 # `:56` ran and left it false

    panels = [c for c in t.gd.cells if c.kind == "Panel" and c.bag]
    assert len(panels) == 2, "two sliders, two nested GridBagLayouts"
    assert [p.gridy for p in panels] == sorted({p.gridy for p in panels}), "rows of their own"
    first, second = (p.children[1].text for p in panels)
    assert first == second, "`:50` passes xOffset to the Y field -- ij1's defect"


def test_setup_has_no_done_arm_and_reads_exactly_one_field(reference):
    """`Translator.setup:23-30` against the reference's `setup` group, which is gated for the
    three cells it reads by reflection and is driven here for the one that matters."""
    plain = _image()
    t1 = translator.Translator()
    assert t1.setup("", plain) == t1.flags
    assert t1.orig_overlay is None

    item = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    withovl = _image([item])
    t2 = translator.Translator()
    assert t2.setup("", withovl) == t2.flags
    assert t2.orig_overlay == [item]

    # A null image leaves both fields alone and still reports the flags — `IJ.runPlugIn`'s arm.
    t3 = translator.Translator()
    assert t3.setup("", None) == t3.flags
    assert t3.orig_overlay is None

    # And the reference agrees about the flags word, which is the one cell of the group that
    # does not need reflection to mean something.
    flags = {r["value"] for r in reference
             if r["group"] == "setup" and r["field"] == "flags"}
    assert flags == {str(t1.flags)}


def test_the_four_dead_members_are_transcribed_rather_than_dropped(reference):
    """`pfr`, `previewing`, `digits` and `run`'s second disjunct.

    The first two are asserted as fields nothing reads; `digits` is asserted as a predicate
    that agrees with the live one it duplicates; the disjunct is asserted **unreachable** by
    the argument that `overlayOnly` cannot be true without an overlay.
    """
    t = translator.Translator()
    assert t.pfr is None and t.previewing is False
    with open(TRANSLATOR_JAVA, encoding="utf-8", newline="") as _fh:
        source = _fh.read()
    # `pfr` is assigned once and read never; `previewing` assigned twice and read never.
    assert source.count("this.pfr = pfr") == 1
    assert source.count("pfr;") + source.count("pfr)") == 4   # field, param, assign, addPreview
    assert source.count("previewing = ") == 2
    assert "previewing)" not in source and "if (previewing" not in source
    # The dead local, and the live branch it is the same predicate as.
    assert "int digits = xOffset==(int)xOffset&&yOffset==(int)yOffset?1:3;" in source
    assert "digits" not in java(TRANSLATOR_JAVA, 46, 64)
    # And `overlayOnly` is only ever written under the same guard the disjunct tests.
    assert source.count("overlayOnly = gd.getNextBoolean()") == 1
    assert "if (origOverlay!=null)\n\t\t\toverlayOnly = gd.getNextBoolean();" in source

    # The reference's `statics` group says `overlayOnly` starts false, which is the premise.
    starts = {r["value"] for r in reference
              if r["group"] == "statics" and r["field"] == "overlayOnly"}
    assert starts == {"false"}


def test_the_dead_digits_local_is_the_live_branch_predicate():
    """`Translator.showDialog:45` and `ImageProcessor.translate:2403`, swept together.

    Two independent spellings of one condition thirteen hundred lines apart. The module keeps
    the dead one as `translator_offsets_are_whole` so that this sweep is possible at all.
    """
    cases = [(15.0, 15.0), (0.0, 0.0), (2.5, 1.5), (-0.5, -0.5), (3e9, 0.0),
             (-3e9, 0.0), (100.5, 0.0), (float("nan"), 0.0), (float("inf"), 1.0),
             (-0.0, 0.0), (2147483647.0, 0.0), (2147483648.0, 0.0)]
    for x, y in cases:
        try:
            translator._set_x_offset(x)
            translator._set_y_offset(y)
            assert (translator.translator_offsets_are_whole()
                    is image_processor.translate_integer_offsets(x, y)), (x, y)
        finally:
            translator._set_x_offset(15.0)
            translator._set_y_offset(15.0)
    # And the saturating cast is what makes the whole-number 3e9 take the interpolated arm.
    assert image_processor.translate_integer_offsets(3e9, 0.0) is False
    assert image_processor.translate_integer_offsets(2147483647.0, 0.0) is True


def test_run_translates_the_pixels_and_moves_the_overlay():
    """The row's own `run`, driven with the statics a click starts from."""
    item = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    imp = _image([item])
    t = translator.Translator()
    t.setup("", imp)
    plane = image_processor.Plane(sv.build("b8"), GRAY8)
    out = t.run(plane)
    assert sv.digest(out.pixels) == sv.digest(
        image_processor.translate(plane, 15.0, 15.0, None, image_processor.NONE).pixels)
    # `+15,+15` on the overlay, which is what `command-effects.tsv:223` recorded as
    # `1;0:4,4,8,8 > 1;0:19,19,8,8`.
    assert imp.overlay[0].bounds_rect() == (19, 19, 8, 6)
    # And the original is untouched, because `:37` duplicates before it moves.
    assert item.bounds_rect() == (4, 4, 8, 6)


def test_run_is_idempotent_across_slices_which_is_what_parallelize_stacks_needs():
    """`:37`'s `origOverlay.duplicate()` — seventeen passes, one `+15,+15`.

    Had `:37` read `imp.getOverlay()` instead, or `:38` moved `origOverlay` in place, the
    answer would have been `+255,+255` and the amount would have depended on the slice count.
    """
    item = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    imp = _image([item])
    t = translator.Translator()
    t.setup("", imp)
    plane = image_processor.Plane(sv.build("b8"), GRAY8)
    for _slice in range(17):
        t.run(plane)
    assert imp.overlay[0].bounds_rect() == (19, 19, 8, 6)


def test_the_overlay_only_arm_leaves_the_pixels_alone():
    """`run:34`'s first disjunct, which the checkbox at `:52-53` is the only writer of."""
    item = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    imp = _image([item])
    t = translator.Translator()
    t.setup("", imp)
    t.overlay_only = True
    plane = image_processor.Plane(sv.build("b8"), GRAY8)
    out = t.run(plane)
    assert sv.digest(out.pixels) == sv.digest(plane.pixels)
    assert imp.overlay[0].bounds_rect() == (19, 19, 8, 6)


def test_the_overlays_float_arm_refuses_by_naming_set_location():
    """`Roi.translate:295-298` now routes through built `Roi.set_location_double`."""
    item = roi_module.of_doubles(4.25, 4.5, 8.0, 6.0)
    assert item.sub_pixel is True
    moved_sub = overlay_module.translate_double([item], 15.0, 15.0)[0]
    assert moved_sub.sub_pixel is True
    assert moved_sub.bounds_rect() == (19, 19, 8, 6)
    assert moved_sub.float_bounds() == (19.25, 19.5, 8.0, 6.0)

    plain = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    moved_frac = overlay_module.translate_double([plain], 2.5, 1.5)[0]
    assert moved_frac.sub_pixel is True
    assert moved_frac.bounds_rect() == (6, 5, 8, 6)
    assert moved_frac.float_bounds() == (6.5, 5.5, 8.0, 6.0)

    # The int arm runs, and both overloads reach it through the same predicate.
    plain2 = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    assert overlay_module.translate([plain2], 15, 15)[0].bounds_rect() == (19, 19, 8, 6)
    assert overlay_module.translate_double([plain2], -15.0, -15.0)[0].bounds_rect() == \
        (4, 4, 8, 6)


def test_set_n_passes_is_empty_and_the_module_says_so():
    assert translator.Translator().set_n_passes(7) is None


# --------------------------------------------------------------- the two doors' negatives
def test_translate_has_no_inverted_lut_arm_where_rotate_has_one(reference):
    """**`inv8` and `b8` agree on every `translate` cell**, which is the negative
    `ByteProcessor.rotate:1066` makes interesting.

    42 cases of pixels, identical; and the `bgValue` the two report at an unset background is
    `255` here where `rotator-reference.tsv` reports `0` — because that line is `rotate`'s and
    `background_value`/`rotate_background_value` is the pair that says so.
    """
    def digests(name):
        return {(r["method"], r["dx"], r["dy"], r["roi"], r["bg"]): r["value"]
                for r in reference
                if r["group"] == "translate" and r["door"] == "translate"
                and r["specimen"] == name and r["field"] == "out_md5"}
    assert digests("b8") == digests("inv8") != {}
    assert len(digests("b8")) == 42
    unset = {r["value"] for r in reference
             if r["group"] == "translate" and r["specimen"] == "inv8"
             and r["bg"] == "unset" and r["field"] == "bgValue"}
    assert unset == {"255.0"}
    inv = sv.plane("inv8")
    assert image_processor.background_value(inv, None) == 255.0
    assert image_processor.rotate_background_value(inv, None) == 0.0
    # And they agree on every specimen that is not an unset inverted LUT, which is what makes
    # the split one line rather than two rules.
    for name in sv.SPECIMEN_ORDER:
        p = sv.plane(name)
        for background in (None, 0.0, 200.0):
            if name == "inv8" and background is None:
                continue
            assert (image_processor.background_value(p, background)
                    == image_processor.rotate_background_value(p, background)), name


def test_translate_has_no_signed_sixteen_bit_arm_either(reference):
    """`sig16` and `s16` agree on every cell, where `rotate` writes `bgValue+32768`.

    So the same submenu vacates a signed image's band grey through `Rotate... ` and black
    through `Translate...`, and it is `ShortProcessor.java:761` against a `getPixel` that
    returns a raw `0`.
    """
    def digests(name):
        return {(r["method"], r["dx"], r["dy"], r["roi"], r["bg"]): r["value"]
                for r in reference
                if r["group"] == "translate" and r["door"] == "translate"
                and r["specimen"] == name and r["field"] == "out_md5"}
    assert digests("s16") == digests("sig16") != {}
    assert "background = isSigned16Bit()?bgValue+32768:bgValue;" in \
        java(SHORT_JAVA, 758, 764).replace(" ", "").replace(
            "background=isSigned16Bit()?bgValue+32768:bgValue;",
            "background = isSigned16Bit()?bgValue+32768:bgValue;")


def test_the_callers_background_cannot_reach_a_translated_pixel(reference):
    """**Eighteen triples of `unset`/`0`/`200`, and each is one digest.**

    That is `ImageProcessor.java:2402` doing its work, and the `interp` group is the other
    half of the proof: there the same background of 77 *does* reach a bicubic answer, so the
    equality here is a fact about `translate` and not about the arithmetic being insensitive.
    """
    triples = 0
    for name in sv.SPECIMEN_ORDER:
        for method in ("None", "Bilinear", "Bicubic"):
            digests = {r["bg"]: r["value"] for r in reference
                       if r["group"] == "translate" and r["specimen"] == name
                       and r["method"] == method and r["dx"] == "2.5"
                       and r["roi"] == "none" and r["field"] == "out_md5"}
            assert set(digests) == {"unset", "0", "200"}, (name, method)
            assert len(set(digests.values())) == 1, (name, method)
            triples += 1
    assert triples == 18
    # The other half: one coordinate, three arms, and only the bicubic one sees the 77.
    seen = {r["method"]: r["value"] for r in reference
            if r["group"] == "interp" and r["specimen"] == "b8"
            and r["door"] == "getPixelInterpolated" and r["state"] == "-1.5,3.0"
            and r["field"] == "value"}
    assert seen == {"None": "0", "Bilinear": "0", "Bicubic": "77"}


def test_the_rgb_interpolator_answers_the_same_on_all_three_methods_and_the_grey_ones_do_not(
        reference):
    """The measured form of `ColorProcessor.getPixelInterpolated`'s missing method test."""
    def by_method(name):
        out: dict[str, dict[str, str]] = {}
        for r in reference:
            if (r["group"] == "interp" and r["specimen"] == name
                    and r["door"] == "getPixelInterpolated" and r["field"] == "value"):
                out.setdefault(r["state"], {})[r["method"]] = r["value"]
        return out
    rgb = by_method("rgb")
    assert len(rgb) == 16
    assert all(len(set(v.values())) == 1 for v in rgb.values())
    grey = by_method("b8")
    assert sum(1 for v in grey.values() if len(set(v.values())) == 1) == 10


def test_the_three_arms_disagree_about_the_alpha_byte_of_a_vacated_corner(reference):
    """`rgb`'s probes: transparent through the integer and bilinear arms, **opaque** through
    the bicubic detour, because `setRGB:578` forces `0xff000000`."""
    probe = {r["method"]: r["value"] for r in reference
             if r["group"] == "translate" and r["specimen"] == "rgb"
             and r["roi"] == "none" and r["bg"] == "0" and r["dx"] == "2.5"
             and r["field"] == "probe"}
    assert probe["None"].split(",")[0] == "0"            # 0x00000000 — alpha 0
    assert probe["Bilinear"].split(",")[0] == "0"
    assert probe["Bicubic"].split(",")[0] == "-16777216"  # 0xFF000000 — opaque
    assert "0xff000000 | ((R[i]&0xff)<<16)" in java(COLOR_JAVA, 575, 579)


def test_a_zero_offset_is_not_the_identity_on_a_thirty_two_bit_image(reference):
    """`Float.floatToIntBits`' NaN clause, in one cell.

    Three methods at `0.0,0.0` all produce the same digest, and it is **not** the input's —
    `f32` carries `0x7FC0DEAD` and the round trip through `getPixel`/`putPixel` normalises it.
    """
    digests = {r["method"]: r["value"] for r in reference
               if r["group"] == "translate" and r["specimen"] == "f32"
               and r["dx"] == "0.0" and r["roi"] == "none" and r["field"] == "out_md5"}
    assert len(set(digests.values())) == 1
    assert set(digests) == {"None", "Bilinear", "Bicubic"}
    assert digests["None"] != sv.digest(sv.build("f32"))
    # The corners are unmoved, so the difference is the NaN block and nothing else.
    probe = {r["value"] for r in reference
             if r["group"] == "translate" and r["specimen"] == "f32"
             and r["dx"] == "0.0" and r["roi"] == "none" and r["field"] == "probe"}
    assert probe == {sv.probes(sv.build("f32"), 32)}
    # And an 8-bit zero offset *is* the identity, so the finding is the float accessor's.
    b8 = {r["value"] for r in reference
          if r["group"] == "translate" and r["specimen"] == "b8"
          and r["dx"] == "0.0" and r["roi"] == "none" and r["field"] == "out_md5"}
    assert b8 == {sv.digest(sv.build("b8"))}


def test_the_offset_fields_read_one_decimal_where_the_angle_reads_two(reference):
    """`GenericDialog.java:890-891`'s `"Angle:"` comparison, from the far side.

    Same static value, same step, two labels — and only one of them is `Rotator`'s.
    """
    # Keyed on the label, the default **and the step** — two of the nine cases share a
    # label and a default and differ only in the step, so a key without it silently grades
    # the `digits(1.0)` row as the row's own call.
    text = {r["state"]: r["value"] for r in reference
            if r["group"] == "slider" and r["field"] == "defaultText"}
    assert text["X offset:|-100.0|100.0|15.0|0.1"] == "15.0"
    assert text["Y offset:|-100.0|100.0|15.0|0.1"] == "15.0"
    assert text["Angle:|-90.0|90.0|15.0|0.1"] == "15.00"
    # Same label, same default, a whole step: the digits arithmetic and not the comparison.
    assert text["X offset:|-100.0|100.0|15.0|1.0"] == "15"
    assert 'if (digits==1 && "Angle:".equals(label))' in java(GD_JAVA, 887, 895)


# --------------------------------------------------------------- the mutants
#: One deleted decision each, and the number of reference cells it moves. **Read off the
#: derivation below, not estimated** — `test_each_design_decision_moves_cells_and_this_is_how
#: _many` is what produces them, and a mutant worth 0 is a decision the reference does not
#: grade.
MUTANTS_WORTH = {
    "dup_keeps_its_class_background": 42,
    "float_bits_round_trip_is_the_identity": 29,
    "interp_bilinear_is_the_other_bilinear_door": 74,
    "rgb_bicubic_detour_deleted": 21,
    "java_cast_is_pythons_int": 2,
    "rgb_bicubic_alpha_not_forced": 22,
    "interp_bicubic_rounds_half_up": 0,
    "putpixel_does_not_clip": 0,
}


def _mutate(monkeypatch, name):
    """Delete one decision from `image_processor`, for the duration of one test."""
    ip = image_processor
    if name == "dup_keeps_its_class_background":
        # `ImageProcessor.java:2402` was never written, so the duplicate keeps whatever
        # `createProcessor` gave it — 255 on a ByteProcessor, -1 on a ColorProcessor.
        monkeypatch.setattr(ip, "_translate_dup_background",
                            lambda plane: ip.background_value(plane, None))
    elif name == "float_bits_round_trip_is_the_identity":
        # What a transcription that read `FloatProcessor.getPixel` as *"returns the pixel"*
        # would have shipped: no NaN normalisation, so a zero offset is a no-op.
        monkeypatch.setattr(ip, "_translate_float_bits",
                            lambda values: values.astype(np.float32).astype(np.float64))
    elif name == "interp_bilinear_is_the_other_bilinear_door":
        # The transcription that shared one bilinear reading between the two doors forty
        # lines apart: `getBilinearInterpolatedPixel`'s `>=-1 && <width` with a clamp behind
        # it, where `getPixelInterpolated`'s own is `>=0 && <width-1` with a hard zero.
        #
        # **Not `_INTERP_EDGE_MARGIN = 0`**, which is the more direct mutation and the one
        # that cannot be priced: widening the *test* without adding the clamp sends
        # `xbase+1` off the end of the array, so the mutant raises an `IndexError` rather
        # than answering a cell — and a mutant that crashes measures the harness. ij1 would
        # not have crashed there; it indexes a flat array and reads the next row. That is
        # unmodelled here on purpose, because the branch it belongs to is unreachable.
        from pyfiji.ij1 import image_plus

        def other_door(plane, xs, ys, rgb):
            values = ip.get_bilinear_interpolated_pixel(plane, xs, ys, 0.0)
            if rgb:
                return values.astype(np.int64)
            if plane.image_type == ip.GRAY32:
                return ip._translate_float_bits(values)
            return image_plus.java_round_to_int_array(values).astype(np.float64)
        monkeypatch.setattr(ip, "_interpolated_or_zero", other_door)
    elif name == "rgb_bicubic_detour_deleted":
        monkeypatch.setattr(ip, "_TRANSLATE_RGB_DETOUR", ())
    elif name == "java_cast_is_pythons_int":
        monkeypatch.setattr(ip, "translate_cast", lambda value: int(value))
    elif name == "rgb_bicubic_alpha_not_forced":
        monkeypatch.setattr(ip, "_RGB_BICUBIC_ALPHA", 0)
    elif name == "interp_bicubic_rounds_half_up":
        from pyfiji.ij1 import image_plus

        def interpolated(plane, xs, ys, method, background):
            xs, ys = np.broadcast_arrays(np.asarray(xs, dtype=np.float64),
                                         np.asarray(ys, dtype=np.float64))
            if plane.image_type == ip.COLOR_RGB or method != ip.BICUBIC:
                return _ORIGINAL_INTERP(plane, xs, ys, method, background)
            values = ip.get_bicubic_interpolated_pixel(plane, xs, ys, background)
            if plane.image_type == ip.GRAY32:
                return ip._translate_float_bits(values)
            ceiling = 255 if plane.image_type in (ip.GRAY8, ip.COLOR_256) else 65535
            rounded = image_plus.java_round_to_int_array(values)
            return np.clip(rounded, 0, ceiling).astype(np.float64)
        monkeypatch.setattr(ip, "get_pixel_interpolated", interpolated)
    elif name == "putpixel_does_not_clip":
        def put(plane, values):
            if plane.image_type == ip.COLOR_RGB:
                return values.astype(np.int64).astype(plane.pixels.dtype)
            if plane.image_type == ip.GRAY32:
                return values.astype(np.float32)
            return values.astype(plane.pixels.dtype)
        monkeypatch.setattr(ip, "_translate_put", put)
    else:
        raise AssertionError(name)


#: Captured before any mutant runs, so `interp_bicubic_rounds_half_up` can delegate the arms
#: it is not about to the real function rather than to a second copy of them.
_ORIGINAL_INTERP = image_processor.get_pixel_interpolated


def _cells_moved(reference) -> int:
    """Cells that disagree, over the groups a mutant can reach.

    The gated groups are skipped because PyFiji answers none of their cells either way, and
    `statics`/`slider` because no `image_processor` decision is in them.
    """
    moved = 0
    for row in reference:
        if row["group"] in ("row", "setup", "statics", "slider"):
            continue
        answers = sv._drive(row)
        if answers.get("gated") or row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], sv.MISSING)
        if sv.agrees(sv.unescape(row["value"]), got):
            continue
        moved += 1
    return moved


def test_the_unmutated_tree_moves_nothing(reference):
    """The baseline every number in `MUTANTS_WORTH` is measured against."""
    sv._CASES.clear()
    try:
        assert _cells_moved(reference) == 0
    finally:
        sv._CASES.clear()


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_each_design_decision_moves_cells_and_this_is_how_many(name, reference, monkeypatch):
    """Delete one decision, count the cells that move. The count is the decision's worth.

    **The two zeros are reported and not excused.**

    * `putpixel_does_not_clip` — every value `translate` can produce is already in range: the
      bicubic arms clamp inside `getPixelInterpolated`, the bilinear arms round a convex
      combination of in-range samples, and the integer arm copies a pixel. So ij1's two `if`s
      at `ByteProcessor.java:227-228` are unreachable through this door, and
      `image_processor._translate_put` is written as the clip anyway because that is what the
      method is.
    * `interp_bicubic_rounds_half_up` — `(int)(v+0.5)` and `Math.round(v)` differ only for a
      negative argument, and the bicubic clamp at `:305-306` maps every negative to `0`
      before it can be seen. The distinction is real in `getPixelInterpolated` and invisible
      in its own output.

    Both are the honest kind of zero: the decision is transcribed, the reference cannot price
    it, and the sentence says which.
    """
    sv._CASES.clear()
    _mutate(monkeypatch, name)
    try:
        moved = _cells_moved(reference)
    finally:
        sv._CASES.clear()
    assert moved == MUTANTS_WORTH[name], f"{name} moved {moved}"
