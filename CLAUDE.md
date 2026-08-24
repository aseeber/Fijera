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

51 tools take `--check` (read the count off `python tools/check_clauses.py`, which partitions them; this sentence said 45 while the tree held 46, 47 while it held 48, 48 while it held 49, 49 while it held 50, and 50 while it held 51), and a test asserting a non-zero exit cannot tell one of its clauses from another. Before adding a `check()` clause or changing a tool's derivation, read `docs/agents/testing-instruments.md`; `python tools/check_clauses.py --check` is the ratchet.
