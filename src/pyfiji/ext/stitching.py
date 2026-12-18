"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D grid stitching, mosaicing, and rigid/affine registration.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `TilePlacement` / `StitchResult`: placement coordinates and mosaic result containers.
  * `estimate_tile_offset`: two-stage overlap NCC + Hanning-windowed phase correlation
    with subpixel refinement for adjacent tile pairs.
  * `optimize_tile_positions`: global weighted graph-Laplacian least squares with fixed
    anchor reconciliation across loop closures.
  * `blend_tiles`: subpixel-resampled compositing for 2D, `(H, W, C)`, and `(C, H, W)`
    tiles with `"linear"`, `"cosine"`, `"max"`, and `"overwrite"` modes.
  * `stitch_grid`: end-to-end 2D tile-grid stitching for NumPy arrays and `ImagePlus`
    tiles with calibration preservation.
  * `warp_affine_2d`, `estimate_rigid_transform`, `register_rigid_stack`: vectorized
    inverse-mapped 2D affine warping, coarse-to-fine rigid registration (angle + shift),
    and multi-frame/multi-channel `ImagePlus` rigid stack alignment.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "StitchResult",
    "TilePlacement",
    "blend_tiles",
    "estimate_rigid_transform",
    "estimate_tile_offset",
    "optimize_tile_positions",
    "register_rigid_stack",
    "stitch_grid",
    "warp_affine_2d",
]

_VALID_BLENDS = ("linear", "cosine", "max", "overwrite")


@dataclass
class TilePlacement:
    """Global 2D placement for a tile at `(row, col)` in mosaic coordinates `(y, x)`."""

    row: int
    col: int
    y: float
    x: float
    confidence: float = 1.0


@dataclass
class StitchResult:
    """Result returned by `stitch_grid` containing the stitched image and placements."""

    image: Any
    placements: dict[tuple[int, int], TilePlacement]
    rms_residual: float


