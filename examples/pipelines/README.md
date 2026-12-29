# Fijera Declarative Pipeline Templates

Ready-to-run headless YAML pipelines for `fijera --pipeline <file.yaml>` and
`fijera.api.run_pipeline(...)`. Every template uses only Fijera's built-in pure-Python
YAML subset and display-free `fijera.api` / `ext.pipeline` steps (zero Qt, zero JVM).

| Template | Workflow | Overridable `--set` Variables |
| --- | --- | --- |
| [`cell_segmentation_quantification.yaml`](cell_segmentation_quantification.yaml) | Nuclei segmentation, morphometry, JSON report | `input_path`, `report_path` |
| [`timelapse_bleach_tracking.yaml`](timelapse_bleach_tracking.yaml) | Bleach correction, LAP spot tracking, tracks CSV | `input_path`, `tracks_csv` |
| [`3d_nuclei_morphology.yaml`](3d_nuclei_morphology.yaml) | 3D labeling, 3D measurements, OME-Zarr pyramid | `input_path`, `zarr_out`, `report_out` |
| [`shading_deconvolution_qc.yaml`](shading_deconvolution_qc.yaml) | Shading correction, Wiener deconvolution, OME-TIFF | `input_path`, `output_path` |
| [`colocalization_qc.yaml`](colocalization_qc.yaml) | Two-channel colocalization and HTML QC report | `ch1_path`, `ch2_path`, `qc_html` |

## Example CLI invocation

```bash
fijera --pipeline examples/pipelines/cell_segmentation_quantification.yaml \
       --set input_path=nuclei.tif \
       --set report_path=results/nuclei_report.json \
       --json
```
