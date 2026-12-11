"""NOT A TRANSCRIPTION — cleanroom Layer-B Fourier destriping, wavelets, Gabor, phasors, and TIE phase retrieval.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `bandpass_filter_2d`: smooth Gaussian FFT bandpass filter with optional horizontal
    or vertical stripe-suppression angular wedge and intensity autoscaling.
  * `destripe_fourier_2d`: rotated Gaussian wedge notch orthogonal to arbitrary stripe
    angle `angle_deg`, suppressing directional curtain/striping artifacts while keeping DC.
  * `atrous_decompose_2d` & `atrous_reconstruct_2d`: B3-spline isotropic undecimated
    *à trous* wavelet transform and exact telescoping-sum reconstruction.
  * `wavelet_denoise_2d`: per-scale MAD noise estimation and soft/hard/BayesShrink
    thresholding across *à trous* detail scales.
  * `gabor_filter_bank_2d`: oriented multi-wavelength 2D complex Gabor filter bank.
  * `PhasorResult`, `compute_phasor`, & `select_phasor_region`: discrete Fourier harmonic
    FLIM/spectral phasor projection, lifetime retrieval, and reciprocal mask selection.
  * `retrieve_phase_tie`: regularized FFT Teague-Helmholtz Poisson solver for the
    Transport-of-Intensity Equation (TIE) quantitative phase retrieval.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "PhasorResult",
    "atrous_decompose_2d",
    "atrous_reconstruct_2d",
    "bandpass_filter_2d",
    "compute_phasor",
    "destripe_fourier_2d",
    "gabor_filter_bank_2d",
    "retrieve_phase_tie",
    "select_phasor_region",
    "wavelet_denoise_2d",
]

_EPS = 1e-12
_MAD_NORMAL_SCALE = 0.6744897501960817
_B3_KERNEL = np.array([1.0, 4.0, 6.0, 4.0, 1.0], dtype=np.float64) / 16.0
_VALID_PAD_MODES = ("reflect", "edge", "wrap", "constant")
_VALID_STRIPE_MODES = ("none", "horizontal", "vertical")
_VALID_WAVELET_MODES = ("soft", "hard", "bayes")


@dataclass(frozen=True)
class PhasorResult:
    """Result of discrete Fourier harmonic phasor projection."""

    g: np.ndarray
    s: np.ndarray
    modulation: np.ndarray
    phase_rad: np.ndarray
    tau_phase_ns: np.ndarray | None
    tau_mod_ns: np.ndarray | None
    intensity: np.ndarray
    harmonic: int
    frequency_mhz: float | None
    var_g: np.ndarray | None = None
    var_s: np.ndarray | None = None


def _validate_positive_float(value: float, name: str) -> float:
    """Validate that `value` is a finite strictly positive float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a positive number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _validate_nonneg_float(value: float, name: str) -> float:
    """Validate that `value` is a finite non-negative float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {value!r}")
    return val


def _validate_finite_float(value: float, name: str) -> float:
    """Validate that `value` is a finite float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number; got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return val


def _validate_int_min(value: int, name: str, minimum: int) -> int:
    """Validate an integer parameter `>= minimum`."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}; got {value!r}")
    iv = int(value)
    if iv < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {value!r}")
    return iv


def _validate_pad_mode(pad_mode: str) -> str:
    """Validate boundary padding mode."""
    mode = str(pad_mode).strip().lower()
    if mode not in _VALID_PAD_MODES:
        raise ValueError(f"pad_mode must be one of {_VALID_PAD_MODES}; got {pad_mode!r}")
    return mode


def _next_fast_len(target: int) -> int:
    """Return the smallest 5-smooth integer >= `target` for fast FFT execution."""
    if target <= 1:
        return 1
    best = 1 << (target - 1).bit_length()
    p2 = 1
    while p2 < best:
        p3 = p2
        while p3 < best:
            p5 = p3
            while p5 < target:
                p5 *= 5
            if p5 < best:
                best = p5
            p3 *= 3
        p2 *= 2
    return best


def _extract_2d_array(image: Any, name: str = "image") -> np.ndarray:
    """Validate and convert an array-like input into a finite non-empty 2D `float64` array."""
    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError(f"{name} must be a 2-D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"{name} cannot be empty; got shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} contains non-finite values")
    return arr


def _extract_2d_or_single_plane(image: Any, name: str = "image") -> np.ndarray:
    """Extract a 2D `float64` array from an array-like or single-plane `ImagePlus`."""
    if isinstance(image, ImagePlus):
        if image.image_type == COLOR_RGB:
            raise ValueError(f"{name} cannot be a COLOR_RGB ImagePlus for scalar 2D ops")
        nT, nZ, nC, h, w = image.planes.shape
        if nT != 1 or nZ != 1 or nC != 1:
            raise ValueError(
                f"{name} ImagePlus must be single-plane (1, 1, 1, H, W); got {(nT, nZ, nC, h, w)}"
            )
        return _extract_2d_array(image.planes.plane(0, 0, 0), name=name)
    return _extract_2d_array(image, name=name)


def _unpack_rgb_plane(packed: np.ndarray) -> np.ndarray:
    """Unpack `(H, W)` `uint32` `0xFFRRGGBB` into `(H, W, 3)` `uint8`."""
    u32 = np.asarray(packed, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def _cast_to_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast floating-point result cleanly to target `ImagePlus` pixel dtype."""
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        return np.clip(np.rint(arr), info.min, info.max).astype(dtype)
    return arr.astype(dtype)


