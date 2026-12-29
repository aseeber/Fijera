"""NOT A TRANSCRIPTION — cleanroom Layer-B offline synthetic bioimaging sample datasets.

Provides deterministic, zero-network, purely synthetic bioimaging datasets alongside
programmatic ground truth for testing, tutorials, and reproducible benchmarking without
requiring internet access or external specimen files.

Datasets exposed via `list_samples()`, `load_sample(name)`, and `sample_ground_truth(name)`:
  * `"blobs"`: 256x256 8-bit synthetic elliptical blobs with dark/bright separation.
  * `"nuclei"`: 256x256 16-bit synthetic nuclei with known object count.
  * `"cells_2ch"`: 2-channel composite/hyperstack `(1, 1, 2, 128, 128)` 16-bit (`DAPI` + `GFP`).
  * `"zstack_beads"`: Z-stack `(1, 9, 1, 96, 96)` 16-bit synthetic PSF beads peaking at Z=5.
  * `"timelapse_spots"`: T-series `(8, 1, 1, 96, 96)` 8-bit migrating & blinking spots.
"""
from __future__ import annotations

import copy
import math
from typing import Any

import numpy as np

from pyfiji.ij1 import composite_image
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

__all__ = [
    "list_samples",
    "load_sample",
    "sample_ground_truth",
]

_CANONICAL_SAMPLES: tuple[str, ...] = (
    "blobs",
    "nuclei",
    "cells_2ch",
    "zstack_beads",
    "timelapse_spots",
)

_SAMPLE_ALIASES: dict[str, str] = {
    "blobs": "blobs",
    "blobs_25k": "blobs",
    "blobs25k": "blobs",
    "nuclei": "nuclei",
    "nuclei_16bit": "nuclei",
    "cells_2ch": "cells_2ch",
    "cells": "cells_2ch",
    "cells2ch": "cells_2ch",
    "2ch": "cells_2ch",
    "composite_cells": "cells_2ch",
    "zstack_beads": "zstack_beads",
    "z_stack_beads": "zstack_beads",
    "zstack": "zstack_beads",
    "beads": "zstack_beads",
    "psf_beads": "zstack_beads",
    "timelapse_spots": "timelapse_spots",
    "time_lapse_spots": "timelapse_spots",
    "timelapse": "timelapse_spots",
    "tseries_spots": "timelapse_spots",
    "spots": "timelapse_spots",
}


def list_samples() -> tuple[str, ...]:
    """Return the canonical names of all built-in offline sample datasets."""
    return _CANONICAL_SAMPLES


def _resolve_sample_name(name: str) -> str:
    """Resolve a case-insensitive or alias sample name to its canonical identifier."""
    raw_name: Any = name
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError(
            f"Sample name must be a non-empty string. "
            f"Available samples from list_samples(): {list_samples()}"
        )
    cleaned = raw_name.strip().lower()
    for suffix in (".ome.tiff", ".ome.tif", ".tiff", ".tif"):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
            break
    cleaned = cleaned.replace("(", "").replace(")", "")
    cleaned = "_".join(cleaned.replace("-", " ").replace("_", " ").split())
    canonical = _SAMPLE_ALIASES.get(cleaned)
    if canonical is None:
        raise ValueError(
            f"Unknown sample dataset {name!r}. "
            f"Available samples from list_samples(): {list_samples()}"
        )
    return canonical


def _make_calibration(
    *,
    bit_depth: int,
    pixel_width: float = 1.0,
    pixel_height: float = 1.0,
    pixel_depth: float = 1.0,
    frame_interval: float = 0.0,
    unit: str = "µm",
    time_unit: str = "sec",
) -> Calibration:
    cal = Calibration(bit_depth=bit_depth)
    cal.pixel_width = float(pixel_width)
    cal.pixel_height = float(pixel_height)
    cal.pixel_depth = float(pixel_depth)
    cal.frame_interval = float(frame_interval)
    cal.set_unit(unit)
    cal.set_time_unit(time_unit)
    return cal


def _calibration_dict(cal: Calibration) -> dict[str, Any]:
    return {
        "pixel_width": float(cal.pixel_width),
        "pixel_height": float(cal.pixel_height),
        "pixel_depth": float(cal.pixel_depth),
        "frame_interval": float(cal.frame_interval),
        "unit": str(cal.unit),
        "time_unit": str(cal.time_unit),
    }


