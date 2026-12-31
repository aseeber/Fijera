"""v0.7.0 Release-Hardening Track 3 tests: `macro_to_python` semantic parity across IJ1 corpus.

Pure Layer-B / zero-Qt regression suite covering all four root causes lifted from
130/240 (54.2%) to 240/240 (100.0%) strict `spec.check()` parity:
  1. IJ1 numeric boolean stringification (`"1"`/`"0"`) and table storage (`1.0`/`0.0`)
     while keeping `File.exists` and `Overlay.hidden` Python `bool`-compatible.
  2. Persistent per-script `_MacroRuntime` / `Interpreter` / `Functions` state across
     `setColor`, `setFont`, `setLineWidth`, `draw*`, `snapshot`/`reset`,
     `saveSettings`/`restoreSettings`, `Overlay.copy`/`paste`/vector drawing,
     `run("Fill")`, and direct `Stack.getActiveChannels`.
  3. Full IJ1 builtin semantics for `setBatchMode`, 2-arg `open(path, slice)`,
     `getPixel` (1-arg linear + fractional bilinear), `getThreshold` (`-1.0` unthresholded),
     `getRawStatistics` (16-bit `histogram16`), `File.getName`/`getParent`/`getDirectory`,
     LF-preserving `File.saveString` & `print(f, ...)` without double-newlines,
     `print("[Win]", ...)` TextWindow commands, `close("*")` preserving non-image windows,
     IJ1 `split`, `Property.get`/`set`, `Roi.getCoordinates`, and C-loop final values.
  4. Stateful LUT (`color_model` + composite per-channel LUT), `Table.*` TextWindow sync,
     and `Plot.*` (`Plot.show`, `Plot.showValues`, `Plot.getValues`, `Plot.update`,
     `Plot.getLimits`, `Plot.setLogScaleX`/`Y`).
"""
from __future__ import annotations

import ast
import io
import os
import pathlib
import subprocess
import sys
from contextlib import redirect_stdout

import numpy as np
import pytest
import tifffile

from pyfiji.ext import scripting

_REPO_ROOT = str(pathlib.Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from pyfiji.ij1 import (
    analyzer,
    executer,
    macro,
    macro_builtins_array_table,
    prefs,
    roi_manager,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _isolated_ij1_state(tmp_path: pathlib.Path):
    """Isolate IJ1 global state cleanly per test (safe with and without conftest)."""
    saved_batch = macro.batch_mode
    saved_cmds = dict(executer.COMMANDS)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    WindowManager.reset()
    Interpreter.set_batch_mode(False)
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    macro_builtins_array_table.clear_named_tables()
    roi_manager.reset_statics()
    try:
        yield
    finally:
        Interpreter.set_batch_mode(False)
        macro.batch_mode = saved_batch
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_cmds)
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        macro_builtins_array_table.clear_named_tables()
        roi_manager.reset_statics()


def _exec_macro(ijm: str) -> tuple[str, dict[str, object], str]:
    py_code = scripting.macro_to_python(ijm)
    ast.parse(py_code)
    ns: dict[str, object] = {}
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(py_code, "<v070-transpiler>", "exec"), ns)
    return py_code, ns, buf.getvalue()


# ---------------------------------------------------------------------------
# Root Cause #1: IJ1 boolean ("1"/"0") stringification & numeric table storage
# ---------------------------------------------------------------------------


def test_root_cause_1_boolean_stringification_and_table_storage(tmp_path: pathlib.Path) -> None:
    sample = tmp_path / "present.txt"
    sample.write_text("hi", encoding="utf-8")
    p_present = str(sample).replace("\\", "/")
    p_missing = str(tmp_path / "missing.txt").replace("\\", "/")
    p_dir = str(tmp_path).replace("\\", "/")
    p_out = str(tmp_path / "flag_out.txt").replace("\\", "/")

    ijm = f'''
newImage("bool_test", "8-bit black", 16, 16, 1);
makeRectangle(2, 2, 6, 6);
Overlay.addSelection;
Overlay.hide;

fOk = File.exists("{p_present}");
fNo = File.exists("{p_missing}");
isDir = File.isDirectory("{p_dir}");
ovHid = Overlay.hidden;
isArea = is("area");
exprTrue = (5 > 3);
exprFalse = (2 > 9);

Table.create("BoolTbl");
Table.set("FlagTrue", 0, fOk, "BoolTbl");
Table.set("FlagFalse", 0, fNo, "BoolTbl");
colOk = Table.columnExists("FlagTrue", "BoolTbl");
colNo = Table.columnExists("NoSuchCol", "BoolTbl");
tVal1 = Table.get("FlagTrue", 0, "BoolTbl");
tVal0 = Table.get("FlagFalse", 0, "BoolTbl");

joined = String.join(newArray(fOk, fNo, exprTrue, exprFalse), ",");
File.saveString(fOk, "{p_out}");
print("METRIC f_ok=" + fOk);
print("METRIC f_no=" + fNo);
print("METRIC is_dir=" + isDir);
print("METRIC ov_hid=" + ovHid);
print("METRIC is_area=" + isArea);
print("METRIC col_ok=" + colOk);
print("METRIC col_no=" + colNo);
print("METRIC expr_t=" + exprTrue);
print("METRIC expr_f=" + exprFalse);
print(fOk);
close();
'''
    py_code, ns, stdout = _exec_macro(ijm)

    # Backward-compatible Python bool identity preserved
    assert ns["fOk"] is True
    assert ns["fNo"] is False
    assert ns["ovHid"] is True
    assert "print(" in py_code

    # IJ1 numeric "1"/"0" in concatenation, print(), String.join(), File.saveString(), Table.set()
    lines = stdout.splitlines()
    assert "METRIC f_ok=1" in lines
    assert "METRIC f_no=0" in lines
    assert "METRIC is_dir=1" in lines
    assert "METRIC ov_hid=1" in lines
    assert "METRIC is_area=1" in lines
    assert "METRIC col_ok=1" in lines
    assert "METRIC col_no=0" in lines
    assert "METRIC expr_t=1" in lines
    assert "METRIC expr_f=0" in lines
    assert lines[-1] == "1"
    assert ns["joined"] == "1,0,1,0"
    assert (tmp_path / "flag_out.txt").read_text(encoding="utf-8") == "1"
    assert ns["tVal1"] == pytest.approx(1.0)
    assert ns["tVal0"] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# Root Cause #2: Persistent per-script Interpreter/Functions state & Stack active channels
# ---------------------------------------------------------------------------


