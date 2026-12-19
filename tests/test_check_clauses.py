"""`tools/check_clauses.py`: the proxy for what a deletion would change (#180).

Every clause of `findings()` has a test here that plants a fault **only that clause catches**, and
each asserts the clause's *tag* rather than the exit code -- which is the finding this whole tool
exists to report. A test that asserted `check() != 0` would be satisfied by any clause at all, and
that is exactly how eleven clauses in `tools/outside_jvm.py` came to be individually deletable with
the suite green ([#156](https://github.com/aseeber/PyFiji/issues/156)).

The census itself is not exercised here: it runs fifteen pytest subprocesses and takes minutes, so
`findings()` takes its `seen` mapping as an argument and every ratchet test injects one. The two
tests that do run the real thing run it against one small pair.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import check_clauses as cc


def tags(bad: list[str]) -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the exit code."""
    return {line.split(":", 1)[0] for line in bad}


def one(tool: str = "macro_fork", never: int | None = None,
        exit_code: int = 0) -> dict[str, dict]:
    """A `seen` mapping with a chosen never-fire count, so a ratchet test needs no subprocess.

    `never` defaults to the tool's own pin, **derived and not typed**: a test that plants one
    fault and asserts one tag must not also trip `grew` the next time a pin moves, which is
    exactly what a hardcoded 13 did here the moment `macro_fork` paid one clause down.
    """
    if never is None:
        never = cc.CLAUSE_DEBT[tool]
    made = [cc.Clause(tool, "check", 1000 + i, f"clause {i}: something") for i in range(never)]
    return {tool: {"clauses": made, "fired": [], "never": made, "unfireable": [],
                   "exit": exit_code}}


# ---------------------------------------------------------------- reading a clause off source

SPECIMEN = '''
def check():
    bad = []
    if 1:
        bad.append("plain: a constant string")
    if 2:
        bad.append(f"joined: {1 + 1} values behind a tag")
    if 3:
        # unfireable: the reason lives here, above the clause
        bad.append("marked: never reachable in a test")
    bad.append("continued: a clause whose call "
               "spans two lines")
    return bad


def helper():
    bad = []
    bad.append("outside: not in a seam at all")
    return bad
'''


def test_a_clause_is_an_append_inside_the_check_seam_and_nowhere_else():
    """`helper()` appends to the same list name and is not a clause, because ij1's own tools put
    plenty of list-building outside the seam. Only `findings()`/`check()` gate an asset."""
    found = cc.clauses_in(SPECIMEN)
    assert [c.tag for c in found] == ["plain", "joined", "marked", "continued"]
    assert "outside" not in {c.tag for c in found}


def test_the_tag_is_the_constant_text_before_the_colon_even_through_an_f_string():
    """A tag has to survive interpolation, since most complaints carry a measured number."""
    by_tag = {c.tag: c for c in cc.clauses_in(SPECIMEN)}
    assert by_tag["joined"].text == "joined:"          # the constant stops at the substitution
    assert by_tag["continued"].text.startswith("continued: a clause whose call ")


def test_an_unfireable_marker_is_read_off_the_comment_block_above_the_clause():
    """The reason travels with the clause, not with a line number, so it cannot drift."""
    by_tag = {c.tag: c for c in cc.clauses_in(SPECIMEN)}
    assert by_tag["marked"].unfireable == "the reason lives here, above the clause"
    assert by_tag["plain"].unfireable == ""


def test_the_marker_is_read_off_a_multi_line_comment_block_and_not_a_fixed_offset():
    """`macro_fork`'s own marker needs two comment lines to say why, and a fixed-offset probe
    would have missed it -- which it did, on the first draft of this tool."""
    src = SPECIMEN.replace("        # unfireable: the reason lives here, above the clause",
                           "        # unfireable: the reason needs room\n"
                           "        # and runs on for a second line")
    by_tag = {c.tag: c for c in cc.clauses_in(src)}
    assert by_tag["marked"].unfireable == "the reason needs room"


# ---------------------------------------------------------------- the rewrite, end to end

def test_the_rewrite_records_the_clauses_that_ran_and_changes_no_complaint():
    """The whole proxy rests on this: the instrumented tool must produce byte-identical
    complaints, or the thing being measured is not the thing that ships."""
    plain = {}
    exec(compile(SPECIMEN, "<specimen>", "exec"), plain)
    seen: list[int] = []
    hooked = {"_CC_FIRE": lambda line, value: (seen.append(line), value)[1]}
    exec(cc.rewrite(SPECIMEN, "<specimen>"), hooked)
    assert hooked["check"]() == plain["check"]()
    assert len(seen) == 4                            # every clause of the seam, and none outside


