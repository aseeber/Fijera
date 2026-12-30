"""NOT A TRANSCRIPTION — cleanroom Layer-B brightfield histopathology, stain deconvolution, normalization, and H-score quantification.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, PIL, sklearn, or PySide6):
  * `rgb_to_optical_density` and `optical_density_to_rgb`: Beer-Lambert RGB <-> optical
    density (OD) transforms for `(H, W, 3)` arrays and `COLOR_RGB` `ImagePlus` planes.
  * `unmix_stains` and `reconstruct_stain_rgb`: Ruifrok & Johnston canonical stain presets
    (`"H&E"`, `"H-DAB"`, `"H&E-DAB"`, `"Masson"`, `"PAS"`, `"Giemsa"`,
    `"FastRed-FastBlue-DAB"`), custom 2x3 / 3x3 stain matrices with orthogonal 3rd-vector
    completion, least-squares unmixing, exact 3-variable active-set NNLS (`nonneg=True`),
    and single-stain false-color RGB rendering.
  * `estimate_stain_vectors_macenko` and `normalize_stain_macenko`: Macenko SVD OD-plane
    stain vector estimation and 99th-percentile concentration stain normalization.
  * `normalize_color_reinhard`: Ruderman `l-alpha-beta` log-cone-space moment matching
    with optional tissue masking and `ImagePlus` metadata preservation.
  * `segment_tissue_foreground`: brightfield background/glass exclusion via Otsu + OD /
    brightness / saturation gating and pure-NumPy RLE connected-component cleanup.
  * `quantify_stain_hscore`: per-nucleus Beer-Lambert target stain OD quantification,
    `0 / 1+ / 2+ / 3+` grading, and clinical H-score in `[0, 300]`.
"""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from pyfiji.ext._common import unpack_rgb_float as _unpack_packed_rgb_plane
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "HScoreResult",
    "StainUnmixResult",
    "estimate_stain_vectors_macenko",
    "normalize_color_reinhard",
    "normalize_stain_macenko",
    "optical_density_to_rgb",
    "quantify_stain_hscore",
    "reconstruct_stain_rgb",
    "rgb_to_optical_density",
    "segment_tissue_foreground",
    "unmix_stains",
]

_EPS = 1e-12
_MACENKO_DEFAULT_MAX_C = np.array([1.9705, 1.0308], dtype=np.float64)

# Ruderman et al. (1998) / Reinhard et al. (2001) RGB <-> LMS <-> l-alpha-beta matrices
_RGB_TO_LMS = np.array(
    [
        [0.3811, 0.5783, 0.0402],
        [0.1967, 0.7244, 0.0782],
        [0.0241, 0.1288, 0.8444],
    ],
    dtype=np.float64,
)
_LMS_TO_RGB = np.linalg.inv(_RGB_TO_LMS)

_LOG_LMS_TO_LAB = np.array(
    [
        [1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)],
        [1.0 / math.sqrt(6.0), 1.0 / math.sqrt(6.0), -2.0 / math.sqrt(6.0)],
        [1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0), 0.0],
    ],
    dtype=np.float64,
)
_LAB_TO_LOG_LMS = _LOG_LMS_TO_LAB.T

# Canonical Ruifrok & Johnston (2001) / ImageJ Colour Deconvolution OD stain presets
_STAIN_PRESETS: dict[str, tuple[tuple[str, ...], np.ndarray]] = {
    "h&e": (
        ("Hematoxylin", "Eosin", "Residual"),
        np.array(
            [
                [0.644211, 0.716556, 0.266844],
                [0.092789, 0.954111, 0.283111],
            ],
            dtype=np.float64,
        ),
    ),
    "h-dab": (
        ("Hematoxylin", "DAB", "Residual"),
        np.array(
            [
                [0.650, 0.704, 0.286],
                [0.268, 0.570, 0.776],
            ],
            dtype=np.float64,
        ),
    ),
    "h&e-dab": (
        ("Hematoxylin", "Eosin", "DAB"),
        np.array(
            [
                [0.650, 0.704, 0.286],
                [0.072, 0.990, 0.105],
                [0.268, 0.570, 0.776],
            ],
            dtype=np.float64,
        ),
    ),
    "masson": (
        ("Methyl Blue", "Ponceau-Fuchsin", "Residual"),
        np.array(
            [
                [0.7995107, 0.5913521, 0.10528667],
                [0.09997159, 0.73738605, 0.6680326],
            ],
            dtype=np.float64,
        ),
    ),
    "pas": (
        ("Hematoxylin", "PAS", "Residual"),
        np.array(
            [
                [0.644211, 0.716556, 0.266844],
                [0.175411, 0.972178, 0.154589],
            ],
            dtype=np.float64,
        ),
    ),
    "giemsa": (
        ("Methylene Blue", "Eosin", "Residual"),
        np.array(
            [
                [0.834750233, 0.513556283, 0.196330403],
                [0.092789, 0.954111, 0.283111],
            ],
            dtype=np.float64,
        ),
    ),
    "fastred-fastblue-dab": (
        ("Fast Red", "Fast Blue", "DAB"),
        np.array(
            [
                [0.21393921, 0.85112669, 0.47794022],
                [0.74890292, 0.60624161, 0.26731082],
                [0.268, 0.570, 0.776],
            ],
            dtype=np.float64,
        ),
    ),
}

