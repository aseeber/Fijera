"""NOT A TRANSCRIPTION — cleanroom Layer-B spectral unmixing, FRET, and fluorescence kinetics.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `estimate_mixing_matrix`: computes column-normalized (`L1` sum=1 or `L2` unit-norm)
    endmember mixing matrix `M` of shape `(n_channels, n_fluorophores)` from 1D spectra
    or 2D/3D single-fluorophore reference images/stacks/`ImagePlus` volumes.
  * `unmix_spectral`: linear (`"ols"`/`"pinv"`) and vectorized non-negative least-squares
    (`"nnls"`, adaptive-restart FISTA) spectral unmixing over `(C, Y, X)`, `(C, Z, Y, X)`
    arrays or multi-channel `ImagePlus` volumes while preserving spatial calibration.
  * `correct_bleedthrough`: sensitized-emission FRET bleed-through subtraction
    `Fc = I_fret - alpha * I_donor - beta * I_acceptor`.
  * `compute_fret_ratio`: background-subtracted donor/acceptor ratio map and summary stats.
  * `compute_fret_efficiency`: pixel-wise FRET efficiency and stats for
    `"acceptor_photobleaching"` and `"sensitized_emission"` modes.
  * `FrapFitResult` & `fit_frap_recovery`: pure-NumPy Levenberg-Marquardt fit of
    `I(t) = I0 + A * (1 - exp(-t / tau))` yielding `tau`, `half_time`, and `mobile_fraction`.
  * `DecayFitResult` & `fit_exponential_decay`: pure-NumPy variable-projection (`lstsq` +
    Golub-Pereyra LM) mono- and bi-exponential fluorescence decay lifetime fitting.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_float as _unpack_rgb_float
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut, grayscale

__all__ = [
    "DecayFitResult",
    "FrapFitResult",
    "compute_fret_efficiency",
    "compute_fret_ratio",
    "correct_bleedthrough",
    "estimate_mixing_matrix",
    "fit_exponential_decay",
    "fit_frap_recovery",
    "unmix_spectral",
]

_EPS = 1e-12
# Reject Gauss-Newton covariances whose sensitivity Jacobian is this ill-conditioned.
_COV_COND_MAX = 1e12


# ---------------------------------------------------------------------------
# ImagePlus & array normalization helpers
# ---------------------------------------------------------------------------


def _planes_to_5d_float64(imp: ImagePlus) -> np.ndarray:
    """Extract canonical `(nT, nZ, nC, H, W)` `float64` buffer from an `ImagePlus`."""
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return np.asarray(planes.array, dtype=np.float64)
    nT, nZ, nC, h, w = planes.shape
    out = np.empty((nT, nZ, nC, h, w), dtype=np.float64)
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                out[t, z, c] = planes.plane(t, z, c)
    return out


def _unpack_rgb_5d(arr5d: np.ndarray) -> np.ndarray:
    """Unpack `(nT, nZ, 1, H, W)` packed `uint32` RGB into `(nT, nZ, 3, H, W)` `float64`."""
    return np.moveaxis(_unpack_rgb_float(arr5d[:, :, 0, :, :]), -1, 2)


def _extract_single_channel_array(image: Any, name: str) -> np.ndarray:
    """Convert `np.ndarray` or single-channel `ImagePlus` into a `float64` array."""
    if isinstance(image, ImagePlus):
        nT, nZ, nC, _, _ = image.planes.shape
        if nC != 1:
            raise ValueError(
                f"{name} must be a single-channel ImagePlus (nC=1); got nC={nC}"
            )
        if image.image_type == COLOR_RGB:
            raise ValueError(
                f"{name} cannot be a COLOR_RGB ImagePlus for single-channel FRET math"
            )
        arr5d = _planes_to_5d_float64(image)
        if nT == 1 and nZ == 1:
            return arr5d[0, 0, 0]
        if nT == 1:
            return arr5d[0, :, 0]
        if nZ == 1:
            return arr5d[:, 0, 0]
        return arr5d[:, :, 0]

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim == 0 or arr.size == 0:
        raise ValueError(f"{name} must be a non-empty array; got shape {arr.shape}")
    return arr


def _copy_spatial_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Copy spatial/temporal calibration and properties from `src` to `dst`."""
    if src._calibration is not None:
        dst.set_calibration(src._calibration.copy())
    elif src.calibration is not None:
        dst.set_calibration(src.calibration.copy())
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    dst.display_mode = src.display_mode
    dst.open_as_hyperstack = bool(src.open_as_hyperstack or dst.planes.shape[2] > 1)
    dst.dimensions_set = bool(src.dimensions_set)
    for key, val in src.props.items():
        dst.set_prop(key, val)
    props = src.get_properties()
    if props is not None:
        for key, val in props.items():
            dst.set_property(key, val)


def _resolve_background(
    background: Any,
    n_channels: int,
    full_shape: tuple[int, ...],
) -> np.ndarray:
    """Broadcast `background` into a `float64` array matching `full_shape` `(C, ...)`."""
    if background is None:
        return np.zeros(full_shape, dtype=np.float64)
    bg = np.asarray(background, dtype=np.float64)
    if not np.all(np.isfinite(bg)):
        raise ValueError("background contains non-finite values")
    if bg.ndim == 0:
        return np.broadcast_to(bg, full_shape)
    if bg.ndim == 1 and bg.shape[0] == n_channels:
        reshape_dims = (n_channels,) + (1,) * (len(full_shape) - 1)
        return np.broadcast_to(bg.reshape(reshape_dims), full_shape)
    try:
        return np.broadcast_to(bg, full_shape)
    except ValueError as exc:
        raise ValueError(
            f"background shape {bg.shape} is not compatible with stack shape {full_shape}"
        ) from exc


def _resolve_mask(mask: Any, shape: tuple[int, ...]) -> np.ndarray | None:
    """Validate optional boolean mask against `shape`."""
    if mask is None:
        return None
    m = np.asarray(mask, dtype=bool)
    if m.shape != shape:
        raise ValueError(
            f"mask shape {m.shape} does not match image shape {shape}"
        )
    return m


def _compute_masked_stats(values: np.ndarray) -> dict[str, float]:
    """Compute `{mean, median, std, p10, p90, n_pixels}` on finite valid values."""
    if values.size == 0:
        return {
            "mean": math.nan,
            "median": math.nan,
            "std": math.nan,
            "p10": math.nan,
            "p90": math.nan,
            "n_pixels": 0,
        }
    return {
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "std": float(np.std(values)),
        "p10": float(np.percentile(values, 10.0)),
        "p90": float(np.percentile(values, 90.0)),
        "n_pixels": int(values.size),
    }


# ---------------------------------------------------------------------------
# 1. Spectral mixing matrix estimation & unmixing
# ---------------------------------------------------------------------------


def estimate_mixing_matrix(
    references: Sequence[Any],
    *,
    norm: str = "l1",
    background: Any = None,
) -> np.ndarray:
    """Estimate a column-normalized `(n_channels, n_fluorophores)` mixing matrix `M`.

    Each item in `references` represents a single pure fluorophore:
      * A 1D spectrum of shape `(C,)`.
      * A 2D/3D/multi-D single-fluorophore stack `(C, ...)` (e.g., `(C, Y, X)` or
        `(C, Z, Y, X)`), averaged across all non-channel dimensions.
      * A multi-channel `ImagePlus`, averaged across `(T, Z, Y, X)` for each channel.

    Parameters
    ----------
    references:
        Sequence of `n_fluorophores` single-fluorophore references sharing the same
        channel count `n_channels`.
    norm:
        Column normalization convention:
          * `"l1"` (default): each column sums to `1.0` (`sum(M[:, k]) == 1.0`), so
            unmixed abundances conserve total emitted photon counts across channels.
          * `"l2"`: each column has unit Euclidean norm (`||M[:, k]||_2 == 1.0`).
    background:
        Optional scalar or `(n_channels,)` background offset subtracted from each
        reference prior to normalization. Negative residuals are clamped to `0.0`.
    """
    if isinstance(references, (str, bytes, np.ndarray, ImagePlus)):
        raise TypeError("references must be a sequence of per-fluorophore spectra or stacks")
    refs = list(references)
    if len(refs) == 0:
        raise ValueError("references must contain at least one fluorophore reference")

    norm_mode = str(norm).strip().lower()
    if norm_mode not in ("l1", "l2"):
        raise ValueError(f"norm must be 'l1' or 'l2'; got {norm!r}")

    spectra: list[np.ndarray] = []
    n_channels: int | None = None

    for idx, ref in enumerate(refs):
        if isinstance(ref, ImagePlus):
            if ref.image_type == COLOR_RGB and ref.planes.shape[2] == 1:
                arr5d = _unpack_rgb_5d(_planes_to_5d_float64(ref))
            else:
                arr5d = _planes_to_5d_float64(ref)
            # Move channel axis (axis=2) to front -> (C, T, Z, H, W)
            ch_first = np.moveaxis(arr5d, 2, 0)
            if ch_first.size == 0:
                raise ValueError(f"reference[{idx}] ImagePlus is empty")
            spec = np.mean(ch_first.reshape(ch_first.shape[0], -1), axis=1)
        else:
            arr = np.asarray(ref, dtype=np.float64)
            if arr.ndim == 0 or arr.size == 0:
                raise ValueError(f"reference[{idx}] is empty (shape {arr.shape})")
            if arr.ndim == 1:
                spec = arr.copy()
            else:
                spec = np.mean(arr.reshape(arr.shape[0], -1), axis=1)

        if not np.all(np.isfinite(spec)):
            raise ValueError(f"reference[{idx}] contains non-finite values")
        if n_channels is None:
            n_channels = int(spec.shape[0])
            if n_channels < 1:
                raise ValueError("n_channels must be >= 1")
        elif spec.shape[0] != n_channels:
            raise ValueError(
                f"reference[{idx}] has {spec.shape[0]} channels; expected {n_channels}"
            )
        spectra.append(spec)

    assert n_channels is not None
    bg_vec = np.zeros(n_channels, dtype=np.float64)
    if background is not None:
        bg_arr = np.asarray(background, dtype=np.float64)
        if not np.all(np.isfinite(bg_arr)):
            raise ValueError("background contains non-finite values")
        if bg_arr.ndim == 0:
            bg_vec = np.full(n_channels, float(bg_arr), dtype=np.float64)
        elif bg_arr.shape == (n_channels,):
            bg_vec = bg_arr
        else:
            raise ValueError(
                f"background must be scalar or shape ({n_channels},); got {bg_arr.shape}"
            )

    cols: list[np.ndarray] = []
    for idx, spec in enumerate(spectra):
        cleaned = np.maximum(spec - bg_vec, 0.0)
        denom = float(np.sum(cleaned)) if norm_mode == "l1" else float(np.linalg.norm(cleaned))
        if not math.isfinite(denom) or denom <= 0.0:
            raise ValueError(
                f"reference[{idx}] has zero or negative norm after background subtraction"
            )
        cols.append(cleaned / denom)

    return np.column_stack(cols).astype(np.float64, copy=False)


