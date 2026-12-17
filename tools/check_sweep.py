"""Every `--check` in this repo, run — the population, and the second reading beside it (#196).

`tools/import_survey.py --check` was red for three weeks and nothing in this repository could
see it ([#168](https://github.com/aseeber/PyFiji/issues/168)). The cause is not that tool. **The
population of instruments was derived nowhere**, so a `--check` was green on the day somebody
typed its name and unexamined every day after.

    python tools/check_sweep.py            # the census: declared beside measured
    python tools/check_sweep.py --check    # the same sweep, as a gate
    python tools/check_sweep.py --slow     # include the tools that declare themselves slow

**There is no committed asset here, and that is the design rather than an omission.** A table
this instrument wrote and then checked itself against would be exactly the staleness it exists
to prevent: the row would go on saying `green` for as long as nobody re-swept, which is #168
with an extra file. So the answer is live by construction — `--check` *runs* them — and what is
authored is one line per tool that cannot answer, beside that tool.

WHAT A TOOL DECLARES, AND WHERE
===============================
`BARE_CHECK`, a module-level string, in the tool. Absent means the common case and the default:
**a bare `--check` answers, quickly, and exits 0.** Almost every tool declares nothing; read how
many off the report's own count rather than from this paragraph, which is map #140's rule about
numbers in prose and this file is one `git pull` from being an example of it.

`fiji_locks.declared_but_not_needed()` is the shape — declared beside the tool, measured by the
sweep, disagreement is a finding, **in both directions**. Beside the tool rather than in a table
here, and [#161](https://github.com/aseeber/PyFiji/issues/161) is why: `fiji_locks`' own
population rule was a list of files somebody had typed, and it excluded the two files it was
written to describe. `check_clauses.RED_ON_PURPOSE` is that shape today, one tool over, and it
is a list in the sweeper.

Two kinds now, and the vocabulary is **closed** — `VOCABULARY` below, checked both ways, so a
declaration nothing here understands is a finding rather than a comment, and a kind nothing
declares cannot outlive its last tool:

| kind | what it claims | what the sweep expects |
| --- | --- | --- |
| `needs: <what to pass>` | a bare `--check` has nothing to compare against | a non-zero exit, and **no traceback** |
| `slow: <cost and why>` | green, and expensive enough to be opt-in | not run without `--slow`, and said so |

**There was a third, and [#229](https://github.com/aseeber/PyFiji/issues/229) retired it.**
`reading: <why>` claimed that a tool's non-zero exit was a reading rather than a gate, and it
expected red. One tool ever declared it — `menutree`, saying its Qt comparison tracked map
#140's backlog — and #229 ran both arms of that command and measured the premise false: the
comparison is install-gated, it is green with `--ijpath`, and what the standing red tracked was
the absent install. With that corrected nothing declares the kind, clause 2 below fires, and
the rule it enforces is `command_survey.MECHANISM_NAMES`': a word whose last writer has left is
dropped rather than kept warm. The finding worth carrying forward is the one #228 wrote down
from the other side and this is the evidence for — **a red that is red whatever the run reads
carries no bit at all**, and it hid a green here for as long as nothing invoked the command. A
tool that wants the kind back re-adds it to `VOCABULARY` with this paragraph as the argument it
has to beat.

An argparse exit 2 and a `ModuleNotFoundError` are not the same statement as *"this check needs
an install"*, and a sweep cannot tell either of them from a crash — which is the whole of what
`needs:` fixes. The wording of the omission is `samples_survey`'s, because it is the one tool
that already had it: **an omission, not a pass.**

A CHECK THAT DECLINED A COMPARISON, WHICH IS THE FOURTH SHAPE (#228)
====================================================================
`samples_survey --check` prints *"not run — pass `--fiji-dir` to compare (an omission, not a
pass)"* and exits 0, and both halves of that are right: nothing it promised broke, and the
comparison did not happen. [#228](https://github.com/aseeber/PyFiji/issues/228) asked whether
such a tool should exit non-zero. **It should not, and the exit code is the wrong channel
anyway** — it carries one bit, and what a reader needs is *which* comparison and *what would
restore it*. Turning these red would also have cost each of them a `reading:` declaration —
that a non-zero exit is a reading rather than a gate — converting a live gate into a standing
red, and [#229](https://github.com/aseeber/PyFiji/issues/229) was named here as this
repository's worked example of what a standing red hides. It resolved as one: `menutree`'s
standing red hid a `--check --ijpath` that was **green**, over all 115 popups, and nothing could
see that because nothing had run the command. #229's answer is this section's own answer —
`menutree` took a second `DECLINES` entry, the declaration went away, and `reading:` went with
it. Which makes the ruling above stronger than it was when it was an argument: this is the one
tool that ever took the other road, and the other road is where the false green was.

So the **run** says it, in one line this sweep reads off the child's own output, and the tool
declares the same tags beside itself:

    DECLINED samples: not run — pass --fiji-dir to compare (an omission, not a pass)

    #: `tools/check_sweep.py` reads this (#228).
    DECLINES = ("samples: the install's samples/ against this table -- pass --fiji-dir",)

**What counts, and the definition is `samples_survey`'s own sentence**: a comparison this run
*could* have made and did not, because something it needs was not supplied — and it can name
what would restore it. *Pass `--fiji-dir` to compare* is an omission a reader can undo, and
that is the line, because it is the one a machine can act on. #196 quoted that sentence as the
vocabulary the others wanted; the reusable part of it turns out to be the **restorer**, not the
parenthesis.

THE POPULATION WAS NOT THREE, AND IT WAS WRONG IN BOTH DIRECTIONS
=================================================================
#228 named three, read off one sweep's `tail` column. #228 then ran every `--check` in the tree
and read the whole of each one's output rather than its last line. Measured, the three are
neither one class nor the population:

| tool | the comparison it declines | restored by |
| --- | --- | --- |
| `samples_survey` | the install's `samples/` against the committed table | `--fiji-dir` |
| `affine_fit_survey` | the fifth candidate's score | `--port-mapping` |
| `bridge_rows` | the script-row derivation against an install | `--ijpath` |
| `command_survey` | the ratchet over the rows an install contributes | `--ijpath` |
| `menutree` | reconciling the inventory against the install | `--ijpath` |
| `menutree` | PyFiji's built popups against the reference (#229) | `--ijpath` |
| `mechanism_reach` | re-deriving the calibration | an ij1 tree at `build/ij1src` |

`bridge_rows`, `command_survey` and `menutree` were never named, and `command_survey`'s source
had already written this ticket's whole argument from the other side — *"a check that silently
softened when the flag was absent would be soft on every CI run"* — and answered it by saying
so out loud rather than by failing. That is the ruling above, reached independently by a tool
the ticket did not look at.

**`url_open_survey` is not in this class.** Its `NOTE independent copy: none` names an absence
nothing restores: the ij1 source ships `about.jpg` and `microscope.gif`, the jar ships no
images, and the install's `samples/` holds a different file. There is no flag. What corroborates
those bytes is a running Fiji's own decode of the same URL, recorded in `command-effects.tsv`
and reproduced exactly — which its docstring calls stronger than a second copy. So the NOTE is a
**standing caveat**, and that is a different and much larger class: eleven of these runs print
one, spelled *"NOT checked, and not checkable by any query"* or *"WHAT THIS CANNOT ASSERT"*.
That eleven is a hand count taken once over the whole sweep's output and wired to nothing, so it
will go stale; it is here to say the two classes are not the same, not to be relied on. A tool
that declines nothing must not be given a `DECLINES`: the whole value of this channel is that
its census is short and every line of it is actionable.

**`mechanism_reach` is why the marker is on the run and not in a table here.** Its decline fires
only where `build/ij1src` is absent, and that directory is untracked — so on this box it does
not fire at all, and an authored list of three, five or six would have been wrong the day it was
written, for a different reason each time. #161 is the same finding one tool over.

BOTH DIRECTIONS ARE GATED, AND THE SECOND ONE HAD TO CHANGE ITS QUESTION
=======================================================================
A run that prints a tag its tool does not declare is a **finding**: #168's shape for this
class, and what catches a comparison newly skipped.

The other direction is *"a tag declared and not printed"*, and asked that way it is not
answerable. `mechanism_reach`'s tag is silent wherever somebody unpacked the tarball and live
wherever they did not, so a gate on *did this run print it* would make this sweep's verdict a
property of a gitignored directory — #180 measured that exact failure from the other side, in
a worktree missing its `build/` artifacts. So the question narrows to one with no such
dependence: **can this tool print the tag at all?** Either `DECLINED <tag>` is a literal in its
source or the declaration is a word with no writer, which is #161's finding in miniature and is
`fiji_locks.declared_but_not_needed()`'s both-directions rule arriving intact after all.

What *"did it fire here"* gets instead is the census in the report, which lists the
declared-and-silent tags rather than dropping them — caution 116's rule, that a silenced
reference is how a measurement expires unnoticed.

WHY THE Fiji-LOCK POPULATION IS NOT THE EXCLUSION, WHICH IS THIS SWEEP'S OWN FIRST FINDING
==========================================================================================
#196 settled that a sweep should exclude the Fiji-side instruments by asking
`fiji_locks.py --census` rather than by carrying a list. Measured, that exclusion is wrong, and
it is wrong in the direction that hides things:

**the lock is a property of a *file*, and `--check` is an *arm*.** `fiji_locks.needs_session`
reads the launch line a file records for itself, and `locks_for` adds the desktop off a path
list; neither asks which arm. Nine `tools/*.py` hold a lock and seven of those take `--check`.
Run without any Fiji, **five of the seven are green** — `launch_forms`, `menupopup`,
`native_filedialog`, `prefs_isolation`, `session_witness`, every one an offline comparison
against a committed table. `qt_origins` refuses for an install it declares. **And the seventh
was the red one, and is green now**: `menutree`'s comparison turned out to need an install it
had never been given, so it declines instead of failing
([#229](https://github.com/aseeber/PyFiji/issues/229)) — which strengthens the ruling rather
than weakening it, because the one tool this exclusion would have hidden was the one carrying a
verdict nobody had read.

`launch_forms --check` settles it on the exclusion's own terms: `tests/test_launch_provenance.py`
already drives it, as a subprocess, and has since it was written. A rule that excludes an
instrument the suite is already running is not describing the world.

So the population here is every `tools/*.py` that takes `--check`, and nothing is excluded by
where its file's other arms go. `fiji_locks` is still the right question for *scheduling a
launch*; it is the wrong question for *whether a check can run*.

WHAT THIS CANNOT SEE
====================
**A `--check` driven with its derivation stubbed.** `tests/test_menu_geometry.py`'s
`menutree --check` test monkeypatches `tree_for`, `predict`, `pyfiji_popups` and `report_check`
before asserting `main(["--check"]) == 0`, and says so in its own docstring: it is asserting
argument handling. That is correct for what it tests and it was **not** evidence the check was
green — `menutree --check` exited 1 for as long as nothing else invoked it. This is a fourth
shape beside `docs/agents/testing-instruments.md`'s: there, a test asserting a non-zero exit
cannot tell one clause from another; here, a test asserting a *zero* exit over a stubbed
derivation cannot tell a green check from an absent one. Running the tool is what closes it, and
running the tool is all this file does.

**And the stub was wrong in both directions at once, which is the sharper reading.** This sweep
ran the command, found the red, and #196 declared it. #229 then ran the *other* arm and found
the red was a comparison with no install: `--check --ijpath` is green over all 115 popups. So
the stubbed zero said green where the command said red, and the command said red where the
subject was right. Neither was a reading of PyFiji. What settled it was running the thing twice
with different arguments, which no declaration and no stub can substitute for.

**Whether a green `--check` checks anything.** That is `tools/check_clauses.py`'s question and
this one does not repeat it: 242 of 537 clauses never fire (read 2026-08-28 off that tool,
which is where a reader should take it from; the pair said 307 of 429 when this was written and
both halves have moved), and every one of those tools is
green here. The two instruments are complements — that one asks whether a clause can be told
from deletion, this one asks whether the command runs at all.

**A comparison skipped with no line at all.** The channel above reads what a run *says*, so a
tool that drops a comparison in silence is exactly as invisible as it was before #228 — that
was the ticket's own caution and it survives its answer. What changed is that the six tools
which do say it now say it in one shape, so the next silent one is a tool missing from a census
rather than a sentence nobody parsed. `mechanism_reach` was a third of the way there already
and is the measured example: it appended *"Re-derivation SKIPPED: no ij1 source tree"* to the
tail of a paragraph, where no reader and no sweep would find it.
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import functools
import os
import pathlib
import re
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"

#: `--check` children run at once. Conservative on purpose: the slowest tool is far below
#: `LOUD_SECONDS`, and the box is shared with a running Fiji.
DEFAULT_WORKERS = min(8, os.cpu_count() or 1)

#: The closed vocabulary of `BARE_CHECK`, and the outcome each kind claims. Checked in both
#: directions: a declaration whose kind is not here is a finding, and a kind nothing declares is
#: a finding too — `command_survey.MECHANISM_NAMES`' retirement rule, which caught its own last
#: entry leaving. The value is what `--check` asserts the measured outcome to be.
#:
#: `reading: <why>` was the third and #229 retired it; the docstring above carries the argument,
#: and clause 2 is what made keeping it impossible rather than merely untidy.
VOCABULARY = {
    "needs": "refused",      # a bare --check has nothing to compare against
    "slow": "green",         # green, and opt-in; not run at all without --slow
}

#: The word a run prints where it declines a comparison, and the pattern this sweep reads it
#: back with (#228). One line, tagged like a `findings()` complaint, so the omission is read off
#: the **run** rather than off a declaration — which is what makes `mechanism_reach`'s
#: environment-conditional decline visible on the box where it actually happens.
#:
#: The pattern is built from `MARKER` rather than spelled a second time, so there is exactly one
#: place the word is written and a tool cannot drift from the reader. It anchors at the start of
#: a line, which is why the report below prints its census as a table and never as a marker line:
#: a sweep that swept itself would otherwise read its own summary back as six fresh declines.
MARKER = "DECLINED"
DECLINED_LINE = re.compile(r"^\s*" + MARKER + r"[ \t]+([A-Za-z0-9_.-]+)")

#: The env var the parent sets on the child when it sweeps **itself**. #196 asked whether a
#: sweep tool is inside its own population, with `fiji_locks` as the prior art for one that is.
#: It is, and the recursion is cut at one level here rather than by an exemption: the child does
#: the population and the declarations — everything except the fan-out — so its row is measured
#: and not assumed. `fiji_locks` excludes itself by name for a reason that does not transfer; it
#: *is* the lock, and this is not the checks.
CHILD = "PYFIJI_CHECK_SWEEP_CHILD"

#: A tool that has not answered in this long is a finding rather than a slow row. Its own
#: verdict, because `docs/agents/testing-instruments.md`'s second rule is that a hang must not
#: read as slowness and slowness must not read as a kill.
TIMEOUT = 600.0

#: What `--check` calls expensive when a tool has not declared itself `slow:`. Not a gate — the
#: sweep reports it — because the cost of a check is a fact about the tool and this instrument
#: is not the place to ration it. It is here so that the next `slow:` declaration is prompted by
#: a measurement rather than by somebody noticing the wait.
LOUD_SECONDS = 30.0


@functools.lru_cache(maxsize=1)
def population() -> tuple[pathlib.Path, ...]:
    """Every `tools/*.py` that takes a `--check` flag. **Derived, which is the whole ticket.**

    The test is the literal `"--check"` in the source, which is how `check_clauses.pairs()`
    derives the same population and is the same string an `add_argument` has to contain. A tool
    joins this sweep by existing, so the failure #168 describes — a check nothing enumerates —
    cannot recur by omission. It can still recur by a tool declaring the wrong thing, which is
    what the two-way ratchet below is for.

    **Memoised, and it is the AST parses rather than the file reads.** `findings` asks for the
    declarations and a caller that runs it per row turns fifty-odd parses into thousands — 20 s
    a call, measured, before this decorator. One derivation per process is where
    `command_survey.pyfiji_rows` lands too, for the harder version of the same reason.
    """
    return tuple(p for p in sorted(TOOLS.glob("*.py"))
                 if '"--check"' in p.read_text(encoding="utf-8"))


def declaration(path: pathlib.Path) -> tuple[str, str] | None:
    """`BARE_CHECK` as `(kind, why)`, or `None` where the tool declares nothing.

    **Read by AST rather than by import**, and that is not tidiness. Importing these modules
    runs whatever they do at import time, and several read a preference — `prefs.load()` raises
    `PrefsLoadedTooLate` once a key has been served from its default, which is the ordering
    guarantee `command_survey.live_refusals` carries a paragraph about. A sweep that imported
    fifty-one tools to read one string each would be deciding their import order for them.

    A malformed value is returned as `("?", raw)` rather than dropped: `findings` complains
    about it, and a declaration nothing understands must not read as a declaration absent.
    """
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if not isinstance(node, ast.Assign):
            continue
        names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if "BARE_CHECK" not in names:
            continue
        if not (isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            return ("?", "BARE_CHECK is not a string literal")
        raw = node.value.value
        kind, _, why = raw.partition(":")
        return (kind.strip(), why.strip() or "(no reason given)")
    return None


@functools.lru_cache(maxsize=1)
def declared() -> dict[str, tuple[str, str]]:
    """`tool -> (kind, why)` over the whole population, for the tools that declare."""
    out = {}
    for path in population():
        found = declaration(path)
        if found is not None:
            out[path.stem] = found
    return out


def decline_spec(path: pathlib.Path) -> dict[str, str] | None:
    """`DECLINES` as `{tag: why}`, or `None` where the tool declares no declines (#228).

    Read by AST for `declaration`'s reason — importing fifty-odd tools to read one constant
    each would be deciding their import order for them, and several raise at import once a
    preference has been served from its default.

    A malformed entry survives as a tag mapped to `""` rather than being dropped, so the
    `decline-shape` clause can complain about it. A declaration nothing here understands must
    not read as a declaration absent, which is the same rule `declaration` applies one seam
    over and the same one #161 found `fiji_locks` breaking.
    """
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if not isinstance(node, ast.Assign):
            continue
        if "DECLINES" not in [t.id for t in node.targets if isinstance(t, ast.Name)]:
            continue
        if not isinstance(node.value, (ast.Tuple, ast.List)):
            return {"?": ""}
        out: dict[str, str] = {}
        for element in node.value.elts:
            if not (isinstance(element, ast.Constant)
                    and isinstance(element.value, str)):
                out["?"] = ""
                continue
            tag, _, why = element.value.partition(":")
            out[tag.strip() or "?"] = why.strip()
        return out
    return None


@functools.lru_cache(maxsize=1)
def declines() -> dict[str, dict[str, str]]:
    """`tool -> {tag: why}` over the whole population, for the tools that declare a decline."""
    out = {}
    for path in population():
        found = decline_spec(path)
        if found is not None:
            out[path.stem] = found
    return out


def declined_tags(text: str) -> tuple[str, ...]:
    """Every tag a run announced it was declining, in the order the run said them.

    Duplicates are kept: a tool that declines the same comparison twice in one run is saying
    something, and collapsing it here would be this sweep deciding what a run meant.
    """
    return tuple(m.group(1) for m in (DECLINED_LINE.match(line)
                                      for line in text.splitlines()) if m)


def classify(code: int, err: str, killed: bool) -> str:
    """What one run did, in this sweep's own five words.

    `refused` and `threw` are the split that #196 asks for and the reason the vocabulary exists:
    an argparse exit 2 and a `ModuleNotFoundError` are both *"I could not start"* and a bare
    exit code cannot tell either from a crash. They are separated here by shape and then held
    against what the tool **declared**, which is the only thing that can tell a refusal it meant
    from one it did not.
    """
    if killed:
        return "timed-out"
    if code == 0:
        return "green"
    if "Traceback" in err and "ModuleNotFoundError" not in err \
            and "ImportError" not in err:
        return "threw"
    if code == 2 or "ModuleNotFoundError" in err or "ImportError" in err:
        return "refused"
    return "red"


def run_one(path: pathlib.Path) -> dict:
    """One tool's bare `--check`, in its own process, with the sweep's own env on the child."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if path.name == pathlib.Path(__file__).name:
        env[CHILD] = "1"
    started = time.time()
    killed = False
    try:
        done = subprocess.run([sys.executable, str(path), "--check"], capture_output=True,
                              cwd=str(REPO), env=env, timeout=TIMEOUT)
        code, out, err = done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired as expired:
        killed, code, out, err = True, 1, expired.stdout, expired.stderr
    err = (err or b"").decode("utf-8", "replace")
    out = (out or b"").decode("utf-8", "replace")
    last = err.strip() or out.strip()
    return {"tool": path.stem,
            "outcome": classify(code, err, killed),
            "exit": code,
            "seconds": round(time.time() - started, 1),
            # Both streams, because which one a decline lands on is a tool's choice and not a
            # statement -- `affine_fit_survey` prints its SKIP to stdout and `menutree` writes
            # part of its report to an `out=` the caller supplies.
            "declined": declined_tags(out) + declined_tags(err),
            "tail": (last.splitlines() or [""])[-1][:160]}


def heaviest_first(paths: list[pathlib.Path]) -> list[pathlib.Path]:
    """Submission order: biggest `tests/test_<tool>.py` first, name ascending on ties, none = 0.

    Only the order work is handed out in; `sweep` rebuilds the rows in population order.
    """
    def size(path: pathlib.Path) -> int:
        test = REPO / "tests" / f"test_{path.stem}.py"
        return test.stat().st_size if test.exists() else 0
    return sorted(paths, key=lambda path: (-size(path), path.stem))


def sweep(slow: bool = False, workers: int | None = None) -> list[dict]:
    """Every tool in the population, run, plus a row for each one held back as `slow:`.

    A held-back tool gets its own outcome rather than being dropped, because a row that is not
    there and a row that is green are the same shape to a reader. `samples_survey`'s wording.

    `workers` children run at once (default `DEFAULT_WORKERS`); the rows come back in sorted
    population order whatever the width, because `executor.map` keeps its input's order.
    """
    w = DEFAULT_WORKERS if workers is None else int(workers)
    if w < 1:
        raise ValueError(f"workers must be >= 1, got {w}")
    marks = declared()
    ordered = sorted(population())
    held = [marks.get(path.stem, ("", ""))[0] == "slow" and not slow for path in ordered]
    to_run = [path for path, hold in zip(ordered, held, strict=True) if not hold]
    if w > 1 and len(to_run) > 1:
        order = heaviest_first(to_run)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(w, len(to_run))) as pool:
            done = dict(zip(order, pool.map(run_one, order), strict=True))
        ran = iter([done[path] for path in to_run])
    else:
        ran = iter([run_one(path) for path in to_run])
    rows = []
    for path, hold in zip(ordered, held, strict=True):
        if hold:
            rows.append({"tool": path.stem, "outcome": "not-run", "exit": None,
                         "seconds": 0.0, "declined": (),
                         "tail": "declared slow: pass --slow (an omission, not a pass)"})
        else:
            rows.append(next(ran))
    return rows


