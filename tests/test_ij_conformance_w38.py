"""W38.1: guarded headless bridges, round 4 (clipboard, HistogramWindow, Analyzer, LUT_Editor).

Specs 65, 70, 77, 94, 123, 133, 140 and 144 failed only because a headless JVM has no system
clipboard (Functions.java:5059-5085), no Results TextPanel for ``IJ.isResultsWindow()``
(IJ.java:639-641, read by Analyzer.java:430,450), no ``HistogramWindow`` Frame
(HistogramWindow.java:57, HistogramPlot.java:371) and no AWT ``Button`` (LUT_Editor.java:44).
Every rewrite is guarded on ``GraphicsEnvironment.isHeadless()``. Offline tests read the embedded
driver source and ``_driver_errors``; `fiji_live` tests run the real engine
(``PYFIJI_LIVE_FIJI=1``).
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

from pyfiji.bench_core import validate_result_report

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "benchmarks" / "ij_conformance.py"


def _load_runner():
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("ij_conformance_w38_under_test", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()

_FLIPPED = ("65_ij_rename_results_string_clipboard", "70_zstack_units_profile_table_clip",
            "77_table_selection_histogram_show", "94_angle_polyline_measure_and_plot_profile",
            "123_histogram_stack_rgb_and_table", "133_string_clipboard_and_settings_lifecycle",
            "140_b33_b35_end_to_end_multimodal_pipeline", "144_lut_editor_lut_roundtrip_invert")


def _after_tables() -> str:
    """Everything the callback runs once the table patch is in place."""
    js = ijc._DRIVER_JS
    return js[js.index("if (!patchTables) return null;"):js.index("var leCtor = ")]


def _clip_block() -> str:
    src = _after_tables()
    start = src.index("if (job.fix_headless_clipboard !== false) {")
    return src[start:src.index("if (job.fix_headless_histogram !== false) {")]


def _hist_block() -> str:
    src = _after_tables()
    start = src.index("if (job.fix_headless_histogram !== false) {")
    return src[start:src.index("// Headless RoiManager.", start)]


# ----------------------------------------------------------------------------- offline

def test_driver_declares_both_default_on_flags_and_gates_the_callback_on_them():
    js = ijc._DRIVER_JS
    assert "job.fix_headless_clipboard !== false" in js
    assert "job.fix_headless_histogram !== false" in js
    assert "if (job.fix_headless_clipboard !== false || job.fix_headless_histogram !== false) {\n" \
           "        useCallback = true;" in js
    assert 'if (clipNote) hgdNote += " " + clipNote;' in js
    assert 'if (histNote) hgdNote += " " + histNote;' in js


def test_clipboard_bridge_is_a_headless_string_in_the_functions_class():
    src = _clip_block()
    assert 'funcs.addField(fld.make("public static String _ijcClip;", funcs))' in src
    # Functions.java:5059-5075
    assert ('getDeclaredMethod("copyStringToClipboard").insertBefore('
            in src)
    assert '"  _ijcClip = getStringArg(); return null; }"' in src
    assert ('"  interp.getParens(); return _ijcClip==null ? \\"\\" : _ijcClip; }"' in src)
    # Functions.java:5077-5085 over the TextPanel model of TextPanel.java:768-822
    assert 'getDeclaredMethod("copyResults").insertBefore(' in src
    assert 'ij.measure.ResultsTable._headlessTables.get(\\"Results\\")' in src
    assert 'interp.error(\\"No results\\")' in src
    for name in ("_headlessPanel()", "_headlessHeadings", "getRowAsString(i)",
                 "ij.Prefs.copyColumnHeaders", "ij.Prefs.noRowNumbers"):
        assert name in src, name
    assert src.count("java.awt.GraphicsEnvironment.isHeadless()") == 3
    assert 'clipNote = "clip=headless-ok";' in src
    assert 'clipNote = "clip=FAILED " + String(e)' in src


def test_clipboard_hooks_stay_out_of_the_nonblocking_dialog_slice():
    js = ijc._DRIVER_JS
    hook = js[js.index("if (job.fix_hgd_nonblocking !== false) {"):js.index("if (!patchTables) return null;")]
    assert hook.count("getStringArg()") == 1
    assert "_ijcClip" not in hook and "copyStringToClipboard" not in hook
    assert js.count("hgd.toClass(loader") == 1
    assert js.index("if (!patchTables) return null;") < js.index("_ijcClip")


def test_histogram_bridge_builds_a_window_shell_without_its_frame():
    src = _hist_block()
    assert "ij.gui.HistogramWindow _ijcNew(ij.gui.HistogramPlot plot, ij.ImagePlus srcImp)" in src
    assert "newConstructorForSerialization(ij.gui.HistogramWindow.class, oc)" in src
    assert "_ijcWins = new java.util.IdentityHashMap()" in src
    # HistogramWindow.java:59-65
    for field in ("hw.srcImageID", "hw.frame", "hw.histogram", "hw.cal", "hw.stats", "hw.yMax"):
        assert field in src, field
    # HistogramPlot.java:371-381 and Functions.java:7300-7313 (showList: HistogramWindow.java:526-529)
    assert 'hpCt.getDeclaredMethod("show").insertBefore(' in src
    assert 'setProperty(\\"XValues\\", xv); setProperty(\\"YValues\\", yv);' in src
    assert "super.show();" in src
    assert 'funcs.getDeclaredMethod("tableList").insertBefore(' in src
    assert "((ij.gui.HistogramWindow)hw0).showList(); return null;" in src
    # Histogram.java:131
    assert 'getClassName() === "java.util.Vector" && m.getMethodName() === "elementAt"' in src
    assert "$0==null) $_ = null; else $_ = $proceed($$);" in src
    assert src.count("java.awt.GraphicsEnvironment.isHeadless()") == 3
    assert 'histNote = "hist=headless-ok";' in src
    assert 'histNote = "hist=FAILED " + String(e)' in src


def test_clipboard_and_histogram_bridges_are_separate_try_blocks_after_the_tables_note():
    js = ijc._DRIVER_JS
    tables = js.index('tablesNote = (patchTables ? "tables=" : "callback=") + "FAILED "')
    rm = js.index("if (job.fix_roimanager !== false) {\n                        try {")
    clip = js.index("if (job.fix_headless_clipboard !== false) {")
    hist = js.index("if (job.fix_headless_histogram !== false) {")
    assert tables < clip < hist < rm
    assert "tablesNote" not in _clip_block() and "tablesNote" not in _hist_block()
    assert "histNote" not in _clip_block() and "clipNote" not in _hist_block()


def test_skipped_notes_never_contain_failed():
    js = ijc._DRIVER_JS
    for note in ("clip=skipped", "clip=skipped-no-tables", "hist=skipped", "hist=skipped-no-tables"):
        assert f'"{note}"' in js, note
        assert "FAILED" not in note


def test_analyzer_rewrite_is_scoped_to_analyzer_not_to_ij():
    js = ijc._DRIVER_JS
    rw = js[js.index("if (job.fix_results_window !== false) {"):js.index("// Analyze>Calibrate...")]
    assert "an.instrument(new anEditor({" in rw
    assert 'm.getClassName() === "ij.IJ" && m.getMethodName() === "isResultsWindow"' in rw
    assert '$_ = ij.measure.ResultsTable._headlessTables.get(\\"Results\\")!=null;' in rw
    assert 'else $_ = $proceed($$);' in rw
    # Never the IJ class itself: MeasurementsWriter.java:21-26 would write nothing for #160.
    assert 'getDeclaredMethod("isResultsWindow")' not in js
    assert js.index("an.instrument(new anEditor({") < js.index("an.toClass(loader")
    assert "java.awt.GraphicsEnvironment.isHeadless())" in rw


def test_lut_editor_buttons_are_null_headless_in_their_own_block():
    js = ijc._DRIVER_JS
    start = js.index('if (flcl.invoke(loader, "ij.plugin.LUT_Editor") !== null) {')
    assert "if (job.fix_lut_editor !== false) {" in js
    block = js[start:js.index("// Command dialogs that reach into")]
    assert 'lutPool.get("ij.plugin.LUT_Editor")' in block
    assert 'getDeclaredMethod("run")' in block
    assert 'e.getClassName() === "java.awt.Button"' in block
    assert "if (java.awt.GraphicsEnvironment.isHeadless()) $_ = null; else $_ = $proceed($$);" in block
    assert '"if (!(java.awt.GraphicsEnvironment.isHeadless() && $0==null)) $proceed($$);"' in block
    assert ('"if (java.awt.GraphicsEnvironment.isHeadless() && $1==null) $_ = null; '
            'else $_ = $proceed($$);"' in block)
    assert block.count(".toClass(loader, LegacyInjector.class.getProtectionDomain())") == 1
    assert 'hgdNote += " lut=lut-editor-ok";' in block
    assert "FAILED-already-loaded" in block
    # The cmd= marker the command-dialog tests pin is unchanged.
    assert 'hgdNote += " cmd=channel-arranger-ok,avi-reader-ok";' in js


def test_the_honest_no_go_specs_get_no_hooks():
    js = ijc._DRIVER_JS
    assert "if (job.fix_batch_processor !== false) {" in js
    assert "ColorThresholder" not in js
    assert "REPO_ROOT" not in js


def _result(patch: str) -> dict:
    return {"rc": 0, "patch": patch, "ms": 5, "marker_errors": [], "dump_commands": True}


def test_driver_errors_accept_headless_ok_and_skipped_notes():
    base = "preinit-ok hgd=null-label-skip-ok tables=functions-getRT-ok,lifecycle-ok rm=headless-ok(5)"
    assert ijc._driver_errors(_result(base + " clip=headless-ok hist=headless-ok")) == []
    assert ijc._driver_errors(_result(base + " clip=skipped hist=skipped")) == []
    assert ijc._driver_errors(_result("preinit-ok hgd=null-label-skip-ok "
                                      "clip=skipped-no-tables hist=skipped-no-tables")) == []
    assert ijc._driver_errors(_result(base + " lut=lut-editor-ok")) == []


def test_driver_errors_flag_a_failed_clipboard_or_histogram_patch():
    for bad in ("clip=FAILED javassist.CannotCompileException: x",
                "hist=FAILED java.lang.Error: x"):
        reasons = ijc._driver_errors(_result("preinit-ok hgd=null-label-skip-ok " + bad))
        assert reasons and bad.split()[0] in reasons[0], bad


def test_spec_61_calls_table_list_without_parens():
    # Functions.java:7300-7313 (tableList) never calls interp.getParens(), so ImageJ 1.54p
    # macro syntax is `Table.list;`; `Table.list();` is refused with "Number or numeric
    # function expected" (line 6 of the spec).
    import benchmarks.macro_corpus as mc
    spec = next(m for m in mc.MACROS if m.id == "61_histogram_table_selection_qc")
    lines = [ln.strip() for ln in spec.ijm.splitlines()]
    assert "Table.list;" in lines
    assert "Table.list();" not in spec.ijm


# ----------------------------------------------------------------------------- live

def _run(args: list[str], tmp_path: pathlib.Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return subprocess.run([sys.executable, str(RUNNER), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=1800, cwd=tmp_path)


@pytest.mark.fiji_live
def test_live_core_only_canaries_pass_three_of_three_with_two_probes(tmp_path):
    out = tmp_path / "canaries.json"
    p = _run(["--core-only", "--canaries", "--out", str(out)], tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    assert "3/3 fatal canaries pass" in p.stdout
    canaries = json.loads(out.read_text(encoding="utf-8"))["canaries"]
    assert len(canaries) == 5
    assert all(c["pass"] for c in canaries)
    assert all("clip=headless-ok" in c["patch"] and "hist=headless-ok" in c["patch"]
               for c in canaries)


@pytest.mark.fiji_live
@pytest.mark.parametrize("core_only", [False, True])
def test_live_flipped_specs_match_exactly(tmp_path, core_only):
    out = tmp_path / "rows.json"
    contract = tmp_path / "contract.json"
    args = ["--only", ",".join(_FLIPPED), "--workers", "2",
            "--out", str(out), "--contract-out", str(contract)]
    p = _run((["--core-only"] if core_only else []) + args, tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert sorted(r["id"] for r in rows) == sorted(_FLIPPED)
    for r in rows:
        assert r["classification"] == "MATCH_EXACT", r["id"]
        assert "clip=headless-ok" in r["ij1_patch"], r["id"]
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []


@pytest.mark.fiji_live
@pytest.mark.parametrize("core_only", [False, True])
def test_live_spec_61_table_list_matches_exactly(tmp_path, core_only):
    spec_id = "61_histogram_table_selection_qc"
    out = tmp_path / "row61.json"
    contract = tmp_path / "contract61.json"
    args = ["--only", spec_id, "--out", str(out), "--contract-out", str(contract)]
    p = _run((["--core-only"] if core_only else []) + args, tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert [r["id"] for r in rows] == [spec_id]
    assert rows[0]["classification"] == "MATCH_EXACT"
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []
