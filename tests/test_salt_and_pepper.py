"""PyFiji's `ij.plugin.filter.SaltAndPepper` row against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/salt-and-pepper-reference.tsv` — 185 rows measured by
`tools/salt_and_pepper_reference.js`, which drives `ij.plugin.filter.SaltAndPepper`,
`java.util.Random.nextInt(int)` underneath it and `IJ.setupDialog` beside it, under the
bundled JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/salt-and-pepper-rows.md`
([#432](https://github.com/aseeber/PyFiji/issues/432)).

Three tiers, failing differently on purpose, the arrangement `test_filters.py` repeated from
`test_shadows.py`:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it, run as experiments on the committed table: break the rule, count the cells
  that move. Five mutants, and the cheapest of them moves **twenty cells out of 1,110**,
  which is what a table of ordinary bounds would have called a passing transcription.
- **The named absences** — the modal dialog no headless oracle can reach, and the refusal
  `add` can never hand to `rand`.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import salt_and_pepper_survey as sps                                  # noqa: E402

from pyfiji.ij1 import executer, image_plus, java_random              # noqa: E402
from pyfiji.ij1 import plugin_filter, salt_and_pepper                 # noqa: E402
from pyfiji.ij1.image_processor import Plane                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                       # noqa: E402

REF = sps.read_reference()
ENV = sps.read_env()
GROUPS = sorted({r["group"] for r in REF})

_TYPE = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
         24: image_plus.COLOR_RGB}


def _plane(name):
    return Plane(sps.build(name), _TYPE[sps.SPECIMENS[name][0]])


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text."""
    out = []
    for row in rows:
        ours = sps.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                 f"/{row['state']}/{row['roi']}")
        for column in sps.RESULT_COLUMNS:
            same = (sps.note_agrees(row[column], ours[column]) if column == "note"
                    else row[column] == ours[column])
            if not same:
                out.append(f"{where} {column}: ij1 {row[column]!r} "
                           f"!= PyFiji {ours[column]!r}")
    return out


def _cells_moved(mutant_name, mutant, rows=None):
    """How many cells of the committed table move with one method replaced.

    The experiments' only mechanism, and they run through `salt_and_pepper_survey.pyfiji_row`
    exactly as the honest comparison does — so what a breach changes is a property of *this*
    transcription and not of a second one written to demonstrate the point.
    """
    rows = REF if rows is None else rows
    owner = (java_random.Random if mutant_name.startswith("next")
             else salt_and_pepper.SaltAndPepper)
    before = getattr(owner, mutant_name)
    setattr(owner, mutant_name, mutant)
    try:
        return len(_divergences(rows))
    finally:
        setattr(owner, mutant_name, before)


# ---------------------------------------------------------------------------
# 1. Against the committed reference
# ---------------------------------------------------------------------------

