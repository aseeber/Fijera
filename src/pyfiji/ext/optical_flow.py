"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D optical flow, PIV, warping, kinematics, and elastic registration.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `PIVResult` / `FlowKinematics`: typed dataclasses for interrogation-grid PIV and
    continuum flow-kinematics outputs.
  * `optical_flow_lk`: dense single-scale Gaussian-windowed Lucas-Kanade optical flow
    with structure-tensor eigenvalue conditioning.
  * `optical_flow_hs`: dense Horn-Schunck variational optical flow using the 8-neighbor
    Laplacian average and early stopping.
  * `optical_flow_pyramid`: coarse-to-fine Gaussian pyramid optical flow with iterative
    pull-back warping for multi-pixel shifts and smooth non-rigid deformations.
  * `piv_flow`: overlapping Hann/zero-mean FFT cross-correlation PIV with 3-point
    parabolic sub-pixel peak refinement and dense bilinear upsampling.
  * `warp_flow_2d`: pull-back dense displacement warp supporting `(2, H, W)` and
    `(H, W, 2)` flow fields, nearest/bilinear interpolation, border modes, and
    calibrated `ImagePlus` preservation.
  * `flow_kinematics`: physical velocity scaling and continuum invariants (speed,
    divergence, curl, normal strain, shear strain, and strain rate).
  * `register_elastic_stack`: elastic alignment of `(T, H, W)` NumPy stacks and
    multi-slice `ImagePlus` objects in `"reference"` or `"sequential"` mode.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "FlowKinematics",
    "PIVResult",
    "flow_kinematics",
    "optical_flow_hs",
    "optical_flow_lk",
    "optical_flow_pyramid",
    "piv_flow",
    "register_elastic_stack",
    "warp_flow_2d",
]

_VALID_FLOW_METHODS = ("lk", "hs")
_VALID_WARP_MODES = ("edge", "nearest", "constant", "reflect")
_VALID_STACK_MODES = ("reference", "sequential")


@dataclass
class PIVResult:
    """Output container for block cross-correlation PIV."""

    grid_y: np.ndarray
    grid_x: np.ndarray
    vy: np.ndarray
    vx: np.ndarray
    correlation: np.ndarray
    dense_flow: np.ndarray


@dataclass
class FlowKinematics:
    """Continuum kinematics and strain-rate invariants derived from a 2D flow field."""

    speed: np.ndarray
    divergence: np.ndarray
    curl: np.ndarray
    shear_strain: np.ndarray
    normal_strain: np.ndarray
    strain_rate: np.ndarray
    mean_speed: float
    max_speed: float


def _unpack_rgb_plane(packed: np.ndarray) -> np.ndarray:
    """Unpack `(H, W)` `uint32` `0xFFRRGGBB` plane into `(H, W, 3)` `uint8`."""
    u32 = np.asarray(packed, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def _plane_to_luminance(plane: np.ndarray, is_rgb: bool) -> np.ndarray:
    """Convert a 2D grayscale or packed `COLOR_RGB` plane to `float64` luminance."""
    if not is_rgb:
        return np.asarray(plane, dtype=np.float64)
    rgb = _unpack_rgb_plane(plane).astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def _extract_2d_frame(frame: np.ndarray | ImagePlus, name: str) -> np.ndarray:
    """Validate and convert a 2D array or single-plane `ImagePlus` to `float64`."""
    if isinstance(frame, ImagePlus):
        nT, nZ, nC, _, _ = frame.planes.shape
        if nT != 1 or nZ != 1 or nC != 1:
            raise ValueError(
                f"{name} must be a single-plane ImagePlus; got planes shape {frame.planes.shape}"
            )
        arr = _plane_to_luminance(
            frame.planes.plane(0, 0, 0),
            is_rgb=(frame.image_type == COLOR_RGB),
        )
    else:
        arr = np.asarray(frame, dtype=np.float64)
        if arr.ndim != 2:
            raise ValueError(f"{name} must be a 2D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"{name} must be non-empty; got shape {arr.shape}")
    return arr


def _extract_frame_pair(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
) -> tuple[np.ndarray, np.ndarray]:
    """Extract matching 2D `float64` frames."""
    f0 = _extract_2d_frame(frame0, "frame0")
    f1 = _extract_2d_frame(frame1, "frame1")
    if f0.shape != f1.shape:
        raise ValueError(
            f"frame0 shape {f0.shape} does not match frame1 shape {f1.shape}"
        )
    return f0, f1


def _reflect_indices(indices: np.ndarray, size: int) -> np.ndarray:
    """Reflect integer indices symmetrically into `[0, size - 1]`."""
    if size <= 1:
        return np.zeros_like(indices, dtype=np.intp)
    period = 2 * (size - 1)
    mod = np.mod(indices, period)
    return np.where(mod < size, mod, period - mod).astype(np.intp)


def _reflect_coords_float(coords: np.ndarray, size: int) -> np.ndarray:
    """Reflect floating-point coordinates continuously into `[0, size - 1]`."""
    if size <= 1:
        return np.zeros_like(coords, dtype=np.float64)
    period = 2.0 * float(size - 1)
    mod = np.mod(coords, period)
    return np.where(mod <= float(size - 1), mod, period - mod)


def _gaussian_kernel_1d(sigma: float, radius: int | None = None) -> np.ndarray:
    """Construct a normalized 1D Gaussian kernel."""
    r = int(radius) if radius is not None else max(1, int(math.ceil(3.5 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float64)
    with np.errstate(over="ignore"):
        k = np.exp(-0.5 * (x / sigma) ** 2)
    s = float(np.sum(k))
    return k / s if s > 0.0 else np.array([1.0], dtype=np.float64)


def _convolve_1d_reflect(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """Convolve a 2D `float64` array along `axis` with reflection boundary padding."""
    r = kernel.size // 2
    n = arr.shape[axis]
    idx = _reflect_indices(np.arange(-r, n + r, dtype=np.intp), n)
    padded = np.take(arr, idx, axis=axis)
    out = np.zeros_like(arr, dtype=np.float64)
    if axis == 0:
        for offset, weight in enumerate(kernel):
            if weight != 0.0:
                out += float(weight) * padded[offset : offset + n, :]
    else:
        for offset, weight in enumerate(kernel):
            if weight != 0.0:
                out += float(weight) * padded[:, offset : offset + n]
    return out


def _gaussian_blur_2d(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Apply separable 2D Gaussian smoothing with reflection boundaries."""
    if sigma < 0.0 or not math.isfinite(sigma):
        raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")
    if sigma == 0.0:
        return np.asarray(arr, dtype=np.float64).copy()
    k = _gaussian_kernel_1d(float(sigma))
    return _convolve_1d_reflect(_convolve_1d_reflect(arr, k, axis=0), k, axis=1)


def _gaussian_window_2d(arr: np.ndarray, window_radius: int) -> np.ndarray:
    """Apply a separable Gaussian window of radius `window_radius`."""
    win_sigma = max(1.0, float(window_radius) / 2.0)
    k = _gaussian_kernel_1d(win_sigma, radius=int(window_radius))
    return _convolve_1d_reflect(_convolve_1d_reflect(arr, k, axis=0), k, axis=1)


def _central_spatial_gradients(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute `(grad_y, grad_x)` via reflection-padded central differences."""
    h, w = arr.shape
    iy_m = _reflect_indices(np.arange(-1, h - 1, dtype=np.intp), h)
    iy_p = _reflect_indices(np.arange(1, h + 1, dtype=np.intp), h)
    ix_m = _reflect_indices(np.arange(-1, w - 1, dtype=np.intp), w)
    ix_p = _reflect_indices(np.arange(1, w + 1, dtype=np.intp), w)
    gy = 0.5 * (arr[iy_p, :] - arr[iy_m, :])
    gx = 0.5 * (arr[:, ix_p] - arr[:, ix_m])
    return gy, gx


def _midpoint_spatiotemporal_gradients(
    f0: np.ndarray,
    f1: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute centered `(Iy, Ix, It)` for forward motion `frame0 -> frame1`."""
    gy0, gx0 = _central_spatial_gradients(f0)
    gy1, gx1 = _central_spatial_gradients(f1)
    iy = 0.5 * (gy0 + gy1)
    ix = 0.5 * (gx0 + gx1)
    it = f1 - f0
    return iy, ix, it


def _hs_sor_step(
    pvy: np.ndarray,
    pvx: np.ndarray,
    iy: np.ndarray,
    ix: np.ndarray,
    it: np.ndarray,
    denom: np.ndarray,
    omega: float,
) -> None:
    """In-place 4-color SOR sweep using the 8-neighbor (`1/6` cardinal, `1/12` diagonal) average."""
    h, w = iy.shape
    for py_off in (0, 1):
        for px_off in (0, 1):
            r0 = 1 + py_off
            c0 = 1 + px_off
            r1 = h + 1
            c1 = w + 1
            if r0 >= r1 or c0 >= c1:
                continue

            card_vy = (
                pvy[r0 - 1 : r1 - 1 : 2, c0:c1:2]
                + pvy[r0 + 1 : r1 + 1 : 2, c0:c1:2]
                + pvy[r0:r1:2, c0 - 1 : c1 - 1 : 2]
                + pvy[r0:r1:2, c0 + 1 : c1 + 1 : 2]
            )
            diag_vy = (
                pvy[r0 - 1 : r1 - 1 : 2, c0 - 1 : c1 - 1 : 2]
                + pvy[r0 - 1 : r1 - 1 : 2, c0 + 1 : c1 + 1 : 2]
                + pvy[r0 + 1 : r1 + 1 : 2, c0 - 1 : c1 - 1 : 2]
                + pvy[r0 + 1 : r1 + 1 : 2, c0 + 1 : c1 + 1 : 2]
            )
            vy_bar = (1.0 / 6.0) * card_vy + (1.0 / 12.0) * diag_vy

            card_vx = (
                pvx[r0 - 1 : r1 - 1 : 2, c0:c1:2]
                + pvx[r0 + 1 : r1 + 1 : 2, c0:c1:2]
                + pvx[r0:r1:2, c0 - 1 : c1 - 1 : 2]
                + pvx[r0:r1:2, c0 + 1 : c1 + 1 : 2]
            )
            diag_vx = (
                pvx[r0 - 1 : r1 - 1 : 2, c0 - 1 : c1 - 1 : 2]
                + pvx[r0 - 1 : r1 - 1 : 2, c0 + 1 : c1 + 1 : 2]
                + pvx[r0 + 1 : r1 + 1 : 2, c0 - 1 : c1 - 1 : 2]
                + pvx[r0 + 1 : r1 + 1 : 2, c0 + 1 : c1 + 1 : 2]
            )
            vx_bar = (1.0 / 6.0) * card_vx + (1.0 / 12.0) * diag_vx

            iy_s = iy[py_off::2, px_off::2]
            ix_s = ix[py_off::2, px_off::2]
            it_s = it[py_off::2, px_off::2]
            den_s = denom[py_off::2, px_off::2]

            common = (ix_s * vx_bar + iy_s * vy_bar + it_s) / den_s
            vx_gs = vx_bar - ix_s * common
            vy_gs = vy_bar - iy_s * common

            vx_old = pvx[r0:r1:2, c0:c1:2]
            vy_old = pvy[r0:r1:2, c0:c1:2]
            pvx[r0:r1:2, c0:c1:2] = (1.0 - omega) * vx_old + omega * vx_gs
            pvy[r0:r1:2, c0:c1:2] = (1.0 - omega) * vy_old + omega * vy_gs


def _sync_pad_reflect_1px(padded: np.ndarray) -> None:
    """Refresh 1-pixel reflection border of `(H + 2, W + 2)` buffer in place."""
    h = padded.shape[0] - 2
    w = padded.shape[1] - 2
    top_src = 2 if h >= 2 else 1
    bot_src = h - 1 if h >= 2 else h
    left_src = 2 if w >= 2 else 1
    right_src = w - 1 if w >= 2 else w
    padded[0, 1 : w + 1] = padded[top_src, 1 : w + 1]
    padded[h + 1, 1 : w + 1] = padded[bot_src, 1 : w + 1]
    padded[:, 0] = padded[:, left_src]
    padded[:, w + 1] = padded[:, right_src]


def optical_flow_lk(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    window_radius: int = 4,
    sigma: float = 1.0,
    tau: float = 1e-4,
) -> np.ndarray:
    """Compute dense single-scale Gaussian-windowed Lucas-Kanade optical flow `(2, H, W)`.

    Returns forward displacement `(vy, vx)` from `frame0` to `frame1` satisfying
    `I_x * vx + I_y * vy + I_t = 0`. Regions whose minimum structure-tensor eigenvalue
    is below `tau` are zeroed out.
    """
    if isinstance(window_radius, bool) or int(window_radius) < 1:
        raise ValueError(f"window_radius must be >= 1; got {window_radius!r}")
    w_rad = int(window_radius)
    sig = float(sigma)
    if sig < 0.0 or not math.isfinite(sig):
        raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")
    tau_val = float(tau)
    if tau_val < 0.0 or not math.isfinite(tau_val):
        raise ValueError(f"tau must be finite and >= 0; got {tau!r}")

    f0, f1 = _extract_frame_pair(frame0, frame1)
    with np.errstate(invalid="ignore", over="ignore"):
        if sig > 0.0:
            f0 = _gaussian_blur_2d(f0, sig)
            f1 = _gaussian_blur_2d(f1, sig)

        iy, ix, it = _midpoint_spatiotemporal_gradients(f0, f1)

        sxx = _gaussian_window_2d(ix * ix, w_rad)
        syy = _gaussian_window_2d(iy * iy, w_rad)
        sxy = _gaussian_window_2d(ix * iy, w_rad)
        sxt = _gaussian_window_2d(ix * it, w_rad)
        syt = _gaussian_window_2d(iy * it, w_rad)

        trace = sxx + syy
        diff = sxx - syy
        disc = np.sqrt(np.maximum(0.0, diff * diff + 4.0 * sxy * sxy))
        lam_min = 0.5 * (trace - disc)
        det = sxx * syy - sxy * sxy

        det_floor = max(1e-15, tau_val * tau_val)
        valid = (lam_min >= tau_val) & (det > det_floor)

        safe_det = np.where(valid, det, 1.0)
        vx = np.where(valid, (-syy * sxt + sxy * syt) / safe_det, 0.0)
        vy = np.where(valid, (sxy * sxt - sxx * syt) / safe_det, 0.0)
    return np.stack((vy, vx), axis=0).astype(np.float64, copy=False)


def optical_flow_hs(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    alpha: float = 1.0,
    n_iter: int = 100,
    tol: float = 1e-4,
    sigma: float = 1.0,
) -> np.ndarray:
    """Compute dense Horn-Schunck variational optical flow `(2, H, W)` `(vy, vx)`."""
    alpha_val = float(alpha)
    if alpha_val <= 0.0 or not math.isfinite(alpha_val):
        raise ValueError(f"alpha must be finite and > 0; got {alpha!r}")
    if isinstance(n_iter, bool) or int(n_iter) < 1:
        raise ValueError(f"n_iter must be >= 1; got {n_iter!r}")
    iters = int(n_iter)
    tol_val = float(tol)
    if tol_val < 0.0 or not math.isfinite(tol_val):
        raise ValueError(f"tol must be finite and >= 0; got {tol!r}")
    sig = float(sigma)
    if sig < 0.0 or not math.isfinite(sig):
        raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")

    f0, f1 = _extract_frame_pair(frame0, frame1)
    with np.errstate(invalid="ignore", over="ignore"):
        if sig > 0.0:
            f0 = _gaussian_blur_2d(f0, sig)
            f1 = _gaussian_blur_2d(f1, sig)

        iy, ix, it = _midpoint_spatiotemporal_gradients(f0, f1)
        g2 = ix * ix + iy * iy
        mean_g2 = float(np.mean(g2))
        if mean_g2 <= 1e-15:
            return np.zeros((2, f0.shape[0], f0.shape[1]), dtype=np.float64)

        # Scale smoothness weight by characteristic gradient energy for intensity-range invariance.
        lam = 4.0 * alpha_val * mean_g2
        denom = np.maximum(lam + g2, 1e-15)

        h, w = f0.shape
        pvy = np.zeros((h + 2, w + 2), dtype=np.float64)
        pvx = np.zeros((h + 2, w + 2), dtype=np.float64)
        prev_vy = np.zeros_like(f0, dtype=np.float64)
        prev_vx = np.zeros_like(f0, dtype=np.float64)
        omega = 1.5

        for _ in range(iters):
            _sync_pad_reflect_1px(pvy)
            _sync_pad_reflect_1px(pvx)
            _hs_sor_step(pvy, pvx, iy, ix, it, denom, omega)
            cur_vy = pvy[1 : h + 1, 1 : w + 1]
            cur_vx = pvx[1 : h + 1, 1 : w + 1]
            delta = max(
                float(np.max(np.abs(cur_vx - prev_vx))),
                float(np.max(np.abs(cur_vy - prev_vy))),
            )
            np.copyto(prev_vy, cur_vy)
            np.copyto(prev_vx, cur_vx)
            if tol_val > 0.0 and delta < tol_val:
                break

    return np.stack((prev_vy, prev_vx), axis=0).astype(np.float64, copy=False)


def _bilinear_sample_2d(
    src: np.ndarray,
    ys: np.ndarray,
    xs: np.ndarray,
    *,
    order: int,
    mode: str,
    cval: float,
) -> np.ndarray:
    """Sample a 2D `float64` or `(H, W, C)` `float64` array at continuous `(ys, xs)`."""
    h, w = src.shape[:2]
    if mode in ("edge", "nearest"):
        yq = np.clip(ys, 0.0, float(h - 1))
        xq = np.clip(xs, 0.0, float(w - 1))
        valid: np.ndarray | None = None
    elif mode == "reflect":
        yq = _reflect_coords_float(ys, h)
        xq = _reflect_coords_float(xs, w)
        valid = None
    elif mode == "constant":
        eps = 1e-9
        valid = (
            (ys >= -eps)
            & (ys <= float(h - 1) + eps)
            & (xs >= -eps)
            & (xs <= float(w - 1) + eps)
        )
        yq = np.clip(ys, 0.0, float(h - 1))
        xq = np.clip(xs, 0.0, float(w - 1))
    else:
        raise ValueError(f"mode must be one of {_VALID_WARP_MODES}; got {mode!r}")

    if order == 0:
        yi = np.clip(np.rint(yq).astype(np.intp), 0, h - 1)
        xi = np.clip(np.rint(xq).astype(np.intp), 0, w - 1)
        out = src[yi, xi]
    elif order == 1:
        y0 = np.floor(yq).astype(np.intp)
        x0 = np.floor(xq).astype(np.intp)
        fy = yq - y0
        fx = xq - x0
        y1 = np.clip(y0 + 1, 0, h - 1)
        x1 = np.clip(x0 + 1, 0, w - 1)
        y0 = np.clip(y0, 0, h - 1)
        x0 = np.clip(x0, 0, w - 1)

        v00 = src[y0, x0]
        v01 = src[y0, x1]
        v10 = src[y1, x0]
        v11 = src[y1, x1]

        if src.ndim == 3:
            fy = fy[:, :, None]
            fx = fx[:, :, None]

        w00 = (1.0 - fy) * (1.0 - fx)
        w01 = (1.0 - fy) * fx
        w10 = fy * (1.0 - fx)
        w11 = fy * fx
        with np.errstate(invalid="ignore", over="ignore"):
            out = w00 * v00 + w01 * v01 + w10 * v10 + w11 * v11
    else:
        raise ValueError(f"order must be 0 or 1; got {order!r}")

    if valid is not None:
        mask = valid[:, :, None] if src.ndim == 3 else valid
        out = np.where(mask, out, float(cval))
    return out


def _cast_to_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast a `float64` array back to `dtype` with rounding and clipping for integers."""
    dt = np.dtype(dtype)
    if dt == np.bool_:
        return arr >= 0.5
    if np.issubdtype(dt, np.integer):
        info = np.iinfo(dt)
        return np.clip(np.rint(arr), info.min, info.max).astype(dt)
    return arr.astype(dt)


def _normalize_flow_2d(flow: Any, expected_hw: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Validate and extract `(fy, fx)` float64 planes from `(2, H, W)` or `(H, W, 2)`."""
    arr = np.asarray(flow, dtype=np.float64)
    h, w = expected_hw
    if arr.ndim != 3:
        raise ValueError(f"flow must be 3D `(2, H, W)` or `(H, W, 2)`; got shape {arr.shape}")
    if arr.shape == (2, h, w):
        fy, fx = arr[0], arr[1]
    elif arr.shape == (h, w, 2):
        fy, fx = arr[..., 0], arr[..., 1]
    else:
        raise ValueError(
            f"flow shape {arr.shape} is incompatible with image shape {(h, w)}"
        )
    if not (np.all(np.isfinite(fy)) and np.all(np.isfinite(fx))):
        raise ValueError("flow contains non-finite values")
    return fy, fx


def _clone_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, LUTs, composite settings, slice labels, and properties."""
    if src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.luts = [Lut(lut.palette.copy(), min=lut.min, max=lut.max) for lut in src.luts]
    dst._color_model = Lut(
        dst.luts[0].palette.copy(),
        min=dst.luts[0].min,
        max=dst.luts[0].max,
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


def _warp_2d_array(
    plane: np.ndarray,
    ys: np.ndarray,
    xs: np.ndarray,
    *,
    order: int,
    mode: str,
    cval: float,
    is_rgb: bool = False,
) -> np.ndarray:
    """Warp a single 2D grayscale, `(H, W, C)`, or packed `COLOR_RGB` plane."""
    if is_rgb:
        rgb = _unpack_rgb_plane(plane).astype(np.float64)
        warped = _bilinear_sample_2d(rgb, ys, xs, order=order, mode=mode, cval=cval)
        return color_processor.pack_rgb(_cast_to_dtype(warped, np.dtype(np.uint8)))
    src = np.asarray(plane)
    warped = _bilinear_sample_2d(
        src.astype(np.float64, copy=False),
        ys,
        xs,
        order=order,
        mode=mode,
        cval=cval,
    )
    return _cast_to_dtype(warped, src.dtype)


def warp_flow_2d(
    image: np.ndarray | ImagePlus,
    flow: np.ndarray,
    *,
    order: int = 1,
    mode: str = "edge",
    cval: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Pull-back dense displacement warp: `out[y, x] = image(y + fy, x + fx)`.

    Accepts `(2, H, W)` or `(H, W, 2)` displacement fields, `order` in `{0, 1}`, and
    `mode` in `{"edge", "nearest", "constant", "reflect"}`. Preserves array dtype or
    `ImagePlus` calibration and metadata.
    """
    if isinstance(order, bool) or int(order) not in (0, 1):
        raise ValueError(f"order must be 0 or 1; got {order!r}")
    ord_val = int(order)
    if mode not in _VALID_WARP_MODES:
        raise ValueError(f"mode must be one of {_VALID_WARP_MODES}; got {mode!r}")
    cval_f = float(cval)
    src_kind = (
        np.dtype(image.planes.dtype).kind
        if isinstance(image, ImagePlus)
        else np.asarray(image).dtype.kind
    )
    if mode == "constant" and src_kind in ("i", "u", "b") and not math.isfinite(cval_f):
        raise ValueError("cval must be finite for integer/bool images")

    if isinstance(image, ImagePlus):
        nT, nZ, nC, h, w = image.planes.shape
        if h == 0 or w == 0:
            raise ValueError(f"ImagePlus plane must be non-empty; got {(h, w)}")
        fy, fx = _normalize_flow_2d(flow, (h, w))
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        ys = yy + fy
        xs = xx + fx
        is_rgb = image.image_type == COLOR_RGB
        out_arr = np.empty((nT, nZ, nC, h, w), dtype=np.dtype(image.planes.dtype))
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    out_arr[t, z, c] = _warp_2d_array(
                        image.planes.plane(t, z, c),
                        ys,
                        xs,
                        order=ord_val,
                        mode=mode,
                        cval=cval_f,
                        is_rgb=is_rgb,
                    )
        out_imp = ImagePlus(
            image.title,
            ArrayPlanes(out_arr),
            image_type=image.image_type,
        )
        _clone_image_metadata(image, out_imp)
        return out_imp

    arr = np.asarray(image)
    if arr.ndim not in (2, 3):
        raise ValueError(f"image must be 2D `(H, W)` or 3D `(H, W, C)`; got shape {arr.shape}")
    h, w = arr.shape[:2]
    if h == 0 or w == 0:
        raise ValueError(f"image must be non-empty; got shape {arr.shape}")
    fy, fx = _normalize_flow_2d(flow, (h, w))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    return _warp_2d_array(
        arr,
        yy + fy,
        xx + fx,
        order=ord_val,
        mode=mode,
        cval=cval_f,
        is_rgb=False,
    )


def _upsample_flow_2x(flow: np.ndarray, target_hw: tuple[int, int]) -> np.ndarray:
    """Bilinearly upsample a `(2, H_c, W_c)` flow field to `target_hw` and scale by 2."""
    th, tw = target_hw
    yy, xx = np.mgrid[0:th, 0:tw].astype(np.float64)
    ys = 0.5 * yy
    xs = 0.5 * xx
    vy_up = 2.0 * _bilinear_sample_2d(flow[0], ys, xs, order=1, mode="edge", cval=0.0)
    vx_up = 2.0 * _bilinear_sample_2d(flow[1], ys, xs, order=1, mode="edge", cval=0.0)
    return np.stack((vy_up, vx_up), axis=0)


def optical_flow_pyramid(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    method: str = "lk",
    levels: int = 3,
    window_radius: int = 4,
    alpha: float = 1.0,
    n_iter: int = 50,
    warp_iters: int = 3,
    sigma: float = 1.0,
) -> np.ndarray:
    """Compute coarse-to-fine Gaussian pyramid optical flow `(2, H, W)` `(vy, vx)`."""
    if method not in _VALID_FLOW_METHODS:
        raise ValueError(f"method must be one of {_VALID_FLOW_METHODS}; got {method!r}")
    if isinstance(levels, bool) or int(levels) < 1:
        raise ValueError(f"levels must be >= 1; got {levels!r}")
    n_levels = int(levels)
    if isinstance(window_radius, bool) or int(window_radius) < 1:
        raise ValueError(f"window_radius must be >= 1; got {window_radius!r}")
    w_rad = int(window_radius)
    alpha_val = float(alpha)
    if alpha_val <= 0.0 or not math.isfinite(alpha_val):
        raise ValueError(f"alpha must be finite and > 0; got {alpha!r}")
    if isinstance(n_iter, bool) or int(n_iter) < 1:
        raise ValueError(f"n_iter must be >= 1; got {n_iter!r}")
    iters = int(n_iter)
    if isinstance(warp_iters, bool) or int(warp_iters) < 1:
        raise ValueError(f"warp_iters must be >= 1; got {warp_iters!r}")
    w_iters = int(warp_iters)
    sig = float(sigma)
    if sig < 0.0 or not math.isfinite(sig):
        raise ValueError(f"sigma must be finite and >= 0; got {sigma!r}")

    f0, f1 = _extract_frame_pair(frame0, frame1)

    pyr0 = [f0]
    pyr1 = [f1]
    for _ in range(1, n_levels):
        cur0 = pyr0[-1]
        cur1 = pyr1[-1]
        nh = (cur0.shape[0] + 1) // 2
        nw = (cur0.shape[1] + 1) // 2
        if nh < 4 or nw < 4:
            break
        pyr0.append(_gaussian_blur_2d(cur0, 1.0)[::2, ::2])
        pyr1.append(_gaussian_blur_2d(cur1, 1.0)[::2, ::2])

    flow: np.ndarray | None = None
    for lvl in range(len(pyr0) - 1, -1, -1):
        lvl0 = pyr0[lvl]
        lvl1 = pyr1[lvl]
        if flow is None:
            flow = np.zeros((2, lvl0.shape[0], lvl0.shape[1]), dtype=np.float64)
        else:
            flow = _upsample_flow_2x(flow, lvl0.shape)

        for _ in range(w_iters):
            warped1 = warp_flow_2d(lvl1, flow, order=1, mode="edge")
            if method == "lk":
                df = optical_flow_lk(
                    lvl0,
                    warped1,
                    window_radius=w_rad,
                    sigma=sig,
                )
            else:
                df = optical_flow_hs(
                    lvl0,
                    warped1,
                    alpha=alpha_val,
                    n_iter=iters,
                    sigma=sig,
                )
            flow = flow + df

    assert flow is not None
    return flow


def _parabolic_peak_1d(vm1: float, v0: float, vp1: float) -> float:
    """Compute 3-point parabolic sub-pixel offset in `[-0.5, 0.5]`."""
    denom = 2.0 * (vm1 - 2.0 * v0 + vp1)
    if denom >= -1e-12:
        return 0.0
    return float(np.clip((vm1 - vp1) / denom, -0.5, 0.5))


def _upsample_piv_grid_dense(
    cy: np.ndarray,
    cx: np.ndarray,
    vy: np.ndarray,
    vx: np.ndarray,
    step: int,
    shape_hw: tuple[int, int],
) -> np.ndarray:
    """Bilinearly interpolate `(ny, nx)` PIV vectors onto full `(2, H, W)` resolution."""
    h, w = shape_hw
    ny, nx = vy.shape
    yy = np.arange(h, dtype=np.float64)
    xx = np.arange(w, dtype=np.float64)

    if ny == 1:
        iy0 = np.zeros(h, dtype=np.intp)
        iy1 = np.zeros(h, dtype=np.intp)
        fy = np.zeros((h, 1), dtype=np.float64)
    else:
        ty = np.clip((yy - cy[0]) / float(step), 0.0, float(ny - 1))
        iy0 = np.clip(np.floor(ty).astype(np.intp), 0, ny - 2)
        iy1 = iy0 + 1
        fy = (ty - iy0)[:, None]

    if nx == 1:
        ix0 = np.zeros(w, dtype=np.intp)
        ix1 = np.zeros(w, dtype=np.intp)
        fx = np.zeros((1, w), dtype=np.float64)
    else:
        tx = np.clip((xx - cx[0]) / float(step), 0.0, float(nx - 1))
        ix0 = np.clip(np.floor(tx).astype(np.intp), 0, nx - 2)
        ix1 = ix0 + 1
        fx = (tx - ix0)[None, :]

    w00 = (1.0 - fy) * (1.0 - fx)
    w01 = (1.0 - fy) * fx
    w10 = fy * (1.0 - fx)
    w11 = fy * fx

    dense_vy = (
        w00 * vy[np.ix_(iy0, ix0)]
        + w01 * vy[np.ix_(iy0, ix1)]
        + w10 * vy[np.ix_(iy1, ix0)]
        + w11 * vy[np.ix_(iy1, ix1)]
    )
    dense_vx = (
        w00 * vx[np.ix_(iy0, ix0)]
        + w01 * vx[np.ix_(iy0, ix1)]
        + w10 * vx[np.ix_(iy1, ix0)]
        + w11 * vx[np.ix_(iy1, ix1)]
    )
    return np.stack((dense_vy, dense_vx), axis=0).astype(np.float64, copy=False)


def piv_flow(
    frame0: np.ndarray | ImagePlus,
    frame1: np.ndarray | ImagePlus,
    *,
    block_size: int = 16,
    overlap: int = 8,
    search_radius: int | None = None,
    upsample: bool = True,
) -> PIVResult:
    """Compute block cross-correlation PIV over overlapping interrogation windows."""
    if isinstance(block_size, bool) or int(block_size) < 2:
        raise ValueError(f"block_size must be >= 2; got {block_size!r}")
    bsize = int(block_size)
    if isinstance(overlap, bool) or int(overlap) < 0 or int(overlap) >= bsize:
        raise ValueError(f"overlap must satisfy 0 <= overlap < block_size; got {overlap!r}")
    ov = int(overlap)
    step = bsize - ov

    if search_radius is None:
        rad = max(1, bsize // 2)
    else:
        if isinstance(search_radius, bool) or int(search_radius) < 0:
            raise ValueError(f"search_radius must be >= 0; got {search_radius!r}")
        rad = int(search_radius)

    f0, f1 = _extract_frame_pair(frame0, frame1)
    h, w = f0.shape
    if h < bsize or w < bsize:
        raise ValueError(
            f"Frame shape {(h, w)} is smaller than block_size={bsize}"
        )

    y_starts = np.arange(0, h - bsize + 1, step, dtype=np.intp)
    x_starts = np.arange(0, w - bsize + 1, step, dtype=np.intp)
    cy = y_starts.astype(np.float64) + 0.5 * float(bsize - 1)
    cx = x_starts.astype(np.float64) + 0.5 * float(bsize - 1)
    grid_y, grid_x = np.meshgrid(cy, cx, indexing="ij")

    ny, nx = grid_y.shape
    vy = np.zeros((ny, nx), dtype=np.float64)
    vx = np.zeros((ny, nx), dtype=np.float64)
    corr = np.zeros((ny, nx), dtype=np.float64)

    if bsize >= 3:
        h1d = np.hanning(bsize)
        hann = np.outer(h1d, h1d)
    else:
        hann = np.ones((bsize, bsize), dtype=np.float64)

    weights = hann * hann
    w_sum = float(np.sum(weights))
    if w_sum <= 1e-12:
        weights = np.ones((bsize, bsize), dtype=np.float64)
        w_sum = float(bsize * bsize)

    fft_n = bsize + 2 * rad
    spec_w_conj = np.conj(np.fft.rfft2(weights, s=(fft_n, fft_n)))
    f1_pad = np.pad(f1, rad, mode="edge") if rad > 0 else f1
    span = 2 * rad + 1

    for iy, y0 in enumerate(y_starts):
        for ix, x0 in enumerate(x_starts):
            with np.errstate(invalid="ignore", over="ignore"):
                w0 = f0[y0 : y0 + bsize, x0 : x0 + bsize]
                mean0 = float(np.sum(weights * w0)) / w_sum
                dw0 = w0 - mean0
                e0 = float(np.sum(weights * dw0 * dw0))
                if e0 <= 1e-12:
                    continue

                kern = weights * dw0
                s_patch = f1_pad[y0 : y0 + fft_n, x0 : x0 + fft_n]

                spec_k_conj = np.conj(np.fft.rfft2(kern, s=(fft_n, fft_n)))
                spec_s1 = np.fft.rfft2(s_patch, s=(fft_n, fft_n))
                spec_s2 = np.fft.rfft2(s_patch * s_patch, s=(fft_n, fft_n))

                num = np.fft.irfft2(spec_s1 * spec_k_conj, s=(fft_n, fft_n))[:span, :span]
                sum_s1 = np.fft.irfft2(spec_s1 * spec_w_conj, s=(fft_n, fft_n))[:span, :span]
                sum_s2 = np.fft.irfft2(spec_s2 * spec_w_conj, s=(fft_n, fft_n))[:span, :span]

                e1 = np.maximum(0.0, sum_s2 - (sum_s1 * sum_s1) / w_sum)
                denom = np.sqrt(e0 * e1)
                if not np.any(denom > 1e-12):
                    continue
                sub_cc = np.divide(
                    num,
                    denom,
                    out=np.zeros_like(num, dtype=np.float64),
                    where=denom > 1e-12,
                )

            py, px = np.unravel_index(int(np.argmax(sub_cc)), sub_cc.shape)
            peak_corr = float(sub_cc[py, px])
            dy = float(int(py) - rad)
            dx = float(int(px) - rad)

            if upsample:
                if 0 < py < sub_cc.shape[0] - 1:
                    dy += _parabolic_peak_1d(
                        float(sub_cc[py - 1, px]),
                        peak_corr,
                        float(sub_cc[py + 1, px]),
                    )
                if 0 < px < sub_cc.shape[1] - 1:
                    dx += _parabolic_peak_1d(
                        float(sub_cc[py, px - 1]),
                        peak_corr,
                        float(sub_cc[py, px + 1]),
                    )

            vy[iy, ix] = dy
            vx[iy, ix] = dx
            corr[iy, ix] = peak_corr

    dense = _upsample_piv_grid_dense(cy, cx, vy, vx, step, (h, w))
    return PIVResult(
        grid_y=grid_y,
        grid_x=grid_x,
        vy=vy,
        vx=vx,
        correlation=corr,
        dense_flow=dense,
    )


def _parse_pixel_size(pixel_size: float | Sequence[float]) -> tuple[float, float]:
    """Validate and unpack scalar or 2-tuple `(py, px)` pixel spacing."""
    if isinstance(pixel_size, (int, float, np.number)) and not isinstance(pixel_size, bool):
        p = float(pixel_size)
        if p <= 0.0 or not math.isfinite(p):
            raise ValueError(f"pixel_size must be finite and > 0; got {pixel_size!r}")
        return p, p
    if isinstance(pixel_size, Sequence) and not isinstance(pixel_size, (str, bytes)):
        if len(pixel_size) != 2:
            raise ValueError(f"pixel_size tuple must have length 2; got {len(pixel_size)}")
        py = float(pixel_size[0])
        px = float(pixel_size[1])
        if py <= 0.0 or px <= 0.0 or not (math.isfinite(py) and math.isfinite(px)):
            raise ValueError(f"pixel_size entries must be finite and > 0; got {pixel_size!r}")
        return py, px
    raise ValueError(f"pixel_size must be a positive scalar or 2-tuple; got {pixel_size!r}")


def flow_kinematics(
    flow: np.ndarray,
    *,
    pixel_size: float | tuple[float, float] = 1.0,
    dt: float = 1.0,
) -> FlowKinematics:
    """Compute physical velocity, divergence, curl, and strain invariants from 2D flow."""
    arr = np.asarray(flow, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"flow must be 3D `(2, H, W)` or `(H, W, 2)`; got shape {arr.shape}")
    if arr.shape[0] == 2:
        fy, fx = arr[0], arr[1]
    elif arr.shape[2] == 2:
        fy, fx = arr[..., 0], arr[..., 1]
    else:
        raise ValueError(f"flow must have size 2 along axis 0 or 2; got shape {arr.shape}")

    h, w = fy.shape
    if h == 0 or w == 0:
        raise ValueError(f"flow spatial dimensions must be non-empty; got {(h, w)}")
    if not (np.all(np.isfinite(fy)) and np.all(np.isfinite(fx))):
        raise ValueError("flow contains non-finite values")

    py, px = _parse_pixel_size(pixel_size)
    dt_val = float(dt)
    if dt_val <= 0.0 or not math.isfinite(dt_val):
        raise ValueError(f"dt must be finite and > 0; got {dt!r}")

    vy = fy * (py / dt_val)
    vx = fx * (px / dt_val)

    dvy_dy = np.gradient(vy, py, axis=0) if h >= 2 else np.zeros_like(vy)
    dvy_dx = np.gradient(vy, px, axis=1) if w >= 2 else np.zeros_like(vy)
    dvx_dy = np.gradient(vx, py, axis=0) if h >= 2 else np.zeros_like(vx)
    dvx_dx = np.gradient(vx, px, axis=1) if w >= 2 else np.zeros_like(vx)

    speed = np.hypot(vy, vx)
    divergence = dvx_dx + dvy_dy
    curl = dvy_dx - dvx_dy
    normal_strain = dvx_dx - dvy_dy
    shear_strain = dvx_dy + dvy_dx
    exy = 0.5 * shear_strain
    strain_rate = np.sqrt(dvx_dx * dvx_dx + dvy_dy * dvy_dy + 2.0 * exy * exy)

    return FlowKinematics(
        speed=speed,
        divergence=divergence,
        curl=curl,
        shear_strain=shear_strain,
        normal_strain=normal_strain,
        strain_rate=strain_rate,
        mean_speed=float(np.mean(speed)),
        max_speed=float(np.max(speed)),
    )


def _compose_pullback_flows(flow_outer: np.ndarray, flow_inner: np.ndarray) -> np.ndarray:
    """Compose pull-back warps: `I(y + total(y)) == I(P_inner(y) + outer(P_inner(y)))`."""
    h, w = flow_inner.shape[1:]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ys = yy + flow_inner[0]
    xs = xx + flow_inner[1]
    outer_y = _bilinear_sample_2d(flow_outer[0], ys, xs, order=1, mode="edge", cval=0.0)
    outer_x = _bilinear_sample_2d(flow_outer[1], ys, xs, order=1, mode="edge", cval=0.0)
    return np.stack((flow_inner[0] + outer_y, flow_inner[1] + outer_x), axis=0)


def register_elastic_stack(
    stack: np.ndarray | ImagePlus,
    *,
    reference_index: int = 0,
    method: str = "lk",
    levels: int = 3,
    window_radius: int = 4,
    alpha: float = 1.0,
    mode: str = "reference",
) -> tuple[np.ndarray | ImagePlus, np.ndarray]:
    """Elastically align a `(T, H, W)` stack or multi-slice `ImagePlus`."""
    if method not in _VALID_FLOW_METHODS:
        raise ValueError(f"method must be one of {_VALID_FLOW_METHODS}; got {method!r}")
    if mode not in _VALID_STACK_MODES:
        raise ValueError(f"mode must be one of {_VALID_STACK_MODES}; got {mode!r}")
    if isinstance(levels, bool) or int(levels) < 1:
        raise ValueError(f"levels must be >= 1; got {levels!r}")
    if isinstance(window_radius, bool) or int(window_radius) < 1:
        raise ValueError(f"window_radius must be >= 1; got {window_radius!r}")
    if float(alpha) <= 0.0 or not math.isfinite(float(alpha)):
        raise ValueError(f"alpha must be finite and > 0; got {alpha!r}")
    if isinstance(reference_index, bool):
        raise ValueError(f"reference_index must be an int; got {reference_index!r}")
    ref_idx = int(reference_index)

    is_imp = isinstance(stack, ImagePlus)
    if is_imp:
        nT, nZ, nC, h, w = stack.planes.shape
        n_frames = nT * nZ
        if n_frames == 0 or h == 0 or w == 0:
            raise ValueError(f"ImagePlus stack must be non-empty; got shape {stack.planes.shape}")
        if ref_idx < 0 or ref_idx >= n_frames:
            raise ValueError(
                f"reference_index {ref_idx} out of range for {n_frames} slices"
            )
        is_rgb = stack.image_type == COLOR_RGB
        luma_frames: list[np.ndarray] = []
        for t in range(nT):
            for z in range(nZ):
                if is_rgb or nC == 1:
                    luma = _plane_to_luminance(stack.planes.plane(t, z, 0), is_rgb=is_rgb)
                else:
                    acc = _plane_to_luminance(stack.planes.plane(t, z, 0), is_rgb=False)
                    for c in range(1, nC):
                        acc = acc + _plane_to_luminance(stack.planes.plane(t, z, c), is_rgb=False)
                    luma = acc / float(nC)
                luma_frames.append(luma)
    else:
        arr = np.asarray(stack)
        if arr.ndim != 3:
            raise ValueError(f"stack must be a 3D `(T, H, W)` array; got shape {arr.shape}")
        n_frames, h, w = arr.shape
        if n_frames == 0 or h == 0 or w == 0:
            raise ValueError(f"stack must be non-empty; got shape {arr.shape}")
        if ref_idx < 0 or ref_idx >= n_frames:
            raise ValueError(
                f"reference_index {ref_idx} out of range for {n_frames} frames"
            )
        luma_frames = [arr[i].astype(np.float64, copy=False) for i in range(n_frames)]

    flows = np.zeros((n_frames, 2, h, w), dtype=np.float64)
    aligned_luma: list[np.ndarray | None] = [None] * n_frames
    aligned_luma[ref_idx] = luma_frames[ref_idx].copy()

    if mode == "reference":
        ref_frame = luma_frames[ref_idx]
        for idx in range(n_frames):
            if idx == ref_idx:
                continue
            flows[idx] = optical_flow_pyramid(
                ref_frame,
                luma_frames[idx],
                method=method,
                levels=levels,
                window_radius=window_radius,
                alpha=alpha,
            )
    else:
        for idx in range(ref_idx + 1, n_frames):
            prev_flow = flows[idx - 1]
            prev_aligned = aligned_luma[idx - 1]
            assert prev_aligned is not None
            prewarped = warp_flow_2d(luma_frames[idx], prev_flow, order=1, mode="edge")
            df = optical_flow_pyramid(
                prev_aligned,
                prewarped,
                method=method,
                levels=levels,
                window_radius=window_radius,
                alpha=alpha,
            )
            flows[idx] = _compose_pullback_flows(prev_flow, df)
            aligned_luma[idx] = warp_flow_2d(
                luma_frames[idx], flows[idx], order=1, mode="edge"
            )

        for idx in range(ref_idx - 1, -1, -1):
            next_flow = flows[idx + 1]
            next_aligned = aligned_luma[idx + 1]
            assert next_aligned is not None
            prewarped = warp_flow_2d(luma_frames[idx], next_flow, order=1, mode="edge")
            df = optical_flow_pyramid(
                next_aligned,
                prewarped,
                method=method,
                levels=levels,
                window_radius=window_radius,
                alpha=alpha,
            )
            flows[idx] = _compose_pullback_flows(next_flow, df)
            aligned_luma[idx] = warp_flow_2d(
                luma_frames[idx], flows[idx], order=1, mode="edge"
            )

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    if is_imp:
        out_arr = np.empty((nT, nZ, nC, h, w), dtype=np.dtype(stack.planes.dtype))
        frame_idx = 0
        for t in range(nT):
            for z in range(nZ):
                flow = flows[frame_idx]
                ys = yy + flow[0]
                xs = xx + flow[1]
                for c in range(nC):
                    plane = stack.planes.plane(t, z, c)
                    if frame_idx == ref_idx:
                        out_arr[t, z, c] = np.array(plane, copy=True)
                    else:
                        out_arr[t, z, c] = _warp_2d_array(
                            plane,
                            ys,
                            xs,
                            order=1,
                            mode="edge",
                            cval=0.0,
                            is_rgb=is_rgb,
                        )
                frame_idx += 1

        out_imp = ImagePlus(
            f"Aligned_{stack.title}" if stack.title else "Aligned",
            ArrayPlanes(out_arr),
            image_type=stack.image_type,
        )
        _clone_image_metadata(stack, out_imp)
        return out_imp, flows

    out_stack = np.empty_like(arr)
    for idx in range(n_frames):
        if idx == ref_idx:
            out_stack[idx] = np.array(arr[idx], copy=True)
        else:
            flow = flows[idx]
            out_stack[idx] = _warp_2d_array(
                arr[idx],
                yy + flow[0],
                xx + flow[1],
                order=1,
                mode="edge",
                cval=0.0,
                is_rgb=False,
            )
    return out_stack, flows
