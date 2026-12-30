"""NOT A TRANSCRIPTION — CI suite for the 50-script Fiji Python compatibility corpus.

Runs every `benchmarks/python_script_corpus.py` script through
`Macro_Runner().run_python`, checks the CLI's JSON report and display-free
promise in a subprocess, and drives one `.py` script end to end through
`fijera --no-prefs --batch`.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

import benchmarks.python_script_corpus as _pc
from benchmarks.python_script_corpus import (
    CATEGORIES,
    SCRIPTS,
    display_free,
    format_summary,
    main as corpus_main,
    parse_result,
    run_single_script,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def _isolate_python_script_corpus():
    """Restore every global PyFiji hook, registry and plugin static the corpus touches."""
    with _pc.isolated_pyfiji_runtime():
        yield


def test_corpus_has_50_unique_scripts_across_seven_categories():
    assert len(SCRIPTS) == 50
    ids = [s.id for s in SCRIPTS]
    assert len(set(ids)) == 50
    assert {s.category for s in SCRIPTS} == set(CATEGORIES)
    assert len(CATEGORIES) == 7
    for spec in SCRIPTS:
        assert "from ij import" in spec.code
        assert "import pyfiji" not in spec.code.split("from pyfiji.ij1 import")[0]


@pytest.mark.parametrize("spec", SCRIPTS, ids=[s.id for s in SCRIPTS])
def test_fiji_python_script_passes_in_pyfiji(spec):
    result = run_single_script(spec, measure_memory=False)
    assert result.error is None, f"{spec.id} raised: {result.error}"
    assert result.values, f"{spec.id} returned no key=value result"
    assert result.passed, f"{spec.id} failed: {result.detail}"
    assert result.wall_ms >= 0.0
    assert display_free() is True


def test_parse_result_and_summary_formatter():
    assert parse_result("a=1 b=2.5 c=hello") == {"a": "1", "b": "2.5", "c": "hello"}
    assert parse_result(None) == {}
    r = run_single_script(SCRIPTS[0], measure_memory=True)
    assert r.peak_kb is not None and r.peak_kb >= 0.0
    md = format_summary([r])
    assert "| 01 | `01_create_fill_statistics`" in md
    assert "1/1 passed" in md


def test_cli_filter_runs_only_the_matching_scripts(capsys):
    rc = corpus_main(["--filter", "flood_filler", "--no-mem"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "16_flood_filler" in out
    assert "1/1 passed" in out
    assert display_free() is True


def test_cli_json_report_is_display_free_in_a_subprocess(tmp_path):
    """CLI `--out` writes a valid display-free JSON report in a fresh interpreter without re-running all 50 scripts."""
    report = tmp_path / "corpus_filtered.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "benchmarks" / "python_script_corpus.py"),
            "--filter",
            "01_create_fill_statistics",
            "--no-mem",
            "--out",
            str(report),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
        timeout=120,
    )
    assert proc.returncode == 0, f"corpus failed: {proc.stderr[-2000:] or proc.stdout[-2000:]}"
    assert "1/1 passed" in proc.stdout
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["display_free"] is True
    assert payload["pyside6_in_sys_modules"] is False
    assert payload["total"] == 1
    assert payload["passed"] == 1
    assert len(payload["results"]) == 1
    row = payload["results"][0]
    assert row["passed"] is True
    assert row["error"] is None
    assert row["wall_ms"] >= 0.0
    assert row["peak_kb"] is None
    assert row["values"]


@pytest.mark.slow
def test_cli_full_corpus_is_display_free_in_a_subprocess(tmp_path):
    """All 50 scripts pass in a fresh interpreter that never imports PySide6 (deferred to Tier-2)."""
    report = tmp_path / "corpus.json"
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "benchmarks" / "python_script_corpus.py"),
            "--no-mem",
            "--out",
            str(report),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
        timeout=300,
    )
    assert proc.returncode == 0, f"corpus failed: {proc.stderr[-2000:] or proc.stdout[-2000:]}"
    assert "50/50 passed" in proc.stdout
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["display_free"] is True
    assert payload["pyside6_in_sys_modules"] is False
    assert payload["total"] == 50
    assert payload["passed"] == 50
    assert len(payload["results"]) == 50
    for row in payload["results"]:
        assert row["passed"] is True
        assert row["error"] is None
        assert row["wall_ms"] >= 0.0
        assert row["peak_kb"] is None
        assert row["values"]


def test_fijera_batch_cli_runs_a_python_script_end_to_end(tmp_path):
    """`fijera --no-prefs --batch script.py` runs a `from ij import ...` script and exits 0."""
    script = tmp_path / "batch_script.py"
    out_tif = (tmp_path / "batch.tif").as_posix()
    script.write_text(
        "from ij import IJ\n"
        "imp = IJ.createImage('batch', '8-bit black', 32, 32, 1)\n"
        "ip = imp.getProcessor()\n"
        "ip.setColor(255)\n"
        "ip.fillRect(0, 0, 10, 10)\n"
        f"IJ.saveAsTiff(imp, '{out_tif}')\n"
        "st = imp.getStatistics()\n"
        "print('BATCH sum=%d w=%d' % (int(round(st.mean * 32 * 32)), imp.getWidth()))\n",
        encoding="utf-8",
        newline="\n",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--batch", str(script)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
        timeout=180,
    )
    assert proc.returncode == 0, f"fijera --batch failed: {proc.stderr[-2000:]}"
    assert "BATCH sum=25500 w=32" in proc.stdout
    assert pathlib.Path(tmp_path / "batch.tif").exists()


def test_memory_pass_failure_fails_the_script():
    """A check that passes on the timed run but fails under tracemalloc must not report PASS."""
    base = SCRIPTS[0]
    calls = {"n": 0}

    def flaky_check(values):
        calls["n"] += 1
        if calls["n"] == 1:
            return base.check(values)
        return False, "second-run mismatch"

    spec = _pc.dataclasses.replace(base, check=flaky_check)
    r = run_single_script(spec, measure_memory=True)
    assert calls["n"] == 2
    assert r.passed is False
    assert "memory pass check failed: second-run mismatch" in r.detail
    assert not _pc.tracemalloc.is_tracing()


def test_memory_pass_script_error_fails_the_script(monkeypatch):
    from pyfiji.ij1.macro_runner import Macro_Runner

    real = Macro_Runner.run_python
    calls = {"n": 0}

    def flaky_run(code, arg=None):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom in memory pass")
        return real(code, arg)

    monkeypatch.setattr(Macro_Runner, "run_python", staticmethod(flaky_run))
    r = run_single_script(SCRIPTS[0], measure_memory=True)
    assert r.passed is False
    assert "memory pass script error: RuntimeError: boom in memory pass" in r.detail
    assert r.error == "RuntimeError: boom in memory pass"
    assert not _pc.tracemalloc.is_tracing()
