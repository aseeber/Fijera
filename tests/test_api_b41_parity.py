"""End-to-end parity tests for Batch 41 Layer-B exports in `pyfiji.api` (B41-7)."""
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
    classify,
    fourier,
    morphometry,
    pathology,
    pipeline,
    readers,
    timeseries,
)
from pyfiji.ij1 import analyzer, macro, opener, prefs, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.roi import RECTANGLE, Roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

B41_API_EXPORTS: dict[str, object] = {
    # timeseries (7)
    "correct_bleaching": timeseries.correct_bleaching,
    "deflicker_stack": timeseries.deflicker_stack,
    "extract_roi_traces": timeseries.extract_roi_traces,
    "compute_dff": timeseries.compute_dff,
    "detect_transients": timeseries.detect_transients,
    "deconvolve_calcium_ar1": timeseries.deconvolve_calcium_ar1,
    "correlate_traces": timeseries.correlate_traces,
    # pathology (9)
    "rgb_to_optical_density": pathology.rgb_to_optical_density,
    "optical_density_to_rgb": pathology.optical_density_to_rgb,
    "unmix_stains": pathology.unmix_stains,
    "reconstruct_stain_rgb": pathology.reconstruct_stain_rgb,
    "estimate_stain_vectors_macenko": pathology.estimate_stain_vectors_macenko,
    "normalize_stain_macenko": pathology.normalize_stain_macenko,
    "normalize_color_reinhard": pathology.normalize_color_reinhard,
    "segment_tissue_foreground": pathology.segment_tissue_foreground,
    "quantify_stain_hscore": pathology.quantify_stain_hscore,
    # morphometry (7)
    "local_thickness_2d": morphometry.local_thickness_2d,
    "local_thickness_3d": morphometry.local_thickness_3d,
    "euler_characteristic": morphometry.euler_characteristic,
    "trabecular_metrics": morphometry.trabecular_metrics,
    "anisotropy_mil": morphometry.anisotropy_mil,
    "sholl_analysis": morphometry.sholl_analysis,
    "fractal_lacunarity": morphometry.fractal_lacunarity,
    # classify (9)
    "extract_pixel_features_2d": classify.extract_pixel_features_2d,
    "extract_pixel_features_3d": classify.extract_pixel_features_3d,
    "train_pixel_classifier": classify.train_pixel_classifier,
    "predict_pixel_probabilities": classify.predict_pixel_probabilities,
    "predict_pixel_labels": classify.predict_pixel_labels,
    "train_object_classifier": classify.train_object_classifier,
    "predict_object_classes": classify.predict_object_classes,
    "classifier_to_json": classify.classifier_to_json,
    "classifier_from_json": classify.classifier_from_json,
    # fourier (9)
    "bandpass_filter_2d": fourier.bandpass_filter_2d,
    "destripe_fourier_2d": fourier.destripe_fourier_2d,
    "atrous_decompose_2d": fourier.atrous_decompose_2d,
    "atrous_reconstruct_2d": fourier.atrous_reconstruct_2d,
    "wavelet_denoise_2d": fourier.wavelet_denoise_2d,
    "gabor_filter_bank_2d": fourier.gabor_filter_bank_2d,
    "compute_phasor": fourier.compute_phasor,
    "select_phasor_region": fourier.select_phasor_region,
    "retrieve_phase_tie": fourier.retrieve_phase_tie,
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
def test_b41_api_all_signature_parity_and_display_free_import() -> None:
    assert len(B41_API_EXPORTS) == 41
    expected_names = tuple(B41_API_EXPORTS.keys())
    for sym, ext_fn in B41_API_EXPORTS.items():
        assert sym in api.__all__, f"{sym!r} missing from pyfiji.api.__all__"
        api_fn = getattr(api, sym)
        assert callable(api_fn), f"pyfiji.api.{sym} is not callable"

        api_params = list(inspect.signature(api_fn).parameters.values())
        ext_params = list(inspect.signature(ext_fn).parameters.values())
        assert [(p.name, p.kind, p.default) for p in api_params] == [
            (p.name, p.kind, p.default) for p in ext_params
        ], f"Signature mismatch for {sym}: api={api_params!r} vs ext={ext_params!r}"

    b41_modules = (
        "pyfiji.api",
        "pyfiji.ext.timeseries",
        "pyfiji.ext.pathology",
        "pyfiji.ext.morphometry",
        "pyfiji.ext.classify",
        "pyfiji.ext.fourier",
    )
    probe = (
        "import importlib, sys\n"
        "sys.modules['PySide6'] = None\n"
        f"for mod_name in {b41_modules!r}:\n"
        "    importlib.import_module(mod_name)\n"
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
# 2. Time-series bleach correction, deflicker, traces, dF/F0, transients, AR1
# ---------------------------------------------------------------------------
def test_api_timeseries_parity() -> None:
    n_frames, h, w = 40, 24, 24
    t = np.arange(n_frames, dtype=np.float64)
    bleach_curve = 100.0 * np.exp(-0.02 * t) + 20.0
    flicker = np.where(t % 2 == 0, 1.05, 0.95)
    stack = np.broadcast_to((bleach_curve * flicker)[:, None, None], (n_frames, h, w)).copy()

    # Add two calcium-like transients inside an ROI [4:10, 4:10]
    spike_frames = np.zeros(n_frames, dtype=np.float64)
    for onset in (10, 25):
        decay = np.exp(-np.maximum(0.0, t - onset) / 4.0) * (t >= onset)
        spike_frames += 60.0 * decay
    stack[:, 4:10, 4:10] += spike_frames[:, None, None]
    stack = stack.astype(np.float32)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5, frame_interval=0.1)
    cal.set_unit("um")
    cal.set_time_unit("s")
    imp_stack = api.from_numpy(stack[:, None, None, :, :], title="ca_movie", calibration=cal)

    bleach_res = api.correct_bleaching(imp_stack, method="exponential", offset=20.0)
    assert bleach_res.method == "exponential"
    assert bleach_res.corrected.calibration.frame_interval == pytest.approx(0.1)
    assert float(bleach_res.frame_means_after[-1]) > float(bleach_res.frame_means_before[-1])

    deflickered = api.deflicker_stack(bleach_res.corrected, mode="multiplicative", smooth_window=5)
    assert deflickered.n_frames == n_frames

    rois = [Roi(4, 4, 6, 6, type=RECTANGLE), Roi(14, 14, 6, 6, type=RECTANGLE)]
    traces = api.extract_roi_traces(
        deflickered, rois, neuropil_radius=3, neuropil_gap=1, neuropil_factor=0.7
    )
    assert traces["raw"].shape == (2, n_frames)
    assert traces["corrected"].shape == (2, n_frames)

    dff_res = api.compute_dff(
        traces["raw"], method="rolling_percentile", window=15, percentile=15.0, return_zscore=True
    )
    assert dff_res["dff"].shape == (2, n_frames)
    assert dff_res["zscore"].shape == (2, n_frames)

    transients = api.detect_transients(
        dff_res["dff"][0], onset_sigma=2.5, offset_sigma=1.0, min_duration=2, frame_rate_hz=10.0
    )
    assert int(transients.event_count[0]) >= 1
    assert len(transients.events) >= 1

    ca_fit, spikes = api.deconvolve_calcium_ar1(dff_res["dff"][0], decay_tau_frames=4.0, lam=0.05)
    assert ca_fit.shape == (n_frames,)
    assert spikes.shape == (n_frames,)
    assert float(np.max(spikes)) > 0.0

    corr = api.correlate_traces(np.vstack([dff_res["dff"][0], dff_res["dff"][0] * 0.8 + 0.1]), max_lag=3)
    assert corr["correlation"].shape == (2, 2)
    assert corr["correlation"][0, 1] == pytest.approx(1.0, abs=1e-6)


# ---------------------------------------------------------------------------
# 3. Brightfield pathology OD, stain unmixing, Macenko, Reinhard, H-score
# ---------------------------------------------------------------------------
def test_api_pathology_parity() -> None:
    # Synthesize a brightfield H-DAB image with two nuclear regions of different DAB load
    h, w = 32, 32
    stain_mat = np.array(
        [
            [0.650, 0.704, 0.286],  # Hematoxylin
            [0.268, 0.570, 0.776],  # DAB
        ],
        dtype=np.float64,
    )
    conc = np.zeros((2, h, w), dtype=np.float64)
    # Background tissue stroma (light hematoxylin)
    conc[0, 2:30, 2:30] = 0.25
    # Nucleus 1: weak/moderate DAB
    conc[0, 5:13, 5:13] = 0.7
    conc[1, 5:13, 5:13] = 0.25
    # Nucleus 2: strong DAB
    conc[0, 18:26, 18:26] = 0.7
    conc[1, 18:26, 18:26] = 0.85

    od_syn = np.einsum("khw,kc->hwc", conc, stain_mat)
    rgb = np.clip(np.rint(255.0 * np.power(10.0, -od_syn)), 0.0, 255.0).astype(np.uint8)
    imp_rgb = api.from_numpy(rgb, title="hdab_slide", rgb=True)

    od = api.rgb_to_optical_density(imp_rgb)
    assert od.shape == (h, w, 3)
    rgb_rt = api.optical_density_to_rgb(od)
    assert rgb_rt.dtype == np.uint8
    assert float(np.mean(np.abs(rgb_rt.astype(np.float64) - rgb.astype(np.float64)))) < 2.5

    unmixed = api.unmix_stains(imp_rgb, stain="H-DAB", nonneg=True)
    assert unmixed.concentrations.shape == (3, h, w)
    dab_rgb = api.reconstruct_stain_rgb(unmixed.concentrations[1], unmixed.stain_matrix[1])
    assert dab_rgb.shape == (h, w, 3)
    assert dab_rgb.dtype == np.uint8

    vectors = api.estimate_stain_vectors_macenko(rgb, od_threshold=0.1)
    assert vectors.shape == (3, 3)

    norm_mac = api.normalize_stain_macenko(imp_rgb, reference=rgb, od_threshold=0.1, return_image_plus=True)
    assert norm_mac.width == w and norm_mac.height == h

    norm_rei = api.normalize_color_reinhard(imp_rgb, rgb, return_image_plus=True)
    assert norm_rei.width == w and norm_rei.height == h

    fg = api.segment_tissue_foreground(imp_rgb, min_area=16)
    assert fg.dtype == bool
    assert fg[8, 8] and fg[22, 22]
    assert not fg[0, 0]

    nuc_labels = np.zeros((h, w), dtype=np.int32)
    nuc_labels[5:13, 5:13] = 1
    nuc_labels[18:26, 18:26] = 2
    hscore = api.quantify_stain_hscore(imp_rgb, nuc_labels, stain="H-DAB", thresholds=(0.15, 0.35, 0.60))
    assert 0.0 < hscore.h_score <= 300.0
    assert hscore.cell_grades.shape == (2,)
    assert int(hscore.cell_grades[1]) > int(hscore.cell_grades[0])


# ---------------------------------------------------------------------------
# 4. Morphometry: local thickness, Euler, trabecular, MIL, Sholl, fractal
# ---------------------------------------------------------------------------
def test_api_morphometry_parity() -> None:
    slab_2d = np.zeros((24, 24), dtype=bool)
    slab_2d[8:16, :] = True
    cal2 = Calibration(pixel_width=0.5, pixel_height=0.5)
    imp_2d = api.from_numpy(slab_2d, title="slab2d", calibration=cal2)
    th2 = api.local_thickness_2d(imp_2d)
    assert th2.shape == (24, 24)
    assert float(np.median(th2[slab_2d])) == pytest.approx(4.0, abs=0.2)

    vol_3d = np.zeros((16, 16, 16), dtype=bool)
    vol_3d[4:12, 4:12, 4:12] = True
    # Punch a hollow pore inside for topology/trabecular interest
    vol_3d[7:9, 7:9, 7:9] = False
    cal3 = Calibration(pixel_width=0.5, pixel_height=0.5, pixel_depth=0.5)
    imp_3d = api.from_numpy(vol_3d, title="vol3d", calibration=cal3)

    th3 = api.local_thickness_3d(imp_3d)
    assert th3.shape == (16, 16, 16)
    assert float(np.max(th3)) > 0.0

    chi = api.euler_characteristic(vol_3d, connectivity=26)
    assert isinstance(chi, int)
    assert chi == 2  # hollow shell with 1 enclosed cavity has chi = 1 - 0 + 1 = 2

    tb = api.trabecular_metrics(imp_3d)
    assert 0.0 < tb.bv_tv < 1.0
    assert tb.tb_th_mean > 0.0
    assert tb.euler_number == 2

    mil = api.anisotropy_mil(vol_3d, n_orientations=14)
    assert "degree_of_anisotropy" in mil
    assert 0.0 <= mil["degree_of_anisotropy"] <= 1.0

    # Crosshair arbor for 2D Sholl analysis
    arbor = np.zeros((33, 33), dtype=bool)
    arbor[16, 4:29] = True
    arbor[4:29, 16] = True
    sholl = api.sholl_analysis(arbor, origin=(16.0, 16.0), r_min=2.0, r_max=10.0, r_step=2.0)
    assert sholl.max_intersections == 4

    frac = api.fractal_lacunarity(arbor, box_sizes=[2, 4, 8])
    assert frac.fractal_dimension > 0.5
    assert frac.lacunarity.shape == (3,)


# ---------------------------------------------------------------------------
# 5. Pixel & Object Random Forest Classification + JSON Serialization
# ---------------------------------------------------------------------------
def test_api_classify_parity(tmp_path: pathlib.Path) -> None:
    rng = np.random.default_rng(123)
    img2 = rng.normal(20.0, 1.5, size=(24, 24)).astype(np.float32)
    img2[7:17, 7:17] += 80.0
    imp2 = api.from_numpy(img2, title="clf2d")

    feats2, names2 = api.extract_pixel_features_2d(imp2, sigmas=(1.0,), features=("gaussian", "gradient"))
    assert feats2.shape == (len(names2), 24, 24)
    assert feats2.dtype == np.float32

    vol3 = rng.normal(10.0, 1.0, size=(6, 12, 12)).astype(np.float32)
    vol3[2:4, 4:8, 4:8] += 50.0
    feats3, names3 = api.extract_pixel_features_3d(vol3, sigmas=(1.0,), features=("gaussian",))
    assert feats3.shape == (len(names3), 6, 12, 12)

    scribbles = np.zeros((24, 24), dtype=np.int32)
    scribbles[0:5, 0:5] = 1
    scribbles[9:15, 9:15] = 2
    px_model = api.train_pixel_classifier(
        imp2, scribbles, sigmas=(1.0,), features=("gaussian", "gradient"), n_trees=8, max_depth=4, seed=7
    )
    probs = api.predict_pixel_probabilities(px_model, imp2)
    labels = api.predict_pixel_labels(px_model, imp2, min_confidence=0.5)
    assert probs.shape == (2, 24, 24)
    assert labels.shape == (24, 24)
    assert int(labels[12, 12]) == 2
    assert int(labels[1, 1]) == 1

    model_file = tmp_path / "pixel_model.json"
    json_str = api.classifier_to_json(px_model, path=model_file)
    assert model_file.is_file()
    reloaded = api.classifier_from_json(model_file)
    assert json_str
    np.testing.assert_array_equal(api.predict_pixel_labels(reloaded, imp2), labels)

    rows = [
        {"Area": 10.0, "Mean": 20.0},
        {"Area": 12.0, "Mean": 22.0},
        {"Area": 80.0, "Mean": 95.0},
        {"Area": 85.0, "Mean": 98.0},
    ]
    obj_model = api.train_object_classifier(rows, ["small", "small", "large", "large"], n_trees=8, seed=7)
    preds, obj_probs = api.predict_object_classes(
        obj_model, [{"Area": 11.0, "Mean": 21.0}, {"Area": 82.0, "Mean": 96.0}], return_probabilities=True
    )
    assert preds.tolist() == ["small", "large"]
    assert obj_probs.shape == (2, 2)


# ---------------------------------------------------------------------------
# 6. Fourier bandpass, destriping, wavelets, Gabor, phasors & TIE phase
# ---------------------------------------------------------------------------
def test_api_fourier_parity() -> None:
    yy, xx = np.mgrid[:32, :32].astype(np.float64)
    base = 100.0 + 30.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / 18.0)
    striped = (base + 15.0 * np.sin(2.0 * math.pi * yy / 4.0)).astype(np.float32)

    cal = Calibration(pixel_width=0.5, pixel_height=0.5)
    cal.set_unit("um")
    imp_striped = api.from_numpy(striped, title="striped", calibration=cal)

    bp_imp = api.bandpass_filter_2d(imp_striped, filter_large=20.0, filter_small=2.0, suppress_stripes="horizontal")
    assert bp_imp.calibration.pixel_width == pytest.approx(0.5)

    destriped_imp = api.destripe_fourier_2d(imp_striped, angle_deg=0.0, sigma_perp=3.0, sigma_parallel=0.8)
    destriped_arr = api.to_numpy(destriped_imp)
    assert float(np.std(destriped_arr[:8, :8])) < float(np.std(striped[:8, :8]))

    details, residual = api.atrous_decompose_2d(base, scales=3)
    assert len(details) == 3
    recon = api.atrous_reconstruct_2d(details, residual)
    np.testing.assert_allclose(recon, base, atol=1e-10)

    rng = np.random.default_rng(9)
    noisy = (base + rng.normal(0.0, 6.0, size=base.shape)).astype(np.float32)
    denoised = api.wavelet_denoise_2d(noisy, scales=3, k_sigma=3.0, mode="soft")
    assert float(np.std(denoised[:8, :8])) < float(np.std(noisy[:8, :8]))

    gabor = api.gabor_filter_bank_2d(base, orientations=4, wavelengths=(4.0, 8.0))
    assert gabor["responses"].shape == (4, 2, 32, 32)
    assert gabor["energy"].shape == (32, 32)

    # Synthetic single-exponential FLIM stack (T=32, H=8, W=8)
    t_ns = np.linspace(0.0, 12.5, 32, endpoint=False, dtype=np.float64)[:, None, None]
    flim_stack = np.broadcast_to(1000.0 * np.exp(-t_ns / 2.5), (32, 8, 8)).copy()
    phasor = api.compute_phasor(flim_stack, harmonic=1, frequency_mhz=80.0)
    assert phasor.g.shape == (8, 8)
    assert phasor.s.shape == (8, 8)
    gate = api.select_phasor_region(
        phasor,
        center_g=float(np.mean(phasor.g)),
        center_s=float(np.mean(phasor.s)),
        radius=0.1,
    )
    assert gate.dtype == bool
    assert bool(np.all(gate))

    # TIE phase retrieval on a smooth Gaussian phase object
    phi_true = 0.6 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / 25.0)
    lap_phi = np.gradient(np.gradient(phi_true, 0.5, axis=0), 0.5, axis=0) + np.gradient(
        np.gradient(phi_true, 0.5, axis=1), 0.5, axis=1
    )
    k = 2.0 * math.pi / 0.55
    dz = 1.0
    i0 = np.ones((32, 32), dtype=np.float64)
    dIdz = -(1.0 / k) * lap_phi
    i_below = i0 - dz * dIdz
    i_above = i0 + dz * dIdz
    phi_rec = api.retrieve_phase_tie(
        i_below, i0, i_above, dz=dz, wavelength_um=0.55, pixel_size_um=0.5, regularization=1e-4
    )
    assert phi_rec.shape == (32, 32)
    corr_phi = float(np.corrcoef(phi_true.ravel(), phi_rec.ravel())[0, 1])
    assert corr_phi > 0.95


