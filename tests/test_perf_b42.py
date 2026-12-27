"""Batch 42 performance, exact ROI equivalence, and 22-benchmark display-free suite tests."""
from __future__ import annotations

import math
import os
import pathlib
import subprocess
import sys
import time

import numpy as np
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks import api_bench
from pyfiji import api
from pyfiji.ext import analysis3d, morphometry, timeseries
from pyfiji.ij1 import image_processor, threshold_to_selection
from pyfiji.ij1.image_plus import GRAY8

B41_BENCH_NAMES = (
    "timeseries",
    "pathology",
    "morphometry",
    "classify",
    "fourier",
)


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    return env


def _uncropped_mask_to_roi(mask: np.ndarray):
    """Reference uncropped `threshold_to_selection.convert` on the full mask."""
    arr = np.asarray(mask, dtype=bool)
    if not np.any(arr):
        return None
    u8 = np.where(arr, np.uint8(255), np.uint8(0))
    plane = image_processor.Plane(u8, GRAY8)
    return threshold_to_selection.convert(plane, 255, 255)


def _assert_roi_exact_match(roi_opt, roi_ref, shape: tuple[int, int]) -> None:
    if roi_ref is None:
        assert roi_opt is None
        return
    assert roi_opt is not None
    assert roi_opt.type == roi_ref.type
    assert (roi_opt.x, roi_opt.y, roi_opt.width, roi_opt.height) == (
        roi_ref.x,
        roi_ref.y,
        roi_ref.width,
        roi_ref.height,
    )
    assert roi_opt.xs == roi_ref.xs
    assert roi_opt.ys == roi_ref.ys
    if roi_ref.shape is not None:
        assert roi_opt.shape is not None
        assert roi_opt.shape.text() == roi_ref.shape.text()
        assert roi_opt.shape.winding == roi_ref.shape.winding
    else:
        assert roi_opt.shape is None

    mask_opt = api.roi_to_mask(roi_opt, shape)
    mask_ref = api.roi_to_mask(roi_ref, shape)
    assert np.array_equal(mask_opt, mask_ref)


# ---------------------------------------------------------------------------
# 1. Exact ROI equivalence for optimized `mask_to_roi` & `labels_to_rois`
# ---------------------------------------------------------------------------


def test_mask_to_roi_exact_equivalence_all_geometries():
    h, w = 96, 112
    yy, xx = np.mgrid[0:h, 0:w]

    # Empty mask
    empty = np.zeros((h, w), dtype=bool)
    assert api.mask_to_roi(empty) is None

    # Axis-aligned rectangle
    rect = np.zeros((h, w), dtype=bool)
    rect[17:43, 29:71] = True

    # Non-rectangular polygon (L-shape + triangle)
    poly = np.zeros((h, w), dtype=bool)
    poly[20:50, 20:35] = True
    poly[38:50, 20:60] = True

    # Circle
    circle = (yy - 52) ** 2 + (xx - 64) ** 2 <= 15 ** 2

    # Donut with hole (COMPOSITE ShapeRoi)
    donut = ((yy - 48) ** 2 + (xx - 56) ** 2 <= 18 ** 2) & (
        ((yy - 48) ** 2 + (xx - 56) ** 2) > 7 ** 2
    )

    # Disconnected multi-component mask (COMPOSITE ShapeRoi)
    multi = ((yy - 20) ** 2 + (xx - 22) ** 2 <= 8 ** 2) | (
        (yy - 70) ** 2 + (xx - 85) ** 2 <= 10 ** 2
    )

    # Single-pixel masks: origin, interior, far corner
    px_origin = np.zeros((h, w), dtype=bool)
    px_origin[0, 0] = True
    px_mid = np.zeros((h, w), dtype=bool)
    px_mid[37, 51] = True
    px_corner = np.zeros((h, w), dtype=bool)
    px_corner[h - 1, w - 1] = True

    # 1-pixel diagonal line (8-connected staircase test)
    diag = np.zeros((h, w), dtype=bool)
    for k in range(12):
        diag[30 + k, 40 + k] = True

    # Full-frame mask
    full = np.ones((h, w), dtype=bool)

    for name, mask in (
        ("rect", rect),
        ("poly", poly),
        ("circle", circle),
        ("donut", donut),
        ("multi", multi),
        ("px_origin", px_origin),
        ("px_mid", px_mid),
        ("px_corner", px_corner),
        ("diag", diag),
        ("full", full),
    ):
        roi_opt = api.mask_to_roi(mask)
        roi_ref = _uncropped_mask_to_roi(mask)
        _assert_roi_exact_match(roi_opt, roi_ref, (h, w))
        assert np.array_equal(api.roi_to_mask(roi_opt, (h, w)), mask), f"Round-trip failed for {name}"


