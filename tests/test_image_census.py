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

import copy
import csv
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import image_census as ic

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "image_census.js"
HARNESS = REPO / "tools" / "command_effects.js"


def source() -> str:
    return INSTRUMENT.read_text(encoding="utf-8")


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
    src = HARNESS.read_text(encoding="utf-8")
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
    with open(REPO / "docs" / "wayfinder" / ic.CORPUS, encoding="utf-8") as _fh:
        corpus = list(csv.DictReader(_fh, delimiter="\t"))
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
            for term in (*ic.WIDENED, "ovllab"):
                assert "; " not in row[term], \
                    f"{launch} {row['label']!r}: {term} holds the reference's separator"


def test_the_four_new_keys_are_named_and_none_of_them_is_in_the_harness_yet():
    """The keys are specified here and landed by #202. If one of them turns up in
    `command_effects.js`'s `KEYS` without this module noticing, the census and the harness have
    forked and `image_census.py --check` is measuring something the reference no longer needs."""
    src = HARNESS.read_text(encoding="utf-8")
    keys_block = src.split("var KEYS = [", 1)[1].split("];", 1)[0]
    for _term, key in ic.KEY_NAMES.items():
        assert f'"{key}"' not in keys_block, \
            f"{key!r} is already in the harness's KEYS; #173's pricing needs re-reading"
    assert keys_block.count('"') // 2 == 42, \
        "KEYS is no longer 42 entries, which is the count #173's pricing rests on"


# ------------- tier 5: every refusal `findings()` can make fires on a plant, and says which one
_REAL_READ = ic._read


def _row(T, launch, label):
    return next(r for r in T[launch] if r["label"] == label)


def _plant(monkeypatch, tables=None, envs=None, corpus=None):
    """Run `findings()` over deep copies with one edit planted; the shared caches stay whole."""
    T, E = copy.deepcopy(ic.tables()), copy.deepcopy(ic.envs())
    C = copy.deepcopy(_REAL_READ(ic.CORPUS))
    for edit, target in ((tables, T), (envs, E), (corpus, C)):
        if edit is not None:
            edit(target)
    monkeypatch.setattr(ic, "tables", lambda: T)
    monkeypatch.setattr(ic, "envs", lambda: E)
    monkeypatch.setattr(ic, "_read", lambda name: C if name == ic.CORPUS else _REAL_READ(name))
    return ic.findings()


def _set(launch, label, col, value):
    def edit(T):
        _row(T, launch, label)[col] = value
    return edit


def _drop_row(T):
    del T["pristine.a"][3]


def _bad_control(T):
    T["pristine.a"][0]["outcome"] = "NOPE"


def _bad_sentinel(T):
    T["armed.b"][-1]["label"] = "NOPE"


def _bad_arm_label(T):
    T["armed.a"][4]["arm"] = "pristine"


# Shape failures `return bad` early, so each is planted alone.
@pytest.mark.parametrize("edit, needle", [
    (_drop_row, "rows, expected"),
    (_bad_control, "the first row is not the control"),
    (_bad_sentinel, "the last row is not the sentinel"),
    (_bad_arm_label, "a row is labelled arm="),
])
def test_a_malformed_table_shape_is_refused_by_name(monkeypatch, edit, needle):
    bad = _plant(monkeypatch, tables=edit)
    assert any(needle in b for b in bad), bad
    assert not any("the nine rows are" in b for b in bad), "shape must short-circuit"


def _swap_label(T):
    T["pristine.a"][1]["order"] = "999"


def _not_ok(T):
    T["armed.a"][2]["outcome"] = "FAIL"


def _control_moved(T):
    T["armed.b"][0]["moved"] = "roi"


def _specimens_differ(T):
    _row(T, "pristine.b", "Scale to Fit")["roi"] = "different"


def _wrong_moved(T):
    _row(T, "armed.a", "Stop Animation")["moved"] = "-"


