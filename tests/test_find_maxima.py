"""PyFiji's maxima against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/find-maxima-reference.tsv` — 1472 rows measured by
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
- **Segmentation and selections** — the watershed masks and the coordinates
  retained by an active oval selection.

**Why the specimen builders and not the TIFFs.** `--compare` reads the files, which
also exercises the `tifffile` → `ij.io.Opener` round trip; this suite calls the
builders, so a fresh checkout with no `build/` directory still checks every row.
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
import find_maxima_survey as fms

from pyfiji.ij1 import (
    image_plus,
    maximum_finder as mf,
    plugin_filter_runner,
    polygon_filler,
    roi as roi_module,
    wand as wand_module,
)
from pyfiji.ij1.roi import Roi

REF = fms.read_reference()
PLANES = {name: fms.BUILDERS[name]() for name in fms.SPECIMENS}
CELLS = ("outcome", "out_md5", "nonzero", "npoints", "coords_md5", "coords")


_ROW_MEMO: dict = {}


def pyfiji_row_cached(r, plane):
    """`fms.pyfiji_row`, computed once per (row, specimen) for the whole module.

    Returns a deep copy so no test can mutate what another test will read. The key is
    the row's identity within REF (stable for the module's life) and the plane's.
    """
    import copy
    fields = ("specimen", "tol", "out", "roi", "thr", "strict", "excl", "static_excl",
              "setup", "door", "is_edm")
    key = (id(plane), *(r[f] for f in fields))
    if key not in _ROW_MEMO:
        _ROW_MEMO[key] = fms.pyfiji_row(r, plane)
    return copy.deepcopy(_ROW_MEMO[key])


def rows_for(specimen):
    return [r for r in REF if r["specimen"] == specimen]


# ---------------------------------------------------------------------------
# Against the committed reference
# ---------------------------------------------------------------------------

def test_the_builders_still_make_the_pixels_the_reference_measured():
    """Every specimen's digest, as ij1 saw it after a TIFF round trip.

    This is the provenance guard the whole suite rests on. The specimens are not
    committed — they are regenerated — so a generator edited after the reference ran
    would silently re-baseline the assertions against pixels ij1 never saw. The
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
        got = pyfiji_row_cached(r, plane)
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
            key = tuple(r[g] for g in ("specimen", *factors) if g != f)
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
# Segmentation and selections
# ---------------------------------------------------------------------------

def test_every_segmented_row_the_reference_measured_is_now_asserted():
    """The 320 rows #85 measured and left unasserted, and #107 spent.

    This test used to be `..._the_next_ticket_will_need` and assert only that the cells
    *existed* — an unasserted reference cell defended by a count. The count is kept,
    because it is still the thing that says the sweep did not shrink, and the assertion
    it guarded is now the real one: every SEGMENTED row is answered, and none of them is
    refused or skipped.
    """
    segmented = [r for r in REF if r["out"] == "SEGMENTED"]
    assert len(segmented) == 320
    assert all(r["outcome"] == "OK" for r in segmented)
    assert all(r["out_md5"] != "-" for r in segmented)
    outcomes = {pyfiji_row_cached(r, PLANES[r["specimen"]])["outcome"] for r in segmented}
    assert outcomes == {"OK"}


