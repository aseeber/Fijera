## What and why

<!-- What does this change, and why? Link the issue it closes, e.g. "Closes #123". For anything bigger than a small fix, please open an issue first. -->

## Checklist

- [ ] Tests are added or updated, and `python -m pytest -q --tier1` (CI's fast tier) passes locally
- [ ] Every new module opens with a provenance line (CONTRIBUTING.md §3)
- [ ] Layer A (`pyfiji.ij1`): values are cited to the ImageJ 1.54p source they come from, and anything not yet ported raises `NotTranscribed` instead of guessing
- [ ] Layer B (`pyfiji.ext`, `pyfiji.api`): nothing is copied or translated from GPL-licensed Fiji plugin code
- [ ] If public `fijera.api` exports changed, `docs/api-reference.md` is updated (`tests/test_api_docs_coverage.py` passes)
- [ ] User-visible changes are noted in `CHANGELOG.md`

## AI assistance

<!-- Did you use AI tools for this change? Say which, and for what. Add an `Assisted-by:` or `Co-Authored-By:` trailer to the commits. -->