def findings(rows: list[dict]) -> list[str]:
    """Every complaint, tagged, so a test can assert **which** clause fired.

    `docs/agents/testing-instruments.md`'s house style, and the reason it exists is that a test
    asserting a non-zero exit cannot tell one clause from another — measured twice, over two
    unrelated tools, before anybody wrote it down.
    """
    bad: list[str] = []
    marks = declared()
    seen = {row["tool"]: row for row in rows}

    # 1. the vocabulary is closed, in the direction where a typo becomes a silent exemption
    for tool, (kind, why) in sorted(marks.items()):
        if kind not in VOCABULARY:
            bad.append(f"vocabulary: {tool} declares BARE_CHECK {kind!r}, which is not one of "
                       f"{sorted(VOCABULARY)} ({why})")

    # 2. and in the other direction, so a kind nothing declares cannot outlive its last tool
    for kind in sorted(VOCABULARY):
        if not any(k == kind for k, _ in marks.values()):
            bad.append(f"dead-kind: nothing declares BARE_CHECK {kind!r} any more; drop it from "
                       f"VOCABULARY, or the next tool to need it will find a word with no reader")

    # 3. a tool that declared, and did not do what it declared
    for tool, (kind, why) in sorted(marks.items()):
        row = seen.get(tool)
        if row is None or kind not in VOCABULARY or row["outcome"] == "not-run":
            continue
        if row["outcome"] != VOCABULARY[kind]:
            bad.append(f"declared: {tool} declares {kind!r} ({why}) and its bare --check is "
                       f"{row['outcome']}, exit {row['exit']} -- {row['tail']}")

    # 4. and a tool that did not declare, and needed to. **This is #168**: the check that was
    #    red for three weeks would have landed here on its first sweep.
    for tool, row in sorted(seen.items()):
        if tool in marks or row["outcome"] in ("green", "not-run"):
            continue
        bad.append(f"undeclared: {tool} --check is {row['outcome']} (exit {row['exit']}) and "
                   f"declares no BARE_CHECK -- {row['tail']}")

    # 5. a traceback is nobody's declaration. `needs:` claims a precondition and `slow:` claims
    #    a cost, and neither of them claims a crash -- so this fires even for a tool that
    #    declared, which is the one clause no declaration can silence.
    for tool, row in sorted(seen.items()):
        if row["outcome"] in ("threw", "timed-out"):
            bad.append(f"crashed: {tool} --check {row['outcome']} -- {row['tail']}")

    # 6. the sweep's own row, which is the answer to "does it sweep itself". A green child is
    #    the whole of the claim; an absent one means the recursion guard stopped it running.
    mine = pathlib.Path(__file__).stem
    if seen.get(mine, {}).get("outcome") not in ("green", None) or mine not in seen:
        bad.append(f"self: {mine} is in its own population and its row is "
                   f"{seen.get(mine, {}).get('outcome', 'absent')}")

    # 7. a run that declined a comparison its tool never declared. **This is #228**: a check
    #    that started, ran and skipped a comparison while reporting success. It is #168's shape
    #    for the fourth kind of omission -- and it is the only direction gated, because the
    #    other one is a property of an untracked `build/ij1src` rather than of the tool.
    spec = declines()
    for tool, row in sorted(seen.items()):
        for tag in dict.fromkeys(row.get("declined", ())):
            if tag not in spec.get(tool, {}):
                known = sorted(spec.get(tool, {})) or "nothing"
                bad.append(f"undeclined: {tool} --check declined {tag!r} and its DECLINES names "
                           f"{known} -- a comparison skipped is not a comparison passed")

    # 8. and a `DECLINES` this file cannot read, which is `declaration`'s malformed case one
    #    seam over: an entry with no tag or no reason is not a declaration, and reading it as
    #    one would exempt the very tool it was written for.
    for tool, entries in sorted(spec.items()):
        for tag, why in sorted(entries.items()):
            if tag == "?" or not why:
                bad.append(f"decline-shape: {tool} declares a DECLINES entry this sweep cannot "
                           f"read ({tag!r} -> {why!r}); each one is '<tag>: <what is not "
                           f"compared, and what would restore it>'")

    # 9. **the other direction, and it is asked statically because the dynamic form is not
    #    answerable.** *Did this run print the tag* depends on the environment --
    #    `mechanism_reach`'s fires only where the gitignored `build/ij1src` is absent -- so
    #    gating on it would make this sweep's verdict a property of an untracked directory.
    #    *Can this tool print the tag at all* has no such dependence: the marker line is a
    #    literal in the source or the declaration is a word with no writer, which is #161's
    #    finding in miniature. Each tool is read against **its own** tags and nothing else, so
    #    this file's own worked example in the docstring above cannot be anybody's hit.
    for tool, entries in sorted(spec.items()):
        source = (TOOLS / f"{tool}.py").read_text(encoding="utf-8")
        for tag in sorted(entries):
            # An entry clause 8 already refused is one defect, not two.
            if tag != "?" and entries[tag] and f"{MARKER} {tag}" not in source:
                bad.append(f"unprintable: {tool} declares a decline tagged {tag!r} and its "
                           f"source never writes '{MARKER} {tag}', so no run can announce it "
                           f"-- write the marker at the head of the line that declines")
    return bad


