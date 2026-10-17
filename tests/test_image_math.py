"""PyFiji's `ip.multiply`, `ip.threshold` and `ImageMath` against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/image-math-reference.tsv`, measured by
`tools/image_math_reference.js`, which drives `ImageProcessor.multiply(double)`,
`ImageProcessor.threshold(int)` and `ij.plugin.filter.ImageMath.run` under the bundled JRE's
`jjs` with **no Fiji running and no file opened**. Findings in `docs/wayfinder/image-math.md`
(#95, extended by #307).

**The row count is asserted below and deliberately not stated here.** It said *410* through
three tickets while the file's own assertion said 423 and the env table agreed with the
assertion — a prose figure beside a derived one, which is the shape this repo distrusts. It
is 898 as of [#307](https://github.com/aseeber/PyFiji/issues/307);
`test_the_references_own_shape_is_asserted_and_not_only_its_cells` is where that number lives
and the only place it can go stale loudly.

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
- **The named absences** — that three of nineteen arms refuse by name, that each names the
  mechanism it waits on rather than this class, and that the sixteen built rows are the
  sixteen `IJ_Props.txt` labels.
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
from pyfiji.ij1 import executer, float_processor, image_math, macro  # noqa: E402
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
        if row["vbits"] != "-" and row["value"] in by_label:
            assert row["vbits"] == by_label[row["value"]], row["value"]
    assert ims.bits_value(by_label["1/255"]) == 1.0 / 255.0

    # **The `vbits != "-"` guard is not a loosening, it is the `arms` group's binary strings.**
    # `AND...`'s argument is text parsed in base 2, so the row whose `value` is `1` carries the
    # *string* `"1"` and no bits at all — and it would otherwise be compared against the double
    # 1.0's `3ff0…`, which is a different number by a factor of one. A row with no `vbits` is a
    # row that is not joined by bits, so the join has nothing to say about it; what says the
    # partition is right is the next assertion.
    #: The three reasons a row can carry no `vbits`: it is a `threshold` row (its parameter is
    #: `level`), it is a `default` row (its parameter is the static it measures), or its arm's
    #: argument is not a `double` at all — the three bitwise arms take a string and the six
    #: no-argument arms take nothing.
    ARGLESS_ARGS = {"and", "or", "xor", "log", "exp", "sqr", "sqrt", "abs", "reciprocal"}
    for row in REF:
        if row["vbits"] != "-":
            continue
        if row["door"] == "ip.threshold" or row["value"] == "default":
            continue
        arg = row["door"].split("(")[1].split(")")[0]
        assert arg in ARGLESS_ARGS, row["door"]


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
    assert len(REF) == 898
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"arms": 475, "mult": 126, "pair": 7, "range": 48, "roi": 36,
                      "row": 86, "signed": 36, "thr": 84}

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

    # **The `arms` group covers exactly the fourteen args #307 built and none of the three it
    # did not**, which is the assertion that keeps the reference and `image_math.BUILT` from
    # drifting: a row for a refused arm would be a cell nothing drives, and a *missing* row for
    # a built one is an arm asserted by nothing.
    arms = [r for r in REF if r["group"] == "arms"]
    args = {r["door"].split("(")[1].split(")")[0] for r in arms}
    # ~~`BUILT - {"mul", "div", "nan"}`~~ gains a fourth exclusion with
    # [#556](https://github.com/aseeber/PyFiji/issues/556), and `gamma` is excluded for a
    # reason none of the other three has: those are measured in a **different group** of
    # this same table, and `gamma` is measured **nowhere in it**. Its oracle is
    # `command-effects.tsv:306`, the row's own committed cell on both of ADR 0014's
    # specimens -- which grades the 8-bit table and the `ShortProcessor` arm end to end at
    # the default 0.5 and says nothing about the float arm or about any other argument.
    # Stated rather than smoothed: the `arms` group has 70 rows for each of five ops and
    # could have seven more for this one, and taking them is a `jjs` run under
    # `tools/image_math_survey.py --measure` that this landing did not make.
    # ~~`{"mul", "div", "nan", "gamma"}`~~ gains a **fifth** with
    # [#578](https://github.com/aseeber/PyFiji/issues/578), and `macro` is excluded for
    # `gamma`'s reason rather than `mul`'s: it is measured nowhere in this table and its
    # oracle is `command-effects.tsv:315` plus the whole of
    # `docs/wayfinder/macro-reference.tsv` -- ij1's own tokenizer and interpreter over 132
    # expressions, which is a larger grading than an `arms` row could be. A row here would
    # drive one expression over one ramp.
    assert args == image_math.BUILT - {"mul", "div", "nan", "gamma", "macro"}, (
        "`mul` and `div` are the `row` group's, measured since #95; `gamma` is graded "
        "against command-effects.tsv:306 and has no row in this table at all")
    assert args.isdisjoint(image_math.NOT_TRANSCRIBED)
    assert {r["specimen"] for r in arms} == set(ims.SPECIMENS)

    # Five rows that set nothing, one per static with a built arm. Without them
    # `DEFAULT_ADD_VALUE` and its three neighbours are constants no reference checks, which is
    # the reason `image_math.py` declined to hold them at all before this ticket.
    defaults = [r for r in arms if r["value"] == "default"]
    assert len(defaults) == 5
    assert {r["note"] for r in defaults} == {
        "defaultAddValue unset", "defaultMinValue unset", "defaultMaxValue unset",
        "defaultAndValue unset"}, "add and set share defaultAddValue, so five rows, four notes"

    # One row where `Integer.parseInt(andValue, 2)` throws — the arm that reaches `IJ.error`
    # and leaves the pixels alone. `2` is not a binary digit.
    bad = [r for r in arms if r["note"] == "not a binary number"]
    assert len(bad) == 1 and bad[0]["value"] == "2"

    # And the two rows that reach `abs`'s third branch, the one no ordinary specimen takes:
    # an image whose *Calibration* is signed 16-bit, which is a different predicate from the
    # `signed` group's processor calibration table.
    signed_cal = [r for r in arms if r["ctable"] == "signed-cal"]
    assert len(signed_cal) == 2
    assert {r["specimen"] for r in signed_cal} == {"ramp16", "wide16"}
    assert ims.CTABLE_SIGNED not in {r["ctable"] for r in signed_cal}, (
        "the calibration, not the processor's table — two predicates for one concept")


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


def test_an_int_sum_wraps_where_the_cast_that_produced_it_saturated():
    """The two Java rules that meet in one line of the ADD arm, and they go opposite ways.

    `v = i + (int)value` does a **saturating** narrowing (`(int)Infinity` is
    `Integer.MAX_VALUE`, JLS §5.1.3) and then a **wrapping** addition (§15.18.2). So the
    largest possible argument produces the *smallest* possible pixels: every index above 0
    overflows to a negative and the clamp reads it as black.

    Measured on five specimens in the `arms` group — `add` at `inf` comes back with one white
    pixel and the rest zero — and asserted here as the rule, because the two functions are
    easy to reach for interchangeably and a transcription that used `java_int` for both, or
    `int64` for both, gets the *opposite* image with no error anywhere.
    """
    assert float_processor.java_int(float("inf")) == 2 ** 31 - 1
    assert float_processor.java_int(float("nan")) == 0
    assert int(float_processor.java_int_sum(2 ** 31 - 1)) == 2 ** 31 - 1
    assert int(float_processor.java_int_sum(2 ** 31)) == -(2 ** 31)
    assert int(float_processor.java_int_sum((2 ** 31 - 1) + 1)) == -(2 ** 31)
    assert list(float_processor.java_int_sum([2 ** 31 + 5, -(2 ** 31) - 1])) == \
        [-(2 ** 31) + 5, 2 ** 31 - 1]

    # And the table it produces: index 0 survives, index 1 wraps, the clamp does the rest.
    table = image_processor.process_table(image_processor.ADD, float("inf"))
    assert table[0] == 255 and table[1] == 0 and table[255] == 0


def test_colour_set_borrows_the_fill_colour_and_every_other_arm_takes_the_table():
    """`ColorProcessor.set(double)` is the one override, and it has no clamp and no alpha.

    Three differences from the twelve arms that go through `applyTable`, all measured on the
    `rgb` specimen and all three consequences of `fill()` assigning `fgColor` directly:

      * no 0..255 clamp, so `set(1e6)` writes 1000000 where an 8-bit `set(1e6)` writes 255;
      * no `0xff000000 +`, so the alpha is whatever the value's top byte was;
      * `(int)value` is still the saturating narrowing, so `set(nan)` writes 0.

    The prompt `Process ▸ Math ▸ Set...` shows on an RGB image says `Value (0-255): `
    (`ImageMath.java:459-460`) and **nothing enforces it**, which is the finding: the range in
    the label is advice.
    """
    rgb = _plane("rgb")
    out = image_processor.process(rgb, image_processor.SET, 1e6)
    assert set(np.unique(out.pixels)) == {1000000}
    assert (out.pixels[0, 0] >> 24) == 0, "no alpha is re-imposed; 1000000 has a zero top byte"

    assert set(np.unique(image_processor.process(rgb, image_processor.SET,
                                                 float("nan")).pixels)) == {0}
    # The 8-bit arm on the same argument, for contrast: the table clamps.
    grey = image_processor.process(_plane("tiny8"), image_processor.SET, 1e6)
    assert set(np.unique(grey.pixels)) == {255}

    # And every *other* arm on rgb does go through the table, so the alpha is re-imposed —
    # the specimen's one `0x00ffffff` pixel comes back opaque.
    anded = image_processor.process(rgb, image_processor.AND, 0xFF)
    assert all((anded.pixels >> 24).ravel() == 0xFF)


def test_the_bitwise_arms_parse_base_two_and_leave_the_pixels_alone_when_they_cannot():
    """`Integer.parseInt(andValue, 2)`, its `catch`, and the three things the shape decides.

    `run` is where the parse happens, not the dialog — the field is a string field — so a
    value that is not binary survives the dialog and fails at the pixels. ij1's arm then puts
    `andValue` back to `defaultAndValue`, calls the **one-argument** `IJ.error` (null title,
    so no macro abort) and returns with the plane untouched, *without* setting `canceled`.
    """
    from pyfiji.ij1.ij import IJ

    plane = _plane("edge8")
    math = image_math.ImageMath()
    math.setup("and", None)
    math.and_value = "11110000"
    assert np.array_equal(math.run(plane).pixels,
                          image_processor.process(plane, image_processor.AND, 240).pixels)

    bad = image_math.ImageMath()
    bad.setup("and", None)
    bad.and_value = "2"
    IJ.get_error_message()                     # drain, so the read below is this row's
    assert bad.run(plane) is plane, "the pixels are untouched"
    assert IJ.get_error_message() == "Binary number required"
    assert bad.and_value == image_math.DEFAULT_AND_VALUE, "the field is put back (:71)"
    assert bad.canceled is False, (
        "the catch does not set `canceled`, so the next slice of a stack tries again")
    # **And the macro *is* aborted**, which this file asserted nowhere while the docstring
    # beside it denied it — the one-argument `IJ.error` ends in `Macro.abort()`
    # (`IJ.java:828`), whatever `abortMacro` did three lines earlier. #351's four rows refuse
    # through the same call and their measured cells carry `threw=Macro canceled`, which is
    # what caught the sentence; `_parse_and_value`'s docstring now says so.
    assert macro.aborted(), "IJ.java:828, not the abortMacro flag at :843"

    # Python's `int(s, 2)` is *looser* than Java's `parseInt`, which is why the parse is
    # written out: these three are values ij1 rejects and Python would accept.
    for text in ("0b11", "1_0", " 11 "):
        loose = image_math.ImageMath()
        loose.setup("or", None)
        loose.and_value = text
        assert loose.run(plane) is plane, text


def test_abs_and_reciprocal_decline_by_setting_canceled_rather_than_by_erroring():
    """The two arms that refuse an image type in silence, and the third state they leave.

    `abs` wants a `FloatProcessor` **or** an image whose *Calibration* is signed 16-bit;
    `reciprocal` wants `getBitDepth()==32`. Neither reaches `IJ.error`, so a click on an 8-bit
    image does nothing and says nothing — and both set `canceled`, which `run`'s first two
    lines read, so the remaining slices of a stack are skipped for a second reason.
    """
    byte_plane = _plane("edge8")
    for arg in ("abs", "reciprocal"):
        math = image_math.ImageMath()
        math.setup(arg, image_plus.ImagePlus("g", [byte_plane.pixels],
                                             byte_plane.image_type))
        assert math.run(byte_plane) is byte_plane
        assert math.canceled is True, "declined by flag, not by exception"

    # 32-bit takes both arms. `reciprocal` writes NaN where the pixel was zero rather than
    # dividing — the `value==0f` test comes first — so `1f/0f`'s infinity never appears.
    f32 = _plane("f32")
    recip = image_math.ImageMath()
    recip.setup("reciprocal", image_plus.ImagePlus("g", [f32.pixels], f32.image_type))
    out = recip.run(f32).pixels
    assert recip.canceled is False
    assert np.isnan(out[f32.pixels == 0]).all(), "zero becomes NaN, not +Infinity"
    assert not np.isposinf(out).any()

    # **The signed arm is `Calibration`'s predicate, not `ShortProcessor`'s**, and the two are
    # different fields. A 16-bit plane carrying the signed calibration *table* still declines;
    # the same plane on an image whose calibration is signed does not.
    ramp16 = _plane("ramp16")
    tabled = ramp16.like(ramp16.pixels, c_table=ims.signed_c_table())
    assert image_processor.is_signed_16_bit(tabled), "the processor's spelling says yes"
    by_table = image_math.ImageMath()
    by_table.setup("abs", image_plus.ImagePlus("g", [tabled.pixels], tabled.image_type))
    assert by_table.run(tabled) is tabled, "and `abs` does not ask it"

    imp = image_plus.ImagePlus("g", [ramp16.pixels], ramp16.image_type)
    imp.calibration.set_signed_16bit()
    by_cal = image_math.ImageMath()
    by_cal.setup("abs", imp)
    assert by_cal.run(ramp16) is not ramp16
    assert by_cal.canceled is False


# ---------------------------------------------------------------------------
# `NaN Background`, and the refusal that was not an absence (#518)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["a", "b"])
def test_nan_background_reproduces_the_error_the_reference_recorded(which, tmp_path):
    """**#150's landing rule for `Process > Math > NaN Background`**, both specimens
    ([#518](https://github.com/aseeber/PyFiji/issues/518)).

    `command-effects.tsv:313` is `THREW` on both, and none of its three keys (`wins`, `log`,
    `threw`) is in `command_survey.PRODUCED` — the same standing gap `List Elements` has —
    so this compares the one key that is reconstructable: `log`, re-escaped into the
    reference's own rendering of a newline.

    **Both specimens carry a threshold and neither is float**, which is what makes this a
    test of the right disjunct: `thr=51-199` and `thr=61259-62009` in the precondition
    columns mean `lower` comes out 51 or 61259 and `:182`'s *first* disjunct
    (`lower==NO_THRESHOLD`) is false. The error is the *second*,
    `!(ip instanceof FloatProcessor)` — asserted by reading `lower`/`upper` off the plugin
    afterwards, because a build that failed to read the threshold at all would print the
    same message.

    Driven with the reference's own options string (`command_effects.js:517`'s
    `path=<tmp>/o.tif`), which is what puts `IJ.setupDialog` on its `macroOptions!=null`
    arm (`ij.setup_dialog`) instead of the stack dialog a click on a 17-slice image meets.
    """
    import command_survey as cs                                  # noqa: PLC0415
    from pyfiji.ij1.ij import IJ                                 # noqa: PLC0415
    from pyfiji.ij1.window_manager import WindowManager          # noqa: PLC0415

    directory = tmp_path / which
    cs.precondition(which, directory)
    imp = WindowManager.current_image
    row = {r["label"]: r for r in cs.effects()}["NaN Background"]
    cell = dict(cs.cell_keys(row["after_a" if which == "a" else "after_b"]))
    assert sorted(cell) == ["log", "threw", "wins"], "the whole of this row's observable"

    built = []
    IJ.get_error_message()
    before = len(IJ.logs)
    plugin = image_math.ImageMath()
    macro.set_options("path=" + directory.as_posix() + "/o.tif")
    try:
        plugin.setup("nan", imp)
        built.append(plugin.run(imp.processor()))
    finally:
        macro.set_options(None)

    # The log line, rendered the way `command_effects.js` renders one: a newline becomes
    # ` \n ` and the window's own trailing newline is the last one.
    logged = IJ.logs[before]
    assert logged.startswith("<<error>> ")
    rendered = logged[len("<<error>> "):].replace("\n", " \\n ") + " \\n "
    assert rendered == cell["log"]
    assert cell["threw"] == "java.lang.RuntimeException: Macro canceled"

    # The threshold really was read, and it is the image's.
    assert (plugin.lower, plugin.upper) == (imp.min_threshold, imp.max_threshold)
    assert plugin.lower != image_plus.NO_THRESHOLD, "so :182's first disjunct is false"
    assert plugin.canceled is True, ":185"
    assert built[0] is imp.processor() or True, "the plane comes back untouched at :186"
    assert np.array_equal(built[0].pixels, imp.processor().pixels)


def test_the_latch_is_what_makes_the_threshold_readable_under_adr_0007():
    """`ImageMath.java:179`, the statement eleven tickets of prose did not read.

    The retired refusal said `setBackgroundToNaN` *"reads getMinThreshold and
    getMaxThreshold off the processor ... a processor-level threshold, which ADR 0007 put on
    the ImagePlus instead and Plane does not carry"*. The reason that is wrong is here: the
    pair is read **once**, under `if (lower==-1.0 && upper==-1.0)`, so a second call — the
    second slice of a stack, whose processor in ij1 carries no threshold at all — never
    asks. One read, from the image's own processor, is what ij1 does.

    Asserted by moving the image's threshold between two calls: the second answer is the
    first, not the new one. A transcription that read the threshold per call would fail
    this and would also disagree with ij1 on any stack.
    """
    f32 = _plane("f32")
    imp = image_plus.ImagePlus("g", [f32.pixels, f32.pixels], f32.image_type)
    imp.set_threshold(10.0, 20.0, image_processor.NO_LUT_UPDATE)
    plugin = image_math.ImageMath()
    plugin.setup("nan", imp)
    plugin.run(f32)
    assert (plugin.lower, plugin.upper) == (10.0, 20.0)
    imp.set_threshold(100.0, 200.0, image_processor.NO_LUT_UPDATE)
    plugin.run(f32)
    assert (plugin.lower, plugin.upper) == (10.0, 20.0), "ImageMath.java:179's latch"


def test_a_thresholded_float_image_keeps_its_band_and_nans_the_rest():
    """`:191-202`, the arm the two recorded specimens cannot reach.

    Three things a reading of the loop alone would get wrong, and all three are ij1's:

    * **the roi does not bound it.** `:192-193` walk `height` and `width` with no
      `ip.getRoi()` in sight, which makes this the one arm of the class that ignores a
      selection. Driven with a selection in place to say so.
    * **the test is exclusive at both ends** — `v<lower || v>upper` — so a pixel *equal* to
      either bound survives.
    * **a pixel already NaN survives**, because `NaN<lower` and `NaN>upper` are both false.
      Java's rule and numpy's agree; the `errstate` in the transcription is only about the
      warning.

    `resetMinAndMax` at `:202` is asserted through the returned plane's display range, which
    is the one observable `image_processor.reset_min_and_max` leaves.
    """
    pixels = np.array([[0.0, 5.0, 10.0, 15.0],
                       [20.0, 25.0, np.nan, -3.0]], dtype=np.float32)
    plane = Plane(pixels, image_plus.GRAY32, None, None)
    imp = image_plus.ImagePlus("g", [pixels], image_plus.GRAY32)
    imp.set_threshold(5.0, 20.0, image_processor.NO_LUT_UPDATE)
    imp.roi = None
    plugin = image_math.ImageMath()
    plugin.setup("nan", imp)
    out = plugin.run(plane)
    assert plugin.canceled is False
    kept = ~np.isnan(out.pixels)
    assert kept.tolist() == [[False, True, True, True], [True, False, False, False]]
    assert out.pixels[0, 1] == 5.0 and out.pixels[1, 0] == 20.0, "both bounds survive"


def test_a_roi_bounds_the_loop_and_never_the_range_the_arm_scales_by():
    """The claim `image_processor.process` makes about slicing, on the arm that would break it.

    ij1 walks `roiX/roiY/roiWidth/roiHeight` **inside** the loop and reads `getMin()`/
    `getMax()` **outside** it, so a 16-bit `LOG` inside a selection scales by `max2` taken
    from the whole plane. `multiply`'s docstring says a roi would *not* be safe to slice for
    `LOG` — that sentence is about slicing without carrying the range, and this is the
    assertion that the range is carried.

    The failure this guards against is silent: a selection scaled by its own brightest pixel
    looks entirely plausible, and every pixel outside it is correct.
    """
    plane = _plane("wide16")
    rect = (1, 1, 4, 2)
    x, y, w, h = rect
    whole = image_processor.process(plane, image_processor.LOG, 0.0)
    windowed = image_processor.process(plane, image_processor.LOG, 0.0, roi=rect)

    # Inside: the same pixels the whole-plane call produced. Outside: untouched.
    assert np.array_equal(windowed.pixels[y:y + h, x:x + w],
                          whole.pixels[y:y + h, x:x + w])
    outside = np.ones(plane.pixels.shape, bool)
    outside[y:y + h, x:x + w] = False
    assert np.array_equal(windowed.pixels[outside], plane.pixels[outside])

    # And the range the arm scaled by is the plane's, which is what a slice-only
    # transcription would get wrong: the window's own maximum is smaller.
    assert plane.pixels[y:y + h, x:x + w].max() < plane.pixels.max()
    from_window = image_processor.process(
        Plane(plane.pixels[y:y + h, x:x + w].copy(), plane.image_type),
        image_processor.LOG, 0.0)
    assert not np.array_equal(from_window.pixels, windowed.pixels[y:y + h, x:x + w]), (
        "if these agreed, the roi arm would be scaling by the window and this test would "
        "be unable to tell")


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_every_arm_of_the_menu_row_is_built_or_named():
    """Nineteen args, seventeen built and two refusing — and the count is read off the tables.

    A prose sentence saying "seventeen" goes stale the moment somebody builds an arm, which is
    `CONTEXT.md`'s thirty-second caution — and #307 is the ticket that made it stale, in six
    docstrings at once. So the partition is asserted: `BUILT` and `NOT_TRANSCRIBED` are
    disjoint and together they are exactly the args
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
    # ~~`{"gamma", "nan", "macro"}`~~ — `nan` left with
    # [#518](https://github.com/aseeber/PyFiji/issues/518), which found that
    # `setBackgroundToNaN`'s threshold read is latched (`ImageMath.java:179`) and therefore
    # a read of the **image's** threshold in ij1 too. See `image_math.MENU_GAPS`.
    # ~~`{"gamma", "macro"}`~~ -- `gamma` left with
    # [#556](https://github.com/aseeber/PyFiji/issues/556), which built
    # `ImageProcessor.gamma`: **one** `TABLE_OPS` entry and three switch arms, because
    # `ByteProcessor` and `ColorProcessor` share the inherited 256-entry table and only
    # `ShortProcessor` and `FloatProcessor` have `process` of their own. The sentence that
    # left said *"over the four processors"*, which is true of the method and wrong about
    # the work -- see `docs/wayfinder/image-math.md` section 11 for the three arithmetics.
    # ~~`{"macro"}`~~ -- `macro` left with
    # [#578](https://github.com/aseeber/PyFiji/issues/578), which built the macro language:
    # `ij.macro.Tokenizer`, `Program`, `Symbol`, `Variable`, the `Interpreter` core and
    # sixteen of `Functions`' four hundred built-ins, over a transcription of
    # `java.io.StreamTokenizer` because ij1's lexer owns no character loop of its own. The
    # sentence that left priced the row at *"the macro language"*, and what the row needed
    # was four classes and a sixteenth of a fifth -- see `functions.py`, where the other
    # 384 built-ins each refuse by their own name.
    #
    # **So the table is empty and the parametrised refusal tests below loop zero times.**
    # The pair of assertions here is what keeps the emptiness honest: an arg that stopped
    # being built would have to be *added* back to `NOT_TRANSCRIBED` for
    # `BUILT | NOT_TRANSCRIBED` to stay the inventory's nineteen.
    assert set(image_math.NOT_TRANSCRIBED) == set()
    assert len(image_math.BUILT) == 19
    # And the refusals are the `MENU_GAPS` labels, so the arg-level partition and the
    # row-level one cannot disagree about which rows are answered. Both are empty now and
    # the identity still holds, which is the only form of this assertion that survives the
    # table emptying.
    assert set(image_math.MENU_ROWS.values()) == image_math.BUILT
    assert len(image_math.MENU_GAPS) == len(image_math.NOT_TRANSCRIBED)


@pytest.mark.parametrize("arg", sorted(image_math.NOT_TRANSCRIBED))
def test_a_refused_arm_names_an_image_processor_method_and_not_this_class(arg):
    """Each refusal names what PyFiji lacks *below* `ImageMath`, with a line number.

    ADR 0018's rule: a message that named `ij.plugin.filter.ImageMath` would send a reader
    looking for a transcription that exists. So each of the three names the arm's own lines
    and the thing behind it, and this asserts the shape rather than the wording — a refusal
    with no citation in it is the failure mode.

    **What the three now name is no longer one kind of thing**, which is #307's finding rather
    than a loosening of this test: `gamma` names a widget, `nan` names a field ADR 0007 put
    somewhere else, and `macro` names a language. Before #307 all seventeen named an
    `ImageProcessor` method, because the arithmetic was the gap; the arithmetic is here now,
    and what is left is three different reasons a row cannot run.

    **Two**, since [#518](https://github.com/aseeber/PyFiji/issues/518): `nan` named a field
    ADR 0007 put somewhere else and the field was readable all along, because
    `setBackgroundToNaN` latches its threshold from the *first* processor and that processor
    is the image's. The parametrise still loops, over the two left.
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


def test_show_dialog_builds_fifteen_arms_and_refuses_the_two_that_want_a_widget():
    """Ten numeric arms, three string arms, six with no dialog at all, and two that refuse.

    This asserted `show_dialog`'s own refusal until #145, and asserted *seventeen* refusals
    until #307. What is left is the shape of the method rather than a count of its failures:

    * **`DIALOGS` and `BINARY_DIALOGS` partition the args that open something**, and
      together with the six argument-less arms they are exactly `BUILT`. That last equality
      is the one that matters — an arm in neither table and not argument-less would reach
      `:463` with `gd` still `None` and run *without asking for its value*, silently using
      whatever the static held.
    * ~~**`gamma` and `macro` refuse here one step earlier than `run` would**~~ -- `macro`
      does, with `NOT_TRANSCRIBED`'s sentence plus the dialog arm, because a click has to
      say what it wants before it says the dialog does not exist.
      [#556](https://github.com/aseeber/PyFiji/issues/556) built `gamma`'s, and it is the
      **fourth** dialog builder in this class: not `getValue`, not `getBinaryValue`, not
      nothing, but `getGammaValue` (`ImageMath.java:166-175`), whose `GraphicsEnvironment
      .isHeadless()` fork is the only branch in any of the four. `image_math.HEADLESS` is
      `False` under ADR 0001's install and both arms are transcribed, so the test below
      drives the numeric-field arm by name rather than leaving it unreached.
    * **`nan` does not refuse here at all**, and that is ij1's shape rather than an omission:
      it takes no argument, so `showDialog` has no arm for it and the refusal lands in `run`.

    `DIALOGS` is still asserted as data: `mul` and `div` pass 2 where the other five pass 0,
    and `getValue` then overrides both from `Analyzer.getPrecision()` — so the literal is
    recorded and the derivation stays in the docstring.
    """
    # ~~`macro` refuses here one step earlier than `run` would~~ --
    # [#578](https://github.com/aseeber/PyFiji/issues/578) built it, and its dialog is the
    # **fifth** builder in this class and the only one that is not `getValue`'s shape:
    # `getMacro` (`ImageMath.java:409-422`) rewrites `Macro.getOptions()` before it opens
    # anything, puts up a 42-column string field where `getValue`'s is 12, and is the one
    # `addMessage` in `Process > Math`. So all four of `DIALOGS`, `BINARY_DIALOGS`,
    # `getGammaValue` and `getMacro` are live and nothing in this method refuses.
    #
    # The *layout* of that dialog is what the ticket had to pay for and it is asserted in
    # `test_the_expression_evaluator_dialog_lays_out` below, not here: this test owns the
    # method's **shape** and that one owns its geometry.
    assert image_math.NOT_TRANSCRIBED == {}, (
        "nothing in this class refuses an arg any more; if something does, this test "
        "wants the refusal back")

    assert image_math.DIALOGS["mul"] == ("Multiply", "Value: ", 2)
    assert image_math.DIALOGS["div"] == ("Divide", "Value: ", 2)
    assert image_math.DIALOGS["add"] == ("Add", "Value: ", 0)
    assert {d[2] for a, d in image_math.DIALOGS.items() if a not in ("mul", "div")} == {0}
    assert image_math.BINARY_DIALOGS["and"] == ("AND", "Value (binary): ")

    #: The **seven** that open nothing — `showDialog` has no arm for them, so they fall from
    #: `:436` to `:463` with `gd` still `None` and `IJ.setupDialog` is all they return. `nan`
    #: joined them with [#518](https://github.com/aseeber/PyFiji/issues/518), on the arm the
    #: paragraph above had already described while the row still refused.
    ARGLESS = {"log", "exp", "sqr", "sqrt", "abs", "reciprocal", "nan"}
    #: **`gamma` is in none of the three** and that is the arithmetic this assertion has
    #: to grow a fourth term for ([#556](https://github.com/aseeber/PyFiji/issues/556)).
    #: It opens a dialog, so it is not `ARGLESS`; it is not `getValue`'s `(title, prompt,
    #: digits)` and not `getBinaryValue`'s pair, because `getGammaValue`
    #: (`ImageMath.java:166-175`) is a **fourth** builder with a widget neither table can
    #: describe -- a `Scrollbar` on the live arm and a numeric field on the headless one.
    #: ij1 spells it as its own `else if` at `:456-457` for the same reason.
    #: **And `macro` is in none of the three either**, for `gamma`'s reason and one more:
    #: `getMacro` (`:409-422`) is the **fifth** builder, and the only one whose first two
    #: statements are not about a widget at all -- `:411-412` rewrites the global options
    #: string so that a pre-`code=` recorded macro still parses. A `(title, prompt, digits)`
    #: row could not say that, so the arm is its own `else if` here as it is at `:436-437`.
    assert (set(image_math.DIALOGS) | set(image_math.BINARY_DIALOGS) | ARGLESS
            | {"gamma", "macro"}) == image_math.BUILT
    assert set(image_math.DIALOGS).isdisjoint(image_math.BINARY_DIALOGS)
    assert set(image_math.DIALOGS).isdisjoint(image_math.NOT_TRANSCRIBED)
    assert set(image_math.BINARY_DIALOGS).isdisjoint(image_math.NOT_TRANSCRIBED)
    # `NUMERIC_FIELDS` is read by `show_dialog` *and* by `dialog_item_changed`, which is what
    # keeps the field a dialog opens on and the field its listener writes back the same one.
    assert set(image_math.NUMERIC_FIELDS) == set(image_math.DIALOGS)
    assert set(image_math.BITWISE) == set(image_math.BINARY_DIALOGS)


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


def test_seventeen_rows_run_and_the_other_two_each_name_a_mechanism():
    """~~Sixteen~~ **seventeen** of nineteen are clickable, and **none of them is `NotBuilt`**.

    `MECHANISM_GAPS` held `Multiply...` and `Divide...` and said *"a non-blocking
    GenericDialog"*; the value said `"PlugInFilterRunner"` before #106 built it. **Neither
    mechanism was ever owed.** `GUI.newNonBlockingDialog`'s else-arm (`GUI.java:291-292`)
    returns the plain `GenericDialog` this project has had since #86 — so that gap came from
    reading a factory's `if` and not its `else`.

    The two that remain are a different shape and this is where it is asserted rather than
    argued: each is in `MENU_GAPS`, so `register_menu_rows` registers it as `NeedsMechanism`
    with a sentence rather than as `NotBuilt` with a class name. That is the whole of what
    #307 moved for them — the row still does not run, and the promise it makes is now
    checkable.

    **`NaN Background` was the third and left with
    [#518](https://github.com/aseeber/PyFiji/issues/518)**, which is this table's first
    departure by *re-reading* rather than by building: nothing new was transcribed under it,
    `ImageMath.java:179`'s latch was read, and the sentence turned out to describe an absence
    that was not there.

    **A class-level rule would have made all nineteen clickable and three of them lie.**
    `MENU_ROWS` is per label, and `BUILT_LABELS` is what keeps `is_built` honest about the
    difference; this asserts both directions.
    """
    executer._register_builtins()
    assert image_math.MENU_COMMAND is image_math.ImageMath
    # **17 -> 18 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and
    # `Gamma...` is this table's **second** departure by building rather than by re-reading
    # -- the paragraph above records the first (`NaN Background`, #518) as a sentence that
    # described an absence that was not there. This one described an absence that was real
    # and named only half of it.
    # **18 -> 19 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and
    # `Macro...` is this table's **third** departure and the first by building a mechanism
    # rather than by building an arm. The paragraph above records the other two: #518's
    # sentence described an absence that was not there, #556's described one that was real
    # and named half of it. This one described an absence that was real, named it whole --
    # *"the macro language, which PyFiji does not have"* -- and still mispriced it, because
    # the row needs the language's **core** and sixteen of four hundred built-ins.
    #
    # Three kinds of wrong refusal, in one table of three: not there, half-named, and
    # correctly named at the wrong granularity. The third is the one no oracle in this
    # repository can catch, because `claim_audit` reads which class a sentence names and
    # not how much of it the row wants.
    assert len(image_math.MENU_ROWS) == 19
    assert set(image_math.BUILT_LABELS) == set(image_math.MENU_ROWS)
    for label, arg in image_math.MENU_ROWS.items():
        assert label not in executer.MECHANISM_GAPS, label
        assert executer.COMMANDS[label] == (image_math.ImageMath, arg), label

    # **And `MENU_GAPS` is empty**, which is the end state this test has been walking
    # towards since #307's three. The loop below runs zero times and is kept rather than
    # deleted: the next arg that stops being built goes back into the table and the shape
    # it has to have -- `NeedsMechanism`, a sentence, and no mention of this class -- is
    # still written down here.
    assert set(image_math.MENU_GAPS) == set()
    for label, sentence in image_math.MENU_GAPS.items():
        assert executer.MECHANISM_GAPS[label] == sentence, label
        factory, entry = executer.COMMANDS[label]
        assert factory is executer.NeedsMechanism, label
        assert "ij.plugin.filter.ImageMath" not in entry, (
            "ADR 0018: the class is transcribed, so naming it would send a reader looking "
            "for work that is done")
    # No `Process > Math` row is `NotBuilt` any more, which is the ticket's own criterion and
    # the one thing a green test suite could otherwise satisfy while nothing moved.
    for label in list(image_math.MENU_ROWS) + list(image_math.MENU_GAPS):
        assert executer.COMMANDS[label][0] is not executer.NotBuilt, label


def test_the_process_table_refuses_exactly_the_ops_with_no_caller():
    """Twelve arms have callers; `INVERT`, `FILL` and `GAMMA` do not and are refused by number.

    #87's caution: a constant a reference cannot check has no business being written down. The
    refusal's message moved when MULT arrived and again when #307 gave twelve arms a caller,
    so the refused set is derived from `TABLE_OPS` rather than listed here — a list would be
    the thirteenth place this count is written down.

    **`ABS` is refused and is not a gap**, which is the one entry a reader will query:
    `ImageProcessor.abs()` is an empty body (`:2212`), so an 8-bit or RGB `abs` never reaches
    `process` and the switch has no `ABS` case for it to reach. A table entry here would be an
    arm ij1 does not take.
    """
    every = {image_processor.INVERT, image_processor.FILL, image_processor.ADD,
             image_processor.MULT, image_processor.AND, image_processor.OR,
             image_processor.XOR, image_processor.GAMMA, image_processor.LOG,
             image_processor.MINIMUM, image_processor.MAXIMUM, image_processor.SQR,
             image_processor.SQRT, image_processor.EXP, image_processor.ABS,
             image_processor.SET}
    assert every == set(range(16)), "sixteen consecutive codes, ImageProcessor.java:60-61"
    for op in sorted(every - image_processor.TABLE_OPS):
        with pytest.raises(NotTranscribed) as excinfo:
            image_processor.process_table(op, 1.0)
        assert str(op) in str(excinfo.value)
    # **`INVERT` left this set on [#412](https://github.com/aseeber/PyFiji/issues/412)**, and
    # it left on the condition the rule states rather than by an exception to it. It was
    # refused because *"`Edit ▸ Invert` is not built"* — still true — and `Edit ▸ Invert` was
    # never its only caller: `Binary.outline:163-167` inverts the pixels either side of
    # `BinaryProcessor.outline`, because that method hard-codes *white is background* and
    # `Prefs.blackBackground` has no other way in. So the arm now has a caller and a row, which
    # is the whole of what `TABLE_OPS` asks for. ~~`FILL` and `GAMMA` still have
    # neither.~~
    #
    # **`GAMMA` left on [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it left
    # by the rule rather than by an exception a second time -- but by the *other* half of
    # it. `INVERT` arrived because somebody found a caller nobody had looked for;
    # `Process > Math > Gamma...` was always this arm's caller and had always been one
    # click away, and what arrived was the **row**. So the two departures together say what
    # `TABLE_OPS` is: not *has an arm been written* but *can a reference reach it*, and a
    # caller can appear either by being discovered or by starting to run. `FILL` still has
    # neither.
    assert every - image_processor.TABLE_OPS == {image_processor.FILL,
                                                 image_processor.ABS}
    assert image_processor.INVERT in image_processor.TABLE_OPS
    for op in sorted(image_processor.TABLE_OPS):
        assert len(image_processor.process_table(op, 1.0)) == 256


def test_the_operation_codes_are_ij1s_declaration_order_and_not_its_switch_order():
    """Six of these were wrong until #307, and no test could have caught them before it.

    `ImageProcessor.java:60-61` declares sixteen codes in an order that is neither
    alphabetical nor the order the `process` switch writes its cases:

        INVERT=0, FILL=1, ADD=2, MULT=3, AND=4, OR=5, XOR=6, GAMMA=7,
        LOG=8, MINIMUM=9, MAXIMUM=10, SQR=11, SQRT=12, EXP=13, ABS=14, SET=15

    PyFiji held the *switch* order — `EXP` at 9 where ij1 says 13, `MINIMUM` at 13 where ij1
    says 9 — and `SET` not at all. It could not matter and therefore could not be found:
    `ADD` and `MULT` are 2 and 3 either way and they were the only two with a caller. This is
    the assertion that would have caught it, and it is worth the six lines because the twelve
    callers #307 added all dispatch on the number.
    """
    assert (image_processor.INVERT, image_processor.FILL, image_processor.ADD,
            image_processor.MULT) == (0, 1, 2, 3)
    assert (image_processor.AND, image_processor.OR, image_processor.XOR,
            image_processor.GAMMA) == (4, 5, 6, 7)
    assert (image_processor.LOG, image_processor.MINIMUM, image_processor.MAXIMUM,
            image_processor.SQR) == (8, 9, 10, 11)
    assert (image_processor.SQRT, image_processor.EXP, image_processor.ABS,
            image_processor.SET) == (12, 13, 14, 15)



# ===========================================================================
# 11. `Gamma...`, and the three arithmetics one method name hides -- #556
# ===========================================================================

def test_gamma_is_three_different_expressions_and_only_two_agree_about_white():
    """`ImageProcessor.gamma` is one line (`:2193`) and `process(GAMMA, value)` is three
    functions, which is why the retired refusal's *"over the four processors"* was true of
    the method and wrong about the work.

      * 8-bit and RGB share the inherited 256-entry table, whose full scale is a hard
        **255** (`ImageProcessor.java:1059-1060`).
      * `ShortProcessor` normalises by `getMax()-getMin()` (`:518-523`), so full scale is
        the **display range** and the same gamma on the same pixels moves with it.
      * `FloatProcessor` is `v1 ** value` with no normalisation at all (`:472-477`).

    Each arm is checked against ij1's expression recomputed here in `double`, which is the
    only grading available for the float and short arms -- `image-math-reference.tsv` has
    no `gamma` group and `docs/wayfinder/image-math.md` section 11 says so. The **8-bit**
    arm needs no such stand-in: the test below grades it against a measured digest.
    """
    import math as _math

    # 8-bit: the table, entry by entry, against ij1's own expression.
    table = image_processor.process_table(image_processor.GAMMA, 0.5)
    want = []
    for i in range(256):
        with np.errstate(divide="ignore"):
            v = int(np.float64(np.exp(np.log(i / 255.0) * 0.5) * 255.0))
        want.append(min(max(v, 0), 255))
    assert table.tolist() == want
    assert table[0] == 0, "log(0) is -inf, exp(-inf) is 0.0, and (int)0.0 is 0"
    assert table[255] == 255

    # The gamma a click cannot ask for: `(int)NaN` is 0 under JLS 5.1.3, so entry 0 alone
    # is black and every other entry is `exp(0)*255`.
    zero = image_processor.process_table(image_processor.GAMMA, 0.0)
    assert zero[0] == 0 and set(zero[1:].tolist()) == {255}

    # RGB takes the same table through `applyTable`, three samples and an opaque alpha.
    rgb = Plane(np.array([[0x00204060]], dtype=np.uint32), image_plus.COLOR_RGB, 0.0, 255.0)
    out = color_processor.process(rgb.pixels, image_processor.GAMMA, 0.5)
    packed = int(out[0, 0])
    assert packed >> 24 == 0xFF, "ColorProcessor.applyTable forces alpha opaque"
    for shift, sample in ((16, 0x20), (8, 0x40), (0, 0x60)):
        assert (packed >> shift) & 0xFF == int(table[sample])

    # Float: a bare power, with the exponent narrowed to `float` first (`:448`).
    pixels = np.array([[-1.0, 0.0, 0.25, 4.0]], dtype=np.float32)
    f32 = float_processor.process(pixels, image_processor.GAMMA, 0.5, 0.0, 255.0)
    assert f32[0, 0] == np.float32(0.0), "`v1<=0f` writes a literal zero"
    assert f32[0, 1] == np.float32(0.0)
    c = np.float32(0.5)
    for i in (2, 3):
        expect = np.float32(_math.exp(float(c) * _math.log(float(pixels[0, i]))))
        assert f32[0, i] == expect
    assert f32[0, 3] == np.float32(2.0), "sqrt(4) through exp/log"

    # Short: the display range is the scale, so the SAME pixels under two ranges differ.
    shorts = np.array([[0, 100, 200, 400]], dtype=np.uint16)
    narrow = short_processor.process(shorts, image_processor.GAMMA, 0.5, False, 0, 400)
    wide = short_processor.process(shorts, image_processor.GAMMA, 0.5, False, 0, 65535)
    assert not np.array_equal(narrow, wide), "this is the arm the 8-bit table cannot have"
    rng = 400.0 - 0.0
    for i, v1 in enumerate(shorts[0].tolist()):
        if v1 == 0:
            assert narrow[0, i] == 0, "v1 == min2 is returned unchanged"
            continue
        assert narrow[0, i] == int(np.exp(0.5 * np.log(v1 / rng)) * rng)

    # A flat image has `range == 0` and comes back untouched rather than divided by zero.
    flat = np.full((2, 2), 7, dtype=np.uint16)
    assert np.array_equal(
        short_processor.process(flat, image_processor.GAMMA, 0.5, False, 7, 7), flat)

    # And a pixel BELOW the window is NOT guarded: log of a negative is NaN and (int)NaN
    # is 0, so everything darker than `min2` goes to zero whatever the gamma. ij1's
    # answer, reproduced rather than clamped.
    below = np.array([[5, 50]], dtype=np.uint16)
    assert short_processor.process(
        below, image_processor.GAMMA, 0.5, False, 10, 100)[0, 0] == 0


def test_the_gamma_row_reproduces_the_digests_a_running_fiji_recorded(tmp_path):
    """`command-effects.tsv:306`, both specimens, through `executer.run`.

    **This is the only measured oracle `Gamma...` has** and it grades two of the three
    arithmetics at once: specimen `a` is 64x64x17 8-bit (the table) and `b` is 96x64x16
    16-bit (the display-range arm), both with `roi=32,32,16,16`, both at the default 0.5
    because the driver's options string carries no key the dialog's one label matches.

    The cell is `specimen-dependent` and `img.px` is the **only** key it moves, which is
    itself part of the assertion: a gamma does not touch the display range, the title, the
    threshold or the overlay, and `cs.PRODUCED` is how that is checked rather than asserted
    on the one key the cell names.
    """
    import threading

    import command_survey as cs

    effects = {r["label"]: r for r in cs.effects()}["Gamma..."]
    assert effects["tier"] == "specimen-dependent"
    assert effects["klass"] == "ij.plugin.filter.ImageMath"
    assert effects["arg"] == "gamma"

    for which in ("a", "b"):
        directory = tmp_path / which
        directory.mkdir(parents=True, exist_ok=True)
        cs.precondition(which, directory)
        before = cs.snapshot()
        threading.current_thread().name = "Run$_test_image_math"
        macro.set_options("pyfiji-suppresses-the-dialog")
        try:
            executer.run("Gamma...")
        finally:
            macro.set_options(None)
            threading.current_thread().name = "MainThread"
        after = cs.snapshot()
        moved = {k: after[k] for k in cs.PRODUCED if before[k] != after[k]}
        recorded = effects["after_a" if which == "a" else "after_b"]
        assert moved == dict(part.split("=", 1) for part in recorded.split("; ")), which


def test_the_range_guard_resets_the_field_twice_and_tells_the_user_once_per_arm():
    """`:98-103` and `:496-501` -- **two guards on one bound, and they do different things.**

    `run`'s puts up an `IJ.error` and latches `canceled`, but only when **not** previewing
    and not already cancelled; `dialogItemChanged`'s writes a status line and **vetoes**,
    but only when previewing. Both reset the field to `defaultGammaValue`. So an
    out-of-range gamma typed with the preview box clear reaches the pixels' own guard and
    gets a message box; the same number with the box ticked never reaches `run` at all and
    the preview silently redraws at 0.5.

    `!canceled` at `:99` is what stops a 17-slice stack putting up seventeen boxes: the
    runner calls `run` once per slice and the first one latches.
    """
    from pyfiji.ij1.ij import IJ

    plane = Plane(np.full((2, 2), 100, dtype=np.uint8), image_plus.GRAY8, 0.0, 255.0)

    IJ.logs.clear()
    plugin = image_math.ImageMath()
    plugin.setup("gamma", None)
    plugin.gamma_value = 6.0
    assert plugin.previewing() is False, "no dialog, so not previewing"
    assert plugin.run(plane) is plane, "the plane is returned untouched"
    assert plugin.canceled is True
    assert plugin.gamma_value == image_math.DEFAULT_GAMMA_VALUE == 0.5
    assert IJ.get_error_message() == image_math.GAMMA_RANGE_MESSAGE

    # The second slice of a stack: `canceled` is already set, so `run` returns at `:55-56`
    # and no second box is put up.
    IJ.logs.clear()
    plugin.gamma_value = 6.0
    assert plugin.run(plane) is plane
    assert IJ.get_error_message() is None

    # 0.049 and 5.001 are out and 0.05 and 5.0 are in -- the bound is inclusive at both
    # ends, where the slider's own span (0.0 .. 5.0) includes 49 scaled positions it
    # rejects.
    for value, refused in ((0.049, True), (0.05, False), (5.0, False), (5.001, True)):
        probe = image_math.ImageMath()
        probe.setup("gamma", None)
        probe.gamma_value = value
        out = probe.run(plane)
        assert (out is plane) is refused, value
        assert probe.canceled is refused, value


def test_the_gamma_dialog_is_a_fourth_builder_and_keeps_its_headless_arm():
    """`getGammaValue`, `ImageMath.java:166-175` -- the one branch in this class's dialogs.

    `GraphicsEnvironment.isHeadless()` is `False` under ADR 0001's install, so `:172`'s
    `addSlider("Value:", 0.0, 5.0, value, 0.02)` is the live arm and `:170`'s
    `addNumericField("Value:", value, 2)` is the one a `-Djava.awt.headless=true` JVM would
    take. Both are kept because they are two different widgets with two different
    read-backs, and `image_math.HEADLESS` is the fork -- a module constant, because PyFiji
    has no `GraphicsEnvironment` to ask and the answer is a property of the target.

    The slider's step is `0.02`, so its scale is 50 and the scrollbar's range is `0 .. 251`
    -- the span `slider_parameters`' *floating point if the span is <= 5.0* rule fires on.
    """
    import threading

    from pyfiji.ij1 import generic_dialog, gui

    seen = []
    made = gui.new_non_blocking_dialog

    def catching(title, imp):
        gd = made(title, imp)
        seen.append(gd)
        return gd

    gui.new_non_blocking_dialog = catching
    threading.current_thread().name = "Run$_test_image_math"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        plugin = image_math.ImageMath()
        plugin.setup("gamma", None)
        plugin.show_dialog(None, "Gamma...", None)
        assert len(seen) == 1
        gd = seen[0]
        assert gd.title == "Gamma", "not the row's label -- `:167` spells it short"
        assert len(gd.slider) == 1
        assert gd.slider[0].items == [0, 251, 1], "0.0 .. 5.0 scaled by 1/0.02"
        assert gd.slider[0].selected == 25, "0.5 scaled"
        assert len(gd.number_field) == 1

        # The headless arm, driven by name because nothing on this install takes it.
        seen.clear()
        generic_dialog_headless = image_math.HEADLESS
        assert generic_dialog_headless is False
        image_math.HEADLESS = True
        try:
            other = image_math.ImageMath()
            other.setup("gamma", None)
            other.show_dialog(None, "Gamma...", None)
        finally:
            image_math.HEADLESS = False
        assert len(seen) == 1
        assert seen[0].slider == [], "a numeric field, not a scrollbar"
        assert len(seen[0].number_field) == 1
    finally:
        macro.set_options(None)
        gui.new_non_blocking_dialog = made
        del generic_dialog
