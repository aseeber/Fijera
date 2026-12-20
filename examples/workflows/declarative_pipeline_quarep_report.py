"""Display-free declarative pipeline validation, execution, and QUAREP-LiMi report.

Generates a calibrated synthetic 2-channel OME-TIFF input, writes a declarative
JSON pipeline specification with `${var}` and `${step_id}` bindings, validates
it, runs a dry-run plan check, executes the pipeline headlessly with SHA-256
input/output checksums and an HTML QC report, and exports a QUAREP-LiMi-aligned
reproducibility report (`pyfiji.quarep-limi/v1`) JSON file.

CLI usage::

    python examples/workflows/declarative_pipeline_quarep_report.py --out-dir ./out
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
from fijera.ext.pipeline import save_pipeline


def _make_synthetic_input(path: pathlib.Path) -> pathlib.Path:
    """Write a deterministic calibrated `(C=2, Y=32, X=32)` uint16 OME-TIFF file."""
    height, width = 32, 32
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    ch1 = np.full((height, width), 30.0, dtype=np.float64)
    ch2 = np.full((height, width), 30.0, dtype=np.float64)

    for py, px, amp1, amp2 in (
        (10.0, 11.0, 2100.0, 1950.0),
        (21.0, 20.0, 1700.0, 1650.0),
    ):
        spot = np.exp(-((yy - py) ** 2 + (xx - px) ** 2) / (2.0 * 2.2**2))
        ch1 += amp1 * spot
        ch2 += amp2 * spot

    pair = np.stack(
        [
            np.rint(ch1).astype(np.uint16),
            np.rint(ch2).astype(np.uint16),
        ],
        axis=0,
    )
    imp = api.from_numpy(
        pair,
        title="pipeline_input",
        axes="CYX",
        calibration={
            "pixel_width": 0.25,
            "pixel_height": 0.25,
            "unit": "um",
        },
        channel_names=["GFP", "RFP"],
        channel_colors=["#00FF00", "#FF0000"],
    )
    return api.save_ome_tiff(imp, path, channel_names=["GFP", "RFP"])


def main(out_dir: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Run declarative pipeline validation, dry-run, execution, and QUAREP-LiMi export."""
    target_dir = (
        pathlib.Path(out_dir) if out_dir is not None else pathlib.Path("out_pipeline_quarep")
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    input_tiff = _make_synthetic_input(target_dir / "input_cells.ome.tif")
    out_tiff = target_dir / "output_cells.ome.tif"
    qc_html = target_dir / "pipeline_qc.html"
    pipeline_report_json = target_dir / "pipeline_report.json"

    spec: dict[str, Any] = {
        "name": "coloc_qc_cookbook_pipeline",
        "variables": {
            "input_path": str(input_tiff),
            "out_tiff": str(out_tiff),
            "qc_html": str(qc_html),
        },
        "steps": [
            {
                "id": "load",
                "op": "open",
                "params": {"path": "${input_path}"},
            },
            {
                "id": "coloc",
                "op": "colocalize",
                "inputs": {"image": "${load}"},
                "params": {
                    "channel1": 1,
                    "channel2": 2,
                    "costes_randomizations": 20,
                    "psf_radius": 2,
                    "seed": 7,
                },
            },
            {
                "id": "save_copy",
                "op": "save_ome_tiff",
                "inputs": {"image": "${load}"},
                "params": {"path": "${out_tiff}"},
            },
            {
                "id": "qc",
                "op": "export_qc_report",
                "inputs": {"input": "${load}"},
                "params": {
                    "output_path": "${qc_html}",
                    "title": "Declarative Pipeline QC",
                    "include_bids_json": True,
                },
            },
        ],
    }

    spec_path = save_pipeline(spec, target_dir / "pipeline.json")
    loaded = api.load_pipeline(spec_path)
    validation_errors = api.validate_pipeline(loaded)
    if validation_errors:
        raise RuntimeError("Pipeline validation failed: " + "; ".join(validation_errors))

    dry_res = api.run_pipeline(loaded, dry_run=True)
    run_res = api.run_pipeline(loaded, report_path=pipeline_report_json)
    coloc_res = run_res.outputs["coloc"]

    sess = api.session_info()
    quarep_path = api.export_report(
        target_dir / "quarep_report.json",
        images=[run_res.outputs["load"]],
        extra={
            "pipeline_name": run_res.name,
            "elapsed_ms": float(run_res.elapsed_ms),
            "steps_executed": len(run_res.steps),
            "coloc_pearson_r": float(coloc_res.pearson_r),
            "input_checksums": dict(run_res.provenance["input_checksums"]),
            "output_checksums": dict(run_res.provenance["output_checksums"]),
        },
    )

    return {
        "out_dir": str(target_dir),
        "pipeline_spec": str(spec_path),
        "validation_errors": list(validation_errors),
        "dry_run_steps": len(dry_res.steps),
        "executed_steps": len(run_res.steps),
        "artifacts": dict(run_res.artifacts),
        "pipeline_report_json": str(pipeline_report_json),
        "quarep_report_json": str(quarep_path),
        "qc_html": str(qc_html),
        "pyfiji_version": str(sess["pyfiji_version"]),
        "coloc_pearson_r": float(coloc_res.pearson_r),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Display-free declarative pipeline and QUAREP-LiMi reporting example."
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("out_pipeline_quarep"),
        help="Directory to write pipeline JSON, OME-TIFF, QC HTML, and QUAREP-LiMi report.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    result = main(out_dir=args.out_dir)
    print(
        f"Executed {result['executed_steps']} pipeline steps "
        f"(r={result['coloc_pearson_r']:.3f}) -> {result['quarep_report_json']}"
    )
