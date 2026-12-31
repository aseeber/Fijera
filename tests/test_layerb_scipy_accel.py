"""Tests for Layer-B opportunistic `scipy.ndimage` acceleration and pure-NumPy fallbacks (M3B)."""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys
import types
import warnings
from unittest.mock import Mock

import numpy as np
import pytest

from pyfiji.ext import analysis3d, denoise, morphology3d, segmentation
from pyfiji.ij1.image_plus import GRAY32, ArrayPlanes, ImagePlus

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_OWNED_SRC_FILES = (
    _REPO_ROOT / "src" / "pyfiji" / "ext" / "segmentation.py",
    _REPO_ROOT / "src" / "pyfiji" / "ext" / "analysis3d.py",
    _REPO_ROOT / "src" / "pyfiji" / "ext" / "morphology3d.py",
    _REPO_ROOT / "src" / "pyfiji" / "ext" / "denoise.py",
)


def _block_scipy(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force pure-NumPy fallback by blocking `scipy` and `scipy.ndimage`."""
    monkeypatch.setitem(sys.modules, "scipy", None)
    monkeypatch.setitem(sys.modules, "scipy.ndimage", None)


def _make_simulated_ndimage() -> tuple[types.SimpleNamespace, list[str]]:
    """Build a pure-NumPy simulated `scipy.ndimage` module that records calls."""
    calls: list[str] = []

    def distance_transform_edt(inp: np.ndarray, sampling=None) -> np.ndarray:
        calls.append("distance_transform_edt")
        arr = np.asarray(inp) != 0
        if arr.ndim == 2:
            if sampling is None:
                return segmentation._voronoi_edt_2d(~arr)[0] ** 0.5
            sy, sx = float(sampling[0]), float(sampling[1])
            fg3 = arr[np.newaxis, :, :]
            # Compute brute-force exact 2D anisotropic EDT for small test grids
            bg_yx = np.argwhere(~arr).astype(np.float64) * np.array([sy, sx])
            fg_yx = np.argwhere(arr)
            out = np.zeros(arr.shape, dtype=np.float64)
            for y, x in fg_yx:
                pt = np.array([y * sy, x * sx])
                out[y, x] = float(np.sqrt(np.min(np.sum((bg_yx - pt) ** 2, axis=1))))
            del fg3
            return out
        sz, sy, sx = (1.0, 1.0, 1.0) if sampling is None else tuple(float(v) for v in sampling)
        bg_zyx = np.argwhere(~arr).astype(np.float64) * np.array([sz, sy, sx])
        fg_zyx = np.argwhere(arr)
        out = np.zeros(arr.shape, dtype=np.float64)
        for z, y, x in fg_zyx:
            pt = np.array([z * sz, y * sy, x * sx])
            out[z, y, x] = float(np.sqrt(np.min(np.sum((bg_zyx - pt) ** 2, axis=1))))
        return out

    def label(inp: np.ndarray, structure=None) -> tuple[np.ndarray, int]:
        calls.append("label")
        arr = np.asarray(inp) != 0
        if not np.any(arr):
            return np.zeros(arr.shape, dtype=np.int32), 0
        if structure is None:
            struct = np.ones((3,) * arr.ndim, dtype=bool)
        else:
            struct = np.asarray(structure, dtype=bool)
        offsets = [
            tuple(int(c - 1) for c in coord)
            for coord in np.argwhere(struct)
            if any(c != 1 for c in coord)
        ]
        out = np.zeros(arr.shape, dtype=np.int32)
        next_lbl = 0
        shape = arr.shape
        for start in np.argwhere(arr):
            pt = tuple(int(v) for v in start)
            if out[pt] != 0:
                continue
            next_lbl += 1
            out[pt] = next_lbl
            stack = [pt]
            while stack:
                cur = stack.pop()
                for off in offsets:
                    nb = tuple(c + d for c, d in zip(cur, off, strict=True))
                    if all(0 <= nb[k] < shape[k] for k in range(len(shape))) and arr[nb] and out[nb] == 0:
                        out[nb] = next_lbl
                        stack.append(nb)
        return out, next_lbl

    def gaussian_filter(
        inp: np.ndarray, sigma=1.0, mode="reflect", truncate=4.0, *, radius=None
    ) -> np.ndarray:
        extent = f"truncate={truncate}" if radius is None else f"radius={radius}"
        calls.append(f"gaussian_filter:{mode}:{extent}")
        arr = np.asarray(inp, dtype=np.float64)
        if np.isscalar(sigma):
            sigmas = (float(sigma),) * arr.ndim
        else:
            sigmas = tuple(float(s) for s in sigma)
        out = arr.copy()
        np_mode = "symmetric" if mode == "reflect" else ("reflect" if mode == "mirror" else "edge")
        for axis, s_val in enumerate(sigmas):
            if s_val <= 0.0:
                continue
            if radius is None:
                rad = int(float(truncate) * s_val + 0.5)
            else:
                rad = radius if np.isscalar(radius) else radius[axis]
            if rad <= 0:
                continue
            coords = np.arange(-rad, rad + 1, dtype=np.float64)
            ker = np.exp(-0.5 * (coords / s_val) ** 2)
            ker /= float(np.sum(ker))
            pad_spec = [(0, 0)] * out.ndim
            pad_spec[axis] = (rad, rad)
            padded = np.pad(out, pad_spec, mode=np_mode)
            axis_len = out.shape[axis]
            acc = np.zeros_like(out, dtype=np.float64)
            slc = [slice(None)] * out.ndim
            for idx, w in enumerate(ker):
                slc[axis] = slice(idx, idx + axis_len)
                acc += float(w) * padded[tuple(slc)]
            out = acc
        return out

    def grey_erosion(inp: np.ndarray, footprint=None, mode="nearest") -> np.ndarray:
        calls.append(f"grey_erosion:{mode}")
        assert mode == "nearest"
        return morphology3d._morph_step_3d(np.asarray(inp), np.asarray(footprint, dtype=bool), dilate=False)

    def grey_dilation(inp: np.ndarray, footprint=None, mode="nearest") -> np.ndarray:
        calls.append(f"grey_dilation:{mode}")
        assert mode == "nearest"
        return morphology3d._morph_step_3d(np.asarray(inp), np.asarray(footprint, dtype=bool), dilate=True)

    def median_filter(inp: np.ndarray, size=3, mode="nearest") -> np.ndarray:
        calls.append(f"median_filter:{mode}")
        assert mode == "nearest"
        arr = np.asarray(inp)
        win = tuple(int(s) for s in size)
        sz, sy, sx = win
        padded = np.pad(arr, ((sz // 2, sz // 2), (sy // 2, sy // 2), (sx // 2, sx // 2)), mode="edge")
        view = np.lib.stride_tricks.sliding_window_view(padded, win)
        flat = view.reshape(*arr.shape, sz * sy * sx)
        return np.partition(flat, (sz * sy * sx) // 2, axis=-1)[..., (sz * sy * sx) // 2]

    def uniform_filter(inp: np.ndarray, size=3, mode="mirror") -> np.ndarray:
        calls.append(f"uniform_filter:{mode}")
        assert mode == "mirror"
        arr = np.asarray(inp, dtype=np.float64)
        k = int(size)
        rad = k // 2
        padded = np.pad(arr, ((rad, rad), (rad, rad)), mode="reflect")
        view = np.lib.stride_tricks.sliding_window_view(padded, (k, k))
        return np.mean(view, axis=(-2, -1))

    ns = types.SimpleNamespace(
        distance_transform_edt=distance_transform_edt,
        label=label,
        gaussian_filter=gaussian_filter,
        grey_erosion=grey_erosion,
        grey_dilation=grey_dilation,
        median_filter=median_filter,
        uniform_filter=uniform_filter,
    )
    return ns, calls


def _install_simulated_scipy(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    ndimage_sim, calls = _make_simulated_ndimage()
    scipy_sim = types.SimpleNamespace(ndimage=ndimage_sim)
    monkeypatch.setitem(sys.modules, "scipy", scipy_sim)
    monkeypatch.setitem(sys.modules, "scipy.ndimage", ndimage_sim)
    return calls


def test_zero_qt_and_no_eager_scipy_import_subprocess():
    """Importing Layer-B modules must never import Qt or eagerly import `scipy`."""
    code = (
        "import sys; "
        "import pyfiji.ext.segmentation, pyfiji.ext.analysis3d, pyfiji.ext.morphology3d, pyfiji.ext.denoise; "
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'shiboken6', 'pyfiji.ui', 'scipy'))]; "
        "assert not bad, f'Unexpected imports on load: {bad}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_lf_line_endings_and_provenance_headers():
    """Owned files preserve LF line endings and `NOT A TRANSCRIPTION — ...` headers."""
    for path in (*_OWNED_SRC_FILES, pathlib.Path(__file__).resolve()):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {path}"
    for path in _OWNED_SRC_FILES:
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
        assert first_line.startswith('"""NOT A TRANSCRIPTION — '), path


def test_analysis3d_numpy_fallback_and_scipy_accel_parity(monkeypatch: pytest.MonkeyPatch):
    """`distance_transform_3d` and `label_objects_3d` match across fallback and scipy paths."""
    rng = np.random.default_rng(17)
    mask3d = rng.random((6, 9, 10)) > 0.45
    mask3d[0, :, :] = False
    mask2d = rng.random((12, 13)) > 0.5
    mask2d[:, 0] = False

    _block_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        edt3_np = analysis3d.distance_transform_3d(mask3d, spacing=(2.0, 1.0, 0.5))
        edt2_np = analysis3d.distance_transform_3d(mask2d, spacing=(1.5, 0.75))
        edt_all_true_np = analysis3d.distance_transform_3d(np.ones((4, 5, 6), dtype=bool))
        edt_empty_np = analysis3d.distance_transform_3d(np.zeros((0, 4, 4), dtype=bool))
        lbl3_np = {c: analysis3d.label_objects_3d(mask3d, connectivity=c) for c in (6, 18, 26)}
        lbl2_np = {c: analysis3d.label_objects_3d(mask2d, connectivity=c) for c in (6, 26)}

    calls = _install_simulated_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        edt3_sp = analysis3d.distance_transform_3d(mask3d, spacing=(2.0, 1.0, 0.5))
        edt2_sp = analysis3d.distance_transform_3d(mask2d, spacing=(1.5, 0.75))
        edt_all_true_sp = analysis3d.distance_transform_3d(np.ones((4, 5, 6), dtype=bool))
        edt_empty_sp = analysis3d.distance_transform_3d(np.zeros((0, 4, 4), dtype=bool))
        lbl3_sp = {c: analysis3d.label_objects_3d(mask3d, connectivity=c) for c in (6, 18, 26)}
        lbl2_sp = {c: analysis3d.label_objects_3d(mask2d, connectivity=c) for c in (6, 26)}

    assert calls.count("distance_transform_edt") == 2
    assert calls.count("label") == 5

    assert edt3_sp.dtype == np.float32 and edt3_sp.shape == mask3d.shape
    assert edt2_sp.dtype == np.float32 and edt2_sp.shape == mask2d.shape
    np.testing.assert_allclose(edt3_sp, edt3_np, atol=1e-6, rtol=1e-6)
    np.testing.assert_allclose(edt2_sp, edt2_np, atol=1e-6, rtol=1e-6)
    assert np.all(np.isinf(edt_all_true_sp)) and edt_all_true_sp.dtype == np.float32
    assert np.array_equal(edt_all_true_sp, edt_all_true_np)
    assert edt_empty_sp.shape == edt_empty_np.shape and edt_empty_sp.dtype == np.float32

    for c in (6, 18, 26):
        assert lbl3_sp[c][0].dtype == np.int32 and lbl3_sp[c][1] == lbl3_np[c][1]
        assert np.array_equal(lbl3_sp[c][0], lbl3_np[c][0])
    for c in (6, 26):
        assert lbl2_sp[c][0].dtype == np.int32 and lbl2_sp[c][1] == lbl2_np[c][1]
        assert np.array_equal(lbl2_sp[c][0], lbl2_np[c][0])


def test_morphology3d_numpy_fallback_and_scipy_accel_parity(monkeypatch: pytest.MonkeyPatch):
    """`gaussian_filter_3d`, `erode_3d`, `dilate_3d`, and `median_filter_3d` stay invariant-identical."""
    rng = np.random.default_rng(23)
    grey = rng.normal(100.0, 20.0, size=(7, 9, 11)).astype(np.float32)
    mask = np.zeros((9, 10, 11), dtype=bool)
    mask[2:7, 2:8, 2:9] = rng.random((5, 6, 7)) > 0.35
    mask[0, 0, 0] = True  # boundary-touching foreground checks mode='nearest' parity
    odd_selem = morphology3d.ball_selem(1)
    even_selem = morphology3d.cube_selem(2)

    _block_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        g_np = morphology3d.gaussian_filter_3d(grey, (1.0, 1.5, 1.0))
        er_b_np = morphology3d.erode_3d(mask, odd_selem, iterations=2)
        di_b_np = morphology3d.dilate_3d(mask, odd_selem, iterations=2)
        er_g_np = morphology3d.erode_3d(grey, odd_selem)
        di_g_np = morphology3d.dilate_3d(grey, odd_selem)
        er_even_np = morphology3d.erode_3d(grey, even_selem)
        med_np = morphology3d.median_filter_3d(grey, size=3)

    calls = _install_simulated_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        g_sp = morphology3d.gaussian_filter_3d(grey, (1.0, 1.5, 1.0))
        er_b_sp = morphology3d.erode_3d(mask, odd_selem, iterations=2)
        di_b_sp = morphology3d.dilate_3d(mask, odd_selem, iterations=2)
        er_g_sp = morphology3d.erode_3d(grey, odd_selem)
        di_g_sp = morphology3d.dilate_3d(grey, odd_selem)
        calls_before_even = len(calls)
        er_even_sp = morphology3d.erode_3d(grey, even_selem)
        assert len(calls) == calls_before_even  # even footprint falls back cleanly
        med_sp = morphology3d.median_filter_3d(grey, size=3)

    assert "gaussian_filter:reflect:truncate=4.0" in calls
    assert calls.count("grey_erosion:nearest") == 3
    assert calls.count("grey_dilation:nearest") == 3
    assert "median_filter:nearest" in calls

    assert g_sp.dtype == np.float64 and g_sp.shape == grey.shape
    np.testing.assert_allclose(g_sp, g_np, atol=1e-12, rtol=1e-12)
    assert er_b_sp.dtype == bool and np.array_equal(er_b_sp, er_b_np)
    assert di_b_sp.dtype == bool and np.array_equal(di_b_sp, di_b_np)
    assert er_g_sp.dtype == np.float32 and np.array_equal(er_g_sp, er_g_np)
    assert di_g_sp.dtype == np.float32 and np.array_equal(di_g_sp, di_g_np)
    assert er_even_sp.dtype == np.float32 and np.array_equal(er_even_sp, er_even_np)
    assert med_sp.dtype == np.float32 and np.array_equal(med_sp, med_np)


@pytest.mark.parametrize(
    ("dtype", "value"), [(np.float16, 2), (np.int64, 2**53 + 1), (np.uint64, 2**63 + 1)]
)
def test_morphology3d_preserves_dtypes_unsupported_by_ndimage(monkeypatch, dtype, value):
    calls = _install_simulated_scipy(monkeypatch)
    volume = np.full((3, 4, 5), value, dtype=dtype)
    for op in (morphology3d.erode_3d, morphology3d.dilate_3d, morphology3d.median_filter_3d):
        result = op(volume)
        assert result.dtype == volume.dtype
        np.testing.assert_array_equal(result, volume)
    assert not calls


def test_gaussian_radius_matches_numpy_for_fractional_sigmas(monkeypatch):
    rng = np.random.default_rng(17)
    image = rng.poisson(25.0, size=(48, 48)).astype(np.float64)
    volume = rng.normal(size=(9, 9, 9))

    def filtered():
        return (
            segmentation.segment_nuclei(image, sigma=0.87),
            segmentation.segment_nuclei_3d(volume, sigma=0.8),
            segmentation._gaussian_blur_3d(volume, (0.0, 0.8, 0.55)),
            denoise.anscombe_denoise(image, method="gaussian", sigma_spatial=1.1),
        )

    real = filtered() if segmentation._scipy_ndimage() is not None else None
    _block_scipy(monkeypatch)
    expected = filtered()
    calls = _install_simulated_scipy(monkeypatch)
    simulated = filtered()
    assert calls.count("gaussian_filter:mirror:radius=4") == 2
    assert "gaussian_filter:mirror:radius=(4, 4, 4)" in calls
    assert "gaussian_filter:mirror:radius=(0, 4, 3)" in calls
    for actual in (simulated, real):
        if actual is not None:
            np.testing.assert_array_equal(actual[0], expected[0])
            np.testing.assert_array_equal(actual[1], expected[1])
            np.testing.assert_allclose(actual[2], expected[2], rtol=1e-12, atol=1e-12)
            np.testing.assert_allclose(actual[3], expected[3], rtol=1e-12, atol=1e-12)

    # Older SciPy lacks the radius keyword. Its rounded kernel must never run.
    def legacy_gaussian_filter(inp, sigma, mode, truncate=4.0):
        pytest.fail("used a Gaussian kernel with a rounded radius")

    monkeypatch.setattr(sys.modules["scipy.ndimage"], "gaussian_filter", legacy_gaussian_filter)
    for result, reference in zip(filtered(), expected, strict=True):
        np.testing.assert_array_equal(result, reference)


def test_segmentation_numpy_fallback_and_scipy_accel_parity(monkeypatch: pytest.MonkeyPatch):
    """`segmentation._gaussian_blur_2d`, `_edt_2d`, and `segment_nuclei` match across paths."""
    yy, xx = np.mgrid[0:48, 0:64]
    d1 = 220.0 / (1.0 + np.exp((np.hypot(yy - 24.0, xx - 22.0) - 8.0) * 2.5))
    d2 = 220.0 / (1.0 + np.exp((np.hypot(yy - 24.0, xx - 38.0) - 8.0) * 2.5))
    img = np.maximum(d1, d2)
    fg = img > 100.0

    _block_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        blur_np = segmentation._gaussian_blur_2d(img, 1.0)
        edt_np = segmentation._edt_2d(fg)
        nuc_np = segmentation.segment_nuclei(img, min_distance=6, sigma=1.0, min_area=20)

    calls = _install_simulated_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        blur_sp = segmentation._gaussian_blur_2d(img, 1.0)
        edt_sp = segmentation._edt_2d(fg)
        nuc_sp = segmentation.segment_nuclei(img, min_distance=6, sigma=1.0, min_area=20)
        edt_all_true = segmentation._edt_2d(np.ones((8, 8), dtype=bool))
        blur_tiny = segmentation._gaussian_blur_2d(np.ones((2, 2), dtype=np.float64), 1.0)

    assert "gaussian_filter:mirror:radius=4" in calls
    assert "distance_transform_edt" in calls
    assert blur_sp.dtype == np.float64 and blur_sp.shape == img.shape
    np.testing.assert_allclose(blur_sp, blur_np, atol=1e-12, rtol=1e-12)
    assert edt_sp.dtype == np.float64 and edt_sp.shape == fg.shape
    np.testing.assert_allclose(edt_sp, edt_np, atol=1e-12, rtol=1e-12)
    assert nuc_sp.dtype == np.int32 and nuc_sp.shape == img.shape
    assert np.array_equal(nuc_sp, nuc_np)
    assert np.all(np.isinf(edt_all_true)) and edt_all_true.dtype == np.float64
    assert blur_tiny.shape == (2, 2) and blur_tiny.dtype == np.float64


def test_denoise_numpy_fallback_and_scipy_accel_parity(monkeypatch: pytest.MonkeyPatch):
    """`denoise` Gaussian/box separable helpers, `anscombe_denoise`, and `extended_depth_of_field` match."""
    rng = np.random.default_rng(31)
    plane = rng.poisson(25.0, size=(32, 40)).astype(np.float64)
    yy, xx = np.mgrid[0:24, 0:24]
    stack = np.stack(
        [
            np.exp(-((yy - 12) ** 2 + (xx - 12) ** 2) / (2.0 * (1.2 + abs(z - 2)) ** 2)) * 200.0
            for z in range(5)
        ],
        axis=0,
    )
    imp_stack = ImagePlus("edof_test", ArrayPlanes(stack[None, :, None, :, :].astype(np.float32)), image_type=GRAY32)

    _block_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        sm_np = denoise._gaussian_smooth_2d(plane, 1.5)
        sm_tiny_np = denoise._gaussian_smooth_2d(plane, 0.1)
        bm_np = denoise._box_mean_2d(plane, 5)
        ans_np = denoise.anscombe_denoise(plane, method="gaussian", sigma_spatial=1.5)
        fused_np, hmap_np = denoise.extended_depth_of_field(stack, method="laplacian", window_size=5, smooth_height_sigma=1.0)
        imp_fused_np, imp_hmap_np = denoise.extended_depth_of_field(imp_stack, method="variance", window_size=3, smooth_height_sigma=1.0)

    calls = _install_simulated_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        sm_sp = denoise._gaussian_smooth_2d(plane, 1.5)
        calls_before_tiny = len(calls)
        sm_tiny_sp = denoise._gaussian_smooth_2d(plane, 0.1)
        assert len(calls) == calls_before_tiny  # tiny sigma falls back to pure-NumPy
        bm_sp = denoise._box_mean_2d(plane, 5)
        ans_sp = denoise.anscombe_denoise(plane, method="gaussian", sigma_spatial=1.5)
        fused_sp, hmap_sp = denoise.extended_depth_of_field(stack, method="laplacian", window_size=5, smooth_height_sigma=1.0)
        imp_fused_sp, imp_hmap_sp = denoise.extended_depth_of_field(imp_stack, method="variance", window_size=3, smooth_height_sigma=1.0)

    assert "gaussian_filter:mirror:radius=5" in calls
    assert "uniform_filter:mirror" in calls
    assert sm_sp.dtype == np.float64 and sm_sp.shape == plane.shape
    np.testing.assert_allclose(sm_sp, sm_np, atol=1e-12, rtol=1e-12)
    assert np.array_equal(sm_tiny_sp, sm_tiny_np)
    assert bm_sp.dtype == np.float64 and bm_sp.shape == plane.shape
    np.testing.assert_allclose(bm_sp, bm_np, atol=1e-12, rtol=1e-12)
    assert ans_sp.dtype == np.float64 and ans_sp.shape == plane.shape
    np.testing.assert_allclose(ans_sp, ans_np, atol=1e-10, rtol=1e-10)
    assert fused_sp.dtype == np.float64 and hmap_sp.dtype == np.float32
    np.testing.assert_allclose(fused_sp, fused_np, atol=1e-10, rtol=1e-10)
    np.testing.assert_allclose(hmap_sp, hmap_np, atol=1e-6, rtol=1e-6)
    assert imp_hmap_sp.dtype == np.float32
    np.testing.assert_allclose(imp_fused_sp.plane(), imp_fused_np.plane(), atol=1e-5, rtol=1e-5)
    np.testing.assert_allclose(imp_hmap_sp, imp_hmap_np, atol=1e-6, rtol=1e-6)


@pytest.mark.parametrize("backend", [_block_scipy, _install_simulated_scipy])
@pytest.mark.parametrize("smooth", [0.0, 1.0])
def test_variance_focus_ignores_brightness_but_preserves_sharpness(monkeypatch, backend, smooth):
    backend(monkeypatch)
    checker = (np.indices((9, 9)).sum(axis=0) % 2).astype(np.uint8)
    for contrast, winner in [(1, 0), (2, 1)]:
        stack = np.stack((checker, checker * contrast + 250))
        fused, heights = denoise.extended_depth_of_field(
            stack, method="variance", smooth_height_sigma=smooth
        )
        np.testing.assert_array_equal(fused, stack[winner])
        np.testing.assert_array_equal(heights, winner)


def test_variance_focus_local_shift_and_distant_outlier(monkeypatch: pytest.MonkeyPatch):
    """Piecewise brightness shifts and distant outliers preserve local variance parity."""
    checker = (np.indices((8, 8)).sum(axis=0) % 2).astype(np.uint8)
    shifted = checker.astype(np.float64) + 30.0
    shifted[4:] += 200.0
    stack = np.stack((checker.astype(np.float64), shifted))

    _block_scipy(monkeypatch)
    fused_np, heights_np = denoise.extended_depth_of_field(
        stack, method="variance", window_size=5, smooth_height_sigma=0.0
    )
    _install_simulated_scipy(monkeypatch)
    fused_sp, heights_sp = denoise.extended_depth_of_field(
        stack, method="variance", window_size=5, smooth_height_sigma=0.0
    )
    np.testing.assert_array_equal(fused_sp, fused_np)
    np.testing.assert_array_equal(heights_sp, heights_np)
    # Top two rows lie strictly inside the uniform +30 region: exact tie -> Z=0.
    np.testing.assert_array_equal(heights_np[:2, :], 0.0)

    # A distant 1e8 pixel must not distort variance in unaffected windows.
    outlier = checker.astype(np.float64).copy()
    outlier[7, 7] = 1e8
    var_clean = denoise._compute_focus_map(checker.astype(np.float64), "variance", 5)
    var_outlier = denoise._compute_focus_map(outlier, "variance", 5)
    np.testing.assert_array_equal(var_outlier[:4, :4], var_clean[:4, :4])


def test_watershed_3d_touching_disks_numpy_and_scipy_parity(monkeypatch: pytest.MonkeyPatch):
    """`watershed_3d` separates touching 2D disks and 3D spheres identically across both paths."""
    yy2, xx2 = np.mgrid[0:32, 0:48]
    disks_2d = (((yy2 - 16) ** 2 + (xx2 - 16) ** 2) <= 9 ** 2) | (
        ((yy2 - 16) ** 2 + (xx2 - 30) ** 2) <= 9 ** 2
    )

    zz3, yy3, xx3 = np.mgrid[0:18, 0:20, 0:30]
    spheres_3d = (((zz3 - 9) ** 2 + (yy3 - 10) ** 2 + (xx3 - 9) ** 2) <= 6 ** 2) | (
        ((zz3 - 9) ** 2 + (yy3 - 10) ** 2 + (xx3 - 19) ** 2) <= 6 ** 2
    )

    _block_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ws2_np, n2_np = analysis3d.watershed_3d(disks_2d, min_distance=3.0)
        ws3_np, n3_np = analysis3d.watershed_3d(spheres_3d, min_distance=2.0)

    calls = _install_simulated_scipy(monkeypatch)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ws2_sp, n2_sp = analysis3d.watershed_3d(disks_2d, min_distance=3.0)
        ws3_sp, n3_sp = analysis3d.watershed_3d(spheres_3d, min_distance=2.0)

    assert "distance_transform_edt" in calls
    assert "label" in calls
    assert n2_np == 2 and n2_sp == 2
    assert n3_np == 2 and n3_sp == 2
    assert ws2_sp.dtype == np.int32 and ws2_sp.shape == disks_2d.shape
    assert ws3_sp.dtype == np.int32 and ws3_sp.shape == spheres_3d.shape
    assert np.array_equal(ws2_sp, ws2_np)
    assert np.array_equal(ws3_sp, ws3_np)
    assert ws2_sp[16, 16] > 0 and ws2_sp[16, 30] > 0 and ws2_sp[16, 16] != ws2_sp[16, 30]
    assert ws3_sp[9, 10, 9] > 0 and ws3_sp[9, 10, 19] > 0 and ws3_sp[9, 10, 9] != ws3_sp[9, 10, 19]


@pytest.mark.parametrize("backend", ["numpy", "scipy"])
def test_constant_gaussian_threshold_2d_and_3d(monkeypatch, backend):
    if backend == "numpy":
        _block_scipy(monkeypatch)
    else:
        if importlib.util.find_spec("scipy") is None:
            pytest.skip("SciPy is not installed")
        from scipy import ndimage

        assert segmentation._scipy_ndimage() is ndimage

    volume = np.full((9, 9, 9), 125, dtype=np.uint8)
    np.testing.assert_array_equal(segmentation._gaussian_blur_2d(volume[0], 0.36), 125)
    np.testing.assert_array_equal(segmentation._gaussian_blur_3d(volume, (0.36,) * 3), 125)
    assert not segmentation.segment_nuclei(volume[0], sigma=0.36, threshold=125).any()
    assert not segmentation.segment_nuclei_3d(volume, sigma=0.36, threshold=125).any()

    # Dropping one pixel below the threshold (even with a 126 pixel at the
    # opposite corner) must not trigger kernel-sum overshoot in constant 125 regions.
    dipped = volume.copy()
    dipped[0, 0, 0] = 124
    assert float(segmentation._gaussian_blur_2d(dipped[0], 0.36).max()) <= 125.0
    assert float(segmentation._gaussian_blur_3d(dipped, (0.36,) * 3).max()) <= 125.0
    assert not segmentation.segment_nuclei(dipped[0], sigma=0.36, threshold=125).any()
    assert not segmentation.segment_nuclei_3d(dipped, sigma=0.36, threshold=125).any()

    both2 = dipped[0].copy()
    both2[-1, -1] = 126
    both3 = dipped.copy()
    both3[-1, -1, -1] = 126
    blur2_both = segmentation._gaussian_blur_2d(both2, 0.36)
    blur3_both = segmentation._gaussian_blur_3d(both3, (0.36,) * 3)
    # Unaffected 125 interior must remain <= 125.0 (only the 126 corner neighborhood exceeds 125).
    assert float(blur2_both[:6, :6].max()) <= 125.0
    assert float(blur3_both[:6, :6, :6].max()) <= 125.0
    assert 1 <= int(np.count_nonzero(blur2_both > 125.0)) <= 9
    assert 1 <= int(np.count_nonzero(blur3_both > 125.0)) <= 27

    # Read-only float64 input with singleton blurred axis must not raise.
    ro = np.arange(9.0).reshape(1, 3, 3)
    ro.flags.writeable = False
    np.testing.assert_array_equal(segmentation._gaussian_blur_3d(ro, (1.0, 0.0, 0.0)), ro)

    # Extreme finite float64 peak (~1e308) must not overflow difference accumulation.
    peak = np.zeros((9, 9), dtype=np.float64)
    peak[4, 4] = 1e308
    blurred_peak = segmentation._gaussian_blur_2d(peak, 0.5)
    assert np.isfinite(blurred_peak).all()
    assert blurred_peak[4, 4] > 5e307
    lbl_peak = segmentation.segment_nuclei(peak, sigma=0.5, threshold=5e307, min_area=1)
    assert int(np.count_nonzero(lbl_peak > 0)) == 1


def test_real_scipy_parity_when_installed(monkeypatch: pytest.MonkeyPatch):
    """When real `scipy.ndimage` is installed, fast paths match pure-NumPy outputs."""
    if importlib.util.find_spec("scipy") is None:
        pytest.skip("SciPy is not installed")
    from scipy import ndimage

    spies = {}
    for name in ("distance_transform_edt", "label", "gaussian_filter", "grey_erosion", "uniform_filter"):
        spies[name] = Mock(wraps=getattr(ndimage, name))
        monkeypatch.setattr(ndimage, name, spies[name])

    rng = np.random.default_rng(99)
    mask3d = rng.random((8, 10, 12)) > 0.4
    mask3d[0, :, :] = False
    grey3d = rng.normal(50.0, 10.0, size=(8, 10, 12))
    plane2d = rng.normal(50.0, 10.0, size=(24, 28))

    edt_real = analysis3d.distance_transform_3d(mask3d, spacing=(1.5, 1.0, 0.75))
    lbl_real, n_real = analysis3d.label_objects_3d(mask3d, connectivity=18)
    gauss_real = morphology3d.gaussian_filter_3d(grey3d, 1.0)
    erode_real = morphology3d.erode_3d(grey3d, morphology3d.ball_selem(1))
    sm_real = denoise._gaussian_smooth_2d(plane2d, 1.0)
    bm_real = denoise._box_mean_2d(plane2d, 5)
    edt2_real = segmentation._edt_2d(mask3d[2])
    gaussian_calls = spies["gaussian_filter"].call_count
    assert gaussian_calls >= 2
    blur2_real = segmentation._gaussian_blur_2d(plane2d, 0.36)
    blur3_real = segmentation._gaussian_blur_3d(grey3d, (0.36,) * 3)
    assert spies["gaussian_filter"].call_count == gaussian_calls + 2
    checker = (np.indices((9, 9)).sum(axis=0) % 2).astype(np.uint8)
    fused, heights = denoise.extended_depth_of_field(
        np.stack((checker, checker + 250)), method="variance"
    )
    np.testing.assert_array_equal(fused, checker)
    np.testing.assert_array_equal(heights, 0)
    for name, spy in spies.items():
        assert spy.call_count > 0, name
    assert spies["distance_transform_edt"].call_count >= 2

    _block_scipy(monkeypatch)
    edt_np = analysis3d.distance_transform_3d(mask3d, spacing=(1.5, 1.0, 0.75))
    lbl_np, n_np = analysis3d.label_objects_3d(mask3d, connectivity=18)
    gauss_np = morphology3d.gaussian_filter_3d(grey3d, 1.0)
    erode_np = morphology3d.erode_3d(grey3d, morphology3d.ball_selem(1))
    sm_np = denoise._gaussian_smooth_2d(plane2d, 1.0)
    bm_np = denoise._box_mean_2d(plane2d, 5)
    edt2_np = segmentation._edt_2d(mask3d[2])
    np.testing.assert_allclose(blur2_real, segmentation._gaussian_blur_2d(plane2d, 0.36), atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(blur3_real, segmentation._gaussian_blur_3d(grey3d, (0.36,) * 3), atol=1e-12, rtol=1e-12)

    assert edt_real.dtype == edt_np.dtype and edt_real.shape == edt_np.shape
    np.testing.assert_allclose(edt_real, edt_np, atol=1e-5, rtol=1e-5)
    assert n_real == n_np and lbl_real.dtype == lbl_np.dtype and np.array_equal(lbl_real, lbl_np)
    np.testing.assert_allclose(gauss_real, gauss_np, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(erode_real, erode_np, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(sm_real, sm_np, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(bm_real, bm_np, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(edt2_real, edt2_np, atol=1e-12, rtol=1e-12)
