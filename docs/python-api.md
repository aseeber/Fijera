# PyFiji Python API, Headless CLI & Ecosystem Guide

`pyfiji.api` provides a zero-copy NumPy bridge, lazy O(1)-RAM virtual stack I/O, calibrated OME-TIFF and cloud-native OME-Zarr export, ROI/label/mask and non-destructive overlay helpers, Napari/`xarray`/`pandas` interop, headless folder batch processing, offline synthetic sample datasets, QUAREP-LiMi-aligned reproducibility reporting, and synchronous command execution without launching a JVM or requiring a display.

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

### Physical Calibration & Channel Metadata (`get_calibration` / `set_calibration`)

Inspect or update spatial/temporal calibration and channel labels on any `ImagePlus` without constructing `Calibration` objects by hand:

```python
from pyfiji import api

api.set_calibration(
    imp,
    pixel_width=0.325,
    pixel_height=0.325,
    pixel_depth=1.5,
    frame_interval=2.5,
    unit="µm",
    time_unit="s",
    channel_names=["DAPI", "GFP"],
)
cal_info = api.get_calibration(imp)
print(cal_info["axes"], cal_info["scale"], cal_info["channel_names"])
```

### Lazy Virtual Stacks, OME-TIFF & Cloud-Native OME-Zarr I/O (`open_image`, `save_ome_tiff`, `save_ome_zarr`)

Open large multi-page TIFF and OME-TIFF stacks in O(1) RAM with `virtual=True`, write calibrated 2D/3D/5D OME-TIFF files with `save_ome_tiff`, and export multi-scale OME-NGFF v0.4 `.ome.zarr` pyramids with `save_ome_zarr` (`pip install "pyfiji[formats]"`):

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

# Export as a cloud-native 3-level OME-NGFF v0.4 pyramid (requires pyfiji[formats])
api.save_ome_zarr(imp, "out.ome.zarr", levels=3)

# Open lazily via TiffVirtualStack without loading the full pixel cube
with api.open_image("output.ome.tif", virtual=True) as vimp:
    print(vimp.n_channels, vimp.n_slices, vimp.n_frames, vimp.calibration.unit)
    # Adjust bounded LRU cache size if needed (default is 4 slices)
    vimp.planes.cache_size = 8
    # Read a single 1-based slice lazily (O(1) RAM)
    plane = api.to_numpy(vimp, slice_index=1)
```

For eager loading across TIFF, OME-TIFF, `.npy`/`.npz`, PNG/JPEG/BMP/WebP, or optional vendor formats (`pip install "pyfiji[formats]"` for `.nd2`, `.czi`, `.lif`, `.ome.zarr`), call `api.open_image(path)` with `virtual=False` (the default).

### ROI ↔ Mask, Labels ↔ ROIs & `ResultsTable` ↔ Dicts + Running Commands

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

# Convert between 2D integer segmentation label maps (0 = background) and Roi lists
rois = api.labels_to_rois(labels, add_to_manager=True)
rasterized_labels = api.rois_to_labels(rois, arr.shape)

# Apply ROIs or a 2D integer label map to imp.overlay non-destructively (no .show() call)
api.show_overlay(imp, labels, color=(0, 255, 128), stroke_width=1.5, clear=True)

# Convert between ResultsTable and list[dict]
rows = [
    {"Label": imp.title, "Area": float(recovered_mask.sum()), "Mean": float(arr[recovered_mask].mean())}
]
rt = api.dicts_to_results(rows, title="Results", show=True)
parsed_rows = api.results_to_dicts(rt)
```

### Offline Sample Datasets (`list_samples` / `sample_image`)

Load deterministic, zero-network synthetic bioimaging datasets alongside programmatic ground truth (`pyfiji.ext.samples.sample_ground_truth`) for tests, tutorials, and benchmarks:

```python
from pyfiji import api
from pyfiji.ext.samples import sample_ground_truth

print(api.list_samples())
# ('blobs', 'nuclei', 'cells_2ch', 'zstack_beads', 'timelapse_spots')

blobs = api.sample_image("blobs", show=True)          # 256x256 8-bit elliptical blobs
nuclei = api.sample_image("nuclei")                   # 256x256 16-bit synthetic nuclei
cells = api.sample_image("cells_2ch")                 # (1, 1, 2, 128, 128) 16-bit DAPI + GFP
beads = api.sample_image("zstack_beads")              # (1, 9, 1, 96, 96) 16-bit PSF beads (peak Z=5)
spots = api.sample_image("timelapse_spots")           # (8, 1, 1, 96, 96) 8-bit migrating/blinking spots

truth = sample_ground_truth("blobs")
print(truth["expected_count"], truth["calibration"])
```

### QUAREP-LiMi Reproducibility Reporting (`session_info` / `export_report`)

Capture environment provenance, dependency versions, `CITATION.cff` metadata, and image calibration/channel/LUT metadata into a deterministic UTF-8 JSON report:

```python
from pyfiji import api
from pyfiji.ext.reproducibility import image_metadata

info = api.session_info()
meta = image_metadata(cells)
report_path = api.export_report(
    "analysis_report.json",
    images=[blobs, cells],
    extra={"workflow": "nuclei_and_coloc", "threshold_method": "Otsu"},
)
```

---

## 2. Running Macros, Scripts, Batch Folders & Diagnostics Headlessly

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

# Batch-process a folder of microscopy files headlessly without Qt
pyfiji --batch-folder ./raw --macro seg.ijm --pattern "*.ome.tif,*.tif" --out-dir ./out --json
pyfiji --no-prefs --batch-folder ./raw --eval 'run("Measure");' --recursive --virtual --fail-fast

# Evaluate an inline macro expression or run a single menu command headlessly
python -m pyfiji --no-prefs --batch --eval 'run("Blobs (25K)"); getStatistics(area, mean); print(mean);'
python -m pyfiji --no-prefs --batch --run "Nuclei Segmentation Demo..."

# Launch the GUI and execute a macro/script immediately after startup
python -m pyfiji --open sample.tif --macro path/to/script.ijm
```

`pyfiji --version` prints the installed package version and exits. You can also invoke the folder batch runner directly from Python via `api.batch_process(...)` (thin facade over `pyfiji.ext.batch.run_batch_folder(...)`):

```python
from pyfiji import api

summary = api.batch_process(
    "./raw",
    eval_code='run("Measure");',
    pattern="*.tif*",
    recursive=True,
    out_dir="./out",
)
print(summary["succeeded"], summary["failed"])
```

---

## 3. Ecosystem Interop (`scikit-image`, `scipy.ndimage`, `napari`, `xarray`, `pandas`)

Because `api.to_numpy` exposes standard NumPy arrays, `api.labels_to_rois` / `api.rois_to_labels` bridge segmentation label images, `api.to_napari_layer` / `api.from_napari_layer` emit zero-dependency Napari layer tuples, `api.to_xarray` / `api.from_xarray` preserve calibrated axes, and `api.to_dataframe` / `api.from_dataframe` convert `ResultsTable` objects to and from `pandas.DataFrame`, scientific Python libraries integrate cleanly with `ImagePlus` objects:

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

# Convert integer labels directly into ImageJ ROIs and attach as an Overlay / RoiManager
rois = api.labels_to_rois(labels, add_to_manager=True)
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
data, layer_kwargs, layer_type = api.to_napari_layer(imp, hyperstack=True)

viewer = napari.Viewer()
viewer.add_image(data, **layer_kwargs)
if imp.roi is not None:
    mask = api.roi_to_mask(imp.roi, (imp.height, imp.width))
    viewer.add_labels(mask.astype("uint16"), name="PyFiji ROI")

# Reconstruct a calibrated ImagePlus from Napari layer data and metadata
roundtrip_imp = api.from_napari_layer(data, layer_kwargs)
napari.run()
```

### `xarray` (optional)

```python
from pyfiji import api

imp = api.open_image("hyperstack.ome.tif")
da = api.to_xarray(imp)                  # DataArray with calibrated T/Z/C/Y/X coords & attrs
restored_imp = api.from_xarray(da)       # reconstructs calibrated ImagePlus
```

### `pandas` (optional)

```python
from pyfiji import api

df = api.to_dataframe()                  # converts active ResultsTable (or pass rt)
rt_back = api.from_dataframe(df, title="Measurements")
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

- [`examples/plugins/ome_io/`](../examples/plugins/ome_io/README.md) — **Virtual TIFF, OME-TIFF & OME-Zarr I/O** (`Open Virtual TIFF / OME-TIFF...`, `Save as OME-TIFF...`, and `Save as OME-Zarr...`)
- [`examples/plugins/seg_demo/`](../examples/plugins/seg_demo/README.md) — **Nuclei Segmentation Demo** (Otsu / optional Cellpose or scikit-image segmentation, ROI Manager & `ResultsTable`)
- [`examples/plugins/batch_quant/`](../examples/plugins/batch_quant/README.md) — **Batch Folder Quantifier** (multi-channel folder quantification & CSV export)
- [`examples/plugins/coloc_quant/`](../examples/plugins/coloc_quant/README.md) — **Dual-Channel Colocalization Quantifier** (Pearson's *r*, Manders' M1/M2/tM1/tM2, Li's ICQ, cytofluorogram)
- [`examples/plugins/particle_tracker/`](../examples/plugins/particle_tracker/README.md) — **Simple Particle Tracker** (subpixel Gaussian spot detection, track linking, MSD & `POLYLINE` overlays)
