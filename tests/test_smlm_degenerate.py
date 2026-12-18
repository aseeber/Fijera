"""Pure-offline, zero-Qt degenerate-input tests for ``pyfiji.ext.smlm``."""

from __future__ import annotations

import dataclasses
import math
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.smlm import (
    Emitter,
    FRCResult,
    correct_smlm_drift,
    emitters_to_results_table,
    fit_gaussian_emitter_2d,
    fourier_ring_correlation,
    localize_emitters,
    merge_blinking_emitters,
    render_superres,
)


@pytest.fixture(autouse=True)
def _no_runtime_warnings():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        yield


def _em(frame=0, x=1.0, y=1.0, unc=0.1, photons=100.0, **kw) -> Emitter:
    return Emitter(
        frame=frame,
        x=x,
        y=y,
        photons=photons,
        background=1.0,
        sigma_x=1.2,
        sigma_y=1.2,
        uncertainty_xy=unc,
        snr=5.0,
        **kw,
    )


def _spot(size=9, cx=4.0, cy=4.0, sigma=1.3) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    return 5.0 + 200.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * sigma**2))


# --------------------------------------------------------------------------- dataclasses


def test_dataclass_defaults():
    em = _em()
    assert em.chi_squared == 0.0 and em.detections == 1
    assert dataclasses.is_dataclass(FRCResult)
    assert [f.name for f in dataclasses.fields(FRCResult)] == [
        "frequencies",
        "frc_curve",
        "smoothed_frc",
        "threshold",
        "resolution",
        "nyquist_resolution",
    ]


# --------------------------------------------------------------------------- fit_gaussian_emitter_2d


@pytest.mark.parametrize(
    "patch",
    [np.zeros(9), np.zeros((2, 5)), np.zeros((5, 2)), np.zeros((0, 0)), np.zeros((3, 3, 3))],
)
def test_fit_bad_patch_shape(patch):
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(patch)


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_fit_nonfinite_patch(bad):
    patch = _spot()
    patch[2, 2] = bad
    with pytest.raises(ValueError, match="non-finite"):
        fit_gaussian_emitter_2d(patch)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"initial_sigma": 0.0},
        {"initial_sigma": float("nan")},
        {"method": "bogus"},
        {"method": 3},
        {"pixel_size": -1.0},
        {"gain": 0.0},
        {"offset": float("inf")},
        {"max_iter": 0},
        {"frame": -1},
    ],
)
def test_fit_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(_spot(), **kwargs)


def test_fit_flat_patch_has_infinite_uncertainty():
    for method in ("lsq", "radial_symmetry"):
        em = fit_gaussian_emitter_2d(np.full((5, 5), 7.0), method=method)
        assert em.uncertainty_xy == math.inf
        assert isinstance(em, Emitter)


@pytest.mark.parametrize("method", ["lsq", "wlsq", "mle", "radial_symmetry", "LSQ"])
def test_fit_spot_all_methods(method):
    em = fit_gaussian_emitter_2d(_spot(), method=method, frame=3)
    assert em.frame == 3 and em.detections == 1
    assert abs(em.x - 4.0) < 0.5 and abs(em.y - 4.0) < 0.5
    assert math.isfinite(em.uncertainty_xy) and em.uncertainty_xy > 0.0


def test_fit_minimal_3x3_patch():
    em = fit_gaussian_emitter_2d(np.array([[0, 1, 0], [1, 9, 1], [0, 1, 0]], dtype=float))
    assert isinstance(em, Emitter)


# --------------------------------------------------------------------------- localize_emitters


@pytest.mark.parametrize(
    "data",
    [
        np.zeros((2, 2)),
        np.zeros((1, 1)),
        np.zeros((0, 0)),
        np.zeros((0, 5)),
        np.full((8, 8), 5.0),
        np.zeros((0, 8, 8)),
    ],
)
def test_localize_trivial_inputs_return_empty(data):
    assert localize_emitters(data) == []


def test_localize_nan_without_threshold_returns_empty():
    assert localize_emitters(np.full((8, 8), np.nan), threshold=None) == []


def test_localize_validation():
    with pytest.raises(ValueError):
        localize_emitters(np.zeros((1, 1, 4, 4)))
    with pytest.raises(ValueError):
        localize_emitters(np.zeros(4))
    for kwargs in (
        {"sigma_psf": 0.0},
        {"threshold": -1.0},
        {"threshold": float("nan")},
        {"threshold_factor": 0.0},
        {"fit_radius": 0},
        {"method": "x"},
        {"pixel_size": -2.0},
        {"gain": -1.0},
        {"offset": float("nan")},
    ):
        with pytest.raises(ValueError):
            localize_emitters(_spot(), **kwargs)