def test_labels_to_rois_exact_equivalence_and_roundtrip():
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w]
    labels = np.zeros((h, w), dtype=np.int32)
    # Mix of rectangle, circle, donut, disconnected component, and single pixel with non-contiguous IDs
    labels[10:25, 12:30] = 2
    labels[(yy - 45) ** 2 + (xx - 80) ** 2 <= 12 ** 2] = 5
    donut = ((yy - 95) ** 2 + (xx - 35) ** 2 <= 15 ** 2) & (
        ((yy - 95) ** 2 + (xx - 35) ** 2) > 5 ** 2
    )
    labels[donut] = 9
    labels[90:96, 90:96] = 14
    labels[105:111, 105:111] = 14  # disconnected label 14
    labels[0, 127] = 20  # single pixel on far edge

    rois = api.labels_to_rois(labels, add_to_manager=False)
    expected_ids = [2, 5, 9, 14, 20]
    assert [r.name for r in rois] == [f"label-{lid}" for lid in expected_ids]

    for roi_opt, lid in zip(rois, expected_ids, strict=False):
        mask = labels == lid
        roi_ref = _uncropped_mask_to_roi(mask)
        _assert_roi_exact_match(roi_opt, roi_ref, (h, w))
        assert np.array_equal(api.roi_to_mask(roi_opt, (h, w)), mask)

    rebuilt = api.rois_to_labels(rois, (h, w))
    # `rois_to_labels` assigns dense 1..K IDs in ROI order
    for dense_id, orig_id in enumerate(expected_ids, start=1):
        assert np.array_equal(rebuilt == dense_id, labels == orig_id)


# ---------------------------------------------------------------------------
# 2. Exact numerical equivalence for optimized Layer-B hot loops
# ---------------------------------------------------------------------------


def test_timeseries_ar1_matrix_and_fft_paths_match_reference():
    rng = np.random.default_rng(4201)

    # Direct reference FISTA using `_ar1_forward` / `_ar1_adjoint`
    def _ref_fista(arr2d: np.ndarray, gamma: float, lam: float, max_iter: int):
        lip = timeseries._ar1_lipschitz(arr2d.shape[1], gamma)
        step = 1.0 / lip
        thresh = step * lam
        s_curr = np.zeros_like(arr2d)
        z_curr = np.zeros_like(arr2d)
        t_fista = 1.0
        for _ in range(max_iter):
            resid = timeseries._ar1_forward(z_curr, gamma) - arr2d
            grad = timeseries._ar1_adjoint(resid, gamma)
            s_next = np.maximum(0.0, (z_curr - step * grad) - thresh)
            diff = s_next - s_curr
            restart_dot = np.sum((z_curr - s_next) * diff, axis=1, keepdims=True)
            if np.all(restart_dot > 0.0):
                t_next = 1.0
                z_next = s_next
            else:
                t_next = 0.5 * (1.0 + math.sqrt(1.0 + 4.0 * t_fista * t_fista))
                beta = (t_fista - 1.0) / t_next
                z_next = s_next + beta * diff
                rm = (restart_dot > 0.0)[:, 0]
                if np.any(rm):
                    z_next[rm] = s_next[rm]
            rel = float(np.linalg.norm(diff)) / max(1.0, float(np.linalg.norm(s_next)))
            s_curr, z_curr, t_fista = s_next, z_next, t_next
            if rel < 1e-7:
                break
        return timeseries._ar1_forward(s_curr, gamma), s_curr

    # Moderate T <= 1024 (Gram matrix path)
    y_short = rng.normal(0.0, 0.2, size=(3, 100))
    y_short[:, 20] += 3.0
    y_short[:, 65] += 2.0
    c_opt, s_opt = timeseries.deconvolve_calcium_ar1(y_short, gamma=0.88, lam=0.05, max_iter=120)
    c_ref, s_ref = _ref_fista(y_short, 0.88, 0.05, 120)
    assert np.allclose(c_opt, c_ref, atol=1e-10)
    assert np.allclose(s_opt, s_ref, atol=1e-10)

    # Long T > 1024 (FFT path)
    y_long = rng.normal(0.0, 0.1, size=(1, 1100))
    y_long[0, 100] += 4.0
    y_long[0, 600] += 3.5
    c_long, s_long = timeseries.deconvolve_calcium_ar1(y_long, gamma=0.85, lam=0.05, max_iter=40)
    c_long_ref, s_long_ref = _ref_fista(y_long, 0.85, 0.05, 40)
    assert np.allclose(c_long, c_long_ref, atol=1e-9)
    assert np.allclose(s_long, s_long_ref, atol=1e-9)

    # gamma == 0 fast path
    c_zero, s_zero = timeseries.deconvolve_calcium_ar1(np.array([0.0, 0.5, 2.0]), gamma=0.0, lam=0.3)
    assert np.allclose(s_zero, [0.0, 0.2, 1.7], atol=1e-12)
    assert np.allclose(c_zero, s_zero, atol=1e-12)


