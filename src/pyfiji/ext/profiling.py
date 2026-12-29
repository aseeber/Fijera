"""NOT A TRANSCRIPTION — cleanroom Layer-B spatial, radial, kymograph, and orientation profiling.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `build_kymograph`: thick-polyline reslicing across time-lapse stacks (`np.ndarray` or
    `ImagePlus`, accepting `(y, x)` / `(x, y)` sequences or ImageJ `LINE`/`POLYLINE`/`FREELINE`
    `Roi` objects) with bilinear interpolation and perpendicular width aggregation.
  * `estimate_kymograph_velocities`: 2D `(T, X)` structure-tensor ridge orientation analysis
    recovering signed anterograde/retrograde transport velocities, mean speed, and directional
    fractions.
  * `radial_profile`: concentric radial ring integration (`mean`, `sum`, `max`, `median`) with
    per-bin standard deviation and counts.
  * `azimuthal_profile`: angular sector integration within `[r_min, r_max]` using the screen
    y-down counter-clockwise convention (`atan2(-dy, dx)` mod `2*pi`, horizontal right = `0`).
  * `structure_tensor_orientation`: 2D `(H, W)` and 3D `(Z, Y, X)` local fiber orientation,
    coherency, and trace energy (`0.5 * atan2(2*J_xy, J_yy - J_xx)` in 2D; smallest-eigenvalue
    eigenvector azimuth and elevation in 3D, so horizontal = `0`, up-right `+30 deg` fiber
    `dy/dx = -tan(30)` yields `+30 deg`, and vertical yields `+-90 deg`).
  * `directionality_histogram`: weighted axial orientation histogram over `[-90, 90)` degrees
    with doubled-angle circular dominant angle, axial dispersion, and nematic order parameter.
  * `line_profile`: calibrated single- and multi-channel spatial line/polyline intensity
    profiling with bilinear subpixel sampling, perpendicular strip aggregation, and explicit
    finite masking.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.roi import FREELINE, LINE, POLYLINE, Roi, line_ends

__all__ = [
    "DirectionalityResult",
    "KymographVelocityResult",
    "OrientationField",
    "RadialProfileResult",
    "azimuthal_profile",
    "build_kymograph",
    "directionality_histogram",
    "estimate_kymograph_velocities",
    "line_profile",
    "radial_profile",
    "structure_tensor_orientation",
]

_VALID_SUMMARIES = ("mean", "max", "sum", "median")
_VALID_COORD_ORDERS = ("yx", "xy")
_EPS = 1e-12


@dataclass
class KymographVelocityResult:
    """Summary and per-pixel ridge velocity estimates from a `(T, X)` kymograph."""

    dominant_velocity: float
    mean_speed: float
    forward_fraction: float
    reverse_fraction: float
    stationary_fraction: float
    local_velocities: np.ndarray
    weights: np.ndarray


@dataclass
class RadialProfileResult:
    """Radially binned intensity profile around a center point."""

    radii: np.ndarray
    profile: np.ndarray
    std: np.ndarray
    counts: np.ndarray


@dataclass
class OrientationField:
    """2D or 3D local structure-tensor orientation, coherency, and energy maps."""

    orientation: np.ndarray
    coherency: np.ndarray
    energy: np.ndarray
    elevation: np.ndarray | None = None


@dataclass
class DirectionalityResult:
    """Axial orientation distribution over `[-90, 90)` degrees and nematic order metrics."""

    angles_deg: np.ndarray
    histogram: np.ndarray
    dominant_angle_deg: float
    dispersion_deg: float
    order_parameter: float


def _validate_positive_float(value: float, name: str) -> float:
    """Validate that `value` is finite and strictly positive."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a positive number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _validate_nonneg_float(value: float, name: str) -> float:
    """Validate that `value` is finite and >= 0."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a non-negative number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {value!r}")
    return val


def _unpack_rgb_luminance(arr: np.ndarray) -> np.ndarray:
    """Convert packed 32-bit RGB integers `(...,)` to BT.601 luminance `float64`."""
    packed = np.asarray(arr, dtype=np.uint32)
    r = ((packed >> 16) & 0xFF).astype(np.float64)
    g = ((packed >> 8) & 0xFF).astype(np.float64)
    b = (packed & 0xFF).astype(np.float64)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _plane_to_float64(plane: np.ndarray, is_rgb: bool) -> np.ndarray:
    """Convert a single 2D plane to `float64`."""
    if is_rgb:
        return _unpack_rgb_luminance(plane)
    return np.asarray(plane, dtype=np.float64)


def _extract_2d_image(image: np.ndarray | ImagePlus) -> np.ndarray:
    """Extract a validated 2D `(H, W)` `float64` array from `np.ndarray` or `ImagePlus`."""
    if isinstance(image, ImagePlus):
        n_t, n_z, n_c, _h, _w = image.planes.shape
        if n_t != 1 or n_z != 1:
            raise ValueError(
                f"Expected single-plane 2D ImagePlus; got nT={n_t}, nZ={n_z}"
            )
        c_idx = max(0, min(n_c - 1, int(image._position[0]) - 1))
        arr = _plane_to_float64(
            image.planes.plane(0, 0, c_idx),
            image.image_type == COLOR_RGB,
        )
    else:
        arr = np.asarray(image, dtype=np.float64)

    if arr.ndim != 2:
        raise ValueError(f"Expected 2D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Input image cannot be empty; got shape {arr.shape}")
    return arr


def _extract_stack_frames(stack: np.ndarray | ImagePlus) -> tuple[np.ndarray, ImagePlus | None]:
    """Extract `(T, H, W)` `float64` frames and optional source `ImagePlus`."""
    if isinstance(stack, ImagePlus):
        n_t, n_z, n_c, h, w = stack.planes.shape
        if h == 0 or w == 0:
            raise ValueError(f"Input stack cannot be empty; got spatial shape {(h, w)}")
        if n_t > 1 and n_z > 1:
            raise ValueError(
                f"Expected 2D+T or 2D+Z stack for kymograph; got nT={n_t}, nZ={n_z}"
            )
        c_idx = max(0, min(n_c - 1, int(stack._position[0]) - 1))
        is_rgb = stack.image_type == COLOR_RGB
        if n_t > 1:
            frames = np.stack(
                [_plane_to_float64(stack.planes.plane(t, 0, c_idx), is_rgb) for t in range(n_t)],
                axis=0,
            )
        elif n_z > 1:
            frames = np.stack(
                [_plane_to_float64(stack.planes.plane(0, z, c_idx), is_rgb) for z in range(n_z)],
                axis=0,
            )
        else:
            frames = _plane_to_float64(stack.planes.plane(0, 0, c_idx), is_rgb)[np.newaxis, :, :]
        return frames, stack

    arr = np.asarray(stack, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"Expected 3D (T, H, W) stack; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0 or arr.shape[2] == 0:
        raise ValueError(f"Input stack cannot be empty; got shape {arr.shape}")
    return arr, None


def _extract_2d_or_3d_array(data: np.ndarray | ImagePlus) -> np.ndarray:
    """Extract a validated 2D `(H, W)` or 3D `(Z, Y, X)` `float64` array."""
    if isinstance(data, ImagePlus):
        n_t, n_z, n_c, h, w = data.planes.shape
        if h == 0 or w == 0:
            raise ValueError(f"Input ImagePlus cannot be empty; got shape {(h, w)}")
        if n_t != 1:
            raise ValueError(
                f"Expected single-frame 2D or 3D ImagePlus; got nT={n_t}"
            )
        c_idx = max(0, min(n_c - 1, int(data._position[0]) - 1))
        is_rgb = data.image_type == COLOR_RGB
        if n_z == 1:
            return _plane_to_float64(data.planes.plane(0, 0, c_idx), is_rgb)
        return np.stack(
            [_plane_to_float64(data.planes.plane(0, z, c_idx), is_rgb) for z in range(n_z)],
            axis=0,
        )

    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim not in (2, 3):
        raise ValueError(f"Expected 2D or 3D array; got shape {arr.shape}")
    if any(dim == 0 for dim in arr.shape):
        raise ValueError(f"Input array cannot be empty; got shape {arr.shape}")
    return arr


def _extract_polyline_points(
    points: Sequence[tuple[float, float]] | np.ndarray | Roi,
    coord_order: str,
) -> np.ndarray:
    """Normalize polyline points or `Roi` into an `(N, 2)` `float64` array of `(y, x)` vertices."""
    if coord_order not in _VALID_COORD_ORDERS:
        raise ValueError(
            f"coord_order must be one of {_VALID_COORD_ORDERS}; got {coord_order!r}"
        )

    if isinstance(points, Roi):
        if points.type == LINE:
            x1, y1, x2, y2 = line_ends(points)
            pts = np.array([[float(y1), float(x1)], [float(y2), float(x2)]], dtype=np.float64)
        elif points.type in (POLYLINE, FREELINE):
            xs, ys = points.float_polygon()
            if not xs or len(xs) != len(ys):
                raise ValueError("Polyline/Freeline Roi contains no valid vertices")
            pts = np.column_stack([
                np.asarray(ys, dtype=np.float64),
                np.asarray(xs, dtype=np.float64),
            ])
        else:
            raise ValueError(
                f"Expected LINE, POLYLINE, or FREELINE Roi; got type={points.type!r}"
            )
    else:
        raw = np.asarray(points, dtype=np.float64)
        if raw.ndim != 2 or raw.shape[1] != 2 or raw.shape[0] < 2:
            raise ValueError(
                f"Expected points of shape (N, 2) with N >= 2; got {raw.shape}"
            )
        pts = raw[:, [1, 0]].copy() if coord_order == "xy" else raw.copy()

    if not np.all(np.isfinite(pts)):
        raise ValueError("Polyline points must all be finite")
    return pts


def _resample_polyline(
    pts: np.ndarray,
    step: float,
    line_width: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute `(N_arc, W)` sample coordinates `(sample_y, sample_x)` along a thick polyline."""
    diffs = np.diff(pts, axis=0)
    seg_lens = np.hypot(diffs[:, 0], diffs[:, 1])
    keep = seg_lens > _EPS
    if not np.any(keep):
        raise ValueError("Polyline must have positive total arc length")

    # Collapse zero-length duplicate vertices cleanly.
    clean_pts = [pts[0]]
    for idx, valid in enumerate(keep):
        if valid:
            clean_pts.append(pts[idx + 1])
    v_pts = np.asarray(clean_pts, dtype=np.float64)
    seg_vecs = np.diff(v_pts, axis=0)
    seg_lens = np.hypot(seg_vecs[:, 0], seg_vecs[:, 1])
    cum_s = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total_len = float(cum_s[-1])

    s_samples = np.arange(0.0, total_len + 1e-9, step, dtype=np.float64)
    if s_samples.size == 0:
        s_samples = np.array([0.0], dtype=np.float64)
    s_samples = np.clip(s_samples, 0.0, total_len)

    seg_idx = np.searchsorted(cum_s[1:], s_samples, side="right")
    seg_idx = np.clip(seg_idx, 0, len(seg_lens) - 1)
    frac = (s_samples - cum_s[seg_idx]) / seg_lens[seg_idx]

    centers = v_pts[seg_idx] + frac[:, np.newaxis] * seg_vecs[seg_idx]
    tangents = seg_vecs[seg_idx] / seg_lens[seg_idx, np.newaxis]
    # Unit normal perpendicular to segment tangent `(ty, tx)` -> `(-tx, ty)`.
    normals = np.column_stack([-tangents[:, 1], tangents[:, 0]])

    if line_width == 1:
        offsets = np.array([0.0], dtype=np.float64)
    else:
        offsets = np.linspace(
            -0.5 * float(line_width - 1),
            0.5 * float(line_width - 1),
            line_width,
            dtype=np.float64,
        )

    sample_y = centers[:, 0:1] + normals[:, 0:1] * offsets[np.newaxis, :]
    sample_x = centers[:, 1:2] + normals[:, 1:2] * offsets[np.newaxis, :]
    return sample_y, sample_x


