"""Comprehensive tests for `pyfiji.ext.tracking` (Batch 38 Brief B38-2)."""
from __future__ import annotations

import csv
import itertools
import math
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ext.tracking import (
    Spot,
    Track,
    _hungarian_rectangular,
    compute_msd,
    detect_spots,
    export_trackmate_xml,
    export_tracks_csv,
    link_tracks,
    track_spots,
    tracks_to_results_table,
)
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable


def _render_gaussian_spots_2d(
    shape: tuple[int, int],
    centers: list[tuple[float, float, float]],
    sigma: float = 1.5,
) -> np.ndarray:
    """Render `(y, x, amplitude)` 2D Gaussian spots into a float64 image."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]]
    img = np.zeros(shape, dtype=np.float64)
    denom = 2.0 * sigma * sigma
    for cy, cx, amp in centers:
        img += amp * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / denom)
    return img


def _render_gaussian_spots_3d(
    shape: tuple[int, int, int],
    centers: list[tuple[float, float, float, float]],
    sigma: float = 1.4,
) -> np.ndarray:
    """Render `(z, y, x, amplitude)` 3D Gaussian spots into a float64 volume."""
    zz, yy, xx = np.mgrid[0 : shape[0], 0 : shape[1], 0 : shape[2]]
    vol = np.zeros(shape, dtype=np.float64)
    denom = 2.0 * sigma * sigma
    for cz, cy, cx, amp in centers:
        vol += amp * np.exp(
            -((zz - cz) ** 2 + (yy - cy) ** 2 + (xx - cx) ** 2) / denom
        )
    return vol


def test_display_free_import_without_pyside6():
    """Importing `pyfiji.ext.tracking` in a fresh process must not import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import pyfiji.ext.tracking as trk; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
        "assert hasattr(trk, 'detect_spots') and hasattr(trk, 'link_tracks')"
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


@pytest.mark.parametrize("method", ["log", "dog"])
def test_detect_spots_2d_subpixel_precision(method: str):
    """2D synthetic Gaussian spots localize within < 0.25 px error for LoG and DoG."""
    true_centers = [
        (12.37, 15.82, 120.0),
        (28.64, 34.19, 95.0),
        (41.15, 19.44, 150.0),
    ]
    img = _render_gaussian_spots_2d((56, 56), true_centers, sigma=1.5)

    spots = detect_spots(img, radius=2.2, threshold=1.0, method=method, subpixel=True)
    assert len(spots) == len(true_centers)

    # Match each detected spot to nearest ground-truth center
    for cy, cx, amp in true_centers:
        nearest = min(spots, key=lambda s: math.hypot(s.y - cy, s.x - cx))
        err = math.hypot(nearest.y - cy, nearest.x - cx)
        assert err < 0.25, f"Subpixel error {err:.4f} >= 0.25 for ({cy}, {cx})"
        assert nearest.frame == 0
        assert nearest.z == 0.0
        assert nearest.quality > 0.0
        assert nearest.intensity > 0.7 * amp

    # Integer-only localization stays on grid
    int_spots = detect_spots(
        img, radius=2.2, threshold=1.0, method=method, subpixel=False
    )
    assert len(int_spots) == len(true_centers)
    for sp in int_spots:
        assert sp.y == float(round(sp.y))
        assert sp.x == float(round(sp.x))


@pytest.mark.parametrize("method", ["log", "dog"])
def test_detect_spots_3d_subpixel_precision(method: str):
    """3D synthetic Gaussian spots localize within < 0.25 px error in Z, Y, X."""
    true_centers = [
        (7.32, 11.74, 14.21, 130.0),
        (13.68, 20.28, 22.85, 110.0),
    ]
    vol = _render_gaussian_spots_3d((22, 32, 34), true_centers, sigma=1.4)

    spots = detect_spots(
        vol, radius=2.4, threshold=1.0, method=method, subpixel=True, is_3d=True
    )
    assert len(spots) == len(true_centers)
    for cz, cy, cx, _amp in true_centers:
        nearest = min(
            spots,
            key=lambda s: math.sqrt((s.z - cz) ** 2 + (s.y - cy) ** 2 + (s.x - cx) ** 2),
        )
        err = math.sqrt(
            (nearest.z - cz) ** 2 + (nearest.y - cy) ** 2 + (nearest.x - cx) ** 2
        )
        assert err < 0.25, f"3D subpixel error {err:.4f} >= 0.25"
        assert nearest.frame == 0
        assert nearest.quality > 0.0


