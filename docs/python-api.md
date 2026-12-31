# Fijera Python API, Headless CLI & Ecosystem Guide

Install with `pip install fijera` for headless scripting (`from fijera import api`) and
the `fijera` CLI. Add `pip install "fijera[gui]"` for the desktop app,
`pip install "fijera[formats]"` for optional `.nd2`/`.czi` readers,
`pip install "fijera[lif-gpl]"` to opt in to GPLv3 `readlif` for Leica `.lif` (OME-Zarr
reading and writing, plus `.lsm`, `.svs`, and `.qptiff` via `tifffile`, are built in),
`pip install "fijera[fast]"` for `scipy` acceleration + LZW TIFF codecs,
`pip install "fijera[science]"` for the scientific Python stack (`scipy`, `dask`, `xarray`,
`pandas`, `anndata`, `h5py` for `.ims`/`.h5`), or
`pip install "fijera[all]"` for the GUI, `scipy` acceleration, formats, and TIFF codecs. The legacy `pyfiji` namespace and CLI remain available as compatibility aliases.

`fijera.api` provides `247` public exports (`api.__all__`) across `42` cleanroom Layer-B modules, including a NumPy bridge (and NumPy 2.0 `__array__` + `with` context manager on `ImagePlus`), lazy virtual stack I/O with a bounded decoded-pixel cache (`TiffVirtualStack`, `ZarrVirtualStack`, chunk-aligned `to_dask` / `from_dask`, `to_xarray(lazy=True)`, `to_napari_layer(lazy=True)`), `npe2` Napari reader/writer plugin (`ext.napari_npe2`, `napari.yaml`), `SpatialData` bridge (`to_spatialdata`, `from_spatialdata` in `ext.spatialdata_bridge`), O(plane)-RAM streaming OME-TIFF and cloud-native OME-Zarr v0.4/v0.5 (`sharding_indexed`, `crc32c`, `blosc`/`zstd`, HCS plates via `open_ome_zarr_plate`/`save_ome_zarr_plate`, remote `.ome.zarr` URLs, `list_scenes` + `scene=`/`position=`), pyramidal `.svs`/`.qptiff`/TIFF `level=` reading, `.lsm` calibration/multi-position reading, optional `h5py` `.ims`/`.h5` reading, hyperstack splitting/merging/slicing/plane-wise streaming projection (`project_hyperstack`) & O(slab)-RAM overlap-tiled disk-streaming execution (`apply_tiled(..., out_path=...)`), metadata inspection, per-channel display round-tripping, multi-channel ROI quantification and line profiling, publication-ready composite RGB, montage & vector SVG figure rendering (`build_figure_svg`, `export_figure`), `.roi`/QuPath GeoJSON/Cellpose/OME-NGFF label annotations (`ext.annotations`), single-cell spatial neighborhoods & `to_anndata` (`obsm["spatial"]`) / `from_anndata` (`ext.single_cell`), plate/4PL/Z'/SSMD/heatmap assay QC (`ext.assay_qc`), bead PSF & chromatic calibration (`ext.optics`), Jaqaman split/merge tracking (`allow_splits`, `allow_merges`, `max_split_distance`, `max_merge_distance`, `max_gap_distance`, `spacing`) & TrackMate XML import, Napari/`xarray`/`pandas` interop, 3D morphology, spectral unmixing & FRET/FRAP kinetics, 2D/3D grid & stage-position stitching (`order_tiles_grid`, `stitch_grid`, `stitch_stage_positions`) & calibrated `warp_affine_2d`/rigid alignment, filament/skeleton analysis, 2D/3D cell & nuclear segmentation (`segment_nuclei_3d`, `segment_cytoplasm_3d`) & spatial statistics, 2D optical flow/PIV & elastic registration, Single-Molecule Localization Microscopy (SMLM), kymograph/radial/orientation profiling, 3D volume resampling/projection/reslicing, edge-preserving denoising & EDOF, time-series bleach/deflicker & calcium/voltage transient analysis, brightfield pathology stain unmixing & H-score, 2D/3D local thickness & trabecular/Sholl/fractal morphometry, trainable pixel/object classification, Fourier destriping, *à trous* wavelets, Gabor filter banks, phasor analysis & TIE phase retrieval, declarative headless pipelines, process-parallel headless folder batch processing (`workers=`, `scene=`, `all_scenes=`, `env_vars=`), opt-in GUI bioimaging plugin suite (`ext.bioimaging_plugins`), zero-Qt Jupyter/IPython display (`show_notebook`), offline synthetic sample datasets, QUAREP-LiMi-aligned reproducibility reporting (`record_provenance`, `ProvenanceRecorder.to_pipeline_yaml()`, `session_info`/`export_report` `clock=`, `format_citation`, `generate_methods_text`), macro running & step-tracing (`run_macro`, `debug_macro`), and synchronous command execution without launching a JVM or requiring a display.

> **Reference & guides:** For the complete signature reference covering all `247` exports, see [`api-reference.md`](api-reference.md). For runnable end-to-end scripts, see [`cookbook.md`](cookbook.md). For all CLI flags (including `--convert`, `--list-steps`, `--with-bioimaging`, `--cite`, `--to-python`, `--trace`, `--workers`), see [`cli-reference.md`](cli-reference.md). For containers & HPC, see [`hpc-containers.md`](hpc-containers.md).

> **Scripting surfaces:** this document is the reference for the native `fijera.api` surface.
> For ImageJ `.ijm` macros, Fiji-style `from ij import ...` Python scripts (`ij`, `ij.process`,
> `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`, `ij.plugin.filter`, `ij.plugin.frame`), and how
> to mix all three in one script, see [`docs/scripting.md`](scripting.md).

---

## 1. Core `fijera.api` Workflows

### NumPy memory sharing with `ImagePlus` (`to_numpy` / `from_numpy`)

`api.from_numpy` shares storage with native `uint8`, `uint16`, and `float32`
grayscale arrays, including transposed, sliced, and reversed views. Edits to
shared pixels are visible through both the array and the `ImagePlus`.

```python
import numpy as np
from fijera import api
from fijera.ij1.calibration import Calibration

# Wrap a 2D array, 3D stack (N, H, W), or 5D hyperstack (T, Z, C, H, W)
cal = Calibration()
cal.pixel_width = 0.325
cal.pixel_height = 0.325
cal.set_unit("µm")

raw = np.random.randint(0, 4096, size=(2, 5, 2, 128, 128), dtype=np.uint16)
imp = api.from_numpy(raw, title="nuclei_hyper.tif", calibration=cal)

# Keep the T, Z, C axes for a view of the backing array
view_5d = api.to_numpy(imp, hyperstack=True)   # shape: (2, 5, 2, 128, 128)
assert np.shares_memory(view_5d, raw)

# RGB input is packed into a new buffer. The returned view shares that buffer.
rgb = np.zeros((64, 64, 3), dtype=np.uint8)
rgb_imp = api.from_numpy(rgb, title="rgb.tif", rgb=True)
rgb_view = api.to_numpy(rgb_imp)               # shape: (64, 64, 3)
```