def report(rows: list[dict]) -> str:
    marks = declared()
    out = ["EVERY --check IN THIS REPO, RUN -- declared beside measured (#196)", ""]
    out.append(f"  {len(rows)} tools in tools/*.py take --check, derived from the tree.")
    out.append("")
    out.append(f"  {'tool'!s:<24} {'measured'!s:<10} {'exit'!s:6} {'sec'!s:7}  {'declared'}")
    for row in sorted(rows, key=lambda r: (r["outcome"] == "green", r["tool"])):
        kind, why = marks.get(row["tool"], ("", ""))
        note = f"{kind}: {why}" if kind else ""
        loud = f"  <-- over {LOUD_SECONDS:.0f} s and not declared slow:" if (
            row["seconds"] >= LOUD_SECONDS and kind != "slow") else ""
        out.append(f"  {row['tool']!s:<24} {row['outcome']!s:<10} {(row['exit'] if row['exit'] is not None else '-')!s:6} {row['seconds']!s:7}  {note[:70]}{loud}")
    out.append("")
    for name in sorted({r["outcome"] for r in rows}):
        names = [r["tool"] for r in rows if r["outcome"] == name]
        out.append(f"  {name:11} {len(names):3}  {' '.join(names)}")
    out.append(f"  {'total sec':11} {round(sum(r['seconds'] for r in rows), 1)}")
    out.append("")
    out.extend(decline_census(rows))
    return "\n".join(out)