def test_a_clause_behind_a_false_guard_does_not_fire_and_that_is_the_whole_signal():
    """The one direction that is a proof: a clause whose append never runs cannot be killed by
    deleting it, because there is no observation for the deletion to change."""
    src = SPECIMEN.replace("    if 2:", "    if 0:")
    seen: list[int] = []
    hooked = {"_CC_FIRE": lambda line, value: (seen.append(line), value)[1]}
    exec(cc.rewrite(src, "<specimen>"), hooked)
    hooked["check"]()
    lines = {c.tag: c.line for c in cc.clauses_in(src)}
    assert lines["joined"] not in seen
    assert lines["plain"] in seen


# ---------------------------------------------------------------- the population

def test_the_population_is_derived_from_the_tree_and_not_listed():
    """A new instrument joins the sweep by existing. `pairs()` is a --check tool with a check
    seam and a test module beside it; nothing here is typed."""
    got = cc.pairs()
    assert "macro_fork" in got and "outside_jvm" in got
    assert "check_clauses" in got, "this tool must sweep itself"
    for tool in got:
        assert (cc.TESTS / f"test_{tool}.py").exists()
        assert cc.clauses(tool)


def test_the_residue_is_named_rather_than_implied():
    """A sweep that reports a subset owes a count of what it left out -- #170's rule."""
    got = cc.residue()
    assert set(got["no_test_module"]) == set(cc.NO_TEST_MODULE)
    assert set(got["seam_owed"]) == set(cc.SEAM_OWED)
    assert len(got["no_test_first"]) == cc.NO_TEST_FIRST
    assert not set(got["seam"]) & set(got["inline_check"])


def test_the_inline_half_is_split_by_the_question_that_decides_observability():
    """#214's ruling, asserted as a property rather than as two numbers.

    The split is *does a `tests/test_<tool>.py` exist* and nothing else, because a clause verdict
    is `did this append run while that module ran`. The two lists must partition the inline half
    exactly — a tool in neither, or in both, means the query stopped deciding.
    """
    got = cc.residue()
    assert set(got["seam_owed"]) | set(got["no_test_first"]) == set(got["inline_check"])
    assert not set(got["seam_owed"]) & set(got["no_test_first"])
    for tool in got["seam_owed"]:
        assert (cc.TESTS / f"test_{tool}.py").exists()
    for tool in got["no_test_first"]:
        assert not (cc.TESTS / f"test_{tool}.py").exists()


def test_both_queues_are_empty_and_the_residue_the_ruling_was_about_is_not():
    """#214 closed out: the two pinned tuples are empty and the residue sits at 0 (W42: 21->13, W56: 13->8, W58: 8->7, W60: 7->6, W67: 6->5, W71: 5->4, W78: 4->3, Batch AO: 3->1, W118: 1->0).

    The measurement that made *"a seam without a pair records nothing"* a fact was
    `cell_reproducibility` and `ij_fixture` — a seam each since they were written, seven
    enumerable clauses between them, and no verdict ever. Both now have a pair, so both
    tuples are empty; what is asserted here is that the emptying is the two QUEUES draining
    rather than the derivation going quiet. A tool in either tuple is still a finding,
    which the clause tests below plant synthetically for exactly that reason.
    """
    assert cc.NO_TEST_MODULE == () and cc.SEAM_OWED == ()
    assert cc.residue()["no_test_module"] == [] and cc.residue()["seam_owed"] == []
    for tool in ("cell_reproducibility", "ij_fixture"):
        assert tool in cc.pairs(), "the pair #214 bought, not a seam that went away"
        assert cc.clauses(tool), "and it still has clauses to return a verdict on"
    assert cc.NO_TEST_FIRST == 0, "all --check tools have a findings() seam and test module after Wave 118 (menupopup swept)"


def test_a_seam_without_a_pair_would_still_be_a_finding(monkeypatch):
    """An emptied pin is a pin a reader stops reading, so the clause has to stay plantable.

    Planted rather than measured, because there is nothing left in the tree to measure:
    this is the shape the two real tools had, synthesised so the ruling that produced them
    can still be told from being deleted.
    """
    monkeypatch.setattr(cc, "NO_TEST_MODULE", ("ij_fixture",))
    fired = cc.findings(one())
    assert tags(fired) == {"no-test"}
    assert "ij_fixture" in fired[0]


# ---------------------------------------------------------------- one clause per finding

