<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/aseeber/Fijera/main/docs/images/logo-wordmark-dark.svg">
    <img alt="Fijera" src="https://raw.githubusercontent.com/aseeber/Fijera/main/docs/images/logo-wordmark-light.svg" width="320">
  </picture>
</p>

[![CI](https://github.com/aseeber/Fijera/actions/workflows/ci.yml/badge.svg)](https://github.com/aseeber/Fijera/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/fijera.svg)](https://pypi.org/project/fijera/) [![Website](https://img.shields.io/badge/website-fijera.com-0ea5e9.svg)](https://fijera.com) [![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/aseeber/Fijera/blob/main/LICENSE) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://github.com/aseeber/Fijera/blob/main/pyproject.toml)

**ImageJ, rewritten in Python.** **Fijera** is an independent desktop app and Python library that reimplements [ImageJ 1.x](https://imagej.net/ij/) — the engine inside Fiji — in pure Python, with a GUI that closely matches Fiji's as it looks on Windows. It is built on **PySide6** and **NumPy**: no Java, no JVM, no `pyimagej`, no `scyjava`, no Bio-Formats.

![Fiji's toolbar (top) and Fijera's (bottom), captured and compared pixel by pixel](https://raw.githubusercontent.com/aseeber/Fijera/main/docs/images/toolbar-fiji-vs-fijera.png)

<sub>Fiji 2.14.0's toolbar above Fijera's. The black cell is a gap Fiji's renderer never paints; the full cell-by-cell comparison is in [`docs/wayfinder/toolbar-pyfiji-vs-fiji.png`](https://github.com/aseeber/Fijera/blob/main/docs/wayfinder/toolbar-pyfiji-vs-fiji.png).</sub>

> **Status: alpha (`v0.7.0`).** Fijera implements everyday ImageJ 1.x — opening and saving images, processing, ROIs, measurements and the macro language — alongside a 42-module cleanroom bioimaging suite (`fijera.api` / `fijera.ext`, `247` exports). Commands that are not ported yet raise `NotTranscribed`, naming the ImageJ method they are missing, instead of guessing ([`docs/unbuilt-inventory.md`](https://github.com/aseeber/Fijera/blob/main/docs/unbuilt-inventory.md)). The GUI is matched to Fiji as it looks on Windows; Fijera runs on Windows, macOS and Linux. (`import pyfiji`, the `pyfiji` CLI, and `pyfiji.plugins` remain supported compatibility aliases.) See **[fijera.com](https://fijera.com)** for overview, API catalog, and cookbook examples.

## Why Fijera?

**Run supported `.ijm` macros on a headless server with no JVM and no display.** Fijera's in-repo regression corpus recorded **240/240 passing** in the frozen validation snapshot. The batch engine can run supported commands that use dialogs, the ROI Manager, and results tables without opening windows.

```bash
fijera --no-prefs --batch --strict --eval 'newImage("demo", "8-bit white", 64, 64, 1); getStatistics(area, mean); print(mean);'
```

The macro creates a white image and prints its mean intensity, `255`. See the [Getting Started guide](https://github.com/aseeber/Fijera/blob/main/docs/getting-started.md#quickstart-1-headless-ijm-macro) for Windows PowerShell quoting.

ImageJ is one of the most widely used tools in bioimage analysis, but it runs on Java. Fijera is for people who want ImageJ's behaviour — its menus, dialogs, macro language and image math, verified against measurements from a real Fiji — inside an ordinary Python environment: no JVM to install, and the same operations available on NumPy arrays.

How it relates to tools you may already use:

- **[Fiji](https://fiji.sc/)** is the reference Fijera measures itself against. Use Fiji when you need its bundled plugins (TrackMate, Bio-Formats and the rest) or exact Java behaviour for every command — Fijera does not reimplement those plugins.
- **[pyimagej](https://github.com/imagej/pyimagej)** runs the real ImageJ2/Fiji in a JVM and drives it from Python. Use it when you need Fiji itself from Python and can run Java; Fijera is a reimplementation with no Java at all.
- **[napari](https://napari.org/)** is a Python n-dimensional viewer with its own plugin ecosystem. It does not run ImageJ macros or reproduce ImageJ's menus; Fijera does, and can hand images to napari with `to_napari_layer`. The two are complementary rather than competing — read or process with Fijera, view and annotate in napari:

```python
import napari
from fijera import api

imp = api.open_image("cells.tif")
data, layer_kwargs, layer_type = api.to_napari_layer(imp, hyperstack=True)
napari.Viewer().add_image(data, **layer_kwargs)    # layer_type == "image"
```

- **[scikit-image](https://scikit-image.org/)** is a Python image-processing library. Use it for new pure-Python pipelines; use Fijera when you have existing `.ijm` macros or want ImageJ 1.54p-identical behaviour and numbers on supported operations.

## Known Limitations

- **Alpha.** Interfaces may change between releases.
- **Not every ImageJ 1.x command is ported yet.** Unported commands, options and branches raise `NotTranscribed` naming what is missing; [`docs/unbuilt-inventory.md`](https://github.com/aseeber/Fijera/blob/main/docs/unbuilt-inventory.md) lists them.
- **Fiji's bundled plugins are not included.** Fijera covers ImageJ 1.x itself plus its own cleanroom Python extensions.
- **The look is Fiji on Windows.** The GUI is matched by eye to Fiji 2.14.0 on Windows ([ADR 0001](https://github.com/aseeber/Fijera/blob/main/docs/adr/0001-fidelity-target.md)); on macOS and Linux it draws the same Windows-style widgets inside the operating system's own window frames.
- **Vendor format support.** Install `fijera[formats]` for `.nd2` and `.czi`, opt in to `fijera[lif-gpl]` for Leica `.lif`, or install `fijera[science]` for `.ims` and `.h5` via `h5py`. Local OME-Zarr v0.4 and v0.5, HCS plates, and `.lsm`, `.svs`, and `.qptiff` are supported in the base install. Fijera tries its built-in pure-Python OME-Zarr reader first for HTTP(S) stores. The remote fallback uses optional `zarr` and `fsspec` for extra codecs and for cloud URLs such as `s3://` and `gs://`, which also need the corresponding cloud driver. See the [installation guide](https://github.com/aseeber/Fijera/blob/main/docs/getting-started.md#installation-options) for codec dependencies. Use `api.list_scenes()` and `open_image(..., scene=..., position=..., level=...)` for multi-scene/multi-position and pyramidal containers. Formats such as `.vsi`, `.oir`, `.ndpi`, and `.sld` have no Fijera reader. See [Migrating a Bio-Formats macro](#migrating-a-bio-formats-macro) for supported inputs.
- **Performance differs from Java ImageJ.** [`benchmarks/README.md`](https://github.com/aseeber/Fijera/blob/main/benchmarks/README.md) reports timings for the headless ImageJ 1.54p macro comparison. The `api_bench.py` suites `--suite scale` (large 2D, 3D, and streaming workloads), `--suite hotspots`, and `--suite perf_targets` benchmark Fijera directly. Layer B is pure NumPy with optional lazy `scipy.ndimage` acceleration when `scipy` is installed (`analysis3d`, `morphology3d`, `segmentation`, `denoise`), and no GPU path: large whole-slide or light-sheet volumes benefit from lazy streaming (`virtual=True`, `ZarrVirtualStack`, `to_dask`, `to_xarray(lazy=True)`) or a dedicated accelerated library.
- **Containers & HPC workflows.** Headless and offscreen-Qt Dockerfiles (`packaging/docker/Dockerfile`), an Apptainer `.def` (`packaging/apptainer/fijera.def`), a split `fijera-headless` conda recipe (`packaging/conda-recipe/meta.yaml`), and Snakemake / Nextflow / Slurm templates (`examples/hpc/`) are documented in [`docs/hpc-containers.md`](https://github.com/aseeber/Fijera/blob/main/docs/hpc-containers.md).
- **Layer B is validated analytically, not against Fiji plugins.** The cleanroom `fijera.ext` modules are checked against closed-form ground truths and published invariants ([`docs/validation.md`](https://github.com/aseeber/Fijera/blob/main/docs/validation.md)), not against TrackMate, Coloc 2 or DeconvolutionLab output; they are independent implementations of the same published methods, so numbers will not match those plugins digit for digit.

## Install

Fijera needs Python 3.10 or newer.

**Standalone app** — download the Windows, macOS or Linux build from the [latest release](https://github.com/aseeber/Fijera/releases/latest), unpack it, and run `fijera` (`fijera.exe` on Windows) from the `fijera` folder.

**With pip** from [PyPI](https://pypi.org/project/fijera/):

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install fijera                 # headless library + CLI, no Qt, no display
pip install fijera-accel           # optional C11 native accelerator for 22 ImageJ 1.54p kernels
pip install "fijera[gui]"          # adds PySide6-Essentials for the desktop app
pip install "fijera[formats]"      # .nd2/.czi readers and optional zarr interop
pip install "fijera[lif-gpl]"      # opt in to GPLv3 readlif for Leica .lif
pip install "fijera[codecs]"       # imagecodecs for writing LZW-compressed TIFF
pip install "fijera[fast]"         # scipy acceleration + LZW TIFF codecs
pip install "fijera[science]"      # scipy, dask, xarray, pandas, anndata, h5py (.ims/.h5)
pip install "fijera[all]"          # GUI, scipy acceleration, codecs, and formats together
```

`pip install fijera` is the one to use on a server, in CI or in a container: it installs the
`.ijm` macro engine, the `ij.*` compatibility layer and `fijera.api` with no Qt dependency at
all. Add `[gui]` for the desktop app. Use `fijera --info` for environment, extras, and
codec diagnostics. Use `--strict` with `--doctor` and `--batch` in automation so compatibility findings and macro errors give a failing exit status. Uncaught desktop-app errors are logged to `~/Fijera/crash.log` (`FIJERA_CRASH_LOG` moves it, and `fijera --info` reports the path), so attach that file to a bug report. In an interactive desktop run, `IJ.log(...)` output goes to a `Log` window, and `IJ.error(...)` messages appear in a dialog.

```bash
fijera --info
```

### Optional Native Accelerator (`fijera-accel`)

Core `fijera` is intentionally 100% pure Python (`py3-none-any`), so `pip install fijera` works on every OS, architecture, and future Python version with no C compiler required.

However, several core ImageJ 1.54p algorithms are inherently **sequential** — each pixel depends on neighbors just updated in scan order (watershed / `MaximumFinder`, flood fill, Euclidean Distance Map, binary thinning/skeletonization, sliding-paraboloid background subtraction, rank filters, FHT, bicubic resampling, convolution, ordered histograms, and JPEG scan encoding). NumPy cannot vectorize those sequential passes without changing pixel order or results, while pure Python loops are much slower than Java's JIT.

Installing the optional companion package **`pip install fijera-accel`** solves this cleanly:

- **Native speed with 0-ULP ImageJ 1.54p fidelity:** implements **22 sequential Layer-A kernels across 13 modules** in standard **C11** (the portable 2011 ISO C standard — plain C with zero external C/C++ libraries), compiled with strict IEEE-754 flags (`/fp:precise`, `-ffp-contract=off -fno-fast-math`) and tested byte-for-byte against pure Python in CI.
- **Zero NumPy C-API dependency & GIL-free loops:** reads arrays through Python's PEP 3118 buffer protocol (so NumPy upgrades never break installed wheels) and releases the GIL around compute loops.
- **Automatic fallback & parity toggles:** prebuilt wheels ship on PyPI for Python 3.10–3.13 (Windows x64, macOS arm64, manylinux x86_64); elsewhere it compiles from sdist or Fijera silently falls back to pure Python. Set `FIJERA_NO_ACCEL=1` to disable C11 kernels (`fijera-accel 0.2.0`, `API_VERSION = 2`), or `FIJERA_NO_MACRO_JIT=1` to disable the independent built-in Macro JIT. SciPy fast paths still run when SciPy is installed. Inspect active backends with `fijera --info --json` under `"acceleration"`.

### Diagnostics & Themes

Save a macro as `macro.ijm` or point the command at an existing macro of your own.

```bash
fijera --doctor macro.ijm --strict --json
```

The scanner checks literal `run("command", "options")` and `open("path")` calls without
executing the macro. It flags dynamic calls, unsupported commands and formats, and missing
optional readers. For `.czi`, it checks for an importable `pylibCZIrw.czi` first, then
`czifile`, which is included in `fijera[formats]`.

The desktop app has a Light, Dark and Follow System theme: start it with `fijera --theme light|dark|system` (or set `FIJERA_THEME`). Press `Alt+Shift+T`, or right-click the menu bar or status bar, to switch live. A saved `.fijera.theme` preference in `~/Fijera/Fijera_Prefs.txt` (with one-way read-only fallback from legacy `~/PyFiji/PyFiji_Prefs.txt` on first run) applies when neither the flag nor the variable is set.

To install a specific tag directly from GitHub, replace `<tag>` with a release tag such as `v0.7.0`:

```bash
pip install "fijera[codecs,formats] @ git+https://github.com/aseeber/Fijera.git@<tag>"
```

**From a checkout**, to work on Fijera itself (wheels carry PEP 561 `py.typed` markers, and the lean sdist excludes `docs/wayfinder/**/*.png`, so running the full test suite requires a git checkout rather than the PyPI sdist tarball):

```bash
git clone https://github.com/aseeber/Fijera.git
cd Fijera
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev,codecs,formats]"
```

Optional extras, defined in [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml):

- **`gui`** (`PySide6-Essentials`) — the desktop window; omit it for headless installs
- **`all`** — `gui`, `fast` (`scipy` and `imagecodecs`) plus `codecs` and `formats` together, with no GPLv3 dependencies
- **`codecs`** (`imagecodecs`) — required for LZW TIFF writes and other TIFF compression codecs that depend on `imagecodecs`. Pillow provides the LZW TIFF read fallback in the base install. Uncompressed and Deflate TIFF writes also work in the base install.
- **`fast`** (`scipy`, `imagecodecs`) — optional `scipy.ndimage` acceleration plus LZW TIFF codecs
- **`science`** (`scipy`, `dask[array]`, `xarray`, `pandas`, `anndata`, `h5py`) — scientific Python stack and optional `.ims`/`.h5` HDF5 reading
- **`formats`** (`nd2`, `czifile`, `zarr`) — Nikon `.nd2`, and Zeiss `.czi` microscope readers backed by permissive Python dependencies (plus optional `zarr` package interop; OME-NGFF `.ome.zarr` / `.zarr` read/write and `.lsm`/`.svs`/`.qptiff` are built into the base install)
- **`lif-gpl`** (`readlif`) — opt-in GPLv3 reader for Leica `.lif` files
- **`dev`** (`pytest>=7`, `ruff==0.17.6`, `mypy>=1.11`, `PySide6-Essentials` with the same platform constraints as `gui`) — development and test tools
- **`packaging`** (`pyinstaller`) — build the standalone one-folder app yourself (see [`packaging/README.md`](https://github.com/aseeber/Fijera/blob/main/packaging/README.md))

Core runtime dependencies are `numpy`, `tifffile`, `Pillow`, and `simplejpeg`. The GUI adds LGPLv3 `PySide6-Essentials` (deliberately not the `PySide6` metapackage, which adds ~437 MB of unused add-ons including Chromium — see [ADR 0004](https://github.com/aseeber/Fijera/blob/main/docs/adr/0004-lgpl-compliance.md)).

### Migrating a Bio-Formats macro

Fijera has no Bio-Formats, so `run("Bio-Formats Importer", ...)` refuses with `NotTranscribed`. Vendor files are opened instead by Fijera's Python readers, through ordinary `open()`:

```ijm
// Before, under Fiji:
run("Bio-Formats Importer", "open=/data/sample.nd2 color_mode=Default view=Hyperstack");

// After, under Fijera (pip install "fijera[formats]"):
open("/data/sample.nd2");
```

For an existing UTF-8 macro, rewrite supported literal importer calls in place.

```bash
fijera --doctor macro.ijm --rewrite-bioformats --in-place
```

Calls with unsafe options such as `series_*`, `split_channels`, channel, Z or time
ranges, `crop`, or `use_virtual_stack` cause exit status `1` and leave the macro
file untouched. The same safe rewrite can open `.czi` with `[formats]`, `.lif`
with `[lif-gpl]`, and `.ome.zarr` with the base install. From Python, use
`api.open_image("/data/sample.nd2")` (inspect scenes/positions first with `api.list_scenes(...)` and select with `scene=` or `position=`). Use `virtual=True` for lazy TIFF, OME-TIFF, and `ZarrVirtualStack` planes, or `to_dask()` / `to_xarray(lazy=True)` / `to_napari_layer(lazy=True)` for out-of-core pipelines.

## Quickstart

### 1. Desktop app & headless CLI

With `fijera[gui]` or `fijera[all]` installed, launch the GUI with `fijera` or `python -m fijera`.

```bash
fijera
fijera --demo       # open a synthetic 16-bit image with a sample ROI
```

Startup options:

- `--open FILE` — open an image on startup (TIFF, OME-TIFF, PNG/JPEG/GIF/PGM, `.npy`/`.npz`, or `[formats]` files)
- `--demo` — open a synthetic 2048x2048 16-bit image with a sample ROI
- `--no-prefs` — ignore `IJ_Prefs.txt` / `Fijera_Prefs.txt` and run on ij1's defaults
- `--ijpath DIR` — point Fijera at an ImageJ directory for plugins, macros, preferences, and `IJ.getDirectory("imagej")` (from a checkout, try `--ijpath docs/wayfinder/ij-fixture` with no Fiji installed)

Run ImageJ macros, Python scripts, or commands from the command line:

```bash
fijera --version                                  # print Fijera version and exit
fijera --info [--json]                            # print display-free environment/codec/optional-package/plugin diagnostics
fijera --list-plugins [--json]                    # list discovered directory and entry-point plugins
fijera --check-plugins [--ijpath DIR] [--json]    # validate plugins against registries
fijera --init-plugin my_plugin [--dir .]          # scaffold a co-installable fijera_<name> plugin
fijera --list-steps [--json]                      # list built-in declarative --pipeline step names
fijera --convert IN -o OUT [--scene N] [--level N] [--overwrite] [--json]  # zero-JVM single-file format/pyramid converter
fijera --inspect PATH [--qc-report QC.html] [--json]  # inspect image/OME-Zarr metadata & optional HTML QC report
fijera --doctor MACRO [...] [--rewrite-bioformats] [--strict] [--json]
fijera --to-python MACRO [-o script.py]           # transpile .ijm macro to fijera.api Python
fijera --cite [bibtex|text]                       # print software citation from CITATION.cff and exit
fijera --batch [SCRIPT [ARG]] [--set K=V] [--trace] --strict [--quiet] [--with-bioimaging] [--json]
fijera --batch-folder DIR --macro seg.ijm --pattern "*.ome.tif,*.tif" --out-dir ./out --output-format tiff --workers 4 [--scene N | --all-scenes] --results-csv ./out/results.csv --resume --json
fijera --pipeline workflow.yaml [--set KEY=VAL] [--dry-run] [--methods m.txt] [--quarep-report q.json] [--json]
fijera --macro SCRIPT [ARG]                       # run after GUI startup
fijera --eval CODE                                # evaluate a macro string and print return value
fijera --run COMMAND                              # run a menu command
```

`--eval` and `--run` combine with `--batch` to execute headlessly without opening Qt windows.

### 2. ImageJ-style Python scripting (`ij`, `fijera.ij1` & `pyfiji.ij1`)

Existing Fiji/ImageJ Python scripts work via the `ij` compatibility facade, `fijera.ij1`, or `pyfiji.ij1`:

```python
from ij import IJ

imp = IJ.createImage("demo", "8-bit white", 64, 64, 1)
IJ.run(imp, "Gaussian Blur...", "sigma=2")
```

Run `.py` scripts from **`Plugins > Macros > Run...`**, the built-in **Editor** (`File > Open...` → `Run`), or `fijera --batch --strict script.py`.

### 3. Calibrated headless workflow (`fijera.api`)

This example uses the base install. It wraps a NumPy stack, saves its physical
calibration in OME-TIFF, and reads one plane back lazily. With `virtual=True`, a
fixed-size TIFF LRU plane cache bounds decoded pixel RAM at O(1) in stack depth
for a fixed plane size. The per-plane TIFF image file directory (IFD) and
slice-label metadata tables grow linearly with stack depth. Opening may warm
plane 1. Each later cache miss decodes one plane on demand.

```python
import numpy as np
from fijera import api

pixels = np.arange(24, dtype=np.uint16).reshape(2, 3, 4)  # Z, Y, X
imp = api.from_numpy(pixels, title="Calibrated stack")
api.set_calibration(imp, pixel_width=0.25, pixel_height=0.5, pixel_depth=1.5, unit="µm")
path = api.save_ome_tiff(imp, "calibrated.ome.tif", compression="deflate")

with api.open_image(path, virtual=True) as reopened:
    plane = api.to_numpy(reopened, slice_index=1)  # 1-based plane index
    calibration = api.get_calibration(reopened)
    print(calibration["axes"], calibration["scale"], calibration["unit"])
```

Native `uint8`, `uint16`, and `float32` grayscale arrays can share memory with an
in-memory `ImagePlus`. Dtype conversion, RGB packing, and flattening incompatible
strides allocate new storage. Use `hyperstack=True` to retain the native axis
layout, or `copy=True` for isolated pixels.

See [`docs/python-api.md`](https://github.com/aseeber/Fijera/blob/main/docs/python-api.md) for the full Python API, virtual-stack, OME-Zarr (`save_ome_zarr` built in), `--batch-folder` CLI, and `scikit-image` / `scipy.ndimage` / `napari` / `xarray` interop guide (`to_napari_layer`, `to_xarray`, `labels_to_rois`, `get_calibration`).

### 4. Write & install a `pip` plugin (`entry_points`)

Publish any Python package declaring the `fijera.plugins` (or `pyfiji.plugins`) entry-point group in its `pyproject.toml`:

```toml
[project.entry-points."fijera.plugins"]
my_filter = "my_pkg.plugin:register_pyfiji_plugin"
```

```python
# my_pkg/plugin.py
from fijera import api
from fijera.ij1.ij import IJ


class NormalizeContrast:
    def run(self, arg=""):
        imp = api.active_image()
        if imp is None:
            IJ.error("Normalize", "No active image.")
            return
        arr = api.to_numpy(imp)
        # ... process arr in place or build a new ImagePlus with api.from_numpy(...) ...


def register_pyfiji_plugin():
    return [
        {"menu": "Plugins>MyLab", "label": "Normalize Contrast", "command": NormalizeContrast}
    ]
```

Once `pip install`ed into the same Python environment, `Plugins > MyLab > Normalize Contrast` appears in the Fijera GUI menu bar and works from `IJ.run("Normalize Contrast")` and macros. See [`docs/plugins.md`](https://github.com/aseeber/Fijera/blob/main/docs/plugins.md) for both `entry_points` and `plugins/*/pyfiji.config` contracts, and browse the cleanroom flagship reference plugins under [`examples/plugins/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/):

- [`examples/plugins/bioimaging_suite/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/bioimaging_suite/README.md) — **Fijera Bioimaging Suite** (8 Layer-B `GenericDialog` workflows under `Plugins > Fijera Bioimaging`: RL-TV/Wiener deconvolution, colocalization & Costes, 3D segmentation & morphology, LAP tracking, stain deconvolution & H-score, 2D stitching & registration, trainable pixel classifier, and declarative pipeline runner)
- [`examples/plugins/seg_demo/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/seg_demo/README.md) — **Nuclei Segmentation Demo** (Otsu / optional Cellpose or scikit-image segmentation, ROI Manager & overlay output, `ResultsTable` measurements)
- [`examples/plugins/batch_quant/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/batch_quant/README.md) — **Batch Folder Quantifier** (multi-channel folder quantification across TIFF, OME-TIFF, `.npy`, and Pillow formats with CSV export)
- [`examples/plugins/coloc_quant/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/coloc_quant/README.md) — **Dual-Channel Colocalization Quantifier** (Pearson's *r*, Manders' M1/M2/tM1/tM2, Li's ICQ, and cytofluorogram)
- [`examples/plugins/particle_tracker/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/particle_tracker/README.md) — **Simple Particle Tracker** (subpixel Gaussian spot detection, frame-to-frame linking, MSD, and `POLYLINE` overlays)
- [`examples/plugins/ome_io/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/ome_io/README.md) — **Virtual TIFF / OME-TIFF I/O** (`Open Virtual TIFF / OME-TIFF...` and `Save as OME-TIFF...` GUI & macro commands)

Runnable display-free Python workflow scripts are also provided under `examples/workflows/` (7 scripts covering multi-channel OME-Zarr v0.5 figures, batch folder ROI quantification, Costes colocalization QC, declarative QUAREP-LiMi pipelines, 2D/3D cell segmentation & morphology, flatfield stitching, and time-lapse LAP tracking/MSD — see [`docs/cookbook.md`](https://github.com/aseeber/Fijera/blob/main/docs/cookbook.md)):

![Four-panel Fijera Layer-B cookbook showcase generated headlessly from examples/workflows/: 5D OME-Zarr channel montage, colocalization composite and cytofluorogram, flatfield-corrected stitched mosaic, and LAP particle tracking trajectories](https://raw.githubusercontent.com/aseeber/Fijera/main/docs/images/cookbook-showcase.png)

## How It Works

### Fidelity & positioning

Fijera separates two kinds of parity deliberately:

- **Exact measured IJ1 image math & digests (Layer A):** Image processing, pixel types, calibrations, ROI geometry, measurements, macro evaluation, and supported I/O codecs are transcribed from public-domain ImageJ 1.54p source and verified bit-for-bit or by digest against reference Fiji measurements committed in [`docs/wayfinder/`](https://github.com/aseeber/Fijera/blob/main/docs/wayfinder/).
- **Perceptually matched Windows Qt GUI chrome (`fijera.ui` / `pyfiji.ui`):** Menus, toolbars, dialogs, and image windows are built with `PySide6-Essentials` and matched to Fiji's Windows layout, fonts, and geometry ([ADR 0001](https://github.com/aseeber/Fijera/blob/main/docs/adr/0001-fidelity-target.md), [ADR 0002](https://github.com/aseeber/Fijera/blob/main/docs/adr/0002-gui-toolkit.md)) rather than claiming identical OS window-manager chrome across platforms and themes.

Where an ImageJ 1.x command, option, or branch is not yet transcribed, Fijera raises `NotTranscribed` naming the missing ImageJ method or mechanism rather than silently guessing. See [`docs/unbuilt-inventory.md`](https://github.com/aseeber/Fijera/blob/main/docs/unbuilt-inventory.md).

What has been verified against ImageJ, how, and where the evidence lives is summarised in [`docs/validation.md`](https://github.com/aseeber/Fijera/blob/main/docs/validation.md).

### Two-layer architecture

Fijera keeps its public-domain transcription core strictly separated from permissive-Python extensions (one-way dependency: `pyfiji.ij1` never imports `pyfiji.ext` or `pyfiji.api`):

- **Layer A (`fijera.ij1` / `pyfiji.ij1` + `ij` compatibility package):**
  Public-domain ImageJ 1.54p transcription, macro interpreter, `ResultsTable`, `RoiManager`, and `from ij import IJ` compatibility facade. Every module cites the ImageJ source file and line numbers it transcribes.
- **Layer B (`fijera.ext` / `pyfiji.ext` + `fijera.api` / `pyfiji.api`):**
  Cleanroom, permissive-Python extensions usable directly from the GUI, macros, and Python scripts — implemented from published mathematics or permissive libraries without copying GPL-licensed Fiji Java source:
  - **Cleanroom GUI algorithms:** e.g., `Image > Adjust > Auto Threshold` (`pyfiji.ext.auto_threshold`), built on all 17 public-domain `AutoThresholder` methods.
  - **Microscope & scientific format readers (`fijera.ext.readers`):** Wired into `Opener`'s `HandleExtraFileTypes` seam so GUI `File > Open...`, drag-and-drop, `IJ.open()`, and `--open` support OME-TIFF physical calibration metadata enrichment, built-in `.ome.zarr`/`.zarr` (v0.4 and v0.5), `.lsm`, pyramidal `.svs`/`.qptiff`, `.npy`/`.npz`, `.bmp`/`.webp`, optional HDF5 `.ims`/`.h5` via `pip install "fijera[science]"` (`h5py`), and optional vendor formats via `pip install "fijera[formats]"` (`.nd2`, `.czi`) or the separate GPLv3 `fijera[lif-gpl]` opt-in (`.lif`). TIFF readers fall back to Pillow for LZW when `imagecodecs` is unavailable.
  - **`pip`-installable plugins (`entry_points`):** Third-party packages declaring `[project.entry-points."fijera.plugins"]` (or `"pyfiji.plugins"`) register directly onto the GUI menu bar and `IJ.run` / `executer.COMMANDS` alongside `<imagej dir>/plugins/<Name>/pyfiji.config` directory plugins ([`docs/plugins.md`](https://github.com/aseeber/Fijera/blob/main/docs/plugins.md)), plus the opt-in consolidated bioimaging GUI suite (`pyfiji.ext.bioimaging_plugins`, enabled with `--with-bioimaging` or `FIJERA_BIOIMAGING_SUITE=1`).
  - **42-module Bioimaging & Zero-Copy NumPy API (`fijera.ext` + `fijera.api`, 247 API exports):** Direct `to_numpy` / `from_numpy`, chunk-aligned lazy `to_dask` / `from_dask` / `to_xarray(lazy=True)` / `to_napari_layer(lazy=True)`, `npe2` Napari reader/writer plugin (`ext.napari_npe2`, `napari.yaml`), `SpatialData` bridge (`to_spatialdata` / `from_spatialdata` in `ext.spatialdata_bridge`), `get_calibration` / `set_calibration`, `roi_to_mask` / `mask_to_roi`, `labels_to_rois` / `rois_to_labels`, `load_rois`/`save_rois` + QuPath GeoJSON + Cellpose `*_seg.npy` + OME-NGFF labels + multi-type Napari layers (`ext.annotations`), `results_to_dicts` / `dicts_to_results`, `open_image` (`virtual=True` via `ZarrVirtualStack`/`TiffVirtualStack`, `level=`, `scene=`, `position=`, remote `.ome.zarr` URLs), `list_scenes`, `inspect_metadata`, `save_ome_tiff` (O(plane) streaming), `save_ome_zarr` (NGFF v0.4 & v0.5 `sharding_indexed`), `open_ome_zarr_plate` / `save_ome_zarr_plate`, `split_channels` / `merge_channels` / `slice_hyperstack` / `project_hyperstack` (plane-wise virtual streaming) / `apply_tiled` (O(slab)-RAM 3D streaming with `.ome.tif`/`.ome.zarr` `out_path` disk sinks), `set_channel_display`, `measure_rois`, `line_profile`, `render_composite_rgb` / `build_channel_montage` / vector SVG publication figures (`build_figure_svg`, `export_figure`), pure-Python NIfTI-1/MRC/NRRD volume I/O, zero-Qt Jupyter/IPython display (`show_notebook` & `_repr_*_` via `ext.display`), single-cell spatial & `to_anndata` (`obsm["spatial"]`) / `from_anndata` (`ext.single_cell`), plate/4PL/Z'/SSMD/heatmap assay QC (`ext.assay_qc`), bead PSF & chromatic calibration (`ext.optics`), Jaqaman split/merge tracking & TrackMate XML import, colocalization, RL-TV/Wiener deconvolution, 3D morphology, spectral unmixing/FRET/FRAP, 2D/3D grid & stage-coordinate stitching (`order_tiles_grid`, `stitch_grid`, `stitch_stage_positions`) & calibrated `warp_affine_2d`/registration, filament tracing, 2D/3D cell & nuclear segmentation (`segment_nuclei_3d`, `segment_cytoplasm_3d`), optical flow/PIV, SMLM, profiling, 3D volume reslicing/projections, denoising/EDOF, calcium timeseries, pathology H-score, 2D/3D morphometry, trainable pixel/object classification, Fourier/wavelets/phasors/TIE, process-parallel batch & declarative pipelines (`run_macro`, `debug_macro`, `macro_to_python`, `macro_to_pipeline_yaml`, `check_plugins`, `init_plugin`), opt-in GUI plugin suite (`ext.bioimaging_plugins`), and QUAREP-LiMi `record_provenance()` / `ProvenanceRecorder` (with `to_pipeline_yaml()` export), Methods & citation generation (`generate_methods_text`, `format_citation`) — see [`docs/api-reference.md`](https://github.com/aseeber/Fijera/blob/main/docs/api-reference.md).

  - **Grading & conformance core (`fijera.bench_core`, [ADR 0024](https://github.com/aseeber/Fijera/blob/main/docs/adr/0024-bench-core-and-contracts.md)):** Display-free deterministic synthetic image generators, isolated macro/script runtime, metric/result parsers, differential ImageJ 1.54p oracle runner, and `CONTRACT_SCHEMA_VERSION = "1.0"` validators shared by `benchmarks/macro_corpus.py`, `benchmarks/python_script_corpus.py`, `ij-conformance`, and `fijera-bench` (specified in [`docs/bench-contracts.md`](https://github.com/aseeber/Fijera/blob/main/docs/bench-contracts.md)).

## Workflow Suite, Benchmarks & Verification

These run from a checkout with the virtual environment active.

The frozen validation snapshot recorded **248/249 graded steps passing** in the core
IJ1 workflow acceptance suite, with one deliberate refusal. It also recorded one
network-dependent step and two ungraded steps.

```bash
python workflows/run.py
python workflows/run.py 8 10   # run specific workflows
```

The in-repo Fijera regression corpus (`benchmarks/macro_corpus.py`) recorded **240/240** passing its assertions. The Java equivalence measurements use three distinct scopes.

- **Unpatched headless oracle (`--compare-fiji`).** **14/14** macros matched `ij-1.54p.jar` across **93/93** checked metrics.
- **Portable three-jar CI conformance (`benchmarks/ij_portable.json`).** **148/148** specs matched exactly.
- **Patched 548-jar local-Fiji sweep (2026-12-27, `b2be2dfd`).** **154/161** comparable macros matched exactly (**95.65%**), or **154/181** of the non-extension ceiling and **154/240** of the full corpus. The sweep recorded seven documented non-actionable upstream, JDK, or headless divergences.

See [`benchmarks/README.md`](https://github.com/aseeber/Fijera/blob/main/benchmarks/README.md) for the measurements and commands.

```bash
python benchmarks/macro_corpus.py
```

The live port barrier scans **399 Python modules under `src/pyfiji`** (291 under `src/pyfiji/ij1`) with **60 refusing definitions** (6 whole-body and 54 branch). Its method census counts **1,219 built**, **1,755 refuses**, and **10 unresolved**. The release check probes **51 display-free modules**. Tier-1 CI lists **420 unique test paths** in `v0.7.0` across the Python 3.10 and 3.12 test matrix. The packaging job runs on Python 3.12 and 3.13 and builds, verifies, and imports the optional accelerator wheel.

Query the menu surface, backlog, and port barrier from the repository with these commands.

```bash
python tools/command_survey.py --pane pyfiji
python tools/command_survey.py --pane backlog
python tools/port_barrier.py --census
```

Check your setup quickly with two test files that CI runs on all three operating systems:

```bash
python -m pytest -q tests/test_api.py tests/test_plugins.py
```

To run CI's whole fast tier — the fast test files listed in [`.github/workflows/ci.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/ci.yml) — use `python -m pytest -q --tier1 -m "not slow"`. The complete offline suite (`python -m pytest -q`, matching `batch-gate`; `fiji_live`-marked tests auto-skip unless `PYFIJI_LIVE_FIJI=1` is set) runs over 20,000 tests; only the live-monitor and Fiji-capture tests require a matching Windows desktop.

(The Qt test suite runs on the native platform without calling `.show()` on widgets so font metrics remain accurate without opening windows on screen.)

## How Fijera Is Built

Fijera is written largely with AI coding agents, and says so:

- **Tools and models.** Gemini models (through Google Antigravity / Gemini CLI) and OpenAI Codex, with Claude Code for review and housekeeping, all under human direction and review.
- **What the agents write.** Most of the code, the tests, the documentation and the GitHub issues, which double as their work tickets. Standing instructions and verification gates live in [`GEMINI.md`](https://github.com/aseeber/Fijera/blob/main/GEMINI.md), [`docs/agents/`](https://github.com/aseeber/Fijera/blob/main/docs/agents/), and [`scripts/`](https://github.com/aseeber/Fijera/blob/main/scripts/).
- **How work flows.** The project follows Matt Pocock's open-source [agent skills](https://github.com/mattpocock/skills): a domain glossary ([`CONTEXT.md`](https://github.com/aseeber/Fijera/blob/main/CONTEXT.md)), architecture decision records ([`docs/adr/`](https://github.com/aseeber/Fijera/blob/main/docs/adr/)), a map of tickets, and triage labels.
- **What the author does.** Sets direction, makes the decisions recorded in the ADRs, and attends the sessions that need a live Fiji (tickets labelled `needs-desktop`).

What keeps that honest is measurement rather than trust: every module opens with a provenance line, Layer A code cites the ImageJ source lines it transcribes, behaviour is checked against values measured from a running Fiji and committed under [`docs/wayfinder/`](https://github.com/aseeber/Fijera/blob/main/docs/wayfinder/), and the test suite enforces all three.

## Documentation

Read the documentation on the [Fijera docs site](https://aseeber.github.io/Fijera/); the source guides below are also available on GitHub.

For users:

- [`docs/getting-started.md`](https://github.com/aseeber/Fijera/blob/main/docs/getting-started.md), [`docs/migrating-from-fiji.md`](https://github.com/aseeber/Fijera/blob/main/docs/migrating-from-fiji.md), [`docs/cookbook.md`](https://github.com/aseeber/Fijera/blob/main/docs/cookbook.md), [`docs/cli-reference.md`](https://github.com/aseeber/Fijera/blob/main/docs/cli-reference.md), [`docs/hpc-containers.md`](https://github.com/aseeber/Fijera/blob/main/docs/hpc-containers.md), and [`docs/api-reference.md`](https://github.com/aseeber/Fijera/blob/main/docs/api-reference.md) — MkDocs Material user docs covering installation, migration from Fiji/Bio-Formats, all 7 cookbook workflows, CLI flags, containers/HPC recipes, and all 247 `fijera.api` exports
- [`docs/validation.md`](https://github.com/aseeber/Fijera/blob/main/docs/validation.md) — what has been checked against ImageJ 1.54p and Fiji, how, and the known differences
- [`docs/bench-contracts.md`](https://github.com/aseeber/Fijera/blob/main/docs/bench-contracts.md) — normative v1.0 metric, template-manifest, and result-report contracts implemented in `fijera.bench_core` ([ADR 0024](https://github.com/aseeber/Fijera/blob/main/docs/adr/0024-bench-core-and-contracts.md))
- [`docs/python-api.md`](https://github.com/aseeber/Fijera/blob/main/docs/python-api.md) — `fijera.api` (`pyfiji.api`), OME-TIFF / OME-Zarr / virtual stacks, `--batch-folder` & headless CLI diagnostics, and `scikit-image` / `napari` / `xarray` ecosystem guide
- [`docs/plugins.md`](https://github.com/aseeber/Fijera/blob/main/docs/plugins.md) and [`examples/plugins/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/) — writing directory (`pyfiji.config`) and `pip` (`entry_points`) plugins
- [`CHANGELOG.md`](https://github.com/aseeber/Fijera/blob/main/CHANGELOG.md), [`docs/releases/v0.7.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.7.0.md), [`docs/releases/v0.6.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.6.0.md), [`docs/releases/v0.5.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.5.0.md), [`docs/releases/v0.4.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.4.0.md), [`docs/releases/v0.3.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.3.0.md), and [`docs/releases/v0.2.0.md`](https://github.com/aseeber/Fijera/blob/main/docs/releases/v0.2.0.md) — release history, `v0.7.0` / `v0.6.0` / `v0.5.0` / `v0.4.0` / `v0.3.0` / `v0.2.0` highlights, and launch announcement drafts
- [`benchmarks/README.md`](https://github.com/aseeber/Fijera/blob/main/benchmarks/README.md) — **240-macro** in-repo regression `.ijm` benchmark corpus (**240/240 passing**), 22 display-free Python API benchmarks (plus opt-in `--scaling`, `--suite layerb2`, and `--suite layerb3`), and headless ImageJ 1.54p parity results

For contributors:

- [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md) — contributor setup, Layer A vs Layer B cleanroom policy, provenance docstrings, and verification gates
- [`docs/adr/`](https://github.com/aseeber/Fijera/blob/main/docs/adr/) — architecture decision records ([ADR 0001](https://github.com/aseeber/Fijera/blob/main/docs/adr/0001-fidelity-target.md) fidelity target, [ADR 0004](https://github.com/aseeber/Fijera/blob/main/docs/adr/0004-lgpl-compliance.md) LGPLv3 compliance, [ADR 0008](https://github.com/aseeber/Fijera/blob/main/docs/adr/0008-command-layer.md) command wiring, [ADR 0020](https://github.com/aseeber/Fijera/blob/main/docs/adr/0020-python-plugin-contract.md) plugin contract, [ADR 0024](https://github.com/aseeber/Fijera/blob/main/docs/adr/0024-bench-core-and-contracts.md) `fijera.bench_core`, [ADR 0025](https://github.com/aseeber/Fijera/blob/main/docs/adr/0025-fijera-namespace-and-package-layout.md) `fijera` namespace & package layout)
- [`docs/wayfinder/`](https://github.com/aseeber/Fijera/blob/main/docs/wayfinder/README.md) — the evidence archive: measurements, captures and research notes against a reference Fiji
- [`docs/agents/measuring.md`](https://github.com/aseeber/Fijera/blob/main/docs/agents/measuring.md) — required reading before taking new measurements against a reference Fiji install
- [`CONTEXT.md`](https://github.com/aseeber/Fijera/blob/main/CONTEXT.md) — the project glossary; it is large, so search it rather than reading it end to end

## Citing Fijera

If Fijera helps your research, please cite it. [`CITATION.cff`](https://github.com/aseeber/Fijera/blob/main/CITATION.cff) holds the citation details, GitHub's **Cite this repository** button formats them, and `fijera --cite bibtex|text` (or `api.format_citation()` / `api.generate_methods_text()`) prints citations and Methods paragraphs directly.

## Licence & Third-Party Notices

Fijera itself is source-available under the **MIT + NO CLAUDE License (`MITNC-1.0`, `LicenseRef-MITNC-1.0`)** — permissive MIT-style terms for everyone except Anthropic, PBC — see [`LICENSE`](https://github.com/aseeber/Fijera/blob/main/LICENSE).

- **Is it open source?** No. `MITNC-1.0` is source-available, not an OSI-approved open-source licence.
- **Can I use it?** Yes. Individuals, academics and companies, including people who use Claude, may use, modify and redistribute Fijera under MIT-style terms that keep the exclusion ([`LICENSE`](https://github.com/aseeber/Fijera/blob/main/LICENSE)).
- **Who is excluded?** Only Anthropic, PBC, including its affiliates and those acting on its behalf.

Third-party notices and full licence texts ship in [`licenses/`](https://github.com/aseeber/Fijera/blob/main/licenses/):

- [`licenses/NOTICE.md`](https://github.com/aseeber/Fijera/blob/main/licenses/NOTICE.md) — third-party copyright and LGPLv3 compliance notices
- [`licenses/LGPL-3.0.txt`](https://github.com/aseeber/Fijera/blob/main/licenses/LGPL-3.0.txt) and [`licenses/GPL-3.0.txt`](https://github.com/aseeber/Fijera/blob/main/licenses/GPL-3.0.txt) — Fijera uses Qt via `PySide6-Essentials` under **LGPLv3** ([ADR 0004](https://github.com/aseeber/Fijera/blob/main/docs/adr/0004-lgpl-compliance.md)). Qt shared libraries remain replaceable by the user, which is why standalone distributions ship as a one-folder bundle rather than a single frozen executable.

ImageJ 1.x itself is in the public domain, which permits faithful Layer-A transcription from its source. Layer-B extensions (`fijera.ext` / `pyfiji.ext`, `fijera.api` / `pyfiji.api`) follow a strict cleanroom / permissive-Python policy and never copy GPL-licensed Fiji Java plugin source.

## Independence & Trademark Notice

Fijera is an **independent source-available project** and is **not affiliated with, sponsored by, or endorsed by** the ImageJ project (US National Institutes of Health) or the Fiji project. "ImageJ" and "Fiji" are names/trademarks of their respective upstream projects and are referenced solely to document compatibility and public-domain ImageJ 1.x transcription provenance.

## Contributing

Contributions are welcome! Please read [`CONTRIBUTING.md`](https://github.com/aseeber/Fijera/blob/main/CONTRIBUTING.md) before opening a pull request — especially the **Layer A vs Layer B cleanroom policy**, the module provenance docstring convention, and the fast/full verification gates.
