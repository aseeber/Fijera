"""Seven rows of statics and preference keys, ten terms, and the digest the ruling refuses.

[#174](https://github.com/aseeber/PyFiji/issues/174). `tools/options_census.js` is the instrument
and its header owns the ruling; `tools/options_census.py --check` holds the four committed tables
to it. This module is the part a `--check` cannot be: it plants the ways the ruling could rot.

FOUR TIERS
==========
1. **The ruling holds.** One call to `options_census.findings()`, which is every claim the four
   tables are supposed to carry, and it must come back empty.
2. **The refusal is falsifiable, and this is the tier that matters most.** #174 proposed one
   `Prefs.saveOptions` digest for three rows and this answer refuses it. A refusal needs a check
   that fails when the method stops working: the digest term must be *live* (it moves for the
   rows it does cover, so "it did not move" means something), and it must be the ROW rather than
   the instrument that decides -- so the three rows it does cover are asserted to move it and the
   four it cannot are asserted not to.
3. **The repair is asserted against the control, not against a label.** A `<reset+restore>` row
   that agreed with the sentinel rather than the control would be a repair that did nothing while
   every per-row assertion stayed green, so the residue is checked term by term, and the leak it
   repairs is checked to be non-empty first -- a repair of nothing is not a repair.
4. **The two hazards the instrument documents are enforced in live code**, not only described:
   every armed options string ends with a space (`GenericDialog.isMatch` searches for `" key "`),
   and the launch that deletes a file in the Fiji install restores it in a `finally`.
"""
from __future__ import annotations

import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import options_census as oc                                        # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "options_census.js"
HARNESS = REPO / "tools" / "command_effects.js"


def source() -> str:
    return io.open(INSTRUMENT, encoding="utf-8").read()


# ------------------------------------------------------------------ tier 1: the ruling holds
def test_the_committed_tables_say_what_the_ruling_says_they_say():
    assert oc.findings() == []


def test_four_launches_and_no_two_of_them_are_the_same_reading():
    tables = oc.tables()
    assert set(tables) == set(oc.LAUNCHES) == {"pristine.a", "pristine.b", "armed.a", "armed.b"}
    # Same arm, different specimen: identical but for `spec` and `ms` -- the invariance claim,
    # which `findings()` already asserts. Different arm, same specimen: the `moved` columns must
    # NOT all agree, or the second arm bought nothing and four launches were two.
    for spec in oc.SPECIMENS:
        p = [r["moved"] for r in tables[f"pristine.{spec}"]]
        a = [r["moved"] for r in tables[f"armed.{spec}"]]
        assert p != a, f"specimen {spec}: the two arms read identically, so the arm bought nothing"


def test_every_one_of_the_seven_has_a_cell_in_at_least_one_arm():
    """The point of the ticket. A row that moves nothing in EITHER arm is unanswered."""
    unanswered = [label for label in oc.SEVEN
                  if not oc.MOVED["pristine"][label] and not oc.MOVED["armed"][label]]
    assert unanswered == [], f"#174 is not answered for {unanswered}"


def test_two_of_the_seven_have_no_cell_in_the_references_own_arm():
    """`DICOM...` and `Startup...` are identity arms where the reference stands, and that is a
    finding rather than a gap -- it is what makes #148 right about both of them. Pinned so a
    later re-take that gives them a cell has to say why."""
    empty = tuple(label for label in oc.SEVEN if not oc.MOVED["pristine"][label])
    assert empty == ("DICOM...", "Startup...")


# --------------------------------------------- tier 2: the refusal has to be able to be wrong
def test_the_digest_term_is_live_so_a_still_cell_means_something():
    """`opts` must move for at least one row in each arm. If it never moved anywhere, "the
    digest does not reach these rows" would be indistinguishable from a broken accessor."""
    for arm in oc.ARMS:
        assert oc.DIGEST_COVERS[arm], f"{arm}: the digest never moves, so the refusal is untested"
    tables = oc.tables()
    for k, rows in tables.items():
        arm = k.split(".")[0]
        moved = [r["label"] for r in rows[1:-2] if "opts" in (r["moved"] or "").split(",")]
        assert tuple(moved) == oc.DIGEST_COVERS[arm]
        for r in rows:
            assert re.fullmatch(r"\d+/\d+>\d+/\d+", r["opts"]), \
                f"{k}: {r['label']!r} has an unreadable opts cell {r['opts']!r} -- a digest that " \
                f"cannot be parsed cannot be shown not to move"


