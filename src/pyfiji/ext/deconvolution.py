"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D/3D PSF, deconvolution, and shading correction.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `gaussian_psf`: 2D or 3D normalized Gaussian point-spread function.
  * `airy_psf`: 2D diffraction-limited Airy `(2 * J_1(v) / v)^2` or 3D axially defocused PSF
    using a pure-NumPy Bessel `J_0` / `J_1` implementation.
  * `convolve_fft`: 2D and 3D `reflect`, `edge`, and `wrap`-padded FFT convolution.
  * `deconvolve_rl`: 2D and 3D Richardson-Lucy iterative deconvolution with optional Total
    Variation regularization (`tv_weight > 0`) and residual damping (`damping > 0`),
    supporting both `np.ndarray` and `ImagePlus` (preserving calibration and metadata).
  * `deconvolve_wiener`: 2D and 3D FFT Wiener deconvolution for `np.ndarray` or `ImagePlus`.
  * `estimate_shading`: estimates `(flatfield, darkfield)` via 2D polynomial Vandermonde
    least-squares surface fitting or multi-frame median/percentile smoothing.
  * `shading_correction`: subtracts darkfield and divides by flatfield across 2D images,
    3D/multi-frame stacks, and `ImagePlus` volumes while preserving calibration.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from pyfiji.ext.optics import (
    OpticalQCResult,
    correct_z_attenuation,
    deconvolve_hyperstack,
    estimate_psf_from_beads,
)
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "OpticalQCResult",
    "airy_psf",
    "convolve_fft",
    "correct_z_attenuation",
    "deconvolve_hyperstack",
    "deconvolve_rl",
    "deconvolve_wiener",
    "estimate_psf_from_beads",
    "estimate_shading",
    "gaussian_psf",
    "shading_correction",
]

_VALID_BOUNDARIES = ("reflect", "edge", "wrap", "constant")
_EPS = 1e-12


def _validate_shape_2d_3d(shape: tuple[int, ...] | list[int]) -> tuple[int, ...]:
    """Validate a 2D or 3D positive integer shape."""
    if not isinstance(shape, (tuple, list)) or len(shape) not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D shape; got {shape!r}")
    dims = tuple(int(d) for d in shape)
    for d in dims:
        if d <= 0:
            raise ValueError(f"Shape dimensions must be > 0; got {shape!r}")
    return dims


def _next_fast_len(target: int) -> int:
    """Return the smallest 5-smooth integer >= `target` for fast FFT execution."""
    if target <= 1:
        return 1
    best = 1 << (target - 1).bit_length()
    p2 = 1
    while p2 < best:
        p3 = p2
        while p3 < best:
            p5 = p3
            while p5 < target:
                p5 *= 5
            if p5 < best:
                best = p5
            p3 *= 3
        p2 *= 2
    return best


def _bessel_j(order: int, x: np.ndarray | float) -> np.ndarray:
    """Evaluate Bessel function of the first kind `J_0(x)` or `J_1(x)` in pure NumPy."""
    if order not in (0, 1):
        raise ValueError(f"Only Bessel orders 0 and 1 are supported; got {order!r}")
    arr = np.asarray(x, dtype=np.float64)
    ax = np.abs(arr)
    out = np.empty_like(ax)

    small = ax <= 12.0
    if np.any(small):
        xs = ax[small]
        half_x2 = 0.25 * xs * xs
        term = np.ones_like(xs) if order == 0 else 0.5 * xs
        acc = term.copy()
        for k in range(1, 36):
            term = -term * half_x2 / float(k * (k + order))
            acc = acc + term
        out[small] = acc

    large = ~small
    if np.any(large):
        xl = ax[large]
        chi = xl - (0.25 + 0.5 * order) * math.pi
        inv8x = 1.0 / (8.0 * xl)
        nu4 = 4.0 * float(order * order)
        p = np.ones_like(xl)
        q = np.zeros_like(xl)
        c_p = 1.0
        for k in range(1, 9):
            m1 = 2 * k - 1
            c_q = c_p * (nu4 - float((2 * m1 - 1) ** 2)) / float(m1)
            q = q + ((-1) ** (k - 1)) * c_q * (inv8x ** m1)
            m2 = 2 * k
            c_p = c_q * (nu4 - float((2 * m2 - 1) ** 2)) / float(m2)
            p = p + ((-1) ** k) * c_p * (inv8x ** m2)
        out[large] = np.sqrt(2.0 / (math.pi * xl)) * (p * np.cos(chi) - q * np.sin(chi))

    if order == 1:
        return np.where(arr < 0.0, -out, out)
    return out


