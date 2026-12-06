"""End-to-end parity tests for Batch 39 Layer-B exports in `pyfiji.api` (B39-7)."""
from __future__ import annotations

import importlib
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
    filaments,
    morphology3d,
    pipeline,
    readers,
    segmentation,
    spectral,
    stitching,
)
from pyfiji.ij1 import analyzer, macro, opener, prefs, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

B39_API_EXPORTS: dict[str, object] = {
    # morphology3d
    "erode_3d": morphology3d.erode_3d,
    "dilate_3d": morphology3d.dilate_3d,
    "opening_3d": morphology3d.opening_3d,
    "closing_3d": morphology3d.closing_3d,
    "tophat_3d": morphology3d.tophat_3d,
    "fill_holes_3d": morphology3d.fill_holes_3d,
    "clear_border_3d": morphology3d.clear_border_3d,
    "gaussian_filter_3d": morphology3d.gaussian_filter_3d,
    "median_filter_3d": morphology3d.median_filter_3d,
    "analyze_morphology_3d": morphology3d.analyze_morphology_3d,
    # spectral
    "unmix_spectral": spectral.unmix_spectral,
    "correct_bleedthrough": spectral.correct_bleedthrough,
    "compute_fret_efficiency": spectral.compute_fret_efficiency,
    "fit_frap_recovery": spectral.fit_frap_recovery,
    "fit_exponential_decay": spectral.fit_exponential_decay,
    # stitching
    "stitch_grid": stitching.stitch_grid,
    "estimate_rigid_transform": stitching.estimate_rigid_transform,
    "warp_affine_2d": stitching.warp_affine_2d,
    "register_rigid_stack": stitching.register_rigid_stack,
    # filaments
    "frangi_vesselness": filaments.frangi_vesselness,
    "tubeness_filter": filaments.tubeness_filter,
    "skeletonize_2d": filaments.skeletonize_2d,
    "analyze_skeleton": filaments.analyze_skeleton,
    "trace_filament": filaments.trace_filament,
    # segmentation
    "segment_nuclei": segmentation.segment_nuclei,
    "segment_cytoplasm": segmentation.segment_cytoplasm,
    "measure_nuc_cyto_ratio": segmentation.measure_nuc_cyto_ratio,
    "glcm_features": segmentation.glcm_features,
    "ripley_k": segmentation.ripley_k,
    # pipeline
    "run_pipeline": pipeline.run_pipeline,
    "load_pipeline": pipeline.load_pipeline,
    "validate_pipeline": pipeline.validate_pipeline,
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
def test_b39_api_all_signature_parity_and_display_free_import() -> None:
    expected_names = tuple(B39_API_EXPORTS.keys())
    for sym, ext_fn in B39_API_EXPORTS.items():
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
# 2. 3D Morphology & filtering wrappers
# ---------------------------------------------------------------------------
def test_api_morphology3d_parity() -> None:
    vol = np.zeros((11, 13, 13), dtype=bool)
    # Interior cube with an enclosed 3x3x3 hole
    vol[2:9, 3:10, 3:10] = True
    vol[4:7, 5:8, 5:8] = False
    # Border-touching voxel cluster
    vol[0:2, 0:2, 0:2] = True

    filled = api.fill_holes_3d(vol, connectivity=6)
    assert filled[5, 6, 6]

    cleared = api.clear_border_3d(filled, buffer_size=0)
    assert not np.any(cleared[0:2, 0:2, 0:2])
    assert bool(cleared[5, 6, 6])

    eroded = api.erode_3d(cleared, radius=1)
    dilated = api.dilate_3d(eroded, radius=1)
    opened = api.opening_3d(cleared, radius=1)
    closed = api.closing_3d(cleared, radius=1)
    assert np.array_equal(opened, dilated)
    assert int(np.sum(eroded)) < int(np.sum(cleared))
    assert int(np.sum(closed)) >= int(np.sum(cleared))

    # White top-hat extracts an isolated bright peak on a smooth background
    gray = np.full((7, 11, 11), 20.0, dtype=np.float32)
    gray[3, 5, 5] = 120.0
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=1.5)
    cal.set_unit("um")
    imp_gray = api.from_numpy(gray, title="morph3d", calibration=cal)

    th_imp = api.tophat_3d(imp_gray, radius=1)
    assert th_imp.calibration.pixel_depth == pytest.approx(1.5)
    assert float(api.to_numpy(th_imp)[3, 5, 5]) == pytest.approx(100.0, abs=1e-4)

    med_imp = api.median_filter_3d(imp_gray, size=3)
    assert med_imp.calibration.pixel_width == pytest.approx(0.5)
    assert float(api.to_numpy(med_imp)[3, 5, 5]) == pytest.approx(20.0, abs=1e-4)

    gauss_imp = api.gaussian_filter_3d(imp_gray, sigma=(0.8, 1.0, 1.0))
    gauss_arr = api.to_numpy(gauss_imp)
    assert gauss_imp.calibration.pixel_depth == pytest.approx(1.5)
    assert 20.0 < float(gauss_arr[3, 5, 5]) < 120.0

    labels = cleared.astype(np.int32)
    imp_lbl = api.from_numpy(labels.astype(np.uint16), title="lbl3d", calibration=cal)
    imp_int = api.from_numpy(
        np.where(cleared, 80.0, 10.0).astype(np.float32), title="int3d", calibration=cal
    )
    meas = api.analyze_morphology_3d(imp_lbl, intensity=imp_int, voxel_size=(1.5, 0.5, 0.5))
    assert len(meas) == 1
    m = meas[0]
    assert m.label == 1
    assert m.voxel_count == 7 * 7 * 7
    assert m.volume == pytest.approx(m.voxel_count * 1.5 * 0.5 * 0.5)
    assert m.surface_area > 0.0
    assert 0.0 < m.sphericity <= 1.0
    assert m.mean_intensity == pytest.approx(80.0, abs=1e-4)
    assert m.integrated_density == pytest.approx(80.0 * m.voxel_count, abs=1e-2)


