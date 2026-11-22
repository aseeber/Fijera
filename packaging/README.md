# Packaging PyFiji

PyFiji is licensed under the MIT License (`LICENSE`) and ships Qt via `PySide6-Essentials`
under LGPLv3 (`licenses/NOTICE.md`, `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt`).
Per [ADR 0004](../docs/adr/0004-lgpl-compliance.md), standalone binaries are always built
as a **one-folder** (`COLLECT`) distribution so the Qt shared libraries stay replaceable on
disk, never as a one-file bundle.

## Python Wheel

The wheel backend is `hatchling` (configured in `pyproject.toml`). It packages both
`pyfiji` and the Fiji-compatible `ij` shim alongside `pyfiji/licenses/*` and `LICENSE`.

Using `pip`:

```bash
pip wheel --no-deps .
```

Using `hatch`:

```bash
hatch build
```

## Windows One-Folder Bundle (PyInstaller)

1. Install the optional packaging dependency:

   ```bash
   pip install -e ".[packaging]"
   ```

2. Validate the spec and required packaging paths (works without PyInstaller installed):

   ```bash
   python packaging/build_onefolder.py --check
   ```

3. Build the one-folder bundle:

   ```bash
   python packaging/build_onefolder.py
   ```

This invokes `PyInstaller --noconfirm --clean packaging/pyfiji.spec` and produces
`dist/pyfiji/pyfiji.exe` with `console=True` (so `--batch` output writes cleanly to stdout),
dynamically linked Qt libraries, and the required licence notices under `pyfiji/licenses/`.

Example headless invocation from the built folder:

```powershell
dist\pyfiji\pyfiji.exe --no-prefs --batch path\to\script.ijm
```

## Bundling LZW TIFF Support (`[codecs]`)

By default, `tifffile` decodes uncompressed, PackBits, and Deflate TIFFs natively and falls
back to Pillow's bundled `libtiff` for standard LZW pages. For full native LZW and
predictor codec coverage via `imagecodecs`, install the `codecs` extra in the build
environment before running PyInstaller:

```bash
pip install -e ".[packaging,codecs]"
python packaging/build_onefolder.py
```

`packaging/pyfiji.spec` detects `imagecodecs` automatically (via `importlib.util.find_spec`)
and collects its submodules, dynamic libraries, and data files into `dist/pyfiji/` so
standalone Windows distributions decode LZW TIFFs out of the box. Validation via
`python packaging/build_onefolder.py --check` continues to work even when neither
`pyinstaller` nor `imagecodecs` is installed.

## Microscope & Scientific Format Readers (`[formats]`)

Layer-B format readers (`pyfiji.ext.readers.install()`) wire into `Opener`'s
`HandleExtraFileTypes` seam and TIFF postprocessor registry:

- **Built-in readers** (included with baseline dependencies `tifffile`, `numpy`, `Pillow`):
  - **OME-TIFF** (`.ome.tif`, `.ome.tiff`) — enriches `Calibration` (`PhysicalSizeX/Y/Z`,
    units, `TimeIncrement`), hyperstack dimensions (`SizeC/Z/T`, `DimensionOrder`), and
    channel names from OME-XML whenever no overriding ImageJ header is present.
  - **NumPy** (`.npy`, `.npz`) — 2D/3D/hyperstack arrays into `ImagePlus`.
  - **Pillow formats** (`.bmp`, `.dib`, `.webp`).
- **Optional vendor microscope readers** (lazy-imported on demand):
  - Nikon **`.nd2`** (`nd2`)
  - Zeiss **`.czi`** (`czifile` or `pylibCZIrw`)
  - Leica **`.lif`** (`readlif`)
  - OME-NGFF **`.ome.zarr` / `.zarr`** (`zarr`)

Install the optional vendor format backends with:

```bash
pip install -e ".[formats]"
```
