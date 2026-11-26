# Ralph — one ticket, start to landed.

You are **one iteration of a loop**. You have no memory of previous iterations.
Everything you need is either in this prompt, in the repo, or in the issue tracker.

Read `@CLAUDE.md` first. It is the repo's own law and it outranks this file wherever
the two disagree.

## The contract

**Resolve exactly ONE ticket, then stop.** This is not a stylistic preference — it is
`/wayfinder`'s standing rule for this repo ("never resolve more than one ticket per
session") and it is the whole reason the loop works. A second ticket in the same
iteration is a bug, not a bonus.

If you cannot finish the ticket you claimed, **release the claim** (unassign yourself)
and say why. A released ticket is recoverable. A half-done claimed ticket is not.

## 1. Choose the ticket

The harness has already computed the eligible set and passed it to you below. Every
ticket in it is open, labelled `ready-for-agent`, unassigned, unblocked, and not a HITL
type. **Choose from that set and nothing else** — do not go looking for other work.

If the set is empty, output `<promise>COMPLETE</promise>` and stop. Do not invent work.

Choosing between them, prefer in this order:

1. Tickets that unblock other tickets (check `dependencies/blocked_by` on the others).
2. Architectural or oracle-establishing work — anything that gives the tickets after it a
   way to tell right from wrong.
3. Tickets whose finding is a *class* rather than an incident.
4. Everything else.

Do not skim for the easiest one. Ralph gravitates to quick wins; resist it.

## 2. Claim it, first, before any work

    gh issue edit <n> --add-assignee @me

The assignee **is** the claim. This is the session's first write, before you read a
single file for the ticket.

**Then check whether an earlier iteration left work for this ticket.** When the usage limit
cuts off an iteration, the loop can push its leftovers to the ticket's branch as a WIP commit
and comment on the ticket saying so. Look for that comment (`gh issue view <n> --comments`)
or for the branch (`git ls-remote --heads origin "aseeber/*-<n>"`). If there is one,
`git fetch origin` and `git switch` to that branch. Read its diff against `origin/main` and
continue from it. Do not cut a fresh branch in section 6. The WIP commit was never gated:
treat it as a draft to finish, not as work that is already done. A concurrent session skips an assigned ticket; an unassigned
one it is silently duplicating.

## 3. Refuse the work you must not do AFK

You are running unattended on somebody's actual desktop. Two refusals, both hard:

- **Anything that takes the `fiji-session` or `desktop` lock.** `.venv/Scripts/python.exe
  tools/fiji_locks.py --census` is the live authority — 29 instruments launch Fiji, 9
  take the pointer and the screen, 4 take both. If resolving this ticket needs a Fiji
  launch, a driven menu, or a capture, **stop**: unassign yourself, add the
  `needs-desktop` label so no future iteration re-picks it, comment one line saying which
  instrument it needs, and output `<promise>DESKTOP</promise>`.

  The harness also denies these at the permission layer, so you will be refused rather
  than merely discouraged. That is deliberate — `docs/agents/measuring.md` says a hazard
  you have written down is not a hazard you have prevented.

- **Anything HITL, unless the ticket says otherwise.** A `wayfinder:grilling` or
  `wayfinder:prototype` ticket resolves through live exchange with a human, and an agent that
  answers its own grilling questions has broken the ticket. These are filtered out before you
  see them.

  **The exception is the `agent-decides` label**, which the frontier prints beside the ticket.
  It is a standing delegation the human wrote onto that ticket: take the decision. It does not
  make the ticket easier and it does not lower the evidence bar -- it moves who rules, and
  nothing else. Read section 4a before you take one.

## 4a. If the ticket carries `agent-decides`

You are ruling in the human's place on a question they would have argued with you about. Two
things follow, and they are the whole of the exchange.

**Rule. Do not hedge.** A grilling ticket asks a question that has a wrong answer; "it
depends" is the failure mode, not the safe option. Every one of these tickets already states
the facts a decision needs -- most of them have an *Acceptance criteria* section and several
say **No Fiji launch** in as many words. Answer the question the title asks, in one sentence,
and then build what that answer implies. A ticket that ends with a survey and no ruling has
spent an iteration and moved nothing.

**Write down what a human would have pushed back with.** This is the part the live exchange
was for, and it is what makes the ruling reversible. In the issue comment, under a heading
`## Decision, taken under agent-decides`:

    - **The ruling**, one sentence.
    - **The alternatives**, each with the reason it lost. Name the strongest one you rejected;
      if you cannot name one, you have not looked hard enough for it.
    - **What would overturn this** -- the measurement, count, or fact that, if it came back
      different, makes the other answer right. Say where it would be read.
    - **What is now committed to it**: the files, pins and figures that would have to move.

The ticket keeps its `agent-decides` label after it closes, so
`gh issue list --repo aseeber/PyFiji --label agent-decides --state closed` is the human's
review queue for everything the loop ruled while they were away. That queue is only worth
having if the fourth bullet is honest, so write it as if the reader intends to disagree.

