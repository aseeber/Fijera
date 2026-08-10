"""The measured answer to what replaces TurboReg, asserted from the committed references.

[#84](https://github.com/aseeber/PyFiji/issues/84). Two references are under test and they
were produced by different instruments, which is the point of asserting them together:
`turboreg-probe.tsv` is ij1 and TurboReg driven directly (`tools/turboreg_reference.js`), and
`affine-fit-python.tsv` is the Python candidates on the same planes
(`tools/affine_fit_survey.py`). Neither could produce the other's rows.

Nothing here launches Fiji, opens the specimen or needs the fixture — every input is a
committed file, so these run on any checkout. The rows that *did* need the specimen were
measured once and committed; what this asserts is that they still say what
`docs/wayfinder/affine-fit.md` claims they say, which is `measuring.md`'s rule that a
reference's own shape is part of its evidence.

WHY THE THRESHOLDS ARE WHERE THEY ARE
=====================================
Every bound below is either **exact** (0 pixels, 0 disagreements) or is loose by a factor of
at least ten against the measured value. A tolerance set just above what was measured is a
tolerance that fails on the next re-measurement for no reason; a tolerance an order of
magnitude out still fails the moment a candidate stops being the right candidate, which is
the only failure worth having.
"""
from __future__ import annotations

import json
import pathlib

import pytest

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
PROBE = WAYFINDER / "turboreg-probe.tsv"
PYTHON = WAYFINDER / "affine-fit-python.tsv"
MAPPING = WAYFINDER / "smfret-reference" / "hel1_mapping.json"


def _rows(path):
    """The same four-column parse `tools/affine_fit_survey.probe_rows` has, on purpose.

    Importing the tool would drag in `scipy`, `skimage`, `cv2` and `SimpleITK`, none of
    which is a PyFiji dependency and none of which is installed in the interpreter this
    suite runs under. Six lines duplicated is the price of the assertions surviving on a
    checkout that has installed nothing — which is the property the module docstring above
    claims and the only reason these tests are worth having.
    """
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line:
            g, s, k, v = (line.split("\t") + ["", "", "", ""])[:4]
            out[(g, s, k)] = v
    return out


@pytest.fixture(scope="module")
def probe():
    return _rows(PROBE)


@pytest.fixture(scope="module")
def python(): # noqa: A001 — the reference's name, not the language's
    return _rows(PYTHON)


# ---------------------------------------------------------------------------------------
# The probe is its own control
# ---------------------------------------------------------------------------------------

def test_the_probe_reproduces_the_committed_reference_run_landmark_for_landmark(probe):
    """The one assertion everything else in the probe inherits.

    `tools/turboreg_reference.js` rebuilds `smFRETChannelMapper`'s option string by hand —
    the crop, the quarter-frame triangle, the argument order — and one wrong token there
    would produce a plausible fit that was not the plugin's. What says the reproduction is
    faithful is that its landmarks are #79's landmarks, taken through a whole Fiji by a
    different script months earlier, to the last digit of a double.
    """
    committed = json.loads(MAPPING.read_text(encoding="utf-8"))["source points"]
    for i, (x, y) in enumerate(committed[:3]):
        assert float(probe[("fit", "align/pass1/source", f"p{i}x")]) == x
        assert float(probe[("fit", "align/pass1/source", f"p{i}y")]) == y


def test_turbo_regs_align_is_deterministic_across_two_passes(probe):
    """A reference that cannot say whether its subject is deterministic cannot tell a port's
    divergence from a re-run's. Two passes in one JVM, compared as raw IEEE bits."""
    for i in range(3):
        for axis in ("x", "y"):
            a = probe[("fit", "align/pass1/source", f"p{i}{axis}_bits")]
            b = probe[("fit", "align/pass2/source", f"p{i}{axis}_bits")]
            assert a == b, f"landmark {i}{axis} moved between two identical calls"


