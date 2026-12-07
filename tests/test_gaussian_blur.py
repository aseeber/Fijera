"""PyFiji's Gaussian blur against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/gaussian-blur-reference.tsv` — 546 rows measured by
`tools/gaussian_blur_reference.js`, which drives `ij.plugin.filter.GaussianBlur` under
the bundled JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/gaussian-blur.md` (#87).

Three tiers, failing differently on purpose, the arrangement `test_find_maxima.py` and
`test_file_saver.py` share:

- **Against the committed reference** — one test per group over every answerable cell,
  plus a test of the reference's own *shape*, because a reference that has quietly lost a
  column still reports that every cell agrees. Runs anywhere: it needs neither Fiji nor
  anything under `build/`, because both sides build the specimens from a recipe and each
  row carries the digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it: the accuracy expression's `COLOR_256` arm, float32 accumulation, the
  display-range asymmetry between 16- and 32-bit, `snapshot()`'s side effect, and the
  downscale boundary's `>`.
- **The named absences** — that `showDialog` refuses by name, that the row still refuses
  at the runner, and that the NaN-payload exemption is exactly as wide as it claims.
"""
from __future__ import annotations

import math
import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import gaussian_blur_survey as gbs                                  # noqa: E402

from pyfiji.ij1 import executer, gaussian_blur as gb                # noqa: E402
from pyfiji.ij1 import image_plus, image_processor, plugin_filter   # noqa: E402
from pyfiji.ij1.image_processor import Plane                        # noqa: E402

REF = gbs.read_reference()
GROUPS = sorted({r["group"] for r in REF})

#: The blur is float32 arithmetic over a whole plane, so a NaN warning is expected on the
#: `nan32` rows and says nothing. Suppressed at the module level rather than per test, so
#: a *new* warning is still visible in the run.
pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered")


def _plane(name):
    bits = gbs.SPECIMENS[name][0]
    return Plane(gbs.build(name), {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                                   32: image_plus.GRAY32,
                                   24: image_plus.COLOR_RGB}[bits])


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    A writer- or filter-reference cannot start from a file PyFiji reads: the display range
    is one of the things under test, and a TIFF arrives carrying one. So both sides build
    from the same fill recipe and this column is what says they agree — the same
    arrangement #89 used, and the check that turns a recipe edit into a red digest instead
    of a silent re-baselining of 546 rows.

    **Both recipes**, images and lines: the `lines` group's four inputs are joined the same
    way, and leaving them out is how twelve rows would drift unnoticed.
    """
    for name in gbs.SPECIMENS:
        rows = [r for r in REF if r["specimen"] == name]
        assert rows, f"no reference row for {name}"
        assert {r["in_md5"] for r in rows} == {gbs.digest(gbs.build(name))}, name
    for name in gbs.LINES:
        rows = [r for r in REF if r["specimen"] == name]
        assert rows, f"no reference row for line {name}"
        assert {r["in_md5"] for r in rows} == {gbs.digest(gbs.build_line(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which part of the class moved.

    `pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a
    row is driven* is how a suite and its survey come to disagree about what passed.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = gbs.pyfiji_row(row)
        columns = gbs.RESULT_COLUMNS
        if row["payloads"].isdigit() and int(row["payloads"]) > 1:
            columns = tuple(c for c in columns if c not in gbs.PAYLOAD_COLUMNS)
        for column in columns:
            assert str(got.get(column)) == str(row[column]), (
                f'{group} {row["specimen"]} {row["door"]} sigma={row["sigma"]}/'
                f'{row["sigmay"]} acc={row["accuracy"]} roi={row["roi"]} '
                f'range={row["range"]}: {column}')


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the shape is pinned: how many rows, which groups, and that the four sweeps a
    disagreement would have to hide inside are all present. The sigma list is the load
    bearing one — **8.5 and 8.6 both**, because that pair is the only thing that pins
    `sigma > 2*MIN_DOWNSCALED_SIGMA + 0.5` as a `>` rather than a `>=`.
    """
    assert len(REF) == 546
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"aniso": 14, "deprec": 6, "dkernel": 8, "door": 60,
                      "kernel": 176, "lines": 12, "range": 10, "roi": 60,
                      "sweep": 176, "threads": 16, "ukernel": 8}

    # **The roi group is 60 and not 36 because the mutation pass asked for 24 more.**
    # Sigma 10 puts a roi on the downscaling path; four anisotropic rows are the only place
    # `extraLines = ceil(5*sigmaY)` differs from `ceil(5*sigmaX)`; and two *narrow*
    # downscaled rows are the only place `kRadius * reduceBy` changes `readTo`, because a
    # roi that runs to the right-hand edge clamps there whatever the radius. All three
    # lines were unobservable in the 522 rows before them. Asserted here so a re-run that
    # dropped them fails at the shape rather than at a survivor count nobody re-checks.
    roi = [r for r in REF if r["group"] == "roi"]
    assert {float(r["sigma"]) for r in roi} == {1, 4, 6, 8.6, 10}
    assert any(r["sigma"] != r["sigmay"] for r in roi), "an anisotropic roi row"
    assert any(float(r["sigma"]) > 8.5 for r in roi), "a downscaled roi row"
    narrow = [r for r in roi if r["sigma"] == "8.6"]
    assert len(narrow) == 2 and all(int(r["roi"].split(",")[2]) == 4 for r in narrow), (
        "and a narrow one, or kRadius*reduceBy is unobservable again")

    sweep = [r for r in REF if r["group"] == "sweep"]
    sigmas = sorted({float(r["sigma"]) for r in sweep})
    assert sigmas == [0, 0.1, 0.5, 1, 2, 4, 8.5, 8.6, 10, 25, 100], (
        "8.5 and 8.6 straddle the downscale boundary; without both, the comparison "
        "cannot tell `>` from `>=`")
    assert {r["specimen"] for r in sweep} == set(gbs.SPECIMENS)
    assert {float(r["accuracy"]) for r in sweep} == {0.002, 0.0002}, (
        "the two values the accuracy expression itself computes")

    kernel = [r for r in REF if r["group"] == "kernel"]
    assert {int(r["maxradius"]) for r in kernel} == {5, 50, 64, 1000}, (
        "5 is below the 50 floor, 1000 is above every kRadius here, and 50/64 clamp")
    assert {int(r["unit"]) for r in REF if r["group"] == "dkernel"} == set(range(1, 9))