def _clone_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, LUTs, composite mode, slice labels, and properties on `dst`."""
    if src._calibration is not None:
        dst.set_calibration(replace(src._calibration))
    elif src.calibration is not None:
        dst.set_calibration(replace(src.calibration))
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    if src.luts:
        dst.luts = [Lut(np.array(lut.palette), min=lut.min, max=lut.max) for lut in src.luts]
        dst._color_model = Lut(
            np.array(dst.luts[0].palette), min=dst.luts[0].min, max=dst.luts[0].max
        )
    dst.composite = bool(src.composite)
    dst.display_mode = src.display_mode
    dst.custom_luts = bool(src.custom_luts)
    dst.open_as_hyperstack = bool(src.open_as_hyperstack)
    dst.dimensions_set = bool(src.dimensions_set)
    dst.signed_int = bool(src.signed_int)
    if src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for key in src.props:
        dst.set_prop(key, src.props[key])
    props = src.get_properties()
    if props is not None:
        for key in props:
            dst.set_property(key, props[key])


def _transform_image_plus_2d(
    imp: ImagePlus,
    plane_fn: Any,
    title_prefix: str,
) -> ImagePlus:
    """Transform each 2D plane (or RGB channel) of an `ImagePlus` preserving metadata."""
    nT, nZ, nC, h, w = imp.planes.shape
    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)
    is_rgb = imp.image_type == COLOR_RGB

    for t in range(nT):
        for c in range(nC):
            for z in range(nZ):
                plane = imp.planes.plane(t, z, c)
                if not is_rgb:
                    res = plane_fn(_extract_2d_array(plane))
                    out_arr[t, z, c] = _cast_to_dtype(res, out_dtype)
                else:
                    rgb = _unpack_rgb_plane(plane)
                    ch_out = [
                        _cast_to_dtype(
                            plane_fn(_extract_2d_array(rgb[..., ch])),
                            np.dtype(np.uint8),
                        )
                        for ch in range(3)
                    ]
                    out_arr[t, z, c] = color_processor.pack_rgb(
                        np.stack(ch_out, axis=-1)
                    )

    title = f"{title_prefix}_{imp.title}" if imp.title else title_prefix
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=imp.image_type)
    _clone_image_metadata(imp, out_imp)
    return out_imp


def _pad_for_fft(
    arr: np.ndarray,
    pad_y: int,
    pad_x: int,
    pad_mode: str,
) -> tuple[np.ndarray, int, int, int, int]:
    """Pad `(H, W)` array to fast FFT dimensions and return `(padded, top, left, fh, fw)`."""
    h, w = arr.shape
    if pad_mode == "wrap":
        return arr, 0, 0, h, w

    fh = _next_fast_len(h + 2 * pad_y)
    fw = _next_fast_len(w + 2 * pad_x)
    top = (fh - h) // 2
    bottom = fh - h - top
    left = (fw - w) // 2
    right = fw - w - left

    if pad_mode == "constant":
        padded = np.pad(arr, ((top, bottom), (left, right)), mode="constant", constant_values=0.0)
    else:
        eff_y = "edge" if (pad_mode == "reflect" and h <= 1) else pad_mode
        eff_x = "edge" if (pad_mode == "reflect" and w <= 1) else pad_mode
        if eff_y == eff_x:
            padded = np.pad(arr, ((top, bottom), (left, right)), mode=eff_y)
        else:
            tmp = np.pad(arr, ((top, bottom), (0, 0)), mode=eff_y)
            padded = np.pad(tmp, ((0, 0), (left, right)), mode=eff_x)
    return padded, top, left, fh, fw


def _bandpass_plane(
    arr: np.ndarray,
    *,
    filter_large: float,
    filter_small: float,
    stripe_mode: str,
    tolerance_pct: float,
    autoscale: bool,
    pad_mode: str,
) -> np.ndarray:
    """Execute 2D Gaussian FFT bandpass on a single `float64` `(H, W)` array."""
    h, w = arr.shape
    pad_y = min(max(16, int(math.ceil(filter_large))), max(16, h))
    pad_x = min(max(16, int(math.ceil(filter_large))), max(16, w))
    padded, top, left, fh, fw = _pad_for_fft(arr, pad_y, pad_x, pad_mode)

    fy = np.fft.fftfreq(fh)[:, None]
    fx = np.fft.rfftfreq(fw)[None, :]
    r2 = fy * fy + fx * fx

    h_large = 1.0 - np.exp(-2.0 * (filter_large * filter_large) * r2)
    h_small = np.exp(-2.0 * (filter_small * filter_small) * r2) if filter_small > 0.0 else 1.0
    transfer = h_large * h_small

    if stripe_mode != "none":
        if tolerance_pct > 0.0:
            sigma_theta = max(1e-6, (tolerance_pct / 100.0) * (0.5 * math.pi))
            if stripe_mode == "horizontal":
                alpha = np.arctan2(np.abs(fx), np.abs(fy))
            else:
                alpha = np.arctan2(np.abs(fy), np.abs(fx))
            wedge = 1.0 - np.exp(-0.5 * (alpha / sigma_theta) ** 2)
            wedge[0, 0] = 0.0
        else:
            if stripe_mode == "horizontal":
                wedge = np.where(np.abs(fx) > 0.0, 1.0, 0.0)
            else:
                wedge = np.where(np.abs(fy) > 0.0, 1.0, 0.0)
        transfer = transfer * wedge

    spec = np.fft.rfft2(padded)
    out_full = np.fft.irfft2(spec * transfer, s=(fh, fw))
    out = out_full[top : top + h, left : left + w]

    if autoscale:
        in_min = float(np.min(arr))
        in_max = float(np.max(arr))
        out_min = float(np.min(out))
        out_max = float(np.max(out))
        out_span = out_max - out_min
        in_span = in_max - in_min
        if out_span > 1e-15 and in_span > 0.0:
            out = in_min + (out - out_min) * (in_span / out_span)
        else:
            out = np.full(arr.shape, in_min, dtype=np.float64)

    return np.asarray(out, dtype=np.float64)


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
    """Smooth 2D Gaussian FFT bandpass filter with optional directional stripe suppression.

    Attenuates spatial structures larger than `filter_large` pixels (low frequencies /
    slow shading) and smaller than `filter_small` pixels (high frequencies / pixel noise).
    """
    f_large = _validate_positive_float(filter_large, "filter_large")
    f_small = _validate_nonneg_float(filter_small, "filter_small")
    if f_large <= f_small:
        raise ValueError(
            f"filter_large ({f_large}) must be strictly greater than filter_small ({f_small})"
        )
    stripe_mode = str(suppress_stripes).strip().lower()
    if stripe_mode not in _VALID_STRIPE_MODES:
        raise ValueError(
            f"suppress_stripes must be one of {_VALID_STRIPE_MODES}; got {suppress_stripes!r}"
        )
    tol = _validate_nonneg_float(tolerance_pct, "tolerance_pct")
    if tol > 100.0:
        raise ValueError(f"tolerance_pct must be in [0, 100]; got {tolerance_pct!r}")
    pmode = _validate_pad_mode(pad_mode)

    if isinstance(image, ImagePlus):
        return _transform_image_plus_2d(
            image,
            lambda plane: _bandpass_plane(
                plane,
                filter_large=f_large,
                filter_small=f_small,
                stripe_mode=stripe_mode,
                tolerance_pct=tol,
                autoscale=bool(autoscale),
                pad_mode=pmode,
            ),
            "bandpass",
        )

    arr = _extract_2d_array(image)
    return _bandpass_plane(
        arr,
        filter_large=f_large,
        filter_small=f_small,
        stripe_mode=stripe_mode,
        tolerance_pct=tol,
        autoscale=bool(autoscale),
        pad_mode=pmode,
    )


def _destripe_plane(
    arr: np.ndarray,
    *,
    angle_deg: float,
    sigma_perp: float,
    sigma_parallel: float,
    dc_protect: float,
    pad_mode: str,
) -> np.ndarray:
    """Execute rotated Gaussian wedge notch destriping on a 2D `float64` array."""
    h, w = arr.shape
    pad_y = min(h, max(16, h // 4))
    pad_x = min(w, max(16, w // 4))
    padded, top, left, fh, fw = _pad_for_fft(arr, pad_y, pad_x, pad_mode)

    scale_len = float(max(fh, fw))
    ky = np.fft.fftfreq(fh)[:, None] * scale_len
    kx = np.fft.rfftfreq(fw)[None, :] * scale_len

    theta = math.radians(angle_deg)
    c_th = math.cos(theta)
    s_th = math.sin(theta)
    k_parallel = kx * c_th + ky * s_th
    k_perp = -kx * s_th + ky * c_th

    r_bins = np.hypot(kx, ky)
    if dc_protect > 0.0:
        dc_mask = 1.0 - np.exp(-0.5 * (r_bins / dc_protect) ** 2)
    else:
        dc_mask = np.where(r_bins > 0.0, 1.0, 0.0)

    w_eff = np.hypot(sigma_parallel, np.abs(k_perp) * math.radians(sigma_perp))
    w_eff = np.maximum(w_eff, _EPS)
    notch = 1.0 - dc_mask * np.exp(-0.5 * (k_parallel / w_eff) ** 2)
    notch[0, 0] = 1.0

    spec = np.fft.rfft2(padded)
    out_full = np.fft.irfft2(spec * notch, s=(fh, fw))
    return np.asarray(out_full[top : top + h, left : left + w], dtype=np.float64)


def destripe_fourier_2d(
    image: np.ndarray | ImagePlus,
    *,
    angle_deg: float = 0.0,
    sigma_perp: float = 3.0,
    sigma_parallel: float = 0.5,
    dc_protect: float = 2.0,
    pad_mode: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Suppress directional curtain or illumination stripes via a rotated Gaussian wedge notch.

    Stripes oriented at `angle_deg` degrees from the horizontal `+x` axis concentrate
    energy orthogonal to the stripe direction (`k_parallel = 0`). A smooth Gaussian wedge
    notch suppresses those directional frequencies while preserving central DC.
    """
    ang = _validate_finite_float(angle_deg, "angle_deg")
    s_perp = _validate_nonneg_float(sigma_perp, "sigma_perp")
    s_par = _validate_nonneg_float(sigma_parallel, "sigma_parallel")
    if s_perp + s_par <= 0.0:
        raise ValueError("At least one of sigma_perp or sigma_parallel must be > 0")
    dc_prot = _validate_nonneg_float(dc_protect, "dc_protect")
    pmode = _validate_pad_mode(pad_mode)

    if isinstance(image, ImagePlus):
        return _transform_image_plus_2d(
            image,
            lambda plane: _destripe_plane(
                plane,
                angle_deg=ang,
                sigma_perp=s_perp,
                sigma_parallel=s_par,
                dc_protect=dc_prot,
                pad_mode=pmode,
            ),
            "destripe",
        )

    arr = _extract_2d_array(image)
    return _destripe_plane(
        arr,
        angle_deg=ang,
        sigma_perp=s_perp,
        sigma_parallel=s_par,
        dc_protect=dc_prot,
        pad_mode=pmode,
    )


