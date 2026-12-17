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
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import histogram_survey  # noqa: F401
import rank_filters_survey as rfs

from pyfiji.ij1 import (
    executer,
    image_plus,
    macro,
    plugin_filter,
    prefs,
    rank_filters as rf,
)
from pyfiji.ij1.image_processor import Plane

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
def test_all_ten_rows_are_registered_and_run_and_the_module_has_no_gap_left():
    """The ten rows of #328, and all ten go through the same door now.

    ~~*"`MENU_ROWS` and `MENU_GAPS` may not both claim a label (`executer._claim`), so the
    tenth is in one dict and not the other"*~~ — true from #328 to
    [#556](https://github.com/aseeber/PyFiji/issues/556), which built
    `ImagePlus.getRawStatistics` and moved `Remove Outliers...` across. The rule is
    unchanged and the module no longer has a second dict for it to be enforced over, so
    the assertion that it is enforced is now the `hasattr` below rather than a
    `isdisjoint`.

    `BUILT_LABELS` must list every built row or `command_survey` reads the missing ones as
    `an unbuilt arm` and leaves them in the backlog; here it is derived from `MENU_ROWS`,
    which is what made the landing a one-line insertion in one dict.
    """
    assert set(rf.MENU_ROWS) == {
        "Mean...", "Minimum...", "Maximum...", "Variance...", "Median...", "Despeckle",
        "Remove Outliers...", "Remove NaNs...", "Top Hat...", "Show Circular Masks..."}
    assert rf.BUILT_LABELS == tuple(rf.MENU_ROWS)
    assert not hasattr(rf, "MENU_GAPS"), "the last one went at #556"
    assert not hasattr(rf, "_refuse"), "nothing is left for the single raiser to raise"
    assert rf.NOT_TRANSCRIBED == {}, "kept as a tombstone pair, see its comment"
    assert rf.MENU_COMMAND is rf.RankFilters
    for label, arg in rf.MENU_ROWS.items():
        assert executer.COMMANDS[label] == (rf.RankFilters, arg)
        assert executer.is_built(rf.RankFilters, label)
    assert "Remove Outliers..." not in executer.MECHANISM_GAPS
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

    **Both spellings are now retired and both are kept** (#556), as a comment on
    `NOT_TRANSCRIBED`, and what this test asserts is the *pair*: one row, two mechanism
    names, two tickets that each thought they had named the binding obstacle. The second
    was written knowing the first had been wrong and still needed its own landing, which
    is why the pair is worth more than either sentence.
    """
    import command_survey as cs

    source = pathlib.Path(rf.__file__).read_text(encoding="utf-8")
    assert "GenericDialog.addSlider" in source, "the first spelling, #307 to #545"
    assert "ImagePlus.getRawStatistics (ImagePlus.java:1111-1117)" in source, \
        "the second, #545 to #556"
    # The whole point of the pair: the first named a *measurement* (a widget nobody had
    # measured a peer for) and the second named a *transcription* (six lines whose every
    # part was here). #545's rule is that those cost wildly different amounts, and this
    # row is the only one in the tree that was filed under one of each.
    assert "an absent measurement is not" in source.lower()

    # And neither is live any more: the label is off the queue and both names are off the
    # vocabulary, which is the direction `command_survey`'s own clause cannot check --
    # it asks that every refusal names a declared mechanism, never that a retired
    # mechanism has no refusal left.
    live = cs.live_refusals()
    assert "Remove Outliers..." not in live
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ImagePlus.getRawStatistics" not in declared
    assert "GenericDialog.addSlider" not in declared


def test_escape_resets_from_the_snapshot_and_without_one_the_filtered_result_stands(
        monkeypatch):
    """`RankFilters.java:200-206`: `if (IJ.escapePressed()) ip.reset();` — and `reset()` is a
    no-op when `snapshotPixels == null` in all four processors, so no snapshot means the
    filtered pixels stand and nothing raises."""
    from pyfiji.ij1.ij import IJ

    monkeypatch.setattr(IJ, "escape_pressed", lambda: True)
    name = next(iter(rfs.SPECIMENS))
    plane = _plane(name)
    filt = rf.RankFilters()
    filt.setup("mean", None)
    filt.radius = 2.0
    shape = plane.pixels.shape

    snap = np.zeros_like(plane.pixels)
    restored = filt.run(plane, snapshot=snap.reshape(-1))
    assert np.array_equal(restored.pixels, snap), "control: Escape restores the snapshot"

    kept = filt.run(plane, snapshot=None)
    monkeypatch.setattr(IJ, "escape_pressed", lambda: False)
    expected = filt.run(_plane(name))
    assert kept.pixels.shape == shape
    assert np.array_equal(kept.pixels, expected.pixels), "no snapshot: result stands"


def test_the_threshold_sliders_upper_bound_is_the_images_own_standard_deviation():
    """`:128-131`, the four statements #556 paid for, on an image whose number is measured.

        double maxValue = lastThreshold*2;
        ImageStatistics stats = imp.getRawStatistics();
        if (stats.stdDev>maxValue) maxValue = stats.stdDev;
        gd.addSlider("Threshold:", 0, maxValue, lastThreshold);

    **The span is a property of the pixels**, which is the whole reason this row could not
    draw its dialog: every other `addSlider` in ij1's tree has two literal bounds.
    `g8`'s standard deviation is `57.70642725062561`, measured by ij1 and committed at
    `docs/wayfinder/histogram-reference.tsv` — above `lastThreshold*2`'s 100? No: it is
    **below** it, so `g8` takes the `maxValue` arm and `g16`'s 1441.28 takes the `stdDev`
    arm. One specimen each side of the `if`, chosen because they are the two the committed
    cell was driven on.

    Asserted on the `Cell` the dialog built rather than on a number this test recomputed:
    `add_slider` scales by `slider_parameters` and stores `(min, max+1, visible)` in
    `Cell.items` (`generic_dialog.py:2347-2351`), so reading the scrollbar back is reading
    what a drag would move.

    **The dialog is caught at `gui.new_non_blocking_dialog` and not at
    `generic_dialog.show_listener`**, because `showDialog:121` keeps `gd` as a local and
    the macro fork never reaches the listener — the object this test wants is the one
    `:127` to `:133` wrote into, which is the constructor's return and nothing else sees.
    """
    import histogram_survey as sv

    from pyfiji.ij1 import gui

    seen = []
    made = gui.new_non_blocking_dialog

    def catching(title, imp):
        gd = made(title, imp)
        seen.append(gd)
        return gd

    gui.new_non_blocking_dialog = catching
    threading.current_thread().name = "Run$_test_rank_filters"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        for name, stdev, want_max in (("g8", 57.70642725062561, 100.0),
                                      ("g16", 1441.2803581010269, 1441.2803581010269)):
            imp = sv._image(name)
            assert imp.get_raw_statistics().std_dev == stdev
            filt = rf.RankFilters()
            assert filt.setup("outliers", imp) == rf.SETUP_FLAGS
            seen.clear()
            filt.show_dialog(imp, "Remove Outliers...", None)
            assert len(seen) == 1, "the dialog was built and shown"
            gd = seen[0]
            # Two sliders: `Radius:` at `:127` and `Threshold:` at `:132`.
            assert len(gd.slider) == 2
            low, high_plus_one, visible = gd.slider[1].items
            assert visible == 1
            assert low == 0
            # `max(lastThreshold*2, stdDev)`, through `slider_parameters`' scaling --
            # `java_int(maxValue)` for a span this wide, so the +1 is ij1's own.
            assert high_plus_one == int(want_max) + 1
            assert gd.slider[1].selected == int(rf.LAST_THRESHOLD)
            # The radius slider's own bounds are the two literals at `:127`, scaled by
            # 1/0.5 = 2 -- the control that says the threshold's are not literals.
            assert gd.slider[0].items == [1, 51, 1]
            # And there is NO `Radius` numeric field: `:123` skips `:124` for this arm,
            # so the dialog has one text field per slider and no third.
            assert len(gd.number_field) == 2
            assert [c.text for c in gd.cells if c.kind == "Label"][:2] == \
                ["Radius:", "Threshold:"]
            assert [c.items for c in gd.cells if c.kind == "Choice"] == \
                [list(rf.OUTLIER_STRINGS)]
    finally:
        macro.set_options(None)
        gui.new_non_blocking_dialog = made


def test_the_row_filters_when_there_is_an_outlier_and_the_cell_records_that_there_is_not():
    """`command-effects.tsv:271` is `invariant` with **no delta on either specimen**, and a
    reproduced no-op is the weakest cell in this file.

    So it is asserted in two halves. The committed half: the row runs end to end on both
    of ADR 0014's specimens and moves nothing a running Fiji recorded moving — which it
    does because the specimens are ramps and a radius-2 median is within 50 of every
    pixel. The half the cell cannot carry: the same filter on an image that **does** have
    an outlier removes it, so the green above is a filter agreeing with ij1 rather than a
    refusal agreeing with a dash.

    The second half's arithmetic is not new — `docs/wayfinder/rank-filters-reference.tsv`'s
    `outliers` group is 24 measured cells of `rank(ip, 2, OUTLIERS, …)` and
    `test_every_answerable_cell_agrees_with_ij1` drives them. What is new is that a
    *click* reaches it.
    """
    import numpy as np

    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    row = [r for r in cs.effects() if r["label"] == "Remove Outliers..."]
    assert len(row) == 1
    assert row[0]["tier"] == "invariant"
    assert row[0]["after_a"] == row[0]["after_b"] == "-", "nothing observable moved"
    assert row[0]["arg"] == "outliers"
    assert row[0]["klass"] == "ij.plugin.filter.RankFilters"

    pixels = np.full((9, 9), 10, dtype=np.uint8)
    pixels[4, 4] = 200
    imp = ImagePlus("spike", pixels, GRAY8)
    out = rf.rank(imp.processor(), 2.0, rf.OUTLIERS, rf.BRIGHT_OUTLIERS, 50.0)
    assert out.pixels[4, 4] == 10, "the bright outlier is replaced by the median"
    assert out.pixels.sum() == 10 * 81
    dark = rf.rank(imp.processor(), 2.0, rf.OUTLIERS, rf.DARK_OUTLIERS, 50.0)
    assert dark.pixels[4, 4] == 200, "a bright spike is not a dark outlier"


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



def test_remove_nans_dialog_lays_out_too_and_the_defect_beside_it_was_a_real_one():
    """**A running row with an `AttributeError` in its dialog, found by building the arm
    two lines above it** ([#556](https://github.com/aseeber/PyFiji/issues/556)).

    `showDialog:136` is `gd.addHelp(IJ.URL2 + "/docs/menus/process.html#nans")` and this
    port spelled it `IJ.URL2` -- an attribute of the `Ij` **instance**, where `URL2` is a
    module constant of `ij1/ij.py` (`:76`). So `Process > Noise > Remove NaNs...`, a row
    `command_survey` has called `runs` since #328, raised `AttributeError` the moment a
    click reached its dialog, and nothing in the suite had ever driven that arm: the row's
    other tests all stop at `setup`, where the 32-bit guard is.

    It was invisible for 228 tickets for the reason the previous landing wrote down in a
    different shape -- *a refusal below an untaken branch hides a `NameError` in it*. Here
    there was no refusal at all; what hid it was that `:135-136` and `:137-139` are the
    only two arms of this method with no numeric field, so the `addHelp` is the single
    statement that distinguishes `nan`'s dialog from `mean`'s and **a statement that
    distinguishes nothing visible is a statement no cell can grade.**

    Both `addHelp` calls are driven here, which is the whole fix: the arm that was broken
    and the arm built beside it, so neither can regress alone.
    """
    import histogram_survey as sv

    from pyfiji.ij1 import gui, ij as ij_module

    seen = []
    made = gui.new_non_blocking_dialog

    def catching(title, imp):
        gd = made(title, imp)
        seen.append(gd)
        return gd

    gui.new_non_blocking_dialog = catching
    threading.current_thread().name = "Run$_test_rank_filters"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        f32 = image_plus.ImagePlus(
            "f", np.zeros((4, 4), dtype=np.float32), image_plus.GRAY32)
        filt = rf.RankFilters()
        assert filt.setup("nan", f32) == rf.SETUP_FLAGS
        filt.show_dialog(f32, "Remove NaNs...", None)
        assert len(seen) == 1
        assert seen[0].help_url == ij_module.URL2 + "/docs/menus/process.html#nans"
        assert len(seen[0].number_field) == 1, "`Radius`, the only widget this arm adds"

        seen.clear()
        outliers = rf.RankFilters()
        outliers.setup("outliers", sv._image("g8one"))
        outliers.show_dialog(sv._image("g8one"), "Remove Outliers...", None)
        assert seen[0].help_url == ij_module.URL2 + "/docs/menus/process.html#outliers"
    finally:
        macro.set_options(None)
        gui.new_non_blocking_dialog = made
