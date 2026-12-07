"""Comprehensive tests for `pyfiji.ext.pathology` (B41-2)."""
from __future__ import annotations

import ast
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import pathology
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import grayscale

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_PATHOLOGY_PATH = _REPO_ROOT / "src" / "pyfiji" / "ext" / "pathology.py"
_TEST_PATH = pathlib.Path(__file__).resolve()

_FORBIDDEN_NAMES = frozenset(
    {
        "run",
        "open",
        "close",
        "show",
        "read",
        "write",
        "reset",
        "update",
        "draw",
        "copy",
        "get",
        "set",
        "clear",
        "items",
        "keys",
        "values",
        "split",
        "join",
        "load",
        "save",
        "apply",
        "process",
        "filter",
        "getattr",
        "connect",
        "NotTranscribed",
    }
)


def _pack_rgb(rgb_u8: np.ndarray) -> np.ndarray:
    u8 = np.asarray(rgb_u8, dtype=np.uint32)
    return np.uint32(0xFF000000) | (u8[:, :, 0] << 16) | (u8[:, :, 1] << 8) | u8[:, :, 2]


def _make_rgb_image_plus(
    rgb_u8: np.ndarray,
    *,
    title: str = "slide",
    pixel_width: float = 0.25,
    pixel_height: float = 0.25,
) -> ImagePlus:
    packed = _pack_rgb(rgb_u8)
    planes = ArrayPlanes(packed[np.newaxis, np.newaxis, np.newaxis, :, :])
    imp = ImagePlus(title, planes, image_type=COLOR_RGB)
    cal = Calibration(pixel_width=pixel_width, pixel_height=pixel_height)
    cal.set_unit("um")
    imp.set_calibration(cal)
    imp.set_prop("stain", "H&E")
    imp.set_property("Info", "pathology-test")
    return imp


def _synthesize_beer_lambert_rgb(
    concentrations: np.ndarray,
    stain_vectors: np.ndarray,
    *,
    white_level: float = 255.0,
) -> np.ndarray:
    """Synthesize `(H, W, 3)` uint8 brightfield RGB from `(K, H, W)` concentrations."""
    od = np.einsum("khw,kc->hwc", concentrations, stain_vectors)
    rgb = white_level * np.power(10.0, -od)
    return np.clip(np.rint(rgb), 0.0, white_level).astype(np.uint8)


# ---------------------------------------------------------------------------
# Hygiene, LF-only, and zero-PySide6 tests
# ---------------------------------------------------------------------------


def test_lf_only_hygiene_and_forbidden_names():
    for path in (_PATHOLOGY_PATH, _TEST_PATH):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {path}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected in {path}"

    src = _PATHOLOGY_PATH.read_text(encoding="utf-8")
    assert src.startswith('"""NOT A TRANSCRIPTION — ')
    assert "NotTranscribed" not in src
    assert "getattr(" not in src
    assert ".connect(" not in src
    assert ".java:" not in src
    for pkg in ("PySide6", "scipy", "skimage", "PIL", "sklearn"):
        assert f"import {pkg}" not in src
        assert f"from {pkg}" not in src

    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.name not in _FORBIDDEN_NAMES, f"Forbidden def name: {node.name}"
        elif isinstance(node, ast.Name):
            assert node.id not in _FORBIDDEN_NAMES, f"Forbidden name: {node.id}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in _FORBIDDEN_NAMES, f"Forbidden attr: {node.attr}"
        elif isinstance(node, ast.keyword) and node.arg is not None:
            assert node.arg not in _FORBIDDEN_NAMES, f"Forbidden kwarg: {node.arg}"