def test_the_rows_the_digest_cannot_see_are_the_ones_whose_product_is_not_in_prefs():
    """Four of the seven, and the reason is checkable from the term owners rather than asserted:
    each writes a class `Prefs.saveOptions` never names."""
    for label in oc.DIGEST_BLIND:
        for arm in oc.ARMS:
            assert label not in oc.DIGEST_COVERS[arm]
            terms = oc.MOVED[arm][label]
            assert "opts" not in terms
    # And each of those rows moves SOMETHING, or "the digest cannot see it" is vacuous.
    for label in oc.DIGEST_BLIND:
        assert oc.MOVED["pristine"][label] or oc.MOVED["armed"][label]


def test_the_three_rows_the_digest_does_see_also_move_a_term_it_cannot():
    """This is what makes the answer "does not reach" rather than "coarse". If the digest were
    merely coarse, the three `Options` rows would be fully covered by it."""
    for label in ("Conversions...", "DICOM...", "Misc..."):
        extra = set(oc.MOVED["armed"][label]) - {"opts"}
        assert extra, f"{label!r} moves only the digest, so the digest would suffice for it"


def test_the_startup_gap_is_proved_by_the_deletion_the_ruling_prescribed():
    """`Startup...`'s ruling asked for exactly this re-drive and made it the test of its own
    residual doubt. Both halves must hold, or the answer is half an answer."""
    tables = oc.tables()
    for spec in oc.SPECIMENS:
        p = {r["label"]: r for r in tables[f"pristine.{spec}"]}["Startup..."]
        a = {r["label"]: r for r in tables[f"armed.{spec}"]}["Startup..."]
        assert p["startup"] == "0b>0b" and p["moved"] == "-"
        assert a["startup"] == "->0b" and a["moved"] == "startup"


# ------------------------------------------- tier 3: the repair, against the control and not a label
def test_the_leak_is_measured_against_the_control_and_is_not_empty():
    """A repair of nothing is not a repair, so the leak has to be real first. And the reading is
    the SENTINEL's before-value against the CONTROL's -- a row's own before/after pair cannot see
    a leak, which is `CONTEXT.md`'s hundred-and-nineteenth caution as an assertion."""
    tables = oc.tables()
    for k, rows in tables.items():
        arm = k.split(".")[0]
        leaked = tuple(t for t in oc.TERMS if rows[0][t] != rows[-2][t])
        assert leaked == oc.LEAKS[arm]
        assert len(leaked) >= 5, f"{k}: only {len(leaked)} terms leak; the ruling rests on more"


def test_the_repair_returns_every_term_to_the_controls_reading():
    tables = oc.tables()
    for k, rows in tables.items():
        residue = tuple(t for t in oc.TERMS if rows[0][t] != rows[-1][t])
        assert residue == oc.RESTORE_RESIDUE, f"{k}: {residue} still differ after the restore"


def test_the_restore_row_is_not_merely_agreeing_with_the_sentinel():
    """The failure this guards is a restore that did nothing: the probe would then read what the
    sentinel read, and every per-row assertion above would still pass."""
    tables = oc.tables()
    for k, rows in tables.items():
        arm = k.split(".")[0]
        differs = [t for t in oc.LEAKS[arm] if rows[-1][t] != rows[-2][t]]
        assert sorted(differs) == sorted(oc.LEAKS[arm]), \
            f"{k}: the restore probe agrees with the sentinel on {set(oc.LEAKS[arm]) - set(differs)}"


def test_the_repair_is_one_call_plus_an_enumerated_remainder_and_both_halves_are_in_the_code():
    """The split is the finding. `Prefs.loadOptions()` is ij1's own re-derivation of 41 booleans
    from the table `restorePrefs()` already restores; everything else is written one at a time,
    because nothing in ij1 puts it back."""
    src = source()
    assert 'getDeclaredMethod("loadOptions")' in src
    assert src.count("note(") >= oc.ENUMERATED_WRITES, \
        "restoreStatics() has fewer accounted writes than the ruling prices"
    # Every term must be reachable by the restore, and the two that need a non-field route must
    # use it: `IJ.setDebugMode` reverts `LogStream.redirectSystem`, and the shortcut Vector is
    # mutated in place because `Menus.savePreferences` closes over that object.
    assert "IJ.setDebugMode(BASE.debug)" in src
    assert "removeAllElements()" in src
    assert "field(\"ij.IJ\", \"debugMode\"" not in src.split("function restoreStatics")[1], \
        "the debug restore must be the setter, not a field write"