def test_the_no_test_clause_fires_alone(monkeypatch):
    monkeypatch.setattr(cc, "NO_TEST_MODULE", ("cell_reproducibility",))
    assert tags(cc.findings(one())) == {"no-test"}


def test_the_owed_clause_fires_alone_when_the_queue_moves(monkeypatch):
    """Named rather than counted, so the finding says *which* tool is owed a seam — a count
    would report the same thing whether one was converted or a new one appeared."""
    monkeypatch.setattr(cc, "SEAM_OWED", (*cc.SEAM_OWED, "no_such_tool"))
    fired = cc.findings(one())
    assert tags(fired) == {"owed"}
    assert "no_such_tool" in fired[0], "the finding must name the pin it moved from"


def test_the_no_seam_clause_fires_alone_when_the_residue_moves(monkeypatch):
    """The other half of #214's pin, and it is a different fact: these tools are not ruled safe,
    they are blocked on the test module that would make a seam observable at all."""
    monkeypatch.setattr(cc, "NO_TEST_FIRST", cc.NO_TEST_FIRST + 1)
    fired = cc.findings(one())
    assert tags(fired) == {"no-seam"}
    assert str(cc.NO_TEST_FIRST) in fired[0], "the finding must name the pin it moved from"


def test_the_owed_clause_compares_membership_and_not_size(monkeypatch):
    """A survivor of #214's own mutation pass: `len(a) != len(b)` passes every ratchet test
    above, because converting one tool and gaining another moves the queue by zero. The pin is
    named precisely so that this substitution is a finding, so something has to assert it.

    The real queue is empty since #214 closed out, so a same-sized substitution cannot be
    planted against the tree any more: every plant into `SEAM_OWED` alone also moves its
    length. `residue()` is therefore planted with it, which is the only shape that still
    tells membership from size.
    """
    derived = dict(cc.residue(), seam_owed=["bridge_rows", "tracked_size"])
    monkeypatch.setattr(cc, "residue", lambda: derived)
    monkeypatch.setattr(cc, "SEAM_OWED", ("bridge_rows", "tracked_size"))
    assert tags(cc.findings(one())) == set(), "the queue and the pin agree"

    swapped = ("bridge_rows", "no_such_tool")
    assert len(swapped) == len(derived["seam_owed"])
    monkeypatch.setattr(cc, "SEAM_OWED", swapped)
    assert tags(cc.findings(one())) == {"owed"}


def test_the_owed_and_no_seam_clauses_are_two_pins_and_not_one(monkeypatch):
    """They read the same population through one predicate, so a test asserting a non-zero exit
    would be satisfied by either — #157's finding, arriving in the clause that replaced a count
    precisely because one number could not tell the two states apart."""
    assert tags(cc.findings(one())) == set()
    monkeypatch.setattr(cc, "SEAM_OWED", (*cc.SEAM_OWED, "no_such_tool"))
    assert tags(cc.findings(one())) == {"owed"}
    monkeypatch.setattr(cc, "SEAM_OWED", cc.SEAM_OWED[:-1])
    monkeypatch.setattr(cc, "NO_TEST_FIRST", cc.NO_TEST_FIRST - 1)
    assert tags(cc.findings(one())) == {"no-seam"}


def test_the_unpinned_clause_fires_when_a_swept_tool_has_no_debt(monkeypatch):
    """The direction that matters: a new instrument must not join the sweep silently."""
    thinner = {k: v for k, v in cc.CLAUSE_DEBT.items() if k != "macro_fork"}
    monkeypatch.setattr(cc, "CLAUSE_DEBT", thinner)
    fired = cc.findings({})
    assert "unpinned" in tags(fired)
    assert "macro_fork" in " ".join(fired)


def test_the_stale_pin_clause_fires_when_a_debt_outlives_its_tool(monkeypatch):
    monkeypatch.setattr(cc, "CLAUSE_DEBT", dict(cc.CLAUSE_DEBT, no_such_tool=3))
    assert "stale-pin" in tags(cc.findings({}))


def test_the_grew_clause_fires_when_a_tool_gains_an_unaddressable_clause():
    """The ratchet's whole purpose: 308 clauses are a declared debt, and a 309th is a finding."""
    fired = cc.findings(one("macro_fork", never=cc.CLAUSE_DEBT["macro_fork"] + 1))
    assert tags(fired) == {"grew"}
    assert "1000" in fired[0], "the finding must name where the new clauses are"