# ---------------------------------------------------------------------------
# 7. Dynamic api.<b41_fn> pipeline execution + release_check + LF check
# ---------------------------------------------------------------------------
def test_api_pipeline_dynamic_b41_steps(tmp_path: pathlib.Path) -> None:
    yy, xx = np.mgrid[:24, :24].astype(np.float32)
    striped = (100.0 + 12.0 * np.sin(2.0 * math.pi * yy / 4.0) + 0.0 * xx).astype(np.float32)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5)
    cal.set_unit("um")

    in_path = tmp_path / "b41_striped.tif"
    out_path = tmp_path / "b41_destriped.tif"
    report_path = tmp_path / "b41_report.json"
    api.save_ome_tiff(api.from_numpy(striped, title="b41_striped", calibration=cal), in_path)

    spec = {
        "name": "b41_parity_workflow",
        "steps": [
            {
                "id": "load_2d",
                "op": "open",
                "params": {"path": "${in_path}"},
                "output": "raw_2d",
            },
            {
                "id": "destripe",
                "op": "api.destripe_fourier_2d",
                "inputs": "${raw_2d}",
                "params": {"angle_deg": 0.0, "sigma_perp": 3.0, "sigma_parallel": 0.8},
                "output": "clean_2d",
            },
            {
                "id": "save_clean",
                "op": "save",
                "inputs": "${clean_2d}",
                "params": {"path": "${out_path}"},
            },
        ],
    }

    vars_map = {"in_path": str(in_path), "out_path": str(out_path)}
    assert api.validate_pipeline(spec, variables=vars_map) == []

    res = api.run_pipeline(spec, variables=vars_map, report_path=report_path)
    assert res.dry_run is False
    assert out_path.is_file()
    assert report_path.is_file()
    clean_arr = api.to_numpy(res.outputs["clean_2d"])
    assert float(np.std(clean_arr)) < float(np.std(striped))
    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_data["name"] == "b41_parity_workflow"


def test_b41_write_set_lf_endings_and_release_check_modules() -> None:
    write_set = (
        REPO_ROOT / "src" / "pyfiji" / "api.py",
        REPO_ROOT / "packaging" / "release_check.py",
        REPO_ROOT / "docs" / "python-api.md",
        REPO_ROOT / "tests" / "test_api_b41_parity.py",
    )
    for path in write_set:
        assert path.is_file(), f"Missing write-set file: {path}"
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"{path} must not have UTF-8 BOM"
        assert b"\r\n" not in raw, f"{path} must use LF-only line endings"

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
        "_b41_release_check", REPO_ROOT / "packaging" / "release_check.py"
    )
    assert spec is not None and spec.loader is not None
    rc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc_mod)
    expected_count = len(rc_mod.PUBLIC_DISPLAY_FREE_MODULES)
    assert expected_count >= 48
    assert f"{expected_count} public modules imported without PySide6" in proc.stdout
    assert "Release check PASSED (6/6 checks)." in proc.stdout