def test_the_comparison_reads_every_result_column_the_reference_records():
    """The two column lists, checked against the reference's own header.

    `RESULT_COLUMNS` plus the input and parameter columns has to be the whole header, or
    a column the generator writes is one nothing reads — which is the failure mode this
    file's docstring is about, one level up.
    """
    header = set(REF[0])
    described = set(gbs.RESULT_COLUMNS) | set(gbs.INPUT_COLUMNS) | {
        "group", "range", "dmin_before", "dmax_before", "door", "sigma", "sigmay",
        "accuracy", "maxradius", "unit", "roi", "threads", "note"}
    assert header == described, header.symmetric_difference(described)
    assert set(gbs.PAYLOAD_COLUMNS) <= set(gbs.RESULT_COLUMNS)


def test_the_environment_table_records_the_run_as_preference_free():
    """#89's rule, applied: read the ambient value at the top and say what you set.

    `GaussianBlur` reads one preference — `Prefs.getThreads()` — so a run that had loaded
    the team's `IJ_Prefs.txt` would have measured their thread count silently. The table
    records that `ijPrefs` was **empty before and after**, which is the measurement that
    licenses every other row; `measuring.md` §3's correction is why it is a row rather
    than a promise in a comment.
    """
    env = dict(line.split("\t", 1) for line in
               gbs.ENV.read_text(encoding="utf-8").splitlines()[1:])
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["threads.fieldInit"] == "0", (
        "Prefs.threads is 0 until getThreads() caches into it — read first, per #89")
    assert env["threads.getThreads"] == env["threads.availableProcessors"]
    assert env["rows"] == "546" and env["rows.threw"] == "6"
    assert env["jar"] == "ij-1.54p.jar"


def test_the_thread_count_does_not_reach_a_pixel_and_that_is_measured():
    """The control for a single-threaded transcription.

    `blur1Direction` hands whole lines to `Prefs.getThreads()` workers. The claim that a
    line's answer does not depend on who computed it is *measured* — the same blur at 1,
    2, 3 and 8 threads — rather than argued from the source, because
    `measuring.md` asks for a change to be sampled with a control and this is the control.
    """
    rows = [r for r in REF if r["group"] == "threads"]
    assert {int(r["threads"]) for r in rows} == {1, 2, 3, 8}
    by_case = {}
    for r in rows:
        by_case.setdefault((r["specimen"], r["sigma"]), set()).add(r["out_md5"])
    assert by_case, "no threads rows"
    for case, digests in by_case.items():
        assert len(digests) == 1, f"{case} depends on the thread count: {digests}"


def test_the_five_doors_reach_one_answer_which_is_78s_pair_check():
    """#78's claim, as an assertion: the plugin's call and the menu row's are one filter.

    `ImageProcessor.blurGaussian(sigma)` is what smFRETanalyzer calls seven times;
    `run(ip)` is what a click reaches; `blurGaussian(ip, sigma, sigma, accuracy)` at the
    accuracy the expression computes is what both reduce to. The reference drives all
    three on the same pixels, and this is the row-by-row equality — the thing that says
    the port needs no `scipy.ndimage.gaussian_filter` decision, only a build.

    The deprecated `blur(ip, radius)` is deliberately **not** in the set: `0.4*radius` and
    a hard-coded `0.01` make it a different filter, and its own group says so.
    """
    doors = ("ip.blurGaussian", "gb.blurGaussian2", "gb.blurGaussian4", "run")
    rows = [r for r in REF if r["group"] == "door" and r["door"] in doors]
    by_case = {}
    for r in rows:
        by_case.setdefault((r["specimen"], r["sigma"]), {})[r["door"]] = r["out_md5"]
    assert len(by_case) == 12, "four specimens x three sigmas"
    for case, answers in by_case.items():
        assert set(answers) == set(doors), f"{case} is missing a door: {sorted(answers)}"
        assert len(set(answers.values())) == 1, f"{case}: {answers}"


def test_the_call_shape_smfretanalyzer_uses_seven_times_blurs_a_plane():
    """The seven call sites, driven the way the plugin drives them.

    `ip.blurGaussian(sigma)` and nothing else — no dialog, no roi, no accuracy argument.
    The sigmas are the ones #78 recorded from the plugin's own source, and the point of the
    loop is the *shape*: a plugin holds an `ImageProcessor`, calls one method with one
    number, and reads the pixels back.
    """
    for sigma in (0.8, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0):
        plane = _plane("plain8")
        before = plane.pixels.copy()
        out = image_processor.blur_gaussian(plane, sigma)
        assert out.pixels.shape == before.shape
        assert out.pixels.dtype == np.uint8
        assert not np.array_equal(out.pixels, before), sigma
        # `resetRoi()` first, so a plugin's blur covers the whole plane whatever the
        # user's selection was — there is no roi parameter on this door at all.
        assert "roi" not in image_processor.blur_gaussian.__code__.co_varnames


