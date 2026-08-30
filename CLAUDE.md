# PyFiji

## Agent skills

### Issue tracker

Issues and PRDs live as GitHub issues on [`aseeber/PyFiji`](https://github.com/aseeber/PyFiji), via the `gh` CLI. External PRs are not a triage surface. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles use their default strings (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Measuring Fiji

The fidelity target is a **running** Fiji at `C:\Utility\Fiji.app`, so prefer measuring to reading. Five techniques, three kinds of reference pixel, and the hazards of this desktop — read `docs/agents/measuring.md` before any measuring or capture work.

## Testing the instruments

60 tools take `--check` (read the count off `python tools/check_sweep.py`, which derives the population and runs every one; this sentence said 45 while the tree held 46, 47 while it held 48, 48 while it held 49, 49 while it held 50, 50 while it held 51, and 51 while it held 52, and [#220](https://github.com/aseeber/PyFiji/issues/220) added the 53rd. Every ticket before [#193](https://github.com/aseeber/PyFiji/issues/193) that added a tool corrected this sentence in the same commit and found it **stale on arrival**; #193 added the 54th and found it *accurate* -- 53 said and 53 derived -- which is the first time, and is what a sentence made of a running total looks like when the ticket before it did its job. [#199](https://github.com/aseeber/PyFiji/issues/199) added the 55th (`scijava_index`) and found it accurate a **second** consecutive time, which is the first evidence that the streak is the practice rather than the coincidence. [#241](https://github.com/aseeber/PyFiji/issues/241) added the 56th (`prose_pins`) and found it accurate a **third**, so the streak is now longer than the sentence's whole history of being wrong was consecutive. That third one was written down as the one to be suspicious of -- *three tickets in a row reading a number correctly is also what a habit looks like just before it lapses* -- and [#235](https://github.com/aseeber/PyFiji/issues/235) added the 57th (`range_citations`) and found it accurate a **fourth**, so the lapse the sentence predicted did not come. It predicted nothing about the fifth, and [#216](https://github.com/aseeber/PyFiji/issues/216) added the 58th (`bullet_citations`) and found it accurate a **fifth** -- 57 said and 57 derived, on a tree the four tickets before it had each left correct. [#195](https://github.com/aseeber/PyFiji/issues/195) added the 59th (`silent_arms`) and found it accurate a **sixth** -- 58 said and 58 derived. Six consecutive is now longer than the streak whose end the sentence spent a clause hedging against, and the honest reading is still the one it opened with: **read it off the tool**, because the run of correct readings is evidence about the practice and none at all about the number. [#211](https://github.com/aseeber/PyFiji/issues/211) added the 60th (`clipboard_fidelity`) and found it accurate a **seventh** -- 59 said and 59 derived, on a tree six tickets in a row had each left correct. What the seventh adds to the sixth is nothing about the number and one thing about the practice: the streak has now survived a ticket that read the count off the tool *before* it had decided whether it was adding a tool at all, which is the earliest that reading has ever been taken. #195 is also the ticket that watched the same habit fail one level down: its own docstring carried four figures taken from a probe rather than from the shipped derivation, and every one of them was wrong by the time the tool ran -- a number is only as fresh as the thing that last produced it, and a sentence is never that thing). **Two ratchets, two questions**: `python tools/check_sweep.py --check` asks whether each `--check` runs and is what its tool declared, and `python tools/check_clauses.py --check` asks whether a test can tell each clause from being deleted. A tool can pass either while failing the other. Before adding a `check()` clause, adding a tool, or changing a tool's derivation, read `docs/agents/testing-instruments.md`.
