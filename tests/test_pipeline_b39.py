"""Tests for B39-6: declarative headless pipeline runner (`pyfiji.ext.pipeline`) and `--pipeline` CLI."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as entry, api
from pyfiji.ext import pipeline, readers
from pyfiji.ij1 import analyzer, imagej, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
PIPELINE_SRC = SRC_ROOT / "pyfiji" / "ext" / "pipeline.py"


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


@pytest.fixture(autouse=True)
def _clean_pipeline_state() -> None:
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    saved_exit = imagej.exit_when_quitting
    pipeline.clear_custom_steps()
    IJ.log_listener = None
    macro.batch_mode = False
    imagej.exit_when_quitting = False
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        pipeline.clear_custom_steps()
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        imagej.exit_when_quitting = saved_exit
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_no_colliding_helper_names_in_pipeline_module() -> None:
    forbidden = {"run", "open", "close", "show", "read", "write", "reset", "update", "draw"}
    tree = ast.parse(PIPELINE_SRC.read_text(encoding="utf-8"))
    defined = {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert defined.isdisjoint(forbidden), f"Forbidden helper names found: {defined & forbidden}"


def test_yaml_and_json_roundtrip_and_comments(tmp_path: pathlib.Path) -> None:
    yaml_text = """\
# Pipeline configuration for fluorescence QC
name: yaml_roundtrip_demo
version: 1
variables:
  sigma: 1.5
  keep_mean: true # inline comment
  levels: [1, 2, 3]
  label: "Channel #1: Green"
  empty_note: ""
  nothing: null

steps:
  - id: load
    op: open
    params:
      path: ${input_path}
      virtual: false
  - id: blur
    op: ij.run
    inputs:
      image: ${load}
    params:
      command: "Gaussian Blur..."
      options: "sigma=${sigma}"
    output: blurred_img
  - id: save_out
    op: save_ome_tiff
    inputs:
      image: ${blurred_img}
    params:
      path: ${out_path}
    enabled: true