# ---------------------------------------------------------------------------
# 2. against nothing at all — the rules a reference does not teach
# ---------------------------------------------------------------------------
def test_the_accuracy_expression_puts_a_colour_lut_with_the_greys():
    """`(ip instanceof ByteProcessor||ip instanceof ColorProcessor)?0.002:0.0002`.

    The test is on the **class**, so an 8-bit image with a colour palette is still a
    `ByteProcessor` and still takes the coarse 0.002 — which is the arm a reader who
    thinks in PyFiji's `image_type` constants gets wrong, because `COLOR_256` looks like it
    belongs with RGB and belongs with grey.

    Written twice in ij1 (`:132-133` and `:163`) and once here, which is #78's pair check
    made structural: the two spellings cannot drift because there is only one.
    """
    assert gb.accuracy_for(image_plus.GRAY8) == 0.002
    assert gb.accuracy_for(image_plus.COLOR_256) == 0.002, "still a ByteProcessor"
    assert gb.accuracy_for(image_plus.COLOR_RGB) == 0.002
    assert gb.accuracy_for(image_plus.GRAY16) == 0.0002
    assert gb.accuracy_for(image_plus.GRAY32) == 0.0002


def test_the_accumulation_is_float32_and_a_float64_one_loses_a_different_bit():
    """`wide32`'s reason for existing, driven directly.

    The loss is not in the *sum of the samples* — `1e7 + 1` is exact in float32, because
    the ulp at 1e7 is exactly 1.0 — it is in `result += kern[k]*v`, where a **weighted**
    term is a fraction of a count and the accumulator is 1e7. That term falls below half
    an ulp and vanishes; in float64 it survives, and the answer differs.

    A transcription that accumulated in float64 would be *more* accurate and wrong, and
    every `wide32` row of the reference is what catches it. Asserted here without the
    reference too, so the claim stands even if the TSV is deleted.
    """
    big = np.float32(1e7)
    assert (big + np.float32(1.0)) != big, "the ulp at 1e7 is 1.0, so a count survives"
    assert (big + np.float32(0.2)) == big, "but a fifth of one does not"
    assert (np.float64(big) + np.float64(0.2)) != np.float64(big)

    plane = _plane("wide32")
    out = image_processor.blur_gaussian(plane, 2.0)
    assert out.pixels.dtype == np.float32, "the blur must not widen the plane"

    # The same convolution twice over the same line, differing only in the accumulator's
    # width — `convolve_lines` accumulates in whatever dtype it is handed, so a float64
    # input *is* the float64 version of ij1's loop. Rounded back to float32 afterwards, so
    # the comparison is between two answers a float32 image could hold.
    kernel = gb.make_gaussian_kernel(2.0, 0.0002, 16)
    line = gbs.build_line("wideline")
    narrow = np.zeros((1, 16), dtype=np.float32)
    wide = np.zeros((1, 16), dtype=np.float64)
    gb.convolve_lines(line[None, :], narrow, kernel, 0, 16, 0, 16)
    gb.convolve_lines(line[None, :].astype(np.float64), wide,
                      (kernel[0].astype(np.float64), kernel[1].astype(np.float64)),
                      0, 16, 0, 16)
    assert not np.array_equal(narrow[0], wide[0].astype(np.float32)), (
        "a float64 accumulation of this kernel is a different number, and it is the "
        "more accurate one — which is why accuracy is not the target here, ij1 is")


def test_the_downscale_boundary_is_strictly_greater_than_eight_and_a_half():
    """`sigma > 2*MIN_DOWNSCALED_SIGMA + 0.5`, and the pair that pins the operator.

    At 8.5 the direct path runs; at 8.6 the line is downscaled, convolved with a shrunken
    sigma and upscaled again. Those are **different filters** — ij1 corrects for the two
    resamplings by subtracting their variances (1/3 and 1/4) from sigma squared, which is
    a correction and not an identity — so the two answers differ, and a `>=` would move
    the 8.5 row onto the other path.
    """
    assert 8.5 == 2 * gb.MIN_DOWNSCALED_SIGMA + 0.5
    a = image_processor.blur_gaussian(_plane("plain8"), 8.5)
    b = image_processor.blur_gaussian(_plane("plain8"), 8.6)
    assert not np.array_equal(a.pixels, b.pixels), (
        "8.5 and 8.6 must take different paths, or the boundary is untested")


def test_the_display_range_comes_back_pre_blur_for_16_bit_and_post_blur_for_32():
    """Two spellings of the same two lines, and they do not agree.

    `toFloat` hands a **copy** back for 8- and 16-bit, with the source's range already
    fixed on it, and hands back **the processor itself** for float
    (`FloatProcessor.java:1121`). `setPixels` then takes *the FloatProcessor's* range — so
    a 16-bit image reports what its pixels used to span and a 32-bit image reports what
    they span now.

    Asserted on the numbers rather than on which branch ran, because the branch is one
    `return this` and the observable is a user-visible display range.
    """
    p16 = _plane("imp16")
    before16 = p16.range()
    out16 = image_processor.blur_gaussian(p16, 4.0)
    assert out16.range() == before16, "16-bit keeps its pre-blur range"

    p32 = _plane("f32")
    before32 = p32.range()
    out32 = image_processor.blur_gaussian(p32, 4.0)
    assert out32.range() != before32, "32-bit takes the post-blur range"
    lo, hi = out32.range()
    assert before32[0] < lo and hi < before32[1], "and the blur narrowed it"


def test_an_rgb_blur_leaves_the_range_alone_and_keeps_the_alpha_byte():
    """`ColorProcessor.setPixels` is the one override with no `setMinAndMax`.

    So `getMin()`/`getMax()` stay at `int min=0, max=255` whatever the pixels did — and
    the `resetMask` at `:1459-1460` writes one channel at a time, so the top byte survives
    untouched. `rgb`'s specimen carries a pixel with alpha 0 for exactly that.
    """
    plane = _plane("rgb")
    assert (gbs.build("rgb") >> 24 == 0).any(), "the specimen must carry an alpha 0"
    alphas_before = gbs.build("rgb") >> 24
    out = image_processor.blur_gaussian(plane, 3.0)
    assert out.range() == (0.0, 255.0)
    assert np.array_equal(out.pixels >> 24, alphas_before), (
        "the blur must not touch the alpha byte")
    assert image_processor.get_n_channels(plane) == 3


