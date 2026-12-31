"""NOT A TRANSCRIPTION — cleanroom Layer-B ROI, label, GeoJSON/QuPath, OME-NGFF labels, Cellpose, and Napari annotations interop.

Implemented in 100% pure NumPy and Python stdlib (zero `PySide6`, `scipy`, `shapely`,
`cellpose`, or `napari` imports; optional `zarr` / `dask` are lazy-imported only as
fallbacks when needed):
  * `load_rois` / `save_rois`: ImageJ `.roi` and `RoiSet.zip` archive I/O preserving
    entry order and deduplicating archive member names.
  * `rois_to_geojson` / `geojson_to_rois` / `labels_to_geojson`: QuPath-compatible
    GeoJSON `FeatureCollection` bridge supporting `RECTANGLE`, `OVAL`, `POLYGON`,
    `FREEROI`, `TRACED_ROI`, `LINE`, `POLYLINE`, `POINT`, `Polygon` with holes
    (`ShapeRoi`), `MultiPolygon` (`ShapeRoi`), `LineString`, `Point`, and `MultiPoint`.
  * `save_ome_zarr_labels` / `open_ome_zarr_labels`: OME-NGFF v0.4 (Zarr v2) and v0.5
    (Zarr v3) `labels/<name>` group read/write with `image-label` metadata and exact
    nearest-neighbor 2x label pyramids.
  * `load_cellpose_seg`: safe Cellpose `*_seg.npy` loader without requiring `cellpose`.
  * `annotations_to_napari_layer` / `annotations_from_napari_layer`: zero-dependency
    multi-type Napari layer bridge for `"image"`, `"labels"`, `"shapes"`, `"points"`,
    and `"tracks"`.
  * `from_dask`: materialize a `dask.array.Array` (or duck-typed `.compute()` array)
    into a calibrated `ImagePlus` with explicit or inferred axis order without requiring
    `dask` at import time.
"""
from __future__ import annotations

import builtins
import collections
import importlib
import json
import math
import os
import pathlib
import pickle
import re
import shutil
import tempfile
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from numbers import Real
from typing import Any

import numpy as np

from pyfiji.ext import readers, zarr_writer
from pyfiji.ext.smlm import Emitter
from pyfiji.ext.tracking import Spot, Track, _build_track
from pyfiji.ij1 import (
    color_processor,
    image_processor,
    roi as roi_module,
    roi_decoder,
    roi_encoder,
    roi_manager,
    shape_roi,
    threshold_to_selection,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import (
    ANGLE,
    COMPOSITE,
    FREELINE,
    FREEROI,
    LINE,
    OVAL,
    POINT,
    POLYGON,
    POLYLINE,
    RECTANGLE,
    TRACED_ROI,
    Roi,
)

__all__ = [
    "annotations_from_napari_layer",
    "annotations_to_napari_layer",
    "from_dask",
    "geojson_to_rois",
    "labels_to_geojson",
    "load_cellpose_seg",
    "load_rois",
    "open_ome_zarr_labels",
    "rois_to_geojson",
    "save_ome_zarr_labels",
    "save_rois",
]

_VALID_NAPARI_LAYER_TYPES = frozenset({"image", "labels", "shapes", "points", "tracks"})


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _iter_rois(rois: Roi | Overlay | roi_manager.RoiManager | Iterable[Roi | None]) -> list[Roi]:
    if isinstance(rois, Roi):
        return [rois]
    if isinstance(rois, roi_manager.RoiManager):
        return [r for r in rois.get_rois_as_array() if r is not None]
    out: list[Roi] = []
    for item in rois:
        if item is None:
            continue
        if not isinstance(item, Roi):
            raise TypeError(f"Expected Roi instances, got {type(item).__name__}")
        out.append(item)
    return out


def _parse_roi_properties(props_str: str | None) -> dict[str, Any]:
    """Parse `Roi.properties` (`"key: value\\n"` lines or JSON object) into a dict."""
    if not props_str or not isinstance(props_str, str):
        return {}
    stripped = props_str.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            pass
    out: dict[str, Any] = {}
    for raw_line in props_str.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "!")):
            continue
        sep_idx = -1
        for i, ch in enumerate(line):
            if ch in (":", "="):
                sep_idx = i
                break
        if sep_idx == -1:
            out[line] = ""
        else:
            key = line[:sep_idx].strip()
            val_raw = line[sep_idx + 1 :].lstrip()
            val: Any = val_raw
            if val_raw and val_raw[0] in ("{", "["):
                try:
                    val = json.loads(val_raw)
                except ValueError:
                    val = val_raw
            elif val_raw in ("true", "false"):
                val = val_raw == "true"
            elif re.fullmatch(r"-?\d+", val_raw):
                try:
                    val = int(val_raw)
                except ValueError:
                    val = val_raw
            out[key] = val
    return out


def _format_roi_properties(props: Mapping[str, Any]) -> str | None:
    """Format a property dict into ImageJ `Roi.properties` (`"key: value\\n"`)."""
    if not props:
        return None
    lines: list[str] = []
    for key in sorted(props):
        val = props[key]
        if val is None:
            continue
        if isinstance(val, bool):
            val_str = "true" if val else "false"
        elif isinstance(val, (dict, list, tuple)):
            val_str = json.dumps(val, separators=(",", ":"))
        else:
            val_str = str(val).replace("\r", " ").replace("\n", " ")
        lines.append(f"{key}: {val_str}\n")
    return "".join(lines) if lines else None


def _normalize_classification(
    classification: str | Mapping[str, Any] | None,
    stroke_color: tuple[int, int, int] | None = None,
) -> dict[str, Any] | None:
    if classification is None:
        return None
    if isinstance(classification, Mapping):
        out = dict(classification)
        if "name" not in out and out:
            out["name"] = str(next(iter(out.values())))
        if "color" not in out and stroke_color is not None:
            out["color"] = [int(stroke_color[0]), int(stroke_color[1]), int(stroke_color[2])]
        return out
    name = str(classification)
    if not name:
        return None
    out_cls: dict[str, Any] = {"name": name}
    if stroke_color is not None:
        out_cls["color"] = [int(stroke_color[0]), int(stroke_color[1]), int(stroke_color[2])]
    return out_cls


def _mask_to_roi_cropped(sub_mask: np.ndarray, y0: int, x0: int) -> Roi | None:
    """Convert a tight non-empty 2D boolean sub-mask at `(y0, x0)` to an ImageJ `Roi`."""
    u8 = np.where(sub_mask, np.uint8(255), np.uint8(0))
    plane = image_processor.Plane(u8, GRAY8)
    roi = threshold_to_selection.convert(plane, 255, 255)
    if roi is not None and (x0 != 0 or y0 != 0):
        roi.set_location(roi.x + x0, roi.y + y0)
    return roi


def _labels_2d_to_rois(arr: np.ndarray) -> list[Roi]:
    """Convert a 2D integer label array (`0` = background, `>0` = objects) into `Roi`s."""
    if arr.ndim != 2:
        raise ValueError(f"labels must be a 2-D array; got shape {arr.shape}")
    if not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"labels must have an integer dtype; got {arr.dtype}")

    pos_y, pos_x = np.nonzero(arr > 0)
    rois: list[Roi] = []
    if pos_y.size == 0:
        return rois

    pos_vals = arr[pos_y, pos_x]
    unique_ids, inv = np.unique(pos_vals, return_inverse=True)
    n_labels = unique_ids.size
    h, w = arr.shape
    min_y = np.full(n_labels, h, dtype=np.intp)
    max_y = np.full(n_labels, -1, dtype=np.intp)
    min_x = np.full(n_labels, w, dtype=np.intp)
    max_x = np.full(n_labels, -1, dtype=np.intp)
    np.minimum.at(min_y, inv, pos_y)
    np.maximum.at(max_y, inv, pos_y)
    np.minimum.at(min_x, inv, pos_x)
    np.maximum.at(max_x, inv, pos_x)

    for idx in range(n_labels):
        label_id = int(unique_ids[idx])
        y0 = int(min_y[idx])
        y1 = int(max_y[idx]) + 1
        x0 = int(min_x[idx])
        x1 = int(max_x[idx]) + 1
        sub_mask = arr[y0:y1, x0:x1] == label_id
        roi = _mask_to_roi_cropped(sub_mask, y0, x0)
        if roi is None:
            continue
        roi.name = f"label-{label_id}"
        rois.append(roi)
    return rois


# ---------------------------------------------------------------------------
# 1. ImageJ .roi & .zip (RoiSet.zip) I/O
# ---------------------------------------------------------------------------


def load_rois(path: str | os.PathLike[str]) -> list[Roi]:
    """Load ImageJ ROIs from a single `.roi` file or a `.zip` (`RoiSet.zip`) archive.

    Preserves archive entry order when reading `.zip` files.
    """
    p = pathlib.Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"ROI file not found: {p}")

    suffix = p.suffix.lower()
    if suffix == ".roi":
        data = p.read_bytes()
        return [roi_decoder.decode(data, name=p.stem)]

    if suffix == ".zip":
        rois: list[Roi] = []
        with zipfile.ZipFile(p, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                entry_name = info.filename
                if entry_name.startswith("__MACOSX/"):
                    continue
                if not entry_name.lower().endswith(".roi"):
                    continue
                stem = pathlib.PurePosixPath(entry_name.replace("\\", "/")).stem
                data = zf.read(info)
                rois.append(roi_decoder.decode(data, name=stem))
        return rois

    raise ValueError(f"Unsupported ROI file extension {p.suffix!r} (expected .roi or .zip)")


def save_rois(
    rois: Roi | Iterable[Roi | None],
    path: str | os.PathLike[str],
) -> pathlib.Path:
    """Save one or more `Roi` objects to a `.roi` file or `.zip` (`RoiSet.zip`) archive.

    Preserves ROI order and deduplicates archive member names when writing `.zip`.
    """
    roi_list = _iter_rois(rois)
    p = pathlib.Path(path)
    suffix = p.suffix.lower()

    if suffix == ".roi":
        if len(roi_list) != 1:
            raise ValueError(
                f"Saving a single .roi file requires exactly 1 ROI; got {len(roi_list)}"
            )
        p.parent.mkdir(parents=True, exist_ok=True)
        roi_encoder.write(roi_list[0], p)
        return p

    if suffix == ".zip":
        p.parent.mkdir(parents=True, exist_ok=True)
        used_names: set[str] = set()
        with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for idx, roi in enumerate(roi_list):
                raw_name = roi.name.strip() if isinstance(roi.name, str) and roi.name.strip() else ""
                if raw_name.lower().endswith(".roi"):
                    raw_name = raw_name[:-4]
                base_stem = re.sub(r"[\\/:*?\"<>|]+", "_", raw_name) if raw_name else f"roi-{idx + 1:04d}"
                if not base_stem:
                    base_stem = f"roi-{idx + 1:04d}"

                candidate = base_stem
                counter = 2
                while candidate.lower() in used_names:
                    candidate = f"{base_stem}-{counter}"
                    counter += 1
                used_names.add(candidate.lower())

                data = roi_encoder.save_as_byte_array(roi)
                if data is None:
                    continue
                zinfo = zipfile.ZipInfo(f"{candidate}.roi")
                zinfo.create_system = 0
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zinfo, data)
        return p

    raise ValueError(f"Unsupported ROI file extension {p.suffix!r} (expected .roi or .zip)")


# ---------------------------------------------------------------------------
# 2. GeoJSON & QuPath Polygon/Hole Interop
# ---------------------------------------------------------------------------


def _ring_signed_area(ring: Sequence[Sequence[float]]) -> float:
    n = len(ring)
    if n < 3:
        return 0.0
    area2 = 0.0
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        area2 += x1 * y2 - x2 * y1
    return 0.5 * area2


def _close_ring(pts: Sequence[Sequence[float]]) -> list[list[float]]:
    ring = [[float(p[0]), float(p[1])] for p in pts]
    if not ring:
        return ring
    if ring[0] != ring[-1]:
        ring.append([ring[0][0], ring[0][1]])
    return ring


def _ensure_ring_orientation(ring: list[list[float]], *, ccw: bool) -> list[list[float]]:
    if len(ring) < 4:
        return ring
    open_pts = ring[:-1]
    area = _ring_signed_area(open_pts)
    is_ccw = area >= 0.0
    if is_ccw != ccw:
        reversed_pts = list(reversed(open_pts))
        reversed_pts.append([reversed_pts[0][0], reversed_pts[0][1]])
        return reversed_pts
    return ring


def _point_in_ring(px: float, py: float, ring: Sequence[Sequence[float]]) -> bool:
    """Ray-casting point-in-polygon test on an open or closed ring."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > py) != (yj > py):
            x_int = (xj - xi) * (py - yi) / (yj - yi) + xi
            if px < x_int:
                inside = not inside
        j = i
    return inside


def _interior_point_of_ring(ring: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Return a point guaranteed to lie strictly inside a simple polygon ring."""
    pts = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
    n = len(pts)
    if n == 0:
        return 0.0, 0.0
    if n < 3:
        return float(pts[0][0]), float(pts[0][1])

    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    if _point_in_ring(cx, cy, pts):
        return cx, cy

    ys_sorted = sorted({float(p[1]) for p in pts})
    for k in range(len(ys_sorted) - 1):
        y_mid = 0.5 * (ys_sorted[k] + ys_sorted[k + 1])
        xs_cross: list[float] = []
        j = n - 1
        for i in range(n):
            xi, yi = float(pts[i][0]), float(pts[i][1])
            xj, yj = float(pts[j][0]), float(pts[j][1])
            if (yi > y_mid) != (yj > y_mid):
                xs_cross.append((xj - xi) * (y_mid - yi) / (yj - yi) + xi)
            j = i
        if len(xs_cross) >= 2:
            xs_cross.sort()
            x_mid = 0.5 * (xs_cross[0] + xs_cross[1])
            if _point_in_ring(x_mid, y_mid, pts):
                return x_mid, y_mid
    return float(pts[0][0]), float(pts[0][1])


