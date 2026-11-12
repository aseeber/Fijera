# The brief

A **brief** is one unit of work sized for a single executor run. The planner writes it; an
executor carries it out without reading anything the brief does not name. A brief lives as a
GitHub issue labelled `brief`, with this body.

## Template

```markdown
Unblocks: workflow <n>, step "<label>"        <!-- ids from the workflow scoreboard -->
Run as: opus/high | opus/medium | sonnet/medium
Oracle: committed | headless | desk
Review: yes | no

## What is missing
The refusal a user meets, quoted, with the raising site (file:line).

## Source
The ImageJ method(s) to transcribe: file under build/ij1src/ImageJ-1.54p/, method, line span.

## Write set
The files this change may touch. Everything else is read-only.

## Proof
Reproduce: <command>, which fails today with the refusal above.
Acceptance: <commands> that must pass.
Oracle: where ImageJ's answer comes from (reference rows, or the headless reference to run).

## Hand back if
Anything specific to this brief, beyond the executor's standing conditions.

## Budget
Turns: <n>.  Wall clock: <minutes>.
```

## Rules for the planner

- **One refusal, one brief.** A brief names one refusing method or one tight family of
  siblings in the same file. If the scout finds the method calls two other unbuilt methods,
  that is three briefs, in dependency order.
- **Size.** At most about 300 lines of new Python, tests included. Larger work is split, or
  becomes a design session of its own.
- **Oracle decides who can run it.** `committed`: ImageJ's answer is already in
  `docs/wayfinder/`; any executor can finish alone. `headless`: the executor writes or
  extends a `jjs` reference; allow more budget. `desk`: needs the running Fiji and a person;
  label it `needs-desktop` and keep it out of executor queues.
- **Write sets do not overlap within a batch.** Two briefs that touch the same file run one
  after the other.
- **Run as.** `opus/high` when the ImageJ code has branching the transcription must get
  right. `opus/medium` for a straight port of arithmetic or a dialog. Everything that writes
  code runs on Opus 5.5; Sonnet reads only (ruled 2026-11-12).
- **Review: yes** for anything that changes a shared mechanism (the command layer, dialogs,
  the image model, the canvas). Those go to the verifier before merging.
- **A brief that leaves no commit runs without worktree isolation.** A spike or a
  measurement whose output git ignores writes under the main checkout's `.scratch/`. An
  isolated worktree with no tracked change is deleted when its agent finishes, output
  included: the pilot's harness spike lost its scripts that way.

## What a brief leaves out

Pinned totals, ledgers, ADR addenda and `docs/map/decisions.md` are moved once per batch by
the batch close. A brief's diff is code and tests.

The pins live in more places than a brief's own tests show. The pilot's close found them in
`tests/test_menus.py`, `test_command_registry.py`, `test_text_window.py`,
`test_analyze_rows.py`, `test_recorder.py` and `test_silent_arms.py`, and behind `--check` on
`tools/port_barrier.py` and `tools/silent_arms.py`. `bash .claude/exec/pins-check` runs exactly
that set (about five minutes); the close runs it before the full gate and moves every pin it
shows red, in one commit.
