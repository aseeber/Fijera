"""Wave 4C tests: headlessly execute every examples/pipelines/*.yaml & docs/guides/*.md code block."""
from __future__ import annotations

import json
import pathlib
import re

import numpy as np
import pytest
import tifffile

from fijera import api
from pyfiji.ext.pipeline import pipeline_result_to_dict

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PIPELINES_DIR = REPO_ROOT / "examples" / "pipelines"
GUIDES_DIR = REPO_ROOT / "docs" / "guides"

_PY_BLOCK_RE = re.compile(r"```python\n(.*?)```", re.DOTALL)


def _extract_python_blocks(md_path: pathlib.Path) -> list[str]:
    text = md_path.read_text(encoding="utf-8")
    return _PY_BLOCK_RE.findall(text)


def _assert_all_steps_ok(res) -> None:
    assert res.steps, "pipeline executed zero steps"
    for step in res.steps:
        assert step["status"] == "ok", f"step {step.get('id')} failed: {step}"


def test_all_pipeline_templates_exist_lf_and_validate():
    yamls = sorted(PIPELINES_DIR.glob("*.yaml"))
    assert len(yamls) >= 5
    for yml in yamls:
        raw = yml.read_bytes()
        assert b"\r\n" not in raw, f"{yml} must use LF line endings"
        spec = api.load_pipeline(yml)
        errors = api.validate_pipeline(spec)
        assert not errors, f"{yml.name} failed validation: {errors}"


def test_run_cell_segmentation_quantification_template(tmp_path):
    yy, xx = np.ogrid[:48, :48]
    img = np.zeros((48, 48), dtype=np.uint8)
    img[(yy - 16) ** 2 + (xx - 16) ** 2 <= 36] = 220
    img[(yy - 32) ** 2 + (xx - 32) ** 2 <= 36] = 200
    in_tif = tmp_path / "nuclei.tif"
    out_json = tmp_path / "nuclei_report.json"
    tifffile.imwrite(in_tif, img)

    res = api.run_pipeline(
        PIPELINES_DIR / "cell_segmentation_quantification.yaml",
        variables={"input_path": str(in_tif), "report_path": str(out_json)},
    )
    _assert_all_steps_ok(res)
    assert out_json.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(payload["extra"]["objects"]) == 2


def test_run_timelapse_bleach_tracking_template(tmp_path):
    stack = np.zeros((5, 32, 32), dtype=np.float32)
    yy, xx = np.mgrid[:32, :32].astype(np.float32)
    for t in range(5):
        amp = 200.0 * (0.9**t)
        stack[t] = 10.0 + amp * np.exp(-((yy - 16.0) ** 2 + (xx - (8.0 + 2.0 * t)) ** 2) / 3.0)
    in_tif = tmp_path / "timelapse.tif"
    tracks_csv = tmp_path / "tracks.csv"
    tifffile.imwrite(in_tif, stack)

    res = api.run_pipeline(
        PIPELINES_DIR / "timelapse_bleach_tracking.yaml",
        variables={"input_path": str(in_tif), "tracks_csv": str(tracks_csv)},
    )
    _assert_all_steps_ok(res)
    assert tracks_csv.is_file() and tracks_csv.stat().st_size > 10
    # Regression guard: pipeline_result_to_dict must serialize dataclasses holding ImagePlus
    summary = pipeline_result_to_dict(res)
    assert summary["outputs"]["unbleach"]["corrected"]["type"] == "ImagePlus"


def test_run_3d_nuclei_morphology_template(tmp_path):
    vol = np.zeros((8, 24, 24), dtype=np.uint8)
    vol[2:6, 6:12, 6:12] = 180
    vol[2:6, 14:20, 14:20] = 210
    in_tif = tmp_path / "vol3d.tif"
    zarr_out = tmp_path / "vol3d.ome.zarr"
    report_out = tmp_path / "objects3d_report.json"
    tifffile.imwrite(in_tif, vol)

    res = api.run_pipeline(
        PIPELINES_DIR / "3d_nuclei_morphology.yaml",
        variables={
            "input_path": str(in_tif),
            "zarr_out": str(zarr_out),
            "report_out": str(report_out),
        },
    )
    _assert_all_steps_ok(res)
    assert report_out.is_file()
    payload = json.loads(report_out.read_text(encoding="utf-8"))
    assert len(payload["extra"]["objects_3d"]) == 2
    assert (zarr_out / ".zattrs").is_file()


def test_run_shading_deconvolution_qc_template(tmp_path):
    yy, xx = np.meshgrid(np.linspace(-1, 1, 32), np.linspace(-1, 1, 32), indexing="ij")
    img = ((100.0 + 80.0 * np.exp(-(xx**2 + yy**2) * 8.0)) * (1.0 - 0.2 * (xx**2 + yy**2))).astype(
        np.float32
    )
    in_tif = tmp_path / "raw.tif"
    out_ome = tmp_path / "restored.ome.tif"
    tifffile.imwrite(in_tif, img)

    res = api.run_pipeline(
        PIPELINES_DIR / "shading_deconvolution_qc.yaml",
        variables={"input_path": str(in_tif), "output_path": str(out_ome)},
    )
    _assert_all_steps_ok(res)
    assert out_ome.is_file() and out_ome.stat().st_size > 100


def test_run_colocalization_qc_template(tmp_path):
    yy, xx = np.mgrid[:32, :32].astype(np.float32)
    ch1 = (10.0 + 200.0 * np.exp(-((yy - 16) ** 2 + (xx - 16) ** 2) / 18.0)).astype(np.uint8)
    ch2 = (12.0 + 180.0 * np.exp(-((yy - 16) ** 2 + (xx - 16) ** 2) / 20.0)).astype(np.uint8)
    p1 = tmp_path / "ch1.tif"
    p2 = tmp_path / "ch2.tif"
    qc_html = tmp_path / "qc_report.html"
    tifffile.imwrite(p1, ch1)
    tifffile.imwrite(p2, ch2)

    res = api.run_pipeline(
        PIPELINES_DIR / "colocalization_qc.yaml",
        variables={"ch1_path": str(p1), "ch2_path": str(p2), "qc_html": str(qc_html)},
    )
    _assert_all_steps_ok(res)
    assert qc_html.is_file() and "<html" in qc_html.read_text(encoding="utf-8").lower()


@pytest.mark.parametrize(
    "guide_name",
    ["jupyter.md", "napari-spatialdata.md", "3d-bioimaging.md"],
)
def test_narrative_guide_python_blocks_execute_headlessly(guide_name):
    md_path = GUIDES_DIR / guide_name
    assert md_path.is_file(), f"missing {md_path}"
    assert b"\r\n" not in md_path.read_bytes(), f"{guide_name} must use LF line endings"
    blocks = _extract_python_blocks(md_path)
    assert len(blocks) >= 2, f"expected runnable python blocks in {guide_name}"
    for idx, code in enumerate(blocks):
        ns: dict[str, object] = {}
        try:
            exec(compile(code, f"{guide_name}#block{idx + 1}", "exec"), ns)
        except Exception as exc:
            pytest.fail(f"{guide_name} block #{idx + 1} failed: {type(exc).__name__}: {exc}")
