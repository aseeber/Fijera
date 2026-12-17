"""What a build ticket asserts for a cell that is a sample, held to being a derivation.

[#188](https://github.com/aseeber/PyFiji/issues/188) asked what replaces a cell that cannot be
measured twice. `tools/sampled_cells.py` answers it and this module holds the answer's two
load-bearing moves:

THE UNIT IS THE TERM, AND WHICH SIDE OF IT MOVED
================================================
`cell_reproducibility` compares a fingerprint of `outcome + obs` per row, so it says *this row
did not reproduce* and stops. A term is `before>after`, and splitting it is what finds the four
rows whose **effect** reproduces: `Copy to System`, whose after-value is byte-identical across the
two runs while its precondition moved, and the three `GelAnalyzer` rows, whose observable is
identical -- empty -- while their outcome moved. A test that passed with `before_of` and `after_of`
swapped would not be testing this, so `test_the_split_is_on_the_after_side` asserts both sides by
value.

THE TIER READS THE AFTER SIDE, WHICH IS WHY SEVEN SURVIVE
=========================================================
`command_effects_join.join` computes the tier from the two halves' `after` cells, so a
precondition that moved cannot reach it and a drawn after-value can. The discriminating pair is
`ZIP...` against `Jpeg...`: same class, same drawn term, and only one of the two tiers is a coin.

WHY SOME TESTS ALSO HOLD THE ASSET
==================================
`docs/wayfinder/sampled-cells.tsv` is the derivation, so a planted fault moves the table too and
the `asset` clause fires alongside the clause under test. Where that would blur the verdict these
tests point `committed()` at the rendered rows, which keeps the asset clause quiet **without
silencing it** -- `test_the_asset_is_the_derivation` holds it on its own.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import cell_reproducibility as cr
import command_effects_join as join
import sampled_cells as sc

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The figures the ruling, the ADR and the resolution comment all quote. Spelled here as well as
#: in `PINS`, because a ratchet the suite cannot see is a ratchet the suite does not hold.
POPULATION = 18
COIN = 10
SURVIVES = 7
WITHHELD = 1
DISCHARGES = 5


def _identities():
    return ({k: id(v) for k, v in vars(sc).items()},
            {k: id(v) for k, v in vars(sc.census_mod).items()},
            dict(sc.PINS))


@pytest.fixture(scope="module", autouse=True)
def _memoised_tree_walks():
    """`spelled()` and `seed_callers()` walk the tree; the tree does not move between tests.

    The cache serves only while every attribute of `sc` and `sc.census_mod` is the object it was
    when the wrappers went in (a test that patches anything -- `ROOT`, `TREE`, `literals`,
    `digest` -- bypasses it) and `PINS` is unmutated; explicit arguments always bypass.
    """
    orig_spelled, orig_callers = sc.spelled, sc.seed_callers
    cache = {}

    def spelled(values=None):
        if values is not None or _identities() != pristine:
            return orig_spelled(values)
        if "spelled" not in cache:
            cache["spelled"] = orig_spelled()
        return list(cache["spelled"])

    def seed_callers(bare=False):
        if _identities() != pristine:
            return orig_callers(bare)
        if bare not in cache:
            cache[bare] = orig_callers(bare)
        return list(cache[bare])

    patch = pytest.MonkeyPatch()
    patch.setattr(sc, "spelled", spelled)
    patch.setattr(sc, "seed_callers", seed_callers)
    pristine = _identities()
    try:
        yield
    finally:
        patch.undo()


@pytest.fixture()
def rows():
    return sc.build()


@pytest.fixture()
def asset_follows(monkeypatch):
    """Point `committed()` at the derivation, so only the clause under test can fire."""
    monkeypatch.setattr(sc, "committed", lambda: sc.render(sc.build()))


def tags(rows=None):
    return {f.split(":", 1)[0] for f in sc.findings(rows)}


# ------------------------------------------------------------------- the ruling stands as read

def test_the_ruling_is_green_and_covers_every_irreproducible_row(rows):
    assert sc.findings(rows) == []
    assert len(rows) == POPULATION == len(sc.census())
    assert {r["label"] for r in rows} == set(cr.CENSUS)


def test_the_discharges_are_five_and_every_one_is_claimed(rows):
    assert len(sc.DISCHARGES) == DISCHARGES
    claimed = {r["discharge"] for r in rows}
    assert claimed == set(sc.DISCHARGES)


def test_the_tier_verdicts_split_ten_seven_one(rows):
    got = sc.counts(rows)
    assert (got["coin"], got["survives"], got["withheld"]) == (COIN, SURVIVES, WITHHELD)
    assert got["coin"] + got["survives"] + got["withheld"] == POPULATION


def test_the_committed_pins_are_what_the_derivation_says(rows):
    assert sc.counts(rows) == sc.PINS


# ---------------------------------------------------------- the term split, and which side moved

def test_every_one_of_the_eighteen_cells_parses_and_re_encodes():
    """The key list is recovered from the cell, so the parse is the proof it was recovered right."""
    entries, two = sc.census(), sc.half_a()
    for label, entry in entries.items():
        for cell in (entry["run_one_obs"], two[label]["obs"]):
            keys = sc.keys_of(cell)
            parsed = join.parse_terms(cell, keys, label)
            assert join.encode_terms((k, parsed[k]) for k in keys) == (cell if keys else "-")


def test_the_census_left_twelve_rows_terms_unnamed_and_the_ruling_names_them(rows):
    unnamed = [e["label"] for e in sc.census().values()
               if e["fields"] == "same fields, different values"]
    assert len(unnamed) == 12
    by_label = {r["label"]: r for r in rows}
    for label in unnamed:
        # The census says only that the same fields carried different values. Every one of them
        # now names its terms, or the row's difference is in the outcome alone.
        assert by_label[label]["terms"] != "" and by_label[label]["terms"] is not None


def test_the_split_is_on_the_after_side(rows):
    """`Copy to System`'s effect reproduces: same after-value, different precondition.

    Asserted by value on both sides, so swapping `before_of` and `after_of` fails here rather
    than passing with the sides' names exchanged.
    """
    entry, two = sc.census()["Copy to System"], sc.half_a()["Copy to System"]
    one = sc.terms(entry["run_one_obs"], "one")
    now = sc.terms(two["obs"], "two")
    assert sc.after_of("sysclip", one["sysclip"]) == sc.after_of("sysclip", now["sysclip"]) \
        == "image:16x16:3cbc0a77"
    assert sc.before_of("sysclip", one["sysclip"]) == "text:df8a414f"
    assert sc.before_of("sysclip", now["sysclip"]) == "text:404dd7b1"
    assert sc.sides("Copy to System", entry, two) == {"sysclip": "precondition"}
    assert sc.drawn(sc.sides("Copy to System", entry, two)) == set()


def test_four_of_the_eighteen_reproduce_their_effect(rows):
    entries, two = sc.census(), sc.half_a()
    reproduce = [r["label"] for r in rows
                 if not sc.drawn(sc.sides(r["label"], entries[r["label"]], two[r["label"]]))]
    assert sorted(reproduce) == ["Copy to System", "Label Peaks", "Plot Lanes", "Re-plot Lanes"]
    # And the three are not "same after-value" -- they moved nothing at all in the observable.
    for label in ("Plot Lanes", "Re-plot Lanes", "Label Peaks"):
        assert sc.sides(label, entries[label], two[label]) == {}


def test_every_side_a_term_takes_is_in_the_closed_set():
    entries, two = sc.census(), sc.half_a()
    for label, entry in entries.items():
        for side in sc.sides(label, entry, two[label]).values():
            assert side in sc.SIDES


# ------------------------------------------------------------------ run one's outcome, recovered

def test_run_ones_outcome_inverts_uniquely_for_every_row():
    for label, entry in sc.census().items():
        got = sc.run_one_outcome(entry)
        assert got in sc.OUTCOMES
        # Uniqueness is the claim, so assert no OTHER member of the vocabulary also matches.
        also = [o for o in sc.OUTCOMES if o != got
                and cr.digest(o + "\x00" + entry["run_one_obs"]) == entry["run_one_digest"]]
        assert also == [], (label, also)


def test_the_recovered_outcome_agrees_with_what_the_census_wrote_in_prose():
    """The census's own text says three `GelAnalyzer` rows timed out on run one and returned."""
    entries = sc.census()
    for label in ("Plot Lanes", "Re-plot Lanes", "Label Peaks"):
        assert sc.run_one_outcome(entries[label]) == "TIMED OUT"
        assert sc.half_a()[label]["outcome"] == "OK"
    # And the network row, whose 308 s of connect timeouts the census describes without naming
    # the outcome they produced.
    assert sc.run_one_outcome(entries["Cache Sample Images "]) == "TIMED OUT"


