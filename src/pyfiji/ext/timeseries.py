"""NOT A TRANSCRIPTION — cleanroom Layer-B bleach correction, deflickering, and calcium/voltage time-series analysis.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `BleachCorrectionResult` & `correct_bleaching`: photobleaching correction via
    `"simple_ratio"`, mono-exponential `"exponential"` variable-projection curve
    fitting, or empirical CDF `"histogram_match"` across `(T, H, W)`, `(T, C, H, W)`,
    and `ImagePlus` stacks/hyperstacks while preserving `Calibration` and dtype.
  * `deflicker_stack`: high-frequency frame-to-frame excitation flicker removal
    against a temporally smoothed (moving median or mean) intensity baseline in
    `"multiplicative"` or `"additive"` mode.
  * `extract_roi_traces`: raw and annular neuropil-corrected ROI fluorescence trace
    extraction from `(T, H, W)` stacks or `ImagePlus` objects using either `Roi`
    sequences or 2D integer label maps.
  * `compute_dff`: baseline `F0` and fractional fluorescence change `dF/F0` via
    `"rolling_percentile"`, `"rolling_min"`, or `"prestimulus"`, with optional `F0`
    smoothing and MAD-based z-scoring.
  * `TransientEvent`, `TransientAnalysisResult`, & `detect_transients`: MAD noise
    estimation, hysteresis event detection, `10-90%` rise time, half-decay time,
    FWHM, trapezoidal AUC, inter-event interval, and per-ROI rate summaries.
  * `deconvolve_calcium_ar1`: pure-NumPy adaptive-restart FISTA solver for AR(1)
    non-negative spike deconvolution (`c_t = gamma * c_{t-1} + s_t`).
  * `correlate_traces`: zero-lag Pearson correlation and lagged normalized
    cross-correlation peak and offset matrices.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from pyfiji.ext._common import (
    unpack_rgb_float as _unpack_rgb,
    unpack_rgb_luminance as _unpack_rgb_luminance,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.roi import RECTANGLE, Roi, get_mask

__all__ = [
    "BleachCorrectionResult",
    "TransientAnalysisResult",
    "TransientEvent",
    "compute_dff",
    "correct_bleaching",
    "correlate_traces",
    "deconvolve_calcium_ar1",
    "deflicker_stack",
    "detect_transients",
    "extract_roi_traces",
]

_EPS = 1e-12
_MAD_SCALE = 1.482602218505602
_VALID_BLEACH_METHODS = ("simple_ratio", "exponential", "histogram_match")
_VALID_DEFLICKER_MODES = ("multiplicative", "additive")
_VALID_ROI_STATISTICS = ("mean", "median")
_VALID_DFF_METHODS = ("rolling_percentile", "rolling_min", "prestimulus")


# ---------------------------------------------------------------------------
# Public result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class BleachCorrectionResult:
    """Output container returned by `correct_bleaching`."""

    corrected: ImagePlus | np.ndarray
    method: str
    frame_means_before: np.ndarray
    frame_means_after: np.ndarray
    scale_factors: np.ndarray
    fit_params: dict[str, float]


@dataclass
class TransientEvent:
    """Single detected calcium or voltage transient event."""

    roi_index: int
    start_frame: int
    peak_frame: int
    end_frame: int
    peak_amplitude: float
    peak_value: float
    rise_time_frames: float
    half_decay_frames: float
    fwhm_frames: float
    auc: float
    inter_event_interval_frames: float | None


@dataclass
class TransientAnalysisResult:
    """Per-ROI summary statistics and event list returned by `detect_transients`."""

    events: list[TransientEvent]
    event_count: np.ndarray
    mean_amplitude: np.ndarray
    mean_frequency_hz: np.ndarray
    mean_fwhm_s: np.ndarray
    mean_half_decay_s: np.ndarray
    mean_auc: np.ndarray
    frame_rate_hz: float


# ---------------------------------------------------------------------------
# Scalar & array validation helpers
# ---------------------------------------------------------------------------


def _validate_finite_float(val: float, label: str) -> float:
    """Validate that `val` is a finite real scalar."""
    if isinstance(val, bool):
        raise ValueError(f"{label} must be a finite number; unaccepted bool {val!r}")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{label} must be finite; received {val!r}")
    return out


def _validate_positive_float(val: float, label: str) -> float:
    """Validate that `val` is finite and strictly > 0."""
    out = _validate_finite_float(val, label)
    if out <= 0.0:
        raise ValueError(f"{label} must be > 0; received {val!r}")
    return out


def _validate_nonneg_float(val: float, label: str) -> float:
    """Validate that `val` is finite and >= 0."""
    out = _validate_finite_float(val, label)
    if out < 0.0:
        raise ValueError(f"{label} must be >= 0; received {val!r}")
    return out


def _validate_int_min(val: int, label: str, minimum: int) -> int:
    """Validate that `val` is an integer >= `minimum`."""
    if isinstance(val, bool) or not isinstance(val, (int, np.integer)):
        raise ValueError(f"{label} must be an integer >= {minimum}; received {val!r}")
    iv = int(val)
    if iv < minimum:
        raise ValueError(f"{label} must be >= {minimum}; received {val!r}")
    return iv


def _validate_bool(val: Any, label: str) -> bool:
    """Validate a boolean flag."""
    if not isinstance(val, (bool, np.bool_)):
        raise ValueError(f"{label} must be a bool; received {val!r}")
    return bool(val)


def _validate_traces_2d(
    traces: Any,
    *,
    allow_1d: bool,
    min_frames: int = 1,
) -> tuple[np.ndarray, bool]:
    """Normalize 1D `(T,)` or 2D `(N, T)` trace input into `(N, T)` `float64`."""
    arr = np.asarray(traces, dtype=np.float64)
    if arr.ndim == 1:
        if not allow_1d:
            raise ValueError(f"Expected 2D (N, T) traces; received shape {arr.shape}")
        was_1d = True
        arr2d = arr[np.newaxis, :]
    elif arr.ndim == 2:
        was_1d = False
        arr2d = arr
    else:
        raise ValueError(f"Expected 1D or 2D trace array; received shape {arr.shape}")

    if arr2d.shape[0] < 1 or arr2d.shape[1] < min_frames:
        raise ValueError(
            f"Traces must have at least 1 ROI and {min_frames} frames; "
            f"received shape {arr2d.shape}"
        )
    if not np.all(np.isfinite(arr2d)):
        raise ValueError("Trace array contains NaN or infinite entries")
    return np.array(arr2d, dtype=np.float64), was_1d


# ---------------------------------------------------------------------------
# ImagePlus & stack marshaling helpers (preserving Calibration without forbidden names)
# ---------------------------------------------------------------------------


def _planes_to_5d_raw(imp: ImagePlus) -> np.ndarray:
    """Extract raw `(nT, nZ, nC, H, W)` array from an `ImagePlus`."""
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return np.array(planes.array)
    n_t, n_z, n_c, h, w = planes.shape
    out = np.empty((n_t, n_z, n_c, h, w), dtype=planes.dtype)
    for t_idx in range(n_t):
        for z_idx in range(n_z):
            for c_idx in range(n_c):
                out[t_idx, z_idx, c_idx] = planes.plane(t_idx, z_idx, c_idx)
    return out


def _cast_preserving_dtype(
    arr: np.ndarray,
    orig_dtype: np.dtype,
    *,
    clip_nonneg: bool,
) -> np.ndarray:
    """Cast `float64` array to `orig_dtype` with optional non-negative clipping."""
    work = arr
    if np.issubdtype(orig_dtype, np.integer):
        info = np.iinfo(orig_dtype)
        return np.clip(np.rint(work), info.min, info.max).astype(orig_dtype)
    if clip_nonneg:
        work = np.maximum(work, 0.0)
    return work.astype(orig_dtype)


def _preserve_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, LUTs, hyperstack flags, slice labels, and properties on `dst`."""
    if src._calibration is not None:
        cal_clone = replace(src._calibration)
        cal_clone.set_image(dst)
        dst._calibration = cal_clone
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    dst.composite = bool(src.composite)
    dst.display_mode = src.display_mode
    dst.custom_luts = bool(src.custom_luts)
    dst.open_as_hyperstack = bool(src.open_as_hyperstack)
    dst.dimensions_set = bool(src.dimensions_set)
    dst.signed_int = bool(src.signed_int)
    if src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for prop_key in src.props:
        dst.set_prop(prop_key, src.props[prop_key])
    img_props = src.get_properties()
    if img_props is not None:
        for prop_key in img_props:
            dst.set_property(prop_key, img_props[prop_key])


