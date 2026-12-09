"""NOT A TRANSCRIPTION — cleanroom Layer-B local thickness, trabecular morphometry, Euler-Poincaré topology, Sholl arborization, and fractal/lacunarity analysis.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, PIL, sklearn, or PySide6):
  * `local_thickness_2d`, `local_thickness_3d`: Hildebrand & Rüegsegger (1997) maximal-inscribed
    disk/sphere diameter maps from exact anisotropic Euclidean distance transforms.
  * `euler_characteristic`: exact 2D (4/8-connected) and 3D (6/26-connected) Euler-Poincaré characteristic.
  * `anisotropy_mil`: Mean Intercept Length (MIL) stereology and quadratic fabric tensor eigenanalysis.
  * `trabecular_metrics`: BV/TV, BS, BS/BV, Tb.Th, Tb.Sp, Euler number, Conn.D, and DA.
  * `sholl_analysis`: 2D/3D concentric-shell arborization profile, critical radius, ramification index,
    and semi-log Sholl decay regression.
  * `fractal_lacunarity`: 2D/3D grid box-counting fractal dimension and integral-image gliding-box lacunarity.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext import analysis3d
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus

__all__ = [
    "FractalResult",
    "ShollResult",
    "TrabecularMetrics",
    "anisotropy_mil",
    "euler_characteristic",
    "fractal_lacunarity",
    "local_thickness_2d",
    "local_thickness_3d",
    "sholl_analysis",
    "trabecular_metrics",
]


@dataclass
class TrabecularMetrics:
    """3D trabecular and porous morphometry summary metrics."""

    bv_tv: float
    bone_volume: float
    total_volume: float
    bone_surface: float
    bs_bv: float
    tb_th_mean: float
    tb_th_std: float
    tb_th_max: float
    tb_sp_mean: float
    tb_sp_std: float
    tb_sp_max: float
    euler_number: int
    connectivity: float
    connectivity_density: float
    degree_of_anisotropy: float
    spacing: tuple[float, float, float]


@dataclass
class ShollResult:
    """2D or 3D Sholl neuronal arborization profile and regression summary."""

    radii: np.ndarray
    intersections: np.ndarray
    area_normalized: np.ndarray
    critical_radius: float
    max_intersections: int
    mean_intersections: float
    enclosing_radius: float
    ramification_index: float
    sholl_decay: float
    regression_r2: float
    origin: tuple[float, ...]


@dataclass
class FractalResult:
    """2D or 3D box-counting fractal dimension and gliding-box lacunarity."""

    box_sizes: np.ndarray
    box_counts: np.ndarray
    fractal_dimension: float
    r_squared: float
    lacunarity: np.ndarray
    mean_lacunarity: float


def _require_non_bool_float(
    val: Any,
    name: str,
    *,
    minimum: float | None = None,
    strict: bool = False,
) -> float:
    """Validate a finite scalar float (rejecting booleans and non-finite inputs)."""
    if isinstance(val, bool) or not isinstance(val, (int, float, np.number)):
        raise ValueError(f"{name} must be a numeric scalar; got {val!r}")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite; got {val!r}")
    if minimum is not None:
        if strict and not (fval > minimum):
            raise ValueError(f"{name} must be > {minimum}; got {val!r}")
        if not strict and not (fval >= minimum):
            raise ValueError(f"{name} must be >= {minimum}; got {val!r}")
    return fval


def _require_non_bool_int(val: Any, name: str, *, minimum: int | None = None) -> int:
    """Validate an integer parameter (rejecting booleans)."""
    if isinstance(val, bool) or not isinstance(val, (int, np.integer)):
        raise ValueError(f"{name} must be an integer; got {val!r}")
    ival = int(val)
    if minimum is not None and ival < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {val!r}")
    return ival


def _normalize_spacing_for_ndim(spacing: Any, ndim: int) -> tuple[float, ...]:
    """Validate and normalize spatial voxel spacing for `ndim` (`2` or `3`)."""
    if isinstance(spacing, (int, float, np.number)) and not isinstance(spacing, bool):
        val = _require_non_bool_float(spacing, "spacing", minimum=0.0, strict=True)
        return (val,) * ndim
    if isinstance(spacing, np.ndarray):
        seq = spacing.tolist()
    elif isinstance(spacing, (tuple, list)):
        seq = list(spacing)
    else:
        raise ValueError(f"spacing must be a scalar or {ndim}-element sequence; got {spacing!r}")
    if len(seq) != ndim:
        raise ValueError(f"spacing must have {ndim} elements; got {len(seq)}")
    return tuple(
        _require_non_bool_float(entry, f"spacing[{idx}]", minimum=0.0, strict=True)
        for idx, entry in enumerate(seq)
    )


def _extract_array_and_spacing(
    data: np.ndarray | ImagePlus,
    spacing: Any,
    *,
    expected_ndim: int | None = None,
) -> tuple[np.ndarray, tuple[float, ...]]:
    """Extract binary foreground array and physical spacing from an ndarray or `ImagePlus`."""
    if isinstance(data, ImagePlus):
        if data.image_type == COLOR_RGB:
            raise ValueError("COLOR_RGB ImagePlus is not supported for binary morphometry")
        n_t, n_z, n_c, _, _ = data.planes.shape
        if n_t != 1 or n_c != 1:
            raise ValueError(
                f"Expected single-frame single-channel ImagePlus (nT=1, nC=1); got shape {data.planes.shape}"
            )
        if expected_ndim == 2:
            if n_z != 1:
                raise ValueError(f"Expected 2D single-slice ImagePlus; got nZ={n_z}")
            raw = np.asarray(data.planes.plane(0, 0, 0))
        elif expected_ndim == 3:
            raw = np.stack([data.planes.plane(0, z, 0) for z in range(n_z)], axis=0)
        elif n_z == 1:
            raw = np.asarray(data.planes.plane(0, 0, 0))
        else:
            raw = np.stack([data.planes.plane(0, z, 0) for z in range(n_z)], axis=0)

        if spacing is None:
            cal = data.calibration
            if raw.ndim == 2:
                sp_raw: Any = (float(cal.pixel_height), float(cal.pixel_width))
            else:
                sp_raw = (
                    float(cal.pixel_depth),
                    float(cal.pixel_height),
                    float(cal.pixel_width),
                )
        else:
            sp_raw = spacing
    else:
        raw = np.asarray(data)
        if expected_ndim is not None and raw.ndim != expected_ndim:
            raise ValueError(f"Expected {expected_ndim}D array; got shape {raw.shape}")
        if raw.ndim not in (2, 3):
            raise ValueError(f"Expected 2D or 3D array; got shape {raw.shape}")
        sp_raw = (1.0,) * raw.ndim if spacing is None else spacing

    sp = _normalize_spacing_for_ndim(sp_raw, raw.ndim)
    fg = raw if raw.dtype == np.dtype(bool) else (raw > 0)
    return fg, sp


def _linear_fit_r2(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    """Fit `y = slope * x + intercept` and return `(slope, intercept, r_squared)`."""
    n = len(x)
    if n < 2:
        return 0.0, (float(y[0]) if n == 1 else 0.0), 0.0
    xm = float(np.mean(x))
    ym = float(np.mean(y))
    dx = x - xm
    dy = y - ym
    ss_xx = float(np.sum(dx * dx))
    if ss_xx <= 0.0:
        return 0.0, ym, 0.0
    slope = float(np.sum(dx * dy)) / ss_xx
    intercept = ym - slope * xm
    ss_tot = float(np.sum(dy * dy))
    if ss_tot <= 0.0:
        return slope, intercept, 1.0
    y_hat = slope * x + intercept
    ss_res = float(np.sum((y - y_hat) ** 2))
    r2 = max(0.0, min(1.0, 1.0 - ss_res / ss_tot))
    return slope, intercept, r2


def local_thickness_2d(
    mask: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float] | list[float] | float | None = None,
    min_radius: float = 0.0,
) -> np.ndarray:
    """Compute 2D Hildebrand & Rüegsegger (1997) maximal-inscribed-disk diameter map."""
    fg, sp = _extract_array_and_spacing(mask, spacing, expected_ndim=2)
    min_r = _require_non_bool_float(min_radius, "min_radius", minimum=0.0, strict=False)
    sy, sx = sp
    h, w = fg.shape
    if h == 0 or w == 0 or not np.any(fg):
        return np.zeros((h, w), dtype=np.float64)
    if np.all(fg):
        return np.full((h, w), np.inf, dtype=np.float64)

    edt = analysis3d.distance_transform_3d(fg, spacing=sp).astype(np.float64)

    # Prune centers whose inscribed disk is strictly contained inside a neighbor's disk.
    pad_edt = np.pad(edt, 1, mode="constant", constant_values=0.0)
    dominated = np.zeros((h, w), dtype=bool)
    iso = (sy == sx) and (float(np.max(edt)) / sy < 1000.0)
    if iso:
        r_in = np.sqrt(np.maximum(0.0, np.rint((edt / sy) ** 2) - 1.0)) * sy
    for dy in (-1, 0, 1):
        yslc = slice(1 + dy, 1 + dy + h)
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            step = math.hypot(dy * sy, dx * sx)
            xslc = slice(1 + dx, 1 + dx + w)
            nb = pad_edt[yslc, xslc]
            if iso:
                dominated |= nb * (1.0 - 1e-5) > (r_in + step)
            else:
                dominated |= nb >= (edt + step)

    seeds = fg & (~dominated) & (edt > 0.0) & (edt >= min_r)
    thick = np.zeros((h, w), dtype=np.float64)
    min_axis = min(sy, sx)

    large_seeds = seeds & (edt > min_axis)
    sy_idx, sx_idx = np.nonzero(large_seeds)
    if sy_idx.size > 0:
        r_vals = edt[sy_idx, sx_idx]
        order = np.argsort(r_vals)[::-1]
        r_sorted = r_vals[order]
        sy_sorted = sy_idx[order]
        sx_sorted = sx_idx[order]
        boundaries = np.concatenate(
            ([0], np.flatnonzero(r_sorted[1:] != r_sorted[:-1]) + 1, [r_sorted.size])
        )
        for b_i in range(len(boundaries) - 1):
            if b_i > 0 and not np.any(fg & (thick == 0.0)):
                break
            lo_b, hi_b = int(boundaries[b_i]), int(boundaries[b_i + 1])
            r = float(r_sorted[lo_b])
            diam = 2.0 * r
            ry = int(math.floor(r / sy))
            rx = int(math.floor(r / sx))
            ys = sy_sorted[lo_b:hi_b]
            xs = sx_sorted[lo_b:hi_b]
            y0 = max(0, int(ys.min()) - ry)
            y1 = min(h, int(ys.max()) + ry + 1)
            x0 = max(0, int(xs.min()) - rx)
            x1 = min(w, int(xs.max()) + rx + 1)
            if not np.any(fg[y0:y1, x0:x1] & (thick[y0:y1, x0:x1] == 0.0)):
                continue

            dy_vec = np.arange(-ry, ry + 1, dtype=np.float64)[:, None] * sy
            dx_vec = np.arange(-rx, rx + 1, dtype=np.float64)[None, :] * sx
            r_sq_lim = (r * r) * (1.0 - 1e-6)
            disk = (dy_vec * dy_vec + dx_vec * dx_vec) < r_sq_lim
            disk[ry, rx] = True

            n_seeds = hi_b - lo_b
            n_disk = int(np.sum(disk))

            if n_seeds > 4 * n_disk and n_seeds > 64:
                bh, bw = y1 - y0, x1 - x0
                seed_box = np.zeros((bh, bw), dtype=bool)
                seed_box[ys - y0, xs - x0] = True
                covered = np.zeros((bh, bw), dtype=bool)
                oy_idx, ox_idx = np.nonzero(disk)
                for oy_i, ox_i in zip((oy_idx - ry).tolist(), (ox_idx - rx).tolist(), strict=False):
                    dy0 = max(0, oy_i)
                    dy1 = bh + min(0, oy_i)
                    sy0 = max(0, -oy_i)
                    sy1 = bh - max(0, oy_i)
                    dx0 = max(0, ox_i)
                    dx1 = bw + min(0, ox_i)
                    sx0 = max(0, -ox_i)
                    sx1 = bw - max(0, ox_i)
                    covered[dy0:dy1, dx0:dx1] |= seed_box[sy0:sy1, sx0:sx1]
                sub = thick[y0:y1, x0:x1]
                sub[covered & (sub == 0.0)] = diam
            else:
                for cy, cx in zip(ys.tolist(), xs.tolist(), strict=False):
                    cy0 = max(0, cy - ry)
                    cy1 = min(h, cy + ry + 1)
                    cx0 = max(0, cx - rx)
                    cx1 = min(w, cx + rx + 1)
                    by0 = cy0 - (cy - ry)
                    by1 = by0 + (cy1 - cy0)
                    bx0 = cx0 - (cx - rx)
                    bx1 = bx0 + (cx1 - cx0)
                    sub = thick[cy0:cy1, cx0:cx1]
                    sub[disk[by0:by1, bx0:bx1] & (sub == 0.0)] = diam

    rem = fg & (edt > 0.0) & (edt >= min_r) & (thick == 0.0)
    if np.any(rem):
        thick[rem] = 2.0 * edt[rem]
    return thick


def local_thickness_3d(
    volume: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float, float] | list[float] | float | None = None,
    min_radius: float = 0.0,
) -> np.ndarray:
    """Compute 3D Hildebrand & Rüegsegger (1997) maximal-inscribed-sphere diameter map."""
    fg, sp = _extract_array_and_spacing(volume, spacing, expected_ndim=3)
    min_r = _require_non_bool_float(min_radius, "min_radius", minimum=0.0, strict=False)
    sz, sy, sx = sp
    depth, height, width = fg.shape
    if depth == 0 or height == 0 or width == 0 or not np.any(fg):
        return np.zeros((depth, height, width), dtype=np.float64)
    if np.all(fg):
        return np.full((depth, height, width), np.inf, dtype=np.float64)

    edt = analysis3d.distance_transform_3d(fg, spacing=sp).astype(np.float64)

    # Prune centers whose inscribed sphere is strictly contained inside a neighbor's sphere.
    pad_edt = np.pad(edt, 1, mode="constant", constant_values=0.0)
    dominated = np.zeros((depth, height, width), dtype=bool)
    iso = (sz == sy == sx) and (float(np.max(edt)) / sz < 1000.0)
    if iso:
        r_in = np.sqrt(np.maximum(0.0, np.rint((edt / sz) ** 2) - 1.0)) * sz
    for dz in (-1, 0, 1):
        zslc = slice(1 + dz, 1 + dz + depth)
        dz_p2 = (dz * sz) * (dz * sz)
        for dy in (-1, 0, 1):
            yslc = slice(1 + dy, 1 + dy + height)
            dy_p2 = (dy * sy) * (dy * sy)
            for dx in (-1, 0, 1):
                if dz == 0 and dy == 0 and dx == 0:
                    continue
                step = math.sqrt(dz_p2 + dy_p2 + (dx * sx) * (dx * sx))
                xslc = slice(1 + dx, 1 + dx + width)
                nb = pad_edt[zslc, yslc, xslc]
                if iso:
                    dominated |= nb * (1.0 - 1e-5) > (r_in + step)
                else:
                    dominated |= nb >= (edt + step)

    seeds = fg & (~dominated) & (edt > 0.0) & (edt >= min_r)
    thick = np.zeros((depth, height, width), dtype=np.float64)
    min_axis = min(sz, sy, sx)

    large_seeds = seeds & (edt > min_axis)
    sz_idx, sy_idx, sx_idx = np.nonzero(large_seeds)
    if sz_idx.size > 0:
        r_vals = edt[sz_idx, sy_idx, sx_idx]
        order = np.argsort(r_vals)[::-1]
        r_sorted = r_vals[order]
        sz_sorted = sz_idx[order]
        sy_sorted = sy_idx[order]
        sx_sorted = sx_idx[order]
        boundaries = np.concatenate(
            ([0], np.flatnonzero(r_sorted[1:] != r_sorted[:-1]) + 1, [r_sorted.size])
        )
        for b_i in range(len(boundaries) - 1):
            if b_i > 0 and not np.any(fg & (thick == 0.0)):
                break
            lo_b, hi_b = int(boundaries[b_i]), int(boundaries[b_i + 1])
            r = float(r_sorted[lo_b])
            diam = 2.0 * r
            rz = int(math.floor(r / sz))
            ry = int(math.floor(r / sy))
            rx = int(math.floor(r / sx))
            zs = sz_sorted[lo_b:hi_b]
            ys = sy_sorted[lo_b:hi_b]
            xs = sx_sorted[lo_b:hi_b]
            z0 = max(0, int(zs.min()) - rz)
            z1 = min(depth, int(zs.max()) + rz + 1)
            y0 = max(0, int(ys.min()) - ry)
            y1 = min(height, int(ys.max()) + ry + 1)
            x0 = max(0, int(xs.min()) - rx)
            x1 = min(width, int(xs.max()) + rx + 1)
            if not np.any(fg[z0:z1, y0:y1, x0:x1] & (thick[z0:z1, y0:y1, x0:x1] == 0.0)):
                continue

            dz_vec = np.arange(-rz, rz + 1, dtype=np.float64)[:, None, None] * sz
            dy_vec = np.arange(-ry, ry + 1, dtype=np.float64)[None, :, None] * sy
            dx_vec = np.arange(-rx, rx + 1, dtype=np.float64)[None, None, :] * sx
            r_sq_lim = (r * r) * (1.0 - 1e-6)
            ball = (dz_vec * dz_vec + dy_vec * dy_vec + dx_vec * dx_vec) < r_sq_lim
            ball[rz, ry, rx] = True

            n_seeds = hi_b - lo_b
            n_ball = int(np.sum(ball))

            if n_seeds > 4 * n_ball and n_seeds > 64:
                bz, by, bx = z1 - z0, y1 - y0, x1 - x0
                seed_box = np.zeros((bz, by, bx), dtype=bool)
                seed_box[zs - z0, ys - y0, xs - x0] = True
                covered = np.zeros((bz, by, bx), dtype=bool)
                oz_idx, oy_idx, ox_idx = np.nonzero(ball)
                for oz_i, oy_i, ox_i in zip(
                    (oz_idx - rz).tolist(),
                    (oy_idx - ry).tolist(),
                    (ox_idx - rx).tolist(), strict=False
                ):
                    dz0 = max(0, oz_i)
                    dz1 = bz + min(0, oz_i)
                    sz0 = max(0, -oz_i)
                    sz1 = bz - max(0, oz_i)
                    dy0 = max(0, oy_i)
                    dy1 = by + min(0, oy_i)
                    sy0 = max(0, -oy_i)
                    sy1 = by - max(0, oy_i)
                    dx0 = max(0, ox_i)
                    dx1 = bx + min(0, ox_i)
                    sx0 = max(0, -ox_i)
                    sx1 = bx - max(0, ox_i)
                    covered[dz0:dz1, dy0:dy1, dx0:dx1] |= seed_box[sz0:sz1, sy0:sy1, sx0:sx1]
                sub = thick[z0:z1, y0:y1, x0:x1]
                sub[covered & (sub == 0.0)] = diam
            else:
                for cz, cy, cx in zip(zs.tolist(), ys.tolist(), xs.tolist(), strict=False):
                    cz0 = max(0, cz - rz)
                    cz1 = min(depth, cz + rz + 1)
                    cy0 = max(0, cy - ry)
                    cy1 = min(height, cy + ry + 1)
                    cx0 = max(0, cx - rx)
                    cx1 = min(width, cx + rx + 1)
                    bz0 = cz0 - (cz - rz)
                    bz1 = bz0 + (cz1 - cz0)
                    by0 = cy0 - (cy - ry)
                    by1 = by0 + (cy1 - cy0)
                    bx0 = cx0 - (cx - rx)
                    bx1 = bx0 + (cx1 - cx0)
                    sub = thick[cz0:cz1, cy0:cy1, cx0:cx1]
                    sub[ball[bz0:bz1, by0:by1, bx0:bx1] & (sub == 0.0)] = diam

    rem = fg & (edt > 0.0) & (edt >= min_r) & (thick == 0.0)
    if np.any(rem):
        thick[rem] = 2.0 * edt[rem]
    return thick


def _euler_6_3d(arr3d: np.ndarray) -> int:
    """Exact 6-connected 3D Euler-Poincaré characteristic `V - E + F - C`."""
    if 0 in arr3d.shape or not np.any(arr3d):
        return 0
    v = int(np.sum(arr3d))
    e = (
        int(np.sum(arr3d[:-1, :, :] & arr3d[1:, :, :]))
        + int(np.sum(arr3d[:, :-1, :] & arr3d[:, 1:, :]))
        + int(np.sum(arr3d[:, :, :-1] & arr3d[:, :, 1:]))
    )
    f = (
        int(np.sum(arr3d[:-1, :-1, :] & arr3d[:-1, 1:, :] & arr3d[1:, :-1, :] & arr3d[1:, 1:, :]))
        + int(np.sum(arr3d[:-1, :, :-1] & arr3d[:-1, :, 1:] & arr3d[1:, :, :-1] & arr3d[1:, :, 1:]))
        + int(np.sum(arr3d[:, :-1, :-1] & arr3d[:, :-1, 1:] & arr3d[:, 1:, :-1] & arr3d[:, 1:, 1:]))
    )
    c = int(
        np.sum(
            arr3d[:-1, :-1, :-1]
            & arr3d[:-1, :-1, 1:]
            & arr3d[:-1, 1:, :-1]
            & arr3d[:-1, 1:, 1:]
            & arr3d[1:, :-1, :-1]
            & arr3d[1:, :-1, 1:]
            & arr3d[1:, 1:, :-1]
            & arr3d[1:, 1:, 1:]
        )
    )
    return v - e + f - c


def euler_characteristic(
    mask: np.ndarray | ImagePlus,
    *,
    connectivity: int | None = None,
) -> int:
    """Compute exact 2D (4 or 8) or 3D (6 or 26) Euler-Poincaré characteristic `chi`."""
    fg, _ = _extract_array_and_spacing(mask, None, expected_ndim=None)
    if fg.ndim == 2:
        conn = 8 if connectivity is None else _require_non_bool_int(connectivity, "connectivity")
        if conn not in (4, 8):
            raise ValueError(f"2D connectivity must be 4 or 8; got {connectivity!r}")
        if 0 in fg.shape or not np.any(fg):
            return 0
        padded = np.pad(fg, 1, mode="constant", constant_values=False)
        a = padded[:-1, :-1]
        b = padded[:-1, 1:]
        c = padded[1:, :-1]
        d = padded[1:, 1:]
        count = a.astype(np.int8) + b.astype(np.int8) + c.astype(np.int8) + d.astype(np.int8)
        q1 = int(np.sum(count == 1))
        q3 = int(np.sum(count == 3))
        qd = int(np.sum((count == 2) & (a == d)))
        numer = (q1 - q3 - 2 * qd) if conn == 8 else (q1 - q3 + 2 * qd)
        return int(numer // 4)

    conn = 26 if connectivity is None else _require_non_bool_int(connectivity, "connectivity")
    if conn not in (6, 26):
        raise ValueError(f"3D connectivity must be 6 or 26; got {connectivity!r}")
    if 0 in fg.shape or not np.any(fg):
        return 0
    if conn == 6:
        return _euler_6_3d(fg)
    depth, height, width = fg.shape
    box = np.ones((depth + 2, height + 2, width + 2), dtype=bool)
    box[1:-1, 1:-1, 1:-1] = ~fg
    return _euler_6_3d(box) - 1


def _orthonormal_plane_basis(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return two unit vectors `(e1, e2)` perpendicular to 3D unit vector `u`."""
    anchor = (
        np.array([1.0, 0.0, 0.0], dtype=np.float64)
        if abs(u[0]) < 0.9
        else np.array([0.0, 1.0, 0.0], dtype=np.float64)
    )
    e1 = np.cross(u, anchor)
    e1 = e1 / float(np.linalg.norm(e1))
    e2 = np.cross(u, e1)
    e2 = e2 / float(np.linalg.norm(e2))
    return e1, e2


