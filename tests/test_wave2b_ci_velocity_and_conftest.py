"""Zero-Qt tests for Wave 2B: batch-gate auto/duration weights, Tier-1 CI Stage 34, and lazy PySide6 conftest."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "exec"))
sys.path.insert(0, str(ROOT / "tools"))

import batch_gate_report as bgr
import check_clauses as cc


def test_batch_gate_defaults_workers_to_auto() -> None:
    text = (ROOT / "scripts" / "exec" / "batch-gate").read_text(encoding="utf-8")
    assert 'workers_raw="${BATCH_GATE_WORKERS:-auto}"' in text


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


def test_check_clauses_heaviest_first_prefers_duration_weights_over_file_size(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    (tmp_path / "test_small_slow.py").write_text("x" * 10, encoding="utf-8")
    (tmp_path / "test_huge_fast.py").write_text("x" * 5000, encoding="utf-8")
    monkeypatch.setattr(cc, "TESTS", tmp_path)
    ordered = cc.heaviest_first(
        ["huge_fast", "small_slow"],
        weights={"small_slow": 42.0, "huge_fast": 0.5},
    )
    assert ordered == ["small_slow", "huge_fast"]
    # Real slow tools have curated duration weights in TOOL_DURATION_WEIGHTS.
    assert cc.TOOL_DURATION_WEIGHTS["mechanism_reach"] > cc.TOOL_DURATION_WEIGHTS["port_barrier"] > 0


def test_slow_marks_on_scale_benchmark_and_macro_corpus_loop() -> None:
    cli_src = (ROOT / "tests" / "test_cli_tiers1_3.py").read_text(encoding="utf-8")
    assert "@pytest.mark.slow\ndef test_scale_benchmark_suite_smoke()" in cli_src

    mc_src = (ROOT / "tests" / "test_macro_corpus.py").read_text(encoding="utf-8")
    assert '@pytest.mark.slow\n@pytest.mark.parametrize("spec", MACROS' in mc_src


def test_docs_and_containers_workflows_have_api_triggers_and_gui_offscreen() -> None:
    docs_wf = (ROOT / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    for token in ('"src/pyfiji/api.py"', '"src/pyfiji/__main__.py"', '"src/fijera/**"'):
        assert docs_wf.count(token) >= 2, f"docs.yml should trigger push & PR on {token}"

    cont_wf = (ROOT / ".github" / "workflows" / "containers.yml").read_text(encoding="utf-8")
    assert "build-gui-offscreen:" in cont_wf
    assert "--target gui-offscreen" in cont_wf
    assert "QT_QPA_PLATFORM=offscreen" in cont_wf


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
        "    'tests/test_gitattributes_lf_pins.py',\n"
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


def test_mechanism_reach_is_classified_as_qt_and_corpus_display_free_is_resilient() -> None:
    """`test_mechanism_reach.py` imports PySide6 via `command_survey.live_refusals()`."""
    assert bgr.classify_test_file_uses_qt(ROOT / "tests" / "test_mechanism_reach.py") is True
    # `benchmarks.python_script_corpus.display_free()` tracks whether the corpus itself
    # imported PySide6, not whether another test imported it between collection and call.
    import benchmarks.python_script_corpus as pc

    assert pc.display_free() is True
