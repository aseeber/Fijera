# Maintainer PR Review & Rollout Operations Runbook

> **Maintainer's runbook.** Note: this file is tracked in git and publicly readable on GitHub. It is excluded from the public MkDocs site (`mkdocs.yml`) and PyPI sdist (`pyproject.toml`), and guides Fijera maintainers operating the PR hygiene rollout, ruleset transitions, and isolated off-repo advisory PR reviewer. Contributors should start with [`CONTRIBUTING.md`](../../CONTRIBUTING.md) and [`docs/pr-workflow.md`](../pr-workflow.md).

Obey every hard rule in [`docs/agents/handover.md`](handover.md) §2: never launch a visible Fiji/ImageJ window, never modify the local Fiji reference installation or ImageJ preferences, never commit or touch `hel1.tif`, `smFRETAnalyzer-1.0.0-SNAPSHOT.jar`, or `AGENTS.md`, never use `git commit --no-verify`, and never push or merge without explicit owner approval.

---

## 1. Post-Merge Rollout Sequence (Immediately After PR `#695` Merges)

Step 1 (`feat/ai-pr-hygiene-gate`, PR `#695`) deliberately leaves two temporary transitions in place until it lands on `main`:

1. Ruleset `31026794` ("Protect main") still requires the 6 pre-existing matrix status checks because `CI Gate` does not exist on `main` until `#695` merges.
2. `.github/workflows/ci.yml` keeps a one-time bootstrap fallback (`else cp tools/pr_hygiene.py "${base_tool}"`) because `HEAD^1:tools/pr_hygiene.py` is absent while `#695` is open.

Before running the post-merge cleanup (owner-only — the live run mutates GitHub ruleset `31026794`, pushes a branch, and opens a PR):

1. Confirm PR `#695` is **`MERGED`** on GitHub (`gh pr view 695 --repo aseeber/Fijera --json state --jq .state` prints `MERGED`; the script also checks this live and aborts before mutating ruleset `31026794`).
2. Confirm no modified tracked files exist in the local checkout (`git diff --stat` and `git diff --cached --stat` are empty, i.e., `git diff HEAD --stat` is empty — do not wait for bare `git status` to be clean, because `hel1.tif`, `smFRETAnalyzer-1.0.0-SNAPSHOT.jar`, and `AGENTS.md` are permanently untracked per `handover.md` §2.2).
3. Confirm no stale local `ci/remove-pr-hygiene-bootstrap` branch exists.

Then run the local, untracked post-merge cleanup script (`.scratch/ai-pr-review-rollout/run-post-merge-cleanup.ps1`, owner-only) from the repository root in an interactive PowerShell session with authenticated `gh` and `git`:

```powershell
# 1. Dry-run first (verifies PR #695 is MERGED, prints the proposed ruleset payload,
#    and checks whether the bootstrap block exists in local ci.yml without pulling main):
powershell -NoProfile -ExecutionPolicy Bypass `
  -File ".scratch\ai-pr-review-rollout\run-post-merge-cleanup.ps1" -DryRun

# 2. Execute (owner-only) after reviewing dry-run output:
powershell -NoProfile -ExecutionPolicy Bypass `
  -File ".scratch\ai-pr-review-rollout\run-post-merge-cleanup.ps1"
```

What the script performs:

1. **Verifies PR `#695` is `MERGED`** and checks local tracked-tree preconditions before touching live GitHub settings.
2. **Collapses ruleset `31026794` ("Protect main")** via `PUT repos/aseeber/Fijera/rulesets/31026794` to require the single status check **`CI Gate`** pinned to GitHub Actions (`integration_id: 15368`), preserving `conditions`, other rules, and Repository Admin bypass (`actor_id: 5`).
3. **Opens follow-up PR `ci/remove-pr-hygiene-bootstrap`** replacing the temporary `else cp tools/pr_hygiene.py` branch in `.github/workflows/ci.yml` with a strict fail-closed check requiring `HEAD^1:tools/pr_hygiene.py`, running `tests/test_pr_hygiene.py` before committing.

Before merging `ci/remove-pr-hygiene-bootstrap`, flip all rollout references in [`docs/pr-workflow.md`](../pr-workflow.md) to **Live**:

- The top status banner (`Status: ...`)
- The `PR Hygiene` base-branch execution bootstrap note (§2 "How `PR Hygiene` stays tamper-resistant", item 1)
- The ruleset `31026794` row in §4 ("Live GitHub repository settings & rulesets")
- The rollout status table in §5 (Step 1 and Post-merge cleanup rows)
- Plus §1 of this runbook (retire the post-merge transition checklist once live)

Verify after merging `ci/remove-pr-hygiene-bootstrap`:

```powershell
gh api repos/aseeber/Fijera/rulesets/31026794 --jq '.rules[].parameters.required_status_checks // empty'
```

Expected result: a single entry `[{"context":"CI Gate","integration_id":15368}]`.

---

## 2. Phase 2 Off-Repo Isolated Reviewer Policy & Sandbox Canary Gate

The optional manual advisory PR reviewer lives **outside** this repository in the maintainer's private off-repo `antigravity-fleet` toolkit (`review_fijera_pr.py`, `canary_fijera_sandbox.py`, `configure_fijera_github_app.ps1`, `references/ij1-1.54p-java-lines.json`, and `references/fijera-isolation-runbook.md`).

### Hard isolation & security policy

- **Dedicated home & secret store:** Uses a dedicated reviewer home directory and an owner-only GitHub App secret store, refusing to share fleet homes or secret directories with any other project.
- **Ephemeral unauthenticated clones:** Clones PRs into system temp directories over unauthenticated public HTTPS with isolated git config, disabled hooks/fsmonitor/LFS/submodules, and fail-closed refusal of any tree symlink (`120000`), submodule (`160000`), or post-checkout OS symlink.
- **Least-privilege GitHub App only (no personal `gh` token fallback):** Dry-run reads use unauthenticated public GitHub REST; publishing (`--post`) requires `--auth-mode app` authenticated as `fijera-agy-reviewer` (`checks: write`, `pull_requests: write`, `contents: read`, `metadata: read`), failing closed if `contents: write` is ever present.
- **Allowlist-only child environment & no Java source mount:** Strips secret/token/cloud env vars before launching child processes, and validates upstream ImageJ 1.54p prose citations only in the trusted parent process against a precomputed line-count manifest (never mounting Java source to the model).
- **Dedicated OS-level isolation is mandatory for external PRs:** Before running any local LLM review on an untrusted external PR, operate inside a dedicated non-admin OS account with explicit NTFS deny ACLs blocking non-review host paths (Option A) or a disposable VM / Windows Sandbox / container (Option B). Never bypass OS-level isolation for untrusted external PRs on a general-purpose developer workstation.
- **Workspace instruction protection:** Any PR modifying agent instruction or configuration files (`GEMINI.md`, `AGENTS.md`, `CLAUDE.md`, `ANTIGRAVITY.md`, `.agents/`, `.gemini/`, `.claude/`, `.codex/`, `.antigravity/`, `.github/copilot-instructions.md`) skips the LLM stage (`deterministic-only`, requiring manual maintainer review). On all other PRs, those workspace paths are overlaid strictly from `base_sha` before invoking the model.
- **Fail-closed sandbox canary gate (currently pauses ALL local LLM reviews):**
    - The off-repo reviewer verifies a binary-pinned sandbox canary receipt before invoking the LLM for **all** authors — both maintainer PRs and external contributor PRs.
    - Because the currently installed CLI runtime fails the sandbox canary, **all** local LLM review runs are intentionally blocked fail-closed.
    - Moving into an isolated OS account or disposable VM (Option A or B) is mandatory for external PRs, **but does not clear a failing runtime sandbox canary**; do not expect an environment move alone to unblock LLM reviews until a newer runtime passes the sandbox canary.
    - **Unconditional no-bypass rule:** Never disable or bypass the sandbox canary gate — neither on external PRs nor on maintainer PRs. While the LLM stage is blocked fail-closed, rely on `PR Hygiene`, `CI Gate`, manual dry-run deterministic-only / precheck mode where applicable, and human maintainer review until a newer sandbox-passing runtime is verified.

