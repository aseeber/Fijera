# Bioimaging Cookbook

![Four-panel Fijera Layer-B cookbook showcase generated headlessly from examples/workflows/: 5D OME-Zarr channel montage, colocalization composite and cytofluorogram, flatfield-corrected stitched mosaic, and LAP particle tracking trajectories](images/cookbook-showcase.png)

Seven self-contained, display-free Python workflow scripts live under [`examples/workflows/`](https://github.com/aseeber/Fijera/tree/main/examples/workflows) in the repository. Every script synthesizes deterministic offline data, writes its artifacts to `--out-dir`, requires **no Qt window, no JVM, and no external downloads**, and is smoke-tested by `tests/test_examples_cookbook.py`. Regenerate the showcase figure above with `python examples/generate_cookbook_showcase.py`. For running cookbook and batch pipelines inside Docker, Apptainer, Conda, Snakemake, Nextflow, or Slurm, see [Containers, Conda, and HPC Workflows](hpc-containers.md).

Run any script from a git checkout with:

```bash
python examples/workflows/<script_name>.py --out-dir ./out
```

## Workflow Summary

| Script | Domain | Key `fijera.api` / `fijera.ext` Calls | Outputs |
| --- | --- | --- | --- |
| `multichannel_ome_figure_pipeline.py` | 5D hyperstack I/O & figure prep | `from_numpy`, `set_calibration`, `set_channel_display`, `save_ome_zarr`, `save_ome_tiff`, `inspect_metadata`, `project_hyperstack`, `measure_rois`, `line_profile`, `build_channel_montage` | OME-Zarr v0.5 store, OME-TIFF, channel montage PNG with scale bar |
| `batch_folder_roi_quantification.py` | High-throughput folder quantification | `from_numpy`, `save_ome_tiff`, `batch_process`, `measure_rois` | Synthetic FOV OME-TIFFs, aggregated `ResultsTable` CSV, combined ROI CSV |
| `colocalization_costes_qc.py` | Two-channel colocalization & QC | `colocalize`, `costes_threshold`, `coloc_to_results_table`, `cytofluorogram`, `export_qc_report` | CSV, JSON metrics, cytofluorogram/composite PNG, HTML QC report + BIDS sidecar |
| `declarative_pipeline_quarep_report.py` | Declarative pipelines & reproducibility | `save_pipeline`, `load_pipeline`, `validate_pipeline`, `run_pipeline`, `export_report` | Pipeline JSON, dry-run check, HTML QC report with SHA-256 checksums, `pyfiji.quarep-limi/v1` JSON |
| `nuclei_cytoplasm_segmentation_3d.py` | 2D cell & 3D nuclear morphology | `segment_nuclei`, `segment_cytoplasm`, `measure_nuc_cyto_ratio`, `analyze_objects_3d`, `analyze_morphology_3d`, `save_ome_tiff` | 2D/3D CSV tables, 3D OME-TIFF volume, composite RGB PNG |
| `stitching_flatfield_correction.py` | Illumination correction & stitching | `estimate_shading`, `shading_correction`, `stitch_grid`, `save_ome_tiff` | Flatfield preview PNG, stitched mosaic PNG & OME-TIFF, placement CSV, JSON summary |
| `timelapse_tracking_msd.py` | Time-lapse spot tracking & MSD | `detect_spots`, `link_tracks`, `compute_msd`, `export_trackmate_xml`, `export_tracks_csv` | TrackMate XML, tracks CSV, JSON summary, trajectory preview PNG |

---

## 1. Multi-Channel OME-Zarr v0.5 & Figure Pipeline

**File:** [`examples/workflows/multichannel_ome_figure_pipeline.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/multichannel_ome_figure_pipeline.py)

Demonstrates creating a calibrated 5D `TCZYX` fluorescence hyperstack (`T=2, C=3, Z=2, Y=16, X=16`), configuring per-channel LUT display colors and ranges, round-tripping **OME-Zarr v0.5 (`zarr_format=3`)** and **OME-TIFF** with `inspect_metadata`, Z-projecting, quantifying ROIs, sampling calibrated line profiles, and exporting a channel montage PNG with a scale bar.

```bash
python examples/workflows/multichannel_ome_figure_pipeline.py --out-dir ./out/figure
```

## 2. Batch Folder ROI Quantification

**File:** [`examples/workflows/batch_folder_roi_quantification.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/batch_folder_roi_quantification.py)

Generates a 3-image folder of calibrated synthetic 2D `uint16` OME-TIFF fields of view, executes `api.batch_process(..., collect_results=True, results_csv_path=...)` headlessly with aggregated CSV export, and runs `api.measure_rois` across all fields into a combined CSV report.

```bash
python examples/workflows/batch_folder_roi_quantification.py --out-dir ./out/batch
```

## 3. Two-Channel Colocalization with Costes QC

**File:** [`examples/workflows/colocalization_costes_qc.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/colocalization_costes_qc.py)

Builds a deterministic 2-channel 2D fluorescence pair with colocalized puncta inside a cellular foreground mask, runs Pearson's *r*, Manders' M1/M2, Li's ICQ, Costes automatic thresholding, and PSF-block-shuffling Costes significance testing, creates a 2D cytofluorogram, and writes CSV, JSON, composite PNG, and a self-contained HTML QC report with a BIDS sidecar.

```bash
python examples/workflows/colocalization_costes_qc.py --out-dir ./out/coloc
```

## 4. Declarative Pipeline & QUAREP-LiMi Report

**File:** [`examples/workflows/declarative_pipeline_quarep_report.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/declarative_pipeline_quarep_report.py)

Writes a declarative JSON pipeline specification with `${var}` and `${step_id}` bindings, validates it, runs a dry-run plan check, executes headlessly with SHA-256 input/output checksums and an HTML QC report, and exports a QUAREP-LiMi-aligned reproducibility report (`pyfiji.quarep-limi/v1`).

```bash
python examples/workflows/declarative_pipeline_quarep_report.py --out-dir ./out/pipeline
```

## 5. 2D Nuclei/Cytoplasm Segmentation & 3D Morphology

**File:** [`examples/workflows/nuclei_cytoplasm_segmentation_3d.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/nuclei_cytoplasm_segmentation_3d.py)

Creates a synthetic 3-channel cell image (DAPI nuclei, cytoplasmic marker, translocation signal) with two cells exhibiting distinct nuclear-to-cytoplasmic ratios, plus a synthetic 3D nuclear volume with anisotropic spacing. Segments 2D nuclei and cytoplasm, computes translocation ratios, measures 3D objects and morphology, and exports CSV tables, a 3D OME-TIFF volume, and a composite RGB PNG.

```bash
python examples/workflows/nuclei_cytoplasm_segmentation_3d.py --out-dir ./out/seg3d
```

## 6. Flatfield Shading Correction & 2D Grid Stitching

**File:** [`examples/workflows/stitching_flatfield_correction.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/stitching_flatfield_correction.py)

Constructs a synthetic calibrated `2x2` overlapping tile grid with quadratic vignetting and darkfield bias, estimates and removes the shading profile, stitches the corrected tiles using phase-correlation registration and cosine feather blending, and writes an OME-TIFF mosaic, mosaic PNG, flatfield preview PNG, placement CSV, and JSON summary.

```bash
python examples/workflows/stitching_flatfield_correction.py --out-dir ./out/stitch
```

## 7. Time-Lapse Spot Detection, LAP Tracking & MSD

**File:** [`examples/workflows/timelapse_tracking_msd.py`](https://github.com/aseeber/Fijera/blob/main/examples/workflows/timelapse_tracking_msd.py)

Generates a calibrated `(T=10, Y=40, X=40)` `uint16` movie of two particles undergoing directed motion in opposite directions, detects subpixel spots with LoG filtering, links trajectories via optimal linear assignment (LAP), computes physical mean squared displacement (MSD) curves, renders a max-projection trajectory preview PNG, and exports TrackMate XML, CSV, and JSON summary files.

```bash
python examples/workflows/timelapse_tracking_msd.py --out-dir ./out/tracking
```

---

## See Also

- [API Reference](api-reference.md) — signatures for all 241 `fijera.api` exports (including `segment_nuclei_3d`, `segment_cytoplasm_3d`, `order_tiles_grid`, `stitch_stage_positions`, `from_dask`, `from_anndata`, `to_spatialdata`, `from_spatialdata`, `annotations`, `single_cell`, `assay_qc`, `optics`, `display`, `apply_tiled`, `build_figure_svg`, `export_figure`, `record_provenance`, `ProvenanceRecorder`, and `to_dask`)
- [Python API Guide](python-api.md) — memory sharing, virtual stacks, single-cell/assay QC, optics calibration, and ecosystem interop
- [CLI Reference](cli-reference.md) — running process-parallel batch folders (`--workers`), declarative pipelines, `--doctor --rewrite-bioformats`, and `--trace` macro debugging directly from `fijera`
- [HPC & Containers](hpc-containers.md) — Docker, Apptainer, split `fijera-headless` Conda, Snakemake, Nextflow, and Slurm recipes
