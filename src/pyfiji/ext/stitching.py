"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D/3D grid & stage-coordinate stitching, mosaicing, and rigid/affine registration.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `TilePlacement` / `StitchResult`: placement coordinates (2D and 3D) and mosaic result containers.
  * `order_tiles_grid`: remap microscope acquisition sequences (`row_by_row`, `col_by_col`,
    `snake_rows`, `snake_cols` from any corner) into canonical 2D `grid[r][c]` layout.
  * `estimate_tile_offset`: two-stage overlap NCC + Hanning-windowed phase correlation
    with subpixel refinement for adjacent tile pairs.
  * `optimize_tile_positions`: global weighted graph-Laplacian least squares with fixed
    anchor reconciliation across loop closures.
  * `blend_tiles`: subpixel-resampled compositing for 2D, `(H, W, C)`, and `(C, H, W)`
    tiles with `"linear"`, `"cosine"`, `"max"`, and `"overwrite"` modes.
  * `stitch_grid`: end-to-end 2D and 3D Z-stack tile-grid stitching for NumPy arrays
    and `ImagePlus` tiles with calibration preservation.
  * `stitch_stage_positions`: arbitrary 2D `(y, x)` or 3D `(z, y, x)` physical stage-
    coordinate stitching with automatic overlap discovery, phase-correlation refinement,
    global least-squares optimization, and 2D/3D feathered blending.
  * `warp_affine_2d`, `estimate_rigid_transform`, `register_rigid_stack`: vectorized
    inverse-mapped 2D affine warping, coarse-to-fine rigid registration (angle + shift),
    and multi-frame/multi-channel `ImagePlus` rigid stack alignment.
"""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext._common import (
    copy_image_metadata as _copy_image_metadata,
    unpack_rgb_uint8 as _unpack_rgb_plane,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

__all__ = [
    "StitchResult",
    "TilePlacement",
    "blend_tiles",
    "estimate_rigid_transform",
    "estimate_tile_offset",
    "optimize_tile_positions",
    "order_tiles_grid",
    "register_rigid_stack",
    "stitch_grid",
    "stitch_stage_positions",
    "warp_affine_2d",
]

_VALID_BLENDS = ("linear", "cosine", "max", "overwrite")
_VALID_GRID_ORDERS = ("row_by_row", "col_by_col", "snake_rows", "snake_cols")
_VALID_GRID_STARTS = ("top_left", "top_right", "bottom_left", "bottom_right")


@dataclass
class TilePlacement:
    """Global 2D/3D placement for a tile at `(row, col)` in mosaic coordinates `(z, y, x)`."""

    row: int
    col: int
    y: float
    x: float
    confidence: float = 1.0
    z: float = 0.0


@dataclass
class StitchResult:
    """Result returned by `stitch_grid` containing the stitched image and placements."""

    image: Any
    placements: dict[tuple[int, int], TilePlacement]
    rms_residual: float


def _plane_luma(plane: np.ndarray, is_rgb: bool) -> np.ndarray:
    """Return a 2D `float64` luminance plane from a grayscale or packed RGB plane."""
    if not is_rgb:
        return np.asarray(plane, dtype=np.float64)
    rgb = _unpack_rgb_plane(plane).astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _detect_channel_layout(arr: np.ndarray) -> str:
    """Infer `'2D'`, `'HWC'`, or `'CHW'` layout for a 2D or 3D tile array."""
    if arr.ndim == 2:
        return "2D"
    if arr.ndim != 3:
        raise ValueError(f"Expected 2D or 3D tile array; got shape {arr.shape}")
    d0, _, d2 = arr.shape
    if d2 <= 4 and d0 > 4:
        return "HWC"
    if d0 <= 4 and d2 > 4:
        return "CHW"
    if d2 <= 4:
        return "HWC"
    if d0 <= 4:
        return "CHW"
    return "HWC"


def _to_luminance_2d(tile: Any) -> np.ndarray:
    """Convert an `ImagePlus` or 2D/3D array tile into a 2D `float64` luminance image."""
    if isinstance(tile, ImagePlus):
        is_rgb = tile.image_type == COLOR_RGB
        nC = tile.planes.shape[2]
        if is_rgb or nC == 1:
            return _plane_luma(tile.planes.plane(0, 0, 0), is_rgb=is_rgb)
        acc = np.asarray(tile.planes.plane(0, 0, 0), dtype=np.float64)
        for c in range(1, nC):
            acc = acc + np.asarray(tile.planes.plane(0, 0, c), dtype=np.float64)
        return acc / float(nC)

    arr = np.asarray(tile)
    layout = _detect_channel_layout(arr)
    if layout == "2D":
        return arr.astype(np.float64, copy=False)
    if layout == "HWC":
        f = arr.astype(np.float64, copy=False)
        if f.shape[2] == 3:
            return 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
        return np.mean(f, axis=2)
    f = arr.astype(np.float64, copy=False)
    if f.shape[0] == 3:
        return 0.299 * f[0] + 0.587 * f[1] + 0.114 * f[2]
    return np.mean(f, axis=0)


def _upsampled_idft_2d(
    spectrum: np.ndarray,
    center: tuple[float, float],
    upsample_factor: float,
    region_size: int,
) -> np.ndarray:
    """Evaluate the real part of 2D `ifft2(spectrum)` on a local upsampled grid."""
    half = region_size // 2
    offsets = np.arange(region_size, dtype=np.float64) - half
    data: np.ndarray = spectrum
    for axis_len, c_val in zip(spectrum.shape, center, strict=False):
        freqs = np.fft.fftfreq(axis_len)
        coords = float(c_val) + offsets / float(upsample_factor)
        kernel = np.exp(2j * np.pi * np.outer(coords, freqs))
        data = np.tensordot(data, kernel.T, axes=(0, 0))
    return np.real(data)


def _parabolic_peak_offset(grid: np.ndarray, py: int, px: int) -> tuple[float, float]:
    """Compute sub-grid parabolic offset `(oy, ox)` in `[-0.5, 0.5]` around `(py, px)`."""
    h, w = grid.shape
    c_val = float(grid[py, px])
    oy = 0.0
    ox = 0.0
    if 0 < py < h - 1:
        ym1 = float(grid[py - 1, px])
        yp1 = float(grid[py + 1, px])
        denom = 2.0 * (ym1 - 2.0 * c_val + yp1)
        if abs(denom) > 1e-12:
            oy = float(np.clip((ym1 - yp1) / denom, -0.5, 0.5))
    if 0 < px < w - 1:
        xm1 = float(grid[py, px - 1])
        xp1 = float(grid[py, px + 1])
        denom = 2.0 * (xm1 - 2.0 * c_val + xp1)
        if abs(denom) > 1e-12:
            ox = float(np.clip((xm1 - xp1) / denom, -0.5, 0.5))
    return oy, ox


def _estimate_tile_offset_2d_core(
    img_a: np.ndarray,
    img_b: np.ndarray,
    *,
    expected_shift: tuple[float, float],
    max_jit_y: int,
    max_jit_x: int,
    upsample_factor: int = 4,
    clamp_shift: int | None = None,
) -> tuple[float, float, float]:
    """Bounded 2D masked FFT NCC + Hanning-windowed phase correlation refinement."""
    ha, wa = img_a.shape
    hb, wb = img_b.shape
    exp_dy = float(expected_shift[0])
    exp_dx = float(expected_shift[1])
    if ha == 0 or wa == 0 or hb == 0 or wb == 0:
        return exp_dy, exp_dx, 0.0
    if not (bool(np.all(np.isfinite(img_a))) and bool(np.all(np.isfinite(img_b)))):
        return exp_dy, exp_dx, 0.0
    if float(np.ptp(img_a)) == 0.0 or float(np.ptp(img_b)) == 0.0:
        return exp_dy, exp_dx, 0.0
    if clamp_shift == 0:
        return exp_dy, exp_dx, 1.0

    s0_y = int(round(exp_dy))
    s0_x = int(round(exp_dx))

    ay0 = max(0, s0_y - max_jit_y)
    ay1 = min(ha, s0_y + hb + max_jit_y)
    ax0 = max(0, s0_x - max_jit_x)
    ax1 = min(wa, s0_x + wb + max_jit_x)

    by0 = max(0, -s0_y - max_jit_y)
    by1 = min(hb, ha - s0_y + max_jit_y)
    bx0 = max(0, -s0_x - max_jit_x)
    bx1 = min(wb, wa - s0_x + max_jit_x)

    if ay1 <= ay0 or ax1 <= ax0 or by1 <= by0 or bx1 <= bx0:
        return exp_dy, exp_dx, 0.0

    pa = img_a[ay0:ay1, ax0:ax1]
    pb = img_b[by0:by1, bx0:bx1]
    pa = pa - float(np.mean(pa))
    pb = pb - float(np.mean(pb))
    if float(np.ptp(pa)) == 0.0 or float(np.ptp(pb)) == 0.0:
        return exp_dy, exp_dx, 0.0
    base_dy = ay0 - by0
    base_dx = ax0 - bx0

    # Stage 1: Exact masked FFT normalized cross-correlation over jitter window.
    fh = 1 << int(math.ceil(math.log2(max(2, pa.shape[0] + pb.shape[0]))))
    fw = 1 << int(math.ceil(math.log2(max(2, pa.shape[1] + pb.shape[1]))))
    ma = np.ones_like(pa)
    mb = np.ones_like(pb)

    fa = np.fft.rfft2(pa, s=(fh, fw))
    fb = np.fft.rfft2(pb, s=(fh, fw))
    fa2 = np.fft.rfft2(pa * pa, s=(fh, fw))
    fb2 = np.fft.rfft2(pb * pb, s=(fh, fw))
    fma = np.fft.rfft2(ma, s=(fh, fw))
    fmb = np.fft.rfft2(mb, s=(fh, fw))

    sum_ab = np.fft.irfft2(fa * np.conj(fb), s=(fh, fw))
    sum_a = np.fft.irfft2(fa * np.conj(fmb), s=(fh, fw))
    sum_b = np.fft.irfft2(fma * np.conj(fb), s=(fh, fw))
    sum_a2 = np.fft.irfft2(fa2 * np.conj(fmb), s=(fh, fw))
    sum_b2 = np.fft.irfft2(fma * np.conj(fb2), s=(fh, fw))
    n_ov = np.fft.irfft2(fma * np.conj(fmb), s=(fh, fw))

    dy_offs = np.arange(-max_jit_y, max_jit_y + 1, dtype=np.intp)
    dx_offs = np.arange(-max_jit_x, max_jit_x + 1, dtype=np.intp)
    ry_arr = (s0_y - base_dy + dy_offs) % fh
    cx_arr = (s0_x - base_dx + dx_offs) % fw
    idx_grid = np.ix_(ry_arr, cx_arr)

    n_pix = n_ov[idx_grid]
    n_safe = np.maximum(n_pix, 1.0)
    sab = sum_ab[idx_grid]
    sa = sum_a[idx_grid]
    sb = sum_b[idx_grid]
    sa2 = sum_a2[idx_grid]
    sb2 = sum_b2[idx_grid]

    num = sab - (sa * sb) / n_safe
    va = np.maximum(sa2 - (sa * sa) / n_safe, 0.0)
    vb = np.maximum(sb2 - (sb * sb) / n_safe, 0.0)
    denom = np.sqrt(va * vb)
    var_floor = 1e-8 * max(float(np.var(pa)), 1e-12) * max(float(np.var(pb)), 1e-12)
    valid = (n_pix >= 16.0) & (denom > math.sqrt(var_floor) * n_safe)
    ncc = np.full_like(num, -1.0)
    np.divide(num, denom, out=ncc, where=valid)

    if not bool(np.any(valid)):
        return exp_dy, exp_dx, 0.0

    best_idx = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
    best_ncc = float(ncc[best_idx])
    if best_ncc < 0.0:
        return exp_dy, exp_dx, 0.0

    dy0 = s0_y + int(dy_offs[best_idx[0]])
    dx0 = s0_x + int(dx_offs[best_idx[1]])

    # Stage 2: Extract aligned overlap at (dy0, dx0), apply mean subtraction + Hanning
    # window, and refine sub-pixel offset via phase correlation.
    oy0 = max(0, dy0)
    oy1 = min(ha, dy0 + hb)
    ox0 = max(0, dx0)
    ox1 = min(wa, dx0 + wb)
    if oy1 - oy0 < 4 or ox1 - ox0 < 4:
        res_dy, res_dx = float(dy0), float(dx0)
        if clamp_shift is not None:
            lim = float(clamp_shift)
            res_dy = float(np.clip(res_dy, exp_dy - lim, exp_dy + lim))
            res_dx = float(np.clip(res_dx, exp_dx - lim, exp_dx + lim))
        return res_dy, res_dx, float(max(0.0, min(1.0, best_ncc)))

    oa = img_a[oy0:oy1, ox0:ox1]
    ob = img_b[oy0 - dy0 : oy1 - dy0, ox0 - dx0 : ox1 - dx0]

    oa_zm = oa - float(np.mean(oa))
    ob_zm = ob - float(np.mean(ob))
    if float(np.max(np.abs(oa_zm))) == 0.0 or float(np.max(np.abs(ob_zm))) == 0.0:
        return float(dy0), float(dx0), 0.0

    win = np.hanning(oa.shape[0])[:, None] * np.hanning(oa.shape[1])[None, :]
    fa_ov = np.fft.fft2(oa_zm * win)
    fb_ov = np.fft.fft2(ob_zm * win)
    cp = fa_ov * np.conj(fb_ov)
    mag = np.abs(cp)
    mag_max = float(np.max(mag))
    if mag_max == 0.0:
        res_dy, res_dx = float(dy0), float(dx0)
    else:
        ncp = cp / (mag + 1e-3 * mag_max)
        factor = max(2, int(upsample_factor))
        region = max(5, int(math.ceil(factor * 2.0)) | 1)
        local = _upsampled_idft_2d(ncp, (0.0, 0.0), float(factor), region)
        sy, sx = np.unravel_index(int(np.argmax(local)), local.shape)
        half = region // 2
        oy_par, ox_par = _parabolic_peak_offset(local, int(sy), int(sx))
        sub_y = float(np.clip((int(sy) - half + oy_par) / float(factor), -1.0, 1.0))
        sub_x = float(np.clip((int(sx) - half + ox_par) / float(factor), -1.0, 1.0))
        res_dy = float(dy0 + sub_y)
        res_dx = float(dx0 + sub_x)

    if clamp_shift is not None:
        lim = float(clamp_shift)
        res_dy = float(np.clip(res_dy, exp_dy - lim, exp_dy + lim))
        res_dx = float(np.clip(res_dx, exp_dx - lim, exp_dx + lim))

    return (
        res_dy,
        res_dx,
        float(max(0.0, min(1.0, best_ncc))),
    )


def estimate_tile_offset(
    tile_a: Any,
    tile_b: Any,
    *,
    expected_shift: tuple[float, float],
    overlap_fraction: float = 0.2,
    upsample_factor: int = 4,
) -> tuple[float, float, float]:
    """Estimate sub-pixel offset `(dy, dx, confidence)` from `tile_a` to `tile_b`.

    `tile_b` is located at `(pos_a.y + dy, pos_a.x + dx)` in mosaic coordinates.
    Extracts the expected overlap region around `expected_shift` with a generous search
    margin, locates the bounded normalized cross-correlation (NCC) peak within the
    jitter window, and refines to sub-pixel precision via Hanning-windowed,
    mean-subtracted phase cross-correlation with local upsampled DFT + parabolic fit.
    """
    if len(expected_shift) != 2:
        raise ValueError(f"expected_shift must be a 2-tuple (dy, dx); got {expected_shift!r}")
    if int(upsample_factor) < 1:
        raise ValueError(f"upsample_factor must be >= 1; got {upsample_factor!r}")

    img_a = _to_luminance_2d(tile_a)
    img_b = _to_luminance_2d(tile_b)
    exp_dy = float(expected_shift[0])
    exp_dx = float(expected_shift[1])
    if not (math.isfinite(exp_dy) and math.isfinite(exp_dx)):
        raise ValueError(f"expected_shift must be finite; got {expected_shift!r}")
    ha, wa = img_a.shape
    hb, wb = img_b.shape
    frac = max(0.05, min(0.5, float(overlap_fraction)))
    max_jit_y = max(12, int(round(max(0.15, 0.5 * frac) * min(ha, hb))))
    max_jit_x = max(12, int(round(max(0.15, 0.5 * frac) * min(wa, wb))))
    return _estimate_tile_offset_2d_core(
        img_a,
        img_b,
        expected_shift=(exp_dy, exp_dx),
        max_jit_y=max_jit_y,
        max_jit_x=max_jit_x,
        upsample_factor=upsample_factor,
    )


def optimize_tile_positions(
    grid_shape: tuple[int, int],
    pairwise_offsets: dict[tuple[tuple[int, int], tuple[int, int]], tuple[float, float, float]],
    *,
    anchor: tuple[int, int] = (0, 0),
) -> tuple[dict[tuple[int, int], TilePlacement], float]:
    """Solve global weighted least squares (`L @ pos = b`) fixing `anchor` at `(0.0, 0.0)`.

    Reconciles horizontal and vertical pairwise offsets `(dy, dx, confidence)` across
    loop closures and returns `(placements, rms_residual)`.
    """
    n_rows, n_cols = int(grid_shape[0]), int(grid_shape[1])
    if n_rows < 1 or n_cols < 1:
        raise ValueError(f"grid_shape dimensions must be >= 1; got {grid_shape!r}")
    ar, ac = int(anchor[0]), int(anchor[1])
    if not (0 <= ar < n_rows and 0 <= ac < n_cols):
        raise ValueError(f"anchor {anchor!r} out of bounds for grid_shape {grid_shape!r}")

    nodes = [(r, c) for r in range(n_rows) for c in range(n_cols)]
    node_idx = {rc: idx for idx, rc in enumerate(nodes)}
    n_nodes = len(nodes)
    anchor_i = node_idx[(ar, ac)]

    incident_confs: dict[tuple[int, int], list[float]] = {rc: [] for rc in nodes}
    lap = np.zeros((n_nodes, n_nodes), dtype=np.float64)
    rhs_y = np.zeros(n_nodes, dtype=np.float64)
    rhs_x = np.zeros(n_nodes, dtype=np.float64)

    for (u, v), (dy, dx, conf) in pairwise_offsets.items():
        if u not in node_idx or v not in node_idx:
            raise ValueError(f"Pairwise edge {(u, v)!r} references tile outside {grid_shape!r}")
        if u == v:
            continue
        iu = node_idx[u]
        iv = node_idx[v]
        c_val = float(max(0.0, conf))
        w = max(c_val, 1e-6)
        incident_confs[u].append(c_val)
        incident_confs[v].append(c_val)

        lap[iu, iu] += w
        lap[iv, iv] += w
        lap[iu, iv] -= w
        lap[iv, iu] -= w

        rhs_y[iu] -= w * float(dy)
        rhs_y[iv] += w * float(dy)
        rhs_x[iu] -= w * float(dx)
        rhs_x[iv] += w * float(dx)

    pos_y = np.zeros(n_nodes, dtype=np.float64)
    pos_x = np.zeros(n_nodes, dtype=np.float64)

    if n_nodes > 1 and pairwise_offsets:
        free_idx = [i for i in range(n_nodes) if i != anchor_i]
        lap_red = lap[np.ix_(free_idx, free_idx)]
        by_red = rhs_y[free_idx]
        bx_red = rhs_x[free_idx]
        rhs_mat = np.column_stack((by_red, bx_red))
        try:
            cond = float(np.linalg.cond(lap_red))
        except np.linalg.LinAlgError:
            cond = float("inf")
        if math.isfinite(cond) and cond < 1e10:
            sol = np.linalg.solve(lap_red, rhs_mat)
        else:
            sol, _, _, _ = np.linalg.lstsq(lap_red, rhs_mat, rcond=None)
        for k, idx in enumerate(free_idx):
            pos_y[idx] = float(sol[k, 0])
            pos_x[idx] = float(sol[k, 1])

    placements: dict[tuple[int, int], TilePlacement] = {}
    for idx, (r, c) in enumerate(nodes):
        confs = incident_confs[(r, c)]
        tile_conf = float(sum(confs) / len(confs)) if confs else 1.0
        placements[(r, c)] = TilePlacement(
            row=r,
            col=c,
            y=float(pos_y[idx]),
            x=float(pos_x[idx]),
            confidence=tile_conf,
        )

    if not pairwise_offsets:
        return placements, 0.0

    sq_sum = 0.0
    for (u, v), (dy, dx, _) in pairwise_offsets.items():
        pu = placements[u]
        pv = placements[v]
        ey = (pv.y - pu.y) - float(dy)
        ex = (pv.x - pu.x) - float(dx)
        sq_sum += ey * ey + ex * ex
    rms_residual = math.sqrt(sq_sum / float(len(pairwise_offsets)))
    return placements, float(rms_residual)


def _to_hwc(tile: Any, target_layout: str | None = None) -> tuple[np.ndarray, str]:
    """Convert a 2D, `(H, W, C)`, `(C, H, W)`, or `ImagePlus` tile to `(H, W, C)`."""
    if isinstance(tile, ImagePlus):
        is_rgb = tile.image_type == COLOR_RGB
        nC = tile.planes.shape[2]
        if is_rgb:
            rgb = _unpack_rgb_plane(tile.planes.plane(0, 0, 0))
            return rgb, "HWC"
        if nC == 1:
            p = np.asarray(tile.planes.plane(0, 0, 0))
            return p[:, :, None], "2D"
        ch = np.stack([np.asarray(tile.planes.plane(0, 0, c)) for c in range(nC)], axis=-1)
        return ch, "CHW"

    arr = np.asarray(tile)
    layout = target_layout if target_layout is not None else _detect_channel_layout(arr)
    if layout == "2D":
        return arr[:, :, None], "2D"
    if layout == "HWC":
        return arr, "HWC"
    if layout == "CHW":
        return np.moveaxis(arr, 0, -1), "CHW"
    raise ValueError(f"Unsupported channel layout {layout!r}")


def _from_hwc(arr_hwc: np.ndarray, layout: str) -> np.ndarray:
    """Convert `(H, W, C)` array back to `'2D'`, `'HWC'`, or `'CHW'`."""
    if layout == "2D":
        return arr_hwc[:, :, 0]
    if layout == "HWC":
        return arr_hwc
    if layout == "CHW":
        return np.moveaxis(arr_hwc, -1, 0)
    raise ValueError(f"Unsupported channel layout {layout!r}")


def _cast_like_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast float64 array back to `dtype` with integer rounding and clipping."""
    dt = np.dtype(dtype)
    if dt == np.bool_:
        return arr >= 0.5
    if np.issubdtype(dt, np.integer):
        info = np.iinfo(dt)
        return np.clip(np.rint(arr), info.min, info.max).astype(dt)
    return arr.astype(dt)


