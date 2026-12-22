"""The destination oracle: did this ticket's rows actually get discharged?

Four green ratchets prove the tree is *sound*. Over ninety-six unattended row tickets, the
failure that compounds silently is different: a ticket that lands green and answers nothing --
tests added, prose written, backlog unmoved. No ratchet asks about the backlog, because the
backlog is not a property of the tree's health; it is the project's distance from map #140's
Destination.

This asks exactly that, per ticket. `emit_tickets.py` writes the rows a ticket owns into its
body as a `pyfiji-ticket-paths` marker at emission time; this reads them back, re-derives the
partition with the same `command_survey` functions the pane prints from, and exits nonzero
unless

  1. every owned path is **still shown** by PyFiji -- a row deleted from the menu is not a
     row answered, and the four ratchets would not necessarily notice a quiet removal;
  2. every owned path is **discharged**: it runs, it refuses with a ruling, or it refuses by a
     mechanism `command_survey --check` recognises. A row PyFiji has never read (`NotBuilt`),
     a row whose class is here with one branch missing (`an unbuilt arm`), or a row on a
     class that is not ij1's (`NotIj1`) is still this ticket's to answer;
  3. the ticket's computed name is gone from the derived queue **of undischarged rows**;
  4. `command_survey.py --check` still exits 0, so the two asymmetric assertions hold on the
     branch about to merge -- and, for this gate in particular, so that every
     `NeedsMechanism` refusal names a mechanism `MECHANISM_NAMES` declares
     (`report_mechanism_queue` goes red otherwise). That is what makes 2's exemption safe.

**Why a `NeedsMechanism` row is discharged while the backlog still counts it** (#300,
2026-09-05). The first version of this gate asked every owned row to *leave the backlog*,
and the emitter's criterion said the backlog *"falls by exactly N"*. `ij.plugin.GelAnalyzer`
then landed with three rows running and four refusing by name -- `plotLanes` is guarded on
state the reference never recorded -- and the gate went red on a ticket that had done its
whole job. That is the shape [#147](https://github.com/aseeber/PyFiji/issues/147) landed
`SimpleCommands` in, 20 of 24 refusing, and it is the honest outcome of transcribing a class
whose arms reach a mechanism PyFiji lacks. A refusal that names its mechanism is not work
left undone: the row stays in `BACKLOG` because it is *buildable* -- that is the mechanism
queue's number, and it turns green the day the mechanism lands -- but it is not the row
ticket's to build. `an unbuilt arm` is the opposite case and stays undischarged on purpose:
by `command_survey`'s own definition it is *one more branch of a class already here*, which
is exactly the ticket's own work.

A ticket with no marker is not a row ticket, and this exits 0 without deriving anything --
the gate calls it for every DONE, and the harness tickets must not pay the survey's price.

Run with the venv (`pyfiji_rows()` builds a real menu bar; bare Python has no PySide6):

    .venv/Scripts/python.exe scripts/harness/destination_check.py <issue-number>
    .venv/Scripts/python.exe scripts/harness/destination_check.py --body-file <path>
    .venv/Scripts/python.exe scripts/harness/destination_check.py --undischarged
"""

import pathlib
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

MARK = "pyfiji-ticket"
REPO_SLUG = "aseeber/PyFiji"

#: The backlog buckets a row ticket may honestly leave a row in. One entry, and it is the only
#: one that can be: `NeedsMechanism` is the bucket whose refusal sentence
#: `command_survey --check` grades against `MECHANISM_NAMES`, so a row here has been read,
#: transcribed, and told the truth about. Nothing else in `BACKLOG` has that property.
#: `tests/test_destination_check.py` asserts this stays a subset of `BACKLOG`, so retiring the
#: bucket there retires the exemption here rather than leaving it as dead vocabulary.
DISCHARGED_IN_PLACE = ("NeedsMechanism",)


def undischarged_buckets(cs):
    """`BACKLOG` minus the buckets a ticket may leave a row in -- derived, never typed."""
    return tuple(b for b in cs.BACKLOG if b not in DISCHARGED_IN_PLACE)


def undischarged_rows(cs, ours, commands):
    """The backlog rows still somebody's to build: what the queue and the stall detector count."""
    undis = set(undischarged_buckets(cs))
    return [r for r in cs.backlog_rows(ours, commands) if r["bucket"] in undis]


def undischarged_count():
    """One number for `campaign.ps1`: how many rows are still somebody's to build.

    The stall detector used to read `len(backlog_rows())`, which a wave of honest
    transcriptions leaving `NeedsMechanism` refusals could not move -- the same defect as the
    per-ticket criterion, one level up. One definition of *discharged*, read from here.
    """
    import command_survey as cs
    ours, commands = cs.pyfiji_rows()
    return len(undischarged_rows(cs, ours, commands))


def marker(body, name):
    """The value of `<!-- {name}: ... -->` in the body, or None."""
    opener = "<!-- " + name + ": "
    if opener not in body:
        return None
    return body.split(opener, 1)[1].split(" -->", 1)[0]