def test_analysis3d_edt_exact_cropped_anisotropic_and_fh_fallback():
    # Small cropped anisotropic 3D box vs brute-force exact distance
    fg = np.zeros((10, 14, 14), dtype=bool)
    fg[3:8, 4:10, 5:11] = True
    fg[5, 6, 7] = False  # interior hole
    sp = (1.5, 0.75, 0.5)
    edt = analysis3d.distance_transform_3d(fg, spacing=sp)

    bg_coords = np.argwhere(~fg).astype(np.float64) * np.array(sp)[None, :]
    fg_coords = np.argwhere(fg)
    for z, y, x in fg_coords:
        pt = np.array([z * sp[0], y * sp[1], x * sp[2]])
        d_exact = float(np.sqrt(np.min(np.sum((bg_coords - pt) ** 2, axis=1))))
        assert float(edt[z, y, x]) == pytest.approx(d_exact, abs=1e-5)

    # Large axis (> 192) exercises the FH fallback branch cleanly
    strip_long = np.zeros((220, 12), dtype=bool)
    strip_long[10:210, 2:10] = True
    edt_long = analysis3d.distance_transform_3d(strip_long, spacing=(1.0, 1.0))
    assert float(edt_long[110, 6]) == pytest.approx(4.0, abs=1e-5)
    assert float(edt_long[10, 6]) == pytest.approx(1.0, abs=1e-5)


def test_morphometry_local_thickness_anisotropic_and_isotropic():
    # Anisotropic 2D strip of height 8 px with sy=0.5, sx=1.0 -> physical width 4.0
    strip = np.zeros((24, 32), dtype=bool)
    strip[8:16, 4:28] = True
    th = morphometry.local_thickness_2d(strip, spacing=(0.5, 1.0))
    assert abs(float(np.mean(th[8:16, 12:20])) - 4.0) <= 0.6


# ---------------------------------------------------------------------------
# 3. Generous regression speed checks & 22/22 zero-PySide6 subprocess gate
# ---------------------------------------------------------------------------


def test_perf_regression_generous_budgets():
    # Warm up module imports before measuring pure compute speed
    _ = api_bench._bench_labels_rois_roundtrip()
    _ = api_bench._bench_timeseries()
    _ = api_bench._bench_morphometry()

    r_roi = api_bench._bench_labels_rois_roundtrip()
    r_ts = api_bench._bench_timeseries()
    r_morph = api_bench._bench_morphometry()

    # Generous CI-safe budgets (post-optimization wall times are ~35ms, ~10ms, ~12ms warmed;
    # scaled 2.5x on shared CI runners for noisy-neighbor headroom)
    ci_scale = 2.5 if os.environ.get("CI") else 1.0
    assert r_roi.wall_ms < 400.0 * ci_scale, f"labels_rois_roundtrip too slow: {r_roi.wall_ms:.1f} ms"
    assert r_ts.wall_ms < 200.0 * ci_scale, f"timeseries too slow: {r_ts.wall_ms:.1f} ms"
    assert r_morph.wall_ms < 250.0 * ci_scale, f"morphometry too slow: {r_morph.wall_ms:.1f} ms"

    t0 = time.perf_counter()
    payload = api_bench.run_all_benchmarks(suite="all")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert len(payload["benchmarks"]) == 22
    assert payload["display_free"] is True
    assert elapsed_ms < 5000.0 * ci_scale, f"Full 22-benchmark suite too slow: {elapsed_ms:.1f} ms"


