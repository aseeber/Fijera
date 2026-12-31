"""NOT A TRANSCRIPTION — cleanroom Layer-B 3D volume resampling, orthogonal slicing, projection, oblique reslicing, and 2D–5D hyperstack operations.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `resample_volume_3d`: separable 3D trilinear (`order=1`) and nearest-neighbor (`order=0`)
    resampling for `(Z, Y, X)` arrays and calibrated `ImagePlus` stacks.
  * `make_isotropic_3d`: resamples anisotropic 3D volumes to isotropic voxel spacing while
    updating `Calibration`.
  * `extract_ortho_slices` and `compose_ortho_view`: extracts `OrthoSlices` (`xy`, `xz`, `yz`)
    and builds a composite 2D orthogonal-views layout with optional crosshairs.
  * `project_volume_3d`: 3D angled rotation and ray projection (`max`, `mean`, `sum`, `min`,
    `std`) around `"x"`, `"y"`, or `"z"`.
  * `depth_coded_projection`: Z-depth color-coded RGB projections across pure-NumPy colormaps
    (`"fire"`, `"viridis"`, `"rainbow"`, `"cyan_magenta"`, `"cool"`).
  * `reslice_oblique_3d`: arbitrary oblique plane extraction via orthonormal basis construction
    and 3D interpolation.
  * `image_to_numpy_axes` and `numpy_to_image_axes`: axis-aware 2D–5D NumPy <-> `ImagePlus`
    conversion with calibration, channel names, and `CompositeImage` LUT colors.
  * `split_channels`, `merge_channels`, `slice_hyperstack`, and `project_hyperstack`:
    Pythonic non-destructive hyperstack & multi-channel operations.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import pathlib
import shutil
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext._common import (
    cast_to_dtype as _cast_to_dtype,
    copy_image_metadata as _duplicate_image_metadata,
    unpack_rgb_luminance as _rgb_to_luminance,
    unpack_rgb_uint8 as _unpack_rgb_stack,
)
from pyfiji.ext.readers import (
    _apply_channel_names,
    _coerce_pixel_array,
    _normalize_axes_to_tzcyx,
    _normalize_unit,
)
from pyfiji.ij1 import color_processor, composite_image, float_processor
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.composite_image import (
    COLOR,
    COLORS,
    COMPOSITE,
    GRAYSCALE,
    MAX_CHANNELS,
    lut_from_color,
    wrap as wrap_composite,
)
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
    PlaneSource,
)
from pyfiji.ij1.lut import Lut, grayscale

__all__ = [
    "OrthoSlices",
    "apply_tiled",
    "compose_ortho_view",
    "depth_coded_projection",
    "extract_ortho_slices",
    "image_to_numpy_axes",
    "make_isotropic_3d",
    "merge_channels",
    "numpy_to_image_axes",
    "project_hyperstack",
    "project_volume_3d",
    "resample_volume_3d",
    "reslice_oblique_3d",
    "slice_hyperstack",
    "split_channels",
]

_VALID_BORDER_MODES = ("edge", "nearest", "constant", "reflect", "mirror", "wrap")
_VALID_AXES = ("x", "y", "z")
_VALID_PROJ_MODES = ("max", "mean", "sum", "min", "std")
_VALID_DEPTH_MODES = ("max", "mean", "sum")

_COLORMAP_STOPS: dict[str, tuple[np.ndarray, np.ndarray]] = {
    "fire": (
        np.array([0.0, 0.25, 0.55, 0.8, 1.0], dtype=np.float64),
        np.array(
            [
                [80.0, 0.0, 180.0],
                [190.0, 15.0, 100.0],
                [245.0, 75.0, 10.0],
                [255.0, 185.0, 0.0],
                [255.0, 255.0, 170.0],
            ],
            dtype=np.float64,
        ),
    ),
    "viridis": (
        np.array([0.0, 0.25, 0.5, 0.75, 1.0], dtype=np.float64),
        np.array(
            [
                [68.0, 1.0, 84.0],
                [59.0, 82.0, 139.0],
                [33.0, 145.0, 140.0],
                [94.0, 201.0, 98.0],
                [253.0, 231.0, 37.0],
            ],
            dtype=np.float64,
        ),
    ),
    "rainbow": (
        np.array([0.0, 0.25, 0.5, 0.75, 1.0], dtype=np.float64),
        np.array(
            [
                [0.0, 0.0, 255.0],
                [0.0, 255.0, 255.0],
                [0.0, 255.0, 0.0],
                [255.0, 255.0, 0.0],
                [255.0, 0.0, 0.0],
            ],
            dtype=np.float64,
        ),
    ),
    "cyan_magenta": (
        np.array([0.0, 0.5, 1.0], dtype=np.float64),
        np.array(
            [
                [0.0, 255.0, 255.0],
                [180.0, 180.0, 255.0],
                [255.0, 0.0, 255.0],
            ],
            dtype=np.float64,
        ),
    ),
    "cool": (
        np.array([0.0, 0.5, 1.0], dtype=np.float64),
        np.array(
            [
                [0.0, 255.0, 255.0],
                [80.0, 128.0, 255.0],
                [255.0, 0.0, 255.0],
            ],
            dtype=np.float64,
        ),
    ),
}


@dataclass
class OrthoSlices:
    """Orthogonal 2D slices extracted from a 3D volume at `(z_index, y_index, x_index)`."""

    xy: np.ndarray
    xz: np.ndarray
    yz: np.ndarray
    z_index: int
    y_index: int
    x_index: int


def _validate_int_scalar(value: Any, name: str, *, minimum: int = 0) -> int:
    """Validate an integer parameter, rejecting booleans and values below `minimum`."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}; got {value!r}")
    iv = int(value)
    if iv < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {value!r}")
    return iv


def _validate_float_scalar(
    value: Any,
    name: str,
    *,
    strictly_positive: bool = False,
) -> float:
    """Validate a finite float parameter, rejecting booleans."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.number)):
        raise ValueError(f"{name} must be a finite number; got {value!r}")
    fv = float(value)
    if not math.isfinite(fv):
        raise ValueError(f"{name} must be finite; got {value!r}")
    if strictly_positive and fv <= 0.0:
        raise ValueError(f"{name} must be > 0; got {value!r}")
    return fv


def _validate_triplet_floats(
    vals: Any,
    name: str,
    *,
    strictly_positive: bool = False,
) -> tuple[float, float, float]:
    """Validate a 3-element tuple/sequence of finite floats."""
    if isinstance(vals, (str, bytes)) or not hasattr(vals, "__len__") or len(vals) != 3:
        raise ValueError(f"{name} must be a 3-element sequence; got {vals!r}")
    return (
        _validate_float_scalar(vals[0], f"{name}[0]", strictly_positive=strictly_positive),
        _validate_float_scalar(vals[1], f"{name}[1]", strictly_positive=strictly_positive),
        _validate_float_scalar(vals[2], f"{name}[2]", strictly_positive=strictly_positive),
    )


def _validate_triplet_ints(vals: Any, name: str, *, minimum: int = 1) -> tuple[int, int, int]:
    """Validate a 3-element tuple/sequence of integers >= `minimum`."""
    if isinstance(vals, (str, bytes)) or not hasattr(vals, "__len__") or len(vals) != 3:
        raise ValueError(f"{name} must be a 3-element sequence; got {vals!r}")
    return (
        _validate_int_scalar(vals[0], f"{name}[0]", minimum=minimum),
        _validate_int_scalar(vals[1], f"{name}[1]", minimum=minimum),
        _validate_int_scalar(vals[2], f"{name}[2]", minimum=minimum),
    )


def _validate_order(order: Any) -> int:
    """Validate interpolation order (0 = nearest, 1 = trilinear)."""
    if isinstance(order, (bool, np.bool_)) or not isinstance(order, (int, np.integer)):
        raise ValueError(f"order must be 0 or 1; got {order!r}")
    iv = int(order)
    if iv not in (0, 1):
        raise ValueError(f"order must be 0 or 1; got {order!r}")
    return iv


def _validate_border_mode(mode: Any) -> str:
    """Validate boundary handling mode."""
    if not isinstance(mode, str) or mode not in _VALID_BORDER_MODES:
        raise ValueError(
            f"mode must be one of {_VALID_BORDER_MODES}; got {mode!r}"
        )
    return mode


def _validate_3d_array(volume: Any) -> np.ndarray:
    """Validate that `volume` converts to a non-empty 3D `(Z, Y, X)` numpy array."""
    arr = np.asarray(volume)
    if arr.ndim != 3:
        raise ValueError(f"Expected a 3-D (Z, Y, X) array; got shape {arr.shape}")
    if 0 in arr.shape:
        raise ValueError(f"Volume dimensions must all be > 0; got shape {arr.shape}")
    return arr


_LENGTH_IN_PM = {
    "pm": 1, "Å": 100, "nm": 1_000, "µm": 1_000_000,
    "mm": 10**9, "cm": 10**10, "m": 10**12, "km": 10**15,
    "in": 25_400_000_000, "inch": 25_400_000_000,
}
_Z_SLICE_PROPERTY = "PyFiji.ZSlice"


def _has_spatial_z(imp: ImagePlus) -> bool:
    """A single plane can still represent a voxel layer cut from a volume."""
    return (
        imp.n_slices > 1
        or imp.calibration.z_origin != 0
        or bool(imp.get_property(_Z_SLICE_PROPERTY))
    )


def _spatial_calibration(
    cal: Calibration, *, z_active: bool,
) -> tuple[tuple[float, float, float], str]:
    """Return ZYX sizes in the normalized X unit for single-unit consumers."""
    unit = _normalize_unit(cal.get_x_unit())

    def in_x_unit(axis: str, axis_unit: str, size: float) -> float:
        source = _normalize_unit(axis_unit)
        if source == unit:
            return float(size)
        if source not in _LENGTH_IN_PM or unit not in _LENGTH_IN_PM:
            if axis == "Z" and not z_active:
                return 1.0
            raise ValueError(f"Incompatible spatial units: X={unit!r}, {axis}={source!r}")
        return float(size) * (_LENGTH_IN_PM[source] / _LENGTH_IN_PM[unit])

    height = in_x_unit("Y", cal.get_y_unit(), cal.pixel_height)
    depth = in_x_unit("Z", cal.get_z_unit(), cal.pixel_depth)
    return (depth, height, float(cal.pixel_width)), unit


def _calibration_spacing(imp: ImagePlus) -> tuple[float, float, float]:
    """Read `(pixel_depth, pixel_height, pixel_width)` in X's unit from `imp.calibration`."""
    cal = imp.calibration
    raw_dz = _validate_float_scalar(cal.pixel_depth, "pixel_depth", strictly_positive=True)
    raw_dy = _validate_float_scalar(cal.pixel_height, "pixel_height", strictly_positive=True)
    raw_dx = _validate_float_scalar(cal.pixel_width, "pixel_width", strictly_positive=True)
    z_active = _has_spatial_z(imp)
    if (
        _normalize_unit(cal.get_y_unit()) == _normalize_unit(cal.get_x_unit())
        and _normalize_unit(cal.get_z_unit()) == _normalize_unit(cal.get_x_unit())
    ):
        return (raw_dz, raw_dy, raw_dx)
    (dz, dy, dx), _ = _spatial_calibration(cal, z_active=z_active)
    dz = _validate_float_scalar(dz, "pixel_depth", strictly_positive=True)
    dy = _validate_float_scalar(dy, "pixel_height", strictly_positive=True)
    dx = _validate_float_scalar(dx, "pixel_width", strictly_positive=True)
    return (dz, dy, dx)


def _resolve_spacing(
    volume: np.ndarray | ImagePlus,
    voxel_size: tuple[float, float, float] | None,
) -> tuple[float, float, float]:
    """Resolve `(dz, dy, dx)` from explicit `voxel_size` or `ImagePlus.calibration`."""
    if voxel_size is not None:
        return _validate_triplet_floats(voxel_size, "voxel_size", strictly_positive=True)
    if isinstance(volume, ImagePlus):
        return _calibration_spacing(volume)
    return (1.0, 1.0, 1.0)


def _build_output_image_plus(
    src: ImagePlus,
    out_arr: np.ndarray,
    title_prefix: str,
    *,
    image_type: int | None = None,
    pixel_depth: float | None = None,
    pixel_height: float | None = None,
    pixel_width: float | None = None,
    preserve_slice_labels: bool = True,
) -> ImagePlus:
    """Create a result `ImagePlus` preserving metadata and updating spacing when provided."""
    title = f"{title_prefix}_{src.title}" if src.title else title_prefix
    out_type = src.image_type if image_type is None else image_type
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=out_type)
    _duplicate_image_metadata(
        src, out_imp, preserve_slice_labels=preserve_slice_labels
    )
    if image_type is not None and image_type != src.image_type:
        out_imp.luts = [grayscale()]
        out_imp._color_model = Lut(out_imp.luts[0].palette.copy())
    cal = out_imp.calibration
    if pixel_depth is not None:
        cal.pixel_depth = float(pixel_depth)
        cal.set_z_unit(None)
    if pixel_height is not None:
        cal.pixel_height = float(pixel_height)
        cal.set_y_unit(None)
    if pixel_width is not None:
        cal.pixel_width = float(pixel_width)
    return out_imp


def _map_1d_indices(
    indices: np.ndarray,
    size: int,
    mode: str,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Map integer indices along one axis of length `size` according to `mode`."""
    if mode == "constant":
        valid = (indices >= 0) & (indices < size)
        return np.clip(indices, 0, size - 1), valid
    if mode in ("edge", "nearest"):
        return np.clip(indices, 0, size - 1), None
    if mode == "wrap":
        return np.mod(indices, size), None
    if mode == "reflect":
        if size == 1:
            return np.zeros_like(indices), None
        period = 2 * size
        mod = np.mod(indices, period)
        return np.where(mod < size, mod, period - 1 - mod), None
    if mode == "mirror":
        if size == 1:
            return np.zeros_like(indices), None
        period = 2 * (size - 1)
        mod = np.mod(indices, period)
        return np.where(mod < size, mod, period - mod), None
    raise ValueError(f"Unsupported boundary mode: {mode!r}")


def _resample_1d_axis(
    data: np.ndarray,
    axis: int,
    out_size: int,
    order: int,
    mode: str,
    cval: float,
) -> np.ndarray:
    """Resample `data` along `axis` to `out_size` using voxel-center coordinate mapping."""
    in_size = data.shape[axis]
    if out_size == in_size:
        return data

    coords = (np.arange(out_size, dtype=np.float64) + 0.5) * (
        float(in_size) / float(out_size)
    ) - 0.5

    bcast_shape = [1] * data.ndim
    bcast_shape[axis] = out_size

    if order == 0:
        idx = np.rint(coords).astype(np.intp)
        mapped, valid = _map_1d_indices(idx, in_size, mode)
        res = np.take(data, mapped, axis=axis)
        if valid is not None:
            res = np.where(valid.reshape(bcast_shape), res, float(cval))
        return res

    idx0 = np.floor(coords).astype(np.intp)
    frac = coords - idx0
    idx1 = idx0 + 1

    m0, v0_mask = _map_1d_indices(idx0, in_size, mode)
    m1, v1_mask = _map_1d_indices(idx1, in_size, mode)

    val0 = np.take(data, m0, axis=axis)
    val1 = np.take(data, m1, axis=axis)

    if v0_mask is not None:
        val0 = np.where(v0_mask.reshape(bcast_shape), val0, float(cval))
    if v1_mask is not None:
        val1 = np.where(v1_mask.reshape(bcast_shape), val1, float(cval))

    w1 = frac.reshape(bcast_shape)
    w0 = 1.0 - w1
    exact = (frac == 0.0).reshape(bcast_shape)
    return np.where(exact, val0, w0 * val0 + w1 * val1)


def _resample_3d_array(
    arr: np.ndarray,
    out_shape: tuple[int, int, int],
    *,
    order: int,
    mode: str,
    cval: float,
) -> np.ndarray:
    """Resample a 3D `(Z, Y, X)` numpy array to `out_shape` preserving `arr.dtype`."""
    if arr.shape == out_shape:
        return arr.copy()

    work = arr.astype(np.float64, copy=False)
    oz, oy, ox = out_shape
    # Resample smallest-ratio / shrinking axes before expanding axes where possible.
    axis_order = sorted(
        ((0, oz), (1, oy), (2, ox)),
        key=lambda item: float(item[1]) / float(arr.shape[item[0]]),
    )
    for ax, target_len in axis_order:
        work = _resample_1d_axis(work, ax, target_len, order, mode, cval)

    return _cast_to_dtype(work, arr.dtype)


def resample_volume_3d(
    volume: np.ndarray | ImagePlus,
    *,
    scale_factors: tuple[float, float, float] | None = None,
    output_shape: tuple[int, int, int] | None = None,
    target_spacing: tuple[float, float, float] | None = None,
    order: int = 1,
    mode: str = "edge",
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Pure-NumPy 3D trilinear (`order=1`) or nearest (`order=0`) resampling.

    Specify exactly one of `scale_factors`, `output_shape`, or `target_spacing`.
    When `volume` is an `ImagePlus`, updates `Calibration` (`pixel_depth`, `pixel_height`,
    `pixel_width`) inversely with the applied scale factors while preserving metadata.
    """
    interp_order = _validate_order(order)
    border_mode = _validate_border_mode(mode)
    fill_cval = _validate_float_scalar(cval, "cval")

    n_specs = (
        (scale_factors is not None)
        + (output_shape is not None)
        + (target_spacing is not None)
    )
    if n_specs != 1:
        raise ValueError(
            "Specify exactly one of scale_factors, output_shape, or target_spacing"
        )

    if isinstance(volume, ImagePlus):
        nT, nZ, nC, h, w = volume.planes.shape
        if nZ == 0 or h == 0 or w == 0:
            raise ValueError(f"ImagePlus has empty spatial dimensions: {volume.planes.shape}")
        in_shape = (nZ, h, w)
        dz, dy, dx = _calibration_spacing(volume)
    else:
        arr = _validate_3d_array(volume)
        in_shape = arr.shape
        dz, dy, dx = (1.0, 1.0, 1.0)

    if scale_factors is not None:
        sz, sy, sx = _validate_triplet_floats(
            scale_factors, "scale_factors", strictly_positive=True
        )
        oz = max(1, int(round(in_shape[0] * sz)))
        oy = max(1, int(round(in_shape[1] * sy)))
        ox = max(1, int(round(in_shape[2] * sx)))
        out_shape = (oz, oy, ox)
        new_spacing = (dz / sz, dy / sy, dx / sx)
    elif output_shape is not None:
        oz, oy, ox = _validate_triplet_ints(output_shape, "output_shape", minimum=1)
        out_shape = (oz, oy, ox)
        sz = float(oz) / float(in_shape[0])
        sy = float(oy) / float(in_shape[1])
        sx = float(ox) / float(in_shape[2])
        new_spacing = (dz / sz, dy / sy, dx / sx)
    else:
        tz, ty, tx = _validate_triplet_floats(
            target_spacing, "target_spacing", strictly_positive=True
        )
        sz, sy, sx = dz / tz, dy / ty, dx / tx
        oz = max(1, int(round(in_shape[0] * sz)))
        oy = max(1, int(round(in_shape[1] * sy)))
        ox = max(1, int(round(in_shape[2] * sx)))
        out_shape = (oz, oy, ox)
        new_spacing = (tz, ty, tx)

    if not isinstance(volume, ImagePlus):
        return _resample_3d_array(
            arr, out_shape, order=interp_order, mode=border_mode, cval=fill_cval
        )

    is_rgb = volume.image_type == COLOR_RGB
    out_dtype = np.dtype(volume.planes.dtype)
    out_arr = np.empty((nT, out_shape[0], nC, out_shape[1], out_shape[2]), dtype=out_dtype)

    for t in range(nT):
        for c in range(nC):
            vol3d = np.stack([volume.planes.plane(t, z, c) for z in range(nZ)], axis=0)
            if not is_rgb:
                out_arr[t, :, c] = _resample_3d_array(
                    vol3d,
                    out_shape,
                    order=interp_order,
                    mode=border_mode,
                    cval=fill_cval,
                )
            else:
                rgb_vol = _unpack_rgb_stack(vol3d)
                ch_res = [
                    _resample_3d_array(
                        rgb_vol[..., ch],
                        out_shape,
                        order=interp_order,
                        mode=border_mode,
                        cval=fill_cval,
                    )
                    for ch in range(3)
                ]
                packed_rgb = np.stack(ch_res, axis=-1)
                for z_out in range(out_shape[0]):
                    out_arr[t, z_out, c] = color_processor.pack_rgb(packed_rgb[z_out])

    return _build_output_image_plus(
        volume,
        out_arr,
        "Resampled",
        pixel_depth=new_spacing[0],
        pixel_height=new_spacing[1],
        pixel_width=new_spacing[2],
        preserve_slice_labels=(out_shape[0] == nZ),
    )


def make_isotropic_3d(
    volume: np.ndarray | ImagePlus,
    *,
    voxel_size: tuple[float, float, float] | None = None,
    target_voxel_size: float | None = None,
    order: int = 1,
) -> np.ndarray | ImagePlus:
    """Resample an anisotropic 3D volume to isotropic voxel spacing `target_voxel_size`.

    Reads `(pixel_depth, pixel_height, pixel_width)` from `ImagePlus.calibration` when
    `voxel_size` is `None`. Defaults `target_voxel_size` to `min(dz, dy, dx)` and sets
    output `Calibration` spacing to `(target, target, target)`.
    """
    interp_order = _validate_order(order)
    dz, dy, dx = _resolve_spacing(volume, voxel_size)

    if target_voxel_size is None:
        target = min(dz, dy, dx)
    else:
        target = _validate_float_scalar(
            target_voxel_size, "target_voxel_size", strictly_positive=True
        )

    scale = (dz / target, dy / target, dx / target)
    res = resample_volume_3d(
        volume,
        scale_factors=scale,
        order=interp_order,
        mode="edge",
    )
    if isinstance(res, ImagePlus):
        cal = res.calibration
        cal.pixel_depth = float(target)
        cal.pixel_height = float(target)
        cal.pixel_width = float(target)
        cal.set_y_unit(None)
        cal.set_z_unit(None)
    return res


def _extract_scalar_or_rgb_stack(imp: ImagePlus) -> tuple[np.ndarray, bool]:
    """Extract `(Z, Y, X)` stack for `(t=0, c=0)` of an `ImagePlus`."""
    nT, nZ, nC, h, w = imp.planes.shape
    if nT != 1 or nC != 1:
        raise ValueError(
            f"Expected single-channel single-frame 3D stack (nT=1, nC=1); got shape {imp.planes.shape}"
        )
    if nZ == 0 or h == 0 or w == 0:
        raise ValueError(f"ImagePlus has empty spatial dimensions: {imp.planes.shape}")
    vol = np.stack([imp.planes.plane(0, z, 0) for z in range(nZ)], axis=0)
    return vol, (imp.image_type == COLOR_RGB)


def _prepare_volume_and_position(
    volume: np.ndarray | ImagePlus,
    *,
    position: tuple[int, int, int] | None,
    isotropic: bool,
    voxel_size: tuple[float, float, float] | None,
) -> tuple[np.ndarray, int, int, int, tuple[float, float, float], bool]:
    """Optionally resample to isotropic spacing and resolve `(z_idx, y_idx, x_idx)`."""
    if isinstance(volume, ImagePlus):
        raw_vol, is_rgb = _extract_scalar_or_rgb_stack(volume)
    else:
        raw_vol = _validate_3d_array(volume)
        is_rgb = False

    in_z, in_y, in_x = raw_vol.shape
    dz, dy, dx = _resolve_spacing(volume, voxel_size)

    if position is not None:
        pz, py, px = _validate_triplet_ints(position, "position", minimum=0)
        if pz >= in_z or py >= in_y or px >= in_x:
            raise IndexError(
                f"position {(pz, py, px)} out of bounds for volume shape {(in_z, in_y, in_x)}"
            )
    else:
        pz, py, px = in_z // 2, in_y // 2, in_x // 2

    if isotropic:
        iso_out = make_isotropic_3d(volume, voxel_size=(dz, dy, dx), order=1)
        if isinstance(iso_out, ImagePlus):
            work_vol, _ = _extract_scalar_or_rgb_stack(iso_out)
            out_spacing = _calibration_spacing(iso_out)
        else:
            work_vol = iso_out
            target = min(dz, dy, dx)
            out_spacing = (target, target, target)
        out_z, out_y, out_x = work_vol.shape
        if position is None:
            zi, yi, xi = out_z // 2, out_y // 2, out_x // 2
        else:
            zi = int(np.clip(round((pz + 0.5) * (out_z / in_z) - 0.5), 0, out_z - 1))
            yi = int(np.clip(round((py + 0.5) * (out_y / in_y) - 0.5), 0, out_y - 1))
            xi = int(np.clip(round((px + 0.5) * (out_x / in_x) - 0.5), 0, out_x - 1))
        return work_vol, zi, yi, xi, out_spacing, is_rgb

    return raw_vol, pz, py, px, (dz, dy, dx), is_rgb


def extract_ortho_slices(
    volume: np.ndarray | ImagePlus,
    *,
    position: tuple[int, int, int] | None = None,
    isotropic: bool = False,
    voxel_size: tuple[float, float, float] | None = None,
) -> OrthoSlices:
    """Extract orthogonal `xy` `(H, W)`, `xz` `(Z, W)`, and `yz` `(H, Z)` slices at `position`."""
    vol, zi, yi, xi, _, _ = _prepare_volume_and_position(
        volume,
        position=position,
        isotropic=isotropic,
        voxel_size=voxel_size,
    )
    xy = vol[zi, :, :].copy()
    xz = vol[:, yi, :].copy()
    yz = vol[:, :, xi].T.copy()
    return OrthoSlices(
        xy=xy,
        xz=xz,
        yz=yz,
        z_index=zi,
        y_index=yi,
        x_index=xi,
    )


def _resolve_crosshair_value(vol: np.ndarray, *, is_rgb: bool) -> Any:
    """Choose a contrasting crosshair value for scalar or packed RGB volumes."""
    if is_rgb:
        return np.uint32(0xFFFFFF00)
    if vol.dtype == np.dtype(bool):
        bmin = bool(np.min(vol))
        bmax = bool(np.max(vol))
        return (not bmin) if bmin == bmax else True
    if vol.dtype == np.dtype(np.uint8):
        u_min = int(np.min(vol))
        u_max = int(np.max(vol))
        return 0 if (u_min == 255 and u_max == 255) else 255
    if np.issubdtype(vol.dtype, np.integer):
        info = np.iinfo(vol.dtype)
        i_min = int(np.min(vol))
        i_max = int(np.max(vol))
        if i_max == i_min:
            return 1 if i_min == 0 else 0
        if i_max > 0:
            return min(info.max, max(1, int(round(i_max * 1.25))))
        return info.max
    vmin_f = float(np.min(vol))
    vmax_f = float(np.max(vol))
    if vmax_f > vmin_f:
        return vmax_f
    return 1.0 if vmin_f == 0.0 else 0.0


def compose_ortho_view(
    volume: np.ndarray | ImagePlus,
    *,
    position: tuple[int, int, int] | None = None,
    gap: int = 4,
    crosshair: bool = True,
    isotropic: bool = True,
    voxel_size: tuple[float, float, float] | None = None,
    gap_value: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Compose a 2D orthogonal-view layout placing `xy` (top-left), `yz` (top-right), and `xz` (bottom-left)."""
    gap_i = _validate_int_scalar(gap, "gap", minimum=0)
    fill_gap = _validate_float_scalar(gap_value, "gap_value")

    vol, zi, yi, xi, out_spacing, is_rgb = _prepare_volume_and_position(
        volume,
        position=position,
        isotropic=isotropic,
        voxel_size=voxel_size,
    )
    depth_z, height_h, width_w = vol.shape
    xy = vol[zi, :, :]
    xz = vol[:, yi, :]
    yz = vol[:, :, xi].T

    total_h = height_h + gap_i + depth_z
    total_w = width_w + gap_i + depth_z

    if is_rgb:
        g_byte = int(np.clip(round(fill_gap), 0, 255))
        packed_gap = np.uint32(0xFF000000 | (g_byte << 16) | (g_byte << 8) | g_byte)
        canvas = np.full((total_h, total_w), packed_gap, dtype=np.uint32)
    else:
        cast_gap = _cast_to_dtype(np.array(fill_gap, dtype=np.float64), vol.dtype)
        canvas = np.full((total_h, total_w), cast_gap, dtype=vol.dtype)

    y_off = height_h + gap_i
    x_off = width_w + gap_i

    canvas[0:height_h, 0:width_w] = xy
    canvas[0:height_h, x_off : x_off + depth_z] = yz
    canvas[y_off : y_off + depth_z, 0:width_w] = xz

    if crosshair:
        ch_val = _resolve_crosshair_value(vol, is_rgb=is_rgb)
        # XY panel crosshairs
        canvas[yi, 0:width_w] = ch_val
        canvas[0:height_h, xi] = ch_val
        # YZ panel crosshairs
        canvas[yi, x_off : x_off + depth_z] = ch_val
        canvas[0:height_h, x_off + zi] = ch_val
        # XZ panel crosshairs
        canvas[y_off + zi, 0:width_w] = ch_val
        canvas[y_off : y_off + depth_z, xi] = ch_val

    if isinstance(volume, ImagePlus):
        return _build_output_image_plus(
            volume,
            canvas[np.newaxis, np.newaxis, np.newaxis, :, :],
            "OrthoView",
            pixel_depth=1.0,
            pixel_height=out_spacing[1],
            pixel_width=out_spacing[2],
            preserve_slice_labels=False,
        )
    return canvas


def _sample_volume_points(
    vol_f: np.ndarray,
    zc: np.ndarray,
    yc: np.ndarray,
    xc: np.ndarray,
    *,
    order: int,
    cval: float = 0.0,
    return_mask: bool = False,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Evaluate 3D trilinear or nearest-neighbor interpolation at `(zc, yc, xc)`."""
    depth_z, height_h, width_w = vol_f.shape
    tol = 1e-9
    in_bounds = (
        (zc >= -tol)
        & (zc <= (depth_z - 1) + tol)
        & (yc >= -tol)
        & (yc <= (height_h - 1) + tol)
        & (xc >= -tol)
        & (xc <= (width_w - 1) + tol)
    )

    if order == 0:
        iz = np.clip(np.rint(zc).astype(np.intp), 0, depth_z - 1)
        iy = np.clip(np.rint(yc).astype(np.intp), 0, height_h - 1)
        ix = np.clip(np.rint(xc).astype(np.intp), 0, width_w - 1)
        vals = vol_f[iz, iy, ix]
        if not np.all(in_bounds):
            vals = np.where(in_bounds, vals, float(cval))
        return vals, (in_bounds if return_mask else None)

    zc_c = np.clip(zc, 0.0, float(depth_z - 1))
    yc_c = np.clip(yc, 0.0, float(height_h - 1))
    xc_c = np.clip(xc, 0.0, float(width_w - 1))

    z0 = np.floor(zc_c).astype(np.intp)
    y0 = np.floor(yc_c).astype(np.intp)
    x0 = np.floor(xc_c).astype(np.intp)

    z1 = np.minimum(z0 + 1, depth_z - 1)
    y1 = np.minimum(y0 + 1, height_h - 1)
    x1 = np.minimum(x0 + 1, width_w - 1)

    fz = zc_c - z0
    fy = yc_c - y0
    fx = xc_c - x0

    wz0 = 1.0 - fz
    wy0 = 1.0 - fy
    wx0 = 1.0 - fx

    c000 = vol_f[z0, y0, x0]
    c001 = vol_f[z0, y0, x1]
    c010 = vol_f[z0, y1, x0]
    c011 = vol_f[z0, y1, x1]
    c100 = vol_f[z1, y0, x0]
    c101 = vol_f[z1, y0, x1]
    c110 = vol_f[z1, y1, x0]
    c111 = vol_f[z1, y1, x1]

    c00 = wx0 * c000 + fx * c001
    c01 = wx0 * c010 + fx * c011
    c10 = wx0 * c100 + fx * c101
    c11 = wx0 * c110 + fx * c111

    c0 = wy0 * c00 + fy * c01
    c1 = wy0 * c10 + fy * c11

    vals = wz0 * c0 + fz * c1
    if not np.all(in_bounds):
        vals = np.where(in_bounds, vals, float(cval))
    return vals, (in_bounds if return_mask else None)


def _rotation_matrix_zyx(axis: str, angle_rad: float) -> np.ndarray:
    """Return 3x3 inverse rotation matrix mapping rotated `(z', y', x')` to `(z, y, x)`."""
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    if axis == "y":
        return np.array(
            [
                [c, 0.0, s],
                [0.0, 1.0, 0.0],
                [-s, 0.0, c],
            ],
            dtype=np.float64,
        )
    if axis == "x":
        return np.array(
            [
                [c, s, 0.0],
                [-s, c, 0.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
    return np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, c, s],
            [0.0, -s, c],
        ],
        dtype=np.float64,
    )


def _project_scalar_volume_3d(
    vol: np.ndarray,
    *,
    angle_deg: float,
    axis: str,
    mode: str,
    spacing: tuple[float, float, float],
    order: int,
) -> np.ndarray:
    """Project a single 3D `(Z, Y, X)` scalar volume at an angle around `axis`."""
    depth_z, height_h, width_w = vol.shape
    dz, dy, dx = spacing
    step = min(dz, dy, dx)

    phys_ext = np.array(
        [
            float(depth_z) * dz,
            float(height_h) * dy,
            float(width_w) * dx,
        ],
        dtype=np.float64,
    )
    center_idx = np.array(
        [
            0.5 * float(depth_z - 1),
            0.5 * float(height_h - 1),
            0.5 * float(width_w - 1),
        ],
        dtype=np.float64,
    )

    rad = math.radians(angle_deg)
    rot_inv = _rotation_matrix_zyx(axis, rad)
    # Forward extent of the rotated cuboid along (z', y', x') axes
    rot_ext = np.abs(rot_inv.T) @ phys_ext

    # At exact cardinal multiples with uniform spacing, align grid with integer voxel count
    n_rays_z = max(1, int(round(rot_ext[0] / step)))
    out_h = max(1, int(round(rot_ext[1] / step)))
    out_w = max(1, int(round(rot_ext[2] / step)))

    # Fast exact path when angle is a multiple of 360 deg and spacing is uniform
    if abs(angle_deg % 360.0) < 1e-12 and math.isclose(dz, dy) and math.isclose(dy, dx):
        vol_f = vol.astype(np.float64, copy=False)
        if mode == "max":
            return np.max(vol, axis=0).copy()
        if mode == "min":
            return np.min(vol, axis=0).copy()
        if mode == "sum":
            return np.sum(vol_f, axis=0)
        if mode == "mean":
            return np.mean(vol_f, axis=0)
        return np.std(vol_f, axis=0)

    zp_coords = (np.arange(n_rays_z, dtype=np.float64) - 0.5 * (n_rays_z - 1)) * step
    yp_coords = (np.arange(out_h, dtype=np.float64) - 0.5 * (out_h - 1)) * step
    xp_coords = (np.arange(out_w, dtype=np.float64) - 0.5 * (out_w - 1)) * step

    inv_dz = 1.0 / dz
    inv_dy = 1.0 / dy
    inv_dx = 1.0 / dx
    tol = 1e-9

    if axis == "y":
        iy_1d = yp_coords * inv_dy + center_idx[1]
        y_in = (iy_1d >= -tol) & (iy_1d <= (height_h - 1) + tol)
        y_idx_out = np.flatnonzero(y_in)
        if y_idx_out.size == 0:
            if mode in ("max", "min"):
                return _cast_to_dtype(np.zeros((out_h, out_w), dtype=np.float64), vol.dtype)
            return np.zeros((out_h, out_w), dtype=np.float64)

        if order == 0:
            iy_nn = np.clip(np.rint(iy_1d[y_idx_out]).astype(np.intp), 0, height_h - 1)
            vol_y = vol[:, iy_nn, :].astype(np.float64, copy=False)
        else:
            yc = np.clip(iy_1d[y_idx_out], 0.0, float(height_h - 1))
            if y_idx_out.size == height_h and np.allclose(
                yc, np.arange(height_h, dtype=np.float64), rtol=0.0, atol=1e-12
            ):
                vol_y = vol.astype(np.float64, copy=False)
            else:
                y0 = np.floor(yc).astype(np.intp)
                y1 = np.minimum(y0 + 1, height_h - 1)
                fy = (yc - y0)[None, :, None]
                vol_y = (1.0 - fy) * vol[:, y0, :] + fy * vol[:, y1, :]

        # Store as (depth_z, width_w, n_y_in) contiguous so vol_zx[z, x] is a contiguous 1D slice.
        vol_zx = np.ascontiguousarray(np.transpose(vol_y, (0, 2, 1)))
        n_y_in = int(y_idx_out.size)

        iz_2d = (rot_inv[0, 0] * zp_coords[:, None] + rot_inv[0, 2] * xp_coords[None, :]) * inv_dz + center_idx[0]
        ix_2d = (rot_inv[2, 0] * zp_coords[:, None] + rot_inv[2, 2] * xp_coords[None, :]) * inv_dx + center_idx[2]
        in_zx = (
            (iz_2d >= -tol)
            & (iz_2d <= (depth_z - 1) + tol)
            & (ix_2d >= -tol)
            & (ix_2d <= (width_w - 1) + tol)
        )
        # Transpose so nonzero returns (x_valid, r_valid) grouped monotonically by x_valid.
        x_valid, r_valid = np.nonzero(in_zx.T)
        out_arr = np.zeros((out_h, out_w), dtype=np.float64)
        if x_valid.size == 0:
            return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

        # Target ~8M float64s per batch to keep working set cache-friendly.
        max_pairs = max(256, min(int(x_valid.size), 1_000_000 // max(n_y_in, 1)))
        col_bounds = np.flatnonzero(np.concatenate(([True], x_valid[1:] != x_valid[:-1], [True])))
        n_hit_cols = int(col_bounds.size) - 1
        c_cursor = 0
        while c_cursor < n_hit_cols:
            c_end = c_cursor + 1
            p0 = int(col_bounds[c_cursor])
            while c_end < n_hit_cols and int(col_bounds[c_end + 1]) - p0 <= max_pairs:
                c_end += 1
            p1 = int(col_bounds[c_end])
            rv = r_valid[p0:p1]
            xv = x_valid[p0:p1]
            iz_v = iz_2d[rv, xv]
            ix_v = ix_2d[rv, xv]
            if order == 0:
                z_nn = np.clip(np.rint(iz_v).astype(np.intp), 0, depth_z - 1)
                x_nn = np.clip(np.rint(ix_v).astype(np.intp), 0, width_w - 1)
                vals = vol_zx[z_nn, x_nn]
            else:
                zc_c = np.clip(iz_v, 0.0, float(depth_z - 1))
                xc_c = np.clip(ix_v, 0.0, float(width_w - 1))
                z0 = np.floor(zc_c).astype(np.intp)
                x0 = np.floor(xc_c).astype(np.intp)
                z1 = np.minimum(z0 + 1, depth_z - 1)
                x1 = np.minimum(x0 + 1, width_w - 1)
                fz = (zc_c - z0)[:, None]
                fx = (xc_c - x0)[:, None]
                wz0 = 1.0 - fz
                wx0 = 1.0 - fx
                vals = (
                    (wz0 * wx0) * vol_zx[z0, x0]
                    + (wz0 * fx) * vol_zx[z0, x1]
                    + (fz * wx0) * vol_zx[z1, x0]
                    + (fz * fx) * vol_zx[z1, x1]
                )
            seg_starts = col_bounds[c_cursor:c_end] - p0
            hit_cols = x_valid[col_bounds[c_cursor:c_end]]
            seg_counts = (col_bounds[c_cursor + 1 : c_end + 1] - col_bounds[c_cursor:c_end]).astype(np.float64)
            if mode == "max":
                reduced = np.maximum.reduceat(vals, seg_starts, axis=0)
            elif mode == "min":
                reduced = np.minimum.reduceat(vals, seg_starts, axis=0)
            elif mode == "sum":
                reduced = np.add.reduceat(vals, seg_starts, axis=0)
            elif mode == "mean":
                reduced = np.add.reduceat(vals, seg_starts, axis=0) / seg_counts[:, None]
            else:
                s1 = np.add.reduceat(vals, seg_starts, axis=0) / seg_counts[:, None]
                s2 = np.add.reduceat(vals * vals, seg_starts, axis=0) / seg_counts[:, None]
                reduced = np.sqrt(np.maximum(s2 - s1 * s1, 0.0))
            out_arr[np.ix_(y_idx_out, hit_cols)] = reduced.T
            c_cursor = c_end

        return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

    if axis == "x":
        ix_1d = xp_coords * inv_dx + center_idx[2]
        x_in = (ix_1d >= -tol) & (ix_1d <= (width_w - 1) + tol)
        x_idx_out = np.flatnonzero(x_in)
        if x_idx_out.size == 0:
            if mode in ("max", "min"):
                return _cast_to_dtype(np.zeros((out_h, out_w), dtype=np.float64), vol.dtype)
            return np.zeros((out_h, out_w), dtype=np.float64)

        if order == 0:
            ix_nn = np.clip(np.rint(ix_1d[x_idx_out]).astype(np.intp), 0, width_w - 1)
            vol_x = np.ascontiguousarray(vol[:, :, ix_nn].astype(np.float64, copy=False))
        else:
            xc = np.clip(ix_1d[x_idx_out], 0.0, float(width_w - 1))
            if x_idx_out.size == width_w and np.allclose(
                xc, np.arange(width_w, dtype=np.float64), rtol=0.0, atol=1e-12
            ):
                vol_x = np.ascontiguousarray(vol.astype(np.float64, copy=False))
            else:
                x0 = np.floor(xc).astype(np.intp)
                x1 = np.minimum(x0 + 1, width_w - 1)
                fx = (xc - x0)[None, None, :]
                vol_x = np.ascontiguousarray((1.0 - fx) * vol[:, :, x0] + fx * vol[:, :, x1])

        n_x_in = int(x_idx_out.size)
        iz_2d = (rot_inv[0, 0] * zp_coords[:, None] + rot_inv[0, 1] * yp_coords[None, :]) * inv_dz + center_idx[0]
        iy_2d = (rot_inv[1, 0] * zp_coords[:, None] + rot_inv[1, 1] * yp_coords[None, :]) * inv_dy + center_idx[1]
        in_zy = (
            (iz_2d >= -tol)
            & (iz_2d <= (depth_z - 1) + tol)
            & (iy_2d >= -tol)
            & (iy_2d <= (height_h - 1) + tol)
        )
        y_valid, r_valid = np.nonzero(in_zy.T)
        out_arr = np.zeros((out_h, out_w), dtype=np.float64)
        if y_valid.size == 0:
            return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

        max_pairs = max(256, min(int(y_valid.size), 1_000_000 // max(n_x_in, 1)))
        row_bounds = np.flatnonzero(np.concatenate(([True], y_valid[1:] != y_valid[:-1], [True])))
        n_hit_rows = int(row_bounds.size) - 1
        r_cursor = 0
        while r_cursor < n_hit_rows:
            r_end = r_cursor + 1
            p0 = int(row_bounds[r_cursor])
            while r_end < n_hit_rows and int(row_bounds[r_end + 1]) - p0 <= max_pairs:
                r_end += 1
            p1 = int(row_bounds[r_end])
            rv = r_valid[p0:p1]
            yv = y_valid[p0:p1]
            iz_v = iz_2d[rv, yv]
            iy_v = iy_2d[rv, yv]
            if order == 0:
                z_nn = np.clip(np.rint(iz_v).astype(np.intp), 0, depth_z - 1)
                y_nn = np.clip(np.rint(iy_v).astype(np.intp), 0, height_h - 1)
                vals = vol_x[z_nn, y_nn]
            else:
                zc_c = np.clip(iz_v, 0.0, float(depth_z - 1))
                yc_c = np.clip(iy_v, 0.0, float(height_h - 1))
                z0 = np.floor(zc_c).astype(np.intp)
                y0 = np.floor(yc_c).astype(np.intp)
                z1 = np.minimum(z0 + 1, depth_z - 1)
                y1 = np.minimum(y0 + 1, height_h - 1)
                fz = (zc_c - z0)[:, None]
                fy = (yc_c - y0)[:, None]
                wz0 = 1.0 - fz
                wy0 = 1.0 - fy
                vals = (
                    (wz0 * wy0) * vol_x[z0, y0]
                    + (wz0 * fy) * vol_x[z0, y1]
                    + (fz * wy0) * vol_x[z1, y0]
                    + (fz * fy) * vol_x[z1, y1]
                )
            seg_starts = row_bounds[r_cursor:r_end] - p0
            hit_rows = y_valid[row_bounds[r_cursor:r_end]]
            seg_counts = (row_bounds[r_cursor + 1 : r_end + 1] - row_bounds[r_cursor:r_end]).astype(np.float64)
            if mode == "max":
                reduced = np.maximum.reduceat(vals, seg_starts, axis=0)
            elif mode == "min":
                reduced = np.minimum.reduceat(vals, seg_starts, axis=0)
            elif mode == "sum":
                reduced = np.add.reduceat(vals, seg_starts, axis=0)
            elif mode == "mean":
                reduced = np.add.reduceat(vals, seg_starts, axis=0) / seg_counts[:, None]
            else:
                s1 = np.add.reduceat(vals, seg_starts, axis=0) / seg_counts[:, None]
                s2 = np.add.reduceat(vals * vals, seg_starts, axis=0) / seg_counts[:, None]
                reduced = np.sqrt(np.maximum(s2 - s1 * s1, 0.0))
            out_arr[np.ix_(hit_rows, x_idx_out)] = reduced
            r_cursor = r_end

        return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

    # axis == "z": iz depends only on zp; (iy, ix) depends only on (yp, xp).
    iz_1d = zp_coords * inv_dz + center_idx[0]
    z_in = (iz_1d >= -tol) & (iz_1d <= (depth_z - 1) + tol)
    z_vals = iz_1d[z_in]
    out_arr = np.zeros((out_h, out_w), dtype=np.float64)
    if z_vals.size == 0:
        return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

    iy_2d = (rot_inv[1, 1] * yp_coords[:, None] + rot_inv[1, 2] * xp_coords[None, :]) * inv_dy + center_idx[1]
    ix_2d = (rot_inv[2, 1] * yp_coords[:, None] + rot_inv[2, 2] * xp_coords[None, :]) * inv_dx + center_idx[2]
    in_yx = (
        (iy_2d >= -tol)
        & (iy_2d <= (height_h - 1) + tol)
        & (ix_2d >= -tol)
        & (ix_2d <= (width_w - 1) + tol)
    )
    if not np.any(in_yx):
        return _cast_to_dtype(out_arr, vol.dtype) if mode in ("max", "min") else out_arr

    yv_in = iy_2d[in_yx]
    xv_in = ix_2d[in_yx]
    vol_f = vol.astype(np.float64, copy=False)
    n_pix = int(yv_in.size)
    if order == 0:
        y_nn = np.clip(np.rint(yv_in).astype(np.intp), 0, height_h - 1)
        x_nn = np.clip(np.rint(xv_in).astype(np.intp), 0, width_w - 1)
    else:
        yc_c = np.clip(yv_in, 0.0, float(height_h - 1))
        xc_c = np.clip(xv_in, 0.0, float(width_w - 1))
        y0 = np.floor(yc_c).astype(np.intp)
        x0 = np.floor(xc_c).astype(np.intp)
        y1 = np.minimum(y0 + 1, height_h - 1)
        x1 = np.minimum(x0 + 1, width_w - 1)
        fy = yc_c - y0
        fx = xc_c - x0
        w00 = (1.0 - fy) * (1.0 - fx)
        w01 = (1.0 - fy) * fx
        w10 = fy * (1.0 - fx)
        w11 = fy * fx

    acc_max = np.full(n_pix, -np.inf, dtype=np.float64) if mode == "max" else None
    acc_min = np.full(n_pix, np.inf, dtype=np.float64) if mode == "min" else None
    acc_sum = np.zeros(n_pix, dtype=np.float64) if mode in ("sum", "mean", "std") else None
    acc_sq = np.zeros(n_pix, dtype=np.float64) if mode == "std" else None

    for iz_s in z_vals:
        if order == 0:
            z_nn = int(np.clip(round(float(iz_s)), 0, depth_z - 1))
            plane_v = vol_f[z_nn, y_nn, x_nn]
        else:
            zc_s = min(max(float(iz_s), 0.0), float(depth_z - 1))
            z0_s = int(math.floor(zc_s))
            z1_s = min(z0_s + 1, depth_z - 1)
            fz_s = zc_s - z0_s
            p0 = vol_f[z0_s]
            v0 = w00 * p0[y0, x0] + w01 * p0[y0, x1] + w10 * p0[y1, x0] + w11 * p0[y1, x1]
            if fz_s == 0.0 or z1_s == z0_s:
                plane_v = v0
            else:
                p1 = vol_f[z1_s]
                v1 = w00 * p1[y0, x0] + w01 * p1[y0, x1] + w10 * p1[y1, x0] + w11 * p1[y1, x1]
                plane_v = (1.0 - fz_s) * v0 + fz_s * v1

        if mode == "max":
            assert acc_max is not None
            np.maximum(acc_max, plane_v, out=acc_max)
        elif mode == "min":
            assert acc_min is not None
            np.minimum(acc_min, plane_v, out=acc_min)
        else:
            assert acc_sum is not None
            acc_sum += plane_v
            if acc_sq is not None:
                acc_sq += plane_v * plane_v

    n_hits = float(z_vals.size)
    if mode == "max":
        assert acc_max is not None
        out_arr[in_yx] = acc_max
        return _cast_to_dtype(out_arr, vol.dtype)
    if mode == "min":
        assert acc_min is not None
        out_arr[in_yx] = acc_min
        return _cast_to_dtype(out_arr, vol.dtype)
    if mode == "sum":
        assert acc_sum is not None
        out_arr[in_yx] = acc_sum
        return out_arr
    if mode == "mean":
        assert acc_sum is not None
        out_arr[in_yx] = acc_sum / n_hits
        return out_arr
    assert acc_sum is not None and acc_sq is not None
    mean_v = acc_sum / n_hits
    mean_sq_v = acc_sq / n_hits
    out_arr[in_yx] = np.sqrt(np.maximum(mean_sq_v - mean_v * mean_v, 0.0))
    return out_arr


def project_volume_3d(
    volume: np.ndarray | ImagePlus,
    *,
    angle_deg: float = 0.0,
    axis: str = "y",
    mode: str = "max",
    voxel_size: tuple[float, float, float] | None = None,
    order: int = 1,
) -> np.ndarray | ImagePlus:
    """3D angled volume rotation and ray projection around `axis` (`"x"`, `"y"`, or `"z"`)."""
    ang = _validate_float_scalar(angle_deg, "angle_deg")
    raw_axis: Any = axis
    if not isinstance(raw_axis, str) or raw_axis not in _VALID_AXES:
        raise ValueError(f"axis must be one of {_VALID_AXES}; got {axis!r}")
    raw_mode: Any = mode
    if not isinstance(raw_mode, str) or raw_mode not in _VALID_PROJ_MODES:
        raise ValueError(f"mode must be one of {_VALID_PROJ_MODES}; got {mode!r}")
    interp_order = _validate_order(order)
    spacing = _resolve_spacing(volume, voxel_size)
    step = min(spacing)

    if not isinstance(volume, ImagePlus):
        arr = _validate_3d_array(volume)
        return _project_scalar_volume_3d(
            arr,
            angle_deg=ang,
            axis=axis,
            mode=mode,
            spacing=spacing,
            order=interp_order,
        )

    vol, is_rgb = _extract_scalar_or_rgb_stack(volume)
    preserve_type = mode in ("max", "min")

    if is_rgb:
        if preserve_type or mode == "mean":
            rgb_vol = _unpack_rgb_stack(vol)
            ch_proj = [
                _project_scalar_volume_3d(
                    rgb_vol[..., ch],
                    angle_deg=ang,
                    axis=axis,
                    mode=mode,
                    spacing=spacing,
                    order=interp_order,
                )
                for ch in range(3)
            ]
            packed = color_processor.pack_rgb(
                np.stack([_cast_to_dtype(p, np.dtype(np.uint8)) for p in ch_proj], axis=-1)
            )
            return _build_output_image_plus(
                volume,
                packed[np.newaxis, np.newaxis, np.newaxis, :, :],
                f"Project_{mode}",
                pixel_depth=1.0,
                pixel_height=step,
                pixel_width=step,
                preserve_slice_labels=False,
            )
        lum = _rgb_to_luminance(vol)
        proj = _project_scalar_volume_3d(
            lum,
            angle_deg=ang,
            axis=axis,
            mode=mode,
            spacing=spacing,
            order=interp_order,
        ).astype(np.float32)
        return _build_output_image_plus(
            volume,
            proj[np.newaxis, np.newaxis, np.newaxis, :, :],
            f"Project_{mode}",
            image_type=GRAY32,
            pixel_depth=1.0,
            pixel_height=step,
            pixel_width=step,
            preserve_slice_labels=False,
        )

    proj = _project_scalar_volume_3d(
        vol,
        angle_deg=ang,
        axis=axis,
        mode=mode,
        spacing=spacing,
        order=interp_order,
    )
    if preserve_type:
        out_plane = proj.astype(volume.planes.dtype, copy=False)
        out_type = volume.image_type
    else:
        out_plane = proj.astype(np.float32)
        out_type = GRAY32

    return _build_output_image_plus(
        volume,
        out_plane[np.newaxis, np.newaxis, np.newaxis, :, :],
        f"Project_{mode}",
        image_type=out_type,
        pixel_depth=1.0,
        pixel_height=step,
        pixel_width=step,
        preserve_slice_labels=False,
    )


def _lookup_colormap(t_vals: np.ndarray, colormap: str) -> np.ndarray:
    """Map normalized `[0, 1]` values `t_vals` `(...,)` to `(..., 3)` float64 `[0, 255]` RGB."""
    stops_t, stops_rgb = _COLORMAP_STOPS[colormap]
    flat = np.clip(t_vals.ravel(), 0.0, 1.0)
    r = np.interp(flat, stops_t, stops_rgb[:, 0])
    g = np.interp(flat, stops_t, stops_rgb[:, 1])
    b = np.interp(flat, stops_t, stops_rgb[:, 2])
    return np.stack((r, g, b), axis=-1).reshape(*t_vals.shape, 3)


def depth_coded_projection(
    volume: np.ndarray | ImagePlus,
    *,
    colormap: str = "fire",
    mode: str = "max",
) -> np.ndarray | ImagePlus:
    """Create a Z-depth color-coded `(H, W, 3)` `uint8` RGB (or `COLOR_RGB` `ImagePlus`) projection."""
    raw_cmap: Any = colormap
    if not isinstance(raw_cmap, str) or raw_cmap not in _COLORMAP_STOPS:
        raise ValueError(
            f"colormap must be one of {tuple(_COLORMAP_STOPS)}; got {colormap!r}"
        )
    raw_dmode: Any = mode
    if not isinstance(raw_dmode, str) or raw_dmode not in _VALID_DEPTH_MODES:
        raise ValueError(
            f"mode must be one of {_VALID_DEPTH_MODES}; got {mode!r}"
        )

    if isinstance(volume, ImagePlus):
        raw_vol, is_rgb = _extract_scalar_or_rgb_stack(volume)
        vol_f = _rgb_to_luminance(raw_vol) if is_rgb else raw_vol.astype(np.float64)
    else:
        raw_vol = _validate_3d_array(volume)
        vol_f = raw_vol.astype(np.float64, copy=False)

    depth_z, height_h, width_w = vol_f.shape
    t_per_z = (
        np.zeros(1, dtype=np.float64)
        if depth_z == 1
        else np.linspace(0.0, 1.0, depth_z, dtype=np.float64)
    )
    finite_mask = np.isfinite(vol_f)
    if not np.any(finite_mask):
        rgb_u8 = np.zeros((height_h, width_w, 3), dtype=np.uint8)
    else:
        finite_vals = vol_f[finite_mask]
        vmin = float(np.min(finite_vals))
        vmax = float(np.max(finite_vals))
        safe_vol = np.where(finite_mask, vol_f, -np.inf)
        with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
            span = vmax - vmin
            half_span = (vmax * 0.5) - (vmin * 0.5)
        use_half = (vmax != vmin) and not (math.isfinite(span) and span > 0.0) and math.isfinite(half_span) and half_span > 0.0

        if mode == "max":
            z_best = np.argmax(safe_vol, axis=0)
            max_vals = np.take_along_axis(safe_vol, z_best[None, :, :], axis=0)[0]
            has_finite_col = np.any(finite_mask, axis=0)
            if vmax == vmin:
                weight = (
                    np.where(has_finite_col, 1.0, 0.0)
                    if vmax > 0.0
                    else np.zeros((height_h, width_w), dtype=np.float64)
                )
            elif use_half:
                with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
                    weight = np.where(
                        has_finite_col,
                        ((max_vals * 0.5) - (vmin * 0.5)) / half_span,
                        0.0,
                    )
            else:
                with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
                    weight = np.where(has_finite_col, (max_vals - vmin) / span, 0.0)
            colors = _lookup_colormap(t_per_z[z_best], colormap)
            rgb_f = colors * weight[..., None]
        else:
            with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
                if use_half:
                    w_vol = np.where(
                        finite_mask,
                        np.maximum(((vol_f * 0.5) - (vmin * 0.5)) / half_span, 0.0),
                        0.0,
                    )
                else:
                    w_vol = np.where(finite_mask, np.maximum(vol_f - vmin, 0.0), 0.0)
                    if vmax == vmin and vmax > 0.0:
                        w_vol = np.where(finite_mask, 1.0, 0.0)
                    elif vmax > vmin and span > 1e100:
                        w_vol = w_vol / span
                z_colors = _lookup_colormap(t_per_z, colormap)  # (Z, 3)
                rgb_sum = np.einsum("zyx,zc->yxc", w_vol, z_colors)
                total_w = np.sum(w_vol, axis=0)
                if mode == "mean":
                    mean_color = np.zeros_like(rgb_sum)
                    mask = total_w > 0.0
                    mean_color[mask] = rgb_sum[mask] / total_w[mask, None]
                    mean_int = np.mean(w_vol, axis=0)
                    max_int = float(np.max(mean_int))
                    scale = (
                        (mean_int / max_int)
                        if (math.isfinite(max_int) and max_int > 0.0)
                        else np.zeros_like(mean_int)
                    )
                    rgb_f = mean_color * scale[..., None]
                else:  # "sum"
                    max_chan = float(np.max(rgb_sum))
                    if math.isfinite(max_chan) and max_chan > 0.0:
                        rgb_f = (rgb_sum / max_chan) * 255.0
                    else:
                        rgb_f = np.zeros_like(rgb_sum)

        with np.errstate(invalid="ignore", over="ignore"):
            rgb_f = np.nan_to_num(rgb_f, nan=0.0, posinf=255.0, neginf=0.0)
            rgb_u8 = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    if not isinstance(volume, ImagePlus):
        return rgb_u8

    packed = color_processor.pack_rgb(rgb_u8)
    (_, dy, dx), _ = _spatial_calibration(volume.calibration, z_active=False)
    return _build_output_image_plus(
        volume,
        packed[np.newaxis, np.newaxis, np.newaxis, :, :],
        f"DepthCoded_{colormap}",
        image_type=COLOR_RGB,
        pixel_depth=1.0,
        pixel_height=dy,
        pixel_width=dx,
        preserve_slice_labels=False,
    )


def _normalize_vec3(vec: np.ndarray, name: str) -> np.ndarray:
    """Normalize a 3-vector, raising `ValueError` if its Euclidean norm is zero."""
    norm = float(np.linalg.norm(vec))
    if not math.isfinite(norm) or norm <= 1e-12:
        raise ValueError(f"{name} must be a non-zero finite vector; got {vec.tolist()!r}")
    return vec / norm


def _orthonormal_plane_basis(
    normal: tuple[float, float, float],
    up_hint: tuple[float, float, float] | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Construct `(u_row, u_col, n_unit)` orthonormal right-handed basis perpendicular to `normal`."""
    n_unit = _normalize_vec3(np.array(normal, dtype=np.float64), "normal")

    if up_hint is not None:
        hint = np.array(
            _validate_triplet_floats(up_hint, "up_hint"), dtype=np.float64
        )
        proj = hint - float(np.dot(hint, n_unit)) * n_unit
        if float(np.linalg.norm(proj)) <= 1e-12:
            raise ValueError("up_hint must not be zero or collinear with normal")
        u_row = _normalize_vec3(proj, "up_hint")
    else:
        default_y = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        proj = default_y - float(np.dot(default_y, n_unit)) * n_unit
        if float(np.linalg.norm(proj)) <= 1e-12:
            fallback_z = np.array([1.0, 0.0, 0.0], dtype=np.float64)
            proj = fallback_z - float(np.dot(fallback_z, n_unit)) * n_unit
        u_row = _normalize_vec3(proj, "u_row")

    u_col = _normalize_vec3(np.cross(n_unit, u_row), "u_col")
    return u_row, u_col, n_unit


def reslice_oblique_3d(
    volume: np.ndarray | ImagePlus,
    *,
    origin: tuple[float, float, float],
    normal: tuple[float, float, float],
    output_shape: tuple[int, int] = (64, 64),
    spacing: float = 1.0,
    up_hint: tuple[float, float, float] | None = None,
    order: int = 1,
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Extract an arbitrary oblique 2D plane through `origin` perpendicular to `normal`."""
    orig = np.array(_validate_triplet_floats(origin, "origin"), dtype=np.float64)
    norm_t = _validate_triplet_floats(normal, "normal")
    raw_os: Any = output_shape
    if (
        isinstance(raw_os, (str, bytes))
        or not hasattr(raw_os, "__len__")
        or len(raw_os) != 2
    ):
        raise ValueError(f"output_shape must be a 2-element (H, W) tuple; got {output_shape!r}")
    out_h = _validate_int_scalar(raw_os[0], "output_shape[0]", minimum=1)
    out_w = _validate_int_scalar(raw_os[1], "output_shape[1]", minimum=1)
    step = _validate_float_scalar(spacing, "spacing", strictly_positive=True)
    interp_order = _validate_order(order)
    fill_cval = _validate_float_scalar(cval, "cval")

    u_row, u_col, _ = _orthonormal_plane_basis(norm_t, up_hint)

    row_off = (np.arange(out_h, dtype=np.float64) - 0.5 * (out_h - 1)) * step
    col_off = (np.arange(out_w, dtype=np.float64) - 0.5 * (out_w - 1)) * step
    rr, cc = np.meshgrid(row_off, col_off, indexing="ij")

    zc = orig[0] + rr * u_row[0] + cc * u_col[0]
    yc = orig[1] + rr * u_row[1] + cc * u_col[1]
    xc = orig[2] + rr * u_row[2] + cc * u_col[2]

    if not isinstance(volume, ImagePlus):
        arr = _validate_3d_array(volume)
        vals, _ = _sample_volume_points(
            arr.astype(np.float64, copy=False),
            zc,
            yc,
            xc,
            order=interp_order,
            cval=fill_cval,
        )
        return _cast_to_dtype(vals, arr.dtype)

    vol, is_rgb = _extract_scalar_or_rgb_stack(volume)
    if is_rgb:
        rgb_vol = _unpack_rgb_stack(vol)
        ch_out = []
        for ch in range(3):
            vals, _ = _sample_volume_points(
                rgb_vol[..., ch].astype(np.float64),
                zc,
                yc,
                xc,
                order=interp_order,
                cval=fill_cval,
            )
            ch_out.append(_cast_to_dtype(vals, np.dtype(np.uint8)))
        out_plane = color_processor.pack_rgb(np.stack(ch_out, axis=-1))
    else:
        vals, _ = _sample_volume_points(
            vol.astype(np.float64, copy=False),
            zc,
            yc,
            xc,
            order=interp_order,
            cval=fill_cval,
        )
        out_plane = _cast_to_dtype(vals, vol.dtype)

    (_, dy, dx), _ = _spatial_calibration(volume.calibration, z_active=False)
    return _build_output_image_plus(
        volume,
        out_plane[np.newaxis, np.newaxis, np.newaxis, :, :],
        "ObliqueSlice",
        pixel_depth=1.0,
        pixel_height=dy * step,
        pixel_width=dx * step,
        preserve_slice_labels=False,
    )


# ---------------------------------------------------------------------------
# Axis-aware 2D-5D NumPy interop & Pythonic hyperstack / channel operations
# ---------------------------------------------------------------------------

_CANONICAL_AXES = "TZCYX"
_ALLOWED_AXES_SET = frozenset(_CANONICAL_AXES)
_ALLOWED_RGB_AXES_SET = frozenset("TZCYXS")
_HYPERSTACK_PROJ_METHODS = frozenset(("max", "mean", "min", "sum", "std", "median"))
_COMPOSITE_MODES: dict[str, int] = {
    "composite": COMPOSITE,
    "color": COLOR,
    "grayscale": GRAYSCALE,
}
_NAMED_CHANNEL_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "yellow": (255, 255, 0),
    "white": (255, 255, 255),
    "gray": (255, 255, 255),
    "grey": (255, 255, 255),
    "grays": (255, 255, 255),
}
_CALIBRATION_KEYS = frozenset(
    (
        "pixel_width",
        "pixel_height",
        "pixel_depth",
        "frame_interval",
        "unit",
        "time_unit",
        "channel_names",
    )
)


def _require_image_plus(imp: object) -> ImagePlus:
    """Validate that `imp` is an `ImagePlus` instance."""
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance; got {type(imp).__name__}")
    return imp


def _planes_to_5d(imp: ImagePlus) -> np.ndarray:
    """Return `(nT, nZ, nC, H, W)` backing array (zero-copy for `ArrayPlanes`)."""
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return planes.array
    n_t, n_z, n_c, h, w = planes.shape
    out = np.empty((n_t, n_z, n_c, h, w), dtype=planes.dtype)
    for t_idx in range(n_t):
        for z_idx in range(n_z):
            for c_idx in range(n_c):
                out[t_idx, z_idx, c_idx] = planes.plane(t_idx, z_idx, c_idx)
    return out


def _unpack_rgb_view(arr: np.ndarray) -> np.ndarray:
    """Expose packed `0xFFRRGGBB` `uint32` pixels as a trailing `(..., 3)` `uint8` view."""
    pixels = np.asarray(arr, dtype=np.uint32)
    bytes_view = pixels[..., None].view(np.uint8)
    if sys.byteorder == "little":
        return bytes_view[..., 2::-1]
    return bytes_view[..., 1:4]


def _parse_color_rgb(spec: Any) -> tuple[int, int, int]:
    """Parse a color name, `#RRGGBB` hex string, or `(r, g, b)` 0..255 int triple."""
    if isinstance(spec, str):
        key = spec.strip().lower()
        if key in _NAMED_CHANNEL_COLORS:
            return _NAMED_CHANNEL_COLORS[key]
        if key.startswith("#") and len(key) == 7:
            try:
                return (
                    int(key[1:3], 16),
                    int(key[3:5], 16),
                    int(key[5:7], 16),
                )
            except ValueError as exc:
                raise ValueError(f"Invalid hex color string: {spec!r}") from exc
        raise ValueError(
            f"Unsupported color name {spec!r}; expected one of "
            f"{tuple(_NAMED_CHANNEL_COLORS)} or '#RRGGBB'"
        )
    if isinstance(spec, (bytes, bytearray)) or not isinstance(spec, Sequence):
        raise ValueError(f"Color must be a name, '#RRGGBB', or 3-int sequence; got {spec!r}")
    if len(spec) != 3:
        raise ValueError(f"RGB color must have 3 elements; got {spec!r}")
    rgb: list[int] = []
    for comp in spec:
        if isinstance(comp, (bool, np.bool_)) or not isinstance(comp, (int, np.integer)):
            raise ValueError(f"RGB color components must be integers in 0..255; got {spec!r}")
        iv = int(comp)
        if iv < 0 or iv > 255:
            raise ValueError(f"RGB color components must be in 0..255; got {spec!r}")
        rgb.append(iv)
    return (rgb[0], rgb[1], rgb[2])


def _read_ome_channel_names(imp: ImagePlus) -> list[str] | None:
    """Return raw `OME.ChannelNames` lines if present and non-empty."""
    prop = imp.get_prop("OME.ChannelNames")
    if not prop:
        prop = imp.get_property("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        return [line.strip() for line in prop.splitlines()]
    return None


def _resolve_channel_labels(imp: ImagePlus) -> list[str]:
    """Resolve display labels for `imp`'s channels (or RGB R/G/B planes)."""
    parts = _read_ome_channel_names(imp)
    if imp.image_type == COLOR_RGB:
        if parts is not None and len(parts) == 3 and any(parts):
            defaults = ("red", "green", "blue")
            return [p if p else defaults[i] for i, p in enumerate(parts)]
        return ["red", "green", "blue"]

    n_c = max(1, int(imp.n_channels))
    if parts is not None and len(parts) == n_c and any(parts):
        return [p if p else f"C{i + 1}" for i, p in enumerate(parts)]

    labels = imp.slice_labels
    if (
        n_c > 1
        and labels is not None
        and len(labels) >= n_c
        and all(isinstance(lbl, str) and lbl.strip() for lbl in labels[:n_c])
    ):
        first_cycle = [str(lbl).strip() for lbl in labels[:n_c]]
        n_total = imp.stack_size()
        if len(labels) == n_total and (
            n_total == n_c
            or all(
                isinstance(labels[i], str) and labels[i].strip() == first_cycle[i % n_c]
                for i in range(n_total)
            )
        ):
            return first_cycle

    return [f"C{i + 1}" for i in range(n_c)]


def _copy_non_channel_props(src: ImagePlus, dst: ImagePlus) -> None:
    """Copy `props` and `properties` other than `OME.ChannelNames` onto `dst`."""
    for key, val in src.props.items():
        if key != "OME.ChannelNames":
            dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        for key, val in props.items():
            if key != "OME.ChannelNames":
                dst.set_property(key, val)


def _clone_calibration(src: ImagePlus, dst: ImagePlus) -> None:
    """Clone `Calibration` (via `Calibration.copy()`) and global-calibration flag to `dst`."""
    if src._calibration is not None:
        dst.set_calibration(src._calibration.copy())
    elif src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)


def _apply_calibration_spec(imp: ImagePlus, calibration: Any) -> list[str | None] | None:
    """Apply a `Calibration` instance or `api.set_calibration`-compatible dict to `imp`."""
    if calibration is None:
        return None
    if isinstance(calibration, Calibration):
        imp.set_calibration(calibration)
        return None
    if not isinstance(calibration, Mapping):
        raise TypeError(
            "calibration must be a Calibration instance, mapping, or None; "
            f"got {type(calibration).__name__}"
        )
    unknown = set(calibration.keys()) - _CALIBRATION_KEYS
    if unknown:
        raise ValueError(f"Unsupported calibration keys: {sorted(unknown)}")
    cal = imp.calibration
    if "pixel_width" in calibration and calibration["pixel_width"] is not None:
        cal.pixel_width = _validate_float_scalar(
            calibration["pixel_width"], "pixel_width", strictly_positive=True
        )
    if "pixel_height" in calibration and calibration["pixel_height"] is not None:
        cal.pixel_height = _validate_float_scalar(
            calibration["pixel_height"], "pixel_height", strictly_positive=True
        )
    if "pixel_depth" in calibration and calibration["pixel_depth"] is not None:
        cal.pixel_depth = _validate_float_scalar(
            calibration["pixel_depth"], "pixel_depth", strictly_positive=True
        )
    if "frame_interval" in calibration and calibration["frame_interval"] is not None:
        fi = _validate_float_scalar(calibration["frame_interval"], "frame_interval")
        if fi < 0.0:
            raise ValueError(f"frame_interval must be >= 0; got {fi!r}")
        cal.frame_interval = fi
    if "unit" in calibration and calibration["unit"] is not None:
        cal.set_unit(str(calibration["unit"]))
    if "time_unit" in calibration and calibration["time_unit"] is not None:
        cal.set_time_unit(str(calibration["time_unit"]))
    if "channel_names" in calibration:
        return calibration["channel_names"]
    return None


def _apply_validated_channel_names(
    imp: ImagePlus,
    channel_names: Sequence[str | None],
) -> None:
    """Validate and apply `channel_names` to `imp` via `OME.ChannelNames` & `slice_labels`."""
    if isinstance(channel_names, (str, bytes)):
        raise ValueError("channel_names must be a sequence of channel name strings, not str/bytes")
    names = list(channel_names)
    if not names:
        imp.set_prop("OME.ChannelNames", None)
        return
    n_c = max(1, int(imp.n_channels))
    valid_counts = tuple(sorted({1, 3, n_c})) if imp.image_type == COLOR_RGB else (n_c,)
    if len(names) not in valid_counts:
        expected = " or ".join(map(str, valid_counts))
        raise ValueError(f"channel_names has {len(names)} entries; expected {expected}")
    if imp.image_type == COLOR_RGB and len(names) != n_c:
        cleaned = [
            name.strip() if isinstance(name, str) and name.strip() else f"C{i + 1}"
            for i, name in enumerate(names)
        ]
        imp.set_prop("OME.ChannelNames", "\n".join(cleaned))
        return
    _apply_channel_names(imp, names)


def _validate_axes_string(axes: Any, *, allow_sample: bool = False) -> str:
    """Validate an explicit axis label string with unique uppercase labels."""
    if not isinstance(axes, str) or not axes:
        raise ValueError(f"axes must be a non-empty string; got {axes!r}")
    ax_upper = axes.upper()
    allowed = _ALLOWED_RGB_AXES_SET if allow_sample else _ALLOWED_AXES_SET
    invalid = [ch for ch in ax_upper if ch not in allowed]
    if invalid:
        raise ValueError(
            f"Unsupported axis label(s) {invalid!r} in axes={axes!r}; "
            f"allowed axes are {sorted(allowed)}"
        )
    if len(set(ax_upper)) != len(ax_upper):
        raise ValueError(f"Duplicate axis labels in axes={axes!r}")
    if "Y" not in ax_upper or "X" not in ax_upper:
        raise ValueError(f"axes={axes!r} must include both 'Y' and 'X'")
    return ax_upper


def _coerce_rgb_samples(data: np.ndarray, sample_axis: int) -> np.ndarray:
    """Slice optional alpha channel and coerce numeric/bool RGB samples to `uint8`."""
    size = data.shape[sample_axis]
    if size not in (3, 4):
        raise ValueError(
            f"RGB sample axis must have size 3 or 4; got {size} in shape {data.shape}"
        )
    if size == 4:
        sl = [slice(None)] * data.ndim
        sl[sample_axis] = slice(0, 3)
        data = data[tuple(sl)]
    if data.dtype == np.uint8:
        return data
    if data.dtype == np.bool_:
        return np.where(data, np.uint8(255), np.uint8(0))
    if np.issubdtype(data.dtype, np.integer) or np.issubdtype(data.dtype, np.floating):
        with np.errstate(all="ignore"):
            return np.clip(np.rint(data), 0, 255).astype(np.uint8)
    raise TypeError(f"Unsupported array dtype for RGB ImagePlus: {data.dtype}")


def image_to_numpy_axes(
    imp: ImagePlus,
    *,
    copy: bool = False,
    hyperstack: bool = False,
    slice_index: int | None = None,
    axes: str | None = None,
) -> np.ndarray:
    """Convert `imp` to a NumPy array using either `api.to_numpy` rules or explicit `axes`."""
    _require_image_plus(imp)
    if slice_index is not None:
        if isinstance(slice_index, (bool, np.bool_)) or not isinstance(
            slice_index, (int, np.integer)
        ):
            raise ValueError(f"slice_index must be an integer >= 1; got {slice_index!r}")
        idx_1based = int(slice_index)

    if axes is None:
        if slice_index is not None:
            c_pos, z_pos, t_pos = imp.position_from_index(idx_1based)
            view = imp.planes.plane(t_pos - 1, z_pos - 1, c_pos - 1)
            if imp.image_type == COLOR_RGB:
                view = _unpack_rgb_view(view)
            return np.array(view, copy=True, order="C") if copy else view

        arr5d = _planes_to_5d(imp)
        n_t, n_z, n_c, h, w = arr5d.shape
        if hyperstack:
            view = arr5d
        elif n_t == 1 and n_z == 1 and n_c == 1:
            view = arr5d[0, 0, 0]
        elif n_t == 1 and n_c == 1:
            view = arr5d[0, :, 0]
        elif n_z == 1 and n_c == 1:
            view = arr5d[:, 0, 0]
        elif n_t == 1 and n_z == 1:
            view = arr5d[0, 0, :]
        else:
            view = arr5d.reshape(n_t * n_z * n_c, h, w)

        if imp.image_type == COLOR_RGB:
            view = _unpack_rgb_view(view)
        return np.array(view, copy=True, order="C") if copy else view

    ax_str = _validate_axes_string(axes, allow_sample=False)

    if slice_index is not None:
        c_pos, z_pos, t_pos = imp.position_from_index(idx_1based)
        plane = imp.planes.plane(t_pos - 1, z_pos - 1, c_pos - 1)
        arr5d = plane[np.newaxis, np.newaxis, np.newaxis, :, :]
        if imp.image_type == COLOR_RGB:
            arr5d = np.moveaxis(_unpack_rgb_view(arr5d)[:, :, 0, :, :], -1, 2)
    else:
        arr5d = _planes_to_5d(imp)
        if imp.image_type == COLOR_RGB:
            if arr5d.shape[2] != 1:
                raise ValueError(
                    f"COLOR_RGB image with n_channels={arr5d.shape[2]} != 1 "
                    "cannot be mapped to 5D TZCYX"
                )
            arr5d = np.moveaxis(_unpack_rgb_view(arr5d)[:, :, 0, :, :], -1, 2)

    for idx, ax in enumerate("TZC"):
        if ax not in ax_str and arr5d.shape[idx] != 1:
            raise ValueError(
                f"Cannot omit axis {ax!r} of extent {arr5d.shape[idx]} != 1 "
                f"when extracting axes={axes!r}"
            )

    sel = tuple(0 if ax not in ax_str else slice(None) for ax in _CANONICAL_AXES)
    reduced = arr5d[sel]
    kept = [ax for ax in _CANONICAL_AXES if ax in ax_str]
    perm = [kept.index(ax) for ax in ax_str]
    out = reduced.transpose(perm)
    return np.array(out, copy=True, order="C") if copy else out


def numpy_to_image_axes(
    arr: np.ndarray,
    title: str = "Untitled",
    *,
    rgb: bool = False,
    axes: str | None = None,
    calibration: Any = None,
    channel_names: Sequence[str | None] | None = None,
    channel_colors: Sequence[str | tuple[int, int, int]] | None = None,
) -> ImagePlus:
    """Create an `ImagePlus` (or `CompositeImage`) from a 2D–5D NumPy array with explicit axes."""
    data = np.asarray(arr)
    if data.ndim < 2 or 0 in data.shape:
        raise ValueError(
            f"Expected a non-empty >=2D array; got shape {data.shape}"
        )

    if axes is None:
        if not rgb:
            if data.ndim == 4:
                raise ValueError(
                    "axes= is required for 4D arrays (e.g. axes='ZCYX', 'TCYX', or 'TZYX'); "
                    f"got shape {data.shape}"
                )
            if data.ndim not in (2, 3, 5):
                raise ValueError(
                    "expected a 2-D (H, W), 3-D (N, H, W), or 5-D (T, Z, C, H, W) array; "
                    f"got shape {data.shape}"
                )
            canonical, is_rgb = _normalize_axes_to_tzcyx(data, None)
        else:
            if data.ndim not in (3, 4, 6) or data.shape[-1] not in (3, 4):
                raise ValueError(
                    "rgb=True expects shape (H, W, 3), (N, H, W, 3), or (T, Z, C, H, W, 3); "
                    f"got {data.shape}"
                )
            effective_axes = {3: "YXS", 4: "ZYXS", 6: "TZCYXS"}[data.ndim]
            data_u8 = _coerce_rgb_samples(data, data.ndim - 1)
            canonical, is_rgb = _normalize_axes_to_tzcyx(data_u8, effective_axes)
    else:
        ax_upper = _validate_axes_string(axes, allow_sample=bool(rgb))
        if len(ax_upper) != data.ndim:
            raise ValueError(
                f"Expected one axis label per dimension ({data.ndim}); "
                f"got axes={axes!r} for shape {data.shape}"
            )
        if not rgb:
            canonical, is_rgb = _normalize_axes_to_tzcyx(data, ax_upper)
        else:
            if "S" in ax_upper:
                sample_idx = ax_upper.index("S")
                mapped_axes = ax_upper
            elif "C" in ax_upper:
                sample_idx = ax_upper.index("C")
                mapped_axes = ax_upper.replace("C", "S")
            else:
                raise ValueError(
                    f"rgb=True requires a sample axis 'S' or 'C'; got axes={axes!r}"
                )
            data_u8 = _coerce_rgb_samples(data, sample_idx)
            canonical, is_rgb = _normalize_axes_to_tzcyx(data_u8, mapped_axes)

    if is_rgb:
        packed = color_processor.pack_rgb(canonical)
        imp = ImagePlus(title, ArrayPlanes(packed), image_type=COLOR_RGB)
    else:
        if not (
            canonical.dtype == np.bool_
            or np.issubdtype(canonical.dtype, np.integer)
            or np.issubdtype(canonical.dtype, np.floating)
        ):
            raise TypeError(f"Unsupported array dtype for ImagePlus: {canonical.dtype}")
        coerced, image_type = _coerce_pixel_array(canonical)
        imp = ImagePlus(title, ArrayPlanes(coerced), image_type=image_type)
        if image_type in (GRAY16, GRAY32):
            with np.errstate(all="ignore"):
                imp.reset_display_range()

    if imp.n_channels > 1 and imp.image_type != COLOR_RGB and (imp.n_slices > 1 or imp.n_frames > 1):
        imp.open_as_hyperstack = True

    cal_channel_names = _apply_calibration_spec(imp, calibration)
    effective_names = channel_names if channel_names is not None else cal_channel_names
    if effective_names is not None:
        _apply_validated_channel_names(imp, effective_names)

    if channel_colors is not None:
        if imp.image_type == COLOR_RGB:
            raise ValueError("channel_colors is not supported for COLOR_RGB images")
        if isinstance(channel_colors, (str, bytes)) or not isinstance(channel_colors, Sequence):
            raise ValueError("channel_colors must be a sequence of color specifications")
        if len(channel_colors) != imp.n_channels:
            raise ValueError(
                f"channel_colors has {len(channel_colors)} entries; "
                f"expected {imp.n_channels}"
            )
        parsed_colors = [_parse_color_rgb(spec) for spec in channel_colors]
        if imp.n_channels > 1:
            imp = wrap_composite(imp, mode=COMPOSITE, channels=imp.n_channels)
            if imp.n_slices > 1 or imp.n_frames > 1:
                imp.open_as_hyperstack = True
            for c_idx, rgb_triple in enumerate(parsed_colors):
                lo, hi = imp.luts[c_idx].min, imp.luts[c_idx].max
                lut = lut_from_color(rgb_triple)
                lut.min, lut.max = lo, hi
                composite_image.set_channel_lut(imp, lut, c_idx + 1)
        else:
            lo, hi = imp.luts[0].min, imp.luts[0].max
            lut = lut_from_color(parsed_colors[0])
            lut.min, lut.max = lo, hi
            imp.luts = [lut]
            imp._color_model = lut.copy()
            imp.custom_luts = True

    return imp


def _build_single_channel_image(
    src: ImagePlus,
    planes_5d: np.ndarray,
    *,
    title: str,
    image_type: int,
    single_lut: Lut,
    channel_label: str | None,
    slice_labels: list[str] | None,
    custom_lut: bool,
) -> ImagePlus:
    """Construct a single-channel `ImagePlus` with non-composite state and copied metadata."""
    dst = ImagePlus(
        title,
        ArrayPlanes(np.array(planes_5d, copy=True, order="C")),
        image_type=image_type,
    )
    _clone_calibration(src, dst)
    _copy_non_channel_props(src, dst)
    dst.composite = False
    dst.display_mode = None
    dst.luts = [single_lut.copy()]
    dst._color_model = single_lut.copy()
    dst.custom_luts = custom_lut
    dst.dimensions_set = bool(src.dimensions_set)
    dst.signed_int = bool(src.signed_int) and image_type != COLOR_RGB
    n_t, n_z = planes_5d.shape[0], planes_5d.shape[1]
    dst.open_as_hyperstack = bool(n_t > 1 and n_z > 1)
    if channel_label is not None:
        dst.set_prop("OME.ChannelNames", channel_label)
    if slice_labels is not None:
        dst.slice_labels = list(slice_labels)
    return dst


def split_channels(imp: ImagePlus) -> list[ImagePlus]:
    """Split a multi-channel or `COLOR_RGB` `ImagePlus` into single-channel `ImagePlus` objects."""
    _require_image_plus(imp)
    arr5d = _planes_to_5d(imp)
    n_t, n_z, n_c = arr5d.shape[:3]
    labels = _resolve_channel_labels(imp)
    has_ome = _read_ome_channel_names(imp) is not None

    if imp.image_type == COLOR_RGB:
        if n_c != 1:
            raise ValueError(
                f"COLOR_RGB image with n_channels={n_c} != 1 cannot be split cleanly"
            )
        rgb_u8 = _unpack_rgb_view(arr5d[:, :, 0, :, :])  # (nT, nZ, H, W, 3)
        lo, hi = imp.display_range()
        base_lut = Lut(grayscale().palette, min=lo, max=hi)
        src_labels = (
            list(imp.slice_labels)
            if imp.slice_labels is not None and len(imp.slice_labels) == n_t * n_z
            else None
        )
        out: list[ImagePlus] = []
        for idx, ch_name in enumerate(labels):
            ch_planes = rgb_u8[..., idx][:, :, np.newaxis, :, :]
            ch_title = f"{imp.title} - {ch_name}" if imp.title else ch_name
            out.append(
                _build_single_channel_image(
                    imp,
                    ch_planes,
                    title=ch_title,
                    image_type=GRAY8,
                    single_lut=base_lut,
                    channel_label=ch_name if has_ome else None,
                    slice_labels=src_labels,
                    custom_lut=False,
                )
            )
        return out

    has_slice_labels = (
        imp.slice_labels is not None and len(imp.slice_labels) == n_t * n_z * n_c
    )
    out = []
    for c_idx in range(n_c):
        ch_name = labels[c_idx]
        ch_planes = arr5d[:, :, c_idx : c_idx + 1, :, :]
        ch_title = f"{imp.title} - {ch_name}" if imp.title else ch_name
        ch_lut = imp.luts[c_idx].copy()
        if has_slice_labels:
            assert imp.slice_labels is not None
            ch_slice_labels: list[str] | None = [
                imp.slice_labels[(t_i * n_z + z_i) * n_c + c_idx]
                for t_i in range(n_t)
                for z_i in range(n_z)
            ]
        else:
            ch_slice_labels = None
        channel = _build_single_channel_image(
            imp,
            ch_planes,
            title=ch_title,
            image_type=imp.image_type,
            single_lut=ch_lut,
            channel_label=ch_name if has_ome else None,
            slice_labels=ch_slice_labels,
            custom_lut=bool(imp.custom_luts) or (not ch_lut.is_default()),
        )
        _slice_ome_metadata(channel, [c_idx], range(n_z), range(n_t))
        out.append(channel)
    return out


def _channel_plane_default_range(plane: np.ndarray, image_type: int) -> tuple[float, float]:
    """Compute default `(min, max)` display range for a single channel's first plane."""
    if image_type == GRAY8:
        return (0.0, 255.0)
    if image_type == GRAY32:
        with np.errstate(all="ignore"):
            return float_processor.find_min_and_max(plane)
    return (float(plane.min()), float(plane.max()))


def merge_channels(
    channels: Sequence[ImagePlus | np.ndarray],
    *,
    channel_names: Sequence[str | None] | None = None,
    colors: Sequence[str | tuple[int, int, int]] | None = None,
    display_ranges: Sequence[tuple[float, float]] | None = None,
    mode: str = "composite",
    title: str = "Merged",
) -> ImagePlus:
    """Merge single-channel `ImagePlus` or 2D/3D/4D arrays into a calibrated `CompositeImage`."""
    raw_channels: Any = channels
    if isinstance(raw_channels, (str, bytes)) or not isinstance(raw_channels, Sequence):
        raise ValueError("channels must be a non-empty sequence of ImagePlus or arrays")
    if len(raw_channels) == 0:
        raise ValueError("channels must not be empty")
    raw_cmode: Any = mode
    if not isinstance(raw_cmode, str) or raw_cmode.lower() not in _COMPOSITE_MODES:
        raise ValueError(
            f"mode must be one of {tuple(_COMPOSITE_MODES)}; got {mode!r}"
        )
    cm_mode = _COMPOSITE_MODES[raw_cmode.lower()]
    n_c = len(raw_channels)

    if channel_names is not None:
        raw_cnames: Any = channel_names
        if isinstance(raw_cnames, (str, bytes)) or not isinstance(raw_cnames, Sequence):
            raise ValueError("channel_names must be a sequence")
        if len(raw_cnames) != n_c:
            raise ValueError(
                f"channel_names has {len(raw_cnames)} entries; expected {n_c}"
            )

    parsed_colors: list[tuple[int, int, int]] | None = None
    if colors is not None:
        raw_colors: Any = colors
        if isinstance(raw_colors, (str, bytes)) or not isinstance(raw_colors, Sequence):
            raise ValueError("colors must be a sequence of color specifications")
        if len(raw_colors) != n_c:
            raise ValueError(f"colors has {len(raw_colors)} entries; expected {n_c}")
        parsed_colors = [_parse_color_rgb(spec) for spec in raw_colors]

    parsed_ranges: list[tuple[float, float]] | None = None
    if display_ranges is not None:
        raw_dranges: Any = display_ranges
        if isinstance(raw_dranges, (str, bytes)) or not isinstance(raw_dranges, Sequence):
            raise ValueError("display_ranges must be a sequence of (min, max) pairs")
        if len(raw_dranges) != n_c:
            raise ValueError(
                f"display_ranges has {len(raw_dranges)} entries; expected {n_c}"
            )
        parsed_ranges = []
        for idx, rng in enumerate(raw_dranges):
            raw_rng: Any = rng
            if isinstance(raw_rng, (str, bytes)) or not hasattr(raw_rng, "__len__") or len(raw_rng) != 2:
                raise ValueError(
                    f"display_ranges[{idx}] must be a (min, max) pair; got {rng!r}"
                )
            lo = _validate_float_scalar(raw_rng[0], f"display_ranges[{idx}][0]")
            hi = _validate_float_scalar(raw_rng[1], f"display_ranges[{idx}][1]")
            if lo > hi:
                raise ValueError(
                    f"display_ranges[{idx}] must satisfy lo <= hi; got ({lo}, {hi})"
                )
            parsed_ranges.append((lo, hi))

    arrays_4d: list[np.ndarray] = []
    source_imps: list[ImagePlus | None] = []
    first_src: ImagePlus | None = None

    for idx, ch in enumerate(channels):
        if isinstance(ch, ImagePlus):
            if ch.image_type == COLOR_RGB:
                raise ValueError(
                    f"channels[{idx}] is COLOR_RGB; call split_channels() first"
                )
            if ch.n_channels != 1:
                raise ValueError(
                    f"channels[{idx}] has {ch.n_channels} channels; expected a single-channel "
                    "ImagePlus (call split_channels() first)"
                )
            arr5d = _planes_to_5d(ch)
            arrays_4d.append(arr5d[:, :, 0, :, :])
            source_imps.append(ch)
            if first_src is None:
                first_src = ch
        else:
            arr = np.asarray(ch)
            if 0 in arr.shape:
                raise ValueError(
                    f"channels[{idx}] has empty dimension(s): shape {arr.shape}"
                )
            if not (
                arr.dtype == np.bool_
                or np.issubdtype(arr.dtype, np.integer)
                or np.issubdtype(arr.dtype, np.floating)
            ):
                raise TypeError(
                    f"Unsupported dtype {arr.dtype} for channels[{idx}]"
                )
            if arr.ndim == 2:
                arr4 = arr[np.newaxis, np.newaxis, :, :]
            elif arr.ndim == 3:
                arr4 = arr[np.newaxis, :, :, :]
            elif arr.ndim == 4:
                arr4 = arr
            elif arr.ndim == 5 and arr.shape[2] == 1:
                arr4 = arr[:, :, 0, :, :]
            else:
                raise ValueError(
                    f"channels[{idx}] must be 2D (H, W), 3D (Z, H, W), or 4D (T, Z, H, W); "
                    f"got shape {arr.shape}"
                )
            if arr4.dtype == np.bool_:
                arr4 = np.where(arr4, np.uint8(255), np.uint8(0))
            arrays_4d.append(arr4)
            source_imps.append(None)

    expected_shape = arrays_4d[0].shape
    for idx, arr4 in enumerate(arrays_4d[1:], start=1):
        if arr4.shape != expected_shape:
            raise ValueError(
                f"channels[{idx}] shape {arr4.shape} does not match channel 0 shape {expected_shape}"
            )

    promoted_dtype = np.result_type(*(a.dtype for a in arrays_4d))
    promoted_arrays = [np.asarray(a, dtype=promoted_dtype) for a in arrays_4d]
    stacked = np.stack(promoted_arrays, axis=2)  # (nT, nZ, nC, H, W)
    coerced, image_type = _coerce_pixel_array(stacked)

    dst = ImagePlus(title, ArrayPlanes(coerced), image_type=image_type)
    if first_src is not None:
        _clone_calibration(first_src, dst)
        _copy_non_channel_props(first_src, dst)
    _merge_ome_metadata(source_imps, dst)

    dst = wrap_composite(dst, mode=cm_mode, channels=n_c)
    if n_c > 1 and (dst.n_slices > 1 or dst.n_frames > 1):
        dst.open_as_hyperstack = True

    has_custom_source_lut = any(
        src is not None and (src.custom_luts or not src.luts[0].is_default())
        for src in source_imps
    )

    for c_idx in range(n_c):
        src = source_imps[c_idx]
        if parsed_colors is not None:
            pal = lut_from_color(parsed_colors[c_idx]).palette
        elif src is not None and has_custom_source_lut:
            pal = src.luts[0].palette.copy()
        else:
            default_rgb = COLORS[c_idx] if c_idx < MAX_CHANNELS else (255, 255, 255)
            pal = lut_from_color(default_rgb).palette

        if parsed_ranges is not None:
            lo, hi = parsed_ranges[c_idx]
        elif src is not None:
            if src.luts[0].is_set:
                lo, hi = float(src.luts[0].min), float(src.luts[0].max)  # type: ignore[arg-type]
            else:
                lo, hi = _channel_plane_default_range(coerced[0, 0, c_idx], image_type)
        else:
            lo, hi = _channel_plane_default_range(coerced[0, 0, c_idx], image_type)

        lut = Lut(pal, min=lo, max=hi)
        if parsed_colors is not None or has_custom_source_lut:
            composite_image.set_channel_lut(dst, lut, c_idx + 1)
        else:
            dst.luts[c_idx] = lut

    if parsed_colors is None and not has_custom_source_lut:
        dst.custom_luts = False

    if channel_names is not None:
        _apply_validated_channel_names(dst, channel_names)
    else:
        inferred_names: list[str | None] = []
        any_inferred = False
        for src in source_imps:
            if src is not None:
                parts = _read_ome_channel_names(src)
                if parts is not None and len(parts) == 1 and parts[0]:
                    inferred_names.append(parts[0])
                    any_inferred = True
                    continue
            inferred_names.append(None)
        if any_inferred:
            _apply_channel_names(dst, inferred_names)

    return dst


def _resolve_axis_indices(
    spec: int | slice | Sequence[int] | None,
    length: int,
    axis_name: str,
) -> tuple[list[int], slice | None]:
    """Return the selected indices and a basic slice when a view is possible."""
    if spec is None:
        return list(range(length)), slice(None)

    if isinstance(spec, (bool, np.bool_)):
        raise ValueError(f"{axis_name} index cannot be a boolean; got {spec!r}")

    if isinstance(spec, (int, np.integer)):
        raw_idx = int(spec)
        idx = raw_idx + length if raw_idx < 0 else raw_idx
        if idx < 0 or idx >= length:
            raise IndexError(
                f"{axis_name} index {raw_idx} out of range for axis length {length}"
            )
        return [idx], slice(idx, idx + 1)

    if isinstance(spec, slice):
        for bound_name, bound in (("start", spec.start), ("stop", spec.stop), ("step", spec.step)):
            if bound is not None and (
                isinstance(bound, (bool, np.bool_)) or not isinstance(bound, (int, np.integer))
            ):
                raise ValueError(
                    f"{axis_name} slice {bound_name} must be an integer or None; got {bound!r}"
                )
        s_val = int(spec.start) if spec.start is not None else None
        e_val = int(spec.stop) if spec.stop is not None else None
        st_val = int(spec.step) if spec.step is not None else None
        norm_slice = slice(s_val, e_val, st_val)
        start, stop, step = norm_slice.indices(length)
        indices = list(range(start, stop, step))
        if not indices:
            raise ValueError(
                f"{axis_name} slice {spec!r} selected 0 elements from axis length {length}"
            )
        return indices, norm_slice

    if isinstance(spec, (str, bytes)):
        raise ValueError(f"{axis_name} selection cannot be a str/bytes; got {spec!r}")

    if isinstance(spec, np.ndarray):
        if spec.dtype == np.bool_:
            raise ValueError(f"{axis_name} selection cannot be a boolean array")
        if spec.ndim != 1:
            raise ValueError(
                f"{axis_name} array selection must be 1D; got shape {spec.shape}"
            )

    if not isinstance(spec, Sequence) and not isinstance(spec, np.ndarray):
        raise ValueError(
            f"{axis_name} must be int, slice, Sequence[int], or None; got {type(spec).__name__}"
        )

    if len(spec) == 0:
        raise ValueError(f"{axis_name} selection cannot be empty")

    indices = []
    for item in spec:
        if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
            raise ValueError(
                f"{axis_name} sequence elements must be non-boolean integers; got {item!r}"
            )
        raw_idx = int(item)
        idx = raw_idx + length if raw_idx < 0 else raw_idx
        if idx < 0 or idx >= length:
            raise IndexError(
                f"{axis_name} index {raw_idx} out of range for axis length {length}"
            )
        indices.append(idx)
    return indices, None


def _merge_ome_metadata(
    source_imps: Sequence[ImagePlus | None],
    dst: ImagePlus,
) -> None:
    """Combine per-channel `OME.Channels` and `OME.Planes` metadata across merged sources."""
    for prop_getter in (lambda im: im.props, lambda im: im.get_properties()):
        dst_props = prop_getter(dst)
        if dst_props is None:
            continue
        dst_props.pop("OME.Channels", None)
        dst_props.pop("OME.Planes", None)

        merged_channels: list[dict[str, Any]] = []
        any_channels = False
        merged_planes: list[dict[str, Any]] = []
        any_planes = False

        for c_idx, src in enumerate(source_imps):
            src_props = prop_getter(src) if src is not None else None
            ch_entry: dict[str, Any] = {}
            if src_props and isinstance(src_props.get("OME.Channels"), str):
                try:
                    recs = json.loads(src_props["OME.Channels"])
                except (ValueError, RecursionError):
                    recs = None
                if isinstance(recs, list) and recs and isinstance(recs[0], dict):
                    ch_entry = dict(recs[0])
                    any_channels = True
            merged_channels.append(ch_entry)

            if src_props and isinstance(src_props.get("OME.Planes"), str):
                try:
                    precs = json.loads(src_props["OME.Planes"])
                except (ValueError, RecursionError):
                    precs = None
                if isinstance(precs, list):
                    for rec in precs:
                        if isinstance(rec, dict):
                            merged_planes.append({**rec, "TheC": c_idx})
                            any_planes = True

        if any_channels:
            dst_props["OME.Channels"] = json.dumps(merged_channels, ensure_ascii=False)
        if any_planes:
            dst_props["OME.Planes"] = json.dumps(merged_planes, ensure_ascii=False)


def _slice_ome_metadata(
    dst: ImagePlus, c_idx: Sequence[int], z_idx: Sequence[int], t_idx: Sequence[int]
) -> None:
    """Reindex copied OME records, keeping repeated selections and sparse planes."""
    for props in (dst.props, dst.get_properties()):
        if not props:
            continue
        for key in ("OME.Channels", "OME.Planes"):
            raw = props.pop(key, None)
            if not isinstance(raw, str):
                continue
            try:
                records = json.loads(raw)
            except (ValueError, RecursionError):
                continue
            if not isinstance(records, list):
                continue
            selected: list[dict[str, Any]]
            if key == "OME.Channels":
                # Keep placeholders so a missing entry cannot shift a fluorophore.
                selected = [
                    records[c] if c < len(records) and isinstance(records[c], dict) else {}
                    for c in c_idx
                ]
            else:
                by_position = {}
                for record in records:
                    if not isinstance(record, dict):
                        continue
                    position = tuple(record.get(axis, 0) for axis in ("TheT", "TheZ", "TheC"))
                    if all(isinstance(v, int) and not isinstance(v, bool) for v in position):
                        by_position[position] = record
                selected = [
                    {**by_position[source], "TheT": t, "TheZ": z, "TheC": c}
                    for t, ti in enumerate(t_idx)
                    for z, zi in enumerate(z_idx)
                    for c, ci in enumerate(c_idx)
                    if (source := (ti, zi, ci)) in by_position
                ]
            props[key] = json.dumps(selected, ensure_ascii=False)


def slice_hyperstack(
    imp: ImagePlus,
    *,
    c: int | slice | Sequence[int] | None = None,
    z: int | slice | Sequence[int] | None = None,
    t: int | slice | Sequence[int] | None = None,
    copy: bool = True,
) -> ImagePlus:
    """Slice a hyperstack along `(C, Z, T)` while preserving calibrated Z positions.

    Calibrated Z selections require a uniform positive stride. Calibrated T
    selections allow either direction with a uniform nonzero stride.
    Arbitrary permutations of an uncalibrated stack use the output plane indices.
    """
    _require_image_plus(imp)
    n_t, n_z, n_c, _, _ = imp.planes.shape

    c_idx, c_basic = _resolve_axis_indices(c, n_c, "c")
    z_idx, z_basic = _resolve_axis_indices(z, n_z, "z")
    t_idx, t_basic = _resolve_axis_indices(t, n_t, "t")

    # A single selected plane or frame retains its original sampling interval.
    z_step = z_idx[1] - z_idx[0] if len(z_idx) > 1 else 1
    regular_z = z_step > 0 and all(i == z_idx[0] + k * z_step for k, i in enumerate(z_idx))
    if not regular_z:
        cal = imp.calibration
        if cal.pixel_depth != 1 or cal.z_origin != 0 or cal.get_z_unit() != "pixel":
            raise ValueError("Calibrated Z selection requires a uniform positive stride")

    t_step = 1
    if len(t_idx) > 1 and float(imp.calibration.frame_interval) > 0.0:
        t_step = t_idx[1] - t_idx[0]
        regular_t = t_step != 0 and all(i == t_idx[0] + k * t_step for k, i in enumerate(t_idx))
        if not regular_t:
            raise ValueError("Calibrated T selection requires a uniform nonzero stride")

    arr5d = _planes_to_5d(imp)
    if c_basic is not None and z_basic is not None and t_basic is not None:
        sub = arr5d[t_basic, z_basic, c_basic]
    else:
        sub = arr5d[np.ix_(t_idx, z_idx, c_idx)]

    if copy:
        sub = np.array(sub, copy=True, order="C")

    dst = ImagePlus(imp.title, ArrayPlanes(sub), image_type=imp.image_type)
    _clone_calibration(imp, dst)
    _copy_non_channel_props(imp, dst)
    _slice_ome_metadata(dst, c_idx, z_idx, t_idx)

    if regular_z:
        cal = dst.calibration
        cal.z_origin = (cal.z_origin - z_idx[0]) / z_step
        cal.pixel_depth *= z_step
    if n_z > 1 and len(z_idx) == 1:
        # Even the first plane (zero Z origin) retains its voxel thickness.
        dst.set_property(_Z_SLICE_PROPERTY, True)
    if abs(t_step) > 1:
        dst.calibration.frame_interval = float(dst.calibration.frame_interval) * abs(t_step)

    new_n_t, new_n_z, new_n_c = sub.shape[:3]
    sliced_luts = [imp.luts[ci].copy() for ci in c_idx]

    if new_n_c == 1:
        dst.composite = False
        dst.display_mode = None
        dst.luts = [sliced_luts[0]]
        dst._color_model = sliced_luts[0].copy()
        dst.custom_luts = bool(imp.custom_luts)
    elif imp.composite:
        mode = imp.display_mode if imp.display_mode is not None else COMPOSITE
        dst = wrap_composite(dst, mode=mode, channels=new_n_c)
        for i, lut in enumerate(sliced_luts):
            dst.luts[i] = lut
        dst.custom_luts = bool(imp.custom_luts)
        if imp._color_model is not None:
            dst._color_model = imp._color_model.copy()
    else:
        dst.composite = False
        dst.display_mode = None
        dst.luts = sliced_luts
        dst._color_model = sliced_luts[0].copy()
        dst.custom_luts = bool(imp.custom_luts)

    n_multi_axes = (new_n_c > 1) + (new_n_z > 1) + (new_n_t > 1)
    dst.open_as_hyperstack = n_multi_axes >= 2
    dst.dimensions_set = bool(imp.dimensions_set)
    dst.signed_int = bool(imp.signed_int)

    ome_parts = _read_ome_channel_names(imp)
    sliced_names: list[str] | None = None
    if ome_parts is not None:
        if imp.image_type == COLOR_RGB and len(ome_parts) == 3:
            dst.set_prop("OME.ChannelNames", "\n".join(ome_parts))
        elif len(ome_parts) == n_c:
            sliced_names = [
                ome_parts[ci] if ome_parts[ci] else f"C{ci + 1}" for ci in c_idx
            ]
            dst.set_prop("OME.ChannelNames", "\n".join(sliced_names))

    if imp.slice_labels is not None and len(imp.slice_labels) == n_t * n_z * n_c:
        dst.slice_labels = [
            imp.slice_labels[(ti * n_z + zi) * n_c + ci]
            for ti in t_idx
            for zi in z_idx
            for ci in c_idx
        ]
    elif sliced_names is not None and (new_n_c > 1 or new_n_t * new_n_z == 1):
        dst.slice_labels = [
            sliced_names[ci]
            for _ti in range(new_n_t)
            for _zi in range(new_n_z)
            for ci in range(new_n_c)
        ]

    return dst


def _reduce_hyperstack_axis(
    sub: np.ndarray,
    proj_axis: int,
    method: str,
) -> np.ndarray:
    """Reduce `sub` along `proj_axis` (keeping dims) without emitting `RuntimeWarning`s."""
    is_int = np.issubdtype(sub.dtype, np.integer)
    with np.errstate(all="ignore"):
        if method == "max":
            if is_int:
                return np.max(sub, axis=proj_axis, keepdims=True)
            work = sub.astype(np.float32, copy=False)
            valid = ~np.isnan(work)
            any_valid = np.any(valid, axis=proj_axis, keepdims=True)
            filled = np.where(valid, work, np.float32(-np.inf))
            return np.where(
                any_valid, np.max(filled, axis=proj_axis, keepdims=True), np.float32(np.nan)
            )

        if method == "min":
            if is_int:
                return np.min(sub, axis=proj_axis, keepdims=True)
            work = sub.astype(np.float32, copy=False)
            valid = ~np.isnan(work)
            any_valid = np.any(valid, axis=proj_axis, keepdims=True)
            filled = np.where(valid, work, np.float32(np.inf))
            return np.where(
                any_valid, np.min(filled, axis=proj_axis, keepdims=True), np.float32(np.nan)
            )

        work_f = sub.astype(np.float64, copy=False)
        if is_int:
            if method == "sum":
                return np.sum(work_f, axis=proj_axis, keepdims=True).astype(np.float32)
            if method == "mean":
                return np.mean(work_f, axis=proj_axis, keepdims=True).astype(np.float32)
            if method == "std":
                return np.std(work_f, axis=proj_axis, keepdims=True).astype(np.float32)
            return np.median(work_f, axis=proj_axis, keepdims=True).astype(np.float32)

        valid = ~np.isnan(work_f)
        if method == "sum":
            return np.sum(
                np.where(valid, work_f, 0.0), axis=proj_axis, keepdims=True
            ).astype(np.float32)

        count = np.sum(valid, axis=proj_axis, keepdims=True)
        if method == "mean":
            total = np.sum(np.where(valid, work_f, 0.0), axis=proj_axis, keepdims=True)
            res = np.where(count > 0, total / np.maximum(count, 1), np.nan)
            return res.astype(np.float32)

        if method == "std":
            total = np.sum(np.where(valid, work_f, 0.0), axis=proj_axis, keepdims=True)
            mean_arr = total / np.maximum(count, 1)
            diff = np.where(valid, work_f - mean_arr, 0.0)
            var = np.sum(diff * diff, axis=proj_axis, keepdims=True) / np.maximum(count, 1)
            res = np.where(count > 0, np.sqrt(np.maximum(var, 0.0)), np.nan)
            return res.astype(np.float32)

        # "median": compute nanmedian only across columns that contain at least one non-NaN value.
        moved = np.moveaxis(work_f, proj_axis, 0)
        out_shape = moved.shape[1:]
        flat = moved.reshape(moved.shape[0], -1)
        any_valid_col = np.any(~np.isnan(flat), axis=0)
        out_flat = np.full(flat.shape[1], np.nan, dtype=np.float32)
        if np.any(any_valid_col):
            out_flat[any_valid_col] = np.nanmedian(
                flat[:, any_valid_col], axis=0
            ).astype(np.float32)
        return np.expand_dims(out_flat.reshape(out_shape), axis=proj_axis)


def _reduce_virtual_hyperstack(
    imp: ImagePlus,
    ax_lower: str,
    meth_lower: str,
    s_idx: int,
    e_idx: int,
) -> tuple[np.ndarray, int]:
    """Stream `imp.planes.plane(t, z, c)` slice-by-slice in O(1) plane RAM for `project_hyperstack`."""
    planes = imp.planes
    n_t, n_z, n_c, h, w = planes.shape
    plane_dtype = np.dtype(planes.dtype)
    new_n_t = n_t if ax_lower == "z" else 1
    new_n_z = 1 if ax_lower == "z" else n_z
    k_len = e_idx - s_idx

    def _get_plane(t_out: int, z_out: int, c_idx: int, k_idx: int) -> np.ndarray:
        if ax_lower == "z":
            return np.asarray(planes.plane(t_out, k_idx, c_idx))
        return np.asarray(planes.plane(k_idx, z_out, c_idx))

    if imp.image_type == COLOR_RGB:
        if meth_lower in ("max", "min", "mean"):
            out_5d = np.empty((new_n_t, new_n_z, 1, h, w), dtype=np.uint32)
            for t_out in range(new_n_t):
                for z_out in range(new_n_z):
                    if meth_lower == "mean":
                        acc_f = np.zeros((h, w, 3), dtype=np.float64)
                        for k_idx in range(s_idx, e_idx):
                            acc_f += _unpack_rgb_view(_get_plane(t_out, z_out, 0, k_idx))
                        res_u8 = _cast_to_dtype(acc_f / float(k_len), np.dtype(np.uint8))
                    else:
                        acc_u8 = _unpack_rgb_view(_get_plane(t_out, z_out, 0, s_idx)).copy()
                        op = np.maximum if meth_lower == "max" else np.minimum
                        for k_idx in range(s_idx + 1, e_idx):
                            op(acc_u8, _unpack_rgb_view(_get_plane(t_out, z_out, 0, k_idx)), out=acc_u8)
                        res_u8 = acc_u8
                    out_5d[t_out, z_out, 0] = color_processor.pack_rgb(res_u8)
            return out_5d, COLOR_RGB

        if meth_lower in ("sum", "std"):
            out_5d = np.empty((new_n_t, new_n_z, 1, h, w), dtype=np.float32)
            for t_out in range(new_n_t):
                for z_out in range(new_n_z):
                    if meth_lower == "sum":
                        acc_s = np.zeros((h, w), dtype=np.float64)
                        for k_idx in range(s_idx, e_idx):
                            rgb = _unpack_rgb_view(_get_plane(t_out, z_out, 0, k_idx)).astype(np.float64)
                            acc_s += 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
                        out_5d[t_out, z_out, 0] = acc_s.astype(np.float32)
                    else:
                        mean_arr = np.zeros((h, w), dtype=np.float64)
                        m2_arr = np.zeros((h, w), dtype=np.float64)
                        for step, k_idx in enumerate(range(s_idx, e_idx), start=1):
                            rgb = _unpack_rgb_view(_get_plane(t_out, z_out, 0, k_idx)).astype(np.float64)
                            lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
                            delta = lum - mean_arr
                            mean_arr += delta / float(step)
                            m2_arr += delta * (lum - mean_arr)
                        out_5d[t_out, z_out, 0] = np.sqrt(
                            np.maximum(m2_arr / float(k_len), 0.0)
                        ).astype(np.float32)
            return out_5d, GRAY32

        # "median" on COLOR_RGB: materialize only the projected slice stack per (t_out, z_out).
        out_5d = np.empty((new_n_t, new_n_z, 1, h, w), dtype=np.uint32)
        for t_out in range(new_n_t):
            for z_out in range(new_n_z):
                stack_rgb = np.empty((k_len, h, w, 3), dtype=np.uint8)
                for idx_k, k_idx in enumerate(range(s_idx, e_idx)):
                    stack_rgb[idx_k] = _unpack_rgb_view(_get_plane(t_out, z_out, 0, k_idx))
                ch_res = [
                    _cast_to_dtype(
                        _reduce_hyperstack_axis(stack_rgb[..., ch], 0, "median")[0],
                        np.dtype(np.uint8),
                    )
                    for ch in range(3)
                ]
                out_5d[t_out, z_out, 0] = color_processor.pack_rgb(np.stack(ch_res, axis=-1))
        return out_5d, COLOR_RGB

    is_int = np.issubdtype(plane_dtype, np.integer)
    if meth_lower in ("max", "min"):
        out_dtype = plane_dtype
        out_type = imp.image_type
    else:
        out_dtype = np.dtype(np.float32)
        out_type = GRAY32

    out_5d = np.empty((new_n_t, new_n_z, n_c, h, w), dtype=out_dtype)
    with np.errstate(all="ignore"):
        for t_out in range(new_n_t):
            for z_out in range(new_n_z):
                for c_idx in range(n_c):
                    if meth_lower == "median":
                        stack_k = np.empty((k_len, h, w), dtype=plane_dtype)
                        for idx_k, k_idx in enumerate(range(s_idx, e_idx)):
                            stack_k[idx_k] = _get_plane(t_out, z_out, c_idx, k_idx)
                        out_5d[t_out, z_out, c_idx] = _reduce_hyperstack_axis(
                            stack_k, 0, "median"
                        )[0]
                    elif meth_lower in ("max", "min"):
                        if is_int:
                            acc = _get_plane(t_out, z_out, c_idx, s_idx).copy()
                            op = np.maximum if meth_lower == "max" else np.minimum
                            for k_idx in range(s_idx + 1, e_idx):
                                op(acc, _get_plane(t_out, z_out, c_idx, k_idx), out=acc)
                            out_5d[t_out, z_out, c_idx] = acc
                        else:
                            acc_f = np.full((h, w), np.float32(np.nan), dtype=np.float32)
                            any_valid = np.zeros((h, w), dtype=bool)
                            op = np.maximum if meth_lower == "max" else np.minimum
                            for k_idx in range(s_idx, e_idx):
                                cur = _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float32, copy=False)
                                valid = ~np.isnan(cur)
                                if not np.any(valid):
                                    continue
                                first_m = valid & ~any_valid
                                update_m = valid & any_valid
                                if np.any(first_m):
                                    acc_f[first_m] = cur[first_m]
                                if np.any(update_m):
                                    acc_f[update_m] = op(acc_f[update_m], cur[update_m])
                                any_valid |= valid
                            out_5d[t_out, z_out, c_idx] = acc_f
                    elif meth_lower == "sum":
                        sum_acc = np.zeros((h, w), dtype=np.float64)
                        for k_idx in range(s_idx, e_idx):
                            cur = _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float64, copy=False)
                            if is_int:
                                sum_acc += cur
                            else:
                                sum_acc += np.where(np.isnan(cur), 0.0, cur)
                        out_5d[t_out, z_out, c_idx] = sum_acc.astype(np.float32)
                    elif meth_lower == "mean":
                        sum_acc = np.zeros((h, w), dtype=np.float64)
                        if is_int:
                            for k_idx in range(s_idx, e_idx):
                                sum_acc += _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float64, copy=False)
                            out_5d[t_out, z_out, c_idx] = (sum_acc / float(k_len)).astype(np.float32)
                        else:
                            count_arr = np.zeros((h, w), dtype=np.int64)
                            for k_idx in range(s_idx, e_idx):
                                cur = _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float64, copy=False)
                                valid = ~np.isnan(cur)
                                count_arr += valid
                                sum_acc += np.where(valid, cur, 0.0)
                            res = np.where(count_arr > 0, sum_acc / np.maximum(count_arr, 1), np.nan)
                            out_5d[t_out, z_out, c_idx] = res.astype(np.float32)
                    else:  # "std" via Welford online accumulation
                        mean_arr = np.zeros((h, w), dtype=np.float64)
                        m2_arr = np.zeros((h, w), dtype=np.float64)
                        if is_int:
                            for step, k_idx in enumerate(range(s_idx, e_idx), start=1):
                                cur = _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float64, copy=False)
                                delta = cur - mean_arr
                                mean_arr += delta / float(step)
                                m2_arr += delta * (cur - mean_arr)
                            out_5d[t_out, z_out, c_idx] = np.sqrt(
                                np.maximum(m2_arr / float(k_len), 0.0)
                            ).astype(np.float32)
                        else:
                            count_arr = np.zeros((h, w), dtype=np.int64)
                            for k_idx in range(s_idx, e_idx):
                                cur = _get_plane(t_out, z_out, c_idx, k_idx).astype(np.float64, copy=False)
                                valid = ~np.isnan(cur)
                                if not np.any(valid):
                                    continue
                                x_val = np.where(valid, cur, 0.0)
                                count_arr += valid
                                inv_c = 1.0 / np.maximum(count_arr, 1)
                                delta = np.where(valid, x_val - mean_arr, 0.0)
                                mean_arr += delta * inv_c
                                delta2 = np.where(valid, x_val - mean_arr, 0.0)
                                m2_arr += delta * delta2
                            var_arr = m2_arr / np.maximum(count_arr, 1)
                            res = np.where(count_arr > 0, np.sqrt(np.maximum(var_arr, 0.0)), np.nan)
                            out_5d[t_out, z_out, c_idx] = res.astype(np.float32)
    return out_5d, out_type


def project_hyperstack(
    imp: ImagePlus,
    *,
    axis: str = "z",
    method: str = "max",
    start: int | None = None,
    stop: int | None = None,
) -> ImagePlus:
    """Project a 5D hyperstack along `'z'` or `'t'` across all `(C, remaining T/Z)`."""
    _require_image_plus(imp)
    raw_ax: Any = axis
    if not isinstance(raw_ax, str) or raw_ax.lower() not in ("z", "t"):
        raise ValueError(f"axis must be 'z' or 't'; got {axis!r}")
    ax_lower = raw_ax.lower()

    raw_meth: Any = method
    if not isinstance(raw_meth, str) or raw_meth.lower() not in _HYPERSTACK_PROJ_METHODS:
        raise ValueError(
            f"method must be one of {tuple(sorted(_HYPERSTACK_PROJ_METHODS))}; got {method!r}"
        )
    meth_lower = raw_meth.lower()

    for b_name, b_val in (("start", start), ("stop", stop)):
        if b_val is not None and (
            isinstance(b_val, (bool, np.bool_)) or not isinstance(b_val, (int, np.integer))
        ):
            raise ValueError(f"{b_name} must be an integer or None; got {b_val!r}")

    n_t, n_z, n_c, _, _ = imp.planes.shape
    ax_len = n_z if ax_lower == "z" else n_t
    proj_axis = 1 if ax_lower == "z" else 0

    s_val = int(start) if start is not None else None
    e_val = int(stop) if stop is not None else None
    s_idx, e_idx, _ = slice(s_val, e_val).indices(ax_len)
    if s_idx >= e_idx:
        raise ValueError(
            f"Empty projection range [{start}:{stop}] for axis '{ax_lower}' of length {ax_len}"
        )

    if imp.image_type == COLOR_RGB and n_c != 1:
        raise ValueError(
            f"COLOR_RGB image with n_channels={n_c} != 1 cannot be projected"
        )

    out_title = f"Project_{meth_lower}_{imp.title}" if imp.title else f"Project_{meth_lower}"

    if imp.planes.is_virtual():
        out_5d, out_type = _reduce_virtual_hyperstack(imp, ax_lower, meth_lower, s_idx, e_idx)
        dst = ImagePlus(out_title, ArrayPlanes(out_5d), image_type=out_type)
        _clone_calibration(imp, dst)
        _copy_non_channel_props(imp, dst)
        if imp.image_type == COLOR_RGB:
            ome_parts = _read_ome_channel_names(imp)
            if ome_parts is not None and out_type == COLOR_RGB:
                dst.set_prop("OME.ChannelNames", "\n".join(ome_parts))
            return dst
    else:
        arr5d = _planes_to_5d(imp)
        sub = arr5d[:, s_idx:e_idx, :, :, :] if ax_lower == "z" else arr5d[s_idx:e_idx, :, :, :, :]

        if imp.image_type == COLOR_RGB:
            rgb_u8 = _unpack_rgb_view(sub[:, :, 0, :, :])  # (T, Z, H, W, 3)
            if meth_lower in ("max", "min", "mean", "median"):
                ch_res = [
                    _cast_to_dtype(
                        _reduce_hyperstack_axis(rgb_u8[..., ch], proj_axis, meth_lower),
                        np.dtype(np.uint8),
                    )
                    for ch in range(3)
                ]
                packed = color_processor.pack_rgb(np.stack(ch_res, axis=-1))
                out_5d = packed[:, :, np.newaxis, :, :]
                out_type = COLOR_RGB
            else:
                with np.errstate(all="ignore"):
                    lum = (
                        0.299 * rgb_u8[..., 0].astype(np.float64)
                        + 0.587 * rgb_u8[..., 1].astype(np.float64)
                        + 0.114 * rgb_u8[..., 2].astype(np.float64)
                    )
                out_5d = _reduce_hyperstack_axis(lum, proj_axis, meth_lower)[:, :, np.newaxis, :, :]
                out_type = GRAY32

            dst = ImagePlus(out_title, ArrayPlanes(out_5d), image_type=out_type)
            _clone_calibration(imp, dst)
            _copy_non_channel_props(imp, dst)
            ome_parts = _read_ome_channel_names(imp)
            if ome_parts is not None and out_type == COLOR_RGB:
                dst.set_prop("OME.ChannelNames", "\n".join(ome_parts))
            return dst

        out_5d = _reduce_hyperstack_axis(sub, proj_axis, meth_lower)
        if meth_lower in ("max", "min"):
            out_5d = out_5d.astype(arr5d.dtype, copy=False)
            out_type = imp.image_type
        else:
            out_5d = out_5d.astype(np.float32, copy=False)
            out_type = GRAY32

        dst = ImagePlus(out_title, ArrayPlanes(out_5d), image_type=out_type)
        _clone_calibration(imp, dst)
        _copy_non_channel_props(imp, dst)

    new_n_t, new_n_z, new_n_c = out_5d.shape[:3]
    preserved_luts = [lut.copy() for lut in imp.luts]
    if new_n_c == 1:
        dst.composite = False
        dst.display_mode = None
        dst.luts = [preserved_luts[0]]
        dst._color_model = preserved_luts[0].copy()
        dst.custom_luts = bool(imp.custom_luts)
    elif imp.composite:
        mode = imp.display_mode if imp.display_mode is not None else COMPOSITE
        dst = wrap_composite(dst, mode=mode, channels=new_n_c)
        for i, lut in enumerate(preserved_luts):
            dst.luts[i] = lut
        dst.custom_luts = bool(imp.custom_luts)
        if imp._color_model is not None:
            dst._color_model = imp._color_model.copy()
    else:
        dst.composite = False
        dst.display_mode = None
        dst.luts = preserved_luts
        dst._color_model = preserved_luts[0].copy()
        dst.custom_luts = bool(imp.custom_luts)

    n_multi_axes = (new_n_c > 1) + (new_n_z > 1) + (new_n_t > 1)
    dst.open_as_hyperstack = n_multi_axes >= 2
    dst.dimensions_set = bool(imp.dimensions_set)
    dst.signed_int = bool(imp.signed_int) and out_type != GRAY32

    ome_parts = _read_ome_channel_names(imp)
    if ome_parts is not None and len(ome_parts) == n_c:
        dst.set_prop("OME.ChannelNames", "\n".join(ome_parts))
        if new_n_c > 1 or new_n_t * new_n_z == 1:
            resolved = [p if p else f"C{i + 1}" for i, p in enumerate(ome_parts)]
            dst.slice_labels = [
                resolved[c_i]
                for _t in range(new_n_t)
                for _z in range(new_n_z)
                for c_i in range(new_n_c)
            ]

    return dst


def _normalize_tile_spec(
    value: int | Sequence[int],
    ndim: int,
    name: str,
    *,
    minimum: int,
) -> tuple[int, ...]:
    """Normalize a scalar or `ndim`-tuple integer tiling parameter."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} cannot be a boolean; got {value!r}")
    if isinstance(value, (int, np.integer)):
        iv = _validate_int_scalar(value, name, minimum=minimum)
        return (iv,) * ndim
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{name} must be an int or {ndim}-element sequence; got {value!r}")
    if len(value) != ndim:
        raise ValueError(f"{name} must have {ndim} elements for {ndim}D input; got {value!r}")
    return tuple(_validate_int_scalar(v, f"{name}[{i}]", minimum=minimum) for i, v in enumerate(value))


def _tile_blend_1d_weights(
    start: int,
    end: int,
    pad_s: int,
    pad_e: int,
    total_len: int,
) -> np.ndarray:
    """Build 1D feathering weights over `[pad_s, pad_e)` for a tile covering `[start, end)`."""
    length = pad_e - pad_s
    w = np.ones(length, dtype=np.float64)
    left_ov = start - pad_s
    if pad_s > 0 and left_ov > 0:
        ramp_l = min(length, 2 * left_ov)
        w[:ramp_l] = np.linspace(0.05, 1.0, ramp_l, dtype=np.float64)
    right_ov = pad_e - end
    if pad_e < total_len and right_ov > 0:
        ramp_r = min(length, 2 * right_ov)
        w[-ramp_r:] = np.minimum(
            w[-ramp_r:], np.linspace(1.0, 0.05, ramp_r, dtype=np.float64)
        )
    return w


def _parse_tiled_out_path(out_path: str | os.PathLike[str]) -> tuple[pathlib.Path, str]:
    """Validate `out_path` and classify sink format as `'tiff'` or `'zarr'`."""
    raw_in: Any = out_path
    if isinstance(raw_in, (bool, bytes)) or not isinstance(raw_in, (str, os.PathLike)):
        raise TypeError(
            f"out_path must be a path-like string or Path; got {type(out_path).__name__}"
        )
    raw = os.fspath(raw_in)
    if isinstance(raw, bytes) or not raw.strip():
        raise ValueError(f"out_path must be a non-empty file or directory path; got {out_path!r}")
    lower = raw.lower()
    if lower.endswith((".ome.tif", ".ome.tiff", ".tif", ".tiff")):
        return pathlib.Path(raw), "tiff"
    if lower.endswith((".ome.zarr", ".zarr")):
        return pathlib.Path(raw), "zarr"
    raise ValueError(
        f"Unsupported out_path format {raw!r}; expected .ome.tif/.tif or .ome.zarr/.zarr"
    )


def _resolve_image_plus_plane_type(
    sample_dtype: np.dtype,
    *,
    is_rgb: bool,
    out_dtype: np.dtype | None,
) -> tuple[np.dtype, int]:
    """Resolve `(storage_dtype, ij1_image_type)` matching `_coerce_pixel_array` + RGB rules."""
    if is_rgb and (out_dtype is None or out_dtype == np.dtype(np.uint8)):
        return np.dtype(np.uint32), COLOR_RGB
    dt = np.dtype(out_dtype) if out_dtype is not None else np.dtype(sample_dtype)
    if dt == np.dtype(np.uint8):
        return np.dtype(np.uint8), GRAY8
    if dt == np.dtype(np.uint16):
        return np.dtype(np.uint16), GRAY16
    if dt == np.dtype(np.float32):
        return np.dtype(np.float32), GRAY32
    if dt == np.dtype(np.bool_):
        return np.dtype(np.uint8), GRAY8
    return np.dtype(np.float32), GRAY32


def _coerce_single_plane(plane: np.ndarray, storage_dtype: np.dtype, image_type: int) -> np.ndarray:
    """Coerce a single 2D output plane to `(storage_dtype, image_type)` without full-volume copies."""
    if image_type == COLOR_RGB:
        return np.ascontiguousarray(plane, dtype=np.uint32)
    if plane.dtype == np.bool_ and storage_dtype == np.dtype(np.uint8):
        return np.where(plane, np.uint8(255), np.uint8(0))
    if plane.dtype == storage_dtype:
        return np.ascontiguousarray(plane)
    return np.ascontiguousarray(plane, dtype=storage_dtype)


class _StubMetadataPlanes(PlaneSource):
    """Zero-allocation `PlaneSource` carrying only shape & dtype for streaming metadata builders."""

    def __init__(self, shape: tuple[int, int, int, int, int], dtype: np.dtype) -> None:
        self._shape = shape
        self._dtype = np.dtype(dtype)

    @property
    def shape(self) -> tuple[int, int, int, int, int]:
        return self._shape

    @property
    def dtype(self) -> np.dtype:
        return self._dtype

    def plane(self, t: int, z: int, c: int) -> np.ndarray:
        del t, z, c
        return np.zeros((1, 1), dtype=self._dtype)

    def is_virtual(self) -> bool:
        return True


_TILED_BIGTIFF_THRESHOLD_BYTES = 2 * 1024 * 1024 * 1024

_TILED_OME_TIME_UNIT_ALIASES: dict[str, str] = {
    "sec": "s",
    "secs": "s",
    "second": "s",
    "seconds": "s",
    "msec": "ms",
    "millisecond": "ms",
    "milliseconds": "ms",
    "usec": "µs",
    "microsecond": "µs",
    "microseconds": "µs",
    "minute": "min",
    "minutes": "min",
    "mins": "min",
    "hour": "h",
    "hours": "h",
    "hr": "h",
    "hrs": "h",
}


def _build_tiled_ome_metadata(imp: ImagePlus, axes: str) -> dict[str, Any]:
    """Build OME-XML metadata dict for streamed TIFF output without importing `writers`/`executer`."""
    from pyfiji.ext import readers

    meta: dict[str, Any] = {"axes": axes}
    cal = imp.calibration
    if cal is not None:
        x_unit = readers._normalize_unit(cal.unit)
        y_unit = readers._normalize_unit(cal.y_unit if cal.y_unit else cal.unit)
        z_unit = readers._normalize_unit(cal.z_unit if cal.z_unit else cal.unit)
        pw = float(cal.pixel_width)
        ph = float(cal.pixel_height)
        pd = float(cal.pixel_depth)
        has_xy = (
            x_unit != "pixel"
            or y_unit != "pixel"
            or pw != 1.0
            or ph != 1.0
            or pd != 1.0
            or z_unit != "pixel"
        )
        if has_xy:
            if math.isfinite(pw) and pw > 0.0:
                meta["PhysicalSizeX"] = pw
                meta["PhysicalSizeXUnit"] = x_unit
            if math.isfinite(ph) and ph > 0.0:
                meta["PhysicalSizeY"] = ph
                meta["PhysicalSizeYUnit"] = y_unit
        has_z = (
            (imp.n_slices > 1 and (z_unit != "pixel" or pd != 1.0))
            or pd != 1.0
            or (cal.z_unit is not None and z_unit != "pixel")
        )
        if has_z and math.isfinite(pd) and pd > 0.0:
            meta["PhysicalSizeZ"] = pd
            meta["PhysicalSizeZUnit"] = z_unit
        frame_interval = float(cal.frame_interval)
        if math.isfinite(frame_interval) and frame_interval > 0.0:
            t_raw = (cal.time_unit or "s").strip() if isinstance(cal.time_unit, str) else "s"
            meta["TimeIncrement"] = frame_interval
            meta["TimeIncrementUnit"] = _TILED_OME_TIME_UNIT_ALIASES.get(t_raw.lower(), t_raw or "s")

    expected_c = 1 if imp.image_type == COLOR_RGB else max(1, int(imp.n_channels))
    resolved_names: list[str] | None = None
    prop = imp.get_prop("OME.ChannelNames")
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == expected_c and any(parts):
            resolved_names = [p if p else f"C{i + 1}" for i, p in enumerate(parts)]

    channel_colors: list[int] | None = None
    if imp.image_type != COLOR_RGB and imp.luts:
        encoded: list[int] = []
        for c in range(expected_c):
            lut = imp.luts[c] if c < len(imp.luts) else None
            r, g, b = 255, 255, 255
            if lut is not None and hasattr(lut, "palette"):
                pal = np.asarray(lut.palette, dtype=np.uint8)
                if pal.ndim == 2 and pal.shape[0] >= 1 and pal.shape[1] >= 3:
                    top = pal[-1, :3]
                    bottom = pal[0, :3]
                    if int(top.sum()) > 0:
                        rgb = top
                    elif int(bottom.sum()) > 0:
                        rgb = bottom
                    else:
                        sums = pal[:, :3].astype(np.int32).sum(axis=1)
                        max_idx = int(np.argmax(sums))
                        rgb = (
                            pal[max_idx, :3]
                            if int(sums[max_idx]) > 0
                            else np.array([255, 255, 255], dtype=np.uint8)
                        )
                    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
            val = ((r & 0xFF) << 24) | ((g & 0xFF) << 16) | ((b & 0xFF) << 8) | 0xFF
            encoded.append(val - 0x100000000 if val >= 0x80000000 else val)
        channel_colors = encoded

    if resolved_names is not None or channel_colors is not None:
        ch_meta: dict[str, Any] = {}
        if resolved_names is not None:
            ch_meta["Name"] = resolved_names
        if channel_colors is not None:
            ch_meta["Color"] = channel_colors
        meta["Channel"] = ch_meta
    return meta


class _TiledPlaneSink:
    """Streaming plane-by-plane disk sink for OME-TIFF and OME-Zarr outputs of `apply_tiled`."""

    def __init__(
        self,
        out_path: pathlib.Path,
        sink_kind: str,
        *,
        src_imp: ImagePlus | None,
        shape5d: tuple[int, int, int, int, int],
        is_rgb: bool,
        out_dtype: np.dtype | None,
        zarr_format: int = 2,
        pyramid_levels: int = 1,
        downsample_mode: str = "mean",
        chunks: tuple[int, ...] | None = None,
        shards: tuple[int, ...] | None = None,
    ) -> None:
        self._out_path = out_path
        self._sink_kind = sink_kind
        self._src_imp = src_imp
        self._shape5d = shape5d
        self._is_rgb = is_rgb
        self._out_dtype = out_dtype
        self._zarr_format = int(zarr_format)
        self._pyramid_levels = int(pyramid_levels)
        self._downsample_mode = str(downsample_mode)
        self._zarr_chunks_req = chunks
        self._zarr_shards_req = shards
        self._storage_dtype: np.dtype | None = None
        self._image_type: int | None = None
        self._meta_imp: ImagePlus | None = None
        self._tif_writer: Any = None
        self._tif_tmp_path: pathlib.Path | None = None
        self._tif_photometric: str = "minisblack"
        self._tif_ome_xml: bytes | None = None
        self._tif_first_plane: bool = True
        self._zarr_staging_dir: pathlib.Path | None = None
        self._zarr_staged_path: pathlib.Path | None = None
        self._zarr_root: Any = None
        self._zarr_arr: Any = None
        self._zarr_level_arrays: list[Any] = []
        self._zarr_level_specs: list[tuple[int, int, int]] = []
        self._zarr_axes: list[str] = []
        self._zarr_target_dtype: np.dtype | None = None
        self._zarr_buf_z: int = 1
        self._zarr_slab_key: tuple[int, int] | None = None
        self._zarr_slab_bufs: dict[tuple[int, int], np.ndarray] = {}
        self._zarr_is_external: bool = False
        self._ch_mins: list[float] = []
        self._ch_maxs: list[float] = []
        self._closed: bool = False

    def _tiled_build_meta_imp(self, storage_dtype: np.dtype, image_type: int) -> ImagePlus:
        n_t, n_z, n_c, h, w = self._shape5d
        stub = _StubMetadataPlanes((n_t, n_z, n_c, h, w), storage_dtype)
        title = (
            f"Tiled_{self._src_imp.title}"
            if self._src_imp is not None and self._src_imp.title
            else self._out_path.name
        )
        luts = (
            [Lut(lut.palette.copy(), min=lut.min, max=lut.max) for lut in self._src_imp.luts]
            if (
                self._src_imp is not None
                and len(self._src_imp.luts) == n_c
                and image_type == self._src_imp.image_type
            )
            else [grayscale() for _ in range(n_c)]
        )
        meta_imp = ImagePlus(title, stub, image_type=image_type, luts=luts)
        if self._src_imp is not None:
            if self._src_imp._calibration is not None:
                meta_imp.set_calibration(self._src_imp._calibration.copy())
            elif self._src_imp.calibration is not None:
                meta_imp.set_calibration(self._src_imp.calibration.copy())
            meta_imp.composite = bool(self._src_imp.composite) and image_type != COLOR_RGB and n_c > 1
            meta_imp.display_mode = self._src_imp.display_mode
            meta_imp.custom_luts = bool(self._src_imp.custom_luts) and image_type == self._src_imp.image_type
            meta_imp.open_as_hyperstack = bool(self._src_imp.open_as_hyperstack)
            if self._src_imp.slice_labels is not None:
                meta_imp.slice_labels = list(self._src_imp.slice_labels)
            for key, val in self._src_imp.props.items():
                meta_imp.set_prop(key, val)
            props = self._src_imp.get_properties()
            if props is not None:
                for key, val in props.items():
                    meta_imp.set_property(key, val)
        return meta_imp

    def _tiled_init_sink(self, sample_dtype: np.dtype) -> None:
        storage_dtype, image_type = _resolve_image_plus_plane_type(
            sample_dtype, is_rgb=self._is_rgb, out_dtype=self._out_dtype
        )
        self._storage_dtype = storage_dtype
        self._image_type = image_type
        meta_imp = self._tiled_build_meta_imp(storage_dtype, image_type)
        self._meta_imp = meta_imp
        n_t, n_z, n_c, h, w = self._shape5d
        self._ch_mins = [math.inf] * n_c
        self._ch_maxs = [-math.inf] * n_c

        self._out_path.parent.mkdir(parents=True, exist_ok=True)

        if self._sink_kind == "tiff":
            import tifffile

            if image_type == COLOR_RGB:
                np_dtype = np.dtype(np.uint8)
                self._tif_photometric = "rgb"
                samples = 3
                if n_t == 1 and n_z == 1 and n_c == 1:
                    shape: tuple[int, ...] = (h, w, 3)
                    axes = "YXS"
                elif n_t == 1 and n_c == 1:
                    shape = (n_z, h, w, 3)
                    axes = "ZYXS"
                elif n_z == 1 and n_c == 1:
                    shape = (n_t, h, w, 3)
                    axes = "TYXS"
                elif n_c == 1:
                    shape = (n_t, n_z, h, w, 3)
                    axes = "TZYXS"
                else:
                    shape = (n_t, n_z * n_c, h, w, 3)
                    axes = "TZYXS"
                storedshape = (n_t * n_z * n_c, 1, 1, h, w, 3)
            else:
                np_dtype = storage_dtype
                self._tif_photometric = "minisblack"
                samples = 1
                if n_t == 1 and n_z == 1 and n_c == 1:
                    shape = (h, w)
                    axes = "YX"
                elif n_t == 1 and n_c == 1:
                    shape = (n_z, h, w)
                    axes = "ZYX"
                else:
                    shape = (n_t, n_z, n_c, h, w)
                    axes = "TZCYX"
                storedshape = (n_t * n_z * n_c, 1, 1, h, w, 1)

            est_bytes = n_t * n_z * n_c * h * w * np_dtype.itemsize * samples
            use_bigtiff = est_bytes >= _TILED_BIGTIFF_THRESHOLD_BYTES
            metadata = _build_tiled_ome_metadata(meta_imp, axes)
            ox = tifffile.OmeXml()
            ox.addimage(np_dtype, shape, storedshape, **metadata)
            self._tif_ome_xml = ox.tostring(declaration=True).encode("utf-8")

            fd, tmp_name = tempfile.mkstemp(
                dir=str(self._out_path.parent),
                prefix=".tmp_tiled_",
                suffix=".tif",
            )
            os.close(fd)
            self._tif_tmp_path = pathlib.Path(tmp_name)
            self._tif_writer = tifffile.TiffWriter(
                str(self._tif_tmp_path), bigtiff=use_bigtiff, ome=False
            )
            return

        # Zarr sink (OME-NGFF v0.4 / Zarr v2 or OME-NGFF v0.5 / Zarr v3, optional pyramids & shards)
        import importlib

        from pyfiji.ext import zarr_writer

        axes_names, base_shape = zarr_writer._resolve_axes(meta_imp)
        self._zarr_axes = axes_names
        target_dtype = zarr_writer._target_dtype_for_image_type(image_type, storage_dtype)
        self._zarr_target_dtype = target_dtype
        if self._zarr_chunks_req is not None:
            zarr_writer._clamp_chunks(self._zarr_chunks_req, base_shape)
        validated_shards = zarr_writer._validate_shards(
            self._zarr_shards_req,
            self._zarr_chunks_req,
            base_shape,
            self._zarr_format,
        )
        level_specs = zarr_writer._pyramid_level_shapes(h, w, self._pyramid_levels)
        self._zarr_level_specs = level_specs

        self._zarr_staging_dir = pathlib.Path(
            tempfile.mkdtemp(dir=self._out_path.parent, prefix=zarr_writer._STAGING_PREFIX)
        )
        self._zarr_staged_path = self._zarr_staging_dir / self._out_path.name

        zarr_mod: Any = None
        try:
            cand_mod = importlib.import_module("zarr")
        except ImportError:
            cand_mod = None
        if (
            cand_mod is not None
            and validated_shards is None
            and (self._zarr_format == 2 or zarr_writer._zarr_supports_v3(cand_mod))
        ):
            zarr_mod = cand_mod

        dim_names = axes_names if self._zarr_format == 3 else None
        self._zarr_level_arrays = []
        lvl0_unit_shape: tuple[int, ...] | None = None
        if zarr_mod is not None:
            self._zarr_is_external = True
            self._zarr_root = zarr_writer._open_zarr_group(
                zarr_mod,
                self._zarr_staged_path,
                overwrite=True,
                zarr_format=self._zarr_format,
            )
            for lvl, h_k, w_k in level_specs:
                lvl_shape = tuple(
                    h_k if ax == "y" else (w_k if ax == "x" else dim)
                    for ax, dim in zip(axes_names, base_shape, strict=False)
                )
                lvl_chunks, _ = zarr_writer._resolve_level_chunks_and_shards(
                    self._zarr_chunks_req, None, lvl_shape, axes_names
                )
                if lvl == 0:
                    lvl0_unit_shape = lvl_chunks
                arr_lvl = zarr_writer._create_zarr_array(
                    self._zarr_root,
                    str(lvl),
                    shape=lvl_shape,
                    dtype=target_dtype,
                    chunks=lvl_chunks,
                    overwrite=True,
                    dimension_names=dim_names,
                )
                self._zarr_level_arrays.append(arr_lvl)
        else:
            self._zarr_is_external = False
            self._zarr_root = zarr_writer._PureZarrGroup(
                self._zarr_staged_path, zarr_format=self._zarr_format
            )
            for lvl, h_k, w_k in level_specs:
                lvl_shape = tuple(
                    h_k if ax == "y" else (w_k if ax == "x" else dim)
                    for ax, dim in zip(axes_names, base_shape, strict=False)
                )
                lvl_chunks, lvl_shards = zarr_writer._resolve_level_chunks_and_shards(
                    self._zarr_chunks_req, validated_shards, lvl_shape, axes_names
                )
                if lvl == 0:
                    lvl0_unit_shape = lvl_shards if lvl_shards is not None else lvl_chunks
                arr_lvl = self._zarr_root.create_array(
                    str(lvl),
                    shape=lvl_shape,
                    dtype=target_dtype,
                    chunks=lvl_chunks,
                    shards=lvl_shards,
                    overwrite=True,
                    dimension_names=dim_names,
                )
                self._zarr_level_arrays.append(arr_lvl)
        self._zarr_arr = self._zarr_level_arrays[0]
        if "z" in axes_names and n_z > 1 and lvl0_unit_shape is not None:
            z_ax = axes_names.index("z")
            self._zarr_buf_z = max(1, min(n_z, int(lvl0_unit_shape[z_ax])))
        else:
            self._zarr_buf_z = 1

    def _flush_zarr_slab(self) -> None:
        if self._zarr_slab_key is None or not self._zarr_slab_bufs:
            return
        from pyfiji.ext import zarr_writer

        t_key, z0 = self._zarr_slab_key
        n_z = self._shape5d[1]
        z1 = min(n_z, z0 + self._zarr_buf_z)
        for (out_c, idx_lvl), slab in self._zarr_slab_bufs.items():
            sl_idx = zarr_writer._slab_slice_index(self._zarr_axes, t_key, out_c, z0, z1)
            self._zarr_level_arrays[idx_lvl][sl_idx] = slab
        self._zarr_slab_bufs.clear()
        self._zarr_slab_key = None

    def _tiled_write_plane(self, t: int, z: int, c: int, plane: np.ndarray) -> None:
        if self._storage_dtype is None or self._image_type is None:
            self._tiled_init_sink(plane.dtype)
        assert self._storage_dtype is not None and self._image_type is not None

        coerced = _coerce_single_plane(plane, self._storage_dtype, self._image_type)

        if self._image_type != COLOR_RGB and c < len(self._ch_mins):
            with np.errstate(all="ignore"):
                if self._image_type == GRAY32:
                    p_lo, p_hi = float_processor.find_min_and_max(coerced)
                    p_lo_f, p_hi_f = float(p_lo), float(p_hi)
                else:
                    p_lo_f, p_hi_f = float(coerced.min()), float(coerced.max())
            if math.isfinite(p_lo_f) and p_lo_f < self._ch_mins[c]:
                self._ch_mins[c] = p_lo_f
            if math.isfinite(p_hi_f) and p_hi_f > self._ch_maxs[c]:
                self._ch_maxs[c] = p_hi_f

        if self._sink_kind == "tiff":
            assert self._tif_writer is not None
            if self._image_type == COLOR_RGB:
                out_plane = np.ascontiguousarray(_unpack_rgb_view(coerced))
            else:
                out_plane = coerced
            self._tif_writer.write(
                out_plane,
                photometric=self._tif_photometric,
                compression=None,
                description=self._tif_ome_xml if self._tif_first_plane else None,
                metadata=None,
            )
            self._tif_first_plane = False
            return

        from pyfiji.ext import zarr_writer

        assert self._zarr_level_arrays
        assert self._zarr_target_dtype is not None
        if self._image_type == COLOR_RGB:
            rgb = _unpack_rgb_view(coerced)
            sub_planes = [
                (c * 3 + sub, np.ascontiguousarray(rgb[..., sub], dtype=self._zarr_target_dtype))
                for sub in range(3)
            ]
        else:
            sub_planes = [(c, np.ascontiguousarray(coerced, dtype=self._zarr_target_dtype))]

        if self._zarr_buf_z > 1:
            z0 = (z // self._zarr_buf_z) * self._zarr_buf_z
            slab_key = (t, z0)
            if self._zarr_slab_key is not None and self._zarr_slab_key != slab_key:
                self._flush_zarr_slab()
            self._zarr_slab_key = slab_key
            n_z = self._shape5d[1]
            slab_len = min(n_z, z0 + self._zarr_buf_z) - z0
            dz = z - z0
            for out_c, plane_2d in sub_planes:
                cur_plane = plane_2d
                for idx_lvl, (_, h_k, w_k) in enumerate(self._zarr_level_specs):
                    buf_k = (out_c, idx_lvl)
                    slab = self._zarr_slab_bufs.get(buf_k)
                    if slab is None:
                        slab = np.empty((slab_len, h_k, w_k), dtype=self._zarr_target_dtype)
                        self._zarr_slab_bufs[buf_k] = slab
                    slab[dz] = cur_plane
                    if idx_lvl + 1 < len(self._zarr_level_specs):
                        cur_plane = zarr_writer._downsample_2x_plane(
                            cur_plane, self._downsample_mode
                        )
            return

        for out_c, plane_2d in sub_planes:
            cur_plane = plane_2d
            for idx_lvl in range(len(self._zarr_level_arrays)):
                idx = zarr_writer._plane_slice_index(self._zarr_axes, t, out_c, z)
                self._zarr_level_arrays[idx_lvl][idx] = cur_plane
                if idx_lvl + 1 < len(self._zarr_level_arrays):
                    cur_plane = zarr_writer._downsample_2x_plane(
                        cur_plane, self._downsample_mode
                    )

    def _tiled_commit_and_open(self) -> ImagePlus:
        """Finalize the written file/store and reopen it lazily as a `VirtualStack`-backed `ImagePlus`."""
        from pyfiji.ext import virtual_stack

        self._closed = True
        if self._sink_kind == "tiff":
            if self._tif_writer is not None:
                self._tif_writer.close()
                self._tif_writer = None
            assert self._tif_tmp_path is not None
            os.replace(self._tif_tmp_path, self._out_path)
            self._tif_tmp_path = None
            return virtual_stack.open_virtual_tiff(self._out_path)

        from pyfiji.ext import zarr_writer

        self._flush_zarr_slab()
        assert self._meta_imp is not None
        assert self._zarr_staged_path is not None
        assert self._zarr_root is not None
        # Seed channel LUT ranges from observed stream min/max when unset so omero metadata is accurate
        if self._image_type != COLOR_RGB:
            for c_i, lut in enumerate(self._meta_imp.luts):
                if (
                    not getattr(lut, "is_set", False)
                    and c_i < len(self._ch_mins)
                    and math.isfinite(self._ch_mins[c_i])
                    and math.isfinite(self._ch_maxs[c_i])
                ):
                    lut.min = self._ch_mins[c_i]
                    lut.max = self._ch_maxs[c_i]
        multiscale_meta, omero_meta = zarr_writer.build_ome_ngff_metadata(
            self._meta_imp,
            levels=max(1, len(self._zarr_level_specs)),
            zarr_format=self._zarr_format,
        )
        if self._zarr_is_external:
            if self._zarr_format == 3:
                self._zarr_root.attrs["ome"] = {
                    "version": "0.5",
                    "multiscales": [multiscale_meta],
                    "omero": omero_meta,
                }
            else:
                self._zarr_root.attrs["multiscales"] = [multiscale_meta]
                self._zarr_root.attrs["omero"] = omero_meta
        else:
            self._zarr_root.finalize_metadata(multiscale_meta, omero_meta)
        zarr_writer._commit_staged_store(self._zarr_staged_path, self._out_path, overwrite=True)
        if self._zarr_staging_dir is not None:
            shutil.rmtree(self._zarr_staging_dir, ignore_errors=True)
            self._zarr_staging_dir = None
        return virtual_stack.open_virtual_zarr(self._out_path)

    def _tiled_abort_sink(self) -> None:
        """Clean up temporary staging files on error without corrupting any existing `out_path`."""
        if self._closed:
            return
        self._closed = True
        if self._tif_writer is not None:
            try:
                self._tif_writer.close()
            except Exception:
                pass
            self._tif_writer = None
        if self._tif_tmp_path is not None:
            try:
                self._tif_tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            self._tif_tmp_path = None
        if self._zarr_staging_dir is not None:
            shutil.rmtree(self._zarr_staging_dir, ignore_errors=True)
            self._zarr_staging_dir = None


def _stream_tiled_3d_channels(
    n_z: int,
    n_c: int,
    h: int,
    w: int,
    *,
    is_rgb: bool,
    read_plane: Callable[[int, int], np.ndarray],
    emit_plane: Callable[[int, int, np.ndarray], None],
    fn: Callable[[np.ndarray], np.ndarray],
    tile_shape: tuple[int, int, int],
    ov_shape: tuple[int, int, int],
    blend_mode: str,
    out_dtype: np.dtype | None,
) -> None:
    """Stream 3D tiling Z-slab by Z-slab with O(slab) peak RAM and single-pass plane reads."""
    tile_z, tile_y, tile_x = tile_shape
    ov_z, ov_y, ov_x = ov_shape
    n_sub = 3 if is_rgb else 1
    total_sub = n_c * n_sub
    sub_target_dt = (
        (np.dtype(np.uint8) if out_dtype is None else out_dtype) if is_rgb else out_dtype
    )

    in_cache: dict[int, list[np.ndarray]] = {}
    acc_num: list[dict[int, np.ndarray]] = [{} for _ in range(total_sub)] if blend_mode == "linear" else []
    acc_den: list[dict[int, np.ndarray]] = [{} for _ in range(total_sub)] if blend_mode == "linear" else []
    flushed_until = 0
    inferred_dtype: np.dtype | None = sub_target_dt
    rgb_pack = is_rgb and (out_dtype is None or out_dtype == np.dtype(np.uint8))

    for z0 in range(0, n_z, tile_z):
        z1 = min(n_z, z0 + tile_z)
        pz0 = max(0, z0 - ov_z)
        pz1 = min(n_z, z1 + ov_z)
        slab_len = pz1 - pz0

        # Evict planes outside the active Z-slab window before reading new ones
        for old_z in [kz for kz in in_cache if kz < pz0]:
            del in_cache[old_z]

        # Read each required plane at most once in sequential (z, c) order
        for z_i in range(pz0, pz1):
            if z_i not in in_cache:
                planes_z: list[np.ndarray] = []
                for c_i in range(n_c):
                    raw_p = np.asarray(read_plane(z_i, c_i))
                    if is_rgb:
                        rgb_p = _unpack_rgb_view(raw_p)
                        planes_z.extend(
                            (
                                np.ascontiguousarray(rgb_p[..., 0]),
                                np.ascontiguousarray(rgb_p[..., 1]),
                                np.ascontiguousarray(rgb_p[..., 2]),
                            )
                        )
                    else:
                        planes_z.append(raw_p)
                in_cache[z_i] = planes_z

        if blend_mode == "crop":
            out_slab: list[np.ndarray | None] = [None] * total_sub
            for s_idx in range(total_sub):
                src_dt = in_cache[pz0][s_idx].dtype
                for y0 in range(0, h, tile_y):
                    y1 = min(h, y0 + tile_y)
                    py0 = max(0, y0 - ov_y)
                    py1 = min(h, y1 + ov_y)
                    for x0 in range(0, w, tile_x):
                        x1 = min(w, x0 + tile_x)
                        px0 = max(0, x0 - ov_x)
                        px1 = min(w, x1 + ov_x)
                        tile_in = np.empty((slab_len, py1 - py0, px1 - px0), dtype=src_dt)
                        for dz, z_i in enumerate(range(pz0, pz1)):
                            tile_in[dz] = in_cache[z_i][s_idx][py0:py1, px0:px1]
                        tile_out = np.asarray(fn(tile_in))
                        if tile_out.shape != tile_in.shape:
                            raise ValueError(
                                f"Tile function returned shape {tile_out.shape}; expected {tile_in.shape}"
                            )
                        if inferred_dtype is None:
                            inferred_dtype = tile_out.dtype
                        if out_slab[s_idx] is None:
                            out_slab[s_idx] = np.empty((z1 - z0, h, w), dtype=inferred_dtype)
                        core_out = tile_out[
                            z0 - pz0 : z1 - pz0,
                            y0 - py0 : y1 - py0,
                            x0 - px0 : x1 - px0,
                        ]
                        slab_dst = out_slab[s_idx]
                        assert slab_dst is not None
                        slab_dst[:, y0:y1, x0:x1] = _cast_to_dtype(core_out, slab_dst.dtype)

            for z_i in range(z0, z1):
                dz = z_i - z0
                for c_i in range(n_c):
                    if is_rgb:
                        s0 = out_slab[c_i * 3]
                        s1 = out_slab[c_i * 3 + 1]
                        s2 = out_slab[c_i * 3 + 2]
                        assert s0 is not None and s1 is not None and s2 is not None
                        stacked = np.stack((s0[dz], s1[dz], s2[dz]), axis=-1)
                        if rgb_pack:
                            plane_out = color_processor.pack_rgb(stacked)
                        else:
                            assert out_dtype is not None
                            plane_out = np.mean(stacked, axis=-1).astype(out_dtype)
                    else:
                        sc = out_slab[c_i]
                        assert sc is not None
                        plane_out = sc[dz]
                    emit_plane(z_i, c_i, plane_out)
            del out_slab
            continue

        # Linear feathering across the active Z-slab + overlap buffer only
        w_z = _tile_blend_1d_weights(z0, z1, pz0, pz1, n_z)
        for s_idx in range(total_sub):
            num_map = acc_num[s_idx]
            den_map = acc_den[s_idx]
            for z_i in range(pz0, pz1):
                if z_i not in num_map:
                    num_map[z_i] = np.zeros((h, w), dtype=np.float64)
                    den_map[z_i] = np.zeros((h, w), dtype=np.float64)

        with np.errstate(all="ignore"):
            for s_idx in range(total_sub):
                src_dt = in_cache[pz0][s_idx].dtype
                num_map = acc_num[s_idx]
                den_map = acc_den[s_idx]
                for y0 in range(0, h, tile_y):
                    y1 = min(h, y0 + tile_y)
                    py0 = max(0, y0 - ov_y)
                    py1 = min(h, y1 + ov_y)
                    w_y = _tile_blend_1d_weights(y0, y1, py0, py1, h)
                    for x0 in range(0, w, tile_x):
                        x1 = min(w, x0 + tile_x)
                        px0 = max(0, x0 - ov_x)
                        px1 = min(w, x1 + ov_x)
                        w_x = _tile_blend_1d_weights(x0, x1, px0, px1, w)
                        tile_in = np.empty((slab_len, py1 - py0, px1 - px0), dtype=src_dt)
                        for dz, z_i in enumerate(range(pz0, pz1)):
                            tile_in[dz] = in_cache[z_i][s_idx][py0:py1, px0:px1]
                        tile_out = np.asarray(fn(tile_in))
                        if tile_out.shape != tile_in.shape:
                            raise ValueError(
                                f"Tile function returned shape {tile_out.shape}; expected {tile_in.shape}"
                            )
                        if inferred_dtype is None:
                            inferred_dtype = tile_out.dtype
                        for dz, z_i in enumerate(range(pz0, pz1)):
                            w_plane = (w_y * float(w_z[dz]))[:, None] * w_x[None, :]
                            num_map[z_i][py0:py1, px0:px1] += (
                                tile_out[dz].astype(np.float64, copy=False) * w_plane
                            )
                            den_map[z_i][py0:py1, px0:px1] += w_plane

            flush_end = n_z if z1 >= n_z else max(flushed_until, z1 - ov_z)
            assert inferred_dtype is not None
            for z_i in range(flushed_until, flush_end):
                for c_i in range(n_c):
                    if is_rgb:
                        ch_planes: list[np.ndarray] = []
                        for ch in range(3):
                            s_idx = c_i * 3 + ch
                            num_z = acc_num[s_idx].pop(z_i)
                            den_z = acc_den[s_idx].pop(z_i)
                            np.maximum(den_z, 1e-12, out=den_z)
                            num_z /= den_z
                            ch_planes.append(_cast_to_dtype(num_z, inferred_dtype))
                            del num_z, den_z
                        stacked = np.stack(ch_planes, axis=-1)
                        if rgb_pack:
                            plane_out = color_processor.pack_rgb(stacked)
                        else:
                            assert out_dtype is not None
                            plane_out = np.mean(stacked, axis=-1).astype(out_dtype)
                    else:
                        num_z = acc_num[c_i].pop(z_i)
                        den_z = acc_den[c_i].pop(z_i)
                        np.maximum(den_z, 1e-12, out=den_z)
                        num_z /= den_z
                        plane_out = _cast_to_dtype(num_z, inferred_dtype)
                        del num_z, den_z
                    emit_plane(z_i, c_i, plane_out)
            flushed_until = flush_end

    in_cache.clear()


def _apply_tiled_array(
    arr: np.ndarray,
    fn: Callable[[np.ndarray], np.ndarray],
    tile_shape: tuple[int, ...],
    ov_shape: tuple[int, ...],
    blend_mode: str,
    out_dtype: np.dtype | None,
) -> np.ndarray:
    """Run `fn` across overlapping tiles of a 2D or 3D `np.ndarray`."""
    shape = arr.shape
    ndim = arr.ndim
    if ndim == 3:
        n_z, h, w = shape
        out_3d: np.ndarray | None = None

        def _emit(z_i: int, _c_i: int, plane_out: np.ndarray) -> None:
            nonlocal out_3d
            if out_3d is None:
                out_3d = np.empty((n_z, h, w), dtype=plane_out.dtype)
            out_3d[z_i] = plane_out

        _stream_tiled_3d_channels(
            n_z,
            1,
            h,
            w,
            is_rgb=False,
            read_plane=lambda z_i, _c_i: arr[z_i],
            emit_plane=_emit,
            fn=fn,
            tile_shape=(tile_shape[0], tile_shape[1], tile_shape[2]),
            ov_shape=(ov_shape[0], ov_shape[1], ov_shape[2]),
            blend_mode=blend_mode,
            out_dtype=out_dtype,
        )
        assert out_3d is not None
        return out_3d

    axis_ranges = [range(0, shape[d], tile_shape[d]) for d in range(ndim)]

    if blend_mode == "crop":
        out: np.ndarray | None = None
        for starts in itertools.product(*axis_ranges):
            ends = tuple(min(shape[d], starts[d] + tile_shape[d]) for d in range(ndim))
            pad_starts = tuple(max(0, starts[d] - ov_shape[d]) for d in range(ndim))
            pad_ends = tuple(min(shape[d], ends[d] + ov_shape[d]) for d in range(ndim))
            pad_slc = tuple(slice(pad_starts[d], pad_ends[d]) for d in range(ndim))
            tile_in = np.array(arr[pad_slc], copy=True)
            tile_out = np.asarray(fn(tile_in))
            if tile_out.shape != tile_in.shape:
                raise ValueError(
                    f"Tile function returned shape {tile_out.shape}; expected {tile_in.shape}"
                )
            if out is None:
                target_dt = out_dtype if out_dtype is not None else tile_out.dtype
                out = np.empty(shape, dtype=target_dt)
            inner_slc = tuple(
                slice(starts[d] - pad_starts[d], ends[d] - pad_starts[d]) for d in range(ndim)
            )
            dst_slc = tuple(slice(starts[d], ends[d]) for d in range(ndim))
            out[dst_slc] = _cast_to_dtype(tile_out[inner_slc], out.dtype)
        assert out is not None
        return out

    acc_num = np.zeros(shape, dtype=np.float64)
    acc_den = np.zeros(shape, dtype=np.float64)
    inferred_dtype: np.dtype | None = out_dtype
    with np.errstate(all="ignore"):
        for starts in itertools.product(*axis_ranges):
            ends = tuple(min(shape[d], starts[d] + tile_shape[d]) for d in range(ndim))
            pad_starts = tuple(max(0, starts[d] - ov_shape[d]) for d in range(ndim))
            pad_ends = tuple(min(shape[d], ends[d] + ov_shape[d]) for d in range(ndim))
            pad_slc = tuple(slice(pad_starts[d], pad_ends[d]) for d in range(ndim))
            tile_in = np.array(arr[pad_slc], copy=True)
            tile_out = np.asarray(fn(tile_in))
            if tile_out.shape != tile_in.shape:
                raise ValueError(
                    f"Tile function returned shape {tile_out.shape}; expected {tile_in.shape}"
                )
            if inferred_dtype is None:
                inferred_dtype = tile_out.dtype
            w_axes = [
                _tile_blend_1d_weights(starts[d], ends[d], pad_starts[d], pad_ends[d], shape[d])
                for d in range(ndim)
            ]
            weight = w_axes[0][:, None] * w_axes[1][None, :]
            acc_num[pad_slc] += tile_out.astype(np.float64, copy=False) * weight
            acc_den[pad_slc] += weight

        np.maximum(acc_den, 1e-12, out=acc_den)
        acc_num /= acc_den
    assert inferred_dtype is not None
    return _cast_to_dtype(acc_num, inferred_dtype)


def apply_tiled(
    image: np.ndarray | ImagePlus,
    fn: Callable[[np.ndarray], np.ndarray],
    *,
    tile_size: int | Sequence[int] = 512,
    overlap: int | Sequence[int] = 32,
    blend: str = "crop",
    dtype: Any = None,
    out_path: str | os.PathLike[str] | None = None,
    zarr_format: int = 2,
    pyramid_levels: int = 1,
    downsample_mode: str = "mean",
    chunks: tuple[int, ...] | None = None,
    shards: tuple[int, ...] | None = None,
) -> np.ndarray | ImagePlus:
    """Apply `fn(tile)` over overlapping 2D/3D tiles of a NumPy array or (virtual) `ImagePlus`.

    Parameters
    ----------
    image:
        2D/3D NumPy array or `ImagePlus` (including lazy `TiffVirtualStack` / `ZarrVirtualStack`).
    fn:
        Callable mapping a `(th, tw)` or `(tz, ty, tx)` tile array to an array of the same shape.
    tile_size:
        Core output tile size as an int or `(ty, tx)` / `(tz, ty, tx)` sequence.
    overlap:
        Symmetric halo padding around each tile in pixels/voxels.
    blend:
        `"crop"` (default, exact center-crop) or `"linear"` (linear feathering across overlaps).
    dtype:
        Optional output NumPy dtype override.
    out_path:
        Optional destination path ending in `.ome.tif` / `.tif` or `.ome.zarr` / `.zarr`.
        When provided, completed output planes are streamed directly to disk without holding
        the full output volume in RAM, and a lazy `VirtualStack`-backed `ImagePlus`
        (`TiffVirtualStack` for TIFF or `ZarrVirtualStack` for Zarr) opened over `out_path`
        is returned.

    Returns
    -------
    np.ndarray | ImagePlus
        When `out_path` is `None`: returns an `np.ndarray` for NumPy inputs or an in-memory
        `ImagePlus` for `ImagePlus` inputs. When `out_path` is provided: always returns a
        lazy `VirtualStack`-backed `ImagePlus` over the written TIFF or OME-Zarr store.
    """
    if not callable(fn):
        raise TypeError(f"fn must be callable; got {type(fn).__name__}")
    raw_blend: Any = blend
    if not isinstance(raw_blend, str) or raw_blend.lower() not in ("crop", "linear"):
        raise ValueError(f"blend must be 'crop' or 'linear'; got {blend!r}")
    blend_mode = raw_blend.lower()
    out_dtype = np.dtype(dtype) if dtype is not None else None
    parsed_out = _parse_tiled_out_path(out_path) if out_path is not None else None
    from pyfiji.ext import zarr_writer as _zw

    zarr_fmt = _zw._validate_zarr_format(zarr_format)
    ds_mode = _zw._validate_downsample_mode(downsample_mode)
    raw_pyr: Any = pyramid_levels
    if (
        isinstance(raw_pyr, (bool, np.bool_))
        or not isinstance(raw_pyr, (int, np.integer))
        or int(raw_pyr) < 1
    ):
        raise ValueError(f"pyramid_levels must be an integer >= 1; got {pyramid_levels!r}")
    pyr_int = int(raw_pyr)
    if shards is not None and zarr_fmt != 3:
        raise ValueError(f"shards requires zarr_format=3 (OME-NGFF v0.5); got zarr_format={zarr_fmt}")
    sink_zarr_kw: dict[str, Any] = {
        "zarr_format": zarr_fmt,
        "pyramid_levels": pyr_int,
        "downsample_mode": ds_mode,
        "chunks": chunks,
        "shards": shards,
    }

    if not isinstance(image, ImagePlus):
        arr = np.asarray(image)
        if arr.ndim not in (2, 3) or 0 in arr.shape:
            raise ValueError(f"Expected a non-empty 2D or 3D array; got shape {arr.shape}")
        t_shape = _normalize_tile_spec(tile_size, arr.ndim, "tile_size", minimum=1)
        o_shape = _normalize_tile_spec(overlap, arr.ndim, "overlap", minimum=0)
        if parsed_out is None:
            return _apply_tiled_array(arr, fn, t_shape, o_shape, blend_mode, out_dtype)

        dest_path, sink_kind = parsed_out
        if arr.ndim == 2:
            h, w = arr.shape
            sink = _TiledPlaneSink(
                dest_path,
                sink_kind,
                src_imp=None,
                shape5d=(1, 1, 1, h, w),
                is_rgb=False,
                out_dtype=out_dtype,
                **sink_zarr_kw,
            )
            try:
                res_2d = _apply_tiled_array(arr, fn, t_shape, o_shape, blend_mode, out_dtype)
                sink._tiled_write_plane(0, 0, 0, res_2d)
                return sink._tiled_commit_and_open()
            except Exception:
                sink._tiled_abort_sink()
                raise

        n_z, h, w = arr.shape
        sink = _TiledPlaneSink(
            dest_path,
            sink_kind,
            src_imp=None,
            shape5d=(1, n_z, 1, h, w),
            is_rgb=False,
            out_dtype=out_dtype,
            **sink_zarr_kw,
        )
        try:
            _stream_tiled_3d_channels(
                n_z,
                1,
                h,
                w,
                is_rgb=False,
                read_plane=lambda z_i, _c_i: arr[z_i],
                emit_plane=lambda z_i, c_i, p: sink._tiled_write_plane(0, z_i, c_i, p),
                fn=fn,
                tile_shape=(t_shape[0], t_shape[1], t_shape[2]),
                ov_shape=(o_shape[0], o_shape[1], o_shape[2]),
                blend_mode=blend_mode,
                out_dtype=out_dtype,
            )
            return sink._tiled_commit_and_open()
        except Exception:
            sink._tiled_abort_sink()
            raise

    n_t, n_z, n_c, h, w = image.planes.shape
    if h == 0 or w == 0 or n_z == 0 or n_t == 0 or n_c == 0:
        raise ValueError(f"ImagePlus has empty dimensions: {image.planes.shape}")

    raw_ts: Any = tile_size
    is_3d_tiling = (
        not isinstance(raw_ts, (int, np.integer, bool, np.bool_))
        and isinstance(raw_ts, Sequence)
        and not isinstance(raw_ts, (str, bytes))
        and len(raw_ts) == 3
    )
    is_rgb = image.image_type == COLOR_RGB

    def _mk_read_plane(t_idx: int) -> Callable[[int, int], np.ndarray]:
        return lambda z_i, c_i: image.planes.plane(t_idx, z_i, c_i)

    if is_3d_tiling:
        t_shape_3d = _normalize_tile_spec(tile_size, 3, "tile_size", minimum=1)
        o_shape_3d = _normalize_tile_spec(overlap, 3, "overlap", minimum=0)
        if parsed_out is not None:
            dest_path, sink_kind = parsed_out
            sink = _TiledPlaneSink(
                dest_path,
                sink_kind,
                src_imp=image,
                shape5d=(n_t, n_z, n_c, h, w),
                is_rgb=is_rgb,
                out_dtype=out_dtype,
                **sink_zarr_kw,
            )

            def _mk_sink_emit(t_idx: int) -> Callable[[int, int, np.ndarray], None]:
                return lambda z_i, c_i, p: sink._tiled_write_plane(t_idx, z_i, c_i, p)

            try:
                for t_i in range(n_t):
                    _stream_tiled_3d_channels(
                        n_z,
                        n_c,
                        h,
                        w,
                        is_rgb=is_rgb,
                        read_plane=_mk_read_plane(t_i),
                        emit_plane=_mk_sink_emit(t_i),
                        fn=fn,
                        tile_shape=(t_shape_3d[0], t_shape_3d[1], t_shape_3d[2]),
                        ov_shape=(o_shape_3d[0], o_shape_3d[1], o_shape_3d[2]),
                        blend_mode=blend_mode,
                        out_dtype=out_dtype,
                    )
                return sink._tiled_commit_and_open()
            except Exception:
                sink._tiled_abort_sink()
                raise

        out_planes: np.ndarray | None = None
        out_storage_dt: np.dtype | None = None
        out_type: int | None = None

        def _emit_in_memory(t_i: int, z_i: int, c_i: int, plane_out: np.ndarray) -> None:
            nonlocal out_planes, out_storage_dt, out_type
            if out_planes is None:
                out_storage_dt, out_type = _resolve_image_plus_plane_type(
                    plane_out.dtype, is_rgb=is_rgb, out_dtype=out_dtype
                )
                out_planes = np.empty((n_t, n_z, n_c, h, w), dtype=out_storage_dt)
            assert out_storage_dt is not None and out_type is not None
            out_planes[t_i, z_i, c_i] = _coerce_single_plane(plane_out, out_storage_dt, out_type)

        def _mk_mem_emit(t_idx: int) -> Callable[[int, int, np.ndarray], None]:
            return lambda z_i, c_i, p: _emit_in_memory(t_idx, z_i, c_i, p)

        for t_i in range(n_t):
            _stream_tiled_3d_channels(
                n_z,
                n_c,
                h,
                w,
                is_rgb=is_rgb,
                read_plane=_mk_read_plane(t_i),
                emit_plane=_mk_mem_emit(t_i),
                fn=fn,
                tile_shape=(t_shape_3d[0], t_shape_3d[1], t_shape_3d[2]),
                ov_shape=(o_shape_3d[0], o_shape_3d[1], o_shape_3d[2]),
                blend_mode=blend_mode,
                out_dtype=out_dtype,
            )
    else:
        t_shape_2d = _normalize_tile_spec(tile_size, 2, "tile_size", minimum=1)
        o_shape_2d = _normalize_tile_spec(overlap, 2, "overlap", minimum=0)
        sink_2d: _TiledPlaneSink | None = None
        if parsed_out is not None:
            dest_path, sink_kind = parsed_out
            sink_2d = _TiledPlaneSink(
                dest_path,
                sink_kind,
                src_imp=image,
                shape5d=(n_t, n_z, n_c, h, w),
                is_rgb=is_rgb,
                out_dtype=out_dtype,
                **sink_zarr_kw,
            )
        out_planes = None
        out_storage_dt = None
        out_type = None
        try:
            for t_i in range(n_t):
                for z_i in range(n_z):
                    for c_i in range(n_c):
                        plane_2d = np.asarray(image.planes.plane(t_i, z_i, c_i))
                        if is_rgb:
                            rgb_2d = _unpack_rgb_view(plane_2d)
                            ch_res = [
                                _apply_tiled_array(
                                    rgb_2d[..., ch],
                                    fn,
                                    t_shape_2d,
                                    o_shape_2d,
                                    blend_mode,
                                    np.dtype(np.uint8) if out_dtype is None else out_dtype,
                                )
                                for ch in range(3)
                            ]
                            if out_dtype is None or out_dtype == np.dtype(np.uint8):
                                res_2d = color_processor.pack_rgb(np.stack(ch_res, axis=-1))
                            else:
                                res_2d = np.mean(np.stack(ch_res, axis=-1), axis=-1).astype(
                                    out_dtype
                                )
                        else:
                            res_2d = _apply_tiled_array(
                                plane_2d, fn, t_shape_2d, o_shape_2d, blend_mode, out_dtype
                            )
                        if sink_2d is not None:
                            sink_2d._tiled_write_plane(t_i, z_i, c_i, res_2d)
                        else:
                            if out_planes is None:
                                out_storage_dt, out_type = _resolve_image_plus_plane_type(
                                    res_2d.dtype, is_rgb=is_rgb, out_dtype=out_dtype
                                )
                                out_planes = np.empty((n_t, n_z, n_c, h, w), dtype=out_storage_dt)
                            assert out_storage_dt is not None and out_type is not None
                            out_planes[t_i, z_i, c_i] = _coerce_single_plane(
                                res_2d, out_storage_dt, out_type
                            )
            if sink_2d is not None:
                return sink_2d._tiled_commit_and_open()
        except Exception:
            if sink_2d is not None:
                sink_2d._tiled_abort_sink()
            raise

    assert out_planes is not None and out_type is not None
    return _build_output_image_plus(
        image,
        out_planes,
        "Tiled",
        image_type=out_type if out_type != image.image_type else None,
        preserve_slice_labels=True,
    )
