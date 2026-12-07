"""Batch 41 (B41-8) test suite for the 240-macro real-world ImageJ (.ijm) corpus.

Verifies the 20 new Batch 41 macros (#221-#240 showcasing Batch 40 capabilities:
optical_flow, smlm, profiling, volumes, and denoise), full 240/240 corpus pass
rate, category coverage, display-free execution (zero PySide6 imports), and
LF-only line endings.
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


def _load_worktree_macro_corpus():
    corpus_path = ROOT / "benchmarks" / "macro_corpus.py"
    spec = importlib.util.spec_from_file_location("b41_macro_corpus", corpus_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b41_macro_corpus"] = mod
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
def _isolate_macro_corpus_b41_module():
    """Restore global PyFiji hooks, plugin registry, pipeline steps, and analyzer state."""
    from pyfiji.ij1 import (
        executer,
        functions as fn_mod,
        histogram_window,
        image_plus,
        interpreter,
        menus,
        open_dialog,
        plot_window,
        text_window,
        toolbar,
    )
    from pyfiji.ij1.ij import IJ

    orig_log = IJ.log
    orig_error = interpreter.Interpreter.error
    orig_tw_show = text_window.show_listener
    orig_tw_file = text_window.file_show_listener
    orig_imp_show = image_plus.show_listener
    orig_hw_show = histogram_window.show_listener
    orig_pw_show = plot_window.show_listener
    orig_pw_copy = plot_window.copy_text_listener
    orig_caps = fn_mod.caps_lock_listener
    orig_open_multi = open_dialog.open_multiple_listener
    orig_plugins_path = menus._plugins_path
    orig_macros_path = menus._macros_path
    orig_fg = toolbar.get_foreground_color()
    orig_bg = toolbar.get_background_color()
    orig_tool = toolbar.get_tool_id()
    orig_plugin_reg = dict(getattr(IJ, "_plugin_registry", {}))
    orig_cmds = set(executer.COMMANDS.keys())
    yield
    reset_pyfiji_state()
    if "pyfiji.ext.scripting" in sys.modules:
        sys.modules["pyfiji.ext.scripting"].unregister_python_extensions()
    if "pyfiji.ext.pipeline" in sys.modules:
        sys.modules["pyfiji.ext.pipeline"].clear_custom_steps()
    for k in list(executer.COMMANDS.keys()):
        if k not in orig_cmds:
            executer.COMMANDS.pop(k, None)
    toolbar.set_foreground_color(orig_fg)
    toolbar.set_background_color(orig_bg)
    toolbar.set_tool(orig_tool)
    if hasattr(IJ, "_plugin_registry"):
        IJ._plugin_registry = orig_plugin_reg
    menus._plugins_path = orig_plugins_path
    menus._macros_path = orig_macros_path
    fn_mod.caps_lock_listener = orig_caps
    open_dialog.open_multiple_listener = orig_open_multi
    plot_window.show_listener = orig_pw_show
    plot_window.copy_text_listener = orig_pw_copy
    IJ.log = orig_log
    interpreter.Interpreter.error = orig_error
    text_window.show_listener = orig_tw_show
    text_window.file_show_listener = orig_tw_file
    image_plus.show_listener = orig_imp_show
    histogram_window.show_listener = orig_hw_show
    _mc._RUNTIME_INSTALLED = False


def test_corpus_expanded_to_240_unique_macros():
    assert len(MACROS) == 240
    ids = [m.id for m in MACROS]
    assert len(set(ids)) == 240
    assert {m.category for m in MACROS} == EXPECTED_CATEGORIES
    assert sum(1 for m in MACROS if m.fiji_compatible) == 14

    b41_specs = MACROS[220:240]
    assert len(b41_specs) == 20
    assert [s.id.split("_", 1)[0] for s in b41_specs] == [str(i) for i in range(221, 241)]


@pytest.mark.parametrize("spec", MACROS[220:240], ids=[m.id for m in MACROS[220:240]])
def test_b41_macro_passes_in_pyfiji(spec):
    result = run_single_macro(spec, measure_memory=False)
    assert result.errors == [], f"{spec.id} had macro errors: {result.errors}"
    assert result.passed, f"{spec.id} failed check: {result.detail} (metrics={result.metrics})"
    assert result.metrics, f"{spec.id} emitted no METRIC lines"


def test_full_240_macro_corpus_passes_and_formats_summary():
    results = run_corpus(MACROS, measure_memory=False)
    failed = [(r.macro_id, r.detail, r.errors) for r in results if not r.passed]
    assert failed == [], f"Failed corpus macros: {failed}"
    assert len(results) == 240
    md = format_markdown_summary(results)
    assert "**Total:** 240/240 passed" in md


def test_cli_filter_b41_showcase(capsys):
    rc = corpus_main(["--filter", "240_b40_b41_multimodal", "--no-mem"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "240_b40_b41_multimodal_corpus_finale" in out
    assert "1/1 passed" in out


def test_b41_corpus_headless_no_pyside6_and_lf_endings():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONPATH"] = str(ROOT / "src")
    script = (
        "import sys\n"
        "import benchmarks.macro_corpus as mc\n"
        "results = mc.run_corpus(mc.MACROS[220:240], measure_memory=False)\n"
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
        ROOT / "tests" / "test_macro_corpus_b41.py",
    ):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path} contains CRLF line endings"
