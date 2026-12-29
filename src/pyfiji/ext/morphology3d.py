"""NOT A TRANSCRIPTION — cleanroom Layer-B 3D mathematical morphology, spatial filtering, and surface geometry.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * Structuring elements: `ball_selem`, `ellipsoid_selem`, `cube_selem`, `cross_selem`.
  * Binary & grayscale 3D morphology (`np.ndarray` or `ImagePlus` preserving calibration):
    `erode_3d`, `dilate_3d`, `opening_3d`, `closing_3d`, `tophat_3d`, `blackhat_3d`,
    `morphological_gradient_3d`.
  * 3D topology cleanup: `fill_holes_3d`, `clear_border_3d`.
  * 3D spatial filters: `gaussian_filter_3d`, `median_filter_3d`, `gradient_magnitude_3d`.
  * 3D surface & shape descriptors: `surface_area_3d`, `sphericity_3d`,
    `Morphology3DMeasurement`, `analyze_morphology_3d`, `morphology_3d_to_results_table`.
"""
from __future__ import annotations

import importlib
import math
import sys
from collections import deque
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext import analysis3d
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut, grayscale
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "Morphology3DMeasurement",
    "analyze_morphology_3d",
    "ball_selem",
    "blackhat_3d",
    "clear_border_3d",
    "closing_3d",
    "cross_selem",
    "cube_selem",
    "dilate_3d",
    "ellipsoid_selem",
    "erode_3d",
    "fill_holes_3d",
    "gaussian_filter_3d",
    "gradient_magnitude_3d",
    "median_filter_3d",
    "morphological_gradient_3d",
    "morphology_3d_to_results_table",
    "opening_3d",
    "sphericity_3d",
    "surface_area_3d",
    "tophat_3d",
]

_VALID_CONNECTIVITIES = (6, 18, 26)


def _scipy_ndimage() -> Any | None:
    """Lazily load `scipy.ndimage` when available, returning `None` otherwise."""
    if "scipy" in sys.modules and sys.modules["scipy"] is None:
        return None
    cached = sys.modules.get("scipy.ndimage")
    if cached is not None:
        return cached
    if "scipy.ndimage" in sys.modules:
        return None
    try:
        return importlib.import_module("scipy.ndimage")
    except Exception:
        return None


def _require_int(value: Any, name: str, *, minimum: int = 0) -> int:
    """Validate an integer parameter (rejecting booleans and out-of-range values)."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}; got {value!r}")
    iv = int(value)
    if iv < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {value!r}")
    return iv


def _normalize_voxel_size(
    voxel_size: tuple[float, ...] | list[float],
    *,
    is_2d: bool,
) -> tuple[float, float, float]:
    """Validate and normalize physical voxel size to `(vz, vy, vx)`."""
    if len(voxel_size) == 2 and is_2d:
        vz, vy, vx = 1.0, float(voxel_size[0]), float(voxel_size[1])
    elif len(voxel_size) == 3:
        vz, vy, vx = float(voxel_size[0]), float(voxel_size[1]), float(voxel_size[2])
    else:
        raise ValueError(
            f"voxel_size must have 3 elements (or 2 for 2-D inputs); got {voxel_size!r}"
        )
    for val, name in ((vz, "vz"), (vy, "vy"), (vx, "vx")):
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"voxel_size {name} must be finite and > 0; got {val!r}")
    return (vz, vy, vx)


def _copy_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, LUTs, composite mode, slice labels, and properties on `dst`."""
    if src._calibration is not None:
        dst.set_calibration(src._calibration.copy())
    elif src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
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
        for key, val in props.items():
            dst.set_property(key, val)


