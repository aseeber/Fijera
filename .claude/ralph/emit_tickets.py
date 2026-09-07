"""Turn `command_survey.py --pane tickets` into GitHub issues, a wave at a time.

The project's backlog is **computed**, not written down: 343 rows in 95 tickets under #142's
unit, re-derived on every run by `tools/command_survey.py`. (351 in 96 when this was written;
#295 took the first ticket off the queue and the sentence is a running total, so **read it off
the pane** rather than off this line.) Ralph's task source is GitHub
issues. Nothing joined the two, so the loop kept running out of work while the actual project
sat at 16% with its whole queue inside a tool.

This is that join and nothing more. It invents no work, ranks nothing the survey does not
rank, and every figure in a body it writes is read off the same functions `--pane tickets`
prints from -- so a body that disagrees with the pane is a bug here rather than a second
opinion about the backlog.

**It lives in `.claude/ralph/` and not in `tools/` on purpose.** A new `tools/*.py` containing
the literal "--check" joins `check_sweep`'s population and owes CLAUDE.md's running total a
correction in the same commit. This is loop infrastructure, like `frontier.ps1`: it grades
nothing and measures nothing.

Run it with the venv -- `pyfiji_rows()` builds a real menu bar, and bare Python here has no
PySide6:

    .venv/Scripts/python.exe .claude/ralph/emit_tickets.py             # dry run, the default
    .venv/Scripts/python.exe .claude/ralph/emit_tickets.py --limit 8 --apply

**Waves, not the whole queue.** A 96-ticket frontier makes the prompt's priority ordering
meaningless -- every choice looks alike -- and it fixes today's queue in amber while the
queue's whole virtue is that it re-derives as rows land. Emit a handful, let them land,
re-derive, emit the next.
"""

import argparse
import pathlib
import subprocess
import sys
import time
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import command_survey as cs  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from destination_check import DISCHARGED_IN_PLACE, undischarged_rows  # noqa: E402

#: The marker that makes this idempotent. Titles in this repo are prose sentences and get
#: rewritten; a ticket's computed name is the only stable identity it has, so the key goes in
#: the body where a title edit cannot destroy it.
MARK = "pyfiji-ticket"

#: `wayfinder:task` so it reads as ordinary map work, `ready-for-agent` so the frontier can
#: see it, and `wayfinder:row` so these stay separable from the hand-written tickets forever
#: -- which matters the first time somebody asks whether a finding came out of a generated
#: body or a considered one.
LABELS = ("ready-for-agent", "wayfinder:task", "wayfinder:row")

REPO_SLUG = "aseeber/PyFiji"


def gh(*args, body_file=None):
    """`gh` with the repo fixed and stderr kept. Bodies go through a file, never `--body`."""
    cmd = ["gh", *args, "--repo", REPO_SLUG]
    if body_file is not None:
        cmd += ["--body-file", str(body_file)]
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def already_emitted():
    """Every ticket name this repo has already raised, open or closed.

    Read off issue *bodies* rather than titles: a title is prose somebody may rewrite, and
    re-emitting a ticket that is already closed would put resolved rows back on the frontier
    for an iteration to rediscover and a merge gate to wave through.
    """
    # One request, about 1.5 MB and a minute long, and GitHub resets it roughly one time in
    # three -- "wsarecv: An existing connection was forcibly closed by the remote host" and
    # "stream ID 1; CANCEL; received from peer", measured 2026-09-07 as two failures in four
    # hand runs, after two campaigns in a row died here before their first iteration. A read
    # can be retried without consequence. The issue *writes* below are never retried: a
    # second attempt after an ambiguous failure is a duplicate ticket.
    for attempt in range(4):
        ok, out = gh("issue", "list", "--state", "all", "--limit", "800",
                     "--json", "number,body")
        if ok:
            break
        if attempt < 3:
            last = (out.strip().splitlines() or ["(no output)"])[-1][:100]
            print(f"  issue list failed (attempt {attempt + 1} of 4), retrying: {last}",
                  file=sys.stderr)
            time.sleep(5 * 2 ** attempt)
    if not ok:
        raise SystemExit("could not read existing issues after 4 attempts:\n" + out)
    import json
    seen = {}
    for issue in json.loads(out):
        body = issue.get("body") or ""
        opener = "<!-- " + MARK + ": "
        if opener not in body:
            continue
        name = body.split(opener, 1)[1].split(" -->", 1)[0]
        seen[name] = issue["number"]
    return seen