def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The join, asserted before any answer is compared against any other answer.

    Both languages build the specimens from `SPECIMENS`, and nothing is committed but the
    *answers*. So an edit to a fill would re-baseline the table silently — every row still
    internally consistent and every one about a different image. `in_md5` is what makes that
    a red digest instead.
    """
    for name in sps.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in REF if r["specimen"] == name}
        assert want, f"{name} is in the recipe and in no reference row"
        assert want == {sps.digest(sps.build(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over `RESULT_COLUMNS` of every row in it.

    Driven through `salt_and_pepper_survey.pyfiji_row`, which is also what `--compare` uses —
    two spellings of *"what PyFiji answers"* is how a survey and a suite drift, and a drift
    here would read as ij1 having changed its mind.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows
    assert _divergences(rows) == []


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the population is pinned as well as the answers: the row count, the per-group counts,
    and the lists whose *membership* is load-bearing rather than incidental.
    """
    assert len(REF) == 185
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {
        # fourteen bounds x five seeds, plus the two bounds nextInt refuses
        "nextint": 72,
        # four bounds x 300,000 draws, recorded as an end state and a sum
        "bulk": 4,
        # seven (min, max) pairs x two seeds
        "rand": 14,
        # nine 8-bit specimens x six fractions
        "add": 54,
        # three specimens x four rectangles
        "roi": 12,
        # two spellings of an argument this class ignores x nine specimens
        "row": 18,
        # the same two arguments x three image shapes
        "setup": 6,
        # the three pixel types `(byte[])ip.getPixels()` refuses
        "type": 3,
        # two specimens, each run twice through the shipped field initialiser
        "unseeded": 2,
    }
    assert set(sps.SPECIMEN_ORDER) == set(sps.SPECIMENS)
    # **The bounds whose membership is the experiment.** `1073741825` is the only bound in
    # the table at which `nextInt`'s retry loop fires often enough for sixteen draws to see
    # it, and `2147483647` is the control that says a non-power-of-two bound does not imply a
    # reachable loop. Dropping either leaves the table the same size and stops it testing a
    # branch — see `test_a_table_of_ordinary_bounds_would_have_passed_a_transcription_...`.
    assert {1073741824, 1073741825, 1610612736, 2147483647} <= set(sps.BOUNDS)
    assert {1, 2, 16, 256, 1024} <= set(sps.BOUNDS), "the power-of-two arm"
    assert {3, 5, 24, 255, 1000} <= set(sps.BOUNDS), "the modulo arm"
    # And the three shapes the class's own arithmetic turns on: 40 pixels exactly, fewer, and
    # an odd `n`. A table without them is a table that cannot see `n/2`.
    assert sps.SPECIMENS["small8"][1] * sps.SPECIMENS["small8"][2] == 40
    assert sps.SPECIMENS["under8"][1] * sps.SPECIMENS["under8"][2] == 32
    assert int(0.05 * sps.SPECIMENS["odd8"][2] * sps.SPECIMENS["odd8"][1]) % 2 == 1
    # The three non-8-bit specimens, which exist for the `type` group and nowhere else.
    assert {sps.SPECIMENS[n][0] for n in sps.TYPE_SPECIMENS} == {16, 32, 24}


def test_the_reference_header_is_the_columns_the_survey_names():
    """`COLUMNS` and the committed header, in order — the other half of the shape check."""
    with sps.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = fh.readline().rstrip("\n").split("\t")
    assert tuple(header) == sps.COLUMNS
    assert set(sps.RESULT_COLUMNS) < set(sps.COLUMNS)
    # `rng` is this table's addition over `filters-reference.tsv`'s sixteen columns, and it
    # is in the **diffed** set rather than in the shape set. It has to be: a pixel written
    # twice is invisible in `out_md5` and a rejected draw is invisible in every value, and
    # both of them move the generator. `tools/salt_and_pepper_survey.py`'s module docstring.
    assert "rng" in sps.RESULT_COLUMNS
    assert "seed" in sps.COLUMNS and "seed" not in sps.RESULT_COLUMNS


def test_the_run_that_produced_the_reference_measured_ij1_and_not_this_machine():
    """The env table, which is the reference's own account of the JVM it was taken in.

    `prefs.loaded` is #89's rule: resolving some ij1 classes loads this machine's
    `IJ_Prefs.txt`, and a reference taken that way is about the machine.

    **`rows.threw` is not zero here and that is the point.** Nine rows of this table are
    refusals ij1 makes — six `IllegalArgumentException`s from `nextInt`, three
    `ClassCastException`s from `add` — so the check a driver can make is not *"nothing
    threw"* but *"nothing threw outside the groups whose finding is a refusal"*, which is
    `salt_and_pepper_survey.EXPECTED_THREW_GROUPS` and what `--measure` asserts.
    """
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.ijPrefsSizeBefore"] == ENV["prefs.ijPrefsSizeAfter"] == "0"
    assert ENV["ij.instance"] == "null"
    assert ENV["macro.options"] == sps.MACRO_OPTIONS
    assert ENV["rows"] == "185" and ENV["rows.ok"] == "176" and ENV["rows.threw"] == "9"
    assert ENV["row.seed"] == str(sps.ROW_SEED)
    assert ENV["bulk.draws"] == str(sps.BULK_DRAWS)
    assert ENV["draws"] == str(sps.DRAWS)
    threw = [r for r in REF if r["outcome"] == "THREW"]
    assert len(threw) == 9
    assert {r["group"] for r in threw} == set(sps.EXPECTED_THREW_GROUPS)


