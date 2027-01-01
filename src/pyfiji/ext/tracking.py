"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D/3D spot detection and particle tracking.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `Spot` and `Track` dataclasses with TrackMate-compatible spot and trajectory metrics.
  * `detect_spots`: 2D, 2D+T, 3D, 3D+T, and `ImagePlus` spot detection via separable 1D
    Laplacian-of-Gaussian (LoG) or Difference-of-Gaussians (DoG) filtering, 3x3 / 3x3x3
    non-maximum suppression with `min_separation` filtering, and 1D-per-axis quadratic
    sub-pixel localization clamped to `[-0.5, +0.5]`.
  * `link_tracks`: optimal rectangular Linear Assignment Problem (Hungarian / Jonker-Volgenant
    O(N^3) solver with birth/death dummy padding and `max_distance^2` gating) for
    frame-to-frame linking and segment end-to-start gap closing up to `max_gap_frames`.
  * `track_spots`: end-to-end convenience wrapper combining `detect_spots` and `link_tracks`.
  * `compute_msd`: ensemble/time-averaged mean squared displacement curve `(lags, msd_values)`.
  * `tracks_to_results_table`, `export_tracks_csv`, and `export_trackmate_xml`.
"""
from __future__ import annotations

import csv
import importlib
import itertools
import math
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_luminance as _rgb_plane_to_gray
from pyfiji.ij1 import roi as roi_mod
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi

__all__ = [
    "Spot",
    "Track",
    "classify_track_motion",
    "compute_msd",
    "detect_spots",
    "export_trackmate_xml",
    "export_tracks_csv",
    "fit_msd",
    "import_trackmate_xml",
    "link_tracks",
    "render_tracks_rgb",
    "track_spots",
    "tracks_to_results_table",
    "tracks_to_rois",
]

_VALID_METHODS = ("log", "dog")


@dataclass
class Spot:
    """Detected particle/spot at a specific frame and 2D/3D coordinate."""

    id: int
    frame: int
    y: float
    x: float
    z: float = 0.0
    radius: float = 1.0
    intensity: float = 0.0
    quality: float = 0.0


@dataclass
class Track:
    """Linked trajectory of spots across frames with summary kinematics."""

    id: int
    spots: list[Spot]
    duration: int
    displacement: float
    total_distance: float
    mean_speed: float
    max_speed: float
    confinement_ratio: float
    msd: tuple[np.ndarray, np.ndarray] | None = None
    parent_ids: tuple[int, ...] = ()
    child_ids: tuple[int, ...] = ()
    splits: tuple[tuple[int, int, int], ...] = ()
    merges: tuple[tuple[int, int, int], ...] = ()


# ---------------------------------------------------------------------------
# Pure-NumPy separable filtering & sub-pixel localization
# ---------------------------------------------------------------------------


def _gaussian_kernel_1d(sigma: float, *, truncate: float = 4.0) -> np.ndarray:
    """Return a normalized 1D Gaussian kernel of length `2*half + 1`."""
    half = max(1, int(math.ceil(truncate * float(sigma))))
    u = np.arange(-half, half + 1, dtype=np.float64)
    k = np.exp(-0.5 * (u / float(sigma)) ** 2)
    s = float(np.sum(k))
    if s > 0.0:
        k /= s
    return k


def _gaussian_second_deriv_kernel_1d(sigma: float, *, truncate: float = 4.0) -> np.ndarray:
    """Return a zero-sum 1D second-derivative-of-Gaussian kernel."""
    half = max(1, int(math.ceil(truncate * float(sigma))))
    u = np.arange(-half, half + 1, dtype=np.float64)
    s2 = float(sigma) ** 2
    g = np.exp(-0.5 * (u ** 2) / s2)
    g_sum = float(np.sum(g))
    if g_sum > 0.0:
        g /= g_sum
    g2 = ((u ** 2 - s2) / (s2 * s2)) * g
    g2 -= float(np.mean(g2))
    return g2


def _convolve1d_axis(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """Convolve `arr` along `axis` with 1D `kernel` using edge replication."""
    r = len(kernel) // 2
    if r == 0:
        return arr * float(kernel[0])
    pad_width = [(0, 0)] * arr.ndim
    pad_width[axis] = (r, r)
    padded = np.pad(arr, pad_width, mode="edge")
    out = np.zeros(arr.shape, dtype=np.float64)
    n = arr.shape[axis]
    sl = [slice(None)] * arr.ndim
    for k_idx, w in enumerate(kernel):
        w_f = float(w)
        if w_f == 0.0:
            continue
        sl[axis] = slice(k_idx, k_idx + n)
        out += w_f * padded[tuple(sl)]
    return out


def _gaussian_filter(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Apply separable isotropic Gaussian smoothing over all axes of `arr`."""
    k = _gaussian_kernel_1d(sigma)
    out = np.asarray(arr, dtype=np.float64)
    for axis in range(out.ndim):
        if out.shape[axis] > 1:
            out = _convolve1d_axis(out, k, axis)
    return out


def _gaussian_filter_aniso(arr: np.ndarray, sigmas: tuple[float, ...]) -> np.ndarray:
    """Apply separable anisotropic Gaussian smoothing with per-axis `sigmas`."""
    out = np.asarray(arr, dtype=np.float64)
    for axis, s in enumerate(sigmas):
        if out.shape[axis] > 1:
            out = _convolve1d_axis(out, _gaussian_kernel_1d(s), axis)
    return out