def grade(name, owned, ours, commands, cs):
    """The verdict on one ticket: `(problems, reading)`, `problems` empty when it passes.

    Pure over the derived tree, so a test can hand it a body's paths without `gh` or a
    subprocess; `main` runs the survey on top. `reading` carries the split the success line
    prints -- how many rows run or were ruled, how many refuse by a named mechanism -- because
    a ticket that discharged seven rows as seven refusals and one that built seven are both
    green here, and the difference belongs in the log rather than nowhere.
    """
    shown = {r["path"] for r in ours}
    backlog = cs.backlog_rows(ours, commands)
    undis = set(undischarged_buckets(cs))
    bucket_at = {r["path"]: r["bucket"] for r in backlog}
    left = [r for r in backlog if r["bucket"] in undis]
    queue_names = {cs.ticket_name(k) for k in cs.tickets(left)} if left else set()

    problems = []
    gone = [p for p in owned if p not in shown]
    if gone:
        problems.append(str(len(gone)) + " owned row(s) no longer shown by PyFiji -- "
                        "a removed row is not an answered row: "
                        + "; ".join(gone[:5]) + ("; ..." if len(gone) > 5 else ""))
    still = [p for p in owned if bucket_at.get(p) in undis]
    if still:
        kinds = ", ".join(sorted({bucket_at[p] for p in still}))
        problems.append(str(len(still)) + " of " + str(len(owned)) + " owned row(s) not "
                        "discharged, still " + kinds + ": "
                        + "; ".join(still[:5]) + ("; ..." if len(still) > 5 else ""))
    if name in queue_names:
        problems.append("the derived queue of undischarged rows still lists '" + name + "'")

    in_place = [p for p in owned if bucket_at.get(p) in DISCHARGED_IN_PLACE]
    reading = {"owned": len(owned), "in_place": len(in_place),
               "out": len(owned) - len(in_place) - len(still) - len(gone),
               "backlog": len(backlog), "undischarged": len(left)}
    return problems, reading


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--undischarged":
        print(undischarged_count())
        return 0
    # `--body-file` is the planted-fault seam: the check's verdict logic against a body
    # written by a test, with no issue created and no tracker noise. The gate always calls
    # with a number.
    if len(sys.argv) == 3 and sys.argv[1] == "--body-file":
        number = "(body-file)"
        body = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
    elif len(sys.argv) == 2 and sys.argv[1].isdigit():
        number = sys.argv[1]
        # stderr folded into the reading rather than emitted: the caller runs under
        # $ErrorActionPreference = 'Stop', where a native command's stderr is terminating.
        # One read, and GitHub drops it now and then ("unexpected EOF" on the GraphQL post,
        # 2026-09-08, which refused #358's landing with its four ratchets green). A read can be
        # retried without consequence, so it gets four attempts with backoff, as the emitter's
        # issue list does (#350); a failure after that is reported as before.
        for attempt in range(4):
            done = subprocess.run(
                ["gh", "issue", "view", number, "--repo", REPO_SLUG, "--json", "body",
                 "--jq", ".body"],
                capture_output=True, text=True, encoding="utf-8", errors="replace")
            if done.returncode == 0:
                break
            if attempt < 3:
                last = (done.stderr.strip().splitlines() or ["(no output)"])[-1][:100]
                print("  issue read failed (attempt " + str(attempt + 1) + " of 4), retrying: " + last,
                      file=sys.stderr)
                time.sleep(5 * 2 ** attempt)
        if done.returncode != 0:
            print("could not read issue #" + number + " after 4 attempts: " + done.stderr.strip())
            return 2
        body = done.stdout
    else:
        print("usage: destination_check.py <issue-number> | --body-file <path> | --undischarged")
        return 2

    name = marker(body, MARK)
    paths_raw = marker(body, MARK + "-paths")
    if name is None or paths_raw is None:
        print("#" + number + " carries no " + MARK + " marker -- not a generated row "
              "ticket, nothing for this gate to check.")
        return 0
    owned = [p for p in paths_raw.split("|") if p]
    declared = marker(body, MARK + "-rows")
    if declared is not None and declared.isdigit() and int(declared) != len(owned):
        print("the body's own markers disagree: " + declared + " rows declared, "
              + str(len(owned)) + " paths listed. The body was edited or the emitter "
              "is wrong; refusing to grade against it.")
        return 1

    import command_survey as cs
    ours, commands = cs.pyfiji_rows()
    problems, reading = grade(name, owned, ours, commands, cs)

    survey = subprocess.run(
        [sys.executable, str(REPO / "tools" / "command_survey.py"), "--check"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(REPO))
    if survey.returncode != 0:
        tail = (survey.stdout + survey.stderr).strip().splitlines()[-6:]
        problems.append("command_survey --check exited " + str(survey.returncode) + ":\n"
                        + "\n".join("      " + line for line in tail))

    if problems:
        print("DESTINATION CHECK FAILED for #" + number + " ('" + name + "'):")
        for p in problems:
            print("  - " + p)
        print("The ratchets can be green while this fails: they grade the tree, this "
              "grades the distance to #140's Destination. The rows above were this "
              "ticket's to answer.")
        return 1

    print("destination check: all " + str(reading["owned"]) + " rows of '" + name + "' are "
          "discharged -- " + str(reading["out"]) + " run or ruled, " + str(reading["in_place"])
          + " refuse by a mechanism the survey recognises -- every one is still shown, the "
          "queue of undischarged rows no longer lists the ticket, and command_survey --check "
          "is green (backlog " + str(reading["backlog"]) + " rows, "
          + str(reading["undischarged"]) + " still somebody's to build).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