_STAIN_ALIASES: dict[str, str] = {
    "he": "h&e",
    "h&e": "h&e",
    "h_e": "h&e",
    "h-e": "h&e",
    "h-dab": "h-dab",
    "hdab": "h-dab",
    "h_dab": "h-dab",
    "h dab": "h-dab",
    "h&e-dab": "h&e-dab",
    "h&edab": "h&e-dab",
    "h&e dab": "h&e-dab",
    "hed": "h&e-dab",
    "masson": "masson",
    "masson trichrome": "masson",
    "masson_trichrome": "masson",
    "pas": "pas",
    "giemsa": "giemsa",
    "fastred-fastblue-dab": "fastred-fastblue-dab",
    "fastred fastblue dab": "fastred-fastblue-dab",
    "fast_red_fast_blue_dab": "fastred-fastblue-dab",
}


@dataclass
class StainUnmixResult:
    """Result container returned by `unmix_stains`."""

    concentrations: np.ndarray
    stain_matrix: np.ndarray
    stain_names: tuple[str, ...]
    optical_density: np.ndarray
    residual_rms: float


@dataclass
class HScoreResult:
    """Result container returned by `quantify_stain_hscore`."""

    h_score: float
    positive_fraction: float
    grade_counts: dict[str, int]
    grade_percentages: dict[str, float]
    cell_grades: np.ndarray
    cell_mean_od: np.ndarray
    cell_labels: np.ndarray
    stain_channel_index: int


# ---------------------------------------------------------------------------
# Validation and ImagePlus conversion helpers
# ---------------------------------------------------------------------------


def _validate_positive_float(value: Any, name: str) -> float:
    """Validate that `value` is a finite strictly positive float."""
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
        raise ValueError(f"{name} must be a finite number > 0; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0; got {value!r}")
    return val


def _validate_nonneg_float(value: Any, name: str) -> float:
    """Validate that `value` is a finite non-negative float."""
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
        raise ValueError(f"{name} must be a finite number >= 0; got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be finite and >= 0; got {value!r}")
    return val


def _validate_nonneg_int(value: Any, name: str) -> int:
    """Validate that `value` is a non-negative integer."""
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer >= 0; got {value!r}")
    iv = int(value)
    if iv < 0:
        raise ValueError(f"{name} must be >= 0; got {value!r}")
    return iv


def _pack_rgb_uint8(rgb_u8: np.ndarray) -> np.ndarray:
    """Pack `(H, W, 3)` `uint8` RGB into `(H, W)` `uint32` `0xFFRRGGBB`."""
    r = rgb_u8[:, :, 0].astype(np.uint32)
    g = rgb_u8[:, :, 1].astype(np.uint32)
    b = rgb_u8[:, :, 2].astype(np.uint32)
    return np.uint32(0xFF000000) | (r << 16) | (g << 8) | b


def _extract_rgb_float64(image: np.ndarray | ImagePlus, name: str = "image") -> np.ndarray:
    """Extract `(H, W, 3)` `float64` RGB array from an ndarray or `COLOR_RGB` `ImagePlus`."""
    if isinstance(image, ImagePlus):
        nT, nZ, nC, h, w = image.planes.shape
        if image.image_type != COLOR_RGB:
            raise ValueError(
                f"{name} ImagePlus must have image_type=COLOR_RGB; got {image.image_type}"
            )
        if nT != 1 or nZ != 1 or nC != 1:
            raise ValueError(
                f"{name} must be a single 2D COLOR_RGB plane; got shape {(nT, nZ, nC, h, w)}"
            )
        if h <= 0 or w <= 0:
            raise ValueError(f"{name} cannot be empty; got shape {(h, w)}")
        return _unpack_packed_rgb_plane(image.plane(c=1, z=1, t=1))

    arr = np.asarray(image, dtype=np.float64)
    if arr.ndim != 3 or arr.shape[2] != 3 or arr.shape[0] <= 0 or arr.shape[1] <= 0:
        raise ValueError(
            f"{name} must have shape (H, W, 3) with H, W > 0; got {arr.shape}"
        )
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must contain only finite pixel intensities")
    return np.ascontiguousarray(arr, dtype=np.float64)


def _extract_label_array_2d(
    labels: np.ndarray | ImagePlus,
    expected_shape: tuple[int, int],
) -> np.ndarray:
    """Extract `(H, W)` non-negative `int32` label array matching `expected_shape`."""
    if isinstance(labels, ImagePlus):
        nT, nZ, nC, _, _ = labels.planes.shape
        if labels.image_type == COLOR_RGB or nT != 1 or nZ != 1 or nC != 1:
            raise ValueError("nuclei_labels must be a single-plane grayscale label ImagePlus")
        raw = np.asarray(labels.plane(c=1, z=1, t=1))
    else:
        raw = np.asarray(labels)
    if raw.shape != expected_shape:
        raise ValueError(
            f"nuclei_labels shape {raw.shape} does not match image spatial shape {expected_shape}"
        )
    if np.issubdtype(raw.dtype, np.integer):
        out = raw.astype(np.int32)
    elif np.issubdtype(raw.dtype, np.bool_):
        out = raw.astype(np.int32)
    else:
        if not np.all(np.isfinite(raw)):
            raise ValueError("nuclei_labels must contain finite label IDs")
        rounded = np.rint(raw)
        if not np.allclose(raw, rounded, atol=1e-9):
            raise ValueError("nuclei_labels must contain integer label IDs")
        out = rounded.astype(np.int32)
    if np.any(out < 0):
        raise ValueError("nuclei_labels must contain non-negative integers (>= 0)")
    return np.ascontiguousarray(out, dtype=np.int32)


def _extract_bool_mask_2d(
    mask_obj: np.ndarray | ImagePlus,
    expected_shape: tuple[int, int],
    name: str = "mask",
) -> np.ndarray:
    """Extract `(H, W)` boolean mask matching `expected_shape`."""
    if isinstance(mask_obj, ImagePlus):
        nT, nZ, nC, _, _ = mask_obj.planes.shape
        if nT != 1 or nZ != 1 or nC != 1:
            raise ValueError(f"{name} ImagePlus must be a single 2D plane")
        raw = np.asarray(mask_obj.plane(c=1, z=1, t=1))
    else:
        raw = np.asarray(mask_obj)
    if raw.shape != expected_shape:
        raise ValueError(
            f"{name} shape {raw.shape} does not match expected shape {expected_shape}"
        )
    return np.ascontiguousarray(raw != 0, dtype=np.bool_)