def test_the_reach_of_the_leak_is_derived_from_the_corpus_and_not_typed():
    corpus = oc._read(oc.CORPUS)
    reach = sum(len(corpus) - 1 - i for i, label in oc.EXPECTED
                if set(oc.MOVED["pristine"][label]) & set(oc.LEAKS["pristine"]))
    assert reach == oc.LEAK_REACH
    # And it must be bigger than #173's single term, or "seven rows cost more than one" is prose.
    assert reach > 178


# ------------------------------------------------- tier 4: the hazards, enforced in live code
def test_every_armed_options_string_ends_with_a_space():
    """`GenericDialog.isMatch` searches for `" key "` and `IJ.run` passes the options string
    verbatim, so a checkbox token at the very end never matches. A trailing space is the fix and
    a comment is not: this is the check that keeps the six armed arms real."""
    src = source()
    block = src[src.index("var ROWS = ["):]
    block = block[:block.index("\n];")]
    armed = re.findall(r'"((?:[a-z_0-9-]+(?:=[^"\s]+)?\s)+)"', block)
    assert len(armed) == 6, f"found {len(armed)} armed options strings, expected six: {armed!r}"
    for s in armed:
        assert s.endswith(" "), f"armed options string {s!r} does not end with a space"
    # `Startup...` is the seventh row and its other arm is the absence of a file, not a string --
    # so six strings and one empty, and the empty one has to stay findable.
    assert '     ""],' in block, "Startup...'s empty armed slot is gone from ROWS"


def test_the_launch_puts_back_the_file_it_deletes_whatever_happens():
    """The armed arm deletes a file in the Fiji install. The restore must be in the `finally`,
    not only on the happy path -- a launch that dies must not leave the desktop changed."""
    src = source()
    tail = src[src.index("} finally {"):]
    assert "restoreStartupMacro()" in tail
    assert "startup macro restored" in tail
    # And the backup has to be taken before the arm that deletes the file can run: the call sits
    # in the walk's preamble and every `armFor` is after it.
    walk = src[src.index("// ------------------------------------------"
                         "---------------------- the walk"):]
    assert walk.index("backupStartupMacro()") < walk.index("armFor(")


def test_both_environment_variables_are_required_and_neither_is_defaulted():
    """A default would make one of the four launches indistinguishable from a launch whose
    environment did not arrive -- and `session_witness.py --sweep` reads the refusal as `threw`,
    which is the honest outcome for an instrument that needs an arm nobody gave it."""
    src = source()
    for var in ("PYFIJI_OC_ARM", "PYFIJI_OC_SPECIMEN"):
        assert f'System.getenv("{var}")' in src
        assert f"{var} must be" in src
    assert "IllegalStateException" in src


def test_the_table_names_are_spelled_out_so_the_witness_can_attribute_them():
    """#172's lesson, and #173 followed it: a composed filename needs a `RENAMED` entry in
    `session_witness.py` before the sweep can say which instrument wrote which table."""
    src = source()
    for arm in oc.ARMS:
        for spec in oc.SPECIMENS:
            assert f'"options-census.{arm}.{spec}.tsv"' in src
            assert f'"options-census-env.{arm}.{spec}.tsv"' in src


def test_the_free_text_terms_cannot_spell_the_next_keys_marker():
    """`command_effects_join.parse_terms` cuts each value at the next key's marker, and a
    shortcut entry is user text -- `Menus.pluginsPrefs` holds whatever an installed plugin's
    command is called. `safe()` is what makes `"; img.x="` unspellable."""
    src = source()
    body = src[src.index("function safe(s)"):]
    body = body[:body.index("\n}")]
    assert "[;=]" in body and "replace" in body
    for k, rows in oc.tables().items():
        for r in rows:
            for t in oc.TERMS:
                assert "; " not in r[t], f"{k}: {r['label']!r} {t} cell can be mis-cut: {r[t]!r}"


def test_the_four_new_keys_are_not_yet_in_the_harness():
    """Every term here is a candidate key and none has landed. If one appears in `KEYS` without
    `reset()` growing a restore for it, this test is the thing that says so."""
    src = io.open(HARNESS, encoding="utf-8").read()
    keys_block = src[src.index("var KEYS = ["):]
    keys_block = keys_block[:keys_block.index("];")]
    assert keys_block.count('"') // 2 == 42, "KEYS has moved; #202 owns that re-take"
    for candidate in ("img.opts", "img.printer", "img.meas", "img.shortcuts", "img.startup"):
        assert candidate not in keys_block


@pytest.mark.parametrize("term", oc.TERMS)
def test_each_term_has_a_named_owner(term):
    assert term in oc.OWNER and oc.OWNER[term]
