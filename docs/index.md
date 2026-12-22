# Fijera

**ImageJ 1.x, rewritten in pure Python.**

Fijera (formerly PyFiji) is an independent desktop application and Python library that reimplements [ImageJ 1.x](https://imagej.net/ij/) — the core engine inside Fiji — in pure Python on **PySide6** and **NumPy**, with **no Java, no JVM, no `pyimagej`, no `scyjava`, and no Bio-Formats**.

Alongside the Layer-A ImageJ 1.54p transcription (`fijera.ij1` / `pyfiji.ij1` and the `ij.*` compatibility facade), Fijera provides a cleanroom **33-module Layer-B bioimaging suite** (`fijera.api` / `fijera.ext`) exposing **169 public API functions**.

> **Status: Alpha (`v0.6.0`).** Fijera is an independent source-available project (`MITNC-1.0`) and is not affiliated with, sponsored by, or endorsed by the ImageJ project (US National Institutes of Health) or the Fiji project. Where an ImageJ 1.x command, option, or branch is not yet ported, Fijera raises `NotTranscribed` naming what is missing instead of guessing — see the [Unbuilt Inventory](unbuilt-inventory.md).

## What You Can Do with Fijera

- **Run `.ijm` macros headlessly without a JVM or display** — `fijera --no-prefs --batch macro.ijm`, `--batch-folder`, and `--doctor` static compatibility checks.
- **Run Fiji-style `from ij import ...` Python scripts** — camelCase compatibility facades sharing zero-copy NumPy buffers with the native API.
- **Analyze microscopy data in pure Python (`fijera.api`)** — 169 exported functions covering OME-TIFF/OME-Zarr I/O, hyperstacks, colocalization, LAP tracking, RL-TV/Wiener deconvolution, 3D morphology, spectral unmixing/FRET/FRAP, grid stitching, cell segmentation, optical flow/PIV, SMLM, denoising/EDOF, calcium time-series, pathology stain unmixing, morphometry, pixel/object classifiers, Fourier/wavelets/phasors/TIE, declarative pipelines, and QUAREP-LiMi Methods & citation generation.
- **Use a Fiji-style desktop GUI** — optional `pip install "fijera[gui]"` adds `PySide6-Essentials` with Light, Dark, and Follow System themes, a syntax-highlighted script Editor with line gutter and find/replace, a theme-aware Command Finder, calibrated/RGB/stack canvas readouts, drag-and-drop hardening, a `Log` window, queued `IJ.error` dialogs, and crash logging.
- **Generate reproducible reports & software citations** — `fijera --cite bibtex|text`, `api.format_citation()`, `api.generate_methods_text()`, `api.export_report()`, and HTML QC contact-sheet reports with BIDS sidecars.

## Explore the Documentation

| Page | Purpose |
| --- | --- |
| [Getting Started](getting-started.md) | Installation modes (`pip install fijera`, `[gui]`, `[formats]`, `[codecs]`, `[all]`), first headless macro, Python API quickstart, and GUI launch |
| [Migrating from Fiji](migrating-from-fiji.md) | Replacing Bio-Formats calls, running `.ijm` macros and `ij.*` scripts, using `--doctor`, and knowing what differs |
| [Cookbook](cookbook.md) | Seven runnable, display-free bioimaging workflows under `examples/workflows/` |
| [CLI Reference](cli-reference.md) | Complete reference for `fijera` command-line flags, exit codes, and environment variables |
| [API Reference](api-reference.md) | All 169 `fijera.api.__all__` exports grouped by domain with live signatures and summaries |
| [Python API Guide](python-api.md) | Deep-dive guide to NumPy memory sharing, virtual stacks, OME-Zarr, interop, and plugins |
| [Scripting Guide](scripting.md) | Working with `.ijm` macros, `ij.*` scripts, and `fijera.api` together |
| [Plugins](plugins.md) | Authoring `pip`-installable (`fijera.plugins` entry points) and directory (`pyfiji.config`) plugins |
| [Validation](validation.md) | Evidence archive, ImageJ 1.54p conformance results, and analytical Layer-B verification |
| [Unbuilt Inventory](unbuilt-inventory.md) | Honest list of deliberate non-goals and remaining `NotTranscribed` surfaces |

## Frozen `v0.6.0` Validation Snapshot

In the frozen `v0.6.0` validation snapshot (`ce9bf067`):

- **248/249** graded core IJ1 workflow steps pass (1 deliberate compression-7 refusal, 1 network-dependent step, 2 ungraded)
- **240/240** in-repo `.ijm` regression macros pass (**14/14** selected macros matched against unmodified headless `ij-1.54p.jar`)
- **50/50** display-free Fiji-style Python scripts pass
- **153/240** patched headless ImageJ 1.54p conformance specs match exactly (**148/148** portable 3-jar Linux CI specs)
- **33/33** `pyfiji.ext` Layer-B modules covered by zero-Qt contract, benchmark, and degenerate-input suites

See [Validation](validation.md) for methodology, caveats, and exact provenance, and the [v0.6.0 Release Notes](releases/v0.6.0.md) for the release summary.
