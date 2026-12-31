"""Differential parity and fallback tests for the optional `fijera-accel` C11 package.

Every wired Layer-A kernel is compared bit-for-bit (`0` ULP / identical raw bytes)
between the native C11 implementation (`fijera_accel`) and the pure-Python IJ1 1.54p
reference path (`FIJERA_NO_ACCEL=1`) across standard inputs and adversarial edge cases
(odd/narrow/1x1 shapes, ROI bounds, NaN/Inf/custom NaN payloads, degenerate display
ranges, all dtypes, and error paths).

When `fijera_accel` is not installed, native-parity tests skip cleanly while fallback
and `FIJERA_NO_ACCEL=1` tests still execute so bare CI stays 100% green.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from pyfiji.ij1 import (
    background_subtracter,
    binary_processor,
    calibration,
    composite_image,
    convolver,
    curve_fitter,
    edm,
    fht,
    flood_filler,
    gaussian_blur,
    image_processor,
    image_statistics,
    jpeg_image_writer,
    maximum_finder,
    rank_filters,
)
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.image_processor import Plane

try:
    import fijera_accel
except ImportError:
    fijera_accel = None

requires_accel = pytest.mark.skipif(
    fijera_accel is None, reason="optional fijera-accel C11 extension not installed"
)
requires_accel_v2 = pytest.mark.skipif(
    fijera_accel is None or fijera_accel.__version__ == "0.1.0",
    reason="requires fijera-accel 0.2.0 or later",
)

ALL_WIRED_MODULES = (
    background_subtracter,
    binary_processor,
    composite_image,
    convolver,
    edm,
    fht,
    flood_filler,
    gaussian_blur,
    image_processor,
    image_statistics,
    jpeg_image_writer,
    maximum_finder,
    rank_filters,
)

COORDINATE_OUTPUTS = (maximum_finder.POINT_SELECTION, maximum_finder.LIST, maximum_finder.COUNT)


def _run_pair(monkeypatch: pytest.MonkeyPatch, fn):
    """Run `fn()` with `fijera_accel` enabled and with `FIJERA_NO_ACCEL=1`."""
    monkeypatch.delenv("FIJERA_NO_ACCEL", raising=False)
    res_c = fn()
    monkeypatch.setenv("FIJERA_NO_ACCEL", "1")
    res_py = fn()
    monkeypatch.delenv("FIJERA_NO_ACCEL", raising=False)
    return res_c, res_py


def _assert_bit_identical(actual: np.ndarray, expected: np.ndarray, label: str = "") -> None:
    """Assert exact shape, dtype, and raw byte equality (catches NaN payloads and -0.0)."""
    assert actual.shape == expected.shape, f"{label}: shape {actual.shape} != {expected.shape}"
    assert actual.dtype == expected.dtype, f"{label}: dtype {actual.dtype} != {expected.dtype}"
    a_c = np.ascontiguousarray(actual)
    e_c = np.ascontiguousarray(expected)
    if a_c.tobytes() != e_c.tobytes():
        max_diff = 0.0
        if a_c.size:
            with np.errstate(invalid="ignore"):
                diffs = np.abs(a_c.astype(np.float64) - e_c.astype(np.float64))
                finite = diffs[np.isfinite(diffs)]
                max_diff = float(finite.max()) if finite.size else 0.0
        raise AssertionError(f"{label}: raw bit mismatch (max abs diff={max_diff})")


def _float_from_bits(bits: int) -> np.float32:
    return np.frombuffer(np.uint32(bits).tobytes(), dtype=np.float32)[0]


@requires_accel_v2
def test_native_api_contract():
    from fijera_accel import _kernels

    assert fijera_accel.__version__ == "0.2.0"
    assert {"API_VERSION", "CAPABILITIES"} <= set(fijera_accel.__all__)
    assert fijera_accel.API_VERSION == _kernels.API_VERSION == 2
    assert fijera_accel.CAPABILITIES == _kernels.CAPABILITIES == (
        "bicubic_nan_tie", "checked_bounds", "outliers_f32",
    )


@requires_accel
def test_native_export_dispatch(monkeypatch: pytest.MonkeyPatch):
    """Exercise each export through its IJ1 caller, independently of direct C tests."""
    for module in ALL_WIRED_MODULES:
        assert module._fijera_accel is fijera_accel
    spies = {}
    for name in fijera_accel.__all__:
        if not callable(getattr(fijera_accel, name)):
            continue
        spies[name] = Mock(wraps=getattr(fijera_accel, name), name=name)
        monkeypatch.setattr(fijera_accel, name, spies[name])
    assert len(spies) == 22

    def _run():
        for spy in spies.values():
            spy.reset_mock()
        u8 = np.arange(256, dtype=np.uint8).reshape(16, 16)
        u16 = u8.astype(np.uint16) * 257
        for image_type, pixels in ((GRAY8, u8), (GRAY16, u16)):
            stack = ImagePlus("stack", [pixels, pixels.T.copy()], image_type=image_type)
            image_statistics.stack_statistics(stack)
            stack.set_dimensions(2, 1, 1)
            comp = composite_image.new_composite(stack, mode=composite_image.COMPOSITE)
            composite_image.update_image(comp)

        jpeg_image_writer.write(
            jpeg_image_writer.BufferedImage(jpeg_image_writer.TYPE_BYTE_GRAY, u8), 85
        )
        block = np.pad(np.full((70, 70), 255, dtype=np.uint8), 1)
        binary_processor.thin(block, 0, binary_processor.TABLE, 255)
        binary_processor.skeletonize(block, 255)
        edm.EDM().make_float_edm(block, 0, False)
        flood_filler.FloodFiller(block.copy()).fill(1, 1, 0)
        flood_filler.FloodFiller(block.copy()).fill8(1, 1, 0)
        flood_filler.FloodFiller(block.copy()).particle_analyzer_fill(
            1, 1, 255, 255, np.zeros_like(block), (0, 0, 72, 72), 0
        )

        mf = maximum_finder.MaximumFinder()
        mf.find_maxima(
            u8, 1.0, False, maximum_finder.NO_THRESHOLD, maximum_finder.SEGMENTED, False, False
        )
        # Native watershed handles levels internally. Exercise the separate entry point
        # with a north neighbour at (1, 0) and an unconnected candidate at (3, 3).
        mf.make_direction_offsets(4, 4)
        pixels = bytearray(16)
        pixels[1] = 255
        coords = np.array([5, 15], dtype=np.int32)
        changed = np.zeros(2, dtype=np.int32)
        fate = np.asarray(mf._make_fate_table(), dtype=np.uint8)
        assert mf._process_level(4, pixels, fate, 0, 2, coords, changed) == 1
        assert pixels[5] == 255 and pixels[15] == 0
        assert changed[0] == 5 and coords[0] == 15

        plane = Plane(u8.astype(np.float32), GRAY32)
        convolver.Convolver().convolve_float(plane, np.ones(9, np.float32), 3, 3)
        rank_filters.rank(plane, 2.5, rank_filters.MEAN)
        background_subtracter.rolling_ball_background(plane, 5.0, False, False, True, False, True)
        image_processor.rotate(plane, 17.5, method=image_processor.BICUBIC)
        gaussian_blur.GaussianBlur().blur_gaussian(plane, 2.0)
        fht.FHT(plane).transform()
        if os.environ.get("FIJERA_NO_ACCEL") != "1":
            calls = spies["stats_histogram_ordered"].call_args_list
            assert [call.args[0].size for call in calls] == [256, 65536]
        return {name for name, spy in spies.items() if spy.called}

    enabled, disabled = _run_pair(monkeypatch, _run)
    expected = set(spies)
    if getattr(fijera_accel, "API_VERSION", 1) < 2:
        expected.discard("bicubic_resample")
    assert enabled == expected
    assert disabled == set()


_NAN_PAIRS = [(0x7FC01234, 0x7FC05678), (0x7FC05678, 0x7FC01234)]


@requires_accel
@pytest.mark.parametrize("bits", [None, *_NAN_PAIRS])
def test_float32_dispatch_and_nan_payloads(monkeypatch: pytest.MonkeyPatch, bits):
    pixels = np.arange(64, dtype=np.float32).reshape(8, 8)
    if bits is not None:
        pixels.view(np.uint32)[2, 2:4] = bits

    def check(name, operation):
        spy = Mock(wraps=getattr(fijera_accel, name))
        with monkeypatch.context() as patch:
            patch.setattr(fijera_accel, name, spy)

            def run():
                spy.reset_mock()
                result = operation(Plane(pixels.copy(), GRAY32))
                return result, spy.called

            (enabled, called_on), (disabled, called_off) = _run_pair(patch, run)
        assert called_on == (bits is None), name
        assert not called_off, name
        assert np.isnan(enabled).any() == (bits is not None), name
        _assert_bit_identical(enabled, disabled, name)

    conv = convolver.Convolver()
    check("convolve_float_2d", lambda p: conv.convolve_float(p, np.ones(9, np.float32), 3, 3).pixels)
    check("convolve_float_2d", lambda p: conv.convolve_float_1d(p, np.ones(3, np.float32), 3, 1).pixels)
    check("gaussian_blur_lines", lambda p: gaussian_blur.GaussianBlur().blur_gaussian(p, 1.0).pixels)
    for mode in (rank_filters.MEAN, rank_filters.VARIANCE):
        check("rank_filter_2d", lambda p, m=mode: rank_filters.rank(p, 1.0, m).pixels)

    def transform(plane):
        ft = fht.FHT(plane)
        ft.transform()
        return ft.pixels

    check("fht_dfht3_rows", transform)


@requires_accel
@pytest.mark.parametrize("bits", _NAN_PAIRS)
def test_dual_nan_filter_weights(monkeypatch: pytest.MonkeyPatch, bits):
    for name in ("convolve_float_2d", "gaussian_blur_lines", "fht_dfht3_rows"):
        monkeypatch.setattr(fijera_accel, name, Mock(side_effect=AssertionError(name)))
    pixels = np.arange(64, dtype=np.float32).reshape(8, 8)
    plane = Plane(pixels, GRAY32)
    conv = convolver.Convolver()
    conv.set_normalize(False)
    for method, kh in ((conv.convolve_float, 3), (conv.convolve_float_1d, 1)):
        weights = np.ones(3 * kh, dtype=np.float32)
        weights.view(np.uint32)[:2] = bits
        native, fallback = _run_pair(
            monkeypatch, lambda f=method, k=weights, h=kh: f(plane, k, 3, h).pixels,
        )
        assert np.isnan(native).all()
        _assert_bit_identical(native, fallback)

    for index in (0, 1):
        kernel = gaussian_blur.make_gaussian_kernel(1.0, 0.002, 8)
        kernel[index].view(np.uint32)[:2] = bits

        def blur(k=kernel):
            out = pixels.copy()
            gaussian_blur.convolve_lines(out, out, k, 0, 8, 0, 8)
            return out

        native, fallback = _run_pair(monkeypatch, blur)
        assert np.isnan(native).any()
        _assert_bit_identical(native, fallback)

    ft = fht.FHT(plane)
    ft.initialize_tables(8)
    ft.C[1], ft.S[1] = np.array(bits, np.uint32).view(np.float32)

    def transform_rows():
        rows = pixels.copy()
        ft._dfht3_rows(rows, False, 8)
        return rows

    native, fallback = _run_pair(monkeypatch, transform_rows)
    assert np.isnan(native).any()
    _assert_bit_identical(native, fallback)


# ---------------------------------------------------------------------------
# 1. JPEG scan encoder (`jpeg_encode_scan`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize(
    ("shape", "bi_type", "quality", "subsampling"),
    [
        ((1, 1), jpeg_image_writer.TYPE_INT_RGB, 75, "420"),
        ((7, 9), jpeg_image_writer.TYPE_INT_RGB, 85, "420"),
        ((9, 17), jpeg_image_writer.TYPE_INT_RGB, 100, "420"),
        ((17, 15), jpeg_image_writer.TYPE_INT_RGB, 95, "444"),
        ((25, 23), jpeg_image_writer.TYPE_INT_RGB, 0, "420"),
        ((32, 32), jpeg_image_writer.TYPE_INT_RGB, 1, "420"),
        ((33, 41), jpeg_image_writer.TYPE_INT_RGB, 50, "444"),
        ((1, 1), jpeg_image_writer.TYPE_BYTE_GRAY, 75, "420"),
        ((13, 19), jpeg_image_writer.TYPE_BYTE_GRAY, 10, "420"),
        ((24, 29), jpeg_image_writer.TYPE_BYTE_GRAY, 100, "420"),
    ],
)
def test_jpeg_encode_scan_byte_identical(
    monkeypatch: pytest.MonkeyPatch, shape, bi_type, quality, subsampling
):
    rng = np.random.default_rng(42 + shape[0] * 100 + quality)
    h, w = shape
    if bi_type == jpeg_image_writer.TYPE_INT_RGB:
        r = rng.integers(0, 256, size=(h, w), dtype=np.uint32)
        g = rng.integers(0, 256, size=(h, w), dtype=np.uint32)
        b = rng.integers(0, 256, size=(h, w), dtype=np.uint32)
        pix = (0xFF000000 | (r << 16) | (g << 8) | b).astype(np.uint32)
    else:
        pix = rng.integers(0, 256, size=(h, w), dtype=np.uint8)
    bi = jpeg_image_writer.BufferedImage(bi_type, pix)

    c_bytes, py_bytes = _run_pair(
        monkeypatch, lambda: jpeg_image_writer.write(bi, quality, subsampling)
    )
    assert c_bytes == py_bytes


@requires_accel
def test_jpeg_encode_scan_high_contrast_and_flat_stuffing(monkeypatch: pytest.MonkeyPatch):
    # High-contrast alternating pattern maximizes 0xFF -> 0xFF 0x00 byte stuffing.
    h, w = 48, 48
    grid = np.indices((h, w)).sum(axis=0) % 2
    hi = np.where(grid == 0, np.uint32(0xFFFFFFFF), np.uint32(0xFF000000))
    flat0 = np.full((17, 19), np.uint32(0xFF000000), dtype=np.uint32)
    flat255 = np.full((17, 19), np.uint32(0xFFFFFFFF), dtype=np.uint32)
    for arr, q in ((hi, 100), (hi, 90), (flat0, 75), (flat255, 75)):
        bi = jpeg_image_writer.BufferedImage(jpeg_image_writer.TYPE_INT_RGB, arr)
        c_bytes, py_bytes = _run_pair(monkeypatch, lambda b=bi, qq=q: jpeg_image_writer.write(b, qq))
        assert c_bytes == py_bytes
        if arr is hi and q == 100:
            assert b"\xff\x00" in c_bytes


# ---------------------------------------------------------------------------
# 2. Euclidean Distance Map (`edm_float`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("bg_val", [0, 255])
@pytest.mark.parametrize("edges_are_bg", [False, True])
@pytest.mark.parametrize("shape", [(1, 1), (1, 17), (17, 1), (2, 2), (37, 41)])
def test_edm_float_bit_identical(monkeypatch: pytest.MonkeyPatch, bg_val, edges_are_bg, shape):
    rng = np.random.default_rng(100 + bg_val + (1 if edges_are_bg else 0) + shape[0] * 7)
    fg = 255 if bg_val == 0 else 0
    arr = np.where(rng.random(shape) > 0.35, fg, bg_val).astype(np.uint8)
    proc = edm.EDM()

    c_out, py_out = _run_pair(
        monkeypatch, lambda: proc.make_float_edm(arr.copy(), bg_val, edges_are_bg)
    )
    _assert_bit_identical(c_out, py_out, f"edm bg={bg_val} edges={edges_are_bg} shape={shape}")


@requires_accel
def test_edm_float_all_bg_and_all_fg(monkeypatch: pytest.MonkeyPatch):
    proc = edm.EDM()
    for val in (0, 255):
        arr = np.full((19, 23), val, dtype=np.uint8)
        for edges in (False, True):
            c_out, py_out = _run_pair(
                monkeypatch, lambda a=arr, e=edges: proc.make_float_edm(a.copy(), 0, e)
            )
            _assert_bit_identical(c_out, py_out, f"edm const={val} edges={edges}")


@pytest.mark.parametrize("background", [0.5, -1, 256, 2**31])
def test_edm_background_without_matching_byte(monkeypatch: pytest.MonkeyPatch, background):
    pixels = np.array([[0, 1, 255], [255, 0, 1]], dtype=np.uint8)
    native, fallback = _run_pair(
        monkeypatch, lambda: edm.EDM().make_float_edm(pixels, background, False)
    )
    _assert_bit_identical(native, fallback)
    assert np.all(native == np.sqrt(np.float32(edm.INT_MAX)))


# ---------------------------------------------------------------------------
# 3. MaximumFinder (`analyze_and_mark`, `cleanup_maxima`, `watershed`, `cleanup_extra_lines`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize(
    "output_type",
    [
        maximum_finder.SINGLE_POINTS,
        maximum_finder.IN_TOLERANCE,
        maximum_finder.SEGMENTED,
        *COORDINATE_OUTPUTS,
    ],
)
@pytest.mark.parametrize("exclude_on_edges", [False, True])
@pytest.mark.parametrize("strict", [False, True])
def test_maximum_finder_grayscale_bit_identical(
    monkeypatch: pytest.MonkeyPatch, output_type, exclude_on_edges, strict
):
    rng = np.random.default_rng(777)
    base = rng.integers(0, 256, size=(32, 37), dtype=np.uint8)
    # Inject a flat plateau and an edge peak to stress tie-breaking & cleanup_maxima.
    base[10:14, 12:16] = 240
    base[0, 5] = 255

    def _run():
        mf = maximum_finder.MaximumFinder()
        res = mf.find_maxima(
            base.copy(),
            tolerance=20.0,
            strict=strict,
            threshold=maximum_finder.NO_THRESHOLD,
            output_type=output_type,
            exclude_on_edges=exclude_on_edges,
            is_edm=False,
        )
        if output_type in COORDINATE_OUTPUTS:
            return res, list(mf.xy_coordinates)
        return res

    c_res, py_res = _run_pair(monkeypatch, _run)
    if isinstance(c_res, np.ndarray):
        _assert_bit_identical(c_res, py_res, f"mf out={output_type}")
    else:
        assert c_res == py_res


@requires_accel
def test_maximum_finder_edm_watershed_and_float_edge_cases(monkeypatch: pytest.MonkeyPatch):
    # Overlapping circles EDM watershed (exercises watershed_segment + cleanup_extra_lines).
    yy, xx = np.mgrid[0:64, 0:64]
    blobs = (((xx - 22) ** 2 + (yy - 32) ** 2 <= 16**2) | ((xx - 42) ** 2 + (yy - 32) ** 2 <= 16**2))
    mask_u8 = np.where(blobs, np.uint8(255), np.uint8(0))
    f_edm = edm.EDM().make_float_edm(mask_u8, 0, False)

    def _run_ws():
        mf = maximum_finder.MaximumFinder()
        return mf.find_maxima(
            f_edm.copy(),
            tolerance=0.5,
            strict=False,
            threshold=maximum_finder.NO_THRESHOLD,
            output_type=maximum_finder.SEGMENTED,
            exclude_on_edges=False,
            is_edm=True,
        )

    c_ws, py_ws = _run_pair(monkeypatch, _run_ws)
    _assert_bit_identical(c_ws, py_ws, "watershed_edm")

    # Float32 with NaN/Inf, flat constant image, and 1x1 / 2x2 tiny images.
    rng = np.random.default_rng(91)
    f32 = rng.normal(50.0, 20.0, size=(24, 24)).astype(np.float32)
    f32[3, 3] = np.nan
    f32[8, 8] = np.inf
    f32[12, 12] = -np.inf
    for arr in (f32, np.full((12, 12), 5.0, dtype=np.float32), np.array([[7.0]], dtype=np.float32)):
        for out_t in (maximum_finder.SINGLE_POINTS, maximum_finder.SEGMENTED, *COORDINATE_OUTPUTS):
            def _run_f(a=arr, ot=out_t):
                mf = maximum_finder.MaximumFinder()
                res = mf.find_maxima(
                    a.copy(),
                    tolerance=5.0,
                    strict=False,
                    threshold=maximum_finder.NO_THRESHOLD,
                    output_type=ot,
                    exclude_on_edges=False,
                    is_edm=False,
                )
                if ot in COORDINATE_OUTPUTS:
                    return res, list(mf.xy_coordinates)
                return res

            c_r, py_r = _run_pair(monkeypatch, _run_f)
            if isinstance(c_r, np.ndarray):
                _assert_bit_identical(c_r, py_r, f"mf f32 shape={arr.shape} out={out_t}")
            else:
                assert c_r == py_r


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize(
    ("background", "peak", "corner", "expected"),
    [
        (0.0, 10.0, np.nan, [(1, 1)]),
        (np.nan, np.nan, np.nan, []),
        (0.0, np.inf, 0.0, [(1, 1)]),
        (-np.inf, 10.0, -np.inf, [(1, 1)]),
    ],
)
def test_maximum_finder_nonfinite_extrema(
    monkeypatch: pytest.MonkeyPatch, background, peak, corner, expected
):
    pixels = np.full((3, 3), background, dtype=np.float32)
    pixels[1, 1] = peak
    pixels[0, 0] = corner

    def _run():
        mf = maximum_finder.MaximumFinder()
        result = mf.find_maxima(
            pixels, 1.0, True, maximum_finder.NO_THRESHOLD,
            maximum_finder.POINT_SELECTION, False, False,
        )
        return result, list(mf.xy_coordinates)

    native, fallback = _run_pair(monkeypatch, _run)
    assert native == fallback == (None, expected)


# ---------------------------------------------------------------------------
# 4. FloodFiller (`flood_fill_4`, `flood_fill_8`, `flood_fill_particle`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize(
    ("dtype", "seed_val", "wall_val", "fill_val"),
    [
        (np.uint8, 10, 200, 77),
        (np.uint16, 1000, 50000, 32123),
        (np.uint32, 0xFF112233, 0xFF445566, 0xFFABCDEF),
        (np.int32, -100, 500, -999),
        (np.float32, 1.5, -2.25, 9.75),
        (np.float32, np.nan, 0.0, 42.0),
        (np.float32, np.inf, 0.0, -np.inf),
        (np.float32, -0.0, 1.0, 0.0),
        (np.float32, 1.0, 0.0, _float_from_bits(0x7F812345)),
    ],
)
@pytest.mark.parametrize("conn8", [False, True])
def test_flood_fill_4_and_8_bit_identical(
    monkeypatch: pytest.MonkeyPatch, dtype, seed_val, wall_val, fill_val, conn8
):
    img = np.full((15, 17), seed_val, dtype=dtype)
    # Build diagonal gap that 8-connected crosses and 4-connected does not.
    img[:, 8] = wall_val
    img[7, :] = wall_val
    img[7, 8] = seed_val
    img[6, 9] = seed_val

    def _run():
        a = img.copy()
        ff = flood_filler.FloodFiller(a)
        changed = ff.fill8(2, 2, fill_val) if conn8 else ff.fill(2, 2, fill_val)
        return changed, a

    (c_ch, c_arr), (py_ch, py_arr) = _run_pair(monkeypatch, _run)
    assert c_ch == py_ch
    _assert_bit_identical(c_arr, py_arr, f"flood_fill conn8={conn8} dt={dtype}")
    if dtype == np.float32 and np.isnan(fill_val):
        assert c_ch and c_arr[2, 2].view(np.uint32) == np.float32(float(fill_val)).view(np.uint32)

    # No-op probe (filling with existing seed value) and out-of-bounds seed.
    for sx, sy, col in (
        (2, 2, seed_val), (-1, 0, fill_val), (100, 100, fill_val),
        (2**31, 2, fill_val), (2, -(2**40), fill_val),
    ):
        def _run_edge(x=sx, y=sy, fv=col):
            a = img.copy()
            ff = flood_filler.FloodFiller(a)
            ch = ff.fill8(x, y, fv) if conn8 else ff.fill(x, y, fv)
            return ch, a

        (c_e, c_a), (py_e, py_a) = _run_pair(monkeypatch, _run_edge)
        assert c_e == py_e
        if (sx, sy) != (2, 2):
            assert c_e is False
            _assert_bit_identical(c_a, img)
        _assert_bit_identical(c_a, py_a, f"flood_fill edge ({sx},{sy})")


@requires_accel
@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
def test_flood_fill_particle_bit_identical(monkeypatch: pytest.MonkeyPatch, dtype):
    img = np.zeros((20, 24), dtype=dtype)
    img[4:12, 5:15] = 100
    img[12:15, 15:18] = 120  # diagonally connected corner
    if dtype == np.float32:
        img[6, 8] = np.nan

    def _run():
        a = img.copy()
        mask = np.full((12, 14), 7, dtype=np.uint8)
        ff = flood_filler.FloodFiller(a)
        ff.particle_analyzer_fill(6, 5, 50.0, 150.0, mask, (4, 3, 14, 12), 0)
        return a, mask

    (c_a, c_m), (py_a, py_m) = _run_pair(monkeypatch, _run)
    _assert_bit_identical(c_a, py_a, f"particle_fill pix dt={dtype}")
    _assert_bit_identical(c_m, py_m, f"particle_fill mask dt={dtype}")

    # Whole-image 8-bit shortcut (sx=0, sy=0, level1=0, level2=255) leaves mask untouched.
    if dtype == np.uint8:
        def _run_whole():
            a = np.full((8, 9), 50, dtype=np.uint8)
            mask = np.full((8, 9), 123, dtype=np.uint8)
            flood_filler.FloodFiller(a).particle_analyzer_fill(0, 0, 0.0, 255.0, mask, (0, 0, 9, 8), 9)
            return a, mask

        (c_a2, c_m2), (py_a2, py_m2) = _run_pair(monkeypatch, _run_whole)
        _assert_bit_identical(c_a2, py_a2, "particle_fill whole shortcut pix")
        _assert_bit_identical(c_m2, py_m2, "particle_fill whole shortcut mask")


@pytest.mark.parametrize("scalar", [float, np.float16, np.float32, np.float64])
def test_particle_fill_threshold_precision(monkeypatch: pytest.MonkeyPatch, scalar):
    def _run():
        pixels = np.array([[4095, 4096, 8192, 8193]], dtype=np.uint16)
        mask = np.zeros_like(pixels, dtype=np.uint8)
        flood_filler.FloodFiller(pixels).particle_analyzer_fill(
            1, 0, scalar(4096), scalar(8192), mask, (0, 0, 4, 1), 0
        )
        return pixels, mask

    (a, mask_a), (b, mask_b) = _run_pair(monkeypatch, _run)
    _assert_bit_identical(a, b)
    _assert_bit_identical(mask_a, mask_b)
    np.testing.assert_array_equal(a, [[4095, 0, 0, 8193]])
    np.testing.assert_array_equal(mask_a, [[0, 255, 255, 0]])


# ---------------------------------------------------------------------------
# 5. BinaryProcessor (`binary_thin_pass`, `binary_skeletonize_loop`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("foreground", [0, 255])
@pytest.mark.parametrize("shape", [(1, 1), (2, 2), (3, 3), (45, 51)])
def test_binary_thin_and_skeletonize_bit_identical(
    monkeypatch: pytest.MonkeyPatch, foreground, shape
):
    bg = 255 - foreground
    h, w = shape
    arr = np.full((h, w), bg, dtype=np.uint8)
    if h >= 10 and w >= 10:
        yy, xx = np.mgrid[0:h, 0:w]
        ring = ((xx - w // 2) ** 2 + (yy - h // 2) ** 2 <= 16**2) & (
            (xx - w // 2) ** 2 + (yy - h // 2) ** 2 >= 6**2
        )
        bar = (np.abs(yy - h // 2) <= 3) & (xx >= 4) & (xx <= w - 5)
        arr[ring | bar] = foreground
    else:
        arr[:] = foreground

    c_skel, py_skel = _run_pair(
        monkeypatch, lambda: binary_processor.skeletonize(arr.copy(), foreground)
    )
    _assert_bit_identical(c_skel, py_skel, f"skeletonize fg={foreground} shape={shape}")

    for pass_i in (0, 1):
        for tbl in (binary_processor.TABLE, binary_processor.TABLE2):
            c_th, py_th = _run_pair(
                monkeypatch,
                lambda p=pass_i, t=tbl: binary_processor.thin(arr.copy(), p, t, foreground),
            )
            assert c_th[1] == py_th[1]
            _assert_bit_identical(c_th[0], py_th[0], f"thin pass={pass_i} fg={foreground}")


def test_binary_dense_fortran_input(monkeypatch: pytest.MonkeyPatch):
    # 4900 foreground pixels exceed the sparse cutoff on the first sweep.
    block = np.pad(np.full((70, 70), 255, dtype=np.uint8), 1)
    pixels = np.asfortranarray(block)

    def _run():
        thin, removed = binary_processor.thin(pixels, 0, binary_processor.TABLE, 255)
        skeleton = binary_processor.skeletonize(pixels, 255)
        _assert_bit_identical(pixels, block)
        return thin, removed, skeleton

    (a, n_a, sk_a), (b, n_b, sk_b) = _run_pair(monkeypatch, _run)
    assert n_a == n_b > 0
    _assert_bit_identical(a, b)
    _assert_bit_identical(sk_a, sk_b)
    assert 0 < np.count_nonzero(sk_a) < np.count_nonzero(a)


# ---------------------------------------------------------------------------
# 6. CompositeImage (`composite_render_u16`, `composite_render_u8`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("image_type", [GRAY8, COLOR_256, GRAY16])
@pytest.mark.parametrize("projection", ["Sum", "Max", "Min", "Invert"])
@pytest.mark.parametrize("active_str", ["1111", "1010", "0000", "0001"])
def test_composite_render_bit_identical(
    monkeypatch: pytest.MonkeyPatch, image_type, projection, active_str
):
    rng = np.random.default_rng(314 + image_type + len(projection))
    h, w = 37, 29  # > COMP_TILE (512 px) so multi-tile loop is exercised
    dtype = np.uint16 if image_type == GRAY16 else np.uint8
    hi_max = 65536 if image_type == GRAY16 else 256
    planes = [rng.integers(0, hi_max, size=(h, w), dtype=dtype) for _ in range(4)]

    # Include non-monotonic custom palette + degenerate lo == hi range on channel 3.
    pal_custom = np.stack(
        [
            np.arange(256, dtype=np.uint8)[::-1],
            ((np.arange(256) * 3) % 256).astype(np.uint8),
            np.full(256, 128, dtype=np.uint8),
        ],
        axis=-1,
    )
    luts = [
        composite_image.lut_from_color((255, 0, 0)),
        composite_image.lut_from_color((0, 255, 0)),
        composite_image.lut_from_color((0, 0, 255)),
        composite_image.Lut(pal_custom),
    ]
    ranges = (
        [(100.0, 50000.0), (0.0, 65535.0), (500.0, 500.0), (1000.0, 20000.0)]
        if image_type == GRAY16
        else [(10.0, 220.0), (0.0, 255.0), (128.0, 128.0), (20.0, 200.0)]
    )

    def _run():
        base = ImagePlus("comp", [p.copy() for p in planes], image_type=image_type)
        base.set_dimensions(4, 1, 1)
        comp = composite_image.new_composite(
            base, mode=composite_image.COMPOSITE,
            channel_luts=[lut.palette for lut in luts],
            display_ranges=[v for pair in ranges for v in pair],
        )
        comp.set_prop("CompositeProjection", projection)
        active = [ch == "1" for ch in active_str]
        composite_image.set_active_channels(comp, active)
        assert comp.active_channels[:4] == active
        for i, lut in enumerate(luts):
            assert (comp.luts[i].min, comp.luts[i].max) == ranges[i]
            np.testing.assert_array_equal(comp.luts[i].palette[-1], lut.palette[-1])
        return composite_image.update_image(comp).copy()

    c_rgb, py_rgb = _run_pair(monkeypatch, _run)
    _assert_bit_identical(c_rgb, py_rgb, f"composite type={image_type} proj={projection} act={active_str}")


# ---------------------------------------------------------------------------
# 7. Convolver (`convolve_float_2d`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("shape", [(1, 1), (1, 9), (9, 1), (15, 19)])
@pytest.mark.parametrize("normalize", [True, False])
def test_convolver_float_2d_and_1d_bit_identical(
    monkeypatch: pytest.MonkeyPatch, shape, normalize
):
    rng = np.random.default_rng(55 + shape[0] * 13 + shape[1])
    arr = rng.normal(10.0, 25.0, size=shape).astype(np.float32)
    if shape[0] >= 5 and shape[1] >= 5:
        arr[2, 2] = np.nan
        arr[3, 4] = np.inf
    kern_5x5 = np.array(
        [
            -1, -1, -1, -1, -1,
            -1, 2, 2, 2, -1,
            -1, 2, 8, 2, -1,
            -1, 2, 2, 2, -1,
            -1, -1, -1, -1, -1,
        ],
        dtype=np.float32,
    )
    roi = (2, 2, 7, 6) if (shape[0] >= 10 and shape[1] >= 10) else None

    def _run_2d():
        p = Plane(arr.copy(), GRAY32)
        c = convolver.Convolver()
        c.normalize = normalize
        return c.convolve_float(p, kern_5x5, 5, 5, roi=roi).pixels

    c_2d, py_2d = _run_pair(monkeypatch, _run_2d)
    if roi is not None:
        assert c_2d.tobytes() != arr.tobytes()
    _assert_bit_identical(c_2d, py_2d, f"convolve_2d shape={shape} norm={normalize}")

    # 1D horizontal, 1D vertical, AND kw>1 & kh>1 direct call to convolve_float_1d
    for kw, kh in ((5, 1), (1, 5), (5, 3)):
        k1 = np.arange(1, kw * kh + 1, dtype=np.float32)

        def _run_1d(k=k1, w=kw, h=kh):
            p = Plane(arr.copy(), GRAY32)
            c = convolver.Convolver()
            c.normalize = normalize
            return c.convolve_float_1d(p, k, w, h, roi=roi).pixels

        c_1d, py_1d = _run_pair(monkeypatch, _run_1d)
        if roi is not None:
            assert c_1d.tobytes() != arr.tobytes()
        _assert_bit_identical(c_1d, py_1d, f"convolve_1d {kw}x{kh} shape={shape}")


# ---------------------------------------------------------------------------
# 8. GaussianBlur (`gaussian_blur_lines`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize(
    ("image_type", "sigma_x", "sigma_y", "roi"),
    [
        (GRAY32, 1.5, 2.5, None),
        (GRAY32, 6.0, 0.0, (4, 3, 19, 17)),
        (GRAY32, 0.0, 8.5, None),  # triggers downscale/upscale path
        (GRAY8, 2.0, 2.0, (2, 2, 20, 20)),
        (GRAY16, 3.0, 1.2, None),
        (COLOR_RGB, 1.8, 1.8, None),
    ],
)
def test_gaussian_blur_bit_identical(
    monkeypatch: pytest.MonkeyPatch, image_type, sigma_x, sigma_y, roi
):
    rng = np.random.default_rng(202 + image_type)
    if image_type == GRAY32:
        arr = rng.normal(0.0, 50.0, size=(31, 35)).astype(np.float32)
        arr[1, 1] = np.nan
        arr[5, 6] = np.inf
    elif image_type == GRAY16:
        arr = rng.integers(0, 65536, size=(31, 35), dtype=np.uint16)
    elif image_type == COLOR_RGB:
        arr = (0xFF000000 | rng.integers(0, 1 << 24, size=(31, 35), dtype=np.uint32)).astype(
            np.uint32
        )
    else:
        arr = rng.integers(0, 256, size=(31, 35), dtype=np.uint8)

    def _run():
        p = Plane(arr.copy(), image_type)
        gaussian_blur.GaussianBlur().blur_gaussian(p, sigma_x, sigma_y, roi=roi)
        return p.pixels

    c_out, py_out = _run_pair(monkeypatch, _run)
    _assert_bit_identical(c_out, py_out, f"gaussian type={image_type} sx={sigma_x} sy={sigma_y}")


@requires_accel
def test_gaussian_blur_narrow_and_1x1(monkeypatch: pytest.MonkeyPatch):
    for shape in ((1, 1), (1, 5), (5, 1), (3, 3)):
        arr = np.arange(1, shape[0] * shape[1] + 1, dtype=np.float32).reshape(shape)

        def _run(a=arr):
            p = Plane(a.copy(), GRAY32)
            gaussian_blur.GaussianBlur().blur_gaussian(p, 4.0, 4.0)
            return p.pixels

        c_out, py_out = _run_pair(monkeypatch, _run)
        _assert_bit_identical(c_out, py_out, f"gaussian shape={shape}")


# ---------------------------------------------------------------------------
# 9. RankFilters (`rank_filter_2d`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize(
    "filter_type",
    [
        rank_filters.MEAN,
        rank_filters.MIN,
        rank_filters.MAX,
        rank_filters.VARIANCE,
        rank_filters.MEDIAN,
        rank_filters.OUTLIERS,
        rank_filters.REMOVE_NAN,
    ],
)
@pytest.mark.parametrize("radius", [0.5, 2.5])
def test_rank_filters_all_modes_and_dtypes_bit_identical(
    monkeypatch: pytest.MonkeyPatch, filter_type, radius
):
    rng = np.random.default_rng(404 + filter_type * 10)
    dtypes_to_test = [GRAY32] if filter_type == rank_filters.REMOVE_NAN else [GRAY8, GRAY16, GRAY32, COLOR_RGB]
    for img_t in dtypes_to_test:
        if img_t == GRAY8:
            arr = rng.integers(0, 256, size=(21, 23), dtype=np.uint8)
        elif img_t == GRAY16:
            arr = rng.integers(0, 65536, size=(21, 23), dtype=np.uint16)
        elif img_t == COLOR_RGB:
            arr = (0xFF000000 | rng.integers(0, 1 << 24, size=(21, 23), dtype=np.uint32)).astype(
                np.uint32
            )
        else:
            arr = rng.normal(100.0, 40.0, size=(21, 23)).astype(np.float32)
            # Include sparse NaNs, a full all-NaN patch, and a non-canonical NaN payload.
            arr[2, 2] = _float_from_bits(0x7FC0DEAD)
            arr[6:12, 6:12] = np.nan

        for roi in (None, (3, 4, 12, 11)):
            def _run(a=arr, it=img_t, r=roi):
                p = Plane(a.copy(), it)
                return rank_filters.rank(p, radius, filter_type, threshold=15.0, roi=r).pixels

            c_out, py_out = _run_pair(monkeypatch, _run)
            assert c_out.tobytes() != arr.tobytes()
            _assert_bit_identical(c_out, py_out, f"rank f={filter_type} r={radius} t={img_t} roi={roi}")


@pytest.mark.parametrize("mode", [rank_filters.MEAN, rank_filters.VARIANCE])
def test_rank_filter_input_layouts(monkeypatch: pytest.MonkeyPatch, mode):
    original = np.arange(63, dtype=np.float32).reshape(7, 9)
    original[3, 4] = 500
    reference = None
    for pixels in (original.copy(), np.asfortranarray(original), original.T.copy().T):
        def _run(a=pixels):
            result = rank_filters.rank(Plane(a, GRAY32), 2.5, mode).pixels
            _assert_bit_identical(a, original)
            assert not np.shares_memory(result, a)
            return result

        native, fallback = _run_pair(monkeypatch, _run)
        _assert_bit_identical(native, fallback)
        if reference is None:
            assert native.tobytes() != original.tobytes()
            reference = native
        _assert_bit_identical(native, reference)


def test_rank_large_gray16_variance_double_accumulation(monkeypatch: pytest.MonkeyPatch):
    pixels = np.array([[65535, 65535], [65535, 65533]], dtype=np.uint16)
    native, fallback = _run_pair(
        monkeypatch,
        lambda: rank_filters.rank(Plane(pixels, GRAY16), 950, rank_filters.VARIANCE).pixels,
    )
    _assert_bit_identical(native, fallback)
    _assert_bit_identical(native, np.zeros_like(pixels))


@pytest.mark.parametrize(
    ("image_type", "dtype", "outer", "center"),
    [
        (GRAY8, np.uint8, 2, 1),
        (GRAY16, np.uint16, 2, 1),
        (COLOR_RGB, np.uint32, 0xFF020202, 0xFF010101),
    ],
)
def test_rank_outlier_integer_threshold_float32_parity(
    monkeypatch: pytest.MonkeyPatch, image_type, dtype, outer, center
):
    pixels = np.full((3, 3), outer, dtype=dtype)
    pixels[1, 1] = center
    thr = float(np.nextafter(np.float32(1.0), np.float32(0.0)))
    native, fallback = _run_pair(
        monkeypatch,
        lambda: rank_filters.rank(
            Plane(pixels, image_type), 1.0, rank_filters.OUTLIERS,
            which_outliers=rank_filters.DARK_OUTLIERS, threshold=thr,
        ).pixels,
    )
    _assert_bit_identical(native, fallback)
    _assert_bit_identical(native, pixels)


@pytest.mark.parametrize("scalar", [float, np.float16, np.float32, np.float64])
@pytest.mark.parametrize("maximum", [1.0, 2.0])
def test_rank_outlier_threshold_precision(monkeypatch: pytest.MonkeyPatch, scalar, maximum):
    if fijera_accel is not None:
        spy = Mock(wraps=fijera_accel.rank_filter_2d)
        monkeypatch.setattr(fijera_accel, "rank_filter_2d", spy)
    pixels = np.ones((3, 3), dtype=np.float32)
    # At maximum=2 the first comparison passes and the same rounding matters
    # again at the median. In both cases 0x3effffff + 0.5f rounds to 1.0f.
    pixels[0, 0] = maximum
    pixels[1, 1] = np.nextafter(np.float32(0.5), np.float32(0))
    native, fallback = _run_pair(
        monkeypatch,
        lambda: rank_filters.rank(
            Plane(pixels, GRAY32), 1.0, rank_filters.OUTLIERS,
            which_outliers=rank_filters.DARK_OUTLIERS, threshold=scalar(0.5),
        ).pixels,
    )
    _assert_bit_identical(native, fallback)
    _assert_bit_identical(native, pixels)
    assert native.view(np.uint32)[1, 1] == 0x3EFFFFFF
    if fijera_accel is not None:
        if getattr(fijera_accel, "API_VERSION", 1) >= 2:
            spy.assert_called_once()
            assert spy.call_args.args[9] == rank_filters.OUTLIERS
        else:
            spy.assert_not_called()


@pytest.mark.parametrize("bits, threshold", [(0x7F800001, 1.0), (None, 3e38)])
def test_rank_outliers_preserves_float32_extremes(monkeypatch, bits, threshold):
    pixels = np.full((3, 3), 3e38, dtype=np.float32)
    if bits is not None:
        pixels.view(np.uint32)[1, 1] = bits

    def run():
        with np.errstate(over="raise", invalid="raise"):
            return rank_filters.rank(
                Plane(pixels.copy(), GRAY32), 1.0, rank_filters.OUTLIERS,
                which_outliers=rank_filters.DARK_OUTLIERS, threshold=threshold,
            ).pixels

    native, fallback = _run_pair(monkeypatch, run)
    _assert_bit_identical(fallback, pixels)
    _assert_bit_identical(native, pixels)


def test_maxfinder_threshold_uses_double_precision(monkeypatch):
    pixels = np.array([[0, 10, 0, 5, 0]], dtype=np.float32)

    def run():
        mf = maximum_finder.MaximumFinder()
        mf.find_maxima(pixels, 0, False, 5.00001001, maximum_finder.LIST, False, False)
        return list(mf.xy_coordinates)

    native, fallback = _run_pair(monkeypatch, run)
    assert native == fallback == [(1, 0)]


@pytest.mark.parametrize("threshold", [maximum_finder.NO_THRESHOLD, 2.5e38])
def test_maxfinder_float32_range_overflow_matches_ij1(monkeypatch: pytest.MonkeyPatch, threshold):
    # MaximumFinder.java:614 computes globalMax - globalMin in float32; 3e38f - (-3e38f)
    # overflows to +inf so vFactor = (float)(2e9 / +inf) = 0.0f and maxima sort by offset.
    pixels = np.array([[-3.0e38, 0.0, 3.0e38, 0.0, 2.0e38]], dtype=np.float32)

    def _run():
        mf = maximum_finder.MaximumFinder()
        mf.find_maxima(
            pixels.copy(),
            tolerance=0.0,
            strict=False,
            threshold=threshold,
            output_type=maximum_finder.LIST,
            exclude_on_edges=False,
            is_edm=False,
        )
        return list(mf.xy_coordinates)

    native, fallback = _run_pair(monkeypatch, _run)
    assert native == fallback == [(4, 0), (2, 0)]


def test_flood_fill_particle_signaling_nan_parity(monkeypatch: pytest.MonkeyPatch):
    snan = np.frombuffer(np.uint32(0x7F800001).tobytes(), dtype=np.float32)[0]
    base = np.full((4, 4), 5.0, dtype=np.float32)

    def _run():
        arr = base.copy()
        mask = np.zeros((4, 4), dtype=np.uint8)
        flood_filler.FloodFiller(arr).particle_analyzer_fill(
            1, 1, 4.0, 6.0, mask, (0, 0, 4, 4), snan,
        )
        return arr, mask

    (nat_arr, nat_mask), (fb_arr, fb_mask) = _run_pair(monkeypatch, _run)
    _assert_bit_identical(nat_arr, fb_arr)
    _assert_bit_identical(nat_mask, fb_mask)


def test_rank_median_no_accel_with_and_without_scipy(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FIJERA_NO_ACCEL", "1")
    pixels = np.random.default_rng(405).integers(0, 256, (64, 64), dtype=np.uint8)

    def _run():
        return rank_filters.rank(Plane(pixels, GRAY8), 2.5, rank_filters.MEDIAN).pixels

    try:
        from scipy import ndimage
    except ModuleNotFoundError as exc:
        if exc.name != "scipy":
            raise
        # Bare CI still exercises the ndimage branch against an independent median.
        def _median_filter(values, *, footprint, mode):
            assert mode == "nearest"
            padded = np.pad(values, footprint.shape[0] // 2, mode="edge")
            windows = np.lib.stride_tricks.sliding_window_view(padded, footprint.shape)
            return np.median(windows[..., footprint], axis=-1).astype(values.dtype)

        ndimage = SimpleNamespace(median_filter=_median_filter)
        monkeypatch.setitem(sys.modules, "scipy", SimpleNamespace(ndimage=ndimage))

    median = Mock(wraps=ndimage.median_filter)
    monkeypatch.setattr(ndimage, "median_filter", median)
    available = _run()
    median.assert_called_once()
    assert available.tobytes() != pixels.tobytes()
    median.reset_mock()
    monkeypatch.setitem(sys.modules, "scipy", None)
    blocked = _run()
    median.assert_not_called()
    _assert_bit_identical(available, blocked)


# ---------------------------------------------------------------------------
# 10. BackgroundSubtracter (`line_slide_parabola`, `filter1d_parabola`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("light_bg", [False, True])
@pytest.mark.parametrize("create_bg", [False, True])
@pytest.mark.parametrize("presmooth", [False, True])
def test_background_subtracter_paraboloid_bit_identical(
    monkeypatch: pytest.MonkeyPatch, light_bg, create_bg, presmooth
):
    rng = np.random.default_rng(606)
    yy, xx = np.mgrid[0:48, 0:52].astype(np.float32)
    grad = 0.4 * xx + 0.3 * yy + 30.0
    peaks = 80.0 * np.exp(-(((xx - 20) ** 2 + (yy - 25) ** 2) / 18.0))
    arr = (grad + peaks + rng.normal(0.0, 2.0, size=(48, 52))).astype(np.float32)

    def _run():
        p = Plane(arr.copy(), GRAY32)
        return background_subtracter.rolling_ball_background(
            p,
            radius=15.0,
            create_background=create_bg,
            light_background=light_bg,
            use_paraboloid=True,
            do_presmooth=presmooth,
            correct_corners_flag=True,
        ).pixels

    c_out, py_out = _run_pair(monkeypatch, _run)
    assert c_out.tobytes() != arr.tobytes()
    _assert_bit_identical(
        c_out, py_out, f"bg_sub light={light_bg} create={create_bg} smooth={presmooth}"
    )


@requires_accel
def test_background_subtracter_line_and_all_nan_error(monkeypatch: pytest.MonkeyPatch):
    # Direct line_slide_parabola with corrected_edges on strided slice.
    rng = np.random.default_rng(607)
    base = rng.uniform(0.0, 100.0, size=64).astype(np.float32)

    def _run_line():
        pix = base.copy()
        cache = np.empty(32, dtype=np.float32)
        nxt = np.empty(32, dtype=np.int32)
        edges = [0.0, 0.0]
        background_subtracter.line_slide_parabola(pix, 1, 2, 32, np.float32(0.05), cache, nxt, edges)
        return pix, edges

    (c_p, c_e), (py_p, py_e) = _run_pair(monkeypatch, _run_line)
    _assert_bit_identical(c_p, py_p, "line_slide_parabola strided")
    assert c_e == py_e

    # All-NaN line must raise RuntimeError in BOTH native C and pure-Python paths.
    for no_accel in (False, True):
        if no_accel:
            monkeypatch.setenv("FIJERA_NO_ACCEL", "1")
        else:
            monkeypatch.delenv("FIJERA_NO_ACCEL", raising=False)
        nan_line = np.full(10, np.nan, dtype=np.float32)
        with np.errstate(over="ignore", invalid="ignore"), pytest.raises(
            RuntimeError, match="cannot advance"
        ):
            background_subtracter.line_slide_parabola(
                nan_line,
                0,
                1,
                10,
                np.float32(0.1),
                np.empty(10, dtype=np.float32),
                np.empty(10, dtype=np.int32),
                None,
            )


# ---------------------------------------------------------------------------
# 11. Bicubic resampling (`bicubic_resample` via `rotate`, `resize`, direct gather)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("separable", [False, True])
def test_bicubic_legacy_nine_arg_fallback(monkeypatch: pytest.MonkeyPatch, separable):
    def legacy_bicubic(src, raw, is_float, xs, ys, out, bg, cubic_a, separate):
        pytest.fail("the 0.1.0 bicubic kernel must be bypassed")

    legacy = SimpleNamespace(__version__="0.1.0", bicubic_resample=legacy_bicubic)
    monkeypatch.setattr(image_processor, "_fijera_accel", legacy)
    plane = Plane(np.arange(64, dtype=np.float32).reshape(8, 8), GRAY32)
    xs = np.array([2.25, 7.0, 0.0], dtype=np.float32)
    ys = np.array([3.5, 0.0, 7.0], dtype=np.float32)
    if separable:
        xs, ys = xs[None, :], ys[:, None]
    enabled, disabled = _run_pair(
        monkeypatch, lambda: image_processor.get_bicubic_interpolated_pixel(plane, xs, ys, -7.0),
    )
    _assert_bit_identical(enabled, disabled)


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize("shape", [(8, 8), (1, 8), (8, 1), (1, 1)])
def test_bicubic_nan_and_origin(monkeypatch: pytest.MonkeyPatch, shape):
    plane = Plane(np.full(shape, 37, dtype=np.float32), GRAY32)
    if min(shape) < 2:
        # Matches IJ1 `FloatProcessor.getInterpolatedValue` ArrayIndexOutOfBoundsException
        # pinned by `tests/test_scaler.py` on singleton 1xN / Nx1 axes.
        for flag in ("0", "1"):
            monkeypatch.setenv("FIJERA_NO_ACCEL", flag)
            with pytest.raises(IndexError):
                image_processor.get_bicubic_interpolated_pixel(
                    plane, np.array([np.nan, 0.0]), np.zeros(2), -7.0,
                )
        return
    enabled, disabled = _run_pair(
        monkeypatch,
        lambda: image_processor.get_bicubic_interpolated_pixel(
            plane, np.array([np.nan, 0.0]), np.zeros(2), -7.0,
        ),
    )
    _assert_bit_identical(enabled, disabled)
    _assert_bit_identical(enabled, np.array([-7.0, 37.0]))


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize("dtype", [np.float32, np.float64])
@pytest.mark.parametrize("separable", [False, True])
def test_bicubic_coordinate_edges(monkeypatch: pytest.MonkeyPatch, dtype, separable):
    plane = Plane(np.arange(64, dtype=np.float32).reshape(8, 8), GRAY32)
    coords = np.array([np.nan, 0.0, 2.25, 7.0, np.inf, -np.inf], dtype=dtype)
    xs, ys = np.meshgrid(coords, coords, sparse=separable)
    if getattr(fijera_accel, "API_VERSION", 1) >= 2:
        spy = Mock(wraps=fijera_accel.bicubic_resample)
        monkeypatch.setattr(fijera_accel, "bicubic_resample", spy)
    enabled, disabled = _run_pair(
        monkeypatch, lambda: image_processor.get_bicubic_interpolated_pixel(plane, xs, ys, -7.0),
    )
    if getattr(fijera_accel, "API_VERSION", 1) >= 2:
        spy.assert_called_once()
        assert spy.call_args.args[8] is separable
    _assert_bit_identical(enabled, disabled)
    assert enabled.dtype == np.float64
    assert np.all(enabled[~(np.isfinite(xs) & np.isfinite(ys))] == -7.0)
    assert enabled[1, 1] == plane.pixels[0, 0]
    assert enabled[1, 3] == 8 - 1.001
    assert enabled[3, 1] == 8 * (8 - 1.001)


@requires_accel
@pytest.mark.parametrize("image_type", [GRAY8, GRAY16, GRAY32])
@pytest.mark.parametrize("angle", [0.0, 17.5, 90.0, 180.0, 360.0])
def test_bicubic_rotate_and_resize_bit_identical(
    monkeypatch: pytest.MonkeyPatch, image_type, angle
):
    rng = np.random.default_rng(808 + image_type)
    if image_type == GRAY8:
        arr = rng.integers(0, 256, size=(25, 29), dtype=np.uint8)
    elif image_type == GRAY16:
        arr = rng.integers(0, 65536, size=(25, 29), dtype=np.uint16)
    else:
        arr = rng.normal(0.0, 100.0, size=(25, 29)).astype(np.float32)
        arr[4, 5] = _float_from_bits(0x7FC0DEAD)
        arr[4, 8] = np.inf
        arr[7, 5] = -np.inf
        arr[10, 10] = np.nan

    c_rot, py_rot = _run_pair(
        monkeypatch,
        lambda: image_processor.rotate(
            Plane(arr.copy(), image_type), angle, method=image_processor.BICUBIC
        ).pixels,
    )
    _assert_bit_identical(c_rot, py_rot, f"bicubic rotate t={image_type} angle={angle}")

    if angle == 17.5:
        for dst_w, dst_h in ((47, 39), (11, 13)):
            c_rsz, py_rsz = _run_pair(
                monkeypatch,
                lambda dw=dst_w, dh=dst_h: image_processor.resize(
                    Plane(arr.copy(), image_type), dw, dh, method=image_processor.BICUBIC
                ).pixels,
            )
            _assert_bit_identical(c_rsz, py_rsz, f"bicubic resize t={image_type} -> {dst_w}x{dst_h}")


@requires_accel
def test_bicubic_nan_payload_tie_breaking_horizontal_and_vertical(monkeypatch: pytest.MonkeyPatch):
    arr = np.zeros((8, 8), dtype=np.float32)
    payload_nan = _float_from_bits(0x7FC0DEAD)
    # Row 2 triggers horizontal dual-NaN (payload_nan at col 1, Inf*0 at col 4).
    arr[2, 1] = payload_nan
    arr[2, 4] = np.inf
    # Col 5 triggers vertical dual-NaN (payload_nan at row 1, Inf*0 at row 4).
    arr[1, 5] = payload_nan
    arr[4, 5] = np.inf
    plane = Plane(arr, GRAY32)

    xs_grid = np.array([[2.0, 5.0, -0.5, 7.5, -2.0]], dtype=np.float64)
    ys_grid = np.array([[2.0], [3.0], [-0.5], [7.5], [9.0]], dtype=np.float64)
    c_sep, py_sep = _run_pair(
        monkeypatch,
        lambda: image_processor.get_bicubic_interpolated_pixel(plane, xs_grid, ys_grid, -7.0),
    )
    _assert_bit_identical(c_sep, py_sep, "bicubic separable NaN payload + edges")

    xx, yy = np.meshgrid(xs_grid.ravel(), ys_grid.ravel())
    c_2d, py_2d = _run_pair(
        monkeypatch,
        lambda: image_processor.get_bicubic_interpolated_pixel(plane, xx, yy, -7.0),
    )
    _assert_bit_identical(c_2d, py_2d, "bicubic non-separable NaN payload + edges")


# ---------------------------------------------------------------------------
# 12. Fast Hartley Transform (`fht_dfht3_rows`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("size", [4, 8, 16, 32, 64, 128])
def test_fht_forward_and_inverse_bit_identical(monkeypatch: pytest.MonkeyPatch, size):
    rng = np.random.default_rng(909 + size)
    arr = rng.normal(0.0, 10.0, size=(size, size)).astype(np.float32)

    def _run():
        fwd = fht.FHT(Plane(arr.copy(), GRAY32))
        fwd.transform()
        fwd_px = fwd.pixels.copy()
        inv = fht.FHT(Plane(fwd_px.reshape(size, size).copy(), GRAY32), is_frequency_domain=True)
        inv.inverse_transform()
        return fwd_px, inv.pixels.copy()

    (c_f, c_i), (py_f, py_i) = _run_pair(monkeypatch, _run)
    _assert_bit_identical(c_f, py_f, f"fht forward N={size}")
    _assert_bit_identical(c_i, py_i, f"fht inverse N={size}")


# ---------------------------------------------------------------------------
# 13. ImageStatistics ordered accumulation (`stats_histogram_ordered`)
# ---------------------------------------------------------------------------


@requires_accel
@pytest.mark.parametrize("image_type", [GRAY8, GRAY16])
@pytest.mark.parametrize("use_cal", [False, True])
@pytest.mark.parametrize("use_thresh", [False, True])
def test_image_statistics_ordered_0_ulp(
    monkeypatch: pytest.MonkeyPatch, image_type, use_cal, use_thresh
):
    rng = np.random.default_rng(1111 + image_type)
    dtype = np.uint16 if image_type == GRAY16 else np.uint8
    hi = 65536 if image_type == GRAY16 else 256
    arr = rng.integers(0, hi, size=(40, 45), dtype=dtype)
    plane = Plane(arr, image_type)

    cal = None
    if use_cal:
        cal = calibration.Calibration()
        cal.bit_depth = 16 if image_type == GRAY16 else 8
        # Nonlinear polynomial calibration with wide dynamic range to stress 0-ULP order.
        cal.set_function(curve_fitter.POLY2, [1.5, 0.25, -1e-5], "unit")

    thresh = (10.0, 200.0) if (use_thresh and image_type == GRAY8) else (
        (1000.0, 50000.0) if use_thresh else None
    )
    opts = (
        image_statistics.MIN_MAX
        | image_statistics.MODE
        | image_statistics.MEDIAN
        | image_statistics.SKEWNESS
        | image_statistics.KURTOSIS
        | (image_statistics.LIMIT if use_thresh else 0)
    )

    c_st, py_st = _run_pair(
        monkeypatch,
        lambda: image_statistics.get_statistics(plane, m_options=opts, cal=cal, threshold=thresh),
    )
    for attr in ("pixel_count", "mean", "std_dev", "mode", "dmode", "max_count", "min", "max", "median", "skewness", "kurtosis"):
        cv = getattr(c_st, attr)
        pv = getattr(py_st, attr)
        if isinstance(cv, float) and math.isnan(cv):
            assert math.isnan(pv), f"{attr}: {cv} vs {pv}"
        else:
            assert cv == pv, f"{attr} mismatch: C={cv!r} vs Py={pv!r}"
    _assert_bit_identical(np.asarray(c_st.histogram), np.asarray(py_st.histogram), "stats histogram")


@requires_accel
@pytest.mark.parametrize(("image_type", "use_cal"), [(GRAY16, True), (GRAY8, False), (GRAY16, False)])
def test_stack_statistics_ordered_0_ulp(monkeypatch: pytest.MonkeyPatch, image_type, use_cal):
    rng = np.random.default_rng(1212)
    dtype = np.uint16 if image_type == GRAY16 else np.uint8
    planes = [rng.integers(0, np.iinfo(dtype).max + 1, size=(20, 25), dtype=dtype) for _ in range(3)]
    cal = None
    if use_cal:
        cal = calibration.Calibration()
        cal.bit_depth = 16
        cal.set_function(curve_fitter.POLY2, [-32768.0, 1.125, 2.5e-6], "unit")
    imp = ImagePlus("stk", planes, image_type=image_type, calibration=cal)

    c_st, py_st = _run_pair(monkeypatch, lambda: image_statistics.stack_statistics(imp))
    for attr in ("long_pixel_count", "mean", "std_dev", "mode", "dmode", "max_count", "min", "max"):
        assert getattr(c_st, attr) == getattr(py_st, attr), attr
    _assert_bit_identical(np.asarray(c_st.histogram), np.asarray(py_st.histogram), "stack hist")
    _assert_bit_identical(c_st.long_histogram, py_st.long_histogram, "stack long hist")


@requires_accel
def test_stats_histogram_ordered_direct_nan_and_binning():
    """Verify 0-ULP sequential double order directly with NaNs, float32/float64 c_table & binning."""
    rng = np.random.default_rng(1313)
    hist = rng.integers(0, 5000, size=1024, dtype=np.int64)
    hist[10] = 0
    for ct_dtype in (np.float32, np.float64):
        ctab = (rng.normal(0.0, 100.0, size=1024)).astype(ct_dtype)
        ctab[5] = np.nan
        ctab[10] = np.nan
        for skip_nan in (False, True):
            out_h_c = np.zeros(256, dtype=np.int64)
            out_h_py = np.zeros(256, dtype=np.int64)
            use_oh = None if skip_nan else out_h_c
            res_c = fijera_accel.stats_histogram_ordered(
                hist, 2, 1000, ctab, use_oh, 0.25, 2, skip_nan
            )
            # Exact Java sequential reference
            total = 0
            acc = 0.0
            acc2 = 0.0
            i_acc = 0.0
            max_c = 0
            mode_b = 0
            for i in range(2, 1001):
                c = int(hist[i])
                v = float(ctab[i])
                if skip_nan:
                    if c > 0 and not math.isnan(v):
                        total += c
                        acc += v * c
                        i_acc += i * c
                        acc2 += (v * v) * c
                        if c > max_c:
                            max_c = c
                            mode_b = i
                else:
                    if c > max_c:
                        max_c = c
                        mode_b = i
                    total += c
                    acc += v * c
                    acc2 += (v * v) * c
                    idx = int(0.25 * (i - 2))
                    if idx >= 256:
                        idx = 255
                    if idx >= 0:
                        out_h_py[idx] += c
            res_py = (total, acc, acc2, i_acc, max_c, mode_b)
            for cv, pv in zip(res_c, res_py, strict=True):
                if isinstance(cv, float) and math.isnan(cv):
                    assert math.isnan(pv)
                else:
                    assert cv == pv
            if not skip_nan:
                _assert_bit_identical(out_h_c, out_h_py, f"stats direct binning {ct_dtype}")

    # Empty range lo_i > hi_i must return all zeros safely.
    assert fijera_accel.stats_histogram_ordered(hist, 10, 5, None, None, 1.0, 0, False) == (
        0, 0.0, 0.0, 0.0, 0, 0
    )


# ---------------------------------------------------------------------------
# 14. Native C11 input validation (must raise ValueError, never crash)
# ---------------------------------------------------------------------------


@requires_accel_v2
@pytest.mark.parametrize("skip_nan", [False, True])
def test_histogram_count_overflow(skip_nan):
    limit = np.iinfo(np.int64).max
    hist = np.array([limit - 1, 1, 1], np.int64)
    stats = fijera_accel.stats_histogram_ordered
    assert stats(hist, 0, 1, None, None, 1.0, 0, skip_nan)[0] == limit
    with pytest.raises(OverflowError, match="histogram count"):
        stats(hist, 0, 2, None, None, 1.0, 0, skip_nan)
    if skip_nan:
        table = np.array([1.0, 2.0, np.nan], np.float32)
        assert stats(hist, 0, 2, table, None, 1.0, 0, True)[0] == limit


@requires_accel_v2
def test_histogram_bin_and_offset_bounds():
    stats = fijera_accel.stats_histogram_ordered
    limits = np.iinfo(np.int64)
    with pytest.raises(OverflowError):
        stats(np.array([limits.min, -1], np.int64), 0, 1, None, None, 1.0, 0, False)
    for start, count in ((limits.max, 1), (limits.min, -1)):
        out = np.array([start], np.int64)
        with pytest.raises(OverflowError):
            stats(np.array([count], np.int64), 0, 0, None, out, 1.0, 0, False)
        assert out[0] == start
    out = np.zeros(2, np.int64)
    stats(np.array([2, 3], np.int64), 0, 1, None, out, 1.0, -sys.maxsize - 1, False)
    assert out.tolist() == [0, 5]


@requires_accel_v2
def test_rank_cache_dimensions_and_large_row_displacement():
    # A three-row kernel on a narrow image keeps the cache small while the
    # initial row displacement times the padded width exceeds INT_MAX.
    height = 65540
    pixels = np.zeros(height, np.uint8)
    pixels[-3:] = [12, 30, 60]

    def apply_rank(radius):
        radii = np.array([-radius, -radius, 0, 0, radius, radius, 3, radius], np.int64)
        fijera_accel.rank_filter_2d(
            pixels, False, 1, height, 0, height - 2, 1, 2, radii,
            rank_filters.MEAN, 1.0, 0.0, 255.0, 0,
        )

    for radius in (1 << 29, np.iinfo(np.int64).max):
        with pytest.raises(ValueError):
            apply_rank(radius)
    apply_rank(16384)
    assert pixels[-2:].tolist() == [34, 50]


@requires_accel_v2
def test_parabola_stride_and_search_bounds():
    line = np.arange(12, dtype=np.float32)
    slide = fijera_accel.line_slide_parabola
    for stride in (sys.maxsize, -sys.maxsize - 1):
        with pytest.raises(IndexError):
            slide(line, 1, stride, 2, 0.1)
        # A one-point line never takes a step past the validated start.
        slide(line, 1, stride, 1, 0.1)
    with pytest.raises(IndexError):
        slide(line, 0, 1, 2**31 - 1, 0.1)
    forward = line[::-1].copy()
    edges = slide(line, 11, -1, 12, 0.1, 1.999, 2**31 - 1, True)
    assert edges == slide(forward, 0, 1, 12, 0.1, 1.999, 2**31 - 1, True)
    _assert_bit_identical(line[::-1], forward)


@requires_accel_v2
def test_jpeg_dc_difference_and_sampling_overflow():
    blocks = np.zeros((1, 2, 64), np.int64)
    tables = [(np.zeros(12, np.uint32), np.ones(12, np.uint8),
               np.zeros(256, np.uint32), np.ones(256, np.uint8))]
    encode = fijera_accel.jpeg_encode_scan
    with pytest.raises(OverflowError):
        encode([blocks], [(2, 1)], tables, 1, sys.maxsize)
    with pytest.raises(OverflowError):
        encode([blocks], [(1, 1)], tables, sys.maxsize, sys.maxsize)
    for previous, dc in ((1, -(2**63)), (-1, 2**63 - 1)):
        blocks[0, :, 0] = previous, dc
        with pytest.raises(ValueError, match="DCT coefficient"):
            encode([blocks], [(1, 1)], tables, 1, 2)


@requires_accel
def test_native_c11_validation_errors():
    with pytest.raises(ValueError):
        fijera_accel.edm_float(np.zeros((4, 4), dtype=np.uint16), np.zeros((4, 4), dtype=np.float32), 0, False)
    with pytest.raises(ValueError):
        fijera_accel.composite_render_u8([], [], [], 99, np.zeros((4, 4), dtype=np.uint32))
    with pytest.raises(ValueError):
        fijera_accel.convolve_float_2d(
            np.zeros((4, 4), dtype=np.float32),
            np.zeros((4, 4), dtype=np.float32),
            np.ones(4, dtype=np.float32),
            2,
            2,
            1.0,
            0,
            0,
            4,
            4,
        )
    with pytest.raises(ValueError):
        fijera_accel.fht_dfht3_rows(
            np.zeros((2, 6), dtype=np.float32),
            np.arange(6, dtype=np.int32),
            np.zeros(1, dtype=np.float32),
            np.zeros(1, dtype=np.float32),
            False,
        )
    with pytest.raises(ValueError):
        fijera_accel.jpeg_encode_scan([], [], [], 1, 1)


@requires_accel
def test_native_c11_bounds_overflow_and_aliasing_safety():
    """Adversarial OOB indices, negative dims, short buffers, and aliased buffers never crash."""
    # maxfinder zero-width / negative dims / out-of-range offsets / short pixel buffers
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_analyze_and_mark(
            np.zeros(0, np.float32), None, bytearray(0), np.array([0], np.int64),
            0, 0, False, False, False, 1.0, False, 0.0, False,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_analyze_and_mark(
            np.zeros(16, np.float32), None, bytearray(16), np.array([99999999], np.int64),
            4, 4, False, False, False, 1.0, False, 0.0, False,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_analyze_and_mark(
            np.zeros(1, np.float32), None, bytearray(1), np.array([0], np.int64),
            -1, -1, False, False, False, 1.0, False, 0.0, False,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_cleanup_maxima(
            bytearray(16), bytearray(16), np.array([99999999], np.int64), 4, 4
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_process_level(
            0, bytearray(1), np.zeros(256, np.uint8), 0, 1,
            np.array([0x00100010], np.int32), np.zeros(1, np.int32),
            100, 100, 0xFFFF, 0xFFFF0000, 16,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_process_level(
            99, bytearray(16), np.zeros(256, np.uint8), 0, 1,
            np.array([0], np.int32), np.zeros(1, np.int32), 4, 4, 3, 12, 2,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_process_level(
            0, bytearray(16), np.zeros(256, np.uint8), 0, 1,
            np.array([0x000F000F], np.int32), np.zeros(1, np.int32),
            4, 4, 0xFFFF, 0xFFFF0000, 16,
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_watershed_segment(
            bytearray(1), np.zeros(256, np.uint8), -1, -1, 1, 2, 1
        )
    with pytest.raises(ValueError):
        fijera_accel.maxfinder_cleanup_extra_lines(bytearray(1), -1, -1)

    # fht out-of-range bitrev
    with pytest.raises(ValueError):
        fijera_accel.fht_dfht3_rows(
            np.zeros((1, 4), np.float32),
            np.array([99999999, 0, 0, 0], np.int32),
            np.zeros(1, np.float32),
            np.zeros(1, np.float32),
            False,
        )

    # rank_filter_2d short buffer, bad ROI, bad RGB channel, inconsistent line_radii
    with pytest.raises(ValueError):
        fijera_accel.rank_filter_2d(
            np.zeros(1, np.uint8), False, 100, 100, 0, 0, 50, 50,
            np.array([0, 0, 1, 0], np.int32), 0, 1.0, 0.0, 255.0, 0,
        )
    with pytest.raises(ValueError):
        fijera_accel.rank_filter_2d(
            np.zeros(16, np.uint8), False, 4, 4, -2, -2, 10, 10,
            np.array([0, 0, 1, 0], np.int32), 0, 1.0, 0.0, 255.0, 0,
        )
    with pytest.raises(ValueError):
        fijera_accel.rank_filter_2d(
            np.zeros(16, np.uint32), True, 4, 4, 0, 0, 4, 4,
            np.array([0, 0, 1, 0], np.int32), 0, 1.0, 0.0, 255.0, 99,
        )
    with pytest.raises(ValueError):
        fijera_accel.rank_filter_2d(
            np.zeros(16, np.uint8), False, 4, 4, 0, 0, 4, 4,
            np.array([0, 0, 99, 0], np.int32), 0, 1.0, 0.0, 255.0, 0,
        )

    # jpeg_encode_scan dc_code shorter than dc_size + negative mcu dims
    blk = np.zeros((1, 1, 64), np.int64)
    blk[0, 0, 0] = 1 << 20
    with pytest.raises(ValueError):
        fijera_accel.jpeg_encode_scan(
            [blk], [(1, 1)],
            [(np.zeros(12, np.uint32), np.ones(30, np.uint8),
              np.zeros(256, np.uint32), np.ones(256, np.uint8))],
            1, 1,
        )
    with pytest.raises(ValueError):
        fijera_accel.jpeg_encode_scan(
            [blk], [(1, 1)],
            [(np.zeros(12, np.uint32), np.ones(12, np.uint8),
              np.zeros(256, np.uint32), np.ones(256, np.uint8))],
            -1, 1,
        )

    # filter1d_parabola bad direction
    with pytest.raises(ValueError):
        fijera_accel.filter1d_parabola(np.zeros(16, np.float32), 4, 4, 99, 0.1, 1.999, -3)

    # Buffer aliasing checks
    arr_f32 = np.arange(25, dtype=np.float32).reshape(5, 5)
    with pytest.raises(ValueError):
        fijera_accel.convolve_float_2d(
            arr_f32, arr_f32, np.ones(9, np.float32), 3, 3, 1.0, 0, 0, 5, 5
        )
    g_in = np.arange(16, dtype=np.float32).reshape(4, 4)
    g_ref = np.empty_like(g_in)
    k = np.array([0.5, 0.25], np.float32)
    ks = np.array([0.25, 0.0], np.float32)
    fijera_accel.gaussian_blur_lines(g_in, g_ref, k, ks, 0, 4)
    g_inplace = g_in.copy()
    fijera_accel.gaussian_blur_lines(g_inplace, g_inplace, k, ks, 0, 4)
    _assert_bit_identical(g_inplace, g_ref, "gaussian_blur_lines exact in-place")
    with pytest.raises(ValueError):
        fijera_accel.gaussian_blur_lines(g_in, g_in.T, k, ks, 0, 4)

    buf_u8 = np.full((6, 6), 255, np.uint8)
    with pytest.raises(ValueError):
        fijera_accel.binary_thin_pass(buf_u8[:5, :], buf_u8[1:, :], np.ones(256, np.uint8), 0)
    with pytest.raises(ValueError):
        fijera_accel.binary_thin_pass(
            np.zeros((4, 4), np.uint8), np.zeros((4, 4), np.uint8), np.ones(256, np.uint8), -1
        )

    h_alias = np.arange(1, 17, dtype=np.int64)
    with pytest.raises(ValueError):
        fijera_accel.stats_histogram_ordered(h_alias, 0, 15, None, h_alias, 2.0, 0, False)

    # NaN color on integer flood_fill must not invoke UB or crash
    ff_u8 = np.ones((4, 4), dtype=np.uint8)
    assert fijera_accel.flood_fill_4(ff_u8, 1, 1, float("nan")) is True
    assert int(ff_u8[0, 0]) == 0


@requires_accel
@pytest.mark.parametrize("image_type", [GRAY8, GRAY16, GRAY32, COLOR_RGB])
@pytest.mark.parametrize("radius", [0.0, 1.0, 3.0, 5.0])
def test_rank_filter_sliding_median_large_radii_and_edge_values(
    monkeypatch: pytest.MonkeyPatch, image_type, radius
):
    """Exercise sliding-window sorted median merge on duplicates, +/-Inf, -0.0, and 1-col ROIs."""
    rng = np.random.default_rng(707 + image_type * 17 + int(radius * 10))
    if image_type == GRAY8:
        arr = rng.integers(0, 16, size=(23, 27), dtype=np.uint8)  # heavy duplicates
    elif image_type == GRAY16:
        arr = rng.integers(0, 65536, size=(23, 27), dtype=np.uint16)
        arr[5:9, 5:9] = 12345  # plateau of exact duplicates
    elif image_type == COLOR_RGB:
        arr = (0xFF000000 | rng.integers(0, 1 << 24, size=(23, 27), dtype=np.uint32)).astype(
            np.uint32
        )
    else:
        arr = rng.normal(0.0, 50.0, size=(23, 27)).astype(np.float32)
        arr[3, 4] = np.float32(np.inf)
        arr[4, 5] = np.float32(-np.inf)
        arr[10:13, 10:13] = np.float32(7.5)  # duplicates
    for roi in (None, (4, 5, 1, 9), (6, 3, 13, 11)):
        c_out, py_out = _run_pair(
            monkeypatch,
            lambda a=arr, t=image_type, r=radius, ro=roi: rank_filters.rank(
                Plane(a.copy(), t), r, rank_filters.MEDIAN, roi=ro
            ).pixels,
        )
        _assert_bit_identical(c_out, py_out, f"sliding_median t={image_type} r={radius} roi={roi}")


@requires_accel
def test_multithreaded_gil_release_parity():
    """Concurrent execution across ThreadPoolExecutor must remain bit-identical across all kernels."""
    rng = np.random.default_rng(2026)
    u8 = rng.integers(0, 256, (48, 48), dtype=np.uint8)
    u16 = rng.integers(0, 65536, (48, 48), dtype=np.uint16)
    f32 = rng.normal(20.0, 15.0, (48, 48)).astype(np.float32)
    bin_img = np.where(u8 > 128, np.uint8(255), np.uint8(0))
    f_edm_ref = edm.EDM().make_float_edm(bin_img.copy(), 0, False)
    bi = jpeg_image_writer.BufferedImage(jpeg_image_writer.TYPE_BYTE_GRAY, u8.copy())
    comp_base = ImagePlus("c", [u16.copy(), u16.T.copy()], image_type=GRAY16)
    comp_base.set_dimensions(2, 1, 1)
    comp_img = composite_image.new_composite(comp_base, mode=composite_image.COMPOSITE)
    cal16 = calibration.Calibration()
    cal16.bit_depth = 16
    cal16.set_function(curve_fitter.POLY2, [1.0, 0.5, 1e-5], "u")

    def _run_all(_idx: int):
        j = jpeg_image_writer.write(bi, 85)
        e = edm.EDM().make_float_edm(bin_img.copy(), 0, False)
        mf = maximum_finder.MaximumFinder().find_maxima(
            f_edm_ref.copy(), 0.5, False, maximum_finder.NO_THRESHOLD,
            maximum_finder.SEGMENTED, False, True,
        )
        ff_a = bin_img.copy()
        flood_filler.FloodFiller(ff_a).fill8(0, 0, 127)
        sk = binary_processor.skeletonize(bin_img.copy(), 255)
        cr = composite_image.update_image(comp_img).copy()
        cv = convolver.Convolver().convolve_float(
            Plane(f32.copy(), GRAY32), np.ones(9, np.float32), 3, 3
        ).pixels
        gb = Plane(f32.copy(), GRAY32)
        gaussian_blur.GaussianBlur().blur_gaussian(gb, 2.0)
        rf = rank_filters.rank(Plane(f32.copy(), GRAY32), 3.0, rank_filters.MEDIAN).pixels
        bg = Plane(f32.copy(), GRAY32)
        bg = background_subtracter.rolling_ball_background(bg, 10.0, False, False, True, False, True)
        rt = image_processor.rotate(
            Plane(f32.copy(), GRAY32), 15.0, method=image_processor.BICUBIC
        ).pixels
        fh = fht.FHT(Plane(f32[:32, :32].copy(), GRAY32))
        fh.transform()
        st = image_statistics.get_statistics(Plane(u16.copy(), GRAY16), cal=cal16)
        return (
            j, e.tobytes(), mf.tobytes(), ff_a.tobytes(), sk.tobytes(), cr.tobytes(),
            cv.tobytes(), gb.pixels.tobytes(), rf.tobytes(), bg.pixels.tobytes(),
            rt.tobytes(), fh.pixels.tobytes(), (st.mean, st.std_dev, st.mode),
        )

    ref = _run_all(0)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_run_all, range(18)))
    for res in results:
        assert res == ref


def test_fijera_accel_sdist_packaging_metadata():
    """Verify sibling package manifest includes `_kernels.h` and excludes C sources from wheels."""
    pkg_root = Path(__file__).resolve().parents[1] / "packages" / "fijera-accel"
    manifest = (pkg_root / "MANIFEST.in").read_text(encoding="utf-8")
    assert "_kernels.h" in manifest
    assert "*.c" in manifest
    pyproject = (pkg_root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "0.2.0"' in pyproject
    assert "include-package-data = false" in pyproject
    setup_py = (pkg_root / "setup.py").read_text(encoding="utf-8")
    assert 'depends=["src/fijera_accel/_kernels.h"]' in setup_py


# ---------------------------------------------------------------------------
# 15. Graceful fallback when `fijera_accel` is unavailable (ALWAYS runs)
# ---------------------------------------------------------------------------


def test_graceful_fallback_when_fijera_accel_unavailable():
    """Simulate bare CI where `fijera_accel` cannot be imported and exercise all 13 modules."""
    script = """