def test_fresh_subprocess_zero_pyside6():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "import pyfiji.ext.pathology as pat; "
        "assert 'PySide6' in sys.modules and sys.modules['PySide6'] is None; "
        "img = np.full((16, 16, 3), 240, dtype=np.uint8); "
        "img[4:12, 4:12] = [80, 70, 140]; "
        "od = pat.rgb_to_optical_density(img); "
        "assert od.shape == (16, 16, 3); "
        "rec = pat.optical_density_to_rgb(od); "
        "assert rec.shape == (16, 16, 3) and rec.dtype == np.uint8; "
        "unmix = pat.unmix_stains(img, stain='H&E'); "
        "assert unmix.concentrations.shape == (3, 16, 16); "
        "fg = pat.segment_tissue_foreground(img, min_area=4); "
        "assert fg.dtype == np.bool_ and fg.shape == (16, 16)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_public_all_exports():
    expected = [
        "StainUnmixResult",
        "HScoreResult",
        "rgb_to_optical_density",
        "optical_density_to_rgb",
        "unmix_stains",
        "reconstruct_stain_rgb",
        "estimate_stain_vectors_macenko",
        "normalize_stain_macenko",
        "normalize_color_reinhard",
        "segment_tissue_foreground",
        "quantify_stain_hscore",
    ]
    assert pathology.__all__ == expected
    for sym in expected:
        assert hasattr(pathology, sym)


# ---------------------------------------------------------------------------
# Beer-Lambert OD <-> RGB tests
# ---------------------------------------------------------------------------


def test_beer_lambert_roundtrip_and_image_plus():
    ramp = np.arange(256, dtype=np.uint8)
    rgb = np.stack((ramp, np.roll(ramp, 64), np.roll(ramp, 128)), axis=-1)[np.newaxis, :, :]

    od_default = pathology.rgb_to_optical_density(rgb)
    assert od_default.dtype == np.float64
    assert od_default.shape == rgb.shape
    assert np.all(np.isfinite(od_default))

    # White (255, 255, 255) maps to OD = 0.0
    white = np.full((2, 2, 3), 255, dtype=np.uint8)
    np.testing.assert_allclose(pathology.rgb_to_optical_density(white), 0.0, atol=1e-15)

    # Black (0, 0, 0) avoids log(0) singularity cleanly
    black = np.zeros((2, 2, 3), dtype=np.uint8)
    od_black = pathology.rgb_to_optical_density(black, eps=1.0)
    np.testing.assert_allclose(od_black, math.log10(256.0), atol=1e-12)
    od_black_zero_eps = pathology.rgb_to_optical_density(black, eps=0.0)
    assert np.all(np.isfinite(od_black_zero_eps))

    # Inverse Beer-Lambert round-trip accuracy
    rec_u8 = pathology.optical_density_to_rgb(od_default)
    assert rec_u8.dtype == np.uint8
    assert np.max(np.abs(rec_u8.astype(np.int32) - rgb.astype(np.int32))) <= 1

    # Exact uint8 recovery on [1..255] when eps=0.0
    pos_rgb = np.clip(rgb, 1, 255)
    od_exact = pathology.rgb_to_optical_density(pos_rgb, eps=0.0)
    rec_exact = pathology.optical_density_to_rgb(od_exact)
    np.testing.assert_array_equal(rec_exact, pos_rgb)

    # Float [0, 1] round-trip
    flt = np.linspace(0.05, 1.0, 48, dtype=np.float64).reshape(4, 4, 3)
    od_flt = pathology.rgb_to_optical_density(flt, white_level=1.0, eps=0.0)
    rec_flt = pathology.optical_density_to_rgb(od_flt, white_level=1.0, dtype="float64")
    np.testing.assert_allclose(rec_flt, flt, atol=1e-12)

    # COLOR_RGB ImagePlus parity
    rgb_2d = np.broadcast_to(rgb, (8, 256, 3)).copy()
    imp = _make_rgb_image_plus(rgb_2d)
    np.testing.assert_allclose(
        pathology.rgb_to_optical_density(imp),
        pathology.rgb_to_optical_density(rgb_2d),
        atol=1e-15,
    )

    # Error handling
    gray_imp = ImagePlus("g", ArrayPlanes(np.zeros((1, 1, 1, 4, 4), dtype=np.uint8)), image_type=GRAY8)
    with pytest.raises(ValueError):
        pathology.rgb_to_optical_density(gray_imp)
    with pytest.raises(ValueError):
        pathology.rgb_to_optical_density(np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(ValueError):
        pathology.rgb_to_optical_density(white, white_level=0.0)


# ---------------------------------------------------------------------------
# Ruifrok & Johnston stain unmixing & reconstruction
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "preset",
    ["H&E", "H-DAB", "H&E-DAB", "Masson", "PAS", "Giemsa", "FastRed-FastBlue-DAB"],
)
def test_unmix_stains_all_presets_and_unit_vectors(preset: str):
    rng = np.random.default_rng(123)
    img = rng.integers(40, 240, size=(24, 24, 3), dtype=np.uint8)
    res = pathology.unmix_stains(img, stain=preset)
    assert isinstance(res, pathology.StainUnmixResult)
    assert res.concentrations.shape == (3, 24, 24)
    assert res.concentrations.dtype == np.float64
    assert res.stain_matrix.shape == (3, 3)
    assert res.stain_matrix.dtype == np.float64
    assert len(res.stain_names) == 3
    assert res.optical_density.shape == (24, 24, 3)
    assert res.residual_rms >= 0.0 and res.residual_rms < 1e-12
    np.testing.assert_allclose(np.linalg.norm(res.stain_matrix, axis=1), 1.0, atol=1e-12)


