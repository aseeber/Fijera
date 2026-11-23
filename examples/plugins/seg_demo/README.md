# Nuclei Segmentation Demo (`seg_demo`)

Flagship reference plugin for PyFiji demonstrating end-to-end 2D nuclei / cell segmentation, editable ROI generation, overlay attachment, and `ResultsTable` measurement using `pyfiji.api`.

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/seg_demo` into `<imagej>/plugins/seg_demo`. On startup, PyFiji reads `pyfiji.config` and installs:

- **Menu path:** `Plugins ▸ PyFiji Examples ▸ Nuclei Segmentation Demo...`

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/seg_demo
```

`pyproject.toml` declares `[project.entry-points."pyfiji.plugins"]`, which `pyfiji.ext.entry_points` discovers automatically.

## Usage

### From the GUI

1. Open an image (e.g. a fluorescence nuclei image).
2. Click **Plugins ▸ PyFiji Examples ▸ Nuclei Segmentation Demo...**.
3. Configure:
   - **Method:** `Otsu (NumPy)`, `Auto (Cellpose if installed)`, or `Auto (scikit-image if installed)`
   - **Min area (px):** minimum object area in pixels (default `25`)
   - **Add ROIs to Manager:** add each segmented object to the PyFiji `RoiManager`
   - **Measure to Results:** populate the system `ResultsTable` with `Area`, `Mean`, `Min`, `Max`, `CentroidX`, and `CentroidY`

### From a macro, Python script, or `--batch`

```python
from pyfiji import api

api.run(
    "Nuclei Segmentation Demo...",
    "method=[Otsu (NumPy)] min_area=20 add_rois measure",
)
```
