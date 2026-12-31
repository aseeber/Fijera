"""Wave 2 Track 1 tests: macro_to_python lift, pipeline YAML, Java shims, SciJava #@, Bio-Formats."""
from __future__ import annotations

import ast
import io
import os
import pathlib
import subprocess
import sys
import types
from contextlib import redirect_stdout

import numpy as np
import pytest
import tifffile

from pyfiji import ext
from pyfiji.ext import doctor, pipeline, scripting
from pyfiji.ij1 import (
    analyzer,
    executer,
    generic_dialog,
    macro,
    macro_runner,
    prefs,
    roi_manager,
)
from pyfiji.ij1.functions import MacroExtension
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path: pathlib.Path):
    """Snapshot and restore IJ1/ext globals cleanly per test."""
    saved_py_listener = macro_runner.python_runner_listener
    saved_pre_listener = macro_runner.macro_preprocessor_listener
    saved_gd_listener = generic_dialog.show_listener
    saved_batch = macro.batch_mode
    saved_cmds = dict(executer.COMMANDS)
    saved_file_path = Macro_Runner.file_path

    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    roi_manager.reset_statics()
    scripting.unregister_python_extensions()
    scripting.uninstall_bioformats_ext()
    macro.batch_mode = False
    generic_dialog.show_listener = None
    try:
        yield
    finally:
        scripting.unregister_python_extensions()
        scripting.uninstall_bioformats_ext()
        macro_runner.python_runner_listener = saved_py_listener
        macro_runner.macro_preprocessor_listener = saved_pre_listener
        generic_dialog.show_listener = saved_gd_listener
        macro.batch_mode = saved_batch
        Macro_Runner.file_path = saved_file_path
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_cmds)
        WindowManager.reset()
        IJ.cleanup()
        IJ.logs.clear()
        analyzer.get_results_table().reset()
        roi_manager.reset_statics()


def _exec_translated(ijm: str) -> tuple[str, dict[str, object], str]:
    py_code = scripting.macro_to_python(ijm)
    ast.parse(py_code)
    ns: dict[str, object] = {}
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(py_code, "<wave2-macro>", "exec"), ns)
    return py_code, ns, buf.getvalue()


# ---------------------------------------------------------------------------
# 1. `macro_to_python` semantic execution upgrades
# ---------------------------------------------------------------------------


def test_macro_to_python_roi_manager_bare_ids_length_and_run_macro(tmp_path: pathlib.Path) -> None:
    helper = tmp_path / "helper.ijm"
    helper.write_text('arg = getArgument(); return "echo:" + arg;\n', encoding="utf-8")
    helper_macro = str(helper).replace("\\", "/")

    ijm = f'''
newImage("grid_test", "8-bit ramp", 32, 32, 3);
w = getWidth;
h = getHeight;
ns = nSlices;
bd = bitDepth;
ni = nImages;
title = getTitle;

roiManager("Reset");
makeRectangle(2, 2, 8, 8);
roiManager("Add");
makeRectangle(12, 12, 8, 8);
roiManager("Add");
rc = roiManager("count");
roiManager("Select", 1);
selIdx = roiManager("index");
roiManager("Measure");
nr = nResults;

arr = split("alpha,beta,gamma", ",");
arrLen = arr.length;
ch = arr[0].charAt(1);
ret = runMacro("{helper_macro}", "42");
'''
    py_code, ns, _ = _exec_translated(ijm)
    assert "RoiManager.get_roi_manager()" not in py_code
    assert "get_roi_manager" in py_code
    assert ns["w"] == 32
    assert ns["h"] == 32
    assert ns["ns"] == 3
    assert ns["bd"] == 8
    assert ns["ni"] == 1
    assert ns["title"] == "grid_test"
    assert ns["rc"] == 2
    assert ns["selIdx"] == 1
    assert ns["nr"] >= 1
    assert ns["arrLen"] == 3
    assert ns["ch"] == "l"
    assert ns["ret"] == "echo:42"


