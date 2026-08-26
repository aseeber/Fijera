"""`tools/check_sweep.py` — the population, the declarations, and one fault per clause (#196).

**Nothing here runs the fifty-two `--check` commands**, and that is deliberate: the sweep costs
about two minutes, which is a tool's budget and not a suite's. What the suite owes is the other
half — that the population is derived rather than typed, that a declaration is read from the
tool it sits beside, and that **each of the six clauses can be told apart from being deleted**.

That last one is `docs/agents/testing-instruments.md`'s house rule and it exists because a test
asserting a non-zero exit cannot tell one clause from another: two mutation passes over two
unrelated tools found the same defect, and eleven clauses of one of them were individually
deletable with the suite green. So every clause here gets a case that plants a fault **only it**
catches, asserting the tag rather than the exit code.

The gate that runs the commands is `python tools/check_sweep.py --check`, and it is a command
somebody runs. This file is what makes that command's verdict mean something.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import check_sweep as sweep                                              # noqa: E402

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"


def tags(rows) -> set[str]:
    """The tag of every complaint, which is what a clause is addressable *by*."""
    return {f.split(":", 1)[0] for f in sweep.findings(rows)}


def row(tool, outcome, **kw):
    return {"tool": tool, "outcome": outcome, "exit": kw.get("exit", 1),
            "seconds": kw.get("seconds", 0.1), "tail": kw.get("tail", "")}


def expected(stem, marks=None):
    """What a tool's own declaration says its bare `--check` should do."""
    marks = sweep.declared() if marks is None else marks
    return sweep.VOCABULARY.get(marks.get(stem, ("", ""))[0], "green")


def stub_run(path):
    """`run_one`, stubbed to whatever the tool declared. A stub that answered `green` for
    everything would trip the `declared` clause on five real tools and drown the assertion."""
    outcome = expected(path.stem)
    return row(path.stem, outcome, exit=0 if outcome == "green" else 1)


def clean():
    """A rows list that satisfies every clause, built from the live declarations.

    Derived rather than typed, so a declaration added tomorrow keeps this baseline green and a
    declaration whose *kind* changed makes it red — which is the same both-directions rule the
    tool applies to its own vocabulary.
    """
    marks = sweep.declared()
    out = []
    for path in sweep.population():
        kind = marks.get(path.stem, ("", ""))[0]
        out.append(row(path.stem, sweep.VOCABULARY.get(kind, "green"),
                       exit=0 if kind in ("", "slow") else 1))
    return out


# ---------------------------------------------------------------------------
# 1. The population, which is the whole ticket
# ---------------------------------------------------------------------------

def test_the_population_is_derived_from_the_tree_and_not_from_a_list():
    """#168's failure was that nothing enumerated the instruments. This is the enumeration.

    Asserted as a *rule* rather than as a count, because a count in prose is the defect one
    layer up — map #140's hundred-and-first caution, and `check_clauses`' own header carries
    the scar: it said 45 while the tree held 46, then 47 while it held 48, four more times.
    So: every `tools/*.py` naming `"--check"` is in, and nothing else is.
    """
    got = {p.name for p in sweep.population()}
    want = {p.name for p in sorted(TOOLS.glob("*.py"))
            if '"--check"' in p.read_text(encoding="utf-8")}
    assert got == want
    assert "check_sweep.py" in got, "the sweep is inside its own population -- #196 asked"
    assert len(got) > 40, "and the population is the whole of tools/, not a sample"


