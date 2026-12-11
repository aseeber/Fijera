---
status: accepted
date: 2026-12-11
deciders: aseeber
supersedes:
superseded-by:
---

# 24. `fijera.bench_core`, the three-repo conformance/eval topology, and the versioned benchmark data contracts

## Context

`benchmarks/macro_corpus.py` grew into the only place in the repo that knows how to grade an
IJ1 macro. One file now mixes five separable jobs:

1. **Deterministic image generators** (`_synth_blobs`, `_synth_disc_grid`) — seeded synthetic
   inputs whose generator parameters are the ground truth.
2. **Headless runtime & isolation** (`ensure_headless_pyfiji`, `reset_pyfiji_state`,
   `isolated_pyfiji_runtime`) — the subprocess/state-reset machinery that makes a macro run
   reproducible across the three CI operating systems.
3. **Metric parsing** (`parse_metrics`) — the `METRIC key=value` line grammar, which exists
   only as a regular expression's behaviour and has never been written down.
4. **The differential oracle** (`compare_with_headless_fiji`) — running the same `.ijm` under
   unmodified ImageJ 1.54p and comparing declared keys within a tolerance.
5. **240 task instances** (`MacroSpec` constructors) — the corpus itself, with each spec's
   `title`, solution `ijm`, and `check` coupled in one public file.

Jobs 1–4 are a *grading machine*. Job 5 is *one consumer of it*. A second consumer already
exists in-repo: `benchmarks/python_script_corpus.py` reaches across to import the isolation
runtime from `macro_corpus`, and `workflows/run.py` carries its own parameter-consumption and
anti-passthrough hooks that are the same mechanism reimplemented a third time.

Two further downstream consumers are now planned, and they are genuinely different animals:

* An **IJ1 conformance suite** — a public, dual-engine executable specification of IJ1 macro
  semantics. Its consumers are ImageJ users and implementers; it wants a slow, stable release
  rhythm and a frozen vocabulary. IJ1 has no written specification, so a suite that two engines
  must agree on *becomes* one.
* An **LLM coding evaluation** — templates, prompt rendering, model adapters, scoring, reports.
  Its consumers are evaluation harnesses and model developers; it wants a fast release rhythm,
  breaking changes, and every published number pinned to the versions that produced it.

Building either by copying the grading machine out of `macro_corpus.py` creates the risks this
ADR exists to foreclose:

* **Copy-and-drift.** Two graders that start identical and diverge silently; a divergence
  between them is indistinguishable from a divergence in the thing being measured.
* **Structural contamination.** The 240 public specs couple each task's `title` to its solution
  macro in a public file. Reseeding a generator changes pixels and targets but *not the macro
  that solves the task*, and the checks are deliberately seed-robust — so an evaluation built on
  the public corpus cannot distinguish capability from memorisation without a never-published
  fresh tier, a retrieval baseline, and a measured public-vs-fresh gap.
* **Regression-band grader slack.** `_check_01` accepts a count of 10–45 on an 18-blob image.
  That is correct for regression-testing a fixed known-good program and permissive against
  free-form wrong ones. Reused unchanged as an evaluation grader, it carries an unmeasured
  upward false-pass bias inside which model-to-model differences are noise.
* **Self-judging without disclosure.** Only 14 of 240 specs are arbitrated by real ImageJ today
  (vanilla headless `ij-1.54p.jar` throws `java.awt.HeadlessException` for 87 of the first 100
  macros, which construct `GenericDialog` / `RoiManager` / `TextWindow`). For the other 226,
  "correct" means "what Fijera does", graded by the engine's own author.

A number is only as good as the thing that last produced it, and a grader is only as good as
the programs it rejects. Both facts argue for one authority, written contracts, and versions
pinned to every reported number.

## Decision

### 1. Grading-core home: `src/pyfiji/bench_core.py`, shipped in the `fijera` wheel

The grading machine is extracted into **`src/pyfiji/bench_core.py`**, exposed publicly as
**`fijera.bench_core`** through `src/fijera/_alias.py`. It ships inside the existing `fijera`
wheel rather than as a separate `fijera-bench-core` distribution: one release surface, one
version number, and no possibility of a `fijera` / `fijera-bench-core` version skew that would
silently change what a published score means.

* **Layer B.** `bench_core` is not ImageJ transcription. Its module docstring opens line 1 with
  `NOT A TRANSCRIPTION — ...` (em dash), satisfying `tests/test_provenance.py` under
  [ADR 0023](0023-layer-b-extensions.md)'s provenance rule.
* **Strict one-way boundary.** `src/pyfiji/ij1/` MUST NEVER import `bench_core`, exactly as it
  must never import `pyfiji.ext` or `pyfiji.api`. `bench_core` imports from `pyfiji.ij1`; the
  reverse is a boundary violation.
* **Display-free.** Importing `bench_core` MUST NOT eagerly import `PySide6`. It runs under
  `python -m pyfiji --batch`, in CI containers, and inside the isolated subprocess runtime,
  none of which have a display.
