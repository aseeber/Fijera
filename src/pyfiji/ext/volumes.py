"""NOT A TRANSCRIPTION — cleanroom Layer-B 3D volume resampling, orthogonal slicing, projection, and oblique reslicing.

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
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

import numpy as np

from pyfiji.ij1 import color_processor
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut, grayscale

__all__ = [
    "OrthoSlices",
    "resample_volume_3d",
    "make_isotropic_3d",
    "extract_ortho_slices",
    "compose_ortho_view",
    "project_volume_3d",
    "depth_coded_projection",
    "reslice_oblique_3d",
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
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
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
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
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
    if isinstance(order, bool) or not isinstance(order, (int, np.integer)):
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


def _calibration_spacing(imp: ImagePlus) -> tuple[float, float, float]:
    """Read `(pixel_depth, pixel_height, pixel_width)` from `imp.calibration`."""
    cal = imp.calibration
    dz = _validate_float_scalar(cal.pixel_depth, "pixel_depth", strictly_positive=True)
    dy = _validate_float_scalar(cal.pixel_height, "pixel_height", strictly_positive=True)
    dx = _validate_float_scalar(cal.pixel_width, "pixel_width", strictly_positive=True)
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


def _unpack_rgb_stack(arr: np.ndarray) -> np.ndarray:
    """Unpack `uint32` `0xFFRRGGBB` array `(..., H, W)` into `(..., H, W, 3)` `uint8`."""
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def _rgb_to_luminance(arr: np.ndarray) -> np.ndarray:
    """Convert `uint32` packed RGB array `(..., H, W)` to BT.601 float64 luminance."""
    rgb = _unpack_rgb_stack(arr).astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _cast_to_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast numeric values back to `dtype` with rounding and clipping for integers."""
    if dtype == np.dtype(bool):
        return arr >= 0.5
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        return np.clip(np.rint(arr), info.min, info.max).astype(dtype)
    return arr.astype(dtype)