# ---------------------------------------------------------------------------
# 3. Spectral unmixing, FRET & FRAP/decay kinetics wrappers
# ---------------------------------------------------------------------------
def test_api_spectral_fret_frap_parity() -> None:
    mixing = np.array([[0.8, 0.2], [0.2, 0.8]], dtype=np.float64)
    true_ab = np.zeros((2, 8, 8), dtype=np.float64)
    true_ab[0, 1:4, 1:4] = 100.0
    true_ab[1, 4:7, 4:7] = 80.0
    observed = np.einsum("ck,kyx->cyx", mixing, true_ab).astype(np.float32)

    cal = Calibration(pixel_width=0.25, pixel_height=0.25)
    cal.set_unit("um")
    # 5D (T=1, Z=1, C=2, H=8, W=8)
    imp_spec = api.from_numpy(observed[None, None, :, :, :], title="spec", calibration=cal)
    unmixed_imp, rms = api.unmix_spectral(imp_spec, mixing, method="nnls")
    assert rms < 1e-3
    assert unmixed_imp.calibration.pixel_width == pytest.approx(0.25)
    unmixed_arr = api.to_numpy(unmixed_imp, hyperstack=True)[0, 0]
    np.testing.assert_allclose(unmixed_arr, true_ab, atol=1e-2)

    # FRET bleedthrough & efficiency
    donor = np.full((6, 6), 100.0, dtype=np.float64)
    acceptor = np.full((6, 6), 80.0, dtype=np.float64)
    fret = np.full((6, 6), 83.0, dtype=np.float64)  # 0.25*100 + 0.1*80 + 50
    fc = api.correct_bleedthrough(donor, acceptor, fret, donor_bt=0.25, acceptor_bt=0.1)
    np.testing.assert_allclose(fc, 50.0, atol=1e-9)

    eff_se, stats_se = api.compute_fret_efficiency(fc, donor, mode="sensitized_emission", g_factor=1.0)
    assert stats_se["mean"] == pytest.approx(50.0 / 150.0, abs=1e-6)
    assert eff_se.shape == (6, 6)

    pre = api.from_numpy(np.full((6, 6), 60.0, dtype=np.float32), title="pre")
    post = api.from_numpy(np.full((6, 6), 100.0, dtype=np.float32), title="post")
    _, stats_pb = api.compute_fret_efficiency(pre, post, mode="acceptor_photobleaching")
    assert stats_pb["mean"] == pytest.approx(0.4, abs=1e-6)

    # FRAP single-exponential recovery
    t_frap = np.linspace(0.0, 20.0, 41)
    y_frap = 15.0 + 60.0 * (1.0 - np.exp(-t_frap / 4.0))
    frap_res = api.fit_frap_recovery(t_frap, y_frap, pre_bleach=95.0)
    assert frap_res.tau == pytest.approx(4.0, rel=1e-3)
    assert frap_res.half_time == pytest.approx(4.0 * math.log(2.0), rel=1e-3)
    assert frap_res.mobile_fraction == pytest.approx(60.0 / 80.0, rel=1e-3)
    assert frap_res.r_squared > 0.9999

    # Bi-exponential fluorescence decay
    t_dec = np.linspace(0.0, 15.0, 61)
    y_dec = 5.0 + 40.0 * np.exp(-t_dec / 1.5) + 60.0 * np.exp(-t_dec / 6.0)
    dec_res = api.fit_exponential_decay(t_dec, y_dec, components=2)
    assert dec_res.components == 2
    assert dec_res.taus[0] == pytest.approx(1.5, rel=2e-2)
    assert dec_res.taus[1] == pytest.approx(6.0, rel=2e-2)
    assert dec_res.r_squared > 0.9999