def test_macro_to_python_table_stack_overlay_plot_fit_lut_profile_and_rgb_bitwise(
    tmp_path: pathlib.Path,
) -> None:
    csv_out = str(tmp_path / "summary.csv").replace("\\", "/")
    txt_out = str(tmp_path / "log.txt").replace("\\", "/")

    ijm = f'''
newImage("rgb_test", "RGB black", 16, 16, 1);
setForegroundColor(12, 34, 56);
makeRectangle(2, 2, 4, 4);
run("Fill");
px = getPixel(3, 3);
pxR = (px >> 16) & 255;
pxG = (px >> 8) & 255;
pxB = px & 255;
close();

newImage("stack_test", "8-bit ramp", 32, 32, 4);
Stack.setDimensions(2, 2, 1);
Stack.setUnits("um", "um", "um", "s", "AU");
Stack.getUnits(xu, yu, zu, tu, vu);
Stack.setFrameRate(5.0);
Stack.getFrameRate(fps);
getPixelSize(u, pw, ph, pd);
getVoxelSize(vw, vh, vd, vu2);
getLut(lr, lg, lb);
setLut(lr, lg, lb);
makeLine(0, 10, 31, 10);
prof = getProfile();
profLen = prof.length;

makeRectangle(4, 4, 10, 10);
Overlay.addSelection;
ovSz = Overlay.size;
Overlay.hide;
ovHid = Overlay.hidden;
Overlay.show;

Table.create("QC_W2");
Table.set("Name", 0, "cell_1", "QC_W2");
Table.set("Val", 0, 12.5, "QC_W2");
Table.set("Name", 1, "cell_2", "QC_W2");
Table.set("Val", 1, 25.0, "QC_W2");
tSz = Table.size("QC_W2");
tVal = Table.get("Val", 1, "QC_W2");
tName = Table.getString("Name", 0, "QC_W2");
Table.save("{csv_out}", "QC_W2");

f = File.open("{txt_out}");
print(f, "row1");
File.close(f);
fLen = File.length("{txt_out}");

xs = newArray(0, 1, 2, 3, 4);
ys = newArray(1, 3, 5, 7, 9);
Fit.doFit("Straight Line", xs, ys);
p0 = Fit.p(0);
p1 = Fit.p(1);
r2 = Fit.rSquared;
f10 = Fit.f(10);

Plot.create("LinePlot", "X", "Y", xs, ys);
Plot.setLimitsToFit();
Plot.getLimits(lx0, lx1, ly0, ly1);
Plot.getValues(pxs, pys);
Plot.show();
close("*");
'''
    _, ns, _ = _exec_translated(ijm)
    assert (ns["pxR"], ns["pxG"], ns["pxB"]) == (12, 34, 56)
    assert (ns["xu"], ns["yu"], ns["zu"], ns["tu"]) == ("µm", "µm", "µm", "s")
    assert ns["fps"] == pytest.approx(5.0)
    assert ns["pw"] == pytest.approx(1.0)
    assert ns["vw"] == pytest.approx(1.0)
    assert len(ns["lr"]) == 256
    assert ns["profLen"] == 32
    assert ns["ovSz"] == 1
    assert ns["ovHid"] is True
    assert ns["tSz"] == 2
    assert ns["tVal"] == pytest.approx(25.0)
    assert ns["tName"] == "cell_1"
    assert pathlib.Path(csv_out).is_file()
    assert ns["fLen"] > 0
    assert ns["p0"] == pytest.approx(1.0, abs=1e-4)
    assert ns["p1"] == pytest.approx(2.0, abs=1e-4)
    assert ns["r2"] == pytest.approx(1.0, abs=1e-6)
    assert ns["f10"] == pytest.approx(21.0, abs=1e-4)
    assert len(ns["pxs"]) == 5


