"""NOT A TRANSCRIPTION — cleanroom Layer-B 3D object segmentation, EDT, watershed, and measurement.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `label_objects_3d`: run-length union-find 3D connected components (6, 18, and 26 connectivity).
  * `distance_transform_3d`: exact anisotropic Euclidean distance transform via separable
    squared-distance passes and monotone minima of parabolas.
  * `watershed_3d`: local-maxima seed detection inside `EDT >= min_distance` followed by a
    seeded priority-queue watershed inside `mask`.
  * `measure_objects_3d`: voxel count, physical volume, spacing-weighted exposed face surface area,
    centroids, intensity-weighted centroids, bounding boxes, and intensity summary statistics.
  * `objects_3d_to_results_table`: converts `measure_objects_3d` output into an ImageJ `ResultsTable`.
"""
from __future__ import annotations

import heapq
import math
from collections import deque
from typing import Any

import numpy as np

from pyfiji.ext._common import scipy_ndimage as _scipy_ndimage
from pyfiji.ij1 import analyzer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "distance_transform_3d",
    "label_objects_3d",
    "measure_objects_3d",
    "objects_3d_to_results_table",
    "watershed_3d",
]

_VALID_CONNECTIVITIES = (6, 18, 26)


def _as_3d_bool(mask: np.ndarray) -> tuple[np.ndarray, bool]:
    """Normalize a 2D or 3D mask to `(Z, Y, X)` boolean array and track whether it was 2D."""
    arr = np.asarray(mask)
    if arr.ndim not in (2, 3):
        raise ValueError(f"Expected a 2-D or 3-D mask; got shape {arr.shape}")
    fg = arr if arr.dtype == np.bool_ else (arr != 0)
    return (fg[np.newaxis], True) if arr.ndim == 2 else (fg, False)


def _normalize_spacing(
    spacing: tuple[float, ...] | list[float],
    *,
    is_2d: bool,
) -> tuple[float, float, float]:
    """Validate and normalize voxel spacing to `(sz, sy, sx)`."""
    if len(spacing) == 2 and is_2d:
        sz, sy, sx = 1.0, float(spacing[0]), float(spacing[1])
    elif len(spacing) == 3:
        sz, sy, sx = float(spacing[0]), float(spacing[1]), float(spacing[2])
    else:
        raise ValueError(
            f"spacing must have 3 elements (or 2 for 2-D inputs); got {spacing!r}"
        )
    for val, name in ((sz, "sz"), (sy, "sy"), (sx, "sx")):
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"spacing {name} must be finite and > 0; got {val!r}")
    return (sz, sy, sx)


def _normalize_origin(
    origin: Any, *, is_2d: bool,
) -> tuple[float, float, float]:
    """Return the ImageJ origin in ZYX index coordinates."""
    if origin is None:
        return (0.0, 0.0, 0.0)
    if not isinstance(origin, (tuple, list, np.ndarray)) or np.ndim(origin) != 1:
        raise ValueError(f"origin must be a sequence of coordinates; got {origin!r}")
    if len(origin) != 3 and not (is_2d and len(origin) == 2):
        raise ValueError(f"origin must have 3 elements (or 2 for 2-D inputs); got {origin!r}")
    if any(isinstance(v, (bool, np.bool_)) for v in origin):
        raise ValueError(f"origin coordinates cannot be bool; got {origin!r}")
    try:
        values = tuple(float(v) for v in origin)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"origin coordinates must be finite numbers; got {origin!r}") from exc
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"origin coordinates must be finite; got {origin!r}")
    return (values[0] if len(values) == 3 else 0.0, values[-2], values[-1])


def _validate_connectivity(connectivity: int) -> int:
    conn = int(connectivity)
    if conn not in _VALID_CONNECTIVITIES:
        raise ValueError(
            f"connectivity must be one of {_VALID_CONNECTIVITIES}; got {connectivity!r}"
        )
    return conn


def _neighbor_offsets_3d(connectivity: int) -> tuple[tuple[int, int, int], ...]:
    """Return all 3D `(dz, dy, dx)` offsets for 6, 18, or 26 connectivity."""
    conn = _validate_connectivity(connectivity)
    max_l1 = 1 if conn == 6 else (2 if conn == 18 else 3)
    offsets: list[tuple[int, int, int]] = []
    for dz in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                l1 = abs(dz) + abs(dy) + abs(dx)
                if 0 < l1 <= max_l1:
                    offsets.append((dz, dy, dx))
    return tuple(offsets)


