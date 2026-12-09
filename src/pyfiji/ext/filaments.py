"""NOT A TRANSCRIPTION — cleanroom Layer-B vesselness/ridge enhancement, skeleton graph analysis, and filament tracing.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `hessian_eigenvalues_2d`: 2D separable Gaussian second derivatives (scaled by `sigma^2`)
    and exact closed-form 2x2 symmetric eigenvalues sorted by `|l1| <= |l2|`.
  * `hessian_eigenvalues_3d`: 3D separable Gaussian second derivatives and exact vectorized
    trigonometric 3x3 symmetric eigenvalues sorted by `|l1| <= |l2| <= |l3|`.
  * `frangi_vesselness`: multi-scale 2D and 3D Frangi vesselness filter over `sigmas`,
    supporting `np.ndarray` and `ImagePlus` (preserving calibration and metadata).
  * `tubeness_filter`: Fiji Tubeness response in 2D and 3D, supporting `np.ndarray` and
    `ImagePlus`.
  * `skeletonize_2d`: pure-NumPy vectorized Zhang-Suen thinning with connectivity-preserving
    staircase corner cleanup returning a 1-pixel-thin 8-connected boolean skeleton.
  * `SkeletonBranch`, `SkeletonGraph`, `analyze_skeleton`, `skeleton_to_results_table`:
    8-connected skeleton topology, branch tracing, geodesic/Euclidean lengths, tortuosity,
    isolated loop detection, and ImageJ `ResultsTable` export.
  * `trace_filament`: pure-Python `heapq` 8-connected Dijkstra shortest-path tracer over a
    ridge/intensity cost map.
"""
from __future__ import annotations

import heapq
import itertools
import math
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "SkeletonBranch",
    "SkeletonGraph",
    "analyze_skeleton",
    "frangi_vesselness",
    "hessian_eigenvalues_2d",
    "hessian_eigenvalues_3d",
    "skeleton_to_results_table",
    "skeletonize_2d",
    "trace_filament",
    "tubeness_filter",
]

_EPS = 1e-12
_SQRT2 = math.sqrt(2.0)
_NBR8_OFFSETS: tuple[tuple[int, int], ...] = (
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, -1),
    (0, 1),
    (1, -1),
    (1, 0),
    (1, 1),
)


@dataclass
class SkeletonBranch:
    """Single branch segment between two skeleton nodes (or a closed loop)."""

    start: tuple[int, int]
    end: tuple[int, int]
    path: list[tuple[int, int]]
    geodesic_length: float
    euclidean_length: float
    tortuosity: float
    is_loop: bool = False


@dataclass
class SkeletonGraph:
    """Topological and geometric summary of a 2D 8-connected skeleton."""

    branches: list[SkeletonBranch]
    n_branches: int
    n_endpoints: int
    n_junctions: int
    n_trees: int
    total_length: float
    endpoints: list[tuple[int, int]]
    junctions: list[tuple[int, int]]


def _validate_positive_sigma(sigma: float, name: str = "sigma") -> float:
    """Validate that `sigma` is a finite strictly positive float."""
    val = float(sigma)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {sigma!r}")
    return val


def _normalize_sigmas(sigmas: float | Sequence[float]) -> tuple[float, ...]:
    """Validate `sigmas` scalar or non-empty sequence into a tuple of positive floats."""
    if isinstance(sigmas, (int, float, np.number)):
        return (_validate_positive_sigma(float(sigmas), "sigmas"),)
    seq = tuple(_validate_positive_sigma(float(s), "sigmas") for s in sigmas)
    if not seq:
        raise ValueError("sigmas must be non-empty")
    return seq


