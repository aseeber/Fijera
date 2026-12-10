"""Acceptance and contract tests for the Fiji-style ``ij`` compatibility package."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from ij import IJ, ImagePlus, Prefs, WindowManager
from ij._wrap import unwrap, wrap_imp, wrap_roi
from ij.gui import GenericDialog, Line, OvalRoi, Overlay, PointRoi, PolygonRoi, Roi
from ij.io import DirectoryChooser, FileSaver, OpenDialog, Opener, SaveDialog
from ij.measure import Calibration, Measurements, ResultsTable
from ij.plugin.frame import RoiManager
from pyfiji.ij1 import (
    directory_chooser as _ij1_dc,
    image_plus as _ij1_ip,
    interpreter as _ij1_interp,
    macro as _ij1_macro,
    measurements as _ij1_measurements,
    roi as _ij1_roi,
    roi_manager as _ij1_rm,
    window_manager as _ij1_wm,
)

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _isolated_env(tmp_path: pathlib.Path) -> dict[str, str]:
    """Return a clean subprocess environment isolated from real user prefs."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PYTHONUTF8", "PYTHONPATH")
    }
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    env["HOME"] = str(tmp_path)
    env["USERPROFILE"] = str(tmp_path)
    return env


def test_ij_package_resolves_from_worktree_src() -> None:
    spec = importlib.util.find_spec("ij")
    assert spec is not None and spec.origin is not None
    assert pathlib.Path(spec.origin).resolve().parent == (_REPO_ROOT / "src" / "ij").resolve()


def test_workflow_8_3_fiji_script_subprocess(tmp_path: pathlib.Path) -> None:
    """Workflow 8.3 snippet runs cleanly under a fresh subprocess with exit code 0."""
    real_home = pathlib.Path.home()
    real_ij_prefs = real_home / ".imagej" / "IJ_Prefs.txt"
    real_pyfiji_dir = real_home / "PyFiji"
    ij_prefs_before = real_ij_prefs.stat().st_mtime_ns if real_ij_prefs.exists() else None
    pyfiji_before = real_pyfiji_dir.exists()

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            'from ij import IJ; imp = IJ.getImage(); IJ.run(imp, "Gaussian Blur...", "sigma=2")',
        ],
        cwd=str(tmp_path),
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}"

    ij_prefs_after = real_ij_prefs.stat().st_mtime_ns if real_ij_prefs.exists() else None
    assert ij_prefs_after == ij_prefs_before
    assert real_pyfiji_dir.exists() == pyfiji_before


def test_end_to_end_headless_fiji_pipeline(tmp_path: pathlib.Path) -> None:
    """Create -> Gaussian Blur -> AutoThreshold -> Mask -> Measure -> SaveTiff -> Open."""
    ResultsTable.getResultsTable().reset()
    try:
        imp = IJ.createImage("noisy", "8-bit black", 32, 32, 1)
        rng = np.random.default_rng(7)
        imp.plane()[:] = rng.integers(0, 256, size=(32, 32), dtype=np.uint8)
        before_std = imp.getStatistics().stdDev
        assert before_std > 40.0

        IJ.run(imp, "Gaussian Blur...", "sigma=2")
        after_std = imp.getStatistics().stdDev
        assert after_std < before_std

        IJ.setAutoThreshold(imp, "Default")
        assert imp.isThreshold()

        IJ.run(imp, "Convert to Mask", "")
        unique_vals = set(np.unique(imp.plane()).tolist())
        assert unique_vals.issubset({0, 255})

        IJ.run(imp, "Measure", "")
        rt = ResultsTable.getResultsTable()
        assert rt.size() == 1
        assert rt.getValue("Area", 0) == pytest.approx(1024.0)

        tif_path = tmp_path / "pipeline_mask.tif"
        assert FileSaver(imp).saveAsTiff(str(tif_path)) is True
        assert tif_path.is_file()

        reopened = IJ.openImage(str(tif_path))
        assert reopened is not None
        assert reopened.getWidth() == 32
        assert reopened.getHeight() == 32
        assert np.array_equal(reopened.plane(), imp.plane())
    finally:
        ResultsTable.getResultsTable().reset()