def _solve_nnls_fista(
    mixing_matrix: np.ndarray,
    y_mat: np.ndarray,
    n_iter: int,
) -> np.ndarray:
    """Solve `min_{x >= 0} ||M x - y||_2^2` with OLS prefilter, exact small-K active-set, or FISTA."""
    _, n_fluor = mixing_matrix.shape
    n_pixels = y_mat.shape[1]
    if n_fluor == 0 or n_pixels == 0:
        return np.zeros((n_fluor, n_pixels), dtype=np.float64)

    x_ols = np.linalg.pinv(mixing_matrix) @ y_mat
    # Pixels whose unconstrained OLS solution is already >= 0 satisfy KKT conditions exactly
    # (even when M is rank-deficient, since pinv(M) solves the normal equations M^T M x = M^T y).
    neg_mask = np.any(x_ols < 0.0, axis=0)
    if not np.any(neg_mask):
        return x_ols

    gram = mixing_matrix.T @ mixing_matrix
    eigs = np.linalg.eigvalsh(gram)
    lip = float(eigs[-1]) if eigs.size > 0 else 0.0
    if not math.isfinite(lip) or lip <= _EPS:
        return np.maximum(x_ols, 0.0)

    y_sub = y_mat[:, neg_mask]
    rhs_sub = mixing_matrix.T @ y_sub
    n_sub = int(y_sub.shape[1])

    # Exact vectorized combinatorial active-set solver for full-rank small K (1..6).
    # Only needs 2^K - 2 proper non-empty subsets (full set is already known infeasible on y_sub).
    if 1 <= n_fluor <= 6 and float(eigs[0]) > 1e-12 * lip and n_iter >= 100:
        best_x = np.zeros((n_fluor, n_sub), dtype=np.float64)
        # Start with the empty active set (zero predicted signal).
        best_sse = np.einsum("ij,ij->j", y_sub, y_sub)
        full_mask = (1 << n_fluor) - 1
        for mask in range(1, full_mask):
            idx = [k for k in range(n_fluor) if (mask >> k) & 1]
            g_ss = gram[np.ix_(idx, idx)]
            rhs_s = rhs_sub[idx, :]
            x_s = np.linalg.solve(g_ss, rhs_s)
            feas = np.all(x_s >= 0.0, axis=0)
            if not np.any(feas):
                continue
            # Compare residuals directly. A weak component's improvement
            # can vanish when added to the dominant component in x.T @ rhs.
            residual = mixing_matrix[:, idx] @ x_s
            residual -= y_sub
            sse = np.einsum("ij,ij->j", residual, residual)
            better = feas & (sse < best_sse)
            # A large irreducible residual can also round two SSEs to a tie.
            # The active columns already solve the normal equations. Check
            # the KKT gradient on the remaining columns to resolve the tie.
            tied = feas & (sse == best_sse)
            if np.any(tied):
                inactive = [k for k in range(n_fluor) if k not in idx]
                gradient = mixing_matrix[:, inactive].T @ residual[:, tied]
                better[tied] = np.all(gradient >= 0.0, axis=0)
            if np.any(better):
                best_sse[better] = sse[better]
                best_x[:, better] = 0.0
                for row_i, k in enumerate(idx):
                    best_x[k, better] = x_s[row_i, better]
        out = x_ols.copy()
        out[:, neg_mask] = best_x
        return out

    x_cur = np.maximum(x_ols[:, neg_mask], 0.0)
    inv_lip = 1.0 / lip
    z_cur = x_cur.copy()
    t_cur = np.ones(n_sub, dtype=np.float64)
    scale = max(1.0, float(np.max(np.abs(y_sub)))) if y_sub.size > 0 else 1.0
    tol = 1e-12 * scale

    for it in range(n_iter):
        grad = gram @ z_cur - rhs_sub
        x_next = np.maximum(z_cur - inv_lip * grad, 0.0)
        diff = x_next - x_cur

        if (it + 1) % 20 == 0 or it == n_iter - 1:
            if float(np.max(np.abs(diff))) <= tol:
                x_cur = x_next
                break

        # Adaptive restart per pixel when momentum opposes gradient step
        restart = np.sum((z_cur - x_next) * diff, axis=0) > 0.0
        t_next = np.where(restart, 1.0, 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * t_cur * t_cur)))
        beta = np.where(restart, 0.0, (t_cur - 1.0) / t_next)
        z_cur = x_next + beta[np.newaxis, :] * diff
        x_cur = x_next
        t_cur = t_next

    out = x_ols.copy()
    out[:, neg_mask] = np.maximum(x_cur, 0.0)
    return out


def _unmix_pixel_matrix(
    y_mat: np.ndarray,
    mixing_matrix: np.ndarray,
    method: str,
    n_iter: int,
) -> tuple[np.ndarray, float]:
    """Unmix `(C, N)` pixel matrix `y_mat` into `(K, N)` abundances and scalar RMS residual."""
    if method in ("ols", "pinv"):
        x_mat = np.linalg.pinv(mixing_matrix) @ y_mat
    elif method == "nnls":
        x_mat = _solve_nnls_fista(mixing_matrix, y_mat, n_iter)
    else:
        raise ValueError(f"method must be 'nnls', 'ols', or 'pinv'; got {method!r}")

    residual = mixing_matrix @ x_mat - y_mat
    rms = float(np.sqrt(np.mean(residual * residual)))
    return x_mat, rms