With `copy=False` (the default), `to_numpy` shares in-memory pixel storage when the
requested layout permits it. By default it flattens T, Z, and C into a plane axis
with channels changing fastest. That flattening can copy if the strides cannot
represent a single plane stride. `hyperstack=True` retains the native axes for a
view of in-memory pixels. Use `copy=True` for independent pixels. Converting a
virtual stack materializes it in full unless you pass a 1-based `slice_index`.

`from_numpy` accepts grayscale arrays shaped `(H, W)`, `(N, H, W)`, or
`(T, Z, C, H, W)`. With `rgb=True`, append a trailing axis of three RGB or four
RGBA components. RGB packing allocates and discards input alpha. Grayscale dtype
conversions also allocate. Other integer and floating dtypes convert to `float32`
and boolean masks become `uint8` with values 0 and 255. Unsupported grayscale
dtypes such as complex or object raise `TypeError`, and unsupported shapes raise
`ValueError`. For a grayscale `(Z, C, H, W)` array, add a leading singleton T axis
or pass explicit `axes="ZYX"` / `"CZYX"` / `"TCYX"` / `"TCZYX"` to `from_numpy(..., axes=..., channel_names=..., channel_colors=...)` and `to_numpy(..., axes=...)`.

### Physical Calibration & Channel Metadata (`get_calibration` / `set_calibration`)

Inspect or update spatial/temporal/intensity calibration and channel labels on any `ImagePlus` without constructing `Calibration` objects by hand:

```python
from fijera import api

api.set_calibration(
    imp,
    pixel_width=0.325,
    pixel_height=0.325,
    pixel_depth=1.5,
    frame_interval=2.5,
    unit="µm",
    time_unit="s",
    value_unit="AU",
    origin=(0.0, 0.0, 0.0),
    channel_names=["DAPI", "GFP"],
)
cal_info = api.get_calibration(imp)
print(cal_info["axes"], cal_info["scale"], cal_info["channel_names"])
```

### Lazy Virtual Stacks, OME-TIFF & Cloud-Native OME-Zarr I/O (`open_image`, `inspect_metadata`, `save_ome_tiff`, `save_ome_zarr`)