def test_root_cause_2_persistent_state_drawing_settings_overlay_and_isolation() -> None:
    ijm = '''
setForegroundColor(10, 20, 30);
fgBefore = getValue("rgb.foreground");
saveSettings();
setForegroundColor(200, 100, 50);
fgDuring = getValue("rgb.foreground");
restoreSettings();
fgAfter = getValue("rgb.foreground");

newImage("draw16", "16-bit black", 16, 16, 1);
setColor(1234);
makeRectangle(2, 2, 6, 6);
run("Fill");
fill16 = getPixel(4, 4);
close();

newImage("canvas", "8-bit black", 32, 32, 1);
snapshot();
setLineWidth(2);
setColor(200);
drawLine(2, 2, 20, 2);
moveTo(2, 8);
lineTo(20, 8);
fillRect(10, 14, 8, 8);
pxLine = getPixel(10, 2);
pxMove = getPixel(10, 8);
pxRect = getPixel(12, 16);
reset();
pxReset = getPixel(12, 16);

setFont("SansSerif", 12, "antialiased");
setColor("white");
drawString("HI", 4, 20);
getStatistics(aStr, meanStr);
close();

newImage("ov_src", "8-bit black", 48, 48, 1);
setColor("cyan");
setLineWidth(2);
Overlay.moveTo(2, 2);
Overlay.lineTo(14, 14);
Overlay.drawLine(2, 14, 14, 2);
Overlay.add();
Overlay.drawRect(4, 4, 12, 12);
Overlay.show();
vecCount = Overlay.size;
Overlay.copy;
close();

newImage("ov_dst", "8-bit black", 48, 48, 1);
Overlay.paste;
pastedCount = Overlay.size;
close();

newImage("ch1", "8-bit white", 16, 16, 1);
newImage("ch2", "8-bit white", 16, 16, 1);
newImage("ch3", "8-bit white", 16, 16, 1);
run("Merge Channels...", "c1=ch1 c2=ch2 c3=ch3 create");
Stack.getActiveChannels(act0);
Stack.setActiveChannels("101");
Stack.getActiveChannels(act101);
Stack.toggleChannel(2);
Stack.getActiveChannels(act111);
close("*");
'''
    _, ns, _ = _exec_macro(ijm)

    assert ns["fgBefore"] == pytest.approx(0x0A141E)
    assert ns["fgDuring"] == pytest.approx(0xC86432)
    assert ns["fgAfter"] == pytest.approx(0x0A141E)
    assert ns["fill16"] == 1234
    assert (ns["pxLine"], ns["pxMove"], ns["pxRect"]) == (200, 200, 200)
    assert ns["pxReset"] == 0
    assert float(ns["meanStr"]) > 0.0
    assert ns["vecCount"] == 2
    assert ns["pastedCount"] == 2
    assert (ns["act0"], ns["act101"], ns["act111"]) == ("11100000", "10100000", "11100000")

    # Cross-script isolation: a second script starts with a fresh `_MacroRuntime`
    with pytest.raises(MacroError) as exc_info:
        _exec_macro("restoreSettings();")
    assert "saveSettings" in exc_info.value.detail()


# ---------------------------------------------------------------------------
# Root Cause #3: Builtin semantics (setBatchMode, open(p,n), getPixel, getThreshold,
#                getRawStatistics 16-bit, File paths/saveString, print/split/for-else)
# ---------------------------------------------------------------------------


