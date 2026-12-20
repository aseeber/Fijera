"""Display-free illumination shading correction and 2D tile-grid stitching pipeline.

Constructs a synthetic calibrated `2x2` overlapping tile grid sampled from a
textured specimen canvas, applies quadratic vignetting and darkfield bias to
every tile, estimates and removes the shading profile, stitches the corrected
tiles via phase-correlation registration and cosine feather blending, and writes
OME-TIFF, mosaic PNG, flatfield preview PNG, placement CSV, and JSON summary
artifacts headlessly.

CLI usage::

    python examples/workflows/stitching_flatfield_correction.py --out-dir ./out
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
from fijera.ext.deconvolution import estimate_shading
from fijera.ext.reporting import save_png_rgb

_TILE_H = 40
_TILE_W = 48
_OVERLAP = 0.25
_DARKFIELD = 20.0


def _make_synthetic_tiles() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate a shaded `2x2` tile grid `(4, H, W)` plus ground-truth flatfield and clean tiles."""
    step_y = int(round(_TILE_H * (1.0 - _OVERLAP)))
    step_x = int(round(_TILE_W * (1.0 - _OVERLAP)))
    full_h = step_y + _TILE_H
    full_w = step_x + _TILE_W

    yy_f, xx_f = np.mgrid[0:full_h, 0:full_w].astype(np.float64)
    canvas = np.full((full_h, full_w), 500.0, dtype=np.float64)
    # Place varied Gaussian landmarks across the specimen, especially inside overlaps.
    rng = np.random.default_rng(7)
    for _ in range(28):
        cy = float(rng.uniform(4.0, full_h - 4.0))
        cx = float(rng.uniform(4.0, full_w - 4.0))
        sigma = float(rng.uniform(2.2, 4.2))
        amp = float(rng.uniform(350.0, 900.0))
        canvas += amp * np.exp(-((yy_f - cy) ** 2 + (xx_f - cx) ** 2) / (2.0 * sigma**2))

    ty, tx = np.mgrid[0:_TILE_H, 0:_TILE_W].astype(np.float64)
    ny = (ty - (_TILE_H - 1) * 0.5) / ((_TILE_H - 1) * 0.5)
    nx = (tx - (_TILE_W - 1) * 0.5) / ((_TILE_W - 1) * 0.5)
    r2 = ny**2 + nx**2
    flatfield_true = np.clip(1.0 - 0.30 * r2, 0.35, 1.0)
    flatfield_true /= float(np.mean(flatfield_true))

    clean_tiles: list[np.ndarray] = []
    shaded_tiles: list[np.ndarray] = []
    for r in range(2):
        for c in range(2):
            y0 = r * step_y
            x0 = c * step_x
            clean = canvas[y0 : y0 + _TILE_H, x0 : x0 + _TILE_W]
            shaded = np.clip(clean * flatfield_true + _DARKFIELD, 0.0, 65535.0)
            clean_tiles.append(clean)
            shaded_tiles.append(shaded)

    return np.stack(shaded_tiles, axis=0), np.stack(clean_tiles, axis=0), flatfield_true


def _to_u8_gray(arr: np.ndarray) -> np.ndarray:
    """Linearly scale a 2D float array to uint8 grayscale."""
    lo = float(np.min(arr))
    hi = float(np.max(arr))
    scale = 255.0 / (hi - lo) if hi > lo else 1.0
    return np.clip(np.rint((arr - lo) * scale), 0, 255).astype(np.uint8)


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run headless shading correction and `2x2` grid stitching into ``out_dir``."""
    target_dir = (
        pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_stitch_flatfield")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    shaded_stack, _clean_stack, flatfield_true = _make_synthetic_tiles()
    ff_est, df_est = estimate_shading(
        shaded_stack,
        darkfield=_DARKFIELD,
        poly_order=2,
    )
    corrected_stack = np.asarray(
        api.shading_correction(
            shaded_stack,
            flatfield=ff_est,
            darkfield=df_est,
            preserve_mean=True,
        ),
        dtype=np.float64,
    )

    # Compare shading profile recovery against the true illumination surface.
    ff_corr_before = float(np.std(flatfield_true - 1.0))
    ff_residual_after = float(np.std(flatfield_true / np.maximum(ff_est, 1e-6) - 1.0))

    corrected_grid = [
        [corrected_stack[0], corrected_stack[1]],
        [corrected_stack[2], corrected_stack[3]],
    ]
    stitch_res = api.stitch_grid(
        corrected_grid,
        overlap=_OVERLAP,
        compute_overlap=True,
        blend="cosine",
        upsample_factor=4,
    )
    mosaic_arr = np.clip(np.rint(stitch_res.image), 0, 65535).astype(np.uint16)
    mosaic_imp = api.from_numpy(
        mosaic_arr,
        title="stitched_mosaic",
        calibration={
            "pixel_width": 0.5,
            "pixel_height": 0.5,
            "unit": "um",
        },
    )
    ome_tiff_path = api.save_ome_tiff(mosaic_imp, target_dir / "mosaic.ome.tif")
    mosaic_png = save_png_rgb(_to_u8_gray(mosaic_arr), target_dir / "mosaic.png")
    flatfield_png = save_png_rgb(_to_u8_gray(ff_est), target_dir / "flatfield_estimate.png")

    placements_rows: list[dict[str, Any]] = []
    placements_csv = target_dir / "placements.csv"
    with placements_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["row", "col", "y", "x", "confidence"],
            lineterminator="\n",
        )
        writer.writeheader()
        for key in sorted(stitch_res.placements):
            pl = stitch_res.placements[key]
            row_dict = {
                "row": int(pl.row),
                "col": int(pl.col),
                "y": float(pl.y),
                "x": float(pl.x),
                "confidence": float(pl.confidence),
            }
            writer.writerow(row_dict)
            placements_rows.append(row_dict)

    summary: dict[str, Any] = {
        "out_dir": str(target_dir),
        "n_tiles": len(placements_rows),
        "mosaic_shape": list(mosaic_arr.shape),
        "rms_residual": float(stitch_res.rms_residual),
        "shading_std_before": ff_corr_before,
        "shading_std_after": ff_residual_after,
        "placements": placements_rows,
        "ome_tiff_path": str(ome_tiff_path),
        "mosaic_png": str(mosaic_png),
        "flatfield_png": str(flatfield_png),
        "placements_csv": str(placements_csv),
    }
    summary_json = target_dir / "stitching_summary.json"
    summary_json.write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    summary["summary_json"] = str(summary_json)
    return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free shading correction and 2D tile-grid stitching example."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_stitch_flatfield"),
        help="Directory to write mosaic OME-TIFF, PNGs, placements CSV, and JSON summary.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Stitched {result['n_tiles']} tiles into {tuple(result['mosaic_shape'])} "
        f"(RMS={result['rms_residual']:.3f}) -> {result['mosaic_png']}"
    )