def test_taking_a_snapshot_fixes_a_float_processors_display_range():
    """`snapshot()` is not read-only on two of the four processors.

    `FloatProcessor.snapshot` (`:243-251`) and `ShortProcessor.snapshot` (`:190-198`) both
    call `getMin()`/`getMax()`, which *scan and set `minMaxSet`* when the range is unset.
    So whether a blurred 32-bit image reports its pre-blur or its post-blur range depends
    on **whether anybody took a snapshot first** — which is to say, on whether there was a
    selection, because that is what makes `blurGaussian` snapshot.

    Five rows of the `roi` group are this, and they are what found it: the same image
    blurred with a roi reports -1000..1000000 and without one reports 20975..969814.
    """
    plane = _plane("f32")
    assert plane.dmin is None, "a fresh FloatProcessor has minMaxSet false"
    fixed, snap = image_processor.snapshot(plane)
    assert fixed.dmin == -1000.0 and fixed.dmax == 1000000.0
    assert snap.shape == plane.pixels.shape and snap is not plane.pixels

    # And the two that have nothing to fix, because their min/max are field initialisers.
    for name in ("plain8", "rgb"):
        p = _plane(name)
        after, _ = image_processor.snapshot(p)
        assert after.dmin is None, f"{name} has no lazily scanned range to fix"


def test_set_min_and_max_treats_zero_zero_as_a_rescan_on_two_of_four():
    """Four overrides, and no two agree — `zero32`'s reason for existing.

    Only `ByteProcessor` has the `max<min` guard; only `ShortProcessor` and
    `FloatProcessor` read (0, 0) as *"rescan"* rather than as a range. So an all-zero float
    image blurs to all zeros, `getMin()`/`getMax()` are both 0, and `setMinAndMax(0,0)`
    takes the reset arm — the same two numbers by a different route.
    """
    z = _plane("zero32")
    out = image_processor.set_min_and_max(z, 0.0, 0.0)
    assert out.range() == (0.0, 0.0)

    # **On a plane that is not all zeros**, which is what separates the two arms: the
    # reset *rescans* and lands on the pixels' own extremes, where storing (0, 0) would
    # have kept the zeros. Added because the mutation pass found that `zero32` alone
    # cannot tell them apart — both routes give (0, 0) there.
    f = _plane("f32")
    reset = image_processor.set_min_and_max(f, 0.0, 0.0)
    assert reset.range() == (-1000.0, 1000000.0), "(0, 0) is a rescan, not a range"
    s16 = _plane("imp16")
    assert image_processor.set_min_and_max(s16, 0.0, 0.0).range() == (0.0, 65535.0)

    b = _plane("plain8")
    unchanged = image_processor.set_min_and_max(b, 200.0, 100.0)
    assert unchanged.dmin is None, "ByteProcessor returns early when max < min"
    # And **an equal pair is not rejected** — the guard is `max<min`, not `max<=min`, so
    # a single-valued range is storable. The mutation pass asked for this one too.
    assert image_processor.set_min_and_max(b, 42.0, 42.0).range() == (42.0, 42.0)
    assert image_processor.set_min_and_max(b, 10.4, 200.6).range() == (10.0, 201.0), (
        "(int)Math.round, so half-up and quantised — ByteProcessor.java:436-437")
    assert image_processor.set_min_and_max(s16, 1.5, 2.5).range() == (2.0, 3.0)


def test_the_kernel_is_normalised_by_a_sum_until_the_radius_is_clamped():
    """`makeGaussianKernel`'s two normalisation arms, `:538-544`.

    A kernel whose radius fits inside `maxRadius` is divided by its own sum, so its
    computed part sums to one. A kernel that hit the clamp is divided by
    `sigma*sqrt(2*PI)` instead — the analytic total — so its computed part sums to
    **less** than one on purpose, and `convolveLine`'s running-sum term is what makes up
    the difference at the edges.

    A reimplementation that always summed would be self-consistent and wrong at every
    large sigma, and it would look right on a flat image.
    """
    k, running = gb.make_gaussian_kernel(2.0, 0.0002, 1000)
    total = float(k[0]) + 2 * float(k[1:].sum())
    assert abs(total - 1.0) < 1e-5, "summed arm: the kernel is normalised to one"

    clamped, _ = gb.make_gaussian_kernel(100.0, 0.0002, 50)
    assert len(clamped) == 50, "the radius hit maxRadius"
    total2 = float(clamped[0]) + 2 * float(clamped[1:].sum())
    assert total2 < 0.5, "analytic arm: most of the kernel was never computed"
    assert running[0] > 0, "the running sum carries what the kernel does not"


def test_the_running_sum_is_zero_at_the_kernels_periphery():
    """Why four of the mutation pass's survivors are survivors, measured.

    `convolveLine`'s three regions differ at their boundaries by two characters — `>`
    against `>=` at the far edge, `<` against `<=` at the near one — and every one of
    those differences turns on `kernSum[kRadius-1]`, the running sum over the kernel
    values *beyond the last one*. That is **zero by construction**: `rsum` starts at
    `0.5 + 0.5*kernel[0]/sum` and has every normalised value subtracted from it, which for
    a one-sided kernel summing to `(1 + k0)/2` lands on zero.

    Measured at 1e-17 or better, so the term cannot move a float32 accumulator and the
    boundary mutants are *provably* inert rather than merely unexercised. Recorded as a
    test because "the mutation pass had eleven survivors" means nothing without it.
    """
    for sigma, accuracy in ((0.5, 0.002), (1.0, 0.002), (2.0, 0.0002), (4.0, 0.0002),
                            (10.0, 0.0002)):
        _, running = gb.make_gaussian_kernel(sigma, accuracy, 1000)
        assert abs(float(running[-1])) < 1e-15, (sigma, accuracy, float(running[-1]))
        assert abs(float(running[-2])) > 1e-7, (
            "and the one before it is not zero, or the claim is about the wrong index")