def test_unmix_stains_synthetic_he_and_hdab_phantoms():
    # Synthetic H&E phantom using exact preset stain vectors
    h_vec = np.array([0.644211, 0.716556, 0.266844], dtype=np.float64)
    e_vec = np.array([0.092789, 0.954111, 0.283111], dtype=np.float64)
    h_vec /= np.linalg.norm(h_vec)
    e_vec /= np.linalg.norm(e_vec)

    c_h = np.zeros((32, 32), dtype=np.float64)
    c_e = np.zeros((32, 32), dtype=np.float64)
    c_h[4:16, 4:16] = 0.7
    c_e[16:28, 16:28] = 0.6
    c_h[8:24, 12:20] += 0.3
    c_e[8:24, 12:20] += 0.3
    rgb = _synthesize_beer_lambert_rgb(np.stack((c_h, c_e), axis=0), np.vstack((h_vec, e_vec)))

    res = pathology.unmix_stains(rgb, stain="H&E")
    assert res.stain_names == ("Hematoxylin", "Eosin", "Residual")
    np.testing.assert_allclose(res.concentrations[0], c_h, atol=0.03)
    np.testing.assert_allclose(res.concentrations[1], c_e, atol=0.03)
    np.testing.assert_allclose(res.concentrations[2], 0.0, atol=0.03)

    # Reconstruct isolated hematoxylin channel (blue-purple: B > R, B > G)
    h_rgb = pathology.reconstruct_stain_rgb(res.concentrations[0], res.stain_matrix[0])
    assert h_rgb.shape == (32, 32, 3) and h_rgb.dtype == np.uint8
    h_roi = h_rgb[6:10, 6:10].mean(axis=(0, 1))
    assert h_roi[2] > h_roi[0] and h_roi[2] > h_roi[1]
    np.testing.assert_array_equal(h_rgb[0, 0], np.array([255, 255, 255], dtype=np.uint8))

    # Synthetic H-DAB phantom
    h_dab = np.array([0.650, 0.704, 0.286], dtype=np.float64)
    d_dab = np.array([0.268, 0.570, 0.776], dtype=np.float64)
    h_dab /= np.linalg.norm(h_dab)
    d_dab /= np.linalg.norm(d_dab)
    c0 = np.full((16, 16), 0.3)
    c1 = np.zeros((16, 16))
    c1[4:12, 4:12] = 0.7
    hdab_rgb = _synthesize_beer_lambert_rgb(np.stack((c0, c1), axis=0), np.vstack((h_dab, d_dab)))
    res_hdab = pathology.unmix_stains(hdab_rgb, stain="H-DAB")
    assert res_hdab.stain_names == ("Hematoxylin", "DAB", "Residual")
    np.testing.assert_allclose(res_hdab.concentrations[0], c0, atol=0.015)
    np.testing.assert_allclose(res_hdab.concentrations[1], c1, atol=0.015)