def _duplicate_image_metadata(
    src: ImagePlus,
    dst: ImagePlus,
    *,
    preserve_slice_labels: bool = True,
) -> None:
    """Preserve calibration, LUTs, composite flags, slice labels, and properties on `dst`."""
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
    if preserve_slice_labels and src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for key, val in src.props.items():
        dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        for key, val in props.items():
            dst.set_property(key, val)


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
    if pixel_height is not None:
        cal.pixel_height = float(pixel_height)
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

    is_imp = isinstance(volume, ImagePlus)
    if is_imp:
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

    if not is_imp:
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
            cal = iso_out.calibration
            out_spacing = (
                float(cal.pixel_depth),
                float(cal.pixel_height),
                float(cal.pixel_width),
            )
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
        vmin = bool(np.min(vol))
        vmax = bool(np.max(vol))
        return (not vmin) if vmin == vmax else True
    if vol.dtype == np.dtype(np.uint8):
        vmin = int(np.min(vol))
        vmax = int(np.max(vol))
        return 0 if (vmin == 255 and vmax == 255) else 255
    if np.issubdtype(vol.dtype, np.integer):
        info = np.iinfo(vol.dtype)
        vmin = int(np.min(vol))
        vmax = int(np.max(vol))
        if vmax == vmin:
            return 1 if vmin == 0 else 0
        if vmax > 0:
            return min(info.max, max(1, int(round(vmax * 1.25))))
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

    yy_p, xx_p = np.meshgrid(yp_coords, xp_coords, indexing="ij")
    vol_f = vol.astype(np.float64, copy=False)

    inv_dz = 1.0 / dz
    inv_dy = 1.0 / dy
    inv_dx = 1.0 / dx

    acc_max = np.full((out_h, out_w), -np.inf, dtype=np.float64) if mode == "max" else None
    acc_min = np.full((out_h, out_w), np.inf, dtype=np.float64) if mode == "min" else None
    acc_sum = np.zeros((out_h, out_w), dtype=np.float64)
    acc_sq = np.zeros((out_h, out_w), dtype=np.float64) if mode == "std" else None
    acc_cnt = np.zeros((out_h, out_w), dtype=np.int64)

    chunk_size = 16
    for z_start in range(0, n_rays_z, chunk_size):
        z_chunk = zp_coords[z_start : z_start + chunk_size]
        zz_c = z_chunk[:, None, None]
        yy_c = yy_p[None, :, :]
        xx_c = xx_p[None, :, :]

        phys_z = rot_inv[0, 0] * zz_c + rot_inv[0, 1] * yy_c + rot_inv[0, 2] * xx_c
        phys_y = rot_inv[1, 0] * zz_c + rot_inv[1, 1] * yy_c + rot_inv[1, 2] * xx_c
        phys_x = rot_inv[2, 0] * zz_c + rot_inv[2, 1] * yy_c + rot_inv[2, 2] * xx_c

        iz = phys_z * inv_dz + center_idx[0]
        iy = phys_y * inv_dy + center_idx[1]
        ix = phys_x * inv_dx + center_idx[2]

        vals, in_mask = _sample_volume_points(
            vol_f, iz, iy, ix, order=order, cval=0.0, return_mask=True
        )
        assert in_mask is not None

        if mode == "max":
            assert acc_max is not None
            masked = np.where(in_mask, vals, -np.inf)
            acc_max = np.maximum(acc_max, np.max(masked, axis=0))
        elif mode == "min":
            assert acc_min is not None
            masked = np.where(in_mask, vals, np.inf)
            acc_min = np.minimum(acc_min, np.min(masked, axis=0))
        else:
            masked = np.where(in_mask, vals, 0.0)
            acc_sum += np.sum(masked, axis=0)
            if acc_sq is not None:
                acc_sq += np.sum(masked * masked, axis=0)
        acc_cnt += np.sum(in_mask, axis=0)

    has_hit = acc_cnt > 0
    if mode == "max":
        assert acc_max is not None
        out = np.where(has_hit, acc_max, 0.0)
        return _cast_to_dtype(out, vol.dtype)
    if mode == "min":
        assert acc_min is not None
        out = np.where(has_hit, acc_min, 0.0)
        return _cast_to_dtype(out, vol.dtype)
    if mode == "sum":
        return acc_sum
    if mode == "mean":
        out = np.zeros((out_h, out_w), dtype=np.float64)
        np.divide(acc_sum, acc_cnt, out=out, where=has_hit)
        return out
    assert acc_sq is not None
    mean_arr = np.zeros((out_h, out_w), dtype=np.float64)
    np.divide(acc_sum, acc_cnt, out=mean_arr, where=has_hit)
    mean_sq = np.zeros((out_h, out_w), dtype=np.float64)
    np.divide(acc_sq, acc_cnt, out=mean_sq, where=has_hit)
    var = np.maximum(mean_sq - mean_arr * mean_arr, 0.0)
    return np.sqrt(var)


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
    if not isinstance(axis, str) or axis not in _VALID_AXES:
        raise ValueError(f"axis must be one of {_VALID_AXES}; got {axis!r}")
    if not isinstance(mode, str) or mode not in _VALID_PROJ_MODES:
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
    if not isinstance(colormap, str) or colormap not in _COLORMAP_STOPS:
        raise ValueError(
            f"colormap must be one of {tuple(_COLORMAP_STOPS)}; got {colormap!r}"
        )
    if not isinstance(mode, str) or mode not in _VALID_DEPTH_MODES:
        raise ValueError(
            f"mode must be one of {_VALID_DEPTH_MODES}; got {mode!r}"
        )

    is_imp = isinstance(volume, ImagePlus)
    if is_imp:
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
    vmin = float(np.min(vol_f))
    vmax = float(np.max(vol_f))

    if mode == "max":
        z_best = np.argmax(vol_f, axis=0)
        max_vals = np.take_along_axis(vol_f, z_best[None, :, :], axis=0)[0]
        if vmax == vmin:
            weight = np.ones((height_h, width_w), dtype=np.float64) if vmax > 0.0 else np.zeros((height_h, width_w), dtype=np.float64)
        else:
            weight = (max_vals - vmin) / (vmax - vmin)
        colors = _lookup_colormap(t_per_z[z_best], colormap)
        rgb_f = colors * weight[..., None]
    else:
        w_vol = np.maximum(vol_f - vmin, 0.0)
        if vmax == vmin and vmax > 0.0:
            w_vol = np.ones_like(vol_f)
        z_colors = _lookup_colormap(t_per_z, colormap)  # (Z, 3)
        rgb_sum = np.einsum("zyx,zc->yxc", w_vol, z_colors)
        total_w = np.sum(w_vol, axis=0)
        if mode == "mean":
            mean_color = np.zeros_like(rgb_sum)
            mask = total_w > 0.0
            mean_color[mask] = rgb_sum[mask] / total_w[mask, None]
            mean_int = np.mean(w_vol, axis=0)
            max_int = float(np.max(mean_int))
            scale = (mean_int / max_int) if max_int > 0.0 else mean_int
            rgb_f = mean_color * scale[..., None]
        else:  # "sum"
            max_chan = float(np.max(rgb_sum))
            rgb_f = (rgb_sum / max_chan) * 255.0 if max_chan > 0.0 else rgb_sum

    rgb_u8 = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    if not is_imp:
        return rgb_u8

    packed = color_processor.pack_rgb(rgb_u8)
    cal = volume.calibration
    return _build_output_image_plus(
        volume,
        packed[np.newaxis, np.newaxis, np.newaxis, :, :],
        f"DepthCoded_{colormap}",
        image_type=COLOR_RGB,
        pixel_depth=1.0,
        pixel_height=float(cal.pixel_height),
        pixel_width=float(cal.pixel_width),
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
    if (
        isinstance(output_shape, (str, bytes))
        or not hasattr(output_shape, "__len__")
        or len(output_shape) != 2
    ):
        raise ValueError(f"output_shape must be a 2-element (H, W) tuple; got {output_shape!r}")
    out_h = _validate_int_scalar(output_shape[0], "output_shape[0]", minimum=1)
    out_w = _validate_int_scalar(output_shape[1], "output_shape[1]", minimum=1)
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

    is_imp = isinstance(volume, ImagePlus)
    if not is_imp:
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

    cal = volume.calibration
    return _build_output_image_plus(
        volume,
        out_plane[np.newaxis, np.newaxis, np.newaxis, :, :],
        "ObliqueSlice",
        pixel_depth=1.0,
        pixel_height=float(cal.pixel_height) * step,
        pixel_width=float(cal.pixel_width) * step,
        preserve_slice_labels=False,
    )
