"""Tests for M2B: process-parallel batch, pipeline/fn/#@ batch, and `record_provenance()`."""
from __future__ import annotations

import asyncio
import csv
import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import batch, pipeline, reproducibility
from pyfiji.ij1 import analyzer, imagej, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager


def _top_level_scale_and_measure(imp: ImagePlus, file_path: pathlib.Path, multiplier: float = 2.0) -> dict[str, object]:
    """Top-level picklable callable for `workers=2` `fn=` tests."""
    arr = api.to_numpy(imp).astype(np.float32) * float(multiplier)
    out = api.from_numpy(arr, title=f"scaled_{file_path.stem}")
    WindowManager.set_current_image(out)
    return {
        "name": file_path.name,
        "scaled_mean": float(np.mean(arr)),
        "pid": os.getpid(),
    }


def _top_level_return_image(imp: ImagePlus) -> ImagePlus:
    """1-argument callable returning a modified `ImagePlus`."""
    arr = np.clip(api.to_numpy(imp).astype(np.int32) + 10, 0, 255).astype(np.uint8)
    return api.from_numpy(arr, title=f"plus10_{imp.title}")


@pytest.fixture(autouse=True)
def _clean_m2b_state():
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


def _write_tiffs(folder: pathlib.Path, specs: list[tuple[str, int]]) -> list[pathlib.Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[pathlib.Path] = []
    for name, fill in specs:
        p = folder / name
        tifffile.imwrite(str(p), np.full((8, 10), fill, dtype=np.uint8), photometric="minisblack")
        paths.append(p)
    return paths


def test_parallel_workers_spawn_deterministic_order_and_zero_pyside6(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    csv_path = tmp_path / "results.csv"
    report_path = tmp_path / "report.json"
    qc_path = tmp_path / "qc.html"

    names = [f"img_{i:02d}.tif" for i in range(6)]
    _write_tiffs(in_dir, [(name, (i + 1) * 10) for i, name in enumerate(names)])

    # Make earlier files sleep slightly longer so workers finish out of input order.
    py_script = tmp_path / "worker_probe.py"
    py_script.write_text(
        "import os, sys, time, numpy as np\n"
        "assert 'PySide6' not in sys.modules\n"
        "assert os.environ['FIJERA_INPUT_FILE'] == str(input_path)\n"
        "assert os.environ['FIJERA_OUTPUT_DIR'] == str(output_dir)\n"
        "assert os.environ['PYFIJI_INPUT_FILE'] == str(input_path)\n"
        "assert os.environ['PYFIJI_OUTPUT_DIR'] == str(output_dir)\n"
        "idx = int(input_path.stem.split('_')[1])\n"
        "if idx < 2:\n"
        "    time.sleep(0.15)\n"
        "mean_val = float(np.mean(api.to_numpy(imp)))\n"
        "IJ.run_macro(f'setResult(\"MeanVal\", 0, {mean_val}); setResult(\"Idx\", 0, {idx});')\n"
        "IJ.log(f'pid={os.getpid()} file={input_path.name}')\n",
        encoding="utf-8",
    )

    summary = batch.run_batch_folder(
        in_dir,
        script_path=py_script,
        out_dir=out_dir,
        output_format="tiff",
        workers=2,
        collect_results=True,
        results_csv_path=csv_path,
        report_path=report_path,
        qc_report_path=qc_path,
    )

    assert summary["workers"] == 2
    assert summary["total"] == 6
    assert summary["succeeded"] == 6
    assert summary["failed"] == 0

    # Strict deterministic input order across files, aggregated_results, CSV, report, QC HTML.
    assert [pathlib.Path(e["path"]).name for e in summary["files"]] == names
    assert [r["file"] for r in summary["aggregated_results"]] == names
    assert [r["MeanVal"] for r in summary["aggregated_results"]] == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0]

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        csv_rows = list(csv.DictReader(fh))
    assert [r["file"] for r in csv_rows] == names

    report_data = json.loads(report_path.read_text(encoding="utf-8"))
    assert [pathlib.Path(e["path"]).name for e in report_data["files"]] == names

    qc_html = qc_path.read_text(encoding="utf-8")
    positions = [qc_html.index(name) for name in names]
    assert positions == sorted(positions)

    # Confirm actual multi-process execution across >1 PID and zero PySide6 in parent.
    pids = {
        line.split()[0]
        for e in summary["files"]
        for line in e["logs"]
        if line.startswith("pid=")
    }
    assert len(pids) >= 2
    assert "FIJERA_INPUT_FILE" not in os.environ
    assert "FIJERA_OUTPUT_DIR" not in os.environ

    # Verify zero PySide6 imports in a clean subprocess running workers=2 + record_provenance().
    probe = (
        "import sys\n"
        "from pyfiji.ext import batch, pipeline, reproducibility\n"
        "with reproducibility.record_provenance('Probe'):\n"
        f"    res = batch.run_batch_folder({str(in_dir)!r}, eval_code='run(\"Invert\");', workers=2)\n"
        "    assert res['succeeded'] == 6\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    qt_proc = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=60)
    assert qt_proc.returncode == 0, qt_proc.stderr or qt_proc.stdout


def test_parallel_resume_and_fail_fast_and_max_tasks_per_child(tmp_path: pathlib.Path) -> None:
    # 1. --resume skips pre-completed outputs before worker dispatch.
    res_in = tmp_path / "res_in"
    res_out = tmp_path / "res_out"
    _write_tiffs(res_in, [("a.tif", 10), ("b.tif", 20), ("c.tif", 30), ("d.tif", 40)])
    res_out.mkdir()
    tifffile.imwrite(str(res_out / "a.tif"), np.full((8, 10), 199, dtype=np.uint8), photometric="minisblack")
    tifffile.imwrite(str(res_out / "c.tif"), np.full((8, 10), 211, dtype=np.uint8), photometric="minisblack")

    res_summary = batch.run_batch_folder(
        res_in,
        eval_code='run("Invert");',
        out_dir=res_out,
        output_format="tiff",
        workers=2,
        resume=True,
    )
    assert [e["status"] for e in res_summary["files"]] == ["skipped", "ok", "skipped", "ok"]
    assert res_summary["skipped"] == 2
    assert res_summary["succeeded"] == 2
    # Pre-existing files untouched.
    assert int(api.to_numpy(api.open_image(res_out / "a.tif"))[0, 0]) == 199
    assert int(api.to_numpy(api.open_image(res_out / "c.tif"))[0, 0]) == 211
    # Newly processed files inverted.
    assert int(api.to_numpy(api.open_image(res_out / "b.tif"))[0, 0]) == 235
    assert int(api.to_numpy(api.open_image(res_out / "d.tif"))[0, 0]) == 215

    # 2. max_tasks_per_child=1 recycles workers across chunks on Python 3.10 (and natively on 3.11+).
    rec_in = tmp_path / "rec_in"
    _write_tiffs(rec_in, [(f"f{i}.tif", i + 1) for i in range(6)])
    rec_py = tmp_path / "log_pid.py"
    rec_py.write_text("import os\nIJ.log(str(os.getpid()))\n", encoding="utf-8")
    rec_summary = batch.run_batch_folder(
        rec_in,
        script_path=rec_py,
        workers=2,
        max_tasks_per_child=1,
    )
    assert rec_summary["succeeded"] == 6
    seen_pids = {e["logs"][0] for e in rec_summary["files"]}
    assert len(seen_pids) >= 3

    # 3. --fail-fast (continue_on_error=False) stops on error.
    err_in = tmp_path / "err_in"
    err_in.mkdir()
    _write_tiffs(err_in, [("00_good.tif", 1)])
    (err_in / "01_bad.tif").write_bytes(b"corrupt")
    _write_tiffs(err_in, [(f"{i:02d}_later.tif", i) for i in range(2, 10)])
    ff_summary = batch.run_batch_folder(
        err_in,
        eval_code='run("Invert");',
        workers=2,
        max_tasks_per_child=1,
        continue_on_error=False,
    )
    assert ff_summary["failed"] >= 1
    assert ff_summary["succeeded"] + ff_summary["failed"] < ff_summary["total"]


def test_limit_validation_workers_auto_and_progress(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    in_dir = tmp_path / "lim_in"
    _write_tiffs(in_dir, [(f"img_{i}.tif", i + 5) for i in range(5)])

    with pytest.raises(ValueError, match="limit must be >= 1"):
        batch.run_batch_folder(in_dir, eval_code='run("Invert");', limit=0)
    with pytest.raises(ValueError, match="limit must be >= 1"):
        batch.run_batch_folder(in_dir, eval_code='run("Invert");', limit=-2)
    with pytest.raises(ValueError, match="workers"):
        batch.run_batch_folder(in_dir, eval_code='run("Invert");', workers=0)
    with pytest.raises(ValueError, match="workers"):
        batch.run_batch_folder(in_dir, eval_code='run("Invert");', workers="bogus")
    with pytest.raises(ValueError, match="max_tasks_per_child"):
        batch.run_batch_folder(in_dir, eval_code='run("Invert");', max_tasks_per_child=0)

    assert batch._resolve_workers("auto") == max(1, os.cpu_count() or 1)

    events: list[tuple[int, int, str, str]] = []
    capsys.readouterr()
    summary = batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        limit=2,
        progress=True,
    )
    err_out = capsys.readouterr().err
    assert summary["total"] == 2
    assert summary["limit"] == 2
    assert [pathlib.Path(e["path"]).name for e in summary["files"]] == ["img_0.tif", "img_1.tif"]
    assert "[1/2] img_0.tif" in err_out
    assert "[2/2] img_1.tif" in err_out

    # quiet=True suppresses stderr progress; callable progress receives events.
    batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        limit=2,
        progress=True,
        quiet=True,
    )
    assert capsys.readouterr().err == ""

    batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        limit=3,
        progress=lambda done, total, p, st: events.append((done, total, p.name, st)),
    )
    assert events == [
        (1, 3, "img_0.tif", "ok"),
        (2, 3, "img_1.tif", "ok"),
        (3, 3, "img_2.tif", "ok"),
    ]