def test_the_fiji_lock_population_is_not_the_exclusion_and_the_measurement_says_why():
    """The ticket settled that a sweep excludes the Fiji-side instruments by asking
    `fiji_locks`. Measured, that exclusion hides things, and this is the pin on why.

    **The lock is a property of a file and `--check` is an arm.** Seven lock-holding
    `tools/*.py` take `--check`; five of them are an offline comparison against a committed
    table, one refuses for an install it declares, and one is red. `launch_forms` settles it
    without any of that arithmetic: `tests/test_launch_provenance.py` already drives its
    `--check` as a subprocess, so the rule excludes an instrument the suite is running.
    """
    import fiji_locks

    locked = {p.name for p in fiji_locks.instruments() if p.suffix == ".py"}
    swept = {p.name for p in sweep.population()}
    both = locked & swept
    assert both, "if this empties, the exclusion has stopped mattering and so has this test"
    assert "launch_forms.py" in both
    driver = (pathlib.Path(__file__).parent / "test_launch_provenance.py").read_text(
        encoding="utf-8")
    assert '"launch_forms.py"' in driver or "launch_forms.py" in driver
    assert '"--check"' in driver, (
        "the suite drives launch_forms --check as a subprocess, which is why excluding it "
        "by its file's lock is wrong on the exclusion's own terms")


# ---------------------------------------------------------------------------
# 2. The declaration, read from the tool it sits beside
# ---------------------------------------------------------------------------

def test_a_declaration_is_read_by_ast_from_the_tool_rather_than_imported(tmp_path):
    """`BARE_CHECK` off the source text, because importing fifty-two tools to read one string
    each would decide their import order for them — several read a preference at import, and
    `prefs.load()` raises once a key has been served from its default.

    Both shapes: a well-formed declaration, and one that is not a string literal. The second
    comes back as `("?", ...)` rather than as `None`, because **a declaration nothing
    understands must not read as a declaration absent** — that is the direction where a typo
    becomes a silent exemption.
    """
    good = tmp_path / "good.py"
    good.write_text('"--check"\nBARE_CHECK = "needs: --ijpath <install>"\n', encoding="utf-8")
    assert sweep.declaration(good) == ("needs", "--ijpath <install>")

    bare = tmp_path / "bare.py"
    bare.write_text('"--check"\nBARE_CHECK = "reading"\n', encoding="utf-8")
    assert sweep.declaration(bare) == ("reading", "(no reason given)")

    computed = tmp_path / "computed.py"
    computed.write_text('"--check"\nX = "a"\nBARE_CHECK = X + "b"\n', encoding="utf-8")
    assert sweep.declaration(computed)[0] == "?", "not a literal, and not silently absent"

    none = tmp_path / "none.py"
    none.write_text('"--check"\n', encoding="utf-8")
    assert sweep.declaration(none) is None


def test_every_live_declaration_is_in_the_closed_vocabulary():
    """The tree's own six, held to `VOCABULARY`. The tool checks this too; here it is asserted
    against the real files rather than against a fixture, so a declaration typed into a tool
    tomorrow fails in the suite and not only in a command somebody has to remember to run."""
    for tool, (kind, why) in sweep.declared().items():
        assert kind in sweep.VOCABULARY, f"{tool} declares {kind!r}"
        assert why and why != "(no reason given)", f"{tool} declares {kind!r} with no reason"


def test_classify_separates_a_refusal_from_a_crash_which_is_what_an_exit_code_cannot():
    """`needs:` exists because an argparse exit 2 and a `ModuleNotFoundError` are both *"I could
    not start"* and a sweep cannot tell either from a crash. This is the split, on its own.

    The `ModuleNotFoundError` case is the one worth pinning: it arrives **with** a traceback,
    so a classifier that keyed on `"Traceback"` alone would call `hdf5_writer_survey` a crash
    every run — which is the false positive that would have made this instrument unusable.
    """
    assert sweep.classify(0, "", False) == "green"
    assert sweep.classify(1, "", False) == "red"
    assert sweep.classify(2, "usage: x [-h]\nx: error: --ijpath required", False) == "refused"
    assert sweep.classify(
        1, "Traceback (most recent call last):\nModuleNotFoundError: No module named 'h5py'",
        False) == "refused"
    assert sweep.classify(1, "Traceback (most recent call last):\nKeyError: 3",
                          False) == "threw"
    assert sweep.classify(1, "", True) == "timed-out"