def _b3_smooth_2d(arr: np.ndarray, step: int) -> np.ndarray:
    """Separable 2D B3-spline smoothing with dilation `step` and reflect boundary padding."""
    h, w = arr.shape
    pad = 2 * step
    mode_y = "edge" if h <= 1 else "reflect"
    mode_x = "edge" if w <= 1 else "reflect"

    py = np.pad(arr, ((pad, pad), (0, 0)), mode=mode_y)
    tmp = (
        _B3_KERNEL[0] * py[0:h, :]
        + _B3_KERNEL[1] * py[step : step + h, :]
        + _B3_KERNEL[2] * py[2 * step : 2 * step + h, :]
        + _B3_KERNEL[3] * py[3 * step : 3 * step + h, :]
        + _B3_KERNEL[4] * py[4 * step : 4 * step + h, :]
    )

    px = np.pad(tmp, ((0, 0), (pad, pad)), mode=mode_x)
    out = (
        _B3_KERNEL[0] * px[:, 0:w]
        + _B3_KERNEL[1] * px[:, step : step + w]
        + _B3_KERNEL[2] * px[:, 2 * step : 2 * step + w]
        + _B3_KERNEL[3] * px[:, 3 * step : 3 * step + w]
        + _B3_KERNEL[4] * px[:, 4 * step : 4 * step + w]
    )
    return out


