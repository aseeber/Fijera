"""Prose that claims a pin's value, and the gates that keep the check off quoted history —
[#241](https://github.com/aseeber/PyFiji/issues/241).

`tools/prose_pins.py` is the third checkable class of count claim this repo has found.
`docs/wayfinder/the-stale-count.md` §3 refused the general one on a measurement — 710
disagreements, 2 real — and §7 weighed a forbidden-spelling sweep and declined it because
*"a pattern broad enough to catch the ninth is a pattern that fires on quoted history."*

WHAT THIS FILE IS FOR
=====================
Three things, and the second is the one the tool would be worthless without:

* **each `check()` clause has a test that plants a fault only it catches**, asserting the tag
  rather than the exit code — `docs/agents/testing-instruments.md`'s house rule, because a
  test that asserts a non-zero exit cannot tell one clause from another.
* **each gate has a test naming the false positive it was measured to remove.** The gates are
  not taste: the loose pattern raised 60 alarms for one real defect over this tree, and every
  gate below took a specific one of those away. A gate whose false positive nobody recorded is
  a gate somebody deletes next year.
* **the exclusion of the past tense is asserted here rather than left to the regex**, because
  it is a *contract with documents* — write a dated claim in the past tense and this ratchet
  leaves it alone — and a contract nothing tests is a comment.

Every test is offline and synthetic apart from the three that read the real tree, which are
named for it: the population floor, the live green, and the regression on the defect that
motivated the ticket.
"""
from __future__ import annotations