def _gaussian_kernels_1d(
    sigma: float,
    truncate: float = 5.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build 1D Gaussian smoothing `g0`, first-derivative `g1`, and second-derivative `g2` kernels.

    Kernels are designed for correlation (`sum_k f[i + k] * w[k]`):
      * `sum(g0) == 1`
      * `g1` is antisymmetric with `sum(x * g1) == 1` so `f(x)=x` yields `+1`
      * `g2` has zero sum (`sum(g2) == 0`) and `sum(0.5 * x^2 * g2) == 1` so constants yield `0`
        and quadratics yield exact second derivatives across all `sigma`.
    """
    radius = max(1, int(math.ceil(truncate * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    s2 = sigma * sigma
    g0 = np.exp(-0.5 * (x * x) / s2)
    g0 /= float(np.sum(g0))
    # For correlation sum_k f[i + k] * g1[k], +k/s^2 * g0 produces +df/dx.
    g1 = (x / s2) * g0
    d1 = float(np.sum(x * g1))
    if d1 > 0.0:
        g1 /= d1
    g2 = ((x * x - s2) / (s2 * s2)) * g0
    # Remove truncation residual DC offset so constant backgrounds give exact 0.
    g2 = g2 - float(np.sum(g2)) * g0
    d2 = float(np.sum(0.5 * x * x * g2))
    if d2 > 0.0:
        g2 /= d2
    return g0, g1, g2


def _convolve_1d_axis(
    arr: np.ndarray,
    kernel: np.ndarray,
    axis: int,
) -> np.ndarray:
    """Apply 1D correlation kernel along `axis` with reflect (or edge for size 1) padding."""
    k = np.asarray(kernel, dtype=np.float64)
    radius = (k.size - 1) // 2
    if radius == 0:
        return arr * float(k[0])

    pad_widths = [(0, 0)] * arr.ndim
    pad_widths[axis] = (radius, radius)
    mode = "edge" if arr.shape[axis] <= 1 else "reflect"
    padded = np.pad(arr, pad_widths, mode=mode)

    dim_len = arr.shape[axis]
    out = np.zeros_like(arr, dtype=np.float64)
    sl = [slice(None)] * arr.ndim
    for offset in range(k.size):
        weight = float(k[offset])
        if weight == 0.0:
            continue
        sl[axis] = slice(offset, offset + dim_len)
        out += weight * padded[tuple(sl)]
    return out


def _hessian_2d_components(
    image: np.ndarray,
    sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute scale-normalized (`sigma^2`) 2D Hessian components `(Hyy, Hyx, Hxx)`."""
    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError(f"Expected 2-D image; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Image cannot be empty; got shape {arr.shape}")
    s = _validate_positive_sigma(sigma)

    g0, g1, g2 = _gaussian_kernels_1d(s)
    s2 = s * s

    # Hyy = sigma^2 * d^2/dy^2 (G * I)
    hyy = _convolve_1d_axis(_convolve_1d_axis(arr, g0, axis=1), g2, axis=0) * s2
    # Hxx = sigma^2 * d^2/dx^2 (G * I)
    hxx = _convolve_1d_axis(_convolve_1d_axis(arr, g2, axis=1), g0, axis=0) * s2
    # Hyx = sigma^2 * d^2/(dy dx) (G * I)
    hyx = _convolve_1d_axis(_convolve_1d_axis(arr, g1, axis=1), g1, axis=0) * s2
    return hyy, hyx, hxx


def _eigvals_2x2_sym(
    hyy: np.ndarray,
    hyx: np.ndarray,
    hxx: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Solve exact closed-form 2x2 symmetric eigenvalues sorted by `|l1| <= |l2|`."""
    trace = hyy + hxx
    diff = hyy - hxx
    disc = np.sqrt(diff * diff + 4.0 * hyx * hyx)
    mu1 = 0.5 * (trace + disc)
    mu2 = 0.5 * (trace - disc)
    swap = np.abs(mu1) > np.abs(mu2)
    l1 = np.where(swap, mu2, mu1)
    l2 = np.where(swap, mu1, mu2)
    return l1, l2


def hessian_eigenvalues_2d(
    image: np.ndarray,
    sigma: float = 1.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute 2D Gaussian-smoothed Hessian eigenvalues `(l1, l2)` sorted by `|l1| <= |l2|`.

    Second partial derivatives (`Hyy, Hyx, Hxx`) are scaled by `sigma^2`.
    """
    hyy, hyx, hxx = _hessian_2d_components(image, sigma)
    return _eigvals_2x2_sym(hyy, hyx, hxx)


def _hessian_3d_components(
    volume: np.ndarray,
    sigma: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute scale-normalized (`sigma^2`) 3D Hessian `(Hzz, Hyy, Hxx, Hzy, Hzx, Hyx)`."""
    arr = np.asarray(volume, dtype=np.float64)
    if arr.ndim != 3:
        raise ValueError(f"Expected 3-D volume; got shape {arr.shape}")
    if 0 in arr.shape:
        raise ValueError(f"Volume cannot be empty; got shape {arr.shape}")
    s = _validate_positive_sigma(sigma)

    g0, g1, g2 = _gaussian_kernels_1d(s)
    s2 = s * s

    # Smooth along X once with g0 for components that do not differentiate X, and with g1/g2 otherwise.
    sm_x = _convolve_1d_axis(arr, g0, axis=2)
    d1_x = _convolve_1d_axis(arr, g1, axis=2)
    d2_x = _convolve_1d_axis(arr, g2, axis=2)

    hzz = _convolve_1d_axis(_convolve_1d_axis(sm_x, g0, axis=1), g2, axis=0) * s2
    hyy = _convolve_1d_axis(_convolve_1d_axis(sm_x, g2, axis=1), g0, axis=0) * s2
    hxx = _convolve_1d_axis(_convolve_1d_axis(d2_x, g0, axis=1), g0, axis=0) * s2

    hzy = _convolve_1d_axis(_convolve_1d_axis(sm_x, g1, axis=1), g1, axis=0) * s2
    hzx = _convolve_1d_axis(_convolve_1d_axis(d1_x, g0, axis=1), g1, axis=0) * s2
    hyx = _convolve_1d_axis(_convolve_1d_axis(d1_x, g1, axis=1), g0, axis=0) * s2

    return hzz, hyy, hxx, hzy, hzx, hyx


def _eigvals_3x3_sym(
    a00: np.ndarray,
    a11: np.ndarray,
    a22: np.ndarray,
    a01: np.ndarray,
    a02: np.ndarray,
    a12: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized exact trigonometric 3x3 symmetric eigensolver sorted by `|l1| <= |l2| <= |l3|`."""
    p1 = a01 * a01 + a02 * a02 + a12 * a12
    diag_scale = a00 * a00 + a11 * a11 + a22 * a22
    is_diag = p1 <= 1e-30 * np.maximum(diag_scale, 1.0)

    q = (a00 + a11 + a22) / 3.0
    b00 = a00 - q
    b11 = a11 - q
    b22 = a22 - q
    p2 = b00 * b00 + b11 * b11 + b22 * b22 + 2.0 * p1
    p = np.sqrt(np.maximum(p2 / 6.0, 0.0))

    p_safe = np.where(p > 0.0, p, 1.0)
    inv_p = 1.0 / p_safe
    c00 = b00 * inv_p
    c11 = b11 * inv_p
    c22 = b22 * inv_p
    c01 = a01 * inv_p
    c02 = a02 * inv_p
    c12 = a12 * inv_p

    det_b = (
        c00 * (c11 * c22 - c12 * c12)
        - c01 * (c01 * c22 - c12 * c02)
        + c02 * (c01 * c12 - c11 * c02)
    )
    r = np.clip(0.5 * det_b, -1.0, 1.0)
    phi = np.arccos(r) / 3.0

    eig1 = q + 2.0 * p * np.cos(phi)
    eig3 = q + 2.0 * p * np.cos(phi + (2.0 * math.pi / 3.0))
    eig2 = 3.0 * q - eig1 - eig3

    # Exact diagonal fallback avoids trigonometric rounding on diagonal matrices.
    e0 = np.where(is_diag, a00, eig1)
    e1 = np.where(is_diag, a11, eig2)
    e2 = np.where(is_diag, a22, eig3)

    # 3-element sorting network by absolute magnitude: (0,1), (1,2), (0,1).
    s01 = np.abs(e0) > np.abs(e1)
    e0, e1 = np.where(s01, e1, e0), np.where(s01, e0, e1)
    s12 = np.abs(e1) > np.abs(e2)
    e1, e2 = np.where(s12, e2, e1), np.where(s12, e1, e2)
    s01_2 = np.abs(e0) > np.abs(e1)
    e0, e1 = np.where(s01_2, e1, e0), np.where(s01_2, e0, e1)

    return e0, e1, e2


def hessian_eigenvalues_3d(
    volume: np.ndarray,
    sigma: float = 1.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute 3D Gaussian-smoothed Hessian eigenvalues `(l1, l2, l3)` sorted by `|l1| <= |l2| <= |l3|`.

    Second partial derivatives (`Hzz, Hyy, Hxx, Hzy, Hzx, Hyx`) are scaled by `sigma^2`.
    """
    hzz, hyy, hxx, hzy, hzx, hyx = _hessian_3d_components(volume, sigma)
    return _eigvals_3x3_sym(hzz, hyy, hxx, hzy, hzx, hyx)


def _frangi_2d_array(
    arr: np.ndarray,
    *,
    sigmas: tuple[float, ...],
    beta: float,
    gamma: float | None,
    black_ridges: bool,
) -> np.ndarray:
    """Compute multi-scale 2D Frangi vesselness response on a 2D `float64` array."""
    out = np.zeros(arr.shape, dtype=np.float64)
    two_beta2 = 2.0 * beta * beta

    for s in sigmas:
        l1, l2 = hessian_eigenvalues_2d(arr, sigma=s)
        valid = (l2 > 0.0) if black_ridges else (l2 < 0.0)
        if not np.any(valid):
            continue
        fro2 = l1 * l1 + l2 * l2
        fro = np.sqrt(fro2)
        c = (0.5 * float(np.max(fro))) if gamma is None else gamma
        if c <= 0.0:
            continue

        rb = np.abs(l1) / np.maximum(np.abs(l2), _EPS)
        two_c2 = 2.0 * c * c
        resp = np.exp(-(rb * rb) / two_beta2) * (1.0 - np.exp(-fro2 / two_c2))
        resp = np.where(valid, resp, 0.0)
        np.maximum(out, resp, out=out)

    return out


def _frangi_3d_array(
    arr: np.ndarray,
    *,
    sigmas: tuple[float, ...],
    alpha: float,
    beta: float,
    gamma: float | None,
    black_ridges: bool,
) -> np.ndarray:
    """Compute multi-scale 3D Frangi vesselness response on a 3D `float64` array."""
    out = np.zeros(arr.shape, dtype=np.float64)
    two_alpha2 = 2.0 * alpha * alpha
    two_beta2 = 2.0 * beta * beta

    for s in sigmas:
        l1, l2, l3 = hessian_eigenvalues_3d(arr, sigma=s)
        valid = ((l2 > 0.0) & (l3 > 0.0)) if black_ridges else ((l2 < 0.0) & (l3 < 0.0))
        if not np.any(valid):
            continue
        fro2 = l1 * l1 + l2 * l2 + l3 * l3
        fro = np.sqrt(fro2)
        c = (0.5 * float(np.max(fro))) if gamma is None else gamma
        if c <= 0.0:
            continue

        abs_l2 = np.abs(l2)
        abs_l3 = np.abs(l3)
        ra = abs_l2 / np.maximum(abs_l3, _EPS)
        rb = np.abs(l1) / np.maximum(np.sqrt(abs_l2 * abs_l3), _EPS)
        two_c2 = 2.0 * c * c
        resp = (
            (1.0 - np.exp(-(ra * ra) / two_alpha2))
            * np.exp(-(rb * rb) / two_beta2)
            * (1.0 - np.exp(-fro2 / two_c2))
        )
        resp = np.where(valid, resp, 0.0)
        np.maximum(out, resp, out=out)

    return out


def _tubeness_2d_array(arr: np.ndarray, *, sigma: float) -> np.ndarray:
    """Compute 2D Tubeness response (`max(0, -l2 - |l1|)` where `l2 < 0`)."""
    l1, l2 = hessian_eigenvalues_2d(arr, sigma=sigma)
    valid = l2 < 0.0
    # Subtracting |l1| enforces ridge selectivity (0 at isotropic circular blobs where |l1|==|l2|,
    # and equal to -l2 on ideal 1D ridges where l1==0).
    return np.where(valid, np.maximum(0.0, -l2 - np.abs(l1)), 0.0)


def _tubeness_3d_array(arr: np.ndarray, *, sigma: float) -> np.ndarray:
    """Compute 3D Fiji Tubeness response (`sqrt(|l2 * l3|)` where `l2 < 0` and `l3 < 0`)."""
    _, l2, l3 = hessian_eigenvalues_3d(arr, sigma=sigma)
    valid = (l2 < 0.0) & (l3 < 0.0)
    return np.where(valid, np.sqrt(np.maximum(0.0, l2 * l3)), 0.0)


def _unpack_rgb_luminance(plane_or_vol: np.ndarray) -> np.ndarray:
    """Convert packed `0xFFRRGGBB` RGB array to Rec. 601 `float64` luminance."""
    u32 = np.asarray(plane_or_vol, dtype=np.uint32)
    r = ((u32 >> 16) & 0xFF).astype(np.float64)
    g = ((u32 >> 8) & 0xFF).astype(np.float64)
    b = (u32 & 0xFF).astype(np.float64)
    return 0.299 * r + 0.587 * g + 0.114 * b


def _copy_image_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Preserve calibration, slice labels, and properties on `dst`."""
    if src._calibration is not None:
        dst.set_calibration(src._calibration.copy())
    elif src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    dst.open_as_hyperstack = bool(src.open_as_hyperstack)
    dst.dimensions_set = bool(src.dimensions_set)
    if src.slice_labels is not None:
        dst.slice_labels = list(src.slice_labels)
    for key, val in src.props.items():
        dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        for key, val in props.items():
            dst.set_property(key, val)


def _apply_filter_to_image_plus(
    imp: ImagePlus,
    fn_2d: Any,
    fn_3d: Any,
    title_prefix: str,
) -> ImagePlus:
    """Apply a 2D/3D spatial filter to an `ImagePlus` returning a `GRAY32` `ImagePlus`."""
    nT, nZ, nC, h, w = imp.planes.shape
    out_arr = np.empty((nT, nZ, nC, h, w), dtype=np.float32)
    is_rgb = imp.image_type == COLOR_RGB

    for t in range(nT):
        for c in range(nC):
            if nZ == 1:
                plane = imp.planes.plane(t, 0, c)
                src = _unpack_rgb_luminance(plane) if is_rgb else np.asarray(plane, dtype=np.float64)
                out_arr[t, 0, c] = fn_2d(src).astype(np.float32)
            else:
                vol = np.stack([imp.planes.plane(t, z, c) for z in range(nZ)], axis=0)
                src = _unpack_rgb_luminance(vol) if is_rgb else np.asarray(vol, dtype=np.float64)
                out_arr[t, :, c] = fn_3d(src).astype(np.float32)

    title = f"{title_prefix}_{imp.title}" if imp.title else title_prefix
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=GRAY32)
    _copy_image_metadata(imp, out_imp)
    return out_imp


def frangi_vesselness(
    image: np.ndarray | ImagePlus,
    *,
    sigmas: float | Sequence[float] = (1.0, 2.0, 3.0),
    alpha: float = 0.5,
    beta: float = 0.5,
    gamma: float | None = None,
    black_ridges: bool = False,
) -> np.ndarray | ImagePlus:
    """Compute multi-scale 2D or 3D Frangi vesselness filter taking max response across `sigmas`.

    Accepts a 2D/3D `np.ndarray` or an `ImagePlus` (returning a matching type and preserving
    calibration and metadata on `ImagePlus`).
    """
    sigma_seq = _normalize_sigmas(sigmas)
    a_val = _validate_positive_sigma(alpha, "alpha")
    b_val = _validate_positive_sigma(beta, "beta")
    g_val = None if gamma is None else _validate_positive_sigma(gamma, "gamma")
    dark = bool(black_ridges)

    if isinstance(image, ImagePlus):
        return _apply_filter_to_image_plus(
            image,
            lambda arr2: _frangi_2d_array(
                arr2, sigmas=sigma_seq, beta=b_val, gamma=g_val, black_ridges=dark
            ),
            lambda arr3: _frangi_3d_array(
                arr3,
                sigmas=sigma_seq,
                alpha=a_val,
                beta=b_val,
                gamma=g_val,
                black_ridges=dark,
            ),
            "Frangi",
        )

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return _frangi_2d_array(
            arr, sigmas=sigma_seq, beta=b_val, gamma=g_val, black_ridges=dark
        )
    if arr.ndim == 3:
        return _frangi_3d_array(
            arr,
            sigmas=sigma_seq,
            alpha=a_val,
            beta=b_val,
            gamma=g_val,
            black_ridges=dark,
        )
    raise ValueError(f"Expected 2-D or 3-D image/volume; got shape {arr.shape}")


def tubeness_filter(
    image: np.ndarray | ImagePlus,
    *,
    sigma: float = 2.0,
) -> np.ndarray | ImagePlus:
    """Compute Fiji Tubeness response for a 2D/3D `np.ndarray` or `ImagePlus`.

    In 3D, computes `sqrt(|l2 * l3|)` where `l2 < 0` and `l3 < 0`.
    In 2D, computes ridge-selective `max(0, -l2 - |l1|)` where `l2 < 0`.
    """
    s = _validate_positive_sigma(sigma)

    if isinstance(image, ImagePlus):
        return _apply_filter_to_image_plus(
            image,
            lambda arr2: _tubeness_2d_array(arr2, sigma=s),
            lambda arr3: _tubeness_3d_array(arr3, sigma=s),
            "Tubeness",
        )

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return _tubeness_2d_array(arr, sigma=s)
    if arr.ndim == 3:
        return _tubeness_3d_array(arr, sigma=s)
    raise ValueError(f"Expected 2-D or 3-D image/volume; got shape {arr.shape}")


def _extract_2d_array(image: np.ndarray | ImagePlus, *, as_bool: bool = False) -> np.ndarray:
    """Extract a validated 2D array from `np.ndarray` or single-slice `ImagePlus`."""
    if isinstance(image, ImagePlus):
        _, nZ, _, _, _ = image.planes.shape
        if nZ != 1:
            raise ValueError(f"Expected single-slice 2-D ImagePlus; got nZ={nZ}")
        plane = image.planes.plane(0, 0, 0)
        if image.image_type == COLOR_RGB and not as_bool:
            return _unpack_rgb_luminance(plane)
        arr = np.asarray(plane)
    else:
        arr = np.asarray(image)

    if arr.ndim != 2:
        raise ValueError(f"Expected 2-D array; got shape {arr.shape}")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"Input cannot be empty; got shape {arr.shape}")
    if as_bool:
        return arr != 0
    return np.asarray(arr, dtype=np.float64)


def skeletonize_2d(binary_mask: np.ndarray | ImagePlus) -> np.ndarray:
    """Thin a 2D binary mask to a 1-pixel-thin 8-connected boolean skeleton via Zhang-Suen.

    Applies vectorized Zhang-Suen two-subiteration thinning followed by a 4-phase
    checkerboard staircase-corner cleanup pass that preserves 8-connectivity, loops,
    and junction topology.
    """
    fg = _extract_2d_array(binary_mask, as_bool=True)
    if not np.any(fg):
        return fg.copy()

    img = np.pad(fg, 1, mode="constant", constant_values=False)
    interior = img[1:-1, 1:-1]

    while True:
        changed = False
        for step in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]

            nb = (
                p2.astype(np.uint8)
                + p3
                + p4
                + p5
                + p6
                + p7
                + p8
                + p9
            )
            a = (
                (~p2 & p3).astype(np.uint8)
                + (~p3 & p4)
                + (~p4 & p5)
                + (~p5 & p6)
                + (~p6 & p7)
                + (~p7 & p8)
                + (~p8 & p9)
                + (~p9 & p2)
            )
            if step == 0:
                cond = (~(p2 & p4 & p6)) & (~(p4 & p6 & p8))
            else:
                cond = (~(p2 & p4 & p8)) & (~(p2 & p6 & p8))

            remove = interior & (nb >= 2) & (nb <= 6) & (a == 1) & cond
            if np.any(remove):
                interior[remove] = False
                changed = True
        if not changed:
            break

    # Remove redundant 4-connected staircase corners in 4 disjoint checkerboard phases
    # so no two 8-adjacent pixels are ever pruned simultaneously.
    for dy_mod in (0, 1):
        for dx_mod in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]

            c_ne = p2 & p4 & (~p6) & (~p8) & (~p7)
            c_se = p4 & p6 & (~p2) & (~p8) & (~p9)
            c_sw = p6 & p8 & (~p2) & (~p4) & (~p3)
            c_nw = p8 & p2 & (~p4) & (~p6) & (~p5)
            corner = interior & (c_ne | c_se | c_sw | c_nw)

            phase = np.zeros_like(interior)
            phase[dy_mod::2, dx_mod::2] = True
            prune = corner & phase
            if np.any(prune):
                interior[prune] = False

    return img[1:-1, 1:-1].copy()


