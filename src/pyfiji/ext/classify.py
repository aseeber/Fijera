"""NOT A TRANSCRIPTION — cleanroom Layer-B trainable multi-scale pixel and object classifier.

Implemented in 100% pure NumPy and Python stdlib using only `pyfiji.ij1` types
(zero `PySide6`, `scipy`, `skimage`, `PIL`, or `sklearn`):
  * `extract_pixel_features_2d` & `extract_pixel_features_3d`: multi-scale separable
    Gaussian smoothing, gradient magnitude, scale-normalized Laplacian (LoG),
    Difference of Gaussians (DoG), Hessian eigenvalues, and structure-tensor energy
    and coherency feature banks.
  * `train_pixel_classifier`, `predict_pixel_probabilities`, `predict_pixel_labels`:
    Random Forest pixel classification trained from sparse integer scribble maps or
    `Roi` mappings, with OOB accuracy, macro-F1, mean IoU, confusion matrix, and Gini
    feature importances.
  * `train_object_classifier` & `predict_object_classes`: Random Forest classification
    over numeric columns of `ResultsTable` or row mappings.
  * `classifier_to_json` & `classifier_from_json`: pickle-free JSON round-trip
    serialization for pixel and object models.
"""
from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_float as _unpack_rgb_float
from pyfiji.ij1 import image_processor, roi as roi_module
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "ClassificationMetrics",
    "ObjectClassifierModel",
    "PixelClassifierModel",
    "classifier_from_json",
    "classifier_to_json",
    "extract_pixel_features_2d",
    "extract_pixel_features_3d",
    "predict_object_classes",
    "predict_pixel_labels",
    "predict_pixel_probabilities",
    "train_object_classifier",
    "train_pixel_classifier",
]

_VALID_FEATURES: tuple[str, ...] = (
    "gaussian",
    "gradient",
    "laplacian",
    "dog",
    "hessian",
    "structure",
)


@dataclass
class ClassificationMetrics:
    """Evaluation summary computed from training and out-of-bag predictions."""

    accuracy: float
    oob_accuracy: float | None
    macro_f1: float
    mean_iou: float
    confusion_matrix: np.ndarray
    feature_importances: dict[str, float]


@dataclass
class PixelClassifierModel:
    """Trained multi-scale Random Forest pixel classifier."""

    trees: list[dict[str, Any]]
    classes: tuple[int, ...]
    class_names: tuple[str, ...]
    feature_names: tuple[str, ...]
    sigmas: tuple[float, ...]
    features: tuple[str, ...]
    ndim: int
    metrics: ClassificationMetrics | None
    seed: int


@dataclass
class ObjectClassifierModel:
    """Trained Random Forest classifier over tabular object measurements."""

    trees: list[dict[str, Any]]
    classes: tuple[Any, ...]
    feature_names: tuple[str, ...]
    metrics: ClassificationMetrics | None
    seed: int


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _validate_positive_int(val: Any, label: str, *, minimum: int = 1) -> int:
    """Validate an integer parameter, rejecting booleans and values below `minimum`."""
    if isinstance(val, bool) or not isinstance(val, (int, np.integer)):
        raise ValueError(f"{label} must be an integer >= {minimum}; got {val!r}")
    ival = int(val)
    if ival < minimum:
        raise ValueError(f"{label} must be >= {minimum}; got {val!r}")
    return ival


def _validate_sigmas(sigmas: Sequence[float]) -> tuple[float, ...]:
    """Validate non-empty positive finite sigma scales."""
    if isinstance(sigmas, (str, bytes)):
        raise ValueError("sigmas must be a sequence of positive numbers")
    out: list[float] = []
    for raw in sigmas:
        if isinstance(raw, bool) or not isinstance(raw, (int, float, np.number)):
            raise ValueError(f"sigma must be a finite number > 0; got {raw!r}")
        s = float(raw)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"sigma must be finite and > 0; got {raw!r}")
        out.append(s)
    if not out:
        raise ValueError("sigmas must contain at least one scale")
    return tuple(out)


def _validate_features(features: Sequence[str]) -> tuple[str, ...]:
    """Validate feature family names against the supported feature bank."""
    if isinstance(features, (str, bytes)):
        raise ValueError("features must be a sequence of feature family names")
    out: list[str] = []
    for name in features:
        raw_name: Any = name
        if not isinstance(raw_name, str) or raw_name not in _VALID_FEATURES:
            raise ValueError(
                f"Unknown feature family {name!r}; expected one of {_VALID_FEATURES}"
            )
        if raw_name not in out:
            out.append(raw_name)
    if not out:
        raise ValueError("features must contain at least one feature family")
    return tuple(out)


def _format_sigma(sigma: float) -> str:
    """Format sigma cleanly and deterministically for feature names."""
    return f"{float(sigma):g}"


# ---------------------------------------------------------------------------
# Pure-NumPy separable filtering & multi-scale feature extraction
# ---------------------------------------------------------------------------


def _reflect_indices(length: int, pad: int) -> np.ndarray:
    """Build symmetric mirror-reflection indices for an axis of size `length`."""
    if length <= 1:
        return np.zeros(length + 2 * pad, dtype=np.intp)
    idx = np.arange(-pad, length + pad, dtype=np.intp)
    period = 2 * (length - 1)
    idx = np.mod(idx, period)
    return np.where(idx >= length, period - idx, idx)


