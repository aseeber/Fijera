"""End-to-end parity tests for Batch 40 Layer-B exports in `pyfiji.api` (B40-7)."""
from __future__ import annotations

import importlib.util
import inspect
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import (
    denoise,
    optical_flow,
    pipeline,
    profiling,
    readers,
    smlm,
    volumes,
)
from pyfiji.ij1 import analyzer, macro, opener, prefs, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.roi import line_roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

B40_API_EXPORTS: dict[str, object] = {
    # optical_flow
    "optical_flow_lk": optical_flow.optical_flow_lk,
    "optical_flow_hs": optical_flow.optical_flow_hs,
    "optical_flow_pyramid": optical_flow.optical_flow_pyramid,
    "piv_flow": optical_flow.piv_flow,
    "warp_flow_2d": optical_flow.warp_flow_2d,
    "flow_kinematics": optical_flow.flow_kinematics,
    "register_elastic_stack": optical_flow.register_elastic_stack,
    # smlm
    "fit_gaussian_emitter_2d": smlm.fit_gaussian_emitter_2d,
    "localize_emitters": smlm.localize_emitters,
    "merge_blinking_emitters": smlm.merge_blinking_emitters,
    "correct_smlm_drift": smlm.correct_smlm_drift,
    "render_superres": smlm.render_superres,
    "fourier_ring_correlation": smlm.fourier_ring_correlation,
    # profiling
    "build_kymograph": profiling.build_kymograph,
    "estimate_kymograph_velocities": profiling.estimate_kymograph_velocities,
    "radial_profile": profiling.radial_profile,
    "azimuthal_profile": profiling.azimuthal_profile,
    "structure_tensor_orientation": profiling.structure_tensor_orientation,
    "directionality_histogram": profiling.directionality_histogram,
    # volumes
    "make_isotropic_3d": volumes.make_isotropic_3d,
    "resample_volume_3d": volumes.resample_volume_3d,
    "extract_ortho_slices": volumes.extract_ortho_slices,
    "compose_ortho_view": volumes.compose_ortho_view,
    "project_volume_3d": volumes.project_volume_3d,
    "depth_coded_projection": volumes.depth_coded_projection,
    "reslice_oblique_3d": volumes.reslice_oblique_3d,
    # denoise
    "bilateral_filter_2d": denoise.bilateral_filter_2d,
    "anisotropic_diffusion_2d": denoise.anisotropic_diffusion_2d,
    "non_local_means_2d": denoise.non_local_means_2d,
    "anscombe_denoise": denoise.anscombe_denoise,
    "extended_depth_of_field": denoise.extended_depth_of_field,
}


def _worktree_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


@pytest.fixture(autouse=True)
def _isolated_session(tmp_path: pathlib.Path):
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    macro.reset_abort()
    macro.set_options(None)
    rm = roi_manager.get_instance()
    if rm is not None:
        rm.reset()
        rm.close()
    pipeline.clear_custom_steps()
    try:
        yield
    finally:
        pipeline.clear_custom_steps()
        readers.uninstall()
        opener.clear_extra_readers()
        opener.clear_tiff_postprocessors()
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        macro.reset_abort()
        macro.set_options(None)
        rm = roi_manager.get_instance()
        if rm is not None:
            rm.reset()
            rm.close()


# ---------------------------------------------------------------------------
# 1. __all__ membership, signature parity & display-free import without PySide6
# ---------------------------------------------------------------------------
def test_b40_api_all_signature_parity_and_display_free_import() -> None:
    expected_names = tuple(B40_API_EXPORTS.keys())
    for sym, ext_fn in B40_API_EXPORTS.items():
        assert sym in api.__all__, f"{sym!r} missing from pyfiji.api.__all__"
        api_fn = getattr(api, sym)
        assert callable(api_fn), f"pyfiji.api.{sym} is not callable"

        api_params = list(inspect.signature(api_fn).parameters.values())
        ext_params = list(inspect.signature(ext_fn).parameters.values())
        assert [(p.name, p.kind, p.default) for p in api_params] == [
            (p.name, p.kind, p.default) for p in ext_params
        ], f"Signature mismatch for {sym}: api={api_params!r} vs ext={ext_params!r}"

    probe = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "from pyfiji import api\n"
        f"for name in {expected_names!r}:\n"
        "    assert name in api.__all__\n"
        "    assert callable(getattr(api, name))\n"
        "qt = [m for m in sys.modules if (m == 'PySide6' or m.startswith('PySide6.')) and sys.modules[m] is not None]\n"
        "assert not qt, f'Unexpected PySide6 imports: {qt}'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. Optical flow, PIV, warping, kinematics & elastic registration wrappers