The [calibrated headless quickstart](https://github.com/aseeber/Fijera/blob/main/README.md#3-calibrated-headless-workflow-fijeraapi)
shows a complete OME-TIFF round trip using the base install.

Open large multi-page TIFF and OME-TIFF stacks lazily with `virtual=True`, write calibrated 2D/3D/5D OME-TIFF files with `save_ome_tiff`, and export multi-scale `.ome.zarr` pyramids with `save_ome_zarr`. Fijera includes a built-in pure-Python OME-Zarr reader and writer in the base install (no `fijera[formats]` needed). It writes OME-NGFF v0.4 (`zarr_format=2`, the default) or OME-NGFF v0.5 (`zarr_format=3`, which preserves `dimension_names` and explicit chunking/codecs), and rolls back a staged write on failure. CI also exercises the optional `zarr>=2.16,<3` and `zarr>=3,<4` packages. The `fijera._alias` compatibility imports are order-independent, and `fijera --doctor` reports native OME-Zarr support.

Fijera tries the built-in reader first for local and HTTP(S) OME-Zarr stores,
including support for OME-NGFF v0.5 `sharding_indexed` and `crc32c`. Some codecs,
such as Zstd, may need an optional backend. The fallback for remote stores that
need extra codecs uses `zarr` and `fsspec`. The same packages handle cloud URLs
such as `s3://` and `gs://` with the corresponding `s3fs` or `gcsfs` driver.

```python
from fijera import api

# Save calibrated 5D hyperstack as Deflate-compressed OME-TIFF
# compression supports None / "uncompressed", "deflate" / "zlib", or "lzw".
# Writing "lzw" requires imagecodecs (included in fijera[codecs]).
api.save_ome_tiff(
    imp,
    "output.ome.tif",
    compression="deflate",
    channel_names=["DAPI", "GFP"],
)

# Export as a cloud-native 3-level OME-NGFF v0.4 pyramid (built in; zarr_format=3 gives v0.5)
# Supports pyramid_levels= (alias for levels=), downsample_mode="mean"|"max", and zarr_format=2|3
api.save_ome_zarr(imp, "out.ome.zarr", pyramid_levels=3, downsample_mode="mean", zarr_format=2)

# Inspect metadata without loading pixel cubes
meta = api.inspect_metadata("out.ome.zarr")
print(meta["format"], meta["shape"], meta["pyramid_levels"])

# Open lazily via TiffVirtualStack without loading the full pixel cube
with api.open_image("output.ome.tif", virtual=True) as vimp:
    print(vimp.n_channels, vimp.n_slices, vimp.n_frames, vimp.calibration.unit)
    # Adjust bounded LRU cache size if needed (default is 4 slices)
    vimp.planes.cache_size = 8
    # Read a single 1-based slice
    plane = api.to_numpy(vimp, slice_index=1)
```

With `api.open_image(path, virtual=True)`, the TIFF stack's fixed-size LRU plane cache
bounds decoded pixel RAM at O(1) in stack depth for a fixed plane size. Per-plane TIFF
image file directory (IFD) and slice-label metadata scale linearly with stack depth.
Opening the stack may warm plane 1. Each later cache miss decodes one plane on demand.
`python benchmarks/api_bench.py --scaling` observed two decodes at each of 8, 64 and
256 planes, one at open and one for the uncached request.

For eager loading across TIFF, OME-TIFF, OME-Zarr, `.lsm`, `.svs`, `.qptiff`, `.nii`/`.nii.gz`, `.mrc`/`.map`, `.nrrd`, `.npy`/`.npz`, PNG/JPEG/BMP/WebP, optional `h5py` formats (`.ims`, `.h5` via `pip install "fijera[science]"`), or optional vendor formats (`fijera[formats]` for `.nd2` and `.czi`, or `fijera[lif-gpl]` for Leica `.lif`), call `api.open_image(path)` with `virtual=False` (the default). Use `api.list_scenes(path)` to inspect multi-scene/multi-position containers via header-only reads and pass `scene=` or `position=` to `open_image(...)`. Use `api.open_ome_zarr_plate(...)` / `api.save_ome_zarr_plate(...)` for HCS plates, and `virtual=True` on `.ome.zarr` stores for chunk-LRU `ZarrVirtualStack` access. Multiscale OME-Zarr stores, pyramidal `.svs`/`.qptiff`/TIFF files, and Imaris `.ims` files can be opened at any pyramid level directly via `api.open_image(path, level=1)`.

### Hyperstacks, Channel Display, ROI Quantification, Line Profiles & Montages

Manipulate multi-dimensional hyperstacks, round-trip per-channel display settings (OME-Zarr `omero` & OME-TIFF `Channel.Color`), quantify multi-channel ROIs or line profiles, and render publication-ready composite RGB frames and channel montages:

```python
from fijera import api

# Hyperstack splitting, merging, slicing, and Z/T projection
channels = api.split_channels(imp)
merged = api.merge_channels(
    channels,
    channel_names=["DAPI", "GFP"],
    colors=["cyan", "green"],
    display_ranges=[(100.0, 2500.0), (50.0, 1800.0)],
    mode="composite",
)
sub = api.slice_hyperstack(merged, c=[0, 1], z=slice(0, 3), t=0)
mip = api.project_hyperstack(sub, axis="z", method="max")

# Configure per-channel color, display range, and name (preserved on save_ome_zarr / save_ome_tiff)
api.set_channel_display(mip, 0, color=(0, 255, 255), display_range=(120.0, 2400.0), name="DAPI")

# Multi-channel ROI quantification (optional CSV export) and calibrated line profiles
roi_rows = api.measure_rois(mip, labels, channels=[0, 1], csv_path="roi_quant.csv")
profile = api.line_profile(mip, [(16.0, 16.0), (16.0, 96.0)], line_width=3, channels=[0, 1])

# Publication-ready composite RGB and labeled channel montage with optional scale bar
comp_rgb = api.render_composite_rgb(mip, percentiles=(1.0, 99.5))
montage_rgb = api.build_channel_montage(
    mip, include_merge=True, layout="row", gap_px=4, scale_bar_length=20.0
)
```

For a hyperstack with temporal calibration, `slice_hyperstack(..., t=...)`
accepts a uniform nonzero stride in either direction. For example,
`t=slice(None, None, -2)` reverses every other frame and doubles the positive
`frame_interval`. Nonuniform or repeated frame indices raise `ValueError`
when the stack has a calibrated frame interval.

The ND2, CZI, and LIF readers preserve time, depth, channel, and spatial axes. For
multi-scene/multi-position containers, inspect available scenes with
`api.list_scenes(path)` and open one directly with `api.open_image(path, scene=...)` or
`position=...` (non-singleton excess dimensions or duplicate non-singleton axes outside
the selected scene still raise `ValueError`). `virtual=True` opens TIFF, OME-TIFF, and
OME-Zarr (`ZarrVirtualStack`) lazily without loading the full cube. `.ims` and `.h5` are
supported via optional `h5py` in `pip install "fijera[science]"`; formats such as `.vsi`,
`.oir`, `.ndpi`, and `.sld` have no Fijera reader.
For NIfTI data with a non-singleton sixth or seventh dimension, select the volume
before importing. The NIfTI reader takes the first index on axes beyond the fifth.

Write calibrated 3D/4D bioimaging volumes directly in pure Python (no `nibabel`/`mrcfile`/`pynrrd` required):

```python
from fijera import api

api.save_nifti(imp, "volume.nii.gz")          # NIfTI-1 (.nii or gzipped .nii.gz)
api.save_mrc(imp, "density.mrc")              # MRC2014 / CCP4 (.mrc / .map)
api.save_nrrd(imp, "volume.nrrd", encoding="gzip")  # NRRD0004 (raw / gzip / ascii)
reopened = api.open_image("volume.nii.gz")
```

### ROI ↔ Mask, Labels ↔ ROIs & `ResultsTable` ↔ Dicts + Running Commands

```python
from fijera import api
from fijera.ij1.ij import IJ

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

Load deterministic, zero-network synthetic bioimaging datasets alongside programmatic ground truth (`fijera.ext.samples.sample_ground_truth`) for tests, tutorials, and benchmarks:

```python
from fijera import api
from fijera.ext.samples import sample_ground_truth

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

### QUAREP-LiMi Reproducibility Reporting (`session_info` / `export_report`) & HTML QC Reports (`export_qc_report` / `build_qc_montage`)

Capture environment provenance, dependency versions, `CITATION.cff` metadata, and image calibration/channel/LUT metadata into a deterministic UTF-8 JSON report, or generate self-contained HTML QC contact sheets with embedded PNG montages, SVG intensity histograms, and optional BIDS-Microscopy `.bids.json` sidecars:

```python
from fijera import api
from fijera.ext.reproducibility import image_metadata

info = api.session_info()
meta = image_metadata(cells)
report_path = api.export_report(
    "analysis_report.json",
    images=[blobs, cells],
    extra={"workflow": "nuclei_and_coloc", "threshold_method": "Otsu"},
)

montage = api.build_qc_montage([blobs, cells], cols=2, tile_size=128)
qc_html = api.export_qc_report(
    [("blobs", blobs), ("cells", cells)],
    "qc_report.html",
    include_bids_json=True,
)
```

### 3D Object Analysis, Registration, Colocalization, Tracking & Deconvolution

`analyze_objects_3d` and `measure_objects_3d` accept spacing and a pixel-index
`origin` in array order `(Z, Y, X)` or `(Y, X)` for 2D. `set_calibration`
uses XYZ order. Omitted values come from the mask or labels `ImagePlus`, then
the intensity `ImagePlus`. For uncalibrated arrays the defaults are unit
spacing and zero origin. Physical centroids use `(index - origin) * spacing`.

Pass `is_labels=True` to `analyze_objects_3d` when the input already contains
integer IDs. The returned labels retain their dtype and exact IDs, including
large unsigned integers. Floating-point and Boolean arrays raise `ValueError`.
Use `0` for background and positive IDs for objects.

Both functions accept `ImagePlus` and NumPy arrays.

```python
from fijera import api
from fijera.ext.registration import apply_shift

# 3D connected components, anisotropic EDT, watershed & object measurements
labels, n_obj = api.label_objects_3d(mask_3d, connectivity=26)
edt = api.distance_transform_3d(imp_mask_3d)
ws_labels, n_ws = api.watershed_3d(imp_mask_3d, min_distance=2.0)
_, rows = api.analyze_objects_3d(imp_mask_3d, intensity=imp_3d, watershed=True)
rows_raw = api.measure_objects_3d(
    ws_labels, spacing=(1.5, 0.325, 0.325), unit="µm", origin=(2.0, 0.0, 0.0)
)

# Subpixel translation estimation & stack/hyperstack registration
dy, dx = api.estimate_shift(ref_2d, mov_2d, upsample_factor=10)
shifted = apply_shift(mov_2d, (dy, dx))
aligned_imp, shifts = api.register_stack(drift_imp, reference="first")

# Dual-channel colocalization (Pearson r, Manders M1/M2/tM1/tM2, Costes, Li's ICQ)
r = api.pearson_r(ch1, ch2)
m1, m2 = api.manders_coefficients(ch1, ch2, threshold1=10.0, threshold2=10.0)
t1, t2, slope, intercept = api.costes_threshold(ch1, ch2)
coloc = api.colocalize(ch1, ch2, costes_randomizations=200, seed=0)   # see note below

# LoG/DoG spot detection & LAP particle tracking
spots = api.detect_spots(timelapse_imp, radius=2.0, threshold=5.0, method="log")
tracks = api.link_tracks(spots, max_distance=8.0, max_gap_frames=1)
tracks_e2e = api.track_spots(timelapse_imp, radius=2.0, max_distance=8.0, min_track_length=3)

# PSF models, Richardson-Lucy / Wiener deconvolution & illumination shading correction
psf_g = api.gaussian_psf((15, 15), sigma=1.5)
psf_a = api.airy_psf((21, 21), wavelength_nm=520.0, na=1.4, pixel_size_nm=65.0)
deconv_rl = api.deconvolve_rl(imp, psf_g, iterations=15, tv_weight=0.01)
deconv_w = api.deconvolve_wiener(imp, psf_a, balance=0.01)
flat = api.shading_correction(imp, poly_order=2)
```

> **`colocalize()` and the Costes p-value.** `costes_randomizations` defaults to `0`, so the
> Costes randomization test does **not** run unless you ask for it: on a default call the
> returned `costes_p_value` is `None` (or `NaN` where the result is packed into a float array),
> which means "not computed", not "not significant". Pass `costes_randomizations=200` (Costes
> et al. 2004's usual count) together with a fixed `seed` for a reproducible p-value. The
> randomization is the expensive part of the call, which is why it is opt-in.

### Fiji Jython Scripts, Macro Extensions & `.ijm` → Python Translation

Run Fiji-style Python scripts with an isolated `ij` shim and `#@` SciJava parameters, expose Python functions to `.ijm` macros via `Ext.*`, or translate recorded `.ijm` macros to `fijera.api` Python code:

```python
from fijera import api
from fijera.ext.scripting import unregister_python_extensions

res = api.run_fiji_python(
    "#@ int(value=3) scale\n#@output doubled\ndoubled = scale * 2\n"
)
py_code = api.macro_to_python('run("Gaussian Blur...", "sigma=1.5");')

api.register_python_extensions({"add_nums": lambda a, b: float(a) + float(b)})
# Inside .ijm macros: Ext.install("PythonExtensions"); s = Ext.add_nums(2, 3);
unregister_python_extensions()
```

### 3D Morphology, Spectral/FRET/FRAP, Stitching, Filaments & Cell Segmentation

Pure-NumPy display-free image processing, biophysical kinetics, and spatial statistics on `ImagePlus` or `np.ndarray`:

```python
from fijera import api

# 3D morphology, topology cleanup, spatial filtering & surface/shape descriptors
opened = api.opening_3d(vol_3d, radius=1)
closed = api.closing_3d(opened, radius=1)
eroded = api.erode_3d(vol_3d, radius=1)
dilated = api.dilate_3d(vol_3d, radius=1)
tophat = api.tophat_3d(vol_3d, radius=2)
filled = api.fill_holes_3d(mask_3d, connectivity=6)
interior = api.clear_border_3d(filled, buffer_size=0)
smoothed = api.gaussian_filter_3d(vol_3d, sigma=(1.0, 1.5, 1.5))
denoised = api.median_filter_3d(vol_3d, size=3)
morph_rows = api.analyze_morphology_3d(labels_3d, intensity=vol_3d, voxel_size=(1.5, 0.325, 0.325))

# Spectral unmixing, FRET bleed-through & efficiency, and FRAP / lifetime kinetics
unmixed, rms = api.unmix_spectral(spectral_stack, mixing_matrix, method="nnls")
fc = api.correct_bleedthrough(donor, acceptor, fret, donor_bt=0.25, acceptor_bt=0.1)
eff_map, eff_stats = api.compute_fret_efficiency(donor_pre, donor_post, mode="acceptor_photobleaching")
frap = api.fit_frap_recovery(times, intensities, pre_bleach=100.0)
frap.param_stderr          # per-parameter 1-sigma standard errors from the fit covariance
decay = api.fit_exponential_decay(times, decay_curve, components=2)

# 2D grid stitching, affine warping & rigid stack alignment
stitched = api.stitch_grid([[tile_00, tile_01], [tile_10, tile_11]], overlap=0.15, blend="linear")
angle_deg, dy, dx, mat_2x3 = api.estimate_rigid_transform(ref_2d, mov_2d)
warped = api.warp_affine_2d(mov_2d, mat_2x3)
aligned_imp, transforms = api.register_rigid_stack(stack_imp, reference_index=0)

# Filaments, vesselness, 2D skeleton graph & shortest-path tracing
vessels = api.frangi_vesselness(img_2d, sigmas=(1.0, 2.0, 3.0))
tubed = api.tubeness_filter(img_2d, sigma=1.5)
skel = api.skeletonize_2d(binary_2d)
graph = api.analyze_skeleton(skel, pixel_size=0.325)
path, cost = api.trace_filament(img_2d, start=(8, 8), end=(48, 52), ridge_sigma=1.5)

# Cell/nuclei segmentation, translocation ratios, GLCM texture & Ripley's K
nuc_labels = api.segment_nuclei(dapi_2d, min_distance=5, sigma=1.0, min_area=15)
cell_labels, cyto_labels = api.segment_cytoplasm(nuc_labels, cyto_2d, max_radius=12.0, method="watershed")
ratios = api.measure_nuc_cyto_ratio(gfp_2d, nuc_labels, cyto_labels, background=10.0)
texture = api.glcm_features(dapi_2d, distances=(1, 2), levels=32)
k_vals, l_minus_r = api.ripley_k(centroids_yx, radii=[5.0, 10.0, 20.0], bounds=(0.0, 256.0, 0.0, 256.0))
```

### Declarative Headless Pipelines (`load_pipeline` / `validate_pipeline` / `run_pipeline`)

Load, validate, and execute JSON or YAML-subset bioimaging workflows with `${var}` interpolation, `${step_id}` dependency wiring, dynamic `api.<name>` steps, and SHA-256 provenance reports:

```python
from fijera import api

spec = api.load_pipeline("workflow.yaml")
errors = api.validate_pipeline(spec, variables={"input_path": "nuclei.tif", "out_path": "report.json"})
assert not errors
result = api.run_pipeline(
    spec,
    variables={"input_path": "nuclei.tif", "out_path": "report.json"},
    report_path="provenance.json",
)
print(result.elapsed_ms, result.artifacts)
```

### Optical Flow, PIV, Kinematics & Elastic Stack Registration

Pure-NumPy dense motion estimation, cross-correlation Particle Image Velocimetry (PIV), continuum flow invariants, and non-rigid stack alignment:

```python
from fijera import api

flow_lk = api.optical_flow_lk(frame0, frame1, window_radius=4, sigma=1.0)
flow_hs = api.optical_flow_hs(frame0, frame1, alpha=1.0, n_iter=100)
flow_pyr = api.optical_flow_pyramid(frame0, frame1, method="lk", levels=3)
piv = api.piv_flow(frame0, frame1, block_size=16, overlap=8, upsample=True)

warped = api.warp_flow_2d(frame1, flow_pyr, order=1, mode="edge")
kin = api.flow_kinematics(flow_pyr, pixel_size=0.325, dt=1.0)
print(kin.mean_speed, kin.divergence.shape, kin.curl.shape)

aligned_imp, flows = api.register_elastic_stack(
    timelapse_imp, reference_index=0, method="lk", mode="reference"
)
```

### Single-Molecule Localization Microscopy (`smlm`)

Sub-pixel 2D Gaussian PSF fitting, multi-frame detection, blinking merging, Redundant Cross-Correlation (RCC) drift correction, super-resolution rendering, and Fourier Ring Correlation (FRC):

```python
from fijera import api

single = api.fit_gaussian_emitter_2d(patch_2d, initial_sigma=1.3, method="mle")
emitters = api.localize_emitters(smlm_imp, sigma_psf=1.3, threshold_factor=3.0, method="lsq")
merged = api.merge_blinking_emitters(emitters, max_distance=1.0, max_off_frames=1)
corrected, drift_xy = api.correct_smlm_drift(merged, n_bins=5, pixel_size_hist=0.25)

sr_img = api.render_superres(corrected, shape=(256, 256), pixel_size=0.1, mode="gaussian")
frc = api.fourier_ring_correlation(corrected, pixel_size=0.1, threshold="1/7")
print(frc.resolution, frc.nyquist_resolution)
```

### Kymograph, Radial, Azimuthal & Structure-Tensor Profiling

Thick-polyline kymograph generation, directional transport velocity estimation, radial/azimuthal sector profiles, and 2D/3D fiber orientation & directionality distributions:

```python
from fijera import api

kymo = api.build_kymograph(timelapse_imp, [(10.0, 8.0), (10.0, 56.0)], line_width=3, summary="mean")
vel = api.estimate_kymograph_velocities(kymo, pixel_size=0.16, frame_interval=0.5)
print(vel.dominant_velocity, vel.forward_fraction, vel.reverse_fraction)

rad = api.radial_profile(img_2d, center=(32.0, 32.0), bin_width=1.0, statistic="mean")
angles, az_vals = api.azimuthal_profile(img_2d, center=(32.0, 32.0), r_min=2.0, n_bins=36)

ori = api.structure_tensor_orientation(fiber_2d_or_3d, sigma=1.5, degrees=True)
dir_res = api.directionality_histogram(ori, n_bins=90, weight_by_coherency=True)
print(dir_res.dominant_angle_deg, dir_res.order_parameter)
```

### 3D Volume Resampling, Orthogonal Views, Projections & Oblique Reslicing

Isotropic/arbitrary trilinear 3D resampling, orthogonal slice extraction and composite layouts, angled ray projections, Z-depth color coding, and arbitrary oblique plane slicing:

```python
from fijera import api

iso_imp = api.make_isotropic_3d(zstack_imp, order=1)
resampled = api.resample_volume_3d(zstack_imp, scale_factors=(2.0, 1.0, 1.0), order=1)

slices = api.extract_ortho_slices(zstack_imp, isotropic=True)
ortho_imp = api.compose_ortho_view(zstack_imp, gap=4, crosshair=True, isotropic=True)

proj = api.project_volume_3d(zstack_imp, angle_deg=30.0, axis="y", mode="max")
depth_rgb = api.depth_coded_projection(zstack_imp, colormap="fire", mode="max")
oblique = api.reslice_oblique_3d(
    zstack_imp, origin=(8.0, 32.0, 32.0), normal=(1.0, 0.0, 1.0), output_shape=(48, 48)
)
```

### Edge-Preserving Denoising & Extended Depth of Field (`denoise`)

Bilateral smoothing, Perona-Malik anisotropic diffusion, integral-image non-local means, Generalized Anscombe variance-stabilizing Poisson-Gaussian denoising, and multi-focus stack fusion:

```python
from fijera import api

bilat = api.bilateral_filter_2d(noisy_imp, sigma_spatial=2.0)
diffused = api.anisotropic_diffusion_2d(noisy_imp, n_iter=15, kappa=20.0, gamma=0.15, option=1)
nlm = api.non_local_means_2d(noisy_imp, patch_radius=2, search_radius=5)
poisson_clean = api.anscombe_denoise(noisy_imp, gain=1.0, read_noise=2.0, method="nlm")

all_in_focus, height_map = api.extended_depth_of_field(
    multifocus_imp, method="laplacian", window_size=5, smooth_height_sigma=1.0
)
```

### Time-Series Bleach Correction, Deflickering & Calcium/Voltage Analysis (`timeseries`)

Photobleaching correction (`"simple_ratio"`, `"exponential"`, `"histogram_match"`), frame-to-frame excitation deflickering, annular neuropil-corrected ROI trace extraction, baseline `F0` and `dF/F0`, MAD/hysteresis transient event detection, AR(1) FISTA spike deconvolution, and lagged trace cross-correlation:

```python
from fijera import api

bleach = api.correct_bleaching(timelapse_imp, method="exponential")
stable = api.deflicker_stack(bleach.corrected, mode="multiplicative", smooth_window=5)
extracted = api.extract_roi_traces(stable, label_map_2d, neuropil_radius=4, neuropil_gap=2)
dff_res = api.compute_dff(extracted["corrected"], method="rolling_percentile", window=31)
events = api.detect_transients(dff_res["dff"], onset_sigma=3.0, frame_rate_hz=10.0)
ca_fit, spikes = api.deconvolve_calcium_ar1(dff_res["dff"], decay_tau_frames=8.0, lam=0.1)
corr = api.correlate_traces(dff_res["dff"], max_lag=5)
```

### Brightfield Pathology, Stain Deconvolution, Normalization & H-Score (`pathology`)

Beer-Lambert RGB ↔ optical density conversion, Ruifrok & Johnston stain unmixing and single-stain RGB rendering, Macenko SVD stain vector estimation and normalization, Reinhard `l-alpha-beta` color transfer, tissue foreground gating, and clinical H-score quantification (`0..300`):

```python
from fijera import api

od = api.rgb_to_optical_density(rgb_img)
rgb_back = api.optical_density_to_rgb(od)
unmixed = api.unmix_stains(rgb_img, stain="H-DAB", nonneg=True)
dab_rgb = api.reconstruct_stain_rgb(unmixed.concentrations[1], unmixed.stain_matrix[1])

vectors = api.estimate_stain_vectors_macenko(rgb_img)
norm_macenko = api.normalize_stain_macenko(rgb_img, reference=ref_rgb)
norm_reinhard = api.normalize_color_reinhard(rgb_img, ref_rgb)
tissue_mask = api.segment_tissue_foreground(rgb_img, min_area=64)
hscore = api.quantify_stain_hscore(rgb_img, nuclei_labels, stain="H-DAB")
```

### 2D/3D Local Thickness, Topology, Trabecular, Sholl & Fractal Morphometry (`morphometry`)

Hildebrand & Rüegsegger maximal-inscribed disk/sphere local thickness, exact 2D/3D Euler-Poincaré characteristic, 3D trabecular metrics (`BV/TV`, `Tb.Th`, `Tb.Sp`, `Conn.D`, `DA`), Mean Intercept Length (MIL) fabric anisotropy, 2D/3D Sholl arborization profiling, and box-counting fractal dimension & gliding-box lacunarity:

```python
from fijera import api

thick_2d = api.local_thickness_2d(mask_2d, spacing=(0.5, 0.5))
thick_3d = api.local_thickness_3d(vol_3d, spacing=(1.0, 0.5, 0.5))
chi = api.euler_characteristic(vol_3d, connectivity=26)
tb = api.trabecular_metrics(vol_3d, spacing=(0.5, 0.5, 0.5))
mil = api.anisotropy_mil(vol_3d, n_orientations=26)
sholl = api.sholl_analysis(arbor_mask, origin=(32.0, 32.0), r_step=2.0)
frac = api.fractal_lacunarity(mask_2d, min_box=2, num_scales=8)
```

### Multi-Scale Pixel & Object Classification (`classify`)

Pure-NumPy multi-scale feature extraction (`gaussian`, `gradient`, `laplacian`, `dog`, `hessian`, `structure`), Random Forest pixel classification from sparse scribbles or ROIs, tabular `ResultsTable`/dict object classification, and pickle-free JSON model serialization:

```python
from fijera import api

feat2d, names2d = api.extract_pixel_features_2d(img_2d, sigmas=(1.0, 2.0, 4.0))
feat3d, names3d = api.extract_pixel_features_3d(vol_3d, sigmas=(1.0, 2.0))
px_model = api.train_pixel_classifier(img_2d, scribble_labels, n_trees=25)
probs = api.predict_pixel_probabilities(px_model, img_2d)
pred_labels = api.predict_pixel_labels(px_model, img_2d, min_confidence=0.6)

obj_model = api.train_object_classifier(results_table, object_classes, n_trees=30)
obj_preds, obj_probs = api.predict_object_classes(obj_model, results_table, return_probabilities=True)
model_json = api.classifier_to_json(px_model, path="pixel_model.json")
reloaded = api.classifier_from_json("pixel_model.json")
```

### Fourier Destriping, *À Trous* Wavelets, Gabor, Phasors & TIE Phase (`fourier`)

Smooth 2D FFT bandpass filtering, rotated directional curtain destriping, B3-spline *à trous* wavelet decomposition/reconstruction and MAD thresholding, multi-orientation complex Gabor filter banks, FLIM/spectral harmonic phasor projection & gating, and Transport-of-Intensity Equation (TIE) quantitative phase retrieval:

```python
from fijera import api

bp = api.bandpass_filter_2d(img_2d, filter_large=40.0, filter_small=3.0)
destriped = api.destripe_fourier_2d(img_2d, angle_deg=0.0, sigma_perp=3.0)
details, residual = api.atrous_decompose_2d(img_2d, scales=4)
reconstructed = api.atrous_reconstruct_2d(details, residual)
denoised_wav = api.wavelet_denoise_2d(img_2d, scales=4, k_sigma=3.0, mode="soft")
gabor = api.gabor_filter_bank_2d(img_2d, orientations=8, wavelengths=(4.0, 8.0, 16.0))

phasor = api.compute_phasor(flim_stack, harmonic=1, frequency_mhz=80.0)
gated_mask = api.select_phasor_region(phasor, center_g=0.5, center_s=0.5, radius=0.15)
phasor.var_g, phasor.var_s # per-pixel variance of the g and s coordinates
phase = api.retrieve_phase_tie(below_focus, in_focus, above_focus, dz=1.0, pixel_size_um=0.5)
```

> **Uncertainties travel with the results.** `PhasorResult` carries `var_g` and `var_s`, the
> per-pixel variances of the phasor `g` and `s` coordinates, so a phasor cloud can be weighted
> or thresholded by how well determined each point is rather than by intensity alone.
> `FrapFitResult` carries `param_stderr`, the 1-sigma standard error of each fitted parameter
> (mobile fraction, `tau`, plateau), so a recovery time can be quoted with an error bar instead
> of as a bare number.

### Cleanroom Annotations, Single-Cell Spatial, Assay QC, Optics & Jupyter Display (`ext/annotations`, `single_cell`, `assay_qc`, `optics`, `display`)

Tier 1–3, post-Tiers-1–3, Wave 1, Wave 2, and Wave 3 additions are part of the current `247`-export API across `42` cleanroom Layer-B modules (including 3D `segment_nuclei_3d`/`segment_cytoplasm_3d`, serpentine/3D/stage stitching `order_tiles_grid`/`stitch_stage_positions`, chunk-aligned Dask `from_dask`, AnnData `obsm["spatial"]`/`from_anndata`, `SpatialData` `to_spatialdata`/`from_spatialdata`, `npe2` Napari reader/writer plugin `ext.napari_npe2`, O(slab)-RAM disk-streaming `apply_tiled(..., out_path=...)`, plane-wise virtual-stack projection (`project_hyperstack`), vector SVG `build_figure_svg`/`export_figure`, `ProvenanceRecorder.to_pipeline_yaml()`, opt-in `ext.bioimaging_plugins`, and opportunistic `scipy.ndimage` acceleration when installed in `analysis3d`, `morphology3d`, `segmentation`, and `denoise`):

```python
from fijera import api

# 1. Cleanroom annotations: .roi / RoiSet.zip, QuPath GeoJSON, Cellpose *_seg.npy, OME-NGFF labels
rois = api.load_rois("RoiSet.zip")
geojson = api.rois_to_geojson(rois)
api.save_ome_zarr_labels(labels, "out.ome.zarr", name="nuclei", pyramid_levels=2)
data, layer_kwargs, layer_type = api.to_napari_layer(rois, layer_type="shapes")

# 2. Single-cell spatial & high-content assay QC
rel = api.relate_objects(cell_labels, nuc_labels)
spot_rows = api.assign_spots_to_cells(spots, cell_labels, nuclei_labels=nuc_labels)
cell_rows = api.measure_objects(cells, cell_labels, channels=[0, 1])
adata = api.to_anndata(cell_rows)  # requires anndata (fijera[science])
zp = api.z_prime_factor(pos_vals, neg_vals)
fit4 = api.fit_dose_response_4pl(doses, responses)
svg_hm = api.build_plate_heatmap_svg(well_values)

# 3. Optics calibration & upgraded tracking (Jaqaman splits/merges, TrackMate XML import)
qc = api.estimate_psf_from_beads(beads, wavelength_nm=520.0, na=1.4, pixel_size_um=0.1)
shift_model = api.calibrate_chromatic_shift(ref_pts, mov_pts, model="affine")
corr_imp = api.apply_chromatic_correction(cells, shift_model)
aligned_4d, shifts_3d = api.register_volume_timelapse(vol_4d)
track = tracks[0]  # choose a track with enough detections to fit
lags, msd = api.compute_msd(track)
msd_fit = api.fit_msd(lags, msd)
cls = api.classify_track_motion(track)

# 4. Zero-Qt Jupyter display & provenance context manager
with api.record_provenance(title="My Analysis") as rec:
    api.show_notebook(cells)

# 5. Macro execution, step-by-step debugger, and lazy Dask/xarray/napari bridges
res = api.run_macro('run("Blobs (25K)");')
trace = api.debug_macro('x = 1;\ny = x + 2;', breakpoints=[2], watch=["x"])
with api.open_image("output.ome.tif", virtual=True) as vimp:
    darr = api.to_dask(vimp)  # requires dask[array] (fijera[science])
    da_lazy = api.to_xarray(vimp, lazy=True)  # requires xarray and dask[array]
    data_lazy, lkw, ltype = api.to_napari_layer(vimp, lazy=True)  # requires dask[array]
```

---

## 2. Running Macros, Scripts, Batch Folders & Diagnostics Headlessly

Fijera provides display-free CLI flags that run without opening Qt windows.

```bash
# Environment, Qt, codec, optional format, and plugin diagnostics
python -m fijera --info
python -m fijera --info --json

# Inspect image or OME-Zarr metadata (plus optional HTML QC report) without loading pixels
python -m fijera --inspect out.ome.zarr --json
python -m fijera --inspect out.ome.zarr --qc-report qc.html

# Check literal macro commands and paths before running a macro (`--strict` exits non-zero on findings)
python -m fijera --doctor path/to/script.ijm --ijpath path/to/ij_dir --strict --json
python -m fijera --doctor path/to/script.ijm --rewrite-bioformats --in-place

# Transpile .ijm macro to Python and validate/scaffold co-installable plugins
python -m fijera --to-python path/to/script.ijm -o script.py
python -m fijera --check-plugins --ijpath path/to/ij_dir --json
python -m fijera --init-plugin my_filter --dir .

# List discovered directory (pyfiji.config) and pip (entry_points) plugins
python -m fijera --list-plugins --ijpath path/to/ij_dir
python -m fijera --list-plugins --json

# Run an .ijm macro or .py script headlessly in batch mode (`--strict` exits 1 on MacroError)
python -m fijera --no-prefs --batch --strict path/to/script.ijm "optional_arg"
python -m fijera --no-prefs --batch --trace --break 2,5 --watch area path/to/script.ijm
python -m fijera --no-prefs --batch path/to/analysis.py --set scale=2

# Batch-process a folder of microscopy files headlessly without Qt (process-parallel with --workers)
fijera --batch-folder ./raw --macro seg.ijm --pattern "*.ome.tif,*.tif" --out-dir ./out --workers 4 --results-csv ./out/results.csv --json
fijera --no-prefs --batch-folder ./raw --eval 'run("Measure");' --recursive --virtual --fail-fast --limit 20 --progress

# Validate or execute a declarative JSON/YAML pipeline headlessly without Qt
python -m fijera --pipeline workflow.yaml --set input_path=raw.tif --report provenance.json --json
python -m fijera --pipeline workflow.yaml --dry-run

# Evaluate an inline macro expression or run a single menu command headlessly
python -m fijera --no-prefs --batch --eval 'run("Blobs (25K)"); getStatistics(area, mean); print(mean);'
python -m fijera --no-prefs --batch --run "Nuclei Segmentation Demo..."

# Override the desktop UI color theme (`light`, `dark`, or `system`)
fijera --theme dark
```

`--strict` is accepted only with `--doctor` or `--batch`, and `--results-csv PATH` is accepted with `--batch` or `--batch-folder` (orphan flags exit non-zero). Missing `--batch` script files and unreadable or invalid `--open` images also report errors cleanly and exit `1`.

`--doctor` reads one or more `.ijm` files and reports literal `run("command", "options")`
and `open("path")` calls by line number. It skips comments and treats computed
commands, options, or paths as dynamic. The scan checks command names and file
extensions without running the macro or opening the images. For a `.czi` path it
tries importing `pylibCZIrw.czi` first and falls back to `czifile` (included in
`fijera[formats]`). Either backend suffices. The CLI exits with status `0` when it
produces a report, even when there are findings. With `--json`, check `ok` and
`findings` for compatibility. An unreadable macro file gives exit status `1`.

To run a macro on desktop startup, install `fijera[gui]` and use
`fijera --open sample.tif --macro path/to/script.ijm`.

`fijera --version` prints the installed package version and exits. Layer-B helpers are hardened (Wave 118) against degenerate inputs and malformed metadata: NaN/Inf/huge-float64 sanitization under `-W error::RuntimeWarning`, non-bool/finite calibration and option validation, malformed OME-Zarr JSON / v3 chunk metadata and dataset path-traversal guards, anisotropic `line_profile` step distances, post-validation OME-TIFF parent-directory creation, failed-item `ResultsTable` exclusion in batch runs, half-span rescaling for huge-range `depth_coded_projection`, and `ShimGenericDialog.wasCanceled`/`wasOKed` property reads. You can also invoke the folder batch runner directly from Python via `api.batch_process(...)` (thin facade over `fijera.ext.batch.run_batch_folder(...)`):

```python
from fijera import api

summary = api.batch_process(
    "./raw",
    eval_code='run("Measure");',
    pattern="*.tif*",
    recursive=True,
    out_dir="./out",
    collect_results=True,
    results_csv_path="./out/results.csv",
)
print(summary["succeeded"], summary["failed"], summary.get("results_csv_path"))
```

---

## 3. Ecosystem Interop (`scikit-image`, `scipy.ndimage`, `napari`, `xarray`, `pandas`)

Because `api.to_numpy` exposes standard NumPy arrays, `api.labels_to_rois` / `api.rois_to_labels` bridge segmentation label images, `api.to_napari_layer` / `api.from_napari_layer` emit zero-dependency Napari layer tuples, `api.to_xarray` / `api.from_xarray` preserve calibrated axes, and `api.to_dataframe` / `api.from_dataframe` convert `ResultsTable` objects to and from `pandas.DataFrame`, scientific Python libraries integrate cleanly with `ImagePlus` objects:

### `scikit-image` & `scipy.ndimage`

This example requires `scikit-image` and `scipy` (`scipy` is included in `fijera[science]` and `fijera[fast]`).

```python
import numpy as np
from scipy import ndimage
from skimage import filters, measure, morphology
from fijera import api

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

The Napari bridge normalizes compatible mixed spatial units to the ImageJ
X-axis unit. For example, a Y spacing of 500 nm becomes 0.5 µm when X is in
micrometres. The round trip preserves physical coordinates. A nonzero
ImageJ pixel origin becomes Napari's physical `translate` using
`translate = -origin * scale` on each spatial axis.
`from_napari_layer(data, layer_kwargs)` recovers the origin from the transform
and preserves the original pixel origin exactly when the transform is unchanged.

```python
import napari
from fijera import api

imp = api.open_image("hyperstack.ome.tif")
data, layer_kwargs, layer_type = api.to_napari_layer(imp, hyperstack=True)

viewer = napari.Viewer()
viewer.add_image(data, **layer_kwargs)
if imp.roi is not None:
    mask = api.roi_to_mask(imp.roi, (imp.height, imp.width))
    viewer.add_labels(mask.astype("uint16"), name="Fijera ROI")

# Reconstruct a calibrated ImagePlus from Napari layer data and metadata
roundtrip_imp = api.from_napari_layer(data, layer_kwargs)
napari.run()
```

### `xarray` (optional)

This example requires `xarray` from `fijera[science]`. Lazy conversion also requires `dask[array]`.

```python
from fijera import api

imp = api.open_image("hyperstack.ome.tif")
da = api.to_xarray(imp)                  # DataArray with calibrated T/Z/C/Y/X coords & attrs
restored_imp = api.from_xarray(da)       # reconstructs calibrated ImagePlus
```

### `pandas` (optional)

```python
from fijera import api

df = api.to_dataframe()                  # converts active ResultsTable (or pass rt)
rt_back = api.from_dataframe(df, title="Measurements")
```

---

## 4. Authoring & Distributing `pip`-Installable GUI Plugins

Fijera discovers third-party plugins from `<imagej dir>/plugins/<Name>/pyfiji.config`
directories and from installed Python packages declaring the `fijera.plugins`
entry-point group. The legacy `pyfiji.plugins` group also works. See the
[plugin guide](plugins.md).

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
name = "fijera-my-plugin"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["numpy"]

[project.entry-points."fijera.plugins"]
my_plugin = "my_ome_plugin:get_plugins"

[tool.setuptools]
packages = ["my_ome_plugin"]
```

`my_ome_plugin/__init__.py`:

```python
from fijera import api
from fijera.ij1 import macro
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ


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

Install locally during development with `pip install -e my_ome_plugin` and verify discovery with `python -m fijera --list-plugins`.

### Reference Example Plugins in This Repository

Browse the cleanroom `MITNC-1.0`-licensed example plugins under [`examples/plugins/`](https://github.com/aseeber/Fijera/tree/main/examples/plugins):

- [`examples/plugins/bioimaging_suite/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/bioimaging_suite/README.md) — **Fijera Bioimaging Suite** (8 Layer-B `GenericDialog` workflows: RL-TV/Wiener deconvolution, colocalization & Costes, 3D segmentation & morphology, LAP tracking, stain deconvolution & H-score, 2D stitching & registration, trainable pixel classifier, and declarative pipeline runner)
- [`examples/plugins/ome_io/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/ome_io/README.md) — **Virtual TIFF, OME-TIFF & OME-Zarr I/O** (`Open Virtual TIFF / OME-TIFF...`, `Save as OME-TIFF...`, and `Save as OME-Zarr...`)
- [`examples/plugins/seg_demo/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/seg_demo/README.md) — **Nuclei Segmentation Demo** (Otsu / optional Cellpose or scikit-image segmentation, ROI Manager & `ResultsTable`)
- [`examples/plugins/batch_quant/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/batch_quant/README.md) — **Batch Folder Quantifier** (multi-channel folder quantification & CSV export)
- [`examples/plugins/coloc_quant/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/coloc_quant/README.md) — **Dual-Channel Colocalization Quantifier** (Pearson's *r*, Manders' M1/M2/tM1/tM2, Li's ICQ, cytofluorogram)
- [`examples/plugins/particle_tracker/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/particle_tracker/README.md) — **Simple Particle Tracker** (subpixel Gaussian spot detection, track linking, MSD & `POLYLINE` overlays)

Seven runnable display-free bioimaging workflow scripts live under `examples/workflows/` — see [`cookbook.md`](cookbook.md) for the full guide (`multichannel_ome_figure_pipeline.py`, `batch_folder_roi_quantification.py`, `colocalization_costes_qc.py`, `declarative_pipeline_quarep_report.py`, `nuclei_cytoplasm_segmentation_3d.py`, `stitching_flatfield_correction.py`, and `timelapse_tracking_msd.py`).
