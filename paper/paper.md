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
`1.54p`. Each module cites the ImageJ source lines it transcribes, and every
untranscribed path raises an explicit `NotTranscribed` refusal instead of approximating
ImageJ. A survey ratchet keeps invented menu rows at zero.

**Layer B** (`fijera.ext`, `fijera.api`) holds Python-native extensions, among them 3D
morphology, tracking, colocalisation, deconvolution, and OME-Zarr, NIfTI and MRC
input/output. Each is built from published mathematics or by wrapping permissively
licensed Python libraries, never by translating GPL plugin source. Layer B imports
Layer A, never the reverse, and adds no invented menu rows on a bare install. The Qt
interface is an optional extra (`fijera[gui]`), so the base package is display-free.
`fijera.api` is a stable NumPy facade with zero-copy image views.

`fijera.bench_core` is the one grading core shared by every corpus: seeded synthetic
image generators, isolated runtime resets, the `METRIC` output grammar, guards against
solutions that merely pass a macro through to the engine, and validators for versioned
JSON data contracts that pin every reported number to the versions that produced it.

# Validation

Each result is reproducible with the command shown.

| Suite | Result | Command |
| --- | --- | --- |
| 10-workflow acceptance suite | 248/249 (one deliberate refusal) | `python workflows/run.py --out-dir <tmp>` |
| Macro regression corpus | 240/240 | `python benchmarks/macro_corpus.py` |
| Python script corpus | 50/50 | `python benchmarks/python_script_corpus.py` |
| Headless ImageJ fatal-error canaries | 3/3 | `python benchmarks/ij_conformance.py --canaries` |
| Core CI subset | 10/10 exact | `python benchmarks/ij_conformance.py --core-only --canaries --core-subset` |
| Full conformance run | 106/240 exact | `python benchmarks/ij_conformance.py --canaries --full --workers 4 --contract-out <file>` |

The 240 macros were written in this repository, so 240/240 is a regression result, not
independent evidence. Under unmodified headless `ij-1.54p.jar` only 13 of them can be
checked, because most open dialogs or windows that throw in headless Java. The
`ij-conformance` harness lifts that baseline: it patches the unmodified jar in-process
with `ij1-patcher` and `javassist` (all jars SHA-256 pinned), adds six source-cited
headless fixes, and opens no windows. Of 240 specifications, 106 match exactly (58.6% of
the 181 arbitrable), 59 exercise Fijera-only extensions, and 75 remain blocked or
unresolved. Remaining divergences are triage candidates, not confirmed defects.

Differential checking has already fixed real divergences. `open()` on a missing file
had raised `NotTranscribed`; it now reports ImageJ's `File not found` error and aborts
the macro. `run()` with an unknown command had returned silently; it now raises
ImageJ's `Unrecognized command` error, which immediately exposed an invalid command in
the corpus itself. Parity checks also caught `File.open` / `print(f, s)` line-ending
expansion, `File.getParent` edge cases, and five macro-language over-accepts
(`IJ.redirectErrorMessages(false)`, `File.getDefaultDir()`, `Plot.objectCount()`,
`Plot.appendToStack()`, and free `charAt(s, i)`). The harness also documents upstream
`ij1-patcher` headless defects, including a null-pointer exception on the particle
analyzer's null checkbox labels and ignored dialog text/image options.

Layer B has no external oracle; it is checked against closed-form ground truths and
published invariants (`tests/test_layer_b_validation.py`). Image decoders are held to
the JDK's own output by digest (`tests/test_jdk_decoders.py`).

# AI usage disclosure

Fijera is written largely by AI coding agents (Claude Code and Gemini CLI), which
produced most of the transcription, tests, and documentation under human direction;
commit trailers record which agent contributed each change. Trust rests on mechanical
verification rather than on the agents: tests enforce provenance lines and ImageJ
source citations, expected values come from a running ImageJ or from analytical ground
truth rather than from Fijera's own code, and the reference Java engine arbitrates
conformance. The maintainer sets direction and records design decisions.

# Acknowledgements

TODO(owner)

# References
