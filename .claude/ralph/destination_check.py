"""The destination oracle: did this ticket's rows actually leave the backlog?

Four green ratchets prove the tree is *sound*. Over ninety-six unattended row tickets, the
failure that compounds silently is different: a ticket that lands green and answers nothing --
tests added, prose written, backlog unmoved. No ratchet asks about the backlog, because the
backlog is not a property of the tree's health; it is the project's distance from map #140's
Destination.

This asks exactly that, per ticket. `emit_tickets.py` writes the rows a ticket owns into its
body as a `pyfiji-ticket-paths` marker at emission time; this reads them back, re-derives the
backlog with the same `command_survey` functions the pane prints from, and exits nonzero
unless

  1. every owned path is **still shown** by PyFiji -- a row deleted from the menu is not a
     row answered, and the four ratchets would not necessarily notice a quiet removal;
  2. every owned path has **left the backlog** -- built, or refusing with a named ruling,
     which the Destination counts equally as *answered*;
  3. the ticket's computed name is gone from the derived queue;
  4. `command_survey.py --check` still exits 0, so the two asymmetric assertions hold on the
     branch about to merge.

A ticket with no marker is not a row ticket, and this exits 0 without deriving anything --
the gate calls it for every DONE, and the harness tickets must not pay the survey's price.

Run with the venv (`pyfiji_rows()` builds a real menu bar; bare Python has no PySide6):

    .venv/Scripts/python.exe .claude/ralph/destination_check.py <issue-number>
"""

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

MARK = "pyfiji-ticket"
REPO_SLUG = "aseeber/PyFiji"


def marker(body, name):
    """The value of `<!-- {name}: ... -->` in the body, or None."""
    opener = "<!-- " + name + ": "
    if opener not in body:
        return None
    return body.split(opener, 1)[1].split(" -->", 1)[0]


def main():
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
        done = subprocess.run(
            ["gh", "issue", "view", number, "--repo", REPO_SLUG, "--json", "body",
             "--jq", ".body"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode != 0:
            print("could not read issue #" + number + ": " + done.stderr.strip())
            return 2
        body = done.stdout
    else:
        print("usage: destination_check.py <issue-number> | --body-file <path>")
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
    shown = {r["path"] for r in ours}
    backlog = cs.backlog_rows(ours, commands)
    backlog_paths = {r["path"] for r in backlog}
    queue_names = {cs.ticket_name(k) for k in cs.tickets(backlog)}

    problems = []
    gone = [p for p in owned if p not in shown]
    if gone:
        problems.append(str(len(gone)) + " owned row(s) no longer shown by PyFiji -- "
                        "a removed row is not an answered row: "
                        + "; ".join(gone[:5]) + ("; ..." if len(gone) > 5 else ""))
    still = [p for p in owned if p in backlog_paths]
    if still:
        problems.append(str(len(still)) + " of " + str(len(owned)) + " owned row(s) "
                        "still in the backlog: "
                        + "; ".join(still[:5]) + ("; ..." if len(still) > 5 else ""))
    if name in queue_names:
        problems.append("the derived queue still lists '" + name + "'")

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

    print("destination check: all " + str(len(owned)) + " rows of '" + name + "' have "
          "left the backlog, every one is still shown, the queue no longer lists the "
          "ticket, and command_survey --check is green (backlog now "
          + str(len(backlog)) + " rows).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
