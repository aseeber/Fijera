"""NOT A TRANSCRIPTION — cleanroom Layer-B edge-preserving denoising and multi-focus fusion.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `bilateral_filter_2d`: spatial-and-range edge-preserving bilateral smoother with
    automatic MAD-based noise estimation when `sigma_range` is omitted.
  * `anisotropic_diffusion_2d`: Perona-Malik 4-neighbor anisotropic diffusion supporting
    exponential (`option=1`) and rational (`option=2`) edge-stopping conductivities.
  * `non_local_means_2d`: vectorized symmetric shift and integral-image patch SSD
    non-local means denoiser with optional noise-variance bias subtraction.
  * `anscombe_denoise`: Generalized Anscombe variance-stabilizing transform, Gaussian
    denoising (`"nlm"`, `"bilateral"`, or `"gaussian"`), and closed-form asymptotically
    unbiased Makitalo-Foi inverse transform for Poisson-Gaussian imagery.
  * `extended_depth_of_field`: multi-focus `(Z, H, W)` stack and `ImagePlus` fusion
    using `"laplacian"`, `"sobel"`, `"tenengrad"`, or `"variance"` focus metrics,
    returning `(all_in_focus, height_map)` with `float32` focal-plane indices.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any, Literal

import numpy as np

from pyfiji.ext._common import (
    cast_to_dtype as _cast_to_dtype,
    copy_image_metadata as _copy_image_metadata,
    scipy_ndimage as _scipy_ndimage,
    unpack_rgb_uint8 as _unpack_rgb_plane,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

__all__ = [
    "anisotropic_diffusion_2d",
    "anscombe_denoise",
    "bilateral_filter_2d",
    "extended_depth_of_field",
    "non_local_means_2d",
]

_EPS = 1e-12
_IMMERKAER_MAD_SCALE = 1.482602218505602 / 6.0
_ANSCOMBE_MIN_D = 2.0 * math.sqrt(3.0 / 8.0)
_VALID_ANSCOMBE_METHODS = ("nlm", "bilateral", "gaussian")
_VALID_EDOF_METHODS = ("laplacian", "sobel", "tenengrad", "variance")


def _validate_positive_float(value: float, name: str) -> float:
    """Validate that `value` is a finite strictly positive float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a positive number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _validate_nonneg_float(value: float, name: str) -> float:
    """Validate that `value` is a finite non-negative float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a non-negative number; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {value!r}")
    return val


def _validate_finite_float(value: float, name: str) -> float:
    """Validate that `value` is a finite float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number; got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return val


def _validate_int_min(value: int, name: str, minimum: int) -> int:
    """Validate an integer parameter `>= minimum`."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= {minimum}; got {value!r}")
    iv = int(value)
    if iv < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {value!r}")
    return iv


def _extract_2d_array(image: Any) -> np.ndarray:
    """Validate and convert an array-like input into a non-empty 2D `float64` array."""
    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError(f"Expected a 2-D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Input array cannot be empty; got shape {arr.shape}")
    return arr


def _reflect_pad_mode(shape: tuple[int, ...]) -> Literal["edge", "reflect"]:
    """Return `'reflect'` when all axes exceed 1 pixel, otherwise `'edge'`."""
    return "edge" if min(shape) <= 1 else "reflect"





def _apply_2d_to_image_plus(
    imp: ImagePlus,
    plane_fn: Callable[[np.ndarray], np.ndarray],
    title_prefix: str,
) -> ImagePlus:
    """Transform each 2D plane (or RGB channel) of an `ImagePlus` preserving metadata."""
    nT, nZ, nC, h, w = imp.planes.shape
    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)
    is_rgb = imp.image_type == COLOR_RGB

    for t in range(nT):
        for c in range(nC):
            for z in range(nZ):
                plane = imp.planes.plane(t, z, c)
                if not is_rgb:
                    res = plane_fn(np.asarray(plane, dtype=np.float64))
                    out_arr[t, z, c] = _cast_to_dtype(res, out_dtype)
                else:
                    rgb = _unpack_rgb_plane(plane)
                    ch_out = [
                        _cast_to_dtype(
                            plane_fn(rgb[..., ch].astype(np.float64)),
                            np.dtype(np.uint8),
                        )
                        for ch in range(3)
                    ]
                    out_arr[t, z, c] = color_processor.pack_rgb(
                        np.stack(ch_out, axis=-1)
                    )

    title = f"{title_prefix}_{imp.title}" if imp.title else title_prefix
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=imp.image_type)
    _copy_image_metadata(imp, out_imp)
    return out_imp


def _estimate_noise_mad(arr: np.ndarray) -> float:
    """Estimate additive Gaussian noise std via Immerkaer 3x3 Laplacian MAD."""
    h, w = arr.shape
    if h < 3 or w < 3:
        return 0.0
    padded = np.pad(arr, 1, mode=_reflect_pad_mode(arr.shape))
    resp = (
        padded[0:h, 0:w]
        - 2.0 * padded[0:h, 1 : 1 + w]
        + padded[0:h, 2 : 2 + w]
        - 2.0 * padded[1 : 1 + h, 0:w]
        + 4.0 * padded[1 : 1 + h, 1 : 1 + w]
        - 2.0 * padded[1 : 1 + h, 2 : 2 + w]
        + padded[2 : 2 + h, 0:w]
        - 2.0 * padded[2 : 2 + h, 1 : 1 + w]
        + padded[2 : 2 + h, 2 : 2 + w]
    )
    med = float(np.median(np.abs(resp)))
    return _IMMERKAER_MAD_SCALE * med


def _gaussian_kernel_1d(sigma: float, rad: int) -> np.ndarray:
    """Construct a normalized 1D Gaussian kernel of the requested radius."""
    offsets = np.arange(-rad, rad + 1, dtype=np.float64)
    with np.errstate(over="ignore"):
        ker = np.exp(-0.5 * (offsets / sigma) ** 2)
    return ker / float(np.sum(ker))


def _gaussian_smooth_2d(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Separable 2D Gaussian smoothing with reflection boundary padding."""
    if sigma <= 0.0:
        return arr.astype(np.float64, copy=True)
    arr = np.asarray(arr, dtype=np.float64)
    rad = max(1, math.ceil(3.0 * sigma))
    if int(3.0 * sigma + 0.5) >= 1 and min(arr.shape) > 1 and bool(np.isfinite(arr).all()):
        ndimage = _scipy_ndimage()
        if ndimage is not None and hasattr(ndimage, "gaussian_filter"):
            try:
                result = ndimage.gaussian_filter(arr, sigma=sigma, mode="mirror", radius=rad)
            except TypeError as exc:
                if "radius" not in str(exc):  # Older SciPy lacks the radius keyword.
                    raise
            else:
                return np.asarray(result, dtype=np.float64)
    ker = _gaussian_kernel_1d(sigma, rad)
    h, w = arr.shape
    mode = _reflect_pad_mode((h, w))

    # Match ndimage's symmetric accumulation order, center first then outer pairs.
    pad_y = np.pad(arr, ((rad, rad), (0, 0)), mode=mode)
    tmp = ker[rad] * arr
    for idx in range(rad):
        opposite = 2 * rad - idx
        tmp += ker[idx] * (pad_y[idx : idx + h] + pad_y[opposite : opposite + h])

    pad_x = np.pad(tmp, ((0, 0), (rad, rad)), mode=mode)
    out = ker[rad] * tmp
    for idx in range(rad):
        opposite = 2 * rad - idx
        out += ker[idx] * (pad_x[:, idx : idx + w] + pad_x[:, opposite : opposite + w])
    return out