def test_ij_and_image_plus_api(tmp_path: pathlib.Path) -> None:
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    imp = ImagePlus("grad", arr)
    assert imp.getTitle() == "grad"
    imp.setTitle("grad.tif")
    assert imp.getTitle() == "grad.tif"
    assert imp.getShortTitle() == "grad"
    assert imp.getWidth() == 8
    assert imp.getHeight() == 8
    assert imp.getBitDepth() == 8
    assert imp.getType() == ImagePlus.GRAY8
    assert imp.getStackSize() == 1
    assert imp.getNChannels() == 1
    assert imp.getNSlices() == 1
    assert imp.getNFrames() == 1
    assert imp.getDimensions() == (8, 8, 1, 1, 1)
    assert isinstance(imp.getID(), int)

    imp.setProp("sample", "val1")
    assert imp.getProp("sample") == "val1"

    imp.setDisplayRange(10.0, 200.0)
    assert imp.getDisplayRangeMin() == pytest.approx(10.0)
    assert imp.getDisplayRangeMax() == pytest.approx(200.0)
    imp.resetDisplayRange()

    IJ.setMinAndMax(imp, 5.0, 250.0)
    assert imp.getDisplayRangeMin() == pytest.approx(5.0)
    assert imp.getDisplayRangeMax() == pytest.approx(250.0)
    IJ.resetMinAndMax(imp)

    IJ.setThreshold(imp, 20.0, 50.0, "No Update")
    assert imp.isThreshold()
    IJ.resetThreshold(imp)
    assert not imp.isThreshold()

    dup = imp.duplicate()
    assert dup.getWidth() == 8 and dup is not imp
    assert np.array_equal(dup.plane(), arr)

    hs = IJ.createHyperStack("hs", 6, 6, 2, 3, 2, 8)
    assert hs.getDimensions() == (6, 6, 2, 3, 2)
    hs.setPosition(2, 3, 2)
    assert (hs.getChannel(), hs.getSlice(), hs.getFrame()) == (2, 3, 2)
    hs.setPosition(1)
    assert hs.getCurrentSlice() == 1
    hs.setSlice(4)
    assert hs.getCurrentSlice() == 4

    new_img = IJ.newImage("blank", "16-bit white", 4, 4, 1)
    assert new_img.getBitDepth() == 16

    WindowManager.setTempCurrentImage(imp)
    try:
        assert WindowManager.getTempCurrentImage() == imp
        IJ.makeRectangle(1, 1, 4, 5)
        assert imp.getRoi().getBounds() == (1, 1, 4, 5)
        IJ.makeOval(2, 2, 3, 4)
        assert isinstance(imp.getRoi(), OvalRoi)
        IJ.makeLine(0, 0, 3, 4)
        assert isinstance(imp.getRoi(), Line)
        assert imp.getRoi().getLength() == pytest.approx(5.0)
        IJ.makePolygon([0, 4, 4], [0, 0, 4])
        assert isinstance(imp.getRoi(), PolygonRoi)
        imp.killRoi()
        assert imp.getRoi() is None
    finally:
        WindowManager.setTempCurrentImage(None)

    assert IJ.d2s(3.14159, 2) == "3.14"
    assert "/" in IJ.getVersion()
    assert IJ.getFullVersion().startswith(IJ.getVersion())
    IJ.log("compat log")
    IJ.showStatus("ready")
    IJ.showProgress(0.5)
    IJ.showProgress(1, 4)
    IJ.setForegroundColor(255, 0, 0)
    IJ.setBackgroundColor(0, 0, 0)
    assert isinstance(IJ.isWindows(), bool)
    assert isinstance(IJ.is64Bit(), bool)
    assert isinstance(IJ.isMacro(), bool)
    assert isinstance(IJ.macroRunning(), bool)
    IJ.setEscapePressed()
    assert IJ.escapePressed() is True
    IJ.resetEscape()
    assert IJ.escapePressed() is False
    assert isinstance(IJ.getDir("home"), str)

    txt = tmp_path / "hello.txt"
    txt.write_text("line1\nline2\n", encoding="utf-8")
    assert IJ.openAsString(str(txt)) == "line1\nline2\n"

    png_path = tmp_path / "saved.png"
    IJ.saveAs(imp, "png", str(png_path))
    assert png_path.is_file()
    save_path = tmp_path / "auto.tif"
    IJ.save(imp, str(save_path))
    assert save_path.is_file()

    _ij1_wm.WindowManager.set_current_image(unwrap(imp))
    try:
        assert WindowManager.getCurrentImage() == imp
        assert WindowManager.getImageCount() >= 1
        assert imp.getID() in WindowManager.getIDList()
        assert "saved.png" in WindowManager.getImageTitles()
        assert WindowManager.getImage("saved.png") == imp
        assert WindowManager.getImage(imp.getID()) == imp
        flat = imp.flatten()
        assert flat.getType() == ImagePlus.COLOR_RGB

        _ij1_interp.Interpreter.set_batch_mode(True)
        try:
            imp2 = ImagePlus("batch_shown", np.zeros((4, 4), dtype=np.uint8))
            imp2.show()
            assert WindowManager.getTempCurrentImage() == imp2
            tiff_via_ij = tmp_path / "via_ij.tif"
            assert IJ.saveAsTiff(imp2, str(tiff_via_ij)) is True
            opened_via_ij = IJ.open(str(tiff_via_ij))
            assert opened_via_ij is not None and opened_via_ij.getWidth() == 4
            opened_via_ij.close()
            imp2.close()
        finally:
            WindowManager.setTempCurrentImage(None)
            _ij1_interp.Interpreter.set_batch_mode(False)
    finally:
        imp.close()

    assert WindowManager.closeAllWindows() is True

    IJ.error("CompatTest", "expected message")
    assert IJ.getErrorMessage() == "expected message"
    IJ.showMessage("headless message")
    macro_out = IJ.runMacro('return "ok";', "")
    assert macro_out == "ok"