def test_the_paid_clause_fires_when_a_tool_addresses_one_and_asks_for_a_lower_pin(monkeypatch):
    """A debt that falls is not a pass -- an unread pin is how a debt stops being one."""
    monkeypatch.setattr(cc, "CLAUSE_DEBT", dict(cc.CLAUSE_DEBT, macro_fork=3))
    assert tags(cc.findings(one("macro_fork", never=2))) == {"paid"}


def test_the_grew_and_paid_clauses_are_two_pins_and_not_one(monkeypatch):
    """They differ only in the direction of one comparison, so a test that asserted a non-zero
    exit would be satisfied by either -- #157's finding, in this tool's own check."""
    monkeypatch.setattr(cc, "CLAUSE_DEBT", dict(cc.CLAUSE_DEBT, macro_fork=3))
    assert tags(cc.findings(one("macro_fork", never=3))) == set()
    assert tags(cc.findings(one("macro_fork", never=4))) == {"grew"}
    assert tags(cc.findings(one("macro_fork", never=2))) == {"paid"}


def test_the_red_clause_fires_because_a_failing_module_makes_its_own_verdict_unsound():
    """Measured, not assumed: `settle_and_sweep` and `unreset_channel` each read one clause
    hotter in a worktree missing their build/ artifacts than in the real tree, so a red module
    is a finding rather than a footnote."""
    fired = cc.findings(one("macro_fork", never=cc.CLAUSE_DEBT["macro_fork"], exit_code=1))
    assert tags(fired) == {"red"}


def test_a_module_red_on_purpose_does_not_fire_the_red_clause():
    """#201's seven are red deliberately, and silencing them by skipping is how a measurement
    expires unnoticed. So they are named, and only they are exempt."""
    seen = one("qt_origins", never=cc.CLAUSE_DEBT["qt_origins"], exit_code=1)
    assert tags(cc.findings(seen)) == set()


def test_the_green_again_clause_fires_when_a_red_on_purpose_module_starts_passing():
    """The other half of the exemption: an exemption nothing revokes outlives its reason."""
    seen = one("qt_origins", never=cc.CLAUSE_DEBT["qt_origins"], exit_code=0)
    assert tags(cc.findings(seen)) == {"green-again"}


# ---------------------------------------------------------------- the report, and the real thing

def test_the_report_names_both_things_the_proxy_cannot_see():
    """A limit stated in the report is a limit a reader meets; one stated only in a docstring is
    one they do not. Both of #180's are load-bearing: the ignored-findings gap, and the fact that
    a derivation defect is invisible here."""
    text = cc.report(one("macro_fork", never=cc.CLAUSE_DEBT["macro_fork"]))
    assert "32 agreements out of 32" in text
    assert "DERIVATION" in text
    assert "GUARANTEED" in text


def test_the_report_prices_a_seam_without_a_pair_in_clauses_rather_than_in_words(monkeypatch):
    """#214's ruling rests on one figure — how many enumerable clauses have returned no verdict
    because their tool has no test module — so the report has to carry it, not just assert it.
    A survivor of the mutation pass had the report print `0` there with everything else green."""
    real = cc.residue()
    text = cc.report(one("macro_fork", never=cc.CLAUSE_DEBT["macro_fork"]))
    assert "no tool has a seam without a test_<tool>.py beside it" in text, (
        "an empty residue is a sentence a reader meets, not a line that vanishes")
    assert "OWED a seam" in text

    # And when there IS one, the figure is clauses rather than words. Planted, because
    # #214's close emptied the real list and a report line nothing exercises is the same
    # guaranteed survivor this whole tool is about.
    monkeypatch.setattr(cc, "residue", lambda: dict(real, no_test_module=["ij_fixture"]))
    priced = len(cc.clauses("ij_fixture"))
    assert priced > 0
    assert f"their {priced}" in cc.report(one("macro_fork",
                                              never=cc.CLAUSE_DEBT["macro_fork"]))


def test_the_sweep_reproduces_a_real_pairs_pinned_count():
    """One real pair end to end, subprocess and all. `run_order_tiers` is the cheapest of the
    fifteen and is pinned at zero, so this asserts the instrument agrees with its own pin."""
    seen = cc.census(["run_order_tiers"])
    assert seen["run_order_tiers"]["exit"] == 0
    assert len(seen["run_order_tiers"]["never"]) == cc.CLAUSE_DEBT["run_order_tiers"]
    assert len(seen["run_order_tiers"]["fired"]) == len(cc.clauses("run_order_tiers"))


# ---------------------------------------------------------------------------
# Parallel census: the width must change the wall clock and nothing else
# ---------------------------------------------------------------------------