def anisotropy_mil(
    mask: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, ...] | list[float] | float | None = None,
    n_orientations: int = 26,
) -> dict[str, Any]:
    """Estimate Mean Intercept Length (MIL) stereology and quadratic fabric tensor eigenanalysis."""
    fg, sp = _extract_array_and_spacing(mask, spacing, expected_ndim=None)
    n_ori = _require_non_bool_int(n_orientations, "n_orientations", minimum=1)
    ndim = fg.ndim
    min_ori = 6 if ndim == 3 else 3
    if n_ori < min_ori:
        raise ValueError(f"n_orientations must be >= {min_ori} for {ndim}D masks; got {n_orientations!r}")

    if 0 in fg.shape or not np.any(fg):
        return {
            "degree_of_anisotropy": 0.0,
            "eigenvalues": np.zeros(ndim, dtype=np.float64),
            "eigenvectors": np.eye(ndim, dtype=np.float64),
            "mil_values": np.zeros(n_ori, dtype=np.float64),
        }

    if ndim == 2:
        sy, sx = sp
        ys, xs = np.nonzero(fg)
        y0_p = float(ys.min()) * sy
        y1_p = float(ys.max() + 1) * sy
        x0_p = float(xs.min()) * sx
        x1_p = float(xs.max() + 1) * sx
        corners = np.array(
            [[y0_p, x0_p], [y0_p, x1_p], [y1_p, x0_p], [y1_p, x1_p]],
            dtype=np.float64,
        )
        angles = np.arange(n_ori, dtype=np.float64) * (math.pi / float(n_ori))
        dirs = np.stack((np.sin(angles), np.cos(angles)), axis=1)
        ds = 0.5 * min(sy, sx)
        h, w = fg.shape
        mil_arr = np.zeros(n_ori, dtype=np.float64)

        for idx in range(n_ori):
            u = dirs[idx]
            e1 = np.array([-u[1], u[0]], dtype=np.float64)
            s_proj = corners @ u
            a_proj = corners @ e1
            s_min, s_max = float(s_proj.min()), float(s_proj.max())
            a_min, a_max = float(a_proj.min()), float(a_proj.max())
            n_steps = max(2, int(math.ceil((s_max - s_min) / ds)) + 1)
            s_vec = np.linspace(s_min, s_max, n_steps, dtype=np.float64)
            a_vec = np.linspace(a_min, a_max, 65, dtype=np.float64)
            pts = s_vec[:, None, None] * u[None, None, :] + a_vec[None, :, None] * e1[None, None, :]
            iy = np.floor(pts[..., 0] / sy).astype(np.intp)
            ix = np.floor(pts[..., 1] / sx).astype(np.intp)
            inside = (iy >= 0) & (iy < h) & (ix >= 0) & (ix < w)
            hits = np.zeros_like(inside)
            hits[inside] = fg[iy[inside], ix[inside]]
            step_actual = (s_max - s_min) / float(n_steps - 1)
            total_len = float(np.sum(hits)) * step_actual
            chords = int(np.sum(hits[0])) + int(np.sum(hits[1:] & (~hits[:-1])))
            mil_arr[idx] = (total_len / float(chords)) if chords > 0 else 0.0

        valid = mil_arr > 0.0
        if int(np.sum(valid)) < 3:
            return {
                "degree_of_anisotropy": 0.0,
                "eigenvalues": np.zeros(2, dtype=np.float64),
                "eigenvectors": np.eye(2, dtype=np.float64),
                "mil_values": mil_arr,
            }
        uv = dirs[valid]
        design = np.column_stack((uv[:, 0] ** 2, uv[:, 1] ** 2, 2.0 * uv[:, 0] * uv[:, 1]))
        rhs = 1.0 / (mil_arr[valid] ** 2)
        coeffs, _, _, _ = np.linalg.lstsq(design, rhs, rcond=None)
        mat = np.array([[coeffs[0], coeffs[2]], [coeffs[2], coeffs[1]]], dtype=np.float64)
    else:
        sz, sy, sx = sp
        zs, ys, xs = np.nonzero(fg)
        z0_p = float(zs.min()) * sz
        z1_p = float(zs.max() + 1) * sz
        y0_p = float(ys.min()) * sy
        y1_p = float(ys.max() + 1) * sy
        x0_p = float(xs.min()) * sx
        x1_p = float(xs.max() + 1) * sx
        corners = np.array(
            [
                [z0_p, y0_p, x0_p],
                [z0_p, y0_p, x1_p],
                [z0_p, y1_p, x0_p],
                [z0_p, y1_p, x1_p],
                [z1_p, y0_p, x0_p],
                [z1_p, y0_p, x1_p],
                [z1_p, y1_p, x0_p],
                [z1_p, y1_p, x1_p],
            ],
            dtype=np.float64,
        )
        k_idx = np.arange(n_ori, dtype=np.float64)
        uz = (k_idx + 0.5) / float(n_ori)
        r_xy = np.sqrt(np.maximum(0.0, 1.0 - uz * uz))
        phi = k_idx * (math.pi * (3.0 - math.sqrt(5.0)))
        dirs = np.stack((uz, r_xy * np.sin(phi), r_xy * np.cos(phi)), axis=1)
        ds = 0.5 * min(sz, sy, sx)
        depth, height, width = fg.shape
        mil_arr = np.zeros(n_ori, dtype=np.float64)

        for idx in range(n_ori):
            u = dirs[idx]
            e1, e2 = _orthonormal_plane_basis(u)
            s_proj = corners @ u
            a_proj = corners @ e1
            b_proj = corners @ e2
            s_min, s_max = float(s_proj.min()), float(s_proj.max())
            a_min, a_max = float(a_proj.min()), float(a_proj.max())
            b_min, b_max = float(b_proj.min()), float(b_proj.max())
            n_steps = max(2, int(math.ceil((s_max - s_min) / ds)) + 1)
            s_vec = np.linspace(s_min, s_max, n_steps, dtype=np.float64)
            a_vec = np.linspace(a_min, a_max, 21, dtype=np.float64)
            b_vec = np.linspace(b_min, b_max, 21, dtype=np.float64)
            aa, bb = np.meshgrid(a_vec, b_vec, indexing="ij")
            perp = aa.ravel()[:, None] * e1[None, :] + bb.ravel()[:, None] * e2[None, :]
            pts = s_vec[:, None, None] * u[None, None, :] + perp[None, :, :]
            iz = np.floor(pts[..., 0] / sz).astype(np.intp)
            iy = np.floor(pts[..., 1] / sy).astype(np.intp)
            ix = np.floor(pts[..., 2] / sx).astype(np.intp)
            inside = (
                (iz >= 0)
                & (iz < depth)
                & (iy >= 0)
                & (iy < height)
                & (ix >= 0)
                & (ix < width)
            )
            hits = np.zeros_like(inside)
            hits[inside] = fg[iz[inside], iy[inside], ix[inside]]
            step_actual = (s_max - s_min) / float(n_steps - 1)
            total_len = float(np.sum(hits)) * step_actual
            chords = int(np.sum(hits[0])) + int(np.sum(hits[1:] & (~hits[:-1])))
            mil_arr[idx] = (total_len / float(chords)) if chords > 0 else 0.0

        valid = mil_arr > 0.0
        if int(np.sum(valid)) < 6:
            return {
                "degree_of_anisotropy": 0.0,
                "eigenvalues": np.zeros(3, dtype=np.float64),
                "eigenvectors": np.eye(3, dtype=np.float64),
                "mil_values": mil_arr,
            }
        uv = dirs[valid]
        design = np.column_stack(
            (
                uv[:, 0] ** 2,
                uv[:, 1] ** 2,
                uv[:, 2] ** 2,
                2.0 * uv[:, 0] * uv[:, 1],
                2.0 * uv[:, 0] * uv[:, 2],
                2.0 * uv[:, 1] * uv[:, 2],
            )
        )
        rhs = 1.0 / (mil_arr[valid] ** 2)
        coeffs, _, _, _ = np.linalg.lstsq(design, rhs, rcond=None)
        mat = np.array(
            [
                [coeffs[0], coeffs[3], coeffs[4]],
                [coeffs[3], coeffs[1], coeffs[5]],
                [coeffs[4], coeffs[5], coeffs[2]],
            ],
            dtype=np.float64,
        )

    eigvals_m, eigvecs_m = np.linalg.eigh(mat)
    max_m = float(np.max(eigvals_m))
    if not math.isfinite(max_m) or max_m <= 0.0:
        return {
            "degree_of_anisotropy": 0.0,
            "eigenvalues": np.zeros(ndim, dtype=np.float64),
            "eigenvectors": np.eye(ndim, dtype=np.float64),
            "mil_values": mil_arr,
        }

    clamped_m = np.maximum(eigvals_m, max_m * 1e-12)
    fabric_eigs = (1.0 / np.sqrt(clamped_m))[::-1]
    fabric_vecs = eigvecs_m[:, ::-1]
    lam_min = float(fabric_eigs[0])
    lam_max = float(fabric_eigs[-1])
    da = max(0.0, min(1.0, 1.0 - (lam_min / lam_max))) if lam_max > 0.0 else 0.0

    return {
        "degree_of_anisotropy": float(da),
        "eigenvalues": fabric_eigs,
        "eigenvectors": fabric_vecs,
        "mil_values": mil_arr,
    }


