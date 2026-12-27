# Fijera benchmark data contracts — schema version `1.0`

This page is the normative specification of the machine-readable interface between
[`fijera`](https://github.com/aseeber/Fijera), `ij-conformance`, `fijera-bench`, and
`fijera-bench-heldout`. The architectural reasoning behind it is in
[ADR 0024](https://github.com/aseeber/Fijera/blob/main/docs/adr/0024-bench-core-and-contracts.md).

Every contract below is versioned together under a single constant:

```python
from fijera.bench_core import CONTRACT_SCHEMA_VERSION  # "1.0"
```

`fijera.bench_core` carries one validator per contract, and each validator is aligned 1:1 with
the rules on this page. Where prose and validator disagree, **the validator is the authority**
and the prose is the bug.

**Version policy.** Any change to a required field, a key grammar, or the outcome taxonomy bumps
`CONTRACT_SCHEMA_VERSION`. Purely additive optional metadata does not, because v1.0 validators
tolerate unknown extra keys (see each contract's forward-compatibility rule).

Keywords MUST, MUST NOT, SHOULD, and MAY are used in their usual specification sense.

---

## Contract 1 — Metric and script-result output grammars

A graded run communicates its measurements to the grader as **text on stdout**. There are two
grammars, for two different runtimes. They are deliberately different and **MUST NOT** be
documented, validated, or implemented as one grammar.

### 1a. IJ macro `METRIC` line grammar (`parse_metrics`)

Emitted from an `.ijm` macro via IJ `print(...)` or `IJ.log(...)`, one measurement per line.

```
^METRIC\s+([A-Za-z0-9_.\-]+)=(.*)$
```

* The line is matched **after** leading and trailing whitespace is stripped, and each emitted
  string is split on newlines first, so a single `print` call MAY carry several `METRIC` lines.
* The literal prefix `METRIC` is case-sensitive and MUST be followed by at least one whitespace
  character.
* **Key:** one or more of `A-Z a-z 0-9 _ . -`. Hyphens are allowed and keys MAY start with a
  digit — this grammar is a log-line convention, not an identifier grammar.
* **Value:** the rest of the line, with leading and trailing whitespace stripped. A value MAY
  contain spaces, `=`, and punctuation. An empty value is syntactically legal.
* Non-matching lines are **ignored**, not errors: macros legitimately print diagnostics
  alongside metrics.

### 1b. Python script `key=value` token grammar (`parse_kv_result`)

Returned as the result string of `Macro_Runner.run_python`. Tokens are scanned out of the
string, not anchored to lines.

```
([A-Za-z_][A-Za-z0-9_.]*)=([^\s]*)
```

* **Key:** must start with a letter or underscore, then letters, digits, `_`, or `.`.
  **No hyphens, no digit-first keys** — this is a Python identifier-shaped grammar.
* **Value:** runs to the next whitespace character. A value therefore **MUST NOT contain
  spaces**; an empty value is syntactically legal.
* Several tokens MAY appear on one line, separated by whitespace. Text around the tokens is
  ignored.

### Shared rules (both grammars)

* **Whitespace.** Keys never contain whitespace. `METRIC` values are stripped of surrounding
  whitespace; `key=value` values are terminated by whitespace and so need no stripping.
  Whitespace around the `=` is **not** permitted in either grammar — `METRIC count = 18` does
  not match and is silently ignored.
* **Numeric formatting.** Values are transported as **strings** and coerced by the grader, never
  by the parser. Emitters MUST write numbers in a locale-independent form: ASCII digits, `.` as
  the decimal separator, optional leading `-`, optional `e`/`E` exponent. No thousands
  separators, no `,` decimal separator, no units suffix, no surrounding quotes. Integers SHOULD
  be emitted without a decimal point. Floating-point values SHOULD carry enough digits to clear
  the declared `compare_tol`; graders compare numerically within tolerance, never as strings.
* **Malformed lines and tokens.** A line that does not match is skipped without error. This is a
  parser rule, not a grading rule: a grader whose required key is absent MUST report `wrong`
  (or `error` if execution itself failed), never silently treat the key as zero or missing-but-OK.
* **Duplicate keys.** The parsers are last-writer-wins. A conforming emitter **MUST NOT emit the
  same key twice with conflicting values**; the v1.0 validators reject a run whose output
  contains a duplicate key with a differing value. A duplicate key with an identical value is
  tolerated (loops that re-print an invariant are legal).
* **Key namespace.** Keys SHOULD be stable across seeds and runs. A key whose *name* encodes a
  measurement (`count_18`) rather than carrying it in the value is non-conforming.

### Examples

Valid `METRIC` lines (1a):

```
METRIC count=18
METRIC mean_area=142.75
METRIC roi.circ-mean=0.81
METRIC 3channel_total=4096
METRIC label=EXP04-B03
METRIC note=two words and an = sign
METRIC empty=
```

Invalid `METRIC` lines (1a) — all silently ignored by `parse_metrics`:

```
metric count=18            # prefix is case-sensitive
METRICcount=18             # no whitespace after the prefix
METRIC count = 18          # whitespace around '='
METRIC count:18            # ':' is not '='
METRIC my key=18           # whitespace inside the key
METRIC count=1,234         # matches, but the value is non-conforming (thousands separator)
```

Valid `key=value` tokens (1b):

```
count=18 mean_area=142.75 ok=1
status=done elapsed=0.0391
module.sub_key=7
```

Invalid or non-matching `key=value` tokens (1b):

```
3channel=4096              # digit-first key: no match
roi-circ=0.81              # hyphen in key: matches only 'circ=0.81'
count = 18                 # whitespace around '=': no match
label=two words            # matches 'label=two', the rest is dropped
```

Intersection example — valid under **both** grammars when the macro prefix is stripped:

```
METRIC mean_area=142.75
```

Key `mean_area` is identifier-shaped (legal in 1b) and within 1a's character set; the value
`142.75` contains no whitespace (legal in 1b) and is locale-independent. Tasks that must be
graded by either runtime (for example a Family B macro→Python translation whose reference and
candidate run in different engines) **MUST** restrict themselves to this intersection:
identifier-shaped keys and whitespace-free values.

---

## Contract 2 — Task template manifest

A **template** is a parameterized task generator, not a task instance. A manifest describes one
template as a JSON object (or the equivalent Python `dict`).

### Required fields

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | string | MUST be exactly `"1.0"`. |
| `template_id` | string | Non-empty. Stable for the life of the template; a semantic change means a **new** `template_id`, never a redefinition. |
| `family` | string | One of `"A"` (natural language → `.ijm`), `"B"` (`.ijm` → Python), `"C"` (debug / repair). |
| `generator` | object | MUST contain a non-empty `name` (string) and a `params` object giving the parameter schema: one entry per parameter, each declaring at least a `type` and its admissible range or choices. |
| `nl_spec` | string | Non-empty. The task statement shown to the solver. MUST be independently phrased and **MUST NOT** be copied from a public corpus `title` or any published solution's comments. |
| `evidence_tier` | string | One of `"imagej-verified"`, `"generator-anchored"`, `"fijera-trusted"`. |
| `release_date` | string | ISO `YYYY-MM-DD`. The date this template's existence became public (for a fresh-held-out template, the date its hash was first published). |
| `source_split` | string | One of `"public-derived"`, `"fresh-heldout"`. |

**`evidence_tier` semantics.** `imagej-verified` — the reference answer is arbitrated by
unmodified ImageJ 1.54p (or Fiji under Xvfb) and agrees with Fijera within tolerance.
`generator-anchored` — the target is recomputed from the generator's own parameters, so the
ground truth is independent of any engine. `fijera-trusted` — Fijera's behaviour *is* the
reference; this tier is self-judged and MUST be reported separately (see Contract 3).

**`source_split` semantics.** `public-derived` templates descend from the published 240-macro or
50-script corpora and are contaminated by construction; they are calibration material.
`fresh-heldout` templates were authored in `fijera-bench-heldout`, never pushed to a public
remote, and frozen before any prompt iteration.

### Optional typed fields

| Field | Type | Rule |
| --- | --- | --- |
| `compare_keys` | array of strings | Each entry non-empty. The metric keys the differential oracle compares. |
| `compare_tol` | number | Strictly `> 0`. Absolute tolerance for numeric comparison of `compare_keys`. |
| `edit_distance_cap` | integer | `>= 0`. Family C only: the maximum edit distance a repair may have from the broken program, rejecting "rewrite it from scratch" solutions. |

If present, each optional field MUST have the declared type; a present-but-wrong-typed field is
a validation error, not an ignorable extra.

### Forward compatibility

Unknown top-level keys are **tolerated** by v1.0 validators and preserved verbatim by tooling
that round-trips a manifest. Additive metadata (provenance notes, difficulty estimates, tags)
therefore does not require a `CONTRACT_SCHEMA_VERSION` bump. Unknown keys MUST NOT be load-bearing
for grading: a v1.0 grader ignores them.

### Example — Family A (natural language → `.ijm`)

```json
{
  "schema_version": "1.0",
  "template_id": "A-blob-count-watershed-001",
  "family": "A",
  "generator": {
    "name": "synth_blobs",
    "params": {
      "n_blobs": {"type": "integer", "min": 8, "max": 40},
      "radius_px": {"type": "number", "min": 4.0, "max": 12.0},
      "noise_sigma": {"type": "number", "min": 0.0, "max": 8.0},
      "touching_pairs": {"type": "integer", "min": 0, "max": 6},
      "seed": {"type": "integer", "min": 0, "max": 2147483647}
    }
  },
  "nl_spec": "The open image shows bright round particles on a dark background; some of them touch. Segment every particle, separate the touching ones, and report the particle count and the mean particle area in square pixels as METRIC count=<n> and METRIC mean_area=<value>.",
  "evidence_tier": "generator-anchored",
  "release_date": "2026-12-11",
  "source_split": "public-derived",
  "compare_keys": ["count", "mean_area"],
  "compare_tol": 0.001
}
```

### Example — Family B (`.ijm` → Python)

```json
{
  "schema_version": "1.0",
  "template_id": "B-disc-grid-translate-014",
  "family": "B",
  "generator": {
    "name": "synth_disc_grid",
    "params": {
      "rows": {"type": "integer", "min": 2, "max": 8},
      "cols": {"type": "integer", "min": 2, "max": 8},
      "disc_radius_px": {"type": "number", "min": 3.0, "max": 10.0},
      "spacing_px": {"type": "integer", "min": 16, "max": 48},
      "seed": {"type": "integer", "min": 0, "max": 2147483647}
    }
  },
  "nl_spec": "Rewrite the supplied IJ1 macro as a Fijera Python script that produces exactly the same measurements. Return the measurements as whitespace-free key=value tokens: count, total_area, mean_circularity.",
  "evidence_tier": "imagej-verified",
  "release_date": "2026-12-11",
  "source_split": "fresh-heldout",
  "compare_keys": ["count", "total_area", "mean_circularity"],
  "compare_tol": 0.0005
}
```

Family B has no stored labels: the reference metrics are obtained by executing the source macro
at grade time, so the oracle updates itself whenever the engine does.

---

## Contract 3 — Result report JSON

One report describes one harness run over one set of templates with one model (or baseline).

### Mandatory pin quintuple

Every report MUST carry these five top-level fields. A report missing any of them, carrying an
empty string for any of them, carrying an `evidence_tier` outside the closed set, or carrying a
non-ISO `release_date`, is **rejected** by the v1.0 validator — it is not repaired, warned about,
or accepted with a note.

| Field | Type | Rule |
| --- | --- | --- |
| `fijera_version` | string | Non-empty. The exact `fijera` version that executed the candidate programs. |
| `harness_version` | string | Non-empty. The exact `fijera-bench` version that rendered prompts and graded. |
| `template_hash` | string | Non-empty. Digest over the manifest set used, so a report names the templates it ran without shipping them. |
| `evidence_tier` | string | `"imagej-verified"`, `"generator-anchored"`, or `"fijera-trusted"` — the tier this report's headline numbers describe. |
| `release_date` | string | ISO `YYYY-MM-DD`. |

A score without its pins is a number detached from the thing that produced it. The quintuple is
the whole reason the report is machine-readable.

### Closed outcome taxonomy (`OUTCOME_KINDS`)

Every row's `outcome` MUST be one of:

`pass`, `wrong`, `refused`, `absent`, `error`, `blocked`, `options-unverified`, `env_error`

| Outcome | Meaning |
| --- | --- |
| `pass` | Executed, and every graded key met its target within tolerance. |
| `wrong` | Executed and produced measurements, but a graded key missed its target. |
| `refused` | The model declined to answer. |
| `absent` | The model produced no extractable program. |
| `error` | The candidate program raised, or produced unparsable output. |
| `blocked` | A precondition for running the task was not satisfied, so nothing was graded. |
| `options-unverified` | The parameter-consumption hooks detected that a dialog or macro option went unread. The nominal result is untrustworthy and MUST NOT be counted as a pass. |
| `env_error` | The candidate output hit a `NotTranscribed` seam or a Fijera bug. |

**`env_error` is scored against the environment, not the model.** A model that reaches a
`NotTranscribed` refusal has found a Fijera limitation; it has not failed the task. `env_error`
is counted symmetrically across all models in a comparison and reported **alongside** the pass
rate, never silently folded into model failure. Every `env_error` SHOULD become a Fijera issue.

**`options-unverified` is an anti-gaming signal.** It comes from the same parameter-consumption
hooks `workflows/run.py` uses: if a command's options were never read, a "correct" metric line
may have been produced without doing the work. The hyphenated spelling is deliberate and matches
`workflows/run.py`.

The eval taxonomy is **not** `workflows/run.py`'s workflow taxonomy: it omits `needs-network` and
`ungraded` (an eval task is always executed) and adds `env_error`. See
[ADR 0024](https://github.com/aseeber/Fijera/blob/main/docs/adr/0024-bench-core-and-contracts.md) §5 — do not "unify" them.

### Per-template `results` array

`results` is an array of row objects, **one row per (template, seed) run**.

Required row fields:

| Field | Type | Rule |
| --- | --- | --- |
| `template_id` | string | Non-empty; MUST match a manifest in the hashed set. |
| `seed` | integer | The generator seed for this instance. |
| `outcome` | string | Member of `OUTCOME_KINDS`. |
| `metrics` | object | Parsed key→value measurements. MAY be empty (for `absent`, `refused`, `blocked`). |

Optional typed row fields: `wall_ms` (number `>= 0`) and `detail` (string). Unknown extra row
keys are tolerated and preserved.

**Why rows, not aggregates.** Multiple seeds of one template are **correlated draws from one
task, not independent specimens**. Reporting only a pass rate makes it impossible to compute an
honest confidence interval. Keeping every row lets consumers compute **template-clustered
bootstrap CIs** (resample templates, then take all of a resampled template's seeds together) and
**paired model comparisons** on matched `(template_id, seed)` pairs. A report that pre-aggregates
away its rows is non-conforming.

### Required dual-tier reporting and self-judging disclosure

Every report MUST carry a `tiers` object reporting the **ImageJ-verified** and
**Fijera-trusted** populations separately — never a single blended headline number — plus
`engine_disagreement_rate`: the measured fraction of comparable runs where Fijera and real
ImageJ disagreed on a declared `compare_key`. That rate is the grader's own error bar.

`self_judging_disclosure` is a required non-empty string stating plainly which portion of the
corpus is graded by the system's own author. It is stated in the report before a reviewer states
it for you.

### Example report

```json
{
  "schema_version": "1.0",
  "fijera_version": "0.6.0",
  "harness_version": "0.1.0",
  "template_hash": "sha256:9f2c1a7d4e0b65338c21aa5f7e4d9b0c6a3f81e27d5b4c90a1e6f3d8b27c5401",
  "evidence_tier": "generator-anchored",
  "release_date": "2026-12-11",
  "model": {"id": "example-model-v1", "decoding": {"temperature": 0.0, "max_tokens": 4096}},
  "tiers": {
    "imagej-verified": {"n_rows": 65, "pass": 41, "pass_rate": 0.6308},
    "fijera-trusted": {"n_rows": 235, "pass": 132, "pass_rate": 0.5617}
  },
  "engine_disagreement_rate": 0.0154,
  "self_judging_disclosure": "235 of 300 graded rows are scored against Fijera's own behaviour by Fijera's author; only the 65 imagej-verified rows are arbitrated by unmodified ImageJ 1.54p.",
  "results": [
    {
      "template_id": "A-blob-count-watershed-001",
      "seed": 17,
      "outcome": "pass",
      "metrics": {"count": "18", "mean_area": "142.75"},
      "wall_ms": 2140.5
    },
    {
      "template_id": "A-blob-count-watershed-001",
      "seed": 18,
      "outcome": "wrong",
      "metrics": {"count": "26", "mean_area": "98.10"},
      "wall_ms": 2088.0,
      "detail": "count 26 outside generator-derived target 18 +/- 1"
    },
    {
      "template_id": "B-disc-grid-translate-014",
      "seed": 4,
      "outcome": "env_error",
      "metrics": {},
      "detail": "NotTranscribed: Analyze>Tools>ROI Manager batch mode path"
    },
    {
      "template_id": "B-disc-grid-translate-014",
      "seed": 5,
      "outcome": "options-unverified",
      "metrics": {"count": "16", "total_area": "1402.0", "mean_circularity": "0.93"},
      "detail": "consumption hook: 'size=' option never read"
    }
  ]
}
```

### Forbidden and rejected shapes

A v1.0 validator rejects a report that:

1. Omits any of the five pin fields, or sets one to `""`.
2. Uses an `evidence_tier` outside `imagej-verified` / `generator-anchored` / `fijera-trusted`.
3. Uses a `release_date` that is not ISO `YYYY-MM-DD` (`"2026-12-1"`, `"12/11/2026"`, `"2026-13-01"`).
4. Carries an `outcome` outside `OUTCOME_KINDS` — including near-misses like `"failed"`,
   `"options_unverified"` (underscore), `"needs-network"`, or `"ungraded"`.
5. Reports a single blended pass rate with no `tiers` breakdown, or omits
   `engine_disagreement_rate` or `self_judging_disclosure`.
6. Pre-aggregates away the `results` rows, or collapses several seeds of one template into one
   row — this destroys template-clustered CIs and paired comparisons.
7. Carries a row with a missing `template_id`/`seed`/`outcome`/`metrics`, a non-integer `seed`, a
   negative `wall_ms`, or a non-string `detail`.
8. Counts an `options-unverified` or `env_error` row inside the pass count.
9. Names a `template_id` that is not in the manifest set covered by `template_hash`.
10. Carries a `schema_version` other than `"1.0"` while claiming to be a v1.0 report.

Unknown *extra* top-level or row keys are **not** in this list: they are tolerated, by design.

## ImageJ conformance outputs

[`ij_conformance.py`](https://github.com/aseeber/Fijera/blob/main/benchmarks/ij_conformance.py) can write a raw report with
`--out` and a v1.0 result report with `--contract-out` from the same sweep.

### Raw report (`--out`)

| Field | Contents |
| --- | --- |
| `n` | Number of selected macro rows. |
| `classification_counts` | Counts keyed by observed classification. An omitted classification has zero rows. |
| `rows` | One row per selected macro, in selection order. |
| `canaries` | Array of canary and probe records, or `null` when `--canaries` was omitted. Each record includes `name`, `must_error`, `pass` and the recorded error and abort evidence. |

A raw row identifies the macro with `id`, `category` and `title`. It records its
`classification`, `fiji_compatible` and `not_arbitrable_fijera_ext` flags, and both
metric dictionaries (`py_metrics` and `ij1_metrics`) with string values. The fields
`n_shared_metrics`, `py_only_metrics`, `ij1_only_metrics`, `n_diff_abs`, `n_diff_rel`
and `diff_detail` describe the comparison. The `ij1_*` fields record JVM timings,
exit status, patch status, skip reason and error evidence. `pyfiji_ms` and
`pyfiji_errors` record Fijera timing and errors. `--keep-log` adds `ij1_stdout_lines`
and `ij1_log`. A canary-only invocation writes just `canaries`. A scan-only invocation
writes the static census.

### Grading and calibration

A match requires clean execution, a valid driver protocol, and identical, nonempty
metric key sets. The harness checks the original lines on both sides for malformed
`METRIC` records and conflicting duplicate values before accepting the parsed metrics.
Identical repeated values are allowed. String metrics must match character for character
after parsing. Nonfinite numbers always diverge, including two NaNs or infinities.

For finite numeric values `p` from Fijera and `i` from ImageJ, the harness computes
the absolute difference `d = abs(p - i)`. The absolute threshold is `0.001`, the
default `MacroSpec.compare_tol`. For differences that exceed it, the harness checks
`d / max(abs(p), abs(i), 1e-12)` against a relative threshold of `0.01` (1%). The
maximum magnitude gives the same scale regardless of engine order. The absolute
threshold covers small differences near zero and the denominator has a positive floor.

- `MATCH_EXACT` means every numeric difference is at or below the absolute threshold,
  with all string metrics equal. The name includes sub-threshold numeric differences.
- `MATCH_CLOSE` means at least one numeric difference exceeds the absolute threshold
  and each such difference is at or below the relative threshold.
- `DIVERGENCE_BUG` covers differences outside both thresholds, unequal strings,
  nonfinite metrics, or an invalid metric set on otherwise clean runs.

For example, numeric values `0.0005` and `0` yield an exact match, `100` and `100.5`
yield a close match, and `100` and `102` diverge, assuming all other metrics match.
Wave 11 and Wave 19 both recorded zero `MATCH_CLOSE` rows with these thresholds
(`abs_tol=0.001`, `rel_tol=0.01`). The grader fails closed: unequal metric key sets or
nonfinite metrics are `DIVERGENCE_BUG`, never a match. The unpatched
`macro_corpus.py --compare-fiji` check uses its own exact and per-spec tolerance
rules. The conformance CLI uses fixed thresholds. The manifest's `--abs-tol` and
`--rel-tol` options record the calibration of the supplied evidence.

### Contract report (`--contract-out`)

The harness validates the result report with `validate_result_report`. It includes
the v1.0 pins, `reference_engine`, `n`, `classification_counts`, `tiers_summary`,
`tiers`, `engine_disagreement_rate`, `self_judging_disclosure` and `results`.
When `--canaries` is present, it also includes a reduced `canaries` array with
`name`, `must_error`, `ij1_side_error`, `aborted_before_metric`, `pass` and `err`.
The CLI hashes the selected spec IDs and macro sources in ID order for `template_hash`.

Each raw `id` becomes a `template_id` with `seed` set to `0`. Fijera metrics become
`metrics`. The row also carries `ij1_metrics`, `classification`, `conformance_outcome`,
`diff_detail`, `ij1_err`, `ij1_ms` and `pyfiji_ms`. The labels map as follows.

| Raw `classification` | Contract `outcome` | `conformance_outcome` |
| --- | --- | --- |
| `MATCH_EXACT`, `MATCH_CLOSE` | `pass` | `pass` |
| `DIVERGENCE_BUG` | `wrong` | `wrong` |
| `NOT_ARBITRABLE_FIJERA_EXT`, `LAYER_B_OR_FIJI_EXT`, `HEADLESS_STILL_BLOCKED` | `blocked` | `skipped` |
| `OTHER_ERROR` | `error` | `timeout` when `ij1_err` contains `TIMEOUT`, otherwise `error` |

`tiers_summary` reports counts and percentages over all `n` rows for
`imagej_verified` (both match classes), `fijera_ext` (Fijera-only rows) and
`blocked_or_other` (the remaining rows). The `tiers.imagej-verified` population is
the sum of both match classes and `DIVERGENCE_BUG`. Its pass rate divides matches by
that comparable population. `engine_disagreement_rate` divides divergences by the
same population. The remaining rows are recorded under `tiers.fijera-trusted` with
zero passes and carry no ImageJ verdict. At Wave 19 the comparable population was
124 rows (117 matches, 7 divergences, `engine_disagreement_rate` 0.0565).

### Diagnostic annotations

[`ij_conformance_diagnostics.py`](https://github.com/aseeber/Fijera/blob/main/benchmarks/ij_conformance_diagnostics.py) reads
the raw report and prints grouped findings. With `--json-out`, it copies the report
and adds a top-level `diagnostics` object. The original rows, classifications,
canaries and denominators are preserved.

- `diagnostics.cases` holds one case per `OTHER_ERROR` or `DIVERGENCE_BUG` row in raw
  report order. Each case has `id`, its original `classification`, a `status`, copied
  `evidence` fields and `findings`. Each finding has a `bucket`, `source` and
  `explanation`. A case with more than one bucket has `status` set to `mixed`.
  `unclassified` marks evidence outside known signatures and `missing_evidence`
  marks cases without enough evidence to assign a cause.
- `diagnostics.summary` provides a `count` and `groups` keyed by each of the two raw
  classifications. The classification count includes each case once. Each bucket
  within `groups` records its own `count` and `case_ids`, so a case can contribute to
  several bucket counts.

## Reproducibility manifest

[`reproduce_validation.py`](https://github.com/aseeber/Fijera/blob/main/benchmarks/reproduce_validation.py) validates seven
saved public JSON reports offline. It checks row identities and aggregates, applies
`validate_result_report` to the contract reports, and checks that raw conformance
IDs and mapped outcomes agree with the conformance contract. The manifest describes
the evidence inputs, including the SHA-256 of each file's original bytes.

| Field | Contents |
| --- | --- |
| `schema_version` | Manifest format version, currently `"1.0"`. |
| `source_sha` | Lowercase full hexadecimal Git commit SHA of the evidence source. |
| `classpath_profile` | Name of the ImageJ classpath used for conformance, such as `local-fiji-548-jars`. |
| `macro_template_hash` | `template_hash` copied from the conformance contract. |
| `numeric_tolerances` | Finite, nonnegative `absolute` and `relative` values supplied by the caller or taken from the harness defaults. |
| `artifacts` | Summaries keyed by `workflows`, `macros`, `scripts`, `api`, `conformance_raw`, `conformance_contract` and `ci_audit`. Every entry has `sha256`. |

The workflow, corpus and conformance summaries carry `total`, `counts` and `skips`.
Workflow evidence includes `evidence_date`. The macro summary includes `fiji_compare`
when comparison rows were supplied. Scripts and API record `display_free`. The API
summary also has `suite`, `total` and `skips`. The conformance summaries include
`canaries`, and the contract summary carries the pin quintuple. `ci_audit` records
audit-level pins, `ok`, gate totals and nested results for the public reference,
stressors and cheater controls. See the [reproduction commands](https://github.com/aseeber/Fijera/blob/main/benchmarks/README.md#build-the-reproducibility-manifest).