# ---------------------------------------------------------------------------
def test_api_optical_flow_parity() -> None:
    yy, xx = np.mgrid[:48, :48].astype(np.float64)

    def _blob_field(dy: float, dx: float) -> np.ndarray:
        return (
            150.0 * np.exp(-((yy - (20.0 + dy)) ** 2 + (xx - (22.0 + dx)) ** 2) / 18.0)
            + 90.0 * np.sin(0.25 * (yy - dy)) * np.cos(0.2 * (xx - dx))
            + 120.0
        ).astype(np.float32)

    f0 = _blob_field(0.0, 0.0)
    f1_sub = _blob_field(0.6, -0.8)
    f1_big = _blob_field(2.5, -2.0)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5)
    cal.set_unit("um")
    imp0 = api.from_numpy(f0, title="f0", calibration=cal)
    imp1_sub = api.from_numpy(f1_sub, title="f1_sub", calibration=cal)
    imp1_big = api.from_numpy(f1_big, title="f1_big", calibration=cal)

    flow_lk = api.optical_flow_lk(imp0, imp1_sub, window_radius=5, sigma=1.0)
    flow_hs = api.optical_flow_hs(f0, f1_sub, alpha=1.0, n_iter=80)
    assert flow_lk.shape == (2, 48, 48)
    assert flow_hs.shape == (2, 48, 48)
    assert float(np.median(flow_lk[0, 12:36, 12:36])) == pytest.approx(0.6, abs=0.25)
    assert float(np.median(flow_lk[1, 12:36, 12:36])) == pytest.approx(-0.8, abs=0.25)
    assert float(np.median(flow_hs[0, 12:36, 12:36])) == pytest.approx(0.6, abs=0.35)

    flow_pyr = api.optical_flow_pyramid(imp0, imp1_big, method="lk", levels=3, window_radius=4)
    assert flow_pyr.shape == (2, 48, 48)
    warped_imp = api.warp_flow_2d(imp1_big, flow_pyr, order=1, mode="edge")
    assert warped_imp.calibration.pixel_width == pytest.approx(0.5)
    warped_arr = api.to_numpy(warped_imp)
    corr_after = float(np.corrcoef(f0[10:-10, 10:-10].ravel(), warped_arr[10:-10, 10:-10].ravel())[0, 1])
    assert corr_after > 0.99

    piv = api.piv_flow(f0, f1_big, block_size=16, overlap=8, upsample=True)
    assert piv.dense_flow.shape == (2, 48, 48)
    assert float(np.median(piv.vy)) == pytest.approx(2.5, abs=0.4)
    assert float(np.median(piv.vx)) == pytest.approx(-2.0, abs=0.4)

    kin = api.flow_kinematics(flow_pyr, pixel_size=0.5, dt=2.0)
    assert kin.speed.shape == (48, 48)
    assert kin.divergence.shape == (48, 48)
    assert kin.curl.shape == (48, 48)
    assert kin.mean_speed > 0.5

    stack = np.stack([f0, f1_big], axis=0)
    imp_stack = api.from_numpy(stack, title="elastic", calibration=cal)
    aligned_imp, stack_flows = api.register_elastic_stack(
        imp_stack, reference_index=0, method="lk", levels=3, mode="reference"
    )
    assert aligned_imp.calibration.pixel_width == pytest.approx(0.5)
    assert stack_flows.shape == (2, 2, 48, 48)
    aligned_arr = api.to_numpy(aligned_imp)
    stack_corr = float(
        np.corrcoef(f0[10:-10, 10:-10].ravel(), aligned_arr[1, 10:-10, 10:-10].ravel())[0, 1]
    )
    assert stack_corr > 0.99