def test_detect_spots_nms_min_separation_threshold_and_edge_cases():
    """Thresholding, min_separation suppression, flat images, and input validation."""
    img = _render_gaussian_spots_2d(
        (40, 40),
        [(15.0, 15.0, 100.0), (15.0, 19.0, 60.0), (30.0, 30.0, 15.0)],
        sigma=1.2,
    )
    # Tight min_separation keeps close pair; wide min_separation suppresses dimmer neighbor
    close_spots = detect_spots(img, radius=1.8, threshold=1.0, min_separation=2.0)
    assert len(close_spots) == 3

    suppressed = detect_spots(img, radius=1.8, threshold=1.0, min_separation=6.0)
    assert len(suppressed) == 2
    assert all(math.hypot(s.y - 15.0, s.x - 19.0) > 1.0 for s in suppressed)

    # High threshold filters out dim spot at (30, 30)
    bright_only = detect_spots(img, radius=1.8, threshold=15.0, min_separation=2.0)
    assert len(bright_only) == 2

    # Constant / empty images produce zero spots
    assert detect_spots(np.zeros((20, 20), dtype=np.float64)) == []
    assert detect_spots(np.full((16, 16), 42.0, dtype=np.float64)) == []
    assert detect_spots(np.zeros((0, 10), dtype=np.float64)) == []

    # Validation errors
    with pytest.raises(ValueError):
        detect_spots(img, radius=0.0)
    with pytest.raises(ValueError):
        detect_spots(img, threshold=-1.0)
    with pytest.raises(ValueError):
        detect_spots(img, method="unknown")
    with pytest.raises(ValueError):
        detect_spots(np.zeros((2, 2, 2, 2, 2)))


@pytest.mark.parametrize("side", [8, 9])
@pytest.mark.parametrize("is_3d", [False, True])
def test_calibrated_nms_keeps_grid_at_exact_separation(side: int, is_3d: bool) -> None:
    size = 4 * (side + 1)
    if is_3d:
        image = np.zeros((size, 5, size))
        image[4::4, 2, 4::4] = 100
        spacing = (0.1, 1.0, 0.1)
    else:
        image = np.zeros((size, size))
        image[4::4, 4::4] = 100
        spacing = (1.0, 0.1, 0.1)

    spots = detect_spots(
        image, radius=0.05, threshold=1, subpixel=False,
        min_separation=0.4, voxel_size=spacing, is_3d=is_3d,
    )
    assert len(spots) == side**2
    expected = np.argwhere(image if is_3d else image[None])
    np.testing.assert_array_equal([(s.z, s.y, s.x) for s in spots], expected)


@pytest.mark.parametrize("shape", [(40, 40), (10, 16, 16)])
def test_calibrated_subpixel_nms_matches_brute_force(shape: tuple[int, ...]) -> None:
    image = np.random.default_rng(38).normal(size=shape)
    spacing = (0.25, 0.15, 0.1)
    separation = 0.45

    def detect(distance: float) -> list[Spot]:
        return detect_spots(
            image, radius=0.05, subpixel=True, min_separation=distance,
            voxel_size=spacing, is_3d=image.ndim == 3,
        )

    peaks = detect(0.0)
    assert len(peaks) > 64
    kept: list[np.ndarray] = []
    for peak in sorted(peaks, key=lambda s: -s.quality):
        p = np.array([peak.z, peak.y, peak.x])
        if all(np.linalg.norm((p - q) * spacing) >= separation for q in kept):
            kept.append(p)

    assert 0 < len(kept) < len(peaks)
    assert {(s.z, s.y, s.x) for s in detect(separation)} == {tuple(p) for p in kept}