def _unpack_rgb_planes(arr: np.ndarray) -> np.ndarray:
    """Unpack `uint32` `0xFFRRGGBB` planes `(..., H, W)` into `(..., H, W, 3)` `uint8`."""
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def _cast_to_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast floating-point or numeric values cleanly to `dtype`."""
    if dtype == np.dtype(bool):
        return arr != 0
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        return np.clip(np.rint(arr), info.min, info.max).astype(dtype)
    return arr.astype(dtype)


def _wrap_image_plus(
    src: ImagePlus,
    out_arr: np.ndarray,
    title_prefix: str,
    *,
    image_type: int | None = None,
) -> ImagePlus:
    """Construct an output `ImagePlus` preserving metadata and calibration from `src`."""
    title = f"{title_prefix}_{src.title}" if src.title else title_prefix
    out_type = src.image_type if image_type is None else image_type
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=out_type)
    _copy_image_metadata(src, out_imp)
    if image_type is not None and image_type != src.image_type:
        out_imp.luts = [grayscale()]
        out_imp._color_model = Lut(out_imp.luts[0].palette.copy())
    return out_imp


def _apply_volume_op_to_image_plus(
    imp: ImagePlus,
    fn_3d: Any,
    title_prefix: str,
    *,
    out_dtype_override: np.dtype | None = None,
    out_image_type_override: int | None = None,
    allow_rgb: bool = True,
) -> ImagePlus:
    """Apply a 3D `(Z, Y, X)` volume function across each `(t, c)` of an `ImagePlus`."""
    nT, nZ, nC, h, w = imp.planes.shape
    is_rgb = imp.image_type == COLOR_RGB
    if is_rgb and not allow_rgb:
        raise ValueError("COLOR_RGB ImagePlus is not supported for this operation")

    out_dtype = (
        np.dtype(imp.planes.dtype) if out_dtype_override is None else out_dtype_override
    )
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)

    for t in range(nT):
        for c in range(nC):
            vol = np.stack([imp.planes.plane(t, z, c) for z in range(nZ)], axis=0)
            if not is_rgb:
                res = fn_3d(vol)
                out_arr[t, :, c] = _cast_to_dtype(res, out_dtype)
            elif out_image_type_override is not None:
                rgb_vol = _unpack_rgb_planes(vol).astype(np.float64)
                lum = (
                    0.299 * rgb_vol[..., 0]
                    + 0.587 * rgb_vol[..., 1]
                    + 0.114 * rgb_vol[..., 2]
                )
                out_arr[t, :, c] = _cast_to_dtype(fn_3d(lum), out_dtype)
            else:
                rgb_vol = _unpack_rgb_planes(vol)
                ch_out = [
                    _cast_to_dtype(fn_3d(rgb_vol[..., ch]), np.dtype(np.uint8))
                    for ch in range(3)
                ]
                packed = np.stack(ch_out, axis=-1)
                for z in range(nZ):
                    out_arr[t, z, c] = color_processor.pack_rgb(packed[z])

    return _wrap_image_plus(
        imp,
        out_arr,
        title_prefix,
        image_type=out_image_type_override,
    )


def _extract_single_3d_plane_volume(imp: ImagePlus) -> np.ndarray:
    """Extract the `(nZ, H, W)` volume for `(t=0, c=0)` of a scalar `ImagePlus`."""
    if imp.image_type == COLOR_RGB:
        raise ValueError("Expected scalar/label ImagePlus, got COLOR_RGB")
    nT, nZ, nC, _, _ = imp.planes.shape
    if nT != 1 or nC != 1:
        raise ValueError(
            f"Expected single-channel single-frame 3D stack (nT=1, nC=1); got shape {imp.planes.shape}"
        )
    return np.stack([imp.planes.plane(0, z, 0) for z in range(nZ)], axis=0)


# ---------------------------------------------------------------------------
# 1. Structuring elements
# ---------------------------------------------------------------------------


def ball_selem(radius: int) -> np.ndarray:
    """Create a 3D spherical ball structuring element of shape `(2*r+1,)*3`."""
    r = _require_int(radius, "radius", minimum=0)
    grid = np.arange(-r, r + 1, dtype=np.int64)
    zz, yy, xx = np.meshgrid(grid, grid, grid, indexing="ij")
    return (zz * zz + yy * yy + xx * xx) <= (r * r)


def ellipsoid_selem(rz: int, ry: int, rx: int) -> np.ndarray:
    """Create a 3D ellipsoid structuring element of shape `(2*rz+1, 2*ry+1, 2*rx+1)`."""
    rz_i = _require_int(rz, "rz", minimum=0)
    ry_i = _require_int(ry, "ry", minimum=0)
    rx_i = _require_int(rx, "rx", minimum=0)

    def _axis_term(r_val: int) -> np.ndarray:
        if r_val == 0:
            return np.zeros(1, dtype=np.float64)
        coords = np.arange(-r_val, r_val + 1, dtype=np.float64)
        return (coords / float(r_val)) ** 2

    tz = _axis_term(rz_i)[:, None, None]
    ty = _axis_term(ry_i)[None, :, None]
    tx = _axis_term(rx_i)[None, None, :]
    return (tz + ty + tx) <= (1.0 + 1e-12)


def cube_selem(size: int) -> np.ndarray:
    """Create a 3D cubic structuring element of shape `(size, size, size)`."""
    s = _require_int(size, "size", minimum=1)
    return np.ones((s, s, s), dtype=bool)


def cross_selem(connectivity: int = 6) -> np.ndarray:
    """Create a `(3, 3, 3)` 3D cross/neighborhood structuring element for 6, 18, or 26 connectivity."""
    conn = _require_int(connectivity, "connectivity", minimum=1)
    if conn not in _VALID_CONNECTIVITIES:
        raise ValueError(
            f"connectivity must be one of {_VALID_CONNECTIVITIES}; got {connectivity!r}"
        )
    max_l1 = 1 if conn == 6 else (2 if conn == 18 else 3)
    grid = np.array([-1, 0, 1], dtype=np.int64)
    zz, yy, xx = np.meshgrid(grid, grid, grid, indexing="ij")
    return (np.abs(zz) + np.abs(yy) + np.abs(xx)) <= max_l1


# ---------------------------------------------------------------------------
# 2. Binary & grayscale 3D morphology
# ---------------------------------------------------------------------------


def _resolve_selem_3d(
    selem: np.ndarray | None,
    *,
    radius: int,
    is_2d: bool,
) -> np.ndarray:
    """Resolve `selem` or `radius` into a non-empty 3D boolean structuring element."""
    if selem is None:
        r = _require_int(radius, "radius", minimum=0)
        ball = ball_selem(r)
        return ball[r : r + 1, :, :] if is_2d else ball

    arr = np.asarray(selem)
    if arr.ndim == 2:
        ker = (arr != 0)[np.newaxis, :, :]
    elif arr.ndim == 3:
        ker = arr != 0
        if is_2d:
            ker = np.any(ker, axis=0, keepdims=True)
    else:
        raise ValueError(f"selem must be 2-D or 3-D; got shape {arr.shape}")

    if ker.size == 0 or not np.any(ker):
        raise ValueError("selem must be non-empty and contain at least one True element")
    return ker


def _as_3d_array(volume: np.ndarray) -> tuple[np.ndarray, bool]:
    """Normalize a 2D `(Y, X)` or 3D `(Z, Y, X)` array into `(Z, Y, X)`."""
    arr = np.asarray(volume)
    if arr.ndim == 2:
        return arr[np.newaxis, :, :], True
    if arr.ndim == 3:
        return arr, False
    raise ValueError(f"Expected a 2-D or 3-D array; got shape {arr.shape}")


def _morph_step_3d(vol: np.ndarray, selem3d: np.ndarray, *, dilate: bool) -> np.ndarray:
    """Single-step shifted-slice sliding minimum (erosion) or maximum (dilation) in 3D."""
    if 0 in vol.shape:
        return vol.copy()

    sz, sy, sx = selem3d.shape
    cz, cy, cx = sz // 2, sy // 2, sx // 2

    if dilate:
        active = selem3d[::-1, ::-1, ::-1]
        pad_width = ((sz - 1 - cz, cz), (sy - 1 - cy, cy), (sx - 1 - cx, cx))
    else:
        active = selem3d
        pad_width = ((cz, sz - 1 - cz), (cy, sy - 1 - cy), (cx, sx - 1 - cx))

    oz, oy, ox = np.nonzero(active)
    if len(oz) == 1 and sz == 1 and sy == 1 and sx == 1:
        return vol.copy()

    padded = np.pad(vol, pad_width, mode="edge")
    Z, Y, X = vol.shape
    z0, y0, x0 = int(oz[0]), int(oy[0]), int(ox[0])
    out = padded[z0 : z0 + Z, y0 : y0 + Y, x0 : x0 + X].copy()

    ufunc = np.maximum if dilate else np.minimum
    for idx in range(1, len(oz)):
        zk, yk, xk = int(oz[idx]), int(oy[idx]), int(ox[idx])
        ufunc(out, padded[zk : zk + Z, yk : yk + Y, xk : xk + X], out=out)
    return out


def _apply_morph_iter(
    vol3d: np.ndarray,
    selem3d: np.ndarray,
    *,
    dilate: bool,
    iterations: int,
) -> np.ndarray:
    """Apply erosion or dilation `iterations` times on a `(Z, Y, X)` array."""
    if iterations <= 0 or 0 in vol3d.shape or selem3d.shape == (1, 1, 1):
        return vol3d.copy()
    sz, sy, sx = selem3d.shape
    if (sz % 2 == 1) and (sy % 2 == 1) and (sx % 2 == 1):
        has_nan = np.issubdtype(vol3d.dtype, np.floating) and bool(np.isnan(vol3d).any())
        if not has_nan:
            ndimage = _scipy_ndimage()
            if ndimage is not None:
                op = (
                    ndimage.grey_dilation
                    if dilate and hasattr(ndimage, "grey_dilation")
                    else (
                        ndimage.grey_erosion
                        if (not dilate) and hasattr(ndimage, "grey_erosion")
                        else None
                    )
                )
                if op is not None:
                    is_bool = vol3d.dtype == np.dtype(bool)
                    work = vol3d.astype(np.uint8) if is_bool else vol3d.copy()
                    for _ in range(iterations):
                        work = op(work, footprint=selem3d, mode="nearest")
                    return (work != 0) if is_bool else np.asarray(work, dtype=vol3d.dtype)
    out = vol3d.copy()
    for _ in range(iterations):
        out = _morph_step_3d(out, selem3d, dilate=dilate)
    return out


def _subtract_morph_arrays(high: np.ndarray, low: np.ndarray) -> np.ndarray:
    """Compute `high - low` safely for both boolean masks and numeric arrays."""
    if high.dtype == np.dtype(bool) and low.dtype == np.dtype(bool):
        return high & ~low
    return high - low


def erode_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) binary/grayscale morphological erosion."""
    iters = _require_int(iterations, "iterations", minimum=0)
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _apply_morph_iter(v, ker, dilate=False, iterations=iters),
            "Erode3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    res = _apply_morph_iter(vol3d, ker, dilate=False, iterations=iters)
    return res[0] if is_2d else res


