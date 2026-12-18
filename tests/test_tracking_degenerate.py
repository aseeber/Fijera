"""Pure-offline, zero-Qt degenerate-input suite for `pyfiji.ext.tracking`."""
from __future__ import annotations

import csv
import subprocess
import sys
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ext.tracking import (
    Spot,
    Track,
    compute_msd,
    detect_spots,
    export_trackmate_xml,
    export_tracks_csv,
    link_tracks,
    track_spots,
    tracks_to_results_table,
)

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

CSV_HEADER = [
    "track_id",
    "spot_id",
    "frame",
    "x",
    "y",
    "z",
    "radius",
    "intensity",
    "quality",
    "duration",
    "displacement",
    "total_distance",
    "mean_speed",
    "max_speed",
    "confinement_ratio",
]


def _spot(i: int, frame: int, y: float, x: float, z: float = 0.0) -> Spot:
    return Spot(id=i, frame=frame, y=y, x=x, z=z)


def _blob(h: int = 15, w: int = 15, cy: int = 7, cx: int = 7) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    return 100.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / 4.0)


def _raw_track(spots: list[Spot]) -> Track:
    return Track(0, spots, 0, 0.0, 0.0, 0.0, 0.0, 0.0)


def _track(spots: list[Spot]) -> Track:
    tracks = link_tracks(spots, max_distance=100.0, max_gap_frames=3)
    assert len(tracks) == 1
    return tracks[0]


# ------------------------------------------------------------ detect_spots


@pytest.mark.parametrize(
    "arr",
    [np.float64(1.0), np.zeros(5), np.zeros((1, 1, 1, 1, 1)), np.zeros((1, 1, 1, 1, 1, 1))],
)
def test_detect_bad_ndim(arr: np.ndarray) -> None:
    with pytest.raises(ValueError):
        detect_spots(arr)


@pytest.mark.parametrize("radius", [0.0, -1.0, float("nan"), float("inf")])
def test_detect_bad_radius(radius: float) -> None:
    with pytest.raises(ValueError):
        detect_spots(_blob(), radius=radius)


@pytest.mark.parametrize("threshold", [-0.1, float("nan"), float("inf")])
def test_detect_bad_threshold(threshold: float) -> None:
    with pytest.raises(ValueError):
        detect_spots(_blob(), threshold=threshold)


def test_detect_bad_method_and_min_separation() -> None:
    with pytest.raises(ValueError):
        detect_spots(_blob(), method="bogus")
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            detect_spots(_blob(), min_separation=bad)


def test_detect_validation_precedes_empty_input() -> None:
    with pytest.raises(ValueError):
        detect_spots(np.empty((0, 0)), radius=-1.0)


@pytest.mark.parametrize(
    "arr",
    [
        np.empty((0, 0)),
        np.empty((0, 5)),
        np.empty((5, 0)),
        np.empty((0, 4, 4)),
        np.empty((3, 0, 4)),
        np.zeros((1, 1)),
        np.ones((1, 1)),
        np.full((8, 8), 4.0),
        np.zeros((3, 8, 8)),
    ],
)
def test_detect_empty_and_constant(arr: np.ndarray) -> None:
    assert detect_spots(arr) == []
    assert detect_spots(arr, method="dog", is_3d=True) == []


def test_detect_nan_pixel_threshold_zero() -> None:
    img = np.full((8, 8), 1.0)
    img[3, 3] = np.nan
    assert detect_spots(img, threshold=0.0) == []


@pytest.mark.parametrize("method", ["log", "dog"])
def test_detect_inf_pixels_no_warnings(method: str) -> None:
    one = _blob()
    one[2, 2] = np.inf
    allinf = np.full((8, 8), np.inf)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert isinstance(detect_spots(one, method=method), list)
        assert isinstance(detect_spots(allinf, method=method), list)
        assert isinstance(detect_spots(-allinf, method=method), list)


@pytest.mark.parametrize("method", ["log", "dog", "LOG"])
def test_detect_finds_blob(method: str) -> None:
    spots = detect_spots(_blob(), method=method)
    assert len(spots) == 1
    assert spots[0].y == pytest.approx(7.0, abs=0.5)
    assert spots[0].x == pytest.approx(7.0, abs=0.5)
    assert detect_spots(_blob(), threshold=1e12) == []