def test_the_maximum_radius_is_raised_to_fifty_before_it_clamps_anything():
    """`if (maxRadius < 50) maxRadius = 50;` at `:520`, before the comparison at `:521`.

    ij1's own comment: *"too small maxRadius would result in inaccurate sum"*. So a
    5-pixel-wide line still gets a 50-radius budget, which is why `tiny8` blurs at all —
    and why the `maxradius=5` rows of the reference are indistinguishable from the
    `maxradius=50` ones.
    """
    for radius in (1, 5, 49, 50):
        k, _ = gb.make_gaussian_kernel(30.0, 0.0002, radius)
        assert len(k) == 50, radius
    assert len(gb.make_gaussian_kernel(30.0, 0.0002, 64)[0]) == 64


def test_the_edge_correction_replaces_the_tail_with_a_quadratic():
    """`:524-536`, and the polynomial leaves a signature a reader can check.

    Where the correction applies, the tail becomes `(kRadius-r1)^2 * sqrtSlope^2` — a
    quadratic whose zero is at `r1 == kRadius`, one index *past* the end of the array. So
    the last two values stand in the ratio `1^2 : 2^2` **exactly**, whatever the sigma,
    and the last value is not zero. That ratio is the whole of what "the near-edge values
    are replaced by a 2nd-order polynomial" means arithmetically.

    The guard is two conditions and this checks both: at `kRadius <= 3` there is no
    correction at all, so the raw exponential over the sum is what convolves and the
    discontinuity at the cutoff — the thing the correction exists to remove — is simply
    there.
    """
    for sigma, accuracy in ((4.0, 0.0002), (8.0, 0.0002), (20.0, 0.0002), (3.0, 0.02)):
        k, _ = gb.make_gaussian_kernel(sigma, accuracy, 1000)
        ratio = float(k[-1]) / float(k[-2])
        assert ratio == pytest.approx(0.25, abs=1e-6), (sigma, accuracy, ratio)
        assert float(k[-1]) > 0.0, "the zero is one index past the end, not at the end"

    short, _ = gb.make_gaussian_kernel(0.1, 0.002, 1000)
    assert len(short) <= 3, "sigma 0.1 gives a radius the correction cannot touch"
    # Uncorrected, so each value is the bare Gaussian over the sum — checked against the
    # exponential rather than against a ratio, since a two-entry kernel has no tail.
    total = float(short[0]) + 2 * float(short[1:].sum())
    assert total == pytest.approx(1.0, abs=1e-6)
    assert float(short[1]) / float(short[0]) == pytest.approx(
        math.exp(-0.5 / 0.01), abs=1e-9), "exp(-0.5*1*1/sigma/sigma), and nothing else"


def test_a_zero_sigma_gives_a_nan_kernel_and_the_guard_is_a_level_up():
    """`-0.5*i*i/sigma/sigma` at `sigma == 0` is `0.0/0.0`.

    Python raises `ZeroDivisionError` where Java returns a NaN, so `_ieee_div` is what
    makes `make_gaussian_kernel(0, ...)` answerable at all — and it has to be answerable,
    because the method is public and 16 rows of the reference call it that way. The guard
    that keeps a zero sigma out of a convolution is `blurFloat`'s `if (sigma > 0)`, one
    level up, and a transcription that special-cased it here would have *moved* the guard.
    """
    k, running = gb.make_gaussian_kernel(0.0, 0.002, 50)
    assert len(k) == 1 and np.isnan(k[0]) and np.isnan(running[0])
    # And the guard, driven: both sigmas zero leaves every pixel alone.
    plane = _plane("plain8")
    before = plane.pixels.copy()
    out = gb.GaussianBlur().blur_gaussian(plane, 0.0, 0.0, 0.002)
    assert np.array_equal(out.pixels, before), "sigma 0 skips both directions"


def test_the_downscale_kernel_leaves_index_zero_at_zero_for_an_even_unit():
    """`makeDownscaleKernel`'s second loop stops at `(unitLength*3+1)/2`.

    So for an even `unitLength` the lowest index is never assigned and keeps Java's
    array-initialisation zero, and for an odd one it is written. A symmetry a reader would
    assume; a measured difference in the reference's eight `dkernel` rows.
    """
    for unit in (2, 4, 6, 8):
        assert gb.make_downscale_kernel(unit)[0] == 0.0, unit
    for unit in (1, 3, 5, 7):
        assert gb.make_downscale_kernel(unit)[0] != 0.0, unit
    # The upscale kernel's index 0 is zero for **every** unit, and explicitly so (`:409`).
    for unit in range(1, 9):
        assert gb.make_upscale_kernel(unit)[0] == 0.0, unit


def test_the_x_pass_is_told_about_the_y_sigma_and_the_y_pass_is_not():
    """`blurFloat`'s asymmetry, `:206-210`.

    The x pass gets `extraLines = ceil(5*sigmaY)` — the reach of the *other* direction's
    kernel, because the y pass will need those rows — and the y pass gets zero. So the two
    calls are not interchangeable even at equal sigmas, and a roi'd blur is asymmetric in
    the axes by construction.

    Driven through the anisotropic pair: `(1, 4)` and `(4, 1)` on the same pixels must
    differ, which they would not if the passes were symmetric in a transposed image — and
    `f32` is `plain8`'s shape transposed for exactly that reason.
    """
    a = gb.GaussianBlur().blur_gaussian(_plane("plain8"), 1.0, 4.0, 0.002)
    b = gb.GaussianBlur().blur_gaussian(_plane("plain8"), 4.0, 1.0, 0.002)
    assert not np.array_equal(a.pixels, b.pixels)
    # A zero in either axis skips that direction entirely, which is a third answer.
    c = gb.GaussianBlur().blur_gaussian(_plane("plain8"), 4.0, 0.0, 0.002)
    assert not np.array_equal(c.pixels, b.pixels)


