"""Tests for unified `run_fiji_python` on `src/ij/`, `ij` ergonomics, and expanded `macro_to_python`."""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

import ij
from ij.gui import GenericDialog, OvalRoi, Overlay, Plot, Roi
from ij.measure import ResultsTable
from ij.plugin.frame import RoiManager
from pyfiji import api
from pyfiji.ext.scripting import macro_to_python, run_fiji_python
from pyfiji.ext.virtual_stack import TiffVirtualStack, VirtualImagePlus
from pyfiji.ij1 import analyzer, executer, prefs, roi as ij1_roi, roi_manager as ij1_rm
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus as Ij1ImagePlus
from pyfiji.ij1.results_table import ResultsTable as Ij1ResultsTable
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_state(tmp_path: pathlib.Path):
    saved_commands = dict(executer.COMMANDS)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    ij1_rm.reset_statics()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        ij1_rm.reset_statics()


def test_run_fiji_python_uses_canonical_ij_without_meta_path_shadowing() -> None:
    """`run_fiji_python` executes directly against `src/ij/` without touching `sys.meta_path`."""
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    imp = api.from_numpy(arr, title="canon.tif", show=True)
    meta_before = list(sys.meta_path)

    script = """
#@ ImagePlus imp
#@ Roi box
#@ ResultsTable table
#@output imp_origin
#@output same_cls
#@output ij_version
#@output meas_area
#@output pf_all
#@output out_imp
#@output out_roi
#@output out_rt
#@output meta_unchanged

import sys
import ij
import ij.IJ
from ij.IJ import d2s
from ij.WindowManager import getImageCount
from ij.measure.Measurements import AREA
from ij.plugin.filter.PlugInFilter import DOES_ALL
from ij import IJ, ImagePlus, ImageStack, VirtualStack, CompositeImage, Prefs, WindowManager
from ij.gui import Roi, OvalRoi, GenericDialog, Plot, Overlay
from ij.io import Opener, FileSaver
from ij.measure import ResultsTable, Calibration, Measurements
from ij.process import ByteProcessor, Blitter
from ij.plugin import Duplicator, ZProjector
from ij.plugin.frame import RoiManager
from ij.plugin.filter import ParticleAnalyzer, GaussianBlur

imp_origin = ij.__file__
same_cls = isinstance(imp, ImagePlus) and isinstance(box, Roi) and isinstance(table, ResultsTable)
ij_version = d2s(1.234, 2) + ":" + str(getImageCount())
meas_area = AREA
pf_all = DOES_ALL
meta_unchanged = [type(f).__name__ for f in sys.meta_path]

dup = Duplicator().run(imp)
assert isinstance(dup, ImagePlus)
assert isinstance(dup.getProcessor(), ByteProcessor)
rm = RoiManager.getRoiManager()
rm.addRoi(box)
table.incrementCounter()
table.setValue("Val", 0, 42.5)
out_imp = imp
out_roi = box
out_rt = table
"""
    raw_roi = ij1_roi.Roi(1, 2, 4, 4)
    raw_rt = Ij1ResultsTable()
    res = run_fiji_python(
        script,
        params={"box": raw_roi, "table": raw_rt},
    )

    assert sys.meta_path == meta_before
    assert "_ShimFinder" not in res["meta_unchanged"]
    assert pathlib.Path(res["imp_origin"]).resolve() == (ROOT / "src" / "ij" / "__init__.py").resolve()
    assert res["same_cls"] is True
    assert res["ij_version"] == "1.23:1"
    assert res["meas_area"] == 1
    assert res["pf_all"] == 31
    assert isinstance(res["out_imp"], Ij1ImagePlus) and res["out_imp"] is imp
    assert isinstance(res["out_roi"], ij1_roi.Roi) and res["out_roi"] is raw_roi
    assert isinstance(res["out_rt"], Ij1ResultsTable) and res["out_rt"] is raw_rt
    assert raw_rt.get_value("Val", 0) == pytest.approx(42.5)
    # Canonical `ij.IJ` and `ij.WindowManager` attributes were restored cleanly.
    assert callable(ij.IJ.getImage)
    assert callable(ij.WindowManager.getCurrentImage)


def test_run_fiji_python_zero_qt_subprocess() -> None:
    """Running `run_fiji_python` in a fresh subprocess imports zero PySide6."""
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "import numpy as np\n"
        "from pyfiji import api\n"
        "from pyfiji.ext.scripting import run_fiji_python\n"
        "api.from_numpy(np.ones((6, 6), dtype=np.uint8), title='qt0.tif', show=True)\n"
        "out = run_fiji_python(\n"
        "    '#@ ImagePlus imp\\n#@output mean_v\\n'\n"
        "    'from ij.plugin import Duplicator\\n'\n"
        "    'from ij.measure import ResultsTable\\n'\n"
        "    'd = Duplicator().run(imp)\\n'\n"
        "    'mean_v = float(np.asarray(d).mean()) if False else d.getStatistics().mean\\n'\n"
        ")\n"
        "assert out['mean_v'] == 1.0\n"
        "assert not any(k == 'PySide6' or k.startswith('PySide6.') for k in sys.modules if sys.modules[k] is not None)\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"


