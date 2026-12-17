"""`tools/check_sweep.py` — the population, the declarations, and one fault per clause (#196).

**Nothing here runs the tree's `--check` commands** — 57 of them as this was last read, and
read that off `python tools/check_sweep.py` rather than off this line. It is deliberate: the
sweep costs about two minutes, which is a tool's budget and not a suite's. What the suite owes
is the other half — that the population is derived rather than typed, that a declaration is read from the
tool it sits beside, and that **every clause can be told apart from being deleted**. Written as
a rule and not as a count, because the count moved: the file had six clauses when this docstring
first said six, and [#228](https://github.com/aseeber/PyFiji/issues/228) added two.

That last one is `docs/agents/testing-instruments.md`'s house rule and it exists because a test
asserting a non-zero exit cannot tell one clause from another: two mutation passes over two
unrelated tools found the same defect, and eleven clauses of one of them were individually
deletable with the suite green. So every clause here gets a case that plants a fault **only it**
catches, asserting the tag rather than the exit code.

The gate that runs the commands is `python tools/check_sweep.py --check`, and it is a command
somebody runs. This file is what makes that command's verdict mean something.
"""
from __future__ import annotations

import collections
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import check_sweep as sweep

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
    table, one refuses for an install it declares, and the seventh was red until #229 gated its
    comparison on an install rather than failing without one. `launch_forms` settles it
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
    """`BARE_CHECK` off the source text, because importing every tool to read one string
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
    bare.write_text('"--check"\nBARE_CHECK = "slow"\n', encoding="utf-8")
    assert sweep.declaration(bare) == ("slow", "(no reason given)")

    computed = tmp_path / "computed.py"
    computed.write_text('"--check"\nX = "a"\nBARE_CHECK = X + "b"\n', encoding="utf-8")
    assert sweep.declaration(computed)[0] == "?", "not a literal, and not silently absent"

    none = tmp_path / "none.py"
    none.write_text('"--check"\n', encoding="utf-8")
    assert sweep.declaration(none) is None


def test_every_live_declaration_is_in_the_closed_vocabulary():
    """Every live declaration, held to `VOCABULARY`. The tool checks this too; here it is asserted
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
    finds a vocabulary that has drifted.

    **This clause has fired for real once**, and the plant used to be that run: `menutree`
    declared the only `reading:` in the tree, and when
    [#229](https://github.com/aseeber/PyFiji/issues/229) measured the premise false and removed
    the declaration, the word had no writer left and left `VOCABULARY` in the same commit. So
    the plant moves to `slow:`, which is now the kind with exactly one declarer — the property
    the plant needs, and the reason it was `reading:` before.
    """
    kinds = collections.Counter(kind for kind, _ in sweep.declared().values())
    sole = sorted(k for k in sweep.VOCABULARY if kinds[k] == 1)
    assert sole, "the plant needs a kind exactly one tool declares; pick another if this empties"
    marks = {k: v for k, v in sweep.declared().items() if v[0] != sole[0]}
    rows = clean()
    monkeypatch.setattr(sweep, "declared", lambda: marks)
    assert tags(rows) == {"dead-kind"}
    assert sole[0] in sweep.findings(rows)[0]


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
    """The one clause no declaration can silence: `needs:` claims a precondition and `slow:`
    claims a cost, and neither of them claims a crash. Planted on `install_drift`, which
    declares `needs:` — so the `declared` clause fires too, and that pair is the assertion.

    It was planted on `menutree` until #229, which declared the tree's only `reading:`; that
    declaration and the kind both left when the premise under them was measured false, so the
    plant moved to a tool that still declares something.
    """
    rows = clean()
    for r in rows:
        if r["tool"] == "install_drift":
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


# ---------------------------------------------------------------------------
# 5. A comparison declined, which is the fourth shape (#228)
# ---------------------------------------------------------------------------

def declines_rows(**declined):
    """A clean rows list with `declined` tags spliced onto the named tools."""
    rows = clean()
    for r in rows:
        r["declined"] = tuple(declined.get(r["tool"], ()))
    return rows


def test_a_decline_declaration_is_read_by_ast_from_the_tool_rather_than_imported(tmp_path):
    """`DECLINES` off the source text, for `BARE_CHECK`'s reason one seam over, and with the
    same both-shapes rule: a malformed entry survives as a tag this sweep can complain about
    rather than as a declaration absent.

    The `None` case is load-bearing and is the one #228 ruled on: a tool that declines nothing
    declares nothing, and `url_open_survey` is why that is stated rather than assumed.
    """
    good = tmp_path / "good.py"
    good.write_text('"--check"\nDECLINES = ("a: one thing -- pass --x",\n'
                    '            "b: another -- pass --y")\n', encoding="utf-8")
    assert sweep.decline_spec(good) == {"a": "one thing -- pass --x",
                                        "b": "another -- pass --y"}

    listed = tmp_path / "listed.py"
    listed.write_text('"--check"\nDECLINES = ["a: a list is a tuple here"]\n', encoding="utf-8")
    assert sweep.decline_spec(listed) == {"a": "a list is a tuple here"}

    computed = tmp_path / "computed.py"
    computed.write_text('"--check"\nX = "a: b"\nDECLINES = X.split()\n', encoding="utf-8")
    assert sweep.decline_spec(computed) == {"?": ""}, "not a literal, and not silently absent"

    # And the same for a non-literal **element** of an otherwise well-formed tuple, which is a
    # different branch and was the one #228's mutation pass caught with no witness: a mutant
    # dropping it survived, because every case above lands on the branch one line up.
    element = tmp_path / "element.py"
    element.write_text('"--check"\nX = "a: b"\nDECLINES = ("a: a real one -- pass --x", X)\n',
                       encoding="utf-8")
    assert sweep.decline_spec(element) == {"a": "a real one -- pass --x", "?": ""}

    bare = tmp_path / "bare.py"
    bare.write_text('"--check"\nDECLINES = ("no tag and no reason",)\n', encoding="utf-8")
    assert sweep.decline_spec(bare) == {"no tag and no reason": ""}

    # An **empty** tag becomes the unreadable one rather than staying empty, and that is what
    # keeps it inside clause 8's reach: `DECLINED ` with nothing after it is a prefix of every
    # real marker line, so an empty tag that survived here would be accepted by clause 9 as
    # printable by any declining tool at all. #228's mutation pass caught this with no witness.
    empty = tmp_path / "empty.py"
    empty.write_text('"--check"\nDECLINES = (": a reason but no tag -- pass --x",)\n',
                     encoding="utf-8")
    assert sweep.decline_spec(empty) == {"?": "a reason but no tag -- pass --x"}

    none = tmp_path / "none.py"
    none.write_text('"--check"\n', encoding="utf-8")
    assert sweep.decline_spec(none) is None


def test_the_marker_is_read_off_a_run_and_only_where_a_line_begins_with_it():
    """The parser, and the negative half is the property that keeps this sweep out of its own
    corpus: the word has to **open** a line, so the census `report` prints as a table is not
    read back as a fresh decline the next time a parent sweeps a child.

    That is the structural version of `redaction_sweep` spelling its terms in halves and
    `claim_audit` writing its idiom as two pieces. It survives somebody rewording the row,
    which a spelling trick would not.
    """
    fired = sweep.declined_tags(
        "  DECLINED samples: not run — pass --fiji-dir to compare\n"
        "DECLINED derive: pass --ijpath\n"
        "\tDECLINED  spaced-out\n")
    assert fired == ("samples", "derive", "spaced-out")

    assert sweep.declined_tags("ran, declined  samples_survey  samples  the install's own") == ()
    assert sweep.declined_tags("a run that DECLINED something, said in prose") == ()
    assert sweep.declined_tags("DECLINED\n") == (), "a marker with no tag names no comparison"

    assert sweep.declined_tags("DECLINED a: x\nDECLINED a: x\n") == ("a", "a"), (
        "duplicates are kept -- collapsing here would be the sweep deciding what a run meant")


def test_the_census_this_report_prints_is_not_read_back_as_a_decline():
    """The self-sweep property, asserted over the **real** census rather than over a fixture.

    Two tools in a row shipped a prose sweep that read its own test file as live claims
    (#241, #235). This tool's corpus is child stdout and its own stdout is a child's, once per
    sweep, so the same defect has a live path here. It is closed by the shape of the line, and
    this is the assertion that says so.
    """
    census = sweep.decline_census(declines_rows(samples_survey=["samples"]))
    assert any("samples_survey" in line for line in census), "the census says something"
    assert sweep.declined_tags("\n".join(census)) == ()


def test_undeclined_clause_fires_alone_when_a_run_declines_what_its_tool_never_declared():
    """**#228's clause.** A check that started, ran and skipped a comparison while reporting
    success — the one thing an exit code cannot say, and the direction that is gated."""
    rows = declines_rows(tracked_size=["drift"])
    assert tags(rows) == {"undeclined"}
    assert any("tracked_size" in f and "'drift'" in f and "nothing" in f
               for f in sweep.findings(rows))


def test_undeclined_is_silent_for_a_tag_the_tool_declares_and_fires_for_its_neighbour():
    """The declaration is what makes the difference, which is the both-directions rule this
    file already applies to `BARE_CHECK`. `samples_survey` declares `samples` and nothing
    else, so one tag passes and the other does not."""
    assert sweep.findings(declines_rows(samples_survey=["samples"])) == []
    assert tags(declines_rows(samples_survey=["samples", "sampels"])) == {"undeclined"}

    # And the tag has to be **this tool's**. A clause that accepted any tag any tool declared
    # would pass a run that announced somebody else's comparison, which is the one shape a
    # copy-pasted marker takes; #228's mutation pass found it surviving the case above.
    assert tags(declines_rows(tracked_size=["samples"])) == {"undeclined"}


def test_a_declared_tag_that_did_not_fire_on_this_run_is_reported_and_is_not_a_finding():
    """*Did this run print it* is not the question the second direction gets asked, because
    `mechanism_reach`'s decline fires only where the gitignored `build/ij1src` is absent — a
    gate on it would make the verdict a property of an untracked directory, which is #180's
    worktree finding from the other side.

    So a silent tag is reported, not failed. Reported, though: a silenced reference is how a
    measurement expires unnoticed, map #140's hundred-and-sixteenth caution.
    """
    rows = declines_rows()
    assert sweep.findings(rows) == [], "silent on this run is not a finding"
    census = "\n".join(sweep.decline_census(rows))
    for tool, entries in sweep.declines().items():
        for tag in entries:
            assert tag in census and tool in census, (
                f"{tool}'s {tag!r} is declared and silent, and must still be printed")


def test_unprintable_clause_fires_alone_on_a_tag_no_run_could_ever_announce(monkeypatch):
    """The second direction, asked the way that **is** answerable: a declaration whose marker
    is nowhere in the tool's source is a word with no writer, and no environment changes that.

    #161's finding in miniature — a declaration that describes nothing, sitting where a reader
    would take it for coverage.
    """
    live = sweep.declines()
    monkeypatch.setattr(sweep, "declines",
                        lambda: {**live, "tracked_size": {"drift": "a tag nothing writes -- "
                                                                  "pass --nothing"}})
    assert tags(clean()) == {"unprintable"}
    assert any("tracked_size" in f and "DECLINED drift" in f for f in sweep.findings(clean()))

    # **The marker alone is not the search.** `samples_survey` writes `DECLINED samples`, so a
    # clause looking for the bare word would find one and pass a second, invented tag beside
    # it. Both of #228's mutation-pass survivors here are this shape, one per axis.
    monkeypatch.setattr(sweep, "declines",
                        lambda: {**live, "samples_survey": {
                            **live["samples_survey"],
                            "invented": "a tag beside a real one -- pass --nothing"}})
    assert tags(clean()) == {"unprintable"}, "the tag is part of what is searched for"

    # **And each tool is read against its own source.** `samples_survey` writes
    # `DECLINED samples`; `bridge_rows` does not, so a clause reading the whole tree at once
    # would call this printable when no run of it could ever say so.
    monkeypatch.setattr(sweep, "declines",
                        lambda: {**live, "bridge_rows": {
                            **live["bridge_rows"],
                            "samples": "another tool's tag -- pass --fiji-dir"}})
    assert tags(clean()) == {"unprintable"}, "the corpus is the tool's own file"


def test_every_declared_tag_is_one_a_run_can_actually_print():
    """The live tree, held to clause 9 directly rather than through the sweep — so the failure
    names the tool and the tag, and so a `DECLINES` added tomorrow is caught by the suite and
    not only by a two-minute command somebody has to remember."""
    for tool, entries in sweep.declines().items():
        source = (TOOLS / f"{tool}.py").read_text(encoding="utf-8")
        for tag in entries:
            assert f"{sweep.MARKER} {tag}" in source, f"{tool} can never announce {tag!r}"


def test_decline_shape_clause_fires_alone_on_an_entry_this_sweep_cannot_read(monkeypatch):
    """A `DECLINES` nothing can parse must not read as a `DECLINES` absent: that is the
    direction where a typo becomes a silent exemption, and it is the same clause `declaration`
    has for `BARE_CHECK`."""
    live = sweep.declines()
    monkeypatch.setattr(sweep, "declines", lambda: {**live, "tracked_size": {"?": ""}})
    assert tags(clean()) == {"decline-shape"}

    monkeypatch.setattr(sweep, "declines",
                        lambda: {"tracked_size": {"drift": ""}})
    assert tags(clean()) == {"decline-shape"}, "a tag with no reason is not a declaration"


def test_every_live_decline_declaration_is_one_tag_and_one_restorer():
    """The tree's own, held to the shape, against the real files rather than a fixture — so a
    `DECLINES` typed into a tool tomorrow fails in the suite and not only in a command
    somebody has to remember to run.

    The restorer is what the tag is *for*: #228's definition of a declined comparison is one
    the run could have made and did not, **naming what would restore it**. An entry that says
    only that something was skipped is a caveat, and caveats go in the tool's prose.
    """
    live = sweep.declines()
    assert live, "if this empties, the class has gone away and so has the clause"
    for tool, entries in live.items():
        for tag, why in entries.items():
            assert tag.isidentifier() or "-" in tag, f"{tool}: {tag!r} is not a tag"
            assert why, f"{tool}: {tag!r} has no reason"
            assert "--" in why or "unpack" in why, (
                f"{tool}: {tag!r} names no restorer, so it is a caveat and not a decline")


def test_url_open_survey_declares_nothing_because_nothing_would_restore_its_comparison():
    """#228 named three tools and this is the one that is not in the class, pinned here so the
    ruling outlives the ticket.

    Its `NOTE independent copy: none` reports an absence no argument fixes — the ij1 source
    ships two images and neither is this one, and what corroborates the bytes instead is a
    running Fiji's own decode, which its docstring calls stronger than a second copy. A
    `DECLINES` here would put a standing caveat in a census whose only value is being short.
    """
    path = TOOLS / "url_open_survey.py"
    assert sweep.decline_spec(path) is None
    assert "#228" in path.read_text(encoding="utf-8"), "and the ruling is recorded beside it"


def test_run_one_reads_the_marker_off_the_child_rather_than_off_a_declaration(monkeypatch):
    """End to end through the one function that sees a real process, because the whole design
    is that the omission comes from the **run**. Both streams: which one a tool prints to is
    its own choice and not a statement."""
    class Done:
        returncode = 0
        stdout = b"  DECLINED samples: not run\nsomething else\n"
        stderr = b"DECLINED other: on the error stream\n"

    monkeypatch.setattr(sweep.subprocess, "run", lambda argv, **kw: Done())
    assert sweep.run_one(TOOLS / "samples_survey.py")["declined"] == ("samples", "other")


def test_the_child_arm_answers_the_half_of_228_that_needs_no_subprocess(monkeypatch, capsys):
    """`decline-shape` reads only the tree, so the child can run it; `undeclined` needs the
    runs, so it cannot. The child says how many declines it derived, for the same reason it
    says how many declarations: a population it reports is a population somebody can check."""
    monkeypatch.setenv(sweep.CHILD, "1")
    monkeypatch.setattr(sweep, "run_one", stub_run)
    assert sweep.check() == 0
    assert "declines" in capsys.readouterr().out

    monkeypatch.setattr(sweep, "declines", lambda: {"tracked_size": {"drift": ""}})
    assert sweep.check() == 1, "the child gates on the shape clause"
    assert "decline-shape" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [[], ["--check"]])
def test_both_arms_of_main_are_reachable(monkeypatch, argv):
    monkeypatch.setattr(sweep, "run_one", stub_run)
    monkeypatch.delenv(sweep.CHILD, raising=False)
    assert sweep.main(argv) == 0


# ---------------------------------------------------------------------------
# Parallel sweep: the width must change the wall clock and nothing else
# ---------------------------------------------------------------------------

def _stub_population(monkeypatch):
    """Five fake tools, one of them `slow:`, and a `run_one` that finishes the early ones last, so
    a sweep that kept completion order rather than population order would come back reversed."""
    import time

    names = ["alpha", "bravo", "charlie", "delta", "echo"]
    delays = {"alpha": 0.08, "bravo": 0.06, "charlie": 0.04, "delta": 0.02, "echo": 0.0}
    paths = [pathlib.Path(f"{n}.py") for n in reversed(names)]   # unsorted on purpose

    def fake_run(path):
        time.sleep(delays[path.stem])
        return row(path.stem, "green", exit=0, seconds=delays[path.stem])

    monkeypatch.setattr(sweep, "population", lambda: paths)
    monkeypatch.setattr(sweep, "declared", lambda: {"charlie": ("slow", "costly")})
    monkeypatch.setattr(sweep, "run_one", fake_run)
    return names


def test_the_sweep_is_the_same_rows_at_any_width_and_in_sorted_order(monkeypatch):
    names = _stub_population(monkeypatch)
    serial = sweep.sweep(slow=False, workers=1)
    wide = sweep.sweep(slow=False, workers=4)
    assert serial == wide
    assert [r["tool"] for r in wide] == names, "population order, held-back row included"
    assert [r["outcome"] for r in wide] == ["green", "green", "not-run", "green", "green"]

    assert sweep.sweep(slow=True, workers=1) == sweep.sweep(slow=True, workers=4)
    assert all(r["outcome"] == "green" for r in sweep.sweep(slow=True, workers=4))


def test_a_sweep_refuses_a_width_below_one(monkeypatch):
    _stub_population(monkeypatch)
    with pytest.raises(ValueError, match="workers must be >= 1"):
        sweep.sweep(workers=0)


def test_main_refuses_a_width_below_one():
    with pytest.raises(SystemExit) as stop:
        sweep.main(["--workers", "0"])
    assert stop.value.code != 0


def test_main_forwards_workers_to_the_gate_and_to_the_sweep(monkeypatch):
    got = {}
    monkeypatch.setattr(sweep, "check",
                        lambda quiet=False, slow=False, workers=None: got.update(check=workers) or 0)
    assert sweep.main(["--check", "--workers", "2"]) == 0
    assert got["check"] == 2

    monkeypatch.setattr(sweep, "sweep",
                        lambda slow=False, workers=None: got.update(sweep=workers) or [])
    monkeypatch.setattr(sweep, "report", lambda rows: "REPORT")
    monkeypatch.setattr(sweep, "findings", lambda rows: [])
    assert sweep.main(["--workers", "3"]) == 0
    assert got["sweep"] == 3


def test_heaviest_first_orders_by_test_size_then_name_and_tolerates_missing_files(monkeypatch, tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_big.py").write_text("x" * 50)
    (tmp_path / "tests" / "test_mid.py").write_text("x" * 20)
    monkeypatch.setattr(sweep, "REPO", tmp_path)
    paths = [pathlib.Path(f"{n}.py") for n in ("zzz", "mid", "aaa", "big")]
    got = sweep.heaviest_first(paths)
    assert [p.stem for p in got] == ["big", "mid", "aaa", "zzz"]


def test_the_sweep_submits_heaviest_first_but_returns_population_order(monkeypatch, tmp_path):
    names = _stub_population(monkeypatch)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_echo.py").write_text("x" * 9)
    monkeypatch.setattr(sweep, "REPO", tmp_path)
    submitted = []
    real_map = sweep.concurrent.futures.ThreadPoolExecutor.map

    def _record_map(self, fn, iterable, *args, **kwargs):
        items = list(iterable)
        submitted.extend(p.stem for p in items)
        return real_map(self, fn, items, *args, **kwargs)

    monkeypatch.setattr(sweep.concurrent.futures.ThreadPoolExecutor, "map", _record_map)
    rows = sweep.sweep(slow=False, workers=4)
    assert submitted[0] == "echo", "the tool with a test file goes first"
    assert [r["tool"] for r in rows] == names
    assert rows == sweep.sweep(slow=False, workers=1)


def test_default_workers_is_capped_at_eight():
    import os

    assert sweep.DEFAULT_WORKERS == min(8, os.cpu_count() or 1)