# ---------------------------------------------------------------------------
# 3. Single-Molecule Localization Microscopy (SMLM) wrappers
# ---------------------------------------------------------------------------
def test_api_smlm_parity() -> None:
    yy, xx = np.mgrid[:11, :11].astype(np.float64)
    sx, sy = 1.25, 1.25
    x_true, y_true = 5.3, 4.7
    patch = 12.0 + 1500.0 * (
        1.0 / (2.0 * math.pi * sx * sy)
    ) * np.exp(-0.5 * (((xx - x_true) / sx) ** 2 + ((yy - y_true) / sy) ** 2))

    single = api.fit_gaussian_emitter_2d(patch, initial_sigma=1.3, method="lsq", pixel_size=0.1)
    assert single.x == pytest.approx(x_true, abs=0.05)
    assert single.y == pytest.approx(y_true, abs=0.05)
    assert single.uncertainty_xy > 0.0

    # Multi-frame blinking + drifting constellation on a 48x48 stack
    base_coords = [
        (14.3, 14.7),
        (14.3, 33.2),
        (33.6, 15.1),
        (32.8, 32.4),
        (24.1, 23.8),
    ]
    n_frames = 10
    gy, gx = np.mgrid[:48, :48].astype(np.float64)
    stack = np.full((n_frames, 48, 48), 15.0, dtype=np.float32)
    for t in range(n_frames):
        dx = 0.2 * t
        dy = -0.15 * t
        for bx, by in base_coords:
            cx, cy = bx + dx, by + dy
            stack[t] += (
                1200.0
                / (2.0 * math.pi * 1.2 * 1.2)
                * np.exp(-0.5 * (((gx - cx) / 1.2) ** 2 + ((gy - cy) / 1.2) ** 2))
            ).astype(np.float32)

    cal = Calibration(pixel_width=0.1, pixel_height=0.1)
    cal.set_unit("um")
    imp_smlm = api.from_numpy(stack, title="smlm", calibration=cal)
    emitters = api.localize_emitters(imp_smlm, sigma_psf=1.2, threshold_factor=3.0, method="lsq")
    assert len(emitters) == n_frames * len(base_coords)

    corrected, drift_xy = api.correct_smlm_drift(
        emitters, n_bins=5, pixel_size_hist=0.2, max_shift=5.0
    )
    assert drift_xy.shape == (n_frames, 2)
    assert drift_xy[-1, 0] == pytest.approx(0.2 * (n_frames - 1), abs=0.45)
    assert drift_xy[-1, 1] == pytest.approx(-0.15 * (n_frames - 1), abs=0.45)

    merged = api.merge_blinking_emitters(corrected, max_distance=0.8, max_off_frames=1)
    assert len(merged) == len(base_coords)
    assert all(em.detections == n_frames for em in merged)

    sr = api.render_superres(corrected, shape=(96, 96), pixel_size=0.5, mode="gaussian", fixed_sigma=0.3)
    assert sr.shape == (96, 96)
    assert sr.dtype == np.float32
    assert float(np.sum(sr)) == pytest.approx(float(len(corrected)), rel=0.05)

    frc = api.fourier_ring_correlation(corrected, pixel_size=0.5, shape=(96, 96), threshold="1/7", seed=0)
    assert frc.frequencies.ndim == 1
    assert frc.nyquist_resolution == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 4. Kymograph, radial/azimuthal & structure-tensor orientation wrappers