def test_pipeline_backed_batch_and_fn_callable(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "pipe_in"
    out_dir = tmp_path / "pipe_out"
    _write_tiffs(in_dir, [("s1.tif", 15), ("s2.tif", 30)])

    pipe_yaml = tmp_path / "batch_pipe.yaml"
    pipe_yaml.write_text(
        "name: batch_pipe\n"
        "variables:\n"
        "  sigma: 1.0\n"
        "steps:\n"
        "  - id: load\n"
        "    op: open\n"
        "    params:\n"
        "      path: ${input}\n"
        "  - id: blur\n"
        "    op: ij.run\n"
        "    inputs:\n"
        "      image: ${load}\n"
        "    params:\n"
        '      command: "Gaussian Blur..."\n'
        '      options: "sigma=${sigma}"\n'
        "  - id: save\n"
        "    op: save_ome_tiff\n"
        "    inputs:\n"
        "      image: ${blur}\n"
        "    params:\n"
        "      path: ${output}\n",
        encoding="utf-8",
    )

    pipe_summary = batch.run_batch_folder(
        in_dir,
        out_dir=out_dir,
        output_format="ome-tiff",
        pipeline_path=pipe_yaml,
        pipeline_vars={"sigma": 1.5},
        workers=2,
    )
    assert pipe_summary["succeeded"] == 2
    assert (out_dir / "s1.ome.tif").is_file()
    assert (out_dir / "s2.ome.tif").is_file()

    # fn= 1-arg returning ImagePlus + output_format.
    fn_out1 = tmp_path / "fn_out1"
    s1 = batch.run_batch_folder(
        in_dir,
        out_dir=fn_out1,
        output_format="tiff",
        fn=_top_level_return_image,
    )
    assert s1["succeeded"] == 2
    assert int(api.to_numpy(api.open_image(fn_out1 / "s1.tif"))[0, 0]) == 25

    # fn= 2-arg top-level callable returning dict rows in parallel workers=2.
    fn_out2 = tmp_path / "fn_out2"
    csv_out = tmp_path / "fn_rows.csv"
    s2 = batch.run_batch_folder(
        in_dir,
        out_dir=fn_out2,
        output_format="tiff",
        fn=_top_level_scale_and_measure,
        params={"multiplier": 3.0},
        workers=2,
        results_csv_path=csv_out,
    )
    assert s2["succeeded"] == 2
    assert [r["name"] for r in s2["aggregated_results"]] == ["s1.tif", "s2.tif"]
    assert [r["scaled_mean"] for r in s2["aggregated_results"]] == [45.0, 90.0]
    assert int(api.to_numpy(api.open_image(fn_out2 / "s2.tif"))[0, 0]) == 90
    assert csv_out.is_file()

    # Unpicklable lambda rejected cleanly when workers > 1.
    with pytest.raises(ValueError, match="picklable"):
        batch.run_batch_folder(in_dir, fn=lambda imp: imp, workers=2)


def test_scijava_hash_at_script_params_in_batch_and_env_vars(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "scijava_in"
    out_dir = tmp_path / "scijava_out"
    _write_tiffs(in_dir, [("cell_a.tif", 10), ("cell_b.tif", 20)])

    script = tmp_path / "scijava_batch.py"
    script.write_text(
        "#@ ImagePlus imp\n"
        "#@ Double(value=1.0) scale\n"
        "#@ String(value='raw') tag\n"
        "#@output Double scaled_mean\n"
        "import os, numpy as np\n"
        "from ij import IJ\n"
        "from ij.measure import ResultsTable\n"
        "assert os.environ['FIJERA_INPUT_FILE'] == str(input_path)\n"
        "assert os.environ['FIJERA_OUTPUT_DIR'] == str(output_dir)\n"
        "arr = np.asarray(imp, dtype=np.float64) * scale\n"
        "scaled_mean = float(np.mean(arr))\n"
        "rt = ResultsTable.getResultsTable()\n"
        "rt.incrementCounter()\n"
        "rt.addValue('ScaledMean', scaled_mean)\n"
        "rt.addValue('Tag', tag)\n"
        "IJ.log(f'{tag}:{scaled_mean:.1f}')\n",
        encoding="utf-8",
    )

    methods_path = tmp_path / "batch_methods.txt"
    quarep_path = tmp_path / "batch_quarep.json"
    summary = batch.run_batch_folder(
        in_dir,
        script_path=script,
        out_dir=out_dir,
        params={"scale": "2.5", "tag": "norm"},
        workers=2,
        collect_results=True,
        methods_path=methods_path,
        quarep_report_path=quarep_path,
    )

    assert summary["succeeded"] == 2
    assert summary["files"][0]["logs"] == ["norm:25.0"]
    assert summary["files"][1]["logs"] == ["norm:50.0"]
    assert summary["files"][0]["outputs"] == {"scaled_mean": 25.0}
    assert [r["ScaledMean"] for r in summary["aggregated_results"]] == [25.0, 50.0]
    assert [r["Tag"] for r in summary["aggregated_results"]] == ["norm", "norm"]

    assert methods_path.is_file()
    m_bytes = methods_path.read_bytes()
    assert b"\r\n" not in m_bytes
    m_text = m_bytes.decode("utf-8")
    assert "QUAREP-LiMi" in m_text
    assert "@software{" in m_text

    assert quarep_path.is_file()
    q_data = json.loads(quarep_path.read_text(encoding="utf-8"))
    assert q_data["schema"] == "pyfiji.quarep-limi/v1"
    assert len(q_data["extra"]["image_metadata"]) == 2


def test_run_pipeline_methods_quarep_and_record_provenance_context(tmp_path: pathlib.Path) -> None:
    in_tif = tmp_path / "sample.tif"
    tifffile.imwrite(str(in_tif), np.full((12, 16), 24, dtype=np.uint16), photometric="minisblack")
    out_ome = tmp_path / "out.ome.tif"
    pipe_methods = tmp_path / "pipe_methods.txt"
    pipe_quarep = tmp_path / "pipe_quarep.json"
    ctx_report = tmp_path / "ctx_report.json"
    ctx_methods = tmp_path / "ctx_methods.txt"

    spec = {
        "name": "prov_pipeline",
        "steps": [
            {"id": "load", "op": "open", "params": {"path": str(in_tif)}},
            {
                "id": "blur",
                "op": "ij.run",
                "inputs": {"image": "${load}"},
                "params": {"command": "Gaussian Blur...", "options": "sigma=1.2"},
            },
            {
                "id": "save",
                "op": "save_ome_tiff",
                "inputs": {"image": "${blur}"},
                "params": {"path": str(out_ome)},
            },
        ],
    }

    assert reproducibility.active_provenance() is None
    with reproducibility.record_provenance(
        "Calcium Study",
        report_path=ctx_report,
        methods_path=ctx_methods,
    ) as rec:
        assert reproducibility.active_provenance() is rec
        res = pipeline.run_pipeline(
            spec,
            methods_path=pipe_methods,
            quarep_report_path=pipe_quarep,
            release_intermediates=True,
        )
        assert res.artifacts["save"] == str(out_ome)
    assert reproducibility.active_provenance() is None

    # Pipeline outputs written cleanly even with release_intermediates=True.
    assert pipe_methods.is_file()
    pm_text = pipe_methods.read_text(encoding="utf-8")
    assert "QUAREP-LiMi" in pm_text
    assert "@software{" in pm_text
    assert '"sample.tif"' in pm_text

    assert pipe_quarep.is_file()
    pq_data = json.loads(pipe_quarep.read_text(encoding="utf-8"))
    assert pq_data["schema"] == "pyfiji.quarep-limi/v1"
    assert len(pq_data["images"]) >= 1
    assert pq_data["extra"]["pipeline_name"] == "prov_pipeline"

    # Context manager captured all 3 pipeline steps and image metadata, and auto-exported on exit.
    assert [s["name"] for s in rec.steps] == ["open", "ij.run", "save_ome_tiff"]
    assert len(rec.images) >= 1
    rep = rec.to_report()
    assert rep["schema"] == "pyfiji.quarep-limi/v1"
    assert rep["extra"]["title"] == "Calcium Study"
    assert "Calcium Study" in rec.methods_text()
    assert "@software{" in rec.citation()

    assert ctx_report.is_file()
    assert ctx_methods.is_file()
    assert json.loads(ctx_report.read_text(encoding="utf-8"))["extra"]["title"] == "Calcium Study"

    # Manual export works too.
    manual_paths = rec.export(tmp_path / "manual.json", methods_path=tmp_path / "manual_methods.txt")
    assert manual_paths["report"].is_file()
    assert manual_paths["methods"].is_file()


def test_record_provenance_nesting_async_isolation_and_error_safety(tmp_path: pathlib.Path) -> None:
    err_report = tmp_path / "err_report.json"
    with pytest.raises(RuntimeError, match="abort-prov"):
        with reproducibility.record_provenance("Broken", report_path=err_report) as rec_err:
            reproducibility._record_provenance_step("step_before_fail")
            assert len(rec_err.steps) == 1
            raise RuntimeError("abort-prov")
    assert not err_report.exists()
    assert reproducibility.active_provenance() is None

    # Nested context managers isolate inner vs outer steps.
    with reproducibility.record_provenance("Outer") as outer:
        reproducibility._record_provenance_step("outer_1")
        with reproducibility.record_provenance("Inner") as inner:
            reproducibility._record_provenance_step("inner_1")
            assert reproducibility.active_provenance() is inner
        assert reproducibility.active_provenance() is outer
        reproducibility._record_provenance_step("outer_2")
    assert [s["name"] for s in outer.steps] == ["outer_1", "outer_2"]
    assert [s["name"] for s in inner.steps] == ["inner_1"]

    # Async task isolation via contextvars.
    async def _worker(tag: str) -> list[str]:
        with reproducibility.record_provenance(tag) as rec_a:
            reproducibility._record_provenance_step(f"{tag}_s1")
            await asyncio.sleep(0.01)
            reproducibility._record_provenance_step(f"{tag}_s2")
            return [s["name"] for s in rec_a.steps]

    async def _run_both() -> tuple[list[str], list[str]]:
        return await asyncio.gather(_worker("A"), _worker("B"))

    a_steps, b_steps = asyncio.run(_run_both())
    assert a_steps == ["A_s1", "A_s2"]
    assert b_steps == ["B_s1", "B_s2"]
    assert reproducibility.active_provenance() is None