def _normalize_tiles_and_positions(
    tiles: Any,
    positions: Any,
) -> list[tuple[np.ndarray, str, float, float]]:
    """Pair tiles and positions from dict, 2D-grid+dict, or aligned sequences."""
    items: list[tuple[Any, Any]] = []
    if isinstance(positions, Mapping):
        if isinstance(tiles, Mapping):
            for key, pos in positions.items():
                if key not in tiles:
                    raise KeyError(f"Tile key {key!r} missing from tiles")
                items.append((tiles[key], pos))
        elif isinstance(tiles, Sequence) and not isinstance(tiles, (str, bytes)):
            for key, pos in positions.items():
                if not (isinstance(key, tuple) and len(key) == 2):
                    raise TypeError("Sequence tiles with dict positions requires (row, col) keys")
                r, c = int(key[0]), int(key[1])
                items.append((tiles[r][c], pos))
        else:
            raise TypeError(f"Unsupported tiles container {type(tiles).__name__}")
    else:
        tile_seq = list(tiles)
        pos_seq = list(positions)
        if len(tile_seq) != len(pos_seq):
            raise ValueError(
                f"tiles length ({len(tile_seq)}) != positions length ({len(pos_seq)})"
            )
        items = list(zip(tile_seq, pos_seq, strict=False))

    if not items:
        raise ValueError("Cannot blend an empty collection of tiles")

    first_raw = items[0][0]
    first_layout = None
    if not isinstance(first_raw, ImagePlus):
        first_layout = _detect_channel_layout(np.asarray(first_raw))

    normalized: list[tuple[np.ndarray, str, float, float]] = []
    for raw_tile, pos in items:
        hwc, layout = _to_hwc(raw_tile, target_layout=first_layout)
        if isinstance(pos, TilePlacement):
            py, px = float(pos.y), float(pos.x)
        else:
            py, px = float(pos[0]), float(pos[1])
        if not (math.isfinite(py) and math.isfinite(px)):
            raise ValueError(f"Tile positions must be finite; got {(py, px)!r}")
        normalized.append((hwc, layout, py, px))
    return normalized


def _sample_tile_bilinear_hwc(
    tile_f: np.ndarray,
    ty: np.ndarray,
    tx: np.ndarray,
) -> np.ndarray:
    """Bilinearly sample `(H, W, C)` tile at continuous 1D grid vectors `ty` and `tx`."""
    h, w, _ = tile_f.shape
    ty_c = np.clip(ty, 0.0, float(h - 1))
    tx_c = np.clip(tx, 0.0, float(w - 1))

    y0 = np.floor(ty_c).astype(np.intp)
    x0 = np.floor(tx_c).astype(np.intp)
    fy = (ty_c - y0)[:, None, None]
    fx = (tx_c - x0)[None, :, None]
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)

    v00 = tile_f[y0[:, None], x0[None, :], :]
    v01 = tile_f[y0[:, None], x1[None, :], :]
    v10 = tile_f[y1[:, None], x0[None, :], :]
    v11 = tile_f[y1[:, None], x1[None, :], :]

    with np.errstate(invalid="ignore", over="ignore"):
        return (
            (1.0 - fy) * (1.0 - fx) * v00
            + (1.0 - fy) * fx * v01
            + fy * (1.0 - fx) * v10
            + fy * fx * v11
        )