def test_the_target_landmarks_are_the_quarter_frame_triangle_the_dimensions_predict(probe):
    """`iw = w/4`, `ih = h/4`, then `(2iw, ih)`, `(iw, 3ih)`, `(3iw, 3ih)` on a 256x512 half.

    Derivable, unlike the source points, which is why it is the half of the fit that can be
    asserted against arithmetic rather than against a measurement.
    """
    iw, ih = int(probe[("fit", "landmarks", "iw")]), int(probe[("fit", "landmarks", "ih")])
    assert (iw, ih) == (64, 128)
    expected = [(2 * iw, ih), (iw, 3 * ih), (3 * iw, 3 * ih)]
    got = [(float(probe[("fit", "align/pass1/target", f"p{i}x")]),
            float(probe[("fit", "align/pass1/target", f"p{i}y")])) for i in range(3)]
    assert got == [(float(x), float(y)) for x, y in expected]


def test_get_transformed_image_returns_a_two_slice_float32_stack(probe):
    """The published description's claim, and the plugin reads one of the two slices.

    `smFRETChannelMapper:183` is `getProcessor()`, which is slice 1 — so the warped source
    mask is discarded, and `createOverlapMask` then rebuilds an overlap region out of two
    more TurboReg calls. Asserted because it is the fact that makes that method avoidable.
    """
    assert probe[("warp", "average_source", "returned_stack_size")] == "2"
    assert probe[("warp", "average_source", "returned_bit_depth")] == "32"
    assert probe[("warp", "average_source", "slice2_distinct")] == "2", "the mask is 0/1"
    assert float(probe[("warp", "average_source", "slice2_max")]) == 1.0


def test_convert_to_short_false_truncates_where_true_rescales_the_whole_plane(probe):
    """One boolean, every pixel — and the plugin passes `false` (`:184`)."""
    assert float(probe[("warp", "average_source", "slice1_max")]) == pytest.approx(52.107,
                                                                                  abs=1e-3)
    assert probe[("warp", "average_source/convertToShort(false)", "max")] == "52"
    assert probe[("warp", "average_source/convertToShort(true)", "max")] == "65535"


# ---------------------------------------------------------------------------------------
# `createOverlapMask` — the comment, and where the scaling really happens
# ---------------------------------------------------------------------------------------

def test_the_float32_round_trip_is_identical_on_both_bit_depths(probe):
    """The plugin's comment blames this step, and this is the row that acquits it.

    `smFRETSpotFinder.java:141-143` says 16-bit images survive the float32 round trip and
    8-bit ones are auto-scaled. Same digest out of TurboReg and same digest out of
    `convertToShort(false)` for both — so neither TurboReg nor the converter is scaling
    anything, and the difference the author saw is downstream of both.
    """
    for key in ("slice1_sha256",):
        assert probe[("mask", "8-bit black/warp", key)] == \
               probe[("mask", "16-bit black/warp", key)]
    assert probe[("mask", "8-bit black/warp/convertToShort(false)", "sha256")] == \
           probe[("mask", "16-bit black/warp/convertToShort(false)", "sha256")]


def test_the_scaling_is_image_calculators_and_it_costs_1998_pixels(probe):
    """`ImageCalculator.run(t, s, "add create")` at `:157`, with a 16-bit source.

    An 8-bit destination sends its source through `convertToByte(doScaling=true)`, which
    rescales by the source's own display range — so the sum saturates at 255 where the
    16-bit arm reaches 217 = 100 + 117. Both arms still produce a two-valued mask, which is
    why this is a quiet error rather than an obvious one: 1998 pixels of 123 765, all on the
    warped boundary, and a spot check of either arm looks right.
    """
    assert probe[("mask", "8-bit black/add", "target_bit_depth")] == "8"
    assert probe[("mask", "8-bit black/add", "source_bit_depth")] == "16"
    assert probe[("mask", "8-bit black/add", "bit_depth")] == "8"
    assert probe[("mask", "8-bit black/add", "max")] == "255", "saturated"
    assert probe[("mask", "16-bit black/add", "max")] == "217", "100 + 117, unscaled"
    assert probe[("mask", "8-bit vs 16-bit", "disagreeing_pixels")] == "1998"


@pytest.mark.parametrize("arm", ["8-bit black", "16-bit black"])
def test_threshold_then_multiply_leaves_exactly_zero_and_one(probe, arm):
    """`ShortProcessor.threshold` writes `(short)255`, not 65535, so `1/255` gives 0 and 1.

    Had it written the type's maximum the next line would have produced 257 and the mask
    arithmetic downstream would be wrong on every pixel. Both arms, because the plugin's
    comment is about the arm it does not take.
    """
    assert probe[("mask", f"{arm}/threshold(190)", "distinct")] == "2"
    values = probe[("mask", f"{arm}/multiply(1/255)", "values")].split()
    assert [v.split("x")[0] for v in values] == ["0", "1"]


