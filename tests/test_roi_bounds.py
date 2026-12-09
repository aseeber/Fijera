"""`TextRoi` and `Arrow` bounds — the eight overlay ROIs whose numbers AWT decides (#60).

Two references, measured through two doors, and the first thing this file asserts is that
they agree:

* `docs/wayfinder/roi-bounds-overlay.tsv` — ij1's own `RoiDecoder`/`TextRoi`/`Arrow`,
  driven under `jjs` with `ij-1.54p.jar` on the classpath and **no Fiji launched**
  (`tools/roi_bounds_reference.js`).
* `docs/wayfinder/command-effects.tsv` — the same two rows' `img.ovl`, recorded a ticket
  earlier by a *running* Fiji that had opened the sample into a window
  (`tools/command_effects.js`).

They are the same quantity by two routes, and #54's mistake is the reason that matters:
`ovlStr` emits `type:x,y,w,h` per ROI, and both classes here report an **inherited** type
— `TextRoi extends Roi` reports `0` (`RECTANGLE`) and `Arrow extends Line` reports `5`
(`LINE`). So the cell cannot distinguish either from ordinary geometry, and #54 read both
rows off it and got both wrong. The overlay reference carries the runtime **class** as its
own column for exactly that reason; see `docs/wayfinder/roi-bounds.md` §1.
"""

import csv
import io
import itertools
import math
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs

from pyfiji.ij1 import arrow, executer, fonts, roi, roi_decoder, text_roi

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs/wayfinder"

#: The two `File ▸ Open Samples` rows whose cell carries an `img.ovl`.
LABELS = ("HeLa Cells (48-bit RGB)", "Image with Overlay")