def decline_census(rows: list[dict]) -> list[str]:
    """Every comparison this sweep's runs declined, derived from the runs (#228).

    **Printed as a table and never as a marker line**, because this tool is inside its own
    population: a census that echoed the word back at the start of a line would be read as six
    fresh declines the next time a parent swept a child. `redaction_sweep` spells its search
    terms in halves for the same reason and `claim_audit` writes its own idiom as two pieces;
    here the shape of the line is what keeps the file from being its own hit, which is stronger
    than a spelling because it survives somebody rewording the row.

    Declared-and-silent tags are listed rather than dropped. They are not a finding -- see the
    module docstring, and `mechanism_reach` is the measurement -- but a declaration nobody
    re-reads is how one stops being true, so it is printed where the next reader will trip over
    it.
    """
    spec = declines()
    fired = [(r["tool"], tag) for r in sorted(rows, key=lambda r: r["tool"])
             for tag in dict.fromkeys(r.get("declined", ()))]
    silent = [(tool, tag) for tool, entries in sorted(spec.items()) for tag in sorted(entries)
              if tag not in dict.fromkeys(
                  next((r.get("declined", ()) for r in rows if r["tool"] == tool), ()))]
    out = [f"  COMPARISONS DECLINED BY THESE RUNS -- {len(fired)} of "
           f"{sum(len(e) for e in spec.values())} declared, over {len(spec)} tools (#228)"]
    for tool, tag in fired:
        out.append(f"    ran, declined  {tool!s:<22} {tag!s:<12} {spec.get(tool, {}).get(tag, '(undeclared)')[:78]}")
    for tool, tag in silent:
        out.append(f"    declared only  {tool!s:<22} {tag!s:<12} {spec[tool][tag][:78]}")
    out.append("    an omission, not a pass -- samples_survey's wording, and the definition: a "
               "comparison")
    out.append("    this run could have made and did not, naming what would restore it.")
    return out


