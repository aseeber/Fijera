"""PyFiji's calibrated `Image ▸ Type ▸ 8-bit` against ij1's committed reference.

`docs/wayfinder/calibrate-reference.tsv` is what ij1 1.54p does with
`Prefs.calibrateConversions` true, measured under `jjs` with no Fiji launch
([#224](https://github.com/aseeber/PyFiji/issues/224)). This module is the ratchet over it:
`tools/calibrate_survey.py` has no `--check` arm for the same reason
`tools/convert32_survey.py` has none — the gate is here.

**The vacuity guards are the ones worth reading.** Two of the reference's four groups are
comparisons ij1 makes with itself — `fit` compares `CurveFitter`'s output to a closed form,
`stats` compares `StackStatistics` to a raw scan — and a comparison between two values that
have both been through the same broken rendering passes. That is not hypothetical: the first
draft of the reference rendered every double as sixteen zeros, because Nashorn applies
32-bit ECMAScript semantics to `>>>`, and all 18 `fit` rows answered `closed-form` while
saying nothing at all. So each of those two tests asserts a *distinctness* alongside the
verdict.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import calibrate_survey as cal                                  # noqa: E402

pytestmark = pytest.mark.skipif(not cal.REFERENCE.exists(),
                                reason="no committed calibrate reference")


@pytest.fixture(scope="module")
def rows():
    return cal.read_reference()


def test_pyfiji_agrees_with_ij1_or_refuses_by_name_on_every_reference_row(rows):
    """The whole comparison, in one assertion, and `findings()` is what it says.

    A row is one of four answers and only `differs` fails. A **refusal is checked, not
    waved through**: the sentence has to name an ij1 class that exists in the pinned tree,
    which is what stops a refusal from decaying into *"PyFiji has not built this"* — a
    sentence no ticket can pick up and nothing can falsify.
    """
    assert cal.findings(rows) == []


def test_the_comparison_covers_every_row_and_the_vocabulary_is_closed(rows):
    """The tally, so a row that stops being driven is a failure rather than a silence.

    This is the counterpart to the assertion above: `findings()` can only complain about
    rows it reached, so a survey that quietly stopped driving the `cmd` group would be
    green there and wrong. The numbers move when the transcription grows, deliberately.
    """
    tally: dict[str, int] = {a: 0 for a in cal.ANSWERS}
    for row in rows:
        tally[cal.pyfiji_row(row)["answer"]] += 1
    assert sum(tally.values()) == len(rows)
    assert tally["differs"] == 0
    # Every conversion row is either reproduced or refused, and both halves are non-empty:
    # an all-refused suite would pass `findings()` while building nothing.
    assert tally["agrees"] > 0 and tally["refused"] > 0


def test_the_two_point_straight_line_fit_is_the_closed_form(rows):
    """`CurveFitter.doFit(STRAIGHT_LINE, false)` over two points, bit for bit.

    This is what lets `image_converter.straight_line_through` be four lines of arithmetic
    instead of a `CurveFitter` transcription, so the claim is load-bearing.

    **The distinctness assertion is the vacuity guard.** `answer` is computed inside the
    reference by comparing two renderings of two doubles; if the rendering collapses, every
    row agrees and means nothing. Eighteen cases over nine `(min2, max2)` pairs and two
    values of `maxRange` cannot produce fewer than a dozen distinct parameter strings
    unless something has gone wrong with the rendering rather than with the fit. A floor
    rather than an equality, so adding a case is not a failure and removing most of them
    is.
    """
    fit = [r for r in rows if r["group"] == "fit"]
    assert len(fit) >= 16
    assert {r["answer"] for r in fit} == {"closed-form"}
    assert len({r["out_md5"] for r in fit}) >= 12
    assert all(r["out_md5"] == r["probe"] for r in fit)


def test_pyfijis_own_closed_form_reproduces_the_reference_parameters(rows):
    """And PyFiji computes the same two doubles, read back off the same bit patterns.

    The test above says ij1's fitter agrees with *a* closed form computed in Nashorn. This
    one says PyFiji's arithmetic is that closed form — a different language, a different
    division, and the same 64 bits.
    """
    from pyfiji.ij1.image_converter import straight_line_through

    fit = [r for r in rows if r["group"] == "fit"]
    for row in fit:
        min2, max2 = (float(v) for v in row["specimen"].split("/"))
        got = straight_line_through(min2, max2, int(row["calib"]))
        assert ",".join(cal.hex16(v) for v in got) == row["out_md5"], row["specimen"]


def test_stack_statistics_is_the_raw_extremes_only_once_the_calibration_is_disabled(rows):
    """`ImageConverter.java:91-92`'s order is load-bearing, and this is the measurement.

    `_stack_extremes` stands in for `new StackStatistics(imp)` with two numpy calls, which
    is only honest because `:91` has disabled the density calibration one line earlier.
    The reference asks the question at both doors, and the pair is the evidence:

    * **undisabled**, `StackStatistics` reports calibrated values, so the calibrated
      specimens disagree with a raw scan;
    * **disabled**, every specimen agrees with it.

    Drop `:91` from the transcription and the second half of that is still true of the
    table but no longer true of the code, which is why the disagreeing half is asserted
    too — a test that only pinned `raw-extremes` would pass against a `StackStatistics`
    that was never calibration-aware at all, and would therefore not be testing anything.
    """
    stats = [r for r in rows if r["group"] == "stats"]
    plain = {r["specimen"]: r["answer"] for r in stats if r["calib"] == "-"}
    disabled = {r["specimen"]: r["answer"] for r in stats if r["calib"] == "disabled"}
    assert plain and set(plain) == set(disabled)
    # Derived rather than listed: the disagreeing set is exactly the calibrated specimens,
    # which the table itself reports in `incalibrated` on the conversion rows. A hand-typed
    # list would go stale the next time a specimen is added, which is what happened to four
    # counts in this change's first draft.
    calibrated = {r["specimen"] for r in rows
                  if r["group"] == "cac" and r["incalibrated"] == "true"}
    assert calibrated, "no calibrated specimen, so this test proves nothing"
    assert {s for s, a in plain.items() if a == "DIFFERS"} == calibrated
    assert set(disabled.values()) == {"raw-extremes"}


def test_the_calibrated_arm_scales_by_the_data_range_and_not_the_display_range(rows):
    """The one behavioural difference, and the specimen that isolates it.

    `b16` and `b16r` hold the same pixels; only `b16r` carries a display range narrower
    than its data. `:86`'s `resetMinAndMax` is what makes the second one's bytes differ
    between the two arms, and the first one's identical — so this pair separates *the flag
    changed the pixels* from *the flag changed something*.
    """
    ic = {(r["specimen"], r["calib"]): r for r in rows if r["group"] == "ic"}
    assert ic[("b16", "0")]["out_md5"] == ic[("b16", "1")]["out_md5"]
    assert ic[("b16r", "0")]["out_md5"] != ic[("b16r", "1")]["out_md5"]
    # And the flag is never a no-op on a 16-bit image even where the pixels agree: it
    # installs a calibration, which is the observable a pixel digest cannot see.
    assert ic[("b16", "0")]["calunit"] == "Gray Value"
    assert ic[("b16", "1")]["calunit"] == "8-bit converted"
    # The 8-bit control, where `:30`'s guard means the flag reaches nothing at all.
    assert ic[("a8", "0")] == ic[("a8", "1")] | {"calib": "0"}


def test_a_stack_reaches_convert_and_calibrate_through_stack_converter(rows):
    """`ImageConverter.convertToGray8` returns at `:25-28` before it reads the flag, so the
    stack arm is reached from `StackConverter.java:45-50` and nowhere else on this path.

    The committed comment in `stack_converter.py` used to call that branch unreachable,
    citing a sibling comment that had already been corrected. The `st16` pair is what
    settles it without reading either: a stack that returned early could not move.
    """
    ic = {(r["specimen"], r["calib"]): r for r in rows if r["group"] == "ic"}
    assert ic[("st16", "0")]["out_md5"] != ic[("st16", "1")]["out_md5"]
    assert ic[("st16", "1")]["stacksize"] == "3", "still a stack afterwards"
    assert ic[("st16", "1")]["calunit"] == "8-bit converted"


def test_the_stack_arm_runs_in_pyfiji_and_reproduces_the_reference(rows):
    """And PyFiji takes that path, rather than the table merely recording that ij1 does.

    Driven through `ImageConverter` so the delegation at `:25-28` is part of what is
    asserted: this fails if `stack_converter` stops forwarding as well as if the
    arithmetic moves.
    """
    from pyfiji.ij1 import image_converter, prefs

    row = next(r for r in rows
               if (r["group"], r["specimen"], r["calib"]) == ("ic", "st16", "1"))
    imp = cal.make_image("st16")
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    try:
        image_converter.ImageConverter(imp).convert_to_gray8()
    finally:
        prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
    got = cal.cells(imp)
    got["scaling_out"] = "true" if image_converter.get_do_scaling() else "false"
    assert {k: got[k] for k in cal.COMPARED} == {k: row[k] for k in cal.COMPARED}


def test_the_survey_runs_end_to_end_and_reports_no_disagreement(capsys):
    """`compare()` and `main()`, driven — and the reason is that they were reachable from
    nothing.

    `findings()` is what the assertion above uses, and for two drafts that was the only
    entry point the suite touched, while `tools/calibrate_survey.py`'s own header claimed
    the test drove `compare()`. A survey nobody runs is one that can rot without a red
    anywhere: `compare` does its own tallying, its own printing and its own exit code, none
    of which `findings` exercises.
    """
    assert cal.main(["--compare"]) == 0
    printed = capsys.readouterr().out
    tally = {a: int(n) for n, a in
             (line.split() for line in printed.splitlines()
              if line.strip() and line.split()[0].isdigit())}
    assert tally["differs"] == 0
    assert tally["agrees"] and tally["refused"]
    assert sum(tally.values()) == len(cal.read_reference())
    # And the bare invocation is the usage path, which must not raise.
    assert cal.main([]) == 2


def test_a_selection_is_refused_on_the_stack_arm_and_ignored_on_the_single_image_arm(rows):
    """`StackStatistics` restricts to the ROI (`StackStatistics.java:255-263`) and
    `resetMinAndMax` does not, so the same selection is load-bearing on one arm and inert
    on the other. Both halves are asserted, because a refusal that fired on *every* image
    with a selection would also pass the first half.

    The `noroi` control is what says the rectangle is the cause: `stroi16` is built so its
    extremes sit outside it, and `st16` is built so they do not — which is why `st16`'s two
    rows agree and `stroi16`'s do not.
    """
    roi = {r["specimen"]: r for r in rows if r["group"] == "roi"}
    noroi = {r["specimen"]: r for r in rows if r["group"] == "noroi"}
    assert set(roi) == set(noroi) == {"st16", "stroi16", "b16r"}
    # ij1: the selection moves the stack arm only where it excludes an extreme.
    assert roi["stroi16"]["out_md5"] != noroi["stroi16"]["out_md5"]
    assert roi["stroi16"]["calcoeff"] != noroi["stroi16"]["calcoeff"]
    assert roi["st16"]["out_md5"] == noroi["st16"]["out_md5"], "cannot discriminate, by design"
    # ij1: the single-image arm ignores it outright.
    assert roi["b16r"]["out_md5"] == noroi["b16r"]["out_md5"]
    # PyFiji: refuse the stack arm by name, reproduce the single-image arm.
    assert cal.pyfiji_row(roi["stroi16"])["answer"] == "refused"
    assert cal.pyfiji_row(roi["st16"])["answer"] == "refused"
    assert cal.pyfiji_row(roi["b16r"])["answer"] == "agrees"


def test_the_scale_group_witnesses_the_write_that_outlives_the_row(rows):
    """`ImageConverter.java:80`, and the group exists because nothing else could see it.

    Every other row starts `doScaling` at ij1's own `true`, so `scaling_in` and
    `scaling_out` agree everywhere and the column is dead. These two start `false`: the
    `convertAndCalibrate` door comes back `true` and the else arm comes back `false`.
    Asserting **both** is the point — a table where every row flipped would be recording
    the harness rather than the method.
    """
    scale = {r["door"]: r for r in rows if r["group"] == "scale"}
    assert len(scale) == 2
    assert scale["convertAndCalibrate"]["scaling_in"] == "false"
    assert scale["convertAndCalibrate"]["scaling_out"] == "true"
    assert scale["convertToGray8/else"]["scaling_in"] == "false"
    assert scale["convertToGray8/else"]["scaling_out"] == "false"


def test_the_progress_bar_finishes_before_the_converted_stack_is_installed():
    """`ImageConverter.java:147` then `:148`, and the order is ij1's rather than the obvious
    one.

    Writing `setStack` first is the natural thing to do and produces the same pixels, so
    nothing in a cell-for-cell comparison can see it — a mutation pass swapped the two lines
    and every test stayed green. What *can* see it is the state of the image at the moment
    the progress call lands: with ij1's order the stack is still 16-bit, and with the swap it
    is already 8-bit.

    Asserted through the observable rather than by reading the source order, so a
    transcription that reached the same order by a different route still passes.
    """
    from pyfiji.ij1 import image_converter, prefs
    from pyfiji.ij1.ij import IJ

    depths = []
    imp = cal.make_image("st16")
    real = IJ.show_progress

    def recording(value):
        if value == 1.0:
            depths.append(imp.bit_depth())
        return real(value)

    IJ.show_progress = recording
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    try:
        image_converter.ImageConverter(imp).convert_to_gray8()
    finally:
        prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
        IJ.show_progress = real
    assert depths, "convertStack never drove the bar to full"
    assert depths[-1] == 16, "the bar finished after the 8-bit stack was installed"
    assert imp.bit_depth() == 8, "and the conversion did happen"


def test_the_input_side_check_catches_a_specimen_the_two_languages_disagree_about(rows):
    """The guard from the other direction: plant a fault only it can catch.

    `COMPARED_IN` exists because the JavaScript and the Python build the specimens
    independently, and for two drafts nothing compared them — every `agrees` row could have
    been PyFiji reproducing ij1 *on a different image*. A guard that has never fired is a
    guard nobody has tested, and deleting this one survived a mutation pass, so the fault is
    planted here rather than assumed.
    """
    row = next(r for r in rows
               if (r["group"], r["specimen"], r["calib"]) == ("ic", "b16", "1"))
    original = cal.SPECIMENS["b16"]["fills"]
    # One voxel, in a corner the conversion reads: enough to move `in_md5` and nothing else.
    cal.SPECIMENS["b16"] = dict(cal.SPECIMENS["b16"],
                                fills=list(original[:-1]) + [(0, 1, 3, 4, 0, 1, 7)])
    try:
        answer = cal.pyfiji_row(row)
    finally:
        cal.SPECIMENS["b16"] = dict(cal.SPECIMENS["b16"], fills=original)
    assert answer["answer"] == "differs"
    assert answer["where"] == "input", "caught on the input side, before the conversion ran"
    assert "in_md5" in answer["bad"]
    # And the unperturbed row still agrees, so the fixture restored cleanly.
    assert cal.pyfiji_row(row)["answer"] == "agrees"


def test_the_conversion_leaves_do_scaling_set_which_is_a_write_that_outlives_the_row():
    """`:80`'s `setDoScaling(true)` is a **fifth** escaping write, and not the dialog's four.

    `docs/wayfinder/static-writers.tsv` counts what `Edit ▸ Options ▸ Conversions...`
    leaves behind; this one is reached from `Image ▸ Type` and is invisible from there.
    Asserted from a deliberately cleared start so the direction is measured rather than
    inherited.
    """
    from pyfiji.ij1 import image_converter, prefs

    prefs.set(prefs.DO_SCALING, False)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, True)
    try:
        imp = cal.make_image("b16")
        image_converter.ImageConverter(imp).convert_to_gray8()
        assert image_converter.get_do_scaling() is True
    finally:
        prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
        prefs.set(prefs.DO_SCALING, True)