def _neighbors_8(
    y: int,
    x: int,
    sk: np.ndarray,
) -> list[tuple[int, int]]:
    """Return 8-connected foreground neighbors of `(y, x)` in deterministic order."""
    h, w = sk.shape
    out: list[tuple[int, int]] = []
    for dy, dx in _NBR8_OFFSETS:
        ny, nx = y + dy, x + dx
        if 0 <= ny < h and 0 <= nx < w and bool(sk[ny, nx]):
            out.append((ny, nx))
    return out


def _shortest_path_in_cluster(
    cluster: set[tuple[int, int]],
    src: tuple[int, int],
    dst: tuple[int, int],
    sk: np.ndarray,
) -> list[tuple[int, int]]:
    """Find shortest 8-connected path from `src` to `dst` within a junction pixel cluster."""
    if src == dst:
        return [src]
    queue: deque[list[tuple[int, int]]] = deque([[src]])
    visited = {src}
    while queue:
        path = queue.popleft()
        cy, cx = path[-1]
        for nb in _neighbors_8(cy, cx, sk):
            if nb in cluster and nb not in visited:
                if nb == dst:
                    return [*path, nb]
                visited.add(nb)
                queue.append([*path, nb])
    return [src, dst]


def _build_branch(
    path: list[tuple[int, int]],
    pixel_size: float,
    *,
    is_loop: bool,
) -> SkeletonBranch:
    """Construct a :class:`SkeletonBranch` with geodesic/Euclidean lengths and tortuosity."""
    geodesic = 0.0
    for (y0, x0), (y1, x1) in itertools.pairwise(path):
        step = _SQRT2 if (y0 != y1 and x0 != x1) else 1.0
        geodesic += step * pixel_size
    sy, sx = path[0]
    ey, ex = path[-1]
    euclidean = math.hypot(ey - sy, ex - sx) * pixel_size
    if euclidean > 0.0:
        tortuosity = geodesic / euclidean
    elif is_loop:
        tortuosity = math.inf
    else:
        tortuosity = 1.0
    return SkeletonBranch(
        start=path[0],
        end=path[-1],
        path=path,
        geodesic_length=geodesic,
        euclidean_length=euclidean,
        tortuosity=tortuosity,
        is_loop=is_loop,
    )