def atrous_decompose_2d(
    image: np.ndarray | ImagePlus,
    *,
    scales: int = 4,
) -> tuple[list[np.ndarray], np.ndarray]:
    """Compute the B3-spline isotropic undecimated *à trous* wavelet transform.

    Returns `(detail_planes, residual)` where `detail_planes` is `[W_1, ..., W_J]`
    and `sum(detail_planes) + residual` reconstructs the input to machine precision.
    """
    n_scales = _validate_int_min(scales, "scales", 1)
    current = _extract_2d_or_single_plane(image)

    details: list[np.ndarray] = []
    for level in range(n_scales):
        step = 1 << level
        smoothed = _b3_smooth_2d(current, step)
        details.append(current - smoothed)
        current = smoothed
    return details, current


def atrous_reconstruct_2d(
    details: Sequence[np.ndarray],
    residual: np.ndarray,
) -> np.ndarray:
    """Reconstruct a 2D array from *à trous* `(details, residual)` planes."""
    res = _extract_2d_array(residual, name="residual")
    acc = np.array(res, dtype=np.float64)
    for idx, plane in enumerate(details):
        w_plane = _extract_2d_array(plane, name=f"details[{idx}]")
        if w_plane.shape != res.shape:
            raise ValueError(
                f"details[{idx}] shape {w_plane.shape} does not match residual shape {res.shape}"
            )
        acc = acc + w_plane
    return acc


def _wavelet_denoise_plane(
    arr: np.ndarray,
    *,
    scales: int,
    k_sigma: float,
    mode: str,
    preserve_set: frozenset[int],
) -> np.ndarray:
    """Denoise a single 2D `float64` plane via MAD per-scale *à trous* thresholding."""
    details, residual = atrous_decompose_2d(arr, scales=scales)
    cleaned: list[np.ndarray] = []
    for idx, w_plane in enumerate(details):
        scale_num = idx + 1
        if scale_num in preserve_set or k_sigma == 0.0:
            cleaned.append(w_plane)
            continue

        med = float(np.median(w_plane))
        mad = float(np.median(np.abs(w_plane - med)))
        sigma_j = mad / _MAD_NORMAL_SCALE
        if sigma_j <= 0.0:
            cleaned.append(w_plane)
            continue

        if mode == "hard":
            thr = k_sigma * sigma_j
            cleaned.append(np.where(np.abs(w_plane) >= thr, w_plane, 0.0))
        elif mode == "soft":
            thr = k_sigma * sigma_j
            cleaned.append(np.sign(w_plane) * np.maximum(np.abs(w_plane) - thr, 0.0))
        else:
            var_y = float(np.mean(w_plane * w_plane))
            sigma_x = math.sqrt(max(0.0, var_y - sigma_j * sigma_j))
            if sigma_x <= _EPS:
                cleaned.append(np.zeros_like(w_plane))
            else:
                thr = (k_sigma / 3.0) * (sigma_j * sigma_j) / sigma_x
                cleaned.append(np.sign(w_plane) * np.maximum(np.abs(w_plane) - thr, 0.0))

    return atrous_reconstruct_2d(cleaned, residual)