# ---------------------------------------------------------------------------------------
# The Python substitution
# ---------------------------------------------------------------------------------------

def test_the_python_warp_is_bit_identical_to_turboregs_through_convert_to_short(python):
    """The ticket's warp half, and it is not a tolerance — it is zero.

    `map_coordinates(order=3, mode="reflect")`, zeroed outside a mask computed by rounding
    the sampled coordinate, against ij1's own 16-bit plane over the whole 131 072.
    """
    assert python[("warp", "turboreg_warp()", "mask_disagreeing_px")] == "0"
    assert python[("warp", "turboreg_warp()", "convertToShort_mismatched_px")] == "0"
    assert python[("warp", "turboreg_warp()", "vs_ij1_convertToShort_mismatched_px")] == "0"
    assert python[("warp", "turboreg_warp()", "plane_px")] == "131072"


def test_the_spline_boundary_condition_is_what_separates_the_warp_candidates(python):
    """`"reflect"` is exact and its neighbours are not, which is the finding worth defending.

    Nothing in this warp samples near an edge, so a reader has every reason to assume the
    mode is cosmetic. It is not: a cubic B-spline prefilter is a whole-image recursive
    filter. `"mirror"` — the other half-sample convention, one word away in scipy's own docs
    — misses 127 pixels, and `skimage.transform.warp`, which #84 names as the candidate,
    misses thousands because a 2-D affine takes its cubic-convolution fast path.
    """
    exact = python[("warp", "map_coordinates order=3 mode=reflect",
                    "convertToShort_mismatched_px")]
    assert exact == "0"
    assert float(python[("warp", "map_coordinates order=3 mode=reflect",
                         "in_mask.max_abs_diff")]) < 1e-4
    for label in ("map_coordinates order=3 mode=mirror",
                  "map_coordinates order=3 mode=constant",
                  "map_coordinates order=3 prefilter=False",
                  "map_coordinates order=1",
                  "skimage.warp order=3 mode=symmetric",
                  "skimage.warp order=3 mode=constant"):
        n = int(python[("warp", label, "convertToShort_mismatched_px")])
        assert n > 0, f"{label} would make the mode argument cosmetic"


def test_the_masks_rule_is_the_rounded_coordinate_and_the_neighbours_are_not_close(python):
    """*"nearest-neighbor interpolation"* leaves the tie rule open, and the three readings
    are 0, 254 and 490 pixels apart. Asserted so the one that was measured stays chosen."""
    assert python[("warp", "mask rule: rint(coord) in frame", "disagreeing_px")] == "0"
    assert int(python[("warp", "mask rule: floor(coord) in frame", "disagreeing_px")]) > 0
    assert int(python[("warp", "mask rule: coord in frame", "disagreeing_px")]) > 0


def test_skimage_estimate_reads_no_pixels_and_returns_the_identity_on_the_plugins_input(
        python):
    """#84's named candidate for the FIT, measured rather than argued about.

    Three coincident correspondences determine the identity, so `estimate` hands back an
    unrefined map and the reference's own spots move 4.35 px. The same call on TurboReg's
    *output* is exact, which is the half it really is the answer to — `loadMappingJSON`.
    """
    assert python[("fit", "skimage.AffineTransform.estimate", "read_pixels")] == "no"
    assert python[("landmark", "skimage.estimate(on the plugin's input)",
                   "is_identity")] == "True"
    assert float(python[("fit", "skimage.AffineTransform.estimate",
                         "spot_displacement_px.max")]) > 4.0
    assert float(python[("landmark", "skimage.estimate(on turboreg's output)",
                         "max_abs_diff_vs_solve")]) < 1e-9


def test_an_intensity_registration_recovers_the_map_to_under_a_tenth_of_a_pixel(python):
    """The fit half's bar, and it is the spot displacement rather than the landmark error.

    199 real spot locations out of the committed reference, mapped by the candidate and by
    TurboReg, and the worst disagreement between them. `spotSigma` is 2.0 and the spot
    finder samples at `(int)` coordinates, so a tenth of a pixel cannot move a sampled pixel.
    """
    for name in ("SimpleITK.MeanSquares+affine", "cv2.findTransformECC(AFFINE)"):
        assert float(python[("fit", name, "spot_displacement_px.max")]) < 1.0
        assert float(python[("fit", name, "max_landmark_error_px")]) < 0.5