def test_detect_stack_and_3d() -> None:
    stack = np.stack([_blob(), _blob(cy=6)])
    spots = detect_spots(stack)
    assert {s.frame for s in spots} == {0, 1}
    vol = np.zeros((5, 9, 9))
    vol[2, 4, 4] = 50.0
    found = detect_spots(vol, is_3d=True, radius=1.0)
    assert len(found) == 1 and found[0].z == pytest.approx(2.0, abs=0.5)
    assert len(detect_spots(stack[:, None], radius=2.0)) == len(spots)


def test_detect_zero_min_separation_no_subpixel() -> None:
    spots = detect_spots(_blob(), subpixel=False, min_separation=0.0)
    assert spots and all(float(s.y).is_integer() for s in spots)


# -------------------------------------------------------------- link_tracks


def test_link_empty_and_trivial() -> None:
    assert link_tracks([]) == []
    t = link_tracks([_spot(0, 0, 1.0, 1.0)])
    assert len(t) == 1 and t[0].duration == 0 and len(t[0].spots) == 1
    assert link_tracks([_spot(0, 0, 1.0, 1.0)], min_track_length=2) == []


def test_link_validation() -> None:
    sp = [_spot(0, 0, 0.0, 0.0)]
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            link_tracks(sp, max_distance=bad)
        with pytest.raises(ValueError):
            link_tracks(sp, max_gap_distance=bad)
    with pytest.raises(ValueError):
        link_tracks(sp, max_gap_frames=-1)
    for bad_len in (0, -2):
        with pytest.raises(ValueError):
            link_tracks(sp, min_track_length=bad_len)
    with pytest.raises(ValueError):
        link_tracks([], max_distance=-1.0)


def test_link_simple_chain() -> None:
    sp = [_spot(i, i, 0.0, float(i)) for i in range(4)]
    (trk,) = link_tracks(sp, max_distance=2.0)
    assert trk.duration == 3 and trk.total_distance == pytest.approx(3.0)
    assert trk.confinement_ratio == pytest.approx(1.0)
    assert link_tracks(sp, max_distance=0.5, min_track_length=2) == []


def test_link_gap_closing() -> None:
    sp = [_spot(0, 0, 0.0, 0.0), _spot(1, 2, 0.0, 1.0)]
    assert len(link_tracks(sp, max_distance=2.0)) == 2
    assert len(link_tracks(sp, max_distance=2.0, max_gap_frames=1)) == 1
    assert len(link_tracks(sp, max_distance=2.0, max_gap_frames=1, max_gap_distance=0.5)) == 2


def test_link_nan_coordinates_never_link() -> None:
    sp = [_spot(0, 0, float("nan"), 0.0), _spot(1, 1, float("nan"), 0.0)]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert len(link_tracks(sp, max_distance=100.0)) == 2
        assert len(link_tracks(sp, max_distance=100.0, max_gap_frames=2)) == 2
    sp2 = [_spot(0, 0, 0.0, float("nan")), _spot(1, 1, 0.0, 0.0)]
    assert len(link_tracks(sp2, max_distance=1e6)) == 2


def test_link_inf_coordinates_no_warnings() -> None:
    inf = float("inf")
    sp = [
        _spot(0, 0, inf, 0.0),
        _spot(1, 1, inf, 0.0),
        _spot(2, 3, -inf, 0.0),
        _spot(3, 2, 0.0, 0.0),
    ]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tracks = link_tracks(sp, max_distance=5.0, max_gap_frames=2)
    assert sum(len(t.spots) for t in tracks) == 4


# ------------------- Wave 103: overflow / hang pins (must raise immediately)


def _grid_spots(n: int, frame: int, start_id: int = 0) -> list[Spot]:
    return [_spot(start_id + i, frame, float(i), float(i % 3)) for i in range(n)]


def test_link_max_distance_1e200_raises() -> None:
    sp = _grid_spots(2, 0) + _grid_spots(2, 1, 2)
    with pytest.raises(ValueError):
        link_tracks(sp, max_distance=1e200)


