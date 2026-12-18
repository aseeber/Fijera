"""Comprehensive tests for `pyfiji.ext.denoise` (B40-5)."""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import denoise
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DENOISE_PATH = _REPO_ROOT / "src" / "pyfiji" / "ext" / "denoise.py"
_TEST_PATH = Path(__file__).resolve()

_FORBIDDEN_FN_NAMES = frozenset(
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
    }
)


def _psnr(clean: np.ndarray, test: np.ndarray, peak: float | None = None) -> float:
    """Compute Peak Signal-to-Noise Ratio in dB."""
    mse = float(np.mean((clean - test) ** 2))
    if mse <= 0.0:
        return float("inf")
    data_range = float(np.max(clean) - np.min(clean)) if peak is None else float(peak)
    return 10.0 * float(np.log10((data_range * data_range) / mse))


def _gaussian_blur_ref(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Reference separable 2D Gaussian blur for test fixture generation."""
    rad = max(1, int(np.ceil(3.0 * sigma)))
    offsets = np.arange(-rad, rad + 1, dtype=np.float64)
    ker = np.exp(-0.5 * (offsets / sigma) ** 2)
    ker /= float(np.sum(ker))
    h, w = arr.shape
    py = np.pad(arr, ((rad, rad), (0, 0)), mode="reflect")
    tmp = np.zeros((h, w), dtype=np.float64)
    for i, c in enumerate(ker):
        tmp += c * py[i : i + h, :]
    px = np.pad(tmp, ((0, 0), (rad, rad)), mode="reflect")
    out = np.zeros((h, w), dtype=np.float64)
    for i, c in enumerate(ker):
        out += c * px[:, i : i + w]
    return out


def test_display_free_import_no_pyside6_subprocess():
    """Importing and running `pyfiji.ext.denoise` with `PySide6` blocked must succeed."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "import pyfiji.ext.denoise as dn; "
        "assert 'PySide6' in sys.modules and sys.modules['PySide6'] is None; "
        "img = np.ones((16, 16), dtype=np.float64); "
        "assert dn.bilateral_filter_2d(img).shape == (16, 16); "
        "assert dn.anisotropic_diffusion_2d(img, n_iter=2).shape == (16, 16); "
        "assert dn.non_local_means_2d(img, search_radius=2).shape == (16, 16); "
        "assert dn.anscombe_denoise(img, method='gaussian').shape == (16, 16); "
        "stk = np.ones((3, 16, 16), dtype=np.float64); "
        "f, h = dn.extended_depth_of_field(stk); "
        "assert f.shape == (16, 16) and h.shape == (16, 16) and h.dtype == np.float32"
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


def test_lf_only_and_port_barrier_safety():
    """Write-set files must use LF-only line endings and follow port_barrier hygiene."""
    for path in (_DENOISE_PATH, _TEST_PATH):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {path}"

    src_text = _DENOISE_PATH.read_text(encoding="utf-8")
    assert src_text.startswith('"""NOT A TRANSCRIPTION — cleanroom Layer-B ')
    assert "NotTranscribed" not in src_text
    assert ".java:" not in src_text
    assert "getattr(" not in src_text
    assert ".connect(" not in src_text
    for pkg in ("PySide6", "scipy", "skimage", "PIL"):
        assert f"import {pkg}" not in src_text
        assert f"from {pkg}" not in src_text

    tree = ast.parse(src_text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.name not in _FORBIDDEN_FN_NAMES, f"Forbidden name: {node.name}"


def test_bilateral_filter_2d_psnr_and_step_edge():
    """Bilateral filter improves PSNR while preserving sharp step edges."""
    rng = np.random.default_rng(101)
    h, w = 64, 64
    clean = np.full((h, w), 40.0, dtype=np.float64)
    clean[:, 32:] = 160.0
    clean[16:48, 8:24] = 95.0
    noisy = clean + rng.normal(0.0, 12.0, size=clean.shape)

    psnr_in = _psnr(clean, noisy)

    # Auto sigma_range (MAD noise estimation)
    out_auto = denoise.bilateral_filter_2d(noisy, sigma_spatial=2.5)
    assert out_auto.dtype == np.float64
    assert out_auto.shape == clean.shape
    psnr_auto = _psnr(clean, out_auto)
    assert psnr_auto > psnr_in + 8.0

    # Explicit sigma_range & radius
    out_exp = denoise.bilateral_filter_2d(
        noisy, sigma_spatial=2.5, sigma_range=30.0, radius=6
    )
    assert _psnr(clean, out_exp) > psnr_in + 8.0

    # Step edge at x=31 -> x=32 remains sharp (vs Gaussian blur which smears it)
    step_jump = float(np.mean(out_auto[0:12, 32]) - np.mean(out_auto[0:12, 31]))
    gauss_cmp = _gaussian_blur_ref(noisy, 2.5)
    gauss_jump = float(np.mean(gauss_cmp[0:12, 32]) - np.mean(gauss_cmp[0:12, 31]))
    assert step_jump > 105.0
    assert step_jump > 2.0 * gauss_jump

    # Edge cases: radius=0, constant image, 1x1 array
    assert np.allclose(denoise.bilateral_filter_2d(noisy, radius=0), noisy)
    const = np.full((12, 12), 77.5, dtype=np.float64)
    assert np.allclose(denoise.bilateral_filter_2d(const), const)
    tiny = np.array([[5.0]], dtype=np.float64)
    assert np.allclose(denoise.bilateral_filter_2d(tiny), tiny)


def test_anisotropic_diffusion_2d_options_1_and_2():
    """Perona-Malik options 1 and 2 reduce noise, preserve edges, and conserve mean."""
    rng = np.random.default_rng(202)
    h, w = 64, 64
    clean = np.full((h, w), 30.0, dtype=np.float64)
    clean[:, 32:] = 150.0
    noisy = clean + rng.normal(0.0, 10.0, size=clean.shape)
    psnr_in = _psnr(clean, noisy)

    for opt in (1, 2):
        diffused = denoise.anisotropic_diffusion_2d(
            noisy, n_iter=20, kappa=25.0, gamma=0.2, option=opt
        )
        assert diffused.dtype == np.float64
        assert diffused.shape == clean.shape
        assert _psnr(clean, diffused) > psnr_in + 6.0

        # Flat interior noise std drops substantially
        flat_std_in = float(np.std(noisy[:, :26]))
        flat_std_out = float(np.std(diffused[:, :26]))
        assert flat_std_out < 0.35 * flat_std_in

        # Step edge at x=31->32 stays sharp (far sharper than isotropic Gaussian blur)
        jump = float(np.mean(diffused[:, 32]) - np.mean(diffused[:, 31]))
        gauss_jump = float(
            np.mean(_gaussian_blur_ref(noisy, 2.0)[:, 32])
            - np.mean(_gaussian_blur_ref(noisy, 2.0)[:, 31])
        )
        assert jump > 98.0
        assert jump > 2.0 * gauss_jump

        # Zero-flux Neumann BC conserves global mean
        assert float(np.mean(diffused)) == pytest.approx(float(np.mean(noisy)), abs=1e-9)

    # n_iter=0 returns identical float64 copy; gamma=0.25 stability boundary works
    zero_iter = denoise.anisotropic_diffusion_2d(noisy, n_iter=0)
    assert np.array_equal(zero_iter, noisy)
    stable_max = denoise.anisotropic_diffusion_2d(noisy, n_iter=10, gamma=0.25)
    assert np.all(np.isfinite(stable_max))
    assert float(np.min(stable_max)) >= float(np.min(noisy)) - 1e-12
    assert float(np.max(stable_max)) <= float(np.max(noisy)) + 1e-12


def test_non_local_means_2d_psnr_edge_and_speed():
    """Vectorized NLM improves PSNR on textured/step images and runs <20 ms on 128x128."""
    rng = np.random.default_rng(303)
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    clean = 60.0 + 30.0 * np.sin(0.4 * xx) * np.cos(0.4 * yy)
    clean[:, 32:] += 80.0
    sigma_n = 12.0
    noisy = clean + rng.normal(0.0, sigma_n, size=clean.shape)
    psnr_in = _psnr(clean, noisy)

    out_sigma = denoise.non_local_means_2d(
        noisy, patch_radius=2, search_radius=5, h=sigma_n, sigma=sigma_n
    )
    assert out_sigma.dtype == np.float64
    assert _psnr(clean, out_sigma) > psnr_in + 6.0

    # Edge jump across x=31 -> x=32 remains well preserved
    jump_clean = float(np.mean(clean[:, 32] - clean[:, 31]))
    jump_nlm = float(np.mean(out_sigma[:, 32] - out_sigma[:, 31]))
    assert abs(jump_nlm - jump_clean) < 12.0

    # Auto h estimation (h=None)
    out_auto = denoise.non_local_means_2d(noisy)
    assert _psnr(clean, out_auto) > psnr_in + 5.0

    # Search radius 0 returns copy
    assert np.allclose(denoise.non_local_means_2d(noisy, search_radius=0), noisy)

    # Speed check: < 20 ms median on 128x128 locally (60 ms ceiling on shared CI VMs)
    import os

    bench_img = rng.normal(100.0, 10.0, size=(128, 128))
    _ = denoise.non_local_means_2d(bench_img, patch_radius=2, search_radius=5, h=12.0, sigma=10.0)
    elapsed_ms = []
    for _ in range(5):
        t0 = time.perf_counter()
        _ = denoise.non_local_means_2d(
            bench_img, patch_radius=2, search_radius=5, h=12.0, sigma=10.0
        )
        elapsed_ms.append((time.perf_counter() - t0) * 1000.0)
    limit_ms = 60.0 if os.environ.get("CI") else 20.0
    assert float(np.median(elapsed_ms)) < limit_ms, f"NLM 128x128 median={elapsed_ms}"


def test_anscombe_denoise_poisson_gaussian_unbiased_and_methods():
    """Anscombe VST denoises low-photon Poisson-Gaussian images with unbiased mean."""
    rng = np.random.default_rng(404)
    h, w = 64, 64
    photons = np.full((h, w), 2.5, dtype=np.float64)
    photons[:, 32:] = 16.0
    gain = 2.5
    read_noise = 1.5
    baseline = 50.0

    clean = baseline + gain * photons
    noisy = (
        baseline
        + gain * rng.poisson(photons).astype(np.float64)
        + rng.normal(0.0, read_noise, size=photons.shape)
    )
    psnr_in = _psnr(clean, noisy)

    for method in ("nlm", "bilateral", "gaussian"):
        out = denoise.anscombe_denoise(
            noisy,
            gain=gain,
            read_noise=read_noise,
            baseline=baseline,
            method=method,
            h=1.0,
            sigma_spatial=1.5,
        )
        assert out.dtype == np.float64
        assert out.shape == clean.shape
        assert _psnr(clean, out) > psnr_in + 8.0

    # Verify edge-preserving NLM/bilateral keep step edge sharp & low-photon mean unbiased
    out_nlm = denoise.anscombe_denoise(
        noisy, gain=gain, read_noise=read_noise, baseline=baseline, method="nlm"
    )
    low_region_mean = float(np.mean(out_nlm[:, :24]))
    true_low = baseline + gain * 2.5
    assert low_region_mean == pytest.approx(true_low, abs=0.8)

    high_region_mean = float(np.mean(out_nlm[:, 40:]))
    true_high = baseline + gain * 16.0
    assert high_region_mean == pytest.approx(true_high, abs=1.2)

    # Pure low-count Poisson (lambda=1.5) unbiasedness check (beats algebraic -3/8 bias)
    low_photons = np.full((80, 80), 1.5, dtype=np.float64)
    low_noisy = rng.poisson(low_photons).astype(np.float64)
    low_denoised = denoise.anscombe_denoise(low_noisy, gain=1.0, read_noise=0.0, method="nlm")
    assert float(np.mean(low_denoised)) == pytest.approx(1.5, abs=0.12)


def _synthesize_defocus_stack(
    sharp: np.ndarray, z_true: np.ndarray, n_slices: int
) -> np.ndarray:
    """Synthesize a multi-focus `(Z, H, W)` stack via spatially varying Gaussian defocus."""
    sigmas = [0.0, 0.8, 1.6, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5]
    bank = np.stack(
        [sharp if s == 0.0 else _gaussian_blur_ref(sharp, s) for s in sigmas], axis=0
    )
    stack = np.empty((n_slices, sharp.shape[0], sharp.shape[1]), dtype=np.float64)
    for z in range(n_slices):
        dist = np.abs(float(z) - z_true)
        idx0 = np.clip(np.floor(dist).astype(np.intp), 0, len(sigmas) - 2)
        frac = np.clip(dist - idx0, 0.0, 1.0)
        b0 = np.take_along_axis(bank, idx0[None, :, :], axis=0)[0]
        b1 = np.take_along_axis(bank, (idx0 + 1)[None, :, :], axis=0)[0]
        stack[z] = (1.0 - frac) * b0 + frac * b1
    return stack


def test_extended_depth_of_field_tilted_and_stepped_stacks():
    """EDOF recovers sharp all-in-focus image and accurate float32 height map."""
    rng = np.random.default_rng(505)
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    sharp = (
        120.0
        + 45.0 * np.sin(0.55 * xx) * np.cos(0.45 * yy)
        + 30.0 * np.sin(0.85 * (xx + yy))
        + 10.0 * rng.normal(0.0, 0.3, size=(h, w))
    )

    # 1. Tilted plane from z=1.0 to z=7.0 across x
    n_tilt = 9
    z_tilt = 1.0 + 6.0 * (xx / float(w - 1))
    stack_tilt = _synthesize_defocus_stack(sharp, z_tilt, n_tilt)
    best_single_rmse = min(
        float(np.sqrt(np.mean((stack_tilt[z] - sharp) ** 2))) for z in range(n_tilt)
    )

    for method in ("laplacian", "sobel", "tenengrad", "variance"):
        fused, hmap = denoise.extended_depth_of_field(
            stack_tilt, method=method, window_size=5, smooth_height_sigma=1.0
        )
        assert fused.shape == (h, w)
        assert fused.dtype == np.float64
        assert hmap.shape == (h, w)
        assert hmap.dtype == np.float32
        assert float(np.min(hmap)) >= 0.0
        assert float(np.max(hmap)) <= float(n_tilt - 1)

        fused_rmse = float(np.sqrt(np.mean((fused - sharp) ** 2)))
        assert fused_rmse < 0.3 * best_single_rmse
        assert float(np.mean(np.abs(hmap - z_tilt))) < 0.25
        assert float(np.corrcoef(hmap.ravel(), z_tilt.ravel())[0, 1]) > 0.99

    # 2. Stepped focus stack: left plateau at z=1, right plateau at z=5
    n_step = 7
    z_step = np.where(xx < 32, 1.0, 5.0)
    stack_step = _synthesize_defocus_stack(sharp, z_step, n_step)
    fused_step, hmap_step = denoise.extended_depth_of_field(
        stack_step, method="laplacian", window_size=5, smooth_height_sigma=0.8
    )
    assert float(np.mean(hmap_step[:, :24])) == pytest.approx(1.0, abs=0.15)
    assert float(np.mean(hmap_step[:, 40:])) == pytest.approx(5.0, abs=0.15)
    assert float(np.sqrt(np.mean((fused_step - sharp) ** 2))) < 3.0

    # Softmax temperature mode & single-slice edge case
    fused_soft, hmap_soft = denoise.extended_depth_of_field(
        stack_step, method="tenengrad", temperature=0.15, smooth_height_sigma=0.0
    )
    assert hmap_soft.dtype == np.float32
    assert float(np.mean(hmap_soft[:, :24])) < 1.5
    assert float(np.mean(hmap_soft[:, 40:])) > 4.5
    assert float(np.sqrt(np.mean((fused_soft - sharp) ** 2))) < 4.0

    fused_one, hmap_one = denoise.extended_depth_of_field(stack_step[:1])
    assert np.allclose(fused_one, stack_step[0])
    assert np.all(hmap_one == 0.0) and hmap_one.dtype == np.float32


def test_image_plus_calibration_metadata_and_rgb():
    """All 5 functions support `ImagePlus` (GRAY8/GRAY16/GRAY32/RGB) and preserve metadata."""
    cal = Calibration()
    cal.pixel_width = 0.11
    cal.pixel_height = 0.11
    cal.pixel_depth = 0.35
    cal.frame_interval = 2.0
    cal.set_unit("um")
    cal.set_z_unit("um")
    cal.set_time_unit("sec")

    lut_g = Lut(
        np.stack(
            [
                np.zeros(256, np.uint8),
                np.arange(256, dtype=np.uint8),
                np.zeros(256, np.uint8),
            ],
            axis=1,
        ),
        min=0.0,
        max=4095.0,
    )

    rng = np.random.default_rng(606)
    clean2 = np.full((48, 48), 500.0, dtype=np.float32)
    clean2[:, 24:] = 1800.0
    noisy2 = (clean2 + rng.normal(0.0, 40.0, size=clean2.shape)).astype(np.float32)

    imp32 = ImagePlus("img32", ArrayPlanes(noisy2), image_type=GRAY32, luts=[lut_g], calibration=cal)
    imp32.set_prop("Objective", "60x")
    imp32.set_property("Info", "Exposure=20ms")

    for out_imp in (
        denoise.bilateral_filter_2d(imp32, sigma_spatial=2.0),
        denoise.anisotropic_diffusion_2d(imp32, n_iter=10, kappa=80.0),
        denoise.non_local_means_2d(imp32, patch_radius=2, search_radius=4, h=45.0, sigma=40.0),
        denoise.anscombe_denoise(imp32, gain=1.0, read_noise=40.0, method="nlm"),
    ):
        assert isinstance(out_imp, ImagePlus)
        assert out_imp.image_type == GRAY32
        assert out_imp.planes.shape == imp32.planes.shape
        assert out_imp.calibration.pixel_width == pytest.approx(0.11)
        assert out_imp.calibration.pixel_depth == pytest.approx(0.35)
        assert out_imp.calibration.frame_interval == pytest.approx(2.0)
        assert out_imp.calibration.unit == "µm"
        assert out_imp.calibration.z_unit == "µm"
        assert out_imp.calibration.time_unit == "sec"
        assert out_imp.get_prop("Objective") == "60x"
        assert out_imp.get_property("Info") == "Exposure=20ms"
        assert np.array_equal(out_imp.luts[0].palette, lut_g.palette)
        out_plane = out_imp.planes.plane(0, 0, 0).astype(np.float64)
        assert _psnr(clean2.astype(np.float64), out_plane) > _psnr(
            clean2.astype(np.float64), noisy2.astype(np.float64)
        )

    # Multi-slice GRAY16 stack for EDOF
    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    sharp16 = 2000.0 + 700.0 * np.sin(0.5 * xx) * np.cos(0.5 * yy)
    z_step = np.where(xx < 24, 1.0, 4.0)
    stk16 = np.clip(np.rint(_synthesize_defocus_stack(sharp16, z_step, 6)), 0, 65535).astype(np.uint16)
    imp_stk = ImagePlus("zstk", ArrayPlanes(stk16), image_type=GRAY16, calibration=cal)
    imp_stk.set_prop("Channel", "DAPI")

    fused_imp, hmap_imp = denoise.extended_depth_of_field(imp_stk, method="laplacian")
    assert isinstance(fused_imp, ImagePlus)
    assert fused_imp.image_type == GRAY16
    assert fused_imp.planes.shape == (1, 1, 1, 48, 48)
    assert fused_imp.calibration.pixel_width == pytest.approx(0.11)
    assert fused_imp.calibration.unit == "µm"
    assert fused_imp.get_prop("Channel") == "DAPI"
    assert hmap_imp.shape == (48, 48) and hmap_imp.dtype == np.float32
    assert float(np.mean(hmap_imp[:, :16])) < 1.5
    assert float(np.mean(hmap_imp[:, 32:])) > 3.5

    # COLOR_RGB support on 2D filters & EDOF stack
    rgb2 = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb2[..., 0] = np.clip(np.rint(120 + rng.normal(0, 12, (32, 32))), 0, 255).astype(np.uint8)
    rgb2[..., 1] = np.clip(np.rint(80 + rng.normal(0, 12, (32, 32))), 0, 255).astype(np.uint8)
    imp_rgb = api.from_numpy(rgb2, title="rgb", rgb=True, calibration=cal)
    rgb_out = denoise.bilateral_filter_2d(imp_rgb, sigma_spatial=2.0)
    assert isinstance(rgb_out, ImagePlus)
    assert rgb_out.image_type == COLOR_RGB
    assert rgb_out.calibration.unit == "µm"

    # COLOR_RGB multi-slice stack EDOF
    from pyfiji.ij1 import color_processor

    packed_stk = np.empty((1, 5, 1, 48, 48), dtype=np.uint32)
    for z in range(5):
        plane_rgb = np.zeros((48, 48, 3), dtype=np.uint8)
        plane_rgb[..., 1] = np.clip(np.rint(stk16[z] / 12.0), 0, 255).astype(np.uint8)
        packed_stk[0, z, 0] = color_processor.pack_rgb(plane_rgb)
    imp_rgb_stk = ImagePlus("rgb_z", ArrayPlanes(packed_stk), image_type=COLOR_RGB, calibration=cal)
    fused_rgb_imp, hmap_rgb = denoise.extended_depth_of_field(imp_rgb_stk, method="sobel")
    assert fused_rgb_imp.image_type == COLOR_RGB
    assert fused_rgb_imp.planes.shape == (1, 1, 1, 48, 48)
    assert hmap_rgb.shape == (48, 48) and hmap_rgb.dtype == np.float32

    # GRAY8 2D check
    g8 = np.clip(np.rint(100 + rng.normal(0, 8, (24, 24))), 0, 255).astype(np.uint8)
    imp_g8 = ImagePlus("g8", ArrayPlanes(g8), image_type=GRAY8, calibration=cal)
    out_g8 = denoise.non_local_means_2d(imp_g8, search_radius=3)
    assert out_g8.image_type == GRAY8 and out_g8.planes.dtype == np.uint8


def test_validation_errors():
    """Invalid shapes, dtypes/values, and parameter bounds raise `ValueError`."""
    img2 = np.ones((16, 16), dtype=np.float64)
    stk3 = np.ones((4, 16, 16), dtype=np.float64)

    with pytest.raises(ValueError):
        denoise.bilateral_filter_2d(np.ones((3, 16, 16)))
    with pytest.raises(ValueError):
        denoise.bilateral_filter_2d(np.empty((0, 16)))
    with pytest.raises(ValueError):
        denoise.bilateral_filter_2d(img2, sigma_spatial=0.0)
    with pytest.raises(ValueError):
        denoise.bilateral_filter_2d(img2, sigma_range=-1.0)
    with pytest.raises(ValueError):
        denoise.bilateral_filter_2d(img2, radius=-1)

    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(stk3)
    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(img2, n_iter=-1)
    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(img2, kappa=0.0)
    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(img2, gamma=0.0)
    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(img2, gamma=0.3)
    with pytest.raises(ValueError):
        denoise.anisotropic_diffusion_2d(img2, option=3)

    with pytest.raises(ValueError):
        denoise.non_local_means_2d(stk3)
    with pytest.raises(ValueError):
        denoise.non_local_means_2d(img2, patch_radius=-1)
    with pytest.raises(ValueError):
        denoise.non_local_means_2d(img2, search_radius=-1)
    with pytest.raises(ValueError):
        denoise.non_local_means_2d(img2, h=0.0)
    with pytest.raises(ValueError):
        denoise.non_local_means_2d(img2, sigma=-0.5)

    with pytest.raises(ValueError):
        denoise.anscombe_denoise(stk3)
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, gain=0.0)
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, read_noise=-1.0)
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, baseline=float("nan"))
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, method="unknown")
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, h=-1.0)
    with pytest.raises(ValueError):
        denoise.anscombe_denoise(img2, sigma_spatial=0.0)

    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(img2)
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(np.empty((0, 16, 16)))
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(stk3, method="brenner")
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(stk3, window_size=0)
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(stk3, window_size=4)
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(stk3, temperature=0.0)
    with pytest.raises(ValueError):
        denoise.extended_depth_of_field(stk3, smooth_height_sigma=-0.1)