def test_excluding_edges_on_a_segmentation_happens_after_the_watershed():
    """`:513` clears `excludeEdgesNow` for SEGMENTED, and `:542` applies it instead.

    The line #85's mutation pass found **inert**, for the trivial reason that every
    SEGMENTED row refused: `excludeEdgesNow = excludeOnEdges && outputType!=SEGMENTED`.
    Testing it needs two things at once — that the flag reaches the *segmentation* (so
    the answer moves) and that it did not reach `getSortedMaxPoints` (so it moved by
    deleting whole particles rather than by never finding their maxima).

    The second is what the counts show. On `peaks8` the edge exclusion removes 2687 of
    3680 pixels: whole particles, each many pixels wide. Had `excludeEdgesNow` been left
    true, the edge maxima would never have been marked and those particles would have
    been *merged into their neighbours* by the watershed rather than deleted, so the
    total would have gone the other way.
    """
    plane = PLANES["peaks8"]
    kept = mf.MaximumFinder().find_maxima(plane, 5.0, False, mf.NO_THRESHOLD,
                                          mf.SEGMENTED, False, False)
    excluded = mf.MaximumFinder().find_maxima(plane, 5.0, False, mf.NO_THRESHOLD,
                                              mf.SEGMENTED, True, False)
    assert int((kept != 0).sum()) == 3680
    assert int((excluded != 0).sum()) == 993
    # Every surviving pixel survived in both, i.e. the exclusion only ever removes.
    assert not ((excluded != 0) & (kept == 0)).any()


def test_the_wand_traces_a_real_boundary_and_not_a_bounding_box():
    """`deleteEdgeParticles` is reached, and what it hands the filler is a polygon.

    Two failure modes this separates. A `_delete_edge_particles` that never fired would
    leave the row above passing only because some *other* line moved the answer; and a
    `traced_polygon_mask` that filled the bounding rectangle instead of the polygon
    would still delete the particle, plus a corner of its neighbour.

    So the outline is counted. On `peaks8` at tolerance 5 the three edge particles trace
    4, 208 and 8 vertices — the 208 being an irregular region whose bounding box is much
    larger than itself, which is the case a rectangle fill gets wrong.
    """
    traced = []
    original = mf.MaximumFinder._delete_particle

    def spy(self, x, y, pixels, wand):
        result = original(self, x, y, pixels, wand)
        traced.append(wand.npoints)
        return result

    mf.MaximumFinder._delete_particle = spy
    try:
        out = mf.MaximumFinder().find_maxima(PLANES["peaks8"], 5.0, False,
                                             mf.NO_THRESHOLD, mf.SEGMENTED, True, False)
    finally:
        mf.MaximumFinder._delete_particle = original

    assert traced == [4, 208, 8]
    x0, y0, mask = polygon_filler.traced_polygon_mask(*_square_outline(3, 4, 5, 6))
    assert (x0, y0) == (3, 4)
    assert mask.shape == (6, 5), "the bounds are maxX-minX, with no +1 for corners"
    assert (mask == 255).all()
    assert int((out != 0).sum()) == 993


def _square_outline(x, y, w, h):
    """The four corner vertices of a `w` by `h` block of pixels at `(x, y)`.

    A traced outline of a rectangle, in the vertex lattice `Wand` uses: the block spans
    pixels `x..x+w-1`, so its corners are at `x` and `x+w`.
    """
    xs = [x, x + w, x + w, x]
    ys = [y, y, y + h, y + h]
    return xs, ys, 4


def test_rectangle_contains_uses_half_open_bounds():
    """`Roi.contains`, Roi.java:1525-1527."""
    box = Roi(x=8, y=6, width=40, height=30)
    assert box.contains(9, 31)              # inside the box, outside the oval
    assert box.contains(8, 6)
    assert not box.contains(7, 6)
    assert not box.contains(48, 6)          # x + width is outside
    assert not Roi(x=0, y=0, width=0, height=5).contains(0, 0)


def test_oval_selection_matches_ij1_coordinates_and_digests():
    """MaximumFinder.java:764 rejects the peak at (9, 31) outside the ellipse."""
    oval_rows = [r for r in REF if r["setup"] == "oval"]
    assert len(oval_rows) == 8
    assert {(r["tol"], r["excl"]) for r in oval_rows} == {
        (tol, excl) for tol in ("0", "5", "25", "100") for excl in ("false", "true")
    }
    for row in oval_rows:
        got = fms.pyfiji_row(row, PLANES[row["specimen"]])
        assert got == {key: row[key] for key in CELLS}, (row["tol"], row["excl"])