def dilate_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) binary/grayscale morphological dilation."""
    iters = _require_int(iterations, "iterations", minimum=0)
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _apply_morph_iter(v, ker, dilate=True, iterations=iters),
            "Dilate3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    res = _apply_morph_iter(vol3d, ker, dilate=True, iterations=iters)
    return res[0] if is_2d else res


def opening_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) morphological opening (`dilate(erode(volume))`)."""
    iters = _require_int(iterations, "iterations", minimum=0)
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _apply_morph_iter(
                _apply_morph_iter(v, ker, dilate=False, iterations=iters),
                ker,
                dilate=True,
                iterations=iters,
            ),
            "Opening3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    eroded = _apply_morph_iter(vol3d, ker, dilate=False, iterations=iters)
    opened = _apply_morph_iter(eroded, ker, dilate=True, iterations=iters)
    return opened[0] if is_2d else opened


def closing_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
    iterations: int = 1,
) -> np.ndarray | ImagePlus:
    """3D (or 2D) morphological closing (`erode(dilate(volume))`)."""
    iters = _require_int(iterations, "iterations", minimum=0)
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _apply_morph_iter(
                _apply_morph_iter(v, ker, dilate=True, iterations=iters),
                ker,
                dilate=False,
                iterations=iters,
            ),
            "Closing3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    dilated = _apply_morph_iter(vol3d, ker, dilate=True, iterations=iters)
    closed = _apply_morph_iter(dilated, ker, dilate=False, iterations=iters)
    return closed[0] if is_2d else closed


def tophat_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
) -> np.ndarray | ImagePlus:
    """3D white top-hat filter (`volume - opening_3d(volume)`)."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _subtract_morph_arrays(
                v,
                _apply_morph_iter(
                    _apply_morph_iter(v, ker, dilate=False, iterations=1),
                    ker,
                    dilate=True,
                    iterations=1,
                ),
            ),
            "TopHat3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    opened = _apply_morph_iter(
        _apply_morph_iter(vol3d, ker, dilate=False, iterations=1),
        ker,
        dilate=True,
        iterations=1,
    )
    res = _subtract_morph_arrays(vol3d, opened)
    return res[0] if is_2d else res


def blackhat_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
) -> np.ndarray | ImagePlus:
    """3D black top-hat (bottom-hat) filter (`closing_3d(volume) - volume`)."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _subtract_morph_arrays(
                _apply_morph_iter(
                    _apply_morph_iter(v, ker, dilate=True, iterations=1),
                    ker,
                    dilate=False,
                    iterations=1,
                ),
                v,
            ),
            "BlackHat3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    closed = _apply_morph_iter(
        _apply_morph_iter(vol3d, ker, dilate=True, iterations=1),
        ker,
        dilate=False,
        iterations=1,
    )
    res = _subtract_morph_arrays(closed, vol3d)
    return res[0] if is_2d else res


