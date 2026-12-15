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

import copy
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import options_census as oc

REPO = pathlib.Path(__file__).resolve().parent.parent
INSTRUMENT = REPO / "tools" / "options_census.js"
HARNESS = REPO / "tools" / "command_effects.js"


def source() -> str:
    return open(INSTRUMENT, encoding="utf-8").read()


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
    src = open(HARNESS, encoding="utf-8").read()
    keys_block = src[src.index("var KEYS = ["):]
    keys_block = keys_block[:keys_block.index("];")]
    assert keys_block.count('"') // 2 == 42, "KEYS has moved; #202 owns that re-take"
    for candidate in ("img.opts", "img.printer", "img.meas", "img.shortcuts", "img.startup"):
        assert candidate not in keys_block


@pytest.mark.parametrize("term", oc.TERMS)
def test_each_term_has_a_named_owner(term):
    assert oc.OWNER.get(term)


# ------------------------------------- tier 5: every complaint `findings()` can make is planted
# A complaint nothing ever provokes is a guaranteed mutation survivor. Each case below plants ONE
# fault into a private deep copy of the committed tables (never the shared ones) and asserts the
# specific complaint, so deleting that clause -- or its tag -- fails exactly one case. The
# machine-independent scaffolding: `IJ_SRC` points at a scratch tree and `bit_names` is a stub, so
# the verdicts are the same with or without `build/ij1src`.
_BIT_NAMES = ({1 << 22: "RUN_SOCKET_LISTENER", 1 << 24: "ROTATE_YZ", 1 << 25: "FLIP_XZ"},
              {1 << 11: "IGNORE_RESCALE_SLOPE", 1 << 13: "FIXED_DICOM_SCALING"})

_GOOD_FUNCTIONS = (
    "\tvoid saveSettings() {\n"
    "\t\ta = Prefs.requireControlKey; b = Prefs.pointAutoMeasure;\n"
    "\t}\n"
    "\tvoid restoreSettings() {\n"
    "\t\tImageConverter.setDoScaling(a); IJ.setDebugMode(b);\n"
    "\t\tAnalyzer.setMeasurements(c); FloatBlitter.divideByZeroValue = d;\n"
    "\t}\n"
)


def _row(T, key, label):
    return next(r for r in T[key] if r["label"] == label)


def _plant(monkeypatch, tmp_path, *, tables=None, envs=None, corpus=None, consts=None,
           functions=_GOOD_FUNCTIONS):
    """Run `findings()` against deep copies mutated by the given callables."""
    real_t, real_e, real_read = oc.tables(), oc.envs(), oc._read
    T, E = copy.deepcopy(real_t), copy.deepcopy(real_e)
    if tables:
        tables(T)
    if envs:
        envs(E)
    (tmp_path / "macro").mkdir()
    (tmp_path / "macro" / "Functions.java").write_text(functions, encoding="utf-8")
    monkeypatch.setattr(oc, "IJ_SRC", tmp_path)
    monkeypatch.setattr(oc, "bit_names", lambda: _BIT_NAMES)
    monkeypatch.setattr(oc, "tables", lambda: T)
    monkeypatch.setattr(oc, "envs", lambda: E)
    for name, value in (consts or {}).items():
        monkeypatch.setattr(oc, name, value)
    if corpus:
        def read(name):
            rows = copy.deepcopy(real_read(name))
            if name == oc.CORPUS:
                corpus(rows)
            return rows
        monkeypatch.setattr(oc, "_read", read)
    return oc.findings()


def _set(key, label, col, value):
    def go(T):
        _row(T, key, label)[col] = value
    return go


def _drop_row(key):
    def go(T):
        T[key].pop(3)
    return go


def _set_idx(key, idx, col, value):
    def go(T):
        T[key][idx][col] = value
    return go


def _env(key, what, value):
    def go(E):
        E[key][what] = value
    return go


def _corpus_label(i, col, value):
    def go(rows):
        rows[i][col] = value
    return go


def _corpus_by_label(label, col, value):
    def go(rows):
        next(r for r in rows if r["label"] == label)[col] = value
    return go


