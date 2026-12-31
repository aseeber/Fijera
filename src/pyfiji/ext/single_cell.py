"""NOT A TRANSCRIPTION — cleanroom Layer-B hierarchical single-cell, subcellular, and spatial neighborhood suite.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6;
optional `pandas` and `anndata` are lazy-imported only when requested):
  * `relate_objects`: vectorized 2D/3D parent-child object hierarchy linking by overlap.
  * `assign_spots_to_cells`: 2D/3D spot-to-cell/nucleus assignment with distance gating
    and compartment classification (`"nucleus"`, `"cytoplasm"`, `"extracellular"`).
  * `colocalize_by_label`: single-pass `np.bincount` per-cell Pearson, Manders, and
    Li ICQ metrics with zero per-cell Python pixel loops.
  * `object_colocalize`: 2D/3D object-based IoU, Dice, nearest-centroid distance, and
    optional CSR permutation p-value.
  * `ripley_k_cross`: bivariate border-corrected Ripley's $K_{AB}(r)$ and $L_{AB}(r) - r$.
  * `measure_objects`: unified 2D/3D multi-channel morphology, radial intensity shells,
    neighbor contact adjacency, and optional background subtraction / DataFrame / AnnData export.
  * `to_anndata` / `from_anndata`: lazy `anndata.AnnData` exporter (populating
    `obsm["spatial"]` when centroid or coordinate columns exist) and zero-dependency
    importer from real or duck-typed `AnnData` objects.
"""
from __future__ import annotations

import importlib
import itertools
import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from pyfiji.ext import analysis3d, segmentation
from pyfiji.ij1 import background_subtracter, image_processor
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ImagePlus

__all__ = [
    "assign_spots_to_cells",
    "colocalize_by_label",
    "from_anndata",
    "measure_objects",
    "object_colocalize",
    "relate_objects",
    "ripley_k_cross",
    "to_anndata",
]

_VALID_BG_METHODS = ("rolling_ball", "percentile")