# ---------------------------------------------------------------------------
# 3. One planted fault per clause, each caught by that clause alone
# ---------------------------------------------------------------------------

def test_a_clean_sweep_has_no_findings():
    """The baseline, and `testing-instruments.md`'s first rule: a red baseline makes every
    planted fault look caught."""
    assert sweep.findings(clean()) == []


def test_vocabulary_clause_fires_alone_on_a_kind_nothing_understands(monkeypatch):
    marks = {**sweep.declared(), "install_drift": ("mabye", "a typo, which is the point")}
    rows = clean()
    monkeypatch.setattr(sweep, "declared", lambda: marks)
    for r in rows:
        if r["tool"] == "install_drift":
            r["outcome"], r["exit"] = "refused", 2
    assert tags(rows) == {"vocabulary"}


def test_dead_kind_clause_fires_alone_when_the_last_tool_of_a_kind_leaves(monkeypatch):
    """`command_survey.MECHANISM_NAMES`' retirement rule, one tool over: a mechanism that has
    been paid cannot be quietly kept, and a word with no reader is how the next tool to need it
    finds a vocabulary that has drifted."""
    marks = {k: v for k, v in sweep.declared().items() if v[0] != "reading"}
    rows = clean()
    monkeypatch.setattr(sweep, "declared", lambda: marks)
    for r in rows:
        if r["tool"] == "menutree":
            r["outcome"], r["exit"] = "green", 0
    assert tags(rows) == {"dead-kind"}


def test_declared_clause_fires_alone_when_a_declaration_stops_being_true():
    """`fiji_locks.declared_but_not_needed()`'s direction: an exemption nothing revokes outlives
    its reason, so a tool that declared `needs:` and then answered green is a finding."""
    rows = clean()
    for r in rows:
        if r["tool"] == "install_drift":
            r["outcome"], r["exit"] = "green", 0
    assert tags(rows) == {"declared"}


def test_undeclared_clause_fires_alone_and_it_is_the_ticket():
    """**This is #168.** `import_survey --check` was red for three weeks; on its first sweep it
    would have landed here, named, with its own last line of output beside it."""
    rows = clean()
    for r in rows:
        if r["tool"] == "import_survey":
            r["outcome"], r["exit"], r["tail"] = "red", 1, "2 rows differ"
    found = sweep.findings(rows)
    assert tags(rows) == {"undeclared"}
    assert "import_survey" in found[0] and "2 rows differ" in found[0]


def test_crashed_clause_fires_even_for_a_tool_that_declared():
    """The one clause no declaration can silence: `reading:` claims a verdict and `needs:`
    claims a precondition, and neither of them claims a crash. Planted on `menutree`, which
    declares `reading:` — so the `declared` clause fires too, and that pair is the assertion.
    """
    rows = clean()
    for r in rows:
        if r["tool"] == "menutree":
            r["outcome"], r["tail"] = "threw", "KeyError: 'path'"
    assert tags(rows) == {"crashed", "declared"}, (
        "a declaration moves the verdict and does not excuse the traceback")

    timed = clean()
    for r in timed:
        if r["tool"] == "line_citations":
            r["outcome"] = "timed-out"
    assert "crashed" in tags(timed), "a hang is its own verdict, not slowness"


def test_self_clause_fires_alone_when_the_sweep_is_missing_from_its_own_population():
    """#196 asked whether the sweep sweeps itself. It does, one level, through `CHILD` — and
    this is the clause that notices if the recursion guard ever stops it running."""
    assert tags([r for r in clean() if r["tool"] != "check_sweep"]) == {"self"}
    red = clean()
    for r in red:
        if r["tool"] == "check_sweep":
            r["outcome"] = "red"
    assert tags(red) == {"self", "undeclared"}