def _physical_surface_area_3d(fg: np.ndarray, sp: tuple[float, float, float]) -> float:
    """Compute spacing-weighted exposed voxel boundary-face area of a 3D boolean mask."""
    if 0 in fg.shape or not np.any(fg):
        return 0.0
    sz, sy, sx = sp
    padded = np.pad(fg, 1, mode="constant", constant_values=False)
    center = padded[1:-1, 1:-1, 1:-1]
    fz = int(np.sum(center & (~padded[:-2, 1:-1, 1:-1])) + np.sum(center & (~padded[2:, 1:-1, 1:-1])))
    fy = int(np.sum(center & (~padded[1:-1, :-2, 1:-1])) + np.sum(center & (~padded[1:-1, 2:, 1:-1])))
    fx = int(np.sum(center & (~padded[1:-1, 1:-1, :-2])) + np.sum(center & (~padded[1:-1, 1:-1, 2:])))
    return float(fz * (sy * sx) + fy * (sz * sx) + fx * (sz * sy))


def _thickness_stats(tmap: np.ndarray, mask: np.ndarray) -> tuple[float, float, float]:
    """Summarize mean, std, and max of `tmap` over `mask`, guarding empty and infinite cases."""
    if not np.any(mask):
        return 0.0, 0.0, 0.0
    arr = tmap[mask]
    if np.all(np.isinf(arr)):
        return math.inf, 0.0, math.inf
    finite_arr = arr[np.isfinite(arr)]
    if len(finite_arr) == 0:
        return 0.0, 0.0, 0.0
    return float(np.mean(finite_arr)), float(np.std(finite_arr)), float(np.max(finite_arr))