@pytest.mark.parametrize("key", ["recovered_source_points", "max_landmark_error_px",
                                 "rms_landmark_error_px", "mean_square",
                                 "spot_displacement_px.max", "spot_displacement_px.median"])
def test_the_port_is_the_candidate_it_says_it_is(python, key):
    """The fifth row is the port's own `_mapping.json`, and it must be the third row's twin.

    [#130](https://github.com/aseeber/PyFiji/issues/130) took #84's recommendation on #84's
    own recipe, so agreement here is the expected reading and the interesting one: it says
    the port changed nothing along the way. A different `gaussFiltSize`, a different
    termination, the two channels handed over the other way round, or landmarks derived from
    the recorded 512 instead of the cropped 256 all move at least one of these six columns.

    **These two rows do not have the same provenance.** The third is `cv2` called here; the
    fifth is a file the port wrote, read back and re-solved through three correspondences. So
    this also says the JSON round trip lost nothing — the port's `source points` spell the
    same map to every digit the survey prints.
    """
    assert python[("fit", "the port's _mapping.json", key)] == \
        python[("fit", "cv2.findTransformECC(AFFINE)", key)]


def test_the_port_s_row_does_not_claim_to_have_read_pixels_itself(python):
    """`read_pixels` is `the port did`, which is neither of the other two answers.

    Saying `no` would file it beside `skimage.estimate` — the candidate that computes nothing
    about the images — and mean the opposite of what is true. Saying `yes` would claim this
    survey ran a registration when it opened a file.
    """
    assert python[("fit", "the port's _mapping.json", "read_pixels")] == "the port did"
    assert python[("fit", "skimage.AffineTransform.estimate", "read_pixels")] == "no"


def test_the_criterion_is_flat_so_matching_the_landmarks_is_the_wrong_bar(python):
    """The row that decides how #84 is closed: a hand-rolled fit beats TurboReg's own answer
    on a common mean square while sitting 0.27 px away in landmark space.

    Three answers spread over a quarter of a pixel sit within 1% of each other's score, so
    the landmark positions are weakly determined and asserting on their decimals would be
    asserting on the last digits of a flat optimum. If this ever goes red, the survey's
    objective moved and §4 of `affine-fit.md` needs rereading — it is not a port regression.
    """
    turbo = float(python[("fit", "turboreg", "mean_square")])
    identity = float(python[("fit", "identity", "mean_square")])
    assert identity > 1.5 * turbo, "the fit does something"
    scored = [float(python[("fit", n, "mean_square")])
              for n in ("SimpleITK.MeanSquares+affine", "cv2.findTransformECC(AFFINE)",
                        "scipy.least_squares(lm)+pyramid")]
    assert max(scored + [turbo]) / min(scored + [turbo]) < 1.01, "flat, within 1%"
    assert python[("fit", "scipy.least_squares(lm)+pyramid",
                   "beats_turboregs_mean_square")] == "True"


@pytest.mark.parametrize("bits", ["8-bit", "16-bit"])
def test_create_overlap_mask_runs_in_pyfiji_with_turboreg_removed(python, bits):
    """Both arms, byte-identical to ij1 — including the one the plugin's comment is about.

    A port that reproduced only the correct arm would not have reproduced the plugin, and
    the 8-bit arm is the one whose answer comes out of `ImageCalculator`'s type promotion
    rather than out of anything the method's own lines say.
    """
    assert python[("overlap", bits, "disagreeing_px")] == "0"
    assert python[("overlap", bits, "pyfiji_sha256")] == python[("overlap", bits,
                                                                 "ij1_sha256")]


def test_pyfijis_z_projector_reproduces_ij1s_average_on_the_plugins_own_specimen(python):
    """Stage 1's preprocessing is not a port question — it is already transcribed.

    Three digests: the 30-slice average and both halves after the split, PyFiji's against
    ij1's. This is the row that lets §7 say every line of `smFRETChannelMapper:213-132` that
    is not TurboReg's is already built.
    """
    for name in ("average", "average_target", "average_source"):
        assert python[("preprocess", name, "agree")] == "yes", name