def test_has_roi_asks_about_the_height_and_never_about_the_width():
    """`ip.getRoi().height != ip.getHeight()` at `:176` — no width term at all.

    So a full-height column selection is **not a roi** as far as the snapshot and
    `resetOutOfRoi` are concerned, while `blur1Direction` still restricts what it *writes*
    to the roi's columns. Both halves matter and they pull in opposite directions: no
    snapshot is taken, and yet only part of the plane changes.

    Third shape of the `roi` group. Asserted here without the reference because the
    consequence — that the menu row's `run(ip)` does *not* throw on a full-height roi even
    with no snapshot — is the kind of thing a refactor quietly breaks.
    """
    h, w = gbs.build("plain8").shape
    narrow = (8, 0, 6, h)
    row = gb.GaussianBlur(sigma=2.0, called_as_plugin=True)
    out = row.run(_plane("plain8"), roi=narrow)          # no snapshot, and no throw
    before = gbs.build("plain8")
    assert np.array_equal(out.pixels[:, :8], before[:, :8]), "left of the roi untouched"
    assert not np.array_equal(out.pixels[:, 8:14], before[:, 8:14])

    # An interior box is a roi, and then the same door throws for want of a snapshot.
    with pytest.raises(gb.NullSnapshot):
        gb.GaussianBlur(sigma=2.0, called_as_plugin=True).run(_plane("plain8"),
                                                              roi=(4, 3, 12, 8))


def test_the_deprecated_door_is_a_different_filter_and_not_a_different_spelling():
    """`blur(ip, radius)` is `blurGaussian(ip, 0.4*radius, 0.4*radius, 0.01)`.

    Two changes at once: the pre-1.38r radius convention (2.5 sigma) and an accuracy
    coarser than either value the modern doors compute. So `blur(ip, 2.5)` is not
    `blurGaussian(ip, 1)` — it is that sigma at a tenfold coarser kernel — and the
    `deprec` group records both differences rather than treating the door as an alias.
    """
    # On `f32`, because the accuracy difference is a fraction of a count and an 8-bit
    # plane rounds it away — `plain8` gives the *same* bytes at 0.01 and 0.002, which is
    # worth knowing and is not what this test is about.
    a = gb.GaussianBlur().blur(_plane("f32"), 2.5)
    b = gb.GaussianBlur().blur_gaussian(_plane("f32"), 1.0)
    assert not np.array_equal(a.pixels, b.pixels), "0.01 is not 0.0002"
    c = gb.GaussianBlur().blur_gaussian(_plane("f32"), 1.0, 1.0, 0.01)
    assert np.array_equal(a.pixels, c.pixels), "and 0.4*2.5 is 1.0"
    # The radius convention on its own: 0.4 is the factor, so 2.5 is not 2.5.
    d = gb.GaussianBlur().blur_gaussian(_plane("f32"), 2.5, 2.5, 0.01)
    assert not np.array_equal(a.pixels, d.pixels)


def test_the_progress_fractions_are_deterministic_even_though_the_sampling_is_not():
    """`(pass + percent)/nPasses`, `:584-588`, and the `pass++` wrap at `:316-317`.

    Which fractions get *reported* depends on a 110 ms clock check every 32 lines, so that
    part is a property of the machine and is named absent. The arithmetic around it is
    not: each direction ends with `showProgress(1.0)` and bumps `pass`, so a two-direction
    blur of a one-channel image reports 1/2 and then 2/2.

    `ImageProcessor.blurGaussian` calls `showProgress(false)` first, which is why none of
    the plugin's seven calls report anything at all — asserted, because a progress bar
    that appeared during a headless plugin run would be a visible bug.
    """
    blur = gb.GaussianBlur()
    blur.blur_gaussian(_plane("plain8"), 2.0)
    assert blur.progress == [0.5, 1.0]

    quiet = gb.GaussianBlur()
    quiet.show_progress(False)
    quiet.blur_gaussian(_plane("plain8"), 2.0)
    assert quiet.progress == [], "showProgress(false) is what the plugin door passes"

    # `setNPasses` multiplies by the channel count, so an RGB slice claims six.
    rgb = gb.GaussianBlur()
    rgb.n_channels = 3
    rgb.set_n_passes(1)
    assert rgb.n_passes == 6 and rgb.pass_ == 0


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_show_dialog_asks_the_factory_and_gets_the_plain_dialog():
    """The three-term guard, and the arm this install takes — #145's criterion 3.

    This test asserted `show_dialog`'s refusal until #145. What replaces it asserts the
    thing the refusal was standing in for: the **pref**, the **arm** and the resulting
    object's **class**. Asserting the pref alone would be the reading that produced the
    wrong gap in the first place, and asserting only the arm would not say that the arm
    hands back a `GenericDialog` rather than a subclass of one.

    The third conjunct is the one no reading of the preference reaches: `imp.getWindow()`.
    An `ImagePlus` nobody showed takes the else-arm however the bit is set, which is why the
    non-blocking arm needs a *displayed* image to reach at all.
    """
    from pyfiji.ij1 import generic_dialog, gui, prefs
    from pyfiji.ij1.shortfall import NotTranscribed

    imp = image_plus.ImagePlus("x", gbs.build("plain8"), image_type=image_plus.GRAY8)
    assert prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT) is False, "term 1: the preference"
    assert prefs.NON_BLOCKING_DIALOGS_BIT.position == 12
    assert prefs.NON_BLOCKING_DIALOGS_BIT in prefs.OPTIONS2_BITS, "bit 12 of options2"
    assert prefs.get(prefs.OPTIONS2) & prefs.NON_BLOCKING_DIALOGS_BIT.mask == 0

    gd = gui.new_non_blocking_dialog("Gaussian Blur...", imp)
    assert type(gd) is generic_dialog.GenericDialog, "term 3: the class, not a subclass"
    assert gd.title == "Gaussian Blur..."

    # Term 2, from the other side: with the bit set and the image displayed, the arm PyFiji
    # does not have is named rather than silently swapped for this one.
    prefs.set(prefs.OPTIONS2, prefs.get(prefs.OPTIONS2)
              | prefs.NON_BLOCKING_DIALOGS_BIT.mask)
    try:
        assert prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT) is True
        # Still the else-arm, because this image has no window — the third conjunct.
        assert type(gui.new_non_blocking_dialog("x", imp)) is generic_dialog.GenericDialog
        assert type(gui.new_non_blocking_dialog("x", None)) is generic_dialog.GenericDialog
        imp.win = object()
        from pyfiji.ij1 import non_blocking_generic_dialog as nbgd
        nb = gui.new_non_blocking_dialog("x", imp)
        assert isinstance(nb, nbgd.NonBlockingGenericDialog)
        assert nb.imp is imp
    finally:
        prefs._session.pop(prefs.OPTIONS2.name, None)
    assert prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT) is False


def test_a_scaled_sigma_refuses_without_an_imageplus_rather_than_guessing():
    """`sigmaScaled` divides by `imp.getCalibration().pixelWidth`.

    With no `ImagePlus` there is no calibration, and a default of 1.0 would silently be
    *an answer* — the wrong one for every calibrated image. So it refuses, and `setup` is
    named as the way to supply one.
    """
    with pytest.raises(gb.NotTranscribed) as exc:
        gb.GaussianBlur(sigma=2.0, sigma_scaled=True).run(_plane("plain8"))
    assert "pixelWidth" in str(exc.value) and "setup" in str(exc.value)


def test_the_row_is_registered_and_no_longer_refuses():
    """`Process ▸ Filters ▸ Gaussian Blur...` runs, as of #145 — and the gap was never real.

    This test asserted a refusal twice and both sentences were wrong about the mechanism
    rather than about the row. It said `"PlugInFilterRunner"` until #106 built the runner,
    then `"a non-blocking GenericDialog"` until #145 read the **second half** of the factory
    the reading stopped at: `GUI.newNonBlockingDialog`'s else-arm (`GUI.java:291-292`) returns
    the plain `GenericDialog` this project has built since #86, and
    `Prefs.nonBlockingFilterDialogs` is clear on this install and in ij1's own
    `defaultOptions`. So the row waited two tickets for a mechanism that already existed.

    That is `CONTEXT.md`'s *prefer measuring to reading* with a two-line subject: a gap
    asserted from an `if` whose `else` nobody read.

    `MENU_ROWS`/`MENU_COMMAND` are #143's contract, so the declaration lives beside the class
    and `executer` names nothing.
    """
    assert gb.MENU_ROWS == {"Gaussian Blur...": ""}
    assert gb.MENU_COMMAND is gb.GaussianBlur
    assert not hasattr(gb, "MENU_GAPS")
    assert "Gaussian Blur..." not in executer.MECHANISM_GAPS
    factory, arg = executer.COMMANDS["Gaussian Blur..."]
    assert (factory, arg) == (gb.GaussianBlur, "")
    assert executer.is_filter(factory), "an ExtendedPlugInFilter, so IJ.runPlugIn's else-arm"
    assert gb.SETUP_FLAGS == (plugin_filter.DOES_ALL | plugin_filter.SUPPORTS_MASKING
                              | plugin_filter.KEEP_PREVIEW) == 0x1000000 | 31 | 64
    assert gb.GaussianBlur().setup("", None) == gb.SETUP_FLAGS


def test_setup_asks_for_a_snapshot_only_when_there_are_rows_to_put_back():
    """`SNAPSHOT` is conditional, and the condition is about the roi's rows.

        if (roiRect.y > 0 || roiRect.y+roiRect.height < imp.getDimensions()[1])

    So a roi spanning the full height gets no snapshot flag — which agrees with
    `blurGaussian`'s own `hasRoi` test, and disagreeing with it would leave the runner
    taking a snapshot the filter does not use or the filter throwing for want of one.
    """
    from pyfiji.ij1.roi import Roi

    imp = image_plus.ImagePlus("x", gbs.build("plain8"), image_type=image_plus.GRAY8)
    assert gb.GaussianBlur().setup("", imp) == gb.SETUP_FLAGS, "no roi, no snapshot"

    imp.roi = Roi(x=0, y=0, width=6, height=imp.height)
    assert gb.GaussianBlur().setup("", imp) == gb.SETUP_FLAGS, "full height, no snapshot"

    imp.roi = Roi(x=4, y=3, width=12, height=8)
    assert (gb.GaussianBlur().setup("", imp)
            == gb.SETUP_FLAGS | plugin_filter.SNAPSHOT)


def test_the_nan_payload_exemption_is_exactly_as_wide_as_it_claims():
    """Twelve rows, four columns, and a rule rather than a list.

    Which of two NaNs survives `a + b` is the JIT's register allocation: ij1 answers it
    `0x7fc0dead` at output index 6 of the `nanline` case and `0xffc00000` at index 9, in
    one method on one line of source. So the payload is not a property of the algorithm,
    and `--compare` excuses the four columns that carry a NaN's bits from exactly the rows
    whose own output holds more than one payload.

    This test is the fence around that. It asserts the exemption is **small**, that it
    covers only `nan32` and `nanline`, and that the rows are still asserted on everything
    that *is* a property of the algorithm — the NaN count and a digest with the payloads
    canonicalised, which together pin every finite pixel and every NaN's position.
    """
    excused = [r for r in REF
               if r["payloads"].isdigit() and int(r["payloads"]) > 1]
    assert len(excused) == 12
    assert {r["specimen"] for r in excused} == {"nan32", "nanline"}
    assert len(excused) * 100 // len(REF) < 3, "and it must stay a fringe, not a policy"
    assert gbs.PAYLOAD_COLUMNS == ("out_md5", "probe", "khead", "payloads")
    still_asserted = set(gbs.RESULT_COLUMNS) - set(gbs.PAYLOAD_COLUMNS)
    assert {"qnan_md5", "nan", "dmin", "dmax", "outcome"} <= still_asserted
    for row in excused:
        got = gbs.pyfiji_row(row)
        assert got["qnan_md5"] == row["qnan_md5"], row["door"]
        assert got["nan"] == row["nan"], row["door"]

    # And the rule really is a rule: every row whose reference output has one payload or
    # none is compared on all twelve columns, `nan32` rows included.
    single = [r for r in REF if r["specimen"] == "nan32" and r["payloads"] == "1"]
    assert single, "nan32 must have rows that are fully answerable, or the rule is moot"


