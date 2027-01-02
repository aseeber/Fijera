# Fijera Pull Request Workflow & Automated Review Guide

Status: Live engineering reference for `aseeber/Fijera` (Step 0 live on GitHub; Step 1 open on PR `#695`; post-merge ruleset collapse & Phase 2 isolated advisory reviewer staged). Last updated January 2027.

## Bottom line

Every external change to `aseeber/Fijera`'s `main` branch routes through pull requests protected by GitHub ruleset `31026794` ("Protect main") and required GitHub Actions cloud CI (with a Repository Admin bypass, `actor_id: 5`, retained for maintainer batch-close and release landings). On pull requests, a tamper-resistant, zero-secret **`PR Hygiene`** job executes [`tools/pr_hygiene.py`](https://github.com/aseeber/Fijera/blob/main/tools/pr_hygiene.py) from the trusted base branch under isolated Python (`python -I`), and the **`CI Gate`** job aggregates all six CI tracks into one required status check. External pull requests are welcome, require maintainer workflow approval before CI runs on fork code, and are never auto-executed by automated coding loops. An optional, maintainer-triggered advisory AI reviewer (`fijera/agy-review`) may post non-blocking review feedback on explicitly selected commits via a dedicated least-privilege GitHub App.

---

## 1. Day-to-day contributor workflow

### Opening and updating a PR