def test_prefs_facade() -> None:
    Prefs.set("b8compat.str", "value")
    assert Prefs.get("b8compat.str", "fallback") == "value"
    Prefs.set("b8compat.num", 42)
    assert Prefs.get("b8compat.num", 0.0) == pytest.approx(42.0)
    Prefs.set("b8compat.flag", True)
    assert Prefs.get("b8compat.flag", False) is True
    Prefs.set("b8compat.flag", False)
    assert Prefs.get("b8compat.flag", True) is False
    assert Prefs.get("b8compat.missing", "def") == "def"

    assert isinstance(Prefs.getInt("nonexistent.int", 7), int)
    assert Prefs.getInt("nonexistent.int", 7) == 7
    assert Prefs.getDouble("nonexistent.dbl", 1.5) == pytest.approx(1.5)
    assert Prefs.getBoolean("nonexistent.bool", True) is True
    assert Prefs.getString("nonexistent.str", "abc") == "abc"

    orig_bb = Prefs.blackBackground
    try:
        Prefs.blackBackground = True
        assert Prefs.blackBackground is True
        Prefs.blackBackground = False
        assert Prefs.blackBackground is False
    finally:
        Prefs.blackBackground = orig_bb

    assert isinstance(Prefs.getHomeDir(), str)
    assert isinstance(Prefs.getPrefsDir(), str)