def blend_tiles(
    tiles: Any,
    positions: Any,
    *,
    blend: str = "linear",
    fill_value: float = 0.0,
) -> np.ndarray:
    """Composite 2D, `(H, W, C)`, or `(C, H, W)` tiles into a unified mosaic canvas.

    Supports `"linear"` (pyramid distance-from-border feathering), `"cosine"` (Hann
    feathering), `"max"`, and `"overwrite"` blending modes with sub-pixel bilinear
    resampling whenever a tile's placement is fractional.
    """
    if blend not in _VALID_BLENDS:
        raise ValueError(f"blend must be one of {_VALID_BLENDS}; got {blend!r}")

    entries = _normalize_tiles_and_positions(tiles, positions)
    out_layout = entries[0][1]
    out_dtype = np.result_type(*[hwc.dtype for hwc, _, _, _ in entries])
    for hwc, _, _, _ in entries:
        if hwc.ndim != 3:
            raise ValueError("All tiles must have a compatible 2D/3D channel structure")
    n_channels = entries[0][0].shape[2]
    for hwc, _, _, _ in entries:
        if hwc.shape[2] != n_channels:
            raise ValueError("All tiles must have the same number of channels")
    if not math.isfinite(float(fill_value)) and (
        np.issubdtype(out_dtype, np.integer) or out_dtype == np.bool_
    ):
        raise ValueError(f"fill_value must be finite for dtype {out_dtype}; got {fill_value!r}")

    min_y = min(py for _, _, py, _ in entries)
    min_x = min(px for _, _, _, px in entries)

    rel_entries: list[tuple[np.ndarray, float, float]] = []
    max_y = 0
    max_x = 0
    for hwc, _, py, px in entries:
        cy = py - min_y
        cx = px - min_x
        h, w, _ = hwc.shape
        max_y = max(max_y, int(math.floor(cy + float(h - 1))) + 1)
        max_x = max(max_x, int(math.floor(cx + float(w - 1))) + 1)
        rel_entries.append((hwc, cy, cx))

    canvas_h = max(1, max_y)
    canvas_w = max(1, max_x)

    if blend in ("linear", "cosine"):
        acc = np.zeros((canvas_h, canvas_w, n_channels), dtype=np.float64)
        wsum = np.zeros((canvas_h, canvas_w, 1), dtype=np.float64)
    elif blend == "max":
        acc = np.full((canvas_h, canvas_w, n_channels), -np.inf, dtype=np.float64)
        covered = np.zeros((canvas_h, canvas_w), dtype=bool)
    else:  # "overwrite"
        acc = np.full((canvas_h, canvas_w, n_channels), float(fill_value), dtype=np.float64)

    eps = 1e-9
    for hwc, cy, cx in rel_entries:
        h, w, _ = hwc.shape
        if blend in ("linear", "cosine"):
            y_start = max(0, int(math.ceil(cy - 0.5 - eps)))
            y_end = min(canvas_h, int(math.floor(cy + float(h - 1) + 0.5 + eps)) + 1)
            x_start = max(0, int(math.ceil(cx - 0.5 - eps)))
            x_end = min(canvas_w, int(math.floor(cx + float(w - 1) + 0.5 + eps)) + 1)
        else:
            y_start = max(0, int(math.ceil(cy - eps)))
            y_end = min(canvas_h, int(math.floor(cy + float(h - 1) + eps)) + 1)
            x_start = max(0, int(math.ceil(cx - eps)))
            x_end = min(canvas_w, int(math.floor(cx + float(w - 1) + eps)) + 1)

        if y_end <= y_start or x_end <= x_start:
            continue

        ty = np.arange(y_start, y_end, dtype=np.float64) - cy
        tx = np.arange(x_start, x_end, dtype=np.float64) - cx
        tile_f = hwc.astype(np.float64, copy=False)

        is_exact_int = (
            abs(cy - round(cy)) < 1e-9
            and abs(cx - round(cx)) < 1e-9
            and y_start >= int(round(cy))
            and x_start >= int(round(cx))
            and y_end <= int(round(cy)) + h
            and x_end <= int(round(cx)) + w
        )
        if is_exact_int:
            iy0 = y_start - int(round(cy))
            iy1 = y_end - int(round(cy))
            ix0 = x_start - int(round(cx))
            ix1 = x_end - int(round(cx))
            sampled = tile_f[iy0:iy1, ix0:ix1, :]
        else:
            sampled = _sample_tile_bilinear_hwc(tile_f, ty, tx)

        if blend in ("linear", "cosine"):
            in_core_y = (ty >= -eps) & (ty <= float(h - 1) + eps)
            in_core_x = (tx >= -eps) & (tx <= float(w - 1) + eps)
            in_core = in_core_y[:, None] & in_core_x[None, :]
            if blend == "linear":
                dy_edge = np.minimum(ty + 0.5, (float(h) - 0.5) - ty)
                dx_edge = np.minimum(tx + 0.5, (float(w) - 0.5) - tx)
                weights = np.minimum(dy_edge[:, None], dx_edge[None, :])
            else:
                u = np.clip((ty + 0.5) / float(h), 0.0, 1.0)
                v = np.clip((tx + 0.5) / float(w), 0.0, 1.0)
                wy = np.sin(np.pi * u) ** 2
                wx = np.sin(np.pi * v) ** 2
                weights = wy[:, None] * wx[None, :]
            weights = np.where(in_core, np.maximum(weights, 1e-3), 1e-6)
            w_b = weights[:, :, None]
            acc[y_start:y_end, x_start:x_end, :] += sampled * w_b
            wsum[y_start:y_end, x_start:x_end, :] += w_b
        elif blend == "max":
            acc[y_start:y_end, x_start:x_end, :] = np.maximum(
                acc[y_start:y_end, x_start:x_end, :], sampled
            )
            covered[y_start:y_end, x_start:x_end] = True
        else:  # "overwrite"
            acc[y_start:y_end, x_start:x_end, :] = sampled

    if blend in ("linear", "cosine"):
        has_w = wsum > 0.0
        out = np.full_like(acc, float(fill_value))
        np.divide(acc, wsum, out=out, where=has_w)
    elif blend == "max":
        out = np.where(covered[:, :, None], acc, float(fill_value))
    else:
        out = acc

    result_hwc = _cast_like_dtype(out, out_dtype)
    return _from_hwc(result_hwc, out_layout)





def _wrap_stitched_imageplus(blended: np.ndarray, template: ImagePlus) -> ImagePlus:
    """Wrap a blended array back into an `ImagePlus` matching `template`'s type and calibration."""
    if template.image_type == COLOR_RGB:
        packed = color_processor.pack_rgb(blended)
        planes = ArrayPlanes(packed)
    elif blended.ndim == 2:
        planes = ArrayPlanes(blended)
    elif blended.ndim == 3:
        # `(C, H, W)` -> canonical `(1, 1, C, H, W)`
        planes = ArrayPlanes(blended[None, None, :, :, :])
    else:
        raise ValueError(f"Unexpected blended shape {blended.shape}")

    title = f"Stitched_{template.title}" if template.title else "Stitched"
    out_imp = ImagePlus(title, planes, image_type=template.image_type)
    _copy_image_metadata(template, out_imp)
    return out_imp


def _is_zstack_tile(tile: Any) -> bool:
    """Return True if `tile` represents a 3D `(Z, H, W)` volume or Z-stack `ImagePlus`."""
    if isinstance(tile, ImagePlus):
        return int(tile.planes.shape[1]) > 1
    arr = np.asarray(tile)
    if arr.ndim != 3:
        return False
    d0, d1, d2 = arr.shape
    if d2 <= 4 and d0 > 4:
        return False
    if d0 <= 4 and d2 <= 4 and d0 == d1 and d2 != d0:
        return False
    return True


def _extract_zstack_volume_luma(tile: Any) -> np.ndarray:
    """Extract a 3D `(Z, H, W)` `float64` luminance volume from a 3D tile or `ImagePlus`."""
    if isinstance(tile, ImagePlus):
        n_z = int(tile.planes.shape[1])
        n_c = int(tile.planes.shape[2])
        is_rgb = tile.image_type == COLOR_RGB
        planes: list[np.ndarray] = []
        for z in range(n_z):
            if is_rgb or n_c == 1:
                planes.append(_plane_luma(tile.planes.plane(0, z, 0), is_rgb=is_rgb))
            else:
                acc = np.asarray(tile.planes.plane(0, z, 0), dtype=np.float64)
                for c in range(1, n_c):
                    acc = acc + np.asarray(tile.planes.plane(0, z, c), dtype=np.float64)
                planes.append(acc / float(n_c))
        if not planes:
            return np.zeros((0, tile.planes.shape[3], tile.planes.shape[4]), dtype=np.float64)
        return np.stack(planes, axis=0)

    arr = np.asarray(tile)
    if arr.ndim != 3:
        raise ValueError(f"Expected 3D (Z, H, W) volume tile; got shape {arr.shape}")
    return np.ascontiguousarray(arr, dtype=np.float64)


def _zstack_projection_2d(tile: Any) -> np.ndarray:
    """Compute a translation-equivariant 2D XY projection `(0.5 * max + 0.5 * mean)` of a 3D tile."""
    vol = _extract_zstack_volume_luma(tile)
    if vol.shape[0] == 0:
        return np.zeros((vol.shape[1], vol.shape[2]), dtype=np.float64)
    if not bool(np.all(np.isfinite(vol))):
        return np.full((vol.shape[1], vol.shape[2]), np.nan, dtype=np.float64)
    return 0.5 * np.max(vol, axis=0) + 0.5 * np.mean(vol, axis=0)


def _extract_z_plane(tile: Any, z: int) -> np.ndarray:
    """Extract 2D (or HWC/CHW) slice `z` from a 3D tile or Z-stack `ImagePlus`."""
    if isinstance(tile, ImagePlus):
        is_rgb = tile.image_type == COLOR_RGB
        n_c = int(tile.planes.shape[2])
        if is_rgb:
            return _unpack_rgb_plane(tile.planes.plane(0, z, 0))
        if n_c == 1:
            return np.asarray(tile.planes.plane(0, z, 0))
        return np.stack([np.asarray(tile.planes.plane(0, z, c)) for c in range(n_c)], axis=0)
    arr = np.asarray(tile)
    return arr[z]


def _wrap_stitched_zstack_imageplus(
    blended_planes: list[np.ndarray],
    template: ImagePlus,
) -> ImagePlus:
    """Wrap per-Z blended planes into a Z-stack `ImagePlus` preserving calibration and LUTs."""
    n_z = len(blended_planes)
    if template.image_type == COLOR_RGB:
        packed_slices = [color_processor.pack_rgb(p) for p in blended_planes]
        stack_5d = np.stack(packed_slices, axis=0)[None, :, None, :, :]
        planes = ArrayPlanes(stack_5d)
    else:
        first = blended_planes[0]
        if first.ndim == 2:
            stack_5d = np.stack(blended_planes, axis=0)[None, :, None, :, :]
        elif first.ndim == 3:
            # Each slice is `(C, H, W)` -> `(1, nZ, C, H, W)`
            stack_5d = np.stack(blended_planes, axis=0)[None, :, :, :, :]
        else:
            raise ValueError(f"Unexpected blended Z-plane shape {first.shape}")
        planes = ArrayPlanes(stack_5d)

    title = f"Stitched_{template.title}" if template.title else "Stitched"
    out_imp = ImagePlus(title, planes, image_type=template.image_type)
    _copy_image_metadata(template, out_imp)
    if out_imp.slice_labels is not None and len(out_imp.slice_labels) != n_z * out_imp.planes.shape[2]:
        out_imp.slice_labels = None
    return out_imp


def order_tiles_grid(
    tiles: Sequence[Any],
    rows: int,
    cols: int,
    *,
    order: str = "row_by_row",
    start: str = "top_left",
) -> list[list[Any]]:
    """Arrange a flat sequence of microscope tiles into a canonical 2D `grid[r][c]` layout.

    Maps acquisition orderings (raster or serpentine/meander, row-major or column-major,
    starting from any of the four corners) into a `rows x cols` list-of-lists ordered
    top-to-bottom (`row = 0 .. rows - 1`) and left-to-right (`col = 0 .. cols - 1`)
    ready to pass directly into :func:`stitch_grid`.

    Parameters
    ----------
    tiles:
        Flat sequence of `rows * cols` tile arrays or `ImagePlus` objects in acquisition order.
    rows:
        Number of grid rows (`>= 1`).
    cols:
        Number of grid columns (`>= 1`).
    order:
        Acquisition pattern: `"row_by_row"`, `"col_by_col"`, `"snake_rows"`, or `"snake_cols"`.
    start:
        Starting corner: `"top_left"`, `"top_right"`, `"bottom_left"`, or `"bottom_right"`.

    Returns
    -------
    grid:
        2D list `grid[r][c]` of shape `rows x cols`.
    """
    if isinstance(rows, (bool, np.bool_)) or not isinstance(rows, (int, np.integer)):
        raise ValueError(f"rows must be an integer >= 1; got {rows!r}")
    if isinstance(cols, (bool, np.bool_)) or not isinstance(cols, (int, np.integer)):
        raise ValueError(f"cols must be an integer >= 1; got {cols!r}")
    n_rows = int(rows)
    n_cols = int(cols)
    if n_rows < 1 or n_cols < 1:
        raise ValueError(f"rows and cols must be >= 1; got ({rows!r}, {cols!r})")
    if order not in _VALID_GRID_ORDERS:
        raise ValueError(f"order must be one of {_VALID_GRID_ORDERS}; got {order!r}")
    if start not in _VALID_GRID_STARTS:
        raise ValueError(f"start must be one of {_VALID_GRID_STARTS}; got {start!r}")
    if isinstance(tiles, (str, bytes, bytearray)):
        raise ValueError("tiles must be a sequence of tile objects, not str/bytes")

    tile_list = list(tiles)
    expected = n_rows * n_cols
    if len(tile_list) != expected:
        raise ValueError(
            f"Expected {expected} tiles for a {n_rows}x{n_cols} grid; got {len(tile_list)}"
        )

    r_seq = list(range(n_rows)) if start.startswith("top_") else list(range(n_rows - 1, -1, -1))
    c_seq = list(range(n_cols)) if start.endswith("_left") else list(range(n_cols - 1, -1, -1))

    coords: list[tuple[int, int]] = []
    if order == "row_by_row":
        for r in r_seq:
            for c in c_seq:
                coords.append((r, c))
    elif order == "snake_rows":
        for step_r, r in enumerate(r_seq):
            cols_row = c_seq if step_r % 2 == 0 else list(reversed(c_seq))
            for c in cols_row:
                coords.append((r, c))
    elif order == "col_by_col":
        for c in c_seq:
            for r in r_seq:
                coords.append((r, c))
    else:  # "snake_cols"
        for step_c, c in enumerate(c_seq):
            rows_col = r_seq if step_c % 2 == 0 else list(reversed(r_seq))
            for r in rows_col:
                coords.append((r, c))

    grid: list[list[Any]] = [[None] * n_cols for _ in range(n_rows)]
    for tile, (r, c) in zip(tile_list, coords, strict=True):
        grid[r][c] = tile
    return grid