def analyze_skeleton(
    skeleton_mask: np.ndarray | ImagePlus,
    *,
    pixel_size: float = 1.0,
) -> SkeletonGraph:
    """Analyze a 2D 8-connected skeleton into endpoints, junctions, trees, and branches.

    Identifies degree-1 endpoints and 8-connected clusters of degree->=3 junction pixels,
    counts 8-connected trees, traces all endpoint/junction branches and isolated closed
    loops, and measures step lengths (`1` or `sqrt(2)`) scaled by `pixel_size`.
    """
    px_size = _validate_positive_sigma(pixel_size, "pixel_size")
    sk = _extract_2d_array(skeleton_mask, as_bool=True)

    if not np.any(sk):
        return SkeletonGraph(
            branches=[],
            n_branches=0,
            n_endpoints=0,
            n_junctions=0,
            n_trees=0,
            total_length=0.0,
            endpoints=[],
            junctions=[],
        )

    pad = np.pad(sk, 1, mode="constant", constant_values=False)
    deg_arr = (
        pad[:-2, 1:-1].astype(np.uint8)
        + pad[:-2, 2:]
        + pad[1:-1, 2:]
        + pad[2:, 2:]
        + pad[2:, 1:-1]
        + pad[2:, :-2]
        + pad[1:-1, :-2]
        + pad[:-2, :-2]
    )

    # Count 8-connected foreground trees.
    seen_tree: set[tuple[int, int]] = set()
    n_trees = 0
    fg_ys, fg_xs = np.where(sk)
    for y, x in zip(fg_ys.tolist(), fg_xs.tolist(), strict=False):
        pt = (y, x)
        if pt in seen_tree:
            continue
        n_trees += 1
        seen_tree.add(pt)
        q: deque[tuple[int, int]] = deque([pt])
        while q:
            cy, cx = q.popleft()
            for nb in _neighbors_8(cy, cx, sk):
                if nb not in seen_tree:
                    seen_tree.add(nb)
                    q.append(nb)

    ep_ys, ep_xs = np.where(sk & (deg_arr == 1))
    endpoints = sorted((int(y), int(x)) for y, x in zip(ep_ys.tolist(), ep_xs.tolist(), strict=False))
    ep_set = set(endpoints)

    jp_ys, jp_xs = np.where(sk & (deg_arr >= 3))
    junc_pixels = {(int(y), int(x)) for y, x in zip(jp_ys.tolist(), jp_xs.tolist(), strict=False)}

    # Collapse 8-connected clusters of degree >= 3 pixels into single junction nodes.
    junc_cluster_id: dict[tuple[int, int], int] = {}
    junc_clusters: list[set[tuple[int, int]]] = []
    junc_reps: list[tuple[int, int]] = []
    seen_junc: set[tuple[int, int]] = set()

    for jp in sorted(junc_pixels):
        if jp in seen_junc:
            continue
        comp: list[tuple[int, int]] = []
        seen_junc.add(jp)
        jq: deque[tuple[int, int]] = deque([jp])
        while jq:
            cur = jq.popleft()
            comp.append(cur)
            for nb in _neighbors_8(cur[0], cur[1], sk):
                if nb in junc_pixels and nb not in seen_junc:
                    seen_junc.add(nb)
                    jq.append(nb)
        cid = len(junc_clusters)
        for p in comp:
            junc_cluster_id[p] = cid
        cy_mean = sum(p[0] for p in comp) / float(len(comp))
        cx_mean = sum(p[1] for p in comp) / float(len(comp))
        rep = min(
            comp,
            key=lambda p: (
                (p[0] - cy_mean) ** 2 + (p[1] - cx_mean) ** 2,
                -int(deg_arr[p]),
                p,
            ),
        )
        junc_clusters.append(set(comp))
        junc_reps.append(rep)

    deg2_visited: set[tuple[int, int]] = set()
    ep_edge_visited: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    branches: list[SkeletonBranch] = []

    # 1. Trace branches starting at degree-1 endpoints.
    for ep in endpoints:
        nbr = _neighbors_8(ep[0], ep[1], sk)[0]
        if nbr in ep_set:
            pair = (ep, nbr) if ep < nbr else (nbr, ep)
            if pair not in ep_edge_visited:
                ep_edge_visited.add(pair)
                branches.append(_build_branch([ep, nbr], px_size, is_loop=False))
            continue
        if nbr in junc_cluster_id:
            cid = junc_cluster_id[nbr]
            rep = junc_reps[cid]
            tail = _shortest_path_in_cluster(junc_clusters[cid], nbr, rep, sk)
            branches.append(_build_branch([ep, *tail], px_size, is_loop=False))
            continue
        if nbr in deg2_visited:
            continue

        path = [ep, nbr]
        deg2_visited.add(nbr)
        prev, cur = ep, nbr
        while True:
            cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
            if not cands:
                break
            nxt = cands[0]
            if nxt in ep_set:
                path.append(nxt)
                branches.append(_build_branch(path, px_size, is_loop=False))
                break
            if nxt in junc_cluster_id:
                cid = junc_cluster_id[nxt]
                rep = junc_reps[cid]
                tail = _shortest_path_in_cluster(junc_clusters[cid], nxt, rep, sk)
                path.extend(tail)
                branches.append(_build_branch(path, px_size, is_loop=False))
                break
            if nxt in deg2_visited:
                break
            path.append(nxt)
            deg2_visited.add(nxt)
            prev, cur = cur, nxt

    # 2. Trace junction-to-junction branches (including self-loops / lassos on a junction).
    for cid, comp in enumerate(junc_clusters):
        rep = junc_reps[cid]
        for q_px in sorted(comp):
            for nbr in _neighbors_8(q_px[0], q_px[1], sk):
                if (
                    nbr in comp
                    or nbr in ep_set
                    or nbr in junc_cluster_id
                    or nbr in deg2_visited
                ):
                    continue
                head = _shortest_path_in_cluster(comp, rep, q_px, sk)
                path = [*head, nbr]
                deg2_visited.add(nbr)
                prev, cur = q_px, nbr
                while True:
                    cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
                    if not cands:
                        break
                    nxt = cands[0]
                    if nxt in junc_cluster_id:
                        cid2 = junc_cluster_id[nxt]
                        rep2 = junc_reps[cid2]
                        tail = _shortest_path_in_cluster(junc_clusters[cid2], nxt, rep2, sk)
                        path.extend(tail)
                        branches.append(
                            _build_branch(path, px_size, is_loop=(cid == cid2))
                        )
                        break
                    if nxt in ep_set:
                        path.append(nxt)
                        branches.append(_build_branch(path, px_size, is_loop=False))
                        break
                    if nxt in deg2_visited:
                        break
                    path.append(nxt)
                    deg2_visited.add(nxt)
                    prev, cur = cur, nxt

    # 3. Trace isolated closed loops (components with all pixels degree 2).
    d2_ys, d2_xs = np.where(sk & (deg_arr == 2))
    all_deg2 = sorted((int(y), int(x)) for y, x in zip(d2_ys.tolist(), d2_xs.tolist(), strict=False))
    for start_px in all_deg2:
        if start_px in deg2_visited:
            continue
        nbrs = _neighbors_8(start_px[0], start_px[1], sk)
        if not nbrs:
            continue
        nxt = min(nbrs)
        path = [start_px, nxt]
        deg2_visited.add(start_px)
        deg2_visited.add(nxt)
        prev, cur = start_px, nxt
        while True:
            cands = [n for n in _neighbors_8(cur[0], cur[1], sk) if n != prev]
            if not cands:
                break
            n2 = cands[0]
            if n2 == start_px:
                path.append(start_px)
                branches.append(_build_branch(path, px_size, is_loop=True))
                break
            if n2 in deg2_visited:
                break
            path.append(n2)
            deg2_visited.add(n2)
            prev, cur = cur, n2

    total_length = float(sum(b.geodesic_length for b in branches))
    junctions = sorted(junc_reps)
    return SkeletonGraph(
        branches=branches,
        n_branches=len(branches),
        n_endpoints=len(endpoints),
        n_junctions=len(junctions),
        n_trees=n_trees,
        total_length=total_length,
        endpoints=endpoints,
        junctions=junctions,
    )