def trabecular_metrics(
    volume: np.ndarray | ImagePlus,
    *,
    spacing: tuple[float, float, float] | list[float] | float | None = None,
    roi_mask: np.ndarray | None = None,
) -> TrabecularMetrics:
    """Compute 3D trabecular morphometry, topology, thickness, spacing, and anisotropy metrics."""
    raw_fg, sp_raw = _extract_array_and_spacing(volume, spacing, expected_ndim=3)
    sp = (float(sp_raw[0]), float(sp_raw[1]), float(sp_raw[2]))
    sz, sy, sx = sp
    voxel_vol = sz * sy * sx

    if roi_mask is not None:
        roi_arr = np.asarray(roi_mask)
        if roi_arr.shape != raw_fg.shape:
            raise ValueError(
                f"roi_mask shape {roi_arr.shape} does not match volume shape {raw_fg.shape}"
            )
        roi = roi_arr if roi_arr.dtype == np.dtype(bool) else (roi_arr > 0)
        fg = raw_fg & roi
        bg = (~fg) & roi
        total_voxels = int(np.sum(roi))
    else:
        fg = raw_fg
        bg = ~fg
        total_voxels = int(fg.size)

    bone_voxels = int(np.sum(fg))
    total_volume = float(total_voxels) * voxel_vol
    bone_volume = float(bone_voxels) * voxel_vol
    bv_tv = (bone_volume / total_volume) if total_volume > 0.0 else 0.0
    bone_surface = _physical_surface_area_3d(fg, sp)
    bs_bv = (bone_surface / bone_volume) if bone_volume > 0.0 else 0.0

    th_map = local_thickness_3d(fg, spacing=sp)
    tb_th_mean, tb_th_std, tb_th_max = _thickness_stats(th_map, fg)

    sp_map = local_thickness_3d(bg, spacing=sp)
    tb_sp_mean, tb_sp_std, tb_sp_max = _thickness_stats(sp_map, bg)

    euler_num = euler_characteristic(fg, connectivity=26)
    if bone_voxels == 0:
        conn = 0.0
    else:
        conn = float(max(0, 1 - euler_num))
    conn_d = (conn / total_volume) if total_volume > 0.0 else 0.0

    mil_res = anisotropy_mil(fg, spacing=sp)
    da = float(mil_res["degree_of_anisotropy"])

    return TrabecularMetrics(
        bv_tv=float(bv_tv),
        bone_volume=float(bone_volume),
        total_volume=float(total_volume),
        bone_surface=float(bone_surface),
        bs_bv=float(bs_bv),
        tb_th_mean=tb_th_mean,
        tb_th_std=tb_th_std,
        tb_th_max=tb_th_max,
        tb_sp_mean=tb_sp_mean,
        tb_sp_std=tb_sp_std,
        tb_sp_max=tb_sp_max,
        euler_number=int(euler_num),
        connectivity=conn,
        connectivity_density=float(conn_d),
        degree_of_anisotropy=da,
        spacing=sp,
    )