def label_objects_3d(
    mask: np.ndarray,
    connectivity: int = 26,
) -> tuple[np.ndarray, int]:
    """Label connected foreground objects in a 2D or 3D binary mask.

    Parameters
    ----------
    mask:
        2D `(Y, X)` or 3D `(Z, Y, X)` boolean or numeric mask (`!= 0` is foreground).
    connectivity:
        3D neighborhood connectivity: `6`, `18`, or `26` (default `26`).
        For 2D masks, `6` corresponds to 4-connectivity and `18`/`26` to 8-connectivity.

    Returns
    -------
    labels:
        `int32` array matching `mask.shape` with `0` for background and `1..n_objects`.
    n_objects:
        Number of connected components found.
    """
    conn = _validate_connectivity(connectivity)
    fg, is_2d = _as_3d_bool(mask)
    Z, Y, X = fg.shape
    if Z == 0 or Y == 0 or X == 0 or not np.any(fg):
        out = np.zeros((Y, X) if is_2d else (Z, Y, X), dtype=np.int32)
        return out, 0

    ndimage = _scipy_ndimage()
    if ndimage is not None and hasattr(ndimage, "label"):
        if is_2d:
            if conn == 6:
                structure = np.array(
                    [[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool
                )
            else:
                structure = np.ones((3, 3), dtype=bool)
            labels, n_obj = ndimage.label(fg[0], structure=structure)
        else:
            max_l1 = 1 if conn == 6 else (2 if conn == 18 else 3)
            grid = np.array([-1, 0, 1], dtype=np.int8)
            zz, yy, xx = np.meshgrid(grid, grid, grid, indexing="ij")
            structure = (np.abs(zz) + np.abs(yy) + np.abs(xx)) <= max_l1
            labels, n_obj = ndimage.label(fg, structure=structure)
        return np.asarray(labels, dtype=np.int32), int(n_obj)

    # Extract maximal X-runs `[xs, xe)` per `(z, y)` row in raster order.
    # Canonicalize via `not_equal(..., 0)` so non-canonical bool views (e.g.
    # uint8 255 viewed as bool) produce exact {0, 1} bytes for int8 diffing.
    padded = np.zeros((Z, Y, X + 2), dtype=bool)
    np.not_equal(fg, 0, out=padded[:, :, 1:-1])
    diffs = np.diff(padded.view(np.int8), axis=2)
    starts = np.argwhere(diffs == 1)
    ends = np.argwhere(diffs == -1)

    z_arr = starts[:, 0]
    y_arr = starts[:, 1]
    xs_arr = starts[:, 2]
    xe_arr = ends[:, 2]
    n_runs = len(z_arr)

    z_list = z_arr.tolist()
    y_list = y_arr.tolist()
    xs_list = xs_arr.tolist()
    xe_list = xe_arr.tolist()

    # Build row index table `row_bounds[r] = (start_idx, end_idx)` for `r = z * Y + y`.
    n_rows = Z * Y
    row_start = [-1] * n_rows
    row_end = [0] * n_rows
    prev_r = -1
    for i in range(n_runs):
        r = z_list[i] * Y + y_list[i]
        if r != prev_r:
            if prev_r >= 0:
                row_end[prev_r] = i
            row_start[r] = i
            prev_r = r
    if prev_r >= 0:
        row_end[prev_r] = n_runs

    # Disjoint-set union-find over runs.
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

    # Backward half-neighborhood `(dz, dy, allow_corner_touch)`.
    nbr_rules: tuple[tuple[int, int, bool], ...]
    if conn == 6:
        nbr_rules = ((-1, 0, False), (0, -1, False))
    elif conn == 18:
        nbr_rules = ((-1, 0, True), (0, -1, True), (-1, -1, False), (-1, 1, False))
    else:  # 26
        nbr_rules = ((-1, 0, True), (0, -1, True), (-1, -1, True), (-1, 1, True))

    for z in range(Z):
        z_base = z * Y
        for y in range(Y):
            r = z_base + y
            s1 = row_start[r]
            if s1 < 0:
                continue
            e1 = row_end[r]

            for dz, dy, touch in nbr_rules:
                nz = z + dz
                ny = y + dy
                if nz < 0 or ny < 0 or ny >= Y:
                    continue
                nr = nz * Y + ny
                s2 = row_start[nr]
                if s2 < 0:
                    continue
                e2 = row_end[nr]

                i = s1
                j = s2
                if touch:
                    # Two half-open runs `[xs1, xe1)` and `[xs2, xe2)` are 1-adjacent iff
                    # `xs1 <= xe2` and `xs2 <= xe1`.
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
                    # Strict X overlap: `xs1 < xe2` and `xs2 < xe1`.
                    while i < e1 and j < e2:
                        xs1, xe1 = xs_list[i], xe_list[i]
                        xs2, xe2 = xs_list[j], xe_list[j]
                        if xs1 < xe2 and xs2 < xe1:
                            _union(i, j)
                        if xe1 <= xe2:
                            i += 1
                        else:
                            j += 1

    # Assign canonical 1..n_objects labels in raster order of first appearance.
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

    # Paint all runs into `(Z, Y, X)` via a single vectorized X prefix sum.
    run_lbl_arr = np.asarray(run_labels, dtype=np.int32)
    delta = np.zeros((Z, Y, X + 1), dtype=np.int32)
    delta[z_arr, y_arr, xs_arr] = run_lbl_arr
    delta[z_arr, y_arr, xe_arr] = -run_lbl_arr
    labels_3d = np.cumsum(delta[:, :, :X], axis=2, dtype=np.int32)
    out = labels_3d[0] if is_2d else labels_3d
    return out, next_label


def _monotone_edt(lines: np.ndarray, d2: np.ndarray) -> np.ndarray:
    """Minimize f[q] + d2[abs(p-q)] on each row in O(n log n) work per row.

    The leftmost minimizing q cannot decrease as p increases: the difference
    between any two parabolas is linear in p. Split the output intervals at
    their midpoints, retaining the winner in both child search intervals.
    At each depth these intervals overlap only at endpoints, so packing all
    candidates for a batch takes linear space, even for very uneven splits.
    """
    m, n = lines.shape
    f = lines.reshape(-1)
    result = np.empty_like(f)
    # Absolute indices keep each line's sites and outputs in its own range.
    left = lo = np.arange(m) * n
    right = hi = left + n - 1
    while left.size:
        mid = (left + right) // 2
        # Pack ragged [lo, hi] runs back-to-back. Each group starts at
        # starts[i] in the packed array and at lo[i] in the input.
        counts = hi - lo + 1
        starts = np.cumsum(counts) - counts
        group = np.repeat(np.arange(mid.size), counts)
        q = np.arange(group.size) + (lo - starts)[group]
        with np.errstate(over="ignore"):
            costs = f[q] + d2[np.abs(q - mid[group])]
        best = np.minimum.reduceat(costs, starts)
        result[mid] = best
        if np.array_equal(left, right):
            break
        winner = np.minimum.reduceat(np.where(costs == best[group], q, f.size), starts)
        # If all costs overflow at mid, a site on the opposite side can
        # only get farther away. Split there to keep packed runs linear.
        winner = np.where(np.isinf(best), np.clip(mid, lo, hi), winner)
        lower = left < mid
        upper = mid < right
        left = np.concatenate((left[lower], mid[upper] + 1))
        right = np.concatenate((mid[lower] - 1, right[upper]))
        lo = np.concatenate((lo[lower], winner[upper]))
        hi = np.concatenate((winner[lower], hi[upper]))
    return result.reshape(m, n)


def _fh_pass_axis0(
    arr: np.ndarray,
    h: float,
    inf_val: float,
    *,
    inplace: bool = False,
) -> np.ndarray:
    """Apply the exact 1D squared Euclidean distance transform along axis 0 of (N, M)."""
    n, m = arr.shape
    out = arr if inplace else arr.copy()
    if n <= 1 or m == 0:
        return out

    # A site can improve a different row only if it is cheaper than its
    # immediate neighbor in that direction. On flat stretches this leaves
    # just the edges. Scan in blocks to avoid volume-sized boolean temporaries.
    active_mask = np.empty(m, dtype=bool)
    candidate = np.zeros(n, dtype=bool)
    block_size = max(1, 262144 // n)
    for start in range(0, m, block_size):
        block = arr[:, start:start + block_size]
        active_mask[start:start + block_size] = (
            np.any(block != 0, axis=0) & np.any(block < inf_val, axis=0)
        )
        candidate[:-1] |= np.any(block[:-1] < block[1:], axis=1)
        candidate[1:] |= np.any(block[1:] < block[:-1], axis=1)
    active = np.flatnonzero(active_mask)
    sites = np.flatnonzero(candidate)
    if not active.size or not sites.size:
        return out

    with np.errstate(over="ignore"):
        d2 = np.square(h * np.arange(n, dtype=np.float64))
    if sites.size <= 48 and n * sites.size <= 262144:
        # The measured crossover for dense lines was between 32 and 64 sites.
        # Reuse the distance table and bound the temporary to 2 MiB.
        penalty = d2[np.abs(sites[:, None] - np.arange(n))]
        chunk = max(1, 262144 // penalty.size)
        for start in range(0, active.size, chunk):
            idx = active[start:start + chunk]
            values = arr[sites[:, None], idx]
            with np.errstate(over="ignore"):
                best = np.min(penalty[:, :, None] + values[:, None, :], axis=0)
            if sites.size < n:  # Omitted sites can still win at their own row.
                np.minimum(best, arr[:, idx], out=best)
            out[:, idx] = best
    else:
        # The ragged search holds several index arrays per input element.
        chunk = max(1, 32768 // n)
        for start in range(0, active.size, chunk):
            idx = active[start:start + chunk]
            # Advanced indexing already isolates the inputs for in-place writes.
            out[:, idx] = _monotone_edt(arr[:, idx].T, d2).T
    return out


def _padded_fg_bbox_3d(fg: np.ndarray) -> tuple[int, int, int, int, int, int, bool]:
    """Return 1-voxel-padded bounding box `(z0, z1, y0, y1, x0, x1, cropped)` of `fg`."""
    Z, Y, X = fg.shape
    z_any = np.any(fg, axis=(1, 2))
    y_any = np.any(fg, axis=(0, 2))
    x_any = np.any(fg, axis=(0, 1))
    z0 = max(0, int(np.argmax(z_any)) - 1)
    z1 = min(Z, Z - int(np.argmax(z_any[::-1])) + 1)
    y0 = max(0, int(np.argmax(y_any)) - 1)
    y1 = min(Y, Y - int(np.argmax(y_any[::-1])) + 1)
    x0 = max(0, int(np.argmax(x_any)) - 1)
    x1 = min(X, X - int(np.argmax(x_any[::-1])) + 1)
    cropped = (z0 > 0) or (z1 < Z) or (y0 > 0) or (y1 < Y) or (x0 > 0) or (x1 < X)
    return z0, z1, y0, y1, x0, x1, cropped


def _binary_1d_sq_edt_last_axis(fg: np.ndarray, step: float, inf_val: float) -> np.ndarray:
    """Vectorized exact 1D squared EDT along the last axis of a boolean foreground mask."""
    width = fg.shape[-1]
    step_f = float(step)
    idx_dtype = np.int32 if width < (1 << 29) else np.int64
    xs = np.arange(width, dtype=idx_dtype)
    # Put missing sites at least a full line away, beyond every real distance.
    left = np.where(fg, -width, xs)
    right = np.where(fg, 2 * width, xs)
    np.maximum.accumulate(left, axis=-1, out=left)
    np.minimum.accumulate(right[..., ::-1], axis=-1, out=right[..., ::-1])
    np.subtract(xs, left, out=left)
    right -= xs
    np.minimum(left, right, out=left)
    missing = left >= width
    with np.errstate(over="ignore"):
        sq = np.where(missing, 0, left) * step_f
        np.square(sq, out=sq)
    sq[missing] = inf_val
    return sq


def distance_transform_3d(
    mask: np.ndarray,
    spacing: tuple[float, ...] = (1.0, 1.0, 1.0),
) -> np.ndarray:
    """Compute exact anisotropic Euclidean distance transform of foreground in `mask`.

    Uses vectorized binary 1D EDT along X followed by exact 1D squared-distance parabolic
    lower envelope passes along Y and Z inside the 1-voxel-padded foreground bounding box.

    Parameters
    ----------
    mask:
        2D `(Y, X)` or 3D `(Z, Y, X)` mask (`!= 0` foreground, `0` background).
    spacing:
        Voxel spacing `(sz, sy, sx)` (or `(sy, sx)` for 2D inputs).

    Returns
    -------
    edt:
        `float32` array of Euclidean distances from each foreground voxel to the nearest
        background (`0`) voxel (`0.0` at background voxels; `+inf` if no background exists).
    """
    fg, is_2d = _as_3d_bool(mask)
    sz, sy, sx = _normalize_spacing(spacing, is_2d=is_2d)
    Z, Y, X = fg.shape
    if Z == 0 or Y == 0 or X == 0:
        return np.zeros((Y, X) if is_2d else (Z, Y, X), dtype=np.float32)
    if not np.any(fg):
        return np.zeros((Y, X) if is_2d else (Z, Y, X), dtype=np.float32)
    if np.all(fg):
        return np.full((Y, X) if is_2d else (Z, Y, X), np.inf, dtype=np.float32)

    ndimage = _scipy_ndimage()
    if ndimage is not None and hasattr(ndimage, "distance_transform_edt"):
        arr_in = fg[0] if is_2d else fg
        sampling = (sy, sx) if is_2d else (sz, sy, sx)
        edt = ndimage.distance_transform_edt(arr_in, sampling=sampling)
        return np.asarray(edt, dtype=np.float32)

    # Exact 1-voxel-padded bounding box of foreground: every nearest background voxel for
    # any foreground voxel lies inside this box (moving closer along any outside axis stays bg).
    z0, z1, y0, y1, x0, x1, cropped = _padded_fg_bbox_3d(fg)
    sub_fg = fg[z0:z1, y0:y1, x0:x1] if cropped else fg
    sZ, sY, sX = sub_fg.shape

    # These passes only add nonnegative costs and take minima. Infinity
    # represents missing sites even when the squared diagonal overflows.
    inf_val = math.inf

    # Group small slices so the X and Y operations can run across many lines
    # at once. Bound the transposed scratch space to one plane or 16K voxels.
    sq = np.zeros((sZ, sY, sX), dtype=np.float64)
    batch = max(1, 16384 // (sY * sX))
    for start in range(0, sZ, batch):
        block = sub_fg[start:start + batch]
        if not np.any(block):
            continue
        yzx = np.ascontiguousarray(block.swapaxes(0, 1))
        squared = _binary_1d_sq_edt_last_axis(yzx, sx, inf_val)
        if sY > 1:
            _fh_pass_axis0(squared.reshape(sY, -1), sy, inf_val, inplace=True)
        sq[start:start + batch] = squared.swapaxes(0, 1)

    # Pass 3: Z axis -> reshape `(sZ, sY * sX)` in-place
    if sZ > 1:
        _fh_pass_axis0(sq.reshape(sZ, sY * sX), sz, inf_val, inplace=True)

    edt = np.zeros((Z, Y, X), dtype=np.float32) if cropped else np.empty(sq.shape, dtype=np.float32)
    np.sqrt(sq, out=edt[z0:z1, y0:y1, x0:x1])
    return edt[0] if is_2d else edt


def _local_maxima_mask_3d(edt: np.ndarray, fg: np.ndarray, min_distance: float) -> np.ndarray:
    """Return boolean mask of 26-neighborhood local maxima in `edt` inside `fg`."""
    thresh = float(min_distance) if min_distance > 0.0 else 0.0
    cand = (fg & (edt >= thresh)) if min_distance > 0.0 else (fg & (edt > 0.0))
    cz, cy, cx = np.nonzero(cand)
    if cz.size == 0:
        return np.zeros(edt.shape, dtype=bool)

    bz0, bz1 = int(np.min(cz)), int(np.max(cz)) + 1
    by0, by1 = int(np.min(cy)), int(np.max(cy)) + 1
    bx0, bx1 = int(np.min(cx)), int(np.max(cx)) + 1
    sub_edt = edt[bz0:bz1, by0:by1, bx0:bx1]
    padded_sub = np.pad(sub_edt, 1, mode="constant", constant_values=-np.inf)

    if cz.size <= 250_000 and cz.size * 4 <= sub_edt.size:
        lz = cz - bz0 + 1
        ly = cy - by0 + 1
        lx = cx - bx0 + 1
        vals = padded_sub[lz, ly, lx]
        keep = np.ones(vals.shape, dtype=bool)
        for dz, dy, dx in _neighbor_offsets_3d(26):
            nb = padded_sub[lz + dz, ly + dy, lx + dx]
            keep &= vals >= nb
            n_keep = int(np.count_nonzero(keep))
            if n_keep == 0:
                return np.zeros(edt.shape, dtype=bool)
            if n_keep * 2 < lz.size:
                cz, cy, cx = cz[keep], cy[keep], cx[keep]
                lz, ly, lx = lz[keep], ly[keep], lx[keep]
                vals = vals[keep]
                keep = np.ones(vals.shape, dtype=bool)
        out = np.zeros(edt.shape, dtype=bool)
        out[cz[keep], cy[keep], cx[keep]] = True
        return out

    sZ, sY, sX = sub_edt.shape
    max_nb = np.full(sub_edt.shape, -np.inf, dtype=edt.dtype)
    for dz, dy, dx in _neighbor_offsets_3d(26):
        np.maximum(
            max_nb,
            padded_sub[1 + dz : 1 + dz + sZ, 1 + dy : 1 + dy + sY, 1 + dx : 1 + dx + sX],
            out=max_nb,
        )
    out = np.zeros(edt.shape, dtype=bool)
    out[bz0:bz1, by0:by1, bx0:bx1] = cand[bz0:bz1, by0:by1, bx0:bx1] & (sub_edt >= max_nb)
    return out


def _select_separated_seeds(
    cand_mask: np.ndarray,
    edt: np.ndarray,
    spacing: tuple[float, float, float],
    min_distance: float,
) -> np.ndarray:
    """Group candidate plateau maxima and enforce `min_distance` physical peak separation."""
    peak_labels, n_peaks = label_objects_3d(cand_mask, connectivity=26)
    if n_peaks == 0:
        return peak_labels

    sz, sy, sx = spacing
    zs, ys, xs = np.nonzero(peak_labels)
    lbls = peak_labels[zs, ys, xs]
    vals = edt[zs, ys, xs]

    # Accumulate peak height and centroid per plateau component.
    counts = np.bincount(lbls, minlength=n_peaks + 1)
    sum_z = np.bincount(lbls, weights=zs, minlength=n_peaks + 1)
    sum_y = np.bincount(lbls, weights=ys, minlength=n_peaks + 1)
    sum_x = np.bincount(lbls, weights=xs, minlength=n_peaks + 1)

    max_val = np.zeros(n_peaks + 1, dtype=np.float64)
    np.maximum.at(max_val, lbls, vals)

    # Order peaks by descending EDT height, tie-breaking by original label order.
    order = sorted(range(1, n_peaks + 1), key=lambda pid: (-max_val[pid], pid))

    accepted_coords: list[tuple[float, float, float]] = []
    remap = np.zeros(n_peaks + 1, dtype=np.int32)
    min_d2 = float(min_distance) ** 2 if min_distance > 0.0 else 0.0
    next_id = 0

    for pid in order:
        c = float(counts[pid])
        if c <= 0.0:
            continue
        pz = (sum_z[pid] / c) * sz
        py = (sum_y[pid] / c) * sy
        px = (sum_x[pid] / c) * sx
        if min_d2 > 0.0:
            too_close = False
            for az, ay, ax in accepted_coords:
                d2 = (pz - az) ** 2 + (py - ay) ** 2 + (px - ax) ** 2
                if d2 < min_d2:
                    too_close = True
                    break
            if too_close:
                continue
        next_id += 1
        remap[pid] = next_id
        accepted_coords.append((pz, py, px))

    return remap[peak_labels]


def watershed_3d(
    mask: np.ndarray,
    min_distance: float = 2.0,
    spacing: tuple[float, ...] = (1.0, 1.0, 1.0),
    connectivity: int = 6,
) -> tuple[np.ndarray, int]:
    """Separate touching 3D objects in `mask` using distance-transform seeded watershed.

    Parameters
    ----------
    mask:
        2D `(Y, X)` or 3D `(Z, Y, X)` foreground mask.
    min_distance:
        Minimum EDT value and minimum physical distance between distinct peak seeds.
    spacing:
        Voxel spacing `(sz, sy, sx)` (or `(sy, sx)` for 2D inputs).
    connectivity:
        Watershed flood connectivity: `6`, `18`, or `26` (default `6`).

    Returns
    -------
    labels:
        `int32` array matching `mask.shape` with `0` for background and `1..n_objects`.
    n_objects:
        Number of segmented objects.
    """
    conn = _validate_connectivity(connectivity)
    if not math.isfinite(float(min_distance)) or float(min_distance) < 0.0:
        raise ValueError(f"min_distance must be finite and >= 0; got {min_distance!r}")

    fg, is_2d = _as_3d_bool(mask)
    spacing_3d = _normalize_spacing(spacing, is_2d=is_2d)
    Z, Y, X = fg.shape
    if Z == 0 or Y == 0 or X == 0 or not np.any(fg):
        out = np.zeros((Y, X) if is_2d else (Z, Y, X), dtype=np.int32)
        return out, 0

    if np.all(fg):
        out = np.ones((Y, X) if is_2d else (Z, Y, X), dtype=np.int32)
        return out, 1

    z0, z1, y0, y1, x0, x1, cropped = _padded_fg_bbox_3d(fg)
    sub_fg = fg[z0:z1, y0:y1, x0:x1] if cropped else fg
    sZ, sY, sX = sub_fg.shape

    # On sparse 3D volumes without SciPy, compute EDT per 26-connected component tight
    # bbox (avoiding full-background EDT) while keeping seed separation global.
    edt: np.ndarray | None = None
    if (
        not is_2d
        and sub_fg.size >= 16384
        and int(np.count_nonzero(sub_fg)) * 4 < sub_fg.size
        and _scipy_ndimage() is None
    ):
        comp_lbl, n_comp = label_objects_3d(sub_fg, connectivity=26)
        if n_comp >= 2:
            cz, cy, cx = np.nonzero(comp_lbl)
            cids = comp_lbl[cz, cy, cx]
            z_min = np.full(n_comp + 1, sZ, dtype=np.intp)
            z_max = np.zeros(n_comp + 1, dtype=np.intp)
            y_min = np.full(n_comp + 1, sY, dtype=np.intp)
            y_max = np.zeros(n_comp + 1, dtype=np.intp)
            x_min = np.full(n_comp + 1, sX, dtype=np.intp)
            x_max = np.zeros(n_comp + 1, dtype=np.intp)
            np.minimum.at(z_min, cids, cz)
            np.maximum.at(z_max, cids, cz)
            np.minimum.at(y_min, cids, cy)
            np.maximum.at(y_max, cids, cy)
            np.minimum.at(x_min, cids, cx)
            np.maximum.at(x_max, cids, cx)
            edt = np.zeros(sub_fg.shape, dtype=np.float32)
            for cid in range(1, n_comp + 1):
                bz0 = max(0, int(z_min[cid]) - 1)
                bz1 = min(sZ, int(z_max[cid]) + 2)
                by0 = max(0, int(y_min[cid]) - 1)
                by1 = min(sY, int(y_max[cid]) + 2)
                bx0 = max(0, int(x_min[cid]) - 1)
                bx1 = min(sX, int(x_max[cid]) + 2)
                c_mask = comp_lbl[bz0:bz1, by0:by1, bx0:bx1] == cid
                c_edt = distance_transform_3d(c_mask, spacing=spacing_3d)
                edt_slice = edt[bz0:bz1, by0:by1, bx0:bx1]
                edt_slice[c_mask] = c_edt[c_mask]

    if edt is None:
        edt = distance_transform_3d(sub_fg, spacing=spacing_3d)
    cand_mask = _local_maxima_mask_3d(edt, sub_fg, float(min_distance))
    seeds = _select_separated_seeds(cand_mask, edt, spacing_3d, float(min_distance))
    n_objects = int(seeds.max())
    if n_objects == 0:
        out = np.zeros((Y, X) if is_2d else (Z, Y, X), dtype=np.int32)
        return out, 0

    # Pad cropped bbox by 1 voxel on all faces and index flat memoryviews/bytearrays.
    pz, py, px = sZ + 2, sY + 2, sX + 2
    sy_p = px
    sz_p = py * px

    fg_pad = np.pad(sub_fg, 1, mode="constant", constant_values=False).astype(np.uint8, copy=False).ravel()
    fg_ba = bytearray(fg_pad.tobytes())
    lbl_arr = np.pad(seeds, 1, mode="constant", constant_values=0).astype(np.int32, copy=False).ravel()
    lbl_mv = memoryview(lbl_arr)
    queued_ba = bytearray((lbl_arr != 0).astype(np.uint8).tobytes())

    deltas = tuple(
        dz * sz_p + dy * sy_p + dx for dz, dy, dx in _neighbor_offsets_3d(conn)
    )

    seed_zs, seed_ys, seed_xs = np.nonzero(seeds)
    u_vals = np.unique(edt[sub_fg])
    n_levels = int(u_vals.size)

    if 0 < n_levels <= 65_536:
        rank_sub = ((n_levels - 1) - np.searchsorted(u_vals, edt)).astype(np.int32)
        rank_arr = np.pad(rank_sub, 1, mode="constant", constant_values=0).ravel()
        rank_mv = memoryview(rank_arr)
        buckets: list[deque[int]] = [deque() for _ in range(n_levels)]
        active_levels: list[int] = []
        heappop = heapq.heappop
        heappush = heapq.heappush

        for sz_i, sy_i, sx_i in zip(seed_zs.tolist(), seed_ys.tolist(), seed_xs.tolist(), strict=False):
            s_idx = (sz_i + 1) * sz_p + (sy_i + 1) * sy_p + (sx_i + 1)
            s_lbl = lbl_mv[s_idx]
            for d in deltas:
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
                for d in deltas:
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
        edt_pad = np.pad(edt, 1, mode="constant", constant_values=0.0).astype(np.float32, copy=False).ravel()
        edt_mv = memoryview(edt_pad)
        heap: list[tuple[float, int, int]] = []
        seq = 0
        heappop = heapq.heappop
        heappush = heapq.heappush

        for sz_i, sy_i, sx_i in zip(seed_zs.tolist(), seed_ys.tolist(), seed_xs.tolist(), strict=False):
            s_idx = (sz_i + 1) * sz_p + (sy_i + 1) * sy_p + (sx_i + 1)
            s_lbl = lbl_mv[s_idx]
            for d in deltas:
                n_idx = s_idx + d
                if fg_ba[n_idx] and not queued_ba[n_idx]:
                    queued_ba[n_idx] = 1
                    lbl_mv[n_idx] = s_lbl
                    seq += 1
                    heappush(heap, (-edt_mv[n_idx], seq, n_idx))

        while heap:
            _, _, idx = heappop(heap)
            lbl = lbl_mv[idx]
            for d in deltas:
                n_idx = idx + d
                if fg_ba[n_idx] and not queued_ba[n_idx]:
                    queued_ba[n_idx] = 1
                    lbl_mv[n_idx] = lbl
                    seq += 1
                    heappush(heap, (-edt_mv[n_idx], seq, n_idx))

    sub_labels = lbl_arr.reshape(pz, py, px)[1:-1, 1:-1, 1:-1]
    if cropped:
        labels_3d = np.zeros((Z, Y, X), dtype=np.int32)
        labels_3d[z0:z1, y0:y1, x0:x1] = sub_labels
    else:
        labels_3d = sub_labels.copy()
    out = labels_3d[0] if is_2d else labels_3d
    return out, n_objects


def measure_objects_3d(
    labels: np.ndarray,
    intensity: np.ndarray | None = None,
    spacing: tuple[float, ...] | None = None,
    unit: str | None = None,
    origin: tuple[float, ...] | None = None,
) -> list[dict[str, Any]]:
    """Measure morphological and intensity properties of labeled 3D (or 2D) objects.

    Parameters
    ----------
    labels:
        2D `(Y, X)` or 3D `(Z, Y, X)` integer label image (`0` = background, `> 0` = objects).
    intensity:
        Optional intensity image matching `labels.shape`.
    spacing:
        Voxel spacing `(sz, sy, sx)` (or `(sy, sx)` for 2D inputs), defaulting to ones.
    unit:
        Spatial unit label stored alongside measurements (default `"pixel"`).
    origin:
        ImageJ origin in pixel indices, in array order ZYX (or YX for 2D),
        the reverse of Calibration's XYZ fields. Physical centroids use
        `(index - origin) * spacing`. The default origin is zero.

    Returns
    -------
    rows:
        List of per-object dicts sorted by ascending `label`.
    """
    raw_lbl = np.asarray(labels)
    if raw_lbl.ndim == 2:
        lbl3d = raw_lbl[np.newaxis, :, :]
        is_2d = True
    elif raw_lbl.ndim == 3:
        lbl3d = raw_lbl
        is_2d = False
    else:
        raise ValueError(f"labels must be 2-D or 3-D; got shape {raw_lbl.shape}")

    if not np.issubdtype(lbl3d.dtype, np.integer):
        raise ValueError(f"labels must have an integer dtype; got {lbl3d.dtype}")

    if spacing is None:
        spacing = (1.0, 1.0, 1.0)
    sz, sy, sx = _normalize_spacing(spacing, is_2d=is_2d)
    oz, oy, ox = _normalize_origin(origin, is_2d=is_2d)
    if unit is None:
        unit = "pixel"

    int3d: np.ndarray | None = None
    if intensity is not None:
        raw_int = np.asarray(intensity)
        if raw_int.shape != raw_lbl.shape:
            raise ValueError(
                f"intensity shape {raw_int.shape} does not match labels shape {raw_lbl.shape}"
            )
        int3d = (raw_int[np.newaxis, :, :] if is_2d else raw_int).astype(np.float64, copy=False)

    fg_mask = lbl3d > 0
    if not np.any(fg_mask):
        return []

    zs, ys, xs = np.nonzero(fg_mask)
    fg_labels = lbl3d[zs, ys, xs]
    unique_labels, inv = np.unique(fg_labels, return_inverse=True)
    n_obj = len(unique_labels)

    counts = np.bincount(inv, minlength=n_obj)
    sum_z = np.bincount(inv, weights=zs, minlength=n_obj)
    sum_y = np.bincount(inv, weights=ys, minlength=n_obj)
    sum_x = np.bincount(inv, weights=xs, minlength=n_obj)

    min_z = np.full(n_obj, lbl3d.shape[0], dtype=np.int64)
    max_z = np.full(n_obj, -1, dtype=np.int64)
    min_y = np.full(n_obj, lbl3d.shape[1], dtype=np.int64)
    max_y = np.full(n_obj, -1, dtype=np.int64)
    min_x = np.full(n_obj, lbl3d.shape[2], dtype=np.int64)
    max_x = np.full(n_obj, -1, dtype=np.int64)

    np.minimum.at(min_z, inv, zs)
    np.maximum.at(max_z, inv, zs)
    np.minimum.at(min_y, inv, ys)
    np.maximum.at(max_y, inv, ys)
    np.minimum.at(min_x, inv, xs)
    np.maximum.at(max_x, inv, xs)

    # Exposed voxel face areas weighted by spacing.
    pad = np.pad(lbl3d, 1, mode="constant", constant_values=0)
    center = pad[1:-1, 1:-1, 1:-1]
    inv_vol = np.full(lbl3d.shape, -1, dtype=np.intp)
    inv_vol[zs, ys, xs] = inv

    area_z = sy * sx
    area_y = sz * sx
    area_x = sz * sy

    faces_z = np.zeros(n_obj, dtype=np.int64)
    faces_y = np.zeros(n_obj, dtype=np.int64)
    faces_x = np.zeros(n_obj, dtype=np.int64)

    for diff_mask, acc in (
        (fg_mask & (center != pad[:-2, 1:-1, 1:-1]), faces_z),
        (fg_mask & (center != pad[2:, 1:-1, 1:-1]), faces_z),
        (fg_mask & (center != pad[1:-1, :-2, 1:-1]), faces_y),
        (fg_mask & (center != pad[1:-1, 2:, 1:-1]), faces_y),
        (fg_mask & (center != pad[1:-1, 1:-1, :-2]), faces_x),
        (fg_mask & (center != pad[1:-1, 1:-1, 2:]), faces_x),
    ):
        if np.any(diff_mask):
            acc += np.bincount(inv_vol[diff_mask], minlength=n_obj)

    surface_areas = (
        faces_z.astype(np.float64) * area_z
        + faces_y.astype(np.float64) * area_y
        + faces_x.astype(np.float64) * area_x
    )

    if int3d is not None:
        vals = int3d[zs, ys, xs]
        val_sum = np.bincount(inv, weights=vals, minlength=n_obj)
        val_means = val_sum / counts.astype(np.float64)
        with np.errstate(invalid="ignore", over="ignore"):
            diffs = vals - val_means[inv]
            val_ss = np.bincount(inv, weights=diffs * diffs, minlength=n_obj)
        val_min = np.full(n_obj, np.inf, dtype=np.float64)
        val_max = np.full(n_obj, -np.inf, dtype=np.float64)
        with np.errstate(invalid="ignore", over="ignore"):
            np.minimum.at(val_min, inv, vals)
            np.maximum.at(val_max, inv, vals)
            wsum_z = np.bincount(inv, weights=vals * zs, minlength=n_obj)
            wsum_y = np.bincount(inv, weights=vals * ys, minlength=n_obj)
            wsum_x = np.bincount(inv, weights=vals * xs, minlength=n_obj)

    voxel_vol = sz * sy * sx
    rows: list[dict[str, Any]] = []
    for idx in range(n_obj):
        vc = int(counts[idx])
        cz = float(sum_z[idx] / vc)
        cy = float(sum_y[idx] / vc)
        cx = float(sum_x[idx] / vc)
        row: dict[str, Any] = {
            "label": int(unique_labels[idx]),
            "voxel_count": vc,
            "volume": float(vc * voxel_vol),
            "surface_area": float(surface_areas[idx]),
            "centroid_z": cz,
            "centroid_y": cy,
            "centroid_x": cx,
            "centroid_phys_z": (cz - oz) * sz,
            "centroid_phys_y": (cy - oy) * sy,
            "centroid_phys_x": (cx - ox) * sx,
            "bbox": (
                int(min_z[idx]),
                int(min_y[idx]),
                int(min_x[idx]),
                int(max_z[idx]) + 1,
                int(max_y[idx]) + 1,
                int(max_x[idx]) + 1,
            ),
            "unit": str(unit),
        }
        if int3d is not None:
            s1 = float(val_sum[idx])
            mean_v = float(val_means[idx])
            var_v = max(0.0, float(val_ss[idx]) / vc)
            if s1 != 0.0:
                with np.errstate(invalid="ignore", over="ignore"):
                    wcz = float(wsum_z[idx] / s1)
                    wcy = float(wsum_y[idx] / s1)
                    wcx = float(wsum_x[idx] / s1)
            else:
                wcz, wcy, wcx = cz, cy, cx
            row.update(
                {
                    "mean": float(mean_v),
                    "std": float(math.sqrt(var_v)),
                    "min": float(val_min[idx]),
                    "max": float(val_max[idx]),
                    "integrated_density": s1,
                    "weighted_centroid_z": wcz,
                    "weighted_centroid_y": wcy,
                    "weighted_centroid_x": wcx,
                    "weighted_centroid_phys_z": (wcz - oz) * sz,
                    "weighted_centroid_phys_y": (wcy - oy) * sy,
                    "weighted_centroid_phys_x": (wcx - ox) * sx,
                }
            )
        rows.append(row)

    return rows


class _ObjectResultsTable(ResultsTable):
    """Accept ImageJ's 'Label' lookup without duplicating the 'label' column in CSV."""

    def get_string_value(self, column, row: int) -> str:
        if column == "Label" and not self.column_exists("Label") and self.column_exists("label"):
            column = "label"
        return super().get_string_value(column, row)


def objects_3d_to_results_table(
    rows: list[dict[str, Any]],
    show: bool = False,
) -> ResultsTable:
    """Convert measurements to a ResultsTable, preserving exact decimal label IDs."""
    rt = _ObjectResultsTable()
    rt.title = "Results"
    for row in rows:
        rt.increment_counter()
        for key, val in row.items():
            if key == "bbox" and isinstance(val, (tuple, list)) and len(val) == 6:
                for b_name, b_val in zip(
                    ("bbox_z0", "bbox_y0", "bbox_x0", "bbox_z1", "bbox_y1", "bbox_x1"),
                    val, strict=False
                ):
                    rt.add_value(b_name, float(b_val))
            elif val is None:
                rt.add_value(str(key), math.nan)
            elif isinstance(val, str):
                rt.add_value(str(key), val)
            elif key in ("label", "Label") and isinstance(val, (int, np.integer)):
                # IJ1 auto-formats only Java int values as bare digits. Larger
                # numbers can pin the entire column to fixed precision or round
                # to scientific notation, even when a double holds the exact ID.
                label = int(val)
                rt.add_value(key, label if -(2**31) <= label < 2**31 else str(label))
            else:
                rt.add_value(str(key), float(val))

    if show:
        if IJ.get_text_panel() is None:
            rt.show("Results")
            analyzer.set_results_table(rt)
        else:
            rt.show("Results")
    return rt