def test_setup_returns_sixty_seven_on_every_row_and_never_refuses():
    """`DOES_8G+DOES_8C+SUPPORTS_MASKING`, and this class has no refusal of its own.

    **67**, where `Filters`' six rows are 93 and `Process ▸ Shadows`' nine are 95. The number
    is the whole of `setup`, and what it says is that this row takes *one* pixel type where
    they take five and four — the 8-bit `ByteProcessor`, with or without a colour model.
    `add`'s cast at `:27` is why, and the `type` group is what the declaration is worth.
    """
    assert (plugin_filter.DOES_8G + plugin_filter.DOES_8C
            + plugin_filter.SUPPORTS_MASKING) == 67
    rows = [r for r in REF if r["group"] == "setup"]
    assert {r["value"] for r in rows} == {"67"}
    # And the two argument spellings give one answer, because `setup` never looks at `arg`.
    assert {r["arg"] for r in rows} == {"empty", "notanarg"}
    assert "self.arg" not in pathlib.Path(salt_and_pepper.__file__).read_text(
        encoding="utf-8"), "this class stores neither of setup's parameters"


def test_a_selection_under_forty_pixels_is_a_click_that_changes_nothing():
    """`n = (int)(0.05*w*h)` and `for (i=0; i<n/2; i++)` — two truncations, one threshold.

    `n` has to reach **2** before `n/2` reaches 1, so `w*h` has to reach 40. `small8` is
    exactly 40 and writes two pixels; `under8` is 32 and `tiny8` is 15 and both come back
    byte-identical — **and leave the generator where they found it**, which is the cell no
    picture could carry: `rng` on those two rows is a fresh `Random(1234)` with no draw
    taken.
    """
    rows = {r["specimen"]: r for r in REF if r["group"] == "add" and r["arg"] == "0.05"}
    assert rows["small8"]["value"] == "salt=1|pepper=1|changed=2"
    assert rows["under8"]["value"] == "salt=0|pepper=0|changed=0"
    assert rows["tiny8"]["value"] == "salt=0|pepper=0|changed=0"
    untouched = f"{java_random.raw_state(java_random.Random(sps.ROW_SEED)):012x}"
    assert rows["under8"]["rng"] == rows["tiny8"]["rng"] == untouched
    assert rows["under8"]["out_md5"] == sps.digest(sps.build("under8"))
    assert rows["tiny8"]["out_md5"] == sps.digest(sps.build("tiny8"))
    # Derived from the same two truncations rather than asserted as a number: 39 pixels is
    # the largest selection this row ignores and 40 the smallest it writes to.
    assert int(0.05 * 39) // 2 == 0 and int(0.05 * 40) // 2 == 1


def test_four_specimens_of_four_shapes_leave_the_generator_in_one_place():
    """The `rng` column and `out_md5` are independent, and this is what that looks like.

    `odd8` (7x10), `small8` (5x8), `thin8` (1x64) and `wide8` (64x1) all take **one** turn of
    the loop, which is four draws — so all four end at the same 48-bit state while no two of
    them have the same pixels. The state is a function of the draw *count*; the image is a
    function of the draws' *order* and their *bounds*. A table with only one of the two
    columns would grade half of this class.
    """
    rows = {r["specimen"]: r for r in REF if r["group"] == "add" and r["arg"] == "0.05"}
    one_turn = ("odd8", "small8", "thin8", "wide8")
    assert len({rows[n]["rng"] for n in one_turn}) == 1
    assert len({rows[n]["out_md5"] for n in one_turn}) == len(one_turn)
    # And the state is four steps from the seed, which is `rand` twice for the 255 and twice
    # for the 0 — `SaltAndPepper.java:35-40`.
    walk = java_random.Random(sps.ROW_SEED)
    for _ in range(4):
        walk.next(31)
    assert rows["odd8"]["rng"] == f"{java_random.raw_state(walk):012x}"