def _convolve_axis_1d(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """Convolve `arr` along `axis` with 1D `kernel` using mirror reflection."""
    n = arr.shape[axis]
    rad = (len(kernel) - 1) // 2
    if rad == 0:
        return np.array(arr, dtype=np.float64)
    idx = _reflect_indices(n, rad)
    moved = np.moveaxis(arr, axis, 0)
    padded = moved[idx]
    acc = np.zeros_like(moved, dtype=np.float64)
    for k_idx in range(len(kernel)):
        coeff = float(kernel[k_idx])
        if coeff != 0.0:
            acc += coeff * padded[k_idx : k_idx + n]
    return np.moveaxis(acc, 0, axis)


def _gaussian_blur_nd(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Separable N-dimensional Gaussian blur in pure NumPy."""
    out = np.asarray(arr, dtype=np.float64)
    if sigma <= 0.0:
        return np.array(out, dtype=np.float64)
    rad = max(1, int(math.ceil(3.0 * sigma)))
    offsets = np.arange(-rad, rad + 1, dtype=np.float64)
    ker = np.exp(-0.5 * (offsets / sigma) ** 2)
    ker = ker / float(np.sum(ker))
    cur = out
    for ax in range(out.ndim):
        if out.shape[ax] > 1:
            cur = _convolve_axis_1d(cur, ker, ax)
    return cur


def _central_diff_axis(arr: np.ndarray, axis: int) -> np.ndarray:
    """Exact central-difference first derivative along `axis` with reflection."""
    n = arr.shape[axis]
    if n <= 1:
        return np.zeros_like(arr, dtype=np.float64)
    idx = _reflect_indices(n, 1)
    moved = np.moveaxis(arr, axis, 0)
    padded = moved[idx]
    diff = 0.5 * (padded[2 : n + 2] - padded[0:n])
    return np.moveaxis(diff, 0, axis)


def _second_diff_axis(arr: np.ndarray, axis: int) -> np.ndarray:
    """Exact second-order finite difference `[1, -2, 1]` along `axis` with reflection."""
    n = arr.shape[axis]
    if n <= 1:
        return np.zeros_like(arr, dtype=np.float64)
    idx = _reflect_indices(n, 1)
    moved = np.moveaxis(arr, axis, 0)
    padded = moved[idx]
    d2 = padded[2 : n + 2] - 2.0 * padded[1 : n + 1] + padded[0:n]
    return np.moveaxis(d2, 0, axis)


def _sobel_2d(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact 2D Sobel derivatives `(dy, dx)` on a 2D array."""
    smooth_ker = np.array([0.25, 0.5, 0.25], dtype=np.float64)
    diff_ker = np.array([-0.5, 0.0, 0.5], dtype=np.float64)
    dy = _convolve_axis_1d(_convolve_axis_1d(arr, smooth_ker, 1), diff_ker, 0)
    dx = _convolve_axis_1d(_convolve_axis_1d(arr, smooth_ker, 0), diff_ker, 1)
    return dy, dx


def _unpack_rgb_u32(plane: np.ndarray) -> np.ndarray:
    """Unpack packed `0xFFRRGGBB` uint32 plane into `(3, H, W)` float64."""
    return np.moveaxis(_unpack_rgb_float(plane), -1, 0)


def _extract_channels_2d(image: ImagePlus | np.ndarray) -> np.ndarray:
    """Normalize a 2D grayscale, RGB, or multi-channel input to `(C, H, W)` float64."""
    if isinstance(image, ImagePlus):
        if image.image_type == COLOR_RGB:
            if image.n_channels == 1:
                return _unpack_rgb_u32(image.plane())
            chans = [_unpack_rgb_u32(image.plane(c=c + 1)) for c in range(image.n_channels)]
            return np.concatenate(chans, axis=0)
        if image.n_channels > 1:
            return np.stack(
                [np.asarray(image.plane(c=c + 1), dtype=np.float64) for c in range(image.n_channels)],
                axis=0,
            )
        return np.asarray(image.plane(), dtype=np.float64)[None, :, :]

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return arr[None, :, :]
    if arr.ndim == 3:
        _h, _w, d2 = arr.shape
        if d2 in (3, 4) and (arr.shape[0] > 4 or arr.shape[0] == arr.shape[1]):
            rgb = np.moveaxis(arr[:, :, :3], 2, 0)
            return np.ascontiguousarray(rgb, dtype=np.float64)
        return np.ascontiguousarray(arr, dtype=np.float64)
    raise ValueError(
        f"2D feature extraction expects (H, W), (C, H, W), or (H, W, 3) input; got shape {arr.shape}"
    )


def _extract_volume_3d(volume: ImagePlus | np.ndarray) -> np.ndarray:
    """Normalize a 3D volume input to `(Z, H, W)` float64."""
    if isinstance(volume, ImagePlus):
        n_slices = max(1, int(volume.n_slices))
        planes: list[np.ndarray] = []
        for z_idx in range(n_slices):
            pl = volume.plane(c=1, z=z_idx + 1)
            if volume.image_type == COLOR_RGB:
                rgb = _unpack_rgb_u32(pl)
                planes.append(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
            else:
                planes.append(np.asarray(pl, dtype=np.float64))
        return np.stack(planes, axis=0)

    arr = np.asarray(volume, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"3D feature extraction expects a (Z, H, W) volume; got shape {arr.shape}")
    return np.ascontiguousarray(arr, dtype=np.float64)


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
    sigma_tuple = _validate_sigmas(sigmas)
    feat_tuple = _validate_features(features)
    chans = _extract_channels_2d(image)
    n_ch, height, width = chans.shape
    if height < 1 or width < 1:
        raise ValueError(f"Image spatial dimensions must be >= 1; got {(height, width)}")

    planes: list[np.ndarray] = []
    names: list[str] = []

    for ch_idx in range(n_ch):
        ch = chans[ch_idx]
        prefix = f"c{ch_idx}_" if n_ch > 1 else ""
        for sigma in sigma_tuple:
            s_tag = _format_sigma(sigma)
            g_s = _gaussian_blur_nd(ch, sigma)
            s2 = sigma * sigma
            sobel_pair: tuple[np.ndarray, np.ndarray] | None = None

            for feat_name in feat_tuple:
                if feat_name == "gaussian":
                    planes.append(g_s.astype(np.float32))
                    names.append(f"{prefix}gaussian_s{s_tag}")
                elif feat_name == "gradient":
                    if sobel_pair is None:
                        sobel_pair = _sobel_2d(g_s)
                    dy, dx = sobel_pair
                    planes.append(np.hypot(dy, dx).astype(np.float32))
                    names.append(f"{prefix}gradient_s{s_tag}")
                elif feat_name == "laplacian":
                    d2y = _second_diff_axis(g_s, 0)
                    d2x = _second_diff_axis(g_s, 1)
                    planes.append((s2 * (d2y + d2x)).astype(np.float32))
                    names.append(f"{prefix}laplacian_s{s_tag}")
                elif feat_name == "dog":
                    g_wide = _gaussian_blur_nd(ch, sigma * 1.6)
                    planes.append((g_s - g_wide).astype(np.float32))
                    names.append(f"{prefix}dog_s{s_tag}")
                elif feat_name == "hessian":
                    hyy = s2 * _second_diff_axis(g_s, 0)
                    hxx = s2 * _second_diff_axis(g_s, 1)
                    hxy = s2 * _central_diff_axis(_central_diff_axis(g_s, 1), 0)
                    half_tr = 0.5 * (hyy + hxx)
                    half_diff = 0.5 * (hyy - hxx)
                    rad = np.hypot(half_diff, hxy)
                    planes.append((half_tr + rad).astype(np.float32))
                    names.append(f"{prefix}hessian_l1_s{s_tag}")
                    planes.append((half_tr - rad).astype(np.float32))
                    names.append(f"{prefix}hessian_l2_s{s_tag}")
                elif feat_name == "structure":
                    if sobel_pair is None:
                        sobel_pair = _sobel_2d(g_s)
                    gy, gx = sobel_pair
                    rho = max(1.0, 1.5 * sigma)
                    jyy = _gaussian_blur_nd(gy * gy, rho)
                    jyx = _gaussian_blur_nd(gy * gx, rho)
                    jxx = _gaussian_blur_nd(gx * gx, rho)
                    energy = jyy + jxx
                    aniso = np.sqrt((jyy - jxx) ** 2 + 4.0 * (jyx * jyx))
                    coherency = np.where(energy > 0.0, aniso / (energy + 1e-12), 0.0)
                    planes.append(energy.astype(np.float32))
                    names.append(f"{prefix}structure_energy_s{s_tag}")
                    planes.append(np.clip(coherency, 0.0, 1.0).astype(np.float32))
                    names.append(f"{prefix}structure_coherency_s{s_tag}")

    stack = np.stack(planes, axis=0).astype(np.float32)
    return stack, tuple(names)


def _eigvalsh_sym3x3(
    a00: np.ndarray,
    a11: np.ndarray,
    a22: np.ndarray,
    a01: np.ndarray,
    a02: np.ndarray,
    a12: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Closed-form Cardano/Smith eigenvalues `(lam_min, lam_mid, lam_max)` of 3x3 symmetric arrays."""
    a00_f = np.asarray(a00, dtype=np.float64)
    a11_f = np.asarray(a11, dtype=np.float64)
    a22_f = np.asarray(a22, dtype=np.float64)
    a01_f = np.asarray(a01, dtype=np.float64)
    a02_f = np.asarray(a02, dtype=np.float64)
    a12_f = np.asarray(a12, dtype=np.float64)

    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        p1 = a01_f * a01_f + a02_f * a02_f + a12_f * a12_f
        trace = a00_f + a11_f + a22_f
        q = trace * (1.0 / 3.0)
        d00 = a00_f - q
        d11 = a11_f - q
        d22 = a22_f - q
        p2 = d00 * d00 + d11 * d11 + d22 * d22 + 2.0 * p1
        p = np.sqrt(np.maximum(p2 * (1.0 / 6.0), 0.0))

        scale2 = a00_f * a00_f + a11_f * a11_f + a22_f * a22_f
        is_diag = (p1 <= 1e-30 * scale2) | (p <= 1e-300)

        inv_p = 1.0 / np.where(is_diag, 1.0, p)
        b00 = d00 * inv_p
        b11 = d11 * inv_p
        b22 = d22 * inv_p
        b01 = a01_f * inv_p
        b02 = a02_f * inv_p
        b12 = a12_f * inv_p

        det_b = (
            b00 * (b11 * b22 - b12 * b12)
            - b01 * (b01 * b22 - b12 * b02)
            + b02 * (b01 * b12 - b11 * b02)
        )
        r = np.clip(0.5 * det_b, -1.0, 1.0)
        phi = np.arccos(r) * (1.0 / 3.0)

        eig_max = q + 2.0 * p * np.cos(phi)
        eig_min = q + 2.0 * p * np.cos(phi + (2.0 * math.pi / 3.0))
        eig_mid = trace - eig_min - eig_max

        diag_min = np.minimum(np.minimum(a00_f, a11_f), a22_f)
        diag_max = np.maximum(np.maximum(a00_f, a11_f), a22_f)
        diag_mid = trace - diag_min - diag_max

        lam_min = np.where(is_diag, diag_min, eig_min)
        lam_mid = np.where(is_diag, diag_mid, eig_mid)
        lam_max = np.where(is_diag, diag_max, eig_max)
    return lam_min, lam_mid, lam_max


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
    sigma_tuple = _validate_sigmas(sigmas)
    feat_tuple = _validate_features(features)
    vol = _extract_volume_3d(volume)
    depth, height, width = vol.shape
    if depth < 1 or height < 1 or width < 1:
        raise ValueError(f"Volume dimensions must be >= 1; got {vol.shape}")

    vols: list[np.ndarray] = []
    names: list[str] = []

    for sigma in sigma_tuple:
        s_tag = _format_sigma(sigma)
        g_s = _gaussian_blur_nd(vol, sigma)
        s2 = sigma * sigma
        grad_xyz: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None

        for feat_name in feat_tuple:
            if feat_name == "gaussian":
                vols.append(g_s.astype(np.float32))
                names.append(f"gaussian_s{s_tag}")
            elif feat_name == "gradient":
                if grad_xyz is None:
                    grad_xyz = (
                        _central_diff_axis(g_s, 0),
                        _central_diff_axis(g_s, 1),
                        _central_diff_axis(g_s, 2),
                    )
                gz, gy, gx = grad_xyz
                vols.append(np.sqrt(gz * gz + gy * gy + gx * gx).astype(np.float32))
                names.append(f"gradient_s{s_tag}")
            elif feat_name == "laplacian":
                d2z = _second_diff_axis(g_s, 0)
                d2y = _second_diff_axis(g_s, 1)
                d2x = _second_diff_axis(g_s, 2)
                vols.append((s2 * (d2z + d2y + d2x)).astype(np.float32))
                names.append(f"laplacian_s{s_tag}")
            elif feat_name == "dog":
                g_wide = _gaussian_blur_nd(vol, sigma * 1.6)
                vols.append((g_s - g_wide).astype(np.float32))
                names.append(f"dog_s{s_tag}")
            elif feat_name == "hessian":
                hzz = s2 * _second_diff_axis(g_s, 0)
                hyy = s2 * _second_diff_axis(g_s, 1)
                hxx = s2 * _second_diff_axis(g_s, 2)
                hzy = s2 * _central_diff_axis(_central_diff_axis(g_s, 1), 0)
                hzx = s2 * _central_diff_axis(_central_diff_axis(g_s, 2), 0)
                hyx = s2 * _central_diff_axis(_central_diff_axis(g_s, 2), 1)
                lam_min, lam_mid, lam_max = _eigvalsh_sym3x3(hzz, hyy, hxx, hzy, hzx, hyx)
                for idx_l, lam in enumerate((lam_max, lam_mid, lam_min)):
                    vols.append(lam.astype(np.float32))
                    names.append(f"hessian_l{idx_l + 1}_s{s_tag}")
            elif feat_name == "structure":
                if grad_xyz is None:
                    grad_xyz = (
                        _central_diff_axis(g_s, 0),
                        _central_diff_axis(g_s, 1),
                        _central_diff_axis(g_s, 2),
                    )
                gz, gy, gx = grad_xyz
                rho = max(1.0, 1.5 * sigma)
                jzz = _gaussian_blur_nd(gz * gz, rho)
                jyy = _gaussian_blur_nd(gy * gy, rho)
                jxx = _gaussian_blur_nd(gx * gx, rho)
                jzy = _gaussian_blur_nd(gz * gy, rho)
                jzx = _gaussian_blur_nd(gz * gx, rho)
                jyx = _gaussian_blur_nd(gy * gx, rho)
                energy = jzz + jyy + jxx
                mu3, _mu2, mu1 = _eigvalsh_sym3x3(jzz, jyy, jxx, jzy, jzx, jyx)
                coherency = np.where(energy > 0.0, (mu1 - mu3) / (energy + 1e-12), 0.0)
                vols.append(energy.astype(np.float32))
                names.append(f"structure_energy_s{s_tag}")
                vols.append(np.clip(coherency, 0.0, 1.0).astype(np.float32))
                names.append(f"structure_coherency_s{s_tag}")

    stack = np.stack(vols, axis=0).astype(np.float32)
    return stack, tuple(names)


# ---------------------------------------------------------------------------
# Pure-NumPy Random Forest (CART with sorted cumulative Gini scan)
# ---------------------------------------------------------------------------


def _build_cart_tree(
    x_data: np.ndarray,
    y_data: np.ndarray,
    n_classes: int,
    *,
    max_depth: int,
    min_samples_leaf: int,
    m_try: int,
    rng: np.random.Generator,
    feat_imp_accum: np.ndarray,
) -> dict[str, Any]:
    """Train a single CART decision tree using vectorized sorted Gini scans."""
    n_total, n_features = x_data.shape
    feat_list: list[int] = []
    thresh_list: list[float] = []
    left_list: list[int] = []
    right_list: list[int] = []
    probs_list: list[list[float]] = []

    def _allocate_node(y_sub: np.ndarray) -> tuple[int, np.ndarray, float]:
        counts = np.bincount(y_sub, minlength=n_classes).astype(np.float64)
        n_sub = float(y_sub.shape[0])
        probs = counts / n_sub
        node_id = len(feat_list)
        feat_list.append(-1)
        thresh_list.append(0.0)
        left_list.append(-1)
        right_list.append(-1)
        probs_list.append([float(p) for p in probs])
        return node_id, counts, n_sub

    def _partition_node(indices: np.ndarray, depth: int) -> int:
        y_sub = y_data[indices]
        node_id, counts, n_sub = _allocate_node(y_sub)
        n_int = int(n_sub)
        sum_sq_total = float(np.dot(counts, counts))
        parent_score = sum_sq_total / n_sub
        # Node impurity G = 1 - sum((c / n)^2)
        gini_parent = 1.0 - sum_sq_total / (n_sub * n_sub)

        if depth >= max_depth or n_int < 2 * min_samples_leaf or gini_parent <= 0.0:
            return node_id

        cand_feats = rng.choice(n_features, size=m_try, replace=False)
        best_score = parent_score
        best_feat = -1
        best_thresh = 0.0
        best_left_idx: np.ndarray | None = None
        best_right_idx: np.ndarray | None = None

        n_left_vec = np.arange(1, n_int, dtype=np.float64)
        n_right_vec = n_sub - n_left_vec
        leaf_ok = (n_left_vec >= min_samples_leaf) & (n_right_vec >= min_samples_leaf)
        if not np.any(leaf_ok):
            return node_id

        row_pos = np.arange(n_int, dtype=np.intp)
        for f_raw in cand_feats:
            f_idx = int(f_raw)
            vals = x_data[indices, f_idx]
            order = np.argsort(vals, kind="mergesort")
            v_sorted = vals[order]
            if v_sorted[0] == v_sorted[-1]:
                continue
            valid = (v_sorted[:-1] < v_sorted[1:]) & leaf_ok
            if not np.any(valid):
                continue

            y_sorted = y_sub[order]
            one_hot = np.zeros((n_int, n_classes), dtype=np.float64)
            one_hot[row_pos, y_sorted] = 1.0
            left_counts = np.cumsum(one_hot, axis=0)[:-1]
            right_counts = counts[None, :] - left_counts

            left_sq = np.sum(left_counts * left_counts, axis=1)
            right_sq = np.sum(right_counts * right_counts, axis=1)
            scores = (left_sq / n_left_vec) + (right_sq / n_right_vec)
            scores_masked = np.where(valid, scores, -1.0)
            cand_pos = int(np.argmax(scores_masked))
            cand_score = float(scores_masked[cand_pos])

            if cand_score > best_score + 1e-15:
                v_lo = float(v_sorted[cand_pos])
                v_hi = float(v_sorted[cand_pos + 1])
                thresh = 0.5 * (v_lo + v_hi)
                if thresh >= v_hi:
                    thresh = v_lo
                best_score = cand_score
                best_feat = f_idx
                best_thresh = thresh
                sorted_idx = indices[order]
                best_left_idx = sorted_idx[: cand_pos + 1]
                best_right_idx = sorted_idx[cand_pos + 1 :]

        if best_feat < 0 or best_left_idx is None or best_right_idx is None:
            return node_id

        # Weighted Gini impurity decrease = (score_best - sum_sq_total / n) / N_tree
        decrease = max(0.0, best_score - parent_score) / float(n_total)
        feat_imp_accum[best_feat] += decrease

        feat_list[node_id] = best_feat
        thresh_list[node_id] = best_thresh
        left_child = _partition_node(best_left_idx, depth + 1)
        right_child = _partition_node(best_right_idx, depth + 1)
        left_list[node_id] = left_child
        right_list[node_id] = right_child
        return node_id

    root_indices = np.arange(n_total, dtype=np.intp)
    _partition_node(root_indices, 0)

    return {
        "feature": feat_list,
        "threshold": thresh_list,
        "left": left_list,
        "right": right_list,
        "probs": probs_list,
    }


def _evaluate_tree(tree: dict[str, Any], f_rows: np.ndarray) -> np.ndarray:
    """Evaluate a single flat-array CART tree on `(F, N)` features -> `(N, K)` float64."""
    n_samples = f_rows.shape[1]
    feat_arr = tree["feature"]
    thresh_arr = tree["threshold"]
    left_arr = tree["left"]
    right_arr = tree["right"]
    probs_arr = np.asarray(tree["probs"], dtype=np.float64)

    if n_samples == 0:
        return np.empty((0, probs_arr.shape[1]), dtype=np.float64)

    node_out = np.empty(n_samples, dtype=np.int32)
    root_feat = feat_arr[0]
    if root_feat < 0:
        node_out.fill(0)
        return probs_arr[node_out]

    go_left = f_rows[root_feat] <= thresh_arr[0]
    stack: list[tuple[int, np.ndarray]] = [
        (right_arr[0], np.flatnonzero(~go_left)),
        (left_arr[0], np.flatnonzero(go_left)),
    ]
    while stack:
        nid, idx = stack.pop()
        if idx.shape[0] == 0:
            continue
        f_idx = feat_arr[nid]
        if f_idx < 0:
            node_out[idx] = nid
        else:
            branch_left = f_rows[f_idx, idx] <= thresh_arr[nid]
            stack.append((right_arr[nid], idx[~branch_left]))
            stack.append((left_arr[nid], idx[branch_left]))
    return probs_arr[node_out]


def _evaluate_forest(trees: list[dict[str, Any]], f_rows: np.ndarray) -> np.ndarray:
    """Average class probability predictions across all trees on `(F, N)` features."""
    if not trees:
        raise ValueError("Model contains no trees")
    n_classes = len(trees[0]["probs"][0])
    n_samples = f_rows.shape[1]
    if n_samples == 0:
        return np.empty((0, n_classes), dtype=np.float32)

    acc = np.zeros((n_samples, n_classes), dtype=np.float64)
    for tree in trees:
        acc += _evaluate_tree(tree, f_rows)
    acc /= float(len(trees))
    return acc.astype(np.float32)


def _compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_classes: int,
    oob_accuracy: float | None,
    feature_names: tuple[str, ...],
    feat_imp_raw: np.ndarray,
) -> ClassificationMetrics:
    """Compute confusion matrix, accuracy, macro-F1, mean IoU, and feature importances."""
    cm = np.zeros((n_classes, n_classes), dtype=np.int64)
    flat_idx = y_true.astype(np.int64) * n_classes + y_pred.astype(np.int64)
    counts = np.bincount(flat_idx, minlength=n_classes * n_classes)
    cm[:, :] = counts.reshape(n_classes, n_classes)

    total = int(y_true.shape[0])
    accuracy = float(np.trace(cm)) / float(total) if total > 0 else 0.0

    f1_scores: list[float] = []
    iou_scores: list[float] = []
    for c_idx in range(n_classes):
        tp = float(cm[c_idx, c_idx])
        fp = float(np.sum(cm[:, c_idx]) - tp)
        fn = float(np.sum(cm[c_idx, :]) - tp)
        denom_f1 = 2.0 * tp + fp + fn
        f1_scores.append((2.0 * tp / denom_f1) if denom_f1 > 0.0 else 0.0)
        denom_iou = tp + fp + fn
        iou_scores.append((tp / denom_iou) if denom_iou > 0.0 else 0.0)

    macro_f1 = float(sum(f1_scores) / float(n_classes)) if n_classes > 0 else 0.0
    mean_iou = float(sum(iou_scores) / float(n_classes)) if n_classes > 0 else 0.0

    imp_sum = float(np.sum(feat_imp_raw))
    if imp_sum > 0.0:
        norm_imp = feat_imp_raw / imp_sum
    else:
        norm_imp = np.zeros_like(feat_imp_raw, dtype=np.float64)

    importances = {
        feature_names[i]: float(norm_imp[i]) for i in range(len(feature_names))
    }

    return ClassificationMetrics(
        accuracy=accuracy,
        oob_accuracy=oob_accuracy,
        macro_f1=macro_f1,
        mean_iou=mean_iou,
        confusion_matrix=cm,
        feature_importances=importances,
    )


def _train_random_forest(
    x_data: np.ndarray,
    y_idx: np.ndarray,
    n_classes: int,
    feature_names: tuple[str, ...],
    *,
    n_trees: int,
    max_depth: int,
    min_samples_leaf: int,
    seed: int,
) -> tuple[list[dict[str, Any]], ClassificationMetrics]:
    """Train a Random Forest via bootstrap bagging and compute OOB + train metrics."""
    n_samples, n_features = x_data.shape
    m_try = max(1, int(math.sqrt(n_features)))
    rng = np.random.default_rng(seed)

    trees: list[dict[str, Any]] = []
    feat_imp_accum = np.zeros(n_features, dtype=np.float64)
    oob_prob_sum = np.zeros((n_samples, n_classes), dtype=np.float64)
    oob_counts = np.zeros(n_samples, dtype=np.int32)

    for _ in range(n_trees):
        boot_idx = rng.integers(0, n_samples, size=n_samples)
        in_bag = np.zeros(n_samples, dtype=bool)
        in_bag[boot_idx] = True
        oob_mask = ~in_bag

        tree = _build_cart_tree(
            x_data[boot_idx],
            y_idx[boot_idx],
            n_classes,
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            m_try=m_try,
            rng=rng,
            feat_imp_accum=feat_imp_accum,
        )
        trees.append(tree)

        if np.any(oob_mask):
            oob_probs = _evaluate_tree(tree, np.ascontiguousarray(x_data[oob_mask].T))
            oob_prob_sum[oob_mask] += oob_probs
            oob_counts[oob_mask] += 1

    has_oob = oob_counts > 0
    if np.any(has_oob):
        oob_preds = np.argmax(oob_prob_sum[has_oob], axis=1)
        oob_accuracy: float | None = float(np.mean(oob_preds == y_idx[has_oob]))
    else:
        oob_accuracy = None

    train_probs = _evaluate_forest(trees, np.ascontiguousarray(x_data.T))
    train_preds = np.argmax(train_probs, axis=1)
    metrics = _compute_metrics(
        y_idx,
        train_preds,
        n_classes,
        oob_accuracy,
        feature_names,
        feat_imp_accum,
    )
    return trees, metrics


# ---------------------------------------------------------------------------
# Scribble / ROI label rasterization
# ---------------------------------------------------------------------------


def _rasterize_roi_2d(roi: roi_module.Roi, height: int, width: int) -> np.ndarray:
    """Rasterize a single ImageJ `Roi` into a boolean `(H, W)` mask."""
    mask_out = np.zeros((height, width), dtype=bool)
    if roi.type == roi_module.RECTANGLE and roi.corner_diameter <= 0:
        x0 = max(0, int(roi.x))
        y0 = max(0, int(roi.y))
        x1 = min(width, int(roi.x + roi.width))
        y1 = min(height, int(roi.y + roi.height))
        if x1 > x0 and y1 > y0:
            mask_out[y0:y1, x0:x1] = True
        return mask_out

    if not roi.is_line() and roi.type != roi_module.POINT:
        sub_mask = roi_module.get_mask(roi)
        if sub_mask is not None:
            mh, mw = sub_mask.shape
            rx0, ry0 = int(roi.x), int(roi.y)
            dst_x0 = max(0, rx0)
            dst_y0 = max(0, ry0)
            dst_x1 = min(width, rx0 + mw)
            dst_y1 = min(height, ry0 + mh)
            if dst_x1 > dst_x0 and dst_y1 > dst_y0:
                sx0 = dst_x0 - rx0
                sy0 = dst_y0 - ry0
                sx1 = sx0 + (dst_x1 - dst_x0)
                sy1 = sy0 + (dst_y1 - dst_y0)
                mask_out[dst_y0:dst_y1, dst_x0:dst_x1] = sub_mask[sy0:sy1, sx0:sx1] > 0
            return mask_out

    if roi.type == roi_module.LINE and roi.stroke_width > 1:
        x1, y1, x2, y2 = roi_module.line_ends(roi)
        if x1 == x2 and y1 == y2:
            ix = int(math.floor(x1 + 0.5))
            iy = int(math.floor(y1 + 0.5))
            if 0 <= iy < height and 0 <= ix < width:
                mask_out[iy, ix] = True
            return mask_out

    canvas = image_processor.Plane(np.zeros((height, width), dtype=np.uint8), GRAY8)
    line_w = max(1, int(math.floor(roi.stroke_width + 0.5))) if roi.stroke_width > 0 else 1
    drawn = roi_module.draw_pixels(canvas, roi, 255, line_width=line_w)
    mask_out[:, :] = drawn.pixels > 0
    return mask_out


def _infer_pixel_ndim(
    image: ImagePlus | np.ndarray,
    labels: ImagePlus | np.ndarray | Mapping[str | int, Any],
) -> tuple[int, tuple[int, ...]]:
    """Determine spatial dimensionality (`2` or `3`) and spatial shape."""
    if isinstance(labels, ImagePlus):
        if labels.n_slices > 1:
            vol = _extract_volume_3d(image)
            return 3, vol.shape
        chans = _extract_channels_2d(image)
        return 2, (chans.shape[1], chans.shape[2])

    if not isinstance(labels, Mapping):
        lbl_arr = np.asarray(labels)
        if lbl_arr.ndim == 2:
            chans = _extract_channels_2d(image)
            return 2, (chans.shape[1], chans.shape[2])
        if lbl_arr.ndim == 3:
            vol = _extract_volume_3d(image)
            return 3, vol.shape
        raise ValueError(f"labels must be 2D or 3D; got shape {lbl_arr.shape}")

    if isinstance(image, ImagePlus):
        if image.n_slices > 1:
            vol = _extract_volume_3d(image)
            return 3, vol.shape
        chans = _extract_channels_2d(image)
        return 2, (chans.shape[1], chans.shape[2])

    arr = np.asarray(image)
    if arr.ndim == 2:
        return 2, arr.shape
    if arr.ndim == 3:
        if arr.shape[2] in (3, 4) and (arr.shape[0] > 4 or arr.shape[0] == arr.shape[1]):
            return 2, (arr.shape[0], arr.shape[1])
        has_slice = False
        for key in labels:
            entry = labels[key]
            roi_seq = [entry] if isinstance(entry, roi_module.Roi) else entry
            for r in roi_seq:
                if isinstance(r, roi_module.Roi) and r.slice > 0:
                    has_slice = True
                    break
            if has_slice:
                break
        if has_slice:
            return 3, arr.shape
        return 2, (arr.shape[1], arr.shape[2])
    raise ValueError(f"Unsupported image shape for pixel classification: {arr.shape}")


def _resolve_class_names(
    classes: tuple[int, ...],
    default_names: tuple[str, ...],
    class_names: Sequence[str] | Mapping[int, str] | None,
) -> tuple[str, ...]:
    """Normalize `class_names` into a tuple aligned with `classes`."""
    if class_names is None:
        return default_names
    if isinstance(class_names, Mapping):
        return tuple(
            str(class_names[c]) if c in class_names else default_names[idx]
            for idx, c in enumerate(classes)
        )
    names_list = [str(n) for n in class_names]
    if len(names_list) != len(classes):
        raise ValueError(
            f"class_names length ({len(names_list)}) must match number of classes ({len(classes)})"
        )
    return tuple(names_list)


def _prepare_pixel_labels(
    labels: ImagePlus | np.ndarray | Mapping[str | int, Any],
    spatial_shape: tuple[int, ...],
    class_names: Sequence[str] | Mapping[int, str] | None,
) -> tuple[np.ndarray, tuple[int, ...], tuple[str, ...]]:
    """Convert an integer label map or `Roi` mapping into `(label_arr, classes, class_names)`."""
    if isinstance(labels, Mapping):
        if len(labels) < 2:
            raise ValueError("At least 2 labeled classes are required for training")
        lbl_arr = np.zeros(spatial_shape, dtype=np.int32)
        raw_keys = list(labels)
        all_int = all(
            isinstance(k, (int, np.integer)) and not isinstance(k, bool) for k in raw_keys
        )
        assigned_ids: list[int] = []
        default_names: list[str] = []

        if all_int:
            ordered_keys = sorted(raw_keys, key=int)
            for k in ordered_keys:
                cid = int(k)
                if cid <= 0:
                    raise ValueError(f"Class IDs must be positive integers >= 1; got {cid}")
                assigned_ids.append(cid)
                default_names.append(f"class_{cid}")
            key_to_cid = {k: int(k) for k in ordered_keys}
        else:
            ordered_keys = raw_keys
            for idx, k in enumerate(ordered_keys):
                cid = idx + 1
                assigned_ids.append(cid)
                default_names.append(str(k))
            key_to_cid = {k: idx + 1 for idx, k in enumerate(ordered_keys)}

        for k in ordered_keys:
            cid = key_to_cid[k]
            entry = labels[k]
            roi_seq = [entry] if isinstance(entry, roi_module.Roi) else list(entry)
            for r in roi_seq:
                if not isinstance(r, roi_module.Roi):
                    raise TypeError(f"Expected Roi instances in label mapping; got {type(r).__name__}")
                if len(spatial_shape) == 2:
                    h, w = spatial_shape
                    mask = _rasterize_roi_2d(r, h, w)
                    lbl_arr[mask] = cid
                else:
                    z_dim, h, w = spatial_shape
                    mask = _rasterize_roi_2d(r, h, w)
                    if r.slice > 0:
                        z_idx = int(r.slice) - 1
                        if 0 <= z_idx < z_dim:
                            lbl_arr[z_idx][mask] = cid
                    else:
                        for z_idx in range(z_dim):
                            lbl_arr[z_idx][mask] = cid

        present = [cid for cid in assigned_ids if np.any(lbl_arr == cid)]
        if len(present) < 2:
            raise ValueError("At least 2 classes must have non-empty ROI scribbles inside image bounds")
        kept_names = tuple(default_names[assigned_ids.index(cid)] for cid in present)
        classes = tuple(present)
        resolved = _resolve_class_names(classes, kept_names, class_names)
        return lbl_arr, classes, resolved

    if isinstance(labels, ImagePlus):
        if len(spatial_shape) == 3:
            raw_lbl = np.stack(
                [np.asarray(labels.plane(c=1, z=z + 1)) for z in range(labels.n_slices)],
                axis=0,
            )
        else:
            raw_lbl = np.asarray(labels.plane())
    else:
        raw_lbl = np.asarray(labels)

    if raw_lbl.shape != spatial_shape:
        raise ValueError(
            f"labels shape {raw_lbl.shape} does not match image spatial shape {spatial_shape}"
        )
    if np.issubdtype(raw_lbl.dtype, np.integer) or np.issubdtype(raw_lbl.dtype, np.bool_):
        lbl_arr = raw_lbl.astype(np.int32)
    else:
        lbl_arr = np.rint(raw_lbl).astype(np.int32)
    if np.any(lbl_arr < 0):
        raise ValueError("labels must contain non-negative integers (0 = unlabeled)")

    unique_pos = [int(c) for c in np.unique(lbl_arr) if c > 0]
    if len(unique_pos) < 2:
        raise ValueError("At least 2 positive labeled classes (> 0) are required for training")
    classes = tuple(unique_pos)
    default_tuple = tuple(f"class_{c}" for c in classes)
    resolved = _resolve_class_names(classes, default_tuple, class_names)
    return lbl_arr, classes, resolved


# ---------------------------------------------------------------------------
# Public pixel classification API
# ---------------------------------------------------------------------------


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
) -> PixelClassifierModel:
    """Train a Random Forest pixel classifier from sparse 2D/3D scribbles or `Roi`s."""
    n_trees_v = _validate_positive_int(n_trees, "n_trees", minimum=1)
    max_depth_v = _validate_positive_int(max_depth, "max_depth", minimum=1)
    min_leaf_v = _validate_positive_int(min_samples_leaf, "min_samples_leaf", minimum=1)
    seed_v = _validate_positive_int(seed, "seed", minimum=0)
    if max_samples_per_class is not None:
        max_spc_v: int | None = _validate_positive_int(
            max_samples_per_class, "max_samples_per_class", minimum=1
        )
    else:
        max_spc_v = None

    sigma_tuple = _validate_sigmas(sigmas)
    feat_tuple = _validate_features(features)
    ndim, spatial_shape = _infer_pixel_ndim(image, labels)
    lbl_arr, classes, resolved_names = _prepare_pixel_labels(
        labels, spatial_shape, class_names
    )

    if ndim == 2:
        feat_stack, feat_names = extract_pixel_features_2d(
            image, sigmas=sigma_tuple, features=feat_tuple
        )
    else:
        feat_stack, feat_names = extract_pixel_features_3d(
            image, sigmas=sigma_tuple, features=feat_tuple
        )

    n_features = feat_stack.shape[0]
    flat_feats = feat_stack.reshape(n_features, -1)
    flat_lbl = lbl_arr.ravel()

    rng = np.random.default_rng(seed_v)
    sample_indices_parts: list[np.ndarray] = []
    sample_y_parts: list[np.ndarray] = []

    for c_idx, cid in enumerate(classes):
        cls_pos = np.flatnonzero(flat_lbl == cid)
        if max_spc_v is not None and cls_pos.shape[0] > max_spc_v:
            chosen = rng.choice(cls_pos, size=max_spc_v, replace=False)
            cls_pos = np.sort(chosen)
        sample_indices_parts.append(cls_pos)
        sample_y_parts.append(np.full(cls_pos.shape[0], c_idx, dtype=np.int32))

    all_pos = np.concatenate(sample_indices_parts)
    y_train = np.concatenate(sample_y_parts)
    x_train = np.ascontiguousarray(flat_feats[:, all_pos].T, dtype=np.float64)

    trees, metrics = _train_random_forest(
        x_train,
        y_train,
        len(classes),
        feat_names,
        n_trees=n_trees_v,
        max_depth=max_depth_v,
        min_samples_leaf=min_leaf_v,
        seed=seed_v,
    )

    return PixelClassifierModel(
        trees=trees,
        classes=classes,
        class_names=resolved_names,
        feature_names=feat_names,
        sigmas=sigma_tuple,
        features=feat_tuple,
        ndim=ndim,
        metrics=metrics,
        seed=seed_v,
    )


def predict_pixel_probabilities(
    model: PixelClassifierModel,
    image: ImagePlus | np.ndarray,
    *,
    batch_rows: int | None = None,
) -> np.ndarray:
    """Predict per-pixel class probabilities `(K, H, W)` or `(K, Z, H, W)` (`float32`)."""
    if not isinstance(model, PixelClassifierModel):
        raise TypeError("model must be a PixelClassifierModel")
    if batch_rows is not None:
        batch_rows_v = _validate_positive_int(batch_rows, "batch_rows", minimum=1)
    else:
        batch_rows_v = None

    spatial_shape: tuple[int, ...]
    if model.ndim == 2:
        feat_stack, feat_names = extract_pixel_features_2d(
            image, sigmas=model.sigmas, features=model.features
        )
        spatial_shape = (feat_stack.shape[1], feat_stack.shape[2])
    elif model.ndim == 3:
        feat_stack, feat_names = extract_pixel_features_3d(
            image, sigmas=model.sigmas, features=model.features
        )
        spatial_shape = (feat_stack.shape[1], feat_stack.shape[2], feat_stack.shape[3])
    else:
        raise ValueError(f"Unsupported model ndim: {model.ndim}")

    if feat_names != model.feature_names:
        raise ValueError(
            f"Image feature layout {feat_names} does not match model {model.feature_names}"
        )

    n_features = feat_stack.shape[0]
    n_classes = len(model.classes)
    f_rows = np.ascontiguousarray(feat_stack.reshape(n_features, -1))
    n_pixels = f_rows.shape[1]
    width = spatial_shape[-1]

    if batch_rows_v is None:
        probs_flat = _evaluate_forest(model.trees, f_rows)
    else:
        chunk_size = max(1, batch_rows_v * width)
        probs_flat = np.empty((n_pixels, n_classes), dtype=np.float32)
        for start in range(0, n_pixels, chunk_size):
            end = min(n_pixels, start + chunk_size)
            probs_flat[start:end] = _evaluate_forest(model.trees, f_rows[:, start:end])

    out = probs_flat.T.reshape((n_classes, *spatial_shape))
    return np.ascontiguousarray(out, dtype=np.float32)


def predict_pixel_labels(
    model: PixelClassifierModel,
    image: ImagePlus | np.ndarray,
    *,
    min_confidence: float = 0.0,
) -> np.ndarray:
    """Predict argmax pixel label map (`int32`), masking predictions below `min_confidence` to `0`."""
    if isinstance(min_confidence, bool) or not isinstance(min_confidence, (int, float, np.number)):
        raise ValueError(f"min_confidence must be a float in [0, 1]; got {min_confidence!r}")
    conf = float(min_confidence)
    if not math.isfinite(conf) or conf < 0.0 or conf > 1.0:
        raise ValueError(f"min_confidence must be in [0.0, 1.0]; got {min_confidence!r}")

    probs = predict_pixel_probabilities(model, image)
    best_idx = np.argmax(probs, axis=0)
    classes_arr = np.asarray(model.classes, dtype=np.int32)
    labels_out = classes_arr[best_idx]
    if conf > 0.0:
        max_prob = np.max(probs, axis=0)
        labels_out = np.where(max_prob < conf, np.int32(0), labels_out)
    return np.ascontiguousarray(labels_out, dtype=np.int32)


# ---------------------------------------------------------------------------
# Object classification API (`ResultsTable` or sequence of row dicts)
# ---------------------------------------------------------------------------


def _is_numeric_scalar(val: Any) -> bool:
    """Check whether `val` is a numeric scalar (excluding booleans)."""
    return isinstance(val, (int, float, np.number)) and not isinstance(val, bool)


def _extract_object_matrix(
    table_or_rows: ResultsTable | Sequence[Mapping[str, Any]],
    feature_columns: Sequence[str] | None,
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Extract `(N, F)` float64 feature matrix and column names from a table or row sequence."""
    if isinstance(table_or_rows, ResultsTable):
        n_rows = table_or_rows.get_counter()
        headings = table_or_rows.get_headings()
        if feature_columns is None:
            selected_cols: list[str] = []
            col_arrays: list[np.ndarray] = []
            for heading in headings:
                if not table_or_rows.column_exists(heading):
                    continue
                vals = table_or_rows.get_column(heading)
                if vals is None:
                    continue
                arr = np.asarray(vals, dtype=np.float64)
                if arr.shape[0] != n_rows or n_rows == 0:
                    continue
                if np.all(~np.isfinite(arr)):
                    continue
                selected_cols.append(heading)
                col_arrays.append(np.where(np.isfinite(arr), arr, 0.0))
            if not selected_cols and n_rows > 0:
                raise ValueError("ResultsTable contains no numeric feature columns")
            if n_rows == 0:
                return np.empty((0, len(selected_cols)), dtype=np.float64), tuple(selected_cols)
            return np.column_stack(col_arrays), tuple(selected_cols)

        req_cols = [str(c) for c in feature_columns]
        if not req_cols:
            raise ValueError("feature_columns must not be empty")
        if n_rows == 0:
            return np.empty((0, len(req_cols)), dtype=np.float64), tuple(req_cols)
        col_arrays = []
        for col_name in req_cols:
            if not table_or_rows.column_exists(col_name):
                raise ValueError(f"Column {col_name!r} not found in ResultsTable")
            vals = table_or_rows.get_column(col_name)
            arr = np.asarray(vals, dtype=np.float64)
            col_arrays.append(np.where(np.isfinite(arr), arr, 0.0))
        return np.column_stack(col_arrays), tuple(req_cols)

    rows = list(table_or_rows)
    n_rows = len(rows)
    if feature_columns is None:
        if n_rows == 0:
            return np.empty((0, 0), dtype=np.float64), ()
        candidate_cols: list[str] = []
        seen_cols: dict[str, bool] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                raise TypeError(f"Expected row mapping; got {type(row).__name__}")
            for col_name in row:
                if col_name not in seen_cols:
                    seen_cols[col_name] = True
                    candidate_cols.append(str(col_name))
        selected_cols = []
        for col_name in candidate_cols:
            all_num = True
            has_finite = False
            for row in rows:
                if col_name not in row:
                    continue
                cell = row[col_name]
                if cell is None:
                    continue
                if not _is_numeric_scalar(cell):
                    all_num = False
                    break
                if math.isfinite(float(cell)):
                    has_finite = True
            if all_num and has_finite:
                selected_cols.append(col_name)
        if not selected_cols:
            raise ValueError("Row sequence contains no numeric feature columns")
    else:
        selected_cols = [str(c) for c in feature_columns]
        if not selected_cols:
            raise ValueError("feature_columns must not be empty")

    if n_rows == 0:
        return np.empty((0, len(selected_cols)), dtype=np.float64), tuple(selected_cols)

    mat = np.zeros((n_rows, len(selected_cols)), dtype=np.float64)
    for r_idx, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise TypeError(f"Expected row mapping; got {type(row).__name__}")
        for c_idx, col_name in enumerate(selected_cols):
            if col_name not in row:
                if feature_columns is not None:
                    raise ValueError(f"Missing feature column {col_name!r} at row {r_idx}")
                mat[r_idx, c_idx] = 0.0
            else:
                cell = row[col_name]
                if cell is None:
                    mat[r_idx, c_idx] = 0.0
                elif _is_numeric_scalar(cell):
                    fv = float(cell)
                    mat[r_idx, c_idx] = fv if math.isfinite(fv) else 0.0
                else:
                    raise ValueError(
                        f"Non-numeric value {cell!r} in feature column {col_name!r} at row {r_idx}"
                    )
    return mat, tuple(selected_cols)


def train_object_classifier(
    table_or_rows: ResultsTable | Sequence[Mapping[str, Any]],
    labels: Sequence[Any] | np.ndarray,
    *,
    feature_columns: Sequence[str] | None = None,
    n_trees: int = 30,
    max_depth: int = 6,
    min_samples_leaf: int = 2,
    seed: int = 42,
) -> ObjectClassifierModel:
    """Train a Random Forest object classifier from a `ResultsTable` or sequence of dicts."""
    n_trees_v = _validate_positive_int(n_trees, "n_trees", minimum=1)
    max_depth_v = _validate_positive_int(max_depth, "max_depth", minimum=1)
    min_leaf_v = _validate_positive_int(min_samples_leaf, "min_samples_leaf", minimum=1)
    seed_v = _validate_positive_int(seed, "seed", minimum=0)

    x_mat, feat_names = _extract_object_matrix(table_or_rows, feature_columns)
    n_rows = x_mat.shape[0]
    if n_rows == 0 or len(feat_names) == 0:
        raise ValueError("Cannot train object classifier on empty table or zero feature columns")

    raw_labels = list(labels)
    if len(raw_labels) != n_rows:
        raise ValueError(
            f"labels length ({len(raw_labels)}) does not match row count ({n_rows})"
        )

    norm_labels: list[Any] = []
    for lbl in raw_labels:
        if isinstance(lbl, np.integer):
            norm_labels.append(int(lbl))
        elif isinstance(lbl, np.floating):
            norm_labels.append(float(lbl))
        elif isinstance(lbl, np.bool_):
            norm_labels.append(bool(lbl))
        else:
            norm_labels.append(lbl)

    unique_map: dict[Any, int] = {}
    unique_classes: list[Any] = []
    for lbl in norm_labels:
        if lbl not in unique_map:
            unique_map[lbl] = len(unique_classes)
            unique_classes.append(lbl)

    try:
        sorted_classes = tuple(sorted(unique_classes))
    except TypeError:
        sorted_classes = tuple(unique_classes)

    if len(sorted_classes) < 2:
        raise ValueError("At least 2 distinct object classes are required for training")

    class_to_idx = {cls_val: idx for idx, cls_val in enumerate(sorted_classes)}
    y_idx = np.array([class_to_idx[lbl] for lbl in norm_labels], dtype=np.int32)

    trees, metrics = _train_random_forest(
        x_mat,
        y_idx,
        len(sorted_classes),
        feat_names,
        n_trees=n_trees_v,
        max_depth=max_depth_v,
        min_samples_leaf=min_leaf_v,
        seed=seed_v,
    )

    return ObjectClassifierModel(
        trees=trees,
        classes=sorted_classes,
        feature_names=feat_names,
        metrics=metrics,
        seed=seed_v,
    )


def predict_object_classes(
    model: ObjectClassifierModel,
    table_or_rows: ResultsTable | Sequence[Mapping[str, Any]],
    *,
    return_probabilities: bool = False,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Predict object class labels (and optional probabilities) on tabular measurements."""
    if not isinstance(model, ObjectClassifierModel):
        raise TypeError("model must be an ObjectClassifierModel")
    x_mat, _ = _extract_object_matrix(table_or_rows, model.feature_names)
    n_classes = len(model.classes)
    if x_mat.shape[0] == 0:
        empty_preds = np.array([], dtype=np.asarray(list(model.classes)).dtype)
        if return_probabilities:
            return empty_preds, np.empty((0, n_classes), dtype=np.float32)
        return empty_preds

    probs = _evaluate_forest(model.trees, np.ascontiguousarray(x_mat.T))
    pred_indices = np.argmax(probs, axis=1)
    classes_arr = np.asarray(list(model.classes))
    preds = classes_arr[pred_indices]
    if return_probabilities:
        return preds, probs
    return preds


# ---------------------------------------------------------------------------
# Pickle-free JSON serialization
# ---------------------------------------------------------------------------


def _metrics_to_dict(metrics: ClassificationMetrics | None) -> dict[str, Any] | None:
    """Convert `ClassificationMetrics` to a JSON-compatible dictionary."""
    if metrics is None:
        return None
    return {
        "accuracy": float(metrics.accuracy),
        "oob_accuracy": None if metrics.oob_accuracy is None else float(metrics.oob_accuracy),
        "macro_f1": float(metrics.macro_f1),
        "mean_iou": float(metrics.mean_iou),
        "confusion_matrix": [[int(v) for v in row] for row in metrics.confusion_matrix.tolist()],
        "feature_importances": {
            str(k): float(metrics.feature_importances[k]) for k in metrics.feature_importances
        },
    }


def _metrics_from_dict(payload: dict[str, Any] | None) -> ClassificationMetrics | None:
    """Reconstruct `ClassificationMetrics` from a decoded JSON dictionary."""
    if payload is None:
        return None
    raw_imp = payload["feature_importances"]
    return ClassificationMetrics(
        accuracy=float(payload["accuracy"]),
        oob_accuracy=None if payload["oob_accuracy"] is None else float(payload["oob_accuracy"]),
        macro_f1=float(payload["macro_f1"]),
        mean_iou=float(payload["mean_iou"]),
        confusion_matrix=np.asarray(payload["confusion_matrix"], dtype=np.int64),
        feature_importances={str(k): float(raw_imp[k]) for k in raw_imp},
    )


def _normalize_tree_payload(tree: dict[str, Any]) -> dict[str, Any]:
    """Ensure every scalar in a tree dict is a native JSON-safe int or float."""
    return {
        "feature": [int(v) for v in tree["feature"]],
        "threshold": [float(v) for v in tree["threshold"]],
        "left": [int(v) for v in tree["left"]],
        "right": [int(v) for v in tree["right"]],
        "probs": [[float(p) for p in row] for row in tree["probs"]],
    }


def classifier_to_json(
    model: PixelClassifierModel | ObjectClassifierModel,
    path: str | Path | None = None,
) -> str:
    """Serialize a `PixelClassifierModel` or `ObjectClassifierModel` to clean JSON text."""
    if isinstance(model, PixelClassifierModel):
        payload: dict[str, Any] = {
            "model_type": "pixel",
            "version": 1,
            "trees": [_normalize_tree_payload(t) for t in model.trees],
            "classes": [int(c) for c in model.classes],
            "class_names": [str(n) for n in model.class_names],
            "feature_names": [str(n) for n in model.feature_names],
            "sigmas": [float(s) for s in model.sigmas],
            "features": [str(f) for f in model.features],
            "ndim": int(model.ndim),
            "metrics": _metrics_to_dict(model.metrics),
            "seed": int(model.seed),
        }
    elif isinstance(model, ObjectClassifierModel):
        payload = {
            "model_type": "object",
            "version": 1,
            "trees": [_normalize_tree_payload(t) for t in model.trees],
            "classes": list(model.classes),
            "feature_names": [str(n) for n in model.feature_names],
            "metrics": _metrics_to_dict(model.metrics),
            "seed": int(model.seed),
        }
    else:
        raise TypeError(
            "model must be a PixelClassifierModel or ObjectClassifierModel; "
            f"got {type(model).__name__}"
        )

    text = json.dumps(payload, indent=2)
    if path is not None:
        Path(path).write_text(text, encoding="utf-8", newline="\n")
    return text


def classifier_from_json(
    source: str | Path,
) -> PixelClassifierModel | ObjectClassifierModel:
    """Deserialize a `PixelClassifierModel` or `ObjectClassifierModel` from JSON text or a path."""
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8")
    elif isinstance(source, str):
        stripped = source.lstrip()
        if stripped.startswith(("{", "[")):
            text = source
        else:
            candidate = Path(source)
            if candidate.is_file():
                text = candidate.read_text(encoding="utf-8")
            elif "\n" not in source and (
                source.lower().endswith(".json") or "/" in source or "\\" in source
            ):
                raise FileNotFoundError(f"Classifier JSON file not found: {source}")
            else:
                text = source
    else:
        raise TypeError(f"source must be JSON text or a file path; got {type(source).__name__}")

    payload = json.loads(text)
    if not isinstance(payload, Mapping) or "model_type" not in payload:
        raise ValueError("Invalid classifier JSON payload: missing 'model_type'")

    model_type = payload["model_type"]
    try:
        trees = [_normalize_tree_payload(t) for t in payload["trees"]]
        metrics = _metrics_from_dict(payload["metrics"] if "metrics" in payload else None)

        if model_type == "pixel":
            return PixelClassifierModel(
                trees=trees,
                classes=tuple(int(c) for c in payload["classes"]),
                class_names=tuple(str(n) for n in payload["class_names"]),
                feature_names=tuple(str(n) for n in payload["feature_names"]),
                sigmas=tuple(float(s) for s in payload["sigmas"]),
                features=tuple(str(f) for f in payload["features"]),
                ndim=int(payload["ndim"]),
                metrics=metrics,
                seed=int(payload["seed"]),
            )
        if model_type == "object":
            return ObjectClassifierModel(
                trees=trees,
                classes=tuple(payload["classes"]),
                feature_names=tuple(str(n) for n in payload["feature_names"]),
                metrics=metrics,
                seed=int(payload["seed"]),
            )
    except KeyError as exc:
        raise ValueError(
            f"Invalid classifier JSON payload: missing required field {exc.args[0]!r}"
        ) from exc
    raise ValueError(f"Unsupported classifier model_type: {model_type!r}")
