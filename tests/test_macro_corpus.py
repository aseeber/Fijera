"""CI test suite for the 110-macro real-world ImageJ (.ijm) corpus, API benchmarks & IJ1 parity.

Runs all 110 realistic bioimaging macros in PyFiji without invoking `jjs` (fast,
deterministic, zero binary fixtures, isolated temp directories and prefs).
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

import benchmarks.macro_corpus as _mc
from benchmarks.macro_corpus import (
    MACROS,
    _LOG_CAPTURE,
    _MACRO_ERRORS,
    ensure_headless_pyfiji,
    format_markdown_summary,
    main as corpus_main,
    parse_metrics,
    reset_pyfiji_state,
    run_single_macro,
)


@pytest.fixture(scope="module", autouse=True)
def _isolate_macro_corpus_module():
    """Restore global PyFiji hooks, toolbar colors, and analyzer state after the corpus module finishes."""
    from pyfiji.ij1 import histogram_window, image_plus, interpreter, text_window, toolbar
    from pyfiji.ij1.ij import IJ

    orig_log = IJ.log
    orig_error = interpreter.Interpreter.error
    orig_tw_show = text_window.show_listener
    orig_tw_file = text_window.file_show_listener
    orig_imp_show = image_plus.show_listener
    orig_hw_show = histogram_window.show_listener
    orig_fg = toolbar.get_foreground_color()
    orig_bg = toolbar.get_background_color()
    yield
    reset_pyfiji_state()
    toolbar.set_foreground_color(orig_fg)
    toolbar.set_background_color(orig_bg)
    IJ.log = orig_log
    interpreter.Interpreter.error = orig_error
    text_window.show_listener = orig_tw_show
    text_window.file_show_listener = orig_tw_file
    image_plus.show_listener = orig_imp_show
    histogram_window.show_listener = orig_hw_show
    _mc._RUNTIME_INSTALLED = False


def test_corpus_has_120_unique_macros_across_all_categories():
    assert len(MACROS) == 220
    ids = [m.id for m in MACROS]
    assert len(set(ids)) == 220
    assert sum(1 for m in MACROS if m.fiji_compatible) == 14
    categories = {m.category for m in MACROS}
    assert categories == {
        "Nuclei & Cell Counting",
        "Multi-Channel & Ratio",
        "Z-Stack & Profiling",
        "ROI Manager Batch",
        "Batch Folder Processing",
        "Calibration & Figure Prep",
        "Morphology & Filtering",
        "Macro Language Idioms",
        "Frequency & Filtering",
        "Results & Table Pipelines",
        "Segmentation & Thresholding",
        "Stacks & Time-Lapse",
    }


@pytest.mark.parametrize("spec", MACROS, ids=[m.id for m in MACROS])
def test_real_world_macro_passes_in_pyfiji(spec):
    result = run_single_macro(spec, measure_memory=False)
    assert result.errors == [], f"{spec.id} had macro errors: {result.errors}"
    assert result.passed, f"{spec.id} failed check: {result.detail} (metrics={result.metrics})"
    assert result.metrics, f"{spec.id} emitted no METRIC lines"


def test_cli_filter_and_markdown_summary(capsys):
    rc = corpus_main(["--filter", "array_stats", "--no-mem"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "23_array_stats_sort_rank" in out
    assert "1/1 passed" in out


def test_parse_metrics_and_markdown_formatter():
    parsed = parse_metrics(["ignored line", "METRIC count=15", "METRIC label=EXP04-B03\nMETRIC ok=1"])
    assert parsed == {"count": "15", "label": "EXP04-B03", "ok": "1"}
    r = run_single_macro(MACROS[22], measure_memory=False)
    md = format_markdown_summary([r])
    assert "| 01 | `23_array_stats_sort_rank`" in md
    assert "1/1 passed" in md


# ---------------------------------------------------------------------------
# Unit tests for IJ1 1.54p macro engine parity bugs uncovered by the corpus
# ---------------------------------------------------------------------------

def test_file_save_string_and_append_write_verbatim_lf(tmp_path):
    """`IJ.java:2210-2212`: `File.saveString` & `File.append` write `\n` without CRLF expansion."""
    from pyfiji.ij1.interpreter import Interpreter

    ensure_headless_pyfiji()
    reset_pyfiji_state()

    p1 = (tmp_path / "save.txt").as_posix()
    p2 = (tmp_path / "append.txt").as_posix()
    code = (
        f'File.saveString("hello\\nworld\\n", "{p1}");'
        f'File.saveString("a", "{p2}");'
        f'File.append("b", "{p2}");'
        f'print(File.length("{p1}") + ":" + File.length("{p2}"));'
    )
    Interpreter().run(code)
    assert _MACRO_ERRORS == []
    assert _LOG_CAPTURE == ["12:3"]
    assert (tmp_path / "save.txt").read_bytes() == b"hello\nworld\n"
    assert (tmp_path / "append.txt").read_bytes() == b"ab\n"


def test_file_get_parent_and_get_directory_strip_trailing_separators():
    """`Functions.java:4407, 4418-4424`: `new File(path).getParent()` strips trailing slashes."""
    from pyfiji.ij1.interpreter import Interpreter

    ensure_headless_pyfiji()
    reset_pyfiji_state()

    code = (
        'p1 = File.getParent("/a/b/c.tif");'
        'p2 = File.getParent("/a/b/");'
        'd1 = File.getDirectory("/a/b/c.tif");'
        'd2 = File.getDirectory("/a/b/");'
        'd3 = File.getDirectory("plain.tif");'
        'print(p1 + "|" + p2 + "|" + d1 + "|" + d2 + "|" + d3);'
    )
    Interpreter().run(code)
    assert _MACRO_ERRORS == []
    sep = os.sep
    assert _LOG_CAPTURE == [f"{sep}a{sep}b|{sep}a|/a/b/|/a/|"]


def test_api_bench_cli_json_display_free():
    """`benchmarks/api_bench.py --json` runs display-free (zero PySide6) and emits all 5 benchmarks."""
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    script = repo_root / "benchmarks" / "api_bench.py"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "src")
    proc = subprocess.run(
        [sys.executable, str(script), "--json"],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert proc.returncode == 0, f"api_bench.py failed: {proc.stderr or proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["display_free"] is True
    names = {row["name"] for row in payload["benchmarks"]}
    assert names == {
        "to_numpy_zero_copy",
        "tiff_virtual_stack_o1",
        "labels_rois_roundtrip",
        "save_ome_tiff",
        "run_batch_folder",
    }
    for row in payload["benchmarks"]:
        assert row["wall_ms"] >= 0.0
        assert row["peak_kb"] >= 0.0
