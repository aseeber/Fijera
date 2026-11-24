"""CI test suite for the 40-macro real-world ImageJ (.ijm) corpus & IJ1 macro parity fixes.

Runs all 40 realistic bioimaging macros in PyFiji without invoking `jjs` (fast,
deterministic, zero binary fixtures, isolated temp directories and prefs).
"""
from __future__ import annotations

import os
import pathlib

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
    from pyfiji.ij1 import image_plus, interpreter, text_window, toolbar
    from pyfiji.ij1.ij import IJ

    orig_log = IJ.log
    orig_error = interpreter.Interpreter.error
    orig_tw_show = text_window.show_listener
    orig_tw_file = text_window.file_show_listener
    orig_imp_show = image_plus.show_listener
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
    _mc._RUNTIME_INSTALLED = False


def test_corpus_has_40_unique_macros_across_all_8_categories():
    assert len(MACROS) == 40
    ids = [m.id for m in MACROS]
    assert len(set(ids)) == 40
    assert sum(1 for m in MACROS if m.fiji_compatible) == 13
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