def stitch_grid(
    tile_grid: Sequence[Sequence[Any]],
    *,
    overlap: float = 0.15,
    compute_overlap: bool = True,
    blend: str = "linear",
    upsample_factor: int = 4,
) -> StitchResult:
    """Stitch a 2D grid `tile_grid[r][c]` of 2D or 3D `(Z, H, W)` NumPy arrays or `ImagePlus` tiles.

    When `compute_overlap=True`, estimates adjacent horizontal `(r, c) -> (r, c + 1)`
    and vertical `(r, c) -> (r + 1, c)` offsets (using a 2D Z-projection for 3D Z-stacks),
    solves global weighted least squares across all loop closures, blends every plane
    consistently, and returns a `StitchResult`. When input tiles are `ImagePlus`, returns
    an `ImagePlus` preserving calibration and LUTs.
    """
    n_rows = len(tile_grid)
    if n_rows < 1:
        raise ValueError("tile_grid must have at least one row")
    n_cols = len(tile_grid[0])
    if n_cols < 1:
        raise ValueError("tile_grid must have at least one column")
    for r, row in enumerate(tile_grid):
        if len(row) != n_cols:
            raise ValueError(f"Row {r} has length {len(row)}; expected {n_cols}")

    if not (0.0 <= float(overlap) < 1.0):
        raise ValueError(f"overlap must be in [0, 1); got {overlap!r}")

    first_tile = tile_grid[0][0]
    is_imp = isinstance(first_tile, ImagePlus)
    is_zstack = _is_zstack_tile(first_tile)

    if is_zstack:
        n_z = (
            int(first_tile.planes.shape[1])
            if isinstance(first_tile, ImagePlus)
            else int(np.asarray(first_tile).shape[0])
        )
        proj_grid: list[list[np.ndarray]] = []
        for r in range(n_rows):
            proj_row: list[np.ndarray] = []
            for c in range(n_cols):
                t_obj = tile_grid[r][c]
                if isinstance(t_obj, ImagePlus):
                    tz = int(t_obj.planes.shape[1])
                else:
                    t_arr = np.asarray(t_obj)
                    if t_arr.ndim != 3:
                        raise ValueError(
                            f"All tiles in a 3D stitch_grid must be 3D (Z, H, W); "
                            f"tile ({r}, {c}) has shape {t_arr.shape}"
                        )
                    tz = int(t_arr.shape[0])
                if tz != n_z:
                    raise ValueError(
                        f"All 3D tiles must share the same Z depth; tile ({r}, {c}) has Z={tz}, expected {n_z}"
                    )
                proj_row.append(_zstack_projection_2d(t_obj))
            proj_grid.append(proj_row)
        tile_h, tile_w = proj_grid[0][0].shape
    else:
        first_luma = _to_luminance_2d(first_tile)
        tile_h, tile_w = first_luma.shape

    nom_dx = float(tile_w) * (1.0 - float(overlap))
    nom_dy = float(tile_h) * (1.0 - float(overlap))

    if compute_overlap:
        pairwise: dict[tuple[tuple[int, int], tuple[int, int]], tuple[float, float, float]] = {}
        for r in range(n_rows):
            for c in range(n_cols):
                src_a = proj_grid[r][c] if is_zstack else tile_grid[r][c]
                if c + 1 < n_cols:
                    src_b = proj_grid[r][c + 1] if is_zstack else tile_grid[r][c + 1]
                    pairwise[((r, c), (r, c + 1))] = estimate_tile_offset(
                        src_a,
                        src_b,
                        expected_shift=(0.0, nom_dx),
                        overlap_fraction=max(0.05, float(overlap)),
                        upsample_factor=upsample_factor,
                    )
                if r + 1 < n_rows:
                    src_b = proj_grid[r + 1][c] if is_zstack else tile_grid[r + 1][c]
                    pairwise[((r, c), (r + 1, c))] = estimate_tile_offset(
                        src_a,
                        src_b,
                        expected_shift=(nom_dy, 0.0),
                        overlap_fraction=max(0.05, float(overlap)),
                        upsample_factor=upsample_factor,
                    )
        placements, rms_residual = optimize_tile_positions(
            (n_rows, n_cols), pairwise, anchor=(0, 0)
        )
    else:
        placements = {
            (r, c): TilePlacement(
                row=r,
                col=c,
                y=float(r) * nom_dy,
                x=float(c) * nom_dx,
                confidence=1.0,
            )
            for r in range(n_rows)
            for c in range(n_cols)
        }
        rms_residual = 0.0

    if is_zstack:
        if n_z == 0:
            empty_3d = np.zeros((0, tile_h, tile_w), dtype=np.asarray(first_tile).dtype if not is_imp else np.dtype(first_tile.planes.dtype))
            result_img_3d: Any = (
                ImagePlus(
                    f"Stitched_{first_tile.title}" if first_tile.title else "Stitched",
                    ArrayPlanes(empty_3d),
                    image_type=first_tile.image_type,
                )
                if is_imp
                else empty_3d
            )
            return StitchResult(image=result_img_3d, placements=placements, rms_residual=rms_residual)

        blended_planes: list[np.ndarray] = []
        for z in range(n_z):
            plane_map = {
                (r, c): _extract_z_plane(tile_grid[r][c], z)
                for r in range(n_rows)
                for c in range(n_cols)
            }
            blended_planes.append(blend_tiles(plane_map, placements, blend=blend))

        result_img: Any
        if is_imp:
            result_img = _wrap_stitched_zstack_imageplus(blended_planes, first_tile)
        else:
            result_img = np.stack(blended_planes, axis=0)
        return StitchResult(image=result_img, placements=placements, rms_residual=rms_residual)

    tile_map = {(r, c): tile_grid[r][c] for r in range(n_rows) for c in range(n_cols)}
    blended = blend_tiles(tile_map, placements, blend=blend)
    result_img_2d: Any = _wrap_stitched_imageplus(blended, first_tile) if is_imp else blended
    return StitchResult(image=result_img_2d, placements=placements, rms_residual=rms_residual)


def _validate_pixel_size(
    pixel_size: Any,
    ndim: int,
) -> tuple[float, ...]:
    """Validate scalar or `ndim`-tuple positive finite `pixel_size`."""
    if isinstance(pixel_size, (bool, np.bool_)):
        raise ValueError(f"pixel_size cannot be bool; got {pixel_size!r}")
    if isinstance(pixel_size, (int, float, np.number)):
        val = float(pixel_size)
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"pixel_size must be finite and > 0; got {pixel_size!r}")
        return (val,) * ndim
    if (
        isinstance(pixel_size, Sequence)
        and not isinstance(pixel_size, (str, bytes))
        and len(pixel_size) == ndim
    ):
        out: list[float] = []
        for entry in pixel_size:
            if isinstance(entry, (bool, np.bool_)):
                raise ValueError(f"pixel_size entries cannot be bool; got {pixel_size!r}")
            val = float(entry)
            if not math.isfinite(val) or val <= 0.0:
                raise ValueError(f"pixel_size entries must be finite and > 0; got {pixel_size!r}")
            out.append(val)
        return tuple(out)
    raise ValueError(
        f"pixel_size must be a positive float or {ndim}-tuple matching position dimensionality; "
        f"got {pixel_size!r}"
    )


def _upsampled_idft_nd(
    spectrum: np.ndarray,
    center: tuple[float, ...],
    upsample_factor: float,
    region_sizes: tuple[int, ...],
) -> np.ndarray:
    """Evaluate the real part of N-D `ifftn(spectrum)` on a local upsampled grid."""
    data: np.ndarray = spectrum
    for axis_len, c_val, region in zip(spectrum.shape, center, region_sizes, strict=True):
        half = region // 2
        offsets = np.arange(region, dtype=np.float64) - half
        freqs = np.fft.fftfreq(axis_len)
        coords = float(c_val) + offsets / float(upsample_factor)
        kernel = np.exp(2j * np.pi * np.outer(coords, freqs))
        data = np.tensordot(data, kernel.T, axes=(0, 0))
    return np.real(data)


def _parabolic_peak_offset_1d(vals: np.ndarray, idx: int) -> float:
    """1D parabolic sub-grid peak offset in `[-0.5, 0.5]` around `idx`."""
    n = int(vals.shape[0])
    if 0 < idx < n - 1:
        vm1 = float(vals[idx - 1])
        v0 = float(vals[idx])
        vp1 = float(vals[idx + 1])
        denom = 2.0 * (vm1 - 2.0 * v0 + vp1)
        if abs(denom) > 1e-12:
            return float(np.clip((vm1 - vp1) / denom, -0.5, 0.5))
    return 0.0