def _rdp_simplify_open(pts: list[list[float]], tol: float) -> list[list[float]]:
    if len(pts) <= 2:
        return pts
    ax, ay = pts[0]
    bx, by = pts[-1]
    dx, dy = bx - ax, by - ay
    seg_len_sq = dx * dx + dy * dy
    max_d2 = -1.0
    split_idx = -1
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        if seg_len_sq == 0.0:
            d2 = (px - ax) ** 2 + (py - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
            proj_x = ax + t * dx
            proj_y = ay + t * dy
            d2 = (px - proj_x) ** 2 + (py - proj_y) ** 2
        if d2 > max_d2:
            max_d2 = d2
            split_idx = i
    if max_d2 > tol * tol and split_idx != -1:
        left = _rdp_simplify_open(pts[: split_idx + 1], tol)
        right = _rdp_simplify_open(pts[split_idx:], tol)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def _simplify_closed_ring(ring: list[list[float]], tol: float) -> list[list[float]]:
    if tol <= 0.0 or len(ring) <= 5:
        return ring
    open_pts = ring[:-1] if ring[0] == ring[-1] else list(ring)
    if len(open_pts) <= 4:
        return _close_ring(open_pts)
    # Split at the farthest vertex from index 0 so closed ring simplifies cleanly.
    p0x, p0y = open_pts[0]
    far_idx = max(
        range(1, len(open_pts)),
        key=lambda i: (open_pts[i][0] - p0x) ** 2 + (open_pts[i][1] - p0y) ** 2,
    )
    first_half = _rdp_simplify_open(open_pts[: far_idx + 1], tol)
    second_half = _rdp_simplify_open([*open_pts[far_idx:], open_pts[0]], tol)
    simplified = first_half[:-1] + second_half[:-1]
    if len(simplified) < 3:
        return _close_ring(open_pts)
    return _close_ring(simplified)


def _shape_roi_to_polygons(roi: Roi) -> list[list[list[list[float]]]]:
    """Decompose a `ShapeRoi` (`COMPOSITE`) into GeoJSON polygons `[outer, *holes]`."""
    res = shape_roi.get_float_polygon(roi, shape_roi.FLATNESS, True, False, True)
    if res is None:
        return []
    xp, yp, n = res
    raw_rings: list[list[list[float]]] = []
    cur: list[list[float]] = []
    for i in range(n):
        vx, vy = float(xp[i]), float(yp[i])
        if math.isnan(vx) or math.isnan(vy):
            if len(cur) >= 3:
                raw_rings.append(cur)
            cur = []
        else:
            cur.append([vx, vy])
    if len(cur) >= 3:
        raw_rings.append(cur)

    if not raw_rings:
        return []

    if len(raw_rings) == 1:
        outer = _ensure_ring_orientation(_close_ring(raw_rings[0]), ccw=True)
        return [[outer]]

    areas = [abs(_ring_signed_area(r)) for r in raw_rings]
    samples = [_interior_point_of_ring(r) for r in raw_rings]

    # Count how many other rings contain each ring's interior point.
    # Even nesting depth -> exterior shell; odd nesting depth -> hole in smallest containing outer shell.
    containers: list[list[int]] = []
    for i, (sx, sy) in enumerate(samples):
        enclosing = [
            j
            for j in range(len(raw_rings))
            if j != i and areas[j] > areas[i] and _point_in_ring(sx, sy, raw_rings[j])
        ]
        containers.append(enclosing)

    shells: dict[int, list[list[list[float]]]] = {}
    holes_for: dict[int, list[int]] = {}
    for i, enclosing in enumerate(containers):
        depth = len(enclosing)
        if depth % 2 == 0:
            shells[i] = [_ensure_ring_orientation(_close_ring(raw_rings[i]), ccw=True)]
            holes_for.setdefault(i, [])
        else:
            # Direct parent is the smallest enclosing ring (which has depth - 1, even).
            parent = min(enclosing, key=lambda j: areas[j])
            holes_for.setdefault(parent, []).append(i)

    polygons: list[list[list[list[float]]]] = []
    for shell_idx in sorted(shells):
        rings_for_poly = list(shells[shell_idx])
        for hole_idx in holes_for.get(shell_idx, []):
            rings_for_poly.append(
                _ensure_ring_orientation(_close_ring(raw_rings[hole_idx]), ccw=False)
            )
        polygons.append(rings_for_poly)
    return polygons


def _roi_to_geojson_geometry(roi: Roi) -> dict[str, Any]:
    """Convert a single ImageJ `Roi` into a GeoJSON `geometry` dict."""
    if roi.type == RECTANGLE:
        if roi.corner_diameter > 0:
            bx, by, bw, bh = roi.float_bounds()
            rr_path = roi_module._round_rect_path(bx, by, bw, bh, float(roi.corner_diameter))
            res = shape_roi.get_float_polygon(
                shape_roi.new(rr_path), shape_roi.FLATNESS, False, False, True
            )
            if res is not None and res[2] >= 3:
                pts = [[float(res[0][i]), float(res[1][i])] for i in range(res[2])]
                ring = _ensure_ring_orientation(_close_ring(pts), ccw=True)
                return {"type": "Polygon", "coordinates": [ring]}
        bx, by, bw, bh = roi.float_bounds()
        ring = _close_ring(
            [
                [bx, by],
                [bx + bw, by],
                [bx + bw, by + bh],
                [bx, by + bh],
            ]
        )
        return {"type": "Polygon", "coordinates": [_ensure_ring_orientation(ring, ccw=True)]}

    if roi.type == OVAL:
        fxs, fys = roi.float_polygon()
        if fxs and len(fxs) >= 3:
            pts = [[float(px), float(py)] for px, py in zip(fxs, fys, strict=False)]
        else:
            bx, by, bw, bh = roi.float_bounds()
            cx, cy = bx + 0.5 * bw, by + 0.5 * bh
            rx, ry = 0.5 * bw, 0.5 * bh
            pts = [
                [cx + rx * math.cos(2.0 * math.pi * k / 64.0), cy + ry * math.sin(2.0 * math.pi * k / 64.0)]
                for k in range(64)
            ]
        ring = _ensure_ring_orientation(_close_ring(pts), ccw=True)
        return {"type": "Polygon", "coordinates": [ring]}

    if roi.type in (POLYGON, FREEROI, TRACED_ROI):
        if roi.x_spline is not None and roi.y_spline is not None:
            pts = [[float(px), float(py)] for px, py in zip(roi.x_spline, roi.y_spline, strict=False)]
        elif roi.xs and roi.ys:
            pts = [[float(px), float(py)] for px, py in zip(roi.xs, roi.ys, strict=False)]
        else:
            bx, by, bw, bh = roi.float_bounds()
            pts = [[bx, by], [bx + bw, by], [bx + bw, by + bh], [bx, by + bh]]
        ring = _ensure_ring_orientation(_close_ring(pts), ccw=True)
        return {"type": "Polygon", "coordinates": [ring]}

    if roi.type == COMPOSITE:
        polys = _shape_roi_to_polygons(roi)
        if not polys:
            bx, by, bw, bh = roi.float_bounds()
            ring = _close_ring([[bx, by], [bx + bw, by], [bx + bw, by + bh], [bx, by + bh]])
            return {"type": "Polygon", "coordinates": [_ensure_ring_orientation(ring, ccw=True)]}
        if len(polys) == 1:
            return {"type": "Polygon", "coordinates": polys[0]}
        return {"type": "MultiPolygon", "coordinates": polys}

    if roi.type == LINE:
        x1, y1, x2, y2 = roi_module.line_ends(roi)
        return {"type": "LineString", "coordinates": [[float(x1), float(y1)], [float(x2), float(y2)]]}

    if roi.type in (POLYLINE, FREELINE, ANGLE):
        if roi.x_spline is not None and roi.y_spline is not None:
            pts = [[float(px), float(py)] for px, py in zip(roi.x_spline, roi.y_spline, strict=False)]
        elif roi.xs and roi.ys:
            pts = [[float(px), float(py)] for px, py in zip(roi.xs, roi.ys, strict=False)]
        else:
            pts = [[float(roi.x), float(roi.y)]]
        return {"type": "LineString", "coordinates": pts}

    if roi.type == POINT:
        xs = roi.xs if roi.xs else (roi.x,)
        ys = roi.ys if roi.ys else (roi.y,)
        pts = [[float(px), float(py)] for px, py in zip(xs, ys, strict=False)]
        if len(pts) == 1:
            return {"type": "Point", "coordinates": pts[0]}
        return {"type": "MultiPoint", "coordinates": pts}

    bx, by, bw, bh = roi.float_bounds()
    ring = _close_ring([[bx, by], [bx + bw, by], [bx + bw, by + bh], [bx, by + bh]])
    return {"type": "Polygon", "coordinates": [ring]}


def rois_to_geojson(
    rois: Roi | Overlay | roi_manager.RoiManager | Iterable[Roi | None],
    *,
    properties: Sequence[Mapping[str, Any]] | None = None,
    object_type: str = "annotation",
    classification: str | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize ImageJ `Roi`s into a QuPath-compatible GeoJSON `FeatureCollection`.

    Supports `RECTANGLE`, `OVAL`, `POLYGON`, `FREEROI`, `TRACED_ROI`, `LINE`, `POLYLINE`,
    `FREELINE`, `ANGLE`, `POINT`, and `ShapeRoi` (`COMPOSITE`) polygons with interior
    holes or multiple disjoint components (`MultiPolygon`).
    """
    roi_list = _iter_rois(rois)
    if properties is not None:
        prop_seq = list(properties)
        if len(prop_seq) != len(roi_list):
            raise ValueError(
                f"properties has {len(prop_seq)} entries for {len(roi_list)} ROIs"
            )
    else:
        prop_seq = [{} for _ in roi_list]

    features: list[dict[str, Any]] = []
    for idx, roi in enumerate(roi_list):
        stored_props = _parse_roi_properties(roi.properties)
        override_props = dict(prop_seq[idx]) if prop_seq[idx] else {}

        merged_props: dict[str, Any] = {}
        for k, v in stored_props.items():
            merged_props[k] = v
        for k, v in override_props.items():
            merged_props[k] = v

        resolved_obj_type = merged_props.pop("objectType", None) or object_type
        merged_props["objectType"] = str(resolved_obj_type)

        if "name" not in merged_props and roi.name:
            merged_props["name"] = roi.name

        cls_raw = merged_props.pop("classification", None)
        if cls_raw is None:
            cls_raw = classification
        cls_norm = _normalize_classification(cls_raw, roi.stroke_color)
        if cls_norm is not None:
            merged_props["classification"] = cls_norm

        feature: dict[str, Any] = {
            "type": "Feature",
            "geometry": _roi_to_geojson_geometry(roi),
            "properties": merged_props,
        }
        if roi.name:
            feature["id"] = roi.name
        elif "name" in merged_props:
            feature["id"] = str(merged_props["name"])
        features.append(feature)

    return {
        "type": "FeatureCollection",
        "features": features,
    }


def _strip_closing_vertex(ring: Sequence[Sequence[float]]) -> list[tuple[float, float]]:
    pts = [(float(p[0]), float(p[1])) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def _make_polygon_roi_from_ring(ring: Sequence[Sequence[float]]) -> Roi | None:
    pts = _strip_closing_vertex(ring)
    if len(pts) < 3:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    is_int = all(float(v).is_integer() for v in xs) and all(float(v).is_integer() for v in ys)
    if is_int:
        return roi_module.polygon_roi_from_points(
            [int(v) for v in xs], [int(v) for v in ys], POLYGON, sub_pixel=False
        )
    return roi_module.polygon_roi_from_points(xs, ys, POLYGON, sub_pixel=True)


def _geometry_to_roi(geom: Mapping[str, Any]) -> Roi | None:
    gtype = geom.get("type")
    coords = geom.get("coordinates")

    if gtype == "Polygon":
        if not isinstance(coords, Sequence) or not coords:
            return None
        if len(coords) == 1:
            return _make_polygon_roi_from_ring(coords[0])
        path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
        appended = 0
        for ring in coords:
            pts = _strip_closing_vertex(ring)
            if len(pts) >= 3:
                path.append_polygon([p[0] for p in pts], [p[1] for p in pts], len(pts))
                appended += 1
        if appended == 0:
            return None
        return shape_roi.new(path)

    if gtype == "MultiPolygon":
        if not isinstance(coords, Sequence) or not coords:
            return None
        path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
        appended = 0
        for poly in coords:
            if not isinstance(poly, Sequence):
                continue
            for ring in poly:
                pts = _strip_closing_vertex(ring)
                if len(pts) >= 3:
                    path.append_polygon([p[0] for p in pts], [p[1] for p in pts], len(pts))
                    appended += 1
        if appended == 0:
            return None
        return shape_roi.new(path)

    if gtype == "LineString":
        if not isinstance(coords, Sequence) or len(coords) < 2:
            return None
        if len(coords) == 2:
            return roi_module.line_roi(
                float(coords[0][0]),
                float(coords[0][1]),
                float(coords[1][0]),
                float(coords[1][1]),
            )
        xs = [float(p[0]) for p in coords]
        ys = [float(p[1]) for p in coords]
        is_int = all(float(v).is_integer() for v in xs) and all(float(v).is_integer() for v in ys)
        if is_int:
            return roi_module.polygon_roi_from_points(
                [int(v) for v in xs], [int(v) for v in ys], POLYLINE, sub_pixel=False
            )
        return roi_module.polygon_roi_from_points(xs, ys, POLYLINE, sub_pixel=True)

    if gtype == "MultiLineString":
        if not isinstance(coords, Sequence) or not coords:
            return None
        if len(coords) == 1:
            return _geometry_to_roi({"type": "LineString", "coordinates": coords[0]})
        path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
        for line_pts in coords:
            if len(line_pts) < 2:
                continue
            path.move_to(float(line_pts[0][0]), float(line_pts[0][1]))
            for p in line_pts[1:]:
                path.line_to(float(p[0]), float(p[1]))
        return shape_roi.new(path) if path.segments else None

    if gtype == "Point":
        if not isinstance(coords, Sequence) or len(coords) < 2:
            return None
        return roi_module.make_point_roi([float(coords[0])], [float(coords[1])])

    if gtype == "MultiPoint":
        if not isinstance(coords, Sequence) or not coords:
            return None
        return roi_module.make_point_roi(
            [float(p[0]) for p in coords],
            [float(p[1]) for p in coords],
        )

    raise ValueError(f"Unsupported GeoJSON geometry type: {gtype!r}")


def _apply_geojson_feature_props(roi: Roi, feature: Mapping[str, Any]) -> None:
    raw_props = feature.get("properties")
    props = dict(raw_props) if isinstance(raw_props, Mapping) else {}

    name_val = props.pop("name", None)
    if name_val is not None and str(name_val):
        roi.name = str(name_val)
    elif feature.get("id") is not None:
        roi.name = str(feature["id"])

    cls_val = props.get("classification")
    if isinstance(cls_val, Mapping):
        color = cls_val.get("color")
        if (
            roi.stroke_color is None
            and isinstance(color, Sequence)
            and not isinstance(color, (str, bytes))
            and len(color) >= 3
        ):
            roi.stroke_color = (int(color[0]) & 0xFF, int(color[1]) & 0xFF, int(color[2]) & 0xFF)
    elif "color" in props and roi.stroke_color is None:
        color = props["color"]
        if isinstance(color, Sequence) and not isinstance(color, (str, bytes)) and len(color) >= 3:
            roi.stroke_color = (int(color[0]) & 0xFF, int(color[1]) & 0xFF, int(color[2]) & 0xFF)

    formatted = _format_roi_properties(props)
    if formatted is not None:
        roi.properties = formatted


def geojson_to_rois(geojson_or_path: Mapping[str, Any] | str | os.PathLike[str]) -> list[Roi]:
    """Parse a GeoJSON dict or `.geojson`/`.json` file into ImageJ `Roi` objects.

    Supports `FeatureCollection`, `Feature`, and bare `Geometry` objects including
    `Polygon` with interior holes (`ShapeRoi`), `MultiPolygon` (`ShapeRoi`),
    `LineString`, `MultiLineString`, `Point`, and `MultiPoint`. Restores `Roi.name`
    and QuPath `properties.objectType` / `properties.classification` onto `Roi.properties`.
    """
    if isinstance(geojson_or_path, Mapping):
        doc: Any = geojson_or_path
    else:
        raw_str: Any = os.fspath(geojson_or_path)
        if isinstance(raw_str, str) and raw_str.lstrip().startswith("{"):
            p_maybe = pathlib.Path(raw_str) if len(raw_str) < 260 else None
            if p_maybe is not None and p_maybe.is_file():
                doc = json.loads(p_maybe.read_text(encoding="utf-8"))
            else:
                doc = json.loads(raw_str)
        else:
            p = pathlib.Path(raw_str)
            if not p.is_file():
                raise FileNotFoundError(f"GeoJSON file not found: {p}")
            doc = json.loads(p.read_text(encoding="utf-8"))

    if not isinstance(doc, Mapping):
        raise ValueError(f"GeoJSON payload must be a JSON object; got {type(doc).__name__}")

    gj_type = doc.get("type")
    if gj_type == "FeatureCollection":
        features = doc.get("features")
        if isinstance(features, (str, bytes)) or not isinstance(features, Sequence):
            raise ValueError("GeoJSON FeatureCollection 'features' must be a list")
        rois: list[Roi] = []
        for feat in features:
            if not isinstance(feat, Mapping):
                continue
            geom = feat.get("geometry")
            if geom is None:
                continue
            if geom.get("type") == "GeometryCollection":
                for sub_g in geom.get("geometries") or ():
                    r = _geometry_to_roi(sub_g)
                    if r is not None:
                        _apply_geojson_feature_props(r, feat)
                        rois.append(r)
            else:
                r = _geometry_to_roi(geom)
                if r is not None:
                    _apply_geojson_feature_props(r, feat)
                    rois.append(r)
        return rois

    if gj_type == "Feature":
        geom = doc.get("geometry")
        if geom is None:
            return []
        if geom.get("type") == "GeometryCollection":
            out: list[Roi] = []
            for sub_g in geom.get("geometries") or ():
                r = _geometry_to_roi(sub_g)
                if r is not None:
                    _apply_geojson_feature_props(r, doc)
                    out.append(r)
            return out
        r = _geometry_to_roi(geom)
        if r is None:
            return []
        _apply_geojson_feature_props(r, doc)
        return [r]

    if gj_type == "GeometryCollection":
        out_gc: list[Roi] = []
        for sub_g in doc.get("geometries") or ():
            r = _geometry_to_roi(sub_g)
            if r is not None:
                out_gc.append(r)
        return out_gc

    if isinstance(gj_type, str):
        r = _geometry_to_roi(doc)
        return [r] if r is not None else []

    raise ValueError(f"Unrecognized GeoJSON object type: {gj_type!r}")


def _simplify_geojson_geometry(geom: dict[str, Any], tol: float) -> dict[str, Any]:
    if tol <= 0.0:
        return geom
    gtype = geom.get("type")
    if gtype == "Polygon":
        return {
            "type": "Polygon",
            "coordinates": [_simplify_closed_ring(r, tol) for r in geom["coordinates"]],
        }
    if gtype == "MultiPolygon":
        return {
            "type": "MultiPolygon",
            "coordinates": [
                [_simplify_closed_ring(r, tol) for r in poly]
                for poly in geom["coordinates"]
            ],
        }
    return geom


def labels_to_geojson(
    labels: np.ndarray | ImagePlus,
    *,
    properties: Mapping[int, Mapping[str, Any]] | None = None,
    object_type: str = "cell",
    classification: str | Mapping[str, Any] | None = None,
    simplify_tolerance: float = 0.0,
) -> dict[str, Any]:
    """Convert a 2D integer label image into a QuPath-compatible GeoJSON `FeatureCollection`.

    Preserves interior holes and disjoint components per label ID, attaching
    `properties.label_id`, `properties.objectType`, `properties.name`, and optional
    `properties.classification`.
    """
    if isinstance(simplify_tolerance, (bool, np.bool_)):
        raise ValueError(f"simplify_tolerance cannot be bool; got {simplify_tolerance!r}")
    tol = float(simplify_tolerance)
    if not math.isfinite(tol) or tol < 0.0:
        raise ValueError(f"simplify_tolerance must be finite and >= 0; got {simplify_tolerance!r}")

    if isinstance(labels, ImagePlus):
        arr = np.asarray(labels.plane())
    else:
        arr = np.asarray(labels)
    if arr.ndim != 2:
        raise ValueError(f"labels must be a 2-D array; got shape {arr.shape}")
    if not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"labels must have an integer dtype; got {arr.dtype}")

    rois = _labels_2d_to_rois(arr)
    features: list[dict[str, Any]] = []
    for roi in rois:
        label_id = int(roi.name.split("-")[-1]) if roi.name and roi.name.startswith("label-") else 0
        user_props = dict(properties[label_id]) if (properties is not None and label_id in properties) else {}

        feat_props: dict[str, Any] = dict(user_props)
        feat_props.setdefault("label_id", label_id)
        feat_props.setdefault("name", roi.name or f"label-{label_id}")
        feat_props["objectType"] = str(feat_props.get("objectType") or object_type)

        cls_raw = feat_props.pop("classification", None)
        if cls_raw is None:
            cls_raw = classification
        cls_norm = _normalize_classification(cls_raw, roi.stroke_color)
        if cls_norm is not None:
            feat_props["classification"] = cls_norm

        geom = _roi_to_geojson_geometry(roi)
        if tol > 0.0:
            geom = _simplify_geojson_geometry(geom, tol)

        features.append(
            {
                "type": "Feature",
                "id": str(feat_props["name"]),
                "geometry": geom,
                "properties": feat_props,
            }
        )

    return {
        "type": "FeatureCollection",
        "features": features,
    }


# ---------------------------------------------------------------------------
# 3. OME-NGFF v0.4 & v0.5 Labels Store Read / Write
# ---------------------------------------------------------------------------


def _validate_label_name(name: str) -> str:
    raw_name: Any = name
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError(f"Label name must be a non-empty string; got {name!r}")
    cleaned = raw_name.strip()
    if "/" in cleaned or "\\" in cleaned or cleaned in (".", ".."):
        raise ValueError(f"Label name {name!r} must be a single relative directory name")
    return cleaned


def _normalize_label_rgba(
    raw_color: tuple[int, ...] | Sequence[int] | str,
) -> list[int]:
    if isinstance(raw_color, str):
        trimmed = raw_color.strip()
        if trimmed.startswith("#"):
            trimmed = trimmed[1:]
        if len(trimmed) == 6 and re.fullmatch(r"[0-9a-fA-F]{6}", trimmed):
            return [
                int(trimmed[0:2], 16),
                int(trimmed[2:4], 16),
                int(trimmed[4:6], 16),
                255,
            ]
        if len(trimmed) == 8 and re.fullmatch(r"[0-9a-fA-F]{8}", trimmed):
            return [
                int(trimmed[0:2], 16),
                int(trimmed[2:4], 16),
                int(trimmed[4:6], 16),
                int(trimmed[6:8], 16),
            ]
        raise ValueError(f"Invalid hex RGBA color string: {raw_color!r}")
    raw_seq: Any = raw_color
    if isinstance(raw_seq, Sequence) and len(raw_seq) in (3, 4):
        vals = [int(v) for v in raw_seq]
        if len(vals) == 3:
            vals.append(255)
        if any(v < 0 or v > 255 for v in vals):
            raise ValueError(f"RGBA channel values must be in 0..255; got {raw_color!r}")
        return vals
    raise ValueError(f"Expected RGB/RGBA sequence or #RRGGBB[AA] string; got {raw_color!r}")


def _downsample_2x_nearest(arr: np.ndarray) -> np.ndarray:
    """Nearest-neighbor 2x spatial `(Y, X)` decimation preserving exact label IDs."""
    h, w = arr.shape[-2], arr.shape[-1]
    h2 = h // 2
    w2 = w // 2
    return np.ascontiguousarray(arr[..., : h2 * 2 : 2, : w2 * 2 : 2])


def _extract_labels_and_axes(
    labels: np.ndarray | ImagePlus,
) -> tuple[np.ndarray, list[str], dict[str, float], dict[str, str]]:
    """Normalize 2D–5D integer label array or `ImagePlus` to `(arr, axes_names, scale, units)`."""
    if isinstance(labels, ImagePlus):
        cal = labels.calibration
        pw = float(cal.pixel_width) if cal is not None and cal.pixel_width > 0 else 1.0
        ph = float(cal.pixel_height) if cal is not None and cal.pixel_height > 0 else 1.0
        pd = float(cal.pixel_depth) if cal is not None and cal.pixel_depth > 0 else 1.0
        fi = float(cal.frame_interval) if cal is not None and cal.frame_interval > 0 else 1.0
        x_unit = zarr_writer._normalize_ngff_space_unit(cal.unit if cal else None)
        y_unit = zarr_writer._normalize_ngff_space_unit(
            (cal.y_unit or cal.unit) if cal else None
        )
        z_unit = zarr_writer._normalize_ngff_space_unit(
            (cal.z_unit or cal.unit) if cal else None
        )
        t_unit = zarr_writer._normalize_ngff_time_unit(cal.time_unit if cal else None)

        planes = labels.planes
        if isinstance(planes, ArrayPlanes):
            arr5d = planes.array
        else:
            n_t, n_z, n_c, h, w = planes.shape
            arr5d = np.empty((n_t, n_z, n_c, h, w), dtype=planes.dtype)
            for t in range(n_t):
                for z in range(n_z):
                    for c in range(n_c):
                        arr5d[t, z, c] = planes.plane(t, z, c)
        if not np.issubdtype(arr5d.dtype, np.integer):
            raise ValueError(f"labels ImagePlus must have integer pixel dtype; got {arr5d.dtype}")
        # (T, Z, C, Y, X) -> (T, C, Z, Y, X)
        tczyx = np.transpose(arr5d, (0, 2, 1, 3, 4))
        sizes = {"t": labels.n_frames, "c": labels.n_channels, "z": labels.n_slices, "y": labels.height, "x": labels.width}
        axes_names = [ax for ax in ("t", "c", "z", "y", "x") if ax in ("y", "x") or sizes[ax] > 1]
        slicer = tuple(slice(None) if ax in axes_names else 0 for ax in ("t", "c", "z", "y", "x"))
        arr = np.ascontiguousarray(tczyx[slicer])
        return (
            arr,
            axes_names,
            {"t": fi, "c": 1.0, "z": pd, "y": ph, "x": pw},
            {"t": t_unit, "z": z_unit, "y": y_unit, "x": x_unit},
        )

    arr = np.asarray(labels)
    if arr.dtype == np.bool_:
        arr = arr.astype(np.uint8)
    elif not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"labels must have an integer dtype; got {arr.dtype}")
    if arr.ndim < 2 or arr.ndim > 5:
        raise ValueError(f"labels must be 2D..5D; got shape {arr.shape}")

    axes_by_ndim = {
        2: ["y", "x"],
        3: ["z", "y", "x"],
        4: ["t", "z", "y", "x"],
        5: ["t", "c", "z", "y", "x"],
    }
    axes_names = axes_by_ndim[arr.ndim]
    return (
        np.ascontiguousarray(arr),
        axes_names,
        {"t": 1.0, "c": 1.0, "z": 1.0, "y": 1.0, "x": 1.0},
        {"t": "second", "z": "pixel", "y": "pixel", "x": "pixel"},
    )


def _detect_store_zarr_format(store: pathlib.Path) -> int | None:
    if (store / "zarr.json").is_file():
        return 3
    if (store / ".zgroup").is_file() or (store / ".zarray").is_file():
        return 2
    return None


def save_ome_zarr_labels(
    labels: np.ndarray | ImagePlus,
    zarr_path: str | os.PathLike[str],
    *,
    name: str = "labels",
    colors: Mapping[int, tuple[int, ...] | Sequence[int] | str] | None = None,
    properties: Sequence[Mapping[str, Any]] | Mapping[int, Mapping[str, Any]] | None = None,
    zarr_format: int | None = None,
    pyramid_levels: int = 1,
    overwrite: bool = True,
) -> pathlib.Path:
    """Write a label array/image into an OME-NGFF v0.4 or v0.5 `labels/<name>` group.

    Uses nearest-neighbor 2x spatial downsampling so integer label IDs are never
    interpolated, updates the parent `labels` list metadata, and requires zero external
    `zarr` package.
    """
    label_name = _validate_label_name(name)
    if isinstance(pyramid_levels, (bool, np.bool_)) or not isinstance(
        pyramid_levels, (int, np.integer)
    ):
        raise ValueError(f"pyramid_levels must be an integer >= 1; got {pyramid_levels!r}")
    levels_int = int(pyramid_levels)
    if levels_int < 1:
        raise ValueError(f"pyramid_levels must be >= 1; got {pyramid_levels!r}")

    arr, axes_names, scale_by_axis, unit_by_axis = _extract_labels_and_axes(labels)

    root = pathlib.Path(zarr_path)
    existing_fmt = _detect_store_zarr_format(root) if root.exists() else None
    if zarr_format is None:
        zarr_fmt = existing_fmt if existing_fmt is not None else 2
    else:
        zarr_fmt = zarr_writer._validate_zarr_format(zarr_format)
        if existing_fmt is not None and existing_fmt != zarr_fmt:
            raise ValueError(
                f"Store {root} uses zarr_format={existing_fmt}, cannot write zarr_format={zarr_fmt} into it"
            )

    ome_version = "0.4" if zarr_fmt == 2 else "0.5"
    labels_dir = root / "labels"
    label_group_dir = labels_dir / label_name
    if label_group_dir.exists() and not overwrite:
        raise FileExistsError(
            f"Label group already exists and overwrite=False: {label_group_dir}"
        )

    level_specs = zarr_writer._pyramid_level_shapes(arr.shape[-2], arr.shape[-1], levels_int)

    axis_entries: list[dict[str, str]] = []
    for ax in axes_names:
        if ax == "t":
            axis_entries.append({"name": "t", "type": "time", "unit": unit_by_axis["t"]})
        elif ax == "c":
            axis_entries.append({"name": "c", "type": "channel"})
        else:
            axis_entries.append({"name": ax, "type": "space", "unit": unit_by_axis[ax]})

    datasets: list[dict[str, Any]] = []
    for lvl, _, _ in level_specs:
        factor = float(1 << lvl)
        lvl_scale = {
            "t": scale_by_axis["t"],
            "c": scale_by_axis["c"],
            "z": scale_by_axis["z"],
            "y": scale_by_axis["y"] * factor,
            "x": scale_by_axis["x"] * factor,
        }
        datasets.append(
            {
                "path": str(lvl),
                "coordinateTransformations": [
                    {
                        "type": "scale",
                        "scale": [lvl_scale[ax] for ax in axes_names],
                    }
                ],
            }
        )

    multiscale_meta: dict[str, Any] = {
        "version": ome_version,
        "name": label_name,
        "axes": axis_entries,
        "datasets": datasets,
    }

    image_label_meta: dict[str, Any] = {"version": ome_version}
    if colors is not None:
        image_label_meta["colors"] = [
            {"label-value": int(lbl), "rgba": _normalize_label_rgba(col)}
            for lbl, col in sorted(colors.items(), key=lambda kv: int(kv[0]))
        ]
    if properties is not None:
        if isinstance(properties, Mapping):
            props_list = []
            for lbl, pmap in sorted(properties.items(), key=lambda kv: int(kv[0])):
                entry = {"label-value": int(lbl)}
                entry.update(dict(pmap))
                props_list.append(entry)
            image_label_meta["properties"] = props_list
        else:
            image_label_meta["properties"] = [dict(p) for p in properties]

    # Ensure root group exists cleanly without clobbering existing image store metadata.
    root.mkdir(parents=True, exist_ok=True)
    if zarr_fmt == 2:
        if not (root / ".zgroup").is_file():
            (root / ".zgroup").write_text(
                json.dumps({"zarr_format": 2}, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        if not (root / ".zattrs").is_file():
            (root / ".zattrs").write_text("{}\n", encoding="utf-8", newline="\n")
    else:
        if not (root / "zarr.json").is_file():
            root_doc = {
                "zarr_format": 3,
                "node_type": "group",
                "attributes": {"ome": {"version": "0.5"}},
            }
            (root / "zarr.json").write_text(
                json.dumps(root_doc, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )

    # Ensure labels/ group exists and register `label_name`.
    labels_dir.mkdir(parents=True, exist_ok=True)
    existing_labels: list[str] = []
    if zarr_fmt == 2:
        if not (labels_dir / ".zgroup").is_file():
            (labels_dir / ".zgroup").write_text(
                json.dumps({"zarr_format": 2}, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        if (labels_dir / ".zattrs").is_file():
            cur_attrs = json.loads((labels_dir / ".zattrs").read_text(encoding="utf-8"))
            if isinstance(cur_attrs, dict) and isinstance(cur_attrs.get("labels"), list):
                existing_labels = [str(x) for x in cur_attrs["labels"]]
        else:
            cur_attrs = {}
        if label_name not in existing_labels:
            existing_labels.append(label_name)
        cur_attrs["labels"] = existing_labels
        (labels_dir / ".zattrs").write_text(
            json.dumps(cur_attrs, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    else:
        if (labels_dir / "zarr.json").is_file():
            labels_doc = json.loads((labels_dir / "zarr.json").read_text(encoding="utf-8"))
            ome_block = labels_doc.setdefault("attributes", {}).setdefault("ome", {})
            if isinstance(ome_block.get("labels"), list):
                existing_labels = [str(x) for x in ome_block["labels"]]
        else:
            labels_doc = {
                "zarr_format": 3,
                "node_type": "group",
                "attributes": {"ome": {"version": "0.5"}},
            }
            ome_block = labels_doc["attributes"]["ome"]
        if label_name not in existing_labels:
            existing_labels.append(label_name)
        ome_block["version"] = "0.5"
        ome_block["labels"] = existing_labels
        (labels_dir / "zarr.json").write_text(
            json.dumps(labels_doc, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    # Stage `labels/<name>` atomically in a hidden sibling directory before swapping in.
    staging_dir = pathlib.Path(tempfile.mkdtemp(dir=labels_dir, prefix=".tmp_labels_"))
    try:
        staged = staging_dir / label_name
        staged.mkdir(parents=True)
        if zarr_fmt == 2:
            (staged / ".zgroup").write_text(
                json.dumps({"zarr_format": 2}, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            attrs_doc = {
                "multiscales": [multiscale_meta],
                "image-label": image_label_meta,
            }
            (staged / ".zattrs").write_text(
                json.dumps(attrs_doc, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            zarr_doc = {
                "zarr_format": 3,
                "node_type": "group",
                "attributes": {
                    "ome": {
                        "version": "0.5",
                        "multiscales": [multiscale_meta],
                        "image-label": image_label_meta,
                    }
                },
            }
            (staged / "zarr.json").write_text(
                json.dumps(zarr_doc, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )

        cur_arr = arr
        for lvl, _, _ in level_specs:
            chunks = zarr_writer._default_chunks(cur_arr.shape, axes_names)
            writer = zarr_writer._PureZarrArrayWriter(
                staged / str(lvl),
                shape=cur_arr.shape,
                dtype=cur_arr.dtype,
                chunks=chunks,
                zarr_format=zarr_fmt,
                dimension_names=axes_names if zarr_fmt == 3 else None,
            )
            writer.write_full(cur_arr)
            if lvl + 1 < len(level_specs):
                cur_arr = _downsample_2x_nearest(cur_arr)

        zarr_writer._commit_staged_store(staged, label_group_dir, overwrite=overwrite)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)

    return label_group_dir


def _read_group_attrs(group_dir: pathlib.Path) -> tuple[dict[str, Any], int]:
    if (group_dir / "zarr.json").is_file():
        doc = json.loads((group_dir / "zarr.json").read_text(encoding="utf-8"))
        attrs = doc.get("attributes") if isinstance(doc, dict) else {}
        return (dict(attrs) if isinstance(attrs, dict) else {}), 3
    if (group_dir / ".zattrs").is_file():
        attrs = json.loads((group_dir / ".zattrs").read_text(encoding="utf-8"))
        return (dict(attrs) if isinstance(attrs, dict) else {}), 2
    if (group_dir / ".zgroup").is_file():
        return {}, 2
    raise FileNotFoundError(f"Not a Zarr group directory: {group_dir}")


def _resolve_label_group_dir(
    store: pathlib.Path,
    name: str | None,
) -> tuple[pathlib.Path, str]:
    if not store.is_dir():
        raise FileNotFoundError(f"OME-Zarr store not found: {store}")

    # Direct `labels/<name>` group?
    attrs_here, _ = _read_group_attrs(store)
    _raw_ome_here = attrs_here.get("ome")
    ome_here: dict[str, Any] = _raw_ome_here if isinstance(_raw_ome_here, dict) else {}
    if "image-label" in attrs_here or "image-label" in ome_here:
        return store, store.name

    # Either root store containing `labels/` or the `labels/` group itself.
    if (store / "labels").is_dir():
        labels_dir = store / "labels"
    else:
        labels_dir = store

    labels_attrs, _ = _read_group_attrs(labels_dir)
    _raw_ome_labels = labels_attrs.get("ome")
    ome_labels: dict[str, Any] = _raw_ome_labels if isinstance(_raw_ome_labels, dict) else {}
    declared = labels_attrs.get("labels") or ome_labels.get("labels") or []
    declared_names = [str(x) for x in declared] if isinstance(declared, list) else []

    if name is None:
        if declared_names:
            chosen = _validate_label_name(declared_names[0])
        else:
            subdirs = sorted(
                d.name
                for d in labels_dir.iterdir()
                if d.is_dir() and not d.name.startswith(".")
            )
            if not subdirs:
                raise FileNotFoundError(f"No label groups found in {labels_dir}")
            chosen = subdirs[0]
    else:
        chosen = _validate_label_name(name)

    target = labels_dir / chosen
    if not target.is_dir():
        raise FileNotFoundError(f"Label group {chosen!r} not found in {labels_dir}")
    return target, chosen


def open_ome_zarr_labels(
    zarr_path: str | os.PathLike[str],
    *,
    name: str | None = None,
    level: int = 0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Read an OME-NGFF v0.4 or v0.5 `labels/<name>` array and `image-label` metadata."""
    if isinstance(level, (bool, np.bool_)) or not isinstance(level, (int, np.integer)):
        raise ValueError(f"level must be an integer >= 0; got {level!r}")
    level_int = int(level)
    if level_int < 0:
        raise ValueError(f"level must be >= 0; got {level!r}")

    label_dir, resolved_name = _resolve_label_group_dir(pathlib.Path(zarr_path), name)
    attrs, zarr_fmt = _read_group_attrs(label_dir)
    _raw_ome_root = attrs.get("ome")
    ome_root: dict[str, Any] = _raw_ome_root if isinstance(_raw_ome_root, dict) else {}

    image_label = attrs.get("image-label") or ome_root.get("image-label") or {}
    if not isinstance(image_label, dict):
        image_label = {}

    multiscales = attrs.get("multiscales") or ome_root.get("multiscales") or []
    ds_path, axes_names, _, _, _, _, _, n_levels, ome_ver, _ = readers._extract_ngff_metadata(
        attrs, level=level_int
    )
    if ome_ver is None:
        ome_ver = str(image_label.get("version") or ("0.4" if zarr_fmt == 2 else "0.5"))

    if ds_path is not None:
        safe_ds = readers._validate_ngff_dataset_path(ds_path, label_dir)
        arr_dir = label_dir.joinpath(*safe_ds.split("/"))
    else:
        children = readers._discover_zarr_level_dirs(label_dir, zarr_fmt)
        if not children:
            raise ValueError(f"Label group {label_dir} contains no pyramid arrays")
        if level_int >= len(children):
            raise ValueError(
                f"Requested label pyramid level {level_int} out of range (0..{len(children) - 1})"
            )
        arr_dir = children[level_int]
        n_levels = len(children)

    try:
        if zarr_fmt == 3:
            arr = readers._read_pure_zarr_v3_array(arr_dir)
        else:
            arr = readers._read_pure_zarr_v2_array(arr_dir)
    except readers._UnsupportedPureZarrCodec as exc:
        try:
            zarr_mod = importlib.import_module("zarr")
        except ImportError as imp_exc:
            raise readers._UnsupportedPureZarrCodec(
                f"{label_dir.name}: {exc}. Install `zarr` (pip install zarr) to read it."
            ) from imp_exc
        grp = zarr_mod.open(str(label_dir), mode="r")
        rel_key = arr_dir.relative_to(label_dir).as_posix()
        arr = np.asarray(grp[rel_key])

    raw_colors = image_label.get("colors") or []
    color_map: dict[int, tuple[int, int, int, int]] = {}
    if isinstance(raw_colors, list):
        for entry in raw_colors:
            if isinstance(entry, Mapping) and "label-value" in entry and "rgba" in entry:
                rgba = entry["rgba"]
                if isinstance(rgba, Sequence) and len(rgba) >= 4:
                    color_map[int(entry["label-value"])] = (
                        int(rgba[0]),
                        int(rgba[1]),
                        int(rgba[2]),
                        int(rgba[3]),
                    )

    meta: dict[str, Any] = {
        "name": resolved_name,
        "version": ome_ver,
        "zarr_format": zarr_fmt,
        "image-label": dict(image_label),
        "colors": list(raw_colors) if isinstance(raw_colors, list) else [],
        "color_map": color_map,
        "properties": list(image_label.get("properties") or [])
        if isinstance(image_label.get("properties"), list)
        else [],
        "axes": axes_names,
        "multiscales": list(multiscales) if isinstance(multiscales, list) else [],
        "level": level_int,
        "levels": int(n_levels),
    }
    return np.ascontiguousarray(arr), meta


# ---------------------------------------------------------------------------
# 4. Cellpose *_seg.npy Loader
# ---------------------------------------------------------------------------


_CELLPOSE_KNOWN_KEYS = frozenset({"masks", "outlines", "flows", "img"})

_CELLPOSE_SAFE_BUILTINS: frozenset[str] = frozenset(
    {
        "bool",
        "bytearray",
        "bytes",
        "complex",
        "dict",
        "float",
        "frozenset",
        "int",
        "list",
        "range",
        "set",
        "slice",
        "str",
        "tuple",
    }
)


def _safe_codecs_encode(obj: Any, encoding: str = "latin1") -> bytes:
    """Safe subset of `_codecs.encode` used by pickle protocol <=2 for raw byte buffers."""
    if not isinstance(obj, str) or not isinstance(encoding, str):
        raise pickle.UnpicklingError("Invalid arguments to _codecs.encode in Cellpose *_seg.npy")
    if encoding.lower() not in ("latin1", "latin-1", "ascii", "utf-8", "utf8"):
        raise pickle.UnpicklingError(f"Disallowed codec {encoding!r} in Cellpose *_seg.npy")
    return obj.encode(encoding)


class _RestrictedCellposeUnpickler(pickle.Unpickler):
    """Restricted `pickle.Unpickler` allowing only NumPy arrays and basic data containers."""

    def persistent_load(self, pid: Any) -> Any:
        raise pickle.UnpicklingError(f"Persistent IDs are disallowed in Cellpose *_seg.npy: {pid!r}")

    def find_class(self, module: str, name: str) -> Any:
        if module == "_codecs" and name == "encode":
            return _safe_codecs_encode
        if module == "builtins" and name in _CELLPOSE_SAFE_BUILTINS:
            return getattr(builtins, name)
        if module == "collections" and name == "OrderedDict":
            return collections.OrderedDict
        if module == "pathlib":
            if name in ("PosixPath", "PurePosixPath"):
                return pathlib.PurePosixPath
            if name in ("WindowsPath", "PureWindowsPath"):
                return pathlib.PureWindowsPath
        if module == "numpy" and name in ("ndarray", "dtype"):
            return getattr(np, name)
        if module in ("numpy._core.multiarray", "numpy.core.multiarray") and name in (
            "_reconstruct",
            "scalar",
        ):
            mod = getattr(np, "_core", None)
            target = getattr(mod, "multiarray", None) if mod is not None else None
            if target is None:
                target = np.core.multiarray  # type: ignore[attr-defined]
            return getattr(target, name)
        if module in ("numpy._core.numeric", "numpy.core.numeric") and name == "_frombuffer":
            mod = getattr(np, "_core", None)
            target = getattr(mod, "numeric", None) if mod is not None else None
            if target is None:
                target = np.core.numeric  # type: ignore[attr-defined]
            return target._frombuffer
        if module == "numpy.dtypes" and name.endswith("DType"):
            dtypes_mod = getattr(np, "dtypes", None)
            cls = getattr(dtypes_mod, name, None) if dtypes_mod is not None else None
            if isinstance(cls, type) and issubclass(cls, np.dtype):
                return cls
        raise pickle.UnpicklingError(
            f"Disallowed pickle global {module}.{name} in Cellpose *_seg.npy"
        )


def load_cellpose_seg(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Load a Cellpose `*_seg.npy` dictionary without requiring `cellpose` installed.

    Validates `.npy` suffix, NPY header structure, and Cellpose dict payload keys
    while restricting pickle deserialization to NumPy arrays and basic containers.
    """
    p = pathlib.Path(path)
    if p.suffix.lower() != ".npy":
        raise ValueError(f"Cellpose segmentation file must have .npy suffix; got {p.name!r}")
    if not p.is_file():
        raise FileNotFoundError(f"Cellpose segmentation file not found: {p}")

    # Inspect the NPY header first and deserialize the object stream through an allowlist.
    with open(p, "rb") as fh:
        raw_shape, descr_name = readers._read_npy_header_info(fh)

        if descr_name != "object":
            raise ValueError(
                f"{p.name}: Cellpose *_seg.npy must contain a pickled dict payload, got dtype {descr_name!r}"
            )
        if raw_shape not in ([], [1]):
            raise ValueError(
                f"{p.name}: expected 0-D or 1-element object array for Cellpose dict; got shape {raw_shape}"
            )
        try:
            raw = _RestrictedCellposeUnpickler(fh).load()
        except (pickle.UnpicklingError, EOFError, AttributeError, IndexError, ValueError) as exc:
            raise ValueError(
                f"{p.name}: unsafe or invalid Cellpose *_seg.npy pickle payload: {exc}"
            ) from exc

    if isinstance(raw, np.ndarray):
        if raw.ndim == 0:
            payload = raw.item()
        elif raw.size == 1:
            payload = raw.flat[0]
        else:
            raise ValueError(
                f"{p.name}: expected 0-D or 1-element object array for Cellpose dict; got shape {raw.shape}"
            )
    else:
        payload = raw

    if not isinstance(payload, Mapping):
        raise ValueError(f"{p.name}: Cellpose *_seg.npy payload must be a dict, got {type(payload).__name__}")
    if "masks" not in payload:
        raise ValueError(f"{p.name}: Cellpose payload is missing required 'masks' key")
    if not (set(payload.keys()) & _CELLPOSE_KNOWN_KEYS):
        raise ValueError(f"{p.name}: payload lacks recognized Cellpose keys")

    masks = np.asarray(payload["masks"])
    if masks.ndim not in (2, 3) or not np.issubdtype(masks.dtype, np.integer):
        if np.issubdtype(masks.dtype, np.floating) and np.all(np.isfinite(masks)):
            masks = np.rint(masks).astype(np.int32)
        elif masks.dtype == np.bool_:
            masks = masks.astype(np.int32)
        else:
            raise ValueError(
                f"{p.name}: Cellpose 'masks' must be a 2D or 3D integer array; "
                f"got shape {masks.shape}, dtype {masks.dtype}"
            )
    masks = np.ascontiguousarray(masks)

    raw_outlines = payload.get("outlines")
    outlines = np.ascontiguousarray(np.asarray(raw_outlines)) if raw_outlines is not None else None

    rois: list[Roi] = []
    if masks.ndim == 2:
        rois = _labels_2d_to_rois(masks)
    else:
        for z_idx in range(masks.shape[0]):
            slice_rois = _labels_2d_to_rois(masks[z_idx])
            for r in slice_rois:
                r.set_position(1, z_idx + 1, 1)
                rois.append(r)

    metadata: dict[str, Any] = {"keys": sorted(str(k) for k in payload.keys())}
    for key, val in payload.items():
        skey = str(key)
        if skey in ("masks", "outlines"):
            continue
        if skey == "img" and val is not None:
            img_arr = np.asarray(val)
            metadata["has_img"] = True
            metadata["img_shape"] = tuple(int(d) for d in img_arr.shape)
            metadata["img_dtype"] = str(img_arr.dtype)
            continue
        if skey == "flows" and val is not None:
            metadata["has_flows"] = True
            if isinstance(val, (list, tuple)):
                metadata["flows_len"] = len(val)
            continue
        if isinstance(val, (str, bool, int, float)) or val is None:
            metadata[skey] = val
        elif isinstance(val, np.generic):
            metadata[skey] = val.item()
        elif isinstance(val, np.ndarray) and val.size <= 32:
            metadata[skey] = val.tolist()
        elif isinstance(val, (list, tuple)) and len(val) <= 32:
            metadata[skey] = list(val)

    return {
        "masks": masks,
        "outlines": outlines,
        "rois": rois,
        "metadata": metadata,
    }


# ---------------------------------------------------------------------------
# 5. Multi-Type Napari Layer Bridge
# ---------------------------------------------------------------------------


def _planes_to_5d(imp: ImagePlus) -> np.ndarray:
    planes = imp.planes
    if isinstance(planes, ArrayPlanes):
        return planes.array
    n_t, n_z, n_c, h, w = planes.shape
    out = np.empty((n_t, n_z, n_c, h, w), dtype=planes.dtype)
    for t in range(n_t):
        for z in range(n_z):
            for c in range(n_c):
                out[t, z, c] = planes.plane(t, z, c)
    return out


def _unpack_rgb_view(arr: np.ndarray) -> np.ndarray:
    import sys

    pixels = np.asarray(arr, dtype=np.uint32)
    bytes_view = pixels[..., None].view(np.uint8)
    if sys.byteorder == "little":
        return bytes_view[..., 2::-1]
    return bytes_view[..., 1:4]


def _image_to_numpy(imp: ImagePlus, *, hyperstack: bool = False) -> np.ndarray:
    arr5d = _planes_to_5d(imp)
    n_t, n_z, n_c, h, w = arr5d.shape
    if hyperstack:
        view = arr5d
    elif n_t == 1 and n_z == 1 and n_c == 1:
        view = arr5d[0, 0, 0]
    elif n_t == 1 and n_c == 1:
        view = arr5d[0, :, 0]
    elif n_z == 1 and n_c == 1:
        view = arr5d[:, 0, 0]
    elif n_t == 1 and n_z == 1:
        view = arr5d[0, 0, :]
    else:
        view = arr5d.reshape(n_t * n_z * n_c, h, w)

    if imp.image_type == COLOR_RGB:
        view = _unpack_rgb_view(view)
    return view


def _partition_dim(dim_size: int, chunk_size: int) -> tuple[int, ...]:
    """Split `dim_size` into contiguous block sizes of at most `chunk_size`."""
    if dim_size <= 0:
        return ()
    step = min(dim_size, max(1, int(chunk_size)))
    full, rem = divmod(dim_size, step)
    if rem:
        return (step,) * full + (rem,)
    return (step,) * full


def _parse_chunk_entry(entry: Any, dim_size: int, default_size: int) -> tuple[int, ...]:
    """Normalize a single-axis Dask chunk specification into explicit block sizes."""
    if entry is None or (isinstance(entry, (int, np.integer)) and not isinstance(entry, (bool, np.bool_)) and int(entry) == -1):
        return (dim_size,)
    if isinstance(entry, str):
        if entry.strip().lower() == "auto":
            return _partition_dim(dim_size, default_size)
        raise ValueError(f"Unsupported string chunk specification: {entry!r}")
    if isinstance(entry, (bool, np.bool_)):
        raise ValueError(f"Chunk size cannot be boolean; got {entry!r}")
    if isinstance(entry, (int, np.integer)):
        iv = int(entry)
        if iv <= 0:
            raise ValueError(f"Chunk size must be positive or -1; got {entry!r}")
        return _partition_dim(dim_size, iv)
    if isinstance(entry, (tuple, list)):
        if not entry:
            raise ValueError("Explicit chunk tuple for an axis cannot be empty")
        sizes: list[int] = []
        for item in entry:
            if isinstance(item, (bool, np.bool_)) or not isinstance(item, (int, np.integer)):
                raise ValueError(f"Explicit chunk sizes must be positive integers; got {item!r}")
            iv = int(item)
            if iv <= 0:
                raise ValueError(f"Explicit chunk sizes must be > 0; got {item!r}")
            sizes.append(iv)
        if sum(sizes) != dim_size:
            raise ValueError(
                f"Explicit chunk sizes {tuple(sizes)} sum to {sum(sizes)}, expected {dim_size}"
            )
        return tuple(sizes)
    raise ValueError(f"Unsupported chunk specification: {entry!r}")


def _block_ranges(sizes: tuple[int, ...]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    pos = 0
    for sz in sizes:
        out.append((pos, pos + sz))
        pos += sz
    return out


def _default_virtual_axis_chunks(planes: Any) -> dict[str, int]:
    """Infer default per-axis chunk sizes (`T`, `Z`, `C`, `Y`, `X`) for a `VirtualStack`."""
    n_t, n_z, n_c, h, w = planes.shape
    defaults = {"T": 1, "Z": 1, "C": 1, "Y": h, "X": w, "S": 3}
    if (
        type(planes).__name__ == "ZarrVirtualStack"
        and hasattr(planes, "_raw_roles")
        and hasattr(planes, "chunk_shape")
        and getattr(planes, "_dims", None) == getattr(planes, "_raw_dims", None)
    ):
        for role, c_dim in zip(planes._raw_roles, planes.chunk_shape, strict=False):
            if role in ("T", "Z", "C"):
                dim_limit = n_t if role == "T" else (n_z if role == "Z" else n_c)
                defaults[role] = min(dim_limit, max(1, int(c_dim)))
    return defaults


def _resolve_virtual_dask_chunks(
    planes: Any,
    *,
    is_rgb: bool,
    chunks: Any,
    hyperstack: bool,
) -> tuple[str, dict[str, tuple[int, ...]], bool]:
    """Resolve caller `chunks=` into `(layout_kind, axis_block_sizes, spatial_rechunk)`.

    `layout_kind` is one of: `"5d"`, `"yx"`, `"zyx"`, `"tyx"`, `"cyx"`, `"flat"`.
    """
    n_t, n_z, n_c, h, w = planes.shape
    defaults = _default_virtual_axis_chunks(planes)

    if hyperstack:
        layout = "5d"
        out_axes: tuple[str, ...] = ("T", "Z", "C", "Y", "X", "S") if is_rgb else ("T", "Z", "C", "Y", "X")
        out_dims: dict[str, int] = {"T": n_t, "Z": n_z, "C": n_c, "Y": h, "X": w, "S": 3}
    elif n_t == 1 and n_z == 1 and n_c == 1:
        layout = "yx"
        out_axes = ("Y", "X", "S") if is_rgb else ("Y", "X")
        out_dims = {"Y": h, "X": w, "S": 3}
    elif n_t == 1 and n_c == 1:
        layout = "zyx"
        out_axes = ("Z", "Y", "X", "S") if is_rgb else ("Z", "Y", "X")
        out_dims = {"Z": n_z, "Y": h, "X": w, "S": 3}
    elif n_z == 1 and n_c == 1:
        layout = "tyx"
        out_axes = ("T", "Y", "X", "S") if is_rgb else ("T", "Y", "X")
        out_dims = {"T": n_t, "Y": h, "X": w, "S": 3}
    elif n_t == 1 and n_z == 1:
        layout = "cyx"
        out_axes = ("C", "Y", "X", "S") if is_rgb else ("C", "Y", "X")
        out_dims = {"C": n_c, "Y": h, "X": w, "S": 3}
    else:
        layout = "flat"
        n_total = n_t * n_z * n_c
        out_axes = ("N", "Y", "X", "S") if is_rgb else ("N", "Y", "X")
        out_dims = {"N": n_total, "Y": h, "X": w, "S": 3}
        defaults["N"] = max(1, defaults["T"] * defaults["Z"] * defaults["C"])

    full_5d_dims = {"T": n_t, "Z": n_z, "C": n_c, "Y": h, "X": w, "S": 3}
    blocks: dict[str, tuple[int, ...]] = {
        ax: _partition_dim(out_dims[ax], defaults.get(ax, out_dims[ax]))
        for ax in out_axes
    }
    if layout != "5d":
        for ax in ("T", "Z", "C"):
            blocks.setdefault(ax, _partition_dim(full_5d_dims[ax], defaults[ax]))

    if chunks is None or (isinstance(chunks, str) and chunks.strip().lower() == "auto"):
        return layout, blocks, False

    if isinstance(chunks, (bool, np.bool_)):
        raise ValueError(f"chunks cannot be a boolean; got {chunks!r}")

    if isinstance(chunks, (int, np.integer)):
        iv = int(chunks)
        if iv <= 0 and iv != -1:
            raise ValueError(f"chunks integer must be positive or -1; got {chunks!r}")
        for ax in out_axes:
            if ax == "S":
                blocks["S"] = (3,)
            else:
                blocks[ax] = _parse_chunk_entry(iv, out_dims[ax], defaults.get(ax, out_dims[ax]))
    elif isinstance(chunks, Mapping):
        for raw_k, raw_v in chunks.items():
            if isinstance(raw_k, int) and not isinstance(raw_k, bool):
                idx = raw_k + len(out_axes) if raw_k < 0 else raw_k
                if idx < 0 or idx >= len(out_axes):
                    raise ValueError(f"Chunk axis index {raw_k} out of range for {out_axes}")
                ax_key = out_axes[idx]
            elif isinstance(raw_k, str) and raw_k.upper() in out_dims:
                ax_key = raw_k.upper()
            else:
                raise ValueError(f"Unknown chunk axis key {raw_k!r} for axes {out_axes}")
            blocks[ax_key] = _parse_chunk_entry(
                raw_v, out_dims[ax_key], defaults.get(ax_key, out_dims[ax_key])
            )
    elif isinstance(chunks, (tuple, list)):
        seq = list(chunks)
        k = len(seq)
        mapped_axes: tuple[str, ...] | None = None
        if k == len(out_axes):
            mapped_axes = out_axes
        elif is_rgb and k == len(out_axes) - 1:
            mapped_axes = out_axes[:-1]
        elif layout == "5d":
            if (k == 3 and not is_rgb) or (k in (3, 4) and is_rgb):
                lead_ax = "T" if (n_t > 1 and n_z == 1 and n_c == 1) else (
                    "C" if (n_c > 1 and n_t == 1 and n_z == 1) else "Z"
                )
                mapped_axes = (lead_ax, "Y", "X", "S")[:k]
            elif (k == 4 and not is_rgb) or (k in (4, 5) and is_rgb):
                if n_t == 1:
                    mapped_axes = ("Z", "C", "Y", "X", "S")[:k]
                elif n_c == 1:
                    mapped_axes = ("T", "Z", "Y", "X", "S")[:k]
                elif n_z == 1:
                    mapped_axes = ("T", "C", "Y", "X", "S")[:k]
            elif k == 2:
                mapped_axes = ("Y", "X")
        elif k in (5, 6):
            cand = ("T", "Z", "C", "Y", "X", "S")[:k]
            for ax_k, val in zip(cand, seq, strict=True):
                if ax_k in out_dims:
                    blocks[ax_k] = _parse_chunk_entry(
                        val, out_dims[ax_k], defaults.get(ax_k, out_dims[ax_k])
                    )
            if layout == "flat":
                c_t = blocks.get("T", (1,))[0] if "T" in cand else 1
                c_z = blocks.get("Z", (1,))[0] if "Z" in cand else 1
                c_c = blocks.get("C", (1,))[0] if "C" in cand else 1
                blocks["N"] = _partition_dim(out_dims["N"], max(1, c_t * c_z * c_c))
            mapped_axes = ()

        if mapped_axes is None:
            raise ValueError(
                f"chunks tuple of length {k} is incompatible with output axes {out_axes} "
                f"(shape {tuple(out_dims[a] for a in out_axes)})"
            )
        for ax_k, val in zip(mapped_axes, seq, strict=True):
            blocks[ax_k] = _parse_chunk_entry(
                val, out_dims[ax_k], defaults.get(ax_k, out_dims[ax_k])
            )
    else:
        raise ValueError(f"Unsupported chunks specification: {chunks!r}")

    spatial_rechunk = len(blocks["Y"]) > 1 or len(blocks["X"]) > 1
    return layout, blocks, spatial_rechunk


def _try_zarr_virtual_to_dask(
    imp: ImagePlus,
    da: Any,
    *,
    chunks: Any,
    hyperstack: bool,
    layout: str,
    blocks: dict[str, tuple[int, ...]],
) -> Any | None:
    """Use `da.from_zarr(...)` when backed by a compatible `ZarrVirtualStack`, else `None`."""
    planes = imp.planes
    if type(planes).__name__ != "ZarrVirtualStack" or not hasattr(planes, "_state"):
        return None
    st = planes._state
    if st.closed:
        raise ValueError(f"ZarrVirtualStack for {planes._file_name!r} is closed")

    from_zarr = getattr(da, "from_zarr", None)
    if not callable(from_zarr):
        return None

    # Only use direct from_zarr when stack dims/roles match raw Zarr storage and dtype
    # does not require ImageJ bool->255 rescaling.
    if getattr(planes, "_dims", None) != getattr(planes, "_raw_dims", None):
        return None
    if st.native_dtype == np.dtype(np.bool_):
        return None

    is_rgb = imp.image_type == COLOR_RGB
    plane_dtype = np.dtype(np.uint8) if is_rgb else np.dtype(planes.dtype)
    roles: tuple[str, ...] = tuple(planes._raw_roles)
    canonical = ("T", "Z", "C", "Y", "X", "S") if is_rgb else ("T", "Z", "C", "Y", "X")
    if any(r not in (*canonical, "FIXED") for r in roles):
        return None

    try:
        if st.zarr_arr is not None:
            raw_da = from_zarr(st.zarr_arr)
        else:
            store_str = str(st.store_ref)
            comp = st.arr_prefix or None
            raw_da = from_zarr(store_str, component=comp) if comp else from_zarr(store_str)
    except Exception:
        return None

    if tuple(getattr(raw_da, "shape", ())) != tuple(st.shape):
        return None

    try:
        # Squeeze FIXED singleton axes.
        if "FIXED" in roles:
            slicer = tuple(0 if r == "FIXED" else slice(None) for r in roles)
            raw_da = raw_da[slicer]
            kept_roles = [r for r in roles if r != "FIXED"]
        else:
            kept_roles = list(roles)

        # Transpose into canonical order for present axes.
        target_present = [ax for ax in canonical if ax in kept_roles]
        perm = [kept_roles.index(ax) for ax in target_present]
        if perm != list(range(len(perm))):
            raw_da = raw_da.transpose(perm)

        # Insert missing singleton axes to produce full 5D (or 6D RGB).
        if len(target_present) < len(canonical):
            expand_sel = tuple(slice(None) if ax in target_present else None for ax in canonical)
            raw_da = raw_da[expand_sel]

        if np.dtype(raw_da.dtype) != plane_dtype:
            raw_da = raw_da.astype(plane_dtype)

        n_t, n_z, n_c, h, w = planes.shape
        if layout == "5d":
            out_da = raw_da
            out_axes: tuple[str, ...] = canonical
        elif layout == "yx":
            out_da = raw_da[0, 0, 0]
            out_axes = ("Y", "X", "S") if is_rgb else ("Y", "X")
        elif layout == "zyx":
            out_da = raw_da[0, :, 0]
            out_axes = ("Z", "Y", "X", "S") if is_rgb else ("Z", "Y", "X")
        elif layout == "tyx":
            out_da = raw_da[:, 0, 0]
            out_axes = ("T", "Y", "X", "S") if is_rgb else ("T", "Y", "X")
        elif layout == "cyx":
            out_da = raw_da[0, 0, :]
            out_axes = ("C", "Y", "X", "S") if is_rgb else ("C", "Y", "X")
        else:
            flat_shape = (n_t * n_z * n_c, h, w, 3) if is_rgb else (n_t * n_z * n_c, h, w)
            out_da = raw_da.reshape(flat_shape)
            out_axes = ("N", "Y", "X", "S") if is_rgb else ("N", "Y", "X")

        if chunks is not None and not (isinstance(chunks, str) and chunks.strip().lower() == "auto"):
            rechunk_fn = getattr(out_da, "rechunk", None)
            if callable(rechunk_fn):
                target_chunks = tuple(blocks[ax] for ax in out_axes)
                out_da = rechunk_fn(target_chunks)

        return out_da
    except Exception:
        return None


def _concat_dask_blocks(da: Any, items: list[Any], axis: int) -> Any:
    if len(items) == 1:
        return items[0]
    return da.concatenate(items, axis=axis)


def _image_to_dask(imp: ImagePlus, *, chunks: Any = "auto", hyperstack: bool = True) -> Any:
    try:
        da = importlib.import_module("dask.array")
        dask_mod = importlib.import_module("dask")
    except ImportError as exc:
        raise ImportError(
            "Lazy dask integration requires the optional `dask` package, which is not "
            "installed. Install it with:\n"
            '    pip install "dask[array]"'
        ) from exc

    if not imp.planes.is_virtual():
        arr = _image_to_numpy(imp, hyperstack=hyperstack)
        return da.from_array(arr, chunks=chunks)

    planes = imp.planes
    n_t, n_z, n_c, h, w = planes.shape
    is_rgb = imp.image_type == COLOR_RGB
    plane_dtype = np.dtype(np.uint8) if is_rgb else np.dtype(planes.dtype)

    # Validate & resolve chunks before attempting Zarr fast path so invalid specs fail fast.
    layout, blocks, spatial_rechunk = _resolve_virtual_dask_chunks(
        planes,
        is_rgb=is_rgb,
        chunks=chunks,
        hyperstack=hyperstack,
    )

    zarr_da = _try_zarr_virtual_to_dask(
        imp,
        da,
        chunks=chunks,
        hyperstack=hyperstack,
        layout=layout,
        blocks=blocks,
    )
    if zarr_da is not None:
        return zarr_da

    has_concat = callable(getattr(da, "concatenate", None))

    def _read_plane_clean(t_i: int, z_i: int, c_i: int) -> np.ndarray:
        raw = np.asarray(planes.plane(t_i, z_i, c_i))
        if is_rgb:
            return np.ascontiguousarray(_unpack_rgb_view(raw))
        return np.ascontiguousarray(raw)

    # Fallback for minimal test stubs lacking `da.concatenate` when every block is 1 plane.
    t_sizes = blocks.get("T", (1,) * n_t)
    z_sizes = blocks.get("Z", (1,) * n_z)
    c_sizes = blocks.get("C", (1,) * n_c)
    is_unit_plane_blocks = (
        layout != "flat"
        and all(sz == 1 for sz in t_sizes)
        and all(sz == 1 for sz in z_sizes)
        and all(sz == 1 for sz in c_sizes)
    )

    if not has_concat and is_unit_plane_blocks:
        plane_shape = (h, w, 3) if is_rgb else (h, w)
        delayed_read = dask_mod.delayed(_read_plane_clean)
        grid = np.empty((n_t, n_z, n_c), dtype=object)
        for t in range(n_t):
            for z in range(n_z):
                for c in range(n_c):
                    grid[t, z, c] = da.from_delayed(
                        delayed_read(t, z, c), shape=plane_shape, dtype=plane_dtype
                    )
        t_blocks = [
            da.stack(
                [da.stack([grid[t, z, c] for c in range(n_c)], axis=0) for z in range(n_z)],
                axis=0,
            )
            for t in range(n_t)
        ]
        dask_5d = da.stack(t_blocks, axis=0)
        if layout == "5d":
            return dask_5d
        if layout == "yx":
            return dask_5d[0, 0, 0]
        if layout == "zyx":
            return dask_5d[0, :, 0]
        if layout == "tyx":
            return dask_5d[:, 0, 0]
        return dask_5d[0, 0, :]

    if layout == "yx":
        plane_shape = (h, w, 3) if is_rgb else (h, w)
        delayed_read = dask_mod.delayed(_read_plane_clean)
        result = da.from_delayed(delayed_read(0, 0, 0), shape=plane_shape, dtype=plane_dtype)
        out_axes_final: tuple[str, ...] = ("Y", "X", "S") if is_rgb else ("Y", "X")
    elif layout in ("zyx", "tyx", "cyx"):
        lead_ax = "Z" if layout == "zyx" else ("T" if layout == "tyx" else "C")
        lead_ranges = _block_ranges(blocks[lead_ax])

        def _read_1d_block(start: int, stop: int) -> np.ndarray:
            bn = stop - start
            bshape = (bn, h, w, 3) if is_rgb else (bn, h, w)
            out = np.empty(bshape, dtype=plane_dtype)
            for idx_b, pos in enumerate(range(start, stop)):
                if layout == "zyx":
                    out[idx_b] = _read_plane_clean(0, pos, 0)
                elif layout == "tyx":
                    out[idx_b] = _read_plane_clean(pos, 0, 0)
                else:
                    out[idx_b] = _read_plane_clean(0, 0, pos)
            return out

        delayed_1d = dask_mod.delayed(_read_1d_block)
        chunk_arrays = [
            da.from_delayed(
                delayed_1d(s0, s1),
                shape=((s1 - s0, h, w, 3) if is_rgb else (s1 - s0, h, w)),
                dtype=plane_dtype,
            )
            for s0, s1 in lead_ranges
        ]
        result = _concat_dask_blocks(da, chunk_arrays, axis=0)
        out_axes_final = (lead_ax, "Y", "X", "S") if is_rgb else (lead_ax, "Y", "X")
    elif layout == "flat":
        n_ranges = _block_ranges(blocks["N"])
        zc_stride = n_z * n_c

        def _read_flat_block(start: int, stop: int) -> np.ndarray:
            bn = stop - start
            bshape = (bn, h, w, 3) if is_rgb else (bn, h, w)
            out = np.empty(bshape, dtype=plane_dtype)
            for idx_b, flat_i in enumerate(range(start, stop)):
                t_i = flat_i // zc_stride
                rem = flat_i % zc_stride
                z_i = rem // n_c
                c_i = rem % n_c
                out[idx_b] = _read_plane_clean(t_i, z_i, c_i)
            return out

        delayed_flat = dask_mod.delayed(_read_flat_block)
        chunk_arrays = [
            da.from_delayed(
                delayed_flat(s0, s1),
                shape=((s1 - s0, h, w, 3) if is_rgb else (s1 - s0, h, w)),
                dtype=plane_dtype,
            )
            for s0, s1 in n_ranges
        ]
        result = _concat_dask_blocks(da, chunk_arrays, axis=0)
        out_axes_final = ("N", "Y", "X", "S") if is_rgb else ("N", "Y", "X")
    else:
        # 5D chunk-aligned delayed blocks: (bT, bZ, bC, H, W[, 3])
        t_ranges = _block_ranges(t_sizes)
        z_ranges = _block_ranges(z_sizes)
        c_ranges = _block_ranges(c_sizes)

        def _read_5d_block(
            t0: int, t1: int, z0: int, z1: int, c0: int, c1: int
        ) -> np.ndarray:
            bt, bz, bc = t1 - t0, z1 - z0, c1 - c0
            bshape = (bt, bz, bc, h, w, 3) if is_rgb else (bt, bz, bc, h, w)
            out = np.empty(bshape, dtype=plane_dtype)
            for ti, t_i in enumerate(range(t0, t1)):
                for zi, z_i in enumerate(range(z0, z1)):
                    for ci, c_i in enumerate(range(c0, c1)):
                        out[ti, zi, ci] = _read_plane_clean(t_i, z_i, c_i)
            return out

        delayed_5d = dask_mod.delayed(_read_5d_block)
        t_arrays: list[Any] = []
        for t0, t1 in t_ranges:
            z_arrays: list[Any] = []
            for z0, z1 in z_ranges:
                c_arrays: list[Any] = []
                for c0, c1 in c_ranges:
                    bt, bz, bc = t1 - t0, z1 - z0, c1 - c0
                    bshape = (bt, bz, bc, h, w, 3) if is_rgb else (bt, bz, bc, h, w)
                    c_arrays.append(
                        da.from_delayed(
                            delayed_5d(t0, t1, z0, z1, c0, c1),
                            shape=bshape,
                            dtype=plane_dtype,
                        )
                    )
                z_arrays.append(_concat_dask_blocks(da, c_arrays, axis=2))
            t_arrays.append(_concat_dask_blocks(da, z_arrays, axis=1))
        result = _concat_dask_blocks(da, t_arrays, axis=0)
        out_axes_final = ("T", "Z", "C", "Y", "X", "S") if is_rgb else ("T", "Z", "C", "Y", "X")

    if spatial_rechunk:
        rechunk_fn = getattr(result, "rechunk", None)
        if callable(rechunk_fn):
            result = rechunk_fn(tuple(blocks[ax] for ax in out_axes_final))

    return result


_FROM_DASK_CAL_KEYS = frozenset({
    "pixel_width",
    "pixel_height",
    "pixel_depth",
    "frame_interval",
    "unit",
    "time_unit",
    "value_unit",
    "origin",
    "x_origin",
    "y_origin",
    "z_origin",
    "channel_names",
    "axes",
    "scale",
})


def from_dask(
    array: Any,
    title: str = "dask",
    *,
    axes: str | None = None,
    calibration: Mapping[str, Any] | None = None,
) -> ImagePlus:
    """Materialize a `dask.array.Array` (or duck-typed `.compute()` array) into a calibrated `ImagePlus`.

    Does not require `dask` to be installed. Preserves explicit or shape-inferred axis
    order (`YX`, `ZYX`, `CYX`, `CZYX`, `ZCYX`, `TZYX`, `TCZYX`, `TZCYX`, and RGB `...S`)
    and applies physical calibration metadata when provided.
    """
    if array is None:
        raise ValueError("array must be a Dask array or array-like, got None")

    compute_fn = getattr(array, "compute", None)
    raw = compute_fn() if callable(compute_fn) else array
    data = np.asarray(raw)

    if data.ndim < 2 or 0 in data.shape:
        raise ValueError(f"Expected a non-empty >=2D array; got shape {data.shape}")

    if axes is not None:
        if not isinstance(axes, str) or not axes.strip():  # type: ignore[redundant-expr]  # defensive runtime guard
            raise ValueError(f"axes must be a non-empty string; got {axes!r}")
        resolved_axes = axes.strip().upper()
        if len(resolved_axes) != data.ndim:
            raise ValueError(
                f"Expected one axis label per dimension ({data.ndim}); "
                f"got axes={axes!r} for shape {data.shape}"
            )
        is_rgb = "S" in resolved_axes
    else:
        inferred_map = {
            2: ("YX", False),
            3: ("ZYX", False),
            4: ("ZCYX", False),
            5: ("TZCYX", False),
        }
        if data.ndim in inferred_map:
            resolved_axes, is_rgb = inferred_map[data.ndim]
        elif data.ndim == 6 and data.shape[-1] in (3, 4):
            resolved_axes, is_rgb = "TZCYXS", True
        else:
            raise ValueError(
                f"Cannot infer axes for array with ndim={data.ndim}, shape={data.shape}; "
                "pass axes= explicitly"
            )

    from pyfiji.ext import volumes

    # Prepare calibration specification (supports Calibration or Mapping including get_calibration() dicts).
    cal_for_volumes: Any = None
    extra_origin: tuple[float | None, float | None, float | None] = (None, None, None)
    value_unit: str | None = None
    channel_names: Sequence[str | None] | None = None

    if calibration is not None:
        if isinstance(calibration, Calibration):
            cal_for_volumes = calibration.copy()
        elif isinstance(calibration, Mapping):
            unknown = set(calibration.keys()) - _FROM_DASK_CAL_KEYS
            if unknown:
                raise ValueError(f"Unsupported calibration keys: {sorted(unknown)}")
            cal_dict: dict[str, Any] = {}
            for key in ("pixel_width", "pixel_height", "pixel_depth", "frame_interval", "unit", "time_unit"):
                if key in calibration and calibration[key] is not None:
                    cal_dict[key] = calibration[key]

            # Fall back to `scale` tuple aligned with `resolved_axes` if explicit pixel sizes omitted.
            raw_scale = calibration.get("scale")
            if raw_scale is not None and not isinstance(raw_scale, (str, bytes)):
                scale_vals = [float(v) for v in raw_scale]
                if len(scale_vals) == len(resolved_axes):
                    axis_to_scale = dict(zip(resolved_axes, scale_vals, strict=True))
                    if "pixel_width" not in cal_dict and "X" in axis_to_scale:
                        cal_dict["pixel_width"] = axis_to_scale["X"]
                    if "pixel_height" not in cal_dict and "Y" in axis_to_scale:
                        cal_dict["pixel_height"] = axis_to_scale["Y"]
                    if "pixel_depth" not in cal_dict and "Z" in axis_to_scale:
                        cal_dict["pixel_depth"] = axis_to_scale["Z"]
                    if "frame_interval" not in cal_dict and "T" in axis_to_scale:
                        cal_dict["frame_interval"] = axis_to_scale["T"]

            if "channel_names" in calibration and calibration["channel_names"] is not None:
                channel_names = calibration["channel_names"]
            if "value_unit" in calibration and calibration["value_unit"] is not None:
                value_unit = str(calibration["value_unit"])

            raw_origin = calibration.get("origin")
            if raw_origin is not None:
                orig_seq = list(raw_origin)
                if len(orig_seq) not in (2, 3):
                    raise ValueError(f"origin must have length 2 or 3; got {raw_origin!r}")
                extra_origin = (
                    float(orig_seq[0]),
                    float(orig_seq[1]),
                    float(orig_seq[2]) if len(orig_seq) == 3 else None,
                )
            else:
                xo = calibration.get("x_origin")
                yo = calibration.get("y_origin")
                zo = calibration.get("z_origin")
                extra_origin = (
                    float(xo) if xo is not None else None,
                    float(yo) if yo is not None else None,
                    float(zo) if zo is not None else None,
                )

            cal_for_volumes = cal_dict if cal_dict else None
        else:
            raise TypeError(
                "calibration must be a Calibration instance, mapping, or None; "
                f"got {type(calibration).__name__}"
            )

    imp = volumes.numpy_to_image_axes(
        data,
        title=str(title),
        rgb=is_rgb,
        axes=resolved_axes,
        calibration=cal_for_volumes,
        channel_names=channel_names,
    )

    if value_unit is not None:
        imp.calibration.set_value_unit(value_unit)
    ox, oy, oz = extra_origin
    if ox is not None:
        imp.calibration.x_origin = ox
    if oy is not None:
        imp.calibration.y_origin = oy
    if oz is not None:
        imp.calibration.z_origin = oz

    return imp


def _calibration_info_for_imp(imp: ImagePlus, *, hyperstack: bool = False) -> dict[str, Any]:
    from pyfiji.ext.volumes import _has_spatial_z, _spatial_calibration

    cal = imp.calibration or Calibration()
    z_active = _has_spatial_z(imp)
    (pd, ph, pw), unit = _spatial_calibration(cal, z_active=z_active)
    fi = float(cal.frame_interval)

    n_t = int(imp.n_frames)
    n_z = int(imp.n_slices)
    n_c = int(imp.n_channels)
    t_scale = fi if fi > 0.0 else 1.0
    if hyperstack or sum(n > 1 for n in (n_t, n_z, n_c)) > 1:
        axes = "TZCYX"
        scale: tuple[float, ...] = (t_scale, pd, 1.0, ph, pw)
    elif n_t == 1 and n_z == 1 and n_c == 1:
        axes = "YX"
        scale = (ph, pw)
    elif n_t == 1 and n_c == 1:
        axes = "ZYX"
        scale = (pd, ph, pw)
    elif n_z == 1 and n_c == 1:
        axes = "TYX"
        scale = (t_scale, ph, pw)
    else:
        axes = "CYX"
        scale = (1.0, ph, pw)
    if imp.image_type == COLOR_RGB:
        axes = axes + "S"
        scale = (*scale, 1.0)

    prop = imp.get_prop("OME.ChannelNames") or imp.get_property("OME.ChannelNames")
    ch_names: list[str] | None = None
    if isinstance(prop, str) and prop.strip():
        parts = [p.strip() for p in prop.splitlines()]
        if len(parts) == max(1, n_c) and any(parts):
            ch_names = [p if p else f"Channel {i + 1}" for i, p in enumerate(parts)]
    if ch_names is None:
        ch_names = [f"Channel {i + 1}" for i in range(max(1, n_c))]

    return {
        "pixel_width": pw,
        "pixel_height": ph,
        "pixel_depth": pd,
        "x_origin": float(cal.x_origin),
        "y_origin": float(cal.y_origin),
        "z_origin": float(cal.z_origin),
        "z_slice": n_z == 1 and z_active,
        "frame_interval": fi,
        "unit": unit,
        "time_unit": str(cal.time_unit or "sec"),
        "axes": axes,
        "dimensions": (n_t, n_z, n_c),
        "scale": scale,
        "channel_names": ch_names,
    }


def _napari_geometry(imp: ImagePlus, *, hyperstack: bool = False) -> dict[str, Any]:
    """Map the same spatial axes to both Napari scale and physical translation."""
    info = _calibration_info_for_imp(imp, hyperstack=hyperstack)
    axes = info["axes"].removesuffix("S")
    scale = info.pop("scale")[:len(axes)]  # RGB samples have no transform axis.
    if not hyperstack and axes == "TZCYX":
        # Only the transform is compact. Keep the logical axes in metadata
        # so the flattened planes can be restored in T, Z, C order.
        axes = "ZYX" if imp.n_slices > 1 else "TYX"
        scale = (scale[1] if imp.n_slices > 1 else scale[0], *scale[-2:])
    geometry = {"scale": scale, "metadata": info}
    translate = tuple(
        -info.get(f"{axis.lower()}_origin", 0.0) * step
        for axis, step in zip(axes, scale, strict=True)
    )
    if any(translate):
        geometry["translate"] = translate
    return geometry


def _image_to_napari(
    imp: ImagePlus,
    *,
    hyperstack: bool = False,
    lazy: bool = False,
    extra_kwargs: Mapping[str, Any] | None = None,
) -> tuple[Any, dict[str, Any], str]:
    layer_kwargs = _napari_geometry(imp, hyperstack=hyperstack)
    data: Any = (
        _image_to_dask(imp, hyperstack=hyperstack)
        if lazy
        else _image_to_numpy(imp, hyperstack=hyperstack)
    )
    is_rgb = imp.image_type == COLOR_RGB
    layer_kwargs.update(name=imp.title or "Untitled", rgb=is_rgb)
    dmin, dmax = imp.display_range()
    if math.isfinite(dmin) and math.isfinite(dmax) and dmin < dmax:
        layer_kwargs["contrast_limits"] = (float(dmin), float(dmax))
    if not is_rgb and imp.n_channels > 1:
        if hyperstack:
            layer_kwargs["channel_axis"] = 2
        elif imp.n_frames == imp.n_slices == 1:
            layer_kwargs["channel_axis"] = 0
    if extra_kwargs:
        layer_kwargs.update(extra_kwargs)

    return (data, layer_kwargs, "image")


def _infer_napari_layer_type(obj: Any) -> str:
    if isinstance(obj, ImagePlus):
        return "image"
    if isinstance(obj, Roi):
        return "points" if obj.type == POINT else "shapes"
    if isinstance(obj, (Overlay, roi_manager.RoiManager)):
        return "shapes"
    if isinstance(obj, np.ndarray):
        if np.issubdtype(obj.dtype, np.integer) or obj.dtype == np.bool_:
            return "labels"
        if obj.ndim == 2 and obj.shape[1] in (2, 3, 4):
            return "points"
        raise ValueError(
            f"Cannot infer Napari layer_type for ndarray with shape={obj.shape}, dtype={obj.dtype}; "
            "pass layer_type= explicitly"
        )
    if isinstance(obj, Sequence) and not isinstance(obj, (str, bytes)):
        if len(obj) == 0:
            raise ValueError("Cannot infer Napari layer_type for an empty sequence; pass layer_type= explicitly")
        first = obj[0]
        if isinstance(first, Roi):
            return "shapes"
        if isinstance(first, (Spot, Emitter)):
            return "points"
        if isinstance(first, Track):
            return "tracks"
    raise TypeError(
        f"Cannot infer Napari layer_type for {type(obj).__name__} "
        "(expected ImagePlus, Roi, Overlay, RoiManager, Spot/Emitter, Track, or ndarray); "
        "pass layer_type= explicitly"
    )


def _labels_to_napari(obj: Any, extra_kwargs: Mapping[str, Any]) -> tuple[np.ndarray, dict[str, Any], str]:
    layer_meta: dict[str, Any] = {"name": "labels"}
    if isinstance(obj, ImagePlus):
        arr = _image_to_numpy(obj, hyperstack=False)
        if not np.issubdtype(arr.dtype, np.integer):
            raise ValueError(f"labels ImagePlus must have integer dtype; got {arr.dtype}")
        layer_meta["name"] = obj.title or "labels"
        layer_meta.update(_napari_geometry(obj))
    else:
        arr = np.asarray(obj)
        if arr.dtype == np.bool_:
            arr = arr.astype(np.uint8)
        elif not np.issubdtype(arr.dtype, np.integer):
            raise ValueError(f"labels array must have integer dtype; got {arr.dtype}")
    layer_meta.update(extra_kwargs)
    return (arr, layer_meta, "labels")


def _roi_to_napari_shape(roi: Roi) -> tuple[np.ndarray, str]:
    """Convert one `Roi` to `(coords_yx_ndarray, napari_shape_type)`."""
    if roi.type == RECTANGLE:
        bx, by, bw, bh = roi.float_bounds()
        arr = np.array(
            [[by, bx], [by, bx + bw], [by + bh, bx + bw], [by + bh, bx]],
            dtype=np.float64,
        )
        return arr, "rectangle"

    if roi.type == OVAL:
        bx, by, bw, bh = roi.float_bounds()
        arr = np.array(
            [[by, bx], [by, bx + bw], [by + bh, bx + bw], [by + bh, bx]],
            dtype=np.float64,
        )
        return arr, "ellipse"

    if roi.type == LINE:
        x1, y1, x2, y2 = roi_module.line_ends(roi)
        return np.array([[y1, x1], [y2, x2]], dtype=np.float64), "line"

    if roi.type in (POLYLINE, FREELINE, ANGLE):
        if roi.x_spline is not None and roi.y_spline is not None:
            pts = np.column_stack([np.asarray(roi.y_spline, dtype=np.float64), np.asarray(roi.x_spline, dtype=np.float64)])
        else:
            pts = np.column_stack([np.asarray(roi.ys, dtype=np.float64), np.asarray(roi.xs, dtype=np.float64)])
        return pts, "path"

    if roi.type in (POLYGON, FREEROI, TRACED_ROI):
        if roi.x_spline is not None and roi.y_spline is not None:
            pts = np.column_stack([np.asarray(roi.y_spline, dtype=np.float64), np.asarray(roi.x_spline, dtype=np.float64)])
        elif roi.xs and roi.ys:
            pts = np.column_stack([np.asarray(roi.ys, dtype=np.float64), np.asarray(roi.xs, dtype=np.float64)])
        else:
            bx, by, bw, bh = roi.float_bounds()
            pts = np.array([[by, bx], [by, bx + bw], [by + bh, bx + bw], [by + bh, bx]], dtype=np.float64)
        return pts, "polygon"

    if roi.type == COMPOSITE:
        polys = _shape_roi_to_polygons(roi)
        if polys:
            outer_ring = polys[0][0]
            open_ring = outer_ring[:-1] if len(outer_ring) > 1 and outer_ring[0] == outer_ring[-1] else outer_ring
            pts = np.array([[p[1], p[0]] for p in open_ring], dtype=np.float64)
            return pts, "polygon"

    bx, by, bw, bh = roi.float_bounds()
    arr = np.array(
        [[by, bx], [by, bx + bw], [by + bh, bx + bw], [by + bh, bx]],
        dtype=np.float64,
    )
    return arr, "rectangle"


def _shapes_to_napari(obj: Any, extra_kwargs: Mapping[str, Any]) -> tuple[list[np.ndarray], dict[str, Any], str]:
    roi_list = _iter_rois(obj)
    shape_data: list[np.ndarray] = []
    shape_types: list[str] = []
    names: list[str] = []
    roi_types: list[int] = []
    edge_colors: list[tuple[float, float, float, float]] = []
    edge_widths: list[float] = []

    for idx, roi in enumerate(roi_list):
        coords, stype = _roi_to_napari_shape(roi)
        shape_data.append(coords)
        shape_types.append(stype)
        names.append(roi.name or f"roi-{idx + 1}")
        roi_types.append(int(roi.type))
        c = roi.stroke_color
        if c is not None:
            edge_colors.append((c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, 1.0))
        else:
            edge_colors.append((1.0, 1.0, 0.0, 1.0))
        edge_widths.append(float(roi.stroke_width) if roi.stroke_width > 0 else 1.0)

    layer_meta: dict[str, Any] = {
        "name": "shapes",
        "shape_type": shape_types,
        "edge_color": edge_colors if shape_data else [],
        "edge_width": edge_widths if shape_data else [],
        "properties": {
            "name": names,
            "roi_type": roi_types,
        },
    }
    layer_meta.update(extra_kwargs)
    return (shape_data, layer_meta, "shapes")


def _points_to_napari(obj: Any, extra_kwargs: Mapping[str, Any]) -> tuple[np.ndarray, dict[str, Any], str]:
    if isinstance(obj, Roi):
        xs = obj.xs if obj.xs else (obj.x,)
        ys = obj.ys if obj.ys else (obj.y,)
        coords = np.column_stack(
            [np.asarray(ys, dtype=np.float64), np.asarray(xs, dtype=np.float64)]
        )
        props: dict[str, Any] = {}
        if obj.point_counters is not None:
            props["counters"] = list(obj.point_counters[: len(coords)])
        layer_meta: dict[str, Any] = {
            "name": obj.name or "points",
            "properties": props,
            "metadata": {
                "source_type": "point_roi",
                "point_type": int(obj.point_type),
                "point_size": int(obj.point_size),
                "show_labels": bool(obj.show_labels),
            },
        }
        layer_meta.update(extra_kwargs)
        return (coords, layer_meta, "points")

    if isinstance(obj, np.ndarray):
        arr = np.asarray(obj, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] not in (2, 3, 4):
            raise ValueError(
                f"Points array must have shape (N, 2|3|4); got {arr.shape}"
            )
        layer_meta = {"name": "points", "properties": {}}
        layer_meta.update(extra_kwargs)
        return (arr, layer_meta, "points")

    seq = list(obj)
    if not seq:
        layer_meta = {"name": "points", "properties": {}}
        layer_meta.update(extra_kwargs)
        return (np.empty((0, 2), dtype=np.float64), layer_meta, "points")

    if all(isinstance(x, Spot) for x in seq):
        has_t = any(int(s.frame) != 0 for s in seq)
        has_z = any(float(s.z) != 0.0 for s in seq)
        if has_t and has_z:
            coords = np.array([[float(s.frame), float(s.z), float(s.y), float(s.x)] for s in seq], dtype=np.float64)
            axes_str = "tzyx"
        elif has_t:
            coords = np.array([[float(s.frame), float(s.y), float(s.x)] for s in seq], dtype=np.float64)
            axes_str = "tyx"
        elif has_z:
            coords = np.array([[float(s.z), float(s.y), float(s.x)] for s in seq], dtype=np.float64)
            axes_str = "zyx"
        else:
            coords = np.array([[float(s.y), float(s.x)] for s in seq], dtype=np.float64)
            axes_str = "yx"
        layer_meta = {
            "name": "spots",
            "properties": {
                "id": [int(s.id) for s in seq],
                "frame": [int(s.frame) for s in seq],
                "z": [float(s.z) for s in seq],
                "radius": [float(s.radius) for s in seq],
                "intensity": [float(s.intensity) for s in seq],
                "quality": [float(s.quality) for s in seq],
            },
            "metadata": {"source_type": "spot", "axes": axes_str},
        }
        layer_meta.update(extra_kwargs)
        return (coords, layer_meta, "points")

    if all(isinstance(x, Emitter) for x in seq):
        has_t = any(int(e.frame) != 0 for e in seq)
        if has_t:
            coords = np.array([[float(e.frame), float(e.y), float(e.x)] for e in seq], dtype=np.float64)
            axes_str = "tyx"
        else:
            coords = np.array([[float(e.y), float(e.x)] for e in seq], dtype=np.float64)
            axes_str = "yx"
        layer_meta = {
            "name": "emitters",
            "properties": {
                "frame": [int(e.frame) for e in seq],
                "photons": [float(e.photons) for e in seq],
                "background": [float(e.background) for e in seq],
                "sigma_x": [float(e.sigma_x) for e in seq],
                "sigma_y": [float(e.sigma_y) for e in seq],
                "uncertainty_xy": [float(e.uncertainty_xy) for e in seq],
                "snr": [float(e.snr) for e in seq],
                "chi_squared": [float(e.chi_squared) for e in seq],
                "detections": [int(e.detections) for e in seq],
            },
            "metadata": {"source_type": "emitter", "axes": axes_str},
        }
        layer_meta.update(extra_kwargs)
        return (coords, layer_meta, "points")

    raise TypeError(f"Unsupported points payload element type: {type(seq[0]).__name__}")


def _tracks_to_napari(obj: Any, extra_kwargs: Mapping[str, Any]) -> tuple[np.ndarray, dict[str, Any], str]:
    tracks = list(obj)
    if not all(isinstance(t, Track) for t in tracks):
        raise TypeError("Expected a sequence of Track objects for layer_type='tracks'")

    has_z = any(float(s.z) != 0.0 for t in tracks for s in t.spots)
    rows: list[list[float]] = []
    spot_ids: list[int] = []
    radii: list[float] = []
    intensities: list[float] = []
    qualities: list[float] = []

    for trk in tracks:
        tid = float(trk.id)
        for sp in sorted(trk.spots, key=lambda s: (s.frame, s.z, s.y, s.x, s.id)):
            if has_z:
                rows.append([tid, float(sp.frame), float(sp.z), float(sp.y), float(sp.x)])
            else:
                rows.append([tid, float(sp.frame), float(sp.y), float(sp.x)])
            spot_ids.append(int(sp.id))
            radii.append(float(sp.radius))
            intensities.append(float(sp.intensity))
            qualities.append(float(sp.quality))

    arr = (
        np.array(rows, dtype=np.float64)
        if rows
        else np.empty((0, 5 if has_z else 4), dtype=np.float64)
    )
    layer_meta: dict[str, Any] = {
        "name": "tracks",
        "properties": {
            "spot_id": spot_ids,
            "radius": radii,
            "intensity": intensities,
            "quality": qualities,
        },
        "metadata": {"axes": "tzyx" if has_z else "tyx"},
    }
    layer_meta.update(extra_kwargs)
    return (arr, layer_meta, "tracks")


def annotations_to_napari_layer(
    obj: Any,
    *,
    layer_type: str | None = None,
    hyperstack: bool = False,
    lazy: bool = False,
    **kwargs: Any,
) -> tuple[Any, dict[str, Any], str]:
    """Convert an `ImagePlus`, label map, `Roi`/`Overlay`, `Spot`/`Emitter`, or `Track` sequence into a Napari `(data, metadata, layer_type)` tuple."""
    resolved_type = _infer_napari_layer_type(obj) if layer_type is None else str(layer_type).lower()
    if resolved_type not in _VALID_NAPARI_LAYER_TYPES:
        raise ValueError(
            f"Unsupported Napari layer_type {layer_type!r}; "
            f"expected one of {sorted(_VALID_NAPARI_LAYER_TYPES)}"
        )

    if resolved_type == "image":
        if not isinstance(obj, ImagePlus):
            raise TypeError(f"Expected ImagePlus for layer_type='image'; got {type(obj).__name__}")
        return _image_to_napari(obj, hyperstack=hyperstack, lazy=lazy, extra_kwargs=kwargs)
    if resolved_type == "labels":
        return _labels_to_napari(obj, kwargs)
    if resolved_type == "shapes":
        return _shapes_to_napari(obj, kwargs)
    if resolved_type == "points":
        return _points_to_napari(obj, kwargs)
    return _tracks_to_napari(obj, kwargs)


def _napari_to_image(
    data: Any,
    metadata: Mapping[str, Any] | None,
    *,
    title: str | None,
) -> ImagePlus:
    from pyfiji.ext.volumes import _Z_SLICE_PROPERTY, _spatial_calibration

    meta = dict(metadata) if metadata is not None else {}
    inner = meta.get("metadata")
    inner_meta = dict(inner) if isinstance(inner, Mapping) else {}

    resolved_title = (
        str(title)
        if title is not None
        else str(
            meta.get("name")
            or meta.get("title")
            or inner_meta.get("name")
            or inner_meta.get("title")
            or "Untitled"
        )
    )

    is_rgb = bool(meta.get("rgb", False))
    channel_axis = meta.get("channel_axis", None)
    axes_hint = str(meta.get("axes") or inner_meta.get("axes") or "").upper().removesuffix("S")

    arr = np.asarray(data)
    data_ndim = arr.ndim
    ch_axis: int | None = None
    if channel_axis is not None:
        if isinstance(channel_axis, (bool, np.bool_)) or not isinstance(
            channel_axis, (int, np.integer)
        ):
            raise ValueError(f"channel_axis must be an integer or None; got {channel_axis!r}")
        raw_axis = int(channel_axis)
        if not (-arr.ndim <= raw_axis < arr.ndim):
            raise ValueError(
                f"channel_axis={raw_axis} is out of bounds for array with {arr.ndim} dimensions"
            )
        ch_axis = raw_axis + arr.ndim if raw_axis < 0 else raw_axis

    if is_rgb:
        if arr.ndim == 5 and arr.shape[-1] in (3, 4):
            arr = arr[:, :, None, :, :, :]
    else:
        if arr.ndim == 4:
            if ch_axis == 0:
                arr = np.moveaxis(arr, 0, 1)[None, ...]
            elif ch_axis == 1:
                arr = arr[None, ...]
            else:
                arr = arr[:, :, None, :, :]
        elif arr.ndim == 5 and ch_axis is not None and ch_axis != 2:
            if ch_axis in (0, 1):
                arr = np.moveaxis(arr, ch_axis, 2)

    if is_rgb:
        if arr.ndim not in (3, 4, 6) or arr.shape[-1] not in (3, 4):
            raise ValueError(
                "rgb=True expects shape (H, W, 3), (N, H, W, 3), or (T, Z, C, H, W, 3); "
                f"got {arr.shape}"
            )
        channels = arr[..., :3]
        if channels.dtype != np.uint8:
            channels = np.clip(np.rint(channels), 0, 255).astype(np.uint8)
        packed = color_processor.pack_rgb(channels)
        imp = ImagePlus(resolved_title, ArrayPlanes(packed), image_type=COLOR_RGB)
    else:
        if arr.dtype == np.uint8:
            image_type = GRAY8
        elif arr.dtype == np.uint16:
            image_type = GRAY16
        elif arr.dtype == np.float32:
            image_type = GRAY32
        elif arr.dtype == np.bool_:
            arr = np.where(arr, np.uint8(255), np.uint8(0))
            image_type = GRAY8
        else:
            arr = arr.astype(np.float32)
            image_type = GRAY32
        imp = ImagePlus(resolved_title, ArrayPlanes(arr), image_type=image_type)
        if image_type in (GRAY16, GRAY32):
            imp.reset_display_range()

    fields = {**inner_meta, **meta}
    if arr.ndim == (4 if is_rgb else 3):
        dims = fields.get("dimensions")
        # Compact RGB keeps C in the layer and uses the trailing S for color.
        # Napari's channel_axis is unset, so use the same hint for transforms.
        if ch_axis == 0 or axes_hint == "CYX":
            imp.set_dimensions(arr.shape[0], 1, 1)
        elif axes_hint.startswith("T") and len(axes_hint) == 3:
            imp.set_dimensions(1, 1, arr.shape[0])
        elif (
            axes_hint == "TZCYX"
            and isinstance(dims, (tuple, list))
            and len(dims) == 3
            and all(
                isinstance(d, (int, np.integer)) and not isinstance(d, bool) and d > 0
                for d in dims
            )
        ):
            n_t, n_z, n_c = map(int, dims)
            if n_t * n_z * n_c == arr.shape[0]:
                imp.set_dimensions(n_c, n_z, n_t)
                # Match the compact transform chosen by _napari_geometry.
                axes_hint = "ZYX" if n_z > 1 else "TYX"

    def transform(key: str) -> dict[str, float]:
        """Read scale and translation in the original array order, before moving C."""
        raw = fields.get(key)
        if raw is None:
            return {}
        try:
            entries = tuple(raw)
        except TypeError as exc:
            raise ValueError(f"Napari {key} must be a sequence of numbers") from exc
        if isinstance(raw, (bytes, bytearray, Mapping)) or any(
            isinstance(v, (bool, np.bool_)) or not isinstance(v, Real) for v in entries
        ):
            raise ValueError(f"Napari {key} must contain real numbers")
        try:
            values = tuple(float(v) for v in entries)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Napari {key} must contain finite numbers") from exc
        if not all(math.isfinite(v) for v in values):
            raise ValueError(f"Napari {key} must contain finite numbers")
        if key == "scale" and any(v <= 0 for v in values):
            raise ValueError("Napari scale must contain only positive values")
        if is_rgb and len(values) == data_ndim:
            values = values[:-1]
        if len(values) == 2:
            axes = "YX"
        elif len(values) == 3:
            if ch_axis == 0:
                axes = "CYX"
            elif axes_hint in ("CYX", "TYX"):
                axes = axes_hint
            else:
                axes = "ZYX"
        elif len(values) == 4:
            axes = "CZYX" if ch_axis == 0 else "ZCYX" if ch_axis == 1 else "TZYX"
        elif len(values) == 5:
            axes = "CTZYX" if ch_axis == 0 else "TCZYX" if ch_axis == 1 else "TZCYX"
        else:
            raise ValueError(f"Napari {key} must have 2 to 5 components")
        return dict(zip(axes, values, strict=True))

    scale = transform("scale")
    translate = transform("translate")
    pixel_width = scale.get("X", fields.get("pixel_width"))
    pixel_height = scale.get("Y", fields.get("pixel_height"))
    pixel_depth = scale.get("Z", fields.get("pixel_depth"))
    frame_interval = fields.get("frame_interval")
    # Napari uses a unit step even when the image has no temporal calibration.
    if "T" in scale and not (scale["T"] == 1 and frame_interval == 0):
        frame_interval = scale["T"]

    cal = Calibration()
    if pixel_width is not None and float(pixel_width) > 0:
        cal.pixel_width = float(pixel_width)
    if pixel_height is not None and float(pixel_height) > 0:
        cal.pixel_height = float(pixel_height)
    if pixel_depth is not None and float(pixel_depth) > 0:
        cal.pixel_depth = float(pixel_depth)
    if frame_interval is not None and float(frame_interval) >= 0:
        cal.frame_interval = float(frame_interval)
    unit = fields.get("unit")
    if unit is not None:
        cal.set_unit(str(unit))
    time_unit = fields.get("time_unit")
    if time_unit is not None:
        cal.set_time_unit(str(time_unit))
    if fields.get("z_slice"):
        imp.set_property(_Z_SLICE_PROPERTY, True)
    # Only sizes taken from per-axis metadata need conversion. Explicit Napari
    # scales and translations are already expressed in the common layer unit.
    if "Y" not in scale and fields.get("y_unit"):
        cal.set_y_unit(fields["y_unit"])
    if "Z" not in scale and fields.get("z_unit"):
        cal.set_z_unit(fields["z_unit"])
    if cal.y_unit or cal.z_unit:
        z_active = imp.n_slices > 1 or bool(fields.get("z_slice") or fields.get("z_origin"))
        sizes, cal.unit = _spatial_calibration(cal, z_active=z_active)
        cal.pixel_depth, cal.pixel_height, cal.pixel_width = sizes
        cal.y_unit = cal.z_unit = None

    def origin(axis: str, step: float) -> float:
        saved = fields.get(f"{axis.lower()}_origin")
        if axis not in translate:
            return 0.0 if saved is None else float(saved)
        # Preserve the exact index when the transform is unchanged. Multiplying
        # and then dividing by a fractional step can introduce rounding error.
        if isinstance(saved, (int, float)) and -saved * step == translate[axis]:
            return float(saved)
        return -translate[axis] / step

    cal.x_origin = origin("X", cal.pixel_width)
    cal.y_origin = origin("Y", cal.pixel_height)
    cal.z_origin = origin("Z", cal.pixel_depth)
    imp.set_calibration(cal)

    channel_names = fields.get("channel_names")
    if channel_names is not None and not isinstance(channel_names, (str, bytes)):
        names = [str(n).strip() or f"Channel {i + 1}" for i, n in enumerate(channel_names)]
        if names:
            imp.set_prop("OME.ChannelNames", "\n".join(names))

    contrast_limits = meta.get("contrast_limits")
    if contrast_limits is not None and len(contrast_limits) == 2:
        lo, hi = float(contrast_limits[0]), float(contrast_limits[1])
        if math.isfinite(lo) and math.isfinite(hi) and lo < hi:
            imp.set_display_range(lo, hi)

    return imp


def _napari_to_shapes(data: Any, metadata: Mapping[str, Any] | None) -> list[Roi]:
    meta = dict(metadata) if metadata is not None else {}
    raw_shapes = list(data)
    raw_types = meta.get("shape_type")
    if isinstance(raw_types, str):
        shape_types = [raw_types] * len(raw_shapes)
    elif isinstance(raw_types, Sequence):
        shape_types = [str(t) for t in raw_types]
    else:
        shape_types = []

    props = meta.get("properties")
    prop_names: Sequence[Any] | None = None
    if isinstance(props, Mapping):
        prop_names = props.get("name")
    edge_colors = meta.get("edge_color")
    edge_widths = meta.get("edge_width")

    rois: list[Roi] = []
    for idx, raw_coords in enumerate(raw_shapes):
        pts = np.asarray(raw_coords, dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] < 2 or pts.shape[0] == 0:
            continue
        ys = pts[:, -2]
        xs = pts[:, -1]
        stype = shape_types[idx].lower() if idx < len(shape_types) else (
            "line" if len(pts) == 2 else "polygon"
        )

        if stype == "rectangle":
            x0, y0 = float(np.min(xs)), float(np.min(ys))
            w, h = float(np.max(xs) - x0), float(np.max(ys) - y0)
            if all(v.is_integer() for v in (x0, y0, w, h)):
                roi = Roi(int(x0), int(y0), max(1, int(w)), max(1, int(h)), type=RECTANGLE)
            else:
                roi = roi_module.of_doubles(x0, y0, max(w, 1e-6), max(h, 1e-6))
        elif stype == "ellipse":
            if len(pts) == 2:
                cy, cx = float(ys[0]), float(xs[0])
                ry, rx = abs(float(ys[1])), abs(float(xs[1]))
                x0, y0, w, h = cx - rx, cy - ry, 2.0 * rx, 2.0 * ry
            else:
                x0, y0 = float(np.min(xs)), float(np.min(ys))
                w, h = float(np.max(xs) - x0), float(np.max(ys) - y0)
            if all(v.is_integer() for v in (x0, y0, w, h)):
                roi = Roi(int(x0), int(y0), max(1, int(w)), max(1, int(h)), type=OVAL)
            else:
                roi = roi_module.of_doubles(x0, y0, max(w, 1e-6), max(h, 1e-6))
                roi.type = OVAL
        elif stype == "line" and len(pts) >= 2:
            roi = roi_module.line_roi(float(xs[0]), float(ys[0]), float(xs[1]), float(ys[1]))
        elif stype == "path":
            is_int = all(float(v).is_integer() for v in xs) and all(float(v).is_integer() for v in ys)
            if is_int:
                roi = roi_module.polygon_roi_from_points(
                    [int(v) for v in xs], [int(v) for v in ys], POLYLINE, sub_pixel=False
                )
            else:
                roi = roi_module.polygon_roi_from_points(
                    xs.tolist(), ys.tolist(), POLYLINE, sub_pixel=True
                )
        else:
            is_int = all(float(v).is_integer() for v in xs) and all(float(v).is_integer() for v in ys)
            if is_int:
                roi = roi_module.polygon_roi_from_points(
                    [int(v) for v in xs], [int(v) for v in ys], POLYGON, sub_pixel=False
                )
            else:
                roi = roi_module.polygon_roi_from_points(
                    xs.tolist(), ys.tolist(), POLYGON, sub_pixel=True
                )

        if prop_names is not None and idx < len(prop_names) and prop_names[idx] is not None:
            roi.name = str(prop_names[idx])
        if isinstance(edge_colors, Sequence) and idx < len(edge_colors):
            ec = edge_colors[idx]
            if isinstance(ec, Sequence) and not isinstance(ec, (str, bytes)) and len(ec) >= 3:
                scale_rgb = 255.0 if max(float(ec[0]), float(ec[1]), float(ec[2])) <= 1.0 else 1.0
                roi.stroke_color = (
                    int(round(float(ec[0]) * scale_rgb)) & 0xFF,
                    int(round(float(ec[1]) * scale_rgb)) & 0xFF,
                    int(round(float(ec[2]) * scale_rgb)) & 0xFF,
                )
        if isinstance(edge_widths, Sequence) and idx < len(edge_widths):
            ew = float(edge_widths[idx])
            if ew > 0.0:
                roi.set_stroke_width(ew)
        if pts.shape[1] >= 3:
            z_or_t = int(round(float(pts[0, 0]))) + 1
            if z_or_t >= 1:
                roi.set_position(z_or_t)

        rois.append(roi)
    return rois


def _napari_to_points(
    data: Any,
    metadata: Mapping[str, Any] | None,
    *,
    title: str | None,
) -> Roi | list[Spot]:
    meta = dict(metadata) if metadata is not None else {}
    inner = meta.get("metadata")
    inner_meta = dict(inner) if isinstance(inner, Mapping) else {}
    props = meta.get("properties")
    props_map = dict(props) if isinstance(props, Mapping) else {}

    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] not in (2, 3, 4):
        raise ValueError(f"Napari points array must have shape (N, 2|3|4); got {arr.shape}")

    spot_keys = {"id", "radius", "intensity", "quality", "spot_id"}
    has_spot_meta = (
        inner_meta.get("source_type") == "spot"
        or bool(spot_keys & set(props_map.keys()))
        or arr.shape[1] in (3, 4)
    )

    if not has_spot_meta and arr.shape[1] == 2:
        roi = roi_module.make_point_roi(
            arr[:, 1].tolist(),
            arr[:, 0].tolist(),
            point_type=int(inner_meta.get("point_type", 0)),
            point_size=int(inner_meta.get("point_size", 1)),
            show_labels=bool(inner_meta.get("show_labels", False)),
        )
        name_val = title if title is not None else meta.get("name")
        if name_val:
            roi.name = str(name_val)
        if isinstance(props_map.get("counters"), Sequence):
            roi.set_counters([int(c) for c in props_map["counters"]])
        return roi

    axes_hint = str(inner_meta.get("axes") or meta.get("axes") or "").lower()
    ids = props_map.get("id")
    frames_prop = props_map.get("frame")
    zs_prop = props_map.get("z")
    radii = props_map.get("radius")
    intensities = props_map.get("intensity")
    qualities = props_map.get("quality")

    spots: list[Spot] = []
    for i in range(arr.shape[0]):
        if arr.shape[1] == 2:
            y_val, x_val = float(arr[i, 0]), float(arr[i, 1])
            frame_val = int(frames_prop[i]) if isinstance(frames_prop, Sequence) and i < len(frames_prop) else 0
            z_val = float(zs_prop[i]) if isinstance(zs_prop, Sequence) and i < len(zs_prop) else 0.0
        elif arr.shape[1] == 3:
            if axes_hint == "zyx":
                z_val, y_val, x_val = float(arr[i, 0]), float(arr[i, 1]), float(arr[i, 2])
                frame_val = int(frames_prop[i]) if isinstance(frames_prop, Sequence) and i < len(frames_prop) else 0
            else:
                frame_val = int(round(arr[i, 0]))
                z_val = float(zs_prop[i]) if isinstance(zs_prop, Sequence) and i < len(zs_prop) else 0.0
                y_val, x_val = float(arr[i, 1]), float(arr[i, 2])
        else:
            frame_val = int(round(arr[i, 0]))
            z_val = float(arr[i, 1])
            y_val, x_val = float(arr[i, 2]), float(arr[i, 3])

        spots.append(
            Spot(
                id=int(ids[i]) if isinstance(ids, Sequence) and i < len(ids) else i,
                frame=frame_val,
                y=y_val,
                x=x_val,
                z=z_val,
                radius=float(radii[i]) if isinstance(radii, Sequence) and i < len(radii) else 1.0,
                intensity=float(intensities[i]) if isinstance(intensities, Sequence) and i < len(intensities) else 0.0,
                quality=float(qualities[i]) if isinstance(qualities, Sequence) and i < len(qualities) else 0.0,
            )
        )
    return spots


def _napari_to_tracks(data: Any, metadata: Mapping[str, Any] | None) -> list[Track]:
    meta = dict(metadata) if metadata is not None else {}
    props = meta.get("properties")
    props_map = dict(props) if isinstance(props, Mapping) else {}

    arr = np.asarray(data, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] not in (4, 5):
        raise ValueError(f"Napari tracks array must have shape (M, 4|5); got {arr.shape}")

    spot_ids = props_map.get("spot_id")
    radii = props_map.get("radius")
    intensities = props_map.get("intensity")
    qualities = props_map.get("quality")

    grouped: dict[int, list[Spot]] = {}
    has_z = arr.shape[1] == 5
    for i in range(arr.shape[0]):
        tid = int(round(arr[i, 0]))
        frame = int(round(arr[i, 1]))
        if has_z:
            z_val, y_val, x_val = float(arr[i, 2]), float(arr[i, 3]), float(arr[i, 4])
        else:
            z_val, y_val, x_val = 0.0, float(arr[i, 2]), float(arr[i, 3])
        sp = Spot(
            id=int(spot_ids[i]) if isinstance(spot_ids, Sequence) and i < len(spot_ids) else i,
            frame=frame,
            y=y_val,
            x=x_val,
            z=z_val,
            radius=float(radii[i]) if isinstance(radii, Sequence) and i < len(radii) else 1.0,
            intensity=float(intensities[i]) if isinstance(intensities, Sequence) and i < len(intensities) else 0.0,
            quality=float(qualities[i]) if isinstance(qualities, Sequence) and i < len(qualities) else 0.0,
        )
        grouped.setdefault(tid, []).append(sp)

    return [_build_track(tid, spots) for tid, spots in grouped.items()]


def annotations_from_napari_layer(
    data: Any,
    metadata: Mapping[str, Any] | None = None,
    *,
    layer_type: str = "image",
    title: str | None = None,
) -> Any:
    """Reconstruct PyFiji objects (`ImagePlus`, `np.ndarray`, `list[Roi]`, `PointRoi`/`list[Spot]`, or `list[Track]`) from a Napari layer."""
    resolved = str(layer_type).lower()
    if resolved not in _VALID_NAPARI_LAYER_TYPES:
        raise ValueError(
            f"Unsupported Napari layer_type {layer_type!r}; "
            f"expected one of {sorted(_VALID_NAPARI_LAYER_TYPES)}"
        )

    if resolved == "image":
        return _napari_to_image(data, metadata, title=title)
    if resolved == "labels":
        arr = np.asarray(data)
        if arr.dtype.kind not in "iu":
            raise ValueError(
                f"Napari labels require finite integer values in an integer dtype, got {arr.dtype}"
            )
        # Keep the existing int32 output only when the entire source dtype fits.
        dtype = np.int32 if np.can_cast(arr.dtype, np.int32, casting="safe") else arr.dtype
        return np.ascontiguousarray(arr, dtype=dtype)
    if resolved == "shapes":
        return _napari_to_shapes(data, metadata)
    if resolved == "points":
        return _napari_to_points(data, metadata, title=title)
    return _napari_to_tracks(data, metadata)
