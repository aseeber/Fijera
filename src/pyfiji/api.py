"""NOT A TRANSCRIPTION — stable public Python API for Fijera (formerly PyFiji; ADR 0023, #102).

Provides a clean, Pythonic facade over `pyfiji.ij1` for scripts, notebooks, and Layer-B
plugins:

  * `to_numpy` / `from_numpy`: view-based `ImagePlus` <-> NumPy conversion for 8-bit,
    16-bit, 32-bit float, RGB, stacks, and axis-aware 2D–5D `(T, Z, C, H, W)` hyperstacks.
  * `split_channels` / `merge_channels` / `slice_hyperstack` / `project_hyperstack`:
    hyperstack channel splitting/merging, axis slicing, and Z/T projections.
  * `get_calibration` / `set_calibration` / `set_channel_display`: physical pixel/time/value
    calibration, origin, and per-channel LUT color/window/name configuration.
  * `roi_to_mask` / `mask_to_roi`: 2D boolean mask <-> ImageJ `Roi` conversion.
  * `labels_to_rois` / `rois_to_labels`: integer segmentation label maps <-> `Roi` lists.
  * `to_napari_layer` / `from_napari_layer`: zero-dependency Napari layer-data tuple bridge.
  * `to_xarray` / `from_xarray`: lazy optional `xarray.DataArray` bridge with calibrated
    coordinates.
  * `results_to_dicts` / `dicts_to_results`: `ResultsTable` <-> list of row dicts.
  * `to_dataframe` / `from_dataframe`: lazy optional `pandas.DataFrame` bridge.
  * `show_overlay`: non-destructive `Roi` / label-mask overlay styling & refresh.
  * `sample_image` / `list_samples`: deterministic offline synthetic bioimaging datasets.
  * `session_info` / `export_report`: QUAREP-LiMi-aligned reproducibility reporting.
  * `colocalize` / `pearson_r` / `manders_coefficients` / `costes_threshold`: 2D/3D
    fluorescence colocalization metrics.
  * `detect_spots` / `link_tracks` / `track_spots`: LoG/DoG spot detection & LAP tracking.
  * `gaussian_psf` / `airy_psf` / `deconvolve_rl` / `deconvolve_wiener` /
    `shading_correction`: PSF synthesis, RL/Wiener deconvolution, and shading correction.
  * `build_qc_montage` / `export_qc_report` / `render_composite_rgb` /
    `build_channel_montage`: HTML QC contact-sheet reports, BIDS sidecars, composite RGB
    rendering, and publication channel montages with optional scale bars.
  * `measure_rois` / `line_profile`: calibrated multi-channel ROI/label quantification
    and strip-averaged line/polyline intensity profiling.
  * `run_fiji_python` / `macro_to_python` / `register_python_extensions`: Fiji Jython
    shim, `.ijm`-to-Python translation, and `Ext.*` macro extension registration.
  * `erode_3d` / `dilate_3d` / `opening_3d` / `closing_3d` / `tophat_3d` /
    `fill_holes_3d` / `clear_border_3d` / `gaussian_filter_3d` / `median_filter_3d` /
    `analyze_morphology_3d`: 3D mathematical morphology, spatial filtering, and
    surface/shape analysis.
  * `unmix_spectral` / `correct_bleedthrough` / `compute_fret_efficiency` /
    `fit_frap_recovery` / `fit_exponential_decay`: spectral unmixing, FRET
    bleed-through/efficiency, and FRAP/lifetime kinetics fitting.
  * `to_dask` / `from_dask` / `to_spatialdata` / `from_spatialdata` / `to_anndata` /
    `from_anndata`: Dask, SpatialData, and AnnData ecosystem interop bridges.
  * `stitch_grid` / `stitch_stage_positions` / `order_tiles_grid` /
    `estimate_rigid_transform` / `warp_affine_2d` / `register_rigid_stack`: 2D/3D grid
    and stage-position stitching plus rigid/affine image alignment.
  * `frangi_vesselness` / `tubeness_filter` / `skeletonize_2d` / `analyze_skeleton` /
    `trace_filament`: multi-scale vesselness, skeleton graph analysis, and filament tracing.
  * `segment_nuclei` / `segment_nuclei_3d` / `segment_cytoplasm` /
    `segment_cytoplasm_3d` / `measure_nuc_cyto_ratio` / `glcm_features` / `ripley_k`:
    2D/3D cell and nuclei segmentation, translocation ratios, GLCM texture, and Ripley's
    K spatial point-pattern statistics.
  * `run_pipeline` / `load_pipeline` / `validate_pipeline`: declarative JSON/YAML
    headless pipeline validation and execution.
  * `optical_flow_lk` / `optical_flow_hs` / `optical_flow_pyramid` / `piv_flow` /
    `warp_flow_2d` / `flow_kinematics` / `register_elastic_stack`: 2D optical flow,
    PIV cross-correlation, flow warping, continuum kinematics, and elastic stack
    registration.
  * `fit_gaussian_emitter_2d` / `localize_emitters` / `merge_blinking_emitters` /
    `correct_smlm_drift` / `render_superres` / `fourier_ring_correlation`:
    Single-Molecule Localization Microscopy (SMLM) PSF fitting, blinking merge,
    RCC drift correction, super-res rendering, and FRC resolution estimation.
  * `build_kymograph` / `estimate_kymograph_velocities` / `radial_profile` /
    `azimuthal_profile` / `structure_tensor_orientation` /
    `directionality_histogram`: kymograph reslicing & transport velocities, radial /
    azimuthal profiling, and 2D/3D structure-tensor fiber orientation & directionality.
  * `make_isotropic_3d` / `resample_volume_3d` / `extract_ortho_slices` /
    `compose_ortho_view` / `project_volume_3d` / `depth_coded_projection` /
    `reslice_oblique_3d`: 3D isotropic/arbitrary resampling, orthogonal views,
    angled ray projections, Z-depth color projections, and oblique reslicing.
  * `bilateral_filter_2d` / `anisotropic_diffusion_2d` / `non_local_means_2d` /
    `anscombe_denoise` / `extended_depth_of_field`: edge-preserving denoising
    (bilateral, Perona-Malik, NLM, Generalized Anscombe VST) and multi-focus EDOF.
  * `correct_bleaching` / `deflicker_stack` / `extract_roi_traces` / `compute_dff` /
    `detect_transients` / `deconvolve_calcium_ar1` / `correlate_traces`:
    photobleaching correction, stack deflickering, neuropil-corrected ROI trace
    extraction, dF/F0, transient detection, AR(1) spike deconvolution, and trace
    correlation.
  * `rgb_to_optical_density` / `optical_density_to_rgb` / `unmix_stains` /
    `reconstruct_stain_rgb` / `estimate_stain_vectors_macenko` /
    `normalize_stain_macenko` / `normalize_color_reinhard` /
    `segment_tissue_foreground` / `quantify_stain_hscore`: brightfield pathology
    optical density, Ruifrok/Macenko stain unmixing & normalization, Reinhard color
    normalization, tissue segmentation, and H-score quantification.
  * `local_thickness_2d` / `local_thickness_3d` / `euler_characteristic` /
    `trabecular_metrics` / `anisotropy_mil` / `sholl_analysis` /
    `fractal_lacunarity`: 2D/3D local thickness, Euler-Poincaré topology,
    trabecular morphometry, MIL fabric anisotropy, Sholl arborization, and
    box-counting fractal dimension & lacunarity.
  * `extract_pixel_features_2d` / `extract_pixel_features_3d` /
    `train_pixel_classifier` / `predict_pixel_probabilities` /
    `predict_pixel_labels` / `train_object_classifier` /
    `predict_object_classes` / `classifier_to_json` / `classifier_from_json`:
    multi-scale pixel & object Random Forest classifiers and JSON serialization.
  * `bandpass_filter_2d` / `destripe_fourier_2d` / `atrous_decompose_2d` /
    `atrous_reconstruct_2d` / `wavelet_denoise_2d` / `gabor_filter_bank_2d` /
    `compute_phasor` / `select_phasor_region` / `retrieve_phase_tie`: 2D FFT
    bandpass & destriping, à trous wavelets & denoising, Gabor filter bank,
    FLIM/spectral phasors, and TIE quantitative phase retrieval.
  * `active_image`, `open_image`, `inspect_metadata`, `save_ome_tiff`, `save_ome_zarr`,
    `save_nifti`, `save_mrc`, `save_nrrd`, `batch_process`, `run`: high-level I/O,
    metadata inspection, session, and batch helpers.
"""
from __future__ import annotations

import contextvars
import datetime
import functools
import importlib
import inspect
import math
import os
import pathlib
import sys
import time
import types
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from pyfiji.ij1 import (
    analyzer,
    color_processor,
    image_plus,
    image_processor,
    macro,
    opener,
    roi as roi_module,
    roi_manager,
    shortfall,
    threshold_to_selection,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

if TYPE_CHECKING:
    from pyfiji.ext.optics import OpticalQCResult
    from pyfiji.ext.reproducibility import ProvenanceRecorder


def _maybe_record_provenance(
    name: str,
    *,
    params: Mapping[str, Any] | None = None,
    inputs: Any = None,
    outputs: Any = None,
    elapsed_ms: float | None = None,
    images: Any = None,
) -> None:
    """Record a Layer-B step when `record_provenance()` is active on the current context."""
    repro = sys.modules.get("pyfiji.ext.reproducibility")
    if repro is None:
        return
    rec = repro.active_provenance()
    if rec is None:
        return
    rec.record_step(
        name,
        params=params,
        inputs=inputs,
        outputs=outputs,
        elapsed_ms=elapsed_ms,
        images=images,
    )


__all__ = [
    "OpticalQCResult",
    "ProvenanceRecorder",
    "active_image",
    "airy_psf",
    "analyze_morphology_3d",
    "analyze_objects_3d",
    "analyze_skeleton",
    "anisotropic_diffusion_2d",
    "anisotropy_mil",
    "anscombe_denoise",
    "apply_chromatic_correction",
    "apply_shift",
    "apply_tiled",
    "assign_spots_to_cells",
    "atrous_decompose_2d",
    "atrous_reconstruct_2d",
    "azimuthal_profile",
    "bandpass_filter_2d",
    "batch_process",
    "bilateral_filter_2d",
    "blend_tiles",
    "build_channel_montage",
    "build_figure_svg",
    "build_kymograph",
    "build_plate_heatmap_svg",
    "build_qc_montage",
    "calibrate_astigmatism",
    "calibrate_chromatic_shift",
    "clark_evans_index",
    "classifier_from_json",
    "classifier_to_json",
    "classify_track_motion",
    "clear_border_3d",
    "closing_3d",
    "colocalize",
    "colocalize_by_label",
    "compare_conditions",
    "compose_ortho_view",
    "compute_dff",
    "compute_fret_efficiency",
    "compute_fret_ratio",
    "compute_msd",
    "compute_phasor",
    "correct_bleaching",
    "correct_bleedthrough",
    "correct_shading_basic",
    "correct_smlm_drift",
    "correct_z_attenuation",
    "correlate_traces",
    "costes_significance",
    "costes_threshold",
    "cytofluorogram",
    "debug_macro",
    "deconvolve_calcium_ar1",
    "deconvolve_hyperstack",
    "deconvolve_rl",
    "deconvolve_wiener",
    "deflicker_stack",
    "depth_coded_projection",
    "destripe_fourier_2d",
    "detect_spots",
    "detect_transients",
    "dicts_to_results",
    "dilate_3d",
    "directionality_histogram",
    "distance_transform_3d",
    "erode_3d",
    "estimate_kymograph_velocities",
    "estimate_psf_from_beads",
    "estimate_rigid_transform",
    "estimate_shading",
    "estimate_shift",
    "estimate_stain_vectors_macenko",
    "euler_characteristic",
    "expand_labels",
    "export_figure",
    "export_qc_report",
    "export_report",
    "export_trackmate_xml",
    "export_tracks_csv",
    "extended_depth_of_field",
    "extract_ortho_slices",
    "extract_pixel_features_2d",
    "extract_pixel_features_3d",
    "extract_roi_traces",
    "fill_holes_3d",
    "fit_dose_response_4pl",
    "fit_exponential_decay",
    "fit_frap_recovery",
    "fit_gaussian_emitter_2d",
    "fit_msd",
    "flow_kinematics",
    "format_citation",
    "fourier_ring_correlation",
    "fractal_lacunarity",
    "frangi_vesselness",
    "from_anndata",
    "from_dask",
    "from_dataframe",
    "from_napari_layer",
    "from_numpy",
    "from_spatialdata",
    "from_xarray",
    "gabor_filter_bank_2d",
    "gaussian_filter_3d",
    "gaussian_psf",
    "generate_methods_text",
    "geojson_to_rois",
    "get_calibration",
    "glcm_features",
    "import_trackmate_xml",
    "inspect_metadata",
    "label_objects_3d",
    "labels_to_geojson",
    "labels_to_rois",
    "li_icq",
    "line_profile",
    "link_tracks",
    "list_samples",
    "list_scenes",
    "load_cellpose_seg",
    "load_pipeline",
    "load_rois",
    "local_thickness_2d",
    "local_thickness_3d",
    "localize_emitters",
    "localize_emitters_3d",
    "macro_to_python",
    "make_isotropic_3d",
    "manders_coefficients",
    "mask_to_roi",
    "measure_nuc_cyto_ratio",
    "measure_objects",
    "measure_objects_3d",
    "measure_rois",
    "median_filter_3d",
    "merge_blinking_emitters",
    "merge_channels",
    "nearest_neighbor_distances",
    "non_local_means_2d",
    "normalize_color_reinhard",
    "normalize_stain_macenko",
    "object_colocalize",
    "open_image",
    "open_ome_zarr_labels",
    "open_ome_zarr_plate",
    "opening_3d",
    "optical_density_to_rgb",
    "optical_flow_hs",
    "optical_flow_lk",
    "optical_flow_pyramid",
    "order_tiles_grid",
    "parse_plate_metadata",
    "pearson_r",
    "piv_flow",
    "predict_object_classes",
    "predict_pixel_labels",
    "predict_pixel_probabilities",
    "project_hyperstack",
    "project_volume_3d",
    "quantify_stain_hscore",
    "radial_profile",
    "read_swc",
    "reconstruct_stain_rgb",
    "record_provenance",
    "register_elastic_stack",
    "register_python_extensions",
    "register_rigid_stack",
    "register_stack",
    "register_volume_timelapse",
    "relate_objects",
    "render_composite_rgb",
    "render_superres",
    "render_tracks_rgb",
    "resample_volume_3d",
    "reslice_oblique_3d",
    "results_to_dicts",
    "retrieve_phase_tie",
    "rgb_to_optical_density",
    "ripley_k",
    "ripley_k_cross",
    "roi_to_mask",
    "rois_to_geojson",
    "rois_to_labels",
    "run",
    "run_fiji_python",
    "run_macro",
    "run_pipeline",
    "sample_image",
    "save_mrc",
    "save_nifti",
    "save_nrrd",
    "save_numpy",
    "save_ome_tiff",
    "save_ome_zarr",
    "save_ome_zarr_labels",
    "save_ome_zarr_plate",
    "save_rois",
    "segment_cytoplasm",
    "segment_cytoplasm_3d",
    "segment_nuclei",
    "segment_nuclei_3d",
    "segment_tissue_foreground",
    "select_phasor_region",
    "session_info",
    "set_calibration",
    "set_channel_display",
    "shading_correction",
    "sholl_analysis",
    "show_notebook",
    "show_overlay",
    "skeletonize_2d",
    "skeletonize_3d",
    "slice_hyperstack",
    "sphericity_3d",
    "split_channels",
    "ssmd",
    "stitch_grid",
    "stitch_stage_positions",
    "structure_tensor_orientation",
    "summarize_replicates",
    "surface_area_3d",
    "to_anndata",
    "to_dask",
    "to_dataframe",
    "to_napari_layer",
    "to_numpy",
    "to_spatialdata",
    "to_xarray",
    "tophat_3d",
    "trabecular_metrics",
    "trace_filament",
    "track_spots",
    "tracks_to_results_table",
    "tracks_to_rois",
    "train_object_classifier",
    "train_pixel_classifier",
    "tubeness_filter",
    "unmix_spectral",
    "unmix_stains",
    "validate_pipeline",
    "warp_affine_2d",
    "warp_flow_2d",
    "watershed_3d",
    "wavelet_denoise_2d",
    "write_swc",
    "z_prime_factor",
]


def _is_ij_wrapper(obj: Any) -> bool:
    """Return True when ``obj`` is an ``ij.*`` camelCase ``_Wrapper`` facade."""
    mod = type(obj).__module__
    return (mod == "ij" or mod.startswith("ij.")) and hasattr(obj, "_inner")


def _unwrap_ij(obj: Any) -> Any:
    """Return the underlying ``pyfiji.ij1`` object for an ``ij.*`` facade, else ``obj``."""
    return obj._inner if _is_ij_wrapper(obj) else obj


def _unwrap_ij_arg(obj: Any) -> Any:
    """Unwrap ``ij.*`` facades at the public API boundary, including nested containers."""
    if _is_ij_wrapper(obj):
        return obj._inner
    t = type(obj)
    if t is list:
        if any(_is_ij_wrapper(x) or type(x) in (list, tuple, dict) for x in obj):
            return [_unwrap_ij_arg(x) for x in obj]
        return obj
    if t is tuple:
        if any(_is_ij_wrapper(x) or type(x) in (list, tuple, dict) for x in obj):
            return tuple(_unwrap_ij_arg(x) for x in obj)
        return obj
    if t is dict:
        if any(_is_ij_wrapper(v) or type(v) in (list, tuple, dict) for v in obj.values()):
            return {k: _unwrap_ij_arg(v) for k, v in obj.items()}
        return obj
    return obj


def _planes_to_5d(imp: ImagePlus) -> np.ndarray:
    """Return the `(nT, nZ, nC, H, W)` backing array (zero-copy for `ArrayPlanes`)."""
    imp = _unwrap_ij(imp)
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return planes.array
    nT, nZ, nC, h, w = planes.shape
    out = np.empty((nT, nZ, nC, h, w), dtype=planes.dtype)
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                out[t, z, c] = planes.plane(t, z, c)
    return out


def _unpack_rgb_view(arr: np.ndarray) -> np.ndarray:
    """Expose the RGB bytes of each packed `0xFFRRGGBB` pixel as a trailing axis."""
    # Only the last axis must be contiguous for a dtype view. Add a singleton
    # pixel axis so even reversed or transposed columns retain their strides.
    pixels = np.asarray(arr, dtype=np.uint32)
    bytes_view = pixels[..., None].view(np.uint8)
    if sys.byteorder == "little":  # B, G, R, A
        return bytes_view[..., 2::-1]
    return bytes_view[..., 1:4]  # A, R, G, B


def to_numpy(
    imp: ImagePlus,
    *,
    copy: bool = False,
    hyperstack: bool = False,
    slice_index: int | None = None,
    axes: str | None = None,
) -> np.ndarray:
    """Return a NumPy view (or copy) of `imp`'s pixel buffer.

    Shape conventions:
      * Single grayscale plane (or `slice_index` specified) -> `(H, W)`
      * Grayscale stack (`hyperstack=False`) -> `(N, H, W)` where `N = nT * nZ * nC`
      * Any image with `hyperstack=True` -> `(T, Z, C, H, W)`
      * `COLOR_RGB` image -> appends a trailing channel axis of size 3 (`uint8` RGB):
        `(H, W, 3)`, `(N, H, W, 3)`, or `(T, Z, C, H, W, 3)` when `hyperstack=True`.
      * Explicit `axes` (e.g. `"CYX"`, `"TCZYX"`, `"YXC"`): delegates to
        `pyfiji.ext.volumes.image_to_numpy_axes`.

    With `copy=False`, `ArrayPlanes` yields a view, including for packed RGB. Flattening
    T, Z, C (channel fastest) copies if their strides cannot form a single plane stride.
    Use `hyperstack=True` to keep a view in that case. `copy=True` always isolates pixels.

    A 1-based `slice_index` takes precedence over `hyperstack` and reads just that plane.
    Otherwise virtual stacks are materialized in full.
    """
    if axes is not None:
        from pyfiji.ext.volumes import image_to_numpy_axes

        return image_to_numpy_axes(
            imp,
            copy=copy,
            hyperstack=hyperstack,
            slice_index=slice_index,
            axes=axes,
        )

    if slice_index is not None:
        c, z, t = imp.position_from_index(int(slice_index))
        view = imp.planes.plane(t - 1, z - 1, c - 1)
        if imp.image_type == COLOR_RGB:
            view = _unpack_rgb_view(view)
        if copy:
            return np.array(view, copy=True)
        return view

    arr5d = _planes_to_5d(imp)
    nT, nZ, nC, h, w = arr5d.shape

    if hyperstack:
        view = arr5d
    elif nT == 1 and nZ == 1 and nC == 1:
        view = arr5d[0, 0, 0]
    elif nT == 1 and nC == 1:
        view = arr5d[0, :, 0]
    elif nZ == 1 and nC == 1:
        view = arr5d[:, 0, 0]
    elif nT == 1 and nZ == 1:
        view = arr5d[0, 0, :]
    else:
        view = arr5d.reshape(nT * nZ * nC, h, w)

    if imp.image_type == COLOR_RGB:
        view = _unpack_rgb_view(view)

    if copy:
        return np.array(view, copy=True)
    return view


def from_numpy(
    arr,
    title: str = "Untitled",
    *,
    rgb: bool = False,
    axes: str | None = None,
    calibration=None,
    channel_names: Sequence[str | None] | None = None,
    channel_colors: Sequence[str | tuple[int, int, int]] | None = None,
    show: bool = False,
) -> ImagePlus:
    """Wrap a NumPy array into an `ImagePlus`.

    Supported dtypes and shapes:
      * Native `uint8`, `uint16`, `float32` grayscale arrays share storage, including
        transposed, Fortran-order, sliced and reversed views. Conversions allocate.
      * `float64`, `float16`: converted explicitly to `float32` (`GRAY32`).
      * `bool`: converted explicitly to `uint8` (`0` / `255`, ImageJ binary convention).
      * Signed or wider integers (`int8`, `int16`, `int32`, `int64`, `uint32`, `uint64`):
        converted explicitly to `float32` (`GRAY32`) so negative values are preserved and
        `uint32` is not misread as packed RGB.
      * When `rgb=True`: expects trailing axis of size 3 (or 4, taking RGB channels) with
        shape `(H, W, 3)`, `(N, H, W, 3)`, or `(T, Z, C, H, W, 3)` and packs into
        a separate `COLOR_RGB` `uint32` buffer (`0xFFRRGGBB`, input alpha ignored).
      * When `rgb=False` and `axes=None`: expects `(H, W)`, `(N, H, W)`, or
        `(T, Z, C, H, W)`.
      * When `axes`, `channel_names`, or `channel_colors` is provided: delegates to
        `pyfiji.ext.volumes.numpy_to_image_axes` for 2D–5D axis ordering, calibration
        dicts, channel labels, and composite LUT coloring.

    When `show=True`, displays `imp` through `imp.show()` if a display listener or batch
    mode is active, or registers it as the current image on `WindowManager` when running
    purely headlessly.
    """
    if axes is not None or channel_names is not None or channel_colors is not None:
        from pyfiji.ext.volumes import numpy_to_image_axes

        imp = numpy_to_image_axes(
            arr,
            title=title,
            rgb=rgb,
            axes=axes,
            calibration=calibration,
            channel_names=channel_names,
            channel_colors=channel_colors,
        )
    else:
        cal_obj = None if isinstance(calibration, Mapping) else calibration
        data = np.asarray(arr)
        if rgb:
            if data.ndim not in (3, 4, 6) or data.shape[-1] not in (3, 4):
                raise ValueError(
                    "rgb=True expects shape (H, W, 3), (N, H, W, 3), or (T, Z, C, H, W, 3); "
                    f"got {data.shape}"
                )
            channels = data[..., :3]
            if channels.dtype == np.bool_:
                channels = np.where(channels, np.uint8(255), np.uint8(0))
            elif channels.dtype != np.uint8:
                with np.errstate(invalid="ignore", over="ignore"):
                    if np.issubdtype(channels.dtype, np.floating):
                        channels = np.nan_to_num(channels, nan=0.0, posinf=255.0, neginf=0.0)
                    channels = np.clip(np.rint(channels), 0, 255).astype(np.uint8)
            packed = color_processor.pack_rgb(channels)
            imp = ImagePlus(
                title,
                ArrayPlanes(packed),
                image_type=COLOR_RGB,
                calibration=cal_obj,
            )
        else:
            if data.ndim not in (2, 3, 5):
                raise ValueError(
                    "expected a 2-D (H, W), 3-D (N, H, W), or 5-D (T, Z, C, H, W) array; "
                    f"got shape {data.shape} (pass rgb=True for channel-last RGB)"
                )
            if data.dtype == np.uint8:
                image_type = GRAY8
            elif data.dtype == np.uint16:
                image_type = GRAY16
            elif data.dtype == np.float32:
                image_type = GRAY32
            elif data.dtype == np.bool_:
                data = np.where(data, np.uint8(255), np.uint8(0))
                image_type = GRAY8
            elif np.issubdtype(data.dtype, np.floating) or np.issubdtype(data.dtype, np.integer):
                data = data.astype(np.float32)
                image_type = GRAY32
            else:
                raise TypeError(f"unsupported array dtype for ImagePlus: {data.dtype}")

            imp = ImagePlus(
                title,
                ArrayPlanes(data),
                image_type=image_type,
                calibration=cal_obj,
            )
            if image_type in (GRAY16, GRAY32):
                imp.reset_display_range()

        if isinstance(calibration, Mapping):
            from pyfiji.ext.volumes import (
                _apply_calibration_spec,
                _apply_validated_channel_names,
            )

            cal_ch_names = _apply_calibration_spec(imp, calibration)
            if cal_ch_names is not None:
                _apply_validated_channel_names(imp, cal_ch_names)

    if show:
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            imp.show()
        else:
            WindowManager.set_current_image(imp)
    return imp


def _rounded_rect_mask(w: int, h: int, corner_diameter: int) -> np.ndarray:
    """Cleanroom rasterisation of a rounded rectangle within its `(h, w)` bounding box."""
    r = min(corner_diameter / 2.0, w / 2.0, h / 2.0)
    yy, xx = np.ogrid[:h, :w]
    cx = np.clip(xx + 0.5, r, w - r)
    cy = np.clip(yy + 0.5, r, h - r)
    return ((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2) <= (r * r)


def roi_to_mask(roi: Roi | None, shape: tuple[int, int]) -> np.ndarray:
    """Convert an ImageJ `Roi` into a 2D boolean mask of `shape = (H, W)`.

    Supports `RECTANGLE` (including rounded rectangles), `OVAL`, `POLYGON`, `FREEROI`,
    `TRACED_ROI`, `COMPOSITE` (`ShapeRoi`), `POINT`, and `LINE`. Returns an all-`False`
    mask when `roi is None` or lies completely outside `shape`.
    """
    if len(shape) != 2:
        raise ValueError(f"shape must be a 2-tuple (H, W); got {shape!r}")
    H, W = int(shape[0]), int(shape[1])
    out = np.zeros((H, W), dtype=bool)
    roi = _unwrap_ij(roi)
    if roi is None or H <= 0 or W <= 0:
        return out

    x, y, w, h = roi.bounds_rect()
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)

    if roi.type == roi_module.POINT:
        xs = roi.xs if roi.xs else (roi.x,)
        ys = roi.ys if roi.ys else (roi.y,)
        for px, py in zip(xs, ys, strict=False):
            ix, iy = int(px), int(py)
            if 0 <= ix < W and 0 <= iy < H:
                out[iy, ix] = True
        return out

    if roi.type == roi_module.LINE and len(roi.xs) >= 2 and len(roi.ys) >= 2:
        x_a, y_a = float(roi.xs[0]), float(roi.ys[0])
        x_b, y_b = float(roi.xs[1]), float(roi.ys[1])
        steps = max(int(math.ceil(max(abs(x_b - x_a), abs(y_b - y_a)))), 1)
        ts = np.linspace(0.0, 1.0, steps + 1)
        line_ix = np.rint(x_a + ts * (x_b - x_a)).astype(int)
        line_iy = np.rint(y_a + ts * (y_b - y_a)).astype(int)
        valid = (line_ix >= 0) & (line_ix < W) & (line_iy >= 0) & (line_iy < H)
        out[line_iy[valid], line_ix[valid]] = True
        return out

    if x0 >= x1 or y0 >= y1:
        return out

    try:
        local = roi_module.get_mask(roi)
    except shortfall.NotTranscribed:
        if roi.type == roi_module.RECTANGLE and roi.corner_diameter > 0:
            local = _rounded_rect_mask(w, h, roi.corner_diameter)
        else:
            raise

    if local is None:
        out[y0:y1, x0:x1] = True
    else:
        sub = local[(y0 - y):(y1 - y), (x0 - x):(x1 - x)]
        out[y0:y1, x0:x1] = np.asarray(sub, dtype=bool)
    return out


def _mask_to_roi_cropped(sub_mask: np.ndarray, y0: int, x0: int) -> Roi | None:
    """Convert a tight non-empty 2D boolean sub-mask at offset `(y0, x0)` to an ImageJ `Roi`."""
    u8 = np.where(sub_mask, np.uint8(255), np.uint8(0))
    plane = image_processor.Plane(u8, GRAY8)
    roi = threshold_to_selection.convert(plane, 255, 255)
    if roi is not None and (x0 != 0 or y0 != 0):
        roi.set_location(roi.x + x0, roi.y + y0)
    return roi


def mask_to_roi(mask) -> Roi | None:
    """Convert a 2D boolean mask into an ImageJ selection `Roi`.

    Delegates to `threshold_to_selection.convert` on the tight non-empty bounding box
    and translates the resulting selection back to original image coordinates, returning
    `None` when the mask has no `True` pixels, a `RECTANGLE` for a single axis-aligned box,
    a `TRACED_ROI` polygon for a single region, or a `COMPOSITE` `ShapeRoi` for regions
    with holes or multiple disconnected components.
    """
    arr = np.asarray(mask, dtype=bool)
    if arr.ndim != 2:
        raise ValueError(f"mask must be 2-D; got shape {arr.shape}")
    ys, xs = np.nonzero(arr)
    if ys.size == 0:
        return None
    y0 = int(np.min(ys))
    y1 = int(np.max(ys)) + 1
    x0 = int(np.min(xs))
    x1 = int(np.max(xs)) + 1
    h, w = arr.shape
    sub = arr if (y0 == 0 and x0 == 0 and y1 == h and x1 == w) else arr[y0:y1, x0:x1]
    return _mask_to_roi_cropped(sub, y0, x0)


def results_to_dicts(rt: ResultsTable | None = None) -> list[dict[str, float | str | None]]:
    """Convert a `ResultsTable` (or the active system ResultsTable) into a list of dicts."""
    table = analyzer.get_results_table() if rt is None else rt
    if table is None or table.size() == 0:  # type: ignore[redundant-expr]  # defensive guard if get_results_table() is patched/None
        return []

    n_rows = table.size()
    has_labels = table._row_labels is not None
    label_heading = table.row_label_heading or "Label"

    live_cols: list[tuple[int, str]] = []
    for idx in range(table.get_last_column() + 1):
        if table.column_exists(idx):
            heading = table.get_column_heading(idx) or f"C{idx + 1}"
            live_cols.append((idx, heading))

    str_cols = table._string_columns or {}
    rows: list[dict[str, float | str | None]] = []
    for r in range(n_rows):
        row: dict[str, float | str | None] = {}
        if has_labels:
            row[label_heading] = table.get_label(r)
        for idx, heading in live_cols:
            num_val = table.get_value_as_double(idx, r)
            s_col = str_cols.get(idx)
            if (
                s_col is not None
                and r < len(s_col)
                and s_col[r] is not None
                and math.isnan(num_val)
            ):
                row[heading] = s_col[r]
            else:
                row[heading] = num_val
        rows.append(row)
    return rows


def dicts_to_results(
    rows: Iterable[Mapping[str, object]],
    title: str = "Results",
    show: bool = False,
) -> ResultsTable:
    """Create a `ResultsTable` from an iterable of row dicts.

    String values under `"Label"` populate the row-label column; all other string values
    are stored as string cells and numeric values as floats. When `show=True`, displays
    the table (or installs it as the system ResultsTable when `title == "Results"` in a
    headless session).
    """
    rt = ResultsTable()
    rt.title = title
    for row in rows:
        rt.increment_counter()
        for key, val in row.items():
            col_name = str(key)
            if col_name == "Label" and val is None:
                rt.add_label(cast(Any, None))
            elif col_name == "Label" and isinstance(val, str):
                rt.add_label(val)
            elif val is None:
                rt.add_value(col_name, math.nan)
            elif isinstance(val, str):
                rt.add_value(col_name, val)
            else:
                rt.add_value(col_name, float(cast(Any, val)))

    if show:
        if title == "Results" and IJ.get_text_panel() is None:
            rt.show(title)
            analyzer.set_results_table(rt)
        else:
            rt.show(title)
    return rt


def active_image() -> ImagePlus | None:
    """Return the currently active `ImagePlus` (respecting per-thread temp images), or `None`."""
    return WindowManager.current_image


def open_image(
    path: str | os.PathLike[str],
    *,
    virtual: bool = False,
    level: int = 0,
    scene: int | str | None = None,
    position: int | str | None = None,
) -> ImagePlus:
    """Open an image file, OME-Zarr store, or remote `.ome.zarr` URL and return its `ImagePlus`.

    When `virtual=True`, opens multi-page TIFF / OME-TIFF stacks lazily via
    `pyfiji.ext.virtual_stack.open_virtual_tiff` or OME-Zarr stores lazily via
    `pyfiji.ext.virtual_stack.open_virtual_zarr` without loading the full pixel cube.
    For OME-Zarr stores (`.ome.zarr`, `.zarr`, or directories containing `zarr.json`,
    `.zgroup`, or `.zarray`), `level >= 0` selects the multi-scale pyramid resolution level.
    For multi-scene/series formats (`.nd2`, `.czi`, `.lif`, OME-TIFF, HCS OME-Zarr),
    `scene` (or alias `position`) selects a 0-based index or exact scene name.
    """
    t0 = time.perf_counter()
    if isinstance(level, (bool, np.bool_)) or not isinstance(level, (int, np.integer)):
        raise ValueError(f"level must be a non-negative integer; got {level!r}")
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    from pyfiji.ext import readers

    selected = readers._resolve_scene_arg(scene, position)
    path_str = os.fspath(path)

    if readers.is_ome_zarr_url(path_str):
        if virtual:
            from pyfiji.ext.virtual_stack import open_virtual_zarr

            imp = open_virtual_zarr(path_str, level=level_int, scene=selected)
        else:
            imp = readers.open_zarr(path_str, level=level_int, scene=selected)
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": bool(virtual), "level": level_int, "scene": selected},
            outputs=imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=imp,
        )
        return imp

    is_url = "://" in path_str or "file:/" in path_str
    if is_url:
        if level_int != 0:
            raise ValueError(
                f"level={level_int} is only supported for Zarr stores, not URLs: {path_str!r}"
            )
        readers.install()
        imp = opener.open_image(path_str)
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": bool(virtual), "level": level_int},
            outputs=imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=imp,
        )
        return imp

    p = pathlib.Path(path_str)
    lower = p.name.lower()
    is_zarr = lower.endswith((".ome.zarr", ".zarr")) or (
        p.is_dir()
        and (
            (p / "zarr.json").is_file()
            or (p / ".zgroup").is_file()
            or (p / ".zarray").is_file()
        )
    )
    if is_zarr:
        if virtual:
            from pyfiji.ext.virtual_stack import open_virtual_zarr

            target_zarr = p
            if selected is not None:
                plate_entries = readers._zarr_plate_entries(p)
                if plate_entries:
                    scenes = [
                        {"index": idx, "id": e["rel_path"], "name": e["rel_path"]}
                        for idx, e in enumerate(plate_entries)
                    ]
                    idx = readers._select_scene_index(scenes, selected)
                    target_zarr = p.joinpath(*plate_entries[idx]["rel_path"].split("/"))
                else:
                    readers._select_scene_index(readers.list_scenes(p), selected)
            imp = open_virtual_zarr(target_zarr, level=level_int)
        else:
            imp = readers.open_zarr(path_str, level=level_int, scene=selected)
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": bool(virtual), "level": level_int, "scene": selected},
            outputs=imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=imp,
        )
        return imp

    if p.is_dir():
        if level_int != 0:
            raise ValueError(
                f"level={level_int} is only supported for OME-Zarr stores and pyramidal TIFFs; got directory {path_str!r}"
            )
        if selected is not None:
            raise ValueError(
                f"scene/position selection is not supported for image sequence directories: {path_str!r}"
            )
        readers.install()
        from pyfiji.ij1.folder_opener import FolderOpener
        from pyfiji.ij1.virtual_stack import VirtualStack

        fo = FolderOpener()
        fo.sort_file_names = True
        fo.open_as_virtual_stack = bool(virtual)
        imp = fo.run(str(p))
        if imp is None:
            raise FileNotFoundError(
                f"Directory does not contain readable image files: {path_str!r}"
            )
        if bool(virtual) and isinstance(imp.planes, VirtualStack) and imp.planes.names is not None:
            extra_exts = readers.supported_extensions()
            kept_names: list[str] = []
            kept_labels: list[str | None] = []
            orig_labels: list[str | None] = list(imp.planes.labels or ())
            for idx_f, fname in enumerate(imp.planes.names):
                fpath = p / fname
                if not fpath.is_file():
                    continue
                low_f = fname.lower()
                if (
                    opener.get_file_type(str(fpath)) != opener.FORMAT_UNKNOWN
                    or any(low_f.endswith(ext) for ext in extra_exts)
                ):
                    kept_names.append(fname)
                    kept_labels.append(orig_labels[idx_f] if idx_f < len(orig_labels) else None)
            if len(kept_names) != len(imp.planes.names):
                if not kept_names:
                    raise FileNotFoundError(
                        f"Directory does not contain readable image files: {path_str!r}"
                    )
                imp.planes.names = kept_names
                imp.planes.labels = kept_labels
                imp.planes.n_slices = len(kept_names)
                imp.set_dimensions(1, len(kept_names), 1)
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": bool(virtual), "level": 0, "scene": None},
            outputs=imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=imp,
        )
        return imp

    is_pyramidal_slide = lower.endswith((".svs", ".qptiff"))
    is_lsm = lower.endswith(".lsm")
    is_tiff = lower.endswith((".ome.tif", ".ome.tiff", ".tif", ".tiff")) or is_pyramidal_slide or is_lsm
    is_h5 = lower.endswith((".ims", ".h5", ".hdf5"))

    if level_int != 0 and not (is_tiff or is_h5):
        if virtual:
            raise ValueError(
                f"virtual=True with level={level_int} is only supported for OME-Zarr stores, pyramidal TIFFs/SVS/QPTIFF, and Imaris (.ims) files; got {path_str!r}"
            )
        raise ValueError(
            f"level={level_int} is only supported for OME-Zarr stores, pyramidal TIFFs/SVS/QPTIFF, and Imaris (.ims) files; got {path_str!r}"
        )

    if virtual:
        if is_h5:
            from pyfiji.ext.virtual_stack import open_virtual_hdf5

            imp = open_virtual_hdf5(path, level=level_int, scene=selected)
        else:
            from pyfiji.ext.virtual_stack import open_virtual_tiff

            imp = open_virtual_tiff(path, scene=selected, level=level_int)
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": True, "level": level_int, "scene": selected},
            outputs=imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=imp,
        )
        return imp

    readers.install()
    extra_imp: ImagePlus | None
    if is_h5:
        extra_imp = readers.open_h5(p, level=level_int, scene=selected)
    elif is_lsm:
        extra_imp = readers.open_lsm(p, scene=selected)
    elif is_pyramidal_slide or (is_tiff and (selected is not None or level_int != 0)):
        extra_imp = readers.open_ome_tiff_series(p, scene=selected, level=level_int)
    else:
        extra_imp = readers.open_extra(path_str, scene=selected, level=level_int)
    if extra_imp is not None:
        _maybe_record_provenance(
            "open_image",
            params={"path": path_str, "virtual": False, "level": level_int, "scene": selected},
            outputs=extra_imp,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            images=extra_imp,
        )
        return extra_imp
    imp = opener.open_image(path_str)
    _maybe_record_provenance(
        "open_image",
        params={"path": path_str, "virtual": False, "level": 0, "scene": selected},
        outputs=imp,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        images=imp,
    )
    return imp