def test_ij_imageplus_context_manager_and_numpy2_array(tmp_path: pathlib.Path) -> None:
    """`ij.ImagePlus` supports `with ... as imp:` and NumPy 2.0 `__array__(dtype, copy)`."""
    arr = np.arange(24, dtype=np.uint8).reshape(4, 6)
    with ij.ImagePlus("ctx", arr) as imp:
        imp.show()
        assert WindowManager.current_image is imp._inner

        view = np.asarray(imp)
        assert view.shape == (4, 6)
        assert view.dtype == np.uint8
        assert np.shares_memory(view, arr)

        no_copy_view = np.array(imp, copy=False)
        assert np.shares_memory(no_copy_view, arr)

        copied = np.array(imp, copy=True)
        assert np.array_equal(copied, arr)
        assert not np.shares_memory(copied, arr)

        f32 = np.asarray(imp, dtype=np.float32)
        assert f32.dtype == np.float32
        assert np.array_equal(f32, arr.astype(np.float32))

        with pytest.raises(ValueError):
            np.array(imp, dtype=np.float32, copy=False)

    assert WindowManager.current_image is None

    # RGB ImagePlus __array__
    rgb = np.full((3, 5, 3), 120, dtype=np.uint8)
    rgb_imp = ij.ImagePlus("rgb", rgb, rgb=True) if False else ij.ImagePlus(api.from_numpy(rgb, title="rgb", rgb=True))
    rgb_view = np.asarray(rgb_imp)
    assert rgb_view.shape == (3, 5, 3)
    assert rgb_view.dtype == np.uint8
    assert np.array_equal(rgb_view, rgb)
    with pytest.raises(ValueError):
        np.array(rgb_imp, dtype=np.float32, copy=False)

    # Virtual ImagePlus rejects copy=False, materializes on copy=None / copy=True
    tif_path = tmp_path / "virt.tif"
    assert FileSaver(api.from_numpy(arr, title="src")).save_as_tiff(str(tif_path))
    vstack = TiffVirtualStack(tif_path)
    vimp = ij.ImagePlus(VirtualImagePlus("virt.tif", vstack))
    try:
        with pytest.raises(ValueError):
            np.array(vimp, copy=False)
        mat = np.asarray(vimp)
        assert np.array_equal(mat, arr)
    finally:
        vimp.close()


def test_ij_concise_reprs() -> None:
    """`GenericDialog`, `Plot`, `Roi`, `Overlay`, `ResultsTable`, and `RoiManager` expose concise `__repr__`."""
    gd = GenericDialog("Settings")
    plot = Plot("Spectrum", "nm", "intensity")
    roi = Roi(2, 3, 10, 12)
    roi.setName("cell_1")
    oval = OvalRoi(1, 1, 5, 5)
    ovl = Overlay(roi)
    rt = ResultsTable()
    rt.incrementCounter()
    rt.addValue("Area", 10.0)
    rm = RoiManager()
    rm.addRoi(roi)

    for obj, prefix in (
        (gd, "ij.GenericDialog("),
        (plot, "ij.Plot("),
        (roi, "ij.Roi("),
        (oval, "ij.OvalRoi("),
        (ovl, "ij.Overlay("),
        (rt, "ij.ResultsTable("),
        (rm, "ij.RoiManager("),
    ):
        r = repr(obj)
        assert r.startswith(prefix), r
        assert "\n" not in r
        assert len(r) < 120

    assert "Settings" in repr(gd)
    assert "Spectrum" in repr(plot)
    assert "cell_1" in repr(roi)
    assert "size=1" in repr(ovl)
    assert "rows=1" in repr(rt)
    assert "count=1" in repr(rm)