def test_the_oval_mask_is_analytic_and_the_polygon_mask_is_still_a_different_thing():
    """One subclass' mask, not `Roi.getMask()` — the distinction #107 could blur.

    `polygon_filler` was the first rasteriser here, and the tempting next step was to point
    `plugin_filter_runner.mask_of` at it. That would have been wrong, and this test existed
    to stop it: `OvalRoi.getMask` walks the ellipse analytically and a polygon approximation
    of an oval disagrees with it.

    **[#121](https://github.com/aseeber/PyFiji/issues/121) built the oval arm and the
    distinction is what it built it *as*.** So the assertion flips from *"the runner still
    refuses"* to *"the runner answers, and answers with the analytic mask rather than with
    this file's rasteriser"* — which is the same claim with the gap closed, and the one that
    would fail if someone later routed ovals through `PolygonFiller`.

    **[#638](https://github.com/aseeber/PyFiji/issues/638) built the polygon arm, and the
    claim this test is about survives it intact** — which is the whole reason it was worth
    writing as *"the two are different things"* rather than as *"one of them refuses"*. The
    second half used to assert a `NotTranscribed`; it now asserts the thing the refusal was
    standing in for: a polygon of the same box is **not** the analytic ellipse, and ij1's two
    `getMask` overrides stay two.
    """
    from pyfiji.ij1 import oval_mask

    _, _, mask = polygon_filler.traced_polygon_mask(*_square_outline(0, 0, 2, 2))
    assert mask.shape == (2, 2) and (mask == 255).all()

    imp = image_plus.ImagePlus.from_array("m", np.zeros((8, 8), np.uint8))
    imp.roi = Roi(x=1, y=1, width=4, height=4, type=roi_module.OVAL)
    answered = plugin_filter_runner.mask_of(imp)
    assert np.array_equal(answered, oval_mask.get_mask(4, 4)), "the analytic ellipse"

    # The oval's own outline, traced out of its own mask, handed back as a polygon — which
    # is `OvalRoi.getPolygon:323-333`'s round trip and the nearest a `PolygonRoi` can come
    # to an ellipse. It still disagrees, which is the claim.
    xs, ys = _square_outline(1, 1, 4, 4)[:2]
    imp.roi = Roi(x=1, y=1, width=4, height=4, type=roi_module.POLYGON,
                  xs=tuple(xs), ys=tuple(ys))
    polygon = plugin_filter_runner.mask_of(imp)
    assert polygon.shape == answered.shape
    assert not np.array_equal(polygon, answered), (
        "a polygon over the ellipse's own box is not the ellipse")


# ---------------------------------------------------------------------------
# Wand and PolygonFiller, at the unit tier
# ---------------------------------------------------------------------------

def test_the_wand_is_eight_connected_because_the_thresholds_make_it_so():
    """`:146` is `!thresholdMode && !isLine(x, y)`, and `deleteParticle` sets both.

    The consequence is a diagonal bridge. Two pixels touching only at a corner are one
    region 8-connected and two regions 4-connected, so the trace either encloses both or
    stops at the first. `MaximumFinder`'s call is the 8-connected case — and it gets
    there through a *threshold* argument, not through a connectivity argument, which is
    the sort of coupling a reimplementation gets wrong by choosing the reasonable default.

    **And the mask is still only the two pixels**, which is the surprise. The outline
    encloses both, so the tempting expectation is a filled 2x2 — but the path passes
    through the shared vertex **twice**, and `Wand`'s own header (`:11-13`) says exactly
    that case leaves "holes at the boundary". Measured against ij1 rather than reasoned
    about: `Wand` + `PolygonRoi(TRACED_ROI).getMask()` under `jjs` answers `#.` / `.#`,
    with the eight vertices `[2,3,3,2,2,1,1,2]` — note `2` at both index 0 and index 4.
    """
    pixels = np.zeros((5, 5), np.uint8)
    pixels[1, 1] = 255
    pixels[2, 2] = 255                          # touching only at the corner
    w = wand_module.Wand(pixels)
    w.auto_outline(1, 1, 255, 255)
    xs = [w.xpoints[i] for i in range(w.npoints)]
    ys = [w.ypoints[i] for i in range(w.npoints)]
    assert xs == [2, 3, 3, 2, 2, 1, 1, 2], "an 8-connected trace reaches the far pixel"
    assert ys == [2, 2, 3, 3, 2, 2, 1, 1]

    x0, y0, mask = polygon_filler.traced_polygon_mask(w.xpoints, w.ypoints, w.npoints)
    assert (x0, y0) == (1, 1) and mask.shape == (2, 2)
    assert np.array_equal(mask != 0, np.array([[True, False],
                                               [False, True]]))