# ---------------------------------------------------------------------------------------
# The references' own shape
# ---------------------------------------------------------------------------------------

def test_the_probe_ran_to_the_end_and_never_threw(probe):
    """A partial reference is the failure mode `row()`'s per-row flush exists to survive, so
    a reader has to be able to tell one from a complete run."""
    assert probe[("env", "-", "DONE")] == "1"
    assert ("env", "-", "THREW") not in probe


def test_the_probe_records_which_statement_loaded_the_preferences(probe):
    """#89's rule, one step sharper: `ImagePlus` is inert to *resolve* and its one-argument
    constructor is a door to `ij.io.Opener`.

    The consequence is a byte — `Prefs.intelByteOrder` flips, and every temp TIFF the probe
    writes for TurboReg to read is written after it. Asserted rather than noted, because a
    later edit that moved a `Java.type` above the sampling would make the attribution
    silently wrong while every row still looked populated.
    """
    assert probe[("env", "-", "ijPrefs.at_top")] == "0"
    assert probe[("env", "-", "ijPrefs.after_types")] == "0", "no resolution loads the file"
    assert probe[("env", "ambient", "before_fit.ijPrefs")] == "0"
    assert int(probe[("env", "ambient", "after_new_ImagePlus.ijPrefs")]) > 0
    assert probe[("env", "ambient", "before_fit.intelByteOrder")] == "true"
    assert probe[("env", "ambient", "after_new_ImagePlus.intelByteOrder")] == "false"


def test_neither_reference_names_a_machine():
    """Both files carry TurboReg option strings, which are absolute paths into `%TEMP%`.

    `tools/redaction_sweep.py` is the gate; this is the assertion at the asset, because a
    reference whose redaction is only enforced by a separate tool loses it the first time
    somebody regenerates it with the tool not run.
    """
    for path in (PROBE, PYTHON):
        text = path.read_text(encoding="utf-8")
        assert "AppData" not in text, path.name
        assert ":\\" not in text and ":/" not in text.replace("https:/", ""), path.name


def test_the_probes_option_strings_are_present_and_redacted():
    """Redaction has to be *substitution*, not omission, and only the probe can show it.

    Asserted on `PROBE` alone and by name, because the earlier spelling of this — one loop
    over both files with `or path is PYTHON` on the end — was **vacuously true** on its
    second iteration and so asserted the interesting half for one file while reading as
    though it covered two. A guard that names the file it does not apply to is a guard that
    stops applying to the file it does.
    """
    text = PROBE.read_text(encoding="utf-8")
    assert "<tmp>" in text, "the temp directory is substituted, not dropped"
    assert "<uuid>" in text, "the per-run UUID is substituted, not dropped"
    assert "-align -file <tmp>/" in text, "the option string survived redaction intact"


def test_the_log_column_is_empty_and_the_instrument_could_have_seen_something(probe):
    """An empty Log column and an uninstrumented one are the same characters.

    Under `jjs` `IJ.log` writes nowhere at all — `logPanel == null && ij == null`
    (`IJ.java:554-561`) — so the probe installs a bare `TextPanel` by reflection and then
    writes one line through the real `IJ.log` to check it comes back. Without that control
    every empty cell below would be worth nothing, which is measuring.md's *"sample a change
    with a control, or the reading says nothing"* in its cheapest form.

    What the cells then say is a measurement: TurboReg reports through neither of ij1's
    channels on a clean run, so a port has no passing remark of its to reproduce.
    """
    assert probe[("env", "-", "logPanel.installed")] == "true"
    assert ("env", "-", "logPanel.warning") not in probe
    for subject in ("align/pass1", "align/pass2"):
        assert probe[("fit", subject, "log")] == ""
        assert probe[("fit", subject, "error")] == ""
    assert probe[("warp", "average_source", "log")] == ""
    assert probe[("warp", "average_source", "error")] == ""


def test_the_qc_images_blue_channel_is_the_warp_and_pyfiji_reproduces_it(python):
    """#84's own second check — *"a two-colour merge whose alignment is visible by eye"*.

    By eye is not a column; the blue channel is. It is `convertToGray8` of the 16-bit warp
    (`smFRETChannelMapper:325-326`), so reproducing its digest exercises the display range
    that conversion scales by — which nothing in the plugin sets and `findMinAndMax`
    therefore decides. A port with the right pixels and the wrong range passes the float32
    comparison and fails this one.
    """
    assert python[("warp", "qc_blue convertToGray8", "disagreeing_px")] == "0"
    assert python[("warp", "qc_blue convertToGray8", "pyfiji_sha256")] == \
           python[("warp", "qc_blue convertToGray8", "ij1_sha256")]


