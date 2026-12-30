"""Wave 3A: src/ij/ Jython parity and headless conformance cleanup tests."""
from __future__ import annotations

import hashlib
import importlib.util
import math
import pathlib
import subprocess
import sys

import numpy as np
import pytest

import ij
import ij.gui as ij_gui
import ij.plugin as ij_plugin
import ij.plugin.filter as ij_filter
import ij.process as ij_process
from ij.util import Tools
from pyfiji.bench_core import MacroRunResult, MacroSpec
from pyfiji.ij1 import macro as _ij1_macro, window_manager as _ij1_wm

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_conformance():
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(
            "ij_conformance_wave3a_under_test", REPO_ROOT / "benchmarks" / "ij_conformance.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


# ---------------------------------------------------------------------------
# ij.Macro
# ---------------------------------------------------------------------------


def test_ij_macro_options_parsing_and_helpers(tmp_path):
    assert ij.Macro.MACRO_CANCELED == "Macro canceled"
    assert ij.Macro.getName("/a/b/file.tif") == "file.tif"
    assert ij.Macro.getName(r"C:\dir\sub\img.png") == "img.png"
    assert ij.Macro.getName("plain.tif") == "plain.tif"
    assert ij.Macro.getDir("/a/b/file.tif") == "/a/b/"
    assert ij.Macro.getDir(r"C:\dir\img.png") == "C:\\dir\\"
    assert ij.Macro.getDir("plain.tif") == ""

    assert ij.Macro.trimKey("Sigma (radius):") == "sigma"
    assert ij.Macro.getValue("sigma=2.5 title=[My Stack]", "Sigma:", "1.0") == "2.5"
    assert ij.Macro.getValue("sigma=2.5 title=[My Stack]", "Title", "") == "My Stack"
    assert ij.Macro.getValue(None, "x", "def") == "def"

    try:
        ij.Macro.setOptions("radius=3 method=Otsu")
        opts = ij.Macro.getOptions()
        assert opts is not None and "radius=3" in opts
        ij.Macro.setOptions("")
        assert ij.Macro.getOptions() is None
    finally:
        _ij1_macro.reset()

    out = ij.Macro.eval("2 + 3")
    assert out == "5"

    # open / saveAs round-trip
    imp = ij.ImagePlus("m_test", np.arange(16, dtype=np.uint8).reshape(4, 4))
    imp.show()
    out_tif = tmp_path / "macro_saved.tif"
    try:
        assert ij.Macro.saveAs(str(out_tif)) is True
        assert out_tif.is_file()
        assert ij.Macro.open(str(out_tif)) is True
        assert ij.Macro.open(str(tmp_path / "does_not_exist.tif")) is False
    finally:
        _ij1_wm.WindowManager.close_all_windows()


# ---------------------------------------------------------------------------
# ij.util.Tools
# ---------------------------------------------------------------------------


def test_tools_hex_math_array_string_and_hash(tmp_path):
    assert len(Tools.hexDigits) == 16
    assert Tools.c2hex((255, 16, 0)) == "#FF1000"
    assert Tools.f2hex(1.0) == "#3F800000"
    assert Tools.int2hex(255, 4) == "00FF"
    assert Tools.int2hex(0x12345, 4) == "2345"

    mn, mx = Tools.getMinMax([float("nan"), 3.5, -1.25, 9.0, float("nan")])
    assert mn == -1.25 and mx == 9.0
    emn, emx = Tools.getMinMax([float("nan")])
    assert math.isnan(emn) and math.isnan(emx)

    stats = Tools.getStatistics([1.0, 2.0, 3.0, 4.0])
    assert stats.mean == pytest.approx(2.5)

    assert Tools.toDouble([1.5, 2.5]) == [1.5, 2.5]
    assert Tools.toDouble(None) is None
    assert Tools.toFloat([1.25]) == [1.25]
    assert Tools.toFloat(None) is None

    buf = [1.0, 2.0, 3.0]
    Tools.addToArray(buf, 5.0)
    assert buf == [6.0, 7.0, 8.0]

    assert Tools.indexOf([10, 20, 30], 20) == 1
    assert Tools.indexOf([10, 20, 30], 99) == -1
    assert Tools.indexOf(["a", None, "b"], None) == 1

    assert Tools.fixNewLines("a\rb\rc") == "a\nb\nc"
    assert Tools.fixNewLines(None) is None
    assert Tools.parseDouble("3.14") == pytest.approx(3.14)
    assert Tools.parseDouble("bad", -9.0) == -9.0
    assert math.isnan(Tools.parseDouble("bad"))

    assert Tools.getDecimalPlaces(5.0) == 0
    assert Tools.getDecimalPlaces(1.25) == 2
    assert Tools.getDecimalPlaces(1.0, 2.125) == 3
    assert Tools.getDecimalPlaces(1e-8) == -2

    assert Tools.split("  a\tb\nc ") == ["a", "b", "c"]
    assert Tools.split("a,b,,c", ",") == ["a", "b", "c"]
    assert Tools.split("line1\nline2\n", "\n") == ["line1", "line2"]

    assert Tools.rank([30.0, 10.0, 20.0]) == [1, 2, 0]
    assert Tools.rank(["Beta", "alpha", "Gamma"]) == [1, 0, 2]

    rs = Tools.resampleArray([0.0, 10.0], 5)
    assert rs == pytest.approx([0.0, 2.5, 5.0, 7.5, 10.0])
    assert Tools.resampleArray([7.0], 3) == [7.0, 7.0, 7.0]
    assert Tools.resampleArray([], 3) == [0.0, 0.0, 0.0]

    lst = 'a=12.5, label="hello\\tworld", tag=\'x\\u0041\', empty='
    assert Tools.getNumberFromList(lst, "a=") == pytest.approx(12.5)
    assert Tools.getNumberFromList(lst, "missing=", -1.0) == -1.0
    assert Tools.getStringFromList(lst, "label=") == "hello\tworld"
    assert Tools.getStringFromList(lst, "tag=") == "xA"
    assert Tools.getStringFromList(lst, "missing=", "fb") == "fb"

    src = tmp_path / "src.txt"
    dst = tmp_path / "dst.txt"
    src.write_text("fijera-hash", encoding="utf-8")
    assert Tools.copyFile(src, dst) == ""
    assert dst.read_text(encoding="utf-8") == "fijera-hash"
    assert Tools.copyFile(tmp_path / "nope.txt", dst) != ""

    assert Tools.getHash("SHA-256", False, "fijera-hash") == hashlib.sha256(b"fijera-hash").hexdigest()
    assert Tools.getHash("MD5", True, str(src)) == hashlib.md5(b"fijera-hash").hexdigest()
    assert Tools.getHash("UNKNOWN", False, "x") == "0"


# ---------------------------------------------------------------------------
# ImageProcessor & ColorProcessor workhorses
# ---------------------------------------------------------------------------


def test_image_processor_workhorses():
    bp = ij_process.ByteProcessor(10, 8)
    bp.setValue(42)
    bp.fill()
    assert bp.getNChannels() == 1
    assert bp.minValue() == 0.0 and bp.maxValue() == 255.0

    # snapshot / reset / masked reset
    bp.snapshot()
    bp.setValue(100)
    bp.fillRect(0, 0, 10, 8)
    assert bp.get(5, 5) == 100
    mask = ij_process.ByteProcessor(10, 8)
    mask.setValue(255)
    mask.fillRect(0, 0, 5, 8)
    bp.reset(mask)
    assert bp.get(2, 2) == 100
    assert bp.get(7, 2) == 42
    bp.reset()
    assert bp.get(2, 2) == 42

    # row / column / line / 2D arrays
    row_out = [0] * 4
    bp.putRow(1, 2, [10, 20, 30, 40], 4)
    bp.getRow(1, 2, row_out, 4)
    assert row_out == [10, 20, 30, 40]
    bp.putColumn(3, 0, [5, 6, 7], 3)
    assert bp.getColumn(3, 0, None, 3) == [5, 6, 7]
    line = bp.getLine(1, 2, 4, 2)
    assert len(line) >= 3

    ia = bp.getIntArray()
    assert len(ia) == 10 and len(ia[0]) == 8
    ia[0][0] = 77
    bp.setIntArray(ia)
    assert bp.get(0, 0) == 77

    # convolve & convolve3x3 (Convolver normalizes by default, matching FloatProcessor.java:1095)
    fp = ij_process.FloatProcessor(7, 7)
    fp.setf(3, 3, 9.0)
    fp.convolve([1.0] * 9, 3, 3)
    assert fp.getf(3, 3) == pytest.approx(1.0)
    assert fp.getf(3, 4) == pytest.approx(1.0)
    bp2 = ij_process.ByteProcessor(5, 5)
    bp2.set(2, 2, 10)
    bp2.convolve3x3([0, 0, 0, 0, 1, 0, 0, 0, 0])
    assert bp2.get(2, 2) == 10

    # createProcessor & converters
    blank = fp.createProcessor(4, 3)
    assert isinstance(blank, ij_process.FloatProcessor) and blank.getWidth() == 4
    assert isinstance(fp.convertToByteProcessor(), ij_process.ByteProcessor)
    assert isinstance(fp.convertToShortProcessor(), ij_process.ShortProcessor)
    assert isinstance(fp.convertToColorProcessor(), ij_process.ColorProcessor)

    # drawing helpers
    bp.setValue(200)
    bp.moveTo(0, 0)
    bp.lineTo(4, 0)
    assert bp.get(2, 0) == 200
    poly = ij_gui.Polygon([1, 5, 5, 1], [1, 1, 5, 5])
    bp.setValue(180)
    bp.fillPolygon(poly)
    assert bp.get(3, 3) == 180
    assert bp.getStringWidth("ABC") > 0

    # ColorProcessor RGB triple getPixel/putPixel & HSB/isGrayscale
    cp = ij_process.ColorProcessor(4, 4)
    cp.putPixel(1, 2, [10, 20, 30])
    rgb = [0, 0, 0]
    assert cp.getPixel(1, 2, rgb) == [10, 20, 30]
    assert cp.isGrayscale() is False
    h, s, b = cp.getHSB()
    assert h.shape == (4, 4) and s.shape == (4, 4) and b.shape == (4, 4)


# ---------------------------------------------------------------------------
# Roi & GenericDialog workhorses
# ---------------------------------------------------------------------------


def test_roi_and_generic_dialog_workhorses():
    oval = ij_gui.OvalRoi(2, 2, 6, 6)
    mask = oval.getMask()
    assert isinstance(mask, ij_process.ByteProcessor)
    pts = oval.getContainedPoints()
    assert pts and all(isinstance(p, ij_gui.Point) for p in pts)
    fpts = oval.getContainedFloatPoints()
    assert fpts.npoints == len(pts)
    cx, cy = oval.getContourCentroid()
    assert 3.0 <= cx <= 6.0 and 3.0 <= cy <= 6.0

    oval.setProperty("cell_id", "42")
    assert oval.getProperty("cell_id") == "42"
    assert "cell_id: 42" in (oval.getProperties() or "")
    oval.setGroup(3)
    assert oval.getGroup() == 3

    poly = ij_gui.PolygonRoi([1, 6, 6, 1], [1, 1, 6, 6], ij_gui.Roi.POLYGON)
    assert poly.getNCoordinates() == 4
    assert poly.getXCoordinates()[0] == 0
    ipoly = poly.getInterpolatedPolygon(2.0)
    assert ipoly.npoints >= 4

    line = ij_gui.Line(1, 2, 4, 6)
    assert (line.x1, line.y1, line.x2, line.y2) == (1, 2, 4, 6)
    assert line.getRawLength() == pytest.approx(5.0)
    assert line.getAngle(0, 0, 1, 0) == pytest.approx(0.0)

    pr = ij_gui.PointRoi(3, 4)
    pr.addPoint(7, 8)
    assert pr.getCount() == 2

    # GenericDialog image choice & text areas in macro mode
    imp_a = ij.ImagePlus("gd_img_a", np.zeros((4, 4), dtype=np.uint8))
    imp_b = ij.ImagePlus("gd_img_b", np.ones((4, 4), dtype=np.uint8))
    imp_a.show()
    imp_b.show()
    try:
        ij.Macro.setOptions("source=gd_img_b text1=[hello world]")
        gd = ij_gui.GenericDialog("Test")
        gd.addImageChoice("Source:", "gd_img_a")
        gd.addTextAreas("default1", None, 3, 20)
        gd.hideCancelButton()
        gd.setCancelLabel("Abort")
        gd.setInsets(2, 2, 2)
        gd.setSmartRecording(True)
        gd.showDialog()
        picked = gd.getNextImage()
        assert picked is not None and picked.getTitle() == "gd_img_b"
        assert gd.getNextText() == "hello world"
        assert gd.invalidNumber() is False
    finally:
        _ij1_macro.reset()
        _ij1_wm.WindowManager.close_all_windows()


# ---------------------------------------------------------------------------
# Newly exposed ij.plugin.* and ij.plugin.filter.* classes
# ---------------------------------------------------------------------------


def test_newly_exposed_ij_plugins_functional():
    # Binner
    imp = ij.ImagePlus("bin_src", np.arange(64, dtype=np.uint8).reshape(8, 8))
    binned = ij_plugin.Binner().shrink(imp, 2, 2, 1, ij_plugin.Binner.AVERAGE)
    assert (binned.getWidth(), binned.getHeight()) == (4, 4)

    # CanvasResizer
    expanded = ij_plugin.CanvasResizer().expandImage(imp.getProcessor(), 12, 10, 2, 1)
    assert (expanded.getWidth(), expanded.getHeight()) == (12, 10)

    # StackReverser & StackReducer
    stk = ij.ImagePlus("stk", np.arange(4 * 4 * 4, dtype=np.uint8).reshape(4, 4, 4))
    first_val = int(stk.getStack().getProcessor(1).get(0, 0))
    last_val = int(stk.getStack().getProcessor(4).get(0, 0))
    ij_plugin.StackReverser().flipStack(stk)
    assert int(stk.getStack().getProcessor(1).get(0, 0)) == last_val
    assert int(stk.getStack().getProcessor(4).get(0, 0)) == first_val
    ij_plugin.StackReducer().reduceStack(stk, 2)
    assert stk.getStackSize() == 2

    # RoiEnlarger / RoiRotator / RoiScaler
    r = ij_gui.Roi(10, 10, 10, 10)
    big = ij_plugin.RoiEnlarger.enlarge(r, 2.0)
    assert big.getBounds().width > 10
    rot = ij_plugin.RoiRotator.rotate(r, 45.0)
    assert rot is not None
    scaled = ij_plugin.RoiScaler.scale(r, 2.0, 2.0, True)
    assert scaled.getBounds().width == pytest.approx(20, abs=1)

    # Colors
    assert ij_plugin.Colors.decode("#FF0000") == (255, 0, 0)
    assert ij_plugin.Colors.colorToString((255, 0, 0)) == "red"
    assert ij_plugin.Colors.colorToString((1, 2, 3)) == "#010203"

    # ImagesToStack
    i1 = ij.ImagePlus("a", np.zeros((4, 4), dtype=np.uint8))
    i2 = ij.ImagePlus("b", np.ones((4, 4), dtype=np.uint8))
    merged = ij_plugin.ImagesToStack.run([i1, i2])
    assert merged.getStackSize() == 2

    # Macro_Runner
    assert ij_plugin.Macro_Runner().runMacro('return "ok";', "") == "ok"

    # UnsharpMask & FFTFilter & StackLabeler exposed on ij.plugin.filter
    fp = ij_process.FloatProcessor(16, 16)
    fp.setf(8, 8, 100.0)
    fp.snapshot()
    ij_filter.UnsharpMask().sharpenFloat(fp, 1.0, 0.5)
    assert fp.getf(8, 8) > 100.0
    assert hasattr(ij_filter, "FFTFilter")
    assert hasattr(ij_filter, "StackLabeler")


# ---------------------------------------------------------------------------
# Headless conformance cleanup (#74, #88, #162, #165; #143 untouched)
# ---------------------------------------------------------------------------


def test_conformance_text_window_bridge_and_fijera_ext_classification():
    ijc = _load_conformance()
    js = ijc._DRIVER_JS
    assert "fix_headless_text_windows !== false" in js
    assert "_headlessTextWindows" in js
    assert 'getDeclaredMethod("printToWindow"' in js
    assert 'getDeclaredMethod("getNonImageTitles")' in js
    assert 'twPool.get("ij.plugin.ImageInfo")' in js
    assert 'twPool.get("ij.plugin.ThreadLister")' in js
    assert "tw=headless-ok" in js
    assert "twp=text-window-plugins-ok" in js
    # Frozen #143 must remain untouched
    assert "ColorThresholder" not in js

    def _mk_spec(sid: str, *, fiji_compatible: bool) -> MacroSpec:
        return MacroSpec(
            id=sid,
            category="test",
            title="t",
            setup=lambda wd: None,
            ijm='print("METRIC a=1");',
            check=lambda r: (True, ""),
            fiji_compatible=fiji_compatible,
        )

    py_ok = MacroRunResult(
        macro_id="t",
        category="test",
        title="t",
        passed=True,
        detail="",
        wall_ms=1.0,
        peak_kb=None,
        metrics={"a": "1"},
        logs=["METRIC a=1"],
        errors=[],
    )
    diag = {
        "thread": "Run$_Macro$",
        "exception": "",
        "ij_error_message": None,
        "ij_log": None,
        "interp_was_error": False,
        "interp_error_message": None,
    }
    for sid, err in (
        ("162_include_helper_library_macro_runner", 'IJ1_ERROR: Include file not found:\n"bundle_162.ijm"'),
        ("165_multiband_awt_channel_split_normalize", "IJ1_ERROR: Unsupported format or file not found:\n/tmp/mb4_165.mb4"),
    ):
        ij_r = {
            "rc": 0,
            "patch": "preinit-ok hgd=null-label-skip-ok",
            "ms": 5.0,
            "err": err,
            "stdout_lines": [],
            "stderr": "",
            "metrics": {},
            "error_reasons": [err],
            "diag": dict(diag),
        }
        assert ijc.compare(_mk_spec(sid, fiji_compatible=False), py_ok, ij_r)["classification"] == "LAYER_B_OR_FIJI_EXT"
        assert ijc.compare(_mk_spec(sid, fiji_compatible=True), py_ok, ij_r)["classification"] == "OTHER_ERROR"


def test_ij_modules_import_without_pyside6():
    code = (
        "import sys\n"
        "import ij, ij.util, ij.process, ij.gui, ij.plugin, ij.plugin.filter\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
