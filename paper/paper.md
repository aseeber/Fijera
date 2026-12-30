---
title: 'Fijera: a pure-Python, headless-first transcription of ImageJ 1.x with dual-engine conformance verification'
tags:
  - Python
  - ImageJ
  - Fiji
  - bioimage analysis
  - microscopy
  - image processing
  - conformance testing
authors:
  - name: TODO(owner)
    orcid: TODO(owner)
    affiliation: 1
affiliations:
  - name: TODO(owner)
    index: 1
date: TODO(owner)
bibliography: paper.bib
---

# Summary

Fijera is an independent reimplementation of ImageJ 1.x [@imagej1] in pure Python and
NumPy, with an optional Qt desktop interface. It runs ImageJ macros, ImageJ-style Python
scripts, and menu commands without a Java virtual machine, in notebooks, containers, or
headless continuous integration (CI).
Its core is a line-cited transcription of ImageJ `1.54p`, a separate layer holds
cleanroom Python extensions, and a dual-engine harness runs the same macros under real
ImageJ and Fijera and compares their declared outputs.

# Statement of need

Much bioimage analysis is written as ImageJ macros, often run inside Fiji [@fiji].
Running them in CI, containers, or Python pipelines means installing a JVM and working
around Java's display requirements. A pure-Python reimplementation removes that burden
but risks silent drift, and because ImageJ's macro language has no written
specification, drift can only be caught by running ImageJ itself. Fijera is for researchers and tool builders who want
ImageJ macro semantics as an ordinary Python dependency, with evidence of where it
agrees with ImageJ and where it does not.

# State of the field

ImageJ 1.x [@imagej1] and its distribution Fiji [@fiji] are the reference: the most
complete implementation, with a large plugin ecosystem, but bound to the JVM and, for
many commands, to a display. ImageJ2 and SciJava [@imagej2] rebuild ImageJ for headless
and multidimensional use, keeping ImageJ 1.x compatibility through `ij1-patcher`
[@ij1patcher], which rewrites ImageJ 1.x classes at load time. PyImageJ [@pyimagej] and
`scyjava` [@scyjava] drive a real ImageJ2/Fiji JVM from Python, giving exact Java
behaviour at the cost of a Java installation and a cross-language bridge. napari
[@napari] is a Python n-dimensional viewer, scikit-image [@scikitimage] a library of
image-processing algorithms, and CellProfiler [@cellprofiler] a pipeline-based analysis
application; none runs ImageJ macros. Fijera fills that gap and complements these
tools, deferring to Fiji for Fiji's bundled plugins.

# Software design

Fijera has two layers with a strict one-way import boundary.

**Layer A** (`fijera.ij1`, plus an `ij` compatibility package) transcribes ImageJ
`1.54p`. Each module cites the ImageJ source lines it transcribes. When execution
reaches an unimplemented path, Fijera raises `NotTranscribed`. The package-wide census
identifies 60 refusing definitions (58 in `ij1/`) across 398 modules and 9,990
definitions, including 6 whole-body refusals and 54 branch refusals.

**Layer B** (`fijera.ext`, `fijera.api`) holds 42 cleanroom Python bioimaging and format
modules (247 public `fijera.api` exports), among them 3D segmentation and morphology,
3D skeletonisation, tracking, colocalisation, deconvolution, single-molecule
localisation, spatial-omics and napari bridges, and OME-TIFF, OME-Zarr (v0.4 and sharded
v0.5), NIfTI, MRC, HDF5/Imaris, and vendor slide input/output. Each is built from
published mathematics or by wrapping permissively licensed Python libraries, never by
translating GPL plugin source. Layer B imports Layer A, never the reverse, and adds no
invented menu rows on a bare install. The Qt interface is an optional extra
(`fijera[gui]`), so the base package is display-free. `fijera.api` is a stable NumPy
facade with zero-copy image views.

