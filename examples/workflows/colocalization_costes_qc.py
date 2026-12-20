"""Display-free two-channel colocalization with Costes thresholds and HTML QC report.

Generates a deterministic 2-channel 2D fluorescence pair with strongly
colocalized puncta inside a cellular foreground mask, runs Pearson, Manders,
Li's ICQ, Costes automatic thresholding, and PSF-block-shuffling Costes
significance testing, builds a 2D cytofluorogram image, and exports CSV, JSON,
composite PNG, and a self-contained HTML QC report (with BIDS sidecar) headlessly.

CLI usage::

    python examples/workflows/colocalization_costes_qc.py --out-dir ./out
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
from fijera.ext.colocalization import coloc_to_results_table, cytofluorogram
from fijera.ext.reporting import save_png_rgb


def _make_synthetic_coloc_pair() -> tuple[np.ndarray, np.ndarray]:
    """Create a deterministic `(C=2, Y=32, X=32)` uint16 pair and boolean cell mask."""
    height, width = 32, 32
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    rng = np.random.default_rng(42)

    fg_mask = ((yy - 16.0) ** 2 + (xx - 16.0) ** 2) <= 13.0**2
    ch1 = np.full((height, width), 40.0, dtype=np.float64)
    ch2 = np.full((height, width), 40.0, dtype=np.float64)

    puncta = (
        (10.0, 10.0, 2200.0, 1900.0),
        (16.0, 18.0, 2600.0, 2400.0),
        (22.0, 13.0, 1800.0, 1750.0),
        (13.0, 22.0, 1500.0, 1600.0),
    )
    for py, px, amp1, amp2 in puncta:
        spot = np.exp(-((yy - py) ** 2 + (xx - px) ** 2) / (2.0 * 1.9**2))
        ch1 += amp1 * spot
        ch2 += amp2 * spot

    # Mild deterministic camera read noise.
    ch1 += rng.normal(0.0, 18.0, size=(height, width))
    ch2 += rng.normal(0.0, 18.0, size=(height, width))
    pair = np.stack(
        [
            np.clip(np.rint(ch1), 0, 65535).astype(np.uint16),
            np.clip(np.rint(ch2), 0, 65535).astype(np.uint16),
        ],
        axis=0,
    )
    return pair, fg_mask


def _render_cytofluorogram_rgb(hist2d: np.ndarray) -> np.ndarray:
    """Map a 2D cytofluorogram histogram to a log-scaled `(H, W, 3)` uint8 heatmap."""
    log_h = np.log1p(hist2d.astype(np.float64))
    max_v = float(np.max(log_h))
    norm = log_h / max_v if max_v > 0.0 else log_h
    # Flip vertically so low ch2 intensities appear at the bottom.
    norm = np.flipud(norm.T)
    u8 = np.clip(np.rint(norm * 255.0), 0, 255).astype(np.uint8)
    r = u8
    g = np.clip(np.rint(np.sqrt(norm) * 200.0), 0, 255).astype(np.uint8)
    b = np.clip(np.rint((1.0 - norm) * np.where(u8 > 0, 140.0, 0.0)), 0, 255).astype(np.uint8)
    return np.stack((r, g, b), axis=-1)


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run the headless colocalization + Costes significance + QC report workflow."""
    target_dir = (
        pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_coloc_costes")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    pair, fg_mask = _make_synthetic_coloc_pair()
    imp = api.from_numpy(
        pair,
        title="coloc_pair",
        axes="CYX",
        calibration={
            "pixel_width": 0.1,
            "pixel_height": 0.1,
            "unit": "um",
        },
        channel_names=["GFP", "mCherry"],
        channel_colors=["#00FF00", "#FF00FF"],
    )
    ch1, ch2 = pair[0], pair[1]

    coloc_res = api.colocalize(
        ch1,
        ch2,
        mask=fg_mask,
        costes_randomizations=30,
        psf_radius=2,
        seed=42,
    )
    rt = coloc_to_results_table(coloc_res, label="cell_roi")
    rows = api.results_to_dicts(rt)
    coloc_csv = target_dir / "coloc_metrics.csv"
    if rows:
        fieldnames = list(rows[0].keys())
        with coloc_csv.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    hist2d, _e1, _e2 = cytofluorogram(ch1, ch2, bins=32, mask=fg_mask)
    cyto_rgb = _render_cytofluorogram_rgb(hist2d)
    cytofluorogram_png = save_png_rgb(cyto_rgb, target_dir / "cytofluorogram.png")

    merge_rgb = api.render_composite_rgb(imp, colors=["#00FF00", "#FF00FF"])
    composite_png = save_png_rgb(merge_rgb, target_dir / "coloc_composite.png")

    qc_html = api.export_qc_report(
        [("GFP", ch1), ("mCherry", ch2), ("Merge", merge_rgb)],
        target_dir / "coloc_qc_report.html",
        title="Colocalization Costes QC",
        include_bids_json=True,
        metadata={
            "pearson_r": float(coloc_res.pearson_r),
            "costes_p_value": (
                None
                if coloc_res.costes_p_value is None
                else float(coloc_res.costes_p_value)
            ),
        },
    )

    summary: dict[str, Any] = {
        "out_dir": str(target_dir),
        "pearson_r": float(coloc_res.pearson_r),
        "pearson_above_threshold": float(coloc_res.pearson_above_threshold),
        "manders_tM1": float(coloc_res.manders_tM1),
        "manders_tM2": float(coloc_res.manders_tM2),
        "li_icq": float(coloc_res.li_icq),
        "costes_threshold_ch1": float(coloc_res.costes_threshold_ch1),
        "costes_threshold_ch2": float(coloc_res.costes_threshold_ch2),
        "costes_p_value": (
            None
            if coloc_res.costes_p_value is None
            else float(coloc_res.costes_p_value)
        ),
        "coloc_csv": str(coloc_csv),
        "composite_png": str(composite_png),
        "cytofluorogram_png": str(cytofluorogram_png),
        "qc_html": str(qc_html),
    }
    summary_json = target_dir / "coloc_summary.json"
    summary_json.write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    summary["summary_json"] = str(summary_json)
    return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free colocalization analysis with Costes thresholds and QC report."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_coloc_costes"),
        help="Directory to write CSV, JSON, PNG, and HTML QC report outputs.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Pearson r={result['pearson_r']:.3f}, Costes p={result['costes_p_value']} "
        f"-> {result['qc_html']}"
    )
