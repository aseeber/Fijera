"""NOT A TRANSCRIPTION — cleanroom Simple 2D Particle Tracker plugin for Fijera.

Detects bright 2D spots across all frames of an image stack via pure-NumPy local-maxima
detection with intensity-weighted subpixel centroiding, links detections frame-to-frame
with a greedy nearest-neighbor linker, reports per-track kinematic metrics into the
active `ResultsTable`, and attaches color-coded `POLYLINE` track overlays to the stack.

Works identically from GUI menu clicks, `IJ.run` / `fijera.api.run` macro options,
drop-in `<imagej>/plugins/particle_tracker/pyfiji.config`, and `pip` `fijera.plugins`
entry points.
"""
from __future__ import annotations

import math

import numpy as np

from fijera import api
from fijera.ij1 import analyzer, macro, roi as roi_module
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ
from fijera.ij1.image_plus import COLOR_RGB, ImagePlus

MENU_PATH = "Plugins>Fijera Examples"
COMMAND_LABEL = "Simple Particle Tracker..."

TRACK_COLORS: tuple[tuple[int, int, int], ...] = (
    (0, 255, 255),    # cyan
    (255, 0, 255),    # magenta
    (255, 255, 0),    # yellow
    (0, 255, 0),      # lime
    (255, 165, 0),    # orange
    (255, 64, 64),    # coral red
    (64, 160, 255),   # sky blue
    (180, 100, 255),  # violet
)


