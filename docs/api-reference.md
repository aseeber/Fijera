# API Reference (`fijera.api`)

Complete reference for all **247** public exports in `fijera.api.__all__` (legacy alias: `pyfiji.api`). Every signature and summary below is generated directly from live `inspect.signature` and docstrings, and verified against `fijera.api.__all__` by `tests/test_api_docs_coverage.py`.

```python
from fijera import api
```

For narrative walkthroughs of NumPy memory sharing, virtual stacks, OME-Zarr, ecosystem interop, and plugin authoring, see the [Python API Guide](python-api.md), the [Cookbook](cookbook.md), and the [Scripting Guide](scripting.md).

## Domain Index

- [Session, I/O & Metadata](#session-io-metadata) (14)
- [NumPy Bridge, Hyperstacks & Calibration](#numpy-bridge-hyperstacks-calibration) (12)
- [ROIs, Labels, Overlays & Ecosystem Interop](#rois-labels-overlays-ecosystem-interop) (23)
- [Quantitative Measurements, Reporting & Citations](#quantitative-measurements-reporting-citations) (18)
- [Scripting, Translation & Pipelines](#scripting-translation-pipelines) (8)
- [Colocalization](#colocalization) (9)
- [Deconvolution & Shading Correction](#deconvolution-shading-correction) (13)
- [Spot Detection & Tracking](#spot-detection-tracking) (12)
- [3D Morphology, Filtering & Object Analysis](#3d-morphology-filtering-object-analysis) (17)
- [3D Volumes, Resampling & Projections](#3d-volumes-resampling-projections) (7)
- [Spectral Unmixing, FRET & Kinetics](#spectral-unmixing-fret-kinetics) (6)
- [Stitching & Rigid/Affine Registration](#stitching-rigidaffine-registration) (11)
- [Optical Flow, PIV & Elastic Registration](#optical-flow-piv-elastic-registration) (7)
- [Filaments, Vesselness & Skeletons](#filaments-vesselness-skeletons) (8)
- [Cell Segmentation, Texture & Spatial Statistics](#cell-segmentation-texture-spatial-statistics) (16)
- [High-Content Assay QC & Dose-Response](#high-content-assay-qc-dose-response) (6)
- [Single-Molecule Localization Microscopy (SMLM)](#single-molecule-localization-microscopy-smlm) (8)
- [Kymographs, Profiling & Fiber Orientation](#kymographs-profiling-fiber-orientation) (6)
- [Denoising & Extended Depth of Field](#denoising-extended-depth-of-field) (5)
- [Time-Series, Bleaching & Calcium Analysis](#time-series-bleaching-calcium-analysis) (7)
- [Brightfield Pathology & Stain Unmixing](#brightfield-pathology-stain-unmixing) (9)
- [Morphometry, Thickness & Topology](#morphometry-thickness-topology) (7)
- [Trainable Pixel & Object Classification](#trainable-pixel-object-classification) (9)
- [Fourier, Wavelets, Phasors & Phase Retrieval](#fourier-wavelets-phasors-phase-retrieval) (9)

## Session, I/O & Metadata

Opening, inspecting, saving, and running images and commands headlessly.

### `active_image`

```python
api.active_image() -> ImagePlus | None
```

Return the currently active `ImagePlus` (respecting per-thread temp images), or `None`.

### `open_image`

```python
api.open_image(path: str | os.PathLike[str], *, virtual: bool = False, level: int = 0, scene: int | str | None = None, position: int | str | None = None) -> ImagePlus
```

Open an image file, OME-Zarr store, or remote `.ome.zarr` URL and return its `ImagePlus`.

### `list_scenes`

```python
api.list_scenes(path: str | os.PathLike[str]) -> list[dict[str, Any]]
```

Inspect multi-scene / multi-series container files without eagerly reading pixel planes.

### `inspect_metadata`

```python
api.inspect_metadata(path: str | os.PathLike[str]) -> dict[str, Any]
```

Inspect image or OME-Zarr store metadata without opening a GUI or loading full pixels.

### `open_ome_zarr_plate`

```python
api.open_ome_zarr_plate(path: str | os.PathLike[str], *, row: str | None = None, column: str | None = None, field: int | str = 0, level: int = 0) -> dict[str, ImagePlus] | ImagePlus
```

Open an OME-Zarr HCS plate (single well when `row` & `column` given, else mapping).

### `save_ome_zarr_plate`

```python
api.save_ome_zarr_plate(wells: Mapping[tuple[str, str] | str, Sequence[ImagePlus] | Mapping[str | int, ImagePlus] | ImagePlus], path: str | os.PathLike[str], *, plate_name: str = 'plate', zarr_format: int = 2, pyramid_levels: int = 1, overwrite: bool = True) -> pathlib.Path
```

Write a mapping of plate wells (`'B03'` or `('B', '3')`) as an OME-Zarr HCS plate.

### `save_ome_tiff`

```python
api.save_ome_tiff(imp: ImagePlus, path: str | os.PathLike[str], *, compression: str | None = None, channel_names: Iterable[str | None] | None = None) -> pathlib.Path
```

Save `imp` as an OME-TIFF (2D, 3D stack, or 5D hyperstack) preserving calibration.

### `save_ome_zarr`

```python
api.save_ome_zarr(imp: ImagePlus, path: str | os.PathLike[str], *, levels: int | None = None, pyramid_levels: int | None = None, chunks: tuple[int, ...] | None = None, channel_names: Sequence[str] | None = None, downsample_mode: str = 'mean', zarr_format: int = 2, overwrite: bool = True) -> pathlib.Path
```

Save `imp` as an OME-NGFF v0.4 or v0.5 `.ome.zarr` store preserving calibration & channels.

### `save_nifti`

```python
api.save_nifti(imp_or_arr: ImagePlus | np.ndarray, path: str | os.PathLike[str], *, compress: bool | None = None) -> pathlib.Path
```

Save an `ImagePlus` or NumPy array as a NIfTI-1 (`.nii` or `.nii.gz`) file.

### `save_mrc`

```python
api.save_mrc(imp_or_arr: ImagePlus | np.ndarray, path: str | os.PathLike[str]) -> pathlib.Path
```

Save an `ImagePlus` or 2D/3D NumPy array as an MRC2014 / CCP4 (`.mrc`, `.map`) map.

### `save_nrrd`

```python
api.save_nrrd(imp_or_arr: ImagePlus | np.ndarray, path: str | os.PathLike[str], *, encoding: str = 'raw') -> pathlib.Path
```

Save an `ImagePlus` or NumPy array as an NRRD (`NRRD0004`, `.nrrd`) file.

### `save_numpy`

```python
api.save_numpy(imp_or_arr: ImagePlus | np.ndarray, path: str | os.PathLike[str], *, compressed: bool = False) -> pathlib.Path
```

Save an `ImagePlus` or NumPy array as `.npy` or `.npz` (optionally compressed).

### `batch_process`

```python
api.batch_process(input_dir: str | os.PathLike[str], *, macro_path: str | os.PathLike[str] | None = None, eval_code: str | None = None, script_path: str | os.PathLike[str] | None = None, run_command: str | None = None, macro_arg: str | None = None, pattern: str = '*.tif*', recursive: bool = False, out_dir: str | os.PathLike[str] | None = None, output_format: str | None = None, pyramid_levels: int = 1, zarr_format: int = 2, downsample_mode: str = 'mean', virtual: bool = False, continue_on_error: bool = True, write_summary: bool = False, report_path: str | os.PathLike[str] | None = None, qc_report_path: str | os.PathLike[str] | None = None, dry_run: bool = False, resume: bool = False, collect_results: bool = False, results_csv_path: str | os.PathLike[str] | None = None, workers: int | str = 1, max_tasks_per_child: int | None = None, limit: int | None = None, pipeline_path: str | os.PathLike[str] | None = None, pipeline_vars: Mapping[str, Any] | None = None, fn: Callable[..., Any] | None = None, params: Mapping[str, Any] | None = None, methods_path: str | os.PathLike[str] | None = None, quarep_report_path: str | os.PathLike[str] | None = None, progress: bool | Callable[[int, int, pathlib.Path, str], None] = False, quiet: bool = False, env_vars: Mapping[str, str] | None = None) -> dict[str, Any]
```

Run a macro, `--eval` snippet, `.py` script, pipeline, or callable headlessly across `input_dir`.

### `run`

```python
api.run(command: str, options: str = '', imp: ImagePlus | None = None)
```

Run a registered Fijera / ImageJ command synchronously with macro `options`.

## NumPy Bridge, Hyperstacks & Calibration

Zero-copy array interop, 2D–5D hyperstack manipulation, and physical/display calibration.

### `to_numpy`

```python
api.to_numpy(imp: ImagePlus, *, copy: bool = False, hyperstack: bool = False, slice_index: int | None = None, axes: str | None = None) -> np.ndarray
```

Return a NumPy view (or copy) of `imp`'s pixel buffer.

### `to_dask`

```python
api.to_dask(imp: ImagePlus, *, chunks: str | tuple[int, ...] = 'auto', hyperstack: bool = True) -> Any
```

Wrap `imp` as a `dask.array.Array` (lazy per-plane reads for virtual stacks).

### `from_dask`

```python
api.from_dask(array: Any, title: str = 'dask', *, axes: str | None = None, calibration: Mapping[str, Any] | None = None) -> ImagePlus
```

Materialize a Dask array (or duck-typed `.compute()` array) into a calibrated `ImagePlus`.

### `from_numpy`

```python
api.from_numpy(arr, title: str = 'Untitled', *, rgb: bool = False, axes: str | None = None, calibration=None, channel_names: Sequence[str | None] | None = None, channel_colors: Sequence[str | tuple[int, int, int]] | None = None, show: bool = False) -> ImagePlus
```

Wrap a NumPy array into an `ImagePlus`.

### `split_channels`

```python
api.split_channels(imp: ImagePlus) -> list[ImagePlus]
```

Split a multi-channel or `COLOR_RGB` `ImagePlus` into single-channel `ImagePlus` objects.

### `merge_channels`

```python
api.merge_channels(channels: Sequence[ImagePlus | np.ndarray], *, channel_names: Sequence[str | None] | None = None, colors: Sequence[str | tuple[int, int, int]] | None = None, display_ranges: Sequence[tuple[float, float]] | None = None, mode: str = 'composite', title: str = 'Merged') -> ImagePlus
```

Merge single-channel `ImagePlus` or 2D/3D/4D arrays into a calibrated `CompositeImage`.

### `slice_hyperstack`

```python
api.slice_hyperstack(imp: ImagePlus, *, c: int | slice | Sequence[int] | None = None, z: int | slice | Sequence[int] | None = None, t: int | slice | Sequence[int] | None = None, copy: bool = True) -> ImagePlus
```

Slice a hyperstack along `(C, Z, T)` while updating LUTs, channel names, and Calibration.

### `project_hyperstack`

```python
api.project_hyperstack(imp: ImagePlus, *, axis: str = 'z', method: str = 'max', start: int | None = None, stop: int | None = None) -> ImagePlus
```

Project a 5D hyperstack along `'z'` or `'t'` across all `(C, remaining T/Z)`.

### `apply_tiled`

```python
api.apply_tiled(image: np.ndarray | ImagePlus, fn: Callable[[np.ndarray], np.ndarray], *, tile_size: int | Sequence[int] = 512, overlap: int | Sequence[int] = 32, blend: str = 'crop', dtype: Any = None, out_path: str | os.PathLike[str] | None = None) -> np.ndarray | ImagePlus | pathlib.Path
```

Apply `fn(tile)` over overlapping 2D/3D tiles of a NumPy array or (virtual) `ImagePlus`.

### `get_calibration`

```python
api.get_calibration(imp: ImagePlus) -> dict[str, Any]
```

Return physical calibration, axis labels, scale tuple, and channel names for `imp`.

### `set_calibration`

```python
api.set_calibration(imp: ImagePlus, *, pixel_width: float | None = None, pixel_height: float | None = None, pixel_depth: float | None = None, frame_interval: float | None = None, unit: str | None = None, time_unit: str | None = None, value_unit: str | None = None, origin: tuple[float, ...] | None = None, channel_names: Iterable[str | None] | None = None) -> ImagePlus
```

Update `imp`'s `Calibration` and optional channel names in place, preserving unset fields.

### `set_channel_display`

```python
api.set_channel_display(imp: ImagePlus, channel: int, *, color: str | tuple[int, int, int] | None = None, display_range: tuple[float, float] | None = None, name: str | None = None) -> ImagePlus
```

Configure LUT color, display window, and/or name for 0-based `channel` on `imp`.

## ROIs, Labels, Overlays & Ecosystem Interop

Conversion between ImageJ ROIs, label maps, overlays, tables, Napari, xarray, SpatialData, and pandas.

### `roi_to_mask`

```python
api.roi_to_mask(roi: Roi | None, shape: tuple[int, int]) -> np.ndarray
```

Convert an ImageJ `Roi` into a 2D boolean mask of `shape = (H, W)`.

### `mask_to_roi`

```python
api.mask_to_roi(mask) -> Roi | None
```

Convert a 2D boolean mask into an ImageJ selection `Roi`.

### `labels_to_rois`

```python
api.labels_to_rois(labels: np.ndarray, *, add_to_manager: bool = False) -> list[Roi]
```

Convert a 2D integer label image (`0` = background, `>0` = objects) into ImageJ `Roi`s.

### `rois_to_labels`

```python
api.rois_to_labels(rois: Iterable[Roi | None], shape: tuple[int, int]) -> np.ndarray
```

Rasterize an iterable of `Roi`s onto a `(H, W)` `np.int32` label map (`0` = background).

### `show_overlay`

```python
api.show_overlay(imp: ImagePlus, rois_or_labels: Any, *, color: tuple[int, int, int] | None = (255, 255, 0), stroke_width: float | None = 1.0, clear: bool = False) -> ImagePlus
```

Apply `Roi`s or a 2D integer label mask onto `imp.overlay` non-destructively.

### `to_napari_layer`

```python
api.to_napari_layer(obj: Any, *, layer_type: str | None = None, hyperstack: bool = False, lazy: bool = False, **kwargs: Any) -> tuple[Any, dict[str, Any], str]
```

Return a Napari-compatible `(data, kwargs, layer_type)` tuple.

### `from_napari_layer`

```python
api.from_napari_layer(data: Any, metadata: Mapping[str, Any] | None = None, *, layer_type: str = 'image', title: str | None = None) -> Any
```

Reconstruct Fijera objects from a Napari `(data, metadata, layer_type)` payload.

### `to_xarray`

```python
api.to_xarray(imp: ImagePlus, *, hyperstack: bool = True, lazy: bool = False)
```

Convert `imp` to an `xarray.DataArray` with calibrated coordinates and metadata.

### `from_xarray`

```python
api.from_xarray(da: Any, *, title: str | None = None) -> ImagePlus
```

Reconstruct a calibrated `ImagePlus` from an `xarray.DataArray`.

### `to_spatialdata`

```python
api.to_spatialdata(image: ImagePlus | np.ndarray, *, labels: np.ndarray | ImagePlus | None = None, table: Any = None, points: Any = None, shapes: Any = None, name: str = 'image', as_dict: bool = False) -> Any
```

Convert an image and optional annotations into a SpatialData object or schema dict.

### `from_spatialdata`

```python
api.from_spatialdata(sdata: Any, *, image_key: str | None = None, labels_key: str | None = None, table_key: str | None = None) -> dict[str, Any]
```

Extract an `ImagePlus` and optional labels/table from a SpatialData object or dict bundle.

### `load_rois`

```python
api.load_rois(path: str | os.PathLike[str]) -> list[Roi]
```

Load an ImageJ `.roi` file or `.zip` ROI archive into a list of `Roi` objects.

### `save_rois`

```python
api.save_rois(rois: Roi | Iterable[Roi | None], path: str | os.PathLike[str]) -> pathlib.Path
```

Save one `Roi` to `.roi` or multiple `Roi`s to a `.zip` ROI archive.

### `rois_to_geojson`

```python
api.rois_to_geojson(rois: Any, *, properties: Sequence[Mapping[str, Any]] | None = None, object_type: str = 'annotation', classification: str | Mapping[str, Any] | None = None) -> dict[str, Any]
```

Convert `Roi`s, `Overlay`, or `RoiManager` into a QuPath-compatible GeoJSON FeatureCollection.

### `geojson_to_rois`

```python
api.geojson_to_rois(geojson_or_path: Mapping[str, Any] | str | os.PathLike[str]) -> list[Roi]
```

Parse a GeoJSON FeatureCollection (dict, string, or `.geojson` path) into `Roi` objects.

### `labels_to_geojson`

```python
api.labels_to_geojson(labels: np.ndarray | ImagePlus, *, properties: Mapping[int, Mapping[str, Any]] | None = None, object_type: str = 'cell', classification: str | Mapping[str, Any] | None = None, simplify_tolerance: float = 0.0) -> dict[str, Any]
```

Vectorize a 2D integer label image into a QuPath-compatible GeoJSON FeatureCollection.

### `load_cellpose_seg`

```python
api.load_cellpose_seg(path: str | os.PathLike[str]) -> dict[str, Any]
```

Load a Cellpose `*_seg.npy` segmentation payload (masks, flows, outlines, ROIs).

### `open_ome_zarr_labels`

```python
api.open_ome_zarr_labels(zarr_path: str | os.PathLike[str], *, name: str | None = None, level: int = 0) -> tuple[np.ndarray, dict[str, Any]]
```

Read an OME-Zarr label group `<zarr_path>/labels/<name>` returning `(labels, metadata)`.

### `save_ome_zarr_labels`

```python
api.save_ome_zarr_labels(labels: np.ndarray | ImagePlus, zarr_path: str | os.PathLike[str], *, name: str = 'labels', colors: Mapping[int, tuple[int, ...] | Sequence[int] | str] | None = None, properties: Sequence[Mapping[str, Any]] | Mapping[int, Mapping[str, Any]] | None = None, zarr_format: int | None = None, pyramid_levels: int = 1, overwrite: bool = True) -> pathlib.Path
```

Write an integer segmentation mask under `<zarr_path>/labels/<name>` in OME-Zarr NGFF layout.

### `results_to_dicts`

```python
api.results_to_dicts(rt: ResultsTable | None = None) -> list[dict[str, float | str | None]]
```

Convert a `ResultsTable` (or the active system ResultsTable) into a list of dicts.

### `dicts_to_results`

```python
api.dicts_to_results(rows: Iterable[Mapping[str, object]], title: str = 'Results', show: bool = False) -> ResultsTable
```

Create a `ResultsTable` from an iterable of row dicts.

### `to_dataframe`

```python
api.to_dataframe(rt: ResultsTable | None = None)
```

Convert a `ResultsTable` (or the active system ResultsTable) to a `pandas.DataFrame`.

### `from_dataframe`

```python
api.from_dataframe(df: Any, *, title: str = 'Results') -> ResultsTable
```

Create a `ResultsTable` from a `pandas.DataFrame` (or DataFrame-like table).

## Quantitative Measurements, Reporting & Citations

Calibrated ROI quantification, line profiles, composite rendering, QC reports, and QUAREP-LiMi reproducibility.

### `measure_rois`

```python
api.measure_rois(image: ImagePlus | np.ndarray, rois_or_labels: Sequence[roi_module.Roi] | np.ndarray, *, channels: Sequence[int] | None = None, slice_z: int = 0, frame_t: int = 0, pixel_size: tuple[float, float] | None = None, unit: str | None = None, channel_names: Sequence[str] | None = None, csv_path: str | os.PathLike[str] | None = None) -> list[dict[str, Any]]
```

Measure calibrated geometry and multi-channel intensity statistics across ROIs or a label map.

### `line_profile`

```python
api.line_profile(image: ImagePlus | np.ndarray, line: Roi | Sequence[tuple[float, float]], *, line_width: int = 1, step_px: float = 1.0, coord_order: str = 'yx', channels: Sequence[int] | None = None, slice_z: int = 0, frame_t: int = 0, pixel_size: float | None = None, unit: str | None = None) -> dict[str, Any]
```

Sample calibrated single- or multi-channel intensity profiles along a line or polyline.

### `render_composite_rgb`

```python
api.render_composite_rgb(imp: ImagePlus | np.ndarray, *, channels: Sequence[int] | None = None, colors: Sequence[str | tuple[int, int, int]] | None = None, display_ranges: Sequence[tuple[float, float]] | None = None, percentiles: tuple[float, float] | None = None, z_projection: str | None = None, slice_z: int = 0, frame_t: int = 0) -> np.ndarray
```

Render single- or multi-channel `ImagePlus` or array to `(H, W, 3)` `uint8` RGB.

### `build_channel_montage`

```python
api.build_channel_montage(imp: ImagePlus | np.ndarray, *, include_merge: bool = True, split_grayscale: bool = False, layout: str = 'row', gap_px: int = 4, gap_color: tuple[int, int, int] = (255, 255, 255), scale_bar_length: float | None = None, pixel_size: float | None = None, scale_bar_height_px: int = 4, scale_bar_margin_px: int = 12, scale_bar_color: tuple[int, int, int] = (255, 255, 255), **render_kwargs: Any) -> np.ndarray
```

Build a publication-ready `[Ch_0, ..., Merge]` channel montage `(H, W, 3)` `uint8`.

### `build_figure_svg`

```python
api.build_figure_svg(imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]], *, include_merge: bool = True, split_grayscale: bool = False, layout: str = 'row', panel_width_px: int = 256, gap_px: int = 12, margin_px: int = 16, background: str | tuple[int, int, int] = '#ffffff', text_color: str | tuple[int, int, int] = '#111111', font_family: str = 'Arial, Helvetica, sans-serif', panel_labels: Sequence[str] | bool | None = True, channel_titles: Sequence[str] | bool | None = True, title: str | None = None, scale_bar_length: float | None = None, pixel_size: float | None = None, scale_bar_unit: str | None = None, scale_bar_color: str | tuple[int, int, int] = '#ffffff', scale_bar_height_px: float = 4.0, scale_bar_panel: int = -1, inset_roi: Any | None = None, inset_panel: int = -1, inset_zoom: float = 2.5, inset_color: str | tuple[int, int, int] = '#ffd166', colorbar: bool | str = False, colorbar_label: str | None = None, colorbar_range: tuple[float, float] | None = None, colorbar_color: str | tuple[int, int, int] | None = None, channels: Sequence[int] | None = None, colors: Sequence[str | tuple[int, int, int]] | None = None, display_ranges: Sequence[tuple[float, float]] | None = None, percentiles: tuple[float, float] | None = None, z_projection: str | None = None, slice_z: int = 0, frame_t: int = 0) -> str
```

Build a publication-grade vector SVG figure wrapping lossless base64 PNG panels.

### `export_figure`

```python
api.export_figure(imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]], path: str | os.PathLike[str], *, format: str | None = None, **figure_kwargs: Any) -> pathlib.Path
```

Export a publication-grade figure as vector `.svg` or raster `.png` based on suffix/format.

### `build_qc_montage`

```python
api.build_qc_montage(images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]], *, cols: int | None = None, tile_size: int | tuple[int, int] = 128, pad: int = 4, normalize: bool = True, bg: int = 24) -> np.ndarray
```

Build a `(H, W, 3)` `uint8` RGB contact sheet from `ImagePlus` or NumPy arrays.

### `export_qc_report`

```python
api.export_qc_report(images_or_summary: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | Mapping[str, Any], output_path: str | os.PathLike[str], *, title: str = 'Fijera QC Report', include_montage: bool = True, include_histograms: bool = True, include_bids_json: bool = False, images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | None = None, metadata: Mapping[str, Any] | None = None, plate_values: Mapping[str, float] | None = None) -> pathlib.Path
```

Write a self-contained HTML QC report (and optional sibling `.bids.json` sidecar).

### `build_plate_heatmap_svg`

```python
api.build_plate_heatmap_svg(well_values: Mapping[str, float], *, rows: int = 8, cols: int = 12, title: str = 'Plate Heatmap', width: int = 480, height: int = 320) -> str
```

Render an inline SVG well-plate heatmap (96/384 wells) from a mapping of well IDs to floats.

### `show_notebook`

```python
api.show_notebook(imp: Any, *, interactive: bool = False, max_width: int = 512) -> Any
```

Display `imp` (or an array/table/ROI/pipeline) in a notebook or return a rich HTML/widget wrapper.

### `record_provenance`

```python
api.record_provenance(title: str = 'Fijera Analysis', *, steps: Iterable[str | Mapping[str, Any]] | None = None, report_path: str | os.PathLike[str] | None = None, methods_path: str | os.PathLike[str] | None = None) -> Any
```

Return a provenance context manager that records `api.*` calls and emits reproducibility bundles.

### `ProvenanceRecorder`

```python
api.ProvenanceRecorder(title: str = 'Fijera Analysis', *, steps: Iterable[str | Mapping[str, Any]] | None = None, report_path: str | os.PathLike[str] | None = None, methods_path: str | os.PathLike[str] | None = None, clock: Callable[[], datetime.datetime] | None = None) -> None
```

Context-managed provenance recorder for QUAREP-LiMi steps and images.

### `session_info`

```python
api.session_info(*, clock: Callable[[], datetime.datetime] | None = None) -> dict[str, Any]
```

Return QUAREP-LiMi-aligned Fijera session, package, and citation metadata.

### `export_report`

```python
api.export_report(path: str | os.PathLike[str], *, images: Iterable[ImagePlus] | ImagePlus | None = None, extra: Mapping[str, Any] | None = None, clock: Callable[[], datetime.datetime] | None = None) -> pathlib.Path
```

Write a deterministic UTF-8 JSON QUAREP-LiMi reproducibility report to `path`.

### `generate_methods_text`

```python
api.generate_methods_text(*, images: Iterable[ImagePlus] | ImagePlus | None = None, steps: Iterable[str | Mapping[str, Any]] | None = None, extra: Mapping[str, Any] | None = None, clock: Any = None) -> str
```

Generate a deterministic QUAREP-LiMi-aligned Methods paragraph.

### `format_citation`

```python
api.format_citation(*, style: str = 'bibtex', cff_path: str | os.PathLike[str] | None = None) -> str
```

Format a software citation from `CITATION.cff` (with package metadata fallback).

### `sample_image`

```python
api.sample_image(name: str, *, show: bool = False) -> ImagePlus
```

Load a deterministic offline synthetic `ImagePlus` sample dataset by `name`.

### `list_samples`

```python
api.list_samples() -> tuple[str, ...]
```

Return canonical names of all built-in offline synthetic sample datasets.

## Scripting, Translation & Pipelines

Fiji-style Python execution, macro translation, Ext.* registration, and declarative JSON/YAML pipelines.

### `run_fiji_python`

```python
api.run_fiji_python(code: str, *, arg: str = '', extra_globals: Mapping[str, Any] | None = None, params: Mapping[str, Any] | None = None) -> dict[str, Any]
```

Execute a Fiji-style Python/Jython script with an isolated `ij` module shim.

### `macro_to_python`

```python
api.macro_to_python(macro_code: str) -> str
```

Translate an ImageJ 1.x `.ijm` macro string into executable Fijera Python code.

### `register_python_extensions`

```python
api.register_python_extensions(funcs: Mapping[str, Any] | None = None, *, plugin_name: str = 'PythonExtensions', aliases: Sequence[str] = ('Python', 'Fijera', 'fijera', 'PyFiji', 'pyfiji', 'PythonExtension'))
```

Register Python callables as an IJ1 `MacroExtension` plugin (`Ext.install(...)`).

### `load_pipeline`

```python
api.load_pipeline(path_or_dict: str | os.PathLike[str] | Mapping[str, Any]) -> dict[str, Any]
```

Load a pipeline specification from a dict, `.json` file, or `.yaml`/`.yml` file.

### `validate_pipeline`

```python
api.validate_pipeline(spec: str | os.PathLike[str] | Mapping[str, Any], *, variables: Mapping[str, Any] | None = None) -> list[str]
```

Validate a pipeline spec and return a list of problem descriptions (empty if valid).

### `run_macro`

```python
api.run_macro(code_or_path: str | os.PathLike[str], arg: str = '', *, strict: bool = True) -> dict[str, Any]
```

Execute an ImageJ `.ijm` macro string or file headlessly and return a structured result.

### `debug_macro`

```python
api.debug_macro(code_or_path: str | os.PathLike[str], arg: str = '', *, mode: str | int = 'trace', breakpoints: Iterable[int] | None = None, watch: Iterable[str] | None = None, commands: Iterable[Any] | None = None, step_callback: Callable[..., Any] | None = None, max_steps: int | None = None) -> dict[str, Any]
```

Run a headless `MacroDebugger` session over macro code or a `.ijm` file.

### `run_pipeline`

```python
api.run_pipeline(spec: str | os.PathLike[str] | Mapping[str, Any], *, variables: Mapping[str, Any] | None = None, dry_run: bool = False, report_path: str | os.PathLike[str] | None = None, methods_path: str | os.PathLike[str] | None = None, quarep_report_path: str | os.PathLike[str] | None = None, release_intermediates: bool = False)
```

Validate and execute a declarative pipeline headlessly.

## Colocalization

2D/3D fluorescence colocalization coefficients and Costes thresholding.

### `colocalize`

```python
api.colocalize(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, *, mask: Any = None, roi: Roi | None = None, threshold1: float | None = None, threshold2: float | None = None, costes_randomizations: int = 0, psf_radius: int | Sequence[int] = 3, seed: int = 0, joint_threshold: bool = False)
```

Run 2D/3D fluorescence colocalization analysis on two channels.

### `pearson_r`

```python
api.pearson_r(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, mask: Any = None) -> float
```

Compute Pearson's correlation coefficient between `ch1` and `ch2`.

### `manders_coefficients`

```python
api.manders_coefficients(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, threshold1: float = 0.0, threshold2: float = 0.0, mask: Any = None, *, joint_threshold: bool = False) -> tuple[float, float]
```

Compute Manders' overlap split coefficients `(M1, M2)` (or `(tM1, tM2)`).

### `costes_threshold`

```python
api.costes_threshold(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, mask: Any = None) -> tuple[float, float, float, float]
```

Estimate Costes (2004) automatic thresholds `(t1, t2, slope, intercept)`.

### `costes_significance`

```python
api.costes_significance(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, psf_radius: int | Sequence[int] = 3, n_randomizations: int = 50, mask: Any = None, seed: int = 0) -> float
```

Test Pearson correlation significance by spatial PSF-block shuffling of `ch2`.

### `li_icq`

```python
api.li_icq(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, mask: Any = None) -> float
```

Compute Li's Intensity Correlation Quotient (ICQ) in `[-0.5, 0.5]`.

### `cytofluorogram`

```python
api.cytofluorogram(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, bins: int | tuple[int, int] = 256, mask: Any = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]
```

Compute a 2D cytofluorogram intensity histogram `(hist2d, ch1_edges, ch2_edges)`.

### `colocalize_by_label`

```python
api.colocalize_by_label(ch1: ImagePlus | np.ndarray, ch2: ImagePlus | np.ndarray, labels: ImagePlus | np.ndarray, *, threshold1: float = 0.0, threshold2: float = 0.0) -> list[dict[str, Any]]
```

Compute per-object Pearson and Manders colocalization metrics inside labeled instances.

### `object_colocalize`

```python
api.object_colocalize(labels_a: ImagePlus | np.ndarray, labels_b: ImagePlus | np.ndarray, *, max_distance: float = 5.0, n_permutations: int = 0, seed: int = 0, bounds: tuple[float, ...] | None = None) -> dict[str, Any]
```

Compute object-based nearest-neighbor & overlap colocalization with optional Monte Carlo CSR p-value.

## Deconvolution & Shading Correction

PSF synthesis, Richardson-Lucy/Wiener deconvolution, and illumination flattening.

### `gaussian_psf`

```python
api.gaussian_psf(shape: tuple[int, ...], sigma: float | tuple[float, ...] | list[float]) -> np.ndarray
```

Build a centered 2D or 3D `float64` Gaussian PSF normalized to sum `1.0`.

### `airy_psf`

```python
api.airy_psf(shape: tuple[int, ...], *, wavelength_nm: float = 520.0, na: float = 1.4, pixel_size_nm: float = 65.0, z_step_nm: float | None = None, ri: float = 1.515) -> np.ndarray
```

Build a diffraction-limited 2D Airy or 3D axially defocused PSF.

### `deconvolve_rl`

```python
api.deconvolve_rl(image: np.ndarray | ImagePlus, psf: np.ndarray, *, iterations: int = 15, damping: float = 0.0, tv_weight: float = 0.0, clip_nonneg: bool = True, boundary: str = 'reflect') -> np.ndarray | ImagePlus
```

Deconvolve a 2D/3D array or `ImagePlus` via Richardson-Lucy iteration.

### `deconvolve_wiener`

```python
api.deconvolve_wiener(image: np.ndarray | ImagePlus, psf: np.ndarray, *, balance: float = 0.01, boundary: str = 'reflect') -> np.ndarray | ImagePlus
```

Deconvolve a 2D/3D array or `ImagePlus` via FFT Wiener filtering.

### `shading_correction`

```python
api.shading_correction(image: np.ndarray | ImagePlus, *, flatfield: np.ndarray | None = None, darkfield: np.ndarray | float | int | None = None, poly_order: int | None = 2, preserve_mean: bool = True) -> np.ndarray | ImagePlus
```

Correct uneven illumination by darkfield subtraction and flatfield division.

### `estimate_shading`

```python
api.estimate_shading(stack_or_image: np.ndarray | ImagePlus, *, poly_order: int | None = 2, darkfield: np.ndarray | float | int | None = None, percentile: float | None = None) -> tuple[np.ndarray, np.ndarray]
```

Estimate `(flatfield, darkfield)` from a 2D image, 3D stack, or `ImagePlus`.

### `correct_shading_basic`

```python
api.correct_shading_basic(stack: np.ndarray | ImagePlus, *, estimate_darkfield: bool = False, smoothness_flatfield: float | None = None, smoothness_darkfield: float | None = None, working_size: int = 128, max_reweight_iter: int = 10, tolerance: float = 1e-3, preserve_mean: bool = False)
```

Retrospective BaSiC flatfield/darkfield illumination correction (Peng et al. 2017).

### `OpticalQCResult`

```python
api.OpticalQCResult(fwhm_xy: tuple[float, float], fwhm_z: float | None, asymmetry: float, tilt_deg: float, abbe_lateral_expected: float, abbe_axial_expected: float | None, abbe_ratio_xy: float, abbe_ratio_z: float | None, n_beads: int, psf: np.ndarray, unit: str) -> None
```

Empirical PSF quality-control summary from sub-diffraction bead measurements.

### `estimate_psf_from_beads`

```python
api.estimate_psf_from_beads(image: ImagePlus | np.ndarray, *, wavelength_nm: float = 520.0, na: float = 1.4, ri: float = 1.515, bead_diameter_um: float = 0.1, patch_radius: tuple[int, ...] | int = 7, threshold: float | None = None, pixel_size_um: float | None = None, z_step_um: float | None = None) -> OpticalQCResult
```

Measure lateral/axial PSF FWHM, empirical PSF stack, and diffraction ratio from sub-resolution beads.

### `calibrate_chromatic_shift`

```python
api.calibrate_chromatic_shift(reference_ch: ImagePlus | np.ndarray, moving_ch: ImagePlus | np.ndarray, *, model: str = 'affine', threshold: float | None = None, max_pair_distance: float = 10.0) -> dict[str, Any]
```

Estimate chromatic shift (`translation` or `affine`) between multi-color bead channels.

### `apply_chromatic_correction`

```python
api.apply_chromatic_correction(data: ImagePlus | np.ndarray | Sequence[Any], transform: Mapping[str, Any], *, channels: Sequence[int] | None = None) -> Any
```

Apply a calibrated chromatic-shift transform to an image, `ImagePlus`, or `(y, x)` point list.

### `deconvolve_hyperstack`

```python
api.deconvolve_hyperstack(imp: ImagePlus, psfs: np.ndarray | Sequence[np.ndarray] | Mapping[int, np.ndarray], *, method: str = 'rl', iterations: int = 15, balance: float = 0.01, **kwargs: Any) -> ImagePlus
```

Deconvolve each channel/timepoint 3D Z-volume of a `(T, Z, C, Y, X)` `ImagePlus`.

### `correct_z_attenuation`

```python
api.correct_z_attenuation(imp: ImagePlus | np.ndarray, *, method: str = 'exponential', reference_slice: int = 0) -> ImagePlus | np.ndarray
```

Correct depth-dependent intensity attenuation across Z slices.

## Spot Detection & Tracking

LoG/DoG spot detection and optimal Linear Assignment Problem (LAP) tracking.

### `detect_spots`

```python
api.detect_spots(image: np.ndarray | ImagePlus, *, radius: float = 2.0, threshold: float = 0.0, method: str = 'log', subpixel: bool = True, min_separation: float | None = None, is_3d: bool = False, channel: int | None = None, use_calibration: bool = True, voxel_size: tuple[float, float, float] | None = None)
```

Detect bright 2D/3D spots across an image, volume, or time-lapse stack.

### `link_tracks`

```python
api.link_tracks(spots: list[Any], *, max_distance: float = 10.0, max_gap_frames: int = 0, max_gap_distance: float | None = None, min_track_length: int = 1, allow_splits: bool = False, allow_merges: bool = False, max_split_distance: float | None = None, max_merge_distance: float | None = None, spacing: tuple[float, float, float] | None = None)
```

Link detected `Spot`s across frames into optimal `Track` trajectories.

### `track_spots`

```python
api.track_spots(image: np.ndarray | ImagePlus, *, radius: float = 2.0, threshold: float = 0.0, method: str = 'log', max_distance: float = 10.0, max_gap_frames: int = 0, min_track_length: int = 2, subpixel: bool = True, is_3d: bool = False, channel: int | None = None, use_calibration: bool = True, voxel_size: tuple[float, float, float] | None = None, allow_splits: bool = False, allow_merges: bool = False, max_split_distance: float | None = None, max_merge_distance: float | None = None, max_gap_distance: float | None = None, spacing: tuple[float, ...] | None = None)
```

Detect spots in `image` and link them into tracks in one call.

### `compute_msd`

```python
api.compute_msd(track: Any, max_lag: int | None = None, dt: float = 1.0, pixel_size: float = 1.0) -> tuple[np.ndarray, np.ndarray]
```

Compute time-averaged Mean Squared Displacement `(lags, msd)` for a `Track`.

### `fit_msd`

```python
api.fit_msd(lags: np.ndarray | Sequence[float], msd: np.ndarray | Sequence[float], *, dim: int = 2, max_lag_fraction: float = 0.5) -> dict[str, Any]
```

Fit anomalous diffusion `MSD(t) = 2 * dim * D_alpha * t^alpha` and return fit parameters.

### `classify_track_motion`

```python
api.classify_track_motion(track: Any, *, dt: float = 1.0, pixel_size: float = 1.0, dim: int = 2) -> dict[str, Any]
```

Classify a `Track` into `'confined'`, `'diffusive'`, or `'directed'` motion from MSD & confinement.

### `export_trackmate_xml`

```python
api.export_trackmate_xml(tracks: list[Any], path: str | os.PathLike[str], *, pixel_size: float = 1.0, dt: float = 1.0, space_units: str = 'pixel', time_units: str = 'frame') -> pathlib.Path
```

Write tracked particles to a TrackMate-compatible XML file.

### `import_trackmate_xml`

```python
api.import_trackmate_xml(path: str | os.PathLike[str]) -> tuple[list[Any], dict[str, Any]]
```

Parse a TrackMate XML file back into `(tracks, metadata)`.

### `export_tracks_csv`

```python
api.export_tracks_csv(tracks: list[Any], path: str | os.PathLike[str]) -> pathlib.Path
```

Export tracked spots and track IDs to a flat CSV file.

### `tracks_to_results_table`

```python
api.tracks_to_results_table(tracks: list[Any], rt: ResultsTable | None = None) -> ResultsTable
```

Populate a `ResultsTable` with per-spot coordinates and summary track statistics.

### `tracks_to_rois`

```python
api.tracks_to_rois(tracks: Sequence[Any], *, color_by: str = 'track') -> list[Roi]
```

Convert `Track` trajectories into polyline `Roi` overlays.

### `render_tracks_rgb`

```python
api.render_tracks_rgb(imp: ImagePlus | np.ndarray, tracks: Sequence[Any], *, frame_t: int | None = None, tail_length: int | None = None) -> np.ndarray
```

Render `tracks` overlaid onto `imp` as an `(H, W, 3)` `uint8` RGB preview.

## 3D Morphology, Filtering & Object Analysis

3D mathematical morphology, spatial filtering, and object/surface descriptors.

### `erode_3d`

```python
api.erode_3d(volume: np.ndarray | ImagePlus, selem: np.ndarray | None = None, *, radius: int = 1, iterations: int = 1) -> np.ndarray | ImagePlus
```

3D (or 2D) binary/grayscale morphological erosion.

### `dilate_3d`

```python
api.dilate_3d(volume: np.ndarray | ImagePlus, selem: np.ndarray | None = None, *, radius: int = 1, iterations: int = 1) -> np.ndarray | ImagePlus
```

3D (or 2D) binary/grayscale morphological dilation.

### `opening_3d`

```python
api.opening_3d(volume: np.ndarray | ImagePlus, selem: np.ndarray | None = None, *, radius: int = 1, iterations: int = 1) -> np.ndarray | ImagePlus
```

3D (or 2D) morphological opening (`dilate(erode(volume))`).

### `closing_3d`

```python
api.closing_3d(volume: np.ndarray | ImagePlus, selem: np.ndarray | None = None, *, radius: int = 1, iterations: int = 1) -> np.ndarray | ImagePlus
```

3D (or 2D) morphological closing (`erode(dilate(volume))`).

### `tophat_3d`

```python
api.tophat_3d(volume: np.ndarray | ImagePlus, selem: np.ndarray | None = None, *, radius: int = 1) -> np.ndarray | ImagePlus
```

3D white top-hat filter (`volume - opening_3d(volume)`).

### `fill_holes_3d`

```python
api.fill_holes_3d(mask: np.ndarray | ImagePlus, *, connectivity: int = 6) -> np.ndarray | ImagePlus
```

Fill enclosed interior 3D (or 2D) voids using exterior BFS flood fill.

### `clear_border_3d`

```python
api.clear_border_3d(labels_or_mask: np.ndarray | ImagePlus, *, buffer_size: int = 0) -> np.ndarray | ImagePlus
```

Remove objects touching the image/volume border (optionally within `buffer_size` voxels).

### `gaussian_filter_3d`

```python
api.gaussian_filter_3d(volume: np.ndarray | ImagePlus, sigma: float | int | tuple[float, ...] | list[float]) -> np.ndarray | ImagePlus
```

Separable 3D (or 2D) Gaussian smoothing with reflect (`symmetric`) padding.

### `median_filter_3d`

```python
api.median_filter_3d(volume: np.ndarray | ImagePlus, size: int | tuple[int, ...] | list[int] = 3) -> np.ndarray | ImagePlus
```

Pure-NumPy 3D (or 2D) sliding-window median filter.

### `distance_transform_3d`

```python
api.distance_transform_3d(mask: ImagePlus | np.ndarray, spacing: tuple[float, ...] | None = None) -> np.ndarray
```

Compute exact anisotropic 3D (or 2D) Euclidean distance transform (`float32`).

### `watershed_3d`

```python
api.watershed_3d(mask: ImagePlus | np.ndarray, min_distance: float = 2.0, spacing: tuple[float, ...] | None = None, connectivity: int = 6) -> tuple[np.ndarray, int]
```

Separate touching 3D (or 2D) objects via EDT local-maxima seeded watershed.

### `label_objects_3d`

```python
api.label_objects_3d(mask: ImagePlus | np.ndarray, connectivity: int = 26) -> tuple[np.ndarray, int]
```

Label 2D/3D connected components (`0` = background, `1..n_objects`).

### `analyze_morphology_3d`

```python
api.analyze_morphology_3d(labels: np.ndarray | ImagePlus, intensity: np.ndarray | ImagePlus | None = None, *, voxel_size: tuple[float, ...] | list[float] = (1.0, 1.0, 1.0))
```

Compute 3D morphological and intensity descriptors for each positive label.

### `surface_area_3d`

```python
api.surface_area_3d(mask_or_labels: np.ndarray | ImagePlus, *, voxel_size: tuple[float, ...] | list[float] = (1.0, 1.0, 1.0)) -> float | dict[int, float]
```

Estimate calibrated 3D boundary-face surface area for a binary mask or integer labels.

### `sphericity_3d`

```python
api.sphericity_3d(volume: float, surface_area: float) -> float
```

Compute Wadell 3D sphericity `(pi^(1/3) * (6*V)^(2/3)) / S` clamped to `[0.0, 1.0]`.

### `analyze_objects_3d`

```python
api.analyze_objects_3d(mask: ImagePlus | np.ndarray, intensity: ImagePlus | np.ndarray | None = None, *, watershed: bool = False, min_distance: float = 2.0, connectivity: int | None = None, spacing: tuple[float, ...] | None = None, unit: str | None = None, origin: tuple[float, ...] | None = None, is_labels: bool = False, show: bool = False) -> tuple[np.ndarray, list[dict[str, Any]]]
```

Segment and measure 3D/2D objects, returning `(labels, rows)`.

### `measure_objects_3d`

```python
api.measure_objects_3d(labels: np.ndarray | ImagePlus, intensity: np.ndarray | ImagePlus | None = None, spacing: tuple[float, ...] | None = None, unit: str | None = None, origin: tuple[float, ...] | None = None) -> list[dict[str, Any]]
```

Measure morphological and intensity properties of labeled 3D (or 2D) objects.

## 3D Volumes, Resampling & Projections

Isotropic/arbitrary resampling, orthogonal views, oblique reslicing, and depth-coded projections.

### `make_isotropic_3d`

```python
api.make_isotropic_3d(volume: np.ndarray | ImagePlus, *, voxel_size: tuple[float, float, float] | None = None, target_voxel_size: float | None = None, order: int = 1) -> np.ndarray | ImagePlus
```

Resample an anisotropic 3D volume to isotropic voxel spacing `target_voxel_size`.

### `resample_volume_3d`

```python
api.resample_volume_3d(volume: np.ndarray | ImagePlus, *, scale_factors: tuple[float, float, float] | None = None, output_shape: tuple[int, int, int] | None = None, target_spacing: tuple[float, float, float] | None = None, order: int = 1, mode: str = 'edge', cval: float = 0.0) -> np.ndarray | ImagePlus
```

Pure-NumPy 3D trilinear (`order=1`) or nearest (`order=0`) resampling.

### `extract_ortho_slices`

```python
api.extract_ortho_slices(volume: np.ndarray | ImagePlus, *, position: tuple[int, int, int] | None = None, isotropic: bool = False, voxel_size: tuple[float, float, float] | None = None)
```

Extract orthogonal `xy` `(H, W)`, `xz` `(Z, W)`, and `yz` `(H, Z)` slices at `position`.

### `compose_ortho_view`

```python
api.compose_ortho_view(volume: np.ndarray | ImagePlus, *, position: tuple[int, int, int] | None = None, gap: int = 4, crosshair: bool = True, isotropic: bool = True, voxel_size: tuple[float, float, float] | None = None, gap_value: float = 0.0) -> np.ndarray | ImagePlus
```

Compose a 2D orthogonal-view layout placing `xy`, `yz`, and `xz` slices.

### `project_volume_3d`

```python
api.project_volume_3d(volume: np.ndarray | ImagePlus, *, angle_deg: float = 0.0, axis: str = 'y', mode: str = 'max', voxel_size: tuple[float, float, float] | None = None, order: int = 1) -> np.ndarray | ImagePlus
```

3D angled volume rotation and ray projection around `axis` (`"x"`, `"y"`, or `"z"`).

### `depth_coded_projection`

```python
api.depth_coded_projection(volume: np.ndarray | ImagePlus, *, colormap: str = 'fire', mode: str = 'max') -> np.ndarray | ImagePlus
```

Create a Z-depth color-coded `(H, W, 3)` `uint8` RGB (or `COLOR_RGB` `ImagePlus`) projection.

### `reslice_oblique_3d`

```python
api.reslice_oblique_3d(volume: np.ndarray | ImagePlus, *, origin: tuple[float, float, float], normal: tuple[float, float, float], output_shape: tuple[int, int] = (64, 64), spacing: float = 1.0, up_hint: tuple[float, float, float] | None = None, order: int = 1, cval: float = 0.0) -> np.ndarray | ImagePlus
```

Extract an arbitrary oblique 2D plane through `origin` perpendicular to `normal`.

## Spectral Unmixing, FRET & Kinetics

Linear spectral unmixing, bleed-through/FRET efficiency, and FRAP/exponential decay fitting.

### `unmix_spectral`

```python
api.unmix_spectral(stack: np.ndarray | ImagePlus, mixing_matrix: Any, *, method: str = 'nnls', background: Any = None, n_iter: int = 200) -> tuple[np.ndarray | ImagePlus, float]
```

Linearly unmix a multi-channel stack or `ImagePlus` using mixing matrix `M`.

### `correct_bleedthrough`

```python
api.correct_bleedthrough(donor: np.ndarray | ImagePlus, acceptor: np.ndarray | ImagePlus, fret: np.ndarray | ImagePlus, *, donor_bt: float, acceptor_bt: float) -> np.ndarray
```

Compute sensitized-emission FRET image `Fc = I_fret - alpha * I_donor - beta * I_acceptor`.

### `compute_fret_efficiency`

```python
api.compute_fret_efficiency(channel_a: np.ndarray | ImagePlus, channel_b: np.ndarray | ImagePlus, *, mode: str = 'acceptor_photobleaching', g_factor: float = 1.0, mask: Any = None, epsilon: float = 1e-09) -> tuple[np.ndarray, dict[str, float]]
```

Compute pixel-wise FRET efficiency map and summary stats.

### `compute_fret_ratio`

```python
api.compute_fret_ratio(donor: np.ndarray | ImagePlus, acceptor: np.ndarray | ImagePlus, *, mask: Any = None, background_donor: float = 0.0, background_acceptor: float = 0.0, epsilon: float = 1e-09) -> tuple[np.ndarray, dict[str, float]]
```

Compute background-subtracted acceptor/donor FRET ratio map and summary statistics.

### `fit_frap_recovery`

```python
api.fit_frap_recovery(times: Sequence[float] | np.ndarray, intensities: Sequence[float] | np.ndarray, *, pre_bleach: float | None = None)
```

Fit single-exponential FRAP recovery `I(t) = I0 + A * (1 - exp(-t / tau))`.

### `fit_exponential_decay`

```python
api.fit_exponential_decay(times: Sequence[float] | np.ndarray, intensities: Sequence[float] | np.ndarray, *, components: int = 1)
```

Fit mono- or bi-exponential decay `C + sum_k A_k * exp(-t / tau_k)` via variable projection.

## Stitching & Rigid/Affine Registration

2D grid stitching, phase-correlation/rigid alignment, and affine warping.

### `stitch_grid`

```python
api.stitch_grid(tile_grid: Sequence[Sequence[Any]], *, overlap: float = 0.15, compute_overlap: bool = True, blend: str = 'linear', upsample_factor: int = 4)
```

Stitch a 2D grid `tile_grid[r][c]` of NumPy arrays or `ImagePlus` tiles.

### `stitch_stage_positions`

```python
api.stitch_stage_positions(tiles: Sequence[ImagePlus | np.ndarray], positions: Sequence[tuple[float, ...]], *, pixel_size: float | tuple[float, ...] = 1.0, refine: bool = True, max_shift: int | None = None, blend: str = 'linear', fill_value: float = 0.0) -> Any
```

Stitch 2D or 3D tiles from physical or pixel microscope stage positions.

### `order_tiles_grid`

```python
api.order_tiles_grid(tiles: Sequence[Any], rows: int, cols: int, *, order: str = 'row_by_row', start: str = 'top_left') -> list[list[Any]]
```

Arrange a flat sequence of acquired tiles into a 2D `grid[row][col]` layout.

### `blend_tiles`

```python
api.blend_tiles(tiles: Any, positions: Any, *, blend: str = 'linear', fill_value: float = 0.0) -> np.ndarray
```

Composite 2D, `(H, W, C)`, or `(C, H, W)` tiles into a unified mosaic canvas.

### `estimate_shift`

```python
api.estimate_shift(reference: ImagePlus | np.ndarray, moving: ImagePlus | np.ndarray, upsample_factor: int = 10) -> tuple[float, ...]
```

Estimate subpixel translation `(dy, dx)` or `(dz, dy, dx)` aligning `moving` to `reference`.

### `apply_shift`

```python
api.apply_shift(arr: np.ndarray | ImagePlus, shift: tuple[float, ...], border_mode: str = 'constant', fill_value: float = 0.0) -> np.ndarray
```

Translate a 2D or 3D array by `shift` `(dy, dx)` or `(dz, dy, dx)` via linear interpolation.

### `estimate_rigid_transform`

```python
api.estimate_rigid_transform(reference: Any, moving: Any, *, angle_range: tuple[float, float] = (-30.0, 30.0), angle_step: float = 1.0, refine: bool = True) -> tuple[float, float, float, np.ndarray]
```

Estimate 2D rigid alignment `(angle_deg, dy, dx, matrix_2x3)` mapping `moving` to `reference`.

### `warp_affine_2d`

```python
api.warp_affine_2d(image: ImagePlus | np.ndarray, matrix: Any, *, output_shape: tuple[int, int] | None = None, order: int = 1, cval: float = 0.0) -> ImagePlus | np.ndarray
```

Warp a 2D `(H, W)` or `(H, W, C)` image (or `ImagePlus`) by a forward `(y, x)` affine matrix.

### `register_stack`

```python
api.register_stack(imp: ImagePlus, reference: str = 'first', channel: int = 1, upsample_factor: int = 10, mode: str = 'translation', *, show: bool = False) -> tuple[ImagePlus, list[tuple[float, float]]]
```

Align a stack or hyperstack across Z/T frames and return `(aligned_imp, shifts)`.

### `register_rigid_stack`

```python
api.register_rigid_stack(stack: Any, *, reference_index: int = 0, angle_range: tuple[float, float] = (-20.0, 20.0), angle_step: float = 1.0) -> tuple[Any, list[tuple[float, float, float]]]
```

Rigidly align a `(T, Y, X)` NumPy stack or multi-slice `ImagePlus` onto `reference_index`.

### `register_volume_timelapse`

```python
api.register_volume_timelapse(imp: ImagePlus, *, reference: str = 'first', channel: int = 1, upsample_factor: int = 10) -> tuple[ImagePlus, list[tuple[float, float, float]]]
```

Rigidly register a 3D+T `ImagePlus` volume timelapse across time using 3D phase correlation.

## Optical Flow, PIV & Elastic Registration

Dense Lucas-Kanade/Horn-Schunck flow, PIV cross-correlation, kinematics, and elastic stack alignment.

### `optical_flow_lk`

```python
api.optical_flow_lk(frame0: np.ndarray | ImagePlus, frame1: np.ndarray | ImagePlus, *, window_radius: int = 4, sigma: float = 1.0, tau: float = 0.0001) -> np.ndarray
```

Compute dense single-scale Gaussian-windowed Lucas-Kanade optical flow `(2, H, W)`.

### `optical_flow_hs`

```python
api.optical_flow_hs(frame0: np.ndarray | ImagePlus, frame1: np.ndarray | ImagePlus, *, alpha: float = 1.0, n_iter: int = 100, tol: float = 0.0001, sigma: float = 1.0) -> np.ndarray
```

Compute dense Horn-Schunck variational optical flow `(2, H, W)` `(vy, vx)`.

### `optical_flow_pyramid`

```python
api.optical_flow_pyramid(frame0: np.ndarray | ImagePlus, frame1: np.ndarray | ImagePlus, *, method: str = 'lk', levels: int = 3, window_radius: int = 4, alpha: float = 1.0, n_iter: int = 50, warp_iters: int = 3, sigma: float = 1.0) -> np.ndarray
```

Compute coarse-to-fine Gaussian pyramid optical flow `(2, H, W)` `(vy, vx)`.

### `piv_flow`

```python
api.piv_flow(frame0: np.ndarray | ImagePlus, frame1: np.ndarray | ImagePlus, *, block_size: int = 16, overlap: int = 8, search_radius: int | None = None, upsample: bool = True)
```

Compute block cross-correlation PIV over overlapping interrogation windows.

### `warp_flow_2d`

```python
api.warp_flow_2d(image: np.ndarray | ImagePlus, flow: np.ndarray, *, order: int = 1, mode: str = 'edge', cval: float = 0.0) -> np.ndarray | ImagePlus
```

Pull-back dense displacement warp `out[y, x] = image(y + fy, x + fx)`.

### `flow_kinematics`

```python
api.flow_kinematics(flow: np.ndarray, *, pixel_size: float | tuple[float, float] = 1.0, dt: float = 1.0)
```

Compute physical velocity, divergence, curl, and strain invariants from 2D flow.

### `register_elastic_stack`

```python
api.register_elastic_stack(stack: np.ndarray | ImagePlus, *, reference_index: int = 0, method: str = 'lk', levels: int = 3, window_radius: int = 4, alpha: float = 1.0, mode: str = 'reference') -> tuple[np.ndarray | ImagePlus, np.ndarray]
```

Elastically align a `(T, H, W)` stack or multi-slice `ImagePlus`.

## Filaments, Vesselness & Skeletons

Multi-scale ridge/vessel enhancement, skeleton graph analysis, and filament tracing.

### `frangi_vesselness`

```python
api.frangi_vesselness(image: np.ndarray | ImagePlus, *, sigmas: float | Sequence[float] = (1.0, 2.0, 3.0), alpha: float = 0.5, beta: float = 0.5, gamma: float | None = None, black_ridges: bool = False) -> np.ndarray | ImagePlus
```

Compute multi-scale 2D or 3D Frangi vesselness filter taking max response across `sigmas`.

### `tubeness_filter`

```python
api.tubeness_filter(image: np.ndarray | ImagePlus, *, sigma: float = 2.0) -> np.ndarray | ImagePlus
```

Compute Fiji Tubeness response for a 2D/3D `np.ndarray` or `ImagePlus`.

### `skeletonize_2d`

```python
api.skeletonize_2d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray
```

Thin a 2D binary mask to a 1-pixel-thin 8-connected boolean skeleton via Zhang-Suen.

### `skeletonize_3d`

```python
api.skeletonize_3d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray
```

Thin a 3D binary volume to a 1-voxel-thin 26-connected boolean skeleton via Lee (1994).

### `analyze_skeleton`

```python
api.analyze_skeleton(skeleton_mask: np.ndarray | ImagePlus, *, pixel_size: float = 1.0, voxel_size: tuple[float, float, float] | None = None)
```

Analyze a 2D (8-connected) or 3D (26-connected) skeleton into endpoints, junctions, trees, and branches.

### `trace_filament`

```python
api.trace_filament(image: np.ndarray | ImagePlus, start: tuple[int, int] | tuple[int, int, int], end: tuple[int, int] | tuple[int, int, int], *, ridge_sigma: float = 1.5, cost_power: float = 2.0, voxel_size: tuple[float, float, float] | None = None) -> tuple[np.ndarray, float]
```

Trace an 8-connected (2D) or 26-connected (3D) shortest path along a bright filament.

### `read_swc`

```python
api.read_swc(path: str | os.PathLike[str], *, strict: bool = True)
```

Read a standard 7-column neuromorphology `.swc` file into an `SWCReconstruction`.

### `write_swc`

```python
api.write_swc(data: Any, path: str | os.PathLike[str], *, structure_type: int = 3, default_radius: float = 1.0, voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0), header: Sequence[str] | None = None) -> pathlib.Path
```

Write an `SWCReconstruction`, `SkeletonGraph`, or sequence of `SWCNode`s to `.swc`.

## Cell Segmentation, Texture & Spatial Statistics

Nuclei/cytoplasm segmentation, translocation ratios, GLCM texture, and Ripley's K statistics.

### `segment_nuclei`

```python
api.segment_nuclei(image: ImagePlus | np.ndarray, *, min_distance: int = 5, threshold: float | None = None, sigma: float = 1.0, min_area: int = 10, max_area: int | None = None) -> np.ndarray
```

Segment touching 2D nuclei using smoothing, Otsu thresholding, EDT, and watershed.

### `segment_nuclei_3d`

```python
api.segment_nuclei_3d(volume: ImagePlus | np.ndarray, *, min_distance: int = 5, threshold: float | None = None, sigma: float | tuple[float, float, float] = 1.0, voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0), min_volume: int = 20, max_volume: int | None = None) -> np.ndarray
```

Segment touching 3D nuclei using anisotropic smoothing, thresholding, 3D EDT, and watershed.

### `segment_cytoplasm`

```python
api.segment_cytoplasm(nuclei_labels: ImagePlus | np.ndarray, cyto_image: ImagePlus | np.ndarray | None = None, *, max_radius: float = 15.0, threshold: float | None = None, method: str = 'voronoi') -> tuple[np.ndarray, np.ndarray]
```

Partition cytoplasm around segmented nuclei using Voronoi or watershed expansion.

### `segment_cytoplasm_3d`

```python
api.segment_cytoplasm_3d(volume: ImagePlus | np.ndarray, nuclei_labels: np.ndarray, *, threshold: float | None = None, sigma: float | tuple[float, float, float] = 1.0, voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0), max_distance: float | None = None, min_volume: int = 20) -> np.ndarray
```

Segment 3D cell cytoplasm volumes seeded from 3D nuclear labels.

### `expand_labels`

```python
api.expand_labels(labels: ImagePlus | np.ndarray, *, distance: float = 5.0, mask: ImagePlus | np.ndarray | None = None) -> np.ndarray
```

Expand labeled regions outward by exact Euclidean Voronoi up to `distance`.

### `measure_nuc_cyto_ratio`

```python
api.measure_nuc_cyto_ratio(signal_image: ImagePlus | np.ndarray, nuclei_labels: ImagePlus | np.ndarray, cytoplasm_labels: ImagePlus | np.ndarray, *, background: float = 0.0) -> list[dict[str, float]]
```

Measure nuclear vs cytoplasmic intensity and translocation ratios per cell.

### `glcm_features`

```python
api.glcm_features(image: ImagePlus | np.ndarray, *, distances: Sequence[int] = (1,), angles: Sequence[float] = (0.0, 45.0, 90.0, 135.0), levels: int = 32, symmetric: bool = True, mask: ImagePlus | np.ndarray | None = None) -> dict[str, float]
```

Compute averaged Gray-Level Co-occurrence Matrix (GLCM) texture descriptors.

### `ripley_k`

```python
api.ripley_k(points: np.ndarray, radii: Sequence[float] | np.ndarray, *, bounds: tuple[float, float, float, float]) -> tuple[np.ndarray, np.ndarray]
```

Compute border-corrected Ripley's `K(r)` and Besag's `L(r) - r`.

### `nearest_neighbor_distances`

```python
api.nearest_neighbor_distances(points: np.ndarray) -> np.ndarray
```

Compute exact Euclidean nearest-neighbor distance for each `(y, x)` point.

### `clark_evans_index`

```python
api.clark_evans_index(points: np.ndarray, *, bounds: tuple[float, float, float, float]) -> float
```

Compute Clark-Evans aggregation index `R` with Donnelly finite-window correction.

### `ripley_k_cross`

```python
api.ripley_k_cross(points_a: np.ndarray, points_b: np.ndarray, radii: Sequence[float] | np.ndarray, *, bounds: tuple[float, float, float, float]) -> tuple[np.ndarray, np.ndarray]
```

Compute bivariate Ripley cross-K `(K_AB(r), L_AB(r) - r)` between two 2D point patterns.

### `relate_objects`

```python
api.relate_objects(parent_labels: ImagePlus | np.ndarray, child_labels: ImagePlus | np.ndarray, *, min_overlap: float = 0.5) -> dict[str, Any]
```

Relate child objects (e.g., nuclei) to parent objects (e.g., cells) by overlap.

### `assign_spots_to_cells`

```python
api.assign_spots_to_cells(spots: Sequence[Any] | np.ndarray, cell_labels: ImagePlus | np.ndarray, *, nuclei_labels: ImagePlus | np.ndarray | None = None, max_distance: float = 0.0) -> list[dict[str, Any]]
```

Assign spot coordinates / `Spot` objects to segmented cells (and optional nuclear vs cytoplasmic compartments).

### `measure_objects`

```python
api.measure_objects(image: ImagePlus | np.ndarray, labels: ImagePlus | np.ndarray, *, channels: Sequence[int] | None = None, channel_names: Sequence[str] | None = None, background_method: str | None = None, background_radius: float = 50.0, radial_shells: int = 0, measure_neighbors: bool = True, spacing: tuple[float, ...] | None = None, as_dataframe: bool = False, as_anndata: bool = False) -> list[dict[str, Any]] | Any
```

Measure per-object morphology, multi-channel intensity, radial shells, and spatial neighbors.

### `to_anndata`

```python
api.to_anndata(rows: Sequence[Mapping[str, Any]], *, feature_cols: Sequence[str] | None = None, obs_cols: Sequence[str] | None = None) -> Any
```

Convert single-cell measurement rows to an `anndata.AnnData` (optional dependency).

### `from_anndata`

```python
api.from_anndata(adata: Any, *, include_spatial: bool = True) -> list[dict[str, Any]]
```

Extract single-cell measurement row dictionaries from an `AnnData` object.

## High-Content Assay QC & Dose-Response

Plate metadata parsing, hierarchical replicate aggregation, Z'/SSMD quality control, and 4PL curve fitting.

### `parse_plate_metadata`

```python
api.parse_plate_metadata(paths_or_names: Sequence[str | os.PathLike[str]], *, pattern: str | None = None, well_map: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]
```

Extract well, plate, field, channel, and experimental metadata from filenames or paths.

### `summarize_replicates`

```python
api.summarize_replicates(rows: Sequence[Mapping[str, Any]], *, value_col: str, replicate_col: str = 'replicate', condition_col: str = 'condition') -> dict[str, Any]
```

Aggregate technical replicates into biological replicate summaries and ICC.

### `z_prime_factor`

```python
api.z_prime_factor(positive_controls: Sequence[float] | np.ndarray, negative_controls: Sequence[float] | np.ndarray, *, robust: bool = False) -> float
```

Compute assay Z'-factor (or robust MAD-based Z'-factor when `robust=True`).

### `ssmd`

```python
api.ssmd(positive_controls: Sequence[float] | np.ndarray, negative_controls: Sequence[float] | np.ndarray, *, robust: bool = False) -> float
```

Compute Strictly Standardized Mean Difference (SSMD) between positive and negative controls.

### `compare_conditions`

```python
api.compare_conditions(rows: Sequence[Mapping[str, Any]], *, value_col: str, condition_col: str = 'condition', control: str | None = None, replicate_col: str | None = None, method: str = 'welch', correction: str = 'bh') -> list[dict[str, Any]]
```

Run statistical condition comparisons (Welch t, Mann-Whitney U, or permutation) with multiple-testing correction.

### `fit_dose_response_4pl`

```python
api.fit_dose_response_4pl(doses: Sequence[float] | np.ndarray, responses: Sequence[float] | np.ndarray) -> dict[str, Any]
```

Fit a 4-parameter logistic (4PL) dose-response curve returning `bottom`, `top`, `ec50`, `hill`, and `r2`.

## Single-Molecule Localization Microscopy (SMLM)

Subpixel Gaussian emitter fitting, blinking merge, RCC drift correction, rendering, and FRC resolution.

### `fit_gaussian_emitter_2d`

```python
api.fit_gaussian_emitter_2d(patch: np.ndarray, *, initial_sigma: float = 1.3, method: str = 'lsq', pixel_size: float = 1.0, gain: float = 1.0, offset: float = 0.0, max_iter: int = 30, frame: int = 0)
```

Fit a 2D Gaussian PSF to a single ROI `patch` and return an `Emitter`.

### `localize_emitters`

```python
api.localize_emitters(data: np.ndarray | ImagePlus, *, sigma_psf: float = 1.3, threshold: float | None = None, threshold_factor: float = 3.0, fit_radius: int = 3, method: str = 'lsq', pixel_size: float | None = None, gain: float = 1.0, offset: float = 0.0) -> list[Any]
```

Detect and fit sub-pixel emitters across a 2D image, 3D stack, or `ImagePlus`.

### `calibrate_astigmatism`

```python
api.calibrate_astigmatism(bead_stack: np.ndarray | ImagePlus, z_positions: Sequence[float] | np.ndarray, *, sigma_psf: float = 1.3, fit_radius: int = 4, method: str = 'lsq', threshold: float | None = None, threshold_factor: float = 4.0, gain: float = 1.0, offset: float = 0.0, z_unit: str = 'nm', fit_higher_order: bool = True)
```

Calibrate 3D astigmatic PSF defocus curves `sigma_x(z), sigma_y(z)` from a bead z-stack.

### `localize_emitters_3d`

```python
api.localize_emitters_3d(data: np.ndarray | ImagePlus, calibration: Any, *, sigma_psf: float = 1.3, threshold: float | None = None, threshold_factor: float = 3.0, fit_radius: int = 4, method: str = 'lsq', pixel_size: float | None = None, gain: float = 1.0, offset: float = 0.0, max_z_residual: float | None = None) -> list[Any]
```

Localize 3D astigmatic emitters and populate `z` and `uncertainty_z` via Huang (2008).

### `merge_blinking_emitters`

```python
api.merge_blinking_emitters(emitters: Sequence[Any], *, max_distance: float = 1.0, max_off_frames: int = 1) -> list[Any]
```

Merge multi-frame blinking detections within `max_distance` and `max_off_frames`.

### `correct_smlm_drift`

```python
api.correct_smlm_drift(emitters: Sequence[Any], *, n_bins: int = 5, pixel_size_hist: float = 0.25, max_shift: float = 10.0) -> tuple[list[Any], np.ndarray]
```

Estimate and remove lateral stage drift via Redundant Cross-Correlation (RCC).

### `render_superres`

```python
api.render_superres(emitters: Sequence[Any], *, shape: tuple[int, int] | None = None, pixel_size: float = 0.1, mode: str = 'gaussian', fixed_sigma: float | None = None) -> np.ndarray
```

Render localized `emitters` into a 2D `float32` super-resolution image.

### `fourier_ring_correlation`

```python
api.fourier_ring_correlation(source_a: Sequence[Any] | np.ndarray, source_b: Sequence[Any] | np.ndarray | None = None, *, pixel_size: float = 0.1, shape: tuple[int, int] | None = None, threshold: float | str = '1/7', seed: int = 0)
```

Compute Fourier Ring Correlation (FRC) curve and resolution from half-images or emitters.

## Kymographs, Profiling & Fiber Orientation

Kymograph reslicing, transport velocity estimation, radial/azimuthal profiles, and structure-tensor orientation.

### `build_kymograph`

```python
api.build_kymograph(stack: np.ndarray | ImagePlus, points: Sequence[tuple[float, float]] | np.ndarray | Roi, *, line_width: int = 1, step: float = 1.0, summary: str = 'mean', coord_order: str = 'yx') -> np.ndarray | ImagePlus
```

Build a `(T, N_arc)` kymograph along a polyline or line ROI across all frames.

### `estimate_kymograph_velocities`

```python
api.estimate_kymograph_velocities(kymograph: np.ndarray | ImagePlus, *, pixel_size: float = 1.0, frame_interval: float = 1.0, sigma: float = 1.2, coherency_threshold: float = 0.3)
```

Estimate signed transport velocities `dx/dt` from a `(T, X)` kymograph via structure tensor.

### `radial_profile`

```python
api.radial_profile(image: np.ndarray | ImagePlus, *, center: tuple[float, float] | None = None, max_radius: float | None = None, bin_width: float = 1.0, pixel_size: float = 1.0, statistic: str = 'mean')
```

Compute a radially binned profile around `center` in `(y, x)` coordinates.

### `azimuthal_profile`

```python
api.azimuthal_profile(image: np.ndarray | ImagePlus, *, center: tuple[float, float] | None = None, r_min: float = 0.0, r_max: float | None = None, n_bins: int = 36, degrees: bool = True) -> tuple[np.ndarray, np.ndarray]
```

Compute mean intensity as a function of azimuthal angle in `[r_min, r_max]`.

### `structure_tensor_orientation`

```python
api.structure_tensor_orientation(data: np.ndarray | ImagePlus, *, sigma: float = 1.5, gradient_sigma: float = 0.5, degrees: bool = False)
```

Compute local 2D or 3D structure-tensor orientation, coherency, and energy.

### `directionality_histogram`

```python
api.directionality_histogram(image_or_field: np.ndarray | ImagePlus | Any, *, n_bins: int = 90, sigma: float = 1.5, weight_by_coherency: bool = True)
```

Compute a weighted orientation histogram over `[-90, 90)` degrees and nematic order metrics.

## Denoising & Extended Depth of Field

Edge-preserving filters (bilateral, anisotropic diffusion, NLM), Anscombe VST, and multi-focus EDOF.

### `bilateral_filter_2d`

```python
api.bilateral_filter_2d(image: np.ndarray | ImagePlus, *, sigma_spatial: float = 2.0, sigma_range: float | None = None, radius: int | None = None) -> np.ndarray | ImagePlus
```

Edge-preserving 2D bilateral smoother for `np.ndarray` or `ImagePlus`.

### `anisotropic_diffusion_2d`

```python
api.anisotropic_diffusion_2d(image: np.ndarray | ImagePlus, *, n_iter: int = 15, kappa: float = 20.0, gamma: float = 0.15, option: int = 1) -> np.ndarray | ImagePlus
```

Perona-Malik 2D anisotropic diffusion for `np.ndarray` or `ImagePlus`.

### `non_local_means_2d`

```python
api.non_local_means_2d(image: np.ndarray | ImagePlus, *, patch_radius: int = 2, search_radius: int = 5, h: float | None = None, sigma: float = 0.0) -> np.ndarray | ImagePlus
```

Fast vectorized 2D non-local means denoiser for `np.ndarray` or `ImagePlus`.

### `anscombe_denoise`

```python
api.anscombe_denoise(image: np.ndarray | ImagePlus, *, gain: float = 1.0, read_noise: float = 0.0, baseline: float = 0.0, method: str = 'nlm', h: float = 1.0, sigma_spatial: float = 1.5) -> np.ndarray | ImagePlus
```

Poisson-Gaussian denoising via Generalized Anscombe VST and Makitalo-Foi inverse.

### `extended_depth_of_field`

```python
api.extended_depth_of_field(stack: np.ndarray | ImagePlus, *, method: str = 'laplacian', window_size: int = 5, temperature: float | None = None, smooth_height_sigma: float = 1.0) -> tuple[np.ndarray | ImagePlus, np.ndarray]
```

Fuse a multi-focus `(Z, H, W)` stack or `ImagePlus` into an all-in-focus image and height map.

## Time-Series, Bleaching & Calcium Analysis

Photobleaching correction, deflickering, ROI traces, dF/F0, transient detection, AR(1) deconvolution, and correlation.

### `correct_bleaching`

```python
api.correct_bleaching(data: ImagePlus | np.ndarray, *, method: str = 'exponential', offset: float = 0.0, background: float = 0.0, clip: bool = True)
```

Correct photobleaching intensity decay across time-lapse frames.

### `deflicker_stack`

```python
api.deflicker_stack(data: ImagePlus | np.ndarray, *, mode: str = 'multiplicative', smooth_window: int = 5, robust: bool = True) -> np.ndarray | ImagePlus
```

Stabilize frame-to-frame excitation flicker against a smoothed temporal baseline.

### `extract_roi_traces`

```python
api.extract_roi_traces(data: ImagePlus | np.ndarray, rois: Sequence[Roi] | np.ndarray, *, neuropil_radius: int = 0, neuropil_gap: int = 2, neuropil_factor: float = 0.7, statistic: str = 'mean') -> dict[str, np.ndarray]
```

Extract raw and optional annular neuropil-corrected fluorescence traces per ROI.

### `compute_dff`

```python
api.compute_dff(traces: np.ndarray | Sequence[float], *, method: str = 'rolling_percentile', window: int = 31, percentile: float = 15.0, baseline_frames: slice | int | Sequence[int] | np.ndarray | None = None, smooth_f0_window: int = 0, eps: float = 1e-09, return_zscore: bool = False) -> dict[str, np.ndarray]
```

Compute baseline `F0` and fractional fluorescence change `dF/F0 = (F - F0) / F0`.

### `detect_transients`

```python
api.detect_transients(traces: np.ndarray | Sequence[float], *, onset_sigma: float = 3.0, offset_sigma: float = 1.0, min_duration: int = 2, min_separation: int = 2, frame_rate_hz: float = 1.0)
```

Detect transient events using MAD noise estimation and hysteresis thresholding.

### `deconvolve_calcium_ar1`

```python
api.deconvolve_calcium_ar1(traces: np.ndarray | Sequence[float], *, gamma: float | None = None, decay_tau_frames: float | None = None, lam: float = 0.1, max_iter: int = 200, nonneg: bool = True) -> tuple[np.ndarray, np.ndarray]
```

Deconvolve AR(1) calcium traces into denoised calcium and inferred spike trains.

### `correlate_traces`

```python
api.correlate_traces(traces: np.ndarray | Sequence[float] | Sequence[Sequence[float]], *, max_lag: int = 0, demean: bool = True) -> dict[str, np.ndarray]
```

Compute zero-lag Pearson correlation and optional lagged cross-correlation matrices.

## Brightfield Pathology & Stain Unmixing

Optical density conversion, Ruifrok/Macenko stain unmixing, Reinhard normalization, tissue masking, and H-score.

### `rgb_to_optical_density`

```python
api.rgb_to_optical_density(image: np.ndarray | ImagePlus, *, white_level: float = 255.0, eps: float = 1.0) -> np.ndarray
```

Convert `(H, W, 3)` RGB array or `COLOR_RGB` `ImagePlus` to Beer-Lambert optical density.

### `optical_density_to_rgb`

```python
api.optical_density_to_rgb(od: np.ndarray, *, white_level: float = 255.0, dtype: str | np.dtype = 'uint8') -> np.ndarray
```

Convert `(H, W, 3)` optical density array back to clipped RGB intensities.

### `unmix_stains`

```python
api.unmix_stains(image: np.ndarray | ImagePlus, *, stain: str = 'H&E', stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None, white_level: float = 255.0, nonneg: bool = False)
```

Deconvolve brightfield RGB image into stain concentrations using Ruifrok & Johnston OD vectors.

### `reconstruct_stain_rgb`

```python
api.reconstruct_stain_rgb(stain_concentration: np.ndarray, stain_vector: np.ndarray | Sequence[float], *, white_level: float = 255.0) -> np.ndarray
```

Render an isolated single-stain `(H, W)` concentration channel as `(H, W, 3)` `uint8` RGB.

### `estimate_stain_vectors_macenko`

```python
api.estimate_stain_vectors_macenko(image: np.ndarray | ImagePlus, *, white_level: float = 255.0, od_threshold: float = 0.15, alpha: float = 1.0) -> np.ndarray
```

Estimate dominant 2-stain OD vectors + orthogonal 3rd vector via Macenko SVD angular percentiles.

### `normalize_stain_macenko`

```python
api.normalize_stain_macenko(source: np.ndarray | ImagePlus, *, reference: np.ndarray | ImagePlus | None = None, target_vectors: np.ndarray | Sequence[Sequence[float]] | None = None, white_level: float = 255.0, od_threshold: float = 0.15, alpha: float = 1.0, return_image_plus: bool = False) -> np.ndarray | ImagePlus
```

Normalize source brightfield stain colors and intensities using Macenko decomposition.

### `normalize_color_reinhard`

```python
api.normalize_color_reinhard(source: np.ndarray | ImagePlus, reference: np.ndarray | ImagePlus, *, mask: np.ndarray | ImagePlus | tuple[Any, Any] | None = None, return_image_plus: bool = False) -> np.ndarray | ImagePlus
```

Match color statistics in Ruderman `l-alpha-beta` space from `source` to `reference`.

### `segment_tissue_foreground`

```python
api.segment_tissue_foreground(image: np.ndarray | ImagePlus, *, saturation_min: float = 0.05, brightness_max: float = 235.0, min_od: float = 0.05, min_area: int = 64) -> np.ndarray
```

Segment brightfield tissue foreground mask via Otsu + OD/brightness/saturation gating.

### `quantify_stain_hscore`

```python
api.quantify_stain_hscore(image: np.ndarray | ImagePlus, nuclei_labels: np.ndarray | ImagePlus, *, stain: str = 'H-DAB', target_stain_index: int = 1, thresholds: tuple[float, float, float] | Sequence[float] = (0.15, 0.35, 0.6), stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None, white_level: float = 255.0)
```

Quantify per-nucleus target stain OD and clinical H-score (0..300) over `nuclei_labels`.

## Morphometry, Thickness & Topology

2D/3D local thickness, Euler characteristic, trabecular metrics, MIL anisotropy, Sholl, and fractal lacunarity.

### `local_thickness_2d`

```python
api.local_thickness_2d(mask: np.ndarray | ImagePlus, *, spacing: tuple[float, float] | list[float] | float | None = None, min_radius: float = 0.0) -> np.ndarray
```

Compute 2D Hildebrand & Rüegsegger (1997) maximal-inscribed-disk diameter map.

### `local_thickness_3d`

```python
api.local_thickness_3d(volume: np.ndarray | ImagePlus, *, spacing: tuple[float, float, float] | list[float] | float | None = None, min_radius: float = 0.0) -> np.ndarray
```

Compute 3D Hildebrand & Rüegsegger (1997) maximal-inscribed-sphere diameter map.

### `euler_characteristic`

```python
api.euler_characteristic(mask: np.ndarray | ImagePlus, *, connectivity: int | None = None) -> int
```

Compute exact 2D (4 or 8) or 3D (6 or 26) Euler-Poincaré characteristic `chi`.

### `trabecular_metrics`

```python
api.trabecular_metrics(volume: np.ndarray | ImagePlus, *, spacing: tuple[float, float, float] | list[float] | float | None = None, roi_mask: np.ndarray | None = None)
```

Compute 3D trabecular morphometry, topology, thickness, spacing, and anisotropy metrics.

### `anisotropy_mil`

```python
api.anisotropy_mil(mask: np.ndarray | ImagePlus, *, spacing: tuple[float, ...] | list[float] | float | None = None, n_orientations: int = 26) -> dict[str, Any]
```

Estimate Mean Intercept Length (MIL) stereology and quadratic fabric tensor eigenanalysis.

### `sholl_analysis`

```python
api.sholl_analysis(mask: np.ndarray | ImagePlus, *, origin: tuple[float, ...] | list[float] | None = None, r_min: float | None = None, r_max: float | None = None, r_step: float = 2.0, soma_radius: float = 0.0, spacing: tuple[float, ...] | list[float] | float | None = None)
```

Perform 2D or 3D concentric-shell Sholl arborization analysis.

### `fractal_lacunarity`

```python
api.fractal_lacunarity(mask: np.ndarray | ImagePlus, *, box_sizes: Sequence[int] | np.ndarray | None = None, min_box: int = 2, max_box: int | None = None, num_scales: int = 8)
```

Compute 2D/3D box-counting fractal dimension and integral-image gliding-box lacunarity.

## Trainable Pixel & Object Classification

Multi-scale feature extraction, Random Forest pixel/object classifiers, and JSON model serialization.

### `extract_pixel_features_2d`

```python
api.extract_pixel_features_2d(image: ImagePlus | np.ndarray, *, sigmas: Sequence[float] = (1.0, 2.0, 4.0), features: Sequence[str] = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure')) -> tuple[np.ndarray, tuple[str, ...]]
```

Extract a multi-scale 2D feature stack `(F, H, W)` (`float32`) and feature names.

### `extract_pixel_features_3d`

```python
api.extract_pixel_features_3d(volume: ImagePlus | np.ndarray, *, sigmas: Sequence[float] = (1.0, 2.0), features: Sequence[str] = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure')) -> tuple[np.ndarray, tuple[str, ...]]
```

Extract a multi-scale 3D feature stack `(F, Z, H, W)` (`float32`) and feature names.

### `train_pixel_classifier`

```python
api.train_pixel_classifier(image: ImagePlus | np.ndarray, labels: ImagePlus | np.ndarray | Mapping[str | int, Any], *, sigmas: Sequence[float] = (1.0, 2.0, 4.0), features: Sequence[str] = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure'), n_trees: int = 25, max_depth: int = 8, min_samples_leaf: int = 5, max_samples_per_class: int | None = 2000, class_names: Sequence[str] | Mapping[int, str] | None = None, seed: int = 42)
```

Train a Random Forest pixel classifier from sparse 2D/3D scribbles or `Roi`s.

### `predict_pixel_probabilities`

```python
api.predict_pixel_probabilities(model: Any, image: ImagePlus | np.ndarray, *, batch_rows: int | None = None) -> np.ndarray
```

Predict per-pixel class probabilities `(K, H, W)` or `(K, Z, H, W)` (`float32`).

### `predict_pixel_labels`

```python
api.predict_pixel_labels(model: Any, image: ImagePlus | np.ndarray, *, min_confidence: float = 0.0) -> np.ndarray
```

Predict argmax pixel label map (`int32`), masking predictions below `min_confidence` to `0`.

### `train_object_classifier`

```python
api.train_object_classifier(table_or_rows: ResultsTable | Sequence[Mapping[str, Any]], labels: Sequence[Any] | np.ndarray, *, feature_columns: Sequence[str] | None = None, n_trees: int = 30, max_depth: int = 6, min_samples_leaf: int = 2, seed: int = 42)
```

Train a Random Forest object classifier from a `ResultsTable` or sequence of dicts.

### `predict_object_classes`

```python
api.predict_object_classes(model: Any, table_or_rows: ResultsTable | Sequence[Mapping[str, Any]], *, return_probabilities: bool = False) -> np.ndarray | tuple[np.ndarray, np.ndarray]
```

Predict object class labels (and optional probabilities) on tabular measurements.

### `classifier_to_json`

```python
api.classifier_to_json(model: Any, path: str | pathlib.Path | None = None) -> str
```

Serialize a `PixelClassifierModel` or `ObjectClassifierModel` to clean JSON text.

### `classifier_from_json`

```python
api.classifier_from_json(source: str | pathlib.Path)
```

Deserialize a `PixelClassifierModel` or `ObjectClassifierModel` from JSON text or a path.

## Fourier, Wavelets, Phasors & Phase Retrieval

2D FFT bandpass/destriping, à trous wavelets, Gabor banks, FLIM/spectral phasors, and TIE phase retrieval.

### `bandpass_filter_2d`

```python
api.bandpass_filter_2d(image: np.ndarray | ImagePlus, *, filter_large: float = 40.0, filter_small: float = 3.0, suppress_stripes: str = 'none', tolerance_pct: float = 5.0, autoscale: bool = True, pad_mode: str = 'reflect') -> np.ndarray | ImagePlus
```

Smooth 2D Gaussian FFT bandpass filter with optional directional stripe suppression.

### `destripe_fourier_2d`

```python
api.destripe_fourier_2d(image: np.ndarray | ImagePlus, *, angle_deg: float = 0.0, sigma_perp: float = 3.0, sigma_parallel: float = 0.5, dc_protect: float = 2.0, pad_mode: str = 'reflect') -> np.ndarray | ImagePlus
```

Suppress directional curtain or illumination stripes via a rotated Gaussian wedge notch.

### `atrous_decompose_2d`

```python
api.atrous_decompose_2d(image: np.ndarray | ImagePlus, *, scales: int = 4) -> tuple[list[np.ndarray], np.ndarray]
```

Compute the B3-spline isotropic undecimated *à trous* wavelet transform.

### `atrous_reconstruct_2d`

```python
api.atrous_reconstruct_2d(details: Sequence[np.ndarray], residual: np.ndarray) -> np.ndarray
```

Reconstruct a 2D array from *à trous* `(details, residual)` planes.

### `wavelet_denoise_2d`

```python
api.wavelet_denoise_2d(image: np.ndarray | ImagePlus, *, scales: int = 4, k_sigma: float = 3.0, mode: str = 'soft', preserve_scales: Sequence[int] | None = None) -> np.ndarray | ImagePlus
```

Denoise a 2D image or `ImagePlus` using MAD *à trous* wavelet thresholding.

### `gabor_filter_bank_2d`

```python
api.gabor_filter_bank_2d(image: np.ndarray | ImagePlus, *, orientations: int = 8, wavelengths: Sequence[float] = (4.0, 8.0, 16.0), aspect_ratio: float = 0.5, bandwidth: float = 1.0) -> dict[str, np.ndarray]
```

Evaluate an oriented multi-wavelength 2D complex Gabor filter bank via FFT convolution.

### `compute_phasor`

```python
api.compute_phasor(stack: np.ndarray | ImagePlus, *, harmonic: int = 1, frequency_mhz: float | None = 80.0, calibration_phase_rad: float = 0.0, calibration_mod: float = 1.0, background: float | np.ndarray = 0.0, min_intensity: float = 0.0, axis: int = 0)
```

Compute calibrated discrete Fourier harmonic phasor coordinates `(G, S)` and lifetimes.

### `select_phasor_region`

```python
api.select_phasor_region(phasor: Any, *, center_g: float, center_s: float, radius: float) -> np.ndarray
```

Return a boolean pixel mask selecting pixels inside a circular `(G, S)` phasor gate.

### `retrieve_phase_tie`

```python
api.retrieve_phase_tie(below_focus: np.ndarray | ImagePlus, in_focus: np.ndarray | ImagePlus, above_focus: np.ndarray | ImagePlus, *, dz: float, wavelength_um: float = 0.55, pixel_size_um: float = 0.5, regularization: float = 0.01, min_intensity: float = 0.001) -> np.ndarray
```

Retrieve quantitative phase from a 3-plane defocus stack via the TIE Poisson solver.