def test_exactly_four_rows_outcomes_crossed_the_tier_gate():
    entries, two = sc.census(), sc.half_a()
    crossed = sorted(lab for lab, e in entries.items() if sc.crossed_the_gate(e, two[lab]))
    assert crossed == ["Cache Sample Images ", "Label Peaks", "Plot Lanes", "Re-plot Lanes"]
    assert len(crossed) == sc.PINS["gate_crossers"]


def test_a_recovered_outcome_that_matches_nothing_refuses(monkeypatch):
    monkeypatch.setattr(sc, "OUTCOMES", ("OK",))
    with pytest.raises(join.Refusal):
        sc.run_one_outcome(sc.census()["Plot Lanes"])


def test_a_recovered_outcome_that_matches_MORE_THAN_ONE_refuses(monkeypatch):
    """The other half of uniqueness, and the half a mutation pass found unheld.

    Truncating the candidate list to its first member survived every other test here: the
    no-match case still raises because the list is then empty. So collapse the digest and make
    all six members match -- a reader that takes the first answer returns `OK` and is wrong.
    """
    monkeypatch.setattr(sc.census_mod, "digest", lambda text: "collapsed")
    entry = dict(sc.census()["Plot Lanes"], run_one_digest="collapsed")
    with pytest.raises(join.Refusal):
        sc.run_one_outcome(entry)


