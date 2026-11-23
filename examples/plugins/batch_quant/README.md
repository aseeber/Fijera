# Batch Multi-Channel Folder Quantifier (`batch_quant`)

Flagship reference plugin for PyFiji that batch-quantifies folders of scientific images (TIFF, OME-TIFF, `.npy`, `.npz`, `.png`, `.bmp`, `.webp`, etc.) per file and per channel, populates the active `ResultsTable`, and writes a clean summary CSV.

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/batch_quant` into `<imagej>/plugins/batch_quant`. On startup, PyFiji reads `pyfiji.config` and installs:

- **Menu path:** `Plugins ▸ PyFiji Examples ▸ Batch Folder Quantifier...`

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/batch_quant
```

`pyproject.toml` declares `[project.entry-points."pyfiji.plugins"]`, which `pyfiji.ext.entry_points` discovers automatically.

## Usage

### From the GUI

1. Click **Plugins ▸ PyFiji Examples ▸ Batch Folder Quantifier...**.
2. Configure:
   - **Input folder:** folder containing images (`.tif`, `.ome.tif`, `.npy`, `.png`, ...)
   - **Output CSV:** destination path for the summary CSV (defaults to `<Input folder>/batch_quant_results.csv`)
   - **File pattern:** glob or comma-separated globs/substrings (e.g. `*`, `*.tif`, `*.tif,*.npy`)
   - **Auto threshold method:** `Otsu`, `Mean`, `Median`, or `Triangle`

### From a macro, Python script, or `--batch`

```python
from pyfiji import api

api.run(
    "Batch Folder Quantifier...",
    "input_folder=[/path/to/images] output_csv=[/path/to/summary.csv] "
    "file_pattern=* auto_threshold_method=Otsu",
)
```