def test_hungarian_rectangular_matches_brute_force():
    """Pure-NumPy rectangular LAP solver matches exact brute-force minimum cost."""
    rng = np.random.default_rng(123)
    for n, m in ((3, 5), (4, 6), (5, 5)):
        cost = rng.uniform(0.0, 50.0, size=(n, m))
        assign = _hungarian_rectangular(cost)
        assert assign.shape == (n,)
        assert len(set(assign.tolist())) == n
        got_cost = sum(float(cost[i, assign[i]]) for i in range(n))

        best_cost = math.inf
        for cols in itertools.permutations(range(m), n):
            c = sum(float(cost[i, cols[i]]) for i in range(n))
            if c < best_cost:
                best_cost = c
        assert got_cost == pytest.approx(best_cost, abs=1e-12)


def test_link_tracks_crossing_trajectories_optimal_lap():
    """Optimal LAP avoids swapping or breaking crossing/asymmetric particle paths."""
    # Scenario 1: Greedy nearest-neighbor traps (0, 4) -> (0, 3.0) and leaves (0, 0) stranded
    # from (0, 7.0) when max_distance=4.5, whereas optimal LAP links (0, 0)->(0, 3.0) and (0, 4)->(0, 7.0).
    spots_asym = [
        Spot(id=0, frame=0, y=10.0, x=0.0),
        Spot(id=1, frame=0, y=10.0, x=4.0),
        Spot(id=2, frame=1, y=10.0, x=3.0),
        Spot(id=3, frame=1, y=10.0, x=7.0),
    ]
    tracks_asym = link_tracks(spots_asym, max_distance=4.5, min_track_length=1)
    assert len(tracks_asym) == 2
    by_start_x = {t.spots[0].x: t.spots[-1].x for t in tracks_asym}
    assert by_start_x == {0.0: 3.0, 4.0: 7.0}

    # Scenario 2: 2D+T movie where greedy nearest-neighbor swaps/breaks
    # Both spots move +3.0 px/frame in X while separated by 3.5 px, so B(t) is only
    # 0.5 px from A(t+1). Greedy links B(t)->A(t+1) and strands A(t)->B(t+1) (6.5 px > 4.5);
    # optimal LAP preserves both true linear paths.
    frames = []
    n_t = 5
    for t in range(n_t):
        ay, ax = 20.0, 8.0 + 3.0 * t
        by, bx = 20.0, 11.5 + 3.0 * t
        frames.append(
            _render_gaussian_spots_2d((40, 40), [(ay, ax, 100.0), (by, bx, 100.0)], sigma=1.0)
        )
    movie = np.stack(frames, axis=0)
    tracks = track_spots(
        movie, radius=1.5, threshold=2.0, max_distance=4.5, min_track_length=n_t
    )
    assert len(tracks) == 2
    tracks_sorted = sorted(tracks, key=lambda trk: trk.spots[0].x)
    assert tracks_sorted[0].spots[0].x == pytest.approx(8.0, abs=0.25)
    assert tracks_sorted[0].spots[-1].x == pytest.approx(8.0 + 3.0 * (n_t - 1), abs=0.25)
    assert tracks_sorted[1].spots[0].x == pytest.approx(11.5, abs=0.25)
    assert tracks_sorted[1].spots[-1].x == pytest.approx(11.5 + 3.0 * (n_t - 1), abs=0.25)

    # Scenario 3: Two 3D trajectories crossing in XY at distinct Z planes
    vols = []
    for t in range(4):
        p1 = (5.0, 10.0 + 2.0 * t, 10.0 + 2.0 * t, 120.0)
        p2 = (11.0, 16.0 - 2.0 * t, 10.0 + 2.0 * t, 120.0)
        vols.append(_render_gaussian_spots_3d((18, 28, 28), [p1, p2], sigma=1.2))
    tracks_3d = track_spots(
        np.stack(vols, axis=0),
        radius=1.8,
        threshold=2.0,
        max_distance=4.5,
        min_track_length=4,
        is_3d=True,
    )
    assert len(tracks_3d) == 2
    tracks_3d.sort(key=lambda trk: trk.spots[0].z)
    assert all(sp.z < 7.0 for sp in tracks_3d[0].spots)
    assert all(sp.z > 9.0 for sp in tracks_3d[1].spots)