def test_ij_gui_generic_dialog_rois_and_overlay() -> None:
    _ij1_macro.set_options(
        "sigma=2.50 label=cells enable method=Bicubic file=/tmp/x.tif dir=/tmp"
    )
    try:
        gd = GenericDialog("Settings")
        gd.addMessage("Configure")
        gd.addNumericField("Sigma:", 1.0, 2)
        gd.addStringField("Label:", "none", 10)
        gd.addCheckbox("Enable", False)
        gd.addChoice("Method:", ["Nearest", "Bicubic"], "Nearest")
        gd.addChoice("Mode:", ["Fast", "Accurate"], "Fast")
        gd.addFileField("File:", "")
        gd.addDirectoryField("Dir:", "")
        gd.addSlider("Gain:", 0.0, 10.0, 5.0)
        gd.showDialog()

        assert not gd.wasCanceled()
        assert gd.wasOKed()
        assert gd.getNextNumber() == pytest.approx(2.5)
        assert gd.getNextNumber() == pytest.approx(5.0)
        assert gd.getNextString() == "cells"
        assert gd.getNextString() == "/tmp/x.tif"
        assert gd.getNextString() == "/tmp"
        assert gd.getNextBoolean() is True
        assert gd.getNextChoice() == "Bicubic"
        assert gd.getNextChoiceIndex() == 0
    finally:
        _ij1_macro.set_options(None)

    r = Roi(2, 3, 10, 20)
    assert r.getBounds() == (2, 3, 10, 20)
    assert r.getFloatBounds() == (2.0, 3.0, 10.0, 20.0)
    assert r.getType() == Roi.RECTANGLE
    assert r.getTypeAsString() == "Rectangle"
    assert r.contains(5, 5)
    assert not r.contains(0, 0)
    assert r.getLength() == pytest.approx(60.0)
    r.setName("rect1")
    assert r.getName() == "rect1"
    r.setStrokeColor((255, 0, 128))
    assert r.getStrokeColor() == (255, 0, 128)
    r.setFillColor("cyan")
    assert r.getFillColor() == (0, 255, 255)
    assert r.getStrokeColor() is None
    r.setStrokeWidth(3.0)
    assert r.getStrokeWidth() == pytest.approx(3.0)
    r.setLocation(4, 5)
    assert r.getBounds() == (4, 5, 10, 20)
    cloned = r.clone()
    assert cloned == r and unwrap(cloned) is not unwrap(r)

    oval = OvalRoi(1, 1, 6, 8)
    assert oval.getType() == Roi.OVAL
    assert oval.getFeretsDiameter() == pytest.approx(8.0)
    assert len(oval.getFeretValues()) == 16

    poly = PolygonRoi([0, 4, 4, 0], [0, 0, 3, 3], 4, Roi.POLYGON)
    assert poly.getType() == Roi.POLYGON
    assert len(poly.getPolygon()[0]) == 4
    assert len(poly.getFloatPolygon()[0]) == 4
    assert len(poly.getConvexHull()[0]) >= 3

    line = Line(0, 0, 3, 4)
    assert line.getType() == Roi.LINE
    assert line.getLength() == pytest.approx(5.0)

    pt = PointRoi(5, 7)
    assert pt.getType() == Roi.POINT
    pts = PointRoi([1, 5], [2, 6])
    assert len(pts.getPolygon()[0]) == 2

    ovl = Overlay()
    ovl.add(r, name="first")
    ovl.add(oval)
    assert ovl.size() == 2 and len(ovl) == 2
    assert ovl.getIndex("first") == 0
    assert ovl[0] == r
    assert isinstance(ovl.get(1), OvalRoi)
    assert len(ovl.toArray()) == 2
    dup_ovl = ovl.duplicate()
    assert dup_ovl.size() == 2 and unwrap(dup_ovl.get(0)) is not unwrap(ovl.get(0))
    ovl.remove("first")
    assert ovl.size() == 1
    ovl.clear()
    assert ovl.size() == 0