def wavelet_denoise_2d(
    image: np.ndarray | ImagePlus,
    *,
    scales: int = 4,
    k_sigma: float = 3.0,
    mode: str = "soft",
    preserve_scales: Sequence[int] | None = None,
) -> np.ndarray | ImagePlus:
    """Denoise a 2D image or `ImagePlus` using MAD *à trous* wavelet thresholding.

    Estimates noise standard deviation `sigma_j = MAD(W_j) / 0.6745` per detail scale
    and applies `"soft"`, `"hard"`, or `"bayes"` (BayesShrink) thresholding. Scales listed
    in 1-based `preserve_scales` (`1..scales`) are kept unthresholded.
    """
    n_scales = _validate_int_min(scales, "scales", 1)
    k_val = _validate_nonneg_float(k_sigma, "k_sigma")
    mode_norm = str(mode).strip().lower()
    if mode_norm not in _VALID_WAVELET_MODES:
        raise ValueError(f"mode must be one of {_VALID_WAVELET_MODES}; got {mode!r}")

    preserve_list: list[int] = []
    if preserve_scales is not None:
        for entry in preserve_scales:
            s_idx = _validate_int_min(entry, "preserve_scales entry", 1)
            if s_idx > n_scales:
                raise ValueError(
                    f"preserve_scales entry {s_idx} exceeds scales={n_scales}"
                )
            preserve_list.append(s_idx)
    preserve_set = frozenset(preserve_list)

    if isinstance(image, ImagePlus):
        return _transform_image_plus_2d(
            image,
            lambda plane: _wavelet_denoise_plane(
                plane,
                scales=n_scales,
                k_sigma=k_val,
                mode=mode_norm,
                preserve_set=preserve_set,
            ),
            "wdenoise",
        )

    arr = _extract_2d_array(image)
    return _wavelet_denoise_plane(
        arr,
        scales=n_scales,
        k_sigma=k_val,
        mode=mode_norm,
        preserve_set=preserve_set,
    )


def _complex_gabor_kernel(
    wavelength: float,
    theta: float,
    aspect_ratio: float,
    bandwidth: float,
) -> np.ndarray:
    """Construct a zero-mean 2D complex Gabor kernel `(kh, kw)`."""
    pow2 = 2.0 ** bandwidth
    sigma = (wavelength / math.pi) * math.sqrt(0.5 * math.log(2.0)) * ((pow2 + 1.0) / (pow2 - 1.0))
    sigma_y = sigma / aspect_ratio
    rad = max(1, int(math.ceil(3.0 * max(sigma, sigma_y))))

    coords = np.arange(-rad, rad + 1, dtype=np.float64)
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    c_th = math.cos(theta)
    s_th = math.sin(theta)
    x_rot = xx * c_th + yy * s_th
    y_rot = -xx * s_th + yy * c_th

    gauss = (aspect_ratio / (2.0 * math.pi * sigma * sigma)) * np.exp(
        -0.5 * ((x_rot * x_rot + (aspect_ratio * y_rot) ** 2) / (sigma * sigma))
    )
    carrier = np.exp(1j * (2.0 * math.pi / wavelength) * x_rot)
    kernel = gauss * carrier
    kernel = kernel - np.mean(kernel)
    return np.asarray(kernel, dtype=np.complex128)


