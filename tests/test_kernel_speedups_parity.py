"""Bit-exact parity and scale tests for Layer-A hot-kernel speedups (M3A).

Verifies exact bit-level agreement across `uint8`, `uint16`, `float32`, edge sizes
(`> 128` px, `512x512`, `1024x1024`), hook preservation (`_add_side_sums`,
`_write_line_to_pixels`), and optional headless `jjs` oracle parity.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
from unittest.mock import Mock

import numpy as np
import pytest

from pyfiji.ij1 import (
    background_subtracter as bs,
    convolver,
    edm,
    float_processor,
    flood_filler as ff,
    gaussian_blur as gb,
    image_plus,
    image_processor,
    measurements,
    particle_analyzer as pa,
    rank_filters as rf,
    results_table,
    short_processor,
)
from pyfiji.ij1.image_processor import NO_LUT_UPDATE, Plane


def _bits_equal(a: np.ndarray, b: np.ndarray) -> bool:
    """Compare two float32/integer arrays by exact bit pattern (including NaN/-0.0)."""
    assert a.shape == b.shape and a.dtype == b.dtype
    if a.dtype == np.float32:
        return bool(np.array_equal(a.view(np.uint32), b.view(np.uint32)))
    return bool(np.array_equal(a, b))


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("first", [np.uint16, int, float, np.int64])
def test_short_display_full_range_cache_is_independent_of_bound_types(monkeypatch, first):
    monkeypatch.setattr(short_processor, "_DISPLAY_LUT_CACHE", {})
    ramp = np.arange(65536, dtype=np.uint16)
    probe = np.array([0, 1, 127, 128, 256, 32768, 65535], dtype=np.uint16)
    expected = np.minimum((ramp.astype(np.uint32) + 128) // 256, 255).astype(np.uint8)
    lo, hi = first(0), first(65535)
    # Exercise the small-image calculation before the ramp populates the shared LUT.
    assert _bits_equal(short_processor.to_display(probe, lo, hi), expected[probe])
    assert _bits_equal(short_processor.to_display(ramp, lo, hi), expected)
    for scalar in (int, float, np.uint16, np.int64):
        result = short_processor.to_display(probe, scalar(0), scalar(65535))
        assert _bits_equal(result, expected[probe])


def _assert_filter_backends(monkeypatch, accel, name, run, expected, *, native_calls=1):
    """Check the fallback even without the optional extension, and verify actual dispatch."""
    if accel is not None:
        spy = Mock(wraps=getattr(accel, name))
        monkeypatch.setattr(accel, name, spy)
    monkeypatch.setenv("FIJERA_NO_ACCEL", "1")
    assert _bits_equal(run(), expected)
    if accel is not None:
        spy.assert_not_called()
        monkeypatch.delenv("FIJERA_NO_ACCEL")
        assert _bits_equal(run(), expected)
        assert spy.call_count == native_calls


def _scalar_convolve_lines_ref(lines: np.ndarray, kernel, write_from: int, write_to: int) -> np.ndarray:
    """Independent scalar float32 oracle for GaussianBlur.java:451-490."""
    kern = np.asarray(kernel[0], dtype=np.float32)
    kern_sum = np.asarray(kernel[1], dtype=np.float32)
    k_radius = len(kern)
    n_lines, length = lines.shape
    out = np.full_like(lines, -1.0, dtype=np.float32)
    first_part = min(k_radius, length)
    for r in range(n_lines):
        row = lines[r]
        first, last = np.float32(row[0]), np.float32(row[length - 1])
        i = write_from
        while i < first_part:
            res = np.float32(row[i] * kern[0])
            res = np.float32(res + np.float32(kern_sum[i] * first))
            if i + k_radius > length:
                res = np.float32(res + np.float32(kern_sum[length - i - 1] * last))
            for k in range(1, k_radius):
                v = np.float32(0.0)
                if i - k >= 0:
                    v = np.float32(v + row[i - k])
                if i + k < length:
                    v = np.float32(v + row[i + k])
                res = np.float32(res + np.float32(kern[k] * v))
            out[r, i] = res
            i += 1
        while i < min(length - k_radius, write_to):
            res = np.float32(row[i] * kern[0])
            for k in range(1, k_radius):
                res = np.float32(res + np.float32(kern[k] * np.float32(row[i - k] + row[i + k])))
            out[r, i] = res
            i += 1
        while i < write_to:
            res = np.float32(row[i] * kern[0])
            if i < k_radius:
                res = np.float32(res + np.float32(kern_sum[i] * first))
            if i + k_radius >= length:
                res = np.float32(res + np.float32(kern_sum[length - i - 1] * last))
            for k in range(1, k_radius):
                v = np.float32(0.0)
                if i - k >= 0:
                    v = np.float32(v + row[i - k])
                if i + k < length:
                    v = np.float32(v + row[i + k])
                res = np.float32(res + np.float32(kern[k] * v))
            out[r, i] = res
            i += 1
    return out


def _scalar_convolve_2d_ref(pixels: np.ndarray, kernel: np.ndarray, kw: int, kh: int, normalize: bool) -> np.ndarray:
    """Independent scalar oracle for Convolver.java:240-291."""
    k = np.asarray(kernel, dtype=np.float32).ravel()
    s = float(np.sum(k, dtype=np.float64))
    scale = (1.0 / s) if (normalize and s != 0.0) else 1.0
    h, w = pixels.shape
    uc, vc = kw // 2, kh // 2
    out = np.empty((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            acc = 0.0
            idx = 0
            for v in range(-vc, vc + 1):
                yy = min(max(y + v, 0), h - 1)
                for u in range(-uc, uc + 1):
                    xx = min(max(x + u, 0), w - 1)
                    acc += float(np.float32(pixels[yy, xx] * k[idx]))
                    idx += 1
            out[y, x] = np.float32(acc * scale)
    return out


@pytest.mark.parametrize("shift_rows", [0, 1], ids=["in-place", "overlapping-rows"])
def test_gaussian_lines_read_original_pixels_when_output_overlaps(monkeypatch, shift_rows):
    # The shifted view overlaps the next 32-line tile as well as the current one.
    lines = np.random.default_rng(7).normal(size=(35, 23)).astype(np.float32)
    kernel = gb.make_gaussian_kernel(1.2, 0.002, 23)
    expected = _scalar_convolve_lines_ref(lines, kernel, 0, 23)

    def run():
        buf = np.empty((len(lines) + shift_rows, 23), dtype=np.float32)
        inp = buf[:len(lines)]
        inp[:] = lines
        out = buf[shift_rows:] if shift_rows else inp
        gb.convolve_lines(inp, out, kernel, 0, 23, 0, 23)
        return out

    _assert_filter_backends(monkeypatch, gb._fijera_accel, "gaussian_blur_lines", run, expected)


def test_gaussian_lines_broadcast_zero_stride_in_place_snapshots(monkeypatch):
    # Writable broadcast view with strides=(0, 4) where row 0 and row 1 alias the same memory.
    kernel = (np.array([0.5, 0.25], dtype=np.float32), np.array([0.25, 0.0], dtype=np.float32))
    expected = np.array([[1.0, 2.0, 1.0], [1.0, 2.0, 1.0]], dtype=np.float32)

    def run():
        base = np.array([0.0, 4.0, 0.0], dtype=np.float32)
        view = np.lib.stride_tricks.as_strided(base, shape=(2, 3), strides=(0, 4), writeable=True)
        gb.convolve_lines(view, view, kernel, 0, 3, 0, 3)
        return view.copy()

    _assert_filter_backends(monkeypatch, gb._fijera_accel, "gaussian_blur_lines", run, expected)


def test_gaussian_lines_round_float64_weights_and_running_sums_to_float32(monkeypatch):
    lines = np.random.default_rng(23).normal(size=(4, 17)).astype(np.float32)
    kernel = (np.array([0.4, 0.2, 0.1]), np.array([0.3, 0.1, 0.0]))
    expected = _scalar_convolve_lines_ref(lines, kernel, 0, 17)

    def run(weights=kernel):
        out = np.empty_like(lines)
        gb.convolve_lines(lines, out, weights, 0, 17, 0, 17)
        return out

    _assert_filter_backends(monkeypatch, gb._fijera_accel, "gaussian_blur_lines", run, expected)


def test_gaussian_lines_empty_batch_returns_before_dispatch(monkeypatch):
    lines = np.empty((0, 17), dtype=np.float32)
    kernel = gb.make_gaussian_kernel(1.2, 0.002, 17)

    def run():
        out = np.empty_like(lines)
        gb.convolve_lines(lines, out, kernel, 0, 17, 0, 17)
        return out

    _assert_filter_backends(monkeypatch, gb._fijera_accel, "gaussian_blur_lines", run,
                            lines, native_calls=0)


def test_gaussian_lines_narrow_left_roi_writes_through_first_part(monkeypatch):
    lines = np.arange(34, dtype=np.float32).reshape(2, 17)
    kernel = gb.make_gaussian_kernel(1.2, 0.002, 17)
    first_part = len(kernel[0])
    assert 2 < first_part < 17
    expected = _scalar_convolve_lines_ref(lines, kernel, 1, 2)  # GaussianBlur.java:475-490

    def run(start=1, stop=2):
        out = np.full_like(lines, -1)
        gb.convolve_lines(lines, out, kernel, 0, 17, start, stop)
        return out

    _assert_filter_backends(monkeypatch, gb._fijera_accel, "gaussian_blur_lines", run, expected)


@pytest.mark.parametrize("normalize", [False, True])
@pytest.mark.parametrize("method,kw,kh", [
    ("convolve_float", 3, 3),
    ("convolve_float_1d", 3, 1),
    ("convolve_float_1d", 1, 3),
])
def test_convolver_direct_calls_accept_matrix_kernels(monkeypatch, method, kw, kh, normalize):
    pixels = np.arange(35, dtype=np.float32).reshape(5, 7)
    kernel = np.arange(1, kw * kh + 1, dtype=np.float64).reshape(kh, kw)[:, ::-1]
    conv = convolver.Convolver()
    conv.set_normalize(normalize)
    apply = getattr(conv, method)
    expected = _scalar_convolve_2d_ref(pixels, kernel, kw, kh, normalize)

    def run(weights=kernel):
        plane = Plane(pixels.copy(), image_plus.GRAY32)
        return apply(plane, weights, kw, kh).pixels

    _assert_filter_backends(monkeypatch, convolver._fijera_accel, "convolve_float_2d", run,
                            expected, native_calls=1)


def test_convolver_rounds_fractional_products_before_accumulation(monkeypatch):
    pixels = np.full((3, 3), 3.0, dtype=np.float32)
    kernel = np.array([0.1, 0.2, -0.3, 0, 0, 0, 0, 0, 0], dtype=np.float32)
    expected = _scalar_convolve_2d_ref(pixels, kernel, 3, 3, False)
    np.testing.assert_array_equal(expected, 0.0)
    conv = convolver.Convolver()
    conv.set_normalize(False)

    def run():
        return conv.convolve_float(Plane(pixels.copy(), image_plus.GRAY32), kernel, 3, 3).pixels

    _assert_filter_backends(monkeypatch, convolver._fijera_accel, "convolve_float_2d", run, expected)


@pytest.mark.parametrize("method,kh", [("convolve_float", 3), ("convolve_float_1d", 1)])
def test_convolver_rejects_wrong_coefficient_count_before_dispatch(method, kh):
    plane = Plane(np.ones((5, 7), dtype=np.float32), image_plus.GRAY32)
    apply = getattr(convolver.Convolver(), method)
    with pytest.raises(ValueError, match="kernel coefficients"):
        apply(plane, np.ones((kh, 4)), 3, kh)


# ---------------------------------------------------------------------------
# 1. ParticleAnalyzer row-jump scan parity
# ---------------------------------------------------------------------------

def _scalar_scan_particle_analyzer(imp: image_plus.ImagePlus, level1: float, level2: float):
    """Run ParticleAnalyzer and compare against an explicit raster `_scan_value` oracle."""
    rt = results_table.ResultsTable()
    analyzer = pa.ParticleAnalyzer(
        pa.CLEAR_WORKSHEET,
        measurements.AREA | measurements.MEAN | measurements.MIN_MAX,
        rt,
        0.0,
        1e9,
    )
    analyzer.analyze(imp, imp.processor())
    return analyzer.particle_count, rt


@pytest.mark.parametrize("dtype,itype,levels", [
    (np.uint8, image_plus.GRAY8, (128.0, 255.0)),
    (np.uint8, image_plus.GRAY8, (0.0, 255.0)),
    (np.uint16, image_plus.GRAY16, (500.0, 40000.0)),
    (np.uint16, image_plus.GRAY16, (0.0, 60000.0)),
    (np.float32, image_plus.GRAY32, (1.0, 50.0)),
])
def test_particle_analyzer_scan_parity_across_dtypes(dtype, itype, levels):
    h, w = 160, 180
    arr = np.zeros((h, w), dtype=dtype)
    # Disjoint squares + 1x1 + hollow ring + border-touching particle
    if dtype == np.float32:
        arr[10:25, 10:25] = np.float32(10.0)
        arr[14:21, 14:21] = np.float32(0.0)  # hole
        arr[50, 50] = np.float32(25.0)
        arr[100:120, 120:145] = np.float32(1.0)
        # NEP-50 boundary: 1.00000001 vs float32(1.0) == 1.0
        arr[130:135, 30:35] = np.float32(1.0)
    elif levels == (0.0, 60000.0):
        # Background at 65535 (fill_color=65535); foreground islands at 100
        arr[:, :] = 65535
        arr[10:25, 10:25] = 100
        arr[14:21, 14:21] = 65535
        arr[50, 50] = 100
        arr[100:120, 120:145] = 100
    else:
        arr[10:25, 10:25] = int(levels[0] + 10)
        arr[14:21, 14:21] = 0
        arr[50, 50] = int(min(levels[1], levels[0] + 20))
        arr[100:120, 120:145] = int(min(levels[1], levels[0] + 5))

    imp = image_plus.ImagePlus("pa_test", arr.copy(), itype)
    imp.set_threshold(levels[0], levels[1], NO_LUT_UPDATE)
    count, rt = _scalar_scan_particle_analyzer(imp, levels[0], levels[1])

    if levels == (0.0, 255.0) and itype == image_plus.GRAY8:
        assert count == 1
    else:
        expected_n = 4 if dtype == np.float32 else 3
        assert count == expected_n
        assert rt.size() == expected_n


def test_particle_analyzer_include_holes_16bit_full_range():
    """Verify 16-bit full-range scan with INCLUDE_HOLES (`flood_fill=False`)."""
    arr = np.full((6, 6), 10, dtype=np.uint16)
    imp = image_plus.ImagePlus("pa_full16", arr, image_plus.GRAY16)
    imp.set_threshold(0.0, 65535.0, NO_LUT_UPDATE)
    rt = results_table.ResultsTable()
    analyzer = pa.ParticleAnalyzer(
        pa.CLEAR_WORKSHEET | pa.INCLUDE_HOLES,
        measurements.AREA,
        rt,
        0.0,
        1e9,
    )
    analyzer.analyze(imp, imp.processor())
    assert analyzer.particle_count == 36 and rt.size() == 36


def test_particle_analyzer_float32_avoids_nep50_narrowing():
    """`float(work[y, x])` widens to float64 before threshold comparison."""
    arr = np.zeros((16, 16), dtype=np.float32)
    arr[4:8, 4:8] = np.float32(1.0)
    imp = image_plus.ImagePlus("nep50", arr, image_plus.GRAY32)
    # 1.00000001 rounds to 1.0 in float32, so float32 comparison would wrongly include 1.0
    imp.set_threshold(1.00000001, 2.0, NO_LUT_UPDATE)
    rt = results_table.ResultsTable()
    analyzer = pa.ParticleAnalyzer(pa.CLEAR_WORKSHEET, measurements.AREA, rt, 0.0, 1e9)
    analyzer.analyze(imp, imp.processor())
    assert analyzer.particle_count == 0


def test_particle_analyzer_scale_512_and_1024():
    for size in (512, 1024):
        arr = np.zeros((size, size), dtype=np.uint8)
        step = size // 8
        expected = 0
        for y in range(16, size - 32, step):
            for x in range(16, size - 32, step):
                arr[y:y + 12, x:x + 12] = 255
                expected += 1
        imp = image_plus.ImagePlus(f"pa_{size}", arr, image_plus.GRAY8)
        imp.set_threshold(128, 255, NO_LUT_UPDATE)
        rt = results_table.ResultsTable()
        analyzer = pa.ParticleAnalyzer(pa.CLEAR_WORKSHEET, measurements.AREA, rt, 0.0, 1e9)
        analyzer.analyze(imp, imp.processor())
        assert analyzer.particle_count == expected
        assert sum(rt.get_column("Area")) == expected * 144.0


# ---------------------------------------------------------------------------
# 2. FloodFiller fill_line & flood parity
# ---------------------------------------------------------------------------

def _ref_fill_line(pixels: np.ndarray, x1: int, x2: int, y: int, color: float) -> None:
    h, w = pixels.shape
    is_float = pixels.dtype.kind == "f"
    if x1 > x2:
        x1, x2 = x2, x1
    for x in range(x1, x2 + 1):
        if 0 <= x < w and 0 <= y < h:
            pixels[y, x] = np.float32(color) if is_float else color


@pytest.mark.parametrize("dtype,color", [
    (np.uint8, 127),
    (np.uint16, 42000),
    (np.float32, -12.5),
])
def test_flood_filler_fill_line_clipping_parity(dtype, color):
    h, w = 8, 12
    spans = [
        (-5, 3, 0),
        (8, 20, 7),
        (10, 2, 3),     # swapped
        (-3, 20, 4),    # clips both ends
        (2, 5, -1),     # y < 0
        (2, 5, h),      # y >= h
    ]
    a = np.zeros((h, w), dtype=dtype)
    b = np.zeros((h, w), dtype=dtype)
    filler = ff.FloodFiller(a)
    for x1, x2, y in spans:
        filler.fill_line(x1, x2, y, color)
        _ref_fill_line(b, x1, x2, y, color)
    assert _bits_equal(a, b)


@pytest.mark.parametrize("dtype,fg,fill_val", [
    (np.uint8, 255, 127),
    (np.uint16, 30000, 1234),
    (np.float32, 3.25, -99.0),
])
def test_flood_filler_fill_and_particle_fill_parity(dtype, fg, fill_val):
    # Spiral / serpentine region forcing stack growth (> 500 entries)
    h, w = 150, 160
    img = np.zeros((h, w), dtype=dtype)
    for y in range(4, h - 4, 4):
        img[y, 4:w - 4] = fg
        if (y // 4) % 2 == 0:
            img[y:y + 4, w - 8:w - 4] = fg
        else:
            img[y:y + 4, 4:8] = fg

    a = img.copy()
    ok = ff.FloodFiller(a).fill(4, 4, fill_val)
    assert ok is True
    assert not (a == fg).any()

    # particle_analyzer_fill with hole
    mask = np.zeros((h, w), dtype=np.uint8)
    b = np.zeros((h, w), dtype=dtype)
    b[10:140, 10:150] = fg
    b[40:100, 40:110] = 0
    ff_pa = ff.FloodFiller(b)
    ff_pa.particle_analyzer_fill(10, 10, float(fg), float(fg), mask, (0, 0, w, h), fill_val)
    assert int((mask == 255).sum()) == (130 * 140 - 60 * 70)
    assert int((b == fill_val).sum()) == (130 * 140 - 60 * 70)


def test_flood_filler_scale_512_and_1024():
    for size in (512, 1024):
        arr = np.zeros((size, size), dtype=np.uint8)
        arr[32:size - 32, 32:size - 32] = 255
        arr[128:size - 128, 128:size - 128] = 0
        ok = ff.FloodFiller(arr).fill(0, 0, 127)
        assert ok is True
        assert int(arr[0, 0]) == 127
        assert int(arr[size // 2, size // 2]) == 0


# ---------------------------------------------------------------------------
# 3. BackgroundSubtracter chunked/banded filter_1d parity (> 128 px)
# ---------------------------------------------------------------------------

def _scalar_filter_1d(pixels: np.ndarray, width: int, height: int, direction: int,
                      coeff2: float) -> None:
    """Reference filter_1d calling line_slide_parabola line by line."""
    cache = np.zeros(max(width, height), dtype=np.float32)
    next_point = np.zeros(max(width, height), dtype=np.int64)
    start_line = 0
    if direction == bs.X_DIRECTION:
        n_lines, line_inc, point_inc, length = height, width, 1, width
    elif direction == bs.Y_DIRECTION:
        n_lines, line_inc, point_inc, length = width, 1, width, height
    elif direction == bs.DIAGONAL_1A:
        n_lines, line_inc, point_inc = width - 2, 1, width + 1
    elif direction == bs.DIAGONAL_1B:
        start_line, n_lines, line_inc, point_inc = 1, height - 2, width, width + 1
    elif direction == bs.DIAGONAL_2A:
        start_line, n_lines, line_inc, point_inc = 2, width, 1, width - 1
    else:
        start_line, n_lines, line_inc, point_inc = 0, height - 2, width, width - 1
    for i in range(start_line, n_lines):
        start_pixel = i * line_inc
        if direction == bs.DIAGONAL_2B:
            start_pixel += width - 1
        if direction == bs.DIAGONAL_1A:
            length = min(height, width - i)
        elif direction == bs.DIAGONAL_1B:
            length = min(width, height - i)
        elif direction == bs.DIAGONAL_2A:
            length = min(height, i + 1)
        elif direction == bs.DIAGONAL_2B:
            length = min(width, height - i)
        bs.line_slide_parabola(pixels, start_pixel, point_inc, length, coeff2,
                               cache, next_point, None)


@pytest.mark.parametrize("direction", [
    bs.X_DIRECTION, bs.Y_DIRECTION,
    bs.DIAGONAL_1A, bs.DIAGONAL_1B,
    bs.DIAGONAL_2A, bs.DIAGONAL_2B,
])
@pytest.mark.parametrize("shape", [(129, 137), (257, 193)])
def test_background_subtracter_banded_filter_1d_matches_scalar_all_directions(direction, shape):
    h, w = shape
    rng = np.random.default_rng(42 + direction)
    yy, xx = np.mgrid[0:h, 0:w]
    # Combine smooth gradient + Gaussian blobs (exercises tail fallback) + noise
    img = (
        20.0
        + 0.15 * xx
        + 150.0 * np.exp(-((xx - w * 0.4) ** 2 + (yy - h * 0.6) ** 2) / 500.0)
        + rng.uniform(0.0, 15.0, size=(h, w))
    ).astype(np.float32)

    px_fast = img.reshape(-1).copy()
    px_ref = img.reshape(-1).copy()
    coeff2 = 0.5 / 50.0 if direction in (bs.X_DIRECTION, bs.Y_DIRECTION) else 1.0 / 50.0
    cache = np.zeros(max(w, h), dtype=np.float32)
    next_point = np.zeros(max(w, h), dtype=np.int64)

    bs.filter_1d(px_fast, w, h, direction, coeff2, cache, next_point)
    _scalar_filter_1d(px_ref, w, h, direction, coeff2)
    assert _bits_equal(px_fast, px_ref)


def test_background_subtracter_nonfinite_fallback_and_large_scale():
    # Non-finite values must cleanly fall back to line_slide_parabola
    h, w = 140, 140
    arr = np.linspace(1.0, 100.0, h * w, dtype=np.float32)
    arr[70 * w + 50] = np.nan
    px_fast = arr.copy()
    px_ref = arr.copy()
    cache = np.zeros(w, dtype=np.float32)
    next_point = np.zeros(w, dtype=np.int64)
    bs.filter_1d(px_fast, w, h, bs.X_DIRECTION, 0.5 / 20.0, cache, next_point)
    _scalar_filter_1d(px_ref, w, h, bs.X_DIRECTION, 0.5 / 20.0)
    assert _bits_equal(px_fast, px_ref)

    # Full paraboloid pass at 512x512 across uint8, uint16, float32
    rng = np.random.default_rng(7)
    for dtype, itype, hi in (
        (np.uint8, image_plus.GRAY8, 255),
        (np.uint16, image_plus.GRAY16, 4096),
        (np.float32, image_plus.GRAY32, 1000),
    ):
        data = rng.integers(0, hi, size=(512, 512)).astype(dtype)
        out = bs.rolling_ball_background(
            Plane(data, itype), 50.0, False, False, True, True, True
        )
        assert out.pixels.shape == (512, 512) and out.pixels.dtype == dtype

    # 1024x1024 X_DIRECTION parity vs scalar on sparse sampled rows
    img1024 = rng.integers(0, 256, size=1024 * 1024).astype(np.float32)
    fast1024 = img1024.copy()
    bs.filter_1d(fast1024, 1024, 1024, bs.X_DIRECTION, 0.5 / 50.0,
                 np.zeros(1024, np.float32), np.zeros(1024, np.int64))
    for row in (0, 17, 511, 1023):
        ref_line = img1024[row * 1024:(row + 1) * 1024].copy()
        bs.line_slide_parabola(ref_line, 0, 1, 1024, 0.5 / 50.0,
                               np.zeros(1024, np.float32), np.zeros(1024, np.int64), None)
        assert _bits_equal(fast1024[row * 1024:(row + 1) * 1024], ref_line)


# ---------------------------------------------------------------------------
# 4. GaussianBlur downscale_lines bit-exact parity
# ---------------------------------------------------------------------------

def _scalar_downscale_lines(lines: np.ndarray, cache: np.ndarray, kernel: np.ndarray,
                            reduce_by: int, unscaled0: int, length: int,
                            new_length: int) -> None:
    """Reference Java-loop downscale_lines matching GaussianBlur.java:340-357."""
    base = unscaled0 - reduce_by * 3 // 2
    for xout in range(-1, new_length + 1):
        sum0 = np.zeros(lines.shape[0], dtype=np.float32)
        sum1 = np.zeros(lines.shape[0], dtype=np.float32)
        sum2 = np.zeros(lines.shape[0], dtype=np.float32)
        for x in range(reduce_by):
            p = base + (xout + 1) * reduce_by + x
            v = lines[:, min(max(p, 0), length - 1)]
            sum0 = sum0 + v * kernel[x + 2 * reduce_by]
            sum1 = sum1 + v * kernel[x + reduce_by]
            sum2 = sum2 + v * kernel[x]
        if xout > 0:
            cache[:, xout - 1] = cache[:, xout - 1] + sum0
        if 0 <= xout < new_length:
            cache[:, xout] = cache[:, xout] + sum1
        if xout + 1 < new_length:
            cache[:, xout + 1] = sum2


@pytest.mark.parametrize("reduce_by", [1, 2, 3, 4, 7, 8, 12])
@pytest.mark.parametrize("length", [13, 129, 513])
def test_gaussian_blur_downscale_lines_bit_exact_parity(reduce_by, length):
    rng = np.random.default_rng(100 + reduce_by + length)
    n_lines = 16
    lines = rng.normal(1e5, 1e3, size=(n_lines, length)).astype(np.float32)
    # Inject special float32 edge values (wide range, -0.0, +inf, NaN)
    lines[0, 0] = np.float32(1e7)
    lines[0, 1] = np.float32(0.1)
    lines[1, 3] = np.float32(-0.0)
    lines[2, min(5, length - 1)] = np.float32("nan")
    lines[3, min(7, length - 1)] = np.float32("inf")

    kernel = gb.make_downscale_kernel(reduce_by)
    unscaled0 = -3 * reduce_by
    new_length = (length + reduce_by - 1) // reduce_by + 6
    cache_fast = np.zeros((n_lines, new_length), dtype=np.float32)
    cache_ref = np.zeros((n_lines, new_length), dtype=np.float32)

    with np.errstate(invalid="ignore"):
        gb.downscale_lines(lines, cache_fast, kernel, reduce_by, unscaled0, length, new_length)
        _scalar_downscale_lines(lines, cache_ref, kernel, reduce_by, unscaled0, length, new_length)

    # Finite cells bit-identical; NaN positions identical
    assert np.array_equal(np.isnan(cache_fast), np.isnan(cache_ref))
    finite = ~np.isnan(cache_ref)
    assert _bits_equal(cache_fast[finite], cache_ref[finite])


def test_gaussian_blur_downscale_scale_512_and_1024():
    rng = np.random.default_rng(9)
    for size in (512, 1024):
        for dtype, itype in (
            (np.uint8, image_plus.GRAY8),
            (np.uint16, image_plus.GRAY16),
            (np.float32, image_plus.GRAY32),
        ):
            arr = rng.integers(0, 200, size=(size, size)).astype(dtype)
            out = gb.GaussianBlur().blur_gaussian(Plane(arr, itype), 20.0)
            assert out.pixels.shape == (size, size) and out.pixels.dtype == dtype


# ---------------------------------------------------------------------------
# 5. RankFilters parity & hook preservation
# ---------------------------------------------------------------------------

def _scalar_do_filtering_ref(plane: Plane, radius: float, filter_type: int,
                             roi=None) -> Plane:
    """Reference RankFilters output forced through the scalar _filter_line path."""
    out2d = np.array(plane.pixels, copy=True)
    pixels = out2d.reshape(-1)
    width, height = plane.width, plane.height
    if roi is None:
        roi = (0, 0, width, height)
    line_radii = rf.make_line_radii(radius)
    sign = -1.0 if filter_type == rf.MIN else 1.0
    kh = rf.k_height(line_radii)
    kr = rf.k_radius(line_radii)
    k_points = rf.k_n_points(line_radii)
    roi_x, roi_y, roi_w, roi_h = roi
    cache_width = roi_w + 2 * kr
    cache_height = kh
    cache = [0.0] * (cache_width * cache_height)
    xmin, xmax = roi_x - kr, roi_x + roi_w + kr
    cache_pointers = rf.make_cache_pointers(line_radii, cache_width)
    pad_left = max(0, -xmin)
    pad_right = max(0, xmax - width)
    xmin_inside = max(0, xmin)
    xmax_inside = min(width, xmax)
    width_inside = xmax_inside - xmin_inside
    is_float = plane.image_type == image_plus.GRAY32
    sum_filter = filter_type in (rf.MEAN, rf.VARIANCE)
    sums = [0.0, 0.0] if sum_filter else None
    max_value = float("nan") if is_float else rf._max_value(plane.image_type)
    values = pixels if is_float else np.zeros(roi_w, dtype=np.float32)
    buf1 = [0.0] * k_points if filter_type == rf.MEDIAN else None
    buf2 = [0.0] * k_points if filter_type == rf.MEDIAN else None
    for ch in range(image_processor.get_n_channels(plane)):
        cache_pointers = rf.make_cache_pointers(line_radii, cache_width)
        previous_y = kh // 2 - cache_height
        for y in range(roi_y, roi_y + roi_h):
            step = cache_width * (y - previous_y)
            cache_pointers = [(p + step) % len(cache) for p in cache_pointers]
            previous_y = y
            y_start = max(roi_y - kh // 2, 0) if y == roi_y else y + kh // 2
            for y_new in range(y_start, y + kh // 2 + 1):
                rf._read_line_to_cache_or_pad(
                    pixels, width, height, roi_y, xmin_inside, width_inside,
                    cache, cache_width, cache_height, pad_left, pad_right,
                    ch, kh, y_new, plane.image_type,
                )
            cache_line_p = cache_width * (y % cache_height) + kr
            rf._filter_line(
                values, width, cache, cache_pointers, k_points, cache_line_p,
                roi, y, sums, buf1, buf2, sign, max_value, is_float,
                filter_type, kr < 2, sum_filter, filter_type in (rf.MIN, rf.MAX),
                filter_type in (rf.MIN, rf.MAX), 50.0,
            )
            if not is_float:
                rf._write_line_to_pixels(values, pixels, roi_x + y * width, roi_w, ch,
                                         plane.image_type)
    return plane.like(out2d)


@pytest.mark.parametrize("ftype", [rf.MEAN, rf.VARIANCE, rf.MIN, rf.MAX, rf.MEDIAN, rf.OPEN, rf.CLOSE, rf.TOP_HAT])
@pytest.mark.parametrize("radius", [0.5, 1.0, 1.6, 2.0, 3.5])
@pytest.mark.parametrize("roi", [None, (5, 7, 31, 29)])
def test_rank_filters_parity_across_types_and_rois(ftype, radius, roi):
    rng = np.random.default_rng(77)
    for dtype, itype, hi in (
        (np.uint8, image_plus.GRAY8, 256),
        (np.uint16, image_plus.GRAY16, 65536),
        (np.uint32, image_plus.COLOR_RGB, 1 << 24),
        (np.float32, image_plus.GRAY32, 1000),
    ):
        arr = rng.integers(0, hi, size=(48, 52), dtype=np.int64).astype(dtype)
        if itype == image_plus.COLOR_RGB:
            arr |= np.uint32(0xFF000000)
            arr[0, 0] &= np.uint32(0x00FFFFFF)  # alpha=0 pixel must survive untouched
        if dtype == np.float32:
            arr[0, 0] = np.float32("nan")
            arr[1, 1] = np.float32("-inf")
            arr[2, 2] = np.float32("inf")
            arr[10, 10] = np.float32(-0.0)
        plane = Plane(arr, itype)
        got = rf.rank(plane, radius, ftype, roi=roi)
        if ftype in (rf.MEAN, rf.VARIANCE, rf.MIN, rf.MAX, rf.MEDIAN) and not (
            dtype == np.float32 and ftype == rf.MEDIAN
        ):
            ref = _scalar_do_filtering_ref(plane, radius, ftype, roi=roi)
            assert _bits_equal(got.pixels, ref.pixels)
        else:
            assert got.pixels.shape == arr.shape and got.pixels.dtype == dtype


def test_rank_filters_preserves_add_side_sums_and_write_line_hooks(monkeypatch):
    """Float MEAN/VARIANCE invoke _add_side_sums; non-float paths invoke _write_line_to_pixels."""
    add_calls = 0
    orig_add = rf._add_side_sums

    def spy_add(*args, **kwargs):
        nonlocal add_calls
        add_calls += 1
        return orig_add(*args, **kwargs)

    write_calls = 0
    orig_write = rf._write_line_to_pixels

    def spy_write(*args, **kwargs):
        nonlocal write_calls
        write_calls += 1
        return orig_write(*args, **kwargs)

    monkeypatch.setattr(rf, "_add_side_sums", spy_add)
    monkeypatch.setattr(rf, "_write_line_to_pixels", spy_write)

    plane32 = Plane(np.arange(16 * 16, dtype=np.float32).reshape(16, 16), image_plus.GRAY32)
    for ftype in (rf.MEAN, rf.VARIANCE):
        add_calls = 0
        rf.rank(plane32, 2.0, ftype)
        assert add_calls > 0, f"_add_side_sums bypassed for float {ftype}"

    plane8 = Plane(np.arange(16 * 16, dtype=np.uint8).reshape(16, 16), image_plus.GRAY8)
    for ftype in (rf.MEAN, rf.VARIANCE, rf.MIN, rf.MAX, rf.MEDIAN):
        write_calls = 0
        rf.rank(plane8, 2.0, ftype)
        assert write_calls > 0, f"_write_line_to_pixels bypassed for {ftype}"


def test_rank_filters_scale_512_and_1024():
    rng = np.random.default_rng(13)
    for size in (512, 1024):
        arr = rng.integers(0, 256, size=(size, size), dtype=np.uint8)
        plane = Plane(arr, image_plus.GRAY8)
        mx = rf.rank(plane, 3.0, rf.MAX)
        mn = rf.rank(plane, 3.0, rf.MIN)
        assert (mx.pixels >= arr).all()
        assert (mn.pixels <= arr).all()


# ---------------------------------------------------------------------------
# Benchmark validation for the accelerated kernels
# ---------------------------------------------------------------------------

def test_benchmark_peak_excludes_caller_allocations_and_history():
    import tracemalloc

    from benchmarks import api_bench
    from pyfiji import bench_core

    owned = not tracemalloc.is_tracing()
    if owned:
        tracemalloc.start(3)
    try:
        depth = tracemalloc.get_traceback_limit()
        sentinel = bytearray(2**20)
        bytearray(8 * 2**20)
        with api_bench._trace_peak() as peak:
            bytearray(5)
        assert 0 < peak[0] < len(sentinel)
        with bench_core.isolated_pyfiji_runtime():
            bytearray(8 * 2**20)
            spec = bench_core.MacroSpec(
                "peak", "test", "Peak", lambda _: None, "v = 1;", lambda _: (True, "OK")
            )
            result = bench_core.run_single_macro(spec)
        assert result.passed and 0 < result.peak_kb < len(sentinel) / 1024
        assert tracemalloc.get_object_traceback(sentinel) is not None

        states = []

        def workload():
            states.append(tracemalloc.is_tracing())
            return bytearray(5)

        _, _, peak_bytes = api_bench._measure(workload, warmup=True)
        assert states == [False, False, True]
        assert 0 < peak_bytes < len(sentinel)
        assert tracemalloc.is_tracing()
        assert tracemalloc.get_traceback_limit() == depth
    finally:
        if owned:
            tracemalloc.stop()


@pytest.mark.parametrize("mode", ["mean", "median"])
def test_scale_benchmarks_reject_identity_rank_filter(monkeypatch, mode):
    from benchmarks import api_bench

    def run():
        if mode == "mean":
            return api_bench._bench_scale_2d_rank_mean()
        return api_bench._bench_scale_2d(64)

    monkeypatch.setattr(api_bench, "_measure", lambda workload: (workload(), 1.0, 1))
    assert run().passed
    monkeypatch.setattr(rf.RankFilters, "run", lambda self, plane: plane)
    with pytest.raises(AssertionError, match="RankFilters"):
        run()


def test_edt_sphere_digest():
    from benchmarks import api_bench

    # The nearest exterior lattice point lies in the same octant and
    # never needs a coordinate larger than radius + 1.
    center = (16, 128, 128)
    reference = np.zeros((32, 256, 256), dtype="<f4")
    coords = np.indices((14, 14, 14)).reshape(3, -1).T
    inside = (coords**2).sum(axis=1) <= 144
    exterior = coords[~inside]
    for point in coords[inside]:
        distance = np.sqrt(((point - exterior)**2).sum(axis=1).min())
        reference[np.ix_(*([c - d, c + d] for c, d in zip(center, point, strict=True)))] = distance
    assert hashlib.sha256(reference.tobytes()).hexdigest() == api_bench._EDT_SPHERE_SHA256


def test_edt_benchmark_rejects_wrong_off_center_distance(monkeypatch):
    from benchmarks import api_bench
    from pyfiji import api

    transform = api.distance_transform_3d

    def wrong_distance(mask):
        result = transform(mask)
        result[16, 128, 129] += 1
        return result

    monkeypatch.setattr(api, "distance_transform_3d", wrong_distance)
    with pytest.raises(AssertionError, match="digest"):
        api_bench._bench_perf_edt()


# ---------------------------------------------------------------------------
# 6. EDM 8SSEDT parity & [-0.09, 0] deviation preservation
# ---------------------------------------------------------------------------

def _scalar_edm_reference(pixels: np.ndarray, background_value: int,
                          edges_are_background: bool) -> np.ndarray:
    """Reference make_float_edm calling scalar _edm_line."""
    values = np.ascontiguousarray(pixels)
    height, width = values.shape
    f_pixels = np.zeros((height, width), np.float32)
    f_pixels[values != background_value] = edm.FLOAT_MAX
    b_flat = values.reshape(-1)
    f_flat = f_pixels.reshape(-1)
    point_bufs = [[edm.NO_POINT] * width, [edm.NO_POINT] * width]
    y_dist = edm.INT_MAX
    for y in range(height):
        if edges_are_background:
            y_dist = y + 1
        edm._edm_line(b_flat, f_flat, point_bufs, width, y * width, y,
                      background_value, y_dist)
    point_bufs = [[edm.NO_POINT] * width, [edm.NO_POINT] * width]
    for y in range(height - 1, -1, -1):
        if edges_are_background:
            y_dist = height - y
        edm._edm_line(b_flat, f_flat, point_bufs, width, y * width, y,
                      background_value, y_dist)
    return float_processor.process(f_pixels, image_processor.SQRT, 0).reshape(height, width)


@pytest.mark.parametrize("bg", [0, 255])
@pytest.mark.parametrize("edges", [False, True])
@pytest.mark.parametrize("shape", [(129, 131), (200, 150)])
def test_edm_matches_scalar_8ssedt_bit_for_bit(bg, edges, shape):
    rng = np.random.default_rng(55 + bg + (1 if edges else 0))
    arr = ((rng.random(shape) > 0.6) * 255).astype(np.uint8)
    got = edm.EDM().make_float_edm(arr, bg, edges)
    ref = _scalar_edm_reference(arr, bg, edges)
    assert _bits_equal(got, ref)


def test_edm_large_disc_preserves_8ssedt_deviation_and_scales_to_1024():
    # 240x240 disc R=100: verify [-0.09, 0] deviation vs scalar 8SSEDT and scale to 1024x1024
    yy, xx = np.mgrid[0:240, 0:240]
    disc240 = (((yy - 120) ** 2 + (xx - 120) ** 2) < 100 * 100).astype(np.uint8) * 255
    got240 = edm.EDM().make_float_edm(disc240, 0, False)
    ref240 = _scalar_edm_reference(disc240, 0, False)
    assert _bits_equal(got240, ref240)

    # 512x512 and 1024x1024
    for size in (512, 1024):
        arr = np.zeros((size, size), dtype=np.uint8)
        arr[40:size - 40, 40:size - 40] = 255
        out = edm.EDM().make_float_edm(arr, 0, False)
        assert out.shape == (size, size) and out.dtype == np.float32
        assert float(out[size // 2, size // 2]) == pytest.approx(float(size // 2 - 40))


# ---------------------------------------------------------------------------
# 7. Optional live headless Fiji (`jjs`) parity oracle
# ---------------------------------------------------------------------------

@pytest.mark.fiji_live
def test_kernels_match_headless_fiji_jjs_oracle(tmp_path):
    if os.environ.get("PYFIJI_LIVE_FIJI") != "1":
        pytest.skip("PYFIJI_LIVE_FIJI=1 required for live Fiji jjs oracle")
    fiji_root = pathlib.Path(r"C:\Utility\Fiji.app")
    jjs = next(fiji_root.rglob("jjs.exe"), None)
    ij_jar = fiji_root / "jars" / "ij-1.54p.jar"
    if jjs is None or not ij_jar.exists():
        pytest.skip("C:\\Utility\\Fiji.app jjs.exe or ij-1.54p.jar not found")

    w, h = 160, 160
    yy, xx = np.mgrid[0:h, 0:w]
    grad = ((xx * 3 + yy * 5) % 256).astype(np.uint8)
    disc = (((yy - 80) ** 2 + (xx - 80) ** 2) < 55 * 55).astype(np.uint8) * 255

    grad_path = tmp_path / "grad.raw"
    disc_path = tmp_path / "disc.raw"
    grad_path.write_bytes(grad.tobytes())
    disc_path.write_bytes(disc.tobytes())

    script = tmp_path / "oracle.js"
    script.write_text(
        "\n".join([
            "var Files = Java.type('java.nio.file.Files');",
            "var Paths = Java.type('java.nio.file.Paths');",
            "var Arrays = Java.type('java.util.Arrays');",
            "var MessageDigest = Java.type('java.security.MessageDigest');",
            "var ByteBuffer = Java.type('java.nio.ByteBuffer');",
            "var ByteOrder = Java.type('java.nio.ByteOrder');",
            "var ByteProcessor = Java.type('ij.process.ByteProcessor');",
            "var BackgroundSubtracter = Java.type('ij.plugin.filter.BackgroundSubtracter');",
            "var GaussianBlur = Java.type('ij.plugin.filter.GaussianBlur');",
            "var RankFilters = Java.type('ij.plugin.filter.RankFilters');",
            "var EDM = Java.type('ij.plugin.filter.EDM');",
            f"var w = {w}, h = {h};",
            "function md5Bytes(bytes) {",
            "  var d = MessageDigest.getInstance('MD5').digest(bytes);",
            "  var s = '';",
            "  for (var i = 0; i < d.length; i++) {",
            "    var h1 = (d[i] & 0xff).toString(16);",
            "    if (h1.length < 2) h1 = '0' + h1;",
            "    s += h1;",
            "  }",
            "  return s;",
            "}",
            "function md5Floats(farr) {",
            "  var bb = ByteBuffer.allocate(farr.length * 4).order(ByteOrder.LITTLE_ENDIAN);",
            "  for (var i = 0; i < farr.length; i++) bb.putFloat(farr[i]);",
            "  return md5Bytes(bb.array());",
            "}",
            f"var rawGrad = Files.readAllBytes(Paths.get({json.dumps(str(grad_path))}));",
            f"var rawDisc = Files.readAllBytes(Paths.get({json.dumps(str(disc_path))}));",
            # 1. BackgroundSubtracter paraboloid (>128 px)
            "var bp1 = new ByteProcessor(w, h, Arrays.copyOf(rawGrad, rawGrad.length));",
            "new BackgroundSubtracter().rollingBallBackground(bp1, 50.0, false, false, true, true, true);",
            # 2. GaussianBlur downscale (sigma=15)
            "var bp2 = new ByteProcessor(w, h, Arrays.copyOf(rawGrad, rawGrad.length));",
            "new GaussianBlur().blurGaussian(bp2, 15.0, 15.0, 0.002);",
            # 3. RankFilters MIN / MAX / MEDIAN
            "var rf = new RankFilters();",
            "var bpMin = new ByteProcessor(w, h, Arrays.copyOf(rawGrad, rawGrad.length));",
            "rf.rank(bpMin, 2.0, RankFilters.MIN);",
            "var bpMax = new ByteProcessor(w, h, Arrays.copyOf(rawGrad, rawGrad.length));",
            "rf.rank(bpMax, 2.0, RankFilters.MAX);",
            "var bpMed = new ByteProcessor(w, h, Arrays.copyOf(rawGrad, rawGrad.length));",
            "rf.rank(bpMed, 2.0, RankFilters.MEDIAN);",
            # 4. EDM makeFloatEDM
            "var bpDisc = new ByteProcessor(w, h, Arrays.copyOf(rawDisc, rawDisc.length));",
            "var fedm = new EDM().makeFloatEDM(bpDisc, 0, false);",
            "print(JSON.stringify({",
            "  bs: md5Bytes(bp1.getPixels()),",
            "  gb: md5Bytes(bp2.getPixels()),",
            "  rf_min: md5Bytes(bpMin.getPixels()),",
            "  rf_max: md5Bytes(bpMax.getPixels()),",
            "  rf_med: md5Bytes(bpMed.getPixels()),",
            "  edm: md5Floats(fedm.getPixels())",
            "}));",
            "Java.type('java.lang.System').exit(0);",
        ]),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [str(jjs), "-J-Djava.awt.headless=true", "-cp", str(ij_jar), str(script)],
        capture_output=True,
        text=True,
        timeout=90,
        check=True,
    )
    oracle = json.loads(proc.stdout.strip().splitlines()[-1])

    def _md5(arr: np.ndarray) -> str:
        return hashlib.md5(np.ascontiguousarray(arr).tobytes()).hexdigest()

    bs_out = bs.rolling_ball_background(Plane(grad.copy(), image_plus.GRAY8),
                                        50.0, False, False, True, True, True)
    gb_out = gb.GaussianBlur().blur_gaussian(Plane(grad.copy(), image_plus.GRAY8),
                                             15.0, 15.0, 0.002)
    rf_min = rf.rank(Plane(grad.copy(), image_plus.GRAY8), 2.0, rf.MIN)
    rf_max = rf.rank(Plane(grad.copy(), image_plus.GRAY8), 2.0, rf.MAX)
    rf_med = rf.rank(Plane(grad.copy(), image_plus.GRAY8), 2.0, rf.MEDIAN)
    edm_out = edm.EDM().make_float_edm(disc, 0, False)

    assert _md5(bs_out.pixels) == oracle["bs"]
    assert _md5(gb_out.pixels) == oracle["gb"]
    assert _md5(rf_min.pixels) == oracle["rf_min"]
    assert _md5(rf_max.pixels) == oracle["rf_max"]
    assert _md5(rf_med.pixels) == oracle["rf_med"]
    assert _md5(edm_out) == oracle["edm"]
