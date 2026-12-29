# Dual-Channel Colocalization Quantifier (`coloc_quant`)

Cleanroom pure-NumPy bioimaging plugin for Fijera that quantifies dual-channel fluorescence colocalization from two open images or two channels of the active multi-channel / RGB image.

## Metrics Computed

- **Pearson's correlation coefficient (`Pearson_r`):** linear intensity correlation in $[-1, 1]$.
- **Manders' overlap coefficients (`Manders_M1`, `Manders_M2`):** fraction of Channel 1 signal overlapping positive Channel 2 pixels, and vice versa.
- **Thresholded Manders' coefficients (`Manders_tM1`, `Manders_tM2`):** Manders' fractions evaluated above `Otsu` or `Mean` thresholds (equals `M1`/`M2` when `Threshold_method` is `None`).
- **Li's Intensity Correlation Quotient (`Li_ICQ`):** $\frac{\#\{(x_i - \bar{x})(y_i - \bar{y}) > 0\}}{N} - 0.5 \in [-0.5, +0.5]$.
- **Pixel count (`N_pixels`):** number of evaluated pixels (full image or ROI-restricted).
- **Cytofluorogram (optional):** 256×256 `float32` log-scaled (`log1p`) 2D intensity histogram `ImagePlus`.

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/coloc_quant` into `<imagej>/plugins/coloc_quant`. On startup, Fijera reads `pyfiji.config` and installs:

- **Menu path:** `Plugins ▸ Fijera Examples ▸ Colocalization Quantifier...`

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/coloc_quant
```

`pyproject.toml` declares `[project.entry-points."fijera.plugins"]`, which `fijera.ext.entry_points` discovers automatically.

## Usage

### From the GUI

1. Open two single-channel images of matching dimensions, or one multi-channel / RGB image.
2. Click **Plugins ▸ Fijera Examples ▸ Colocalization Quantifier...**.
3. Configure:
   - **Channel_1:** open image title or `Active C1`
   - **Channel_2:** open image title or `Active C2`
   - **Threshold_method:** `None`, `Otsu`, or `Mean`
   - **Use_ROI:** restrict analysis to the active ROI selection
   - **Show_cytofluorogram:** generate a 256×256 log-scaled 2D histogram image

### From a macro, Python script, or `--batch`

```python
from fijera import api

api.run(
    "Colocalization Quantifier...",
    "channel_1=[ch1.tif] channel_2=[ch2.tif] threshold_method=Otsu "
    "use_roi show_cytofluorogram",
)
```
