## What and why

<!-- What does this change, and why? Link the issue it closes, e.g. "Closes #123". For anything bigger than a small fix, please open an issue first. -->
<!-- External contributors: please do not edit pinned census counts (`tools/port_barrier.py`, `tools/silent_arms.py`, `tools/samples_survey.py`); maintainers reconcile pins at batch close. -->

## Verification & evidence

Check only the sections that match the paths touched by this PR.

### All PRs

- [ ] Relevant tests are added or updated, and local verification passes (`python -m pytest -q --tier1`, or focused checks for docs/typing-only PRs)
- [ ] Every added or modified module under `src/` opens its docstring on line 1 with a recognised provenance header (`CONTRIBUTING.md` §3) *(skip if no `src/` modules touched)*
- [ ] User-visible changes are noted in `CHANGELOG.md` *(skip for internal, doc-only, or CI-only PRs)*

### If touching Layer A (`src/pyfiji/ij1/**`)

- [ ] Values and behaviour cite `File.java:line` in ImageJ 1.54p, and unported branches raise `NotTranscribed` rather than guessing
- [ ] Verified against committed oracle tables or headless `ij-conformance` (note command/result below)
- [ ] Zero imports from `pyfiji.ext`, `pyfiji.api`, or `PySide6`

### If touching Layer B (`src/pyfiji/ext/**`, `src/pyfiji/api.py`, `src/pyfiji/bench_core.py`, `examples/plugins/**`)

- [ ] Cleanroom check: nothing is copied or translated from GPL-licensed Fiji/ImageJ2 plugin code (implemented from published math, open specs, or permissive libraries)
- [ ] Zero-Qt tests cover normal and degenerate inputs; if `fijera.api.__all__` changed, `docs/api-reference.md` is updated (`tests/test_api_docs_coverage.py` passes)

### If touching native C11 (`packages/fijera-accel/**`)

- [ ] `tests/test_fijera_accel.py` passes with native C11 parity against pure Python (`FIJERA_NO_ACCEL=1`) and graceful fallback verified

## AI assistance

<!-- Did you use AI tools for this change? Say which, and for what. Add an `Assisted-by:` or `Co-Authored-By:` trailer to the commits (`CONTRIBUTING.md`). -->

## License confirmation (`MITNC-1.0`)

- [ ] I confirm that I have the right to license this contribution under Fijera's MIT + NO CLAUDE License (`MITNC-1.0`, [`LICENSE`](https://github.com/aseeber/Fijera/blob/main/LICENSE)) and that this submission complies with the cleanroom policy in [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md).
