"""Vectorized `compute_msd` matches the original scalar per-pair loop."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ext.tracking import Spot, Track, _spot_dist_sq, compute_msd


def _oracle(track, max_lag=None, dt=1.0, pixel_size=1.0):
    """The pre-vectorization scalar implementation, kept verbatim as the oracle."""
    dt_val = float(dt)
    px_val = float(pixel_size)
    if not math.isfinite(dt_val) or dt_val <= 0.0:
        raise ValueError("dt")
    if not math.isfinite(px_val) or px_val <= 0.0:
        raise ValueError("pixel_size")
    spots = sorted(track.spots, key=lambda s: s.frame)
    n = len(spots)
    empty = (np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64))
    if n < 2:
        return empty
    duration = int(spots[-1].frame - spots[0].frame)
    if max_lag is None:
        max_lag_int = duration
    else:
        max_lag_int = int(max_lag)
        if max_lag_int < 0:
            raise ValueError("max_lag")
    if max_lag_int < 1 or duration < 1:
        return empty
    px_sq = px_val * px_val
    buckets: dict[int, list[float]] = {}
    for i in range(n - 1):
        si = spots[i]
        for j in range(i + 1, n):
            sj = spots[j]
            lag = int(sj.frame - si.frame)
            if lag <= 0:
                continue
            if lag > max_lag_int:
                break
            buckets.setdefault(lag, []).append(_spot_dist_sq(si, sj) * px_sq)
    if not buckets:
        return empty
    ks = sorted(buckets)
    return (
        np.array([k * dt_val for k in ks], dtype=np.float64),
        np.array([float(np.mean(buckets[k])) for k in ks], dtype=np.float64),
    )


def _track(spots):
    return Track(
        id=1, spots=list(spots), duration=0, displacement=0.0,
        total_distance=0.0, mean_speed=0.0, max_speed=0.0, confinement_ratio=0.0,
    )


def _random_spots(rng, n, three_d, frames=None):
    if frames is None:
        frames = np.cumsum(rng.integers(1, 4, size=n))
    return [
        Spot(
            id=i, frame=frames[i], y=float(rng.normal() * 5), x=float(rng.normal() * 5),
            z=float(rng.normal() * 3) if three_d else 0.0,
        )
        for i in range(n)
    ]


def _same(trk, **kw):
    got_l, got_m = compute_msd(trk, **kw)
    exp_l, exp_m = _oracle(trk, **kw)
    assert got_l.dtype == np.float64 and got_m.dtype == np.float64
    assert np.array_equal(got_l, exp_l)
    np.testing.assert_allclose(got_m, exp_m, rtol=1e-12, atol=0.0)
    return got_l, got_m


@pytest.mark.parametrize("three_d", [False, True])
@pytest.mark.parametrize("max_lag", [None, 0, 1, 3, 10, 10_000])
def test_random_tracks_match_oracle(three_d, max_lag):
    rng = np.random.default_rng(7)
    for n in (2, 5, 40, 120):
        spots = _random_spots(rng, n, three_d)
        _same(_track(spots), max_lag=max_lag, dt=0.25, pixel_size=0.16)


def test_unsorted_input_and_gaps():
    rng = np.random.default_rng(11)
    spots = _random_spots(rng, 60, True, frames=np.sort(rng.choice(500, 60, replace=False)))
    rng.shuffle(spots)
    _same(_track(spots), max_lag=25, dt=2.0, pixel_size=0.5)
    _same(_track(spots))


def test_duplicate_frames_inside_track():
    rng = np.random.default_rng(3)
    frames = rng.integers(0, 12, size=50)
    _same(_track(_random_spots(rng, 50, True, frames=frames)), max_lag=6)


def test_degenerate_tracks():
    for trk in (
        _track([]),
        _track([Spot(0, 4, 1.0, 2.0)]),
        _track([Spot(0, 4, 1.0, 2.0), Spot(1, 4, 3.0, 4.0)]),
    ):
        lags, msd = _same(trk)
        assert lags.size == 0 and msd.size == 0
        assert lags.dtype == np.float64 and msd.dtype == np.float64


def test_known_values_2d():
    trk = _track([Spot(0, 0, 0.0, 0.0), Spot(1, 1, 0.0, 3.0), Spot(2, 2, 4.0, 3.0)])
    lags, msd = compute_msd(trk, dt=2.0, pixel_size=2.0)
    assert np.array_equal(lags, [2.0, 4.0])
    np.testing.assert_allclose(msd, [(9 + 16) / 2 * 4, 25 * 4], rtol=1e-12, atol=0.0)


def test_known_values_3d():
    trk = _track([Spot(0, 0, 0.0, 0.0, z=0.0), Spot(1, 1, 0.0, 0.0, z=2.0)])
    lags, msd = compute_msd(trk)
    assert np.array_equal(lags, [1.0])
    np.testing.assert_allclose(msd, [4.0], rtol=1e-12, atol=0.0)


@pytest.mark.parametrize("max_lag", [None, 0, 1, 2, 3, 4, 5])
def test_float_frames(max_lag):
    frames = [0.5, 1.7, 2.6, 3.55, 4.4, 5.0]
    rng = np.random.default_rng(5)
    _same(_track(_random_spots(rng, len(frames), True, frames=frames)), max_lag=max_lag)


def test_float_frame_boundary_truncation():
    # 3.9 - 0.0 truncates to 3, so max_lag=3 includes it; 4.0 truncates to 4 and is excluded.
    inside = _track([Spot(0, 0.0, 0.0, 0.0), Spot(1, 3.9, 0.0, 2.0)])
    lags, msd = _same(inside, max_lag=3)
    assert np.array_equal(lags, [3.0])
    np.testing.assert_allclose(msd, [4.0], rtol=1e-12, atol=0.0)
    outside = _track([Spot(0, 0.0, 0.0, 0.0), Spot(1, 4.0, 0.0, 2.0)])
    lags, _ = _same(outside, max_lag=3)
    assert lags.size == 0
    # difference truncation, not per-frame truncation: 2.9 - 1.5 = 1.4 -> lag 1 (not 2 - 1).
    mixed = _track([Spot(0, 1.5, 0.0, 0.0), Spot(1, 2.9, 0.0, 1.0)])
    lags, _ = _same(mixed)
    assert np.array_equal(lags, [1.0])
    # sub-unit difference truncates to lag 0 and is skipped.
    tiny = _track([Spot(0, 1.2, 0.0, 0.0), Spot(1, 1.9, 0.0, 1.0), Spot(2, 3.0, 0.0, 2.0)])
    _same(tiny)
    _same(tiny, max_lag=1)


def test_max_lag_beyond_duration_is_bounded():
    trk = _track([Spot(0, 0, 0.0, 0.0), Spot(1, 2, 0.0, 1.0)])
    lags, _ = _same(trk, max_lag=10**12)
    assert np.array_equal(lags, [2.0])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"dt": 0.0},
        {"dt": -1.0},
        {"dt": float("nan")},
        {"pixel_size": 0.0},
        {"pixel_size": -2.0},
        {"pixel_size": float("inf")},
        {"max_lag": -1},
    ],
)
def test_validation_errors(kwargs):
    trk = _track([Spot(0, 0, 0.0, 0.0), Spot(1, 1, 1.0, 1.0)])
    with pytest.raises(ValueError):
        compute_msd(trk, **kwargs)
    with pytest.raises(ValueError):
        _oracle(trk, **kwargs)


@pytest.mark.parametrize("span", [999_999, 1_000_000, 1_000_001])
def test_dense_sparse_boundary_matches_oracle(span):
    # n_bins = span + 1: span 999_999 (n_bins=1_000_000) is dense; 1_000_000+ are sparse.
    rng = np.random.default_rng(span)
    frames = [0, 3, 3, 1000, span // 2, span - 1, span]
    trk = _track(_random_spots(rng, len(frames), True, frames=frames))
    _same(trk, dt=0.25, pixel_size=2.0)
    _same(trk, max_lag=1000)


def test_huge_span_track_matches_oracle():
    rng = np.random.default_rng(13)
    trk = _track(_random_spots(rng, 3, True, frames=[0, 5, 50_000_000]))
    lags, _ = _same(trk, dt=0.25, pixel_size=2.0)
    assert np.array_equal(lags, np.array([5, 49_999_995, 50_000_000]) * 0.25)
    lags, _ = _same(trk, max_lag=10, dt=0.25, pixel_size=2.0)
    assert np.array_equal(lags, [1.25])
    lags, _ = _same(trk, max_lag=4, dt=0.25, pixel_size=2.0)
    assert lags.size == 0 and lags.dtype == np.float64
