"""Comprehensive tests for `pyfiji.ext.timeseries` (B41-1)."""
from __future__ import annotations

import ast
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import timeseries
from pyfiji.ext.timeseries import (
    BleachCorrectionResult,
    TransientAnalysisResult,
    TransientEvent,
    compute_dff,
    correlate_traces,
    correct_bleaching,
    deconvolve_calcium_ar1,
    deflicker_stack,
    detect_transients,
    extract_roi_traces,
)
from pyfiji.ij1.calibration import STRAIGHT_LINE, Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.roi import OVAL, POLYGON, RECTANGLE, Roi, polygon_roi_from_points

_REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_calibrated_stack(
    arr: np.ndarray,
    *,
    title: str = "stack",
    pixel_width: float = 0.25,
    frame_interval: float = 0.1,
) -> ImagePlus:
    """Create a 5D `ImagePlus` with explicit spatial/temporal calibration and properties."""
    if arr.ndim == 3:
        arr5d = arr[:, np.newaxis, np.newaxis, :, :]
    elif arr.ndim == 4:
        # (T, C, H, W) -> (T, 1, C, H, W)
        arr5d = arr[:, np.newaxis, :, :, :]
    else:
        raise ValueError(f"Expected 3D or 4D array; got {arr.shape}")

    n_c = arr5d.shape[2]
    ramp = np.arange(256, dtype=np.uint8)
    luts = [Lut(np.stack([ramp, ramp, ramp], axis=1), min=0.0, max=255.0) for _ in range(n_c)]
    cal = Calibration(
        pixel_width=pixel_width,
        pixel_height=pixel_width,
        pixel_depth=1.0,
        frame_interval=frame_interval,
        fps=1.0 / frame_interval,
        unit="µm",
        time_unit="sec",
        value_unit="counts",
        function=STRAIGHT_LINE,
        coefficients=(0.0, 2.0),
    )
    imp = ImagePlus(title, ArrayPlanes(arr5d), luts=luts)
    imp.set_calibration(cal)
    imp.set_prop("Sensor", "sCMOS")
    imp.set_property("Session", "B41")
    return imp


