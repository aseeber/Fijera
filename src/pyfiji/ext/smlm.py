"""NOT A TRANSCRIPTION — cleanroom Layer-B Single-Molecule Localization Microscopy (SMLM) pipeline.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `Emitter` and `FRCResult` plain dataclass containers.
  * `fit_gaussian_emitter_2d`: sub-pixel 2D Gaussian PSF fitting via damped
    Levenberg-Marquardt (`lsq`, `wlsq`, `mle`) or closed-form Parthasarathy
    gradient-intersection (`radial_symmetry`) with Mortensen/Thompson CRLB
    localization uncertainty.
  * `localize_emitters`: 2D `(H, W)` and 3D `(T, H, W)` / `ImagePlus` emitter
    detection via DoG bandpass filtering, 3x3 non-maximum suppression, MAD noise
    thresholding, and ROI patch fitting.
  * `merge_blinking_emitters`: multi-frame blinking grouping within Euclidean
    `max_distance` and dark-frame gap tolerance `max_off_frames`.
  * `correct_smlm_drift`: Redundant Cross-Correlation (RCC) temporal-bin FFT shift
    estimation with global `lstsq` trajectory reconstruction and linear interpolation.
  * `render_superres`: 2D super-resolution rendering in `histogram` or `gaussian`
    splatting modes returning `float32`.
  * `fourier_ring_correlation`: radial 2D FFT shell correlation (`1/7` or custom
    threshold) between two half-images or a 50/50 split of an `Emitter` sequence.
  * `emitters_to_results_table`: exports localized emitters to an ImageJ `ResultsTable`.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_luminance as _rgb_plane_to_gray
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

__all__ = [
    "AstigmatismCalibration",
    "Emitter",
    "FRCResult",
    "calibrate_astigmatism",
    "correct_smlm_drift",
    "emitters_to_results_table",
    "fit_gaussian_emitter_2d",
    "fourier_ring_correlation",
    "localize_emitters",
    "localize_emitters_3d",
    "merge_blinking_emitters",
    "render_superres",
]

_VALID_FIT_METHODS = ("lsq", "wlsq", "mle", "radial_symmetry")
_VALID_RENDER_MODES = ("histogram", "gaussian")
_EPS = 1e-12


@dataclass
class Emitter:
    """Single localized fluorescent emitter in 2D or 3D astigmatic image coordinates."""

    frame: int
    x: float
    y: float
    photons: float
    background: float
    sigma_x: float
    sigma_y: float
    uncertainty_xy: float
    snr: float
    chi_squared: float = 0.0
    detections: int = 1
    z: float = 0.0
    uncertainty_z: float | None = None


@dataclass
class AstigmatismCalibration:
    """3D astigmatic PSF defocus calibration (Huang et al., *Science* 2008).

    Models axial PSF widths via:
        sigma(z) = sigma0 * sqrt(1 + u^2 + A * u^3 + B * u^4),  u = (z - c) / d
    independently along X (`x_params`) and Y (`y_params`).
    """

    x_params: tuple[float, float, float, float, float]
    y_params: tuple[float, float, float, float, float]
    z_min: float
    z_max: float
    z_unit: str = "nm"
    rmse_x: float = 0.0
    rmse_y: float = 0.0
    n_beads: int = 0
    n_planes: int = 0

    def predict_sigmas(self, z: float | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Evaluate `(sigma_x(z), sigma_y(z))` at scalar or array `z`."""
        z_arr = np.asarray(z, dtype=np.float64)
        return (
            _eval_defocus_curve(z_arr, self.x_params),
            _eval_defocus_curve(z_arr, self.y_params),
        )


@dataclass
class FRCResult:
    """Fourier Ring Correlation curve and estimated spatial resolution."""

    frequencies: np.ndarray
    frc_curve: np.ndarray
    smoothed_frc: np.ndarray
    threshold: float
    resolution: float
    nyquist_resolution: float


# ---------------------------------------------------------------------------
# Validation & array normalization helpers
# ---------------------------------------------------------------------------


def _validate_positive_finite(value: float, name: str) -> float:
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _validate_nonnegative_finite(value: float, name: str) -> float:
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {value!r}")
    return val


def _validate_finite(value: float, name: str) -> float:
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return val


def _validate_fit_method(method: str) -> str:
    if not isinstance(method, str):
        raise ValueError(f"method must be a string; got {method!r}")
    norm = method.lower()
    if norm not in _VALID_FIT_METHODS:
        raise ValueError(f"method must be one of {_VALID_FIT_METHODS}; got {method!r}")
    return norm


def _extract_frames_2d(data: np.ndarray | ImagePlus) -> list[np.ndarray]:
    """Normalize a 2D/3D NumPy array or `ImagePlus` into a list of 2D float64 frames."""
    if isinstance(data, ImagePlus):
        n_frames = int(data.n_frames)
        n_slices = int(data.n_slices)
        is_rgb = data.image_type == COLOR_RGB

        def _plane_2d(t_idx: int, z_idx: int) -> np.ndarray:
            plane = data.plane(c=1, z=z_idx + 1, t=t_idx + 1)
            if is_rgb:
                return _rgb_plane_to_gray(plane)
            return np.asarray(plane, dtype=np.float64)

        if n_frames > 1 and n_slices == 1:
            return [_plane_2d(t, 0) for t in range(n_frames)]
        if n_slices > 1 and n_frames == 1:
            return [_plane_2d(0, z) for z in range(n_slices)]
        if n_frames > 1 and n_slices > 1:
            frames: list[np.ndarray] = []
            for t in range(n_frames):
                for z in range(n_slices):
                    frames.append(_plane_2d(t, z))
            return frames
        return [_plane_2d(0, 0)]

    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim == 2:
        return [arr]
    if arr.ndim == 3:
        return [arr[t] for t in range(arr.shape[0])]
    raise ValueError(
        f"Expected 2D (H, W) or 3D (T, H, W) array or ImagePlus; got shape {arr.shape}"
    )


# ---------------------------------------------------------------------------
# Pure-NumPy 1D separable Gaussian & DoG bandpass filtering
# ---------------------------------------------------------------------------


def _gaussian_kernel_1d(sigma: float, *, truncate: float = 4.0) -> np.ndarray:
    half = max(1, int(math.ceil(truncate * float(sigma))))
    u = np.arange(-half, half + 1, dtype=np.float64)
    k = np.exp(-0.5 * (u / float(sigma)) ** 2)
    s = float(np.sum(k))
    if s > 0.0:
        k /= s
    return k