def _log_response(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Compute scale-normalized `-sigma^2 * nabla^2 (G_sigma * arr)` (bright peaks > 0)."""
    g = _gaussian_kernel_1d(sigma)
    g2 = _gaussian_second_deriv_kernel_1d(sigma)
    ndim = arr.ndim

    if ndim == 2:
        gx = _convolve1d_axis(arr, g, axis=1) if arr.shape[1] > 1 else arr
        ry = _convolve1d_axis(gx, g2, axis=0) if arr.shape[0] > 1 else np.zeros_like(arr)

        gy = _convolve1d_axis(arr, g, axis=0) if arr.shape[0] > 1 else arr
        rx = _convolve1d_axis(gy, g2, axis=1) if arr.shape[1] > 1 else np.zeros_like(arr)

        lap = ry + rx
    elif ndim == 3:
        gx = _convolve1d_axis(arr, g, axis=2) if arr.shape[2] > 1 else arr
        gyx = _convolve1d_axis(gx, g, axis=1) if arr.shape[1] > 1 else gx
        rz = _convolve1d_axis(gyx, g2, axis=0) if arr.shape[0] > 1 else np.zeros_like(arr)

        g2y_gx = _convolve1d_axis(gx, g2, axis=1) if arr.shape[1] > 1 else np.zeros_like(arr)
        ry = _convolve1d_axis(g2y_gx, g, axis=0) if arr.shape[0] > 1 else g2y_gx

        gy = _convolve1d_axis(arr, g, axis=1) if arr.shape[1] > 1 else arr
        gzy = _convolve1d_axis(gy, g, axis=0) if arr.shape[0] > 1 else gy
        rx = _convolve1d_axis(gzy, g2, axis=2) if arr.shape[2] > 1 else np.zeros_like(arr)

        lap = rz + ry + rx
    else:
        raise ValueError(f"Expected 2D or 3D spatial array, got ndim={ndim}")

    return -(float(sigma) ** 2) * lap


def _dog_response(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Compute Difference-of-Gaussians `G(sigma1) - G(sigma2)` with `sigma2 = 1.6 * sigma1`."""
    s1 = float(sigma)
    s2 = 1.6 * s1
    return _gaussian_filter(arr, s1) - _gaussian_filter(arr, s2)


def _log_response_aniso(arr: np.ndarray, sigmas: tuple[float, ...]) -> np.ndarray:
    """Compute scale-normalized anisotropic `-sum_a sigma_a^2 d^2/dx_a^2 (G_sigmas * arr)`."""
    g_kernels = [_gaussian_kernel_1d(s) for s in sigmas]
    g2_kernels = [_gaussian_second_deriv_kernel_1d(s) for s in sigmas]
    total = np.zeros(arr.shape, dtype=np.float64)
    for diff_ax in range(arr.ndim):
        if arr.shape[diff_ax] <= 1:
            continue
        cur = np.asarray(arr, dtype=np.float64)
        for ax in range(arr.ndim):
            if cur.shape[ax] <= 1:
                continue
            ker = g2_kernels[ax] if ax == diff_ax else g_kernels[ax]
            cur = _convolve1d_axis(cur, ker, ax)
        total += (float(sigmas[diff_ax]) ** 2) * cur
    return -total


def _dog_response_aniso(arr: np.ndarray, sigmas: tuple[float, ...]) -> np.ndarray:
    """Compute anisotropic Difference-of-Gaussians `G(sigmas) - G(1.6 * sigmas)`."""
    s2 = tuple(1.6 * float(s) for s in sigmas)
    return _gaussian_filter_aniso(arr, sigmas) - _gaussian_filter_aniso(arr, s2)


def _subpixel_quadratic_offset(
    resp: np.ndarray,
    idx: tuple[int, ...],
) -> tuple[float, ...]:
    """Refine peak coordinates per axis via 1D quadratic fit clamped to `[-0.5, +0.5]`."""
    deltas: list[float] = []
    for axis, c in enumerate(idx):
        size = resp.shape[axis]
        if c <= 0 or c >= size - 1:
            deltas.append(0.0)
            continue
        p_m = list(idx)
        p_p = list(idx)
        p_m[axis] = c - 1
        p_p[axis] = c + 1
        fm = float(resp[tuple(p_m)])
        f0 = float(resp[idx])
        fp = float(resp[tuple(p_p)])
        denom = 2.0 * (fm - 2.0 * f0 + fp)
        if denom == 0.0 or not math.isfinite(denom):
            deltas.append(0.0)
        else:
            d = (fm - fp) / denom
            if not math.isfinite(d):
                deltas.append(0.0)
            else:
                deltas.append(max(-0.5, min(0.5, d)))
    return tuple(deltas)


def _interpolate_intensity(arr: np.ndarray, coord: tuple[float, ...]) -> float:
    """Multilinear interpolation of `arr` at floating-point coordinate `coord`."""
    if arr.ndim == 2:
        y = max(0.0, min(float(arr.shape[0] - 1), coord[0]))
        x = max(0.0, min(float(arr.shape[1] - 1), coord[1]))
        y0 = int(math.floor(y))
        x0 = int(math.floor(x))
        y1 = min(y0 + 1, arr.shape[0] - 1)
        x1 = min(x0 + 1, arr.shape[1] - 1)
        wy = y - y0
        wx = x - x0
        v00 = float(arr[y0, x0])
        v01 = float(arr[y0, x1])
        v10 = float(arr[y1, x0])
        v11 = float(arr[y1, x1])
        return (
            (1.0 - wy) * ((1.0 - wx) * v00 + wx * v01)
            + wy * ((1.0 - wx) * v10 + wx * v11)
        )

    z = max(0.0, min(float(arr.shape[0] - 1), coord[0]))
    y = max(0.0, min(float(arr.shape[1] - 1), coord[1]))
    x = max(0.0, min(float(arr.shape[2] - 1), coord[2]))
    z0 = int(math.floor(z))
    y0 = int(math.floor(y))
    x0 = int(math.floor(x))
    z1 = min(z0 + 1, arr.shape[0] - 1)
    y1 = min(y0 + 1, arr.shape[1] - 1)
    x1 = min(x0 + 1, arr.shape[2] - 1)
    wz = z - z0
    wy = y - y0
    wx = x - x0
    val = 0.0
    for dz, fz in ((z0, 1.0 - wz), (z1, wz)):
        for dy, fy in ((y0, 1.0 - wy), (y1, wy)):
            for dx, fx in ((x0, 1.0 - wx), (x1, wx)):
                val += fz * fy * fx * float(arr[dz, dy, dx])
    return val


def _detect_frame_spots(
    arr: np.ndarray,
    *,
    frame: int,
    radius: float,
    threshold: float,
    method: str,
    subpixel: bool,
    min_sep: float,
    axis_spacing: tuple[float, ...] | None = None,
) -> list[tuple[float, float, float, float, float]]:
    """Detect spots in one 2D `(Y, X)` or 3D `(Z, Y, X)` float64 frame.

    Returns list of `(quality, z, y, x, intensity)`.
    """
    if arr.size == 0 or any(dim == 0 for dim in arr.shape):
        return []
    with np.errstate(invalid="ignore", over="ignore"):
        ptp = float(np.ptp(arr))
    if ptp == 0.0:
        return []

    is_unit = axis_spacing is None or all(s == 1.0 for s in axis_spacing)
    if is_unit:
        sigma = max(0.5, float(radius) / math.sqrt(float(arr.ndim)))
        with np.errstate(invalid="ignore", over="ignore"):
            if method == "log":
                resp = _log_response(arr, sigma)
            else:
                resp = _dog_response(arr, sigma)
    else:
        sigmas = tuple(
            max(0.5, (float(radius) / float(s)) / math.sqrt(float(arr.ndim)))
            for s in axis_spacing  # type: ignore[union-attr]
        )
        with np.errstate(invalid="ignore", over="ignore"):
            if method == "log":
                resp = _log_response_aniso(arr, sigmas)
            else:
                resp = _dog_response_aniso(arr, sigmas)

    max_resp = float(np.max(resp))
    if max_resp <= 0.0:
        return []

    if threshold > 0.0:
        thr_eff = float(threshold)
    else:
        thr_eff = 1e-10 * max(ptp, max_resp, 1e-30)

    if max_resp < thr_eff:
        return []

    padded = np.pad(resp, 1, mode="constant", constant_values=-np.inf)
    is_max = resp >= thr_eff
    for offsets in itertools.product((-1, 0, 1), repeat=resp.ndim):
        if all(o == 0 for o in offsets):
            continue
        slices = tuple(slice(1 + o, 1 + o + s) for o, s in zip(offsets, resp.shape, strict=False))
        is_max &= resp >= padded[slices]

    coords = np.argwhere(is_max)
    if len(coords) == 0:
        return []

    candidates: list[tuple[float, tuple[float, ...], tuple[int, ...]]] = []
    for raw_idx in coords:
        idx = tuple(int(v) for v in raw_idx)
        qual = float(resp[idx])
        if subpixel:
            deltas = _subpixel_quadratic_offset(resp, idx)
            refined = tuple(float(c) + d for c, d in zip(idx, deltas, strict=False))
        else:
            refined = tuple(float(c) for c in idx)
        candidates.append((qual, refined, idx))

    # Deterministic descending quality sort
    candidates.sort(key=lambda item: (-item[0], item[2]))

    kept_coords: list[tuple[float, ...]] = []
    results: list[tuple[float, float, float, float, float]] = []
    min_sep_sq = float(min_sep) ** 2
    sp_weights = axis_spacing if axis_spacing is not None else tuple(1.0 for _ in range(arr.ndim))
    use_grid = min_sep > 0.0 and len(candidates) > 64 and math.isfinite(min_sep)
    grid: dict[tuple[int, ...], list[tuple[float, ...]]] = {}
    ndim = arr.ndim
    if use_grid:
        origins = tuple(min(c[1][d] for c in candidates) for d in range(ndim))
        max_scaled = max(
            abs(float(sp_weights[d]) * (c[1][d] - origins[d]))
            for c in candidates
            for d in range(ndim)
        )
        # Pad cell size strictly above min_sep + ULP slack so two points with
        # exact scaled distance < min_sep can never hash more than 1 cell apart.
        cell_size = (
            float(min_sep) + 8.0 * math.ulp(max(max_scaled, float(min_sep)))
        ) * (1.0 + 1e-12)
    else:
        origins = tuple(0.0 for _ in range(ndim))
        cell_size = 1.0
    nbr_offsets_2d: tuple[tuple[int, int], ...] = (
        (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 0), (0, 1), (1, -1), (1, 0), (1, 1),
    )
    nbr_offsets_3d: tuple[tuple[int, int, int], ...] = tuple(
        (dz, dy, dx)
        for dz in (-1, 0, 1)
        for dy in (-1, 0, 1)
        for dx in (-1, 0, 1)
    )

    def _within_min_sep(p: tuple[float, ...], q: tuple[float, ...]) -> bool:
        # Only grid keys use scaled positions. Subtracting them can round an
        # exact separation down, so scale the pixel differences in both paths.
        return sum(
            (w * (a - b)) ** 2 for w, a, b in zip(sp_weights, p, q, strict=False)
        ) < min_sep_sq

    for qual, refined, _idx in candidates:
        if min_sep > 0.0 and kept_coords:
            too_close = False
            if use_grid:
                if ndim == 2:
                    wy, wx = float(sp_weights[0]), float(sp_weights[1])
                    cy = int(math.floor((wy * (refined[0] - origins[0])) / cell_size))
                    cx = int(math.floor((wx * (refined[1] - origins[1])) / cell_size))
                    for dy_o, dx_o in nbr_offsets_2d:
                        bucket = grid.get((cy + dy_o, cx + dx_o))
                        if bucket is None:
                            continue
                        for kc in bucket:
                            if _within_min_sep(refined, kc):
                                too_close = True
                                break
                        if too_close:
                            break
                else:
                    wz, wy, wx = float(sp_weights[0]), float(sp_weights[1]), float(sp_weights[2])
                    cz = int(math.floor((wz * (refined[0] - origins[0])) / cell_size))
                    cy = int(math.floor((wy * (refined[1] - origins[1])) / cell_size))
                    cx = int(math.floor((wx * (refined[2] - origins[2])) / cell_size))
                    for dz_o, dy_o, dx_o in nbr_offsets_3d:
                        bucket = grid.get((cz + dz_o, cy + dy_o, cx + dx_o))
                        if bucket is None:
                            continue
                        for kc in bucket:
                            if _within_min_sep(refined, kc):
                                too_close = True
                                break
                        if too_close:
                            break
            else:
                for kc in kept_coords:
                    if _within_min_sep(refined, kc):
                        too_close = True
                        break
            if too_close:
                continue

        kept_coords.append(refined)
        if use_grid:
            if ndim == 2:
                key_cell: tuple[int, ...] = (
                    int(math.floor((float(sp_weights[0]) * (refined[0] - origins[0])) / cell_size)),
                    int(math.floor((float(sp_weights[1]) * (refined[1] - origins[1])) / cell_size)),
                )
            else:
                key_cell = (
                    int(math.floor((float(sp_weights[0]) * (refined[0] - origins[0])) / cell_size)),
                    int(math.floor((float(sp_weights[1]) * (refined[1] - origins[1])) / cell_size)),
                    int(math.floor((float(sp_weights[2]) * (refined[2] - origins[2])) / cell_size)),
                )
            grid.setdefault(key_cell, []).append(refined)
        intensity = _interpolate_intensity(arr, refined)
        if arr.ndim == 2:
            y_val, x_val = refined
            z_val = 0.0
        else:
            z_val, y_val, x_val = refined
        results.append((qual, z_val, y_val, x_val, intensity))

    # Order within frame deterministically by spatial position (z, y, x)
    results.sort(key=lambda r: (r[1], r[2], r[3]))
    return results


def _validate_channel_1based(channel: int | None) -> int | None:
    if channel is None:
        return None
    if isinstance(channel, bool):
        raise ValueError(f"channel is 1-based (>= 1); got {channel!r}")
    ch = int(channel)
    if ch <= 0:
        raise ValueError(f"channel is 1-based (>= 1); got {channel!r}")
    return ch


def _resolve_voxel_spacing(
    image: np.ndarray | ImagePlus,
    *,
    use_calibration: bool,
    voxel_size: tuple[float, float, float] | None,
) -> tuple[float, float, float]:
    """Return `(sz, sy, sx)` voxel spacing (unit `(1.0, 1.0, 1.0)` when uncalibrated)."""
    if voxel_size is not None:
        raw_vs: Any = voxel_size
        if isinstance(raw_vs, (str, bytes)) or not isinstance(raw_vs, (tuple, list, np.ndarray)):
            raise ValueError(f"voxel_size must be a 3-tuple (sz, sy, sx); got {voxel_size!r}")
        vals = [float(v) for v in raw_vs]
        if len(vals) == 2:
            vals = [1.0, vals[0], vals[1]]
        elif len(vals) != 3:
            raise ValueError(f"voxel_size must have length 3 (sz, sy, sx); got {voxel_size!r}")
        for v in vals:
            if not math.isfinite(v) or v <= 0.0:
                raise ValueError(f"voxel_size entries must be finite and > 0; got {voxel_size!r}")
        return (vals[0], vals[1], vals[2])

    if use_calibration and isinstance(image, ImagePlus) and image.calibration is not None:
        from pyfiji.ext import volumes as _volumes

        cal = image.calibration
        (sz, sy, sx), _ = _volumes._spatial_calibration(
            cal, z_active=_volumes._has_spatial_z(image)
        )
        if (
            math.isfinite(sx)
            and sx > 0.0
            and math.isfinite(sy)
            and sy > 0.0
            and math.isfinite(sz)
            and sz > 0.0
        ):
            return (sz, sy, sx)

    return (1.0, 1.0, 1.0)


def _unpack_frames(
    image: np.ndarray | ImagePlus,
    *,
    is_3d: bool,
    channel: int | None = None,
) -> list[np.ndarray]:
    """Normalize NumPy `(Y,X)`, `(T,Y,X)`, `(Z,Y,X)`, `(T,Z,Y,X)` or `ImagePlus` to frame list."""
    ch_1 = _validate_channel_1based(channel)

    if isinstance(image, ImagePlus):
        n_frames = int(image.n_frames)
        n_slices = int(image.n_slices)
        n_channels = int(image.n_channels)
        c_use = 1 if ch_1 is None else ch_1
        if c_use > n_channels:
            raise ValueError(f"channel must be in 1..{n_channels}; got {c_use!r}")
        is_rgb = image.image_type == COLOR_RGB

        def _get_2d(t_idx: int, z_idx: int) -> np.ndarray:
            plane = image.plane(c=c_use, z=z_idx + 1, t=t_idx + 1)
            if is_rgb:
                return _rgb_plane_to_gray(plane)
            return np.asarray(plane, dtype=np.float64)

        if n_frames > 1 and n_slices > 1:
            return [
                np.stack([_get_2d(t, z) for z in range(n_slices)], axis=0)
                for t in range(n_frames)
            ]
        if n_frames > 1:
            return [_get_2d(t, 0) for t in range(n_frames)]
        if n_slices > 1:
            if is_3d:
                return [np.stack([_get_2d(0, z) for z in range(n_slices)], axis=0)]
            return [_get_2d(0, z) for z in range(n_slices)]
        return [_get_2d(0, 0)]

    if ch_1 is not None and ch_1 > 1:
        raise ValueError(
            f"channel={ch_1} out of range for single-channel NumPy array (pass ImagePlus for multi-channel)"
        )

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return [arr]
    if arr.ndim == 3:
        if is_3d:
            return [arr]
        return [arr[t] for t in range(arr.shape[0])]
    if arr.ndim == 4:
        if arr.shape[1] == 1 and not is_3d:
            return [arr[t, 0] for t in range(arr.shape[0])]
        return [arr[t] for t in range(arr.shape[0])]
    raise ValueError(
        f"Expected 2D (Y, X), 3D (T, Y, X) or (Z, Y, X), 4D (T, Z, Y, X), or ImagePlus; "
        f"got array with shape {arr.shape}"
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
) -> list[Spot]:
    """Detect bright 2D or 3D spots across a single image, volume, or time-lapse stack.

    Parameters
    ----------
    image:
        NumPy array of shape `(Y, X)`, `(T, Y, X)` (`is_3d=False`), `(Z, Y, X)`
        (`is_3d=True`), or `(T, Z, Y, X)`, or an `ImagePlus` instance.
    radius:
        Expected spot radius in pixels (or calibrated units when non-unit calibration is active).
    threshold:
        Minimum filter response (`quality`) for a spot to be retained (>= 0).
    method:
        Detection filter: `"log"` (Laplacian of Gaussian) or `"dog"` (Difference of Gaussians).
    subpixel:
        Whether to refine peak coordinates with clamped 1D-per-axis quadratic interpolation.
    min_separation:
        Minimum Euclidean separation between detected spots in the same frame. Defaults to
        `max(1.0, float(radius))` on unit calibration, or physical scale when calibrated.
    is_3d:
        Disambiguates 3D NumPy arrays `(Z, Y, X)` vs `(T, Y, X)` and single-frame Z-stacks
        in `ImagePlus`.
    channel:
        Optional 1-based channel index (`>= 1`) for `ImagePlus`. Defaults to `1` for
        `ImagePlus` and leaves 2D/3D `np.ndarray` inputs untouched when `None`.
    use_calibration:
        When `True` (default), reads `ImagePlus.calibration` for anisotropic `(sz, sy, sx)`
        LoG/DoG filter scales while preserving exact pixel behavior on unit calibration.
    voxel_size:
        Optional explicit `(sz, sy, sx)` spacing overriding `ImagePlus.calibration`.
    """
    r_val = float(radius)
    if not math.isfinite(r_val) or r_val <= 0.0:
        raise ValueError(f"radius must be finite and > 0; got {radius!r}")
    thr_val = float(threshold)
    if not math.isfinite(thr_val) or thr_val < 0.0:
        raise ValueError(f"threshold must be finite and >= 0; got {threshold!r}")
    method_norm = str(method).lower()
    if method_norm not in _VALID_METHODS:
        raise ValueError(f"method must be one of {_VALID_METHODS}; got {method!r}")

    sz, sy, sx = _resolve_voxel_spacing(
        image, use_calibration=bool(use_calibration), voxel_size=voxel_size
    )
    is_unit = (sz == 1.0 and sy == 1.0 and sx == 1.0)

    if min_separation is None:
        if is_unit:
            min_sep = max(1.0, r_val)
        else:
            min_sep = max(min(sx, sy), r_val)
    else:
        min_sep = float(min_separation)
        if not math.isfinite(min_sep) or min_sep < 0.0:
            raise ValueError(
                f"min_separation must be finite and >= 0; got {min_separation!r}"
            )

    frames = _unpack_frames(image, is_3d=bool(is_3d), channel=channel)
    spots: list[Spot] = []
    spot_id = 0
    for frame_idx, frame_arr in enumerate(frames):
        if is_unit:
            ax_sp: tuple[float, ...] | None = None
        elif frame_arr.ndim == 2:
            ax_sp = (sy, sx)
        else:
            ax_sp = (sz, sy, sx)
        frame_hits = _detect_frame_spots(
            frame_arr,
            frame=frame_idx,
            radius=r_val,
            threshold=thr_val,
            method=method_norm,
            subpixel=bool(subpixel),
            min_sep=min_sep,
            axis_spacing=ax_sp,
        )
        for qual, z_val, y_val, x_val, intensity in frame_hits:
            spots.append(
                Spot(
                    id=spot_id,
                    frame=frame_idx,
                    y=float(y_val),
                    x=float(x_val),
                    z=float(z_val),
                    radius=r_val,
                    intensity=float(intensity),
                    quality=float(qual),
                )
            )
            spot_id += 1
    return spots


# ---------------------------------------------------------------------------
# Optimal O(N^3) Linear Assignment Problem solver & track linking
# ---------------------------------------------------------------------------


def _scipy_linear_sum_assignment() -> Any | None:
    try:
        opt = importlib.import_module("scipy.optimize")
    except ImportError:
        return None
    return getattr(opt, "linear_sum_assignment", None)


def _scipy_ckdtree() -> Any | None:
    try:
        spatial = importlib.import_module("scipy.spatial")
    except ImportError:
        return None
    return getattr(spatial, "cKDTree", None)


def _hungarian_rectangular(cost: np.ndarray) -> np.ndarray:
    """Solve min-cost rectangular linear assignment (`n <= m`) via potentials (`O(n^2 m)`).

    Uses `scipy.optimize.linear_sum_assignment` when SciPy is installed, falling back to
    the exact pure-NumPy/Python potentials solver otherwise.

    Returns an integer array `assign` of length `n` mapping row `i -> column assign[i]`.
    """
    n, m = cost.shape
    if n == 0:
        return np.empty(0, dtype=np.intp)
    if n > m:
        raise ValueError(f"Expected n <= m for rectangular LAP, got shape {cost.shape}")

    lsa = _scipy_linear_sum_assignment()
    if lsa is not None and np.all(np.isfinite(cost)):
        row_ind, col_ind = lsa(cost)
        assign = np.full(n, -1, dtype=np.intp)
        assign[np.asarray(row_ind, dtype=np.intp)] = np.asarray(col_ind, dtype=np.intp)
        return assign

    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    cost_list = cost.tolist()

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [math.inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = math.inf
            j1 = 0
            row_costs = cost_list[i0 - 1]
            u_i0 = u[i0]
            for j in range(1, m + 1):
                if not used[j]:
                    cur = row_costs[j - 1] - u_i0 - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    assign = np.full(n, -1, dtype=np.intp)
    for j in range(1, m + 1):
        if p[j] > 0:
            assign[p[j] - 1] = j - 1
    return assign


def _spot_dist_sq(
    a: Spot,
    b: Spot,
    spacing: tuple[float, float, float] | None = None,
) -> float:
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    if spacing is not None:
        sz, sy, sx = spacing
        dx *= sx
        dy *= sy
        dz *= sz
    return dx * dx + dy * dy + dz * dz


def _solve_gated_lap_sparse(
    n: int,
    m: int,
    pairs: list[tuple[int, int, float]],
    dummy_cost: float,
) -> list[tuple[int, int]]:
    """Solve gated bipartite matching on sparse valid `(row, col, cost)` pairs via components."""
    if n == 0 or m == 0 or not pairs:
        return []

    forbidden = (n + 2) * dummy_cost + 1000.0
    if not (math.isfinite(forbidden) and math.isfinite(forbidden * float(n + 2))):
        raise ValueError("linking cost overflows float64; reduce max_distance or max_gap_distance")

    row_adj: dict[int, list[tuple[int, float]]] = {}
    col_adj: dict[int, list[int]] = {}
    for i, j, c_val in pairs:
        row_adj.setdefault(i, []).append((j, c_val))
        col_adj.setdefault(j, []).append(i)

    visited_r: set[int] = set()
    visited_c: set[int] = set()
    links: list[tuple[int, int]] = []

    for start_r in sorted(row_adj):
        if start_r in visited_r:
            continue
        comp_r: list[int] = []
        comp_c: list[int] = []
        stack_r = [start_r]
        visited_r.add(start_r)
        while stack_r:
            r = stack_r.pop()
            comp_r.append(r)
            for c, _ in row_adj[r]:
                if c not in visited_c:
                    visited_c.add(c)
                    comp_c.append(c)
                    for nr in col_adj[c]:
                        if nr not in visited_r:
                            visited_r.add(nr)
                            stack_r.append(nr)

        if len(comp_r) == 1 and len(comp_c) == 1:
            r0 = comp_r[0]
            c0, d2_0 = row_adj[r0][0]
            if d2_0 < dummy_cost:
                links.append((r0, c0))
            continue

        comp_r.sort()
        comp_c.sort()
        kr = len(comp_r)
        kc = len(comp_c)
        c_to_local = {c: idx for idx, c in enumerate(comp_c)}

        # Sparse shortest-augmenting-path (Dijkstra with Johnson potentials) for non-trivial
        # components with non-negative costs: O(kr * E log kr) instead of O(kr^2 * (kc + kr)).
        if kr >= 16 and dummy_cost >= 0.0:
            local_adj: list[list[tuple[int, float]]] = []
            all_nonneg = True
            for gr in comp_r:
                edges = [(c_to_local[gc], float(d2)) for gc, d2 in row_adj[gr]]
                if any(c_val < 0.0 for _, c_val in edges):
                    all_nonneg = False
                    break
                local_adj.append(edges)
            if all_nonneg:
                import heapq

                u_pot = [0.0] * kr
                v_pot = [0.0] * kc
                match_col = [-1] * kc
                row_match = [-1] * kr
                inf = float("inf")
                heappush = heapq.heappush
                heappop = heapq.heappop

                for r0 in range(kr):
                    dist_r = [inf] * kr
                    dist_c = [inf] * kc
                    prev_r = [-1] * kc
                    settled_r: list[int] = []
                    settled_c: list[int] = []
                    dist_r[r0] = 0.0
                    pq: list[tuple[float, int]] = [(0.0, r0)]
                    best_dist = inf
                    best_kind = 0  # 0=dummy, 1=real col
                    best_target = r0

                    while pq:
                        d, r = heappop(pq)
                        if d > dist_r[r]:
                            continue
                        if d >= best_dist:
                            break
                        settled_r.append(r)
                        ur = u_pot[r]
                        cand_dummy = d + (dummy_cost - ur)
                        if cand_dummy < best_dist:
                            best_dist = cand_dummy
                            best_kind = 0
                            best_target = r
                            if d >= best_dist:
                                break
                        for lc, c_val in local_adj[r]:
                            w_red = c_val - ur - v_pot[lc]
                            if w_red < 0.0:
                                w_red = 0.0
                            nd = d + w_red
                            if nd < dist_c[lc] and nd < best_dist:
                                if dist_c[lc] == inf:
                                    settled_c.append(lc)
                                dist_c[lc] = nd
                                prev_r[lc] = r
                                mr = match_col[lc]
                                if mr == -1:
                                    best_dist = nd
                                    best_kind = 1
                                    best_target = lc
                                elif nd < dist_r[mr]:
                                    dist_r[mr] = nd
                                    heappush(pq, (nd, mr))

                    for r in settled_r:
                        dr = dist_r[r]
                        if dr < best_dist:
                            u_pot[r] += best_dist - dr
                    for lc in settled_c:
                        dc = dist_c[lc]
                        if dc < best_dist:
                            v_pot[lc] -= best_dist - dc

                    if best_kind == 1:
                        cur_c = best_target
                        while cur_c != -1:
                            pr = prev_r[cur_c]
                            prev_c = row_match[pr]
                            match_col[cur_c] = pr
                            row_match[pr] = cur_c
                            cur_c = prev_c
                    else:
                        # Augmented via dummy edge at row `best_target`
                        cur_r = best_target
                        cur_c = row_match[cur_r]
                        row_match[cur_r] = -1
                        while cur_r != r0:
                            # `cur_r` was reached through its matched column `cur_c`
                            pr = prev_r[cur_c]
                            prev_c = row_match[pr]
                            match_col[cur_c] = pr
                            row_match[pr] = cur_c
                            cur_r = pr
                            cur_c = prev_c

                for lr, lc in enumerate(row_match):
                    if 0 <= lc < kc:
                        links.append((comp_r[lr], comp_c[lc]))
                continue

        local_forb = (kr + 2) * dummy_cost + 1000.0
        cost = np.full((kr, kc + kr), local_forb, dtype=np.float64)
        valid_local = np.zeros((kr, kc), dtype=bool)
        for lr, gr in enumerate(comp_r):
            cost[lr, kc + lr] = dummy_cost
            for gc, d2 in row_adj[gr]:
                lc = c_to_local[gc]
                cost[lr, lc] = d2
                valid_local[lr, lc] = True
        assign = _hungarian_rectangular(cost)
        for lr in range(kr):
            lc = int(assign[lr])
            if 0 <= lc < kc and bool(valid_local[lr, lc]):
                links.append((comp_r[lr], comp_c[lc]))

    links.sort()
    return links


def _solve_gated_lap(
    dist_sq: np.ndarray,
    gate_sq: np.ndarray | float,
    dummy_cost: float,
) -> list[tuple[int, int]]:
    """Solve gated bipartite matching minimizing sum of `dist_sq` over `dist_sq <= gate_sq`.

    Pads columns with `n` per-row birth/death dummy columns of cost `dummy_cost` so every
    row always has a valid match and edges exceeding `gate_sq` are never chosen.
    """
    n, m = dist_sq.shape
    if n == 0 or m == 0:
        return []

    valid = dist_sq <= gate_sq
    if not np.any(valid):
        return []

    forbidden = (n + 2) * dummy_cost + 1000.0
    if not (math.isfinite(forbidden) and math.isfinite(forbidden * float(n + 2))):
        raise ValueError("linking cost overflows float64; reduce max_distance or max_gap_distance")

    if n * m > 256:
        rows, cols = np.nonzero(valid)
        pairs = list(
            zip(
                rows.tolist(),
                cols.tolist(),
                dist_sq[rows, cols].tolist(),
                strict=True,
            )
        )
        return _solve_gated_lap_sparse(n, m, pairs, dummy_cost)

    cost = np.full((n, m + n), forbidden, dtype=np.float64)
    cost[:, :m] = np.where(valid, dist_sq, forbidden)
    for i in range(n):
        cost[i, m + i] = dummy_cost

    assign = _hungarian_rectangular(cost)
    links: list[tuple[int, int]] = []
    for i in range(n):
        j = int(assign[i])
        if 0 <= j < m and bool(valid[i, j]):
            links.append((i, j))
    return links


def _gated_pairs_from_coords(
    src_xyz: np.ndarray,
    dst_xyz: np.ndarray,
    max_dist: float,
    *,
    exclude: Callable[[int, int], bool] | None = None,
) -> list[tuple[int, int, float]] | None:
    """Find all `(i, j, dist_sq)` pairs with `dist <= max_dist` using `cKDTree` or spatial hashing.

    Returns `None` when the problem is small enough for dense evaluation or coordinates are
    non-finite/degenerate.
    """
    n = int(src_xyz.shape[0])
    m = int(dst_xyz.shape[0])
    if n == 0 or m == 0:
        return []
    if not (math.isfinite(max_dist) and max_dist >= 0.0):
        return None
    if not (np.all(np.isfinite(src_xyz)) and np.all(np.isfinite(dst_xyz))):
        return None

    max_d_sq = max_dist * max_dist
    ckdtree_cls = _scipy_ckdtree()
    if ckdtree_cls is not None and n * m > 256:
        tree_src = ckdtree_cls(src_xyz)
        tree_dst = ckdtree_cls(dst_xyz)
        nbr_lists = tree_src.query_ball_tree(tree_dst, r=max_dist)
        pairs: list[tuple[int, int, float]] = []
        for i, js in enumerate(nbr_lists):
            if not js:
                continue
            sx, sy, sz = float(src_xyz[i, 0]), float(src_xyz[i, 1]), float(src_xyz[i, 2])
            for j in js:
                j_int = int(j)
                if exclude is not None and exclude(i, j_int):
                    continue
                dx = sx - float(dst_xyz[j_int, 0])
                dy = sy - float(dst_xyz[j_int, 1])
                dz = sz - float(dst_xyz[j_int, 2])
                d2 = dx * dx + dy * dy + dz * dz
                if d2 <= max_d_sq:
                    pairs.append((i, j_int, d2))
        return pairs

    if n * m <= 4096 or max_dist <= 0.0:
        return None

    # Pure-NumPy O(N) spatial hash grid fallback for large frames without SciPy.
    inv_h = 1.0 / max_dist
    max_coord_cells = max(
        float(np.max(np.abs(dst_xyz))),
        float(np.max(np.abs(src_xyz))),
    ) * inv_h
    if not math.isfinite(max_coord_cells) or max_coord_cells > 1e15:
        return None
    z_active = bool(np.any(src_xyz[:, 2] != dst_xyz[0, 2]) or np.any(dst_xyz[:, 2] != dst_xyz[0, 2]))
    dst_cells = np.floor(dst_xyz * inv_h).astype(np.int64)
    src_cells = np.floor(src_xyz * inv_h).astype(np.int64)
    buckets: dict[tuple[int, int, int], list[int]] = {}
    for j in range(m):
        key = (int(dst_cells[j, 0]), int(dst_cells[j, 1]), int(dst_cells[j, 2]) if z_active else 0)
        buckets.setdefault(key, []).append(j)
    z_offsets = (-1, 0, 1) if z_active else (0,)
    pairs_grid: list[tuple[int, int, float]] = []
    for i in range(n):
        cx = int(src_cells[i, 0])
        cy = int(src_cells[i, 1])
        cz = int(src_cells[i, 2]) if z_active else 0
        sx, sy, sz = float(src_xyz[i, 0]), float(src_xyz[i, 1]), float(src_xyz[i, 2])
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                for oz in z_offsets:
                    cand = buckets.get((cx + ox, cy + oy, cz + oz))
                    if cand is None:
                        continue
                    for j in cand:
                        if exclude is not None and exclude(i, j):
                            continue
                        dx = sx - float(dst_xyz[j, 0])
                        dy = sy - float(dst_xyz[j, 1])
                        dz = sz - float(dst_xyz[j, 2])
                        d2 = dx * dx + dy * dy + dz * dz
                        if d2 <= max_d_sq:
                            pairs_grid.append((i, j, d2))
    return pairs_grid


def _solve_gated_lap_coords(
    src_xyz: np.ndarray,
    dst_xyz: np.ndarray,
    max_dist: float,
    dummy_cost: float,
    *,
    exclude: Callable[[int, int], bool] | None = None,
) -> list[tuple[int, int]]:
    """Solve gated LAP directly from 3D coordinates, avoiding dense O(N*M) matrices when large."""
    pairs = _gated_pairs_from_coords(src_xyz, dst_xyz, max_dist, exclude=exclude)
    if pairs is not None:
        return _solve_gated_lap_sparse(
            int(src_xyz.shape[0]),
            int(dst_xyz.shape[0]),
            pairs,
            dummy_cost,
        )
    with np.errstate(invalid="ignore", over="ignore"):
        diff = src_xyz[:, None, :] - dst_xyz[None, :, :]
        d_sq = np.sum(diff * diff, axis=2)
    if exclude is not None:
        for i in range(src_xyz.shape[0]):
            for j in range(dst_xyz.shape[0]):
                if exclude(i, j):
                    d_sq[i, j] = math.inf
    return _solve_gated_lap(d_sq, max_dist * max_dist, dummy_cost)


_MSD_DENSE_BIN_LIMIT = 1_000_000


def compute_msd(
    track: Track,
    max_lag: int | None = None,
    dt: float = 1.0,
    pixel_size: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute time-averaged Mean Squared Displacement `(lags, msd_values)` for `track`.

    Evaluates all spot pairs `(i, j)` with `j > i` grouped by integer frame lag
    `lag = spots[j].frame - spots[i].frame` up to `max_lag` (default `track.duration`).
    """
    dt_val = float(dt)
    px_val = float(pixel_size)
    if not math.isfinite(dt_val) or dt_val <= 0.0:
        raise ValueError(f"dt must be finite and > 0; got {dt!r}")
    if not math.isfinite(px_val) or px_val <= 0.0:
        raise ValueError(f"pixel_size must be finite and > 0; got {pixel_size!r}")

    spots = sorted(track.spots, key=lambda s: s.frame)
    n = len(spots)
    if n < 2:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    duration = int(spots[-1].frame - spots[0].frame)
    if max_lag is None:
        max_lag_int = duration
    else:
        max_lag_int = int(max_lag)
        if max_lag_int < 0:
            raise ValueError(f"max_lag must be >= 0; got {max_lag!r}")

    if max_lag_int < 1 or duration < 1:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    px_sq = px_val * px_val
    # Lags never exceed `duration`, so the per-lag histograms are capped there.
    n_bins = min(max_lag_int, duration) + 1
    f = np.array([s.frame for s in spots], dtype=np.float64)
    xs = np.array([s.x for s in spots], dtype=np.float64)
    ys = np.array([s.y for s in spots], dtype=np.float64)
    zs = np.array([s.z for s in spots], dtype=np.float64)
    # A sparse span (e.g. frames 0, 5, 50_000_000) must not allocate one bin per frame.
    sparse = n_bins > _MSD_DENSE_BIN_LIMIT
    sums_d: dict[int, float] = {}
    counts_d: dict[int, int] = {}
    if not sparse:
        sums = np.zeros(n_bins, dtype=np.float64)
        counts = np.zeros(n_bins, dtype=np.int64)
    for d in range(1, n):
        diffs = f[d:] - f[:-d]
        # For sorted frames min(f[i + d] - f[i]) is non-decreasing in d, so once the
        # truncated minimum lag exceeds max_lag_int no later offset can contribute.
        if int(np.trunc(diffs.min())) > max_lag_int:
            break
        lags = np.trunc(diffs).astype(np.int64)
        mask = (lags > 0) & (lags <= max_lag_int)
        if not mask.any():
            continue
        with np.errstate(invalid="ignore", over="ignore"):
            dx = xs[d:] - xs[:-d]
            dy = ys[d:] - ys[:-d]
            dz = zs[d:] - zs[:-d]
            d2 = (dx * dx + dy * dy + dz * dz)[mask] * px_sq
        valid = lags[mask]
        if sparse:
            lag_u, inv = np.unique(valid, return_inverse=True)
            s_u = np.bincount(inv, weights=d2)
            c_u = np.bincount(inv)
            for lag_val, s_val, c_val in zip(
                lag_u.tolist(), s_u.tolist(), c_u.tolist(), strict=True
            ):
                sums_d[lag_val] = sums_d.get(lag_val, 0.0) + s_val
                counts_d[lag_val] = counts_d.get(lag_val, 0) + c_val
        else:
            sums += np.bincount(valid, weights=d2, minlength=n_bins)
            counts += np.bincount(valid, minlength=n_bins)

    if sparse:
        if not counts_d:
            return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
        present_s = np.array(sorted(counts_d), dtype=np.float64)
        s_p = np.array([sums_d[int(k)] for k in present_s], dtype=np.float64)
        c_p = np.array([counts_d[int(k)] for k in present_s], dtype=np.float64)
        return present_s * dt_val, s_p / c_p

    present = np.nonzero(counts)[0]
    if present.size == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    lags_arr = present.astype(np.float64) * dt_val
    msd_arr = sums[present] / counts[present]
    return lags_arr, msd_arr


def _compute_msd_spaced(
    track: Track,
    spacing: tuple[float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    sz, sy, sx = spacing
    if sz == 1.0 and sy == 1.0 and sx == 1.0:
        return compute_msd(track)
    if sx == sy == sz:
        return compute_msd(track, pixel_size=sx)
    spots = sorted(track.spots, key=lambda s: s.frame)
    n = len(spots)
    if n < 2:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    duration = int(spots[-1].frame - spots[0].frame)
    if duration < 1:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    f = np.array([s.frame for s in spots], dtype=np.float64)
    xs = np.array([s.x * sx for s in spots], dtype=np.float64)
    ys = np.array([s.y * sy for s in spots], dtype=np.float64)
    zs = np.array([s.z * sz for s in spots], dtype=np.float64)
    sums_d: dict[int, float] = {}
    counts_d: dict[int, int] = {}
    for d in range(1, n):
        lags = np.trunc(f[d:] - f[:-d]).astype(np.int64)
        mask = lags > 0
        if not mask.any():
            continue
        dx = (xs[d:] - xs[:-d])[mask]
        dy = (ys[d:] - ys[:-d])[mask]
        dz = (zs[d:] - zs[:-d])[mask]
        d2 = dx * dx + dy * dy + dz * dz
        lag_u, inv = np.unique(lags[mask], return_inverse=True)
        s_u = np.bincount(inv, weights=d2)
        c_u = np.bincount(inv)
        for lv, sv, cv in zip(lag_u.tolist(), s_u.tolist(), c_u.tolist(), strict=True):
            sums_d[lv] = sums_d.get(lv, 0.0) + sv
            counts_d[lv] = counts_d.get(lv, 0) + cv
    if not counts_d:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    present_s = np.array(sorted(counts_d), dtype=np.float64)
    s_p = np.array([sums_d[int(k)] for k in present_s], dtype=np.float64)
    c_p = np.array([counts_d[int(k)] for k in present_s], dtype=np.float64)
    return present_s, s_p / c_p


def _build_track(
    track_id: int,
    spots: list[Spot],
    *,
    spacing: tuple[float, float, float] | None = None,
    parent_ids: tuple[int, ...] = (),
    child_ids: tuple[int, ...] = (),
    splits: tuple[tuple[int, int, int], ...] = (),
    merges: tuple[tuple[int, int, int], ...] = (),
) -> Track:
    """Construct a `Track` with exact summary kinematics and MSD."""
    sp = spacing if spacing is not None else (1.0, 1.0, 1.0)
    ordered = sorted(spots, key=lambda s: (s.frame, s.z, s.y, s.x, s.id))
    if len(ordered) == 1:
        trk = Track(
            id=track_id,
            spots=ordered,
            duration=0,
            displacement=0.0,
            total_distance=0.0,
            mean_speed=0.0,
            max_speed=0.0,
            confinement_ratio=0.0,
            msd=None,
            parent_ids=parent_ids,
            child_ids=child_ids,
            splits=splits,
            merges=merges,
        )
        trk.msd = _compute_msd_spaced(trk, sp)
        return trk

    duration = int(ordered[-1].frame - ordered[0].frame)
    displacement = math.sqrt(_spot_dist_sq(ordered[0], ordered[-1], sp))
    total_distance = 0.0
    max_speed = 0.0
    for k in range(len(ordered) - 1):
        s0 = ordered[k]
        s1 = ordered[k + 1]
        step_dist = math.sqrt(_spot_dist_sq(s0, s1, sp))
        total_distance += step_dist
        df = max(1, int(s1.frame - s0.frame))
        step_speed = step_dist / float(df)
        if step_speed > max_speed:
            max_speed = step_speed

    mean_speed = total_distance / float(duration) if duration > 0 else 0.0
    confinement_ratio = (
        displacement / total_distance if total_distance > 0.0 else 0.0
    )
    trk = Track(
        id=track_id,
        spots=ordered,
        duration=duration,
        displacement=float(displacement),
        total_distance=float(total_distance),
        mean_speed=float(mean_speed),
        max_speed=float(max_speed),
        confinement_ratio=float(confinement_ratio),
        msd=None,
        parent_ids=parent_ids,
        child_ids=child_ids,
        splits=splits,
        merges=merges,
    )
    trk.msd = _compute_msd_spaced(trk, sp)
    return trk


def _validate_spacing_3(spacing: tuple[float, float, float] | None) -> tuple[float, float, float]:
    if spacing is None:
        return (1.0, 1.0, 1.0)
    vals = [float(v) for v in spacing]
    if len(vals) != 3:
        raise ValueError(f"spacing must be a 3-tuple (sz, sy, sx); got {spacing!r}")
    for v in vals:
        if not math.isfinite(v) or v <= 0.0:
            raise ValueError(f"spacing entries must be finite and > 0; got {spacing!r}")
    return (vals[0], vals[1], vals[2])


def link_tracks(
    spots: list[Spot],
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
) -> list[Track]:
    """Link `spots` across frames into optimal `Track` trajectories via LAP.

    Stage 1 performs optimal frame-to-frame linear assignment between consecutive frames
    within `max_distance`. Stage 2 (when `max_gap_frames > 0`) closes gaps up to
    `max_gap_frames` missing frames via segment end-to-start linear assignment within
    `max_gap_distance` (defaulting to `max_distance * (gap + 1)`). Stage 3 (when
    `allow_splits` or `allow_merges` is enabled) links Jaqaman split/merge lineage events.
    """
    max_d = float(max_distance)
    if not math.isfinite(max_d) or max_d < 0.0:
        raise ValueError(f"max_distance must be finite and >= 0; got {max_distance!r}")
    max_gap = int(max_gap_frames)
    if max_gap < 0:
        raise ValueError(f"max_gap_frames must be >= 0; got {max_gap_frames!r}")
    if max_gap_distance is not None:
        max_gd = float(max_gap_distance)
        if not math.isfinite(max_gd) or max_gd < 0.0:
            raise ValueError(
                f"max_gap_distance must be finite and >= 0; got {max_gap_distance!r}"
            )
    else:
        max_gd = None
    if max_split_distance is not None:
        max_sd = float(max_split_distance)
        if not math.isfinite(max_sd) or max_sd < 0.0:
            raise ValueError(
                f"max_split_distance must be finite and >= 0; got {max_split_distance!r}"
            )
    else:
        max_sd = max_d
    if max_merge_distance is not None:
        max_md = float(max_merge_distance)
        if not math.isfinite(max_md) or max_md < 0.0:
            raise ValueError(
                f"max_merge_distance must be finite and >= 0; got {max_merge_distance!r}"
            )
    else:
        max_md = max_d
    min_len = int(min_track_length)
    if min_len < 1:
        raise ValueError(f"min_track_length must be >= 1; got {min_track_length!r}")
    if not math.isfinite(max_d * max_d):
        raise ValueError("max_distance is too large (squared distance overflows float64)")
    if max_gap > 0:
        if max_gd is not None:
            gap_sq = max_gd * max_gd
        else:
            gap_lim = max_d * float(max_gap + 1)
            gap_sq = gap_lim * gap_lim
        if not math.isfinite(gap_sq):
            raise ValueError("max_gap_distance is too large (squared distance overflows float64)")

    sz, sy, sx = _validate_spacing_3(spacing)
    sp_scale = np.array([sx, sy, sz], dtype=np.float64)

    if not spots:
        return []

    by_frame: dict[int, list[Spot]] = {}
    for sp in spots:
        by_frame.setdefault(int(sp.frame), []).append(sp)
    for frame_spots in by_frame.values():
        frame_spots.sort(key=lambda s: (s.z, s.y, s.x, s.id))

    frames_sorted = sorted(by_frame)
    # Track segments represented as lists of Spot objects; map `(frame, pos_in_frame) -> seg_idx`
    segments: list[list[Spot]] = []
    spot_to_seg: dict[tuple[int, int], int] = {}

    for f in frames_sorted:
        for idx_in_f, sp in enumerate(by_frame[f]):
            seg_idx = len(segments)
            segments.append([sp])
            spot_to_seg[(f, idx_in_f)] = seg_idx

    # Stage 1: frame-to-frame linking for consecutive frames `f` -> `f + 1`
    max_d_sq = max_d * max_d
    dummy_cost = max_d_sq + 1.0
    for f in frames_sorted:
        if (f + 1) not in by_frame:
            continue
        cur_spots = by_frame[f]
        nxt_spots = by_frame[f + 1]
        cur_xyz = np.array([[s.x, s.y, s.z] for s in cur_spots], dtype=np.float64) * sp_scale
        nxt_xyz = np.array([[s.x, s.y, s.z] for s in nxt_spots], dtype=np.float64) * sp_scale
        links = _solve_gated_lap_coords(cur_xyz, nxt_xyz, max_d, dummy_cost)
        for i, j in links:
            seg_a = spot_to_seg[(f, i)]
            seg_b = spot_to_seg[(f + 1, j)]
            segments[seg_a].extend(segments[seg_b])
            segments[seg_b] = []
            spot_to_seg[(f + 1, j)] = seg_a

    active_segments = [seg for seg in segments if seg]

    # Stage 2: segment end -> start gap closing across `1..max_gap` missing frames
    if max_gap > 0 and len(active_segments) > 1:
        k = len(active_segments)
        gap_ends_by_frame: dict[int, list[int]] = {}
        gap_starts_by_frame: dict[int, list[int]] = {}
        for idx_s, seg in enumerate(active_segments):
            gap_ends_by_frame.setdefault(int(seg[-1].frame), []).append(idx_s)
            gap_starts_by_frame.setdefault(int(seg[0].frame), []).append(idx_s)

        if max_gd is not None:
            dummy_gap = max_gd * max_gd + 1.0
        else:
            max_limit = max_d * float(max_gap + 1)
            dummy_gap = max_limit * max_limit + 1.0

        end_xyz_all = (
            np.array(
                [[seg[-1].x, seg[-1].y, seg[-1].z] for seg in active_segments],
                dtype=np.float64,
            )
            * sp_scale
        )
        start_xyz_all = (
            np.array(
                [[seg[0].x, seg[0].y, seg[0].z] for seg in active_segments],
                dtype=np.float64,
            )
            * sp_scale
        )

        gap_pairs: list[tuple[int, int, float]] = []
        for ef, src_idxs in gap_ends_by_frame.items():
            for gap_val in range(1, max_gap + 1):
                sf = ef + gap_val + 1
                dst_idxs = gap_starts_by_frame.get(sf)
                if not dst_idxs:
                    continue
                limit = max_gd if max_gd is not None else max_d * float(gap_val + 1)
                src_sub = end_xyz_all[src_idxs]
                dst_sub = start_xyz_all[dst_idxs]
                sub_pairs = _gated_pairs_from_coords(src_sub, dst_sub, limit)
                if sub_pairs is None:
                    with np.errstate(invalid="ignore", over="ignore"):
                        diff = src_sub[:, None, :] - dst_sub[None, :, :]
                        d2_sub = np.sum(diff * diff, axis=2)
                    lim_sq = limit * limit
                    rs, cs = np.nonzero(d2_sub <= lim_sq)
                    for r_l, c_l in zip(rs.tolist(), cs.tolist(), strict=True):
                        gap_pairs.append((src_idxs[r_l], dst_idxs[c_l], float(d2_sub[r_l, c_l])))
                else:
                    for r_l, c_l, d2_v in sub_pairs:
                        gap_pairs.append((src_idxs[r_l], dst_idxs[c_l], d2_v))

        if gap_pairs:
            gap_links = _solve_gated_lap_sparse(k, k, gap_pairs, dummy_gap)
            next_seg: dict[int, int] = {}
            has_prev: set[int] = set()
            for i, j in gap_links:
                next_seg[i] = j
                has_prev.add(j)

            merged_segments: list[list[Spot]] = []
            for i in range(k):
                if i in has_prev:
                    continue
                chain: list[Spot] = []
                cur: int | None = i
                while cur is not None:
                    chain.extend(active_segments[cur])
                    cur = next_seg.get(cur)
                merged_segments.append(chain)
            active_segments = merged_segments

    # Filter by min_track_length and sort deterministically before lineage linking
    kept = [seg for seg in active_segments if len(seg) >= min_len]
    kept.sort(key=lambda seg: (seg[0].frame, seg[0].z, seg[0].y, seg[0].x, seg[0].id))
    for seg in kept:
        seg.sort(key=lambda s: (s.frame, s.z, s.y, s.x, s.id))

    n_tracks = len(kept)
    parents_map: list[list[int]] = [[] for _ in range(n_tracks)]
    children_map: list[list[int]] = [[] for _ in range(n_tracks)]
    splits_map: list[list[tuple[int, int, int]]] = [[] for _ in range(n_tracks)]
    merges_map: list[list[tuple[int, int, int]]] = [[] for _ in range(n_tracks)]

    if (allow_splits or allow_merges) and n_tracks > 1:
        frame_spot_map: dict[int, list[tuple[int, Spot]]] = {}
        for tid, seg in enumerate(kept):
            for s in seg:
                frame_spot_map.setdefault(int(s.frame), []).append((tid, s))

        if allow_splits:
            split_sq = max_sd * max_sd
            starts_by_frame: dict[int, list[int]] = {}
            for tid, seg in enumerate(kept):
                starts_by_frame.setdefault(int(seg[0].frame), []).append(tid)
            for f_start, child_tids in sorted(starts_by_frame.items()):
                cand_parents = [
                    (ptid, sp_p)
                    for ptid, sp_p in frame_spot_map.get(f_start - 1, [])
                ]
                if not cand_parents:
                    continue
                c_xyz = (
                    np.array([[kept[cid][0].x, kept[cid][0].y, kept[cid][0].z] for cid in child_tids], dtype=np.float64)
                    * sp_scale
                )
                p_xyz = (
                    np.array([[sp_p.x, sp_p.y, sp_p.z] for _, sp_p in cand_parents], dtype=np.float64)
                    * sp_scale
                )
                def _excl_split(
                    r_i: int,
                    c_j: int,
                    _ct: list[int] = child_tids,
                    _cp: list[tuple[int, Spot]] = cand_parents,
                ) -> bool:
                    return _ct[r_i] == _cp[c_j][0]

                links = _solve_gated_lap_coords(
                    c_xyz,
                    p_xyz,
                    max_sd,
                    split_sq + 1.0,
                    exclude=_excl_split,
                )
                for row_i, col_j in links:
                    cid = child_tids[row_i]
                    ptid = cand_parents[col_j][0]
                    if ptid not in parents_map[cid]:
                        parents_map[cid].append(ptid)
                    if cid not in children_map[ptid]:
                        children_map[ptid].append(cid)
                    splits_map[ptid].append((ptid, cid, int(f_start)))

        if allow_merges:
            merge_sq = max_md * max_md
            ends_by_frame: dict[int, list[int]] = {}
            for tid, seg in enumerate(kept):
                ends_by_frame.setdefault(int(seg[-1].frame), []).append(tid)
            for f_end, merge_tids in sorted(ends_by_frame.items()):
                cand_targets = [
                    (ttid, sp_t)
                    for ttid, sp_t in frame_spot_map.get(f_end + 1, [])
                ]
                if not cand_targets:
                    continue
                m_xyz = (
                    np.array([[kept[mid][-1].x, kept[mid][-1].y, kept[mid][-1].z] for mid in merge_tids], dtype=np.float64)
                    * sp_scale
                )
                t_xyz = (
                    np.array([[sp_t.x, sp_t.y, sp_t.z] for _, sp_t in cand_targets], dtype=np.float64)
                    * sp_scale
                )
                def _excl_merge(
                    r_i: int,
                    c_j: int,
                    _mt: list[int] = merge_tids,
                    _ct: list[tuple[int, Spot]] = cand_targets,
                ) -> bool:
                    return _mt[r_i] == _ct[c_j][0]

                links = _solve_gated_lap_coords(
                    m_xyz,
                    t_xyz,
                    max_md,
                    merge_sq + 1.0,
                    exclude=_excl_merge,
                )
                for row_i, col_j in links:
                    mid = merge_tids[row_i]
                    ttid = cand_targets[col_j][0]
                    if mid not in parents_map[ttid]:
                        parents_map[ttid].append(mid)
                    if ttid not in children_map[mid]:
                        children_map[mid].append(ttid)
                    merges_map[ttid].append((mid, ttid, int(f_end + 1)))

    return [
        _build_track(
            track_id,
            seg,
            spacing=(sz, sy, sx),
            parent_ids=tuple(sorted(parents_map[track_id])),
            child_ids=tuple(sorted(children_map[track_id])),
            splits=tuple(splits_map[track_id]),
            merges=tuple(merges_map[track_id]),
        )
        for track_id, seg in enumerate(kept)
    ]


def _normalize_track_spacing(
    spacing: tuple[float, ...] | Sequence[float],
) -> tuple[float, float, float]:
    """Normalize a 2-tuple `(sy, sx)` or 3-tuple `(sz, sy, sx)` spacing to 3 floats."""
    if isinstance(spacing, (str, bytes)) or not isinstance(
        spacing, (tuple, list, np.ndarray)
    ):
        raise ValueError(
            f"spacing must be a 2-tuple (sy, sx) or 3-tuple (sz, sy, sx); got {spacing!r}"
        )
    raw = list(spacing)
    if len(raw) == 2:
        raw = [1.0, raw[0], raw[1]]
    elif len(raw) != 3:
        raise ValueError(
            f"spacing must have length 2 (sy, sx) or 3 (sz, sy, sx); got {spacing!r}"
        )
    vals: list[float] = []
    for v in raw:
        if isinstance(v, (bool, np.bool_)):
            raise ValueError(f"spacing entries cannot be bool; got {spacing!r}")
        fv = float(v)
        if not math.isfinite(fv) or fv <= 0.0:
            raise ValueError(
                f"spacing entries must be finite and > 0; got {spacing!r}"
            )
        vals.append(fv)
    return (vals[0], vals[1], vals[2])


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
) -> list[Track]:
    """Detect spots in `image` and link them into tracks in one call."""
    link_sp = (
        _normalize_track_spacing(spacing)
        if spacing is not None
        else _resolve_voxel_spacing(
            image, use_calibration=bool(use_calibration), voxel_size=voxel_size
        )
    )
    spots = detect_spots(
        image,
        radius=radius,
        threshold=threshold,
        method=method,
        subpixel=subpixel,
        is_3d=is_3d,
        channel=channel,
        use_calibration=use_calibration,
        voxel_size=voxel_size,
    )
    return link_tracks(
        spots,
        max_distance=max_distance,
        max_gap_frames=max_gap_frames,
        max_gap_distance=max_gap_distance,
        min_track_length=min_track_length,
        allow_splits=allow_splits,
        allow_merges=allow_merges,
        max_split_distance=max_split_distance,
        max_merge_distance=max_merge_distance,
        spacing=link_sp,
    )


# ---------------------------------------------------------------------------
# Export helpers (ResultsTable, CSV, TrackMate XML)
# ---------------------------------------------------------------------------


def tracks_to_results_table(
    tracks: list[Track],
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Populate an ImageJ `ResultsTable` with one row per spot across `tracks`."""
    table = rt if rt is not None else ResultsTable()
    if rt is None:
        table.title = "Results"

    for track in tracks:
        for spot in track.spots:
            table.increment_counter()
            table.add_value("Track_ID", float(track.id))
            table.add_value("Spot_ID", float(spot.id))
            table.add_value("Frame", float(spot.frame))
            table.add_value("X", float(spot.x))
            table.add_value("Y", float(spot.y))
            table.add_value("Z", float(spot.z))
            table.add_value("Radius", float(spot.radius))
            table.add_value("Intensity", float(spot.intensity))
            table.add_value("Quality", float(spot.quality))
            table.add_value("Duration", float(track.duration))
            table.add_value("Displacement", float(track.displacement))
            table.add_value("Total_Distance", float(track.total_distance))
            table.add_value("Mean_Speed", float(track.mean_speed))
            table.add_value("Max_Speed", float(track.max_speed))
            table.add_value("Confinement_Ratio", float(track.confinement_ratio))
    return table


def export_tracks_csv(tracks: list[Track], path: str | Path) -> Path:
    """Export `tracks` as a UTF-8 LF-delimited CSV file with one row per spot."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "track_id",
        "spot_id",
        "frame",
        "x",
        "y",
        "z",
        "radius",
        "intensity",
        "quality",
        "duration",
        "displacement",
        "total_distance",
        "mean_speed",
        "max_speed",
        "confinement_ratio",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        for track in tracks:
            for spot in track.spots:
                writer.writerow(
                    [
                        track.id,
                        spot.id,
                        spot.frame,
                        spot.x,
                        spot.y,
                        spot.z,
                        spot.radius,
                        spot.intensity,
                        spot.quality,
                        track.duration,
                        track.displacement,
                        track.total_distance,
                        track.mean_speed,
                        track.max_speed,
                        track.confinement_ratio,
                    ]
                )
    return out_path


def export_trackmate_xml(
    tracks: list[Track],
    path: str | Path,
    *,
    pixel_size: float = 1.0,
    dt: float = 1.0,
    space_units: str = "pixel",
    time_units: str = "frame",
) -> Path:
    """Export `tracks` to a valid TrackMate XML file using `xml.etree.ElementTree`."""
    px = float(pixel_size)
    dt_val = float(dt)
    if not math.isfinite(px) or px <= 0.0:
        raise ValueError(f"pixel_size must be finite and > 0; got {pixel_size!r}")
    if not math.isfinite(dt_val) or dt_val <= 0.0:
        raise ValueError(f"dt must be finite and > 0; got {dt!r}")

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    root = ET.Element("TrackMate", {"version": "7.11.1"})
    model = ET.SubElement(
        root,
        "Model",
        {"spatialunits": str(space_units), "timeunits": str(time_units)},
    )

    feat_decl = ET.SubElement(model, "FeatureDeclarations")
    spot_feats = ET.SubElement(feat_decl, "SpotFeatures")
    for feat, name, short, dim, isint in (
        ("QUALITY", "Quality", "Quality", "QUALITY", "false"),
        ("POSITION_X", "X", "X", "POSITION", "false"),
        ("POSITION_Y", "Y", "Y", "POSITION", "false"),
        ("POSITION_Z", "Z", "Z", "POSITION", "false"),
        ("POSITION_T", "T", "T", "TIME", "false"),
        ("FRAME", "Frame", "Frame", "NONE", "true"),
        ("RADIUS", "Radius", "R", "LENGTH", "false"),
        ("MEAN_INTENSITY_CH1", "Mean intensity ch1", "Mean ch1", "INTENSITY", "false"),
    ):
        ET.SubElement(
            spot_feats,
            "Feature",
            {
                "feature": feat,
                "name": name,
                "shortname": short,
                "dimension": dim,
                "isint": isint,
            },
        )

    edge_feats = ET.SubElement(feat_decl, "EdgeFeatures")
    for feat, name, short, dim, isint in (
        ("SPOT_SOURCE_ID", "Source spot ID", "Source ID", "NONE", "true"),
        ("SPOT_TARGET_ID", "Target spot ID", "Target ID", "NONE", "true"),
        ("DISPLACEMENT", "Displacement", "Displacement", "LENGTH", "false"),
        ("SPEED", "Speed", "Speed", "VELOCITY", "false"),
    ):
        ET.SubElement(
            edge_feats,
            "Feature",
            {
                "feature": feat,
                "name": name,
                "shortname": short,
                "dimension": dim,
                "isint": isint,
            },
        )

    track_feats = ET.SubElement(feat_decl, "TrackFeatures")
    for feat, name, short, dim, isint in (
        ("TRACK_ID", "Track ID", "Track ID", "NONE", "true"),
        ("NUMBER_SPOTS", "Number of spots in track", "N spots", "NONE", "true"),
        ("TRACK_DURATION", "Duration of track", "Duration", "TIME", "false"),
        ("TRACK_DISPLACEMENT", "Track displacement", "Displacement", "LENGTH", "false"),
        (
            "TOTAL_DISTANCE_TRAVELED",
            "Total distance traveled",
            "Total dist.",
            "LENGTH",
            "false",
        ),
        ("TRACK_MEAN_SPEED", "Track mean speed", "Mean sp", "VELOCITY", "false"),
        ("TRACK_MAX_SPEED", "Track max speed", "Max sp", "VELOCITY", "false"),
        ("CONFINEMENT_RATIO", "Confinement ratio", "Confinement", "NONE", "false"),
    ):
        ET.SubElement(
            track_feats,
            "Feature",
            {
                "feature": feat,
                "name": name,
                "shortname": short,
                "dimension": dim,
                "isint": isint,
            },
        )

    # Assign unique XML spot IDs while preserving `spot.id` whenever unique
    used_spot_ids: set[int] = set()
    next_fallback_id = 0
    spot_xml_id: dict[int, int] = {}
    all_spots_list: list[tuple[int, Spot]] = []
    for track in tracks:
        for spot in track.spots:
            key = id(spot)
            if key in spot_xml_id:
                continue
            sid = int(spot.id)
            if sid in used_spot_ids:
                while next_fallback_id in used_spot_ids:
                    next_fallback_id += 1
                sid = next_fallback_id
            used_spot_ids.add(sid)
            spot_xml_id[key] = sid
            all_spots_list.append((sid, spot))

    spots_by_frame: dict[int, list[tuple[int, Spot]]] = {}
    for sid, spot in all_spots_list:
        spots_by_frame.setdefault(int(spot.frame), []).append((sid, spot))

    all_spots_el = ET.SubElement(
        model, "AllSpots", {"nspots": str(len(all_spots_list))}
    )
    max_frame = 0
    for frame in sorted(spots_by_frame):
        max_frame = max(max_frame, frame)
        in_frame_el = ET.SubElement(
            all_spots_el, "SpotsInFrame", {"frame": str(frame)}
        )
        for sid, spot in sorted(spots_by_frame[frame], key=lambda item: item[0]):
            ET.SubElement(
                in_frame_el,
                "Spot",
                {
                    "ID": str(sid),
                    "name": f"ID{sid}",
                    "QUALITY": f"{float(spot.quality):.6g}",
                    "POSITION_X": f"{float(spot.x) * px:.6g}",
                    "POSITION_Y": f"{float(spot.y) * px:.6g}",
                    "POSITION_Z": f"{float(spot.z) * px:.6g}",
                    "POSITION_T": f"{float(spot.frame) * dt_val:.6g}",
                    "FRAME": str(int(spot.frame)),
                    "RADIUS": f"{float(spot.radius) * px:.6g}",
                    "MEAN_INTENSITY_CH1": f"{float(spot.intensity):.6g}",
                    "VISIBILITY": "1",
                },
            )

    all_tracks_el = ET.SubElement(model, "AllTracks")
    filtered_tracks_el = ET.SubElement(model, "FilteredTracks")
    vel_scale = px / dt_val

    for track in tracks:
        ordered = sorted(track.spots, key=lambda s: s.frame)
        trk_el = ET.SubElement(
            all_tracks_el,
            "Track",
            {
                "name": f"Track_{track.id}",
                "TRACK_ID": str(int(track.id)),
                "NUMBER_SPOTS": str(len(ordered)),
                "TRACK_DURATION": f"{float(track.duration) * dt_val:.6g}",
                "TRACK_DISPLACEMENT": f"{float(track.displacement) * px:.6g}",
                "TOTAL_DISTANCE_TRAVELED": f"{float(track.total_distance) * px:.6g}",
                "TRACK_MEAN_SPEED": f"{float(track.mean_speed) * vel_scale:.6g}",
                "TRACK_MAX_SPEED": f"{float(track.max_speed) * vel_scale:.6g}",
                "CONFINEMENT_RATIO": f"{float(track.confinement_ratio):.6g}",
            },
        )
        for idx in range(len(ordered) - 1):
            s0 = ordered[idx]
            s1 = ordered[idx + 1]
            src_id = spot_xml_id[id(s0)]
            dst_id = spot_xml_id[id(s1)]
            step_disp = math.sqrt(_spot_dist_sq(s0, s1)) * px
            df_t = max(1, int(s1.frame - s0.frame)) * dt_val
            step_speed = step_disp / df_t
            ET.SubElement(
                trk_el,
                "Edge",
                {
                    "SPOT_SOURCE_ID": str(src_id),
                    "SPOT_TARGET_ID": str(dst_id),
                    "DISPLACEMENT": f"{step_disp:.6g}",
                    "SPEED": f"{step_speed:.6g}",
                },
            )
        ET.SubElement(filtered_tracks_el, "TrackID", {"TRACK_ID": str(int(track.id))})

    settings = ET.SubElement(root, "Settings")
    ET.SubElement(
        settings,
        "ImageData",
        {
            "filename": "",
            "folder": "",
            "width": "0",
            "height": "0",
            "nslices": "1",
            "nframes": str(max_frame + 1 if all_spots_list else 0),
            "pixelwidth": f"{px:.6g}",
            "pixelheight": f"{px:.6g}",
            "voxeldepth": f"{px:.6g}",
            "timeinterval": f"{dt_val:.6g}",
        },
    )

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    text = xml_bytes.decode("utf-8").replace("\r\n", "\n")
    if not text.endswith("\n"):
        text += "\n"
    out_path.write_bytes(text.encode("utf-8"))
    return out_path


# ---------------------------------------------------------------------------
# Biophysical MSD model fitting, motion classification, XML import & display
# ---------------------------------------------------------------------------


def _run_lm_1d(
    t: np.ndarray,
    y: np.ndarray,
    init: np.ndarray,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    eval_fn: Any,
    max_iter: int = 50,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Damped Levenberg-Marquardt nonlinear least squares for 1D curve fitting."""
    theta = np.clip(np.asarray(init, dtype=np.float64), bounds_lo, bounds_hi)
    pred, jac = eval_fn(t, theta)
    res = pred - y
    cur_sse = float(np.sum(res * res))
    lam = 1e-3
    k = theta.size

    for _ in range(max_iter):
        jtj = jac.T @ jac
        jtr = jac.T @ res
        diag = np.maximum(np.diag(jtj), 1e-9)
        accepted = False
        for _attempt in range(12):
            lhs = jtj + lam * np.diag(diag)
            try:
                step = -np.linalg.solve(lhs, jtr)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            if not np.all(np.isfinite(step)):
                lam *= 10.0
                continue
            cand = np.clip(theta + step, bounds_lo, bounds_hi)
            cand_pred, cand_jac = eval_fn(t, cand)
            cand_res = cand_pred - y
            cand_sse = float(np.sum(cand_res * cand_res))
            if cand_sse < cur_sse:
                rel = (cur_sse - cand_sse) / max(cur_sse, 1e-12)
                step_norm = float(np.max(np.abs(cand - theta)))
                theta = cand
                pred, jac, res = cand_pred, cand_jac, cand_res
                cur_sse = cand_sse
                lam = max(lam * 0.3, 1e-10)
                accepted = True
                if rel < 1e-10 or step_norm < 1e-9:
                    return theta, pred, jac
                break
            lam = min(lam * 10.0, 1e12)
        if not accepted:
            break
    if jac.shape[1] != k:
        pred, jac = eval_fn(t, theta)
    return theta, pred, jac


def _model_stats(
    y: np.ndarray,
    y_hat: np.ndarray,
    jac: np.ndarray,
    param_names: tuple[str, ...],
) -> tuple[float, float, dict[str, float]]:
    """Compute `(aicc, r_squared, param_stderr)` for a fitted MSD model."""
    n = int(y.size)
    k = len(param_names)
    res = y - y_hat
    rss = float(np.sum(res * res))
    tss = float(np.sum((y - float(np.mean(y))) ** 2))
    if tss > 1e-30:
        r_squared = 1.0 - rss / tss
    else:
        r_squared = 1.0 if rss <= 1e-24 else 0.0

    dof = max(n - k, 1)
    s2 = rss / float(dof)
    jtj = jac.T @ jac
    try:
        cov = np.linalg.pinv(jtj + 1e-15 * np.eye(k)) * s2
        se_arr = np.sqrt(np.maximum(np.diag(cov), 0.0))
    except np.linalg.LinAlgError:
        se_arr = np.full(k, math.nan, dtype=np.float64)
    stderr = {name: float(se_arr[i]) for i, name in enumerate(param_names)}

    p = k + 1
    eps = 1e-24 * max(float(np.mean(y * y)), 1.0)
    aic = float(n) * math.log(rss / float(n) + eps) + 2.0 * float(p)
    if n > p + 1:
        aicc = aic + (2.0 * float(p) * float(p + 1)) / float(n - p - 1)
    else:
        aicc = aic + 2.0 * float(p) * float(p + 1)
    return float(aicc), float(r_squared), stderr


def fit_msd(
    lags: np.ndarray | Sequence[float],
    msd: np.ndarray | Sequence[float],
    *,
    dim: int = 2,
    max_lag_fraction: float = 0.5,
) -> dict[str, Any]:
    """Fit Brownian, anomalous, directed, and confined diffusion models to `(lags, msd)` with AICc."""
    if isinstance(dim, bool) or int(dim) < 1:
        raise ValueError(f"dim must be >= 1; got {dim!r}")
    dim_i = int(dim)
    frac = float(max_lag_fraction)
    if not math.isfinite(frac) or frac <= 0.0 or frac > 1.0:
        raise ValueError(f"max_lag_fraction must be in (0, 1]; got {max_lag_fraction!r}")

    t_all = np.asarray(lags, dtype=np.float64)
    y_all = np.asarray(msd, dtype=np.float64)
    if t_all.ndim != 1 or y_all.ndim != 1 or t_all.shape != y_all.shape:
        raise ValueError(
            f"lags and msd must be 1D arrays of identical length; got {t_all.shape} and {y_all.shape}"
        )

    valid = np.isfinite(t_all) & np.isfinite(y_all) & (t_all > 0.0) & (y_all >= 0.0)
    t_all = t_all[valid]
    y_all = y_all[valid]
    if t_all.size < 2:
        raise ValueError("Need at least 2 valid positive-lag points to fit MSD")

    order = np.argsort(t_all)
    t_all = t_all[order]
    y_all = y_all[order]

    t_cut = float(np.max(t_all)) * frac
    mask = t_all <= t_cut + 1e-12 * float(np.max(t_all))
    if int(np.sum(mask)) >= 3:
        t = t_all[mask]
        y = y_all[mask]
    elif t_all.size <= 3:
        t = t_all
        y = y_all
    else:
        keep_n = min(t_all.size, max(3, int(math.ceil(t_all.size * frac))))
        t = t_all[:keep_n]
        y = y_all[:keep_n]

    factor = 2.0 * float(dim_i)
    models: dict[str, dict[str, Any]] = {}

    # 1. Brownian: MSD(t) = 2*dim*D*t
    denom_b = factor * float(np.sum(t * t))
    d_brown = max(0.0, float(np.sum(t * y)) / max(denom_b, 1e-30))
    y_hat_b = factor * d_brown * t
    jac_b = (factor * t)[:, None]
    aicc_b, r2_b, se_b = _model_stats(y, y_hat_b, jac_b, ("D",))
    models["brownian"] = {
        "D": float(d_brown),
        "aicc": aicc_b,
        "r_squared": r2_b,
        "param_stderr": se_b,
    }

    # 2. Anomalous: MSD(t) = 2*dim*D*t^alpha
    pos = y > 0.0
    if int(np.sum(pos)) >= 2:
        lt = np.log(t[pos])
        ly = np.log(y[pos])
        lt_m = float(np.mean(lt))
        ly_m = float(np.mean(ly))
        dlt = lt - lt_m
        den_l = float(np.sum(dlt * dlt))
        if den_l > 1e-18:
            alpha0 = float(np.clip(np.sum(dlt * (ly - ly_m)) / den_l, 0.05, 2.5))
            d0 = max(1e-12, math.exp(ly_m - alpha0 * lt_m) / factor)
        else:
            alpha0 = 1.0
            d0 = max(d_brown, 1e-12)
    else:
        alpha0 = 1.0
        d0 = max(d_brown, 1e-12)

    def _eval_anom(tv: np.ndarray, th: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        d_val, al_val = float(th[0]), float(th[1])
        ta = np.power(tv, al_val)
        pred = factor * d_val * ta
        jac = np.column_stack([factor * ta, pred * np.log(tv)])
        return pred, jac

    th_a, y_hat_a, jac_a = _run_lm_1d(
        t,
        y,
        np.array([d0, alpha0], dtype=np.float64),
        np.array([0.0, 0.02], dtype=np.float64),
        np.array([1e12, 2.5], dtype=np.float64),
        _eval_anom,
    )
    aicc_a, r2_a, se_a = _model_stats(y, y_hat_a, jac_a, ("D", "alpha"))
    models["anomalous"] = {
        "D": float(th_a[0]),
        "alpha": float(th_a[1]),
        "aicc": aicc_a,
        "r_squared": r2_a,
        "param_stderr": se_a,
    }

    # 3. Directed: MSD(t) = 2*dim*D*t + v^2*t^2
    x_dir = np.column_stack([factor * t, t * t])
    coef_dir, _, _, _ = np.linalg.lstsq(x_dir, y, rcond=None)
    a_dir, b_dir = float(coef_dir[0]), float(coef_dir[1])
    if a_dir < 0.0 and b_dir >= 0.0:
        a_dir = 0.0
        b_dir = max(0.0, float(np.sum((t * t) * y)) / max(float(np.sum(t ** 4)), 1e-30))
    elif b_dir < 0.0 and a_dir >= 0.0:
        b_dir = 0.0
        a_dir = max(0.0, d_brown)
    elif a_dir < 0.0 and b_dir < 0.0:
        a_dir = 0.0
        b_dir = 0.0
    d_dir = float(a_dir)
    v_dir = math.sqrt(max(0.0, float(b_dir)))
    y_hat_d = factor * d_dir * t + (v_dir * v_dir) * (t * t)
    jac_d = np.column_stack([factor * t, 2.0 * v_dir * (t * t)])
    aicc_d, r2_d, se_d = _model_stats(y, y_hat_d, jac_d, ("D", "velocity"))
    models["directed"] = {
        "D": float(d_dir),
        "velocity": float(v_dir),
        "aicc": aicc_d,
        "r_squared": r2_d,
        "param_stderr": se_d,
    }

    # 4. Confined: MSD(t) = R^2 * (1 - exp(-2*dim*D*t / R^2))
    r0 = max(math.sqrt(max(float(np.max(y)) * 1.1, 1e-12)), 1e-6)
    d0_c = max(float(y[0]) / max(factor * float(t[0]), 1e-12), 1e-12)

    def _eval_conf(tv: np.ndarray, th: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        d_val, r_val = float(th[0]), float(th[1])
        r2 = r_val * r_val
        u = np.minimum((factor * d_val * tv) / max(r2, 1e-24), 500.0)
        ex = np.exp(-u)
        pred = r2 * (1.0 - ex)
        dd = factor * tv * ex
        dr = 2.0 * r_val * (1.0 - ex) - (2.0 * factor * d_val * tv * ex) / max(r_val, 1e-12)
        jac = np.column_stack([dd, dr])
        return pred, jac

    th_c, y_hat_c, jac_c = _run_lm_1d(
        t,
        y,
        np.array([d0_c, r0], dtype=np.float64),
        np.array([0.0, 1e-6], dtype=np.float64),
        np.array([1e12, 1e9], dtype=np.float64),
        _eval_conf,
    )
    aicc_c, r2_c, se_c = _model_stats(y, y_hat_c, jac_c, ("D", "confinement_radius"))
    models["confined"] = {
        "D": float(th_c[0]),
        "confinement_radius": float(th_c[1]),
        "aicc": aicc_c,
        "r_squared": r2_c,
        "param_stderr": se_c,
    }

    # Break ties (and sub-1e-9 machine-precision AICc ties such as pure ballistic
    # MSD = v^2 * t^2 where directed D=0 and anomalous alpha=2 coincide) in favor
    # of physically specific mechanistic models over phenomenological power laws.
    priority = ("brownian", "directed", "confined", "anomalous")
    min_aicc = min(float(models[name]["aicc"]) for name in priority)
    best_name = next(
        name for name in priority if float(models[name]["aicc"]) <= min_aicc + 1e-9
    )
    best = models[best_name]
    return {
        "best_model": best_name,
        "D": float(best["D"]),
        "alpha": best.get("alpha"),
        "velocity": best.get("velocity"),
        "confinement_radius": best.get("confinement_radius"),
        "aicc": float(best["aicc"]),
        "r_squared": float(best["r_squared"]),
        "models": models,
        "param_stderr": dict(best["param_stderr"]),
    }


def classify_track_motion(
    track: Track,
    *,
    dt: float = 1.0,
    pixel_size: float = 1.0,
    dim: int = 2,
) -> dict[str, Any]:
    """Classify a `Track` into `'brownian'`, `'directed'`, `'confined'`, `'anomalous'`, or `'immobile'`."""
    lags, msd = compute_msd(track, dt=dt, pixel_size=pixel_size)
    if len(track.spots) < 2 or lags.size < 2 or float(np.max(msd)) <= 1e-12:
        return {
            "motion_type": "immobile",
            "best_model": "immobile",
            "D": 0.0,
            "alpha": None,
            "velocity": 0.0,
            "confinement_radius": None,
            "confinement_ratio": float(track.confinement_ratio),
            "aicc": math.inf,
            "r_squared": 0.0,
            "models": {},
            "param_stderr": {},
        }

    fit_res = fit_msd(lags, msd, dim=dim)
    best_model = str(fit_res["best_model"])
    d_val = float(fit_res["D"])
    v_val = float(fit_res["velocity"] or 0.0)
    if d_val <= 1e-12 and v_val <= 1e-12:
        motion_type = "immobile"
    else:
        motion_type = best_model

    return {
        **fit_res,
        "motion_type": motion_type,
        "confinement_ratio": float(track.confinement_ratio),
    }


def import_trackmate_xml(path: str | Path) -> tuple[list[Track], dict[str, Any]]:
    """Import tracks and calibration metadata from a TrackMate XML file."""
    from pyfiji.ext import readers

    in_path = Path(path)
    root = readers._safe_parse_xml_file(in_path)

    model_el = root.find("Model")
    if model_el is None:
        raise ValueError(f"Invalid TrackMate XML: missing <Model> in {in_path}")

    space_units = model_el.attrib.get("spatialunits", "pixel")
    time_units = model_el.attrib.get("timeunits", "frame")

    px_w = 1.0
    px_h = 1.0
    px_d = 1.0
    dt_val = 1.0
    img_data = root.find(".//Settings/ImageData")
    if img_data is not None:
        def _pos_attr(key: str, default: float) -> float:
            raw = img_data.attrib.get(key)
            if raw is None:
                return default
            try:
                v = float(raw)
                return v if math.isfinite(v) and v > 0.0 else default
            except ValueError:
                return default

        px_w = _pos_attr("pixelwidth", 1.0)
        px_h = _pos_attr("pixelheight", px_w)
        px_d = _pos_attr("voxeldepth", px_w)
        dt_val = _pos_attr("timeinterval", 1.0)

    spots_by_id: dict[int, Spot] = {}
    all_spots_el = model_el.find("AllSpots")
    if all_spots_el is not None:
        for sp_el in all_spots_el.findall(".//Spot"):
            sid = int(sp_el.attrib["ID"])
            frame = int(float(sp_el.attrib.get("FRAME", "0")))
            x = float(sp_el.attrib.get("POSITION_X", "0")) / px_w
            y = float(sp_el.attrib.get("POSITION_Y", "0")) / px_h
            z = float(sp_el.attrib.get("POSITION_Z", "0")) / px_d
            radius = float(sp_el.attrib.get("RADIUS", "1")) / px_w
            intensity = float(sp_el.attrib.get("MEAN_INTENSITY_CH1", "0"))
            quality = float(sp_el.attrib.get("QUALITY", "0"))
            spots_by_id[sid] = Spot(
                id=sid,
                frame=frame,
                y=y,
                x=x,
                z=z,
                radius=radius,
                intensity=intensity,
                quality=quality,
            )

    filtered_el = model_el.find("FilteredTracks")
    filtered_ids: set[int] | None = None
    if filtered_el is not None:
        f_list = [int(el.attrib["TRACK_ID"]) for el in filtered_el.findall("TrackID") if "TRACK_ID" in el.attrib]
        if f_list:
            filtered_ids = set(f_list)

    tracks: list[Track] = []
    all_tracks_el = model_el.find("AllTracks")
    if all_tracks_el is not None:
        for idx, trk_el in enumerate(all_tracks_el.findall("Track")):
            tid = int(trk_el.attrib.get("TRACK_ID", idx))
            if filtered_ids is not None and tid not in filtered_ids:
                continue
            spot_ids_in_trk: set[int] = set()
            for edge_el in trk_el.findall("Edge"):
                src = int(edge_el.attrib["SPOT_SOURCE_ID"])
                dst = int(edge_el.attrib["SPOT_TARGET_ID"])
                spot_ids_in_trk.add(src)
                spot_ids_in_trk.add(dst)
            trk_spots = [spots_by_id[sid] for sid in spot_ids_in_trk if sid in spots_by_id]
            if not trk_spots:
                continue
            tracks.append(_build_track(tid, trk_spots))

    metadata = {
        "pixel_size": px_w,
        "pixel_width": px_w,
        "pixel_height": px_h,
        "voxel_depth": px_d,
        "dt": dt_val,
        "space_units": space_units,
        "time_units": time_units,
        "n_spots": len(spots_by_id),
        "n_tracks": len(tracks),
    }
    return tracks, metadata


_TRACK_PALETTE: tuple[tuple[int, int, int], ...] = (
    (255, 85, 85),
    (80, 250, 123),
    (139, 233, 253),
    (255, 184, 108),
    (189, 147, 249),
    (255, 121, 198),
    (241, 250, 140),
    (255, 255, 255),
)


def _scalar_to_rgb(norm: float) -> tuple[int, int, int]:
    """Map normalized `[0, 1]` scalar to a vivid blue->cyan->yellow->red RGB tuple."""
    v = max(0.0, min(1.0, float(norm)))
    if v < 0.33:
        t = v / 0.33
        return (0, int(round(255 * t)), 255)
    if v < 0.66:
        t = (v - 0.33) / 0.33
        return (int(round(255 * t)), 255, int(round(255 * (1.0 - t))))
    t = (v - 0.66) / 0.34
    return (255, int(round(255 * (1.0 - t))), 0)


def _track_colors(tracks: Sequence[Track], color_by: str) -> list[tuple[int, int, int]]:
    mode = str(color_by).lower()
    if mode not in ("track", "speed", "duration"):
        raise ValueError(
            f"color_by must be one of ('track', 'speed', 'duration'); got {color_by!r}"
        )
    if not tracks:
        return []
    if mode == "track":
        return [_TRACK_PALETTE[int(trk.id) % len(_TRACK_PALETTE)] for trk in tracks]

    vals = [
        float(trk.mean_speed if mode == "speed" else trk.duration)
        for trk in tracks
    ]
    lo = min(vals)
    hi = max(vals)
    span = hi - lo
    if span <= 1e-12:
        return [_scalar_to_rgb(0.5) for _ in tracks]
    return [_scalar_to_rgb((v - lo) / span) for v in vals]


def tracks_to_rois(
    tracks: Sequence[Track],
    *,
    color_by: str = "track",
) -> list[Roi]:
    """Convert `tracks` into ImageJ `POLYLINE` (or `POINT`) `Roi` overlays."""
    colors = _track_colors(tracks, color_by)
    rois: list[Roi] = []
    for trk, rgb in zip(tracks, colors, strict=True):
        ordered = sorted(trk.spots, key=lambda s: s.frame)
        if not ordered:
            continue
        xs = [float(s.x) for s in ordered]
        ys = [float(s.y) for s in ordered]
        if len(ordered) == 1:
            r = roi_mod.make_point_roi(xs, ys)
        else:
            r = roi_mod.polygon_roi_from_points(xs, ys, roi_mod.POLYLINE, sub_pixel=True)
        r.name = f"Track_{trk.id}"
        r.stroke_color = rgb
        r.stroke_width = 1.5
        rois.append(r)
    return rois


def _draw_line_rgb(
    canvas: np.ndarray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: tuple[int, int, int],
) -> None:
    """Draw a 1-px Bresenham segment on an `(H, W, 3)` `uint8` array in place."""
    h, w, _ = canvas.shape
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    cx, cy = x0, y0
    while True:
        if 0 <= cx < w and 0 <= cy < h:
            canvas[cy, cx] = color
        if cx == x1 and cy == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            cx += sx
        if e2 <= dx:
            err += dx
            cy += sy


def render_tracks_rgb(
    imp: ImagePlus | np.ndarray,
    tracks: Sequence[Track],
    *,
    frame_t: int | None = None,
    tail_length: int | None = None,
) -> np.ndarray:
    """Render trajectories onto an `(H, W, 3)` `uint8` RGB image for visualization."""
    from pyfiji.ext import reporting

    if tail_length is not None and int(tail_length) < 0:
        raise ValueError(f"tail_length must be >= 0; got {tail_length!r}")
    t_idx = int(frame_t) if frame_t is not None else 0
    if t_idx < 0:
        raise ValueError(f"frame_t must be >= 0; got {frame_t!r}")

    if isinstance(imp, ImagePlus):
        bg = reporting.render_composite_rgb(imp, frame_t=t_idx)
    else:
        arr = np.asarray(imp)
        if arr.ndim == 2:
            bg = reporting.render_composite_rgb(arr)
        elif arr.ndim == 3 and arr.shape[2] in (3, 4):
            rgb = arr[..., :3]
            if rgb.dtype == np.uint8:
                bg = rgb.copy()
            else:
                bg = reporting._to_uint8_rgb(rgb, normalize=True)
        elif arr.ndim == 3:
            if t_idx >= arr.shape[0]:
                raise IndexError(f"frame_t {t_idx} out of range for T={arr.shape[0]}")
            bg = reporting.render_composite_rgb(arr[t_idx])
        elif arr.ndim == 4:
            if t_idx >= arr.shape[0]:
                raise IndexError(f"frame_t {t_idx} out of range for T={arr.shape[0]}")
            bg = reporting.render_composite_rgb(np.max(arr[t_idx], axis=0))
        elif arr.ndim == 5:
            bg = reporting.render_composite_rgb(arr, frame_t=t_idx)
        else:
            raise ValueError(f"Unsupported array shape {arr.shape} for render_tracks_rgb")

    canvas = np.array(bg, dtype=np.uint8, copy=True)
    h, w, _ = canvas.shape
    colors = _track_colors(tracks, "track")
    tail = int(tail_length) if tail_length is not None else None

    for trk, trk_rgb in zip(tracks, colors, strict=True):
        ordered = sorted(trk.spots, key=lambda s: s.frame)
        if frame_t is not None:
            pts = [s for s in ordered if s.frame <= t_idx]
            if tail is not None:
                pts = [s for s in pts if s.frame >= t_idx - tail]
        else:
            pts = ordered
        if not pts:
            continue

        for k in range(len(pts) - 1):
            x0, y0 = int(round(pts[k].x)), int(round(pts[k].y))
            x1, y1 = int(round(pts[k + 1].x)), int(round(pts[k + 1].y))
            _draw_line_rgb(canvas, x0, y0, x1, y1, trk_rgb)

        head = pts[-1]
        hx, hy = int(round(head.x)), int(round(head.y))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                py, px = hy + dy, hx + dx
                if 0 <= px < w and 0 <= py < h:
                    canvas[py, px] = trk_rgb

    return canvas

