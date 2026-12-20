"""Display-free 2D nuclei/cytoplasm segmentation and 3D object morphology pipeline.

Generates a deterministic 2D 3-channel cell image (DAPI nuclei, cytoplasmic marker,
and translocation signal) with two cells having distinct nuclear-to-cytoplasmic
intensity ratios, plus a synthetic 3D nuclear volume containing two separated
ellipsoidal nuclei. Segments 2D nuclei and cytoplasm, quantifies translocation
ratios, segments and measures 3D objects with physical anisotropy, and writes
CSV tables, an OME-TIFF 3D volume, and a composite RGB PNG headlessly.

CLI usage::

    python examples/workflows/nuclei_cytoplasm_segmentation_3d.py --out-dir ./out
"""
from __future__ import annotations

import argparse
import csv
import math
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


def _make_synthetic_2d_cells() -> np.ndarray:
    """Create a deterministic `(C=3, Y=48, X=48)` uint16 nuclei/cytoplasm/signal image."""
    height, width = 48, 48
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    arr = np.full((3, height, width), 30, dtype=np.uint16)

    # Cell 1 (upper-left): nuclear-enriched signal; Cell 2 (lower-right): cytoplasmic-enriched.
    centers = ((14.0, 14.0), (33.0, 33.0))
    nuc_radii = (4.2, 4.0)
    cell_radii = (8.5, 8.5)
    sig_nuc = (2200.0, 450.0)
    sig_cyto = (400.0, 1900.0)

    for (cy, cx), nr, cr, sn, sc in zip(
        centers, nuc_radii, cell_radii, sig_nuc, sig_cyto, strict=True
    ):
        dist2 = (yy - cy) ** 2 + (xx - cx) ** 2
        nuc_mask = dist2 <= nr**2
        cell_mask = dist2 <= cr**2
        cyto_mask = cell_mask & ~nuc_mask

        # Channel 0: DAPI nuclear stain.
        arr[0, nuc_mask] = 2400
        # Channel 1: Whole-cell cytoplasmic marker.
        arr[1, cell_mask] = 1100
        arr[1, cyto_mask] = 1600
        # Channel 2: Translocation cargo (high N/C in cell 1, low N/C in cell 2).
        arr[2, nuc_mask] = int(round(30.0 + sn))
        arr[2, cyto_mask] = int(round(30.0 + sc))

    return arr


def _make_synthetic_3d_nuclei() -> np.ndarray:
    """Create a deterministic `(Z=10, Y=24, X=24)` uint16 volume with two separated nuclei."""
    nz, ny, nx = 10, 24, 24
    zz, yy, xx = np.mgrid[0:nz, 0:ny, 0:nx].astype(np.float64)
    vol = np.full((nz, ny, nx), 20, dtype=np.uint16)

    spheres = (
        (3.5, 7.5, 7.5, 2.2, 3.0, 3.0, 1800.0),
        (6.0, 16.5, 16.5, 2.4, 3.2, 3.2, 2300.0),
    )
    for cz, cy, cx, rz, ry, rx, amp in spheres:
        r2 = ((zz - cz) / rz) ** 2 + ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2
        profile = np.where(r2 <= 1.0, amp * (1.0 - 0.35 * r2), 0.0)
        vol = np.maximum(vol, np.rint(20.0 + profile).astype(np.uint16))

    return vol