---

## 3. Manual Review & Quarantine Discipline

- **Explicit commit pinning & dry-run first:** Always inspect the PR diff and CI results on GitHub first, pin the full 40-hex head commit SHA (`--pr <N> --expected-sha <40-hex-sha>`), and run a dry-run (zero GitHub writes) before ever considering `--auth-mode app --post`. Inspect the locally generated review markdown and anti-sabotage/citation audit artifacts before publishing.
- **Fail-closed quarantine:** Never quote, copy, or publish output from any run that fails model-pin/schema receipt verification, fails the anti-sabotage/citation audit, or trips the output leak quarantine. Treat symlink/submodule or `FETCH_HEAD` mismatches as potential attacks and review the PR manually; respect canary, OS-isolation, and quota pauses.
- **Private operational reference:** Exact NTFS ACL setup commands, live sandbox canary probe diagnostics, model routing thresholds, full exit-code triage maps, CLI invocations, and local script paths are maintained off-repo in the private `references/fijera-isolation-runbook.md` (and accompanying off-repo reviewer scripts) rather than in this public repository.

---

## 4. Maintainer Triage, Override Labels, Dependabot & Landing Rules

- **External fork CI approval:** Before clicking **Approve and run** on an external contributor's PR, inspect `.github/workflows/**`, `mkdocs.yml`, `pyproject.toml`, `packages/fijera-accel/**`, `tests/conftest.py`, `tools/**`, and `benchmarks/**` for workflow injection or unexpected build-time execution. Remember `PR Hygiene` runs `HEAD^1:tools/pr_hygiene.py` under `python -I`, while `lint`, `test`, `formats-zarr`, `packaging`, `native-accel`, `Docs` (which executes `mkdocs build --strict` against the PR's `mkdocs.yml`), and path-filtered `ij-conformance` (when Layer-A or conformance harness files change) execute PR code or config inside GitHub's untrusted runner with `contents: read` and zero secrets.
- **Applying `hygiene:allow-test-refactor`:** Apply this label only after manually verifying that removed assertions or added skips/xfails are genuine test refactors (never test weakening or masking a real regression). Because `.github/workflows/ci.yml` triggers on `pull_request` (`opened`, `synchronize`, `reopened` — not `labeled`) and GitHub workflow re-runs reuse the original event payload, applying the label takes effect only on the **next push or PR reopen**, and then **persists on every later push** until removed. **Remove `hygiene:allow-test-refactor` before approving any later fork run that you have not re-inspected** (and once the approved refactor is complete).
- **Dependabot PRs (`dependabot[bot]`, e.g., `#694`):** Bot PRs (detected by bot author type or `[bot]` login suffix) are skipped by default by the off-repo reviewer (`skipped_bot_pr_human_required`). Review Dependabot workflow PRs by hand: confirm every updated action stays pinned to a 40-char commit SHA, pay extra attention to publish workflows that hold write/OIDC job permissions (`release.yml`, `containers.yml`, `docs.yml`), verify `CI Gate` (including `PR Hygiene`'s `zizmor==1.26.1 --offline`) passes green, and check for composite-action regressions before merging. **Note:** Dependabot PR `#694` predates `CI Gate`, so after ruleset `31026794` collapses to require `CI Gate`, `#694` will need a rebase (e.g., `@dependabot rebase`) to generate a `CI Gate` check run before merging.
- **Landing & batch-porting attribution:**
    - Prefer direct merge when `CI Gate` is green and no pin reconciliation is needed.
    - When porting an external PR into a batch branch to reconcile pins (`tools/port_barrier.py`, `tools/silent_arms.py`, `tools/samples_survey.py` per [`docs/agents/handover.md`](handover.md) §6), preserve attribution with a `Co-authored-by: Name <email>` trailer (verified via `git log -1 --format='%(trailers:key=Co-authored-by,unfold=true)'`) and post a closing comment on the PR linking the landing commit SHA.
- **Triage queries & labels:** Use `gh pr list` / `gh pr view` per [`docs/agents/issue-tracker.md`](issue-tracker.md) and canonical labels in [`docs/agents/triage-labels.md`](triage-labels.md).