# ------------------------------------------------------------------------- the tier, discriminated

def test_the_same_class_and_the_same_term_give_opposite_tier_verdicts(rows):
    """`ZIP...` and `Jpeg...` are both `a file this row wrote` and both drawn on `files`.

    Only one tier is a coin, and the difference is the five other terms `Jpeg...` moved. A verdict
    function that keyed on the class, or on the drawn term, would give these two the same answer.
    """
    by_label = {r["label"]: r for r in rows}
    assert by_label["ZIP..."]["class_of_difference"] \
        == by_label["Jpeg..."]["class_of_difference"] == "a file this row wrote"
    assert by_label["ZIP..."]["terms"] == by_label["Jpeg..."]["terms"] == "files:after"
    assert by_label["ZIP..."]["tier_verdict"] == "a coin"
    assert by_label["Jpeg..."]["tier_verdict"] == "survives"


def test_a_precondition_that_moved_cannot_reach_the_tier(rows):
    by_label = {r["label"]: r for r in rows}
    assert by_label["Copy to System"]["tier_verdict"] == "survives"
    assert "sysclip" in by_label["Copy to System"]["tier_note"]


def test_the_withheld_tier_is_the_references_own_and_not_this_ruling(rows):
    by_label = {r["label"]: r for r in rows}
    withheld = [r["label"] for r in rows if r["tier_verdict"] == "withheld"]
    assert withheld == ["Start Animation [\\]"]
    assert sc.joined_rows()["Start Animation [\\]"]["tier"] == ""
    assert by_label["Start Animation [\\]"]["discharge"] == "nothing until a mechanism lands"


# ------------------------------------------------------------------------- the literals ratchet

def test_the_literal_set_subtracts_every_value_that_is_a_state_somewhere():
    values = sc.literals()
    assert len(values) == sc.PINS["literals"]
    # The specimen's own pixel digest and `o.tif`'s are states on hundreds of rows.
    for state in ("249b9eb4", "ff14f723", "e3b0c442", "d3ad2131"):
        assert state not in values
    # And a boundary row's own drawn after-value is in it. Derived rather than spelled: this
    # module is greppable, and the ratchet caught it the first time these lines named the digit
    # string -- which is the guard working, so the fix is to name the row and not the value.
    entry, two = sc.census()["Add Noise"], sc.half_a()["Add Noise"]
    drew = sc.after_of("img.px", sc.terms(two["obs"], "two")["img.px"])
    assert drew in values and "Add Noise/img.px" in values[drew]
    assert drew != sc.after_of("img.px", sc.terms(entry["run_one_obs"], "one")["img.px"])


def test_the_corroborated_row_is_excluded_and_the_exclusion_is_load_bearing():
    """`URL...`'s `img.px` is a deterministic decode a second computation reproduces.

    A grep for every drawn value would flag the two files that assert it, which is the check
    that gets switched off. So the exclusion is asserted from both ends: the value is not in the
    ratchet's population, and the files that spell it are still there.
    """
    assert "f4413661" not in sc.literals()
    assert "fbb5900f" not in sc.literals()
    for path in sc.CORROBORATED:
        assert "f4413661" in (REPO / path).read_text(encoding="utf-8", errors="replace")
    by_label = {r["label"]: r for r in sc.build()}
    assert by_label["URL..."]["discharge"] == "the cell, and it is already corroborated"


