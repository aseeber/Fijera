# PyFiji Python API, Headless CLI & Ecosystem Guide

`pyfiji.api` provides a zero-copy NumPy bridge, lazy O(1)-RAM virtual stack I/O, calibrated OME-TIFF export, ROI/mask conversion, `ResultsTable` helpers, and synchronous command execution without launching a JVM or requiring a display.

---

## 1. Core `pyfiji.api` Workflows

### Zero-copy NumPy ↔ `ImagePlus` (`to_numpy` / `from_numpy`)

For 8-bit (`uint8`), 16-bit (`uint16`), 32-bit float (`float32`), and packed 24-bit RGB images backed by `ArrayPlanes`, `api.to_numpy(imp)` returns a zero-copy NumPy view:

```python
import numpy as np
from pyfiji import api
from pyfiji.ij1.calibration import Calibration

# Wrap a 2D array, 3D stack (N, H, W), or 5D hyperstack (T, Z, C, H, W)
cal = Calibration()
cal.pixel_width = 0.325
cal.pixel_height = 0.325
cal.set_unit("µm")

raw = np.random.randint(0, 4096, size=(2, 5, 2, 128, 128), dtype=np.uint16)
imp = api.from_numpy(raw, title="nuclei_hyper.tif", calibration=cal, show=True)

# Zero-copy view (default collapses singleton axes; pass hyperstack=True for 5D)
view_5d = api.to_numpy(imp, hyperstack=True)   # shape: (2, 5, 2, 128, 128)
assert np.shares_memory(view_5d, raw)

# RGB images use trailing channel axis (H, W, 3) or (N, H, W, 3)
rgb = np.zeros((64, 64, 3), dtype=np.uint8)
rgb_imp = api.from_numpy(rgb, title="rgb.tif", rgb=True)
rgb_view = api.to_numpy(rgb_imp)               # zero-copy (64, 64, 3) uint8 view
```

Use `copy=True` in `api.to_numpy(imp, copy=True)` when you need an isolated array copy. Other numeric dtypes (`float64`, `int32`, `bool`) passed to `api.from_numpy` are converted cleanly (`float32` for numeric, `uint8` `0`/`255` for boolean masks).

### Lazy Virtual Stacks & OME-TIFF I/O (`open_image`, `save_ome_tiff`)

Open large multi-page TIFF and OME-TIFF stacks in O(1) RAM with `virtual=True`, and write calibrated 2D/3D/5D OME-TIFF files with `save_ome_tiff`:

```python
from pyfiji import api

# Save calibrated 5D hyperstack as Deflate-compressed OME-TIFF
# compression supports None / "uncompressed", "deflate" / "zlib", or "lzw" (with pyfiji[codecs])
api.save_ome_tiff(
    imp,
    "output.ome.tif",
    compression="deflate",
    channel_names=["DAPI", "GFP"],
)

# Open lazily via TiffVirtualStack without loading the full pixel cube
with api.open_image("output.ome.tif", virtual=True) as vimp:
    print(vimp.n_channels, vimp.n_slices, vimp.n_frames, vimp.calibration.unit)
    # Adjust bounded LRU cache size if needed (default is 4 slices)
    vimp.planes.cache_size = 8
    # Read a single 1-based slice lazily (O(1) RAM)
    plane = api.to_numpy(vimp, slice_index=1)
```

For eager loading across TIFF, OME-TIFF, `.npy`/`.npz`, PNG/JPEG/BMP/WebP, or optional vendor formats (`pip install "pyfiji[formats]"` for `.nd2`, `.czi`, `.lif`, `.ome.zarr`), call `api.open_image(path)` with `virtual=False` (the default).

### ROI ↔ Mask & `ResultsTable` ↔ Dicts + Running Commands

```python
from pyfiji import api
from pyfiji.ij1.ij import IJ

imp = api.active_image()
arr = api.to_numpy(imp)

# Run any registered ImageJ or plugin command synchronously with macro options
api.run("Gaussian Blur...", "sigma=1.5", imp=imp)

# Convert a 2D boolean mask to an ImageJ Roi and back
mask = arr > arr.mean()
roi = api.mask_to_roi(mask)
imp.roi = roi
recovered_mask = api.roi_to_mask(imp.roi, arr.shape)

# Convert between ResultsTable and list[dict]
rows = [
    {"Label": imp.title, "Area": float(recovered_mask.sum()), "Mean": float(arr[recovered_mask].mean())}
]
rt = api.dicts_to_results(rows, title="Results", show=True)
parsed_rows = api.results_to_dicts(rt)
```

---

## 2. Running Macros, Scripts & Diagnostics Headlessly

PyFiji provides display-free CLI flags that run without opening Qt windows:

```bash
# Environment, Qt, codec, optional format, and plugin diagnostics
python -m pyfiji --info
python -m pyfiji --info --json

# List discovered directory (pyfiji.config) and pip (entry_points) plugins
python -m pyfiji --list-plugins --ijpath path/to/ij_dir
python -m pyfiji --list-plugins --json

# Run an .ijm macro or .py script headlessly in batch mode
python -m pyfiji --no-prefs --batch path/to/script.ijm "optional_arg"
python -m pyfiji --no-prefs --batch path/to/analysis.py

# Evaluate an inline macro expression or run a single menu command headlessly
python -m pyfiji --no-prefs --batch --eval 'run("Blobs (25K)"); getStatistics(area, mean); print(mean);'
python -m pyfiji --no-prefs --batch --run "Nuclei Segmentation Demo..."

# Launch the GUI and execute a macro/script immediately after startup
python -m pyfiji --open sample.tif --macro path/to/script.ijm
```