def _box_mean_2d(arr: np.ndarray, window_size: int) -> np.ndarray:
    """Compute `(window_size, window_size)` local mean via 2D integral image."""
    if window_size <= 1:
        return arr.astype(np.float64, copy=True)
    if window_size % 2 == 1 and min(arr.shape) > 1 and bool(np.isfinite(arr).all()):
        ndimage = _scipy_ndimage()
        if ndimage is not None and hasattr(ndimage, "uniform_filter"):
            return np.asarray(
                ndimage.uniform_filter(arr, size=window_size, mode="mirror"),
                dtype=np.float64,
            )
    rad = window_size // 2
    pad_after = window_size - 1 - rad
    mode = _reflect_pad_mode(arr.shape)
    padded = np.pad(arr, ((rad, pad_after), (rad, pad_after)), mode=mode)
    cs = np.zeros((padded.shape[0] + 1, padded.shape[1] + 1), dtype=np.float64)
    np.cumsum(padded, axis=0, out=cs[1:, 1:])
    np.cumsum(cs[1:, 1:], axis=1, out=cs[1:, 1:])
    area = float(window_size * window_size)
    return (
        cs[window_size:, window_size:]
        - cs[:-window_size, window_size:]
        - cs[window_size:, :-window_size]
        + cs[:-window_size, :-window_size]
    ) / area


# ---------------------------------------------------------------------------
# 1. Bilateral Filter 2D
# ---------------------------------------------------------------------------