def morphological_gradient_3d(
    volume: np.ndarray | ImagePlus,
    selem: np.ndarray | None = None,
    *,
    radius: int = 1,
) -> np.ndarray | ImagePlus:
    """3D morphological gradient (`dilate_3d(volume) - erode_3d(volume)`)."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _subtract_morph_arrays(
                _apply_morph_iter(v, ker, dilate=True, iterations=1),
                _apply_morph_iter(v, ker, dilate=False, iterations=1),
            ),
            "MorphGradient3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    ker = _resolve_selem_3d(selem, radius=radius, is_2d=is_2d)
    dilated = _apply_morph_iter(vol3d, ker, dilate=True, iterations=1)
    eroded = _apply_morph_iter(vol3d, ker, dilate=False, iterations=1)
    res = _subtract_morph_arrays(dilated, eroded)
    return res[0] if is_2d else res


# ---------------------------------------------------------------------------
# 3. 3D topology cleanup
# ---------------------------------------------------------------------------


def _fill_holes_2d_bool(fg2d: np.ndarray, connectivity: int) -> np.ndarray:
    """Fill enclosed interior voids in a 2D boolean mask via exterior BFS."""
    h, w = fg2d.shape
    if h == 0 or w == 0 or not np.any(fg2d):
        return fg2d.copy()

    ph, pw = h + 4, w + 4
    grid = np.zeros((ph, pw), dtype=np.uint8)
    grid[0, :] = 1
    grid[-1, :] = 1
    grid[:, 0] = 1
    grid[:, -1] = 1
    grid[2:-2, 2:-2] = fg2d.astype(np.uint8)

    visited = bytearray(grid.tobytes())
    offsets: list[int] = [-pw, pw, -1, 1]
    if connectivity != 6:
        offsets.extend([-pw - 1, -pw + 1, pw - 1, pw + 1])

    seed = pw + 1
    visited[seed] = 1
    queue = deque([seed])
    while queue:
        cur = queue.popleft()
        for off in offsets:
            nxt = cur + off
            if not visited[nxt]:
                visited[nxt] = 1
                queue.append(nxt)

    vis_arr = np.frombuffer(visited, dtype=np.uint8).reshape(ph, pw)[2:-2, 2:-2]
    return fg2d | (vis_arr == 0)


def _fill_holes_3d_bool(fg3d: np.ndarray, connectivity: int) -> np.ndarray:
    """Fill enclosed interior voids in a 3D boolean volume via exterior BFS."""
    Z, Y, X = fg3d.shape
    if Z == 0 or Y == 0 or X == 0 or not np.any(fg3d):
        return fg3d.copy()
    if Z == 1:
        return _fill_holes_2d_bool(fg3d[0], connectivity)[np.newaxis, :, :]

    pz, py, px = Z + 4, Y + 4, X + 4
    grid = np.zeros((pz, py, px), dtype=np.uint8)
    grid[0, :, :] = 1
    grid[-1, :, :] = 1
    grid[:, 0, :] = 1
    grid[:, -1, :] = 1
    grid[:, :, 0] = 1
    grid[:, :, -1] = 1
    grid[2:-2, 2:-2, 2:-2] = fg3d.astype(np.uint8)

    visited = bytearray(grid.tobytes())
    sz_stride = py * px
    sy_stride = px
    max_l1 = 1 if connectivity == 6 else (2 if connectivity == 18 else 3)
    offsets: list[int] = []
    for dz in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                l1 = abs(dz) + abs(dy) + abs(dx)
                if 0 < l1 <= max_l1:
                    offsets.append(dz * sz_stride + dy * sy_stride + dx)

    seed = sz_stride + sy_stride + 1
    visited[seed] = 1
    queue = deque([seed])
    while queue:
        cur = queue.popleft()
        for off in offsets:
            nxt = cur + off
            if not visited[nxt]:
                visited[nxt] = 1
                queue.append(nxt)

    vis_arr = np.frombuffer(visited, dtype=np.uint8).reshape(pz, py, px)[2:-2, 2:-2, 2:-2]
    return fg3d | (vis_arr == 0)


def fill_holes_3d(
    mask: np.ndarray | ImagePlus,
    *,
    connectivity: int = 6,
) -> np.ndarray | ImagePlus:
    """Fill enclosed interior 3D (or 2D) voids using exterior BFS flood fill."""
    conn = _require_int(connectivity, "connectivity", minimum=1)
    if conn not in _VALID_CONNECTIVITIES:
        raise ValueError(
            f"connectivity must be one of {_VALID_CONNECTIVITIES}; got {connectivity!r}"
        )

    if isinstance(mask, ImagePlus):
        def _fill_imp_vol(vol: np.ndarray) -> np.ndarray:
            fg = vol != 0
            filled = _fill_holes_3d_bool(fg, conn)
            if not np.any(fg):
                return np.zeros_like(vol)
            fill_val = vol[fg].max()
            out = vol.copy()
            out[filled & ~fg] = fill_val
            return out

        return _apply_volume_op_to_image_plus(
            mask,
            _fill_imp_vol,
            "FillHoles3D",
            allow_rgb=False,
        )

    arr = np.asarray(mask)
    if arr.ndim == 2:
        return _fill_holes_2d_bool(arr != 0, conn)
    if arr.ndim == 3:
        return _fill_holes_3d_bool(arr != 0, conn)
    raise ValueError(f"Expected a 2-D or 3-D mask; got shape {arr.shape}")


def _border_mask_3d(shape: tuple[int, int, int], buffer_size: int, *, include_z: bool) -> np.ndarray:
    """Build a boolean mask identifying voxels within `buffer_size` of the volume border."""
    Z, Y, X = shape
    bmask = np.zeros(shape, dtype=bool)
    if Z == 0 or Y == 0 or X == 0:
        return bmask
    t = buffer_size + 1
    if include_z:
        tz = min(t, Z)
        bmask[:tz, :, :] = True
        bmask[Z - tz :, :, :] = True
    ty = min(t, Y)
    tx = min(t, X)
    bmask[:, :ty, :] = True
    bmask[:, Y - ty :, :] = True
    bmask[:, :, :tx] = True
    bmask[:, :, X - tx :] = True
    return bmask


def _clear_border_3d_array(arr3d: np.ndarray, buffer_size: int, *, is_2d: bool) -> np.ndarray:
    """Clear border-touching components (for bool) or label IDs (for integer arrays)."""
    if 0 in arr3d.shape:
        return arr3d.copy()

    include_z = (not is_2d) and (arr3d.shape[0] > 1)
    bmask = _border_mask_3d(arr3d.shape, buffer_size, include_z=include_z)

    if arr3d.dtype == np.dtype(bool):
        work = arr3d[0] if is_2d else arr3d
        labels, n_obj = analysis3d.label_objects_3d(work, connectivity=26)
        if n_obj == 0:
            return np.zeros_like(arr3d, dtype=bool)
        lbl3d = labels[np.newaxis, :, :] if is_2d else labels
        border_ids = np.unique(lbl3d[bmask])
        border_ids = border_ids[border_ids > 0]
        if border_ids.size == 0:
            return arr3d.copy()
        cleared = lbl3d.copy()
        cleared[np.isin(cleared, border_ids)] = 0
        return cleared > 0

    if not np.issubdtype(arr3d.dtype, np.integer):
        raise ValueError(
            f"clear_border_3d requires bool or integer array; got dtype {arr3d.dtype}"
        )

    border_ids = np.unique(arr3d[bmask])
    border_ids = border_ids[border_ids > 0]
    out = arr3d.copy()
    if border_ids.size > 0:
        out[np.isin(out, border_ids)] = 0
    return out


def clear_border_3d(
    labels_or_mask: np.ndarray | ImagePlus,
    *,
    buffer_size: int = 0,
) -> np.ndarray | ImagePlus:
    """Remove objects touching the image/volume border (optionally within `buffer_size` voxels)."""
    buf = _require_int(buffer_size, "buffer_size", minimum=0)
    if isinstance(labels_or_mask, ImagePlus):
        is_2d = labels_or_mask.planes.shape[1] == 1
        return _apply_volume_op_to_image_plus(
            labels_or_mask,
            lambda v: _clear_border_3d_array(v, buf, is_2d=is_2d),
            "ClearBorder3D",
            allow_rgb=False,
        )

    arr3d, is_2d = _as_3d_array(labels_or_mask)
    res = _clear_border_3d_array(arr3d, buf, is_2d=is_2d)
    return res[0] if is_2d else res


# ---------------------------------------------------------------------------
# 4. 3D spatial filters
# ---------------------------------------------------------------------------


def _normalize_sigmas(
    sigma: float | int | tuple[float, ...] | list[float],
    *,
    is_2d: bool,
    allow_3_for_single_slice: bool = False,
) -> tuple[float, float, float]:
    """Validate and normalize `sigma` to `(sz, sy, sx)`."""
    if isinstance(sigma, (int, float, np.number)) and not isinstance(sigma, bool):
        s = float(sigma)
        sigmas = (0.0, s, s) if is_2d else (s, s, s)
    elif isinstance(sigma, (tuple, list)):
        if len(sigma) == 2 and is_2d:
            sigmas = (0.0, float(sigma[0]), float(sigma[1]))
        elif len(sigma) == 3 and (not is_2d or allow_3_for_single_slice):
            sigmas = (float(sigma[0]), float(sigma[1]), float(sigma[2]))
        else:
            raise ValueError(
                f"sigma length {len(sigma)} does not match dimensionality (is_2d={is_2d})"
            )
    else:
        raise ValueError(f"sigma must be a non-negative number or tuple; got {sigma!r}")

    for s_val in sigmas:
        if not math.isfinite(s_val) or s_val < 0.0:
            raise ValueError(f"sigma values must be finite and >= 0; got {sigma!r}")
    return sigmas


def _convolve_1d_symmetric(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """Convolve `arr` along `axis` with 1D `kernel` using half-sample symmetric (reflect) padding."""
    radius = len(kernel) // 2
    if radius == 0:
        return arr
    weights = [float(w) for w in kernel]
    if arr.ndim == 3:
        Z, Y, X = arr.shape
        out = np.empty_like(arr, dtype=np.float64)
        if axis in (1, 2):
            sub_axis = axis - 1
            pad_spec = [(0, 0), (0, 0)]
            pad_spec[sub_axis] = (radius, radius)
            axis_len = arr.shape[axis]
            acc = np.empty((Y, X), dtype=np.float64)
            tmp = np.empty((Y, X), dtype=np.float64)
            slc = [slice(None), slice(None)]
            for z in range(Z):
                padded = np.pad(arr[z], pad_spec, mode="symmetric")
                acc.fill(0.0)
                for idx, weight in enumerate(weights):
                    slc[sub_axis] = slice(idx, idx + axis_len)
                    np.multiply(padded[tuple(slc)], weight, out=tmp)
                    acc += tmp
                out[z] = acc
            return out
        # axis == 0: process in Y-strips to bound temporary memory in L3 cache.
        chunk_y = max(1, min(Y, (1 << 18) // max(1, Z * X)))
        acc = np.empty((Z, chunk_y, X), dtype=np.float64)
        tmp = np.empty((Z, chunk_y, X), dtype=np.float64)
        for y0 in range(0, Y, chunk_y):
            y1 = min(Y, y0 + chunk_y)
            cy = y1 - y0
            padded = np.pad(arr[:, y0:y1, :], ((radius, radius), (0, 0), (0, 0)), mode="symmetric")
            acc_s = acc[:, :cy, :]
            tmp_s = tmp[:, :cy, :]
            acc_s.fill(0.0)
            for idx, weight in enumerate(weights):
                np.multiply(padded[idx : idx + Z], weight, out=tmp_s)
                acc_s += tmp_s
            out[:, y0:y1, :] = acc_s
        return out
    pad_spec = [(0, 0)] * arr.ndim
    pad_spec[axis] = (radius, radius)
    padded = np.pad(arr, pad_spec, mode="symmetric")
    axis_len = arr.shape[axis]
    out = np.zeros_like(arr, dtype=np.float64)
    tmp = np.empty_like(arr, dtype=np.float64)
    slc = [slice(None)] * arr.ndim
    for idx, weight in enumerate(weights):
        slc[axis] = slice(idx, idx + axis_len)
        np.multiply(padded[tuple(slc)], weight, out=tmp)
        out += tmp
    return out


def _gaussian_filter_3d_array(
    vol3d: np.ndarray,
    sigmas: tuple[float, float, float],
) -> np.ndarray:
    """Apply separable 1D Gaussian convolution along Z, Y, X."""
    out = np.asarray(vol3d, dtype=np.float64)
    if 0 in out.shape:
        return out.copy()
    if bool(np.isfinite(out).all()):
        ndimage = _scipy_ndimage()
        if ndimage is not None and hasattr(ndimage, "gaussian_filter"):
            return np.asarray(
                ndimage.gaussian_filter(out, sigma=sigmas, mode="reflect", truncate=4.0),
                dtype=np.float64,
            )
    if out is vol3d:
        out = out.copy()

    for axis, s_val in enumerate(sigmas):
        if s_val == 0.0:
            continue
        radius = int(4.0 * s_val + 0.5)
        if radius == 0:
            continue
        coords = np.arange(-radius, radius + 1, dtype=np.float64)
        kernel = np.exp(-0.5 * (coords / s_val) ** 2)
        kernel /= float(np.sum(kernel))
        out = _convolve_1d_symmetric(out, kernel, axis)
    return out


def gaussian_filter_3d(
    volume: np.ndarray | ImagePlus,
    sigma: float | int | tuple[float, ...] | list[float],
) -> np.ndarray | ImagePlus:
    """Separable 3D (or 2D) Gaussian smoothing with reflect (`symmetric`) padding."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        sigmas = _normalize_sigmas(
            sigma, is_2d=is_2d, allow_3_for_single_slice=True
        )
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _gaussian_filter_3d_array(v, sigmas),
            "Gaussian3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    sigmas = _normalize_sigmas(sigma, is_2d=is_2d)
    res = _gaussian_filter_3d_array(vol3d, sigmas)
    return res[0] if is_2d else res


def _normalize_window_size(
    size: int | tuple[int, ...] | list[int],
    *,
    is_2d: bool,
    allow_3_for_single_slice: bool = False,
) -> tuple[int, int, int]:
    """Validate and normalize median filter window size to `(sz, sy, sx)`."""
    if isinstance(size, (int, np.integer)) and not isinstance(size, bool):
        k = _require_int(size, "size", minimum=1)
        return (1, k, k) if is_2d else (k, k, k)
    if isinstance(size, (tuple, list)):
        if len(size) == 2 and is_2d:
            return (
                1,
                _require_int(size[0], "size[0]", minimum=1),
                _require_int(size[1], "size[1]", minimum=1),
            )
        if len(size) == 3 and (not is_2d or allow_3_for_single_slice):
            return (
                _require_int(size[0], "size[0]", minimum=1),
                _require_int(size[1], "size[1]", minimum=1),
                _require_int(size[2], "size[2]", minimum=1),
            )
    raise ValueError(f"Invalid median filter size {size!r} (is_2d={is_2d})")


def _median_filter_3d_array(
    vol3d: np.ndarray,
    win_shape: tuple[int, int, int],
) -> np.ndarray:
    """Pure-NumPy sliding-window median across `win_shape` using `sliding_window_view`."""
    if 0 in vol3d.shape or win_shape == (1, 1, 1):
        return vol3d.copy()

    sz, sy, sx = win_shape
    if (sz % 2 == 1) and (sy % 2 == 1) and (sx % 2 == 1):
        has_nan = np.issubdtype(vol3d.dtype, np.floating) and bool(np.isnan(vol3d).any())
        if not has_nan:
            ndimage = _scipy_ndimage()
            if ndimage is not None and hasattr(ndimage, "median_filter"):
                return np.asarray(
                    ndimage.median_filter(vol3d, size=win_shape, mode="nearest"),
                    dtype=vol3d.dtype,
                )
    cz, cy, cx = sz // 2, sy // 2, sx // 2
    pad_width = (
        (cz, sz - 1 - cz),
        (cy, sy - 1 - cy),
        (cx, sx - 1 - cx),
    )
    padded = np.pad(vol3d, pad_width, mode="edge")
    Z, Y, X = vol3d.shape
    n_elems = sz * sy * sx
    mid = n_elems // 2
    out = np.empty_like(vol3d)

    # Process in Z-chunks to keep peak temporary memory small for large volumes.
    chunk_z = max(1, min(Z, 16))
    for z_start in range(0, Z, chunk_z):
        z_end = min(Z, z_start + chunk_z)
        sub = padded[z_start : z_end + sz - 1]
        win = np.lib.stride_tricks.sliding_window_view(sub, win_shape)
        flat = win.reshape(z_end - z_start, Y, X, n_elems)
        if n_elems % 2 == 1:
            out[z_start:z_end] = np.partition(flat, mid, axis=-1)[..., mid]
        else:
            med = np.median(flat, axis=-1)
            out[z_start:z_end] = _cast_to_dtype(med, vol3d.dtype)

    return out