* **The corpora stay put.** The in-repo 240-macro corpus (`benchmarks/macro_corpus.py`) and the
  50-script corpus (`benchmarks/python_script_corpus.py`) remain Fijera's CI regression gates
  and keep their current hard `wrong == error == absent == 0` gate. They *import from*
  `pyfiji.bench_core` instead of owning the machinery. Downstream repos export from the corpora;
  nothing repurposes the 240 specs in place.

### 2. Three-repo topology (plus the main `fijera` repo)

| Repo | Visibility | Owns | Pins |
| --- | --- | --- | --- |
| **`aseeber/Fijera`** (`fijera`) | public | Engine, `bench_core`, the 240-macro and 50-script regression corpora, CI gates | — |
| **`ij-conformance`** | public | Dual-engine `.ijm` executable conformance spec: macro + declared `compare_keys` + tolerances, run under both `jjs`-headless ImageJ 1.54p and Xvfb Fiji batch mode | `fijera==X` |
| **`fijera-bench`** | public | LLM eval harness, parameterized template generators, public `dev` split, thin Inspect AI adapter, versioned report schema | `fijera==X`, `ij-conformance==Y` |
| **`fijera-bench-heldout`** | **private** | Never-published fresh templates and the frozen `test` split | `fijera==X`, `fijera-bench==Z` |

`ij-conformance` moves slowly and keeps a stable vocabulary; `fijera-bench` moves fast and
expects breaking changes. Splitting them lets each have the release rhythm its consumers need
while both grade through the same `bench_core`.

`fijera-bench-heldout` is private **from birth**: its templates never touch a public remote, its
`test` split is frozen *before* any prompt iteration, and it is released as date-stamped
snapshots reported once per harness version. A held-out tier created after prompt tuning is not
held out.

### 3. Naming, and WPT as doctrine rather than brand

The public names are owned from day one: **`ij-conformance`** and **`fijera-bench`**.

"Web Platform Tests for ImageJ" is kept as **internal design doctrine** — cross-engine
arbitration, executable rather than prose specification, versioned contracts, per-tier
reporting — and as an explanatory analogy in prose. It is not a public brand or tier name.
WPT's authority comes from multiple living engines arbitrating at scale; here one engine belongs
to the grader's author and real ImageJ arbitrates 14/240. The name becomes available only if the
Xvfb tier pushes ImageJ-arbitrated coverage past **>= 1/3 of the corpus**; below ~20% the
differential tier is labelled "ImageJ-verified core" permanently and the tier-naming ambition is
dropped.

Until then the honest sentence is the one every word of which is true today: *an executable,
cross-platform conformance corpus for IJ1 macro semantics, with a dual-engine verified core
(13 macros, 83/83 metrics exact against unmodified ImageJ 1.54p) that has already found two real
semantic divergences.*

### 4. Open source and publication scope

* **Open-source-as-marketing.** Both public repos are open source because trust is the only
  thing this work has to sell, and only public, reproducible, auditable grading creates it.
  There is **no standalone commercialization track**: no paid dataset, no venture narrative, no
  one-off custom eval subcontracting. Any Hugging Face mirror is a discoverability sample
  labelled contaminated-by-construction, never a source of truth.
* **JOSS: yes, post-Wave 3, unconditionally.** A software paper covering Fijera, the conformance
  suite, and the grading harness. It costs days, fits a solo maintainer, yields citability, and
  is the honest outcome in *every* branch of Gate 0 — even a saturated benchmark leaves a
  publishable instrument.
* **NeurIPS / ICML / ICLR Datasets & Benchmarks: strictly gated on Gate 0 measurements.** Go only
  if all of the following land: fresh-template frontier scores in the **20–70%** band, false-pass
  rate **<= 2%** after tightening checks to generator-derived targets, a retrieval baseline and a
  measured public-vs-fresh contamination gap, template-clustered bootstrap confidence intervals,
  and a published dual-engine disagreement error bar. Saturation (>90% on both splits against
  tightened graders) or a false-pass rate that stays high **kills the D&B track without appeal**,
  leaving JOSS. A D&B submission ships template hashes and the fresh-tier protocol — never task
  instances, which it would contaminate on publication.
* **Nature Methods is out of scope.** It judges biological validity; this work deliberately
  refuses biological-validity claims. Synthetic images answer "is the code right", not "is the
  science right".

### 5. Terminology: four different things are called "benchmark"

This repo and its downstream repos use the word for four distinct artifacts. They are not
interchangeable and must never be merged:

| Term | Artifact | Question it answers |
| --- | --- | --- |
| **Timing benchmark** | `benchmarks/api_bench.py` | How fast is this code? |
| **Engine regression corpus** | `benchmarks/macro_corpus.py`, `benchmarks/python_script_corpus.py` | Did a known-good program's behaviour change? |
| **Conformance spec** | `ij-conformance` | Do two independent engines agree on IJ1 semantics? |
| **LLM capability eval** | `fijera-bench` | Can a model write a correct program it has not seen? |