def _preserve_image_plus_metadata(src: ImagePlus, dst: ImagePlus) -> None:
    """Propagate spatial calibration, LUT metadata, and properties from `src` to `dst`."""
    cal = src._calibration if src._calibration is not None else src.calibration
    if cal is not None:
        dst.set_calibration(cal)
    dst.ignore_global_calibration = bool(src.ignore_global_calibration)
    if src.luts:
        dst.luts = [Lut(np.array(lut.palette), min=lut.min, max=lut.max) for lut in src.luts]
        dst._color_model = Lut(
            np.array(dst.luts[0].palette), min=dst.luts[0].min, max=dst.luts[0].max
        )
    dst.display_mode = src.display_mode
    dst.dimensions_set = bool(src.dimensions_set)
    for prop_key in src.props:
        dst.set_prop(prop_key, src.props[prop_key])
    if src._properties is not None:
        for prop_key in src._properties:
            dst.set_property(prop_key, src._properties[prop_key])


def _wrap_rgb_image_plus(
    rgb_u8: np.ndarray,
    source: np.ndarray | ImagePlus,
    suffix: str,
) -> ImagePlus:
    """Wrap `(H, W, 3)` `uint8` RGB array into a `COLOR_RGB` `ImagePlus`."""
    packed = _pack_rgb_uint8(rgb_u8)
    planes = ArrayPlanes(packed[np.newaxis, np.newaxis, np.newaxis, :, :])
    title = f"{source.title} ({suffix})" if isinstance(source, ImagePlus) else suffix
    out_imp = ImagePlus(title, planes, image_type=COLOR_RGB)
    if isinstance(source, ImagePlus):
        _preserve_image_plus_metadata(source, out_imp)
    return out_imp


# ---------------------------------------------------------------------------
# Stain matrix completion & exact 3-variable NNLS helpers
# ---------------------------------------------------------------------------


def _normalize_vector_1d(vec: np.ndarray, name: str) -> np.ndarray:
    """Return unit-norm `float64` 3-vector or raise `ValueError`."""
    arr = np.asarray(vec, dtype=np.float64)
    if arr.shape != (3,) or not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must be a finite length-3 vector; got shape {arr.shape}")
    norm = float(np.linalg.norm(arr))
    if norm <= _EPS:
        raise ValueError(f"{name} must have non-zero norm")
    return arr / norm


def _complete_third_stain_vector(v0: np.ndarray, v1: np.ndarray) -> np.ndarray:
    """Construct orthogonal unit 3rd vector via cross product with Gram-Schmidt fallback."""
    cross = np.cross(v0, v1)
    norm_c = float(np.linalg.norm(cross))
    if norm_c > 1e-8:
        return cross / norm_c
    # Gram-Schmidt fallback when v0 and v1 are nearly collinear
    basis = (
        np.array([1.0, 0.0, 0.0], dtype=np.float64),
        np.array([0.0, 1.0, 0.0], dtype=np.float64),
        np.array([0.0, 0.0, 1.0], dtype=np.float64),
    )
    best_vec = None
    best_norm = -1.0
    for e_k in basis:
        orth = e_k - float(np.dot(e_k, v0)) * v0
        n_orth = float(np.linalg.norm(orth))
        if n_orth > best_norm:
            best_norm = n_orth
            best_vec = orth
    if best_vec is None or best_norm <= _EPS:
        raise ValueError("Unable to complete orthogonal 3rd stain vector")
    return best_vec / best_norm