import copy
import functools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import prose_pins as pp

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The two whole-tree scans. Each reads every tracked file (`git ls-files`, then a parse or a
#: regex pass) and is a function of the live tree and of the helpers in `prose_pins` alone.
#: Most of this module's runtime was paying for the same two answers a dozen times over.
_LIVE_SCANS = ("pins", "claims")


def _what_a_scan_reads() -> tuple[tuple[int, ...], tuple]:
    """The identity of every function, path, pattern and constant in `prose_pins`, plus refs.

    A test that swaps a helper or a module global changes this, so it misses the cache and
    reaches the real scan with its swap in place. The strong refs are held beside the key so
    CPython cannot hand a freed object's address to a later swap and alias the entry.
    """
    objs = tuple(v for v in vars(pp).values()
                 if callable(v) or isinstance(v, (pathlib.Path, tuple, str))
                 or hasattr(v, "pattern"))
    return tuple(id(v) for v in objs), objs


def _is_the_live_call(args: tuple, kwargs: dict) -> bool:
    """True when the call hands the scan nothing synthetic: no corpus, no paths, no tmp root."""
    return not args and set(kwargs) <= {"root"} and kwargs.get("root") in (None, ROOT)


def _memoised(real):
    """`real()` over the live tree, answered on a repeat from a deep copy of the first answer.

    Any argument other than the default root goes straight to the real function, so every
    planted corpus, `paths=` list and `tmp_path` root still runs the real scan. Every hit is a
    deep copy, so no test can taint another through a result.
    """
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        if not _is_the_live_call(args, kwargs):
            return real(*args, **kwargs)
        key, refs = _what_a_scan_reads()
        if key not in seen:
            seen[key] = (refs, real())
        return copy.deepcopy(seen[key][1])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _scan_the_live_tree_once():
    patch = pytest.MonkeyPatch()
    for name in _LIVE_SCANS:
        patch.setattr(pp, name, _memoised(getattr(pp, name)))
    yield
    patch.undo()


def tags(a, **kw):
    """The tag of each finding — what a reader could grep for, and what a test asserts."""
    return {f.split(":", 1)[0].split(" ", 1)[0] for f in pp.findings(a, **kw)}


def tick(text):
    """A backtick, spelled `~` in this file's source — so this file is not its own first hit.

    `prose_pins` reads every **tracked** file as text, and this file is tracked, so a fixture
    that spells a claim the way a document would *is* one. That is not hypothetical: while
    `tests/test_prose_pins.py` was untracked it sat outside `tracked()`'s `git ls-files`
    corpus, so the tool never read it and `--check` was green; the commit that landed #241
    put it in the corpus and eleven fixtures below were read as live claims at once. A tool
    that counts the tree cannot be validated by a session that never adds itself to the tree.

    `tools/redaction_sweep.py` records the same defect and the same fix — *"WHY THE TERMS ARE
    SPELLED IN HALVES: so this file is not its own first hit and can be swept exactly like
    everything else. Exempting the sweep from the sweep is the one exemption that would hide
    a leak in the file nobody else checks."* Excluding this path from `tracked()` was the
    other option and is that exemption; deferring the tick to run time is not.

    The fixtures keep their shape and their assertions are unchanged — only the tick moves.
    The **docstrings** here are deliberately left spelling real backticks: they make claims
    that are true, or dated in the past tense, and the tool is supposed to read them and pass.
    """
    return text.replace("~", "`")


def one(text, path="docs/synthetic.md"):
    """One claim's worth of synthetic corpus. `~` becomes a backtick — see `tick`."""
    return pp.claims(corpus=[(path, tick(text))])


def module(tmp_path, source, name="synthetic_pins.py"):
    """A real module on disk, so `pins` parses rather than being handed a dict."""
    (tmp_path / name).write_text(source, encoding="utf-8")
    return pp.pins(paths=[name], root=tmp_path)


# ------------------------------------------------------------------ the oracle side
def test_a_module_level_integer_is_a_pin(tmp_path):
    assert module(tmp_path, "ROWS = 1278\n") == {"ROWS": {("synthetic_pins.py", 1278)}}


def test_a_lowercase_name_is_not_a_pin(tmp_path):
    assert module(tmp_path, "rows = 1278\n") == {}


def test_a_non_integer_is_not_a_pin(tmp_path):
    assert module(tmp_path, 'NAME = "1278"\nRATIO = 1.5\n') == {}


def test_a_bool_is_not_a_pin(tmp_path):
    """`True` is an `int` in Python, and a pin of 1 that reads as `True` is nobody's claim."""
    assert module(tmp_path, "FLAG = True\n") == {}


def test_an_annotated_assignment_is_a_pin(tmp_path):
    assert module(tmp_path, "ROWS: int = 42\n")["ROWS"] == {("synthetic_pins.py", 42)}


def test_a_pin_inside_a_function_is_not_module_level(tmp_path):
    assert module(tmp_path, "def f():\n    ROWS = 1278\n    return ROWS\n") == {}


def test_an_expression_pin_contributes_the_total_and_its_literals(tmp_path):
    """`ROWS_WITH_INSTALL = 1278 + ROI_POPUP_LEAVES` — both readings, and both are needed.

    Without the evaluated total a document quoting 1286 would read as stale; without the
    literal, `tree-closed.md`'s claim of 1274 could not have been caught at all.
    """
    got = module(tmp_path, "LEAVES = 8\nROWS = 1278 + LEAVES\n")
    assert {v for _m, v in got["ROWS"]} == {1278, 1286}


def test_an_expression_naming_something_unresolvable_still_yields_its_literals(tmp_path):
    got = module(tmp_path, "ROWS = 1278 + SOMETHING_ELSEWHERE\n")
    assert {v for _m, v in got["ROWS"]} == {1278}


def test_the_real_tree_has_the_pin_the_ticket_turned_on():
    """`ROWS_WITH_INSTALL` is an expression pin, which is why it needed the branch above."""
    live = pp.pins()
    assert {v for _m, v in live["ROWS_WITH_INSTALL"]} == {1278, 1286}


# ------------------------------------------------------------------ gate 1: backticks
def test_a_claim_needs_backticks_so_an_assignment_is_not_one():
    """Why reading `.py` files as text is safe: code has no backticks."""
    assert one("ROWS_WITH_INSTALL = 1278\n") == []
    assert len(one("~ROWS_WITH_INSTALL~ = 1278\n")) == 1


# ------------------------------------------------------------------ gate 2: the copula
def test_a_number_merely_near_the_symbol_is_not_a_claim():
    """MEASURED false positive: `SETUP_DIALOG_ROWS` 75 instead of 76, in the-macro-fork.md.

    That prose reports a defect — the tool said 75 where ij1 admits 76 — and the file's own
    76 is right. Without this gate the loose pattern read 203 candidates where 27 are claims.
    """
    assert one("reach a line ij1 admits it to — ~SETUP_DIALOG_ROWS~ 75 instead of 76.") == []


def test_the_past_tense_is_deliberately_not_checked():
    """The contract with documents: date a claim and this ratchet leaves it alone.

    Measured: **zero** of the real tree's checkable claims use `was`, so the exclusion costs
    nothing — and `tree-closed.md`'s own corrected sentence relies on it, because
    `ROWS_WITH_INSTALL` really did stand at 1274 at #76.
    """
    assert one("~ROWS_WITH_INSTALL~ was **1274** at #76.") == []
    assert one("~ROWS_WITH_INSTALL~ stood at **1274** at #76.") == []
    assert len(one("~ROWS_WITH_INSTALL~ is **1274**.")) == 1


def test_the_present_tense_copulas_all_read():
    for copula in ("is", "reads", "holds", "=", "=="):
        assert len(one(f"~ROWS~ {copula} 1278.")) == 1, copula


def test_a_copula_followed_by_now_still_reads():
    assert len(one("~ROWS~ is now 1278.")) == 1


# ------------------------------------------------------------------ gate 3: quantifiers
def test_a_quantified_symbol_is_a_claim_about_the_value_at_it_not_about_it():
    """MEASURED false positive: *"with `oldWidth == 0` every `CENTER` is 234"*, roi-bounds.md.

    `generic_dialog.CENTER` is 1; the sentence is about the value **at** centre. Two things
    are wrong with that match and this gate catches the general one.
    """
    for quantifier in ("every", "each", "any"):
        assert one(f"with oldWidth == 0 {quantifier} ~CENTER~ is 234.") == [], quantifier
    assert len(one("~CENTER~ is 234.")) == 1


# ------------------------------------------------------------------ gate 4: "instead"
def test_a_value_named_as_the_wrong_one_is_not_a_claim():
    assert one("~SETUP_DIALOG_ROWS~ is 75 instead of 76.") == []


# ------------------------------------------------------------------ the symbol pattern
def test_the_symbol_match_is_case_sensitive_and_that_is_not_a_detail():
    """`re.I` here took the residue from 11 claims to 117 while leaving `checkable` at 47.

    The gate still worked; the *count of what carries no oracle* became meaningless, and a
    number nobody can act on is how a reading turns back into a note.
    """
    assert one("~some_local~ is 5.") == []
    assert one("~Mixed_Case~ is 5.") == []
    assert len(one("~ALL_CAPS~ is 5.")) == 1


def test_a_two_character_symbol_is_below_the_floor():
    """`IJ` and `ID` are prose, not pins; three characters is the shortest pin name here."""
    assert one("~IJ~ is 5.") == []
    assert len(one("~ROI~ is 5.")) == 1


# ------------------------------------------------------------------ resolution and leniency
def test_a_claim_naming_no_pin_is_counted_rather_than_dropped():
    """measuring.md's rule: a sweep asserting an absence owes a count of what it read."""
    a = pp.audit(claims_=one("~NO_SUCH_PIN_ANYWHERE~ is 7."), pins_={})
    assert a["checkable"] == [] and len(a["unresolved"]) == 1
    assert a["stale"] == []
    assert any(f.startswith("NOTE 1 claim") for f in pp.findings(a, floor=0))


def test_a_claim_matching_any_binding_of_a_colliding_name_passes():
    """Deliberate leniency, and `CENTER` is why: judging a document by whichever module
    happens to bind the name would fire on exactly the false positive gate 3 removes."""
    pins_ = {"CENTER": {("a.py", 1), ("b.py", 234)}}
    a = pp.audit(claims_=one("~CENTER~ is 234."), pins_=pins_)
    assert a["stale"] == [] and len(a["checkable"]) == 1


def test_a_claim_matching_no_binding_of_a_colliding_name_is_stale():
    pins_ = {"CENTER": {("a.py", 1), ("b.py", 234)}}
    a = pp.audit(claims_=one("~CENTER~ is 99."), pins_=pins_)
    assert len(a["stale"]) == 1


def test_one_module_with_two_readings_is_not_a_collision():
    """An expression pin's two values are one module's, so reporting it as a name meaning two
    things overstated the collisions at 40 where the tree holds 26."""
    a = pp.audit(claims_=[], pins_={"ROWS": {("m.py", 1278), ("m.py", 1286)}})
    assert a["collisions"] == {}


def test_the_same_value_in_two_modules_is_not_a_collision():
    a = pp.audit(claims_=[], pins_={"CANDIDATES": {("a.py", 93), ("b.py", 93)}})
    assert a["collisions"] == {}


def test_different_values_in_two_modules_is_a_collision():
    a = pp.audit(claims_=[], pins_={"CANDIDATES": {("a.py", 93), ("b.py", 45)}})
    assert set(a["collisions"]) == {"CANDIDATES"}


# ------------------------------------------------------------------ the clauses, one at a time
def test_the_stale_clause_fires_alone_and_names_both_readings():
    a = pp.audit(claims_=one("~ROWS~ is 1274."), pins_={"ROWS": {("m.py", 1278)}})
    assert tags(a, floor=0) == {"stale", "NOTE"}
    said = "\n".join(pp.findings(a, floor=0))
    assert "docs/synthetic.md:1" in said
    assert tick("~ROWS~ is 1274") in said and "m.py=1278" in said


def test_the_stale_clause_is_silent_when_the_claim_holds():
    a = pp.audit(claims_=one("~ROWS~ is 1278."), pins_={"ROWS": {("m.py", 1278)}})
    assert tags(a, floor=0) == {"NOTE"}


def test_the_population_clause_fires_alone_when_the_pattern_stops_matching():
    """#156's lesson as a clause: a pattern edit that silently matches nothing would leave
    every other clause green, so the tool refuses to report a green it did not earn."""
    a = pp.audit(claims_=[], pins_={})
    assert tags(a, floor=10) == {"population", "NOTE"}
    assert tags(a, floor=0) == {"NOTE"}


def test_the_note_is_excluded_from_the_exit_code_on_purpose():
    """The residue is a reading, not a defect: a claim naming no pin has no oracle."""
    a = pp.audit(claims_=one("~NO_SUCH_PIN_ANYWHERE~ is 7."), pins_={})
    hard = [f for f in pp.findings(a, floor=0) if not f.startswith("NOTE")]
    assert hard == []


# ------------------------------------------------------------------ against the real tree
def test_the_real_tree_is_green_and_checks_something():
    """Both halves matter: green over a population that would have caught the defect."""
    a = pp.audit()
    assert [f for f in pp.findings(a) if not f.startswith("NOTE")] == []
    assert len(a["checkable"]) >= pp.CHECKABLE_FLOOR


def test_the_defect_that_motivated_the_ticket_would_be_caught_again():
    """Regression on the real shape: `tree-closed.md` claimed 1274 for a pin bound to 1278.

    Asserted through `audit` against the live pins rather than against a synthetic dict, so
    the test would fail if `ROWS_WITH_INSTALL` stopped being resolvable at all.
    """
    a = pp.audit(claims_=one("~ROWS_WITH_INSTALL~ is **1274**."))
    assert len(a["stale"]) == 1
    assert a["stale"][0][0].symbol == "ROWS_WITH_INSTALL"


def test_the_corrected_sentence_in_tree_closed_now_reads_the_live_value():
    """The fix is a claim the tool checks, not a number it cannot see — so it cannot rot."""
    text = open(ROOT / "docs" / "wayfinder" / "tree-closed.md",
                   encoding="utf-8").read()
    assert "`ROWS_WITH_INSTALL` is **1286**" in text
    assert "`ROWS_WITH_INSTALL` stood at **1274**" in text


def test_the_two_no_class_sites_carry_no_number_any_more():
    """A count with no symbol beside it has no oracle, so #241 deleted both rather than
    updating them — the only fix that cannot go stale a third time."""
    for rel in ("docs/wayfinder/command-inventory.md", "tools/command_survey.py"):
        text = open(ROOT / rel, encoding="utf-8").read()
        assert "105 rows have no class at all" not in text, rel
        assert "108 rows have no class at all" not in text, rel
        assert "resolved_rows" in text, rel


def test_main_check_is_green_and_says_what_it_checked():
    assert pp.main(["--check"]) == 0


def test_main_reports_without_check(capsys):
    assert pp.main([]) == 0
    out = capsys.readouterr().out
    assert "checkable" in out and "DISAGREEING" in out


def test_main_unresolved_names_them(capsys):
    assert pp.main(["--unresolved"]) == 0
    assert "no pin to check against" in capsys.readouterr().out


def test_one_file_can_be_scoped(capsys):
    assert pp.main(["--file", "docs/wayfinder/tree-closed.md"]) == 0
    assert "claim(s)" in capsys.readouterr().out


@pytest.mark.parametrize("suffix", pp.SUFFIXES)
def test_both_halves_of_the_corpus_contribute(suffix):
    """The `.py` half was measured before being admitted: 25 checkable claims, zero alarms."""
    got = [c for c in pp.claims() if c.path.endswith(suffix)]
    assert got, suffix


def test_file_pins_prefilter_matches_direct_ast_scan():
    """`_file_pins` skips non-pin files and matches `_int_pins_in`/`_expr_pins_in` identically."""
    import ast
    samples = [
        "x = 1\ndef f():\n    LOCAL_PIN = 9\n    return LOCAL_PIN\n",
        "A = 5\nB: int = 7\nTOTAL = A + B\n",
        "foo = 1; SEMI_PIN = 42\n",
        "_LEADING = 11\nSUM_PIN = _LEADING + 2\n",
    ]
    for src in samples:
        tree = ast.parse(src)
        plain = pp._int_pins_in(tree)
        want = set(plain.items())
        for name, vals in pp._expr_pins_in(tree, plain).items():
            for v in vals:
                want.add((name, v))
        assert set(pp._file_pins(src)) == want