def _estimate_tile_offset_3d(
    vol_a: np.ndarray,
    vol_b: np.ndarray,
    *,
    expected_shift: tuple[float, float, float],
    max_shift: int | None = None,
    upsample_factor: int = 4,
) -> tuple[float, float, float, float]:
    """Estimate 3D sub-voxel offset `(dz, dy, dx, confidence)` from `vol_a` to `vol_b`."""
    da, ha, wa = vol_a.shape
    db, hb, wb = vol_b.shape
    exp_dz, exp_dy, exp_dx = (float(expected_shift[0]), float(expected_shift[1]), float(expected_shift[2]))
    if da == 0 or ha == 0 or wa == 0 or db == 0 or hb == 0 or wb == 0:
        return exp_dz, exp_dy, exp_dx, 0.0
    if not (bool(np.all(np.isfinite(vol_a))) and bool(np.all(np.isfinite(vol_b)))):
        return exp_dz, exp_dy, exp_dx, 0.0
    if float(np.ptp(vol_a)) == 0.0 or float(np.ptp(vol_b)) == 0.0:
        return exp_dz, exp_dy, exp_dx, 0.0
    if max_shift == 0:
        return exp_dz, exp_dy, exp_dx, 1.0

    s0_z = int(round(exp_dz))
    s0_y = int(round(exp_dy))
    s0_x = int(round(exp_dx))

    if max_shift is not None:
        jit_z = min(max_shift, max(0, min(da, db) - 1)) if (da > 1 and db > 1) else 0
        jit_y = min(max_shift, max(0, min(ha, hb) - 1))
        jit_x = min(max_shift, max(0, min(wa, wb) - 1))
    else:
        jit_z = max(2, min(8, int(round(0.25 * min(da, db))))) if (da > 1 and db > 1) else 0
        jit_y = max(6, min(16, int(round(0.2 * min(ha, hb)))))
        jit_x = max(6, min(16, int(round(0.2 * min(wa, wb)))))

    az0 = max(0, s0_z - jit_z)
    az1 = min(da, s0_z + db + jit_z)
    ay0 = max(0, s0_y - jit_y)
    ay1 = min(ha, s0_y + hb + jit_y)
    ax0 = max(0, s0_x - jit_x)
    ax1 = min(wa, s0_x + wb + jit_x)

    bz0 = max(0, -s0_z - jit_z)
    bz1 = min(db, da - s0_z + jit_z)
    by0 = max(0, -s0_y - jit_y)
    by1 = min(hb, ha - s0_y + jit_y)
    bx0 = max(0, -s0_x - jit_x)
    bx1 = min(wb, wa - s0_x + jit_x)

    if az1 <= az0 or ay1 <= ay0 or ax1 <= ax0 or bz1 <= bz0 or by1 <= by0 or bx1 <= bx0:
        return exp_dz, exp_dy, exp_dx, 0.0

    pa = vol_a[az0:az1, ay0:ay1, ax0:ax1]
    pb = vol_b[bz0:bz1, by0:by1, bx0:bx1]
    pa = pa - float(np.mean(pa))
    pb = pb - float(np.mean(pb))
    if float(np.ptp(pa)) == 0.0 or float(np.ptp(pb)) == 0.0:
        return exp_dz, exp_dy, exp_dx, 0.0
    base_dz = az0 - bz0
    base_dy = ay0 - by0
    base_dx = ax0 - bx0

    # Stage 1: Exact 3D masked FFT normalized cross-correlation over jitter window.
    fd = 1 << int(math.ceil(math.log2(max(2, pa.shape[0] + pb.shape[0]))))
    fh = 1 << int(math.ceil(math.log2(max(2, pa.shape[1] + pb.shape[1]))))
    fw = 1 << int(math.ceil(math.log2(max(2, pa.shape[2] + pb.shape[2]))))
    fft_shape = (fd, fh, fw)
    ma = np.ones_like(pa)
    mb = np.ones_like(pb)

    fft_axes = (0, 1, 2)
    fa = np.fft.rfftn(pa, s=fft_shape, axes=fft_axes)
    fb = np.fft.rfftn(pb, s=fft_shape, axes=fft_axes)
    fa2 = np.fft.rfftn(pa * pa, s=fft_shape, axes=fft_axes)
    fb2 = np.fft.rfftn(pb * pb, s=fft_shape, axes=fft_axes)
    fma = np.fft.rfftn(ma, s=fft_shape, axes=fft_axes)
    fmb = np.fft.rfftn(mb, s=fft_shape, axes=fft_axes)

    sum_ab = np.fft.irfftn(fa * np.conj(fb), s=fft_shape, axes=fft_axes)
    sum_a = np.fft.irfftn(fa * np.conj(fmb), s=fft_shape, axes=fft_axes)
    sum_b = np.fft.irfftn(fma * np.conj(fb), s=fft_shape, axes=fft_axes)
    sum_a2 = np.fft.irfftn(fa2 * np.conj(fmb), s=fft_shape, axes=fft_axes)
    sum_b2 = np.fft.irfftn(fma * np.conj(fb2), s=fft_shape, axes=fft_axes)
    n_ov = np.fft.irfftn(fma * np.conj(fmb), s=fft_shape, axes=fft_axes)

    dz_offs = np.arange(-jit_z, jit_z + 1, dtype=np.intp)
    dy_offs = np.arange(-jit_y, jit_y + 1, dtype=np.intp)
    dx_offs = np.arange(-jit_x, jit_x + 1, dtype=np.intp)
    rz_arr = (s0_z - base_dz + dz_offs) % fd
    ry_arr = (s0_y - base_dy + dy_offs) % fh
    cx_arr = (s0_x - base_dx + dx_offs) % fw
    idx_grid = np.ix_(rz_arr, ry_arr, cx_arr)

    n_vox = n_ov[idx_grid]
    n_safe = np.maximum(n_vox, 1.0)
    sab = sum_ab[idx_grid]
    sa = sum_a[idx_grid]
    sb = sum_b[idx_grid]
    sa2 = sum_a2[idx_grid]
    sb2 = sum_b2[idx_grid]

    num = sab - (sa * sb) / n_safe
    va = np.maximum(sa2 - (sa * sa) / n_safe, 0.0)
    vb = np.maximum(sb2 - (sb * sb) / n_safe, 0.0)
    denom = np.sqrt(va * vb)
    var_floor = 1e-8 * max(float(np.var(pa)), 1e-12) * max(float(np.var(pb)), 1e-12)
    min_vox = min(16.0, 0.5 * float(min(pa.size, pb.size)))
    valid = (n_vox >= min_vox) & (denom > math.sqrt(var_floor) * n_safe)
    ncc = np.full_like(num, -1.0)
    np.divide(num, denom, out=ncc, where=valid)

    if not bool(np.any(valid)):
        return exp_dz, exp_dy, exp_dx, 0.0

    best_idx = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
    best_ncc = float(ncc[best_idx])
    if best_ncc < 0.0:
        return exp_dz, exp_dy, exp_dx, 0.0

    dz0 = s0_z + int(dz_offs[best_idx[0]])
    dy0 = s0_y + int(dy_offs[best_idx[1]])
    dx0 = s0_x + int(dx_offs[best_idx[2]])

    # Stage 2: 3D Hanning-windowed phase correlation sub-voxel refinement.
    oz0, oz1 = max(0, dz0), min(da, dz0 + db)
    oy0, oy1 = max(0, dy0), min(ha, dy0 + hb)
    ox0, ox1 = max(0, dx0), min(wa, dx0 + wb)
    res_dz, res_dy, res_dx = float(dz0), float(dy0), float(dx0)
    if (oz1 - oz0) >= 2 and (oy1 - oy0) >= 4 and (ox1 - ox0) >= 4:
        oa = vol_a[oz0:oz1, oy0:oy1, ox0:ox1]
        ob = vol_b[oz0 - dz0 : oz1 - dz0, oy0 - dy0 : oy1 - dy0, ox0 - dx0 : ox1 - dx0]
        oa_zm = oa - float(np.mean(oa))
        ob_zm = ob - float(np.mean(ob))
        if float(np.max(np.abs(oa_zm))) > 0.0 and float(np.max(np.abs(ob_zm))) > 0.0:
            wz = np.hanning(oa.shape[0]) if oa.shape[0] >= 4 else np.ones(oa.shape[0], dtype=np.float64)
            wy = np.hanning(oa.shape[1]) if oa.shape[1] >= 4 else np.ones(oa.shape[1], dtype=np.float64)
            wx = np.hanning(oa.shape[2]) if oa.shape[2] >= 4 else np.ones(oa.shape[2], dtype=np.float64)
            win = wz[:, None, None] * wy[None, :, None] * wx[None, None, :]
            cp = np.fft.fftn(oa_zm * win) * np.conj(np.fft.fftn(ob_zm * win))
            mag = np.abs(cp)
            mag_max = float(np.max(mag))
            if mag_max > 0.0:
                ncp = cp / (mag + 1e-3 * mag_max)
                factor = max(2, int(upsample_factor))
                reg_base = max(5, int(math.ceil(factor * 2.0)) | 1)
                reg_sizes = (
                    reg_base if oa.shape[0] >= 2 else 1,
                    reg_base if oa.shape[1] >= 2 else 1,
                    reg_base if oa.shape[2] >= 2 else 1,
                )
                local = _upsampled_idft_nd(ncp, (0.0, 0.0, 0.0), float(factor), reg_sizes)
                sz_i, sy_i, sx_i = np.unravel_index(int(np.argmax(local)), local.shape)
                oz_p = _parabolic_peak_offset_1d(local[:, sy_i, sx_i], int(sz_i))
                oy_p = _parabolic_peak_offset_1d(local[sz_i, :, sx_i], int(sy_i))
                ox_p = _parabolic_peak_offset_1d(local[sz_i, sy_i, :], int(sx_i))
                sub_z = float(np.clip((int(sz_i) - (reg_sizes[0] // 2) + oz_p) / float(factor), -1.0, 1.0)) if reg_sizes[0] > 1 else 0.0
                sub_y = float(np.clip((int(sy_i) - (reg_sizes[1] // 2) + oy_p) / float(factor), -1.0, 1.0)) if reg_sizes[1] > 1 else 0.0
                sub_x = float(np.clip((int(sx_i) - (reg_sizes[2] // 2) + ox_p) / float(factor), -1.0, 1.0)) if reg_sizes[2] > 1 else 0.0
                res_dz = float(dz0 + sub_z)
                res_dy = float(dy0 + sub_y)
                res_dx = float(dx0 + sub_x)

    if max_shift is not None:
        lim = float(max_shift)
        res_dz = float(np.clip(res_dz, exp_dz - lim, exp_dz + lim))
        res_dy = float(np.clip(res_dy, exp_dy - lim, exp_dy + lim))
        res_dx = float(np.clip(res_dx, exp_dx - lim, exp_dx + lim))

    return res_dz, res_dy, res_dx, float(max(0.0, min(1.0, best_ncc)))


def _optimize_graph_positions(
    n_tiles: int,
    nom_positions: list[tuple[float, ...]],
    pairwise_offsets: dict[tuple[int, int], tuple[tuple[float, ...], float]],
    ndim: int,
) -> tuple[list[tuple[float, ...]], list[float], float]:
    """Solve per-component weighted least-squares tile positions anchored at stage coordinates."""
    adj: list[list[int]] = [[] for _ in range(n_tiles)]
    incident_confs: list[list[float]] = [[] for _ in range(n_tiles)]
    for (u, v), (_, conf) in pairwise_offsets.items():
        if u == v:
            continue
        c_val = float(max(0.0, conf))
        adj[u].append(v)
        adj[v].append(u)
        incident_confs[u].append(c_val)
        incident_confs[v].append(c_val)

    visited = [False] * n_tiles
    solved: list[tuple[float, ...]] = [tuple(p) for p in nom_positions]

    for start_node in range(n_tiles):
        if visited[start_node]:
            continue
        comp: list[int] = []
        q: deque[int] = deque([start_node])
        visited[start_node] = True
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in adj[cur]:
                if not visited[nb]:
                    visited[nb] = True
                    q.append(nb)
        comp.sort()
        if len(comp) <= 1:
            continue

        comp_set = set(comp)
        local_idx = {node: idx for idx, node in enumerate(comp)}
        m = len(comp)
        lap = np.zeros((m, m), dtype=np.float64)
        rhs = np.zeros((m, ndim), dtype=np.float64)

        for (u, v), (meas, conf) in pairwise_offsets.items():
            if u == v or u not in comp_set or v not in comp_set:
                continue
            iu = local_idx[u]
            iv = local_idx[v]
            w = max(float(max(0.0, conf)), 1e-6)
            lap[iu, iu] += w
            lap[iv, iv] += w
            lap[iu, iv] -= w
            lap[iv, iu] -= w
            for ax in range(ndim):
                residual_nom = float(meas[ax]) - (nom_positions[v][ax] - nom_positions[u][ax])
                rhs[iu, ax] -= w * residual_nom
                rhs[iv, ax] += w * residual_nom

        # Anchor local index 0 (lowest tile index in this component) at delta = 0.
        free = list(range(1, m))
        lap_red = lap[np.ix_(free, free)]
        rhs_red = rhs[free, :]
        try:
            cond = float(np.linalg.cond(lap_red))
        except np.linalg.LinAlgError:
            cond = float("inf")
        if math.isfinite(cond) and cond < 1e10:
            sol = np.linalg.solve(lap_red, rhs_red)
        else:
            sol, _, _, _ = np.linalg.lstsq(lap_red, rhs_red, rcond=None)

        for k, loc_i in enumerate(free):
            node = comp[loc_i]
            solved[node] = tuple(
                float(nom_positions[node][ax] + sol[k, ax]) for ax in range(ndim)
            )

    tile_confs = [
        float(sum(confs) / len(confs)) if confs else 1.0
        for confs in incident_confs
    ]

    if not pairwise_offsets:
        return solved, tile_confs, 0.0

    sq_sum = 0.0
    for (u, v), (meas, _) in pairwise_offsets.items():
        for ax in range(ndim):
            err = (solved[v][ax] - solved[u][ax]) - float(meas[ax])
            sq_sum += err * err
    rms = math.sqrt(sq_sum / float(len(pairwise_offsets)))
    return solved, tile_confs, float(rms)


def _sample_tile_trilinear_zhwc(
    tile_f: np.ndarray,
    tz: np.ndarray,
    ty: np.ndarray,
    tx: np.ndarray,
) -> np.ndarray:
    """Trilinearly sample `(Z, H, W, C)` tile at continuous 1D grid vectors `tz`, `ty`, `tx`."""
    d, _, _, n_c = tile_f.shape
    tz_c = np.clip(tz, 0.0, float(d - 1))
    z0 = np.floor(tz_c).astype(np.intp)
    z1 = np.minimum(z0 + 1, d - 1)
    fz = tz_c - z0

    out = np.empty((len(tz), len(ty), len(tx), n_c), dtype=np.float64)
    for k in range(len(tz)):
        p0 = _sample_tile_bilinear_hwc(tile_f[z0[k]], ty, tx)
        fk = float(fz[k])
        if fk <= 1e-12 or z0[k] == z1[k]:
            out[k] = p0
        else:
            p1 = _sample_tile_bilinear_hwc(tile_f[z1[k]], ty, tx)
            with np.errstate(invalid="ignore", over="ignore"):
                out[k] = (1.0 - fk) * p0 + fk * p1
    return out


def _blend_tiles_3d(
    vols_zhwc: list[np.ndarray],
    positions_3d: list[tuple[float, float, float]],
    *,
    blend: str = "linear",
    fill_value: float = 0.0,
) -> np.ndarray:
    """Composite `(Z, H, W, C)` tiles at continuous 3D `(z, y, x)` positions into a 3D canvas."""
    if blend not in _VALID_BLENDS:
        raise ValueError(f"blend must be one of {_VALID_BLENDS}; got {blend!r}")
    if not vols_zhwc:
        raise ValueError("Cannot blend an empty collection of 3D tiles")

    out_dtype = np.result_type(*[v.dtype for v in vols_zhwc])
    n_channels = vols_zhwc[0].shape[3]
    for v in vols_zhwc:
        if v.shape[3] != n_channels:
            raise ValueError("All 3D tiles must have the same number of channels")
    if not math.isfinite(float(fill_value)) and (
        np.issubdtype(out_dtype, np.integer) or out_dtype == np.bool_
    ):
        raise ValueError(f"fill_value must be finite for dtype {out_dtype}; got {fill_value!r}")

    if all(v.shape[0] == 0 or v.shape[1] == 0 or v.shape[2] == 0 for v in vols_zhwc):
        d0, h0, w0, _ = vols_zhwc[0].shape
        return np.zeros((d0, h0, w0, n_channels), dtype=out_dtype)

    min_z = min(p[0] for p in positions_3d)
    min_y = min(p[1] for p in positions_3d)
    min_x = min(p[2] for p in positions_3d)

    rel_entries: list[tuple[np.ndarray, float, float, float]] = []
    max_z = 0
    max_y = 0
    max_x = 0
    for vol, (pz, py, px) in zip(vols_zhwc, positions_3d, strict=True):
        cz = pz - min_z
        cy = py - min_y
        cx = px - min_x
        d, h, w, _ = vol.shape
        max_z = max(max_z, int(math.floor(cz + float(d - 1))) + 1)
        max_y = max(max_y, int(math.floor(cy + float(h - 1))) + 1)
        max_x = max(max_x, int(math.floor(cx + float(w - 1))) + 1)
        rel_entries.append((vol, cz, cy, cx))

    canvas_d = max(1, max_z)
    canvas_h = max(1, max_y)
    canvas_w = max(1, max_x)

    if blend in ("linear", "cosine"):
        acc = np.zeros((canvas_d, canvas_h, canvas_w, n_channels), dtype=np.float64)
        wsum = np.zeros((canvas_d, canvas_h, canvas_w, 1), dtype=np.float64)
    elif blend == "max":
        acc = np.full((canvas_d, canvas_h, canvas_w, n_channels), -np.inf, dtype=np.float64)
        covered = np.zeros((canvas_d, canvas_h, canvas_w), dtype=bool)
    else:  # "overwrite"
        acc = np.full((canvas_d, canvas_h, canvas_w, n_channels), float(fill_value), dtype=np.float64)

    eps = 1e-9
    for vol, cz, cy, cx in rel_entries:
        d, h, w, _ = vol.shape
        if d == 0 or h == 0 or w == 0:
            continue
        pad_margin = 0.5 if blend in ("linear", "cosine") else 0.0
        z_start = max(0, int(math.ceil(cz - pad_margin - eps)))
        z_end = min(canvas_d, int(math.floor(cz + float(d - 1) + pad_margin + eps)) + 1)
        y_start = max(0, int(math.ceil(cy - pad_margin - eps)))
        y_end = min(canvas_h, int(math.floor(cy + float(h - 1) + pad_margin + eps)) + 1)
        x_start = max(0, int(math.ceil(cx - pad_margin - eps)))
        x_end = min(canvas_w, int(math.floor(cx + float(w - 1) + pad_margin + eps)) + 1)

        if z_end <= z_start or y_end <= y_start or x_end <= x_start:
            continue

        tz = np.arange(z_start, z_end, dtype=np.float64) - cz
        ty = np.arange(y_start, y_end, dtype=np.float64) - cy
        tx = np.arange(x_start, x_end, dtype=np.float64) - cx
        vol_f = vol.astype(np.float64, copy=False)

        iz_r, iy_r, ix_r = int(round(cz)), int(round(cy)), int(round(cx))
        is_exact_int = (
            abs(cz - iz_r) < 1e-9
            and abs(cy - iy_r) < 1e-9
            and abs(cx - ix_r) < 1e-9
            and z_start >= iz_r
            and y_start >= iy_r
            and x_start >= ix_r
            and z_end <= iz_r + d
            and y_end <= iy_r + h
            and x_end <= ix_r + w
        )
        if is_exact_int:
            sampled = vol_f[
                z_start - iz_r : z_end - iz_r,
                y_start - iy_r : y_end - iy_r,
                x_start - ix_r : x_end - ix_r,
                :,
            ]
        else:
            sampled = _sample_tile_trilinear_zhwc(vol_f, tz, ty, tx)

        if blend in ("linear", "cosine"):
            in_core_z = (tz >= -eps) & (tz <= float(d - 1) + eps)
            in_core_y = (ty >= -eps) & (ty <= float(h - 1) + eps)
            in_core_x = (tx >= -eps) & (tx <= float(w - 1) + eps)
            in_core = in_core_z[:, None, None] & in_core_y[None, :, None] & in_core_x[None, None, :]
            if blend == "linear":
                wz = np.maximum(np.minimum(tz + 0.5, (float(d) - 0.5) - tz), 0.0) / max(0.5 * float(d), 1e-6)
                wy = np.maximum(np.minimum(ty + 0.5, (float(h) - 0.5) - ty), 0.0) / max(0.5 * float(h), 1e-6)
                wx = np.maximum(np.minimum(tx + 0.5, (float(w) - 0.5) - tx), 0.0) / max(0.5 * float(w), 1e-6)
            else:
                uz = np.clip((tz + 0.5) / float(d), 0.0, 1.0)
                uy = np.clip((ty + 0.5) / float(h), 0.0, 1.0)
                ux = np.clip((tx + 0.5) / float(w), 0.0, 1.0)
                wz = np.sin(np.pi * uz) ** 2
                wy = np.sin(np.pi * uy) ** 2
                wx = np.sin(np.pi * ux) ** 2
            weights = wz[:, None, None] * wy[None, :, None] * wx[None, None, :]
            weights = np.where(in_core, np.maximum(weights, 1e-3), 1e-6)
            w_b = weights[:, :, :, None]
            with np.errstate(invalid="ignore", over="ignore"):
                acc[z_start:z_end, y_start:y_end, x_start:x_end, :] += sampled * w_b
                wsum[z_start:z_end, y_start:y_end, x_start:x_end, :] += w_b
        elif blend == "max":
            acc[z_start:z_end, y_start:y_end, x_start:x_end, :] = np.maximum(
                acc[z_start:z_end, y_start:y_end, x_start:x_end, :], sampled
            )
            covered[z_start:z_end, y_start:y_end, x_start:x_end] = True
        else:  # "overwrite"
            acc[z_start:z_end, y_start:y_end, x_start:x_end, :] = sampled

    if blend in ("linear", "cosine"):
        has_w = wsum > 0.0
        out = np.full_like(acc, float(fill_value))
        np.divide(acc, wsum, out=out, where=has_w)
    elif blend == "max":
        out = np.where(covered[:, :, :, None], acc, float(fill_value))
    else:
        out = acc

    return _cast_like_dtype(out, out_dtype)


def _to_zhwc(tile: Any) -> tuple[np.ndarray, str]:
    """Convert a 3D `(Z, H, W)` array or Z-stack `ImagePlus` into `(Z, H, W, C)` plus layout tag."""
    if isinstance(tile, ImagePlus):
        n_z = int(tile.planes.shape[1])
        n_c = int(tile.planes.shape[2])
        h, w = int(tile.planes.shape[3]), int(tile.planes.shape[4])
        is_rgb = tile.image_type == COLOR_RGB
        if is_rgb:
            if n_z == 0:
                return np.zeros((0, h, w, 3), dtype=np.uint8), "ZRGB"
            slices = [_unpack_rgb_plane(tile.planes.plane(0, z, 0)) for z in range(n_z)]
            return np.stack(slices, axis=0), "ZRGB"
        if n_c == 1:
            if n_z == 0:
                return np.zeros((0, h, w, 1), dtype=np.dtype(tile.planes.dtype)), "ZHW"
            slices = [np.asarray(tile.planes.plane(0, z, 0))[:, :, None] for z in range(n_z)]
            return np.stack(slices, axis=0), "ZHW"
        if n_z == 0:
            return np.zeros((0, h, w, n_c), dtype=np.dtype(tile.planes.dtype)), "ZCHW"
        slices = [
            np.stack([np.asarray(tile.planes.plane(0, z, c)) for c in range(n_c)], axis=-1)
            for z in range(n_z)
        ]
        return np.stack(slices, axis=0), "ZCHW"

    arr = np.asarray(tile)
    if arr.ndim != 3:
        raise ValueError(f"3D stage stitching requires 3D (Z, H, W) tiles or ImagePlus; got shape {arr.shape}")
    return arr[:, :, :, None], "ZHW"


def stitch_stage_positions(
    tiles: Sequence[ImagePlus | np.ndarray],
    positions: Sequence[tuple[float, ...]],
    *,
    pixel_size: float | tuple[float, ...] = 1.0,
    refine: bool = True,
    max_shift: int | None = None,
    blend: str = "linear",
    fill_value: float = 0.0,
) -> StitchResult:
    """Stitch arbitrary 2D `(y, x)` or 3D `(z, y, x)` tiles from microscope stage coordinates.

    Converts physical stage coordinates into voxel/pixel offsets via `pixel_size`,
    automatically discovers overlapping tile pairs, optionally refines pairwise offsets
    with bounded masked FFT NCC + Hanning-windowed phase correlation and global weighted
    least-squares optimization, and blends the tiles into a unified 2D or 3D mosaic.

    Parameters
    ----------
    tiles:
        Non-empty sequence of 2D/3D NumPy arrays or `ImagePlus` objects.
    positions:
        Sequence of physical stage coordinates matching `tiles`: either all 2-tuples
        `(y, x)` or all 3-tuples `(z, y, x)`.
    pixel_size:
        Physical pixel/voxel size used to convert `positions` into pixel coordinates
        (`coord_px = coord_phys / pixel_size`). Either a positive scalar or a 2-/3-tuple
        matching `positions` dimensionality.
    refine:
        If `True`, estimate and optimize pairwise overlap shifts; if `False`, blend directly
        at the nominal stage coordinates.
    max_shift:
        Optional maximum allowed refinement shift (in pixels/voxels) per axis from the
        nominal stage coordinate offset (`>= 0`).
    blend:
        Blending mode: `"linear"`, `"cosine"`, `"max"`, or `"overwrite"`.
    fill_value:
        Canvas fill value for uncovered background regions.

    Returns
    -------
    result:
        :class:`StitchResult` with `image` (`np.ndarray` or `ImagePlus` matching inputs),
        `placements` keyed by `(0, i)` with `TilePlacement(row=0, col=i, y=..., x=..., confidence=..., z=...)`,
        and `rms_residual`.
    """
    if blend not in _VALID_BLENDS:
        raise ValueError(f"blend must be one of {_VALID_BLENDS}; got {blend!r}")
    if isinstance(tiles, (str, bytes, bytearray)):
        raise ValueError("tiles must be a sequence of arrays or ImagePlus objects")
    if isinstance(positions, (str, bytes, bytearray)):
        raise ValueError("positions must be a sequence of coordinate tuples")

    tile_list = list(tiles)
    pos_list = list(positions)
    if len(tile_list) == 0:
        raise ValueError("tiles must be a non-empty sequence")
    if len(tile_list) != len(pos_list):
        raise ValueError(
            f"tiles length ({len(tile_list)}) != positions length ({len(pos_list)})"
        )

    max_shift_val: int | None
    if max_shift is not None:
        if isinstance(max_shift, (bool, np.bool_)) or not isinstance(max_shift, (int, np.integer)):
            raise ValueError(f"max_shift must be an integer >= 0 or None; got {max_shift!r}")
        ms = int(max_shift)
        if ms < 0:
            raise ValueError(f"max_shift must be >= 0; got {max_shift!r}")
        max_shift_val = ms
    else:
        max_shift_val = None

    # Validate stage coordinate tuples and infer 2D vs 3D dimensionality.
    first_pos: Any = pos_list[0]
    if isinstance(first_pos, (str, bytes)) or not isinstance(first_pos, Sequence):
        raise ValueError(f"Each position must be a 2-tuple or 3-tuple; got {first_pos!r}")
    ndim_pos = len(first_pos)
    if ndim_pos not in (2, 3):
        raise ValueError(f"positions must be 2-tuples (y, x) or 3-tuples (z, y, x); got length {ndim_pos}")

    px_scale = _validate_pixel_size(pixel_size, ndim_pos)
    nom_positions: list[tuple[float, ...]] = []
    for idx, pos_raw in enumerate(pos_list):
        pos: Any = pos_raw
        if isinstance(pos, (str, bytes)) or not isinstance(pos, Sequence) or len(pos) != ndim_pos:
            raise ValueError(
                f"Position at index {idx} has invalid length/type {pos!r}; expected {ndim_pos}-tuple"
            )
        coords: list[float] = []
        for ax, entry in enumerate(pos):
            if isinstance(entry, (bool, np.bool_)):
                raise ValueError(f"Position entries cannot be bool; got {pos!r}")
            val = float(entry)
            if not math.isfinite(val):
                raise ValueError(f"Position entries must be finite; got {pos!r}")
            coords.append(val / px_scale[ax])
        nom_positions.append(tuple(coords))

    n_tiles = len(tile_list)
    all_imp = all(isinstance(t, ImagePlus) for t in tile_list)
    first_tile = tile_list[0]

    if ndim_pos == 3:
        # 3D (z, y, x) stage stitching.
        vols_luma = [_extract_zstack_volume_luma(t) for t in tile_list]
        vols_zhwc_and_layout = [_to_zhwc(t) for t in tile_list]
        vols_zhwc = [v for v, _ in vols_zhwc_and_layout]
        shapes_3d = [v.shape for v in vols_luma]

        pairwise_3d: dict[tuple[int, int], tuple[tuple[float, ...], float]] = {}
        if refine and n_tiles > 1:
            for i in range(n_tiles):
                di, hi, wi = shapes_3d[i]
                zi, yi, xi = nom_positions[i]
                for j in range(i + 1, n_tiles):
                    dj, hj, wj = shapes_3d[j]
                    zj, yj, xj = nom_positions[j]
                    ov_z = min(zi + di, zj + dj) - max(zi, zj)
                    ov_y = min(yi + hi, yj + hj) - max(yi, yj)
                    ov_x = min(xi + wi, xj + wj) - max(xi, xj)
                    min_ov_z = min(2.0, float(min(di, dj)))
                    min_ov_y = min(4.0, 0.25 * float(min(hi, hj)))
                    min_ov_x = min(4.0, 0.25 * float(min(wi, wj)))
                    if ov_z >= min_ov_z and ov_y >= min_ov_y and ov_x >= min_ov_x:
                        dz, dy, dx, conf = _estimate_tile_offset_3d(
                            vols_luma[i],
                            vols_luma[j],
                            expected_shift=(zj - zi, yj - yi, xj - xi),
                            max_shift=max_shift_val,
                            upsample_factor=4,
                        )
                        pairwise_3d[(i, j)] = ((dz, dy, dx), conf)

        solved_3d, confs_3d, rms_3d = _optimize_graph_positions(
            n_tiles, nom_positions, pairwise_3d, ndim=3
        )
        placements_3d: dict[tuple[int, int], TilePlacement] = {
            (0, i): TilePlacement(
                row=0,
                col=i,
                y=float(solved_3d[i][1]),
                x=float(solved_3d[i][2]),
                confidence=float(confs_3d[i]),
                z=float(solved_3d[i][0]),
            )
            for i in range(n_tiles)
        }
        pos_3d_tuples = [(p[0], p[1], p[2]) for p in solved_3d]
        blended_zhwc = _blend_tiles_3d(
            vols_zhwc, pos_3d_tuples, blend=blend, fill_value=fill_value
        )

        if all_imp:
            assert isinstance(first_tile, ImagePlus)
            if first_tile.image_type == COLOR_RGB:
                planes_list = [blended_zhwc[z] for z in range(blended_zhwc.shape[0])]
            elif blended_zhwc.shape[3] == 1:
                planes_list = [blended_zhwc[z, :, :, 0] for z in range(blended_zhwc.shape[0])]
            else:
                planes_list = [
                    np.moveaxis(blended_zhwc[z], -1, 0) for z in range(blended_zhwc.shape[0])
                ]
            res_img_3d: Any = _wrap_stitched_zstack_imageplus(planes_list, first_tile)
        else:
            res_img_3d = blended_zhwc[:, :, :, 0]
        return StitchResult(image=res_img_3d, placements=placements_3d, rms_residual=rms_3d)

    # 2D (y, x) stage stitching (supports both 2D tiles and fixed-Z 3D Z-stack tiles).
    is_zstack = _is_zstack_tile(first_tile)
    if is_zstack:
        n_z = (
            int(first_tile.planes.shape[1])
            if isinstance(first_tile, ImagePlus)
            else int(np.asarray(first_tile).shape[0])
        )
        for idx, t_obj in enumerate(tile_list):
            if isinstance(t_obj, ImagePlus):
                tz = int(t_obj.planes.shape[1])
            else:
                t_arr = np.asarray(t_obj)
                if t_arr.ndim != 3:
                    raise ValueError(
                        f"All tiles must be 3D (Z, H, W) when stitching Z-stacks; "
                        f"tile {idx} has shape {t_arr.shape}"
                    )
                tz = int(t_arr.shape[0])
            if tz != n_z:
                raise ValueError(
                    f"All 3D tiles must share the same Z depth; tile {idx} has Z={tz}, expected {n_z}"
                )
        lumas_2d = [_zstack_projection_2d(t) for t in tile_list]
    else:
        lumas_2d = [_to_luminance_2d(t) for t in tile_list]

    shapes_2d = [img.shape for img in lumas_2d]
    pairwise_2d: dict[tuple[int, int], tuple[tuple[float, ...], float]] = {}
    if refine and n_tiles > 1:
        for i in range(n_tiles):
            hi, wi = shapes_2d[i]
            yi, xi = nom_positions[i]
            for j in range(i + 1, n_tiles):
                hj, wj = shapes_2d[j]
                yj, xj = nom_positions[j]
                ov_y = min(yi + hi, yj + hj) - max(yi, yj)
                ov_x = min(xi + wi, xj + wj) - max(xi, xj)
                min_ov_y = min(4.0, 0.25 * float(min(hi, hj)))
                min_ov_x = min(4.0, 0.25 * float(min(wi, wj)))
                if ov_y >= min_ov_y and ov_x >= min_ov_x:
                    if max_shift_val is not None:
                        jit_y = max_shift_val
                        jit_x = max_shift_val
                    else:
                        jit_y = max(12, int(round(0.15 * min(hi, hj))))
                        jit_x = max(12, int(round(0.15 * min(wi, wj))))
                    dy, dx, conf = _estimate_tile_offset_2d_core(
                        lumas_2d[i],
                        lumas_2d[j],
                        expected_shift=(yj - yi, xj - xi),
                        max_jit_y=jit_y,
                        max_jit_x=jit_x,
                        upsample_factor=4,
                        clamp_shift=max_shift_val,
                    )
                    pairwise_2d[(i, j)] = ((dy, dx), conf)

    solved_2d, confs_2d, rms_2d = _optimize_graph_positions(
        n_tiles, nom_positions, pairwise_2d, ndim=2
    )
    placements_2d: dict[tuple[int, int], TilePlacement] = {
        (0, i): TilePlacement(
            row=0,
            col=i,
            y=float(solved_2d[i][0]),
            x=float(solved_2d[i][1]),
            confidence=float(confs_2d[i]),
            z=0.0,
        )
        for i in range(n_tiles)
    }

    res_img_2d: Any
    if is_zstack:
        if n_z == 0:
            th, tw = shapes_2d[0]
            empty_dt = np.dtype(first_tile.planes.dtype) if isinstance(first_tile, ImagePlus) else np.asarray(first_tile).dtype
            empty_z = np.zeros((0, th, tw), dtype=empty_dt)
            if all_imp:
                assert isinstance(first_tile, ImagePlus)
                res_img_2d = ImagePlus(
                    f"Stitched_{first_tile.title}" if first_tile.title else "Stitched",
                    ArrayPlanes(empty_z),
                    image_type=first_tile.image_type,
                )
            else:
                res_img_2d = empty_z
            return StitchResult(image=res_img_2d, placements=placements_2d, rms_residual=rms_2d)

        blended_planes_s: list[np.ndarray] = []
        for z in range(n_z):
            plane_map = {(0, i): _extract_z_plane(tile_list[i], z) for i in range(n_tiles)}
            blended_planes_s.append(
                blend_tiles(plane_map, placements_2d, blend=blend, fill_value=fill_value)
            )
        if all_imp:
            assert isinstance(first_tile, ImagePlus)
            res_img_2d = _wrap_stitched_zstack_imageplus(blended_planes_s, first_tile)
        else:
            res_img_2d = np.stack(blended_planes_s, axis=0)
        return StitchResult(image=res_img_2d, placements=placements_2d, rms_residual=rms_2d)

    tile_map_2d = {(0, i): tile_list[i] for i in range(n_tiles)}
    blended_2d = blend_tiles(tile_map_2d, placements_2d, blend=blend, fill_value=fill_value)
    if all_imp:
        assert isinstance(first_tile, ImagePlus)
        res_img_2d = _wrap_stitched_imageplus(blended_2d, first_tile)
    else:
        res_img_2d = blended_2d
    return StitchResult(image=res_img_2d, placements=placements_2d, rms_residual=rms_2d)


def _as_3x3_affine(matrix: Any) -> np.ndarray:
    """Validate and lift a `(2, 3)` or `(3, 3)` affine matrix to `float64` `(3, 3)`."""
    mat = np.asarray(matrix, dtype=np.float64)
    if not bool(np.all(np.isfinite(mat))):
        raise ValueError("Affine matrix entries must be finite")
    if mat.shape == (2, 3):
        out = np.eye(3, dtype=np.float64)
        out[:2, :] = mat
        return out
    if mat.shape == (3, 3):
        return mat.copy()
    raise ValueError(f"Expected affine matrix of shape (2, 3) or (3, 3); got {mat.shape}")


def _warp_with_mask(
    image: np.ndarray,
    matrix: Any,
    *,
    output_shape: tuple[int, int] | None = None,
    order: int = 1,
    cval: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Inverse-mapped vectorized warp returning `(warped_float64, valid_mask_2d)`."""
    if order not in (0, 1):
        raise ValueError(f"order must be 0 (nearest) or 1 (bilinear); got {order!r}")
    img = np.asarray(image)
    if img.ndim not in (2, 3):
        raise ValueError(f"Expected 2D or 3D image; got shape {img.shape}")

    mat3 = _as_3x3_affine(matrix)
    try:
        mat_inv = np.linalg.inv(mat3)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Affine matrix is singular and cannot be inverted") from exc

    in_h, in_w = img.shape[:2]
    if output_shape is None:
        out_h, out_w = in_h, in_w
    else:
        out_h, out_w = int(output_shape[0]), int(output_shape[1])

    yy = np.arange(out_h, dtype=np.float64)[:, None]
    xx = np.arange(out_w, dtype=np.float64)[None, :]
    with np.errstate(invalid="ignore", over="ignore"):
        ys = mat_inv[0, 0] * yy + mat_inv[0, 1] * xx + mat_inv[0, 2]
        xs = mat_inv[1, 0] * yy + mat_inv[1, 1] * xx + mat_inv[1, 2]

    if in_h == 0 or in_w == 0:
        empty_valid = np.zeros((out_h, out_w), dtype=bool)
        return np.full((out_h, out_w, *img.shape[2:]), float(cval), dtype=np.float64), empty_valid

    src_f = img.astype(np.float64, copy=False)
    if order == 0:
        with np.errstate(invalid="ignore", over="ignore"):
            iy = np.rint(ys).astype(np.intp)
            ix = np.rint(xs).astype(np.intp)
        valid = (iy >= 0) & (iy < in_h) & (ix >= 0) & (ix < in_w)
        iy_c = np.clip(iy, 0, in_h - 1)
        ix_c = np.clip(ix, 0, in_w - 1)
        sampled = src_f[iy_c, ix_c]
        mask_b = valid if img.ndim == 2 else valid[:, :, None]
        warped = np.where(mask_b, sampled, float(cval))
        return warped, valid

    with np.errstate(invalid="ignore", over="ignore"):
        y0 = np.floor(ys).astype(np.intp)
        x0 = np.floor(xs).astype(np.intp)
        fy = ys - y0
        fx = xs - x0
    y1 = y0 + 1
    x1 = x0 + 1

    eps = 1e-9
    valid = (
        (ys >= -eps)
        & (ys <= float(in_h - 1) + eps)
        & (xs >= -eps)
        & (xs <= float(in_w - 1) + eps)
    )

    y0_c = np.clip(y0, 0, in_h - 1)
    y1_c = np.clip(y1, 0, in_h - 1)
    x0_c = np.clip(x0, 0, in_w - 1)
    x1_c = np.clip(x1, 0, in_w - 1)

    v00 = src_f[y0_c, x0_c]
    v01 = src_f[y0_c, x1_c]
    v10 = src_f[y1_c, x0_c]
    v11 = src_f[y1_c, x1_c]

    if img.ndim == 3:
        fy = fy[:, :, None]
        fx = fx[:, :, None]
        mask_b = valid[:, :, None]
    else:
        mask_b = valid

    w00 = (1.0 - fy) * (1.0 - fx)
    w01 = (1.0 - fy) * fx
    w10 = fy * (1.0 - fx)
    w11 = fy * fx
    with np.errstate(invalid="ignore", over="ignore"):
        interp = w00 * v00 + w01 * v01 + w10 * v10 + w11 * v11
    warped = np.where(mask_b, interp, float(cval))
    return warped, valid


def warp_affine_2d(
    image: np.ndarray,
    matrix: Any,
    *,
    output_shape: tuple[int, int] | None = None,
    order: int = 1,
    cval: float = 0.0,
) -> np.ndarray:
    """Warp a 2D `(H, W)` or `(H, W, C)` image by a forward `(y, x)` affine matrix.

    Convention:
      `matrix` has shape `(2, 3)` or `(3, 3)` and maps input coordinates `(y_in, x_in)`
      to output coordinates `(y_out, x_out)` via:
        `y_out = M[0, 0] * y_in + M[0, 1] * x_in + M[0, 2]`
        `x_out = M[1, 0] * y_in + M[1, 1] * x_in + M[1, 2]`

      Internally evaluates the exact inverse mapping `inv(M)` over the output grid with
      vectorized NumPy nearest-neighbor (`order=0`) or bilinear (`order=1`) interpolation,
      preserving `image.dtype` with integer rounding and clipping.
    """
    src = np.asarray(image)
    if not math.isfinite(float(cval)) and (
        np.issubdtype(src.dtype, np.integer) or src.dtype == np.bool_
    ):
        raise ValueError(f"cval must be finite for dtype {src.dtype}; got {cval!r}")
    warped, _ = _warp_with_mask(src, matrix, output_shape=output_shape, order=order, cval=cval)
    return _cast_like_dtype(warped, src.dtype)


def _rigid_matrix_2x3(
    angle_deg: float,
    dy: float,
    dx: float,
    center_yx: tuple[float, float],
) -> np.ndarray:
    """Build `(2, 3)` forward `(y, x)` rigid matrix: rotate around `center_yx`, then shift `(dy, dx)`."""
    cy, cx = float(center_yx[0]), float(center_yx[1])
    theta = math.radians(float(angle_deg))
    c = math.cos(theta)
    s = math.sin(theta)
    ty = cy + float(dy) - (c * cy - s * cx)
    tx = cx + float(dx) - (s * cy + c * cx)
    return np.array([[c, -s, ty], [s, c, tx]], dtype=np.float64)


def _phase_shift_2d(
    ref_fft_win: np.ndarray,
    mov_zm: np.ndarray,
    win: np.ndarray,
    upsample_factor: int = 1,
) -> tuple[float, float]:
    """Estimate `(dy, dx)` shifting zero-mean `mov_zm` onto `ref_fft_win` via phase correlation."""
    from pyfiji.ext._common import scipy_fft

    sp_fft = scipy_fft()
    h, w = mov_zm.shape
    if int(upsample_factor) <= 1 and ref_fft_win.shape[1] == (w // 2 + 1):
        mov_f = sp_fft.rfft2(mov_zm * win) if sp_fft is not None else np.fft.rfft2(mov_zm * win)
        cp = ref_fft_win * np.conj(mov_f)
        mag = np.abs(cp)
        mag_max = float(np.max(mag))
        if mag_max == 0.0:
            return 0.0, 0.0
        ncp = cp / (mag + 1e-3 * mag_max)
        cc = (
            sp_fft.irfft2(ncp, s=(h, w))
            if sp_fft is not None
            else np.fft.irfft2(ncp, s=(h, w))
        )
        py, px = np.unravel_index(int(np.argmax(cc)), cc.shape)
        dy = float(py - h) if py > h // 2 else float(py)
        dx = float(px - w) if px > w // 2 else float(px)
        return float(dy), float(dx)

    mov_f = sp_fft.fft2(mov_zm * win) if sp_fft is not None else np.fft.fft2(mov_zm * win)
    cp = ref_fft_win * np.conj(mov_f)
    mag = np.abs(cp)
    mag_max = float(np.max(mag))
    if mag_max == 0.0:
        return 0.0, 0.0
    ncp = cp / (mag + 1e-3 * mag_max)
    cc = np.real(sp_fft.ifft2(ncp) if sp_fft is not None else np.fft.ifft2(ncp))
    py, px = np.unravel_index(int(np.argmax(cc)), cc.shape)
    dy = float(py - h) if py > h // 2 else float(py)
    dx = float(px - w) if px > w // 2 else float(px)

    if int(upsample_factor) > 1:
        factor = int(upsample_factor)
        region = max(5, int(math.ceil(factor * 1.5)) | 1)
        local = _upsampled_idft_2d(ncp, (dy, dx), float(factor), region)
        sy, sx = np.unravel_index(int(np.argmax(local)), local.shape)
        half = region // 2
        oy_par, ox_par = _parabolic_peak_offset(local, int(sy), int(sx))
        dy += (int(sy) - half + oy_par) / float(factor)
        dx += (int(sx) - half + ox_par) / float(factor)

    return float(dy), float(dx)


def _downsample_block_mean_2d(arr: np.ndarray, factor: int) -> np.ndarray:
    """Downsample 2D float64 array by integer `factor` via block averaging."""
    h, w = arr.shape
    nh, nw = h // factor, w // factor
    return arr[: nh * factor, : nw * factor].reshape(nh, factor, nw, factor).mean(axis=(1, 3))


def estimate_rigid_transform(
    reference: Any,
    moving: Any,
    *,
    angle_range: tuple[float, float] = (-30.0, 30.0),
    angle_step: float = 1.0,
    refine: bool = True,
) -> tuple[float, float, float, np.ndarray]:
    """Estimate 2D rigid alignment `(angle_deg, dy, dx, matrix_2x3)` mapping `moving` to `reference`.

    Rotates `moving` around its image center `((H - 1) / 2, (W - 1) / 2)` across candidate
    angles in `angle_range` (with golden-section refinement when `refine=True`), estimates
    the translation `(dy, dx)` via Hanning-windowed FFT phase cross-correlation, and
    selects the parameters maximizing masked normalized cross-correlation (NCC). The
    returned `matrix_2x3` satisfies `warp_affine_2d(moving, matrix_2x3) ~= reference`.
    """
    ref = _to_luminance_2d(reference)
    mov = _to_luminance_2d(moving)
    if ref.shape != mov.shape:
        raise ValueError(
            f"reference shape {ref.shape} does not match moving shape {mov.shape}"
        )
    if float(angle_step) <= 0.0:
        raise ValueError(f"angle_step must be > 0; got {angle_step!r}")
    a_lo, a_hi = float(angle_range[0]), float(angle_range[1])
    if a_lo > a_hi:
        raise ValueError(f"angle_range lower bound {a_lo} > upper bound {a_hi}")

    h, w = ref.shape
    center = ((h - 1) / 2.0, (w - 1) / 2.0)
    if h == 0 or w == 0:
        return 0.0, 0.0, 0.0, np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)

    if not (bool(np.all(np.isfinite(ref))) and bool(np.all(np.isfinite(mov)))):
        return 0.0, 0.0, 0.0, np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)

    ref_zm = ref - float(np.mean(ref))
    mov_zm = mov - float(np.mean(mov))
    if float(np.max(np.abs(ref_zm))) == 0.0 or float(np.max(np.abs(mov_zm))) == 0.0:
        return 0.0, 0.0, 0.0, np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)

    from pyfiji.ext._common import scipy_fft

    sp_fft = scipy_fft()
    win = np.hanning(h)[:, None] * np.hanning(w)[None, :]
    ref_rfft_win = sp_fft.rfft2(ref_zm * win) if sp_fft is not None else np.fft.rfft2(ref_zm * win)
    ref_fft_win: np.ndarray | None = None

    def _evaluate_angle_on(
        ref_arr: np.ndarray,
        mov_arr: np.ndarray,
        mov_zm_arr: np.ndarray,
        win_arr: np.ndarray,
        spec_rfft: np.ndarray,
        spec_fft: np.ndarray | None,
        ctr: tuple[float, float],
        ang: float,
        upsample: int,
    ) -> tuple[float, float, float, np.ndarray]:
        m_rot = _rigid_matrix_2x3(ang, 0.0, 0.0, ctr)
        rot_zm, _ = _warp_with_mask(mov_zm_arr, m_rot, order=1, cval=0.0)
        spec_use = spec_rfft if upsample <= 1 else spec_fft
        assert spec_use is not None
        dy, dx = _phase_shift_2d(spec_use, rot_zm, win_arr, upsample_factor=upsample)
        mat = _rigid_matrix_2x3(ang, dy, dx, ctr)
        warped, wmask = _warp_with_mask(mov_arr, mat, order=1, cval=0.0)
        if int(np.sum(wmask)) < 16:
            return -1.0, dy, dx, mat
        r_v = ref_arr[wmask]
        w_v = warped[wmask]
        r_c = r_v - float(np.mean(r_v))
        w_c = w_v - float(np.mean(w_v))
        denom = math.sqrt(float(np.sum(r_c * r_c)) * float(np.sum(w_c * w_c)))
        ncc = float(np.sum(r_c * w_c)) / denom if denom > 1e-12 else 0.0
        return ncc, dy, dx, mat

    def _evaluate_angle(ang: float, upsample: int) -> tuple[float, float, float, np.ndarray]:
        nonlocal ref_fft_win
        if upsample > 1 and ref_fft_win is None:
            ref_fft_win = sp_fft.fft2(ref_zm * win) if sp_fft is not None else np.fft.fft2(ref_zm * win)
        return _evaluate_angle_on(ref, mov, mov_zm, win, ref_rfft_win, ref_fft_win, center, ang, upsample)

    step = float(angle_step)
    angles = np.arange(a_lo, a_hi + 0.5 * step, step, dtype=np.float64)
    if len(angles) == 0:
        angles = np.array([a_lo], dtype=np.float64)
    else:
        angles = np.clip(angles, a_lo, a_hi)

    best_score = -2.0
    best_ang = float(angles[0])

    # Coarse-to-fine pyramid angle sweep for larger images with >= 5 candidate angles.
    ds = 4 if min(h, w) >= 256 else (2 if min(h, w) >= 128 else 1)
    if ds > 1 and len(angles) >= 5:
        ref_c = _downsample_block_mean_2d(ref, ds)
        mov_c = _downsample_block_mean_2d(mov, ds)
        ref_c_zm = ref_c - float(np.mean(ref_c))
        mov_c_zm = mov_c - float(np.mean(mov_c))
        if float(np.max(np.abs(ref_c_zm))) > 0.0 and float(np.max(np.abs(mov_c_zm))) > 0.0:
            ch, cw = ref_c.shape
            c_ctr = ((ch - 1) / 2.0, (cw - 1) / 2.0)
            c_win = np.hanning(ch)[:, None] * np.hanning(cw)[None, :]
            c_rfft = sp_fft.rfft2(ref_c_zm * c_win) if sp_fft is not None else np.fft.rfft2(ref_c_zm * c_win)
            coarse_scores = [
                (
                    _evaluate_angle_on(
                        ref_c, mov_c, mov_c_zm, c_win, c_rfft, None, c_ctr, float(ang), upsample=1
                    )[0],
                    float(ang),
                )
                for ang in angles
            ]
            coarse_scores.sort(key=lambda item: item[0], reverse=True)
            # Pick up to 3 well-separated top coarse peaks + immediate +/- step neighbors at full res.
            verify_angles: list[float] = []
            min_sep_deg = max(2.0 * step, 3.0)
            for sc, ang_c in coarse_scores:
                if sc <= -1.0:
                    break
                if all(abs(ang_c - prev) >= min_sep_deg for prev in verify_angles):
                    verify_angles.append(ang_c)
                    if len(verify_angles) >= 3:
                        break
            if not verify_angles:
                verify_angles = [float(angles[0])]
            cand_full: list[float] = []
            for peak_a in verify_angles:
                for off in (-step, 0.0, step):
                    cand_a = min(a_hi, max(a_lo, peak_a + off))
                    if all(abs(cand_a - prev) > 1e-9 for prev in cand_full):
                        cand_full.append(cand_a)
            for ang_f in cand_full:
                score, _, _, _ = _evaluate_angle(ang_f, upsample=1)
                if score > best_score:
                    best_score = score
                    best_ang = ang_f
        else:
            ds = 1

    if ds == 1 or len(angles) < 5:
        for ang in angles:
            score, _, _, _ = _evaluate_angle(float(ang), upsample=1)
            if score > best_score:
                best_score = score
                best_ang = float(ang)

    if best_score <= -1.0:
        return 0.0, 0.0, 0.0, np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)

    if refine and a_hi > a_lo:
        lo = max(a_lo, best_ang - 1.25 * step)
        hi = min(a_hi, best_ang + 1.25 * step)
        if hi > lo:
            phi = (math.sqrt(5.0) - 1.0) / 2.0
            c1 = hi - phi * (hi - lo)
            c2 = lo + phi * (hi - lo)
            f1 = _evaluate_angle(c1, upsample=8)
            f2 = _evaluate_angle(c2, upsample=8)
            for _ in range(14):
                if f1[0] < f2[0]:
                    lo = c1
                    c1 = c2
                    f1 = f2
                    c2 = lo + phi * (hi - lo)
                    f2 = _evaluate_angle(c2, upsample=8)
                else:
                    hi = c2
                    c2 = c1
                    f2 = f1
                    c1 = hi - phi * (hi - lo)
                    f1 = _evaluate_angle(c1, upsample=8)
            best_ang = 0.5 * (lo + hi)

    _, final_dy, final_dx, final_mat = _evaluate_angle(best_ang, upsample=10)
    return float(best_ang), float(final_dy), float(final_dx), final_mat


def _warp_plane_for_imageplus(
    plane: np.ndarray,
    matrix: np.ndarray,
    *,
    is_rgb: bool,
) -> np.ndarray:
    """Warp a 2D grayscale or packed `COLOR_RGB` plane with `matrix` preserving dtype."""
    if not is_rgb:
        return warp_affine_2d(plane, matrix, order=1, cval=0.0)
    rgb = _unpack_rgb_plane(plane)
    warped_rgb = warp_affine_2d(rgb, matrix, order=1, cval=0.0)
    return color_processor.pack_rgb(warped_rgb)


def register_rigid_stack(
    stack: Any,
    *,
    reference_index: int = 0,
    angle_range: tuple[float, float] = (-20.0, 20.0),
    angle_step: float = 1.0,
) -> tuple[Any, list[tuple[float, float, float]]]:
    """Rigidly align a `(T, Y, X)` NumPy stack or multi-slice `ImagePlus` onto `reference_index`.

    Returns `(aligned_stack, transforms)` where `transforms` is a list of
    `(angle_deg, dy, dx)` tuples per frame/slice. Preserves dtype, calibration, LUTs,
    composite metadata, and properties when given an `ImagePlus`.
    """
    if isinstance(stack, ImagePlus):
        nT, nZ, nC, h, w = stack.planes.shape
        n_frames = nT * nZ
        if n_frames == 0:
            raise ValueError("Cannot register an empty ImagePlus stack")
        ref_idx = int(reference_index)
        if ref_idx < 0:
            ref_idx += n_frames
        if not (0 <= ref_idx < n_frames):
            raise IndexError(
                f"reference_index {reference_index} out of range for {n_frames} frames"
            )

        is_rgb = stack.image_type == COLOR_RGB
        ref_planes = [
            _plane_luma(stack.planes.plane(t, z, 0), is_rgb=is_rgb)
            for t in range(nT)
            for z in range(nZ)
        ]
        ref_luma = ref_planes[ref_idx]

        transforms: list[tuple[float, float, float]] = []
        matrices: list[np.ndarray] = []
        id_mat = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
        for idx, cur_luma in enumerate(ref_planes):
            if idx == ref_idx:
                transforms.append((0.0, 0.0, 0.0))
                matrices.append(id_mat)
            else:
                ang, dy, dx, mat = estimate_rigid_transform(
                    ref_luma,
                    cur_luma,
                    angle_range=angle_range,
                    angle_step=angle_step,
                    refine=True,
                )
                transforms.append((float(ang), float(dy), float(dx)))
                matrices.append(mat)

        out_arr = np.empty((nT, nZ, nC, h, w), dtype=np.dtype(stack.planes.dtype))
        frame_i = 0
        for t in range(nT):
            for z in range(nZ):
                mat = matrices[frame_i]
                is_ref = frame_i == ref_idx
                frame_i += 1
                for c in range(nC):
                    plane = stack.planes.plane(t, z, c)
                    if is_ref:
                        out_arr[t, z, c] = np.array(plane, copy=True)
                    else:
                        out_arr[t, z, c] = _warp_plane_for_imageplus(
                            plane, mat, is_rgb=is_rgb
                        )

        title = f"Aligned_{stack.title}" if stack.title else "Aligned"
        aligned_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=stack.image_type)
        _copy_image_metadata(stack, aligned_imp)
        return aligned_imp, transforms

    arr = np.asarray(stack)
    if arr.ndim not in (3, 4):
        raise ValueError(
            f"Expected a (T, Y, X) stack or ImagePlus; got array with shape {arr.shape}"
        )
    n_frames = arr.shape[0]
    if n_frames == 0:
        raise ValueError("Cannot register an empty stack")
    ref_idx = int(reference_index)
    if ref_idx < 0:
        ref_idx += n_frames
    if not (0 <= ref_idx < n_frames):
        raise IndexError(
            f"reference_index {reference_index} out of range for {n_frames} frames"
        )

    ref_luma = _to_luminance_2d(arr[ref_idx])
    out_stack = np.empty_like(arr)
    transforms = []
    for idx in range(n_frames):
        if idx == ref_idx:
            transforms.append((0.0, 0.0, 0.0))
            out_stack[idx] = arr[idx]
        else:
            cur_luma = _to_luminance_2d(arr[idx])
            ang, dy, dx, mat = estimate_rigid_transform(
                ref_luma,
                cur_luma,
                angle_range=angle_range,
                angle_step=angle_step,
                refine=True,
            )
            transforms.append((float(ang), float(dy), float(dx)))
            out_stack[idx] = warp_affine_2d(arr[idx], mat, order=1, cval=0.0)

    return out_stack, transforms