def test_no_file_in_the_tree_asserts_a_drawn_value_today():
    assert sc.spelled() == []


def test_the_grep_finds_a_value_that_is_there(monkeypatch):
    """The ratchet is only a guard if it can see. Point it at a value the tree really spells."""
    monkeypatch.setattr(sc, "literals", lambda rows=None: {"249b9eb4": ["planted"]})
    hits = sc.spelled()
    assert hits, "the grep found nothing for a digest the reference carries on hundreds of rows"
    assert all(value == "249b9eb4" for _, _, value in hits)


def test_a_file_spelling_a_drawn_value_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(sc, "literals", lambda rows=None: {"249b9eb4": ["planted"]})
    # `pin` comes with it because the literal count is one of the pinned figures, which is the
    # derivation being coherent: the population the ratchet greps for is itself a measurement.
    assert tags() == {"literal", "pin"}


# ------------------------------------------------------------------ the tree-side derivations

def test_the_seed_hook_has_the_two_callers_the_refusal_rests_on():
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    assert sc.seed_callers() == sorted(sc.SEED_HOOK)


def test_the_bare_name_grep_reads_a_third_file_and_it_is_named():
    """The homonym is why the derivation asks for the qualified call rather than the name."""
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    bare = sc.seed_callers(bare=True)
    assert sc.SEED_HOMONYM in bare
    assert sc.SEED_HOMONYM not in sc.seed_callers()


def test_salt_and_pepper_has_no_seed_path_at_all():
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    assert sc.salt_has_no_seed()


def test_the_seeded_counter_example_is_a_row_of_the_reference():
    """`Benchmark` seeds 12345, so its pseudo-random pixels reproduce and its tier is invariant."""
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    row = sc.joined_rows()[sc.BENCHMARK]
    assert row["tier"] == "invariant"
    assert sc.BENCHMARK not in sc.census()
    source = (sc.TREE / "ij" / "plugin" / "Benchmark.java").read_text(encoding="utf-8")
    assert "ImageProcessor.setRandomSeed(12345);" in source


# ------------------------------------------------------------------------- one test per clause

def test_a_census_row_with_no_ruling_is_a_finding(monkeypatch, asset_follows):
    trimmed = {k: v for k, v in sc.RULINGS.items() if k != "*Tile"}
    monkeypatch.setattr(sc, "RULINGS", trimmed)
    assert "unruled" in tags()


def test_a_discharge_outside_the_vocabulary_is_a_finding(monkeypatch, asset_follows):
    bent = dict(sc.RULINGS)
    bent["*Tile"] = ("assert whatever feels right", "prose")
    monkeypatch.setattr(sc, "RULINGS", bent)
    assert tags() == {"vocabulary"}


def test_a_discharge_with_no_prose_is_a_finding(monkeypatch, asset_follows):
    bent = dict(sc.RULINGS)
    bent["*Tile"] = ("the row's other terms", "")
    monkeypatch.setattr(sc, "RULINGS", bent)
    assert tags() == {"instead"}


def test_a_ruling_for_a_row_the_census_does_not_hold_is_a_finding(monkeypatch, asset_follows):
    bent = dict(sc.RULINGS)
    bent["Smooth"] = ("the argument at the boundary", "prose")
    monkeypatch.setattr(sc, "RULINGS", bent)
    assert tags() == {"spare"}


def test_a_discharge_no_row_claims_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(sc, "DISCHARGES", (*sc.DISCHARGES, "assert the phase of the moon"))
    assert tags() == {"dead"}


def test_a_side_outside_the_closed_set_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(sc, "SIDES", ("after", "precondition"))
    assert tags() == {"side"}


def test_claiming_the_after_value_for_a_row_whose_after_moved_is_a_finding(
        monkeypatch, asset_follows):
    bent = dict(sc.RULINGS)
    bent["Add Noise"] = ("the after-value", "prose")
    monkeypatch.setattr(sc, "RULINGS", bent)
    # `pin` follows because the literal population is the boundary rows' drawn values, so moving
    # a row off that discharge really does change what no file may assert.
    assert tags() == {"effect", "pin"}


def test_claiming_the_boundary_for_a_row_whose_effect_reproduces_is_a_finding(
        monkeypatch, asset_follows):
    bent = dict(sc.RULINGS)
    bent["Copy to System"] = ("the argument at the boundary", "prose")
    monkeypatch.setattr(sc, "RULINGS", bent)
    # `dead` follows because `the after-value` has exactly one claimant, so the same edit empties
    # a discharge -- two clauses catching one fault from opposite ends.
    assert tags() == {"boundary", "dead"}


