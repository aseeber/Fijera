# Fijera

**ImageJ 1.x, rewritten in pure Python.**

Fijera (formerly PyFiji) is an independent desktop application and Python library that reimplements [ImageJ 1.x](https://imagej.net/ij/) — the core engine inside Fiji — in pure Python on **PySide6** and **NumPy**, with **no Java, no JVM, no `pyimagej`, no `scyjava`, and no Bio-Formats**.

Alongside the Layer-A ImageJ 1.54p transcription (`fijera.ij1` / `pyfiji.ij1` and the `ij.*` compatibility facade), Fijera provides a cleanroom **42-module Layer-B bioimaging suite** (`fijera.api` / `fijera.ext`) exposing **247 public API symbols**, plus **`fijera.bench_core`** — the shared, display-free grading and conformance runtime behind the 240-macro corpus, 50-script corpus, and versioned [Benchmark Contracts](bench-contracts.md).

> **Status: Alpha (v0.7.0 release candidate).** Fijera is an independent source-available project (`MITNC-1.0`) and is not affiliated with, sponsored by, or endorsed by the ImageJ project (US National Institutes of Health) or the Fiji project. Where an ImageJ 1.x command, option, or branch is not yet ported, Fijera raises `NotTranscribed` naming what is missing instead of guessing — see the [Unbuilt Inventory](unbuilt-inventory.md).

## What You Can Do with Fijera

- **Run `.ijm` macros headlessly without a JVM or display** — `fijera --no-prefs --batch --strict macro.ijm`, process-parallel `--batch-folder --workers N`, `--trace` macro debugging (`api.debug_macro`), and `--doctor` compatibility checks with `--strict` and `--rewrite-bioformats` migration.
- **Run Fiji-style `from ij import ...` Python scripts** — camelCase compatibility facades sharing zero-copy NumPy buffers with the native API, `#@` script parameters + `--set KEY=VALUE`, `fijera --to-python` transpilation, and `--check-plugins` / `--init-plugin` plugin scaffolding.
- **Analyze microscopy data in pure Python (`fijera.api`)** — 247 public exports covering OME-TIFF/OME-Zarr v0.5 (`sharding_indexed`, HCS plates, `list_scenes`, `ZarrVirtualStack`, chunk-aligned lazy `to_dask`/`from_dask`/`to_xarray`/`to_napari_layer`, `npe2` Napari reader/writer plugin, `to_spatialdata`/`from_spatialdata`, O(slab) disk-streaming `apply_tiled(..., out_path=...)`), pyramidal `.svs`/`.qptiff`/`.lsm` and optional `h5py` `.ims`/`.h5` reading, vector SVG publication figures (`build_figure_svg`, `export_figure`), `.roi`/QuPath GeoJSON/Cellpose/OME-NGFF label annotations (`ext.annotations`), single-cell spatial neighborhoods & `to_anndata` (`obsm["spatial"]`) / `from_anndata` (`ext.single_cell`), plate/4PL/Z' assay QC (`ext.assay_qc`), bead PSF & chromatic calibration (`ext.optics`), Jaqaman split/merge tracking & TrackMate XML import, colocalization (`costes_significance`, `li_icq`, `cytofluorogram`), RL-TV/Wiener deconvolution, 3D morphology (`measure_objects_3d`, `surface_area_3d`, `sphericity_3d`), spectral unmixing/FRET/FRAP (`compute_fret_ratio`), 2D/3D grid & stage-position stitching (`order_tiles_grid`, `stitch_grid`, `stitch_stage_positions`, `estimate_shading`, `apply_shift`, `blend_tiles`, calibrated `warp_affine_2d`), 2D/3D cell & nuclear segmentation (`segment_nuclei_3d`, `segment_cytoplasm_3d`, `expand_labels`, `nearest_neighbor_distances`, `clark_evans_index`), optical flow/PIV, SMLM, denoising/EDOF, calcium time-series, pathology stain unmixing, morphometry, pixel/object classifiers, Fourier/wavelets/phasors/TIE, declarative pipelines (`macro_to_pipeline_yaml`, `ProvenanceRecorder.to_pipeline_yaml()`), opt-in GUI bioimaging plugin suite (`ext.bioimaging_plugins`), zero-Qt Jupyter/IPython display (`show_notebook`, `_repr_*_`), and QUAREP-LiMi `record_provenance()` / `ProvenanceRecorder` + citation generation.
- **Deploy anywhere with containers & HPC recipes** — headless/offscreen-Qt Dockerfiles, Apptainer `.def`, split `fijera-headless` conda recipe, and Snakemake/Nextflow/Slurm templates ([HPC & Containers](hpc-containers.md)).
- **Use a Fiji-style desktop GUI** — optional `pip install "fijera[gui]"` adds `PySide6-Essentials` with Light, Dark, and Follow System themes, a syntax-highlighted script Editor with line gutter and find/replace, a theme-aware Command Finder, calibrated/RGB/stack canvas readouts, drag-and-drop hardening, a `Log` window, queued `IJ.error` dialogs, and crash logging.
- **Generate reproducible reports & software citations** — `fijera --cite bibtex|text`, `api.format_citation()`, `api.generate_methods_text()`, `api.record_provenance()`, `api.export_report()`, and HTML QC contact-sheet reports with BIDS sidecars.

## Explore the Documentation

| Page | Purpose |
| --- | --- |
| [Getting Started](getting-started.md) | Installation modes (`pip install fijera`, `[gui]`, `[formats]`, `[lif-gpl]`, `[codecs]`, `[fast]`, `[science]`, `[all]`), first headless macro, Python API quickstart, and GUI launch |
| [Migrating from Fiji](migrating-from-fiji.md) | Replacing Bio-Formats calls, running `.ijm` macros and `ij.*` scripts, using `--doctor`, and knowing what differs |
| [Cookbook](cookbook.md) | Seven runnable, display-free bioimaging workflows under `examples/workflows/` |
| [CLI Reference](cli-reference.md) | Complete reference for `fijera` command-line flags, exit codes, and environment variables |
| [API Reference](api-reference.md) | All 247 `fijera.api.__all__` exports grouped by domain with live signatures and summaries |
| [Python API Guide](python-api.md) | Deep-dive guide to NumPy memory sharing, virtual stacks, OME-Zarr, annotations, single-cell/assay QC, optics, interop, and plugins |
| [Scripting Guide](scripting.md) | Working with `.ijm` macros, `ij.*` scripts, and `fijera.api` together |
| [Plugins](plugins.md) | Authoring `pip`-installable (`fijera.plugins` entry points) and directory (`pyfiji.config`) plugins |
| [HPC & Containers](hpc-containers.md) | Running Fijera headless in Docker, Apptainer, split `fijera-headless` Conda, Snakemake, Nextflow, and Slurm |
| [Validation](validation.md) | Evidence archive, ImageJ 1.54p conformance results, and analytical Layer-B verification |
| [Benchmark Contracts](bench-contracts.md) | Normative v1.0 metric, manifest, and result-report contracts implemented in `fijera.bench_core` |
| [Unbuilt Inventory](unbuilt-inventory.md) | Honest list of deliberate non-goals and remaining `NotTranscribed` surfaces |
| [PR & Review Workflow](pr-workflow.md) | Pull request lifecycle, required `CI Gate` & `PR Hygiene` checks, branch rulesets, and advisory AI review contract |

## Validation

The v0.7.0 release candidate has 247 API exports and 420 Tier-1 CI test files.
There are 399 Python modules under `src/pyfiji`, including 291 under
`src/pyfiji/ij1`. The post-Tiers-1–3 validation snapshot was recorded at
`b2be2dfd`, which listed 421 Tier-1 test files.

- **248/249** graded core IJ1 workflow steps pass (1 deliberate compression-7 refusal `9.35`, 1 network-dependent step `1.0`, 2 ungraded)
- **240/240** in-repo `.ijm` regression macros pass (**14/14** selected macros matched against unmodified headless `ij-1.54p.jar`, and **240/240** pass strict `spec.check()` parity after `macro_to_python` transpilation)
- **50/50** display-free Fiji-style Python scripts pass
- **154/240** patched headless ImageJ 1.54p conformance specs match exactly (`154/161` = `95.65%` comparable; **3/3** canaries, **10/10** core subset `100.0%`, **148/148** portable 3-jar Linux CI specs `100.0%`)
- **21,563/21,563** tests passed with zero warnings at the post-Tiers-1–3 Tier-2 M2 checkpoint

See [Validation](validation.md) for methodology, caveats, and exact provenance, and the [v0.7.0 Release Notes](releases/v0.7.0.md) for the release summary.
