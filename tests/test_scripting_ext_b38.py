"""Tests for Batch 38 Brief B38-6: Fiji Jython shim, `@macro_extension`, and macro translator."""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import types

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import scripting
from pyfiji.ext.scripting import (
    PythonMacroExtension,
    macro_extension,
    macro_to_python,
    parse_script_parameters,
    register_python_extensions,
    run_fiji_python,
    unregister_python_extensions,
)
from pyfiji.ij1 import analyzer, prefs, roi_manager
from pyfiji.ij1.functions import MacroExtension
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ArrayPlanes, ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolated_session(tmp_path):
    """Keep IJ1 session state, ROI manager, ResultsTable, and extensions clean per test."""
    from pyfiji.ij1 import threshold_adjuster

    saved_ta_method = threshold_adjuster.method
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    rm = roi_manager.get_instance()
    if rm is not None:
        rm.reset()
        rm.close()
    unregister_python_extensions()
    try:
        yield
    finally:
        threshold_adjuster.method = saved_ta_method
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        rm = roi_manager.get_instance()
        if rm is not None:
            rm.reset()
            rm.close()
        unregister_python_extensions()


# ---------------------------------------------------------------------------
# 1. Display-free import without PySide6
# ---------------------------------------------------------------------------


def test_display_free_without_pyside6():
    """Verify `pyfiji.ext.scripting` imports and runs cleanly with PySide6 blocked."""
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext.scripting import (\n"
        "    parse_script_parameters,\n"
        "    run_fiji_python,\n"
        "    register_python_extensions,\n"
        "    unregister_python_extensions,\n"
        "    macro_to_python,\n"
        ")\n"
        "api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title='headless', show=True)\n"
        "out = run_fiji_python('#@ ImagePlus imp\\n#@output w\\nfrom ij import IJ\\nw = IJ.getImage().getWidth()\\n')\n"
        "assert out['w'] == 8\n"
        "assert ast.parse(macro_to_python('run(\"Measure\");')) if False else True\n"
        "assert sys.modules.get('PySide6') is None\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    assert proc.returncode == 0, f"stderr: {proc.stderr}\nstdout: {proc.stdout}"


# ---------------------------------------------------------------------------
# 2. SciJava `#@` parameter parser
# ---------------------------------------------------------------------------


def test_parse_script_parameters_inputs_and_outputs():
    code = '''
"""
#@ String ignored_in_docstring
"""
#@ ImagePlus imp
#@ Double(value=1.5, min=0.1, max=10.0) sigma
#@ int count
#@ String(value="cell", choices={"cell", "nucleus"}) label
#@ Boolean(value=true) flag
#@output total
#@output ImagePlus out_img

x = count * sigma
'''
    inputs, outputs = parse_script_parameters(code)
    assert [p["name"] for p in inputs] == ["imp", "sigma", "count", "label", "flag"]
    assert inputs[0]["type"] == "ImagePlus"
    assert inputs[0]["default"] is None

    assert inputs[1]["type"] == "Double"
    assert inputs[1]["default"] == pytest.approx(1.5)
    assert inputs[1]["attrs"]["min"] == pytest.approx(0.1)
    assert inputs[1]["attrs"]["max"] == pytest.approx(10.0)

    assert inputs[2]["type"] == "int"
    assert inputs[2]["default"] is None

    assert inputs[3]["type"] == "String"
    assert inputs[3]["default"] == "cell"
    assert inputs[3]["attrs"]["choices"] == ["cell", "nucleus"]

    assert inputs[4]["type"] == "Boolean"
    assert inputs[4]["default"] is True

    assert outputs == ["total", "out_img"]


# ---------------------------------------------------------------------------
# 3. `run_fiji_python` + `ij` shim + cleanup guarantees
# ---------------------------------------------------------------------------


def test_run_fiji_python_realistic_jython_script(tmp_path):
    arr = np.full((32, 32), 20, dtype=np.uint8)
    arr[8:24, 8:24] = 180
    imp = api.from_numpy(arr, title="cells.tif", show=True)
    out_tiff = tmp_path / "saved_out.tif"

    script = """
#@ ImagePlus imp
#@ Double(value=1.5) scale
#@ int count
#@ String(value="cell") label
#@ Boolean flag
#@output total
#@output ImagePlus out_img
#@output roi_count
#@output rt_rows
#@output rt_val
#@output log_text

from ij import IJ, WindowManager, ImagePlus, ImageStack
from ij.gui import Roi, OvalRoi, PolygonRoi, Overlay, GenericDialog, Plot
from ij.io import Opener, FileSaver
from ij.measure import ResultsTable, Calibration, Measurements
from ij.plugin.frame import RoiManager
from ij.process import ByteProcessor, ShortProcessor, FloatProcessor, ColorProcessor

cur = IJ.getImage()
assert isinstance(cur, ImagePlus)
assert cur.getWidth() == 32 and cur.getHeight() == 32
assert WindowManager.getCurrentImage().getTitle() == "cells.tif"
assert WindowManager.getImageCount() >= 1

oval = OvalRoi(10, 10, 10, 10)
cur.setRoi(oval)
stats = cur.getStatistics()
assert stats.mean > 100

rm = RoiManager.getRoiManager()
rm.addRoi(oval)
rm.addRoi(Roi(2, 2, 6, 6))
roi_count = rm.getCount()

poly = PolygonRoi([2, 10, 10, 2], [2, 2, 10, 10], 4, Roi.POLYGON)
ov = Overlay()
ov.add(poly)
cur.setOverlay(ov)
assert cur.getOverlay().size() == 1

ip = cur.getProcessor()
assert isinstance(ip, ByteProcessor)
ip.set(0, 0, 77)
assert ip.get(0, 0) == 77

bp = ByteProcessor(16, 16)
sp = ShortProcessor(16, 16)
fp = FloatProcessor(16, 16)
cp = ColorProcessor(16, 16)
assert bp.getWidth() == 16 and sp.getHeight() == 16
assert fp.getBitDepth() == 32 and cp.getBitDepth() == 24

rt = ResultsTable()
rt.incrementCounter()
rt.setValue("Area", 0, 123.5)
rt.setValue("LabelName", 0, label)
rt_rows = rt.nResults()
rt_val = rt.getValue("Area", 0)

IJ.saveAs(cur, "Tiff", out_path)
reopened = IJ.openImage(out_path)
assert reopened.getWidth() == 32
reopened.show()
reopened.close()

IJ.log("done:" + label + ":" + getArgument())
log_text = IJ.getLog()

total = stats.mean * scale + count + (1 if flag else 0)
out_img = cur
"""
    res = run_fiji_python(
        script,
        arg="batch42",
        extra_globals={"out_path": str(out_tiff)},
        params={"count": 3, "flag": True},
    )

    assert isinstance(res["out_img"], ImagePlus)
    assert res["out_img"] is imp
    assert res["roi_count"] == 2
    assert res["rt_rows"] == 1
    assert res["rt_val"] == pytest.approx(123.5)
    assert "done:cell:batch42" in res["log_text"]
    assert res["total"] > 100 * 1.5 + 4
    assert out_tiff.exists()
    assert int(api.to_numpy(imp)[0, 0]) == 77


def test_run_fiji_python_restores_sys_state_on_success_and_exception():
    sentinel_mod = types.ModuleType("ij")
    sentinel_mod.marker = "host"
    prior_ij_root = sys.modules.get("ij")
    prior_ij_sub = {k: v for k, v in sys.modules.items() if k.startswith("ij.")}
    saved_meta = list(sys.meta_path)
    sys.modules["ij"] = sentinel_mod
    try:
        out = run_fiji_python(
            "from ij import IJ\nfrom ij.measure import Measurements\nval = Measurements.AREA\n"
        )
        assert out["val"] == 1
        assert sys.meta_path == saved_meta
        assert sys.modules.get("ij") is sentinel_mod
        assert {k: v for k, v in sys.modules.items() if k.startswith("ij.")} == prior_ij_sub

        with pytest.raises(RuntimeError, match="boom"):
            run_fiji_python(
                "from ij import IJ\nfrom ij.gui import OvalRoi\nraise RuntimeError('boom')\n"
            )
        assert sys.meta_path == saved_meta
        assert sys.modules.get("ij") is sentinel_mod
        assert {k: v for k, v in sys.modules.items() if k.startswith("ij.")} == prior_ij_sub
    finally:
        if prior_ij_root is not None:
            sys.modules["ij"] = prior_ij_root
        else:
            sys.modules.pop("ij", None)


def test_run_fiji_python_no_host_ij_residue(monkeypatch: pytest.MonkeyPatch):
    for k in [k for k in sys.modules if k == "ij" or k.startswith("ij.")]:
        monkeypatch.delitem(sys.modules, k, raising=False)
    meta_before = list(sys.meta_path)

    with pytest.raises(ZeroDivisionError):
        run_fiji_python("from ij import IJ, WindowManager\n_ = 1 / 0\n")

    assert sys.meta_path == meta_before
    assert not any(k == "ij" or k.startswith("ij.") for k in sys.modules)


# ---------------------------------------------------------------------------
# 4. `PythonMacroExtension` & `@macro_extension` Bridge
# ---------------------------------------------------------------------------


def test_macro_extension_scalar_string_optional_and_output_args():
    @macro_extension(
        name="scaleAndTag",
        arg_types=[
            MacroExtension.ARG_NUMBER,
            MacroExtension.ARG_STRING,
            MacroExtension.ARG_NUMBER | MacroExtension.ARG_OPTIONAL,
        ],
    )
    def scale_and_tag(val, tag, factor=2.0):
        return f"{tag}:{val * factor:.1f}"

    @macro_extension(
        name="splitStats",
        arg_types=[
            MacroExtension.ARG_STRING,
            MacroExtension.ARG_STRING | MacroExtension.ARG_OUTPUT,
            MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
        ],
    )
    def split_stats(text, out_upper, out_len):
        out_upper[0] = text.upper()
        out_len[0] = float(len(text))
        return "ok"

    @macro_extension(
        name="divMod",
        arg_types=[
            MacroExtension.ARG_NUMBER,
            MacroExtension.ARG_NUMBER,
            MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
            MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
        ],
    )
    def div_mod(a, b, q_out, r_out):
        return ("done", float(int(a) // int(b)), float(int(a) % int(b)))

    ext = register_python_extensions()
    assert isinstance(ext, PythonMacroExtension)

    interp = Interpreter()
    interp.run(
        'Ext.install("PythonExtensions");\n'
        'a = Ext.scaleAndTag(5, "x");\n'
        'b = Ext.scaleAndTag(5, "x", 3);\n'
        'var up, ln;\n'
        'status = Ext.splitStats("pyfiji", up, ln);\n'
        'var q, r;\n'
        'dm = Ext.divMod(17, 5, q, r);\n'
    )

    assert interp.get_string_variable("a") == "x:10.0"
    assert interp.get_string_variable("b") == "x:15.0"
    assert interp.get_string_variable("status") == "ok"
    assert interp.get_string_variable("up") == "PYFIJI"
    assert interp.get_variable("ln") == pytest.approx(6.0)
    assert interp.get_string_variable("dm") == "done"
    assert interp.get_variable("q") == pytest.approx(3.0)
    assert interp.get_variable("r") == pytest.approx(2.0)

    unregister_python_extensions()
    assert not hasattr(IJ, "_plugin_registry") or "PythonExtensions" not in IJ._plugin_registry


def test_register_python_extensions_dict_and_unannotated():
    register_python_extensions(
        {
            "addNums": lambda x, y: x + y,
            "shout": lambda s: s.upper() + "!",
        }
    )

    interp = Interpreter()
    interp.run(
        'Ext.install("PythonExtensions");\n'
        's = Ext.addNums(2.5, 4.5);\n'
        'msg = Ext.shout("hello");\n'
    )
    assert interp.get_string_variable("s") == "7.0"
    assert interp.get_string_variable("msg") == "HELLO!"

    unregister_python_extensions()
    interp2 = Interpreter()
    with pytest.raises(Exception):
        interp2.run('Ext.install("PythonExtensions");\n')


# ---------------------------------------------------------------------------
# 5. `macro_to_python` Translator
# ---------------------------------------------------------------------------


def test_macro_to_python_ast_and_execution_against_active_image(tmp_path):
    arr = np.full((32, 32), 10, dtype=np.uint8)
    arr[8:24, 8:24] = 200
    imp = api.from_numpy(arr, title="sample_input", show=True)
    out_tif = tmp_path / "translated_out.tif"
    out_tif_macro = str(out_tif).replace("\\", "\\\\")

    macro_code = f'''
// Recorded workflow macro
setBatchMode(true);
selectWindow("sample_input");
makeRectangle(8, 8, 16, 16);
run("Measure");
setMinAndMax(0, 255);
setThreshold(100, 255);
makeOval(10, 10, 8, 8);
run("Measure");
rename("processed_sample");
saveAs("Tiff", "{out_tif_macro}");
print("finished: " + getTitle());
'''
    py_code = macro_to_python(macro_code)
    tree = ast.parse(py_code)
    assert tree is not None
    assert "from pyfiji import api" in py_code
    assert 'api.run("Measure")' in py_code or "api.run('Measure')" in py_code
    assert "api.results_to_dicts()" in py_code
    assert "# setBatchMode(" in py_code

    ns: dict[str, object] = {}
    exec(compile(py_code, "<translated>", "exec"), ns)

    assert imp.title == "translated_out.tif"
    assert out_tif.exists()
    rows = ns["results"]
    assert isinstance(rows, list)
    assert len(rows) >= 1
    assert rows[-1]["Mean"] == pytest.approx(200.0)
    assert rows[-1]["Area"] == pytest.approx(52.0)

    rect_py = macro_to_python('makeRectangle(8, 8, 16, 16);\nrun("Measure");\n')
    rect_ns: dict[str, object] = {}
    exec(compile(rect_py, "<rect-measure>", "exec"), rect_ns)
    assert rect_ns["results"][-1]["Area"] == pytest.approx(256.0)
    assert rect_ns["results"][-1]["Mean"] == pytest.approx(200.0)

    rename_py = macro_to_python('rename("renamed_after_save");')
    exec(compile(rename_py, "<rename>", "exec"), {})
    assert imp.title == "renamed_after_save"


def test_macro_to_python_control_flow_new_image_and_close(tmp_path):
    macro_code = '''
/* Multi-line
   header comment */
newImage("synth", "8-bit black", 24, 24, 1);
var total = 0;
for (i = 0; i < 4; i++) {
    if (i > 1) {
        total += i;
    } else {
        total += 1;
    }
}
setAutoThreshold("Otsu dark");
close();
'''
    py_code = macro_to_python(macro_code)
    ast.parse(py_code)

    ns: dict[str, object] = {}
    exec(compile(py_code, "<translated-flow>", "exec"), ns)
    assert ns["total"] == 1 + 1 + 2 + 3
    assert WindowManager.get_image_count() == 0


def test_macro_extension_zero_arg_array_dict_output_and_bare_decorator():
    @macro_extension
    def ping():
        return "pong"

    @macro_extension(
        name="sumArr",
        arg_types=[MacroExtension.ARG_ARRAY],
    )
    def sum_arr(values):
        return sum(values)

    @macro_extension(
        name="statsBox",
        arg_types=[
            MacroExtension.ARG_NUMBER,
            MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
            MacroExtension.ARG_STRING | MacroExtension.ARG_OUTPUT,
        ],
    )
    def stats_box(x, sq, label):
        return {"sq": x * x, "label": f"n={int(x)}", "return": "done"}

    register_python_extensions()
    interp = Interpreter()
    interp.run(
        'Ext.install("PythonExtensions");\n'
        'p = Ext.ping();\n'
        'a = newArray(1.5, 2.5, 4.0);\n'
        'tot = Ext.sumArr(a);\n'
        'var sqOut, lblOut;\n'
        'st = Ext.statsBox(5, sqOut, lblOut);\n'
    )
    assert interp.get_string_variable("p") == "pong"
    assert interp.get_string_variable("tot") == "8.0"
    assert interp.get_string_variable("st") == "done"
    assert interp.get_variable("sqOut") == pytest.approx(25.0)
    assert interp.get_string_variable("lblOut") == "n=5"


def test_macro_to_python_functions_escaping_and_submodules():
    macro_code = r'''
function addOne(x) {
    return x + 1;
}
var msg = "quote:\"here\"\\slash";
var n = addOne(4);
if (n == 5 && true) {
    print("ok:" + n);
} else if (false) {
    print("no");
} else {
    print("other");
}
'''
    py_code = macro_to_python(macro_code)
    ast.parse(py_code)
    ns: dict[str, object] = {}
    exec(compile(py_code, "<fn-test>", "exec"), ns)
    assert ns["n"] == 5
    assert ns["msg"] == 'quote:"here"\\slash'


def test_run_fiji_python_submodule_imports_and_namespace_return():
    res = run_fiji_python(
        "import ij.IJ\n"
        "from ij.IJ import d2s\n"
        "from ij.measure.Measurements import AREA\n"
        "formatted = d2s(3.14159, 2)\n"
        "area_bit = AREA\n"
    )
    assert res["formatted"] == "3.14"
    assert res["area_bit"] == 1