def _color_lut(rgb_max: tuple[int, int, int]) -> Lut:
    ramp = np.arange(256, dtype=np.float64) / 255.0
    palette = np.column_stack(
        [
            np.rint(ramp * rgb_max[0]).astype(np.uint8),
            np.rint(ramp * rgb_max[1]).astype(np.uint8),
            np.rint(ramp * rgb_max[2]).astype(np.uint8),
        ]
    )
    return Lut(palette)


def _generate_blobs() -> tuple[ImagePlus, dict[str, Any]]:
    rng = np.random.default_rng(202601)
    h, w = 256, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = np.full((h, w), 14.0, dtype=np.float64)

    # 5x4 jittered grid -> 20 well-separated elliptical blobs.
    xs_grid = np.linspace(30.0, 226.0, 5)
    ys_grid = np.linspace(32.0, 224.0, 4)
    centroids: list[tuple[float, float]] = []
    for gy in ys_grid:
        for gx in xs_grid:
            cx = float(gx + rng.uniform(-5.0, 5.0))
            cy = float(gy + rng.uniform(-5.0, 5.0))
            rx = float(rng.uniform(4.4, 6.8))
            ry = float(rng.uniform(3.2, 5.2))
            theta = float(rng.uniform(0.0, math.pi))
            amp = float(rng.uniform(190.0, 228.0))

            dx = xx - cx
            dy = yy - cy
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            xr = dx * cos_t + dy * sin_t
            yr = -dx * sin_t + dy * cos_t
            ellipse_r2 = (xr / rx) ** 2 + (yr / ry) ** 2
            img += amp * np.exp(-0.5 * ellipse_r2)
            centroids.append((round(cy, 3), round(cx, 3)))

    img += rng.normal(0.0, 1.5, size=(h, w))
    u8 = np.clip(np.rint(img), 0, 255).astype(np.uint8)

    cal = _make_calibration(
        bit_depth=8,
        pixel_width=0.5,
        pixel_height=0.5,
        unit="µm",
    )
    imp = ImagePlus("blobs.tif", ArrayPlanes(u8), image_type=GRAY8, calibration=cal)
    imp.set_display_range(0.0, 255.0)

    truth = {
        "name": "blobs",
        "title": "blobs.tif",
        "shape": (256, 256),
        "bit_depth": 8,
        "dtype": "uint8",
        "axes": "YX",
        "expected_count": len(centroids),
        "dark_background": True,
        "background_level": 14.0,
        "foreground_peak_min": 190.0,
        "calibration": _calibration_dict(cal),
        "centroids": centroids,
    }
    return imp, truth


def _generate_nuclei() -> tuple[ImagePlus, dict[str, Any]]:
    rng = np.random.default_rng(202602)
    h, w = 256, 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = np.full((h, w), 850.0, dtype=np.float64)

    # 4x4 jittered grid -> 16 distinct 16-bit synthetic nuclei with soft chromatin texture.
    xs_grid = np.linspace(36.0, 220.0, 4)
    ys_grid = np.linspace(36.0, 220.0, 4)
    centroids: list[tuple[float, float]] = []
    for gy in ys_grid:
        for gx in xs_grid:
            cx = float(gx + rng.uniform(-7.0, 7.0))
            cy = float(gy + rng.uniform(-7.0, 7.0))
            rx = float(rng.uniform(9.5, 13.5))
            ry = float(rng.uniform(8.0, 11.5))
            theta = float(rng.uniform(0.0, math.pi))
            amp = float(rng.uniform(18000.0, 26000.0))

            dx = xx - cx
            dy = yy - cy
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            xr = dx * cos_t + dy * sin_t
            yr = -dx * sin_t + dy * cos_t
            norm_r2 = (xr / rx) ** 2 + (yr / ry) ** 2
            # Smooth super-Gaussian nuclear body + subtle chromatin modulation
            body = np.exp(-0.5 * (norm_r2 ** 2.2))
            texture = 1.0 + 0.12 * np.cos(0.45 * xr) * np.sin(0.45 * yr)
            img += amp * body * texture
            centroids.append((round(cy, 3), round(cx, 3)))

    img += rng.normal(0.0, 35.0, size=(h, w))
    u16 = np.clip(np.rint(img), 0, 65535).astype(np.uint16)

    cal = _make_calibration(
        bit_depth=16,
        pixel_width=0.325,
        pixel_height=0.325,
        unit="µm",
    )
    imp = ImagePlus("nuclei.tif", ArrayPlanes(u16), image_type=GRAY16, calibration=cal)
    imp.reset_display_range()

    truth = {
        "name": "nuclei",
        "title": "nuclei.tif",
        "shape": (256, 256),
        "bit_depth": 16,
        "dtype": "uint16",
        "axes": "YX",
        "expected_count": len(centroids),
        "distinct_nuclei": len(centroids),
        "calibration": _calibration_dict(cal),
        "centroids": centroids,
    }
    return imp, truth


