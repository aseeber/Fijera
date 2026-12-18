"""Display-free multi-channel OME-Zarr / OME-TIFF figure pipeline using ``fijera.api``.

Demonstrates creating a calibrated 5D ``TCZYX`` fluorescence hyperstack,
configuring per-channel LUT display colors and ranges, round-tripping OME-Zarr
v0.5 (``zarr_format=3``) and OME-TIFF with metadata inspection, Z-projecting,
quantifying ROIs, sampling calibrated line profiles, and exporting a channel
montage with a scale bar to PNG headlessly.

CLI usage::

    python examples/workflows/multichannel_ome_figure_pipeline.py --out-dir ./out
"""
from __future__ import annotations

import argparse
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


def _make_synthetic_tczyx_stack() -> np.ndarray:
    """Create a deterministic `(T=2, C=3, Z=2, Y=16, X=16)` uint16 fluorescence volume."""
    n_t, n_c, n_z, height, width = 2, 3, 2, 16, 16
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    arr = np.full((n_t, n_c, n_z, height, width), 40, dtype=np.uint16)

    for t in range(n_t):
        shift = t * 1.0
        for z in range(n_z):
            z_att = 1.0 - 0.15 * z
            # Channel 0 (DAPI): two bright nuclei
            n1 = np.exp(-((yy - (5.0 + shift)) ** 2 + (xx - 5.0) ** 2) / (2.0 * 1.8**2))
            n2 = np.exp(-((yy - 11.0) ** 2 + (xx - (11.0 - shift)) ** 2) / (2.0 * 1.8**2))
            arr[t, 0, z] += np.rint(2400.0 * z_att * (n1 + 0.85 * n2)).astype(np.uint16)

            # Channel 1 (GFP): cytoplasmic / membrane signal around nuclei
            g1 = np.exp(-((yy - (5.0 + shift)) ** 2 + (xx - 5.0) ** 2) / (2.0 * 2.5**2))
            g2 = np.exp(-((yy - 11.0) ** 2 + (xx - (11.0 - shift)) ** 2) / (2.0 * 2.5**2))
            arr[t, 1, z] += np.rint(1800.0 * z_att * (g1 + g2)).astype(np.uint16)

            # Channel 2 (Cy5): puncta overlapping nucleus 1
            p1 = np.exp(-((yy - (5.0 + shift)) ** 2 + (xx - 5.0) ** 2) / (2.0 * 1.0**2))
            arr[t, 2, z] += np.rint(3000.0 * z_att * p1).astype(np.uint16)

    return arr


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run the headless 5D multi-channel OME figure pipeline into ``out_dir``."""
    target_dir = pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_multichannel_ome")
    target_dir.mkdir(parents=True, exist_ok=True)

    arr = _make_synthetic_tczyx_stack()
    imp = api.from_numpy(
        arr,
        title="cells_5d",
        axes="TCZYX",
        calibration={
            "pixel_width": 0.325,
            "pixel_height": 0.325,
            "pixel_depth": 1.0,
            "frame_interval": 5.0,
            "unit": "um",
            "time_unit": "s",
        },
        channel_names=["DAPI", "GFP", "Cy5"],
        channel_colors=["#0080FF", "#00FF00", "#FF00FF"],
    )
    api.set_channel_display(imp, 0, color="#00FFFF", display_range=(40.0, 2500.0), name="DAPI")
    api.set_channel_display(imp, 1, color="#00FF00", display_range=(40.0, 1900.0), name="GFP")
    api.set_channel_display(imp, 2, color="#FF00FF", display_range=(40.0, 3100.0), name="Cy5")

    zarr_path = api.save_ome_zarr(
        imp,
        target_dir / "cells.ome.zarr",
        pyramid_levels=2,
        zarr_format=3,
    )
    zarr_meta = api.inspect_metadata(zarr_path)
    zarr_l0 = api.open_image(zarr_path, level=0)
    zarr_l1 = api.open_image(zarr_path, level=1)

    ome_tiff_path = api.save_ome_tiff(
        zarr_l0,
        target_dir / "cells.ome.tif",
        channel_names=["DAPI", "GFP", "Cy5"],
    )
    tiff_meta = api.inspect_metadata(ome_tiff_path)
    reopened_tiff = api.open_image(ome_tiff_path)

    t0_imp = api.slice_hyperstack(reopened_tiff, t=0)
    projected = api.project_hyperstack(t0_imp, axis="z", method="max")

    # Segment nuclei from channel 0 (DAPI) into label map & ROIs for multi-channel measurement.
    dapi_plane = api.to_numpy(projected, axes="CYX")[0]
    labels = np.zeros_like(dapi_plane, dtype=np.int32)
    labels[3:7, 3:7] = 1
    labels[9:13, 9:13] = 2
    rois = api.labels_to_rois(labels)
    roi_csv = target_dir / "roi_measurements.csv"
    roi_rows = api.measure_rois(projected, rois, csv_path=roi_csv)

    profile = api.line_profile(
        projected,
        [(4.0, 2.0), (12.0, 14.0)],
        line_width=3,
        coord_order="yx",
    )

    montage_rgb = api.build_channel_montage(
        projected,
        include_merge=True,
        layout="row",
        gap_px=2,
        scale_bar_length=2.0,
        scale_bar_margin_px=2,
    )
    montage_png = save_png_rgb(montage_rgb, target_dir / "channel_montage.png")

    return {
        "out_dir": str(target_dir),
        "zarr_path": str(zarr_path),
        "zarr_meta": zarr_meta,
        "zarr_l0_shape": tuple(zarr_l0.planes.shape),
        "zarr_l1_shape": tuple(zarr_l1.planes.shape),
        "ome_tiff_path": str(ome_tiff_path),
        "tiff_meta": tiff_meta,
        "projected_shape": tuple(projected.planes.shape),
        "roi_rows": roi_rows,
        "roi_csv": str(roi_csv),
        "profile": profile,
        "montage_shape": montage_rgb.shape,
        "montage_png": str(montage_png),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free multi-channel OME-Zarr / OME-TIFF figure pipeline."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_multichannel_ome"),
        help="Directory to write OME-Zarr, OME-TIFF, CSV, and montage PNG outputs.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(f"Wrote montage {result['montage_png']} ({result['montage_shape']})")