def test_macro_to_python_ext_expressions_and_out_params() -> None:
    scripting.register_python_extensions(
        {
            "doubleVal": (lambda x: float(x) * 2.0, [MacroExtension.ARG_NUMBER]),
            "minMax": (
                lambda arr, out_mn, out_mx: (float(min(arr)), float(max(arr))),
                [
                    MacroExtension.ARG_ARRAY,
                    MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
                    MacroExtension.ARG_NUMBER | MacroExtension.ARG_OUTPUT,
                ],
            ),
        }
    )
    ijm = '''
Ext.install("PythonExtensions");
d = parseFloat(Ext.doubleVal(11.5));
a = newArray(4.0, 1.5, 9.5, 3.0);
var mn, mx;
Ext.minMax(a, mn, mx);
'''
    _, ns, _ = _exec_translated(ijm)
    assert ns["d"] == pytest.approx(23.0)
    assert ns["mn"] == pytest.approx(1.5)
    assert ns["mx"] == pytest.approx(9.5)


def test_macro_to_python_corpus_sample_executes_cleanly(tmp_path: pathlib.Path) -> None:
    """Representative corpus macros across ROI Manager, Table, Overlay, Plot, Fit, Stack execute."""
    from benchmarks.macro_corpus import MACROS, ensure_headless_pyfiji, reset_pyfiji_state

    ensure_headless_pyfiji()
    selected_prefixes = ("01_", "04_", "09_", "11_", "15_", "19_", "57_", "101_", "102_", "152_")
    specs = [s for s in MACROS if any(s.id.startswith(p) for p in selected_prefixes)]
    assert len(specs) == len(selected_prefixes)

    for spec in specs:
        wd = tmp_path / spec.id
        wd.mkdir()
        spec.setup(wd)
        src = spec.ijm.replace("{WORKDIR}", str(wd).replace("\\", "/"))
        reset_pyfiji_state()
        py_code = scripting.macro_to_python(src)
        ast.parse(py_code)
        with redirect_stdout(io.StringIO()):
            exec(compile(py_code, f"<{spec.id}>", "exec"), {})


# ---------------------------------------------------------------------------
# 2. `macro_to_pipeline_yaml`
# ---------------------------------------------------------------------------


def test_macro_to_pipeline_yaml_roundtrip_validate_and_run(tmp_path: pathlib.Path) -> None:
    in_tif = tmp_path / "input.tif"
    out_tif = tmp_path / "output.tif"
    arr = np.full((16, 16), 40, dtype=np.uint8)
    arr[4:12, 4:12] = 200
    tifffile.imwrite(in_tif, arr)

    in_str = str(in_tif).replace("\\", "/")
    out_str = str(out_tif).replace("\\", "/")
    macro_code = f'''
// Recorded workflow
setBatchMode(true);
open("{in_str}");
run("Invert");
run("Gaussian Blur...", "sigma=1.0");
saveAs("Tiff", "{out_str}");
'''
    yaml_text = scripting.macro_to_pipeline_yaml(macro_code)
    assert "version: 1" in yaml_text
    assert "steps:" in yaml_text

    yaml_path = tmp_path / "recorded.yaml"
    yaml_path.write_text(yaml_text, encoding="utf-8")
    spec = pipeline.load_pipeline(yaml_path)
    assert spec["version"] == 1
    assert [s["op"] for s in spec["steps"]] == ["open", "ij.run", "ij.run", "save"]
    assert pipeline.validate_pipeline(spec) == []

    res = pipeline.run_pipeline(spec)
    assert out_tif.is_file()
    out_arr = tifffile.imread(out_tif)
    assert out_arr.shape == (16, 16)
    # Inverted center (255-200=55) should be darker than inverted border (255-40=215)
    assert float(out_arr[8, 8]) < float(out_arr[0, 0])
    assert len(res.steps) == 4