def source_path(klass):
    """`ij.plugin.Selection` -> `ij/plugin/Selection.java`, the path in the pinned 1.54p tree."""
    if not klass or klass == cs.NO_INVENTORY:
        return None
    return klass.replace(".", "/") + ".java"


def title_for(key, ticket):
    """A sentence, because every title in this tracker is one.

    It states the size and the unit and stops. It deliberately does **not** state a finding:
    this body is generated and has measured nothing, and a generated title that reads like a
    measured one is the false green this repo's whole method exists against.
    """
    rows = len(ticket["rows"])
    plural = "row" if rows == 1 else "rows"
    if key[0] == cs.TICKET_CLASS:
        klass = key[1]
        where = ("across " + str(len(ticket["submenus"])) + " submenus"
                 if len(ticket["submenus"]) > 1 else "in " + sorted(ticket["submenus"])[0])
        return f"{rows} unbuilt {plural} backed by {klass}, {where}"
    return f"{rows} unbuilt {plural} in {key[1]}, all at the {key[2]} tier"


def body_for(key, ticket, backlog_total):
    """Every figure here is read off the queue this run derived. None of it is authored."""
    rows = sorted(ticket["rows"], key=lambda r: r["path"])
    n = len(rows)
    refs = ticket["references"]
    silent = sum(1 for r in rows if r["moved_nothing"] is True)
    unmeasured = sum(1 for r in rows if r["moved_nothing"] is None)

    # Three machine-readable markers, and the third is the destination oracle's whole
    # input: the gate (`destination_check.py`) re-derives the partition after the ratchets
    # and refuses the merge unless every one of these paths is discharged. The paths are
    # written down at emission time because the queue re-keys as rows land -- a class
    # stops `spanning` when its other submenu empties -- so "the ticket is gone from the
    # pane" is not by itself proof that *these rows* were the ones answered.
    joined = "|".join(r["path"] for r in rows)
    for path in (r["path"] for r in rows):
        if "--" in path or "|" in path:
            raise SystemExit("path unsafe for an HTML-comment marker: " + path)
    out = ["<!-- " + MARK + ": " + cs.ticket_name(key) + " -->",
           "<!-- " + MARK + "-rows: " + str(n) + " -->",
           "<!-- " + MARK + "-paths: " + joined + " -->", ""]
    out += [
        "Part of #140. **Generated** by `.claude/ralph/emit_tickets.py` from "
        "`tools/command_survey.py --pane tickets`, which owns this queue and its unit "
        "([#142](https://github.com/aseeber/PyFiji/issues/142)).",
        "",
        "Every figure below was read off that derivation at emission time and **none of it "
        "was measured by a human**. The queue re-derives on every run, so where this body "
        "and the pane disagree, the pane is right and this body is stale. Re-derive before "
        "you build on any number here.",
        "",
        "## The rows",
        "",
    ]

    if key[0] == cs.TICKET_CLASS:
        klass = sorted(ticket["klasses"])[0]
        src = source_path(klass)
        out += [str(n) + " backlog rows, all backed by `" + klass + "`"
                + (" (`" + src + "` in the pinned 1.54p tree)." if src else "."),
                "",
                "This class earned a ticket of its own because it **" + ticket["why"]
                + "** -- "
                + ("its rows span more than one backlog group, so a per-submenu ticket "
                   "would have put two tickets in one module."
                   if ticket["why"] == "spans" else
                   "it holds a specimen-dependent row, which owes a purpose-built "
                   "reference, and ADR 0014:141 makes that reference per class."),
                ""]
    else:
        out += [str(n) + " backlog rows in `" + key[1] + "`, all at the **" + key[2]
                + "** tier. One submenu at one tier is ADR 0014's ticket unit.", ""]

    out += ["| label | submenu | tier | arg | bucket | the reference saw |",
            "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        saw = ("moved nothing on either specimen" if r["moved_nothing"] is True
               else "no reference row" if r["moved_nothing"] is None else "moved something")
        out.append("| `" + r["label"] + "` | " + r["submenu"] + " | " + r["tier"] + " | `"
                   + (r["arg"] or "(none)") + "` | " + r["bucket"] + " | " + saw + " |")
    out.append("")

    if silent:
        out += [f"**{silent} of the {n} moved nothing on either specimen.** That is "
                "`--pane tier`'s `silent` predicate, and it is the one column saying this "
                "ticket may be cheaper than its row count suggests -- but it is a reading "
                "of the harness's arm, not a proof the row does nothing. Read the cell.", ""]
    if unmeasured:
        out += [f"**{unmeasured} of the {n} have no reference row at all**, so their "
                "evidence is not committed and cannot be quoted. That is a gap to state in "
                "the resolution, not one to fill by assertion.", ""]

    out += ["## Why it is wanted",
            "",
            "Map #140's Destination: every one of the rows ij1's own classes back either "
            "**works**, or **refuses with a named, cited ruling** saying why no faithful "
            "form exists. These are rows PyFiji puts on screen and does not answer.",
            "",
            "That is the whole reason, and it is stated plainly rather than dressed up. "
            "This is a surface-completion project -- there is no workflow behind these rows "
            "and no call site to cite. A generated body that invented a motivation would be "
            "claiming a reading nobody took.",
            "",
            "## What it owes",
            ""]

    if refs:
        out += [f"- **{refs} purpose-built reference.** At the specimen-dependent tier a "
                "row's evidence is a measurement, and ADR 0014:141 makes that reference per "
                "class.",
                "- **It does not need a Fiji launch.** All ten row-building tickets "
                "[#86](https://github.com/aseeber/PyFiji/issues/86)-"
                "[#95](https://github.com/aseeber/PyFiji/issues/95) built their references "
                "under `jjs -cp ij-1.54p.jar` -- roughly 5,600 committed reference rows, "
                "zero launches, zero humans. Map #140: *neither lock is on the critical "
                "path for the backlog.* If you find yourself reaching for a launch, say why "
                "in the resolution before you take one."]
    else:
        out += ["- **No purpose-built reference.** Every row here is invariant or "
                "unmeasured; an invariant row's evidence is already committed in "
                "`docs/wayfinder/command-effects.tsv`.",
                "- **Read what an invariant cell covers before quoting it as a whole bar.** "
                "It is *one arm of two* -- a click that accepts every dialog default, "
                "leaves every checkbox unticked, and answers No to *Process Stack?*. "
                "`docs/wayfinder/the-macro-fork.md`."]

    out += ["- **A refusal is an answer.** A row with no faithful form is resolved by an "
            "ADR 0018 refusal class with its citation, not left unbuilt. The Destination "
            "asks for *answered*, not *built*.",
            "",
            "## Acceptance criteria",
            "",
            f"- [ ] **Each of the {n} rows is discharged: it does its work, refuses with a "
            "cited ADR 0018 ruling, or refuses by a mechanism `command_survey --check` "
            "recognises (`NeedsMechanism`).** A row that names its mechanism stays in the backlog -- that is the "
            "mechanism queue's number and it turns green the day the mechanism lands -- but it "
            "is not this ticket's to build. `NotBuilt` and `an unbuilt arm` are.",
            "- [ ] **`destination_check.py` exits 0 for this issue**, so none of the rows above "
            f"is still `NotBuilt` or `an unbuilt arm` and the queue of undischarged rows "
            f"(currently {backlog_total}) no longer lists this ticket. This is the destination "
            "oracle, and it is the one criterion a green ratchet cannot fake: four green "
            "ratchets over rows that did not move means nothing landed. Do not read the "
            "backlog count as the oracle -- an honest transcription can leave it unmoved.",
            "- [ ] `python tools/command_survey.py --check` exits 0, and its two asymmetric "
            "assertions still hold: PyFiji invents no label Fiji lacks, and puts no row "
            "where Fiji does not.",
            "- [ ] The four loop ratchets green: `pytest`, `check_sweep --check`, "
            "`check_clauses --check`, `redaction_sweep --check`.",
            "- [ ] Any figure this body states, re-derived rather than copied -- it was "
            "generated, and a generated number is exactly the kind this repo does not "
            "trust.",
            ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Raise the computed backlog as GitHub issues.")
    ap.add_argument("--limit", type=int, default=8,
                    help="how many tickets to emit this wave (default 8)")
    ap.add_argument("--apply", action="store_true",
                    help="actually create the issues; without it this is a dry run")
    ap.add_argument("--order", choices=("rows", "small", "silent"), default="rows",
                    help="rows: biggest first, most surface per iteration (default). "
                         "small: fewest rows first. silent: most rows the reference saw "
                         "move nothing, which is the cheapest evidence to discharge.")
    ap.add_argument("--show", metavar="NAME",
                    help="print one ticket's title and body and exit, for reading a wave "
                         "before raising it")
    args = ap.parse_args()

    ours, commands = cs.pyfiji_rows()
    # The queue is computed over the rows a ticket can still be asked to answer, not over the
    # whole backlog. `--pane tickets` groups every backlog row, `NeedsMechanism` included; a
    # ticket whose rows are all already refusing by a recognised mechanism would pass the
    # destination oracle on arrival, so it is never raised. That is a deliberate divergence
    # from the pane and it is printed below rather than left to be noticed (#300). The pane's
    # own column for it is [#291](https://github.com/aseeber/PyFiji/issues/291)'s ask.
    backlog = cs.backlog_rows(ours, commands)
    rows = undischarged_rows(cs, ours, commands)
    in_place = len(backlog) - len(rows)
    queue = cs.tickets(rows) if rows else {}
    backlog_total = len(rows)

    if args.order == "rows":
        def rank(kv):
            return (-len(kv[1]["rows"]), cs.ticket_name(kv[0]))
    elif args.order == "small":
        def rank(kv):
            return (len(kv[1]["rows"]), cs.ticket_name(kv[0]))
    else:
        def rank(kv):
            return (-sum(1 for r in kv[1]["rows"] if r["moved_nothing"] is True),
                    cs.ticket_name(kv[0]))
    ordered = sorted(queue.items(), key=rank)

    if args.show:
        for key, ticket in ordered:
            if args.show in cs.ticket_name(key):
                print(title_for(key, ticket))
                print()
                print(body_for(key, ticket, backlog_total))
                return 0
        print("no ticket matching " + repr(args.show))
        return 1

    seen = already_emitted()
    todo = [(k, t) for k, t in ordered if cs.ticket_name(k) not in seen]

    print(f"queue: {backlog_total} undischarged rows in {len(queue)} tickets"
          f"   (the pane's backlog is {len(backlog)}: {in_place} more refuse by a mechanism "
          f"the survey recognises and belong to the mechanism queue, not to a row ticket)")
    print(f"already raised: {len(seen)}   still to raise: {len(todo)}")
    print(f"order: {args.order}   wave: {min(args.limit, len(todo))}"
          f"   mode: {'APPLY' if args.apply else 'dry run'}")
    print()

    for key, ticket in todo[:args.limit]:
        name = cs.ticket_name(key)
        print(f"  {len(ticket['rows']):>3} rows  ref={ticket['references']}  {name}")
        print("           " + title_for(key, ticket))
        if not args.apply:
            continue
        # A UTF-8 file, never an inline `--body`: this box's default encoding is cp1252 and
        # an inline body double-encodes every dash and quote. `docs/agents/issue-tracker.md`
        # has the whole account of how that corrupted the map body.
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8",
                                         delete=False, newline="\n") as fh:
            fh.write(body_for(key, ticket, backlog_total))
            path = fh.name
        flags = [a for lab in LABELS for a in ("--label", lab)]
        ok, out = gh("issue", "create", "--title", title_for(key, ticket), *flags,
                     body_file=path)
        pathlib.Path(path).unlink(missing_ok=True)
        print("           " + ("->  " + out if ok else "FAILED: " + out))

    if not args.apply and todo:
        print()
        print("dry run -- nothing was created. Re-run with --apply to raise this wave.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
