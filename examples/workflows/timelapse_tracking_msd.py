"""Display-free time-lapse spot detection, LAP tracking, and MSD analysis pipeline.

Creates a calibrated deterministic `(T=10, Y=40, X=40)` uint16 fluorescence movie
with two particles undergoing directed motion in opposite directions, detects
sub-pixel spots with LoG filtering, links trajectories via optimal linear
assignment, computes physical mean squared displacement (MSD) curves, renders a
max-projection trajectory preview PNG, and exports TrackMate XML, CSV, and JSON
summary artifacts headlessly.

CLI usage::

    python examples/workflows/timelapse_tracking_msd.py --out-dir ./out
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import sys
from typing import Any

import numpy as np

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
if SRC_DIR.is_dir() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fijera import api
from fijera.ext.reporting import save_png_rgb
from fijera.ext.tracking import compute_msd, export_trackmate_xml, export_tracks_csv

_PIXEL_SIZE_UM = 0.16
_FRAME_INTERVAL_S = 0.5


def _make_synthetic_timelapse() -> np.ndarray:
    """Create a deterministic `(T=10, Y=40, X=40)` uint16 movie with two moving spots."""
    n_t, height, width = 10, 40, 40
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    stack = np.full((n_t, height, width), 25, dtype=np.uint16)

    for t in range(n_t):
        # Particle 1 drifts steadily right-down; Particle 2 drifts left-up.
        y1, x1 = 8.0 + 1.2 * t, 7.0 + 2.0 * t
        y2, x2 = 31.0 - 1.0 * t, 32.0 - 1.8 * t
        s1 = np.exp(-((yy - y1) ** 2 + (xx - x1) ** 2) / (2.0 * 1.4**2))
        s2 = np.exp(-((yy - y2) ** 2 + (xx - x2) ** 2) / (2.0 * 1.4**2))
        frame = 25.0 + 2200.0 * s1 + 1900.0 * s2
        stack[t] = np.rint(frame).astype(np.uint16)

    return stack


def _render_tracks_overlay_rgb(stack: np.ndarray, tracks: list[Any]) -> np.ndarray:
    """Render max-intensity projection with colored trajectory point markers."""
    mip = np.max(stack, axis=0).astype(np.float64)
    lo, hi = float(np.min(mip)), float(np.max(mip))
    scale = 255.0 / (hi - lo) if hi > lo else 1.0
    gray = np.clip(np.rint((mip - lo) * scale), 0, 255).astype(np.uint8)
    rgb = np.stack((gray, gray, gray), axis=-1)

    palette = (
        np.array([0, 255, 255], dtype=np.uint8),
        np.array([255, 100, 255], dtype=np.uint8),
        np.array([255, 220, 0], dtype=np.uint8),
    )
    h, w = mip.shape
    for idx, track in enumerate(tracks):
        color = palette[idx % len(palette)]
        for spot in track.spots:
            yi = max(0, min(h - 1, int(round(spot.y))))
            xi = max(0, min(w - 1, int(round(spot.x))))
            rgb[yi, xi] = color
    return rgb


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run the headless time-lapse spot detection, tracking, and MSD workflow."""
    target_dir = (
        pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_tracking_msd")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    stack = _make_synthetic_timelapse()
    imp = api.from_numpy(
        stack,
        title="timelapse_spots",
        axes="TYX",
        calibration={
            "pixel_width": _PIXEL_SIZE_UM,
            "pixel_height": _PIXEL_SIZE_UM,
            "frame_interval": _FRAME_INTERVAL_S,
            "unit": "um",
            "time_unit": "s",
        },
    )

    spots = api.detect_spots(
        imp,
        radius=1.8,
        threshold=50.0,
        method="log",
        subpixel=True,
        use_calibration=False,
    )
    tracks = api.link_tracks(
        spots,
        max_distance=6.0,
        max_gap_frames=1,
        min_track_length=5,
    )

    tracks_csv = export_tracks_csv(tracks, target_dir / "tracks.csv")
    trackmate_xml = export_trackmate_xml(
        tracks,
        target_dir / "tracks.xml",
        pixel_size=_PIXEL_SIZE_UM,
        dt=_FRAME_INTERVAL_S,
        space_units="um",
        time_units="s",
    )

    msd_csv = target_dir / "msd_summary.csv"
    track_summaries: list[dict[str, Any]] = []
    with msd_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["track_id", "lag_s", "msd_um2"])
        for track in tracks:
            lags, msd_vals = compute_msd(
                track,
                max_lag=5,
                dt=_FRAME_INTERVAL_S,
                pixel_size=_PIXEL_SIZE_UM,
            )
            lags_list = [float(v) for v in lags]
            msd_list = [float(v) for v in msd_vals]
            for lag_s, msd_um2 in zip(lags_list, msd_list, strict=True):
                writer.writerow([int(track.id), lag_s, msd_um2])
            track_summaries.append(
                {
                    "id": int(track.id),
                    "n_spots": len(track.spots),
                    "duration_frames": int(track.duration),
                    "displacement_px": float(track.displacement),
                    "total_distance_px": float(track.total_distance),
                    "confinement_ratio": float(track.confinement_ratio),
                    "lags_s": lags_list,
                    "msd_um2": msd_list,
                }
            )

    overlay_rgb = _render_tracks_overlay_rgb(stack, tracks)
    maxproj_png = save_png_rgb(overlay_rgb, target_dir / "tracks_maxproj.png")

    summary: dict[str, Any] = {
        "out_dir": str(target_dir),
        "n_frames": int(stack.shape[0]),
        "n_spots": len(spots),
        "n_tracks": len(tracks),
        "track_summaries": track_summaries,
        "tracks_csv": str(tracks_csv),
        "trackmate_xml": str(trackmate_xml),
        "msd_csv": str(msd_csv),
        "maxproj_png": str(maxproj_png),
    }
    summary_json = target_dir / "tracking_summary.json"
    summary_json.write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    summary["summary_json"] = str(summary_json)
    return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free time-lapse spot detection, LAP tracking, and MSD example."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_tracking_msd"),
        help="Directory to write tracks CSV, TrackMate XML, MSD CSV, JSON, and PNG outputs.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Tracked {result['n_spots']} spots into {result['n_tracks']} trajectories "
        f"-> {result['tracks_csv']}"
    )