def test_macro_to_pipeline_yaml_promotes_bioformats_and_wraps_macro_blocks(
    tmp_path: pathlib.Path,
) -> None:
    macro_code = '''
run("Bio-Formats Importer", "open=[/data/sample.ome.tif] autoscale");
makeRectangle(2, 2, 10, 10);
if (true) {
    run("Measure");
}
save("/data/out.tif");
'''
    yaml_text = scripting.macro_to_pipeline_yaml(macro_code)
    spec = pipeline._load_yaml_subset(yaml_text)
    assert spec["version"] == 1
    assert [s["op"] for s in spec["steps"]] == ["open", "ij.macro", "save"]
    assert spec["steps"][0]["params"]["path"] == "/data/sample.ome.tif"
    assert spec["steps"][2]["params"]["path"] == "/data/out.tif"
    assert pipeline.validate_pipeline(spec) == []


def test_macro_to_pipeline_yaml_keeps_bioformats_selection_options() -> None:
    macro_code = 'run("Bio-Formats Importer", "open=[/data/sample.nd2] series_2");'
    spec = pipeline._load_yaml_subset(scripting.macro_to_pipeline_yaml(macro_code))
    (step,) = spec["steps"]
    assert step["op"] == "ij.run"
    assert step["params"]["options"] == "open=[/data/sample.nd2] series_2"


# ---------------------------------------------------------------------------
# 3. `java.awt.Color`, `java.io.File`, and `#@ File` in `run_fiji_python`
# ---------------------------------------------------------------------------


def test_run_fiji_python_java_color_file_and_scijava_file_param(tmp_path: pathlib.Path) -> None:
    sample = tmp_path / "cells.tif"
    tifffile.imwrite(sample, np.full((8, 8), 99, dtype=np.uint8))

    script = """
#@ File input_path
#@ File(value="default.txt") default_file
#@output is_file_inst
#@output fname
#@output exists_flag
#@output f_len
#@output child_name
#@output red_rgb
#@output custom_rgba
#@output roi_color
#@output img_w

from java.awt import Color
from java.io import File
from ij import IJ
from ij.gui import Roi

is_file_inst = isinstance(input_path, File) and isinstance(default_file, File)
fname = input_path.getName()
exists_flag = input_path.exists() and input_path.isFile()
f_len = input_path.length()
sub = File(input_path.getParentFile(), "child.tif")
child_name = sub.getName()

imp = IJ.openImage(str(input_path))
img_w = imp.getWidth()

c = Color(10, 20, 30, 128)
custom_rgba = (c.getRed(), c.getGreen(), c.getBlue(), c.getAlpha())
red_rgb = (Color.RED.getRed(), Color.RED.getGreen(), Color.RED.getBlue())

roi = Roi(1, 1, 4, 4)
roi.setStrokeColor(Color.RED)
roi_color = tuple(roi._inner.stroke_color)
"""
    assert "java" not in sys.modules
    res = scripting.run_fiji_python(script, params={"input_path": sample})

    assert res["is_file_inst"] is True
    assert res["fname"] == "cells.tif"
    assert res["exists_flag"] is True
    assert res["f_len"] == sample.stat().st_size
    assert res["child_name"] == "child.tif"
    assert res["red_rgb"] == (255, 0, 0)
    assert res["custom_rgba"] == (10, 20, 30, 128)
    assert res["roi_color"] == (255, 0, 0)
    assert res["img_w"] == 8
    # Global sys.modules is not polluted!
    assert not any(k == "java" or k.startswith("java.") for k in sys.modules)


def test_run_fiji_python_restores_java_modules_on_exception_and_preexisting() -> None:
    sentinel = types.ModuleType("java")
    sentinel.custom_flag = True  # type: ignore[attr-defined]
    sys.modules["java"] = sentinel
    try:
        with pytest.raises(RuntimeError, match="java-boom"):
            scripting.run_fiji_python(
                "from java.awt import Color\n"
                "from java.io import File\n"
                "assert Color.BLUE.getBlue() == 255\n"
                "raise RuntimeError('java-boom')\n"
            )
        assert sys.modules.get("java") is sentinel
        assert "java.awt" not in sys.modules
        assert "java.io" not in sys.modules
    finally:
        sys.modules.pop("java", None)