"""
    yaml_path = tmp_path / "demo.yaml"
    yaml_path.write_text(yaml_text, encoding="utf-8")

    loaded = pipeline.load_pipeline(yaml_path)
    assert loaded["name"] == "yaml_roundtrip_demo"
    assert loaded["version"] == 1
    assert loaded["variables"] == {
        "sigma": 1.5,
        "keep_mean": True,
        "levels": [1, 2, 3],
        "label": "Channel #1: Green",
        "empty_note": "",
        "nothing": None,
    }
    assert len(loaded["steps"]) == 3
    assert loaded["steps"][0]["params"] == {"path": "${input_path}", "virtual": False}
    assert loaded["steps"][1]["output"] == "blurred_img"

    # Save back to YAML and JSON, then reload both and verify equality.
    yaml_rt = tmp_path / "roundtrip.yml"
    json_rt = tmp_path / "roundtrip.json"
    assert pipeline.save_pipeline(loaded, yaml_rt) == yaml_rt
    assert pipeline.save_pipeline(loaded, json_rt) == json_rt
    assert b"\r\n" not in yaml_rt.read_bytes()
    assert b"\r\n" not in json_rt.read_bytes()

    assert pipeline.load_pipeline(yaml_rt) == loaded
    assert pipeline.load_pipeline(json_rt) == loaded


def test_validation_catches_errors_and_accepts_valid_api_ops() -> None:
    # Empty steps
    assert pipeline.validate_pipeline({"name": "empty", "steps": []})

    # Duplicate IDs
    dup_spec = {
        "steps": [
            {"id": "s1", "op": "api.sample_image", "params": {"name": "blobs"}},
            {"id": "s1", "op": "shading_correction", "inputs": {"image": "${s1}"}},
        ]
    }
    dup_errs = pipeline.validate_pipeline(dup_spec)
    assert any("Duplicate step id" in e for e in dup_errs)

    # Unknown op
    unknown_op_spec = {
        "steps": [
            {"id": "s1", "op": "not_a_real_op"},
        ]
    }
    op_errs = pipeline.validate_pipeline(unknown_op_spec)
    assert any("Unknown step operation" in e for e in op_errs)

    # Missing upstream ref (both ${ref} and bare input ref)
    missing_ref_spec = {
        "steps": [
            {"id": "s1", "op": "shading_correction", "inputs": {"image": "${missing_step}"}},
            {"id": "s2", "op": "detect_spots", "inputs": {"image": "also_missing"}},
        ]
    }
    ref_errs = pipeline.validate_pipeline(missing_ref_spec)
    assert any("missing_step" in e for e in ref_errs)
    assert any("also_missing" in e for e in ref_errs)

    # Dependency cycle (a <-> b) and self-cycle
    cycle_spec = {
        "steps": [
            {"id": "a", "op": "shading_correction", "inputs": {"image": "${b}"}},
            {"id": "b", "op": "shading_correction", "inputs": {"image": "${a}"}},
        ]
    }
    cycle_errs = pipeline.validate_pipeline(cycle_spec)
    assert any("cycle" in e.lower() for e in cycle_errs)

    # Disabled dependency
    disabled_dep_spec = {
        "steps": [
            {"id": "s1", "op": "api.sample_image", "params": {"name": "blobs"}, "enabled": False},
            {"id": "s2", "op": "shading_correction", "inputs": {"image": "${s1}"}},
        ]
    }
    dis_errs = pipeline.validate_pipeline(disabled_dep_spec)
    assert any("disabled" in e.lower() for e in dis_errs)

    # run_pipeline raises ValueError on invalid spec
    with pytest.raises(ValueError, match="Invalid pipeline"):
        pipeline.run_pipeline(cycle_spec)

    # Valid spec with dynamic api.* op
    valid_spec = {
        "variables": {"sigma": 1.2},
        "steps": [
            {"id": "sample", "op": "api.sample_image", "params": {"name": "blobs"}},
            {"id": "psf", "op": "api.gaussian_psf", "params": {"shape": [9, 9], "sigma": "${sigma}"}},
            {"id": "deconv", "op": "deconvolve_wiener", "inputs": {"image": "${sample}", "psf": "${psf}"}},
        ],
    }
    assert pipeline.validate_pipeline(valid_spec) == []


def test_dry_run_plans_without_mutating_files(tmp_path: pathlib.Path) -> None:
    in_tif = tmp_path / "input.tif"
    tifffile.imwrite(str(in_tif), np.full((16, 16), 50, dtype=np.uint8), photometric="minisblack")
    out_ome = tmp_path / "nested" / "planned.ome.tif"
    out_qc = tmp_path / "nested" / "qc.html"
    report_json = tmp_path / "dry_report.json"

    spec = {
        "name": "dry_plan",
        "variables": {"in_file": str(in_tif), "out_dir": str(tmp_path / "nested")},
        "steps": [
            {"id": "load", "op": "open", "params": {"path": "${in_file}"}},
            {"id": "disabled_step", "op": "ij.run", "params": {"command": "Invert"}, "enabled": False},
            {"id": "save_img", "op": "save_ome_tiff", "inputs": {"image": "${load}"}, "params": {"path": "${out_dir}/planned.ome.tif"}},
            {"id": "qc", "op": "export_qc_report", "inputs": ["${load}"], "params": {"output_path": "${out_dir}/qc.html"}},
        ],
    }

    res = pipeline.run_pipeline(spec, dry_run=True, report_path=report_json)
    assert res.dry_run is True
    assert not out_ome.exists()
    assert not out_qc.exists()
    assert not (tmp_path / "nested").exists()
    assert [s["status"] for s in res.steps] == ["planned", "skipped", "planned", "planned"]
    assert res.artifacts["save_img"] == str(out_ome)
    assert res.artifacts["qc"] == str(out_qc)
    assert res.provenance["input_checksums"][str(in_tif)] == _sha256_file(in_tif)
    assert res.provenance["output_checksums"] == {}
    assert report_json.is_file()
    report_data = json.loads(report_json.read_text(encoding="utf-8"))
    assert report_data["dry_run"] is True


def test_end_to_end_bioimaging_pipeline_and_sha256_provenance(tmp_path: pathlib.Path) -> None:
    yy, xx = np.mgrid[0:32, 0:32]
    puncta = np.zeros((32, 32), dtype=np.float64)
    for py, px in ((7, 8), (8, 23), (22, 9), (24, 22)):
        puncta += np.exp(-((yy - py) ** 2 + (xx - px) ** 2) / 3.5)
    illum = 0.65 + 0.35 * (xx / 31.0)
    ch1_arr = np.clip((180.0 * puncta + 20.0) * illum, 0, 255).astype(np.uint16)
    ch2_arr = np.clip(170.0 * puncta + 12.0, 0, 255).astype(np.uint16)

    ch1_path = tmp_path / "ch1.tif"
    ch2_path = tmp_path / "ch2.tif"
    tifffile.imwrite(str(ch1_path), ch1_arr, photometric="minisblack")
    tifffile.imwrite(str(ch2_path), ch2_arr, photometric="minisblack")

    out_ome = tmp_path / "out" / "corrected.ome.tif"
    out_qc = tmp_path / "out" / "qc_report.html"
    report_json = tmp_path / "out" / "provenance.json"

    spec = {
        "name": "bioimaging_e2e",
        "variables": {
            "ch1_path": str(ch1_path),
            "ch2_path": str(ch2_path),
            "blur_sigma": 1.2,
            "out_ome": str(out_ome),
            "out_qc": str(out_qc),
        },
        "steps": [
            {"id": "open_c1", "op": "open", "params": {"path": "${ch1_path}"}},
            {"id": "open_c2", "op": "open", "params": {"path": "${ch2_path}"}},
            {
                "id": "blur_c1",
                "op": "ij.run",
                "inputs": {"image": "${open_c1}"},
                "params": {"command": "Gaussian Blur...", "options": "sigma=${blur_sigma}", "duplicate": True},
            },
            {
                "id": "shade_c1",
                "op": "shading_correction",
                "inputs": {"image": "${blur_c1}"},
                "params": {"poly_order": 2, "preserve_mean": True},
            },
            {
                "id": "coloc",
                "op": "colocalize",
                "inputs": {"ch1": "${shade_c1}", "ch2": "${open_c2}"},
                "params": {"costes_randomizations": 0},
            },
            {
                "id": "save_tiff",
                "op": "save_ome_tiff",
                "inputs": {"image": "${shade_c1}"},
                "params": {"path": "${out_ome}"},
            },
            {
                "id": "qc",
                "op": "export_qc_report",
                "inputs": {"blurred": "${blur_c1}", "corrected": "${shade_c1}", "ch2": "${open_c2}"},
                "params": {"output_path": "${out_qc}", "title": "E2E QC"},
            },
        ],
    }

    res = pipeline.run_pipeline(spec, report_path=report_json)
    assert isinstance(res, pipeline.PipelineResult)
    assert res.dry_run is False
    assert res.elapsed_ms >= 0.0
    assert all(s["status"] == "ok" and s["elapsed_ms"] >= 0.0 for s in res.steps)

    # Colocalization result is strongly correlated
    coloc_res = res.outputs["coloc"]
    assert coloc_res.pearson_r > 0.85

    # Saved OME-TIFF and HTML QC report exist and match SHA-256 provenance
    assert out_ome.is_file()
    assert out_qc.is_file()
    assert report_json.is_file()
    assert res.artifacts["save_tiff"] == str(out_ome)
    assert res.artifacts["qc"] == str(out_qc)
    assert res.provenance["input_checksums"][str(ch1_path)] == _sha256_file(ch1_path)
    assert res.provenance["input_checksums"][str(ch2_path)] == _sha256_file(ch2_path)
    assert res.provenance["output_checksums"][str(out_ome)] == _sha256_file(out_ome)
    assert res.provenance["output_checksums"][str(out_qc)] == _sha256_file(out_qc)

    reopened = api.open_image(out_ome)
    assert api.to_numpy(reopened).shape == (32, 32)
    qc_html = out_qc.read_text(encoding="utf-8")
    assert "data:image/png;base64," in qc_html
    assert "E2E QC" in qc_html

    report_payload = json.loads(report_json.read_text(encoding="utf-8"))
    assert report_payload["provenance"]["output_checksums"][str(out_ome)] == _sha256_file(out_ome)


@pytest.mark.parametrize("operand", ["mask", "labels", "intensity"])
@pytest.mark.parametrize("axes", ["C", "T", "RGB"])
def test_pipeline_object_steps_guard_axes_before_reading(operand, axes, monkeypatch):
    shape = {"C": (1, 1, 2, 4, 5), "T": (2, 1, 1, 4, 5), "RGB": (4, 5, 3)}[axes]
    image = api.from_numpy(np.ones(shape, dtype=np.uint8), rgb=axes == "RGB")
    inputs = {operand: "${img}"}
    step = {"id": "objects", "op": "measure_objects_3d", "inputs": inputs}
    if operand == "mask":
        step.update(op="label_objects_3d", params={"threshold": 1})
    elif operand == "intensity":
        inputs["labels"] = "${labels}"
    labels = api.from_numpy(np.ones((2, 4, 5), dtype=np.uint8))
    monkeypatch.setattr(api, "to_numpy", lambda *a, **kw: pytest.fail("read before preflight"))
    with pytest.raises(ValueError, match=r"channel|frame|RGB"):
        pipeline.run_pipeline({"steps": [step]}, variables={"img": image, "labels": labels})


@pytest.mark.parametrize("calibrated", ["labels", "intensity"])
def test_pipeline_measure_objects_3d_converts_spatial_units(calibrated):
    labels = np.ones((2, 2, 2), dtype=np.uint8)
    image = api.from_numpy(labels)
    api.set_calibration(image, unit="um", pixel_width=0.5, pixel_height=0.5, pixel_depth=1000)
    image.calibration.set_z_unit("nm")
    inputs = {"labels": "${lbl}"}
    variables: dict[str, object] = {"lbl": image}
    if calibrated == "intensity":
        inputs["intensity"] = "${signal}"
        variables = {"lbl": labels, "signal": image}
    spec = {"steps": [{"id": "obj", "op": "measure_objects_3d", "inputs": inputs}]}
    (row,) = pipeline.run_pipeline(spec, variables=variables).outputs["obj"]
    assert row["unit"] == "µm"
    assert row["volume"] == 2.0
    assert row["surface_area"] == 10.0
    assert row["centroid_phys_z"] == 0.5
    image.calibration.set_z_unit("sec")
    with pytest.raises(ValueError, match=r"X.*µm.*Z.*sec"):
        pipeline.run_pipeline(spec, variables=variables)


def test_builtin_analysis_deconv_reg_tracking_macro_and_zarr_steps(tmp_path: pathlib.Path) -> None:
    # Verify remaining built-in steps execute cleanly in pipelines
    stack = np.zeros((3, 24, 24), dtype=np.float32)
    stack[0, 10:14, 10:14] = 200.0
    stack[1, 11:15, 10:14] = 200.0
    stack[2, 10:14, 11:15] = 200.0
    stack_imp = api.from_numpy(stack, title="moving_stack")
    stack_path = tmp_path / "stack.ome.tif"
    api.save_ome_tiff(stack_imp, stack_path)

    zarr_out = tmp_path / "aligned.ome.zarr"
    spec = {
        "name": "advanced_steps",
        "steps": [
            {"id": "load", "op": "open", "params": {"path": str(stack_path)}},
            {"id": "psf", "op": "api.gaussian_psf", "params": {"shape": [3, 5, 5], "sigma": [0.8, 1.0, 1.0]}},
            {"id": "rl", "op": "deconvolve_rl", "inputs": {"image": "${load}", "psf": "${psf}"}, "params": {"iterations": 3}},
            {"id": "reg", "op": "register_stack", "inputs": {"image": "${rl}"}, "params": {"upsample_factor": 4}},
            {"id": "lbl", "op": "label_objects_3d", "inputs": {"mask": "${reg}"}, "params": {"threshold": 20.0}},
            {"id": "meas", "op": "measure_objects_3d", "inputs": {"labels": "${lbl}", "intensity": "${reg}"}},
            {"id": "spots", "op": "detect_spots", "inputs": {"image": "${load}"}, "params": {"radius": 2.0, "threshold": 10.0}},
            {"id": "tracks", "op": "track_spots", "inputs": {"image": "${load}"}, "params": {"radius": 2.0, "threshold": 10.0, "max_distance": 5.0, "min_track_length": 2}},
            {"id": "macro_op", "op": "ij.macro", "inputs": {"image": "${load}"}, "params": {"code": 'return getTitle();'}},
            {"id": "save_zarr", "op": "save_ome_zarr", "inputs": {"image": "${reg}"}, "params": {"path": str(zarr_out), "pyramid_levels": 2, "zarr_format": 3}},
        ],
    }

    res = pipeline.run_pipeline(spec)
    assert len(res.outputs["meas"]) >= 1
    assert len(res.outputs["spots"]) >= 1
    assert len(res.outputs["tracks"]) >= 1
    assert res.outputs["macro_op"] == stack_imp.title or isinstance(res.outputs["macro_op"], str)
    assert zarr_out.is_dir()
    meta = readers.inspect_metadata(zarr_out)
    assert meta["format"] == "OME-ZARR"
    assert meta["ome_zarr_version"] == "0.5"
    assert res.provenance["output_checksums"][str(zarr_out)]


def test_custom_register_and_unregister_step() -> None:
    def scale_array(image: np.ndarray, factor: float = 2.0) -> np.ndarray:
        return np.asarray(image) * factor

    assert "scale_custom" not in pipeline.list_steps()
    pipeline.register_step("scale_custom", scale_array)
    assert "scale_custom" in pipeline.list_steps()

    try:
        arr = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        spec = {
            "steps": [
                {"id": "src", "op": "api.from_numpy", "params": {"arr": arr, "title": "tiny"}},
                {"id": "to_arr", "op": "api.to_numpy", "inputs": {"imp": "${src}"}},
                {"id": "scaled", "op": "scale_custom", "inputs": {"image": "${to_arr}"}, "params": {"factor": 3.0}},
            ]
        }
        res = pipeline.run_pipeline(spec)
        assert np.allclose(res.outputs["scaled"], arr * 3.0)
    finally:
        assert pipeline.unregister_step("scale_custom") is True
        assert pipeline.unregister_step("scale_custom") is False
        assert "scale_custom" not in pipeline.list_steps()


def test_cli_pipeline_set_report_json_and_zero_pyside6(tmp_path: pathlib.Path) -> None:
    in_tif = tmp_path / "cli_in.tif"
    tifffile.imwrite(str(in_tif), np.full((12, 12), 10, dtype=np.uint8), photometric="minisblack")
    out_ome = tmp_path / "cli_out.ome.tif"
    report_path = tmp_path / "cli_report.json"

    pipe_yaml = tmp_path / "workflow.yaml"
    pipe_yaml.write_text(
        "name: cli_workflow\n"
        "variables:\n"
        f"  input_file: {in_tif.as_posix()}\n"
        "  sigma: 1.0\n"
        "  output_file: placeholder.ome.tif\n"
        "steps:\n"
        "  - id: load\n"
        "    op: open\n"
        "    params:\n"
        "      path: ${input_file}\n"
        "  - id: blur\n"
        "    op: ij.run\n"
        "    inputs:\n"
        "      image: ${load}\n"
        '    params:\n'
        '      command: "Gaussian Blur..."\n'
        '      options: "sigma=${sigma}"\n'
        "  - id: export\n"
        "    op: save_ome_tiff\n"
        "    inputs:\n"
        "      image: ${blur}\n"
        "    params:\n"
        "      path: ${output_file}\n",
        encoding="utf-8",
    )

    # 1. --dry-run CLI
    dry_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--pipeline",
            str(pipe_yaml),
            "--set",
            f"output_file={out_ome.as_posix()}",
            "--dry-run",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert dry_proc.returncode == 0, dry_proc.stderr
    assert "DRY-RUN" in dry_proc.stdout
    assert not out_ome.exists()

    # 2. Full run with --set, --report, --json
    run_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--pipeline",
            str(pipe_yaml),
            "--set",
            "sigma=2.0",
            "--set",
            f"output_file={out_ome.as_posix()}",
            "--report",
            str(report_path),
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert run_proc.returncode == 0, run_proc.stderr
    payload = json.loads(run_proc.stdout)
    assert payload["name"] == "cli_workflow"
    assert payload["dry_run"] is False
    assert payload["provenance"]["variables"]["sigma"] == 2.0
    assert payload["artifacts"]["export"] == str(out_ome)
    assert out_ome.is_file()
    assert report_path.is_file()

    # 3. Error handling: --set without --pipeline exits with 2; missing pipeline file exits with 1
    with pytest.raises(SystemExit) as exc_set:
        entry.main(["--set", "a=1"])
    assert exc_set.value.code == 2

    rc_missing = entry.main(["--no-prefs", "--pipeline", str(tmp_path / "missing.yaml")])
    assert rc_missing == 1

    # 4. Zero PySide6 imports in pipeline module and `--pipeline` CLI execution
    probe = (
        "import sys\n"
        "import pyfiji.ext.pipeline\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--no-prefs', '--pipeline', {str(pipe_yaml)!r}, '--set', {('output_file=' + out_ome.as_posix())!r}, '--json'])\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    qt_proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert qt_proc.returncode == 0, qt_proc.stderr or qt_proc.stdout


# ---------------------------------------------------------------------------
# 15.5a: graph & execution integrity
# ---------------------------------------------------------------------------


def _chain_steps() -> dict:
    pipeline.register_step("mk_src", lambda: {"field": 5})
    pipeline.register_step("passthrough", lambda value: value)
    return {
        "steps": [
            {"id": "src", "op": "mk_src", "output": "alias_src"},
            {"id": "mid", "op": "passthrough", "inputs": {"value": "${alias_src}"}},
            {"id": "end", "op": "passthrough", "inputs": {"value": "${mid}"}},
        ]
    }


def test_duplicate_symbolic_outputs_and_alias_step_id_collisions_rejected() -> None:
    dup_alias = {
        "steps": [
            {"id": "a", "op": "api.sample_image", "params": {"name": "blobs"}, "output": "img"},
            {"id": "b", "op": "api.sample_image", "params": {"name": "blobs"}, "output": "img"},
        ]
    }
    assert any("img" in e and "output" in e for e in pipeline.validate_pipeline(dup_alias))
    with pytest.raises(ValueError, match="Invalid pipeline"):
        pipeline.run_pipeline(dup_alias, dry_run=True)

    collide = {
        "steps": [
            {"id": "a", "op": "api.sample_image", "params": {"name": "blobs"}, "output": "b"},
            {"id": "b", "op": "api.sample_image", "params": {"name": "blobs"}},
        ]
    }
    assert any("'b'" in e and "output" in e for e in pipeline.validate_pipeline(collide))
    with pytest.raises(ValueError, match="Invalid pipeline"):
        pipeline.run_pipeline(collide, dry_run=True)

    # An output naming its own step is still fine.
    own = {"steps": [{"id": "a", "op": "api.sample_image", "params": {"name": "blobs"}, "output": "a"}]}
    assert pipeline.validate_pipeline(own) == []


def test_step_bindings_take_precedence_over_variables_statically_and_at_runtime() -> None:
    steps = [
        {"id": "user", "op": "passthrough", "inputs": {"value": "${a.field}"}},
        {"id": "a", "op": "mk_src"},
    ]
    deps, errs = pipeline._build_dependency_graph(steps, {"user", "a"}, {}, {"a"})
    assert errs == []
    assert deps["user"] == {"a"}

    # Aliases get the same treatment as step ids.
    alias_steps = [
        {"id": "user", "op": "passthrough", "inputs": {"value": "${alias_a.field}"}},
        {"id": "a", "op": "mk_src", "output": "alias_a"},
    ]
    deps, _ = pipeline._build_dependency_graph(alias_steps, {"user", "a"}, {"alias_a": "a"}, {"alias_a"})
    assert deps["user"] == {"a"}

    # Runtime agrees: the step runs first even though a variable of the same name exists.
    pipeline.register_step("mk_src", lambda: {"field": 5})
    pipeline.register_step("passthrough", lambda value: value)
    spec = {"variables": {"a": {"field": 1}}, "steps": steps}
    res = pipeline.run_pipeline(spec)
    assert res.outputs["user"] == 5


def test_input_checksums_cover_zarr_stores_but_not_plain_directories(tmp_path: pathlib.Path) -> None:
    store = tmp_path / "in.ome.zarr"
    (store / "0" / "c" / "0").mkdir(parents=True)
    (store / "zarr.json").write_text("{}", encoding="utf-8")
    chunk = store / "0" / "c" / "0" / "0"
    chunk.write_bytes(b"\x01\x02\x03\x04")
    bare = tmp_path / "bare_store"  # no .zarr suffix; recognised by its metadata file
    bare.mkdir()
    (bare / ".zarray").write_text("{}", encoding="utf-8")
    plain = tmp_path / "plain_dir"
    plain.mkdir()
    (plain / "a.txt").write_text("hello", encoding="utf-8")

    spec = {
        "steps": [
            {"id": "load", "op": "open", "params": {"path": str(store)}},
            {"id": "load2", "op": "open", "params": {"path": str(bare)}},
            {"id": "load3", "op": "open", "params": {"path": str(plain)}},
        ]
    }
    first = pipeline.run_pipeline(spec, dry_run=True).provenance["input_checksums"]
    assert str(store) in first and str(bare) in first
    assert str(plain) not in first

    chunk.write_bytes(b"\x01\x02\x03\x05")
    second = pipeline.run_pipeline(spec, dry_run=True).provenance["input_checksums"]
    assert second[str(store)] != first[str(store)]
    assert second[str(bare)] == first[str(bare)]


def test_failed_step_persists_partial_report_and_reraises_original(tmp_path: pathlib.Path) -> None:
    def boom() -> None:
        raise RuntimeError("kaput")

    pipeline.register_step("ok_step", lambda: 1)
    pipeline.register_step("boom", boom)
    spec = {"name": "partial", "steps": [{"id": "first", "op": "ok_step"}, {"id": "bad", "op": "boom"}]}
    report = tmp_path / "reports" / "fail.json"

    with pytest.raises(RuntimeError, match="kaput"):
        pipeline.run_pipeline(spec, report_path=report)
    data = json.loads(report.read_text(encoding="utf-8"))
    assert [s["status"] for s in data["steps"]] == ["ok", "error"]
    assert data["steps"][1]["error"] == "kaput"
    assert data["steps"][1]["elapsed_ms"] >= 0.0
    assert data["outputs"]["first"] == 1
    assert data["elapsed_ms"] >= 0.0
    assert "input_checksums" in data["provenance"]

    # An unwritable report path never masks the step's own exception.
    blocker = tmp_path / "blocker"
    blocker.write_text("not a dir", encoding="utf-8")
    with pytest.raises(RuntimeError, match="kaput"):
        pipeline.run_pipeline(spec, report_path=blocker / "fail.json")


def test_release_intermediates_is_opt_in() -> None:
    kept = pipeline.run_pipeline(_chain_steps())
    assert set(kept.outputs) == {"src", "alias_src", "mid", "end"}

    released = pipeline.run_pipeline(_chain_steps(), release_intermediates=True)
    assert set(released.outputs) == {"end"}
    assert released.outputs["end"] == {"field": 5}
    assert [s["status"] for s in released.steps] == ["ok", "ok", "ok"]