def test_link_tracks_gap_closing_blinking_particles():
    """Blinking particles across 1 and 2 missing frames bridge cleanly when enabled."""
    # Particle 1: present frames 0, 1, blinks at 2 (1 missing), present 3, 4; moves dx=+2/frame
    # Particle 2: present frames 0, 1, blinks at 2, 3 (2 missing), present 4, 5; moves dx=+1.5/frame
    spots = [
        Spot(id=0, frame=0, y=10.0, x=10.0),
        Spot(id=1, frame=1, y=10.0, x=12.0),
        Spot(id=2, frame=3, y=10.0, x=16.0),
        Spot(id=3, frame=4, y=10.0, x=18.0),
        Spot(id=4, frame=0, y=30.0, x=10.0),
        Spot(id=5, frame=1, y=30.0, x=11.5),
        Spot(id=6, frame=4, y=30.0, x=16.0),
        Spot(id=7, frame=5, y=30.0, x=17.5),
    ]

    # Without gap closing -> 4 separate 2-spot segments
    no_gap = link_tracks(spots, max_distance=3.0, max_gap_frames=0, min_track_length=1)
    assert len(no_gap) == 4

    # max_gap_frames=1 -> Particle 1 closes (3 tracks total: P1 full, P2 split in 2)
    gap1 = link_tracks(spots, max_distance=3.0, max_gap_frames=1, min_track_length=1)
    assert len(gap1) == 3
    assert sorted(len(t.spots) for t in gap1) == [2, 2, 4]

    # max_gap_frames=2 -> Both particles close into 2 full 4-spot tracks
    gap2 = link_tracks(spots, max_distance=3.0, max_gap_frames=2, min_track_length=1)
    assert len(gap2) == 2
    assert [len(t.spots) for t in gap2] == [4, 4]
    assert gap2[0].duration == 4
    assert gap2[1].duration == 5

    # Tight max_gap_distance blocks closing
    blocked = link_tracks(
        spots,
        max_distance=3.0,
        max_gap_frames=2,
        max_gap_distance=2.0,
        min_track_length=1,
    )
    assert len(blocked) == 4