def _bilinear_sample_frames(
    frames: np.ndarray,
    sample_y: np.ndarray,
    sample_x: np.ndarray,
    *,
    ignore_zero_weights: bool = False,
) -> np.ndarray:
    """Bilinearly sample `(T, H, W)` frames at `(N_arc, width)` `(y, x)` coordinates."""
    _, h, w = frames.shape
    yc = np.clip(sample_y, 0.0, float(h - 1))
    xc = np.clip(sample_x, 0.0, float(w - 1))

    y0 = np.floor(yc).astype(np.intp)
    x0 = np.floor(xc).astype(np.intp)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)

    wy = yc - y0
    wx = xc - x0
    w00 = (1.0 - wy) * (1.0 - wx)
    w01 = (1.0 - wy) * wx
    w10 = wy * (1.0 - wx)
    w11 = wy * wx

    p00 = frames[:, y0, x0]
    p01 = frames[:, y0, x1]
    p10 = frames[:, y1, x0]
    p11 = frames[:, y1, x1]
    with np.errstate(invalid="ignore"):
        if ignore_zero_weights:
            w00_b = w00[np.newaxis, :, :]
            w01_b = w01[np.newaxis, :, :]
            w10_b = w10[np.newaxis, :, :]
            w11_b = w11[np.newaxis, :, :]
            return (
                np.where(w00_b > 0.0, w00_b * p00, 0.0)
                + np.where(w01_b > 0.0, w01_b * p01, 0.0)
                + np.where(w10_b > 0.0, w10_b * p10, 0.0)
                + np.where(w11_b > 0.0, w11_b * p11, 0.0)
            )
        return (
            w00[np.newaxis, :, :] * p00
            + w01[np.newaxis, :, :] * p01
            + w10[np.newaxis, :, :] * p10
            + w11[np.newaxis, :, :] * p11
        )


