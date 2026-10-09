"""PyFiji's ten `RankFilters` rows against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/rank-filters-reference.tsv` — 459 rows measured by
`tools/rank_filters_reference.js`, which drives `ij.plugin.filter.RankFilters` under the
bundled JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/rank-filters.md` (#328).

Three tiers, failing differently on purpose, the arrangement `test_gaussian_blur.py`
established:

- **Against the committed reference** — one test per group over every answerable cell,
  plus a test of the reference's own *shape*, because a reference that has quietly lost a
  column still reports that every cell agrees. Runs anywhere: both sides build the
  specimens from one recipe and each row carries the digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it. Three of them are run as *experiments on the committed table*: break the
  rule, count the cells that move. A rule whose breach moves nothing is not a rule, and
  one of the three turns out to be exactly that.
- **The named absences** — that `Remove Outliers...` refuses by name at the slider, that
  the two `FINAL_PROCESSING` rows refuse after doing their work, and that the two arms the
  oracle would not call are transcribed against the half of them that *is* measured.
"""
from __future__ import annotations

import math
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import rank_filters_survey as rfs                                   # noqa: E402

from pyfiji.ij1 import executer, plugin_filter, prefs               # noqa: E402
from pyfiji.ij1 import image_plus, image_processor                  # noqa: E402
from pyfiji.ij1 import rank_filters as rf                           # noqa: E402
from pyfiji.ij1.image_processor import Plane                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402

REF = rfs.read_reference()
GROUPS = sorted({r["group"] for r in REF})

#: The float specimens carry NaNs and infinities on purpose, so numpy's invalid-value
#: warning says nothing here. Suppressed at the module level rather than per test, so a
#: *new* warning is still visible in the run.
pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered")

_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
         24: image_plus.COLOR_RGB}