@pytest.mark.parametrize("gap", [1, 2])
def test_link_stage2_default_overflow_raises(gap: int) -> None:
    sp = _grid_spots(3, 0) + _grid_spots(3, 3, 3)
    with pytest.raises(ValueError):
        link_tracks(sp, max_distance=1e154, max_gap_frames=gap)


def test_link_gap_lap_forbidden_overflow_raises() -> None:
    sp = _grid_spots(30, 0) + _grid_spots(30, 2, 30)
    with pytest.raises(ValueError):
        link_tracks(sp, max_distance=1e153, max_gap_frames=2)


def test_link_max_gap_distance_1e200_raises() -> None:
    sp = _grid_spots(2, 0) + _grid_spots(2, 2, 2)
    with pytest.raises(ValueError):
        link_tracks(sp, max_distance=10.0, max_gap_frames=1, max_gap_distance=1e200)


def test_link_stage1_forbidden_overflow_raises() -> None:
    sp = _grid_spots(100, 0) + _grid_spots(100, 1, 100)
    with pytest.raises(ValueError):
        link_tracks(sp, max_distance=1e153)


# --------------------------------------------------------------- track_spots


def test_track_spots_end_to_end_and_empty() -> None:
    stack = np.stack([_blob(cx=6), _blob(cx=7), _blob(cx=8)])
    tracks = track_spots(stack, max_distance=3.0)
    assert len(tracks) == 1 and tracks[0].duration == 2
    assert track_spots(np.zeros((3, 8, 8))) == []
    with pytest.raises(ValueError):
        track_spots(stack, max_distance=-1.0)
    with pytest.raises(ValueError):
        track_spots(stack, radius=0.0)


# -------------------------------------------------------------- compute_msd


@pytest.mark.parametrize(
    "kw",
    [
        {"dt": 0.0},
        {"dt": -1.0},
        {"dt": float("nan")},
        {"pixel_size": 0.0},
        {"pixel_size": -2.0},
        {"pixel_size": float("inf")},
    ],
)
def test_msd_bad_dt_pixel_size(kw: dict) -> None:
    trk = _track([_spot(0, 0, 0.0, 0.0), _spot(1, 1, 0.0, 1.0)])
    with pytest.raises(ValueError):
        compute_msd(trk, **kw)
    with pytest.raises(ValueError):
        compute_msd(_raw_track([]), **kw)


def test_msd_degenerate_returns_empty() -> None:
    empty = _raw_track([])
    one = _track([_spot(0, 0, 1.0, 1.0)])
    two = _track([_spot(0, 0, 0.0, 0.0), _spot(1, 3, 0.0, 3.0)])
    same_frame = _raw_track([_spot(0, 2, 0, 0), _spot(1, 2, 1, 1)])
    cases = [(empty, {}), (one, {}), (two, {"max_lag": 0}), (same_frame, {}), (two, {"max_lag": 2})]
    for trk, kw in cases:
        lags, vals = compute_msd(trk, **kw)
        assert lags.shape == (0,) and vals.shape == (0,)
    with pytest.raises(ValueError):
        compute_msd(two, max_lag=-1)


def test_msd_values_scaling() -> None:
    trk = _track([_spot(i, i, 0.0, float(i)) for i in range(4)])
    lags, vals = compute_msd(trk, dt=0.5, pixel_size=2.0)
    assert lags.tolist() == [0.5, 1.0, 1.5]
    assert vals.tolist() == pytest.approx([4.0, 16.0, 36.0])
    lags, _ = compute_msd(trk, max_lag=1)
    assert lags.tolist() == [1.0]


def test_msd_sparse_frames_do_not_allocate_per_frame() -> None:
    trk = _raw_track([_spot(0, 0, 0, 0), _spot(1, 5, 0, 1), _spot(2, 50_000_000, 0, 2)])
    lags, vals = compute_msd(trk, max_lag=2_000_000)
    assert lags.tolist() == [5.0]
    assert vals.tolist() == [1.0]


def test_msd_inf_coordinates_no_warnings() -> None:
    inf = float("inf")
    trk = _raw_track([_spot(0, 0, 0.0, 0.0), _spot(1, 1, 0.0, inf), _spot(2, 2, inf, 0.0)])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        lags, vals = compute_msd(trk)
    assert lags.shape == vals.shape


# ---------------------------------------------------------- Track building