def gabor_filter_bank_2d(
    image: np.ndarray | ImagePlus,
    *,
    orientations: int = 8,
    wavelengths: Sequence[float] = (4.0, 8.0, 16.0),
    aspect_ratio: float = 0.5,
    bandwidth: float = 1.0,
) -> dict[str, np.ndarray]:
    """Evaluate an oriented multi-wavelength 2D complex Gabor filter bank via FFT convolution.

    Returns a dictionary containing:
      * `responses`: complex128 array of shape `(O, L, H, W)`
      * `energy`: float64 L2 energy map of shape `(H, W)`
      * `max_orientation_rad`: float64 dominant orientation map in `[0, pi)` of shape `(H, W)`
      * `orientations_rad`: float64 array of shape `(O,)`
      * `wavelengths`: float64 array of shape `(L,)`
    """
    arr = _extract_2d_or_single_plane(image)
    n_ori = _validate_int_min(orientations, "orientations", 1)
    wl_list = [_validate_positive_float(w, "wavelength") for w in wavelengths]
    if not wl_list:
        raise ValueError("wavelengths must be non-empty")
    gamma = _validate_positive_float(aspect_ratio, "aspect_ratio")
    bw = _validate_positive_float(bandwidth, "bandwidth")

    ori_rad = np.linspace(0.0, math.pi, n_ori, endpoint=False, dtype=np.float64)
    wl_arr = np.asarray(wl_list, dtype=np.float64)

    pow2 = 2.0 ** bw
    max_sigma = (
        (float(np.max(wl_arr)) / math.pi)
        * math.sqrt(0.5 * math.log(2.0))
        * ((pow2 + 1.0) / (pow2 - 1.0))
    )
    max_rad = max(1, int(math.ceil(3.0 * max(max_sigma, max_sigma / gamma))))

    h, w = arr.shape
    padded, top, left, fh, fw = _pad_for_fft(arr, max_rad, max_rad, "reflect")
    img_fft = np.fft.fft2(padded)

    responses = np.empty((n_ori, len(wl_list), h, w), dtype=np.complex128)
    for o_idx, theta in enumerate(ori_rad):
        for l_idx, lam in enumerate(wl_list):
            kernel = _complex_gabor_kernel(lam, float(theta), gamma, bw)
            kh, kw = kernel.shape
            k_pad = np.zeros((fh, fw), dtype=np.complex128)
            k_pad[:kh, :kw] = kernel
            k_shifted = np.roll(k_pad, shift=(-(kh // 2), -(kw // 2)), axis=(0, 1))
            conv = np.fft.ifft2(img_fft * np.fft.fft2(k_shifted))
            responses[o_idx, l_idx] = conv[top : top + h, left : left + w]

    mag_sq = responses.real * responses.real + responses.imag * responses.imag
    energy = np.sqrt(np.sum(mag_sq, axis=(0, 1)))
    ori_energy = np.sum(mag_sq, axis=1)
    max_ori = ori_rad[np.argmax(ori_energy, axis=0)]

    return {
        "responses": responses,
        "energy": np.asarray(energy, dtype=np.float64),
        "max_orientation_rad": np.asarray(max_ori, dtype=np.float64),
        "orientations_rad": ori_rad,
        "wavelengths": wl_arr,
    }


def _extract_phasor_stack(stack: Any, axis: int) -> tuple[np.ndarray, int]:
    """Normalize `(T, H, W)` / ND array or multi-slice/multi-frame `ImagePlus` for phasor."""
    if isinstance(stack, ImagePlus):
        if stack.image_type == COLOR_RGB:
            raise ValueError("compute_phasor does not support COLOR_RGB ImagePlus")
        nT, nZ, nC, h, w = stack.planes.shape
        planes = stack.planes
        if isinstance(planes, ArrayPlanes):
            arr5d = np.asarray(planes.array, dtype=np.float64)
        else:
            arr5d = np.empty((nT, nZ, nC, h, w), dtype=np.float64)
            for t in range(nT):
                for z in range(nZ):
                    for c in range(nC):
                        arr5d[t, z, c] = planes.plane(t, z, c)

        non_single = [dim_idx for dim_idx, size in enumerate((nT, nZ, nC)) if size > 1]
        if not non_single:
            raise ValueError(
                "ImagePlus must have at least 2 frames, slices, or channels for phasor analysis"
            )
        if len(non_single) == 1:
            arr = np.squeeze(arr5d, axis=tuple(i for i in (0, 1, 2) if i != non_single[0]))
            return arr, 0
        # Keep non-singleton leading axes plus (H, W)
        drop_axes = tuple(i for i in (0, 1, 2) if i not in non_single)
        arr = np.squeeze(arr5d, axis=drop_axes) if drop_axes else arr5d
        norm_axis = axis % arr.ndim
        if norm_axis >= arr.ndim - 2:
            raise ValueError(
                f"axis={axis} points into spatial dimensions for ImagePlus shape {arr.shape}"
            )
        return arr, norm_axis

    arr = np.asarray(stack, dtype=np.float64)
    if arr.ndim < 2 or arr.size == 0:
        raise ValueError(f"stack must have at least 2 dimensions and be non-empty; got {arr.shape}")
    if isinstance(axis, bool) or not isinstance(axis, (int, np.integer)):
        raise ValueError(f"axis must be an integer; got {axis!r}")
    norm_axis = int(axis)
    if norm_axis < -arr.ndim or norm_axis >= arr.ndim:
        raise ValueError(f"axis {axis} out of bounds for array with ndim={arr.ndim}")
    norm_axis = norm_axis % arr.ndim
    return arr, norm_axis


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
) -> PhasorResult:
    """Compute discrete Fourier harmonic phasor coordinates `(G, S)` and lifetimes.

    Projects each decay/spectrum along `axis` onto the `harmonic`-th Fourier mode:
    `G_raw = sum(I(t) * cos(2*pi*n*t/T)) / I_0`, `S_raw = sum(I(t) * sin(2*pi*n*t/T)) / I_0`,
    then rotates by `calibration_phase_rad` and scales by `calibration_mod`.

    Calibration
    -----------
    With the **defaults** `calibration_phase_rad=0.0, calibration_mod=1.0` the rotation
    and scaling are the *identity* transform, so the returned `(G, S)`, `modulation`,
    `phase_rad`, `tau_phase_ns`, and `tau_mod_ns` are **uncalibrated** raw discrete
    Fourier harmonics of the recorded decay — they still carry the instrument response
    function (IRF) of the detection path and are therefore *not* directly comparable to
    the universal semicircle or to published lifetimes.

    To obtain instrument-calibrated phasors, measure a reference fluorophore of known
    lifetime `tau_ref` under identical acquisition settings, run `compute_phasor` on it
    with the defaults to get its raw `(phase_ref, mod_ref)`, and pass
    `calibration_phase_rad = atan(omega * tau_ref) - phase_ref` and
    `calibration_mod = 1 / (mod_ref * sqrt(1 + (omega * tau_ref)**2))`, with
    `omega = 2 * pi * harmonic * frequency_mhz * 1e-3` rad/ns.

    Uncertainty
    -----------
    `var_g` and `var_s` hold the first-order delta-method variances of `G` and `S` under
    independent per-bin Poisson photon counts `I_t` (`np.nan` wherever `(G, S)` is
    `np.nan`), propagated through the same calibration rotation/scaling as `(G, S)`.
    """
    n_harm = _validate_int_min(harmonic, "harmonic", 1)
    freq_mhz = None if frequency_mhz is None else _validate_positive_float(frequency_mhz, "frequency_mhz")
    cal_phi = _validate_finite_float(calibration_phase_rad, "calibration_phase_rad")
    cal_mod = _validate_positive_float(calibration_mod, "calibration_mod")
    min_int = _validate_nonneg_float(min_intensity, "min_intensity")

    arr, norm_axis = _extract_phasor_stack(stack, axis)
    if not np.all(np.isfinite(arr)):
        raise ValueError("stack contains non-finite values")
    n_bins = arr.shape[norm_axis]
    if n_bins < 2:
        raise ValueError(f"Phasor axis length must be >= 2; got {n_bins}")

    bg_arr = np.asarray(background, dtype=np.float64)
    if not np.all(np.isfinite(bg_arr)):
        raise ValueError("background contains non-finite values")
    arr_sub = arr - bg_arr

    intensity = np.sum(arr_sub, axis=norm_axis)
    valid = np.isfinite(intensity) & (intensity > min_int) & (intensity > 0.0)

    t_idx = np.arange(n_bins, dtype=np.float64)
    angles = (2.0 * math.pi * float(n_harm) / float(n_bins)) * t_idx
    bcast = [1] * arr_sub.ndim
    bcast[norm_axis] = n_bins
    cos_w = np.cos(angles).reshape(bcast)
    sin_w = np.sin(angles).reshape(bcast)

    num_g = np.sum(arr_sub * cos_w, axis=norm_axis)
    num_s = np.sum(arr_sub * sin_w, axis=norm_axis)

    safe_i0 = np.where(valid, intensity, 1.0)
    g_raw = np.where(valid, num_g / safe_i0, np.nan)
    s_raw = np.where(valid, num_s / safe_i0, np.nan)

    c_cal = math.cos(cal_phi)
    s_cal = math.sin(cal_phi)
    g = np.where(valid, cal_mod * (g_raw * c_cal - s_raw * s_cal), np.nan)
    s = np.where(valid, cal_mod * (g_raw * s_cal + s_raw * c_cal), np.nan)

    # First-order delta-method Poisson covariance of the raw ratio-of-sums harmonics:
    # Var(g0) = sum_t I_t (cos phi_t - g0)^2 / (sum_t I_t)^2 and likewise for s0, with
    # Cov(g0, s0) = sum_t I_t (cos phi_t - g0)(sin phi_t - s0) / (sum_t I_t)^2.
    # Background-subtracted samples are clamped at 0 so the Poisson weight stays >= 0.
    i_poisson = np.maximum(arr_sub, 0.0)
    dev_c = cos_w - np.expand_dims(np.where(valid, g_raw, 0.0), norm_axis)
    dev_s = sin_w - np.expand_dims(np.where(valid, s_raw, 0.0), norm_axis)
    i0_sq = safe_i0 * safe_i0
    var_g0 = np.sum(i_poisson * dev_c * dev_c, axis=norm_axis) / i0_sq
    var_s0 = np.sum(i_poisson * dev_s * dev_s, axis=norm_axis) / i0_sq
    cov_gs0 = np.sum(i_poisson * dev_c * dev_s, axis=norm_axis) / i0_sq

    # Sigma = m^2 R(theta_c) Sigma_0 R(theta_c)^T for (g, s)^T = m R(theta_c) (g0, s0)^T.
    m_sq = cal_mod * cal_mod
    var_g = m_sq * (c_cal * c_cal * var_g0 - 2.0 * c_cal * s_cal * cov_gs0 + s_cal * s_cal * var_s0)
    var_s = m_sq * (s_cal * s_cal * var_g0 + 2.0 * c_cal * s_cal * cov_gs0 + c_cal * c_cal * var_s0)
    var_g = np.where(valid, np.maximum(var_g, 0.0), np.nan)
    var_s = np.where(valid, np.maximum(var_s, 0.0), np.nan)

    modulation = np.where(valid, np.hypot(g, s), np.nan)
    phase_rad = np.where(valid, np.arctan2(s, g), np.nan)

    tau_phase_ns: np.ndarray | None = None
    tau_mod_ns: np.ndarray | None = None
    if freq_mhz is not None:
        omega_ns = 2.0 * math.pi * float(n_harm) * freq_mhz * 1e-3
        cos_phi = np.cos(phase_rad)
        valid_phi = valid & (np.abs(cos_phi) > _EPS)
        safe_tan = np.where(valid_phi, np.tan(np.where(valid_phi, phase_rad, 0.0)), np.nan)
        tau_phase_ns = np.where(valid_phi, safe_tan / omega_ns, np.nan)

        valid_mod = valid & (modulation > 0.0) & (modulation <= 1.0)
        safe_m = np.where(valid_mod, modulation, 1.0)
        tau_mod_ns = np.where(
            valid_mod,
            np.sqrt(np.maximum(0.0, 1.0 / (safe_m * safe_m) - 1.0)) / omega_ns,
            np.nan,
        )

    return PhasorResult(
        g=np.asarray(g, dtype=np.float64),
        s=np.asarray(s, dtype=np.float64),
        modulation=np.asarray(modulation, dtype=np.float64),
        phase_rad=np.asarray(phase_rad, dtype=np.float64),
        tau_phase_ns=None if tau_phase_ns is None else np.asarray(tau_phase_ns, dtype=np.float64),
        tau_mod_ns=None if tau_mod_ns is None else np.asarray(tau_mod_ns, dtype=np.float64),
        intensity=np.asarray(intensity, dtype=np.float64),
        harmonic=n_harm,
        frequency_mhz=freq_mhz,
        var_g=np.asarray(var_g, dtype=np.float64),
        var_s=np.asarray(var_s, dtype=np.float64),
    )


def select_phasor_region(
    phasor: PhasorResult,
    *,
    center_g: float,
    center_s: float,
    radius: float,
) -> np.ndarray:
    """Return a boolean pixel mask selecting pixels inside a circular `(G, S)` phasor gate."""
    if not isinstance(phasor, PhasorResult):
        raise ValueError(f"phasor must be a PhasorResult; got {type(phasor).__name__}")
    cg = _validate_finite_float(center_g, "center_g")
    cs = _validate_finite_float(center_s, "center_s")
    rad = _validate_nonneg_float(radius, "radius")

    valid = (
        np.isfinite(phasor.g)
        & np.isfinite(phasor.s)
        & np.isfinite(phasor.intensity)
        & (phasor.intensity > 0.0)
    )
    g_safe = np.where(valid, phasor.g, 0.0)
    s_safe = np.where(valid, phasor.s, 0.0)
    dist_sq = (g_safe - cg) ** 2 + (s_safe - cs) ** 2
    return np.asarray(valid & (dist_sq <= rad * rad), dtype=bool)


def _mirror_neumann_expand(arr: np.ndarray) -> np.ndarray:
    """Mirror-reflect `(H, W)` into `(2H, 2W)` for homogeneous Neumann FFT Poisson solves."""
    top = np.concatenate((arr, arr[:, ::-1]), axis=1)
    return np.concatenate((top, top[::-1, :]), axis=0)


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
    """Retrieve quantitative phase from a 3-plane defocus stack via the TIE Poisson solver.

    Solves `div(I_0 * grad(phi)) = -(2*pi / wavelength) * (I_+ - I_-) / (2 * dz)` twice
    through Teague's auxiliary potential `nabla^2(psi) = rhs -> q = grad(psi) / I_0 ->
    nabla^2(phi) = div(q)` using Neumann-symmetrized FFTs with Tikhonov denominator
    `|k|^4 + alpha`.
    """
    dz_val = _validate_positive_float(dz, "dz")
    lam_um = _validate_positive_float(wavelength_um, "wavelength_um")
    px_um = _validate_positive_float(pixel_size_um, "pixel_size_um")
    reg = _validate_nonneg_float(regularization, "regularization")
    min_int = _validate_positive_float(min_intensity, "min_intensity")

    i_minus = _extract_2d_or_single_plane(below_focus, name="below_focus")
    i_zero = _extract_2d_or_single_plane(in_focus, name="in_focus")
    i_plus = _extract_2d_or_single_plane(above_focus, name="above_focus")

    if i_minus.shape != i_zero.shape or i_plus.shape != i_zero.shape:
        raise ValueError(
            f"All three planes must share the same shape; got "
            f"{i_minus.shape}, {i_zero.shape}, {i_plus.shape}"
        )

    h, w = i_zero.shape
    didz = (i_plus - i_minus) / (2.0 * dz_val)
    rhs = -(2.0 * math.pi / lam_um) * didz

    rhs_sym = _mirror_neumann_expand(rhs)
    i0_sym = np.maximum(_mirror_neumann_expand(i_zero), min_int)
    fh, fw = rhs_sym.shape

    ky = 2.0 * math.pi * np.fft.fftfreq(fh, d=px_um)[:, None]
    kx = 2.0 * math.pi * np.fft.fftfreq(fw, d=px_um)[None, :]
    k2 = ky * ky + kx * kx

    k_ref = 2.0 * math.pi / (float(min(h, w)) * px_um)
    alpha_eff = reg * (k_ref ** 4)

    denom = k2 * k2 + alpha_eff
    inv_lap = np.zeros_like(k2)
    nonzero = denom > 0.0
    inv_lap[nonzero] = -k2[nonzero] / denom[nonzero]
    inv_lap[0, 0] = 0.0

    # First Poisson solve: nabla^2(psi) = rhs
    psi_hat = np.fft.fft2(rhs_sym) * inv_lap
    grad_y_psi = np.fft.ifft2(1j * ky * psi_hat).real
    grad_x_psi = np.fft.ifft2(1j * kx * psi_hat).real

    # Divide flux by in-focus intensity and take divergence
    qy = grad_y_psi / i0_sym
    qx = grad_x_psi / i0_sym
    div_hat = 1j * ky * np.fft.fft2(qy) + 1j * kx * np.fft.fft2(qx)

    # Second Poisson solve: nabla^2(phi) = div(I_0^{-1} nabla(psi))
    phi_sym = np.fft.ifft2(div_hat * inv_lap).real
    phi = phi_sym[:h, :w]
    return np.asarray(phi - np.mean(phi), dtype=np.float64)