import sys
import numpy as np

class _BlockAccel:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "fijera_accel" or fullname.startswith("fijera_accel."):
            raise ModuleNotFoundError("blocked for fallback test")
        return None

sys.meta_path.insert(0, _BlockAccel())

from pyfiji.ij1 import (
    background_subtracter,
    binary_processor,
    composite_image,
    convolver,
    edm,
    fht,
    flood_filler,
    gaussian_blur,
    image_plus,
    image_processor,
    image_statistics,
    jpeg_image_writer,
    maximum_finder,
    rank_filters,
)
from pyfiji.ij1.image_processor import Plane

mods = (
    background_subtracter, binary_processor, composite_image, convolver, edm, fht,
    flood_filler, gaussian_blur, image_processor, image_statistics, jpeg_image_writer,
    maximum_finder, rank_filters,
)
for m in mods:
    assert getattr(m, "_fijera_accel") is None, f"{m.__name__}._fijera_accel was not None"

# Smoke-run every wired entry point under pure-Python fallback.
bi = jpeg_image_writer.BufferedImage(
    jpeg_image_writer.TYPE_BYTE_GRAY, np.full((8, 8), 128, dtype=np.uint8)
)
assert jpeg_image_writer.write(bi, 75)[:2] == b"\\xff\\xd8"