# ---------------------------------------------------------------------------
def test_api_profiling_parity() -> None:
    # Moving bright particle along x = 6 + 1.5*t at y = 16
    t_steps, h, w = 16, 32, 48
    xx = np.arange(w, dtype=np.float64)[None, None, :]
    yy = np.arange(h, dtype=np.float64)[None, :, None]
    tt = np.arange(t_steps, dtype=np.float64)[:, None, None]
    stack = (120.0 * np.exp(-0.5 * (((yy - 16.0) / 1.5) ** 2 + ((xx - (6.0 + 1.5 * tt)) / 1.5) ** 2))).astype(
        np.float32
    )

    cal = Calibration(pixel_width=0.2, pixel_height=0.2, frame_interval=0.5)
    cal.set_unit("um")
    cal.set_time_unit("s")
    imp_stack = api.from_numpy(stack, title="kymo_src", calibration=cal)

    line_roi_obj = line_roi(4.0, 16.0, 40.0, 16.0)
    kymo_imp = api.build_kymograph(imp_stack, line_roi_obj, line_width=3, step=1.0, summary="mean")
    assert kymo_imp.calibration.pixel_width == pytest.approx(0.2)
    assert kymo_imp.calibration.pixel_height == pytest.approx(0.5)

    vel = api.estimate_kymograph_velocities(kymo_imp, pixel_size=0.2, frame_interval=0.5)
    # 1.5 px/frame * 0.2 um / 0.5 s = 0.6 um/s
    assert vel.dominant_velocity == pytest.approx(0.6, abs=0.15)
    assert vel.forward_fraction > 0.8

    # Radial & azimuthal profiles
    gy, gx = np.mgrid[:33, :33].astype(np.float64)
    r_img = (100.0 * np.exp(-((gy - 16.0) ** 2 + (gx - 16.0) ** 2) / 18.0)).astype(np.float32)
    rad = api.radial_profile(r_img, center=(16.0, 16.0), bin_width=1.0, pixel_size=0.5, statistic="mean")
    assert rad.profile[0] > rad.profile[4] > rad.profile[8]

    az_img = (50.0 + 40.0 * np.exp(-((gy - 16.0) ** 2) / 4.0) * (gx > 16.0)).astype(np.float32)
    angles, az_vals = api.azimuthal_profile(az_img, center=(16.0, 16.0), r_min=2.0, n_bins=36, degrees=True)
    assert angles.shape == (36,)
    assert float(az_vals[0]) > float(az_vals[18])

    # Structure-tensor orientation & directionality (+30 deg fiber)
    ang_rad = math.radians(30.0)
    # Up-right +30 deg fiber: perpendicular coordinate u = (y-cy)*cos(30) + (x-cx)*sin(30)
    u = (gy - 16.0) * math.cos(ang_rad) + (gx - 16.0) * math.sin(ang_rad)
    fiber = (100.0 * np.exp(-(u ** 2) / 3.0)).astype(np.float32)
    imp_fiber = api.from_numpy(fiber, title="fiber", calibration=cal)

    ori = api.structure_tensor_orientation(imp_fiber, sigma=1.5, degrees=True)
    assert ori.elevation is None
    assert float(ori.orientation[16, 16]) == pytest.approx(30.0, abs=3.0)

    d_res = api.directionality_histogram(ori, n_bins=90, weight_by_coherency=True)
    assert d_res.dominant_angle_deg == pytest.approx(30.0, abs=3.0)
    assert d_res.order_parameter > 0.85


# ---------------------------------------------------------------------------
# 5. 3D volume resampling, orthogonal views, projections & oblique reslicing
# ---------------------------------------------------------------------------
def test_api_volumes_parity() -> None:
    zz, yy, xx = np.mgrid[:8, :24, :24].astype(np.float32)
    vol = (150.0 * np.exp(-((zz - 4.0) ** 2 / 2.0 + (yy - 12.0) ** 2 / 8.0 + (xx - 10.0) ** 2 / 8.0))).astype(
        np.float32
    )
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.5)
    cal.set_unit("um")
    imp_vol = api.from_numpy(vol, title="vol3d", calibration=cal)

    iso_imp = api.make_isotropic_3d(imp_vol, order=1)
    assert iso_imp.calibration.pixel_depth == pytest.approx(0.5)
    assert iso_imp.calibration.pixel_height == pytest.approx(0.5)
    assert iso_imp.calibration.pixel_width == pytest.approx(0.5)
    assert iso_imp.n_slices == 24

    res_arr = api.resample_volume_3d(vol, output_shape=(16, 24, 24), order=1)
    assert res_arr.shape == (16, 24, 24)

    ortho = api.extract_ortho_slices(imp_vol, position=(4, 12, 10), isotropic=False)
    assert ortho.xy.shape == (24, 24)
    assert ortho.xz.shape == (8, 24)
    assert ortho.yz.shape == (24, 8)

    view_imp = api.compose_ortho_view(imp_vol, gap=4, crosshair=True, isotropic=True)
    view_arr = api.to_numpy(view_imp)
    assert view_arr.shape == (24 + 4 + 24, 24 + 4 + 24)

    proj_imp = api.project_volume_3d(imp_vol, angle_deg=0.0, axis="y", mode="max")
    assert proj_imp.n_slices == 1
    np.testing.assert_allclose(api.to_numpy(proj_imp), np.max(vol, axis=0), atol=1e-4)

    depth_imp = api.depth_coded_projection(imp_vol, colormap="fire", mode="max")
    depth_rgb = api.to_numpy(depth_imp)
    assert depth_rgb.shape == (24, 24, 3)
    assert depth_rgb.dtype == np.uint8

    oblique_imp = api.reslice_oblique_3d(
        imp_vol,
        origin=(4.0, 12.0, 10.0),
        normal=(1.0, 0.0, 0.0),
        output_shape=(16, 16),
        spacing=1.0,
    )
    oblique_arr = api.to_numpy(oblique_imp)
    assert oblique_arr.shape == (16, 16)
    assert float(np.max(oblique_arr)) > 100.0