def test_the_wands_arrays_outlive_a_call_and_are_written_by_index():
    """`xpoints` is ij1-shaped — 1000 slots, pre-zeroed — because `addPoint` assigns by index.

    `traceEdge` resets `npoints` and never clears the arrays, so a reused `Wand` carries the
    previous trace's vertices in the tail. That much is real; the tempting extra claim is that
    `:263`'s `if (xpoints[0]!=x)` therefore *reads* stale state, and it does not — the walk
    always adds at least one point first, so slot 0 is always the current trace's. What the
    preallocation is actually needed for is `addPoint` writing `xpoints[npoints]`, which an
    appending list cannot do.

    The vertex order is measured, not derived: ij1's own `Wand` on a single pixel at
    (1,1) answers `xs=[2,1,1,2]`, `ys=[2,2,1,1]`. It starts at the vertex just *right* of
    the pixel going down, because `autoOutline` walks right until it leaves the region and
    `traceEdge` then takes its `startDirection = 3` arm.
    """
    fresh = wand_module.Wand(np.zeros((3, 3), np.uint8))
    assert fresh.xpoints[0] == 0 and len(fresh.xpoints) == 1000

    pixels = np.zeros((6, 6), np.uint8)
    pixels[1, 1] = 255
    pixels[4, 4] = 255
    shared = wand_module.Wand(pixels)
    shared.auto_outline(1, 1, 255, 255)
    first = [(shared.xpoints[i], shared.ypoints[i]) for i in range(shared.npoints)]
    shared.auto_outline(4, 4, 255, 255)
    second = [(shared.xpoints[i], shared.ypoints[i]) for i in range(shared.npoints)]
    assert first == [(2, 2), (1, 2), (1, 1), (2, 1)]
    assert second == [(5, 5), (4, 5), (4, 4), (5, 4)]


def test_every_edge_of_a_traced_outline_is_vertical_with_slope_zero():
    """The one fact behind seven inert `PolygonFiller` mechanisms.

    A wand outline runs along pixel boundaries, so each side is horizontal — dropped at
    `:106` — or vertical, and a vertical side has `slope == 0`. That makes the half-pixel
    shift, the `1e-8` whisker, the per-row slope advance, the re-sort and both clamps do
    nothing *for this caller*, which the mutation pass found by leaving all seven alive.

    This test is what stops that being rediscovered as a bug. It asserts the cause rather
    than the seven effects: the set of distinct slopes across every polygon the specimens
    trace is exactly `{0.0}`. A caller with a diagonal edge would fail it, and should —
    the failure is the signal that those seven lines have become load-bearing and want
    assertions of their own.
    """
    slopes = set()
    original = polygon_filler.PolygonFiller.build_edge_table

    def spy(self):
        original(self)
        slopes.update(self.eslope[i] for i in range(self.edges))

    polygon_filler.PolygonFiller.build_edge_table = spy
    try:
        for name in fms.SPECIMENS:
            mf.MaximumFinder().find_maxima(PLANES[name], 5.0, False, mf.NO_THRESHOLD,
                                           mf.SEGMENTED, True, False)
    finally:
        polygon_filler.PolygonFiller.build_edge_table = original

    assert slopes == {0.0}

    # And the geometry the mask does rest on: half-open spans over corner coordinates,
    # so a 3x2 block of pixels comes back 6 pixels and not 4 or 9.
    _, _, mask = polygon_filler.traced_polygon_mask(*_square_outline(0, 0, 3, 2))
    assert mask.shape == (2, 3)
    assert int((mask != 0).sum()) == 6


