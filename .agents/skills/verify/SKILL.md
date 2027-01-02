---
name: verify
description: >-
  Canonical offline verification runbook for aseeber/Fijera. Use before committing,
  opening a PR, or claiming any Layer A, Layer B, UI, packaging, or CI change is complete.
---

# Verify (Fijera)

Run verification strictly offline without launching visible windows, mutating any local
Fiji installation, or running the full Tier-2 suite during daily iteration.

## 1. Hard Safety Rules

- **Never launch Fiji/ImageJ with a window, call `.show()` on Qt widgets in tests, or take screen captures.** Never touch a local Fiji installation or `~/.imagej/IJ_Prefs.txt`.
- **Never commit, delete, move, or git-ignore** `hel1.tif`, `smFRETAnalyzer-1.0.0-SNAPSHOT.jar`, or `AGENTS.md`.
- **Never use `git commit --no-verify`** and **never run bare `git stash` / `git stash pop`** (shared across worktrees).
- **Never push, merge into `main`, or open a PR** without explicit maintainer approval for that branch.
- **Write LF (`\n`) line endings** for tracked source, test, workflow, and doc files. Confirm with `git diff --numstat` (a whole-file diff means line endings flipped).

## 2. Targeted & Tier-1 Fast Checks

1. **Focused tests for edited modules:**
   ```bash
   python -m pytest -q -p no:cacheprovider tests/<edited_test_file>.py
   ```
   *(In a Windows git worktree, run via `bash scripts/exec/py ...` or set `PYTHONPATH=<worktree>/src` so the shared `.venv` does not import the main checkout's `src/`.)*
2. **CI fast tier (`--tier1`) or `fast-gate`:**
   ```bash
   python -m pytest -q -p no:cacheprovider --tier1
   # or with the 10-workflow acceptance suite (Git Bash on Windows):
   bash scripts/exec/fast-gate tests/<edited_test_file>.py
   ```
   Note: `fiji_live`-marked tests skip automatically unless `PYFIJI_LIVE_FIJI=1` is set.
3. **Lint & typecheck (matches CI `lint` job):**
   ```bash
   ruff check
   mypy --config-file pyproject.toml
   ```
4. **PR hygiene, redaction & workflow security:**
   ```bash
   python -I tools/pr_hygiene.py --base main --head HEAD --zizmor auto
   python tools/redaction_sweep.py --check
   zizmor --offline --no-config --no-ignores .github/workflows
   ```
5. **Native C11 accelerator (when touching `packages/fijera-accel/**`):**
   ```bash
   python -m pytest -q -p no:cacheprovider tests/test_fijera_accel.py
   ```

Reserve the full Tier-2 suite (`scripts/exec/batch-gate`) and pinned census updates (`scripts/exec/pins-check`) for batch or release closes.

## 3. Layer, Provenance & CI Invariants

- **Provenance docstrings:** Every `.py` module under `src/pyfiji/`, `src/fijera/`, and `src/ij/` opens its docstring on line 1 with `TRANSCRIPTION`, `NOT A TRANSCRIPTION`, `SCAFFOLDING`, `MEASURED`, or `PORT` followed by ` — ` (only `src/pyfiji/__init__.py` and `src/pyfiji/__main__.py` are exempt).
- **Layer A (`src/pyfiji/ij1/`):** Cite ImageJ 1.54p `File.java:line`, raise `NotTranscribed` rather than guessing on unported branches, and never import `pyfiji.ext`, `pyfiji.api`, or `PySide6`.
- **Layer B (`src/pyfiji/ext/`, `src/pyfiji/api.py`, `src/pyfiji/bench_core.py`):** Strict cleanroom `MITNC-1.0` — never copy or translate GPL/LGPL Fiji plugin source. If `fijera.api.__all__` changes, update `docs/api-reference.md` and run `tests/test_api_docs_coverage.py`.
- **GitHub workflows:** Keep top-level `permissions: contents: read`, pin every external `uses:` action to a 40-char commit SHA, set `persist-credentials: false`, and pass `tests/test_crossplat_ci.py` + `zizmor --offline`.
- **Windows shell gotcha:** PowerShell redirection (`>`) writes UTF-16; use UTF-8 (`Out-File -Encoding utf8`) or Git Bash for files read by other tools.
