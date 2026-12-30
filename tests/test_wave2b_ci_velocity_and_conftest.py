"""Zero-Qt tests for Wave 2B: batch-gate duration weights and lazy PySide6 conftest."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "exec"))

import batch_gate_report as bgr


def test_duration_weights_split_heavy_files_and_load_from_ledger(tmp_path: pathlib.Path) -> None:
    # Even if two heavy files are tiny on disk, DEFAULT_SHARD_DURATION_WEIGHTS separates them.
    files = [
        "tests/test_surface_plotter.py",
        "tests/test_macro_corpus.py",
        "tests/test_batch_gate_w13.py",
        "tests/test_wave3_arch_ci.py",
        "tests/test_tiny_fast.py",
    ]
    buckets = bgr.balance_non_qt_shards(files, workers=4)
    assert len(buckets) == 4
    # The top 4 heaviest files land in 4 distinct shards.
    heavy_shards = {
        idx
        for idx, bucket in enumerate(buckets)
        for name in (
            "tests/test_surface_plotter.py",
            "tests/test_macro_corpus.py",
            "tests/test_batch_gate_w13.py",
            "tests/test_wave3_arch_ci.py",
        )
        if name in bucket
    }
    assert len(heavy_shards) == 4, buckets

    ledger = tmp_path / "pytest-ledger.jsonl"
    events = [
        {"event": "report", "nodeid": "tests/test_alpha.py::test_1", "when": "call", "outcome": "passed", "duration": 12.5},
        {"event": "report", "nodeid": "tests/test_alpha.py::test_2", "when": "call", "outcome": "passed", "duration": 7.5},
        {"event": "report", "nodeid": "tests/test_beta.py::test_1", "when": "call", "outcome": "passed", "duration": 1.25},
        {"event": "session_finish", "exit_status": 0},
    ]
    ledger.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    loaded = bgr.load_duration_weights_from_ledger(ledger)
    assert loaded == {"tests/test_alpha.py": 20.0, "tests/test_beta.py": 1.25}


def test_conftest_runs_zero_qt_tests_without_pyside6_installed_or_noconftest(
    tmp_path: pathlib.Path,
) -> None:
    """Block PySide6 completely via sys.meta_path and run a real pytest subprocess WITH conftest.py."""
    driver = tmp_path / "run_headless_pytest.py"
    driver.write_text(
        "import importlib.abc, sys, pytest\n"
        "class _BlockQt(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'PySide6' or fullname.startswith('PySide6.'):\n"
        "            raise ModuleNotFoundError('PySide6 blocked for headless test')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockQt())\n"
        "rc = pytest.main([\n"
        "    '-q', '-p', 'no:cacheprovider',\n"
        "    'tests/test_packaging_metadata.py',\n"
        "])\n"
        "assert 'PySide6' not in sys.modules, 'conftest imported PySide6 for zero-Qt test!'\n"
        "raise SystemExit(rc)\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(driver)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "passed" in proc.stdout


def test_qt_classification_and_corpus_display_free_is_resilient() -> None:
    """`test_analyze_tools_rows.py` imports PySide6 / Qt helpers and is classified as Qt."""
    assert bgr.classify_test_file_uses_qt(ROOT / "tests" / "test_analyze_tools_rows.py") is True
    # `benchmarks.python_script_corpus.display_free()` tracks whether the corpus itself
    # imported PySide6, not whether another test imported it between collection and call.
    import benchmarks.python_script_corpus as pc

    assert pc.display_free() is True