# ---------------------------------------------------------------------------
# 4. Grid stitching & rigid/affine registration wrappers
# ---------------------------------------------------------------------------
def test_api_stitching_and_rigid_registration_parity() -> None:
    yy, xx = np.mgrid[:48, :48]
    canvas = (
        80.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / 14.0)
        + 90.0 * np.exp(-((yy - 24.0) ** 2 + (xx - 28.0) ** 2) / 16.0)
        + 70.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 20.0) ** 2) / 15.0)
        + 20.0 * np.sin(0.35 * yy) * np.cos(0.3 * xx)
        + 40.0
    ).astype(np.float32)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5)
    cal.set_unit("um")
    # 2x2 overlapping tiles of size 28x28 with step 20 (overlap = 8 / 28)
    grid = [
        [
            api.from_numpy(canvas[0:28, 0:28], title="t00", calibration=cal),
            api.from_numpy(canvas[0:28, 20:48], title="t01", calibration=cal),
        ],
        [
            api.from_numpy(canvas[20:48, 0:28], title="t10", calibration=cal),
            api.from_numpy(canvas[20:48, 20:48], title="t11", calibration=cal),
        ],
    ]
    stitched = api.stitch_grid(grid, overlap=8.0 / 28.0, compute_overlap=True, blend="linear")
    assert stitched.image.calibration.pixel_width == pytest.approx(0.5)
    assert stitched.rms_residual < 0.5
    assert stitched.placements[(0, 1)].x == pytest.approx(20.0, abs=0.6)
    assert stitched.placements[(1, 0)].y == pytest.approx(20.0, abs=0.6)

    # Rigid transform estimation + warp_affine_2d + register_rigid_stack
    # Use crisp asymmetric ridges on 64x64 decaying to zero at borders
    ry, rx = np.mgrid[:64, :64]
    rigid_ref = (
        180.0 * np.exp(-((ry - 32.0) ** 2 / 3.0 + (rx - 32.0) ** 2 / 140.0))
        + 150.0 * np.exp(-((ry - 24.0) ** 2 / 90.0 + (rx - 22.0) ** 2 / 3.0))
        + 120.0 * np.exp(-((ry - 42.0) ** 2 / 6.0 + (rx - 44.0) ** 2 / 6.0))
    ).astype(np.float32)
    cy, cx = (64 - 1) / 2.0, (64 - 1) / 2.0
    theta = math.radians(8.0)
    c, s = math.cos(theta), math.sin(theta)
    dy_true, dx_true = 2.0, -3.0
    mat_fwd = np.array(
        [
            [c, -s, cy + dy_true - (c * cy - s * cx)],
            [s, c, cx + dx_true - (s * cy + c * cx)],
        ],
        dtype=np.float64,
    )
    mov = api.warp_affine_2d(rigid_ref, mat_fwd, order=1)
    ang, dy, dx, mat_est = api.estimate_rigid_transform(
        mov, rigid_ref, angle_range=(-15.0, 15.0), angle_step=1.0, refine=True
    )
    assert ang == pytest.approx(8.0, abs=0.5)
    assert dy == pytest.approx(dy_true, abs=0.6)
    assert dx == pytest.approx(dx_true, abs=0.6)
    realigned = api.warp_affine_2d(rigid_ref, mat_est, order=1)
    interior_corr = float(
        np.corrcoef(mov[8:-8, 8:-8].ravel(), realigned[8:-8, 8:-8].ravel())[0, 1]
    )
    assert interior_corr > 0.99

    stack = np.stack([rigid_ref, mov], axis=0)
    imp_stack = api.from_numpy(stack, title="rigid_stack", calibration=cal)
    aligned_imp, transforms = api.register_rigid_stack(
        imp_stack, reference_index=0, angle_range=(-15.0, 15.0), angle_step=1.0
    )
    assert aligned_imp.calibration.pixel_width == pytest.approx(0.5)
    assert len(transforms) == 2
    assert transforms[0] == (0.0, 0.0, 0.0)
    assert transforms[1][0] == pytest.approx(-8.0, abs=0.5)
    aligned_arr = api.to_numpy(aligned_imp)
    stack_corr = float(
        np.corrcoef(rigid_ref[8:-8, 8:-8].ravel(), aligned_arr[1, 8:-8, 8:-8].ravel())[0, 1]
    )
    assert stack_corr > 0.99


