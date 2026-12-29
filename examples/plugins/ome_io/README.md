# Virtual TIFF, OME-TIFF & OME-Zarr I/O (`ome_io`)

Cleanroom MITNC-1.0-licensed Python plugin for Fijera providing GUI, macro, and headless access to lazy O(1)-RAM `VirtualStack` reading (`fijera.api.open_image(..., virtual=True)`), calibrated OME-TIFF hyperstack export (`fijera.api.save_ome_tiff(...)`), and OME-NGFF `.ome.zarr` export (`fijera.api.save_ome_zarr(...)`).

## Commands Installed

All three commands appear under **`Plugins ▸ Fijera Examples`**:

- **`Open Virtual TIFF / OME-TIFF...`** — opens a single- or multi-page TIFF / OME-TIFF lazily via `TiffVirtualStack` with a configurable bounded LRU `cache_size` (default `4`), preserves physical calibration (`PhysicalSizeX/Y/Z`, `TimeIncrement`, channel names), and logs dimensions and calibration to `IJ.log`.
- **`Save as OME-TIFF...`** — exports the active 2D plane, 3D stack, or 5D `(T, Z, C, H, W)` hyperstack as a standards-compliant OME-TIFF with selectable compression (`None`, `deflate`, or `lzw` with `fijera[codecs]`), logging the output path and OME axes to `IJ.log`.
- **`Save as OME-Zarr...`** — exports the active 2D plane, 3D stack, or 5D `(T, Z, C, H, W)` hyperstack as an OME-NGFF `.ome.zarr` store (built into base Fijera, with optional `zarr` extra compressors via `fijera[formats]`) with configurable 2x spatial pyramid `Levels` (default `1`), logging the output path and NGFF axes to `IJ.log`.

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/ome_io` into `<imagej>/plugins/ome_io`. On startup, Fijera reads `pyfiji.config` and installs all three menu items under **`Plugins ▸ Fijera Examples`**.

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/ome_io
```

`pyproject.toml` declares `[project.entry-points."fijera.plugins"]` (`ome_io = "ome_io:get_plugins"`), which `fijera.ext.entry_points` discovers automatically.

## Usage

### From the GUI

- **Open lazily:** Click **`Plugins ▸ Fijera Examples ▸ Open Virtual TIFF / OME-TIFF...`**, choose a `.tif` / `.ome.tif` file, and set **`Cache_size`** (number of decoded slices retained in the LRU cache).
- **Save OME-TIFF:** Select an open image, click **`Plugins ▸ Fijera Examples ▸ Save as OME-TIFF...`**, choose an output path, and select **`Compression`** (`None`, `deflate`, or `lzw`).
- **Save OME-Zarr:** Select an open image, click **`Plugins ▸ Fijera Examples ▸ Save as OME-Zarr...`**, choose an output `.ome.zarr` path, and set **`Levels`** (`1` for full-resolution only, or `>= 2` for 2x spatial pyramids).

### From a macro, Python script, or `--batch`

```python
from fijera import api

# Save the active image as a deflate-compressed OME-TIFF
api.run(
    "Save as OME-TIFF...",
    "output_path=[/path/to/output.ome.tif] compression=deflate",
)

# Save the active image as a 2-level OME-NGFF .ome.zarr pyramid
api.run(
    "Save as OME-Zarr...",
    "output_path=[/path/to/output.ome.zarr] levels=2",
)

# Re-open lazily with a 4-slice LRU cache
api.run(
    "Open Virtual TIFF / OME-TIFF...",
    "file_path=[/path/to/output.ome.tif] cache_size=4",
)
```