def test_exact_track_kinematics_and_analytical_ballistic_msd():
    """Ballistic straight-line trajectory satisfies exact kinematics and MSD(tau) = (v*tau)^2."""
    vx, vy, vz = 1.5, 2.0, 0.0  # speed = 2.5 px/frame
    v_px_per_frame = math.sqrt(vx * vx + vy * vy + vz * vz)
    n_frames = 8
    spots = [
        Spot(id=t, frame=t, y=5.0 + vy * t, x=3.0 + vx * t, z=1.0 + vz * t)
        for t in range(n_frames)
    ]

    tracks = link_tracks(spots, max_distance=5.0, min_track_length=2)
    assert len(tracks) == 1
    trk = tracks[0]

    expected_disp = v_px_per_frame * (n_frames - 1)
    assert trk.duration == n_frames - 1
    assert trk.displacement == pytest.approx(expected_disp, rel=1e-12, abs=1e-12)
    assert trk.total_distance == pytest.approx(expected_disp, rel=1e-12, abs=1e-12)
    assert trk.mean_speed == pytest.approx(v_px_per_frame, rel=1e-12, abs=1e-12)
    assert trk.max_speed == pytest.approx(v_px_per_frame, rel=1e-12, abs=1e-12)
    assert trk.confinement_ratio == pytest.approx(1.0, rel=1e-12, abs=1e-12)

    # Check default MSD stored on track
    assert trk.msd is not None
    lags_def, msd_def = trk.msd
    np.testing.assert_allclose(lags_def, np.arange(1, n_frames, dtype=np.float64))
    np.testing.assert_allclose(msd_def, (v_px_per_frame * lags_def) ** 2, rtol=1e-12)

    # Check scaled compute_msd(dt=0.5, pixel_size=0.2, max_lag=4)
    dt = 0.5
    pixel_size = 0.2
    v_phys = v_px_per_frame * pixel_size / dt
    lags_scaled, msd_scaled = compute_msd(trk, max_lag=4, dt=dt, pixel_size=pixel_size)
    expected_lags = np.arange(1, 5, dtype=np.float64) * dt
    np.testing.assert_allclose(lags_scaled, expected_lags, rtol=1e-12)
    np.testing.assert_allclose(msd_scaled, (v_phys * lags_scaled) ** 2, rtol=1e-12)

    # Stationary track -> zero displacement, distance, speeds, confinement_ratio == 0.0
    stat_spots = [Spot(id=i, frame=i, y=4.0, x=7.0) for i in range(4)]
    stat_trk = link_tracks(stat_spots, max_distance=2.0)[0]
    assert stat_trk.displacement == 0.0
    assert stat_trk.total_distance == 0.0
    assert stat_trk.mean_speed == 0.0
    assert stat_trk.max_speed == 0.0
    assert stat_trk.confinement_ratio == 0.0

    # Curved U-turn track -> confinement_ratio strictly in (0, 1)
    uturn = [
        Spot(id=0, frame=0, y=0.0, x=0.0),
        Spot(id=1, frame=1, y=0.0, x=4.0),
        Spot(id=2, frame=2, y=3.0, x=4.0),
        Spot(id=3, frame=3, y=3.0, x=0.0),
    ]
    uturn_trk = link_tracks(uturn, max_distance=5.0)[0]
    assert uturn_trk.displacement == pytest.approx(3.0)
    assert uturn_trk.total_distance == pytest.approx(11.0)
    assert uturn_trk.confinement_ratio == pytest.approx(3.0 / 11.0)