def _write_csv(path: pathlib.Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> pathlib.Path:
    """Write rows to a UTF-8 LF-delimited CSV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return path


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run the headless 2D nuclei/cytoplasm and 3D morphology workflow into ``out_dir``."""
    target_dir = (
        pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_nuc_cyto_3d")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. 2D multi-channel nuclei/cytoplasm segmentation and translocation ratios.
    cells_cyx = _make_synthetic_2d_cells()
    imp_2d = api.from_numpy(
        cells_cyx,
        title="cells_2d",
        axes="CYX",
        calibration={
            "pixel_width": 0.325,
            "pixel_height": 0.325,
            "unit": "um",
        },
        channel_names=["DAPI", "Cyto", "Signal"],
        channel_colors=["#0080FF", "#00FF00", "#FF8000"],
    )
    nuc_labels = api.segment_nuclei(
        cells_cyx[0],
        min_distance=8,
        sigma=1.0,
        min_area=12,
    )
    _cell_labels, cyto_labels = api.segment_cytoplasm(
        nuc_labels,
        cyto_image=cells_cyx[1],
        max_radius=8.0,
        method="voronoi",
    )
    ratio_rows = api.measure_nuc_cyto_ratio(
        cells_cyx[2],
        nuc_labels,
        cyto_labels,
        background=30.0,
    )
    nuc_cyto_csv = _write_csv(
        target_dir / "nuc_cyto_ratios.csv",
        ratio_rows,
        [
            "label",
            "nuc_area",
            "cyto_area",
            "nuc_mean",
            "cyto_mean",
            "nuc_cyto_ratio",
            "nuc_intden",
            "cyto_intden",
        ],
    )

    composite_rgb = api.render_composite_rgb(
        imp_2d,
        colors=["#0080FF", "#00FF00", "#FF8000"],
        display_ranges=[(30.0, 2500.0), (30.0, 1700.0), (30.0, 2300.0)],
    )
    composite_png = save_png_rgb(composite_rgb, target_dir / "nuc_cyto_composite.png")

    # 2. 3D nuclear segmentation and anisotropic morphology descriptors.
    spacing_zyx = (0.5, 0.325, 0.325)
    vol_3d = _make_synthetic_3d_nuclei()
    imp_3d = api.from_numpy(
        vol_3d,
        title="nuclei_3d",
        axes="ZYX",
        calibration={
            "pixel_depth": spacing_zyx[0],
            "pixel_height": spacing_zyx[1],
            "pixel_width": spacing_zyx[2],
            "unit": "um",
        },
    )
    mask_3d = vol_3d > 600
    labels_3d, obj_rows = api.analyze_objects_3d(
        mask_3d,
        intensity=vol_3d,
        watershed=False,
        connectivity=26,
        spacing=spacing_zyx,
        unit="um",
    )
    morph_items = api.analyze_morphology_3d(
        labels_3d,
        intensity=vol_3d,
        voxel_size=spacing_zyx,
    )
    morph_rows: list[dict[str, Any]] = []
    for item in morph_items:
        morph_rows.append(
            {
                "label": int(item.label),
                "voxel_count": int(item.voxel_count),
                "volume": float(item.volume),
                "surface_area": float(item.surface_area),
                "sphericity": float(item.sphericity),
                "equivalent_diameter": float(item.equivalent_diameter),
                "compactness": float(item.compactness),
                "mean_intensity": (
                    float(item.mean_intensity)
                    if item.mean_intensity is not None and math.isfinite(item.mean_intensity)
                    else ""
                ),
                "integrated_density": (
                    float(item.integrated_density)
                    if item.integrated_density is not None
                    and math.isfinite(item.integrated_density)
                    else ""
                ),
            }
        )
    morphology_3d_csv = _write_csv(
        target_dir / "objects_3d.csv",
        morph_rows,
        [
            "label",
            "voxel_count",
            "volume",
            "surface_area",
            "sphericity",
            "equivalent_diameter",
            "compactness",
            "mean_intensity",
            "integrated_density",
        ],
    )
    ome_tiff_path = api.save_ome_tiff(imp_3d, target_dir / "nuclei_3d.ome.tif")

    return {
        "out_dir": str(target_dir),
        "n_nuclei_2d": int(np.max(nuc_labels)),
        "nuc_cyto_rows": ratio_rows,
        "nuc_cyto_csv": str(nuc_cyto_csv),
        "composite_png": str(composite_png),
        "n_objects_3d": len(obj_rows),
        "morphology_3d_summary": morph_rows,
        "morphology_3d_csv": str(morphology_3d_csv),
        "ome_tiff_path": str(ome_tiff_path),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free 2D nuclei/cytoplasm segmentation and 3D morphology example."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_nuc_cyto_3d"),
        help="Directory to write CSV tables, OME-TIFF volume, and composite PNG outputs.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Segmented {result['n_nuclei_2d']} 2D nuclei and "
        f"{result['n_objects_3d']} 3D objects -> {result['out_dir']}"
    )
