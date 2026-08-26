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

Three kinds, and the vocabulary is **closed** — `VOCABULARY` below, checked both ways, so a
declaration nothing here understands is a finding rather than a comment:

| kind | what it claims | what the sweep expects |
| --- | --- | --- |
| `needs: <what to pass>` | a bare `--check` has nothing to compare against | a non-zero exit, and **no traceback** |
| `reading: <why>` | a non-zero exit here is a reading, not a gate | red |
| `slow: <cost and why>` | green, and expensive enough to be opt-in | not run without `--slow`, and said so |

An argparse exit 2 and a `ModuleNotFoundError` are not the same statement as *"this check needs
an install"*, and a sweep cannot tell either of them from a crash — which is the whole of what
`needs:` fixes. The wording of the omission is `samples_survey`'s, because it is the one tool
that already had it: **an omission, not a pass.**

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
against a committed table. One refuses for an install it declares. **And one is red.**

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
argument handling. That is correct for what it tests and it is **not** evidence the check is
green — `menutree --check` exits 1. This is a fourth shape beside
`docs/agents/testing-instruments.md`'s: there, a test asserting a non-zero exit cannot tell one
clause from another; here, a test asserting a *zero* exit over a stubbed derivation cannot tell
a green check from an absent one. Running the tool is what closes it, and running the tool is
all this file does.

**Whether a green `--check` checks anything.** That is `tools/check_clauses.py`'s question and
this one does not repeat it: 307 of 429 clauses never fire, and every one of those tools is
green here. The two instruments are complements — that one asks whether a clause can be told
from deletion, this one asks whether the command runs at all.

**A `--check` that exits 0 while declining to compare.** `samples_survey` prints *"not run —
pass `--fiji-dir` to compare (an omission, not a pass)"* and exits 0; `affine_fit_survey` and
`url_open_survey` each `SKIP` a comparison and exit 0. They read as green here because they
*are* green: nothing they promised failed. Making the sweep see the difference means those
tools exiting non-zero, which is a change to three tools' verdicts and is
[#228](https://github.com/aseeber/PyFiji/issues/228), not this file.
"""
from __future__ import annotations

import argparse
import ast
import functools
import os
import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"

#: The closed vocabulary of `BARE_CHECK`, and the outcome each kind claims. Checked in both
#: directions: a declaration whose kind is not here is a finding, and a kind nothing declares is
#: a finding too — `command_survey.MECHANISM_NAMES`' retirement rule, which caught its own last
#: entry leaving. The value is what `--check` asserts the measured outcome to be.
VOCABULARY = {
    "needs": "refused",      # a bare --check has nothing to compare against
    "reading": "red",        # a non-zero exit is a reading rather than a gate
    "slow": "green",         # green, and opt-in; not run at all without --slow
}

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
            "tail": (last.splitlines() or [""])[-1][:160]}


def sweep(slow: bool = False) -> list[dict]:
    """Every tool in the population, run, plus a row for each one held back as `slow:`.

    A held-back tool gets its own outcome rather than being dropped, because a row that is not
    there and a row that is green are the same shape to a reader. `samples_survey`'s wording.
    """
    marks = declared()
    rows = []
    for path in sorted(population()):
        kind = marks.get(path.stem, ("", ""))[0]
        if kind == "slow" and not slow:
            rows.append({"tool": path.stem, "outcome": "not-run", "exit": None,
                         "seconds": 0.0,
                         "tail": "declared slow: pass --slow (an omission, not a pass)"})
            continue
        rows.append(run_one(path))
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

    # 5. a traceback is nobody's declaration. `reading:` claims a verdict, `needs:` claims a
    #    precondition, and neither of them claims a crash -- so this fires even for a tool that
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
    return bad


def report(rows: list[dict]) -> str:
    marks = declared()
    out = ["EVERY --check IN THIS REPO, RUN -- declared beside measured (#196)", ""]
    out.append(f"  {len(rows)} tools in tools/*.py take --check, derived from the tree.")
    out.append("")
    out.append("  %-24s %-10s %6s %7s  %s" % ("tool", "measured", "exit", "sec", "declared"))
    for row in sorted(rows, key=lambda r: (r["outcome"] == "green", r["tool"])):
        kind, why = marks.get(row["tool"], ("", ""))
        note = f"{kind}: {why}" if kind else ""
        loud = f"  <-- over {LOUD_SECONDS:.0f} s and not declared slow:" if (
            row["seconds"] >= LOUD_SECONDS and kind != "slow") else ""
        out.append("  %-24s %-10s %6s %7s  %s%s"
                   % (row["tool"], row["outcome"], row["exit"] if row["exit"] is not None
                      else "-", row["seconds"], note[:70], loud))
    out.append("")
    for name in sorted({r["outcome"] for r in rows}):
        names = [r["tool"] for r in rows if r["outcome"] == name]
        out.append(f"  {name:11} {len(names):3}  {' '.join(names)}")
    out.append(f"  {'total sec':11} {round(sum(r['seconds'] for r in rows), 1)}")
    return "\n".join(out)


def check(quiet: bool = False, slow: bool = False) -> int:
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
        bad = [f for f in findings([]) if not f.startswith(("declared:", "undeclared:",
                                                            "crashed:", "self:"))]
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad and not quiet:
            print(f"  ok    child sweep: {len(population())} tools derived, "
                  f"{len(declared())} declarations, vocabulary closed both ways")
        return 1 if bad else 0

    rows = sweep(slow=slow)
    bad = findings(rows)
    if not quiet:
        print(report(rows))
        print()
        print("  WHAT THIS CANNOT SEE, and the first one has a live example:")
        print("    a --check driven with its derivation stubbed. tests/test_menu_geometry.py")
        print("      asserts menutree --check == 0 with report_check monkeypatched, and says so;")
        print("      the real command exits 1. A stubbed zero is not a green check.")
        print("    whether a green --check checks anything -- tools/check_clauses.py's question.")
        print("    a --check that exits 0 while declining to compare (samples_survey,")
        print("      affine_fit_survey, url_open_survey). #228.")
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
    args = ap.parse_args(argv)
    if args.check:
        return check(slow=args.slow)
    rows = sweep(slow=args.slow)
    print(report(rows))
    for line in findings(rows):
        print(f"  FAIL  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