def test_localize_finds_spot_and_stack():
    img = np.zeros((16, 16))
    img += _spot(16, 7.3, 8.1)
    found = localize_emitters(img, pixel_size=1.0)
    assert len(found) == 1
    assert abs(found[0].x - 7.3) < 0.5 and abs(found[0].y - 8.1) < 0.5
    stack = np.stack([img, np.zeros((16, 16)), img])
    frames = [e.frame for e in localize_emitters(stack)]
    assert frames == [0, 2]


def test_localize_inf_pixels_no_warning():
    img = _spot(12, 6.0, 6.0)
    img[0, 0] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        try:
            out = localize_emitters(img, threshold=1.0)
        except ValueError:
            out = []
    assert isinstance(out, list)


# --------------------------------------------------------------------------- merge_blinking_emitters


def test_merge_validation_and_empty():
    with pytest.raises(ValueError):
        merge_blinking_emitters([], max_distance=-1.0)
    with pytest.raises(ValueError):
        merge_blinking_emitters([], max_distance=float("nan"))
    with pytest.raises(ValueError):
        merge_blinking_emitters([], max_off_frames=-1)
    assert merge_blinking_emitters([]) == []


def test_merge_infinite_uncertainty_preserved():
    ems = [_em(0, 1.0, 1.0, unc=float("inf")), _em(1, 1.1, 1.0, unc=float("inf"))]
    merged = merge_blinking_emitters(ems)
    assert len(merged) == 1
    assert math.isinf(merged[0].uncertainty_xy)
    assert merged[0].uncertainty_xy != 1e12
    assert merged[0].detections == 2


def test_merge_mixed_finite_and_inf_and_zero_photons():
    ems = [_em(0, 1.0, 1.0, unc=0.1, photons=0.0), _em(1, 1.0, 1.0, unc=float("inf"), photons=0.0)]
    merged = merge_blinking_emitters(ems)
    assert len(merged) == 1 and math.isinf(merged[0].uncertainty_xy)


def test_merge_finite_combines_and_separates():
    near = merge_blinking_emitters([_em(0, 1.0, 1.0, unc=0.2), _em(1, 1.0, 1.0, unc=0.2)])
    assert len(near) == 1
    assert near[0].uncertainty_xy == pytest.approx(0.2 / math.sqrt(2.0))
    far = merge_blinking_emitters([_em(0, 1.0, 1.0), _em(1, 50.0, 50.0), _em(9, 1.0, 1.0)])
    assert len(far) == 3
    single = merge_blinking_emitters([_em(4, 2.0, 3.0)])
    assert single[0].frame == 4 and single[0] is not None


def test_merge_equal_distance_and_off_frames():
    same_frame = merge_blinking_emitters([_em(0, 1.0, 1.0), _em(0, 1.1, 1.0)])
    assert len(same_frame) == 2
    gap = merge_blinking_emitters([_em(0), _em(2)], max_off_frames=0)
    assert len(gap) == 2
    gap_ok = merge_blinking_emitters([_em(0), _em(2)], max_off_frames=1)
    assert len(gap_ok) == 1


# --------------------------------------------------------------------------- correct_smlm_drift


def test_drift_validation():
    with pytest.raises(ValueError):
        correct_smlm_drift([_em()], n_bins=1)
    with pytest.raises(ValueError):
        correct_smlm_drift([_em()], pixel_size_hist=0.0)
    with pytest.raises(ValueError):
        correct_smlm_drift([_em()], max_shift=float("inf"))
    with pytest.raises(ValueError):
        correct_smlm_drift([_em(frame=-1)])


def test_drift_empty_single_frame_single_bin():
    out, drift = correct_smlm_drift([])
    assert out == [] and drift.shape == (0, 2)
    ems = [_em(3, 1.0, 1.0), _em(3, 2.0, 2.0)]
    out, drift = correct_smlm_drift(ems)
    assert drift.shape == (4, 2) and not drift.any()
    assert [e.x for e in out] == [1.0, 2.0] and out[0] is not ems[0]
    # two frames but only one bin requested-effective: n_bins=2 gives two bins, so use
    # a single non-empty bin via duplicated frame in a single group
    out2, drift2 = correct_smlm_drift([_em(0), _em(0)], n_bins=3)
    assert drift2.shape == (1, 2) and len(out2) == 2


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("attr", ["x", "y"])
def test_drift_nonfinite_coordinates_raise_value_error(bad, attr):
    ems = [_em(0, 1.0, 1.0), _em(1, 2.0, 2.0), _em(2, 3.0, 3.0)]
    ems[1] = dataclasses.replace(ems[1], **{attr: bad})
    with pytest.raises(ValueError, match="finite"):
        correct_smlm_drift(ems, n_bins=2)