def _resolve_stain_matrix(
    stain: str,
    stain_matrix: np.ndarray | Sequence[Sequence[float]] | None,
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Resolve preset or custom `(2, 3)` / `(3, 3)` stain matrix into unit-row `(3, 3)`."""
    if stain_matrix is not None:
        mat = np.asarray(stain_matrix, dtype=np.float64)
        if mat.ndim != 2 or mat.shape[1] != 3 or mat.shape[0] not in (2, 3):
            raise ValueError(
                f"stain_matrix must have shape (2, 3) or (3, 3); got {mat.shape}"
            )
        if not np.all(np.isfinite(mat)):
            raise ValueError("stain_matrix must contain only finite entries")
        v0 = _normalize_vector_1d(mat[0], "stain_matrix[0]")
        v1 = _normalize_vector_1d(mat[1], "stain_matrix[1]")
        if mat.shape[0] == 2 or float(np.linalg.norm(mat[2])) <= _EPS:
            v2 = _complete_third_stain_vector(v0, v1)
            names: tuple[str, ...] = ("Stain 1", "Stain 2", "Residual")
        else:
            v2 = _normalize_vector_1d(mat[2], "stain_matrix[2]")
            names = ("Stain 1", "Stain 2", "Stain 3")
        return np.vstack((v0, v1, v2)), names

    if not isinstance(stain, str):
        raise ValueError(f"stain must be a string; got {stain!r}")
    canon_key = re.sub(r"\s+", " ", stain.strip().lower())
    if canon_key not in _STAIN_ALIASES:
        supported = ("H&E", "H-DAB", "H&E-DAB", "Masson", "PAS", "Giemsa", "FastRed-FastBlue-DAB")
        raise ValueError(f"Unknown stain preset {stain!r}; expected one of {supported}")
    preset_key = _STAIN_ALIASES[canon_key]
    names, raw_mat = _STAIN_PRESETS[preset_key]
    v0 = _normalize_vector_1d(raw_mat[0], f"{preset_key}[0]")
    v1 = _normalize_vector_1d(raw_mat[1], f"{preset_key}[1]")
    if raw_mat.shape[0] == 2:
        v2 = _complete_third_stain_vector(v0, v1)
    else:
        v2 = _normalize_vector_1d(raw_mat[2], f"{preset_key}[2]")
    return np.vstack((v0, v1, v2)), names


def _solve_nnls_3(od_flat: np.ndarray, stain_mat: np.ndarray) -> np.ndarray:
    """Exact vectorized 3-variable NNLS: min_{c >= 0} || c @ M - od ||_2^2 per pixel."""
    inv_m = np.linalg.pinv(stain_mat)
    c_ols = od_flat @ inv_m
    needs_proj = np.any(c_ols < 0.0, axis=1)
    if not np.any(needs_proj):
        return np.maximum(c_ols, 0.0)

    c_out = np.array(c_ols, dtype=np.float64)
    y_sub = od_flat[needs_proj]
    m_pts = y_sub.shape[0]

    # Start with zero candidate (0, 0, 0), residual = ||y||^2
    best_c = np.zeros((m_pts, 3), dtype=np.float64)
    best_err = np.sum(y_sub * y_sub, axis=1)

    # Check all non-empty faces of R_+^3: 3 singletons + 3 pairs
    subsets: tuple[tuple[int, ...], ...] = (
        (0,),
        (1,),
        (2,),
        (0, 1),
        (0, 2),
        (1, 2),
    )
    for cols in subsets:
        m_sub = stain_mat[list(cols), :]  # shape (k, 3)
        pinv_sub = np.linalg.pinv(m_sub)  # shape (3, k)
        c_face = y_sub @ pinv_sub  # shape (m_pts, k)
        feasible = np.all(c_face >= 0.0, axis=1)
        if not np.any(feasible):
            continue
        recon = c_face @ m_sub
        diff = y_sub - recon
        err = np.sum(diff * diff, axis=1)
        better = feasible & (err < best_err)
        if np.any(better):
            best_err[better] = err[better]
            best_c[better, :] = 0.0
            for idx_col, col_id in enumerate(cols):
                best_c[better, col_id] = c_face[better, idx_col]

    c_out[needs_proj] = best_c
    return c_out


# ---------------------------------------------------------------------------
# Pure-NumPy Otsu threshold & RLE connected-component filter
# ---------------------------------------------------------------------------


def _otsu_threshold_1d(vals: np.ndarray, n_bins: int = 256) -> float:
    """Compute Otsu intra-class variance minimizing threshold over finite values."""
    flat = np.asarray(vals, dtype=np.float64).ravel()
    if flat.size == 0:
        return 0.0
    vmin = float(np.min(flat))
    vmax = float(np.max(flat))
    if vmax - vmin <= _EPS:
        return vmin
    counts, edges = np.histogram(flat, bins=n_bins, range=(vmin, vmax))
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts_f = counts.astype(np.float64)
    total = float(np.sum(counts_f))
    if total <= 0.0:
        return vmin
    w_bg = np.cumsum(counts_f)
    w_fg = total - w_bg
    cum_sum = np.cumsum(counts_f * centers)
    total_sum = float(cum_sum[-1])

    valid = (w_bg > 0.0) & (w_fg > 0.0)
    if not np.any(valid):
        return vmin
    mean_bg = np.zeros_like(w_bg)
    mean_fg = np.zeros_like(w_fg)
    mean_bg[valid] = cum_sum[valid] / w_bg[valid]
    mean_fg[valid] = (total_sum - cum_sum[valid]) / w_fg[valid]
    between = np.zeros_like(w_bg)
    between[valid] = w_bg[valid] * w_fg[valid] * ((mean_bg[valid] - mean_fg[valid]) ** 2)
    best_idx = int(np.argmax(between))
    return float(centers[best_idx])


def _filter_mask_components_rle(
    mask: np.ndarray,
    min_area: int,
    *,
    keep_border_components: bool = False,
) -> np.ndarray:
    """Remove 4-connected True components with pixel area < `min_area` using RLE + Union-Find."""
    if min_area <= 1 or mask.size == 0:
        return np.array(mask, dtype=np.bool_)

    if mask.size >= 4096:
        from pyfiji.ext._common import scipy_ndimage

        ndimage = scipy_ndimage()
        if ndimage is not None:
            mask_b = np.asarray(mask, dtype=np.bool_)
            labels, n_comp = ndimage.label(mask_b)
            if n_comp == 0:
                return np.zeros_like(mask_b, dtype=np.bool_)
            areas_arr = np.bincount(labels.ravel(), minlength=n_comp + 1)
            keep_lut = areas_arr >= min_area
            keep_lut[0] = False
            if keep_border_components:
                border_ids = np.unique(
                    np.concatenate((labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]))
                )
                border_ids = border_ids[border_ids > 0]
                if border_ids.size > 0:
                    keep_lut[border_ids] = True
            return keep_lut[labels]

    h, w = mask.shape
    padded = np.zeros((h, w + 2), dtype=np.int8)
    padded[:, 1:-1] = mask.astype(np.int8)
    diffs = np.diff(padded, axis=1)
    starts_r, starts_c = np.nonzero(diffs == 1)
    _, ends_c = np.nonzero(diffs == -1)

    n_runs = int(starts_r.shape[0])
    if n_runs == 0:
        return np.zeros((h, w), dtype=np.bool_)

    parent = list(range(n_runs))
    areas = (ends_c - starts_c).astype(np.int64).tolist()
    touches_border = (
        (starts_r == 0)
        | (starts_r == (h - 1))
        | (starts_c == 0)
        | (ends_c == w)
    ).tolist()

    def _root(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    def _unite(a: int, b: int) -> None:
        ra = _root(a)
        rb = _root(b)
        if ra == rb:
            return
        if areas[ra] < areas[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        areas[ra] += areas[rb]
        touches_border[ra] = touches_border[ra] or touches_border[rb]

    # Slice runs per row in a single linear pass
    row_offsets = np.bincount(starts_r, minlength=h)
    row_start = np.zeros(h, dtype=np.int64)
    row_end = np.zeros(h, dtype=np.int64)
    cursor = 0
    for r in range(h):
        row_start[r] = cursor
        cursor += int(row_offsets[r])
        row_end[r] = cursor

    starts_list = starts_c.tolist()
    ends_list = ends_c.tolist()

    for r in range(1, h):
        p_begin = int(row_start[r - 1])
        p_finish = int(row_end[r - 1])
        c_begin = int(row_start[r])
        c_finish = int(row_end[r])
        if p_begin == p_finish or c_begin == c_finish:
            continue
        p_idx = p_begin
        for c_idx in range(c_begin, c_finish):
            c0 = starts_list[c_idx]
            c1 = ends_list[c_idx]
            while p_idx < p_finish and ends_list[p_idx] <= c0:
                p_idx += 1
            k = p_idx
            while k < p_finish and starts_list[k] < c1:
                _unite(k, c_idx)
                k += 1

    out = np.zeros((h, w), dtype=np.bool_)
    rows_list = starts_r.tolist()
    for idx in range(n_runs):
        rt = _root(idx)
        keep = areas[rt] >= min_area or (keep_border_components and touches_border[rt])
        if keep:
            out[rows_list[idx], starts_list[idx] : ends_list[idx]] = True
    return out


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def rgb_to_optical_density(
    image: np.ndarray | ImagePlus,
    *,
    white_level: float = 255.0,
    eps: float = 1.0,
) -> np.ndarray:
    """Convert `(H, W, 3)` RGB array or `COLOR_RGB` `ImagePlus` to Beer-Lambert optical density."""
    wl = _validate_positive_float(white_level, "white_level")
    eps_val = _validate_nonneg_float(eps, "eps")
    denom = wl + eps_val
    rgb_u8: np.ndarray | None = None
    raw_img: Any = image
    if isinstance(raw_img, ImagePlus):
        nT, nZ, nC, h, w = raw_img.planes.shape
        if raw_img.image_type != COLOR_RGB:
            raise ValueError(
                f"image ImagePlus must have image_type=COLOR_RGB; got {raw_img.image_type}"
            )
        if nT != 1 or nZ != 1 or nC != 1:
            raise ValueError(
                f"image must be a single 2D COLOR_RGB plane; got shape {(nT, nZ, nC, h, w)}"
            )
        if h <= 0 or w <= 0:
            raise ValueError(f"image cannot be empty; got shape {(h, w)}")
        from pyfiji.ext._common import unpack_rgb_uint8

        rgb_u8 = unpack_rgb_uint8(raw_img.plane(c=1, z=1, t=1))
    elif isinstance(raw_img, np.ndarray) and raw_img.dtype == np.uint8:
        if raw_img.ndim != 3 or raw_img.shape[2] != 3 or raw_img.shape[0] <= 0 or raw_img.shape[1] <= 0:
            raise ValueError(
                f"image must have shape (H, W, 3) with H, W > 0; got {raw_img.shape}"
            )
        rgb_u8 = raw_img

    if rgb_u8 is not None:
        numer_lut = np.arange(256, dtype=np.float64) + eps_val
        if eps_val == 0.0:
            numer_lut = np.maximum(numer_lut, _EPS)
        od_lut = -np.log10(numer_lut / denom)
        return od_lut[rgb_u8]

    rgb = _extract_rgb_float64(image, "image")
    numer = np.maximum(rgb, 0.0) + eps_val
    if eps_val == 0.0:
        numer = np.maximum(numer, _EPS)
    return -np.log10(numer / denom)


def optical_density_to_rgb(
    od: np.ndarray,
    *,
    white_level: float = 255.0,
    dtype: str | np.dtype = "uint8",
) -> np.ndarray:
    """Convert `(H, W, 3)` optical density array back to clipped RGB intensities."""
    wl = _validate_positive_float(white_level, "white_level")
    od_arr = np.asarray(od, dtype=np.float64)
    if od_arr.ndim != 3 or od_arr.shape[2] != 3 or od_arr.shape[0] <= 0 or od_arr.shape[1] <= 0:
        raise ValueError(
            f"od must have shape (H, W, 3) with H, W > 0; got {od_arr.shape}"
        )
    if not np.all(np.isfinite(od_arr)):
        raise ValueError("od must contain only finite values")

    target_dtype = np.dtype(dtype)
    rgb = wl * np.power(10.0, -od_arr)
    if np.issubdtype(target_dtype, np.integer):
        info = np.iinfo(target_dtype)
        hi = min(float(info.max), wl)
        return np.clip(np.rint(rgb), max(0.0, float(info.min)), hi).astype(target_dtype)
    if np.issubdtype(target_dtype, np.floating):
        return np.clip(rgb, 0.0, wl).astype(target_dtype)
    raise ValueError(f"Unsupported output dtype {dtype!r}")


def unmix_stains(
    image: np.ndarray | ImagePlus,
    *,
    stain: str = "H&E",
    stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
    nonneg: bool = False,
) -> StainUnmixResult:
    """Deconvolve brightfield RGB image into stain concentrations using Ruifrok & Johnston OD vectors."""
    mat, stain_names = _resolve_stain_matrix(stain, stain_matrix)
    od = rgb_to_optical_density(image, white_level=white_level)
    h, w, _ = od.shape
    od_flat = od.reshape(-1, 3)

    if nonneg:
        c_flat = _solve_nnls_3(od_flat, mat)
    else:
        inv_m = np.linalg.pinv(mat)
        c_flat = od_flat @ inv_m

    recon_flat = c_flat @ mat
    diff = od_flat - recon_flat
    residual_rms = float(np.sqrt(np.mean(diff * diff)))
    concentrations = np.ascontiguousarray(c_flat.T.reshape(3, h, w), dtype=np.float64)
    return StainUnmixResult(
        concentrations=concentrations,
        stain_matrix=mat,
        stain_names=stain_names,
        optical_density=od,
        residual_rms=residual_rms,
    )


def reconstruct_stain_rgb(
    stain_concentration: np.ndarray,
    stain_vector: np.ndarray | Sequence[float],
    *,
    white_level: float = 255.0,
) -> np.ndarray:
    """Render an isolated single-stain `(H, W)` concentration channel as `(H, W, 3)` `uint8` RGB."""
    conc = np.asarray(stain_concentration, dtype=np.float64)
    if conc.ndim != 2 or conc.shape[0] <= 0 or conc.shape[1] <= 0:
        raise ValueError(
            f"stain_concentration must be a non-empty 2D (H, W) array; got {conc.shape}"
        )
    if not np.all(np.isfinite(conc)):
        raise ValueError("stain_concentration must contain only finite values")
    vec = _normalize_vector_1d(np.asarray(stain_vector, dtype=np.float64), "stain_vector")
    od = conc[:, :, np.newaxis] * vec[np.newaxis, np.newaxis, :]
    return optical_density_to_rgb(od, white_level=white_level, dtype="uint8")


def estimate_stain_vectors_macenko(
    image: np.ndarray | ImagePlus,
    *,
    white_level: float = 255.0,
    od_threshold: float = 0.15,
    alpha: float = 1.0,
) -> np.ndarray:
    """Estimate dominant 2-stain OD vectors + orthogonal 3rd vector via Macenko SVD angular percentiles."""
    thresh = _validate_nonneg_float(od_threshold, "od_threshold")
    alpha_val = _validate_positive_float(alpha, "alpha")
    if alpha_val >= 50.0:
        raise ValueError(f"alpha must be in (0, 50); got {alpha!r}")

    od = rgb_to_optical_density(image, white_level=white_level)
    od_flat = od.reshape(-1, 3)
    od_norms = np.linalg.norm(od_flat, axis=1)
    od_hat = od_flat[od_norms >= thresh]
    if od_hat.shape[0] < 2:
        raise ValueError(
            f"Insufficient stained pixels above od_threshold={thresh} to estimate stain vectors"
        )

    cov = od_hat.T @ od_hat
    _, eigvecs = np.linalg.eigh(cov)
    v1 = eigvecs[:, 2]
    v2 = eigvecs[:, 1]

    mean_od = np.mean(od_hat, axis=0)
    if float(np.dot(mean_od, v1)) < 0.0:
        v1 = -v1

    proj = od_hat @ np.column_stack((v1, v2))
    phi = np.arctan2(proj[:, 1], proj[:, 0])
    phi_center = math.atan2(float(np.mean(proj[:, 1])), float(np.mean(proj[:, 0])))
    phi_wrapped = ((phi - phi_center + math.pi) % (2.0 * math.pi)) - math.pi + phi_center

    min_phi = float(np.percentile(phi_wrapped, alpha_val))
    max_phi = float(np.percentile(phi_wrapped, 100.0 - alpha_val))

    u1 = _normalize_vector_1d(math.cos(min_phi) * v1 + math.sin(min_phi) * v2, "u1")
    u2 = _normalize_vector_1d(math.cos(max_phi) * v1 + math.sin(max_phi) * v2, "u2")
    if float(np.sum(u1)) < 0.0:
        u1 = -u1
    if float(np.sum(u2)) < 0.0:
        u2 = -u2

    # Standard Macenko convention: Hematoxylin has larger Red OD than Eosin
    if u1[0] >= u2[0]:
        first, second = u1, u2
    else:
        first, second = u2, u1
    third = _complete_third_stain_vector(first, second)
    return np.vstack((first, second, third))


def _stain_99th_percentile_concentrations(
    od_flat: np.ndarray,
    stain_mat: np.ndarray,
    od_threshold: float,
) -> np.ndarray:
    """Compute 99th-percentile concentrations for the first two stains over stained pixels."""
    inv_m = np.linalg.pinv(stain_mat)
    c_all = od_flat @ inv_m
    od_norms = np.linalg.norm(od_flat, axis=1)
    stained = od_norms >= od_threshold
    c_sample = c_all[stained, :2] if int(np.count_nonzero(stained)) >= 2 else c_all[:, :2]
    max_c = np.percentile(c_sample, 99.0, axis=0)
    return np.maximum(max_c, _EPS)


def normalize_stain_macenko(
    source: np.ndarray | ImagePlus,
    *,
    reference: np.ndarray | ImagePlus | None = None,
    target_vectors: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
    od_threshold: float = 0.15,
    alpha: float = 1.0,
    return_image_plus: bool = False,
) -> np.ndarray | ImagePlus:
    """Normalize source brightfield stain colors and intensities using Macenko decomposition."""
    thresh = _validate_nonneg_float(od_threshold, "od_threshold")
    src_od = rgb_to_optical_density(source, white_level=white_level)
    h, w, _ = src_od.shape
    src_od_flat = src_od.reshape(-1, 3)
    src_vectors = estimate_stain_vectors_macenko(
        source, white_level=white_level, od_threshold=thresh, alpha=alpha
    )
    src_c = src_od_flat @ np.linalg.pinv(src_vectors)
    src_max_c = _stain_99th_percentile_concentrations(src_od_flat, src_vectors, thresh)

    if target_vectors is not None:
        tgt_vectors, _ = _resolve_stain_matrix("H&E", target_vectors)
    elif reference is not None:
        tgt_vectors = estimate_stain_vectors_macenko(
            reference, white_level=white_level, od_threshold=thresh, alpha=alpha
        )
    else:
        tgt_vectors, _ = _resolve_stain_matrix("H&E", None)

    if reference is not None:
        ref_od_flat = rgb_to_optical_density(reference, white_level=white_level).reshape(-1, 3)
        ref_max_c = _stain_99th_percentile_concentrations(ref_od_flat, tgt_vectors, thresh)
    else:
        ref_max_c = _MACENKO_DEFAULT_MAX_C

    scale = ref_max_c / src_max_c
    c_norm = src_c[:, :2] * scale[np.newaxis, :]
    od_norm = (c_norm @ tgt_vectors[:2, :]).reshape(h, w, 3)
    rgb_u8 = optical_density_to_rgb(od_norm, white_level=white_level, dtype="uint8")

    if isinstance(source, ImagePlus) or return_image_plus:
        return _wrap_rgb_image_plus(rgb_u8, source, "Macenko")
    return rgb_u8


def _rgb_to_ruderman_lab(rgb_flat: np.ndarray) -> np.ndarray:
    """Transform `(N, 3)` RGB float64 array into Ruderman `l-alpha-beta` log-cone space."""
    lms = rgb_flat @ _RGB_TO_LMS.T
    log_lms = np.log10(np.maximum(lms, 1e-4))
    return log_lms @ _LOG_LMS_TO_LAB.T


def _ruderman_lab_to_rgb_uint8(lab_flat: np.ndarray) -> np.ndarray:
    """Inverse Ruderman `l-alpha-beta` -> LMS -> clipped `uint8` RGB `(N, 3)`."""
    log_lms = lab_flat @ _LAB_TO_LOG_LMS.T
    lms = np.power(10.0, np.clip(log_lms, -6.0, 6.0))
    rgb = lms @ _LMS_TO_RGB.T
    return np.clip(np.rint(rgb), 0.0, 255.0).astype(np.uint8)


def normalize_color_reinhard(
    source: np.ndarray | ImagePlus,
    reference: np.ndarray | ImagePlus,
    *,
    mask: np.ndarray | ImagePlus | tuple[Any, Any] | None = None,
    return_image_plus: bool = False,
) -> np.ndarray | ImagePlus:
    """Match color statistics in Ruderman `l-alpha-beta` space from `source` to `reference`."""
    src_rgb = _extract_rgb_float64(source, "source")
    ref_rgb = _extract_rgb_float64(reference, "reference")
    sh, sw, _ = src_rgb.shape
    rh, rw, _ = ref_rgb.shape

    src_mask: np.ndarray | None = None
    ref_mask: np.ndarray | None = None
    if mask is not None:
        if isinstance(mask, tuple):
            if len(mask) != 2:
                raise ValueError("Tuple mask must have length 2: (source_mask, reference_mask)")
            if mask[0] is not None:
                src_mask = _extract_bool_mask_2d(mask[0], (sh, sw), "mask[0]")
            if mask[1] is not None:
                ref_mask = _extract_bool_mask_2d(mask[1], (rh, rw), "mask[1]")
        else:
            src_mask = _extract_bool_mask_2d(mask, (sh, sw), "mask")
            if (rh, rw) == (sh, sw):
                ref_mask = src_mask

    if src_mask is not None and not np.any(src_mask):
        raise ValueError("source mask must contain at least one True pixel")
    if ref_mask is not None and not np.any(ref_mask):
        raise ValueError("reference mask must contain at least one True pixel")

    src_lab = _rgb_to_ruderman_lab(src_rgb.reshape(-1, 3))
    ref_lab = _rgb_to_ruderman_lab(ref_rgb.reshape(-1, 3))

    src_sample = src_lab[src_mask.ravel()] if src_mask is not None else src_lab
    ref_sample = ref_lab[ref_mask.ravel()] if ref_mask is not None else ref_lab

    src_mean = np.mean(src_sample, axis=0)
    src_std = np.std(src_sample, axis=0)
    ref_mean = np.mean(ref_sample, axis=0)
    ref_std = np.std(ref_sample, axis=0)

    scale = np.where(src_std > _EPS, ref_std / np.maximum(src_std, _EPS), 1.0)
    if src_mask is not None:
        out_lab = np.array(src_lab, dtype=np.float64)
        flat_mask = src_mask.ravel()
        out_lab[flat_mask] = (src_lab[flat_mask] - src_mean) * scale + ref_mean
        rgb_out_u8 = _ruderman_lab_to_rgb_uint8(out_lab).reshape(sh, sw, 3)
        orig_u8 = np.clip(np.rint(src_rgb), 0.0, 255.0).astype(np.uint8)
        rgb_u8 = np.where(src_mask[:, :, np.newaxis], rgb_out_u8, orig_u8)
    else:
        out_lab = (src_lab - src_mean) * scale + ref_mean
        rgb_u8 = _ruderman_lab_to_rgb_uint8(out_lab).reshape(sh, sw, 3)

    if isinstance(source, ImagePlus) or return_image_plus:
        return _wrap_rgb_image_plus(rgb_u8, source, "Reinhard")
    return rgb_u8


def segment_tissue_foreground(
    image: np.ndarray | ImagePlus,
    *,
    saturation_min: float = 0.05,
    brightness_max: float = 235.0,
    min_od: float = 0.05,
    min_area: int = 64,
) -> np.ndarray:
    """Segment brightfield tissue foreground mask via Otsu + OD/brightness/saturation gating."""
    sat_min = _validate_nonneg_float(saturation_min, "saturation_min")
    bright_max = _validate_nonneg_float(brightness_max, "brightness_max")
    od_min = _validate_nonneg_float(min_od, "min_od")
    area_min = _validate_nonneg_int(min_area, "min_area")

    rgb = _extract_rgb_float64(image, "image")
    rgb_clip = np.clip(rgb, 0.0, 255.0)
    c_max = np.max(rgb_clip, axis=2)
    c_min = np.min(rgb_clip, axis=2)
    saturation = np.where(c_max > 0.0, (c_max - c_min) / np.maximum(c_max, _EPS), 0.0)
    brightness = np.mean(rgb_clip, axis=2)

    od = rgb_to_optical_density(rgb_clip, white_level=255.0, eps=1.0)
    od_level = np.max(od, axis=2)
    otsu_od = _otsu_threshold_1d(od_level)

    gate = (od_level >= od_min) & ((brightness <= bright_max) | (saturation >= sat_min))
    if np.any(brightness > bright_max):
        raw_mask = gate & (
            (od_level >= otsu_od)
            | (saturation >= sat_min)
            | (brightness <= (bright_max * 0.85))
        )
    else:
        raw_mask = gate

    if area_min <= 1:
        return np.ascontiguousarray(raw_mask, dtype=np.bool_)

    # Remove small foreground debris, then fill small interior holes not touching the border
    cleaned_fg = _filter_mask_components_rle(raw_mask, area_min, keep_border_components=False)
    bg_kept = _filter_mask_components_rle(~cleaned_fg, area_min, keep_border_components=True)
    return np.ascontiguousarray(~bg_kept, dtype=np.bool_)


def quantify_stain_hscore(
    image: np.ndarray | ImagePlus,
    nuclei_labels: np.ndarray | ImagePlus,
    *,
    stain: str = "H-DAB",
    target_stain_index: int = 1,
    thresholds: tuple[float, float, float] | Sequence[float] = (0.15, 0.35, 0.60),
    stain_matrix: np.ndarray | Sequence[Sequence[float]] | None = None,
    white_level: float = 255.0,
) -> HScoreResult:
    """Quantify per-nucleus target stain OD and clinical H-score (0..300) over `nuclei_labels`."""
    idx = _validate_nonneg_int(target_stain_index, "target_stain_index")
    if idx not in (0, 1, 2):
        raise ValueError(f"target_stain_index must be 0, 1, or 2; got {target_stain_index!r}")

    thresh_seq = tuple(float(t) for t in thresholds)
    if len(thresh_seq) != 3:
        raise ValueError(f"thresholds must have length 3; got {len(thresh_seq)}")
    for pos, tv in enumerate(thresh_seq):
        if not math.isfinite(tv) or tv < 0.0:
            raise ValueError(f"thresholds[{pos}] must be finite and >= 0; got {tv!r}")
    t1, t2, t3 = thresh_seq
    if not (t1 <= t2 <= t3):
        raise ValueError(f"thresholds must be non-decreasing (t1 <= t2 <= t3); got {thresh_seq}")

    unmix = unmix_stains(
        image,
        stain=stain,
        stain_matrix=stain_matrix,
        white_level=white_level,
        nonneg=True,
    )
    target_conc = unmix.concentrations[idx]
    h, w = target_conc.shape
    lbl_arr = _extract_label_array_2d(nuclei_labels, (h, w))

    fg = lbl_arr > 0
    if not np.any(fg):
        return HScoreResult(
            h_score=0.0,
            positive_fraction=0.0,
            grade_counts={"0": 0, "1+": 0, "2+": 0, "3+": 0},
            grade_percentages={"0": 0.0, "1+": 0.0, "2+": 0.0, "3+": 0.0},
            cell_grades=np.empty((0,), dtype=np.int32),
            cell_mean_od=np.empty((0,), dtype=np.float64),
            cell_labels=np.empty((0,), dtype=np.int32),
            stain_channel_index=idx,
        )

    fg_labels = lbl_arr[fg]
    fg_vals = target_conc[fg]
    unique_labels, inverse_idx = np.unique(fg_labels, return_inverse=True)
    pix_counts = np.bincount(inverse_idx)
    od_sums = np.bincount(inverse_idx, weights=fg_vals)
    cell_mean_od = (od_sums / pix_counts).astype(np.float64)
    cell_labels = unique_labels.astype(np.int32)

    cell_grades = np.zeros(cell_mean_od.shape, dtype=np.int32)
    cell_grades[cell_mean_od >= t1] = 1
    cell_grades[cell_mean_od >= t2] = 2
    cell_grades[cell_mean_od >= t3] = 3

    n0 = int(np.count_nonzero(cell_grades == 0))
    n1 = int(np.count_nonzero(cell_grades == 1))
    n2 = int(np.count_nonzero(cell_grades == 2))
    n3 = int(np.count_nonzero(cell_grades == 3))
    n_cells = int(cell_grades.shape[0])

    p0 = 100.0 * n0 / n_cells
    p1 = 100.0 * n1 / n_cells
    p2 = 100.0 * n2 / n_cells
    p3 = 100.0 * n3 / n_cells

    h_score = min(300.0, max(0.0, 1.0 * p1 + 2.0 * p2 + 3.0 * p3))
    pos_frac = float((n1 + n2 + n3) / n_cells)

    return HScoreResult(
        h_score=float(h_score),
        positive_fraction=pos_frac,
        grade_counts={"0": n0, "1+": n1, "2+": n2, "3+": n3},
        grade_percentages={"0": p0, "1+": p1, "2+": p2, "3+": p3},
        cell_grades=cell_grades,
        cell_mean_od=cell_mean_od,
        cell_labels=cell_labels,
        stain_channel_index=idx,
    )