@pytest.mark.parametrize("edit, needle", [
    (_swap_label, "the nine rows are"),
    (_not_ok, "came back 'FAIL', not OK"),
    (_control_moved, "the control moved"),
    (_specimens_differ, "differs between specimens on roi"),
    (_wrong_moved, "the ruling says ('animate',)"),
    (_set("pristine.a", "Hide Overlay", "moved", "hideovl,roi"), "separate ONLY on hideovl"),
    (_set("pristine.a", "Hide Overlay", "hideovl", "0>0"), "Hide Overlay reads"),
    (_set("armed.a", "Show Overlay", "hideovl", "1>1"), "Show Overlay reads"),
    (_set("pristine.b", "Toggle Overlay", "hideovl", "0>0"), "Toggle Overlay reads"),
    (_set("pristine.a", "Image to Selection...", "moved", "roi0"), "must move the WIDENED roi"),
    (_set("pristine.a", "Image to Selection...", "roi", "x>y"), "does not read Roi>ImageRoi"),
    (_set("armed.a", "Image to Selection...", "moved", "roi"), "roi0 MUST move"),
    (_set("pristine.a", "Properties... ", "moved", "roi"), "rests on it moving NOTHING"),
    (_set("armed.a", "Properties... ", "moved", "-"), "expected exactly ('roi',)"),
    (_set("armed.a", "Properties... ", "roi", "name=dressed/pos=2/grp=4/sw=3/corner=6>"
          "name=dressed/pos=2/grp=4/sw=3/corner=6"), "the fill colour must go"),
    (_set("armed.b", "Properties... ", "roi", "fill=0xff0000ff>fill=null"), "must survive on BOTH"),
    (_set("armed.a", "Stop Animation", "animate", "0>0"), "Stop Animation's other arm"),
    (_set("armed.b", "Scale to Fit", "scalefit", "0>0"), "second-invocation arm"),
    (_set("armed.a", "Overlay Options...", "moved", "roi"), "must move nothing"),
    (_set("pristine.a", "Scale to Fit", "scalefit", "1>1"), "Scale to Fit must read scalefit 0>1"),
    (_set("pristine.b", "Overlay Options...", "drawlabels", "0>0"), "must read drawlabels 1>0"),
    (_set("pristine.a", "Overlay Options...", "ovllab", "x"), "the overlay's label state"),
])
def test_a_planted_deviation_in_the_tables_is_refused_by_its_own_message(monkeypatch, edit, needle):
    bad = _plant(monkeypatch, tables=edit)
    assert any(needle in b for b in bad), bad


def _leak_gone(T):
    T["armed.a"][0][ic.LEAK_TERM] = "0>0"


def _sentinel_moved(T):
    T["pristine.b"][-1]["moved"] = "roi"


def _other_term_leaks(T):
    T["armed.b"][-1]["roi"] = "leaked"


def _corner_moves(T):
    _row(T, "pristine.a", "Scale to Fit")["roi"] = "corner=1>corner=2"


@pytest.mark.parametrize("edit, needle", [
    (_leak_gone, "the leak reads control="),
    (_sentinel_moved, "the sentinel drove nothing"),
    (_other_term_leaks, "the leak is claimed to be drawlabels alone"),
    (_corner_moves, "ruling records it as inert"),
])
def test_the_leak_and_the_inert_term_refuse_a_plant(monkeypatch, edit, needle):
    bad = _plant(monkeypatch, tables=edit)
    assert any(needle in b for b in bad), bad


def test_the_two_arm_split_pin_is_checked_against_moved(monkeypatch):
    monkeypatch.setattr(ic, "BOTH_ARMS", ())
    bad = _plant(monkeypatch)
    assert any("moves in both arms = True, but BOTH_ARMS says False" in b for b in bad), bad


def test_a_row_that_moves_nothing_in_either_arm_is_refused(monkeypatch):
    moved = copy.deepcopy(ic.MOVED)
    moved["armed"]["Stop Animation"] = ()
    monkeypatch.setattr(ic, "MOVED", moved)
    bad = _plant(monkeypatch)
    assert any("moves nothing in EITHER arm" in b for b in bad), bad


def test_a_corpus_of_the_wrong_length_is_refused(monkeypatch):
    bad = _plant(monkeypatch, corpus=lambda C: C.pop())
    assert any(f"is pinned at {ic.CORPUS_ROWS}" in b for b in bad), bad


def test_a_corpus_row_with_the_wrong_label_is_refused(monkeypatch):
    def edit(C):
        C[ic.EXPECTED[0][0]]["label"] = "Properties..."
    bad = _plant(monkeypatch, corpus=edit)
    assert any("the trailing space" in b for b in bad), bad
    assert any("has no row labelled 'Properties... '" in b for b in bad), bad


def test_a_wrong_leak_row_count_is_refused(monkeypatch):
    monkeypatch.setattr(ic, "LEAK_ROWS", ic.LEAK_ROWS + 1)
    bad = _plant(monkeypatch)
    assert any("rows are claimed to follow row" in b for b in bad), bad


def test_a_nine_row_that_gained_an_observable_is_refused(monkeypatch):
    def edit(C):
        next(r for r in C if r["label"] == "Hide Overlay")["obs_a"] = "wins=1"
    bad = _plant(monkeypatch, corpus=edit)
    assert any("is no longer an empty cell" in b for b in bad), bad


@pytest.mark.parametrize("edit, needle", [
    (lambda E: E["armed.a"].__setitem__("arm", "pristine"), "the env table's `arm` reads"),
    (lambda E: E["pristine.b"].__setitem__("specimen", "a"), "the env table's `specimen` reads"),
    (lambda E: E["armed.b"].__setitem__("reset restored drawlabels", "yes"),
     "must record the leak as NO"),
])
def test_a_planted_env_table_is_refused(monkeypatch, edit, needle):
    bad = _plant(monkeypatch, envs=edit)
    assert any(needle in b for b in bad), bad