def _extract_temporal_volume(
    data: ImagePlus | np.ndarray,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Normalize `ImagePlus` or `(T, [C/Z,] H, W)` array to `(T, n_ch, H_or_ZH, W)` `float64`."""
    if isinstance(data, ImagePlus):
        n_t, n_z, n_c, h, w = data.planes.shape
        if h <= 0 or w <= 0:
            raise ValueError(f"ImagePlus spatial shape must be non-empty; received {(h, w)}")
        if n_t > 1:
            time_axis = "T"
            n_frames = n_t
        elif n_z > 1:
            time_axis = "Z"
            n_frames = n_z
        else:
            raise ValueError(
                f"Input ImagePlus must have >= 2 temporal frames or slices; received nT={n_t}, nZ={n_z}"
            )
        raw5d = _planes_to_5d_raw(data)
        orig_dtype = np.dtype(raw5d.dtype)
        is_rgb = data.image_type == COLOR_RGB

        if time_axis == "T":
            # (nT, nZ, nC, H, W) -> (nT, nC, nZ, H, W)
            ordered = np.transpose(raw5d, (0, 2, 1, 3, 4))
        else:
            # (1, nZ, nC, H, W) -> (nZ, nC, 1, H, W)
            ordered = np.transpose(raw5d, (1, 2, 0, 3, 4))

        if is_rgb:
            # Unpack channel 0 packed uint32 into 3 RGB channels -> (T, 3, Z_or_1, H, W)
            unpacked = _unpack_rgb(ordered[:, 0])
            # Move RGB axis from -1 to axis 1 -> (T, 3, Z_or_1, H, W)
            frames = np.moveaxis(unpacked, -1, 1)
        else:
            frames = np.asarray(ordered, dtype=np.float64)

        if not np.all(np.isfinite(frames)):
            raise ValueError("Input ImagePlus contains NaN or infinite entries")

        meta: dict[str, Any] = {
            "is_image_plus": True,
            "src": data,
            "time_axis": time_axis,
            "orig_shape_5d": (n_t, n_z, n_c, h, w),
            "orig_dtype": orig_dtype,
            "is_rgb": is_rgb,
            "n_frames": n_frames,
        }
        return frames, meta

    raw = np.asarray(data)
    if raw.ndim not in (3, 4):
        raise ValueError(
            f"Expected 3D (T, H, W) or 4D (T, C, H, W) array or ImagePlus; received shape {raw.shape}"
        )
    if raw.shape[0] < 2 or min(raw.shape[1:]) <= 0:
        raise ValueError(
            f"Input stack must have >= 2 frames and non-empty spatial shape; received {raw.shape}"
        )
    orig_dtype = np.dtype(raw.dtype)
    frames = np.asarray(raw, dtype=np.float64)
    if not np.all(np.isfinite(frames)):
        raise ValueError("Input stack contains NaN or infinite entries")
    meta = {
        "is_image_plus": False,
        "orig_ndim": raw.ndim,
        "orig_dtype": orig_dtype,
        "is_rgb": False,
        "n_frames": raw.shape[0],
    }
    return frames, meta


def _rebuild_temporal_output(
    corrected: np.ndarray,
    meta: dict[str, Any],
    *,
    clip_nonneg: bool,
    title_prefix: str,
) -> ImagePlus | np.ndarray:
    """Repackage `(T, ...)` `float64` result back into `ImagePlus` or `np.ndarray`."""
    orig_dtype: np.dtype = meta["orig_dtype"]
    if not meta["is_image_plus"]:
        return _cast_preserving_dtype(corrected, orig_dtype, clip_nonneg=clip_nonneg)

    src: ImagePlus = meta["src"]
    is_rgb: bool = meta["is_rgb"]
    time_axis: str = meta["time_axis"]

    if is_rgb:
        # corrected has shape (T, 3, Z_or_1, H, W) -> move RGB back to -1
        rgb_u8 = _cast_preserving_dtype(
            np.moveaxis(corrected, 1, -1),
            np.dtype(np.uint8),
            clip_nonneg=True,
        )
        packed = color_processor.pack_rgb(rgb_u8)
        # (T, Z_or_1, H, W) -> add nC=1 axis at index 1
        ordered = packed[:, np.newaxis, :, :, :]
    else:
        ordered = _cast_preserving_dtype(corrected, orig_dtype, clip_nonneg=clip_nonneg)

    if time_axis == "T":
        arr5d = np.transpose(ordered, (0, 2, 1, 3, 4))
    else:
        # ordered is (nZ, nC, 1, H, W) -> (1, nZ, nC, H, W)
        arr5d = np.transpose(ordered, (2, 0, 1, 3, 4))

    title = f"{title_prefix}_{src.title}" if src.title else title_prefix
    luts_clone = [Lut(np.array(lut.palette), min=lut.min, max=lut.max) for lut in src.luts]
    dst = ImagePlus(
        title,
        ArrayPlanes(np.ascontiguousarray(arr5d)),
        image_type=src.image_type,
        luts=luts_clone,
        composite=bool(src.composite),
    )
    _preserve_image_metadata(src, dst)
    return dst


# ---------------------------------------------------------------------------
# 1. Photobleaching correction
# ---------------------------------------------------------------------------


def _fit_exponential_varpro(y: np.ndarray) -> tuple[float, float, float, float]:
    """Fit `y(t) = a * exp(-k * t) + c` via 1D variable projection over `k >= 0`."""
    n_t = len(y)
    t_idx = np.arange(n_t, dtype=np.float64)
    y_min = float(np.min(y))
    y_mean = float(np.mean(y))
    ss_tot = float(np.sum((y - y_mean) ** 2))

    def _eval_k(k_val: float) -> tuple[float, float, float]:
        if k_val <= 0.0:
            return 0.0, y_mean, ss_tot
        phi = np.exp(-k_val * t_idx)
        phi_mean = float(np.mean(phi))
        d_phi = phi - phi_mean
        denom = float(np.dot(d_phi, d_phi))
        if denom <= _EPS:
            return 0.0, y_mean, ss_tot
        a_val = float(np.dot(d_phi, y - y_mean) / denom)
        c_val = y_mean - a_val * phi_mean

        if y_min >= 0.0:
            if c_val < 0.0:
                c_val = 0.0
                p2 = float(np.dot(phi, phi))
                a_val = float(np.dot(phi, y) / p2) if p2 > _EPS else 0.0
            elif c_val > y_min:
                c_val = y_min
                p2 = float(np.dot(phi, phi))
                a_val = float(np.dot(phi, y - c_val) / p2) if p2 > _EPS else 0.0

        resid = y - (a_val * phi + c_val)
        sse = float(np.dot(resid, resid))
        return a_val, c_val, sse

    # Coarse log-spaced scan over decay rates
    k_lo = 1e-4 / float(max(n_t, 2))
    k_hi = 8.0 / float(max(n_t, 2))
    candidates = np.concatenate(([0.0], np.geomspace(k_lo, k_hi, 80)))

    best_idx = 0
    best_a, _best_c, best_sse = _eval_k(0.0)
    for idx in range(1, len(candidates)):
        a_cand, _c_cand, sse_cand = _eval_k(float(candidates[idx]))
        if sse_cand < best_sse and a_cand > 0.0:
            best_sse = sse_cand
            best_a = a_cand
            best_idx = idx

    if best_idx == 0 or best_a <= 0.0:
        return 0.0, 0.0, y_mean, 0.0 if ss_tot > _EPS else 1.0

    # Golden-section refinement around best grid index
    left_k = float(candidates[max(0, best_idx - 1)])
    right_k = float(candidates[min(len(candidates) - 1, best_idx + 1)])
    inv_phi = (math.sqrt(5.0) - 1.0) / 2.0
    x1 = right_k - inv_phi * (right_k - left_k)
    x2 = left_k + inv_phi * (right_k - left_k)
    f1 = _eval_k(x1)[2]
    f2 = _eval_k(x2)[2]
    for _ in range(40):
        if f1 < f2:
            right_k = x2
            x2 = x1
            f2 = f1
            x1 = right_k - inv_phi * (right_k - left_k)
            f1 = _eval_k(x1)[2]
        else:
            left_k = x1
            x1 = x2
            f1 = f2
            x2 = left_k + inv_phi * (right_k - left_k)
            f2 = _eval_k(x2)[2]

    k_opt = 0.5 * (left_k + right_k)
    a_opt, c_opt, sse_opt = _eval_k(k_opt)
    if sse_opt >= ss_tot or a_opt <= 0.0 or k_opt <= 1e-10:
        return 0.0, 0.0, y_mean, 0.0 if ss_tot > _EPS else 1.0

    r_sq = 1.0 - sse_opt / ss_tot if ss_tot > _EPS else 1.0
    return float(a_opt), float(k_opt), float(c_opt), float(max(0.0, min(1.0, r_sq)))


def _match_plane_histogram(src: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Match cumulative histogram quantiles of `src` to `ref` in pure NumPy."""
    src_flat = src.ravel()
    ref_flat = ref.ravel()
    if src_flat.size == 0:
        return np.array(src, dtype=np.float64)

    _, src_inv, src_counts = np.unique(src_flat, return_inverse=True, return_counts=True)
    ref_vals, ref_counts = np.unique(ref_flat, return_counts=True)

    src_mid = (np.cumsum(src_counts, dtype=np.float64) - 0.5 * src_counts) / float(src_flat.size)
    ref_mid = (np.cumsum(ref_counts, dtype=np.float64) - 0.5 * ref_counts) / float(ref_flat.size)
    mapped = np.interp(src_mid, ref_mid, ref_vals.astype(np.float64))
    return mapped[src_inv].reshape(src.shape)


def correct_bleaching(
    data: ImagePlus | np.ndarray,
    *,
    method: str = "exponential",
    offset: float = 0.0,
    background: float = 0.0,
    clip: bool = True,
) -> BleachCorrectionResult:
    """Correct photobleaching intensity decay across time-lapse frames.

    Parameters
    ----------
    data:
        3D `(T, H, W)`, 4D `(T, C/Z, H, W)` array, or `ImagePlus` stack/hyperstack
        with at least 2 temporal frames (`nT > 1`, or `nZ > 1` when `nT == 1`).
    method:
        One of `"simple_ratio"`, `"exponential"`, or `"histogram_match"`.
    offset:
        Constant intensity pedestal subtracted alongside `background` before scaling
        and added back afterward.
    background:
        Constant camera/dark background offset subtracted before scaling/fitting.
    clip:
        When `True`, non-negative input stacks are clamped at `>= 0` (and integer
        dtypes are always clamped to their representable range).
    """
    if method not in _VALID_BLEACH_METHODS:
        raise ValueError(
            f"Unsupported bleach correction method {method!r}; "
            f"expected one of {_VALID_BLEACH_METHODS}"
        )
    off_val = _validate_finite_float(offset, "offset")
    bg_val = _validate_finite_float(background, "background")
    clip_flag = _validate_bool(clip, "clip")

    frames, meta = _extract_temporal_volume(data)
    n_frames = meta["n_frames"]
    nonneg_input = float(np.min(frames)) >= 0.0

    flat = frames.reshape(n_frames, -1)
    frame_means_before = np.mean(flat, axis=1, dtype=np.float64)
    pedestal = bg_val + off_val
    is_multichannel = frames.ndim >= 4 and frames.shape[1] > 1
    n_ch = frames.shape[1] if is_multichannel else 1

    if method == "simple_ratio":
        if not is_multichannel:
            net_means = frame_means_before - pedestal
            target_net = float(net_means[0])
            scale_factors = np.ones(n_frames, dtype=np.float64)
            for t_idx in range(1, n_frames):
                denom = float(net_means[t_idx])
                if abs(denom) > _EPS:
                    scale_factors[t_idx] = target_net / denom
            broadcast_scale = scale_factors.reshape((n_frames,) + (1,) * (frames.ndim - 1))
            corrected_f64 = (frames - pedestal) * broadcast_scale + pedestal
            fit_params: dict[str, float] = {
                "target_mean": float(frame_means_before[0]),
                "pedestal": float(pedestal),
            }
        else:
            corrected_f64 = np.empty_like(frames, dtype=np.float64)
            scale_factors = np.ones((n_frames, n_ch), dtype=np.float64)
            fit_params = {
                "target_mean": float(frame_means_before[0]),
                "pedestal": float(pedestal),
            }
            sub_bcast = (n_frames,) + (1,) * (frames.ndim - 2)
            for c_idx in range(n_ch):
                ch_view = frames[:, c_idx]
                ch_means = np.mean(ch_view.reshape(n_frames, -1), axis=1, dtype=np.float64)
                net_means = ch_means - pedestal
                target_net = float(net_means[0])
                ch_scale = np.ones(n_frames, dtype=np.float64)
                for t_idx in range(1, n_frames):
                    denom = float(net_means[t_idx])
                    if abs(denom) > _EPS:
                        ch_scale[t_idx] = target_net / denom
                scale_factors[:, c_idx] = ch_scale
                corrected_f64[:, c_idx] = (ch_view - pedestal) * ch_scale.reshape(sub_bcast) + pedestal
                fit_params[f"ch{c_idx}_target_mean"] = float(ch_means[0])

    elif method == "exponential":
        t_vec = np.arange(n_frames, dtype=np.float64)
        if not is_multichannel:
            net_means = frame_means_before - pedestal
            a_opt, k_opt, c_opt, r_sq = _fit_exponential_varpro(net_means)
            if k_opt <= 0.0 or a_opt <= 0.0:
                scale_factors = np.ones(n_frames, dtype=np.float64)
                corrected_f64 = np.array(frames, dtype=np.float64)
                fit_params = {
                    "a": 0.0,
                    "k": 0.0,
                    "c": float(pedestal + c_opt),
                    "tau": math.inf,
                    "r_squared": float(r_sq),
                }
            else:
                scale_factors = np.exp(k_opt * t_vec)
                asymptote = float(pedestal + c_opt)
                broadcast_scale = scale_factors.reshape((n_frames,) + (1,) * (frames.ndim - 1))
                corrected_f64 = (frames - asymptote) * broadcast_scale + asymptote
                fit_params = {
                    "a": float(a_opt),
                    "k": float(k_opt),
                    "c": asymptote,
                    "tau": 1.0 / float(k_opt),
                    "r_squared": float(r_sq),
                }
        else:
            corrected_f64 = np.empty_like(frames, dtype=np.float64)
            scale_factors = np.ones((n_frames, n_ch), dtype=np.float64)
            fit_params = {}
            sub_bcast = (n_frames,) + (1,) * (frames.ndim - 2)
            for c_idx in range(n_ch):
                ch_view = frames[:, c_idx]
                ch_means = np.mean(ch_view.reshape(n_frames, -1), axis=1, dtype=np.float64)
                net_means = ch_means - pedestal
                a_opt, k_opt, c_opt, r_sq = _fit_exponential_varpro(net_means)
                if k_opt <= 0.0 or a_opt <= 0.0:
                    ch_scale = np.ones(n_frames, dtype=np.float64)
                    corrected_f64[:, c_idx] = ch_view
                    ch_a, ch_k, ch_c, ch_tau = 0.0, 0.0, float(pedestal + c_opt), math.inf
                else:
                    ch_scale = np.exp(k_opt * t_vec)
                    ch_asymptote = float(pedestal + c_opt)
                    corrected_f64[:, c_idx] = (
                        (ch_view - ch_asymptote) * ch_scale.reshape(sub_bcast) + ch_asymptote
                    )
                    ch_a, ch_k, ch_c, ch_tau = (
                        float(a_opt),
                        float(k_opt),
                        ch_asymptote,
                        1.0 / float(k_opt),
                    )
                scale_factors[:, c_idx] = ch_scale
                fit_params[f"ch{c_idx}_a"] = ch_a
                fit_params[f"ch{c_idx}_k"] = ch_k
                fit_params[f"ch{c_idx}_c"] = ch_c
                fit_params[f"ch{c_idx}_tau"] = ch_tau
                fit_params[f"ch{c_idx}_r_squared"] = float(r_sq)
                if c_idx == 0:
                    fit_params["a"] = ch_a
                    fit_params["k"] = ch_k
                    fit_params["c"] = ch_c
                    fit_params["tau"] = ch_tau
                    fit_params["r_squared"] = float(r_sq)

    else:  # histogram_match
        corrected_f64 = np.array(frames, dtype=np.float64)
        if frames.ndim == 3:
            ref_frame = frames[0]
            for t_idx in range(1, n_frames):
                corrected_f64[t_idx] = _match_plane_histogram(frames[t_idx], ref_frame)
        else:
            # Match per channel (axis 1) against frame 0 of that channel
            n_ch = frames.shape[1]
            for c_idx in range(n_ch):
                ref_ch = frames[0, c_idx]
                for t_idx in range(1, n_frames):
                    corrected_f64[t_idx, c_idx] = _match_plane_histogram(
                        frames[t_idx, c_idx], ref_ch
                    )

        post_means = np.mean(corrected_f64.reshape(n_frames, -1), axis=1, dtype=np.float64)
        scale_factors = np.ones(n_frames, dtype=np.float64)
        for t_idx in range(1, n_frames):
            denom = float(frame_means_before[t_idx])
            if abs(denom) > _EPS:
                scale_factors[t_idx] = float(post_means[t_idx]) / denom
        fit_params = {"reference_frame": 0.0}

    clip_nonneg = clip_flag and nonneg_input
    corrected_out = _rebuild_temporal_output(
        corrected_f64,
        meta,
        clip_nonneg=clip_nonneg,
        title_prefix="bleach_corrected",
    )

    if isinstance(corrected_out, ImagePlus):
        final_frames, _ = _extract_temporal_volume(corrected_out)
        frame_means_after = np.mean(
            final_frames.reshape(n_frames, -1), axis=1, dtype=np.float64
        )
    else:
        frame_means_after = np.mean(
            np.asarray(corrected_out, dtype=np.float64).reshape(n_frames, -1),
            axis=1,
            dtype=np.float64,
        )

    return BleachCorrectionResult(
        corrected=corrected_out,
        method=method,
        frame_means_before=frame_means_before,
        frame_means_after=frame_means_after,
        scale_factors=scale_factors,
        fit_params=fit_params,
    )


# ---------------------------------------------------------------------------
# 2. Temporal deflickering
# ---------------------------------------------------------------------------


def deflicker_stack(
    data: ImagePlus | np.ndarray,
    *,
    mode: str = "multiplicative",
    smooth_window: int = 5,
    robust: bool = True,
) -> np.ndarray | ImagePlus:
    """Stabilize frame-to-frame excitation flicker against a smoothed temporal baseline.

    Parameters
    ----------
    data:
        3D `(T, H, W)`, 4D `(T, C/Z, H, W)` array, or `ImagePlus` stack/hyperstack.
    mode:
        `"multiplicative"` scales each frame by `smooth_level[t] / raw_level[t]`;
        `"additive"` shifts each frame by `smooth_level[t] - raw_level[t]`.
    smooth_window:
        Temporal smoothing window width (`>= 1`).
    robust:
        When `True`, smooths frame means using a moving median; when `False`, uses a
        moving mean.
    """
    if mode not in _VALID_DEFLICKER_MODES:
        raise ValueError(
            f"Unsupported deflicker mode {mode!r}; expected one of {_VALID_DEFLICKER_MODES}"
        )
    win = _validate_int_min(smooth_window, "smooth_window", 1)
    robust_flag = _validate_bool(robust, "robust")

    frames, meta = _extract_temporal_volume(data)
    n_frames = meta["n_frames"]
    nonneg_input = float(np.min(frames)) >= 0.0

    half_left = (win - 1) // 2
    half_right = win // 2

    def _deflicker_single(vol: np.ndarray) -> np.ndarray:
        raw_curve = np.mean(vol.reshape(n_frames, -1), axis=1, dtype=np.float64)
        smooth_curve = np.empty(n_frames, dtype=np.float64)
        for t_idx in range(n_frames):
            lo = max(0, t_idx - half_left)
            hi = min(n_frames, t_idx + half_right + 1)
            seg = raw_curve[lo:hi]
            smooth_curve[t_idx] = float(np.median(seg)) if robust_flag else float(np.mean(seg))

        b_shape = (n_frames,) + (1,) * (vol.ndim - 1)
        if mode == "multiplicative":
            factors = np.ones(n_frames, dtype=np.float64)
            for t_idx in range(n_frames):
                denom = float(raw_curve[t_idx])
                if abs(denom) > _EPS:
                    factors[t_idx] = float(smooth_curve[t_idx]) / denom
            return vol * factors.reshape(b_shape)
        deltas = smooth_curve - raw_curve
        return vol + deltas.reshape(b_shape)

    if frames.ndim >= 4 and frames.shape[1] > 1:
        out_f64 = np.empty_like(frames, dtype=np.float64)
        for c_idx in range(frames.shape[1]):
            out_f64[:, c_idx] = _deflicker_single(frames[:, c_idx])
    else:
        out_f64 = _deflicker_single(frames)

    return _rebuild_temporal_output(
        out_f64,
        meta,
        clip_nonneg=nonneg_input,
        title_prefix="deflickered",
    )


# ---------------------------------------------------------------------------
# 3. ROI & annular neuropil trace extraction
# ---------------------------------------------------------------------------


def _extract_thw_frames(
    data: ImagePlus | np.ndarray,
    *,
    channel: int | None = None,
) -> np.ndarray:
    """Extract a 3D `(T, H, W)` `float64` intensity stack for ROI trace extraction."""
    ch_explicit: int | None = None
    if channel is not None:
        if isinstance(channel, bool) or not isinstance(channel, (int, np.integer)):
            raise ValueError(f"channel must be an integer or None; received {channel!r}")
        ch_explicit = int(channel)

    if isinstance(data, ImagePlus):
        n_t, n_z, n_c, h, w = data.planes.shape
        if h <= 0 or w <= 0:
            raise ValueError(f"ImagePlus spatial shape must be non-empty; received {(h, w)}")
        if ch_explicit is not None:
            if ch_explicit < 0 or ch_explicit >= n_c:
                raise ValueError(
                    f"channel index {ch_explicit} out of range for ImagePlus with {n_c} channel(s)"
                )
            c_idx = ch_explicit
        else:
            c_idx = max(0, min(n_c - 1, int(data._position[0]) - 1))
        z_idx = max(0, min(n_z - 1, int(data._position[1]) - 1))
        is_rgb = data.image_type == COLOR_RGB

        if n_t > 1:
            out = np.empty((n_t, h, w), dtype=np.float64)
            for t_idx in range(n_t):
                plane = data.planes.plane(t_idx, z_idx, c_idx)
                out[t_idx] = (
                    _unpack_rgb_luminance(plane)
                    if is_rgb
                    else np.asarray(plane, dtype=np.float64)
                )
        elif n_z > 1:
            out = np.empty((n_z, h, w), dtype=np.float64)
            for slice_idx in range(n_z):
                plane = data.planes.plane(0, slice_idx, c_idx)
                out[slice_idx] = (
                    _unpack_rgb_luminance(plane)
                    if is_rgb
                    else np.asarray(plane, dtype=np.float64)
                )
        else:
            plane = data.planes.plane(0, 0, c_idx)
            single = (
                _unpack_rgb_luminance(plane)
                if is_rgb
                else np.asarray(plane, dtype=np.float64)
            )
            out = single[np.newaxis, :, :]
        if not np.all(np.isfinite(out)):
            raise ValueError("Input ImagePlus contains NaN or infinite entries")
        return out

    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim == 4:
        n_c = arr.shape[1]
        if n_c < 1 or arr.shape[0] < 1 or arr.shape[2] < 1 or arr.shape[3] < 1:
            raise ValueError(f"Input stack cannot be empty; received shape {arr.shape}")
        c_idx = 0 if ch_explicit is None else ch_explicit
        if c_idx < 0 or c_idx >= n_c:
            raise ValueError(f"channel index {c_idx} out of range for array with {n_c} channel(s)")
        arr = arr[:, c_idx, :, :]
    elif arr.ndim == 3:
        if ch_explicit is not None and ch_explicit != 0:
            raise ValueError(
                f"channel index {ch_explicit} out of range for single-channel 3D array"
            )
    else:
        raise ValueError(
            f"Expected 3D (T, H, W) or 4D (T, C, H, W) array or ImagePlus; received shape {arr.shape}"
        )
    if arr.shape[0] < 1 or arr.shape[1] < 1 or arr.shape[2] < 1:
        raise ValueError(f"Input stack cannot be empty; received shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Input stack contains NaN or infinite entries")
    return arr


def _rasterize_roi(roi: Roi, height: int, width: int) -> np.ndarray:
    """Rasterize a PyFiji `Roi` into a boolean `(H, W)` mask."""
    rx, ry, rw, rh = roi.bounds_rect()
    if rw <= 0 or rh <= 0:
        raise ValueError(f"ROI must have positive width and height; received {(rw, rh)}")

    roi_mask = get_mask(roi)
    if roi_mask is None:
        if roi.type != RECTANGLE:
            raise ValueError(f"ROI type {roi.type} did not produce a valid area mask")
        local_bool = np.ones((rh, rw), dtype=bool)
    else:
        local_bool = np.asarray(roi_mask) > 0

    full = np.zeros((height, width), dtype=bool)
    x0 = max(0, int(rx))
    y0 = max(0, int(ry))
    x1 = min(width, int(rx + rw))
    y1 = min(height, int(ry + rh))
    if x1 <= x0 or y1 <= y0:
        raise ValueError(
            f"ROI bounds {(rx, ry, rw, rh)} lie completely outside {(width, height)} image"
        )
    lx0 = x0 - int(rx)
    ly0 = y0 - int(ry)
    lx1 = lx0 + (x1 - x0)
    ly1 = ly0 + (y1 - y0)
    full[y0:y1, x0:x1] = local_bool[ly0:ly1, lx0:lx1]
    if not np.any(full):
        raise ValueError(f"ROI bounds {(rx, ry, rw, rh)} contain zero active pixels inside image")
    return full


def _disk_offsets(radius: int) -> list[tuple[int, int]]:
    """Return `(dy, dx)` offsets within Euclidean radius `radius`."""
    if radius <= 0:
        return [(0, 0)]
    r2 = radius * radius
    offsets: list[tuple[int, int]] = []
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dy * dy + dx * dx <= r2:
                offsets.append((dy, dx))
    return offsets


def _dilate_mask_bbox(
    mask: np.ndarray,
    offsets: list[tuple[int, int]],
    radius: int,
) -> np.ndarray:
    """Binary disk dilation of boolean `mask` bounded to its tight padded ROI box."""
    if radius <= 0:
        return np.array(mask, dtype=bool)
    ys, xs = np.nonzero(mask)
    h, w = mask.shape
    y0 = max(0, int(ys.min()) - radius)
    y1 = min(h, int(ys.max()) + radius + 1)
    x0 = max(0, int(xs.min()) - radius)
    x1 = min(w, int(xs.max()) + radius + 1)

    sub_h = y1 - y0
    sub_w = x1 - x0
    padded = np.zeros((sub_h + 2 * radius, sub_w + 2 * radius), dtype=bool)
    padded[radius : radius + sub_h, radius : radius + sub_w] = mask[y0:y1, x0:x1]

    dilated_sub = np.zeros((sub_h, sub_w), dtype=bool)
    for dy, dx in offsets:
        sy = radius + dy
        sx = radius + dx
        dilated_sub |= padded[sy : sy + sub_h, sx : sx + sub_w]

    out = np.zeros((h, w), dtype=bool)
    out[y0:y1, x0:x1] = dilated_sub
    return out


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
    """Extract raw and optional annular neuropil-corrected fluorescence traces per ROI.

    Parameters
    ----------
    data:
        `(T, H, W)` or `(T, C, H, W)` array, or `ImagePlus` time-lapse stack.
    rois:
        Either a sequence of PyFiji `Roi` objects or a 2D `(H, W)` integer label map
        where `0` denotes background and positive integers denote distinct ROIs.
    neuropil_radius:
        Width in pixels of the dilated neuropil annulus outside `neuropil_gap`.
        `0` disables neuropil extraction.
    neuropil_gap:
        Exclusion buffer in pixels around each ROI before the neuropil annulus starts.
    neuropil_factor:
        Scale factor `alpha` in `corrected = raw - alpha * neuropil`.
    statistic:
        Pixel aggregation statistic per frame: `"mean"` or `"median"`.
    channel:
        Optional 0-based channel index for multi-channel `ImagePlus` or 4D `(T, C, H, W)`
        inputs. When `None`, uses the active channel on `ImagePlus` or channel `0` on 4D arrays.
    """
    if statistic not in _VALID_ROI_STATISTICS:
        raise ValueError(
            f"Unsupported statistic {statistic!r}; expected one of {_VALID_ROI_STATISTICS}"
        )
    np_rad = _validate_int_min(neuropil_radius, "neuropil_radius", 0)
    np_gap = _validate_int_min(neuropil_gap, "neuropil_gap", 0)
    np_fac = _validate_finite_float(neuropil_factor, "neuropil_factor")

    frames = _extract_thw_frames(data, channel=channel)
    n_t, h, w = frames.shape

    masks: list[np.ndarray] = []
    roi_ids_list: list[int] = []

    is_roi_seq = isinstance(rois, Sequence) and not isinstance(rois, (str, bytes, np.ndarray))
    if is_roi_seq and len(rois) > 0 and isinstance(rois[0], Roi):
        for idx, roi_obj in enumerate(rois):
            if not isinstance(roi_obj, Roi):
                raise ValueError(f"Expected all elements to be Roi instances; got {type(roi_obj)}")
            masks.append(_rasterize_roi(roi_obj, h, w))
            roi_ids_list.append(idx + 1)
    elif is_roi_seq and len(rois) == 0:
        raise ValueError("rois sequence cannot be empty")
    else:
        label_map = np.asarray(rois)
        if label_map.ndim != 2 or label_map.shape != (h, w):
            raise ValueError(
                f"Label map shape {label_map.shape} does not match image spatial shape {(h, w)}"
            )
        if not np.issubdtype(label_map.dtype, np.integer):
            raise ValueError(
                f"Label map must have an integer dtype; received {label_map.dtype}"
            )
        pos_labels = np.unique(label_map[label_map > 0])
        if pos_labels.size == 0:
            raise ValueError("Label map contains no positive ROI labels")
        for lbl in pos_labels:
            masks.append(label_map == lbl)
            roi_ids_list.append(int(lbl))

    n_rois = len(masks)
    raw_traces = np.empty((n_rois, n_t), dtype=np.float64)
    areas = np.empty(n_rois, dtype=np.int64)
    all_rois_mask = np.zeros((h, w), dtype=bool)
    agg_fn = np.mean if statistic == "mean" else np.median

    for idx, mask in enumerate(masks):
        all_rois_mask |= mask
        areas[idx] = int(np.sum(mask))
        raw_traces[idx] = agg_fn(frames[:, mask], axis=1)

    neuropil_traces = np.zeros((n_rois, n_t), dtype=np.float64)
    neuropil_areas = np.zeros(n_rois, dtype=np.int64)

    if np_rad > 0:
        inner_offsets = _disk_offsets(np_gap)
        outer_radius = np_gap + np_rad
        outer_offsets = _disk_offsets(outer_radius)

        for idx, mask in enumerate(masks):
            outer_mask = _dilate_mask_bbox(mask, outer_offsets, outer_radius)
            inner_mask = (
                _dilate_mask_bbox(mask, inner_offsets, np_gap)
                if np_gap > 0
                else mask
            )
            annulus = outer_mask & (~inner_mask) & (~all_rois_mask)
            n_np = int(np.sum(annulus))
            neuropil_areas[idx] = n_np
            if n_np > 0:
                neuropil_traces[idx] = agg_fn(frames[:, annulus], axis=1)
        corrected_traces = raw_traces - np_fac * neuropil_traces
    else:
        corrected_traces = np.array(raw_traces, dtype=np.float64)

    return {
        "raw": raw_traces,
        "neuropil": neuropil_traces,
        "corrected": corrected_traces,
        "roi_ids": np.asarray(roi_ids_list, dtype=np.int64),
        "areas": areas,
        "neuropil_areas": neuropil_areas,
    }


# ---------------------------------------------------------------------------
# 4. Baseline F0, dF/F0, and MAD z-score
# ---------------------------------------------------------------------------


def _rolling_stat_1d(arr2d: np.ndarray, window: int, stat: str, percentile: float) -> np.ndarray:
    """Compute rolling percentile or min over symmetric truncated windows along axis 1."""
    n_rois, n_t = arr2d.shape
    if window >= 2 * n_t:
        if stat == "min":
            base = np.min(arr2d, axis=1, keepdims=True)
        else:
            base = np.percentile(arr2d, percentile, axis=1, keepdims=True)
        return np.broadcast_to(base, (n_rois, n_t)).astype(np.float64)

    out = np.empty((n_rois, n_t), dtype=np.float64)
    half_left = (window - 1) // 2
    half_right = window // 2

    if n_t >= window:
        interior_wins = np.lib.stride_tricks.sliding_window_view(arr2d, window, axis=1)
        if stat == "min":
            interior_vals = np.min(interior_wins, axis=-1)
        else:
            interior_vals = np.percentile(interior_wins, percentile, axis=-1)
        out[:, half_left : n_t - half_right] = interior_vals
        edge_indices = list(range(half_left)) + list(range(n_t - half_right, n_t))
    else:
        edge_indices = list(range(n_t))

    for t_idx in edge_indices:
        lo = max(0, t_idx - half_left)
        hi = min(n_t, t_idx + half_right + 1)
        seg = arr2d[:, lo:hi]
        if stat == "min":
            out[:, t_idx] = np.min(seg, axis=1)
        else:
            out[:, t_idx] = np.percentile(seg, percentile, axis=1)
    return out


def _moving_mean_along_time(arr2d: np.ndarray, window: int) -> np.ndarray:
    """Smooth `(N, T)` array along time with symmetric truncated moving mean."""
    if window <= 1:
        return np.array(arr2d, dtype=np.float64)
    n_rois, n_t = arr2d.shape
    out = np.empty((n_rois, n_t), dtype=np.float64)
    half_left = (window - 1) // 2
    half_right = window // 2
    for t_idx in range(n_t):
        lo = max(0, t_idx - half_left)
        hi = min(n_t, t_idx + half_right + 1)
        out[:, t_idx] = np.mean(arr2d[:, lo:hi], axis=1)
    return out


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
    """Compute baseline `F0` and fractional fluorescence change `dF/F0 = (F - F0) / F0`.

    Parameters
    ----------
    traces:
        1D `(T,)` or 2D `(N, T)` fluorescence intensity array.
    method:
        Baseline estimation mode: `"rolling_percentile"`, `"rolling_min"`, or
        `"prestimulus"`.
    window:
        Sliding window width in frames for rolling methods (`>= 1`).
    percentile:
        Quantile in `[0, 100]` used when `method="rolling_percentile"`.
    baseline_frames:
        Frame selector (slice, integer prefix length, index sequence, or boolean mask)
        required when `method="prestimulus"`.
    smooth_f0_window:
        Optional post-smoothing moving-mean width (`> 1` enables smoothing).
    eps:
        Minimum denominator magnitude guarding division by zero.
    return_zscore:
        When `True`, also returns `"zscore"` normalized by MAD-estimated noise.
    """
    if method not in _VALID_DFF_METHODS:
        raise ValueError(
            f"Unsupported dF/F0 method {method!r}; expected one of {_VALID_DFF_METHODS}"
        )
    win = _validate_int_min(window, "window", 1)
    pct = _validate_finite_float(percentile, "percentile")
    if pct < 0.0 or pct > 100.0:
        raise ValueError(f"percentile must be in [0, 100]; received {percentile!r}")
    smooth_win = _validate_int_min(smooth_f0_window, "smooth_f0_window", 0)
    eps_val = _validate_positive_float(eps, "eps")
    zscore_flag = _validate_bool(return_zscore, "return_zscore")

    arr2d, was_1d = _validate_traces_2d(traces, allow_1d=True, min_frames=1)
    n_rois, n_t = arr2d.shape

    if method == "rolling_percentile":
        f0 = _rolling_stat_1d(arr2d, win, "percentile", pct)
    elif method == "rolling_min":
        f0 = _rolling_stat_1d(arr2d, win, "min", 0.0)
    else:
        if baseline_frames is None:
            raise ValueError("baseline_frames must be provided when method='prestimulus'")
        if isinstance(baseline_frames, slice):
            base_slice = arr2d[:, baseline_frames]
        elif isinstance(baseline_frames, (int, np.integer)) and not isinstance(
            baseline_frames, bool
        ):
            n_pre = int(baseline_frames)
            if n_pre < 1 or n_pre > n_t:
                raise ValueError(
                    f"Integer baseline_frames must be in [1, {n_t}]; received {n_pre}"
                )
            base_slice = arr2d[:, :n_pre]
        else:
            sel = np.asarray(baseline_frames)
            if sel.dtype == bool:
                if sel.shape != (n_t,):
                    raise ValueError(
                        f"Boolean baseline_frames mask must have shape ({n_t},); got {sel.shape}"
                    )
                base_slice = arr2d[:, sel]
            else:
                idx = np.asarray(sel, dtype=np.intp)
                if idx.ndim != 1 or idx.size == 0:
                    raise ValueError("baseline_frames indices must be a non-empty 1D sequence")
                if np.any(idx < -n_t) or np.any(idx >= n_t):
                    raise ValueError(f"baseline_frames index out of range for T={n_t}")
                base_slice = arr2d[:, idx]

        if base_slice.shape[1] == 0:
            raise ValueError("baseline_frames selected zero frames")
        f0_scalar = np.mean(base_slice, axis=1, keepdims=True)
        f0 = np.array(np.broadcast_to(f0_scalar, (n_rois, n_t)), dtype=np.float64)

    if smooth_win > 1:
        f0 = _moving_mean_along_time(f0, smooth_win)

    denom = np.where(np.abs(f0) > eps_val, f0, np.where(f0 >= 0.0, eps_val, -eps_val))
    dff = (arr2d - f0) / denom

    out: dict[str, np.ndarray] = {
        "dff": dff[0] if was_1d else dff,
        "f0": f0[0] if was_1d else f0,
    }

    if zscore_flag:
        zscore = np.zeros((n_rois, n_t), dtype=np.float64)
        for r_idx in range(n_rois):
            row = dff[r_idx]
            med = float(np.median(row))
            mad = _MAD_SCALE * float(np.median(np.abs(row - med)))
            scale = mad if mad > eps_val else float(np.std(row))
            if scale > eps_val:
                zscore[r_idx] = (row - med) / scale
        out["zscore"] = zscore[0] if was_1d else zscore

    return out


# ---------------------------------------------------------------------------
# 5. Calcium / voltage transient event detection
# ---------------------------------------------------------------------------


def _estimate_baseline_and_noise(x: np.ndarray, onset_sigma: float) -> tuple[float, float]:
    """Estimate baseline level and noise std via derivative + non-transient MAD."""
    b_init = float(np.median(x))
    n_t = len(x)
    if n_t >= 2:
        dx = np.diff(x)
        dx_med = float(np.median(dx))
        sigma_diff = _MAD_SCALE * float(np.median(np.abs(dx - dx_med))) / math.sqrt(2.0)
    else:
        sigma_diff = 0.0

    sigma_raw = _MAD_SCALE * float(np.median(np.abs(x - b_init)))
    sigma_seed = sigma_raw if sigma_raw > 0.0 else sigma_diff

    if sigma_seed > 0.0:
        non_transient = x <= (b_init + onset_sigma * sigma_seed)
        min_keep = max(3, int(math.ceil(0.2 * n_t)))
        if int(np.sum(non_transient)) >= min_keep:
            sub = x[non_transient]
            baseline = float(np.median(sub))
            sigma_nt = _MAD_SCALE * float(np.median(np.abs(sub - baseline)))
            sigma = sigma_nt if sigma_nt > 0.0 else sigma_diff
            return baseline, sigma

    return b_init, sigma_diff


def _first_upward_crossing(
    rel: np.ndarray,
    start_idx: int,
    peak_idx: int,
    level: float,
) -> float:
    """Linearly interpolate first upward crossing of `level` on `[start_idx, peak_idx]`."""
    lo = max(0, start_idx)
    if rel[lo] >= level:
        if lo > 0 and rel[lo - 1] < level:
            denom = float(rel[lo] - rel[lo - 1])
            frac = (level - float(rel[lo - 1])) / denom if denom > _EPS else 0.0
            return float(lo - 1) + frac
        return float(lo)
    for t_idx in range(lo + 1, peak_idx + 1):
        if rel[t_idx] >= level:
            denom = float(rel[t_idx] - rel[t_idx - 1])
            frac = (level - float(rel[t_idx - 1])) / denom if denom > _EPS else 0.0
            return float(t_idx - 1) + frac
    return float(peak_idx)


def _first_downward_crossing(
    rel: np.ndarray,
    peak_idx: int,
    end_idx: int,
    level: float,
) -> float:
    """Linearly interpolate first downward crossing of `level` on `[peak_idx, end_idx]`."""
    hi = min(len(rel) - 1, end_idx)
    for t_idx in range(peak_idx + 1, hi + 1):
        if rel[t_idx] <= level:
            denom = float(rel[t_idx - 1] - rel[t_idx])
            frac = (float(rel[t_idx - 1]) - level) / denom if denom > _EPS else 0.0
            return float(t_idx - 1) + frac
    return float(hi)


def detect_transients(
    traces: np.ndarray | Sequence[float],
    *,
    onset_sigma: float = 3.0,
    offset_sigma: float = 1.0,
    min_duration: int = 2,
    min_separation: int = 2,
    frame_rate_hz: float = 1.0,
) -> TransientAnalysisResult:
    """Detect transient events using MAD noise estimation and hysteresis thresholding.

    Parameters
    ----------
    traces:
        1D `(T,)` or 2D `(N, T)` array of baseline-subtracted / `dF/F0` traces.
    onset_sigma:
        Peak/onset threshold multiplier above baseline in units of noise `sigma`.
    offset_sigma:
        Hysteresis offset threshold multiplier (`0 <= offset_sigma <= onset_sigma`).
    min_duration:
        Minimum event duration in frames (`end_frame - start_frame + 1 >= min_duration`).
    min_separation:
        Minimum frame gap between consecutive events; smaller gaps are merged.
    frame_rate_hz:
        Acquisition frame rate in Hz used to report frequency and duration summaries.
    """
    on_sig = _validate_positive_float(onset_sigma, "onset_sigma")
    off_sig = _validate_nonneg_float(offset_sigma, "offset_sigma")
    if off_sig > on_sig:
        raise ValueError(
            f"offset_sigma ({off_sig}) cannot exceed onset_sigma ({on_sig})"
        )
    min_dur = _validate_int_min(min_duration, "min_duration", 1)
    min_sep = _validate_int_min(min_separation, "min_separation", 0)
    fps = _validate_positive_float(frame_rate_hz, "frame_rate_hz")

    arr2d, _ = _validate_traces_2d(traces, allow_1d=True, min_frames=2)
    n_rois, n_t = arr2d.shape
    duration_s = float(n_t) / fps

    events: list[TransientEvent] = []
    event_count = np.zeros(n_rois, dtype=np.int64)
    mean_amplitude = np.full(n_rois, math.nan, dtype=np.float64)
    mean_frequency_hz = np.zeros(n_rois, dtype=np.float64)
    mean_fwhm_s = np.full(n_rois, math.nan, dtype=np.float64)
    mean_half_decay_s = np.full(n_rois, math.nan, dtype=np.float64)
    mean_auc = np.full(n_rois, math.nan, dtype=np.float64)

    for roi_idx in range(n_rois):
        x = arr2d[roi_idx]
        baseline, sigma = _estimate_baseline_and_noise(x, on_sig)
        onset_thresh = baseline + on_sig * sigma
        offset_thresh = baseline + off_sig * sigma

        raw_segments: list[tuple[int, int]] = []
        t_idx = 0
        while t_idx < n_t:
            if x[t_idx] > onset_thresh:
                start_f = t_idx
                prev_limit = raw_segments[-1][1] + 1 if raw_segments else 0
                while start_f > prev_limit and x[start_f - 1] > offset_thresh:
                    start_f -= 1
                end_f = t_idx
                while end_f + 1 < n_t and x[end_f + 1] > offset_thresh:
                    end_f += 1
                raw_segments.append((start_f, end_f))
                t_idx = end_f + 1
            else:
                t_idx += 1

        # Merge segments separated by fewer than `min_separation` frames
        merged: list[tuple[int, int]] = []
        for seg_s, seg_e in raw_segments:
            if merged and (seg_s - merged[-1][1] - 1) < min_sep:
                merged[-1] = (merged[-1][0], seg_e)
            else:
                merged.append((seg_s, seg_e))

        kept = [(s, e) for s, e in merged if (e - s + 1) >= min_dur]
        if not kept:
            continue

        rel = x - baseline
        roi_events: list[TransientEvent] = []
        prev_peak: int | None = None

        for seg_s, seg_e in kept:
            seg_rel = rel[seg_s : seg_e + 1]
            local_peak = int(np.argmax(seg_rel))
            peak_frame = seg_s + local_peak
            peak_val = float(x[peak_frame])
            peak_amp = float(peak_val - baseline)

            pre_s = max(0, seg_s - 1)
            post_e = min(n_t - 1, seg_e + 1)

            t_10 = _first_upward_crossing(rel, pre_s, peak_frame, 0.1 * peak_amp)
            t_90 = _first_upward_crossing(rel, pre_s, peak_frame, 0.9 * peak_amp)
            rise_time = max(0.0, t_90 - t_10)

            t_50_up = _first_upward_crossing(rel, pre_s, peak_frame, 0.5 * peak_amp)
            t_50_down = _first_downward_crossing(rel, peak_frame, post_e, 0.5 * peak_amp)
            half_decay = max(0.0, t_50_down - float(peak_frame))
            fwhm = max(0.0, t_50_down - t_50_up)

            pos_seg = np.maximum(seg_rel, 0.0)
            if len(pos_seg) >= 2:
                auc_val = float(np.sum(0.5 * (pos_seg[:-1] + pos_seg[1:])))
            else:
                auc_val = float(pos_seg[0])

            iei = float(peak_frame - prev_peak) if prev_peak is not None else None
            prev_peak = peak_frame

            roi_events.append(
                TransientEvent(
                    roi_index=roi_idx,
                    start_frame=int(seg_s),
                    peak_frame=int(peak_frame),
                    end_frame=int(seg_e),
                    peak_amplitude=peak_amp,
                    peak_value=peak_val,
                    rise_time_frames=float(rise_time),
                    half_decay_frames=float(half_decay),
                    fwhm_frames=float(fwhm),
                    auc=float(auc_val),
                    inter_event_interval_frames=iei,
                )
            )

        events.extend(roi_events)
        cnt = len(roi_events)
        event_count[roi_idx] = cnt
        mean_frequency_hz[roi_idx] = float(cnt) / duration_s
        mean_amplitude[roi_idx] = float(np.mean([ev.peak_amplitude for ev in roi_events]))
        mean_fwhm_s[roi_idx] = float(np.mean([ev.fwhm_frames for ev in roi_events])) / fps
        mean_half_decay_s[roi_idx] = (
            float(np.mean([ev.half_decay_frames for ev in roi_events])) / fps
        )
        mean_auc[roi_idx] = float(np.mean([ev.auc for ev in roi_events]))

    return TransientAnalysisResult(
        events=events,
        event_count=event_count,
        mean_amplitude=mean_amplitude,
        mean_frequency_hz=mean_frequency_hz,
        mean_fwhm_s=mean_fwhm_s,
        mean_half_decay_s=mean_half_decay_s,
        mean_auc=mean_auc,
        frame_rate_hz=fps,
    )


# ---------------------------------------------------------------------------
# 6. AR(1) Calcium Spike Deconvolution (pure-NumPy adaptive-restart FISTA)
# ---------------------------------------------------------------------------


def _estimate_ar1_gamma(arr2d: np.ndarray) -> float:
    """Estimate global AR(1) decay factor `gamma` from lag-1 / lag-2 autocovariance."""
    n_t = arr2d.shape[1]
    if n_t < 4:
        return 0.9
    centered = arr2d - np.mean(arr2d, axis=1, keepdims=True)
    r1 = float(np.sum(centered[:, :-1] * centered[:, 1:]))
    r2 = float(np.sum(centered[:, :-2] * centered[:, 2:]))
    if r1 > _EPS and r2 > _EPS:
        ratio = r2 / r1
        if 0.05 < ratio < 0.995:
            return ratio
    r0 = float(np.sum(centered * centered))
    if r0 > _EPS and r1 > 0.0:
        return max(0.1, min(0.99, r1 / r0))
    return 0.9


def _ar1_forward(spikes: np.ndarray, gamma: float) -> np.ndarray:
    """Compute causal AR(1) impulse response `c_t = gamma * c_{t-1} + s_t`."""
    n_rois, n_t = spikes.shape
    c = np.empty((n_rois, n_t), dtype=np.float64)
    c[:, 0] = spikes[:, 0]
    for t_idx in range(1, n_t):
        c[:, t_idx] = gamma * c[:, t_idx - 1] + spikes[:, t_idx]
    return c


def _ar1_adjoint(resid: np.ndarray, gamma: float) -> np.ndarray:
    """Compute adjoint AR(1) operator `g_t = gamma * g_{t+1} + r_t`."""
    n_rois, n_t = resid.shape
    g = np.empty((n_rois, n_t), dtype=np.float64)
    g[:, -1] = resid[:, -1]
    for t_idx in range(n_t - 2, -1, -1):
        g[:, t_idx] = gamma * g[:, t_idx + 1] + resid[:, t_idx]
    return g


def _ar1_lipschitz(n_t: int, gamma: float) -> float:
    """Compute tight Lipschitz constant `||H||_2^2` via power iteration."""
    if n_t == 1 or gamma == 0.0:
        return 1.0
    v = np.ones((1, n_t), dtype=np.float64) / math.sqrt(float(n_t))
    eig = 1.0
    for _ in range(15):
        hv = _ar1_forward(v, gamma)
        ht_hv = _ar1_adjoint(hv, gamma)
        norm = float(np.linalg.norm(ht_hv))
        if norm <= _EPS:
            break
        v = ht_hv / norm
        eig = norm
    return max(1.0, eig * 1.01)


def deconvolve_calcium_ar1(
    traces: np.ndarray | Sequence[float],
    *,
    gamma: float | None = None,
    decay_tau_frames: float | None = None,
    lam: float = 0.1,
    max_iter: int = 200,
    nonneg: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Deconvolve AR(1) calcium traces into denoised calcium and inferred spike trains.

    Solves `min_s 0.5 * ||y - H(s)||_2^2 + lam * ||s||_1` (subject to `s >= 0` when
    `nonneg=True`) via pure-NumPy adaptive-restart FISTA, where `(H(s))_t = gamma * c_{t-1} + s_t`.

    Parameters
    ----------
    traces:
        1D `(T,)` or 2D `(N, T)` array of calcium traces.
    gamma:
        Discrete AR(1) decay factor in `[0, 1)`. Mutually exclusive with `decay_tau_frames`.
    decay_tau_frames:
        Exponential decay time constant `tau` in frames (`gamma = exp(-1 / tau)`).
    lam:
        L1 sparsity penalty (`>= 0`).
    max_iter:
        Maximum FISTA iterations (`>= 1`).
    nonneg:
        Enforce non-negative spikes (`s >= 0`).
    """
    if gamma is not None and decay_tau_frames is not None:
        raise ValueError("Specify at most one of `gamma` or `decay_tau_frames`, not both")
    lam_val = _validate_nonneg_float(lam, "lam")
    n_iter = _validate_int_min(max_iter, "max_iter", 1)
    nonneg_flag = _validate_bool(nonneg, "nonneg")

    arr2d, was_1d = _validate_traces_2d(traces, allow_1d=True, min_frames=1)

    if gamma is not None:
        g_val = _validate_nonneg_float(gamma, "gamma")
        if g_val >= 1.0:
            raise ValueError(f"gamma must be in [0, 1); received {gamma!r}")
    elif decay_tau_frames is not None:
        tau_val = _validate_positive_float(decay_tau_frames, "decay_tau_frames")
        g_val = math.exp(-1.0 / tau_val)
    else:
        g_val = _estimate_ar1_gamma(arr2d)

    n_t = arr2d.shape[1]

    if g_val == 0.0:
        if nonneg_flag:
            s_curr = np.maximum(0.0, arr2d - lam_val)
        else:
            s_curr = np.sign(arr2d) * np.maximum(0.0, np.abs(arr2d) - lam_val)
        denoised = np.array(s_curr, dtype=np.float64)
        if was_1d:
            return denoised[0], s_curr[0]
        return denoised, s_curr

    if nonneg_flag and n_iter >= 200:
        # Exact O(N * T) OASIS active-set Pool Adjacent Violators solver for
        #   min_{s >= 0} 0.5 * ||H s - y||_2^2 + lam * sum(s)
        # where c = H s satisfies c[0] = s[0] >= 0, c[t] = g * c[t-1] + s[t] >= g * c[t-1].
        # Shifting y_tilde[0..T-2] = y - lam * (1 - g), y_tilde[T-1] = y - lam absorbs the
        # L1 penalty identically into the quadratic objective 0.5 * ||c - y_tilde||_2^2.
        n_rois = arr2d.shape[0]
        denoised = np.empty((n_rois, n_t), dtype=np.float64)
        s_out = np.empty((n_rois, n_t), dtype=np.float64)
        g_pows = np.power(g_val, np.arange(n_t + 1, dtype=np.float64))
        g2_pows = g_pows * g_pows
        mu_inner = lam_val * (1.0 - g_val)

        for r_idx in range(n_rois):
            y_row = arr2d[r_idx]
            y_tilde = y_row - mu_inner
            y_tilde[-1] = y_row[-1] - lam_val
            yt_list = y_tilde.tolist()
            # Pools: [num, weight, start_t, length, val]
            pools: list[list[Any]] = []
            for t_i in range(n_t):
                num_i = yt_list[t_i]
                v_i = num_i if t_i > 0 else (num_i if num_i > 0.0 else 0.0)
                pools.append([num_i, 1.0, t_i, 1, v_i])
                while len(pools) >= 2:
                    p_prev = pools[-2]
                    p_cur = pools[-1]
                    l_prev = p_prev[3]
                    if p_cur[4] < p_prev[4] * g_pows[l_prev]:
                        gp = float(g_pows[l_prev])
                        g2p = float(g2_pows[l_prev])
                        new_num = p_prev[0] + gp * p_cur[0]
                        new_w = p_prev[1] + g2p * p_cur[1]
                        new_v = new_num / new_w
                        if p_prev[2] == 0 and new_v < 0.0:
                            new_v = 0.0
                        p_prev[0] = new_num
                        p_prev[1] = new_w
                        p_prev[3] = l_prev + p_cur[3]
                        p_prev[4] = new_v
                        pools.pop()
                    else:
                        break

            c_row = denoised[r_idx]
            s_row = s_out[r_idx]
            s_row[:] = 0.0
            prev_c_end = 0.0
            for _num, _w, t0, length, v_pool in pools:
                c_row[t0 : t0 + length] = v_pool * g_pows[:length]
                if t0 == 0:
                    s_row[0] = v_pool
                else:
                    s_row[t0] = max(0.0, v_pool - g_val * prev_c_end)
                prev_c_end = v_pool * float(g_pows[length - 1])

        if was_1d:
            return denoised[0], s_out[0]
        return denoised, s_out

    # Vectorized AR(1) operator: dense BLAS Gram matrix for moderate T (<= 1024),
    # exact padded FFT convolution for long traces (T > 1024).
    _fwd_final: Any
    if n_t <= 1024:
        idx = np.arange(n_t, dtype=np.intp)
        lag_mat = idx[:, None] - idx[None, :]
        h_mat = np.where(lag_mat >= 0, np.power(g_val, np.maximum(lag_mat, 0)), 0.0)
        h_mat_t = np.ascontiguousarray(h_mat.T)
        gram = h_mat_t @ h_mat
        ht_y = arr2d @ h_mat

        v = np.ones((1, n_t), dtype=np.float64) / math.sqrt(float(n_t))
        eig = 1.0
        for _ in range(15):
            gv = v @ gram
            norm = float(np.linalg.norm(gv))
            if norm <= _EPS:
                break
            v = gv / norm
            eig = norm
        lip = max(1.0, eig * 1.01)

        def _grad_fn(z: np.ndarray) -> np.ndarray:
            return z @ gram - ht_y

        def _fwd_final(s: np.ndarray) -> np.ndarray:
            return s @ h_mat_t
    else:
        fft_len = 1 << (2 * n_t - 1).bit_length()
        h_ir = np.power(g_val, np.arange(n_t, dtype=np.float64))
        h_fft = np.fft.rfft(h_ir, n=fft_len)
        h_fft_conj = np.conj(h_fft)

        def _fwd_fft(x: np.ndarray) -> np.ndarray:
            return np.fft.irfft(
                np.fft.rfft(x, n=fft_len, axis=1) * h_fft, n=fft_len, axis=1
            )[:, :n_t]

        def _adj_fft(r: np.ndarray) -> np.ndarray:
            return np.fft.irfft(
                np.fft.rfft(r, n=fft_len, axis=1) * h_fft_conj, n=fft_len, axis=1
            )[:, :n_t]

        v = np.ones((1, n_t), dtype=np.float64) / math.sqrt(float(n_t))
        eig = 1.0
        for _ in range(15):
            ht_hv = _adj_fft(_fwd_fft(v))
            norm = float(np.linalg.norm(ht_hv))
            if norm <= _EPS:
                break
            v = ht_hv / norm
            eig = norm
        lip = max(1.0, eig * 1.01)

        def _grad_fn(z: np.ndarray) -> np.ndarray:
            return _adj_fft(_fwd_fft(z) - arr2d)

        _fwd_final = _fwd_fft

    step = 1.0 / lip
    thresh = step * lam_val

    s_curr = np.zeros_like(arr2d)
    z_curr = np.zeros_like(arr2d)
    t_fista = 1.0

    for _ in range(n_iter):
        grad = _grad_fn(z_curr)
        cand = z_curr - step * grad
        if nonneg_flag:
            s_next = np.maximum(0.0, cand - thresh)
        else:
            s_next = np.sign(cand) * np.maximum(0.0, np.abs(cand) - thresh)

        diff = s_next - s_curr
        # Adaptive gradient restart per ROI
        restart_dot = np.sum((z_curr - s_next) * diff, axis=1, keepdims=True)
        if np.all(restart_dot > 0.0):
            t_next = 1.0
            z_next = s_next
        else:
            t_next = 0.5 * (1.0 + math.sqrt(1.0 + 4.0 * t_fista * t_fista))
            beta = (t_fista - 1.0) / t_next
            z_next = s_next + beta * diff
            restart_mask = (restart_dot > 0.0)[:, 0]
            if np.any(restart_mask):
                z_next[restart_mask] = s_next[restart_mask]

        rel_change = float(np.linalg.norm(diff)) / max(1.0, float(np.linalg.norm(s_next)))
        s_curr = s_next
        z_curr = z_next
        t_fista = t_next
        if rel_change < 1e-7:
            break

    denoised = _fwd_final(s_curr)
    if was_1d:
        return denoised[0], s_curr[0]
    return denoised, s_curr


# ---------------------------------------------------------------------------
# 7. Zero-lag and lagged trace correlation
# ---------------------------------------------------------------------------


def correlate_traces(
    traces: np.ndarray | Sequence[float] | Sequence[Sequence[float]],
    *,
    max_lag: int = 0,
    demean: bool = True,
) -> dict[str, np.ndarray]:
    """Compute zero-lag Pearson correlation and optional lagged cross-correlation matrices.

    Lag convention: `lag_matrix[i, j] = +d` means trace `j` lags trace `i` by `d`
    frames, so aligning `traces[i, :T - d]` with `traces[j, d:]` maximizes
    `|cross_correlation[i, j, lag]|`.
    """
    lag_lim = _validate_int_min(max_lag, "max_lag", 0)
    demean_flag = _validate_bool(demean, "demean")

    arr2d, _ = _validate_traces_2d(traces, allow_1d=True, min_frames=2)
    n_rois, n_t = arr2d.shape
    if lag_lim >= n_t:
        raise ValueError(f"max_lag ({lag_lim}) must be < number of frames ({n_t})")

    work = arr2d - np.mean(arr2d, axis=1, keepdims=True) if demean_flag else arr2d
    norms = np.linalg.norm(work, axis=1)
    denom = np.outer(norms, norms)
    corr = np.zeros((n_rois, n_rois), dtype=np.float64)
    valid = denom > _EPS
    cov = work @ work.T
    corr[valid] = cov[valid] / denom[valid]
    corr = np.clip(corr, -1.0, 1.0)

    if lag_lim == 0:
        return {"correlation": corr}

    lags = np.arange(-lag_lim, lag_lim + 1, dtype=np.int64)
    n_lags = len(lags)
    xcorr = np.zeros((n_rois, n_rois, n_lags), dtype=np.float64)

    for lag_pos, lag in enumerate(lags):
        lag_i = int(lag)
        if lag_i == 0:
            xcorr[:, :, lag_pos] = corr
        elif lag_i > 0:
            a = work[:, : n_t - lag_i]
            b = work[:, lag_i:]
            na = np.linalg.norm(a, axis=1)
            nb = np.linalg.norm(b, axis=1)
            d_ab = np.outer(na, nb)
            ok = d_ab > _EPS
            mat = np.zeros((n_rois, n_rois), dtype=np.float64)
            prod = a @ b.T
            mat[ok] = prod[ok] / d_ab[ok]
            xcorr[:, :, lag_pos] = np.clip(mat, -1.0, 1.0)
        else:
            m = -lag_i
            a = work[:, m:]
            b = work[:, : n_t - m]
            na = np.linalg.norm(a, axis=1)
            nb = np.linalg.norm(b, axis=1)
            d_ab = np.outer(na, nb)
            ok = d_ab > _EPS
            mat = np.zeros((n_rois, n_rois), dtype=np.float64)
            prod = a @ b.T
            mat[ok] = prod[ok] / d_ab[ok]
            xcorr[:, :, lag_pos] = np.clip(mat, -1.0, 1.0)

    # Select peak by largest absolute cross-correlation, breaking ties toward smallest |lag|
    abs_xcorr = np.abs(xcorr)
    abs_lags = np.abs(lags)
    peak_corr = np.zeros((n_rois, n_rois), dtype=np.float64)
    lag_matrix = np.zeros((n_rois, n_rois), dtype=np.int64)

    for i_idx in range(n_rois):
        for j_idx in range(n_rois):
            row_abs = abs_xcorr[i_idx, j_idx]
            max_abs = float(np.max(row_abs))
            if max_abs <= 0.0:
                lag_matrix[i_idx, j_idx] = 0
                peak_corr[i_idx, j_idx] = 0.0
            else:
                tied = np.flatnonzero(row_abs >= max_abs - 1e-12)
                best_pos = int(tied[int(np.argmin(abs_lags[tied]))])
                lag_matrix[i_idx, j_idx] = int(lags[best_pos])
                peak_corr[i_idx, j_idx] = float(xcorr[i_idx, j_idx, best_pos])

    return {
        "correlation": corr,
        "peak_correlation": peak_corr,
        "lag_matrix": lag_matrix,
        "lags": lags,
        "cross_correlation": xcorr,
    }