# ---------------------------------------------------------------------------
# 5. Filaments, vesselness, skeletonize & shortest-path tracing wrappers
# ---------------------------------------------------------------------------
def test_api_filaments_parity() -> None:
    yy, xx = np.mgrid[:40, :40]
    # Bright curved filament along y = 20 + 4 * sin(x / 6)
    curve_y = 20.0 + 4.0 * np.sin(xx / 6.0)
    img = (150.0 * np.exp(-((yy - curve_y) ** 2) / (2.0 * 1.4 ** 2))).astype(np.float32)
    cal = Calibration(pixel_width=0.325, pixel_height=0.325)
    cal.set_unit("um")
    imp = api.from_numpy(img, title="filament", calibration=cal)

    frangi_imp = api.frangi_vesselness(imp, sigmas=(1.0, 1.8))
    tube_imp = api.tubeness_filter(imp, sigma=1.5)
    assert frangi_imp.calibration.pixel_width == pytest.approx(0.325)
    assert tube_imp.calibration.pixel_width == pytest.approx(0.325)
    assert float(api.to_numpy(frangi_imp)[20, 0]) > float(api.to_numpy(frangi_imp)[2, 2])
    assert float(api.to_numpy(tube_imp)[20, 0]) > float(api.to_numpy(tube_imp)[2, 2])

    path, cost = api.trace_filament(img, start=(20, 2), end=(int(round(20 + 4 * math.sin(36 / 6.0))), 36), ridge_sigma=1.5)
    assert path.ndim == 2 and path.shape[1] == 2
    assert tuple(path[0]) == (20, 2)
    assert cost > 0.0
    # Path stays close to the curved filament ridge
    mid_y, mid_x = path[len(path) // 2]
    assert abs(mid_y - (20.0 + 4.0 * math.sin(mid_x / 6.0))) <= 2.5

    # Thick T-shaped mask -> 1-pixel skeleton -> 3 branches, 3 endpoints, 1 junction
    t_mask = np.zeros((25, 25), dtype=bool)
    t_mask[6:9, 4:21] = True
    t_mask[7:21, 11:14] = True
    skel = api.skeletonize_2d(t_mask)
    assert skel.dtype == bool
    assert int(np.sum(skel)) < int(np.sum(t_mask))

    graph = api.analyze_skeleton(skel, pixel_size=0.5)
    assert graph.n_trees == 1
    assert graph.n_endpoints == 3
    assert graph.n_junctions == 1
    assert graph.n_branches == 3
    assert graph.total_length > 10.0


# ---------------------------------------------------------------------------
# 6. Cell/nuclei segmentation, cytoplasm, GLCM & Ripley's K wrappers
# ---------------------------------------------------------------------------
def test_api_segmentation_texture_and_spatial_parity() -> None:
    yy, xx = np.mgrid[:64, :64]
    nuc1 = 220.0 * np.exp(-((yy - 24.0) ** 2 + (xx - 22.0) ** 2) / (2.0 * 4.0 ** 2))
    nuc2 = 220.0 * np.exp(-((yy - 24.0) ** 2 + (xx - 40.0) ** 2) / (2.0 * 4.0 ** 2))
    dapi = (nuc1 + nuc2 + 5.0).astype(np.float32)

    cyto1 = 120.0 * (((yy - 24.0) ** 2 + (xx - 22.0) ** 2) <= 10.0 ** 2)
    cyto2 = 120.0 * (((yy - 24.0) ** 2 + (xx - 40.0) ** 2) <= 10.0 ** 2)
    cyto_img = (cyto1 + cyto2 + 10.0).astype(np.float32)

    nuc_labels = api.segment_nuclei(dapi, min_distance=8, sigma=1.0, min_area=15)
    assert int(np.max(nuc_labels)) == 2

    cell_labels, cyto_labels = api.segment_cytoplasm(
        nuc_labels, cyto_img, max_radius=10.0, method="watershed"
    )
    assert int(np.max(cell_labels)) == 2
    assert not np.any((nuc_labels > 0) & (cyto_labels > 0))
    assert np.any(cyto_labels == 1) and np.any(cyto_labels == 2)

    # Signal concentrated in nuclei -> nuc_cyto_ratio > 1.0
    signal = np.where(nuc_labels > 0, 200.0, 50.0).astype(np.float32)
    ratios = api.measure_nuc_cyto_ratio(signal, nuc_labels, cyto_labels, background=10.0)
    assert len(ratios) == 2
    for row in ratios:
        assert row["nuc_cyto_ratio"] > 3.0

    tex = api.glcm_features(dapi, distances=(1, 2), levels=32)
    assert set(tex.keys()) == {
        "contrast",
        "dissimilarity",
        "homogeneity",
        "asm",
        "energy",
        "correlation",
        "entropy",
    }
    assert tex["entropy"] > 0.0 and tex["contrast"] > 0.0

    # Clustered points yield Besag L(r) - r > 0 at small radius
    rng = np.random.default_rng(7)
    c1 = rng.normal(loc=(25.0, 25.0), scale=1.5, size=(15, 2))
    c2 = rng.normal(loc=(75.0, 75.0), scale=1.5, size=(15, 2))
    pts = np.vstack([c1, c2])
    k_vals, l_minus_r = api.ripley_k(pts, radii=[6.0, 12.0], bounds=(0.0, 100.0, 0.0, 100.0))
    assert k_vals.shape == (2,)
    assert float(l_minus_r[0]) > 0.0


# ---------------------------------------------------------------------------
# 7. Declarative pipeline wrappers (YAML/dict + dynamic api.<name> steps)
# ---------------------------------------------------------------------------
def test_api_pipeline_wrappers_and_dynamic_b39_steps(tmp_path: pathlib.Path) -> None:
    yy, xx = np.mgrid[:48, :48]
    dapi = (
        200.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 3.5 ** 2))
        + 200.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 32.0) ** 2) / (2.0 * 3.5 ** 2))
        + 5.0
    ).astype(np.float32)
    in_path = tmp_path / "nuclei.tif"
    out_path = tmp_path / "smoothed.tif"
    report_path = tmp_path / "pipeline_report.json"

    cal = Calibration(pixel_width=0.325, pixel_height=0.325)
    cal.set_unit("um")
    api.save_ome_tiff(api.from_numpy(dapi, title="nuclei", calibration=cal), in_path)

    yaml_path = tmp_path / "b39_workflow.yaml"
    yaml_path.write_text(
        "\n".join(
            [
                "name: b39_parity_workflow",
                "variables:",
                "  sigma: 1.0",
                "steps:",
                "  - id: load_img",
                "    op: open",
                "    params:",
                "      path: ${input_path}",
                "    output: raw_imp",
                "  - id: smooth",
                "    op: api.gaussian_filter_3d",
                "    inputs: ${raw_imp}",
                "    params:",
                "      sigma: ${sigma}",
                "    output: smooth_imp",
                "  - id: segment",
                "    op: api.segment_nuclei",
                "    inputs: ${smooth_imp}",
                "    params:",
                "      min_distance: 6",
                "      sigma: 0.5",
                "      min_area: 10",
                "    output: nuc_labels",
                "  - id: texture",
                "    op: api.glcm_features",
                "    inputs: ${smooth_imp}",
                "    params:",
                "      levels: 16",
                "    output: glcm",
                "  - id: save_smooth",
                "    op: save",
                "    inputs: ${smooth_imp}",
                "    params:",
                "      path: ${output_path}",
                "",
            ]
        ),
        encoding="utf-8",
    )

    loaded = api.load_pipeline(yaml_path)
    assert loaded["name"] == "b39_parity_workflow"
    assert len(loaded["steps"]) == 5

    vars_map = {"input_path": str(in_path), "output_path": str(out_path)}
    assert api.validate_pipeline(loaded, variables=vars_map) == []

    bad_errors = api.validate_pipeline(
        {"name": "bad", "steps": [{"id": "s1", "op": "api.no_such_fn"}]}
    )
    assert bad_errors

    dry = api.run_pipeline(loaded, variables=vars_map, dry_run=True)
    assert dry.dry_run is True
    assert not out_path.exists()

    res = api.run_pipeline(loaded, variables=vars_map, report_path=report_path)
    assert res.dry_run is False
    assert out_path.is_file()
    assert report_path.is_file()
    assert int(np.max(res.outputs["nuc_labels"])) == 2
    assert "entropy" in res.outputs["glcm"]
    assert res.artifacts["save_smooth"] == str(out_path)
    assert str(in_path) in res.provenance["input_checksums"]
    assert str(out_path) in res.provenance["output_checksums"]
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_data["name"] == "b39_parity_workflow"
