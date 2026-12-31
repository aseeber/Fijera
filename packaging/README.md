# Packaging Fijera (formerly PyFiji)

Fijera is licensed under the MIT + NO CLAUDE License (`MITNC-1.0`, `LICENSE`) and ships Qt via `PySide6-Essentials`
under LGPLv3 (`licenses/NOTICE.md`, `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt`).
Per [ADR 0004](../docs/adr/0004-lgpl-compliance.md), standalone binaries are always built
as a **one-folder** (`COLLECT`) distribution so the Qt shared libraries stay replaceable on
disk, never as a one-file bundle.

## Python Wheel

The wheel backend is `hatchling` (configured in `pyproject.toml`). It packages `fijera`,
`pyfiji`, and the Fiji-compatible `ij` shim alongside `pyfiji/licenses/*`, `pyfiji/CITATION.cff`,
`pyfiji/ext/napari.yaml`, and `LICENSE`.

Using `pip`:

```bash
pip wheel --no-deps .
```

Using `hatch`:

```bash
hatch build
```

## Cross-Platform One-Folder Bundles (PyInstaller)

`packaging/fijera.spec` and `packaging/build_onefolder.py` build a standalone **one-folder**
(`COLLECT`) bundle on **Windows**, **Linux (Ubuntu)**, and **macOS** with `console=True`
(so `--batch` and `--version` write cleanly to stdout), `argv_emulation=False`, dynamically
linked replaceable Qt6 shared libraries (LGPLv3 §4(d)(1)), and the required license notices
(`LICENSE` and `pyfiji/licenses/{NOTICE.md,LGPL-3.0.txt,GPL-3.0.txt,OFL-1.1.txt}`).

| Platform | Launcher executable | Replaceable Qt6 shared libraries verified |
| --- | --- | --- |
| Windows | `dist\fijera\fijera.exe` | `Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll` |
| Linux (Ubuntu) | `dist/fijera/fijera` | `libQt6Core.so*`, `libQt6Gui.so*`, `libQt6Widgets.so*` |
| macOS | `dist/fijera/fijera` | `QtCore`/`QtGui`/`QtWidgets` (`Qt*.framework` or `libQt6*.dylib`) |

### Common Build Steps (All Platforms)

1. Install the optional packaging dependency:

   ```bash
   pip install -e ".[packaging]"
   ```

2. Validate the spec and required packaging paths (works without PyInstaller installed):

   ```bash
   python packaging/build_onefolder.py --check
   ```

3. Build and automatically verify the one-folder bundle:

   ```bash
   python packaging/build_onefolder.py
   ```

This invokes `PyInstaller --noconfirm --clean packaging/fijera.spec` and then runs
`verify_bundle()` to verify the platform launcher executable, replaceable Qt6 shared
libraries, and license files.

### Windows

```powershell
pip install -e ".[packaging]"
python packaging/build_onefolder.py --check
python packaging/build_onefolder.py

# Headless batch run from the built folder:
dist\fijera\fijera.exe --no-prefs --batch path\to\script.ijm
```

### Linux (Ubuntu)

Install the Qt6 runtime libraries and metric-compatible `Liberation Sans` font package
(`SIL OFL 1.1`, used automatically whenever Arial is absent):

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libglib2.0-0 fonts-liberation

pip install -e ".[packaging]"
python packaging/build_onefolder.py --check
python packaging/build_onefolder.py

# Headless batch run (use QT_QPA_PLATFORM=offscreen when no display server is present):
QT_QPA_PLATFORM=offscreen dist/fijera/fijera --no-prefs --batch path/to/script.ijm
```

### macOS

```bash
pip install -e ".[packaging]"
python packaging/build_onefolder.py --check
python packaging/build_onefolder.py

# Headless batch run from the built folder:
dist/fijera/fijera --no-prefs --batch path/to/script.ijm
```

On macOS and Ubuntu global-menu desktops, `MainWindow` sets `setNativeMenuBar(False)` so
ImageJ's compact in-window menu bar renders identically to Windows (ADR 0001).

## Bundling LZW TIFF Support (`[codecs]`)

By default, `tifffile` decodes uncompressed, PackBits, and Deflate TIFFs natively and falls
back to Pillow's bundled `libtiff` for standard LZW pages. For full native LZW and
predictor codec coverage via `imagecodecs`, install the `codecs` extra in the build
environment before running PyInstaller:

```bash
pip install -e ".[packaging,codecs]"
python packaging/build_onefolder.py
```

`packaging/fijera.spec` detects `imagecodecs` automatically (via `importlib.util.find_spec`)
and collects its submodules, dynamic libraries, and data files into `dist/fijera/` so
standalone Windows distributions decode LZW TIFFs out of the box. Validation via
`python packaging/build_onefolder.py --check` continues to work even when neither
`pyinstaller` nor `imagecodecs` is installed.

## Microscope & Scientific Format Readers (`[formats]`)

Layer-B format readers (`pyfiji.ext.readers.install()`) wire into `Opener`'s
`HandleExtraFileTypes` seam and TIFF postprocessor registry:

- **Built-in readers** (included with baseline dependencies `tifffile`, `numpy`, `Pillow`):
  - **OME-TIFF & pyramidal TIFF / SVS / QPTIFF / LSM** (`.ome.tif`, `.ome.tiff`, `.svs`,
    `.qptiff`, `.lsm`) — enriches `Calibration` (`PhysicalSizeX/Y/Z`, units, `TimeIncrement`),
    hyperstack dimensions (`SizeC/Z/T`, `DimensionOrder`), multiscale pyramid levels (`level=`),
    and channel names/colors from OME-XML / `CZ_LSMINFO` whenever no overriding ImageJ header is present.
  - **OME-Zarr / OME-NGFF v0.4 & v0.5** (`.ome.zarr`, `.zarr`) — pure-Python reader and writer
    (including Zarr v3 `sharding_indexed`, `crc32c`, and remote `http(s)://` stores) with no
    `zarr` dependency required; installing `zarr` adds extra codec/store interop.
  - **Bioimaging volumes & NumPy** — NIfTI-1 (`.nii`, `.nii.gz`), MRC2014/CCP4 (`.mrc`, `.map`, `.st`),
    NRRD (`.nrrd`), and NumPy (`.npy`, `.npz`).
  - **Pillow formats** (`.bmp`, `.dib`, `.webp`).
- **Optional vendor & ecosystem readers** (lazy-imported on demand):
  - Nikon **`.nd2`** (`nd2`), Zeiss **`.czi`** (`czifile`), and `zarr` ecosystem interop via `pip install "fijera[formats]"`.
  - Leica **`.lif`** uses GPLv3 `readlif` via the separate, opt-in `pip install "fijera[lif-gpl]"` extra.
  - Imaris / HDF5 **`.ims` / `.h5`** (`h5py`) plus `scipy`, `dask`, `xarray`, `pandas`, and `anndata`
    via `pip install "fijera[science]"` (or `pip install "fijera[fast]"` for `scipy` + LZW `imagecodecs`).

Install the permissive vendor format backends from a checkout with:

```bash
pip install -e ".[formats]"
```