_BAD = "x>y"
_TABLE_FAULTS = {
    # ---- shape (each returns early, so each is its own call)
    "rows-count": (_drop_row("pristine.a"), "rows, expected"),
    "no-control": (_set_idx("pristine.a", 0, "outcome", "X"), "the first row is not the control"),
    "no-sentinel": (_set_idx("pristine.a", -2, "label", "X"), "is not the sentinel"),
    "no-restore": (_set_idx("pristine.a", -1, "outcome", "X"), "is not the restore probe"),
    "mislabelled": (_set_idx("pristine.a", 3, "arm", "zz"), "a row is labelled arm='zz'"),
    # ---- the seven, the control, the invariance
    "order": (_set_idx("pristine.a", 1, "order", "999"), "the seven rows are"),
    "outcome": (_set("pristine.a", "DICOM...", "outcome", "FAIL"), "came back 'FAIL', not OK"),
    "control-moved": (_set_idx("pristine.a", 0, "moved", "opts"), "the control moved 'opts'"),
    "moved": (_set("pristine.a", "Page Setup...", "moved", "opts"),
              "moved ('opts',), the ruling says ('printer',)"),
    # ---- the digest question
    "digest-covers": (_set("pristine.a", "Page Setup...", "moved", "printer,opts"),
                      "the proposed digest moves for"),
    "digest-blind": (_set("pristine.a", "Page Setup...", "moved", "printer,opts"),
                     "moved the digest, so its product is not outside"),
    "digest-partial": (_set("armed.a", "Conversions...", "moved", "opts"),
                       "must also move ('prefsx', 'conv')"),
    # ---- per-row arms
    "page-bare": (_set("pristine.a", "Page Setup...", "printer", _BAD),
                  "Page Setup...'s bare arm must flip `center`"),
    "page-armed": (_set("armed.a", "Page Setup...", "printer", _BAD),
                   "Page Setup...'s other arm must set sc=50"),
    "page-center": (_set("armed.a", "Page Setup...", "printer",
                         "a>sc=50/bd=1/ct=0/lb=1/ps=1/rt=1/as=1"),
                    "with `center` in the options string it must NOT move"),
    "conv-bare": (_set("pristine.a", "Conversions...", "conv", _BAD),
                  "Conversions... must flip ImageConverter.doScaling 1>0"),
    "conv-weighted": (_set("armed.a", "Conversions...", "conv", _BAD),
                      "the weighted arm must set ColorProcessor's weights"),
    "conv-prefsx": (_set("armed.a", "Conversions...", "prefsx", _BAD),
                    "must set calibrateConversions and fullRange16bitInversions"),
    "dicom-identity": (_set("pristine.a", "DICOM...", "moved", "opts"),
                       "DICOM... must move NOTHING"),
    "dicom-float": (_set("armed.a", "DICOM...", "prefsx", _BAD),
                    "openDicomsAsFloat must go 0>1"),
    "dicom-bits": (_set("armed.a", "DICOM...", "opts", "0/0>0/0"),
                   "DICOM...'s other arm must set ROTATE_YZ"),
    "misc-bare": (_set("pristine.a", "Misc...", "opts", "549601296/2>549601296/2"),
                  "Misc...'s bare arm must move RUN_SOCKET_LISTENER 1>0"),
    "misc-ijx": (_set("armed.a", "Misc...", "ijx", _BAD),
                 "the other arm must set both IJ statics"),
    "misc-divzero": (_set("armed.a", "Misc...", "divzero", _BAD),
                     "divide=0 must reach FloatBlitter.divideByZeroValue"),
    "startup-bare": (_set("pristine.a", "Startup...", "startup", "x"),
                     "Startup... must move nothing"),
    "startup-armed": (_set("armed.a", "Startup...", "startup", "x"),
                      "the row must write it back at 0 bytes"),
    "startup-how": (_set("armed.a", "Startup...", "armed_how", "x"),
                    "the armed_how column must say the file was deleted"),
    "meas-bare": (_set("pristine.a", "Set Measurements...", "meas", _BAD),
                  "systemMeasurements must go 19>0"),
    "meas-title": (_set("pristine.a", "Set Measurements...", "meas", "m=19/p=3>m=0/p=3"),
                   "redirectTitle must go empty>None"),
    "meas-armed": (_set("armed.a", "Set Measurements...", "meas", _BAD),
                   "the other arm must reach m=147"),
    "shortcuts-start": (_set_idx("pristine.a", 0, "shortcuts", _BAD),
                        "Menus.pluginsPrefs must hold 4 entries"),
    "shortcuts-one": (_set("pristine.a", "Remove Shortcut...", "shortcuts", _BAD),
                      "the bare arm must remove exactly one"),
    "shortcuts-which": (_set("pristine.a", "Remove Shortcut...", "shortcuts", "n=4/x>n=3/x"),
                        "the entry removed must be '*PNG...[0]'"),
    "shortcuts-armed": (_set("armed.a", "Remove Shortcut...", "shortcuts", _BAD),
                        "`remove ` must empty the Vector"),
    # ---- the leak, the repair, the anomaly
    "leak-terms": (_set_idx("pristine.a", 0, "drawlab", "0"),
                   "the terms that leak past reset() are"),
    "sentinel-moved": (_set_idx("pristine.a", -2, "moved", "opts"),
                       "the sentinel drove nothing"),
    "restore-residue": (_set_idx("pristine.a", -1, "drawlab", "0"),
                        "after restoreStatics() the terms still differing"),
    "restore-moved": (_set_idx("pristine.a", -1, "moved", "opts"),
                      "the restore probe drove nothing"),
    "restore-note": (_set_idx("pristine.a", -1, "note", "x"),
                     "the restore probe's note must carry"),
    "debug-survives": (_set("armed.a", "Startup...", "ijx", _BAD),
                       "IJ.debugMode must still be set on the Startup... row"),
    "debug-asymmetry": (_set("armed.a", "Set Measurements...", "ijx", _BAD),
                        "by the next row IJ.debugMode is false"),
}


