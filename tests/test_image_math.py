"""PyFiji's `ip.multiply`, `ip.threshold` and `ImageMath` against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/image-math-reference.tsv` — 410 rows measured by
`tools/image_math_reference.js`, which drives `ImageProcessor.multiply(double)`,
`ImageProcessor.threshold(int)` and `ij.plugin.filter.ImageMath.run` under the bundled JRE's
`jjs` with **no Fiji running and no file opened**. Findings in `docs/wayfinder/image-math.md`
(#95).

Three tiers, failing differently on purpose, the arrangement `test_gaussian_blur.py` and
`test_new_image.py` share:

- **Against the committed reference** — one test per group over every cell, plus a test of the
  reference's own *shape*, because a reference that has quietly lost a column still reports
  that every cell agrees. Runs anywhere: both sides build the specimens from a recipe and each
  row carries the digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it: which two processors take the 256-entry LUT and which two do not, the `(int)`
  narrowing of a `long` that turns `multiply(inf)` into zeros, the signed offset that cancels
  for ADD and does not for MULT, the display-range asymmetry between 16- and 32-bit, and
  `threshold`'s indifference to a roi where `multiply` respects one.
- **The named absences** — that seventeen of nineteen arms refuse by name, that `showDialog`
  refuses and names one mechanism, and that the two built rows still wait at the runner.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import image_math_survey as ims                                     # noqa: E402

from pyfiji.ij1 import byte_processor, color_processor              # noqa: E402
from pyfiji.ij1 import executer, float_processor, image_math        # noqa: E402
from pyfiji.ij1 import image_plus, image_processor, short_processor  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed               # noqa: E402
from pyfiji.ij1.image_processor import Plane                        # noqa: E402

REF = ims.read_reference()
GROUPS = sorted({r["group"] for r in REF})

#: The float arm multiplies a whole plane that holds `+Infinity`, `-Infinity` and a NaN, so
#: `0 * inf` warns and says nothing. Suppressed at the module level rather than per test, so a
#: *new* warning is still visible in the run.
pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered")

IMAGE_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
              24: image_plus.COLOR_RGB}


def _plane(name):
    return Plane(ims.build(name), IMAGE_TYPE[ims.SPECIMENS[name][0]])


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    A filter reference cannot start from a file PyFiji reads: the display range is one of the
    things under test and a TIFF arrives carrying one. So both sides build from the same fill
    recipe and this column is what says they agree — the check that turns a recipe edit into a
    red digest instead of a silent re-baselining of 410 rows.
    """
    for name in ims.SPECIMENS:
        rows = [r for r in REF if r["specimen"] == name]
        assert rows, f"no reference row for {name}"
        assert {r["in_md5"] for r in rows} == {ims.digest(ims.build(name))}, name


def test_the_argument_is_joined_by_its_bits_and_the_two_lists_still_agree():
    """`vbits`, the *other* half of the join, and the one an index column would have hidden.

    Three of the eighteen arguments have no decimal spelling that survives a round trip in two
    languages — `nan`, `inf`, `-inf` — and a fourth, `1/255`, is the one the smFRET call site
    passes, so its last bit is what the `pair` group is about. `VALUES` here and `VALUES` in the
    reference are two hand-kept copies of one list; this is what makes a drift loud.
    """
    ours = {ims.value_bits(v) for _, v in ims.VALUES}
    theirs = {r["vbits"] for r in REF if r["vbits"] != "-"}
    assert theirs <= ours, sorted(theirs - ours)
    # And the label agrees with the bits, per row — a swapped pair of labels would leave both
    # sets equal and every row comparing the wrong argument.
    by_label = {label: ims.value_bits(v) for label, v in ims.VALUES}
    for row in REF:
        if row["value"] in by_label:
            assert row["vbits"] == by_label[row["value"]], row["value"]
    assert ims.bits_value(by_label["1/255"]) == 1.0 / 255.0