def test_root_cause_3_builtins_batch_open_getpixel_threshold_hist_paths_and_files(
    tmp_path: pathlib.Path,
) -> None:
    # 3-slice 16-bit TIFF stack with distinct slice means (100, 400, 900)
    stack_path = tmp_path / "stack3.tif"
    stk = np.stack(
        [
            np.full((16, 16), 100, dtype=np.uint16),
            np.full((16, 16), 400, dtype=np.uint16),
            np.full((16, 16), 900, dtype=np.uint16),
        ],
        axis=0,
    )
    tifffile.imwrite(stack_path, stk, photometric="minisblack")
    stack_str = str(stack_path).replace("\\", "/")
    meta_str = str(tmp_path / "meta.txt").replace("\\", "/")
    tsv_str = str(tmp_path / "stream.tsv").replace("\\", "/")

    ijm = f'''
setBatchMode(true);
inBatch = is("Batch Mode");

open("{stack_str}", 2);
s2n = nSlices;
getStatistics(a2, m2);
getThreshold(uLo, uHi);
getRawStatistics(nPix, rMean, rMin, rMax, rStd, hist16);
h16Len = hist16.length;
h16Bin400 = hist16[400];
close();

newImage("gp8", "8-bit black", 16, 16, 1);
for (y = 0; y < 16; y++) {{
    for (x = 0; x < 16; x++) {{
        setPixel(x, y, x * 10 + y * 4);
    }}
}}
pInt = getPixel(3, 2);
pLin = getPixel(2 * 16 + 3);
pFrac = getPixel(3.5, 2.5);
close();

newImage("gp32", "32-bit black", 8, 8, 1);
setPixel(2, 1, 12.75);
p32Lin = getPixel(1 * 8 + 2);
p32Frac = getPixel(1.5, 1.0);
close();

dirParent = File.getDirectory("/exp/run01/");
trailName = File.getName("/archive/batch_07/fov_03/");
winStem = File.getNameWithoutExtension("C:\\\\Lab\\\\Exp_02\\\\ctrl_01.nd2");
winParent = File.getName(File.getParent("C:\\\\Lab\\\\Exp_02\\\\ctrl_01.nd2"));

File.saveString("ALPHA\\n", "{meta_str}");
metaBytes = File.length("{meta_str}");

f = File.open("{tsv_str}");
print(f, "A\\tB\\n");
print(f, "1\\t2\\n");
print(f, "3\\t4");
File.close(f);
raw = File.openAsRawString("{tsv_str}");
rawLines = split(raw, "\\n");
nRawLines = rawLines.length;

// C-loop final value even when `max` is shadowed by getStatistics(..., max)
newImage("shadow_max", "8-bit black", 8, 8, 1);
getStatistics(sa, sm, min, max);
for (row = 0; row < 3; row++) {{
    sm = row;
}}
finalRow = row;
close();

setBatchMode(false);
outBatch = is("Batch Mode");
'''
    py_code, ns, _ = _exec_macro(ijm)

    assert "# setBatchMode(" in py_code
    assert ns["inBatch"] is True
    assert ns["outBatch"] is False
    assert ns["s2n"] == 1
    assert ns["m2"] == pytest.approx(400.0)
    assert (ns["uLo"], ns["uHi"]) == (-1.0, -1.0)
    assert ns["h16Len"] == 401
    assert ns["h16Bin400"] == 256
    assert ns["pInt"] == 38
    assert ns["pLin"] == 38
    assert ns["pFrac"] == pytest.approx(45.0, abs=1e-4)
    assert ns["p32Lin"] == pytest.approx(12.75, abs=1e-5)
    assert ns["p32Frac"] == pytest.approx(6.375, abs=1e-5)
    assert ns["dirParent"] == "/exp/"
    assert ns["trailName"] == "fov_03"
    assert ns["winStem"] == "ctrl_01"
    assert ns["winParent"] == "Exp_02"
    assert ns["metaBytes"] == 6  # LF verbatim, no CRLF expansion
    assert ns["nRawLines"] == 3  # no double-newlines, IJ1 split drops trailing empty
    assert ns["finalRow"] == 3


# ---------------------------------------------------------------------------
# Root Cause #4: LUT (color_model + CompositeImage), Table TextWindow sync, Plot.*
# ---------------------------------------------------------------------------


def test_root_cause_4_lut_table_window_and_plot_lifecycle() -> None:
    from benchmarks.macro_corpus import ensure_headless_pyfiji, isolated_pyfiji_runtime

    with isolated_pyfiji_runtime():
        ensure_headless_pyfiji()
        ijm = '''
setBatchMode(true);
newImage("lut_comp", "8-bit ramp", 16, 16, 2);
Stack.setDimensions(2, 1, 1);
run("Make Composite", "display=Composite");
Stack.setChannel(1);
nr = newArray(256);
ng = newArray(256);
nb = newArray(256);
for (i = 0; i < 256; i++) {
    nr[i] = 0;
    ng[i] = floor(i / 2);
    nb[i] = i;
}
setLut(nr, ng, nb);
getLut(rr, gg, bb);
r200 = rr[200];
g200 = gg[200];
b200 = bb[200];
close();

Table.create("QC_Report");
for (k = 0; k < 3; k++) {
    Table.set("Val", k, (k + 1) * 10);
}
Table.applyMacro("Flag = 0; if (Val > 15) Flag = 1;");
tblSize = Table.size("QC_Report");
flag2 = Table.get("Flag", 2, "QC_Report");

xs = newArray(0, 1, 2, 3);
ys = newArray(10, 30, 50, 70);
Table.showArrays("ArrTbl", xs, ys);
arrRows = Table.size("ArrTbl");

Plot.create("P1", "X", "Y", xs, ys);
Plot.show();
run("Clear Results");
Plot.showValues();
rtPlotRows = nResults;
Plot.getValues(gx, gy);
gLen = gx.length;
Plot.getLimits(lx0, lx1, ly0, ly1);

xs2 = newArray(0, 1);
ys2 = newArray(5, 95);
Plot.create("P1", "X", "Y", xs2, ys2);
Plot.update();
Plot.getValues(ux, uy);
uLen = ux.length;
uY1 = uy[1];
close("*");
'''
        _, ns, _ = _exec_macro(ijm)

        assert (ns["r200"], ns["g200"], ns["b200"]) == (0, 100, 200)
        assert ns["tblSize"] == 3
        assert ns["flag2"] == pytest.approx(1.0)
        assert ns["arrRows"] == 4
        assert ns["rtPlotRows"] == 4
        assert ns["gLen"] == 4
        assert float(ns["ly1"]) >= 70.0
        assert ns["uLen"] == 2
        assert ns["uY1"] == pytest.approx(95.0)