def test_numpy_and_java_disagree_about_which_nan_survives_an_addition():
    """The half of the mechanism that is numpy's, pinned so a release cannot move it
    silently.

    numpy's `add` keeps the **second** operand's payload; Java's `+` keeps whichever the
    JIT put in the destination register, which on x86 is usually the first. Neither is
    wrong — the JLS says only *"the result is a NaN"* — and this asserts the numpy half so
    that if it ever changes, the failure names the cause instead of surfacing as three
    hundred pixels.
    """
    def bits(x):
        return int(np.float32(x).view(np.uint32))

    a = np.frombuffer(struct.pack("<I", 0x7FC0DEAD), dtype=np.float32)[0]
    b = np.frombuffer(struct.pack("<I", 0x7FC0BEEF), dtype=np.float32)[0]
    with np.errstate(invalid="ignore"):
        assert bits(a + b) == 0x7FC0BEEF, "numpy keeps the second operand's payload"
        assert bits(b + a) == 0x7FC0DEAD
        # And an invalid operation mints x86's indefinite, sign bit set — which is the
        # second payload `nan32` puts in play and #89's `0.0/0.0` finding one level down.
        inf = np.frombuffer(struct.pack("<I", 0x7F800000), dtype=np.float32)[0]
        assert bits(inf - inf) == 0xFFC00000


def test_the_progress_sampling_and_the_mask_are_absent_by_name():
    """Two absences that a reader could mistake for oversights.

    The 110 ms progress sampling is timing-dependent and is named in the module docstring.
    The **mask** is the runner's: `setup` returns `SUPPORTS_MASKING` and `GaussianBlur`
    never looks at a mask, so there is no mask parameter here — which is worth an assertion
    because the `PlugInFilterRunner` needs to know the masking is entirely its own job.

    **`run` is now the exception and it is a signature, not a use** (#145): the runner's
    contract is `run(plane, *, roi, mask, snapshot)`, so a row that could be clicked had to
    accept the keyword. It is accepted and never read, which is exactly ij1's own
    arrangement — `blurGaussian:176-193` names `getRoi()` three times and `getMask()` never —
    so the assertion moved from *"no parameter"* to *"the parameter appears in the signature
    and nowhere in the body"*, which is the stronger claim of the two.
    """
    import inspect

    assert "110 ms" in gb.__doc__ or "110 ms sampling" in gb.__doc__
    for name in ("blur_gaussian", "blur_float", "blur_1_direction"):
        method = getattr(gb.GaussianBlur, name)
        assert "mask" not in method.__code__.co_varnames, name
    run_source = inspect.getsource(gb.GaussianBlur.run)
    body = run_source.split('"""')[2]
    assert "mask" in gb.GaussianBlur.run.__code__.co_varnames, "the runner's contract"
    assert "mask" not in body, "accepted, and never read"
    assert gb.SETUP_FLAGS & plugin_filter.SUPPORTS_MASKING


def test_reset_out_of_roi_restores_only_the_rois_own_columns():
    """`System.arraycopy(snapshot, p, pixels, p, roi.width)` — `roi.width`, per row.

    The x pass wrote `ceil(5*sigmaY)` extra rows above and below the rectangle, and only
    within the roi's columns, so that is exactly what is put back. Restoring whole rows
    would undo pixels the pass never touched — which on this path is the same thing, and
    on a path where something else had written them would not be.
    """
    h, w = gbs.build("plain8").shape
    pixels = np.zeros((h, w), np.uint8)
    snapshot = np.full((h, w), 7, np.uint8)
    gb.reset_out_of_roi(pixels, snapshot, (4, 6, 5, 4), 3)
    assert (pixels[3:6, 4:9] == 7).all(), "three rows above the roi, roi columns only"
    assert (pixels[10:13, 4:9] == 7).all(), "and three below"
    assert (pixels[3:6, :4] == 0).all(), "left of the roi is not restored"
    assert (pixels[:3, :] == 0).all(), "and neither is anything beyond the radius"

    with pytest.raises(gb.NullSnapshot):
        gb.reset_out_of_roi(pixels, None, (4, 6, 5, 4), 3)


def test_the_extra_lines_radius_is_five_sigma_rounded_up():
    """`(int)Math.ceil(5*sigmaY)`, in two places: `blurFloat:207` and `blurGaussian:190`.

    The same expression decides how many rows the x pass processes and how many
    `resetOutOfRoi` restores, which is what makes the pair consistent. Asserted as
    arithmetic because a `round` or an `int()` here would leave one row blurred and not
    restored — a single wrong line at the top and bottom of every roi'd blur.
    """
    assert int(math.ceil(5 * 0.1)) == 1, "ceil, so a tiny sigma still reaches one row"
    assert int(math.ceil(5 * 2.0)) == 10, "and an exact multiple is not rounded up"
    assert int(math.ceil(5 * 2.5)) == 13, "12.5 goes up, where Math.round would too and "
    assert round(5 * 2.5) == 12, "Python's round would go to even — hence ceil, spelled out"

    # And the pair really is one expression in two places: a roi'd blur restores exactly
    # the rows the x pass processed, so the two must agree for every sigma.
    for sigma in (0.1, 1.0, 2.0, 2.5, 4.0, 8.6):
        rows = int(math.ceil(5 * sigma))
        pixels = np.zeros((24, 16), np.uint8)
        gb.reset_out_of_roi(pixels, np.full((24, 16), 9, np.uint8), (2, 10, 6, 4), rows)
        top = max(0, 10 - rows)
        assert (pixels[top:10, 2:8] == 9).all(), sigma
        assert (pixels[:top, :] == 0).all(), sigma