def test_scripting_wave2_zero_qt_subprocess() -> None:
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"
        "from pyfiji.ext import scripting, doctor\n"
        "out = scripting.run_fiji_python('from java.awt import Color\\nfrom java.io import File\\n#@output c\\nc = Color.GREEN.getGreen()\\n')\n"
        "assert out['c'] == 255\n"
        "assert 'java' not in sys.modules\n"
        "yml = scripting.macro_to_pipeline_yaml('open(\"/a.tif\"); run(\"Invert\");')\n"
        "assert 'version: 1' in yml\n"
        "rw, ch = doctor.rewrite_bioformats('run(\"Bio-Formats Importer\", \"open=[\" + d + f + \"] autoscale\");')\n"
        "assert rw == 'open(d + f);' and len(ch) == 1\n"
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


# ---------------------------------------------------------------------------
# 4. SciJava `#@` parameter headers in `Macro_Runner` & `Editor` (ADR 0023)
# ---------------------------------------------------------------------------


def test_scijava_macro_runner_headless_and_interactive_dialog() -> None:
    assert scripting.install() == []
    assert macro_runner.macro_preprocessor_listener is not None
    assert macro_runner.python_runner_listener is not None

    # Headless with `value=` defaults: runs silently without GenericDialog
    ijm_defaults = (
        '#@ Double(value=2.5) sigma\n'
        '#@ String(value="cell") label\n'
        '#@ Boolean(value=true) flag\n'
        'print(label + ":" + sigma + ":" + flag);\n'
    )
    Macro_Runner().run_macro(ijm_defaults, "")
    assert IJ.logs == ["cell:2.5:1"]

    # Interactive without `value=`: prompts via GenericDialog
    IJ.logs.clear()
    prompted_titles: list[str] = []

    def _fill_dialog(gd):
        prompted_titles.append(gd.title)
        gd.number_field[0].text = "4.5"
        gd.string_field[0].text = "nuclei"
        gd.checkbox[0].state = True
        gd._was_canceled = False

    generic_dialog.show_listener = _fill_dialog
    macro.batch_mode = False
    ijm_prompt = (
        "#@ Double sigma\n"
        "#@ String label\n"
        "#@ Boolean flag\n"
        'print(label + ":" + sigma + ":" + flag);\n'
    )
    Macro_Runner().run_macro(ijm_prompt, "")
    assert prompted_titles == ["Script Parameters"]
    assert IJ.logs == ["nuclei:4.5:1"]

    # Interactive WITH `value=` on all inputs: must NOT prompt!
    IJ.logs.clear()
    prompted_titles.clear()
    Macro_Runner().run_macro(ijm_defaults, "")
    assert prompted_titles == []
    assert IJ.logs == ["cell:2.5:1"]

    # Batch mode without `value=`: must NOT prompt, uses silent defaults!
    IJ.logs.clear()
    prompted_titles.clear()
    macro.batch_mode = True
    Macro_Runner().run_macro(ijm_prompt, "")
    assert prompted_titles == []
    assert IJ.logs == [":0:0"]

    # Interactive cancel returns "[aborted]"
    IJ.logs.clear()
    macro.batch_mode = False

    def _cancel_dialog(gd):
        gd._was_canceled = True

    generic_dialog.show_listener = _cancel_dialog
    rtn = Macro_Runner().run_macro(ijm_prompt, "")
    assert rtn == "[aborted]"
    assert IJ.logs == []


