"""Nine rows of image state, six terms, and the two the ruling refuses.

[#173](https://github.com/aseeber/PyFiji/issues/173). `tools/image_census.js` is the instrument
and its header owns the ruling; `tools/image_census.py --check` holds the four committed tables to
it. This module is the part a `--check` cannot be: it plants the ways the ruling could rot.

FOUR TIERS
==========
1. **The ruling holds.** One call to `image_census.findings()`, which is every claim the four
   tables are supposed to carry, and it must come back empty.
2. **The two refusals are falsifiable, and this is the tier that matters most.** #173 offered two
   things #173's answer refuses: that widening `img.roi` would give `Properties... ` a cell, and
   that dropping `roiStr`'s `type != RECTANGLE` guard is an alternative to recording the roi's
   class. Both are refused by measurement, so both need a check that fails when the method stops
   working -- the widening's terms must actually be in the digest (or "it moved nothing" means
   nothing), and the `armed` arm must show `roi0` moving when the precondition IS non-rectangular
   (or "the guard buys nothing" is untested in the direction that could contradict it).
3. **The leak is a property of `reset()` and not of a row**, so it is asserted against the control
   and the sentinel rather than against any label -- and the four *other* per-instance terms are
   asserted restored, because a finding that named the wrong term would still be green if the
   check only looked at the one term.
4. **The format constraint the widening inherits is enforced in live code**, not only described.
   `parse_terms` cuts each value at the next key's marker, and a roi's name is user text; the
   instrument's `safe()` is what makes that impossible, and a prose-only rule is one edit from
   being undone.
"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import image_census as ic                                         # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "image_census.js"
HARNESS = REPO / "tools" / "command_effects.js"


def source() -> str:
    return io.open(INSTRUMENT, encoding="utf-8").read()


# ------------------------------------------------------------------ tier 1: the ruling holds
def test_the_committed_tables_say_what_the_ruling_says_they_say():
    assert ic.findings() == []


def test_four_launches_and_no_two_of_them_are_the_same_reading():
    tables = ic.tables()
    assert set(tables) == set(ic.LAUNCHES) == {"pristine.a", "pristine.b", "armed.a", "armed.b"}
    # Same arm, different specimen: identical but for `spec` and `ms`, which is the invariance
    # claim. Different arm, same specimen: the `moved` columns must NOT all agree, or the second
    # arm bought nothing and four launches were two.
    for spec in ic.SPECIMENS:
        p = [r["moved"] for r in tables[f"pristine.{spec}"]]
        a = [r["moved"] for r in tables[f"armed.{spec}"]]
        assert p != a, f"specimen {spec}: the two arms read identically, so the arm did nothing"
    # And every one of the nine is answered by at least one arm.
    for label in ic.NINE:
        assert ic.MOVED["pristine"][label] or ic.MOVED["armed"][label], \
            f"{label!r} moves nothing in either arm, so #173 left it where it found it"


# ------------------------------- tier 2: the two refusals are falsifiable, or they are opinions
def test_the_widening_really_is_in_the_digest_or_properties_moving_nothing_means_nothing():
    """`Properties... ` reads `-` in the pristine arm and the ruling calls that an identity arm.

    That inference is only worth anything if the terms the discharge asked for are genuinely being
    sampled. `RoiProperties` writes name, stroke colour, fill colour, stroke width, position and
    group; every one has to appear in a committed cell somewhere, or the empty cell is the
    instrument's silence rather than ij1's.
    """
    asked = ("name=", "pos=", "grp=", "stroke=", "fill=", "sw=", "corner=")
    src = source()
    for term in asked:
        assert term in src, f"the digest does not carry {term!r}"
    # Not just in the source -- in a committed cell, with a value, on the row that is supposed to
    # exercise it.
    armed = {r["label"]: r for r in ic.tables()["armed.a"]}["Properties... "]
    for term in asked:
        assert armed["roi"].count(term) == 2, \
            f"{term!r} is not on both sides of the armed cell: {armed['roi']!r}"
    pristine = {r["label"]: r for r in ic.tables()["pristine.a"]}["Properties... "]
    for term in asked:
        assert pristine["roi"].count(term) == 2, \
            f"{term!r} is missing from the pristine cell, so its emptiness proves nothing"
    before, _, after = armed["roi"].partition(">")
    assert "fill=0xff0000ff" in before and "fill=null" in after, \
        "the one measured divergence is the fill colour being cleared; it is not in the cell"


@pytest.mark.parametrize("spec", ic.SPECIMENS)
def test_the_guard_drop_is_refused_in_the_only_direction_that_could_contradict_it(spec):
    """`Image to Selection...` gets its cell from the roi's CLASS, not from a mask digest.

    The refusal rests on both roi classes returning a null mask, which is an absence -- and #170's
    rule is that an absence owes a demonstration that the method can still see a presence. The
    `armed` arm is that demonstration: with an `OvalRoi` precondition the *old* digest DOES move,
    so `roi0` is a working column and its silence in the pristine arm is a reading.
    """
    tables = ic.tables()
    p = {r["label"]: r for r in tables[f"pristine.{spec}"]}["Image to Selection..."]
    a = {r["label"]: r for r in tables[f"armed.{spec}"]}["Image to Selection..."]
    assert "roi0" not in p["moved"].split(","), \
        "the pristine arm's old digest moved, so the class term is not what buys the cell"
    assert "roi0" in a["moved"].split(","), \
        "the old digest never moves in either arm, so it is a dead column and proves nothing"
    assert "/Roi/" in p["roi"] and "/ImageRoi/" in p["roi"], \
        f"the class term is what the ruling rests on and the cell does not show it: {p['roi']!r}"


def test_the_guard_this_refusal_is_about_still_exists_in_the_harness():
    """The refusal is *about* `command_effects.js:856`'s `type != RECTANGLE` guard. If that guard
    is ever removed the refusal becomes a statement about code that is not there."""
    src = io.open(HARNESS, encoding="utf-8").read()
    assert "roi.getType() !== Roi.RECTANGLE" in src, \
        "the guard #173 refused dropping is gone; the refusal needs re-reading, not keeping"


# --------------------------- tier 3: the leak belongs to reset(), and only one term has it
@pytest.mark.parametrize("launch", ic.LAUNCHES)
def test_the_leak_is_measured_against_a_control_and_a_sentinel_and_not_against_a_row(launch):
    rows = ic.tables()[launch]
    control, sentinel = rows[0], rows[-1]
    assert control["outcome"] == "CONTROL" and sentinel["outcome"] == "SENTINEL"
    assert control[ic.LEAK_TERM] == ic.LEAK_CONTROL
    assert sentinel[ic.LEAK_TERM] == ic.LEAK_SENTINEL
    # The sentinel drove nothing, so anything it moves within itself is the instrument's.
    assert sentinel["moved"] == "-"


@pytest.mark.parametrize("launch", ic.LAUNCHES)
def test_every_other_term_is_restored_so_the_finding_names_the_right_one(launch):
    """A leak finding that named the wrong term would still be green if the check only looked at
    that term. Five of the six live on objects `reset()` rebuilds; exactly one does not."""
    rows = ic.tables()[launch]
    leaked = [t for t in ic.TERMS if rows[0][t] != rows[-1][t]]
    assert leaked == [ic.LEAK_TERM], \
        f"the terms that survive reset() are {leaked!r}, the ruling says exactly [{ic.LEAK_TERM!r}]"


def test_the_leaks_blast_radius_is_read_off_the_corpus_and_not_asserted():
    """`LEAK_ROWS` is what makes the leak a cost rather than a curiosity, so it must be derivable.
    Row 0 of the reference is its own control, which is why the arithmetic is not `424 - 245`."""
    corpus = list(csv.DictReader(
        io.open(REPO / "docs" / "wayfinder" / ic.CORPUS, encoding="utf-8"), delimiter="\t"))
    i = [n for n, r in enumerate(corpus) if r["label"] == "Overlay Options..."]
    assert i == [ic.LEAK_FROM], f"Overlay Options... is at {i}, pinned at {ic.LEAK_FROM}"
    assert len(corpus) - ic.LEAK_FROM - 1 == ic.LEAK_ROWS


# ------------------- tier 4: the format constraint is enforced, not only described
def test_the_widening_cannot_spell_the_next_keys_marker():
    """`command_effects_join.parse_terms` cuts each value at the next key's marker and refuses a
    cell whose earliest and latest cut disagree. `img.roi` is followed by `img.ovl`, and a roi's
    name is user text -- so the digest has to make `"; img.ovl="` unspellable rather than unlikely.
    """
    src = source()
    assert 'function safe(' in src, "the redaction that enforces the constraint is gone"
    # `safe` must strip all three: the `=` and `;` a marker needs, and the `/` this digest uses as
    # its own separator.
    body = src.split("function safe(", 1)[1].split("\n}", 1)[0]
    for pattern in ('[;=]', '\\/'):
        assert pattern in body, f"safe() no longer strips {pattern!r}: {body!r}"
    # And no committed cell contains the separator the reference's own encoder uses.
    for launch, rows in ic.tables().items():
        for row in rows:
            for term in ic.WIDENED + ("ovllab",):
                assert "; " not in row[term], \
                    f"{launch} {row['label']!r}: {term} holds the reference's separator"


def test_the_four_new_keys_are_named_and_none_of_them_is_in_the_harness_yet():
    """The keys are specified here and landed by #202. If one of them turns up in
    `command_effects.js`'s `KEYS` without this module noticing, the census and the harness have
    forked and `image_census.py --check` is measuring something the reference no longer needs."""
    src = io.open(HARNESS, encoding="utf-8").read()
    keys_block = src.split("var KEYS = [", 1)[1].split("];", 1)[0]
    for term, key in ic.KEY_NAMES.items():
        assert f'"{key}"' not in keys_block, \
            f"{key!r} is already in the harness's KEYS; #173's pricing needs re-reading"
    assert keys_block.count('"') // 2 == 42, \
        "KEYS is no longer 42 entries, which is the count #173's pricing rests on"