def gaussian_psf(
    shape: tuple[int, ...],
    sigma: float | tuple[float, ...] | list[float],
) -> np.ndarray:
    """Build a centered 2D or 3D `float64` Gaussian PSF normalized to sum `1.0`."""
    dims = _validate_shape_2d_3d(shape)
    if np.ndim(sigma) == 0:
        sigmas = tuple(float(sigma) for _ in dims)
    else:
        if len(sigma) != len(dims):  # type: ignore[arg-type]
            raise ValueError(
                f"sigma length {len(sigma)} does not match shape ndim {len(dims)}"  # type: ignore[arg-type]
            )
        sigmas = tuple(float(s) for s in sigma)  # type: ignore[union-attr]

    for s in sigmas:
        if not math.isfinite(s) or s < 0.0:
            raise ValueError(f"sigma values must be finite and >= 0; got {sigma!r}")

    psf = np.array(1.0, dtype=np.float64)
    for dim, s in zip(dims, sigmas, strict=False):
        center = 0.5 * float(dim - 1)
        coords = np.arange(dim, dtype=np.float64) - center
        if s == 0.0:
            axis_k = np.zeros(dim, dtype=np.float64)
            axis_k[dim // 2] = 1.0
        else:
            axis_k = np.exp(-0.5 * (coords / s) ** 2)
        total = float(np.sum(axis_k))
        axis_k = axis_k / total if total > 0.0 else np.full(dim, 1.0 / dim, dtype=np.float64)
        psf = np.multiply.outer(psf, axis_k)

    psf = np.asarray(psf, dtype=np.float64)
    total = float(np.sum(psf))
    if total > 0.0:
        psf /= total
    return psf


def airy_psf(
    shape: tuple[int, ...],
    *,
    wavelength_nm: float = 520.0,
    na: float = 1.4,
    pixel_size_nm: float = 65.0,
    z_step_nm: float | None = None,
    ri: float = 1.515,
) -> np.ndarray:
    """Build a diffraction-limited 2D Airy or 3D axially defocused PSF normalized to sum `1.0`."""
    dims = _validate_shape_2d_3d(shape)
    wl = float(wavelength_nm)
    num_ap = float(na)
    px = float(pixel_size_nm)
    n_med = float(ri)
    for val, name in ((wl, "wavelength_nm"), (num_ap, "na"), (px, "pixel_size_nm"), (n_med, "ri")):
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"{name} must be finite and > 0; got {val!r}")

    k0 = 2.0 * math.pi / wl
    if len(dims) == 2:
        h, w = dims
        yy = (np.arange(h, dtype=np.float64) - 0.5 * float(h - 1))[:, None] * px
        xx = (np.arange(w, dtype=np.float64) - 0.5 * float(w - 1))[None, :] * px
        r2d = np.hypot(yy, xx)
        v = k0 * num_ap * r2d
        with np.errstate(divide="ignore", invalid="ignore"):
            j1 = _bessel_j(1, v)
            psf = np.where(v == 0.0, 1.0, (2.0 * j1 / v) ** 2)
        total = float(np.sum(psf))
        return psf / total if total > 0.0 else psf

    d, h, w = dims
    dz_nm = float(px if z_step_nm is None else z_step_nm)
    if not math.isfinite(dz_nm) or dz_nm <= 0.0:
        raise ValueError(f"z_step_nm must be finite and > 0; got {z_step_nm!r}")

    yy = (np.arange(h, dtype=np.float64) - 0.5 * float(h - 1))[:, None] * px
    xx = (np.arange(w, dtype=np.float64) - 0.5 * float(w - 1))[None, :] * px
    r2d = np.hypot(yy, xx)
    u_r, inv_r = np.unique(r2d, return_inverse=True)

    zz = np.abs(np.arange(d, dtype=np.float64) - 0.5 * float(d - 1)) * dz_nm
    u_z, inv_z = np.unique(zz, return_inverse=True)

    nodes, weights = np.polynomial.legendre.leggauss(32)
    rho = 0.5 * (nodes + 1.0)
    w_q = 0.5 * weights * rho

    v_u = k0 * num_ap * u_r
    j0_mat = _bessel_j(0, v_u[:, None] * rho[None, :])

    sin_alpha = num_ap / n_med
    if sin_alpha <= 1.0:
        defocus_term = n_med * (1.0 - np.sqrt(np.maximum(0.0, 1.0 - (sin_alpha * rho) ** 2)))
    else:
        defocus_term = 0.5 * (num_ap * num_ap / n_med) * (rho ** 2)

    phase = k0 * u_z[:, None] * defocus_term[None, :]
    kern = w_q[None, :] * np.exp(-1j * phase)
    amp = 2.0 * (kern @ j0_mat.T)
    psf_u = amp.real * amp.real + amp.imag * amp.imag
    psf = psf_u[inv_z][:, inv_r].reshape(d, h, w)

    total = float(np.sum(psf))
    return psf / total if total > 0.0 else psf