def test_drift_recovers_known_shift():
    rng = np.random.default_rng(0)
    base = rng.uniform(2.0, 6.0, size=(12, 2))
    ems = [
        _em(f, float(bx) + 0.5 * f, float(by), unc=0.05)
        for f in range(4)
        for bx, by in base
    ]
    out, drift = correct_smlm_drift(ems, n_bins=4, pixel_size_hist=0.25, max_shift=3.0)
    assert drift.shape == (4, 2) and len(out) == len(ems)
    assert drift[0].tolist() == [0.0, 0.0]
    assert np.isfinite(drift).all()
    assert drift[3, 0] > drift[1, 0] > -0.1


# --------------------------------------------------------------------------- render_superres


def test_render_validation():
    with pytest.raises(ValueError):
        render_superres([])  # empty with shape=None
    with pytest.raises(ValueError):
        render_superres([_em()], pixel_size=0.0)
    with pytest.raises(ValueError):
        render_superres([_em()], mode="bogus")
    with pytest.raises(ValueError):
        render_superres([_em()], mode=3)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        render_superres([_em()], fixed_sigma=-1.0)
    with pytest.raises(ValueError):
        render_superres([_em()], shape=(0, 4))
    with pytest.raises(ValueError):
        render_superres([_em()], shape=(4,))  # type: ignore[arg-type]


@pytest.mark.parametrize("mode", ["histogram", "gaussian"])
def test_render_empty_with_explicit_shape_is_zeros(mode):
    out = render_superres([], shape=(4, 6), mode=mode)
    assert out.shape == (4, 6) and out.dtype == np.float32 and not out.any()


def test_render_histogram_and_gaussian_basic():
    ems = [_em(0, 0.25, 0.35), _em(0, 99.0, 99.0)]
    hist = render_superres(ems, shape=(10, 10), pixel_size=0.1, mode="histogram")
    assert hist.sum() == 1.0 and hist[3, 2] == 1.0
    gauss = render_superres(ems, shape=(20, 20), pixel_size=0.1, mode="GAUSSIAN")
    assert np.isfinite(gauss).all() and gauss.dtype == np.float32
    assert gauss.sum() == pytest.approx(1.0, rel=1e-3)
    auto = render_superres([_em(0, 0.5, 0.3)], pixel_size=0.1, mode="histogram")
    assert auto.shape == (4, 6)
    fixed = render_superres([_em(0, 1.0, 1.0)], shape=(30, 30), pixel_size=0.1, fixed_sigma=0.2)
    assert fixed.sum() == pytest.approx(1.0, rel=1e-3)


@pytest.mark.parametrize("unc", [float("inf"), 0.0, -1.0, float("nan")])
def test_render_gaussian_unusable_uncertainty_falls_back(unc):
    out = render_superres([_em(0, 1.0, 1.0, unc=unc)], shape=(20, 20), pixel_size=0.1)
    assert np.isfinite(out).all() and out.sum() > 0.0


def test_render_huge_uncertainty_is_finite_and_fast():
    out = render_superres([_em(0, 1.0, 1.0, unc=1e12)], shape=(6, 6), pixel_size=0.1)
    assert out.dtype == np.float32
    assert np.isfinite(out).all() and (out >= 0.0).all()
    # offscreen emitter with a huge kernel is simply skipped
    far = render_superres([_em(0, 1e9, 1e9, unc=1e12)], shape=(6, 6), pixel_size=0.1)
    assert np.isfinite(far).all() and (far >= 0.0).all()


def test_render_normal_kernel_stays_finite_and_normalised():
    out = render_superres([_em(0, 2.0, 2.0, unc=0.1)], shape=(40, 40), pixel_size=0.1)
    assert np.isfinite(out).all() and (out >= 0.0).all()
    assert out.sum() == pytest.approx(1.0, rel=1e-3)
    # boundary kernel just under the analytic-normalisation threshold
    edge = render_superres([_em(0, 1.0, 1.0, unc=400.0)], shape=(4, 4), pixel_size=0.1)
    assert np.isfinite(edge).all() and (edge >= 0.0).all()


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("mode", ["histogram", "gaussian"])
@pytest.mark.parametrize("explicit_shape", [False, True])
@pytest.mark.parametrize("attr", ["x", "y"])
def test_render_nonfinite_coordinates_raise_value_error(bad, mode, explicit_shape, attr):
    em = dataclasses.replace(_em(), **{attr: bad})
    shape = (8, 8) if explicit_shape else None
    with pytest.raises(ValueError, match="finite"):
        render_superres([_em(), em], shape=shape, mode=mode)