@pytest.mark.parametrize(
    ("bench_fn", "expected_name"),
    [
        (api_bench._bench_timeseries, "timeseries"),
        (api_bench._bench_pathology, "pathology"),
        (api_bench._bench_morphometry, "morphometry"),
        (api_bench._bench_classify, "classify"),
        (api_bench._bench_fourier, "fourier"),
    ],
)
def test_individual_b41_bioimaging_benchmarks(bench_fn, expected_name: str):
    row = bench_fn()
    assert isinstance(row, api_bench.ApiBenchRow)
    assert row.name == expected_name
    assert row.wall_ms >= 0.0
    assert row.peak_kb >= 0.0
    assert row.operation and row.throughput and row.detail


def test_22_benchmark_suite_zero_pyside6_in_fresh_subprocess():
    probe = (
        "import sys; "
        "from benchmarks import api_bench; "
        "p = api_bench.run_all_benchmarks(suite='all'); "
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
        "assert p['display_free'] is True; "
        "assert len(p['benchmarks']) == 22; "
        "assert len(p['bioimaging_benchmarks']) == 17; "
        "names = {r['name'] for r in p['benchmarks']}; "
        "assert {'timeseries', 'pathology', 'morphometry', 'classify', 'fourier'} <= names"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        env=_subprocess_env(),
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_b42_write_set_lf_line_endings_and_layer_b_headers():
    for rel in (
        "src/pyfiji/api.py",
        "src/pyfiji/ext/timeseries.py",
        "src/pyfiji/ext/analysis3d.py",
        "src/pyfiji/ext/morphometry.py",
        "benchmarks/api_bench.py",
        "tests/test_layer_b_validation.py",
        "tests/test_perf_b42.py",
        "tests/test_benchmarks_hygiene_b40.py",
        "tests/test_dicom_bench_b41.py",
    ):
        raw = (REPO_ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"{rel} contains CRLF line endings"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"{rel} contains UTF-8 BOM"

    for rel in (
        "src/pyfiji/api.py",
        "src/pyfiji/ext/timeseries.py",
        "src/pyfiji/ext/analysis3d.py",
        "src/pyfiji/ext/morphometry.py",
    ):
        first_line = (REPO_ROOT / rel).read_text(encoding="utf-8").splitlines()[0]
        assert first_line.startswith('"""NOT A TRANSCRIPTION — '), f"{rel} missing ADR 0023 header"


def test_all_suite_keeps_22_row_contract_without_scaling():
    payload = api_bench.run_all_benchmarks(suite="all")
    assert len(payload["benchmarks"]) == 22
    assert "scaling_benchmarks" not in payload
    row = next(r for r in payload["benchmarks"] if r["name"] == "tiff_virtual_stack_o1")
    assert "planes_read=2/50" in row["detail"]
    assert "scaling" not in api_bench.format_markdown_table(payload)


def test_include_scaling_adds_8_64_256_rows_with_lazy_read_counts():
    payload = api_bench.run_all_benchmarks(suite="all", include_scaling=True)
    assert len(payload["benchmarks"]) == 22
    rows = payload["scaling_benchmarks"]
    assert [r["planes_total"] for r in rows] == [8, 64, 256]
    for r in rows:
        assert set(r) >= {"wall_ms", "peak_kb", "planes_total", "planes_read"}
        assert r["planes_read"] == 2  # one plane read at open + the requested slice
        assert r["planes_read"] < r["planes_total"]
    assert "Virtual-stack scaling" in api_bench.format_markdown_table(payload)