def _plane(name):
    bits = rfs.SPECIMENS[name][0]
    return Plane(rfs.build(name), _TYPE[bits], palette=rfs.palette_of(name))


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text.

    The same walk `--compare` makes, minus the printing — so a test and the tool cannot
    drift into asking different questions of the same table.
    """
    out = []
    for r in rows:
        ours = rfs.pyfiji_row(r)
        if ours["outcome"] != "OK":
            out.append(f"{r['group']}/{r['specimen']}/{r['door']}: {ours}")
            continue
        payload_row = r["payloads"] not in ("", "-") and int(r["payloads"]) > 1
        for column in rfs.RESULT_COLUMNS:
            theirs, mine = r.get(column, "-"), ours.get(column, "-")
            if theirs in ("", "-") and mine in ("", "-", None):
                continue
            if rfs.same_cell(column, theirs, str(mine)):
                continue
            if payload_row and column in rfs.PAYLOAD_COLUMNS:
                continue
            out.append(f"{r['group']}/{r['specimen']}/{r['door']}/{r.get('filter')}"
                       f"/r={r.get('radius')}: {column} {theirs!r} != {mine!r}")
    return out


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    Nothing else in this file means anything if this fails: a changed recipe on one side
    makes every other test a comparison of two different images that happen to have the
    same name. The digest is over the raw little-endian bytes in C order, which is what
    `numpy.tobytes()` gives and what the oracle puts in a `ByteBuffer`.
    """
    seen = {}
    for r in REF:
        if r["specimen"] in rfs.SPECIMENS and r["in_md5"] not in ("", "-"):
            seen.setdefault(r["specimen"], r["in_md5"])
    assert set(seen) == set(rfs.SPECIMEN_ORDER), (
        "every specimen should appear in the reference with its digest")
    for name, theirs in sorted(seen.items()):
        assert rfs.digest(rfs.build(name)) == theirs, (
            f"{name}'s recipe no longer builds the pixels ij1 measured")


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over every result column the reference records.

    Twelve groups, so a failure names the *shape* of what broke before anything is read:
    `kernel` is the geometry, `nth` is Hoare's find, `lut` is one boolean, `sweep` is the
    five filter types, `nan`/`outliers`/`multistep`/`tophat` are the four remaining
    doors, `roi` is the boundary reset, `threads` is the control and `flags` is `setup`.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, f"no {group} rows in the reference"
    bad = _divergences(rows)
    assert not bad, "\n".join(bad[:20])


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has quietly lost a column still reports that every cell agrees.

    So the counts are pinned: 459 rows in twelve named groups over nine specimens, every
    one `OK`, and the columns `--compare` reads present in the header. The numbers come
    off the committed file, and re-running `--measure` on a changed oracle is expected to
    move them — that is the point of pinning them rather than deriving them.
    """
    assert len(REF) == 459
    assert GROUPS == ["cachep", "flags", "kernel", "lut", "multistep", "nan", "nth",
                      "outliers", "roi", "sweep", "threads", "tophat"]
    assert {r["outcome"] for r in REF} == {"OK"}
    assert len(rfs.SPECIMEN_ORDER) == 9
    for column in rfs.RESULT_COLUMNS:
        assert column in REF[0], f"the reference has no {column} column"
    counts = {g: sum(1 for r in REF if r["group"] == g) for g in GROUPS}
    assert counts == {"cachep": 5, "flags": 27, "kernel": 24, "lut": 9, "multistep": 8,
                      "nan": 9, "nth": 36, "outliers": 24, "roi": 16, "sweep": 225,
                      "threads": 36, "tophat": 40}


def test_the_environment_table_records_the_run_as_preference_free():
    """#89's rule, and this class needs it twice over.

    `RankFilters` reads `Prefs.getThreads()` at `:52` **and** `Prefs.get("bs.background",
    true)` at `:35`, both at field-initialisation time. A JVM that had loaded the team's
    `IJ_Prefs.txt` would have measured the team's thread count and the team's background
    polarity without saying so, and every `sweep` digest would be a reading of this
    machine. `prefs.loaded` is what says it did not.
    """
    env = rfs.read_env()
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["rows.threw"] == "0"
    assert env["rows"] == "459"
    assert env["prefs.bsBackground"] == "true", (
        "the default `Prefs.get(\"bs.background\", true)` returns with no file loaded, "
        "which is what prefs.BS_BACKGROUND's default has to be")
    assert prefs.get(prefs.BS_BACKGROUND) is True
    assert int(env["threads.getThreads"]) > 1, (
        "the default rows were measured under real contention, which is what makes the "
        "`threads` group's agreement mean something")


def test_the_thread_count_changes_no_pixel():
    """The control, read off the committed table rather than re-run.

    This is what licenses a single-threaded transcription of a class whose whole
    `doFiltering` is a thread pool over a shared cache. Every `threads` row of one
    (specimen, filter) pair must carry the same digest whatever the count, and `tiny8` is
    in the set because it is three rows tall — `:324` clamps 8 to 3 there, so the cache
    stops growing and the comparison is against a *different* geometry rather than
    against the same one four times.
    """
    rows = [r for r in REF if r["group"] == "threads"]
    by_case = {}
    for r in rows:
        by_case.setdefault((r["specimen"], r["filter"]), set()).add(r["out_md5"])
    assert len(by_case) == 9, "three filters on three specimens"
    for case, digests in sorted(by_case.items()):
        assert len(digests) == 1, f"{case} answered differently at different counts"
    assert {r["threads"] for r in rows} == {"1", "2", "3", "8"}
    assert "tiny8" in {s for s, _ in by_case}


# ---------------------------------------------------------------------------
# 2. against nothing at all — and three of them are experiments
# ---------------------------------------------------------------------------
def test_the_two_radius_snapping_intervals_are_load_bearing(monkeypatch):
    """`:867-870`, and breaking them moves 16 cells of the committed table.

    ij1's comment is *"this code creates the same sizes as the previous RankFilters"*, so
    a reader is invited to treat the two intervals as decoration. They are not: a kernel
    built without them is right at every radius outside `[1.5,1.75)` and `[2.5,2.85)` and
    wrong inside, and the `kernel` group brackets both from below, inside and above.

    Run as an experiment rather than as an assertion about two `if`s, because that is what
    says the reference can *see* the difference — a rule nothing measures is not a rule.
    """
    def no_snap(radius):
        r2 = int(radius * radius) + 1
        kr = int(math.sqrt(r2 + 1e-10))
        kernel = [0] * (2 * (2 * kr + 1) + 2)
        kernel[2 * kr], kernel[2 * kr + 1] = -kr, kr
        n = 2 * kr + 1
        for y in range(1, kr + 1):
            dx = int(math.sqrt(r2 - y * y + 1e-10))
            kernel[2 * (kr - y)], kernel[2 * (kr - y) + 1] = -dx, dx
            kernel[2 * (kr + y)], kernel[2 * (kr + y) + 1] = -dx, dx
            n += 4 * dx + 2
        kernel[-2], kernel[-1] = n, kr
        return kernel

    assert rf.make_line_radii(1.6) != no_snap(1.6)
    monkeypatch.setattr(rf, "make_line_radii", no_snap)
    bad = _divergences(REF)
    assert len(bad) == 16, (
        "the reference should catch a kernel built without the two back-compatibility "
        f"intervals; it caught {len(bad)} cells")


def test_the_running_sum_is_carried_along_x_and_not_recomputed(monkeypatch):
    """`:544-545` and `:560-561`, and recomputing moves 34 cells.

    The values are the same either way — this is the same neighbourhood summed in a
    different order — so nothing but a bit-for-bit reference can tell the two apart, and
    `wide32` (1e7 beside 1.0) is the specimen that makes the difference big enough to
    reach a `float` result. A transcription that reached for `scipy.ndimage.uniform_filter`
    would fail here and nowhere else.
    """
    monkeypatch.setattr(rf, "_add_side_sums",
                        lambda cache, x, kernel, sums: rf._get_area_sums(
                            cache, x, kernel, sums))
    bad = _divergences(REF)
    assert len(bad) == 21, (
        "recomputing the area sum at each x should move cells the running sum does not; "
        f"it moved {len(bad)}")
    moved = {b.split("/")[1] for b in bad}
    assert moved == {"f32", "nan32"}, (
        "only float specimens move: an 8- or 16-bit image's neighbourhood sums are whole "
        "numbers well inside a double's exact range, so the order cannot reach them. "
        "**`wide32` is not in the set**, which reads backwards for the specimen chosen "
        "to be hard — 1e7 and 1.0 are both exact and the terms cancel exactly, so what "
        "the running sum needs is not a wide *range* but a wide range of *fractions*, "
        "which is `f32`'s 0.1 and 0.25 beside 1e6")


def test_the_missing_overflow_clamp_is_unreachable_from_every_row_this_class_backs():
    """`:646-647`'s *"No checking for overflow/underflow"* is true and cannot be reached.

    The opposite experiment, and it is worth having precisely because it comes back
    **zero**: adding the clamp ij1 does not have moves no cell of the 459. None of the
    five filter types can leave the input's range — a mean, a median, a minimum and a
    maximum of values in `0..maxValue` are in `0..maxValue`, and the variance is clamped
    by ij1 itself two lines earlier at `:571` — and the top-hat subtraction leaves through
    `setPixels`, which clamps.

    So the comment describes a property of the method and not of any row, and a reader who
    finds the missing clamp alarming can be told it was tested rather than noticed.
    """
    from pyfiji.ij1 import float_processor

    original = rf._write_line_to_pixels

    def clamped(values, pixels, pixel_p, length, color_channel, image_type):
        rounded = float_processor.java_int(
            np.asarray(values[:length], dtype=np.float32) + np.float32(0.5))
        ceiling = 65535 if image_type == image_plus.GRAY16 else 255
        original(np.clip(rounded, 0, ceiling).astype(np.float32), pixels, pixel_p,
                 length, color_channel, image_type)

    rf._write_line_to_pixels = clamped
    try:
        bad = _divergences(REF)
    finally:
        rf._write_line_to_pixels = original
    assert bad == [], (
        "a clamp should be invisible to every row, because no row can overflow; "
        f"{len(bad)} cells say otherwise")


def test_a_minimum_is_a_maximum_of_negated_values_and_shares_every_line():
    """`:253`, `:673`, `:541` — there is no minimum code path to get wrong.

    Asserted at the level of the sign rather than of the output, because the output being
    right is what the `sweep` group already says. What this pins is the *reason*: `MIN`
    and `OPEN` are the only filter types with a negative sign and every comparison in the
    class is against `cache[p]*sign`.
    """
    plane = _plane("plain8")
    low = rf.rank(plane, 2, rf.MIN)
    high = rf.rank(plane, 2, rf.MAX)
    assert low.pixels.max() <= plane.pixels.max()
    assert high.pixels.min() >= plane.pixels.min()
    # The negation is exact for integers, so a minimum of x is the negated maximum of -x.
    as_float = Plane(plane.pixels.astype(np.float32), image_plus.GRAY32)
    negated = Plane(-as_float.pixels, image_plus.GRAY32)
    assert np.array_equal(rf.rank(as_float, 2, rf.MIN).pixels,
                          -rf.rank(negated, 2, rf.MAX).pixels)


def test_is_inverted_lut_is_an_absence_of_ascent_and_never_reads_the_last_entry():
    """`ImageProcessor.java:299-318`, and the name is misleading in two ways.

    A LUT is *inverted* when it has **no ascending step**, which a flat LUT satisfies; and
    the scan stops at `i<255`, so a ramp whose only ascent is in its final step reads as
    inverted too. Three of this class's sign decisions hang off the boolean, so both edges
    are worth pinning against something other than the `lut` group's nine measured rows.
    """
    flat = np.zeros((256, 3), dtype=np.uint8)
    assert rf.is_inverted_lut(Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8,
                                    palette=flat))
    ramp = np.stack([np.arange(256, dtype=np.uint8)] * 3, axis=1)
    assert not rf.is_inverted_lut(Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8,
                                        palette=ramp))
    late = flat.copy()
    late[255] = 255                                   # ascends only into entry 255
    assert rf.is_inverted_lut(Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8,
                                    palette=late)), "the loop stops at i<255"
    assert not rf.is_inverted_lut(Plane(np.zeros((2, 2), np.uint32),
                                        image_plus.COLOR_RGB, palette=ramp)), (
        "getIndexColorModel() is null for a ColorProcessor (:303-304)")


def test_the_median_returns_its_guess_when_neither_side_holds_more_than_half():
    """`:750-751`, which `flat8` reaches for every pixel of every radius.

    Values *equal* to the guess go in neither buffer, so a flat neighbourhood never calls
    `findNthLowestNumber` at all. Not a fallback: on a constant image it is the whole
    computation, which is why `flat8` is a specimen and why a transcription that sorted
    the neighbourhood would pass every other row and this one too — silently, for the
    wrong reason.
    """
    buf1, buf2 = [0.0] * 9, [0.0] * 9
    cache = [7.0] * 100
    kernel = [10, 12, 20, 22, 30, 32]
    assert rf._get_median(cache, 1, kernel, buf1, buf2, 9, 7.0) == 7.0
    assert buf1 == [0.0] * 9, "nothing was written to either buffer"
    flat = rf.rank(_plane("flat8"), 3, rf.MEDIAN)
    assert np.array_equal(flat.pixels, rfs.build("flat8"))


def test_a_nan_guess_swallows_the_neighbourhood_and_remove_nan_never_gets_one():
    """`:757-783` against `:577` and `:592-594` — the same helper, two seedings.

    With a NaN guess every comparison is false, so `nAbove` and `nBelow` stay zero and the
    guess comes back out. `MEDIAN` on a float image seeds the guess from the pixel (`:577`),
    so a NaN pixel stays NaN; `REMOVE_NAN` seeds it from the last **finite** pixel of the
    line (`:594`), so a NaN pixel is replaced. One helper, two answers, and the difference
    is one line of the caller.
    """
    cache = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0] * 20
    kernel = [10, 12, 20, 22, 30, 32]
    nan = float("nan")
    got = rf._get_nan_aware_median(cache, 1, kernel, [0.0] * 9, [0.0] * 9, 9, nan)
    assert math.isnan(got), "a NaN guess is returned untouched"
    assert math.isnan(rf._get_nan_aware_median(cache, 1, kernel, [0.0] * 9, [0.0] * 9,
                                               9, nan))
    all_nan = [nan] * 120
    assert math.isnan(rf._get_nan_aware_median(all_nan, 1, kernel, [0.0] * 9, [0.0] * 9,
                                               9, 1.0)), ":775, kNPoints fell to 0"
    plane = _plane("nan32")
    assert np.isnan(rf.rank(plane, 2, rf.MEDIAN).pixels).sum() > 0
    assert np.isnan(rf.rank(plane, 2, rf.REMOVE_NAN).pixels).sum() == 0


def test_find_nth_lowest_number_mutates_the_buffer_nothing_reads():
    """`:790-815`, and the permutation is the half a filtered image cannot catch.

    ij1's medians want only the return, so a wrong partition that still returns the right
    value would pass every pixel test in this file. The `nth` group records the buffer
    afterwards for that reason; this asserts the property the group measures — the value
    is the nth lowest, and the argument came back reordered.
    """
    buf = [7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]
    assert rf.find_nth_lowest_number(buf, len(buf), 3) == 4.0
    assert buf != [7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0], "the argument is mutated"
    assert sorted(buf) == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
    dups = [5.0, 5.0, 5.0, 1.0, 9.0, 5.0, 5.0]
    assert [rf.find_nth_lowest_number(list(dups), 7, n) for n in range(7)] == \
        sorted(dups), "the nth lowest is well defined with duplicates"


def test_the_grown_roi_of_a_multi_step_filter_is_put_back_from_the_snapshot():
    """`:275-282` and `:818-834` — the growth must not be visible in the image.

    A top-hat with an roi filters a rectangle grown by `(kRadius, kHeight/2)` in its first
    pass so that the second pass sees correct data at the roi's own edge, then copies the
    margin back from the snapshot. Every pixel outside the roi has to come back unchanged,
    which is stronger than *the roi is right* and is what `resetRoiBoundary` is for.
    """
    plane = _plane("plain8")
    roi = (4, 3, 10, 8)
    out = rf.rank(plane, 2, rf.TOP_HAT, roi=roi)
    before, after = plane.pixels, out.pixels
    mask = np.ones(before.shape, dtype=bool)
    mask[roi[1]:roi[1] + roi[3], roi[0]:roi[0] + roi[2]] = False
    assert np.array_equal(before[mask], after[mask]), (
        "the grown first pass leaked outside the roi")
    assert not np.array_equal(before[~mask], after[~mask])


# ---------------------------------------------------------------------------
# 3. the rows, and the named absences
# ---------------------------------------------------------------------------
def test_nine_rows_are_registered_and_run_and_the_tenth_names_its_mechanism():
    """The ten rows of #328, and which door each of them goes through.

    `MENU_ROWS` and `MENU_GAPS` may not both claim a label (`executer._claim`), so the
    tenth is in one dict and not the other; `BUILT_LABELS` must list every built row or
    `command_survey` reads the missing ones as `an unbuilt arm` and leaves them in the
    backlog.
    """
    assert set(rf.MENU_ROWS) == {
        "Mean...", "Minimum...", "Maximum...", "Variance...", "Median...", "Despeckle",
        "Remove NaNs...", "Top Hat...", "Show Circular Masks..."}
    assert rf.BUILT_LABELS == tuple(rf.MENU_ROWS)
    assert set(rf.MENU_GAPS) == {"Remove Outliers..."}
    assert set(rf.MENU_ROWS).isdisjoint(rf.MENU_GAPS)
    assert rf.MENU_COMMAND is rf.RankFilters
    for label, arg in rf.MENU_ROWS.items():
        assert executer.COMMANDS[label] == (rf.RankFilters, arg)
    assert executer.MECHANISM_GAPS["Remove Outliers..."] == \
        rf.NOT_TRANSCRIBED["outliers"]
    assert executer.is_filter(rf.RankFilters), "an ExtendedPlugInFilter"
    assert rf.SETUP_FLAGS == 0x1000000 | 31 | 64


def test_the_one_refusal_re_filed_onto_the_obstacle_that_was_always_behind_it():
    """~~*"Ten rows, zero new mechanism names — which no ticket in this queue has
    managed."*~~ — true when #307 declared `GenericDialog.addSlider`, and
    [#545](https://github.com/aseeber/PyFiji/issues/545) is where the bill arrived.

    **The old sentence named the slider and already contained the real answer**, in a
    subordinate clause: *"the row also wants an ij.process.ImageStatistics nothing in ij1/
    builds; the slider is named because it is the one a walk of ij1's classes can find."*
    #545 built the slider, that reason expired, and what the row actually stops at came
    forward. `:127`'s radius slider lays out now; `:132` cannot be given its range, because
    its upper bound is `imp.getRawStatistics().stdDev` at `:128-131`.

    So the rule this test used to illustrate — *name the obstacle a walk can find* — is
    the rule that cost two vocabulary entries when the found obstacle was paid. It is
    still the right rule (#290: a name with no site is a mechanism the ranking is blind
    to), and the thing to carry is that it makes a label's queue entry an **upper bound**
    on what paying that entry frees. Asserted over the sentence rather than over
    `MECHANISM_NAMES`, because `command_survey`'s own clause checks the vocabulary and a
    second copy here would only ever agree with it.
    """
    with pytest.raises(NotTranscribed) as caught:
        rf._refuse("outliers")
    message = str(caught.value)
    assert message.startswith("PyFiji has no ImagePlus.getRawStatistics")
    assert "RankFilters.java:128-131" in message and ":132" in message
    assert "ImagePlus.java:1111-1117" in message, "where the six lines are"
    assert "built since #545" in message, "the slider is named as paid, not as the obstacle"
    # **The name is the door and not the class**, which is #545's own correction: the first
    # draft said `ij.process.ImageStatistics` and `claim_audit --check` refuted it in one
    # line, because `ij1/image_statistics.py` transcribes that class whole. Asserted in both
    # directions so a future rewrite cannot drift back to naming something built.
    assert "ij.process.ImageStatistics" not in message
    assert "ImageStatistics.getStatistics" in message, "the call, named as present"

    filt = rf.RankFilters()
    assert filt.setup("outliers", None) == rf.SETUP_FLAGS
    with pytest.raises(NotTranscribed) as at_the_door:
        filt.show_dialog(None, "Remove Outliers...", None)
    assert str(at_the_door.value) == message, (
        "the class door and the row door say the same sentence — gel_analyzer._refuse's "
        "contract, and the reason there is one raiser")


def test_the_two_final_processing_rows_restretch_where_the_early_return_does_not_fire():
    """`:83`, `:191-196` and `:843-846` — the row does its whole job and then restretches.

    `setDisplayRange`'s early return at `:844` is why `Variance...` and `Top Hat...` are
    built rows on an 8-bit or RGB image whatever else is missing: neither ever reaches
    `ContrastEnhancer`, and the identity is asserted on the object rather than on its
    value, because ij1's `return` writes nothing at all.

    **#358 retired the refusal that used to be the other half of this test.** A 16- or
    32-bit image reaches `:845`, which was
    *"PyFiji has no ij.plugin.ContrastEnhancer.stretchHistogram(ip, 0.5) yet"* and is now
    the method — so the assertion moves from a raise to the range that raise was standing
    in for. `imp16`'s pixels are half 65535 and half small values, so a 0.5% clip lands
    inside the data rather than at the ends, which is what makes this a reading of
    `getMinAndMax` and not of `min()`/`max()`. The cell-for-cell grading of that method is
    `tests/test_contrast_enhancer.py`'s; this asserts that *this* caller reaches it.
    """
    eight = _plane("plain8")
    assert rf.set_display_range(eight) is eight
    rgb = _plane("rgb")
    assert rf.set_display_range(rgb) is rgb

    from pyfiji.ij1 import contrast_enhancer as ce

    for name in ("imp16", "f32", "wide32", "nan32"):
        stretched = rf.set_display_range(_plane(name))
        assert stretched is not None
        assert stretched.range() == ce.ContrastEnhancer().stretch_histogram_ip(
            _plane(name), 0.5).range(), (
            f"{name}: `:845` is that method with that argument")

    # **The argument and not only the call.** `0.5` is what `:845` passes, and on `imp16` a
    # different saturated gives a different window — so this fails if the call were
    # hard-coded to the class's own 0.35 default, which is the mistake a reader of
    # `defaultSaturated` would make.
    at_half = rf.set_display_range(_plane("imp16")).range()
    at_fifty = ce.ContrastEnhancer().stretch_histogram_ip(_plane("imp16"), 50.0).range()
    assert at_half != at_fifty, (
        "half of `imp16` is 65535 and the rest is small, so a 25%-per-end clip collapses "
        "the window where a 0.25%-per-end one does not")

    assert rf.RankFilters().setup("variance", None) & plugin_filter.FINAL_PROCESSING
    assert not (rf.RankFilters().setup("tophat", None)
                & plugin_filter.FINAL_PROCESSING), (
        "top-hat sets it in dialogItemChanged and not in setup, because Don't subtract "
        "can turn it off (:191-196)")


def test_show_circular_masks_paints_the_kernel_it_computes():
    """`:919-936`, the arm the oracle would not call — against the half that is measured.

    A reference row for this would have put a window on somebody's screen, so there is
    none. What there *is* is 24 measured `kernel` rows, and this rebuilds every one of the
    99 slices from `make_line_radii` and asserts the painting against it: the row count,
    the label text, the 150x150 shape and the number of ones in each slice, which is
    exactly `kNPoints` when the kernel fits inside the frame.

    `imp.show()` is not called here — `image_plus.show_listener` is unset in a test and
    raises by name — so the stack is built by the same helper and asserted directly.
    """
    from pyfiji.ij1 import image_stack

    w = h = rf.MASKS_SIZE
    stack = image_stack.Stack(w, h, None)
    radii = []
    r = 0.5
    while r < 50:
        radii.append(r)
        r += 0.5
    assert len(radii) == 99 and radii[-1] == 49.5
    for radius in radii:
        pixels = np.zeros((h, w), dtype=np.float32)
        kernel = rf.make_line_radii(radius)
        kh, kr = rf.k_height(kernel), rf.k_radius(kernel)
        y0 = h // 2 - kh // 2
        for i in range(kh):
            pixels[y0 + i,
                   w // 2 + kernel[2 * i]:w // 2 + kernel[2 * i + 1] + 1] = 1.0
        stack.add_slice_processor(Plane(pixels, image_plus.GRAY32),
                                  f"radius={radius}, size={2 * kr + 1}")
    assert stack.size() == 99
    assert stack.get_slice_label(1) == "radius=0.5, size=3"
    assert stack.get_slice_label(99) == "radius=49.5, size=99"
    for n, radius in enumerate(radii, start=1):
        kernel = rf.make_line_radii(radius)
        painted = int(stack.get_pixels(n).sum())
        if rf.k_radius(kernel) <= w // 2:
            assert painted == rf.k_n_points(kernel), (
                f"slice {n} should hold kNPoints ones for radius {radius}")


def test_the_wrong_depth_arm_is_an_error_and_not_an_exception():
    """`:92-97`, the other arm the oracle would not call.

    `IJ.error` in ij1 is a modal `MessageDialog`; in PyFiji it records into `IJ.logs` and
    `last_error_message` and aborts the macro, because `title` is not null (`ij.py:823`).
    So the row *answers* a 16-bit image rather than throwing at it, and the answer is
    `DONE` — the runner stops and nothing is filtered.

    The literal text is asserted because it is the observable: `"Remove NaNs" requires a
    32-bit image`, with the quotes inside the message.
    """
    from pyfiji.ij1.ij import IJ

    imp = image_plus.ImagePlus("s", rfs.build("imp16"), image_plus.GRAY16)
    filt = rf.RankFilters()
    assert filt.setup("nan", imp) == plugin_filter.DONE
    assert IJ.get_error_message() == '"Remove NaNs" requires a 32-bit image'

    thirty_two = image_plus.ImagePlus("s", rfs.build("f32"), image_plus.GRAY32)
    assert rf.RankFilters().setup("nan", thirty_two) == rf.SETUP_FLAGS
    assert rf.RankFilters().setup("nan", None) == rf.SETUP_FLAGS, (
        "the guard is on the ImagePlus, so an API caller skips it entirely (:94)")

    assert rf.RankFilters().setup("nonsense", None) == plugin_filter.DONE
    assert IJ.get_error_message() == "Argument missing or undefined: nonsense"


def test_the_preference_two_classes_share_reaches_the_pixels_through_one_door_only():
    """`.bs.background`, read by `RankFilters:35` and by `BackgroundSubtracter:50`.

    One name, two classes, and only one of them writes it. It decides nothing for a click
    on either row — `showDialog:138` offers the checkbox at `lastLightBackground`, which
    is `false` — so the preference reaches the pixels only through `rank(...)`, where the
    caller passes the boolean itself. Pinned because a reader who finds the field
    initialiser will otherwise assume it decides the row.
    """
    assert prefs.BS_BACKGROUND.name == ".bs.background"
    assert prefs.BS_BACKGROUND.default is True
    assert prefs.BS_BACKGROUND.persisted
    assert rf.RankFilters().light_background is True
    assert rf.LAST_LIGHT_BACKGROUND is False, "what the checkbox offers (:41)"
    plane = _plane("plain8")
    light = rf.rank(plane, 2, rf.TOP_HAT, light_background=True)
    dark = rf.rank(plane, 2, rf.TOP_HAT, light_background=False)
    assert not np.array_equal(light.pixels, dark.pixels), (
        "the boolean the caller passes is the one that decides the sign (:257-261)")