def _min_fg_neighbor_dist_2d(fg: np.ndarray, dist_map: np.ndarray) -> np.ndarray:
    """Minimum `dist_map` among 8-connected foreground neighbors at every pixel."""
    h, w = fg.shape
    fg_dist = np.where(fg, dist_map, np.inf)
    pad_d = np.pad(fg_dist, 1, mode="constant", constant_values=np.inf)
    min_nb = np.full((h, w), np.inf, dtype=np.float64)
    for dy in (-1, 0, 1):
        yslc = slice(1 + dy, 1 + dy + h)
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            xslc = slice(1 + dx, 1 + dx + w)
            min_nb = np.minimum(min_nb, pad_d[yslc, xslc])
    return min_nb


def _min_fg_neighbor_dist_3d(fg: np.ndarray, dist_map: np.ndarray) -> np.ndarray:
    """Minimum `dist_map` among 26-connected foreground neighbors at every voxel."""
    depth, height, width = fg.shape
    fg_dist = np.where(fg, dist_map, np.inf)
    pad_d = np.pad(fg_dist, 1, mode="constant", constant_values=np.inf)
    min_nb = np.full((depth, height, width), np.inf, dtype=np.float64)
    for dz in (-1, 0, 1):
        zslc = slice(1 + dz, 1 + dz + depth)
        for dy in (-1, 0, 1):
            yslc = slice(1 + dy, 1 + dy + height)
            for dx in (-1, 0, 1):
                if dz == 0 and dy == 0 and dx == 0:
                    continue
                xslc = slice(1 + dx, 1 + dx + width)
                min_nb = np.minimum(min_nb, pad_d[zslc, yslc, xslc])
    return min_nb


