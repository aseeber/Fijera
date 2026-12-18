"""Degenerate-input contracts for `pyfiji.ext.deconvolution` (observed behavior)."""
from __future__ import annotations

import os
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext import deconvolution as d

_PSF = d.gaussian_psf((3, 3), 0.8)
_IMG = np.arange(36, dtype=np.float64).reshape(6, 6) + 1.0


def test_import_does_not_load_pyside6():
    code = (
        "import sys; import pyfiji.ext.deconvolution; "
        "bad = [m for m in sys.modules if m.startswith('PySide6')]; "
        "sys.exit(1 if bad else 0)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


@pytest.mark.parametrize(
    "fn", [d.convolve_fft, d.deconvolve_rl, d.deconvolve_wiener]
)
def test_empty_image_and_empty_psf_raise(fn):
    with pytest.raises(ValueError, match="zero-sized"):
        fn(np.empty((0, 0)), _PSF)
    with pytest.raises(ValueError, match="zero-sized"):
        fn(_IMG, np.empty((0, 0)))


@pytest.mark.parametrize(
    "fn", [d.convolve_fft, d.deconvolve_rl, d.deconvolve_wiener]
)
def test_wrong_ndim_raises(fn):
    with pytest.raises(ValueError, match="2-D or 3-D"):
        fn(np.ones(5), np.ones(3))
    with pytest.raises(ValueError, match="2-D or 3-D"):
        fn(np.ones((2, 2, 2, 2)), np.ones((1, 1, 1, 1)))
    with pytest.raises(ValueError, match="must match image ndim"):
        fn(_IMG, np.ones(3))
    with pytest.raises(ValueError, match="must match image ndim"):
        fn(_IMG, np.ones((3, 3, 3)))


def test_bad_boundary_raises():
    for fn in (d.convolve_fft, d.deconvolve_rl, d.deconvolve_wiener):
        with pytest.raises(ValueError):
            fn(_IMG, _PSF, boundary="nope")


def test_single_pixel_image_and_psf():
    one = np.array([[5.0]])
    delta = np.array([[1.0]])
    assert d.convolve_fft(one, delta).tolist() == [[pytest.approx(5.0)]]
    assert d.deconvolve_rl(one, delta, iterations=3).tolist() == [[pytest.approx(5.0)]]
    assert d.deconvolve_wiener(one, delta, balance=0.0).tolist() == [[pytest.approx(5.0)]]
    out = d.convolve_fft(one, _PSF)
    assert out.shape == (1, 1)
    assert out[0, 0] == pytest.approx(5.0)


def test_single_pixel_gaussian_psf_is_delta():
    psf = d.gaussian_psf((1, 1), 1.0)
    assert psf.shape == (1, 1)
    assert psf[0, 0] == pytest.approx(1.0)


def test_zero_image_returns_zeros():
    z = np.zeros((6, 6))
    assert not d.convolve_fft(z, _PSF).any()
    rl = d.deconvolve_rl(z, _PSF)
    assert rl.shape == z.shape and not rl.any()
    assert not d.deconvolve_wiener(z, _PSF).any()


def test_zero_psf_raises_for_deconvolution_but_zeroes_convolution():
    zero = np.zeros((3, 3))
    assert not d.convolve_fft(_IMG, zero).any()
    with pytest.raises(ValueError, match="psf sum must be > 0"):
        d.deconvolve_rl(_IMG, zero)
    with pytest.raises(ValueError, match="psf sum must be > 0"):
        d.deconvolve_wiener(_IMG, zero)


def test_negative_sum_psf_raises():
    with pytest.raises(ValueError, match="psf sum must be > 0"):
        d.deconvolve_rl(_IMG, -np.ones((3, 3)))


def test_nonfinite_psf_raises_in_deconvolution():
    for bad in (np.nan, np.inf, -np.inf):
        psf = np.ones((3, 3))
        psf[1, 1] = bad
        with pytest.raises(ValueError, match="non-finite"):
            d.deconvolve_rl(_IMG, psf)
        with pytest.raises(ValueError, match="non-finite"):
            d.deconvolve_wiener(_IMG, psf)


def test_nan_inf_image_propagates_without_raising():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for bad in (np.nan, np.inf, -np.inf):
            img = _IMG.copy()
            img[2, 2] = bad
            assert not np.isfinite(d.convolve_fft(img, _PSF)).all()
            assert not np.isfinite(d.deconvolve_wiener(img, _PSF)).all()
            assert d.deconvolve_rl(img, _PSF, iterations=2).shape == img.shape


def test_nan_image_rl_zero_iterations_clips_to_input():
    img = _IMG.copy()
    img[0, 0] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = d.deconvolve_rl(img, _PSF, iterations=0, clip_nonneg=False)
    assert np.isnan(out[0, 0])
    assert np.array_equal(out[1:], img[1:])


def test_rl_zero_iterations_returns_input_copy():
    out = d.deconvolve_rl(_IMG, _PSF, iterations=0)
    assert np.array_equal(out, _IMG)
    assert out is not _IMG


def test_rl_negative_iterations_raises():
    with pytest.raises(ValueError, match="iterations must be >= 0"):
        d.deconvolve_rl(_IMG, _PSF, iterations=-1)


def test_rl_negative_nan_damping_and_tv_raise():
    for bad in (-0.1, np.nan, np.inf):
        with pytest.raises(ValueError, match="damping"):
            d.deconvolve_rl(_IMG, _PSF, damping=bad)
        with pytest.raises(ValueError, match="tv_weight"):
            d.deconvolve_rl(_IMG, _PSF, tv_weight=bad)


def test_wiener_bad_balance_raises_and_zero_balance_is_finite():
    for bad in (-1.0, np.nan, np.inf):
        with pytest.raises(ValueError, match="balance"):
            d.deconvolve_wiener(_IMG, _PSF, balance=bad)
    out = d.deconvolve_wiener(_IMG, _PSF, balance=0.0)
    assert out.shape == _IMG.shape
    assert np.isfinite(out).all()


def test_gaussian_psf_bad_arguments():
    with pytest.raises(ValueError, match="2-D or 3-D"):
        d.gaussian_psf((5,), 1.0)
    with pytest.raises(ValueError, match="> 0"):
        d.gaussian_psf((0, 3), 1.0)
    with pytest.raises(ValueError, match="> 0"):
        d.gaussian_psf((-3, 3), 1.0)
    with pytest.raises(ValueError, match="does not match"):
        d.gaussian_psf((3, 3), (1.0, 1.0, 1.0))
    for bad in (-1.0, np.nan, np.inf):
        with pytest.raises(ValueError, match="finite and >= 0"):
            d.gaussian_psf((3, 3), bad)


def test_gaussian_psf_zero_sigma_is_delta():
    psf = d.gaussian_psf((5, 5), 0.0)
    assert psf[2, 2] == pytest.approx(1.0)
    assert psf.sum() == pytest.approx(1.0)


def test_psf_larger_than_image_still_works():
    big = d.gaussian_psf((9, 9), 1.5)
    small = np.ones((2, 2))
    for boundary in ("reflect", "wrap", "constant"):
        out = d.convolve_fft(small, big, boundary=boundary)
        assert out.shape == (2, 2)
        assert np.isfinite(out).all()