# ---------------------------------------------------------------------------------------
# The QC image under a re-fit — #125
# ---------------------------------------------------------------------------------------
#
# [#125](https://github.com/aseeber/PyFiji/issues/125) asked whether `convertToGray8`
# quantises a re-fit's difference away, and the `qc` group is that measured per candidate.
# The premise is wrong twice over and the two reasons are independent, so both are asserted
# below: the cast is a GAIN rather than a compression, and on top of that a fit that moves
# the plane's own maximum rescales every pixel in it.

#: The three candidates the fit's bar admits. `skimage.AffineTransform.estimate` is the
#: fourth and is not one of them — it reads no pixels and misses all 199 spots — so it is
#: asserted separately rather than parametrised in beside answers that are trying.
SERIOUS = ["scipy.least_squares(lm)+pyramid",
           "cv2.findTransformECC(AFFINE)",
           "SimpleITK.MeanSquares+affine"]


def test_the_8_bit_cast_is_a_gain_and_so_cannot_quantise_any_difference_away(python):
    """#125's premise, and the half of it nothing had checked.

    The ticket reasoned that *"`convertToGray8` throws away most of the 16-bit range"*, so a
    0.079 px map difference might vanish in the quantisation. **The range it throws away is
    empty.** The warped source occupies 0..52 counts of a 16-bit plane, nothing in the plugin
    sets a display range, and `findMinAndMax` therefore hands the cast `256/(52-0+1)` — a
    scale of 4.83, which stretches 53 distinct values across 0..251 with four or five bytes
    between each neighbouring pair.

    So the map from 16-bit value to byte is strictly increasing over the whole occupied
    range, and two pixels differing by one count *cannot* land on the same byte. A
    difference can be amplified here and it can be rescaled; it can never be lost.
    """
    lo = int(python[("warp", "qc_blue convertToGray8", "display_min")])
    hi = int(python[("warp", "qc_blue convertToGray8", "display_max")])
    assert (lo, hi) == (0, 52)
    assert 256 / (hi - lo + 1) > 4        # a gain, and not marginally one


def test_the_qc_image_survives_a_re_fit_exactly_when_the_display_maximum_does(python):
    """The mechanism, stated as the one number it turns on.

    Two of the three serious candidates put the warped plane's extreme at **51** instead of
    52, which changes the divisor from `256/53` to `256/52` and shifts every pixel in the
    plane. The third lands on 52, and its 8-bit channel then differs only where its 16-bit
    plane already did.

    That is a step and not a slope: this file's redness is decided by one integer, so a
    comparator able to read it could say *red by a rescale* rather than only *red*.
    """
    # None of the three reproduces ij1's own file, which is the ticket's first question and
    # the reason the rows below are the interesting part of the answer.
    ij1 = python[("warp", "qc_blue convertToGray8", "ij1_sha256")]
    assert all(python[("qc", c, "pyfiji_sha256")] != ij1 for c in SERIOUS)

    by_range = {c: int(python[("qc", c, "display_max")]) for c in SERIOUS}
    assert by_range == {"scipy.least_squares(lm)+pyramid": 51,
                        "cv2.findTransformECC(AFFINE)": 51,
                        "SimpleITK.MeanSquares+affine": 52}

    reference_max = int(python[("warp", "qc_blue convertToGray8", "display_max")])
    plane = int(python[("warp", "turboreg_warp()", "plane_px")])
    for candidate, top in by_range.items():
        differing = int(python[("qc", candidate, "disagreeing_px")])
        sixteen = int(python[("qc", candidate, "convertToShort_mismatched_px")])
        if top == reference_max:
            # Nothing added by the cast and nothing lost to it: exactly the pixels that
            # already differed at 16 bits differ at 8, which is the gain above, measured.
            assert differing == sixteen
        else:
            # Every pixel is on a different scale, so the count saturates and stops being
            # about the warp — 5.7x the 16-bit count for one of these two and 16x for the
            # other, which is a ratio worth nothing next to where both of them land.
            assert differing > 0.98 * plane


