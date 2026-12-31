"""NOT A TRANSCRIPTION — opt-in cleanroom Layer-B Bioimaging & OME I/O GUI plugin suite.

Consolidates the eleven pure-Python Layer-B dialog commands from
`examples/plugins/bioimaging_suite` (8 analysis workflows) and
`examples/plugins/ome_io` (3 virtual/OME I/O workflows) under
`Plugins>Fijera Bioimaging`:

  1. `Deconvolution (RL-TV / Wiener)...` (`DeconvolutionPlugin`)
  2. `Colocalization & Costes...` (`ColocalizationCostesPlugin`)
  3. `3D Segmentation & Morphology...` (`SegmentationMorphology3DPlugin`)
  4. `LAP Particle Tracking...` (`LAPParticleTrackingPlugin`)
  5. `Stain Deconvolution & H-Score...` (`StainDeconvolutionHScorePlugin`)
  6. `2D Grid Stitching & Registration...` (`StitchingRegistrationPlugin`)
  7. `Trainable Pixel Classifier...` (`TrainablePixelClassifierPlugin`)
  8. `Declarative Pipeline Runner...` (`PipelineRunnerPlugin`)
  9. `Open Virtual TIFF / OME-TIFF...` (`OpenVirtualOmeTiff`)
 10. `Save as OME-TIFF...` (`SaveOmeTiff`)
 11. `Save as OME-Zarr...` (`SaveOmeZarr`)

This module is strictly opt-in: it is NEVER auto-invoked by bare `pyfiji.ext.install()`
or desktop startup (preserving ADR 0023 `invented == 0`). Call
`install_bioimaging_suite(menus=None)` explicitly (or enable `--with-bioimaging` /
`FIJERA_BIOIMAGING_SUITE=1`) to register the suite headlessly or onto a menu bar.
"""
from __future__ import annotations

import math
import pathlib
import re
from typing import Any

import numpy as np

from pyfiji.ij1 import analyzer, image_plus, macro, roi as roi_module
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.window_manager import WindowManager

__all__ = [
    "BIOIMAGING_PLUGIN_SPECS",
    "BLEND_MODES",
    "COLOC_COSTES_LABEL",
    "COMPRESSION_CHOICES",
    "CONNECTIVITY_CHOICES",
    "DECONVOLUTION_LABEL",
    "DECONV_METHODS",
    "DETECTOR_CHOICES",
    "LAP_TRACKING_LABEL",
    "MENU_PATH",
    "OME_IO_PLUGIN_SPECS",
    "OPEN_COMMAND_LABEL",
    "PIPELINE_RUNNER_LABEL",
    "PIXEL_CLASSIFIER_LABEL",
    "PLUGIN_SPECS",
    "PSF_TYPES",
    "REG_REFERENCES",
    "SAVE_COMMAND_LABEL",
    "SAVE_ZARR_COMMAND_LABEL",
    "SEG3D_METHODS",
    "SEG_MORPH_3D_LABEL",
    "STAIN_HSCORE_LABEL",
    "STAIN_PRESETS",
    "STITCH_REG_LABEL",
    "STITCH_REG_MODES",
    "ColocalizationCostesPlugin",
    "DeconvolutionPlugin",
    "LAPParticleTrackingPlugin",
    "OpenVirtualOmeTiff",
    "PipelineRunnerPlugin",
    "SaveOmeTiff",
    "SaveOmeZarr",
    "SegmentationMorphology3DPlugin",
    "StainDeconvolutionHScorePlugin",
    "StitchingRegistrationPlugin",
    "TrainablePixelClassifierPlugin",
    "get_plugins",
    "install_bioimaging_suite",
    "register_pyfiji_plugin",
]

MENU_PATH = "Plugins>Fijera Bioimaging"

DECONVOLUTION_LABEL = "Deconvolution (RL-TV / Wiener)..."
COLOC_COSTES_LABEL = "Colocalization & Costes..."
SEG_MORPH_3D_LABEL = "3D Segmentation & Morphology..."
LAP_TRACKING_LABEL = "LAP Particle Tracking..."
STAIN_HSCORE_LABEL = "Stain Deconvolution & H-Score..."
STITCH_REG_LABEL = "2D Grid Stitching & Registration..."
PIXEL_CLASSIFIER_LABEL = "Trainable Pixel Classifier..."
PIPELINE_RUNNER_LABEL = "Declarative Pipeline Runner..."
OPEN_COMMAND_LABEL = "Open Virtual TIFF / OME-TIFF..."
SAVE_COMMAND_LABEL = "Save as OME-TIFF..."
SAVE_ZARR_COMMAND_LABEL = "Save as OME-Zarr..."

DECONV_METHODS: tuple[str, ...] = ("Richardson-Lucy", "Wiener")
PSF_TYPES: tuple[str, ...] = ("Gaussian", "Airy")
BOUNDARY_MODES: tuple[str, ...] = ("reflect", "edge", "wrap", "constant")
SEG3D_METHODS: tuple[str, ...] = ("Connected Components", "Watershed 3D")
CONNECTIVITY_CHOICES: tuple[str, ...] = ("6", "18", "26")
DETECTOR_CHOICES: tuple[str, ...] = ("LoG", "DoG")
STAIN_PRESETS: tuple[str, ...] = (
    "H&E",
    "H-DAB",
    "H&E-DAB",
    "Masson",
    "PAS",
    "Giemsa",
    "FastRed-FastBlue-DAB",
    "Macenko Auto",
)
STITCH_REG_MODES: tuple[str, ...] = ("Register Stack", "Stitch 2D Grid")
REG_REFERENCES: tuple[str, ...] = ("first", "previous", "mean")
BLEND_MODES: tuple[str, ...] = ("linear", "cosine", "max", "overwrite")
COMPRESSION_CHOICES: tuple[str, ...] = ("None", "deflate", "lzw")

TRACK_COLORS: tuple[tuple[int, int, int], ...] = (
    (0, 255, 255),    # cyan
    (255, 0, 255),    # magenta
    (255, 255, 0),    # yellow
    (0, 255, 0),      # lime
    (255, 165, 0),    # orange
    (255, 64, 64),    # coral red
    (64, 160, 255),   # sky blue
    (180, 100, 255),  # violet
)