def test_ij_io_and_dialogs(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    arr = np.full((6, 6), 120, dtype=np.uint8)
    imp = ImagePlus("io_img", arr)
    tif_path = tmp_path / "img.tif"
    png_path = tmp_path / "img.png"
    bmp_path = tmp_path / "img.bmp"
    pgm_path = tmp_path / "img.pgm"
    txt_path = tmp_path / "img.csv"
    raw_path = tmp_path / "img.raw"
    zip_path = tmp_path / "img.zip"
    fits_path = tmp_path / "img.fits"

    jpg_path = tmp_path / "img.jpg"
    gif_path = tmp_path / "img.gif"
    fs = FileSaver(imp)
    assert fs.saveAsTiff(str(tif_path)) is True
    assert fs.saveAsPng(str(png_path)) is True
    assert fs.saveAsJpeg(str(jpg_path)) is True
    assert fs.saveAsGif(str(gif_path)) is True
    assert fs.saveAsBmp(str(bmp_path)) is True
    assert fs.saveAsPgm(str(pgm_path)) is True
    assert fs.saveAsText(str(txt_path)) is True
    assert fs.saveAsRaw(str(raw_path)) is True
    assert fs.saveAsZip(str(zip_path)) is True
    assert fs.saveAsFits(str(fits_path)) is True
    assert "ImageJ=" in fs.getDescriptionString()

    stack_imp = IJ.createImage("stk", "8-bit black", 4, 4, 2)
    stack_tif = tmp_path / "stack.tif"
    assert FileSaver(stack_imp).saveAsTiffStack(str(stack_tif)) is True
    assert stack_tif.is_file()

    opener = Opener()
    assert opener.getFileType(str(tif_path)) == Opener.TIFF
    assert opener.getFileType(str(png_path)) == Opener.PNG
    opened = opener.openImage(str(tif_path))
    assert opened is not None and np.array_equal(opened.plane(), arr)

    _ij1_interp.Interpreter.set_batch_mode(True)
    try:
        opened_show = opener.open(str(png_path))
        assert opened_show is not None and opened_show.getWidth() == 6
        if opened_show is not None:
            opened_show.close()
    finally:
        WindowManager.setTempCurrentImage(None)
        _ij1_interp.Interpreter.set_batch_mode(False)

    _ij1_macro.set_options(f"path={tif_path}")
    try:
        od = OpenDialog("Open TIFF")
        assert od.getFileName() == "img.tif"
        assert pathlib.Path(od.getPath()) == tif_path
        sd = SaveDialog("Save As", "default", ".tif")
        assert sd.getFileName() == "img.tif"
        assert pathlib.Path(SaveDialog.getPath(imp, ".tif")) == tif_path
    finally:
        _ij1_macro.set_options(None)

    monkeypatch.setattr(_ij1_dc, "show_listener", lambda _title, _d: str(tmp_path))
    dc = DirectoryChooser("Choose Dir")
    assert dc.getDirectory().rstrip("/\\") == str(tmp_path).rstrip("/\\")


def test_ij_measure_and_roi_manager(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert Measurements.AREA == _ij1_measurements.AREA
    assert Measurements.MEAN == _ij1_measurements.MEAN
    assert Measurements.ALL_STATS == _ij1_measurements.ALL_STATS

    rt = ResultsTable()
    rt.incrementCounter()
    rt.addValue("Score", 12.5)
    rt.setValue("Label", 0, "roi_a")
    assert rt.size() == 1 and rt.getCounter() == 1
    assert rt.getValue("Score", 0) == pytest.approx(12.5)
    assert rt.getStringValue("Label", 0) == "roi_a"
    assert "Score" in rt.getColumnHeadings()
    assert rt.columnExists(rt.getColumnIndex("Score")) is True

    csv_path = tmp_path / "results.csv"
    assert rt.save(str(csv_path)) is True
    reloaded = ResultsTable.open(str(csv_path))
    assert reloaded is not None and reloaded.getValue("Score", 0) == pytest.approx(12.5)
    rt.reset()
    assert rt.size() == 0

    cal = Calibration()
    cal.pixelWidth = 0.5
    cal.pixelHeight = 0.5
    cal.pixelDepth = 2.0
    cal.setUnit("um")
    assert cal.getUnit() == "µm"
    assert cal.scaled() is True
    assert cal.getX(4.0) == pytest.approx(2.0)
    assert cal.getY(6.0) == pytest.approx(3.0)

    imp = ImagePlus("cal", np.zeros((16, 16), dtype=np.uint8))
    imp.setCalibration(cal)
    assert imp.getCalibration().pixelWidth == pytest.approx(0.5)
    assert Line(0, 0, 4, 0).getLength(imp.getCalibration()) == pytest.approx(2.0)

    _ij1_rm.reset_statics()
    ResultsTable.getResultsTable().reset()
    try:
        rm = RoiManager.getRoiManager()
        assert RoiManager.getInstance() == rm
        r1 = Roi(1, 1, 4, 4)
        r2 = OvalRoi(6, 6, 4, 4)
        assert rm.addRoi(r1) is True
        assert rm.addRoi(r2) is True
        assert rm.getCount() == 2
        assert rm.getRoi(0).getBounds() == (1, 1, 4, 4)
        assert len(rm.getRoisAsArray()) == 2
        rm.select(0)
        rm.rename(0, "spot-1")
        assert rm.getRoi(0).getName() == "spot-1"
        rm.deselect()

        roi_zip = tmp_path / "rois.zip"
        assert rm.save(str(roi_zip)) is True
        capsys.readouterr()
        assert rm.runCommand(imp, "Measure") is True
        measured_out = capsys.readouterr().out
        assert "\t4\t" in measured_out and "\t3\t" in measured_out
        assert ResultsTable.getResultsTable().size() == 1

        rm.reset()
        assert rm.getCount() == 0
        assert rm.open(str(roi_zip)) is True
        assert rm.getCount() == 2
        rm.close()
    finally:
        ResultsTable.getResultsTable().reset()
        _ij1_rm.reset_statics()


def test_wrappers_reject_unmapped_attrs_and_keep_ij1_clean() -> None:
    imp_raw = _ij1_ip.ImagePlus.from_array("clean", np.zeros((4, 4), dtype=np.uint8))
    imp_wrap = wrap_imp(imp_raw)
    assert unwrap(imp_wrap) is imp_raw
    assert imp_wrap == imp_raw and imp_raw == imp_wrap
    assert hash(imp_wrap) == hash(imp_raw)

    roi_raw = _ij1_roi.Roi(0, 0, 3, 3)
    roi_w = wrap_roi(roi_raw)
    assert unwrap(roi_w) is roi_raw
    assert roi_w == roi_raw
    assert unwrap(None) is None

    for target in (
        IJ,
        WindowManager,
        Prefs,
        imp_wrap,
        roi_w,
        OvalRoi(0, 0, 2, 2),
        PolygonRoi([0, 2, 2], [0, 0, 2], Roi.POLYGON),
        Line(0, 0, 2, 2),
        PointRoi(1, 1),
        Overlay(),
        GenericDialog("x"),
        Opener(),
        FileSaver(imp_wrap),
        ResultsTable(),
        Calibration(),
        RoiManager(),
    ):
        with pytest.raises(AttributeError):
            _ = target.nonExistentFijiMethod123

    camel_attrs = [
        name
        for name in dir(imp_raw)
        if not name.startswith("_") and any(ch.isupper() for ch in name)
    ]
    assert camel_attrs == []


def test_wrap_processor_returns_process_facade_not_bare_plane() -> None:
    import ij as _ij_pkg
    import ij.process as _ij_process

    assert _ij_pkg._wrap_processor(None) is None

    imp = ImagePlus("t", np.zeros((8, 8), dtype=np.uint8))
    ip = imp.getProcessor()
    assert isinstance(ip, _ij_process.ByteProcessor)
    assert isinstance(ip, _ij_process.ImageProcessor)


def test_wrap_processor_does_not_swallow_import_error(monkeypatch) -> None:
    import ij as _ij_pkg

    def _boom(plane):
        raise ImportError("boom")

    monkeypatch.setattr(_ij_pkg, "_ij_wrap_processor", _boom)
    imp = ImagePlus("t", np.zeros((8, 8), dtype=np.uint8))
    with pytest.raises(ImportError, match="boom"):
        imp.getProcessor()