def test_imageplus_tstack_3dt_and_rgb_inputs():
    """`detect_spots` and `track_spots` handle ImagePlus 2D+T, 3D+T, and RGB stacks."""
    # 5D canonical (T, 1, 1, Y, X) ImagePlus T-stack
    n_t = 5
    movie_2dt = np.stack(
        [
            _render_gaussian_spots_2d((36, 36), [(10.0 + 1.5 * t, 12.0 + 1.0 * t, 120.0)])
            for t in range(n_t)
        ],
        axis=0,
    ).astype(np.float32)

    imp_t = ImagePlus("tstack", ArrayPlanes(movie_2dt[:, None, None, :, :]))
    assert imp_t.n_frames == n_t
    assert imp_t.n_slices == 1

    tracks_imp = track_spots(
        imp_t, radius=2.0, threshold=1.0, max_distance=4.0, min_track_length=n_t
    )
    assert len(tracks_imp) == 1
    assert len(tracks_imp[0].spots) == n_t
    assert tracks_imp[0].spots[-1].y == pytest.approx(10.0 + 1.5 * (n_t - 1), abs=0.25)

    # Bare 3D ArrayPlanes (nSlices=n_t, nFrames=1) with is_3d=False unpacks as T-frames
    imp_bare = ImagePlus("bare_tstack", ArrayPlanes(movie_2dt))
    assert imp_bare.n_slices == n_t and imp_bare.n_frames == 1
    assert len(detect_spots(imp_bare, radius=2.0, threshold=1.0, is_3d=False)) == n_t

    # 3D+T ImagePlus (T, Z, 1, Y, X)
    movie_3dt = np.stack(
        [
            _render_gaussian_spots_3d(
                (14, 28, 28), [(4.5 + 1.2 * t, 12.0 + 0.8 * t, 14.0, 140.0)], sigma=1.3
            )
            for t in range(3)
        ],
        axis=0,
    ).astype(np.float32)
    imp_3dt = ImagePlus("vol_t", ArrayPlanes(movie_3dt[:, :, None, :, :]))
    tracks_3dt = track_spots(
        imp_3dt,
        radius=2.2,
        threshold=1.0,
        max_distance=4.0,
        min_track_length=3,
        is_3d=True,
    )
    assert len(tracks_3dt) == 1
    assert tracks_3dt[0].spots[2].z == pytest.approx(4.5 + 2.4, abs=0.25)

    # 4D NumPy (T, Z, Y, X) matches ImagePlus 3D+T
    tracks_np3dt = track_spots(
        movie_3dt,
        radius=2.2,
        threshold=1.0,
        max_distance=4.0,
        min_track_length=3,
        is_3d=True,
    )
    assert len(tracks_np3dt) == 1
    assert tracks_np3dt[0].spots[2].z == pytest.approx(tracks_3dt[0].spots[2].z, abs=1e-6)

    # COLOR_RGB ImagePlus
    gray = np.clip(movie_2dt[0], 0, 255).astype(np.uint8)
    packed = (
        (np.uint32(0xFF) << 24)
        | (gray.astype(np.uint32) << 16)
        | (gray.astype(np.uint32) << 8)
        | gray.astype(np.uint32)
    )
    imp_rgb = ImagePlus("rgb", ArrayPlanes(packed), image_type=COLOR_RGB)
    rgb_spots = detect_spots(imp_rgb, radius=2.0, threshold=1.0)
    assert len(rgb_spots) == 1
    assert math.hypot(rgb_spots[0].y - 10.0, rgb_spots[0].x - 12.0) < 0.25