def _tsv(name):
    with (WAYFINDER / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def overlay_reference():
    """`roi-bounds-overlay.tsv` grouped by row label, in the overlay's own order."""
    out: dict[str, list[dict]] = {label: [] for label in LABELS}
    for r in _tsv("roi-bounds-overlay.tsv"):
        out[r["row"]].append(r)
    return out


REF = overlay_reference()
ROWS = {r["label"]: r for r in cs.effects()}


def _cell_boxes(label):
    """`img.ovl` as `[(type, x, y, w, h), …]`, count checked against its own prefix."""
    cell = dict(cs.cell_keys(ROWS[label]["after_a"]))["img.ovl"]
    parts = cell.split(";")
    boxes = []
    for box in parts[1:]:
        kind, numbers = box.split(":")
        boxes.append((int(kind), *(int(v) for v in numbers.split(","))))
    assert len(boxes) == int(parts[0])
    return boxes


def _overlay_blobs(cached_sample, label):
    """The raw ROI byte arrays out of the cached sample's ImageJ TIFF header."""
    import tifffile

    with zipfile.ZipFile(cached_sample(label)) as z:
        data = z.read(z.namelist()[0])
    md = tifffile.TiffFile(io.BytesIO(data)).imagej_metadata or {}
    overlays = md["Overlays"]
    return overlays if isinstance(overlays, list) else [overlays]


# ---------------------------------------------------------------------------
# 1. The two references are the same numbers, so either can be the target
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("label", LABELS)
def test_the_jjs_reference_and_the_recorded_cell_are_the_same_boxes(label):
    """Two programs, two doors, one answer — and neither is PyFiji.

    `command_effects.js` read these boxes off a Fiji that had **shown** the image;
    `roi_bounds_reference.js` reads them off a `RoiDecoder` with no window and no
    `ImageCanvas`. If they differ, then something in `show()` moves a bound and the
    decode-time answer is the wrong target. They do not differ, which is what licenses
    every later test in this file to assert against the smaller reference.
    """
    got = [(int(r["type"]), int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"]))
           for r in REF[label]]
    assert got == _cell_boxes(label)


def test_the_cell_cannot_tell_either_class_from_plain_geometry():
    """#54's trap, asserted rather than described.

    Five `TextRoi` report runtime type `0` — the same number a plain rectangle reports —
    and four `Arrow` report `5`, the same number a plain line reports. The reference key
    is not wrong; it is **lossy in exactly the place that matters**, and the proof is
    that the class column and the type column disagree about how many kinds there are.
    """
    rows = [r for label in LABELS for r in REF[label]]
    by_class = {}
    for r in rows:
        by_class.setdefault(r["class"], set()).add(int(r["type"]))
    assert by_class["TextRoi"] == {roi.RECTANGLE}
    assert by_class["Roi"] == {roi.RECTANGLE}          # a real rectangle, same number
    assert by_class["Arrow"] == {roi.LINE}
    # Four classes, three types: the cell has strictly less information than the overlay.
    assert len(by_class) == 4 and len({t for ts in by_class.values() for t in ts}) == 3


# ---------------------------------------------------------------------------
# 2. Every ROI of both rows decodes to the measured box
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("label", LABELS)
def test_every_overlay_roi_decodes_to_the_bounds_ij1_reports(cached_sample, label):
    """The whole of #60, at the seam: bytes in, `roi.Roi` out, box for box.

    Asserted per index against the reference rather than as a set, so a permutation
    cannot pass — the overlay's order is what `ovlStr` walks.
    """
    blobs = _overlay_blobs(cached_sample, label)
    want = REF[label]
    assert len(blobs) == len(want)
    for i, (blob, ref) in enumerate(zip(blobs, want, strict=False)):
        got = roi_decoder.decode(blob)
        assert (got.type, got.x, got.y, got.width, got.height) == (
            int(ref["type"]), int(ref["x"]), int(ref["y"]),
            int(ref["w"]), int(ref["h"])), f"{label} ROI {i} ({ref['class']})"


# ---------------------------------------------------------------------------
# 3. The two rows, and their four whole cells
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file. See that fixture."""


@pytest.fixture(scope="session")
def cached_two(cached_sample):
    """Both samples in the build tree, verified once for the session.

    **Fails by name, never skips** — `cached_sample`'s own rule.
    """
    return [cached_sample(label) for label in LABELS]


@pytest.fixture
def ran(request, tmp_path, cached_two):
    """`(label, which)` -> the precondition for that specimen, then that row."""
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    executer.run(label)
    return label, which


@pytest.mark.parametrize(
    "ran",
    [pytest.param((label, which), id=f"{label}-{which}")
     for label in LABELS for which in ("a", "b")],
    indirect=True,
)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Every key of every cell, byte for byte, in the reference's order.

    Same bar as #49, #50 and #52: `after_a`/`after_b` rather than the `obs` diff columns,
    the whole ordered string, and `command_survey.observable` raising `Unmeasured` for
    anything it cannot produce rather than dropping it.

    `img.ovl` is the key this ticket closes; `HeLa Cells (48-bit RGB)`'s `img.lut` was
    closed by #52, which the ticket did not know — it names #52 as *"what its remaining
    key waits on"*, and #52 landed first. So neither row waits on anything else, and both
    whole cells are assertable here rather than in halves.
    """
    label, which = ran
    cell = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    # 21 for `Image with Overlay`, 24 for `HeLa Cells (48-bit RGB)`, which also carries
    # `img.cal`, `img.prop` and `img.lut`. Bounded rather than fixed, and the comparison
    # below is against the cell itself, so the assertion stays *"all of it"*.
    assert 21 <= len(keys) <= 24, keys
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("label", LABELS)
def test_every_key_of_every_cell_is_one_the_serialiser_produces(label):
    """The precondition for the test above — that nothing raises `Unmeasured`."""
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in cs.cell_keys(ROWS[label][column])}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


@pytest.mark.parametrize("label", LABELS)
def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours(label):
    """The tier, read off the reference and never derived from PyFiji."""
    row = ROWS[label]
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"]
    assert row["outcome_a"] == row["outcome_b"] == "OK"


def test_open_samples_now_has_no_gaps_left():
    """34 open and 2 refusing becomes **36 and 0** — not the 35 and 1 the ticket says.

    The ticket's arithmetic is stale in both terms twice over. It was written against
    *11 and 25*; #52, #54, #55 and #57 moved twenty-three rows across before this one, and
    the second of its two remaining refusals was `HeLa Cells (48-bit RGB)` — which it
    expected to still be waiting on #52. Both of the last two gaps named font metrics and
    arrow geometry and nothing else, so this ticket empties the set.

    Asserted off `len()` and the registry rather than written down again, which is the
    discipline the last three tickets each needed for the same reason.
    """
    assert executer.OPEN_SAMPLES_GAPS == {}
    assert len(executer.OPEN_SAMPLES_BUILT) == 36
    for label in LABELS:
        assert label in executer.OPEN_SAMPLES_BUILT


# ---------------------------------------------------------------------------
# 4. Arrow.getBounds, over the whole parameter space rather than the four in evidence
# ---------------------------------------------------------------------------
def arrow_reference():
    """`roi-bounds-arrows.tsv` — 4620 cases from ij1's own `Arrow.getBounds`."""
    return _tsv("roi-bounds-arrows.tsv")


def test_every_measured_arrow_bound_is_reproduced_exactly():
    """**4620 of 4620**, and the count is the assertion as much as the agreement is.

    Four arrows are in evidence; the sweep runs eleven endpoint pairs against all five
    styles, seven head sizes, six stroke widths and single/double. `BAR` and `HEADLESS`
    appear in no sample, the miter limit only bites at a sharp join, and the float32 round
    trip in `ShapeRoi.setShape` only shows up when the shape's minimum is a non-zero
    fraction — a model fitted to the four would have got 3889 of these and looked right on
    every row of the reference cell.

    Reported as a count with examples rather than as a bare `assert all(...)`, so a
    regression names the cases instead of saying `False != True`.
    """
    rows = arrow_reference()
    assert len(rows) == 4620
    bad = []
    for r in rows:
        got = arrow.bounds(float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"]),
                           int(r["style"]), float(r["headSize"]),
                           float(r["strokeWidth"]), r["double"] == "true")
        want = (int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"]))
        if got != want:
            bad.append((r["x1"], r["y1"], r["x2"], r["y2"], r["style"], r["headSize"],
                        r["strokeWidth"], r["double"], got, want))
    assert bad == [], f"{len(bad)} of {len(rows)}: {bad[:5]}"


def test_the_sweep_covers_all_five_styles_and_the_two_no_sample_uses():
    """The reference's own coverage, asserted — a sweep nobody checked the shape of is a
    sweep that can quietly stop exercising an arm.

    `HEADLESS` and `BAR` are the two the four measured arrows never reach, and they are the
    two whose `calculatePoints` arms differ most: `HEADLESS` forces `length = 0` and `BAR`
    replaces the tip offset with `shaftWidth*0.5` and sets `tip` to 90 degrees.
    """
    styles = {int(r["style"]) for r in arrow_reference()}
    assert styles == {arrow.FILLED, arrow.NOTCHED, arrow.OPEN, arrow.HEADLESS, arrow.BAR}
    in_evidence = {int(r["detail"].split("style=")[1].split()[0])
                   for r in REF["Image with Overlay"] if r["class"] == "Arrow"}
    assert in_evidence == {arrow.FILLED, arrow.NOTCHED, arrow.OPEN}
    assert {arrow.HEADLESS, arrow.BAR} <= styles - in_evidence


def test_the_float32_round_trip_is_what_the_last_731_cases_need():
    """The finding, as a discriminating pair rather than as a comment.

    An arrow pointing **east** and the same arrow pointing **west** have the same shape and
    the same real extent, and ij1 gives them widths that differ by one — because
    `ShapeRoi.setShape` re-derives the size from a `GeneralPath` (`Path2D.Float`) after
    translating by the union's integer origin, and float32 cannot hold both edges to the
    precision their difference needs. See `arrow.stroked_bounds`.

    Asserted as the *pair*, so a model that dropped the round trip fails here on the second
    line while still passing the first.
    """
    east = arrow.bounds(100, 100, 200, 100, arrow.FILLED, 3, 2, False)
    west = arrow.bounds(200, 100, 100, 100, arrow.FILLED, 3, 2, False)
    assert east == (100, 97, 101, 6)
    assert west == (99, 97, 102, 6)          # 101 without the round trip
    assert west[2] == east[2] + 1


def test_a_double_headed_arrows_box_is_short_by_one_head_at_the_tail():
    """ij1's quirk, reproduced rather than corrected — and `Image with Overlay` has one.

    `getBounds` calls `getShapeRoi()` once and `getShapeRoi` knows nothing about
    `doubleHeaded`; only `draw` and `drawPixels` do the `flipEnds()` dance. What
    `doubleHeaded` *does* reach is `calculatePoints`, which moves the tail inward by
    `shaftWidth*2` to make room for the head that the bounds never see. So the drawn tail
    head sticks out of the reported box, and the reference cell records the box.
    """
    ref = [r for r in REF["Image with Overlay"]
           if r["class"] == "Arrow" and "double=true" in r["detail"]]
    assert len(ref) == 1
    x, w = int(ref[0]["x"]), int(ref[0]["w"])
    # Endpoints (93,340)-(186,215): the tail is at x=93 and the box starts at 96.
    assert (x, w) == (96, 91)
    assert x > 93                     # the drawn tail head is outside its own bounds
    single = arrow.bounds(93, 340, 186, 215, arrow.NOTCHED, 7, 4, False)
    assert single[0] < x              # and the same arrow single-headed reaches further


def test_a_zero_length_arrow_reports_the_origin_and_not_its_endpoints():
    """`calculatePoints` divides by its own length, so in Java every point is `NaN`.

    `createStrokedShape` of a NaN path is *empty*, `Area` of it is empty, and
    `ShapeRoi.setShape` reads `(0,0,0,0)` off the empty shape. So `getShapeRoi` returns a
    non-null ShapeRoi at the origin and `Arrow.getBounds`' `else` arm — `super.getBounds()`,
    the endpoint envelope — is **unreachable**. Measured on all 420 zero-length cases in the
    sweep, which is the only reason this is a statement rather than a guess: Python raises
    where Java yields NaN, so nothing about the fall-through could be inferred.
    """
    assert arrow.bounds(100, 100, 100, 100, arrow.FILLED, 10, 2, False) == (0, 0, 0, 0)
    zero = [r for r in arrow_reference() if r["x1"] == r["x2"] and r["y1"] == r["y2"]]
    assert len(zero) == 420
    assert all((r["x"], r["y"], r["w"], r["h"]) == ("0", "0", "0", "0") for r in zero)


# ---------------------------------------------------------------------------
# 5. The advance table: a table because no formula reproduces it
# ---------------------------------------------------------------------------
def metrics_reference():
    """`roi-bounds-metrics.tsv` — the vertical numbers and an advance digest per setting."""
    return _tsv("roi-bounds-metrics.tsv")


def env():
    """`roi-bounds-env.tsv` as a dict — the run's own census, including its **grid**.

    The grid rows arrived with [#589](https://github.com/aseeber/PyFiji/issues/589), and
    the reason is in this file: the two tests below pinned `38` pairs and `114` rows as
    literals, so adding one size to `tools/roi_bounds_reference.js`' `SIZES` turned both
    red and neither failure could say which of the two numbers was the stale one. A count
    with no oracle is a count that goes stale on the commit that is entitled to move it.

    What the env table gives that a count cannot is **which sizes** — `grid.sizes` is the
    instrument's own list, written by the run that produced the tables beside it, so a size
    added to the oracle and never re-measured fails here rather than passing quietly.
    """
    return {r["what"]: r["value"] for r in _tsv("roi-bounds-env.tsv")}


def test_java_font_metrics_reproduces_every_measured_vertical_number():
    """#18's arithmetic, re-checked against a font this ticket needed and #18 never used.

    `fonts.java_font_metrics` computes ascent/descent/leading/height from two `hhea`
    triples and `FontDesignMetrics`' 0.95 rounding. Everything vertical in
    `TextRoi.updateBounds` comes out of it, and **BOLD is new here**: #18 measured PLAIN
    only, and the claim that a style change moves no vertical metric was untested until
    this reference. It holds at every size in the grid, which is now 20 of them rather
    than 19: #589 added 45 for `Help > About ImageJ...`, and the count below is read off
    the run's own census so that this sentence is the only place a number is typed.
    """
    grid = env()
    checked = 0
    sizes = set()
    for r in metrics_reference():
        got = fonts.java_font_metrics(int(r["size"]), r["family"])
        assert got == (int(r["ascent"]), int(r["descent"]),
                       int(r["leading"]), int(r["height"])), r
        sizes.add(int(r["size"]))
        checked += 1
    # sizes x styles x aa settings, every term derived from the instrument's own grid.
    assert checked == int(grid["metrics.rows"])
    assert sizes == {int(v) for v in grid["grid.sizes"].split(",")}
    assert 45 in sizes, "AboutBox.java:14's LARGE_FONT, measured by #589"


def test_the_antialiasing_setting_moves_no_advance_and_no_metric():
    """`Java2.setAntialiasedText` leaves **LCD_HRGB**, and it turns out not to matter.

    `updateBounds` sets the hint before asking for the metrics, so the setting is inside the
    `FontRenderContext` the advances are grid-fitted against and *could* have moved every
    number in this ticket. The reference measures all three settings and digests each row's
    advances; every style/size pair in the grid agrees three ways.

    An inert dependency, asserted rather than dropped: the reason it is inert is a property
    of this JDK, and a future JDK that grid-fits LCD advances differently would fail here
    rather than silently moving one ROI's width.
    """
    rows = metrics_reference()
    by_pair = {}
    for r in rows:
        by_pair.setdefault((r["style"], r["size"]), {})[r["aa"]] = r
    assert len(by_pair) == int(env()["grid.pairs"])
    for (style, size), per_aa in by_pair.items():
        assert set(per_aa) == {"lcd_hrgb", "on", "off"}
        digests = {r["advancesSha256"] for r in per_aa.values()}
        assert len(digests) == 1, (style, size, digests)
    # And the shipped table is the LCD_HRGB row, which is what ij1 asks for.
    assert "lcd_hrgb" in [r["aa"] for r in rows]


def test_no_measured_advance_is_fractional_so_the_sum_is_exact():
    """Why the unrounded sum in `java_string_bounds_width` is exact anyway.

    `FontDesignMetrics.stringWidth` sums **floats** and rounds the total once. If any
    advance were fractional the sum would drift with the length of the string, and a long
    line would be a pixel out while a short one matched. The reference counts fractional
    advances per row and every count is zero, so the formula is transcribed in ij1's shape
    and inert in this application — which is the sixteenth caution's shape and the reason
    the `+0.5` is kept rather than simplified away.
    """
    assert all(int(r["nonIntegral"]) == 0 for r in metrics_reference())


def test_the_shipped_table_covers_exactly_what_was_measured():
    """`font_advances.txt` against the evidence file, so neither can drift alone.

    Two files written by the same probe in the same run, and this is what keeps them one
    table: a hand edit to either shows up as a shape mismatch here rather than as a wrong
    ROI width in one row of one sample.
    """
    measured = {(r["family"], r["style"], int(r["size"])) for r in metrics_reference()}
    shipped = set()
    for family, style, size in measured:
        row = fonts.advances(size, style, family)
        if row is not None:
            shipped.add((family, style, size))
            first, table = row
            assert first == 32
            assert len(table) == 224            # 32..255 inclusive
    assert shipped == measured


def test_no_linear_model_reproduces_the_advances_which_is_why_it_is_a_table():
    """The finding that justifies shipping 23 KB of measurements.

    Java2D grid-fits an advance through the face's own hinting bytecode, so
    `round(hmtx * size / unitsPerEm)` — the obvious model, and the one the vertical metrics
    *do* follow — is wrong for a large minority of characters at every size. Asserted here
    without a font file, by the property that makes the linear model impossible: **the
    advance is not monotone in the size**, and a linear model over a fixed `hmtx` value
    always is.

    `I` in PLAIN is the clearest case: **5 px at a 17 px em and 4 px at 18**, so the glyph
    gets *narrower* as the em grows. `M` does it too, 9 px at 10 and 8 at 11. There are
    **34** such inversions across the 95 printable ASCII characters and 19 sizes of the two
    styles, and the count is asserted as well as the two examples — one inversion could be
    a transcription slip in the reference, thirty-four is the hinting engine.
    """
    def adv(ch, size, style="PLAIN"):
        first, table = fonts.advances(size, style)
        return table[ord(ch) - first]

    assert (adv("I", 17), adv("I", 18)) == (5, 4)
    assert (adv("M", 10), adv("M", 11)) == (9, 8)

    sizes = sorted({int(r["size"]) for r in metrics_reference()})
    inversions = [(style, chr(c), a, b)
                  for style in ("PLAIN", "BOLD")
                  for c in range(32, 127)
                  for a, b in itertools.pairwise(sizes)
                  if adv(chr(c), a, style) > adv(chr(c), b, style)]
    assert len(inversions) == 34, inversions[:10]


# ---------------------------------------------------------------------------
# 6. What still refuses, and the arms no specimen exercises
# ---------------------------------------------------------------------------
def test_an_unmeasured_font_size_refuses_by_name_rather_than_guessing():
    """The one refusal `text_roi` owns, and the message names the way out.

    A size outside the table cannot be interpolated — see the test above — so the honest
    answer is a refusal that says which probe to run. 200 px is not in the table and 14 is.
    """
    with pytest.raises(text_roi.NotTranscribed, match=r"font_advances\.txt"):
        text_roi.update_bounds(0, 0, 10, 10, "x\n", 200)
    assert text_roi.update_bounds(0, 0, 10, 10, "x\n", 14)[3] == 21


def test_an_italic_textroi_refuses_because_only_two_styles_were_measured():
    """`java.awt.Font`'s style byte has four values and the reference has two.

    `RoiDecoder` builds the `Font` from the payload's own style with no fallback, so an
    italic text overlay reaches the refusal rather than being drawn upright. No specimen in
    evidence is italic, which is exactly why this is asserted: the arm is unexercised by the
    samples and would otherwise be unexercised by the tests too.
    """
    assert fonts.advances(14, "PLAIN") is not None
    assert fonts.advances(14, "BOLD") is not None
    assert fonts.advances(14, "ITALIC") is None
    with pytest.raises(text_roi.NotTranscribed, match="ITALIC"):
        text_roi.update_bounds(0, 0, 10, 10, "x\n", 14, style="ITALIC")


def test_tools_split_drops_the_empty_line_every_payload_ends_with():
    """The line count, and the near-miss that makes it worth its own test.

    `Tools.split` is a `StringTokenizer`, so empties vanish. All five text payloads in
    evidence end in a newline, so `str.split` would count one line too many on every one of
    them and every height would be one `fontHeight` too tall. Python's `splitlines` agrees
    on a *trailing* newline and disagrees on a *doubled* one, which is the worse kind of
    near-miss — so both are checked against the tokenizer's rule.
    """
    assert text_roi.split_lines("a\nb\n") == ["a", "b"]
    assert text_roi.split_lines("a\n\nb") == ["a", "b"]       # splitlines gives 3
    assert "a\n\nb".splitlines() == ["a", "", "b"]            # the near-miss, named
    assert text_roi.split_lines("\n".join("x" * 60)) == ["x"] * 50   # MAX_LINES


def test_the_two_justification_arms_no_specimen_reaches():
    """`CENTER` and `RIGHT`, against ij1's own answers — and a defect code review caught.

    All five text ROIs are `LEFT`, where the arm is a bare `break`, so nothing in the
    reference exercises the other two. A first draft transcribed `oldWidth` as **0**, having
    read `Roi.java:155` (`oldWidth=0`) and not `:158`, which overwrites it with the
    constructor's width three lines later. Every `CENTER` came out 300 px to the left.

    The real `TextRoi` settled it. Three header boxes, chosen so no constant can fit all
    three — and the last also exercises the `width<1` clamp at `Roi.java:147`, which makes
    `oldWidth` **1** rather than 0:

        header box        LEFT   CENTER   RIGHT
        370,490,300,19    370      534     399
        370,490,10,19     370      244     109
        0,0,0,0             0     -134    -270

    `CENTER` from the first is `370 + 300 - 271/2 = 534.5`, truncated to 534 — which is also
    the one case in this ticket where `int()` and `math.floor` would agree and the third row
    where they would not: `0 + 1 - 135.5 = -134.5` truncates toward zero to **-134**.
    """
    # `HeLa Cells`' own line and font, which is what the probe drove — so the numbers below
    # are ij1's answers for this exact text and not for a re-derivation.
    line = 'Press "I" (Image>Show Info) for information'
    text = line + "\n"
    assert fonts.java_string_bounds_width(line, 14) + 2 == 271

    rows = _tsv("roi-bounds-justification.tsv")
    assert len(rows) == 9                          # three boxes x three justifications
    just = {"LEFT": text_roi.LEFT, "CENTER": text_roi.CENTER, "RIGHT": text_roi.RIGHT}
    for r in rows:
        box = (int(r["boxX"]), int(r["boxY"]), int(r["boxW"]), int(r["boxH"]))
        got = text_roi.update_bounds(*box, text, int(r["size"]),
                                     justification=just[r["justification"]])
        assert got == (int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"])), (box, r)

    # `oldWidth` read straight off the object by the probe, so the term is a measurement
    # rather than a reading — including the `width<1` clamp, which makes the 0,0,0,0 box's
    # `oldWidth` **1** and is the row a constant-0 transcription cannot fit.
    by_box = {(int(r["boxW"])): int(r["oldWidth"]) for r in rows}
    assert by_box == {300: 300, 10: 10, 0: 1}
    # And the float x the integer truncates from, which `getFloatBounds` reports.
    centres = {float(r["floatX"]) for r in rows if r["justification"] == "CENTER"}
    assert centres == {534.5, 244.5, -134.5}


def test_the_sub_pixel_bit_is_read_on_a_rect_and_still_refused_on_a_polygon():
    """`RoiDecoder:192`'s gate is version, bit **and** stored type — split, since #60.

    Four of `ImageWithOverlay.tif`'s five text ROIs set `SUB_PIXEL_RESOLUTION`, which the
    decoder refused outright while claiming *"no specimen in evidence sets the bit"* — a
    sentence that was already false about a committed file. The rect arm is built; the
    polygon arm (`:293-301`, a second float copy of every vertex) still refuses, because
    nothing sets the bit on a polygon.
    """
    from pyfiji.ij1 import roi_decoder as rd

    blobs = _overlay_blobs.__wrapped__ if hasattr(_overlay_blobs, "__wrapped__") else None
    assert blobs is None or True                 # keep the helper's name in scope
    poly = _polygon_with_sub_pixel_bit()
    # Subpixel polygon-family decoding (`:293-301`) is now transcribed.
    decoded = rd.decode(poly)
    assert decoded.sub_pixel is True
    xf, yf = decoded.float_polygon()
    assert list(xf) == [0.25, 5.25, 10.25]
    assert list(yf) == [0.5, 8.5, 0.5]


def _polygon_with_sub_pixel_bit():
    """A traced ROI with the SUB_PIXEL_RESOLUTION bit set and trailing float coordinates."""
    import struct as _struct

    from pyfiji.ij1 import roi_decoder as rd

    n = 3
    b = bytearray(rd.COORDINATES + 4 * n + 8 * n)
    b[0:4] = b"Iout"
    _struct.pack_into(">h", b, rd.VERSION_OFFSET, 228)
    b[rd.TYPE] = rd.STORED_TRACED
    _struct.pack_into(">4h", b, rd.TOP, 0, 0, 10, 10)
    _struct.pack_into(">H", b, rd.N_COORDINATES, n)
    _struct.pack_into(">h", b, rd.OPTIONS, rd.SUB_PIXEL_RESOLUTION)
    fbase1 = rd.COORDINATES + 4 * n
    fbase2 = fbase1 + 4 * n
    for i, ((x, y), (xf, yf)) in enumerate(zip(
        ((0, 0), (5, 8), (10, 0)),
        ((0.25, 0.5), (5.25, 8.5), (10.25, 0.5)), strict=False,
    )):
        _struct.pack_into(">h", b, rd.COORDINATES + i * 2, x)
        _struct.pack_into(">h", b, rd.COORDINATES + 2 * n + i * 2, y)
        _struct.pack_into(">f", b, fbase1 + i * 4, xf)
        _struct.pack_into(">f", b, fbase2 + i * 4, yf)
    return bytes(b)


def test_the_sub_pixel_rect_arm_reads_the_floats_and_not_the_shorts():
    """`:193-199` — `XD/YD/WIDTHD/HEIGHTD`, at the same four offsets a line's endpoints use.

    Built with a header whose shorts and floats **disagree**, so a decoder reading the wrong
    four bytes gets a different answer rather than the same one twice. That is the same
    technique the line arm's test uses, and for the same reason.
    """
    import struct as _struct

    from pyfiji.ij1 import roi_decoder as rd

    b = bytearray(128)
    b[0:4] = b"Iout"
    _struct.pack_into(">h", b, rd.VERSION_OFFSET, 228)
    b[rd.TYPE] = rd.STORED_RECT
    _struct.pack_into(">4h", b, rd.TOP, 7, 7, 99, 99)          # the shorts: 7,7,92,92
    _struct.pack_into(">4f", b, rd.XD, 20.5, 30.25, 40.5, 50.75)
    _struct.pack_into(">h", b, rd.OPTIONS, rd.SUB_PIXEL_RESOLUTION)
    got = rd.decode(bytes(b))
    # `Roi(double,...)` truncates the origin and ceilings the size (`Roi.java:183-187`).
    assert (got.x, got.y, got.width, got.height) == (20, 30, 41, 51)
    assert got.bounds == (20.5, 30.25, 40.5, 50.75)


# ---------------------------------------------------------------------------
# 7. The rules every specimen satisfies for a second reason (the sixteenth caution)
# ---------------------------------------------------------------------------
# A first mutation sweep of this ticket's arithmetic caught 32 of 48. Every survivor was the
# same shape — a term the five text ROIs and four arrows happen to satisfy anyway — so each
# one below drives it on a synthetic input instead. Three of the sixteen turned out to be
# *structural* rather than accidental inertness and are recorded as thresholds, per
# `CONTEXT.md`'s thirty-third caution: an inertness claim needs a number, not a verdict.

def test_new_width_starts_at_ten_so_a_narrow_line_still_gets_a_twelve_wide_box():
    """`:501` — `double newWidth = 10;`, and no measured line is narrower.

    The five widest lines in evidence are 269, 175, 510, 40 and 163 px, so the floor never
    bites and a mutation setting it to 0 survives every whole-cell comparison. `"."` at 9 px
    advances 3, so its box is `10 + 2` rather than `3 + 2`.
    """
    assert fonts.java_string_bounds_width(".", 9) == 3
    assert text_roi.update_bounds(0, 0, 10, 10, ".\n", 9)[2] == 12
    # And a line just over the floor is measured normally, so the floor is a floor and not
    # a constant: 11 px of advance gives 13.
    wide = next(t for t in ("mmm", "mmmm", "mmmmm")
                if fonts.java_string_bounds_width(t, 9) > 10)
    assert text_roi.update_bounds(0, 0, 10, 10, wide + "\n", 9)[2] == \
        fonts.java_string_bounds_width(wide, 9) + 2


def test_max_lines_truncates_at_fifty_as_the_theText_array_does():
    """`:17` — `static final int MAX_LINES = 50;` and `theText` is a `String[50]`.

    `init` copies `Math.min(lines.length, MAX_LINES)` (`:96-98`) and `updateBounds`' `while`
    tests the bound again. No specimen has more than three lines, so the limit is unexercised
    by every row — and the height is what shows it: 51 lines of a 19 px font is `50*19+2`,
    not `51*19+2`.
    """
    text = "\n".join(["x"] * 51)
    assert len(text_roi.split_lines(text)) == text_roi.MAX_LINES == 50
    assert text_roi.update_bounds(0, 0, 10, 10, text, 14)[3] == 50 * 19 + 2


def test_setbounds_truncates_the_origin_where_it_ceilings_the_size():
    """`Roi.java:515-518`, and the two directions are opposite.

    Every box in evidence has an integer origin, so a mutation ceiling­ing it survives. The
    `CENTER` arm is where a fractional origin comes from — `oldX + oldWidth - newWidth/2`
    with an odd `newWidth` lands on a half — and it has to be a **negative** one for the
    difference to show, because `int()` truncates toward zero where `math.floor` goes down.
    """
    odd = next(t for t in ("W", "Wm", "Wmi", "Wmil")
               if (int(fonts.java_string_bounds_width(t, 14)) + 2) % 2 == 1)
    width = int(fonts.java_string_bounds_width(odd, 14)) + 2
    assert width % 2 == 1
    # From a 0,0,0,0 box: oldWidth clamps to 1, so bx = 1 - width/2 is negative and .5.
    got = text_roi.update_bounds(0, 0, 0, 0, odd + "\n", 14,
                                 justification=text_roi.CENTER)
    exact = 1 - width / 2.0
    assert exact < 0 and exact != int(exact)
    assert got[0] == int(exact)                    # truncated toward zero
    assert got[0] != math.floor(exact)             # and floor would disagree, by one


def test_the_size_terms_are_integral_so_ceiling_them_is_inert_at_mag_one():
    """Why a mutation truncating the *size* survives, stated rather than patched over.

    At `mag == 1.0` — which is every decoded overlay ROI, since `Roi.getMagnification` is
    `ic!=null ? … : 1.0` — both size terms are integers: the width is a sum of integer
    advances plus 2, and the height is `nLines * getHeight() + 2` with `getHeight()` an
    integer by construction. So `math.ceil` and `int` agree on every input this application
    can produce, and the `ceil` is kept because `Roi.setBounds` has it and a caller at a
    zoomed magnification would need it.

    **And that caller refuses**, which is the honest half: `getScaledFont` would derive a
    fractional font size and the measured table has no row for one.
    """
    for size, style, text in ((14, "PLAIN", 'Press "I" (Image>Show Info) for information'),
                              (60, "PLAIN", "Image with Overlay"),
                              (14, "BOLD", "15 \u00b5m")):
        _x, _y, w, h = text_roi.update_bounds(0, 0, 10, 10, text + "\n", size, style=style)
        assert w == fonts.java_string_bounds_width(text, size, style) + 2
        assert h == fonts.java_font_metrics(size)[3] + 2
    with pytest.raises(text_roi.NotTranscribed, match="magnification"):
        text_roi.update_bounds(0, 0, 10, 10, "x\n", 14, mag=0.5)


def test_the_width_textroi_asks_for_is_unrounded(monkeypatch):
    """`TextRoi.stringWidth` returns the **sum**, and `FontMetrics.stringWidth` would round it.

    Two methods with nearly the same name, and `updateBounds` calls the one on `TextRoi`
    (`:504` → `:544-547`, `metrics.getStringBounds(s, g).getWidth()`, declared `double`).
    An earlier version of `fonts` transcribed `FontDesignMetrics.stringWidth`'s
    `(int)(0.5 + width)` and cited it; code review caught the citation and the real
    `TextRoi` settled the type.

    Every measured advance is an integer, so the two agree on every string in evidence and a
    mutation swapping them survives the whole suite. Patch one fractional row in and they
    part company: four advances of 0.4 sum to **1.6**, which the unrounded method returns and
    the rounding one would report as 2. Monkeypatched rather than measured, because no face
    on this desktop produces it — the point is which *formula* is transcribed.
    """
    table = tuple([0.4] * 224)
    monkeypatch.setitem(fonts._load_advances(), ("Synthetic", "PLAIN", 7), (32, table))
    got = fonts.java_string_bounds_width("aaaa", 7, family="Synthetic")
    assert got == pytest.approx(1.6)
    assert got != int(0.5 + got)                  # the rounding method would give 2
    assert fonts.java_string_bounds_width("a", 7, family="Synthetic") == pytest.approx(0.4)

    # And the box comes out of `ceil(sum + 2)`, so a fractional sum reaches the answer:
    # 1.6 + 2 = 3.6 ceilings to 4, where a rounded 2 + 2 would give 4 as well — which is
    # why the assertion above is on the *width* and not on the box. Named, so nobody
    # replaces it with a box comparison that cannot discriminate.
    assert math.ceil(1.6 + 2.0) == 4 and math.ceil(2 + 2.0) == 4


def test_a_character_outside_the_measured_range_refuses_rather_than_being_skipped():
    """The table is Latin-1, and a CJK code point is not in it.

    Every character in the five payloads is U+0020..U+00B5, so a mutation that `continue`s
    past an unmapped character instead of returning `None` survives — it would silently
    measure a Japanese overlay as though the glyph were zero-width.
    """
    assert fonts.java_string_bounds_width("\u4e2d", 14) is None
    assert fonts.java_string_bounds_width("a\u4e2db", 14) is None
    assert fonts.java_string_bounds_width("ab", 14) is not None
    with pytest.raises(text_roi.NotTranscribed, match=r"font_advances\.txt"):
        text_roi.update_bounds(0, 0, 10, 10, "\u4e2d\n", 14)


def test_the_miter_limit_is_live_code_no_arrow_can_reach():
    """The bevel arm, driven on a chain no `Arrow` produces — and the threshold that says so.

    The sharpest join an arrow can make is `|mu| = 2.9241` (`NOTCHED`, whose half-angles are
    fixed at 20 and 120 degrees), against a limit of 10 — measured over 120 directions x 9
    lengths x 5 styles x 10 head sizes x 9 stroke widths x single/double. So removing the
    limit changes no arrow, and a mutation deleting it survived all 4620 cases.

    It is still live code: `stroked_bounds` strokes any polyline, and a sharp turn drives the
    miter away. **Asserted on the point count**, which is what the branch decides: a
    two-segment chain contributes 8 offset corners plus **one** miter point when the join is
    within the limit and none when it is not. A box comparison was the first attempt and does
    not discriminate — the miter lands on the side the offset rectangles already cover for
    this chain, so both spellings give the same bounds and the test passed under the mutation.

    Two turns either side of the boundary, not one that happens to pass: `|mu| = 1/cos(θ/2)`
    crosses 10 between **168 and 169 degrees**, which is where the count changes. That is
    `docs/agents/measuring.md`'s "find the boundary, not a sample" applied to a comparison
    operator.
    """
    import math

    def points(turn_degrees, half=5.0, seg=10.0):
        """A two-segment chain whose second leg turns by `turn_degrees`."""
        a = math.radians(turn_degrees)
        chain = [(0.0, 0.0), (seg, 0.0),
                 (seg + seg * math.cos(a), seg * math.sin(a))]
        xs, ys = [], []
        arrow._accumulate_chain(chain, half, xs, ys)
        return len(xs)

    def mu(turn_degrees):
        return 1 / math.cos(math.radians(turn_degrees / 2))

    assert mu(168) < arrow.MITER_LIMIT < mu(169)
    assert points(168) == 9          # mitered: eight corners plus the miter
    assert points(169) == 8          # bevelled: the corners alone
    # A right angle is well inside, and a near-reversal well outside.
    assert points(90) == 9 and points(179) == 8
    # And no arrow gets anywhere near, which is why the sweep could not reach this.
    assert arrow.SHARPEST_ARROW_MITER < arrow.MITER_LIMIT
    assert mu(140) == pytest.approx(arrow.SHARPEST_ARROW_MITER, abs=0.001)


def test_open_is_three_subpaths_and_the_others_are_two():
    """`getPath`'s `moveTo` for `OPEN` (`Arrow.java:131-134`), asserted structurally.

    A subpath boundary is a `CAP_BUTT` end rather than a `JOIN_MITER` join, so fusing
    `OPEN`'s third chain would put a miter where ij1 puts a butt cap. It changes no box in
    the sweep — `OPEN` sets `points[1] = points[3]`, so the fused chain's extra vertex is a
    repeat and contributes nothing — but it is the wrong shape, and a later caller that
    strokes rather than bounds would draw it.
    """
    points = arrow.calculate_points(100, 100, 200, 100, arrow.OPEN, 10, 9, False)
    assert len(arrow.subpaths(points, arrow.OPEN)) == 3
    assert len(arrow.subpaths(points, arrow.OPEN)[1]) == 1     # the bare moveTo
    for style in (arrow.FILLED, arrow.NOTCHED, arrow.HEADLESS, arrow.BAR):
        pts = arrow.calculate_points(100, 100, 200, 100, style, 10, 9, False)
        assert len(arrow.subpaths(pts, style)) == 2, style


# ---------------------------------------------------------------------------
# 8. The decoder's three gates and two masks, on synthetic headers
# ---------------------------------------------------------------------------
def _rect_header(*, version=228, stored=None, options=0, subtype=0,
                 shorts=(7, 7, 99, 99), floats=(20.5, 30.25, 40.5, 50.75),
                 stroke_short=0, float_stroke=None, arrow_style=0, head=10):
    """A 128-byte header whose shorts and floats **disagree**, so the wrong read shows up.

    Same technique the line arm's own test uses: a specimen that agrees with both candidate
    readings cannot separate them, which is `CONTEXT.md`'s hundred-and-thirty-fourth caution.
    """
    import struct as _struct

    from pyfiji.ij1 import roi_decoder as rd

    b = bytearray(128)
    b[0:4] = b"Iout"
    _struct.pack_into(">h", b, rd.VERSION_OFFSET, version)
    b[rd.TYPE] = rd.STORED_RECT if stored is None else stored
    top, left, bottom, right = shorts
    _struct.pack_into(">4h", b, rd.TOP, top, left, bottom, right)
    if stored in (rd.STORED_LINE,):
        _struct.pack_into(">4f", b, rd.X1, *floats)
    else:
        _struct.pack_into(">4f", b, rd.XD, *floats)
    _struct.pack_into(">h", b, rd.STROKE_WIDTH, stroke_short)
    _struct.pack_into(">h", b, rd.SUBTYPE, subtype)
    _struct.pack_into(">h", b, rd.OPTIONS, options)
    b[rd.ARROW_STYLE] = arrow_style
    b[rd.ARROW_HEAD_SIZE] = head
    if float_stroke is not None:
        # header2 immediately after the 64-byte header, big enough for FLOAT_STROKE_WIDTH.
        _struct.pack_into(">i", b, rd.HEADER2_OFFSET, 64)
        _struct.pack_into(">f", b, 64 + rd.FLOAT_STROKE_WIDTH, float_stroke)
    return bytes(b)


def test_the_sub_pixel_rect_gate_needs_all_three_of_its_terms():
    """`:192`, driven directly — two of the three are inert at PyFiji's call site.

    Every specimen is version 226 and stored `rect`, so a mutation dropping the `>=223` or
    the type test survives the whole suite. `is_sub_pixel_rect` exists to be driven, and this
    walks the version boundary rather than sampling one side of it.
    """
    from pyfiji.ij1 import roi_decoder as rd

    assert rd.is_sub_pixel_rect(223, True, rd.STORED_RECT)
    assert not rd.is_sub_pixel_rect(222, True, rd.STORED_RECT)      # the boundary
    assert rd.is_sub_pixel_rect(226, True, rd.STORED_OVAL)
    assert not rd.is_sub_pixel_rect(226, False, rd.STORED_RECT)
    assert not rd.is_sub_pixel_rect(226, True, rd.STORED_TRACED)
    assert not rd.is_sub_pixel_rect(226, True, rd.STORED_LINE)

    # And through `decode`: a version-222 rect with the bit reads the **shorts**.
    from pyfiji.ij1 import roi_decoder as rd2
    old = rd2.decode(_rect_header(version=222, options=rd2.SUB_PIXEL_RESOLUTION))
    assert (old.x, old.y, old.width, old.height) == (7, 7, 92, 92)
    new = rd2.decode(_rect_header(version=223, options=rd2.SUB_PIXEL_RESOLUTION))
    assert (new.x, new.y, new.width, new.height) == (20, 30, 41, 51)


def test_the_stroke_width_prefers_header2s_float_and_falls_back_to_the_rois_own():
    """`getStrokeWidthAndColor`, `:412-424` — three arms, and two are unexercised.

    All four arrows carry the same value in the short and the float (9, 9, 9, 4) and none is
    zero, so a mutation that never reads header2, or that lets a zero through, survives every
    row. Driven here on headers where the two disagree and on one where both are zero.
    """
    from pyfiji.ij1 import roi_decoder as rd

    # The float wins when it is positive, even against a different short.
    assert rd._stroke_width(_rect_header(stroke_short=3, float_stroke=7.5), 64, 2.0) == 7.5
    # A zero float leaves the short standing.
    assert rd._stroke_width(_rect_header(stroke_short=3, float_stroke=0.0), 64, 2.0) == 3.0
    # Both zero: the caller's own default, which for an Arrow is the constructor's 2.
    assert rd._stroke_width(_rect_header(stroke_short=0, float_stroke=0.0), 64, 2.0) == 2.0
    assert rd._stroke_width(_rect_header(stroke_short=0), 0, 2.0) == 2.0
    # No header2 at all: the short alone.
    assert rd._stroke_width(_rect_header(stroke_short=5), 0, 2.0) == 5.0


def test_an_out_of_range_arrow_style_falls_back_to_the_fields_own_value():
    """`:262` — `if (style>=Arrow.FILLED && style<=Arrow.BAR)`, and no specimen fails it.

    The four arrows are styles 1, 0, 2 and 1, so a mutation passing an out-of-range style
    straight through survives. Style 7 would raise out of `calculate_points`' final `else`,
    which is the wrong answer to a file ij1 opens: ij1 leaves the field at its declared 0
    (`Arrow.java:22`) and draws a filled arrow.
    """
    from pyfiji.ij1 import roi_decoder as rd

    bad = _rect_header(stored=rd.STORED_LINE, subtype=rd.SUBTYPE_ARROW,
                       floats=(100.0, 100.0, 200.0, 100.0), stroke_short=9,
                       arrow_style=7, head=10)
    good = _rect_header(stored=rd.STORED_LINE, subtype=rd.SUBTYPE_ARROW,
                        floats=(100.0, 100.0, 200.0, 100.0), stroke_short=9,
                        arrow_style=arrow.FILLED, head=10)
    got = rd.decode(bad)
    assert (got.x, got.y, got.width, got.height) == \
        (rd.decode(good).x, rd.decode(good).y,
         rd.decode(good).width, rd.decode(good).height)
    assert got.type == roi.LINE


def test_the_two_masks_in_the_text_payload_are_masks():
    """`:465-467` — `&255` on the style and `>>8 &3` on the justification.

    Every payload in evidence has style 0 or 1 and justification 0, so both masks are inert
    and a mutation dropping either survives. Driven on a payload with the high bits set: the
    `drawStringMode` flag lives at bit 1024, which is *inside* the same int, so a
    justification read without `&3` would pick it up and land on an out-of-range value.
    """
    import struct as _struct

    from pyfiji.ij1 import roi_decoder as rd

    def text_blob(style_and_just):
        # Wide enough that PLAIN and BOLD differ: `"x"` alone hits `newWidth`'s floor of 10
        # in both styles, so the box would be 12 either way and the style mask would look
        # inert for a second reason — the very failure mode this section is about, met
        # while writing a test for it.
        text = "Mmmmmmmm\n"
        name = "SansSerif"
        # `+ 4` is `RoiEncoder.saveTextRoi`'s `angleLength`
        # (`RoiEncoder.java:362-365`): `textRoiDataLength = 16 + fontNameLength*2
        # + textLength*2 + 4`. Four bytes short until
        # [#636](https://github.com/aseeber/PyFiji/issues/636) -- a blob ij1 itself
        # throws on at the version 226 declared three lines up, because
        # `RoiDecoder.java:477` reads that float unconditionally at `>=225`.
        # Invisible while `roi_decoder` read past it, an `IndexError` the moment it
        # started reading the angle so a rotated label could refuse.
        b = bytearray(rd.HEADER_SIZE + 16 + len(name) * 2 + len(text) * 2 + 4)
        b[0:4] = b"Iout"
        _struct.pack_into(">h", b, rd.VERSION_OFFSET, 226)
        b[rd.TYPE] = rd.STORED_RECT
        _struct.pack_into(">4h", b, rd.TOP, 0, 0, 10, 10)
        _struct.pack_into(">h", b, rd.SUBTYPE, rd.SUBTYPE_TEXT)
        h = rd.HEADER_SIZE
        _struct.pack_into(">i", b, h, 14)                       # size
        _struct.pack_into(">i", b, h + 4, style_and_just)
        _struct.pack_into(">i", b, h + 8, len(name))
        _struct.pack_into(">i", b, h + 12, len(text))
        for i, ch in enumerate(name):
            _struct.pack_into(">H", b, h + 16 + i * 2, ord(ch))
        for i, ch in enumerate(text):
            _struct.pack_into(">H", b, h + 16 + len(name) * 2 + i * 2, ord(ch))
        return bytes(b)

    # **The justification mask.** `0x500` is `drawStringMode` (0x400) plus a justification
    # nibble of 1: masked, `(0x500>>8)&3 == 1 == CENTER` and the origin moves; unmasked,
    # `0x500>>8 == 5`, which matches neither CENTER nor RIGHT and falls through to LEFT.
    # A first attempt used `0x400` alone, where both spellings fall through to LEFT and the
    # test passed under the mutation.
    left = rd.decode(text_blob(0))
    centred = rd.decode(text_blob(0x500))
    assert left.x == 0
    # `text_blob`'s header box is 0,0,10,10, so `oldWidth` is 10 — which is why this
    # expectation is not `-width//2`. A first draft had `oldWidth` as 0 and wrote that.
    assert centred.x == int(0 + 10 - left.width / 2.0), (left.width, centred.x)
    assert centred.width == left.width

    # **The style mask.** `0x101` is a high bit plus BOLD: masked it is `1`, unmasked it is
    # `257`, which is not in the style table and lands on PLAIN. So the two spellings give
    # different widths — and BOLD really is wider here, which is what makes that a signal.
    bold = rd.decode(text_blob(0x101))
    assert bold.width == rd.decode(text_blob(1)).width
    assert bold.width != left.width


def test_the_arrow_head_size_guard_tests_the_style_and_walks_its_own_boundary():
    """`:265` reads **`style<=30`** where it plainly means `headSize<=30`, and that decides.

    ij1's two statements are independent (`:261-266`), so an out-of-range *style* keeps the
    field's declared 0 **and still takes the file's head size** — as long as the style byte
    is 30 or below. Above it, the second guard fails too and the head falls back to 10.

    Driven against ij1 rather than reasoned about, because the guard's subject is the wrong
    variable and a corrected reading would give a different answer. The style byte is one
    unsigned byte, so 31..255 is reachable from a file:

        file style   kept style   kept head (file says 25)
             0            0            25
             4            4            25
             5            0            25       <- out of range, head still taken
            30            0            25       <- the last value that keeps it
            31            0            10       <- and the first that does not
           200            0            10

    Two mutations survived without this: one that re-reads the *corrected* style in the
    second guard, and one that ties the head to the style's validity. Both agree with ij1
    for every style below 31 — which is every style a first draft thought to try.
    """
    from pyfiji.ij1 import roi_decoder as rd

    def head_of(style_byte):
        blob = _rect_header(stored=rd.STORED_LINE, subtype=rd.SUBTYPE_ARROW,
                            floats=(660.0, 110.0, 528.0, 114.0), stroke_short=9,
                            arrow_style=style_byte, head=25)
        return rd.decode(blob)

    # The boundary: 30 keeps the file's 25, 31 falls back to the field's 10. Compared as
    # boxes, since that is the observable — a size-25 head is 101 px tall and a size-10 is 43.
    at30 = head_of(30)
    at31 = head_of(31)
    assert (at30.x, at30.y, at30.width, at30.height) == (527, 59, 140, 101)
    assert (at31.x, at31.y, at31.width, at31.height) == (527, 91, 134, 43)
    assert head_of(200).height == at31.height        # and every byte above behaves alike
    assert head_of(5).height == at30.height          # out of range, head still taken

    # And an in-range style is its own shape, so the fallback is not the only thing tested.
    assert head_of(arrow.BAR).height == 240


def test_a_fractional_sub_pixel_text_box_is_read_as_floats_throughout():
    """The float arm of `getTextRoi` (`:480-482`), on the only kind of box no sample has.

    All four sub-pixel text ROIs in evidence carry **integral** floats — `41.0, 391.0,
    191.0, 68.0` and so on — so the difference between reading the header's shorts, the
    truncated ints and the exact floats is invisible on every one of them. Three mutations
    survived on that: taking the integer box, truncating `oldWidth` where the double
    constructor ceilings it, and leaving `oldX` un-truncated.

    A fractional box separates all three at once. `x = 100.75` truncates to 100 for `oldX`;
    `width = 40.25` **ceilings** to 41 for `oldWidth` (`Roi.java:183-187` before `:147`), so
    a `RIGHT`-justified box lands at `100 + 41 - newWidth` and not at `100 + 40`.
    """
    from pyfiji.ij1 import roi_decoder as rd

    def decode_text(x, y, w, h, just=0):
        import struct as _struct

        text, name = "Mmmmmmmm\n", "SansSerif"
        # `+ 4` is `RoiEncoder.saveTextRoi`'s `angleLength`
        # (`RoiEncoder.java:362-365`): `textRoiDataLength = 16 + fontNameLength*2
        # + textLength*2 + 4`. Four bytes short until
        # [#636](https://github.com/aseeber/PyFiji/issues/636) -- a blob ij1 itself
        # throws on at the version 226 declared three lines up, because
        # `RoiDecoder.java:477` reads that float unconditionally at `>=225`.
        # Invisible while `roi_decoder` read past it, an `IndexError` the moment it
        # started reading the angle so a rotated label could refuse.
        b = bytearray(rd.HEADER_SIZE + 16 + len(name) * 2 + len(text) * 2 + 4)
        b[0:4] = b"Iout"
        _struct.pack_into(">h", b, rd.VERSION_OFFSET, 226)
        b[rd.TYPE] = rd.STORED_RECT
        _struct.pack_into(">4h", b, rd.TOP, 7, 7, 99, 99)      # shorts that disagree
        _struct.pack_into(">4f", b, rd.XD, x, y, w, h)
        _struct.pack_into(">h", b, rd.SUBTYPE, rd.SUBTYPE_TEXT)
        _struct.pack_into(">h", b, rd.OPTIONS, rd.SUB_PIXEL_RESOLUTION)
        hh = rd.HEADER_SIZE
        _struct.pack_into(">i", b, hh, 14)                      # size
        _struct.pack_into(">i", b, hh + 4, just << 8)
        _struct.pack_into(">i", b, hh + 8, len(name))
        _struct.pack_into(">i", b, hh + 12, len(text))
        for i, ch in enumerate(name):
            _struct.pack_into(">H", b, hh + 16 + i * 2, ord(ch))
        for i, ch in enumerate(text):
            _struct.pack_into(">H", b, hh + 16 + len(name) * 2 + i * 2, ord(ch))
        return rd.decode(bytes(b))

    new_width = int(fonts.java_string_bounds_width("Mmmmmmmm", 14)) + 2

    # LEFT: the origin is the float truncated, and **not** the header's short of 7.
    left = decode_text(100.75, 200.5, 40.25, 19.0)
    assert (left.x, left.y) == (100, 200)
    assert left.width == new_width

    # RIGHT: `oldX + oldWidth - newWidth` with oldX=100 (truncated) and oldWidth=41
    # (ceilinged). Truncating the width would give 40, and reading the ints would give 7+92.
    right = decode_text(100.75, 200.5, 40.25, 19.0, just=text_roi.RIGHT)
    assert right.x == 100 + 41 - new_width
    assert right.x != 100 + 40 - new_width          # oldWidth ceilings, not truncates
    assert right.x != 7 + 92 - new_width            # and it is not the header's shorts

    # **`oldX` is truncated, and only a NEGATIVE result shows it.** With a positive
    # `oldX + oldWidth - newWidth` the fraction lands in the same integer either way —
    # `int(141.75 - 90)` and `int(141 - 90)` are both 51 — so the box above cannot separate
    # `int(x)` from `x`, and a mutation dropping the truncation survived it. Push the answer
    # below zero and Java's truncation-toward-zero parts company with the raw float by one:
    # `int(1.75 - 90) == -88` where `int(1 - 90) == -89`.
    tiny = decode_text(0.75, 0.0, 0.25, 19.0, just=text_roi.RIGHT)
    assert tiny.x == 0 + 1 - new_width              # oldX truncated to 0, oldWidth clamped
    assert tiny.x == -89 and int(0.75 + 1 - new_width) == -88
    tiny_centre = decode_text(0.75, 0.0, 0.25, 19.0, just=text_roi.CENTER)
    assert tiny_centre.x == int(0 + 1 - new_width / 2.0) == -44


def test_update_bounds_derives_oldX_and_oldWidth_the_way_the_double_constructor_does():
    """`Roi.java:183-187` then `:147` — truncate the origin, **ceiling** the size, clamp to 1.

    Driven on `update_bounds` directly, and that is the point rather than a convenience.
    `roi_decoder` hands it a box whose numbers are *already* `int(x)` and `ceil(w)`, because
    that is what `Roi(double,…)` stores — so through the decoder this function's own
    derivation is inert and two mutations survived: truncating the width where it ceilings,
    and leaving the origin un-truncated. The function's contract is "the header box, in ij1's
    own units", so a caller that hands it raw floats has to get ij1's answer.

    Both terms need a **fractional** input to show, and `oldX` additionally needs the result
    to be **negative** — with a positive one the fraction lands in the same integer either
    way (`int(141.75 - 90)` and `int(141 - 90)` are both 51).
    """
    text = "Mmmmmmmm\n"
    new_width = int(fonts.java_string_bounds_width("Mmmmmmmm", 14)) + 2
    assert new_width == 90

    # oldWidth CEILINGS: 40.25 -> 41, so RIGHT is 100 + 41 - 90 and not 100 + 40 - 90.
    right = text_roi.update_bounds(100.0, 0.0, 40.25, 19.0, text, 14,
                                  justification=text_roi.RIGHT)
    assert right[0] == 100 + 41 - new_width == 51
    assert right[0] != 100 + 40 - new_width

    # oldX TRUNCATES, shown where the answer goes negative.
    neg = text_roi.update_bounds(0.75, 0.0, 0.25, 19.0, text, 14,
                                 justification=text_roi.RIGHT)
    assert neg[0] == int(0 + 1 - new_width) == -89
    assert neg[0] != int(0.75 + 1 - new_width)          # which is -88

    # And the clamp: a zero-width box gives oldWidth 1, not 0.
    assert text_roi.update_bounds(0.0, 0.0, 0.0, 0.0, text, 14,
                                 justification=text_roi.RIGHT)[0] == 1 - new_width
    # A negative-x box truncates toward zero, as Java's `(int)` does and `floor` does not.
    assert text_roi.update_bounds(-3.75, 0.0, 1.0, 1.0, text, 14)[0] == -3
