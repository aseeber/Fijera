"""`Process ▸ Image Calculator...` — 1040 measured rows, and the rules behind them.

The reference is `docs/wayfinder/image-calculator-reference.tsv`, measured from ij1 1.54p
under `jjs` with no Fiji running (`tools/image_calculator_reference.js`), and
`tools/image_calculator_survey.py --compare` is the comparison. The first test here is
that comparison; everything after it is a rule the reference pins only in aggregate.

WHY THE UNIT TESTS EXIST BESIDE A CELL-FOR-CELL COMPARISON
==========================================================

A 1040-row digest match is strong evidence and a poor *localiser*: it says the whole
pipeline agrees and not which of `getOperator`, the type promotion, the coercion or the
blitter is load-bearing on which row. #85's finding — *"a factor-sensitivity check is not a
discrimination check"* — applies to a reference as much as to a sweep, so each rule the
findings doc names gets an assertion that would fail alone.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import image_calculator_survey as survey          # noqa: E402

from pyfiji.ij1 import (blitter, calibration, executer, image_calculator,  # noqa: E402
                        image_plus, image_processor, prefs, type_converter, undo)
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                               # noqa: E402


@pytest.fixture(autouse=True)
def _defaults():
    """No preferences file, which is the state the `jjs` reference ran in.

    `FloatBlitter.divideByZeroValue` held its `POSITIVE_INFINITY` default there because
    nothing loaded `IJ_Prefs.txt`; the team's own file happens to record the same value, so
    the reference describes both — but a test that inherited another test's `prefs.set`
    would agree by accident. See `prefs.DIV_BY_ZERO_VALUE`.
    """
    prefs.reset()
    yield
    prefs.reset()


def _plane(pixels, image_type=None, **kw):
    """A bare `Plane` over one 2-D array, for the rules that need no image."""
    a = np.asarray(pixels)
    if image_type is None:
        image_type = image_plus.type_for_dtype(a.dtype)
    return image_processor.Plane(a, image_type, **kw)


# ---------------------------------------------------------------------------
# 1. The reference
# ---------------------------------------------------------------------------

def test_every_cell_of_the_1170_row_reference_agrees_with_ij1():
    """The whole surface: 18 pairs x 13 operators x 5 modifier combinations.

    Ten columns per row, and each is a different claim — `returned` is object identity,
    `after1_md5` is whether `img1` was written, `out_md5` is every slice of the result,
    `probes` is five hand-readable coordinates, and `bits`/`w`/`h`/`slices` are the four
    ways the output's shape can be decided. `in1_md5`/`in2_md5` are checked first, so an
    edited specimen generator turns this red rather than re-baselining everything under it.

    **715 of the rows return a new image and 455 return `img1` itself**, so the in-place
    path is not an edge case and `after1_md5` is what separates it from a no-op: a
    transcription that created a new image every time would match `out_md5` everywhere.
    """
    rows = survey.read_reference()
    assert len(rows) == 1170
    findings = survey.compare(rows)
    assert findings == [], survey.report(findings, len(rows)) or "see above"


def test_the_reference_covers_every_operator_and_every_modifier_combination():
    """A completeness check on the *reference*, not on PyFiji.

    #85's lesson again: the comparison above is only as strong as what was swept, and a
    reference that had quietly lost a pair or an operator would still report *"every cell
    agrees"*. So the shape is asserted — 16 pairs, 13 operators, 5 modifier strings, and
    every one of the 1040 products present exactly once.
    """
    rows = survey.read_reference()
    pairs = {(r["img1"], r["img2"]) for r in rows}
    assert len(pairs) == 18
    assert {r["operator"] for r in rows} == set(image_calculator.OPERATORS)
    modifiers = {r["options"][len(r["operator"]):].strip() for r in rows}
    assert modifiers == {"", "create", "32-bit", "create 32-bit", "stack"}
    assert len(rows) == 18 * 13 * 5
    assert len({(r["img1"], r["img2"], r["options"]) for r in rows}) == 1170
    # And every row ran: a `THREW` row would have been recorded rather than raising, so
    # the reference itself could carry a failure that `compare` would faithfully match.
    assert {r["outcome"] for r in rows} == {"OK"}


def test_the_four_appended_pairs_each_close_an_arm_the_digests_could_not_see():
    """Two rounds of widening, four pairs, and **not one of them found a bug**.

    Round one, the transcription pass: the first fourteen pairs had no 16-bit *destination*
    against a source of another type, so `TypeConverter.convertFloatToShort`,
    `convertToShort`'s RGB branch and `ShortProcessor.copyBits`' `temporaryFloat` had no
    row between them. `a16 / a32` and `a16 / rgb`.

    Round two, the mutation pass — which is the only thing that could have asked:

    * **`rgb / rgb` is the only pair with a non-grey RGB source.**
      `ColorProcessor.copyBits` converts with `convertToRGB`, which for any non-RGB source
      ends in `new ColorProcessor(byteImage)` through the grey ramp — so `r==g==b`, and
      swapping the red and blue extractions in `ColorBlitter`'s per-sample loop changed
      nothing on 1040 rows of digests.
    * **`a8 / stack8` is a single image against a stack**, the *second* disjunct of
      `processStack && (size1>1||size2>1)` (`:153`). `stack8 / a8` and `stack8 / stack8`
      both satisfy the first, so `doStackOperation` with `size1==1` had no row.

    Appended and never inserted: the rows above have to come back byte-identical or the
    re-run was a re-baselining, which is what these index assertions pin.
    """
    rows = survey.read_reference()
    appended = [("a16", "a32"), ("a16", "rgb"), ("rgb", "rgb"), ("a8", "stack8")]
    for i, pair in enumerate(appended):
        at = 910 + i * 65
        assert (rows[at]["img1"], rows[at]["img2"]) == pair, at
    sixteen_bit_dst = {(r["img1"], r["img2"]) for r in rows
                       if survey.specimen(r["img1"]).bit_depth() == 16}
    assert ("a16", "a32") in sixteen_bit_dst and ("a16", "rgb") in sixteen_bit_dst
    # The claim that makes `rgb / rgb` worth 65 rows: every *other* RGB source is grey by
    # the time a blitter sees it, so those rows cannot tell the three samples apart.
    from pyfiji.ij1 import color_processor
    grey_source = image_processor.convert_to_rgb(_plane(np.array([[17, 200]], np.uint8)))
    assert color_processor.is_grayscale(grey_source.pixels)
    assert not color_processor.is_grayscale(survey.specimen("rgb").plane())


# ---------------------------------------------------------------------------
# 2. getOperator's substring scan
# ---------------------------------------------------------------------------

def test_xor_is_tested_first_because_XOR_contains_OR():
    """`ImageCalculator.java:131-132`, and it is the reason the special case exists.

    Without it the ordinary scan finds `"or"` at index 5 and every XOR becomes an OR — a
    wrong answer on 80 rows of the reference, all of them plausible.
    """
    assert image_calculator.get_operator("XOR") == 6
    assert image_calculator.get_operator("OR") == 5
    assert image_calculator.LC_OPERATORS[5] == "or"
    assert "or" in "xor", "the collision the special case is for"
    # And the special case is checked before the loop rather than reordering it: `xor`
    # itself is still at index 6 of the table, so a transcription that merely moved `xor`
    # ahead of `or` in the tuple would return the wrong *index*.
    assert image_calculator.LC_OPERATORS[6] == "xor"


def test_all_thirteen_operator_labels_scan_to_their_own_index():
    """The table is not the labels lowercased and the round trip is what says so."""
    for i, label in enumerate(image_calculator.OPERATORS):
        assert image_calculator.get_operator(label) == i, label
    # Six of the thirteen tokens are not a prefix of their label at all.
    assert image_calculator.LC_OPERATORS[12] == "zero"
    assert "zero" not in image_calculator.OPERATORS[12].lower()[:5]
    assert image_calculator.get_operator("Transparent-zero") == 12


def test_no_modifier_matches_an_operator_token():
    """The scan is over the **whole** option string, so a modifier that matched would pick
    an operator out of thin air. `"stack"` is the near miss — it contains `ack`, not `add`.
    """
    for modifier in ("create", "32-bit", "float", "stack", "create 32-bit"):
        assert image_calculator.get_operator(modifier) == -1, modifier
    for label in image_calculator.OPERATORS:
        for modifier in ("", " create", " 32-bit", " create 32-bit", " stack"):
            assert image_calculator.get_operator(label + modifier) == \
                image_calculator.get_operator(label), label + modifier


def test_the_first_match_wins_and_an_unknown_operator_raises():
    """`break` on the first hit (`:137`), so it is not the leftmost in the string."""
    # `"subtract and add"` is **Add**, not Subtract: `add` is `LC_OPERATORS[0]` and the
    # loop breaks on it, so the leftmost token in the *string* loses to the first token in
    # the *table*. A scan that returned the leftmost match would give 1 here.
    assert image_calculator.get_operator("subtract and add") == 0
    assert image_calculator.get_operator("nonsense") == -1
    with pytest.raises(ValueError, match="No valid operator"):
        image_calculator.run(_grey8("a"), _grey8("b"), "nonsense")


def test_the_three_flags_are_substring_tests_on_the_original_case():
    """`:105-107`, and `getOperator` lowercases only a **local** copy (`:129`).

    So `"Add Create"` does not create a window, and `floatResult` tests `"32"` rather than
    `"32-bit"` — any option string with those two digits in it asks for a float result.
    """
    a, b = _grey8("a"), _grey8("b")
    assert image_calculator.run(a, b, "Add Create") is a, "Create with a capital C"
    a, b = _grey8("a"), _grey8("b")
    assert image_calculator.run(a, b, "Add 320").bit_depth() == 32, '"32" is the test'
    a, b = _grey8("a"), _grey8("b")
    assert image_calculator.run(a, b, "Add float").bit_depth() == 32, '"float" too'


def test_a_null_argument_is_silent_where_a_bad_operator_raises():
    """`:101` returns null and `:103-104` throws. Two kinds of bad argument, two answers."""
    a = _grey8("a")
    assert image_calculator.run(None, a, "Add") is None
    assert image_calculator.run(a, None, "Add") is None
    assert image_calculator.run(a, a, None) is None


# ---------------------------------------------------------------------------
# 3. What decides the output type — the reference's aggregate, localised
# ---------------------------------------------------------------------------

def _grey8(title, value=10, shape=(4, 4)):
    return ImagePlus.from_array(title, np.full(shape, value, np.uint8))


def _grey32(title, value=1.0, shape=(4, 4)):
    return ImagePlus.from_array(title, np.full(shape, value, np.float32))


def test_32_bit_without_create_still_returns_a_new_image():
    """`:148-149` promotes `createWindow` whenever the inputs are not **both** 32-bit.

    So the five modifier strings are four behaviours, and "in place" is unavailable the
    moment `32-bit` appears — unless both inputs already are.
    """
    a, b = _grey8("a"), _grey8("b")
    res = image_calculator.run(a, b, "Add 32-bit")
    assert res is not a and res.bit_depth() == 32
    # Both 32-bit: the second clause is false, so in place is back.
    c, d = _grey32("c"), _grey32("d")
    assert image_calculator.run(c, d, "Add 32-bit") is c


def test_a_signed_16_bit_calibration_forces_float_for_every_option_string():
    """`:146-147`, tested before anything else and before the option string is consulted.

    A transcription that read the output type off the options is wrong on any image
    `Image ▸ Properties` has marked signed — all five of the reference's `signed16 / b16`
    modifier rows come back 32-bit, the bare one included.
    """
    for options in ("Add", "Add create", "Add 32-bit", "Add create 32-bit", "Add stack"):
        a = ImagePlus.from_array("s", np.full((4, 4), 100, np.uint16))
        a.calibration.set_signed_16bit()
        b = ImagePlus.from_array("b", np.full((4, 4), 1, np.uint16))
        res = image_calculator.run(a, b, options)
        assert res.bit_depth() == 32, options
        assert res is not a, options
    # And it is `img2`'s calibration too, not only `img1`'s — the `||` at `:146`.
    a = ImagePlus.from_array("a", np.full((4, 4), 100, np.uint16))
    b = ImagePlus.from_array("b", np.full((4, 4), 1, np.uint16))
    b.calibration.set_signed_16bit()
    assert image_calculator.run(a, b, "Add").bit_depth() == 32


def test_the_calibration_table_is_what_makes_a_signed_image_start_at_minus_32768():
    """`ImagePlus.getProcessor:982-985` installs it and `convertShortToFloat:235` reads it.

    Without the table those 65 reference rows would come back at 0 and every one would be
    wrong in the same direction — the kind of agreement that reads as correct.
    """
    a = ImagePlus.from_array("s", np.zeros((2, 2), np.uint16))
    assert a.processor().c_table is None, "uncalibrated: no table"
    a.calibration.set_signed_16bit()
    table = a.processor().c_table
    assert table is not None and len(table) == 65536
    assert table[0] == -32768.0 and table[65535] == 32767.0
    b = ImagePlus.from_array("b", np.zeros((2, 2), np.uint16))
    res = image_calculator.run(a, b, "Add")
    assert res.plane()[0, 0] == -32768.0


def test_the_16_bit_table_takes_every_curve_fitter_arm_inside_the_gate():
    """`Calibration.make16BitCTable` (`:387-394`), and #92 is what made it general.

    This test used to assert the opposite — that `STRAIGHT_LINE` was the only arm and
    anything else inside `STRAIGHT_LINE..EXP_RECOVERY` raised. That was the right trade for
    #86, whose only calibrated specimen was signed 16-bit; #92 puts *any* calibration through
    the table (`Image ▸ Type ▸ 32-bit` installs `getCTable()` on every slice), so the gate ij1
    wrote is now the gate PyFiji has.

    A function **outside** the range still returns `None`, as ij1's own `else` does.
    """
    cal = calibration.Calibration(bit_depth=16, function=calibration.NONE)
    assert cal.c_table() is None and not cal.calibrated()
    # POLY3 — `p[0] + x*(p[1] + x*p[2])`'s three-coefficient sibling, inside the gate.
    cal = calibration.Calibration(bit_depth=16, function=2, coefficients=(1.0, 2.0, 3.0, 4.0))
    table = cal.c_table()
    assert table is not None and len(table) == 65536 and table.dtype == np.float32
    assert table[0] == np.float32(1.0)
    assert table[1] == np.float32(1.0 + 1 * (2.0 + 1 * (3.0 + 1 * 4.0)))
    # Above the gate: `UNCALIBRATED_OD` is 21 and `make16BitCTable` has no arm for it, so a
    # 16-bit image carrying one gets **no table at all** — where an 8-bit one gets 256 entries.
    od16 = calibration.Calibration(bit_depth=16, function=calibration.UNCALIBRATED_OD)
    assert od16.c_table() is None
    od8 = calibration.Calibration(bit_depth=8, function=calibration.UNCALIBRATED_OD)
    assert len(od8.c_table()) == 256


def test_stack_on_single_plane_images_is_inert_and_stays_in_place():
    """`processStack && (size1>1||size2>1)` (`:153`) — the modifier alone is not enough."""
    a, b = _grey8("a"), _grey8("b")
    res = image_calculator.run(a, b, "Add stack")
    assert res is a and a.plane()[0, 0] == 20


def test_an_rgb_img2_converts_the_result_and_an_rgb_img1_does_not():
    """`:256-258` versus `:266-267` — the asymmetry the reference records as 32 against 24.

    `rgb` is about **`ip2` alone**, so `a8 / rgb` with `32-bit` gives a 32-bit answer and
    `rgb / a8` with `32-bit` gives a 24-bit one. The condition looks symmetric and is not.
    """
    rows = survey.read_reference()
    forward = [r for r in rows
               if (r["img1"], r["img2"], r["options"]) == ("a8", "rgb", "Add 32-bit")]
    reverse = [r for r in rows
               if (r["img1"], r["img2"], r["options"]) == ("rgb", "a8", "Add 32-bit")]
    assert forward[0]["bits"] == "32" and reverse[0]["bits"] == "24"


def test_the_float_conversion_of_an_rgb_result_is_unreachable_in_place():
    """`:266-267`'s in-place arm cannot be reached, and the proof is arithmetic.

    `floatResult && rgb` means `img2` is 24-bit, so `:148-149`'s
    `!(img1.getBitDepth()==32 && img2.getBitDepth()==32)` is true and `createWindow` was
    already forced. Which is fortunate: ij1 would rebind `ip1` to a new processor and then
    `updateAndDraw` the old one, losing the conversion.
    """
    rows = survey.read_reference()
    rgb_source = [r for r in rows if r["img2"] == "rgb" and "32" in r["options"]]
    # Three pairs have an RGB `img2` (`a8 / rgb`, `a16 / rgb` and `rgb / rgb`), two of the
    # five modifier strings carry `32`, and there are 13 operators.
    assert len(rgb_source) == 3 * 2 * 13
    assert {r["returned"] for r in rgb_source} == {"new"}, "never in place"


# ---------------------------------------------------------------------------
# 4. The coercion — §1 of the findings doc
# ---------------------------------------------------------------------------

def test_a_byte_destination_scales_its_source_and_a_short_destination_does_not():
    """`ByteProcessor.java:497` passes `true`; `ShortProcessor.java:458` passes `false`.

    One word, two files, no comment on either — and the same two images in opposite
    directions give two different arithmetics because of it.
    """
    src16 = _plane(np.array([[0, 1000, 65535, 300]], np.uint16))
    into8 = _plane(np.zeros((1, 4), np.uint8))
    result = image_processor.copy_bits(into8, src16, 0, 0, blitter.COPY)
    # Scaled by the source's own 0..65535 range: 256/(65535-0+1) = 1/256.
    assert list(result.pixels[0]) == [0, 4, 255, 1]
    src8 = _plane(np.array([[0, 4, 255, 1]], np.uint8))
    into16 = _plane(np.zeros((1, 4), np.uint16))
    back = image_processor.copy_bits(into16, src8, 0, 0, blitter.COPY)
    assert list(back.pixels[0]) == [0, 4, 255, 1], "not scaled: the numbers survive"


def test_the_display_range_of_the_source_is_an_input_nothing_names():
    """The consequence of that `true`: an 8-bit result depends on `img2`'s window.

    No argument of Image Calculator mentions a display range and `ImageCalculator.java`
    never names one. `docs/wayfinder/image-calculator.md`'s closing section names this as
    the largest gap in the evidence, because the reference sweeps one range per specimen.
    """
    into8 = _plane(np.zeros((1, 3), np.uint8))
    src = _plane(np.array([[0, 500, 1000]], np.uint16))
    wide = image_processor.copy_bits(into8.like(np.zeros((1, 3), np.uint8)),
                                    src, 0, 0, blitter.COPY)
    narrow = image_processor.copy_bits(into8.like(np.zeros((1, 3), np.uint8)),
                                      src.like(src.pixels, dmin=0.0, dmax=500.0),
                                      0, 0, blitter.COPY)
    assert list(wide.pixels[0]) != list(narrow.pixels[0])
    assert list(narrow.pixels[0]) == [0, 255, 255], "clamped by the narrower window"


def test_multiply_and_divide_with_a_32_bit_source_route_through_float():
    """`ByteProcessor.java:491` and `ShortProcessor.java:452` — two of fifteen modes.

    The condition is about the **source's** bit depth, so adding an 8-bit image to a 32-bit
    one scales the source to 0..255 first while multiplying them is computed in float. A
    transcription with one coercion per destination type is right on thirteen modes.
    """
    src32 = _plane(np.array([[0.0, 2.0, 1000.0, 0.5]], np.float32))
    dst = _plane(np.array([[10, 10, 10, 10]], np.uint8))
    product = image_processor.copy_bits(dst, src32, 0, 0, blitter.MULTIPLY)
    # In float: 10*0, 10*2, 10*1000, 10*0.5 — then `setPixels` rounds and clamps.
    assert list(product.pixels[0]) == [0, 20, 255, 5]
    # ADD on the same pair does *not*: the source is scaled to 0..255 by its own
    # -0..1000 range first, so 2.0 becomes 1 and not 2.
    dst = _plane(np.array([[10, 10, 10, 10]], np.uint8))
    summed = image_processor.copy_bits(dst, src32, 0, 0, blitter.ADD)
    assert list(summed.pixels[0]) == [10, 11, 265 - 10, 10]


def test_a_32_bit_source_truncates_into_16_bits_rather_than_rescaling():
    """`convertToShort(false)`'s second arm, `TypeConverter.java:183` — the reference's
    `a16 / a32` `Copy` row records 1e6 arriving as 65535 and -1000.5 as 0."""
    src32 = _plane(np.array([[-1000.5, 0.0, 1.0, 1e6]], np.float32))
    dst = _plane(np.zeros((1, 4), np.uint16))
    out = image_processor.copy_bits(dst, src32, 0, 0, blitter.COPY)
    assert list(out.pixels[0]) == [0, 0, 1, 65535]


def test_an_rgb_source_into_16_bits_goes_via_the_weighted_8_bit_mean():
    """`convertToShort`'s RGB arm is **two** conversions (`:151-152`), so the answer is
    capped at 255 — it is not an RGB-to-16-bit conversion at all."""
    from pyfiji.ij1 import color_processor
    packed = color_processor.pack_rgb(np.array([[[31, 13, 5], [255, 255, 255]]], np.uint8))
    src = _plane(packed, image_plus.COLOR_RGB)
    dst = _plane(np.zeros((1, 2), np.uint16))
    out = image_processor.copy_bits(dst, src, 0, 0, blitter.COPY)
    assert list(out.pixels[0]) == [16, 255], "49/3 truncates to 16; white caps at 255"


def test_convert_to_rgb_goes_through_the_palette_and_the_grey_ramp_is_the_identity():
    """`TypeConverter.java:252-253` — `new ColorProcessor(ip2.createImage())` draws the
    8-bit plane through its `IndexColorModel`, so the palette decides the answer.

    On the default ramp every entry is `r=g=b=i` and the round trip is the identity, which
    is why `rgb / a8` records what a plain grey-to-grey copy would; an inverting LUT makes
    the same rows come out inverted, and that is the line a reader misses.
    """
    from pyfiji.ij1 import lut
    grey = _plane(np.array([[0, 17, 255]], np.uint8))
    out = type_converter.convert_to_rgb(grey)
    assert [int(v) & 0xFFFFFF for v in out.pixels[0]] == [0x000000, 0x111111, 0xFFFFFF]
    inverted = grey.like(grey.pixels, palette=lut.inverting().palette)
    out = type_converter.convert_to_rgb(inverted)
    assert [int(v) & 0xFFFFFF for v in out.pixels[0]] == [0xFFFFFF, 0xEEEEEE, 0x000000]


def test_the_float_conversion_is_the_only_one_that_takes_the_calibration_table():
    """`ImageProcessor.java:2496` passes `cTable`; the other three pass nothing."""
    table = np.arange(65536, dtype=np.float32) - 32768.0
    p = _plane(np.array([[0, 1]], np.uint16), c_table=table)
    assert list(image_processor.convert_to_float(p).pixels[0]) == [-32768.0, -32767.0]
    # convertToShort and convertToByte ignore it — the same plane, no shift.
    assert list(image_processor.convert_to_short(p, False).pixels[0]) == [0, 1]
    # And a 256-long table on a 16-bit plane takes the *uncalibrated* arm rather than
    # raising or truncating: `cTable.length==65536` is a second condition (`:235`).
    short_table = np.zeros(256, np.float32)
    q = _plane(np.array([[0, 1]], np.uint16), c_table=short_table)
    assert list(image_processor.convert_to_float(q).pixels[0]) == [0.0, 1.0]


def test_convert_to_float_processor_duplicates_where_convert_to_float_does_not():
    """`ImageProcessor.java:2546-2552` versus `TypeConverter.java:198-199`.

    Load-bearing on the `temporaryFloat` path: it converts the *destination* and then blits
    into the copy, so a shared array would write the destination twice.
    """
    p = _plane(np.array([[1.0, 2.0]], np.float32))
    assert image_processor.convert_to_float(p) is p, "the same object"
    dup = image_processor.convert_to_float_processor(p)
    assert dup is not p and dup.pixels is not p.pixels
    dup.pixels[0, 0] = 99.0
    assert p.pixels[0, 0] == 1.0


# ---------------------------------------------------------------------------
# 5. The blitters — §2 and §3 of the findings doc
# ---------------------------------------------------------------------------

def test_short_multiply_overflows_int32_so_two_bright_images_go_black():
    """`(srcPixels[i]&0xffff)*(pixels[j]&0xffff)` is an **int** multiply, 65535 squared is
    4,294,836,225, and `if (dst<0) dst = 0` on the next line turns saturation into zero.

    Measured at `(6,0)` of every 16-bit reference row. `ByteBlitter`'s MULTIPLY cannot
    reach it — 255 squared is 65025 — so the two integer blitters are not one
    implementation with a width substituted.
    """
    dst = np.array([[65535, 300, 32767]], np.uint16)
    src = np.array([[65535, 2, 65535]], np.uint16)
    blitter.short_blit(dst, src, 0, 0, blitter.MULTIPLY)
    assert list(dst[0]) == [0, 600, 65535], "wraps to 0; 2^31-2^15 clamps normally"
    # ADD at the same pixel saturates, which is what makes the 0 a finding rather than
    # an arithmetic accident.
    dst = np.array([[65535]], np.uint16)
    blitter.short_blit(dst, np.array([[65535]], np.uint16), 0, 0, blitter.ADD)
    assert dst[0, 0] == 65535


def test_integer_divide_by_zero_is_the_type_s_maximum_and_not_zero():
    """255 on 8-bit (`ByteBlitter.java:125-126`), 65535 on 16-bit (`ShortBlitter.java:101-102`),
    255 **per sample** on RGB (`ColorBlitter.java:111-113`) — and unconditionally, with no
    preference anywhere near it. The float blitter is the only one that has a choice."""
    d8 = np.array([[7]], np.uint8)
    blitter.byte_blit(d8, np.array([[0]], np.uint8), 0, 0, blitter.DIVIDE)
    assert d8[0, 0] == 255
    d16 = np.array([[7]], np.uint16)
    blitter.short_blit(d16, np.array([[0]], np.uint16), 0, 0, blitter.DIVIDE)
    assert d16[0, 0] == 65535
    drgb = np.array([[0xFF010203]], np.uint32)
    blitter.color_blit(drgb, np.array([[0xFF000000]], np.uint32), 0, 0, blitter.DIVIDE)
    assert int(drgb[0, 0]) & 0xFFFFFF == 0xFFFFFF


def test_the_div_by_zero_preference_reaches_the_pixels_and_its_default_disables_it():
    """`FloatBlitter.java:14-18` and `:51`, and the two arms give different pixels.

    ij1's default is `POSITIVE_INFINITY`, which makes `!Float.isInfinite(...)` false and
    turns the special case **off** — so the shipped behaviour is IEEE division. The team's
    own file records that default, which is why the reference describes their install too.
    """
    dst = np.array([[6.0, -6.0, 0.0]], np.float32)
    src = np.zeros((1, 3), np.float32)
    blitter.float_blit(dst, src, 0, 0, blitter.DIVIDE)
    assert dst[0, 0] == math.inf and dst[0, 1] == -math.inf and math.isnan(dst[0, 2])
    # The other arm, which no `IJ_Prefs.txt` in this repo reaches — hence the parameter.
    dst = np.array([[6.0, -6.0, 0.0]], np.float32)
    blitter.float_blit(dst, src, 0, 0, blitter.DIVIDE, divide_by_zero_value=-1.0)
    assert list(dst[0]) == [-1.0, -1.0, -1.0]


def test_float_max_value_is_rewritten_into_the_sentinel_that_disables_the_branch():
    """`FloatBlitter.java:16-17`, which quietly makes two stored values mean one thing.

    So a file saying `3.4028235E38` and one saying `Infinity` cannot be told apart from the
    pixels — and any *other* finite value turns the arm on.
    """
    prefs.set(prefs.DIV_BY_ZERO_VALUE, float(np.finfo(np.float32).max))
    assert blitter.divide_by_zero() == math.inf
    prefs.set(prefs.DIV_BY_ZERO_VALUE, 42.0)
    assert blitter.divide_by_zero() == 42.0
    prefs.reset()
    assert blitter.divide_by_zero() == math.inf, "ij1's own default"


def test_min_and_max_are_comparisons_and_not_numpys_minimum():
    """`if (src<dst) dst = src` (`FloatBlitter.java:126`) — false for NaN on either side.

    `np.minimum` propagates NaN, so it disagrees on both directions: a NaN destination
    stays and a NaN source is ignored. The float blitter is the only one where this can
    arise, and it is why the arm is a `where` rather than a `minimum`.
    """
    dst = np.array([[np.nan, 1.0]], np.float32)
    blitter.float_blit(dst, np.array([[1.0, np.nan]], np.float32), 0, 0, blitter.MIN)
    assert math.isnan(dst[0, 0]) and dst[0, 1] == 1.0
    assert math.isnan(float(np.minimum(np.float32(1.0), np.float32(np.nan))))
    # **And MAX, which is the same line with the comparison flipped.** Asserted separately
    # because the MIN half alone left `np.maximum` surviving a mutation pass — one arm of a
    # symmetric pair is not evidence about the other.
    dst = np.array([[np.nan, 1.0]], np.float32)
    blitter.float_blit(dst, np.array([[1.0, np.nan]], np.float32), 0, 0, blitter.MAX)
    assert math.isnan(dst[0, 0]) and dst[0, 1] == 1.0
    assert math.isnan(float(np.maximum(np.float32(1.0), np.float32(np.nan))))


def test_bitwise_modes_on_floats_go_through_javas_int_cast():
    """`(int)srcPixels[i] & (int)pixels[j]` (`FloatBlitter.java:104-109`), which is
    `float_processor.java_int`: truncation toward zero, NaN to 0, out of range saturating.
    """
    dst = np.array([[6.9, 5.0, 5.0]], np.float32)
    src = np.array([[3.9, np.nan, 1e30]], np.float32)
    blitter.float_blit(dst, src, 0, 0, blitter.AND)
    assert dst[0, 0] == 2.0, "6 & 3, truncated toward zero"
    assert dst[0, 1] == 0.0, "NaN becomes 0"
    # `1e30` saturates to `Integer.MAX_VALUE`, whose every low bit is 1, so `& 5` is 5.
    # `astype(np.int32)` would give `INT_MIN` — `0x80000000` — and `& 5` would be 0, which
    # is what makes this the discriminating case rather than a tautology.
    assert dst[0, 2] == 5.0


def test_the_two_modes_image_calculator_never_asks_for_are_refused_by_name():
    """`COPY_INVERTED` and `COPY_TRANSPARENT`: `getBlitterMode` returns thirteen of the
    fifteen (`:290-308`), and the four blitters answer these two four different ways.

    Refused rather than guessed, because the reference has no row for either and picking
    one of the four behaviours would be an unevidenced answer wearing a transcription's
    clothes.

    **Seven of the eight, since [#407](https://github.com/aseeber/PyFiji/issues/407).**
    `SurfacePlotter.makeSurfacePlot:221` is a caller of `ByteBlitter`'s
    `COPY_TRANSPARENT` arm, so that one cell is measured and built and
    `blitter.BYTE_REFUSED` is `COPY_INVERTED` alone. `MODES_NOT_REACHED` did not move,
    because it is a claim about `Image ▸ Calculator...` and not about this module — which
    is what the per-blitter tuples now make visible, and what the loop below reads instead
    of assuming the two are the same set.
    """
    assert blitter.MODES_NOT_REACHED == (blitter.COPY_INVERTED, blitter.COPY_TRANSPARENT)
    assert set(image_calculator.BLITTER_MODES).isdisjoint(blitter.MODES_NOT_REACHED)
    assert len(set(image_calculator.BLITTER_MODES)) == 13
    refused = ((blitter.byte_blit, np.uint8, blitter.BYTE_REFUSED),
               (blitter.short_blit, np.uint16, blitter.SHORT_REFUSED),
               (blitter.float_blit, np.float32, blitter.FLOAT_REFUSED),
               (blitter.color_blit, np.uint32, blitter.COLOR_REFUSED))
    for blit, zeros, modes in refused:
        for mode in blitter.MODES_NOT_REACHED:
            if mode not in modes:
                # The one built cell, and it must not raise.
                blit(np.zeros((1, 1), zeros), np.zeros((1, 1), zeros), 0, 0, mode)
                continue
            with pytest.raises(NotTranscribed, match="Blitter.COPY_"):
                blit(np.zeros((1, 1), zeros), np.zeros((1, 1), zeros), 0, 0, mode)
    # **Six refusals out of eight, counted rather than described** — seven until
    # [#563](https://github.com/aseeber/PyFiji/issues/563), which gave `ColorBlitter` its
    # `COPY_TRANSPARENT` arm because `SurfacePlotter.drawAxis:353-362` picks its blitter off
    # the destination's type and the destination is RGB whenever `:252-253` converted the
    # plot. So two of the four blitters answer that mode now and two still refuse it, and
    # the pair that refuses is exactly the pair no row reaches: 16- and 32-bit.
    #
    # `MODES_NOT_REACHED` is unchanged above and that is the point of the subtraction being
    # written this way: it is a claim about `ImageCalculator.getBlitterMode`, which still
    # asks for thirteen of fifteen, and the four `*_REFUSED` tuples are claims about what
    # has a caller anywhere. The two numbers have drifted apart by one more.
    assert sum(len(modes) for _b, _z, modes in refused) == 6


def test_the_rgb_blitter_re_imposes_the_alpha_byte_on_every_arithmetic_mode():
    """`0xff000000 +` at `ColorBlitter.java:135`, an addition rather than an `or`.

    The three copy modes assign the packed int whole and preserve whatever alpha arrived;
    every other mode rebuilds it opaque. Invisible on any path a file takes, because
    everything here packs `0xff` already.
    """
    dst = np.array([[0x00010203]], np.uint32)
    blitter.color_blit(dst, np.array([[0x00000000]], np.uint32), 0, 0, blitter.ADD)
    assert int(dst[0, 0]) == 0xFF010203
    dst = np.array([[0x00010203]], np.uint32)
    blitter.color_blit(dst, np.array([[0x00040506]], np.uint32), 0, 0, blitter.COPY)
    assert int(dst[0, 0]) == 0x00040506, "COPY assigns the int, alpha and all"


# ---------------------------------------------------------------------------
# 6. The size rules
# ---------------------------------------------------------------------------

def test_a_size_mismatch_writes_the_intersection_and_leaves_the_rest_alone():
    """The `Rectangle` prologue every blitter opens with, and the whole of how
    Image Calculator handles two different sizes in place.

    **The source's own width is its stride**, so a transcription that reshaped the source
    to the destination's width would agree on every same-size pair and fail all four
    `small8` rows.
    """
    dst = np.zeros((3, 4), np.uint8)
    src = np.array([[1, 2], [3, 4]], np.uint8)
    blitter.byte_blit(dst, src, 0, 0, blitter.COPY)
    assert dst.tolist() == [[1, 2, 0, 0], [3, 4, 0, 0], [0, 0, 0, 0]]
    # And the other direction: a source larger than the destination is read at its own
    # stride, so row 1 of the destination gets the source's row 1 and not its columns 2-3.
    dst = np.zeros((1, 2), np.uint8)
    blitter.byte_blit(dst, np.array([[1, 2, 3, 4]], np.uint8), 0, 0, blitter.COPY)
    assert dst.tolist() == [[1, 2]]


def test_create_new_image_is_the_minimum_on_each_axis_from_both_inputs():
    """`Math.min` per axis (`:279-280`), measured 5x4 from an 8x6 and a 5x4 in **both**
    orders — a result the size of either input alone would pass a same-size test."""
    big = ImagePlus.from_array("big", np.zeros((6, 8), np.uint8))
    small = ImagePlus.from_array("small", np.zeros((4, 5), np.uint8))
    for a, b in ((big, small), (small, big)):
        res = image_calculator.run(a, b, "Add create")
        assert (res.width, res.height) == (5, 4), f"{a.title} / {b.title}"
    # Mixed axes, which `min` per axis gets right and `min` of the areas does not.
    tall = ImagePlus.from_array("tall", np.zeros((9, 2), np.uint8))
    wide = ImagePlus.from_array("wide", np.zeros((2, 9), np.uint8))
    res = image_calculator.run(tall, wide, "Add create")
    assert (res.width, res.height) == (2, 2)


def test_insert_is_a_blit_and_therefore_a_coercion():
    """`ImageProcessor.java:1703-1705` — `copyBits(ip, x, y, COPY)`.

    So `createNewImage`'s apparently innocent paste **scales** a 16-bit plane into a byte
    processor, and the float arm above it is what avoids that for a 32-bit result.
    """
    dst = _plane(np.zeros((1, 2), np.uint8))
    out = image_processor.insert(dst, _plane(np.array([[0, 65535]], np.uint16)), 0, 0)
    assert list(out.pixels[0]) == [0, 255], "scaled, not truncated"


def test_create_processor_carries_the_range_on_two_types_and_not_on_the_third():
    """Three different rules in four overrides — `ByteProcessor.java:139-140` carries the
    range only when one had been set, where `ShortProcessor.java:185` and
    `FloatProcessor.java:238` carry it unconditionally and `ColorProcessor.java:99` never.
    """
    unset16 = _plane(np.array([[0, 500]], np.uint16))
    assert unset16.create_processor(1, 1).dmin == 0.0, "derived, then carried"
    set8 = _plane(np.zeros((1, 2), np.uint8), dmin=10.0, dmax=20.0)
    assert set8.create_processor(1, 1).dmin == 10.0
    unset8 = _plane(np.zeros((1, 2), np.uint8))
    assert unset8.create_processor(1, 1).dmin is None, "baseCM==null, so nothing carries"
    rgb = _plane(np.zeros((1, 2), np.uint32), image_plus.COLOR_RGB, dmin=1.0, dmax=2.0)
    assert rgb.create_processor(1, 1).dmin is None


# ---------------------------------------------------------------------------
# 7. Stacks
# ---------------------------------------------------------------------------

def _stack8(title, n=3):
    return ImagePlus.from_array(
        title, np.stack([np.full((2, 2), 10 * (i + 1), np.uint8) for i in range(n)]))


def test_without_the_stack_modifier_only_the_current_slice_is_written():
    """`doOperation` reads `img1.getProcessor()`, which is one slice — and the result keeps
    its slice count, so the reference's `stack8 / a8` bare row is `slices=3` with two of
    the three untouched."""
    a, b = _stack8("a"), _grey8("b", 5, (2, 2))
    assert image_calculator.run(a, b, "Add") is a
    assert a.plane(1, 1, 1)[0, 0] == 15
    assert a.plane(1, 2, 1)[0, 0] == 20, "slice 2 untouched"
    assert a.stack_size() == 3


def test_the_stack_modifier_writes_every_slice_and_create_collapses_to_one():
    """`doStackOperation` walks the slices (`StackProcessor.java:198-206`); `create` on a
    stack takes `doOperation`'s single-plane path instead and returns a one-slice image."""
    a, b = _stack8("a"), _grey8("b", 5, (2, 2))
    assert image_calculator.run(a, b, "Add stack") is a
    assert [int(a.plane(1, z, 1)[0, 0]) for z in (1, 2, 3)] == [15, 25, 35]
    c = _stack8("c")
    res = image_calculator.run(c, _grey8("d", 5, (2, 2)), "Add create")
    assert res is not c and res.stack_size() == 1


def test_a_single_image_against_a_stack_still_takes_the_stack_path():
    """`processStack && (size1>1||size2>1)` (`:153`) — the **second** disjunct.

    `a8 / stack8` is the reference's only pair that satisfies it alone, and even there the
    two paths compute the same pixels: `doStackOperation` with `size1==1` loops once over the
    one destination slice with img2's slice 1, which is what `doOperation` would have done.
    So the digests cannot tell them apart and a mutation dropping `size2>1` survived them.

    **What separates the paths is what else they do.** `doOperation` sets up undo and reports
    no progress; `doStackOperation` reports progress per slice and sets up no undo. So the
    progress calls are the witness that the fork went the right way.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.undo import Undo

    single, stack = _grey8("a", 10, (2, 2)), _stack8("s")
    IJ.progress.clear()
    Undo.setup(undo.NOTHING, None)
    assert image_calculator.run(single, stack, "Add stack") is single
    assert single.plane()[0, 0] == 20, "img2's slice 1"
    assert IJ.progress == [1.0, 1.0], "one slice, then the closing 1.0"
    assert Undo.what == undo.NOTHING, "the stack path sets up no undo"
    # Without the modifier the same pair takes `doOperation`: same pixels, no progress, and
    # an undo slot tagged FILTER.
    single = _grey8("a", 10, (2, 2))
    IJ.progress.clear()
    assert image_calculator.run(single, stack, "Add") is single
    assert single.plane()[0, 0] == 20, "the same pixels, which is why the digests agree"
    assert IJ.progress == [], "no progress at all"
    assert Undo.what == undo.FILTER


def test_two_stacks_of_different_depths_are_an_error_and_not_a_clamp():
    """`:198-201` — same depth, or image2 must be single. A dialog and a null."""
    from pyfiji.ij1.ij import IJ
    a, b = _stack8("a", 3), _stack8("b", 5)
    IJ.logs.clear()
    assert image_calculator.run(a, b, "Add stack") is a, "null, so :157-158 hands back a"
    assert IJ.logs[-1].startswith("<<error>> Image Calculator") and "same" in IJ.logs[-1]
    assert a.plane(1, 1, 1)[0, 0] == 10, "nothing written"


def test_the_create_arm_of_the_stack_path_refuses_by_name():
    """`duplicateStack` (`:310-347`), reachable through `"add create stack"` and through no
    menu path — and the 1040-row reference sweeps no option string that reaches it."""
    a, b = _stack8("a"), _grey8("b", 5, (2, 2))
    with pytest.raises(NotTranscribed, match="duplicateStack"):
        image_calculator.run(a, b, "Add create stack")
    rows = survey.read_reference()
    assert not [r for r in rows
                if "create" in r["options"] and "stack" in r["options"]]


def test_the_stack_path_reports_progress_on_ij1s_own_throttle():
    """`inc = nSlices/20` floored to 1 (`StackProcessor.java:195-196`), a report every
    `inc` slices, and 1.0 on the way out — so three slices report four times and forty
    report twenty-one."""
    from pyfiji.ij1.ij import IJ
    IJ.progress.clear()
    a, b = _stack8("a", 3), _grey8("b", 5, (2, 2))
    image_calculator.run(a, b, "Add stack")
    assert IJ.progress == [1 / 3, 2 / 3, 1.0, 1.0]
    IJ.progress.clear()
    c = ImagePlus.from_array("c", np.zeros((40, 2, 2), np.uint8))
    image_calculator.run(c, b, "Add stack")
    assert len(IJ.progress) == 21, "every second slice, then 1.0"


# ---------------------------------------------------------------------------
# 8. The row, and the display range
# ---------------------------------------------------------------------------

def test_the_row_is_registered_and_answers():
    """`Menus.java:206`. A `PlugIn` with `run(String)`, so ADR 0008's protocol fits and no
    `PlugInFilterRunner` is owed — the thing that still blocks `Find Maxima...`'s row."""
    assert "Image Calculator..." in executer.COMMANDS
    assert executer.answers("Image Calculator...")
    entry = executer.COMMANDS["Image Calculator..."]
    assert entry[0] is image_calculator.ImageCalculator


def test_a_click_with_a_stack_in_front_says_which_dialog_is_missing():
    """`IJ.setupDialog` (`:163`) is `PlugInFilter`'s and not this command's, so the menu
    arm refuses for a stack and works for a single image."""
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    a = _stack8("a")
    WindowManager.add_image(a)
    WindowManager.set_current_image(a)
    with pytest.raises(NotTranscribed, match="setupDialog"):
        image_calculator.ImageCalculator().calculate(a, a, False)
    WindowManager.reset()


def test_no_images_open_says_so_rather_than_raising():
    """`IJ.noImage()` at `:34`, which is the only feedback the row gives for it."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    IJ.logs.clear()
    assert image_calculator.ImageCalculator().run("") is None
    # **`IJ.noImage` passes a title**, `"No Image"` (`IJ.java:742-748`) — #92 corrected it
    # from a one-argument call, and the title is what makes the notice abort the macro.
    assert IJ.logs == ["<<error>> No Image: There are no images open"]


def test_reset_min_and_max_is_the_processors_method_and_not_resetDisplayRange():
    """`:268-269` calls `ip1.resetMinAndMax()`, which has none of
    `ImagePlus.resetDisplayRange`'s branches — so a 16-bit result gets the data range even
    on an install whose `Appearance` pane says 0..4095.

    And in PyFiji "unset" already means all four of `resetMinAndMax`'s per-type rules,
    which is the equivalence `image_plus.reset_min_and_max` claims. Asserted rather than
    argued: two spellings of one rule is how they drift.
    """
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    imp = ImagePlus.from_array("a", np.array([[100, 4000]], np.uint16))
    imp.set_display_range(1.0, 2.0)
    imp.reset_display_range()
    assert imp.display_range() == (0.0, 4095.0), "the Appearance branch"
    imp.set_display_range(1.0, 2.0)
    imp.reset_min_and_max()
    assert imp.display_range() == (100.0, 4000.0), "the data, whatever Appearance says"
    # The equivalence, per type: an unset range answers what each override stores.
    for arr, expected in ((np.array([[3, 250]], np.uint8), (0.0, 255.0)),
                          (np.array([[3, 250]], np.uint16), (3.0, 250.0)),
                          (np.array([[3.5, 250.5]], np.float32), (3.5, 250.5))):
        i = ImagePlus.from_array("x", arr)
        i.set_display_range(1.0, 2.0)
        i.reset_min_and_max()
        assert i.display_range() == expected, arr.dtype
    # **And the fourth arm is not the equivalence at all**, which took a mutation to find:
    # `ColorProcessor` does not override `resetMinAndMax` and the base is an empty body
    # (`ImageProcessor.java:500`), so an RGB range is **left alone** where clearing it would
    # answer 0..255. Reachable and observable — `Cardio (RGB DICOM)` opens at 0..254 because
    # `DICOM.run` applies its window tags, and an in-place calculation must not widen that.
    from pyfiji.ij1 import color_processor
    rgb = ImagePlus.from_array(
        "rgb", color_processor.pack_rgb(np.zeros((2, 2, 3), np.uint8)),
        image_type=image_plus.COLOR_RGB)
    rgb.set_display_range(0.0, 254.0)
    rgb.reset_min_and_max()
    assert rgb.display_range() == (0.0, 254.0), "the empty body leaves it"
    # Through the command, which is where `:268-269` sends an RGB result.
    grey = ImagePlus.from_array("g", np.zeros((2, 2), np.uint8))
    assert image_calculator.run(rgb, grey, "Add") is rgb
    assert rgb.display_range() == (0.0, 254.0)


def test_a_planes_range_is_the_images_range():
    """`Plane.range()` and `ImagePlus.display_range` are the same rule read off two
    different stores — the processor's fields and the per-channel LUT. Pinned because the
    duplication is deliberate and unpoliced duplication is how one of them drifts."""
    for arr in (np.array([[3, 250]], np.uint8), np.array([[3, 250]], np.uint16),
                np.array([[3.5, np.nan, 250.5]], np.float32)):
        imp = ImagePlus.from_array("x", arr)
        assert imp.processor().range() == imp.display_range(), arr.dtype
    imp = ImagePlus.from_array("x", np.array([[3, 250]], np.uint16))
    imp.set_display_range(10.0, 20.0)
    assert imp.processor().range() == imp.display_range() == (10.0, 20.0)


def test_an_infinite_range_narrows_twice_rather_than_raising():
    """`(int)Math.round(double)` — two narrowings, and both bite on an infinity.

        Math.round(+Infinity) -> Long.MAX_VALUE   then (int) -> -1
        Math.round(-Infinity) -> Long.MIN_VALUE   then (int) ->  0
        Math.round(NaN)       -> 0                then (int) ->  0

    **Reachable, which is why it is transcribed rather than clamped.** `a8 / a32` Divide is
    a row of the reference: `byte_processor.copy_bits` computes it in float, every divisor
    is zero, so the intermediate plane is all `+Infinity` and `setPixels`' closing
    `setMinAndMax(fp.getMin(), fp.getMax())` hands both ends to this expression. A plain
    `java_round` raises `OverflowError` there — Python's answer, not ij1's.

    The stored range comes out **(-1, -1)** and not `(0, -1)`, because a byte destination's
    dividend cannot be negative: `-Infinity` needs a negative numerator and `uint8` has
    none, so the `Long.MIN_VALUE` arm is unreachable *through this command* and is asserted
    on the function directly.
    """
    assert image_plus.java_round_to_int(math.inf) == -1
    assert image_plus.java_round_to_int(-math.inf) == 0
    assert image_plus.java_round_to_int(math.nan) == 0
    assert image_plus.java_round_to_int(2.5) == 3, "still round-half-up for a real number"
    a = ImagePlus.from_array("a", np.full((2, 2), 6, np.uint8))
    b = ImagePlus.from_array("b", np.zeros((2, 2), np.float32))
    assert image_calculator.run(a, b, "Divide") is a
    assert a.display_range() == (-1.0, -1.0)
    # `if (max<min) return` runs **before** the rounding (`ByteProcessor.java:434-435`) and
    # `+Infinity < +Infinity` is false, so the guard does not catch it — which is why the
    # inverted range is stored at all. The guard is not dead: a genuinely inverted float
    # range returns early and leaves the image's own range alone.
    c = ImagePlus.from_array("c", np.full((2, 2), 6, np.uint8))
    c.set_display_range(11.0, 22.0)
    plane = c.processor()
    inverted = _plane(np.array([[5.0, 1.0]], np.float32), dmin=9.0, dmax=1.0)
    from pyfiji.ij1 import byte_processor
    byte_processor.copy_bits(plane, inverted, 0, 0, blitter.MULTIPLY)
    assert c.display_range() == (11.0, 22.0), "the early return left it alone"


def test_the_statics_leak_between_calls_and_the_scripted_door_re_derives_them():
    """`createWindow` and `floatResult` are `private static` (`:26-27`) and `:148-149`
    writes one of them — so a forced float result becomes the *dialog's* default next time.

    The scripted entry point is immune because `:105-107` re-derives all three every call,
    which is why the reference's 1040 rows do not contaminate each other.
    """
    image_calculator.create_window = False
    a, b = _grey8("a"), _grey8("b")
    image_calculator.run(a, b, "Add 32-bit")
    assert image_calculator.create_window is True, ":149 wrote the static"
    # And the next scripted call is unaffected by it.
    c, d = _grey8("c"), _grey8("d")
    assert image_calculator.run(c, d, "Add") is c, "in place, despite the leaked True"

def test_an_in_place_calculation_brings_img1s_window_to_the_front():
    """`:248-250` and `:211-213` — `if (win!=null) WindowManager.setCurrentWindow(win)`.

    Observable rather than bookkeeping: the row acts on two images the user picked out of a
    list, so afterwards the front one is the **destination** whatever it was before. Two
    lines, and they were nearly dismissed along with the `else if` beneath them, which does
    genuinely need `Interpreter.isBatchMode()`.

    **The `create` path does not select anything**, because `:245-246` takes the other branch
    entirely — so a calculation that makes a new image leaves the front window alone until
    `img3.show()` opens one.
    """
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    a, b = _grey8("a"), _grey8("b")
    for imp in (a, b):
        WindowManager.add_image(imp)
        imp.win = object()                  # `getWindow()!=null`, opaquely — as ij1 reads it
    WindowManager.set_current_image(b)
    image_calculator.run(a, b, "Add")
    assert WindowManager.current_image is a, "the destination is in front"
    # A stack takes the same two lines through `doStackOperation`.
    WindowManager.set_current_image(b)
    s = _stack8("s")
    s.win = object()
    WindowManager.add_image(s)
    image_calculator.run(s, b, "Add stack")
    assert WindowManager.current_image is s
    # And an image with no window selects nothing, which is what the `win!=null` guard is
    # for — `:157-158` reads the same field to decide whether to hand `img1` back.
    WindowManager.set_current_image(b)
    c = _grey8("c")
    WindowManager.add_image(c)
    assert image_calculator.run(c, b, "Add") is c, "no window, so img1 comes back"
    assert WindowManager.current_image is b, "and nothing was fronted"
    WindowManager.reset()


def test_the_create_path_fronts_nothing():
    """`:245-246` and `:248-250` are the two arms of one `if`, so a created result cannot
    have selected a window on the way — `img3.show()` is what opens one."""
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    a, b = _grey8("a"), _grey8("b")
    for imp in (a, b):
        WindowManager.add_image(imp)
        imp.win = object()
    WindowManager.set_current_image(b)
    assert image_calculator.run(a, b, "Add create") is not a
    assert WindowManager.current_image is b, "untouched"
    WindowManager.reset()


def test_the_three_option_strings_smfretanalyzer_uses_all_work():
    """#86's *"Why it is wanted"*: five call sites, three distinct option strings.

    `"add create"` sums two channels and two overlap halves, `"subtract create"` is
    `foreground = sum - background` in both spot filters, and `"add"` accumulates the
    per-spot neighbourhood mask **in place, once per spot, so this one is in a loop**. The
    ticket says the plugin relies on both behaviours, which is what makes the third line
    below an assertion about the loop and not a repeat of the first.
    """
    ch1 = ImagePlus.from_array("ch1", np.full((4, 4), 40, np.uint8))
    ch2 = ImagePlus.from_array("ch2", np.full((4, 4), 60, np.uint8))
    summed = image_calculator.run(ch1, ch2, "add create")
    assert summed is not ch1 and summed.plane()[0, 0] == 100
    assert ch1.plane()[0, 0] == 40, "create left the inputs alone"

    background = ImagePlus.from_array("bg", np.full((4, 4), 30, np.uint8))
    foreground = image_calculator.run(summed, background, "subtract create")
    assert foreground is not summed and foreground.plane()[0, 0] == 70

    # The loop: one accumulator, one mask, `"add"` once per spot, and the accumulator has
    # to carry the total forward each time. A `create` here would discard every iteration
    # but the last, which is the failure this asserts against.
    accumulator = ImagePlus.from_array("acc", np.zeros((4, 4), np.uint8))
    mask = ImagePlus.from_array("mask", np.full((4, 4), 5, np.uint8))
    for _ in range(7):
        assert image_calculator.run(accumulator, mask, "add") is accumulator
    assert accumulator.plane()[0, 0] == 35, "seven spots at 5 each, accumulated in place"


# ---------------------------------------------------------------------------
# 9. What the mutation pass found missing
# ---------------------------------------------------------------------------

def test_a_non_zero_offset_reads_the_source_at_its_own_origin():
    """`srcIndex = (y-yloc)*srcWidth + (r1.x-xloc)` — the two subtractions.

    Image Calculator always blits at (0,0), where `y-yloc` is `y` and the arm is the
    identity — so 1040 rows of digests could not see it and a mutation dropping both
    subtractions survived. `_region` takes the offset as an argument, which is
    `CONTEXT.md`'s fifty-fourth caution's own test for *build it and assert it* rather than
    *name it*: an arm reachable through the function's own parameters is a doorway that
    leads nowhere, not a rule with no doorway.
    """
    dst = np.zeros((4, 4), np.uint8)
    src = np.array([[1, 2], [3, 4]], np.uint8)
    blitter.byte_blit(dst, src, 1, 2, blitter.COPY)
    assert dst.tolist() == [[0, 0, 0, 0], [0, 0, 0, 0],
                            [0, 1, 2, 0], [0, 3, 4, 0]]
    # A negative offset clips the source's own top-left away, and `xSrcBase`/`ySrcBase` —
    # computed in all four blitters and read in none — are what a reader expects to do it.
    dst = np.zeros((2, 2), np.uint8)
    blitter.byte_blit(dst, np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]], np.uint8),
                      -1, -1, blitter.COPY)
    assert dst.tolist() == [[5, 6], [8, 9]]
    # And a rectangle that does not intersect at all returns before touching a pixel.
    dst = np.zeros((2, 2), np.uint8)
    blitter.byte_blit(dst, np.ones((2, 2), np.uint8), 5, 0, blitter.COPY)
    assert dst.tolist() == [[0, 0], [0, 0]]


def test_difference_flips_the_sign_rather_than_taking_an_absolute_value():
    """`dst = pixels-src; pixels[dstIndex] = dst<0?-dst:dst` (`FloatBlitter.java:83-84`).

    `np.abs` agrees on every value except a **negative zero**, where `-0.0 < 0` is false so
    ij1 keeps the sign and `abs` clears it. Unreachable with the reference's specimens —
    none holds a `-0.0` — and visible in a digest the moment one does, which is why the
    transcription is the conditional and this test exists.
    """
    dst = np.array([[-0.0]], np.float32)
    blitter.float_blit(dst, np.array([[0.0]], np.float32), 0, 0, blitter.DIFFERENCE)
    assert math.copysign(1.0, float(dst[0, 0])) == -1.0, "-0.0 - 0.0 is -0.0, and stays"
    assert math.copysign(1.0, float(np.abs(np.float32(-0.0)))) == 1.0, "abs would clear it"


def test_an_in_place_result_is_null_for_an_image_that_has_a_window():
    """`:157-158`'s third conjunct — `img1.getWindow()==null`.

    The reference's images never have windows, so all 455 of its in-place rows exercise the
    *true* side of that test. With a window ij1 returns **null**, and the row's own
    `if (img3!=null) img3.show()` is what makes that the difference between showing the
    result and leaving the edited image where it is.
    """
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    a, b = _grey8("a"), _grey8("b")
    for imp in (a, b):
        WindowManager.add_image(imp)
    a.win = object()
    assert image_calculator.run(a, b, "Add") is None, "a window, so nothing comes back"
    assert a.plane()[0, 0] == 20, "and it was still written in place"
    a.win = None
    assert image_calculator.run(a, b, "Add") is a
    WindowManager.reset()


def test_convert_float_to_short_scales_when_asked_and_answers_1_on_a_collapsed_range():
    """`TypeConverter.java:174-177` — `if ((max-min)==0.0) scale = 1.0`.

    `ShortProcessor.copyBits` passes `doScaling=false`, so `scale` is dead on every path
    Image Calculator takes and a mutation removing the guard survived 1040 rows. The
    function is public API that `ImageConverter.setDoScaling(true)` reaches, so the contract
    is asserted here rather than named.

    **And the guard needs an explicitly *set* collapsed range to matter at all**, which is
    worth more than the guard: on a *derived* one every pixel equals the range, so
    `(v - min)` is 0 and `0.0 * Infinity` is NaN — whose two clamps are both false and whose
    `(short)(NaN+0.5)` is 0, the same 0 the guard produces. The two spellings only part when
    some pixel lies outside the window, and then they part completely: 2 against 65535.
    """
    from pyfiji.ij1 import float_processor

    p = _plane(np.array([[0.0, 5.0, 10.0]], np.float32))
    assert list(type_converter.convert_float_to_short(p, True)[0]) == [0, 32768, 65535]
    derived = _plane(np.array([[7.0, 7.0]], np.float32))
    assert list(type_converter.convert_float_to_short(derived, True)[0]) == [0, 0], (
        "(7-7)*1.0, and NaN would give the same 0 — so this case cannot see the guard")
    outside = _plane(np.array([[5.0, 9.0]], np.float32), dmin=7.0, dmax=7.0)
    assert list(type_converter.convert_float_to_short(outside, True)[0]) == [0, 2], (
        "scale 1.0; an unguarded 65535/0 would give 0 and 65535")
    # And the contrast the guard's absence makes elsewhere: the *drawing* formula has no
    # such guard and lets IEEE answer, so a pixel at the collapsed range draws 0 and one
    # above it draws 255.
    assert list(float_processor.to_display(
        np.array([[7.0, 10.0]], np.float32), 7, 7)[0]) == [0, 255]


def test_the_stack_paths_reset_is_gated_on_the_image_type_and_not_the_processor_class():
    """`:230-232` is `img1.getType()!=ImagePlus.GRAY8`, where `doOperation:268-269` asks
    `!(ip1 instanceof ByteProcessor)`.

    The two disagree on exactly one type: `COLOR_256` is a `ByteProcessor` with an indexed
    colour model, so the single-plane path skips its reset and the stack path performs one.
    Nothing opens an 8-bit indexed *stack*, so the reference has no row — and the arm is
    reachable by construction, which is the test for asserting rather than naming.
    """
    arr = np.stack([np.full((2, 2), 40, np.uint8) for _ in range(3)])
    indexed = ImagePlus.from_array("i", arr, image_type=image_plus.COLOR_256)
    indexed.set_display_range(10.0, 20.0)
    mask = _grey8("m", 5, (2, 2))
    image_calculator.run(indexed, mask, "Add stack")
    assert indexed.display_range() == (0.0, 255.0), "COLOR_256 != GRAY8, so it reset"
    # The single-plane path lumps the two together and leaves the range alone.
    flat = ImagePlus.from_array("f", np.full((2, 2), 40, np.uint8),
                                image_type=image_plus.COLOR_256)
    flat.set_display_range(10.0, 20.0)
    image_calculator.run(flat, mask, "Add")
    assert flat.display_range() == (10.0, 20.0), "a ByteProcessor, so no reset"


def test_the_comparison_reads_every_result_column_the_reference_records():
    """A test of the **instrument**, and the second time this repo has needed one.

    #104 found two reference columns nothing read; here three mutations that deleted
    `after1_md5`, `probes` and the input-digest check all survived, because a comparison
    PyFiji passes cannot fail by asking fewer questions. So every column of the header is
    accounted for, and each compared one is driven by a corrupted row.
    """
    rows = survey.read_reference()
    header = set(rows[0])
    assert set(survey.RESULT_COLUMNS) <= header
    described = set(survey.RESULT_COLUMNS) | {
        "img1", "img2", "in1_md5", "in2_md5", "operator", "options",
        # `dbz` is the preference in force, recorded so `prefs.DIV_BY_ZERO_VALUE`'s claim
        # about the team's own file is checkable rather than asserted; `note` is only ever
        # populated on a THREW row and there are none.
        "dbz", "note",
    }
    assert header == described, header ^ described
    for column, bad in (("out_md5", "0" * 32), ("after1_md5", "0" * 32),
                        ("returned", "new"), ("probes", "0,0:99"),
                        ("bits", "7"), ("w", "99"), ("h", "99"), ("slices", "9"),
                        ("title", "wrong"), ("in1_md5", "0" * 32)):
        row = dict(rows[0])
        row[column] = bad
        found = survey.compare([row])
        assert [f[4] for f in found] == [column], (column, found)


def test_the_inert_survivors_are_named_rather_than_asserted():
    """Seven of the 103 mutants cannot change an answer, and the reasons are arithmetic.

    `CONTEXT.md`'s thirty-ninth caution is to **name** a redundant line rather than assert
    it, and #85's is that a survivor is not automatically a gap. These seven are the ones
    where the mutation *is* the transcription, so what is asserted here is the reason:

    1. **`x1 <= x0` against `x1 < x0`.** An equal pair makes an empty slice, and assigning
       into an empty slice writes nothing — so the guard and its absence agree.
    2. **`(a+b) / np.float32(2)` against `/ 2.0`.** Halving is exact in binary and numpy
       does not upcast a float32 array by a Python scalar, so the two are the same array.
    3. **`java_float(out)` on the way into a float32 array.** The array's dtype performs the
       narrowing; `java_float` is there to suppress the overflow warning.
    4. **`setPixels`' `+ 0.5f` in float32 against float64**, and
    5. **its clamps before rather than after the addition** — the clamp bounds are exactly
       representable and the truncation is monotonic, so every ordering agrees.
    6. **`make16BitCTable`'s `(float)` cast.** `i - 32768` for i in 0..65535 is exact in
       float32 (every value is under 2^24), and `convertShortToFloat` narrows again anyway.
    7. **`ImagePlus.getProcessor`'s `cal.calibrated()` guard.** `makeCTable`'s own `else`
       returns null for `function == NONE`, which is exactly what `calibrated()` excludes.
    8. **`:268-269`'s exclusion list, once `COLOR_RGB` is added to it.** Skipping a call that
       does nothing is the same as making it — so the mutant became inert the moment the RGB
       arm of `reset_min_and_max` was corrected. Recorded because the *order* matters to a
       reader: before that fix the same mutation was live and wrong in the other direction.
    """
    # 1 — an empty intersection writes nothing either way.
    dst = np.arange(4, dtype=np.uint8).reshape(2, 2)
    blitter.byte_blit(dst, np.ones((2, 0), np.uint8), 0, 0, blitter.COPY)
    assert dst.tolist() == [[0, 1], [2, 3]]
    # 2 — one array, two spellings of the divisor.
    a = np.array([[1.0, 3.0, 1e38]], np.float32)
    b = np.array([[2.0, 4.0, 1e38]], np.float32)
    with np.errstate(over="ignore"):
        assert np.array_equal((a + b) / np.float32(2), ((a + b) / 2.0).astype(np.float32))
    # 3 — the destination's dtype is the narrowing.
    into = np.zeros((1, 1), np.float32)
    with np.errstate(over="ignore"):
        into[0, 0] = 1e300
    assert math.isinf(float(into[0, 0]))
    # 4, 5 — every value in 0..255 round-trips identically under either ordering.
    from pyfiji.ij1 import byte_processor
    raw = np.array([[-10.0, -0.4, 0.5, 254.4, 254.5, 255.4, 300.0]], np.float32)
    ours = byte_processor.set_pixels_from_float(raw)
    other = np.clip(np.asarray(raw, np.float64), 0, 255) + 0.5
    assert list(ours[0]) == list(other.astype(np.int64)[0]) == [0, 0, 1, 254, 255, 255, 255]
    # 6 — the table is exact in float32.
    cal = calibration.Calibration(bit_depth=16)
    cal.set_signed_16bit()
    table = cal.c_table()
    assert np.array_equal(table, np.arange(65536, dtype=np.float64) - 32768.0)
    # 7 — the guard and the method's own `else` exclude the same calibrations.
    assert calibration.Calibration(bit_depth=16).c_table() is None
    assert not calibration.Calibration(bit_depth=16).calibrated()
    # 8 — resetting an RGB range and not resetting it are the same thing.
    from pyfiji.ij1 import color_processor as cp
    rgb = ImagePlus.from_array("r", cp.pack_rgb(np.zeros((1, 1, 3), np.uint8)),
                               image_type=image_plus.COLOR_RGB)
    rgb.set_display_range(0.0, 254.0)
    rgb.reset_min_and_max()
    assert rgb.display_range() == (0.0, 254.0)


def test_image_calculator_finds_batch_mode_images_via_get_id_list():
    """`run` (`:32`) reads `WindowManager.getIDList()`, so batch-mode images are visible."""
    from pyfiji.ij1 import macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    IJ.logs.clear()
    was_batch = macro.batch_mode
    macro.batch_mode = True
    try:
        num = ImagePlus.from_array("num.tif", np.full((1, 1, 1, 4, 4), 10.0, dtype=np.float32))
        den = ImagePlus.from_array("den.tif", np.full((1, 1, 1, 4, 4), 2.0, dtype=np.float32))
        num.show()
        den.show()
        assert list(WindowManager.images) == []
        executer.run_with_options(
            "Image Calculator...",
            "image1=num.tif operation=Divide image2=den.tif create 32-bit",
        )
        out = WindowManager.current_image
        assert out is not None
        assert out.bit_depth() == 32
        assert np.allclose(out.plane(), 5.0)
        assert not any("No Image" in line for line in IJ.logs)
    finally:
        macro.batch_mode = was_batch
        WindowManager.reset()
        IJ.logs.clear()