def sholl_analysis(
    mask: np.ndarray | ImagePlus,
    *,
    origin: tuple[float, ...] | list[float] | None = None,
    r_min: float | None = None,
    r_max: float | None = None,
    r_step: float = 2.0,
    soma_radius: float = 0.0,
    spacing: tuple[float, ...] | list[float] | float | None = None,
) -> ShollResult:
    """Perform 2D or 3D concentric-shell Sholl arborization analysis."""
    fg, sp = _extract_array_and_spacing(mask, spacing, expected_ndim=None)
    ndim = fg.ndim
    step_val = _require_non_bool_float(r_step, "r_step", minimum=0.0, strict=True)
    soma_r = _require_non_bool_float(soma_radius, "soma_radius", minimum=0.0, strict=False)

    if origin is not None:
        if isinstance(origin, np.ndarray):
            orig_seq = origin.tolist()
        elif isinstance(origin, (tuple, list)):
            orig_seq = list(origin)
        else:
            raise ValueError(f"origin must be a {ndim}-element coordinate sequence; got {origin!r}")
        if len(orig_seq) != ndim:
            raise ValueError(f"origin must have {ndim} coordinates; got {len(orig_seq)}")
        origin_tup = tuple(
            _require_non_bool_float(v, f"origin[{idx}]") for idx, v in enumerate(orig_seq)
        )
    else:
        if 0 in fg.shape or not np.any(fg):
            origin_tup = tuple(0.5 * float(max(0, s - 1)) for s in fg.shape)
        elif np.all(fg):
            origin_tup = tuple(0.5 * float(s - 1) for s in fg.shape)
        else:
            edt = analysis3d.distance_transform_3d(fg, spacing=sp).astype(np.float64)
            max_edt = float(np.max(edt[fg]))
            if max_edt > 1.5 * min(sp):
                peaks = fg & (edt >= max_edt * (1.0 - 1e-6))
                coords = np.argwhere(peaks)
            else:
                coords = np.argwhere(fg)
            origin_tup = tuple(float(np.mean(coords[:, d])) for d in range(ndim))

    if 0 in fg.shape or not np.any(fg):
        return ShollResult(
            radii=np.zeros(0, dtype=np.float64),
            intersections=np.zeros(0, dtype=np.int64),
            area_normalized=np.zeros(0, dtype=np.float64),
            critical_radius=0.0,
            max_intersections=0,
            mean_intersections=0.0,
            enclosing_radius=0.0,
            ramification_index=0.0,
            sholl_decay=0.0,
            regression_r2=0.0,
            origin=origin_tup,
        )

    if ndim == 2:
        h, w = fg.shape
        sy, sx = sp
        oy, ox = origin_tup
        dy_grid = (np.arange(h, dtype=np.float64)[:, None] - oy) * sy
        dx_grid = (np.arange(w, dtype=np.float64)[None, :] - ox) * sx
        dist_map = np.sqrt(dy_grid * dy_grid + dx_grid * dx_grid)
        min_nb = _min_fg_neighbor_dist_2d(fg, dist_map)
        shell_factor = math.pi
    else:
        depth, height, width = fg.shape
        sz, sy, sx = sp
        oz, oy, ox = origin_tup
        dz_grid = (np.arange(depth, dtype=np.float64)[:, None, None] - oz) * sz
        dy_grid = (np.arange(height, dtype=np.float64)[None, :, None] - oy) * sy
        dx_grid = (np.arange(width, dtype=np.float64)[None, None, :] - ox) * sx
        dist_map = np.sqrt(dz_grid * dz_grid + dy_grid * dy_grid + dx_grid * dx_grid)
        min_nb = _min_fg_neighbor_dist_3d(fg, dist_map)
        shell_factor = 4.0 * math.pi

    if r_min is None:
        r_start = (soma_r + step_val) if soma_r > 0.0 else step_val
    else:
        r_start = _require_non_bool_float(r_min, "r_min", minimum=0.0, strict=False)
        if soma_r > 0.0 and r_start < soma_r:
            r_start = soma_r

    if r_max is None:
        r_end = float(np.max(dist_map[fg]))
    else:
        r_end = _require_non_bool_float(r_max, "r_max", minimum=0.0, strict=False)

    if r_end < r_start:
        radii = np.zeros(0, dtype=np.float64)
    else:
        radii = np.arange(r_start, r_end + 1e-9 * step_val, step_val, dtype=np.float64)

    n_radii = len(radii)
    if n_radii == 0:
        return ShollResult(
            radii=radii,
            intersections=np.zeros(0, dtype=np.int64),
            area_normalized=np.zeros(0, dtype=np.float64),
            critical_radius=0.0,
            max_intersections=0,
            mean_intersections=0.0,
            enclosing_radius=0.0,
            ramification_index=0.0,
            sholl_decay=0.0,
            regression_r2=0.0,
            origin=origin_tup,
        )

    intersections = np.zeros(n_radii, dtype=np.int64)
    for idx in range(n_radii):
        r = float(radii[idx])
        if r <= 0.0:
            continue
        crossing = fg & (dist_map >= r) & (min_nb < r)
        if np.any(crossing):
            _, count = analysis3d.label_objects_3d(crossing, connectivity=26)
            intersections[idx] = int(count)

    area_denom = shell_factor * (radii * radii)
    area_norm = np.where(area_denom > 0.0, intersections.astype(np.float64) / area_denom, 0.0)

    max_idx = int(np.argmax(intersections))
    max_int = int(intersections[max_idx])
    crit_r = float(radii[max_idx]) if max_int > 0 else 0.0
    mean_int = float(np.mean(intersections))
    pos_mask = intersections > 0
    enclosing_r = float(np.max(radii[pos_mask])) if np.any(pos_mask) else 0.0

    if max_int > 0 and np.any(pos_mask):
        first_pos_idx = int(np.argmax(pos_mask))
        first_count = int(intersections[first_pos_idx])
        ram_index = float(max_int) / float(first_count) if first_count > 0 else 0.0
    else:
        ram_index = 0.0

    decay_mask = (radii >= crit_r) & (area_norm > 0.0) & (radii > 0.0)
    if int(np.sum(decay_mask)) < 2:
        decay_mask = (area_norm > 0.0) & (radii > 0.0)

    if int(np.sum(decay_mask)) >= 2:
        slope, _, r2 = _linear_fit_r2(radii[decay_mask], np.log(area_norm[decay_mask]))
        sholl_decay = float(-slope)
        reg_r2 = float(r2)
    else:
        sholl_decay = 0.0
        reg_r2 = 0.0

    return ShollResult(
        radii=radii,
        intersections=intersections,
        area_normalized=area_norm,
        critical_radius=crit_r,
        max_intersections=max_int,
        mean_intersections=mean_int,
        enclosing_radius=enclosing_r,
        ramification_index=ram_index,
        sholl_decay=sholl_decay,
        regression_r2=reg_r2,
        origin=origin_tup,
    )