# ---------------------------------------------------------------------------
# 6. Edge-preserving denoising & Extended Depth of Field (EDOF) wrappers
# ---------------------------------------------------------------------------
def test_api_denoise_parity() -> None:
    rng = np.random.default_rng(42)
    clean = np.zeros((32, 32), dtype=np.float64)
    clean[:, 16:] = 100.0
    noisy = (clean + rng.normal(0.0, 8.0, size=clean.shape)).astype(np.float32)

    cal = Calibration(pixel_width=0.25, pixel_height=0.25)
    cal.set_unit("um")
    imp_noisy = api.from_numpy(noisy, title="noisy", calibration=cal)

    bilat_imp = api.bilateral_filter_2d(imp_noisy, sigma_spatial=2.0, sigma_range=20.0)
    assert bilat_imp.calibration.pixel_width == pytest.approx(0.25)
    bilat_arr = api.to_numpy(bilat_imp)
    assert float(np.std(bilat_arr[:, :12])) < float(np.std(noisy[:, :12]))
    assert float(np.mean(bilat_arr[:, 20:]) - np.mean(bilat_arr[:, :12])) > 90.0

    ad_arr = api.anisotropic_diffusion_2d(noisy, n_iter=15, kappa=20.0, gamma=0.15, option=1)
    assert float(np.std(ad_arr[:, :12])) < float(np.std(noisy[:, :12]))

    nlm_arr = api.non_local_means_2d(noisy, patch_radius=2, search_radius=4, sigma=8.0)
    assert float(np.std(nlm_arr[:, :12])) < float(np.std(noisy[:, :12]))

    poisson_clean = np.full((32, 32), 25.0, dtype=np.float64)
    poisson_clean[8:24, 8:24] = 80.0
    poisson_noisy = rng.poisson(poisson_clean).astype(np.float32)
    ansc = api.anscombe_denoise(poisson_noisy, gain=1.0, read_noise=0.0, method="bilateral", h=1.0)
    assert float(np.std(ansc[:6, :6])) < float(np.std(poisson_noisy[:6, :6]))

    # Multi-focus stack: left half sharpest at z=1, right half sharpest at z=3
    yy, xx = np.mgrid[:32, :32].astype(np.float64)
    pattern = 100.0 * (np.sin(0.8 * yy) * np.cos(0.8 * xx) + 1.0)
    blurred = np.full_like(pattern, float(np.mean(pattern)))
    focus_stack = np.zeros((5, 32, 32), dtype=np.float32)
    for z in range(5):
        focus_stack[z, :, :16] = (pattern if z == 1 else blurred)[:, :16]
        focus_stack[z, :, 16:] = (pattern if z == 3 else blurred)[:, 16:]

    imp_focus = api.from_numpy(focus_stack, title="edof", calibration=cal)
    fused_imp, hmap = api.extended_depth_of_field(
        imp_focus, method="laplacian", window_size=3, smooth_height_sigma=0.0
    )
    assert fused_imp.calibration.pixel_width == pytest.approx(0.25)
    assert fused_imp.n_slices == 1
    assert hmap.dtype == np.float32
    assert float(np.median(hmap[4:-4, 2:14])) == pytest.approx(1.0, abs=0.5)
    assert float(np.median(hmap[4:-4, 18:30])) == pytest.approx(3.0, abs=0.5)