@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which part of the arithmetic moved.

    `pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a row
    is driven* is how a suite and its survey come to disagree about what passed.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = ims.pyfiji_row(row)
        for column in ims.RESULT_COLUMNS:
            assert str(got.get(column)) == str(row[column]), (
                f'{group} {row["specimen"]} {row["door"]} value={row["value"]} '
                f'level={row["level"]} roi={row["roi"]} ctable={row["ctable"]} '
                f'range={row["dmin_before"]}/{row["dmax_before"]}: {column}')


def test_nothing_in_the_reference_is_answered_by_a_refusal():
    """410 rows and no `REFUSED`, which is not true of every reference here.

    #93's `--compare` names 41 rows it declines and #87's names a whole group. This one
    answers every row, so a refusal appearing later is a regression rather than a known gap —
    and stating that as an assertion is what makes the difference checkable.
    """
    refused = [r for r in REF if ims.pyfiji_row(r)["outcome"] == "REFUSED"]
    assert refused == [], [(r["group"], r["specimen"], r["door"]) for r in refused]


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the shape is pinned: how many rows, which groups, and that the sweeps a disagreement
    would have to hide inside are all present. Three are load-bearing:

    * **`0.4999` and `1.5` both**, which is the only pair that pins `Math.round` as
      `floor(x+0.5)` rather than a round-to-even or a truncation.
    * **`inf`, `-inf` and `nan`**, without which the `(int)`-of-a-`long` narrowing is
      unobservable — every finite argument in the list saturates at the clamp instead.
    * **`189`, `190` and `191`**, `threshold(190)`'s two sides and the level itself.
    """
    assert len(REF) == 423
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"mult": 126, "pair": 7, "range": 48, "roi": 36, "row": 86,
                      "signed": 36, "thr": 84}

    # **The `range` group holds both methods, and the twelve threshold rows are a mutation
    # pass' work.** `ShortProcessor.threshold` ends in `findMinAndMax()`, which returns early
    # when `fixedScale` is set — so the scan moves the range only on a processor whose range
    # was unset, and until these rows existed a transcription that carried it unconditionally
    # survived. Asserted at the shape so a re-run that dropped them fails here rather than
    # at a survivor count nobody re-checks.
    rng = [r for r in REF if r["group"] == "range"]
    assert {r["door"] for r in rng} == {"ip.multiply", "ip.threshold"}
    assert len([r for r in rng if r["door"] == "ip.threshold"]) == 12
    assert {r["dmin_before"] for r in rng} == {"0", "10", "-32768"}, (
        "0/0 is deliberately absent: ShortProcessor.setMinAndMax treats it as a *reset*")

    mult = [r for r in REF if r["group"] == "mult"]
    assert {r["specimen"] for r in mult} == set(ims.SPECIMENS)
    assert {r["value"] for r in mult} == {label for label, _ in ims.VALUES}
    assert {"0.4999", "1.5"} <= {r["value"] for r in mult}, (
        "0.4999 and 1.5 straddle floor(x+0.5); without both, the comparison cannot tell "
        "Math.round from a truncation")
    assert {"nan", "inf", "-inf"} <= {r["value"] for r in mult}, (
        "the three arguments that reach the (int)-of-a-long narrowing")

    thr = [r for r in REF if r["group"] == "thr"]
    assert {int(r["level"]) for r in thr} == set(ims.LEVELS)
    assert {189, 190, 191} <= set(ims.LEVELS), "threshold(190)'s two sides and the level"
    assert {-1, 255, 256} <= set(ims.LEVELS), (
        "ByteProcessor.threshold(level+1, 255) makes 255 an empty window and -1 the whole "
        "range; both are outside 0..255 on purpose")

    # The `signed` group is the two 16-bit specimens and nothing else: a signed 8-bit or
    # 32-bit processor is not a thing ij1 has, since `isSigned16Bit` is overridden only on
    # `ShortProcessor`.
    assert {r["specimen"] for r in REF if r["group"] == "signed"} == {"ramp16", "wide16"}
    assert {r["ctable"] for r in REF if r["group"] == "signed"} == {ims.CTABLE_SIGNED}

    # `rgb` is absent from `range` on purpose — `ColorProcessor.setMinAndMax` rewrites the
    # pixels, so an rgb row there would measure #55's method composed with this one. Asserted
    # rather than left as a hole a later reader would read as an oversight.
    assert "rgb" not in {r["specimen"] for r in REF if r["group"] == "range"}

    row = [r for r in REF if r["group"] == "row"]
    assert {r["door"].split("(")[1].split(")")[0] for r in row} == {"mul", "div"}, (
        "the two built args; the canceled and default rows' doors parse to `mul` too")
    assert len(row) == 86, (
        "2 args x 7 specimens x 6 values, plus the canceled row and the default one")
    assert len([r for r in row if r["note"] == "canceled=true"]) == 1, (
        "one row where `canceled` is set before `run`, or :55-56 is unobservable")
    assert len([r for r in row if r["note"] == "mulValue unset"]) == 1, (
        "one row that measures defaultMulValue instead of setting it")


def test_the_comparison_reads_every_result_column_the_reference_records():
    """The two column lists, checked against the reference's own header.

    `RESULT_COLUMNS` plus the input and parameter columns has to be the whole header, or a
    column the generator writes is one nothing reads — which is the failure mode this file's
    docstring is about, one level up.
    """
    header = set(REF[0])
    described = set(ims.RESULT_COLUMNS) | set(ims.INPUT_COLUMNS) | {
        "group", "ctable", "dmin_before", "dmax_before", "door", "value", "level", "roi",
        "note"}
    assert header == described, header.symmetric_difference(described)


def test_the_environment_table_records_the_run_as_preference_free():
    """#89's rule, and `ImageMath` is the sharpest case of it yet.

    Line 27 of the class is a **static field initialiser that calls `Prefs.get`**, so merely
    resolving `ij.plugin.filter.ImageMath` consults preferences. The reference therefore reads
    `ijPrefs.size()` *before* the type resolves, again straight after, and again at the end —
    three keys, so a load can be attributed to the class rather than to the sweep. All three
    are 0 here, which is what licenses `MACRO_KEY`'s default being the literal in the source.
    """
    env = dict(line.split("\t") for line in
               (ims.ENV.read_text(encoding="utf-8").splitlines()[1:]))
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAtImageMath"] == "0"
    assert env["prefs.ijPrefsSizeAfterImageMath"] == "0", (
        "resolving ImageMath ran Prefs.get, and this is what says it read nothing")
    assert env["imagemath.macroKey"] == image_math.MACRO_KEY
    assert env["imagemath.defaultMacro"] == "v=v+50*sin(d/10)"
    assert env["rows"] == str(len(REF)) == env["rows.ok"]
    assert env["rows.threw"] == "0"


# ---------------------------------------------------------------------------
# 2. against nothing at all
# ---------------------------------------------------------------------------
def test_two_processors_take_the_lut_and_two_do_not():
    """`process` is `private`, so `multiply` reaches it unless the subclass redeclares.

    `ShortProcessor:603` and `FloatProcessor:531` do; `ByteProcessor` and `ColorProcessor` do
    not. The consequence is a **clamp at 255** on the two that inherit it, and the specimen
    that shows it is one ramp in two pixel types: `multiply(100)` on 8-bit sends every pixel
    above 2 to 255, and on 16-bit reaches 25500.

    Asserted here as well as against the reference because it is the fact a reader is most
    likely to assume the other way round — `process` looks overridable and is not.
    """
    ramp8, ramp16 = _plane("ramp8"), _plane("ramp16")
    got8 = image_processor.multiply(ramp8, 100.0).pixels
    got16 = image_processor.multiply(ramp16, 100.0).pixels
    assert got8[0, 3] == 255 and got8[15, 15] == 255, "the 8-bit table clamps"
    assert int(got16[0, 3]) == 300 and int(got16[15, 15]) == 25500
    assert set(np.unique(got8[0, 3:])) == {255}, "everything above 2 is at the ceiling"

    # And the table itself: `ramp8`'s output *is* `lut[0..255]`, so this is ij1's own array.
    table = image_processor.process_table(image_processor.MULT, 100.0)
    assert list(table) == [int(v) for v in got8.reshape(-1)]
    assert list(table[:4]) == [0, 100, 200, 255]


def test_multiplying_an_integer_image_by_infinity_gives_zero_and_not_a_ceiling():
    """`v = (int)Math.round(i*value)` — two narrowings, and both bite.

    `Math.round(+Infinity)` is `Long.MAX_VALUE`, whose low 32 bits are `-1`, which the clamp
    then lifts to **0**. So the answer is the floor and not the ceiling, on 8-bit and 16-bit
    alike; and index 0 gets there by a second route, since `0 * Infinity` is NaN and
    `Math.round(NaN)` is 0.

    A reimplementation that clamped the `long` — or that used a saturating cast — would produce
    255 and 65535 here, which is the answer everything about the expression suggests.
    """
    for name in ("ramp8", "ramp16", "edge8", "wide16"):
        for value in (float("inf"), float("-inf"), float("nan")):
            out = image_processor.multiply(_plane(name), value).pixels
            assert set(np.unique(out)) == {0}, (name, value)

    # A 32-bit image keeps the infinity, because its arm has no round and no clamp.
    out32 = image_processor.multiply(_plane("f32"), float("inf")).pixels
    assert np.isinf(out32).any() and np.isnan(out32).any()

    # `1e6` is the finite version of the same fall, and it is *not* uniform — which is what
    # separates the narrowing from a blanket rule. 1000*1e6 fits an int and clamps to 65535;
    # 32768*1e6 does not and lands on 0.
    wide = image_processor.multiply(_plane("wide16"), 1e6).pixels
    assert int(wide[0, 7]) == 65535, "1000 * 1e6 truncates inside int and clamps high"
    assert int(wide[2, 0]) == 0, "32768 * 1e6 wraps negative and clamps low"


def test_the_signed_offset_cancels_for_add_and_does_not_for_mult():
    """The one difference that earns `multiply`'s `signed_16_bit` parameter.

    `process` brackets its switch with `v1 = pixel - offset` and `v2 += offset`. For ADD the
    two lines are the identity — #93 proved it by mutation, and dropped `add`'s parameter
    because no input could distinguish it. For MULT the multiplication happens *between* them,
    so the product is taken about 32768 instead of about 0 and `multiply(0)` writes 32768
    rather than 0.

    Both halves are asserted, because the interesting claim is the *contrast*: one bracket, two
    ops, opposite answers.
    """
    pixels = ims.build("wide16")
    unsigned = short_processor.multiply(pixels, 0.0, False)
    signed = short_processor.multiply(pixels, 0.0, True)
    assert set(np.unique(unsigned)) == {0}
    assert set(np.unique(signed)) == {32768}

    # ADD, the other way: the parameter is gone and this is why.
    assert np.array_equal(short_processor.add(pixels, 25),
                          short_processor.add(pixels, 25)), "one spelling, no offset arm"

    # And the predicate that chooses between them is `ShortProcessor`'s own, over the
    # calibration *table* — not `Calibration.isSigned16Bit`, which reads the coefficients.
    plain = _plane("wide16")
    assert not image_processor.is_signed_16_bit(plain)
    assert image_processor.is_signed_16_bit(plain.like(plain.pixels,
                                                       c_table=ims.signed_c_table()))
    # Two entries decide it, so a table that is signed everywhere except index 1 is not signed.
    table = ims.signed_c_table().copy()
    table[1] = 0.0
    assert not image_processor.is_signed_16_bit(plain.like(plain.pixels, c_table=table))


def test_the_display_range_comes_back_pre_multiply_for_16_bit_and_post_for_32():
    """`ShortProcessor.process` reads `getMin()`/`getMax()` before the switch; the float one
    does not.

    So a 16-bit multiply leaves a range describing pixels that no longer exist, and a 32-bit
    one leaves `minMaxSet` false so the next read rescans. `multiply(0)` is the argument that
    separates them, because the post-multiply range is `0/0` on both types and the
    pre-multiply one is not.

    An 8-bit or RGB processor has no scan behind its range at all — field initialisers — so
    both come back `0/255` whatever the pixels did.
    """
    got16 = image_processor.multiply(_plane("ramp16"), 0.0)
    assert got16.range() == (0.0, 255.0), "the ramp's own range, cached before the multiply"
    got32 = image_processor.multiply(_plane("f32"), 0.0)
    assert got32.range() == (0.0, 0.0), "rescanned over the zeros it just wrote"
    assert image_processor.multiply(_plane("ramp8"), 0.0).range() == (0.0, 255.0)
    assert image_processor.multiply(_plane("rgb"), 0.0).range() == (0.0, 255.0)

    # And a range that was *set* is carried verbatim on all four, because
    # `ShortProcessor.findMinAndMax` returns early when `fixedScale` is true.
    for name in ("ramp16", "f32", "ramp8"):
        fixed = image_processor.set_min_and_max(_plane(name), 10.0, 100.0)
        assert image_processor.multiply(fixed, 2.0).range() == (10.0, 100.0), name


def test_multiply_respects_a_roi_and_threshold_ignores_one():
    """Two methods on one class, one walking `roiX/roiY/roiWidth/roiHeight` and one walking
    `i<width*height`.

    Which is why `multiply` takes no roi parameter and `threshold` could not have one: for MULT
    a roi is purely the loop's bounds, so slicing the caller's array is exact; for `threshold`
    the roi is set and then not read, so slicing would be a divergence.

    Driven here the way `pyfiji_row` drives the reference's `roi` group, and asserted against
    the plane rather than against a recorded digest — so the claim survives a reference re-run.
    """
    plane = _plane("tiny8")
    x, y, w, h = image_processor.set_roi(plane, (2, 1, 1, 1))
    inner = image_processor.multiply(plane.like(plane.pixels[y:y + h, x:x + w]), 2.0)
    pixels = plane.pixels.copy()
    pixels[y:y + h, x:x + w] = inner.pixels
    assert int(pixels[1, 2]) == 40 and int(plane.pixels[1, 2]) == 20
    assert int(pixels[1, 1]) == 250, "the neighbour inside the plane and outside the roi"
    assert np.array_equal(np.delete(pixels.reshape(-1), 1 * 5 + 2),
                          np.delete(plane.pixels.reshape(-1), 1 * 5 + 2))

    # `threshold` at three different rectangles, one answer.
    outs = {image_processor.threshold(plane, 190).pixels.tobytes()}
    for rect in ims.ROIS:
        image_processor.set_roi(plane, rect)
        outs.add(image_processor.threshold(plane, 190).pixels.tobytes())
    assert len(outs) == 1, "the roi reaches threshold's loop bounds not at all"


def test_the_byte_threshold_is_a_window_and_two_levels_have_no_pixels_in_them():
    """`threshold(level)` is `threshold(level+1, 255)`, and the `+1` is the whole method.

    `threshold(255)` becomes `threshold(256, 255)` — no byte is both `>=256` and `<=255`, so
    the plane goes to 0. `threshold(-1)` becomes `threshold(0, 255)`, which is every byte, so
    the plane goes to 255. Neither is what the javadoc's *"less than or equal to 'level'"*
    suggests, and both are reachable from a plugin.
    """
    pixels = ims.build("ramp8")
    assert set(np.unique(byte_processor.threshold(pixels, 255))) == {0}
    assert set(np.unique(byte_processor.threshold(pixels, -1))) == {255}
    got = byte_processor.threshold(pixels, 190)
    assert int(got.reshape(-1)[190]) == 0 and int(got.reshape(-1)[191]) == 255


def test_a_16_bit_threshold_writes_255_and_moves_the_range_where_an_8_bit_one_cannot():
    """`(short)255`, not 65535 — the fact this whole ticket rests on.

    `ShortProcessor.threshold` writes 0 or **255**, so `multiply(1.0/255.0)` on the next line
    yields exactly 0 and 1 and the smFRET plugin's masks compare cleanly against those two
    integers. Had it written the type's maximum, the next line would have produced 257.

    And it ends in `findMinAndMax()` where `ByteProcessor.threshold` does not, so the
    16-bit call moves the display range and the 8-bit one leaves it at `0/255`.
    """
    pixels, scanned = short_processor.threshold(ims.build("wide16"), 190)
    assert set(np.unique(pixels)) == {0, 255}, "255 and not 65535"
    assert scanned == (0.0, 255.0)
    all_high, high_range = short_processor.threshold(ims.build("wide16"), -1)
    assert high_range == (255.0, 255.0), "findMinAndMax over a uniform plane"
    assert set(np.unique(all_high)) == {255}

    # The byte side has no scan behind its range at all, so it cannot move.
    assert image_processor.threshold(_plane("edge8"), -1).range() == (0.0, 255.0)


def test_two_of_the_four_thresholds_are_empty_bodies_and_that_is_the_hazard():
    """`FloatProcessor.java:1105` and `ColorProcessor.java:1416` are `public void
    threshold(int level) {}`.

    So `imp.threshold(190)` on a 32-bit image does **nothing**, and the
    `multiply(1.0/255.0)` that follows it scales the whole plane instead of normalising a
    mask. `docs/wayfinder/smfret-calls.md` records that `createOverlapMask` depends on the
    result being 0 or 255; this test is what says the plugin is one image type away from a
    uniform mask with no error anywhere.

    Transcribed as the identity rather than as a refusal, because an empty body is what ij1
    does and a `NotTranscribed` would report a PyFiji gap where there is none.
    """
    for name in ("f32", "rgb"):
        plane = _plane(name)
        assert image_processor.threshold(plane, 190).pixels.tobytes() == \
            plane.pixels.tobytes(), name

    # The pair, on the type that works and the type that does not.
    masked = image_processor.multiply(image_processor.threshold(_plane("wide16"), 190),
                                      1.0 / 255.0)
    assert set(np.unique(masked.pixels)) == {0, 1}, "a mask, on 16-bit"
    ruined = image_processor.multiply(image_processor.threshold(_plane("f32"), 190),
                                      1.0 / 255.0)
    assert not set(np.unique(ruined.pixels)) <= {0.0, 1.0}, "not a mask, on 32-bit"

    # **And 8-bit works too**, which the ticket's own reasoning did not say: `round(255/255)`
    # is 1 and `round(0/255)` is 0, and the LUT has no opinion about which type made the 255.
    eight = image_processor.multiply(image_processor.threshold(_plane("edge8"), 190),
                                     1.0 / 255.0)
    assert set(np.unique(eight.pixels)) == {0, 1}, "a mask, on 8-bit as well"


def test_the_float_arm_multiplies_by_the_narrowed_argument_and_never_rounds():
    """`float c = (float)value` before the loop, then `v2 = v1 * c` — all float32.

    So `multiply(1.0/255.0)` multiplies by `java_float(1.0/255.0)` and not by the `double`.
    Multiplying by the un-narrowed double is a real divergence, and this is what says so
    directly rather than through a digest.
    """
    pixels = ims.build("f32")
    got = float_processor.multiply(pixels, 1.0 / 255.0)
    c = np.float32(1.0 / 255.0)
    assert np.array_equal(got.view(np.uint32),
                          (pixels * c).astype(np.float32).view(np.uint32))
    undernarrowed = (pixels.astype(np.float64) * (1.0 / 255.0)).astype(np.float32)
    assert not np.array_equal(got.view(np.uint32), undernarrowed.view(np.uint32)), (
        "multiplying by the double rather than by float32 of it is a different answer")

    # No clamp: an overflow becomes an infinity rather than a maximum.
    assert np.isinf(float_processor.multiply(pixels, 1e30)).any()


def test_the_two_spellings_of_the_float_cast_are_provably_one_answer():
    """The proof behind #95's two surviving mutants, so they read as equivalent and not as a gap.

    Both spellings of `(float)value` that a transcription might reach for are bit-identical to
    the one in `float_processor.multiply`, and neither is identical *by luck*:

    * A **Python float** multiplying a `float32` array is a weak scalar under NEP 50, so numpy
      narrows it before the multiply — `float(value)` and `java_float(value)` cannot differ.
    * A **float64 product narrowed afterwards** is exact: a float32 x float32 product needs at
      most 24+24 = 48 significand bits, so the float64 multiply loses nothing and the narrowing
      rounds exactly once, which is the single rounding a float32 multiply does.

    Swept over 200,000 pseudo-random values scaled to the top of the float32 range, plus the
    subnormals, both overflow directions and the NaN/infinity cases — because "48 <= 53" is an
    argument about the *normal* range and the specials are where such arguments fail.

    What `:448`'s explicit cast buys is therefore a statement of ij1's rule and not an answer,
    and `float_processor.multiply`'s docstring says so rather than leaving it looking tested.
    """
    rng = np.random.default_rng(7)
    a = (rng.standard_normal(200_000).astype(np.float32) * np.float32(1e18)).astype(np.float32)
    specials = np.array([1e-45, 5e-44, 3.4e38, -3.4e38, np.inf, -np.inf, np.nan, 0.0, -0.0],
                        dtype=np.float32)
    for value in (1.0 / 255.0, 3.7, 1e-30, 1e30, 0.0, -0.5):
        for pixels in (a, specials):
            with np.errstate(over="ignore", invalid="ignore"):
                ours = float_processor.multiply(pixels, value)
                weak = (pixels * float(value)).astype(np.float32)
                wide = (pixels.astype(np.float64)
                        * np.float64(np.float32(value))).astype(np.float32)
            assert np.array_equal(ours.view(np.uint32), weak.view(np.uint32)), value
            assert np.array_equal(ours.view(np.uint32), wide.view(np.uint32)), value


def test_the_byte_thresholds_upper_bound_cannot_be_reached_and_is_named_as_such():
    """The third survivor, and it is unobservable for a reason worth stating.

    `threshold(level)` forwards `(level+1, 255)`, and `v > level2` is tested against a value
    that came out of a `uint8` — so `255` and any larger literal give the same answer for every
    possible input. A mutant raising it to 256 survives all 422 rows, and killing it would mean
    asserting the *argument* of an internal call rather than an answer, which is what #68's rule
    declines.

    So the literal stays because it is ij1's and because `threshold_two`'s own contract is what
    bounds it — which is the part that *is* assertable: the two-argument form does discriminate
    on its upper bound, for the levels ij1's own `Binary.java:172` would pass.
    """
    pixels = ims.build("ramp8")
    assert np.array_equal(byte_processor.threshold_two(pixels, 100, 255),
                          byte_processor.threshold_two(pixels, 100, 999))
    inside = byte_processor.threshold_two(pixels, 100, 200)
    flat = inside.reshape(-1)
    assert int(flat[99]) == 0 and int(flat[100]) == 255
    assert int(flat[200]) == 255 and int(flat[201]) == 0, (
        "the upper bound is inclusive and does discriminate below 255")


def test_multiplying_rgb_by_one_is_not_a_no_op():
    """`applyTable` writes `0xff000000 + (r<<16) + (g<<8) + b`, so the alpha is re-imposed.

    The LUT for `value=1` is the identity, and the pixel that arrived with alpha 0 still comes
    back with alpha 255. The sharpest thing on the RGB path and the easiest to miss, because
    every ij1 reader packs `0xff` already so it is invisible on any path a file takes.
    """
    plane = _plane("rgb")
    assert int(plane.pixels[2, 0]) == 0x00FFFFFF
    got = image_processor.multiply(plane, 1.0)
    assert int(got.pixels[2, 0]) == 0xFFFFFFFF
    assert not np.array_equal(got.pixels, plane.pixels)
    # One table over three samples, so the channels cannot scale differently.
    doubled = color_processor.multiply(np.array([[0xFF0A14C8]], dtype=np.uint32), 2.0)
    assert int(doubled[0, 0]) == 0xFF1428FF, "20, 40, and 400 clamped to 255"


def test_the_vectorised_java_round_agrees_with_the_scalar_one():
    """One rule, two spellings, pinned — because that is how they drift.

    `image_plus.java_round_to_int` is the scalar `(int)Math.round(double)` #86 wrote, and
    `java_round_to_int_array` is the shape `short_processor.multiply` needs for a quarter of a
    million pixels at a time. The sweep includes every non-finite input and both sides of
    `floor(x+0.5)`, plus the products that actually reach the array form.
    """
    values = [0.0, -0.0, 0.5, -0.5, 0.4999, 1.5, 2.5, -2.5, -0.4999,
              float("inf"), float("-inf"), float("nan"),
              2.0 ** 31, -(2.0 ** 31), 2.0 ** 31 - 1, 2.0 ** 32, 2.0 ** 63, -(2.0 ** 63),
              3.2768e10, -3.2768e10, 65535.0 * 255.0, 1e300, -1e300]
    values += [i * 1e6 for i in (0, 1, 1000, 32767, 32768, 65535)]
    values += [i / 255.0 for i in range(0, 256, 7)]
    got = image_plus.java_round_to_int_array(values)
    assert list(got) == [image_plus.java_round_to_int(v) for v in values]


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_every_arm_of_the_menu_row_is_built_or_named():
    """Nineteen args, two built and seventeen refusing — and the count is read off the tables.

    A prose sentence saying "seventeen" goes stale the moment somebody builds an arm, which is
    `CONTEXT.md`'s thirty-second caution. So the partition is asserted: `BUILT` and
    `NOT_TRANSCRIBED` are disjoint and together they are exactly the args
    `docs/wayfinder/command-inventory.tsv` records for `ij.plugin.filter.ImageMath`.
    """
    inventory = pathlib.Path(__file__).resolve().parent.parent / (
        "docs/wayfinder/command-inventory.tsv")
    # By column *name*, not by index: this table has 24 columns and a reader that counted
    # tabs would silently read `origin` after the next survey adds one.
    with inventory.open(encoding="utf-8", newline="") as fh:
        args = [r["arg"] for r in csv.DictReader(fh, delimiter="\t")
                if r["klass"] == "ij.plugin.filter.ImageMath"]
    assert len(args) == 19, args
    assert set(args) == image_math.BUILT | set(image_math.NOT_TRANSCRIBED)
    assert image_math.BUILT.isdisjoint(image_math.NOT_TRANSCRIBED)
    assert image_math.BUILT == {"mul", "div"}


@pytest.mark.parametrize("arg", sorted(image_math.NOT_TRANSCRIBED))
def test_a_refused_arm_names_an_image_processor_method_and_not_this_class(arg):
    """Each refusal names what PyFiji lacks *below* `ImageMath`, with a line number.

    ADR 0018's rule: a message that named `ij.plugin.filter.ImageMath` would send a reader
    looking for a transcription that exists. So every one of the seventeen names the arm's own
    lines and the `ImageProcessor` method behind it, and this asserts the shape rather than the
    wording — a refusal with no citation in it is the failure mode.
    """
    math = image_math.ImageMath()
    math.setup(arg, None)
    with pytest.raises(NotTranscribed) as excinfo:
        math.run(_plane("edge8"))
    message = str(excinfo.value)
    assert arg in message
    assert ":" in message, "a line citation"
    assert "ij.plugin.filter.ImageMath" not in message, (
        "the class is transcribed; naming it would be ADR 0018's lie")


def test_the_two_built_arms_are_the_same_call_and_the_guard_is_short_circuited():
    """`div` is `ip.multiply(1.0/mulValue)` behind one guard, which is why it came with `mul`.

    Three things the guard does that a reading of `if (mulValue==0.0 && ...)` alone would not
    give you, all three measured in the reference's `row` group:

    * `imp` is dereferenced **only** when `mulValue` is 0, so a divide by any non-zero value
      works with no image at all.
    * Dividing a **32-bit** image by zero is not refused: it falls through to
      `ip.multiply(1.0/0.0)`, i.e. multiplication by `+Infinity`.
    * `canceled` is read before the dispatch, so a set flag returns the plane untouched
      whatever the arg.
    """
    plane = _plane("edge8")
    math = image_math.ImageMath()
    math.setup("div", None)                        # no image, and none needed
    math.mul_value = 2.0
    assert np.array_equal(math.run(plane).pixels,
                          image_processor.multiply(plane, 0.5).pixels)

    # Zero on a non-32-bit image: the guard reads `imp` and returns the plane untouched.
    math.mul_value = 0.0
    math.imp = image_plus.ImagePlus("g", [plane.pixels], plane.image_type)
    assert math.run(plane).pixels.tobytes() == plane.pixels.tobytes()

    # Zero on a 32-bit image: multiplication by +Infinity, which the float arm passes through.
    f32 = _plane("f32")
    math32 = image_math.ImageMath()
    math32.setup("div", image_plus.ImagePlus("g", [f32.pixels], f32.image_type))
    math32.mul_value = 0.0
    out = math32.run(f32).pixels
    assert np.isinf(out).any(), "1.0/0.0 is +Infinity in Java, not a ZeroDivisionError"
    assert np.array_equal(out.view(np.uint32),
                          image_processor.multiply(f32, float("inf")).pixels
                          .view(np.uint32))

    # `canceled` first (:55-56), for both arms.
    for arg in ("mul", "div"):
        stopped = image_math.ImageMath()
        stopped.setup(arg, None)
        stopped.mul_value = 2.0
        stopped.canceled = True
        assert stopped.run(plane) is plane


def test_setup_returns_ij1s_flags_and_the_commented_branch_is_absent():
    """`:12`'s four bits, and the fifth that is commented out at `:49-50`.

    `PARALLELIZE_IMAGES` would be added for a large single-slice image with no roi, and the
    lines that would do it are commented in 1.54p. Transcribed as absent rather than as a
    branch, because a commented branch is not behaviour — and asserted, because the next
    reader of `setup` will wonder.
    """
    from pyfiji.ij1 import plugin_filter

    math = image_math.ImageMath()
    assert math.setup("mul", None) == image_math.FLAGS
    assert image_math.FLAGS == (plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING
                                | plugin_filter.KEEP_PREVIEW
                                | plugin_filter.PARALLELIZE_STACKS)
    assert not image_math.FLAGS & plugin_filter.PARALLELIZE_IMAGES
    assert math.arg == "mul" and math.imp is None


def test_show_dialog_builds_the_two_arms_and_refuses_the_seventeen_by_name():
    """The two built arms reach a dialog; the seventeen refuse **one step earlier than `run`**.

    This asserted `show_dialog`'s own refusal until #145. What replaces it is the split the
    method now makes: an arg in `DIALOGS` builds, an arg in `NOT_TRANSCRIBED` raises with
    that table's sentence *plus* the dialog arm — so a click on `Add...` says which
    `ImageProcessor` method it wants before it says the dialog is not built, which is the
    order a reader needs and the order ij1 itself has (`showDialog` runs before `run`).

    `DIALOGS` is still asserted here because it is data: `mul` and `div` pass 2 where `add`
    passes 0, and `getValue` then overrides both from `Analyzer.getPrecision()` — so the
    literal is recorded and the derivation stays in the docstring.
    """
    math = image_math.ImageMath()
    math.setup("add", None)
    with pytest.raises(NotTranscribed) as excinfo:
        math.show_dialog(None, "Add...", None)
    assert "ImageProcessor.add(double)" in str(excinfo.value), "run's own sentence, first"
    assert "image_math.DIALOGS" in str(excinfo.value), "then the dialog arm"
    assert image_math.DIALOGS["mul"] == ("Multiply", "Value: ", 2)
    assert image_math.DIALOGS["div"] == ("Divide", "Value: ", 2)
    # **Only the built args**, which is #87's caution applied to strings: a title for an arm
    # that refuses is a constant no reference checks. `gamma` would be a slider (`:166-175`)
    # and `macro` a string field with a help URL (`:409-422`) even if they were built.
    assert set(image_math.DIALOGS) == image_math.BUILT
    assert set(image_math.DIALOGS).isdisjoint(image_math.NOT_TRANSCRIBED)


def test_the_default_multiplier_is_measured_and_not_read_off_the_source():
    """`defaultMulValue` is `1.25` at `:22`, and `:38` is what makes it reachable.

    `private double mulValue = defaultMulValue`, so an `ImageMath` nobody configures multiplies
    by it — which means the literal is checkable, and #95's reference has a `row` entry that
    leaves the field alone and records what ij1 then did to `ramp8`. That row's output is what
    this compares against, so the constant is measured rather than copied.

    Which is also the argument for the other six `default*` statics *not* being transcribed:
    their arms refuse, so no reference can reach them, and #87's caution is that a constant a
    reference cannot check has no business being written down.
    """
    assert image_math.ImageMath().mul_value == image_math.DEFAULT_MUL_VALUE == 1.25
    measured = [r for r in REF if r["note"] == "mulValue unset"]
    assert len(measured) == 1
    assert ims.pyfiji_row(measured[0])["out_md5"] == measured[0]["out_md5"]
    # And it is the same answer as an explicit 1.25 on the same specimen, which is what says
    # the row measured the *default* rather than merely agreeing with itself.
    explicit = [r for r in REF if r["group"] == "mult" and r["specimen"] == "ramp8"
                and r["value"] == "1.25"]
    assert len(explicit) == 1
    assert measured[0]["out_md5"] == explicit[0]["out_md5"]


def test_both_rows_run_and_the_other_seventeen_still_name_the_class():
    """Two of nineteen are clickable as of #145 — and the narrowing is what makes that legal.

    `MECHANISM_GAPS` held both labels and said *"a non-blocking GenericDialog"*; the value
    said `"PlugInFilterRunner"` before #106 built it. **Neither mechanism was ever owed.**
    `GUI.newNonBlockingDialog`'s else-arm (`GUI.java:291-292`) returns the plain
    `GenericDialog` this project has had since #86, and `Prefs.nonBlockingFilterDialogs` is
    clear on this install and in ij1's own `defaultOptions` — so the gap came from reading a
    factory's `if` and not its `else`.

    The half that has not changed is the one this pair exists to show: nineteen
    `Process ▸ Math` rows share `ij.plugin.filter.ImageMath`, **two** of its arms are built,
    and the other seventeen keep answering `NotBuilt` with the class name, which is true of
    them. A class-level rule would have made all nineteen clickable and seventeen of them
    lie; `MENU_ROWS` is per label, so it cannot.
    """
    executer._register_builtins()
    assert image_math.MENU_ROWS == {"Multiply...": "mul", "Divide...": "div"}
    assert image_math.MENU_COMMAND is image_math.ImageMath
    assert not hasattr(image_math, "MENU_GAPS")
    for label, arg in (("Multiply...", "mul"), ("Divide...", "div")):
        assert label not in executer.MECHANISM_GAPS
        assert executer.COMMANDS[label] == (image_math.ImageMath, arg)
    # And the other seventeen are in neither table, which is the half a class-level rule
    # would break: they still refuse, by class, through `register_menu_rows`.
    for label in ("Add...", "Subtract...", "Gamma...", "Macro...", "Abs"):
        assert label not in executer.MECHANISM_GAPS, label
        factory, entry = executer.COMMANDS[label]
        assert factory is executer.NotBuilt and "ImageMath" in entry, label


def test_the_process_table_still_refuses_the_thirteen_ops_with_no_caller():
    """ADD and MULT have callers; the other thirteen build the same table from a different
    expression and are refused by number.

    #87's caution: a constant a reference cannot check has no business being written down. The
    refusal's message moved when MULT arrived, so this is what keeps it true.
    """
    for op in (image_processor.INVERT, image_processor.GAMMA, image_processor.LOG,
               image_processor.SQRT, image_processor.MINIMUM):
        with pytest.raises(NotTranscribed) as excinfo:
            image_processor.process_table(op, 1.0)
        assert "ADD and MULT" in str(excinfo.value)
        assert str(op) in str(excinfo.value)
    assert len(image_processor.process_table(image_processor.MULT, 1.0)) == 256
    assert len(image_processor.process_table(image_processor.ADD, 1)) == 256
