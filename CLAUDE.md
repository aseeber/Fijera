# PyFiji

## Agent skills

### Issue tracker

Issues and PRDs live as GitHub issues on [`aseeber/PyFiji`](https://github.com/aseeber/PyFiji), via the `gh` CLI. External PRs are not a triage surface: the maintainer reviews them by hand (see `CONTRIBUTING.md`). See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles use their default strings (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Measuring Fiji

The fidelity target is a **running** Fiji at `C:\Utility\Fiji.app`, so prefer measuring to reading. Five techniques, three kinds of reference pixel, and the hazards of this desktop — read `docs/agents/measuring.md` before any measuring or capture work.

## Testing the instruments

60 tools take `--check`. The tool is the authority: read the count off `python tools/check_sweep.py`, which derives the population and runs every one, and correct this number in the same commit as any ticket that adds a tool — a number is only as fresh as the thing that last produced it, and a sentence is never that thing. **Two ratchets, two questions**: `python tools/check_sweep.py --check` asks whether each `--check` runs and is what its tool declared, and `python tools/check_clauses.py --check` asks whether a test can tell each clause from being deleted. A tool can pass either while failing the other. Before adding a `check()` clause, adding a tool, or changing a tool's derivation, read `docs/agents/testing-instruments.md`.