def _unpack_rgb_plane(packed: np.ndarray) -> np.ndarray:
    """Unpack `(H, W)` `uint32` `0xFFRRGGBB` plane into `(H, W, 3)` `uint8`."""
    u32 = np.asarray(packed, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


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
    ha, wa = img_a.shape
    hb, wb = img_b.shape
    exp_dy = float(expected_shift[0])
    exp_dx = float(expected_shift[1])
    if not (math.isfinite(exp_dy) and math.isfinite(exp_dx)):
        raise ValueError(f"expected_shift must be finite; got {expected_shift!r}")
    if ha == 0 or wa == 0 or hb == 0 or wb == 0:
        return exp_dy, exp_dx, 0.0
    if not (bool(np.all(np.isfinite(img_a))) and bool(np.all(np.isfinite(img_b)))):
        return exp_dy, exp_dx, 0.0
    if float(np.ptp(img_a)) == 0.0 or float(np.ptp(img_b)) == 0.0:
        return exp_dy, exp_dx, 0.0

    s0_y = int(round(exp_dy))
    s0_x = int(round(exp_dx))

    frac = max(0.05, min(0.5, float(overlap_fraction)))
    max_jit_y = max(12, int(round(max(0.15, 0.5 * frac) * min(ha, hb))))
    max_jit_x = max(12, int(round(max(0.15, 0.5 * frac) * min(wa, wb))))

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
        return float(dy0), float(dx0), float(max(0.0, min(1.0, best_ncc)))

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
        return float(dy0), float(dx0), float(max(0.0, min(1.0, best_ncc)))

    ncp = cp / (mag + 1e-3 * mag_max)
    factor = max(2, int(upsample_factor))
    region = max(5, int(math.ceil(factor * 2.0)) | 1)
    local = _upsampled_idft_2d(ncp, (0.0, 0.0), float(factor), region)
    sy, sx = np.unravel_index(int(np.argmax(local)), local.shape)
    half = region // 2
    oy_par, ox_par = _parabolic_peak_offset(local, int(sy), int(sx))
    sub_y = float(np.clip((int(sy) - half + oy_par) / float(factor), -1.0, 1.0))
    sub_x = float(np.clip((int(sx) - half + ox_par) / float(factor), -1.0, 1.0))

    return (
        float(dy0 + sub_y),
        float(dx0 + sub_x),
        float(max(0.0, min(1.0, best_ncc))),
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


def _copy_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Copy calibration, LUTs, composite settings, slice labels, and properties."""
    if src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.luts = [Lut(lut.palette.copy(), min=lut.min, max=lut.max) for lut in src.luts]
    dst._color_model = Lut(
        dst.luts[0].palette.copy(), min=dst.luts[0].min, max=dst.luts[0].max
    )
    dst.composite = bool(src.composite)
    dst.display_mode = src.display_mode
    dst.custom_luts = bool(src.custom_luts)
    dst.open_as_hyperstack = bool(src.open_as_hyperstack)
    dst.dimensions_set = bool(src.dimensions_set)
    dst.signed_int = bool(src.signed_int)
    if src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for key, val in src.props.items():
        dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        dst.set_properties(dict(props))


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


def stitch_grid(
    tile_grid: Sequence[Sequence[Any]],
    *,
    overlap: float = 0.15,
    compute_overlap: bool = True,
    blend: str = "linear",
    upsample_factor: int = 4,
) -> StitchResult:
    """Stitch a 2D grid `tile_grid[r][c]` of NumPy arrays or `ImagePlus` tiles.

    When `compute_overlap=True`, estimates adjacent horizontal `(r, c) -> (r, c + 1)`
    and vertical `(r, c) -> (r + 1, c)` offsets, solves global weighted least squares
    across all loop closures, blends the tiles, and returns a `StitchResult`. When
    input tiles are `ImagePlus`, returns an `ImagePlus` preserving calibration and LUTs.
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
    first_luma = _to_luminance_2d(first_tile)
    tile_h, tile_w = first_luma.shape

    nom_dx = float(tile_w) * (1.0 - float(overlap))
    nom_dy = float(tile_h) * (1.0 - float(overlap))

    if compute_overlap:
        pairwise: dict[tuple[tuple[int, int], tuple[int, int]], tuple[float, float, float]] = {}
        for r in range(n_rows):
            for c in range(n_cols):
                if c + 1 < n_cols:
                    pairwise[((r, c), (r, c + 1))] = estimate_tile_offset(
                        tile_grid[r][c],
                        tile_grid[r][c + 1],
                        expected_shift=(0.0, nom_dx),
                        overlap_fraction=max(0.05, float(overlap)),
                        upsample_factor=upsample_factor,
                    )
                if r + 1 < n_rows:
                    pairwise[((r, c), (r + 1, c))] = estimate_tile_offset(
                        tile_grid[r][c],
                        tile_grid[r + 1][c],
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

    tile_map = {(r, c): tile_grid[r][c] for r in range(n_rows) for c in range(n_cols)}
    blended = blend_tiles(tile_map, placements, blend=blend)
    result_img: Any = _wrap_stitched_imageplus(blended, first_tile) if is_imp else blended
    return StitchResult(image=result_img, placements=placements, rms_residual=rms_residual)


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
    mov_f = np.fft.fft2(mov_zm * win)
    cp = ref_fft_win * np.conj(mov_f)
    mag = np.abs(cp)
    mag_max = float(np.max(mag))
    if mag_max == 0.0:
        return 0.0, 0.0
    ncp = cp / (mag + 1e-3 * mag_max)
    cc = np.real(np.fft.ifft2(ncp))
    py, px = np.unravel_index(int(np.argmax(cc)), cc.shape)
    h, w = cc.shape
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

    win = np.hanning(h)[:, None] * np.hanning(w)[None, :]
    ref_fft_win = np.fft.fft2(ref_zm * win)

    def _evaluate_angle(ang: float, upsample: int) -> tuple[float, float, float, np.ndarray]:
        m_rot = _rigid_matrix_2x3(ang, 0.0, 0.0, center)
        rot_zm, _ = _warp_with_mask(mov_zm, m_rot, order=1, cval=0.0)
        dy, dx = _phase_shift_2d(ref_fft_win, rot_zm, win, upsample_factor=upsample)
        mat = _rigid_matrix_2x3(ang, dy, dx, center)
        warped, wmask = _warp_with_mask(mov, mat, order=1, cval=0.0)
        if int(np.sum(wmask)) < 16:
            return -1.0, dy, dx, mat
        r_v = ref[wmask]
        w_v = warped[wmask]
        r_c = r_v - float(np.mean(r_v))
        w_c = w_v - float(np.mean(w_v))
        denom = math.sqrt(float(np.sum(r_c * r_c)) * float(np.sum(w_c * w_c)))
        ncc = float(np.sum(r_c * w_c)) / denom if denom > 1e-12 else 0.0
        return ncc, dy, dx, mat

    step = float(angle_step)
    angles = np.arange(a_lo, a_hi + 0.5 * step, step, dtype=np.float64)
    if len(angles) == 0:
        angles = np.array([a_lo], dtype=np.float64)
    else:
        angles = np.clip(angles, a_lo, a_hi)

    best_score = -2.0
    best_ang = float(angles[0])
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