`fijera.bench_core` generates synthetic images from fixed seeds and resets the runtime
between cases. Macros declare which measurements to compare through `METRIC` records.
Versioned JSON reports preserve the measurements from each engine and identify the
software and harness versions.

# Validation

## Regression and workflow checks

The repository's regression tests measure whether Fijera 0.7.0 meets the project's
own expectations. Agreement with ImageJ requires a separate comparison.

| Check | Passed | Command |
| --- | --- | --- |
| Regression macros | 240/240 | `python benchmarks/macro_corpus.py` |
| Python scripts | 50/50 | `python benchmarks/python_script_corpus.py` |
| Graded workflow steps | 248/249 | `python workflows/run.py --out-dir <tmp>` |

All 240 regression macros also pass strict output parity after macro-to-Python
transpilation. Across ten workflows there were 0 wrong results, 0 errors and 1
deliberate refusal when opening a TIFF file with compression code 7. Of 252 steps, one
required network access and two were ungraded, leaving 249 in the denominator.

## Comparison with headless ImageJ

An isolated run against unpatched, headless `ij-1.54p.jar` tested selected macros
covering tasks such as threshold selection and nonlinear curve fitting. Comparing
their declared measurements yielded 14/14 exact matches, 0 tolerance-only matches
and 0 failures.

To test macros that invoke dialogs or windows, `ij-conformance` patches ImageJ in
memory for headless execution. The harness confirmed that 3/3 fatal-error canaries
aborted before reporting a measurement, including a macro that called an unknown
command; two additional diagnostic probes were also recorded.

Portable CI checks 148 specifications (10 core and 138 extended portable cases, with 4
platform-specific exclusions kept separately) using three SHA-256-pinned jars,
`ij-1.54p`, `ij1-patcher-1.2.6` and `javassist-3.30.2-GA`.
The full local run adds unpinned jars from the local Fiji installation.

In the full patched run, 156/240 macros classified as `MATCH_EXACT` (within tolerance
`1e-3` absolute or relative). Both engines produced comparable measurements for 162
macros—156 matches and 6 divergences (`DIVERGENCE_BUG`)—giving **156/162 (96.3%)**
agreement.
For a JPEG with EXIF orientation 6, for example, Fijera reported a height of 48 pixels
and ImageJ reported 32. A discrepancy alone does not establish which engine is at fault.

Excluding 59 Fijera-only extensions (`NOT_ARBITRABLE_FIJERA_EXT`) sets an upper
limit of 181 potentially comparable macros. Exact matches covered **156/181 (86.2%)**
of this larger set, which includes 19 macros with no comparable results. Headless
execution blocked 1 (`HEADLESS_STILL_BLOCKED`), 5 encountered other errors
(`OTHER_ERROR`) and 13 involved Layer B or Fiji extensions (`LAYER_B_OR_FIJI_EXT`).

The full run uses `python benchmarks/ij_conformance.py --canaries --full --workers 4 --contract-out report.json`.

## Layer B and the Python API

For Layer B, 21 independent analytical suites in `tests/test_layer_b_validation.py`
check results against closed-form solutions, brute-force calculations and mathematical
invariants, alongside zero-Qt contract and degenerate-input suites covering all 42/42
Layer-B modules. For example, rescaling a nonconstant image by a positive factor should
give a Pearson correlation of one with the original image. Separately, 22/22 display-free
API benchmarks completed without skips (`python benchmarks/api_bench.py --suite all`),
supplemented by opt-in extended and scale benchmark suites.

# AI usage disclosure

Fijera is written largely by AI coding agents, which
produced most of the transcription, tests, and documentation under human direction;
commit trailers record which agent contributed each change. Trust rests on mechanical
verification rather than on the agents: tests enforce provenance lines and ImageJ
source citations, expected values come from a running ImageJ or from analytical ground
truth rather than from Fijera's own code, and the reference Java engine arbitrates
conformance. The maintainer sets direction and records design decisions.

# Acknowledgements

TODO(owner)

# References
