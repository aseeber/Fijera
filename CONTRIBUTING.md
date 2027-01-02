# Contributing to Fijera

Thank you for contributing to Fijera! Fijera is an **independent source-available project** (MIT + NO CLAUDE License, `MITNC-1.0`) and is **not affiliated with, sponsored by, or endorsed by** the ImageJ project (US National Institutes of Health) or the Fiji project.

Before writing code, please read the architecture, cleanroom licensing rules, and verification workflow below.

## How Contributions Land

- **Open an issue first** for anything bigger than a small fix, so the approach is agreed before you spend time on it. Usage questions belong on the [image.sc forum](https://forum.image.sc/); see [`SUPPORT.md`](SUPPORT.md).
- **External pull requests are welcome and reviewed by the maintainer, by hand.** Most internal work is carried out by AI agents on `ready-for-agent` tickets (see the README's *How Fijera Is Built*); that automated loop never runs unreviewed code from external pull requests. For the full pull request lifecycle, `PR Hygiene` and `CI Gate` checks, fork CI approval policy, branch rulesets, and optional advisory review contract, see [`docs/pr-workflow.md`](docs/pr-workflow.md).
- **Do not edit pinned census or size counts in external pull requests.** Files such as `tools/port_barrier.py`, `tools/silent_arms.py`, `tools/samples_survey.py`, and aggregate counts in maintainer runbooks move frequently as batches land. Leave those counts untouched; the maintainer reconciles pins when merging or porting your PR into a batch close so your branch avoids needless merge conflicts.
- **Expect occasional rebases or batch-port landings.** Because agent batches land often, your PR may merge directly after review and CI checks, or be ported into a batch branch with full commit attribution (see *Batch-Porting Attribution* below).
- **Which issues are yours to pick up?** Look for `good first issue` and `help wanted`. Issues labelled `ready-for-agent`, `wayfinder:task` or `wayfinder:row` are worked by the agent loop, so ask before starting one. The pinned *Start here* issue explains every label.
- Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## AI-Assisted Contributions

You may use AI tools. The same rules apply to every line however it was written: the provenance line, the Layer A citations, the Layer B cleanroom rule, and the tests. Please:

- say in the pull request which tools you used and for what, and add an `Assisted-by:` or `Co-Authored-By:` trailer to the commits;
- understand the change well enough to explain it and answer review questions yourself;
- don't submit pull requests that an agent opened on its own without your review.

### Authorship, AI Provenance & Copyright

- The `Co-Authored-By:` and `Assisted-by:` commit trailers are Fijera's transparent audit trail of AI model assistance alongside human commits: every assisted commit names the model that helped.
- **Batch-porting attribution (`Co-authored-by:`):** When an external pull request, patch, or reviewed suggestion lands on `main` through a maintainer port or batch branch rather than a direct merge of the PR head, the maintainer preserves credit by adding a `Co-authored-by: Name <email>` trailer on the landing commit (separated from the body by one blank line, with no blank lines inside the trailer block, verified via `git log -1 --format='%(trailers:key=Co-authored-by,unfold=true)'`) and posting a closing comment on the pull request linking the published commit SHA.
- Human maintainers and human contributors direct the architecture (recorded in [`docs/adr/`](docs/adr/)), review and verify every change against measured references, and license the copyrightable expression in this repository under the MIT + NO CLAUDE License (`MITNC-1.0`, [`LICENSE`](LICENSE)), aligned with the authorship recorded in [`CITATION.cff`](CITATION.cff).
- By submitting a pull request, outside human contributors confirm they have the right to license their contribution under this repository's MIT + NO CLAUDE License (`MITNC-1.0`, [`LICENSE`](LICENSE)).

---

## 1. Development Setup

Python **3.10 or newer** is required. Run tests from a git checkout rather than the PyPI sdist tarball (packages include PEP 561 `py.typed` markers in `src/fijera`, `src/pyfiji`, and `src/ij`, and the lean sdist excludes `docs/wayfinder/**/*.png`). Create a virtual environment and install Fijera in editable mode with test dependencies:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

Optional extras you can include during development:

```bash
python -m pip install -e ".[dev,codecs,formats,packaging]"
```

On Windows:

- Use the venv interpreter (`.venv\Scripts\python.exe`, or activate the venv first) so `PySide6-Essentials` and all dependencies resolve cleanly.
- If you are working inside a `git worktree`, run Python with `PYTHONPATH` pointed at **your worktree's `src/`** (or via Git Bash `bash scripts/exec/py <args>`), otherwise the shared editable `.venv` will import the main checkout's `src/` instead of yours:

  ```powershell
  $env:PYTHONPATH = "$(Get-Location)\src"
  & <main checkout>\.venv\Scripts\python.exe -m pytest -q tests/test_api.py
  ```

- Write **LF (`\n`)** line endings for all tracked source, test, and documentation files.

### Test Safety Rules

- **Never launch a visible Fiji/ImageJ window or call `.show()` on Qt widgets in tests.** Widgets are constructed and inspected without calling `.show()`.
- **Never modify a local Fiji install (e.g., the maintainer's `C:\Utility\Fiji.app`) or `~/.imagej/IJ_Prefs.txt`.** Tests that touch preferences must isolate `USERPROFILE` / `prefs` or use `tmp_path` / `prefs.reset()`.

---

## Package Layout (`src/fijera`, `src/pyfiji`, `src/ij`)

The `fijera` wheel ships three top-level packages (see [ADR 0025](docs/adr/0025-fijera-namespace-and-package-layout.md)):

- **`src/fijera/`** — Public top-level namespace and `fijera` CLI entry point (`__main__.py`). `src/fijera/_alias.py` installs a live `sys.meta_path` proxy selectively exposing 8 of the 14 top-level `src/pyfiji/` roots (`api`, `ext`, `ij1`, `ui`, `plugins`, `painter`, `demo`, `bench_core`) while keeping `fijera.__all__` (`["__version__", "api", "ext", "ij1"]`) strictly display-free so `import fijera` never eagerly imports `PySide6`.
- **`src/pyfiji/`** — Canonical implementation tree walked by `tools/port_barrier.py` and the `--check` verification sweeps:
  - `src/pyfiji/ij1/` — Layer A: public-domain ImageJ 1.54p transcription.
  - `src/pyfiji/ext/`, `src/pyfiji/api.py`, and `src/pyfiji/bench_core.py` — Layer B: cleanroom MITNC-1.0 bioimaging/format extensions ([ADR 0023](docs/adr/0023-layer-b-extensions.md)) and the shared grading/conformance core ([ADR 0024](docs/adr/0024-bench-core-and-contracts.md), [`docs/bench-contracts.md`](docs/bench-contracts.md)).
  - `src/pyfiji/ui/`, `painter.py`, `demo.py` — optional `PySide6-Essentials` desktop GUI.
  - `fiji_bridge.py` (`fiji_bridge_rows.tsv`), `fiji_hooks.py`, `fiji_menubar.py`, `fiji_status_bar.py`, `fiji_toolset.py`, and `raster_painter.py` — internal Fiji 2.14.0 measurement and rasterization modules intentionally kept out of `fijera.*`.
- **`src/ij/`** — Fiji/Jython camelCase compatibility facade (`from ij import IJ, ImagePlus`, `ij.process`, `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`, `ij.text`, ...) backed directly by `pyfiji.ij1` with zero-copy NumPy interop.

All new implementation code lands in `src/pyfiji/` (or `src/ij/` for Jython facade parity); `src/fijera/` stays a thin alias and CLI front door.

---

## 2. Layer A vs Layer B & Cleanroom Licensing Policy

Fijera separates public-domain ImageJ 1.x transcription from cleanroom Python extensions:

### Layer A (`src/pyfiji/ij1/`) — Public-Domain ImageJ 1.54p Transcription

- Transcribes **ImageJ 1.54p** (public domain, US NIH, 17 U.S.C. §105) into pure Python with line-level Java citations (e.g., `# ImageProcessor.java:95`).
- Where a method or branch is not yet transcribed, raise `NotTranscribed` naming the missing ImageJ method/mechanism rather than returning an approximation.
- **Strict one-way import rule:** `pyfiji.ij1` must **never** import `pyfiji.ext` or `pyfiji.api`. Integration with Layer B happens exclusively through registration hooks (`opener.register_extra_reader`, `opener.register_tiff_postprocessor`, `executer.COMMANDS`, etc.).
- **Menu bar invariant:** Never invent undocumented rows on the default Fiji menu bar (`tools/command_survey.py` enforces `invented == 0` on a bare install).

### Layer B (`src/pyfiji/ext/` and `src/pyfiji/api.py`) — Cleanroom & Permissive Python

- **NEVER copy, transcribe, or derive from GPL-licensed or academic-restricted Fiji Java plugin source code.**
- Implement Layer-B algorithms cleanly from published mathematical descriptions, open format specifications, or permissive MIT/BSD/Apache Python libraries (such as `numpy`, `tifffile`, `Pillow`, `nd2`, `czifile`, `zarr`). The Leica `.lif` reader uses GPLv3 `readlif` through the separate, opt-in `[lif-gpl]` extra.
- Every contribution to Fijera core must be compatible with Fijera's **MIT + NO CLAUDE License (`MITNC-1.0`)** (while runtime Qt remains dynamically linked under LGPLv3 via `PySide6-Essentials` per [`docs/adr/0004-lgpl-compliance.md`](docs/adr/0004-lgpl-compliance.md)).

### Layer B Clean-Room Policy Under LLM-Assisted Development

Because much of Fijera is authored with AI coding assistants, Layer B (`pyfiji.ext.*`, `pyfiji.api`, and bundled/example plugins) enforces strict clean-room boundaries so copyleft code never enters the codebase:

- **No GPL/LGPL source in prompts or context:** Never paste, read for translation, or ask an LLM to port GPL- or LGPL-licensed Fiji/ImageJ2 Java plugin source code (for example, Bio-Formats or GPL Fiji plugins) into `src/pyfiji/ext/`, `src/pyfiji/api.py`, or `examples/plugins/`.
- **Specification- and library-driven synthesis:** Prompt and implement Layer-B features exclusively from peer-reviewed mathematical formulas, public format specifications (such as OME-NGFF or OME-XML), Layer A's public-domain primitives (`pyfiji.ij1`), and permissive Python libraries.
- **Provenance and import-barrier discipline:** Every Layer-B file opens line 1 with `NOT A TRANSCRIPTION — ...`, preserves the one-way import barrier (`pyfiji.ij1` never imports `pyfiji.ext` or `pyfiji.api`), and receives human review for licence provenance before merge.

---

## 3. Provenance Docstring Convention

Every `.py` module under `src/pyfiji/`, `src/fijera/`, and `src/ij/` opens its module docstring on **line 1** with a recognised provenance keyword followed by an em dash (` — `), verified automatically on pull requests by `tools/pr_hygiene.py` (only the two package front-matter modules `src/pyfiji/__init__.py` and `src/pyfiji/__main__.py` are exempt):

- `TRANSCRIPTION — ...` — Layer-A module transcribing ImageJ 1.54p Java source.
- `NOT A TRANSCRIPTION — ...` — Layer-B modules (`pyfiji.ext.*`, `pyfiji.api`), OS/JDK targets, or Python-native helpers not derived from ImageJ 1.x source.
- `SCAFFOLDING — ...` / `MEASURED — ...` / `PORT — ...` (including compound forms like `SCAFFOLDING in structure, MEASURED in content — ...`) — UI/measured modules per `CONTEXT.md`.

---

## 4. Two-Tier Verification Workflow

### Fast Daily Verification (`scripts/exec/fast-gate`)

For day-to-day development and pull requests, run the Tier-1 fast gate (`< 90s`):

```bash
bash scripts/exec/fast-gate
# or pass extra focused test files:
bash scripts/exec/fast-gate tests/test_ext_layer.py tests/test_api.py
```

On Windows PowerShell without Git Bash, run the same Tier-1 checks directly:

```powershell
$env:PYTHONPATH = "$(Get-Location)\src"
.venv\Scripts\python.exe workflows/run.py
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_plugins.py tests/test_fast_gate.py
```

On any operating system, `python -m pytest -q --tier1` runs CI's whole fast tier (the fast test files listed in `.github/workflows/ci.yml`), without the agent scripts.

Note: `fiji_live`-marked tests automatically skip unless `PYFIJI_LIVE_FIJI=1` is set in the environment.

### Full Release Verification (`scripts/exec/batch-gate`)

Before cutting a release or closing a milestone batch, run the full gate:

```bash
bash scripts/exec/batch-gate <worktree-path> <output-dir>
```

The full gate runs the complete pytest suite and `tools/redaction_sweep.py --check`. For pinned census checks (`tools/port_barrier.py --check`, `tools/silent_arms.py --check`), run `bash scripts/exec/pins-check`.

---

## 5. How to Contribute a Layer-B Plugin or Microscope Reader

### Option A: External `pip`-Installable Plugin (`entry_points`)

External plugins do not need to modify Fijera's repository at all:

1. Build a standard Python package using `fijera.api` / `pyfiji.api` (`to_numpy`, `from_numpy`, `roi_to_mask`, `mask_to_roi`, `results_to_dicts`) and/or `fijera.ij1.generic_dialog.GenericDialog`.
2. Expose `[project.entry-points."fijera.plugins"]` (or `"pyfiji.plugins"`) in your package's `pyproject.toml` pointing to a `register_pyfiji_plugin` callable or descriptor list.
3. Add headless unit tests verifying menu registration and command execution. See [`docs/plugins.md`](docs/plugins.md) for full examples and the `plugins/<Name>/pyfiji.config` directory format.

### Option B: Built-in Layer-B Extension or Microscope Format Reader (`pyfiji.ext`)

1. **Provenance & Cleanroom Check:** Start the new file under `src/pyfiji/ext/` with `"""NOT A TRANSCRIPTION — ...` and verify zero GPL source copying.
2. **Permissive & Optional Dependencies:** Avoid adding heavy runtime dependencies to core `[project.dependencies]`. Lazy-import optional vendor readers inside the reader function and raise a clear `ImportError` / `RuntimeError` telling users to run `pip install "fijera[formats]"` when the backend is missing.
3. **Wire via Registration Seams:**
   - For file readers: register into `pyfiji.ij1.opener.register_extra_reader` (or `register_tiff_postprocessor`) inside `install()` and hook into `pyfiji.ext.readers` / `pyfiji.ext.__init__`.
   - For GUI commands: register into `executer.COMMANDS` (and optional menu bar items only where appropriate) inside `install(menus=None)`, keeping `install()` idempotent and display-free when `menus is None`.
4. **Tests:** Add focused tests under `tests/` covering synthetic round-trips, mocked optional dependencies, and missing-dependency error messages. Never call `.show()` in tests.
5. **Documentation & API coverage:** If you add or remove an export in `fijera.api.__all__`, update `docs/api-reference.md` so `tests/test_api_docs_coverage.py` passes (the MkDocs Material site config lives in `mkdocs.yml`).