def test_unmix_custom_2x3_3x3_and_nnls():
    # Custom 2x3 matrix gets orthogonal 3rd vector completion
    custom_2x3 = np.array([[0.7, 0.6, 0.2], [0.1, 0.9, 0.4]], dtype=np.float64)
    img = np.full((10, 10, 3), 200, dtype=np.uint8)
    img[2:8, 2:8] = [100, 120, 180]
    res_2x3 = pathology.unmix_stains(img, stain_matrix=custom_2x3)
    assert res_2x3.stain_matrix.shape == (3, 3)
    np.testing.assert_allclose(np.dot(res_2x3.stain_matrix[0], res_2x3.stain_matrix[2]), 0.0, atol=1e-12)
    np.testing.assert_allclose(np.dot(res_2x3.stain_matrix[1], res_2x3.stain_matrix[2]), 0.0, atol=1e-12)

    # Custom 3x3 with zero 3rd row also completes orthogonally
    custom_3x3_zero = np.vstack((custom_2x3, np.zeros((1, 3), dtype=np.float64)))
    res_3z = pathology.unmix_stains(img, stain_matrix=custom_3x3_zero)
    np.testing.assert_allclose(res_3z.stain_matrix, res_2x3.stain_matrix, atol=1e-12)

    # Collinear 2x3 triggers Gram-Schmidt fallback cleanly
    collinear = np.array([[0.6, 0.7, 0.3], [1.2, 1.4, 0.6]], dtype=np.float64)
    res_col = pathology.unmix_stains(img, stain_matrix=collinear, nonneg=True)
    assert res_col.stain_matrix.shape == (3, 3)
    np.testing.assert_allclose(np.dot(res_col.stain_matrix[0], res_col.stain_matrix[2]), 0.0, atol=1e-12)
    assert np.all(res_col.concentrations >= 0.0)

    # NNLS strictly non-negative and beats naive OLS clamping on off-cone OD
    # Construct pixel whose unconstrained OLS has a negative entry
    M = pathology.unmix_stains(img, stain="H&E").stain_matrix
    od_off = np.array([[[0.8, 0.05, 0.05]]], dtype=np.float64)
    rgb_off = pathology.optical_density_to_rgb(od_off)
    res_ols = pathology.unmix_stains(rgb_off, stain="H&E", nonneg=False)
    res_nnls = pathology.unmix_stains(rgb_off, stain="H&E", nonneg=True)
    assert np.min(res_ols.concentrations) < 0.0
    assert np.all(res_nnls.concentrations >= 0.0)
    naive_clamp = np.maximum(res_ols.concentrations[:, 0, 0], 0.0)
    err_naive = float(np.linalg.norm(naive_clamp @ M - res_nnls.optical_density[0, 0]))
    err_nnls = float(np.linalg.norm(res_nnls.concentrations[:, 0, 0] @ M - res_nnls.optical_density[0, 0]))
    assert err_nnls <= err_naive + 1e-12


# ---------------------------------------------------------------------------
# Macenko estimation & normalization
# ---------------------------------------------------------------------------


