"""NOT A TRANSCRIPTION — cleanroom Layer-B cell/nuclei segmentation, cytoplasm partitioning, GLCM texture, and spatial point-pattern statistics.

Implemented in 100% pure NumPy and Python stdlib using only `pyfiji.ij1` types
(zero `PySide6`, `scipy`, or `skimage`):
  * `segment_nuclei` / `segment_nuclei_3d`: 2D and anisotropic 3D nuclear segmentation
    with Gaussian smoothing, Otsu/manual thresholding, Euclidean distance transform,
    regional-maxima peak suppression (`min_distance`), seeded watershed, and
    area/volume filtering with deterministic `1..N` (`int32`) relabeling.
  * `expand_labels`: exact Euclidean multi-source Voronoi label expansion bounded by
    `distance` and optional foreground `mask`.
  * `segment_cytoplasm` / `segment_cytoplasm_3d`: 2D Voronoi/watershed and anisotropic
    3D distance-watershed cytoplasm partitioning around segmented nuclei.
  * `measure_nuc_cyto_ratio` & `nuc_cyto_to_results_table`: nuclear-to-cytoplasmic
    translocation measurements and ImageJ `ResultsTable` export.
  * `glcm_features`: vectorized `np.bincount` Gray-Level Co-occurrence Matrix texture
    descriptors (`contrast`, `dissimilarity`, `homogeneity`, `asm`, `energy`,
    `correlation`, `entropy`).
  * `nearest_neighbor_distances`, `ripley_k`, `clark_evans_index`: 2D spatial point-pattern
    clustering and regularity analysis with border edge correction and Donnelly
    finite-window CSR expectation.
"""
from __future__ import annotations

import csv
import heapq
import itertools
import math
import os
import pathlib
import re
from collections import deque
from collections.abc import Sequence
from typing import Any, NamedTuple

import numpy as np

from pyfiji.ext import analysis3d
from pyfiji.ext._common import (
    scipy_ndimage as _scipy_ndimage,
    unpack_rgb_luminance as _unpack_rgb_luminance,
)
from pyfiji.ij1 import roi as roi_module
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "clark_evans_index",
    "expand_labels",
    "glcm_features",
    "measure_nuc_cyto_ratio",
    "measure_rois",
    "nearest_neighbor_distances",
    "nuc_cyto_to_results_table",
    "ripley_k",
    "segment_cytoplasm",
    "segment_cytoplasm_3d",
    "segment_nuclei",
    "segment_nuclei_3d",
]

_NEIGHBORS_8: tuple[tuple[int, int], ...] = (
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, -1),
    (0, 1),
    (1, -1),
    (1, 0),
    (1, 1),
)


def _to_2d_float_array(
    image: ImagePlus | np.ndarray,
    name: str = "image",
    *,
    hint_3d: str | None = None,
) -> np.ndarray:
    """Extract a 2D `float64` array from a NumPy array or `ImagePlus`."""
    if isinstance(image, ImagePlus):
        plane = image.plane()
        if image.image_type == COLOR_RGB:
            arr = _unpack_rgb_luminance(plane)
        else:
            arr = np.asarray(plane, dtype=np.float64)
    else:
        raw = np.asarray(image)
        if raw.ndim == 3 and raw.shape[2] in (3, 4):
            rgb = raw[..., :3].astype(np.float64)
            arr = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        else:
            arr = raw.astype(np.float64, copy=False)

    if arr.ndim != 2:
        suffix = (
            f" (for 3-D volumes, use {hint_3d})"
            if hint_3d is not None and arr.ndim == 3
            else ""
        )
        raise ValueError(f"{name} must be a 2-D (H, W) image; got shape {arr.shape}{suffix}")
    return np.ascontiguousarray(arr, dtype=np.float64)


def _to_label_array(
    labels: ImagePlus | np.ndarray,
    name: str = "labels",
    *,
    hint_3d: str | None = None,
) -> np.ndarray:
    """Extract a 2D `int32` label array from a NumPy array or `ImagePlus`."""
    if isinstance(labels, ImagePlus):
        raw = np.asarray(labels.plane())
    else:
        raw = np.asarray(labels)
    if raw.ndim != 2:
        suffix = (
            f" (for 3-D volumes, use {hint_3d})"
            if hint_3d is not None and raw.ndim == 3
            else ""
        )
        raise ValueError(f"{name} must be a 2-D (H, W) array; got shape {raw.shape}{suffix}")
    if np.issubdtype(raw.dtype, np.integer):
        out = raw.astype(np.int32, copy=False)
    elif np.issubdtype(raw.dtype, np.bool_):
        out = raw.astype(np.int32)
    else:
        if not np.isfinite(raw).all():
            raise ValueError(f"{name} must contain only finite values")
        out = np.rint(raw).astype(np.int32)
    if np.any(out < 0):
        raise ValueError(f"{name} must contain non-negative integer labels")
    return np.ascontiguousarray(out, dtype=np.int32)


def _to_bool_mask(
    mask: ImagePlus | np.ndarray,
    expected_shape: tuple[int, int],
    name: str = "mask",
) -> np.ndarray:
    """Extract and validate a 2D boolean mask matching `expected_shape`."""
    if isinstance(mask, ImagePlus):
        raw = np.asarray(mask.plane())
    else:
        raw = np.asarray(mask)
    if raw.shape != expected_shape:
        raise ValueError(
            f"{name} shape {raw.shape} does not match expected shape {expected_shape}"
        )
    return np.ascontiguousarray(raw != 0, dtype=bool)


def _scipy_gaussian_blur(
    arr: np.ndarray,
    sigma: float | tuple[float, ...],
    radius: int | tuple[int, ...],
) -> np.ndarray | None:
    """Use the NumPy kernel extent even when SciPy would round its radius down."""
    ndimage = _scipy_ndimage()
    if ndimage is None or not hasattr(ndimage, "gaussian_filter"):
        return None
    arr_f64 = np.asarray(arr, dtype=np.float64)
    try:
        result = ndimage.gaussian_filter(arr_f64, sigma=sigma, mode="mirror", radius=radius)
    except TypeError as exc:
        if "radius" not in str(exc):  # Only fall back for SciPy without radius support.
            raise
        return None
    out = np.asarray(result, dtype=np.float64)
    # Every output sample of a separable non-negative Gaussian with radius r is a
    # convex combination of its local (2r + 1) mirror window; clamping to local box
    # extrema eliminates floating-point kernel-sum overshoot in constant neighborhoods.
    if hasattr(ndimage, "minimum_filter") and hasattr(ndimage, "maximum_filter"):
        radii = (radius,) * arr_f64.ndim if isinstance(radius, int) else tuple(radius)
        win = tuple(2 * int(r) + 1 for r in radii)
        lo = np.asarray(ndimage.minimum_filter(arr_f64, size=win, mode="mirror"), dtype=np.float64)
        hi = np.asarray(ndimage.maximum_filter(arr_f64, size=win, mode="mirror"), dtype=np.float64)
        out = np.clip(out, lo, hi)
    return out


def _gaussian_blur_numpy(
    arr: np.ndarray, sigmas: tuple[float, ...], radii: tuple[int, ...]
) -> np.ndarray:
    """Use ndimage's kernel normalization and centered difference accumulation."""
    cur = np.array(arr, dtype=np.float64, copy=True)
    is_finite = bool(np.isfinite(cur).all())
    for axis, (sigma, radius) in enumerate(zip(sigmas, radii, strict=True)):
        length = cur.shape[axis]
        if sigma <= 1e-15 or length <= 1:
            continue
        coords = np.arange(-radius, radius + 1, dtype=np.float64)
        kernel = np.exp((-0.5 / (sigma * sigma)) * coords**2)
        kernel /= kernel.sum()

        lines = np.moveaxis(cur, axis, 0)
        pads = [(radius, radius)] + [(0, 0)] * (cur.ndim - 1)
        padded = np.pad(lines, pads, mode="reflect" if length > radius else "edge")
        with np.errstate(invalid="ignore", over="ignore"):
            if is_finite:
                delta = np.zeros_like(lines)
                for i in range(radius):
                    j = 2 * radius - i
                    # Scale each term before subtracting so constant neighborhoods
                    # cancel to exact 0.0 without overflowing on extreme inputs (~1e308).
                    w_i = kernel[i]
                    center_term = w_i * lines
                    delta += (w_i * padded[i : i + length] - center_term) + (
                        w_i * padded[j : j + length] - center_term
                    )
                out = lines + delta
            else:
                out = kernel[radius] * lines
                for i in range(radius):
                    j = 2 * radius - i
                    out += kernel[i] * (padded[i : i + length] + padded[j : j + length])
        cur = np.moveaxis(out, 0, axis)
    return cur


