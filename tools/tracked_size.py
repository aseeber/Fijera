"""The tracked-size ratchet, moved to the one moment it cannot be run early.

    python tools/tracked_size.py --install-hook
    python tools/tracked_size.py --check

`samples_survey.TRACKED_BYTES` is the denominator every *"X against the repository"*
argument in this repo divides by, and the ratchet around it has fired correctly ten times.
**What failed was the habit it depended on.** `tracked_bytes()` reads the *index*, so a
full green suite before `git add` and one after it are different claims — and the
pre-`git add` run is the one a session naturally does. Six sessions ran the first and
reported it as the second, and three of those — #104, #87 and #115 — left the assertion
red at `HEAD` for the *next* ticket's suite to find.
[#117](https://github.com/aseeber/PyFiji/issues/117) is the seventh restatement refusing to
be written.

WHY A PRE-COMMIT HOOK, AND NOT THE OTHER TWO
--------------------------------------------
#117 offered three shapes. The hook is the only one that removes the human rather than
moving them.

**A `--check` pane in the sweep every session runs has the identical bug.** The sweep is
run when the session decides to run it, which is the same *before `git add`* moment the
suite is run at. Making the check a second thing to remember at a time that was already
wrong is not mechanical; it is the note with an exit code.

**Re-deriving the figure at commit time — rewriting the constant and re-staging it — would
end the drift and the ratchet together.** The number would always be right and nothing
would ever say so out loud, which is the opposite of what the ten firings bought: each one
made a ticket state what its bytes were for. #117 asks for a check that still *fails*.

**And the measurement cannot simply be made time-independent.** The tempting fix is to
count the index plus everything `git ls-files --others --exclude-standard` reports — the
surface `redaction_sweep` sweeps, and *"everything that would go into a commit"*. It is
the wrong quantity here: this checkout deliberately holds `hel1.tif` (7.9 MB) and a
third-party jar untracked and un-ignored, so that sum reads 47% high and answers a
question — *what if I staged everything?* — that nobody is asking.

What is left is to check at a moment that is defined by construction rather than chosen.
`git commit` is that moment, and the tense already matches: `tracked_bytes` reads the index
**because the index is the tree the reader will have**, and in a pre-commit hook the index
*is* the commit being made. The function does not change; only when it is asked.

WHAT THE HOOK COSTS, SAID PLAINLY
---------------------------------
**One command per clone**, because `.git/` is not tracked and no committed file can install
itself. `tests/test_tracked_size.py` fails on a fresh clone naming that command — a red test
once per checkout is a different bet from a note once per commit, and the six firings are
the evidence for taking it.

`git commit --no-verify` skips the hook. That is the escape hatch every hook has; it is
named here rather than discovered, and it is rare enough to be visible in a transcript.

**The constant itself stays in `samples_survey`,** where its history of firings is, and
which is a module about 36 sample images rather than about repository size. That is
residue and it is named as such — the same call
[#102](https://github.com/aseeber/PyFiji/issues/102) made before
[#118](https://github.com/aseeber/PyFiji/issues/118) moved `NotTranscribed`: an address is
its own change, with its own blast radius. This file holds the *mechanism*; it imports the
figure rather than restating it, so the two cannot disagree.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import samples_survey as ss

#: The whole of what git owns. It finds the checkout, finds a Python and hands over, so the
#: tolerance and the constant live in one reviewable place and not in an untracked copy
#: under `.git/hooks/` that no diff would ever show.
#:
#: `exit 0` on a failed `rev-parse` rather than a refusal: a hook that cannot locate the
#: checkout has measured nothing, and a commit blocked over a measurement nobody made spends
#: the one loud failure this ratchet exists to keep meaningful.
HOOK_SOURCE = """#!/bin/sh
# PyFiji's repository-size ratchet — installed by
# `python tools/tracked_size.py --install-hook`, and argued for in that file.
# The check lives there; this shim only delegates, so editing the tool is enough.
# `git commit --no-verify` skips it.
root=$(git rev-parse --show-toplevel) || exit 0
# The report is prose and carries an em-dash; without this a Windows console writes `?`
# over it, and a ratchet whose failure message is unreadable is halfway back to a note.
PYTHONIOENCODING=utf-8
export PYTHONIOENCODING
python="$root/.venv/Scripts/python.exe"
[ -x "$python" ] || python="$root/.venv/bin/python"
[ -x "$python" ] || python=python
exec "$python" "$root/tools/tracked_size.py" --check
"""

#: One measurement, not two. A hook that re-derived the figure its own way could pass while
#: the suite failed, which is the disagreement #117 exists to end rather than relocate — and
#: `tracked_bytes`'s docstring is where the three rejected alternatives are recorded.
measure = ss.tracked_bytes


def over_tolerance(measured: int, recorded: int | None = None) -> bool:
    """Has the figure moved far enough that the arguments built on it stop holding?

    `recorded` is a parameter rather than always the constant so that the verdict and the
    sentence below stay pure functions of two numbers — the pane and the tests then ask the
    same question, and neither has to reach past the other to a module global.
    """
    recorded = ss.TRACKED_BYTES if recorded is None else recorded
    return abs(measured - recorded) / recorded > ss.TRACKED_TOLERANCE


def report(measured: int, recorded: int | None = None) -> str:
    """Both figures, the percentage, the band, and who owes what — in one shape.

    The same sentence above and below the tolerance, so the pane can be run *for the
    number* by a ticket that has just added an asset and wants to know what it cost. A
    report that says nothing until it fails can only ever be an accusation.

    The last paragraph is [#108](https://github.com/aseeber/PyFiji/issues/108)'s finding,
    and a hook makes it easier to misread than the suite did: firing at `git commit` looks
    even more like an accusation of *this* commit. The band is cumulative — #108 crossed it
    on 52 KB after five commits nobody could have reported — so what the crossing commit
    owes is a re-measurement and an attribution, not a defence.
    """
    recorded = ss.TRACKED_BYTES if recorded is None else recorded
    drift = abs(measured - recorded) / recorded
    verdict = ("OVER the" if drift > ss.TRACKED_TOLERANCE else "within the")
    return (
        f"the index is {measured:,} bytes ({measured / 1048576:.2f} MiB) against a recorded "
        f"{recorded:,} ({recorded / 1048576:.2f} MiB) — {drift:.1%} drift, {verdict} "
        f"{ss.TRACKED_TOLERANCE:.1%} tolerance.\n"
        f"Every 'X against the repository' argument in this repo divides by this figure. "
        f"Set samples_survey.TRACKED_BYTES to {measured}, stage it, and commit again; that "
        f"constant's docstring lists what quotes it.\n"
        f"This band is cumulative, so it fires on the commit that CROSSES it rather than "
        f"the one that caused the growth. What is owed is the re-measurement and an "
        f"attribution — which commits moved it, and by how much — not a justification of "
        f"this one.")


def findings(measured: int | None, recorded: int | None = None) -> list[str]:
    """What `--check` fails on, tagged so a test can say *which* clause fired (#214).

    `measured` and `recorded` are both arguments for `over_tolerance`'s own reason: the
    verdict stays a pure function of two numbers, so a test can plant a drift without
    writing to the index this tool measures. An unmeasurable tree is not an oversized one,
    so `None` is no complaint at all — that branch is `pane_check`'s, and it exits 0.
    """
    bad: list[str] = []
    if measured is None:
        return bad
    if over_tolerance(measured, recorded):
        bad.append(f"drift: {report(measured, recorded)}")
    return bad


def hooks_dir() -> pathlib.Path | None:
    """Git's own answer, not `.git/hooks` spelled out.

    A worktree's `.git` is a file, and its hooks live in the common directory shared with
    every other worktree — so `--git-path` is the only spelling that is right in both.
    """
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-path", "hooks"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return (ROOT / out.stdout.strip()).resolve()


def hook_path() -> pathlib.Path | None:
    directory = hooks_dir()
    return None if directory is None else directory / "pre-commit"


def pane_install() -> int:
    path = hook_path()
    if path is None:
        print("not a git checkout, so there is nowhere to install a hook")
        return 1
    if path.exists():
        # Refuse rather than clobber: a `pre-commit` this tool did not write belongs to
        # somebody else's check, and silently replacing it would be the same kind of quiet
        # substitution the ratchet exists to catch. An older shim of *ours* is overwritten,
        # which is how `--install-hook` doubles as the upgrade path.
        previous = path.read_text(encoding="utf-8", errors="replace")
        if "tools/tracked_size.py" not in previous:
            print(f"{path} already holds a hook this tool did not write. Move it aside, or "
                  f"add a line to it that runs `tools/tracked_size.py --check` and fails "
                  f"the commit on a non-zero exit.")
            return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(HOOK_SOURCE.encode("utf-8"))
    path.chmod(0o755)
    print(f"installed {path}")
    print("  every commit from now on re-measures the index against "
          "samples_survey.TRACKED_BYTES")
    return 0


def pane_check() -> int:
    """What a commit runs. Silent-ish and green, or loud and non-zero."""
    measured = measure()
    if measured is None:
        # Not a checkout, or a merge in progress with a conflicted index. `tracked_bytes`
        # refuses to guess there, and a hook must not turn that refusal into a blocked
        # commit — an unmeasurable tree is not an oversized one.
        print("tracked size: not measurable here, so not checked")
        return 0
    bad = findings(measured)
    if bad:
        for line in bad:
            print(f"TRACKED SIZE: {line.split(': ', 1)[1]}")
        print("  (`git commit --no-verify` skips this check.)")
        return 1
    print(f"tracked size: {report(measured).splitlines()[0]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="measure the index against the recorded figure")
    parser.add_argument("--install-hook", action="store_true",
                        help="install the pre-commit hook that runs --check")
    args = parser.parse_args(argv)
    if args.install_hook:
        return pane_install()
    if args.check:
        return pane_check()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