def _make_he_slide(
    v1: np.ndarray,
    v2: np.ndarray,
    scale1: float,
    scale2: float,
    seed: int,
    shape: tuple[int, int] = (64, 64),
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = shape
    c1 = np.zeros((h, w), dtype=np.float64)
    c2 = np.zeros((h, w), dtype=np.float64)
    # Pure stain 1 nuclei patches, pure stain 2 stroma patches, mixed region, and white glass border
    c1[6:28, 6:28] = scale1 * rng.uniform(0.5, 1.0, size=(22, 22))
    c2[6:28, 34:58] = scale2 * rng.uniform(0.5, 1.0, size=(22, 24))
    c1[34:58, 6:58] = 0.6 * scale1 * rng.uniform(0.4, 1.0, size=(24, 52))
    c2[34:58, 6:58] = 0.6 * scale2 * rng.uniform(0.4, 1.0, size=(24, 52))
    return _synthesize_beer_lambert_rgb(np.stack((c1, c2), axis=0), np.vstack((v1, v2)))


def test_macenko_vector_recovery_and_normalization():
    v_h = np.array([0.62, 0.72, 0.31], dtype=np.float64)
    v_e = np.array([0.10, 0.94, 0.32], dtype=np.float64)
    v_h /= np.linalg.norm(v_h)
    v_e /= np.linalg.norm(v_e)
    src = _make_he_slide(v_h, v_e, scale1=0.8, scale2=0.6, seed=11)

    est = pathology.estimate_stain_vectors_macenko(src, od_threshold=0.15, alpha=1.0)
    assert est.shape == (3, 3)
    np.testing.assert_allclose(np.linalg.norm(est, axis=1), 1.0, atol=1e-12)
    assert float(np.dot(est[0], v_h)) > 0.995
    assert float(np.dot(est[1], v_e)) > 0.995
    np.testing.assert_allclose(np.dot(est[0], est[2]), 0.0, atol=1e-12)
    np.testing.assert_allclose(np.dot(est[1], est[2]), 0.0, atol=1e-12)

    # Identity Macenko normalization keeps image accurate
    ident = pathology.normalize_stain_macenko(src, reference=src)
    assert ident.shape == src.shape and ident.dtype == np.uint8
    assert float(np.mean(np.abs(ident.astype(np.float64) - src.astype(np.float64)))) < 1.5

    # Cross-slide normalization shifts stain vectors & intensity toward reference
    ref_h = np.array([0.68, 0.68, 0.27], dtype=np.float64)
    ref_e = np.array([0.07, 0.98, 0.18], dtype=np.float64)
    ref_h /= np.linalg.norm(ref_h)
    ref_e /= np.linalg.norm(ref_e)
    ref = _make_he_slide(ref_h, ref_e, scale1=1.4, scale2=1.1, seed=22)

    normed = pathology.normalize_stain_macenko(src, reference=ref)
    est_normed = pathology.estimate_stain_vectors_macenko(normed, od_threshold=0.15, alpha=1.0)
    assert float(np.dot(est_normed[0], ref_h)) > 0.99
    assert float(np.dot(est_normed[1], ref_e)) > 0.99

    # White glass border stays near 255
    assert float(np.mean(normed[0:4, 0:4])) > 252.0

    # Target vectors without reference & default call
    norm_default = pathology.normalize_stain_macenko(src)
    assert norm_default.shape == src.shape and norm_default.dtype == np.uint8
    norm_tv = pathology.normalize_stain_macenko(src, target_vectors=np.vstack((ref_h, ref_e)))
    assert norm_tv.shape == src.shape and norm_tv.dtype == np.uint8

    # ImagePlus calibration preservation
    src_imp = _make_rgb_image_plus(src, title="src_slide", pixel_width=0.45, pixel_height=0.45)
    out_imp = pathology.normalize_stain_macenko(src_imp, reference=ref)
    assert isinstance(out_imp, ImagePlus)
    assert out_imp.image_type == COLOR_RGB
    assert out_imp.calibration.pixel_width == pytest.approx(0.45)
    assert out_imp.get_prop("stain") == "H&E"
    assert out_imp.get_property("Info") == "pathology-test"

    # return_image_plus=True on ndarray
    out_imp2 = pathology.normalize_stain_macenko(src, reference=ref, return_image_plus=True)
    assert isinstance(out_imp2, ImagePlus)
    assert out_imp2.image_type == COLOR_RGB

    # Blank image raises ValueError
    blank = np.full((16, 16, 3), 255, dtype=np.uint8)
    with pytest.raises(ValueError):
        pathology.estimate_stain_vectors_macenko(blank)


# ---------------------------------------------------------------------------
# Reinhard color normalization
# ---------------------------------------------------------------------------


def test_reinhard_moment_matching_masked_and_image_plus():
    rng = np.random.default_rng(303)
    src = rng.integers(80, 210, size=(48, 48, 3), dtype=np.uint8)
    ref = rng.integers(40, 170, size=(40, 40, 3), dtype=np.uint8)

    out = pathology.normalize_color_reinhard(src, ref)
    assert out.shape == src.shape and out.dtype == np.uint8

    out_lab = pathology._rgb_to_ruderman_lab(out.reshape(-1, 3).astype(np.float64))
    ref_lab = pathology._rgb_to_ruderman_lab(ref.reshape(-1, 3).astype(np.float64))
    np.testing.assert_allclose(np.mean(out_lab, axis=0), np.mean(ref_lab, axis=0), atol=0.02)
    np.testing.assert_allclose(np.std(out_lab, axis=0), np.std(ref_lab, axis=0), atol=0.02)

    # Masked tissue support leaves background untouched while matching tissue moments
    src_masked = np.full((48, 48, 3), 250, dtype=np.uint8)
    tissue = np.zeros((48, 48), dtype=bool)
    tissue[10:38, 10:38] = True
    src_masked[tissue] = rng.integers(70, 180, size=(int(np.count_nonzero(tissue)), 3), dtype=np.uint8)

    out_masked = pathology.normalize_color_reinhard(src_masked, ref, mask=tissue)
    np.testing.assert_array_equal(out_masked[~tissue], src_masked[~tissue])
    out_t_lab = pathology._rgb_to_ruderman_lab(out_masked[tissue].astype(np.float64))
    np.testing.assert_allclose(np.mean(out_t_lab, axis=0), np.mean(ref_lab, axis=0), atol=0.03)
    np.testing.assert_allclose(np.std(out_t_lab, axis=0), np.std(ref_lab, axis=0), atol=0.03)

    # Tuple mask (src_mask, ref_mask)
    ref_mask = np.ones((40, 40), dtype=bool)
    ref_mask[:5, :5] = False
    out_tuple = pathology.normalize_color_reinhard(src_masked, ref, mask=(tissue, ref_mask))
    np.testing.assert_array_equal(out_tuple[~tissue], src_masked[~tissue])

    # ImagePlus calibration preservation
    src_imp = _make_rgb_image_plus(src, title="reinhard_src", pixel_width=0.5, pixel_height=0.5)
    out_imp = pathology.normalize_color_reinhard(src_imp, ref)
    assert isinstance(out_imp, ImagePlus)
    assert out_imp.image_type == COLOR_RGB
    assert out_imp.calibration.pixel_width == pytest.approx(0.5)
    assert out_imp.get_prop("stain") == "H&E"


# ---------------------------------------------------------------------------
# Tissue foreground segmentation
# ---------------------------------------------------------------------------


def test_segment_tissue_foreground_glass_debris_and_hole_cleanup():
    # Blank glass slide -> all False
    glass = np.full((64, 64, 3), 248, dtype=np.uint8)
    mask_blank = pathology.segment_tissue_foreground(glass)
    assert mask_blank.dtype == np.bool_
    assert mask_blank.shape == (64, 64)
    assert not np.any(mask_blank)

    # Synthetic slide with main tissue block, small debris speck, and small interior hole
    slide = np.full((96, 96, 3), 246, dtype=np.uint8)
    slide[20:70, 20:70] = [180, 110, 160]  # 50x50 = 2500 px stained tissue
    slide[35:39, 35:39] = [246, 246, 246]  # 4x4 = 16 px < 64 interior hole -> filled
    slide[5:8, 5:8] = [80, 60, 120]  # 3x3 = 9 px < 64 debris speck -> removed

    mask = pathology.segment_tissue_foreground(slide, min_area=64)
    assert mask.dtype == np.bool_
    assert np.all(mask[20:70, 20:70])  # interior hole filled
    assert not np.any(mask[5:8, 5:8])  # small debris removed
    assert not np.any(mask[:15, :15])  # glass excluded

    # ImagePlus input parity
    imp = _make_rgb_image_plus(slide)
    np.testing.assert_array_equal(pathology.segment_tissue_foreground(imp, min_area=64), mask)


# ---------------------------------------------------------------------------
# H-score quantification
# ---------------------------------------------------------------------------


def _make_hdab_cells_image(cell_dab_values: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """Create synthetic H-DAB image with 10x10 nuclei having specified DAB OD values."""
    h_vec = np.array([0.650, 0.704, 0.286], dtype=np.float64)
    d_vec = np.array([0.268, 0.570, 0.776], dtype=np.float64)
    h_vec /= np.linalg.norm(h_vec)
    d_vec /= np.linalg.norm(d_vec)

    n = max(1, len(cell_dab_values))
    height = 20
    width = 14 * n + 4
    c_h = np.zeros((height, width), dtype=np.float64)
    c_d = np.zeros((height, width), dtype=np.float64)
    labels = np.zeros((height, width), dtype=np.int32)

    for idx, dab_val in enumerate(cell_dab_values):
        x0 = 2 + idx * 14
        labels[4:14, x0 : x0 + 10] = idx + 1
        c_h[4:14, x0 : x0 + 10] = 0.4
        c_d[4:14, x0 : x0 + 10] = dab_val

    rgb = _synthesize_beer_lambert_rgb(np.stack((c_h, c_d), axis=0), np.vstack((h_vec, d_vec)))
    return rgb, labels


@pytest.mark.parametrize(
    ("dab_values", "expected_hscore", "expected_pos_frac"),
    [
        ([0.0, 0.05, 0.10], 0.0, 0.0),
        ([0.22, 0.25, 0.30], 100.0, 1.0),
        ([0.40, 0.45, 0.50], 200.0, 1.0),
        ([0.70, 0.85, 1.00], 300.0, 1.0),
        # 2x0 + 3x1+ + 3x2+ + 2x3+ = (30*1 + 30*2 + 20*3) = 150.0
        ([0.02, 0.08, 0.20, 0.25, 0.30, 0.40, 0.48, 0.54, 0.75, 0.90], 150.0, 0.8),
    ],
)
def test_quantify_stain_hscore_cases(
    dab_values: list[float],
    expected_hscore: float,
    expected_pos_frac: float,
):
    rgb, labels = _make_hdab_cells_image(dab_values)
    res = pathology.quantify_stain_hscore(rgb, labels, stain="H-DAB")
    assert isinstance(res, pathology.HScoreResult)
    assert res.h_score == pytest.approx(expected_hscore, abs=1e-9)
    assert res.positive_fraction == pytest.approx(expected_pos_frac, abs=1e-9)
    assert res.stain_channel_index == 1
    assert list(res.cell_labels) == list(range(1, len(dab_values) + 1))
    assert res.cell_grades.shape == (len(dab_values),)
    assert res.cell_mean_od.shape == (len(dab_values),)
    assert sum(res.grade_counts.values()) == len(dab_values)
    assert sum(res.grade_percentages.values()) == pytest.approx(100.0, abs=1e-9)
    np.testing.assert_allclose(res.cell_mean_od, np.array(dab_values), atol=0.025)


def test_quantify_stain_hscore_noncontiguous_empty_and_image_plus():
    rgb, labels = _make_hdab_cells_image([0.05, 0.25, 0.75])
    # Remap labels to non-contiguous IDs [2, 7, 15]
    remapped = np.where(labels == 1, 2, np.where(labels == 2, 7, np.where(labels == 3, 15, 0))).astype(np.int32)
    res = pathology.quantify_stain_hscore(rgb, remapped)
    np.testing.assert_array_equal(res.cell_labels, np.array([2, 7, 15], dtype=np.int32))
    np.testing.assert_array_equal(res.cell_grades, np.array([0, 1, 3], dtype=np.int32))
    assert res.h_score == pytest.approx(400.0 / 3.0, abs=1e-9)

    # ImagePlus inputs (COLOR_RGB + GRAY16 labels)
    rgb_imp = _make_rgb_image_plus(rgb)
    lbl_imp = ImagePlus(
        "labels",
        ArrayPlanes(remapped.astype(np.uint16)[np.newaxis, np.newaxis, np.newaxis, :, :]),
        image_type=GRAY16,
    )
    res_imp = pathology.quantify_stain_hscore(rgb_imp, lbl_imp)
    assert res_imp.h_score == pytest.approx(res.h_score, abs=1e-9)

    # Empty labels -> 0.0 H-score and empty arrays
    empty_res = pathology.quantify_stain_hscore(rgb, np.zeros_like(labels))
    assert empty_res.h_score == 0.0
    assert empty_res.positive_fraction == 0.0
    assert empty_res.cell_labels.size == 0
    assert empty_res.grade_counts == {"0": 0, "1+": 0, "2+": 0, "3+": 0}

    # Invalid arguments raise ValueError
    with pytest.raises(ValueError):
        pathology.quantify_stain_hscore(rgb, labels, target_stain_index=5)
    with pytest.raises(ValueError):
        pathology.quantify_stain_hscore(rgb, labels, thresholds=(0.5, 0.2, 0.6))
    with pytest.raises(ValueError):
        pathology.unmix_stains(rgb, stain="unknown-stain")
    with pytest.raises(ValueError):
        pathology.unmix_stains(rgb, stain_matrix=np.ones((4, 3)))