`pyfiji --version` prints the installed package version and exits.

---

## 3. Ecosystem Interop (`scikit-image`, `scipy.ndimage`, `napari`)

Because `api.to_numpy` exposes standard NumPy arrays and `api.mask_to_roi` / `api.roi_to_mask` bridge selections, scientific Python libraries work directly on `ImagePlus` objects:

### `scikit-image` & `scipy.ndimage`

```python
import numpy as np
from scipy import ndimage
from skimage import filters, measure, morphology
from pyfiji import api

imp = api.open_image("nuclei.tif")
plane = api.to_numpy(imp)

smoothed = ndimage.gaussian_filter(plane.astype(np.float32), sigma=1.2)
binary = morphology.remove_small_objects(smoothed > filters.threshold_otsu(smoothed), min_size=25)
labels = measure.label(binary)

# Attach each segmented region back onto the ImagePlus as an ImageJ ROI / Overlay
rois = []
for region in measure.regionprops(labels, intensity_image=plane):
    roi = api.mask_to_roi(labels == region.label)
    if roi is not None:
        roi.name = f"Obj_{region.label}"
        rois.append(roi)

imp.set_overlay(rois)
api.dicts_to_results(
    [{"Label": r.name, "Area": float((labels == i).sum())} for i, r in enumerate(rois, 1)],
    show=True,
)
```

### `napari`

```python
import napari
from pyfiji import api

imp = api.open_image("hyperstack.ome.tif")
data = api.to_numpy(imp, hyperstack=True)  # (T, Z, C, H, W)
scale = (imp.calibration.pixel_depth, imp.calibration.pixel_height, imp.calibration.pixel_width)

viewer = napari.Viewer()
viewer.add_image(data, channel_axis=2, name=imp.title, scale=scale)
if imp.roi is not None:
    mask = api.roi_to_mask(imp.roi, (imp.height, imp.width))
    viewer.add_labels(mask.astype("uint16"), name="PyFiji ROI")
napari.run()
```

---

## 4. Authoring & Distributing `pip`-Installable GUI Plugins

PyFiji discovers third-party plugins both from `<imagej dir>/plugins/<Name>/pyfiji.config` directories and from installed Python packages declaring the `[project.entry-points."pyfiji.plugins"]` group (see [Writing a PyFiji plugin](plugins.md)).

### Minimal `pyproject.toml` + Package Layout

```text
my_ome_plugin/
├── pyproject.toml
├── pyfiji.config          # optional: also allows drop-in <imagej>/plugins/ installation
└── my_ome_plugin/
    └── __init__.py
```

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[project]
name = "pyfiji-my-plugin"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["numpy"]

[project.entry-points."pyfiji.plugins"]
my_plugin = "my_ome_plugin:get_plugins"

[tool.setuptools]
packages = ["my_ome_plugin"]
```

`my_ome_plugin/__init__.py`:

```python
from pyfiji import api
from pyfiji.ij1 import macro
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ


class MyCommand:
    def run(self, arg: str = "") -> None:
        injected = False
        if arg and "=" in arg and macro.get_options() is None:
            macro.set_options(arg)
            injected = True
        try:
            gd = GenericDialog("My Command")
            gd.add_numeric_field("Sigma:", 1.5, 1)
            gd.show_dialog()
            if gd.was_canceled:
                return
            sigma = gd.get_next_number()
        finally:
            if injected:
                macro.set_options(None)

        imp = api.active_image()
        if imp is None:
            IJ.error("My Command", "No image open.")
            return
        api.run("Gaussian Blur...", f"sigma={sigma}", imp=imp)


def get_plugins():
    return [
        {
            "menu": "Plugins>My Lab",
            "label": "My Command...",
            "command": MyCommand,
            "arg": "",
        }
    ]
```

Install locally during development with `pip install -e my_ome_plugin` and verify discovery with `python -m pyfiji --list-plugins`.

### Reference Example Plugins in This Repository

Browse the cleanroom MIT-licensed example plugins under [`examples/plugins/`](../examples/plugins/):

- [`examples/plugins/ome_io/`](../examples/plugins/ome_io/README.md) — **Virtual TIFF / OME-TIFF I/O** (`Open Virtual TIFF / OME-TIFF...` and `Save as OME-TIFF...`)
- [`examples/plugins/seg_demo/`](../examples/plugins/seg_demo/README.md) — **Nuclei Segmentation Demo** (Otsu / optional Cellpose or scikit-image segmentation, ROI Manager & `ResultsTable`)
- [`examples/plugins/batch_quant/`](../examples/plugins/batch_quant/README.md) — **Batch Folder Quantifier** (multi-channel folder quantification & CSV export)
- [`examples/plugins/coloc_quant/`](../examples/plugins/coloc_quant/README.md) — **Dual-Channel Colocalization Quantifier** (Pearson's *r*, Manders' M1/M2/tM1/tM2, Li's ICQ, cytofluorogram)
- [`examples/plugins/particle_tracker/`](../examples/plugins/particle_tracker/README.md) — **Simple Particle Tracker** (subpixel Gaussian spot detection, track linking, MSD & `POLYLINE` overlays)