**The two outcome taxonomies are deliberately different.** `fijera.bench_core`'s eval taxonomy
`OUTCOME_KINDS` is `pass`, `wrong`, `refused`, `absent`, `error`, `blocked`,
`options-unverified`, `env_error`. `workflows/run.py` has its own workflow-step taxonomy. The
differences are intentional, and a future edit MUST NOT "unify" them:

* `needs-network` and `ungraded` are **omitted** from `OUTCOME_KINDS`. They describe workflow
  steps a human declined to run; an eval task is always executed.
* `options-unverified` is **preserved** verbatim, hyphen and all, to match `workflows/run.py`.
  It is the anti-gaming signal: parameter-consumption hooks detected that a dialog or macro
  option went unread, so a nominal pass is not trustworthy.
* `env_error` is **added**, and exists only in the eval taxonomy. It names the eval-time engine
  seam — model output that hits a `NotTranscribed` refusal or a Fijera bug.

### 6. Versioned data contracts

Three contracts are written down at `CONTRACT_SCHEMA_VERSION = "1.0"` (defined in
`fijera.bench_core`, with validators in the same module aligned 1:1 with the prose) and
specified in **[`docs/bench-contracts.md`](../bench-contracts.md)**:

1. **Metric and script-result output grammars** — the IJ macro `METRIC` line grammar
   (`parse_metrics`) and the Python-script `key=value` token grammar (`parse_kv_result`), which
   are *not* the same grammar and must not be documented as one.
2. **Task template manifest** — `template_id`, `family`, generator and parameter schema, NL spec
   text, `evidence_tier`, `release_date`, `source_split`.
3. **Result report JSON** — the mandatory pin quintuple, the closed outcome taxonomy, the
   per-template results array that makes template-clustered bootstrap CIs possible, and the
   required dual-tier reporting and self-judging disclosure.

## Consequences

* **One authority, enforced by a deletion test.** `bench_core` is the single implementation of
  isolation, generators, metric parsing, differential driving, and the consumption hooks. The
  invariant: **delete `bench_core` and both in-repo corpora *and* every downstream repo fail to
  import.** No grader helper is copied across repo boundaries; a helper that appears in two
  repos is a bug to be fixed by deletion, not by synchronisation.
* **Every published number is pinned.** No score is reportable without its pin quintuple
  (`fijera_version`, `harness_version`, `template_hash`, `evidence_tier`, `release_date`). A
  score without its pins is a number detached from the thing that produced it, and the report
  validator rejects it rather than trusting prose to carry the provenance.
* **Version-pinning discipline costs coordination.** `ij-conformance` and `fijera-bench` pin
  exact `fijera` versions, so a `bench_core` change is a three-repo release, not a one-repo
  edit. That friction is the point: it is what makes an old report still mean what it said.
* **Contract changes are versioned, not patched.** Any change to a contract's required fields,
  key grammar, or outcome taxonomy bumps `CONTRACT_SCHEMA_VERSION`. v1.0 validators tolerate
  unknown extra metadata keys, so additive metadata never forces a version bump.
* **Two scores, always.** Reports separate the ImageJ-verified tier from the Fijera-trusted tier
  and carry the measured engine-disagreement rate as the grader's own error bar. The
  self-judging disclosure is stated by the maintainer before a reviewer states it for them.
* **`env_error` is scored against the environment.** A model that hits a `NotTranscribed` seam
  has found a Fijera limitation, not failed a task. `env_error` is reported alongside the pass
  rate, symmetrically across models, and is never silently folded into model failure — which
  also makes it a steady supply of real Fijera issues.
* **The regression gates are untouched.** The 240-macro and 50-script corpora keep their
  behaviour, their CI gate, and their role as Fijera's own instrument, whatever Gate 0 decides
  about the eval.

## Considered options

* **Copy the grading machine into `fijera-bench` and leave `macro_corpus.py` alone.** Rejected:
  two graders that drift, with divergence between them indistinguishable from divergence in the
  thing measured. This is the single failure mode the extraction exists to prevent.
* **A separate `fijera-bench-core` distribution from day one.** Rejected: a second version
  number against the engine it grades, with no second consumer that needs independent release
  timing. `fijera.bench_core` can still be split out later if one ever appears.
* **One combined repo for the conformance suite and the eval.** Rejected: their release rhythms
  are opposites. A frozen executable spec and a fast-moving eval harness cannot share a version
  number without one of them lying.
* **Ship "WPT for ImageJ" as the public brand now.** Rejected: borrowed authority at 14/240
  ImageJ-arbitrated coverage. Earn it in proportion to the differential tier, or not at all.
* **Put `bench_core` in `pyfiji.ij1`.** Rejected for the same reason as ADR 0023's extensions:
  it is not a transcription of any ImageJ source, and admitting it would blur the boundary
  between measured ImageJ 1.54p parity and Python-native machinery.
* **Reuse the regression checks unchanged as eval graders.** Rejected: wide acceptance bands are
  right for regression-testing a known-good program and wrong for grading free-form wrong ones.
  Eval graders recompute point targets from generator parameters with justified per-metric
  tolerances.