def _generate_cells_2ch() -> tuple[ImagePlus, dict[str, Any]]:
    rng = np.random.default_rng(202603)
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    dapi = np.full((h, w), 600.0, dtype=np.float64)
    gfp = np.full((h, w), 500.0, dtype=np.float64)

    # 3x3 grid -> 9 DAPI nuclei; first 6 are GFP-positive (colocalized), last 3 GFP-negative.
    xs_grid = np.linspace(24.0, 104.0, 3)
    ys_grid = np.linspace(24.0, 104.0, 3)
    centers: list[tuple[float, float]] = []
    for gy in ys_grid:
        for gx in xs_grid:
            cx = float(gx + rng.uniform(-3.0, 3.0))
            cy = float(gy + rng.uniform(-3.0, 3.0))
            centers.append((cy, cx))

    gfp_positive_indices = (0, 1, 2, 4, 5, 7)
    for idx, (cy, cx) in enumerate(centers):
        r2 = (xx - cx) ** 2 + (yy - cy) ** 2
        dapi += rng.uniform(20000.0, 26000.0) * np.exp(-0.5 * r2 / (4.8 ** 2))
        if idx in gfp_positive_indices:
            gfp += rng.uniform(16000.0, 22000.0) * np.exp(-0.5 * r2 / (6.0 ** 2))

    dapi += rng.normal(0.0, 25.0, size=(h, w))
    gfp += rng.normal(0.0, 25.0, size=(h, w))

    cube = np.stack(
        [
            np.clip(np.rint(dapi), 0, 65535).astype(np.uint16),
            np.clip(np.rint(gfp), 0, 65535).astype(np.uint16),
        ],
        axis=0,
    )[None, None, ...]  # (T=1, Z=1, C=2, H=128, W=128)

    cal = _make_calibration(
        bit_depth=16,
        pixel_width=0.25,
        pixel_height=0.25,
        unit="µm",
    )
    imp = ImagePlus(
        "cells_2ch.ome.tif",
        ArrayPlanes(cube),
        image_type=GRAY16,
        calibration=cal,
    )
    imp = composite_image.wrap(imp, mode=composite_image.COMPOSITE, channels=2)
    composite_image.set_channel_lut(imp, _color_lut((0, 160, 255)), 1)
    composite_image.set_channel_lut(imp, _color_lut((0, 255, 0)), 2)
    imp.set_prop("OME.ChannelNames", "DAPI\nGFP")
    imp.reset_display_range()

    truth = {
        "name": "cells_2ch",
        "title": "cells_2ch.ome.tif",
        "shape": (1, 1, 2, 128, 128),
        "bit_depth": 16,
        "dtype": "uint16",
        "axes": "CYX",
        "channels": 2,
        "channel_names": ["DAPI", "GFP"],
        "expected_count": len(centers),
        "expected_channel_counts": {
            "DAPI": len(centers),
            "GFP": len(gfp_positive_indices),
        },
        "expected_coloc": len(gfp_positive_indices),
        "expected_coloc_fraction": len(gfp_positive_indices) / float(len(centers)),
        "calibration": _calibration_dict(cal),
    }
    return imp, truth


def _generate_zstack_beads() -> tuple[ImagePlus, dict[str, Any]]:
    rng = np.random.default_rng(202604)
    n_z, h, w = 9, 96, 96
    peak_z_idx = 4  # 0-based index -> 1-based slice 5
    zz, yy, xx = np.mgrid[0:n_z, 0:h, 0:w].astype(np.float64)
    vol = np.full((n_z, h, w), 400.0, dtype=np.float64)

    # 4x2 jittered grid -> 8 sub-resolution fluorescent beads peaking at slice 5.
    xs_grid = np.linspace(16.0, 80.0, 4)
    ys_grid = np.linspace(28.0, 68.0, 2)
    beads: list[tuple[float, float]] = []
    for gy in ys_grid:
        for gx in xs_grid:
            cx = float(gx + rng.uniform(-2.5, 2.5))
            cy = float(gy + rng.uniform(-2.5, 2.5))
            amp = float(rng.uniform(22000.0, 28000.0))
            r2_xy = (xx - cx) ** 2 + (yy - cy) ** 2
            r2_z = (zz - float(peak_z_idx)) ** 2
            vol += amp * np.exp(-0.5 * (r2_xy / (1.9 ** 2) + r2_z / (1.35 ** 2)))
            beads.append((round(cy, 3), round(cx, 3)))

    vol += rng.normal(0.0, 15.0, size=(n_z, h, w))
    cube = np.clip(np.rint(vol), 0, 65535).astype(np.uint16)[None, :, None, :, :]  # (1, 9, 1, 96, 96)

    cal = _make_calibration(
        bit_depth=16,
        pixel_width=0.1,
        pixel_height=0.1,
        pixel_depth=0.25,
        unit="µm",
    )
    imp = ImagePlus(
        "zstack_beads.tif",
        ArrayPlanes(cube),
        image_type=GRAY16,
        calibration=cal,
    )
    imp.reset_display_range()

    truth = {
        "name": "zstack_beads",
        "title": "zstack_beads.tif",
        "shape": (1, 9, 1, 96, 96),
        "bit_depth": 16,
        "dtype": "uint16",
        "axes": "ZYX",
        "slices": n_z,
        "peak_slice": peak_z_idx + 1,
        "peak_slice_index": peak_z_idx,
        "expected_count": len(beads),
        "calibration": _calibration_dict(cal),
        "bead_centers": beads,
    }
    return imp, truth