def _box_count_at_scale(fg: np.ndarray, eps: int) -> int:
    """Count non-empty axis-aligned grid boxes of edge length `eps` covering `fg`."""
    pad_widths = tuple((0, (eps - (s % eps)) % eps) for s in fg.shape)
    padded = np.pad(fg, pad_widths, mode="constant", constant_values=False)
    if fg.ndim == 2:
        h_p, w_p = padded.shape
        blocks = padded.reshape(h_p // eps, eps, w_p // eps, eps)
        return int(np.sum(np.any(blocks, axis=(1, 3))))
    z_p, y_p, x_p = padded.shape
    blocks = padded.reshape(z_p // eps, eps, y_p // eps, eps, x_p // eps, eps)
    return int(np.sum(np.any(blocks, axis=(1, 3, 5))))


def _gliding_box_lacunarity(sat: np.ndarray, fg_shape: tuple[int, ...], eps: int) -> float:
    """Compute gliding-box lacunarity `Var(M)/Mean(M)^2 + 1` from summed-area table `sat`."""
    if len(fg_shape) == 2:
        h, w = fg_shape
        eh = min(eps, h)
        ew = min(eps, w)
        masses = (
            sat[eh:, ew:]
            - sat[:-eh, ew:]
            - sat[eh:, :-ew]
            + sat[:-eh, :-ew]
        ).astype(np.float64)
    else:
        depth, height, width = fg_shape
        ez = min(eps, depth)
        ey = min(eps, height)
        ex = min(eps, width)
        masses = (
            sat[ez:, ey:, ex:]
            - sat[:-ez, ey:, ex:]
            - sat[ez:, :-ey, ex:]
            - sat[ez:, ey:, :-ex]
            + sat[:-ez, :-ey, ex:]
            + sat[:-ez, ey:, :-ex]
            + sat[ez:, :-ey, :-ex]
            - sat[:-ez, :-ey, :-ex]
        ).astype(np.float64)

    mean_m = float(np.mean(masses))
    if mean_m <= 0.0:
        return 0.0
    var_m = float(np.var(masses))
    return float(var_m / (mean_m * mean_m) + 1.0)


def fractal_lacunarity(
    mask: np.ndarray | ImagePlus,
    *,
    box_sizes: Sequence[int] | np.ndarray | None = None,
    min_box: int = 2,
    max_box: int | None = None,
    num_scales: int = 8,
) -> FractalResult:
    """Compute 2D/3D box-counting fractal dimension and integral-image gliding-box lacunarity."""
    fg, _ = _extract_array_and_spacing(mask, None, expected_ndim=None)
    if 0 in fg.shape:
        raise ValueError(f"mask cannot have zero-sized dimensions; got shape {fg.shape}")

    min_dim = min(fg.shape)
    if box_sizes is not None:
        raw_seq = box_sizes.tolist() if isinstance(box_sizes, np.ndarray) else list(box_sizes)
        if len(raw_seq) == 0:
            raise ValueError("box_sizes must not be empty")
        sizes_list = sorted({_require_non_bool_int(b, "box_sizes", minimum=1): True for b in raw_seq})
        sizes = np.asarray(sizes_list, dtype=np.int64)
    else:
        min_b = _require_non_bool_int(min_box, "min_box", minimum=1)
        n_sc = _require_non_bool_int(num_scales, "num_scales", minimum=2)
        if max_box is None:
            max_b = max(min_b, min_dim // 2)
        else:
            max_b = _require_non_bool_int(max_box, "max_box", minimum=min_b)
        raw_scales = np.rint(np.geomspace(float(min_b), float(max_b), n_sc)).astype(np.int64)
        sizes = np.unique(np.maximum(1, raw_scales))

    n_scales = len(sizes)
    counts = np.zeros(n_scales, dtype=np.int64)
    lac = np.zeros(n_scales, dtype=np.float64)

    if not np.any(fg):
        return FractalResult(
            box_sizes=sizes,
            box_counts=counts,
            fractal_dimension=0.0,
            r_squared=0.0,
            lacunarity=lac,
            mean_lacunarity=0.0,
        )

    if fg.ndim == 2:
        h, w = fg.shape
        sat = np.zeros((h + 1, w + 1), dtype=np.int64)
        sat[1:, 1:] = np.cumsum(np.cumsum(fg.astype(np.int64), axis=0), axis=1)
    else:
        depth, height, width = fg.shape
        sat = np.zeros((depth + 1, height + 1, width + 1), dtype=np.int64)
        sat[1:, 1:, 1:] = np.cumsum(
            np.cumsum(np.cumsum(fg.astype(np.int64), axis=0), axis=1),
            axis=2,
        )

    for idx in range(n_scales):
        eps = int(sizes[idx])
        counts[idx] = _box_count_at_scale(fg, eps)
        lac[idx] = _gliding_box_lacunarity(sat, fg.shape, eps)

    valid = counts > 0
    if int(np.sum(valid)) >= 2:
        slope, _, r2 = _linear_fit_r2(
            np.log(sizes[valid].astype(np.float64)),
            np.log(counts[valid].astype(np.float64)),
        )
        df = float(-slope)
        r_sq = float(r2)
    else:
        df = 0.0
        r_sq = 0.0

    mean_lac = float(np.mean(lac)) if n_scales > 0 else 0.0
    return FractalResult(
        box_sizes=sizes,
        box_counts=counts,
        fractal_dimension=df,
        r_squared=r_sq,
        lacunarity=lac,
        mean_lacunarity=mean_lac,
    )