# ---------------------------------------------------------------------------
# 4. The two arms of the command
# ---------------------------------------------------------------------------

def test_a_slow_tool_is_held_back_with_a_row_rather_than_dropped(monkeypatch):
    """`samples_survey`'s wording, because a row that is not there and a row that is green are
    the same shape to a reader: **an omission, not a pass.**"""
    monkeypatch.setattr(sweep, "run_one", stub_run)
    held = {r["tool"]: r for r in sweep.sweep(slow=False)}
    assert held["check_clauses"]["outcome"] == "not-run"
    assert "an omission, not a pass" in held["check_clauses"]["tail"]
    assert sweep.findings(list(held.values())) == [], "and a held-back row is not a finding"

    ran = {r["tool"]: r for r in sweep.sweep(slow=True)}
    assert ran["check_clauses"]["outcome"] == "green", "--slow runs it"


def test_the_child_arm_checks_the_population_without_the_fan_out(monkeypatch, capsys):
    """How the sweep is inside its own population without recursing: the child does the two
    clauses that need no subprocess and skips the four that do. Its row is therefore
    *measured* — the parent runs a real command — rather than asserted by the parent."""
    calls = []
    monkeypatch.setattr(sweep, "run_one", lambda p: calls.append(p) or stub_run(p))
    monkeypatch.setenv(sweep.CHILD, "1")
    assert sweep.check() == 0
    assert calls == [], "the child spawns nothing, which is what cuts the recursion"
    assert "child sweep" in capsys.readouterr().out


def test_the_parent_runs_every_tool_once_and_gates_on_the_findings(monkeypatch):
    """The other arm, with the subprocess stubbed: every tool in the population, once, and a
    finding fails the command. Asserting the wiring, which is the half a stub can hold."""
    seen = []

    def fake(path):
        seen.append(path.stem)
        return stub_run(path)

    monkeypatch.setattr(sweep, "run_one", fake)
    monkeypatch.delenv(sweep.CHILD, raising=False)
    assert sweep.check(quiet=True, slow=True) == 0
    assert sorted(seen) == sorted(p.stem for p in sweep.population())
    assert len(seen) == len(set(seen)), "once each"

    monkeypatch.setattr(sweep, "findings", lambda rows: ["planted: a finding"])
    assert sweep.check(quiet=True, slow=True) == 1, "a finding fails the command"


def test_run_one_marks_only_its_own_child_so_no_other_tool_inherits_the_guard(monkeypatch):
    """The guard is set on the child that *is* this tool and on nothing else. A leaked
    `CHILD` in the environment would make every swept tool run some other command's cheap arm,
    which would be a green sweep that measured nothing."""
    captured = {}

    class Done:
        returncode, stdout, stderr = 0, b"", b""

    def fake_run(argv, **kw):
        captured[pathlib.Path(argv[1]).stem] = kw["env"].get(sweep.CHILD)
        return Done()

    monkeypatch.setattr(sweep.subprocess, "run", fake_run)
    sweep.run_one(TOOLS / "check_sweep.py")
    sweep.run_one(TOOLS / "tracked_size.py")
    assert captured == {"check_sweep": "1", "tracked_size": None}


def test_the_report_names_what_it_cannot_see(capsys):
    """Three holes, and the first has a live example. Named in the output rather than only in
    the docstring, because the person reading a green verdict is the one who needs them."""
    print(sweep.report(clean()))
    text = capsys.readouterr().out
    assert "check_sweep" in text
    for kind in sweep.VOCABULARY:
        assert kind in text, f"the declared column shows {kind!r}"


@pytest.mark.parametrize("argv", [[], ["--check"]])
def test_both_arms_of_main_are_reachable(monkeypatch, argv):
    monkeypatch.setattr(sweep, "run_one", stub_run)
    monkeypatch.delenv(sweep.CHILD, raising=False)
    assert sweep.main(argv) == 0
