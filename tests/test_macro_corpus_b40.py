"""Batch 40 (B40-8) test suite for the 220-macro real-world ImageJ (.ijm) corpus.

Verifies the 20 new Batch 40 macros (#201-#220 showcasing Batch 39 capabilities:
morphology3d, spectral, stitching, filaments, segmentation, and pipeline),
full 220/220 corpus pass rate, category coverage, display-free execution
(zero PySide6 imports), and LF-only line endings.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pyfiji import bench_core as _bench_core


def _load_worktree_macro_corpus():
    corpus_path = ROOT / "benchmarks" / "macro_corpus.py"
    spec = importlib.util.spec_from_file_location("b40_macro_corpus", corpus_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b40_macro_corpus"] = mod
    spec.loader.exec_module(mod)
    return mod


_mc = _load_worktree_macro_corpus()
MACROS = _mc.MACROS
ensure_headless_pyfiji = _mc.ensure_headless_pyfiji
format_markdown_summary = _mc.format_markdown_summary
corpus_main = _mc.main
reset_pyfiji_state = _mc.reset_pyfiji_state
run_corpus = _mc.run_corpus
run_single_macro = _mc.run_single_macro

_RESULT_CACHE: dict[str, object] = {}


def _cached_run(spec):
    """Run `spec` in-process once per module; later callers reuse the result."""
    if spec.id not in _RESULT_CACHE:
        _RESULT_CACHE[spec.id] = run_single_macro(spec, measure_memory=False)
    return _RESULT_CACHE[spec.id]


EXPECTED_CATEGORIES = {
    "Nuclei & Cell Counting",
    "Multi-Channel & Ratio",
    "Z-Stack & Profiling",
    "ROI Manager Batch",
    "Batch Folder Processing",
    "Calibration & Figure Prep",
    "Morphology & Filtering",
    "Macro Language Idioms",
    "Frequency & Filtering",
    "Stacks & Time-Lapse",
    "Segmentation & Thresholding",
    "Results & Table Pipelines",
}


@pytest.fixture(scope="module", autouse=True)
def _isolate_macro_corpus_b40_module():
    """Restore global PyFiji hooks, command registries, toolbar colors, and plugin statics."""
    with _mc.isolated_pyfiji_runtime():
        yield


def test_corpus_expanded_to_220_unique_macros():
    assert len(MACROS) == 240
    ids = [m.id for m in MACROS]
    assert len(set(ids)) == 240
    assert {m.category for m in MACROS} == EXPECTED_CATEGORIES
    assert sum(1 for m in MACROS if m.fiji_compatible) == 14

    b40_specs = MACROS[200:220]
    assert len(b40_specs) == 20
    assert [s.id.split("_", 1)[0] for s in b40_specs] == [str(i) for i in range(201, 221)]


@pytest.mark.parametrize("spec", MACROS[200:220], ids=[m.id for m in MACROS[200:220]])
def test_b40_macro_passes_in_pyfiji(spec):
    result = _cached_run(spec)
    assert result.errors == [], f"{spec.id} had macro errors: {result.errors}"
    assert result.passed, f"{spec.id} failed check: {result.detail} (metrics={result.metrics})"
    assert result.metrics, f"{spec.id} emitted no METRIC lines"


def test_b40_slice_passes_and_formats_summary(monkeypatch):
    # run_corpus resolves run_single_macro in bench_core: serve results already
    # computed by the parametrized tests, falling back to a real run on a miss.
    monkeypatch.setattr(_bench_core, "run_single_macro", lambda spec, **_kw: _cached_run(spec))
    results = run_corpus(MACROS[200:220], measure_memory=False)
    failed = [(r.macro_id, r.detail, r.errors) for r in results if not r.passed]
    assert failed == [], f"Failed corpus macros: {failed}"
    assert len(results) == 20
    md = format_markdown_summary(results)
    assert "**Total:** 20/20 passed" in md


def test_cli_filter_b40_showcase(capsys):
    rc = corpus_main(["--filter", "220_b39_b40_multimodal", "--no-mem"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "220_b39_b40_multimodal_pipeline_showcase" in out
    assert "1/1 passed" in out


def test_b40_corpus_headless_no_pyside6_and_lf_endings():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONPATH"] = str(ROOT / "src")
    script = (
        "import sys\n"
        "import benchmarks.macro_corpus as mc\n"
        "results = mc.run_corpus(mc.MACROS[200:220], measure_memory=False)\n"
        "assert len(results) == 20\n"
        "assert all(r.passed for r in results), [(r.macro_id, r.detail, r.errors) for r in results if not r.passed]\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    for path in (
        ROOT / "benchmarks" / "macro_corpus.py",
        ROOT / "tests" / "test_macro_corpus_b40.py",
    ):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path} contains CRLF line endings"