@pytest.mark.parametrize("case", sorted(_TABLE_FAULTS))
def test_each_table_fault_draws_its_own_complaint(case, monkeypatch, tmp_path):
    mutate, expect = _TABLE_FAULTS[case]
    got = _plant(monkeypatch, tmp_path, tables=mutate)
    assert any(expect in msg for msg in got), f"{expect!r} not in {got!r}"


def test_the_scaffolding_itself_is_clean(monkeypatch, tmp_path):
    """Every planted case rests on this: with nothing planted the stubbed run is empty, so a
    complaint in a case is the plant's and not the scaffold's."""
    assert _plant(monkeypatch, tmp_path) == []


def test_a_one_term_leak_set_is_refused_for_every_term_a_row_moves(monkeypatch, tmp_path):
    leaks = dict(oc.LEAKS, pristine=tuple(t for t in oc.LEAKS["pristine"] if t != "printer"))
    got = _plant(monkeypatch, tmp_path, consts={"LEAKS": leaks})
    assert any("printer is moved by a row and is not in the leak set" in m for m in got)


def test_the_specimen_pair_must_agree_on_a_column_other_than_spec_and_ms(monkeypatch, tmp_path):
    got = _plant(monkeypatch, tmp_path, tables=_set("pristine.b", "DICOM...", "note", "other"))
    assert any("'DICOM...' differs between specimens on note" in m for m in got)


_ENV_FAULTS = {
    "arm": (_env("armed.a", "arm", "zz"), "the env table's `arm` reads 'zz'"),
    "specimen": (_env("armed.a", "specimen", "zz"), "the env table's `specimen` reads 'zz'"),
    "tally": (_env("armed.a", "restoreStatics()", "0 restored"), "restoreStatics() reports"),
    "file": (_env("armed.a", "startup macro restored", "no"),
             "does not say it was put back"),
    "leak": (_env("armed.a", "terms that leak past reset()", "x"),
             "the env table's leak line reads 'x'"),
}


@pytest.mark.parametrize("case", sorted(_ENV_FAULTS))
def test_each_env_table_fault_draws_its_own_complaint(case, monkeypatch, tmp_path):
    mutate, expect = _ENV_FAULTS[case]
    got = _plant(monkeypatch, tmp_path, envs=mutate)
    assert any(expect in msg for msg in got), f"{expect!r} not in {got!r}"


_CORPUS_FAULTS = {
    "rows": (lambda rows: rows.pop(), "this reader is pinned at 424"),
    "label": (_corpus_label(86, "label", "Zzz"), "row 86 is 'Zzz', this reader expects"),
    "absent": (_corpus_label(86, "label", "Zzz"), "has no row labelled 'Page Setup...'"),
    "observable": (_corpus_by_label("DICOM...", "obs_a", "seen"),
                   "'DICOM...' is no longer an empty cell"),
    "tier": (_corpus_by_label("DICOM...", "tier", "x"), "'DICOM...' is tiered 'x'"),
}


@pytest.mark.parametrize("case", sorted(_CORPUS_FAULTS))
def test_each_corpus_fault_draws_its_own_complaint(case, monkeypatch, tmp_path):
    mutate, expect = _CORPUS_FAULTS[case]
    got = _plant(monkeypatch, tmp_path, corpus=mutate)
    assert any(expect in msg for msg in got), f"{expect!r} not in {got!r}"


def test_a_stale_leak_reach_is_refused(monkeypatch, tmp_path):
    got = _plant(monkeypatch, tmp_path, consts={"LEAK_REACH": 1})
    assert any("leak in the reference's arm reach 1034 rows" in m for m in got)


_FUNCTION_FAULTS = {
    "not-captured": (_GOOD_FUNCTIONS.replace("Prefs.requireControlKey", "Prefs.other"),
                     "saveSettings() no longer captures 'requireControlKey'"),
    "now-restored": (_GOOD_FUNCTIONS.replace("FloatBlitter.divideByZeroValue = d;",
                                             "Prefs.pointAutoMeasure = d;"),
                     "restoreSettings() now restores 'pointAutoMeasure'"),
    "lost-a-term": (_GOOD_FUNCTIONS.replace("IJ.setDebugMode(b);", ""),
                    "restoreSettings() no longer contains 'IJ.setDebugMode'"),
    "gained-a-term": (_GOOD_FUNCTIONS.replace("(c);", "(c); Printer.x();"),
                      "restoreSettings() now mentions 'Printer'"),
}


@pytest.mark.parametrize("case", sorted(_FUNCTION_FAULTS))
def test_each_ij1_restore_list_fault_draws_its_own_complaint(case, monkeypatch, tmp_path):
    text, expect = _FUNCTION_FAULTS[case]
    got = _plant(monkeypatch, tmp_path, functions=text)
    assert any(expect in msg for msg in got), f"{expect!r} not in {got!r}"
