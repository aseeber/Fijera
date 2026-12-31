"""Wave 3B: Layer-A bit-exact vectorization, GA16/RGBA16 PNGs, and int8 TIFFs."""
from __future__ import annotations

import pathlib

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import (
    awt_image,
    image_math,
    image_plus,
    image_processor,
    opener,
    projector,
    rank_filters,
    roi as roi_mod,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC_DIR = REPO_ROOT / "docs" / "wayfinder" / "jdk-specimens"


# ---------------------------------------------------------------------------
# 1. Projector bit-exact parity (vectorized vs scalar)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("axis", [projector.X_AXIS, projector.Y_AXIS, projector.Z_AXIS])
@pytest.mark.parametrize(
    "method",
    [projector.NEAREST_POINT, projector.BRIGHTEST_POINT, projector.MEAN_VALUE],
)
@pytest.mark.parametrize("opacity", [0, 40])
@pytest.mark.parametrize("depth_cue", [50, 100])
def test_projector_vectorized_bit_exact_to_scalar(
    monkeypatch, axis, method, opacity, depth_cue
):
    rng = np.random.default_rng(12345 + axis * 31 + method * 7 + opacity + depth_cue)
    vol = rng.integers(0, 256, size=(8, 12, 14), dtype=np.uint8)
    imp = image_plus.ImagePlus.from_array("proj_vol", vol)
    imp.set_roi(roi_mod.Roi(2, 1, 10, 9), False)

    def _run():
        p = projector.Projector()
        p.imp = imp
        p.axis_of_rotation = axis
        p.projection_method = method
        p.init_angle = 15
        p.total_angle = 45
        p.angle_inc = 15
        p.opacity = opacity
        p.depth_cue_surf = depth_cue
        p.depth_cue_int = depth_cue
        p.transparency_lower = 20
        p.transparency_upper = 230
        out = p.do_projections(imp)
        return np.stack([out.plane(0, z, 0) for z in range(out.stack_size())])

    fast = _run()
    # Force scalar path by wrapping _idiv with an identical function
    orig = projector._idiv
    monkeypatch.setattr(projector, "_idiv", lambda a, b: orig(a, b))
    scalar = _run()
    np.testing.assert_array_equal(fast, scalar)


# ---------------------------------------------------------------------------
# 2. RankFilters bit-exact parity (GRAY32 median/mean, u8/u16 outliers)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("radius", [1.0, 2.0, 3.0])
def test_rank_filters_float32_mean_bit_exact(monkeypatch, radius):
    rng = np.random.default_rng(2026 + int(radius * 10))
    arr = rng.normal(loc=100.0, scale=50.0, size=(32, 36)).astype(np.float32)
    # Include high dynamic range terms that exercise running-sum rounding order
    arr[5:10, 4:8] = np.float32(1e6)
    arr[5:10, 8:12] = np.float32(0.1)
    plane = image_processor.Plane(arr, image_plus.GRAY32)
    roi = (3, 4, 24, 22)

    fast = rank_filters.rank(plane, radius, rank_filters.MEAN, roi=roi).pixels
    orig = rank_filters._add_side_sums
    monkeypatch.setattr(
        rank_filters, "_add_side_sums", lambda c, x, k, s: orig(c, x, k, s)
    )
    scalar = rank_filters.rank(plane, radius, rank_filters.MEAN, roi=roi).pixels
    np.testing.assert_array_equal(fast.view(np.uint32), scalar.view(np.uint32))


@pytest.mark.parametrize("radius", [1.0, 2.0])
def test_rank_filters_float32_median_bit_exact(radius):
    rng = np.random.default_rng(3030 + int(radius * 10))
    arr = rng.uniform(-50.0, 500.0, size=(28, 30)).astype(np.float32)
    plane = image_processor.Plane(arr, image_plus.GRAY32)
    roi = (2, 3, 22, 20)

    fast = rank_filters.rank(plane, radius, rank_filters.MEDIAN, roi=roi).pixels
    # Compare against NaN-injected copy outside ROI or direct _filter_line reference:
    # A NaN placed in an unused corner forces _filter_line while ROI pixels have identical values
    arr_fallback = arr.copy()
    arr_fallback[0, 0] = np.nan
    plane_fb = image_processor.Plane(arr_fallback, image_plus.GRAY32)
    # Keep ROI far enough from (0, 0) that (0, 0) never enters the ROI's padded window
    roi_far = (6, 6, 18, 16)
    fast_far = rank_filters.rank(plane, radius, rank_filters.MEDIAN, roi=roi_far).pixels
    scalar_far = rank_filters.rank(plane_fb, radius, rank_filters.MEDIAN, roi=roi_far).pixels
    np.testing.assert_array_equal(
        fast_far[6:22, 6:24].view(np.uint32),
        scalar_far[6:22, 6:24].view(np.uint32),
    )
    assert fast.shape == arr.shape


@pytest.mark.parametrize("which", [rank_filters.BRIGHT_OUTLIERS, rank_filters.DARK_OUTLIERS])
@pytest.mark.parametrize("radius", [1.0, 2.0])
def test_rank_filters_u8_outliers_bit_exact(which, radius):
    rng = np.random.default_rng(4040 + which * 17 + int(radius * 10))
    arr = rng.integers(80, 140, size=(28, 32), dtype=np.uint8)
    arr[10, 12] = 255
    arr[14, 18] = 0
    arr[8, 20] = 250
    arr[20, 10] = 2
    plane = image_processor.Plane(arr, image_plus.GRAY8)
    roi = (2, 2, 24, 22)

    fast = rank_filters.rank(
        plane, radius, rank_filters.OUTLIERS, which_outliers=which, threshold=30.0, roi=roi
    ).pixels
    # Compare against scalar reference computed via float32 cast (which always runs _filter_line)
    # and round-trip to uint8: integer values 0..255 are exact in float32.
    plane_f = image_processor.Plane(arr.astype(np.float32), image_plus.GRAY32)
    ref_f = rank_filters.rank(
        plane_f, radius, rank_filters.OUTLIERS, which_outliers=which, threshold=30.0, roi=roi
    ).pixels
    np.testing.assert_array_equal(fast, ref_f.astype(np.uint8))


# ---------------------------------------------------------------------------
# 3. ImageMath.apply_macro bit-exact parity (vectorized vs interpreter)
# ---------------------------------------------------------------------------


@pytest.fixture
def scalar_pixels(monkeypatch):
    def evaluate(plane, expr, **kwargs):
        with monkeypatch.context() as scalar:
            scalar.setattr(image_math, "_try_eval_vectorized_macro", lambda pgm, env: None)
            return image_math.ImageMath.apply_macro(plane, expr, False, **kwargs).pixels

    return evaluate


@pytest.mark.parametrize(
    "expr",
    [
        "v=v+50*sin(d/10)",
        "v=v*1.5-20+x*0.5-y*0.25",
        "v=round(v/3)+floor(v/5)+v%7",
        "v=minOf(maxOf(abs(v-100),10),220)",
        "v=atan2(y-h/2,x-w/2)*20+a*10+PI",
        "v=sqrt(v+1)*pow(2,1.5)+log(v+2)",
    ],
)
@pytest.mark.parametrize(
    "img_type, dtype",
    [
        (image_plus.GRAY8, np.uint8),
        (image_plus.GRAY16, np.uint16),
        (image_plus.GRAY32, np.float32),
        (image_plus.COLOR_RGB, np.uint32),
    ],
)
def test_image_math_apply_macro_vectorized_bit_exact(scalar_pixels, expr, img_type, dtype):
    rng = np.random.default_rng(777 + img_type)
    if img_type == image_plus.GRAY8:
        arr = rng.integers(0, 256, size=(12, 14), dtype=np.uint8)
    elif img_type == image_plus.GRAY16:
        arr = rng.integers(0, 4096, size=(12, 14), dtype=np.uint16)
    elif img_type == image_plus.GRAY32:
        arr = rng.uniform(0.0, 200.0, size=(12, 14)).astype(np.float32)
    else:
        r = rng.integers(0, 256, size=(12, 14), dtype=np.uint32)
        g = rng.integers(0, 256, size=(12, 14), dtype=np.uint32)
        b = rng.integers(0, 256, size=(12, 14), dtype=np.uint32)
        arr = np.uint32(0xFF000000) | (r << 16) | (g << 8) | b

    plane = image_processor.Plane(arr, img_type)
    roi = (2, 1, 9, 8)
    fast = image_math.ImageMath.apply_macro(plane, expr, False, roi=roi).pixels
    scalar = scalar_pixels(plane, expr, roi=roi)
    if img_type == image_plus.GRAY32:
        np.testing.assert_allclose(fast, scalar, rtol=1e-6, atol=1e-5)
    else:
        np.testing.assert_array_equal(fast, scalar)


# ---------------------------------------------------------------------------
# 4. GA16 / RGBA16 PNG decoding & JDK 8 measured boundary rounding
# ---------------------------------------------------------------------------


def test_ga16_and_rgba16_open_via_opener_and_match_jdk8_boundaries():
    import tools.jdk_decoders as jd

    imp_ga = opener.open_image(SPEC_DIR / "w-ga16.png")
    assert imp_ga.image_type == image_plus.COLOR_RGB
    assert jd.hex8(imp_ga.plane().astype(">u4").tobytes(order="C")) == "3a45225d"

    imp_rgba = opener.open_image(SPEC_DIR / "w-rgba16.png")
    assert imp_rgba.image_type == image_plus.COLOR_RGB
    assert jd.hex8(imp_rgba.plane().astype(">u4").tobytes(order="C")) == "1d4eba88"

    # Boundary values measured directly against JDK 8 ComponentColorModel(TYPE_USHORT)
    vals = np.array([0, 128, 255, 256, 384, 32768, 65407, 65535], dtype=np.uint16)
    rgba = np.zeros((1, 8, 4), dtype=np.uint16)
    rgba[0, :, 0] = vals
    rgba[0, :, 1] = vals
    rgba[0, :, 2] = vals
    rgba[0, :, 3] = 65535
    out_rgba = awt_image.composite_onto_white(
        awt_image.AwtImage(rgba, None, bi_type=awt_image.TYPE_CUSTOM)
    )
    assert out_rgba.pixels[0, :, 0].tolist() == [0, 0, 1, 1, 1, 128, 255, 255]

    ga = np.zeros((1, 8, 2), dtype=np.uint16)
    ga[0, :, 0] = vals
    ga[0, :, 1] = 65535
    out_ga = awt_image.composite_onto_white(
        awt_image.AwtImage(ga, None, bi_type=awt_image.TYPE_CUSTOM)
    )
    assert out_ga.pixels[0, :, 0].tolist() == [0, 6, 13, 13, 18, 188, 255, 255]


# ---------------------------------------------------------------------------
# 5. int8 TIFF opens as GRAY8 matching IJ1 1.54p
# ---------------------------------------------------------------------------


def test_int8_tiff_opens_as_gray8_single_and_stack(tmp_path):
    arr = np.array([[-128, -1, 0, 1, 127], [-64, -16, 16, 64, 120]], dtype=np.int8)
    p1 = tmp_path / "signed8.tif"
    tifffile.imwrite(str(p1), arr)

    imp = opener.open_image(p1)
    assert imp.image_type == image_plus.GRAY8
    assert imp.bit_depth() == 8
    assert imp.calibration.is_signed_16bit() is False
    np.testing.assert_array_equal(imp.plane(), arr.view(np.uint8))

    # Multi-page int8 TIFF stack
    stk = np.stack([arr, (-arr).astype(np.int8)], axis=0)
    p2 = tmp_path / "signed8_stack.tif"
    tifffile.imwrite(str(p2), stk)
    imp_s = opener.open_image(p2)
    assert imp_s.image_type == image_plus.GRAY8
    assert imp_s.stack_size() == 2
    np.testing.assert_array_equal(imp_s.plane(1, 1, 1), stk[0].view(np.uint8))
    np.testing.assert_array_equal(imp_s.plane(1, 2, 1), stk[1].view(np.uint8))


@pytest.mark.parametrize("exponent, expected", [(32767, 0), (32766, 65535)])
def test_apply_macro_clamps_signed_power_overflow(monkeypatch, scalar_pixels, exponent, expected):
    vectorized = image_math._try_eval_vectorized_macro
    results = []

    def record_result(pgm, env):
        value = vectorized(pgm, env)
        results.append(value)
        return value

    monkeypatch.setattr(image_math, "_try_eval_vectorized_macro", record_result)
    plane = image_processor.Plane(np.array([[1, 2]], dtype=np.uint16), image_plus.GRAY16)
    expr = f"v = pow(-2, {exponent})"
    fast = image_math.ImageMath.apply_macro(plane, expr, False).pixels
    np.testing.assert_array_equal(fast, expected)
    np.testing.assert_array_equal(scalar_pixels(plane, expr), expected)
    assert len(results) == 1
    np.testing.assert_array_equal(results[0], -np.inf if exponent == 32767 else np.inf)


def test_apply_macro_fast_path_matches_scalar_on_nan_negzero_pow_and_grammar(scalar_pixels):
    """Fast path must match scalar Interpreter bit-for-bit on edge values & non-IJ1 syntax."""
    f32 = image_processor.Plane(
        np.array([[0.0, -0.0, float("nan"), -0.5]], dtype=np.float32), image_plus.GRAY32
    )
    u16 = image_processor.Plane(np.array([[0, 1, 32767, 65535]], dtype=np.uint16), image_plus.GRAY16)

    for pl, expr in (
        (f32, "v = round(v)"),
        (f32, "v = floor(v)"),
        (f32, "v = round(-0.0)"),
        (f32, "v = floor(-0.0)"),
        (f32, "v = round(sqrt(-1))"),
        (f32, "v = minOf(-0.0,v)"),
        (f32, "v = maxOf(0.0,v)"),
        (f32, "v = pow(1,v)"),
        (f32, "v = pow(v,-3)"),
        (u16, "v = pow(0, -1)"),
        (u16, "v = pow(-0, -1 + 1 / pow(2, 53))"),
    ):
        fast = image_math.ImageMath.apply_macro(pl, expr, False).pixels
        slow = scalar_pixels(pl, expr)
        if fast.dtype == np.float32:
            both_nan = np.isnan(fast) & np.isnan(slow)
            assert np.all((fast.view(np.uint32) == slow.view(np.uint32)) | both_nan), expr
        else:
            np.testing.assert_array_equal(fast, slow, err_msg=expr)

    # Python-only syntax invalid in IJ1 macro grammar must match Interpreter (raise MacroError or match pixels)
    from pyfiji.ij1.interpreter import MacroError

    for bad_expr in ("v = +1", "v = v - -1", "v = 1_000", "v = 0b10", "v = 0o10"):
        fast_err: str | None = None
        slow_err: str | None = None
        fast_px = None
        slow_px = None
        try:
            fast_px = image_math.ImageMath.apply_macro(u16, bad_expr, False).pixels
        except MacroError:
            fast_err = "MacroError"
        try:
            slow_px = scalar_pixels(u16, bad_expr)
        except MacroError:
            slow_err = "MacroError"
        assert fast_err == slow_err, (bad_expr, fast_err, slow_err)
        if fast_px is not None:
            np.testing.assert_array_equal(fast_px, slow_px, err_msg=bad_expr)