def save_ome_tiff(
    imp: ImagePlus,
    path: str | os.PathLike[str],
    *,
    compression: str | None = None,
    channel_names: Iterable[str | None] | None = None,
) -> pathlib.Path:
    """Save `imp` as an OME-TIFF (2D, 3D stack, or 5D hyperstack) preserving calibration.

    Delegates to `pyfiji.ext.writers.save_ome_tiff`.
    """
    from pyfiji.ext.writers import save_ome_tiff as _save_ome_tiff

    t0 = time.perf_counter()
    out = _save_ome_tiff(
        imp,
        path,
        compression=compression,
        channel_names=channel_names,
    )
    _maybe_record_provenance(
        "save_ome_tiff",
        params={"path": os.fspath(path), "compression": compression},
        inputs=imp,
        outputs=out,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        images=imp,
    )
    return out


def save_ome_zarr(
    imp: ImagePlus,
    path: str | os.PathLike[str],
    *,
    levels: int | None = None,
    pyramid_levels: int | None = None,
    chunks: tuple[int, ...] | None = None,
    shards: tuple[int, ...] | None = None,
    channel_names: Sequence[str] | None = None,
    downsample_mode: str = "mean",
    zarr_format: int = 2,
    overwrite: bool = True,
) -> pathlib.Path:
    """Save `imp` as an OME-NGFF v0.4 or v0.5 `.ome.zarr` store preserving calibration & channels.

    Delegates to `pyfiji.ext.zarr_writer.save_ome_zarr` using pure-Python chunk
    encoding (`zarr_format=2` or `3`, with optional Zarr v3 `shards` via `sharding_indexed`;
    optional `zarr` from `pip install "fijera[formats]"` is used when available for `zarr_format=2`).
    """
    from pyfiji.ext.zarr_writer import save_ome_zarr as _save_ome_zarr

    if levels is not None and pyramid_levels is not None:
        if isinstance(levels, (bool, np.bool_)) or isinstance(pyramid_levels, (bool, np.bool_)):
            raise ValueError(
                f"Conflicting levels={levels!r} and pyramid_levels={pyramid_levels!r}"
            )
        if int(levels) != int(pyramid_levels):
            raise ValueError(
                f"Conflicting levels={levels!r} and pyramid_levels={pyramid_levels!r}"
            )

    t0 = time.perf_counter()
    resolved_pyramid = 1 if pyramid_levels is None else pyramid_levels
    out = _save_ome_zarr(
        imp,
        path,
        levels=levels,
        pyramid_levels=resolved_pyramid,
        downsample_mode=downsample_mode,
        zarr_format=zarr_format,
        chunks=chunks,
        shards=shards,
        channel_names=channel_names,
        overwrite=overwrite,
    )
    _maybe_record_provenance(
        "save_ome_zarr",
        params={"path": os.fspath(path), "pyramid_levels": resolved_pyramid, "zarr_format": zarr_format},
        inputs=imp,
        outputs=out,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        images=imp,
    )
    return out


def run(command: str, options: str = "", imp: ImagePlus | None = None):
    """Run a registered Fijera / ImageJ command synchronously with macro `options`."""
    from pyfiji.ij1 import executer

    t0 = time.perf_counter()
    res = executer.run_with_options(command, options, imp=imp)
    _maybe_record_provenance(
        "run",
        params={"command": command, "options": options},
        inputs=imp,
        outputs=res if isinstance(res, ImagePlus) else None,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        images=imp,
    )
    return res


def run_macro(
    code_or_path: str | os.PathLike[str],
    arg: str = "",
    *,
    strict: bool = True,
) -> dict[str, Any]:
    """Execute an ImageJ `.ijm` macro string or file headlessly and return a structured result.

    Returns ``{"return_value", "logs", "results", "active_image", "error"}``.
    When ``strict=True`` (default), raises ``RuntimeError`` on any ``MacroError``,
    ``MacroCanceled``, ``macro.aborted()``, or ``IJ.error(...)`` call.
    """
    from pyfiji.ij1 import editor
    from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
    from pyfiji.ij1.macro_runner import MACRO_CHARSET, Macro_Runner

    t0 = time.perf_counter()
    file_path: str | None = None
    if isinstance(code_or_path, os.PathLike):
        p = pathlib.Path(code_or_path)
        if not p.is_file():
            raise FileNotFoundError(f"Macro file not found: {p}")
        code = p.read_text(encoding=MACRO_CHARSET, errors="replace")
        if "#include " in code or "// include " in code:
            code = editor.do_include(code, base_dir=str(p.parent))
        file_path = str(p)
    else:
        raw_str = str(code_or_path)
        if "\n" not in raw_str and "\r" not in raw_str:
            p = pathlib.Path(raw_str)
            if p.is_file():
                code = p.read_text(encoding=MACRO_CHARSET, errors="replace")
                if "#include " in code or "// include " in code:
                    code = editor.do_include(code, base_dir=str(p.parent))
                file_path = str(p)
            elif raw_str.strip().lower().endswith(".ijm"):
                raise FileNotFoundError(f"Macro file not found: {raw_str}")
            else:
                code = raw_str
        else:
            code = raw_str

    prev_batch = macro.batch_mode
    prev_instance = Interpreter.instance
    prev_file_path = Macro_Runner.file_path
    prev_last_error = IJ.last_error_message
    log_start = len(IJ.logs)

    macro.batch_mode = True
    macro.reset_abort()
    IJ.last_error_message = None
    if file_path is not None:
        Macro_Runner.file_path = file_path

    rtn: str | None = None
    error_msg: str | None = None
    caught_exc: BaseException | None = None

    interp = Interpreter()
    try:
        rtn = interp.run_with_argument(
            code,
            "" if arg is None else str(arg),  # type: ignore[redundant-expr]  # runtime guard for untyped callers passing None
        )
    except MacroError as exc:
        caught_exc = exc
        error_msg = exc.detail()
    except MacroCanceled as exc:
        caught_exc = exc
        error_msg = IJ.last_error_message or "Macro canceled"
    finally:
        logs = [str(entry) for entry in IJ.logs[log_start:]]
        last_err = IJ.last_error_message
        was_aborted = macro.aborted()
        macro.batch_mode = prev_batch
        Interpreter.instance = prev_instance
        Macro_Runner.file_path = prev_file_path
        IJ.last_error_message = prev_last_error
        macro.reset_abort()

    if error_msg is None:
        if last_err:
            error_msg = str(last_err)
        elif was_aborted:
            err_lines = [s for s in logs if s.startswith("<<error>> ")]
            error_msg = err_lines[-1] if err_lines else "Macro aborted"
        else:
            err_lines = [s for s in logs if s.startswith("<<error>> ")]
            if err_lines:
                error_msg = err_lines[-1]

    if error_msg is not None and strict:
        if caught_exc is not None:
            raise RuntimeError(error_msg) from caught_exc
        raise RuntimeError(error_msg)

    cur_imp = active_image()
    payload: dict[str, Any] = {
        "return_value": rtn,
        "logs": logs,
        "results": results_to_dicts(),
        "active_image": cur_imp,
        "error": error_msg,
    }
    _maybe_record_provenance(
        "run_macro",
        params={"path": file_path, "arg": arg, "strict": bool(strict)},
        outputs=cur_imp,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        images=cur_imp,
    )
    return payload


def debug_macro(
    code_or_path: str | os.PathLike[str],
    arg: str = "",
    *,
    mode: str | int = "trace",
    breakpoints: Iterable[int] | None = None,
    watch: Iterable[str] | None = None,
    commands: Iterable[Any] | None = None,
    step_callback: Callable[..., Any] | None = None,
    max_steps: int | None = None,
) -> dict[str, Any]:
    """Run a headless `MacroDebugger` session over macro code or a `.ijm` file."""
    from pyfiji.ext.doctor import debug_macro_session

    return debug_macro_session(
        code_or_path,
        arg=arg,
        mode=mode,
        breakpoints=breakpoints,
        watch=watch,
        commands=commands,
        step_callback=step_callback,
        max_steps=max_steps,
    )


def _require_image_plus(imp: object) -> ImagePlus:
    imp = _unwrap_ij(imp)
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    return imp


def _channel_name_counts(imp: ImagePlus) -> tuple[int, ...]:
    """Allow one name per C plane, plus the legacy image or sample names for RGB."""
    n_c = max(1, int(imp.n_channels))
    return tuple(sorted({1, 3, n_c})) if imp.image_type == COLOR_RGB else (n_c,)


def _resolve_channel_names(imp: ImagePlus) -> list[str]:
    """Return per-channel display names from `OME.ChannelNames`, labels, or defaults."""
    n_c = max(1, int(imp.n_channels))
    prop = imp.get_prop("OME.ChannelNames")
    if not prop:
        prop = imp.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) in _channel_name_counts(imp) and any(parts):
            return [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]

    labels = imp.slice_labels
    if (
        n_c > 1
        and labels is not None
        and len(labels) >= n_c
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:n_c])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:n_c]]
        n_total = imp.stack_size()
        if len(labels) == n_total and (
            n_total == n_c
            or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % n_c]
                for i in range(n_total)
            )
        ):
            return first_cycle

    return [f"Channel {i + 1}" for i in range(n_c)]


def _axes_and_scale(
    imp: ImagePlus,
    pixel_width: float,
    pixel_height: float,
    pixel_depth: float,
    frame_interval: float,
) -> tuple[str, tuple[float, ...]]:
    """Return `(axes, scale)` matching `imp`'s canonical axis layout."""
    n_t = int(imp.n_frames)
    n_z = int(imp.n_slices)
    n_c = int(imp.n_channels)
    t_scale = frame_interval if frame_interval > 0.0 else 1.0

    if n_t == 1 and n_z == 1 and n_c == 1:
        axes = "YX"
        scale: tuple[float, ...] = (pixel_height, pixel_width)
    elif n_t == 1 and n_c == 1:
        axes = "ZYX"
        scale = (pixel_depth, pixel_height, pixel_width)
    elif n_z == 1 and n_c == 1:
        axes = "TYX"
        scale = (t_scale, pixel_height, pixel_width)
    elif n_t == 1 and n_z == 1:
        axes = "CYX"
        scale = (1.0, pixel_height, pixel_width)
    else:
        axes = "TZCYX"
        scale = (t_scale, pixel_depth, 1.0, pixel_height, pixel_width)

    if imp.image_type == COLOR_RGB:
        return axes + "S", (*scale, 1.0)
    return axes, scale


def get_calibration(imp: ImagePlus) -> dict[str, Any]:
    """Return physical calibration, axis labels, scale tuple, and channel names for `imp`."""
    _require_image_plus(imp)
    cal = imp.calibration
    if cal is None:
        pw, ph, pd, fi = 1.0, 1.0, 1.0, 0.0
        unit, time_unit = "pixel", "sec"
    else:
        from pyfiji.ext import volumes as _volumes

        fi = float(cal.frame_interval)
        time_unit = str(cal.time_unit or "sec")
        x_norm = _volumes._normalize_unit(cal.get_x_unit())
        y_norm = _volumes._normalize_unit(cal.get_y_unit())
        z_norm = _volumes._normalize_unit(cal.get_z_unit())
        if y_norm == x_norm and z_norm == x_norm:
            pw = float(cal.pixel_width)
            ph = float(cal.pixel_height)
            pd = float(cal.pixel_depth)
            unit = str(cal.unit or "pixel")
        else:
            try:
                (pd, ph, pw), unit = _volumes._spatial_calibration(
                    cal, z_active=_volumes._has_spatial_z(imp)
                )
            except ValueError:
                pw = float(cal.pixel_width)
                ph = float(cal.pixel_height)
                pd = float(cal.pixel_depth)
                unit = str(cal.unit or "pixel")

    axes, scale = _axes_and_scale(imp, pw, ph, pd, fi)
    return {
        "pixel_width": pw,
        "pixel_height": ph,
        "pixel_depth": pd,
        "frame_interval": fi,
        "unit": unit,
        "time_unit": time_unit,
        "axes": axes,
        "scale": scale,
        "channel_names": _resolve_channel_names(imp),
    }


def set_calibration(
    imp: ImagePlus,
    *,
    pixel_width: float | None = None,
    pixel_height: float | None = None,
    pixel_depth: float | None = None,
    frame_interval: float | None = None,
    unit: str | None = None,
    time_unit: str | None = None,
    value_unit: str | None = None,
    origin: tuple[float, ...] | None = None,
    channel_names: Iterable[str | None] | None = None,
) -> ImagePlus:
    """Update `imp`'s `Calibration` and optional channel names in place, preserving unset fields."""
    _require_image_plus(imp)

    parsed_origin: list[float] | None = None
    if origin is not None:
        if isinstance(origin, (str, bytes)) or not isinstance(origin, (Sequence, np.ndarray)):  # type: ignore[redundant-expr]  # defensive guard for untyped callers passing str/bytes (Sequences)
            raise ValueError(f"origin must be a 2- or 3-tuple of finite numbers; got {origin!r}")
        origin_seq = list(origin)
        if len(origin_seq) not in (2, 3):
            raise ValueError(
                f"origin must have length 2 (x, y) or 3 (x, y, z); got length {len(origin_seq)}"
            )
        parsed_origin = []
        for val in origin_seq:
            if isinstance(val, (bool, np.bool_)):
                raise ValueError(f"origin coordinates cannot be bool; got {origin!r}")
            try:
                fval = float(val)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"origin coordinates must be finite numbers; got {origin!r}"
                ) from exc
            if not math.isfinite(fval):
                raise ValueError(f"origin coordinates must be finite; got {origin!r}")
            parsed_origin.append(fval)

    parsed_scales: dict[str, float] = {}
    for field_name, raw_val, allow_zero in (
        ("pixel_width", pixel_width, False),
        ("pixel_height", pixel_height, False),
        ("pixel_depth", pixel_depth, False),
        ("frame_interval", frame_interval, True),
    ):
        if raw_val is None:
            continue
        if isinstance(raw_val, (bool, np.bool_)):
            raise ValueError(f"{field_name} cannot be bool; got {raw_val!r}")
        try:
            fval = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"{field_name} must be a finite number; got {raw_val!r}"
            ) from exc
        if not math.isfinite(fval) or (fval < 0.0 if allow_zero else fval <= 0.0):
            op = ">=" if allow_zero else ">"
            raise ValueError(f"{field_name} must be finite and {op} 0; got {raw_val!r}")
        parsed_scales[field_name] = fval

    cleaned_names: list[str] | None = None
    clear_channel_names = False
    if channel_names is not None:
        if isinstance(channel_names, (str, bytes)):
            raise ValueError(
                "channel_names must be a sequence of channel name strings, not str/bytes"
            )
        names = list(channel_names)
        if not names:
            clear_channel_names = True
        else:
            valid_counts = _channel_name_counts(imp)
            if len(names) not in valid_counts:
                expected = " or ".join(map(str, valid_counts))
                raise ValueError(
                    f"channel_names has {len(names)} entries; expected {expected}"
                )
            cleaned_names = [
                str(name).strip() if name is not None and str(name).strip() else f"Channel {i + 1}"
                for i, name in enumerate(names)
            ]

    if imp.calibration is None:
        imp.set_calibration(Calibration())
    cal = imp.calibration

    if "pixel_width" in parsed_scales:
        cal.pixel_width = parsed_scales["pixel_width"]
    if "pixel_height" in parsed_scales:
        cal.pixel_height = parsed_scales["pixel_height"]
    if "pixel_depth" in parsed_scales:
        cal.pixel_depth = parsed_scales["pixel_depth"]
    if "frame_interval" in parsed_scales:
        cal.frame_interval = parsed_scales["frame_interval"]
    if unit is not None:
        cal.set_unit(str(unit))
        cal.set_y_unit(None)
        cal.set_z_unit(None)
    if time_unit is not None:
        cal.set_time_unit(str(time_unit))
    if value_unit is not None:
        cal.set_value_unit(str(value_unit))
    if parsed_origin is not None:
        cal.x_origin = parsed_origin[0]
        cal.y_origin = parsed_origin[1]
        if len(parsed_origin) == 3:
            cal.z_origin = parsed_origin[2]

    if clear_channel_names:
        imp.set_prop("OME.ChannelNames", None)
    elif cleaned_names is not None:
        imp.set_prop("OME.ChannelNames", "\n".join(cleaned_names))

    return imp


def labels_to_rois(labels: np.ndarray, *, add_to_manager: bool = False) -> list[Roi]:
    """Convert a 2D integer label image (`0` = background, `>0` = objects) into ImageJ `Roi`s."""
    arr = np.asarray(labels)
    if arr.ndim != 2:
        raise ValueError(f"labels must be a 2-D array; got shape {arr.shape}")
    if not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"labels must have an integer dtype; got {arr.dtype}")

    pos_y, pos_x = np.nonzero(arr > 0)
    rois: list[Roi] = []
    if pos_y.size > 0:
        pos_vals = arr[pos_y, pos_x]
        unique_ids, inv = np.unique(pos_vals, return_inverse=True)
        n_labels = unique_ids.size
        h, w = arr.shape
        min_y = np.full(n_labels, h, dtype=np.intp)
        max_y = np.full(n_labels, -1, dtype=np.intp)
        min_x = np.full(n_labels, w, dtype=np.intp)
        max_x = np.full(n_labels, -1, dtype=np.intp)
        np.minimum.at(min_y, inv, pos_y)
        np.maximum.at(max_y, inv, pos_y)
        np.minimum.at(min_x, inv, pos_x)
        np.maximum.at(max_x, inv, pos_x)

        for idx in range(n_labels):
            label_id = int(unique_ids[idx])
            y0 = int(min_y[idx])
            y1 = int(max_y[idx]) + 1
            x0 = int(min_x[idx])
            x1 = int(max_x[idx]) + 1
            sub_mask = arr[y0:y1, x0:x1] == label_id
            roi = _mask_to_roi_cropped(sub_mask, y0, x0)
            if roi is None:
                continue
            roi.name = f"label-{label_id}"
            rois.append(roi)

    if add_to_manager:
        rm = roi_manager.get_roi_manager()
        for roi in rois:
            rm.add_roi(roi)

    return rois


def rois_to_labels(rois: Iterable[Roi | None], shape: tuple[int, int]) -> np.ndarray:
    """Rasterize an iterable of `Roi`s onto a `(H, W)` `np.int32` label map (`0` = background)."""
    if len(shape) != 2:
        raise ValueError(f"shape must be a 2-tuple (H, W); got {shape!r}")
    height, width = int(shape[0]), int(shape[1])
    if height < 0 or width < 0:
        raise ValueError(f"shape dimensions must be non-negative; got {shape!r}")

    out = np.zeros((height, width), dtype=np.int32)
    for label_id, roi in enumerate(rois, start=1):
        if roi is None:
            continue
        mask = roi_to_mask(roi, (height, width))
        out[mask] = label_id
    return out


def to_dask(
    imp: ImagePlus,
    *,
    chunks: str | tuple[int, ...] = "auto",
    hyperstack: bool = True,
) -> Any:
    """Wrap `imp` as a `dask.array.Array` (lazy per-plane reads for virtual stacks)."""
    _require_image_plus(imp)
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return annotations_mod._image_to_dask(imp, chunks=chunks, hyperstack=hyperstack)


def from_dask(
    array: Any,
    title: str = "dask",
    *,
    axes: str | None = None,
    calibration: Mapping[str, Any] | None = None,
) -> ImagePlus:
    """Materialize a Dask array (or duck-typed ``.compute()`` array) into a calibrated `ImagePlus`.

    Parameters
    ----------
    array : Any
        A ``dask.array.Array`` or duck-typed object exposing ``.compute()``.
    title : str, optional
        Title assigned to the resulting ``ImagePlus``. Defaults to ``"dask"``.
    axes : str | None, optional
        Explicit axis order string (for example ``"YX"``, ``"ZYX"``, ``"CYX"``,
        ``"CZYX"``, ``"TZYX"``, or ``"TCZYX"``). Inferred from array shape when omitted.
    calibration : Mapping[str, Any] | None, optional
        Optional physical calibration mapping applied to the returned ``ImagePlus``.

    Returns
    -------
    ImagePlus
        Calibrated ``ImagePlus`` populated from the computed array data.
    """
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(
        ImagePlus,
        annotations_mod.from_dask(
            array,
            title=title,
            axes=axes,
            calibration=calibration,
        ),
    )


def to_napari_layer(
    obj: Any,
    *,
    layer_type: str | None = None,
    hyperstack: bool = False,
    lazy: bool = False,
    **kwargs: Any,
) -> tuple[Any, dict[str, Any], str]:
    """Return a Napari-compatible `(data, kwargs, layer_type)` tuple.

    Supports `"image"` (`ImagePlus`, optionally `lazy=True`), `"labels"`, `"shapes"`
    (`Roi`, `Overlay`, `RoiManager`), `"points"` (`PointRoi`, `Spot`, `Emitter`, coords),
    and `"tracks"` (`Track` sequences).
    """
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return annotations_mod.annotations_to_napari_layer(
        obj,
        layer_type=layer_type,
        hyperstack=hyperstack,
        lazy=lazy,
        **kwargs,
    )


def from_napari_layer(
    data: Any,
    metadata: Mapping[str, Any] | None = None,
    *,
    layer_type: str = "image",
    title: str | None = None,
) -> Any:
    """Reconstruct Fijera objects from a Napari `(data, metadata, layer_type)` payload."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return annotations_mod.annotations_from_napari_layer(
        data,
        metadata,
        layer_type=layer_type,
        title=title,
    )


def _import_xarray():
    try:
        return importlib.import_module("xarray")
    except ImportError as exc:
        raise ImportError(
            "xarray integration requires the optional `xarray` package, which is not "
            "installed. Install it with:\n"
            "    pip install xarray"
        ) from exc


def to_xarray(imp: ImagePlus, *, hyperstack: bool = True, lazy: bool = False):
    """Convert `imp` to an `xarray.DataArray` with calibrated coordinates and metadata.

    When `lazy=True`, uses `to_dask(imp, hyperstack=True)` as the backing array so virtual
    stacks read zero planes eagerly.
    """
    _require_image_plus(imp)
    xr = _import_xarray()

    cal_info = get_calibration(imp)
    cal = imp.calibration
    x_origin = float(cal.x_origin) if cal is not None else 0.0
    y_origin = float(cal.y_origin) if cal is not None else 0.0
    z_origin = float(cal.z_origin) if cal is not None else 0.0

    pw = float(cal_info["pixel_width"])
    ph = float(cal_info["pixel_height"])
    pd = float(cal_info["pixel_depth"])
    fi = float(cal_info["frame_interval"])
    t_step = fi if fi > 0.0 else 1.0

    is_rgb = imp.image_type == COLOR_RGB
    data: Any = to_dask(imp, hyperstack=True) if lazy else to_numpy(imp, hyperstack=True)
    n_t, n_z, _n_c, height, width = imp.n_frames, imp.n_slices, imp.n_channels, imp.height, imp.width

    all_dims = ("T", "Z", "C", "Y", "X", "S") if is_rgb else ("T", "Z", "C", "Y", "X")
    all_coords: dict[str, Any] = {
        "T": np.arange(n_t, dtype=np.float64) * t_step,
        "Z": (np.arange(n_z, dtype=np.float64) - z_origin) * pd,
        "C": list(cal_info["channel_names"]),
        "Y": (np.arange(height, dtype=np.float64) - y_origin) * ph,
        "X": (np.arange(width, dtype=np.float64) - x_origin) * pw,
    }
    if is_rgb:
        all_coords["S"] = ["R", "G", "B"]

    out_dims: tuple[str, ...]
    if hyperstack:
        out_dims = all_dims
        out_data = data
    else:
        keep_axes: list[int] = []
        kept_dims: list[str] = []
        for idx, dim_name in enumerate(all_dims):
            if dim_name in ("T", "Z", "C") and data.shape[idx] == 1:
                continue
            keep_axes.append(idx)
            kept_dims.append(dim_name)
        if len(keep_axes) == len(all_dims):
            out_data = data
        else:
            slicer = tuple(slice(None) if i in keep_axes else 0 for i in range(len(all_dims)))
            out_data = data[slicer]
        out_dims = tuple(kept_dims)

    out_coords = {d: all_coords[d] for d in out_dims}
    title_str = imp.title or "Untitled"
    attrs = {
        "unit": cal_info["unit"],
        "time_unit": cal_info["time_unit"],
        "title": title_str,
        "rgb": is_rgb,
        "pyfiji_calibration": {
            "pixel_width": pw,
            "pixel_height": ph,
            "pixel_depth": pd,
            "frame_interval": fi,
            "x_origin": x_origin,
            "y_origin": y_origin,
            "z_origin": z_origin,
            "unit": cal_info["unit"],
            "time_unit": cal_info["time_unit"],
            "channel_names": list(cal_info["channel_names"]),
            "axes": cal_info["axes"],
            "scale": cal_info["scale"],
        },
    }
    return xr.DataArray(out_data, dims=out_dims, coords=out_coords, attrs=attrs, name=title_str)


def _get_coord(coords: Any, key: str) -> Any:
    if coords is None:
        return None
    if hasattr(coords, "get"):
        return coords.get(key)
    try:
        return coords[key]
    except (KeyError, TypeError):
        return None


def _infer_step_from_coord(coord_obj: Any) -> float | None:
    if coord_obj is None:
        return None
    vals = np.asarray(getattr(coord_obj, "values", coord_obj))
    if vals.ndim != 1 or vals.size < 2 or not np.issubdtype(vals.dtype, np.number):
        return None
    fvals = vals.astype(np.float64, copy=False)
    if not np.all(np.isfinite(fvals)):
        return None
    diffs = np.diff(fvals)
    if not np.all(diffs > 0.0):
        return None
    step = float(diffs[0])
    if math.isfinite(step) and step > 0.0:
        return step
    return None


def from_xarray(da: Any, *, title: str | None = None) -> ImagePlus:
    """Reconstruct a calibrated `ImagePlus` from an `xarray.DataArray`."""
    _import_xarray()

    data = np.asarray(getattr(da, "values", getattr(da, "data", da)))
    raw_dims = tuple(str(d) for d in getattr(da, "dims", ()))
    coords = getattr(da, "coords", {}) or {}
    attrs = dict(getattr(da, "attrs", {}) or {})
    pyfiji_cal = attrs.get("pyfiji_calibration")
    cal_map = dict(pyfiji_cal) if isinstance(pyfiji_cal, Mapping) else {}

    resolved_title = (
        str(title)
        if title is not None
        else str(attrs.get("title") or getattr(da, "name", None) or "Untitled")
    )

    norm_dims = tuple(d.upper() for d in raw_dims)
    if len(set(norm_dims)) != len(norm_dims):
        raise ValueError(f"Duplicate xarray dimensions after case normalization: {raw_dims!r}")
    dim_to_raw = dict(zip(norm_dims, raw_dims, strict=True))

    is_rgb = bool(attrs.get("rgb", False)) or (
        "S" in norm_dims and data.shape[norm_dims.index("S")] in (3, 4)
    )

    if norm_dims:
        canonical = ("T", "Z", "C", "Y", "X", "S") if is_rgb else ("T", "Z", "C", "Y", "X")
        present = [d for d in canonical if d in norm_dims]
        extra = [raw_dims[i] for i, d in enumerate(norm_dims) if d not in canonical]
        if extra:
            raise ValueError(f"Unsupported xarray dimensions for ImagePlus: {extra!r}")
        if "Y" not in present or "X" not in present:
            raise ValueError(f"xarray DataArray must include 'Y' and 'X' dims; got {raw_dims!r}")

        perm = [norm_dims.index(d) for d in present]
        reordered = np.transpose(data, perm)
        target_shape = [
            reordered.shape[present.index(d)] if d in present else 1
            for d in canonical
        ]
        arr_canonical = reordered.reshape(tuple(target_shape))
        if (
            arr_canonical.shape[0] == 1
            and arr_canonical.shape[1] == 1
            and arr_canonical.shape[2] == 1
        ):
            arr_for_imp = arr_canonical[0, 0, 0]
        else:
            arr_for_imp = arr_canonical
    else:
        arr_for_imp = data

    imp = from_numpy(arr_for_imp, title=resolved_title, rgb=is_rgb)

    def _coord_ci(axis_upper: str) -> Any:
        raw_key = dim_to_raw.get(axis_upper)
        if raw_key is not None:
            found = _get_coord(coords, raw_key)
            if found is not None:
                return found
        found = _get_coord(coords, axis_upper)
        if found is not None:
            return found
        return _get_coord(coords, axis_upper.lower())

    pw = cal_map.get("pixel_width")
    ph = cal_map.get("pixel_height")
    pd = cal_map.get("pixel_depth")
    fi = cal_map.get("frame_interval")

    if pw is None:
        pw = _infer_step_from_coord(_coord_ci("X"))
    if ph is None:
        ph = _infer_step_from_coord(_coord_ci("Y"))
    if pd is None:
        pd = _infer_step_from_coord(_coord_ci("Z"))
    if fi is None:
        fi = _infer_step_from_coord(_coord_ci("T"))

    unit = attrs.get("unit", cal_map.get("unit"))
    time_unit = attrs.get("time_unit", cal_map.get("time_unit"))

    channel_names = cal_map.get("channel_names")
    c_obj = _coord_ci("C")
    if channel_names is None and c_obj is not None:
        c_vals = np.asarray(getattr(c_obj, "values", c_obj)).tolist()
        if isinstance(c_vals, list) and c_vals and all(isinstance(v, str) for v in c_vals):
            channel_names = c_vals

    origin: tuple[float, ...] | None = None
    if any(k in cal_map for k in ("x_origin", "y_origin", "z_origin")):
        origin = (
            float(cal_map.get("x_origin", 0.0)),
            float(cal_map.get("y_origin", 0.0)),
            float(cal_map.get("z_origin", 0.0)),
        )

    set_calibration(
        imp,
        pixel_width=pw,
        pixel_height=ph,
        pixel_depth=pd,
        frame_interval=fi,
        unit=unit,
        time_unit=time_unit,
        origin=origin,
        channel_names=channel_names,
    )
    return imp


def to_spatialdata(
    image: ImagePlus | np.ndarray,
    *,
    labels: np.ndarray | ImagePlus | None = None,
    table: Any = None,
    points: Any = None,
    shapes: Any = None,
    name: str = "image",
    as_dict: bool = False,
) -> Any:
    """Convert an image and optional annotations into a SpatialData object or schema dict.

    Parameters
    ----------
    image : ImagePlus | np.ndarray
        Primary 2D/3D/multi-channel microscopy image or NumPy array.
    labels : np.ndarray | ImagePlus | None, optional
        Optional segmentation label map associated with ``image``.
    table : Any, optional
        Optional single-cell measurement table (list of row dicts, DataFrame, or AnnData).
    points : Any, optional
        Optional spot/emitter coordinate table or sequence.
    shapes : Any, optional
        Optional ROI / GeoJSON polygon shapes.
    name : str, optional
        Element key for the primary image inside the SpatialData container. Defaults to ``"image"``.
    as_dict : bool, optional
        When ``True``, return a zero-dependency SpatialData-schema dictionary that round-trips
        via ``from_spatialdata`` without requiring ``spatialdata`` installed. Defaults to ``False``.

    Returns
    -------
    Any
        A ``spatialdata.SpatialData`` instance when ``as_dict=False``, or a structured
        dictionary bundle when ``as_dict=True``.
    """
    bridge_mod = importlib.import_module("pyfiji.ext.spatialdata_bridge")
    return bridge_mod.to_spatialdata(
        image,
        labels=labels,
        table=table,
        points=points,
        shapes=shapes,
        name=name,
        as_dict=as_dict,
    )


def from_spatialdata(
    sdata: Any,
    *,
    image_key: str | None = None,
    labels_key: str | None = None,
    table_key: str | None = None,
) -> dict[str, Any]:
    """Extract an `ImagePlus` and optional labels/table from a SpatialData object or dict bundle.

    Parameters
    ----------
    sdata : Any
        A ``spatialdata.SpatialData`` object or a dictionary bundle returned by
        ``to_spatialdata(..., as_dict=True)``.
    image_key : str | None, optional
        Key selecting which image element to extract. Defaults to the first image.
    labels_key : str | None, optional
        Key selecting which labels element to extract. Defaults to the first labels entry.
    table_key : str | None, optional
        Key selecting which table element to extract. Defaults to the first table entry.

    Returns
    -------
    dict[str, Any]
        Mapping containing ``"image"`` (``ImagePlus``) and optional ``"labels"``,
        ``"table"``, and companion annotation entries.
    """
    bridge_mod = importlib.import_module("pyfiji.ext.spatialdata_bridge")
    return cast(
        dict[str, Any],
        bridge_mod.from_spatialdata(
            sdata,
            image_key=image_key,
            labels_key=labels_key,
            table_key=table_key,
        ),
    )


def _import_pandas():
    try:
        return importlib.import_module("pandas")
    except ImportError as exc:
        raise ImportError(
            "pandas integration requires the optional `pandas` package, which is not "
            "installed. Install it with:\n"
            "    pip install pandas"
        ) from exc


def _is_missing_cell(val: Any, pd_mod: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, (str, bytes)):
        return False
    if isinstance(val, float):
        return math.isnan(val)
    isna = getattr(pd_mod, "isna", None)
    if callable(isna):
        try:
            res = isna(val)
            if isinstance(res, (bool, np.bool_)):
                return bool(res)
        except Exception:
            pass
    return False


def to_dataframe(rt: ResultsTable | None = None):
    """Convert a `ResultsTable` (or the active system ResultsTable) to a `pandas.DataFrame`.

    Lazy-imports `pandas` inside the function so `pyfiji.api` remains zero-overhead when
    `pandas` is not installed. Preserves numeric columns, string columns, and row labels.
    """
    pd_mod = _import_pandas()
    if rt is not None and not isinstance(rt, ResultsTable):
        raise TypeError(f"Expected a ResultsTable instance or None, got {type(rt).__name__}")

    table = analyzer.get_results_table() if rt is None else rt
    rows = results_to_dicts(table)
    if rows:
        return pd_mod.DataFrame(rows)

    cols: list[str] = []
    if table is not None:
        if table._row_labels is not None or table.row_label_heading:
            cols.append(table.row_label_heading or "Label")
        for idx in range(table.get_last_column() + 1):
            if table.column_exists(idx):
                cols.append(table.get_column_heading(idx) or f"C{idx + 1}")
    return pd_mod.DataFrame(columns=cols) if cols else pd_mod.DataFrame()


def from_dataframe(df: Any, *, title: str = "Results") -> ResultsTable:
    """Create a `ResultsTable` from a `pandas.DataFrame` (or DataFrame-like table).

    Lazy-imports `pandas` inside the function. Numeric columns, string columns, and row
    labels (from a `"Label"` column or a non-default string index) are preserved.
    """
    pd_mod = _import_pandas()

    if hasattr(df, "to_dict"):
        records = list(df.to_dict(orient="records"))
    elif isinstance(df, Mapping):
        cols = list(df.keys())
        n_rows = len(next(iter(df.values()))) if cols else 0
        records = [{col: df[col][i] for col in cols} for i in range(n_rows)]
    else:
        raise TypeError(f"Expected a pandas.DataFrame-like object, got {type(df).__name__}")

    has_label_col = any("Label" in row for row in records)
    index_labels: list[str] | None = None
    if not has_label_col and records and hasattr(df, "index"):
        idx_obj = df.index
        range_idx_cls = getattr(pd_mod, "RangeIndex", None)
        is_default_range = range_idx_cls is not None and isinstance(idx_obj, range_idx_cls)
        if not is_default_range:
            idx_vals = list(idx_obj)
            if len(idx_vals) == len(records) and any(isinstance(v, str) for v in idx_vals):
                index_labels = [str(v) for v in idx_vals]

    rt = ResultsTable()
    rt.title = str(title)
    for row_idx, row in enumerate(records):
        rt.increment_counter()
        if index_labels is not None:
            rt.add_label(index_labels[row_idx])
        for key, val in row.items():
            col_name = str(key)
            if col_name == "Label":
                if _is_missing_cell(val, pd_mod):
                    rt.add_label(cast(Any, None))
                else:
                    rt.add_label(str(val))
            elif _is_missing_cell(val, pd_mod):
                rt.add_value(col_name, math.nan)
            elif isinstance(val, str):
                rt.add_value(col_name, val)
            else:
                rt.add_value(col_name, float(val))
    return rt


def batch_process(
    input_dir: str | os.PathLike[str],
    *,
    macro_path: str | os.PathLike[str] | None = None,
    eval_code: str | None = None,
    script_path: str | os.PathLike[str] | None = None,
    run_command: str | None = None,
    macro_arg: str | None = None,
    pattern: str = "*.tif*",
    recursive: bool = False,
    out_dir: str | os.PathLike[str] | None = None,
    output_format: str | None = None,
    pyramid_levels: int = 1,
    zarr_format: int = 2,
    downsample_mode: str = "mean",
    virtual: bool = False,
    continue_on_error: bool = True,
    write_summary: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    qc_report_path: str | os.PathLike[str] | None = None,
    dry_run: bool = False,
    resume: bool = False,
    collect_results: bool = False,
    results_csv_path: str | os.PathLike[str] | None = None,
    workers: int | str = 1,
    max_tasks_per_child: int | None = None,
    limit: int | None = None,
    pipeline_path: str | os.PathLike[str] | None = None,
    pipeline_vars: Mapping[str, Any] | None = None,
    fn: Callable[..., Any] | None = None,
    params: Mapping[str, Any] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
    quarep_report_path: str | os.PathLike[str] | None = None,
    progress: bool | Callable[[int, int, pathlib.Path, str], None] = False,
    quiet: bool = False,
    env_vars: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Run a macro, `--eval` snippet, `.py` script, pipeline, or callable headlessly across `input_dir`.

    Thin public facade delegating to `pyfiji.ext.batch.run_batch_folder`, including
    optional per-item environment overrides via `env_vars`.
    """
    from pyfiji.ext.batch import run_batch_folder

    t0 = time.perf_counter()
    res = run_batch_folder(
        input_dir,
        macro_path=macro_path,
        eval_code=eval_code,
        script_path=script_path,
        run_command=run_command,
        macro_arg=macro_arg,
        pattern=pattern,
        recursive=recursive,
        out_dir=out_dir,
        output_format=output_format,
        pyramid_levels=pyramid_levels,
        zarr_format=zarr_format,
        downsample_mode=downsample_mode,
        virtual=virtual,
        continue_on_error=continue_on_error,
        write_summary=write_summary,
        report_path=report_path,
        qc_report_path=qc_report_path,
        dry_run=dry_run,
        resume=resume,
        collect_results=collect_results,
        results_csv_path=results_csv_path,
        workers=workers,
        max_tasks_per_child=max_tasks_per_child,
        limit=limit,
        pipeline_path=pipeline_path,
        pipeline_vars=pipeline_vars,
        fn=fn,
        params=params,
        methods_path=methods_path,
        quarep_report_path=quarep_report_path,
        progress=progress,
        quiet=quiet,
        env_vars=env_vars,
    )
    _maybe_record_provenance(
        "batch_process",
        params={"pattern": pattern, "recursive": recursive, "workers": workers, "limit": limit},
        inputs={"input_dir": os.fspath(input_dir)},
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def show_overlay(
    imp: ImagePlus,
    rois_or_labels: Any,
    *,
    color: tuple[int, int, int] | None = (255, 255, 0),
    stroke_width: float | None = 1.0,
    clear: bool = False,
) -> ImagePlus:
    """Apply `Roi`s or a 2D integer label mask onto `imp.overlay` non-destructively.

    Clones input `Roi`s, applies stroke `color` and `stroke_width`, sets `imp.overlay`
    (preserving existing entries unless `clear=True`), and calls `imp.update_and_draw()`
    without invoking `.show()`.
    """
    _require_image_plus(imp)

    resolved_color: tuple[int, int, int] | None = None
    if color is not None:
        if len(color) != 3:
            raise ValueError(f"color must be a 3-tuple (R, G, B); got {color!r}")
        resolved_color = (int(color[0]), int(color[1]), int(color[2]))

    resolved_width: float | None = None
    if stroke_width is not None:
        resolved_width = float(stroke_width)
        if not math.isfinite(resolved_width) or resolved_width < 0.0:
            raise ValueError(f"stroke_width must be finite and >= 0; got {stroke_width!r}")

    if isinstance(rois_or_labels, np.ndarray) or (
        not isinstance(rois_or_labels, (Roi, list, tuple))
        and hasattr(rois_or_labels, "ndim")
        and hasattr(rois_or_labels, "dtype")
    ):
        source_rois: list[Roi | None] = list(labels_to_rois(np.asarray(rois_or_labels)))
    elif isinstance(rois_or_labels, Roi):
        source_rois = [rois_or_labels]
    else:
        source_rois = list(rois_or_labels)

    styled_rois: list[Roi] = []
    for item in source_rois:
        if item is None:
            continue
        item = _unwrap_ij(item)
        if not isinstance(item, Roi):
            raise TypeError(f"Expected Roi instances or a 2D integer label array; got {type(item).__name__}")
        cloned = item.clone()
        if resolved_color is not None:
            cloned.stroke_color = resolved_color
        if resolved_width is not None:
            cloned.set_stroke_width(resolved_width)
        styled_rois.append(cloned)

    if clear or imp.overlay is None:
        new_overlay = styled_rois
    else:
        new_overlay = list(imp.overlay) + styled_rois

    imp.set_overlay(new_overlay)
    imp.update_and_draw()
    return imp


def list_samples() -> tuple[str, ...]:
    """Return canonical names of all built-in offline synthetic sample datasets."""
    from pyfiji.ext.samples import list_samples as _list_samples

    return _list_samples()


def sample_image(name: str, *, show: bool = False) -> ImagePlus:
    """Load a deterministic offline synthetic `ImagePlus` sample dataset by `name`."""
    from pyfiji.ext.samples import load_sample as _load_sample

    imp = _load_sample(name)
    if show:
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            imp.show()
        else:
            WindowManager.set_current_image(imp)
    return imp


def session_info(
    *,
    clock: Callable[[], datetime.datetime] | None = None,
) -> dict[str, Any]:
    """Return QUAREP-LiMi-aligned Fijera session, package, and citation metadata.

    Parameters
    ----------
    clock : Callable[[], datetime.datetime] | None, optional
        Zero-argument callable returning a ``datetime`` for deterministic timestamps
        (naive values are interpreted as UTC). Defaults to live UTC time.

    Returns
    -------
    dict[str, Any]
        Session provenance dictionary containing package versions, platform details,
        UTC timestamp, and parsed ``CITATION.cff`` metadata.
    """
    from pyfiji.ext.reproducibility import session_info as _session_info

    return _session_info(clock=clock)


def export_report(
    path: str | os.PathLike[str],
    *,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    extra: Mapping[str, Any] | None = None,
    clock: Callable[[], datetime.datetime] | None = None,
) -> pathlib.Path:
    """Write a deterministic UTF-8 JSON QUAREP-LiMi reproducibility report to `path`.

    Parameters
    ----------
    path : str | os.PathLike[str]
        Destination file path for the JSON report.
    images : Iterable[ImagePlus] | ImagePlus | None, optional
        Image(s) whose dimensions, calibration, and channel metadata are recorded.
    extra : Mapping[str, Any] | None, optional
        Optional additional key/value context stored under ``"extra"``.
    clock : Callable[[], datetime.datetime] | None, optional
        Zero-argument callable returning a ``datetime`` for deterministic report
        timestamps. Defaults to live UTC time.

    Returns
    -------
    pathlib.Path
        Path to the written UTF-8 JSON report.
    """
    from pyfiji.ext.reproducibility import export_report as _export_report

    if images is not None and not isinstance(images, ImagePlus):
        images = [_unwrap_ij(item) for item in images]
    return _export_report(path, images=images, extra=extra, clock=clock)


def _calibration_spacing_and_unit(
    imp: ImagePlus,
    ndim: int,
    spacing: tuple[float, ...] | None = None,
) -> tuple[tuple[float, ...] | None, str | None]:
    """Express calibrated YX or ZYX spacing in the X unit unless spacing is explicit."""
    from pyfiji.ext.readers import _normalize_unit
    from pyfiji.ext.volumes import _spatial_calibration

    cal = imp.calibration
    if cal is None:
        return spacing, None
    if spacing is not None or ndim not in (2, 3):
        return spacing, _normalize_unit(cal.get_x_unit())
    sizes, unit = _spatial_calibration(cal, z_active=ndim == 3)
    return sizes[-ndim:], unit


def _operand_shape(obj: ImagePlus | np.ndarray) -> tuple[int, ...]:
    """Validate an object-analysis operand and return its squeezed shape, reading no planes."""
    if isinstance(obj, ImagePlus):
        if obj.image_type == COLOR_RGB or obj.n_channels != 1 or obj.n_frames != 1:
            raise ValueError(
                "Object analysis requires a grayscale ImagePlus with one channel and one frame "
                f"(got C={obj.n_channels}, T={obj.n_frames}, RGB={obj.image_type == COLOR_RGB}). "
                "Select a scalar YX or ZYX array before analysis."
            )
        _, n_z, _, h, w = obj.planes.shape
        return (int(h), int(w)) if n_z == 1 else (int(n_z), int(h), int(w))
    return tuple(np.asarray(obj).shape)


def _preflight_operands(
    mask: ImagePlus | np.ndarray,
    intensity: ImagePlus | np.ndarray | None = None,
) -> None:
    """Metadata-only validation of `mask` and `intensity` before any plane is materialized."""
    mask_shape = _operand_shape(mask)
    if intensity is not None:
        int_shape = _operand_shape(intensity)
        if int_shape != mask_shape:
            raise ValueError(
                f"intensity shape {int_shape} does not match labels shape {mask_shape}"
            )


def _resolve_array_and_calibration(
    obj: ImagePlus | np.ndarray,
    spacing: tuple[float, ...] | None = None,
    unit: str | None = None,
) -> tuple[np.ndarray, tuple[float, ...] | None, str | None]:
    """Resolve a scalar YX or ZYX image before stack flattening can erase axis labels."""
    if isinstance(obj, ImagePlus):
        ndim = len(_operand_shape(obj))
        spacing, cal_unit = _calibration_spacing_and_unit(obj, ndim, spacing)
        return to_numpy(obj), spacing, cal_unit if unit is None else unit
    return np.asarray(obj), spacing, unit


def label_objects_3d(
    mask: ImagePlus | np.ndarray,
    connectivity: int = 26,
) -> tuple[np.ndarray, int]:
    """Label 2D/3D connected components (`0` = background, `1..n_objects`)."""
    from pyfiji.ext.analysis3d import label_objects_3d as _label_objects_3d

    _preflight_operands(mask)
    arr = to_numpy(mask) if isinstance(mask, ImagePlus) else np.asarray(mask)
    return _label_objects_3d(arr, connectivity=connectivity)


def distance_transform_3d(
    mask: ImagePlus | np.ndarray,
    spacing: tuple[float, ...] | None = None,
) -> np.ndarray:
    """Compute exact anisotropic 3D (or 2D) Euclidean distance transform (`float32`)."""
    from pyfiji.ext.analysis3d import distance_transform_3d as _distance_transform_3d

    _preflight_operands(mask)
    arr, resolved_spacing, _ = _resolve_array_and_calibration(mask, spacing=spacing)
    if resolved_spacing is None:
        resolved_spacing = (1.0, 1.0, 1.0)
    return _distance_transform_3d(arr, spacing=resolved_spacing)


def watershed_3d(
    mask: ImagePlus | np.ndarray,
    min_distance: float = 2.0,
    spacing: tuple[float, ...] | None = None,
    connectivity: int = 6,
) -> tuple[np.ndarray, int]:
    """Separate touching 3D (or 2D) objects via EDT local-maxima seeded watershed."""
    from pyfiji.ext.analysis3d import watershed_3d as _watershed_3d

    _preflight_operands(mask)
    arr, resolved_spacing, _ = _resolve_array_and_calibration(mask, spacing=spacing)
    if resolved_spacing is None:
        resolved_spacing = (1.0, 1.0, 1.0)
    return _watershed_3d(
        arr,
        min_distance=min_distance,
        spacing=resolved_spacing,
        connectivity=connectivity,
    )


def _measurement_inputs(
    mask: ImagePlus | np.ndarray,
    intensity: ImagePlus | np.ndarray | None,
    spacing: tuple[float, ...] | None,
    unit: str | None,
    origin: tuple[float, ...] | None,
) -> tuple[np.ndarray, np.ndarray | None, tuple[float, ...], str, tuple[float, ...] | None]:
    """Validate both operands before reading pixels and inherit one spatial transform."""
    from pyfiji.ext.volumes import _has_spatial_z

    _preflight_operands(mask, intensity)
    for source in (mask, intensity):
        if isinstance(source, ImagePlus) and source.calibration is not None:
            cal = source.calibration
            ndim = 3 if _has_spatial_z(source) else 2
            spacing, cal_unit = _calibration_spacing_and_unit(source, ndim, spacing)
            if unit is None:
                unit = cal_unit
            if origin is None:
                origin = (cal.z_origin, cal.y_origin, cal.x_origin)
            break

    mask_arr = to_numpy(mask) if isinstance(mask, ImagePlus) else np.asarray(mask)
    int_arr = None
    if intensity is not None:
        int_arr = to_numpy(intensity) if isinstance(intensity, ImagePlus) else np.asarray(intensity)
    if spacing is None:
        spacing = (1.0, 1.0, 1.0)
    return mask_arr, int_arr, spacing, "pixel" if unit is None else unit, origin


def analyze_objects_3d(
    mask: ImagePlus | np.ndarray,
    intensity: ImagePlus | np.ndarray | None = None,
    *,
    watershed: bool = False,
    min_distance: float = 2.0,
    connectivity: int | None = None,
    spacing: tuple[float, ...] | None = None,
    unit: str | None = None,
    origin: tuple[float, ...] | None = None,
    is_labels: bool = False,
    show: bool = False,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Segment and measure 3D/2D objects, returning `(labels, rows)`.

    Both mask and intensity images must be grayscale with one channel and one frame.
    With `is_labels=True`, the mask must contain integer IDs, which retain their dtype.
    Omitted spacing, unit and origin come from the mask ImagePlus, then intensity.
    Spacing and pixel origins use array order ZYX (YX for 2D), the reverse of
    `set_calibration`'s XYZ order. Physical centroids use `(index - origin) * spacing`.
    """
    from pyfiji.ext import analysis3d as _analysis3d

    mask_arr, int_arr, eff_spacing, eff_unit, origin = _measurement_inputs(
        mask, intensity, spacing, unit, origin
    )

    if is_labels:
        if not np.issubdtype(mask_arr.dtype, np.integer):
            raise ValueError(f"labels must have an integer dtype; got {mask_arr.dtype}")
        labels = mask_arr
    elif watershed:
        conn = 6 if connectivity is None else int(connectivity)
        labels, _ = _analysis3d.watershed_3d(
            mask_arr,
            min_distance=min_distance,
            spacing=eff_spacing,
            connectivity=conn,
        )
    else:
        conn = 26 if connectivity is None else int(connectivity)
        labels, _ = _analysis3d.label_objects_3d(mask_arr, connectivity=conn)

    rows = _analysis3d.measure_objects_3d(
        labels,
        intensity=int_arr,
        spacing=eff_spacing,
        unit=eff_unit,
        origin=origin,
    )
    if show:
        _analysis3d.objects_3d_to_results_table(rows, show=True)
    return labels, rows


def measure_objects_3d(
    labels: np.ndarray | ImagePlus,
    intensity: np.ndarray | ImagePlus | None = None,
    spacing: tuple[float, ...] | None = None,
    unit: str | None = None,
    origin: tuple[float, ...] | None = None,
) -> list[dict[str, Any]]:
    """Measure morphological and intensity properties of labeled 3D (or 2D) objects.

    Omitted spacing, unit and origin come from the labels ImagePlus, then intensity.
    Spacing and pixel origins use array order ZYX (YX for 2D), the reverse of
    `set_calibration`'s XYZ order. Physical centroids use `(index - origin) * spacing`.
    """
    from pyfiji.ext.analysis3d import measure_objects_3d as _measure_objects_3d

    lbl_arr, int_arr, spacing, unit, origin = _measurement_inputs(
        labels, intensity, spacing, unit, origin
    )
    return _measure_objects_3d(
        lbl_arr, intensity=int_arr, spacing=spacing, unit=unit, origin=origin
    )


def estimate_shift(
    reference: ImagePlus | np.ndarray,
    moving: ImagePlus | np.ndarray,
    upsample_factor: int = 10,
) -> tuple[float, ...]:
    """Estimate subpixel translation `(dy, dx)` or `(dz, dy, dx)` aligning `moving` to `reference`."""
    from pyfiji.ext.registration import estimate_shift as _estimate_shift

    ref_arr = to_numpy(reference) if isinstance(reference, ImagePlus) else np.asarray(reference)
    mov_arr = to_numpy(moving) if isinstance(moving, ImagePlus) else np.asarray(moving)
    return _estimate_shift(ref_arr, mov_arr, upsample_factor=upsample_factor)


def apply_shift(
    arr: np.ndarray | ImagePlus,
    shift: tuple[float, ...],
    border_mode: str = "constant",
    fill_value: float = 0.0,
) -> np.ndarray:
    """Translate a 2D or 3D array by `shift` `(dy, dx)` or `(dz, dy, dx)` via linear interpolation."""
    from pyfiji.ext.registration import apply_shift as _apply_shift

    data = to_numpy(arr) if isinstance(arr, ImagePlus) else np.asarray(arr)
    return _apply_shift(data, shift, border_mode=border_mode, fill_value=fill_value)


def register_stack(
    imp: ImagePlus,
    reference: str = "first",
    channel: int = 1,
    upsample_factor: int = 10,
    mode: str = "translation",
    *,
    show: bool = False,
) -> tuple[ImagePlus, list[tuple[float, float]]]:
    """Align a stack or hyperstack across Z/T frames and return `(aligned_imp, shifts)`."""
    from pyfiji.ext.registration import register_stack as _register_stack

    aligned_imp, shifts = _register_stack(
        imp,
        reference=reference,
        channel=channel,
        upsample_factor=upsample_factor,
        mode=mode,
    )
    if show:
        if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
            aligned_imp.show()
        else:
            WindowManager.set_current_image(aligned_imp)
    return aligned_imp, shifts


def _unwrap_image_array(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, ImagePlus):
        return to_numpy(obj)
    return obj


def colocalize(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    *,
    mask: Any = None,
    roi: Roi | None = None,
    threshold1: float | None = None,
    threshold2: float | None = None,
    costes_randomizations: int = 0,
    psf_radius: int | Sequence[int] = 3,
    seed: int = 0,
    joint_threshold: bool = False,
):
    """Run 2D/3D fluorescence colocalization analysis on two channels.

    The default `costes_randomizations=0` **disables** the Costes et al. (2004)
    null-model significance test: `ColocResult.costes_p_value` stays `None` and
    `coloc_to_results_table` emits `NaN` for it, so the reported Pearson's `r` carries
    no evidence against the random-spatial-arrangement null. When reporting
    statistical significance for Pearson's `r`, pass `costes_randomizations=200` (the
    value used in Costes et al., *Biophys. J.* 86(6), 2004, 3993-4003); runtime scales
    linearly with it and results are reproducible through `seed`.
    """
    from pyfiji.ext.colocalization import colocalize as _colocalize

    t0 = time.perf_counter()
    res = _colocalize(
        ch1,
        ch2,
        mask=_unwrap_image_array(mask),
        roi=roi,
        threshold1=threshold1,
        threshold2=threshold2,
        costes_randomizations=costes_randomizations,
        psf_radius=psf_radius,
        seed=seed,
        joint_threshold=joint_threshold,
    )
    _maybe_record_provenance(
        "colocalize",
        params={
            "threshold1": threshold1,
            "threshold2": threshold2,
            "costes_randomizations": costes_randomizations,
            "joint_threshold": joint_threshold,
        },
        images=[ch1, ch2],
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def pearson_r(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    mask: Any = None,
) -> float:
    """Compute Pearson's correlation coefficient between `ch1` and `ch2`."""
    from pyfiji.ext.colocalization import pearson_r as _pearson_r

    return _pearson_r(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        mask=_unwrap_image_array(mask),
    )


def manders_coefficients(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    threshold1: float = 0.0,
    threshold2: float = 0.0,
    mask: Any = None,
    *,
    joint_threshold: bool = False,
) -> tuple[float, float]:
    """Compute Manders' overlap split coefficients `(M1, M2)` (or `(tM1, tM2)`)."""
    from pyfiji.ext.colocalization import (
        manders_coefficients as _manders_coefficients,
    )

    return _manders_coefficients(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        threshold1=threshold1,
        threshold2=threshold2,
        mask=_unwrap_image_array(mask),
        joint_threshold=joint_threshold,
    )


def costes_threshold(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    mask: Any = None,
) -> tuple[float, float, float, float]:
    """Estimate Costes (2004) automatic thresholds `(t1, t2, slope, intercept)`."""
    from pyfiji.ext.colocalization import costes_threshold as _costes_threshold

    return _costes_threshold(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        mask=_unwrap_image_array(mask),
    )


def costes_significance(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    psf_radius: int | Sequence[int] = 3,
    n_randomizations: int = 50,
    mask: Any = None,
    seed: int = 0,
) -> float:
    """Test Pearson correlation significance by spatial PSF-block shuffling of `ch2`."""
    from pyfiji.ext.colocalization import costes_significance as _costes_significance

    return _costes_significance(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        psf_radius=psf_radius,
        n_randomizations=n_randomizations,
        mask=_unwrap_image_array(mask),
        seed=seed,
    )


def li_icq(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    mask: Any = None,
) -> float:
    """Compute Li's Intensity Correlation Quotient (ICQ) in `[-0.5, 0.5]`."""
    from pyfiji.ext.colocalization import li_icq as _li_icq

    return _li_icq(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        mask=_unwrap_image_array(mask),
    )


def cytofluorogram(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    bins: int | tuple[int, int] = 256,
    mask: Any = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute a 2D cytofluorogram intensity histogram `(hist2d, ch1_edges, ch2_edges)`."""
    from pyfiji.ext.colocalization import cytofluorogram as _cytofluorogram

    return _cytofluorogram(
        _unwrap_image_array(ch1),
        _unwrap_image_array(ch2),
        bins=bins,
        mask=_unwrap_image_array(mask),
    )


def detect_spots(
    image: np.ndarray | ImagePlus,
    *,
    radius: float = 2.0,
    threshold: float = 0.0,
    method: str = "log",
    subpixel: bool = True,
    min_separation: float | None = None,
    is_3d: bool = False,
    channel: int | None = None,
    use_calibration: bool = True,
    voxel_size: tuple[float, float, float] | None = None,
):
    """Detect bright 2D/3D spots across an image, volume, or time-lapse stack."""
    from pyfiji.ext.tracking import detect_spots as _detect_spots

    return _detect_spots(
        image,
        radius=radius,
        threshold=threshold,
        method=method,
        subpixel=subpixel,
        min_separation=min_separation,
        is_3d=is_3d,
        channel=channel,
        use_calibration=use_calibration,
        voxel_size=voxel_size,
    )


def link_tracks(
    spots: list[Any],
    *,
    max_distance: float = 10.0,
    max_gap_frames: int = 0,
    max_gap_distance: float | None = None,
    min_track_length: int = 1,
    allow_splits: bool = False,
    allow_merges: bool = False,
    max_split_distance: float | None = None,
    max_merge_distance: float | None = None,
    spacing: tuple[float, float, float] | None = None,
):
    """Link detected `Spot`s across frames into optimal `Track` trajectories."""
    from pyfiji.ext.tracking import link_tracks as _link_tracks

    return _link_tracks(
        spots,
        max_distance=max_distance,
        max_gap_frames=max_gap_frames,
        max_gap_distance=max_gap_distance,
        min_track_length=min_track_length,
        allow_splits=allow_splits,
        allow_merges=allow_merges,
        max_split_distance=max_split_distance,
        max_merge_distance=max_merge_distance,
        spacing=spacing,
    )


def track_spots(
    image: np.ndarray | ImagePlus,
    *,
    radius: float = 2.0,
    threshold: float = 0.0,
    method: str = "log",
    max_distance: float = 10.0,
    max_gap_frames: int = 0,
    min_track_length: int = 2,
    subpixel: bool = True,
    is_3d: bool = False,
    channel: int | None = None,
    use_calibration: bool = True,
    voxel_size: tuple[float, float, float] | None = None,
    allow_splits: bool = False,
    allow_merges: bool = False,
    max_split_distance: float | None = None,
    max_merge_distance: float | None = None,
    max_gap_distance: float | None = None,
    spacing: tuple[float, ...] | None = None,
):
    """Detect spots in `image` and link them into tracks in one call."""
    from pyfiji.ext.tracking import track_spots as _track_spots

    t0 = time.perf_counter()
    res = _track_spots(
        image,
        radius=radius,
        threshold=threshold,
        method=method,
        max_distance=max_distance,
        max_gap_frames=max_gap_frames,
        min_track_length=min_track_length,
        subpixel=subpixel,
        is_3d=is_3d,
        channel=channel,
        use_calibration=use_calibration,
        voxel_size=voxel_size,
        allow_splits=allow_splits,
        allow_merges=allow_merges,
        max_split_distance=max_split_distance,
        max_merge_distance=max_merge_distance,
        max_gap_distance=max_gap_distance,
        spacing=spacing,
    )
    _maybe_record_provenance(
        "track_spots",
        params={
            "radius": radius,
            "threshold": threshold,
            "method": method,
            "max_distance": max_distance,
            "max_gap_frames": max_gap_frames,
            "max_gap_distance": max_gap_distance,
            "allow_splits": allow_splits,
            "allow_merges": allow_merges,
            "max_split_distance": max_split_distance,
            "max_merge_distance": max_merge_distance,
            "spacing": spacing,
            "channel": channel,
        },
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def gaussian_psf(
    shape: tuple[int, ...],
    sigma: float | tuple[float, ...] | list[float],
) -> np.ndarray:
    """Build a centered 2D or 3D `float64` Gaussian PSF normalized to sum `1.0`."""
    from pyfiji.ext.deconvolution import gaussian_psf as _gaussian_psf

    return _gaussian_psf(shape, sigma)


def airy_psf(
    shape: tuple[int, ...],
    *,
    wavelength_nm: float = 520.0,
    na: float = 1.4,
    pixel_size_nm: float = 65.0,
    z_step_nm: float | None = None,
    ri: float = 1.515,
) -> np.ndarray:
    """Build a diffraction-limited 2D Airy or 3D axially defocused PSF."""
    from pyfiji.ext.deconvolution import airy_psf as _airy_psf

    return _airy_psf(
        shape,
        wavelength_nm=wavelength_nm,
        na=na,
        pixel_size_nm=pixel_size_nm,
        z_step_nm=z_step_nm,
        ri=ri,
    )


def deconvolve_rl(
    image: np.ndarray | ImagePlus,
    psf: np.ndarray,
    *,
    iterations: int = 15,
    damping: float = 0.0,
    tv_weight: float = 0.0,
    clip_nonneg: bool = True,
    boundary: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Deconvolve a 2D/3D array or `ImagePlus` via Richardson-Lucy iteration."""
    from pyfiji.ext.deconvolution import deconvolve_rl as _deconvolve_rl

    t0 = time.perf_counter()
    res = _deconvolve_rl(
        image,
        psf,
        iterations=iterations,
        damping=damping,
        tv_weight=tv_weight,
        clip_nonneg=clip_nonneg,
        boundary=boundary,
    )
    _maybe_record_provenance(
        "deconvolve_rl",
        params={"iterations": iterations, "damping": damping, "tv_weight": tv_weight, "boundary": boundary},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def deconvolve_wiener(
    image: np.ndarray | ImagePlus,
    psf: np.ndarray,
    *,
    balance: float = 0.01,
    boundary: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Deconvolve a 2D/3D array or `ImagePlus` via FFT Wiener filtering."""
    from pyfiji.ext.deconvolution import deconvolve_wiener as _deconvolve_wiener

    t0 = time.perf_counter()
    res = _deconvolve_wiener(image, psf, balance=balance, boundary=boundary)
    _maybe_record_provenance(
        "deconvolve_wiener",
        params={"balance": balance, "boundary": boundary},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def shading_correction(
    image: np.ndarray | ImagePlus,
    *,
    flatfield: np.ndarray | None = None,
    darkfield: np.ndarray | float | int | None = None,
    poly_order: int | None = 2,
    preserve_mean: bool = True,
) -> np.ndarray | ImagePlus:
    """Correct uneven illumination by darkfield subtraction and flatfield division."""
    from pyfiji.ext.deconvolution import shading_correction as _shading_correction

    t0 = time.perf_counter()
    res = _shading_correction(
        image,
        flatfield=flatfield,
        darkfield=darkfield,
        poly_order=poly_order,
        preserve_mean=preserve_mean,
    )
    _maybe_record_provenance(
        "shading_correction",
        params={"poly_order": poly_order, "preserve_mean": preserve_mean},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def estimate_shading(
    stack_or_image: np.ndarray | ImagePlus,
    *,
    poly_order: int | None = 2,
    darkfield: np.ndarray | float | int | None = None,
    percentile: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Estimate `(flatfield, darkfield)` from a 2D image, 3D stack, or `ImagePlus`."""
    from pyfiji.ext.deconvolution import estimate_shading as _estimate_shading

    return _estimate_shading(
        stack_or_image,
        poly_order=poly_order,
        darkfield=darkfield,
        percentile=percentile,
    )


def correct_shading_basic(
    stack: np.ndarray | ImagePlus,
    *,
    estimate_darkfield: bool = False,
    smoothness_flatfield: float | None = None,
    smoothness_darkfield: float | None = None,
    working_size: int = 128,
    max_reweight_iter: int = 10,
    tolerance: float = 1e-3,
    preserve_mean: bool = False,
):
    """Retrospective BaSiC flatfield/darkfield illumination correction (Peng et al. 2017)."""
    from pyfiji.ext.deconvolution import correct_shading_basic as _correct_shading_basic

    return _correct_shading_basic(
        stack,
        estimate_darkfield=estimate_darkfield,
        smoothness_flatfield=smoothness_flatfield,
        smoothness_darkfield=smoothness_darkfield,
        working_size=working_size,
        max_reweight_iter=max_reweight_iter,
        tolerance=tolerance,
        preserve_mean=preserve_mean,
    )


def save_nifti(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    compress: bool | None = None,
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as a NIfTI-1 (`.nii` or `.nii.gz`) file."""
    from pyfiji.ext.writers import save_nifti as _save_nifti

    out = _save_nifti(imp_or_arr, path, compress=compress)
    _maybe_record_provenance("save_nifti", outputs={"path": str(out)}, images=imp_or_arr)
    return out


def save_mrc(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Save an `ImagePlus` or 2D/3D NumPy array as an MRC2014 / CCP4 (`.mrc`, `.map`) map."""
    from pyfiji.ext.writers import save_mrc as _save_mrc

    out = _save_mrc(imp_or_arr, path)
    _maybe_record_provenance("save_mrc", outputs={"path": str(out)}, images=imp_or_arr)
    return out


def save_nrrd(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    encoding: str = "raw",
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as an NRRD (`NRRD0004`, `.nrrd`) file."""
    from pyfiji.ext.writers import save_nrrd as _save_nrrd

    out = _save_nrrd(imp_or_arr, path, encoding=encoding)
    _maybe_record_provenance("save_nrrd", params={"encoding": encoding}, outputs={"path": str(out)}, images=imp_or_arr)
    return out


def save_numpy(
    imp_or_arr: ImagePlus | np.ndarray,
    path: str | os.PathLike[str],
    *,
    compressed: bool = False,
) -> pathlib.Path:
    """Save an `ImagePlus` or NumPy array as `.npy` or `.npz` (optionally compressed)."""
    from pyfiji.ext.writers import save_numpy as _save_numpy

    out = _save_numpy(imp_or_arr, path, compressed=compressed)
    _maybe_record_provenance(
        "save_numpy",
        params={"compressed": bool(compressed)},
        outputs={"path": str(out)},
        images=imp_or_arr,
    )
    return out


def build_qc_montage(
    images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    cols: int | None = None,
    tile_size: int | tuple[int, int] = 128,
    pad: int = 4,
    normalize: bool = True,
    bg: int = 24,
) -> np.ndarray:
    """Build a `(H, W, 3)` `uint8` RGB contact sheet from `ImagePlus` or NumPy arrays."""
    from pyfiji.ext.reporting import build_qc_montage as _build_qc_montage

    return _build_qc_montage(
        images,
        cols=cols,
        tile_size=tile_size,
        pad=pad,
        normalize=normalize,
        bg=bg,
    )


def export_qc_report(
    images_or_summary: (
        ImagePlus
        | np.ndarray
        | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]]
        | Mapping[str, Any]
    ),
    output_path: str | os.PathLike[str],
    *,
    title: str = "Fijera QC Report",
    include_montage: bool = True,
    include_histograms: bool = True,
    include_bids_json: bool = False,
    images: Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | None = None,
    metadata: Mapping[str, Any] | None = None,
    plate_values: Mapping[str, float] | None = None,
) -> pathlib.Path:
    """Write a self-contained HTML QC report (and optional sibling `.bids.json` sidecar)."""
    from pyfiji.ext.reporting import export_qc_report as _export_qc_report

    return _export_qc_report(
        images_or_summary,
        output_path,
        title=title,
        include_montage=include_montage,
        include_histograms=include_histograms,
        include_bids_json=include_bids_json,
        images=images,
        metadata=metadata,
        plate_values=plate_values,
    )


def run_fiji_python(
    code: str,
    *,
    arg: str = "",
    extra_globals: Mapping[str, Any] | None = None,
    params: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a Fiji-style Python/Jython script with an isolated `ij` module shim."""
    from pyfiji.ext.scripting import run_fiji_python as _run_fiji_python

    t0 = time.perf_counter()
    res = _run_fiji_python(
        code,
        arg=arg,
        extra_globals=extra_globals,
        params=params,
    )
    _maybe_record_provenance(
        "run_fiji_python",
        params={"arg": arg, "params": dict(params) if params else {}},
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def macro_to_python(macro_code: str) -> str:
    """Translate an ImageJ 1.x `.ijm` macro string into executable Fijera Python code."""
    from pyfiji.ext.scripting import macro_to_python as _macro_to_python

    return _macro_to_python(macro_code)


def register_python_extensions(
    funcs: Mapping[str, Any] | None = None,
    *,
    plugin_name: str = "PythonExtensions",
    aliases: Sequence[str] = ("Python", "Fijera", "fijera", "PyFiji", "pyfiji", "PythonExtension"),
):
    """Register Python callables as an IJ1 `MacroExtension` plugin (`Ext.install(...)`)."""
    from pyfiji.ext.scripting import (
        register_python_extensions as _register_python_extensions,
    )

    return _register_python_extensions(
        funcs,
        plugin_name=plugin_name,
        aliases=aliases,
    )


def erode_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) binary/grayscale morphological erosion."""
    from pyfiji.ext.morphology3d import erode_3d as _erode_3d

    return _erode_3d(volume, selem, radius=radius, iterations=iterations)


def dilate_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) binary/grayscale morphological dilation."""
    from pyfiji.ext.morphology3d import dilate_3d as _dilate_3d

    return _dilate_3d(volume, selem, radius=radius, iterations=iterations)


def opening_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) morphological opening (`dilate(erode(volume))`)."""
    from pyfiji.ext.morphology3d import opening_3d as _opening_3d

    return _opening_3d(volume, selem, radius=radius, iterations=iterations)


def closing_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) morphological closing (`erode(dilate(volume))`)."""
    from pyfiji.ext.morphology3d import closing_3d as _closing_3d

    return _closing_3d(volume, selem, radius=radius, iterations=iterations)


def tophat_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
) -> np.ndarray | ImagePlus:
    """3D white top-hat filter (`volume - opening_3d(volume)`)."""
    from pyfiji.ext.morphology3d import tophat_3d as _tophat_3d

    return _tophat_3d(volume, selem, radius=radius)


def fill_holes_3d(
    mask: np.ndarray | ImagePlus,
    *,
    connectivity: int = 6,
) -> np.ndarray | ImagePlus:
    """Fill enclosed interior 3D (or 2D) voids using exterior BFS flood fill."""
    from pyfiji.ext.morphology3d import fill_holes_3d as _fill_holes_3d

    return _fill_holes_3d(mask, connectivity=connectivity)


def clear_border_3d(
    labels_or_mask: np.ndarray | ImagePlus,
    *,
    buffer_size: int = 0,
) -> np.ndarray | ImagePlus:
    """Remove objects touching the image/volume border (optionally within `buffer_size` voxels)."""
    from pyfiji.ext.morphology3d import clear_border_3d as _clear_border_3d

    return _clear_border_3d(labels_or_mask, buffer_size=buffer_size)


def gaussian_filter_3d(
    volume: np.ndarray | ImagePlus,
    sigma: float | int | tuple[float, ...] | list[float],
) -> np.ndarray | ImagePlus:
    """Separable 3D (or 2D) Gaussian smoothing with reflect (`symmetric`) padding."""
    from pyfiji.ext.morphology3d import gaussian_filter_3d as _gaussian_filter_3d

    return _gaussian_filter_3d(volume, sigma)


def median_filter_3d(
    volume: np.ndarray | ImagePlus,
    size: int | tuple[int, ...] | list[int] = 3,
) -> np.ndarray | ImagePlus:
    """Pure-NumPy 3D (or 2D) sliding-window median filter."""
    from pyfiji.ext.morphology3d import median_filter_3d as _median_filter_3d

    return _median_filter_3d(volume, size)


def analyze_morphology_3d(
    labels: np.ndarray | ImagePlus,
    intensity: np.ndarray | ImagePlus | None = None,
    *,
    voxel_size: tuple[float, ...] | list[float] | None = None,
):
    """Compute 3D morphological and intensity descriptors for each positive label."""
    from pyfiji.ext.morphology3d import (
        analyze_morphology_3d as _analyze_morphology_3d,
    )

    return _analyze_morphology_3d(labels, intensity=intensity, voxel_size=voxel_size)


def surface_area_3d(
    mask_or_labels: np.ndarray | ImagePlus,
    *,
    voxel_size: tuple[float, ...] | list[float] | None = None,
) -> float | dict[int, float]:
    """Estimate calibrated 3D boundary-face surface area for a binary mask or integer labels."""
    from pyfiji.ext.morphology3d import surface_area_3d as _surface_area_3d

    return _surface_area_3d(mask_or_labels, voxel_size=voxel_size)


def sphericity_3d(volume: float, surface_area: float) -> float:
    """Compute Wadell 3D sphericity `(pi^(1/3) * (6*V)^(2/3)) / S` clamped to `[0.0, 1.0]`."""
    from pyfiji.ext.morphology3d import sphericity_3d as _sphericity_3d

    return _sphericity_3d(volume, surface_area)


def unmix_spectral(
    stack: np.ndarray | ImagePlus,
    mixing_matrix: Any,
    *,
    method: str = "nnls",
    background: Any = None,
    n_iter: int = 200,
) -> tuple[np.ndarray | ImagePlus, float]:
    """Linearly unmix a multi-channel stack or `ImagePlus` using mixing matrix `M`."""
    from pyfiji.ext.spectral import unmix_spectral as _unmix_spectral

    return _unmix_spectral(
        stack,
        mixing_matrix,
        method=method,
        background=background,
        n_iter=n_iter,
    )


def correct_bleedthrough(
    donor: np.ndarray | ImagePlus,
    acceptor: np.ndarray | ImagePlus,
    fret: np.ndarray | ImagePlus,
    *,
    donor_bt: float,
    acceptor_bt: float,
) -> np.ndarray:
    """Compute sensitized-emission FRET image `Fc = I_fret - alpha * I_donor - beta * I_acceptor`."""
    from pyfiji.ext.spectral import correct_bleedthrough as _correct_bleedthrough

    return _correct_bleedthrough(
        donor,
        acceptor,
        fret,
        donor_bt=donor_bt,
        acceptor_bt=acceptor_bt,
    )


def compute_fret_efficiency(
    channel_a: np.ndarray | ImagePlus,
    channel_b: np.ndarray | ImagePlus,
    *,
    mode: str = "acceptor_photobleaching",
    g_factor: float = 1.0,
    mask: Any = None,
    epsilon: float = 1e-9,
) -> tuple[np.ndarray, dict[str, float]]:
    """Compute pixel-wise FRET efficiency map and summary stats."""
    from pyfiji.ext.spectral import (
        compute_fret_efficiency as _compute_fret_efficiency,
    )

    return _compute_fret_efficiency(
        channel_a,
        channel_b,
        mode=mode,
        g_factor=g_factor,
        mask=mask,
        epsilon=epsilon,
    )


def compute_fret_ratio(
    donor: np.ndarray | ImagePlus,
    acceptor: np.ndarray | ImagePlus,
    *,
    mask: Any = None,
    background_donor: float = 0.0,
    background_acceptor: float = 0.0,
    epsilon: float = 1e-9,
) -> tuple[np.ndarray, dict[str, float]]:
    """Compute background-subtracted acceptor/donor FRET ratio map and summary statistics."""
    from pyfiji.ext.spectral import compute_fret_ratio as _compute_fret_ratio

    return _compute_fret_ratio(
        donor,
        acceptor,
        mask=mask,
        background_donor=background_donor,
        background_acceptor=background_acceptor,
        epsilon=epsilon,
    )


def fit_frap_recovery(
    times: Sequence[float] | np.ndarray,
    intensities: Sequence[float] | np.ndarray,
    *,
    pre_bleach: float | None = None,
):
    """Fit single-exponential FRAP recovery `I(t) = I0 + A * (1 - exp(-t / tau))`."""
    from pyfiji.ext.spectral import fit_frap_recovery as _fit_frap_recovery

    return _fit_frap_recovery(times, intensities, pre_bleach=pre_bleach)


def fit_exponential_decay(
    times: Sequence[float] | np.ndarray,
    intensities: Sequence[float] | np.ndarray,
    *,
    components: int = 1,
):
    """Fit mono- or bi-exponential decay `C + sum_k A_k * exp(-t / tau_k)` via variable projection."""
    from pyfiji.ext.spectral import fit_exponential_decay as _fit_exponential_decay

    return _fit_exponential_decay(times, intensities, components=components)


def stitch_grid(
    tile_grid: Sequence[Sequence[Any]],
    *,
    overlap: float = 0.15,
    compute_overlap: bool = True,
    blend: str = "linear",
    upsample_factor: int = 4,
):
    """Stitch a 2D grid `tile_grid[r][c]` of NumPy arrays or `ImagePlus` tiles."""
    from pyfiji.ext.stitching import stitch_grid as _stitch_grid

    t0 = time.perf_counter()
    res = _stitch_grid(
        tile_grid,
        overlap=overlap,
        compute_overlap=compute_overlap,
        blend=blend,
        upsample_factor=upsample_factor,
    )
    _maybe_record_provenance(
        "stitch_grid",
        params={"overlap": overlap, "compute_overlap": compute_overlap, "blend": blend},
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def stitch_stage_positions(
    tiles: Sequence[ImagePlus | np.ndarray],
    positions: Sequence[tuple[float, ...]],
    *,
    pixel_size: float | tuple[float, ...] = 1.0,
    refine: bool = True,
    max_shift: int | None = None,
    blend: str = "linear",
    fill_value: float = 0.0,
) -> Any:
    """Stitch 2D or 3D tiles from physical or pixel microscope stage positions.

    Parameters
    ----------
    tiles : Sequence[ImagePlus | np.ndarray]
        Sequence of 2D ``(H, W)`` or 3D ``(Z, H, W)`` tiles (NumPy arrays or ``ImagePlus``).
    positions : Sequence[tuple[float, ...]]
        Stage coordinates ``(y, x)`` or ``(z, y, x)`` for each tile.
    pixel_size : float | tuple[float, ...], optional
        Physical units per pixel/voxel used to convert stage coordinates into pixel offsets.
        Defaults to ``1.0``.
    refine : bool, optional
        Whether to refine pairwise overlapping offsets via phase correlation and global
        least-squares optimization. Defaults to ``True``.
    max_shift : int | None, optional
        Optional maximum allowed refinement shift in pixels per axis.
    blend : str, optional
        Tile blending mode (for example ``"linear"``, ``"cosine"``, ``"max"``, or
        ``"overwrite"``). Defaults to ``"linear"``.
    fill_value : float, optional
        Canvas fill value for uncovered background regions. Defaults to ``0.0``.

    Returns
    -------
    Any
        ``StitchResult`` containing the stitched mosaic image/volume, placements,
        and registration residual statistics.
    """
    stitching_mod = importlib.import_module("pyfiji.ext.stitching")
    return stitching_mod.stitch_stage_positions(
        tiles,
        positions,
        pixel_size=pixel_size,
        refine=refine,
        max_shift=max_shift,
        blend=blend,
        fill_value=fill_value,
    )


def order_tiles_grid(
    tiles: Sequence[Any],
    rows: int,
    cols: int,
    *,
    order: str = "row_by_row",
    start: str = "top_left",
) -> list[list[Any]]:
    """Arrange a flat sequence of acquired tiles into a 2D ``grid[row][col]`` layout.

    Parameters
    ----------
    tiles : Sequence[Any]
        Flat sequence of ``rows * cols`` tiles in acquisition order.
    rows : int
        Number of grid rows.
    cols : int
        Number of grid columns.
    order : str, optional
        Acquisition scan pattern: ``"row_by_row"``, ``"col_by_col"``, ``"snake_rows"``,
        or ``"snake_cols"``. Defaults to ``"row_by_row"``.
    start : str, optional
        Starting corner: ``"top_left"``, ``"top_right"``, ``"bottom_left"``, or
        ``"bottom_right"``. Defaults to ``"top_left"``.

    Returns
    -------
    list[list[Any]]
        2D list of shape ``(rows, cols)`` suitable for ``stitch_grid``.
    """
    stitching_mod = importlib.import_module("pyfiji.ext.stitching")
    return cast(
        list[list[Any]],
        stitching_mod.order_tiles_grid(
            tiles,
            rows,
            cols,
            order=order,
            start=start,
        ),
    )


def blend_tiles(
    tiles: Any,
    positions: Any,
    *,
    blend: str = "linear",
    fill_value: float = 0.0,
) -> np.ndarray:
    """Composite 2D, `(H, W, C)`, or `(C, H, W)` tiles into a unified mosaic canvas."""
    from pyfiji.ext.stitching import blend_tiles as _blend_tiles

    return _blend_tiles(tiles, positions, blend=blend, fill_value=fill_value)


def estimate_rigid_transform(
    reference: Any,
    moving: Any,
    *,
    angle_range: tuple[float, float] = (-30.0, 30.0),
    angle_step: float = 1.0,
    refine: bool = True,
) -> tuple[float, float, float, np.ndarray]:
    """Estimate 2D rigid alignment `(angle_deg, dy, dx, matrix_2x3)` mapping `moving` to `reference`."""
    from pyfiji.ext.stitching import (
        estimate_rigid_transform as _estimate_rigid_transform,
    )

    return _estimate_rigid_transform(
        reference,
        moving,
        angle_range=angle_range,
        angle_step=angle_step,
        refine=refine,
    )


def warp_affine_2d(
    image: ImagePlus | np.ndarray,
    matrix: Any,
    *,
    output_shape: tuple[int, int] | None = None,
    order: int = 1,
    cval: float = 0.0,
) -> ImagePlus | np.ndarray:
    """Warp a 2D `(H, W)` or `(H, W, C)` image (or `ImagePlus`) by a forward `(y, x)` affine matrix.

    When given an `ImagePlus`, each 2D plane (grayscale, packed RGB, or hyperstack) is warped
    identically and returned as a new calibrated `ImagePlus` mirroring the input title,
    image type, calibration, LUTs, slice labels, and properties.

    Parameters
    ----------
    image : ImagePlus | np.ndarray
        2D `(H, W)` or `(H, W, C)` NumPy array, or an `ImagePlus`.
    matrix : Any
        Forward `(2, 3)` or `(3, 3)` affine transformation matrix in `(y, x)` coordinates.
    output_shape : tuple[int, int] | None, optional
        Output `(height, width)` shape. Defaults to the input spatial dimensions.
    order : int, optional
        Interpolation order (`0` nearest-neighbor, `1` bilinear). Defaults to `1`.
    cval : float, optional
        Constant fill value for out-of-bounds pixels. Defaults to `0.0`.

    Returns
    -------
    ImagePlus | np.ndarray
        Calibrated `ImagePlus` when `image` is an `ImagePlus`, otherwise a NumPy array
        matching `image.dtype`.
    """
    from pyfiji.ext.stitching import warp_affine_2d as _warp_affine_2d

    if not isinstance(image, ImagePlus):
        return _warp_affine_2d(
            image,
            matrix,
            output_shape=output_shape,
            order=order,
            cval=cval,
        )

    from pyfiji.ij1.lut import Lut

    nT, nZ, nC, _h, _w = image.planes.shape
    is_rgb = image.image_type == COLOR_RGB

    def _warp_plane(plane: np.ndarray) -> np.ndarray:
        if not is_rgb:
            return _warp_affine_2d(
                plane,
                matrix,
                output_shape=output_shape,
                order=order,
                cval=cval,
            )
        warped_rgb = _warp_affine_2d(
            _unpack_rgb_view(plane),
            matrix,
            output_shape=output_shape,
            order=order,
            cval=cval,
        )
        return cast(np.ndarray, color_processor.pack_rgb(warped_rgb))

    first = _warp_plane(image.planes.plane(0, 0, 0))
    out_h, out_w = int(first.shape[0]), int(first.shape[1])
    out_arr = np.empty((nT, nZ, nC, out_h, out_w), dtype=np.dtype(image.planes.dtype))
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                if t == 0 and z == 0 and c == 0:
                    out_arr[0, 0, 0] = first
                else:
                    out_arr[t, z, c] = _warp_plane(image.planes.plane(t, z, c))

    out_imp = ImagePlus(
        image.title,
        ArrayPlanes(out_arr),
        image_type=image.image_type,
    )
    if image.calibration is not None:
        out_imp.set_calibration(image.calibration.copy())
    if image.luts:
        out_imp.luts = [Lut(lut.palette.copy(), min=lut.min, max=lut.max) for lut in image.luts]
        out_imp._color_model = Lut(
            out_imp.luts[0].palette.copy(),
            min=out_imp.luts[0].min,
            max=out_imp.luts[0].max,
        )
    out_imp.composite = bool(image.composite)
    out_imp.display_mode = image.display_mode
    out_imp.custom_luts = bool(image.custom_luts)
    out_imp.open_as_hyperstack = bool(image.open_as_hyperstack)
    out_imp.dimensions_set = bool(image.dimensions_set)
    out_imp.signed_int = bool(image.signed_int)
    if image.slice_labels is not None:
        out_imp.slice_labels = list(image.slice_labels)
    for key, val in image.props.items():
        out_imp.set_prop(key, val)
    props = image.get_properties()
    if props is not None:
        for key, val in props.items():
            out_imp.set_property(key, val)
    return out_imp


def register_rigid_stack(
    stack: Any,
    *,
    reference_index: int = 0,
    angle_range: tuple[float, float] = (-20.0, 20.0),
    angle_step: float = 1.0,
) -> tuple[Any, list[tuple[float, float, float]]]:
    """Rigidly align a `(T, Y, X)` NumPy stack or multi-slice `ImagePlus` onto `reference_index`."""
    from pyfiji.ext.stitching import register_rigid_stack as _register_rigid_stack

    t0 = time.perf_counter()
    res = _register_rigid_stack(
        stack,
        reference_index=reference_index,
        angle_range=angle_range,
        angle_step=angle_step,
    )
    _maybe_record_provenance(
        "register_rigid_stack",
        params={"reference_index": reference_index, "angle_range": angle_range},
        images=stack,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def frangi_vesselness(
    image: np.ndarray | ImagePlus,
    *,
    sigmas: float | Sequence[float] = (1.0, 2.0, 3.0),
    alpha: float = 0.5,
    beta: float = 0.5,
    gamma: float | None = None,
    black_ridges: bool = False,
) -> np.ndarray | ImagePlus:
    """Compute multi-scale 2D or 3D Frangi vesselness filter taking max response across `sigmas`."""
    from pyfiji.ext.filaments import frangi_vesselness as _frangi_vesselness

    return _frangi_vesselness(
        image,
        sigmas=sigmas,
        alpha=alpha,
        beta=beta,
        gamma=gamma,
        black_ridges=black_ridges,
    )


def tubeness_filter(
    image: np.ndarray | ImagePlus,
    *,
    sigma: float = 2.0,
) -> np.ndarray | ImagePlus:
    """Compute Fiji Tubeness response for a 2D/3D `np.ndarray` or `ImagePlus`."""
    from pyfiji.ext.filaments import tubeness_filter as _tubeness_filter

    return _tubeness_filter(image, sigma=sigma)


def skeletonize_2d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray:
    """Thin a 2D binary mask to a 1-pixel-thin 8-connected boolean skeleton via Zhang-Suen."""
    from pyfiji.ext.filaments import skeletonize_2d as _skeletonize_2d

    return _skeletonize_2d(binary_mask)


def skeletonize_3d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray:
    """Thin a 3D binary volume to a 1-voxel-thin 26-connected boolean skeleton via Lee (1994)."""
    from pyfiji.ext.filaments import skeletonize_3d as _skeletonize_3d

    return _skeletonize_3d(binary_mask)


def analyze_skeleton(
    skeleton_mask: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
    voxel_size: tuple[float, float, float] | None = None,
):
    """Analyze a 2D (8-connected) or 3D (26-connected) skeleton into endpoints, junctions, trees, and branches."""
    from pyfiji.ext.filaments import analyze_skeleton as _analyze_skeleton

    return _analyze_skeleton(
        skeleton_mask,
        pixel_size=pixel_size,
        voxel_size=voxel_size,
    )


def trace_filament(
    image: np.ndarray | ImagePlus,
    start: tuple[int, int] | tuple[int, int, int],
    end: tuple[int, int] | tuple[int, int, int],
    *,
    ridge_sigma: float = 1.5,
    cost_power: float = 2.0,
    voxel_size: tuple[float, float, float] | None = None,
) -> tuple[np.ndarray, float]:
    """Trace an 8-connected (2D) or 26-connected (3D) shortest path along a bright filament."""
    from pyfiji.ext.filaments import trace_filament as _trace_filament

    return _trace_filament(
        image,
        start,
        end,
        ridge_sigma=ridge_sigma,
        cost_power=cost_power,
        voxel_size=voxel_size,
    )


def read_swc(
    path: str | os.PathLike[str],
    *,
    strict: bool = True,
):
    """Read a standard 7-column neuromorphology `.swc` file into an `SWCReconstruction`."""
    from pyfiji.ext.filaments import read_swc as _read_swc

    return _read_swc(path, strict=strict)


def write_swc(
    data: Any,
    path: str | os.PathLike[str],
    *,
    structure_type: int = 3,
    default_radius: float = 1.0,
    voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
    header: Sequence[str] | None = None,
) -> pathlib.Path:
    """Write an `SWCReconstruction`, `SkeletonGraph`, or sequence of `SWCNode`s to `.swc`."""
    from pyfiji.ext.filaments import write_swc as _write_swc

    return _write_swc(
        data,
        path,
        structure_type=structure_type,
        default_radius=default_radius,
        voxel_size=voxel_size,
        header=header,
    )


def segment_nuclei(
    image: ImagePlus | np.ndarray,
    *,
    min_distance: int = 5,
    threshold: float | None = None,
    sigma: float = 1.0,
    min_area: int = 10,
    max_area: int | None = None,
) -> np.ndarray:
    """Segment touching 2D nuclei using smoothing, Otsu thresholding, EDT, and watershed."""
    from pyfiji.ext.segmentation import segment_nuclei as _segment_nuclei

    t0 = time.perf_counter()
    res = _segment_nuclei(
        image,
        min_distance=min_distance,
        threshold=threshold,
        sigma=sigma,
        min_area=min_area,
        max_area=max_area,
    )
    _maybe_record_provenance(
        "segment_nuclei",
        params={"min_distance": min_distance, "threshold": threshold, "sigma": sigma, "min_area": min_area},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def segment_nuclei_3d(
    volume: ImagePlus | np.ndarray,
    *,
    min_distance: int = 5,
    threshold: float | None = None,
    sigma: float | tuple[float, float, float] = 1.0,
    voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
    min_volume: int = 20,
    max_volume: int | None = None,
) -> np.ndarray:
    """Segment touching 3D nuclei using anisotropic smoothing, thresholding, 3D EDT, and watershed.

    Parameters
    ----------
    volume : ImagePlus | np.ndarray
        3D ``(Z, H, W)`` NumPy volume or Z-stack ``ImagePlus``.
    min_distance : int, optional
        Minimum peak separation (in voxels) between distinct nuclear seeds. Defaults to ``5``.
    threshold : float | None, optional
        Manual intensity threshold; Otsu thresholding is used when ``None``.
    sigma : float | tuple[float, float, float], optional
        Isotropic or ``(sz, sy, sx)`` Gaussian smoothing sigma in voxels. Defaults to ``1.0``.
    voxel_size : tuple[float, float, float], optional
        Physical ``(dz, dy, dx)`` voxel spacing used for anisotropic distance transforms.
        Defaults to ``(1.0, 1.0, 1.0)``.
    min_volume : int, optional
        Minimum object size in voxels; smaller objects are discarded. Defaults to ``20``.
    max_volume : int | None, optional
        Optional maximum object size in voxels.

    Returns
    -------
    np.ndarray
        Deterministic ``1..N`` ``int32`` 3D label volume of shape ``(Z, H, W)``.
    """
    seg_mod = importlib.import_module("pyfiji.ext.segmentation")
    return cast(
        np.ndarray,
        seg_mod.segment_nuclei_3d(
            volume,
            min_distance=min_distance,
            threshold=threshold,
            sigma=sigma,
            voxel_size=voxel_size,
            min_volume=min_volume,
            max_volume=max_volume,
        ),
    )


def segment_cytoplasm(
    nuclei_labels: ImagePlus | np.ndarray,
    cyto_image: ImagePlus | np.ndarray | None = None,
    *,
    max_radius: float = 15.0,
    threshold: float | None = None,
    method: str = "voronoi",
) -> tuple[np.ndarray, np.ndarray]:
    """Partition cytoplasm around segmented nuclei using Voronoi or watershed expansion."""
    from pyfiji.ext.segmentation import segment_cytoplasm as _segment_cytoplasm

    t0 = time.perf_counter()
    res = _segment_cytoplasm(
        nuclei_labels,
        cyto_image=cyto_image,
        max_radius=max_radius,
        threshold=threshold,
        method=method,
    )
    _maybe_record_provenance(
        "segment_cytoplasm",
        params={"max_radius": max_radius, "threshold": threshold, "method": method},
        images=cyto_image if cyto_image is not None else nuclei_labels,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def segment_cytoplasm_3d(
    volume: ImagePlus | np.ndarray,
    nuclei_labels: np.ndarray,
    *,
    threshold: float | None = None,
    sigma: float | tuple[float, float, float] = 1.0,
    voxel_size: tuple[float, float, float] = (1.0, 1.0, 1.0),
    max_distance: float | None = None,
    min_volume: int = 20,
) -> np.ndarray:
    """Segment 3D cell cytoplasm volumes seeded from 3D nuclear labels.

    Parameters
    ----------
    volume : ImagePlus | np.ndarray
        3D ``(Z, H, W)`` cytoplasm-channel NumPy volume or Z-stack ``ImagePlus``.
    nuclei_labels : np.ndarray
        3D integer label volume of segmented nuclei matching ``volume`` spatial shape.
    threshold : float | None, optional
        Manual cytoplasm foreground threshold; automatically estimated when ``None``.
    sigma : float | tuple[float, float, float], optional
        Isotropic or ``(sz, sy, sx)`` Gaussian smoothing sigma in voxels. Defaults to ``1.0``.
    voxel_size : tuple[float, float, float], optional
        Physical ``(dz, dy, dx)`` voxel spacing for anisotropic expansion.
        Defaults to ``(1.0, 1.0, 1.0)``.
    max_distance : float | None, optional
        Optional maximum expansion distance from each nucleus in physical units.
    min_volume : int, optional
        Minimum total cell volume in voxels. Defaults to ``20``.

    Returns
    -------
    np.ndarray
        Deterministic ``int32`` 3D cell label volume preserving nuclear label IDs.
    """
    seg_mod = importlib.import_module("pyfiji.ext.segmentation")
    return cast(
        np.ndarray,
        seg_mod.segment_cytoplasm_3d(
            volume,
            nuclei_labels,
            threshold=threshold,
            sigma=sigma,
            voxel_size=voxel_size,
            max_distance=max_distance,
            min_volume=min_volume,
        ),
    )


def expand_labels(
    labels: ImagePlus | np.ndarray,
    *,
    distance: float = 5.0,
    mask: ImagePlus | np.ndarray | None = None,
) -> np.ndarray:
    """Expand labeled regions outward by exact Euclidean Voronoi up to `distance`."""
    from pyfiji.ext.segmentation import expand_labels as _expand_labels

    return _expand_labels(labels, distance=distance, mask=mask)


def measure_nuc_cyto_ratio(
    signal_image: ImagePlus | np.ndarray,
    nuclei_labels: ImagePlus | np.ndarray,
    cytoplasm_labels: ImagePlus | np.ndarray,
    *,
    background: float = 0.0,
) -> list[dict[str, float]]:
    """Measure nuclear vs cytoplasmic intensity and translocation ratios per cell."""
    from pyfiji.ext.segmentation import (
        measure_nuc_cyto_ratio as _measure_nuc_cyto_ratio,
    )

    return _measure_nuc_cyto_ratio(
        signal_image,
        nuclei_labels,
        cytoplasm_labels,
        background=background,
    )


def glcm_features(
    image: ImagePlus | np.ndarray,
    *,
    distances: Sequence[int] = (1,),
    angles: Sequence[float] = (0.0, 45.0, 90.0, 135.0),
    levels: int = 32,
    symmetric: bool = True,
    mask: ImagePlus | np.ndarray | None = None,
) -> dict[str, float]:
    """Compute averaged Gray-Level Co-occurrence Matrix (GLCM) texture descriptors."""
    from pyfiji.ext.segmentation import glcm_features as _glcm_features

    return _glcm_features(
        image,
        distances=distances,
        angles=angles,
        levels=levels,
        symmetric=symmetric,
        mask=mask,
    )


def ripley_k(
    points: np.ndarray,
    radii: Sequence[float] | np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute border-corrected Ripley's `K(r)` and Besag's `L(r) - r`."""
    from pyfiji.ext.segmentation import ripley_k as _ripley_k

    return _ripley_k(points, radii, bounds=bounds)


def nearest_neighbor_distances(points: np.ndarray) -> np.ndarray:
    """Compute exact Euclidean nearest-neighbor distance for each `(y, x)` point."""
    from pyfiji.ext.segmentation import (
        nearest_neighbor_distances as _nearest_neighbor_distances,
    )

    return _nearest_neighbor_distances(points)


def clark_evans_index(
    points: np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> float:
    """Compute Clark-Evans aggregation index `R` with Donnelly finite-window correction."""
    from pyfiji.ext.segmentation import clark_evans_index as _clark_evans_index

    return _clark_evans_index(points, bounds=bounds)


def run_pipeline(
    spec: str | os.PathLike[str] | Mapping[str, Any],
    *,
    variables: Mapping[str, Any] | None = None,
    dry_run: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
    quarep_report_path: str | os.PathLike[str] | None = None,
    release_intermediates: bool = False,
):
    """Validate and execute a declarative pipeline headlessly."""
    from pyfiji.ext.pipeline import run_pipeline as _run_pipeline

    return _run_pipeline(
        spec,
        variables=variables,
        dry_run=dry_run,
        report_path=report_path,
        methods_path=methods_path,
        quarep_report_path=quarep_report_path,
        release_intermediates=release_intermediates,
    )


def load_pipeline(
    path_or_dict: str | os.PathLike[str] | Mapping[str, Any],
) -> dict[str, Any]:
    """Load a pipeline specification from a dict, `.json` file, or `.yaml`/`.yml` file."""
    from pyfiji.ext.pipeline import load_pipeline as _load_pipeline

    return _load_pipeline(path_or_dict)


def validate_pipeline(
    spec: str | os.PathLike[str] | Mapping[str, Any],
    *,
    variables: Mapping[str, Any] | None = None,
) -> list[str]:
    """Validate a pipeline spec and return a list of problem descriptions (empty if valid)."""
    from pyfiji.ext.pipeline import validate_pipeline as _validate_pipeline

    return _validate_pipeline(spec, variables=variables)


def optical_flow_lk(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    window_radius: int = 4,
    sigma: float = 1.0,
    tau: float = 1e-4,
) -> np.ndarray:
    """Compute dense single-scale Gaussian-windowed Lucas-Kanade optical flow `(2, H, W)`."""
    from pyfiji.ext.optical_flow import optical_flow_lk as _optical_flow_lk

    return _optical_flow_lk(
        frame0,
        frame1,
        window_radius=window_radius,
        sigma=sigma,
        tau=tau,
    )


def optical_flow_hs(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    alpha: float = 1.0,
    n_iter: int = 100,
    tol: float = 1e-4,
    sigma: float = 1.0,
) -> np.ndarray:
    """Compute dense Horn-Schunck variational optical flow `(2, H, W)` `(vy, vx)`."""
    from pyfiji.ext.optical_flow import optical_flow_hs as _optical_flow_hs

    return _optical_flow_hs(
        frame0,
        frame1,
        alpha=alpha,
        n_iter=n_iter,
        tol=tol,
        sigma=sigma,
    )


def optical_flow_pyramid(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    method: str = "lk",
    levels: int = 3,
    window_radius: int = 4,
    alpha: float = 1.0,
    n_iter: int = 50,
    warp_iters: int = 3,
    sigma: float = 1.0,
) -> np.ndarray:
    """Compute coarse-to-fine Gaussian pyramid optical flow `(2, H, W)` `(vy, vx)`."""
    from pyfiji.ext.optical_flow import optical_flow_pyramid as _optical_flow_pyramid

    return _optical_flow_pyramid(
        frame0,
        frame1,
        method=method,
        levels=levels,
        window_radius=window_radius,
        alpha=alpha,
        n_iter=n_iter,
        warp_iters=warp_iters,
        sigma=sigma,
    )


def piv_flow(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    block_size: int = 16,
    overlap: int = 8,
    search_radius: int | None = None,
    upsample: bool = True,
):
    """Compute block cross-correlation PIV over overlapping interrogation windows."""
    from pyfiji.ext.optical_flow import piv_flow as _piv_flow

    return _piv_flow(
        frame0,
        frame1,
        block_size=block_size,
        overlap=overlap,
        search_radius=search_radius,
        upsample=upsample,
    )


def warp_flow_2d(
    image: np.ndarray | ImagePlus,
    flow: np.ndarray,
    *,
    order: int = 1,
    mode: str = "edge",
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Pull-back dense displacement warp `out[y, x] = image(y + fy, x + fx)`."""
    from pyfiji.ext.optical_flow import warp_flow_2d as _warp_flow_2d

    return _warp_flow_2d(image, flow, order=order, mode=mode, cval=cval)


def flow_kinematics(
    flow: np.ndarray,
    *,
    pixel_size: float | tuple[float, float] = 1.0,
    dt: float = 1.0,
):
    """Compute physical velocity, divergence, curl, and strain invariants from 2D flow."""
    from pyfiji.ext.optical_flow import flow_kinematics as _flow_kinematics

    return _flow_kinematics(flow, pixel_size=pixel_size, dt=dt)


def register_elastic_stack(
    stack: np.ndarray | ImagePlus,
    *,
    reference_index: int = 0,
    method: str = "lk",
    levels: int = 3,
    window_radius: int = 4,
    alpha: float = 1.0,
    mode: str = "reference",
) -> tuple[np.ndarray | ImagePlus, np.ndarray]:
    """Elastically align a `(T, H, W)` stack or multi-slice `ImagePlus`."""
    from pyfiji.ext.optical_flow import register_elastic_stack as _register_elastic_stack

    t0 = time.perf_counter()
    res = _register_elastic_stack(
        stack,
        reference_index=reference_index,
        method=method,
        levels=levels,
        window_radius=window_radius,
        alpha=alpha,
        mode=mode,
    )
    _maybe_record_provenance(
        "register_elastic_stack",
        params={"reference_index": reference_index, "method": method, "levels": levels, "mode": mode},
        images=stack,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def fit_gaussian_emitter_2d(
    patch: np.ndarray,
    *,
    initial_sigma: float = 1.3,
    method: str = "lsq",
    pixel_size: float = 1.0,
    gain: float = 1.0,
    offset: float = 0.0,
    max_iter: int = 30,
    frame: int = 0,
):
    """Fit a 2D Gaussian PSF to a single ROI `patch` and return an `Emitter`."""
    from pyfiji.ext.smlm import fit_gaussian_emitter_2d as _fit_gaussian_emitter_2d

    return _fit_gaussian_emitter_2d(
        patch,
        initial_sigma=initial_sigma,
        method=method,
        pixel_size=pixel_size,
        gain=gain,
        offset=offset,
        max_iter=max_iter,
        frame=frame,
    )


def localize_emitters(
    data: np.ndarray | ImagePlus,
    *,
    sigma_psf: float = 1.3,
    threshold: float | None = None,
    threshold_factor: float = 3.0,
    fit_radius: int = 3,
    method: str = "lsq",
    pixel_size: float | None = None,
    gain: float = 1.0,
    offset: float = 0.0,
) -> list[Any]:
    """Detect and fit sub-pixel emitters across a 2D image, 3D stack, or `ImagePlus`."""
    from pyfiji.ext.smlm import localize_emitters as _localize_emitters

    t0 = time.perf_counter()
    res = _localize_emitters(
        data,
        sigma_psf=sigma_psf,
        threshold=threshold,
        threshold_factor=threshold_factor,
        fit_radius=fit_radius,
        method=method,
        pixel_size=pixel_size,
        gain=gain,
        offset=offset,
    )
    _maybe_record_provenance(
        "localize_emitters",
        params={"sigma_psf": sigma_psf, "method": method, "fit_radius": fit_radius},
        images=data,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def calibrate_astigmatism(
    bead_stack: np.ndarray | ImagePlus,
    z_positions: Sequence[float] | np.ndarray,
    *,
    sigma_psf: float = 1.3,
    fit_radius: int = 4,
    method: str = "lsq",
    threshold: float | None = None,
    threshold_factor: float = 4.0,
    gain: float = 1.0,
    offset: float = 0.0,
    z_unit: str = "nm",
    fit_higher_order: bool = True,
):
    """Calibrate 3D astigmatic PSF defocus curves `sigma_x(z), sigma_y(z)` from a bead z-stack."""
    from pyfiji.ext.smlm import calibrate_astigmatism as _calibrate_astigmatism

    return _calibrate_astigmatism(
        bead_stack,
        z_positions,
        sigma_psf=sigma_psf,
        fit_radius=fit_radius,
        method=method,
        threshold=threshold,
        threshold_factor=threshold_factor,
        gain=gain,
        offset=offset,
        z_unit=z_unit,
        fit_higher_order=fit_higher_order,
    )


def localize_emitters_3d(
    data: np.ndarray | ImagePlus,
    calibration: Any,
    *,
    sigma_psf: float = 1.3,
    threshold: float | None = None,
    threshold_factor: float = 3.0,
    fit_radius: int = 4,
    method: str = "lsq",
    pixel_size: float | None = None,
    gain: float = 1.0,
    offset: float = 0.0,
    max_z_residual: float | None = None,
) -> list[Any]:
    """Localize 3D astigmatic emitters and populate `z` and `uncertainty_z` via Huang (2008)."""
    from pyfiji.ext.smlm import localize_emitters_3d as _localize_emitters_3d

    return _localize_emitters_3d(
        data,
        calibration,
        sigma_psf=sigma_psf,
        threshold=threshold,
        threshold_factor=threshold_factor,
        fit_radius=fit_radius,
        method=method,
        pixel_size=pixel_size,
        gain=gain,
        offset=offset,
        max_z_residual=max_z_residual,
    )


def merge_blinking_emitters(
    emitters: Sequence[Any],
    *,
    max_distance: float = 1.0,
    max_off_frames: int = 1,
) -> list[Any]:
    """Merge multi-frame blinking detections within `max_distance` and `max_off_frames`."""
    from pyfiji.ext.smlm import merge_blinking_emitters as _merge_blinking_emitters

    return _merge_blinking_emitters(
        emitters,
        max_distance=max_distance,
        max_off_frames=max_off_frames,
    )


def correct_smlm_drift(
    emitters: Sequence[Any],
    *,
    n_bins: int = 5,
    pixel_size_hist: float = 0.25,
    max_shift: float = 10.0,
) -> tuple[list[Any], np.ndarray]:
    """Estimate and remove lateral stage drift via Redundant Cross-Correlation (RCC)."""
    from pyfiji.ext.smlm import correct_smlm_drift as _correct_smlm_drift

    return _correct_smlm_drift(
        emitters,
        n_bins=n_bins,
        pixel_size_hist=pixel_size_hist,
        max_shift=max_shift,
    )


def render_superres(
    emitters: Sequence[Any],
    *,
    shape: tuple[int, int] | None = None,
    pixel_size: float = 0.1,
    mode: str = "gaussian",
    fixed_sigma: float | None = None,
) -> np.ndarray:
    """Render localized `emitters` into a 2D `float32` super-resolution image."""
    from pyfiji.ext.smlm import render_superres as _render_superres

    return _render_superres(
        emitters,
        shape=shape,
        pixel_size=pixel_size,
        mode=mode,
        fixed_sigma=fixed_sigma,
    )


def fourier_ring_correlation(
    source_a: Sequence[Any] | np.ndarray,
    source_b: Sequence[Any] | np.ndarray | None = None,
    *,
    pixel_size: float = 0.1,
    shape: tuple[int, int] | None = None,
    threshold: float | str = "1/7",
    seed: int = 0,
):
    """Compute Fourier Ring Correlation (FRC) curve and resolution from half-images or emitters."""
    from pyfiji.ext.smlm import fourier_ring_correlation as _fourier_ring_correlation

    return _fourier_ring_correlation(
        source_a,
        source_b,
        pixel_size=pixel_size,
        shape=shape,
        threshold=threshold,
        seed=seed,
    )


def build_kymograph(
    stack: np.ndarray | ImagePlus,
    points: Sequence[tuple[float, float]] | np.ndarray | Roi,
    *,
    line_width: int = 1,
    step: float = 1.0,
    summary: str = "mean",
    coord_order: str = "yx",
) -> np.ndarray | ImagePlus:
    """Build a `(T, N_arc)` kymograph along a polyline or line ROI across all frames."""
    from pyfiji.ext.profiling import build_kymograph as _build_kymograph

    return _build_kymograph(
        stack,
        points,
        line_width=line_width,
        step=step,
        summary=summary,
        coord_order=coord_order,
    )


def estimate_kymograph_velocities(
    kymograph: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
    frame_interval: float = 1.0,
    sigma: float = 1.2,
    coherency_threshold: float = 0.3,
):
    """Estimate signed transport velocities `dx/dt` from a `(T, X)` kymograph via structure tensor."""
    from pyfiji.ext.profiling import (
        estimate_kymograph_velocities as _estimate_kymograph_velocities,
    )

    return _estimate_kymograph_velocities(
        kymograph,
        pixel_size=pixel_size,
        frame_interval=frame_interval,
        sigma=sigma,
        coherency_threshold=coherency_threshold,
    )


def radial_profile(
    image: np.ndarray | ImagePlus,
    *,
    center: tuple[float, float] | None = None,
    max_radius: float | None = None,
    bin_width: float = 1.0,
    pixel_size: float = 1.0,
    statistic: str = "mean",
):
    """Compute a radially binned profile around `center` in `(y, x)` coordinates."""
    from pyfiji.ext.profiling import radial_profile as _radial_profile

    return _radial_profile(
        image,
        center=center,
        max_radius=max_radius,
        bin_width=bin_width,
        pixel_size=pixel_size,
        statistic=statistic,
    )


def azimuthal_profile(
    image: np.ndarray | ImagePlus,
    *,
    center: tuple[float, float] | None = None,
    r_min: float = 0.0,
    r_max: float | None = None,
    n_bins: int = 36,
    degrees: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute mean intensity as a function of azimuthal angle in `[r_min, r_max]`."""
    from pyfiji.ext.profiling import azimuthal_profile as _azimuthal_profile

    return _azimuthal_profile(
        image,
        center=center,
        r_min=r_min,
        r_max=r_max,
        n_bins=n_bins,
        degrees=degrees,
    )


def structure_tensor_orientation(
    data: np.ndarray | ImagePlus,
    *,
    sigma: float = 1.5,
    gradient_sigma: float = 0.5,
    degrees: bool = False,
):
    """Compute local 2D or 3D structure-tensor orientation, coherency, and energy."""
    from pyfiji.ext.profiling import (
        structure_tensor_orientation as _structure_tensor_orientation,
    )

    return _structure_tensor_orientation(
        data,
        sigma=sigma,
        gradient_sigma=gradient_sigma,
        degrees=degrees,
    )


def directionality_histogram(
    image_or_field: np.ndarray | ImagePlus | Any,
    *,
    n_bins: int = 90,
    sigma: float = 1.5,
    weight_by_coherency: bool = True,
):
    """Compute a weighted orientation histogram over `[-90, 90)` degrees and nematic order metrics."""
    from pyfiji.ext.profiling import (
        directionality_histogram as _directionality_histogram,
    )

    return _directionality_histogram(
        image_or_field,
        n_bins=n_bins,
        sigma=sigma,
        weight_by_coherency=weight_by_coherency,
    )


def make_isotropic_3d(
    volume: np.ndarray | ImagePlus,
    *,
    voxel_size: tuple[float, float, float] | None = None,
    target_voxel_size: float | None = None,
    order: int = 1,
) -> np.ndarray | ImagePlus:
    """Resample an anisotropic 3D volume to isotropic voxel spacing `target_voxel_size`."""
    from pyfiji.ext.volumes import make_isotropic_3d as _make_isotropic_3d

    return _make_isotropic_3d(
        volume,
        voxel_size=voxel_size,
        target_voxel_size=target_voxel_size,
        order=order,
    )


def resample_volume_3d(
    volume: np.ndarray | ImagePlus,
    *,
    scale_factors: tuple[float, float, float] | None = None,
    output_shape: tuple[int, int, int] | None = None,
    target_spacing: tuple[float, float, float] | None = None,
    order: int = 1,
    mode: str = "edge",
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Pure-NumPy 3D trilinear (`order=1`) or nearest (`order=0`) resampling."""
    from pyfiji.ext.volumes import resample_volume_3d as _resample_volume_3d

    return _resample_volume_3d(
        volume,
        scale_factors=scale_factors,
        output_shape=output_shape,
        target_spacing=target_spacing,
        order=order,
        mode=mode,
        cval=cval,
    )


def extract_ortho_slices(
    volume: np.ndarray | ImagePlus,
    *,
    position: tuple[int, int, int] | None = None,
    isotropic: bool = False,
    voxel_size: tuple[float, float, float] | None = None,
):
    """Extract orthogonal `xy` `(H, W)`, `xz` `(Z, W)`, and `yz` `(H, Z)` slices at `position`."""
    from pyfiji.ext.volumes import extract_ortho_slices as _extract_ortho_slices

    return _extract_ortho_slices(
        volume,
        position=position,
        isotropic=isotropic,
        voxel_size=voxel_size,
    )


def compose_ortho_view(
    volume: np.ndarray | ImagePlus,
    *,
    position: tuple[int, int, int] | None = None,
    gap: int = 4,
    crosshair: bool = True,
    isotropic: bool = True,
    voxel_size: tuple[float, float, float] | None = None,
    gap_value: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Compose a 2D orthogonal-view layout placing `xy`, `yz`, and `xz` slices."""
    from pyfiji.ext.volumes import compose_ortho_view as _compose_ortho_view

    return _compose_ortho_view(
        volume,
        position=position,
        gap=gap,
        crosshair=crosshair,
        isotropic=isotropic,
        voxel_size=voxel_size,
        gap_value=gap_value,
    )


def project_volume_3d(
    volume: np.ndarray | ImagePlus,
    *,
    angle_deg: float = 0.0,
    axis: str = "y",
    mode: str = "max",
    voxel_size: tuple[float, float, float] | None = None,
    order: int = 1,
) -> np.ndarray | ImagePlus:
    """3D angled volume rotation and ray projection around `axis` (`"x"`, `"y"`, or `"z"`)."""
    from pyfiji.ext.volumes import project_volume_3d as _project_volume_3d

    return _project_volume_3d(
        volume,
        angle_deg=angle_deg,
        axis=axis,
        mode=mode,
        voxel_size=voxel_size,
        order=order,
    )


def depth_coded_projection(
    volume: np.ndarray | ImagePlus,
    *,
    colormap: str = "fire",
    mode: str = "max",
) -> np.ndarray | ImagePlus:
    """Create a Z-depth color-coded `(H, W, 3)` `uint8` RGB (or `COLOR_RGB` `ImagePlus`) projection."""
    from pyfiji.ext.volumes import depth_coded_projection as _depth_coded_projection

    return _depth_coded_projection(volume, colormap=colormap, mode=mode)


def reslice_oblique_3d(
    volume: np.ndarray | ImagePlus,
    *,
    origin: tuple[float, float, float],
    normal: tuple[float, float, float],
    output_shape: tuple[int, int] = (64, 64),
    spacing: float = 1.0,
    up_hint: tuple[float, float, float] | None = None,
    order: int = 1,
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Extract an arbitrary oblique 2D plane through `origin` perpendicular to `normal`."""
    from pyfiji.ext.volumes import reslice_oblique_3d as _reslice_oblique_3d

    return _reslice_oblique_3d(
        volume,
        origin=origin,
        normal=normal,
        output_shape=output_shape,
        spacing=spacing,
        up_hint=up_hint,
        order=order,
        cval=cval,
    )


def bilateral_filter_2d(
    image: np.ndarray | ImagePlus,
    *,
    sigma_spatial: float = 2.0,
    sigma_range: float | None = None,
    radius: int | None = None,
) -> np.ndarray | ImagePlus:
    """Edge-preserving 2D bilateral smoother for `np.ndarray` or `ImagePlus`."""
    from pyfiji.ext.denoise import bilateral_filter_2d as _bilateral_filter_2d

    return _bilateral_filter_2d(
        image,
        sigma_spatial=sigma_spatial,
        sigma_range=sigma_range,
        radius=radius,
    )


def anisotropic_diffusion_2d(
    image: np.ndarray | ImagePlus,
    *,
    n_iter: int = 15,
    kappa: float = 20.0,
    gamma: float = 0.15,
    option: int = 1,
) -> np.ndarray | ImagePlus:
    """Perona-Malik 2D anisotropic diffusion for `np.ndarray` or `ImagePlus`."""
    from pyfiji.ext.denoise import anisotropic_diffusion_2d as _anisotropic_diffusion_2d

    return _anisotropic_diffusion_2d(
        image,
        n_iter=n_iter,
        kappa=kappa,
        gamma=gamma,
        option=option,
    )


def non_local_means_2d(
    image: np.ndarray | ImagePlus,
    *,
    patch_radius: int = 2,
    search_radius: int = 5,
    h: float | None = None,
    sigma: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Fast vectorized 2D non-local means denoiser for `np.ndarray` or `ImagePlus`."""
    from pyfiji.ext.denoise import non_local_means_2d as _non_local_means_2d

    return _non_local_means_2d(
        image,
        patch_radius=patch_radius,
        search_radius=search_radius,
        h=h,
        sigma=sigma,
    )


def anscombe_denoise(
    image: np.ndarray | ImagePlus,
    *,
    gain: float = 1.0,
    read_noise: float = 0.0,
    baseline: float = 0.0,
    method: str = "nlm",
    h: float = 1.0,
    sigma_spatial: float = 1.5,
) -> np.ndarray | ImagePlus:
    """Poisson-Gaussian denoising via Generalized Anscombe VST and Makitalo-Foi inverse."""
    from pyfiji.ext.denoise import anscombe_denoise as _anscombe_denoise

    return _anscombe_denoise(
        image,
        gain=gain,
        read_noise=read_noise,
        baseline=baseline,
        method=method,
        h=h,
        sigma_spatial=sigma_spatial,
    )


def extended_depth_of_field(
    stack: np.ndarray | ImagePlus,
    *,
    method: str = "laplacian",
    window_size: int = 5,
    temperature: float | None = None,
    smooth_height_sigma: float = 1.0,
) -> tuple[np.ndarray | ImagePlus, np.ndarray]:
    """Fuse a multi-focus `(Z, H, W)` stack or `ImagePlus` into an all-in-focus image and height map."""
    from pyfiji.ext.denoise import extended_depth_of_field as _extended_depth_of_field

    return _extended_depth_of_field(
        stack,
        method=method,
        window_size=window_size,
        temperature=temperature,
        smooth_height_sigma=smooth_height_sigma,
    )


def correct_bleaching(
    data: ImagePlus | np.ndarray,
    *,
    method: str = "exponential",
    offset: float = 0.0,
    background: float = 0.0,
    clip: bool = True,
):
    """Correct photobleaching intensity decay across time-lapse frames."""
    from pyfiji.ext.timeseries import correct_bleaching as _correct_bleaching

    return _correct_bleaching(
        data,
        method=method,
        offset=offset,
        background=background,
        clip=clip,
    )


def deflicker_stack(
    data: ImagePlus | np.ndarray,
    *,
    mode: str = "multiplicative",
    smooth_window: int = 5,
    robust: bool = True,
) -> np.ndarray | ImagePlus:
    """Stabilize frame-to-frame excitation flicker against a smoothed temporal baseline."""
    from pyfiji.ext.timeseries import deflicker_stack as _deflicker_stack

    return _deflicker_stack(
        data,
        mode=mode,
        smooth_window=smooth_window,
        robust=robust,
    )


def extract_roi_traces(
    data: ImagePlus | np.ndarray,
    rois: Sequence[Roi] | np.ndarray,
    *,
    neuropil_radius: int = 0,
    neuropil_gap: int = 2,
    neuropil_factor: float = 0.7,
    statistic: str = "mean",
    channel: int | None = None,
) -> dict[str, np.ndarray]:
    """Extract raw and optional annular neuropil-corrected fluorescence traces per ROI."""
    from pyfiji.ext.timeseries import extract_roi_traces as _extract_roi_traces

    return _extract_roi_traces(
        data,
        rois,
        neuropil_radius=neuropil_radius,
        neuropil_gap=neuropil_gap,
        neuropil_factor=neuropil_factor,
        statistic=statistic,
        channel=channel,
    )


def compute_dff(
    traces: np.ndarray | Sequence[float],
    *,
    method: str = "rolling_percentile",
    window: int = 31,
    percentile: float = 15.0,
    baseline_frames: slice | int | Sequence[int] | np.ndarray | None = None,
    smooth_f0_window: int = 0,
    eps: float = 1e-9,
    return_zscore: bool = False,
) -> dict[str, np.ndarray]:
    """Compute baseline `F0` and fractional fluorescence change `dF/F0 = (F - F0) / F0`."""
    from pyfiji.ext.timeseries import compute_dff as _compute_dff

    return _compute_dff(
        traces,
        method=method,
        window=window,
        percentile=percentile,
        baseline_frames=baseline_frames,
        smooth_f0_window=smooth_f0_window,
        eps=eps,
        return_zscore=return_zscore,
    )


def detect_transients(
    traces: np.ndarray | Sequence[float],
    *,
    onset_sigma: float = 3.0,
    offset_sigma: float = 1.0,
    min_duration: int = 2,
    min_separation: int = 2,
    frame_rate_hz: float = 1.0,
):
    """Detect transient events using MAD noise estimation and hysteresis thresholding."""
    from pyfiji.ext.timeseries import detect_transients as _detect_transients

    return _detect_transients(
        traces,
        onset_sigma=onset_sigma,
        offset_sigma=offset_sigma,
        min_duration=min_duration,
        min_separation=min_separation,
        frame_rate_hz=frame_rate_hz,
    )


def deconvolve_calcium_ar1(
    traces: np.ndarray | Sequence[float],
    *,
    gamma: float | None = None,
    decay_tau_frames: float | None = None,
    lam: float = 0.1,
    max_iter: int = 200,
    nonneg: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Deconvolve AR(1) calcium traces into denoised calcium and inferred spike trains."""
    from pyfiji.ext.timeseries import deconvolve_calcium_ar1 as _deconvolve_calcium_ar1

    return _deconvolve_calcium_ar1(
        traces,
        gamma=gamma,
        decay_tau_frames=decay_tau_frames,
        lam=lam,
        max_iter=max_iter,
        nonneg=nonneg,
    )


def correlate_traces(
    traces: np.ndarray | Sequence[float] | Sequence[Sequence[float]],
    *,
    max_lag: int = 0,
    demean: bool = True,
) -> dict[str, np.ndarray]:
    """Compute zero-lag Pearson correlation and optional lagged cross-correlation matrices."""
    from pyfiji.ext.timeseries import correlate_traces as _correlate_traces

    return _correlate_traces(
        traces,
        max_lag=max_lag,
        demean=demean,
    )


def rgb_to_optical_density(
    image: np.ndarray | ImagePlus,
    *,
    white_level: float = 255.0,
    eps: float = 1.0,
) -> np.ndarray:
    """Convert `(H, W, 3)` RGB array or `COLOR_RGB` `ImagePlus` to Beer-Lambert optical density."""
    from pyfiji.ext.pathology import rgb_to_optical_density as _rgb_to_optical_density

    return _rgb_to_optical_density(
        image,
        white_level=white_level,
        eps=eps,
    )


def optical_density_to_rgb(
    od: np.ndarray,
    *,
    white_level: float = 255.0,
    dtype: str | np.dtype = "uint8",
) -> np.ndarray:
    """Convert `(H, W, 3)` optical density array back to clipped RGB intensities."""
    from pyfiji.ext.pathology import optical_density_to_rgb as _optical_density_to_rgb

    return _optical_density_to_rgb(
        od,
        white_level=white_level,
        dtype=dtype,
    )


def unmix_stains(
    image: np.ndarray | ImagePlus,
    *,
    stain: str = "H&E",
    stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
    nonneg: bool = False,
):
    """Deconvolve brightfield RGB image into stain concentrations using Ruifrok & Johnston OD vectors."""
    from pyfiji.ext.pathology import unmix_stains as _unmix_stains

    return _unmix_stains(
        image,
        stain=stain,
        stain_matrix=stain_matrix,
        white_level=white_level,
        nonneg=nonneg,
    )


def reconstruct_stain_rgb(
    stain_concentration: np.ndarray,
    stain_vector: np.ndarray | Sequence[float],
    *,
    white_level: float = 255.0,
) -> np.ndarray:
    """Render an isolated single-stain `(H, W)` concentration channel as `(H, W, 3)` `uint8` RGB."""
    from pyfiji.ext.pathology import reconstruct_stain_rgb as _reconstruct_stain_rgb

    return _reconstruct_stain_rgb(
        stain_concentration,
        stain_vector,
        white_level=white_level,
    )


def estimate_stain_vectors_macenko(
    image: np.ndarray | ImagePlus,
    *,
    white_level: float = 255.0,
    od_threshold: float = 0.15,
    alpha: float = 1.0,
) -> np.ndarray:
    """Estimate dominant 2-stain OD vectors + orthogonal 3rd vector via Macenko SVD angular percentiles."""
    from pyfiji.ext.pathology import (
        estimate_stain_vectors_macenko as _estimate_stain_vectors_macenko,
    )

    return _estimate_stain_vectors_macenko(
        image,
        white_level=white_level,
        od_threshold=od_threshold,
        alpha=alpha,
    )


def normalize_stain_macenko(
    source: np.ndarray | ImagePlus,
    *,
    reference: np.ndarray | ImagePlus | None = None,
    target_vectors: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
    od_threshold: float = 0.15,
    alpha: float = 1.0,
    return_image_plus: bool = False,
) -> np.ndarray | ImagePlus:
    """Normalize source brightfield stain colors and intensities using Macenko decomposition."""
    from pyfiji.ext.pathology import normalize_stain_macenko as _normalize_stain_macenko

    return _normalize_stain_macenko(
        source,
        reference=reference,
        target_vectors=target_vectors,
        white_level=white_level,
        od_threshold=od_threshold,
        alpha=alpha,
        return_image_plus=return_image_plus,
    )


def normalize_color_reinhard(
    source: np.ndarray | ImagePlus,
    reference: np.ndarray | ImagePlus,
    *,
    mask: np.ndarray | ImagePlus | tuple[Any, Any] | None = None,
    return_image_plus: bool = False,
) -> np.ndarray | ImagePlus:
    """Match color statistics in Ruderman `l-alpha-beta` space from `source` to `reference`."""
    from pyfiji.ext.pathology import (
        normalize_color_reinhard as _normalize_color_reinhard,
    )

    return _normalize_color_reinhard(
        source,
        reference,
        mask=mask,
        return_image_plus=return_image_plus,
    )


def segment_tissue_foreground(
    image: np.ndarray | ImagePlus,
    *,
    saturation_min: float = 0.05,
    brightness_max: float = 235.0,
    min_od: float = 0.05,
    min_area: int = 64,
) -> np.ndarray:
    """Segment brightfield tissue foreground mask via Otsu + OD/brightness/saturation gating."""
    from pyfiji.ext.pathology import (
        segment_tissue_foreground as _segment_tissue_foreground,
    )

    return _segment_tissue_foreground(
        image,
        saturation_min=saturation_min,
        brightness_max=brightness_max,
        min_od=min_od,
        min_area=min_area,
    )


def quantify_stain_hscore(
    image: np.ndarray | ImagePlus,
    nuclei_labels: np.ndarray | ImagePlus,
    *,
    stain: str = "H-DAB",
    target_stain_index: int = 1,
    thresholds: tuple[float, float, float] | Sequence[float] = (0.15, 0.35, 0.60),
    stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
):
    """Quantify per-nucleus target stain OD and clinical H-score (0..300) over `nuclei_labels`."""
    from pyfiji.ext.pathology import quantify_stain_hscore as _quantify_stain_hscore

    return _quantify_stain_hscore(
        image,
        nuclei_labels,
        stain=stain,
        target_stain_index=target_stain_index,
        thresholds=thresholds,
        stain_matrix=stain_matrix,
        white_level=white_level,
    )


def local_thickness_2d(
    mask: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float] | list[float] | float | None = None,
    min_radius: float = 0.0,
) -> np.ndarray:
    """Compute 2D Hildebrand & Rüegsegger (1997) maximal-inscribed-disk diameter map."""
    from pyfiji.ext.morphometry import local_thickness_2d as _local_thickness_2d

    return _local_thickness_2d(
        mask,
        spacing=spacing,
        min_radius=min_radius,
    )


def local_thickness_3d(
    volume: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float, float] | list[float] | float | None = None,
    min_radius: float = 0.0,
) -> np.ndarray:
    """Compute 3D Hildebrand & Rüegsegger (1997) maximal-inscribed-sphere diameter map."""
    from pyfiji.ext.morphometry import local_thickness_3d as _local_thickness_3d

    return _local_thickness_3d(
        volume,
        spacing=spacing,
        min_radius=min_radius,
    )


def euler_characteristic(
    mask: np.ndarray | ImagePlus,
    *,
    connectivity: int | None = None,
) -> int:
    """Compute exact 2D (4 or 8) or 3D (6 or 26) Euler-Poincaré characteristic `chi`."""
    from pyfiji.ext.morphometry import euler_characteristic as _euler_characteristic

    return _euler_characteristic(mask, connectivity=connectivity)


def trabecular_metrics(
    volume: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float, float] | list[float] | float | None = None,
    roi_mask: np.ndarray | None = None,
):
    """Compute 3D trabecular morphometry, topology, thickness, spacing, and anisotropy metrics."""
    from pyfiji.ext.morphometry import trabecular_metrics as _trabecular_metrics

    return _trabecular_metrics(
        volume,
        spacing=spacing,
        roi_mask=roi_mask,
    )


def anisotropy_mil(
    mask: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, ...] | list[float] | float | None = None,
    n_orientations: int = 26,
) -> dict[str, Any]:
    """Estimate Mean Intercept Length (MIL) stereology and quadratic fabric tensor eigenanalysis."""
    from pyfiji.ext.morphometry import anisotropy_mil as _anisotropy_mil

    return _anisotropy_mil(
        mask,
        spacing=spacing,
        n_orientations=n_orientations,
    )


def sholl_analysis(
    mask: np.ndarray | ImagePlus,
    *,
    origin: tuple[float, ...] | list[float] | None = None,
    r_min: float | None = None,
    r_max: float | None = None,
    r_step: float = 2.0,
    soma_radius: float = 0.0,
    spacing: tuple[float, ...] | list[float] | float | None = None,
):
    """Perform 2D or 3D concentric-shell Sholl arborization analysis."""
    from pyfiji.ext.morphometry import sholl_analysis as _sholl_analysis

    return _sholl_analysis(
        mask,
        origin=origin,
        r_min=r_min,
        r_max=r_max,
        r_step=r_step,
        soma_radius=soma_radius,
        spacing=spacing,
    )


def fractal_lacunarity(
    mask: np.ndarray | ImagePlus,
    *,
    box_sizes: Sequence[int] | np.ndarray | None = None,
    min_box: int = 2,
    max_box: int | None = None,
    num_scales: int = 8,
):
    """Compute 2D/3D box-counting fractal dimension and integral-image gliding-box lacunarity."""
    from pyfiji.ext.morphometry import fractal_lacunarity as _fractal_lacunarity

    return _fractal_lacunarity(
        mask,
        box_sizes=box_sizes,
        min_box=min_box,
        max_box=max_box,
        num_scales=num_scales,
    )


def extract_pixel_features_2d(
    image: ImagePlus | np.ndarray,
    *,
    sigmas: Sequence[float] = (1.0, 2.0, 4.0),
    features: Sequence[str] = (
        "gaussian",
        "gradient",
        "laplacian",
        "dog",
        "hessian",
        "structure",
    ),
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Extract a multi-scale 2D feature stack `(F, H, W)` (`float32`) and feature names."""
    from pyfiji.ext.classify import (
        extract_pixel_features_2d as _extract_pixel_features_2d,
    )

    return _extract_pixel_features_2d(
        image,
        sigmas=sigmas,
        features=features,
    )


def extract_pixel_features_3d(
    volume: ImagePlus | np.ndarray,
    *,
    sigmas: Sequence[float] = (1.0, 2.0),
    features: Sequence[str] = (
        "gaussian",
        "gradient",
        "laplacian",
        "dog",
        "hessian",
        "structure",
    ),
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Extract a multi-scale 3D feature stack `(F, Z, H, W)` (`float32`) and feature names."""
    from pyfiji.ext.classify import (
        extract_pixel_features_3d as _extract_pixel_features_3d,
    )

    return _extract_pixel_features_3d(
        volume,
        sigmas=sigmas,
        features=features,
    )


def train_pixel_classifier(
    image: ImagePlus | np.ndarray,
    labels: ImagePlus | np.ndarray | Mapping[str | int, Any],
    *,
    sigmas: Sequence[float] = (1.0, 2.0, 4.0),
    features: Sequence[str] = (
        "gaussian",
        "gradient",
        "laplacian",
        "dog",
        "hessian",
        "structure",
    ),
    n_trees: int = 25,
    max_depth: int = 8,
    min_samples_leaf: int = 5,
    max_samples_per_class: int | None = 2000,
    class_names: Sequence[str] | Mapping[int, str] | None = None,
    seed: int = 42,
):
    """Train a Random Forest pixel classifier from sparse 2D/3D scribbles or `Roi`s."""
    from pyfiji.ext.classify import train_pixel_classifier as _train_pixel_classifier

    t0 = time.perf_counter()
    res = _train_pixel_classifier(
        image,
        labels,
        sigmas=sigmas,
        features=features,
        n_trees=n_trees,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        max_samples_per_class=max_samples_per_class,
        class_names=class_names,
        seed=seed,
    )
    _maybe_record_provenance(
        "train_pixel_classifier",
        params={"sigmas": tuple(sigmas), "n_trees": n_trees, "max_depth": max_depth},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def predict_pixel_probabilities(
    model: Any,
    image: ImagePlus | np.ndarray,
    *,
    batch_rows: int | None = None,
) -> np.ndarray:
    """Predict per-pixel class probabilities `(K, H, W)` or `(K, Z, H, W)` (`float32`)."""
    from pyfiji.ext.classify import (
        predict_pixel_probabilities as _predict_pixel_probabilities,
    )

    t0 = time.perf_counter()
    res = _predict_pixel_probabilities(
        model,
        image,
        batch_rows=batch_rows,
    )
    _maybe_record_provenance(
        "predict_pixel_probabilities",
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def predict_pixel_labels(
    model: Any,
    image: ImagePlus | np.ndarray,
    *,
    min_confidence: float = 0.0,
) -> np.ndarray:
    """Predict argmax pixel label map (`int32`), masking predictions below `min_confidence` to `0`."""
    from pyfiji.ext.classify import predict_pixel_labels as _predict_pixel_labels

    t0 = time.perf_counter()
    res = _predict_pixel_labels(
        model,
        image,
        min_confidence=min_confidence,
    )
    _maybe_record_provenance(
        "predict_pixel_labels",
        params={"min_confidence": min_confidence},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def train_object_classifier(
    table_or_rows: ResultsTable | Sequence[Mapping[str, Any]],
    labels: Sequence[Any] | np.ndarray,
    *,
    feature_columns: Sequence[str] | None = None,
    n_trees: int = 30,
    max_depth: int = 6,
    min_samples_leaf: int = 2,
    seed: int = 42,
):
    """Train a Random Forest object classifier from a `ResultsTable` or sequence of dicts."""
    from pyfiji.ext.classify import train_object_classifier as _train_object_classifier

    return _train_object_classifier(
        table_or_rows,
        labels,
        feature_columns=feature_columns,
        n_trees=n_trees,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        seed=seed,
    )


def predict_object_classes(
    model: Any,
    table_or_rows: ResultsTable | Sequence[Mapping[str, Any]],
    *,
    return_probabilities: bool = False,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Predict object class labels (and optional probabilities) on tabular measurements."""
    from pyfiji.ext.classify import predict_object_classes as _predict_object_classes

    return _predict_object_classes(
        model,
        table_or_rows,
        return_probabilities=return_probabilities,
    )


def classifier_to_json(
    model: Any,
    path: str | pathlib.Path | None = None,
) -> str:
    """Serialize a `PixelClassifierModel` or `ObjectClassifierModel` to clean JSON text."""
    from pyfiji.ext.classify import classifier_to_json as _classifier_to_json

    return _classifier_to_json(model, path=path)


def classifier_from_json(
    source: str | pathlib.Path,
):
    """Deserialize a `PixelClassifierModel` or `ObjectClassifierModel` from JSON text or a path."""
    from pyfiji.ext.classify import classifier_from_json as _classifier_from_json

    return _classifier_from_json(source)


def bandpass_filter_2d(
    image: np.ndarray | ImagePlus,
    *,
    filter_large: float = 40.0,
    filter_small: float = 3.0,
    suppress_stripes: str = "none",
    tolerance_pct: float = 5.0,
    autoscale: bool = True,
    pad_mode: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Smooth 2D Gaussian FFT bandpass filter with optional directional stripe suppression."""
    from pyfiji.ext.fourier import bandpass_filter_2d as _bandpass_filter_2d

    return _bandpass_filter_2d(
        image,
        filter_large=filter_large,
        filter_small=filter_small,
        suppress_stripes=suppress_stripes,
        tolerance_pct=tolerance_pct,
        autoscale=autoscale,
        pad_mode=pad_mode,
    )


def destripe_fourier_2d(
    image: np.ndarray | ImagePlus,
    *,
    angle_deg: float = 0.0,
    sigma_perp: float = 3.0,
    sigma_parallel: float = 0.5,
    dc_protect: float = 2.0,
    pad_mode: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Suppress directional curtain or illumination stripes via a rotated Gaussian wedge notch."""
    from pyfiji.ext.fourier import destripe_fourier_2d as _destripe_fourier_2d

    return _destripe_fourier_2d(
        image,
        angle_deg=angle_deg,
        sigma_perp=sigma_perp,
        sigma_parallel=sigma_parallel,
        dc_protect=dc_protect,
        pad_mode=pad_mode,
    )


def atrous_decompose_2d(
    image: np.ndarray | ImagePlus,
    *,
    scales: int = 4,
) -> tuple[list[np.ndarray], np.ndarray]:
    """Compute the B3-spline isotropic undecimated *à trous* wavelet transform."""
    from pyfiji.ext.fourier import atrous_decompose_2d as _atrous_decompose_2d

    return _atrous_decompose_2d(image, scales=scales)


def atrous_reconstruct_2d(
    details: Sequence[np.ndarray],
    residual: np.ndarray,
) -> np.ndarray:
    """Reconstruct a 2D array from *à trous* `(details, residual)` planes."""
    from pyfiji.ext.fourier import atrous_reconstruct_2d as _atrous_reconstruct_2d

    return _atrous_reconstruct_2d(details, residual)


def wavelet_denoise_2d(
    image: np.ndarray | ImagePlus,
    *,
    scales: int = 4,
    k_sigma: float = 3.0,
    mode: str = "soft",
    preserve_scales: Sequence[int] | None = None,
) -> np.ndarray | ImagePlus:
    """Denoise a 2D image or `ImagePlus` using MAD *à trous* wavelet thresholding."""
    from pyfiji.ext.fourier import wavelet_denoise_2d as _wavelet_denoise_2d

    return _wavelet_denoise_2d(
        image,
        scales=scales,
        k_sigma=k_sigma,
        mode=mode,
        preserve_scales=preserve_scales,
    )


def gabor_filter_bank_2d(
    image: np.ndarray | ImagePlus,
    *,
    orientations: int = 8,
    wavelengths: Sequence[float] = (4.0, 8.0, 16.0),
    aspect_ratio: float = 0.5,
    bandwidth: float = 1.0,
) -> dict[str, np.ndarray]:
    """Evaluate an oriented multi-wavelength 2D complex Gabor filter bank via FFT convolution."""
    from pyfiji.ext.fourier import gabor_filter_bank_2d as _gabor_filter_bank_2d

    return _gabor_filter_bank_2d(
        image,
        orientations=orientations,
        wavelengths=wavelengths,
        aspect_ratio=aspect_ratio,
        bandwidth=bandwidth,
    )


def compute_phasor(
    stack: np.ndarray | ImagePlus,
    *,
    harmonic: int = 1,
    frequency_mhz: float | None = 80.0,
    calibration_phase_rad: float = 0.0,
    calibration_mod: float = 1.0,
    background: float | np.ndarray = 0.0,
    min_intensity: float = 0.0,
    axis: int = 0,
):
    """Compute calibrated discrete Fourier harmonic phasor coordinates `(G, S)` and lifetimes."""
    from pyfiji.ext.fourier import compute_phasor as _compute_phasor

    return _compute_phasor(
        stack,
        harmonic=harmonic,
        frequency_mhz=frequency_mhz,
        calibration_phase_rad=calibration_phase_rad,
        calibration_mod=calibration_mod,
        background=background,
        min_intensity=min_intensity,
        axis=axis,
    )


def select_phasor_region(
    phasor: Any,
    *,
    center_g: float,
    center_s: float,
    radius: float,
) -> np.ndarray:
    """Return a boolean pixel mask selecting pixels inside a circular `(G, S)` phasor gate."""
    from pyfiji.ext.fourier import select_phasor_region as _select_phasor_region

    return _select_phasor_region(
        phasor,
        center_g=center_g,
        center_s=center_s,
        radius=radius,
    )


def retrieve_phase_tie(
    below_focus: np.ndarray | ImagePlus,
    in_focus: np.ndarray | ImagePlus,
    above_focus: np.ndarray | ImagePlus,
    *,
    dz: float,
    wavelength_um: float = 0.55,
    pixel_size_um: float = 0.5,
    regularization: float = 1e-2,
    min_intensity: float = 1e-3,
) -> np.ndarray:
    """Retrieve quantitative phase from a 3-plane defocus stack via the TIE Poisson solver."""
    from pyfiji.ext.fourier import retrieve_phase_tie as _retrieve_phase_tie

    return _retrieve_phase_tie(
        below_focus,
        in_focus,
        above_focus,
        dz=dz,
        wavelength_um=wavelength_um,
        pixel_size_um=pixel_size_um,
        regularization=regularization,
        min_intensity=min_intensity,
    )


def split_channels(imp: ImagePlus) -> list[ImagePlus]:
    """Split a multi-channel or `COLOR_RGB` `ImagePlus` into single-channel `ImagePlus` objects."""
    from pyfiji.ext.volumes import split_channels as _split_channels

    return _split_channels(imp)


def merge_channels(
    channels: Sequence[ImagePlus | np.ndarray],
    *,
    channel_names: Sequence[str | None] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    mode: str = "composite",
    title: str = "Merged",
) -> ImagePlus:
    """Merge single-channel `ImagePlus` or 2D/3D/4D arrays into a calibrated `CompositeImage`."""
    from pyfiji.ext.volumes import merge_channels as _merge_channels

    return _merge_channels(
        channels,
        channel_names=channel_names,
        colors=colors,
        display_ranges=display_ranges,
        mode=mode,
        title=title,
    )


def slice_hyperstack(
    imp: ImagePlus,
    *,
    c: int | slice | Sequence[int] | None = None,
    z: int | slice | Sequence[int] | None = None,
    t: int | slice | Sequence[int] | None = None,
    copy: bool = True,
) -> ImagePlus:
    """Slice a hyperstack along `(C, Z, T)` while updating LUTs, channel names, and Calibration."""
    from pyfiji.ext.volumes import slice_hyperstack as _slice_hyperstack

    return _slice_hyperstack(imp, c=c, z=z, t=t, copy=copy)


def project_hyperstack(
    imp: ImagePlus,
    *,
    axis: str = "z",
    method: str = "max",
    start: int | None = None,
    stop: int | None = None,
) -> ImagePlus:
    """Project a 5D hyperstack along `'z'` or `'t'` across all `(C, remaining T/Z)`."""
    from pyfiji.ext.volumes import project_hyperstack as _project_hyperstack

    return _project_hyperstack(imp, axis=axis, method=method, start=start, stop=stop)


def apply_tiled(
    image: np.ndarray | ImagePlus,
    fn: Callable[[np.ndarray], np.ndarray],
    *,
    tile_size: int | Sequence[int] = 512,
    overlap: int | Sequence[int] = 32,
    blend: str = "crop",
    dtype: Any = None,
    out_path: str | os.PathLike[str] | None = None,
    zarr_format: int = 2,
    pyramid_levels: int = 1,
    downsample_mode: str = "mean",
    chunks: tuple[int, ...] | None = None,
    shards: tuple[int, ...] | None = None,
) -> np.ndarray | ImagePlus | pathlib.Path:
    """Apply `fn(tile)` over overlapping 2D/3D tiles of a NumPy array or (virtual) `ImagePlus`."""
    from pyfiji.ext.volumes import apply_tiled as _apply_tiled

    extra_kwargs: dict[str, Any] = {}
    if out_path is not None:
        extra_kwargs["out_path"] = out_path
    return _apply_tiled(
        image,
        fn,
        tile_size=tile_size,
        overlap=overlap,
        blend=blend,
        dtype=dtype,
        zarr_format=zarr_format,
        pyramid_levels=pyramid_levels,
        downsample_mode=downsample_mode,
        chunks=chunks,
        shards=shards,
        **extra_kwargs,
    )


def inspect_metadata(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Inspect image or OME-Zarr store metadata without opening a GUI or loading full pixels."""
    from pyfiji.ext.readers import inspect_metadata as _inspect_metadata

    return _inspect_metadata(path)


def set_channel_display(
    imp: ImagePlus,
    channel: int,
    *,
    color: str | tuple[int, int, int] | None = None,
    display_range: tuple[float, float] | None = None,
    name: str | None = None,
) -> ImagePlus:
    """Configure LUT color, display window, and/or name for 0-based `channel` on `imp`."""
    from pyfiji.ext.writers import set_channel_display as _set_channel_display

    return _set_channel_display(
        imp,
        channel,
        color=color,
        display_range=display_range,
        name=name,
    )


def measure_rois(
    image: ImagePlus | np.ndarray,
    rois_or_labels: Sequence[roi_module.Roi] | np.ndarray,
    *,
    channels: Sequence[int] | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
    pixel_size: tuple[float, float] | None = None,
    unit: str | None = None,
    channel_names: Sequence[str] | None = None,
    csv_path: str | os.PathLike[str] | None = None,
) -> list[dict[str, Any]]:
    """Measure calibrated geometry and multi-channel intensity statistics across ROIs or a label map."""
    from pyfiji.ext.segmentation import measure_rois as _measure_rois

    return _measure_rois(
        image,
        rois_or_labels,
        channels=channels,
        slice_z=slice_z,
        frame_t=frame_t,
        pixel_size=pixel_size,
        unit=unit,
        channel_names=channel_names,
        csv_path=csv_path,
    )


def line_profile(
    image: ImagePlus | np.ndarray,
    line: Roi | Sequence[tuple[float, float]],
    *,
    line_width: int = 1,
    step_px: float = 1.0,
    coord_order: str = "yx",
    channels: Sequence[int] | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
    pixel_size: float | None = None,
    unit: str | None = None,
) -> dict[str, Any]:
    """Sample calibrated single- or multi-channel intensity profiles along a line or polyline."""
    from pyfiji.ext.profiling import line_profile as _line_profile

    return _line_profile(
        image,
        line,
        line_width=line_width,
        step_px=step_px,
        coord_order=coord_order,
        channels=channels,
        slice_z=slice_z,
        frame_t=frame_t,
        pixel_size=pixel_size,
        unit=unit,
    )


def render_composite_rgb(
    imp: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    percentiles: tuple[float, float] | None = None,
    z_projection: str | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
) -> np.ndarray:
    """Render single- or multi-channel `ImagePlus` or array to `(H, W, 3)` `uint8` RGB."""
    from pyfiji.ext.reporting import render_composite_rgb as _render_composite_rgb

    return _render_composite_rgb(
        imp,
        channels=channels,
        colors=colors,
        display_ranges=display_ranges,
        percentiles=percentiles,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )


def build_channel_montage(
    imp: ImagePlus | np.ndarray,
    *,
    include_merge: bool = True,
    split_grayscale: bool = False,
    layout: str = "row",
    gap_px: int = 4,
    gap_color: tuple[int, int, int] = (255, 255, 255),
    scale_bar_length: float | None = None,
    pixel_size: float | None = None,
    scale_bar_height_px: int = 4,
    scale_bar_margin_px: int = 12,
    scale_bar_color: tuple[int, int, int] = (255, 255, 255),
    **render_kwargs: Any,
) -> np.ndarray:
    """Build a publication-ready `[Ch_0, ..., Merge]` channel montage `(H, W, 3)` `uint8`."""
    from pyfiji.ext.reporting import build_channel_montage as _build_channel_montage

    return _build_channel_montage(
        imp,
        include_merge=include_merge,
        split_grayscale=split_grayscale,
        layout=layout,
        gap_px=gap_px,
        gap_color=gap_color,
        scale_bar_length=scale_bar_length,
        pixel_size=pixel_size,
        scale_bar_height_px=scale_bar_height_px,
        scale_bar_margin_px=scale_bar_margin_px,
        scale_bar_color=scale_bar_color,
        **render_kwargs,
    )


def build_figure_svg(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    *,
    include_merge: bool = True,
    split_grayscale: bool = False,
    layout: str = "row",
    panel_width_px: int = 256,
    gap_px: int = 12,
    margin_px: int = 16,
    background: str | tuple[int, int, int] = "#ffffff",
    text_color: str | tuple[int, int, int] = "#111111",
    font_family: str = "Arial, Helvetica, sans-serif",
    panel_labels: Sequence[str] | bool | None = True,
    channel_titles: Sequence[str] | bool | None = True,
    title: str | None = None,
    scale_bar_length: float | None = None,
    pixel_size: float | None = None,
    scale_bar_unit: str | None = None,
    scale_bar_color: str | tuple[int, int, int] = "#ffffff",
    scale_bar_height_px: float = 4.0,
    scale_bar_panel: int = -1,
    inset_roi: Any | None = None,
    inset_panel: int = -1,
    inset_zoom: float = 2.5,
    inset_color: str | tuple[int, int, int] = "#ffd166",
    colorbar: bool | str = False,
    colorbar_label: str | None = None,
    colorbar_range: tuple[float, float] | None = None,
    colorbar_color: str | tuple[int, int, int] | None = None,
    channels: Sequence[int] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    percentiles: tuple[float, float] | None = None,
    z_projection: str | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
) -> str:
    """Build a publication-grade vector SVG figure wrapping lossless base64 PNG panels."""
    from pyfiji.ext.reporting import build_figure_svg as _build_figure_svg

    return _build_figure_svg(
        imp,
        include_merge=include_merge,
        split_grayscale=split_grayscale,
        layout=layout,
        panel_width_px=panel_width_px,
        gap_px=gap_px,
        margin_px=margin_px,
        background=background,
        text_color=text_color,
        font_family=font_family,
        panel_labels=panel_labels,
        channel_titles=channel_titles,
        title=title,
        scale_bar_length=scale_bar_length,
        pixel_size=pixel_size,
        scale_bar_unit=scale_bar_unit,
        scale_bar_color=scale_bar_color,
        scale_bar_height_px=scale_bar_height_px,
        scale_bar_panel=scale_bar_panel,
        inset_roi=inset_roi,
        inset_panel=inset_panel,
        inset_zoom=inset_zoom,
        inset_color=inset_color,
        colorbar=colorbar,
        colorbar_label=colorbar_label,
        colorbar_range=colorbar_range,
        colorbar_color=colorbar_color,
        channels=channels,
        colors=colors,
        display_ranges=display_ranges,
        percentiles=percentiles,
        z_projection=z_projection,
        slice_z=slice_z,
        frame_t=frame_t,
    )


def export_figure(
    imp: ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]],
    path: str | os.PathLike[str],
    *,
    format: str | None = None,
    **figure_kwargs: Any,
) -> pathlib.Path:
    """Export a publication-grade figure as vector `.svg` or raster `.png` based on suffix/format."""
    from pyfiji.ext.reporting import export_figure as _export_figure

    return _export_figure(imp, path, format=format, **figure_kwargs)


def format_citation(
    *,
    style: str = "bibtex",
    cff_path: str | os.PathLike[str] | None = None,
) -> str:
    """Format a software citation from `CITATION.cff` (with package metadata fallback)."""
    from pyfiji.ext.reproducibility import format_citation as _format_citation

    return _format_citation(style=style, cff_path=cff_path)


def generate_methods_text(
    *,
    images: Iterable[ImagePlus] | ImagePlus | None = None,
    steps: Iterable[str | Mapping[str, Any]] | None = None,
    extra: Mapping[str, Any] | None = None,
    clock: Any = None,
) -> str:
    """Generate a deterministic QUAREP-LiMi-aligned Methods paragraph."""
    from pyfiji.ext.reproducibility import generate_methods_text as _generate_methods_text

    if images is not None and not isinstance(images, ImagePlus):
        images = [_unwrap_ij(item) for item in images]
    return _generate_methods_text(images=images, steps=steps, extra=extra, clock=clock)


# ---------------------------------------------------------------------------
# Tiers 1-3 public API additions (Items 4, 5, 6, 8, 9, 10)
# ---------------------------------------------------------------------------


def list_scenes(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """Inspect multi-scene / multi-series container files without eagerly reading pixel planes."""
    from pyfiji.ext.readers import list_scenes as _list_scenes

    return _list_scenes(path)


def open_ome_zarr_plate(
    path: str | os.PathLike[str],
    *,
    row: str | None = None,
    column: str | None = None,
    field: int | str = 0,
    level: int = 0,
) -> dict[str, ImagePlus] | ImagePlus:
    """Open an OME-Zarr HCS plate (single well when `row` & `column` given, else mapping)."""
    from pyfiji.ext.readers import open_ome_zarr_plate as _open_ome_zarr_plate

    return _open_ome_zarr_plate(path, row=row, column=column, field=field, level=level)


def save_ome_zarr_plate(
    wells: Mapping[
        tuple[str, str] | str,
        Sequence[ImagePlus] | Mapping[str | int, ImagePlus] | ImagePlus,
    ],
    path: str | os.PathLike[str],
    *,
    plate_name: str = "plate",
    zarr_format: int = 2,
    pyramid_levels: int = 1,
    overwrite: bool = True,
) -> pathlib.Path:
    """Write a mapping of plate wells (`'B03'` or `('B', '3')`) as an OME-Zarr HCS plate."""
    from pyfiji.ext.zarr_writer import save_ome_zarr_plate as _save_ome_zarr_plate

    return _save_ome_zarr_plate(
        wells,
        path,
        plate_name=plate_name,
        zarr_format=zarr_format,
        pyramid_levels=pyramid_levels,
        overwrite=overwrite,
    )


def record_provenance(
    title: str = "Fijera Analysis",
    *,
    steps: Iterable[str | Mapping[str, Any]] | None = None,
    report_path: str | os.PathLike[str] | None = None,
    methods_path: str | os.PathLike[str] | None = None,
) -> Any:
    """Return a provenance context manager that records `api.*` calls and emits reproducibility bundles."""
    from pyfiji.ext.reproducibility import record_provenance as _record_provenance

    return _record_provenance(
        title=title,
        steps=steps,
        report_path=report_path,
        methods_path=methods_path,
    )


def show_notebook(
    imp: Any,
    *,
    interactive: bool = False,
    max_width: int = 512,
) -> Any:
    """Display `imp` (or an array/table/ROI/pipeline) in a notebook or return a rich HTML/widget wrapper."""
    display_mod = importlib.import_module("pyfiji.ext.display")
    return display_mod.show_notebook(imp, interactive=interactive, max_width=max_width)


def load_rois(path: str | os.PathLike[str]) -> list[Roi]:
    """Load an ImageJ `.roi` file or `.zip` ROI archive into a list of `Roi` objects."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(list[Roi], annotations_mod.load_rois(path))


def save_rois(
    rois: Roi | Iterable[Roi | None],
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Save one `Roi` to `.roi` or multiple `Roi`s to a `.zip` ROI archive."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    if not isinstance(rois, Roi):
        rois = [_unwrap_ij(r) for r in rois]
    return cast(pathlib.Path, annotations_mod.save_rois(rois, path))


def rois_to_geojson(
    rois: Any,
    *,
    properties: Sequence[Mapping[str, Any]] | None = None,
    object_type: str = "annotation",
    classification: str | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert `Roi`s, `Overlay`, or `RoiManager` into a QuPath-compatible GeoJSON FeatureCollection."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(
        dict[str, Any],
        annotations_mod.rois_to_geojson(
            rois,
            properties=properties,
            object_type=object_type,
            classification=classification,
        ),
    )


def geojson_to_rois(
    geojson_or_path: Mapping[str, Any] | str | os.PathLike[str],
) -> list[Roi]:
    """Parse a GeoJSON FeatureCollection (dict, string, or `.geojson` path) into `Roi` objects."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(list[Roi], annotations_mod.geojson_to_rois(geojson_or_path))


def labels_to_geojson(
    labels: np.ndarray | ImagePlus,
    *,
    properties: Mapping[int, Mapping[str, Any]] | None = None,
    object_type: str = "cell",
    classification: str | Mapping[str, Any] | None = None,
    simplify_tolerance: float = 0.0,
) -> dict[str, Any]:
    """Vectorize a 2D integer label image into a QuPath-compatible GeoJSON FeatureCollection."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(
        dict[str, Any],
        annotations_mod.labels_to_geojson(
            labels,
            properties=properties,
            object_type=object_type,
            classification=classification,
            simplify_tolerance=simplify_tolerance,
        ),
    )


def save_ome_zarr_labels(
    labels: np.ndarray | ImagePlus,
    zarr_path: str | os.PathLike[str],
    *,
    name: str = "labels",
    colors: Mapping[int, tuple[int, ...] | Sequence[int] | str] | None = None,
    properties: Sequence[Mapping[str, Any]] | Mapping[int, Mapping[str, Any]] | None = None,
    zarr_format: int | None = None,
    pyramid_levels: int = 1,
    overwrite: bool = True,
) -> pathlib.Path:
    """Write an integer segmentation mask under `<zarr_path>/labels/<name>` in OME-Zarr NGFF layout."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(
        pathlib.Path,
        annotations_mod.save_ome_zarr_labels(
            labels,
            zarr_path,
            name=name,
            colors=colors,
            properties=properties,
            zarr_format=zarr_format,
            pyramid_levels=pyramid_levels,
            overwrite=overwrite,
        ),
    )


def open_ome_zarr_labels(
    zarr_path: str | os.PathLike[str],
    *,
    name: str | None = None,
    level: int = 0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Read an OME-Zarr label group `<zarr_path>/labels/<name>` returning `(labels, metadata)`."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(
        tuple[np.ndarray, dict[str, Any]],
        annotations_mod.open_ome_zarr_labels(zarr_path, name=name, level=level),
    )


def load_cellpose_seg(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load a Cellpose `*_seg.npy` segmentation payload (masks, flows, outlines, ROIs)."""
    annotations_mod = importlib.import_module("pyfiji.ext.annotations")
    return cast(dict[str, Any], annotations_mod.load_cellpose_seg(path))


def relate_objects(
    parent_labels: ImagePlus | np.ndarray,
    child_labels: ImagePlus | np.ndarray,
    *,
    min_overlap: float = 0.5,
) -> dict[str, Any]:
    """Relate child objects (e.g., nuclei) to parent objects (e.g., cells) by overlap."""
    from pyfiji.ext.single_cell import relate_objects as _relate_objects

    t0 = time.perf_counter()
    res = _relate_objects(parent_labels, child_labels, min_overlap=min_overlap)
    _maybe_record_provenance(
        "relate_objects",
        params={"min_overlap": min_overlap},
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def assign_spots_to_cells(
    spots: Sequence[Any] | np.ndarray,
    cell_labels: ImagePlus | np.ndarray,
    *,
    nuclei_labels: ImagePlus | np.ndarray | None = None,
    max_distance: float = 0.0,
) -> list[dict[str, Any]]:
    """Assign spot coordinates / `Spot` objects to segmented cells (and optional nuclear vs cytoplasmic compartments)."""
    from pyfiji.ext.single_cell import assign_spots_to_cells as _assign_spots_to_cells

    return _assign_spots_to_cells(
        spots,
        cell_labels,
        nuclei_labels=nuclei_labels,
        max_distance=max_distance,
    )


def colocalize_by_label(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    labels: ImagePlus | np.ndarray,
    *,
    threshold1: float = 0.0,
    threshold2: float = 0.0,
) -> list[dict[str, Any]]:
    """Compute per-object Pearson and Manders colocalization metrics inside labeled instances."""
    from pyfiji.ext.single_cell import colocalize_by_label as _colocalize_by_label

    return _colocalize_by_label(ch1, ch2, labels, threshold1=threshold1, threshold2=threshold2)


def object_colocalize(
    labels_a: ImagePlus | np.ndarray,
    labels_b: ImagePlus | np.ndarray,
    *,
    max_distance: float = 5.0,
    n_permutations: int = 0,
    seed: int = 0,
    bounds: tuple[float, ...] | None = None,
) -> dict[str, Any]:
    """Compute object-based nearest-neighbor & overlap colocalization with optional Monte Carlo CSR p-value."""
    from pyfiji.ext.single_cell import object_colocalize as _object_colocalize

    return _object_colocalize(
        labels_a,
        labels_b,
        max_distance=max_distance,
        n_permutations=n_permutations,
        seed=seed,
        bounds=bounds,
    )


def ripley_k_cross(
    points_a: np.ndarray,
    points_b: np.ndarray,
    radii: Sequence[float] | np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute bivariate Ripley cross-K `(K_AB(r), L_AB(r) - r)` between two 2D point patterns."""
    from pyfiji.ext.single_cell import ripley_k_cross as _ripley_k_cross

    return _ripley_k_cross(points_a, points_b, radii, bounds=bounds)


def measure_objects(
    image: ImagePlus | np.ndarray,
    labels: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None = None,
    channel_names: Sequence[str] | None = None,
    background_method: str | None = None,
    background_radius: float = 50.0,
    radial_shells: int = 0,
    measure_neighbors: bool = True,
    spacing: tuple[float, ...] | None = None,
    as_dataframe: bool = False,
    as_anndata: bool = False,
) -> list[dict[str, Any]] | Any:
    """Measure per-object morphology, multi-channel intensity, radial shells, and spatial neighbors."""
    from pyfiji.ext.single_cell import measure_objects as _measure_objects

    t0 = time.perf_counter()
    res = _measure_objects(
        image,
        labels,
        channels=channels,
        channel_names=channel_names,
        background_method=background_method,
        background_radius=background_radius,
        radial_shells=radial_shells,
        measure_neighbors=measure_neighbors,
        spacing=spacing,
        as_dataframe=as_dataframe,
        as_anndata=as_anndata,
    )
    _maybe_record_provenance(
        "measure_objects",
        params={"background_method": background_method, "radial_shells": radial_shells, "measure_neighbors": measure_neighbors},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def to_anndata(
    rows: Sequence[Mapping[str, Any]],
    *,
    feature_cols: Sequence[str] | None = None,
    obs_cols: Sequence[str] | None = None,
    exclude_spatial_from_x: bool = False,
) -> Any:
    """Convert single-cell measurement rows to an `anndata.AnnData` (optional dependency)."""
    from pyfiji.ext.single_cell import to_anndata as _to_anndata

    return _to_anndata(
        rows,
        feature_cols=feature_cols,
        obs_cols=obs_cols,
        exclude_spatial_from_x=exclude_spatial_from_x,
    )


def from_anndata(
    adata: Any,
    *,
    include_spatial: bool = True,
) -> list[dict[str, Any]]:
    """Extract single-cell measurement row dictionaries from an `AnnData` object.

    Parameters
    ----------
    adata : Any
        An ``anndata.AnnData`` instance or duck-typed object exposing ``X``, ``var_names``,
        ``obs``, and optional ``obsm["spatial"]``.
    include_spatial : bool, optional
        When ``True``, include spatial coordinates from ``adata.obsm["spatial"]``
        (for example ``centroid_x``/``centroid_y``/``centroid_z``) in each row dict.
        Defaults to ``True``.

    Returns
    -------
    list[dict[str, Any]]
        List of per-cell measurement dictionaries suitable for downstream analysis or
        ``dicts_to_results``.
    """
    sc_mod = importlib.import_module("pyfiji.ext.single_cell")
    return cast(
        list[dict[str, Any]],
        sc_mod.from_anndata(adata, include_spatial=include_spatial),
    )


def parse_plate_metadata(
    paths_or_names: Sequence[str | os.PathLike[str]],
    *,
    pattern: str | None = None,
    well_map: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Extract well, plate, field, channel, and experimental metadata from filenames or paths."""
    from pyfiji.ext.assay_qc import parse_plate_metadata as _parse_plate_metadata

    return _parse_plate_metadata(paths_or_names, pattern=pattern, well_map=well_map)


def summarize_replicates(
    rows: Sequence[Mapping[str, Any]],
    *,
    value_col: str,
    replicate_col: str = "replicate",
    condition_col: str = "condition",
) -> dict[str, Any]:
    """Aggregate technical replicates into biological replicate summaries and ICC."""
    from pyfiji.ext.assay_qc import summarize_replicates as _summarize_replicates

    return _summarize_replicates(
        rows,
        value_col=value_col,
        replicate_col=replicate_col,
        condition_col=condition_col,
    )


def z_prime_factor(
    positive_controls: Sequence[float] | np.ndarray,
    negative_controls: Sequence[float] | np.ndarray,
    *,
    robust: bool = False,
) -> float:
    """Compute assay Z'-factor (or robust MAD-based Z'-factor when `robust=True`)."""
    from pyfiji.ext.assay_qc import z_prime_factor as _z_prime_factor

    return _z_prime_factor(positive_controls, negative_controls, robust=robust)


def ssmd(
    positive_controls: Sequence[float] | np.ndarray,
    negative_controls: Sequence[float] | np.ndarray,
    *,
    robust: bool = False,
) -> float:
    """Compute Strictly Standardized Mean Difference (SSMD) between positive and negative controls."""
    from pyfiji.ext.assay_qc import ssmd as _ssmd

    return _ssmd(positive_controls, negative_controls, robust=robust)


def compare_conditions(
    rows: Sequence[Mapping[str, Any]],
    *,
    value_col: str,
    condition_col: str = "condition",
    control: str | None = None,
    replicate_col: str | None = None,
    method: str = "welch",
    correction: str = "bh",
) -> list[dict[str, Any]]:
    """Run statistical condition comparisons (Welch t, Mann-Whitney U, or permutation) with multiple-testing correction."""
    from pyfiji.ext.assay_qc import compare_conditions as _compare_conditions

    return _compare_conditions(
        rows,
        value_col=value_col,
        condition_col=condition_col,
        control=control,
        replicate_col=replicate_col,
        method=method,
        correction=correction,
    )


def fit_dose_response_4pl(
    doses: Sequence[float] | np.ndarray,
    responses: Sequence[float] | np.ndarray,
) -> dict[str, Any]:
    """Fit a 4-parameter logistic (4PL) dose-response curve returning `bottom`, `top`, `ec50`, `hill`, and `r2`."""
    from pyfiji.ext.assay_qc import fit_dose_response_4pl as _fit_dose_response_4pl

    return _fit_dose_response_4pl(doses, responses)


def build_plate_heatmap_svg(
    well_values: Mapping[str, float],
    *,
    rows: int = 8,
    cols: int = 12,
    title: str = "Plate Heatmap",
    width: int = 480,
    height: int = 320,
) -> str:
    """Render an inline SVG well-plate heatmap (96/384 wells) from a mapping of well IDs to floats."""
    from pyfiji.ext.reporting import build_plate_heatmap_svg as _build_plate_heatmap_svg

    return _build_plate_heatmap_svg(
        well_values,
        rows=rows,
        cols=cols,
        title=title,
        width=width,
        height=height,
    )


def estimate_psf_from_beads(
    image: ImagePlus | np.ndarray,
    *,
    wavelength_nm: float = 520.0,
    na: float = 1.4,
    ri: float = 1.515,
    bead_diameter_um: float = 0.1,
    patch_radius: tuple[int, ...] | int = 7,
    threshold: float | None = None,
    pixel_size_um: float | None = None,
    z_step_um: float | None = None,
) -> OpticalQCResult:
    """Measure lateral/axial PSF FWHM, empirical PSF stack, and diffraction ratio from sub-resolution beads."""
    from pyfiji.ext.optics import estimate_psf_from_beads as _estimate_psf_from_beads

    t0 = time.perf_counter()
    res = _estimate_psf_from_beads(
        image,
        wavelength_nm=wavelength_nm,
        na=na,
        ri=ri,
        bead_diameter_um=bead_diameter_um,
        patch_radius=patch_radius,
        threshold=threshold,
        pixel_size_um=pixel_size_um,
        z_step_um=z_step_um,
    )
    _maybe_record_provenance(
        "estimate_psf_from_beads",
        params={"wavelength_nm": wavelength_nm, "na": na, "bead_diameter_um": bead_diameter_um},
        images=image,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def calibrate_chromatic_shift(
    reference_ch: ImagePlus | np.ndarray,
    moving_ch: ImagePlus | np.ndarray,
    *,
    model: str = "affine",
    threshold: float | None = None,
    max_pair_distance: float = 10.0,
) -> dict[str, Any]:
    """Estimate chromatic shift (`translation` or `affine`) between multi-color bead channels."""
    from pyfiji.ext.optics import calibrate_chromatic_shift as _calibrate_chromatic_shift

    t0 = time.perf_counter()
    res = _calibrate_chromatic_shift(
        reference_ch,
        moving_ch,
        model=model,
        threshold=threshold,
        max_pair_distance=max_pair_distance,
    )
    _maybe_record_provenance(
        "calibrate_chromatic_shift",
        params={"model": model, "max_pair_distance": max_pair_distance},
        images=[reference_ch, moving_ch],
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def apply_chromatic_correction(
    data: ImagePlus | np.ndarray | Sequence[Any],
    transform: Mapping[str, Any],
    *,
    channels: Sequence[int] | None = None,
) -> Any:
    """Apply a calibrated chromatic-shift transform to an image, `ImagePlus`, or `(y, x)` point list."""
    from pyfiji.ext.optics import apply_chromatic_correction as _apply_chromatic_correction

    t0 = time.perf_counter()
    res = _apply_chromatic_correction(data, transform, channels=channels)
    _maybe_record_provenance(
        "apply_chromatic_correction",
        params={"channels": list(channels) if channels is not None else None},
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def register_volume_timelapse(
    imp: ImagePlus,
    *,
    reference: str = "first",
    channel: int = 1,
    upsample_factor: int = 10,
) -> tuple[ImagePlus, list[tuple[float, float, float]]]:
    """Rigidly register a 3D+T `ImagePlus` volume timelapse across time using 3D phase correlation."""
    from pyfiji.ext.optics import register_volume_timelapse as _register_volume_timelapse

    t0 = time.perf_counter()
    res = _register_volume_timelapse(
        imp,
        reference=reference,
        channel=channel,
        upsample_factor=upsample_factor,
    )
    _maybe_record_provenance(
        "register_volume_timelapse",
        params={"reference": reference, "channel": channel, "upsample_factor": upsample_factor},
        images=imp,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def deconvolve_hyperstack(
    imp: ImagePlus,
    psfs: np.ndarray | Sequence[np.ndarray] | Mapping[int, np.ndarray],
    *,
    method: str = "rl",
    iterations: int = 15,
    balance: float = 0.01,
    **kwargs: Any,
) -> ImagePlus:
    """Deconvolve each channel/timepoint 3D Z-volume of a `(T, Z, C, Y, X)` `ImagePlus`."""
    from pyfiji.ext.optics import deconvolve_hyperstack as _deconvolve_hyperstack

    t0 = time.perf_counter()
    res = _deconvolve_hyperstack(
        imp,
        psfs,
        method=method,
        iterations=iterations,
        balance=balance,
        **kwargs,
    )
    _maybe_record_provenance(
        "deconvolve_hyperstack",
        params={"method": method, "iterations": iterations, "balance": balance},
        images=imp,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def correct_z_attenuation(
    imp: ImagePlus | np.ndarray,
    *,
    method: str = "exponential",
    reference_slice: int = 0,
) -> ImagePlus | np.ndarray:
    """Correct depth-dependent intensity attenuation across Z slices."""
    from pyfiji.ext.optics import correct_z_attenuation as _correct_z_attenuation

    t0 = time.perf_counter()
    res = _correct_z_attenuation(imp, method=method, reference_slice=reference_slice)
    _maybe_record_provenance(
        "correct_z_attenuation",
        params={"method": method, "reference_slice": reference_slice},
        images=imp,
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
    return res


def compute_msd(
    track: Any,
    max_lag: int | None = None,
    dt: float = 1.0,
    pixel_size: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute time-averaged Mean Squared Displacement `(lags, msd)` for a `Track`."""
    from pyfiji.ext.tracking import compute_msd as _compute_msd

    return _compute_msd(track, max_lag=max_lag, dt=dt, pixel_size=pixel_size)


def export_trackmate_xml(
    tracks: list[Any],
    path: str | os.PathLike[str],
    *,
    pixel_size: float = 1.0,
    dt: float = 1.0,
    space_units: str = "pixel",
    time_units: str = "frame",
) -> pathlib.Path:
    """Write tracked particles to a TrackMate-compatible XML file."""
    from pyfiji.ext.tracking import export_trackmate_xml as _export_trackmate_xml

    return _export_trackmate_xml(
        tracks,
        pathlib.Path(path),
        pixel_size=pixel_size,
        dt=dt,
        space_units=space_units,
        time_units=time_units,
    )


def export_tracks_csv(
    tracks: list[Any],
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Export tracked spots and track IDs to a flat CSV file."""
    from pyfiji.ext.tracking import export_tracks_csv as _export_tracks_csv

    return _export_tracks_csv(tracks, pathlib.Path(path))


def tracks_to_results_table(
    tracks: list[Any],
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Populate a `ResultsTable` with per-spot coordinates and summary track statistics."""
    from pyfiji.ext.tracking import tracks_to_results_table as _tracks_to_results_table

    return _tracks_to_results_table(tracks, rt=rt)


def fit_msd(
    lags: np.ndarray | Sequence[float],
    msd: np.ndarray | Sequence[float],
    *,
    dim: int = 2,
    max_lag_fraction: float = 0.5,
) -> dict[str, Any]:
    """Fit anomalous diffusion `MSD(t) = 2 * dim * D_alpha * t^alpha` and return fit parameters."""
    from pyfiji.ext.tracking import fit_msd as _fit_msd

    return _fit_msd(lags, msd, dim=dim, max_lag_fraction=max_lag_fraction)


def classify_track_motion(
    track: Any,
    *,
    dt: float = 1.0,
    pixel_size: float = 1.0,
    dim: int = 2,
) -> dict[str, Any]:
    """Classify a `Track` into `'confined'`, `'diffusive'`, or `'directed'` motion from MSD & confinement."""
    from pyfiji.ext.tracking import classify_track_motion as _classify_track_motion

    return _classify_track_motion(track, dt=dt, pixel_size=pixel_size, dim=dim)


def import_trackmate_xml(
    path: str | os.PathLike[str],
) -> tuple[list[Any], dict[str, Any]]:
    """Parse a TrackMate XML file back into `(tracks, metadata)`."""
    from pyfiji.ext.tracking import import_trackmate_xml as _import_trackmate_xml

    return _import_trackmate_xml(pathlib.Path(path))


def tracks_to_rois(
    tracks: Sequence[Any],
    *,
    color_by: str = "track",
) -> list[Roi]:
    """Convert `Track` trajectories into polyline `Roi` overlays."""
    from pyfiji.ext.tracking import tracks_to_rois as _tracks_to_rois

    return _tracks_to_rois(tracks, color_by=color_by)


def render_tracks_rgb(
    imp: ImagePlus | np.ndarray,
    tracks: Sequence[Any],
    *,
    frame_t: int | None = None,
    tail_length: int | None = None,
) -> np.ndarray:
    """Render `tracks` overlaid onto `imp` as an `(H, W, 3)` `uint8` RGB preview."""
    from pyfiji.ext.tracking import render_tracks_rgb as _render_tracks_rgb

    return _render_tracks_rgb(imp, tracks, frame_t=frame_t, tail_length=tail_length)


def _ensure_display_installed() -> None:
    """Install notebook rich `_repr_*_` hooks cleanly without circular-import errors."""
    mod = sys.modules.get("pyfiji.ext.display")
    if mod is None:
        mod = importlib.import_module("pyfiji.ext.display")
    install_fn = getattr(mod, "install", None)
    if callable(install_fn):
        install_fn()


_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "OpticalQCResult": ("pyfiji.ext.optics", "OpticalQCResult"),
    "ProvenanceRecorder": ("pyfiji.ext.reproducibility", "ProvenanceRecorder"),
}


def __getattr__(name: str) -> Any:
    target = _LAZY_EXPORTS.get(name)
    if target is not None:
        mod_name, attr_name = target
        val = getattr(importlib.import_module(mod_name), attr_name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


_SKIP_IJ_UNWRAP = frozenset({"run_fiji_python", "register_python_extensions"})

# Read-only query/introspection, provenance-meta, pure in-memory bridge, and
# pipeline-orchestrator helpers that do not emit standalone provenance steps.
_SKIP_AUTO_PROVENANCE = frozenset({
    "active_image",
    "debug_macro",
    "dicts_to_results",
    "export_report",
    "format_citation",
    "from_anndata",
    "from_dask",
    "from_dataframe",
    "from_napari_layer",
    "from_numpy",
    "from_spatialdata",
    "from_xarray",
    "generate_methods_text",
    "get_calibration",
    "inspect_metadata",
    "list_samples",
    "list_scenes",
    "load_pipeline",
    "macro_to_python",
    "record_provenance",
    "register_python_extensions",
    "results_to_dicts",
    "run_pipeline",
    "session_info",
    "show_notebook",
    "show_overlay",
    "to_anndata",
    "to_dask",
    "to_dataframe",
    "to_napari_layer",
    "to_numpy",
    "to_spatialdata",
    "to_xarray",
    "validate_pipeline",
})

# Functions that explicitly invoke `_maybe_record_provenance(...)` with curated params.
_MANUAL_PROVENANCE_FUNCS = frozenset({
    "apply_chromatic_correction",
    "batch_process",
    "calibrate_chromatic_shift",
    "colocalize",
    "correct_z_attenuation",
    "deconvolve_hyperstack",
    "deconvolve_rl",
    "deconvolve_wiener",
    "estimate_psf_from_beads",
    "localize_emitters",
    "measure_objects",
    "open_image",
    "predict_pixel_labels",
    "predict_pixel_probabilities",
    "register_elastic_stack",
    "register_rigid_stack",
    "register_volume_timelapse",
    "relate_objects",
    "run",
    "run_fiji_python",
    "run_macro",
    "save_mrc",
    "save_nifti",
    "save_nrrd",
    "save_numpy",
    "save_ome_tiff",
    "save_ome_zarr",
    "segment_cytoplasm",
    "segment_nuclei",
    "shading_correction",
    "stitch_grid",
    "track_spots",
    "train_pixel_classifier",
})

_AUTO_PROVENANCE_DEPTH: contextvars.ContextVar[int] = contextvars.ContextVar(
    "pyfiji_api_auto_provenance_depth",
    default=0,
)


def _is_provenance_input_obj(val: Any) -> bool:
    if isinstance(val, (ImagePlus, np.ndarray)):
        return True
    if callable(val):
        return True
    if isinstance(val, (list, tuple)) and val and any(
        isinstance(x, (ImagePlus, np.ndarray)) for x in val[:4]
    ):
        return True
    return False


def _split_bound_provenance_args(
    sig: inspect.Signature,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], list[ImagePlus]]:
    """Split bound arguments into `(scalar_params, input_objs, images)` for provenance."""
    try:
        bound = sig.bind_partial(*args, **kwargs)
    except TypeError:
        return {}, {}, []

    params: dict[str, Any] = {}
    inputs: dict[str, Any] = {}
    images: list[ImagePlus] = []

    def _collect_imps(obj: Any) -> None:
        if isinstance(obj, ImagePlus):
            images.append(obj)
        elif isinstance(obj, (list, tuple)):
            for item in obj[:16]:
                if isinstance(item, ImagePlus):
                    images.append(item)

    for key, val in bound.arguments.items():
        if key in sig.parameters:
            kind = sig.parameters[key].kind
            if kind == inspect.Parameter.VAR_KEYWORD and isinstance(val, Mapping):
                for sub_k, sub_v in val.items():
                    if _is_provenance_input_obj(sub_v):
                        inputs[str(sub_k)] = sub_v
                        _collect_imps(sub_v)
                    else:
                        params[str(sub_k)] = os.fspath(sub_v) if isinstance(sub_v, os.PathLike) else sub_v
                continue
            if kind == inspect.Parameter.VAR_POSITIONAL and isinstance(val, tuple):
                for idx, item in enumerate(val):
                    if _is_provenance_input_obj(item):
                        inputs[f"{key}_{idx}"] = item
                        _collect_imps(item)
                continue
        if _is_provenance_input_obj(val):
            inputs[key] = val
            _collect_imps(val)
        elif isinstance(val, os.PathLike):
            params[key] = os.fspath(val)
        else:
            params[key] = val
    return params, inputs, images


def _wrap_api_for_ij(
    fn: Callable[..., Any],
    *,
    api_name: str,
    record_auto: bool,
    is_manual: bool,
) -> Callable[..., Any]:
    sig_cache: list[inspect.Signature | None] = [None]

    @functools.wraps(fn)
    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        u_args = tuple(_unwrap_ij_arg(a) for a in args) if args else args
        u_kwargs = (
            {k: _unwrap_ij_arg(v) for k, v in kwargs.items()} if kwargs else kwargs
        )
        if not record_auto:
            return fn(*u_args, **u_kwargs)

        repro = sys.modules.get("pyfiji.ext.reproducibility")
        if repro is None:
            return fn(*u_args, **u_kwargs)
        rec = repro.active_provenance()
        if rec is None or _AUTO_PROVENANCE_DEPTH.get() > 0:
            return fn(*u_args, **u_kwargs)

        steps_before = len(rec.steps)
        t0 = time.perf_counter()
        depth_tok = _AUTO_PROVENANCE_DEPTH.set(1)
        try:
            if is_manual:
                res = fn(*u_args, **u_kwargs)
            else:
                with repro.suppress_provenance_steps():
                    res = fn(*u_args, **u_kwargs)
        finally:
            _AUTO_PROVENANCE_DEPTH.reset(depth_tok)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        sig = sig_cache[0]
        if sig is None:
            sig = inspect.signature(fn)
            sig_cache[0] = sig
        bound_params, bound_inputs, bound_images = _split_bound_provenance_args(
            sig, u_args, u_kwargs
        )
        if len(rec.steps) == steps_before:
            rec.record_step(
                api_name,
                params=bound_params or None,
                inputs=bound_inputs or None,
                outputs=res,
                elapsed_ms=elapsed_ms,
                images=bound_images or None,
            )
        else:
            # Manual `_maybe_record_provenance` already recorded the step; attach live I/O
            # object links and any path kwargs so `to_pipeline_dict()` can wire DAG refs.
            extra_p = {k: v for k, v in bound_params.items() if k in ("path", "output_path", "zarr_path", "out_path")}
            rec._link_step_io(
                len(rec.steps) - 1,
                inputs=bound_inputs or None,
                outputs=res,
                extra_params=extra_p or None,
            )
        return res

    return _wrapped


_AUTO_PROVENANCE_COVERED: frozenset[str] = frozenset(
    name
    for name in __all__
    if name not in _SKIP_AUTO_PROVENANCE and name not in _LAZY_EXPORTS
)

for _api_name in __all__:
    if _api_name in _SKIP_IJ_UNWRAP:
        continue
    _api_obj = globals().get(_api_name)
    if isinstance(_api_obj, types.FunctionType):
        globals()[_api_name] = _wrap_api_for_ij(
            _api_obj,
            api_name=_api_name,
            record_auto=_api_name not in _SKIP_AUTO_PROVENANCE,
            is_manual=_api_name in _MANUAL_PROVENANCE_FUNCS,
        )


_ensure_display_installed()