e = edm.EDM().make_float_edm(np.array([[0, 255, 0], [255, 255, 255], [0, 255, 0]], dtype=np.uint8), 0, False)
assert abs(float(e[1, 1]) - 2.0**0.5) < 1e-6

mf = maximum_finder.MaximumFinder()
mf_mask = mf.find_maxima(e.copy(), 0.1, False, maximum_finder.NO_THRESHOLD, maximum_finder.SINGLE_POINTS, False, False)
assert int((mf_mask == 255).sum()) == 1

ff_arr = np.zeros((5, 5), dtype=np.uint8)
assert flood_filler.FloodFiller(ff_arr).fill(2, 2, 9) is True
assert int(ff_arr[0, 0]) == 9

sk = binary_processor.skeletonize(np.pad(np.full((5, 5), 255, dtype=np.uint8), 2), 255)
assert sk.dtype == np.uint8

imp = image_plus.ImagePlus("c", [np.full((4, 4), 10, dtype=np.uint8), np.full((4, 4), 20, dtype=np.uint8)], image_type=image_plus.GRAY8)
imp.set_dimensions(2, 1, 1)
comp = composite_image.new_composite(imp, mode=composite_image.COMPOSITE)
assert composite_image.update_image(comp).shape == (4, 4)

p32 = Plane(np.ones((6, 6), dtype=np.float32), image_plus.GRAY32)
convolver.Convolver().convolve_float(p32, np.ones(9, dtype=np.float32), 3, 3)
gaussian_blur.GaussianBlur().blur_gaussian(p32, 1.0)
rank_filters.rank(p32, 1.0, rank_filters.MEAN)
background_subtracter.rolling_ball_background(p32, 5.0, False, False, True, False, True)
image_processor.rotate(p32, 15.0, method=image_processor.BICUBIC)
f = fht.FHT(Plane(np.ones((8, 8), dtype=np.float32), image_plus.GRAY32))
f.transform()
st = image_statistics.get_statistics(Plane(np.arange(16, dtype=np.uint8).reshape(4, 4), image_plus.GRAY8))
assert st.pixel_count == 16
print("FALLBACK_OK")
"""
    env = os.environ.copy()
    env.pop("FIJERA_NO_ACCEL", None)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}"
    assert "FALLBACK_OK" in proc.stdout


def test_fijera_no_accel_env_override_always_works(monkeypatch: pytest.MonkeyPatch):
    """`FIJERA_NO_ACCEL=1` must run cleanly regardless of whether `fijera_accel` is installed."""
    monkeypatch.setenv("FIJERA_NO_ACCEL", "1")
    arr = np.pad(np.full((7, 7), 255, dtype=np.uint8), 2)
    out = edm.EDM().make_float_edm(arr, 0, False)
    assert out.shape == arr.shape and out[5, 5] == 4.0