# --------------------------------------------------------------------------- fourier_ring_correlation


def test_frc_validation():
    img = np.ones((8, 8))
    with pytest.raises(ValueError):
        fourier_ring_correlation(img)  # array without source_b
    with pytest.raises(ValueError):
        fourier_ring_correlation([_em()])  # < 2 emitters
    with pytest.raises(ValueError):
        fourier_ring_correlation([])
    with pytest.raises(ValueError):
        fourier_ring_correlation(np.ones((3, 3)), np.ones((3, 3)))  # < 4x4
    with pytest.raises(ValueError):
        fourier_ring_correlation(np.ones((8, 8)), np.ones((8, 9)))
    with pytest.raises(ValueError):
        fourier_ring_correlation(np.ones(8), np.ones(8))
    with pytest.raises(ValueError):
        fourier_ring_correlation(img, [_em()])  # mixed types
    with pytest.raises(ValueError):
        fourier_ring_correlation([_em()], img)
    with pytest.raises(ValueError):
        fourier_ring_correlation([_em()], [])
    with pytest.raises(ValueError):
        fourier_ring_correlation(img, img, pixel_size=0.0)
    for thr in ("bogus", 0.0, 1.0, float("nan"), "2"):
        with pytest.raises(ValueError):
            fourier_ring_correlation(img, img, threshold=thr)


def test_frc_all_zero_images_resolution_inf():
    res = fourier_ring_correlation(np.zeros((8, 8)), np.zeros((8, 8)))
    assert isinstance(res, FRCResult)
    assert res.resolution == math.inf
    assert not res.frc_curve.any()
    assert res.threshold == pytest.approx(1.0 / 7.0)


def test_frc_identical_halves_reach_nyquist():
    rng = np.random.default_rng(1)
    img = rng.random((16, 16))
    res = fourier_ring_correlation(img, img.copy(), pixel_size=0.5, threshold=0.5)
    assert res.resolution == pytest.approx(res.nyquist_resolution)
    assert res.frc_curve == pytest.approx(np.ones_like(res.frc_curve))
    assert res.frequencies.shape == res.smoothed_frc.shape == (8,)


def test_frc_uncorrelated_images_cross_threshold():
    rng = np.random.default_rng(2)
    a = rng.random((16, 16))
    b = rng.random((16, 16))
    res = fourier_ring_correlation(a, b, threshold="0.2")
    assert res.resolution >= res.nyquist_resolution


def test_frc_from_emitters_paths():
    rng = np.random.default_rng(3)
    ems = [_em(i, float(rng.uniform(0, 1)), float(rng.uniform(0, 1))) for i in range(12)]
    one = fourier_ring_correlation(ems, pixel_size=0.1, seed=5)
    two = fourier_ring_correlation(ems[:6], ems[6:], pixel_size=0.1)
    assert one.frequencies.shape == two.frequencies.shape
    tiny = fourier_ring_correlation([_em(0, 0.0, 0.0), _em(1, 0.0, 0.0)], pixel_size=1.0)
    assert tiny.frequencies.shape == (4,)


def test_frc_inf_values_no_warning():
    a = np.ones((8, 8))
    a[2, 2] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        res = fourier_ring_correlation(a, np.ones((8, 8)))
    assert isinstance(res, FRCResult)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        fourier_ring_correlation(a, a.copy())


# --------------------------------------------------------------------------- emitters_to_results_table


def test_results_table_export():
    rt = emitters_to_results_table([])
    assert rt.size() == 0 and rt.title == "Results"
    rt = emitters_to_results_table([_em(2, 3.0, 4.0, unc=0.5), _em(5, 6.0, 7.0)])
    assert rt.size() == 2
    assert rt.get_value("frame", 0) == 2.0
    assert rt.get_value("x", 1) == 6.0
    assert rt.get_value("uncertainty_xy", 0) == 0.5
    assert rt.get_value("detections", 0) == 1.0


# --------------------------------------------------------------------------- zero-Qt


def test_smlm_import_is_zero_qt():
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ext import smlm as s\n"
        "assert s.localize_emitters(np.zeros((2, 2))) == []\n"
        "assert not s.render_superres([], shape=(2, 2)).any()\n"
        "assert s.correct_smlm_drift([])[0] == []\n"
        "for m in ('PySide6', 'shiboken6', 'pyfiji.ui'):\n"
        "    assert m not in sys.modules, m\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"