def _summarize_width(samples: np.ndarray, summary: str) -> np.ndarray:
    """Aggregate `(T, N_arc, width)` samples along the perpendicular width axis."""
    if summary == "mean":
        return np.mean(samples, axis=-1)
    if summary == "max":
        return np.max(samples, axis=-1)
    if summary == "sum":
        return np.sum(samples, axis=-1)
    if summary == "median":
        return np.median(samples, axis=-1)
    raise ValueError(f"summary must be one of {_VALID_SUMMARIES}; got {summary!r}")


def build_kymograph(
    stack: np.ndarray | ImagePlus,
    points: Sequence[tuple[float, float]] | np.ndarray | Roi,
    *,
    line_width: int = 1,
    step: float = 1.0,
    summary: str = "mean",
    coord_order: str = "yx",
) -> np.ndarray | ImagePlus:
    """Build a `(T, N_arc)` kymograph along a polyline or line ROI across all frames.

    Parameters
    ----------
    stack:
        3D `(T, H, W)` array or `ImagePlus` time-lapse / slice stack.
    points:
        Polyline vertices as `(N, 2)` sequence/array or an ImageJ `LINE`/`POLYLINE`/`FREELINE`
        `Roi`.
    line_width:
        Perpendicular width in pixels (>= 1) averaged/summarized across the polyline.
    step:
        Arc-length sampling step in pixels (> 0).
    summary:
        Aggregation across perpendicular line width: `"mean"`, `"max"`, `"sum"`, or `"median"`.
    coord_order:
        Vertex coordinate order when `points` is a sequence/array: `"yx"` or `"xy"`.

    Returns
    -------
    `float32` `(T, N_arc)` NumPy array, or calibrated `GRAY32` `ImagePlus` if `stack` is an
    `ImagePlus`.
    """
    if isinstance(line_width, bool) or int(line_width) < 1 or float(line_width) != int(line_width):
        raise ValueError(f"line_width must be an integer >= 1; got {line_width!r}")
    lw = int(line_width)
    step_val = _validate_positive_float(step, "step")
    if summary not in _VALID_SUMMARIES:
        raise ValueError(f"summary must be one of {_VALID_SUMMARIES}; got {summary!r}")

    frames, src_imp = _extract_stack_frames(stack)
    pts = _extract_polyline_points(points, coord_order)
    sample_y, sample_x = _resample_polyline(pts, step_val, lw)
    sampled = _bilinear_sample_frames(frames, sample_y, sample_x)
    kymo = _summarize_width(sampled, summary).astype(np.float32)

    if src_imp is None:
        return kymo

    src_cal = src_imp.calibration
    px_w = float(src_cal.pixel_width) if src_cal.pixel_width > 0.0 else 1.0
    if src_cal.frame_interval > 0.0:
        dt = float(src_cal.frame_interval)
    elif src_cal.fps > 0.0:
        dt = 1.0 / float(src_cal.fps)
    else:
        dt = 1.0

    kymo_cal = Calibration(
        pixel_width=px_w * step_val,
        pixel_height=dt,
        unit=src_cal.unit,
        y_unit=src_cal.time_unit,
        time_unit=src_cal.time_unit,
        value_unit=src_cal.value_unit,
    )
    title = f"Kymograph_{src_imp.title}" if src_imp.title else "Kymograph"
    out_imp = ImagePlus(
        title,
        ArrayPlanes(kymo[np.newaxis, np.newaxis, np.newaxis, :, :]),
        image_type=GRAY32,
    )
    out_imp.set_calibration(kymo_cal)
    return out_imp