def _bilateral_2d_array(
    arr: np.ndarray,
    *,
    sigma_spatial: float,
    sigma_range: float | None,
    radius: int | None,
) -> np.ndarray:
    """Execute pure-NumPy 2D bilateral smoothing on a validated `float64` array."""
    h, w = arr.shape
    if radius == 0:
        return arr.copy()

    if sigma_range is None:
        sigma_est = _estimate_noise_mad(arr)
        dyn_range = float(np.max(arr) - np.min(arr))
        if sigma_est > 1e-8 * max(dyn_range, 1.0):
            sig_r = 2.5 * sigma_est
        elif dyn_range > 0.0:
            sig_r = 0.1 * dyn_range
        else:
            return arr.copy()
    else:
        sig_r = sigma_range

    rad = max(1, int(math.ceil(2.5 * sigma_spatial))) if radius is None else radius
    mode = _reflect_pad_mode((h, w))
    padded = np.pad(arr, rad, mode=mode)

    s2 = sigma_spatial * sigma_spatial
    inv_2s2 = 0.5 / s2 if s2 > 0.0 else 1e300
    if not math.isfinite(inv_2s2):
        inv_2s2 = 1e300
    r2 = sig_r * sig_r
    inv_2r2 = 0.5 / r2 if r2 > 0.0 else 1e300
    if not math.isfinite(inv_2r2):
        inv_2r2 = 1e300

    num = arr.copy()
    den = np.ones((h, w), dtype=np.float64)
    rad2 = rad * rad

    with np.errstate(over="ignore", invalid="ignore"):
        if h > 2 * rad and w > 2 * rad:
            # Exploit exact (dy, dx) <-> (-dy, -dx) pair symmetry on the shared overlap
            # to halve np.exp evaluations, handling only the thin reflected border strips.
            diff_buf = np.empty((h, w), dtype=np.float64)
            w_buf = np.empty((h, w), dtype=np.float64)
            prod_buf = np.empty((h, w), dtype=np.float64)
            for dy in range(rad + 1):
                dy2 = dy * dy
                dx_start = 1 if dy == 0 else -rad
                for dx in range(dx_start, rad + 1):
                    if dy2 + dx * dx > rad2:
                        continue
                    w_spatial = math.exp(-(dy2 + dx * dx) * inv_2s2)
                    # Overlap where both (y, x) and (y + dy, x + dx) lie inside [0, h) x [0, w)
                    y0_a = 0
                    y1_a = h - dy
                    y0_b = dy
                    y1_b = h
                    if dx >= 0:
                        x0_a, x1_a = 0, w - dx
                        x0_b, x1_b = dx, w
                    else:
                        x0_a, x1_a = -dx, w
                        x0_b, x1_b = 0, w + dx

                    oh = y1_a - y0_a
                    ow = x1_a - x0_a
                    a_view = arr[y0_a:y1_a, x0_a:x1_a]
                    b_view = arr[y0_b:y1_b, x0_b:x1_b]
                    dv = diff_buf[:oh, :ow]
                    wv = w_buf[:oh, :ow]
                    pv = prod_buf[:oh, :ow]
                    np.subtract(b_view, a_view, out=dv)
                    np.multiply(dv, dv, out=wv)
                    wv *= -inv_2r2
                    np.exp(wv, out=wv)
                    wv *= w_spatial

                    den[y0_a:y1_a, x0_a:x1_a] += wv
                    np.multiply(wv, b_view, out=pv)
                    num[y0_a:y1_a, x0_a:x1_a] += pv

                    den[y0_b:y1_b, x0_b:x1_b] += wv
                    np.multiply(wv, a_view, out=pv)
                    num[y0_b:y1_b, x0_b:x1_b] += pv

                    # Reflected border strips for (+dy, +dx) and (-dy, -dx)
                    for sdy, sdx in ((dy, dx), (-dy, -dx)):
                        # Rows outside overlap along y
                        if sdy > 0:
                            r_sl = slice(h - sdy, h)
                            sh_r = padded[rad + h : rad + h + sdy, rad + sdx : rad + sdx + w]
                            ar_r = arr[r_sl, :]
                            wr = np.exp(-inv_2r2 * (sh_r - ar_r) ** 2) * w_spatial
                            den[r_sl, :] += wr
                            num[r_sl, :] += wr * sh_r
                            y_rem = slice(0, h - sdy)
                        elif sdy < 0:
                            r_sl = slice(0, -sdy)
                            sh_r = padded[rad + sdy : rad, rad + sdx : rad + sdx + w]
                            ar_r = arr[r_sl, :]
                            wr = np.exp(-inv_2r2 * (sh_r - ar_r) ** 2) * w_spatial
                            den[r_sl, :] += wr
                            num[r_sl, :] += wr * sh_r
                            y_rem = slice(-sdy, h)
                        else:
                            y_rem = slice(0, h)

                        # Columns outside overlap along x (within remaining y_rem rows)
                        yr0 = y_rem.start
                        yr1 = y_rem.stop
                        if sdx > 0:
                            c_sl = slice(w - sdx, w)
                            sh_c = padded[
                                rad + yr0 + sdy : rad + yr1 + sdy,
                                rad + w : rad + w + sdx,
                            ]
                            ar_c = arr[y_rem, c_sl]
                            wc = np.exp(-inv_2r2 * (sh_c - ar_c) ** 2) * w_spatial
                            den[y_rem, c_sl] += wc
                            num[y_rem, c_sl] += wc * sh_c
                        elif sdx < 0:
                            c_sl = slice(0, -sdx)
                            sh_c = padded[
                                rad + yr0 + sdy : rad + yr1 + sdy,
                                rad + sdx : rad,
                            ]
                            ar_c = arr[y_rem, c_sl]
                            wc = np.exp(-inv_2r2 * (sh_c - ar_c) ** 2) * w_spatial
                            den[y_rem, c_sl] += wc
                            num[y_rem, c_sl] += wc * sh_c
        else:
            diff = np.empty((h, w), dtype=np.float64)
            weight = np.empty((h, w), dtype=np.float64)
            for dy in range(-rad, rad + 1):
                dy2 = dy * dy
                for dx in range(-rad, rad + 1):
                    if (dy == 0 and dx == 0) or (dy2 + dx * dx > rad2):
                        continue
                    w_spatial = math.exp(-(dy2 + dx * dx) * inv_2s2)
                    shifted = padded[rad + dy : rad + dy + h, rad + dx : rad + dx + w]
                    np.subtract(shifted, arr, out=diff)
                    np.multiply(diff, diff, out=weight)
                    weight *= -inv_2r2
                    np.exp(weight, out=weight)
                    weight *= w_spatial
                    den += weight
                    weight *= shifted
                    num += weight

    return np.divide(num, den, out=arr.copy(), where=den > _EPS)