def test_single_spot_and_duplicate_position_tracks() -> None:
    (single,) = link_tracks([_spot(0, 4, 2.0, 3.0)])
    assert single.confinement_ratio == 0.0 and single.mean_speed == 0.0
    assert single.msd is not None and single.msd[0].size == 0
    dup = _track([_spot(0, 0, 5.0, 5.0), _spot(1, 1, 5.0, 5.0), _spot(2, 2, 5.0, 5.0)])
    assert dup.confinement_ratio == 0.0
    assert dup.total_distance == 0.0 and dup.max_speed == 0.0


# ------------------------------------------------------------------ exports


def test_results_table_empty_and_filled() -> None:
    assert tracks_to_results_table([]).size() == 0
    tracks = link_tracks([_spot(0, 0, 0.0, 0.0), _spot(1, 1, 0.0, 1.0)], max_distance=2.0)
    assert tracks_to_results_table(tracks).size() == 2
    shared = tracks_to_results_table(tracks)
    assert tracks_to_results_table(tracks, shared) is shared
    assert shared.size() == 4


def test_csv_empty_header_only(tmp_path: Path) -> None:
    out = export_tracks_csv([], tmp_path / "sub" / "t.csv")
    raw = out.read_bytes()
    assert b"\r" not in raw
    assert raw.decode("utf-8").splitlines() == [",".join(CSV_HEADER)]


def test_csv_with_tracks(tmp_path: Path) -> None:
    tracks = link_tracks([_spot(0, 0, 1.0, 2.0), _spot(1, 1, 1.0, 3.0)], max_distance=2.0)
    out = export_tracks_csv(tracks, str(tmp_path / "t.csv"))
    with out.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == CSV_HEADER and len(rows) == 3


def test_xml_validation(tmp_path: Path) -> None:
    bad_kws = [
        {"pixel_size": 0.0},
        {"pixel_size": -1.0},
        {"pixel_size": float("nan")},
        {"dt": 0.0},
        {"dt": -1.0},
        {"dt": float("inf")},
    ]
    for kw in bad_kws:
        with pytest.raises(ValueError):
            export_trackmate_xml([], tmp_path / "x.xml", **kw)
    assert not (tmp_path / "x.xml").exists()


def test_xml_empty_and_filled(tmp_path: Path) -> None:
    out = export_trackmate_xml([], tmp_path / "e.xml")
    root = ET.parse(out).getroot()
    assert root.tag == "TrackMate"
    assert root.find("Model/AllSpots").get("nspots") == "0"
    assert root.find("Settings/ImageData").get("nframes") == "0"
    assert b"\r" not in out.read_bytes()

    sp = [_spot(0, 0, 0.0, 0.0), _spot(0, 1, 0.0, 1.0)]  # duplicate ids get remapped
    tracks = link_tracks(sp, max_distance=2.0)
    out = export_trackmate_xml(tracks, tmp_path / "f.xml", pixel_size=0.5, dt=2.0)
    root = ET.parse(out).getroot()
    assert root.find("Model/AllSpots").get("nspots") == "2"
    ids = [s.get("ID") for s in root.iter("Spot")]
    assert len(set(ids)) == 2
    assert len(list(root.iter("Edge"))) == 1


# ------------------------------------------------------------------ zero Qt


def test_zero_qt_and_nonhang_subprocess() -> None:
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import tracking\n"
        "assert tracking.detect_spots(np.zeros((4, 4))) == []\n"
        "assert tracking.link_tracks([]) == []\n"
        "sp2 = [tracking.Spot(id=i, frame=i // 2, y=float(i), x=0.0) for i in range(4)]\n"
        "try:\n"
        "    tracking.link_tracks(sp2, max_distance=1e200)\n"
        "    raise AssertionError('expected ValueError for max_distance=1e200')\n"
        "except ValueError:\n"
        "    pass\n"
        "sp200 = [tracking.Spot(id=i, frame=i // 100, y=float(i % 100), x=0.0) for i in range(200)]\n"
        "try:\n"
        "    tracking.link_tracks(sp200, max_distance=1e153)\n"
        "    raise AssertionError('expected ValueError for forbidden overflow')\n"
        "except ValueError:\n"
        "    pass\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
        "print('OK')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout
