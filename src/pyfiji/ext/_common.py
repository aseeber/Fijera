"""NOT A TRANSCRIPTION — Shared internal helpers for Layer-B cleanroom extension modules (`pyfiji.ext`).

Consolidates duplicated zero-Qt utilities across `pyfiji.ext`:
- Packed `0xFFRRGGBB` RGB unpacking (`uint8`, `float64`, and BT.601 luminance)
- ImagePlus metadata cloning (calibration, LUTs, composite flags, slice labels, properties)
- Floating-point / integer / boolean dtype casting with rounding & clipping
- Common parameter validators (`validate_positive_finite`, `validate_voxel_size`)
- Lazy optional `scipy.ndimage` loader respecting test `sys.modules` blocks
"""
from __future__ import annotations

import importlib
import math
import sys
from collections.abc import Sequence
from typing import Any

import numpy as np

from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "cast_to_dtype",
    "copy_image_metadata",
    "scipy_ndimage",
    "unpack_rgb_float",
    "unpack_rgb_luminance",
    "unpack_rgb_uint8",
    "validate_positive_finite",
    "validate_voxel_size",
]


def scipy_ndimage() -> Any | None:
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


def unpack_rgb_uint8(arr: np.ndarray) -> np.ndarray:
    """Unpack packed `uint32` `0xFFRRGGBB` `(..., H, W)` into contiguous `(..., H, W, 3)` `uint8`."""
    if arr.dtype == np.uint32 and arr.ndim > 0 and arr.strides[-1] == arr.itemsize:
        bytes_view = arr.view(np.uint8).reshape(*arr.shape, 4)
        if sys.byteorder == "little":
            return np.ascontiguousarray(bytes_view[..., 2::-1])
        return np.ascontiguousarray(bytes_view[..., 1:4])
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.ascontiguousarray(np.stack((r, g, b), axis=-1))


def unpack_rgb_float(arr: np.ndarray) -> np.ndarray:
    """Unpack packed `uint32` `0xFFRRGGBB` `(..., H, W)` into `(..., H, W, 3)` `float64`."""
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.float64)
    g = ((u32 >> 8) & 0xFF).astype(np.float64)
    b = (u32 & 0xFF).astype(np.float64)
    return np.stack((r, g, b), axis=-1)


def unpack_rgb_luminance(arr: np.ndarray) -> np.ndarray:
    """Convert packed `uint32` `0xFFRRGGBB` `(..., H, W)` to Rec. 601 `float64` luminance."""
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.float64)
    g = ((u32 >> 8) & 0xFF).astype(np.float64)
    b = (u32 & 0xFF).astype(np.float64)
    return 0.299 * r + 0.587 * g + 0.114 * b


def cast_to_dtype(
    arr: np.ndarray,
    dtype: Any,
    *,
    bool_threshold: float | None = 0.5,
) -> np.ndarray:
    """Cast numeric values back to `dtype` with rounding and clipping for integers."""
    dt = np.dtype(dtype)
    if dt == np.dtype(bool):
        return arr != 0 if bool_threshold is None else arr >= bool_threshold
    if np.issubdtype(dt, np.integer):
        info = np.iinfo(dt)
        return np.clip(np.rint(arr), info.min, info.max).astype(dt)
    return arr.astype(dt)


def copy_image_metadata(
    src: ImagePlus,
    dst: ImagePlus,
    *,
    copy_luts: bool = True,
    preserve_slice_labels: bool = True,
) -> None:
    """Preserve calibration, LUTs, composite flags, slice labels, and properties on `dst`."""
    if src._calibration is not None:
        dst.set_calibration(src._calibration.copy())
    elif src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    if copy_luts:
        if src.luts:
            dst.luts = [Lut(lut.palette.copy(), min=lut.min, max=lut.max) for lut in src.luts]
            dst._color_model = Lut(
                dst.luts[0].palette.copy(), min=dst.luts[0].min, max=dst.luts[0].max
            )
        dst.composite = bool(src.composite)
        dst.display_mode = src.display_mode
        dst.custom_luts = bool(src.custom_luts)
        dst.signed_int = bool(src.signed_int)
    dst.open_as_hyperstack = bool(src.open_as_hyperstack)
    dst.dimensions_set = bool(src.dimensions_set)
    if preserve_slice_labels and src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for key, val in src.props.items():
        dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        for key, val in props.items():
            dst.set_property(key, val)


def validate_positive_finite(value: float, name: str) -> float:
    """Validate that `value` is finite and strictly positive, returning `float(value)`."""
    fval = float(value)
    if not math.isfinite(fval) or fval <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return fval


def validate_voxel_size(
    voxel_size: Sequence[float] | tuple[float, float, float],
) -> tuple[float, float, float]:
    """Validate a `(vz, vy, vx)` voxel spacing tuple of 3 finite positive floats."""
    if len(voxel_size) != 3:
        raise ValueError(
            f"voxel_size must be a 3-tuple (vz, vy, vx); got length {len(voxel_size)}"
        )
    vz, vy, vx = (float(voxel_size[0]), float(voxel_size[1]), float(voxel_size[2]))
    for val, axis in ((vz, "vz"), (vy, "vy"), (vx, "vx")):
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"voxel_size {axis} must be finite and > 0; got {val!r}")
    return (vz, vy, vx)