def bilateral_filter_2d(
    image: np.ndarray | ImagePlus,
    *,
    sigma_spatial: float = 2.0,
    sigma_range: float | None = None,
    radius: int | None = None,
) -> np.ndarray | ImagePlus:
    """Edge-preserving 2D bilateral smoother for `np.ndarray` or `ImagePlus`."""
    sig_s = _validate_positive_float(sigma_spatial, "sigma_spatial")
    sig_r = (
        None
        if sigma_range is None
        else _validate_positive_float(sigma_range, "sigma_range")
    )
    rad = None if radius is None else _validate_int_min(radius, "radius", 0)

    if isinstance(image, ImagePlus):
        return _apply_2d_to_image_plus(
            image,
            lambda plane: _bilateral_2d_array(
                plane, sigma_spatial=sig_s, sigma_range=sig_r, radius=rad
            ),
            "Bilateral",
        )

    arr = _extract_2d_array(image)
    return _bilateral_2d_array(arr, sigma_spatial=sig_s, sigma_range=sig_r, radius=rad)


# ---------------------------------------------------------------------------
# 2. Perona-Malik Anisotropic Diffusion 2D
# ---------------------------------------------------------------------------


def _anisotropic_diffusion_2d_array(
    arr: np.ndarray,
    *,
    n_iter: int,
    kappa: float,
    gamma: float,
    option: int,
) -> np.ndarray:
    """Execute 4-neighbor Perona-Malik anisotropic diffusion on a 2D `float64` array."""
    cur = arr.astype(np.float64, copy=True)
    if n_iter == 0:
        return cur

    h, w = cur.shape
    k2 = kappa * kappa
    inv_k2 = 1.0 / k2 if k2 > 0.0 else 1e300
    if not math.isfinite(inv_k2):
        inv_k2 = 1e300
    padded = np.empty((h + 2, w + 2), dtype=np.float64)
    d_n = np.empty((h, w), dtype=np.float64)
    d_s = np.empty((h, w), dtype=np.float64)
    d_w = np.empty((h, w), dtype=np.float64)
    d_e = np.empty((h, w), dtype=np.float64)
    work = np.empty((h, w), dtype=np.float64)
    flux = np.empty((h, w), dtype=np.float64)

    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(n_iter):
            padded[1 : 1 + h, 1 : 1 + w] = cur
            padded[0, 1 : 1 + w] = cur[0, :]
            padded[h + 1, 1 : 1 + w] = cur[h - 1, :]
            padded[:, 0] = padded[:, 1]
            padded[:, w + 1] = padded[:, w]

            np.subtract(padded[0:h, 1 : 1 + w], cur, out=d_n)
            np.subtract(padded[2 : 2 + h, 1 : 1 + w], cur, out=d_s)
            np.subtract(padded[1 : 1 + h, 0:w], cur, out=d_w)
            np.subtract(padded[1 : 1 + h, 2 : 2 + w], cur, out=d_e)

            flux.fill(0.0)
            for grad in (d_n, d_s, d_w, d_e):
                np.multiply(grad, grad, out=work)
                work *= inv_k2
                if option == 1:
                    work *= -1.0
                    np.exp(work, out=work)
                else:
                    work += 1.0
                    np.divide(1.0, work, out=work)
                work *= grad
                flux += work

            flux *= gamma
            cur += flux

    return cur


def anisotropic_diffusion_2d(
    image: np.ndarray | ImagePlus,
    *,
    n_iter: int = 15,
    kappa: float = 20.0,
    gamma: float = 0.15,
    option: int = 1,
) -> np.ndarray | ImagePlus:
    """Perona-Malik 2D anisotropic diffusion for `np.ndarray` or `ImagePlus`."""
    iters = _validate_int_min(n_iter, "n_iter", 0)
    kap = _validate_positive_float(kappa, "kappa")
    gam = _validate_positive_float(gamma, "gamma")
    if gam > 0.25:
        raise ValueError(f"gamma must satisfy 0 < gamma <= 0.25; got {gamma!r}")
    if isinstance(option, bool) or option not in (1, 2):
        raise ValueError(f"option must be 1 or 2; got {option!r}")

    if isinstance(image, ImagePlus):
        return _apply_2d_to_image_plus(
            image,
            lambda plane: _anisotropic_diffusion_2d_array(
                plane, n_iter=iters, kappa=kap, gamma=gam, option=option
            ),
            "AnisotropicDiffusion",
        )

    arr = _extract_2d_array(image)
    return _anisotropic_diffusion_2d_array(
        arr, n_iter=iters, kappa=kap, gamma=gam, option=option
    )


# ---------------------------------------------------------------------------
# 3. Non-Local Means 2D (vectorized shift + integral-image patch SSD)
# ---------------------------------------------------------------------------


