"""NOT A TRANSCRIPTION — cleanroom Layer-B optical calibration, chromatic shift, and 3D volume tools.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `OpticalQCResult` and `estimate_psf_from_beads`: 2D/3D isolated bead detection,
    subpixel centering, averaged PSF extraction, FWHM X/Y/Z, lateral asymmetry,
    axial tilt, and Abbe diffraction-limit comparison.
  * `calibrate_chromatic_shift` and `apply_chromatic_correction`: 2D/3D fiducial
    matching and translation/affine/quadratic coordinate correction for `ImagePlus`,
    `np.ndarray`, and `Emitter`/`Spot` sequences.
  * `register_volume_timelapse`: true 3D `(dz, dy, dx)` subpixel phase-correlation
    registration across 4D/5D `ImagePlus` timelapses preserving calibration and LUTs.
  * `deconvolve_hyperstack`: channel- and time-aware 2D/3D hyperstack deconvolution.
  * `correct_z_attenuation`: depth-dependent axial intensity attenuation correction.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_luminance as _unpack_rgb_to_luma
from pyfiji.ij1 import color_processor
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

__all__ = [
    "OpticalQCResult",
    "apply_chromatic_correction",
    "calibrate_chromatic_shift",
    "correct_z_attenuation",
    "deconvolve_hyperstack",
    "estimate_psf_from_beads",
    "register_volume_timelapse",
]

_VALID_MODELS = ("translation", "affine", "quadratic")
_VALID_ATTENUATION_METHODS = ("exponential", "linear", "mean", "median")
_EPS = 1e-12


@dataclass
class OpticalQCResult:
    """Empirical PSF quality-control summary from sub-diffraction bead measurements."""

    fwhm_xy: tuple[float, float]
    fwhm_z: float | None
    asymmetry: float
    tilt_deg: float
    abbe_lateral_expected: float
    abbe_axial_expected: float | None
    abbe_ratio_xy: float
    abbe_ratio_z: float | None
    n_beads: int
    psf: np.ndarray
    unit: str


def _validate_positive_float(val: float, name: str) -> float:
    if isinstance(val, (bool, np.bool_)):
        raise ValueError(f"{name} must be a positive number; got {val!r}")
    out = float(val)
    if not math.isfinite(out) or out <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {val!r}")
    return out


def _validate_nonneg_float(val: float, name: str) -> float:
    if isinstance(val, (bool, np.bool_)):
        raise ValueError(f"{name} must be a non-negative number; got {val!r}")
    out = float(val)
    if not math.isfinite(out) or out < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {val!r}")
    return out


def _extract_2d_or_3d_array(image: ImagePlus | np.ndarray, *, channel: int = 0) -> np.ndarray:
    """Extract a 2D `(H, W)` or 3D `(Z, H, W)` float64 array from `ImagePlus` or `np.ndarray`."""
    if isinstance(image, ImagePlus):
        n_t, n_z, n_c, _, _ = image.planes.shape
        if channel < 0 or channel >= n_c:
            raise ValueError(f"channel index {channel} out of range for nC={n_c}")
        is_rgb = image.image_type == COLOR_RGB
        if n_z > 1:
            planes = []
            for z in range(n_z):
                p = image.planes.plane(0, z, channel)
                planes.append(_unpack_rgb_to_luma(p) if is_rgb else np.asarray(p, dtype=np.float64))
            return np.stack(planes, axis=0)
        if n_t > 1 and n_z == 1:
            p = image.planes.plane(0, 0, channel)
            return _unpack_rgb_to_luma(p) if is_rgb else np.asarray(p, dtype=np.float64)
        p = image.planes.plane(0, 0, channel)
        return _unpack_rgb_to_luma(p) if is_rgb else np.asarray(p, dtype=np.float64)

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        return arr
    raise ValueError(f"Expected 2D or 3D array or ImagePlus; got shape {arr.shape}")


def _unit_to_um_factor(unit: str) -> float | None:
    from pyfiji.ext import volumes as _volumes

    norm = _volumes._normalize_unit(unit)
    pm = _volumes._LENGTH_IN_PM.get(norm)
    if pm is None:
        return None
    return float(pm / _volumes._LENGTH_IN_PM["µm"])


def _resolve_bead_spacing(
    image: ImagePlus | np.ndarray,
    ndim: int,
    pixel_size_um: float | None,
    z_step_um: float | None,
) -> tuple[float, float, float, str]:
    """Return `(dx, dy, dz, unit)` for bead PSF QC."""
    px_um = _validate_positive_float(pixel_size_um, "pixel_size_um") if pixel_size_um is not None else None
    dz_um = _validate_positive_float(z_step_um, "z_step_um") if z_step_um is not None else None

    if px_um is not None:
        dz_eff = dz_um if dz_um is not None else px_um
        return px_um, px_um, dz_eff, "µm"

    if isinstance(image, ImagePlus) and image.calibration is not None:
        cal = image.calibration
        x_fac = _unit_to_um_factor(cal.get_unit())
        y_fac = _unit_to_um_factor(cal.get_y_unit())
        if (x_fac is None) != (y_fac is None):
            raise ValueError(
                f"Incompatible spatial units: X={cal.get_x_unit()!r}, Y={cal.get_y_unit()!r}"
            )
        if (
            x_fac is not None
            and y_fac is not None
            and math.isfinite(cal.pixel_width)
            and cal.pixel_width > 0.0
            and math.isfinite(cal.pixel_height)
            and cal.pixel_height > 0.0
        ):
            dx = float(cal.pixel_width) * x_fac
            dy = float(cal.pixel_height) * y_fac
            z_fac = _unit_to_um_factor(cal.get_z_unit())
            if dz_um is not None:
                dz = dz_um
            elif ndim < 3:
                dz = (
                    float(cal.pixel_depth) * z_fac
                    if z_fac is not None and math.isfinite(cal.pixel_depth) and cal.pixel_depth > 0.0
                    else dx
                )
            elif z_fac is not None:
                dz = (
                    float(cal.pixel_depth) * z_fac
                    if math.isfinite(cal.pixel_depth) and cal.pixel_depth > 0.0
                    else dx
                )
            else:
                raise ValueError(
                    f"Incompatible spatial units: X={cal.get_x_unit()!r}, Z={cal.get_z_unit()!r}"
                )
            return dx, dy, dz, "µm"

    return 1.0, 1.0, (dz_um if dz_um is not None else 1.0), "pixel"


def _smooth_gaussian_nd(arr: np.ndarray, sigma: float) -> np.ndarray:
    from pyfiji.ext import tracking

    if sigma <= 0.0 or arr.size == 0:
        return arr.copy()
    return tracking._gaussian_filter(arr, sigma)


def _fwhm_1d_subpixel(profile: np.ndarray) -> float:
    """Measure FWHM along a 1D non-negative profile with subpixel linear crossing."""
    prof = np.asarray(profile, dtype=np.float64)
    n = prof.size
    if n < 2:
        return 0.0
    peak_idx = int(np.argmax(prof))
    peak_val = float(prof[peak_idx])
    if peak_val <= 0.0 or not math.isfinite(peak_val):
        return 0.0
    half = 0.5 * peak_val

    left = 0.0
    found_left = False
    for i in range(peak_idx, 0, -1):
        if prof[i - 1] <= half <= prof[i]:
            denom = float(prof[i] - prof[i - 1])
            frac = (half - float(prof[i - 1])) / denom if denom > 0.0 else 0.0
            left = float(i - 1) + frac
            found_left = True
            break
    if not found_left:
        left = 0.0

    right = float(n - 1)
    found_right = False
    for i in range(peak_idx, n - 1):
        if prof[i] >= half >= prof[i + 1]:
            denom = float(prof[i] - prof[i + 1])
            frac = (float(prof[i]) - half) / denom if denom > 0.0 else 0.0
            right = float(i) + frac
            found_right = True
            break
    if not found_right:
        right = float(n - 1)

    return max(0.0, right - left)


def _measure_axial_tilt_deg(psf: np.ndarray, dx: float, dy: float, dz: float) -> float:
    """Estimate axial tilt angle (degrees) of a 3D PSF relative to the optical axis Z."""
    if psf.ndim != 3 or psf.shape[0] < 3:
        return 0.0
    d, h, w = psf.shape
    peak = float(np.max(psf))
    if peak <= 0.0:
        return 0.0

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    z_coords: list[float] = []
    x_cents: list[float] = []
    y_cents: list[float] = []
    weights: list[float] = []

    for z in range(d):
        sl = np.maximum(psf[z], 0.0)
        sl_max = float(np.max(sl))
        if sl_max < 0.15 * peak:
            continue
        sl_sum = float(np.sum(sl))
        if sl_sum <= 0.0:
            continue
        xc = float(np.sum(sl * xx) / sl_sum) * dx
        yc = float(np.sum(sl * yy) / sl_sum) * dy
        z_coords.append(float(z) * dz)
        x_cents.append(xc)
        y_cents.append(yc)
        weights.append(sl_sum)

    if len(z_coords) < 3:
        return 0.0

    zv = np.asarray(z_coords, dtype=np.float64)
    xv = np.asarray(x_cents, dtype=np.float64)
    yv = np.asarray(y_cents, dtype=np.float64)
    wv = np.asarray(weights, dtype=np.float64)
    w_sum = float(np.sum(wv))
    if w_sum <= 0.0:
        return 0.0

    z_mean = float(np.sum(wv * zv) / w_sum)
    dz_v = zv - z_mean
    denom = float(np.sum(wv * dz_v * dz_v))
    if denom <= 1e-18:
        return 0.0

    x_mean = float(np.sum(wv * xv) / w_sum)
    y_mean = float(np.sum(wv * yv) / w_sum)
    slope_x = float(np.sum(wv * dz_v * (xv - x_mean)) / denom)
    slope_y = float(np.sum(wv * dz_v * (yv - y_mean)) / denom)
    slope_mag = math.hypot(slope_x, slope_y)
    return float(math.degrees(math.atan(slope_mag)))


def estimate_psf_from_beads(
    image: ImagePlus | np.ndarray,
    *,
    wavelength_nm: float = 520.0,
    na: float = 1.4,
    ri: float = 1.515,
    bead_diameter_um: float = 0.1,
    patch_radius: tuple[int, ...] | int = 7,
    threshold: float | None = None,
    pixel_size_um: float | None = None,
    z_step_um: float | None = None,
) -> OpticalQCResult:
    """Detect isolated sub-diffraction beads, build an averaged PSF, and compute optical QC metrics."""
    from pyfiji.ext import registration

    wl_nm = _validate_positive_float(wavelength_nm, "wavelength_nm")
    na_val = _validate_positive_float(na, "na")
    ri_val = _validate_positive_float(ri, "ri")
    _validate_nonneg_float(bead_diameter_um, "bead_diameter_um")
    if threshold is not None:
        thr_user: float | None = _validate_nonneg_float(threshold, "threshold")
    else:
        thr_user = None

    arr = _extract_2d_or_3d_array(image)
    if arr.size == 0 or any(s < 3 for s in arr.shape):
        raise ValueError(f"Input image shape {arr.shape} is too small for bead PSF estimation")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Input image contains non-finite values")

    ndim = arr.ndim
    if isinstance(patch_radius, (tuple, list)):
        if len(patch_radius) != ndim:
            raise ValueError(
                f"patch_radius length {len(patch_radius)} must match image ndim {ndim}"
            )
        if any(isinstance(r, (bool, np.bool_)) for r in patch_radius):
            raise ValueError(f"patch_radius elements cannot be bool; got {patch_radius!r}")
        radii = tuple(int(r) for r in patch_radius)
    else:
        if isinstance(patch_radius, (bool, np.bool_)):
            raise ValueError(f"patch_radius cannot be bool; got {patch_radius!r}")
        r_int = int(patch_radius)
        radii = tuple(r_int for _ in range(ndim))
    if any(r < 1 for r in radii):
        raise ValueError(f"patch_radius entries must be >= 1; got {patch_radius!r}")

    dx, dy, dz, unit = _resolve_bead_spacing(image, ndim, pixel_size_um, z_step_um)

    bg = float(np.median(arr))
    mad = float(np.median(np.abs(arr - bg)))
    sigma_mad = 1.4826 * mad
    smooth = _smooth_gaussian_nd(arr, 0.7)
    max_smooth = float(np.max(smooth))
    max_raw = float(np.max(arr))
    if max_raw <= bg:
        raise ValueError("No isolated beads detected above background")

    if thr_user is not None:
        thr_eff = thr_user
        cand_mask = arr >= thr_eff
    else:
        thr_eff = bg + max(6.0 * sigma_mad, 0.2 * (max_smooth - bg))
        cand_mask = smooth >= thr_eff

    padded = np.pad(smooth, 1, mode="constant", constant_values=-np.inf)
    is_max = cand_mask.copy()
    import itertools

    for offsets in itertools.product((-1, 0, 1), repeat=ndim):
        if all(o == 0 for o in offsets):
            continue
        sl = tuple(slice(1 + o, 1 + o + s) for o, s in zip(offsets, arr.shape, strict=False))
        is_max &= smooth >= padded[sl]

    coords = np.argwhere(is_max)
    if len(coords) == 0:
        raise ValueError("No isolated beads detected above threshold")

    candidates = [
        (float(arr[tuple(int(v) for v in c)]), tuple(int(v) for v in c))
        for c in coords
    ]
    candidates.sort(key=lambda item: (-item[0], item[1]))

    # Prefer interior beads whose full patch lies inside bounds; fall back to all if none.
    interior = [
        (val, c)
        for val, c in candidates
        if all(r <= ci < s - r for ci, r, s in zip(c, radii, arr.shape, strict=False))
    ]
    pool = interior if interior else candidates

    min_sep = float(max(radii))
    min_sep_sq = min_sep * min_sep
    kept: list[tuple[int, ...]] = []
    for val, c in pool:
        net_val = val - bg
        # Reject if close to any brighter candidate in full candidate list
        crowded = False
        for oval, oc in candidates:
            if oc == c:
                continue
            d2 = sum((a - b) ** 2 for a, b in zip(c, oc, strict=False))
            if d2 <= min_sep_sq and (oval - bg) > 0.35 * net_val:
                crowded = True
                break
        if crowded:
            continue
        if any(sum((a - b) ** 2 for a, b in zip(c, kc, strict=False)) <= min_sep_sq for kc in kept):
            continue
        kept.append(c)

    if not kept:
        # Fallback: take the single brightest interior/pool bead if all had neighbors
        kept = [pool[0][1]]

    patch_shape = tuple(2 * r + 1 for r in radii)
    pad_widths = tuple((r, r) for r in radii)
    arr_padded = np.pad(arr, pad_widths, mode="edge")

    aligned_patches: list[np.ndarray] = []
    for c in kept:
        slices = tuple(
            slice(ci, ci + 2 * r + 1) for ci, r in zip(c, radii, strict=False)
        )
        patch = arr_padded[slices].astype(np.float64, copy=True)

        # Estimate local background from patch border shell
        border_mask = np.zeros(patch_shape, dtype=bool)
        for ax in range(ndim):
            sl0: list[slice | int] = [slice(None)] * ndim
            sl0[ax] = 0
            border_mask[tuple(sl0)] = True
            sl1: list[slice | int] = [slice(None)] * ndim
            sl1[ax] = -1
            border_mask[tuple(sl1)] = True
        local_bg = float(np.median(patch[border_mask]))
        net = np.maximum(patch - local_bg, 0.0)
        p_peak = float(np.max(net))
        if p_peak <= 0.0:
            continue

        # Subpixel intensity-weighted centroid in central window around patch center
        win_r = tuple(min(3, r) for r in radii)
        c_slices = tuple(slice(r - wr, r + wr + 1) for r, wr in zip(radii, win_r, strict=False))
        sub = net[c_slices]
        sub_mask = sub >= 0.25 * float(np.max(sub))
        sub_w = np.where(sub_mask, sub, 0.0)
        w_sum = float(np.sum(sub_w))
        if w_sum > 0.0:
            grid = np.indices(sub.shape, dtype=np.float64)
            shifts = []
            for ax in range(ndim):
                cent = float(np.sum(grid[ax] * sub_w) / w_sum)
                # Offset relative to center of `sub`, which corresponds to `radii[ax]`
                shifts.append(float(win_r[ax]) - cent)
            shift_tuple = tuple(shifts)
        else:
            shift_tuple = tuple(0.0 for _ in range(ndim))

        centered = registration.apply_shift(
            net, shift_tuple, border_mode="constant", fill_value=0.0
        )
        c_sum = float(np.sum(centered))
        if c_sum > 0.0:
            aligned_patches.append(centered / c_sum)

    if not aligned_patches:
        raise ValueError("Failed to extract valid bead patches")

    psf = np.mean(np.stack(aligned_patches, axis=0), axis=0)
    psf = np.maximum(psf, 0.0)
    psf_sum = float(np.sum(psf))
    if psf_sum <= 0.0:
        raise ValueError("Averaged bead PSF has zero energy")
    psf /= psf_sum

    peak_pos = np.unravel_index(int(np.argmax(psf)), psf.shape)
    if ndim == 2:
        py, px = peak_pos
        fwhm_x_px = _fwhm_1d_subpixel(psf[py, :])
        fwhm_y_px = _fwhm_1d_subpixel(psf[:, px])
        fwhm_x = fwhm_x_px * dx
        fwhm_y = fwhm_y_px * dy
        fwhm_z: float | None = None
        tilt_deg = 0.0
    else:
        pz, py, px = peak_pos
        fwhm_x_px = _fwhm_1d_subpixel(psf[pz, py, :])
        fwhm_y_px = _fwhm_1d_subpixel(psf[pz, :, px])
        fwhm_z_px = _fwhm_1d_subpixel(psf[:, py, px])
        fwhm_x = fwhm_x_px * dx
        fwhm_y = fwhm_y_px * dy
        fwhm_z = fwhm_z_px * dz
        tilt_deg = _measure_axial_tilt_deg(psf, dx, dy, dz)

    fmin = min(fwhm_x, fwhm_y)
    fmax = max(fwhm_x, fwhm_y)
    asymmetry = float(fmax / fmin) if fmin > _EPS else 1.0

    abbe_lat_um = (wl_nm / 1000.0) / (2.0 * na_val)
    abbe_ax_um: float | None = (
        (2.0 * (wl_nm / 1000.0) * ri_val) / (na_val * na_val)
        if ndim == 3
        else None
    )
    mean_xy = 0.5 * (fwhm_x + fwhm_y)
    abbe_ratio_xy = float(mean_xy / abbe_lat_um)
    abbe_ratio_z = float(fwhm_z / abbe_ax_um) if (fwhm_z is not None and abbe_ax_um is not None) else None

    return OpticalQCResult(
        fwhm_xy=(float(fwhm_x), float(fwhm_y)),
        fwhm_z=float(fwhm_z) if fwhm_z is not None else None,
        asymmetry=asymmetry,
        tilt_deg=float(tilt_deg),
        abbe_lateral_expected=float(abbe_lat_um),
        abbe_axial_expected=float(abbe_ax_um) if abbe_ax_um is not None else None,
        abbe_ratio_xy=abbe_ratio_xy,
        abbe_ratio_z=abbe_ratio_z,
        n_beads=len(aligned_patches),
        psf=psf,
        unit=unit,
    )


# ---------------------------------------------------------------------------
# Chromatic shift calibration & correction
# ---------------------------------------------------------------------------


def _detect_fiducials(
    arr: np.ndarray,
    *,
    threshold: float | None,
) -> np.ndarray:
    """Detect subpixel fiducial coordinates `(N, ndim)` in `(y, x)` or `(z, y, x)` order."""
    from pyfiji.ext import tracking

    if arr.size == 0 or float(np.ptp(arr)) == 0.0:
        return np.empty((0, arr.ndim), dtype=np.float64)

    bg = float(np.median(arr))
    mad = float(np.median(np.abs(arr - bg)))
    sigma_mad = 1.4826 * mad
    arr_net = np.maximum(arr - bg, 0.0)
    max_net = float(np.max(arr_net))
    if max_net <= 0.0:
        return np.empty((0, arr.ndim), dtype=np.float64)

    if threshold is not None:
        thr_val = float(threshold)
        # Convert intensity threshold cleanly via LoG sensitivity or direct spot detection
        spots = tracking.detect_spots(
            arr_net,
            radius=2.0,
            threshold=max(1e-9, 0.1 * thr_val),
            method="log",
            subpixel=True,
            min_separation=3.0,
            is_3d=(arr.ndim == 3),
        )
        spots = [sp for sp in spots if sp.intensity >= thr_val - bg]
    else:
        thr_int = max(5.0 * sigma_mad, 0.15 * max_net)
        spots = tracking.detect_spots(
            arr_net,
            radius=2.0,
            threshold=1e-9,
            method="log",
            subpixel=True,
            min_separation=3.0,
            is_3d=(arr.ndim == 3),
        )
        spots = [sp for sp in spots if sp.intensity >= thr_int]

    if not spots:
        return np.empty((0, arr.ndim), dtype=np.float64)
    if arr.ndim == 2:
        return np.array([[sp.y, sp.x] for sp in spots], dtype=np.float64)
    return np.array([[sp.z, sp.y, sp.x] for sp in spots], dtype=np.float64)


def _design_matrix(pts: np.ndarray, model: str, ndim: int) -> np.ndarray:
    """Build polynomial design matrix for `pts` of shape `(N, ndim)`."""
    n = pts.shape[0]
    ones = np.ones((n, 1), dtype=np.float64)
    if model == "translation":
        return ones
    if model == "affine":
        return np.hstack([ones, pts])
    if model == "quadratic":
        if ndim == 2:
            y = pts[:, 0:1]
            x = pts[:, 1:2]
            return np.hstack([ones, y, x, y * y, y * x, x * x])
        z = pts[:, 0:1]
        y = pts[:, 1:2]
        x = pts[:, 2:3]
        return np.hstack([ones, z, y, x, z * z, y * y, x * x, z * y, z * x, y * x])
    raise ValueError(f"Unsupported chromatic model {model!r}; expected one of {_VALID_MODELS}")


def _fit_coord_transform(src: np.ndarray, dst: np.ndarray, model: str, ndim: int) -> np.ndarray:
    """Fit polynomial coefficients `C` minimizing `||design(src) @ C - dst||_2`."""
    if model == "translation":
        delta = np.mean(dst - src, axis=0, keepdims=True)
        return delta
    design = _design_matrix(src, model, ndim)
    coeffs, _, _, _ = np.linalg.lstsq(design, dst, rcond=None)
    return coeffs


def _eval_coord_transform(pts: np.ndarray, coeffs: np.ndarray, model: str, ndim: int) -> np.ndarray:
    """Evaluate `transform(pts)` given coefficients `coeffs`."""
    if model == "translation":
        return pts + coeffs[0:1, :]
    design = _design_matrix(pts, model, ndim)
    return design @ coeffs


def calibrate_chromatic_shift(
    reference_ch: ImagePlus | np.ndarray,
    moving_ch: ImagePlus | np.ndarray,
    *,
    model: str = "affine",
    threshold: float | None = None,
    max_pair_distance: float = 10.0,
) -> dict[str, Any]:
    """Match multi-spectral fiducials between `reference_ch` and `moving_ch` and fit coordinate transform."""
    from pyfiji.ext import tracking

    model_norm = str(model).lower()
    if model_norm not in _VALID_MODELS:
        raise ValueError(f"model must be one of {_VALID_MODELS}; got {model!r}")
    max_dist = _validate_positive_float(max_pair_distance, "max_pair_distance")
    if threshold is not None:
        _validate_nonneg_float(threshold, "threshold")

    ref_arr = _extract_2d_or_3d_array(reference_ch)
    mov_arr = _extract_2d_or_3d_array(moving_ch)
    if ref_arr.shape != mov_arr.shape:
        raise ValueError(
            f"reference_ch shape {ref_arr.shape} does not match moving_ch shape {mov_arr.shape}"
        )
    if not (np.all(np.isfinite(ref_arr)) and np.all(np.isfinite(mov_arr))):
        raise ValueError("reference_ch and moving_ch must contain only finite values")

    ndim = ref_arr.ndim
    ref_pts = _detect_fiducials(ref_arr, threshold=threshold)
    mov_pts = _detect_fiducials(mov_arr, threshold=threshold)
    if len(ref_pts) == 0 or len(mov_pts) == 0:
        raise ValueError("No fiducial beads detected for chromatic calibration")

    diff = mov_pts[:, None, :] - ref_pts[None, :, :]
    d_sq = np.sum(diff * diff, axis=2)
    gate_sq = max_dist * max_dist
    links = tracking._solve_gated_lap(d_sq, gate_sq, gate_sq + 1.0)

    min_pairs = {
        ("translation", 2): 1,
        ("translation", 3): 1,
        ("affine", 2): 3,
        ("affine", 3): 4,
        ("quadratic", 2): 6,
        ("quadratic", 3): 10,
    }[(model_norm, ndim)]

    if len(links) < min_pairs:
        raise ValueError(
            f"Found only {len(links)} matched bead pairs within max_pair_distance={max_dist}; "
            f"need at least {min_pairs} for {ndim}D {model_norm!r} model"
        )

    mov_matched = np.array([mov_pts[i] for i, _ in links], dtype=np.float64)
    ref_matched = np.array([ref_pts[j] for _, j in links], dtype=np.float64)

    fwd_coeffs = _fit_coord_transform(mov_matched, ref_matched, model_norm, ndim)
    inv_coeffs = _fit_coord_transform(ref_matched, mov_matched, model_norm, ndim)

    pred_ref = _eval_coord_transform(mov_matched, fwd_coeffs, model_norm, ndim)
    sq_err = np.sum((pred_ref - ref_matched) ** 2, axis=1)
    rmse = float(math.sqrt(float(np.mean(sq_err))))
    mean_shift = np.mean(ref_matched - mov_matched, axis=0)

    return {
        "model": model_norm,
        "ndim": int(ndim),
        "coeffs": fwd_coeffs.tolist(),
        "inv_coeffs": inv_coeffs.tolist(),
        "shift": [float(v) for v in mean_shift],
        "rmse": rmse,
        "n_pairs": int(len(links)),
    }


def _invert_coeffs_fallback(
    coeffs: np.ndarray,
    model: str,
    ndim: int,
    ref_pts: np.ndarray,
) -> np.ndarray:
    """Compute source coordinates for `ref_pts` when `inv_coeffs` is not supplied."""
    if model == "translation":
        return ref_pts - coeffs[0:1, :]
    if model == "affine":
        t = coeffs[0, :]
        a = coeffs[1:, :].T  # ref = a @ mov + t
        try:
            a_inv = np.linalg.inv(a)
        except np.linalg.LinAlgError:
            a_inv = np.linalg.pinv(a)
        return (ref_pts - t[None, :]) @ a_inv.T
    # Fixed-point / Newton refinement for quadratic without stored inverse
    est = ref_pts.copy()
    for _ in range(5):
        err = _eval_coord_transform(est, coeffs, model, ndim) - ref_pts
        est = est - err
    return est


def _warp_array_by_transform(
    arr: np.ndarray,
    transform: Mapping[str, Any],
) -> np.ndarray:
    """Warp a 2D `(H, W)` or 3D `(Z, H, W)` array using backward coordinate mapping."""
    from pyfiji.ext import deconvolution, registration

    model = str(transform["model"]).lower()
    ndim = int(transform["ndim"])
    if arr.ndim != ndim:
        raise ValueError(f"Array ndim {arr.ndim} does not match transform ndim={ndim}")
    if model not in _VALID_MODELS:
        raise ValueError(f"Unsupported chromatic transform model {model!r}")

    fwd_coeffs = np.asarray(transform["coeffs"], dtype=np.float64)
    if model == "translation":
        shift = tuple(float(v) for v in fwd_coeffs[0])
        return registration.apply_shift(arr, shift, border_mode="constant", fill_value=0.0)

    src_f = np.asarray(arr, dtype=np.float64)
    if "inv_coeffs" in transform and transform["inv_coeffs"] is not None:
        inv_coeffs = np.asarray(transform["inv_coeffs"], dtype=np.float64)
        grid = np.indices(arr.shape, dtype=np.float64)
        ref_pts = grid.reshape(ndim, -1).T
        src_pts = _eval_coord_transform(ref_pts, inv_coeffs, model, ndim)
    else:
        grid = np.indices(arr.shape, dtype=np.float64)
        ref_pts = grid.reshape(ndim, -1).T
        src_pts = _invert_coeffs_fallback(fwd_coeffs, model, ndim, ref_pts)

    if ndim == 2:
        h, w = arr.shape
        sy = src_pts[:, 0].reshape(h, w)
        sx = src_pts[:, 1].reshape(h, w)
        y0 = np.floor(sy).astype(np.intp)
        x0 = np.floor(sx).astype(np.intp)
        wy = sy - y0
        wx = sx - x0
        y1 = y0 + 1
        x1 = x0 + 1

        vy0 = (y0 >= 0) & (y0 < h)
        vy1 = (y1 >= 0) & (y1 < h)
        vx0 = (x0 >= 0) & (x0 < w)
        vx1 = (x1 >= 0) & (x1 < w)

        y0c = np.clip(y0, 0, h - 1)
        y1c = np.clip(y1, 0, h - 1)
        x0c = np.clip(x0, 0, w - 1)
        x1c = np.clip(x1, 0, w - 1)

        v00 = np.where(vy0 & vx0, src_f[y0c, x0c], 0.0)
        v01 = np.where(vy0 & vx1, src_f[y0c, x1c], 0.0)
        v10 = np.where(vy1 & vx0, src_f[y1c, x0c], 0.0)
        v11 = np.where(vy1 & vx1, src_f[y1c, x1c], 0.0)

        out = (1.0 - wy) * ((1.0 - wx) * v00 + wx * v01) + wy * ((1.0 - wx) * v10 + wx * v11)
        return deconvolution._cast_to_dtype(out, arr.dtype)

    d, h, w = arr.shape
    sz3 = src_pts[:, 0].reshape(d, h, w)
    sy3 = src_pts[:, 1].reshape(d, h, w)
    sx3 = src_pts[:, 2].reshape(d, h, w)
    z0 = np.floor(sz3).astype(np.intp)
    y0 = np.floor(sy3).astype(np.intp)
    x0 = np.floor(sx3).astype(np.intp)
    wz = sz3 - z0
    wy = sy3 - y0
    wx = sx3 - x0
    z1, y1, x1 = z0 + 1, y0 + 1, x0 + 1

    vz0, vz1 = (z0 >= 0) & (z0 < d), (z1 >= 0) & (z1 < d)
    vy0_3, vy1_3 = (y0 >= 0) & (y0 < h), (y1 >= 0) & (y1 < h)
    vx0_3, vx1_3 = (x0 >= 0) & (x0 < w), (x1 >= 0) & (x1 < w)

    z0c, z1c = np.clip(z0, 0, d - 1), np.clip(z1, 0, d - 1)
    y0c_3, y1c_3 = np.clip(y0, 0, h - 1), np.clip(y1, 0, h - 1)
    x0c_3, x1c_3 = np.clip(x0, 0, w - 1), np.clip(x1, 0, w - 1)

    out = np.zeros((d, h, w), dtype=np.float64)
    for zi, vz, fz in ((z0c, vz0, 1.0 - wz), (z1c, vz1, wz)):
        for yi, vy, fy in ((y0c_3, vy0_3, 1.0 - wy), (y1c_3, vy1_3, wy)):
            for xi, vx, fx in ((x0c_3, vx0_3, 1.0 - wx), (x1c_3, vx1_3, wx)):
                sample = np.where(vz & vy & vx, src_f[zi, yi, xi], 0.0)
                out += fz * fy * fx * sample
    return deconvolution._cast_to_dtype(out, arr.dtype)


def apply_chromatic_correction(
    data: ImagePlus | np.ndarray | Sequence[Any],
    transform: Mapping[str, Any],
    *,
    channels: Sequence[int] | None = None,
) -> Any:
    """Apply a chromatic shift transform to an `ImagePlus`, `np.ndarray`, or `Emitter`/`Spot` sequence."""
    from pyfiji.ext import deconvolution

    raw_tr: Any = transform
    if not isinstance(raw_tr, Mapping) or "model" not in raw_tr or "coeffs" not in raw_tr:
        raise ValueError("transform must be a mapping produced by calibrate_chromatic_shift")

    model = str(transform["model"]).lower()
    ndim = int(transform.get("ndim", 2))
    if model not in _VALID_MODELS:
        raise ValueError(f"Unsupported transform model {model!r}")
    if ndim not in (2, 3):
        raise ValueError(f"Unsupported transform ndim {ndim!r}")
    coeffs = np.asarray(transform["coeffs"], dtype=np.float64)

    # 1. Emitter / Spot sequence
    if isinstance(data, Sequence) and not isinstance(data, (str, bytes, np.ndarray)):
        items = list(data)
        if not items:
            return []
        first = items[0]
        if hasattr(first, "z") and hasattr(first, "y") and hasattr(first, "x"):
            if ndim == 2:
                pts = np.array([[float(it.y), float(it.x)] for it in items], dtype=np.float64)
                mapped = _eval_coord_transform(pts, coeffs, model, 2)
                return [
                    replace(it, y=float(mapped[i, 0]), x=float(mapped[i, 1]))
                    for i, it in enumerate(items)
                ]
            pts = np.array(
                [[float(it.z), float(it.y), float(it.x)] for it in items], dtype=np.float64
            )
            mapped = _eval_coord_transform(pts, coeffs, model, 3)
            return [
                replace(
                    it,
                    z=float(mapped[i, 0]),
                    y=float(mapped[i, 1]),
                    x=float(mapped[i, 2]),
                )
                for i, it in enumerate(items)
            ]
        if hasattr(first, "y") and hasattr(first, "x"):
            if ndim == 2:
                pts = np.array([[float(it.y), float(it.x)] for it in items], dtype=np.float64)
                mapped = _eval_coord_transform(pts, coeffs, model, 2)
                return [
                    replace(it, y=float(mapped[i, 0]), x=float(mapped[i, 1]))
                    for i, it in enumerate(items)
                ]
            pts = np.array([[0.0, float(it.y), float(it.x)] for it in items], dtype=np.float64)
            mapped = _eval_coord_transform(pts, coeffs, model, 3)
            return [
                replace(it, y=float(mapped[i, 1]), x=float(mapped[i, 2]))
                for i, it in enumerate(items)
            ]
        raise TypeError(f"Unsupported sequence element type {type(first).__name__}")

    # 2. ImagePlus
    if isinstance(data, ImagePlus):
        n_t, n_z, n_c, h, w = data.planes.shape
        out_dtype = np.dtype(data.planes.dtype)
        out_arr = np.empty((n_t, n_z, n_c, h, w), dtype=out_dtype)
        is_rgb = data.image_type == COLOR_RGB

        if channels is None:
            sel_c = set(range(n_c))
        else:
            sel_list = [int(c) for c in channels]
            for c in sel_list:
                if c < 0 or c >= n_c:
                    raise IndexError(f"Channel index {c} out of range for nC={n_c}")
            sel_c = set(sel_list)

        if ndim == 3 and n_z < 2:
            raise ValueError("3D chromatic transform requires ImagePlus with n_slices >= 2")

        for t in range(n_t):
            for c in range(n_c):
                if c not in sel_c:
                    for z in range(n_z):
                        out_arr[t, z, c] = data.planes.plane(t, z, c)
                    continue
                if ndim == 2:
                    for z in range(n_z):
                        plane = data.planes.plane(t, z, c)
                        if not is_rgb:
                            out_arr[t, z, c] = _warp_array_by_transform(plane, transform)
                        else:
                            rgb = deconvolution._unpack_rgb_planes(plane)
                            ch_out = [_warp_array_by_transform(rgb[..., k], transform) for k in range(3)]
                            out_arr[t, z, c] = color_processor.pack_rgb(np.stack(ch_out, axis=-1))
                else:
                    vol = np.stack([data.planes.plane(t, z, c) for z in range(n_z)], axis=0)
                    if not is_rgb:
                        out_arr[t, :, c] = _warp_array_by_transform(vol, transform)
                    else:
                        rgb_vol = deconvolution._unpack_rgb_planes(vol)
                        ch_out = [_warp_array_by_transform(rgb_vol[..., k], transform) for k in range(3)]
                        packed = np.stack(ch_out, axis=-1)
                        for z in range(n_z):
                            out_arr[t, z, c] = color_processor.pack_rgb(packed[z])

        out_imp = ImagePlus(
            f"ChromaticCorrected_{data.title}" if data.title else "ChromaticCorrected",
            ArrayPlanes(out_arr),
            image_type=data.image_type,
        )
        deconvolution._copy_image_metadata(data, out_imp)
        return out_imp

    # 3. NumPy ndarray
    arr = np.asarray(data)
    if arr.ndim == ndim:
        return _warp_array_by_transform(arr, transform)
    raise ValueError(f"Expected {ndim}D array, ImagePlus, or Emitter/Spot sequence; got {arr.shape}")


# ---------------------------------------------------------------------------
# 3D Volume Timelapse Registration
# ---------------------------------------------------------------------------


def register_volume_timelapse(
    imp: ImagePlus,
    *,
    reference: str = "first",
    channel: int = 1,
    upsample_factor: int = 10,
) -> tuple[ImagePlus, list[tuple[float, float, float]]]:
    """Align a 4D/5D `ImagePlus` timelapse in true 3D `(dz, dy, dx)` across timepoints."""
    from pyfiji.ext import registration

    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    if reference not in ("first", "previous", "mean"):
        raise ValueError(
            f"reference must be one of ('first', 'previous', 'mean'); got {reference!r}"
        )
    if int(upsample_factor) < 1:
        raise ValueError(f"upsample_factor must be >= 1; got {upsample_factor!r}")

    n_t, n_z, n_c, h, w = imp.planes.shape
    ch = int(channel)
    if ch < 1 or ch > n_c:
        raise ValueError(f"channel must be in 1..{n_c}; got {channel!r}")
    c_ref = ch - 1
    is_rgb = imp.image_type == COLOR_RGB

    def _get_vol(t_idx: int, c_idx: int) -> np.ndarray:
        planes = []
        for z_idx in range(n_z):
            p = imp.planes.plane(t_idx, z_idx, c_idx)
            planes.append(_unpack_rgb_to_luma(p) if is_rgb else np.asarray(p, dtype=np.float64))
        return np.stack(planes, axis=0)

    ref_vols = [_get_vol(t, c_ref) for t in range(n_t)]
    shifts: list[tuple[float, float, float]] = []

    if reference == "first":
        anchor = ref_vols[0]
        for idx, cur in enumerate(ref_vols):
            if idx == 0:
                shifts.append((0.0, 0.0, 0.0))
            else:
                dz, dy, dx = registration.estimate_shift(anchor, cur, upsample_factor=upsample_factor)
                shifts.append((float(dz), float(dy), float(dx)))
    elif reference == "previous":
        prev_aligned = ref_vols[0]
        for idx, cur in enumerate(ref_vols):
            if idx == 0:
                shifts.append((0.0, 0.0, 0.0))
            else:
                dz, dy, dx = registration.estimate_shift(
                    prev_aligned, cur, upsample_factor=upsample_factor
                )
                s = (float(dz), float(dy), float(dx))
                shifts.append(s)
                prev_aligned = registration.apply_shift(
                    cur, s, border_mode="constant", fill_value=0.0
                )
    else:
        mean_vol = np.mean(np.stack(ref_vols, axis=0), axis=0)
        for cur in ref_vols:
            dz, dy, dx = registration.estimate_shift(mean_vol, cur, upsample_factor=upsample_factor)
            shifts.append((float(dz), float(dy), float(dx)))

    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((n_t, n_z, n_c, h, w), dtype=out_dtype)

    for t in range(n_t):
        s = shifts[t]
        for c in range(n_c):
            if not is_rgb:
                vol = np.stack([imp.planes.plane(t, z, c) for z in range(n_z)], axis=0)
                if s == (0.0, 0.0, 0.0):
                    out_arr[t, :, c] = vol
                else:
                    out_arr[t, :, c] = registration.apply_shift(
                        vol, s, border_mode="constant", fill_value=0.0
                    )
            else:
                rgb_vol = np.stack(
                    [registration._unpack_rgb_plane(imp.planes.plane(t, z, c)) for z in range(n_z)],
                    axis=0,
                )
                if s == (0.0, 0.0, 0.0):
                    for z in range(n_z):
                        out_arr[t, z, c] = color_processor.pack_rgb(rgb_vol[z])
                else:
                    shifted_ch = [
                        registration.apply_shift(
                            rgb_vol[..., k], s, border_mode="constant", fill_value=0.0
                        )
                        for k in range(3)
                    ]
                    packed_vol = np.stack(shifted_ch, axis=-1)
                    for z in range(n_z):
                        out_arr[t, z, c] = color_processor.pack_rgb(packed_vol[z])

    aligned_imp = ImagePlus(
        f"Aligned3D_{imp.title}" if imp.title else "Aligned3D",
        ArrayPlanes(out_arr),
        image_type=imp.image_type,
    )
    registration._copy_image_metadata(imp, aligned_imp)
    return aligned_imp, shifts


# ---------------------------------------------------------------------------
# Hyperstack Deconvolution & Z-Attenuation Correction
# ---------------------------------------------------------------------------


def _resolve_channel_psfs(
    psfs: np.ndarray | Sequence[np.ndarray] | Mapping[int, np.ndarray],
    n_c: int,
) -> list[np.ndarray]:
    if isinstance(psfs, np.ndarray):
        ker = np.asarray(psfs, dtype=np.float64)
        return [ker for _ in range(n_c)]
    if isinstance(psfs, Mapping):
        if all(c in psfs for c in range(n_c)):
            return [np.asarray(psfs[c], dtype=np.float64) for c in range(n_c)]
        if all((c + 1) in psfs for c in range(n_c)) and 0 not in psfs:
            return [np.asarray(psfs[c + 1], dtype=np.float64) for c in range(n_c)]
        raise ValueError(f"PSF mapping must provide entries for all {n_c} channels")
    if isinstance(psfs, (str, bytes)):
        raise TypeError(f"Unsupported psfs type {type(psfs).__name__}")
    if isinstance(psfs, Sequence):
        psf_list = list(psfs)
        if len(psf_list) != n_c:
            raise ValueError(f"Expected {n_c} PSFs for {n_c} channels; got {len(psf_list)}")
        return [np.asarray(p, dtype=np.float64) for p in psf_list]
    raise TypeError(f"Unsupported psfs type {type(psfs).__name__}")


def deconvolve_hyperstack(
    imp: ImagePlus,
    psfs: np.ndarray | Sequence[np.ndarray] | Mapping[int, np.ndarray],
    *,
    method: str = "rl",
    iterations: int = 15,
    balance: float = 0.01,
    **kwargs: Any,
) -> ImagePlus:
    """Channel-aware and time-aware 2D/3D deconvolution across a hyperstack `ImagePlus`."""
    from pyfiji.ext import deconvolution

    if not isinstance(imp, ImagePlus):
        raise TypeError(f"Expected an ImagePlus instance, got {type(imp).__name__}")
    method_norm = str(method).lower()
    if method_norm not in ("rl", "wiener"):
        raise ValueError(f"method must be 'rl' or 'wiener'; got {method!r}")

    n_t, n_z, n_c, h, w = imp.planes.shape
    ch_psfs = _resolve_channel_psfs(psfs, n_c)
    for ker in ch_psfs:
        if ker.ndim not in (2, 3):
            raise ValueError(f"Each PSF must be 2D or 3D; got shape {ker.shape}")

    out_dtype = np.dtype(imp.planes.dtype)
    out_arr = np.empty((n_t, n_z, n_c, h, w), dtype=out_dtype)
    is_rgb = imp.image_type == COLOR_RGB

    def _run_deconv(arr: np.ndarray, ker: np.ndarray) -> np.ndarray:
        if method_norm == "rl":
            return np.asarray(deconvolution.deconvolve_rl(arr, ker, iterations=iterations, **kwargs))
        return np.asarray(deconvolution.deconvolve_wiener(arr, ker, balance=balance, **kwargs))

    for t in range(n_t):
        for c in range(n_c):
            ker = ch_psfs[c]
            if ker.ndim == 2:
                for z in range(n_z):
                    plane = imp.planes.plane(t, z, c)
                    if not is_rgb:
                        out_arr[t, z, c] = deconvolution._cast_to_dtype(
                            _run_deconv(plane, ker), out_dtype
                        )
                    else:
                        rgb = deconvolution._unpack_rgb_planes(plane)
                        ch_out = [
                            deconvolution._cast_to_dtype(_run_deconv(rgb[..., k], ker), np.dtype(np.uint8))
                            for k in range(3)
                        ]
                        out_arr[t, z, c] = color_processor.pack_rgb(np.stack(ch_out, axis=-1))
            else:
                vol = np.stack([imp.planes.plane(t, z, c) for z in range(n_z)], axis=0)
                if not is_rgb:
                    out_arr[t, :, c] = deconvolution._cast_to_dtype(
                        _run_deconv(vol, ker), out_dtype
                    )
                else:
                    rgb_vol = deconvolution._unpack_rgb_planes(vol)
                    ch_out = [
                        deconvolution._cast_to_dtype(_run_deconv(rgb_vol[..., k], ker), np.dtype(np.uint8))
                        for k in range(3)
                    ]
                    packed = np.stack(ch_out, axis=-1)
                    for z in range(n_z):
                        out_arr[t, z, c] = color_processor.pack_rgb(packed[z])

    title = f"Deconvolved_{imp.title}" if imp.title else "Deconvolved"
    out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=imp.image_type)
    deconvolution._copy_image_metadata(imp, out_imp)
    return out_imp


def _slice_level(sl: np.ndarray, method: str) -> float:
    """Compute per-slice scalar summary level (mean or median over finite pixels)."""
    if sl.size == 0:
        return 0.0
    is_int = np.issubdtype(sl.dtype, np.integer) or np.issubdtype(sl.dtype, np.bool_)
    if method == "median":
        if sl.dtype == np.uint8 or sl.dtype == np.uint16:
            hist = np.bincount(sl.ravel())
            cdf = np.cumsum(hist)
            n = int(sl.size)
            v1 = int(np.searchsorted(cdf, (n - 1) // 2 + 1))
            v2 = int(np.searchsorted(cdf, n // 2 + 1))
            return 0.5 * float(v1 + v2)
        if is_int or bool(np.isfinite(sl).all()):
            return float(np.median(sl))
        finite = sl[np.isfinite(sl)]
        return float(np.median(finite)) if finite.size > 0 else 0.0
    # "mean", "linear", "exponential" all summarize slice level by mean.
    if is_int:
        return float(np.mean(sl, dtype=np.float64))
    if bool(np.isfinite(sl).all()):
        return float(np.mean(sl, dtype=np.float64))
    finite = sl[np.isfinite(sl)]
    return float(np.mean(finite, dtype=np.float64)) if finite.size > 0 else 0.0


def _gains_from_levels(levels: np.ndarray, method: str, reference_slice: int) -> np.ndarray:
    """Compute per-slice multiplicative gain factors from 1D per-slice `levels`."""
    n_z = int(levels.shape[0])
    if n_z <= 1:
        return np.ones(n_z, dtype=np.float64)

    z_idx = np.arange(n_z, dtype=np.float64)

    if method == "exponential":
        valid = np.isfinite(levels) & (levels > 0.0)
        if int(np.sum(valid)) < 2:
            return np.ones(n_z, dtype=np.float64)
        zv = z_idx[valid]
        lv = np.log(levels[valid])
        z_mean = float(np.mean(zv))
        l_mean = float(np.mean(lv))
        dz = zv - z_mean
        denom = float(np.sum(dz * dz))
        if denom <= 1e-18:
            return np.ones(n_z, dtype=np.float64)
        slope = float(np.sum(dz * (lv - l_mean)) / denom)
        gains = np.exp(-slope * (z_idx - float(reference_slice)))
        return np.clip(gains, 1e-3, 1e3)

    if method == "linear":
        valid = np.isfinite(levels)
        if int(np.sum(valid)) < 2:
            return np.ones(n_z, dtype=np.float64)
        zv = z_idx[valid]
        lv = levels[valid]
        z_mean = float(np.mean(zv))
        l_mean = float(np.mean(lv))
        dz = zv - z_mean
        denom = float(np.sum(dz * dz))
        if denom <= 1e-18:
            return np.ones(n_z, dtype=np.float64)
        slope = float(np.sum(dz * (lv - l_mean)) / denom)
        intercept = l_mean - slope * z_mean
        fitted = intercept + slope * z_idx
        ref_val = float(fitted[reference_slice])
        if not math.isfinite(ref_val) or ref_val <= 0.0:
            return np.ones(n_z, dtype=np.float64)
        gains = np.where(fitted > _EPS, ref_val / np.maximum(fitted, _EPS), 1.0)
        return np.clip(gains, 1e-3, 1e3)

    # "mean" or "median" direct slice-level matching
    ref_val = float(levels[reference_slice])
    if not math.isfinite(ref_val) or ref_val <= 0.0:
        return np.ones(n_z, dtype=np.float64)
    gains = np.where(levels > _EPS, ref_val / np.maximum(levels, _EPS), 1.0)
    return np.clip(gains, 1e-3, 1e3)


def _compute_z_gains(vol: np.ndarray, method: str, reference_slice: int) -> np.ndarray:
    """Compute per-slice multiplicative gain factors for a `(Z, H, W)` volume."""
    n_z = vol.shape[0]
    if n_z <= 1:
        return np.ones(n_z, dtype=np.float64)
    levels = np.empty(n_z, dtype=np.float64)
    for z in range(n_z):
        levels[z] = _slice_level(vol[z], method)
    return _gains_from_levels(levels, method, reference_slice)


def _stream_apply_z_gains(
    get_slice: Any,
    out_vol: np.ndarray,
    gains: np.ndarray,
    out_dtype: np.dtype[Any],
) -> None:
    """Apply `gains` slice-by-slice into `out_vol` using a single reusable float32/float64 buffer."""
    n_z = int(gains.shape[0])
    if n_z == 0:
        return
    # Even 8-bit pixels need float64 gains through rounding at half-integers.
    use_f32 = out_dtype in (np.dtype(np.float32), np.dtype(np.bool_))
    work_dtype = np.float32 if use_f32 else np.float64
    is_int = np.issubdtype(out_dtype, np.integer)
    is_bool = out_dtype == np.dtype(bool)
    if is_int:
        info = np.iinfo(out_dtype)
        lo = float(info.min)
        hi = float(info.max)
    else:
        lo = 0.0
        hi = 0.0

    slice_shape = out_vol.shape[1:]
    buf = np.empty(slice_shape, dtype=work_dtype)
    for z in range(n_z):
        sl = get_slice(z)
        g = float(gains[z])
        if g == 1.0:
            np.copyto(out_vol[z], sl, casting="unsafe")
            continue
        np.copyto(buf, sl, casting="unsafe")
        buf *= work_dtype(g)
        if is_int:
            np.rint(buf, out=buf)
            if int(hi) > info.max:
                # float64 rounds the 64-bit maxima up to the next power of
                # two. Only cast interior pixels, then store exact endpoints.
                low = buf <= lo
                high = buf >= hi
                np.copyto(out_vol[z], buf, where=~(low | high), casting="unsafe")
                out_vol[z][low] = info.min
                out_vol[z][high] = info.max
            else:
                np.clip(buf, lo, hi, out=buf)
                np.copyto(out_vol[z], buf, casting="unsafe")
        elif is_bool:
            out_vol[z] = buf >= work_dtype(0.5)
        else:
            np.copyto(out_vol[z], buf, casting="unsafe")


def correct_z_attenuation(
    imp: ImagePlus | np.ndarray,
    *,
    method: str = "exponential",
    reference_slice: int = 0,
) -> ImagePlus | np.ndarray:
    """Correct depth-dependent intensity attenuation along Z per `(T, C)`."""
    from pyfiji.ext import deconvolution

    method_norm = str(method).lower()
    if method_norm not in _VALID_ATTENUATION_METHODS:
        raise ValueError(
            f"method must be one of {_VALID_ATTENUATION_METHODS}; got {method!r}"
        )
    ref_z = int(reference_slice)

    if isinstance(imp, ImagePlus):
        n_t, n_z, n_c, h, w = imp.planes.shape
        if ref_z < 0 or ref_z >= n_z:
            raise IndexError(f"reference_slice {ref_z} out of range for nZ={n_z}")
        out_dtype = np.dtype(imp.planes.dtype)
        out_arr = np.empty((n_t, n_z, n_c, h, w), dtype=out_dtype)
        is_rgb = imp.image_type == COLOR_RGB

        for t in range(n_t):
            for c in range(n_c):
                if not is_rgb:
                    levels = np.empty(n_z, dtype=np.float64)
                    for z in range(n_z):
                        levels[z] = _slice_level(imp.planes.plane(t, z, c), method_norm)
                    gains = _gains_from_levels(levels, method_norm, ref_z)
                    _stream_apply_z_gains(
                        lambda z, _t=t, _c=c: imp.planes.plane(_t, z, _c),
                        out_arr[t, :, c],
                        gains,
                        out_dtype,
                    )
                else:
                    levels = np.empty(n_z, dtype=np.float64)
                    for z in range(n_z):
                        levels[z] = _slice_level(
                            _unpack_rgb_to_luma(imp.planes.plane(t, z, c)), method_norm
                        )
                    gains = _gains_from_levels(levels, method_norm, ref_z)
                    rgb_buf = np.empty((h, w, 3), dtype=np.float64)
                    u8_buf = np.empty((h, w, 3), dtype=np.uint8)
                    for z in range(n_z):
                        g = float(gains[z])
                        if g == 1.0:
                            out_arr[t, z, c] = (
                                np.asarray(imp.planes.plane(t, z, c), dtype=np.uint32)
                                | np.uint32(0xFF000000)
                            )
                            continue
                        rgb_z = deconvolution._unpack_rgb_planes(imp.planes.plane(t, z, c))
                        np.multiply(rgb_z, g, out=rgb_buf, dtype=np.float64)
                        np.rint(rgb_buf, out=rgb_buf)
                        np.clip(rgb_buf, 0.0, 255.0, out=rgb_buf)
                        np.copyto(u8_buf, rgb_buf, casting="unsafe")
                        out_arr[t, z, c] = color_processor.pack_rgb(u8_buf)

        title = f"ZCorrected_{imp.title}" if imp.title else "ZCorrected"
        out_imp = ImagePlus(title, ArrayPlanes(out_arr), image_type=imp.image_type)
        deconvolution._copy_image_metadata(imp, out_imp)
        return out_imp

    arr = np.asarray(imp)
    if arr.ndim < 3 or arr.ndim > 5:
        raise ValueError(
            f"Expected 3D (Z, H, W), 4D (T, Z, H, W), or 5D (T, Z, C, H, W) array; got {arr.shape}"
        )
    z_axis = 0 if arr.ndim == 3 else 1
    n_z = arr.shape[z_axis]
    if ref_z < 0 or ref_z >= n_z:
        raise IndexError(f"reference_slice {ref_z} out of range for nZ={n_z}")

    out_dtype = np.dtype(arr.dtype)
    out = np.empty(arr.shape, dtype=out_dtype)
    if arr.ndim == 3:
        gains = _compute_z_gains(arr, method_norm, ref_z)
        _stream_apply_z_gains(lambda z: arr[z], out, gains, out_dtype)
    elif arr.ndim == 4:
        for t in range(arr.shape[0]):
            sub = arr[t]
            gains = _compute_z_gains(sub, method_norm, ref_z)
            _stream_apply_z_gains(lambda z, _s=sub: _s[z], out[t], gains, out_dtype)
    else:
        for t in range(arr.shape[0]):
            for c in range(arr.shape[2]):
                sub = arr[t, :, c]
                gains = _compute_z_gains(sub, method_norm, ref_z)
                _stream_apply_z_gains(lambda z, _s=sub: _s[z], out[t, :, c], gains, out_dtype)

    return out