def test_a_coordinate_can_come_up_twice_and_only_the_generator_can_tell():
    """Nothing excludes a pixel already written, so `changed` falls short of `2*(n/2)`.

    `big8` is 1200 pixels, `n` is 60 and the loop takes 30 turns — sixty writes — and the
    committed cell says **56** pixels differ. The four missing ones are collisions or writes
    onto a pixel that was already the value written, and the image cannot tell those apart
    from having drawn fewer. `rng` can: it is 120 steps from the seed on that row whatever
    the pixels did.
    """
    row = next(r for r in REF
               if r["group"] == "add" and r["specimen"] == "big8" and r["arg"] == "0.05")
    n = int(0.05 * 40 * 30)
    assert n == 60 and n // 2 == 30
    assert row["value"] == "salt=30|pepper=28|changed=56"
    walk = java_random.Random(sps.ROW_SEED)
    for _ in range(4 * (n // 2)):
        walk.next(31)
    assert row["rng"] == f"{java_random.raw_state(walk):012x}"


def test_the_retry_loop_fires_at_a_bound_an_image_can_actually_have():
    """The `bulk` group: 65535 ends one step further along than its three controls.

    `nextInt`'s retry region is `2**31 % bound` values wide, so a bound of 65535 rejects
    about one draw in 65,536 — and 65536, 1000 and 24 reject none at all over the same
    300,000 draws. Measured, from ij1's own JDK: the first three rows share an end state and
    the 65535 row does not.

    **The first attempt at this group used 200,000 draws and found nothing**, because the
    first rejection at this seed is draw 226,535. `salt_and_pepper_survey.BULK_DRAWS` carries
    that account; the number here is what makes the group a measurement.
    """
    rows = {int(r["state"]): r for r in REF if r["group"] == "bulk"}
    assert set(rows) == set(sps.BULK_BOUNDS)
    controls = {rows[b]["rng"] for b in (65536, 1000, 24)}
    assert len(controls) == 1, "the three control bounds reject nothing"
    assert rows[65535]["rng"] not in controls
    # One rejection, counted by stepping the generator rather than by reading a column the
    # reference has no way to write.
    assert sps.retries(65535, sps.BULK_SEED, sps.BULK_DRAWS) == 1
    for bound in (65536, 1000, 24):
        assert sps.retries(bound, sps.BULK_SEED, sps.BULK_DRAWS) == 0
    # And the region each bound leaves, which is the arithmetic the rate comes out of.
    assert [(1 << 31) % b for b in (65535, 65536, 1000, 24)] == [32768, 0, 648, 8]


def test_the_unseeded_control_is_the_only_group_that_does_not_reproduce():
    """`cell-reproducibility.tsv:269` from a second instrument, and from PyFiji as well.

    Two `add` calls through the **constructor's** generator disagree, in ij1 with no Fiji
    anywhere and in this port, because `SaltAndPepper.r` is a field initialiser and nothing a
    user has reaches it. The committed cell is `differ` rather than either digest — a re-run
    has to reproduce the *answer*, and the answer is that the pixels do not reproduce.
    """
    rows = [r for r in REF if r["group"] == "unseeded"]
    assert {r["value"] for r in rows} == {"differ"}
    assert {r["seed"] for r in rows} == {"none"}
    for row in rows:
        name = row["specimen"]
        a = salt_and_pepper.SaltAndPepper().add(_plane(name), salt_and_pepper.PERCENT)
        b = salt_and_pepper.SaltAndPepper().add(_plane(name), salt_and_pepper.PERCENT)
        assert sps.digest(a.pixels) != sps.digest(b.pixels), name
    # And the seed that *is* reachable reaches a different generator: `setRandomSeed` arms
    # `ImageProcessor.rnd`, which `noise` draws from and this class never touches.
    from pyfiji.ij1 import image_processor

    image_processor.set_random_seed(sps.ROW_SEED)
    first = salt_and_pepper.SaltAndPepper().add(_plane("plain8"), salt_and_pepper.PERCENT)
    image_processor.set_random_seed(sps.ROW_SEED)
    second = salt_and_pepper.SaltAndPepper().add(_plane("plain8"), salt_and_pepper.PERCENT)
    assert sps.digest(first.pixels) != sps.digest(second.pixels)


# ---------------------------------------------------------------------------
# 2. Against nothing at all — break the rule, count the cells
# ---------------------------------------------------------------------------

def test_a_table_of_ordinary_bounds_would_have_passed_a_transcription_with_no_retry_loop():
    """The experiment this reference's two contrived bounds exist for.

    Drop the retry loop — the reading a transcriber reaches for, because Python's integers do
    not overflow and the condition looks like a tautology — and **22 of 1,110 cells move**:
    twenty on the two contrived bounds `1073741825` and `1610612736`, and two on the `bulk`
    group's 65535. Take those three rows' bounds out and the mutant is green on **174 rows**
    of ordinary widths, including every `add`, every `roi` and every `row`.

    That is the general shape and it is worth the sentence: a reference built only from
    inputs the menu can produce grades the arms the menu can produce, and a rejection whose
    rate is `2**31 % bound` over `2**31` is not one of them until the draws are counted in
    the hundreds of thousands. The two contrived bounds are how the branch is *seen*; the
    `bulk` group is how it is shown to matter.
    """
    def no_retry(self, bound):
        if bound <= 0:
            raise ValueError(java_random.BAD_BOUND)
        r = self.next(31)
        m = bound - 1
        return (bound * r) >> 31 if (bound & m) == 0 else r % bound

    assert _cells_moved("next_int_bound", no_retry) == 22
    ordinary = [r for r in REF
                if not (r["group"] in ("nextint", "bulk")
                        and int(r["state"]) in (1073741825, 1610612736, 65535))]
    assert len(ordinary) == 174
    assert _cells_moved("next_int_bound", no_retry, ordinary) == 0


def test_the_power_of_two_arm_takes_the_high_bits_where_the_modulo_takes_the_low():
    """`(bound * (long)r) >> 31` is not `r % bound`, and 107 cells say so.

    Both arms return a number in range from the same draw, so a transcription with only the
    modulo is *correct* in every sense a type checker or a histogram could see. What it is
    not is the same sequence — and `Salt and Pepper` over a 16-wide selection is a different
    image from `Salt and Pepper` over a 16-wide selection, which is the whole claim this port
    makes.

    **It moves no `rng` cell anywhere.** Both arms consume exactly one draw, so the
    generator ends in the same place and only the values differ — the exact complement of
    the retry experiment above, which moves `rng` on every row it touches.
    """
    def modulo_only(self, bound):
        if bound <= 0:
            raise ValueError(java_random.BAD_BOUND)
        r = self.next(31)
        m = bound - 1
        u = r
        while True:
            r = u % bound
            if java_random._to_signed32(u - r + m) >= 0:
                return r
            u = self.next(31)

    assert _cells_moved("next_int_bound", modulo_only) == 107
    before = java_random.Random.next_int_bound
    java_random.Random.next_int_bound = modulo_only
    try:
        assert all(sps.pyfiji_row(r)["rng"] == r["rng"] for r in REF)
    finally:
        java_random.Random.next_int_bound = before


def test_the_four_draws_of_a_turn_are_ordered_and_the_state_cannot_see_it():
    """x, y, x, y — swap the pairs and 119 cells move, **not one of them `rng`**.

    The generator steps four times a turn whichever order the coordinates are taken in, so
    the end state is identical and only the pixels move. That is the exact complement of the
    retry experiment above, where only `rng` and `value` moved and no image did — two
    columns, two independent failures, and neither one subsumes the other.
    """
    def y_first(self, plane, percent, roi=None):
        import numpy as np

        from pyfiji.ij1 import float_processor, image_processor

        x, y, w, h = image_processor.set_roi(plane, roi)
        n = int(float_processor.java_int(percent * w * h))
        if plane.pixels.dtype != np.uint8:
            raise TypeError(f"{plane.pixels.dtype} cannot be cast to uint8")
        pixels = np.array(plane.pixels, dtype=np.uint8, copy=True)
        flat = pixels.reshape(-1)
        for _ in range(salt_and_pepper._java_halve(n)):
            ry, rx = self.rand(y, y + h), self.rand(x, x + w)
            flat[ry * plane.width + rx] = 255
            ry, rx = self.rand(y, y + h), self.rand(x, x + w)
            flat[ry * plane.width + rx] = 0
        return plane.like(pixels)

    moved = []
    before = salt_and_pepper.SaltAndPepper.add
    salt_and_pepper.SaltAndPepper.add = y_first
    try:
        for row in REF:
            ours = sps.pyfiji_row(row)
            moved += [c for c in sps.RESULT_COLUMNS
                      if not (sps.note_agrees(row[c], ours[c]) if c == "note"
                              else row[c] == ours[c])]
    finally:
        salt_and_pepper.SaltAndPepper.add = before
    assert len(moved) == 119
    assert "rng" not in moved


def test_the_index_stride_is_the_images_width_and_only_an_offset_roi_can_tell():
    """`pixels[ry*width+rx]` reads `width` from `ip.getWidth()`, not from `roi.width`.

    Nine cells move, and every one of them is in the `roi` group — a rectangle at the origin
    of a full-width selection makes the two spellings identical, so a reference without an
    offset rectangle would call the wrong one right.
    """
    def roi_stride(self, plane, percent, roi=None):
        import numpy as np

        from pyfiji.ij1 import float_processor, image_processor

        x, y, w, h = image_processor.set_roi(plane, roi)
        n = int(float_processor.java_int(percent * w * h))
        if plane.pixels.dtype != np.uint8:
            raise TypeError(f"{plane.pixels.dtype} cannot be cast to uint8")
        pixels = np.array(plane.pixels, dtype=np.uint8, copy=True)
        flat = pixels.reshape(-1)
        for _ in range(salt_and_pepper._java_halve(n)):
            rx, ry = self.rand(x, x + w), self.rand(y, y + h)
            flat[(ry * w + rx) % flat.size] = 255
            rx, ry = self.rand(x, x + w), self.rand(y, y + h)
            flat[(ry * w + rx) % flat.size] = 0
        return plane.like(pixels)

    assert _cells_moved("add", roi_stride) == 9
    assert _cells_moved("add", roi_stride, [r for r in REF if r["group"] != "roi"]) == 0
    # And the rectangle that does it: `inner` starts at x=5, so `roi.width` and the image's
    # width disagree for every index it computes.
    assert sps.ROIS["inner"][0] != 0


def test_halving_n_is_what_makes_the_row_write_pairs_rather_than_singles():
    """`for (i=0; i<n/2; i++)` with two writes inside — take the `/2` away and 215 cells move.

    The loop bound is `n/2` and the body writes twice, so the row writes `2*(n/2)` pixels and
    never `n` of them. An odd `n` therefore loses one: `plain8`'s 19 is nine turns and
    eighteen writes.
    """
    def unhalved(self, plane, percent, roi=None):
        import numpy as np

        from pyfiji.ij1 import float_processor, image_processor

        x, y, w, h = image_processor.set_roi(plane, roi)
        n = int(float_processor.java_int(percent * w * h))
        if plane.pixels.dtype != np.uint8:
            raise TypeError(f"{plane.pixels.dtype} cannot be cast to uint8")
        pixels = np.array(plane.pixels, dtype=np.uint8, copy=True)
        flat = pixels.reshape(-1)
        for _ in range(max(n, 0)):
            rx, ry = self.rand(x, x + w), self.rand(y, y + h)
            flat[ry * plane.width + rx] = 255
            rx, ry = self.rand(x, x + w), self.rand(y, y + h)
            flat[ry * plane.width + rx] = 0
        return plane.like(pixels)

    assert _cells_moved("add", unhalved) == 215
    assert int(0.05 * 24 * 16) == 19
    row = next(r for r in REF
               if r["group"] == "add" and r["specimen"] == "plain8" and r["arg"] == "0.05")
    assert row["value"] == "salt=11|pepper=9|changed=17"


def test_java_halves_toward_zero_and_nothing_in_the_reference_can_tell():
    """`_java_halve`, and the honest statement of what it is worth.

    Java's `-3/2` is `-1` and Python's `-3//2` is `-2`, and `range()` is empty for both — so
    every negative-fraction row of the reference agrees either way and this rule is
    transcribed on the source's authority rather than on a measurement's. It is written out
    because the alternative is an inline `//` that is a *wrong rule nothing will ever fail
    on*, which is the shape `CONTEXT.md`'s thirty-ninth caution is about.
    """
    assert salt_and_pepper._java_halve(19) == 9
    assert salt_and_pepper._java_halve(-3) == -1 and -3 // 2 == -2
    assert salt_and_pepper._java_halve(0) == 0 and salt_and_pepper._java_halve(1) == 0
    negative = [r for r in REF if r["group"] == "add" and r["arg"] == "-0.1"]
    assert len(negative) == len(sps.BYTE_SPECIMENS)
    # `changed` and not `salt`/`pepper`: those two count the whole plane, so a specimen whose
    # background already holds a 255 reports one without a write having happened. `changed`
    # is the column that is zero when nothing was written, which is the whole claim here.
    assert {r["value"].split("|")[-1] for r in negative} == {"changed=0"}
    untouched = f"{java_random.raw_state(java_random.Random(sps.ROW_SEED)):012x}"
    assert {r["rng"] for r in negative} == {untouched}


# ---------------------------------------------------------------------------
# 3. The named absences
# ---------------------------------------------------------------------------

def test_a_stack_click_asks_process_stack_and_a_single_image_does_not():
    """The one *dialog* a click on this row can reach, and it is not this class's.

    `setup` ends in `IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING)`, whose stack arm
    is a modal `YesNoCancelDialog` — the same box every other `DOES_*` filter reaches.
    **Built as of [#620](https://github.com/aseeber/PyFiji/issues/620)**, so what was a
    refusal here is now three answers, and all three are driven: Cancel is
    `PlugInFilter.DONE`, Yes adds `DOES_STACKS` to the flag word, and No returns the flags
    unchanged — which is exactly what the reference's macro thread got from `:1266` without
    a box, and is why no committed cell moved.

    The reference could not measure this (a dialog is a window) and it is reachable here,
    so this is where it is pinned.
    """
    from pyfiji.ij1 import plugin_filter, yes_no_cancel_dialog

    stack = sps._image("plain8", 17)
    seen = []

    def press(button):
        def listener(d):
            seen.append(d)
            d.action_performed(button)
        yes_no_cancel_dialog.show_listener = listener

    press("cancel")
    assert salt_and_pepper.SaltAndPepper().setup("", stack) == plugin_filter.DONE
    assert seen[0].title == "Process Stack?"
    assert seen[0].msg.startswith("Process all 17 images?")
    press("yes")
    assert salt_and_pepper.SaltAndPepper().setup("", stack) == 67 | plugin_filter.DOES_STACKS
    press("no")
    assert salt_and_pepper.SaltAndPepper().setup("", stack) == 67
    # A single plane never reaches `:1256`'s guard, so these two need no listener at all.
    assert salt_and_pepper.SaltAndPepper().setup("", sps._image("plain8", 1)) == 67
    assert salt_and_pepper.SaltAndPepper().setup("", None) == 67


def test_the_bound_nextInt_refuses_is_one_no_selection_can_produce():
    """`nextInt(0)` throws, and `add` has already answered 0 turns by the time it could.

    A rectangle wholly off the image becomes `0,0,0,0` (`ImageProcessor.java:844-882`), so
    `n = (int)(0.05*0*0)` is zero at `:26` and the loop at `:34` never enters — the guard
    that saves `rand` is three statements earlier and is not a guard at all. The refusal is
    reachable only through `rand`'s public door, which is where the reference reaches it.
    """
    with pytest.raises(ValueError, match=java_random.BAD_BOUND):
        java_random.Random(1).next_int_bound(0)
    with pytest.raises(ValueError, match=java_random.BAD_BOUND):
        salt_and_pepper.SaltAndPepper().rand(10, 10)
    # And the whole-plane path that would otherwise reach it: a selection off the image.
    plane = _plane("plain8")
    out = salt_and_pepper.SaltAndPepper().add(plane, salt_and_pepper.PERCENT,
                                              roi=(100, 100, 5, 5))
    assert sps.digest(out.pixels) == sps.digest(plane.pixels)
    from pyfiji.ij1 import image_processor

    assert image_processor.set_roi(plane, (100, 100, 5, 5)) == (0, 0, 0, 0)


def test_the_cast_is_on_the_array_so_an_eight_bit_colour_image_passes():
    """`(byte[])ip.getPixels()` at `:27`, which is the whole of this row's type checking.

    Three pixel types reach a `ClassCastException` and `COLOR_256` does not, because its
    processor holds a `byte[]` like any other `ByteProcessor`. That is what `DOES_8C` is
    doing in `setup`'s flags: a user meets `PlugInFilterRunner`'s type check, and the cast is
    what happens when nothing checks first.
    """
    for name in sps.TYPE_SPECIMENS:
        with pytest.raises(TypeError, match="cannot be cast to uint8"):
            salt_and_pepper.SaltAndPepper().add(_plane(name), salt_and_pepper.PERCENT)
    indexed = Plane(sps.build("plain8"), image_plus.COLOR_256)
    out = salt_and_pepper.SaltAndPepper().add(indexed, salt_and_pepper.PERCENT)
    assert out.image_type == image_plus.COLOR_256
    assert sps.digest(out.pixels) != sps.digest(indexed.pixels)
    # And the same pixels through `GRAY8` give the same answer, because the colour model is
    # not read: two declarations, one `ByteProcessor`, one arithmetic.
    grey, _ = sps._seeded(sps.ROW_SEED)
    colour, _ = sps._seeded(sps.ROW_SEED)
    assert sps.digest(grey.add(_plane("plain8"), salt_and_pepper.PERCENT).pixels) == \
        sps.digest(colour.add(indexed, salt_and_pepper.PERCENT).pixels)


def test_the_row_is_registered_built_and_owned_by_this_module():
    """The registration contract, and **no `BUILT_LABELS`**, which is the convention.

    `executer._register_command_modules` reads `MENU_ROWS` and `MENU_COMMAND` off every
    module of the package, so a file is the whole of a ticket's registration.
    `BUILT_LABELS` is what `command_survey.is_built` asks of a module registering *several*
    labels under one class; a module with one label has nothing to disambiguate, and
    `tests/test_command_registry.py`'s `_multi_label_modules` is the rule that says so.
    """
    assert salt_and_pepper.MENU_ROWS == {"Salt and Pepper": ""}
    assert salt_and_pepper.MENU_COMMAND is salt_and_pepper.SaltAndPepper
    assert not hasattr(salt_and_pepper, "BUILT_LABELS")
    factory, arg = executer.COMMANDS["Salt and Pepper"]
    assert factory is salt_and_pepper.SaltAndPepper
    assert arg == ""
    assert executer.is_built(factory, "Salt and Pepper")
    assert "Salt and Pepper" not in executer.MECHANISM_GAPS
    assert salt_and_pepper.PERCENT == 0.05


def test_run_is_add_at_the_rows_fraction_and_reads_neither_mask_nor_snapshot():
    """`run(ip)` is `add(ip, 0.05)` (`:17`) and the runner's other two parameters are inert.

    `SUPPORTS_MASKING` means the *runner* restores the outside of a non-rectangular selection
    after this returns; nothing here consults a mask, and no statement of this class reads a
    snapshot. Asserted by handing both and getting the same plane as `add` gives alone.
    """
    plane = _plane("plain8")
    direct, _ = sps._seeded(sps.ROW_SEED)
    through, _ = sps._seeded(sps.ROW_SEED)
    want = direct.add(plane, salt_and_pepper.PERCENT)
    got = through.run(plane, roi=None, mask=object(), snapshot=object())
    assert sps.digest(got.pixels) == sps.digest(want.pixels)