def test_results_table_csv_and_trackmate_xml_roundtrip(tmp_path: Path):
    """ResultsTable conversion, CSV export, and TrackMate XML export round-trip cleanly."""
    tracks = [
        Track(
            id=0,
            spots=[
                Spot(id=10, frame=0, y=12.5, x=4.0, z=1.0, radius=2.0, intensity=80.0, quality=15.0),
                Spot(id=11, frame=1, y=14.5, x=4.0, z=1.0, radius=2.0, intensity=82.0, quality=16.0),
                Spot(id=12, frame=3, y=18.5, x=4.0, z=1.0, radius=2.0, intensity=79.0, quality=14.5),
            ],
            duration=3,
            displacement=6.0,
            total_distance=6.0,
            mean_speed=2.0,
            max_speed=2.0,
            confinement_ratio=1.0,
        ),
        Track(
            id=1,
            spots=[
                Spot(id=20, frame=0, y=30.0, x=20.0, z=0.0, radius=1.5, intensity=55.0, quality=9.0),
                Spot(id=21, frame=1, y=30.0, x=23.0, z=0.0, radius=1.5, intensity=56.0, quality=9.5),
            ],
            duration=1,
            displacement=3.0,
            total_distance=3.0,
            mean_speed=3.0,
            max_speed=3.0,
            confinement_ratio=1.0,
        ),
    ]

    # ResultsTable
    rt = tracks_to_results_table(tracks)
    assert isinstance(rt, ResultsTable)
    assert rt.get_counter() == 5
    assert rt.get_value("Track_ID", 0) == 0.0
    assert rt.get_value("Spot_ID", 2) == 12.0
    assert rt.get_value("Y", 2) == pytest.approx(18.5)
    assert rt.get_value("Track_ID", 3) == 1.0
    assert rt.get_value("Confinement_Ratio", 4) == pytest.approx(1.0)

    # Appending to existing ResultsTable
    rt2 = tracks_to_results_table(tracks[:1], rt=rt)
    assert rt2 is rt
    assert rt.get_counter() == 8

    # CSV round-trip
    csv_path = export_tracks_csv(tracks, tmp_path / "sub" / "tracks.csv")
    assert csv_path.exists()
    raw_csv = csv_path.read_bytes()
    assert b"\r\n" not in raw_csv

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 5
    assert int(rows[0]["track_id"]) == 0
    assert int(rows[2]["frame"]) == 3
    assert float(rows[2]["y"]) == pytest.approx(18.5)
    assert float(rows[3]["x"]) == pytest.approx(20.0)
    assert float(rows[4]["mean_speed"]) == pytest.approx(3.0)

    # TrackMate XML round-trip
    xml_path = export_trackmate_xml(
        tracks,
        tmp_path / "sub" / "tracks.xml",
        pixel_size=0.5,
        dt=2.0,
        space_units="um",
        time_units="s",
    )
    assert xml_path.exists()
    raw_xml = xml_path.read_bytes()
    assert b"\r\n" not in raw_xml

    parsed = ET.parse(xml_path)
    root = parsed.getroot()
    assert root.tag == "TrackMate"
    model = root.find("Model")
    assert model is not None
    assert model.attrib["spatialunits"] == "um"
    assert model.attrib["timeunits"] == "s"

    all_spots = model.find("AllSpots")
    assert all_spots is not None
    assert all_spots.attrib["nspots"] == "5"
    xml_spots = {int(el.attrib["ID"]): el for el in all_spots.findall(".//Spot")}
    assert set(xml_spots.keys()) == {10, 11, 12, 20, 21}
    assert float(xml_spots[12].attrib["POSITION_Y"]) == pytest.approx(18.5 * 0.5)
    assert float(xml_spots[12].attrib["POSITION_T"]) == pytest.approx(3 * 2.0)

    all_tracks = model.find("AllTracks")
    assert all_tracks is not None
    xml_tracks = all_tracks.findall("Track")
    assert len(xml_tracks) == 2
    assert xml_tracks[0].attrib["TRACK_ID"] == "0"
    assert xml_tracks[0].attrib["NUMBER_SPOTS"] == "3"
    assert float(xml_tracks[0].attrib["TRACK_DURATION"]) == pytest.approx(3 * 2.0)
    assert float(xml_tracks[0].attrib["TRACK_DISPLACEMENT"]) == pytest.approx(6.0 * 0.5)
    edges_0 = xml_tracks[0].findall("Edge")
    assert len(edges_0) == 2
    assert edges_0[1].attrib["SPOT_SOURCE_ID"] == "11"
    assert edges_0[1].attrib["SPOT_TARGET_ID"] == "12"
    assert float(edges_0[1].attrib["DISPLACEMENT"]) == pytest.approx(4.0 * 0.5)

    filtered = model.find("FilteredTracks")
    assert filtered is not None
    assert [el.attrib["TRACK_ID"] for el in filtered.findall("TrackID")] == ["0", "1"]


def test_nms_grid_does_not_miss_boundary_neighbors_with_fractional_spacing():
    """Grid cell sizing must not split neighbors within min_sep across 2 cells (x=8,12 spacing=0.1)."""
    # Build >64 peaks so the spatial-hash grid activates, including two spots at
    # x=8 and x=12 (distance 0.4 at spacing=0.1) with min_sep = nextafter(0.4, +inf).
    img = np.zeros((28, 220), dtype=np.float64)
    img[4, 8] = 100.0
    img[4, 12] = 90.0
    for idx in range(70):
        row = 10 + (idx // 35) * 6
        col = 4 + (idx % 35) * 6
        img[row, col] = 50.0
    min_sep = math.nextafter(0.4, math.inf)
    from pyfiji.ext.tracking import _detect_frame_spots

    spots = _detect_frame_spots(
        img,
        frame=0,
        radius=0.1,
        threshold=1.0,
        method="log",
        min_sep=min_sep,
        subpixel=False,
        axis_spacing=(0.1, 0.1),
    )
    row4_xs = [s[3] for s in spots if abs(s[2] - 4.0) < 0.5]
    assert row4_xs == [8.0]