# ---------------------------------------------------------------------------
# Corpus strict `spec.check()` parity tests (fast curated slice + full 240 floor)
# ---------------------------------------------------------------------------


def _run_transpiled_spec(spec, workdir: pathlib.Path) -> tuple[bool, str]:
    from benchmarks.macro_corpus import (
        _LOG_CAPTURE,
        _MACRO_ERRORS,
        MacroRunResult,
        parse_metrics,
        reset_pyfiji_state,
    )
    from pyfiji.ij1 import functions as fn_mod, menus, open_dialog, opener, plot_window

    orig_cmds = set(executer.COMMANDS.keys())
    orig_plugin_reg = dict(getattr(IJ, "_plugin_registry", {}))
    orig_plugins_path = menus._plugins_path
    orig_macros_path = menus._macros_path
    orig_caps_listener = fn_mod.caps_lock_listener
    orig_multi_listener = open_dialog.open_multiple_listener
    orig_pw_show = plot_window.show_listener
    orig_pw_copy = plot_window.copy_text_listener
    with opener._REGISTRY_LOCK:
        orig_extra_readers = list(opener._EXTRA_READERS)
    try:
        spec.setup(workdir)
        src = spec.ijm.replace("{WORKDIR}", str(workdir).replace("\\", "/"))
        reset_pyfiji_state()
        py_code = scripting.macro_to_python(src)
        ast.parse(py_code)
        buf = io.StringIO()
        exc_err: str | None = None
        try:
            with redirect_stdout(buf):
                exec(compile(py_code, f"<{spec.id}>", "exec"), {})
        except Exception as exc:
            exc_err = f"{type(exc).__name__}: {exc}"
        logs = buf.getvalue().splitlines() + list(_LOG_CAPTURE)
        errors = list(_MACRO_ERRORS)
        if exc_err is not None and exc_err not in errors:
            errors.append(exc_err)
        if errors:
            return False, f"exec error: {errors[0][:160]}"
        res = MacroRunResult(
            macro_id=spec.id,
            category=spec.category,
            title=spec.title,
            passed=False,
            detail="",
            wall_ms=0.0,
            peak_kb=None,
            metrics=parse_metrics(logs),
            logs=logs,
            errors=errors,
            workdir=workdir,
        )
        return spec.check(res)
    finally:
        for k in list(executer.COMMANDS.keys()):
            if k not in orig_cmds:
                executer.COMMANDS.pop(k, None)
        if hasattr(IJ, "_plugin_registry"):
            IJ._plugin_registry = orig_plugin_reg
        menus._plugins_path = orig_plugins_path
        menus._macros_path = orig_macros_path
        fn_mod.caps_lock_listener = orig_caps_listener
        open_dialog.open_multiple_listener = orig_multi_listener
        plot_window.show_listener = orig_pw_show
        plot_window.copy_text_listener = orig_pw_copy
        with opener._REGISTRY_LOCK:
            opener._EXTRA_READERS[:] = orig_extra_readers
        scripting.unregister_python_extensions()
        if "pyfiji.ext.pipeline" in sys.modules:
            sys.modules["pyfiji.ext.pipeline"].clear_custom_steps()