def test_scijava_editor_ijm_and_python_output_surfacing(app) -> None:
    from pyfiji.ij1 import editor as ij1_editor
    from pyfiji.ui.editor import Editor

    scripting.install()
    ed_ijm = Editor(options=ij1_editor.MENU_BAR | ij1_editor.RUN_BAR)
    ed_py = Editor(options=ij1_editor.MENU_BAR | ij1_editor.RUN_BAR)
    try:
        ed_ijm.create(
            "scijava_demo.ijm",
            '#@ int(value=7) n\n#@ String(value="ok") tag\nprint(tag + "=" + (n * 3));\n',
        )
        ed_ijm.run_macro_text()
        assert IJ.logs == ["ok=21"]

        IJ.logs.clear()
        ed_py.create(
            "scijava_out.py",
            (
                "#@ Double(value=3.0) scale\n"
                "#@output score\n"
                "#@output ImagePlus generated\n"
                "import numpy as np\n"
                "from pyfiji import api\n"
                "score = 14.0 * scale\n"
                "generated = api.from_numpy(np.full((6, 6), 5, dtype=np.uint8), title='out_from_py.tif')\n"
            ),
        )
        ed_py.evaluate_script(".py")
        assert any("score = 42.0" in line for line in IJ.logs)
        assert any("generated = ImagePlus('out_from_py.tif'" in line for line in IJ.logs)
        assert WindowManager.current_image is not None
        assert WindowManager.current_image.title == "out_from_py.tif"
    finally:
        ed_ijm.close()
        ed_py.close()


# ---------------------------------------------------------------------------
# 5. Bio-Formats dynamic rewriter & opt-in Bio-Formats `Ext.*` bridge
# ---------------------------------------------------------------------------


def test_rewrite_bioformats_dynamic_concatenation_variants() -> None:
    src = (
        'run("Bio-Formats Importer", "open=[" + dir + file + "] autoscale color_mode=Default");\n'
        'run("Bio-Formats Windowless Importer", "open=[" + dir + "/" + name + ".nd2] view=Hyperstack");\n'
        'run("Bio-Formats Importer", "open=" + path + " autoscale");\n'
        'run("Bio-Formats Importer", "open=" + dir + file);\n'
        'run("Bio-Formats Importer", "open=/data/" + stem + ".czi color_mode=Grayscale");\n'
        'run("Bio-Formats Importer", "autoscale open=[" + getDirectory("home") + f + "]");\n'
        'run("Bio-Formats Importer", opaqueOptionsVar);\n'
    )
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert len(changes) == 5
    assert [s["line"] for s in skipped] == [4, 7]
    assert all(c["dynamic"] is True for c in changes)
    lines = rewritten.splitlines()
    assert lines[0] == "open(dir + file);"
    assert lines[1] == 'open(dir + "/" + name + ".nd2");'
    assert lines[2] == "open(path);"
    assert lines[3] == 'run("Bio-Formats Importer", "open=" + dir + file);'
    assert lines[4] == 'open("/data/" + stem + ".czi");'
    assert lines[5] == 'open(getDirectory("home") + f);'
    assert lines[6] == 'run("Bio-Formats Importer", opaqueOptionsVar);'