def median_filter_3d(
    volume: np.ndarray | ImagePlus,
    size: int | tuple[int, ...] | list[int] = 3,
) -> np.ndarray | ImagePlus:
    """Pure-NumPy 3D (or 2D) sliding-window median filter."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        win_shape = _normalize_window_size(
            size, is_2d=is_2d, allow_3_for_single_slice=True
        )
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _median_filter_3d_array(v, win_shape),
            "Median3D",
        )

    vol3d, is_2d = _as_3d_array(volume)
    win_shape = _normalize_window_size(size, is_2d=is_2d)
    res = _median_filter_3d_array(vol3d, win_shape)
    return res[0] if is_2d else res


def _axis_central_diff(arr: np.ndarray, axis: int, spacing: float) -> np.ndarray:
    """Compute central differences along `axis` (one-sided at borders, 0 if length < 2)."""
    n = arr.shape[axis]
    if n < 2:
        return np.zeros_like(arr, dtype=np.float64)
    grad = np.empty_like(arr, dtype=np.float64)

    def _s(start: int | None, stop: int | None) -> tuple[slice, ...]:
        slc = [slice(None)] * arr.ndim
        slc[axis] = slice(start, stop)
        return tuple(slc)

    if n >= 3:
        grad[_s(1, -1)] = (arr[_s(2, None)] - arr[_s(0, -2)]) / (2.0 * spacing)
    grad[_s(0, 1)] = (arr[_s(1, 2)] - arr[_s(0, 1)]) / spacing
    grad[_s(-1, None)] = (arr[_s(-1, None)] - arr[_s(-2, -1)]) / spacing
    return grad


def _gradient_magnitude_3d_array(
    vol3d: np.ndarray,
    vz: float,
    vy: float,
    vx: float,
) -> np.ndarray:
    """Compute calibrated gradient magnitude `sqrt((dz/vz)^2 + (dy/vy)^2 + (dx/vx)^2)`."""
    arr = np.asarray(vol3d, dtype=np.float64)
    if 0 in arr.shape:
        return np.zeros_like(arr, dtype=np.float64)
    gz = _axis_central_diff(arr, 0, vz)
    gy = _axis_central_diff(arr, 1, vy)
    gx = _axis_central_diff(arr, 2, vx)
    return np.sqrt(gz * gz + gy * gy + gx * gx)


def gradient_magnitude_3d(
    volume: np.ndarray | ImagePlus,
    *,
    voxel_size: tuple[float, ...] | list[float] = (1.0, 1.0, 1.0),
) -> np.ndarray | ImagePlus:
    """Calibrated 3D (or 2D) gradient magnitude `sqrt((dz/vz)^2 + (dy/vy)^2 + (dx/vx)^2)`."""
    if isinstance(volume, ImagePlus):
        is_2d = volume.planes.shape[1] == 1
        vz, vy, vx = _normalize_voxel_size(voxel_size, is_2d=is_2d)
        return _apply_volume_op_to_image_plus(
            volume,
            lambda v: _gradient_magnitude_3d_array(v, vz, vy, vx),
            "GradientMag3D",
            out_dtype_override=np.dtype(np.float32),
            out_image_type_override=GRAY32,
        )

    vol3d, is_2d = _as_3d_array(volume)
    vz, vy, vx = _normalize_voxel_size(voxel_size, is_2d=is_2d)
    res = _gradient_magnitude_3d_array(vol3d, vz, vy, vx)
    return res[0] if is_2d else res


# ---------------------------------------------------------------------------
# 5. 3D surface & shape descriptors
# ---------------------------------------------------------------------------


def _surface_areas_by_label(
    lbl3d: np.ndarray,
    vz: float,
    vy: float,
    vx: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute per-label voxel counts, surface areas, bounding boxes, and inverse map."""
    fg_mask = lbl3d > 0
    if not np.any(fg_mask):
        empty_i = np.zeros(0, dtype=np.int64)
        empty_f = np.zeros(0, dtype=np.float64)
        return empty_i, empty_i, empty_f, empty_i, empty_i, empty_i, empty_i

    zs, ys, xs = np.nonzero(fg_mask)
    fg_labels = lbl3d[zs, ys, xs]
    unique_labels, inv = np.unique(fg_labels, return_inverse=True)
    n_obj = len(unique_labels)

    counts = np.bincount(inv, minlength=n_obj)

    pad = np.pad(lbl3d, 1, mode="constant", constant_values=0)
    center = pad[1:-1, 1:-1, 1:-1]
    inv_vol = np.full(lbl3d.shape, -1, dtype=np.intp)
    inv_vol[zs, ys, xs] = inv

    area_z = vy * vx
    area_y = vz * vx
    area_x = vz * vy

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

    areas = (
        faces_z.astype(np.float64) * area_z
        + faces_y.astype(np.float64) * area_y
        + faces_x.astype(np.float64) * area_x
    )
    return unique_labels, counts, areas, zs, ys, xs, inv


def _voxel_size_from_image_plus(imp: ImagePlus) -> tuple[float, float, float]:
    """Extract positive finite `(vz, vy, vx)` spacing from `imp.calibration`."""
    cal = imp.calibration
    if cal is None:
        return (1.0, 1.0, 1.0)
    raw = (float(cal.pixel_depth), float(cal.pixel_height), float(cal.pixel_width))
    return (
        raw[0] if math.isfinite(raw[0]) and raw[0] > 0.0 else 1.0,
        raw[1] if math.isfinite(raw[1]) and raw[1] > 0.0 else 1.0,
        raw[2] if math.isfinite(raw[2]) and raw[2] > 0.0 else 1.0,
    )


def surface_area_3d(
    mask_or_labels: np.ndarray | ImagePlus,
    *,
    voxel_size: tuple[float, ...] | list[float] | None = None,
) -> float | dict[int, float]:
    """Estimate calibrated 3D boundary-face surface area for a binary mask or integer labels.

    When `voxel_size` is omitted (`None`) and `mask_or_labels` is an `ImagePlus`,
    voxel spacing `(pixel_depth, pixel_height, pixel_width)` is taken from
    `mask_or_labels.calibration`.
    """
    if isinstance(mask_or_labels, ImagePlus):
        raw = _extract_single_3d_plane_volume(mask_or_labels)
        is_2d = False
        effective_voxel_size: tuple[float, ...] | list[float] = (
            _voxel_size_from_image_plus(mask_or_labels) if voxel_size is None else voxel_size
        )
    else:
        raw = np.asarray(mask_or_labels)
        if raw.ndim == 2:
            is_2d = True
        elif raw.ndim == 3:
            is_2d = False
        else:
            raise ValueError(f"Expected 2-D or 3-D array; got shape {raw.shape}")
        effective_voxel_size = (1.0, 1.0, 1.0) if voxel_size is None else voxel_size

    vz, vy, vx = _normalize_voxel_size(effective_voxel_size, is_2d=is_2d)

    if raw.dtype == np.dtype(bool):
        fg3d = raw[np.newaxis, :, :] if is_2d else raw
        if 0 in fg3d.shape or not np.any(fg3d):
            return 0.0
        pad = np.pad(fg3d, 1, mode="constant", constant_values=False)
        center = pad[1:-1, 1:-1, 1:-1]
        fz = int(np.sum(center & ~pad[:-2, 1:-1, 1:-1]) + np.sum(center & ~pad[2:, 1:-1, 1:-1]))
        fy = int(np.sum(center & ~pad[1:-1, :-2, 1:-1]) + np.sum(center & ~pad[1:-1, 2:, 1:-1]))
        fx = int(np.sum(center & ~pad[1:-1, 1:-1, :-2]) + np.sum(center & ~pad[1:-1, 1:-1, 2:]))
        return float(fz * (vy * vx) + fy * (vz * vx) + fx * (vz * vy))

    if not np.issubdtype(raw.dtype, np.integer):
        raise ValueError(
            f"mask_or_labels must be bool or integer dtype; got {raw.dtype}"
        )

    lbl3d = raw[np.newaxis, :, :] if is_2d else raw
    if 0 in lbl3d.shape:
        return {}
    unique_labels, _, areas, _, _, _, _ = _surface_areas_by_label(lbl3d, vz, vy, vx)
    return {int(lbl): float(area) for lbl, area in zip(unique_labels, areas, strict=False)}


def sphericity_3d(volume: float, surface_area: float) -> float:
    """Compute Wadell 3D sphericity `(pi^(1/3) * (6*V)^(2/3)) / S` clamped to `[0.0, 1.0]`."""
    vol = float(volume)
    area = float(surface_area)
    if not (math.isfinite(vol) and math.isfinite(area)) or vol <= 0.0 or area <= 0.0:
        return 0.0
    psi = (math.pi ** (1.0 / 3.0)) * ((6.0 * vol) ** (2.0 / 3.0)) / area
    return max(0.0, min(1.0, float(psi)))


@dataclass
class Morphology3DMeasurement:
    """Per-object 3D morphological and optional intensity descriptors."""

    label: int
    voxel_count: int
    volume: float
    surface_area: float
    sphericity: float
    equivalent_diameter: float
    compactness: float
    mean_intensity: float | None
    integrated_density: float | None
    bbox_zyx: tuple[int, int, int, int, int, int]


def analyze_morphology_3d(
    labels: np.ndarray | ImagePlus,
    intensity: np.ndarray | ImagePlus | None = None,
    *,
    voxel_size: tuple[float, ...] | list[float] | None = None,
) -> list[Morphology3DMeasurement]:
    """Compute 3D morphological and intensity descriptors for each positive label.

    When `voxel_size` is omitted (`None`) and `labels` (or `intensity`) is an
    `ImagePlus`, voxel spacing `(pixel_depth, pixel_height, pixel_width)` is taken
    from its `calibration`.
    """
    if isinstance(labels, ImagePlus):
        raw_lbl = _extract_single_3d_plane_volume(labels)
        is_2d = False
        effective_voxel_size: tuple[float, ...] | list[float] = (
            _voxel_size_from_image_plus(labels) if voxel_size is None else voxel_size
        )
    else:
        raw_lbl = np.asarray(labels)
        if raw_lbl.ndim == 2:
            is_2d = True
        elif raw_lbl.ndim == 3:
            is_2d = False
        else:
            raise ValueError(f"labels must be 2-D or 3-D; got shape {raw_lbl.shape}")
        if voxel_size is not None:
            effective_voxel_size = voxel_size
        elif isinstance(intensity, ImagePlus):
            vz_i, vy_i, vx_i = _voxel_size_from_image_plus(intensity)
            effective_voxel_size = (vy_i, vx_i) if is_2d else (vz_i, vy_i, vx_i)
        else:
            effective_voxel_size = (1.0, 1.0, 1.0)

    if raw_lbl.dtype == np.dtype(bool):
        lbl3d = (raw_lbl[np.newaxis, :, :] if is_2d else raw_lbl).astype(np.int32)
    elif np.issubdtype(raw_lbl.dtype, np.integer):
        lbl3d = raw_lbl[np.newaxis, :, :] if is_2d else raw_lbl
    else:
        raise ValueError(f"labels must have bool or integer dtype; got {raw_lbl.dtype}")

    vz, vy, vx = _normalize_voxel_size(effective_voxel_size, is_2d=is_2d)

    int3d: np.ndarray | None = None
    if intensity is not None:
        if isinstance(intensity, ImagePlus):
            raw_int = _extract_single_3d_plane_volume(intensity)
            if raw_int.shape != lbl3d.shape:
                raise ValueError(
                    f"intensity shape {raw_int.shape} does not match labels shape {lbl3d.shape}"
                )
            int3d = raw_int.astype(np.float64, copy=False)
        else:
            raw_int = np.asarray(intensity)
            if raw_int.shape != raw_lbl.shape:
                raise ValueError(
                    f"intensity shape {raw_int.shape} does not match labels shape {raw_lbl.shape}"
                )
            int3d = (raw_int[np.newaxis, :, :] if is_2d else raw_int).astype(
                np.float64, copy=False
            )

    if 0 in lbl3d.shape:
        return []

    unique_labels, counts, areas, zs, ys, xs, inv = _surface_areas_by_label(
        lbl3d, vz, vy, vx
    )
    n_obj = len(unique_labels)
    if n_obj == 0:
        return []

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

    val_sum: np.ndarray | None = None
    if int3d is not None:
        vals = int3d[zs, ys, xs]
        val_sum = np.bincount(inv, weights=vals, minlength=n_obj)

    voxel_vol = vz * vy * vx
    results: list[Morphology3DMeasurement] = []
    for idx in range(n_obj):
        vc = int(counts[idx])
        vol = float(vc * voxel_vol)
        sa = float(areas[idx])
        sph = sphericity_3d(vol, sa)
        eq_diam = ((6.0 * vol) / math.pi) ** (1.0 / 3.0) if vol > 0.0 else 0.0
        comp = (
            max(0.0, min(1.0, 36.0 * math.pi * (vol * vol) / (sa * sa * sa)))
            if vol > 0.0 and sa > 0.0
            else 0.0
        )
        if val_sum is not None:
            integ = float(val_sum[idx])
            mean_val: float | None = integ / float(vc)
            integ_val: float | None = integ
        else:
            mean_val = None
            integ_val = None

        results.append(
            Morphology3DMeasurement(
                label=int(unique_labels[idx]),
                voxel_count=vc,
                volume=vol,
                surface_area=sa,
                sphericity=sph,
                equivalent_diameter=float(eq_diam),
                compactness=float(comp),
                mean_intensity=mean_val,
                integrated_density=integ_val,
                bbox_zyx=(
                    int(min_z[idx]),
                    int(min_y[idx]),
                    int(min_x[idx]),
                    int(max_z[idx]) + 1,
                    int(max_y[idx]) + 1,
                    int(max_x[idx]) + 1,
                ),
            )
        )

    return results


def morphology_3d_to_results_table(
    measurements: list[Morphology3DMeasurement],
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Populate a `ResultsTable` with rows from `analyze_morphology_3d`."""
    table = ResultsTable() if rt is None else rt
    if rt is None:
        table.title = "Results"

    for m in measurements:
        table.increment_counter()
        table.add_value("label", float(m.label))
        table.add_value("voxel_count", float(m.voxel_count))
        table.add_value("volume", float(m.volume))
        table.add_value("surface_area", float(m.surface_area))
        table.add_value("sphericity", float(m.sphericity))
        table.add_value("equivalent_diameter", float(m.equivalent_diameter))
        table.add_value("compactness", float(m.compactness))
        table.add_value(
            "mean_intensity",
            math.nan if m.mean_intensity is None else float(m.mean_intensity),
        )
        table.add_value(
            "integrated_density",
            math.nan if m.integrated_density is None else float(m.integrated_density),
        )
        for col, bval in zip(
            ("bbox_z0", "bbox_y0", "bbox_x0", "bbox_z1", "bbox_y1", "bbox_x1"),
            m.bbox_zyx, strict=False
        ):
            table.add_value(col, float(bval))

    return table