def _convolve1d_axis(arr: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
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
        out += w_f * padded[tuple(sl)]
    return out


def _gaussian_smooth_2d(arr: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0.0:
        return arr.copy()
    k = _gaussian_kernel_1d(sigma)
    tmp = _convolve1d_axis(arr, k, 0)
    return _convolve1d_axis(tmp, k, 1)


def _dog_bandpass_2d(arr: np.ndarray, sigma_psf: float) -> np.ndarray:
    s1 = max(0.5, 0.9 * float(sigma_psf))
    s2 = 1.6 * s1
    with np.errstate(invalid="ignore", over="ignore"):
        return _gaussian_smooth_2d(arr, s1) - _gaussian_smooth_2d(arr, s2)


# ---------------------------------------------------------------------------
# 2D Gaussian PSF fitting & CRLB uncertainty
# ---------------------------------------------------------------------------


def _compute_crlb_uncertainty(
    photons: float,
    background: float,
    sigma_x: float,
    sigma_y: float,
    pixel_size: float,
    method: str = "lsq",
) -> float:
    """Compute the method-matched CRLB localization uncertainty in `pixel_size` units.

    Two published 1D bounds are available, selected by `method` (pixel size `a = 1`,
    pixel-integration-corrected variance `s_a^2 = sigma^2 + a^2/12`):

    * `"mle"` — Mortensen, Churchman, Spudich & Flyvbjerg, *Nat. Methods* 7 (2010)
      377-381, Eq. 5/24, the unweighted-Poisson maximum-likelihood bound::

          var = (s_a^2 / N) * (16/9 + 8*pi*s_a^2*b / N)

      The `16/9` prefactor makes this strictly larger than the least-squares bound
      at `b = 0` (ratio `sqrt((16/9)*s_a^2 / (s_a^2 + 1/12))`).
    * `"lsq"` / `"wlsq"` (default) — Thompson, Larson & Webb, *Biophys. J.* 82
      (2002) 2775-2783, the least-squares bound::

          var = (s_a^2 + 1/12) / N + 8*pi*s_a^4*b / N^2
    """
    sigma_avg = 0.5 * (float(sigma_x) + float(sigma_y))
    sa2 = sigma_avg * sigma_avg + (1.0 / 12.0)
    n_phot = max(float(photons), 1e-6)
    b_phot = max(float(background), 0.0)
    if str(method).strip().lower() == "mle":
        # Mortensen et al. 2010, Eq. 5/24 (unweighted Poisson MLE).
        var_px = (sa2 / n_phot) * (
            (16.0 / 9.0) + (8.0 * math.pi * sa2 * b_phot) / n_phot
        )
    else:
        # Thompson et al. 2002 (least-squares).
        var_px = (sa2 + (1.0 / 12.0)) / n_phot + (
            8.0 * math.pi * sa2 * sa2 * b_phot
        ) / (n_phot * n_phot)
    return float(pixel_size) * math.sqrt(max(var_px, 0.0))


def _estimate_patch_init(
    img: np.ndarray,
    initial_sigma: float,
) -> tuple[float, float, float, float]:
    """Estimate initial `(x0, y0, photons, background)` on a 2D photon patch."""
    h, w = img.shape
    if h >= 3 and w >= 3:
        border = np.concatenate(
            [img[0, :], img[-1, :], img[1:-1, 0], img[1:-1, -1]]
        )
        bg = float(np.median(border))
    else:
        bg = float(np.min(img))

    net = np.maximum(img - bg, 0.0)
    peak_idx = int(np.argmax(net))
    py, px = divmod(peak_idx, w)

    y0_win = max(0, py - 2)
    y1_win = min(h, py + 3)
    x0_win = max(0, px - 2)
    x1_win = min(w, px + 3)
    sub = net[y0_win:y1_win, x0_win:x1_win]
    sub_sum = float(np.sum(sub))
    if sub_sum > 0.0:
        yy_sub, xx_sub = np.mgrid[y0_win:y1_win, x0_win:x1_win]
        x0 = float(np.sum(sub * xx_sub) / sub_sum)
        y0 = float(np.sum(sub * yy_sub) / sub_sum)
    else:
        x0 = float(px)
        y0 = float(py)

    x0 = max(0.0, min(float(w) - 1e-6, x0))
    y0 = max(0.0, min(float(h) - 1e-6, y0))
    n_tot = max(float(np.sum(net)), 1.0)
    if bg < 0.0:
        bg = 0.0
    return x0, y0, n_tot, bg


def _eval_gaussian_and_jac(
    xx: np.ndarray,
    yy: np.ndarray,
    theta: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate 2D Gaussian model `M` and Jacobian `J` (N_pix x 6) at `theta`."""
    x0, y0, photons, bg, sx, sy = (
        float(theta[0]),
        float(theta[1]),
        float(theta[2]),
        float(theta[3]),
        float(theta[4]),
        float(theta[5]),
    )
    dx = xx - x0
    dy = yy - y0
    ux = dx / sx
    uy = dy / sy
    gauss = (1.0 / (2.0 * math.pi * sx * sy)) * np.exp(-0.5 * (ux * ux + uy * uy))
    sig = photons * gauss
    model = bg + sig

    jac = np.empty((xx.size, 6), dtype=np.float64)
    jac[:, 0] = sig * (dx / (sx * sx))
    jac[:, 1] = sig * (dy / (sy * sy))
    jac[:, 2] = gauss
    jac[:, 3] = 1.0
    jac[:, 4] = sig * ((ux * ux - 1.0) / sx)
    jac[:, 5] = sig * ((uy * uy - 1.0) / sy)
    return model, jac


def _clamp_theta(
    theta: np.ndarray,
    w: int,
    h: int,
    max_sigma: float,
    allow_negative_bg: bool,
) -> np.ndarray:
    out = theta.copy()
    out[0] = max(0.0, min(float(w) - 1e-6, float(out[0])))
    out[1] = max(0.0, min(float(h) - 1e-6, float(out[1])))
    out[2] = max(1e-6, float(out[2]))
    if not allow_negative_bg:
        out[3] = max(0.0, float(out[3]))
    out[4] = max(0.3, min(max_sigma, float(out[4])))
    out[5] = max(0.3, min(max_sigma, float(out[5])))
    return out


def _clamp_theta_batch(
    theta: np.ndarray,
    w: int,
    h: int,
    max_sigma: float,
    allow_negative_bg: bool,
) -> np.ndarray:
    out = theta.copy()
    out[:, 0] = np.clip(out[:, 0], 0.0, float(w) - 1e-6)
    out[:, 1] = np.clip(out[:, 1], 0.0, float(h) - 1e-6)
    out[:, 2] = np.maximum(out[:, 2], 1e-6)
    if not allow_negative_bg:
        out[:, 3] = np.maximum(out[:, 3], 0.0)
    out[:, 4] = np.clip(out[:, 4], 0.3, max_sigma)
    out[:, 5] = np.clip(out[:, 5], 0.3, max_sigma)
    return out


def _estimate_patch_init_batch(
    patches: np.ndarray,
    initial_sigma: float,
    max_sigma: float,
    allow_negative_bg: bool,
) -> np.ndarray:
    """Vectorized initial `(x0, y0, photons, background, sx, sy)` for `(N, H, W)` photon patches."""
    n, h, w = patches.shape
    if h >= 3 and w >= 3:
        border = np.concatenate(
            [patches[:, 0, :], patches[:, -1, :], patches[:, 1:-1, 0], patches[:, 1:-1, -1]],
            axis=1,
        )
        bg = np.median(border, axis=1)
    else:
        bg = np.min(patches, axis=(1, 2))

    net = np.maximum(patches - bg[:, None, None], 0.0)
    flat_idx = np.argmax(net.reshape(n, -1), axis=1)
    py = flat_idx // w
    px = flat_idx % w

    yy_grid, xx_grid = np.mgrid[0:h, 0:w]
    win = (
        (np.abs(yy_grid[None, :, :] - py[:, None, None]) <= 2)
        & (np.abs(xx_grid[None, :, :] - px[:, None, None]) <= 2)
    )
    sub = np.where(win, net, 0.0)
    sub_sum = np.sum(sub, axis=(1, 2))
    has_sub = sub_sum > 0.0
    safe_sum = np.where(has_sub, sub_sum, 1.0)
    x0 = np.where(
        has_sub,
        np.sum(sub * xx_grid[None, :, :], axis=(1, 2)) / safe_sum,
        px.astype(np.float64),
    )
    y0 = np.where(
        has_sub,
        np.sum(sub * yy_grid[None, :, :], axis=(1, 2)) / safe_sum,
        py.astype(np.float64),
    )
    n_tot = np.maximum(np.sum(net, axis=(1, 2)), 1.0)
    bg = np.maximum(bg, 0.0)

    theta = np.empty((n, 6), dtype=np.float64)
    theta[:, 0] = x0
    theta[:, 1] = y0
    theta[:, 2] = n_tot
    theta[:, 3] = bg
    theta[:, 4] = float(initial_sigma)
    theta[:, 5] = float(initial_sigma)
    return _clamp_theta_batch(theta, w, h, max_sigma, allow_negative_bg)


def _eval_gaussian_and_jac_batch(
    xx: np.ndarray,
    yy: np.ndarray,
    theta: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate batched 2D Gaussian models `(K, M)` and Jacobians `(K, M, 6)`."""
    k = theta.shape[0]
    m = xx.size
    dx = xx[None, :] - theta[:, 0:1]
    dy = yy[None, :] - theta[:, 1:2]
    photons = theta[:, 2:3]
    bg = theta[:, 3:4]
    sx = theta[:, 4:5]
    sy = theta[:, 5:6]
    ux = dx / sx
    uy = dy / sy
    gauss = (1.0 / (2.0 * math.pi * sx * sy)) * np.exp(-0.5 * (ux * ux + uy * uy))
    sig = photons * gauss
    model = bg + sig

    jac = np.empty((k, m, 6), dtype=np.float64)
    jac[:, :, 0] = sig * (dx / (sx * sx))
    jac[:, :, 1] = sig * (dy / (sy * sy))
    jac[:, :, 2] = gauss
    jac[:, :, 3] = 1.0
    jac[:, :, 4] = sig * ((ux * ux - 1.0) / sx)
    jac[:, :, 5] = sig * ((uy * uy - 1.0) / sy)
    return model, jac


def _fit_lm_2d_batch(
    patches: np.ndarray,
    initial_sigma: float,
    method: str,
    max_iter: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Batched vectorized LM fitter for `(N, H, W)` uniform-shape photon patches.

    Returns `(theta_arr (N, 6), chi2_red (N,), singular_mask (N,))`.
    """
    n, h, w = patches.shape
    yy_grid, xx_grid = np.mgrid[0:h, 0:w]
    xx = xx_grid.ravel().astype(np.float64)
    yy = yy_grid.ravel().astype(np.float64)
    y_obs = patches.reshape(n, h * w).astype(np.float64, copy=False)
    y_pos = np.maximum(y_obs, 0.0)

    max_sigma = max(float(max(h, w)), 5.0 * float(initial_sigma))
    allow_neg_bg = method == "lsq"
    theta = _estimate_patch_init_batch(patches, initial_sigma, max_sigma, allow_neg_bg)

    if method == "wlsq":
        w_fixed = 1.0 / np.maximum(y_obs, 1.0)
    else:
        w_fixed = np.ones_like(y_obs)

    def _objective_batch(th: np.ndarray, idx: np.ndarray) -> np.ndarray:
        m_val, _ = _eval_gaussian_and_jac_batch(xx, yy, th)
        if method == "mle":
            m_safe = np.maximum(m_val, 1e-9)
            yp = y_pos[idx]
            pos = yp > 0.0
            dev = np.where(
                pos,
                m_safe - yp - yp * np.log(m_safe / np.maximum(yp, 1e-12)),
                m_safe,
            )
            return 2.0 * np.sum(dev, axis=1)
        res = m_val - y_obs[idx]
        return 0.5 * np.sum(w_fixed[idx] * res * res, axis=1)

    all_idx = np.arange(n, dtype=np.intp)
    cur_obj = _objective_batch(theta, all_idx)
    lam = np.full(n, 1e-3, dtype=np.float64)
    active = all_idx.copy()
    diag_idx = np.arange(6)

    for _ in range(max_iter):
        if active.size == 0:
            break
        model, jac = _eval_gaussian_and_jac_batch(xx, yy, theta[active])
        if method == "mle":
            m_safe = np.maximum(model, 1e-9)
            weights = 1.0 / m_safe
            res = m_safe - y_pos[active]
        else:
            weights = w_fixed[active]
            res = model - y_obs[active]

        jw = jac * weights[:, :, None]
        hess = np.einsum("kmi,kmj->kij", jac, jw)
        grad = np.einsum("kmi,km->ki", jw, res)
        diag_h = np.maximum(np.diagonal(hess, axis1=1, axis2=2), 1e-6)

        k_act = active.size
        still_active = np.zeros(k_act, dtype=bool)
        pend = np.arange(k_act, dtype=np.intp)

        for _attempt in range(12):
            if pend.size == 0:
                break
            g_idx = active[pend]
            lhs = hess[pend].copy()
            lhs[:, diag_idx, diag_idx] += lam[g_idx, None] * diag_h[pend]
            rhs = grad[pend]
            try:
                step = -np.linalg.solve(lhs, rhs[:, :, None])[:, :, 0]
            except np.linalg.LinAlgError:
                step = np.full((pend.size, 6), np.nan, dtype=np.float64)
                for loc_i in range(pend.size):
                    try:
                        step[loc_i] = -np.linalg.solve(lhs[loc_i], rhs[loc_i])
                    except np.linalg.LinAlgError:
                        pass

            finite = np.all(np.isfinite(step), axis=1)
            safe_step = np.where(finite[:, None], step, 0.0)
            cand = _clamp_theta_batch(theta[g_idx] + safe_step, w, h, max_sigma, allow_neg_bg)
            cand_obj = _objective_batch(cand, g_idx)
            improved = finite & (cand_obj < cur_obj[g_idx])

            if np.any(improved):
                imp_pend = pend[improved]
                imp_g = g_idx[improved]
                imp_cand = cand[improved]
                imp_obj = cand_obj[improved]
                old_obj = cur_obj[imp_g]
                rel_imp = (old_obj - imp_obj) / np.maximum(old_obj, 1.0)
                step_norm = np.max(np.abs(imp_cand - theta[imp_g]), axis=1)
                theta[imp_g] = imp_cand
                cur_obj[imp_g] = imp_obj
                lam[imp_g] = np.maximum(lam[imp_g] * 0.3, 1e-9)
                converged = (step_norm < 1e-6) | (rel_imp < 1e-9)
                still_active[imp_pend] = ~converged

            rejected = ~improved
            if np.any(rejected):
                rej_g = g_idx[rejected]
                lam[rej_g] = np.minimum(lam[rej_g] * 10.0, 1e12)
                pend = pend[rejected]
            else:
                pend = np.empty(0, dtype=np.intp)

        active = active[still_active]

    # Final chi2_red and batched J^T J identifiability check
    model_final, _ = _eval_gaussian_and_jac_batch(xx, yy, theta)
    dof = float(max(h * w - 6, 1))
    chi2_red = np.sum(((y_obs - model_final) ** 2) / np.maximum(model_final, 1.0), axis=1) / dof

    theta_id = theta.copy()
    theta_id[:, 2] = np.maximum(theta_id[:, 2], 1e-6)
    theta_id[:, 3] = np.maximum(theta_id[:, 3], 0.0)
    theta_id[:, 4] = np.maximum(theta_id[:, 4], 1e-3)
    theta_id[:, 5] = np.maximum(theta_id[:, 5], 1e-3)
    _, jac_id = _eval_gaussian_and_jac_batch(xx, yy, theta_id)
    jtj = np.einsum("nmi,nmj->nij", jac_id, jac_id)
    try:
        conds = np.linalg.cond(jtj)
        singular = (~np.isfinite(conds)) | (conds > 1e12)
    except np.linalg.LinAlgError:
        singular = np.ones(n, dtype=bool)
        for i in range(n):
            try:
                c_val = float(np.linalg.cond(jtj[i]))
                singular[i] = (not math.isfinite(c_val)) or (c_val > 1e12)
            except np.linalg.LinAlgError:
                singular[i] = True

    return theta, chi2_red, singular


def _fit_lm_2d(
    img: np.ndarray,
    initial_sigma: float,
    method: str,
    max_iter: int,
) -> tuple[float, float, float, float, float, float, float]:
    """Fit `[x0, y0, photons, background, sigma_x, sigma_y]` and return reduced chi2."""
    h, w = img.shape
    yy_grid, xx_grid = np.mgrid[0:h, 0:w]
    xx = xx_grid.ravel().astype(np.float64)
    yy = yy_grid.ravel().astype(np.float64)
    y_obs = img.ravel().astype(np.float64)
    y_pos = np.maximum(y_obs, 0.0)

    x0, y0, n0, b0 = _estimate_patch_init(img, initial_sigma)
    max_sigma = max(float(max(h, w)), 5.0 * float(initial_sigma))
    allow_neg_bg = method == "lsq"
    theta = _clamp_theta(
        np.array([x0, y0, n0, b0, float(initial_sigma), float(initial_sigma)], dtype=np.float64),
        w,
        h,
        max_sigma,
        allow_neg_bg,
    )

    if method == "wlsq":
        w_fixed = 1.0 / np.maximum(y_obs, 1.0)
    else:
        w_fixed = np.ones_like(y_obs)

    def _objective(th: np.ndarray) -> float:
        m_val, _ = _eval_gaussian_and_jac(xx, yy, th)
        if method == "mle":
            m_safe = np.maximum(m_val, 1e-9)
            pos = y_pos > 0.0
            dev = np.where(
                pos,
                m_safe - y_pos - y_pos * np.log(m_safe / np.maximum(y_pos, 1e-12)),
                m_safe,
            )
            return 2.0 * float(np.sum(dev))
        res = m_val - y_obs
        return 0.5 * float(np.sum(w_fixed * res * res))

    cur_obj = _objective(theta)
    lam = 1e-3

    for _ in range(max_iter):
        model, jac = _eval_gaussian_and_jac(xx, yy, theta)
        if method == "mle":
            m_safe = np.maximum(model, 1e-9)
            weights = 1.0 / m_safe
            res = m_safe - y_pos
        else:
            weights = w_fixed
            res = model - y_obs

        jw = jac * weights[:, None]
        hess = jac.T @ jw
        grad = jw.T @ res
        diag_h = np.maximum(np.diag(hess), 1e-6)

        accepted = False
        for _attempt in range(12):
            lhs = hess + lam * np.diag(diag_h)
            try:
                step = -np.linalg.solve(lhs, grad)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            if not np.all(np.isfinite(step)):
                lam *= 10.0
                continue
            cand = _clamp_theta(theta + step, w, h, max_sigma, allow_neg_bg)
            cand_obj = _objective(cand)
            if cand_obj < cur_obj:
                rel_imp = (cur_obj - cand_obj) / max(cur_obj, 1.0)
                step_norm = float(np.max(np.abs(cand - theta)))
                theta = cand
                cur_obj = cand_obj
                lam = max(lam * 0.3, 1e-9)
                accepted = True
                if step_norm < 1e-6 or rel_imp < 1e-9:
                    accepted = False
                    return _finalize_fit(img, xx, yy, y_obs, theta)
                break
            lam = min(lam * 10.0, 1e12)

        if not accepted:
            break

    return _finalize_fit(img, xx, yy, y_obs, theta)


def _finalize_fit(
    img: np.ndarray,
    xx: np.ndarray,
    yy: np.ndarray,
    y_obs: np.ndarray,
    theta: np.ndarray,
) -> tuple[float, float, float, float, float, float, float]:
    model, _ = _eval_gaussian_and_jac(xx, yy, theta)
    dof = max(img.size - 6, 1)
    chi2_red = float(np.sum(((y_obs - model) ** 2) / np.maximum(model, 1.0))) / float(dof)
    return (
        float(theta[0]),
        float(theta[1]),
        float(theta[2]),
        float(theta[3]),
        float(theta[4]),
        float(theta[5]),
        chi2_red,
    )


def _smooth_3x3_box(arr: np.ndarray) -> np.ndarray:
    """3x3 uniform box smoothing for stabilizing radial symmetry weights."""
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return arr.copy()
    padded = np.pad(arr, 1, mode="edge")
    acc = np.zeros_like(arr, dtype=np.float64)
    h, w = arr.shape
    for dy in range(3):
        for dx in range(3):
            acc += padded[dy : dy + h, dx : dx + w]
    return acc / 9.0


def _solve_radial_lines(
    nx: np.ndarray,
    ny: np.ndarray,
    xk: np.ndarray,
    yk: np.ndarray,
    weights: np.ndarray,
) -> tuple[float, float] | None:
    """Weighted least-squares intersection of radial gradient lines."""
    c_val = nx * xk + ny * yk
    a00 = float(np.sum(weights * nx * nx))
    a01 = float(np.sum(weights * nx * ny))
    a11 = float(np.sum(weights * ny * ny))
    b0 = float(np.sum(weights * nx * c_val))
    b1 = float(np.sum(weights * ny * c_val))
    det = a00 * a11 - a01 * a01
    if abs(det) <= 1e-18 or not math.isfinite(det):
        return None
    x_est = (a11 * b0 - a01 * b1) / det
    y_est = (a00 * b1 - a01 * b0) / det
    if not (math.isfinite(x_est) and math.isfinite(y_est)):
        return None
    return x_est, y_est


def _fit_radial_symmetry_2d(
    img: np.ndarray,
    initial_sigma: float,
) -> tuple[float, float, float, float, float, float, float]:
    """Parthasarathy (2012) closed-form radial symmetry gradient-intersection estimator."""
    h, w = img.shape
    x_init, y_init, _, bg = _estimate_patch_init(img, initial_sigma)

    # Half-pixel grid coordinates (j + 0.5, i + 0.5)
    du = _smooth_3x3_box(img[1:, 1:] - img[:-1, :-1])
    dv = _smooth_3x3_box(img[1:, :-1] - img[:-1, 1:])
    gx = du - dv
    gy = du + dv

    mag2 = gx * gx + gy * gy
    mag2_smooth = _smooth_3x3_box(mag2)
    grad_norm = np.sqrt(mag2)

    valid = grad_norm > 1e-12
    x0, y0 = x_init, y_init
    if np.any(valid):
        iy_g, ix_g = np.mgrid[0 : h - 1, 0 : w - 1]
        xk = ix_g.astype(np.float64) + 0.5
        yk = iy_g.astype(np.float64) + 0.5

        nx = np.zeros_like(gx)
        ny = np.zeros_like(gy)
        nx[valid] = -gy[valid] / grad_norm[valid]
        ny[valid] = gx[valid] / grad_norm[valid]

        w1 = np.where(valid, mag2_smooth, 0.0)
        p1 = _solve_radial_lines(nx, ny, xk, yk, w1)
        if p1 is not None:
            xc1, yc1 = p1
            dist = np.hypot(xk - xc1, yk - yc1)
            w2 = np.where(valid, mag2_smooth / np.maximum(dist, 0.5), 0.0)
            p2 = _solve_radial_lines(nx, ny, xk, yk, w2)
            if p2 is not None:
                x0, y0 = p2
            else:
                x0, y0 = xc1, yc1

    x0 = max(0.0, min(float(w) - 1e-6, float(x0)))
    y0 = max(0.0, min(float(h) - 1e-6, float(y0)))

    # Estimate sigma_x, sigma_y via squared-intensity-weighted second moments
    yy_grid, xx_grid = np.mgrid[0:h, 0:w]
    net = np.maximum(img - bg, 0.0)
    w_sig = net * net
    sum_ws = float(np.sum(w_sig))
    max_sigma = max(float(max(h, w)), 5.0 * float(initial_sigma))
    if sum_ws > 1e-12:
        var_x = 2.0 * float(np.sum(w_sig * (xx_grid - x0) ** 2) / sum_ws)
        var_y = 2.0 * float(np.sum(w_sig * (yy_grid - y0) ** 2) / sum_ws)
        sx = max(0.3, min(max_sigma, math.sqrt(max(var_x, 0.09))))
        sy = max(0.3, min(max_sigma, math.sqrt(max(var_y, 0.09))))
    else:
        sx = float(initial_sigma)
        sy = float(initial_sigma)

    # Closed-form linear least squares for (photons, background) given (x0, y0, sx, sy)
    g_unit = (1.0 / (2.0 * math.pi * sx * sy)) * np.exp(
        -0.5 * (((xx_grid - x0) / sx) ** 2 + ((yy_grid - y0) / sy) ** 2)
    )
    g_flat = g_unit.ravel()
    y_flat = img.ravel()
    design = np.column_stack([g_flat, np.ones_like(g_flat)])
    coef, _, _, _ = np.linalg.lstsq(design, y_flat, rcond=None)
    photons = max(float(coef[0]), 1e-6)
    bg_fit = max(float(coef[1]), 0.0)
    model = bg_fit + photons * g_flat
    dof = max(img.size - 6, 1)
    chi2_red = float(np.sum(((y_flat - model) ** 2) / np.maximum(model, 1.0))) / float(dof)
    return x0, y0, photons, bg_fit, sx, sy, chi2_red


def fit_gaussian_emitter_2d(
    patch: np.ndarray,
    *,
    initial_sigma: float = 1.3,
    method: str = "lsq",
    pixel_size: float = 1.0,
    gain: float = 1.0,
    offset: float = 0.0,
    max_iter: int = 30,
    frame: int = 0,
) -> Emitter:
    """Fit a 2D Gaussian PSF to a single ROI `patch` and return an `Emitter`."""
    arr = np.asarray(patch, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 3 or arr.shape[1] < 3:
        raise ValueError(
            f"patch must be a 2D array with shape >= (3, 3); got {arr.shape}"
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError("patch contains non-finite values")

    init_sig = _validate_positive_finite(initial_sigma, "initial_sigma")
    method_norm = _validate_fit_method(method)
    px = _validate_positive_finite(pixel_size, "pixel_size")
    gain_val = _validate_positive_finite(gain, "gain")
    offset_val = _validate_finite(offset, "offset")
    max_it = int(max_iter)
    if max_it < 1:
        raise ValueError(f"max_iter must be >= 1; got {max_iter!r}")
    frame_idx = int(frame)
    if frame_idx < 0:
        raise ValueError(f"frame must be >= 0; got {frame!r}")

    phot_patch = (arr - offset_val) / gain_val

    if method_norm == "radial_symmetry":
        x0, y0, photons, bg, sx, sy, chi2_red = _fit_radial_symmetry_2d(
            phot_patch, init_sig
        )
    else:
        x0, y0, photons, bg, sx, sy, chi2_red = _fit_lm_2d(
            phot_patch, init_sig, method_norm, max_it
        )

    uncertainty = _compute_crlb_uncertainty(photons, bg, sx, sy, px, method=method_norm)

    # Jacobian identifiability guard: a degenerate (flat or near-flat) patch leaves
    # the 6-parameter model unidentifiable, so the converged Jacobian is singular and
    # the CRLB above would report a spuriously small finite uncertainty.
    yy_g, xx_g = np.mgrid[0:phot_patch.shape[0], 0:phot_patch.shape[1]].astype(np.float64)
    yy, xx = yy_g.ravel(), xx_g.ravel()
    theta = np.array(
        [x0, y0, max(photons, 1e-6), max(bg, 0.0), max(sx, 1e-3), max(sy, 1e-3)],
        dtype=np.float64,
    )
    _, jac = _eval_gaussian_and_jac(xx, yy, theta)
    try:
        # `J^T J` is the (Gauss-Newton) information matrix the CRLB inverts, so its
        # conditioning - not that of `J` - is the identifiability measure here.
        cond = float(np.linalg.cond(jac.T @ jac))
    except np.linalg.LinAlgError:
        cond = float("inf")
    if not math.isfinite(cond) or cond > 1e12:
        uncertainty = float("inf")

    peak_amp = photons / (2.0 * math.pi * sx * sy)
    bg_noise = math.sqrt(max(bg, 1.0))
    snr = peak_amp / bg_noise

    return Emitter(
        frame=frame_idx,
        x=float(x0),
        y=float(y0),
        photons=float(photons),
        background=float(bg),
        sigma_x=float(sx),
        sigma_y=float(sy),
        uncertainty_xy=float(uncertainty),
        snr=float(snr),
        chi_squared=float(chi2_red),
        detections=1,
    )


# ---------------------------------------------------------------------------
# Multi-frame emitter detection & localization
# ---------------------------------------------------------------------------


def _localize_frame(
    frame_arr: np.ndarray,
    *,
    frame_idx: int,
    sigma_psf: float,
    threshold: float | None,
    threshold_factor: float,
    fit_radius: int,
    method: str,
    pixel_size: float,
    gain: float,
    offset: float,
) -> list[Emitter]:
    h, w = frame_arr.shape
    if h < 3 or w < 3:
        return []
    if float(np.ptp(frame_arr)) == 0.0:
        return []

    phot_img = (frame_arr - offset) / gain
    dog = _dog_bandpass_2d(phot_img, sigma_psf)
    max_dog = float(np.max(dog))
    if max_dog <= 0.0:
        return []

    if threshold is not None:
        thr_eff = float(threshold)
    else:
        med = float(np.median(dog))
        mad = float(np.median(np.abs(dog - med)))
        sigma_mad = 1.4826 * mad
        if sigma_mad > 1e-9:
            thr_eff = med + threshold_factor * sigma_mad
        else:
            thr_eff = 1e-4 * max_dog

    if max_dog < thr_eff:
        return []

    # 3x3 non-maximum suppression
    padded = np.pad(dog, 1, mode="constant", constant_values=-np.inf)
    is_max = dog >= thr_eff
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            is_max &= dog >= padded[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]

    coords = np.argwhere(is_max)
    if len(coords) == 0:
        return []

    candidates: list[tuple[float, int, int]] = [
        (float(dog[int(r), int(c)]), int(r), int(c)) for r, c in coords
    ]
    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

    min_sep_sq = max(1.0, float(sigma_psf)) ** 2
    kept_peaks: list[tuple[int, int]] = []
    boxes: list[tuple[int, int, int, int]] = []

    for _resp, cy, cx in candidates:
        too_close = False
        for ky, kx in kept_peaks:
            dy = cy - ky
            dx = cx - kx
            if dy * dy + dx * dx < min_sep_sq:
                too_close = True
                break
        if too_close:
            continue
        kept_peaks.append((cy, cx))

        y0 = max(0, cy - fit_radius)
        y1 = min(h, cy + fit_radius + 1)
        x0 = max(0, cx - fit_radius)
        x1 = min(w, cx + fit_radius + 1)
        if y1 - y0 < 3:
            y0 = max(0, min(h - 3, y0))
            y1 = y0 + 3
        if x1 - x0 < 3:
            x0 = max(0, min(w - 3, x0))
            x1 = x0 + 3
        boxes.append((y0, y1, x0, x1))

    emitters: list[Emitter] = []
    by_shape: dict[tuple[int, int], list[tuple[int, int, int, int]]] = {}
    for box in boxes:
        y0, y1, x0, x1 = box
        by_shape.setdefault((y1 - y0, x1 - x0), []).append(box)

    for (ph, pw), shape_boxes in by_shape.items():
        if method in ("lsq", "wlsq", "mle") and len(shape_boxes) >= 2:
            patches = np.empty((len(shape_boxes), ph, pw), dtype=np.float64)
            for idx_b, (y0, y1, x0, x1) in enumerate(shape_boxes):
                patches[idx_b] = phot_img[y0:y1, x0:x1]
            if np.all(np.isfinite(patches)):
                theta_b, chi2_b, singular_b = _fit_lm_2d_batch(patches, sigma_psf, method, 30)
                for idx_b, (y0, _y1, x0, _x1) in enumerate(shape_boxes):
                    x_loc = float(theta_b[idx_b, 0])
                    y_loc = float(theta_b[idx_b, 1])
                    photons = float(theta_b[idx_b, 2])
                    bg = float(theta_b[idx_b, 3])
                    sx = float(theta_b[idx_b, 4])
                    sy = float(theta_b[idx_b, 5])
                    chi2_red = float(chi2_b[idx_b])
                    if bool(singular_b[idx_b]):
                        uncertainty = float("inf")
                    else:
                        uncertainty = _compute_crlb_uncertainty(
                            photons, bg, sx, sy, pixel_size, method=method
                        )
                    peak_amp = photons / (2.0 * math.pi * sx * sy)
                    snr = peak_amp / math.sqrt(max(bg, 1.0))
                    emitters.append(
                        Emitter(
                            frame=frame_idx,
                            x=float(x0) + x_loc,
                            y=float(y0) + y_loc,
                            photons=photons,
                            background=bg,
                            sigma_x=sx,
                            sigma_y=sy,
                            uncertainty_xy=float(uncertainty),
                            snr=float(snr),
                            chi_squared=chi2_red,
                            detections=1,
                        )
                    )
                continue

        for y0, y1, x0, x1 in shape_boxes:
            patch = frame_arr[y0:y1, x0:x1]
            em = fit_gaussian_emitter_2d(
                patch,
                initial_sigma=sigma_psf,
                method=method,
                pixel_size=pixel_size,
                gain=gain,
                offset=offset,
                frame=frame_idx,
            )
            emitters.append(
                Emitter(
                    frame=frame_idx,
                    x=float(x0) + em.x,
                    y=float(y0) + em.y,
                    photons=em.photons,
                    background=em.background,
                    sigma_x=em.sigma_x,
                    sigma_y=em.sigma_y,
                    uncertainty_xy=em.uncertainty_xy,
                    snr=em.snr,
                    chi_squared=em.chi_squared,
                    detections=1,
                )
            )

    emitters.sort(key=lambda e: (e.frame, e.y, e.x))
    return emitters


def localize_emitters(
    data: np.ndarray | ImagePlus,
    *,
    sigma_psf: float = 1.3,
    threshold: float | None = None,
    threshold_factor: float = 3.0,
    fit_radius: int = 3,
    method: str = "lsq",
    pixel_size: float | None = None,
    gain: float = 1.0,
    offset: float = 0.0,
) -> list[Emitter]:
    """Detect and fit sub-pixel emitters across a 2D image, 3D stack, or `ImagePlus`."""
    sig_psf = _validate_positive_finite(sigma_psf, "sigma_psf")
    if threshold is not None:
        thr_val: float | None = _validate_nonnegative_finite(threshold, "threshold")
    else:
        thr_val = None
    thr_factor = _validate_positive_finite(threshold_factor, "threshold_factor")
    rad = int(fit_radius)
    if rad < 1:
        raise ValueError(f"fit_radius must be >= 1; got {fit_radius!r}")
    method_norm = _validate_fit_method(method)
    gain_val = _validate_positive_finite(gain, "gain")
    offset_val = _validate_finite(offset, "offset")

    if pixel_size is None:
        if isinstance(data, ImagePlus):
            cal = data.calibration
            if cal.scaled() and math.isfinite(cal.pixel_width) and cal.pixel_width > 0.0:
                px = float(cal.pixel_width)
            else:
                px = 1.0
        else:
            px = 1.0
    else:
        px = _validate_positive_finite(pixel_size, "pixel_size")

    frames = _extract_frames_2d(data)
    all_emitters: list[Emitter] = []
    for frame_idx, frame_arr in enumerate(frames):
        all_emitters.extend(
            _localize_frame(
                frame_arr,
                frame_idx=frame_idx,
                sigma_psf=sig_psf,
                threshold=thr_val,
                threshold_factor=thr_factor,
                fit_radius=rad,
                method=method_norm,
                pixel_size=px,
                gain=gain_val,
                offset=offset_val,
            )
        )
    return all_emitters


# ---------------------------------------------------------------------------
# Blinking emitter merging
# ---------------------------------------------------------------------------


def _combine_emitter_group(members: list[Emitter]) -> Emitter:
    if len(members) == 1:
        m = members[0]
        return Emitter(
            frame=int(m.frame),
            x=float(m.x),
            y=float(m.y),
            photons=float(m.photons),
            background=float(m.background),
            sigma_x=float(m.sigma_x),
            sigma_y=float(m.sigma_y),
            uncertainty_xy=float(m.uncertainty_xy),
            snr=float(m.snr),
            chi_squared=float(m.chi_squared),
            detections=int(m.detections),
            z=float(m.z),
            uncertainty_z=(
                float(m.uncertainty_z) if m.uncertainty_z is not None else None
            ),
        )

    weights = [max(float(m.photons), 0.0) for m in members]
    sum_w = sum(weights)
    if sum_w > 0.0:
        x_val = sum(w * m.x for w, m in zip(weights, members, strict=False)) / sum_w
        y_val = sum(w * m.y for w, m in zip(weights, members, strict=False)) / sum_w
        z_val = sum(w * float(m.z) for w, m in zip(weights, members, strict=False)) / sum_w
        bg_val = sum(w * m.background for w, m in zip(weights, members, strict=False)) / sum_w
        sx_val = sum(w * m.sigma_x for w, m in zip(weights, members, strict=False)) / sum_w
        sy_val = sum(w * m.sigma_y for w, m in zip(weights, members, strict=False)) / sum_w
        chi2_val = sum(w * m.chi_squared for w, m in zip(weights, members, strict=False)) / sum_w
    else:
        n_m = float(len(members))
        x_val = sum(m.x for m in members) / n_m
        y_val = sum(m.y for m in members) / n_m
        z_val = sum(float(m.z) for m in members) / n_m
        bg_val = sum(m.background for m in members) / n_m
        sx_val = sum(m.sigma_x for m in members) / n_m
        sy_val = sum(m.sigma_y for m in members) / n_m
        chi2_val = sum(m.chi_squared for m in members) / n_m

    phot_sum = sum(float(m.photons) for m in members)
    inv_var = sum(1.0 / (max(float(m.uncertainty_xy), 1e-12) ** 2) for m in members)
    if inv_var <= 0.0 or not all(math.isfinite(float(m.uncertainty_xy)) for m in members):
        unc_comb = float("inf")
    else:
        unc_comb = 1.0 / math.sqrt(max(inv_var, 1e-24))

    uz_vals = [m.uncertainty_z for m in members if m.uncertainty_z is not None]
    unc_z_comb: float | None
    if not uz_vals:
        unc_z_comb = None
    elif not all(math.isfinite(float(u)) for u in uz_vals):
        unc_z_comb = float("inf")
    else:
        inv_var_z = sum(1.0 / (max(float(u), 1e-12) ** 2) for u in uz_vals)
        unc_z_comb = (
            1.0 / math.sqrt(max(inv_var_z, 1e-24)) if inv_var_z > 0.0 else float("inf")
        )

    snr_comb = math.sqrt(sum(float(m.snr) ** 2 for m in members))
    first_frame = min(int(m.frame) for m in members)
    det_count = sum(max(1, int(m.detections)) for m in members)

    return Emitter(
        frame=first_frame,
        x=float(x_val),
        y=float(y_val),
        photons=float(phot_sum),
        background=float(bg_val),
        sigma_x=float(sx_val),
        sigma_y=float(sy_val),
        uncertainty_xy=float(unc_comb),
        snr=float(snr_comb),
        chi_squared=float(chi2_val),
        detections=det_count,
        z=float(z_val),
        uncertainty_z=unc_z_comb,
    )


def merge_blinking_emitters(
    emitters: Sequence[Emitter],
    *,
    max_distance: float = 1.0,
    max_off_frames: int = 1,
) -> list[Emitter]:
    """Merge multi-frame blinking detections within `max_distance` and `max_off_frames`."""
    max_dist = _validate_nonnegative_finite(max_distance, "max_distance")
    off_frames = int(max_off_frames)
    if off_frames < 0:
        raise ValueError(f"max_off_frames must be >= 0; got {max_off_frames!r}")

    if not emitters:
        return []

    by_frame: dict[int, list[Emitter]] = {}
    for em in emitters:
        by_frame.setdefault(int(em.frame), []).append(em)

    max_dt = off_frames + 1
    max_dist_sq = max_dist * max_dist

    # Each cluster: [last_frame, cx, cy, total_weight, list_of_members]
    clusters: list[list[Any]] = []
    active_indices: list[int] = []

    for frame_idx in sorted(by_frame):
        frame_ems = sorted(by_frame[frame_idx], key=lambda e: (e.y, e.x))
        eligible = [
            c_idx
            for c_idx in active_indices
            if 1 <= frame_idx - int(clusters[c_idx][0]) <= max_dt
        ]

        # Greedy closest-pair assignment so each cluster links at most one detection per frame
        pairs: list[tuple[float, int, int]] = []
        for e_i, em in enumerate(frame_ems):
            for c_idx in eligible:
                cx = float(clusters[c_idx][1])
                cy = float(clusters[c_idx][2])
                dx = float(em.x) - cx
                dy = float(em.y) - cy
                d2 = dx * dx + dy * dy
                if d2 <= max_dist_sq:
                    pairs.append((d2, e_i, c_idx))
        pairs.sort(key=lambda item: item[0])

        matched_e: set[int] = set()
        matched_c: set[int] = set()
        for _d2, e_i, c_idx in pairs:
            if e_i in matched_e or c_idx in matched_c:
                continue
            matched_e.add(e_i)
            matched_c.add(c_idx)
            em = frame_ems[e_i]
            cl = clusters[c_idx]
            members: list[Emitter] = cl[4]  # type: ignore[assignment]
            members.append(em)
            w_prev = float(cl[3])
            w_new = max(float(em.photons), 0.0)
            w_tot = w_prev + w_new
            if w_tot > 0.0:
                cl[1] = (w_prev * float(cl[1]) + w_new * float(em.x)) / w_tot
                cl[2] = (w_prev * float(cl[2]) + w_new * float(em.y)) / w_tot
            else:
                n_m = float(len(members))
                cl[1] = sum(float(m.x) for m in members) / n_m
                cl[2] = sum(float(m.y) for m in members) / n_m
            cl[3] = w_tot
            cl[0] = frame_idx

        for e_i, em in enumerate(frame_ems):
            if e_i not in matched_e:
                new_idx = len(clusters)
                clusters.append(
                    [
                        frame_idx,
                        float(em.x),
                        float(em.y),
                        max(float(em.photons), 0.0),
                        [em],
                    ]
                )
                active_indices.append(new_idx)

        # Prune clusters too old to match future frames
        active_indices = [
            c_idx for c_idx in active_indices if frame_idx - int(clusters[c_idx][0]) < max_dt
        ]

    merged = [_combine_emitter_group(cl[4]) for cl in clusters]  # type: ignore[arg-type]
    merged.sort(key=lambda e: (e.frame, e.y, e.x))
    return merged


# ---------------------------------------------------------------------------
# Redundant Cross-Correlation (RCC) drift correction
# ---------------------------------------------------------------------------


def _build_bin_histogram(
    ems: list[Emitter],
    x_min: float,
    y_min: float,
    grid_h: int,
    grid_w: int,
    pixel_size_hist: float,
) -> np.ndarray:
    """Bilinearly splat emitter coordinates into a 2D float64 density histogram."""
    hist = np.zeros((grid_h, grid_w), dtype=np.float64)
    for em in ems:
        fx = (float(em.x) - x_min) / pixel_size_hist
        fy = (float(em.y) - y_min) / pixel_size_hist
        ix0 = int(math.floor(fx))
        iy0 = int(math.floor(fy))
        wx = fx - ix0
        wy = fy - iy0
        for dy, wy_f in ((0, 1.0 - wy), (1, wy)):
            iy = iy0 + dy
            if 0 <= iy < grid_h:
                for dx, wx_f in ((0, 1.0 - wx), (1, wx)):
                    ix = ix0 + dx
                    if 0 <= ix < grid_w:
                        hist[iy, ix] += wy_f * wx_f
    return _gaussian_smooth_2d(hist, 1.0)


def _subpixel_peak_1d(fm: float, f0: float, fp: float) -> float:
    denom = 2.0 * (fm - 2.0 * f0 + fp)
    if denom == 0.0 or not math.isfinite(denom):
        return 0.0
    delta = (fm - fp) / denom
    if not math.isfinite(delta):
        return 0.0
    return max(-0.5, min(0.5, delta))


def _cross_corr_shift_2d(
    fft_i_conj: np.ndarray,
    fft_j: np.ndarray,
    max_lag_bins: int,
    pixel_size_hist: float,
) -> tuple[float, float]:
    """Estimate `(dx, dy)` shift of bin `j` relative to bin `i` within `max_lag_bins`."""
    cc = np.fft.fftshift(np.real(np.fft.ifft2(fft_j * fft_i_conj)))
    h, w = cc.shape
    cy = h // 2
    cx = w // 2
    y0 = max(0, cy - max_lag_bins)
    y1 = min(h, cy + max_lag_bins + 1)
    x0 = max(0, cx - max_lag_bins)
    x1 = min(w, cx + max_lag_bins + 1)

    win = cc[y0:y1, x0:x1]
    if win.size == 0:
        return 0.0, 0.0
    flat_idx = int(np.argmax(win))
    wy, wx = divmod(flat_idx, win.shape[1])
    py = y0 + wy
    px = x0 + wx

    dy_sub = 0.0
    dx_sub = 0.0
    if 0 < py < h - 1:
        dy_sub = _subpixel_peak_1d(
            float(cc[py - 1, px]), float(cc[py, px]), float(cc[py + 1, px])
        )
    if 0 < px < w - 1:
        dx_sub = _subpixel_peak_1d(
            float(cc[py, px - 1]), float(cc[py, px]), float(cc[py, px + 1])
        )

    shift_x = (float(px - cx) + dx_sub) * pixel_size_hist
    shift_y = (float(py - cy) + dy_sub) * pixel_size_hist
    return shift_x, shift_y


def _interpolate_drift_curve(
    bin_centers: np.ndarray,
    bin_vals: np.ndarray,
    n_frames: int,
) -> np.ndarray:
    """Piecewise-linear interpolation with linear endpoint extrapolation."""
    frames = np.arange(n_frames, dtype=np.float64)
    if len(bin_centers) == 1:
        return np.full(n_frames, float(bin_vals[0]), dtype=np.float64)

    out = np.interp(frames, bin_centers, bin_vals)
    # Extrapolate left of first bin center
    left_mask = frames < bin_centers[0]
    if np.any(left_mask):
        dt_l = bin_centers[1] - bin_centers[0]
        slope_l = (bin_vals[1] - bin_vals[0]) / dt_l if dt_l > 0.0 else 0.0
        out[left_mask] = bin_vals[0] + slope_l * (frames[left_mask] - bin_centers[0])

    # Extrapolate right of last bin center
    right_mask = frames > bin_centers[-1]
    if np.any(right_mask):
        dt_r = bin_centers[-1] - bin_centers[-2]
        slope_r = (bin_vals[-1] - bin_vals[-2]) / dt_r if dt_r > 0.0 else 0.0
        out[right_mask] = bin_vals[-1] + slope_r * (frames[right_mask] - bin_centers[-1])

    return out


def correct_smlm_drift(
    emitters: Sequence[Emitter],
    *,
    n_bins: int = 5,
    pixel_size_hist: float = 0.25,
    max_shift: float = 10.0,
) -> tuple[list[Emitter], np.ndarray]:
    """Estimate and remove lateral stage drift via Redundant Cross-Correlation (RCC)."""
    n_bins_int = int(n_bins)
    if n_bins_int < 2:
        raise ValueError(f"n_bins must be >= 2; got {n_bins!r}")
    px_hist = _validate_positive_finite(pixel_size_hist, "pixel_size_hist")
    max_sh = _validate_positive_finite(max_shift, "max_shift")

    if not emitters:
        return [], np.zeros((0, 2), dtype=np.float64)

    min_frame = min(int(em.frame) for em in emitters)
    if min_frame < 0:
        raise ValueError(f"Emitter frames must be >= 0; got {min_frame!r}")
    max_frame = max(int(em.frame) for em in emitters)
    n_frames = max_frame + 1

    unique_frames = sorted({int(em.frame) for em in emitters})
    if len(unique_frames) < 2:
        copied = [
            Emitter(
                frame=int(em.frame),
                x=float(em.x),
                y=float(em.y),
                photons=float(em.photons),
                background=float(em.background),
                sigma_x=float(em.sigma_x),
                sigma_y=float(em.sigma_y),
                uncertainty_xy=float(em.uncertainty_xy),
                snr=float(em.snr),
                chi_squared=float(em.chi_squared),
                detections=int(em.detections),
                z=float(em.z),
                uncertainty_z=(
                    float(em.uncertainty_z) if em.uncertainty_z is not None else None
                ),
            )
            for em in emitters
        ]
        return copied, np.zeros((n_frames, 2), dtype=np.float64)

    eff_bins = min(n_bins_int, len(unique_frames))
    frame_groups = np.array_split(np.array(unique_frames, dtype=np.int64), eff_bins)
    bin_lists: list[list[Emitter]] = []
    bin_centers_list: list[float] = []

    frame_to_ems: dict[int, list[Emitter]] = {}
    for em in emitters:
        frame_to_ems.setdefault(int(em.frame), []).append(em)

    for grp in frame_groups:
        grp_ems: list[Emitter] = []
        for f in grp:
            grp_ems.extend(frame_to_ems.get(int(f), []))
        if grp_ems:
            bin_lists.append(grp_ems)
            bin_centers_list.append(float(np.mean(grp)))

    b_count = len(bin_lists)
    if b_count < 2:
        copied = [
            Emitter(
                frame=int(em.frame),
                x=float(em.x),
                y=float(em.y),
                photons=float(em.photons),
                background=float(em.background),
                sigma_x=float(em.sigma_x),
                sigma_y=float(em.sigma_y),
                uncertainty_xy=float(em.uncertainty_xy),
                snr=float(em.snr),
                chi_squared=float(em.chi_squared),
                detections=int(em.detections),
                z=float(em.z),
                uncertainty_z=(
                    float(em.uncertainty_z) if em.uncertainty_z is not None else None
                ),
            )
            for em in emitters
        ]
        return copied, np.zeros((n_frames, 2), dtype=np.float64)

    xs = [float(em.x) for em in emitters]
    ys = [float(em.y) for em in emitters]
    if not all(math.isfinite(v) for v in xs) or not all(math.isfinite(v) for v in ys):
        raise ValueError("emitter coordinates must be finite")
    pad_spatial = max_sh + 4.0 * px_hist
    x_min = min(xs) - pad_spatial
    x_max = max(xs) + pad_spatial
    y_min = min(ys) - pad_spatial
    y_max = max(ys) + pad_spatial

    grid_w = max(8, int(math.ceil((x_max - x_min) / px_hist)) + 1)
    grid_h = max(8, int(math.ceil((y_max - y_min) / px_hist)) + 1)

    ffts: list[np.ndarray] = []
    for grp_ems in bin_lists:
        hist = _build_bin_histogram(grp_ems, x_min, y_min, grid_h, grid_w, px_hist)
        hist -= float(np.mean(hist))
        ffts.append(np.fft.fft2(hist))

    max_lag_bins = max(1, int(math.ceil(max_sh / px_hist)))
    pair_rows: list[tuple[int, int]] = []
    dx_meas: list[float] = []
    dy_meas: list[float] = []

    for i in range(b_count - 1):
        fft_i_conj = np.conj(ffts[i])
        for j in range(i + 1, b_count):
            sx_ij, sy_ij = _cross_corr_shift_2d(
                fft_i_conj, ffts[j], max_lag_bins, px_hist
            )
            pair_rows.append((i, j))
            dx_meas.append(sx_ij)
            dy_meas.append(sy_ij)

    n_pairs = len(pair_rows)
    design = np.zeros((n_pairs + 1, b_count), dtype=np.float64)
    rhs_x = np.zeros(n_pairs + 1, dtype=np.float64)
    rhs_y = np.zeros(n_pairs + 1, dtype=np.float64)
    for row_idx, (i, j) in enumerate(pair_rows):
        design[row_idx, j] = 1.0
        design[row_idx, i] = -1.0
        rhs_x[row_idx] = dx_meas[row_idx]
        rhs_y[row_idx] = dy_meas[row_idx]
    # Anchor bin 0 gauge
    design[n_pairs, 0] = 1.0

    bin_dx, _, _, _ = np.linalg.lstsq(design, rhs_x, rcond=None)
    bin_dy, _, _, _ = np.linalg.lstsq(design, rhs_y, rcond=None)

    # One-step outlier pruning when enough redundant pairs exist
    if n_pairs >= b_count + 2:
        res_mag = np.hypot(
            design[:n_pairs] @ bin_dx - rhs_x[:n_pairs],
            design[:n_pairs] @ bin_dy - rhs_y[:n_pairs],
        )
        med_res = float(np.median(res_mag))
        thr_res = max(2.5 * med_res, 0.5)
        keep = res_mag <= thr_res
        if int(np.sum(keep)) >= b_count - 1 and not np.all(keep):
            kept_design = np.vstack([design[:n_pairs][keep], design[n_pairs : n_pairs + 1]])
            kept_rx = np.concatenate([rhs_x[:n_pairs][keep], rhs_x[n_pairs : n_pairs + 1]])
            kept_ry = np.concatenate([rhs_y[:n_pairs][keep], rhs_y[n_pairs : n_pairs + 1]])
            if np.linalg.matrix_rank(kept_design) == b_count:
                bin_dx, _, _, _ = np.linalg.lstsq(kept_design, kept_rx, rcond=None)
                bin_dy, _, _, _ = np.linalg.lstsq(kept_design, kept_ry, rcond=None)

    bin_centers = np.asarray(bin_centers_list, dtype=np.float64)
    drift_x = _interpolate_drift_curve(bin_centers, bin_dx, n_frames)
    drift_y = _interpolate_drift_curve(bin_centers, bin_dy, n_frames)

    # Reference frame 0 has zero drift
    drift_x -= drift_x[0]
    drift_y -= drift_y[0]
    drift_xy = np.column_stack([drift_x, drift_y])

    corrected: list[Emitter] = []
    for em in emitters:
        fr = int(em.frame)
        corrected.append(
            Emitter(
                frame=fr,
                x=float(em.x) - float(drift_xy[fr, 0]),
                y=float(em.y) - float(drift_xy[fr, 1]),
                photons=float(em.photons),
                background=float(em.background),
                sigma_x=float(em.sigma_x),
                sigma_y=float(em.sigma_y),
                uncertainty_xy=float(em.uncertainty_xy),
                snr=float(em.snr),
                chi_squared=float(em.chi_squared),
                detections=int(em.detections),
                z=float(em.z),
                uncertainty_z=(
                    float(em.uncertainty_z) if em.uncertainty_z is not None else None
                ),
            )
        )

    return corrected, drift_xy


# ---------------------------------------------------------------------------
# Super-resolution rendering
# ---------------------------------------------------------------------------


def _resolve_render_shape(
    emitters: Sequence[Emitter],
    shape: tuple[int, int] | None,
    pixel_size: float,
) -> tuple[int, int]:
    if shape is not None:
        raw_shape: Any = shape
        if not isinstance(raw_shape, (tuple, list)) or len(raw_shape) != 2:
            raise ValueError(f"shape must be a 2-tuple (H, W); got {shape!r}")
        h, w = int(raw_shape[0]), int(raw_shape[1])
        if h <= 0 or w <= 0:
            raise ValueError(f"shape dimensions must be > 0; got {shape!r}")
        return h, w

    if not emitters:
        raise ValueError("emitters must be non-empty when shape is None")
    if not all(math.isfinite(float(em.x)) and math.isfinite(float(em.y)) for em in emitters):
        raise ValueError("emitter coordinates must be finite")
    max_x = max(0.0, max(float(em.x) for em in emitters))
    max_y = max(0.0, max(float(em.y) for em in emitters))
    h = max(1, int(math.ceil(max_y / pixel_size)) + 1)
    w = max(1, int(math.ceil(max_x / pixel_size)) + 1)
    return h, w


def render_superres(
    emitters: Sequence[Emitter],
    *,
    shape: tuple[int, int] | None = None,
    pixel_size: float = 0.1,
    mode: str = "gaussian",
    fixed_sigma: float | None = None,
) -> np.ndarray:
    """Render localized `emitters` into a 2D `float32` super-resolution image."""
    px = _validate_positive_finite(pixel_size, "pixel_size")
    if not isinstance(mode, str):
        raise ValueError(f"mode must be a string; got {mode!r}")
    mode_norm = mode.lower()
    if mode_norm not in _VALID_RENDER_MODES:
        raise ValueError(f"mode must be one of {_VALID_RENDER_MODES}; got {mode!r}")
    if fixed_sigma is not None:
        fixed_sig_val: float | None = _validate_positive_finite(fixed_sigma, "fixed_sigma")
    else:
        fixed_sig_val = None

    h, w = _resolve_render_shape(emitters, shape, px)
    if not all(math.isfinite(float(em.x)) and math.isfinite(float(em.y)) for em in emitters):
        raise ValueError("emitter coordinates must be finite")
    out = np.zeros((h, w), dtype=np.float64)

    if mode_norm == "histogram":
        if emitters:
            xs = np.fromiter((float(em.x) for em in emitters), dtype=np.float64, count=len(emitters))
            ys = np.fromiter((float(em.y) for em in emitters), dtype=np.float64, count=len(emitters))
            with np.errstate(invalid="ignore", over="ignore"):
                fx = np.floor(xs / px)
                fy = np.floor(ys / px)
                valid = (fy >= 0.0) & (fy < float(h)) & (fx >= 0.0) & (fx < float(w))
            if np.any(valid):
                iy = fy[valid].astype(np.intp)
                ix = fx[valid].astype(np.intp)
                np.add.at(out, (iy, ix), 1.0)
        return out.astype(np.float32)

    for em in emitters:
        cx = float(em.x) / px
        cy = float(em.y) / px
        if fixed_sig_val is not None:
            sigma_sr = max(fixed_sig_val / px, 1e-3)
        else:
            unc = float(em.uncertainty_xy)
            if not math.isfinite(unc) or unc <= 0.0:
                sigma_sr = 1.0
            else:
                sigma_sr = max(unc / px, 0.5)

        rad = max(1, int(math.ceil(4.0 * sigma_sr)))
        ux0 = int(math.floor(cx)) - rad
        ux1 = int(math.ceil(cx)) + rad + 1
        uy0 = int(math.floor(cy)) - rad
        uy1 = int(math.ceil(cy)) + rad + 1

        y0 = max(0, uy0)
        y1 = min(h, uy1)
        x0 = max(0, ux0)
        x1 = min(w, ux1)
        if y0 >= y1 or x0 >= x1:
            continue

        if rad > 4096:
            # Huge kernels: analytic 1-D normalisation avoids allocating the full support.
            full_sum_1d = math.sqrt(2.0 * math.pi) * sigma_sr * math.erf(4.0 / math.sqrt(2.0))
            if not math.isfinite(full_sum_1d) or full_sum_1d <= 0.0:
                continue
            with np.errstate(over="ignore", under="ignore"):
                fx = np.exp(-0.5 * ((np.arange(x0, x1, dtype=np.float64) - cx) / sigma_sr) ** 2)
                fy = np.exp(-0.5 * ((np.arange(y0, y1, dtype=np.float64) - cy) / sigma_sr) ** 2)
                out[y0:y1, x0:x1] += np.outer(fy / full_sum_1d, fx / full_sum_1d)
            continue

        inv_2s2 = 0.5 / (sigma_sr * sigma_sr)
        full_x = np.exp(-inv_2s2 * (np.arange(ux0, ux1, dtype=np.float64) - cx) ** 2)
        full_y = np.exp(-inv_2s2 * (np.arange(uy0, uy1, dtype=np.float64) - cy) ** 2)
        full_sum = float(np.sum(full_x)) * float(np.sum(full_y))
        if full_sum > 0.0:
            fx = full_x[x0 - ux0 : x1 - ux0]
            fy = full_y[y0 - uy0 : y1 - uy0] * (1.0 / full_sum)
            out[y0:y1, x0:x1] += np.outer(fy, fx)

    return out.astype(np.float32)


# ---------------------------------------------------------------------------
# Fourier Ring Correlation (FRC)
# ---------------------------------------------------------------------------


def _parse_frc_threshold(threshold: float | str) -> float:
    if isinstance(threshold, str):
        if threshold.strip() == "1/7":
            return 1.0 / 7.0
        try:
            val = float(threshold)
        except ValueError as exc:
            raise ValueError(f"Unsupported FRC threshold string: {threshold!r}") from exc
    else:
        val = float(threshold)
    if not math.isfinite(val) or val <= 0.0 or val >= 1.0:
        raise ValueError(f"FRC threshold must be in (0, 1); got {threshold!r}")
    return val


def _smooth_frc_curve(curve: np.ndarray) -> np.ndarray:
    """Smooth 1D FRC curve with a 5-point triangular kernel and clamp to [-1, 1]."""
    if curve.size < 3:
        return np.clip(curve.copy(), -1.0, 1.0)
    kernel = np.array([1.0, 2.0, 3.0, 2.0, 1.0], dtype=np.float64)
    kernel /= float(np.sum(kernel))
    pad = len(kernel) // 2
    padded = np.pad(curve, pad, mode="edge")
    smoothed = np.convolve(padded, kernel, mode="valid")
    return np.clip(smoothed, -1.0, 1.0)


def fourier_ring_correlation(
    source_a: Sequence[Emitter] | np.ndarray,
    source_b: Sequence[Emitter] | np.ndarray | None = None,
    *,
    pixel_size: float = 0.1,
    shape: tuple[int, int] | None = None,
    threshold: float | str = "1/7",
    seed: int = 0,
) -> FRCResult:
    """Compute Fourier Ring Correlation (FRC) curve and resolution from half-images or emitters."""
    px = _validate_positive_finite(pixel_size, "pixel_size")
    thr_val = _parse_frc_threshold(threshold)

    if source_b is None:
        if isinstance(source_a, np.ndarray):
            raise ValueError("source_b is required when source_a is a 2D image array")
        ems = list(source_a)
        if len(ems) < 2:
            raise ValueError(f"Need at least 2 emitters to split for FRC; got {len(ems)}")
        target_shape = _resolve_render_shape(ems, shape, px)
        if target_shape[0] < 8 or target_shape[1] < 8:
            target_shape = (max(8, target_shape[0]), max(8, target_shape[1]))

        rng = np.random.default_rng(int(seed))
        perm = rng.permutation(len(ems))
        half = len(ems) // 2
        ems_a = [ems[int(idx)] for idx in perm[:half]]
        ems_b = [ems[int(idx)] for idx in perm[half:]]
        img_a = render_superres(
            ems_a, shape=target_shape, pixel_size=px, mode="histogram"
        ).astype(np.float64)
        img_b = render_superres(
            ems_b, shape=target_shape, pixel_size=px, mode="histogram"
        ).astype(np.float64)
    else:
        if isinstance(source_a, np.ndarray) and isinstance(source_b, np.ndarray):
            img_a = np.asarray(source_a, dtype=np.float64)
            img_b = np.asarray(source_b, dtype=np.float64)
            if img_a.ndim != 2 or img_b.ndim != 2 or img_a.shape != img_b.shape:
                raise ValueError(
                    f"source_a and source_b must be 2D arrays with identical shapes; "
                    f"got {img_a.shape} and {img_b.shape}"
                )
            if img_a.shape[0] < 4 or img_a.shape[1] < 4:
                raise ValueError(f"FRC image dimensions must be >= 4; got {img_a.shape}")
        elif not isinstance(source_a, np.ndarray) and not isinstance(source_b, np.ndarray):
            ems_a = list(source_a)
            ems_b = list(source_b)
            if not ems_a or not ems_b:
                raise ValueError("Both emitter halves must be non-empty for FRC")
            target_shape = _resolve_render_shape(ems_a + ems_b, shape, px)
            if target_shape[0] < 8 or target_shape[1] < 8:
                target_shape = (max(8, target_shape[0]), max(8, target_shape[1]))
            img_a = render_superres(
                ems_a, shape=target_shape, pixel_size=px, mode="histogram"
            ).astype(np.float64)
            img_b = render_superres(
                ems_b, shape=target_shape, pixel_size=px, mode="histogram"
            ).astype(np.float64)
        else:
            raise ValueError("source_a and source_b must both be arrays or both be emitter sequences")

    h, w = img_a.shape
    with np.errstate(invalid="ignore", over="ignore"):
        a_zero = img_a - float(np.mean(img_a))
        b_zero = img_b - float(np.mean(img_b))

        fft_a = np.fft.fftshift(np.fft.fft2(a_zero))
        fft_b = np.fft.fftshift(np.fft.fft2(b_zero))

    fy = np.fft.fftshift(np.fft.fftfreq(h, d=px))
    fx = np.fft.fftshift(np.fft.fftfreq(w, d=px))
    q_grid = np.hypot(fy[:, None], fx[None, :])

    nyquist_freq = 1.0 / (2.0 * px)
    nyquist_res = 2.0 * px
    n_rings = max(4, min(h, w) // 2)
    edges = np.linspace(0.0, nyquist_freq, n_rings + 1)

    freqs = np.empty(n_rings, dtype=np.float64)
    frc_vals = np.zeros(n_rings, dtype=np.float64)

    cross = np.real(fft_a * np.conj(fft_b))
    pow_a = np.abs(fft_a) ** 2
    pow_b = np.abs(fft_b) ** 2

    for k in range(n_rings):
        lo = edges[k]
        hi = edges[k + 1]
        if k == 0:
            mask = (q_grid > 0.0) & (q_grid <= hi)
        else:
            mask = (q_grid > lo) & (q_grid <= hi)
        freqs[k] = 0.5 * (lo + hi)
        if not np.any(mask):
            frc_vals[k] = 0.0
            continue
        num = float(np.sum(cross[mask]))
        den = math.sqrt(float(np.sum(pow_a[mask])) * float(np.sum(pow_b[mask])))
        frc_vals[k] = num / den if den > _EPS else 0.0

    smoothed = _smooth_frc_curve(frc_vals)

    resolution = math.inf
    if smoothed[0] >= thr_val:
        crossed = False
        for k in range(1, n_rings):
            if smoothed[k] < thr_val:
                y0 = float(smoothed[k - 1])
                y1 = float(smoothed[k])
                q0 = float(freqs[k - 1])
                q1 = float(freqs[k])
                if y0 != y1:
                    q_cross = q0 + (thr_val - y0) * (q1 - q0) / (y1 - y0)
                else:
                    q_cross = q1
                resolution = max(nyquist_res, 1.0 / max(q_cross, _EPS))
                crossed = True
                break
        if not crossed:
            resolution = nyquist_res

    return FRCResult(
        frequencies=freqs,
        frc_curve=frc_vals,
        smoothed_frc=smoothed,
        threshold=float(thr_val),
        resolution=float(resolution),
        nyquist_resolution=float(nyquist_res),
    )


# ---------------------------------------------------------------------------
# 3D Astigmatic SMLM Calibration & Localization (Huang et al., Science 2008)
# ---------------------------------------------------------------------------


def _eval_defocus_curve(
    z: np.ndarray,
    params: Sequence[float] | np.ndarray,
) -> np.ndarray:
    """Evaluate Huang et al. (2008) Eq. 1: `sigma0 * sqrt(1 + u^2 + A*u^3 + B*u^4)`."""
    sigma0, c, d, a_coef, b_coef = (
        float(params[0]),
        float(params[1]),
        float(params[2]),
        float(params[3]),
        float(params[4]),
    )
    u = (z - c) / d
    u2 = u * u
    rad = np.maximum(1.0 + u2 + a_coef * u2 * u + b_coef * u2 * u2, 1e-9)
    return sigma0 * np.sqrt(rad)


def _fit_defocus_curve_1d(
    z_vals: np.ndarray,
    sigmas: np.ndarray,
    *,
    fit_higher_order: bool,
    max_iter: int = 80,
) -> tuple[tuple[float, float, float, float, float], float]:
    """Fit Huang (2008) defocus parameters `(sigma0, c, d, A, B)` via damped LM."""
    z = np.asarray(z_vals, dtype=np.float64)
    y = np.asarray(sigmas, dtype=np.float64)
    z_span = max(float(np.max(z) - np.min(z)), 1.0)

    # Robust initialization around minimum observed width
    idx_min = int(np.argmin(y))
    c0 = float(z[idx_min])
    s0 = max(float(y[idx_min]), 0.3)

    # Estimate depth-of-focus `d` from quadratic fit to (y/s0)^2 - 1 ~ ((z - c0)/d)^2
    y_ratio2 = np.maximum((y / s0) ** 2 - 1.0, 0.0)
    dz2 = (z - c0) ** 2
    denom = float(np.sum(dz2 * dz2))
    if denom > _EPS:
        slope = float(np.sum(dz2 * y_ratio2) / denom)
        d0 = 1.0 / math.sqrt(max(slope, 1.0 / (z_span * z_span)))
    else:
        d0 = 0.35 * z_span
    d0 = max(0.05 * z_span, min(5.0 * z_span, d0))

    n_free = 5 if (fit_higher_order and z.size >= 6) else 3
    theta = np.array([s0, c0, d0, 0.0, 0.0], dtype=np.float64)
    z_lo, z_hi = float(np.min(z)), float(np.max(z))

    def _clamp(th: np.ndarray) -> np.ndarray:
        out = th.copy()
        out[0] = max(0.2, min(20.0, float(out[0])))
        out[1] = max(z_lo - 0.5 * z_span, min(z_hi + 0.5 * z_span, float(out[1])))
        out[2] = max(0.02 * z_span, min(20.0 * z_span, float(out[2])))
        if n_free == 3:
            out[3] = 0.0
            out[4] = 0.0
        else:
            out[3] = max(-2.0, min(2.0, float(out[3])))
            out[4] = max(-0.5, min(5.0, float(out[4])))
        return out

    def _res_and_jac(th: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        sigma0, c, d, a_c, b_c = th[0], th[1], th[2], th[3], th[4]
        u = (z - c) / d
        u2 = u * u
        u3 = u2 * u
        u4 = u2 * u2
        rad = np.maximum(1.0 + u2 + a_c * u3 + b_c * u4, 1e-9)
        sq = np.sqrt(rad)
        pred = sigma0 * sq
        res = pred - y
        # d(rad)/du = 2u + 3Au^2 + 4Bu^3
        drad_du = 2.0 * u + 3.0 * a_c * u2 + 4.0 * b_c * u3
        dpred_du = 0.5 * sigma0 * drad_du / sq
        jac = np.empty((z.size, n_free), dtype=np.float64)
        jac[:, 0] = sq
        jac[:, 1] = dpred_du * (-1.0 / d)
        jac[:, 2] = dpred_du * (-u / d)
        if n_free == 5:
            jac[:, 3] = 0.5 * sigma0 * u3 / sq
            jac[:, 4] = 0.5 * sigma0 * u4 / sq
        return res, jac

    theta = _clamp(theta)
    res, _ = _res_and_jac(theta)
    cur_cost = 0.5 * float(np.sum(res * res))
    lam = 1e-2

    for _ in range(max_iter):
        res, jac = _res_and_jac(theta)
        hess = jac.T @ jac
        grad = jac.T @ res
        diag_h = np.maximum(np.diag(hess), 1e-6)
        accepted = False
        for _attempt in range(12):
            lhs = hess + lam * np.diag(diag_h)
            try:
                step = -np.linalg.solve(lhs, grad)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            if not np.all(np.isfinite(step)):
                lam *= 10.0
                continue
            cand = theta.copy()
            cand[:n_free] += step
            cand = _clamp(cand)
            cand_res, _ = _res_and_jac(cand)
            cand_cost = 0.5 * float(np.sum(cand_res * cand_res))
            if cand_cost < cur_cost:
                rel = (cur_cost - cand_cost) / max(cur_cost, 1e-12)
                theta = cand
                cur_cost = cand_cost
                lam = max(lam * 0.3, 1e-9)
                accepted = True
                if rel < 1e-10:
                    accepted = False
                break
            lam = min(lam * 10.0, 1e12)
        if not accepted:
            break

    final_res, _ = _res_and_jac(theta)
    rmse = math.sqrt(float(np.mean(final_res * final_res)))
    return (
        (float(theta[0]), float(theta[1]), float(theta[2]), float(theta[3]), float(theta[4])),
        rmse,
    )


def calibrate_astigmatism(
    bead_stack: np.ndarray | ImagePlus,
    z_positions: Sequence[float] | np.ndarray,
    *,
    sigma_psf: float = 1.3,
    fit_radius: int = 4,
    method: str = "lsq",
    threshold: float | None = None,
    threshold_factor: float = 4.0,
    gain: float = 1.0,
    offset: float = 0.0,
    z_unit: str = "nm",
    fit_higher_order: bool = True,
) -> AstigmatismCalibration:
    """Calibrate 3D astigmatic PSF defocus curves `sigma_x(z), sigma_y(z)` from a bead z-stack.

    Detects isolated calibration beads in `bead_stack`, fits 2D anisotropic Gaussians at every
    z-plane, aggregates median `(sigma_x(z), sigma_y(z))` across beads, and fits the Huang
    et al. (2008) elliptical defocus curves.
    """
    frames = _extract_frames_2d(bead_stack)
    z_arr = np.asarray(z_positions, dtype=np.float64)
    if z_arr.ndim != 1 or z_arr.size != len(frames):
        raise ValueError(
            f"z_positions must be 1D with length {len(frames)}; got shape {z_arr.shape}"
        )
    if z_arr.size < 5:
        raise ValueError(f"At least 5 z planes are required for calibration; got {z_arr.size}")
    if not np.all(np.isfinite(z_arr)):
        raise ValueError("z_positions contains non-finite values")
    z_min, z_max = float(np.min(z_arr)), float(np.max(z_arr))
    if z_max <= z_min:
        raise ValueError("z_positions must span a positive axial range")

    sig_val = _validate_positive_finite(sigma_psf, "sigma_psf")
    rad_val = int(fit_radius)
    if rad_val < 2:
        raise ValueError(f"fit_radius must be >= 2; got {fit_radius!r}")
    method_norm = _validate_fit_method(method)
    if method_norm == "radial_symmetry":
        method_norm = "lsq"
    gain_val = _validate_positive_finite(gain, "gain")
    offset_val = _validate_finite(offset, "offset")
    tf_val = _validate_positive_finite(threshold_factor, "threshold_factor")

    stack_arr = np.stack(frames, axis=0)
    n_z, h, w = stack_arr.shape
    phot_stack = (stack_arr - offset_val) / gain_val

    # Detect bead lateral centers on the maximum-intensity projection
    mip = np.max(phot_stack, axis=0)
    dog = _dog_bandpass_2d(mip, sig_val)
    max_dog = float(np.max(dog))
    if max_dog <= 0.0:
        raise ValueError("No calibration beads detected in bead_stack")
    if threshold is not None:
        thr_eff = float(threshold)
    else:
        med = float(np.median(dog))
        mad = float(np.median(np.abs(dog - med)))
        sigma_mad = 1.4826 * mad
        thr_eff = (med + tf_val * sigma_mad) if sigma_mad > 1e-9 else (0.1 * max_dog)

    padded = np.pad(dog, 1, mode="constant", constant_values=-np.inf)
    is_max = dog >= thr_eff
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            is_max &= dog >= padded[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]

    coords = np.argwhere(is_max)
    cands = sorted(
        [(float(dog[int(r), int(c)]), int(r), int(c)) for r, c in coords],
        key=lambda item: item[0],
        reverse=True,
    )
    min_sep2 = float((2 * rad_val + 1) ** 2)
    beads: list[tuple[int, int]] = []
    for _score, r, c in cands:
        if r - rad_val < 0 or r + rad_val >= h or c - rad_val < 0 or c + rad_val >= w:
            continue
        if any((r - br) ** 2 + (c - bc) ** 2 < min_sep2 for br, bc in beads):
            continue
        beads.append((r, c))

    if not beads:
        # Fallback to single brightest interior peak if all peaks were near edges
        r_pk, c_pk = divmod(int(np.argmax(mip)), w)
        if rad_val <= r_pk < h - rad_val and rad_val <= c_pk < w - rad_val:
            beads = [(r_pk, c_pk)]
        else:
            raise ValueError("No interior calibration beads found within fit_radius of image edges")

    patch_size = 2 * rad_val + 1
    n_beads = len(beads)
    patches = np.empty((n_beads * n_z, patch_size, patch_size), dtype=np.float64)
    idx = 0
    for r, c in beads:
        sub = phot_stack[:, r - rad_val : r + rad_val + 1, c - rad_val : c + rad_val + 1]
        patches[idx : idx + n_z] = sub
        idx += n_z

    theta_all, _chi2, _sing = _fit_lm_2d_batch(patches, sig_val, method_norm, max_iter=40)
    sx_mat = theta_all[:, 4].reshape(n_beads, n_z)
    sy_mat = theta_all[:, 5].reshape(n_beads, n_z)
    sx_med = np.median(sx_mat, axis=0)
    sy_med = np.median(sy_mat, axis=0)

    x_params, rmse_x = _fit_defocus_curve_1d(z_arr, sx_med, fit_higher_order=fit_higher_order)
    y_params, rmse_y = _fit_defocus_curve_1d(z_arr, sy_med, fit_higher_order=fit_higher_order)

    return AstigmatismCalibration(
        x_params=x_params,
        y_params=y_params,
        z_min=z_min,
        z_max=z_max,
        z_unit=str(z_unit),
        rmse_x=float(rmse_x),
        rmse_y=float(rmse_y),
        n_beads=n_beads,
        n_planes=n_z,
    )


def _solve_axial_z(
    sx: float,
    sy: float,
    z_grid: np.ndarray,
    sqrt_sx_grid: np.ndarray,
    sqrt_sy_grid: np.ndarray,
    cal: AstigmatismCalibration,
) -> tuple[float, float, float]:
    """Solve Huang (2008) Eq. 2 axial objective `(sqrt(sx)-sqrt(sx(z)))^2 + (sqrt(sy)-sqrt(sy(z)))^2`.

    Returns `(z_hat, residual_rms, sensitivity_dsigma_dz)`.
    """
    rsx = math.sqrt(max(sx, 1e-6))
    rsy = math.sqrt(max(sy, 1e-6))
    obj = (rsx - sqrt_sx_grid) ** 2 + (rsy - sqrt_sy_grid) ** 2
    best_i = int(np.argmin(obj))

    lo_i = max(0, best_i - 1)
    hi_i = min(z_grid.size - 1, best_i + 1)
    a = float(z_grid[lo_i])
    b = float(z_grid[hi_i])

    # Golden-section refinement inside the bracketing grid interval
    inv_phi = (math.sqrt(5.0) - 1.0) / 2.0
    inv_phi2 = (3.0 - math.sqrt(5.0)) / 2.0

    def _f(zv: float) -> float:
        px = float(_eval_defocus_curve(np.array([zv]), cal.x_params)[0])
        py = float(_eval_defocus_curve(np.array([zv]), cal.y_params)[0])
        return (rsx - math.sqrt(px)) ** 2 + (rsy - math.sqrt(py)) ** 2

    h_int = b - a
    if h_int > 0.0:
        c = a + inv_phi2 * h_int
        d = a + inv_phi * h_int
        fc = _f(c)
        fd = _f(d)
        for _ in range(28):
            if fc < fd:
                b, d, fd = d, c, fc
                h_int = inv_phi * h_int
                c = a + inv_phi2 * h_int
                fc = _f(c)
            else:
                a, c, fc = c, d, fd
                h_int = inv_phi * h_int
                d = a + inv_phi * h_int
                fd = _f(d)
        z_hat = 0.5 * (a + b)
    else:
        z_hat = float(z_grid[best_i])

    resid = math.sqrt(max(_f(z_hat), 0.0))
    eps_z = max(1e-4 * (cal.z_max - cal.z_min), 1e-6)
    z_minus = max(cal.z_min, z_hat - eps_z)
    z_plus = min(cal.z_max, z_hat + eps_z)
    dz = max(z_plus - z_minus, _EPS)
    sx_p, sy_p = cal.predict_sigmas(np.array([z_minus, z_plus]))
    dsx_dz = float(sx_p[1] - sx_p[0]) / dz
    dsy_dz = float(sy_p[1] - sy_p[0]) / dz
    slope = math.hypot(dsx_dz, dsy_dz)
    return float(z_hat), float(resid), float(slope)


def localize_emitters_3d(
    data: np.ndarray | ImagePlus,
    calibration: AstigmatismCalibration,
    *,
    sigma_psf: float = 1.3,
    threshold: float | None = None,
    threshold_factor: float = 3.0,
    fit_radius: int = 4,
    method: str = "lsq",
    pixel_size: float | None = None,
    gain: float = 1.0,
    offset: float = 0.0,
    max_z_residual: float | None = None,
) -> list[Emitter]:
    """Localize 3D astigmatic emitters from a 2D image, 3D `(T, H, W)` stack, or `ImagePlus`.

    Fits 2D anisotropic Gaussian PSFs `(x, y, sigma_x, sigma_y)` and solves the Huang et al.
    (2008) axial objective against `calibration` to populate `Emitter.z` and
    `Emitter.uncertainty_z`.
    """
    if not isinstance(calibration, AstigmatismCalibration):
        raise ValueError("calibration must be an AstigmatismCalibration instance")
    if max_z_residual is not None:
        _validate_positive_finite(max_z_residual, "max_z_residual")

    emitters_2d = localize_emitters(
        data,
        sigma_psf=sigma_psf,
        threshold=threshold,
        threshold_factor=threshold_factor,
        fit_radius=fit_radius,
        method=method,
        pixel_size=pixel_size,
        gain=gain,
        offset=offset,
    )
    if not emitters_2d:
        return []

    px_eff = 1.0
    if pixel_size is not None:
        px_eff = _validate_positive_finite(pixel_size, "pixel_size")
    elif isinstance(data, ImagePlus) and data.calibration is not None:
        pw = float(getattr(data.calibration, "pixel_width", 1.0) or 1.0)
        if pw > 0.0:
            px_eff = pw

    z_grid = np.linspace(calibration.z_min, calibration.z_max, 201, dtype=np.float64)
    sx_g, sy_g = calibration.predict_sigmas(z_grid)
    sqrt_sx_g = np.sqrt(np.maximum(sx_g, 1e-9))
    sqrt_sy_g = np.sqrt(np.maximum(sy_g, 1e-9))

    out: list[Emitter] = []
    for em in emitters_2d:
        z_hat, resid, slope = _solve_axial_z(
            em.sigma_x, em.sigma_y, z_grid, sqrt_sx_g, sqrt_sy_g, calibration
        )
        if max_z_residual is not None and resid > float(max_z_residual):
            continue
        # Propagate lateral PSF width uncertainty (in px) through axial slope |d sigma / dz|
        if math.isfinite(em.uncertainty_xy) and slope > _EPS:
            sigma_w_px = (em.uncertainty_xy / px_eff) / math.sqrt(2.0)
            unc_z = sigma_w_px / slope
        else:
            unc_z = float("inf")
        out.append(
            Emitter(
                frame=em.frame,
                x=em.x,
                y=em.y,
                photons=em.photons,
                background=em.background,
                sigma_x=em.sigma_x,
                sigma_y=em.sigma_y,
                uncertainty_xy=em.uncertainty_xy,
                snr=em.snr,
                chi_squared=em.chi_squared,
                detections=em.detections,
                z=z_hat,
                uncertainty_z=unc_z,
            )
        )
    return out


# ---------------------------------------------------------------------------
# ResultsTable export
# ---------------------------------------------------------------------------


def emitters_to_results_table(emitters: Sequence[Emitter]) -> ResultsTable:
    """Export a sequence of `Emitter` detections into an ImageJ `ResultsTable`."""
    table = ResultsTable()
    table.title = "Results"
    include_z = any(em.z != 0.0 or em.uncertainty_z is not None for em in emitters)
    for em in emitters:
        table.increment_counter()
        table.add_value("frame", float(em.frame))
        table.add_value("x", float(em.x))
        table.add_value("y", float(em.y))
        if include_z:
            table.add_value("z", float(em.z))
        table.add_value("photons", float(em.photons))
        table.add_value("background", float(em.background))
        table.add_value("sigma_x", float(em.sigma_x))
        table.add_value("sigma_y", float(em.sigma_y))
        table.add_value("uncertainty_xy", float(em.uncertainty_xy))
        if include_z:
            table.add_value(
                "uncertainty_z",
                float(em.uncertainty_z) if em.uncertainty_z is not None else float("nan"),
            )
        table.add_value("snr", float(em.snr))
        table.add_value("chi_squared", float(em.chi_squared))
        table.add_value("detections", float(em.detections))
    return table
