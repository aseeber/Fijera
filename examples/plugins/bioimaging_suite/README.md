# Fijera Bioimaging GUI Plugin Suite (`bioimaging_suite`)

Optional, cleanroom MITNC-1.0-licensed Layer-B GUI plugin pack exposing Fijera's pure-NumPy bioimaging algorithms under **`Plugins ▸ Fijera Bioimaging`**.

All eight commands use standard ImageJ `GenericDialog` dialogs with underscore-joined macro keys and `macro.get_options()` injection, so they work identically from GUI menu clicks, `IJ.run` / `fijera.api.run`, and `--batch` headlessly with **zero `PySide6` imports**.

## Included Commands

| Menu Command | Plugin Class | Layer-B Module(s) |
| --- | --- | --- |
| `Deconvolution (RL-TV / Wiener)...` | `DeconvolutionPlugin` | `fijera.ext.deconvolution` |
| `Colocalization & Costes...` | `ColocalizationCostesPlugin` | `fijera.ext.colocalization` |
| `3D Segmentation & Morphology...` | `SegmentationMorphology3DPlugin` | `fijera.ext.analysis3d`, `fijera.ext.morphology3d` |
| `LAP Particle Tracking...` | `LAPParticleTrackingPlugin` | `fijera.ext.tracking` |
| `Stain Deconvolution & H-Score...` | `StainDeconvolutionHScorePlugin` | `fijera.ext.pathology` |
| `2D Grid Stitching & Registration...` | `StitchingRegistrationPlugin` | `fijera.ext.registration`, `fijera.ext.stitching` |
| `Trainable Pixel Classifier...` | `TrainablePixelClassifierPlugin` | `fijera.ext.classify` |
| `Declarative Pipeline Runner...` | `PipelineRunnerPlugin` | `fijera.ext.pipeline` |

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/bioimaging_suite` into `<imagej>/plugins/bioimaging_suite`. On startup, `fijera.plugins.install(menus)` parses `pyfiji.config` and installs all 8 commands under **`Plugins ▸ Fijera Bioimaging`**.

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/bioimaging_suite
```

`pyproject.toml` declares `[project.entry-points."fijera.plugins"]` pointing to `fijera_bioimaging_suite:get_plugins`, and `plugin.py` also exports `register_pyfiji_plugin(menus)` for hook-style registration via `fijera.ext.entry_points`.

> Because this pack is optional (ADR 0023), a bare Fijera install adds zero invented menu rows (`invented == 0`).

## Headless / Macro Usage Examples

```python
from fijera import api

# 1. Deconvolution (Richardson-Lucy with TV regularization or Wiener)
api.run(
    "Deconvolution (RL-TV / Wiener)...",
    "method=Richardson-Lucy psf_type=Gaussian psf_size=11 psf_sigma=1.5 "
    "iterations=15 tv_weight=0.001 boundary=reflect",
)

# 2. Colocalization & Costes significance
api.run(
    "Colocalization & Costes...",
    "channel_1=[ch1.tif] channel_2=[ch2.tif] costes_randomizations=20 "
    "psf_radius=3 random_seed=0 show_cytofluorogram",
)

# 3. 3D Segmentation & Morphology
api.run(
    "3D Segmentation & Morphology...",
    "method=[Watershed 3D] threshold=0 connectivity=26 min_distance=2.0 "
    "fill_holes clear_border show_labels",
)

# 4. LAP Particle Tracking
api.run(
    "LAP Particle Tracking...",
    "detector=LoG spot_radius=2.0 quality_threshold=5.0 max_distance=10.0 "
    "max_gap_frames=1 min_track_length=3 subpixel add_overlay",
)

# 5. Stain Deconvolution & H-Score
api.run(
    "Stain Deconvolution & H-Score...",
    "stain_preset=H-DAB white_level=255 non_negative reconstruct_rgb "
    "nuclei_labels=[nuclei.tif] target_stain_index=1",
)

# 6. 2D Grid Stitching & Registration
api.run(
    "2D Grid Stitching & Registration...",
    "mode=[Register Stack] reference=first channel=1 upsample_factor=10",
)
api.run(
    "2D Grid Stitching & Registration...",
    "mode=[Stitch 2D Grid] grid_rows=2 grid_cols=2 overlap_fraction=0.2 "
    "blend_mode=linear compute_overlap tile_titles=[t00.tif,t01.tif,t10.tif,t11.tif]",
)

# 7. Trainable Pixel Classifier
api.run(
    "Trainable Pixel Classifier...",
    "input_image=[sample.tif] label_image=[scribbles.tif] sigmas=1.0,2.0 "
    "features=gaussian,gradient num_trees=20 max_depth=8 output_probabilities",
)

# 8. Declarative Pipeline Runner
api.run(
    "Declarative Pipeline Runner...",
    "pipeline_file=[workflow.yaml] variables=[sigma=1.5] report_json=[report.json]",
)
```