def test_corpus_fixed_categories_strict_check_parity(tmp_path: pathlib.Path) -> None:
    """Fast CI slice: 37 previously-failing & edge-case specs across all 4 root causes pass 100%."""
    from benchmarks.macro_corpus import MACROS, ensure_headless_pyfiji, isolated_pyfiji_runtime

    target_prefixes = (
        "07_", "15_", "24_", "27_", "32_", "39_", "40_", "42_", "50_",
        "53_", "56_", "58_", "59_", "65_", "71_", "73_", "74_", "75_",
        "82_", "84_", "87_", "88_", "96_", "102_", "106_", "115_", "124_",
        "128_", "129_", "133_", "139_", "150_", "154_", "164_", "166_",
        "167_", "190_", "193_",
    )
    specs = [s for s in MACROS if any(s.id.startswith(p) for p in target_prefixes)]
    assert len(specs) == len(target_prefixes)

    failures: list[str] = []
    with isolated_pyfiji_runtime():
        ensure_headless_pyfiji()
        for spec in specs:
            wd = tmp_path / spec.id
            wd.mkdir()
            ok, detail = _run_transpiled_spec(spec, wd)
            if not ok:
                failures.append(f"{spec.id}: {detail}")
    assert failures == [], f"Fixed-category regressions ({len(failures)}):\n" + "\n".join(failures)


@pytest.mark.slow
def test_corpus_all_240_strict_check_parity_floor(tmp_path: pathlib.Path) -> None:
    """Full 240-macro corpus strict `spec.check()` parity floor (>= 216/240; target 240/240)."""
    from benchmarks.macro_corpus import MACROS, ensure_headless_pyfiji, isolated_pyfiji_runtime

    passed = 0
    failures: list[str] = []
    with isolated_pyfiji_runtime():
        ensure_headless_pyfiji()
        for spec in MACROS:
            wd = tmp_path / spec.id
            wd.mkdir()
            ok, detail = _run_transpiled_spec(spec, wd)
            if ok:
                passed += 1
            else:
                failures.append(f"{spec.id}: {detail}")
    assert passed >= 216, f"Only {passed}/{len(MACROS)} passed strict spec.check():\n" + "\n".join(failures[:20])
    assert passed == len(MACROS), f"Expected 240/240 parity, got {passed}/{len(MACROS)}:\n" + "\n".join(failures)


# ---------------------------------------------------------------------------
# Zero-Qt Layer-B isolation guard
# ---------------------------------------------------------------------------


def test_transpiler_v070_zero_qt_subprocess() -> None:
    """`macro_to_python` and `_MacroRuntime` execute cleanly with PySide6 blocked."""
    code = (
        "import ast, io, sys\n"
        "from contextlib import redirect_stdout\n"
        "sys.modules['PySide6'] = None\n"
        "from pyfiji.ext import scripting\n"
        "ijm = (\n"
        "    'setBatchMode(true);\\n'\n"
        "    'newImage(\"qt0\", \"8-bit black\", 16, 16, 1);\\n'\n"
        "    'setColor(150);\\n'\n"
        "    'makeRectangle(2, 2, 6, 6);\\n'\n"
        "    'run(\"Fill\");\\n'\n"
        "    'v = getPixel(4, 4);\\n'\n"
        "    'getThreshold(lo, hi);\\n'\n"
        "    'print(\"v=\" + v + \" b=\" + is(\"Batch Mode\") + \" lo=\" + lo);\\n'\n"
        "    'close();\\n'\n"
        "    'setBatchMode(false);\\n'\n"
        ")\n"
        "py_code = scripting.macro_to_python(ijm)\n"
        "ast.parse(py_code)\n"
        "buf = io.StringIO()\n"
        "with redirect_stdout(buf):\n"
        "    exec(compile(py_code, '<qt0>', 'exec'), {})\n"
        "assert buf.getvalue().strip() == 'v=150 b=1 lo=-1.0', repr(buf.getvalue())\n"
        "assert not any(k == 'PySide6' or k.startswith('PySide6.') for k in sys.modules if sys.modules[k] is not None)\n"
    )
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
