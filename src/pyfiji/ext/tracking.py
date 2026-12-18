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
import itertools
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "Spot",
    "Track",
    "compute_msd",
    "detect_spots",
    "export_trackmate_xml",
    "export_tracks_csv",
    "link_tracks",
    "track_spots",
    "tracks_to_results_table",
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

    sigma = max(0.5, float(radius) / math.sqrt(float(arr.ndim)))
    with np.errstate(invalid="ignore", over="ignore"):
        if method == "log":
            resp = _log_response(arr, sigma)
        else:
            resp = _dog_response(arr, sigma)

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

    for qual, refined, _idx in candidates:
        if min_sep > 0.0 and kept_coords:
            too_close = False
            for kc in kept_coords:
                d2 = sum((a - b) ** 2 for a, b in zip(refined, kc, strict=False))
                if d2 < min_sep_sq:
                    too_close = True
                    break
            if too_close:
                continue

        kept_coords.append(refined)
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


def _rgb_plane_to_gray(plane: np.ndarray) -> np.ndarray:
    """Convert packed `uint32` `0xFFRRGGBB` plane to `float64` luminance."""
    u32 = np.asarray(plane, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.float64)
    g = ((u32 >> 8) & 0xFF).astype(np.float64)
    b = (u32 & 0xFF).astype(np.float64)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _unpack_frames(
    image: np.ndarray | ImagePlus,
    *,
    is_3d: bool,
) -> list[np.ndarray]:
    """Normalize NumPy `(Y,X)`, `(T,Y,X)`, `(Z,Y,X)`, `(T,Z,Y,X)` or `ImagePlus` to frame list."""
    if isinstance(image, ImagePlus):
        n_frames = int(image.n_frames)
        n_slices = int(image.n_slices)
        is_rgb = image.image_type == COLOR_RGB

        def _get_2d(t_idx: int, z_idx: int) -> np.ndarray:
            plane = image.plane(c=1, z=z_idx + 1, t=t_idx + 1)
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
) -> list[Spot]:
    """Detect bright 2D or 3D spots across a single image, volume, or time-lapse stack.

    Parameters
    ----------
    image:
        NumPy array of shape `(Y, X)`, `(T, Y, X)` (`is_3d=False`), `(Z, Y, X)`
        (`is_3d=True`), or `(T, Z, Y, X)`, or an `ImagePlus` instance.
    radius:
        Expected spot radius in pixels (> 0). Sets filter scale `sigma = max(0.5, radius / sqrt(d))`.
    threshold:
        Minimum filter response (`quality`) for a spot to be retained (>= 0).
    method:
        Detection filter: `"log"` (Laplacian of Gaussian) or `"dog"` (Difference of Gaussians).
    subpixel:
        Whether to refine peak coordinates with clamped 1D-per-axis quadratic interpolation.
    min_separation:
        Minimum Euclidean separation between detected spots in the same frame. Defaults to
        `max(1.0, float(radius))`.
    is_3d:
        Disambiguates 3D NumPy arrays `(Z, Y, X)` vs `(T, Y, X)` and single-frame Z-stacks
        in `ImagePlus`.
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

    if min_separation is None:
        min_sep = max(1.0, r_val)
    else:
        min_sep = float(min_separation)
        if not math.isfinite(min_sep) or min_sep < 0.0:
            raise ValueError(
                f"min_separation must be finite and >= 0; got {min_separation!r}"
            )

    frames = _unpack_frames(image, is_3d=bool(is_3d))
    spots: list[Spot] = []
    spot_id = 0
    for frame_idx, frame_arr in enumerate(frames):
        frame_hits = _detect_frame_spots(
            frame_arr,
            frame=frame_idx,
            radius=r_val,
            threshold=thr_val,
            method=method_norm,
            subpixel=bool(subpixel),
            min_sep=min_sep,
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


def _hungarian_rectangular(cost: np.ndarray) -> np.ndarray:
    """Solve min-cost rectangular linear assignment (`n <= m`) via potentials (`O(n^2 m)`).

    Returns an integer array `assign` of length `n` mapping row `i -> column assign[i]`.
    """
    n, m = cost.shape
    if n == 0:
        return np.empty(0, dtype=np.intp)
    if n > m:
        raise ValueError(f"Expected n <= m for rectangular LAP, got shape {cost.shape}")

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


def _spot_dist_sq(a: Spot, b: Spot) -> float:
    dx = b.x - a.x
    dy = b.y - a.y
    dz = b.z - a.z
    return dx * dx + dy * dy + dz * dz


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


def _build_track(track_id: int, spots: list[Spot]) -> Track:
    """Construct a `Track` with exact summary kinematics and MSD."""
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
        )
        trk.msd = compute_msd(trk)
        return trk

    duration = int(ordered[-1].frame - ordered[0].frame)
    displacement = math.sqrt(_spot_dist_sq(ordered[0], ordered[-1]))
    total_distance = 0.0
    max_speed = 0.0
    for k in range(len(ordered) - 1):
        s0 = ordered[k]
        s1 = ordered[k + 1]
        step_dist = math.sqrt(_spot_dist_sq(s0, s1))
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
    )
    trk.msd = compute_msd(trk)
    return trk


def link_tracks(
    spots: list[Spot],
    *,
    max_distance: float = 10.0,
    max_gap_frames: int = 0,
    max_gap_distance: float | None = None,
    min_track_length: int = 1,
) -> list[Track]:
    """Link `spots` across frames into optimal `Track` trajectories via LAP.

    Stage 1 performs optimal frame-to-frame linear assignment between consecutive frames
    within `max_distance`. Stage 2 (when `max_gap_frames > 0`) closes gaps up to
    `max_gap_frames` missing frames via segment end-to-start linear assignment within
    `max_gap_distance` (defaulting to `max_distance * (gap + 1)`).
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
        cur_xyz = np.array([[s.x, s.y, s.z] for s in cur_spots], dtype=np.float64)
        nxt_xyz = np.array([[s.x, s.y, s.z] for s in nxt_spots], dtype=np.float64)
        with np.errstate(invalid="ignore", over="ignore"):
            diff = cur_xyz[:, None, :] - nxt_xyz[None, :, :]
            d_sq = np.sum(diff * diff, axis=2)
        links = _solve_gated_lap(d_sq, max_d_sq, dummy_cost)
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
        end_frames = np.array([seg[-1].frame for seg in active_segments], dtype=np.int64)
        start_frames = np.array([seg[0].frame for seg in active_segments], dtype=np.int64)
        end_xyz = np.array(
            [[seg[-1].x, seg[-1].y, seg[-1].z] for seg in active_segments],
            dtype=np.float64,
        )
        start_xyz = np.array(
            [[seg[0].x, seg[0].y, seg[0].z] for seg in active_segments],
            dtype=np.float64,
        )

        # Missing frames `gap = start_frames[j] - end_frames[i] - 1`
        gaps = start_frames[None, :] - end_frames[:, None] - 1
        valid_gap = (gaps >= 1) & (gaps <= max_gap)

        if np.any(valid_gap):
            with np.errstate(invalid="ignore", over="ignore"):
                diff = end_xyz[:, None, :] - start_xyz[None, :, :]
                d_sq = np.sum(diff * diff, axis=2)
            if max_gd is not None:
                gate_sq: np.ndarray | float = np.where(valid_gap, max_gd * max_gd, -1.0)
                dummy_gap = max_gd * max_gd + 1.0
            else:
                limit = max_d * (np.maximum(gaps, 0) + 1.0)
                gate_sq = np.where(valid_gap, limit * limit, -1.0)
                max_limit = max_d * float(max_gap + 1)
                dummy_gap = max_limit * max_limit + 1.0

            gap_links = _solve_gated_lap(d_sq, gate_sq, dummy_gap)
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

    # Filter by min_track_length and build Track objects in deterministic order
    kept = [seg for seg in active_segments if len(seg) >= min_len]
    kept.sort(key=lambda seg: (seg[0].frame, seg[0].z, seg[0].y, seg[0].x, seg[0].id))

    return [_build_track(track_id, seg) for track_id, seg in enumerate(kept)]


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
) -> list[Track]:
    """Detect spots in `image` and link them into tracks in one call."""
    spots = detect_spots(
        image,
        radius=radius,
        threshold=threshold,
        method=method,
        subpixel=subpixel,
        is_3d=is_3d,
    )
    return link_tracks(
        spots,
        max_distance=max_distance,
        max_gap_frames=max_gap_frames,
        min_track_length=min_track_length,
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