def _validate_boundary(boundary: str) -> str:
    if boundary not in _VALID_BOUNDARIES:
        raise ValueError(
            f"boundary must be one of {_VALID_BOUNDARIES}; got {boundary!r}"
        )
    return boundary


def _prepare_fft_kernel(
    psf: np.ndarray,
    fft_shape: tuple[int, ...],
) -> np.ndarray:
    """Embed `psf` into `fft_shape` with its center `(K // 2)` shifted to index `0`."""
    ker = np.asarray(psf, dtype=np.float64)
    padded = np.zeros(fft_shape, dtype=np.float64)
    slices = tuple(slice(0, k) for k in ker.shape)
    padded[slices] = ker
    shifts = tuple(-(k // 2) for k in ker.shape)
    shifted = np.roll(padded, shift=shifts, axis=tuple(range(ker.ndim)))
    return np.fft.rfftn(shifted)


def _compute_pad_and_fft_shape(
    img_shape: tuple[int, ...],
    psf_shape: tuple[int, ...],
    boundary: str,
    *,
    extra_pad: int = 0,
) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """Compute `(pad_before, pad_after, fft_shape)` for linear/circular FFT ops."""
    if boundary == "wrap" and all(k <= n for n, k in zip(img_shape, psf_shape, strict=False)) and extra_pad == 0:
        zeros = tuple(0 for _ in img_shape)
        return zeros, zeros, img_shape

    pad_before: list[int] = []
    pad_after: list[int] = []
    fft_shape: list[int] = []
    for n, k in zip(img_shape, psf_shape, strict=False):
        p_min = max(k // 2, extra_pad)
        if boundary == "wrap":
            # Periodic wrap requires an integer multiple or >= n + 2*p_min
            target = max(n, k) + 2 * (k // 2)
            l_axis = _next_fast_len(target)
            pad_b = k // 2
            pad_a = l_axis - n - pad_b
        else:
            l_axis = _next_fast_len(n + 2 * p_min)
            pad_b = (l_axis - n) // 2
            pad_a = l_axis - n - pad_b
        pad_before.append(pad_b)
        pad_after.append(pad_a)
        fft_shape.append(l_axis)
    return tuple(pad_before), tuple(pad_after), tuple(fft_shape)


def _pad_array(
    arr: np.ndarray,
    pad_before: tuple[int, ...],
    pad_after: tuple[int, ...],
    boundary: str,
) -> np.ndarray:
    """Pad `arr` with `(pad_before, pad_after)` using `boundary`."""
    if all(b == 0 and a == 0 for b, a in zip(pad_before, pad_after, strict=False)):
        return arr
    pad_width = tuple((b, a) for b, a in zip(pad_before, pad_after, strict=False))
    if boundary == "constant":
        return np.pad(arr, pad_width, mode="constant", constant_values=0.0)
    return np.pad(arr, pad_width, mode=boundary)


def _convolve_with_fft(
    arr: np.ndarray,
    psf_fft: np.ndarray,
    pad_before: tuple[int, ...],
    pad_after: tuple[int, ...],
    img_shape: tuple[int, ...],
    fft_shape: tuple[int, ...],
    boundary: str,
) -> np.ndarray:
    """Execute FFT convolution with precomputed kernel spectrum and crop to `img_shape`."""
    padded = _pad_array(arr, pad_before, pad_after, boundary)
    if padded.shape != fft_shape:
        # Zero-pad remainder when wrap padding did not fill `fft_shape`
        extra = tuple((0, f - p) for f, p in zip(fft_shape, padded.shape, strict=False))
        padded = np.pad(padded, extra, mode="constant", constant_values=0.0)
    axes = tuple(range(len(fft_shape)))
    out_full = np.fft.irfftn(np.fft.rfftn(padded, axes=axes) * psf_fft, s=fft_shape, axes=axes)
    crop = tuple(slice(b, b + n) for b, n in zip(pad_before, img_shape, strict=False))
    return out_full[crop]


def _validate_image_and_psf(
    image: np.ndarray,
    psf: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate 2D/3D array shapes for convolution/deconvolution."""
    img = np.asarray(image, dtype=np.float64)
    ker = np.asarray(psf, dtype=np.float64)
    if img.ndim not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D image; got ndim={img.ndim}")
    if ker.ndim != img.ndim:
        raise ValueError(
            f"psf ndim ({ker.ndim}) must match image ndim ({img.ndim})"
        )
    if any(d == 0 for d in img.shape):
        raise ValueError(f"image cannot have zero-sized dimensions; got {img.shape}")
    if any(d == 0 for d in ker.shape):
        raise ValueError(f"psf cannot have zero-sized dimensions; got {ker.shape}")
    return img, ker


def convolve_fft(
    image: np.ndarray,
    psf: np.ndarray,
    *,
    boundary: str = "reflect",
) -> np.ndarray:
    """Convolve a 2D or 3D image with `psf` using padded FFT."""
    bmode = _validate_boundary(boundary)
    img, ker = _validate_image_and_psf(image, psf)

    if bmode == "wrap" and all(k <= n for n, k in zip(img.shape, ker.shape, strict=False)):
        axes = tuple(range(img.ndim))
        psf_fft = _prepare_fft_kernel(ker, img.shape)
        return np.fft.irfftn(np.fft.rfftn(img, axes=axes) * psf_fft, s=img.shape, axes=axes)

    pad_before = tuple(k // 2 for k in ker.shape)
    pad_after = tuple(k // 2 for k in ker.shape)
    fft_shape = tuple(_next_fast_len(n + b + a) for n, b, a in zip(img.shape, pad_before, pad_after, strict=False))
    padded = _pad_array(img, pad_before, pad_after, bmode)
    if padded.shape != fft_shape:
        extra = tuple((0, f - p) for f, p in zip(fft_shape, padded.shape, strict=False))
        padded = np.pad(padded, extra, mode="constant", constant_values=0.0)
    psf_fft = _prepare_fft_kernel(ker, fft_shape)
    axes = tuple(range(img.ndim))
    out_full = np.fft.irfftn(np.fft.rfftn(padded, axes=axes) * psf_fft, s=fft_shape, axes=axes)
    crop = tuple(slice(b, b + n) for b, n in zip(pad_before, img.shape, strict=False))
    return out_full[crop]


def _tv_divergence(u: np.ndarray, tv_eps: float = 1e-8) -> np.ndarray:
    """Compute normalized isotropic Total Variation divergence `div(grad(u) / |grad(u)|)`."""
    grads: list[np.ndarray] = []
    sq_norm = np.full(u.shape, tv_eps * tv_eps, dtype=np.float64)
    for axis in range(u.ndim):
        g = np.zeros_like(u)
        if u.shape[axis] > 1:
            dst = [slice(None)] * u.ndim
            src_hi = [slice(None)] * u.ndim
            src_lo = [slice(None)] * u.ndim
            dst[axis] = slice(0, -1)
            src_hi[axis] = slice(1, None)
            src_lo[axis] = slice(0, -1)
            diff = u[tuple(src_hi)] - u[tuple(src_lo)]
            g[tuple(dst)] = diff
            sq_norm = sq_norm + g * g
        grads.append(g)

    inv_norm = 1.0 / np.sqrt(sq_norm)
    div = np.zeros_like(u)
    for axis, g in enumerate(grads):
        if u.shape[axis] <= 1:
            continue
        normed = g * inv_norm
        dst = [slice(None)] * u.ndim
        prev = [slice(None)] * u.ndim
        dst[axis] = slice(1, None)
        prev[axis] = slice(0, -1)
        div += normed
        div[tuple(dst)] -= normed[tuple(prev)]
    return div


def _normalize_psf_positive(psf: np.ndarray) -> np.ndarray:
    """Ensure PSF is finite and sums to 1.0."""
    ker = np.asarray(psf, dtype=np.float64)
    if not np.all(np.isfinite(ker)):
        raise ValueError("psf contains non-finite values")
    total = float(np.sum(ker))
    if total <= 0.0:
        raise ValueError(f"psf sum must be > 0; got {total!r}")
    return ker / total


def _deconvolve_rl_array(
    image: np.ndarray,
    psf: np.ndarray,
    *,
    iterations: int,
    damping: float,
    tv_weight: float,
    clip_nonneg: bool,
    boundary: str,
) -> np.ndarray:
    """Run Richardson-Lucy deconvolution on a 2D or 3D `np.ndarray`."""
    bmode = _validate_boundary(boundary)
    img, ker = _validate_image_and_psf(image, psf)
    ker = _normalize_psf_positive(ker)

    n_iter = int(iterations)
    if n_iter < 0:
        raise ValueError(f"iterations must be >= 0; got {iterations!r}")
    damp = float(damping)
    if not math.isfinite(damp) or damp < 0.0:
        raise ValueError(f"damping must be finite and >= 0; got {damping!r}")
    tv = float(tv_weight)
    if not math.isfinite(tv) or tv < 0.0:
        raise ValueError(f"tv_weight must be finite and >= 0; got {tv_weight!r}")

    y = np.maximum(img, 0.0) if clip_nonneg else img.copy()
    if n_iter == 0 or float(np.max(np.abs(y))) == 0.0:
        return y

    if bmode == "wrap" and all(k <= n for n, k in zip(y.shape, ker.shape, strict=False)):
        pad_before = tuple(0 for _ in y.shape)
        pad_after = tuple(0 for _ in y.shape)
        fft_shape = y.shape
    else:
        pad_before = tuple(k // 2 for k in ker.shape)
        pad_after = tuple(k // 2 for k in ker.shape)
        fft_shape = tuple(
            _next_fast_len(n + b + a) for n, b, a in zip(y.shape, pad_before, pad_after, strict=False)
        )

    psf_fft = _prepare_fft_kernel(ker, fft_shape)
    psf_adj_fft = np.conj(psf_fft)

    if bmode == "constant":
        adj_ones = _convolve_with_fft(
            np.ones_like(y), psf_adj_fft, pad_before, pad_after, y.shape, fft_shape, bmode
        )
        adj_norm = np.maximum(adj_ones, _EPS)
    else:
        adj_norm = None

    est = np.full_like(y, max(float(np.mean(y)), _EPS))
    for _ in range(n_iter):
        reblurred = _convolve_with_fft(
            est, psf_fft, pad_before, pad_after, y.shape, fft_shape, bmode
        )
        reblurred_safe = np.maximum(reblurred, _EPS)
        ratio = y / reblurred_safe
        if damp > 0.0:
            u = np.minimum(((y - reblurred) / damp) ** 2, 1.0)
            damp_factor = u * (2.0 - u)
            ratio = 1.0 + damp_factor * (ratio - 1.0)

        correction = _convolve_with_fft(
            ratio, psf_adj_fft, pad_before, pad_after, y.shape, fft_shape, bmode
        )
        if adj_norm is not None:
            correction = correction / adj_norm

        if tv > 0.0:
            div_tv = _tv_divergence(est)
            tv_denom = np.maximum(1.0 - tv * div_tv, 0.1)
            est = (est / tv_denom) * correction
        else:
            est = est * correction

        if clip_nonneg:
            est = np.maximum(est, 0.0)

    return est


def _deconvolve_wiener_array(
    image: np.ndarray,
    psf: np.ndarray,
    *,
    balance: float,
    boundary: str,
) -> np.ndarray:
    """Run FFT Wiener deconvolution on a 2D or 3D `np.ndarray`."""
    bmode = _validate_boundary(boundary)
    img, ker = _validate_image_and_psf(image, psf)
    ker = _normalize_psf_positive(ker)

    bal = float(balance)
    if not math.isfinite(bal) or bal < 0.0:
        raise ValueError(f"balance must be finite and >= 0; got {balance!r}")

    if bmode == "wrap" and all(k <= n for n, k in zip(img.shape, ker.shape, strict=False)):
        fft_shape = img.shape
        axes = tuple(range(img.ndim))
        psf_fft = _prepare_fft_kernel(ker, fft_shape)
        img_fft = np.fft.rfftn(img, axes=axes)
        power = psf_fft.real * psf_fft.real + psf_fft.imag * psf_fft.imag
        denom = np.maximum(power + bal, _EPS)
        return np.fft.irfftn(img_fft * np.conj(psf_fft) / denom, s=fft_shape, axes=axes)

    pad_before, pad_after, fft_shape = _compute_pad_and_fft_shape(
        img.shape, ker.shape, bmode, extra_pad=16
    )
    padded = _pad_array(img, pad_before, pad_after, bmode)
    if padded.shape != fft_shape:
        extra = tuple((0, f - p) for f, p in zip(fft_shape, padded.shape, strict=False))
        padded = np.pad(padded, extra, mode="constant", constant_values=0.0)
    axes = tuple(range(img.ndim))
    psf_fft = _prepare_fft_kernel(ker, fft_shape)
    img_fft = np.fft.rfftn(padded, axes=axes)
    power = psf_fft.real * psf_fft.real + psf_fft.imag * psf_fft.imag
    denom = np.maximum(power + bal, _EPS)
    out_full = np.fft.irfftn(img_fft * np.conj(psf_fft) / denom, s=fft_shape, axes=axes)
    crop = tuple(slice(b, b + n) for b, n in zip(pad_before, img.shape, strict=False))
    return out_full[crop]


def _unpack_rgb_planes(arr: np.ndarray) -> np.ndarray:
    """Unpack `uint32` `0xFFRRGGBB` planes `(..., H, W)` into `(..., H, W, 3)` `uint8`."""
    u32 = np.asarray(arr, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.uint8)
    g = ((u32 >> 8) & 0xFF).astype(np.uint8)
    b = (u32 & 0xFF).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def _cast_to_dtype(arr: np.ndarray, dtype: np.dtype) -> np.ndarray:
    """Cast floating-point result cleanly to target `ImagePlus` dtype."""
    if np.issubdtype(dtype, np.integer):
        info = np.iinfo(dtype)
        return np.clip(np.rint(arr), info.min, info.max).astype(dtype)
    return arr.astype(dtype)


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


def _apply_to_image_plus(
    imp: ImagePlus,
    psf: np.ndarray,
    fn_array: Any,
    title_prefix: str,
) -> ImagePlus:
    """Apply a 2D or 3D array transform across all channels/frames/slices of an `ImagePlus`."""
    ker = np.asarray(psf, dtype=np.float64)
    if ker.ndim not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D psf for ImagePlus; got ndim={ker.ndim}")

    nT, nZ, nC, h, w = imp.planes.shape
    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)
    is_rgb = imp.image_type == COLOR_RGB

    for t in range(nT):
        for c in range(nC):
            if ker.ndim == 2:
                for z in range(nZ):
                    plane = imp.planes.plane(t, z, c)
                    if not is_rgb:
                        res = fn_array(plane, ker)
                        out_arr[t, z, c] = _cast_to_dtype(res, out_dtype)
                    else:
                        rgb = _unpack_rgb_planes(plane)
                        ch_out = [
                            _cast_to_dtype(fn_array(rgb[..., ch], ker), np.dtype(np.uint8))
                            for ch in range(3)
                        ]
                        out_arr[t, z, c] = color_processor.pack_rgb(np.stack(ch_out, axis=-1))
            else:
                vol = np.stack([imp.planes.plane(t, z, c) for z in range(nZ)], axis=0)
                if not is_rgb:
                    res = fn_array(vol, ker)
                    out_arr[t, :, c] = _cast_to_dtype(res, out_dtype)
                else:
                    rgb_vol = _unpack_rgb_planes(vol)
                    ch_out = [
                        _cast_to_dtype(fn_array(rgb_vol[..., ch], ker), np.dtype(np.uint8))
                        for ch in range(3)
                    ]
                    packed = np.stack(ch_out, axis=-1)
                    for z in range(nZ):
                        out_arr[t, z, c] = color_processor.pack_rgb(packed[z])

    title = f"{title_prefix}_{imp.title}" if imp.title else title_prefix
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=imp.image_type)
    _copy_image_metadata(imp, out_imp)
    return out_imp


def deconvolve_rl(
    image: np.ndarray | ImagePlus,
    psf: np.ndarray,
    *,
    iterations: int = 15,
    damping: float = 0.0,
    tv_weight: float = 0.0,
    clip_nonneg: bool = True,
    boundary: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Deconvolve a 2D/3D array or `ImagePlus` via Richardson-Lucy iteration."""
    if isinstance(image, ImagePlus):
        return _apply_to_image_plus(
            image,
            psf,
            lambda arr, ker: _deconvolve_rl_array(
                arr,
                ker,
                iterations=iterations,
                damping=damping,
                tv_weight=tv_weight,
                clip_nonneg=clip_nonneg,
                boundary=boundary,
            ),
            "Deconvolved_RL",
        )
    return _deconvolve_rl_array(
        image,
        psf,
        iterations=iterations,
        damping=damping,
        tv_weight=tv_weight,
        clip_nonneg=clip_nonneg,
        boundary=boundary,
    )


def deconvolve_wiener(
    image: np.ndarray | ImagePlus,
    psf: np.ndarray,
    *,
    balance: float = 0.01,
    boundary: str = "reflect",
) -> np.ndarray | ImagePlus:
    """Deconvolve a 2D/3D array or `ImagePlus` via FFT Wiener filtering."""
    if isinstance(image, ImagePlus):
        return _apply_to_image_plus(
            image,
            psf,
            lambda arr, ker: _deconvolve_wiener_array(
                arr,
                ker,
                balance=balance,
                boundary=boundary,
            ),
            "Deconvolved_Wiener",
        )
    return _deconvolve_wiener_array(
        image,
        psf,
        balance=balance,
        boundary=boundary,
    )


def _normalize_darkfield(
    darkfield: np.ndarray | float | int | None,
    spatial_shape: tuple[int, int],
) -> np.ndarray:
    """Convert scalar/2D `darkfield` into a `(H, W)` `float64` array."""
    h, w = spatial_shape
    if darkfield is None:
        return np.zeros((h, w), dtype=np.float64)
    if np.ndim(darkfield) == 0:
        val = float(darkfield)  # type: ignore[arg-type]
        if not math.isfinite(val):
            raise ValueError(f"darkfield must be finite; got {darkfield!r}")
        return np.full((h, w), val, dtype=np.float64)
    df = np.asarray(darkfield, dtype=np.float64)
    if df.shape != (h, w):
        raise ValueError(f"darkfield shape {df.shape} does not match {(h, w)}")
    return df


def _fit_2d_polynomial(surface: np.ndarray, order: int) -> np.ndarray:
    """Fit a 2D polynomial Vandermonde surface of total degree `order` by least squares."""
    h, w = surface.shape
    y_norm = np.linspace(-1.0, 1.0, h) if h > 1 else np.zeros(1, dtype=np.float64)
    x_norm = np.linspace(-1.0, 1.0, w) if w > 1 else np.zeros(1, dtype=np.float64)
    yy, xx = np.meshgrid(y_norm, x_norm, indexing="ij")
    yf = yy.ravel()
    xf = xx.ravel()

    cols = []
    for deg in range(order + 1):
        for i in range(deg + 1):
            j = deg - i
            cols.append((yf ** i) * (xf ** j))
    design = np.column_stack(cols)
    coeffs, _, _, _ = np.linalg.lstsq(design, surface.ravel(), rcond=None)
    return (design @ coeffs).reshape(h, w)


def _smooth_2d_gaussian_reflect(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Smooth a 2D array with an isotropic reflect-padded Gaussian kernel."""
    if sigma <= 0.0:
        return arr.copy()
    radius = max(1, int(math.ceil(3.0 * sigma)))
    k_size = 2 * radius + 1
    k_y = min(k_size, max(3, arr.shape[0] | 1))
    k_x = min(k_size, max(3, arr.shape[1] | 1))
    psf = gaussian_psf((k_y, k_x), sigma)
    return convolve_fft(arr, psf, boundary="reflect")


def estimate_shading(
    stack_or_image: np.ndarray | ImagePlus,
    *,
    poly_order: int | None = 2,
    darkfield: np.ndarray | float | int | None = None,
    percentile: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Estimate `(flatfield, darkfield)` from a 2D image, 3D stack, or `ImagePlus`.

    `flatfield` is normalized so its spatial mean is `1.0`.
    """
    if isinstance(stack_or_image, ImagePlus):
        nT, nZ, nC, h, w = stack_or_image.planes.shape
        frames_list: list[np.ndarray] = []
        is_rgb = stack_or_image.image_type == COLOR_RGB
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    plane = stack_or_image.planes.plane(t, z, c)
                    if is_rgb:
                        rgb = _unpack_rgb_planes(plane).astype(np.float64)
                        frames_list.append(
                            0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
                        )
                    else:
                        frames_list.append(np.asarray(plane, dtype=np.float64))
        arr = np.stack(frames_list, axis=0)
    else:
        arr = np.asarray(stack_or_image, dtype=np.float64)

    if arr.ndim == 2:
        h, w = arr.shape
        frames = arr[np.newaxis, :, :]
    elif arr.ndim == 3:
        _, h, w = arr.shape
        frames = arr
    else:
        raise ValueError(
            f"Expected 2-D image or 3-D stack; got shape {arr.shape}"
        )

    if h == 0 or w == 0 or frames.shape[0] == 0:
        raise ValueError(f"Input cannot be empty; got shape {arr.shape}")

    df = _normalize_darkfield(darkfield, (h, w))
    corrected = frames - df[np.newaxis, :, :]

    if percentile is not None:
        pct = float(percentile)
        if not math.isfinite(pct) or pct < 0.0 or pct > 100.0:
            raise ValueError(f"percentile must be in [0, 100]; got {percentile!r}")
        ref = np.percentile(corrected, pct, axis=0)
        sigma = min(16.0, max(1.5, min(h, w) / 16.0))
        surface = _smooth_2d_gaussian_reflect(ref, sigma)
    else:
        ref = corrected[0] if corrected.shape[0] == 1 else np.median(corrected, axis=0)
        if poly_order is None or int(poly_order) == 0:
            sigma = min(16.0, max(1.5, min(h, w) / 16.0))
            surface = _smooth_2d_gaussian_reflect(ref, sigma)
        else:
            order = int(poly_order)
            if order < 1:
                raise ValueError(f"poly_order must be >= 1 (or 0/None); got {poly_order!r}")
            surface = _fit_2d_polynomial(ref, order)

    max_val = float(np.max(surface))
    if not math.isfinite(max_val) or max_val <= 0.0:
        return np.ones((h, w), dtype=np.float64), df

    floor = max(1e-6 * max_val, _EPS)
    surface = np.maximum(surface, floor)
    mean_val = float(np.mean(surface))
    flatfield = surface / mean_val
    return flatfield, df


def _apply_shading_array(
    arr: np.ndarray,
    flatfield: np.ndarray,
    darkfield: np.ndarray,
    *,
    preserve_mean: bool,
) -> np.ndarray:
    """Apply `(arr - darkfield) / flatfield` across a 2D image or `(N, H, W)` stack."""
    ff = np.asarray(flatfield, dtype=np.float64)
    df = np.asarray(darkfield, dtype=np.float64)
    ff_safe = np.where(np.abs(ff) > _EPS, ff, 1.0)

    if arr.ndim == 2:
        sub = arr - df
        corr = sub / ff_safe
    elif arr.ndim == 3:
        sub = arr - df[np.newaxis, :, :]
        corr = sub / ff_safe[np.newaxis, :, :]
    else:
        raise ValueError(f"Expected 2-D or 3-D array; got shape {arr.shape}")

    if preserve_mean:
        orig_mean = float(np.mean(sub))
        corr_mean = float(np.mean(corr))
        if abs(corr_mean) > _EPS:
            corr = corr * (orig_mean / corr_mean)
    return corr


def shading_correction(
    image: np.ndarray | ImagePlus,
    *,
    flatfield: np.ndarray | None = None,
    darkfield: np.ndarray | float | int | None = None,
    poly_order: int | None = 2,
    preserve_mean: bool = True,
) -> np.ndarray | ImagePlus:
    """Correct uneven illumination by darkfield subtraction and flatfield division."""
    if isinstance(image, ImagePlus):
        nT, nZ, nC, h, w = image.planes.shape
        out_dtype = np.dtype(image.planes.dtype)
        out_arr = np.empty((nT, nZ, nC, h, w), dtype=out_dtype)
        is_rgb = image.image_type == COLOR_RGB

        if flatfield is not None:
            ff_supplied = np.asarray(flatfield, dtype=np.float64)
            if ff_supplied.shape != (h, w):
                raise ValueError(f"flatfield shape {ff_supplied.shape} does not match {(h, w)}")
        else:
            ff_supplied = None
        df_supplied = _normalize_darkfield(darkfield, (h, w))

        for c in range(nC):
            if not is_rgb:
                vol = np.stack(
                    [np.asarray(image.planes.plane(t, z, c), dtype=np.float64)
                     for t in range(nT) for z in range(nZ)],
                    axis=0,
                )
                if ff_supplied is None:
                    ff_c, df_c = estimate_shading(vol, poly_order=poly_order, darkfield=darkfield)
                else:
                    ff_c, df_c = ff_supplied, df_supplied
                corr_vol = _apply_shading_array(
                    vol, ff_c, df_c, preserve_mean=preserve_mean
                )
                idx = 0
                for t in range(nT):
                    for z in range(nZ):
                        out_arr[t, z, c] = _cast_to_dtype(corr_vol[idx], out_dtype)
                        idx += 1
            else:
                rgb_stack = np.stack(
                    [_unpack_rgb_planes(image.planes.plane(t, z, c)).astype(np.float64)
                     for t in range(nT) for z in range(nZ)],
                    axis=0,
                )
                corr_rgb = np.empty_like(rgb_stack, dtype=np.uint8)
                for ch in range(3):
                    ch_vol = rgb_stack[..., ch]
                    if ff_supplied is None:
                        ff_c, df_c = estimate_shading(
                            ch_vol, poly_order=poly_order, darkfield=darkfield
                        )
                    else:
                        ff_c, df_c = ff_supplied, df_supplied
                    corr_ch = _apply_shading_array(
                        ch_vol, ff_c, df_c, preserve_mean=preserve_mean
                    )
                    corr_rgb[..., ch] = _cast_to_dtype(corr_ch, np.dtype(np.uint8))
                idx = 0
                for t in range(nT):
                    for z in range(nZ):
                        out_arr[t, z, c] = color_processor.pack_rgb(corr_rgb[idx])
                        idx += 1

        title = f"ShadingCorrected_{image.title}" if image.title else "ShadingCorrected"
        out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=image.image_type)
        _copy_image_metadata(image, out_imp)
        return out_imp

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        h, w = arr.shape
    elif arr.ndim == 3:
        _, h, w = arr.shape
    else:
        raise ValueError(f"Expected 2-D or 3-D array; got shape {arr.shape}")

    if flatfield is None:
        ff, df = estimate_shading(arr, poly_order=poly_order, darkfield=darkfield)
    else:
        ff = np.asarray(flatfield, dtype=np.float64)
        if ff.shape != (h, w):
            raise ValueError(f"flatfield shape {ff.shape} does not match {(h, w)}")
        df = _normalize_darkfield(darkfield, (h, w))

    return _apply_shading_array(arr, ff, df, preserve_mean=preserve_mean)