1. **Open an issue first** for anything larger than a small bug fix so scope and layer placement (Layer A `src/pyfiji/ij1/` vs. cleanroom Layer B `src/pyfiji/ext/` / `src/pyfiji/api.py`) are agreed up front. See [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md) for architecture and cleanroom rules.
2. **Cut a descriptive branch** from the latest `main` (`feat/...`, `fix/...`, `docs/...`, `ci/...`) and write **LF (`\n`)** line endings for all tracked files.
3. **Run local offline verification before pushing** (matching [`.agents/skills/verify/SKILL.md`](https://github.com/aseeber/Fijera/blob/main/.agents/skills/verify/SKILL.md); commands below):
    - Never launch visible Fiji/ImageJ windows or call `.show()` on Qt widgets in tests (`fiji_live`-marked tests skip automatically unless `PYFIJI_LIVE_FIJI=1` is set).
    - **Do not edit pinned census or size counts** in external PRs (`tools/port_barrier.py`, `tools/silent_arms.py`, `tools/samples_survey.py`, or aggregate counts in maintainer runbooks). Maintainers reconcile pins once at batch close so external branches avoid merge conflicts.
4. **Open the pull request and fill the Evidence Contract** in [`.github/pull_request_template.md`](https://github.com/aseeber/Fijera/blob/main/.github/pull_request_template.md):
    - Explain what changed, why, and link the issue (`Closes #...`).
    - Check only the layer sections matching touched paths (All PRs, Layer A `src/pyfiji/ij1/**`, Layer B `src/pyfiji/ext/**` / `api.py` / `bench_core.py` / `examples/plugins/**`, or native C11 `packages/fijera-accel/**`).
    - Disclose AI assistance and include `Assisted-by:` or `Co-Authored-By:` commit trailers when AI tools were used.
    - Confirm licensing under Fijera's MIT + NO CLAUDE License (`MITNC-1.0`, [`LICENSE`](https://github.com/aseeber/Fijera/blob/main/LICENSE)) and compliance with the cleanroom policy.
5. **Wait for fork CI approval and cloud checks:**
    - For external fork pull requests, `fork-pr-contributor-approval` is set to `all_external_contributors`, so a maintainer approves the GitHub Actions run after checking the diff.
    - All PR workflows run with read-only `permissions: contents: read` and zero repository secrets.
6. **Landing and attribution:**
    - Maintainers either merge the PR directly after review and required CI checks pass, or port it into an integration batch branch when reconciling pins across parallel waves.
    - When a PR lands via a maintainer batch port rather than a direct merge, the landing commit preserves credit via a `Co-authored-by: Name <email>` trailer and a closing comment on the PR links the published commit SHA.
    - Merge, squash, and rebase merges are enabled in repository settings (`allow_auto_merge: false`), and maintainers use merge commits when preserving cited commit SHAs; merged head branches delete automatically (`delete_branch_on_merge: true`).

### Local offline verification

Run these commands from the repository root before pushing:

```bash
python -m pytest -q -p no:cacheprovider tests/<edited_test_file>.py
python -m pytest -q -p no:cacheprovider --tier1
ruff check
mypy --config-file pyproject.toml
python -I tools/pr_hygiene.py --base main --head HEAD --zizmor auto
python tools/redaction_sweep.py --check
```

---

## 2. Cloud CI & the deterministic `PR Hygiene` gate

### Workflows and the `CI Gate` aggregator

[`.github/workflows/ci.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/ci.yml) runs six jobs and rolls their outcomes into a single aggregator job (**`CI Gate`**, which runs unless the workflow is cancelled):

| Job ID | Display name | Runner / matrix | What it verifies |
| --- | --- | --- | --- |
| `lint` | `Lint & Typecheck (Ruff + Mypy)` | `ubuntu-latest` (Python 3.12) | `ruff check` (`0.17.6`) and `mypy --config-file pyproject.toml` |
| `pr-hygiene` | `PR Hygiene` | `ubuntu-latest` (`pull_request` only) | Base-SHA `tools/pr_hygiene.py` under `python -I` + pinned `zizmor==1.26.1 --offline` |
| `test` | `Test (<os>, Python <ver>)` | Ubuntu 3.10/3.12, Windows 3.12, macOS 3.12 | 10-workflow acceptance suite, 240-macro corpus (Ubuntu 3.12), Tier-1 fast pytest (`-m "not slow"`), portable IJ1 reference checks |
| `formats-zarr` | `Zarr reader/writer (v2 & v3, zero-Qt)` | `ubuntu-latest` (Python 3.12) | Zero-Qt Zarr reader/writer suites against both `zarr>=2.16,<3` and `zarr>=3,<4` |
| `packaging` | `Packaging, Licenses & Headless Wheel (Python <ver>)` | `ubuntu-latest` (Python 3.12, 3.13) | `build_onefolder.py --check`, wheel + license notices (`verify_wheel`), zero-Qt bare wheel CLI smoke test, native `fijera-accel` wheel import |
| `native-accel` | `Native C11 Accelerator (<os>, Python <ver>)` | Ubuntu 3.10/3.12/3.13, macOS 3.12, Windows 3.12 | Builds `fijera-accel`, validates `API_VERSION >= 2`, runs differential C11 parity (`tests/test_fijera_accel.py`) |
| `ci-gate` | `CI Gate` | `ubuntu-latest` (`if: !cancelled() && always()`) | Requires `lint`, `test`, `formats-zarr`, `packaging`, `native-accel` = `success`, and `pr-hygiene` = `success` on `pull_request` (`skipped` or `success` on `push`/`workflow_dispatch`) |

Two additional path-filtered workflows run automatically when their target files change, and are intentionally **not** required in branch protection rulesets so unrelated PRs never stall on skipped checks:

- **[`.github/workflows/ij-conformance.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/ij-conformance.yml):** Runs headless ImageJ 1.54p Nashorn conformance on Ubuntu (Zulu 8 JDK) when Layer-A `src/pyfiji/ij1/**`, `src/pyfiji/bench_core.py`, or conformance harnesses change.
- **[`.github/workflows/docs.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/docs.yml):** Runs `mkdocs build --strict` when `mkdocs.yml`, `docs/**`, or `docs.yml` change (GitHub Pages deploy runs only on `main` or `workflow_dispatch` when `vars.ENABLE_DOCS_DEPLOY == 'true'`).

Release-only workflows ([`.github/workflows/release.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/release.yml) and [`.github/workflows/containers.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/containers.yml)) trigger only on `v*` tags or manual `workflow_dispatch`, never on pull requests.

### How `PR Hygiene` stays tamper-resistant

An untrusted PR could try to weaken checks by editing `tools/pr_hygiene.py`, planting a malicious module on `sys.path`, or modifying `.github/workflows/ci.yml` itself. Four complementary controls close those avenues:

1. **Base-branch execution:** Checks out the GitHub `pull_request` merge commit with `fetch-depth: 2` (`HEAD^1` = base branch, `HEAD` = merge commit), extracts `HEAD^1:tools/pr_hygiene.py` to a temporary directory outside the workspace, and executes that trusted base copy against `--base HEAD^1 --head HEAD` (resolved via `merge-base`). *(During the initial PR `#695` rollout before `tools/pr_hygiene.py` exists on `main`, `ci.yml` includes a one-time bootstrap fallback to the PR copy; a follow-up PR removes that fallback immediately after `#695` merges so `HEAD^1:tools/pr_hygiene.py` fails closed.)*
2. **Isolated pure-stdlib Python (`python -I`):** `tools/pr_hygiene.py` imports only Python's standard library. Running under `-I` drops the repository root and user site-packages from `sys.path`, so nothing from the untrusted PR checkout is ever imported.
3. **Trusted `zizmor` lookup & offline execution:** `tools/pr_hygiene.py` locates `zizmor` strictly outside `repo_root` and never from CWD, strips `GH_TOKEN`/`GITHUB_TOKEN`/`ZIZMOR_GITHUB_TOKEN`, verifies version `1.26.1`, and runs `zizmor --offline --no-config --no-ignores .github/workflows`.
4. **Workflow-edit boundary:** Because GitHub Actions evaluates `.github/workflows/ci.yml` from the PR merge commit on `pull_request` events, edits to `.github/workflows/**` are guarded upstream by `fork-pr-contributor-approval = all_external_contributors` (requiring maintainer inspection before any fork workflow runs) and manual maintainer diff review; [`.github/CODEOWNERS`](https://github.com/aseeber/Fijera/blob/main/.github/CODEOWNERS) (`* @aseeber`) routes review notifications (note: `require_code_owner_review` is currently `false` on ruleset `31026794`).

### Complete `PR Hygiene` check matrix (`tools/pr_hygiene.py`)

| # | Category | Scope & rule | Maintainer label override? |
| --- | --- | --- | --- |
| 1 | `provenance` | Every added/modified `.py` file under `src/pyfiji/`, `src/fijera/`, or `src/ij/` must open its AST module docstring line 1 with `TRANSCRIPTION`, `NOT A TRANSCRIPTION`, `SCAFFOLDING`, `MEASURED`, or `PORT` (compound forms allowed) followed by ` — ` (only `src/pyfiji/__init__.py` and `src/pyfiji/__main__.py` are exempt). | No |
| 2 | `file_size` | No newly added/copied file `> 500 KiB`, and no modified file crossing `500 KiB` or growing by `> 500 KiB`. | No |
| 3 | `pr_bytes_budget` | Total added bytes across the PR `<= 2 MiB` (modified/renamed files count only their positive net size delta). | No |
| 4 | `forbidden_file` | Rejects local-only and credential files: root `AGENTS.md`, `fixture.local`, `.scratch/**`, `.codex/**`, `build/**`, `hel1.tif`, `smFRETAnalyzer*.jar`, `.oauth_token`, `.env`, `.env.*` (except `.env.example`, `.env.sample`, `.env.template`), `.git-credentials`, SSH keys (`id_rsa`, `id_ed25519`, `id_ecdsa`, `id_dsa`), and private-key/keystore extensions (`.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.keystore`). | No |
| 5 | `secret` | Rejects high-confidence credential patterns on added lines (GitHub classic/fine-grained tokens, AWS access keys, PEM private-key headers, Anthropic/OpenAI/Google API keys, Slack tokens). | No |
| 6 | `redaction` | Rejects machine-local Windows home paths and local account/folder patterns matching [`tools/redaction_sweep.py`](https://github.com/aseeber/Fijera/blob/main/tools/redaction_sweep.py) on added lines. | No |
| 7 | `trojan_unicode` | Rejects Trojan Source bidirectional control characters (`U+202A`–`U+202E`, `U+2066`–`U+2069`, `U+200E`, `U+200F`, `U+061C`) and hidden Unicode Tag characters (`U+E0000`–`U+E007F`). | No |
| 8 | `crlf_flip` | Rejects whole-file LF/CRLF flips (`>= 20` lines differing only in trailing `\r`, representing `>= 80%` of the smaller side of the file diff). | No |
| 9 | `deleted_assertions` | Rejects net deleted assertions in test files (`tests/**`, `test_*.py`, `*_test.py`), crediting exact-match assertions moved to another pytest-collected test file (`test_*.py`/`*_test.py`) with conserved donor capacity; also flags collected test files renamed to non-collected paths. | Yes (`hygiene:allow-test-refactor`) |
| 10 | `trivial_assertion` | Rejects tautological assertions (`assert True`, `assert not False`, `assert 1 == 1`, or any pure-literal truthy AST `assert` expression) in tests. | No |
| 11 | `test_skip_added` | Rejects any `@pytest.mark.skip` or `@pytest.mark.xfail` decorator (with or without condition or reason), unconditional `@pytest.mark.skipif(True, ...)` (including pure-literal truthy AST conditions), `pytestmark` skip/xfail, `unittest.skip`/`expectedFailure`, `item.add_marker(...skip/xfail)`, bare or empty-reason `pytest.skip()`/`pytest.skip("")`, and any `pytest.xfail(...)` call. Runtime `@pytest.mark.skipif(<cond>, ...)` and non-empty-reason `pytest.skip("<reason>")` are allowed. | Yes (`hygiene:allow-test-refactor`) |
| 12 | `harness_bypass` | Rejects `os._exit(0)` (in `src/` or tests), `sys.exit(0)` (in tests), `PYTEST_CURRENT_TEST` or `'pytest' in sys.modules` (in `src/`), and single- or multi-line tautological `def __eq__(...): return True` (diff + AST). | No |
| 13 | `prod_mock_import` | Rejects importing `unittest.mock` inside production `src/` modules. | No |
| 14 | `zizmor` | Runs pinned `zizmor==1.26.1 --offline --no-config --no-ignores` across `.github/workflows/`. | No |

**Why `hygiene:allow-test-refactor` is safe:** External fork PR authors cannot apply labels on GitHub. Only a maintainer can apply `hygiene:allow-test-refactor` after inspecting the diff, and the override applies strictly to `deleted_assertions` and `test_skip_added` — never to secrets, forbidden files, provenance, trivial assertions, harness bypasses, or `zizmor`.

**Why GitHub's repository-wide `sha_pinning_required` toggle is `false`:** GitHub's official `actions/upload-pages-artifact@v3` composite action (used in [`.github/workflows/docs.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/docs.yml)) internally references `actions/upload-artifact@v4` by tag, which GitHub's transitive `sha_pinning_required` setting rejects even when `docs.yml` pins `upload-pages-artifact` to a 40-character SHA. Direct 40-character SHA pinning on every Fijera workflow is instead enforced mechanically by `zizmor==1.26.1 --offline --no-config --no-ignores` in `PR Hygiene` and by `tests/test_crossplat_ci.py`.

---

## 3. Maintainer-triggered advisory AI review (`fijera/agy-review`)

Fijera's AI PR review layer is designed specifically for a **public** source-available repository (`MITNC-1.0`):

- **Manual maintainer trigger only:** There is no unattended daemon polling public forks and no `/agy-review` PR-comment trigger. A maintainer explicitly invokes the isolated off-repo reviewer on a specific PR number and full 40-hex commit SHA (`--pr <N> --expected-sha <40-hex-sha>`), dry-run by default (`--post` required to publish). The LLM stage is additionally fail-closed gated on a passing binary-pinned sandbox canary receipt for all authors (currently paused pending a sandbox-passing runtime; see §5).
- **Strictly advisory (non-blocking):** `fijera/agy-review` is never added to `main`'s branch protection ruleset. Required merge gates are solely cloud CI (`CI Gate`) and human maintainer review.
- **Bot PRs skipped by default:** Automated dependency PRs (such as Dependabot workflow updates) are skipped by default (`skipped_bot_pr_human_required`) and reviewed directly by a human maintainer.
- **Tamper-resistant checkout & prompt isolation:**
    - Fetches `refs/pull/<N>/head` over unauthenticated public HTTPS (zero credentials), verifies `FETCH_HEAD == expected_sha`, refuses any tree containing symlinks (`120000`) or submodules (`160000`) before checkout (plus a post-checkout OS symlink walk), and diffs strictly `merge_base..head_sha`.
    - Loads trusted review standards strictly from `base_sha` tip ([`.agents/skills/verify/SKILL.md`](https://github.com/aseeber/Fijera/blob/main/.agents/skills/verify/SKILL.md) and [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md)).
    - If a PR modifies agent instruction or configuration files (`GEMINI.md`, `AGENTS.md`, `CLAUDE.md`, `ANTIGRAVITY.md`, `.agents/`, `.gemini/`, `.claude/`, `.codex/`, `.antigravity/`, `.github/copilot-instructions.md`), the LLM stage is skipped completely and manual maintainer review is required. On all other PRs, those workspace paths are overlaid from `base_sha` before any model runs.
    - All untrusted PR metadata, file names, check names, and unified diffs are wrapped in random per-run nonce delimiters.
- **Anti-hallucination & public output safety:**
    - Every model run must pass strict model-pin and JSON-schema receipt verification (`exit 42` quarantine on mismatch) and an automated anti-sabotage/citation audit (`exit 43` quarantine on `HIGH` findings).
    - Every structured finding's `file:line` is allowlist-verified against the live PR head checkout; unverified findings are dropped before publication. Prose-only upstream ImageJ 1.54p citations (`ij/.../*.java:line`) are bounds-checked in the trusted parent process against a precomputed line-count manifest and are never accepted as structured finding file paths.
    - Before any Check Run or summary comment is published, every dynamic field is sanitized (stripping markdown images, markdown links, raw URLs, raw HTML, `@` mentions, and Trojan Unicode) and scanned by a fail-closed output leak quarantine (`exit 44`).

### Check Run outcomes and verdicts

When a maintainer publishes an advisory review (`--post`), the `fijera/agy-review` Check Run and idempotent summary comment report one of the following states:

| Outcome | Check Run conclusion | Meaning |
| --- | --- | --- |
| `APPROVE` | `success` | Zero `CRITICAL`/`HIGH` findings from deterministic pre-checks or verified model review (on an untruncated diff). |
| `COMMENT` | `success` | Advisory notes, `MEDIUM`/`LOW` findings, or suggested tests only (on an untruncated diff). |
| `CHANGES_REQUESTED` | `action_required` | One or more `CRITICAL`/`HIGH` findings from deterministic pre-checks or verified model review, or PR touched agent instruction/config files (LLM skipped). |
| Truncated diff (`> 120,000` chars) | `action_required` | Unified diff exceeded the review budget; automatic `APPROVE` is downgraded to `COMMENT` and human review is required. |
| Superseded commit | `action_required` | PR head moved to a newer commit while the review was running; stale summary comment is withheld. |
| Quarantine or internal error | `failure` | Output failed receipt verification (`exit 42`), anti-sabotage/citation audit (`exit 43`), output leak quarantine (`exit 44`), or hit an internal error; review body is withheld. |

### Least-privilege GitHub App permissions (`fijera-agy-reviewer`)

Published advisory reviews authenticate strictly as the dedicated repository-scoped GitHub App `fijera-agy-reviewer` installed **only** on `aseeber/Fijera` (personal `gh` tokens are rejected):

- `checks: write` — create and complete `fijera/agy-review` Check Runs and inline diff annotations.
- `pull_requests: write` — create and update the single idempotent summary comment in place.
- `contents: read` — read commit and diff metadata.
- `metadata: read` — standard repository metadata access.
- **No `contents: write`:** Enforced fail-closed by the App client; the bot cannot push commits, modify branches, or merge PRs.

---

## 4. Live GitHub repository settings & rulesets

| Setting / Ruleset | Current live state (Step 0) | Post-PR-`#695` target state |
| --- | --- | --- |
| Visibility & default branch | Public (`aseeber/Fijera`), default branch `main` | Unchanged |
| Secret scanning & push protection | `secret_scanning`: enabled; `secret_scanning_push_protection`: enabled | Unchanged |
| Dependabot security updates | `dependabot_security_updates`: enabled (plus monthly grouped Actions updates via [`.github/dependabot.yml`](https://github.com/aseeber/Fijera/blob/main/.github/dependabot.yml)) | Unchanged |
| Branch cleanup & merge methods | `delete_branch_on_merge: true`; `allow_auto_merge: false`; merge, squash, and rebase enabled (maintainers use merge commits when preserving cited SHAs) | Unchanged |
| Actions token permissions | `default_workflow_permissions: read`; `can_approve_pull_request_reviews: false` | Unchanged |
| Fork PR workflow approval | `fork-pr-contributor-approval = all_external_contributors` | Unchanged |
| GitHub Actions `sha_pinning_required` | `false` (composite `actions/upload-pages-artifact@v3` internal tag incompatibility; direct SHA pinning enforced by `zizmor==1.26.1` + `tests/test_crossplat_ci.py`) | Unchanged |
| Ruleset `31026794` ("Protect main") | Active on `main` with Repository Admin bypass (`actor_id: 5`); requires 6 matrix CI checks | Collapse required checks to single **`CI Gate`** (`integration_id: 15368`), keeping Repository Admin bypass (`actor_id: 5`) |
| Ruleset `31026795` ("Protect release tags") | Active on release tags | Unchanged |

---

## 5. Rollout status

| Stage | Scope | Status |
| --- | --- | --- |
| **Step 0 · GitHub security baseline** | Secret scanning, push protection, Dependabot security updates, read-only default workflow permissions, `all_external_contributors` fork approval, branch auto-deletion, active rulesets `31026794` & `31026795`. | **Live** |
| **Step 1 · Deterministic PR Hygiene & `CI Gate`** | `tools/pr_hygiene.py`, `tests/test_pr_hygiene.py`, `PR Hygiene` base-SHA job + `CI Gate` aggregator in `ci.yml`, `.agents/skills/verify/SKILL.md`, upgraded PR template, sdist exclusion of `/.agents`, `CONTRIBUTING.md` & `issue-tracker.md` sync. | **Open on PR `#695`** |
| **Post-merge cleanup** | Collapse ruleset `31026794` to single required check `CI Gate` (`integration_id: 15368`) and open follow-up PR removing the one-time bootstrap fallback in `ci.yml` so `HEAD^1:tools/pr_hygiene.py` fails closed. | **Scripted** (runs immediately after PR `#695` merges) |
| **Phase 2 · Isolated manual advisory reviewer** | Off-repo `review_fijera_pr.py`, `canary_fijera_sandbox.py`, `configure_fijera_github_app.ps1`, and ImageJ 1.54p line-count manifest. | **Built off-repo; LLM stage currently blocked fail-closed by the sandbox canary** (manual dry-run deterministic-only / precheck mode only until a newer sandbox-passing runtime is verified and OS-level isolation + `fijera-agy-reviewer` App setup are complete) |

---

## 6. FAQ & troubleshooting

**Why haven't GitHub Actions checks started on my fork PR yet?**
`fork-pr-contributor-approval` is set to `all_external_contributors`. A maintainer reviews the diff first and clicks **Approve and run** before Actions executes fork code.

**`PR Hygiene` failed on my PR. How do I reproduce and fix it locally?**

Run the local check against `main` (`--zizmor auto` skips the workflow audit if `zizmor` is not installed locally, while CI uses `--zizmor required`):

```bash
python -I tools/pr_hygiene.py --base main --head HEAD --zizmor auto
```

Common fixes:

- **`provenance`:** Make line 1 of the module docstring under `src/` start with `TRANSCRIPTION — ...`, `NOT A TRANSCRIPTION — ...`, `SCAFFOLDING — ...`, `MEASURED — ...`, or `PORT — ...`.
- **`crlf_flip`:** Convert the modified file back to LF (`\n`) and confirm with `git diff --numstat` that only intended lines changed.
- **`file_size` / `pr_bytes_budget`:** Keep newly added or newly crossing files `<= 500 KiB` (existing large files may grow by up to `500 KiB`) and total PR added bytes `<= 2 MiB`; generate synthetic test fixtures in code rather than committing large binary blobs.
- **`deleted_assertions` / `test_skip_added`:** Keep behavioral assertions intact (or move exact assertions to another collected `test_*.py` file) and prefer runtime `@pytest.mark.skipif(<cond>, reason=...)` or non-empty-reason `pytest.skip("explicit reason")` over `@pytest.mark.skip` / `@pytest.mark.xfail` decorators or bare/empty-reason skips. If a legitimate test refactor reduces assertion count, explain why in the PR description so a maintainer can review and apply `hygiene:allow-test-refactor`.
- **`zizmor`:** Pin every external `uses:` in `.github/workflows/*.yml` to a 40-char commit SHA with `persist-credentials: false` and top-level `permissions: contents: read`, then verify with `zizmor --offline --no-config --no-ignores .github/workflows`.

**Should I update `tools/port_barrier.py` or other pinned count files in my PR?**
No. Leave pinned census and size counts untouched in external PRs; the maintainer reconciles them once at batch close.

**Why didn't `ij-conformance` or `Docs` run on my PR?**
Both workflows are path-filtered to avoid unnecessary runner time. `ij-conformance` triggers only on `src/pyfiji/ij1/**`, `src/pyfiji/bench_core.py`, and conformance harness files; `Docs` triggers only on `mkdocs.yml`, `docs/**`, and `.github/workflows/docs.yml`. Neither is required by `CI Gate`.

**Why didn't `fijera/agy-review` appear automatically when I opened my PR?**
Fijera does not run an automated AI bot on unsolicited PRs. `fijera/agy-review` is strictly manual, maintainer-triggered, and non-blocking.

**`fijera/agy-review` flagged a false positive. Am I blocked from merging?**
No. `fijera/agy-review` is advisory only and is never required by branch protection. Reply on the PR explaining why the finding is a false positive; once required CI checks (`CI Gate`) are green and the maintainer approves, the PR can merge.

For security vulnerability reports, see [`SECURITY.md`](https://github.com/aseeber/Fijera/blob/main/SECURITY.md). For contributor architecture, licensing, and local setup details, see [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md) and [Validation](validation.md).