def test_a_moved_count_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setitem(sc.PINS, "coin", COIN + 1)
    assert tags() == {"pin"}


def test_a_moved_seed_caller_set_is_a_finding(monkeypatch, asset_follows):
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    monkeypatch.setattr(sc, "SEED_HOOK", ("ij/macro/Functions.java",))
    assert tags() == {"seed"}


def test_a_homonym_that_stopped_spelling_the_name_is_a_finding(monkeypatch, asset_follows):
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    monkeypatch.setattr(sc, "SEED_HOMONYM", "ij/ImageJ.java")
    assert tags() == {"homonym"}


def test_a_counter_example_that_stopped_reading_that_way_is_a_finding(monkeypatch, asset_follows):
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    monkeypatch.setattr(sc, "BENCHMARK", "Add Noise")
    assert tags() == {"counter"}


def test_a_seed_path_appearing_in_salt_and_pepper_is_a_finding(monkeypatch, asset_follows):
    """The derivation is held against the real tree above; this holds the clause it feeds."""
    if not sc.TREE.exists():
        pytest.skip("no pinned ij1 tree")
    monkeypatch.setattr(sc, "salt_has_no_seed", lambda: False)
    assert tags() == {"salt"}


def test_a_missing_corroborating_file_is_a_finding(monkeypatch, asset_follows):
    monkeypatch.setattr(sc, "CORROBORATED", ("tests/test_no_such_module.py",))
    assert tags() == {"corroborated"}


def test_a_missing_asset_is_a_finding(monkeypatch):
    monkeypatch.setattr(sc, "committed", lambda: "")
    assert tags() == {"asset"}


def test_the_asset_is_the_derivation(monkeypatch):
    """The committed table held on its own, so the `asset` clause is not only the fixture's foil."""
    assert sc.committed() == sc.render(sc.build())
    monkeypatch.setattr(sc, "committed",
                        lambda: sc.render(sc.build()).replace("a coin", "survives"))
    assert tags() == {"asset"}


# ------------------------------------------------------------------------- the report speaks

def test_the_report_names_the_floor_and_refuses_to_bound_it_from_above():
    text = sc.report()
    assert "not certified stable" in text
    for discharge in sc.DISCHARGES:
        assert discharge in text
    # The figure the refusal turns on is computed, not written -- so the report must print what
    # `loose_screen()` returns and the module's own prose must not name it.
    flagged, pool = sc.loose_screen()
    assert f"{flagged} of the {pool}" in text
    assert str(flagged) not in sc.__doc__


def test_the_loose_screen_flags_most_of_the_table_which_is_why_it_is_refused():
    """The number is the argument: a screen on the term NAME is not a screen on the cause."""
    flagged, pool = sc.loose_screen()
    assert pool == 158 and flagged == 116
    assert flagged > pool // 2
    # And it is loose in exactly the way the header says: `Smooth` moves `img.px` deterministically
    # and would be flagged because `Add Noise` draws it.
    assert sc.joined_rows()["Smooth"]["tier"] == "specimen-dependent"
    assert "Smooth" not in sc.census()


def test_the_term_diff_names_the_outcome_only_rows():
    text = sc.terms_text()
    assert "the obs is identical; the outcome moved TIMED OUT -> OK" in text
    assert "sysclip" in text


# ------------------------------------------------------------------- the tree walks are pure Python

def test_spelled_finds_multi_hit_lines_and_skips_binary_files(tmp_path, monkeypatch):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x = 1\nv = 'deadbeef cafef00d'\n", encoding="utf-8")
    (tmp_path / "src" / "bin.dat").write_bytes(b"\x00deadbeef")
    monkeypatch.setattr(sc, "ROOT", tmp_path)
    got = sc.spelled({"deadbeef": ["w"], "cafef00d": ["w"]})
    assert sorted(got) == [("src/a.py", "2", "cafef00d"), ("src/a.py", "2", "deadbeef")]


def test_seed_callers_works_pure_python(tmp_path, monkeypatch):
    files = {"ij/process/ImageProcessor.java": "ImageProcessor.setRandomSeed(1)",
             "ij/a/Caller.java": "ImageProcessor.setRandomSeed(1)",
             "ij/b/Homonym.java": "other.setRandomSeed(1)"}
    for rel, body in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    monkeypatch.setattr(sc, "TREE", tmp_path)
    assert sc.seed_callers(False) == ["ij/a/Caller.java"]
    assert sc.seed_callers(True) == ["ij/a/Caller.java", "ij/b/Homonym.java"]
