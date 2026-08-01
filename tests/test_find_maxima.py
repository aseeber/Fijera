"""PyFiji's maxima against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/find-maxima-reference.tsv` — 1320 rows measured by
`tools/find_maxima_reference.js`, which drives `ij.plugin.filter.MaximumFinder` under
the bundled JRE's `jjs` with **no Fiji running**. Findings in
`docs/wayfinder/find-maxima.md` (#85).

Three tiers, failing differently on purpose, the arrangement
`test_zproject_reference.py` established:

- **Against the committed reference** — one test per specimen over every answerable
  cell. Runs anywhere: it needs neither Fiji nor the TIFFs under `build/`, because
  the specimen builders are deterministic and each row carries the digest that proves
  it (see `test_the_builders_still_make_the_pixels_the_reference_measured`).
- **Against nothing at all** — the rules a reimplementation gets wrong even with the
  reference in front of it: the float32 sort key, the static that leaks into a
  plugin's answer, and the empty-maxima branch that *inverts* the output.
- **The named absences** — that the watershed half refuses rather than returning a
  plausible mask, and that the two unanswerable oval rows are unanswerable for the
  reason claimed.

**Why the specimen builders and not the TIFFs.** `--compare` reads the files, which
also exercises the `tifffile` → `ij.io.Opener` round trip; this suite calls the
builders, so a fresh checkout with no `build/` directory still asserts all 1024 cells.
The two are equivalent only because the round trip *is* the identity, which is what
the `in_md5` column records and what the digest test below pins. If a reader wonders
why both exist: the file path is how the reference was produced, and the array path
is how it is defended.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import find_maxima_survey as fms                                   # noqa: E402

from pyfiji.ij1 import maximum_finder as mf                        # noqa: E402
from pyfiji.ij1.roi import Roi                                     # noqa: E402

REF = fms.read_reference()
PLANES = {name: fms.BUILDERS[name]() for name in fms.SPECIMENS}
CELLS = ("outcome", "out_md5", "nonzero", "npoints", "coords_md5")


def rows_for(specimen):
    return [r for r in REF if r["specimen"] == specimen]


# ---------------------------------------------------------------------------
# Against the committed reference
# ---------------------------------------------------------------------------

def test_the_builders_still_make_the_pixels_the_reference_measured():
    """Every specimen's digest, as ij1 saw it after a TIFF round trip.

    This is the provenance guard the whole suite rests on. The specimens are not
    committed — they are regenerated — so a generator edited after the reference ran
    would silently re-baseline 1024 assertions against pixels ij1 never saw. The
    digest was computed by `find_maxima_reference.js` over the bytes
    `ip.getPixels()` handed it, not over the file, so agreement here also says the
    `tifffile` → `Opener` path is byte-exact for all three bit depths.
    """
    recorded = {r["specimen"]: r["in_md5"] for r in REF}
    assert {n: fms.digest(PLANES[n]) for n in fms.SPECIMENS} == recorded


@pytest.mark.parametrize("specimen", fms.SPECIMENS)
def test_every_answerable_cell_matches_ij1(specimen):
    """Each recorded observable, for one specimen, across the whole sweep."""
    plane = PLANES[specimen]
    bad = []
    answered = 0
    for r in rows_for(specimen):
        got = fms.pyfiji_row(r, plane)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            continue
        answered += 1
        diff = {f: (r[f], got.get(f)) for f in CELLS if str(r[f]) != str(got.get(f))}
        if diff:
            bad.append((f'{r["group"]} {r["door"]} tol={r["tol"]} '
                        f'strict={r["strict"]} excl={r["excl"]} out={r["out"]} '
                        f'thr={"y" if r["thr"] != "-" else "n"} roi={r["roi"]} '
                        f'edm={r["is_edm"]}', diff))
    assert answered, f"no answerable rows for {specimen} — the sweep lost a specimen"
    assert bad == [], f"{len(bad)} of {answered} rows disagree with ij1"


def test_the_sweep_still_covers_every_factor_it_was_built_to_separate():
    """Each swept factor moves ij1's answer somewhere, so each one is tested.

    A reference can be exhaustive and still measure nothing: if `strict` never
    changed a recorded cell, every `strict` assertion above would pass against a
    transcription that ignored it. That is `CONTEXT.md`'s fifteenth caution — an
    inert measurement reads as agreement — and it happened here while building the
    reference: `strict` moved the answer only through `findMaxima:507`'s whole-image
    bail until `peaks8` gained a peak whose tolerance region descends to the left
    edge, which is what reaches `:713`.
    """
    sweep = [r for r in REF if r["group"] == "sweep"]
    factors = ("tol", "strict", "excl", "out", "thr", "roi", "is_edm")
    inert = []
    for f in factors:
        buckets = {}
        for r in sweep:
            key = tuple(r[g] for g in ("specimen",) + factors if g != f)
            buckets.setdefault(key, set()).add(
                tuple(r[c] for c in ("out_md5", "nonzero", "npoints", "coords_md5")))
        if not any(len(v) > 1 for v in buckets.values()):
            inert.append(f)
    assert inert == []


# ---------------------------------------------------------------------------
# Against nothing at all — the rules a reference alone would not defend
# ---------------------------------------------------------------------------

def test_the_sort_key_is_float32_and_a_float64_vFactor_reorders_maxima():
    """`vFactor` is `(float)(2e9/(globalMax-globalMin))`, MaximumFinder.java:614.

    The maxima are not sorted as floats. Each is encoded as a 32-bit int in the high
    half of a long with the pixel offset in the low half (`:621-622`), so the
    quantisation decides both the order maxima are *processed* in and — through
    `analyzeAndMarkMaxima`'s flood, which marks everything it reaches `PROCESSED` —
    which of two nearby peaks survives at all.

    Computing that factor in float64 is the natural Python spelling and it is wrong.
    `wide32` spans 1e6 with pairs 1e-4 apart, which is inside the 5e-4 quantum, so
    the two spellings put those pairs in different buckets. Asserted here rather than
    trusted to the reference because a mutation that widens one multiply is exactly
    the kind the sweep might not reach on any *other* specimen.
    """
    plane = PLANES["wide32"]
    gmin, gmax = np.float32(plane.min()), np.float32(plane.max())
    narrow = mf.java_float(2e9 / (float(gmax) - float(gmin)))
    wide = 2e9 / (float(gmax) - float(gmin))
    assert float(narrow) != wide, "float32 and float64 agree — pick a wider specimen"

    values = plane.ravel()
    keyed_narrow = mf.java_int(mf.java_float(mf.java_float(values - gmin) * narrow))
    keyed_wide = np.trunc((values.astype(np.float64) - float(gmin)) * wide)
    assert not np.array_equal(keyed_narrow, keyed_wide.astype(np.int64))


def test_the_dialogs_static_exclude_on_edges_leaks_into_a_plugins_getMaxima():
    """`analyzeAndMarkMaxima:761` filters on the **static**, not on its argument.

    `findMaxima`'s `excludeOnEdges` parameter shadows the static of the same name
    (`:70`, `:487`), and every edge test inside uses the parameter — except the one
    that decides whether a maximum reaches the coordinate list, which reads
    `this.excludeOnEdges`. So a plugin calling `getMaxima(ip, tol, False)` gets a
    different answer depending on whether a *user* ticked "Exclude edge maxima" in
    the menu dialog earlier in the session.

    Measured, not reasoned about: the reference's `leak` group forced the private
    static by reflection. smFRETanalyzer's own call passes True and is immune; this
    test exists so a future edit that "tidies" the static into the parameter fails.
    """
    plane = PLANES["peaks8"]
    leak = {r["static_excl"]: r for r in REF
            if r["group"] == "leak" and r["tol"] == "0"}
    assert set(leak) == {"false", "true"}, "the leak group lost a case"
    assert leak["false"]["npoints"] != leak["true"]["npoints"], (
        "ij1 recorded no leak — this test would be vacuous")

    got = {}
    previous = mf.EXCLUDE_ON_EDGES
    try:
        for value in (False, True):
            mf.EXCLUDE_ON_EDGES = value
            got[value] = len(mf.MaximumFinder().get_maxima(plane, 0.0, False))
    finally:
        mf.EXCLUDE_ON_EDGES = previous

    assert got[False] == int(leak["false"]["npoints"])
    assert got[True] == int(leak["true"]["npoints"])


def test_exclude_on_edges_is_at_ij1s_default_because_no_dialog_writes_it():
    """The leak is real and currently unreachable, which is worth pinning.

    `EXCLUDE_ON_EDGES` is module state because ij1's is a private static
    (ADR 0008's rule). Nothing in PyFiji writes it — `showDialog` is not
    transcribed — so every call today takes the `False` arm. A future ticket that
    builds the dialog makes the leak reachable, and this assertion is what tells that
    session it has changed something observable.
    """
    assert mf.EXCLUDE_ON_EDGES is False


def test_the_three_argument_getMaxima_passes_one_flag_for_both_jobs():
    """`getMaxima(ip,tol,excl)` is `getMaxima(ip,tol,excl,excl)`, `:264`.

    The pair check [#78](https://github.com/aseeber/PyFiji/issues/78) recorded for
    this row, and the reason it matters: the smFRET plugin calls the three-argument
    overload, so it cannot ask for `strict` and `excludeOnEdges` separately — passing
    `excludeOnEdges=True` turns *strict mode on as well*, which changes whether the
    global maximum survives when the whole image spans less than the tolerance.
    """
    plane = PLANES["edm32"]                 # range 0..14, so tolerance 25 reaches
    tol = 25.0                              # `:507`, where `strict` decides
    three = mf.MaximumFinder().get_maxima(plane, tol, True)
    four_strict = mf.MaximumFinder().get_maxima(plane, tol, True, True)
    four_loose = mf.MaximumFinder().get_maxima(plane, tol, True, False)
    assert three == four_strict
    assert three != four_loose, "strict is inert on this specimen — pick another"


def test_no_maxima_at_all_marks_every_pixel_within_tolerance():
    """`:771-772` fills the whole plane with `PROCESSED|MAX_AREA`.

    A uniform image has no local maximum, and ij1's answer is not an empty mask — it
    is the *opposite*, every pixel "within tolerance". `IN_TOLERANCE` therefore comes
    back all 255 while `SINGLE_POINTS`, which keeps a different bit, comes back all
    0. A transcription that returned an empty mask for both would look far more
    reasonable and would be wrong on one of them.
    """
    plane = PLANES["flat8"]
    in_tol = mf.MaximumFinder().find_maxima(plane, 10.0, False, mf.NO_THRESHOLD,
                                            mf.IN_TOLERANCE, False, False)
    single = mf.MaximumFinder().find_maxima(plane, 10.0, False, mf.NO_THRESHOLD,
                                            mf.SINGLE_POINTS, False, False)
    assert (in_tol == 255).all()
    assert (single == 0).all()


def test_an_unset_roi_is_the_whole_image_and_not_a_skipped_block():
    """`ip.getRoi()` is never null, so `:550-557` always runs.

    Passing `roi=None` here means the full-image rectangle, exactly as an
    `ImageProcessor` with no roi reports one. The clipping block is then a no-op by
    arithmetic rather than by being skipped — which is the difference between
    transcribing the line and deleting it.
    """
    plane = PLANES["peaks8"]
    h, w = plane.shape
    implicit = mf.MaximumFinder().find_maxima(plane, 5.0, False, mf.NO_THRESHOLD,
                                              mf.SINGLE_POINTS, False, False)
    explicit = mf.MaximumFinder().find_maxima(plane, 5.0, False, mf.NO_THRESHOLD,
                                              mf.SINGLE_POINTS, False, False,
                                              roi=(0, 0, w, h))
    assert np.array_equal(implicit, explicit)


# ---------------------------------------------------------------------------
# The named absences
# ---------------------------------------------------------------------------

def test_segmented_refuses_by_name_rather_than_returning_a_mask():
    """The watershed half is not built, and says so with the methods it needs."""
    with pytest.raises(mf.NotTranscribed) as exc:
        mf.MaximumFinder().find_maxima(PLANES["peaks8"], 10.0, False,
                                       mf.NO_THRESHOLD, mf.SEGMENTED, False, False)
    for named in ("make8bit", "watershedSegment", "deleteEdgeParticles", "Wand"):
        assert named in str(exc.value)


def test_the_reference_measures_the_segmented_rows_the_next_ticket_will_need():
    """288 rows are recorded and unasserted, on purpose.

    An unasserted reference cell is normally a liability. These are the exception the
    other way round: the measurement cost nothing extra (the same `jjs` sweep) and
    the watershed ticket's evidence is the expensive half. If this count changes,
    either the sweep shrank or the watershed arrived — and both want a reader.
    """
    segmented = [r for r in REF if r["out"] == "SEGMENTED"]
    assert len(segmented) == 320
    assert all(r["outcome"] == "OK" for r in segmented)
    assert all(r["out_md5"] != "-" for r in segmented)


def test_roi_contains_is_the_bounding_box_which_is_what_ij1s_base_class_does():
    """`Roi.contains`, Roi.java:1525-1527, and the two oval rows it cannot answer.

    ij1's base `Roi.contains` tests the bounding rectangle; `OvalRoi` overrides it.
    PyFiji has only the base, so the reference's `oval` rows are `NOT RUN` rather
    than failures — and the point that separates them is asserted here so the gap is
    a measured one pixel rather than a shrug.
    """
    box = Roi(x=8, y=6, width=40, height=30)
    assert box.contains(9, 31)              # inside the box, outside the oval
    assert box.contains(8, 6)
    assert not box.contains(7, 6)
    assert not box.contains(48, 6)          # x + width is outside
    assert not Roi(x=0, y=0, width=0, height=5).contains(0, 0)

    oval_rows = [r for r in REF if r["setup"] == "oval"]
    assert len(oval_rows) == 8
    assert all(fms.pyfiji_row(r, PLANES["peaks8"])["outcome"] == "NOT RUN"
               for r in oval_rows)