def test_the_differing_pixel_count_is_saturated_and_is_therefore_the_wrong_bar(python):
    """Why this file gets no tolerance of its own, measured rather than argued.

    #125 proposed a differing-pixel count *"in the same spirit as #120's 188-of-199"*. The
    two candidates that miss the display maximum have 16-bit planes differing by a factor of
    nearly three — 7 967 pixels against 22 552 — and their 8-bit counts come out within ten
    pixels of each other, both a hair under the whole plane.

    A bar in that unit cannot tell the better of those two from the worse, which is the
    objection [`the-bar.md`](../docs/wayfinder/the-bar.md) §2 raised against pricing the fit
    in pixels of displacement. Above the rescale threshold the count says *rescaled* and
    nothing else.
    """
    cv2_16 = int(python[("qc", "cv2.findTransformECC(AFFINE)",
                         "convertToShort_mismatched_px")])
    scipy_16 = int(python[("qc", "scipy.least_squares(lm)+pyramid",
                           "convertToShort_mismatched_px")])
    assert scipy_16 > 2.5 * cv2_16

    cv2_8 = int(python[("qc", "cv2.findTransformECC(AFFINE)", "disagreeing_px")])
    scipy_8 = int(python[("qc", "scipy.least_squares(lm)+pyramid", "disagreeing_px")])
    plane = int(python[("warp", "turboreg_warp()", "plane_px")])
    assert abs(scipy_8 - cv2_8) < 50            # the three-fold difference is gone
    assert min(cv2_8, scipy_8) > 0.98 * plane   # ...because both have saturated


def test_this_rule_separates_one_candidate_and_cannot_order_the_other_two(python):
    """What the QC image is evidence about, and what it is not.

    It separates `SimpleITK` from the other two by a factor of twenty-five, and it puts the
    other two within fifty pixels of each other. So it is a **one-bit** rule — did the
    display maximum survive — dressed as a count, and reading it as a ranking would give the
    third and fourth places a precision they do not have.

    **The candidate the port did not take is the only one whose QC image is not saturated.**
    That is a fact about the reference's own extreme pixel rather than about the quality of
    anybody's registration, and it is asserted here so that it stays visible to a reader
    weighing the port's fit against an alternative.
    """
    ranked = sorted(SERIOUS, key=lambda c: int(python[("qc", c, "disagreeing_px")]))
    assert ranked[0] == "SimpleITK.MeanSquares+affine"
    assert int(python[("qc", ranked[0], "disagreeing_px")]) * 25 < \
        int(python[("qc", ranked[1], "disagreeing_px")])

    # The port's own fit is not that candidate, which is the sentence above, measured.
    assert python[("qc", "the port's _mapping.json", "pyfiji_sha256")] != \
        python[("qc", ranked[0], "pyfiji_sha256")]


def test_the_ports_qc_image_is_its_fits_and_carries_no_other_difference(python):
    """The fifth candidate's drift detector, extended to the file the fit produces.

    The `fit` group already says the port's map is `cv2`'s to every printed digit. This says
    the **image** is too, byte for byte — so a port that changed anything below the fit, in
    the resample or the mask or either conversion, moves this digest while leaving every
    landmark alone. Nothing else in this repository would notice that.
    """
    for key in ("pyfiji_sha256", "disagreeing_px", "display_max",
                "convertToShort_mismatched_px", "mask_disagreeing_px"):
        assert python[("qc", "the port's _mapping.json", key)] == \
               python[("qc", "cv2.findTransformECC(AFFINE)", key)]


def test_the_candidate_that_reads_no_pixels_fails_this_rule_as_badly_as_the_others(python):
    """`skimage.AffineTransform.estimate` returns the identity, and the QC image says so.

    Its mask alone is out by over a thousand pixels where the serious three are out by tens,
    and its mean 8-bit error is an order of magnitude worse than the worst of them. The rows
    exist for the reason its `fit` rows do: the correction to #84's named candidate is
    falsifiable rather than argued.
    """
    estimate = "skimage.AffineTransform.estimate"
    assert int(python[("qc", estimate, "mask_disagreeing_px")]) > 1000
    worst = max(float(python[("qc", c, "mean_abs_diff")]) for c in SERIOUS)
    assert float(python[("qc", estimate, "mean_abs_diff")]) > 10 * worst