def test_macro_to_python_emits_fijera_api_and_expanded_coverage(tmp_path: pathlib.Path) -> None:
    """`macro_to_python` emits `from fijera import api` and translates expanded IJ1 macro constructs."""
    sub_dir = tmp_path / "out_dir"
    macro_dir_expr = str(sub_dir).replace("\\", "\\\\")
    txt_file = tmp_path / "note.txt"
    txt_file_macro = str(txt_file).replace("\\", "\\\\")

    macro_code = f'''
// Expanded macro coverage test
waitForUser("Review", "Click OK to proceed");
newImage("stack5d", "8-bit black", 16, 16, 4);
Stack.setDimensions(2, 2, 1);
Stack.setChannel(2);
Stack.setSlice(2);
Stack.getDimensions(sw, sh, sc, sz, st);
Stack.getPosition(pc, pz, pt);
getDimensions(dw, dh, dc, dz, dt);
makeRectangle(2, 3, 8, 6);
getBoundingRect(rx, ry, rw, rh);
Roi.getBounds(bx, by, bw, bh);
getStatistics(area, mean, minVal, maxVal, std);
setOption("BlackBackground", true);
run("Duplicate...", "title=dup_img.tif");
run("Gaussian Blur...", "sigma=1.0");
run("Z Project...", "projection=[Max Intensity]");
run("Split Channels");
run("Merge Channels...", "c1=C1-stack5d c2=C2-stack5d create");
run("Analyze Particles...", "size=0-Infinity summarize");
run("Subtract Background...", "rolling=10");

var a = newArray(3, 1, 2);
Array.sort(a);
Array.reverse(a);
var b = Array.concat(a, newArray(9));
var sl = Array.slice(b, 0, 2);
Array.getStatistics(b, amin, amax, amean, asd);

File.makeDirectory("{macro_dir_expr}");
File.saveString("hello", "{txt_file_macro}");
var existsFlag = File.exists("{txt_file_macro}");
var fname = File.getName("{txt_file_macro}");
var stem = File.getNameWithoutExtension("{txt_file_macro}");

var s = String.trim("  alpha,beta,gamma  ");
var idx = indexOf(s, "beta");
var sub = substring(s, 0, 5);
var sw = startsWith(s, "alpha");
var ew = endsWith(s, "gamma");
var rep = replace(s, "beta", "BETA");
var parts = split(rep, ",");
var joined = String.join(parts, "-");
var padded = String.pad(7, 3);

Ext.install("PythonExtensions");
var extRes = Ext.custom(1, 2);
'''
    py_code = macro_to_python(macro_code)
    assert "from fijera import api" in py_code
    assert "from pyfiji import api" not in py_code
    assert "# waitForUser(" in py_code
    assert ".duplicate()" in py_code
    assert "api.run('Z Project...'" in py_code or 'api.run("Z Project..."' in py_code
    assert "api.run('Split Channels')" in py_code or 'api.run("Split Channels")' in py_code
    assert "api.run('Merge Channels...'" in py_code or 'api.run("Merge Channels..."' in py_code
    assert "api.run('Analyze Particles...'" in py_code or 'api.run("Analyze Particles..."' in py_code
    assert "api.run('Gaussian Blur...'" in py_code or 'api.run("Gaussian Blur..."' in py_code
    assert "api.run('Subtract Background...'" in py_code or 'api.run("Subtract Background..."' in py_code
    assert "prefs.set_black_background(" in py_code
    ast.parse(py_code)

    # Execute a realistic subset against live images to verify runtime semantics
    exec_macro = f'''
newImage("live_hs", "8-bit black", 16, 16, 4);
getDimensions(dw, dh, dc, dz, dt);
makeRectangle(2, 3, 8, 6);
getBoundingRect(rx, ry, rw, rh);
Roi.getBounds(bx, by, bw, bh);
getStatistics(area, mean, minVal, maxVal, std);
setOption("BlackBackground", true);
run("Duplicate...", "title=live_dup.tif");
run("Gaussian Blur...", "sigma=1.0");
var arr = newArray(5, 1, 3);
Array.sort(arr);
var arr2 = Array.concat(arr, newArray(9));
Array.getStatistics(arr2, amin, amax, amean, asd);
File.makeDirectory("{macro_dir_expr}");
File.saveString("ok", "{txt_file_macro}");
var f_ok = File.exists("{txt_file_macro}");
var stem = File.getNameWithoutExtension("{txt_file_macro}");
var joined = String.join(split(String.trim(" a,b "), ","), "-");
var padded = String.pad(7, 3);
'''
    exec_py = macro_to_python(exec_macro)
    ast.parse(exec_py)
    ns: dict[str, object] = {}
    exec(compile(exec_py, "<macro-exec>", "exec"), ns)

    assert (ns["dw"], ns["dh"], ns["dc"], ns["dz"], ns["dt"]) == (16, 16, 1, 4, 1)
    assert (ns["rx"], ns["ry"], ns["rw"], ns["rh"]) == (2, 3, 8, 6)
    assert (ns["bx"], ns["by"], ns["bw"], ns["bh"]) == (2, 3, 8, 6)
    assert ns["area"] == pytest.approx(48.0)
    assert ns["imp"].title == "live_dup.tif"
    assert ns["arr"] == [1, 3, 5]
    assert ns["arr2"] == [1, 3, 5, 9]
    assert (ns["amin"], ns["amax"], ns["amean"]) == (1.0, 9.0, 4.5)
    assert sub_dir.is_dir()
    assert ns["f_ok"] is True
    assert ns["stem"] == "note"
    assert ns["joined"] == "a-b"
    assert ns["padded"] == "007"