_ACTIVE_CHANNEL_RE = re.compile(r"^active\s+c(\d+)$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Shared headless-safe helpers
# ---------------------------------------------------------------------------


def _display_image(imp: ImagePlus) -> ImagePlus:
    """Register/display an `ImagePlus` safely in both GUI and headless modes."""
    if image_plus.show_listener is not None:
        imp.show()
    else:
        WindowManager.set_temp_current_image(None)
        WindowManager.set_current_image(imp)
    return imp


def _register_or_show_image(imp: ImagePlus) -> None:
    """Register or display `imp` safely in both GUI and headless/macro sessions."""
    if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
        imp.show()
    else:
        WindowManager.set_current_image(imp)


def _show_results_table(rt: ResultsTable, title: str = "Results") -> ResultsTable:
    """Install/display a `ResultsTable` safely in both GUI and headless modes."""
    rt.title = title
    if title == "Results" and IJ.get_text_panel() is None:
        rt.show(title)
        analyzer.set_results_table(rt)
    else:
        rt.show(title)
        if title == "Results":
            analyzer.set_results_table(rt)
    return rt


def _safe_float(val: float, default: float, *, minimum: float | None = None) -> float:
    out = float(default) if math.isnan(val) or not math.isfinite(val) else float(val)
    if minimum is not None and out < minimum:
        out = minimum
    return out


def _safe_int(val: float, default: int, *, minimum: int | None = None) -> int:
    out = int(default) if math.isnan(val) or not math.isfinite(val) else int(round(val))
    if minimum is not None and out < minimum:
        out = minimum
    return out


def _list_open_titles() -> list[str]:
    from pyfiji import api

    titles: list[str] = list(WindowManager.get_image_titles())
    active = api.active_image()
    if active is not None and active.title not in titles:
        titles.insert(0, active.title)
    return titles


def _find_open_image(title: str) -> ImagePlus | None:
    from pyfiji import api

    imp = WindowManager.get_image_by_title(title)
    if imp is not None:
        return imp
    active = api.active_image()
    if active is not None and active.title == title:
        return active
    for candidate in WindowManager.images:
        if candidate is not None and candidate.title == title:
            return candidate
    return None


def _otsu_threshold(values: np.ndarray) -> float:
    """Pure-NumPy Otsu threshold on finite values."""
    flat = np.asarray(values, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmin

    counts, bin_edges = np.histogram(flat, bins=256, range=(vmin, vmax))
    counts_f = counts.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    w0 = np.cumsum(counts_f)[:-1]
    w1 = np.cumsum(counts_f[::-1])[::-1][1:]
    cum_sum = np.cumsum(counts_f * bin_centers)
    total_sum = cum_sum[-1]

    valid = (w0 > 0.0) & (w1 > 0.0)
    if not np.any(valid):
        return 0.5 * (vmin + vmax)

    safe_w0 = np.where(w0 > 0.0, w0, 1.0)
    safe_w1 = np.where(w1 > 0.0, w1, 1.0)
    mean0 = np.where(valid, cum_sum[:-1] / safe_w0, 0.0)
    mean1 = np.where(valid, (total_sum - cum_sum[:-1]) / safe_w1, 0.0)
    between_var = w0 * w1 * (mean0 - mean1) ** 2
    return float(bin_centers[int(np.argmax(between_var))])


def _extract_channel_2d_or_3d(imp: ImagePlus) -> np.ndarray:
    """Extract 2D `(H, W)` or 3D `(Z, H, W)` float64 data from `imp`."""
    from pyfiji import api

    arr = api.to_numpy(imp)
    if imp.image_type == COLOR_RGB:
        if arr.ndim == 3 and arr.shape[-1] == 3:
            return np.asarray(arr, dtype=np.float64).mean(axis=-1)
        flat_rgb = arr.reshape(-1, imp.height, imp.width, 3)
        if imp.n_slices > 1 and imp.n_frames == 1 and imp.n_channels == 1:
            return np.asarray(flat_rgb, dtype=np.float64).mean(axis=-1)
        idx = max(0, min(imp.current_slice - 1, flat_rgb.shape[0] - 1))
        return np.asarray(flat_rgb[idx], dtype=np.float64).mean(axis=-1)

    if arr.ndim == 2:
        return np.asarray(arr, dtype=np.float64)
    if arr.ndim == 3 and imp.n_slices > 1 and imp.n_channels == 1 and imp.n_frames == 1:
        return np.asarray(arr, dtype=np.float64)

    flat = arr.reshape(-1, imp.height, imp.width)
    idx = max(0, min(imp.current_slice - 1, flat.shape[0] - 1))
    return np.asarray(flat[idx], dtype=np.float64)


def _extract_active_channel(imp: ImagePlus, channel_1based: int) -> np.ndarray | None:
    from pyfiji import api

    c_idx = channel_1based - 1
    if c_idx < 0:
        return None

    if imp.image_type == COLOR_RGB:
        if c_idx >= 3:
            return None
        arr = api.to_numpy(imp)
        if arr.ndim == 3 and arr.shape[-1] == 3:
            return np.asarray(arr[..., c_idx], dtype=np.float64)
        flat_rgb = arr.reshape(-1, imp.height, imp.width, 3)
        idx = max(0, min(imp.current_slice - 1, flat_rgb.shape[0] - 1))
        return np.asarray(flat_rgb[idx, ..., c_idx], dtype=np.float64)

    if imp.n_channels >= channel_1based:
        _, cur_z, cur_t = imp.position_from_index(imp.current_slice)
        arr5d = api.to_numpy(imp, hyperstack=True)
        if imp.n_slices > 1:
            return np.asarray(arr5d[cur_t - 1, :, c_idx], dtype=np.float64)
        return np.asarray(arr5d[cur_t - 1, cur_z - 1, c_idx], dtype=np.float64)

    arr = api.to_numpy(imp)
    if arr.ndim == 3 and c_idx < arr.shape[0]:
        return np.asarray(arr[c_idx], dtype=np.float64)
    if arr.ndim == 2 and c_idx == 0:
        return np.asarray(arr, dtype=np.float64)
    return None


def _resolve_coloc_channel(
    spec: str,
) -> tuple[np.ndarray, ImagePlus, str] | None:
    """Resolve an image title or `'Active C<k>'` into `(array, ImagePlus, label)`."""
    from pyfiji import api

    cleaned = (spec or "").strip()
    match = _ACTIVE_CHANNEL_RE.match(cleaned)
    if match:
        ch_num = int(match.group(1))
        active = api.active_image()
        if active is None:
            return None
        data = _extract_active_channel(active, ch_num)
        if data is None:
            return None
        return data, active, f"{active.title}:C{ch_num}"

    imp = _find_open_image(cleaned)
    if imp is None:
        return None
    return _extract_channel_2d_or_3d(imp), imp, imp.title


# ---------------------------------------------------------------------------
# 1. DeconvolutionPlugin
# ---------------------------------------------------------------------------


class DeconvolutionPlugin:
    """Fijera PlugIn for 2D/3D Richardson-Lucy (RL-TV) and Wiener deconvolution."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import deconvolution

        imp = api.active_image()
        if imp is None:
            IJ.error("Deconvolution (RL-TV / Wiener)", "No image open.")
            return

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Deconvolution (RL-TV / Wiener)")
            gd.add_choice("Method:", DECONV_METHODS, DECONV_METHODS[0])
            gd.add_choice("PSF_type:", PSF_TYPES, PSF_TYPES[0])
            gd.add_numeric_field("PSF_size:", 11, 0)
            gd.add_numeric_field("PSF_sigma:", 1.5, 2)
            gd.add_numeric_field("Wavelength_nm:", 520.0, 1)
            gd.add_numeric_field("NA:", 1.4, 2)
            gd.add_numeric_field("Pixel_size_nm:", 65.0, 1)
            gd.add_numeric_field("Iterations:", 15, 0)
            gd.add_numeric_field("TV_weight:", 0.0, 4)
            gd.add_numeric_field("Damping:", 0.0, 4)
            gd.add_numeric_field("Wiener_balance:", 0.01, 4)
            gd.add_choice("Boundary:", BOUNDARY_MODES, BOUNDARY_MODES[0])
            gd.add_checkbox("Use_3D_PSF", False)
            gd.show_dialog()
            if gd.was_canceled:
                return

            method = (gd.get_next_choice() or DECONV_METHODS[0]).strip()
            psf_type = (gd.get_next_choice() or PSF_TYPES[0]).strip()
            psf_size = _safe_int(gd.get_next_number(), 11, minimum=3)
            if psf_size % 2 == 0:
                psf_size += 1
            psf_sigma = _safe_float(gd.get_next_number(), 1.5, minimum=0.01)
            wavelength_nm = _safe_float(gd.get_next_number(), 520.0, minimum=1.0)
            na = _safe_float(gd.get_next_number(), 1.4, minimum=0.05)
            pixel_size_nm = _safe_float(gd.get_next_number(), 65.0, minimum=0.1)
            iterations = _safe_int(gd.get_next_number(), 15, minimum=1)
            tv_weight = _safe_float(gd.get_next_number(), 0.0, minimum=0.0)
            damping = _safe_float(gd.get_next_number(), 0.0, minimum=0.0)
            wiener_balance = _safe_float(gd.get_next_number(), 0.01, minimum=0.0)
            boundary = (gd.get_next_choice() or BOUNDARY_MODES[0]).strip().lower()
            use_3d_psf = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        if boundary not in BOUNDARY_MODES:
            boundary = "reflect"

        if use_3d_psf and imp.n_slices > 1:
            z_size = min(psf_size, imp.n_slices)
            if z_size % 2 == 0 and z_size > 1:
                z_size -= 1
            psf_shape: tuple[int, ...] = (max(1, z_size), psf_size, psf_size)
        else:
            psf_shape = (psf_size, psf_size)

        if psf_type.lower() == "airy":
            psf = deconvolution.airy_psf(
                psf_shape,
                wavelength_nm=wavelength_nm,
                na=na,
                pixel_size_nm=pixel_size_nm,
            )
        else:
            psf = deconvolution.gaussian_psf(psf_shape, psf_sigma)

        if method.lower().startswith("wiener"):
            out_imp = deconvolution.deconvolve_wiener(
                imp,
                psf,
                balance=wiener_balance,
                boundary=boundary,
            )
        else:
            out_imp = deconvolution.deconvolve_rl(
                imp,
                psf,
                iterations=iterations,
                damping=damping,
                tv_weight=tv_weight,
                boundary=boundary,
            )

        assert isinstance(out_imp, ImagePlus)
        _display_image(out_imp)
        IJ.show_status(
            f"Deconvolution ({method}, {psf_type} {psf_shape}) -> {out_imp.title}"
        )


# ---------------------------------------------------------------------------
# 2. ColocalizationCostesPlugin
# ---------------------------------------------------------------------------


class ColocalizationCostesPlugin:
    """Fijera PlugIn for 2D/3D colocalization and Costes significance analysis."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import colocalization

        titles = _list_open_titles()
        active = api.active_image()
        if not titles and active is None:
            IJ.error("Colocalization & Costes", "No image open.")
            return

        ch1_choices = list(titles)
        if "Active C1" not in ch1_choices:
            ch1_choices.append("Active C1")
        ch2_choices = list(titles)
        if "Active C2" not in ch2_choices:
            ch2_choices.append("Active C2")

        active_is_multichannel = active is not None and (
            active.n_channels >= 2
            or active.image_type == COLOR_RGB
            or (len(titles) == 1 and active.n_slices >= 2)
        )
        if active_is_multichannel:
            default_ch1 = "Active C1"
            default_ch2 = "Active C2"
        elif len(titles) >= 2:
            default_ch1 = titles[0]
            default_ch2 = titles[1]
        else:
            default_ch1 = "Active C1"
            default_ch2 = "Active C2"

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Colocalization & Costes")
            gd.add_choice("Channel_1:", tuple(ch1_choices), default_ch1)
            gd.add_choice("Channel_2:", tuple(ch2_choices), default_ch2)
            gd.add_numeric_field("Costes_randomizations:", 0, 0)
            gd.add_numeric_field("PSF_radius:", 3, 0)
            gd.add_numeric_field("Random_seed:", 0, 0)
            gd.add_checkbox("Use_ROI", False)
            gd.add_checkbox("Joint_threshold", False)
            gd.add_checkbox("Show_cytofluorogram", False)
            gd.show_dialog()
            if gd.was_canceled:
                return

            ch1_spec = (gd.get_next_choice() or default_ch1).strip()
            ch2_spec = (gd.get_next_choice() or default_ch2).strip()
            costes_rand = _safe_int(gd.get_next_number(), 0, minimum=0)
            psf_radius = _safe_int(gd.get_next_number(), 3, minimum=1)
            random_seed = _safe_int(gd.get_next_number(), 0, minimum=0)
            use_roi = bool(gd.get_next_boolean())
            joint_threshold = bool(gd.get_next_boolean())
            show_cyto = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        resolved1 = _resolve_coloc_channel(ch1_spec)
        if resolved1 is None:
            IJ.error("Colocalization & Costes", f"Could not resolve Channel 1: {ch1_spec!r}.")
            return
        resolved2 = _resolve_coloc_channel(ch2_spec)
        if resolved2 is None:
            IJ.error("Colocalization & Costes", f"Could not resolve Channel 2: {ch2_spec!r}.")
            return

        arr1, imp1, label1 = resolved1
        arr2, imp2, label2 = resolved2
        if arr1.shape != arr2.shape:
            IJ.error(
                "Colocalization & Costes",
                f"Channel dimensions differ: {arr1.shape} vs {arr2.shape}.",
            )
            return

        roi = None
        if use_roi:
            roi = imp1.roi or imp2.roi or (active.roi if active is not None else None)

        res = colocalization.colocalize(
            arr1,
            arr2,
            roi=roi,
            costes_randomizations=costes_rand,
            psf_radius=psf_radius,
            seed=random_seed,
            joint_threshold=joint_threshold,
        )

        pair_label = f"{label1} vs {label2}"
        rt = colocalization.coloc_to_results_table(res, label=pair_label)
        _show_results_table(rt, "Results")

        if show_cyto:
            mask_cyto = None
            if roi is not None:
                roi_2d = api.roi_to_mask(roi, (arr1.shape[-2], arr1.shape[-1]))
                mask_cyto = (
                    np.broadcast_to(roi_2d[np.newaxis, :, :], arr1.shape)
                    if arr1.ndim == 3
                    else roi_2d
                )
            hist2d, _, _ = colocalization.cytofluorogram(
                arr1, arr2, bins=256, mask=mask_cyto
            )
            cyto_img = np.flipud(np.log1p(hist2d.T)).astype(np.float32)
            _display_image(
                api.from_numpy(
                    cyto_img,
                    title=f"Cytofluorogram ({pair_label})",
                    show=False,
                )
            )

        p_str = f", P={res.costes_p_value:.4f}" if res.costes_p_value is not None else ""
        IJ.show_status(
            f"Colocalization & Costes: r={res.pearson_r:.4f}, "
            f"tM1={res.manders_tM1:.4f}, tM2={res.manders_tM2:.4f}, "
            f"ICQ={res.li_icq:.4f}{p_str}"
        )


# ---------------------------------------------------------------------------
# 3. SegmentationMorphology3DPlugin
# ---------------------------------------------------------------------------


class SegmentationMorphology3DPlugin:
    """Fijera PlugIn for 3D (and 2D) segmentation, topology cleanup, and morphology."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import analysis3d, morphology3d

        imp = api.active_image()
        if imp is None:
            IJ.error("3D Segmentation & Morphology", "No image open.")
            return

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("3D Segmentation & Morphology")
            gd.add_choice("Method:", SEG3D_METHODS, SEG3D_METHODS[0])
            gd.add_numeric_field("Threshold:", 0.0, 2)
            gd.add_choice("Connectivity:", CONNECTIVITY_CHOICES, "26")
            gd.add_numeric_field("Min_distance:", 2.0, 2)
            gd.add_checkbox("Fill_holes", False)
            gd.add_checkbox("Clear_border", False)
            gd.add_checkbox("Use_calibration_spacing", True)
            gd.add_checkbox("Show_labels", True)
            gd.show_dialog()
            if gd.was_canceled:
                return

            method = (gd.get_next_choice() or SEG3D_METHODS[0]).strip()
            threshold = _safe_float(gd.get_next_number(), 0.0, minimum=0.0)
            conn_str = (gd.get_next_choice() or "26").strip()
            connectivity = int(conn_str) if conn_str in CONNECTIVITY_CHOICES else 26
            min_distance = _safe_float(gd.get_next_number(), 2.0, minimum=0.0)
            fill_holes = bool(gd.get_next_boolean())
            clear_border = bool(gd.get_next_boolean())
            use_cal = bool(gd.get_next_boolean())
            show_labels = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        vol = _extract_channel_2d_or_3d(imp)

        cal = imp.calibration
        if use_cal and cal is not None:
            from pyfiji.ext import volumes as _volumes

            (raw_vz, raw_vy, raw_vx), _ = _volumes._spatial_calibration(
                cal, z_active=(vol.ndim == 3)
            )
            vx = raw_vx if math.isfinite(raw_vx) and raw_vx > 0.0 else 1.0
            vy = raw_vy if math.isfinite(raw_vy) and raw_vy > 0.0 else 1.0
            vz = raw_vz if math.isfinite(raw_vz) and raw_vz > 0.0 else 1.0
            spacing: tuple[float, float, float] = (vz, vy, vx)
        else:
            spacing = (1.0, 1.0, 1.0)

        if threshold > 0.0:
            mask = vol > threshold
        else:
            uniq = np.unique(vol)
            if uniq.size <= 2 and float(uniq.min()) >= 0.0:
                mask = vol > 0.0
            else:
                otsu = _otsu_threshold(vol)
                mask = vol > otsu

        if fill_holes:
            mask = np.asarray(morphology3d.fill_holes_3d(mask, connectivity=connectivity), dtype=bool)
        if clear_border:
            mask = np.asarray(morphology3d.clear_border_3d(mask), dtype=bool)

        if method.lower().startswith("watershed"):
            labels, n_obj = analysis3d.watershed_3d(
                mask,
                min_distance=min_distance,
                spacing=spacing,
                connectivity=connectivity,
            )
        else:
            labels, n_obj = analysis3d.label_objects_3d(mask, connectivity=connectivity)

        measurements = morphology3d.analyze_morphology_3d(
            labels,
            intensity=vol,
            voxel_size=spacing,
        )
        rt = morphology3d.morphology_3d_to_results_table(measurements)
        _show_results_table(rt, "Results")

        if show_labels:
            label_arr = (
                labels.astype(np.uint16)
                if n_obj <= 65535
                else labels.astype(np.float32)
            )
            _display_image(
                api.from_numpy(
                    label_arr,
                    title=f"Labels3D_{imp.title}",
                    calibration=cal.copy() if cal is not None else None,
                    show=False,
                )
            )

        IJ.show_status(
            f"3D Segmentation ({method}): {n_obj} object(s) measured"
        )


# ---------------------------------------------------------------------------
# 4. LAPParticleTrackingPlugin
# ---------------------------------------------------------------------------


def _build_lap_track_overlay(tracks: Any) -> list[roi_module.Roi]:
    """Build color-coded `POLYLINE` `PolygonRoi` entries from `pyfiji.ext.tracking` tracks."""
    overlay_rois: list[roi_module.Roi] = []
    for idx, track in enumerate(tracks):
        ordered = sorted(track.spots, key=lambda s: s.frame)
        if not ordered:
            continue
        xs = [float(sp.x) for sp in ordered]
        ys = [float(sp.y) for sp in ordered]
        roi_type = roi_module.POLYLINE if len(ordered) >= 2 else roi_module.POINT
        track_roi = roi_module.polygon_roi_from_points(
            xs, ys, roi_type, sub_pixel=True
        )
        track_roi.name = f"Track_{track.id}"
        track_roi.stroke_color = TRACK_COLORS[idx % len(TRACK_COLORS)]
        track_roi.stroke_width = 1.5
        track_roi.position = 0
        overlay_rois.append(track_roi)
    return overlay_rois


class LAPParticleTrackingPlugin:
    """Fijera PlugIn for LoG/DoG spot detection and optimal LAP particle tracking."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import tracking

        imp = api.active_image()
        if imp is None:
            IJ.error("LAP Particle Tracking", "No image open.")
            return

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("LAP Particle Tracking")
            gd.add_choice("Detector:", DETECTOR_CHOICES, DETECTOR_CHOICES[0])
            gd.add_numeric_field("Spot_radius:", 2.0, 2)
            gd.add_numeric_field("Quality_threshold:", 0.0, 2)
            gd.add_numeric_field("Max_distance:", 10.0, 2)
            gd.add_numeric_field("Max_gap_frames:", 0, 0)
            gd.add_numeric_field("Min_track_length:", 2, 0)
            gd.add_checkbox("Subpixel", True)
            gd.add_checkbox("Add_overlay", True)
            gd.show_dialog()
            if gd.was_canceled:
                return

            detector = (gd.get_next_choice() or DETECTOR_CHOICES[0]).strip().lower()
            if detector not in ("log", "dog"):
                detector = "log"
            spot_radius = _safe_float(gd.get_next_number(), 2.0, minimum=0.5)
            quality_threshold = _safe_float(gd.get_next_number(), 0.0, minimum=0.0)
            max_distance = _safe_float(gd.get_next_number(), 10.0, minimum=0.0)
            max_gap_frames = _safe_int(gd.get_next_number(), 0, minimum=0)
            min_track_length = _safe_int(gd.get_next_number(), 2, minimum=1)
            subpixel = bool(gd.get_next_boolean())
            add_overlay = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        tracks = tracking.track_spots(
            imp,
            radius=spot_radius,
            threshold=quality_threshold,
            method=detector,
            max_distance=max_distance,
            max_gap_frames=max_gap_frames,
            min_track_length=min_track_length,
            subpixel=subpixel,
        )

        rt = tracking.tracks_to_results_table(tracks)
        _show_results_table(rt, "Results")

        if add_overlay:
            imp.set_overlay(_build_lap_track_overlay(tracks))

        total_spots = sum(len(tr.spots) for tr in tracks)
        IJ.show_status(
            f"LAP Particle Tracking ({detector.upper()}): "
            f"{len(tracks)} track(s), {total_spots} spot(s)"
        )


# ---------------------------------------------------------------------------
# 5. StainDeconvolutionHScorePlugin
# ---------------------------------------------------------------------------


class StainDeconvolutionHScorePlugin:
    """Fijera PlugIn for brightfield stain deconvolution and clinical H-score."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import pathology

        imp = api.active_image()
        if imp is None:
            IJ.error("Stain Deconvolution & H-Score", "No image open.")
            return
        if imp.image_type != COLOR_RGB:
            IJ.error(
                "Stain Deconvolution & H-Score",
                "Active image must be a brightfield COLOR_RGB image.",
            )
            return

        titles = _list_open_titles()
        label_choices = ["None"] + [t for t in titles if t != imp.title]
        if imp.title in titles:
            label_choices.append(imp.title)

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Stain Deconvolution & H-Score")
            gd.add_choice("Stain_preset:", STAIN_PRESETS, "H-DAB")
            gd.add_numeric_field("White_level:", 255.0, 1)
            gd.add_checkbox("Non_negative", True)
            gd.add_checkbox("Reconstruct_RGB", True)
            gd.add_choice("Nuclei_labels:", tuple(label_choices), "None")
            gd.add_numeric_field("Target_stain_index:", 1, 0)
            gd.add_numeric_field("Threshold_1plus:", 0.15, 3)
            gd.add_numeric_field("Threshold_2plus:", 0.35, 3)
            gd.add_numeric_field("Threshold_3plus:", 0.60, 3)
            gd.show_dialog()
            if gd.was_canceled:
                return

            stain_preset = (gd.get_next_choice() or "H-DAB").strip()
            white_level = _safe_float(gd.get_next_number(), 255.0, minimum=1.0)
            non_negative = bool(gd.get_next_boolean())
            reconstruct_rgb = bool(gd.get_next_boolean())
            nuclei_choice = (gd.get_next_choice() or "None").strip()
            target_stain_index = min(
                2, _safe_int(gd.get_next_number(), 1, minimum=0)
            )
            t1 = _safe_float(gd.get_next_number(), 0.15, minimum=0.0)
            t2 = _safe_float(gd.get_next_number(), 0.35, minimum=t1)
            t3 = _safe_float(gd.get_next_number(), 0.60, minimum=t2)
        finally:
            if injected_options:
                macro.set_options(None)

        stain_mat = None
        if stain_preset.lower().startswith("macenko"):
            stain_mat = pathology.estimate_stain_vectors_macenko(
                imp, white_level=white_level
            )
            unmix = pathology.unmix_stains(
                imp,
                stain_matrix=stain_mat,
                white_level=white_level,
                nonneg=non_negative,
            )
        else:
            unmix = pathology.unmix_stains(
                imp,
                stain=stain_preset,
                white_level=white_level,
                nonneg=non_negative,
            )

        conc_imp = api.from_numpy(
            unmix.concentrations.astype(np.float32),
            title=f"StainConcentrations_{imp.title}",
            show=False,
        )
        conc_imp.slice_labels = list(unmix.stain_names)
        _display_image(conc_imp)

        if reconstruct_rgb:
            for idx, name in enumerate(unmix.stain_names):
                rgb_arr = pathology.reconstruct_stain_rgb(
                    unmix.concentrations[idx],
                    unmix.stain_matrix[idx],
                    white_level=white_level,
                )
                _display_image(
                    api.from_numpy(
                        rgb_arr,
                        title=f"Stain_{name}_{imp.title}",
                        rgb=True,
                        show=False,
                    )
                )

        if nuclei_choice and nuclei_choice != "None":
            labels_imp = _find_open_image(nuclei_choice)
            if labels_imp is None:
                IJ.error(
                    "Stain Deconvolution & H-Score",
                    f"Could not find nuclei label image: {nuclei_choice!r}.",
                )
                return
            hres = pathology.quantify_stain_hscore(
                imp,
                labels_imp,
                stain="H-DAB" if stain_mat is not None else stain_preset,
                target_stain_index=target_stain_index,
                thresholds=(t1, t2, t3),
                stain_matrix=stain_mat,
                white_level=white_level,
            )
            row: dict[str, float | str] = {
                "Label": f"{imp.title} ({stain_preset})",
                "Stain_Preset": stain_preset,
                "Target_Stain": unmix.stain_names[target_stain_index],
                "N_Cells": float(hres.cell_labels.size),
                "H_Score": float(hres.h_score),
                "Positive_Fraction": float(hres.positive_fraction),
                "Count_0": float(hres.grade_counts["0"]),
                "Count_1plus": float(hres.grade_counts["1+"]),
                "Count_2plus": float(hres.grade_counts["2+"]),
                "Count_3plus": float(hres.grade_counts["3+"]),
                "Pct_0": float(hres.grade_percentages["0"]),
                "Pct_1plus": float(hres.grade_percentages["1+"]),
                "Pct_2plus": float(hres.grade_percentages["2+"]),
                "Pct_3plus": float(hres.grade_percentages["3+"]),
                "Residual_RMS": float(unmix.residual_rms),
            }
            rt = api.dicts_to_results([row], title="Results", show=True)
            analyzer.set_results_table(rt)
            IJ.show_status(
                f"Stain Deconvolution & H-Score: H={hres.h_score:.2f}, "
                f"pos={100.0 * hres.positive_fraction:.1f}% "
                f"(N={hres.cell_labels.size})"
            )
        else:
            rows = [
                {
                    "Label": f"{imp.title}:{name}",
                    "Stain": name,
                    "Mean_OD": float(np.mean(unmix.concentrations[idx])),
                    "Max_OD": float(np.max(unmix.concentrations[idx])),
                    "Residual_RMS": float(unmix.residual_rms),
                }
                for idx, name in enumerate(unmix.stain_names)
            ]
            rt = api.dicts_to_results(rows, title="Results", show=True)
            analyzer.set_results_table(rt)
            IJ.show_status(
                f"Stain Deconvolution ({stain_preset}): RMS={unmix.residual_rms:.4f}"
            )


# ---------------------------------------------------------------------------
# 6. StitchingRegistrationPlugin
# ---------------------------------------------------------------------------


class StitchingRegistrationPlugin:
    """Fijera PlugIn for subpixel stack registration and 2D tile-grid stitching."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import registration, stitching

        titles = _list_open_titles()
        active = api.active_image()
        if not titles and active is None:
            IJ.error("2D Grid Stitching & Registration", "No image open.")
            return

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("2D Grid Stitching & Registration")
            gd.add_choice("Mode:", STITCH_REG_MODES, STITCH_REG_MODES[0])
            gd.add_choice("Reference:", REG_REFERENCES, REG_REFERENCES[0])
            gd.add_numeric_field("Channel:", 1, 0)
            gd.add_numeric_field("Upsample_factor:", 10, 0)
            gd.add_numeric_field("Grid_rows:", 1, 0)
            gd.add_numeric_field("Grid_cols:", 2, 0)
            gd.add_numeric_field("Overlap_fraction:", 0.15, 3)
            gd.add_choice("Blend_mode:", BLEND_MODES, BLEND_MODES[0])
            gd.add_checkbox("Compute_overlap", True)
            gd.add_string_field("Tile_titles:", "", 24)
            gd.show_dialog()
            if gd.was_canceled:
                return

            mode = (gd.get_next_choice() or STITCH_REG_MODES[0]).strip()
            reference = (gd.get_next_choice() or REG_REFERENCES[0]).strip().lower()
            channel = _safe_int(gd.get_next_number(), 1, minimum=1)
            upsample_factor = _safe_int(gd.get_next_number(), 10, minimum=1)
            grid_rows = _safe_int(gd.get_next_number(), 1, minimum=1)
            grid_cols = _safe_int(gd.get_next_number(), 2, minimum=1)
            overlap_fraction = min(
                0.95, _safe_float(gd.get_next_number(), 0.15, minimum=0.0)
            )
            blend_mode = (gd.get_next_choice() or BLEND_MODES[0]).strip().lower()
            compute_overlap = bool(gd.get_next_boolean())
            tile_titles_raw = (gd.get_next_string() or "").strip()
        finally:
            if injected_options:
                macro.set_options(None)

        if mode.lower().startswith("stitch"):
            n_needed = grid_rows * grid_cols
            tiles_flat: list[object] = []

            if tile_titles_raw:
                req_titles = [
                    tok.strip()
                    for tok in re.split(r"[,;]", tile_titles_raw)
                    if tok.strip()
                ]
                if len(req_titles) != n_needed:
                    IJ.error(
                        "2D Grid Stitching & Registration",
                        f"Expected {n_needed} tile title(s) for a {grid_rows}x{grid_cols} "
                        f"grid, got {len(req_titles)}.",
                    )
                    return
                for t_name in req_titles:
                    t_imp = _find_open_image(t_name)
                    if t_imp is None:
                        IJ.error(
                            "2D Grid Stitching & Registration",
                            f"Open tile image not found: {t_name!r}.",
                        )
                        return
                    tiles_flat.append(t_imp)
            elif active is not None and active.n_slices >= n_needed:
                arr = api.to_numpy(active)
                for idx in range(n_needed):
                    tiles_flat.append(
                        api.from_numpy(
                            arr[idx],
                            title=f"{active.title}_tile_{idx}",
                            rgb=(active.image_type == COLOR_RGB),
                            calibration=(
                                active.calibration.copy()
                                if active.calibration is not None
                                else None
                            ),
                            show=False,
                        )
                    )
            elif len(titles) >= n_needed:
                for t_name in titles[:n_needed]:
                    t_imp = _find_open_image(t_name)
                    if t_imp is not None:
                        tiles_flat.append(t_imp)

            if len(tiles_flat) != n_needed:
                IJ.error(
                    "2D Grid Stitching & Registration",
                    f"Need {n_needed} tile image(s) for {grid_rows}x{grid_cols} stitching; "
                    f"found {len(tiles_flat)}.",
                )
                return

            tile_grid = [
                tiles_flat[r * grid_cols : (r + 1) * grid_cols]
                for r in range(grid_rows)
            ]
            if blend_mode not in BLEND_MODES:
                blend_mode = "linear"

            stitch_res = stitching.stitch_grid(
                tile_grid,
                overlap=overlap_fraction,
                compute_overlap=compute_overlap,
                blend=blend_mode,
                upsample_factor=upsample_factor,
            )

            if isinstance(stitch_res.image, ImagePlus):
                out_imp = _display_image(stitch_res.image)
            else:
                out_imp = _display_image(
                    api.from_numpy(
                        stitch_res.image, title="Stitched_Grid", show=False
                    )
                )

            rows = [
                {
                    "Label": f"Tile_r{r}_c{c}",
                    "Row": float(r),
                    "Col": float(c),
                    "Pos_Y": float(p.y),
                    "Pos_X": float(p.x),
                    "Confidence": float(p.confidence),
                    "RMS_Residual": float(stitch_res.rms_residual),
                }
                for (r, c), p in sorted(stitch_res.placements.items())
            ]
            rt = api.dicts_to_results(rows, title="Results", show=True)
            analyzer.set_results_table(rt)
            IJ.show_status(
                f"Stitched {grid_rows}x{grid_cols} grid -> {out_imp.title} "
                f"(RMS={stitch_res.rms_residual:.3f} px)"
            )
            return

        if active is None:
            IJ.error("2D Grid Stitching & Registration", "No active stack to register.")
            return
        if reference not in REG_REFERENCES:
            reference = "first"
        channel = min(channel, max(1, int(active.n_channels)))

        aligned_imp, shifts = registration.register_stack(
            active,
            reference=reference,
            channel=channel,
            upsample_factor=upsample_factor,
        )
        _display_image(aligned_imp)

        rows = [
            {
                "Label": f"{active.title}:Frame_{idx + 1}",
                "Frame": float(idx + 1),
                "Shift_Y": float(dy),
                "Shift_X": float(dx),
            }
            for idx, (dy, dx) in enumerate(shifts)
        ]
        rt = api.dicts_to_results(rows, title="Results", show=True)
        analyzer.set_results_table(rt)
        IJ.show_status(
            f"Registered {len(shifts)} frame(s) ({reference}) -> {aligned_imp.title}"
        )


# ---------------------------------------------------------------------------
# 7. TrainablePixelClassifierPlugin
# ---------------------------------------------------------------------------


def _parse_sigma_list(raw: str) -> tuple[float, ...]:
    vals: list[float] = []
    for tok in re.split(r"[,;\s]+", (raw or "").strip()):
        if not tok:
            continue
        v = float(tok)
        if v > 0.0:
            vals.append(v)
    return tuple(vals) if vals else (1.0, 2.0)


def _parse_feature_list(raw: str) -> tuple[str, ...]:
    valid = {"gaussian", "gradient", "laplacian", "dog", "hessian", "structure"}
    feats: list[str] = []
    for tok in re.split(r"[,;\s]+", (raw or "").strip().lower()):
        if tok in valid and tok not in feats:
            feats.append(tok)
    return tuple(feats) if feats else ("gaussian", "gradient", "laplacian")


class TrainablePixelClassifierPlugin:
    """Fijera PlugIn for multi-scale Random Forest pixel classification."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import classify

        titles = _list_open_titles()
        active = api.active_image()
        if not titles:
            IJ.error("Trainable Pixel Classifier", "No image open.")
            return

        default_img = active.title if active is not None else titles[0]
        other_titles = [t for t in titles if t != default_img]
        label_choices = ["None", *titles]
        default_label = other_titles[0] if other_titles else "None"

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Trainable Pixel Classifier")
            gd.add_choice("Input_image:", tuple(titles), default_img)
            gd.add_choice("Label_image:", tuple(label_choices), default_label)
            gd.add_string_field("Sigmas:", "1.0,2.0", 16)
            gd.add_string_field("Features:", "gaussian,gradient,laplacian", 24)
            gd.add_numeric_field("Num_trees:", 20, 0)
            gd.add_numeric_field("Max_depth:", 8, 0)
            gd.add_numeric_field("Min_confidence:", 0.0, 2)
            gd.add_numeric_field("Random_seed:", 42, 0)
            gd.add_checkbox("Output_probabilities", False)
            gd.add_file_field("Load_model_JSON:", "")
            gd.add_file_field("Save_model_JSON:", "")
            gd.show_dialog()
            if gd.was_canceled:
                return

            input_title = (gd.get_next_choice() or default_img).strip()
            label_title = (gd.get_next_choice() or default_label).strip()
            sigmas_raw = (gd.get_next_string() or "1.0,2.0").strip()
            features_raw = (
                gd.get_next_string() or "gaussian,gradient,laplacian"
            ).strip()
            num_trees = _safe_int(gd.get_next_number(), 20, minimum=1)
            max_depth = _safe_int(gd.get_next_number(), 8, minimum=1)
            min_confidence = min(
                1.0, _safe_float(gd.get_next_number(), 0.0, minimum=0.0)
            )
            random_seed = _safe_int(gd.get_next_number(), 42, minimum=0)
            output_probs = bool(gd.get_next_boolean())
            load_model_json = (gd.get_next_string() or "").strip()
            save_model_json = (gd.get_next_string() or "").strip()
        finally:
            if injected_options:
                macro.set_options(None)

        input_imp = _find_open_image(input_title)
        if input_imp is None:
            IJ.error(
                "Trainable Pixel Classifier",
                f"Input image not found: {input_title!r}.",
            )
            return

        if load_model_json:
            loaded = classify.classifier_from_json(pathlib.Path(load_model_json))
            if not isinstance(loaded, classify.PixelClassifierModel):
                IJ.error(
                    "Trainable Pixel Classifier",
                    "Loaded JSON model is not a PixelClassifierModel.",
                )
                return
            model = loaded
        else:
            if not label_title or label_title == "None":
                IJ.error(
                    "Trainable Pixel Classifier",
                    "Select a Label_image or specify Load_model_JSON.",
                )
                return
            label_imp = _find_open_image(label_title)
            if label_imp is None:
                IJ.error(
                    "Trainable Pixel Classifier",
                    f"Label image not found: {label_title!r}.",
                )
                return
            sigmas = _parse_sigma_list(sigmas_raw)
            features = _parse_feature_list(features_raw)
            model = classify.train_pixel_classifier(
                input_imp,
                label_imp,
                sigmas=sigmas,
                features=features,
                n_trees=num_trees,
                max_depth=max_depth,
                seed=random_seed,
            )
            if save_model_json:
                save_path = pathlib.Path(save_model_json)
                save_path.parent.mkdir(parents=True, exist_ok=True)
                classify.classifier_to_json(model, path=save_path)

        pred_labels = classify.predict_pixel_labels(
            model, input_imp, min_confidence=min_confidence
        )
        max_cls = int(pred_labels.max()) if pred_labels.size else 0
        out_lbl_arr = (
            pred_labels.astype(np.uint8)
            if max_cls <= 255
            else pred_labels.astype(np.float32)
        )
        cls_imp = _display_image(
            api.from_numpy(
                out_lbl_arr,
                title=f"Classified_{input_imp.title}",
                calibration=(
                    input_imp.calibration.copy()
                    if input_imp.calibration is not None
                    else None
                ),
                show=False,
            )
        )

        if output_probs:
            probs = classify.predict_pixel_probabilities(model, input_imp)
            probs_display = (
                probs.reshape(-1, probs.shape[-2], probs.shape[-1])
                if probs.ndim > 3
                else probs
            )
            _display_image(
                api.from_numpy(
                    probs_display.astype(np.float32),
                    title=f"Probabilities_{input_imp.title}",
                    show=False,
                )
            )

        total_px = max(1, int(pred_labels.size))
        metrics = model.metrics
        train_acc = float(metrics.accuracy) if metrics is not None else math.nan
        oob_acc = (
            float(metrics.oob_accuracy)
            if (metrics is not None and metrics.oob_accuracy is not None)
            else math.nan
        )
        macro_f1 = float(metrics.macro_f1) if metrics is not None else math.nan
        mean_iou = float(metrics.mean_iou) if metrics is not None else math.nan

        rows = []
        for cid, cname in zip(model.classes, model.class_names, strict=False):
            count = int(np.count_nonzero(pred_labels == cid))
            rows.append(
                {
                    "Label": f"{input_imp.title}:{cname}",
                    "Class_ID": float(cid),
                    "Pixel_Count": float(count),
                    "Area_Fraction": float(count / total_px),
                    "Train_Accuracy": train_acc,
                    "OOB_Accuracy": oob_acc,
                    "Macro_F1": macro_f1,
                    "Mean_IoU": mean_iou,
                }
            )
        rt = api.dicts_to_results(rows, title="Results", show=True)
        analyzer.set_results_table(rt)
        IJ.show_status(
            f"Pixel Classifier: {len(model.classes)} class(es), "
            f"acc={train_acc:.3f} -> {cls_imp.title}"
        )


# ---------------------------------------------------------------------------
# 8. PipelineRunnerPlugin
# ---------------------------------------------------------------------------


def _split_variable_assignments(raw: str) -> list[str]:
    text = (raw or "").strip()
    if not text:
        return []
    sep = ";" if ";" in text else ","
    return [tok.strip() for tok in text.split(sep) if tok.strip()]


class PipelineRunnerPlugin:
    """Fijera PlugIn for declarative JSON/YAML headless pipeline execution."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api
        from pyfiji.ext import pipeline

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Declarative Pipeline Runner")
            gd.add_file_field("Pipeline_file:", "")
            gd.add_string_field("Variables:", "", 24)
            gd.add_file_field("Report_JSON:", "")
            gd.add_checkbox("Dry_run", False)
            gd.add_checkbox("Show_output_images", True)
            gd.show_dialog()
            if gd.was_canceled:
                return

            pipeline_file = (gd.get_next_string() or "").strip()
            variables_raw = (gd.get_next_string() or "").strip()
            report_json = (gd.get_next_string() or "").strip()
            dry_run = bool(gd.get_next_boolean())
            show_outputs = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        if not pipeline_file:
            IJ.error("Declarative Pipeline Runner", "No pipeline file specified.")
            return

        spec_path = pathlib.Path(pipeline_file)
        if not spec_path.is_file():
            IJ.error(
                "Declarative Pipeline Runner",
                f"Pipeline file not found: {pipeline_file}",
            )
            return

        var_tokens = _split_variable_assignments(variables_raw)
        parsed_vars = (
            pipeline.parse_cli_variables(var_tokens) if var_tokens else None
        )

        result = pipeline.run_pipeline(
            spec_path,
            variables=parsed_vars,
            dry_run=dry_run,
            report_path=pathlib.Path(report_json) if report_json else None,
        )
        summary = pipeline.pipeline_result_to_dict(result)

        if show_outputs and not dry_run:
            seen_ids: set[int] = set()
            for val in result.outputs.values():
                if isinstance(val, ImagePlus) and id(val) not in seen_ids:
                    seen_ids.add(id(val))
                    _display_image(val)

        rows = [
            {
                "Label": str(step.get("id", "")),
                "Pipeline": str(summary["name"]),
                "Op": str(step.get("op", "")),
                "Status": str(step.get("status", "")),
                "Elapsed_ms": float(step.get("elapsed_ms", 0.0)),
                "Artifact": str(step.get("artifact") or ""),
                "Dry_Run": 1.0 if summary["dry_run"] else 0.0,
            }
            for step in summary["steps"]
        ]
        rt = api.dicts_to_results(rows, title="Results", show=True)
        analyzer.set_results_table(rt)

        mode_tag = "DRY-RUN" if summary["dry_run"] else "OK"
        IJ.show_status(
            f"Pipeline {summary['name']} ({mode_tag}): "
            f"{len(summary['steps'])} step(s) in {summary['elapsed_ms']:.1f} ms"
        )


# ---------------------------------------------------------------------------
# 9-11. Virtual TIFF / OME-TIFF / OME-Zarr I/O Plugins (from examples/plugins/ome_io)
# ---------------------------------------------------------------------------


def _default_ome_tiff_name(imp: ImagePlus) -> str:
    title = (imp.title or "Untitled").strip() or "Untitled"
    lower = title.lower()
    if lower.endswith((".ome.tif", ".ome.tiff")):
        return title
    for ext in (".tiff", ".tif", ".png", ".jpg", ".jpeg", ".bmp", ".npy", ".npz"):
        if lower.endswith(ext):
            title = title[: -len(ext)]
            break
    return f"{title}.ome.tif"


def _infer_ome_axes(imp: ImagePlus) -> str:
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c = max(1, int(imp.n_channels))
    if imp.image_type == COLOR_RGB:
        if n_t == 1 and n_z == 1 and n_c == 1:
            return "YXS"
        if n_t == 1 and n_c == 1:
            return "ZYXS"
        if n_z == 1 and n_c == 1:
            return "TYXS"
        return "TZYXS"
    if n_t == 1 and n_z == 1 and n_c == 1:
        return "YX"
    if n_t == 1 and n_c == 1:
        return "ZYX"
    return "TZCYX"


def _format_calibration_summary(imp: ImagePlus) -> str:
    cal = imp.calibration
    if cal is None:
        return "uncalibrated"
    x_unit = cal.unit or "pixel"
    y_unit = cal.y_unit or x_unit
    z_unit = cal.z_unit or x_unit
    parts = [
        f"pixel_width={cal.pixel_width:g} {x_unit}",
        f"pixel_height={cal.pixel_height:g} {y_unit}",
        f"pixel_depth={cal.pixel_depth:g} {z_unit}",
    ]
    if getattr(cal, "frame_interval", 0.0) and cal.frame_interval > 0.0:
        parts.append(f"frame_interval={cal.frame_interval:g} {cal.time_unit or 'sec'}")
    return ", ".join(parts)


class OpenVirtualOmeTiff:
    """Fijera PlugIn opening a TIFF / OME-TIFF lazily via `TiffVirtualStack`."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api

        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"file_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Open Virtual TIFF / OME-TIFF")
            gd.add_file_field("File_path:", "", 32)
            gd.add_numeric_field("Cache_size:", 4, 0)
            gd.show_dialog()
            if gd.was_canceled:
                return

            file_path = (gd.get_next_string() or "").strip()
            raw_cache = gd.get_next_number()
            cache_size = (
                max(0, int(round(raw_cache))) if not math.isnan(raw_cache) else 4
            )
        finally:
            if injected_options:
                macro.set_options(None)

        if not file_path:
            IJ.error("Open Virtual TIFF / OME-TIFF", "No input file path specified.")
            return

        if not pathlib.Path(file_path).exists():
            IJ.error("Open Virtual TIFF / OME-TIFF", f"File not found: {file_path}")
            return

        imp = api.open_image(file_path, virtual=True)
        if hasattr(imp, "planes") and hasattr(imp.planes, "cache_size"):
            imp.planes.cache_size = cache_size

        _register_or_show_image(imp)

        cal_summary = _format_calibration_summary(imp)
        is_virt = bool(getattr(imp, "is_virtual", lambda: False)())
        IJ.log(
            f"Open Virtual TIFF / OME-TIFF: {imp.title} "
            f"(W={imp.width}, H={imp.height}, C={imp.n_channels}, "
            f"Z={imp.n_slices}, T={imp.n_frames}, virtual={is_virt}, "
            f"cache_size={cache_size}; {cal_summary})"
        )
        IJ.show_status(
            f"Opened virtual stack: {imp.title} "
            f"({imp.width}x{imp.height}, C={imp.n_channels} Z={imp.n_slices} T={imp.n_frames})"
        )


class SaveOmeTiff:
    """Fijera PlugIn saving the active `ImagePlus` as a calibrated OME-TIFF."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api

        imp = api.active_image()
        if imp is None:
            IJ.error("Save as OME-TIFF", "No image open.")
            return

        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"output_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Save as OME-TIFF")
            gd.add_file_field("Output_path:", _default_ome_tiff_name(imp), 32)
            gd.add_choice("Compression:", COMPRESSION_CHOICES, COMPRESSION_CHOICES[0])
            gd.show_dialog()
            if gd.was_canceled:
                return

            output_path = (gd.get_next_string() or "").strip()
            compression_choice = (
                gd.get_next_choice() or COMPRESSION_CHOICES[0]
            ).strip()
        finally:
            if injected_options:
                macro.set_options(None)

        if not output_path:
            IJ.error("Save as OME-TIFF", "No output file path specified.")
            return

        compression_arg = (
            None
            if compression_choice.lower() in ("", "none", "uncompressed")
            else compression_choice
        )
        written = api.save_ome_tiff(imp, output_path, compression=compression_arg)
        axes = _infer_ome_axes(imp)
        IJ.log(
            f"Save as OME-TIFF: wrote {written} "
            f"(axes={axes}, C={imp.n_channels}, Z={imp.n_slices}, "
            f"T={imp.n_frames}, compression={compression_choice})"
        )
        IJ.show_status(f"Saved OME-TIFF: {written.name} ({axes})")


def _default_zarr_output_name(imp: ImagePlus) -> str:
    title = (imp.title or "Untitled").strip() or "Untitled"
    lower = title.lower()
    if lower.endswith(".ome.zarr"):
        return title
    for ext in (
        ".zarr",
        ".ome.tiff",
        ".ome.tif",
        ".tiff",
        ".tif",
        ".png",
        ".jpg",
        ".jpeg",
        ".bmp",
        ".npy",
        ".npz",
    ):
        if lower.endswith(ext):
            title = title[: -len(ext)]
            break
    return f"{title}.ome.zarr"


def _infer_zarr_axes(imp: ImagePlus) -> str:
    n_t = max(1, int(imp.n_frames))
    n_z = max(1, int(imp.n_slices))
    n_c_raw = max(1, int(imp.n_channels))
    n_c = n_c_raw * 3 if imp.image_type == COLOR_RGB else n_c_raw
    sizes = {
        "T": n_t,
        "C": n_c,
        "Z": n_z,
        "Y": max(1, int(imp.height)),
        "X": max(1, int(imp.width)),
    }
    return "".join(
        ax for ax in ("T", "C", "Z", "Y", "X") if ax in ("Y", "X") or sizes[ax] > 1
    )


class SaveOmeZarr:
    """Fijera PlugIn saving the active `ImagePlus` as an OME-NGFF `.ome.zarr` store."""

    def run(self, arg: str = "") -> None:
        from pyfiji import api

        imp = api.active_image()
        if imp is None:
            IJ.error("Save as OME-Zarr", "No image open.")
            return

        injected_options = False
        if arg and macro.get_options() is None:
            stripped = arg.strip()
            if "=" in stripped:
                macro.set_options(stripped)
            elif stripped:
                macro.set_options(f"output_path=[{stripped}]")
            injected_options = macro.get_options() is not None

        try:
            gd = GenericDialog("Save as OME-Zarr")
            gd.add_file_field("Output_path:", _default_zarr_output_name(imp), 32)
            gd.add_numeric_field("Levels:", 1, 0)
            gd.show_dialog()
            if gd.was_canceled:
                return

            output_path = (gd.get_next_string() or "").strip()
            raw_levels = gd.get_next_number()
            levels = max(1, int(round(raw_levels))) if not math.isnan(raw_levels) else 1
        finally:
            if injected_options:
                macro.set_options(None)

        if not output_path:
            IJ.error("Save as OME-Zarr", "No output file path specified.")
            return

        try:
            written = api.save_ome_zarr(imp, output_path, levels=levels)
        except ImportError as exc:
            IJ.error("Save as OME-Zarr", str(exc))
            return
        axes = _infer_zarr_axes(imp)
        IJ.log(
            f"Save as OME-Zarr: wrote {written} "
            f"(axes={axes}, levels={levels}, C={imp.n_channels}, "
            f"Z={imp.n_slices}, T={imp.n_frames})"
        )
        IJ.show_status(f"Saved OME-Zarr: {written.name} ({axes}, levels={levels})")


# ---------------------------------------------------------------------------
# Suite descriptors & opt-in idempotent installer
# ---------------------------------------------------------------------------

BIOIMAGING_PLUGIN_SPECS: tuple[tuple[str, type], ...] = (
    (DECONVOLUTION_LABEL, DeconvolutionPlugin),
    (COLOC_COSTES_LABEL, ColocalizationCostesPlugin),
    (SEG_MORPH_3D_LABEL, SegmentationMorphology3DPlugin),
    (LAP_TRACKING_LABEL, LAPParticleTrackingPlugin),
    (STAIN_HSCORE_LABEL, StainDeconvolutionHScorePlugin),
    (STITCH_REG_LABEL, StitchingRegistrationPlugin),
    (PIXEL_CLASSIFIER_LABEL, TrainablePixelClassifierPlugin),
    (PIPELINE_RUNNER_LABEL, PipelineRunnerPlugin),
)

OME_IO_PLUGIN_SPECS: tuple[tuple[str, type], ...] = (
    (OPEN_COMMAND_LABEL, OpenVirtualOmeTiff),
    (SAVE_COMMAND_LABEL, SaveOmeTiff),
    (SAVE_ZARR_COMMAND_LABEL, SaveOmeZarr),
)

PLUGIN_SPECS: tuple[tuple[str, type], ...] = (
    BIOIMAGING_PLUGIN_SPECS + OME_IO_PLUGIN_SPECS
)


def get_plugins() -> list[dict[str, object]]:
    """Return `fijera.plugins` / `pyfiji.plugins` descriptors for all 11 suite commands."""
    return [
        {
            "menu": MENU_PATH,
            "label": label,
            "command": cls,
            "arg": "",
        }
        for label, cls in PLUGIN_SPECS
    ]


def register_pyfiji_plugin(menus: Any) -> list[dict[str, object]]:
    """Entry-point hook compatible with `pyfiji.ext.entry_points`."""
    return get_plugins()


class _SuiteEntryPoint:
    name = "bioimaging_suite"
    value = "pyfiji.ext.bioimaging_plugins:get_plugins"
    group = "fijera.plugins"

    def load(self) -> Any:
        return get_plugins


def install_bioimaging_suite(menus: Any = None) -> list[str]:
    """Opt-in installer for the 11 cleanroom Layer-B bioimaging & OME I/O commands.

    Display-free when `menus is None` (registers commands into `executer.COMMANDS`
    without importing Qt or touching any menu bar). When `menus` is supplied, also
    adds rows under `Plugins>Fijera Bioimaging`. Idempotent across repeated calls,
    and never auto-called on bare install so ADR 0023 `invented == 0` always holds.
    """
    from pyfiji.ext import entry_points

    return entry_points.install(
        menus=menus,
        entry_points_provider=[_SuiteEntryPoint()],
    )