def test_files_use_lf_only_and_clean_layer_b_rules():
    """Write-set files are LF-only with no BOM, proper docstring, and no forbidden helper names."""
    for rel in ("src/pyfiji/ext/timeseries.py", "tests/test_timeseries_b41.py"):
        path = _REPO_ROOT / rel
        assert path.exists(), f"Missing {path}"
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {rel}"
        assert b"\r\n" not in raw, f"CRLF detected in {rel}"

    src_text = (_REPO_ROOT / "src/pyfiji/ext/timeseries.py").read_text(encoding="utf-8")
    assert src_text.splitlines()[0].startswith('"""NOT A TRANSCRIPTION — ')

    forbidden = {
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
    tree = ast.parse(src_text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.name not in forbidden, f"Forbidden def name: {node.name}"
        elif isinstance(node, ast.Name):
            assert node.id not in forbidden, f"Forbidden name: {node.id}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in forbidden, f"Forbidden attr: {node.attr}"
        elif isinstance(node, ast.keyword):
            assert node.arg not in forbidden, f"Forbidden keyword: {node.arg}"


def test_display_free_and_pure_numpy_subprocess():
    """Importing and running `pyfiji.ext.timeseries` works with `PySide6` blocked and pure NumPy."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "from pyfiji.ext import timeseries; "
        "t = np.arange(30, dtype=np.float64); "
        "stack = (10.0 + 100.0 * np.exp(-0.04 * t))[:, None, None] * np.ones((1, 12, 12)); "
        "b = timeseries.correct_bleaching(stack, method='exponential'); "
        "d = timeseries.deflicker_stack(stack, smooth_window=5); "
        "lbl = np.zeros((12, 12), dtype=np.int32); lbl[3:7, 3:7] = 1; "
        "tr = timeseries.extract_roi_traces(stack, lbl, neuropil_radius=2, neuropil_gap=1); "
        "dff = timeseries.compute_dff(tr['corrected'], window=11, return_zscore=True); "
        "det = timeseries.detect_transients(dff['dff']); "
        "ca, sp = timeseries.deconvolve_calcium_ar1(dff['dff'], decay_tau_frames=5.0); "
        "corr = timeseries.correlate_traces(np.vstack([dff['dff'], dff['dff']]), max_lag=2); "
        "assert b.corrected.shape == stack.shape and d.shape == stack.shape; "
        "assert tr['raw'].shape == (1, 30) and ca.shape == (1, 30) and sp.shape == (1, 30); "
        "assert len(det.event_count) == 1 and corr['correlation'].shape == (2, 2); "
        "bad = [m for m in sys.modules if m.startswith(('scipy', 'skimage', 'PIL', 'sklearn'))]; "
        "assert not bad, f'Unexpected forbidden imports: {bad}'"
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


def test_correct_bleaching_simple_ratio_and_exponential():
    """Planted mono-exponential bleaching with background is accurately restored."""
    n_t, h, w = 48, 24, 24
    yy, xx = np.mgrid[:h, :w]
    cell = 200.0 * np.exp(-((yy - 12.0) ** 2 + (xx - 12.0) ** 2) / (2.0 * 3.5 ** 2))
    bg = 25.0
    k_true = 0.045
    t = np.arange(n_t, dtype=np.float64)
    decay = np.exp(-k_true * t)
    stack = bg + decay[:, None, None] * cell[None, :, :]

    # Simple ratio with explicit background + offset
    res_sr = correct_bleaching(stack, method="simple_ratio", background=20.0, offset=5.0)
    assert isinstance(res_sr, BleachCorrectionResult)
    assert res_sr.method == "simple_ratio"
    np.testing.assert_allclose(res_sr.frame_means_after, res_sr.frame_means_before[0], rtol=1e-6)
    np.testing.assert_allclose(res_sr.corrected, np.broadcast_to(stack[0], stack.shape), atol=1e-6)
    assert res_sr.scale_factors[0] == pytest.approx(1.0)

    # Exponential fit without passing background (fits asymptote c automatically)
    res_exp = correct_bleaching(stack, method="exponential")
    assert res_exp.method == "exponential"
    assert res_exp.fit_params["k"] == pytest.approx(k_true, rel=1e-3)
    assert res_exp.fit_params["c"] == pytest.approx(bg, abs=0.2)
    assert res_exp.fit_params["tau"] == pytest.approx(1.0 / k_true, rel=1e-3)
    assert res_exp.fit_params["r_squared"] > 0.9999
    np.testing.assert_allclose(res_exp.corrected, np.broadcast_to(stack[0], stack.shape), atol=0.3)
    np.testing.assert_allclose(res_exp.frame_means_after, res_exp.frame_means_before[0], atol=0.2)

    # Non-decaying / flat stack returns unit scale factors
    flat = np.full((12, 8, 8), 50.0, dtype=np.float32)
    res_flat = correct_bleaching(flat, method="exponential")
    np.testing.assert_allclose(res_flat.scale_factors, np.ones(12))
    assert res_flat.corrected.dtype == np.float32


def test_correct_bleaching_histogram_match_4d_and_clip():
    """Histogram matching restores non-linear contrast decay and handles 4D + clip flag."""
    rng = np.random.default_rng(7)
    n_t, n_c, h, w = 15, 2, 32, 32
    base0 = rng.gamma(shape=3.0, scale=20.0, size=(h, w))
    base1 = rng.gamma(shape=2.0, scale=30.0, size=(h, w))
    stack4d = np.empty((n_t, n_c, h, w), dtype=np.float64)
    for t_idx in range(n_t):
        alpha = 1.0 - 0.04 * t_idx
        gamma = 1.0 + 0.03 * t_idx
        stack4d[t_idx, 0] = 5.0 + 60.0 * (alpha * (base0 / 60.0) ** gamma)
        stack4d[t_idx, 1] = 8.0 + 50.0 * (alpha * (base1 / 50.0) ** gamma)

    res_hm = correct_bleaching(stack4d, method="histogram_match")
    assert res_hm.corrected.shape == stack4d.shape
    np.testing.assert_allclose(res_hm.frame_means_after, res_hm.frame_means_before[0], rtol=1e-2)
    np.testing.assert_allclose(res_hm.corrected[-1, 0], stack4d[0, 0], rtol=1e-2, atol=0.5)
    np.testing.assert_allclose(res_hm.corrected[-1, 1], stack4d[0, 1], rtol=1e-2, atol=0.5)

    # clip=False preserves negative residuals when background exceeds pixel values
    noisy = np.array([[[10.0, 10.0]], [[3.0, 9.0]], [[2.0, 10.0]]], dtype=np.float64)
    res_unclipped = correct_bleaching(noisy, method="simple_ratio", background=5.0, clip=False)
    assert float(np.min(res_unclipped.corrected)) < 0.0
    res_clipped = correct_bleaching(noisy, method="simple_ratio", background=5.0, clip=True)
    assert float(np.min(res_clipped.corrected)) >= 0.0


def test_correct_bleaching_and_deflicker_imageplus_calibration_and_hyperstack():
    """ImagePlus stacks/hyperstacks preserve Calibration, dtype, LUTs, properties, and RGB."""
    n_t, h, w = 20, 16, 16
    yy, xx = np.mgrid[:h, :w]
    blob = 1500.0 * np.exp(-((yy - 8.0) ** 2 + (xx - 8.0) ** 2) / 10.0)
    t = np.arange(n_t, dtype=np.float64)
    arr_u16 = np.rint(200.0 + np.exp(-0.03 * t)[:, None, None] * blob[None, :, :]).astype(np.uint16)

    imp = _make_calibrated_stack(arr_u16, title="gcamp_movie", pixel_width=0.4, frame_interval=0.05)
    res = correct_bleaching(imp, method="exponential", background=200.0)
    assert isinstance(res.corrected, ImagePlus)
    out_imp = res.corrected
    assert out_imp.planes.dtype == np.uint16
    assert out_imp.image_type == GRAY16
    assert out_imp.title == "bleach_corrected_gcamp_movie"
    assert out_imp.calibration.equals(imp.calibration)
    assert out_imp.calibration.frame_interval == pytest.approx(0.05)
    assert out_imp.calibration.value_unit == "counts"
    assert out_imp.calibration.function == STRAIGHT_LINE
    assert out_imp.calibration.coefficients == (0.0, 2.0)
    assert out_imp.calibration is not imp.calibration
    assert out_imp.get_prop("Sensor") == "sCMOS"
    assert out_imp.get_property("Session") == "B41"

    # Z-stack (nT=1, nZ>1) treated along Z
    arr_z = arr_u16[np.newaxis, :, np.newaxis, :, :].astype(np.float32)
    imp_z = ImagePlus("zstack", ArrayPlanes(arr_z))
    imp_z.set_calibration(Calibration(pixel_width=0.5, pixel_height=0.5, unit="µm"))
    res_z = correct_bleaching(imp_z, method="simple_ratio")
    assert isinstance(res_z.corrected, ImagePlus)
    assert res_z.corrected.planes.shape == arr_z.shape
    assert res_z.corrected.image_type == GRAY32
    assert res_z.corrected.calibration.pixel_width == pytest.approx(0.5)
    assert np.std(res_z.frame_means_after) < 1e-3

    # Deflicker on ImagePlus preserves calibration and dtype
    flickered = arr_u16.astype(np.float64)
    flickered[5] *= 1.8
    flickered[12] *= 0.55
    imp_fl = _make_calibrated_stack(np.rint(flickered).astype(np.uint16), title="flk")
    def_imp = deflicker_stack(imp_fl, mode="multiplicative", smooth_window=5, robust=True)
    assert isinstance(def_imp, ImagePlus)
    assert def_imp.planes.dtype == np.uint16
    assert def_imp.title == "deflickered_flk"
    assert def_imp.calibration.equals(imp_fl.calibration)
    def_means = np.mean(def_imp.planes.array[:, 0, 0], axis=(1, 2))
    assert float(np.max(def_means) - np.min(def_means)) < 0.35 * float(
        np.max(np.mean(flickered, axis=(1, 2))) - np.min(np.mean(flickered, axis=(1, 2)))
    )

    # COLOR_RGB ImagePlus support
    rgb_arr = np.zeros((6, 1, 1, 8, 8), dtype=np.uint32)
    for ti in range(6):
        val = int(round(200 * math.exp(-0.08 * ti)))
        rgb_arr[ti, 0, 0] = (0xFF << 24) | (val << 16) | ((val // 2) << 8) | 40
    imp_rgb = ImagePlus("rgb_stack", ArrayPlanes(rgb_arr), image_type=COLOR_RGB)
    res_rgb = correct_bleaching(imp_rgb, method="simple_ratio")
    assert isinstance(res_rgb.corrected, ImagePlus)
    assert res_rgb.corrected.image_type == COLOR_RGB


def test_deflicker_stack_multiplicative_and_additive():
    """Multiplicative and additive deflickering suppress high-frequency flicker."""
    n_t, h, w = 40, 16, 16
    yy, xx = np.mgrid[:h, :w]
    spatial = 100.0 * np.exp(-((yy - 8.0) ** 2 + (xx - 8.0) ** 2) / 12.0) + 10.0
    t = np.arange(n_t, dtype=np.float64)
    slow_trend = 1.0 + 0.15 * np.sin(2.0 * math.pi * t / 40.0)
    rng = np.random.default_rng(11)
    hf_flicker = 1.0 + rng.normal(0.0, 0.12, size=n_t)
    hf_flicker[17] = 2.1  # single-frame flash outlier

    clean_mult = slow_trend[:, None, None] * spatial[None, :, :]
    noisy_mult = hf_flicker[:, None, None] * clean_mult

    out_rob = deflicker_stack(noisy_mult, mode="multiplicative", smooth_window=9, robust=True)
    out_mean = deflicker_stack(noisy_mult, mode="multiplicative", smooth_window=9, robust=False)
    err_before = float(np.std(np.mean(noisy_mult - clean_mult, axis=(1, 2))))
    err_rob = float(np.std(np.mean(out_rob - clean_mult, axis=(1, 2))))
    err_mean = float(np.std(np.mean(out_mean - clean_mult, axis=(1, 2))))
    assert err_rob < 0.35 * err_before
    assert err_rob < err_mean  # median resists frame-17 flash better than mean

    # Additive mode
    add_noise = rng.normal(0.0, 20.0, size=n_t)
    add_noise[24] = 90.0
    noisy_add = clean_mult + add_noise[:, None, None]
    out_add = deflicker_stack(noisy_add, mode="additive", smooth_window=11, robust=True)
    err_add_before = float(np.std(np.mean(noisy_add - clean_mult, axis=(1, 2))))
    err_add_after = float(np.std(np.mean(out_add - clean_mult, axis=(1, 2))))
    assert err_add_after < 0.45 * err_add_before


def test_extract_roi_traces_rois_labels_neuropil_and_median():
    """Extract raw & neuropil-corrected traces from Roi objects and label maps, excluding neighbors."""
    n_t, h, w = 30, 32, 32
    t = np.arange(n_t, dtype=np.float64)
    s1 = 50.0 * np.sin(0.3 * t) + 100.0
    s2 = 30.0 * np.cos(0.2 * t) + 80.0
    np_bg = 20.0 * np.sin(0.7 * t) + 40.0

    # Background everywhere has neuropil signal `np_bg`; ROI1 and ROI2 carry pure signal + 0.7*np_bg
    stack = np.broadcast_to(np_bg[:, None, None], (n_t, h, w)).copy()

    roi1 = Roi(4, 4, 6, 6, type=RECTANGLE)
    roi2 = Roi(12, 4, 6, 6, type=OVAL)
    roi3 = polygon_roi_from_points([22, 28, 28, 22], [20, 20, 28, 28], POLYGON)

    # Inject true signals into ROI1 (4:10, 4:10) and ROI2
    stack[:, 4:10, 4:10] = (s1 + 0.7 * np_bg)[:, None, None]

    # Single-pixel cosmic spike inside ROI1 to test median vs mean
    stack[:, 6, 6] += 5000.0

    # Inject huge signal into ROI2 so we verify ROI1's neuropil annulus EXCLUDES ROI2 pixels!
    mask_check = extract_roi_traces(stack, [roi2])
    assert mask_check["areas"][0] > 0

    # Test with label map covering ROI1 (label 1) and adjacent ROI2 (label 2) inside neuropil radius
    lbl = np.zeros((h, w), dtype=np.int32)
    lbl[4:10, 4:10] = 1
    lbl[4:10, 12:18] = 2  # only 2 px away from ROI1; within neuropil_gap=1 + neuropil_radius=5!
    stack[:, lbl == 2] = (s2 + 1000.0)[:, None]

    res_mean = extract_roi_traces(
        stack, lbl, neuropil_radius=5, neuropil_gap=1, neuropil_factor=0.7, statistic="mean"
    )
    res_med = extract_roi_traces(
        stack, lbl, neuropil_radius=5, neuropil_gap=1, neuropil_factor=0.7, statistic="median"
    )
    np.testing.assert_array_equal(res_mean["roi_ids"], np.array([1, 2]))
    np.testing.assert_array_equal(res_mean["areas"], np.array([36, 36]))
    assert res_mean["neuropil_areas"][0] > 0

    # Neuropil trace for ROI1 must match `np_bg` (proving ROI2's +1000 pixels were excluded)
    np.testing.assert_allclose(res_mean["neuropil"][0], np_bg, atol=1e-9)
    # Median ignores the single 5000-count cosmic-ray pixel inside ROI1, recovering `s1` exactly!
    np.testing.assert_allclose(res_med["corrected"][0], s1, atol=1e-9)
    assert float(np.mean(res_mean["corrected"][0] - s1)) > 100.0

    # Sequence of Roi objects (RECTANGLE, OVAL, POLYGON) on ImagePlus
    imp = _make_calibrated_stack(stack.astype(np.float32))
    res_rois = extract_roi_traces(imp, [roi1, roi2, roi3], neuropil_radius=3, neuropil_gap=1)
    assert res_rois["raw"].shape == (3, n_t)
    assert res_rois["corrected"].shape == (3, n_t)
    assert res_rois["areas"][2] > 0

    # Full-image ROI leaves empty neuropil annulus -> neuropil_areas == 0, neuropil == 0
    full_roi = Roi(0, 0, w, h, type=RECTANGLE)
    res_full = extract_roi_traces(stack, [full_roi], neuropil_radius=4)
    assert res_full["neuropil_areas"][0] == 0
    np.testing.assert_allclose(res_full["neuropil"], 0.0)


def test_compute_dff_modes_1d_and_2d():
    """Rolling percentile, rolling min, prestimulus, F0 smoothing, and z-score work cleanly."""
    n_t = 120
    t = np.arange(n_t, dtype=np.float64)
    drift_f0 = 100.0 + 8.0 * np.sin(2.0 * math.pi * t / 240.0)
    spikes = np.zeros(n_t, dtype=np.float64)
    spikes[30:36] = np.array([0.5, 1.0, 0.8, 0.5, 0.3, 0.1])
    spikes[80:86] = np.array([0.6, 1.2, 0.9, 0.6, 0.3, 0.1])
    trace_1d = drift_f0 * (1.0 + spikes)

    res_rp = compute_dff(
        trace_1d,
        method="rolling_percentile",
        window=21,
        percentile=15.0,
        smooth_f0_window=5,
        return_zscore=True,
    )
    assert res_rp["dff"].shape == (n_t,)
    assert res_rp["f0"].shape == (n_t,)
    assert res_rp["zscore"].shape == (n_t,)
    np.testing.assert_allclose(res_rp["f0"], drift_f0, rtol=0.04)
    assert res_rp["dff"][31] == pytest.approx(1.0, abs=0.1)
    assert res_rp["dff"][81] == pytest.approx(1.2, abs=0.1)

    # Rolling min
    res_min = compute_dff(trace_1d[np.newaxis, :], method="rolling_min", window=21)
    assert res_min["dff"].shape == (1, n_t)
    assert float(np.max(res_min["f0"] - drift_f0)) < 1.0

    # Prestimulus with slice, integer, bool mask, and index list
    const_f0 = np.full((2, n_t), 50.0, dtype=np.float64)
    const_f0[0, 40:50] = 100.0  # dFF = 1.0
    const_f0[1, 40:50] = 75.0   # dFF = 0.5

    for selector in (slice(0, 20), 20, np.arange(20), np.arange(n_t) < 20):
        res_pre = compute_dff(const_f0, method="prestimulus", baseline_frames=selector)
        np.testing.assert_allclose(res_pre["f0"], 50.0)
        assert res_pre["dff"][0, 45] == pytest.approx(1.0)
        assert res_pre["dff"][1, 45] == pytest.approx(0.5)


def test_detect_transients_accuracy_and_edge_cases():
    """Detect planted transients with accurate kinetics, IEI, merging, and empty-ROI handling."""
    fps = 10.0
    n_t = 200
    rng = np.random.default_rng(101)
    noise = rng.normal(0.0, 0.03, size=(2, n_t))

    # ROI 0: two clean transients at t=30 and t=120
    # ROI 1: pure baseline noise (0 events)
    traces = noise.copy()
    for peak_start, amp in ((30, 1.2), (120, 0.9)):
        # 2-frame linear rise, exponential decay tau=8 frames
        traces[0, peak_start] += 0.5 * amp
        traces[0, peak_start + 1] += amp
        k = np.arange(1, 35)
        traces[0, peak_start + 1 + k] += amp * np.exp(-k / 8.0)

    res = detect_transients(
        traces,
        onset_sigma=4.0,
        offset_sigma=1.0,
        min_duration=3,
        min_separation=3,
        frame_rate_hz=fps,
    )
    assert isinstance(res, TransientAnalysisResult)
    assert res.frame_rate_hz == fps
    np.testing.assert_array_equal(res.event_count, np.array([2, 0]))
    assert res.mean_frequency_hz[0] == pytest.approx(2.0 / (n_t / fps))
    assert res.mean_frequency_hz[1] == pytest.approx(0.0)
    assert math.isnan(res.mean_amplitude[1])
    assert math.isnan(res.mean_fwhm_s[1])
    assert math.isnan(res.mean_half_decay_s[1])
    assert math.isnan(res.mean_auc[1])

    ev0, ev1 = res.events
    assert isinstance(ev0, TransientEvent)
    assert ev0.roi_index == 0 and ev1.roi_index == 0
    assert ev0.start_frame <= ev0.peak_frame <= ev0.end_frame
    assert ev0.peak_frame == 31
    assert ev1.peak_frame == 121
    assert ev0.peak_amplitude == pytest.approx(1.2, abs=0.12)
    assert ev1.peak_amplitude == pytest.approx(0.9, abs=0.12)
    # half-decay for tau=8 frames is 8 * ln(2) ~ 5.55 frames
    assert ev0.half_decay_frames == pytest.approx(8.0 * math.log(2.0), abs=1.5)
    assert ev0.rise_time_frames > 0.0
    assert ev0.fwhm_frames > ev0.half_decay_frames
    assert ev0.auc > 5.0
    assert ev0.inter_event_interval_frames is None
    assert ev1.inter_event_interval_frames == pytest.approx(90.0)

    # Noiseless 1D pulse + min_separation merging
    clean_1d = np.zeros(40, dtype=np.float64)
    clean_1d[10:14] = 1.0
    clean_1d[15:19] = 0.8  # 1-frame gap < min_separation=2 -> merges into 1 event
    res_merged = detect_transients(clean_1d, min_duration=2, min_separation=2)
    assert res_merged.event_count[0] == 1
    assert res_merged.events[0].start_frame == 10
    assert res_merged.events[0].end_frame == 18


def test_deconvolve_calcium_ar1_planted_spikes():
    """AR(1) FISTA deconvolution recovers denoised calcium and sparse spike locations."""
    n_t = 120
    tau_true = 8.0
    gamma_true = math.exp(-1.0 / tau_true)

    spikes_true = np.zeros((2, n_t), dtype=np.float64)
    spikes_true[0, [15, 55, 90]] = [1.5, 2.0, 1.2]
    spikes_true[1, [25, 70]] = [1.8, 1.0]

    clean = np.zeros_like(spikes_true)
    for t_idx in range(n_t):
        prev = clean[:, t_idx - 1] if t_idx > 0 else 0.0
        clean[:, t_idx] = gamma_true * prev + spikes_true[:, t_idx]

    rng = np.random.default_rng(23)
    observed = clean + rng.normal(0.0, 0.04, size=clean.shape)

    denoised, inferred = deconvolve_calcium_ar1(
        observed,
        decay_tau_frames=tau_true,
        lam=0.15,
        max_iter=300,
        nonneg=True,
    )
    assert denoised.shape == observed.shape
    assert inferred.shape == observed.shape
    assert float(np.min(inferred)) >= 0.0
    rmse_raw = float(np.sqrt(np.mean((observed - clean) ** 2)))
    rmse_den = float(np.sqrt(np.mean((denoised - clean) ** 2)))
    assert rmse_den < rmse_raw

    # Spike mass concentrates within +-1 frame of planted spike times
    for t_spike in (15, 55, 90):
        assert float(np.sum(inferred[0, t_spike - 1 : t_spike + 2])) > 0.8
    # Silent region stays sparse
    assert float(np.max(inferred[0, 35:50])) < 0.05

    # 1D auto-gamma and explicit gamma modes
    den_1d, sp_1d = deconvolve_calcium_ar1(observed[0], lam=0.15, max_iter=250)
    assert den_1d.shape == (n_t,) and sp_1d.shape == (n_t,)
    assert float(np.corrcoef(den_1d, clean[0])[0, 1]) > 0.99

    # nonneg=False allows negative spikes
    step = np.zeros(40, dtype=np.float64)
    step[10:25] = 1.0
    step[25:] = -1.0
    _, sp_signed = deconvolve_calcium_ar1(step, gamma=0.5, lam=0.05, nonneg=False)
    assert float(np.min(sp_signed)) < -0.5


def test_correlate_traces_zero_lag_and_lagged_xcorr():
    """Zero-lag Pearson correlation and lagged cross-correlation recover exact lags."""
    n_t = 100
    t = np.arange(n_t, dtype=np.float64)
    pulse = np.exp(-0.5 * ((t - 40.0) / 3.0) ** 2)
    delayed = np.exp(-0.5 * ((t - 44.0) / 3.0) ** 2)  # lags trace 0 by +4 frames
    anti_lead = -np.exp(-0.5 * ((t - 37.0) / 3.0) ** 2)  # leads trace 0 by 3 frames (lag -3)
    flat = np.full(n_t, 5.0, dtype=np.float64)

    traces = np.vstack([pulse, delayed, anti_lead, flat])

    res0 = correlate_traces(traces, max_lag=0, demean=True)
    assert "correlation" in res0 and "lag_matrix" not in res0
    np.testing.assert_allclose(np.diag(res0["correlation"][:3, :3]), 1.0)
    np.testing.assert_allclose(res0["correlation"][3, :], 0.0)
    np.testing.assert_allclose(res0["correlation"][:, 3], 0.0)

    res_lag = correlate_traces(traces, max_lag=8, demean=True)
    assert res_lag["lag_matrix"].shape == (4, 4)
    assert res_lag["peak_correlation"].shape == (4, 4)
    assert res_lag["cross_correlation"].shape == (4, 4, 17)
    assert len(res_lag["lags"]) == 17

    assert res_lag["lag_matrix"][0, 1] == 4
    assert res_lag["lag_matrix"][1, 0] == -4
    assert res_lag["peak_correlation"][0, 1] > 0.999

    assert res_lag["lag_matrix"][0, 2] == -3
    assert res_lag["peak_correlation"][0, 2] < -0.999

    # demean=False treats constant offset as positive cosine similarity
    res_undemeaned = correlate_traces(np.vstack([flat, 2.0 * flat]), max_lag=0, demean=False)
    assert res_undemeaned["correlation"][0, 1] == pytest.approx(1.0)


def test_timeseries_validation_errors():
    """Invalid inputs, shapes, methods, and out-of-range parameters raise `ValueError`."""
    stack3 = np.ones((6, 8, 8), dtype=np.float64)
    traces2 = np.ones((2, 20), dtype=np.float64)

    with pytest.raises(ValueError):
        correct_bleaching(stack3, method="unknown")
    with pytest.raises(ValueError):
        correct_bleaching(np.ones((8, 8)), method="simple_ratio")
    with pytest.raises(ValueError):
        correct_bleaching(np.ones((1, 8, 8)), method="simple_ratio")

    with pytest.raises(ValueError):
        deflicker_stack(stack3, mode="median")
    with pytest.raises(ValueError):
        deflicker_stack(stack3, smooth_window=0)

    with pytest.raises(ValueError):
        extract_roi_traces(stack3, [], statistic="mean")
    with pytest.raises(ValueError):
        extract_roi_traces(stack3, np.zeros((8, 8), dtype=np.int32))
    with pytest.raises(ValueError):
        extract_roi_traces(stack3, np.ones((8, 8), dtype=np.float32))
    with pytest.raises(ValueError):
        extract_roi_traces(stack3, np.ones((8, 8), dtype=np.int32), statistic="max")

    with pytest.raises(ValueError):
        compute_dff(traces2, method="bad")
    with pytest.raises(ValueError):
        compute_dff(traces2, method="prestimulus", baseline_frames=None)
    with pytest.raises(ValueError):
        compute_dff(traces2, percentile=120.0)

    with pytest.raises(ValueError):
        detect_transients(traces2, onset_sigma=1.0, offset_sigma=2.0)
    with pytest.raises(ValueError):
        detect_transients(traces2, frame_rate_hz=0.0)

    with pytest.raises(ValueError):
        deconvolve_calcium_ar1(traces2, gamma=0.9, decay_tau_frames=5.0)
    with pytest.raises(ValueError):
        deconvolve_calcium_ar1(traces2, gamma=1.0)
    with pytest.raises(ValueError):
        deconvolve_calcium_ar1(traces2, lam=-0.1)

    with pytest.raises(ValueError):
        correlate_traces(traces2, max_lag=20)
    with pytest.raises(ValueError):
        correlate_traces(traces2, max_lag=-1)