def skeleton_to_results_table(
    graph: SkeletonGraph,
    rt: ResultsTable | None = None,
) -> ResultsTable:
    """Export per-branch metrics of a :class:`SkeletonGraph` into an ImageJ `ResultsTable`."""
    table = ResultsTable() if rt is None else rt
    if rt is None:
        table.title = "Results"

    for idx, branch in enumerate(graph.branches):
        table.increment_counter()
        table.add_value("branch_id", float(idx + 1))
        table.add_value("start_y", float(branch.start[0]))
        table.add_value("start_x", float(branch.start[1]))
        table.add_value("end_y", float(branch.end[0]))
        table.add_value("end_x", float(branch.end[1]))
        table.add_value("n_pixels", float(len(branch.path)))
        table.add_value("geodesic_length", float(branch.geodesic_length))
        table.add_value("euclidean_length", float(branch.euclidean_length))
        table.add_value("tortuosity", float(branch.tortuosity))
        table.add_value("is_loop", 1.0 if branch.is_loop else 0.0)

    return table


def trace_filament(
    image: np.ndarray | ImagePlus,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    ridge_sigma: float = 1.5,
    cost_power: float = 2.0,
) -> tuple[np.ndarray, float]:
    """Trace an 8-connected shortest path along a bright filament using `heapq` Dijkstra.

    Combines normalized ridge/tubeness response and normalized intensity into a strictly
    positive traversal cost `(1.0 - score + eps)^cost_power` so paths follow bright
    curved filaments rather than cutting across dark gaps.

    Returns `(path, total_cost)` where `path` is an `(N, 2)` integer array of `(y, x)`
    coordinates from `start` to `end`.
    """
    arr = _extract_2d_array(image, as_bool=False)
    h, w = arr.shape
    s_sigma = _validate_positive_sigma(ridge_sigma, "ridge_sigma")
    p_val = float(cost_power)
    if not math.isfinite(p_val) or p_val < 0.0:
        raise ValueError(f"cost_power must be finite and >= 0; got {cost_power!r}")

    sy, sx = int(start[0]), int(start[1])
    ey, ex = int(end[0]), int(end[1])
    if not (0 <= sy < h and 0 <= sx < w):
        raise ValueError(f"start {start!r} out of bounds for shape {(h, w)}")
    if not (0 <= ey < h and 0 <= ex < w):
        raise ValueError(f"end {end!r} out of bounds for shape {(h, w)}")

    if (sy, sx) == (ey, ex):
        return np.array([[sy, sx]], dtype=np.int64), 0.0

    vmin = float(np.min(arr))
    vmax = float(np.max(arr))
    if vmax > vmin:
        int_norm = (arr - vmin) / (vmax - vmin)
    else:
        int_norm = np.zeros_like(arr, dtype=np.float64)

    ridge = _tubeness_2d_array(arr, sigma=s_sigma)
    rmax = float(np.max(ridge))
    if rmax > 0.0:
        ridge_norm = ridge / rmax
    else:
        ridge_norm = np.zeros_like(arr, dtype=np.float64)

    score = np.clip(0.6 * ridge_norm + 0.4 * int_norm, 0.0, 1.0)
    cost_map = (1.0 - score + 1e-3) ** p_val

    n_nodes = h * w
    start_idx = sy * w + sx
    end_idx = ey * w + ex

    dist = [math.inf] * n_nodes
    parent = [-1] * n_nodes
    dist[start_idx] = 0.0

    # Precompute flat neighbor offsets? Use local (y, x) unpacking for boundary safety.
    cost_flat = cost_map.ravel().tolist()
    heap: list[tuple[float, int]] = [(0.0, start_idx)]

    while heap:
        d_cur, idx = heapq.heappop(heap)
        if d_cur > dist[idx]:
            continue
        if idx == end_idx:
            break
        cy, cx = divmod(idx, w)
        c_here = cost_flat[idx]
        for dy, dx in _NBR8_OFFSETS:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w:
                n_idx = ny * w + nx
                step_len = _SQRT2 if (dy != 0 and dx != 0) else 1.0
                edge_cost = step_len * 0.5 * (c_here + cost_flat[n_idx])
                nd = d_cur + edge_cost
                if nd < dist[n_idx]:
                    dist[n_idx] = nd
                    parent[n_idx] = idx
                    heapq.heappush(heap, (nd, n_idx))

    coords: list[tuple[int, int]] = []
    cur_idx = end_idx
    while cur_idx != -1:
        coords.append(divmod(cur_idx, w))
        cur_idx = parent[cur_idx]
    coords.reverse()
    return np.asarray(coords, dtype=np.int64), float(dist[end_idx])