def unmix_spectral(
    stack: np.ndarray | ImagePlus,
    mixing_matrix: Any,
    *,
    method: str = "nnls",
    background: Any = None,
    n_iter: int = 200,
) -> tuple[np.ndarray | ImagePlus, float]:
    """Linearly unmix a multi-channel stack or `ImagePlus` using mixing matrix `M`.

    Solves `y ≈ M @ x` across all pixels simultaneously, where `M` has shape
    `(n_channels, n_fluorophores)`.

    Parameters
    ----------
    stack:
        `(C, Y, X)` or `(C, Z, Y, X)` array, or multi-channel `ImagePlus` (`(C, Y, X)` or
        `(T, Z, C, Y, X)`).
    mixing_matrix:
        2D `(n_channels, n_fluorophores)` array `M`.
    method:
        `"nnls"` (default, vectorized non-negative least-squares via adaptive-restart
        FISTA) or `"ols"` / `"pinv"` (unconstrained pseudoinverse least squares).
    background:
        Optional scalar, `(C,)`, or broadcastable background subtracted prior to unmixing.
    n_iter:
        Maximum iterations for `"nnls"` (default `200`).

    Returns
    -------
    (unmixed, residual_rms)
        Unmixed `(K, Y, X)` / `(K, Z, Y, X)` `float64` array or `GRAY32` `ImagePlus`
        with `K` channels preserving spatial calibration, paired with scalar RMS
        reconstruction residual `sqrt(mean((M @ x - y)^2))`.
    """
    m_arr = np.asarray(mixing_matrix, dtype=np.float64)
    if m_arr.ndim != 2 or m_arr.shape[0] < 1 or m_arr.shape[1] < 1:
        raise ValueError(
            f"mixing_matrix must be 2D (n_channels, n_fluorophores) with >= 1 entries; "
            f"got shape {m_arr.shape}"
        )
    if not np.all(np.isfinite(m_arr)):
        raise ValueError("mixing_matrix contains non-finite values")
    n_channels, n_fluor = m_arr.shape

    method_norm = str(method).strip().lower()
    if method_norm not in ("nnls", "ols", "pinv"):
        raise ValueError(f"method must be 'nnls', 'ols', or 'pinv'; got {method!r}")

    iters = int(n_iter)
    if iters < 1:
        raise ValueError(f"n_iter must be >= 1; got {n_iter!r}")

    if isinstance(stack, ImagePlus):
        nT, nZ, nC, h, w = stack.planes.shape
        if stack.image_type == COLOR_RGB and nC == 1 and n_channels == 3:
            arr5d = _unpack_rgb_5d(_planes_to_5d_float64(stack))
        else:
            if nC != n_channels:
                raise ValueError(
                    f"ImagePlus has {nC} channels, expected {n_channels} from mixing_matrix"
                )
            arr5d = _planes_to_5d_float64(stack)

        # Reorder (T, Z, C, H, W) -> (C, T, Z, H, W) for uniform channel-first math
        ch_first = np.moveaxis(arr5d, 2, 0)
        if ch_first.size == 0:
            raise ValueError("Input ImagePlus is empty")
        if not np.all(np.isfinite(ch_first)):
            raise ValueError("Input ImagePlus contains non-finite values")

        bg = _resolve_background(background, n_channels, ch_first.shape)
        y_sub = ch_first - bg
        y_mat = y_sub.reshape(n_channels, -1)

        x_mat, rms = _unmix_pixel_matrix(y_mat, m_arr, method_norm, iters)
        out_ch_first = x_mat.reshape(n_fluor, nT, nZ, h, w)
        out_5d = np.moveaxis(out_ch_first, 0, 2).astype(np.float32)

        if n_fluor == len(stack.luts):
            out_luts = [Lut(lut.palette.copy()) for lut in stack.luts]
        else:
            out_luts = [grayscale() for _ in range(n_fluor)]

        title = f"Unmixed_{stack.title}" if stack.title else "Unmixed"
        out_imp = ImagePlus(
            title,
            ArrayPlanes(out_5d),
            image_type=GRAY32,
            luts=out_luts,
            composite=bool(stack.composite or n_fluor > 1),
        )
        _copy_spatial_metadata(stack, out_imp)
        return out_imp, rms

    arr = np.asarray(stack, dtype=np.float64)
    if arr.ndim not in (3, 4):
        raise ValueError(
            f"Expected 3D (C, Y, X) or 4D (C, Z, Y, X) array; got shape {arr.shape}"
        )
    if arr.shape[0] != n_channels:
        raise ValueError(
            f"stack has {arr.shape[0]} channels, expected {n_channels} from mixing_matrix"
        )
    if arr.size == 0:
        raise ValueError(f"stack cannot be empty; got shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise ValueError("stack contains non-finite values")

    bg = _resolve_background(background, n_channels, arr.shape)
    y_sub = arr - bg
    y_mat = y_sub.reshape(n_channels, -1)

    x_mat, rms = _unmix_pixel_matrix(y_mat, m_arr, method_norm, iters)
    out_arr = x_mat.reshape((n_fluor, *arr.shape[1:]))
    return out_arr, rms


# ---------------------------------------------------------------------------
# 2. FRET sensitized emission, ratio, and efficiency
# ---------------------------------------------------------------------------


def correct_bleedthrough(
    donor: np.ndarray | ImagePlus,
    acceptor: np.ndarray | ImagePlus,
    fret: np.ndarray | ImagePlus,
    *,
    donor_bt: float,
    acceptor_bt: float,
) -> np.ndarray:
    """Compute sensitized-emission FRET image `Fc = I_fret - alpha * I_donor - beta * I_acceptor`.

    Handles `np.ndarray` or single-channel `ImagePlus` inputs and returns `float64`.
    """
    d_arr = _extract_single_channel_array(donor, "donor")
    a_arr = _extract_single_channel_array(acceptor, "acceptor")
    f_arr = _extract_single_channel_array(fret, "fret")

    if not (d_arr.shape == a_arr.shape == f_arr.shape):
        raise ValueError(
            f"Shape mismatch: donor={d_arr.shape}, acceptor={a_arr.shape}, fret={f_arr.shape}"
        )

    alpha = float(donor_bt)
    beta = float(acceptor_bt)
    if not math.isfinite(alpha) or not math.isfinite(beta):
        raise ValueError("donor_bt and acceptor_bt must be finite floats")

    return f_arr - alpha * d_arr - beta * a_arr


def compute_fret_ratio(
    donor: np.ndarray | ImagePlus,
    acceptor: np.ndarray | ImagePlus,
    *,
    mask: Any = None,
    background_donor: float = 0.0,
    background_acceptor: float = 0.0,
    epsilon: float = 1e-9,
) -> tuple[np.ndarray, dict[str, float]]:
    """Compute background-subtracted acceptor/donor FRET ratio map and summary statistics.

    Pixels where `(donor - background_donor) <= epsilon` or outside `mask` are set to
    `NaN` in `ratio_map` and excluded from `stats`.
    """
    d_arr = _extract_single_channel_array(donor, "donor")
    a_arr = _extract_single_channel_array(acceptor, "acceptor")
    if d_arr.shape != a_arr.shape:
        raise ValueError(
            f"donor shape {d_arr.shape} does not match acceptor shape {a_arr.shape}"
        )

    eps = float(epsilon)
    if not math.isfinite(eps) or eps <= 0.0:
        raise ValueError(f"epsilon must be finite and > 0; got {epsilon!r}")

    bg_d = float(background_donor)
    bg_a = float(background_acceptor)
    if not math.isfinite(bg_d) or not math.isfinite(bg_a):
        raise ValueError("background_donor and background_acceptor must be finite")

    d_sub = d_arr - bg_d
    a_sub = a_arr - bg_a
    valid = np.isfinite(d_sub) & np.isfinite(a_sub) & (d_sub > eps)

    m = _resolve_mask(mask, d_arr.shape)
    if m is not None:
        valid = valid & m

    ratio_map = np.full(d_arr.shape, np.nan, dtype=np.float64)
    if np.any(valid):
        ratio_map[valid] = a_sub[valid] / d_sub[valid]

    return ratio_map, _compute_masked_stats(ratio_map[valid])


def compute_fret_efficiency(
    channel_a: np.ndarray | ImagePlus,
    channel_b: np.ndarray | ImagePlus,
    *,
    mode: str = "acceptor_photobleaching",
    g_factor: float = 1.0,
    mask: Any = None,
    epsilon: float = 1e-9,
) -> tuple[np.ndarray, dict[str, float]]:
    """Compute pixel-wise FRET efficiency map and summary stats.

    Modes
    -----
    * `"acceptor_photobleaching"`: `channel_a = donor_pre`, `channel_b = donor_post`.
      Computes `E = 1 - I_pre / I_post` masked where `I_post > epsilon`.
    * `"sensitized_emission"`: `channel_a = corrected_fret_Fc`, `channel_b = donor`.
      Computes `E = Fc / (Fc + G * I_donor)` masked where `(Fc + G * I_donor) > epsilon`.
    """
    a_arr = _extract_single_channel_array(channel_a, "channel_a")
    b_arr = _extract_single_channel_array(channel_b, "channel_b")
    if a_arr.shape != b_arr.shape:
        raise ValueError(
            f"channel_a shape {a_arr.shape} does not match channel_b shape {b_arr.shape}"
        )

    eps = float(epsilon)
    if not math.isfinite(eps) or eps <= 0.0:
        raise ValueError(f"epsilon must be finite and > 0; got {epsilon!r}")

    g_val = float(g_factor)
    if not math.isfinite(g_val) or g_val <= 0.0:
        raise ValueError(f"g_factor must be finite and > 0; got {g_factor!r}")

    mode_norm = str(mode).strip().lower()
    m = _resolve_mask(mask, a_arr.shape)
    eff_map = np.full(a_arr.shape, np.nan, dtype=np.float64)

    if mode_norm == "acceptor_photobleaching":
        valid = np.isfinite(a_arr) & np.isfinite(b_arr) & (b_arr > eps)
        if m is not None:
            valid = valid & m
        if np.any(valid):
            eff_map[valid] = 1.0 - (a_arr[valid] / b_arr[valid])
    elif mode_norm == "sensitized_emission":
        denom = a_arr + g_val * b_arr
        valid = np.isfinite(a_arr) & np.isfinite(b_arr) & (denom > eps)
        if m is not None:
            valid = valid & m
        if np.any(valid):
            eff_map[valid] = a_arr[valid] / denom[valid]
    else:
        raise ValueError(
            f"mode must be 'acceptor_photobleaching' or 'sensitized_emission'; got {mode!r}"
        )

    return eff_map, _compute_masked_stats(eff_map[valid])


# ---------------------------------------------------------------------------
# 3. FRAP recovery & exponential decay kinetics
# ---------------------------------------------------------------------------


@dataclass
class FrapFitResult:
    """Result of single-exponential FRAP recovery fitting."""

    mobile_fraction: float
    immobile_fraction: float
    tau: float
    half_time: float
    i0: float
    amplitude: float
    r_squared: float
    fitted: np.ndarray
    param_stderr: dict[str, float] | None = None
    covariance: np.ndarray | None = None


@dataclass
class DecayFitResult:
    """Result of mono- or bi-exponential fluorescence decay fitting."""

    components: int
    amplitudes: tuple[float, ...]
    taus: tuple[float, ...]
    offset: float
    tau_weighted: float
    r_squared: float
    fitted: np.ndarray
    param_stderr: dict[str, float] | None = None
    covariance: np.ndarray | None = None


def _prepare_1d_kinetics_inputs(
    times: Any,
    intensities: Any,
    min_points: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate 1D finite `(times, intensities)` arrays and shift `t` only if `< 0`."""
    t = np.asarray(times, dtype=np.float64)
    y = np.asarray(intensities, dtype=np.float64)
    if t.ndim != 1 or y.ndim != 1:
        raise ValueError(f"times and intensities must be 1D; got shapes {t.shape}, {y.shape}")
    if t.shape[0] != y.shape[0]:
        raise ValueError(
            f"times length {t.shape[0]} does not match intensities length {y.shape[0]}"
        )
    if t.shape[0] < min_points:
        raise ValueError(f"Need at least {min_points} data points; got {t.shape[0]}")
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(y))):
        raise ValueError("times and intensities must contain only finite values")

    t_min = float(np.min(t))
    t_max = float(np.max(t))
    if t_max - t_min <= 0.0:
        raise ValueError("times must span a positive interval")

    t_fit = t - t_min if t_min < 0.0 else t.copy()
    return t_fit, y


def _compute_r_squared(y: np.ndarray, fitted: np.ndarray) -> float:
    """Compute coefficient of determination `R^2` safely."""
    res = y - fitted
    ss_res = float(np.dot(res, res))
    centered = y - float(np.mean(y))
    ss_tot = float(np.dot(centered, centered))
    if ss_tot <= 0.0:
        return 1.0 if ss_res <= 1e-24 else 0.0
    return 1.0 - ss_res / ss_tot


def _gauss_newton_covariance(jac: np.ndarray, rss: float) -> np.ndarray | None:
    """Return `s^2 * (J^T J)^-1`, or `None` when `N <= p` or `J` is ill-conditioned.

    `s^2 = RSS / max(N - p, 1)` is the residual variance of the nonlinear least-squares
    fit; the Gauss-Newton approximation of the parameter covariance is exact for a
    linear model and first-order accurate otherwise. Guards `cond(J) > 1e12`,
    non-finite Jacobians, and `np.linalg.LinAlgError` so callers never raise.
    """
    if jac.ndim != 2 or not np.all(np.isfinite(jac)):
        return None
    n_obs, n_par = jac.shape
    if n_obs <= n_par:
        return None
    try:
        cond = float(np.linalg.cond(jac))
    except np.linalg.LinAlgError:
        return None
    if not math.isfinite(cond) or cond > _COV_COND_MAX:
        return None
    s_sq = float(rss) / max(n_obs - n_par, 1)
    try:
        inv_jtj = np.linalg.inv(jac.T @ jac)
    except np.linalg.LinAlgError:
        return None
    cov = np.asarray(s_sq * inv_jtj, dtype=np.float64)
    if not np.all(np.isfinite(cov)):
        return None
    return cov


def _cov_stderr(cov: np.ndarray, index: int) -> float:
    """Standard error of parameter `index` from a covariance matrix."""
    return float(math.sqrt(max(float(cov[index, index]), 0.0)))


def _delta_stderr(cov: np.ndarray, grad: np.ndarray) -> float:
    """Delta-rule standard error `sqrt(grad^T Cov grad)` of a derived quantity."""
    var = float(grad @ cov @ grad)
    if not math.isfinite(var):
        return float("inf")
    return float(math.sqrt(max(var, 0.0)))


def fit_frap_recovery(
    times: Sequence[float] | np.ndarray,
    intensities: Sequence[float] | np.ndarray,
    *,
    pre_bleach: float | None = None,
) -> FrapFitResult:
    """Fit single-exponential FRAP recovery `I(t) = I0 + A * (1 - exp(-t / tau))`.

    Uses a coarse logarithmic grid over `tau` with exact linear least squares for
    `(I0, A)`, followed by pure-NumPy Levenberg-Marquardt joint nonlinear refinement
    in `(I0, A, log(tau))`.

    Notes
    -----
    `covariance` is the `3x3` Gauss-Newton covariance `s^2 * (J^T J)^-1` of
    `(i0, amplitude, tau)` and `param_stderr` holds the matching standard errors under
    keys `"i0"`, `"amplitude"`, `"tau"`, `"half_time"`, `"mobile_fraction"`, and
    `"immobile_fraction"`. For degenerate inputs (`N <= 3` or an ill-conditioned `J`)
    `covariance` is `None` and every standard error is `float("inf")`.
    """
    t, y = _prepare_1d_kinetics_inputs(times, intensities, min_points=3)
    if pre_bleach is not None:
        pb = float(pre_bleach)
        if not math.isfinite(pb):
            raise ValueError(f"pre_bleach must be finite; got {pre_bleach!r}")
    else:
        pb = None

    t_pos = np.sort(np.unique(t))
    diffs = np.diff(t_pos)
    pos_diffs = diffs[diffs > 0.0]
    dt_min = float(pos_diffs[0]) if pos_diffs.size > 0 else float(np.max(t))
    span = max(float(np.max(t) - np.min(t)), dt_min)

    tau_lo = max(dt_min * 0.05, span * 1e-4)
    tau_hi = span * 20.0
    theta_lo = math.log(max(dt_min * 1e-4, span * 1e-6))
    theta_hi = math.log(span * 1e4)

    # Coarse grid search via linear projection for (I0, A)
    best_ss = math.inf
    best_params = (float(np.min(y)), max(float(np.max(y) - np.min(y)), 0.0), math.log(0.25 * span))
    ones = np.ones_like(t)

    for tau_grid in np.geomspace(tau_lo, tau_hi, 32):
        basis = 1.0 - np.exp(-t / float(tau_grid))
        phi = np.column_stack((ones, basis))
        beta, _, _, _ = np.linalg.lstsq(phi, y, rcond=None)
        res = phi @ beta - y
        ss = float(np.dot(res, res))
        if ss < best_ss:
            best_ss = ss
            best_params = (float(beta[0]), float(beta[1]), math.log(float(tau_grid)))

    i0, amp, theta = best_params
    lam = 1e-3

    for _ in range(100):
        tau = math.exp(theta)
        exp_term = np.exp(-t / tau)
        one_minus_exp = 1.0 - exp_term
        pred = i0 + amp * one_minus_exp
        res = pred - y
        ss_cur = float(np.dot(res, res))

        j0 = ones
        j1 = one_minus_exp
        j2 = -amp * (t / tau) * exp_term
        jac = np.column_stack((j0, j1, j2))
        jtj = jac.T @ jac
        jtr = jac.T @ res

        accepted = False
        for _ in range(12):
            diag = np.maximum(np.diag(jtj), 1e-12)
            mat = jtj + lam * np.diag(diag)
            try:
                step = -np.linalg.solve(mat, jtr)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue

            i0_cand = i0 + float(step[0])
            amp_cand = amp + float(step[1])
            theta_cand = min(theta_hi, max(theta_lo, theta + float(step[2])))
            tau_cand = math.exp(theta_cand)
            pred_cand = i0_cand + amp_cand * (1.0 - np.exp(-t / tau_cand))
            res_cand = pred_cand - y
            ss_cand = float(np.dot(res_cand, res_cand))

            if ss_cand < ss_cur:
                rel_impr = (ss_cur - ss_cand) / max(ss_cur, 1e-24)
                step_norm = math.sqrt(float(np.dot(step, step)))
                i0_f, amp_f, theta_f = float(i0_cand), float(amp_cand), float(theta_cand)
                i0, amp, theta = i0_f, amp_f, theta_f
                lam = max(lam * 0.3, 1e-12)
                accepted = True
                if rel_impr < 1e-13 and step_norm < 1e-10:
                    lam = -1.0  # signal outer convergence
                break
            lam = min(lam * 5.0, 1e12)

        if lam < 0.0 or not accepted:
            break

    tau = math.exp(theta)
    half_time = tau * math.log(2.0)
    fitted = i0 + amp * (1.0 - np.exp(-t / tau))
    r_squared = _compute_r_squared(y, fitted)

    if pb is not None:
        denom = pb - i0
        mobile_fraction = amp / denom if abs(denom) > _EPS else 0.0
    else:
        denom = i0 + amp
        mobile_fraction = amp / denom if abs(denom) > _EPS else 0.0
    immobile_fraction = 1.0 - mobile_fraction

    # Gauss-Newton parameter covariance of (i0, amplitude, tau) at the converged fit:
    # J = [1, 1 - exp(-t/tau), -amplitude * (t/tau^2) * exp(-t/tau)].
    exp_fin = np.exp(-t / tau)
    jac_fin = np.column_stack((ones, 1.0 - exp_fin, -amp * (t / (tau * tau)) * exp_fin))
    resid_fin = fitted - y
    cov = _gauss_newton_covariance(jac_fin, float(np.dot(resid_fin, resid_fin)))

    param_stderr: dict[str, float]
    if cov is None:
        param_stderr = {
            "i0": float("inf"),
            "amplitude": float("inf"),
            "tau": float("inf"),
            "half_time": float("inf"),
            "mobile_fraction": float("inf"),
            "immobile_fraction": float("inf"),
        }
    else:
        se_tau = _cov_stderr(cov, 2)
        # mobile_fraction = A / (pre_bleach - i0) or A / (i0 + A); tau does not enter.
        if pb is not None:
            d_denom = pb - i0
            if abs(d_denom) > _EPS:
                grad_mf = np.array([amp / (d_denom * d_denom), 1.0 / d_denom, 0.0])
            else:
                grad_mf = np.zeros(3, dtype=np.float64)
        else:
            d_denom = i0 + amp
            if abs(d_denom) > _EPS:
                grad_mf = np.array(
                    [-amp / (d_denom * d_denom), i0 / (d_denom * d_denom), 0.0]
                )
            else:
                grad_mf = np.zeros(3, dtype=np.float64)
        se_mf = _delta_stderr(cov, grad_mf)
        param_stderr = {
            "i0": _cov_stderr(cov, 0),
            "amplitude": _cov_stderr(cov, 1),
            "tau": se_tau,
            # half_time = tau * ln(2), so SE(half_time) = ln(2) * SE(tau).
            "half_time": math.log(2.0) * se_tau,
            "mobile_fraction": se_mf,
            # immobile_fraction = 1 - mobile_fraction shares its standard error.
            "immobile_fraction": se_mf,
        }

    return FrapFitResult(
        mobile_fraction=float(mobile_fraction),
        immobile_fraction=float(immobile_fraction),
        tau=float(tau),
        half_time=float(half_time),
        i0=float(i0),
        amplitude=float(amp),
        r_squared=float(r_squared),
        fitted=fitted,
        param_stderr=param_stderr,
        covariance=cov,
    )


def _varpro_eval(
    t: np.ndarray,
    y: np.ndarray,
    thetas: np.ndarray,
) -> tuple[float, float, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate variable-projection objective and Golub-Pereyra Jacobian for exponential decay."""
    taus = np.exp(thetas)
    k_comp = thetas.size
    exps = np.exp(-t[:, np.newaxis] / taus[np.newaxis, :])
    phi = np.column_stack((np.ones_like(t), exps))

    u, s, vt = np.linalg.svd(phi, full_matrices=False)
    s_thresh = 1e-12 * s[0] if s.size > 0 else 0.0
    inv_s = np.where(s > s_thresh, 1.0 / np.maximum(s, 1e-300), 0.0)

    # Optimal linear parameters beta = (C, A_1, ..., A_K) = Phi^+ y
    ut_y = u.T @ y
    beta = vt.T @ (inv_s * ut_y)
    fitted = phi @ beta
    res = fitted - y
    ss = float(np.dot(res, res))

    offset = float(beta[0])
    amps = beta[1:]

    # Golub-Pereyra VarPro Jacobian wrt theta_k:
    # J[:, k] = P_perp(A_k * d_k) - (Phi^+)^T (e_{k+1} * (d_k . r))
    jac = np.empty((t.size, k_comp), dtype=np.float64)
    for k in range(k_comp):
        d_k = (t / taus[k]) * exps[:, k]
        v_k = amps[k] * d_k
        term1 = v_k - u @ (u.T @ v_k)

        rhs_vec = np.zeros(k_comp + 1, dtype=np.float64)
        rhs_vec[k + 1] = float(np.dot(d_k, res))
        term2 = u @ (inv_s * (vt @ rhs_vec))
        jac[:, k] = term1 - term2

    return ss, offset, amps, fitted, res, jac


def _run_varpro_lm(
    t: np.ndarray,
    y: np.ndarray,
    theta_init: np.ndarray,
    theta_lo: float,
    theta_hi: float,
    max_iter: int = 120,
) -> tuple[float, np.ndarray, float, np.ndarray, np.ndarray]:
    """Minimize VarPro residual `||Phi(theta) beta(theta) - y||^2` with Levenberg-Marquardt."""
    thetas = np.clip(theta_init.astype(np.float64, copy=True), theta_lo, theta_hi)
    ss_cur, offset, amps, fitted, res, jac = _varpro_eval(t, y, thetas)
    lam = 1e-3

    for _ in range(max_iter):
        jtj = jac.T @ jac
        jtr = jac.T @ res
        accepted = False

        for _ in range(12):
            diag = np.maximum(np.diag(jtj), 1e-12)
            mat = jtj + lam * np.diag(diag)
            try:
                step = -np.linalg.solve(mat, jtr)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue

            # Guard step size in log-tau space so exponentials stay well-conditioned
            max_step = float(np.max(np.abs(step)))
            if max_step > 2.0:
                step = step * (2.0 / max_step)

            cand = np.clip(thetas + step, theta_lo, theta_hi)
            if cand.size == 2 and abs(cand[1] - cand[0]) < 1e-4:
                mid = 0.5 * (cand[0] + cand[1])
                cand[0] = max(theta_lo, mid - 5e-5)
                cand[1] = min(theta_hi, mid + 5e-5)

            ss_cand, off_c, amps_c, fit_c, res_c, jac_c = _varpro_eval(t, y, cand)
            if ss_cand < ss_cur:
                rel_impr = (ss_cur - ss_cand) / max(ss_cur, 1e-24)
                step_norm = math.sqrt(float(np.dot(step, step)))
                thetas = cand
                ss_cur, offset, amps, fitted, res, jac = (
                    ss_cand,
                    off_c,
                    amps_c,
                    fit_c,
                    res_c,
                    jac_c,
                )
                lam = max(lam * 0.3, 1e-12)
                accepted = True
                if rel_impr < 1e-13 and step_norm < 1e-10:
                    lam = -1.0
                break
            lam = min(lam * 5.0, 1e12)

        if lam < 0.0 or not accepted:
            break

    return ss_cur, thetas, offset, amps, fitted


def fit_exponential_decay(
    times: Sequence[float] | np.ndarray,
    intensities: Sequence[float] | np.ndarray,
    *,
    components: int = 1,
) -> DecayFitResult:
    """Fit mono- or bi-exponential decay `C + sum_k A_k * exp(-t / tau_k)` via variable projection.

    Parameters
    ----------
    times:
        1D time points. If all values are `>= 0`, `t` is used directly; if negative
        values are present, `t` is shifted to start at `0`.
    intensities:
        1D fluorescence intensity measurements matching `times`.
    components:
        Number of exponential decay components (`1` or `2`). For `components=2`,
        returned `taus` (and matching `amplitudes`) are sorted so `tau1 <= tau2`.

    Notes
    -----
    `tau_weighted` is the amplitude-weighted mean lifetime
    `sum(A_k * tau_k) / sum(A_k)` (falling back to `|A_k|` weights if `sum(A_k) == 0`).

    `covariance` is the `(2K+1)x(2K+1)` Gauss-Newton covariance `s^2 * (J^T J)^-1` of
    `(offset, A_1, tau_1[, A_2, tau_2])` in sorted-`taus` order, and `param_stderr`
    holds the matching standard errors under keys `"offset"`, `"amp_k"`, `"tau_k"`,
    plus `"tau_weighted"` by the delta rule and the aliases `"amplitude"` / `"tau"`
    when `components == 1`. For degenerate inputs (`N <= 2K + 1` or an ill-conditioned
    `J`) `covariance` is `None` and every standard error is `float("inf")`.
    """
    n_comp = int(components)
    if n_comp not in (1, 2):
        raise ValueError(f"components must be 1 or 2; got {components!r}")

    t, y = _prepare_1d_kinetics_inputs(times, intensities, min_points=n_comp + 2)

    t_pos = np.sort(np.unique(t))
    diffs = np.diff(t_pos)
    pos_diffs = diffs[diffs > 0.0]
    dt_min = float(pos_diffs[0]) if pos_diffs.size > 0 else float(np.max(t))
    span = max(float(np.max(t) - np.min(t)), dt_min)

    tau_lo = max(dt_min * 0.05, span * 1e-4)
    tau_hi = span * 20.0
    theta_lo = math.log(max(dt_min * 1e-4, span * 1e-6))
    theta_hi = math.log(span * 1e4)

    ones = np.ones_like(t)
    candidates: list[tuple[float, np.ndarray]] = []

    if n_comp == 1:
        for tau_cand in np.geomspace(tau_lo, tau_hi, 32):
            phi = np.column_stack((ones, np.exp(-t / float(tau_cand))))
            beta, _, _, _ = np.linalg.lstsq(phi, y, rcond=None)
            res = phi @ beta - y
            candidates.append((float(np.dot(res, res)), np.array([math.log(float(tau_cand))])))
        candidates.sort(key=lambda item: item[0])
        starts = [item[1] for item in candidates[:3]]
    else:
        grid_taus = np.geomspace(tau_lo, tau_hi, 16)
        grid_cols = [np.exp(-t / float(tc)) for tc in grid_taus]
        for i in range(len(grid_taus) - 1):
            for j in range(i + 1, len(grid_taus)):
                phi = np.column_stack((ones, grid_cols[i], grid_cols[j]))
                beta, _, _, _ = np.linalg.lstsq(phi, y, rcond=None)
                res = phi @ beta - y
                candidates.append(
                    (
                        float(np.dot(res, res)),
                        np.array([math.log(float(grid_taus[i])), math.log(float(grid_taus[j]))]),
                    )
                )
        candidates.sort(key=lambda item: item[0])
        starts = [item[1] for item in candidates[:4]]
        starts.append(np.array([math.log(0.08 * span), math.log(0.6 * span)]))

    best_ss = math.inf
    best_result: tuple[np.ndarray, float, np.ndarray, np.ndarray] | None = None
    for start in starts:
        ss, thetas, offset, amps, fitted = _run_varpro_lm(
            t, y, start, theta_lo, theta_hi, max_iter=150
        )
        if ss < best_ss:
            best_ss = ss
            best_result = (thetas, offset, amps, fitted)

    assert best_result is not None
    thetas, offset, amps, fitted = best_result
    taus = np.exp(thetas)

    # Sort components by ascending lifetime: tau_1 <= tau_2
    order = np.argsort(taus)
    taus_sorted = tuple(float(taus[idx]) for idx in order)
    amps_sorted = tuple(float(amps[idx]) for idx in order)

    amp_sum = sum(amps_sorted)
    if abs(amp_sum) > _EPS:
        tau_weighted = sum(a * tv for a, tv in zip(amps_sorted, taus_sorted, strict=False)) / amp_sum
    else:
        abs_sum = sum(abs(a) for a in amps_sorted)
        if abs_sum > _EPS:
            tau_weighted = sum(abs(a) * tv for a, tv in zip(amps_sorted, taus_sorted, strict=False)) / abs_sum
        else:
            tau_weighted = float(np.mean(taus_sorted))

    r_squared = _compute_r_squared(y, fitted)

    # Analytical sensitivity Jacobian of yhat = offset + sum_k A_k exp(-t/tau_k) wrt
    # (offset, A_1, tau_1[, A_2, tau_2]) in sorted-tau order:
    #   d/d offset = 1, d/d A_k = exp(-t/tau_k), d/d tau_k = A_k (t/tau_k^2) exp(-t/tau_k).
    cols: list[np.ndarray] = [np.ones_like(t)]
    for amp_k, tau_k in zip(amps_sorted, taus_sorted, strict=False):
        exp_k = np.exp(-t / tau_k)
        cols.append(exp_k)
        cols.append(amp_k * (t / (tau_k * tau_k)) * exp_k)
    jac_fin = np.column_stack(cols)
    resid_fin = fitted - y
    cov = _gauss_newton_covariance(jac_fin, float(np.dot(resid_fin, resid_fin)))

    param_stderr: dict[str, float]
    if cov is None:
        param_stderr = {"offset": float("inf"), "tau_weighted": float("inf")}
        for k in range(1, n_comp + 1):
            param_stderr[f"amp_{k}"] = float("inf")
            param_stderr[f"tau_{k}"] = float("inf")
        if n_comp == 1:
            param_stderr["amplitude"] = float("inf")
            param_stderr["tau"] = float("inf")
    else:
        param_stderr = {"offset": _cov_stderr(cov, 0)}
        for k in range(1, n_comp + 1):
            param_stderr[f"amp_{k}"] = _cov_stderr(cov, 2 * k - 1)
            param_stderr[f"tau_{k}"] = _cov_stderr(cov, 2 * k)
        if n_comp == 1:
            param_stderr["amplitude"] = param_stderr["amp_1"]
            param_stderr["tau"] = param_stderr["tau_1"]
        # Delta rule on tau_weighted = sum(A_k tau_k) / sum(A_k):
        #   d/d A_j = (tau_j - tau_weighted) / sum(A), d/d tau_j = A_j / sum(A).
        if abs(amp_sum) > _EPS:
            grad_tw = np.zeros(2 * n_comp + 1, dtype=np.float64)
            for k in range(n_comp):
                grad_tw[2 * k + 1] = (taus_sorted[k] - tau_weighted) / amp_sum
                grad_tw[2 * k + 2] = amps_sorted[k] / amp_sum
            param_stderr["tau_weighted"] = _delta_stderr(cov, grad_tw)
        else:
            param_stderr["tau_weighted"] = float("inf")

    return DecayFitResult(
        components=n_comp,
        amplitudes=amps_sorted,
        taus=taus_sorted,
        offset=float(offset),
        tau_weighted=float(tau_weighted),
        r_squared=float(r_squared),
        fitted=fitted,
        param_stderr=param_stderr,
        covariance=cov,
    )