def _require_non_bool_float(
    val: Any,
    name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(val, (bool, np.bool_)) or not isinstance(val, (int, float, np.number)):
        raise ValueError(f"{name} must be a numeric scalar; got {val!r}")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite; got {val!r}")
    if minimum is not None and fval < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {val!r}")
    if maximum is not None and fval > maximum:
        raise ValueError(f"{name} must be <= {maximum}; got {val!r}")
    return fval


def _require_non_bool_int(val: Any, name: str, *, minimum: int = 0) -> int:
    if isinstance(val, (bool, np.bool_)) or not isinstance(val, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}; got {val!r}")
    ival = int(val)
    if ival < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {val!r}")
    return ival


def _to_label_nd(labels: ImagePlus | np.ndarray, name: str = "labels") -> np.ndarray:
    """Convert 2D or 3D array or `ImagePlus` into a non-negative `int32` label array."""
    if isinstance(labels, ImagePlus):
        n_t, n_z, n_c, _, _ = labels.planes.shape
        if n_t != 1 or n_c != 1:
            raise ValueError(
                f"{name} ImagePlus must have nT=1 and nC=1; got shape {labels.planes.shape}"
            )
        if n_z == 1:
            raw = np.asarray(labels.planes.plane(0, 0, 0))
        else:
            raw = np.stack(
                [np.asarray(labels.planes.plane(0, z, 0)) for z in range(n_z)],
                axis=0,
            )
    else:
        raw = np.asarray(labels)

    if raw.ndim not in (2, 3):
        raise ValueError(f"{name} must be a 2-D or 3-D array; got shape {raw.shape}")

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


def _to_signal_nd(
    image: ImagePlus | np.ndarray,
    expected_shape: tuple[int, ...],
    name: str = "image",
) -> np.ndarray:
    """Extract a 2D or 3D `float64` intensity array matching `expected_shape`."""
    if isinstance(image, ImagePlus):
        n_t, n_z, n_c, _h, _w = image.planes.shape
        if len(expected_shape) == 2:
            if n_t != 1 or n_z != 1 or n_c != 1:
                raise ValueError(
                    f"{name} ImagePlus must be single-plane for 2D labels; got shape {image.planes.shape}"
                )
            plane = image.planes.plane(0, 0, 0)
            if image.image_type == COLOR_RGB:
                arr = segmentation._unpack_rgb_luminance(plane)
            else:
                arr = np.asarray(plane, dtype=np.float64)
        else:
            if n_t != 1 or n_c != 1:
                raise ValueError(
                    f"{name} ImagePlus must have nT=1 and nC=1 for 3D labels; got shape {image.planes.shape}"
                )
            planes = []
            for z in range(n_z):
                plane = image.planes.plane(0, z, 0)
                if image.image_type == COLOR_RGB:
                    planes.append(segmentation._unpack_rgb_luminance(plane))
                else:
                    planes.append(np.asarray(plane, dtype=np.float64))
            arr = np.stack(planes, axis=0)
    else:
        arr = np.asarray(image, dtype=np.float64)

    if arr.shape != expected_shape:
        raise ValueError(
            f"{name} shape {arr.shape} does not match labels shape {expected_shape}"
        )
    return np.ascontiguousarray(arr, dtype=np.float64)


def relate_objects(
    parent_labels: ImagePlus | np.ndarray,
    child_labels: ImagePlus | np.ndarray,
    *,
    min_overlap: float = 0.5,
) -> dict[str, Any]:
    """Link 2D or 3D child objects to enclosing parent objects by overlap fraction.

    Parameters
    ----------
    parent_labels, child_labels:
        2D `(Y, X)` or 3D `(Z, Y, X)` non-negative integer label arrays of identical shape.
    min_overlap:
        Minimum fraction of child pixels/voxels overlapping a parent required to link
        (`0.0 <= min_overlap <= 1.0`).

    Returns
    -------
    result:
        Dict with `child_to_parent` (`dict[int, int]`), `parent_to_children`
        (`dict[int, list[int]]`), `child_counts` (`dict[int, int]`), and `rows`
        (`list[dict]`).
    """
    p_arr = _to_label_nd(parent_labels, "parent_labels")
    c_arr = _to_label_nd(child_labels, "child_labels")
    if p_arr.shape != c_arr.shape:
        raise ValueError(
            f"parent_labels shape {p_arr.shape} does not match child_labels shape {c_arr.shape}"
        )
    min_ov = _require_non_bool_float(min_overlap, "min_overlap", minimum=0.0, maximum=1.0)

    p_flat = p_arr.ravel()
    c_flat = c_arr.ravel()

    p_pos = p_flat[p_flat > 0]
    parent_ids = [int(v) for v in np.unique(p_pos)] if p_pos.size > 0 else []
    parent_to_children: dict[int, list[int]] = {pid: [] for pid in parent_ids}

    c_mask = c_flat > 0
    if not np.any(c_mask):
        return {
            "child_to_parent": {},
            "parent_to_children": parent_to_children,
            "child_counts": {pid: 0 for pid in parent_ids},
            "rows": [],
        }

    c_fg = c_flat[c_mask].astype(np.int64, copy=False)
    p_fg = p_flat[c_mask].astype(np.int64, copy=False)
    unique_children, child_sizes = np.unique(c_fg, return_counts=True)

    both_mask = p_fg > 0
    best_parent: dict[int, tuple[int, int]] = {}
    if np.any(both_mask):
        c_both = c_fg[both_mask]
        p_both = p_fg[both_mask]
        stride = int(np.max(p_both)) + 1
        packed = c_both * stride + p_both
        uniq_pairs, pair_counts = np.unique(packed, return_counts=True)
        for key, cnt in zip(uniq_pairs.tolist(), pair_counts.tolist(), strict=True):
            cid = int(key // stride)
            pid = int(key % stride)
            prev = best_parent.get(cid)
            if prev is None or cnt > prev[0] or (cnt == prev[0] and pid < prev[1]):
                best_parent[cid] = (cnt, pid)

    child_to_parent: dict[int, int] = {}
    rows: list[dict[str, Any]] = []
    for cid_val, csize_val in zip(unique_children.tolist(), child_sizes.tolist(), strict=True):
        cid = int(cid_val)
        csize = int(csize_val)
        cand = best_parent.get(cid)
        if cand is not None:
            ov_px, cand_pid = cand
            frac = float(ov_px) / float(csize)
        else:
            ov_px, cand_pid, frac = 0, 0, 0.0

        if cand_pid > 0 and frac >= min_ov and ov_px > 0:
            assigned_pid = cand_pid
            child_to_parent[cid] = assigned_pid
            parent_to_children[assigned_pid].append(cid)
        else:
            assigned_pid = 0

        rows.append(
            {
                "child_id": cid,
                "parent_id": assigned_pid,
                "overlap_pixels": ov_px,
                "child_pixels": csize,
                "overlap_fraction": frac,
            }
        )

    child_counts = {pid: len(children) for pid, children in parent_to_children.items()}
    return {
        "child_to_parent": child_to_parent,
        "parent_to_children": parent_to_children,
        "child_counts": child_counts,
        "rows": rows,
    }


def _extract_spot_records(
    spots: Sequence[Any] | np.ndarray,
    ndim: int,
) -> list[tuple[int, float, float, float]]:
    """Normalize `Spot`, `Emitter`, dicts, or `(N, 2/3)` coordinates into `(id, z, y, x)`."""
    if isinstance(spots, np.ndarray):
        arr = np.asarray(spots, dtype=np.float64)
        if arr.size == 0:
            return []
        if arr.ndim != 2 or arr.shape[1] not in (2, 3):
            raise ValueError(f"spots array must have shape (N, 2) or (N, 3); got {arr.shape}")
        records: list[tuple[int, float, float, float]] = []
        if arr.shape[1] == 2:
            for idx, (y, x) in enumerate(arr.tolist()):
                records.append((idx, 0.0, float(y), float(x)))
        else:
            for idx, (z, y, x) in enumerate(arr.tolist()):
                records.append((idx, float(z), float(y), float(x)))
        return records

    if isinstance(spots, (str, bytes)):
        raise ValueError("spots cannot be a string or bytes")

    items = list(spots)
    if not items:
        return []

    records = []
    for idx, item in enumerate(items):
        if isinstance(item, Mapping):
            y = float(item["y"])
            x = float(item["x"])
            z = float(item.get("z", 0.0))
            sid = int(item.get("id", item.get("spot_id", idx)))
            records.append((sid, z, y, x))
        elif hasattr(item, "x") and hasattr(item, "y"):
            y = float(item.y)
            x = float(item.x)
            z = float(getattr(item, "z", 0.0))
            raw_id = getattr(item, "id", idx)
            sid = int(raw_id) if raw_id is not None else idx
            records.append((sid, z, y, x))
        elif isinstance(item, (Sequence, np.ndarray)) and len(item) in (2, 3):
            if len(item) == 2:
                records.append((idx, 0.0, float(item[0]), float(item[1])))
            else:
                records.append((idx, float(item[0]), float(item[1]), float(item[2])))
        else:
            raise TypeError(f"Unsupported spot entry at index {idx}: {item!r}")

    if ndim == 2 and any(not math.isfinite(y) or not math.isfinite(x) for _, _, y, x in records):
        raise ValueError("Spot coordinates must be finite")
    if ndim == 3 and any(
        not math.isfinite(z) or not math.isfinite(y) or not math.isfinite(x)
        for _, z, y, x in records
    ):
        raise ValueError("Spot coordinates must be finite")
    return records


def assign_spots_to_cells(
    spots: Sequence[Any] | np.ndarray,
    cell_labels: ImagePlus | np.ndarray,
    *,
    nuclei_labels: ImagePlus | np.ndarray | None = None,
    max_distance: float = 0.0,
) -> list[dict[str, Any]]:
    """Assign 2D or 3D spots to enclosing or nearest-within-`max_distance` cells.

    Supports `Spot`, `Emitter`, dicts, or `(N, 2)` / `(N, 3)` coordinate arrays.
    """
    cells = _to_label_nd(cell_labels, "cell_labels")
    nuclei: np.ndarray | None = None
    if nuclei_labels is not None:
        nuclei = _to_label_nd(nuclei_labels, "nuclei_labels")
        if nuclei.shape != cells.shape:
            raise ValueError(
                f"nuclei_labels shape {nuclei.shape} does not match cell_labels shape {cells.shape}"
            )

    max_d = _require_non_bool_float(max_distance, "max_distance", minimum=0.0)
    ndim = cells.ndim
    records = _extract_spot_records(spots, ndim)
    if not records:
        return []

    has_fg = bool(np.any(cells > 0))

    def _nearest_cell_in_radius(coord: tuple[float, ...]) -> tuple[int, float]:
        if not has_fg or max_d <= 0.0:
            return (0, math.inf)

        r_int = int(math.ceil(max_d)) + 1
        if ndim == 2:
            cy, cx = coord
            h, w = cells.shape
            y0 = max(0, int(math.floor(cy)) - r_int)
            y1 = min(h, int(math.ceil(cy)) + r_int + 1)
            x0 = max(0, int(math.floor(cx)) - r_int)
            x1 = min(w, int(math.ceil(cx)) + r_int + 1)
            if y0 >= y1 or x0 >= x1:
                return (0, math.inf)
            patch = cells[y0:y1, x0:x1]
            pys, pxs = np.nonzero(patch > 0)
            if pys.size == 0:
                return (0, math.inf)
            d2 = (pys.astype(np.float64) + y0 - cy) ** 2 + (pxs.astype(np.float64) + x0 - cx) ** 2
            best_i = int(np.argmin(d2))
            best_d = math.sqrt(float(d2[best_i]))
            if best_d <= max_d:
                return (int(patch[pys[best_i], pxs[best_i]]), best_d)
            return (0, math.inf)

        cz, cy, cx = coord
        nz, nh, nw = cells.shape
        z0 = max(0, int(math.floor(cz)) - r_int)
        z1 = min(nz, int(math.ceil(cz)) + r_int + 1)
        y0 = max(0, int(math.floor(cy)) - r_int)
        y1 = min(nh, int(math.ceil(cy)) + r_int + 1)
        x0 = max(0, int(math.floor(cx)) - r_int)
        x1 = min(nw, int(math.ceil(cx)) + r_int + 1)
        if z0 >= z1 or y0 >= y1 or x0 >= x1:
            return (0, math.inf)
        patch = cells[z0:z1, y0:y1, x0:x1]
        pzs, pys, pxs = np.nonzero(patch > 0)
        if pzs.size == 0:
            return (0, math.inf)
        d2 = (
            (pzs.astype(np.float64) + z0 - cz) ** 2
            + (pys.astype(np.float64) + y0 - cy) ** 2
            + (pxs.astype(np.float64) + x0 - cx) ** 2
        )
        best_i = int(np.argmin(d2))
        best_d = math.sqrt(float(d2[best_i]))
        if best_d <= max_d:
            return (int(patch[pzs[best_i], pys[best_i], pxs[best_i]]), best_d)
        return (0, math.inf)

    out: list[dict[str, Any]] = []
    for idx, (sid, sz, sy, sx) in enumerate(records):
        if not (math.isfinite(sy) and math.isfinite(sx) and (ndim == 2 or math.isfinite(sz))):
            raise ValueError("Spot coordinates must be finite")

        cell_id = 0
        nuc_id = 0
        dist = math.inf

        if ndim == 2:
            iy = int(round(sy))
            ix = int(round(sx))
            h, w = cells.shape
            if 0 <= iy < h and 0 <= ix < w:
                c_val = int(cells[iy, ix])
                if c_val > 0:
                    cell_id = c_val
                    dist = 0.0
                if nuclei is not None:
                    n_val = int(nuclei[iy, ix])
                    if n_val > 0:
                        nuc_id = n_val
                        if cell_id == 0:
                            cell_id = n_val
                            dist = 0.0
            if cell_id == 0 and max_d > 0.0:
                cell_id, dist = _nearest_cell_in_radius((sy, sx))
        else:
            iz = int(round(sz))
            iy = int(round(sy))
            ix = int(round(sx))
            nz, h, w = cells.shape
            if 0 <= iz < nz and 0 <= iy < h and 0 <= ix < w:
                c_val = int(cells[iz, iy, ix])
                if c_val > 0:
                    cell_id = c_val
                    dist = 0.0
                if nuclei is not None:
                    n_val = int(nuclei[iz, iy, ix])
                    if n_val > 0:
                        nuc_id = n_val
                        if cell_id == 0:
                            cell_id = n_val
                            dist = 0.0
            if cell_id == 0 and max_d > 0.0:
                cell_id, dist = _nearest_cell_in_radius((sz, sy, sx))

        if nuc_id > 0:
            compartment = "nucleus"
        elif cell_id > 0:
            compartment = "cytoplasm"
        else:
            compartment = "extracellular"

        out.append(
            {
                "spot_index": idx,
                "spot_id": sid,
                "z": float(sz) if ndim == 3 else 0.0,
                "y": float(sy),
                "x": float(sx),
                "cell_id": cell_id,
                "nucleus_id": nuc_id,
                "compartment": compartment,
                "distance": float(dist),
            }
        )
    return out


def colocalize_by_label(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    labels: ImagePlus | np.ndarray,
    *,
    threshold1: float = 0.0,
    threshold2: float = 0.0,
) -> list[dict[str, Any]]:
    """Vectorized single-pass `np.bincount` per-object colocalization metrics.

    Computes Pearson's `r`, Manders `(M1, M2)` and thresholded `(tM1, tM2)`, Li's ICQ,
    and channel sums/means for every positive label ID without per-cell Python pixel loops.
    """
    lbl = _to_label_nd(labels, "labels")
    t1 = _require_non_bool_float(threshold1, "threshold1")
    t2 = _require_non_bool_float(threshold2, "threshold2")

    # Validate ch1/ch2 shapes without eagerly copying entire background into float64 when ndarray.
    def _extract_fg_signal(
        img: ImagePlus | np.ndarray, fg_mask: np.ndarray | None, name: str
    ) -> tuple[np.ndarray, bool]:
        if isinstance(img, ImagePlus):
            arr = _to_signal_nd(img, lbl.shape, name)
            return (arr[fg_mask] if fg_mask is not None else np.empty(0, dtype=np.float64)), False
        raw = np.asarray(img)
        if raw.shape != lbl.shape:
            raise ValueError(
                f"{name} shape {raw.shape} does not match labels shape {lbl.shape}"
            )
        is_int = np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_)
        if fg_mask is None:
            if not (is_int or np.issubdtype(raw.dtype, np.floating)):
                np.asarray(raw, dtype=np.float64)
            return np.empty(0, dtype=np.float64), is_int
        return np.ascontiguousarray(raw[fg_mask], dtype=np.float64), is_int

    fg = lbl > 0
    if not np.any(fg):
        # Still validate ch1/ch2 shapes/types consistently.
        _extract_fg_signal(ch1, None, "ch1")
        _extract_fg_signal(ch2, None, "ch2")
        return []

    l_fg = lbl[fg]
    x, x_is_int = _extract_fg_signal(ch1, fg, "ch1")
    y, y_is_int = _extract_fg_signal(ch2, fg, "ch2")

    # O(N) direct label binning when label IDs are reasonably compact (avoids O(N log N) unique).
    max_lbl = int(l_fg.max())
    if max_lbl <= max(65536, 4 * l_fg.size):
        counts_raw = np.bincount(l_fg, minlength=max_lbl + 1)
        unique_labels = np.flatnonzero(counts_raw)
        if unique_labels.size == max_lbl and unique_labels[0] == 1:
            # Contiguous 1..N labels: shift by -1 for zero-gap bin indices.
            inv = l_fg - 1
            n_obj = max_lbl
            counts = counts_raw[1:]
        else:
            remap = np.empty(max_lbl + 1, dtype=np.intp)
            remap[unique_labels] = np.arange(unique_labels.size, dtype=np.intp)
            inv = remap[l_fg]
            n_obj = int(unique_labels.size)
            counts = counts_raw[unique_labels]
    else:
        unique_labels, inv = np.unique(l_fg, return_inverse=True)
        n_obj = int(unique_labels.size)
        counts = np.bincount(inv, minlength=n_obj)

    all_fin_x = x_is_int or bool(np.isfinite(x).all())
    all_fin_y = y_is_int or bool(np.isfinite(y).all())

    use_direct = False
    if all_fin_x and all_fin_y:
        # Direct unscaled sums are overflow- and underflow-free only when every non-zero
        # value (across all objects, not merely the global max) lies within [1e-100, 1e100].
        if x_is_int:
            max_ax_all = float(max(abs(float(x.min())), abs(float(x.max()))))
            x_ok = max_ax_all == 0.0 or max_ax_all <= 1e100
        else:
            ax_abs = np.abs(x)
            max_ax_all = float(ax_abs.max())
            x_ok = max_ax_all == 0.0 or (
                1e-100 <= max_ax_all <= 1e100
                and not bool(np.any((ax_abs > 0.0) & (ax_abs < 1e-100)))
            )
        if x_ok:
            if y_is_int:
                max_ay_all = float(max(abs(float(y.min())), abs(float(y.max()))))
                y_ok = max_ay_all == 0.0 or max_ay_all <= 1e100
            else:
                ay_abs = np.abs(y)
                max_ay_all = float(ay_abs.max())
                y_ok = max_ay_all == 0.0 or (
                    1e-100 <= max_ay_all <= 1e100
                    and not bool(np.any((ay_abs > 0.0) & (ay_abs < 1e-100)))
                )
            use_direct = y_ok

    if use_direct:
        x_clean, y_clean = x, y
        obj_finite_x = np.ones(n_obj, dtype=bool)
        obj_finite_y = np.ones(n_obj, dtype=bool)
        sum_x = np.bincount(inv, weights=x, minlength=n_obj)
        sum_y = np.bincount(inv, weights=y, minlength=n_obj)
        mean_x = sum_x / counts
        mean_y = sum_y / counts

        low_x = np.full(n_obj, np.inf)
        high_x = np.full(n_obj, -np.inf)
        low_y = np.full(n_obj, np.inf)
        high_y = np.full(n_obj, -np.inf)
        np.minimum.at(low_x, inv, x)
        np.maximum.at(high_x, inv, x)
        np.minimum.at(low_y, inv, y)
        np.maximum.at(high_y, inv, y)
        span_x = high_x - low_x
        span_y = high_y - low_y
        both_vary = (low_x < high_x) & (low_y < high_y)

        x_shift = x - low_x[inv]
        y_shift = y - low_y[inv]
        dx = x_shift - (np.bincount(inv, weights=x_shift, minlength=n_obj) / counts)[inv]
        dy = y_shift - (np.bincount(inv, weights=y_shift, minlength=n_obj) / counts)[inv]
        dxy = dx * dy
        sxx = np.bincount(inv, weights=dx * dx, minlength=n_obj)
        syy = np.bincount(inv, weights=dy * dy, minlength=n_obj)
        sxy = np.bincount(inv, weights=dxy, minlength=n_obj)
        tol_scale = np.maximum(64.0, counts.astype(np.float64)) * np.finfo(np.float64).eps
        tol_x = tol_scale * span_x
        tol_y = tol_scale * span_y
        pos_pdm = np.bincount(
            inv[(dxy > 0.0) & (np.abs(dx) > tol_x[inv]) & (np.abs(dy) > tol_y[inv])],
            minlength=n_obj,
        )

        x_nonneg = float(x.min()) >= 0.0
        y_nonneg = float(y.min()) >= 0.0
        pos1 = x > 0.0
        pos2 = y > 0.0
        denom1 = sum_x if x_nonneg else np.bincount(inv[pos1], weights=x[pos1], minlength=n_obj)
        denom2 = sum_y if y_nonneg else np.bincount(inv[pos2], weights=y[pos2], minlength=n_obj)
        both_pos = pos1 & pos2
        inv_both = inv[both_pos]
        m1_num = np.bincount(inv_both, weights=x[both_pos], minlength=n_obj)
        m2_num = np.bincount(inv_both, weights=y[both_pos], minlength=n_obj)
        if t2 == 0.0:
            tm1_num = m1_num
        else:
            m_t2 = pos1 & (y > t2)
            tm1_num = np.bincount(inv[m_t2], weights=x[m_t2], minlength=n_obj)
        if t1 == 0.0:
            tm2_num = m2_num
        else:
            m_t1 = pos2 & (x > t1)
            tm2_num = np.bincount(inv[m_t1], weights=y[m_t1], minlength=n_obj)
    else:
        finite_x = np.isfinite(x)
        finite_y = np.isfinite(y)
        obj_finite_x = np.bincount(inv, weights=(~finite_x).astype(np.intp), minlength=n_obj) == 0
        obj_finite_y = np.bincount(inv, weights=(~finite_y).astype(np.intp), minlength=n_obj) == 0
        obj_both_finite = obj_finite_x & obj_finite_y

        x_fin = np.where(obj_finite_x[inv], x, 0.0)
        y_fin = np.where(obj_finite_y[inv], y, 0.0)
        sum_x = np.bincount(inv, weights=x_fin, minlength=n_obj)
        sum_y = np.bincount(inv, weights=y_fin, minlength=n_obj)
        mean_x = sum_x / counts
        mean_y = sum_y / counts

        # Scale per object by max(|value|) before centering/squaring to prevent float64
        # overflow on huge inputs (e.g. 1e300) and invalid subtract on inf/NaN objects.
        x_clean = np.where(obj_both_finite[inv], x, 0.0)
        y_clean = np.where(obj_both_finite[inv], y, 0.0)
        max_ax = np.zeros(n_obj, dtype=np.float64)
        max_ay = np.zeros(n_obj, dtype=np.float64)
        np.maximum.at(max_ax, inv, np.abs(x_clean))
        np.maximum.at(max_ay, inv, np.abs(y_clean))
        sx_scale = np.where(max_ax > 0.0, max_ax, 1.0)
        sy_scale = np.where(max_ay > 0.0, max_ay, 1.0)

        xs = x_clean / sx_scale[inv]
        ys = y_clean / sy_scale[inv]
        low_xs = np.full(n_obj, np.inf)
        high_xs = np.full(n_obj, -np.inf)
        low_ys = np.full(n_obj, np.inf)
        high_ys = np.full(n_obj, -np.inf)
        np.minimum.at(low_xs, inv, xs)
        np.maximum.at(high_xs, inv, xs)
        np.minimum.at(low_ys, inv, ys)
        np.maximum.at(high_ys, inv, ys)
        span_xs = high_xs - low_xs
        span_ys = high_ys - low_ys
        both_vary = (low_xs < high_xs) & (low_ys < high_ys)

        xs_shift = xs - low_xs[inv]
        ys_shift = ys - low_ys[inv]
        mean_xs = np.bincount(inv, weights=xs_shift, minlength=n_obj) / counts
        mean_ys = np.bincount(inv, weights=ys_shift, minlength=n_obj) / counts
        dx = xs_shift - mean_xs[inv]
        dy = ys_shift - mean_ys[inv]

        sxx = np.bincount(inv, weights=dx * dx, minlength=n_obj)
        syy = np.bincount(inv, weights=dy * dy, minlength=n_obj)
        sxy = np.bincount(inv, weights=dx * dy, minlength=n_obj)
        tol_scale = np.maximum(64.0, counts.astype(np.float64)) * np.finfo(np.float64).eps
        tol_xs = tol_scale * span_xs
        tol_ys = tol_scale * span_ys
        pos_pdm = np.bincount(
            inv,
            weights=(
                ((dx * dy) > 0.0) & (np.abs(dx) > tol_xs[inv]) & (np.abs(dy) > tol_ys[inv])
            ).astype(np.float64),
            minlength=n_obj,
        )

        pos1 = x_fin > 0.0
        pos2 = y_fin > 0.0
        x_pos = np.where(pos1, x_fin / sx_scale[inv], 0.0)
        y_pos = np.where(pos2, y_fin / sy_scale[inv], 0.0)

        denom1 = np.bincount(inv, weights=x_pos, minlength=n_obj)
        denom2 = np.bincount(inv, weights=y_pos, minlength=n_obj)
        m1_num = np.bincount(inv, weights=np.where(pos1 & pos2, x_fin / sx_scale[inv], 0.0), minlength=n_obj)
        m2_num = np.bincount(inv, weights=np.where(pos1 & pos2, y_fin / sy_scale[inv], 0.0), minlength=n_obj)
        tm1_num = np.bincount(inv, weights=np.where(pos1 & (y_fin > t2), x_fin / sx_scale[inv], 0.0), minlength=n_obj)
        tm2_num = np.bincount(inv, weights=np.where(pos2 & (x_fin > t1), y_fin / sy_scale[inv], 0.0), minlength=n_obj)
    rows: list[dict[str, Any]] = []
    for idx in range(n_obj):
        n_pix = int(counts[idx])
        sx_val = float(sum_x[idx]) if obj_finite_x[idx] else float("nan")
        sy_val = float(sum_y[idx]) if obj_finite_y[idx] else float("nan")
        mx = float(mean_x[idx]) if obj_finite_x[idx] else float("nan")
        my = float(mean_y[idx]) if obj_finite_y[idx] else float("nan")

        vx = float(sxx[idx])
        vy = float(syy[idx])
        if not both_vary[idx] or vx <= 0.0 or vy <= 0.0:
            r_val = 0.0
            icq = 0.0
        else:
            # The product of the variances can overflow or underflow even
            # when both standard deviations and their product are finite.
            denom_r = math.sqrt(vx) * math.sqrt(vy)
            r_raw = float(sxy[idx]) / denom_r if denom_r > 0.0 else 0.0
            r_val = max(-1.0, min(1.0, r_raw)) if math.isfinite(r_raw) else 0.0
            icq = float(pos_pdm[idx]) / float(n_pix) - 0.5

        d1 = float(denom1[idx])
        d2 = float(denom2[idx])
        m1 = max(0.0, min(1.0, float(m1_num[idx]) / d1)) if d1 > 0.0 else 0.0
        m2 = max(0.0, min(1.0, float(m2_num[idx]) / d2)) if d2 > 0.0 else 0.0
        tm1 = max(0.0, min(1.0, float(tm1_num[idx]) / d1)) if d1 > 0.0 else 0.0
        tm2 = max(0.0, min(1.0, float(tm2_num[idx]) / d2)) if d2 > 0.0 else 0.0

        rows.append(
            {
                "label": int(unique_labels[idx]),
                "n_pixels": n_pix,
                "pearson_r": r_val,
                "manders_m1": m1,
                "manders_m2": m2,
                "manders_tM1": tm1,
                "manders_tM2": tm2,
                "li_icq": icq,
                "ch1_mean": mx,
                "ch2_mean": my,
                "ch1_sum": sx_val,
                "ch2_sum": sy_val,
            }
        )
    return rows


def _object_centroids_and_sizes(lbl: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return `(unique_ids, sizes, centroids_nd)` for positive labels in 2D/3D `lbl`."""
    fg = lbl > 0
    if not np.any(fg):
        return (
            np.empty(0, dtype=np.int64),
            np.empty(0, dtype=np.int64),
            np.empty((0, lbl.ndim), dtype=np.float64),
        )
    coords = np.nonzero(fg)
    vals = lbl[coords]
    uniq, inv = np.unique(vals, return_inverse=True)
    n_obj = int(uniq.size)
    sizes = np.bincount(inv, minlength=n_obj).astype(np.int64)
    centroids = np.empty((n_obj, lbl.ndim), dtype=np.float64)
    for ax in range(lbl.ndim):
        centroids[:, ax] = np.bincount(inv, weights=coords[ax].astype(np.float64), minlength=n_obj) / sizes
    return uniq.astype(np.int64), sizes, centroids


def _pairwise_nn_brute(src_pts: np.ndarray, dst_pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Tiled exact brute-force nearest-neighbor distances `(min_dists, nn_indices)`."""
    n_src = int(src_pts.shape[0])
    n_dst = int(dst_pts.shape[0])
    best_d2 = np.full(n_src, np.inf, dtype=np.float64)
    best_idx = np.full(n_src, -1, dtype=np.int64)
    tile = 256
    for i0 in range(0, n_src, tile):
        i1 = min(n_src, i0 + tile)
        s_blk = src_pts[i0:i1]
        for j0 in range(0, n_dst, tile):
            j1 = min(n_dst, j0 + tile)
            diff = s_blk[:, None, :] - dst_pts[None, j0:j1, :]
            d2 = np.sum(diff * diff, axis=2)
            loc_idx = np.argmin(d2, axis=1)
            loc_d2 = d2[np.arange(i1 - i0), loc_idx]
            better = loc_d2 < best_d2[i0:i1]
            best_d2[i0:i1] = np.where(better, loc_d2, best_d2[i0:i1])
            best_idx[i0:i1] = np.where(better, j0 + loc_idx, best_idx[i0:i1])
    return np.sqrt(np.maximum(best_d2, 0.0)), best_idx


def _pairwise_nn_grid(src_pts: np.ndarray, dst_pts: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Pure-NumPy O(N) exact Euclidean NN search for 2D/3D point clouds via uniform grid hashing."""
    n_src, ndim = src_pts.shape
    n_dst = int(dst_pts.shape[0])
    if ndim not in (2, 3):
        return None
    lo = np.min(dst_pts, axis=0)
    hi = np.max(dst_pts, axis=0)
    span = hi - lo
    active_axes = span > 0.0
    d_act = int(np.sum(active_axes))
    if d_act == 0:
        diff = src_pts - dst_pts[0:1]
        return np.sqrt(np.sum(diff * diff, axis=1)), np.zeros(n_src, dtype=np.int64)

    vol = float(np.prod(span[active_axes]))
    h = (4.0 * vol / float(max(n_dst, 1))) ** (1.0 / float(d_act))
    if not (math.isfinite(h) and h > 0.0):
        return None
    if float(np.max(span)) / h > 1e6:
        return None

    inv_h = 1.0 / h
    g_shape = np.where(active_axes, np.floor(span * inv_h).astype(np.int64) + 1, 1)
    total_cells = 1
    for g in g_shape.tolist():
        total_cells *= int(g)
        if total_cells > 10**14:
            return None

    strides = np.ones(ndim, dtype=np.int64)
    for ax in range(1, ndim):
        strides[ax] = strides[ax - 1] * g_shape[ax - 1]

    dst_cell = np.where(active_axes, np.floor((dst_pts - lo) * inv_h).astype(np.int64), 0)
    dst_cell = np.clip(dst_cell, 0, g_shape - 1)
    dst_keys = dst_cell @ strides
    order = np.argsort(dst_keys, kind="stable")
    sorted_keys = dst_keys[order]
    uniq_keys, starts, counts = np.unique(sorted_keys, return_index=True, return_counts=True)
    if int(np.max(counts)) > max(64, n_dst // 4):
        return None

    best_d2 = np.full(n_src, np.inf, dtype=np.float64)
    best_idx = np.full(n_src, -1, dtype=np.int64)

    src_cell_raw = np.where(active_axes, np.floor((src_pts - lo) * inv_h).astype(np.int64), 0)
    in_search_box = np.all((src_cell_raw >= -2) & (src_cell_raw <= g_shape + 1), axis=1)

    axis_ranges_1 = [(-1, 0, 1) if bool(active_axes[a]) else (0,) for a in range(ndim)]
    axis_ranges_2 = [(-2, -1, 0, 1, 2) if bool(active_axes[a]) else (0,) for a in range(ndim)]
    offsets_1 = list(itertools.product(*axis_ranges_1))
    offsets_2 = [off for off in itertools.product(*axis_ranges_2) if max(abs(v) for v in off) == 2]

    def _scan_shell(q_indices: np.ndarray, offsets: list[tuple[int, ...]]) -> None:
        if q_indices.size == 0:
            return
        q_cells = src_cell_raw[q_indices]
        n_uniq = int(uniq_keys.size)
        for off in offsets:
            nb = q_cells + np.asarray(off, dtype=np.int64)
            in_b = np.all((nb >= 0) & (nb < g_shape), axis=1)
            if not np.any(in_b):
                continue
            q_in = q_indices[in_b]
            nb_keys = nb[in_b] @ strides
            pos = np.searchsorted(uniq_keys, nb_keys)
            pos_safe = np.minimum(pos, n_uniq - 1)
            hit = (pos < n_uniq) & (uniq_keys[pos_safe] == nb_keys)
            if not np.any(hit):
                continue
            q_hit = q_in[hit]
            p_hit = pos_safe[hit]
            c_starts = starts[p_hit]
            c_counts = counts[p_hit]
            max_cnt = int(np.max(c_counts))
            for slot in range(max_cnt):
                m_slot = slot < c_counts
                qs = q_hit[m_slot]
                cand = order[c_starts[m_slot] + slot]
                diff = src_pts[qs] - dst_pts[cand]
                d2 = np.sum(diff * diff, axis=1)
                cur_d2 = best_d2[qs]
                cur_idx = best_idx[qs]
                better = (d2 < cur_d2) | ((d2 == cur_d2) & (cand < cur_idx))
                if np.any(better):
                    upd_q = qs[better]
                    best_d2[upd_q] = d2[better]
                    best_idx[upd_q] = cand[better]

    active_q = np.nonzero(in_search_box)[0]
    _scan_shell(active_q, offsets_1)

    # Strict `< (R * h)^2` guarantees no point outside the searched `(2R+1)^d` box can be closer.
    need_r2 = active_q[best_d2[active_q] >= (h * h)]
    _scan_shell(need_r2, offsets_2)

    # Remaining outliers (outside search box or `best_d2 >= (2*h)^2`) fall back to exact brute force.
    unresolved = np.nonzero((~in_search_box) | (best_d2 >= (4.0 * h * h)))[0]
    if unresolved.size > 0:
        u_dists, u_idx = _pairwise_nn_brute(src_pts[unresolved], dst_pts)
        best_d2[unresolved] = u_dists * u_dists
        best_idx[unresolved] = u_idx

    return np.sqrt(np.maximum(best_d2, 0.0)), best_idx


def _pairwise_nn_distances(src_pts: np.ndarray, dst_pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute nearest-neighbor `(min_dists, nn_indices)` from `src_pts` to `dst_pts`."""
    n_src = int(src_pts.shape[0])
    n_dst = int(dst_pts.shape[0])
    if n_src == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.int64)
    if n_dst == 0:
        return np.full(n_src, math.inf, dtype=np.float64), np.full(n_src, -1, dtype=np.int64)

    if n_src * n_dst > 256 and np.all(np.isfinite(src_pts)) and np.all(np.isfinite(dst_pts)):
        try:
            spatial = importlib.import_module("scipy.spatial")
            ckdtree_cls = getattr(spatial, "cKDTree", None)
        except ImportError:
            ckdtree_cls = None
        if ckdtree_cls is not None:
            dists, idxs = ckdtree_cls(dst_pts).query(src_pts, k=1)
            return np.asarray(dists, dtype=np.float64), np.asarray(idxs, dtype=np.int64)

        if n_src * n_dst > 4096:
            grid_res = _pairwise_nn_grid(src_pts, dst_pts)
            if grid_res is not None:
                return grid_res

    return _pairwise_nn_brute(src_pts, dst_pts)


def object_colocalize(
    labels_a: ImagePlus | np.ndarray,
    labels_b: ImagePlus | np.ndarray,
    *,
    max_distance: float = 5.0,
    n_permutations: int = 0,
    seed: int = 0,
    bounds: tuple[float, ...] | None = None,
) -> dict[str, Any]:
    """2D/3D object-based colocalization: IoU, Dice, centroid NN distances, and CSR p-value."""
    la = _to_label_nd(labels_a, "labels_a")
    lb = _to_label_nd(labels_b, "labels_b")
    if la.shape != lb.shape:
        raise ValueError(
            f"labels_a shape {la.shape} does not match labels_b shape {lb.shape}"
        )
    max_d = _require_non_bool_float(max_distance, "max_distance", minimum=0.0)
    n_perm = _require_non_bool_int(n_permutations, "n_permutations", minimum=0)

    ids_a, sizes_a, cent_a = _object_centroids_and_sizes(la)
    ids_b, sizes_b, cent_b = _object_centroids_and_sizes(lb)
    na = int(ids_a.size)
    nb = int(ids_b.size)

    if bounds is None:
        bound_pairs = tuple((0.0, float(dim)) for dim in la.shape)
    else:
        expected_len = 2 * la.ndim
        if len(bounds) != expected_len:
            raise ValueError(
                f"bounds must have {expected_len} elements for {la.ndim}D labels; got {bounds!r}"
            )
        b_vals = [float(v) for v in bounds]
        if not all(math.isfinite(v) for v in b_vals):
            raise ValueError(f"bounds must be finite; got {bounds!r}")
        bound_pairs = tuple((b_vals[2 * k], b_vals[2 * k + 1]) for k in range(la.ndim))
        for lo, hi in bound_pairs:
            if hi <= lo:
                raise ValueError(f"bounds must satisfy hi > lo; got {bounds!r}")

    if na == 0 or nb == 0:
        return {
            "n_objects_a": na,
            "n_objects_b": nb,
            "fraction_a_colocalized": 0.0,
            "fraction_b_colocalized": 0.0,
            "fraction_a_overlapping": 0.0,
            "fraction_b_overlapping": 0.0,
            "mean_iou": 0.0,
            "mean_dice": 0.0,
            "mean_nn_distance_a_to_b": math.inf if na > 0 else 0.0,
            "mean_nn_distance_b_to_a": math.inf if nb > 0 else 0.0,
            "nn_distances_a_to_b": [math.inf] * na,
            "nn_distances_b_to_a": [math.inf] * nb,
            "pairs": [],
            "p_value": 1.0 if n_perm > 0 else None,
            "n_permutations": n_perm,
        }

    idx_a_map = {int(v): i for i, v in enumerate(ids_a.tolist())}
    idx_b_map = {int(v): i for i, v in enumerate(ids_b.tolist())}

    both = (la > 0) & (lb > 0)
    pairs: list[dict[str, Any]] = []
    best_iou_a = np.zeros(na, dtype=np.float64)
    best_iou_b = np.zeros(nb, dtype=np.float64)

    if np.any(both):
        a_ov = la[both].astype(np.int64, copy=False)
        b_ov = lb[both].astype(np.int64, copy=False)
        stride = int(np.max(b_ov)) + 1
        packed = a_ov * stride + b_ov
        uniq_pairs, inter_counts = np.unique(packed, return_counts=True)
        for key, inter_val in zip(uniq_pairs.tolist(), inter_counts.tolist(), strict=True):
            aid = int(key // stride)
            bid = int(key % stride)
            ia = idx_a_map[aid]
            ib = idx_b_map[bid]
            sa = int(sizes_a[ia])
            sb = int(sizes_b[ib])
            inter = int(inter_val)
            union = sa + sb - inter
            iou = float(inter) / float(union) if union > 0 else 0.0
            dice = float(2 * inter) / float(sa + sb) if (sa + sb) > 0 else 0.0
            cdist = float(np.linalg.norm(cent_a[ia] - cent_b[ib]))
            if iou > best_iou_a[ia]:
                best_iou_a[ia] = iou
            if iou > best_iou_b[ib]:
                best_iou_b[ib] = iou
            pairs.append(
                {
                    "a_id": aid,
                    "b_id": bid,
                    "intersection": inter,
                    "union": union,
                    "iou": iou,
                    "dice": dice,
                    "centroid_distance": cdist,
                }
            )

    nn_ab, _ = _pairwise_nn_distances(cent_a, cent_b)
    nn_ba, _ = _pairwise_nn_distances(cent_b, cent_a)

    coloc_a = (best_iou_a > 0.0) | (nn_ab <= max_d)
    coloc_b = (best_iou_b > 0.0) | (nn_ba <= max_d)

    obs_dist_frac = float(np.mean(nn_ab <= max_d))
    p_val: float | None = None
    if n_perm > 0:
        rng = np.random.default_rng(seed)
        lows = np.asarray([lo for lo, _ in bound_pairs], dtype=np.float64)
        highs = np.asarray([hi for _, hi in bound_pairs], dtype=np.float64)
        ge_count = 0
        for _ in range(n_perm):
            rand_b = rng.uniform(lows, highs, size=(nb, la.ndim))
            perm_nn, _ = _pairwise_nn_distances(cent_a, rand_b)
            perm_frac = float(np.mean(perm_nn <= max_d))
            if perm_frac >= obs_dist_frac - 1e-12:
                ge_count += 1
        p_val = float(ge_count + 1) / float(n_perm + 1)

    return {
        "n_objects_a": na,
        "n_objects_b": nb,
        "fraction_a_colocalized": float(np.mean(coloc_a)),
        "fraction_b_colocalized": float(np.mean(coloc_b)),
        "fraction_a_overlapping": float(np.mean(best_iou_a > 0.0)),
        "fraction_b_overlapping": float(np.mean(best_iou_b > 0.0)),
        "mean_iou": float(np.mean([p["iou"] for p in pairs])) if pairs else 0.0,
        "mean_dice": float(np.mean([p["dice"] for p in pairs])) if pairs else 0.0,
        "mean_nn_distance_a_to_b": float(np.mean(nn_ab)),
        "mean_nn_distance_b_to_a": float(np.mean(nn_ba)),
        "nn_distances_a_to_b": [float(v) for v in nn_ab.tolist()],
        "nn_distances_b_to_a": [float(v) for v in nn_ba.tolist()],
        "pairs": pairs,
        "p_value": p_val,
        "n_permutations": n_perm,
    }


def ripley_k_cross(
    points_a: np.ndarray,
    points_b: np.ndarray,
    radii: Sequence[float] | np.ndarray,
    *,
    bounds: tuple[float, float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute bivariate border-corrected Ripley's $K_{AB}(r)$ and $L_{AB}(r) - r$.

    Uses reduced-sample border correction over `bounds = (y_min, y_max, x_min, x_max)`:
    only `points_a` at distance `>= r` from all four window borders act as focal centers,
    counting `points_b` within Euclidean distance `r`.
    """
    pts_a_all = segmentation._validate_points(points_a)
    pts_b_all = segmentation._validate_points(points_b)
    b = segmentation._validate_bounds(bounds)
    y_min, y_max, x_min, x_max = b

    r_arr = np.asarray(radii, dtype=np.float64)
    if r_arr.ndim != 1:
        raise ValueError(f"radii must be a 1-D sequence; got shape {r_arr.shape}")
    if r_arr.size > 0 and (np.any(~np.isfinite(r_arr)) or np.any(r_arr < 0.0)):
        raise ValueError("radii must contain finite non-negative values")

    m = int(r_arr.size)
    if m == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    pts_a = segmentation._points_in_bounds(pts_a_all, b)
    pts_b = segmentation._points_in_bounds(pts_b_all, b)
    na = int(pts_a.shape[0])
    nb = int(pts_b.shape[0])
    if na == 0 or nb == 0:
        k_vals = np.zeros(m, dtype=np.float64)
        return k_vals, -r_arr.copy()

    area = (y_max - y_min) * (x_max - x_min)
    edge_dist = np.minimum(
        np.minimum(pts_a[:, 0] - y_min, y_max - pts_a[:, 0]),
        np.minimum(pts_a[:, 1] - x_min, x_max - pts_a[:, 1]),
    )

    k_vals = np.empty(m, dtype=np.float64)
    radii_list = r_arr.tolist()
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
        focal_rows = np.flatnonzero(edge_dist >= min(radii_list[idx] for idx in active))
        focal_edge = edge_dist[focal_rows]

        tile_r, tile_c = 256, 512
        n_f = int(focal_rows.size)
        for rs in range(0, n_f, tile_r):
            re_ = min(n_f, rs + tile_r)
            ri = focal_rows[rs:re_]
            ay = pts_a[ri, 0:1]
            ax = pts_a[ri, 1:2]
            block_edge = focal_edge[rs:re_]
            for cs in range(0, nb, tile_c):
                ce = min(nb, cs + tile_c)
                by = pts_b[cs:ce, 0][None, :]
                bx = pts_b[cs:ce, 1][None, :]
                d2 = (ay - by) ** 2 + (ax - bx) ** 2
                for idx in active:
                    rows = block_edge >= radii_list[idx]
                    if not rows.any():
                        continue
                    sub = d2 if rows.all() else d2[rows]
                    pair_counts[idx] += int(np.count_nonzero(sub <= r2s[idx]))

        for idx in active:
            k_vals[idx] = (area * float(pair_counts[idx])) / float(n_inner[idx] * nb)

    l_minus_r = np.sqrt(np.maximum(k_vals, 0.0) / math.pi) - r_arr
    l_minus_r = np.where(np.isnan(k_vals), math.nan, l_minus_r)
    return k_vals, l_minus_r


def _resolve_multichannel_planes(
    image: ImagePlus | np.ndarray,
    lbl_shape: tuple[int, ...],
    *,
    channels: Sequence[int] | None,
    channel_names: Sequence[str] | None,
    spacing: tuple[float, ...] | None,
) -> tuple[list[np.ndarray], list[str], tuple[float, ...], str]:
    """Resolve `image` into per-channel arrays matching `lbl_shape` (`2D` or `3D`)."""
    ndim = len(lbl_shape)
    auto_unit = "pixel"
    if isinstance(image, ImagePlus):
        _n_t, n_z, n_c, h, w = image.planes.shape
        cal = image.calibration
        if cal is not None:
            px = float(cal.pixel_width) if math.isfinite(cal.pixel_width) and cal.pixel_width > 0.0 else 1.0
            py = float(cal.pixel_height) if math.isfinite(cal.pixel_height) and cal.pixel_height > 0.0 else 1.0
            pz = float(cal.pixel_depth) if math.isfinite(cal.pixel_depth) and cal.pixel_depth > 0.0 else 1.0
            auto_unit = str(cal.unit) if cal.unit else "pixel"
        else:
            px, py, pz = 1.0, 1.0, 1.0

        auto_spacing: tuple[float, ...] = (py, px) if ndim == 2 else (pz, py, px)

        if ndim == 2:
            if (h, w) != lbl_shape:
                raise ValueError(f"ImagePlus spatial shape {(h, w)} != labels shape {lbl_shape}")
            if image.image_type == COLOR_RGB and n_c == 1:
                packed = np.asarray(image.planes.plane(0, 0, 0), dtype=np.uint32)
                all_arrays = [
                    np.ascontiguousarray(((packed >> 16) & 0xFF).astype(np.float64)),
                    np.ascontiguousarray(((packed >> 8) & 0xFF).astype(np.float64)),
                    np.ascontiguousarray((packed & 0xFF).astype(np.float64)),
                ]
                auto_names = segmentation._resolve_imageplus_channel_names(image, n_c, is_rgb=True)
            else:
                all_arrays = []
                for c_idx in range(n_c):
                    plane = image.planes.plane(0, 0, c_idx)
                    arr = (
                        segmentation._unpack_rgb_luminance(plane)
                        if image.image_type == COLOR_RGB
                        else np.ascontiguousarray(plane, dtype=np.float64)
                    )
                    all_arrays.append(arr)
                auto_names = segmentation._resolve_imageplus_channel_names(image, n_c, is_rgb=False)
        else:
            if (n_z, h, w) != lbl_shape:
                raise ValueError(f"ImagePlus 3D shape {(n_z, h, w)} != labels shape {lbl_shape}")
            all_arrays = []
            for c_idx in range(n_c):
                vol = np.stack(
                    [
                        segmentation._unpack_rgb_luminance(image.planes.plane(0, z, c_idx))
                        if image.image_type == COLOR_RGB
                        else np.asarray(image.planes.plane(0, z, c_idx), dtype=np.float64)
                        for z in range(n_z)
                    ],
                    axis=0,
                )
                all_arrays.append(np.ascontiguousarray(vol, dtype=np.float64))
            auto_names = segmentation._resolve_imageplus_channel_names(image, n_c, is_rgb=False)
    else:
        raw = np.asarray(image, dtype=np.float64)
        auto_spacing = (1.0, 1.0) if ndim == 2 else (1.0, 1.0, 1.0)
        if ndim == 2:
            h, w = lbl_shape
            if raw.shape == (h, w):
                all_arrays = [np.ascontiguousarray(raw)]
                auto_names = [None]
            elif raw.ndim == 3 and raw.shape[1:] == (h, w):
                all_arrays = [np.ascontiguousarray(raw[c]) for c in range(raw.shape[0])]
                auto_names = [None] * raw.shape[0]
            elif raw.ndim == 3 and raw.shape[:2] == (h, w) and raw.shape[2] in (3, 4):
                all_arrays = [np.ascontiguousarray(raw[..., c]) for c in range(raw.shape[2])]
                auto_names = list(["R", "G", "B", "A"][: raw.shape[2]])
            else:
                raise ValueError(
                    f"image shape {raw.shape} is incompatible with 2D labels shape {lbl_shape}"
                )
        else:
            nz, h, w = lbl_shape
            if raw.shape == (nz, h, w):
                all_arrays = [np.ascontiguousarray(raw)]
                auto_names = [None]
            elif raw.ndim == 4 and raw.shape[1:] == (nz, h, w):
                all_arrays = [np.ascontiguousarray(raw[c]) for c in range(raw.shape[0])]
                auto_names = [None] * raw.shape[0]
            elif raw.ndim == 4 and raw.shape[0] == nz and raw.shape[2:] == (h, w):
                all_arrays = [np.ascontiguousarray(raw[:, c, :, :]) for c in range(raw.shape[1])]
                auto_names = [None] * raw.shape[1]
            else:
                raise ValueError(
                    f"image shape {raw.shape} is incompatible with 3D labels shape {lbl_shape}"
                )

    total_c = len(all_arrays)
    if total_c == 0:
        raise ValueError("image must contain at least one channel")

    if channels is None:
        sel = list(range(total_c))
    else:
        sel_raw = list(channels)
        if not sel_raw:
            raise ValueError("channels must be non-empty when specified")
        sel = []
        for ch in sel_raw:
            ci = _require_non_bool_int(ch, "channel", minimum=0)
            if ci >= total_c:
                raise IndexError(f"channel {ci} out of range [0, {total_c})")
            sel.append(ci)

    raw_names: list[str | None]
    if channel_names is not None:
        if isinstance(channel_names, (str, bytes)):
            raise ValueError("channel_names must be a sequence of strings")
        names_list: list[Any] = list(channel_names)
        if len(names_list) == len(sel):
            raw_names = [str(n) if n is not None else None for n in names_list]
        elif len(names_list) == total_c:
            raw_names = [str(names_list[c]) if names_list[c] is not None else None for c in sel]
        else:
            raise ValueError(
                f"channel_names length {len(names_list)} must match selected channels "
                f"({len(sel)}) or total channels ({total_c})"
            )
    else:
        raw_names = [auto_names[c] for c in sel]

    ch_keys = segmentation._sanitize_channel_keys(sel, raw_names)
    selected_arrays = [all_arrays[c] for c in sel]

    if spacing is None:
        eff_spacing = auto_spacing
    else:
        if len(spacing) != ndim:
            raise ValueError(f"spacing must have length {ndim} for {ndim}D labels; got {spacing!r}")
        eff_spacing = tuple(_require_non_bool_float(v, "spacing", minimum=1e-12) for v in spacing)

    return selected_arrays, ch_keys, eff_spacing, auto_unit


def _subtract_background_plane(
    plane: np.ndarray,
    method: str,
    radius: float,
) -> np.ndarray:
    """Subtract background from a 2D `float64` plane cleanly."""
    if method == "percentile":
        fin_mask = np.isfinite(plane)
        finite = plane[fin_mask]
        if finite.size == 0:
            return plane.copy()
        bg = float(np.percentile(finite, 10.0))
        safe = np.where(fin_mask, plane, 0.0)
        return np.where(fin_mask, np.maximum(safe - bg, 0.0), plane)
    if method == "rolling_ball":
        if plane.shape[0] == 0 or plane.shape[1] == 0:
            return plane.copy()
        fp = image_processor.Plane(np.ascontiguousarray(plane, dtype=np.float32), GRAY32)
        out_plane = background_subtracter.rolling_ball_background(
            fp, float(radius), False, False, False, True, True
        )
        return np.asarray(out_plane.pixels, dtype=np.float64).reshape(plane.shape)
    raise ValueError(f"Unsupported background_method {method!r}; expected {_VALID_BG_METHODS}")


def _convex_hull_area_from_extremes(
    n_pix: int,
    xs_col: list[int],
    y_mins: list[int],
    y_maxs: list[int],
) -> float:
    """Monotone-chain convex hull area from sorted column `(x, y_min, y_max)` extremes."""
    if n_pix <= 2 or len(xs_col) <= 1:
        return float(n_pix)

    lower: list[tuple[int, int]] = []
    for x, y in zip(xs_col, y_mins, strict=True):
        while len(lower) >= 2:
            o0, o1 = lower[-2]
            a0, a1 = lower[-1]
            if (a1 - o1) * (y - o0) - (a0 - o0) * (x - o1) <= 0:
                lower.pop()
            else:
                break
        lower.append((y, x))

    upper: list[tuple[int, int]] = []
    for i in range(len(xs_col) - 1, -1, -1):
        x = xs_col[i]
        y = y_maxs[i]
        while len(upper) >= 2:
            o0, o1 = upper[-2]
            a0, a1 = upper[-1]
            if (a1 - o1) * (y - o0) - (a0 - o0) * (x - o1) <= 0:
                upper.pop()
            else:
                break
        upper.append((y, x))

    if lower[-1] == upper[0]:
        hull = lower[:-1] + upper
    else:
        hull = lower + upper
    if len(hull) > 1 and hull[-1] == hull[0]:
        hull.pop()

    m = len(hull)
    if m < 3:
        return float(n_pix)

    shoelace2 = 0.0
    perim = 0.0
    y0, x0 = hull[-1]
    for y1, x1 in hull:
        shoelace2 += float(x0 * y1 - y0 * x1)
        perim += math.hypot(float(x1 - x0), float(y1 - y0))
        y0, x0 = y1, x1
    return max(float(n_pix), 0.5 * abs(shoelace2) + 0.5 * perim)


def _convex_hull_area_2d(pts: np.ndarray) -> float:
    """Compute 2D convex hull area of integer pixel centers (padded by 0.5 px square approximation)."""
    n = int(pts.shape[0])
    if n <= 2:
        return float(n)
    # Reduce to per-column (y_min, y_max) extremes so interior pixels never enter the hull loop.
    order = np.lexsort((pts[:, 0], pts[:, 1]))
    sy = pts[order, 0]
    sx = pts[order, 1]
    if sx.size <= 1:
        return float(n)
    change = np.empty(sx.size, dtype=bool)
    change[0] = True
    change[1:] = sx[1:] != sx[:-1]
    starts = np.flatnonzero(change)
    ends = np.empty_like(starts)
    ends[:-1] = starts[1:] - 1
    ends[-1] = sx.size - 1
    return _convex_hull_area_from_extremes(
        n,
        sx[starts].tolist(),
        sy[starts].tolist(),
        sy[ends].tolist(),
    )


def _convex_hull_area_mask_2d(mask: np.ndarray, n_pix: int) -> float:
    """Fast 2D convex hull area directly from a boolean bounding-box mask (no lexsort)."""
    if n_pix <= 2:
        return float(n_pix)
    h, _w = mask.shape
    col_any = mask.any(axis=0)
    cols = np.flatnonzero(col_any)
    if cols.size <= 1:
        return float(n_pix)
    sub = mask[:, cols]
    y_mins = np.argmax(sub, axis=0).tolist()
    y_maxs = (h - 1 - np.argmax(sub[::-1], axis=0)).tolist()
    return _convex_hull_area_from_extremes(n_pix, cols.tolist(), y_mins, y_maxs)


def _perimeter_2d_crof(mask: np.ndarray, sy: float, sx: float) -> float:
    """Estimate 2D physical perimeter from orthogonal & diagonal foreground boundary transitions."""
    if mask.size == 0:
        return 0.0
    up_dn = int(np.count_nonzero(mask[0, :])) + int(np.count_nonzero(mask[-1, :]))
    if mask.shape[0] > 1:
        up_dn += int(np.count_nonzero(mask[:-1, :] != mask[1:, :]))
    lt_rt = int(np.count_nonzero(mask[:, 0])) + int(np.count_nonzero(mask[:, -1]))
    if mask.shape[1] > 1:
        lt_rt += int(np.count_nonzero(mask[:, :-1] != mask[:, 1:]))
    # Simple Crofton-like smoothing on diagonal corners to reduce staircase overcounting.
    orth = up_dn * sx + lt_rt * sy
    return orth * (math.pi / 4.0) if orth > 0.0 else 0.0


def _shape_moments_nd(coords_phys: np.ndarray) -> tuple[float, float, float]:
    """Return `(major_axis, minor_axis, eccentricity)` from principal moments."""
    n = int(coords_phys.shape[0])
    if n < 2:
        return (0.0, 0.0, 0.0)
    centered = coords_phys - np.mean(coords_phys, axis=0, keepdims=True)
    if coords_phys.shape[1] == 2:
        cy = centered[:, 0]
        cx = centered[:, 1]
        inv_n = 1.0 / float(n)
        a = float(np.dot(cy, cy)) * inv_n
        c = float(np.dot(cx, cx)) * inv_n
        b = float(np.dot(cy, cx)) * inv_n
        scale = max(a, c)
        if scale > 0.0 and math.isfinite(scale):
            a_s = a / scale
            c_s = c / scale
            b_s = b / scale
            tr_s = a_s + c_s
            disc_s = math.hypot(a_s - c_s, 2.0 * b_s)
            lam_max_s = max(0.0, 0.5 * (tr_s + disc_s))
            lam_min_s = max(0.0, (a_s * c_s - b_s * b_s) / lam_max_s) if lam_max_s > 0.0 else 0.0
            lam_max = lam_max_s * scale
            lam_min = lam_min_s * scale
        else:
            tr = a + c
            disc = math.hypot(a - c, 2.0 * b)
            lam_max = max(0.0, 0.5 * (tr + disc))
            lam_min = max(0.0, 0.5 * (tr - disc))
    else:
        cov = (centered.T @ centered) / float(n)
        evals = np.linalg.eigvalsh(cov)
        lam_max = max(0.0, float(evals[-1]))
        lam_min = max(0.0, float(evals[0]))
    major = 4.0 * math.sqrt(lam_max)
    minor = 4.0 * math.sqrt(lam_min)
    ecc = math.sqrt(max(0.0, 1.0 - lam_min / lam_max)) if lam_max > 1e-15 else 0.0
    return (major, minor, ecc)


def _compute_neighbor_contacts(
    lbl: np.ndarray,
    unique_labels: np.ndarray,
) -> tuple[dict[int, set[int]], dict[int, int]]:
    """Find touching object pairs across 4- (2D) or 6- (3D) face shifts in vectorized NumPy."""
    contacts: dict[int, set[int]] = {int(v): set() for v in unique_labels.tolist()}
    touch_faces: dict[int, int] = {int(v): 0 for v in unique_labels.tolist()}

    for ax in range(lbl.ndim):
        s0 = [slice(None)] * lbl.ndim
        s1 = [slice(None)] * lbl.ndim
        s0[ax] = slice(0, -1)
        s1[ax] = slice(1, None)
        a = lbl[tuple(s0)]
        b = lbl[tuple(s1)]
        diff = (a > 0) & (b > 0) & (a != b)
        if not np.any(diff):
            continue
        va = a[diff].astype(np.int64, copy=False)
        vb = b[diff].astype(np.int64, copy=False)
        lo = np.minimum(va, vb)
        hi = np.maximum(va, vb)
        stride = int(np.max(hi)) + 1
        packed = lo * stride + hi
        uniq_pairs, cnts = np.unique(packed, return_counts=True)
        for key, cnt in zip(uniq_pairs.tolist(), cnts.tolist(), strict=True):
            id1 = int(key // stride)
            id2 = int(key % stride)
            contacts[id1].add(id2)
            contacts[id2].add(id1)
            touch_faces[id1] += int(cnt)
            touch_faces[id2] += int(cnt)

    return contacts, touch_faces


def _compute_radial_edt_inside_labels(lbl: np.ndarray) -> np.ndarray:
    """Compute Euclidean distance to nearest non-identical label (or background) inside objects."""
    if lbl.ndim == 2:
        pad = np.pad(lbl, 1, mode="constant", constant_values=0)
        c = pad[1:-1, 1:-1]
        is_boundary = (lbl > 0) & (
            (c != pad[:-2, 1:-1])
            | (c != pad[2:, 1:-1])
            | (c != pad[1:-1, :-2])
            | (c != pad[1:-1, 2:])
        )
        fg_interior = (lbl > 0) & (~is_boundary)
        if not np.any(fg_interior):
            return np.where(lbl > 0, 1.0, 0.0)
        edt = segmentation._edt_2d(fg_interior)
        return np.where(lbl > 0, edt + 1.0, 0.0)

    pad = np.pad(lbl, 1, mode="constant", constant_values=0)
    c = pad[1:-1, 1:-1, 1:-1]
    is_boundary = (lbl > 0) & (
        (c != pad[:-2, 1:-1, 1:-1])
        | (c != pad[2:, 1:-1, 1:-1])
        | (c != pad[1:-1, :-2, 1:-1])
        | (c != pad[1:-1, 2:, 1:-1])
        | (c != pad[1:-1, 1:-1, :-2])
        | (c != pad[1:-1, 1:-1, 2:])
    )
    fg_interior = (lbl > 0) & (~is_boundary)
    if not np.any(fg_interior):
        return np.where(lbl > 0, 1.0, 0.0)
    edt = analysis3d.distance_transform_3d(fg_interior, spacing=(1.0, 1.0, 1.0))
    return np.where(lbl > 0, edt.astype(np.float64) + 1.0, 0.0)


def _detect_spatial_columns(
    row_list: Sequence[Mapping[str, Any]],
    seen_keys: set[str],
) -> tuple[str, ...] | None:
    """Detect `(x, y)` or `(x, y, z)` spatial coordinate columns when present and numeric."""
    def _is_numeric_col(col: str) -> bool:
        vals = [r.get(col) for r in row_list if r.get(col) is not None]
        if not vals:
            return False
        return all(
            isinstance(v, (int, float, np.number)) and not isinstance(v, (bool, np.bool_))
            for v in vals
        )

    for cand in (("centroid_x", "centroid_y", "centroid_z"), ("x", "y", "z")):
        cx, cy, cz = cand
        if cx in seen_keys and cy in seen_keys and _is_numeric_col(cx) and _is_numeric_col(cy):
            if cz in seen_keys and _is_numeric_col(cz):
                return (cx, cy, cz)
            return (cx, cy)
    return None


def _build_spatial_matrix(
    row_list: Sequence[Mapping[str, Any]],
    spatial_cols: tuple[str, ...],
) -> np.ndarray:
    """Build an `(N, 2|3)` `float64` spatial coordinate array matching `obsm["spatial"]`."""
    coords = np.full((len(row_list), len(spatial_cols)), np.nan, dtype=np.float64)
    for i, r in enumerate(row_list):
        for j, col in enumerate(spatial_cols):
            val = r.get(col)
            if val is not None:
                coords[i, j] = float(val)
    return coords


def to_anndata(
    rows: Sequence[Mapping[str, Any]],
    *,
    feature_cols: Sequence[str] | None = None,
    obs_cols: Sequence[str] | None = None,
    exclude_spatial_from_x: bool = False,
) -> Any:
    """Convert feature rows into an `anndata.AnnData` object (lazy `anndata` import).

    Separates numeric morphology/intensity features (`X`) from metadata columns (`obs`),
    and automatically populates `adata.obsm["spatial"]` as an `(N, 2)` or `(N, 3)`
    `float64` coordinate array whenever `centroid_x`/`centroid_y`(/`centroid_z`) or
    `x`/`y`(/`z`) columns are present. Set `exclude_spatial_from_x=True` to omit those
    spatial coordinate columns from `X` when `feature_cols` is not explicitly given.
    """
    try:
        import anndata
    except ImportError as exc:
        raise ImportError(
            "anndata is required for to_anndata(). Install it with: pip install anndata"
        ) from exc

    try:
        import pandas as pd
    except ImportError:
        pd = None

    row_list = [dict(r) for r in rows]
    if not row_list:
        empty_x = np.empty((0, 0), dtype=np.float32)
        if pd is not None:
            return anndata.AnnData(X=empty_x, obs=pd.DataFrame())
        return anndata.AnnData(X=empty_x)

    all_keys: list[str] = []
    seen_keys: set[str] = set()
    for r in row_list:
        for k in r:
            sk = str(k)
            if sk not in seen_keys:
                seen_keys.add(sk)
                all_keys.append(sk)

    spatial_cols = _detect_spatial_columns(row_list, seen_keys)
    spatial_set = set(spatial_cols) if spatial_cols is not None else set()

    default_obs_keys = {"label", "roi_id", "name", "unit", "neighbors", "bbox"}
    if obs_cols is not None:
        obs_key_list = [str(c) for c in obs_cols]
        obs_set = set(obs_key_list)
    else:
        obs_key_list = []
        obs_set = set()
        for k in all_keys:
            if k in default_obs_keys:
                obs_key_list.append(k)
                obs_set.add(k)
                continue
            vals = [r.get(k) for r in row_list if r.get(k) is not None]
            if not vals or any(
                isinstance(v, (str, bytes, bool, list, tuple, dict, set))
                or not isinstance(v, (int, float, np.number))
                for v in vals
            ):
                obs_key_list.append(k)
                obs_set.add(k)

    if feature_cols is not None:
        feat_key_list = [str(c) for c in feature_cols]
    else:
        excluded = obs_set | (spatial_set if exclude_spatial_from_x else set())
        feat_key_list = [k for k in all_keys if k not in excluded]

    n_obs = len(row_list)
    n_vars = len(feat_key_list)
    x_mat = np.full((n_obs, n_vars), np.nan, dtype=np.float32)
    for i, r in enumerate(row_list):
        for j, col in enumerate(feat_key_list):
            v = r.get(col)
            if v is not None:
                x_mat[i, j] = float(v)

    obs_dict: dict[str, list[Any]] = {}
    for col in obs_key_list:
        col_vals: list[Any] = []
        for r in row_list:
            v = r.get(col)
            if isinstance(v, (list, tuple, set)):
                col_vals.append(",".join(str(x) for x in v))
            else:
                col_vals.append(v)
        obs_dict[col] = col_vals

    obsm_dict: dict[str, np.ndarray] = {}
    if spatial_cols is not None:
        obsm_dict["spatial"] = _build_spatial_matrix(row_list, spatial_cols)

    if pd is not None:
        obs_obj: Any = pd.DataFrame(obs_dict)
        if "label" in obs_obj.columns:
            obs_obj.index = [str(v) for v in obs_obj["label"].tolist()]
        var_obj: Any = pd.DataFrame(index=feat_key_list)
        adata_kwargs: dict[str, Any] = {"X": x_mat, "obs": obs_obj, "var": var_obj}
    else:
        adata_kwargs = {
            "X": x_mat,
            "obs": obs_dict,
            "var": {"feature": feat_key_list},
        }

    if obsm_dict:
        try:
            adata = anndata.AnnData(**adata_kwargs, obsm=obsm_dict)
        except TypeError:
            adata = anndata.AnnData(**adata_kwargs)
            if not hasattr(adata, "obsm") or getattr(adata, "obsm", None) is None:
                adata.obsm = {}
            for k, v in obsm_dict.items():
                adata.obsm[k] = v
        return adata

    return anndata.AnnData(**adata_kwargs)


def _py_scalar(val: Any) -> Any:
    if isinstance(val, np.generic):
        return val.item()
    return val


def _extract_anndata_var_names(adata: Any, n_vars: int) -> list[str]:
    """Extract feature names from `adata.var_names` or `adata.var` without importing `anndata`."""
    var_names = getattr(adata, "var_names", None)
    if var_names is not None:
        names = [str(v) for v in list(var_names)]
        if len(names) == n_vars:
            return names

    var_obj = getattr(adata, "var", None)
    if var_obj is not None:
        if isinstance(var_obj, Mapping):
            if "feature" in var_obj:
                names = [str(v) for v in list(var_obj["feature"])]
                if len(names) == n_vars:
                    return names
            for vals in var_obj.values():
                if not isinstance(vals, (str, bytes)):
                    try:
                        names = [str(v) for v in list(vals)]
                        if len(names) == n_vars:
                            return names
                    except TypeError:
                        pass
        else:
            idx = getattr(var_obj, "index", None)
            if idx is not None:
                names = [str(v) for v in list(idx)]
                if len(names) == n_vars:
                    return names
            cols = getattr(var_obj, "columns", None)
            if cols is not None and "feature" in list(cols):
                col_obj = var_obj["feature"]
                vals = col_obj.tolist() if hasattr(col_obj, "tolist") else list(col_obj)
                names = [str(v) for v in vals]
                if len(names) == n_vars:
                    return names

    return [f"feature_{j}" for j in range(n_vars)]


def _extract_anndata_obs_columns(adata: Any) -> tuple[dict[str, list[Any]], int | None]:
    """Extract observation columns from `adata.obs` (DataFrame, dict, or duck-typed table)."""
    obs = getattr(adata, "obs", None)
    if obs is None:
        return {}, None

    out: dict[str, list[Any]] = {}
    inferred_n: int | None = None

    if isinstance(obs, Mapping):
        for col, vals in obs.items():
            col_list = [_py_scalar(v) for v in list(vals)]
            out[str(col)] = col_list
            if inferred_n is None:
                inferred_n = len(col_list)
        return out, inferred_n

    cols = getattr(obs, "columns", None)
    if cols is not None:
        for col in list(cols):
            col_obj = obs[col]
            raw_list = col_obj.tolist() if hasattr(col_obj, "tolist") else list(col_obj)
            col_list = [_py_scalar(v) for v in raw_list]
            out[str(col)] = col_list
            if inferred_n is None:
                inferred_n = len(col_list)
        if inferred_n is None:
            idx = getattr(obs, "index", None)
            if idx is not None:
                inferred_n = len(list(idx))
        return out, inferred_n

    to_dict = getattr(obs, "to_dict", None)
    if callable(to_dict):
        records = list(to_dict(orient="records"))
        inferred_n = len(records)
        for rec in records:
            for k in rec:
                out.setdefault(str(k), [])
        for rec in records:
            for k in out:
                out[k].append(_py_scalar(rec.get(k)))
        return out, inferred_n

    raw_data = getattr(obs, "data", None)
    if isinstance(raw_data, Mapping):
        for col, vals in raw_data.items():
            col_list = [_py_scalar(v) for v in list(vals)]
            out[str(col)] = col_list
            if inferred_n is None:
                inferred_n = len(col_list)
        return out, inferred_n

    return out, inferred_n


def from_anndata(adata: Any, *, include_spatial: bool = True) -> list[dict[str, Any]]:
    """Extract measurement row dicts from a real or duck-typed `AnnData` object.

    Does not require `anndata` or `pandas` to be installed. Combines observation
    metadata (`obs`), numeric feature columns (`X` + `var_names` / `var`), and
    (when `include_spatial=True` and `obsm["spatial"]` is present) spatial coordinates
    as `centroid_x`, `centroid_y` (and `centroid_z` for 3D coordinates).
    """
    if adata is None or not hasattr(adata, "X"):
        raise TypeError(
            f"Expected an AnnData-like object with an 'X' attribute; got {type(adata).__name__}"
        )

    raw_x = adata.X
    x_arr: np.ndarray | None
    if raw_x is None:
        x_arr = None
    else:
        toarray = getattr(raw_x, "toarray", None)
        x_arr = np.asarray(toarray() if callable(toarray) else raw_x)
        if x_arr.ndim != 2:
            raise ValueError(f"AnnData.X must be 2-D; got shape {x_arr.shape}")

    obs_cols_map, obs_n = _extract_anndata_obs_columns(adata)

    spatial_arr: np.ndarray | None = None
    if include_spatial:
        obsm = getattr(adata, "obsm", None)
        if obsm is not None:
            spatial_raw = None
            if hasattr(obsm, "get"):
                spatial_raw = obsm.get("spatial")
            else:
                try:
                    spatial_raw = obsm["spatial"]
                except (KeyError, TypeError):
                    spatial_raw = None
            if spatial_raw is not None:
                spatial_arr = np.asarray(spatial_raw, dtype=np.float64)
                if spatial_arr.ndim != 2 or spatial_arr.shape[1] < 2:
                    raise ValueError(
                        "obsm['spatial'] must be a 2-D array with at least 2 columns; "
                        f"got shape {spatial_arr.shape}"
                    )

    if x_arr is not None:
        n_obs, n_vars = int(x_arr.shape[0]), int(x_arr.shape[1])
    elif obs_n is not None:
        n_obs, n_vars = int(obs_n), 0
    elif spatial_arr is not None:
        n_obs, n_vars = int(spatial_arr.shape[0]), 0
    else:
        n_obs_attr = getattr(adata, "n_obs", 0)
        n_obs, n_vars = int(n_obs_attr), 0

    if n_obs == 0:
        return []

    for col_name, col_vals in obs_cols_map.items():
        if len(col_vals) != n_obs:
            raise ValueError(
                f"obs column {col_name!r} has length {len(col_vals)}, expected {n_obs}"
            )
    if spatial_arr is not None and spatial_arr.shape[0] != n_obs:
        raise ValueError(
            f"obsm['spatial'] has {spatial_arr.shape[0]} rows, expected {n_obs}"
        )

    var_names = _extract_anndata_var_names(adata, n_vars) if n_vars > 0 else []

    rows: list[dict[str, Any]] = []
    for i in range(n_obs):
        row: dict[str, Any] = {}
        for col_name, col_vals in obs_cols_map.items():
            row[col_name] = col_vals[i]
        if x_arr is not None and n_vars > 0:
            for j, feat_name in enumerate(var_names):
                row[feat_name] = _py_scalar(x_arr[i, j])
        if spatial_arr is not None:
            row["centroid_x"] = float(spatial_arr[i, 0])
            row["centroid_y"] = float(spatial_arr[i, 1])
            if spatial_arr.shape[1] >= 3:
                row["centroid_z"] = float(spatial_arr[i, 2])
        rows.append(row)

    return rows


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
    """Measure unified 2D/3D multi-channel object morphology, radial shells, and neighbors.

    Parameters
    ----------
    image:
        2D `(Y, X)` / `(C, Y, X)`, 3D `(Z, Y, X)` / `(C, Z, Y, X)`, or `ImagePlus`.
    labels:
        2D `(Y, X)` or 3D `(Z, Y, X)` non-negative integer object label map.
    background_method:
        Optional `"rolling_ball"` or `"percentile"` background subtraction per 2D plane.
    radial_shells:
        Number of concentric normalized radial shells (`0` disables shell profiling).
    measure_neighbors:
        If `True`, compute touching neighbor counts, IDs, and nearest-centroid distance.
    spacing:
        Optional physical voxel spacing `(sy, sx)` for 2D or `(sz, sy, sx)` for 3D.
    as_dataframe, as_anndata:
        Lazy-convert output table into `pandas.DataFrame` or `anndata.AnnData`.
    """
    if as_dataframe and as_anndata:
        raise ValueError("Cannot specify both as_dataframe=True and as_anndata=True")

    lbl = _to_label_nd(labels, "labels")
    ndim = lbl.ndim
    n_shells = _require_non_bool_int(radial_shells, "radial_shells", minimum=0)
    bg_rad = _require_non_bool_float(background_radius, "background_radius", minimum=1e-6)
    bg_meth: str | None = None
    if background_method is not None:
        bg_meth = str(background_method).strip().lower()
        if bg_meth not in _VALID_BG_METHODS:
            raise ValueError(
                f"background_method must be None or one of {_VALID_BG_METHODS}; got {background_method!r}"
            )

    planes, ch_keys, eff_spacing, unit_str = _resolve_multichannel_planes(
        image,
        lbl.shape,
        channels=channels,
        channel_names=channel_names,
        spacing=spacing,
    )

    if bg_meth is not None:
        proc_planes: list[np.ndarray] = []
        for arr in planes:
            if ndim == 2:
                proc_planes.append(_subtract_background_plane(arr, bg_meth, bg_rad))
            else:
                proc_planes.append(
                    np.stack(
                        [_subtract_background_plane(arr[z], bg_meth, bg_rad) for z in range(arr.shape[0])],
                        axis=0,
                    )
                )
        planes = proc_planes

    fg = lbl > 0
    if not np.any(fg):
        empty_rows: list[dict[str, Any]] = []
        if as_anndata:
            return to_anndata(empty_rows)
        if as_dataframe:
            try:
                import pandas as pd
            except ImportError as exc:
                raise ImportError(
                    "pandas is required for as_dataframe=True. Install it with: pip install pandas"
                ) from exc
            return pd.DataFrame(empty_rows)
        return empty_rows

    coords = np.nonzero(fg)
    fg_lbls = lbl[coords]
    max_lbl = int(fg_lbls.max())
    if max_lbl <= max(65536, 4 * fg_lbls.size):
        counts_raw = np.bincount(fg_lbls, minlength=max_lbl + 1)
        unique_labels = np.flatnonzero(counts_raw)
        if unique_labels.size == max_lbl and unique_labels[0] == 1:
            inv = fg_lbls - 1
            n_obj = max_lbl
            counts = counts_raw[1:]
        else:
            remap = np.empty(max_lbl + 1, dtype=np.intp)
            remap[unique_labels] = np.arange(unique_labels.size, dtype=np.intp)
            inv = remap[fg_lbls]
            n_obj = int(unique_labels.size)
            counts = counts_raw[unique_labels]
    else:
        unique_labels, inv = np.unique(fg_lbls, return_inverse=True)
        n_obj = int(unique_labels.size)
        counts = np.bincount(inv, minlength=n_obj)

    sum_axes = [
        np.bincount(inv, weights=coords[ax].astype(np.float64), minlength=n_obj)
        for ax in range(ndim)
    ]
    min_axes = [np.full(n_obj, lbl.shape[ax], dtype=np.int64) for ax in range(ndim)]
    max_axes = [np.full(n_obj, -1, dtype=np.int64) for ax in range(ndim)]
    for ax in range(ndim):
        np.minimum.at(min_axes[ax], inv, coords[ax])
        np.maximum.at(max_axes[ax], inv, coords[ax])

    # Precompute vectorized per-channel stats across all objects.
    obj_indices = np.arange(n_obj)
    ch_stats: list[list[tuple[float, float, float, float, float, float]]] = []
    for arr in planes:
        fg_vals = arr[coords]
        fin = np.isfinite(fg_vals)
        fin_inv = inv[fin]
        fin_vals = fg_vals[fin]
        fin_cnt = np.bincount(fin_inv, minlength=n_obj)
        fin_sum = np.bincount(fin_inv, weights=fin_vals, minlength=n_obj)
        fin_min = np.full(n_obj, np.inf, dtype=np.float64)
        fin_max = np.full(n_obj, -np.inf, dtype=np.float64)
        if fin_vals.size > 0:
            np.minimum.at(fin_min, fin_inv, fin_vals)
            np.maximum.at(fin_max, fin_inv, fin_vals)
            order = np.argsort(fin_inv, kind="mergesort")
            s_inv = fin_inv[order]
            s_vals = fin_vals[order]
            starts = np.searchsorted(s_inv, obj_indices, side="left")
            ends = np.searchsorted(s_inv, obj_indices, side="right")
        else:
            s_vals = np.empty(0, dtype=np.float64)
            starts = np.zeros(n_obj, dtype=np.intp)
            ends = np.zeros(n_obj, dtype=np.intp)

        voxel_scale = float(np.prod(eff_spacing))
        per_obj: list[tuple[float, float, float, float, float, float]] = []
        for idx in range(n_obj):
            fc = int(fin_cnt[idx])
            if fc == 0:
                per_obj.append((math.nan, math.nan, math.nan, math.nan, math.nan, math.nan))
            else:
                ov = s_vals[starts[idx] : ends[idx]]
                s1 = float(fin_sum[idx])
                if ov.size <= 1:
                    std_val = 0.0
                else:
                    max_abs = float(np.max(np.abs(ov)))
                    if max_abs == 0.0:
                        std_val = 0.0
                    elif max_abs > 1e150 or max_abs < 1e-150:
                        ov_s = ov / max_abs
                        dev_s = ov_s - float(np.mean(ov_s))
                        std_val = max_abs * math.sqrt(float(np.sum(dev_s * dev_s)) / float(ov.size))
                    else:
                        std_val = float(np.std(ov))
                per_obj.append(
                    (
                        s1 / float(fc),
                        std_val,
                        float(fin_min[idx]),
                        float(fin_max[idx]),
                        float(np.median(ov)),
                        s1 * voxel_scale,
                    )
                )
        ch_stats.append(per_obj)

    # Radial shells (vectorized across all objects).
    shell_means: list[np.ndarray] = []
    if n_shells > 0:
        rad_edt = _compute_radial_edt_inside_labels(lbl)
        rad_vals = rad_edt[coords]
        max_rad = np.zeros(n_obj, dtype=np.float64)
        np.maximum.at(max_rad, inv, rad_vals)
        obj_max = np.maximum(max_rad[inv], 1e-12)
        # 0 at center (largest EDT), 1 at boundary (smallest EDT).
        r_norm = np.clip(1.0 - (rad_vals / obj_max), 0.0, 1.0)
        shell_idx = np.minimum(n_shells - 1, np.floor(r_norm * n_shells).astype(np.int64))
        pair_idx = inv * n_shells + shell_idx
        n_bins = n_obj * n_shells
        for arr in planes:
            fg_vals = arr[coords]
            fin = np.isfinite(fg_vals)
            scnt = np.bincount(pair_idx[fin], minlength=n_bins).reshape(n_obj, n_shells)
            ssum = np.bincount(pair_idx[fin], weights=fg_vals[fin], minlength=n_bins).reshape(n_obj, n_shells)
            smean = np.where(scnt > 0, ssum / np.maximum(scnt, 1), math.nan)
            shell_means.append(smean)

    # Neighbor contacts & nearest centroid distances.
    contacts: dict[int, set[int]] = {}
    touch_faces: dict[int, int] = {}
    nn_dist_arr: np.ndarray = np.full(n_obj, math.inf, dtype=np.float64)
    nn_id_arr: np.ndarray = np.zeros(n_obj, dtype=np.int64)
    if measure_neighbors:
        contacts, touch_faces = _compute_neighbor_contacts(lbl, unique_labels)
        if n_obj >= 2:
            centroids_phys = np.column_stack(
                [(sum_axes[ax] / counts) * eff_spacing[ax] for ax in range(ndim)]
            )
            used_kdtree = False
            if n_obj >= 64 and np.all(np.isfinite(centroids_phys)):
                max_coord = float(np.max(np.abs(centroids_phys)))
                if max_coord <= 1e140:
                    try:
                        spatial = importlib.import_module("scipy.spatial")
                        ckdtree_cls = getattr(spatial, "cKDTree", None)
                    except ImportError:
                        ckdtree_cls = None
                    if ckdtree_cls is not None:
                        tree = ckdtree_cls(centroids_phys)
                        d2, idx2 = tree.query(centroids_phys, k=2)
                        if bool(np.all(idx2 < n_obj)):
                            self_idx = np.arange(n_obj)
                            pick0 = idx2[:, 1] == self_idx
                            nn_idx = np.where(pick0, idx2[:, 0], idx2[:, 1]).astype(np.intp)
                            nn_dist_arr = np.where(pick0, d2[:, 0], d2[:, 1]).astype(np.float64)
                            # Resolve exact equidistant/coincident ties deterministically so
                            # SciPy matches bare-NumPy `np.argmin` (smallest label ID wins).
                            balls = tree.query_ball_point(
                                centroids_phys, r=nn_dist_arr * (1.0 + 1e-12)
                            )
                            for i, nbrs in enumerate(balls):
                                if len(nbrs) > 2:
                                    cands = sorted(j for j in nbrs if j != i)
                                    if cands:
                                        diff_c = centroids_phys[cands] - centroids_phys[i]
                                        dists_c = np.sqrt(np.sum(diff_c * diff_c, axis=1))
                                        best_c = int(np.argmin(dists_c))
                                        nn_idx[i] = cands[best_c]
                                        nn_dist_arr[i] = float(dists_c[best_c])
                            nn_id_arr = unique_labels[nn_idx].astype(np.int64)
                            used_kdtree = True
            if not used_kdtree:
                for i in range(n_obj):
                    diff = centroids_phys - centroids_phys[i]
                    dists = np.sqrt(np.sum(diff * diff, axis=1))
                    dists[i] = math.inf
                    best_j = int(np.argmin(dists))
                    nn_dist_arr[i] = float(dists[best_j])
                    nn_id_arr[i] = int(unique_labels[best_j])

    # 3D surface area via face differences when ndim == 3.
    surface_areas_3d: np.ndarray | None = None
    if ndim == 3:
        sz, sy, sx = eff_spacing
        pad3 = np.pad(lbl, 1, mode="constant", constant_values=0)
        c3 = pad3[1:-1, 1:-1, 1:-1]
        inv_vol = np.full(lbl.shape, -1, dtype=np.intp)
        inv_vol[coords] = inv
        fz = np.zeros(n_obj, dtype=np.int64)
        fy = np.zeros(n_obj, dtype=np.int64)
        fx = np.zeros(n_obj, dtype=np.int64)
        for dm, acc in (
            (fg & (c3 != pad3[:-2, 1:-1, 1:-1]), fz),
            (fg & (c3 != pad3[2:, 1:-1, 1:-1]), fz),
            (fg & (c3 != pad3[1:-1, :-2, 1:-1]), fy),
            (fg & (c3 != pad3[1:-1, 2:, 1:-1]), fy),
            (fg & (c3 != pad3[1:-1, 1:-1, :-2]), fx),
            (fg & (c3 != pad3[1:-1, 1:-1, 2:]), fx),
        ):
            if np.any(dm):
                acc += np.bincount(inv_vol[dm], minlength=n_obj)
        surface_areas_3d = fz * (sy * sx) + fy * (sz * sx) + fx * (sz * sy)

    rows: list[dict[str, Any]] = []
    for idx in range(n_obj):
        obj_id = int(unique_labels[idx])
        cnt = int(counts[idx])
        if ndim == 2:
            sy, sx = eff_spacing
            cy_px = float(sum_axes[0][idx] / cnt)
            cx_px = float(sum_axes[1][idx] / cnt)
            y0, y1 = int(min_axes[0][idx]), int(max_axes[0][idx]) + 1
            x0, x1 = int(min_axes[1][idx]), int(max_axes[1][idx]) + 1
            sub_mask = lbl[y0:y1, x0:x1] == obj_id
            perim = _perimeter_2d_crof(sub_mask, sy, sx)
            area_phys = float(cnt) * sy * sx
            circ = min(1.0, (4.0 * math.pi * area_phys) / (perim * perim)) if perim > 0.0 else 0.0
            hull_area = _convex_hull_area_mask_2d(sub_mask, cnt)
            solidity = min(1.0, float(cnt) / hull_area) if hull_area > 0.0 else 1.0
            pts_y, pts_x = np.nonzero(sub_mask)
            if cnt < 2:
                major = minor = ecc = 0.0
            else:
                dy_c = pts_y.astype(np.float64) * sy
                dx_c = pts_x.astype(np.float64) * sx
                dy_c -= float(np.mean(dy_c))
                dx_c -= float(np.mean(dx_c))
                inv_cnt = 1.0 / float(cnt)
                a_m = float(np.dot(dy_c, dy_c)) * inv_cnt
                c_m = float(np.dot(dx_c, dx_c)) * inv_cnt
                b_m = float(np.dot(dy_c, dx_c)) * inv_cnt
                scale_m = max(a_m, c_m)
                if scale_m > 0.0 and math.isfinite(scale_m):
                    a_s = a_m / scale_m
                    c_s = c_m / scale_m
                    b_s = b_m / scale_m
                    tr_s = a_s + c_s
                    disc_s = math.hypot(a_s - c_s, 2.0 * b_s)
                    lam_max_s = max(0.0, 0.5 * (tr_s + disc_s))
                    lam_min_s = (
                        max(0.0, (a_s * c_s - b_s * b_s) / lam_max_s)
                        if lam_max_s > 0.0
                        else 0.0
                    )
                    lam_max = lam_max_s * scale_m
                    lam_min = lam_min_s * scale_m
                else:
                    tr_m = a_m + c_m
                    disc_m = math.hypot(a_m - c_m, 2.0 * b_m)
                    lam_max = max(0.0, 0.5 * (tr_m + disc_m))
                    lam_min = max(0.0, 0.5 * (tr_m - disc_m))
                major = 4.0 * math.sqrt(lam_max)
                minor = 4.0 * math.sqrt(lam_min)
                ecc = math.sqrt(max(0.0, 1.0 - lam_min / lam_max)) if lam_max > 1e-15 else 0.0
            aspect = (major / minor) if minor > 1e-12 else 1.0

            row: dict[str, Any] = {
                "label": obj_id,
                "area_px": cnt,
                "area": area_phys,
                "perimeter": perim,
                "circularity": circ,
                "solidity": solidity,
                "eccentricity": ecc,
                "major_axis": major,
                "minor_axis": minor,
                "aspect_ratio": aspect,
                "centroid_y": cy_px * sy,
                "centroid_x": cx_px * sx,
                "bbox_y": y0,
                "bbox_x": x0,
                "bbox_h": y1 - y0,
                "bbox_w": x1 - x0,
                "unit": unit_str,
            }
        else:
            sz, sy, sx = eff_spacing
            cz_px = float(sum_axes[0][idx] / cnt)
            cy_px = float(sum_axes[1][idx] / cnt)
            cx_px = float(sum_axes[2][idx] / cnt)
            z0, z1 = int(min_axes[0][idx]), int(max_axes[0][idx]) + 1
            y0, y1 = int(min_axes[1][idx]), int(max_axes[1][idx]) + 1
            x0, x1 = int(min_axes[2][idx]), int(max_axes[2][idx]) + 1
            sub_mask = lbl[z0:z1, y0:y1, x0:x1] == obj_id
            vol_phys = float(cnt) * sz * sy * sx
            surf_phys = float(surface_areas_3d[idx]) if surface_areas_3d is not None else 0.0
            sphericity = (
                min(1.0, ((math.pi ** (1.0 / 3.0)) * ((6.0 * vol_phys) ** (2.0 / 3.0))) / surf_phys)
                if surf_phys > 0.0
                else 0.0
            )
            pzs, pys, pxs = np.nonzero(sub_mask)
            phys_pts = np.column_stack(
                (pzs.astype(np.float64) * sz, pys.astype(np.float64) * sy, pxs.astype(np.float64) * sx)
            )
            major, minor, ecc = _shape_moments_nd(phys_pts)
            aspect = (major / minor) if minor > 1e-12 else 1.0
            bbox_vol = max(1, (z1 - z0) * (y1 - y0) * (x1 - x0))

            row = {
                "label": obj_id,
                "voxel_count": cnt,
                "volume": vol_phys,
                "surface_area": surf_phys,
                "sphericity": sphericity,
                "extent": float(cnt) / float(bbox_vol),
                "eccentricity": ecc,
                "major_axis": major,
                "minor_axis": minor,
                "aspect_ratio": aspect,
                "centroid_z": cz_px * sz,
                "centroid_y": cy_px * sy,
                "centroid_x": cx_px * sx,
                "bbox_z": z0,
                "bbox_y": y0,
                "bbox_x": x0,
                "bbox_d": z1 - z0,
                "bbox_h": y1 - y0,
                "bbox_w": x1 - x0,
                "unit": unit_str,
            }

        for c_i, ch_key in enumerate(ch_keys):
            c_mean, c_std, c_min, c_max, c_med, c_intden = ch_stats[c_i][idx]
            row[f"{ch_key}_mean"] = c_mean
            row[f"{ch_key}_std"] = c_std
            row[f"{ch_key}_min"] = c_min
            row[f"{ch_key}_max"] = c_max
            row[f"{ch_key}_median"] = c_med
            row[f"{ch_key}_integrated_density"] = c_intden
            if n_shells > 0:
                for s in range(n_shells):
                    row[f"{ch_key}_shell_{s}_mean"] = float(shell_means[c_i][idx, s])

        if len(ch_keys) == 1:
            c_mean, c_std, c_min, c_max, c_med, c_intden = ch_stats[0][idx]
            row["mean"] = c_mean
            row["std"] = c_std
            row["min"] = c_min
            row["max"] = c_max
            row["median"] = c_med
            row["integrated_density"] = c_intden

        if measure_neighbors:
            nb_set = contacts.get(obj_id, set())
            row["neighbor_count"] = len(nb_set)
            row["neighbors"] = sorted(nb_set)
            row["touching_boundary_px"] = int(touch_faces.get(obj_id, 0))
            row["nearest_neighbor_id"] = int(nn_id_arr[idx])
            row["nearest_neighbor_distance"] = float(nn_dist_arr[idx])

        rows.append(row)

    if as_anndata:
        return to_anndata(rows)
    if as_dataframe:
        try:
            import pandas as pd
        except ImportError as exc:
            raise ImportError(
                "pandas is required for as_dataframe=True. Install it with: pip install pandas"
            ) from exc
        return pd.DataFrame(rows)
    return rows