def test_opt_in_bioformats_ext_bridge_not_auto_installed_and_full_lifecycle(
    tmp_path: pathlib.Path,
) -> None:
    # Bare ext.install() MUST NOT install Bio-Formats Macro Extensions (`invented == 0`).
    ext.install(menus=None)
    assert "Bio-Formats Macro Extensions" not in executer.COMMANDS
    reg = getattr(IJ, "_plugin_registry", {})
    assert "Bio-Formats Macro Extensions" not in reg

    # Create a calibrated 2-series OME-TIFF on disk
    ome_path = tmp_path / "multi_series.ome.tif"
    arr0 = np.full((2, 3, 2, 12, 16), 100, dtype=np.uint16)  # T=2, Z=3, C=2, Y=12, X=16
    arr1 = np.full((1, 2, 1, 8, 10), 250, dtype=np.uint16)   # T=1, Z=2, C=1, Y=8, X=10
    with tifffile.TiffWriter(str(ome_path), ome=True) as tw:
        tw.write(
            arr0,
            metadata={
                "axes": "TZCYX",
                "Name": "WellA1",
                "PhysicalSizeX": 0.25,
                "PhysicalSizeXUnit": "um",
                "PhysicalSizeY": 0.25,
                "PhysicalSizeYUnit": "um",
                "PhysicalSizeZ": 0.5,
                "PhysicalSizeZUnit": "um",
            },
        )
        tw.write(
            arr1,
            metadata={
                "axes": "TZCYX",
                "Name": "WellB2",
                "PhysicalSizeX": 0.5,
                "PhysicalSizeXUnit": "um",
                "PhysicalSizeY": 0.5,
                "PhysicalSizeYUnit": "um",
                "PhysicalSizeZ": 1.25,
                "PhysicalSizeZUnit": "um",
            },
        )

    ome_macro_path = str(ome_path).replace("\\", "/")
    bf_ext = scripting.install_bioformats_ext()
    assert isinstance(bf_ext, scripting.PythonMacroExtension)

    # Test via `run("Bio-Formats Macro Extensions");` AND `Ext.install(...)`
    interp = Interpreter()
    interp.run(
        f'''
run("Bio-Formats Macro Extensions");
Ext.setId("{ome_macro_path}");
Ext.getSeriesCount(nSeries);
Ext.setSeries(0);
Ext.getSeriesName(name0);
Ext.getSizeX(sx0);
Ext.getSizeY(sy0);
Ext.getSizeZ(sz0);
Ext.getSizeC(sc0);
Ext.getSizeT(st0);
Ext.getPixelsPhysicalSizeX(px0);
Ext.getPixelsPhysicalSizeY(py0);
Ext.getPixelsPhysicalSizeZ(pz0);

Ext.setSeries(1);
Ext.getSeriesName(name1);
Ext.getSizeX(sx1);
Ext.getSizeY(sy1);
Ext.getSizeZ(sz1);
Ext.getSizeC(sc1);
Ext.getSizeT(st1);
Ext.getPixelsPhysicalSizeX(px1);
Ext.getPixelsPhysicalSizeZ(pz1);

Ext.openImagePlus("{ome_macro_path}");
openedW = getWidth();
openedH = getHeight();
Ext.close();
'''
    )

    assert interp.get_variable("nSeries") == pytest.approx(2.0)
    assert interp.get_string_variable("name0") == "WellA1"
    assert interp.get_variable("sx0") == pytest.approx(16.0)
    assert interp.get_variable("sy0") == pytest.approx(12.0)
    assert interp.get_variable("sz0") == pytest.approx(3.0)
    assert interp.get_variable("sc0") == pytest.approx(2.0)
    assert interp.get_variable("st0") == pytest.approx(2.0)
    assert interp.get_variable("px0") == pytest.approx(0.25)
    assert interp.get_variable("py0") == pytest.approx(0.25)
    assert interp.get_variable("pz0") == pytest.approx(0.5)

    assert interp.get_string_variable("name1") == "WellB2"
    assert interp.get_variable("sx1") == pytest.approx(10.0)
    assert interp.get_variable("sy1") == pytest.approx(8.0)
    assert interp.get_variable("sz1") == pytest.approx(2.0)
    assert interp.get_variable("sc1") == pytest.approx(1.0)
    assert interp.get_variable("st1") == pytest.approx(1.0)
    assert interp.get_variable("px1") == pytest.approx(0.5)
    assert interp.get_variable("pz1") == pytest.approx(1.25)
    assert interp.get_variable("openedW") == pytest.approx(10.0)
    assert interp.get_variable("openedH") == pytest.approx(8.0)

    # Uninstall cleans up completely
    scripting.uninstall_bioformats_ext()
    assert "Bio-Formats Macro Extensions" not in executer.COMMANDS
    assert "Bio-Formats Macro Extensions" not in getattr(IJ, "_plugin_registry", {})
    with pytest.raises(MacroError):
        Interpreter().run('Ext.install("Bio-Formats Macro Extensions");\n')
