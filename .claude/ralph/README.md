# Ralph, adapted to this repo

[Ralph](https://ghuntley.com/ralph/) is one prompt, run in a loop, where the agent picks
its own next task. The canonical form is `while :; do cat PROMPT.md | claude-code; done`
over a `PRD.md` and a `progress.txt`.

**This repo does not need the `PRD.md` half.** Its backlog is already better structured
than a PRD: GitHub issues, `ready-for-agent` as the takeable set, assignee-as-claim so
concurrent sessions skip each other, and native dependency edges giving a real frontier
query. Ralph's own tip #11 — *make it your own; task sources can be GitHub Issues* — is
the variant built here. What was kept is the part that matters: **one task per iteration,
chosen by the agent, with hard feedback loops before anything lands.**

## What is here

| file | what it is |
| --- | --- |
| `PROMPT.md` | the invariant prompt. Re-allocated identically every iteration. |
| `frontier.ps1` | the eligible set: open, `ready-for-agent`, unassigned, unblocked, not HITL. |
| `ralph.ps1` | the loop: preflight, frontier, agent, sentinel, ratchets, merge. |
| `deny_desktop.py` | PreToolUse hook. Refuses desktop and destructive commands. |
| `settings.ralph.json` | allowlist + the PreToolUse hook wiring. |
| `watch.ps1` | the heartbeat, run as its own process so it can print while the loop blocks. |
| `known-red.txt` | the seven tests red on `main` ([#201](https://github.com/aseeber/PyFiji/issues/201)), and the gate's baseline. |
| `state/`, `logs/` | gitignored. Progress log, composed prompts, iteration transcripts. |

## Three adaptations this repo forced

**1. HITL tickets are excluded, not deprioritised.** `wayfinder:grilling` and
`wayfinder:prototype` resolve only through live exchange with a human. The wayfinder
skill is explicit that an agent answering its own grilling questions has broken the
ticket, so `frontier.ps1` filters them out entirely. Six open tickets are currently in
this class; they are yours to drive, not Ralph's.

**2. The screen is off limits, enforced at the hook.** `tools/fiji_locks.py --census`
shows 29 instruments that launch Fiji, 9 that take the pointer and the screen, and 4 that
take both. An unattended iteration that opens a real Fiji fights you for the mouse, and a
window landing on top silently corrupts whatever capture was being taken.
`deny_desktop.py` refuses those commands at `PreToolUse` — exit 2, with a message telling
the agent to release the ticket and label it `needs-desktop`. This is deliberately a
mechanism and not a paragraph: `docs/agents/measuring.md` records that a hazard you have
written down is not a hazard you have prevented.

Run `.venv/Scripts/python.exe .claude/ralph/deny_desktop.py --self-test` to check the
refusals still fire, and `--refresh` to print the census the list was derived from.

**3. One loop, one checkout, serial.** `.venv/Lib/site-packages/_editable_impl_pyfiji.pth`
pins this repo's own `src/`. A second Ralph in a git worktree would import *this* tree's
source and report a green belonging to somebody else's work. The loop therefore runs in
the main checkout and lands each PR itself before starting the next iteration —
which also avoids the conflict that is otherwise guaranteed, since several documents here
carry a running total that every ticket adjusts.

## Setting it up on a machine

The harness in this directory is the whole loop, but it needs three things that live outside
the repo. Every one of them cost an hour or more the first time, so they are written down
rather than rediscovered.

**1. The CLI, installed for your account.**

```powershell
npm install -g @anthropic-ai/claude-code
claude --version
```

Then **close that terminal and open a new one.** A shell holds the environment it was launched
with, so a window opened before the install will report `'claude' is not recognized` no matter
how correct the PATH is -- and the same applies to an editor's integrated terminal that has
been running since before the install.

**2. Authentication, which is per-machine and interactive.**

```powershell
claude auth login
claude auth status
```

You want `"loggedIn": true`. This cannot be done headlessly or by an agent: it is a browser
flow. `claude setup-token` mints a long-lived token if you want unattended runs to survive
without one.

**3. Permission to run a `.ps1` at all.** Windows blocks scripts by default, and npm installs
the CLI *as* a script -- so this gates `claude` itself, not just `ralph.ps1`:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

`-Scope Process` lasts only for that window. For something permanent and still safe,
`-Scope CurrentUser -ExecutionPolicy RemoteSigned` trusts local scripts and still blocks
downloaded ones. Or skip the policy entirely and launch from `cmd`, which uses the `.cmd` shim:

```
powershell -ExecutionPolicy Bypass -File .\.claude\ralph\ralph.ps1 -Iterations 5
```

### The rule that has cost the most

**Merging a harness change on GitHub does not change this machine.** `ralph.ps1` is read off
disk at launch, so a run started after a merge but before a `git pull` executes the *old*
loop. That produced a failure identical to the one just fixed, with no indication that the fix
was absent. Preflight self-heals the repo each iteration -- but only *after* the on-disk
`ralph.ps1` has already been loaded.

```powershell
git switch main; git pull --ff-only
```

## When there is new work

`frontier.ps1` is the whole answer to "is there anything to run?". It prints the takeable set;
an empty result means the loop has nothing to do and `-Iterations` of any size will exit
immediately on `COMPLETE`.

A ticket becomes takeable by being open, labelled `ready-for-agent`, unassigned, unblocked, and
not a HITL type. So the ways to feed the loop are: label new tickets `ready-for-agent`, close
whatever is blocking the blocked ones, drive the HITL tickets yourself and let what they unblock
fall through -- or delegate the HITL decision, below.

Size the run to the frontier -- `-Iterations` is a ceiling, not a target, and the loop stops on
its own when the set empties. Expect roughly an hour an iteration, most of it verification.

### Delegating a decision: `agent-decides`

`wayfinder:grilling` means the ticket resolves by argument with a human, and the frontier
filters it out. `agent-decides`, on that ticket, is the human saying *rule without me*.

It is a label and not a flag on `ralph.ps1`, which is the only interesting design choice here.
A flag would delegate every grilling ticket in the run and leave no trace afterwards; a label is
per ticket, is visible in `gh issue list`, survives the run, and can be taken back one ticket at
a time. **The delegation is a fact about the ticket, not about the night.**

What the loop owes in exchange is in `PROMPT.md` section 4a: it must rule rather than survey,
name the strongest alternative it rejected, and state **what would overturn the ruling** and
where that would be read. The label stays on after the ticket closes, so

    gh issue list --repo aseeber/PyFiji --label agent-decides --state closed

is the review queue for everything decided while nobody was watching. Read it when you are back.
These are the PRs to look at first, because they are the ones where the merge gate checked that
the work is *sound* and could not check that the ruling is *right*.

The delegation does not extend to the desktop. A delegated ticket that turns out to need a Fiji
launch still gets the section 3 refusal, and the hook still enforces it.

## The campaign: running the project down, not just the tracker

The tracker holds tens of tickets; the project's backlog is a **computation** --
`tools/command_survey.py --pane tickets`, ~95 tickets over 343 rows, re-derived on every
run -- read it off the pane, not off this line. Three pieces join the two, and together they are the unattended path to map #140's
Destination:

- **`emit_tickets.py`** raises the computed queue as GitHub issues, a wave at a time
  (idempotent on a body marker, so an interrupted wave resumes rather than duplicates).
  Every body carries the rows it owns as a machine-readable marker.
- **`destination_check.py`** is the per-ticket oracle the merge gate runs after the four
  ratchets: it re-derives the partition and refuses the merge unless every owned row is
  **discharged** -- runs, refuses with a ruling, or refuses by a mechanism
  `command_survey --check` recognises -- and is still on the menu. A `NeedsMechanism` row
  stays in the backlog (that is the mechanism queue's number) but is not the row ticket's to
  build; `NotBuilt` and `an unbuilt arm` are (#300). Four green ratchets prove the tree is
  sound; only this proves the ticket did its job. Tickets without the marker skip it at no
  cost. `--undischarged` prints the one number the campaign's stall detector reads.
- **`campaign.ps1`** is the outer loop: emit a wave, run `ralph.ps1` over it, re-derive,
  emit the next -- until the queue is empty, ralph asks for a human (exit 1 or 2, or 4 for
  an uncaught throw), a wave stalls (undischarged rows not fewer than it began), or the
  iteration budget is spent.

    .\.claude
alph\campaign.ps1 -DryRun            # show the first wave, run nothing
    .\.claude
alph\campaign.ps1 -MaxIterations 12  # one night

`-MaxIterations` is the money knob: size it to the night and the usage plan, never to the
queue. The morning after: read the campaign's closing banner, the `agent-decides` review
queue, and any PRs the gate left open -- a destination-red PR is green on every ratchet by
construction, so it is exactly the one a human should read.

## Maintenance

Two recorded numbers in here go stale by design, and both say so in place:

- **`known-red.txt`** lists the tests red on a clean `main`. When
  [#201](https://github.com/aseeber/PyFiji/issues/201) is finally re-driven at the console its
  seven go green -- and the gate will then **block on the baseline being stale**, which is the
  intended behaviour and not a bug. Refresh it with
  `.venv\Scripts\python.exe -m pytest -q -rf` and commit the new list.
- **`deny_desktop.py`'s tool lists** are derived from `fiji_locks.py --census`. If the census
  grows an instrument, add it here and re-run `--self-test`.

## Before the first run: the permission decision

`settings.ralph.json` carries an **allowlist**: the venv Python, `git`, `gh`, and the
read-only search tools. `-p` is headless, so anything outside it is **refused outright** —
there is nobody to prompt. The hook's refusals apply on top of the allowlist, not instead
of it. `Bash(git:*)` is broad on purpose and is narrowed from below: the hook
refuses `git add -A`, `git push --force`, `git reset --hard origin` and `git clean -f`.

That is a deliberately smaller grant than the classic Ralph setup, which is
`-PermissionMode bypassPermissions` — everything except what the hook catches, unsandboxed
against your real machine and your real GitHub account. The allowlist's failure mode is an
iteration that works around a refusal or gives up — and still spends its full ratchet run
before you find out; that one's is an unreviewed command.

The hook is what stands between the loop and your desktop, so **re-run its self-test after
editing either list**:

```powershell
.venv\Scripts\python.exe .claude\ralph\deny_desktop.py --self-test
```

## Running it

Tip #2 from the Ralph write-ups: **start human-in-the-loop, then go AFK.** Do not skip
this — the first iterations are how you find out what Ralph does with *this* backlog.

```powershell
# 0. See what it would take, and read the composed prompt without running anything.
.\.claude\ralph\frontier.ps1
.\.claude\ralph\ralph.ps1 -Iterations 1 -DryRun

# 1. One iteration, watching every step.
.\.claude\ralph\ralph.ps1 -Iterations 1

# 2. A run, once you trust the prompt.
.\.claude\ralph\ralph.ps1 -Iterations 14
```

Preflight refuses to start on a dirty tree or off `main`. That is not fussiness: Ralph
stages files by name, and an unrelated half-finished edit would ride along inside a commit
claiming to be about one ticket.

## Model and effort

Both are parameters on `ralph.ps1`, validated against the CLI's own accepted values, and
both are passed straight through to `claude -p`:

```powershell
.\.claude\ralph\ralph.ps1 -Iterations 3                              # the defaults
.\.claude\ralph\ralph.ps1 -Iterations 1 -Model claude-sonnet-5 -Effort medium  # cheap
.\.claude\ralph\ralph.ps1 -Iterations 1 -Effort max                   # one hard ticket
```

| | accepts | default | why |
| --- | --- | --- | --- |
| `-Model` | `claude-opus-5`, `claude-sonnet-5`, `claude-fable-5`, or the floating aliases `opus`/`sonnet`/`fable`/`haiku` | `claude-opus-5` | This backlog is prose-dense and its tickets turn on reading a document closely enough to notice a number has no oracle. Opus is the default because that is the work, not because bigger is better. |
| `-Effort` | `low`, `medium`, `high`, `xhigh`, `max` | `high` | The knob that decides whether an iteration is worth its verification time. |

**The default is the pinned name, not the `opus` alias.** An alias means "latest opus" and
will silently become a different model the day one ships -- exactly the unannounced drift the
rest of this repo exists to catch. An unattended run that changes model without anybody
deciding to is a run whose output nobody can attribute. Pass an alias if you want the
floating behaviour on purpose.

**Effort matters more than model here, and for a specific reason.** This repo's ratchets are
cheap to satisfy and expensive to satisfy *honestly*: a stub that turns a red signal green
passes the same gate a real fix does. `check_clauses` exists precisely because a green
`check()` can check nothing. Thinking time is what separates the two, so `high` is the floor
worth running unattended — a `low`-effort iteration that produces a plausible-looking
placeholder still costs the full ~20 minutes of ratchets to reject.

The banner prints both at the top of every run, and each iteration's log records what it was
run with, so a bad batch can be attributed rather than guessed at.

Subagents the iteration spawns inherit the session's model and effort, so one `-Model sonnet`
makes the whole iteration cheap, searches included.

## The merge gate, and why it is here rather than in CI

**CI is not a merge gate here.** `.github/workflows/ci.yml` runs, but this private repo has
no branch protection, so `gh pr merge --auto` gates on nothing and lands a branch the moment
it is asked to. (Turning on branch protection with required checks would change that, so
pause the loop before doing it.) "Auto-merge when green"
would therefore have meant "merge when the agent says so" — the agent grading its own
homework, on a repo whose entire method is that a green signal means something.

So the loop is the gate. The agent opens the PR and stops; `ralph.ps1` then re-runs all
four ratchets against the pushed branch and merges only if it sees them pass:

| ratchet | asks |
| --- | --- |
| `pytest -q` | has anything **changed** against `known-red.txt` — in either direction |
| `check_sweep --check` | does every `--check` run, and is each what its tool declared |
| `check_clauses --check` | can a test tell each `check()` clause from being deleted |
| `redaction_sweep --check` | does any tracked file carry an absolute user path or account name |

None subsumes another, which is why all four run. On any red the loop comments on the PR,
leaves it open, and exits 2 — `main` is untouched, because nothing merged.

**`pytest` is not a zero-failures check, and it cannot be.** Seven tests are red on a clean
`main` — #201's, waiting on a desktop-lock re-drive this loop is forbidden to do. A
zero-failures gate would refuse every merge forever; dropping `pytest` would discard the
ratchet that catches the most. So the gate asks whether anything *changed* against
`known-red.txt`, and it fires in **both** directions: a failure not on the list is a new
break, and a listed test that starts **passing** means the baseline is stale and someone
fixed #201 without clearing it. That second direction is the one that rots silently, and it
is the discipline `CLAUSE_DEBT` and `TRIAGE_ADMITS` already apply to their own numbers.

`-SkipSlowRatchets` drops `pytest` and `check_clauses` (the two expensive ones) for a fast
pass. It is a debugging convenience, not a mode to run unattended in: those two are the
ones that catch the failures the cheap ratchets are blind to.

This gate is not distrust of the agent's reading. It is the same rule as the desktop
refusal — the mechanism does the enforcing, because a hazard you have written down is not
a hazard you have prevented.

## Running unattended

Each iteration takes one ticket, opens a PR, merges `origin/main` into the branch if main has moved
since the branch was cut (so the gate grades the tree that will actually become main -- a conflict
is left for a human, and it will be the three pinned-count files), and -- if the loop's own
ratchet run is clean -- merges it and closes the issue. To work the frontier down:

```powershell
.\.claude\ralph\ralph.ps1 -Iterations 14
```

**A failed iteration costs that ticket, not the run.** `main` is untouched and the PR is left
open with a comment saying which ratchet was red, then the loop resets and takes the next
ticket. Three failures in a row stop it (`-MaxConsecutiveFailures`), because that is a
systemic problem and grinding through the backlog would only produce more of it. A merge
resets the counter, so it counts a streak rather than a total.

**Between iterations the tree is put back.** An iteration ending in `DESKTOP` or `RELEASED`
has usually already branched and may have left edits behind; without a reset the next
preflight refuses on "not on main" or "tree is dirty" and the run dies with most of the
frontier still takeable. Leftover tracked edits are **stashed, not discarded** -- recoverable
from `git stash list` -- and untracked files are deliberately left alone, because `hel1.tif`
and the smFRET jar live untracked at the repo root on purpose.

`BLOCKED` is the one sentinel that still stops immediately, and the only one that does *not*
reset: it means "come and look", and resetting would destroy the evidence somebody is being
asked to read.

### When the usage limit hits

When the Claude usage limit is reached, `claude -p` prints one line and exits in seconds:

    You've hit your session limit · resets 2:50pm (America/New_York)

That used to read as an iteration with no sentinel, which is a strike. The iteration the limit
cut off took one strike, and the next two died in two seconds each on the same line, so three
campaigns in one week (2026-10-12, -13 and -16) stopped on "3 consecutive failures" while
nothing was wrong with the loop or the backlog. **A limit is a clock, not a failure**, and
ralph now treats it as one. When an iteration with no sentinel ends in that line:

1. **No strike.** The consecutive-failure counter does not move.
2. **The usual cleanup still runs**: the claim is released, leftover tracked edits are stashed,
   and the tree goes back to main, the same as for any silent iteration.
3. **It sleeps until the reset**, plus `-LimitBufferMinutes` (5). The time is read in the zone
   the line names, and a time a few minutes in the past means the reset has just happened, not
   that it is 24 hours away. If no time can be read, it sleeps `-LimitFallbackMinutes` (30) and
   the next iteration is the re-check: if the limit still holds, the agent exits in seconds and
   ralph comes back here. A heartbeat line prints every 15 minutes while it waits.
4. **It retries the same iteration number**, so a limited attempt does not use up `-Iterations`.
5. **Waiting has a cap.** Consecutive limited attempts share `-MaxLimitWaitHours` (6). A wait
   that would go past the cap is not started at all: ralph stops at once with **exit 3**, and
   campaign.ps1 reports that as its own stop reason, not as a stall or a failure. The weekly
   limit (`resets Oct 7, 11pm`) always takes this path. The logs hold two of those, and
   sleeping six hours before giving up would buy nothing.

The detector lives in `session_limit.ps1`. Only the last ten non-empty lines of the log are
read, and the match is anchored to the start of a line, so an agent that merely *quotes* the
phrase (in a ticket about this loop, say) is not mistaken for a limit. The log does not hold a
real `·`: the console decodes the CLI's UTF-8 as code page 437, so the separator arrives as two
box-drawing characters. The match therefore keys on the words, never on the separator.

**Check it without a campaign:**

```powershell
.\.claude\ralph\test_session_limit.ps1                                   # the cases; exit 1 on a failure
.\.claude\ralph\test_session_limit.ps1 (Get-ChildItem .claude\ralph\logs\iter-*.log).FullName  # dry run over real logs
```

The second form reports what ralph would have done with each log, timed from when the log was
written. Over the history up to 2026-10-16 it finds 21 limited logs in seven campaigns and no
false positives. `tests/test_ralph_session_limit.py` runs the first form, so the merge gate
grades the detector.

**Optional: keep the cut-off work on its branch (`-RescueLimitedWork`, off by default).** With
this switch, an iteration the limit cut off on a ticket branch (`aseeber/<slug>-<n>`) is not
stashed. Its leftover tracked edits become a WIP commit on that branch, made with the hooks
running (never `--no-verify`, never `git add -A`). The branch is pushed, and the ticket gets a
comment that names the branch and lists any files the iteration created but never staged.
Those files are reported, not committed. If the commit is refused, the edits fall back to the
stash. PROMPT.md tells the next agent to resume from such a branch. `campaign.ps1` passes
the switch through. The same script also covers the **manual** case, a stash an earlier run
already left behind:

```powershell
.\.claude\ralph\wip_rescue.ps1 -Branch aseeber/<slug>-<n> -Stash <stash sha> -DryRun
.\.claude\ralph\wip_rescue.ps1 -Branch aseeber/<slug>-<n> -Stash <stash sha>
```

It *applies* the stash and never pops it, because the stash stack is shared with every
worktree. Drop the stash yourself once the push is confirmed.

### The permission decision, again, because unattended is where it bites

`-p` is headless, so `acceptEdits` does **not** stop and ask -- there is nobody to ask. A
command outside the allowlist is simply refused and the agent has to work around it or give
up, and you only find out after the iteration has spent its full ratchet run. For genuinely
unattended running, either widen `settings.ralph.json`'s allowlist to cover what the logs show
getting refused, or:

```powershell
.\.claude\ralph\ralph.ps1 -Iterations 14 -PermissionMode bypassPermissions
```

That is everything except what `deny_desktop.py` refuses -- the classic Ralph setup, and a
real grant against a real machine and a real GitHub account. Make it deliberately.

## What it prints while it works

`claude -p` is print mode: it emits **nothing** until the whole iteration is finished. The
first version of this loop therefore printed one line and then went silent for **2h15m** on
the #228 run, with no log at the path it had just named -- indistinguishable from a hang and
from a completed run.

**The agent runs in the loop's own thread, plainly, and the *watcher* is what moved.** Putting
the agent in a `Start-Job` was tried and reverted: both batch runs after it failed inside two
minutes with the agent reporting the repo was not there, once confined to the user profile and
once with `gh` refused as well. Every mechanism that could be measured came back correct --
the job runspace had the right `$PWD`, the right process directory, a child `.cmd` printing
the right `%CD%`, and all eleven arguments intact. The job changed the agent's environment in
some way this harness cannot observe, and the answer to a mechanism whose failure cannot be
explained is not another patch on top of it.

So `watch.ps1` runs as a separate console-sharing process and prints every `-ProgressSeconds`
(default 60), reading what the agent is doing off its child processes:

```
  [00:41:12] working -- mutate228.py, pytest
  [00:42:12] working -- reading / editing
  agent finished in 02:15:03
```

That is the only signal available without changing the output contract, and it is a real one:
`mutate228.py` is how the #228 iteration was identified as running a mutation pass rather than
hanging.

**Logs are UTF-8 now.** `Tee-Object` has no `-Encoding` in Windows PowerShell 5.1 and defaults
to UTF-16LE, so every log the loop wrote was invisible to `grep`, `rg` and every other tool
anybody would reach for. They go through the same explicit writer as the prompt file.

## Why the ratchets run twice

The agent runs them before committing, and the loop runs them again before merging, and that
is roughly 40 minutes an iteration. It is **not** redundancy to remove: the agent has to know
whether it broke something before it commits, and the gate has to be an independent reading
rather than the agent's own opinion of its own work. Removing either end gives up one of those.

The real lever is that the suite is serial. `pytest-xdist` is not installed and this box has 24
logical CPUs, so the ~13 minutes is very reducible -- but `tests/conftest.py` documents why the
Qt tests run on the native platform, so parallelising them is its own ticket and not a
drive-by.

## The sentinels

Every iteration ends with exactly one, and the loop branches on it:

| sentinel | meaning | loop does |
| --- | --- | --- |
| `DONE #<n>` | resolved, PR opened, **not merged** | runs the four ratchets, merges if green, pulls, continues — or comments and exits 2 if red |
| `DESKTOP` | needs the screen; released and labelled | continues |
| `RELEASED` | could not finish; unassigned, reason stated | continues |
| `COMPLETE` | eligible set was empty | exits 0 |
| `BLOCKED` | a human must look | exits 2 |

No sentinel at all is treated as `BLOCKED`. A silent iteration is a failed one, **unless** its
log ends in the usage-limit line. That costs no strike: the loop sleeps until the reset, or
exits 3 if the reset is past its wait cap. See "When the usage limit hits".

## What it will not do

It will not touch the six HITL tickets, will not launch Fiji, will not take a capture,
will not `git add -A` (two large fixtures at the repo root are untracked on purpose), and
will not resolve a second ticket in one iteration. **The agent never merges its own PR** —
the loop merges, and only after seeing all four ratchets pass itself.