def test_the_filler_ignores_horizontal_edges_and_still_closes_the_polygon():
    """`:106-107` skips `y1==y2`, and `:102` closes the ring back to `polyStart`.

    A rectangle has two horizontal sides and both are dropped from the edge table, so a
    filler that needed them would produce nothing at all. What closes the shape is the
    two vertical sides plus the half-open `x < x2` span. Asserted with an L, whose six
    sides include three horizontals, because a rectangle alone cannot tell "skipped" from
    "handled".
    """
    #  (0,0)---(3,0)      pixels: rows 0..0 x 0..2, plus rows 1..2 x 0..0
    #    |        |
    #    |      (3,1)---(1,1)
    #    |                 |
    #  (0,3)------------(1,3)
    xs = [0, 3, 3, 1, 1, 0]
    ys = [0, 0, 1, 1, 3, 3]
    x0, y0, mask = polygon_filler.traced_polygon_mask(xs, ys, 6)
    assert (x0, y0) == (0, 0) and mask.shape == (3, 3)
    assert np.array_equal(mask != 0, np.array([[1, 1, 1],
                                               [1, 0, 0],
                                               [1, 0, 0]], dtype=bool))


def test_list_and_count_output_types_write_results_matching_ij1(app):
    """`:787-821` — `List` resets & populates X/Y, `Count` appends only when `Results` is open."""
    from pyfiji.ij1 import analyzer, executer, macro, measurements as meas_mod, text_window
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    img = np.zeros((16, 16), dtype=np.uint8)
    img[4, 5] = 200
    img[11, 12] = 180
    imp = image_plus.ImagePlus.from_array("pts.tif", img)

    WindowManager.reset()
    analyzer.reset_counter()
    was_batch = macro.batch_mode
    macro.batch_mode = True
    built = []
    try:
        imp.show()
        # 1. LIST resets counter and writes X/Y into the system ResultsTable.
        sys_rt = analyzer.get_results_table()
        sys_rt.increment_counter()
        sys_rt.add_value("Area", 99.0)
        executer.run_with_options("Find Maxima...", "prominence=20 output=List")
        assert sys_rt.size() == 2
        coords = [(int(sys_rt.get_value("X", i)), int(sys_rt.get_value("Y", i))) for i in range(2)]
        assert set(coords) == {(5, 4), (12, 11)}

        # 2. COUNT with no Results window leaves system ResultsTable untouched (:798-799).
        assert not IJ.is_results_window()
        executer.run_with_options("Find Maxima...", "prominence=20 output=Count")
        assert sys_rt.size() == 2

        # 3. COUNT with an open Results window appends Count row (and Label if enabled).
        def listener(title, headings, lines, width, height):
            win = TextWindow(title, headings, lines, width, height)
            built.append(win)
            return win

        text_window.show_listener = listener
        IJ.get_text_panel()
        assert IJ.is_results_window()
        old_meas = analyzer.get_measurements()
        analyzer.set_measurements(old_meas | meas_mod.LABELS)
        try:
            executer.run_with_options("Find Maxima...", "prominence=20 output=Count")
        finally:
            analyzer.set_measurements(old_meas)
        assert sys_rt.size() == 3
        assert int(sys_rt.get_value("Count", 2)) == 2
        assert sys_rt.get_label(2) == "pts.tif"
    finally:
        for win in built:
            win.close()
        text_window.show_listener = None
        macro.batch_mode = was_batch
        analyzer.reset_counter()
        WindowManager.reset()