# ---------------------------------------------------------------------------
# 7. Dynamic api.<b40_fn> pipeline execution + release_check + LF check
# ---------------------------------------------------------------------------
def test_api_pipeline_dynamic_b40_steps(tmp_path: pathlib.Path) -> None:
    zz, yy, xx = np.mgrid[:6, :24, :24].astype(np.float32)
    # Strong horizontal stripe pattern so structure_tensor_orientation yields ~0 deg
    vol = (100.0 + 60.0 * np.sin(0.6 * yy) + 0.0 * zz + 0.0 * xx).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.5)
    cal.set_unit("um")

    in_path = tmp_path / "b40_vol.tif"
    out_path = tmp_path / "b40_iso.tif"
    report_path = tmp_path / "b40_report.json"
    api.save_ome_tiff(api.from_numpy(vol, title="b40_vol", calibration=cal), in_path)

    slice2d = vol[0].copy()
    slice2d_path = tmp_path / "b40_slice2d.tif"
    api.save_ome_tiff(api.from_numpy(slice2d, title="slice2d", calibration=cal), slice2d_path)

    spec = {
        "name": "b40_parity_workflow",
        "steps": [
            {
                "id": "load_vol",
                "op": "open",
                "params": {"path": "${vol_path}"},
                "output": "raw_vol",
            },
            {
                "id": "iso",
                "op": "api.make_isotropic_3d",
                "inputs": "${raw_vol}",
                "params": {"order": 1},
                "output": "iso_vol",
            },
            {
                "id": "save_iso",
                "op": "save",
                "inputs": "${iso_vol}",
                "params": {"path": "${out_path}"},
            },
            {
                "id": "load_2d",
                "op": "open",
                "params": {"path": "${slice2d_path}"},
                "output": "raw_2d",
            },
            {
                "id": "denoise_2d",
                "op": "api.bilateral_filter_2d",
                "inputs": "${raw_2d}",
                "params": {"sigma_spatial": 1.5, "sigma_range": 15.0},
                "output": "clean_2d",
            },
            {
                "id": "orient",
                "op": "api.structure_tensor_orientation",
                "inputs": "${clean_2d}",
                "params": {"sigma": 1.5, "degrees": True},
                "output": "ori_field",
            },
        ],
    }

    vars_map = {
        "vol_path": str(in_path),
        "out_path": str(out_path),
        "slice2d_path": str(slice2d_path),
    }
    assert api.validate_pipeline(spec, variables=vars_map) == []

    res = api.run_pipeline(spec, variables=vars_map, report_path=report_path)
    assert res.dry_run is False
    assert out_path.is_file()
    assert report_path.is_file()
    iso_out = res.outputs["iso_vol"]
    assert iso_out.n_slices == 18
    assert iso_out.calibration.pixel_depth == pytest.approx(0.5)
    ori_out = res.outputs["ori_field"]
    assert float(np.median(np.abs(ori_out.orientation[4:-4, 4:-4]))) < 5.0
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_data["name"] == "b40_parity_workflow"


def test_b40_write_set_lf_endings_and_release_check_modules() -> None:
    write_set = (
        REPO_ROOT / "src" / "pyfiji" / "api.py",
        REPO_ROOT / "packaging" / "release_check.py",
        REPO_ROOT / "docs" / "python-api.md",
        REPO_ROOT / "tests" / "test_api_b40_parity.py",
    )
    for path in write_set:
        assert path.is_file(), f"Missing write-set file: {path}"
        assert b"\r\n" not in path.read_bytes(), f"{path} must use LF-only line endings"

    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "packaging" / "release_check.py")],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    spec = importlib.util.spec_from_file_location(
        "_b40_release_check", REPO_ROOT / "packaging" / "release_check.py"
    )
    assert spec is not None and spec.loader is not None
    rc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc_mod)
    expected_count = len(rc_mod.PUBLIC_DISPLAY_FREE_MODULES)
    assert expected_count >= 48
    assert f"{expected_count} public modules imported without PySide6" in proc.stdout
    assert "Release check PASSED (6/6 checks)." in proc.stdout
