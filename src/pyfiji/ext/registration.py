"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D/3D subpixel translation & stack registration.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `estimate_shift`: subpixel translation estimation `(dy, dx)` or `(dz, dy, dx)` via
    normalized cross-power spectrum (`np.fft.fftn`/`ifftn`) and local upsampled DFT
    peak refinement around the coarse integer peak.
  * `apply_shift`: pure NumPy separable linear interpolation preserving original `dtype`
    with clean integer rounding and configurable border handling.
  * `register_stack`: aligns stacks and multi-channel hyperstacks (`"first"`, `"previous"`,
    or `"mean"` reference), applying the identical shift across all channels per Z/T frame
    while preserving calibration, LUTs, and composite metadata.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from pyfiji.ext._common import (
    copy_image_metadata as _copy_image_metadata,
    unpack_rgb_uint8 as _unpack_rgb_plane,
)
from pyfiji.ext.optics import (
    apply_chromatic_correction,
    calibrate_chromatic_shift,
    register_volume_timelapse,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

__all__ = [
    "apply_chromatic_correction",
    "apply_shift",
    "calibrate_chromatic_shift",
    "estimate_shift",
    "register_stack",
    "register_volume_timelapse",
]

_VALID_BORDER_MODES = ("constant", "nearest", "edge", "reflect", "mirror", "wrap")
_VALID_REFERENCES = ("first", "previous", "mean")


def _local_upsampled_idft(
    spectrum: np.ndarray,
    center: tuple[float, ...],
    upsample_factor: float,
    region_size: int,
) -> np.ndarray:
    """Evaluate the real part of `ifftn(spectrum)` on a local grid around `center`."""
    half = region_size // 2
    offsets = np.arange(region_size, dtype=np.float64) - half
    data: np.ndarray = spectrum
    for axis_len, c_val in zip(spectrum.shape, center, strict=False):
        freqs = np.fft.fftfreq(axis_len)
        coords = float(c_val) + offsets / float(upsample_factor)
        kernel = np.exp(2j * np.pi * np.outer(coords, freqs))
        # Contracting axis 0 with `kernel.T` appends the upsampled axis at the end,
        # cycling through all axes in order `(0, 1, ..., ndim - 1)`.
        data = np.tensordot(data, kernel.T, axes=(0, 0))
    return np.real(data)


def estimate_shift(
    reference: np.ndarray,
    moving: np.ndarray,
    upsample_factor: int = 10,
) -> tuple[float, ...]:
    """Estimate subpixel translation `(dy, dx)` (2D) or `(dz, dy, dx)` (3D) aligning `moving` to `reference`.

    The returned shift satisfies `apply_shift(moving, shift) ~= reference`.
    """
    ref = np.asarray(reference, dtype=np.float64)
    mov = np.asarray(moving, dtype=np.float64)
    if ref.ndim not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D arrays; got ndim={ref.ndim}")
    if ref.shape != mov.shape:
        raise ValueError(
            f"reference shape {ref.shape} does not match moving shape {mov.shape}"
        )
    if int(upsample_factor) < 1:
        raise ValueError(f"upsample_factor must be >= 1; got {upsample_factor!r}")
    factor = int(upsample_factor)

    if any(dim == 0 for dim in ref.shape):
        return tuple(0.0 for _ in range(ref.ndim))

    if not (np.isfinite(ref).all() and np.isfinite(mov).all()):
        raise ValueError("reference and moving arrays must contain only finite values")

    if (
        float(np.ptp(ref)) <= 1e-12 * float(np.max(np.abs(ref)))
        or float(np.ptp(mov)) <= 1e-12 * float(np.max(np.abs(mov)))
    ):
        return tuple(0.0 for _ in range(ref.ndim))

    from pyfiji.ext._common import scipy_fft

    sp_fft = scipy_fft()
    ref_zm = ref - float(np.mean(ref))
    mov_zm = mov - float(np.mean(mov))

    ref_f = sp_fft.fftn(ref_zm, workers=-1) if sp_fft is not None else np.fft.fftn(ref_zm)
    return _estimate_shift_from_ref_fft(ref_f, mov_zm, ref.shape, factor, sp_fft)


def _estimate_shift_from_ref_fft(
    ref_f: np.ndarray,
    mov_zm: np.ndarray,
    shape: tuple[int, ...],
    factor: int,
    sp_fft: Any = None,
) -> tuple[float, ...]:
    mov_f = sp_fft.fftn(mov_zm, workers=-1) if sp_fft is not None else np.fft.fftn(mov_zm)
    cross_power = ref_f * np.conj(mov_f)
    mag = np.abs(cross_power)
    mag_max = float(np.max(mag))
    if mag_max == 0.0:
        return tuple(0.0 for _ in range(len(shape)))

    reg = 1e-3 * mag_max
    with np.errstate(invalid="ignore", over="ignore"):
        norm_cp = cross_power / (mag + reg)

    cc = np.real(sp_fft.ifftn(norm_cp, workers=-1) if sp_fft is not None else np.fft.ifftn(norm_cp))
    peak_idx = np.unravel_index(int(np.argmax(cc)), cc.shape)
    shifts = [
        float(idx - dim) if idx > dim // 2 else float(idx)
        for idx, dim in zip(peak_idx, shape, strict=False)
    ]

    if factor == 1:
        return tuple(shifts)

    # Stage 1: refine around integer peak (directly for factor <= 20, or coarse 10x first).
    stage1_factor = factor if factor <= 20 else 10
    m1 = int(math.ceil(stage1_factor * 1.5)) | 1
    local1 = _local_upsampled_idft(norm_cp, tuple(shifts), stage1_factor, m1)
    sub1 = np.unravel_index(int(np.argmax(local1)), local1.shape)
    half1 = m1 // 2
    shifts = [
        s + (int(idx) - half1) / float(stage1_factor)
        for s, idx in zip(shifts, sub1, strict=False)
    ]

    if factor > 20:
        # Stage 2: zoom around stage-1 peak with `factor` resolution over `+-0.2` px window.
        m2 = max(5, int(math.ceil(0.4 * factor)) | 1)
        local2 = _local_upsampled_idft(norm_cp, tuple(shifts), factor, m2)
        sub2 = np.unravel_index(int(np.argmax(local2)), local2.shape)
        half2 = m2 // 2
        shifts = [
            s + (int(idx) - half2) / float(factor)
            for s, idx in zip(shifts, sub2, strict=False)
        ]

    return tuple(float(s) for s in shifts)


def _sample_indices_1d(
    indices: np.ndarray,
    size: int,
    border_mode: str,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Map out-of-bounds 1D integer indices according to `border_mode`."""
    if border_mode == "constant":
        valid = (indices >= 0) & (indices < size)
        return np.clip(indices, 0, size - 1), valid
    if border_mode in ("nearest", "edge"):
        return np.clip(indices, 0, size - 1), None
    if border_mode == "wrap":
        return np.mod(indices, size), None
    if border_mode == "reflect":
        if size == 1:
            return np.zeros_like(indices), None
        period = 2 * size
        mod = np.mod(indices, period)
        return np.where(mod < size, mod, period - 1 - mod), None
    if border_mode == "mirror":
        if size == 1:
            return np.zeros_like(indices), None
        period = 2 * (size - 1)
        mod = np.mod(indices, period)
        return np.where(mod < size, mod, period - mod), None
    raise ValueError(f"Unsupported border_mode: {border_mode!r}")


def _shift_1d_axis(
    data: np.ndarray,
    axis: int,
    shift_val: float,
    border_mode: str,
    fill_value: float,
) -> np.ndarray:
    """Linearly interpolate `data` along `axis` shifted by `+shift_val`."""
    size = data.shape[axis]
    if size == 0 or shift_val == 0.0:
        return data

    coords = np.arange(size, dtype=np.float64) - float(shift_val)
    idx0 = np.floor(coords).astype(np.intp)
    frac = coords - idx0
    idx1 = idx0 + 1

    s0, valid0 = _sample_indices_1d(idx0, size, border_mode)
    s1, valid1 = _sample_indices_1d(idx1, size, border_mode)

    v0 = np.take(data, s0, axis=axis)
    v1 = np.take(data, s1, axis=axis)

    bcast_shape = [1] * data.ndim
    bcast_shape[axis] = size

    if valid0 is not None:
        mask0 = valid0.reshape(bcast_shape)
        v0 = np.where(mask0, v0, float(fill_value))
    if valid1 is not None:
        mask1 = valid1.reshape(bcast_shape)
        v1 = np.where(mask1, v1, float(fill_value))

    w1 = frac.reshape(bcast_shape)
    w0 = 1.0 - w1
    exact = (frac == 0.0).reshape(bcast_shape)
    with np.errstate(invalid="ignore"):
        return np.where(exact, v0, w0 * v0 + w1 * v1)


def apply_shift(
    arr: np.ndarray,
    shift: tuple[float, ...],
    border_mode: str = "constant",
    fill_value: float = 0.0,
) -> np.ndarray:
    """Translate a 2D or 3D array by `shift` `(dy, dx)` or `(dz, dy, dx)` via linear interpolation.

    Preserves `arr.dtype`, rounding with `np.rint` and clipping for integer dtypes.
    """
    src = np.asarray(arr)
    if src.ndim not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D array; got shape {src.shape}")
    if len(shift) != src.ndim:
        raise ValueError(
            f"shift length {len(shift)} does not match array ndim {src.ndim}"
        )
    if border_mode not in _VALID_BORDER_MODES:
        raise ValueError(
            f"border_mode must be one of {_VALID_BORDER_MODES}; got {border_mode!r}"
        )

    shift_vals = tuple(float(s) for s in shift)
    for s in shift_vals:
        if not math.isfinite(s):
            raise ValueError(f"shift entries must be finite; got {shift!r}")

    if (
        border_mode == "constant"
        and src.dtype.kind in ("i", "u", "b")
        and not math.isfinite(float(fill_value))
    ):
        raise ValueError("fill_value must be finite for integer/bool images")

    if all(s == 0.0 for s in shift_vals):
        return src.copy()

    out = src.astype(np.float64, copy=True)
    for axis, s_val in enumerate(shift_vals):
        if s_val != 0.0:
            out = _shift_1d_axis(out, axis, s_val, border_mode, float(fill_value))

    if src.dtype == np.bool_:
        return out >= 0.5
    if np.issubdtype(src.dtype, np.integer):
        info = np.iinfo(src.dtype)
        return np.clip(np.rint(out), info.min, info.max).astype(src.dtype)
    return out.astype(src.dtype)


def _plane_for_registration(plane: np.ndarray, is_rgb: bool) -> np.ndarray:
    """Return a 2D `float64` plane suitable for shift estimation."""
    if not is_rgb:
        return np.asarray(plane, dtype=np.float64)
    rgb = _unpack_rgb_plane(plane).astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _shift_plane(
    plane: np.ndarray,
    shift: tuple[float, float],
    *,
    is_rgb: bool,
) -> np.ndarray:
    """Shift a single 2D grayscale or packed `COLOR_RGB` plane by `(dy, dx)`."""
    if shift == (0.0, 0.0):
        return np.array(plane, copy=True)
    if not is_rgb:
        return apply_shift(plane, shift, border_mode="constant", fill_value=0.0)
    rgb = _unpack_rgb_plane(plane)
    shifted_ch = [
        apply_shift(rgb[..., c], shift, border_mode="constant", fill_value=0.0)
        for c in range(3)
    ]
    return color_processor.pack_rgb(np.stack(shifted_ch, axis=-1))





def register_stack(
    imp: ImagePlus,
    reference: str = "first",
    channel: int = 1,
    upsample_factor: int = 10,
    mode: str = "translation",
) -> tuple[ImagePlus, list[tuple[float, float]]]:
    """Align a stack or hyperstack by 2D translation across Z/T frames.

    Computes `(dy, dx)` shifts from `channel` (1-based) against the selected `reference`
    (`"first"`, `"previous"`, or `"mean"`), applies the identical shift to all channels
    at each `(t, z)` position, preserves calibration, LUTs, and composite metadata, and
    returns `(aligned_imp, shifts)`.
    """
    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    if reference not in _VALID_REFERENCES:
        raise ValueError(
            f"reference must be one of {_VALID_REFERENCES}; got {reference!r}"
        )
    if mode != "translation":
        raise ValueError(f"Unsupported registration mode {mode!r}; expected 'translation'")
    if int(upsample_factor) < 1:
        raise ValueError(f"upsample_factor must be >= 1; got {upsample_factor!r}")

    nT, nZ, nC, h, w = imp.planes.shape
    ch = int(channel)
    if ch < 1 or ch > nC:
        raise ValueError(f"channel must be in 1..{nC}; got {channel!r}")
    c_ref = ch - 1
    is_rgb = imp.image_type == COLOR_RGB

    ref_planes = [
        _plane_for_registration(imp.planes.plane(t, z, c_ref), is_rgb=is_rgb)
        for t in range(nT)
        for z in range(nZ)
    ]

    shifts: list[tuple[float, float]] = []
    from pyfiji.ext._common import scipy_fft

    sp_fft = scipy_fft()
    up_factor = int(upsample_factor)

    def _est_cached(anchor_arr: np.ndarray, anchor_f: np.ndarray | None, cur_arr: np.ndarray) -> tuple[float, float]:
        if anchor_f is None:
            dy, dx = estimate_shift(anchor_arr, cur_arr, upsample_factor=up_factor)
            return float(dy), float(dx)
        if not np.isfinite(cur_arr).all():
            raise ValueError("reference and moving arrays must contain only finite values")
        if float(np.ptp(cur_arr)) <= 1e-12 * float(np.max(np.abs(cur_arr))):
            return (0.0, 0.0)
        dy, dx = _estimate_shift_from_ref_fft(
            anchor_f, cur_arr - float(np.mean(cur_arr)), cur_arr.shape, up_factor, sp_fft
        )
        return float(dy), float(dx)

    def _precompute_ref_fft(anchor_arr: np.ndarray) -> np.ndarray | None:
        if any(dim == 0 for dim in anchor_arr.shape):
            return None
        if not np.isfinite(anchor_arr).all():
            raise ValueError("reference and moving arrays must contain only finite values")
        if float(np.ptp(anchor_arr)) <= 1e-12 * float(np.max(np.abs(anchor_arr))):
            return None
        zm = anchor_arr - float(np.mean(anchor_arr))
        return sp_fft.fftn(zm, workers=-1) if sp_fft is not None else np.fft.fftn(zm)

    if reference == "first":
        anchor = ref_planes[0]
        anchor_f = _precompute_ref_fft(anchor) if len(ref_planes) > 1 else None
        for idx, cur in enumerate(ref_planes):
            if idx == 0:
                shifts.append((0.0, 0.0))
            else:
                shifts.append(_est_cached(anchor, anchor_f, cur))
    elif reference == "previous":
        prev_aligned = ref_planes[0]
        for idx, cur in enumerate(ref_planes):
            if idx == 0:
                shifts.append((0.0, 0.0))
            else:
                dy, dx = estimate_shift(
                    prev_aligned, cur, upsample_factor=up_factor
                )
                shift = (float(dy), float(dx))
                shifts.append(shift)
                prev_aligned = apply_shift(
                    cur, shift, border_mode="constant", fill_value=0.0
                )
    else:  # "mean"
        mean_ref = np.mean(np.stack(ref_planes, axis=0), axis=0)
        mean_f = _precompute_ref_fft(mean_ref)
        for cur in ref_planes:
            shifts.append(_est_cached(mean_ref, mean_f, cur))

    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)

    tasks: list[tuple[int, int, int, tuple[float, float]]] = []
    frame_idx = 0
    for t in range(nT):
        for z in range(nZ):
            shift = shifts[frame_idx]
            frame_idx += 1
            for c in range(nC):
                tasks.append((t, z, c, shift))

    if len(tasks) >= 4 and h * w >= 128 * 128:
        import concurrent.futures
        import os

        def _shift_task(item: tuple[int, int, int, tuple[float, float]]) -> None:
            ti, zi, ci, sh = item
            out_arr[ti, zi, ci] = _shift_plane(imp.planes.plane(ti, zi, ci), sh, is_rgb=is_rgb)

        workers = min(8, os.cpu_count() or 1, len(tasks))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_shift_task, item) for item in tasks]
            for fut in futs:
                fut.result()
    else:
        for t, z, c, shift in tasks:
            out_arr[t, z, c] = _shift_plane(imp.planes.plane(t, z, c), shift, is_rgb=is_rgb)

    aligned_imp = ImagePlus(
        f"Aligned_{imp.title}" if imp.title else "Aligned",
        ArrayPlanes(out_arr),
        image_type=imp.image_type,
    )
    _copy_image_metadata(imp, aligned_imp)
    return aligned_imp, shifts