def check(quiet: bool = False, slow: bool = False, workers: int | None = None) -> int:
    """The sweep, as a gate. **The sweep IS the check** -- there is no cheaper arm.

    A second, cheap arm that read a committed table would be the staleness this instrument
    exists to prevent, so the cost is the point: this command is worth about two minutes and
    every second of it is a tool that answered.
    """
    if os.environ.get(CHILD):
        # Swept by its own parent. Everything except the fan-out, so the row the parent records
        # is measured rather than asserted -- see `CHILD`. The population and the declarations
        # are the half that can be checked without running anything, and they are also the half
        # that fails when somebody adds a tool.
        #
        # `undeclined:` needs the runs and so cannot fire here; `decline-shape:` and
        # `unprintable:` read only the tree and so can, which is the half of #228 a child
        # answers.
        bad = [f for f in findings([]) if not f.startswith(("declared:", "undeclared:",
                                                            "undeclined:", "crashed:", "self:"))]
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad and not quiet:
            print(f"  ok    child sweep: {len(population())} tools derived, "
                  f"{len(declared())} declarations, {sum(len(e) for e in declines().values())} "
                  f"declines, vocabulary closed both ways")
        return 1 if bad else 0

    rows = sweep(slow=slow, workers=workers)
    bad = findings(rows)
    if not quiet:
        print(report(rows))
        print()
        print("  WHAT THIS CANNOT SEE, and the first one has a live example:")
        print("    a --check driven with its derivation stubbed. tests/test_menu_geometry.py")
        print("      asserts menutree --check == 0 with report_check monkeypatched, and says so.")
        print("      It read as green for months while the real command exited 1, and #229 then")
        print("      measured that red to be an absent install rather than a defect -- so the")
        print("      stub was wrong about the verdict in BOTH directions, which is the point.")
        print("    whether a green --check checks anything -- tools/check_clauses.py's question.")
        print("    a comparison skipped with no line at all. #228 gave the ones that DO say so a")
        print("      shape this sweep reads, and the census above is derived from the runs; a")
        print("      tool that drops a comparison in silence is still invisible.")
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    population derived, every tool ran or declared why not, vocabulary "
                  "closed both ways, and the sweep is in its own population")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="run every --check and hold each to what its tool declared")
    ap.add_argument("--slow", action="store_true",
                    help="include the tools that declare themselves slow:")
    ap.add_argument("--workers", type=int, default=None,
                    help="parallel --check subprocesses (default: min(4, cpu_count))")
    args = ap.parse_args(argv)
    if args.workers is not None and args.workers < 1:
        ap.error("--workers must be >= 1")
    if args.check:
        return check(slow=args.slow, workers=args.workers)
    rows = sweep(slow=args.slow, workers=args.workers)
    print(report(rows))
    for line in findings(rows):
        print(f"  FAIL  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
