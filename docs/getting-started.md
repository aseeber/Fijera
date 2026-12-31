# Getting Started

Fijera requires **Python 3.10 or newer** and runs on Windows, macOS, and Linux.

## Installation Options

Choose the smallest install that matches your workflow:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1

pip install fijera                 # headless library + CLI (no Qt, no display)
pip install "fijera[gui]"          # adds PySide6-Essentials for the desktop app
pip install "fijera[formats]"      # Nikon .nd2, Zeiss .czi, Leica .lif readers (+ zarr interop)
pip install "fijera[codecs]"       # imagecodecs for writing LZW-compressed TIFF
pip install "fijera[fast]"         # optional scipy acceleration + LZW TIFF codecs
pip install "fijera[science]"      # scipy, dask, xarray, pandas, anndata, h5py (.ims/.h5)
pip install "fijera[all]"          # gui + fast (scipy + codecs) + formats together
```

Local OME-NGFF / OME-Zarr reading and writing (v0.4 / Zarr v2 and v0.5 / Zarr v3) are
**built into the base install**. Fijera also tries its built-in pure-Python
reader first for HTTP(S) OME-Zarr stores. Reading Zstd-compressed chunks requires
a Zstd backend such as `zstandard` or `imagecodecs` on Python versions without
standard-library Zstd. The fallback for remote stores that need extra codecs
uses `zarr` (included in `fijera[formats]`) and `fsspec`. Cloud URLs also use that
fallback and require a driver (`s3fs` for `s3://` or `gcsfs` for `gs://`).

To install directly from GitHub before a PyPI publish:

```bash
pip install "fijera[codecs,formats] @ git+https://github.com/aseeber/Fijera.git"
```

### Verify Your Installation

Check environment diagnostics, installed codecs/readers, theme configuration, and crash-log path without touching a display:

```bash
fijera --version
fijera --info
fijera --info --json
```

### Standalone Desktop Bundles

Prebuilt Windows, macOS, and Linux one-folder bundles are attached to [GitHub Releases](https://github.com/aseeber/Fijera/releases/latest). Unpack the archive and run `fijera` (`fijera.exe` on Windows). Qt shared libraries remain replaceable dynamically under LGPLv3.

## Quickstart 1: Headless `.ijm` Macro

Run a macro snippet on a server, container, or CI runner with no display and no JVM:

```bash
fijera --no-prefs --batch --eval 'run("Blobs (25K)"); getStatistics(area, mean); print(mean);'
```

`Blobs (25K)` may download a sample image if it is missing from the local cache. To measure a built-in synthetic image offline, use the Python API.

```python
from fijera import api

imp = api.sample_image("blobs")
print(api.to_numpy(imp).mean())
```

To check an existing `.ijm` file for unported commands or missing optional readers *before* running it:

```bash
fijera --doctor segment_nuclei.ijm --strict
```

Run a macro across a whole folder of images and aggregate `ResultsTable` rows into a single CSV:

```bash
fijera --batch-folder ./raw \
       --macro segment_nuclei.ijm \
       --pattern "*.ome.tif,*.tif" \
       --out-dir ./out \
       --results-csv ./out/results.csv \
       --resume \
       --json
```

See the [CLI Reference](cli-reference.md) for every flag and exit code.

## Quickstart 2: Native Python API (`fijera.api`)

Wrap a NumPy array with physical calibration, save it as a compressed OME-TIFF, and reopen the stack with a bounded cache for decoded pixels.

```python
import numpy as np
from fijera import api

pixels = np.arange(24, dtype=np.uint16).reshape(2, 3, 4)  # (Z, Y, X)
imp = api.from_numpy(pixels, title="calibrated_stack")
api.set_calibration(imp, pixel_width=0.25, pixel_height=0.5, pixel_depth=1.5, unit="µm")

path = api.save_ome_tiff(imp, "calibrated.ome.tif", compression="deflate")

with api.open_image(path, virtual=True) as reopened:
    plane = api.to_numpy(reopened, slice_index=1)  # 1-based plane index
    cal = api.get_calibration(reopened)
    print(cal["axes"], cal["scale"], cal["unit"], plane.shape)
```

For multi-channel hyperstacks, OME-Zarr pyramids, colocalization, tracking, deconvolution, and more, explore the [Cookbook](cookbook.md), the [Python API Guide](python-api.md), and the complete [API Reference](api-reference.md).

## Quickstart 3: Desktop App (`fijera[gui]`)

With `fijera[gui]` or `fijera[all]` installed:

```bash
fijera                            # empty main window, matching ImageJ 1.x startup
fijera --demo                     # open a synthetic 2048x2048 16-bit image with sample ROI
fijera --open sample.ome.tif      # open an image on startup
fijera --theme dark               # light | dark | system (or set FIJERA_THEME)
```

Press **`Alt+Shift+T`**, or right-click the menu bar or status bar, to switch between Light, Dark, and Follow System themes live.

In interactive desktop sessions:

- `IJ.log(...)` output routes to a theme-aware `Log` window.
- `IJ.error(...)` messages appear in a queued dialog.
- Uncaught exceptions are written to `~/Fijera/crash.log` (override with `FIJERA_CRASH_LOG`); native faults go to `crash-native.log` and are surfaced once on next startup in a copyable error dialog.
- The built-in **Script Editor** provides syntax highlighting, a line-number gutter, find/replace, and live theme switching.
- The **Command Finder** provides live theme updates, a clear button, and tooltips.

## Quickstart 4: Reproducibility & Citations

Print a ready-to-paste software citation directly from the CLI:

```bash
fijera --cite bibtex
fijera --cite text
```

Use Python to generate a QUAREP-LiMi-aligned Methods paragraph and a software citation.

```python
from fijera import api

methods = api.generate_methods_text(
    steps=[{"name": "segment_nuclei", "params": {"method": "otsu"}}],
)
print(methods)
print(api.format_citation(style="text"))
```

## Installing from Source (Contributors)

```bash
git clone https://github.com/aseeber/Fijera.git
cd Fijera
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,codecs,formats]"
python -m pytest -q tests/test_api.py tests/test_plugins.py
```

Wheels carry PEP 561 `py.typed` markers for `fijera`, `pyfiji`, and `ij`, and the lean sdist excludes `docs/wayfinder/**/*.png`, so running the full test suite requires a git checkout. See [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md) for the Layer-A/Layer-B cleanroom rules and verification gates.