def _generate_timelapse_spots() -> tuple[ImagePlus, dict[str, Any]]:
    rng = np.random.default_rng(202605)
    n_t, h, w = 8, 96, 96
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    frames = np.full((n_t, h, w), 12.0, dtype=np.float64)

    # 5 persistently migrating spots + 1 blinking spot (absent in frames 2 and 5).
    persistent_tracks = [
        (20.0, 20.0, 1.4, 0.8),
        (22.0, 74.0, 1.2, -0.7),
        (48.0, 46.0, 0.9, 1.1),
        (74.0, 22.0, -1.1, 0.9),
        (72.0, 72.0, -1.2, -0.8),
    ]
    blinker = (46.0, 76.0, -0.8, -0.5)
    blinker_off_frames = {2, 5}

    expected_count_per_frame: list[int] = []
    for t in range(n_t):
        count = 0
        for y0, x0, vy, vx in persistent_tracks:
            cy = y0 + t * vy
            cx = x0 + t * vx
            r2 = (xx - cx) ** 2 + (yy - cy) ** 2
            frames[t] += 225.0 * np.exp(-0.5 * r2 / (2.1 ** 2))
            count += 1
        if t not in blinker_off_frames:
            cy = blinker[0] + t * blinker[2]
            cx = blinker[1] + t * blinker[3]
            r2 = (xx - cx) ** 2 + (yy - cy) ** 2
            frames[t] += 215.0 * np.exp(-0.5 * r2 / (2.1 ** 2))
            count += 1
        expected_count_per_frame.append(count)

    frames += rng.normal(0.0, 1.5, size=(n_t, h, w))
    cube = np.clip(np.rint(frames), 0, 255).astype(np.uint8)[:, None, None, :, :]  # (8, 1, 1, 96, 96)

    cal = _make_calibration(
        bit_depth=8,
        pixel_width=0.2,
        pixel_height=0.2,
        frame_interval=2.0,
        unit="µm",
        time_unit="s",
    )
    imp = ImagePlus(
        "timelapse_spots.tif",
        ArrayPlanes(cube),
        image_type=GRAY8,
        calibration=cal,
    )
    imp.set_display_range(0.0, 255.0)

    truth = {
        "name": "timelapse_spots",
        "title": "timelapse_spots.tif",
        "shape": (8, 1, 1, 96, 96),
        "bit_depth": 8,
        "dtype": "uint8",
        "axes": "TYX",
        "frames": n_t,
        "frame_interval": 2.0,
        "time_unit": "s",
        "expected_count_per_frame": expected_count_per_frame,
        "blinking_off_frames": sorted(blinker_off_frames),
        "calibration": _calibration_dict(cal),
    }
    return imp, truth


_GENERATORS = {
    "blobs": _generate_blobs,
    "nuclei": _generate_nuclei,
    "cells_2ch": _generate_cells_2ch,
    "zstack_beads": _generate_zstack_beads,
    "timelapse_spots": _generate_timelapse_spots,
}


def load_sample(name: str) -> ImagePlus:
    """Return a fresh deterministic `ImagePlus` for the named offline sample dataset."""
    canonical = _resolve_sample_name(name)
    imp, _ = _GENERATORS[canonical]()
    return imp


def sample_ground_truth(name: str) -> dict[str, Any]:
    """Return programmatic ground-truth metadata for the named offline sample dataset."""
    canonical = _resolve_sample_name(name)
    _, truth = _GENERATORS[canonical]()
    return copy.deepcopy(truth)