def _gaussian_kernels_1d(sigma: float, truncate: float = 4.0) -> tuple[np.ndarray, np.ndarray]:
    """Return 1D Gaussian smoothing `g0` and first-derivative `g1` kernels for correlation."""
    radius = max(1, int(math.ceil(truncate * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    g0 = np.exp(-0.5 * (x / sigma) ** 2)
    g0 /= float(np.sum(g0))
    g1 = x * g0
    denom = float(np.sum(x * g1))
    if denom > 0.0:
        g1 /= denom
    return g0, g1


def _convolve_1d_axis(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """Correlate `arr` along `axis` with 1D `kernel` using edge replication."""
    r = len(kernel) // 2
    if r == 0:
        return arr * float(kernel[0])
    pad_width = [(0, 0)] * arr.ndim
    pad_width[axis] = (r, r)
    padded = np.pad(arr, pad_width, mode="edge")
    out = np.zeros(arr.shape, dtype=np.float64)
    n = arr.shape[axis]
    sl = [slice(None)] * arr.ndim
    for k_idx, w in enumerate(kernel):
        w_f = float(w)
        if w_f == 0.0:
            continue
        sl[axis] = slice(k_idx, k_idx + n)
        with np.errstate(invalid="ignore", over="ignore"):
            out += w_f * padded[tuple(sl)]
    return out


def _gaussian_smooth(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Apply separable isotropic Gaussian smoothing across all axes of `arr`."""
    g0, _ = _gaussian_kernels_1d(sigma)
    out = np.asarray(arr, dtype=np.float64)
    for axis in range(out.ndim):
        if out.shape[axis] > 1:
            out = _convolve_1d_axis(out, g0, axis=axis)
    return out


def _structure_tensor_2d(
    arr: np.ndarray,
    *,
    sigma: float,
    gradient_sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute smoothed 2D structure tensor components `(J_yy, J_xx, J_xy)`."""
    g0, g1 = _gaussian_kernels_1d(gradient_sigma)
    if arr.shape[0] > 1:
        sm_x = _convolve_1d_axis(arr, g0, axis=1) if arr.shape[1] > 1 else arr
        iy = _convolve_1d_axis(sm_x, g1, axis=0)
    else:
        iy = np.zeros_like(arr, dtype=np.float64)

    if arr.shape[1] > 1:
        sm_y = _convolve_1d_axis(arr, g0, axis=0) if arr.shape[0] > 1 else arr
        ix = _convolve_1d_axis(sm_y, g1, axis=1)
    else:
        ix = np.zeros_like(arr, dtype=np.float64)

    j_yy = _gaussian_smooth(iy * iy, sigma)
    j_xx = _gaussian_smooth(ix * ix, sigma)
    j_xy = _gaussian_smooth(ix * iy, sigma)
    return j_yy, j_xx, j_xy


def _structure_tensor_3d(
    arr: np.ndarray,
    *,
    sigma: float,
    gradient_sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute smoothed 3D structure tensor components `(J_zz, J_yy, J_xx, J_zy, J_zx, J_yx)`."""
    g0, g1 = _gaussian_kernels_1d(gradient_sigma)

    def _smooth_except(skip_axis: int) -> np.ndarray:
        cur = arr
        for ax in range(3):
            if ax != skip_axis and cur.shape[ax] > 1:
                cur = _convolve_1d_axis(cur, g0, axis=ax)
        return _convolve_1d_axis(cur, g1, axis=skip_axis) if cur.shape[skip_axis] > 1 else np.zeros_like(cur)

    iz = _smooth_except(0)
    iy = _smooth_except(1)
    ix = _smooth_except(2)

    j_zz = _gaussian_smooth(iz * iz, sigma)
    j_yy = _gaussian_smooth(iy * iy, sigma)
    j_xx = _gaussian_smooth(ix * ix, sigma)
    j_zy = _gaussian_smooth(iz * iy, sigma)
    j_zx = _gaussian_smooth(iz * ix, sigma)
    j_yx = _gaussian_smooth(iy * ix, sigma)
    return j_zz, j_yy, j_xx, j_zy, j_zx, j_yx


def _dominant_velocity_mode(velocities: np.ndarray, weights: np.ndarray) -> float:
    """Compute weighted histogram mode refined by local weighted mean around the peak bin."""
    v = velocities.ravel()
    w = weights.ravel()
    mask = (w > 0.0) & np.isfinite(v)
    if not np.any(mask):
        return 0.0
    v = v[mask]
    w = w[mask]
    vmin = float(np.min(v))
    vmax = float(np.max(v))
    if vmax - vmin <= _EPS:
        return float(np.sum(w * v) / np.sum(w))

    n_bins = min(128, max(16, int(math.sqrt(v.size))))
    hist, edges = np.histogram(v, bins=n_bins, range=(vmin, vmax), weights=w)
    peak_idx = int(np.argmax(hist))
    lo_idx = max(0, peak_idx - 1)
    hi_idx = min(n_bins - 1, peak_idx + 1)
    lo_edge = edges[lo_idx]
    hi_edge = edges[hi_idx + 1]
    in_peak = (v >= lo_edge) & (v <= hi_edge)
    w_peak = float(np.sum(w[in_peak]))
    if w_peak > 0.0:
        return float(np.sum(w[in_peak] * v[in_peak]) / w_peak)
    return float(0.5 * (edges[peak_idx] + edges[peak_idx + 1]))


def estimate_kymograph_velocities(
    kymograph: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
    frame_interval: float = 1.0,
    sigma: float = 1.2,
    coherency_threshold: float = 0.3,
) -> KymographVelocityResult:
    """Estimate signed transport velocities `dx/dt` from a `(T, X)` kymograph via structure tensor.

    Positive velocities correspond to anterograde motion (`+X` as `T` increases); negative
    velocities correspond to retrograde motion (`-X` as `T` increases).
    """
    px_sz = _validate_positive_float(pixel_size, "pixel_size")
    dt = _validate_positive_float(frame_interval, "frame_interval")
    s_val = _validate_positive_float(sigma, "sigma")
    c_thr = _validate_nonneg_float(coherency_threshold, "coherency_threshold")
    if c_thr > 1.0:
        raise ValueError(f"coherency_threshold must be in [0, 1]; got {coherency_threshold!r}")

    arr = _extract_2d_image(kymograph)
    if arr.shape[0] < 2 or arr.shape[1] < 2:
        raise ValueError(
            f"Kymograph must have at least 2 timepoints and 2 spatial samples; got {arr.shape}"
        )

    scale = px_sz / dt
    if float(np.ptp(arr)) == 0.0:
        zeros = np.zeros_like(arr, dtype=np.float64)
        return KymographVelocityResult(
            dominant_velocity=0.0,
            mean_speed=0.0,
            forward_fraction=0.0,
            reverse_fraction=0.0,
            stationary_fraction=0.0,
            local_velocities=zeros,
            weights=zeros.copy(),
        )

    # Axis 0 is time `t`, axis 1 is arc position `x`: J_tt, J_xx, J_tx.
    j_tt, j_xx, j_tx = _structure_tensor_2d(arr, sigma=s_val, gradient_sigma=min(0.6, 0.5 * s_val))
    energy = j_tt + j_xx
    disc = np.hypot(j_xx - j_tt, 2.0 * j_tx)
    noise_floor = max(1e-30, 1e-24 * float(np.mean(arr * arr)))
    coherency = np.where(energy > noise_floor, disc / np.maximum(energy, noise_floor), 0.0)
    coherency = np.clip(coherency, 0.0, 1.0)

    # For ridge x(t) = x0 + v*t: I_t = -v*I_x -> J_tx = -v*J_xx, so alpha = 0.5*atan2(-2*J_tx, J_xx - J_tt)
    # has tan(alpha) = +v.
    alpha = 0.5 * np.arctan2(-2.0 * j_tx, j_xx - j_tt)
    cos_a = np.cos(alpha)
    sin_a = np.sin(alpha)
    safe_cos = np.where(np.abs(cos_a) > 1e-4, cos_a, np.where(cos_a >= 0.0, 1e-4, -1e-4))
    local_vel = np.where(energy > noise_floor, (sin_a / safe_cos) * scale, 0.0)

    max_energy = float(np.max(energy))
    valid = (
        (coherency >= c_thr)
        & (energy > max(noise_floor, 1e-8 * max_energy))
        & (np.abs(cos_a) > 1e-4)
        & np.isfinite(local_vel)
    )
    weights = np.where(valid, coherency * energy, 0.0)
    w_sum = float(np.sum(weights))

    if w_sum <= 0.0:
        return KymographVelocityResult(
            dominant_velocity=0.0,
            mean_speed=0.0,
            forward_fraction=0.0,
            reverse_fraction=0.0,
            stationary_fraction=0.0,
            local_velocities=local_vel,
            weights=weights,
        )

    dominant_v = _dominant_velocity_mode(local_vel, weights)
    mean_speed = float(np.sum(weights * np.abs(local_vel)) / w_sum)

    v_eps = 0.02 * scale
    fwd_w = float(np.sum(weights[local_vel > v_eps]))
    rev_w = float(np.sum(weights[local_vel < -v_eps]))
    stat_w = float(np.sum(weights[np.abs(local_vel) <= v_eps]))

    return KymographVelocityResult(
        dominant_velocity=dominant_v,
        mean_speed=mean_speed,
        forward_fraction=fwd_w / w_sum,
        reverse_fraction=rev_w / w_sum,
        stationary_fraction=stat_w / w_sum,
        local_velocities=local_vel,
        weights=weights,
    )


def _normalize_center(
    center: tuple[float, float] | None,
    shape: tuple[int, int],
) -> tuple[float, float]:
    """Validate or default `(cy, cx)` center coordinates."""
    h, w = shape
    if center is None:
        return (0.5 * float(h - 1), 0.5 * float(w - 1))
    if len(center) != 2:
        raise ValueError(f"center must be a (y, x) 2-tuple; got {center!r}")
    cy = float(center[0])
    cx = float(center[1])
    if not (math.isfinite(cy) and math.isfinite(cx)):
        raise ValueError(f"center coordinates must be finite; got {center!r}")
    return (cy, cx)


def radial_profile(
    image: np.ndarray | ImagePlus,
    *,
    center: tuple[float, float] | None = None,
    max_radius: float | None = None,
    bin_width: float = 1.0,
    pixel_size: float = 1.0,
    statistic: str = "mean",
) -> RadialProfileResult:
    """Compute a radially binned profile around `center` in `(y, x)` coordinates."""
    if statistic not in _VALID_SUMMARIES:
        raise ValueError(f"statistic must be one of {_VALID_SUMMARIES}; got {statistic!r}")
    bw = _validate_positive_float(bin_width, "bin_width")
    px_sz = _validate_positive_float(pixel_size, "pixel_size")

    arr = _extract_2d_image(image)
    h, w = arr.shape
    cy, cx = _normalize_center(center, (h, w))

    yy, xx = np.mgrid[:h, :w]
    r_px = np.hypot(yy.astype(np.float64) - cy, xx.astype(np.float64) - cx)

    if max_radius is None:
        max_r = float(np.max(r_px))
    else:
        max_r = _validate_positive_float(max_radius, "max_radius")

    n_bins = max(1, int(math.floor(max_r / bw)) + 1)
    if max_radius is not None and abs(max_r - math.floor(max_r / bw) * bw) <= 1e-12 and max_r > 0.0:
        # Exact integer multiple of bin_width keeps rightmost boundary in the last bin.
        n_bins = max(1, int(round(max_r / bw)))

    radii = (np.arange(n_bins, dtype=np.float64) + 0.5) * bw * px_sz
    in_range = r_px <= (max_r + 1e-12)
    r_sel = r_px[in_range]
    v_sel = arr[in_range]

    if r_sel.size == 0:
        zeros_f = np.zeros(n_bins, dtype=np.float64)
        zeros_i = np.zeros(n_bins, dtype=np.int64)
        return RadialProfileResult(radii=radii, profile=zeros_f, std=zeros_f.copy(), counts=zeros_i)

    bin_idx = np.clip(np.floor(r_sel / bw).astype(np.intp), 0, n_bins - 1)
    counts = np.bincount(bin_idx, minlength=n_bins).astype(np.int64)
    sums = np.bincount(bin_idx, weights=v_sel, minlength=n_bins).astype(np.float64)
    sums_sq = np.bincount(bin_idx, weights=v_sel * v_sel, minlength=n_bins).astype(np.float64)

    nz = counts > 0
    means = np.zeros(n_bins, dtype=np.float64)
    means[nz] = sums[nz] / counts[nz]

    var = np.zeros(n_bins, dtype=np.float64)
    var[nz] = np.maximum(0.0, sums_sq[nz] / counts[nz] - means[nz] * means[nz])
    std = np.sqrt(var)

    if statistic == "mean":
        profile = means
    elif statistic == "sum":
        profile = sums
    else:
        profile = np.zeros(n_bins, dtype=np.float64)
        order = np.argsort(bin_idx, kind="mergesort")
        b_sorted = bin_idx[order]
        v_sorted = v_sel[order]
        uniq_bins, start_pos, bin_counts = np.unique(
            b_sorted, return_index=True, return_counts=True
        )
        if statistic == "max":
            profile[uniq_bins] = np.maximum.reduceat(v_sorted, start_pos)
        else:
            for b_id, start_i, cnt in zip(uniq_bins, start_pos, bin_counts, strict=False):
                s_idx = int(start_i)
                profile[int(b_id)] = float(np.median(v_sorted[s_idx : s_idx + int(cnt)]))

    return RadialProfileResult(
        radii=radii,
        profile=profile,
        std=std,
        counts=counts,
    )


def azimuthal_profile(
    image: np.ndarray | ImagePlus,
    *,
    center: tuple[float, float] | None = None,
    r_min: float = 0.0,
    r_max: float | None = None,
    n_bins: int = 36,
    degrees: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute mean intensity as a function of azimuthal angle in `[r_min, r_max]`.

    Angles follow the screen y-down counter-clockwise convention (`atan2(-dy, dx)` mod `2*pi`)
    over `[0, 360)` degrees (or `[0, 2*pi)` radians), so horizontal right (`+x`) is `0` and
    up (`-y`) is `90` degrees.
    """
    if isinstance(n_bins, bool) or int(n_bins) < 1 or float(n_bins) != int(n_bins):
        raise ValueError(f"n_bins must be an integer >= 1; got {n_bins!r}")
    nb = int(n_bins)
    r_lo = _validate_nonneg_float(r_min, "r_min")

    arr = _extract_2d_image(image)
    h, w = arr.shape
    cy, cx = _normalize_center(center, (h, w))

    yy, xx = np.mgrid[:h, :w]
    dy = yy.astype(np.float64) - cy
    dx = xx.astype(np.float64) - cx
    r_px = np.hypot(dy, dx)

    if r_max is None:
        r_hi = float(np.max(r_px))
    else:
        r_hi = _validate_positive_float(r_max, "r_max")
    if r_hi <= r_lo:
        raise ValueError(f"r_max ({r_hi}) must be > r_min ({r_lo})")

    full_circle = 360.0 if degrees else (2.0 * math.pi)
    angles = (np.arange(nb, dtype=np.float64) + 0.5) * (full_circle / float(nb))

    mask = (r_px >= r_lo) & (r_px <= r_hi + 1e-12)
    if r_lo == 0.0 and np.any((r_px > 0.0) & mask):
        mask = mask & (r_px > 0.0)

    if not np.any(mask):
        return angles, np.zeros(nb, dtype=np.float64)

    theta = np.mod(np.arctan2(-dy[mask], dx[mask]), 2.0 * math.pi)
    bin_idx = np.clip(
        np.floor(theta * (float(nb) / (2.0 * math.pi))).astype(np.intp),
        0,
        nb - 1,
    )
    vals = arr[mask]
    counts = np.bincount(bin_idx, minlength=nb)
    sums = np.bincount(bin_idx, weights=vals, minlength=nb)
    intensities = np.zeros(nb, dtype=np.float64)
    nz = counts > 0
    intensities[nz] = sums[nz] / counts[nz]
    return angles, intensities


def structure_tensor_orientation(
    data: np.ndarray | ImagePlus,
    *,
    sigma: float = 1.5,
    gradient_sigma: float = 0.5,
    degrees: bool = False,
) -> OrientationField:
    """Compute local 2D or 3D structure-tensor orientation, coherency, and energy.

    In 2D, `orientation = 0.5 * atan2(2 * J_xy, J_yy - J_xx)` in `[-pi/2, pi/2]` (or degrees),
    so horizontal fibers yield `0`, up-right `+30 deg` fibers (`dy/dx = -tan(30)`) yield `+30 deg`,
    down-right `-45 deg` fibers (`dy/dx = +tan(45)`) yield `-45 deg`, and vertical fibers yield
    `+-90 deg`.

    In 3D, extracts the smallest-eigenvalue eigenvector `(vz, vy, vx)` canonicalized to `vx >= 0`
    and returns in-plane azimuth `orientation = atan2(-vy, vx)` and `elevation = atan2(vz, hypot(vy, vx))`.
    """
    s_val = _validate_positive_float(sigma, "sigma")
    gs_val = _validate_positive_float(gradient_sigma, "gradient_sigma")

    arr = _extract_2d_or_3d_array(data)
    with np.errstate(invalid="ignore"):
        arr_ptp = float(np.ptp(arr))
    if arr_ptp == 0.0:
        zeros = np.zeros_like(arr, dtype=np.float64)
        return OrientationField(
            orientation=zeros,
            coherency=zeros.copy(),
            energy=zeros.copy(),
            elevation=zeros.copy() if arr.ndim == 3 else None,
        )

    noise_floor = max(1e-30, 1e-24 * float(np.mean(arr * arr)))

    if arr.ndim == 2:
        j_yy, j_xx, j_xy = _structure_tensor_2d(arr, sigma=s_val, gradient_sigma=gs_val)
        energy = j_yy + j_xx
        with np.errstate(invalid="ignore", over="ignore"):
            disc = np.hypot(j_yy - j_xx, 2.0 * j_xy)
            coherency = np.where(energy > noise_floor, disc / np.maximum(energy, noise_floor), 0.0)
            coherency = np.clip(coherency, 0.0, 1.0)
            orientation = np.where(
                energy > noise_floor,
                0.5 * np.arctan2(2.0 * j_xy, j_yy - j_xx),
                0.0,
            )
        if degrees:
            orientation = np.degrees(orientation)
        return OrientationField(
            orientation=orientation,
            coherency=coherency,
            energy=energy,
            elevation=None,
        )

    j_zz, j_yy, j_xx, j_zy, j_zx, j_yx = _structure_tensor_3d(
        arr, sigma=s_val, gradient_sigma=gs_val
    )
    energy = j_zz + j_yy + j_xx

    z_dim, y_dim, x_dim = arr.shape
    mat = np.empty((z_dim, y_dim, x_dim, 3, 3), dtype=np.float64)
    mat[..., 0, 0] = j_zz
    mat[..., 1, 1] = j_yy
    mat[..., 2, 2] = j_xx
    mat[..., 0, 1] = j_zy
    mat[..., 1, 0] = j_zy
    mat[..., 0, 2] = j_zx
    mat[..., 2, 0] = j_zx
    mat[..., 1, 2] = j_yx
    mat[..., 2, 1] = j_yx

    evals, evecs = np.linalg.eigh(mat)
    l1 = np.maximum(evals[..., 0], 0.0)
    l3 = np.maximum(evals[..., 2], 0.0)

    # 3D directional coherency: (l2 - l1) / (l2 + l1) for 1D tubular fibers, or (l3 - l1) / (l3 + l1)
    # when planar anisotropy dominates; use (l3 - l1) / (l3 + l1) bounded cleanly in [0, 1].
    denom = np.maximum(l3 + l1, noise_floor)
    coherency = np.where(energy > noise_floor, (l3 - l1) / denom, 0.0)
    coherency = np.clip(coherency, 0.0, 1.0)

    v1 = evecs[..., :, 0]
    vz = v1[..., 0]
    vy = v1[..., 1]
    vx = v1[..., 2]

    flip = (vx < 0.0) | ((np.abs(vx) <= 1e-12) & (vy > 0.0)) | (
        (np.abs(vx) <= 1e-12) & (np.abs(vy) <= 1e-12) & (vz < 0.0)
    )
    vz = np.where(flip, -vz, vz)
    vy = np.where(flip, -vy, vy)
    vx = np.where(flip, -vx, vx)

    orientation = np.where(energy > noise_floor, np.arctan2(-vy, vx), 0.0)
    elevation = np.where(energy > noise_floor, np.arctan2(vz, np.hypot(vy, vx)), 0.0)
    if degrees:
        orientation = np.degrees(orientation)
        elevation = np.degrees(elevation)

    return OrientationField(
        orientation=orientation,
        coherency=coherency,
        energy=energy,
        elevation=elevation,
    )


def directionality_histogram(
    image_or_field: np.ndarray | ImagePlus | OrientationField,
    *,
    n_bins: int = 90,
    sigma: float = 1.5,
    weight_by_coherency: bool = True,
) -> DirectionalityResult:
    """Compute a weighted orientation histogram over `[-90, 90)` degrees and nematic order metrics."""
    if isinstance(n_bins, bool) or int(n_bins) < 1 or float(n_bins) != int(n_bins):
        raise ValueError(f"n_bins must be an integer >= 1; got {n_bins!r}")
    nb = int(n_bins)
    s_val = _validate_positive_float(sigma, "sigma")

    if isinstance(image_or_field, OrientationField):
        field = image_or_field
        ori = np.asarray(field.orientation, dtype=np.float64)
        coh = np.asarray(field.coherency, dtype=np.float64)
        eng = np.asarray(field.energy, dtype=np.float64)
        if ori.shape != coh.shape or ori.shape != eng.shape or ori.size == 0:
            raise ValueError("OrientationField arrays must be non-empty and match in shape")
        # Interpret as radians unless magnitudes exceed pi/2.
        if float(np.max(np.abs(ori))) > (0.5 * math.pi + 1e-6):
            theta_deg = ori
        else:
            theta_deg = np.degrees(ori)
    else:
        field = structure_tensor_orientation(image_or_field, sigma=s_val, degrees=True)
        theta_deg = field.orientation
        coh = field.coherency
        eng = field.energy

    edges = np.linspace(-90.0, 90.0, nb + 1, dtype=np.float64)
    angles_deg = 0.5 * (edges[:-1] + edges[1:])

    with np.errstate(invalid="ignore"):
        wrapped_deg = np.mod(theta_deg.ravel() + 90.0, 180.0) - 90.0
        weights = (np.maximum(coh, 0.0) if weight_by_coherency else 1.0) * np.maximum(eng, 0.0)
    w_flat = np.where(np.isfinite(wrapped_deg) & np.isfinite(weights.ravel()), weights.ravel(), 0.0)
    w_sum = float(np.sum(w_flat))

    if w_sum <= 0.0:
        return DirectionalityResult(
            angles_deg=angles_deg,
            histogram=np.zeros(nb, dtype=np.float64),
            dominant_angle_deg=0.0,
            dispersion_deg=0.0,
            order_parameter=0.0,
        )

    with np.errstate(invalid="ignore"):
        bin_idx = np.clip(
            np.floor((wrapped_deg + 90.0) * (float(nb) / 180.0)).astype(np.intp),
            0,
            nb - 1,
        )
    raw_hist = np.bincount(bin_idx, weights=w_flat, minlength=nb).astype(np.float64)
    histogram = raw_hist / w_sum

    theta_rad = np.radians(wrapped_deg)
    c2 = float(np.sum(w_flat * np.cos(2.0 * theta_rad)) / w_sum)
    s2 = float(np.sum(w_flat * np.sin(2.0 * theta_rad)) / w_sum)
    order_param = float(np.clip(math.hypot(c2, s2), 0.0, 1.0))

    if order_param <= 1e-12:
        dominant_deg = 0.0
    else:
        dom_rad = 0.5 * math.atan2(s2, c2)
        dominant_deg = ((math.degrees(dom_rad) + 90.0) % 180.0) - 90.0

    dom_rad_exact = math.radians(dominant_deg)
    delta_rad = 0.5 * np.arctan2(
        np.sin(2.0 * (theta_rad - dom_rad_exact)),
        np.cos(2.0 * (theta_rad - dom_rad_exact)),
    )
    dispersion_deg = float(np.degrees(math.sqrt(float(np.sum(w_flat * (delta_rad ** 2)) / w_sum))))

    return DirectionalityResult(
        angles_deg=angles_deg,
        histogram=histogram,
        dominant_angle_deg=dominant_deg,
        dispersion_deg=dispersion_deg,
        order_parameter=order_param,
    )


def _validate_int_param(value: int, name: str) -> int:
    """Validate that `value` is an integer (rejecting booleans and fractional floats)."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)) and math.isfinite(float(value)) and float(value).is_integer():
        return int(value)
    raise ValueError(f"{name} must be an integer; got {value!r}")


def _validate_channel_selection(channels: Sequence[int] | None, avail_c: int) -> list[int]:
    """Validate optional 0-based channel indices against `avail_c`."""
    if channels is None:
        return list(range(avail_c))
    if isinstance(channels, (str, bytes)):
        raise ValueError("channels must be a sequence of integer channel indices")
    raw = list(channels)
    if not raw:
        raise ValueError("channels must be non-empty when specified")
    out: list[int] = []
    for ch in raw:
        idx = _validate_int_param(ch, "channel")
        if idx < 0 or idx >= avail_c:
            raise IndexError(f"Channel index {idx} out of range for nC={avail_c}")
        out.append(idx)
    return out


def _resolve_profile_channel_names(
    imp: ImagePlus | None,
    sel_channels: list[int],
    *,
    is_rgb: bool,
) -> list[str]:
    """Resolve human-readable channel names from `ImagePlus` metadata or defaults."""
    if imp is None:
        return [f"Channel {c + 1}" for c in sel_channels]
    prop = imp.get_prop("OME.ChannelNames") or imp.get_property("OME.ChannelNames")
    if is_rgb:
        if isinstance(prop, str) and prop.strip():
            parts = [p.strip() for p in prop.splitlines() if p.strip()]
            if len(parts) == 3:
                return [parts[c] for c in sel_channels]
        rgb_names = ("Red", "Green", "Blue")
        return [rgb_names[c] for c in sel_channels]
    n_c = max(1, int(imp.n_channels))
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == n_c and any(parts):
            resolved = [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]
            return [resolved[c] for c in sel_channels]
    return [f"Channel {c + 1}" for c in sel_channels]


def _extract_line_profile_frames(
    image: ImagePlus | np.ndarray,
    *,
    channels: Sequence[int] | None,
    slice_z: int,
    frame_t: int,
) -> tuple[np.ndarray, list[int], list[str], ImagePlus | None]:
    """Extract `(C, H, W)` `float64` planes, selected channel indices, and names."""
    z_idx = _validate_int_param(slice_z, "slice_z")
    t_idx = _validate_int_param(frame_t, "frame_t")

    if isinstance(image, ImagePlus):
        n_t, n_z, n_c, h, w = image.planes.shape
        if h == 0 or w == 0:
            raise ValueError(f"Input ImagePlus cannot be empty; got shape {(h, w)}")
        if t_idx < 0 or t_idx >= n_t:
            raise IndexError(f"frame_t {t_idx} out of range for nT={n_t}")
        if z_idx < 0 or z_idx >= n_z:
            raise IndexError(f"slice_z {z_idx} out of range for nZ={n_z}")

        if image.image_type == COLOR_RGB:
            packed = np.asarray(image.planes.plane(t_idx, z_idx, 0), dtype=np.uint32)
            all_rgb = np.stack(
                (
                    ((packed >> 16) & 0xFF).astype(np.float64),
                    ((packed >> 8) & 0xFF).astype(np.float64),
                    (packed & 0xFF).astype(np.float64),
                ),
                axis=0,
            )
            sel = _validate_channel_selection(channels, 3)
            frames = all_rgb[sel]
            names = _resolve_profile_channel_names(image, sel, is_rgb=True)
            return frames, sel, names, image

        sel = _validate_channel_selection(channels, n_c)
        frames = np.stack(
            [np.asarray(image.planes.plane(t_idx, z_idx, c), dtype=np.float64) for c in sel],
            axis=0,
        )
        names = _resolve_profile_channel_names(image, sel, is_rgb=False)
        return frames, sel, names, image

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim not in (2, 3):
        raise ValueError(f"Expected 2D (Y, X) or 3D (C, Y, X) array; got shape {arr.shape}")
    if arr.size == 0 or any(dim == 0 for dim in arr.shape):
        raise ValueError(f"Input image cannot be empty; got shape {arr.shape}")
    if t_idx != 0:
        raise IndexError(f"frame_t {t_idx} out of range for array with nT=1")
    if z_idx != 0:
        raise IndexError(f"slice_z {z_idx} out of range for array with nZ=1")

    if arr.ndim == 2:
        sel = _validate_channel_selection(channels, 1)
        frames = arr[np.newaxis, :, :][sel]
    else:
        sel = _validate_channel_selection(channels, arr.shape[0])
        frames = arr[sel]
    names = _resolve_profile_channel_names(None, sel, is_rgb=False)
    return frames, sel, names, None


def line_profile(
    image: ImagePlus | np.ndarray,
    line: Roi | Sequence[tuple[float, float]],
    *,
    line_width: int = 1,
    step_px: float = 1.0,
    coord_order: str = "yx",
    channels: Sequence[int] | None = None,
    slice_z: int = 0,
    frame_t: int = 0,
    pixel_size: float | None = None,
    unit: str | None = None,
) -> dict[str, Any]:
    """Sample calibrated single- or multi-channel intensity profiles along a line or polyline.

    Accepts 2D `(Y, X)`, 3D `(C, Y, X)`, or calibrated `ImagePlus` (`COLOR_RGB` unpacked to
    3 R/G/B channels or hyperstacks sliced at `(frame_t, slice_z)`), with bilinear subpixel
    sampling and perpendicular strip aggregation over `line_width >= 1`.
    """
    lw = _validate_int_param(line_width, "line_width")
    if lw < 1:
        raise ValueError(f"line_width must be an integer >= 1; got {line_width!r}")
    step_val = _validate_positive_float(step_px, "step_px")
    eff_px_override = (
        _validate_positive_float(pixel_size, "pixel_size") if pixel_size is not None else None
    )

    frames, sel_channels, ch_names, src_imp = _extract_line_profile_frames(
        image, channels=channels, slice_z=slice_z, frame_t=frame_t
    )
    pts = _extract_polyline_points(line, coord_order)
    sample_y, sample_x = _resample_polyline(pts, step_val, lw)

    center_y = sample_y.mean(axis=1)
    center_x = sample_x.mean(axis=1)
    coords_yx = np.column_stack((center_y, center_x)).astype(np.float64)
    if coords_yx.shape[0] <= 1:
        distance_px = np.zeros(coords_yx.shape[0], dtype=np.float64)
    else:
        step_dists = np.hypot(np.diff(center_y), np.diff(center_x))
        distance_px = np.concatenate((np.array([0.0], dtype=np.float64), np.cumsum(step_dists)))

    if eff_px_override is not None:
        eff_px = eff_px_override
        eff_py = eff_px_override
    elif (
        src_imp is not None
        and src_imp.calibration is not None
        and math.isfinite(float(src_imp.calibration.pixel_width))
        and float(src_imp.calibration.pixel_width) > 0.0
    ):
        eff_px = float(src_imp.calibration.pixel_width)
        raw_py = float(src_imp.calibration.pixel_height)
        eff_py = raw_py if (math.isfinite(raw_py) and raw_py > 0.0) else eff_px
    else:
        eff_px = 1.0
        eff_py = 1.0

    if unit is not None:
        eff_unit = str(unit)
    elif src_imp is not None and src_imp.calibration is not None and src_imp.calibration.unit:
        eff_unit = str(src_imp.calibration.unit)
    else:
        eff_unit = "pixel"

    if coords_yx.shape[0] <= 1:
        distance = np.zeros(coords_yx.shape[0], dtype=np.float64)
    elif eff_px == eff_py:
        distance = (distance_px * eff_px).astype(np.float64)
    else:
        phys_steps = np.hypot(np.diff(center_x) * eff_px, np.diff(center_y) * eff_py)
        distance = np.concatenate((np.array([0.0], dtype=np.float64), np.cumsum(phys_steps))).astype(np.float64)

    sampled = _bilinear_sample_frames(
        frames, sample_y, sample_x, ignore_zero_weights=True
    )
    finite = np.isfinite(sampled)
    counts = np.sum(finite, axis=-1)
    has_any = counts > 0

    clean_zero = np.where(finite, sampled, 0.0)
    sums = np.sum(clean_zero, axis=-1)
    mean = np.full(counts.shape, np.nan, dtype=np.float64)
    mean[has_any] = sums[has_any] / counts[has_any]

    with np.errstate(invalid="ignore", over="ignore"):
        diff = np.where(finite, sampled - mean[..., np.newaxis], 0.0)
        sq_sums = np.sum(diff * diff, axis=-1)
    var = np.full(counts.shape, np.nan, dtype=np.float64)
    var[has_any] = sq_sums[has_any] / counts[has_any]
    std = np.sqrt(var)

    vmin = np.where(has_any, np.min(np.where(finite, sampled, np.inf), axis=-1), np.nan)
    vmax = np.where(has_any, np.max(np.where(finite, sampled, -np.inf), axis=-1), np.nan)

    if len(sel_channels) == 1:
        values_out = mean[0]
        std_out = std[0]
        min_out = vmin[0]
        max_out = vmax[0]
    else:
        values_out = mean
        std_out = std
        min_out = vmin
        max_out = vmax

    return {
        "distance_px": distance_px,
        "distance": distance,
        "unit": eff_unit,
        "coords_yx": coords_yx,
        "values": values_out,
        "std": std_out,
        "min": min_out,
        "max": max_out,
        "channel_names": ch_names,
    }