def _gaussian_blur_2d(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Separable 2D Gaussian blur with reflect boundary padding."""
    if sigma <= 0.0 or arr.size == 0:
        return np.array(arr, dtype=np.float64, copy=True)
    vmin = float(arr.min())
    vmax = float(arr.max())
    # Preserve equality at a strict foreground threshold on both backends.
    if vmin == vmax:
        return np.full(arr.shape, arr.flat[0], dtype=np.float64)

    radius = max(1, int(math.ceil(4.0 * sigma)))
    h, w = arr.shape
    is_finite = bool(np.isfinite(arr).all())
    if h > radius and w > radius and is_finite:
        out = _scipy_gaussian_blur(arr, sigma, radius)
        if out is not None:
            return out
    return _gaussian_blur_numpy(arr, (sigma, sigma), (radius, radius))


def _otsu_threshold(arr: np.ndarray, nbins: int = 256) -> float:
    """Compute Otsu's between-class variance threshold on a finite 2D array."""
    vals = arr[np.isfinite(arr)]
    if vals.size == 0:
        return 0.0
    vmin = float(np.min(vals))
    vmax = float(np.max(vals))
    if vmax <= vmin:
        return vmin

    hist, bin_edges = np.histogram(vals, bins=nbins, range=(vmin, vmax))
    counts = hist.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    total_weight = float(np.sum(counts))
    if total_weight <= 0.0:
        return vmin

    weight1 = np.cumsum(counts)
    weight2 = total_weight - weight1

    # Split points between bin `i` and `i + 1` (for i = 0 .. nbins - 2)
    w1 = weight1[:-1]
    w2 = weight2[:-1]
    valid = (w1 > 0.0) & (w2 > 0.0)
    if not np.any(valid):
        return 0.5 * (vmin + vmax)

    mean1_num = np.cumsum(counts * bin_centers)
    total_sum = float(mean1_num[-1])
    mu1 = np.zeros(nbins - 1, dtype=np.float64)
    mu2 = np.zeros(nbins - 1, dtype=np.float64)
    mu1[valid] = mean1_num[:-1][valid] / w1[valid]
    mu2[valid] = (total_sum - mean1_num[:-1][valid]) / w2[valid]

    between_var = np.zeros(nbins - 1, dtype=np.float64)
    between_var[valid] = w1[valid] * w2[valid] * (mu1[valid] - mu2[valid]) ** 2

    max_var = float(np.max(between_var))
    if max_var <= 0.0:
        return 0.5 * (vmin + vmax)
    best_indices = np.nonzero(between_var >= max_var * (1.0 - 1e-12))[0]
    return float(np.mean(bin_edges[best_indices + 1]))


def _fh_1d_feature_col(
    f_col: list[float],
    n: int,
    inf_val: float,
    v: list[int],
    z: list[float],
) -> tuple[list[float], list[int]]:
    """Felzenszwalb-Huttenlocher 1D parabolic lower envelope returning `(sq_dist, nearest_row)`."""
    k = -1
    for q in range(n):
        fq = f_col[q]
        if fq >= inf_val:
            continue
        fq_plus = fq + q * q
        if k < 0:
            k = 0
            v[0] = q
            z[0] = -inf_val
            z[1] = inf_val
            continue
        while True:
            r = v[k]
            s = (fq_plus - (f_col[r] + r * r)) / (2.0 * (q - r))
            if s <= z[k]:
                k -= 1
            else:
                break
        k += 1
        v[k] = q
        z[k] = s
        z[k + 1] = inf_val

    out_d2 = [0.0] * n
    out_src = [0] * n
    k = 0
    for p in range(n):
        while z[k + 1] < p:
            k += 1
        vk = v[k]
        dp = p - vk
        out_d2[p] = float(dp * dp) + f_col[vk]
        out_src[p] = vk
    return out_d2, out_src


def _voronoi_edt_2d(seed_mask_or_labels: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact 2D Euclidean squared distance and nearest-seed `(src_y, src_x)` coordinates.

    For `seed_mask = (seed_mask_or_labels != 0)`:
      - `sq_dist[y, x]` is exact squared Euclidean distance to the closest seed pixel.
      - `src_y[y, x]`, `src_x[y, x]` give the coordinates of that closest seed pixel.
    """
    seed_mask = seed_mask_or_labels != 0
    h, w = seed_mask.shape
    if h == 0 or w == 0 or not np.any(seed_mask):
        return (
            np.full((h, w), np.inf, dtype=np.float64),
            np.full((h, w), -1, dtype=np.int32),
            np.full((h, w), -1, dtype=np.int32),
        )

    inf_val = float((h * h + w * w) * 4 + 100)

    # Pass 1 (horizontal, vectorized): nearest seed column on the same row.
    xs = np.arange(w, dtype=np.int32)[None, :]
    left_x = np.maximum.accumulate(np.where(seed_mask, xs, -1), axis=1)
    right_x = np.minimum.accumulate(np.where(seed_mask[:, ::-1], xs[:, ::-1], w), axis=1)[:, ::-1]
    dl = np.where(left_x >= 0, xs - left_x, w + 1)
    dr = np.where(right_x < w, right_x - xs, w + 1)
    choose_left = (left_x >= 0) & ((right_x >= w) | (dl <= dr))
    row_src_x = np.where(choose_left, left_x, np.where(right_x < w, right_x, -1)).astype(np.int32)
    f1 = np.where(row_src_x >= 0, (xs - row_src_x).astype(np.float64) ** 2, inf_val)

    if h == 1:
        src_y = np.zeros((1, w), dtype=np.int32)
        return f1, src_y, row_src_x

    # Pass 2 (vertical): 1D parabolic lower envelope per column.
    sq_dist = np.empty((h, w), dtype=np.float64)
    src_y = np.empty((h, w), dtype=np.int32)
    v = [0] * h
    z = [0.0] * (h + 1)
    cols = f1.T.tolist()

    for j in range(w):
        col = cols[j]
        if max(col) == 0.0:
            sq_dist[:, j] = 0.0
            src_y[:, j] = np.arange(h, dtype=np.int32)
            continue
        out_d2, out_src = _fh_1d_feature_col(col, h, inf_val, v, z)
        sq_dist[:, j] = out_d2
        src_y[:, j] = out_src

    col_idx = np.arange(w, dtype=np.int32)[None, :]
    src_x = row_src_x[src_y, col_idx]
    return sq_dist, src_y, src_x


def _edt_2d(fg: np.ndarray) -> np.ndarray:
    """Compute exact 2D Euclidean distance transform of foreground `fg` to background `~fg`."""
    if fg.size == 0 or not np.any(fg):
        return np.zeros(fg.shape, dtype=np.float64)
    if np.all(fg):
        return np.full(fg.shape, np.inf, dtype=np.float64)
    ndimage = _scipy_ndimage()
    if ndimage is not None and hasattr(ndimage, "distance_transform_edt"):
        return np.asarray(ndimage.distance_transform_edt(fg), dtype=np.float64)
    sq_dist, _, _ = _voronoi_edt_2d(~fg)
    return np.sqrt(np.maximum(sq_dist, 0.0))


def _label_objects_2d(mask: np.ndarray, *, connectivity: int = 8) -> tuple[np.ndarray, int]:
    """Deterministic 2D connected components labeling (`1..N`, raster order)."""
    fg = np.asarray(mask, dtype=bool)
    h, w = fg.shape
    if h == 0 or w == 0 or not np.any(fg):
        return np.zeros((h, w), dtype=np.int32), 0

    padded = np.pad(fg, ((0, 0), (1, 1)), mode="constant", constant_values=False)
    diff = np.diff(padded.astype(np.int8), axis=1)
    run_y, run_xs = np.nonzero(diff == 1)
    _, run_xe = np.nonzero(diff == -1)

    n_runs = int(run_y.size)
    if n_runs == 0:
        return np.zeros((h, w), dtype=np.int32), 0

    parent = list(range(n_runs))

    def _find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: int, b: int) -> None:
        ra = _find(a)
        rb = _find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    ys_list = run_y.tolist()
    xs_list = run_xs.tolist()
    xe_list = run_xe.tolist()

    row_start = [-1] * h
    row_end = [-1] * h
    for idx, y_val in enumerate(ys_list):
        if row_start[y_val] < 0:
            row_start[y_val] = idx
        row_end[y_val] = idx + 1

    diag = connectivity == 8
    for y_val in range(1, h):
        s1, e1 = row_start[y_val - 1], row_end[y_val - 1]
        s2, e2 = row_start[y_val], row_end[y_val]
        if s1 < 0 or s2 < 0:
            continue
        i, j = s1, s2
        if diag:
            while i < e1 and j < e2:
                xs1, xe1 = xs_list[i], xe_list[i]
                xs2, xe2 = xs_list[j], xe_list[j]
                if xs1 <= xe2 and xs2 <= xe1:
                    _union(i, j)
                if xe1 < xe2:
                    i += 1
                else:
                    j += 1
        else:
            while i < e1 and j < e2:
                xs1, xe1 = xs_list[i], xe_list[i]
                xs2, xe2 = xs_list[j], xe_list[j]
                if xs1 < xe2 and xs2 < xe1:
                    _union(i, j)
                if xe1 <= xe2:
                    i += 1
                else:
                    j += 1

    root_to_label: dict[int, int] = {}
    run_labels = [0] * n_runs
    next_label = 0
    for i in range(n_runs):
        root = _find(i)
        lbl = root_to_label.get(root)
        if lbl is None:
            next_label += 1
            lbl = next_label
            root_to_label[root] = lbl
        run_labels[i] = lbl

    delta = np.zeros((h, w + 1), dtype=np.int32)
    delta[run_y, run_xs] = np.asarray(run_labels, dtype=np.int32)
    delta[run_y, run_xe] = -np.asarray(run_labels, dtype=np.int32)
    labels = np.cumsum(delta[:, :w], axis=1, dtype=np.int32)
    return labels, next_label


def _regional_maxima_2d(edt: np.ndarray, fg: np.ndarray) -> np.ndarray:
    """Identify true 8-connected regional maxima inside `fg` without false plateau edges."""
    h, w = edt.shape
    padded = np.pad(edt, 1, mode="constant", constant_values=-np.inf)
    max_nb = np.full_like(edt, -np.inf)
    for dy, dx in _NEIGHBORS_8:
        max_nb = np.maximum(max_nb, padded[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w])

    # Any foreground pixel strictly lower than an 8-neighbor cannot be a regional max.
    non_max = fg & (edt < max_nb)
    if np.any(non_max):
        # Propagate non_max across equal-valued 8-connected plateaus.
        equal_plateau = fg & (edt == max_nb)
        if np.any(equal_plateau):
            non_max_list = non_max.tolist()
            eq_list = equal_plateau.tolist()
            edt_list = edt.tolist()
            q: deque[tuple[int, int]] = deque()
            ys_eq, xs_eq = np.nonzero(equal_plateau)
            for y0, x0 in zip(ys_eq.tolist(), xs_eq.tolist(), strict=False):
                val = edt_list[y0][x0]
                for dy, dx in _NEIGHBORS_8:
                    ny, nx = y0 + dy, x0 + dx
                    if 0 <= ny < h and 0 <= nx < w and non_max_list[ny][nx] and edt_list[ny][nx] == val:
                        non_max_list[y0][x0] = True
                        q.append((y0, x0))
                        break
            while q:
                cy, cx = q.popleft()
                val = edt_list[cy][cx]
                for dy, dx in _NEIGHBORS_8:
                    ny, nx = cy + dy, cx + dx
                    if (
                        0 <= ny < h
                        and 0 <= nx < w
                        and not non_max_list[ny][nx]
                        and eq_list[ny][nx]
                        and edt_list[ny][nx] == val
                    ):
                        non_max_list[ny][nx] = True
                        q.append((ny, nx))
            non_max = np.asarray(non_max_list, dtype=bool)

    return fg & (edt > 0.0) & (~non_max)


def _select_separated_peaks(
    reg_max: np.ndarray,
    edt: np.ndarray,
    min_distance: float,
) -> np.ndarray:
    """Group regional-maximum plateaus and suppress peaks dominated or closer than `min_distance`."""
    peak_labels, n_peaks = _label_objects_2d(reg_max, connectivity=8)
    if n_peaks == 0:
        return peak_labels

    h, w = edt.shape
    ys, xs = np.nonzero(peak_labels)
    lbls = peak_labels[ys, xs]
    vals = edt[ys, xs]

    counts = np.bincount(lbls, minlength=n_peaks + 1)
    sum_y = np.bincount(lbls, weights=ys, minlength=n_peaks + 1)
    sum_x = np.bincount(lbls, weights=xs, minlength=n_peaks + 1)
    max_val = np.zeros(n_peaks + 1, dtype=np.float64)
    np.maximum.at(max_val, lbls, vals)

    r_lim = int(math.ceil(min_distance)) if min_distance > 0.0 else 0
    min_d2 = float(min_distance) ** 2 if min_distance > 0.0 else 0.0

    candidates: list[tuple[float, float, float, int]] = []
    for pid in range(1, n_peaks + 1):
        c = float(counts[pid])
        if c <= 0.0:
            continue
        cy = float(sum_y[pid] / c)
        cx = float(sum_x[pid] / c)
        pval = float(max_val[pid])
        # Reject discrete diagonal saddle bumps dominated by a higher EDT pixel within min_distance.
        if r_lim > 0:
            y0 = max(0, int(math.floor(cy)) - r_lim)
            y1 = min(h, int(math.ceil(cy)) + r_lim + 1)
            x0 = max(0, int(math.floor(cx)) - r_lim)
            x1 = min(w, int(math.ceil(cx)) + r_lim + 1)
            patch = edt[y0:y1, x0:x1]
            py, px = np.ogrid[y0:y1, x0:x1]
            in_disk = ((py - cy) ** 2 + (px - cx) ** 2) < min_d2
            if np.any(patch[in_disk] > pval + 1e-12):
                continue
        candidates.append((-pval, cy, cx, pid))
    candidates.sort()

    accepted: list[tuple[float, float]] = []
    remap = np.zeros(n_peaks + 1, dtype=np.int32)
    next_id = 0

    for _, cy, cx, pid in candidates:
        if min_d2 > 0.0:
            too_close = False
            for ay, ax in accepted:
                if (cy - ay) ** 2 + (cx - ax) ** 2 < min_d2:
                    too_close = True
                    break
            if too_close:
                continue
        next_id += 1
        remap[pid] = next_id
        accepted.append((cy, cx))

    return remap[peak_labels]


def _watershed_2d(fg: np.ndarray, edt: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    """8-connected heap-seeded watershed over `-edt` inside `fg`."""
    h, w = fg.shape
    stride = w + 2
    fg_pad = np.pad(fg, 1, mode="constant", constant_values=False).ravel().tolist()
    edt_pad = np.pad(edt, 1, mode="constant", constant_values=0.0).ravel().tolist()
    lbl_pad = np.pad(seeds, 1, mode="constant", constant_values=0).ravel().tolist()
    queued = [bool(v) for v in lbl_pad]

    deltas = tuple(dy * stride + dx for dy, dx in _NEIGHBORS_8)
    heap: list[tuple[float, int, int, int]] = []
    counter = itertools.count()
    heappush = heapq.heappush
    heappop = heapq.heappop

    sy, sx = np.nonzero(seeds)
    for y0, x0 in zip(sy.tolist(), sx.tolist(), strict=False):
        s_idx = (y0 + 1) * stride + (x0 + 1)
        s_lbl = lbl_pad[s_idx]
        for d in deltas:
            n_idx = s_idx + d
            if fg_pad[n_idx] and not queued[n_idx]:
                queued[n_idx] = True
                heappush(heap, (-edt_pad[n_idx], next(counter), n_idx, s_lbl))

    while heap:
        _, _, idx, lbl = heappop(heap)
        if lbl_pad[idx] != 0:
            continue
        lbl_pad[idx] = lbl
        for d in deltas:
            n_idx = idx + d
            if fg_pad[n_idx] and not queued[n_idx]:
                queued[n_idx] = True
                heappush(heap, (-edt_pad[n_idx], next(counter), n_idx, lbl))

    return np.asarray(lbl_pad, dtype=np.int32).reshape(h + 2, w + 2)[1:-1, 1:-1]


def _relabel_deterministic(labels: np.ndarray) -> np.ndarray:
    """Relabel positive integer labels deterministically `1..N` in raster order."""
    if labels.size == 0 or not np.any(labels > 0):
        return np.zeros(labels.shape, dtype=np.int32)
    flat = labels.ravel()
    pos_idx = np.flatnonzero(flat > 0)
    pos_vals = flat[pos_idx]
    max_lbl = int(np.max(pos_vals))
    first_pos = np.full(max_lbl + 1, flat.size + 1, dtype=np.int64)
    np.minimum.at(first_pos, pos_vals, pos_idx)
    present = np.nonzero(first_pos[1:] <= flat.size)[0] + 1
    ordered = present[np.argsort(first_pos[present], kind="mergesort")]
    remap = np.zeros(max_lbl + 1, dtype=np.int32)
    remap[ordered] = np.arange(1, len(ordered) + 1, dtype=np.int32)
    return remap[labels]


def segment_nuclei(
    image: ImagePlus | np.ndarray,
    *,
    min_distance: int = 5,
    threshold: float | None = None,
    sigma: float = 1.0,
    min_area: int = 10,
    max_area: int | None = None,
) -> np.ndarray:
    """Segment touching 2D nuclei using smoothing, Otsu thresholding, EDT, and watershed.

    Parameters
    ----------
    image:
        2D `(H, W)` grayscale `np.ndarray` or `ImagePlus`.
    min_distance:
        Minimum Euclidean separation (in pixels) between distinct nuclear peak seeds.
    threshold:
        Foreground threshold (`smoothed > threshold`). Computed via Otsu when `None`.
    sigma:
        Gaussian smoothing sigma (`0` disables smoothing).
    min_area:
        Minimum component area in pixels to keep.
    max_area:
        Optional maximum component area in pixels (`None` for no upper bound).

    Returns
    -------
    labels:
        `int32` array of shape `(H, W)` with `0` background and deterministic `1..N`
        nuclear labels.
    """
    arr = _to_2d_float_array(image, "image", hint_3d="segment_nuclei_3d")
    min_dist = float(min_distance)
    sig = float(sigma)
    min_a = int(min_area)
    max_a = None if max_area is None else int(max_area)

    if not math.isfinite(min_dist) or min_dist < 0.0:
        raise ValueError(f"min_distance must be finite and >= 0; got {min_distance!r}")
    if not math.isfinite(sig) or sig < 0.0:
        raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")
    if min_a < 0:
        raise ValueError(f"min_area must be >= 0; got {min_area!r}")
    if max_a is not None and max_a < min_a:
        raise ValueError(f"max_area ({max_a}) must be >= min_area ({min_a})")

    if arr.shape[0] == 0 or arr.shape[1] == 0:
        return np.zeros(arr.shape, dtype=np.int32)

    smoothed = _gaussian_blur_2d(arr, sig) if sig > 0.0 else arr
    thresh = _otsu_threshold(smoothed) if threshold is None else float(threshold)
    fg = smoothed > thresh
    if not np.any(fg):
        return np.zeros(arr.shape, dtype=np.int32)

    if np.all(fg):
        area = int(fg.size)
        if area >= min_a and (max_a is None or area <= max_a):
            return np.ones(arr.shape, dtype=np.int32)
        return np.zeros(arr.shape, dtype=np.int32)

    edt = _edt_2d(fg)
    reg_max = _regional_maxima_2d(edt, fg)
    seeds = _select_separated_peaks(reg_max, edt, min_dist)
    if not np.any(seeds):
        return np.zeros(arr.shape, dtype=np.int32)

    raw_labels = _watershed_2d(fg, edt, seeds)

    # Filter components by [min_area, max_area]
    max_lbl = int(np.max(raw_labels))
    counts = np.bincount(raw_labels.ravel(), minlength=max_lbl + 1)
    keep = np.zeros(max_lbl + 1, dtype=bool)
    for lbl in range(1, max_lbl + 1):
        c = int(counts[lbl])
        if c >= min_a and (max_a is None or c <= max_a):
            keep[lbl] = True
    filtered = np.where(keep[raw_labels], raw_labels, 0)
    return _relabel_deterministic(filtered)


_NEIGHBORS_6_3D: tuple[tuple[int, int, int], ...] = (
    (-1, 0, 0),
    (1, 0, 0),
    (0, -1, 0),
    (0, 1, 0),
    (0, 0, -1),
    (0, 0, 1),
)

_NEIGHBORS_26_3D: tuple[tuple[int, int, int], ...] = tuple(
    (dz, dy, dx)
    for dz in (-1, 0, 1)
    for dy in (-1, 0, 1)
    for dx in (-1, 0, 1)
    if (dz, dy, dx) != (0, 0, 0)
)


def _validate_voxel_size_3d(voxel_size: Any) -> tuple[float, float, float]:
    """Validate 3-element physical voxel size `(vz, vy, vx)`."""
    if (
        isinstance(voxel_size, (str, bytes))
        or not isinstance(voxel_size, Sequence)
        or len(voxel_size) != 3
    ):
        raise ValueError(f"voxel_size must be a 3-tuple (vz, vy, vx); got {voxel_size!r}")
    out: list[float] = []
    for entry in voxel_size:
        if isinstance(entry, (bool, np.bool_)):
            raise ValueError(f"voxel_size entries cannot be bool; got {voxel_size!r}")
        val = float(entry)
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"voxel_size entries must be finite and > 0; got {voxel_size!r}")
        out.append(val)
    return (out[0], out[1], out[2])


def _to_3d_float_array_and_voxel_size(
    volume: ImagePlus | np.ndarray,
    voxel_size: tuple[float, float, float],
    name: str = "volume",
) -> tuple[np.ndarray, tuple[float, float, float]]:
    """Extract a 3D `(Z, H, W)` `float64` array and resolve effective `voxel_size`."""
    vox = _validate_voxel_size_3d(voxel_size)
    if isinstance(volume, ImagePlus):
        n_t, n_z, n_c, h, w = volume.planes.shape
        t_idx = max(0, min(n_t - 1, int(getattr(volume, "frame", 1)) - 1)) if n_t > 0 else 0
        c_idx = max(0, min(n_c - 1, int(getattr(volume, "channel", 1)) - 1)) if n_c > 0 else 0
        if n_z == 0 or h == 0 or w == 0 or n_t == 0 or n_c == 0:
            arr = np.zeros((n_z, h, w), dtype=np.float64)
        else:
            is_rgb = volume.image_type == COLOR_RGB
            planes = [
                _unpack_rgb_luminance(volume.planes.plane(t_idx, z, c_idx))
                if is_rgb
                else np.asarray(volume.planes.plane(t_idx, z, c_idx), dtype=np.float64)
                for z in range(n_z)
            ]
            arr = np.ascontiguousarray(np.stack(planes, axis=0), dtype=np.float64)

        if vox == (1.0, 1.0, 1.0) and volume.calibration is not None and volume.calibration.scaled():
            from pyfiji.ext import volumes as _volumes

            cal = volume.calibration
            (raw_vz, raw_vy, raw_vx), _ = _volumes._spatial_calibration(cal, z_active=True)
            vz = raw_vz if math.isfinite(raw_vz) and raw_vz > 0.0 else 1.0
            vy = raw_vy if math.isfinite(raw_vy) and raw_vy > 0.0 else 1.0
            vx = raw_vx if math.isfinite(raw_vx) and raw_vx > 0.0 else 1.0
            vox = (vz, vy, vx)
        return arr, vox

    raw = np.asarray(volume)
    if raw.ndim != 3:
        raise ValueError(f"{name} must be a 3-D (Z, H, W) volume; got shape {raw.shape}")
    return np.ascontiguousarray(raw, dtype=np.float64), vox


def _to_3d_label_array(
    labels: ImagePlus | np.ndarray,
    name: str = "nuclei_labels",
) -> np.ndarray:
    """Extract a 3D `(Z, H, W)` non-negative `int32` label volume."""
    if isinstance(labels, ImagePlus):
        n_t, n_z, n_c, h, w = labels.planes.shape
        t_idx = max(0, min(n_t - 1, int(getattr(labels, "frame", 1)) - 1)) if n_t > 0 else 0
        c_idx = max(0, min(n_c - 1, int(getattr(labels, "channel", 1)) - 1)) if n_c > 0 else 0
        if n_z == 0 or h == 0 or w == 0 or n_t == 0 or n_c == 0:
            raw = np.zeros((n_z, h, w), dtype=np.int32)
        else:
            raw = np.stack(
                [np.asarray(labels.planes.plane(t_idx, z, c_idx)) for z in range(n_z)],
                axis=0,
            )
    else:
        raw = np.asarray(labels)

    if raw.ndim != 3:
        raise ValueError(f"{name} must be a 3-D (Z, H, W) array; got shape {raw.shape}")
    if np.issubdtype(raw.dtype, np.integer):
        out = raw.astype(np.int32, copy=False)
    elif np.issubdtype(raw.dtype, np.bool_):
        out = raw.astype(np.int32)
    else:
        if not np.isfinite(raw).all():
            raise ValueError(f"{name} must contain only finite values")
        out = np.rint(raw).astype(np.int32)
    if np.any(out < 0):
        raise ValueError(f"{name} must contain non-negative integer labels")
    return np.ascontiguousarray(out, dtype=np.int32)


def _normalize_sigma_3d(
    sigma: Any,
    voxel_size: tuple[float, float, float],
) -> tuple[float, float, float]:
    """Validate and resolve 3D Gaussian sigma to voxel-unit `(sz, sy, sx)`."""
    if isinstance(sigma, (bool, np.bool_)):
        raise ValueError(f"sigma cannot be bool; got {sigma!r}")
    if isinstance(sigma, (int, float, np.number)):
        s = float(sigma)
        if not math.isfinite(s) or s < 0.0:
            raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")
        if s == 0.0:
            return (0.0, 0.0, 0.0)
        vz, vy, vx = voxel_size
        min_v = min(vz, vy, vx)
        return (s * min_v / vz, s * min_v / vy, s * min_v / vx)
    if isinstance(sigma, Sequence) and not isinstance(sigma, (str, bytes)) and len(sigma) == 3:
        vals: list[float] = []
        for entry in sigma:
            if isinstance(entry, (bool, np.bool_)):
                raise ValueError(f"sigma entries cannot be bool; got {sigma!r}")
            v = float(entry)
            if not math.isfinite(v) or v < 0.0:
                raise ValueError(f"sigma entries must be finite and >= 0; got {sigma!r}")
            vals.append(v)
        return (vals[0], vals[1], vals[2])
    raise ValueError(
        f"sigma must be a non-negative float or 3-tuple (sz, sy, sx); got {sigma!r}"
    )


def _gaussian_blur_3d(
    arr: np.ndarray,
    sigmas: tuple[float, float, float],
) -> np.ndarray:
    """Separable anisotropic 3D Gaussian blur in pure NumPy (with optional SciPy fast path)."""
    if arr.size == 0 or all(s <= 0.0 for s in sigmas):
        return np.array(arr, dtype=np.float64, copy=True)
    vmin = float(arr.min())
    vmax = float(arr.max())
    if vmin == vmax:
        return np.full(arr.shape, arr.flat[0], dtype=np.float64)

    radii = tuple(max(1, int(math.ceil(4.0 * s))) if s > 0.0 else 0 for s in sigmas)
    is_finite = bool(np.isfinite(arr).all())
    can_use_scipy = is_finite and all(
        r == 0 or arr.shape[ax] > r for ax, r in enumerate(radii)
    )
    if can_use_scipy:
        out = _scipy_gaussian_blur(arr, sigmas, radii)
        if out is not None:
            return out
    return _gaussian_blur_numpy(arr, sigmas, radii)


def _fg_bbox_3d(fg: np.ndarray) -> tuple[int, int, int, int, int, int]:
    """Return tight `(z0, z1, y0, y1, x0, x1)` bounding box of a non-empty 3D boolean mask."""
    z_any = np.any(fg, axis=(1, 2))
    y_any = np.any(fg, axis=(0, 2))
    x_any = np.any(fg, axis=(0, 1))
    d, h, w = fg.shape
    z0 = int(np.argmax(z_any))
    z1 = d - int(np.argmax(z_any[::-1]))
    y0 = int(np.argmax(y_any))
    y1 = h - int(np.argmax(y_any[::-1]))
    x0 = int(np.argmax(x_any))
    x1 = w - int(np.argmax(x_any[::-1]))
    return z0, z1, y0, y1, x0, x1


def _regional_maxima_3d(edt: np.ndarray, fg: np.ndarray) -> np.ndarray:
    """Identify true 26-connected regional maxima inside 3D `fg` without false plateau edges."""
    if fg.size == 0 or not np.any(fg):
        return np.zeros(fg.shape, dtype=bool)

    z0, z1, y0, y1, x0, x1 = _fg_bbox_3d(fg)
    sub_fg = fg[z0:z1, y0:y1, x0:x1]
    sub_edt = edt[z0:z1, y0:y1, x0:x1]
    sz, sy, sx = sub_edt.shape

    padded = np.pad(sub_edt, 1, mode="constant", constant_values=-np.inf)
    max_nb = np.full_like(sub_edt, -np.inf)
    for dz, dy, dx in _NEIGHBORS_26_3D:
        np.maximum(
            max_nb,
            padded[1 + dz : 1 + dz + sz, 1 + dy : 1 + dy + sy, 1 + dx : 1 + dx + sx],
            out=max_nb,
        )

    non_max = sub_fg & (sub_edt < max_nb)
    if np.any(non_max):
        eq_plateau = sub_fg & (sub_edt == max_nb)
        if np.any(eq_plateau):
            pz, py, px = sz + 2, sy + 2, sx + 2
            sy_p = px
            sz_p = py * px
            deltas = tuple(dz * sz_p + dy * sy_p + dx for dz, dy, dx in _NEIGHBORS_26_3D)

            nm_pad = np.pad(non_max, 1, mode="constant", constant_values=False)
            eq_pad = np.pad(eq_plateau, 1, mode="constant", constant_values=False)
            edt_pad = np.pad(sub_edt, 1, mode="constant", constant_values=-np.inf).ravel()

            nm_ba = bytearray(nm_pad.astype(np.uint8, copy=False).ravel().tobytes())
            eq_ba = bytearray(eq_pad.astype(np.uint8, copy=False).ravel().tobytes())
            edt_mv = memoryview(edt_pad)

            q: deque[int] = deque()
            ez, ey, ex = np.nonzero(eq_plateau)
            for zi, yi, xi in zip(ez.tolist(), ey.tolist(), ex.tolist(), strict=False):
                idx = (zi + 1) * sz_p + (yi + 1) * sy_p + (xi + 1)
                val = edt_mv[idx]
                for d in deltas:
                    n_idx = idx + d
                    if nm_ba[n_idx] and edt_mv[n_idx] == val:
                        nm_ba[idx] = 1
                        q.append(idx)
                        break

            while q:
                c_idx = q.popleft()
                val = edt_mv[c_idx]
                for d in deltas:
                    n_idx = c_idx + d
                    if eq_ba[n_idx] and not nm_ba[n_idx] and edt_mv[n_idx] == val:
                        nm_ba[n_idx] = 1
                        q.append(n_idx)

            non_max = (
                np.frombuffer(nm_ba, dtype=np.uint8)
                .reshape(pz, py, px)[1:-1, 1:-1, 1:-1]
                .astype(bool)
            )

    out = np.zeros(fg.shape, dtype=bool)
    out[z0:z1, y0:y1, x0:x1] = sub_fg & (sub_edt > 0.0) & (~non_max)
    return out


def _select_separated_peaks_3d(
    reg_max: np.ndarray,
    edt: np.ndarray,
    voxel_size: tuple[float, float, float],
    min_distance_phys: float,
) -> np.ndarray:
    """Group 3D regional-maxima plateaus and suppress peaks dominated or closer than `min_distance_phys`."""
    peak_labels, n_peaks = analysis3d.label_objects_3d(reg_max, connectivity=26)
    if n_peaks == 0:
        return peak_labels

    d, h, w = edt.shape
    vz, vy, vx = voxel_size
    zs, ys, xs = np.nonzero(peak_labels)
    lbls = peak_labels[zs, ys, xs]
    vals = edt[zs, ys, xs]

    counts = np.bincount(lbls, minlength=n_peaks + 1)
    sum_z = np.bincount(lbls, weights=zs, minlength=n_peaks + 1)
    sum_y = np.bincount(lbls, weights=ys, minlength=n_peaks + 1)
    sum_x = np.bincount(lbls, weights=xs, minlength=n_peaks + 1)
    max_val = np.zeros(n_peaks + 1, dtype=np.float64)
    np.maximum.at(max_val, lbls, vals)

    rz = int(math.ceil(min_distance_phys / vz)) if min_distance_phys > 0.0 else 0
    ry = int(math.ceil(min_distance_phys / vy)) if min_distance_phys > 0.0 else 0
    rx = int(math.ceil(min_distance_phys / vx)) if min_distance_phys > 0.0 else 0
    min_d2 = float(min_distance_phys) ** 2 if min_distance_phys > 0.0 else 0.0

    candidates: list[tuple[float, float, float, float, int]] = []
    for pid in range(1, n_peaks + 1):
        c = float(counts[pid])
        if c <= 0.0:
            continue
        cz = float(sum_z[pid] / c)
        cy = float(sum_y[pid] / c)
        cx = float(sum_x[pid] / c)
        pval = float(max_val[pid])
        if min_d2 > 0.0:
            z0 = max(0, int(math.floor(cz)) - rz)
            z1 = min(d, int(math.ceil(cz)) + rz + 1)
            y0 = max(0, int(math.floor(cy)) - ry)
            y1 = min(h, int(math.ceil(cy)) + ry + 1)
            x0 = max(0, int(math.floor(cx)) - rx)
            x1 = min(w, int(math.ceil(cx)) + rx + 1)
            patch = edt[z0:z1, y0:y1, x0:x1]
            pz_g, py_g, px_g = np.ogrid[z0:z1, y0:y1, x0:x1]
            dist2 = (
                ((pz_g - cz) * vz) ** 2
                + ((py_g - cy) * vy) ** 2
                + ((px_g - cx) * vx) ** 2
            )
            in_ball = dist2 < min_d2
            if np.any(patch[in_ball] > pval + 1e-5 * max(1.0, abs(pval))):
                continue
        candidates.append((-pval, cz, cy, cx, pid))
    candidates.sort()

    accepted: list[tuple[float, float, float]] = []
    remap = np.zeros(n_peaks + 1, dtype=np.int32)
    next_id = 0
    for _, cz, cy, cx, pid in candidates:
        pz_p, py_p, px_p = cz * vz, cy * vy, cx * vx
        if min_d2 > 0.0:
            too_close = False
            for az, ay, ax in accepted:
                if (pz_p - az) ** 2 + (py_p - ay) ** 2 + (px_p - ax) ** 2 < min_d2:
                    too_close = True
                    break
            if too_close:
                continue
        next_id += 1
        remap[pid] = next_id
        accepted.append((pz_p, py_p, px_p))

    return remap[peak_labels]


def _seeded_watershed_3d(
    fg: np.ndarray,
    priority: np.ndarray,
    seeds: np.ndarray,
    *,
    secondary: np.ndarray | None = None,
) -> np.ndarray:
    """Seeded 3D watershed inside `fg`, popping lowest `priority` (and optional `secondary`) first."""
    if fg.size == 0 or not np.any(fg) or not np.any(seeds > 0):
        return np.zeros(fg.shape, dtype=np.int32)

    z0, z1, y0, y1, x0, x1 = _fg_bbox_3d(fg)
    sub_fg = fg[z0:z1, y0:y1, x0:x1]
    sub_prio = priority[z0:z1, y0:y1, x0:x1]
    sub_seeds = seeds[z0:z1, y0:y1, x0:x1]
    sub_sec = None if secondary is None else secondary[z0:z1, y0:y1, x0:x1]
    sz, sy, sx = sub_fg.shape

    pz, py, px = sz + 2, sy + 2, sx + 2
    sy_p = px
    sz_p = py * px
    deltas_6 = tuple(dz * sz_p + dy * sy_p + dx for dz, dy, dx in _NEIGHBORS_6_3D)

    fg_pad = np.pad(sub_fg, 1, mode="constant", constant_values=False).astype(np.uint8, copy=False).ravel()
    fg_ba = bytearray(fg_pad.tobytes())
    lbl_arr = np.pad(sub_seeds, 1, mode="constant", constant_values=0).astype(np.int32, copy=False).ravel()
    lbl_mv = memoryview(lbl_arr)
    queued_ba = bytearray((lbl_arr != 0).astype(np.uint8).tobytes())

    seed_zs, seed_ys, seed_xs = np.nonzero(sub_seeds > 0)
    heappush = heapq.heappush
    heappop = heapq.heappop

    if sub_sec is None:
        u_vals = np.unique(sub_prio[sub_fg])
        n_levels = int(u_vals.size)
        if 0 < n_levels <= 65_536:
            rank_sub = np.searchsorted(u_vals, sub_prio).astype(np.int32)
            rank_arr = np.pad(rank_sub, 1, mode="constant", constant_values=0).ravel()
            rank_mv = memoryview(rank_arr)
            buckets: list[deque[int]] = [deque() for _ in range(n_levels)]
            active_levels: list[int] = []

            for sz_i, sy_i, sx_i in zip(
                seed_zs.tolist(), seed_ys.tolist(), seed_xs.tolist(), strict=False
            ):
                s_idx = (sz_i + 1) * sz_p + (sy_i + 1) * sy_p + (sx_i + 1)
                s_lbl = lbl_mv[s_idx]
                for d in deltas_6:
                    n_idx = s_idx + d
                    if fg_ba[n_idx] and not queued_ba[n_idx]:
                        queued_ba[n_idx] = 1
                        lbl_mv[n_idx] = s_lbl
                        r_nb = rank_mv[n_idx]
                        q_nb = buckets[r_nb]
                        if not q_nb:
                            heappush(active_levels, r_nb)
                        q_nb.append(n_idx)

            while active_levels:
                r = heappop(active_levels)
                q = buckets[r]
                popleft = q.popleft
                while q:
                    idx = popleft()
                    lbl = lbl_mv[idx]
                    higher_pushed = False
                    for d in deltas_6:
                        n_idx = idx + d
                        if fg_ba[n_idx] and not queued_ba[n_idx]:
                            queued_ba[n_idx] = 1
                            lbl_mv[n_idx] = lbl
                            r_nb = rank_mv[n_idx]
                            q_nb = buckets[r_nb]
                            if not q_nb:
                                heappush(active_levels, r_nb)
                                if r_nb < r:
                                    higher_pushed = True
                            elif r_nb < r:
                                higher_pushed = True
                            q_nb.append(n_idx)
                    if higher_pushed:
                        if q:
                            heappush(active_levels, r)
                        break
        else:
            prio_pad = np.pad(sub_prio, 1, mode="constant", constant_values=0.0).astype(
                np.float64, copy=False
            ).ravel()
            prio_mv = memoryview(prio_pad)
            heap_p: list[tuple[float, int, int]] = []
            seq = 0
            for sz_i, sy_i, sx_i in zip(
                seed_zs.tolist(), seed_ys.tolist(), seed_xs.tolist(), strict=False
            ):
                s_idx = (sz_i + 1) * sz_p + (sy_i + 1) * sy_p + (sx_i + 1)
                s_lbl = lbl_mv[s_idx]
                for d in deltas_6:
                    n_idx = s_idx + d
                    if fg_ba[n_idx] and not queued_ba[n_idx]:
                        queued_ba[n_idx] = 1
                        lbl_mv[n_idx] = s_lbl
                        seq += 1
                        heappush(heap_p, (prio_mv[n_idx], seq, n_idx))

            while heap_p:
                _, _, idx = heappop(heap_p)
                lbl = lbl_mv[idx]
                for d in deltas_6:
                    n_idx = idx + d
                    if fg_ba[n_idx] and not queued_ba[n_idx]:
                        queued_ba[n_idx] = 1
                        lbl_mv[n_idx] = lbl
                        seq += 1
                        heappush(heap_p, (prio_mv[n_idx], seq, n_idx))
    else:
        prio_pad = np.pad(sub_prio, 1, mode="constant", constant_values=0.0).astype(
            np.float64, copy=False
        ).ravel()
        sec_pad = np.pad(sub_sec, 1, mode="constant", constant_values=0.0).astype(
            np.float64, copy=False
        ).ravel()
        prio_mv = memoryview(prio_pad)
        sec_mv = memoryview(sec_pad)
        heap_s: list[tuple[float, float, int, int]] = []
        seq = 0
        for sz_i, sy_i, sx_i in zip(
            seed_zs.tolist(), seed_ys.tolist(), seed_xs.tolist(), strict=False
        ):
            s_idx = (sz_i + 1) * sz_p + (sy_i + 1) * sy_p + (sx_i + 1)
            s_lbl = lbl_mv[s_idx]
            for d in deltas_6:
                n_idx = s_idx + d
                if fg_ba[n_idx] and not queued_ba[n_idx]:
                    queued_ba[n_idx] = 1
                    lbl_mv[n_idx] = s_lbl
                    seq += 1
                    heappush(heap_s, (prio_mv[n_idx], sec_mv[n_idx], seq, n_idx))

        while heap_s:
            _, _, _, idx = heappop(heap_s)
            lbl = lbl_mv[idx]
            for d in deltas_6:
                n_idx = idx + d
                if fg_ba[n_idx] and not queued_ba[n_idx]:
                    queued_ba[n_idx] = 1
                    lbl_mv[n_idx] = lbl
                    seq += 1
                    heappush(heap_s, (prio_mv[n_idx], sec_mv[n_idx], seq, n_idx))

    sub_labels = lbl_arr.reshape(pz, py, px)[1:-1, 1:-1, 1:-1]

    # Attach any diagonally (26-) connected foreground voxels left unreached by 6-flood.
    unreached = sub_fg & (sub_labels == 0)
    if np.any(unreached):
        deltas_26 = tuple(dz * sz_p + dy * sy_p + dx for dz, dy, dx in _NEIGHBORS_26_3D)
        prio_pad2 = np.pad(sub_prio, 1, mode="constant", constant_values=0.0).astype(
            np.float64, copy=False
        ).ravel()
        prio_mv2 = memoryview(prio_pad2)
        heap_rem: list[tuple[float, int, int]] = []
        seq2 = 0
        uz, uy, ux = np.nonzero(unreached)
        for zi, yi, xi in zip(uz.tolist(), uy.tolist(), ux.tolist(), strict=False):
            u_idx = (zi + 1) * sz_p + (yi + 1) * sy_p + (xi + 1)
            best_lbl = 0
            best_p = math.inf
            for d in deltas_26:
                n_idx = u_idx + d
                nl = lbl_mv[n_idx]
                if nl > 0:
                    np_val = prio_mv2[n_idx]
                    if np_val < best_p or (np_val == best_p and nl < best_lbl):
                        best_p = np_val
                        best_lbl = nl
            if best_lbl > 0:
                queued_ba[u_idx] = 1
                lbl_mv[u_idx] = best_lbl
                seq2 += 1
                heappush(heap_rem, (prio_mv2[u_idx], seq2, u_idx))
        while heap_rem:
            _, _, idx = heappop(heap_rem)
            lbl = lbl_mv[idx]
            for d in deltas_26:
                n_idx = idx + d
                if fg_ba[n_idx] and not queued_ba[n_idx]:
                    queued_ba[n_idx] = 1
                    lbl_mv[n_idx] = lbl
                    seq2 += 1
                    heappush(heap_rem, (prio_mv2[n_idx], seq2, n_idx))
        sub_labels = lbl_arr.reshape(pz, py, px)[1:-1, 1:-1, 1:-1]

    out = np.zeros(fg.shape, dtype=np.int32)
    out[z0:z1, y0:y1, x0:x1] = sub_labels
    return out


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
    """Segment touching 3D nuclei using anisotropic Gaussian smoothing, Otsu, 3D EDT, and watershed.

    Parameters
    ----------
    volume:
        3D `(Z, H, W)` grayscale `np.ndarray` or Z-stack `ImagePlus`. When an `ImagePlus`
        with spatial calibration is passed and `voxel_size` is left at its default
        `(1.0, 1.0, 1.0)`, `(pixel_depth, pixel_height, pixel_width)` is read from its
        calibration automatically.
    min_distance:
        Minimum separation between distinct nuclear peak seeds (in finest-axis voxel units,
        scaled by `min(voxel_size)` into anisotropic physical space).
    threshold:
        Foreground threshold (`smoothed > threshold`). Computed via Otsu when `None`.
    sigma:
        Gaussian smoothing sigma: scalar (scaled anisotropically by `min(voxel_size) / voxel_size`)
        or explicit `(sigma_z, sigma_y, sigma_x)` in voxels (`0` disables smoothing).
    voxel_size:
        Physical voxel spacing `(vz, vy, vx)` used for anisotropic smoothing, 3D EDT, and
        peak separation.
    min_volume:
        Minimum component volume in voxels to keep (`>= 0`).
    max_volume:
        Optional maximum component volume in voxels (`None` for no upper bound).

    Returns
    -------
    labels:
        `int32` array of shape `(Z, H, W)` with `0` background and deterministic `1..N`
        nuclear labels in raster `(z, y, x)` order.
    """
    arr, vox = _to_3d_float_array_and_voxel_size(volume, voxel_size, "volume")
    if isinstance(min_distance, (bool, np.bool_)):
        raise ValueError(f"min_distance cannot be bool; got {min_distance!r}")
    min_dist = float(min_distance)
    if not math.isfinite(min_dist) or min_dist < 0.0:
        raise ValueError(f"min_distance must be finite and >= 0; got {min_distance!r}")

    if threshold is not None:
        if isinstance(threshold, (bool, np.bool_)):
            raise ValueError(f"threshold cannot be bool; got {threshold!r}")
        thresh_val = float(threshold)
        if not math.isfinite(thresh_val):
            raise ValueError(f"threshold must be finite; got {threshold!r}")
    else:
        thresh_val = None

    sigmas = _normalize_sigma_3d(sigma, vox)

    if isinstance(min_volume, (bool, np.bool_)):
        raise ValueError(f"min_volume cannot be bool; got {min_volume!r}")
    min_v = int(min_volume)
    if min_v < 0:
        raise ValueError(f"min_volume must be >= 0; got {min_volume!r}")

    max_v: int | None
    if max_volume is not None:
        if isinstance(max_volume, (bool, np.bool_)):
            raise ValueError(f"max_volume cannot be bool; got {max_volume!r}")
        mv = int(max_volume)
        if mv < min_v:
            raise ValueError(f"max_volume ({mv}) must be >= min_volume ({min_v})")
        max_v = mv
    else:
        max_v = None

    if 0 in arr.shape:
        return np.zeros(arr.shape, dtype=np.int32)

    smoothed = _gaussian_blur_3d(arr, sigmas) if any(s > 0.0 for s in sigmas) else arr
    thresh = _otsu_threshold(smoothed) if thresh_val is None else thresh_val
    fg = smoothed > thresh
    if not np.any(fg):
        return np.zeros(arr.shape, dtype=np.int32)

    if np.all(fg):
        vol_vox = int(fg.size)
        if vol_vox >= min_v and (max_v is None or vol_vox <= max_v):
            return np.ones(arr.shape, dtype=np.int32)
        return np.zeros(arr.shape, dtype=np.int32)

    edt = analysis3d.distance_transform_3d(fg, spacing=vox)
    reg_max = _regional_maxima_3d(edt, fg)
    min_dist_phys = min_dist * min(vox)
    seeds = _select_separated_peaks_3d(reg_max, edt, vox, min_dist_phys)
    if not np.any(seeds):
        return np.zeros(arr.shape, dtype=np.int32)

    raw_labels = _seeded_watershed_3d(fg, -edt, seeds)

    max_lbl = int(np.max(raw_labels))
    if max_lbl <= 0:
        return np.zeros(arr.shape, dtype=np.int32)
    counts = np.bincount(raw_labels.ravel(), minlength=max_lbl + 1)
    keep = np.zeros(max_lbl + 1, dtype=bool)
    for lbl in range(1, max_lbl + 1):
        c = int(counts[lbl])
        if c >= min_v and (max_v is None or c <= max_v):
            keep[lbl] = True
    filtered = np.where(keep[raw_labels], raw_labels, 0)
    return _relabel_deterministic(filtered)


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
    """Segment 3D cell bodies (nucleus + cytoplasm) around 3D nuclear labels.

    Smooths and thresholds `volume` to find cytoplasm foreground, ensures all labeled
    nuclear voxels remain foreground, and expands each nuclear label outward through
    cytoplasm foreground using an anisotropic 3D distance-transform seeded watershed.

    Parameters
    ----------
    volume:
        3D `(Z, H, W)` cytoplasmic marker `np.ndarray` or Z-stack `ImagePlus`.
    nuclei_labels:
        3D `(Z, H, W)` non-negative integer label array of segmented nuclei (`0` = background).
    threshold:
        Cytoplasm foreground threshold (`smoothed > threshold`). Computed via Otsu when `None`.
    sigma:
        Gaussian smoothing sigma (scalar scaled anisotropically, or 3-tuple `(sz, sy, sx)`).
    voxel_size:
        Physical voxel spacing `(vz, vy, vx)` (read from `ImagePlus.calibration` when left
        at default `(1.0, 1.0, 1.0)` on a calibrated `ImagePlus`).
    max_distance:
        Optional maximum physical Euclidean expansion distance from nuclear borders in
        `voxel_size` units (`None` or `inf` for unbounded expansion within cytoplasm mask).
    min_volume:
        Minimum total cell volume in voxels to keep (`>= 0`).

    Returns
    -------
    cell_labels:
        Deterministic `int32` array of shape `(Z, H, W)` where surviving cells retain their
        exact nuclear label IDs from `nuclei_labels` (`0` = background).
    """
    arr, vox = _to_3d_float_array_and_voxel_size(volume, voxel_size, "volume")
    nuc = _to_3d_label_array(nuclei_labels, "nuclei_labels")
    if nuc.shape != arr.shape:
        raise ValueError(
            f"nuclei_labels shape {nuc.shape} does not match volume shape {arr.shape}"
        )

    if threshold is not None:
        if isinstance(threshold, (bool, np.bool_)):
            raise ValueError(f"threshold cannot be bool; got {threshold!r}")
        thresh_val = float(threshold)
        if not math.isfinite(thresh_val):
            raise ValueError(f"threshold must be finite; got {threshold!r}")
    else:
        thresh_val = None

    sigmas = _normalize_sigma_3d(sigma, vox)

    max_dist: float | None
    if max_distance is not None:
        if isinstance(max_distance, (bool, np.bool_)):
            raise ValueError(f"max_distance cannot be bool; got {max_distance!r}")
        md = float(max_distance)
        if math.isnan(md) or md < 0.0:
            raise ValueError(f"max_distance must be >= 0; got {max_distance!r}")
        max_dist = md
    else:
        max_dist = None

    if isinstance(min_volume, (bool, np.bool_)):
        raise ValueError(f"min_volume cannot be bool; got {min_volume!r}")
    min_v = int(min_volume)
    if min_v < 0:
        raise ValueError(f"min_volume must be >= 0; got {min_volume!r}")

    if 0 in arr.shape or not np.any(nuc > 0):
        return np.zeros(arr.shape, dtype=np.int32)

    smoothed = _gaussian_blur_3d(arr, sigmas) if any(s > 0.0 for s in sigmas) else arr
    thresh = _otsu_threshold(smoothed) if thresh_val is None else thresh_val
    cyto_fg = smoothed > thresh
    nuc_fg = nuc > 0
    fg = cyto_fg | nuc_fg

    if max_dist == 0.0 or not np.any(fg & (~nuc_fg)):
        raw_labels = nuc.astype(np.int32, copy=True)
    else:
        dist_from_nuc = analysis3d.distance_transform_3d(~nuc_fg, spacing=vox)
        if max_dist is not None and math.isfinite(max_dist):
            domain = fg & (nuc_fg | (dist_from_nuc <= max_dist))
        else:
            domain = fg

        if not np.any(domain & (~nuc_fg)):
            raw_labels = nuc.astype(np.int32, copy=True)
        else:
            sec = np.where(np.isfinite(smoothed), -smoothed, 0.0)
            raw_labels = _seeded_watershed_3d(domain, dist_from_nuc, nuc, secondary=sec)

    if min_v <= 1:
        return raw_labels.astype(np.int32, copy=False)

    max_lbl = int(np.max(raw_labels))
    if max_lbl <= 0:
        return np.zeros(arr.shape, dtype=np.int32)
    if max_lbl <= 1_000_000:
        counts = np.bincount(raw_labels.ravel(), minlength=max_lbl + 1)
        keep = counts >= min_v
        keep[0] = False
        return np.where(keep[raw_labels], raw_labels, 0).astype(np.int32)

    uniq, cnts = np.unique(raw_labels[raw_labels > 0], return_counts=True)
    drop_ids = uniq[cnts < min_v]
    if drop_ids.size == 0:
        return raw_labels.astype(np.int32, copy=False)
    out = raw_labels.copy()
    out[np.isin(out, drop_ids)] = 0
    return out.astype(np.int32, copy=False)


def _expand_labels_masked(
    lbl: np.ndarray,
    distance: float,
    fg_mask: np.ndarray,
) -> np.ndarray:
    """Multi-source origin-tracking Euclidean Dijkstra within `fg_mask` up to `distance`."""
    h, w = lbl.shape
    out = lbl.astype(np.int32, copy=True)
    max_d2 = float("inf") if math.isinf(distance) else float(distance) ** 2

    best_d2 = np.full((h, w), np.inf, dtype=np.float64)
    best_d2[lbl > 0] = 0.0

    # Pad arrays by 1 pixel to avoid bounds checks inside Dijkstra loop.
    stride = w + 2
    lbl_pad = np.pad(out, 1, mode="constant", constant_values=0).ravel().tolist()
    mask_pad = np.pad(fg_mask, 1, mode="constant", constant_values=False).ravel().tolist()
    d2_pad = np.pad(best_d2, 1, mode="constant", constant_values=-1.0).ravel().tolist()

    heap: list[tuple[float, int, int, int, int, int]] = []
    heappush = heapq.heappush
    heappop = heapq.heappop

    sy_arr, sx_arr = np.nonzero(lbl > 0)
    for sy_i, sx_i in zip(sy_arr.tolist(), sx_arr.tolist(), strict=False):
        s_idx = (sy_i + 1) * stride + (sx_i + 1)
        s_lbl = lbl_pad[s_idx]
        for dy, dx in _NEIGHBORS_8:
            ny, nx = sy_i + dy, sx_i + dx
            n_idx = s_idx + dy * stride + dx
            if mask_pad[n_idx] and lbl_pad[n_idx] == 0:
                nd2 = float(dy * dy + dx * dx)
                if nd2 <= max_d2 and nd2 < d2_pad[n_idx]:
                    d2_pad[n_idx] = nd2
                    heappush(heap, (nd2, s_lbl, sy_i, sx_i, ny, nx))

    while heap:
        d2, s_lbl, sy_i, sx_i, cy, cx = heappop(heap)
        c_idx = (cy + 1) * stride + (cx + 1)
        if d2 > d2_pad[c_idx]:
            continue
        lbl_pad[c_idx] = s_lbl
        for dy, dx in _NEIGHBORS_8:
            ny, nx = cy + dy, cx + dx
            n_idx = c_idx + dy * stride + dx
            if not mask_pad[n_idx]:
                continue
            if d2_pad[n_idx] == 0.0:
                continue
            nd2 = float((ny - sy_i) ** 2 + (nx - sx_i) ** 2)
            if nd2 <= max_d2 and nd2 < d2_pad[n_idx]:
                d2_pad[n_idx] = nd2
                heappush(heap, (nd2, s_lbl, sy_i, sx_i, ny, nx))

    return np.asarray(lbl_pad, dtype=np.int32).reshape(h + 2, w + 2)[1:-1, 1:-1]


def expand_labels(
    labels: ImagePlus | np.ndarray,
    *,
    distance: float = 5.0,
    mask: ImagePlus | np.ndarray | None = None,
) -> np.ndarray:
    """Expand labeled regions outward by exact Euclidean Voronoi up to `distance`.

    Parameters
    ----------
    labels:
        2D `(H, W)` non-negative integer label array (`0` = background, `> 0` = objects).
    distance:
        Maximum Euclidean expansion radius in pixels (`>= 0`).
    mask:
        Optional 2D foreground mask restricting where expansion may enter.

    Returns
    -------
    expanded:
        `int32` label array with existing labels preserved and background pixels within
        `distance` (and inside `mask`, if provided) assigned to their nearest label.
    """
    lbl = _to_label_array(labels, "labels")
    dist = float(distance)
    if math.isnan(dist) or dist < 0.0:
        raise ValueError(f"distance must be >= 0; got {distance!r}")

    h, w = lbl.shape
    if h == 0 or w == 0 or not np.any(lbl > 0):
        return np.zeros((h, w), dtype=np.int32)

    fg_mask: np.ndarray | None = None
    if mask is not None:
        fg_mask = _to_bool_mask(mask, (h, w), "mask")

    if dist == 0.0:
        return lbl.astype(np.int32, copy=True)

    if fg_mask is None or bool(np.all(fg_mask)):
        sq_dist, src_y, src_x = _voronoi_edt_2d(lbl > 0)
        nearest_lbl = lbl[src_y, src_x]
        if math.isinf(dist):
            return np.where(lbl > 0, lbl, nearest_lbl).astype(np.int32)
        max_d2 = dist * dist
        return np.where(lbl > 0, lbl, np.where(sq_dist <= max_d2, nearest_lbl, 0)).astype(np.int32)

    if not np.any(fg_mask & (lbl == 0)):
        return lbl.astype(np.int32, copy=True)

    return _expand_labels_masked(lbl, dist, fg_mask)


def _morphological_gradient_2d(arr: np.ndarray) -> np.ndarray:
    """3x3 morphological gradient `dilate(arr) - erode(arr)` in pure NumPy."""
    h, w = arr.shape
    padded = np.pad(arr, 1, mode="edge")
    lo = arr.copy()
    hi = arr.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            nb = padded[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]
            lo = np.minimum(lo, nb)
            hi = np.maximum(hi, nb)
    with np.errstate(invalid="ignore", over="ignore"):
        return hi - lo


def segment_cytoplasm(
    nuclei_labels: ImagePlus | np.ndarray,
    cyto_image: ImagePlus | np.ndarray | None = None,
    *,
    max_radius: float = 15.0,
    threshold: float | None = None,
    method: str = "voronoi",
) -> tuple[np.ndarray, np.ndarray]:
    """Partition cytoplasm around segmented nuclei using Voronoi or watershed expansion.

    Parameters
    ----------
    nuclei_labels:
        2D `(H, W)` integer label map of segmented nuclei (`0` = background).
    cyto_image:
        Optional 2D cytoplasmic marker image (`np.ndarray` or `ImagePlus`).
    max_radius:
        Maximum expansion radius from nuclear borders in pixels.
    threshold:
        Optional foreground threshold on `cyto_image` (`cyto_image > threshold`).
        Uses Otsu threshold when `cyto_image` is supplied and `threshold is None`.
    method:
        `"voronoi"` (Euclidean Voronoi within optional `cyto_image` mask) or
        `"watershed"` (gradient/intensity-guided seeded watershed when `cyto_image`
        is supplied).

    Returns
    -------
    cell_labels, cytoplasm_labels:
        Tuple of `(cell_labels, cytoplasm_labels)` as `int32` arrays, where
        `cytoplasm_labels = np.where(nuclei_labels > 0, 0, cell_labels)`.
    """
    nuc = _to_label_array(nuclei_labels, "nuclei_labels", hint_3d="segment_cytoplasm_3d")
    radius = float(max_radius)
    if math.isnan(radius) or radius < 0.0:
        raise ValueError(f"max_radius must be >= 0; got {max_radius!r}")

    mode = str(method).strip().lower()
    if mode not in ("voronoi", "watershed"):
        raise ValueError(f"method must be 'voronoi' or 'watershed'; got {method!r}")

    h, w = nuc.shape
    if h == 0 or w == 0 or not np.any(nuc > 0):
        empty = np.zeros((h, w), dtype=np.int32)
        return empty, empty.copy()

    cyto: np.ndarray | None = None
    cyto_mask: np.ndarray | None = None
    if cyto_image is not None:
        cyto = _to_2d_float_array(cyto_image, "cyto_image")
        if cyto.shape != nuc.shape:
            raise ValueError(
                f"cyto_image shape {cyto.shape} does not match nuclei_labels shape {nuc.shape}"
            )
        thresh = _otsu_threshold(cyto) if threshold is None else float(threshold)
        cyto_mask = cyto > thresh

    if mode == "voronoi" or cyto is None:
        cell_labels = expand_labels(nuc, distance=radius, mask=cyto_mask)
    else:
        assert cyto_mask is not None
        if radius == 0.0 or not np.any(cyto_mask & (nuc == 0)):
            cell_labels = nuc.astype(np.int32, copy=True)
        else:
            sq_dist, _, _ = _voronoi_edt_2d(nuc > 0)
            max_d2 = float("inf") if math.isinf(radius) else radius * radius
            domain = (nuc == 0) & cyto_mask & (sq_dist <= max_d2)
            if not np.any(domain):
                cell_labels = nuc.astype(np.int32, copy=True)
            else:
                grad = _morphological_gradient_2d(cyto)
                stride = w + 2
                lbl_pad = np.pad(nuc, 1, mode="constant", constant_values=0).ravel().tolist()
                dom_pad = np.pad(domain, 1, mode="constant", constant_values=False).ravel().tolist()
                grad_pad = np.pad(grad, 1, mode="constant", constant_values=0.0).ravel().tolist()
                cyto_pad = np.pad(cyto, 1, mode="constant", constant_values=0.0).ravel().tolist()
                dist_pad = np.pad(sq_dist, 1, mode="constant", constant_values=0.0).ravel().tolist()
                queued = [bool(v) for v in lbl_pad]

                deltas = tuple(dy * stride + dx for dy, dx in _NEIGHBORS_8)
                heap: list[tuple[float, float, float, int, int, int]] = []
                counter = itertools.count()
                heappush = heapq.heappush
                heappop = heapq.heappop

                sy, sx = np.nonzero(nuc > 0)
                for y0, x0 in zip(sy.tolist(), sx.tolist(), strict=False):
                    s_idx = (y0 + 1) * stride + (x0 + 1)
                    s_lbl = lbl_pad[s_idx]
                    for d in deltas:
                        n_idx = s_idx + d
                        if dom_pad[n_idx] and not queued[n_idx]:
                            queued[n_idx] = True
                            heappush(
                                heap,
                                (
                                    grad_pad[n_idx],
                                    -cyto_pad[n_idx],
                                    dist_pad[n_idx],
                                    next(counter),
                                    n_idx,
                                    s_lbl,
                                ),
                            )

                while heap:
                    _, _, _, _, idx, lbl = heappop(heap)
                    if lbl_pad[idx] != 0:
                        continue
                    lbl_pad[idx] = lbl
                    for d in deltas:
                        n_idx = idx + d
                        if dom_pad[n_idx] and not queued[n_idx]:
                            queued[n_idx] = True
                            heappush(
                                heap,
                                (
                                    grad_pad[n_idx],
                                    -cyto_pad[n_idx],
                                    dist_pad[n_idx],
                                    next(counter),
                                    n_idx,
                                    lbl,
                                ),
                            )

                cell_labels = np.asarray(lbl_pad, dtype=np.int32).reshape(h + 2, w + 2)[1:-1, 1:-1]

    cytoplasm_labels = np.where(nuc > 0, 0, cell_labels).astype(np.int32)
    return cell_labels.astype(np.int32, copy=False), cytoplasm_labels


def measure_nuc_cyto_ratio(
    signal_image: ImagePlus | np.ndarray,
    nuclei_labels: ImagePlus | np.ndarray,
    cytoplasm_labels: ImagePlus | np.ndarray,
    *,
    background: float = 0.0,
) -> list[dict[str, float]]:
    """Measure nuclear vs cytoplasmic intensity and translocation ratios per cell.

    Returns a list of dicts sorted by ascending `label`, each containing:
    `label`, `nuc_area`, `cyto_area`, `nuc_mean`, `cyto_mean`, `nuc_cyto_ratio`,
    `nuc_intden`, and `cyto_intden`.
    """
    sig = _to_2d_float_array(signal_image, "signal_image")
    nuc = _to_label_array(nuclei_labels, "nuclei_labels")
    cyto = _to_label_array(cytoplasm_labels, "cytoplasm_labels")

    if nuc.shape != sig.shape:
        raise ValueError(
            f"nuclei_labels shape {nuc.shape} does not match signal_image shape {sig.shape}"
        )
    if cyto.shape != sig.shape:
        raise ValueError(
            f"cytoplasm_labels shape {cyto.shape} does not match signal_image shape {sig.shape}"
        )

    bg = float(background)
    if not math.isfinite(bg):
        raise ValueError(f"background must be finite; got {background!r}")

    if sig.size == 0:
        return []

    max_lbl = max(int(np.max(nuc)), int(np.max(cyto)))
    if max_lbl <= 0:
        return []

    corr = sig - bg
    nuc_flat = nuc.ravel()
    cyto_flat = cyto.ravel()
    corr_flat = corr.ravel()

    nuc_counts = np.bincount(nuc_flat, minlength=max_lbl + 1)
    cyto_counts = np.bincount(cyto_flat, minlength=max_lbl + 1)
    nuc_sums = np.bincount(nuc_flat, weights=corr_flat, minlength=max_lbl + 1)
    cyto_sums = np.bincount(cyto_flat, weights=corr_flat, minlength=max_lbl + 1)

    rows: list[dict[str, float]] = []
    for lbl in range(1, max_lbl + 1):
        na = int(nuc_counts[lbl])
        ca = int(cyto_counts[lbl])
        if na == 0 and ca == 0:
            continue
        n_intden = float(nuc_sums[lbl]) if na > 0 else 0.0
        c_intden = float(cyto_sums[lbl]) if ca > 0 else 0.0
        n_mean = float(n_intden / na) if na > 0 else 0.0
        c_mean = float(c_intden / ca) if ca > 0 else 0.0

        if ca == 0 or na == 0:
            ratio = math.nan
        elif c_mean == 0.0:
            if n_mean > 0.0:
                ratio = math.inf
            elif n_mean < 0.0:
                ratio = -math.inf
            else:
                ratio = 0.0
        else:
            ratio = float(n_mean / c_mean)

        rows.append(
            {
                "label": float(lbl),
                "nuc_area": float(na),
                "cyto_area": float(ca),
                "nuc_mean": n_mean,
                "cyto_mean": c_mean,
                "nuc_cyto_ratio": ratio,
                "nuc_intden": n_intden,
                "cyto_intden": c_intden,
            }
        )
    return rows


def nuc_cyto_to_results_table(
    rows: list[dict[str, float]],
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Append `measure_nuc_cyto_ratio` rows into an ImageJ `ResultsTable`."""
    table = ResultsTable() if rt is None else rt
    if rt is None:
        table.title = "Results"
    for row in rows:
        table.increment_counter()
        for key, val in row.items():
            raw_v: Any = val
            table.add_value(str(key), math.nan if raw_v is None else float(raw_v))
    return table


def glcm_features(
    image: ImagePlus | np.ndarray,
    *,
    distances: Sequence[int] = (1,),
    angles: Sequence[float] = (0.0, 45.0, 90.0, 135.0),
    levels: int = 32,
    symmetric: bool = True,
    mask: ImagePlus | np.ndarray | None = None,
) -> dict[str, float]:
    """Compute averaged Gray-Level Co-occurrence Matrix (GLCM) texture descriptors.

    Constructs normalized GLCMs across `(distances x angles)` using vectorized
    `np.bincount` after quantizing intensities to `[0, levels - 1]`.

    Returns
    -------
    features:
        Dict with keys `contrast`, `dissimilarity`, `homogeneity`, `asm`,
        `energy`, `correlation`, and `entropy`.
    """
    arr = _to_2d_float_array(image, "image")
    lvl = int(levels)
    if lvl < 2:
        raise ValueError(f"levels must be >= 2; got {levels!r}")
    distances_seq = list(distances)
    angles_seq = list(angles)
    if len(distances_seq) == 0:
        raise ValueError("distances must be a non-empty sequence")
    if len(angles_seq) == 0:
        raise ValueError("angles must be a non-empty sequence")

    dist_list = [int(d) for d in distances_seq]
    for d in dist_list:
        if d < 1:
            raise ValueError(f"each distance must be >= 1; got {d!r}")
    angle_list = [float(a) for a in angles_seq]

    h, w = arr.shape
    bool_mask: np.ndarray | None = None
    if mask is not None:
        bool_mask = _to_bool_mask(mask, (h, w), "mask")

    if h == 0 or w == 0 or (bool_mask is not None and not np.any(bool_mask)):
        return {
            "contrast": 0.0,
            "dissimilarity": 0.0,
            "homogeneity": 1.0,
            "asm": 1.0,
            "energy": 1.0,
            "correlation": 1.0,
            "entropy": 0.0,
        }

    valid_vals = arr[bool_mask] if bool_mask is not None else arr.ravel()
    valid_vals = valid_vals[np.isfinite(valid_vals)]
    if valid_vals.size == 0:
        return {
            "contrast": 0.0,
            "dissimilarity": 0.0,
            "homogeneity": 1.0,
            "asm": 1.0,
            "energy": 1.0,
            "correlation": 1.0,
            "entropy": 0.0,
        }

    vmin = float(np.min(valid_vals))
    vmax = float(np.max(valid_vals))
    if vmax <= vmin:
        q = np.zeros((h, w), dtype=np.int64)
    else:
        with np.errstate(over="ignore", invalid="ignore"):
            scaled = (arr - vmin) / (vmax - vmin) * float(lvl - 1)
        q = np.clip(np.rint(np.nan_to_num(scaled, nan=0.0)), 0, lvl - 1).astype(np.int64)

    idx_i = np.arange(lvl, dtype=np.float64)[:, None]
    idx_j = np.arange(lvl, dtype=np.float64)[None, :]
    diff_sq = (idx_i - idx_j) ** 2
    diff_abs = np.abs(idx_i - idx_j)
    homog_w = 1.0 / (1.0 + diff_sq)

    acc_contrast = 0.0
    acc_dissim = 0.0
    acc_homog = 0.0
    acc_asm = 0.0
    acc_energy = 0.0
    acc_corr = 0.0
    acc_entropy = 0.0
    n_matrices = 0

    for d in dist_list:
        for ang_deg in angle_list:
            rad = math.radians(ang_deg)
            dy = -int(round(d * math.sin(rad)))
            dx = int(round(d * math.cos(rad)))
            if dy == 0 and dx == 0:
                continue

            y0_s = max(0, -dy)
            y1_s = min(h, h - dy)
            x0_s = max(0, -dx)
            x1_s = min(w, w - dx)
            if y1_s <= y0_s or x1_s <= x0_s:
                continue

            y0_d = y0_s + dy
            y1_d = y1_s + dy
            x0_d = x0_s + dx
            x1_d = x1_s + dx

            q1 = q[y0_s:y1_s, x0_s:x1_s]
            q2 = q[y0_d:y1_d, x0_d:x1_d]
            if bool_mask is not None:
                pair_valid = bool_mask[y0_s:y1_s, x0_s:x1_s] & bool_mask[y0_d:y1_d, x0_d:x1_d]
                q1 = q1[pair_valid]
                q2 = q2[pair_valid]
            else:
                q1 = q1.ravel()
                q2 = q2.ravel()

            if q1.size == 0:
                continue

            glcm = np.bincount(q1 * lvl + q2, minlength=lvl * lvl).reshape(lvl, lvl).astype(np.float64)
            if symmetric:
                glcm = glcm + glcm.T
            total = float(np.sum(glcm))
            if total <= 0.0:
                continue

            p = glcm / total
            contrast = float(np.sum(p * diff_sq))
            dissim = float(np.sum(p * diff_abs))
            homog = float(np.sum(p * homog_w))
            asm = float(np.sum(p * p))
            energy = math.sqrt(max(0.0, asm))

            mu_i = float(np.sum(idx_i * p))
            mu_j = float(np.sum(idx_j * p))
            var_i = float(np.sum(((idx_i - mu_i) ** 2) * p))
            var_j = float(np.sum(((idx_j - mu_j) ** 2) * p))
            if var_i <= 1e-15 or var_j <= 1e-15:
                corr = 1.0
            else:
                cov = float(np.sum((idx_i - mu_i) * (idx_j - mu_j) * p))
                corr = max(-1.0, min(1.0, cov / math.sqrt(var_i * var_j)))

            nz = p > 0.0
            entropy = float(-np.sum(p[nz] * np.log(p[nz])))

            acc_contrast += contrast
            acc_dissim += dissim
            acc_homog += homog
            acc_asm += asm
            acc_energy += energy
            acc_corr += corr
            acc_entropy += entropy
            n_matrices += 1

    if n_matrices == 0:
        return {
            "contrast": 0.0,
            "dissimilarity": 0.0,
            "homogeneity": 1.0,
            "asm": 1.0,
            "energy": 1.0,
            "correlation": 1.0,
            "entropy": 0.0,
        }

    inv_m = 1.0 / float(n_matrices)
    return {
        "contrast": acc_contrast * inv_m,
        "dissimilarity": acc_dissim * inv_m,
        "homogeneity": acc_homog * inv_m,
        "asm": acc_asm * inv_m,
        "energy": acc_energy * inv_m,
        "correlation": acc_corr * inv_m,
        "entropy": acc_entropy * inv_m,
    }


def _validate_points(points: Any) -> np.ndarray:
    """Validate and convert `(N, 2)` `(y, x)` point coordinates to `float64`."""
    pts = np.asarray(points, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2:
        raise ValueError(f"points must have shape (N, 2); got {pts.shape}")
    return np.ascontiguousarray(pts, dtype=np.float64)


def _validate_bounds(bounds: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Validate `(y_min, y_max, x_min, x_max)` rectangular study window."""
    if len(bounds) != 4:
        raise ValueError(f"bounds must be a 4-tuple (y_min, y_max, x_min, x_max); got {bounds!r}")
    y_min, y_max, x_min, x_max = (float(v) for v in bounds)
    if not all(math.isfinite(v) for v in (y_min, y_max, x_min, x_max)):
        raise ValueError(f"bounds must be finite; got {bounds!r}")
    if y_max <= y_min or x_max <= x_min:
        raise ValueError(f"bounds must satisfy y_max > y_min and x_max > x_min; got {bounds!r}")
    return y_min, y_max, x_min, x_max


def _points_in_bounds(
    pts: np.ndarray,
    bounds: tuple[float, float, float, float],
) -> np.ndarray:
    """Return subset of points falling within `[y_min, y_max] x [x_min, x_max]`."""
    y_min, y_max, x_min, x_max = bounds
    if pts.shape[0] == 0:
        return pts
    inside = (
        (pts[:, 0] >= y_min)
        & (pts[:, 0] <= y_max)
        & (pts[:, 1] >= x_min)
        & (pts[:, 1] <= x_max)
    )
    return pts[inside]


_TILE_ROWS = 256
_TILE_COLS = 512


def _squared_distance_tiles(pts: np.ndarray, row_idx: np.ndarray):
    """Yield `(row_start, row_stop, col_start, d2)` tiles of squared distances.

    Rows are `pts[row_idx]` (positions into `row_idx`, which must be sorted ascending), columns
    are all points. Each tile is at most `_TILE_ROWS x _TILE_COLS` (about 1 MiB of `float64`),
    so peak working memory is independent of `N`. Squared distances come from direct coordinate
    differences (`dy * dy + dx * dx`), never an algebraic expansion, so duplicates give exactly
    `0.0`. Self-pairs (`col == row_idx[i]`) are set to `np.inf`.
    """
    n = int(pts.shape[0])
    py = pts[:, 0]
    px = pts[:, 1]
    n_rows = int(row_idx.shape[0])
    for rs in range(0, n_rows, _TILE_ROWS):
        re_ = min(n_rows, rs + _TILE_ROWS)
        ri = row_idx[rs:re_]
        ry = py[ri]
        rx = px[ri]
        for cs in range(0, n, _TILE_COLS):
            ce = min(n, cs + _TILE_COLS)
            with np.errstate(invalid="ignore", over="ignore"):
                dy = ry[:, None] - py[None, cs:ce]
                dx = rx[:, None] - px[None, cs:ce]
                d2 = dy * dy + dx * dx
            selfpos = np.flatnonzero((ri >= cs) & (ri < ce))
            if selfpos.size:
                d2[selfpos, ri[selfpos] - cs] = np.inf
            yield rs, re_, cs, d2


class _CellGrid(NamedTuple):
    order: np.ndarray
    keys: np.ndarray
    starts: np.ndarray | None
    stride: int
    size: float
    clearance: np.ndarray | None


def _cell_grid(pts: np.ndarray, radius: float | None = None) -> _CellGrid | None:
    """Group points into contiguous runs by cell, with optional direct offsets."""
    n = len(pts)
    if n <= _TILE_ROWS or not np.isfinite(pts).all():
        return None
    origin = pts.min(axis=0)
    ymax, xmax = pts.max(axis=0)
    sy, sx = float(ymax) - float(origin[0]), float(xmax) - float(origin[1])
    span = max(sy, sx)
    if min(sy, sx) <= 0.0 or not math.isfinite(span):
        return None

    if radius is None:
        # One point per cell on average. Limit the influence of distant outliers
        # on the density estimate using the central 90% of each axis.
        width = max(math.sqrt(sy * sx / n), span / n)
        lo, hi = n // 20, n - 1 - n // 20
        partition = np.partition(pts, (lo, hi), axis=0)
        dy, dx = partition[hi] - partition[lo]
        core = math.sqrt(float(dy) * float(dx) / n)
        if core > 0.0:
            width = min(width, max(2.0 * core, float(max(dy, dx)) / n))
    else:
        width = radius
    # Subnormal squared radii can admit pairs farther apart than the radius.
    # Leave those and unrepresentable distances to the all-pairs comparison.
    if not np.finfo(np.float64).tiny <= width * width < math.inf:
        return None
    # Cover rounding in the origin shift, division and distance test. Two
    # points within width cannot skip a cell on either axis.
    slack = 8.0 * math.ulp(span)
    size = width * (1.0 + 1e-12) + slack
    if span / size > 1 << 30:  # keep the flattened keys safely inside int64
        return None
    with np.errstate(under="ignore"):
        scaled = (pts - origin) / size
    cells = scaled.astype(np.int64)
    # Reserve two cells on each side so even the outer ring stays in bounds.
    stride = int(cells[:, 1].max()) + 5
    n_cells = (int(cells[:, 0].max()) + 5) * stride
    keys = (cells[:, 0] + 2) * stride + cells[:, 1] + 2
    order = np.argsort(keys, kind="stable")
    # Direct cell offsets give constant-time span lookups on regular clouds.
    # A sparse grid uses binary searches in the same sorted runs instead.
    starts = None
    if n_cells <= 4 * n:
        starts = np.empty(n_cells + 1, dtype=np.intp)
        starts[0] = 0
        np.cumsum(np.bincount(keys, minlength=n_cells), out=starts[1:])
    clearance = None
    if radius is None:
        # Distance to the nearest cell face, rounded conservatively down.
        with np.errstate(under="ignore"):
            frac = scaled - cells
            clearance = np.minimum(frac, 1.0 - frac).min(axis=1)[order] * size - slack
    return _CellGrid(order, keys[order], starts, stride, size, clearance)


def _spatial_distance_tiles(pts: np.ndarray, rows: np.ndarray, grid: _CellGrid | None, ring: int = 1):
    """Yield focal row indices and bounded distance tiles in cell-sorted order."""
    if grid is None:
        for start, stop, _, d2 in _squared_distance_tiles(pts, rows):
            yield rows[start:stop], d2
        return

    py, px = pts.T
    for start in range(0, len(rows), _TILE_ROWS):
        ri = rows[start:start + _TILE_ROWS]
        focal = ri[:, None]
        keys = grid.keys[ri]
        for offset in range(-ring, ring + 1):
            # Adjacent cells in a grid row form one contiguous span.
            middle = keys + offset * grid.stride
            if grid.starts is None:
                left = grid.keys.searchsorted(middle - ring)
                right = grid.keys.searchsorted(middle + ring, side="right")
            else:
                left = grid.starts[middle - ring]
                right = grid.starts[middle + ring + 1]
            length = int((right - left).max())
            for col in range(0, length, _TILE_COLS):
                steps = np.arange(col, min(col + _TILE_COLS, length))
                if left[0] == left[-1] and right[0] == right[-1]:
                    # Identical spans (e.g. one dense cell) broadcast directly.
                    cols = left[0] + steps
                else:
                    cols = left[:, None] + steps
                    # Pad short spans with self-pairs, excluded below.
                    cols = np.where(cols < right[:, None], cols, focal)
                with np.errstate(over="ignore"):
                    dy = py[focal] - py[cols]
                    dx = px[focal] - px[cols]
                    dy *= dy
                    dx *= dx
                    dy += dx
                dy[cols == focal] = np.inf
                yield ri, dy


def nearest_neighbor_distances(points: np.ndarray) -> np.ndarray:
    """Compute exact Euclidean nearest-neighbor distance for each `(y, x)` point.

    Uses a linear-size cell index and fixed-size pair tiles. Small or degenerate
    clouds use a tiled all-pairs scan.

    Parameters
    ----------
    points:
        Array of shape `(N, 2)` containing `(y, x)` coordinates.

    Returns
    -------
    distances:
        `float64` array of shape `(N,)` with each point's nearest neighbor distance
        (`np.inf` when `N == 1`).
    """
    pts = _validate_points(points)
    n = int(pts.shape[0])
    if n == 0:
        return np.empty(0, dtype=np.float64)
    if n == 1:
        return np.array([np.inf], dtype=np.float64)

    grid = _cell_grid(pts)
    best = np.full(n, np.inf, dtype=np.float64)
    pending = np.arange(n)
    if grid is not None:
        assert grid.clearance is not None
        pts = pts[grid.order]
        for ring in (1, 2):
            for rows, d2 in _spatial_distance_tiles(pts, pending, grid, ring):
                best[rows] = np.minimum(best[rows], d2.min(axis=1))
            # Any unvisited point lies beyond at least one outer face of
            # the searched square. Keep ties and empty neighborhoods live.
            boundary = ring * grid.size + grid.clearance[pending]
            with np.errstate(over="ignore"):
                pending = pending[best[pending] >= boundary * boundary]
            if not pending.size:
                break

    # Exact completion for isolated points, also the no-grid fallback.
    if pending.size:
        for rows, d2 in _spatial_distance_tiles(pts, pending, None):
            best[rows] = np.minimum(best[rows], d2.min(axis=1))
    distances = np.sqrt(best)
    if grid is not None:
        best[grid.order] = distances
        return best
    return distances


def ripley_k(
    points: np.ndarray,
    radii: Sequence[float] | np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute border-corrected Ripley's `K(r)` and Besag's `L(r) - r`.

    Uses reduced-sample (border) edge correction over `bounds = (y_min, y_max, x_min, x_max)`:
    only points at distance `>= r` from all four window borders act as focal centers,
    preventing boundary under-counting.

    Returns
    -------
    K_r, L_minus_r:
        Tuple of 1D `float64` arrays matching `radii`, where
        `L_minus_r = np.sqrt(K_r / np.pi) - radii`.
    """
    pts_all = _validate_points(points)
    b = _validate_bounds(bounds)
    y_min, y_max, x_min, x_max = b
    r_arr = np.asarray(radii, dtype=np.float64)
    if r_arr.ndim != 1:
        raise ValueError(f"radii must be a 1-D sequence; got shape {r_arr.shape}")
    if r_arr.size > 0 and (np.any(~np.isfinite(r_arr)) or np.any(r_arr < 0.0)):
        raise ValueError("radii must contain finite non-negative values")

    pts = _points_in_bounds(pts_all, b)
    n = int(pts.shape[0])
    m = int(r_arr.size)
    if m == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    if n < 2:
        k_vals = np.zeros(m, dtype=np.float64)
        return k_vals, -r_arr.copy()

    area = (y_max - y_min) * (x_max - x_min)
    edge_dist = np.minimum(
        np.minimum(pts[:, 0] - y_min, y_max - pts[:, 0]),
        np.minimum(pts[:, 1] - x_min, x_max - pts[:, 1]),
    )

    k_vals = np.empty(m, dtype=np.float64)
    radii_list = r_arr.tolist()
    # Per-radius focal set: points at least `r` from every window border. A radius only
    # accumulates pairs from its own focal rows; `r == 0 -> 0.0`, empty focal set -> NaN.
    active: list[int] = []
    n_inner = [0] * m
    for idx, r in enumerate(radii_list):
        if r == 0.0:
            k_vals[idx] = 0.0
            continue
        n_inner[idx] = int(np.count_nonzero(edge_dist >= r))
        if n_inner[idx] == 0:
            k_vals[idx] = math.nan
            continue
        active.append(idx)

    if active:
        pair_counts = dict.fromkeys(active, 0)
        r2s = {idx: radii_list[idx] * radii_list[idx] for idx in active}
        grid = _cell_grid(pts, max(radii_list[idx] for idx in active))
        if grid is not None:
            pts = pts[grid.order]
            edge_dist = edge_dist[grid.order]
        focal_rows = np.flatnonzero(edge_dist >= min(radii_list[idx] for idx in active))
        for focal, d2 in _spatial_distance_tiles(pts, focal_rows, grid):
            block_edge = edge_dist[focal]
            for idx in active:
                rows = block_edge[:, None] >= radii_list[idx]
                pair_counts[idx] += int(np.count_nonzero(rows & (d2 <= r2s[idx])))
        for idx in active:
            k_vals[idx] = (area * float(pair_counts[idx])) / float((n - 1) * n_inner[idx])

    l_minus_r = np.sqrt(np.maximum(k_vals, 0.0) / math.pi) - r_arr
    l_minus_r = np.where(np.isnan(k_vals), math.nan, l_minus_r)
    return k_vals, l_minus_r


def clark_evans_index(
    points: np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> float:
    """Compute Clark-Evans aggregation index `R` with Donnelly finite-window correction.

    `R = mean_nn_dist / expected_csr_dist`, where `expected_csr_dist` uses Donnelly's
    (1978) edge-corrected Poisson expectation over `bounds = (y_min, y_max, x_min, x_max)`.
    Returns `R < 1` for clustered patterns, `R ~ 1` for Poisson CSR, and `R > 1`
    for regular/uniform patterns.
    """
    pts_all = _validate_points(points)
    b = _validate_bounds(bounds)
    y_min, y_max, x_min, x_max = b
    pts = _points_in_bounds(pts_all, b)
    n = int(pts.shape[0])
    if n < 2:
        return math.nan

    area = (y_max - y_min) * (x_max - x_min)
    perimeter = 2.0 * ((y_max - y_min) + (x_max - x_min))
    nn_dists = nearest_neighbor_distances(pts)
    obs_mean = float(np.mean(nn_dists))
    exp_csr = 0.5 * math.sqrt(area / float(n)) + (
        0.0514 + 0.0412 / math.sqrt(float(n))
    ) * (perimeter / float(n))
    if exp_csr <= 0.0:
        return math.nan
    return float(obs_mean / exp_csr)


_ROI_STAT_NAMES: tuple[str, ...] = (
    "mean",
    "std",
    "min",
    "max",
    "median",
    "integrated_density",
)


def _validate_index(value: Any, upper: int, name: str) -> int:
    """Validate a 0-based integer slice/frame/channel index against `upper`."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    idx = int(value)
    if idx < 0 or idx >= upper:
        raise IndexError(f"{name} {idx} out of range [0, {upper})")
    return idx


def _resolve_imageplus_channel_names(image: ImagePlus, n_c: int, *, is_rgb: bool) -> list[str | None]:
    """Read explicit channel names from `ImagePlus` metadata without inventing defaults."""
    prop = image.get_prop("OME.ChannelNames") or image.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == (3 if is_rgb else n_c) and any(parts):
            return [p if p else None for p in parts]

    if is_rgb:
        return ["R", "G", "B"]

    labels = image.slice_labels
    if (
        n_c > 1
        and labels is not None
        and len(labels) >= n_c
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:n_c])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:n_c]]
        n_total = image.stack_size()
        if len(labels) == n_total and (
            n_total == n_c
            or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % n_c]
                for i in range(n_total)
            )
        ):
            return list(first_cycle)

    return [None] * n_c


def _sanitize_channel_keys(
    sel_channels: list[int],
    raw_names: list[str | None],
) -> list[str]:
    """Sanitize channel names into unique identifier-safe prefixes (`ch0`, `ch1` fallback)."""
    ch_keys: list[str] = []
    used: set[str] = set()
    for ci, raw_name in zip(sel_channels, raw_names, strict=True):
        cleaned = (
            re.sub(r"[^A-Za-z0-9_]+", "_", str(raw_name).strip()).strip("_")
            if raw_name is not None
            else ""
        )
        key = cleaned if cleaned else f"ch{ci}"
        if key in used:
            key = f"{key}_{ci}"
            while key in used:
                key = f"{key}_dup"
        used.add(key)
        ch_keys.append(key)
    return ch_keys


def _resolve_measure_planes(
    image: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None,
    slice_z: int,
    frame_t: int,
    pixel_size: tuple[float, float] | None,
    unit: str | None,
    channel_names: Sequence[str] | None,
) -> tuple[int, int, list[np.ndarray], list[str], float, float, str]:
    """Extract selected 2D `float64` channel planes, sanitized keys, and calibration."""
    if isinstance(image, ImagePlus):
        h = int(image.height)
        w = int(image.width)
        n_c = int(image.n_channels)
        n_z = int(image.n_slices)
        n_t = int(image.n_frames)
        z = _validate_index(slice_z, n_z, "slice_z")
        t = _validate_index(frame_t, n_t, "frame_t")

        cal = image.calibration
        if cal is not None and pixel_size is None:
            from pyfiji.ext import volumes as _volumes

            (_, raw_py, raw_px), norm_unit = _volumes._spatial_calibration(cal, z_active=False)
            auto_px = raw_px if math.isfinite(raw_px) and raw_px > 0.0 else 1.0
            auto_py = raw_py if math.isfinite(raw_py) and raw_py > 0.0 else 1.0
            same_y = _volumes._normalize_unit(cal.get_y_unit()) == norm_unit
            auto_unit = (str(cal.unit) if cal.unit else "pixel") if same_y else norm_unit
        else:
            auto_px = 1.0
            auto_py = 1.0
            auto_unit = str(cal.unit) if (cal is not None and cal.unit) else "pixel"

        if image.image_type == COLOR_RGB and n_c == 1:
            packed = np.asarray(image.planes.plane(t, z, 0), dtype=np.uint32)
            all_planes = [
                np.ascontiguousarray(((packed >> 16) & 0xFF).astype(np.float64)),
                np.ascontiguousarray(((packed >> 8) & 0xFF).astype(np.float64)),
                np.ascontiguousarray((packed & 0xFF).astype(np.float64)),
            ]
            auto_names = _resolve_imageplus_channel_names(image, n_c, is_rgb=True)
        else:
            all_planes = []
            for c_idx in range(n_c):
                plane = image.planes.plane(t, z, c_idx)
                if image.image_type == COLOR_RGB:
                    arr = _unpack_rgb_luminance(plane)
                else:
                    arr = np.ascontiguousarray(plane, dtype=np.float64)
                all_planes.append(arr)
            auto_names = _resolve_imageplus_channel_names(image, n_c, is_rgb=False)
    else:
        raw = np.asarray(image)
        if raw.ndim == 2:
            h, w = raw.shape
            all_planes = [np.ascontiguousarray(raw, dtype=np.float64)]
            auto_names = [None]
        elif raw.ndim == 3:
            total_c, h, w = raw.shape
            if total_c == 0:
                raise ValueError("3D image must have at least 1 channel (C >= 1)")
            all_planes = [np.ascontiguousarray(raw[c_idx], dtype=np.float64) for c_idx in range(total_c)]
            auto_names = [None] * total_c
        else:
            raise ValueError(
                f"image must be a 2-D (Y, X) or 3-D (C, Y, X) array or ImagePlus; got shape {raw.shape}"
            )
        _validate_index(slice_z, 1, "slice_z")
        _validate_index(frame_t, 1, "frame_t")
        auto_px, auto_py, auto_unit = 1.0, 1.0, "pixel"

    total_channels = len(all_planes)
    if channels is None:
        sel_channels = list(range(total_channels))
    else:
        ch_list = list(channels)
        if len(ch_list) == 0:
            raise ValueError("channels must be a non-empty sequence")
        sel_channels = [_validate_index(c, total_channels, "channel") for c in ch_list]

    if pixel_size is None:
        px, py = auto_px, auto_py
    else:
        raw_ps: Any = pixel_size
        if isinstance(raw_ps, (str, bytes)) or not isinstance(raw_ps, Sequence) or len(raw_ps) != 2:
            raise ValueError(f"pixel_size must be a 2-tuple (px, py); got {pixel_size!r}")
        if isinstance(raw_ps[0], (bool, np.bool_)) or isinstance(raw_ps[1], (bool, np.bool_)):
            raise ValueError(f"pixel_size entries cannot be bool; got {pixel_size!r}")
        px = float(raw_ps[0])
        py = float(raw_ps[1])
        if not (math.isfinite(px) and px > 0.0 and math.isfinite(py) and py > 0.0):
            raise ValueError(f"pixel_size entries must be finite and > 0; got {pixel_size!r}")

    out_unit = auto_unit if unit is None else str(unit)

    raw_names: list[str | None]
    if channel_names is not None:
        if isinstance(channel_names, (str, bytes)):
            raise ValueError(
                "channel_names must be a sequence of channel name strings, not str/bytes"
            )
        names_list: list[Any] = list(channel_names)
        if len(names_list) == len(sel_channels):
            raw_names = [str(n) if n is not None else None for n in names_list]
        elif len(names_list) == total_channels:
            raw_names = [str(names_list[c_idx]) if names_list[c_idx] is not None else None for c_idx in sel_channels]
        else:
            raise ValueError(
                f"channel_names length {len(names_list)} must match selected channels "
                f"({len(sel_channels)}) or total channels ({total_channels})"
            )
    else:
        raw_names = [auto_names[c_idx] for c_idx in sel_channels]

    ch_keys = _sanitize_channel_keys(sel_channels, raw_names)
    selected_planes = [all_planes[c_idx] for c_idx in sel_channels]
    return h, w, selected_planes, ch_keys, px, py, out_unit


def _roi_coords_for_mask(
    roi: roi_module.Roi,
    h: int,
    w: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize an ImageJ `Roi` onto clipped `(ys, xs)` pixel indices within `(h, w)`."""
    empty = np.empty(0, dtype=np.intp)
    if h <= 0 or w <= 0:
        return empty, empty

    if roi.type == roi_module.POINT:
        xs_raw = roi.xs if roi.xs else (roi.x,)
        ys_raw = roi.ys if roi.ys else (roi.y,)
        pts_y: list[int] = []
        pts_x: list[int] = []
        seen: set[tuple[int, int]] = set()
        for p_x, p_y in zip(xs_raw, ys_raw, strict=False):
            ix, iy = int(p_x), int(p_y)
            if 0 <= ix < w and 0 <= iy < h and (iy, ix) not in seen:
                seen.add((iy, ix))
                pts_y.append(iy)
                pts_x.append(ix)
        return np.asarray(pts_y, dtype=np.intp), np.asarray(pts_x, dtype=np.intp)

    if roi.type == roi_module.LINE and len(roi.xs) >= 2 and len(roi.ys) >= 2:
        x_a, y_a = float(roi.xs[0]), float(roi.ys[0])
        x_b, y_b = float(roi.xs[1]), float(roi.ys[1])
        steps = max(int(math.ceil(max(abs(x_b - x_a), abs(y_b - y_a)))), 1)
        ts = np.linspace(0.0, 1.0, steps + 1)
        ix_arr = np.rint(x_a + ts * (x_b - x_a)).astype(np.intp)
        iy_arr = np.rint(y_a + ts * (y_b - y_a)).astype(np.intp)
        valid = (ix_arr >= 0) & (ix_arr < w) & (iy_arr >= 0) & (iy_arr < h)
        if not np.any(valid):
            return empty, empty
        # Deduplicate Bresenham-like sampled coordinates in deterministic raster order.
        lin = np.unique(iy_arr[valid] * w + ix_arr[valid])
        return (lin // w).astype(np.intp), (lin % w).astype(np.intp)

    x, y, rw, rh = roi.bounds_rect()
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + rw), min(h, y + rh)
    if x0 >= x1 or y0 >= y1:
        return empty, empty

    local = roi_module.get_mask(roi)
    if local is None:
        yy, xx = np.mgrid[y0:y1, x0:x1]
        return yy.ravel().astype(np.intp), xx.ravel().astype(np.intp)

    sub = np.asarray(local[(y0 - y) : (y1 - y), (x0 - x) : (x1 - x)], dtype=bool)
    ly, lx = np.nonzero(sub)
    return (ly + y0).astype(np.intp), (lx + x0).astype(np.intp)


def _finite_channel_stats(vals: np.ndarray, px: float, py: float) -> tuple[float, ...]:
    """Compute `(mean, std, min, max, median, integrated_density)` over finite values only."""
    finite = vals[np.isfinite(vals)]
    if finite.size == 0:
        return (math.nan, math.nan, math.nan, math.nan, math.nan, math.nan)
    with np.errstate(over="ignore", invalid="ignore"):
        std_val = float(np.std(finite))
        sum_val = float(np.sum(finite))
    return (
        float(np.mean(finite)),
        std_val,
        float(np.min(finite)),
        float(np.max(finite)),
        float(np.median(finite)),
        sum_val * px * py,
    )


def _append_channel_stats(
    row: dict[str, Any],
    ch_keys: list[str],
    per_channel_stats: list[tuple[float, ...]],
) -> None:
    """Populate `f"{ch_key}_{metric}"` and optional flat single-channel keys."""
    for ch_key, stats in zip(ch_keys, per_channel_stats, strict=True):
        for stat_name, stat_val in zip(_ROI_STAT_NAMES, stats, strict=True):
            row[f"{ch_key}_{stat_name}"] = stat_val
    if len(ch_keys) == 1:
        for stat_name, stat_val in zip(_ROI_STAT_NAMES, per_channel_stats[0], strict=True):
            row[stat_name] = stat_val


def _write_measure_rois_csv(
    csv_path: pathlib.Path,
    rows: list[dict[str, Any]],
    ch_keys: list[str],
) -> None:
    """Write deterministic RFC-4180 LF CSV with header even when `rows` is empty."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "roi_id",
        "name",
        "area_px",
        "area",
        "centroid_x_px",
        "centroid_y_px",
        "centroid_x",
        "centroid_y",
        "bbox_x",
        "bbox_y",
        "bbox_w",
        "bbox_h",
        "unit",
    ]
    for ch_key in ch_keys:
        for stat_name in _ROI_STAT_NAMES:
            fieldnames.append(f"{ch_key}_{stat_name}")
    if len(ch_keys) == 1:
        fieldnames.extend(_ROI_STAT_NAMES)

    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _measure_label_map(
    lbl_arr: np.ndarray,
    planes: list[np.ndarray],
    ch_keys: list[str],
    px: float,
    py: float,
    out_unit: str,
) -> list[dict[str, Any]]:
    """Vectorized multi-channel measurement across positive objects in a 2D label map."""
    if lbl_arr.size == 0 or not np.any(lbl_arr > 0):
        return []

    ys_fg, xs_fg = np.nonzero(lbl_arr > 0)
    fg_lbls = lbl_arr[ys_fg, xs_fg]
    unique_labels, inv = np.unique(fg_lbls, return_inverse=True)
    n_obj = int(unique_labels.size)

    counts = np.bincount(inv, minlength=n_obj)
    sum_y = np.bincount(inv, weights=ys_fg.astype(np.float64), minlength=n_obj)
    sum_x = np.bincount(inv, weights=xs_fg.astype(np.float64), minlength=n_obj)

    h, w = lbl_arr.shape
    min_y = np.full(n_obj, h, dtype=np.int64)
    max_y = np.full(n_obj, -1, dtype=np.int64)
    min_x = np.full(n_obj, w, dtype=np.int64)
    max_x = np.full(n_obj, -1, dtype=np.int64)
    np.minimum.at(min_y, inv, ys_fg)
    np.maximum.at(max_y, inv, ys_fg)
    np.minimum.at(min_x, inv, xs_fg)
    np.maximum.at(max_x, inv, xs_fg)

    # Precompute per-channel stats for all objects via finite masking + grouped slices.
    ch_obj_stats: list[list[tuple[float, ...]]] = []
    obj_indices = np.arange(n_obj)
    for plane in planes:
        fg_vals = plane[ys_fg, xs_fg]
        fin = np.isfinite(fg_vals)
        fin_inv = inv[fin]
        fin_vals = fg_vals[fin]

        fin_counts = np.bincount(fin_inv, minlength=n_obj)
        with np.errstate(over="ignore", invalid="ignore"):
            fin_sums = np.bincount(fin_inv, weights=fin_vals, minlength=n_obj)
        fin_min = np.full(n_obj, np.inf, dtype=np.float64)
        fin_max = np.full(n_obj, -np.inf, dtype=np.float64)
        if fin_vals.size > 0:
            np.minimum.at(fin_min, fin_inv, fin_vals)
            np.maximum.at(fin_max, fin_inv, fin_vals)
            order = np.argsort(fin_inv, kind="mergesort")
            sorted_inv = fin_inv[order]
            sorted_vals = fin_vals[order]
            starts = np.searchsorted(sorted_inv, obj_indices, side="left")
            ends = np.searchsorted(sorted_inv, obj_indices, side="right")
        else:
            sorted_vals = np.empty(0, dtype=np.float64)
            starts = np.zeros(n_obj, dtype=np.intp)
            ends = np.zeros(n_obj, dtype=np.intp)

        per_obj: list[tuple[float, ...]] = []
        for idx in range(n_obj):
            fc = int(fin_counts[idx])
            if fc == 0:
                per_obj.append((math.nan, math.nan, math.nan, math.nan, math.nan, math.nan))
            else:
                obj_vals = sorted_vals[starts[idx] : ends[idx]]
                with np.errstate(over="ignore", invalid="ignore"):
                    std_val = float(np.std(obj_vals))
                s_val = float(fin_sums[idx])
                per_obj.append(
                    (
                        s_val / float(fc),
                        std_val,
                        float(fin_min[idx]),
                        float(fin_max[idx]),
                        float(np.median(obj_vals)),
                        s_val * px * py,
                    )
                )
        ch_obj_stats.append(per_obj)

    area_scale = px * py
    rows: list[dict[str, Any]] = []
    for idx in range(n_obj):
        lbl = int(unique_labels[idx])
        area_px = int(counts[idx])
        cx_px = float(sum_x[idx] / float(area_px))
        cy_px = float(sum_y[idx] / float(area_px))
        bx = int(min_x[idx])
        by = int(min_y[idx])
        row: dict[str, Any] = {
            "roi_id": lbl,
            "name": f"Label_{lbl}",
            "area_px": area_px,
            "area": float(area_px) * area_scale,
            "centroid_x_px": cx_px,
            "centroid_y_px": cy_px,
            "centroid_x": cx_px * px,
            "centroid_y": cy_px * py,
            "bbox_x": bx,
            "bbox_y": by,
            "bbox_w": int(max_x[idx]) - bx + 1,
            "bbox_h": int(max_y[idx]) - by + 1,
            "unit": out_unit,
        }
        _append_channel_stats(row, ch_keys, [ch_stats[idx] for ch_stats in ch_obj_stats])
        rows.append(row)
    return rows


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
    """Measure calibrated geometry and multi-channel intensity statistics across ROIs or a label map.

    Does not mutate global `WindowManager` or `Analyzer` state and imports zero Qt/PySide6.
    """
    h, w, planes, ch_keys, px, py, out_unit = _resolve_measure_planes(
        image,
        channels=channels,
        slice_z=slice_z,
        frame_t=frame_t,
        pixel_size=pixel_size,
        unit=unit,
        channel_names=channel_names,
    )

    raw_rol: Any = rois_or_labels
    if isinstance(raw_rol, (np.ndarray, ImagePlus)):
        lbl_arr = _to_label_array(raw_rol, "rois_or_labels")
        if lbl_arr.shape != (h, w):
            raise ValueError(
                f"rois_or_labels shape {lbl_arr.shape} does not match image shape {(h, w)}"
            )
        rows = _measure_label_map(lbl_arr, planes, ch_keys, px, py, out_unit)
    elif isinstance(raw_rol, Sequence) and not isinstance(
        raw_rol, (str, bytes, bytearray)
    ):
        rois = list(raw_rol)
        for item in rois:
            if not isinstance(item, roi_module.Roi):
                raise TypeError(f"Expected Roi instances in rois_or_labels; got {type(item).__name__}")
        rows = []
        area_scale = px * py
        for idx, roi_obj in enumerate(rois, start=1):
            ys, xs = _roi_coords_for_mask(roi_obj, h, w)
            area_px = int(ys.size)
            roi_name = str(roi_obj.name) if roi_obj.name else f"ROI_{idx}"
            if area_px == 0:
                row: dict[str, Any] = {
                    "roi_id": idx,
                    "name": roi_name,
                    "area_px": 0,
                    "area": 0.0,
                    "centroid_x_px": math.nan,
                    "centroid_y_px": math.nan,
                    "centroid_x": math.nan,
                    "centroid_y": math.nan,
                    "bbox_x": 0,
                    "bbox_y": 0,
                    "bbox_w": 0,
                    "bbox_h": 0,
                    "unit": out_unit,
                }
                empty_stats = (math.nan, math.nan, math.nan, math.nan, math.nan, math.nan)
                _append_channel_stats(row, ch_keys, [empty_stats for _ in planes])
            else:
                cx_px = float(np.mean(xs))
                cy_px = float(np.mean(ys))
                bx = int(np.min(xs))
                by = int(np.min(ys))
                row = {
                    "roi_id": idx,
                    "name": roi_name,
                    "area_px": area_px,
                    "area": float(area_px) * area_scale,
                    "centroid_x_px": cx_px,
                    "centroid_y_px": cy_px,
                    "centroid_x": cx_px * px,
                    "centroid_y": cy_px * py,
                    "bbox_x": bx,
                    "bbox_y": by,
                    "bbox_w": int(np.max(xs)) - bx + 1,
                    "bbox_h": int(np.max(ys)) - by + 1,
                    "unit": out_unit,
                }
                per_ch = [_finite_channel_stats(plane[ys, xs], px, py) for plane in planes]
                _append_channel_stats(row, ch_keys, per_ch)
            rows.append(row)
    else:
        raise ValueError(
            f"rois_or_labels must be a Sequence[Roi] or 2-D label array; got {type(rois_or_labels).__name__}"
        )

    if csv_path is not None:
        _write_measure_rois_csv(pathlib.Path(csv_path), rows, ch_keys)

    return rows