def otsu_threshold(plane: np.ndarray) -> float:
    """Compute Otsu's threshold on a numeric array using pure NumPy."""
    flat = np.asarray(plane, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmin

    counts, bin_edges = np.histogram(flat, bins=256, range=(vmin, vmax))
    counts_f = counts.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    w0 = np.cumsum(counts_f)[:-1]
    w1 = np.cumsum(counts_f[::-1])[::-1][1:]
    cum_sum = np.cumsum(counts_f * bin_centers)
    total_sum = cum_sum[-1]

    valid = (w0 > 0.0) & (w1 > 0.0)
    if not np.any(valid):
        return 0.5 * (vmin + vmax)

    safe_w0 = np.where(w0 > 0.0, w0, 1.0)
    safe_w1 = np.where(w1 > 0.0, w1, 1.0)
    mean0 = np.where(valid, cum_sum[:-1] / safe_w0, 0.0)
    mean1 = np.where(valid, (total_sum - cum_sum[:-1]) / safe_w1, 0.0)
    between_var = w0 * w1 * (mean0 - mean1) ** 2

    best_idx = int(np.argmax(between_var))
    return float(bin_centers[best_idx])


def auto_spot_threshold(frame: np.ndarray) -> float:
    """Compute an automatic spot intensity threshold combining Otsu and `mean + 3*std`."""
    flat = np.asarray(frame, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmax + 1.0

    stat_thresh = float(np.mean(flat) + 3.0 * np.std(flat))
    otsu = otsu_threshold(flat)
    return max(otsu, stat_thresh)


def _max_filter_2d(frame: np.ndarray, radius: int) -> np.ndarray:
    """Pure-NumPy separable `(2*radius + 1) x (2*radius + 1)` 2D maximum filter."""
    r = max(1, int(radius))
    k = 2 * r + 1
    pad_x = np.pad(frame, ((0, 0), (r, r)), mode="constant", constant_values=-np.inf)
    max_x = np.lib.stride_tricks.sliding_window_view(pad_x, k, axis=1).max(axis=-1)
    pad_y = np.pad(max_x, ((r, r), (0, 0)), mode="constant", constant_values=-np.inf)
    return np.lib.stride_tricks.sliding_window_view(pad_y, k, axis=0).max(axis=-1)


def detect_spots(
    frame: np.ndarray,
    *,
    min_intensity: float = 0.0,
    spot_radius: int = 3,
) -> list[tuple[float, float, float]]:
    """Detect 2D local-maxima spots in `frame` with subpixel centroid refinement.

    Returns a list of `(x, y, peak_intensity)` tuples.
    """
    arr = np.asarray(frame, dtype=np.float64)
    if arr.ndim != 2 or arr.size == 0:
        return []

    r = max(1, int(spot_radius))
    thresh = (
        float(min_intensity)
        if min_intensity > 0.0
        else auto_spot_threshold(arr)
    )

    local_max = _max_filter_2d(arr, r)
    is_peak = (arr == local_max) & (arr > thresh) & np.isfinite(arr)
    ys, xs = np.nonzero(is_peak)
    if ys.size == 0:
        return []

    vals = arr[ys, xs]
    order = sorted(
        range(ys.size),
        key=lambda i: (-float(vals[i]), int(ys[i]), int(xs[i])),
    )

    # Greedy non-maximum suppression within `spot_radius` collapses flat-top ties
    accepted: list[tuple[int, int, float]] = []
    r_sq = float(r * r)
    for idx in order:
        py = int(ys[idx])
        px = int(xs[idx])
        pval = float(vals[idx])
        if any((py - ay) ** 2 + (px - ax) ** 2 <= r_sq for ay, ax, _ in accepted):
            continue
        accepted.append((py, px, pval))

    h, w = arr.shape
    spots: list[tuple[float, float, float]] = []
    for py, px, pval in accepted:
        y0 = max(0, py - r)
        y1 = min(h, py + r + 1)
        x0 = max(0, px - r)
        x1 = min(w, px + r + 1)
        patch = arr[y0:y1, x0:x1]
        bg = float(np.min(patch))
        weights = np.maximum(patch - bg, 0.0)
        w_sum = float(np.sum(weights))
        if w_sum > 0.0:
            yy, xx = np.mgrid[y0:y1, x0:x1]
            cx = float(np.sum(weights * xx) / w_sum)
            cy = float(np.sum(weights * yy) / w_sum)
        else:
            cx = float(px)
            cy = float(py)
        spots.append((cx, cy, pval))

    return spots


def link_tracks(
    detections_per_frame: list[list[tuple[float, float, float]]],
    *,
    max_displacement: float = 10.0,
    min_track_length: int = 3,
) -> list[list[tuple[int, float, float, float]]]:
    """Link per-frame detections into tracks via greedy nearest-neighbor assignment.

    Each returned track is a chronological list of `(frame_index_0based, x, y, intensity)`.
    """
    max_disp = max(0.0, float(max_displacement))
    min_len = max(1, int(min_track_length))

    active: list[list[tuple[int, float, float, float]]] = []
    finished: list[list[tuple[int, float, float, float]]] = []

    for frame_idx, dets in enumerate(detections_per_frame):
        if frame_idx == 0:
            active = [[(0, x, y, inten)] for x, y, inten in dets]
            continue

        if not active:
            active = [[(frame_idx, x, y, inten)] for x, y, inten in dets]
            continue

        if not dets:
            finished.extend(active)
            active = []
            continue

        prev_xy = np.array(
            [(tr[-1][1], tr[-1][2]) for tr in active], dtype=np.float64
        )
        curr_xy = np.array([(d[0], d[1]) for d in dets], dtype=np.float64)
        diff = prev_xy[:, None, :] - curr_xy[None, :, :]
        dists = np.hypot(diff[..., 0], diff[..., 1])

        cand_m, cand_k = np.nonzero(dists <= max_disp)
        pairs = sorted(
            (float(dists[m, k]), int(m), int(k))
            for m, k in zip(cand_m.tolist(), cand_k.tolist(), strict=False)
        )

        matched_m: set[int] = set()
        matched_k: set[int] = set()
        next_active: list[list[tuple[int, float, float, float]]] = []

        for _, m, k in pairs:
            if m in matched_m or k in matched_k:
                continue
            matched_m.add(m)
            matched_k.add(k)
            x, y, inten = dets[k]
            track = active[m]
            track.append((frame_idx, x, y, inten))
            next_active.append(track)

        for m, track in enumerate(active):
            if m not in matched_m:
                finished.append(track)

        for k, (x, y, inten) in enumerate(dets):
            if k not in matched_k:
                next_active.append([(frame_idx, x, y, inten)])

        active = next_active

    finished.extend(active)
    kept = [tr for tr in finished if len(tr) >= min_len]
    kept.sort(key=lambda tr: (tr[0][0], tr[0][1], tr[0][2]))
    return kept


def compute_track_metrics(
    tracks: list[list[tuple[int, float, float, float]]],
    *,
    image_title: str = "",
) -> list[dict[str, float | str]]:
    """Compute per-track kinematic metrics for `ResultsTable` export."""
    rows: list[dict[str, float | str]] = []
    for track_id, tr in enumerate(tracks, start=1):
        n_frames = len(tr)
        start_frame = tr[0][0] + 1
        end_frame = tr[-1][0] + 1
        xs = np.array([pt[1] for pt in tr], dtype=np.float64)
        ys = np.array([pt[2] for pt in tr], dtype=np.float64)

        if n_frames >= 2:
            dx = np.diff(xs)
            dy = np.diff(ys)
            step_sq = dx * dx + dy * dy
            steps = np.sqrt(step_sq)
            total_distance = float(np.sum(steps))
            net_displacement = float(math.hypot(xs[-1] - xs[0], ys[-1] - ys[0]))
            mean_speed = float(total_distance / (n_frames - 1))
            msd_lag1 = float(np.mean(step_sq))
        else:
            total_distance = 0.0
            net_displacement = 0.0
            mean_speed = 0.0
            msd_lag1 = 0.0

        label = (
            f"{image_title}:Track_{track_id}"
            if image_title
            else f"Track_{track_id}"
        )
        rows.append(
            {
                "Label": label,
                "TrackID": float(track_id),
                "N_Frames": float(n_frames),
                "StartFrame": float(start_frame),
                "EndFrame": float(end_frame),
                "TotalDistance": total_distance,
                "NetDisplacement": net_displacement,
                "MeanSpeed": mean_speed,
                "MSD_Lag1": msd_lag1,
            }
        )
    return rows


def build_track_overlay(
    tracks: list[list[tuple[int, float, float, float]]],
) -> list[roi_module.Roi]:
    """Build color-coded `POLYLINE` `PolygonRoi` entries for each track."""
    overlay_rois: list[roi_module.Roi] = []
    for track_id, tr in enumerate(tracks, start=1):
        xs = [float(pt[1]) for pt in tr]
        ys = [float(pt[2]) for pt in tr]
        roi_type = roi_module.POLYLINE if len(tr) >= 2 else roi_module.POINT
        track_roi = roi_module.polygon_roi_from_points(
            xs, ys, roi_type, sub_pixel=True
        )
        track_roi.name = f"Track_{track_id}"
        track_roi.stroke_color = TRACK_COLORS[
            (track_id - 1) % len(TRACK_COLORS)
        ]
        track_roi.stroke_width = 1.5
        track_roi.position = 0
        overlay_rois.append(track_roi)
    return overlay_rois


def _extract_frames(imp: ImagePlus) -> np.ndarray:
    """Extract a 3D `(N, H, W)` float64 frame stack from `imp` via `fijera.api.to_numpy`."""
    arr5d = api.to_numpy(imp, hyperstack=True)
    if imp.image_type == COLOR_RGB:
        arr5d = np.asarray(arr5d, dtype=np.float64).mean(axis=-1)
    else:
        arr5d = np.asarray(arr5d, dtype=np.float64)

    n_t, n_z, n_c, h, w = arr5d.shape
    cur_c, cur_z, cur_t = imp.position_from_index(imp.current_slice)

    if n_t > 1:
        return arr5d[:, cur_z - 1, cur_c - 1, :, :]
    if n_z > 1:
        return arr5d[cur_t - 1, :, cur_c - 1, :, :]
    if n_c > 1:
        return arr5d[cur_t - 1, cur_z - 1, :, :, :]
    return arr5d.reshape(1, h, w)


class SimpleParticleTracker:
    """Fijera PlugIn performing 2D spot detection, nearest-neighbor tracking, and overlay rendering."""

    def run(self, arg: str = "") -> None:
        imp = api.active_image()
        if imp is None:
            IJ.error("Simple Particle Tracker", "No image open.")
            return

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Simple Particle Tracker")
            gd.add_numeric_field("Min_intensity (0=auto):", 0.0, 2)
            gd.add_numeric_field("Spot_radius (px):", 3, 0)
            gd.add_numeric_field("Max_displacement (px/frame):", 10.0, 2)
            gd.add_numeric_field("Min_track_length (frames):", 3, 0)
            gd.add_checkbox("Add_overlay", True)
            gd.show_dialog()
            if gd.was_canceled:
                return

            raw_min_int = gd.get_next_number()
            min_intensity = (
                max(0.0, float(raw_min_int))
                if not math.isnan(raw_min_int)
                else 0.0
            )
            raw_radius = gd.get_next_number()
            spot_radius = (
                max(1, int(round(raw_radius)))
                if not math.isnan(raw_radius)
                else 3
            )
            raw_max_disp = gd.get_next_number()
            max_displacement = (
                max(0.0, float(raw_max_disp))
                if not math.isnan(raw_max_disp)
                else 10.0
            )
            raw_min_len = gd.get_next_number()
            min_track_length = (
                max(1, int(round(raw_min_len)))
                if not math.isnan(raw_min_len)
                else 3
            )
            add_overlay = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        frames = _extract_frames(imp)
        n_frames = int(frames.shape[0])

        detections_per_frame: list[list[tuple[float, float, float]]] = []
        for idx in range(n_frames):
            IJ.show_progress_index(idx, max(n_frames, 1))
            detections_per_frame.append(
                detect_spots(
                    frames[idx],
                    min_intensity=min_intensity,
                    spot_radius=spot_radius,
                )
            )
        IJ.show_progress(1.0)

        tracks = link_tracks(
            detections_per_frame,
            max_displacement=max_displacement,
            min_track_length=min_track_length,
        )
        rows = compute_track_metrics(tracks, image_title=imp.title)

        rt = api.dicts_to_results(rows, title="Results", show=True)
        analyzer.set_results_table(rt)

        if add_overlay:
            imp.set_overlay(build_track_overlay(tracks))

        IJ.show_status(
            f"Tracked {len(tracks)} particle(s) across {n_frames} frame(s)"
        )


def get_plugins() -> list[dict[str, object]]:
    """Return `fijera.plugins` entry-point descriptors for `SimpleParticleTracker`."""
    return [
        {
            "menu": MENU_PATH,
            "label": COMMAND_LABEL,
            "command": SimpleParticleTracker,
            "arg": "",
        }
    ]


def register_pyfiji_plugin(menus) -> list[dict[str, object]]:
    """Entry-point hook compatible with `fijera.ext.entry_points`."""
    return get_plugins()