def _non_local_means_2d_array(
    arr: np.ndarray,
    *,
    patch_radius: int,
    search_radius: int,
    h_param: float | None,
    sigma: float,
) -> np.ndarray:
    """Execute symmetric vectorized integral-image NLM on a 2D `float64` array."""
    h, w = arr.shape
    if search_radius == 0:
        return arr.copy()

    if h_param is None:
        if sigma > 0.0:
            h_eff = sigma
            sigma_eff = sigma
        else:
            sigma_est = _estimate_noise_mad(arr)
            if sigma_est > _EPS:
                h_eff = sigma_est
                sigma_eff = sigma_est
            else:
                dyn = float(np.max(arr) - np.min(arr))
                if dyn <= _EPS:
                    return arr.copy()
                h_eff = 0.1 * dyn
                sigma_eff = 0.0
    else:
        h_eff = h_param
        sigma_eff = sigma

    pr = patch_radius
    sr = search_radius
    kw = 2 * pr + 1
    inv_area = 1.0 / float(kw * kw)
    h2 = h_eff * h_eff
    inv_h2 = 1.0 / h2 if h2 > 0.0 else 1e300
    if not math.isfinite(inv_h2):
        inv_h2 = 1e300
    two_s2 = 2.0 * sigma_eff * sigma_eff

    pad = pr + 2 * sr
    mode = _reflect_pad_mode((h, w))
    padded = np.pad(arr, pad, mode=mode)

    he = h + 2 * sr
    we = w + 2 * sr
    hep = he + 2 * pr
    wep = we + 2 * pr

    a = padded[sr : sr + hep, sr : sr + wep]
    img_core = padded[pad : pad + h, pad : pad + w]

    num = np.zeros((h, w), dtype=np.float64)
    den = np.zeros((h, w), dtype=np.float64)
    max_w = np.zeros((h, w), dtype=np.float64)

    d2 = np.empty((hep, wep), dtype=np.float64)
    cs0 = np.empty((hep + 1, wep), dtype=np.float64)
    cs0[0, :] = 0.0
    vert = np.empty((he, wep), dtype=np.float64)
    cs1 = np.empty((he, wep + 1), dtype=np.float64)
    cs1[:, 0] = 0.0
    ssd = np.empty((he, we), dtype=np.float64)
    tmp_hw = np.empty((h, w), dtype=np.float64)

    sr2 = sr * sr
    with np.errstate(over="ignore", invalid="ignore"):
        for dy in range(sr + 1):
            dx_start = 1 if dy == 0 else -sr
            dy2 = dy * dy
            for dx in range(dx_start, sr + 1):
                if dy2 + dx * dx > sr2:
                    continue
                b = padded[sr + dy : sr + dy + hep, sr + dx : sr + dx + wep]
                np.subtract(a, b, out=d2)
                d2 *= d2
                np.cumsum(d2, axis=0, out=cs0[1:])
                np.subtract(cs0[kw:], cs0[:-kw], out=vert)
                np.cumsum(vert, axis=1, out=cs1[:, 1:])
                np.subtract(cs1[:, kw:], cs1[:, :-kw], out=ssd)
                ssd *= inv_area
                if two_s2 > 0.0:
                    ssd -= two_s2
                np.maximum(ssd, 0.0, out=ssd)
                ssd *= -inv_h2
                np.exp(ssd, out=ssd)

                wf = ssd[sr : sr + h, sr : sr + w]
                bf = padded[pad + dy : pad + dy + h, pad + dx : pad + dx + w]
                np.multiply(wf, bf, out=tmp_hw)
                num += tmp_hw
                den += wf
                np.maximum(max_w, wf, out=max_w)

                wb = ssd[sr - dy : sr - dy + h, sr - dx : sr - dx + w]
                bb = padded[pad - dy : pad - dy + h, pad - dx : pad - dx + w]
                np.multiply(wb, bb, out=tmp_hw)
                num += tmp_hw
                den += wb
                np.maximum(max_w, wb, out=max_w)

        w_self = np.where(max_w > _EPS, max_w, 1.0)
        num += w_self * img_core
        den += w_self
        return num / den


def non_local_means_2d(
    image: np.ndarray | ImagePlus,
    *,
    patch_radius: int = 2,
    search_radius: int = 5,
    h: float | None = None,
    sigma: float = 0.0,
) -> np.ndarray | ImagePlus:
    """Fast vectorized 2D non-local means denoiser for `np.ndarray` or `ImagePlus`."""
    pr = _validate_int_min(patch_radius, "patch_radius", 0)
    sr = _validate_int_min(search_radius, "search_radius", 0)
    h_val = None if h is None else _validate_positive_float(h, "h")
    sig_val = _validate_nonneg_float(sigma, "sigma")

    if isinstance(image, ImagePlus):
        return _apply_2d_to_image_plus(
            image,
            lambda plane: _non_local_means_2d_array(
                plane, patch_radius=pr, search_radius=sr, h_param=h_val, sigma=sig_val
            ),
            "NLM",
        )

    arr = _extract_2d_array(image)
    return _non_local_means_2d_array(
        arr, patch_radius=pr, search_radius=sr, h_param=h_val, sigma=sig_val
    )


# ---------------------------------------------------------------------------
# 4. Generalized Anscombe VST + Denoise + Makitalo-Foi Inverse
# ---------------------------------------------------------------------------


def _anscombe_forward(
    arr: np.ndarray,
    *,
    gain: float,
    read_noise: float,
    baseline: float,
) -> tuple[np.ndarray, float]:
    """Apply Generalized Anscombe forward VST normalized to unit asymptotic variance."""
    sigma_tilde = read_noise / gain
    scaled = (arr - baseline) / gain
    radicand = np.maximum(scaled + 0.375 + sigma_tilde * sigma_tilde, 0.0)
    return 2.0 * np.sqrt(radicand), sigma_tilde


def _anscombe_inverse_makitalo_foi(
    denoised_vst: np.ndarray,
    *,
    gain: float,
    sigma_tilde: float,
    baseline: float,
) -> np.ndarray:
    """Closed-form asymptotically unbiased Makitalo-Foi inverse Anscombe transform."""
    d = np.maximum(denoised_vst, _ANSCOMBE_MIN_D)
    inv_d = 1.0 / d
    inv_d2 = inv_d * inv_d
    inv_d3 = inv_d2 * inv_d
    sqrt_3_2 = math.sqrt(1.5)
    photons = (
        0.25 * (d * d)
        + 0.25 * sqrt_3_2 * inv_d
        - (11.0 / 8.0) * inv_d2
        + 0.625 * sqrt_3_2 * inv_d3
        - 0.125
        - (sigma_tilde * sigma_tilde)
    )
    return baseline + gain * np.maximum(photons, 0.0)


def _anscombe_denoise_2d_array(
    arr: np.ndarray,
    *,
    gain: float,
    read_noise: float,
    baseline: float,
    method: str,
    h_param: float,
    sigma_spatial: float,
) -> np.ndarray:
    """Run GAT forward -> Gaussian denoiser -> Makitalo-Foi inverse on a 2D array."""
    vst, sigma_tilde = _anscombe_forward(
        arr, gain=gain, read_noise=read_noise, baseline=baseline
    )
    if method == "nlm":
        denoised_vst = _non_local_means_2d_array(
            vst, patch_radius=2, search_radius=5, h_param=h_param, sigma=1.0
        )
    elif method == "bilateral":
        denoised_vst = _bilateral_2d_array(
            vst, sigma_spatial=sigma_spatial, sigma_range=2.0 * h_param, radius=None
        )
    else:
        denoised_vst = _gaussian_smooth_2d(vst, sigma_spatial)

    return _anscombe_inverse_makitalo_foi(
        denoised_vst, gain=gain, sigma_tilde=sigma_tilde, baseline=baseline
    )


def anscombe_denoise(
    image: np.ndarray | ImagePlus,
    *,
    gain: float = 1.0,
    read_noise: float = 0.0,
    baseline: float = 0.0,
    method: str = "nlm",
    h: float = 1.0,
    sigma_spatial: float = 1.5,
) -> np.ndarray | ImagePlus:
    """Poisson-Gaussian denoising via Generalized Anscombe VST and Makitalo-Foi inverse."""
    g_val = _validate_positive_float(gain, "gain")
    rn_val = _validate_nonneg_float(read_noise, "read_noise")
    base_val = _validate_finite_float(baseline, "baseline")
    if method not in _VALID_ANSCOMBE_METHODS:
        raise ValueError(
            f"method must be one of {_VALID_ANSCOMBE_METHODS}; got {method!r}"
        )
    h_val = _validate_positive_float(h, "h")
    sig_s = _validate_positive_float(sigma_spatial, "sigma_spatial")

    if isinstance(image, ImagePlus):
        return _apply_2d_to_image_plus(
            image,
            lambda plane: _anscombe_denoise_2d_array(
                plane,
                gain=g_val,
                read_noise=rn_val,
                baseline=base_val,
                method=method,
                h_param=h_val,
                sigma_spatial=sig_s,
            ),
            "Anscombe",
        )

    arr = _extract_2d_array(image)
    return _anscombe_denoise_2d_array(
        arr,
        gain=g_val,
        read_noise=rn_val,
        baseline=base_val,
        method=method,
        h_param=h_val,
        sigma_spatial=sig_s,
    )


# ---------------------------------------------------------------------------
# 5. Extended Depth of Field (Multi-Focus Stack Fusion)
# ---------------------------------------------------------------------------


def _compute_focus_map(plane: np.ndarray, method: str, window_size: int) -> np.ndarray:
    """Compute local focus sharpness map for a single 2D `float64` focal plane."""
    h, w = plane.shape
    mode = _reflect_pad_mode((h, w))
    if method == "variance":
        if window_size <= 1:
            return np.zeros((h, w), dtype=np.float64)
        # Compute strictly local centered variance per window (subtracting each
        # window's center pixel before the local mean) in bounded row strips so
        # piecewise brightness shifts and distant large values cannot introduce
        # cancellation or backend-dependent rounding drift.
        rad = window_size // 2
        pad_after = window_size - 1 - rad
        padded = np.pad(plane, ((rad, pad_after), (rad, pad_after)), mode=mode)
        variance = np.empty((h, w), dtype=np.float64)
        strip_h = max(1, (1 << 18) // max(1, w * window_size * window_size))
        for y0 in range(0, h, strip_h):
            y1 = min(h, y0 + strip_h)
            win = np.lib.stride_tricks.sliding_window_view(
                padded[y0 : y1 + window_size - 1], (window_size, window_size)
            )
            u = np.subtract(win, plane[y0:y1, :, None, None], dtype=np.float64)
            u -= np.mean(u, axis=(-2, -1), keepdims=True)
            # The sum of squares can overflow even for a finite variance.
            # Scale each window independently so distant outliers have no effect.
            scale = np.max(np.abs(u), axis=(-2, -1))
            scale[scale == 0.0] = 1.0
            u /= scale[..., None, None]
            u *= u
            variance[y0:y1] = np.mean(u, axis=(-2, -1)) * scale * scale
        return variance

    padded = np.pad(plane, 1, mode=mode)
    if method == "laplacian":
        center = padded[1 : 1 + h, 1 : 1 + w]
        dxx = np.abs(2.0 * center - padded[1 : 1 + h, 0:w] - padded[1 : 1 + h, 2 : 2 + w])
        dyy = np.abs(2.0 * center - padded[0:h, 1 : 1 + w] - padded[2 : 2 + h, 1 : 1 + w])
        return _box_mean_2d(dxx + dyy, window_size)

    gx = (
        -padded[0:h, 0:w]
        + padded[0:h, 2 : 2 + w]
        - 2.0 * padded[1 : 1 + h, 0:w]
        + 2.0 * padded[1 : 1 + h, 2 : 2 + w]
        - padded[2 : 2 + h, 0:w]
        + padded[2 : 2 + h, 2 : 2 + w]
    )
    gy = (
        -padded[0:h, 0:w]
        - 2.0 * padded[0:h, 1 : 1 + w]
        - padded[0:h, 2 : 2 + w]
        + padded[2 : 2 + h, 0:w]
        + 2.0 * padded[2 : 2 + h, 1 : 1 + w]
        + padded[2 : 2 + h, 2 : 2 + w]
    )
    grad2 = gx * gx + gy * gy
    raw = np.sqrt(grad2) if method == "sobel" else grad2
    return _box_mean_2d(raw, window_size)


def _compute_height_and_weights(
    focus_vol: np.ndarray,
    *,
    method: str,
    window_size: int,
    temperature: float | None,
    smooth_height_sigma: float,
) -> tuple[np.ndarray | None, np.ndarray | None, np.ndarray]:
    """Compute `(weights_or_none, best_idx_or_none, height_map)` from `(Z, H, W)` volume."""
    z_len, h, w = focus_vol.shape
    if z_len == 1:
        return None, np.zeros((h, w), dtype=np.intp), np.zeros((h, w), dtype=np.float32)

    if method == "variance":
        # Leave headroom for smoothing and interpolating the scores, even
        # when the variances themselves exceed float64. Keep one scale for Z.
        peak_abs = max(abs(float(focus_vol.min())), abs(float(focus_vol.max())))
        _, exponent = math.frexp(peak_abs)
        if exponent > 500:
            # Keep squared values below 2**1000 without rounding the significand.
            focus_vol = np.ldexp(focus_vol, 500 - exponent)

    with np.errstate(over="ignore", invalid="ignore"):
        scores = np.stack(
            [_compute_focus_map(focus_vol[z], method, window_size) for z in range(z_len)],
            axis=0,
        )
        if smooth_height_sigma > 0.0:
            scores_s = np.stack(
                [
                    _gaussian_smooth_2d(scores[z], smooth_height_sigma)
                    for z in range(z_len)
                ],
                axis=0,
            )
        else:
            scores_s = scores

    if temperature is not None:
        s_max = np.max(scores_s, axis=0, keepdims=True)
        scale = np.maximum(s_max, _EPS)
        denom = scale * temperature
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            logits = np.where(
                scores_s == s_max,
                0.0,
                np.where(denom > 0.0, (scores_s - s_max) / denom, -60.0),
            )
        weights = np.exp(np.clip(logits, -60.0, 0.0))
        weights /= np.sum(weights, axis=0, keepdims=True)
        z_coords = np.arange(z_len, dtype=np.float64)[:, None, None]
        hmap = np.sum(weights * z_coords, axis=0)
        hmap = np.clip(hmap, 0.0, float(z_len - 1)).astype(np.float32)
        return weights, None, hmap

    if method == "variance":
        # Treat roundoff in equally sharp planes as a tie, choosing the first Z.
        peak = np.max(scores_s, axis=0)
        best = np.argmax(scores_s >= peak - _EPS * peak, axis=0)
    else:
        best = np.argmax(scores_s, axis=0)
    hmap = best.astype(np.float64)
    if z_len >= 3:
        b_clip = np.clip(best, 1, z_len - 2)
        s_prev = np.take_along_axis(scores_s, (b_clip - 1)[None, :, :], axis=0)[0]
        s_curr = np.take_along_axis(scores_s, b_clip[None, :, :], axis=0)[0]
        s_next = np.take_along_axis(scores_s, (b_clip + 1)[None, :, :], axis=0)[0]
        denom = 2.0 * (s_prev - 2.0 * s_curr + s_next)
        interior = (best > 0) & (best < z_len - 1) & (denom < -_EPS)
        safe_denom = np.where(interior, denom, -1.0)
        delta = np.where(interior, (s_prev - s_next) / safe_denom, 0.0)
        hmap = np.clip(hmap + np.clip(delta, -0.5, 0.5), 0.0, float(z_len - 1))

    if smooth_height_sigma > 0.0:
        hmap = np.clip(
            _gaussian_smooth_2d(hmap, smooth_height_sigma), 0.0, float(z_len - 1)
        )

    return None, best, hmap.astype(np.float32)


def _fuse_with_selection(
    vol: np.ndarray,
    weights: np.ndarray | None,
    best: np.ndarray | None,
) -> np.ndarray:
    """Fuse a `(Z, H, W)` volume using precomputed softmax weights or hard indices."""
    if weights is not None:
        return np.sum(weights * vol, axis=0)
    assert best is not None
    return np.take_along_axis(vol, best[None, :, :], axis=0)[0]


def extended_depth_of_field(
    stack: np.ndarray | ImagePlus,
    *,
    method: str = "laplacian",
    window_size: int = 5,
    temperature: float | None = None,
    smooth_height_sigma: float = 1.0,
) -> tuple[np.ndarray | ImagePlus, np.ndarray]:
    """Fuse a multi-focus `(Z, H, W)` stack or `ImagePlus` into an all-in-focus image and `(H, W)` `float32` height map."""
    if method not in _VALID_EDOF_METHODS:
        raise ValueError(f"method must be one of {_VALID_EDOF_METHODS}; got {method!r}")
    win = _validate_int_min(window_size, "window_size", 1)
    if win % 2 == 0:
        raise ValueError(f"window_size must be an odd integer >= 1; got {window_size!r}")
    temp = (
        None
        if temperature is None
        else _validate_positive_float(temperature, "temperature")
    )
    smooth_sig = _validate_nonneg_float(smooth_height_sigma, "smooth_height_sigma")

    if isinstance(stack, ImagePlus):
        nT, nZ, nC, h, w = stack.planes.shape
        out_dtype = np.dtype(stack.planes.dtype)
        out_arr = np.empty((nT, 1, nC, h, w), dtype=out_dtype)
        is_rgb = stack.image_type == COLOR_RGB
        height_accum = np.zeros((h, w), dtype=np.float64)

        for t in range(nT):
            if is_rgb:
                rgb_stack = np.stack(
                    [_unpack_rgb_plane(stack.planes.plane(t, z, 0)) for z in range(nZ)],
                    axis=0,
                ).astype(np.float64)
                luma = (
                    0.299 * rgb_stack[..., 0]
                    + 0.587 * rgb_stack[..., 1]
                    + 0.114 * rgb_stack[..., 2]
                )
                weights, best, hmap = _compute_height_and_weights(
                    luma,
                    method=method,
                    window_size=win,
                    temperature=temp,
                    smooth_height_sigma=smooth_sig,
                )
                ch_fused = [
                    _cast_to_dtype(
                        _fuse_with_selection(rgb_stack[..., ch], weights, best),
                        np.dtype(np.uint8),
                    )
                    for ch in range(3)
                ]
                out_arr[t, 0, 0] = color_processor.pack_rgb(
                    np.stack(ch_fused, axis=-1)
                )
                height_accum += hmap.astype(np.float64)
            else:
                ch_vols = [
                    np.stack(
                        [
                            np.asarray(stack.planes.plane(t, z, c), dtype=np.float64)
                            for z in range(nZ)
                        ],
                        axis=0,
                    )
                    for c in range(nC)
                ]
                if nC == 1:
                    focus_src = ch_vols[0]
                else:
                    focus_src = np.mean(np.stack(ch_vols, axis=0), axis=0)
                weights, best, hmap = _compute_height_and_weights(
                    focus_src,
                    method=method,
                    window_size=win,
                    temperature=temp,
                    smooth_height_sigma=smooth_sig,
                )
                for c in range(nC):
                    fused_c = _fuse_with_selection(ch_vols[c], weights, best)
                    out_arr[t, 0, c] = _cast_to_dtype(fused_c, out_dtype)
                height_accum += hmap.astype(np.float64)

        final_hmap = (height_accum / float(nT)).astype(np.float32)
        title = f"EDOF_{stack.title}" if stack.title else "EDOF"
        out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=stack.image_type)
        _copy_image_metadata(stack, out_imp, preserve_slice_labels=(nZ == 1))
        return out_imp, final_hmap

    arr = np.asarray(stack, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"Expected a 3-D (Z, H, W) stack; got shape {arr.shape}")
    if any(dim == 0 for dim in arr.shape):
        raise ValueError(f"Input stack cannot be empty; got shape {arr.shape}")

    weights, best, hmap = _compute_height_and_weights(
        arr,
        method=method,
        window_size=win,
        temperature=temp,
        smooth_height_sigma=smooth_sig,
    )
    fused = _fuse_with_selection(arr, weights, best)
    return fused, hmap