def _stub_census(monkeypatch):
    """`fired` and `clauses` stubbed so no child process starts. The earlier a tool sits in the
    list the longer it takes, so a census that kept completion order would come back reversed."""
    import time

    delays = {"a": 0.06, "b": 0.03, "c": 0.0}

    def fake_fired(tool):
        time.sleep(delays[tool])
        return {1000 + ord(tool)}, 0

    monkeypatch.setattr(cc, "fired", fake_fired)
    # Built once per tool: `Clause` compares by identity, so a fresh pair per call is never equal.
    made = {t: [cc.Clause(t, "check", 1000 + ord(t), "x: y"),
                cc.Clause(t, "check", 5000, "z: never")] for t in delays}
    monkeypatch.setattr(cc, "clauses", lambda tool: made[tool])


def test_the_census_is_the_same_dict_at_any_width_and_in_target_order(monkeypatch):
    _stub_census(monkeypatch)
    serial = cc.census(["a", "b", "c"], workers=1)
    wide = cc.census(["a", "b", "c"], workers=4)
    assert serial == wide
    assert list(serial) == list(wide) == ["a", "b", "c"], "insertion order is the target's"
    assert wide["a"]["fired"] == [1000 + ord("a")]
    assert [c.line for c in wide["a"]["never"]] == [5000]
    assert wide["a"]["exit"] == 0


def test_a_census_refuses_a_width_below_one(monkeypatch):
    _stub_census(monkeypatch)
    with pytest.raises(ValueError, match="workers must be >= 1"):
        cc.census(["a"], workers=0)


def test_a_child_that_dies_fails_the_wide_census_rather_than_being_dropped(monkeypatch):
    _stub_census(monkeypatch)

    def boom(tool):
        raise RuntimeError(f"{tool}: no verdict from the child")

    monkeypatch.setattr(cc, "fired", boom)
    with pytest.raises(RuntimeError, match="no verdict"):
        cc.census(["a", "b", "c"], workers=3)


def test_main_refuses_a_width_below_one():
    with pytest.raises(SystemExit) as stop:
        cc.main(["--workers", "0"])
    assert stop.value.code != 0


def test_main_forwards_workers_to_the_gate_and_to_the_report(monkeypatch, capsys):
    got = {}
    monkeypatch.setattr(cc, "check", lambda quiet=False, workers=None: got.update(check=workers) or 0)
    assert cc.main(["--check", "--workers", "2"]) == 0
    assert got["check"] == 2

    monkeypatch.setattr(cc, "census", lambda tools=None, workers=None: got.update(census=workers) or {})
    monkeypatch.setattr(cc, "report", lambda seen=None: "REPORT")
    assert cc.main(["--workers", "3"]) == 0
    assert got["census"] == 3
    assert "REPORT" in capsys.readouterr().out


def test_heaviest_first_orders_by_test_size_then_name_and_tolerates_missing_files(monkeypatch, tmp_path):
    (tmp_path / "test_big.py").write_text("x" * 50)
    (tmp_path / "test_mid.py").write_text("x" * 20)
    (tmp_path / "test_mid2.py").write_text("x" * 20)
    monkeypatch.setattr(cc, "TESTS", tmp_path)
    got = cc.heaviest_first(["zzz", "mid2", "mid", "aaa", "big"])
    assert got == ["big", "mid", "mid2", "aaa", "zzz"], "size desc, name asc, no file = 0"


def test_the_census_submits_heaviest_first_but_keeps_target_order(monkeypatch, tmp_path):
    _stub_census(monkeypatch)
    (tmp_path / "test_c.py").write_text("x" * 9)
    monkeypatch.setattr(cc, "TESTS", tmp_path)
    submitted = []
    real_map = cc.concurrent.futures.ThreadPoolExecutor.map

    def _record_map(self, fn, iterable, *args, **kwargs):
        items = list(iterable)
        submitted.extend(items)
        return real_map(self, fn, items, *args, **kwargs)

    monkeypatch.setattr(cc.concurrent.futures.ThreadPoolExecutor, "map", _record_map)
    target = ["a", "b", "c"]
    out = cc.census(target, workers=1)
    assert submitted == [] and list(out) == target, "serial keeps target order"
    out = cc.census(target, workers=3)
    assert submitted == ["c", "a", "b"], "heaviest test file is handed out first"
    assert list(out) == ["a", "b", "c"] and target == ["a", "b", "c"]


def test_default_workers_is_capped_at_eight():
    import os

    assert cc.DEFAULT_WORKERS == min(8, os.cpu_count() or 1)