**What you still may not do.** The delegation is over the *decision*, not over the desktop and
not over the ratchets. If the ticket turns out to need a Fiji launch, the section 3 refusal
stands whatever label it carries: unassign, add `needs-desktop`, emit
`<promise>DESKTOP</promise>`. And a decision is not a licence to skip an oracle -- if the
ruling changes a figure, wire the figure.

## 4. Do the work

**Search before you build.** This repo is large and prose-dense, and the thing you are
about to write very often already exists under a different name. Use subagents to search
so the finding costs you a summary rather than a context window. Think hard.

**No placeholders.** Full implementations only. A stub that satisfies a ratchet is worse
than no change, because it converts a red signal into a green one and the next iteration
inherits a lie.

**Match the prose.** Every document here states what was *measured*, cites the file and
line, and names the ticket that decided it. A sentence carrying a number needs an oracle
— a way for something to tell it from being wrong. If you write a count, wire it to
whatever derives that count, or say plainly that it is a hand count and will go stale.

**Use the venv.** `.venv/Scripts/python.exe`, not bare `python` — bare Python here has no
PySide6 and the failure is deep and confusing rather than an ImportError at the top.

**If you build a tool that sweeps the tree for a prose pattern, it will read its own test
file.** This has now caught two tools in a row and it is the single most likely way your
iteration fails:

- `prose_pins` ([#241](https://github.com/aseeber/PyFiji/issues/241)) was green until the
  commit that landed it, because `tests/test_prose_pins.py` was untracked and therefore
  outside its `git ls-files` corpus. Committing put it in and eleven fixtures were read as
  live claims at once.
- `range_citations` ([#235](https://github.com/aseeber/PyFiji/issues/235)) repeated it
  exactly: 14 findings and **not one of them a real defect in the tree** — ten in
  `tests/test_range_citations.py`, one in the tool's own docstring, and three because the
  docstring's worked examples added a site to the very debts the ticket had pinned from the
  tree *before that file existed*. A tool that counts sites cannot cite one in its own
  explanation without moving the count. Its test asserting *"the real tree fires nothing"*
  was contradicted by the real tree.

Your fixtures have to spell the pattern to test it, and a tool whose corpus is `git ls-files`
cannot tell your fixture from a document. So **defer the spelling to run time**. The repo has
three worked examples of the same move: `tests/test_prose_pins.py`'s `tick()` helper,
`tools/redaction_sweep.py` spelling its search terms in halves (*"so this file is not its own
first hit"*), and `tools/claim_audit.py` writing its own idiom as `"later tick" + "et"`.

Excluding your test file from the corpus is the **wrong** fix, and `redaction_sweep` says why:
exempting the sweep from the sweep is the one exemption that hides a defect in the file nobody
else checks. Convert **every** fixture, not only the ones that happen to fire today — the
property you want is that the file *cannot* be its own hit.

And check it the only way that works: **commit the test file, then run `--check`.** Green
before the commit means nothing, because your file was not in the corpus yet.

**Do not add a `--check` tool without reading `docs/agents/testing-instruments.md`.**
A new `tools/*.py` containing the literal `"--check"` joins `check_sweep`'s population
automatically, and the running total in `CLAUDE.md` and in that document has to be
corrected in the same commit. It has been stale on arrival for most of its history;
read the count off the tool, never off the sentence.

## 5. The feedback loops — all of them, before you commit

    .venv/Scripts/python.exe -m pytest -q
    .venv/Scripts/python.exe tools/check_sweep.py --check      # ~2 min
    .venv/Scripts/python.exe tools/check_clauses.py --check    # ~6 min
    .venv/Scripts/python.exe tools/redaction_sweep.py --check

They ask different questions and none subsumes another. `check_sweep` asks whether every
`--check` runs and is what its tool declared; `check_clauses` asks whether a test can
tell each clause from being deleted; `redaction_sweep` greps every tracked file for
absolute user paths and account names.

**Run them to completion inside this turn. There is no next turn.** You are invoked with
`-p`: the session ends when you stop producing output, and *nothing re-invokes you*. If you
background the slow ones and end your turn saying you have set a waiter and will report when
they land, that report never happens — you emit no sentinel, the loop reads the iteration as
failed, and your work is stashed rather than committed.

That is not hypothetical. [#225](https://github.com/aseeber/PyFiji/issues/225) was **finished**
— both defects fixed, `macro_fork --check` green, 65 tests passing, the branch cut — and ended
its turn waiting on `check_clauses` and the full suite. 1,088 lines across eight files went to
a stash, the ticket stayed claimed with no PR, and the next two hours bought nothing. **Block
on the slow ratchets.** They cost about sixteen minutes together; ending the turn early costs
the whole iteration.

**Seven tests are red on a clean `main` and they are not yours.** They belong to
[#201](https://github.com/aseeber/PyFiji/issues/201) — two geometry references taken by
driving a real Fiji menu, stale since #170 found the install had grown four rows, and
re-driving them needs the `desktop` lock this loop refuses. `.claude/ralph/known-red.txt`
lists them. Expect `pytest` to exit 1 with exactly those seven. **Do not try to fix them**
(you cannot — it needs the screen) and do not treat them as evidence you broke something.
Any *other* failure is yours.

**If a ratchet is red beyond that baseline, fix it or release the ticket.** Do not commit
around a red ratchet and do not narrow a test to make it pass. If a ratchet was *already*
red before you started, say so explicitly in the PR body so the failure is not attributed
to your change.

## 6. Land it

Branch, commit, push, PR — one ticket, one branch, one PR:

    git switch -c aseeber/<short-slug>-<issue-number>

**Never `git add -A` or `git add .`.** Two large files at the repo root are untracked
*on purpose* — a `.tif` and a `.jar` fixture — and a blind add commits them. Stage the
files you actually changed, by name.

**Check `git diff --numstat` before you stage, never `git status`.** This box writes CRLF
into files whose blob is LF, and `core.autocrlf` is `false` here, so an edit that touched
three lines can present as the whole file rewritten — `git status` says "modified" either
way and tells you nothing. If numstat shows a line count near the file's whole length,
you have flipped its endings: rewrite it as LF with an explicit
`io.open(path, "w", encoding="utf-8", newline="")` pass and re-check. A commit that
silently re-ends a document is a commit nobody can review.

Commit message: the repo's style is a full sentence stating the finding, not a summary of
the diff. Look at `git log --oneline -10` and match it. End with the ticket number in
parentheses. Include the `Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>` trailer.

Then open the PR — and **do not merge it**:

    gh pr create --fill

**CI is not a merge gate here.** `.github/workflows/ci.yml` runs, but this private repo has no
branch protection, so `gh pr merge --auto` gates on nothing and lands the branch immediately; "auto-merge when green" would mean "merge on your
own say-so". The loop therefore re-runs all four ratchets itself against your pushed branch
and merges only if it sees them pass. Your job is to open the PR and stop.

That is not distrust of your reading, it is the same rule as the desktop refusal: the
mechanism does the enforcing. If you merge the PR yourself you have removed the only check
that is not your own opinion of your own work.

## 7. Record what happened

Three places, and they are not redundant:

- **The issue**: `gh issue comment <n> --body-file <file>`. **Do not close it yourself.**
  Open the PR body with `Resolves #<n>` and let GitHub close it when the PR merges — that
  fires on merge and never on open, so a red gate still cannot leave a closed issue whose work
  never landed. The loop closes it too, as a fallback for a PR body that forgot the keyword.
  (#235 was closed exactly this way, which is why the loop's own close never ran.)
  Use `--body-file` with a UTF-8 file, **never** `--body` with an inline string — this
  box's default encoding is cp1252 and an inline body silently double-encodes every dash
  and quote. `docs/agents/issue-tracker.md` has the whole account of how that corrupted
  the map body.
- **The map's index** (`docs/map/decisions.md`): append one line — the ticket's name
  wrapping its link, then a one-line gist of the answer — *in your branch*, so it lands with
  the work. It is an index; it points, it does not restate. Do **not** edit map `#140`'s
  body for this: the *Decisions so far* section moved out of it on 2026-09-14 because the
  body had reached GitHub's 256 KiB ceiling and the next append would have been refused
  whole. The body keeps the Destination, Notes and Fog and a pointer to the file.
- **`.claude/ralph/state/progress.md`**: append an entry for the next iteration, which
  will have none of your context:

      ## <iso-date> — #<n> <title>
      - Answer: <the finding in one line>
      - Files: <what changed>
      - Ratchets: pytest <n> passed / sweep green / clauses green / redaction green
      - Left behind: <anything the next iteration should know, or "nothing">

## 8. Say how it went

End your output with exactly one sentinel:

- `<promise>DONE #<n></promise>` — ticket resolved, committed, pushed, PR opened. Name the
  ticket number in the sentinel; the loop needs it to close the issue after it merges.
- `<promise>DESKTOP</promise>` — needed the screen or a Fiji launch; released and labelled.
- `<promise>RELEASED</promise>` — could not finish; unassigned, with the reason stated.
- `<promise>COMPLETE</promise>` — the eligible set was empty. Nothing left to take.
- `<promise>BLOCKED</promise>` — something is wrong that a human must look at (a
  pre-existing red ratchet, a dirty tree, a failing push). Stop the loop.

## Quality

This codebase will outlive this loop. It is unusually disciplined — every claim is
measured, every number has a citation, every document says which ticket decided it. That
discipline is the product, not overhead around it.

You will be tempted to write a smaller thing that passes. Don't. A shortcut here does not
just add debt, it adds a **false green**, and this repo's whole method is that a green
signal means something. Leave it better than you found it.
