"""Display-free batch folder processing and multi-channel ROI quantification.

Generates a 3-image folder of calibrated synthetic fields of view, executes
``fijera.api.batch_process`` headlessly with aggregated CSV results, and runs
``fijera.api.measure_rois`` across all fields into a combined CSV report.

CLI usage::

    python examples/workflows/batch_folder_roi_quantification.py --out-dir ./out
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


def _generate_fov_folder(in_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write 3 calibrated synthetic 2D uint16 OME-TIFF fields of view to ``in_dir``."""
    in_dir.mkdir(parents=True, exist_ok=True)
    height, width = 16, 16
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    paths: list[pathlib.Path] = []

    for idx in range(3):
        plane = np.full((height, width), 30, dtype=np.uint16)
        cx1, cy1 = 5 + idx, 5
        cx2, cy2 = 11, 11 - idx
        mask1 = (yy - cy1) ** 2 + (xx - cx1) ** 2 <= 2.2**2
        mask2 = (yy - cy2) ** 2 + (xx - cx2) ** 2 <= 2.0**2
        plane[mask1] = 1200 + idx * 250
        plane[mask2] = 900 + idx * 150

        imp = api.from_numpy(
            plane,
            title=f"fov_{idx:02d}",
            calibration={
                "pixel_width": 0.5,
                "pixel_height": 0.5,
                "unit": "um",
            },
        )
        out_path = api.save_ome_tiff(imp, in_dir / f"fov_{idx:02d}.ome.tif")
        paths.append(out_path)

    return paths


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run the 3-image headless batch + ROI quantification workflow into ``out_dir``."""
    target_dir = pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_batch_roi")
    target_dir.mkdir(parents=True, exist_ok=True)

    in_dir = target_dir / "inputs"
    batch_out_dir = target_dir / "processed"
    fov_paths = _generate_fov_folder(in_dir)

    batch_results_csv = target_dir / "batch_results.csv"
    batch_summary = api.batch_process(
        in_dir,
        pattern="*.ome.tif",
        eval_code='run("Measure");\n',
        out_dir=batch_out_dir,
        collect_results=True,
        results_csv_path=batch_results_csv,
    )

    first_imp = api.open_image(fov_paths[0])
    arr = api.to_numpy(first_imp)
    labels = np.zeros(arr.shape, dtype=np.int32)
    labels[arr > 600] = 1
    rois = api.labels_to_rois(labels)
    roi_csv = target_dir / "roi_quantification.csv"
    roi_rows = api.measure_rois(first_imp, rois, csv_path=roi_csv)

    return {
        "out_dir": str(target_dir),
        "input_files": [str(p) for p in fov_paths],
        "batch_summary": batch_summary,
        "batch_results_csv": str(batch_results_csv),
        "roi_rows": roi_rows,
        "roi_csv": str(roi_csv),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free batch folder ROI quantification example."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_batch_roi"),
        help="Directory to write synthetic inputs, batch outputs, and CSV reports.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Processed {result['batch_summary']['succeeded']}/"
        f"{result['batch_summary']['total']} FOVs -> {result['roi_csv']}"
    )
