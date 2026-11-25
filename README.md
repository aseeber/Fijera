# PyFiji

An independent, pure-Python open-source desktop bioimaging application and Python platform designed as a wide replacement for [ImageJ 1.x](https://imagej.net/ij/) / Fiji — built with **PySide6-Essentials** and **NumPy**, with **no JVM**, no `pyimagej`, no `scyjava`, and no Bio-Formats.

PyFiji pairs a faithful, public-domain ImageJ 1.54p transcription core (**Layer A**) with cleanroom, permissive-Python extensions, microscope format readers, `pip`-installable plugins, and a zero-copy NumPy API (**Layer B**).

## Fidelity & Positioning

PyFiji separates two kinds of parity deliberately:

- **Exact measured IJ1 image math & digests (Layer A):** Image processing, pixel types, calibrations, ROI geometry, measurements, macro evaluation, and supported I/O codecs are transcribed from public-domain ImageJ 1.54p source and verified bit-for-bit or by digest against reference Fiji measurements committed in [`docs/wayfinder/`](docs/wayfinder/).
- **Perceptually matched Windows Qt GUI chrome (`pyfiji.ui`):** Menus, toolbars, dialogs, and image windows are built with `PySide6-Essentials` and matched to Fiji's Windows layout, fonts, and geometry ([ADR 0001](docs/adr/0001-fidelity-target.md), [ADR 0002](docs/adr/0002-gui-toolkit.md)) rather than claiming identical OS window-manager chrome across platforms and themes.

Where an ImageJ 1.x command, option, or branch is not yet transcribed, PyFiji raises `NotTranscribed` naming the missing ImageJ method or mechanism rather than silently guessing. See [`docs/unbuilt-inventory.md`](docs/unbuilt-inventory.md).

## Two-Layer Architecture

PyFiji keeps its public-domain transcription core strictly separated from permissive-Python extensions (one-way dependency: `pyfiji.ij1` never imports `pyfiji.ext` or `pyfiji.api`):

- **Layer A (`pyfiji.ij1` + `ij` compatibility package):**
  Public-domain ImageJ 1.54p transcription, macro interpreter, `ResultsTable`, `RoiManager`, and `from ij import IJ` compatibility facade. Every module cites the ImageJ source file and line numbers it transcribes.
- **Layer B (`pyfiji.ext` + `pyfiji.api`):**
  Cleanroom, MIT-compatible Python extensions usable directly from the GUI, macros, and Python scripts — implemented from published mathematics or permissive libraries without copying GPL-licensed Fiji Java source:
  - **Cleanroom GUI algorithms:** e.g., `Image > Adjust > Auto Threshold` (`pyfiji.ext.auto_threshold`), built on all 17 public-domain `AutoThresholder` methods.
  - **Microscope & scientific format readers (`pyfiji.ext.readers` + `[formats]`):** Wired into `Opener`'s `HandleExtraFileTypes` seam so GUI `File > Open...`, drag-and-drop, `IJ.open()`, and `--open` support OME-TIFF physical calibration metadata enrichment, `.npy`/`.npz`, `.bmp`/`.webp`, and optional vendor formats via `pip install "pyfiji[formats]"` (`.nd2`, `.czi`, `.lif`, `.ome.zarr`/`.zarr`), alongside LZW-compressed TIFFs via `pip install "pyfiji[codecs]"`.
  - **`pip`-installable plugins (`entry_points`):** Third-party packages declaring `[project.entry-points."pyfiji.plugins"]` register directly onto the GUI menu bar and `IJ.run` / `executer.COMMANDS` alongside `<imagej dir>/plugins/<Name>/pyfiji.config` directory plugins ([`docs/plugins.md`](docs/plugins.md)).
  - **Zero-copy `ImagePlus ↔ numpy` & ecosystem API (`pyfiji.api`):** Direct `to_numpy` / `from_numpy`, `get_calibration` / `set_calibration`, `roi_to_mask` / `mask_to_roi`, `labels_to_rois` / `rois_to_labels`, `to_napari_layer` / `from_napari_layer`, lazy `to_xarray` / `from_xarray`, `results_to_dicts` / `dicts_to_results`, `active_image`, `open_image` (including `virtual=True` lazy O(1)-RAM TIFF/OME-TIFF virtual stacks via `pyfiji.ext.virtual_stack`), `save_ome_tiff` (calibrated 2D/3D/5D OME-TIFF export), `save_ome_zarr` (cloud-native OME-NGFF v0.4 pyramid export via `[formats]`), and `run` ([`docs/python-api.md`](docs/python-api.md)).

## Installation & Optional Extras

Python 3.10 or newer is required. Install from source in editable mode or as a standard package:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .
```

Or install PyFiji with LZW TIFF codecs and microscope format readers:

```bash
pip install "pyfiji[codecs,formats]"
# or from a local checkout:
.venv/Scripts/python.exe -m pip install -e ".[codecs,formats]"
```

Available extras in [`pyproject.toml`](pyproject.toml):

- **`codecs`** (`imagecodecs`) — LZW-compressed TIFF support
- **`formats`** (`nd2`, `czifile`, `readlif`, `zarr`) — Nikon `.nd2`, Zeiss `.czi`, Leica `.lif`, and OME-NGFF `.ome.zarr` / `.zarr` microscope readers
- **`dev`** (`pytest`) — test runner
- **`packaging`** (`pyinstaller`) — Windows one-folder standalone distribution (`dist/pyfiji/`, see [`packaging/README.md`](packaging/README.md))

Core runtime dependencies are `PySide6-Essentials` (deliberately not the `PySide6` metapackage, which adds ~437 MB of unused add-ons including Chromium — see [ADR 0004](docs/adr/0004-lgpl-compliance.md)), `numpy`, `tifffile`, `Pillow`, and `simplejpeg`.

## Quickstart for Python & Fiji Users

### 1. Zero-copy NumPy & `ImagePlus` workflow (`pyfiji.api`)

```python
import numpy as np
from pyfiji import api

imp = api.open_image("sample.tif")       # supports TIFF, OME-TIFF, .npy/.npz, and [formats]
arr = api.to_numpy(imp)                  # zero-copy NumPy view of ImagePlus pixel data
scaled = np.clip(arr.astype(np.float32) * 1.5, 0, 65535).astype(arr.dtype)
out = api.from_numpy(scaled, title="Scaled", show=True)

# Save as a calibrated OME-TIFF or OME-Zarr pyramid, then stream lazily in O(1) RAM:
api.save_ome_tiff(out, "large_stack.ome.tif", compression="deflate")
api.save_ome_zarr(out, "large_stack.ome.zarr", levels=3)   # requires pyfiji[formats]
vstack = api.open_image("large_stack.ome.tif", virtual=True)
slice1 = api.to_numpy(vstack, slice_index=1)
```

See [`docs/python-api.md`](docs/python-api.md) for the full Python API, virtual-stack, OME-Zarr, `--batch-folder` CLI, and `scikit-image` / `scipy.ndimage` / `napari` / `xarray` interop guide (`to_napari_layer`, `to_xarray`, `labels_to_rois`, `get_calibration`).

### 2. Write & install a `pip` plugin (`entry_points`)

Publish any Python package declaring the `pyfiji.plugins` entry-point group in its `pyproject.toml`:

```toml
[project.entry-points."pyfiji.plugins"]
my_filter = "my_pkg.plugin:register_pyfiji_plugin"
```

```python
# my_pkg/plugin.py
from pyfiji import api
from pyfiji.ij1.ij import IJ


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

Once `pip install`ed into the same Python environment, `Plugins > MyLab > Normalize Contrast` appears in the PyFiji GUI menu bar and works from `IJ.run("Normalize Contrast")` and macros. See [`docs/plugins.md`](docs/plugins.md) for both `entry_points` and `plugins/*/pyfiji.config` contracts, and browse the cleanroom flagship reference plugins under [`examples/plugins/`](examples/plugins/):

- [`examples/plugins/seg_demo/`](examples/plugins/seg_demo/README.md) — **Nuclei Segmentation Demo** (Otsu / optional Cellpose or scikit-image segmentation, ROI Manager & overlay output, `ResultsTable` measurements)
- [`examples/plugins/batch_quant/`](examples/plugins/batch_quant/README.md) — **Batch Folder Quantifier** (multi-channel folder quantification across TIFF, OME-TIFF, `.npy`, and Pillow formats with CSV export)
- [`examples/plugins/coloc_quant/`](examples/plugins/coloc_quant/README.md) — **Dual-Channel Colocalization Quantifier** (Pearson's *r*, Manders' M1/M2/tM1/tM2, Li's ICQ, and cytofluorogram)
- [`examples/plugins/particle_tracker/`](examples/plugins/particle_tracker/README.md) — **Simple Particle Tracker** (subpixel Gaussian spot detection, frame-to-frame linking, MSD, and `POLYLINE` overlays)
- [`examples/plugins/ome_io/`](examples/plugins/ome_io/README.md) — **Virtual TIFF / OME-TIFF I/O** (`Open Virtual TIFF / OME-TIFF...` and `Save as OME-TIFF...` GUI & macro commands)

### 3. Desktop GUI & Headless CLI

Launch the desktop GUI with `python -m pyfiji` (or the installed `pyfiji` console script):

```bash
.venv/Scripts/python.exe -m pyfiji
```

Startup options:

- `--open FILE` — open an image on startup (TIFF, OME-TIFF, PNG/JPEG/GIF/PGM, `.npy`/`.npz`, or `[formats]` files)
- `--demo` — open a synthetic 2048x2048 16-bit image with a sample ROI
- `--no-prefs` — ignore `IJ_Prefs.txt` / `PyFiji_Prefs.txt` and run on ij1's defaults
- `--ijpath DIR` — point PyFiji at an ImageJ directory for plugins, macros, preferences, and `IJ.getDirectory("imagej")` (try `--ijpath docs/wayfinder/ij-fixture` with no Fiji installed)

Run ImageJ macros, Python scripts, or commands from the command line:

```bash
.venv/Scripts/python.exe -m pyfiji --version             # print PyFiji version and exit
.venv/Scripts/python.exe -m pyfiji --info [--json]        # print display-free environment/codec/plugin diagnostics
.venv/Scripts/python.exe -m pyfiji --list-plugins [--json] # list discovered directory and entry-point plugins
.venv/Scripts/python.exe -m pyfiji --batch SCRIPT [ARG]   # run headless in batch mode and exit
.venv/Scripts/python.exe -m pyfiji --batch-folder DIR --macro seg.ijm --pattern "*.ome.tif,*.tif" --out-dir ./out --json
.venv/Scripts/python.exe -m pyfiji --macro SCRIPT [ARG]   # run after GUI startup
.venv/Scripts/python.exe -m pyfiji --eval CODE            # evaluate a macro string and print return value
.venv/Scripts/python.exe -m pyfiji --run COMMAND          # run a menu command
```

(`pyfiji --version` also works via the installed console script.) `--eval` and `--run` combine with `--batch` to execute headlessly without opening Qt windows.

### 4. ImageJ-style Python scripting (`ij` & `pyfiji.ij1`)

Existing Fiji/ImageJ Python scripts work via the `ij` compatibility facade or `pyfiji.ij1` directly:

```python
from ij import IJ

imp = IJ.getImage()
IJ.run(imp, "Gaussian Blur...", "sigma=2")
```

Run `.py` scripts from **`Plugins > Macros > Run...`**, the built-in **Editor** (`File > Open...` → `Run`), or `--batch script.py`.

## Core IJ1 Workflow Suite, Benchmarks & Verification

End-to-end ImageJ 1.x tasks are graded by the 10-workflow **core IJ1 workflow acceptance suite** in `workflows/` (248/249 graded steps passing):

```bash
.venv/Scripts/python.exe workflows/run.py
.venv/Scripts/python.exe workflows/run.py 8 10   # run specific workflows
```

For real-world `.ijm` macro coverage and PyFiji vs. headless ImageJ 1.54p timing/parity numbers, run the **50-macro** community benchmark corpus (see [`benchmarks/README.md`](benchmarks/README.md), **50/50 passing**):

```bash
.venv/Scripts/python.exe benchmarks/macro_corpus.py
```

Query the live menu surface, remaining command backlog, and verification instruments directly from the repository (rather than relying on static numbers in prose):

```bash
.venv/Scripts/python.exe tools/command_survey.py --pane pyfiji
.venv/Scripts/python.exe tools/command_survey.py --pane backlog
.venv/Scripts/python.exe tools/check_sweep.py
```

Run the fast verification tests with pytest:

```bash
.venv/Scripts/python.exe -m pytest -q
```

(The Qt test suite runs on the native platform without calling `.show()` on widgets so font metrics remain accurate without opening windows on screen.)

## Where to Start Reading

- [`CHANGELOG.md`](CHANGELOG.md), [`docs/releases/v0.3.0.md`](docs/releases/v0.3.0.md), and [`docs/releases/v0.2.0.md`](docs/releases/v0.2.0.md) — release history, `v0.3.0` / `v0.2.0` highlights, and community launch notes
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — contributor setup, Layer A vs Layer B cleanroom policy, provenance docstrings, and verification gates
- [`docs/python-api.md`](docs/python-api.md) — `pyfiji.api`, OME-TIFF / OME-Zarr / virtual stacks, `--batch-folder` & headless CLI diagnostics, and `scikit-image` / `napari` / `xarray` ecosystem guide
- [`docs/plugins.md`](docs/plugins.md) and [`examples/plugins/`](examples/plugins/) — writing directory (`pyfiji.config`) and `pip` (`entry_points`) plugins
- [`benchmarks/README.md`](benchmarks/README.md) — **50-macro** community `.ijm` benchmark corpus (**50/50 passing**) and headless ImageJ 1.54p parity results
- [`CONTEXT.md`](CONTEXT.md) — working corpus and indexed cautions (search rather than reading end to end)
- [`docs/adr/`](docs/adr/) — architecture decision records ([ADR 0001](docs/adr/0001-fidelity-target.md) fidelity target, [ADR 0004](docs/adr/0004-lgpl-compliance.md) LGPLv3 compliance, [ADR 0008](docs/adr/0008-command-layer.md) command wiring, [ADR 0020](docs/adr/0020-python-plugin-contract.md) plugin contract)
- [`docs/agents/measuring.md`](docs/agents/measuring.md) — required reading before taking new measurements against a reference Fiji install

## Licence & Third-Party Notices

PyFiji itself is licensed under the **MIT License** — see [`LICENSE`](LICENSE).

Third-party notices and full licence texts ship in [`licenses/`](licenses/):

- [`licenses/NOTICE.md`](licenses/NOTICE.md) — third-party copyright and LGPLv3 compliance notices
- [`licenses/LGPL-3.0.txt`](licenses/LGPL-3.0.txt) and [`licenses/GPL-3.0.txt`](licenses/GPL-3.0.txt) — PyFiji uses Qt via `PySide6-Essentials` under **LGPLv3** ([ADR 0004](docs/adr/0004-lgpl-compliance.md)). Qt shared libraries remain replaceable by the user, which is why standalone distributions ship as a one-folder bundle rather than a single frozen executable.

ImageJ 1.x itself is in the public domain, which permits faithful Layer-A transcription from its source. Layer-B extensions (`pyfiji.ext`, `pyfiji.api`) follow a strict cleanroom / permissive-Python policy and never copy GPL-licensed Fiji Java plugin source.

## Independence & Trademark Notice

PyFiji is an **independent open-source project** and is **not affiliated with, sponsored by, or endorsed by** the ImageJ project (US National Institutes of Health) or the Fiji project. "ImageJ" and "Fiji" are names/trademarks of their respective upstream projects and are referenced solely to document compatibility and public-domain ImageJ 1.x transcription provenance.

## Contributing

Contributions are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request — especially the **Layer A vs Layer B cleanroom policy**, the module provenance docstring requirement (`tests/test_provenance.py`), and the fast/full verification gates.
