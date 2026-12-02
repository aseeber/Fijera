"""`Image ▸ Type ▸ 32-bit` — ij.plugin.Converter's second arm (#92).

Four tiers, per ADR 0017:

  1. **Every cell of the reference agrees**, group by group, and the reference's own *shape*
     is asserted too — a reference that has quietly lost a column still reports "every cell
     agrees" (`measuring.md` §3).
  2. **One test per finding**, each named for the thing it pins, so a regression says which
     fact moved rather than which digest did.
  3. **The declared divergences**, asserted exactly — count, key and reason. A divergence
     that is merely tolerated becomes one nobody remembers.
  4. **The row runs**, and the seven labels of `Image ▸ Type` that still do not.

The reference is `docs/wayfinder/convert32-reference.tsv`, 174 rows measured from
`ij-1.54p.jar` with no Fiji running and no file opened; `tools/convert32_survey.py` builds
the specimens and reads PyFiji's answers, so a test and a `--compare` cannot drift apart on
how a result is read. Findings in `docs/wayfinder/thirty-two-bit-conversion.md`.
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent


def _tool(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


survey = _tool("convert32_survey")

from pyfiji.ij1 import (calibration, composite_image, converter, curve_fitter,
                        image_plus, macro, stack_converter)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import ImageConverter
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture()
def world():
    """Reset everything the conversion writes to, before and after.

    `Macro.abort` is a module-level flag with no ij1 reset (see `macro.reset_abort`), so a
    test that left it set would make the next one's `abort` cell wrong — which is the sort of
    leak that makes a suite order-dependent.
    """
    survey._reset_world()
    yield
    survey._reset_world()


# ---------------------------------------------------------------------------
# Tier 1 — the reference, cell by cell, and its own shape
# ---------------------------------------------------------------------------

GROUP_ROWS = {"ic": 26, "sc": 12, "cmd": 26, "cal": 91, "setimg": 13, "live": 2,
              "sentinel": 4}


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """`measuring.md` §3: a reference that has lost a column still reports full agreement.

    So the header, the group counts and the specimen count are assertions in their own
    right — and **append, never insert**, which is what makes a re-run a re-run rather than
    a re-baselining.
    """
    rows = survey.read_reference()
    assert len(rows) == 174
    assert collections.Counter(r["group"] for r in rows) == GROUP_ROWS
    assert sum(GROUP_ROWS.values()) == 174
    header = tuple(rows[0])
    assert header == survey.INPUT_COLUMNS + survey.RESULT_COLUMNS + ("note",)
    assert len(survey.SPECIMENS) == 26
    assert survey.SPECIMEN_ORDER == survey.SINGLE + survey.STACKS
    assert len(survey.SINGLE) == 15 and len(survey.STACKS) == 11
    # Every specimen is reached by at least one row, so none is dead weight.
    named = {r["specimen"] for r in rows}
    assert set(survey.SPECIMEN_ORDER) <= named


@pytest.mark.parametrize("group", sorted(GROUP_ROWS))
def test_every_cell_agrees_with_ij1(group, world):
    """Tier 1, per group so a failure names which half of the subject moved."""
    rows = [r for r in survey.read_reference() if r["group"] == group]
    assert rows, group
    cmd_index = -1
    bad = []
    for r in survey.read_reference():
        if r["group"] == "cmd":
            cmd_index += 1
        if r["group"] != group:
            continue
        got = survey.pyfiji_row(r, cmd_index if group == "cmd" else None)
        columns = (survey.THREW_COLUMNS if "THREW" in (r["outcome"], got["outcome"])
                   else survey.RESULT_COLUMNS)
        if r["specimen"] != "-" and group in ("ic", "sc", "cmd"):
            # **The pre-conversion readings are compared, not merely recorded.** A column
            # that is written and never diffed cannot fail, which a mutation found: see
            # `survey.PRE_COLUMNS`.
            columns = columns + survey.PRE_COLUMNS
        key = (r["group"], r["door"], r["specimen"])
        diff = [c for c in columns
                if str(r[c]) != str(got.get(c))
                and (*key, c) not in survey.KNOWN_DIVERGENCES]
        if diff:
            bad.append((r["door"], r["specimen"], r["arg"],
                        {c: (r[c], got.get(c)) for c in diff}))
    assert not bad, bad[:4]


def test_the_environment_table_records_the_run_as_preference_free():
    """#87's rule, with a third sample #91's script did not take.

    `ijPrefs` is read **before any `Java.type`**, again after every class the script names is
    resolved, and again after the sweep. The middle one is the only reading that can say a
    *class resolution* rather than a measurement loaded this machine's preferences — which is
    what `ij.io.Opener` does (`measuring.md` §3's correction), and `ij.WindowManager` and
    `ij.plugin.Converter` are two names no earlier reference resolved.
    """
    env = survey.read_env()
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeResolved"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["prefs.loaded"] == "false"
    assert env["ij.instance"] == "null"
    assert env["jar"] == "ij-1.54p.jar"
    assert env["rows"] == "174"
    assert env["specimens"] == "26"
    # The two preferences `convertToGray8` reads and `convertToGray32` does not. Recorded so
    # the claim is a measurement: if a future ij1 wires one in, the value moves.
    assert env["prefs.calibrateConversions"] == "false"
    assert env["prefs.useInvertingLut"] == "false"
    assert env["imageconverter.doScaling"] == "true"


# ---------------------------------------------------------------------------
# Tier 3 — the declared divergences, asserted exactly
# ---------------------------------------------------------------------------

def test_exactly_two_cells_diverge_by_decision_and_both_name_the_decision():
    """A divergence that is merely tolerated becomes a divergence nobody remembers.

    So the map is asserted **by key** as well as by size: a third one cannot appear without
    this test failing, and neither can one of these two quietly stop diverging.
    """
    assert set(survey.KNOWN_DIVERGENCES) == {
        ("cmd", "Converter.run", "hyp8", "locked"),
        ("sentinel", "ColorProcessor", "-", "answer"),
    }
    assert "ADR 0008" in survey.KNOWN_DIVERGENCES[
        ("cmd", "Converter.run", "hyp8", "locked")]
    assert "set_min_and_max" in survey.KNOWN_DIVERGENCES[
        ("sentinel", "ColorProcessor", "-", "answer")]
    # And each one really does still diverge — otherwise the entry is stale and the next
    # session would keep an exemption for something that no longer needs it.
    rows = survey.read_reference()
    cmd_index = -1
    seen = set()
    for r in rows:
        if r["group"] == "cmd":
            cmd_index += 1
        key3 = (r["group"], r["door"], r["specimen"])
        cols = [c for c in survey.RESULT_COLUMNS if (*key3, c) in survey.KNOWN_DIVERGENCES]
        if not cols:
            continue
        got = survey.pyfiji_row(r, cmd_index if r["group"] == "cmd" else None)
        for c in cols:
            assert str(r[c]) != str(got.get(c)), (key3, c)
            seen.add((*key3, c))
    assert seen == set(survey.KNOWN_DIVERGENCES)


# ---------------------------------------------------------------------------
# Tier 2 — one test per finding
# ---------------------------------------------------------------------------

def test_the_stack_arm_of_32_bit_is_the_only_one_that_goes_through_ImageConverter(world):
    """`Converter.java:76-77` against `:72-91` — the asymmetry the ticket is about.

    Every other type in the stack branch calls `StackConverter` directly. `32-bit` calls
    `ImageConverter`, which adds its own type guard and the `IJ.setMinAndMax` at `:181` — and
    the second of those is observable: a **calibrated** stack comes out of `StackConverter`
    with the range it went in with and out of `ImageConverter` with the calibrated one.
    """
    rows = survey.read_reference()
    ic = next(r for r in rows if r["group"] == "ic" and r["specimen"] == "sts16")
    sc = next(r for r in rows if r["group"] == "sc" and r["specimen"] == "sts16")
    assert ic["range"] == "0/7232"
    assert sc["range"] == "32768/40000"
    # And PyFiji reaches both, by the same two doors.
    a = survey.make_image("sts16")
    ImageConverter(a).convert_to_gray32()
    assert survey.image_cells(a)["range"] == "0/7232"
    b = survey.make_image("sts16")
    StackConverter(b).convert_to_gray32()
    assert survey.image_cells(b)["range"] == "32768/40000"


def test_the_calibration_is_disabled_in_place_so_the_two_conversions_do_not_cancel(world):
    """The heart of it: `cal` is the image's **live** calibration, and `setType` disables it.

    `ImageConverter.convertToGray32` takes the display range through `getCValue` at `:177`
    and hands it back through `IJ.setMinAndMax` — whose first act is `getRawValue` — at
    `:188`. Those are inverses, so read as a pair they do nothing. They do not cancel because
    `setProcessor` -> `setType` -> `Calibration.setImage` cleared the function in between.
    """
    imp = survey.make_image("a8cal")
    cal = imp.calibration
    assert imp.calibration is cal and cal.calibrated()
    ImageConverter(imp).convert_to_gray32()
    # The local is now disabled — the same object, no assignment.
    assert not cal.calibrated()
    # And the image's is a *copy* of it, so the two have parted company.
    assert imp.calibration is not cal
    assert not imp.calibration.calibrated()
    # The stored range is therefore the **calibrated** one, over calibrated pixels.
    assert imp.display_range() == (100.0, 227.5)
    assert imp.plane()[0, 0] == np.float32(105.0)


def test_setImage_keeps_a_32_bit_images_value_unit_and_loses_an_rgb_images(world):
    """`Calibration.setImage:290-294` against `disableDensityCalibration:298-303`.

    `disableDensityCalibration` resets `valueUnit` to `"Gray Value"`; only the GRAY32 arm
    puts it back. **PyFiji's `disable_density_calibration` was missing the reset entirely**
    until #92 — and its docstring said so, which is why the drift went unnoticed.
    """
    for name, expect in (("f32", "OD"), ("rgb", "Gray Value")):
        imp = survey.make_image(name)
        cal = calibration.Calibration()
        cal.set_function(0, (100.0, 0.5), "OD")
        cal.set_image(imp)
        assert not cal.calibrated()
        assert cal.value_unit == expect, name
    # And the reset really is `disableDensityCalibration`'s, not `setImage`'s.
    bare = calibration.Calibration()
    bare.set_function(0, (1.0, 2.0), "OD")
    bare.disable_density_calibration()
    assert bare.value_unit == calibration.DEFAULT_VALUE_UNIT
    # `zeroClip` is **not** reset, and `FileSaver` reads it.
    clipped = calibration.Calibration()
    clipped.set_function(0, (1.0, 2.0), "OD", True)
    clipped.disable_density_calibration()
    assert clipped.zero_clip is True


def test_setImage_leaves_an_unknown_bit_depth_calibration_alone(world):
    """`newBitDepth!=bitDepth && bitDepth!=UNKNOWN` — the second test is what makes
    `setCalibration` able to install anything at all.

    A fresh `Calibration` has `bitDepth == UNKNOWN`, so attaching one to an 8- or 16-bit
    image keeps the function; only GRAY32 and COLOR_RGB disable regardless.
    """
    for name in ("a8", "b16"):
        imp = survey.make_image(name)
        cal = calibration.Calibration()
        cal.set_function(0, (100.0, 0.5), "OD")
        assert cal.bit_depth == calibration.UNKNOWN
        cal.set_image(imp)
        assert cal.calibrated(), name
        assert cal.bit_depth == imp.bit_depth()


def test_setType_returns_early_when_the_type_did_not_change_so_nothing_is_disabled(world):
    """`ImagePlus.java:1414` — the `setImage` call is inside `if (imageType!=previousType)`.

    The control for the test above: replacing a 16-bit image's pixels with 16-bit ones leaves
    a calibration alone where converting to 32-bit clears it.
    """
    from pyfiji.ij1 import type_converter

    imp = survey.make_image("cal16")
    cal = imp.calibration
    assert cal.calibrated()
    ip = imp.processor()
    imp.set_processor(None, type_converter.convert_to_short(ip, True).pixels, GRAY16)
    assert cal.calibrated()
    assert imp.calibration is cal


def test_the_ctable_length_is_the_bit_depths_and_a_wrong_length_is_silent(world):
    """`makeCTable` dispatches on `bitDepth` **before** it looks at the function.

    So an 8-bit calibration's table is 256 entries and a 16-bit one's is 65,536 — and
    `convertByteToFloat`/`convertShortToFloat` test the *length* rather than trusting the
    caller (`TypeConverter.java:216`, `:235`), so a table of the wrong size falls silently
    through to the **uncalibrated** arm.

    This is the latent divergence #92 found: `c_table` returned 65,536 entries whatever the
    bit depth, so a calibrated 8-bit image converted to 32-bit would have come out carrying
    raw values where Fiji has calibrated ones.
    """
    rows = survey.read_reference()
    by = {(r["group"], r["specimen"]): r for r in rows}
    assert by[("ic", "a8cal")]["inctab"] == "256"
    assert by[("ic", "cal16")]["inctab"] == "65536"
    assert by[("ic", "b16")]["inctab"] == "-"
    # And the pixels really are calibrated, which is what the length decides.
    imp = survey.make_image("a8cal")
    assert len(imp.calibration.c_table()) == 256
    ImageConverter(imp).convert_to_gray32()
    assert imp.plane()[0, 0] == np.float32(100.0 + 0.5 * 10)
    # A 24- or 32-bit calibration has no table at all.
    cal = calibration.Calibration(bit_depth=32, function=0, coefficients=(1.0, 2.0))
    assert cal.c_table() is None


def test_asking_a_fresh_calibration_for_its_table_fixes_it_at_eight_bits(world):
    """`if (bitDepth==UNKNOWN) bitDepth = 8;` (`:365-366`) — an **assignment** in a getter.

    So the first read decides the length for every later one, and a caller that set the bit
    depth afterwards would get a table of the wrong size without an error.
    """
    cal = calibration.Calibration(function=0, coefficients=(100.0, 0.5))
    assert cal.bit_depth == calibration.UNKNOWN
    assert len(cal.c_table()) == 256
    assert cal.bit_depth == 8


def test_the_eight_bit_table_clamps_negatives_and_the_sixteen_bit_one_does_not(world):
    """`:377-380` against `:389-391` — `zeroClip` on one arm and not the other.

    Two arms of one concept with different behaviour, which is why they are two blocks and
    not one loop with a bit depth substituted.
    """
    coeff = (-50.0, 0.25)
    eight = calibration.Calibration(bit_depth=8, function=0, coefficients=coeff,
                                    zero_clip=True)
    table8 = eight.c_table()
    assert table8[0] == np.float32(0.0)          # -50 clamped
    assert table8[255] == np.float32(-50.0 + 0.25 * 255)
    sixteen = calibration.Calibration(bit_depth=16, function=0, coefficients=coeff,
                                      zero_clip=True)
    table16 = sixteen.c_table()
    assert table16[0] == np.float32(-50.0)       # not clamped
    assert len(table16) == 65536


def test_uncalibrated_od_has_an_eight_bit_arm_and_no_sixteen_bit_one(world):
    """`makeCTable:369-372` has an `UNCALIBRATED_OD` branch; `make16BitCTable` does not.

    So the same function gives a 256-entry logarithmic table on an 8-bit image and **None**
    on a 16-bit one — and with no table, `getCValue`'s range test answers the value itself.
    """
    eight = calibration.Calibration(bit_depth=8, function=calibration.UNCALIBRATED_OD)
    table = eight.c_table()
    assert len(table) == 256
    # `od(0)` substitutes 0.5 for the singular endpoint rather than clamping.
    assert table[0] == np.float32(0.434294481 * np.log(255.0 / 0.5))
    assert table[255] == np.float32(0.0)
    sixteen = calibration.Calibration(bit_depth=16,
                                      function=calibration.UNCALIBRATED_OD)
    assert sixteen.c_table() is None
    assert sixteen.get_c_value_int(1000) == 1000


def test_an_od_calibrated_image_comes_back_with_an_inverted_display_range(world):
    """`od` is decreasing, so `getCValue(0) > getCValue(255)` and the restored range is
    `2.707/0` — min above max, stored as given because `FloatProcessor.setMinAndMax` has no
    guard for it. Measured, not argued.
    """
    row = next(r for r in survey.read_reference()
               if r["group"] == "ic" and r["specimen"] == "a8od")
    assert row["range"] == "2.7075700759887695/0"
    imp = survey.make_image("a8od")
    ImageConverter(imp).convert_to_gray32()
    lo, hi = imp.display_range()
    assert lo > hi


def test_the_two_getCValue_overloads_are_different_methods_and_disagree(world):
    """`:407-423` against `:426-439`.

    For a coefficient-backed function the `double` form evaluates `CurveFitter.f` at the
    exact argument and the `int` form indexes a **float32** table — so `12.7` and `12` are not
    a rounding apart, they are arithmetic against a lookup. For a function *without*
    coefficients the `double` form falls through to the `int` one through a cast, and the two
    agree.
    """
    affine = calibration.Calibration(bit_depth=8, function=0,
                                     coefficients=(100.0, 0.5))
    assert affine.get_c_value(12.7) == pytest.approx(106.35)
    assert affine.get_c_value_int(12) == pytest.approx(106.0)
    od = calibration.Calibration(bit_depth=8, function=calibration.UNCALIBRATED_OD)
    assert od.get_c_value(12.7) == od.get_c_value_int(12)


def test_getRawValue_is_closed_form_for_a_straight_line_and_a_table_scan_otherwise(world):
    """`:445-446` against `:447-461`, and the second is **not** an inverse.

    The scan returns an *index*, so it answers an integer in `0..len-1` whatever it was asked;
    ties go to the lowest index; and a table of constants answers **0** for everything. A
    zero slope is enough to reach it, because the closed form's guard is
    `coefficients[1]!=0.0`.
    """
    signed = calibration.Calibration(bit_depth=16, function=0,
                                     coefficients=(-32768.0, 1.0))
    # Closed form, and **unbounded** — no clamp to the table.
    assert signed.get_raw_value(65535) == 98303
    flat = calibration.Calibration(bit_depth=8, function=0, coefficients=(42.0, 0.0))
    assert flat.get_raw_value(42) == 0
    assert flat.get_raw_value(1000) == 0
    od = calibration.Calibration(bit_depth=8, function=calibration.UNCALIBRATED_OD)
    assert od.get_raw_value(0) == 255


def test_the_hyperstack_cast_at_219_throws_after_the_conversion_has_landed(world):
    """`StackConverter.java:218-219` — `isHyperStack() && luts!=null` does not imply composite.

    `isHyperStack()` is `getNDimensions()>3` with no window in it, and `getLuts()` on a
    non-composite returns a **one**-element array, which equals `getNChannels()` for a
    one-channel image. So a 1x3x2 8-bit hyperstack reaches `((CompositeImage)imp)` and ij1
    throws — *after* `setStack` has already installed the float pixels.
    """
    imp = survey.make_image("hyp8")
    assert imp.is_hyperstack() and not imp.composite
    with pytest.raises(TypeError, match="cannot be cast to ij.CompositeImage"):
        StackConverter(imp).convert_to_gray32()
    # Half applied: 32-bit pixels, six slices, and no restored display range.
    assert imp.image_type == GRAY32 and imp.stack_size() == 6
    row = next(r for r in survey.read_reference()
               if r["group"] == "sc" and r["specimen"] == "hyp8")
    assert row["outcome"] == "THREW"
    assert "ClassCastException" in row["answer"]
    assert row["bits"] == "32" and row["outdepth"] == "6"


def test_the_cast_failure_is_not_the_exception_Converter_catches(world):
    """`Converter.convert` catches `IllegalArgumentException` (`:132`), so a
    `ClassCastException` escapes it — the *Supported Conversions* dialog never appears and
    `Macro.abort` is never set. Measured through the command door.
    """
    row = next(r for r in survey.read_reference()
               if r["group"] == "cmd" and r["specimen"] == "hyp8")
    assert row["outcome"] == "THREW"
    assert row["error"] == "-" and row["abort"] == "false"
    imp = survey.make_image("hyp8")
    WindowManager.set_current_image(imp)
    with pytest.raises(TypeError):
        converter.Converter().run("32-bit")
    assert IJ.get_error_message() is None
    assert not macro.aborted()


def test_completeReset_replaces_a_composites_luts_with_the_defaults(world):
    """`CompositeImage.completeReset:637-640` is `cip = null; lut = null;` — and **nulling
    the LUT array does not clear the LUTs, it replaces them with the channel defaults**,
    because every reader starts `if (lut==null) setupLuts(getNChannels())`.

    Visible as a pair: `cmp8` gets its cyan channel-1 LUT back at `StackConverter:219`, and
    `cmp8cal` — the same specimen calibrated, so `luts` was dropped at `:197` — comes back
    **red**. One line of ij1's, two rows apart, and neither the palette digest nor the range
    column could see it alone.
    """
    rows = {(r["group"], r["specimen"]): r for r in survey.read_reference()}
    kept = rows[("ic", "cmp8")]["luts"].split("|")[0].split("@")[0]
    rebuilt = rows[("ic", "cmp8cal")]["luts"].split("|")[0].split("@")[0]
    assert kept != rebuilt
    def palette(lut):
        # `get_bytes()` is a numpy array, so `==` is elementwise — digest it, which is also
        # what the reference's `lutDigest` does.
        return hashlib.md5(bytes(lut.get_bytes())).hexdigest()

    cyan = survey.make_image("cmp8")
    cyan_before = palette(cyan.luts[0])
    ImageConverter(cyan).convert_to_gray32()
    assert palette(cyan.luts[0]) == cyan_before == kept
    red = survey.make_image("cmp8cal")
    red_before = palette(red.luts[0])
    ImageConverter(red).convert_to_gray32()
    assert palette(red.luts[0]) != red_before
    assert palette(red.luts[0]) == rebuilt
    assert palette(red.luts[0]) == palette(
        composite_image.lut_from_color(composite_image.COLORS[0]))


def test_getLuts_returns_clones_so_the_reset_cannot_eat_what_219_restores(world):
    """`CompositeImage.java:582` clones. `setStack` then runs `resetDisplayRanges`, which
    writes new ranges into the image's LUTs — so a captured *reference* would be mutated and
    `:219` would put back exactly what it was replacing.
    """
    row = next(r for r in survey.read_reference()
               if r["group"] == "ic" and r["specimen"] == "cmp8")
    # Channel 2 comes back at the 8-bit default and not at the 40..150 its float pixels give.
    assert row["luts"].split("|")[1].endswith("@0:255")
    imp = survey.make_image("cmp8")
    ImageConverter(imp).convert_to_gray32()
    assert (imp.luts[1].min, imp.luts[1].max) == (0.0, 255.0)


def test_resetDisplayRanges_reads_slice_i_plus_one_and_not_channel_i(world):
    """`CompositeImage.java:184-188` walks **slices** `1..channels`, with no check that the
    channels are the fastest axis or that there is one z — so for a 2-channel, 2-slice stack
    it reads (c1,z1) and (c2,z1) and the second z is never consulted.

    Transcribed as the slice walk it is rather than as the per-channel statistic it looks
    like, because those differ for every hyperstack with more than one z.
    """
    # **8-bit first, where the walk is invisible**: `ip2.resetMinAndMax()` is
    # `ByteProcessor`'s, which is `setMinAndMax(0, 255)` with no scan (`:476-478`). So an
    # 8-bit composite's channels all answer 0..255 whatever slice they read, and a test that
    # only ever looked at one would have proved nothing about the indexing.
    eight = survey.make_image("cmp8")
    composite_image.reset_display_ranges(eight)
    assert (eight.luts[0].min, eight.luts[0].max) == (0.0, 255.0)
    assert (eight.luts[1].min, eight.luts[1].max) == (0.0, 255.0)
    # Converted to float, the same walk reads slices 1 and 2 — (c1,z1) and (c2,z1) — and the
    # second z is never consulted. Slice 1 is 150..151 (its left half is 151); slice 2 is
    # 40..150; slices 3 and 4 are 150 and 159 and neither appears.
    ImageConverter(eight).convert_to_gray32()
    composite_image.reset_display_ranges(eight)
    assert (eight.luts[0].min, eight.luts[0].max) == (150.0, 151.0)
    assert (eight.luts[1].min, eight.luts[1].max) == (40.0, 150.0)


def test_the_zero_zero_reset_sentinel_belongs_to_two_processors_not_to_the_method(world):
    """`ImagePlus.setDisplayRange` is one line with no test in it; the sentinel is inside
    `ShortProcessor.setMinAndMax` (`:268-271`) and `FloatProcessor`'s.

    So 16- and 32-bit reset to the data range and 8-bit stores `0/0`. PyFiji applied the reset
    for **every** type until #92, which silently turned a deliberate 0..0 on an 8-bit image
    into "the data range".
    """
    assert image_plus.RESET_SENTINEL_TYPES == frozenset({GRAY16, GRAY32})
    rows = {r["door"]: r for r in survey.read_reference() if r["group"] == "sentinel"}
    assert "(0,0) -> 0/0" in rows["ByteProcessor"]["answer"]
    assert "(0,0) -> 7/200" in rows["ShortProcessor"]["answer"]
    assert "(0,0) -> 1/4" in rows["FloatProcessor"]["answer"]
    # PyFiji's side, through the door the conversion uses.
    byte = ImagePlus.from_array("b", np.array([[7, 8], [9, 200]], np.uint8))
    byte.set_display_range(0, 0)
    assert byte.display_range() == (0.0, 0.0)
    flt = ImagePlus.from_array("f", np.array([[1.0, 2.0], [3.0, 4.0]], np.float32))
    flt.set_display_range(0, 0)
    assert flt.display_range() == (1.0, 4.0)


def test_a_composite_bypasses_the_sentinel_because_its_override_writes_the_lut(world):
    """`CompositeImage.setDisplayRange:683-690` calls the processor **and then** assigns
    `lut[c].min/max` unconditionally — so a composite's stored range is 0/0 even where the
    processor reset. ADR 0007 keeps PyFiji's range on the LUT, so the sentinel has to be
    skipped for a composite rather than applied to it.

    `StackConverter:221` reaches `setDisplayRange(0, 0)` for a calibrated composite whose
    channel-1 LUT is unranged, which is what makes this load-bearing.
    """
    row = next(r for r in survey.read_reference()
               if r["group"] == "sc" and r["specimen"] == "cmp8cal")
    assert row["range"] == "0/0"
    imp = survey.make_image("cmp8cal")
    StackConverter(imp).convert_to_gray32()
    assert imp.display_range() == (0.0, 0.0)


def test_the_rgb_resetDisplayRange_at_215_is_overwritten_one_line_later(world):
    """`StackConverter.java:214-217` resets the range for an RGB source, and `:220-221` then
    overwrites it — because an RGB image can never be calibrated (`Calibration.setImage`
    disables for `COLOR_RGB`) and can never have `luts!=null` here (`ColorProcessor.getLut()`
    is null, so `getLuts()` is zero-length and `length!=channels`).

    So `:215` is **dead in ij1**. Kept because ij1 wrote it (`CONTEXT.md`'s thirty-ninth
    caution), and this is the row that says the two answers are the same.
    """
    row = next(r for r in survey.read_reference()
               if r["group"] == "sc" and r["specimen"] == "strgb")
    assert row["range"] == "0/255"
    imp = survey.make_image("strgb")
    assert not imp.calibration.calibrated()
    StackConverter(imp).convert_to_gray32()
    assert imp.display_range() == (0.0, 255.0)


def test_color_256_is_the_one_type_the_guard_refuses(world):
    """`ImageConverter.java:174-175` allows GRAY8, GRAY16 and COLOR_RGB, and **not**
    COLOR_256 — and the *Supported Conversions* list agrees, offering an 8-bit colour image
    only `-> 8-bit (grayscale)` and `-> RGB Color`.

    The guard is `ImageConverter`'s, not `StackConverter`'s, which is why a *stack* of
    indexed colour refuses at the same place.
    """
    for name in ("c256", "stc256"):
        imp = survey.make_image(name)
        assert imp.image_type == COLOR_256
        with pytest.raises(ValueError, match="Unsupported conversion"):
            ImageConverter(imp).convert_to_gray32()
        # Untouched.
        assert imp.image_type == COLOR_256 and imp.bit_depth() == 8
    assert "8-bit Color -> 8-bit (grayscale)*" in converter.SUPPORTED_CONVERSIONS
    assert "8-bit Color -> 32-bit" not in converter.SUPPORTED_CONVERSIONS


def test_the_refusal_shows_the_dialog_restores_changes_and_aborts_twice(world):
    """`Converter.convert:132-140`, in ij1's order — and the `Macro.abort()` at `:138` was
    absent from the transcription until #92.

    `IJ.error` has already aborted, because `abortMacro = title!=null` and the title is
    `"Converter"` (`IJ.java:843`, `:852-853`), so two independent writers reach one flag.
    """
    imp = survey.make_image("c256")
    imp.changes = False
    WindowManager.set_current_image(imp)
    converter.Converter().run("32-bit")
    assert imp.changes is False, "saveChanges is restored on the refusal path"
    assert macro.aborted() is True
    msg = IJ.get_error_message()
    assert msg is not None and msg.startswith("Supported Conversions:\n \n")
    # And the message is byte-identical to ij1's, including the two `" \n"` separators.
    row = next(r for r in survey.read_reference()
               if r["group"] == "cmd" and r["specimen"] == "c256"
               and r["changes"] == "false")
    assert row["error"] == msg.replace("\n", "\\n")


def test_the_supported_conversions_text_is_byte_identical_to_ij1s(world):
    """Two `" \\n"` lines, a space and a newline rather than an empty line. #92 found the
    difference because `IJ.error` stores the message and the reference reads it back — a
    one-character disagreement in the `error` column of every refusal row.
    """
    rows = [r for r in survey.read_reference() if r["error"].startswith("Supported")]
    assert len(rows) == 3
    expected = converter.SUPPORTED_CONVERSIONS.replace("\n", "\\n")
    for r in rows:
        assert r["error"] == expected


def test_no_image_open_passes_a_title_and_so_aborts(world):
    """`IJ.noImage` is `error("No Image", msg)` (`IJ.java:742-748`) — a **non-null** title,
    which is what makes a "there are no images open" notice abort the macro. And the message
    carries no full stop; PyFiji's added one until #92.
    """
    WindowManager.reset()
    converter.Converter().run("32-bit")
    assert macro.aborted() is True
    assert IJ.get_error_message() == "There are no images open"
    row = next(r for r in survey.read_reference() if r["note"] == "no current image")
    assert row["abort"] == "true" and row["error"] == "There are no images open"


def test_a_same_thread_lock_does_not_make_the_row_refuse(world):
    """`ImagePlus.lock()` is a **counter owned by a thread** (`:186-249`), so locking an image
    and then clicking the row on the same thread locks it a second time and converts.

    The `<<Converter: image is locked>>` log needs *another* thread — which is why the
    reference's locked row shows an empty Log and a converted image, and why reading that row
    as "the refusal path" would be wrong.
    """
    imp = survey.make_image("a8")
    assert imp.lock()
    WindowManager.set_current_image(imp)
    converter.Converter().run("32-bit")
    assert imp.image_type == GRAY32
    assert [s for s in IJ.logs if not s.startswith("<<error>>")] == []
    # **Selected by `locked`, not by position.** The last `a8` row of the group is the
    # unknown-label case, and taking it by index is how a test ends up asserting about a
    # different row than the one it names.
    rows = [r for r in survey.read_reference()
            if r["group"] == "cmd" and r["specimen"] == "a8" and r["locked"] == "true"]
    assert len(rows) == 1
    assert rows[0]["log"] == "-" and rows[0]["type"] == "2" and rows[0]["arg"] == "32-bit"


def test_the_signed_16_bit_range_follows_its_pixels_through_the_conversion(world):
    """The row the ticket's four call sites care about, and the one a naive transcription gets
    wrong in the same direction for every pixel.

    A signed 16-bit image is an unsigned one carrying `{-32768, 1}`. Its float pixels come out
    at -32768..32767, and the display range has to follow — which is only true because
    `getRawValue` is asked of a calibration `setImage` has already cleared.
    """
    imp = survey.make_image("s16")
    assert imp.calibration.is_signed_16bit()
    ImageConverter(imp).convert_to_gray32()
    assert imp.display_range() == (-32768.0, 32767.0)
    assert imp.plane()[0, 0] == np.float32(0.0)          # raw 32768 - 32768
    assert not imp.calibration.calibrated()
    # And with a range already set, the *calibrated* range is what comes back.
    ranged = survey.make_image("s16r")
    ImageConverter(ranged).convert_to_gray32()
    assert ranged.display_range() == (-22768.0, 17232.0)


def test_an_already_32_bit_image_is_left_exactly_as_it_was(world):
    """`:172-173` returns before the calibration is read, before `trimProcessor` and before
    `setProcessor` — so the range, the pixels and the calibration are all untouched.
    """
    for name in ("f32", "f32r", "st32"):
        imp = survey.make_image(name)
        before = survey.image_cells(imp)
        ImageConverter(imp).convert_to_gray32()
        after = survey.image_cells(imp)
        assert before == after, name


def test_the_palette_survives_and_nothing_carries_it(world):
    """`convertByteToFloat` and `convertShortToFloat` hand `ip.getColorModel()` to the new
    `FloatProcessor` (`TypeConverter.java:223`, `:243`).

    PyFiji's `set_processor` does not touch `_color_model`, so an inverting LUT is still
    inverting for the same reason it is in ij1 — one store left alone rather than two kept in
    step. `inv8` is the only row whose `palette` cell is not the grey ramp.
    """
    rows = [r for r in survey.read_reference() if r["group"] == "ic"]
    grey = {r["palette"] for r in rows
            if r["specimen"] not in ("inv8", "c256", "stc256", "cmp8", "cmp8cal", "rgb",
                                     "strgb")}
    assert len(grey) == 1
    inv = next(r for r in rows if r["specimen"] == "inv8")
    assert inv["palette"] not in grey
    imp = survey.make_image("inv8")
    before = bytes(np.asarray(imp.color_model.palette, np.uint8).tobytes())
    ImageConverter(imp).convert_to_gray32()
    assert bytes(np.asarray(imp.color_model.palette, np.uint8).tobytes()) == before


def test_the_slice_labels_are_copied_onto_the_converted_stack(world):
    """`StackConverter:200`, `:205` — `getSliceLabel(1)` then `addSlice(label, ip2)`.

    #91 gave `Stack` its labels; this is the second caller that reads one back, and the first
    for which they travel through a whole type change.
    """
    imp = survey.make_image("st8")
    ImageConverter(imp).convert_to_gray32()
    assert survey.image_cells(imp)["labels"] == "one|two|three"
    row = next(r for r in survey.read_reference()
               if r["group"] == "ic" and r["specimen"] == "st8")
    assert row["labels"] == "one|two|three"


def test_the_32_bit_arm_records_no_macro_option_and_reads_no_preference(world):
    """`ImageConverter.record()` has four callers — `convertToGray8`, `convertToGray16`,
    `convertStack` and `StackConverter.convertToGray8` — and **neither** 32-bit method.

    So the 32-bit arm is the preference-free one, which is what makes `--write-synth` plus a
    five-second `jjs` run a complete measurement rather than a sample of one configuration.
    """
    import inspect

    from pyfiji.ij1 import image_converter

    src32 = inspect.getsource(image_converter.ImageConverter.convert_to_gray32)
    assert "prefs.get(" not in src32
    src_sc = inspect.getsource(stack_converter.StackConverter.convert_to_gray32)
    assert "prefs.get(" not in src_sc and "get_do_scaling" not in src_sc
    # The 8-bit arm reads two, which is what makes the contrast a fact rather than a habit.
    src8 = inspect.getsource(image_converter.ImageConverter.convert_to_gray8)
    assert "prefs.get(prefs.USE_INVERTING_LUT)" in src8


def test_the_status_line_says_32_bits_where_the_command_said_32_bit(world):
    """`StackConverter:208`'s `"Converting to 32-bits: i/n"` against `Converter:46-47`'s
    `"Converting to 32-bit..."`. Both are user-visible and they differ — exactly as the
    8-bit pair does, which is how the plural was noticed the first time.
    """
    imp = survey.make_image("st8")
    WindowManager.set_current_image(imp)
    converter.Converter().run("32-bit")
    assert "Converting to 32-bit..." in IJ.statuses
    assert any(s.startswith("Converting to 32-bits: ") for s in IJ.statuses)


def test_the_curve_fitter_gate_is_a_range_and_every_arm_inside_it_answers(world):
    """`Calibration`'s gate is `function>=STRAIGHT_LINE && function<=EXP_RECOVERY`, so
    **fourteen** of `CurveFitter`'s twenty-five fit types are calibration-reachable.

    With `B29-1` (`CurveFitter.f` polynomial and `ERF` arms transcribed), in-range fit types
    all evaluate numerically while an out-of-range index such as `25` hits `f`'s `default`
    arm (`:548`) and returns `0.0`.
    """
    params = (10.0, 0.5, 2.0, 3.0, 1.0)
    for fit in range(curve_fitter.STRAIGHT_LINE, curve_fitter.EXP_RECOVERY + 1):
        v = curve_fitter.f(fit, params, 4.0)
        assert isinstance(v, float)
    assert np.isfinite(curve_fitter.f(24, params, 4.0))  # ERF, now transcribed (`B29-1`)
    assert np.isfinite(curve_fitter.f(20, (1.0,) * 9, 4.0))  # POLY8, now transcribed (`B29-1`)
    assert curve_fitter.f(25, params, 4.0) == 0.0        # out-of-range default arm
    # The three NaN arms and the one that answers zero below its offset.
    assert curve_fitter.f(curve_fitter.GAMMA_VARIATE, (10.0, 1.0, 1.0, 1.0), 4.0) == 0.0
    assert np.isnan(curve_fitter.f(curve_fitter.LOG2, (1.0, 1.0, 10.0), 4.0))
    assert curve_fitter.f(curve_fitter.RODBARD2, (10.0, 1.0, 1.0, 1.0), 4.0) == 0.0
    # `LOG`'s `x == 0` is a **sentinel**, `-1000*p[0]`, not an infinity.
    assert curve_fitter.f(curve_fitter.LOG, (2.0, 1.0), 0.0) == -2000.0


def test_the_od_constant_is_ij1s_truncated_log10e_and_not_math_log10(world):
    """`0.434294481` is `log10(e)` truncated to nine digits, so `od` is **not**
    `log10(255/v)` — off by about 4e-10 relative, which survives a float32 narrowing in the
    fifth significant digit. Transcribed as the literal ij1 wrote.
    """
    assert curve_fitter.od(100.0) == 0.434294481 * np.log(255.0 / 100.0)
    assert curve_fitter.od(100.0) != np.log10(255.0 / 100.0)


def test_trim_processor_is_a_named_absence_and_the_lock_gates_it_anyway(world):
    """`ImagePlus.trimProcessor:995-1004` drops the processor's **snapshot**, and PyFiji has
    none — `Undo.TYPE_CONVERSION` keeps its copy on `Undo`. The method exists so the two
    lines that call it do not read as skipped.

    Its whole body is behind `if (!locked ...)`, and `Converter.run` locks before calling
    `convert` — so on the menu path it does nothing at all.
    """
    imp = survey.make_image("a8")
    assert imp.trim_processor() is None
    assert "snapshot" in ImagePlus.trim_processor.__doc__


# ---------------------------------------------------------------------------
# Tier 2b — the eight the mutation pass earned
# ---------------------------------------------------------------------------

def test_setType_carries_the_bit_depth_only_when_the_type_changed(world):
    """The guard at `ImagePlus.java:1414` is what keeps `calibration.bitDepth` where a caller
    put it, and a fresh `ImagePlus` leaves it at UNKNOWN (`setProcessor2:803-806` assigns
    `imageType` directly on the first call, so `setType` never runs).

    So a calibration whose `bit_depth` was set by hand survives a same-type replacement — and
    with the guard removed `setImage`'s disable arm fires on `newBitDepth != bitDepth` and
    takes the whole density calibration with it. Reachable: every survey here assigns
    `imp.calibration` in place rather than through `set_calibration`.
    """
    imp = ImagePlus.from_array("s", np.full((3, 4), 1000, np.uint16))
    imp.calibration = calibration.Calibration(bit_depth=8, function=0,
                                              coefficients=(100.0, 0.5))
    assert len(imp.calibration.c_table()) == 256
    imp.set_processor(None, np.full((3, 4), 2000, np.uint16), GRAY16)
    assert imp.calibration.calibrated()
    assert imp.calibration.bit_depth == 8
    assert len(imp.calibration.c_table()) == 256


def test_the_sentinel_reaches_the_processors_reset_and_not_ImagePlus_three_way_one(world):
    """`ShortProcessor.setMinAndMax`'s `(0,0)` calls `resetMinAndMax()` — the **processor's** —
    where `ImagePlus.resetDisplayRange` consults `defaultMin`/`defaultMax` and the 16-bit-range
    preference first (`:3157-3164`). The two differ the moment a default range is set.
    """
    imp = ImagePlus.from_array("s", np.array([[7, 8], [9, 200]], np.uint16))
    imp.set_default_display_range(5, 50)
    imp.set_display_range(0, 0)
    assert imp.display_range() == (7.0, 200.0), "the processor's reset, not the image's"
    # And the image's own three-way reset does honour the default, which is what makes the
    # distinction a real one rather than two spellings.
    imp.reset_display_range()
    assert imp.display_range() == (5.0, 50.0)


def test_a_same_depth_setStack_leaves_a_composites_luts_alone(world):
    """`ImagePlus.setStack:861-869` rebuilds a composite's LUTs only when the **bit depth**
    changed. Dropping that test would make any `setStack` throw away a channel palette —
    `Image ▸ Stacks ▸ Add Slice` and every stack edit reach this method.
    """
    imp = survey.make_image("cmp8")
    before = hashlib.md5(bytes(imp.luts[0].get_bytes())).hexdigest()
    volume = np.asarray(imp.planes.array)
    imp.set_stack(None, volume.copy(), GRAY8)
    assert hashlib.md5(bytes(imp.luts[0].get_bytes())).hexdigest() == before
    # A depth change does rebuild, which is the control.
    ImageConverter(imp).convert_to_gray32()
    assert imp.image_type == GRAY32


def test_setLuts_accepts_a_longer_array_and_ignores_the_tail(world):
    """`CompositeImage.java:593-594` is `luts.length<channels`, not `!=`.

    So handing a three-LUT array to a two-channel composite is legal and the third is dropped;
    tightening it to `!=` would refuse a call ij1 accepts.
    """
    imp = survey.make_image("cmp8")
    red = composite_image.lut_from_color(composite_image.COLORS[0])
    green = composite_image.lut_from_color(composite_image.COLORS[1])
    blue = composite_image.lut_from_color(composite_image.COLORS[2])
    composite_image.set_luts(imp, [red, green, blue])
    assert len(imp.luts) == 2
    assert (hashlib.md5(bytes(imp.luts[0].get_bytes())).hexdigest()
            == hashlib.md5(bytes(red.get_bytes())).hexdigest())
    with pytest.raises(ValueError, match="too small"):
        composite_image.set_luts(imp, [red])


def test_resetDisplayRanges_returns_early_rather_than_indexing_past_the_stack(world):
    """`CompositeImage.java:182-183` — three guards, and two of them are size tests.

    A composite with more channels than slices, or a LUT array out of step with the channel
    count, is left alone. Without them the walk would index a slice that is not there.
    """
    # A LUT array out of step with the channel count returns early and touches nothing.
    imp = survey.make_image("cmp8")
    del imp.luts[1:]
    kept = (imp.luts[0].min, imp.luts[0].max)
    composite_image.reset_display_ranges(imp)
    assert (imp.luts[0].min, imp.luts[0].max) == kept
    # **The other two guards are unreachable here, and saying so is the point.**
    # `channels > stack2.getSize()` cannot hold: PyFiji derives `n_channels` from the plane
    # array's own axis (ADR 0007) and ij1's `verifyDimensions` clamps, so neither language can
    # present more channels than slices. `channels > MAX_CHANNELS` needs a nine-channel
    # composite, which `setup_luts` itself caps. Transcribed because ij1 wrote them.
    assert composite_image.MAX_CHANNELS == 8
    full = survey.make_image("cmp8")
    assert full.n_channels <= full.stack_size()


def test_resetDisplayRanges_indexes_slices_and_not_the_current_plane(world):
    """`stack2.getProcessor(i+1)` is an absolute **slice**, so moving the displayed position
    cannot change which planes the walk reads. A transcription that asked the image for
    `plane(channel, z, t)` would follow the position instead.
    """
    imp = survey.make_image("cmp8")
    ImageConverter(imp).convert_to_gray32()
    imp.set_position(1, 2, 1)
    composite_image.reset_display_ranges(imp)
    assert (imp.luts[0].min, imp.luts[0].max) == (150.0, 151.0)
    assert (imp.luts[1].min, imp.luts[1].max) == (40.0, 150.0)


def test_a_calibratable_images_display_range_is_always_an_integer(world):
    """Why `convertToGray32`'s choice of `getCValue` overload at `:177-178` cannot matter.

    The two overloads disagree on a fractional argument — that is a finding of its own — but
    only 8- and 16-bit images can carry a density calibration at all (`Calibration.setImage`
    disables for GRAY32 and COLOR_RGB), and **both of those quantise a display range on the
    way in**: `ByteProcessor.java:436-437` and `ShortProcessor.java:272-273` are `Math.round`.
    So the range this method reads is always integral and the `int` overload would answer the
    same.

    Asserted rather than assumed, because it is the proof that a surviving mutant is inert
    rather than uncovered — `build/mutate92.py`'s number 25.
    """
    for image_type, dtype in ((GRAY8, np.uint8), (GRAY16, np.uint16)):
        imp = ImagePlus.from_array("s", np.zeros((3, 4), dtype), image_type=image_type)
        imp.set_display_range(10.4, 200.6)
        lo, hi = imp.display_range()
        assert lo == int(lo) and hi == int(hi), image_type
        assert (lo, hi) == (10.0, 201.0)
        # And an unset range falls back to values that are integral too.
        imp.reset_min_and_max()
        lo, hi = imp.display_range()
        assert lo == int(lo) and hi == int(hi), image_type


def test_the_calibration_is_NONE_by_the_time_IJ_setMinAndMax_is_called(world):
    """Why `getRawValue` at the end of the conversion is always the identity.

    `setType` disables the density calibration for a 32-bit image, and nothing between there
    and `:188` can turn it back on — `setImage`'s signed arm needs `newBitDepth == 16`. So the
    two mappings never cancel, which is the whole method, and stating it as a property is what
    separates "inert mutant" from "untested line".
    """
    for name in ("a8cal", "cal16", "s16", "a8od", "stcal8", "sts16"):
        imp = survey.make_image(name)
        assert imp.calibration.calibrated(), name
        ImageConverter(imp).convert_to_gray32()
        assert not imp.calibration.calibrated(), name
        assert imp.calibration.get_raw_value(123.75) == 123.75, name


def test_completeReset_decouples_the_captured_luts_before_the_ranges_are_rebuilt(world):
    """Why `getLuts()`'s clone is belt-and-braces in PyFiji.

    `setStack` runs `completeReset` **before** `resetDisplayRanges`, and `completeReset`
    replaces every entry of `imp.luts` with a fresh default — so the objects
    `StackConverter:196` captured are no longer the ones the reset writes to, clone or not.
    The clone is kept because `getLuts()` makes one (`CompositeImage.java:582`), and this is
    the proof that dropping it would currently change nothing: `build/mutate92.py`'s number 31.
    """
    imp = survey.make_image("cmp8")
    captured = list(imp.luts)                      # references, deliberately
    composite_image.complete_reset(imp)
    assert all(a is not b for a, b in zip(captured, imp.luts))
    before = [(l.min, l.max) for l in captured]
    composite_image.reset_display_ranges(imp)
    assert [(l.min, l.max) for l in captured] == before


def test_the_calibrated_test_at_220_can_no_longer_fail_without_a_global_calibration(world):
    """`StackConverter.java:220`'s `else if (!cal.calibrated())` is **dead in PyFiji's world**.

    `cal` is `imp.getCalibration()`, and with no global calibration that is the live object —
    which `setStack` -> `setType` has just disabled. ij1 keeps the branch live because
    `getCalibration()` returns a *copy* when a global calibration is in force
    (`ImagePlus.java:2731-2734`), and ADR 0007 moved that static to application state, so
    PyFiji has none to set.

    So the mutant that replaces the `elif` with a bare `else` is inert — and that is a fact
    about the reachable world, not about the transcription. `build/mutate92.py`'s number 36.
    """
    for name in ("stcal8", "sts16", "st8", "strgb"):
        imp = survey.make_image(name)
        cal = imp.calibration
        StackConverter(imp).convert_to_gray32()
        assert not cal.calibrated(), name
    assert not hasattr(image_plus, "global_calibration"), (
        "if a global calibration ever lands, :220 stops being dead and this test says so")


def test_setCalibration_runs_setImage_on_the_copy_it_installs(world):
    """`ImagePlus.java:2747-2748` — copy, then `setImage`.

    Both halves matter, and `make_image` cannot show the second: a fresh `ImagePlus`'s
    calibration already carries the right bit depth, because ij1's `Calibration(ImagePlus)`
    constructor sets it (`Calibration.java:83-86`) and `getCalibration` builds one that way
    (`:2736-2737`). So the case that separates them is a calibration built for a **different**
    image — which `setImage` corrects and disables where the bit depths disagree.
    """
    eight = ImagePlus.from_array("a", np.zeros((3, 4), np.uint8))
    borrowed = eight.calibration.copy()
    borrowed.set_function(0, (100.0, 0.5), "OD")
    assert borrowed.bit_depth == 8 and len(borrowed.c_table()) == 256
    sixteen = ImagePlus.from_array("b", np.zeros((3, 4), np.uint16))
    sixteen.set_calibration(borrowed)
    # `newBitDepth(16) != bitDepth(8)` and 8 is not UNKNOWN, so it disables — and takes the
    # unit with it, because the type is not GRAY32.
    assert sixteen.calibration.bit_depth == 16
    assert not sixteen.calibration.calibrated()
    assert sixteen.calibration.value_unit == calibration.DEFAULT_VALUE_UNIT
    # And the caller's object is untouched, which is what the copy is for.
    assert borrowed.calibrated() and borrowed.value_unit == "OD"


def test_the_table_scan_narrows_its_query_to_float32(world):
    """`Calibration.java:449` — `float fvalue = (float)value;` before the loop.

    Narrow enough to need a computed witness: the table is float32 on both sides, so the
    narrowing only changes the answer when the query sits within half a float32 ulp of a
    midpoint between two entries more than an ulp apart. `2.0049975514411926` against
    `exprec`'s entries 0 and 1 is such a value — float64 picks index 1, float32 picks 0.

    **And numpy narrows it anyway**, which is worth knowing rather than relying on: a Python
    `float` scalar against a `float32` array stays in float32 under value-based casting, so a
    transcription that dropped the cast would agree here by accident. A `np.float64` scalar is
    what promotes the array, and that is what the mutation harness uses.
    """
    cal = calibration.Calibration(bit_depth=8, function=curve_fitter.EXP_RECOVERY,
                                 coefficients=(10.0, 0.001, 2.0))
    table = cal.c_table()
    v = 2.0049975514411926
    assert cal.get_raw_value(v) == 0
    assert int(np.argmin(np.abs(np.float64(v) - table.astype(np.float64)))) == 1
    row = next(r for r in survey.read_reference()
               if r["group"] == "cal" and r["door"] == "exprec"
               and r["arg"] == "2.0049975514411926")
    assert row["answer"].split("|")[-1] == "0"


def test_IJ_setMinAndMax_maps_through_the_calibration(world):
    """`IJ.java:1405-1414` — `getRawValue` on both bounds before `setDisplayRange`.

    Unreachable *through the 32-bit conversion*, because the calibration is `NONE` by the time
    it is called (see the inertness note in `build/mutate92.py`). It is public API, so it is
    asserted directly: on a calibrated image the mapping is the whole difference between this
    method and `imp.set_display_range`.
    """
    imp = ImagePlus.from_array("s", np.full((3, 4), 1000, np.uint16))
    cal = calibration.Calibration()
    cal.set_function(0, (100.0, 0.5), "OD")
    imp.set_calibration(cal)
    IJ.set_min_and_max(imp, 600.0, 32867.5)
    # `(v - 100) / 0.5`, rounded on the way into a 16-bit image's LUT.
    assert imp.display_range() == (1000.0, 65535.0)
    imp.set_display_range(600.0, 32867.5)
    assert imp.display_range() == (600.0, 32868.0), "no mapping, and 16-bit rounds"


def test_IJ_setMinAndMax_refuses_the_per_channel_arm_by_name(world):
    """`:1411-1412`'s `else` reaches `ImagePlus.setDisplayRange(min, max, int)`, which rewrites
    an RGB image's pixels one channel at a time. No transcribed command sends anything but 7,
    so it raises rather than silently collapsing onto the whole-image path — those write
    different pixels.
    """
    imp = ImagePlus.from_array("s", np.zeros((3, 4), np.uint32),
                               image_type=COLOR_RGB)
    with pytest.raises(NotTranscribed, match="per-channel"):
        IJ.set_min_and_max(imp, 0, 255, 4)


# ---------------------------------------------------------------------------
# Tier 4 — the row runs, and the seven that still do not
# ---------------------------------------------------------------------------

def test_the_row_runs_and_every_one_of_the_nine_type_labels_is_built_now(world):
    """Two of nine until [#365](https://github.com/aseeber/PyFiji/issues/365), and nine of
    nine after it.

    This asserted the other seven raise `NotTranscribed`, which is the claim that ticket
    retired: five of them now reproduce ij1's own *Supported Conversions* refusal, and
    `16-bit` and `RGB Color` convert. What is kept is the half this file is actually about —
    that `32-bit`'s own row runs on the reference's specimen — plus the registration, which
    `command_survey.is_built` cannot see the shape of because `Converter` is one class under
    nine labels.
    """
    from pyfiji.ij1 import executer

    assert converter.BUILT_LABELS == converter.LABELS
    for label in converter.LABELS:
        assert label in executer.COMMANDS, label
    imp = survey.make_image("b16")
    WindowManager.set_current_image(imp)
    executer.run("32-bit")
    assert imp.image_type == GRAY32


def test_the_row_raises_nothing_by_name_on_any_transcribed_click(world):
    """Every specimen the reference drives through the command door either converts or
    refuses the way ij1 refuses — no `NotTranscribed` anywhere. The second such row since
    #91's `Concatenate...`.
    """
    rows = [r for r in survey.read_reference() if r["group"] == "cmd"]
    cmd_index = -1
    refused = []
    for r in survey.read_reference():
        if r["group"] != "cmd":
            continue
        cmd_index += 1
        got = survey.pyfiji_row(r, cmd_index)
        if got["outcome"] == "REFUSED":
            refused.append((r["specimen"], got.get("answer")))
    assert refused == []
    assert len(rows) == 26
