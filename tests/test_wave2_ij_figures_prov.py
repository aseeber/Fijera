"""Wave 2 Track 4 tests: ``src/ij/`` Jython idioms, vector SVG figures, and provenance YAML."""
from __future__ import annotations

import base64
import datetime
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import ij
import ij.gui
import ij.io
import ij.measure
import ij.plugin
import ij.plugin.filter
import ij.plugin.frame
import ij.process
import ij.text
from fijera import api
from ij import IJ, CompositeImage, ImagePlus, ImageStack, WindowManager
from ij.gui import (
    FloatPolygon,
    FloatRectangle,
    Polygon,
    PolygonRoi,
    Rectangle,
    Roi,
    Toolbar,
)
from ij.io import FileInfo, RoiDecoder, RoiEncoder
from ij.measure import CurveFitter, ResultsTable
from ij.plugin import (
    ContrastEnhancer,
    Filters3D,
    GaussianBlur3D,
    LutLoader,
    Scaler,
    Slicer,
    StackCombiner,
    SubstackMaker,
    Thresholder,
)
from ij.plugin.filter import (
    Binary,
    Filler,
    Filters,
    Rotator,
    ThresholdToSelection,
    Translator,
)
from ij.plugin.frame import RoiManager
from ij.process import (
    LUT,
    ByteProcessor,
    ImageConverter,
    StackConverter,
    StackProcessor,
)
from ij.text import TextPanel, TextWindow
from pyfiji.ext import pipeline, reproducibility
from pyfiji.ij1 import (
    analyzer as _ij1_analyzer,
    ij as _ij1_ij,
    macro as _ij1_macro,
    prefs as _ij1_prefs,
    toolbar as _ij1_toolbar,
    window_manager as _ij1_wm,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_ij_state(tmp_path: pathlib.Path):
    _ij1_prefs.reset()
    _ij1_prefs.set_home_dir(str(tmp_path))
    _ij1_wm.WindowManager.reset()
    _ij1_ij.IJ.cleanup()
    _ij1_ij.IJ.logs.clear()
    _ij1_analyzer.get_results_table().reset()
    _ij1_macro.reset_abort()
    _ij1_macro.set_options(None)
    _ij1_toolbar.reset_tools()
    yield
    _ij1_wm.WindowManager.reset()
    _ij1_ij.IJ.cleanup()
    _ij1_ij.IJ.logs.clear()
    _ij1_analyzer.get_results_table().reset()
    _ij1_macro.reset_abort()
    _ij1_macro.set_options(None)
    _ij1_toolbar.reset_tools()


# ---------------------------------------------------------------------------
# 0. Zero-Qt & provenance docstring contracts
# ---------------------------------------------------------------------------
def test_zero_qt_subprocess_for_ij_and_reporting_reproducibility() -> None:
    assert ij.text.__doc__ is not None
    assert ij.text.__doc__.startswith("NOT A TRANSCRIPTION — ")

    code = (
        "import sys; "
        "import ij, ij.gui, ij.process, ij.measure, ij.io, ij.text, "
        "ij.plugin, ij.plugin.filter, ij.plugin.frame, "
        "fijera.api, pyfiji.ext.reporting, pyfiji.ext.reproducibility; "
        "qt = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') "
        "or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]; "
        "assert not qt, f'Unexpected Qt modules: {qt}'"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=25,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 1. Task 1: Java-compatible Rectangle & Polygon + high-frequency IJ1 methods
# ---------------------------------------------------------------------------
def test_roi_get_bounds_and_get_polygon_java_idioms_and_tuple_compat() -> None:
    r = Roi(5, 8, 20, 12)
    b = r.getBounds()
    assert isinstance(b, Rectangle)
    assert isinstance(b, tuple)
    assert (b.x, b.y, b.width, b.height) == (5, 8, 20, 12)
    assert (b.getX(), b.getY(), b.getWidth(), b.getHeight()) == (5.0, 8.0, 20.0, 12.0)
    assert b == (5, 8, 20, 12)
    x, y, w, h = b
    assert (x, y, w, h) == (5, 8, 20, 12)
    assert b[2] == 20
    assert b.contains(10, 10)
    assert not b.contains(4, 10)
    assert b.intersects(Rectangle(15, 10, 10, 10))
    assert not b.intersects(Rectangle(30, 30, 5, 5))
    assert not b.isEmpty()
    assert Rectangle(0, 0, 0, 5).isEmpty()

    fb = r.getFloatBounds()
    assert isinstance(fb, FloatRectangle)
    assert (fb.x, fb.y, fb.width, fb.height) == (5.0, 8.0, 20.0, 12.0)
    assert fb == (5.0, 8.0, 20.0, 12.0)

    poly_roi = PolygonRoi([2, 10, 10, 2], [3, 3, 9, 9], 4, Roi.POLYGON)
    p = poly_roi.getPolygon()
    assert isinstance(p, Polygon)
    assert isinstance(p, tuple)
    assert p.npoints == 4
    assert p.xpoints == [2, 10, 10, 2]
    assert p.ypoints == [3, 3, 9, 9]
    assert p[0] == [2, 10, 10, 2]
    assert p[1] == [3, 3, 9, 9]
    xs, ys = p
    assert (xs, ys) == ([2, 10, 10, 2], [3, 3, 9, 9])
    pb = p.getBounds()
    assert isinstance(pb, Rectangle)
    assert (pb.x, pb.y, pb.width, pb.height) == (2, 3, 8, 6)
    assert p.contains(5, 5)
    assert not p.contains(0, 0)

    fp = poly_roi.getFloatPolygon()
    assert isinstance(fp, FloatPolygon)
    assert fp.npoints == 4
    assert len(fp.xpoints) == 4 and len(fp.ypoints) == 4
    assert fp.getFloatBounds() == (2.0, 3.0, 8.0, 6.0)
    fp_dup = fp.duplicate()
    assert fp_dup == fp and fp_dup is not fp

    # PolygonRoi(Polygon, type) constructor overload
    poly_roi2 = PolygonRoi(Polygon([0, 6, 6], [0, 0, 6]), Roi.POLYGON)
    assert poly_roi2.getPolygon().npoints == 3

    # Roi metadata & positioning methods
    r.setName("cell_1")
    assert r.getName() == "cell_1"
    assert r.getType() == Roi.RECTANGLE
    assert r.getTypeAsString() == "Rectangle"
    r.setPosition(2, 3, 4)
    assert (r.getCPosition(), r.getZPosition(), r.getTPosition()) == (2, 3, 4)
    r.setPosition(5)
    assert r.getPosition() == 5
    r.setStrokeColor("red")
    assert r.getStrokeColor() == (255, 0, 0)
    r.setStrokeWidth(2.5)
    assert r.getStrokeWidth() == pytest.approx(2.5)


def test_imageplus_hyperstack_position_and_display_mode_methods() -> None:
    arr = np.arange(2 * 3 * 2 * 8 * 8, dtype=np.uint8).reshape(2, 3, 2, 8, 8)
    imp = ImagePlus("hyper", arr)
    imp.setDimensions(2, 3, 2)
    assert imp.isHyperStack() is True
    assert imp.getStackIndex(1, 1, 1) == 1
    assert imp.getStackIndex(2, 2, 1) == 4
    assert imp.getStackIndex(2, 3, 2) == 12

    imp.setC(2)
    imp.setZ(3)
    imp.setT(2)
    assert (imp.getC(), imp.getZ(), imp.getT()) == (2, 3, 2)
    assert imp.getCurrentSlice() == 12

    imp.setPositionWithoutUpdate(1, 2, 1)
    assert (imp.getC(), imp.getZ(), imp.getT()) == (1, 2, 1)
    assert imp.getCurrentSlice() == imp.getStackIndex(1, 2, 1)

    assert imp.getDisplayMode() == CompositeImage.GRAYSCALE
    imp.setDisplayMode(CompositeImage.COLOR)
    assert imp.getDisplayMode() == CompositeImage.COLOR
    imp.setDisplayMode("composite")
    assert imp.getDisplayMode() == CompositeImage.COMPOSITE

    comp = CompositeImage(imp, CompositeImage.COMPOSITE)
    assert comp.getDisplayMode() == CompositeImage.COMPOSITE
    comp.setDisplayMode(CompositeImage.GRAYSCALE)
    assert comp.getDisplayMode() == CompositeImage.GRAYSCALE


def test_image_processor_threshold_mask_lut_and_filters() -> None:
    arr = np.zeros((16, 16), dtype=np.uint8)
    arr[4:12, 4:12] = 220
    imp = ImagePlus("proc_test", arr)
    ip = imp.getProcessor()

    assert ip.isThreshold() is False
    ip.setAutoThreshold("Otsu dark")
    assert ip.isThreshold() is True
    assert ip.getMinThreshold() > 0.0
    assert ip.getMaxThreshold() == pytest.approx(255.0)

    mask = ip.createMask()
    assert isinstance(mask, ByteProcessor)
    assert mask.get(0, 0) == 0
    assert mask.get(8, 8) == 255

    ip.resetThreshold()
    assert ip.isThreshold() is False
    with pytest.raises(ValueError, match="not thresholded"):
        ip.createMask()

    # LUT get/set/invert
    default_lut = ip.getLut()
    assert isinstance(default_lut, LUT)
    assert default_lut.isInvertedLut() is False
    ip.invertLut()
    assert ip.getLut().isInvertedLut() is True
    red_lut = LUT.createLutFromColor("red")
    ip.setLut(red_lut)
    assert ip.getLut().getRed(255) == 255
    assert ip.getLut().getGreen(255) == 0

    # Filters, stats, histogram, duplicate
    dup = ip.duplicate()
    assert dup.getWidth() == 16 and dup.getHeight() == 16
    assert int(dup.getHistogram().sum()) == 256
    assert dup.getStatistics().max == pytest.approx(220.0)
    dup.blurGaussian(1.0)
    dup.medianFilter()
    dup.dilate()
    dup.erode()
    dup.autoThreshold()
    assert set(np.unique(dup.toNumpy()).tolist()) <= {0, 255}


def test_ij_utilities_results_table_and_roi_manager_multi_measure() -> None:
    arr = np.zeros((3, 12, 12), dtype=np.uint8)
    arr[0, 2:6, 2:6] = 50
    arr[1, 2:6, 2:6] = 100
    arr[2, 2:6, 2:6] = 150
    imp = ImagePlus("stack_mm", arr)
    imp.setDimensions(1, 3, 1)
    imp.show()

    # IJ.pad
    assert IJ.pad(7, 4) == "0007"
    assert IJ.pad("42", 5) == "00042"
    assert IJ.pad(12345, 3) == "12345"

    # IJ.setTool & Toolbar
    IJ.setTool("oval")
    assert Toolbar.getToolId() == Toolbar.OVAL
    assert "oval" in IJ.getToolName().lower()
    Toolbar.getInstance().setTool(Toolbar.WAND)
    assert Toolbar.getToolId() == Toolbar.WAND
    Toolbar.setForegroundColor((10, 20, 30))
    assert Toolbar.getForegroundColor() == (10, 20, 30)
    Toolbar.setBackgroundColor((40, 50, 60))
    assert Toolbar.getBackgroundColor() == (40, 50, 60)

    # IJ.setRawThreshold & IJ.makeRectangle & IJ.selectWindow
    IJ.setRawThreshold(imp, 40, 120)
    assert imp.isThreshold() is True
    assert imp.getProcessor().getMinThreshold() == pytest.approx(40.0)
    assert imp.getProcessor().getMaxThreshold() == pytest.approx(120.0)

    IJ.makeRectangle(imp, 2, 2, 4, 4)
    assert imp.getRoi().getBounds() == (2, 2, 4, 4)
    IJ.selectWindow(imp.getID())
    assert WindowManager.getCurrentImage() == imp
    IJ.selectWindow("stack_mm")
    assert WindowManager.getCurrentImage() == imp

    # ResultsTable methods + headless show()
    rt = ResultsTable()
    rt.addRow()
    rt.setValue("Area", 0, 16.0)
    rt.addRow()
    rt.setValue("Area", 1, 32.0)
    assert rt.getValueAsDouble("Area", 0) == pytest.approx(16.0)
    assert rt.getValueAsDouble(rt.getColumnIndex("Area"), 1) == pytest.approx(32.0)
    rt.deleteRow(0)
    assert rt.size() == 1
    assert rt.getValueAsDouble("Area", 0) == pytest.approx(32.0)
    rt.show("CustomStats")
    fetched = ResultsTable.getResultsTable("CustomStats")
    assert fetched is not None and fetched.size() == 1
    rt.show("Results")
    assert ResultsTable.getResultsTable().size() == 1

    # RoiManager.multiMeasure
    rm = RoiManager()
    rm.addRoi(Roi(2, 2, 4, 4))
    rm.addRoi(Roi(7, 7, 3, 3))
    mm_rt = rm.multiMeasure(imp)
    assert isinstance(mm_rt, ResultsTable)
    assert mm_rt.size() == 3


def test_ij_reexported_layer_a_classes(tmp_path: pathlib.Path) -> None:
    # ij.process: ImageConverter, StackConverter, StackProcessor
    imp8 = ImagePlus("conv", np.full((8, 8), 100, dtype=np.uint8))
    ImageConverter.setDoScaling(False)
    assert ImageConverter.getDoScaling() is False
    ImageConverter(imp8).convertToGray32()
    assert imp8.getBitDepth() == 32
    ImageConverter(imp8).convertToGray16()
    assert imp8.getBitDepth() == 16
    ImageConverter.setDoScaling(True)

    stk_imp = ImagePlus("stk_conv", np.full((3, 8, 8), 50, dtype=np.uint8))
    stk_imp.setDimensions(1, 3, 1)
    StackConverter(stk_imp).convertToGray32()
    assert stk_imp.getBitDepth() == 32

    base_stack = stk_imp.getStack()
    cropped = StackProcessor(base_stack.duplicate()).crop(1, 1, 4, 5)
    assert isinstance(cropped, ImageStack)
    assert (cropped.getWidth(), cropped.getHeight(), cropped.getSize()) == (4, 5, 3)
    resized = StackProcessor(base_stack.duplicate()).resize(4, 4)
    assert (resized.getWidth(), resized.getHeight()) == (4, 4)
    rot_l = StackProcessor(base_stack.duplicate()).rotateLeft()
    assert (rot_l.getWidth(), rot_l.getHeight()) == (8, 8)

    # ij.plugin: Thresholder, ContrastEnhancer, Filters3D, Slicer, SubstackMaker,
    #            StackCombiner, Scaler, LutLoader, GaussianBlur3D
    bin_arr = np.zeros((10, 10), dtype=np.uint8)
    bin_arr[2:7, 2:7] = 200
    bin_imp = ImagePlus("thresh", bin_arr)
    IJ.setRawThreshold(bin_imp, 100, 255)
    mask_bp = Thresholder.createMask(bin_imp)
    assert isinstance(mask_bp, ByteProcessor)
    assert mask_bp.get(4, 4) == 255 and mask_bp.get(0, 0) == 0
    Thresholder.setMethod("Otsu")
    Thresholder.setBackground("Dark")

    ce = ContrastEnhancer()
    ce.setNormalize(True)
    ce.stretchHistogram(bin_imp, 0.35)

    vol_imp = ImagePlus("vol3d", np.full((4, 8, 8), 40, dtype=np.uint8))
    vol_imp.setDimensions(1, 4, 1)
    f3d_out = Filters3D.filter(vol_imp.getStack(), Filters3D.MEAN, 1.0, 1.0, 1.0)
    assert isinstance(f3d_out, ImageStack)
    assert f3d_out.getSize() == 4

    sub = SubstackMaker.run(vol_imp, "1-2")
    assert isinstance(sub, ImagePlus) and sub.getStackSize() == 2
    sub2 = SubstackMaker().makeSubstack(vol_imp, "2-4")
    assert sub2.getStackSize() == 3

    scomb = StackCombiner()
    sub_stack = sub.getStack()
    h_comb = scomb.combineHorizontally(sub_stack.duplicate(), sub_stack.duplicate())
    assert h_comb.getWidth() == 16 and h_comb.getHeight() == 8
    v_comb = scomb.combineVertically(sub_stack.duplicate(), sub_stack.duplicate())
    assert v_comb.getWidth() == 8 and v_comb.getHeight() == 16

    scaled = Scaler.resize(vol_imp, 4, 4, 4, "none")
    assert isinstance(scaled, ImagePlus)
    assert (scaled.getWidth(), scaled.getHeight(), scaled.getStackSize()) == (4, 4, 4)

    fire_lut = LutLoader.getLut("fire")
    assert isinstance(fire_lut, LUT) and fire_lut.getMapSize() == 256

    GaussianBlur3D.blur(vol_imp, 1.0, 1.0, 1.0)
    GaussianBlur3D.blurZ(vol_imp.getStack(), 1.0)

    slicer = Slicer()
    assert slicer is not None

    # ij.plugin.filter: ThresholdToSelection, Filler, Rotator, Translator, Filters, Binary
    tts_imp = ImagePlus("tts", bin_arr.copy())
    IJ.setRawThreshold(tts_imp, 100, 255)
    tts_roi = ThresholdToSelection.run(tts_imp)
    assert tts_roi is not None and tts_roi.getBounds() == (2, 2, 5, 5)
    tts = ThresholdToSelection()
    tts_roi2 = tts.convert(tts_imp.getProcessor())
    assert tts_roi2 is not None and tts_roi2.getBounds() == (2, 2, 5, 5)

    for cls in (Filler, Rotator, Translator, Filters, Binary):
        inst = cls()
        assert inst is not None
    Filters.setSD(3.5)
    assert Filters.getSD() == pytest.approx(3.5)

    # ij.io: RoiEncoder, RoiDecoder, FileInfo
    roi_path = tmp_path / "test_box.roi"
    orig_roi = Roi(3, 4, 12, 15)
    RoiEncoder(roi_path).write(orig_roi)
    assert roi_path.is_file()
    decoded = RoiDecoder.open(roi_path)
    assert decoded.getBounds() == (3, 4, 12, 15)
    raw_bytes = RoiEncoder.saveAsByteArray(orig_roi)
    assert raw_bytes is not None
    assert RoiDecoder.openFromByteArray(raw_bytes).getBounds() == (3, 4, 12, 15)

    fi = FileInfo()
    fi.width = 64
    fi.height = 32
    fi.fileType = FileInfo.GRAY16_UNSIGNED
    assert fi.width == 64 and fi.getBytesPerPixel() == 2
    imp_fi = bin_imp.getFileInfo()
    assert isinstance(imp_fi, FileInfo)
    assert imp_fi.width == 10 and imp_fi.height == 10

    # ij.measure: CurveFitter
    xs = [0.0, 1.0, 2.0, 3.0, 4.0]
    ys = [2.0, 5.0, 8.0, 11.0, 14.0]
    cf = CurveFitter(xs, ys)
    cf.doFit(CurveFitter.STRAIGHT_LINE)
    params = cf.getParams()
    assert params[0] == pytest.approx(2.0, abs=1e-4)
    assert params[1] == pytest.approx(3.0, abs=1e-4)
    assert cf.getRSquared() == pytest.approx(1.0, abs=1e-6)
    assert CurveFitter.getFitCode("Straight Line") == CurveFitter.STRAIGHT_LINE
    assert len(CurveFitter.getSortedFitList()) >= 10

    # ij.text: TextWindow & TextPanel (headless)
    tw = TextWindow("LogTable", "ColA\tColB", "1\t2\n3\t4", 400, 250)
    assert tw.getTitle() == "LogTable"
    tp = tw.getTextPanel()
    assert isinstance(tp, TextPanel)
    assert tp.getLineCount() == 2
    tw.append("5\t6")
    assert tp.getLineCount() == 3
    assert WindowManager.getWindow("LogTable") is not None
    tw.rename("RenamedTable")
    assert tw.getTitle() == "RenamedTable"
    tw.close()
    assert WindowManager.getWindow("RenamedTable") is None

    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("line one\nline two\n", encoding="utf-8")
    tw_file = TextWindow(str(txt_file), 300, 200)
    assert tw_file.getTextPanel().getLineCount() == 2
    tw_file.close()


# ---------------------------------------------------------------------------
# 2. Task 2: Publication-grade vector SVG figure builder & export
# ---------------------------------------------------------------------------
def _make_multichannel_imp():
    arr = np.zeros((1, 1, 2, 40, 50), dtype=np.uint16)
    arr[0, 0, 0, 10:25, 10:25] = 4000
    arr[0, 0, 1, 18:35, 22:42] = 6000
    imp = api.from_numpy(
        arr,
        title="cells_dual",
        channel_names=["DAPI", "GFP <488>"],
        channel_colors=["#00FFFF", "#00FF00"],
    )
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.5, unit="µm")
    return imp


def test_build_figure_svg_full_features_and_xml_validity() -> None:
    imp = _make_multichannel_imp()
    svg = api.build_figure_svg(
        imp,
        include_merge=True,
        layout="row",
        panel_width_px=160,
        title='Sample Figure <1> & "Controls"',
        scale_bar_length=10.0,
        inset_roi=Roi(12, 12, 16, 16),
        inset_zoom=2.5,
        colorbar="vertical",
        colorbar_label="Intensity (a.u.)",
    )

    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")

    ns = {"svg": "http://www.w3.org/2000/svg"}
    # 2 channels + Merge + Inset callout = 4 panels
    images = root.findall(".//svg:image", ns)
    assert len(images) == 4
    for img_el in images:
        href = img_el.attrib["href"]
        assert href.startswith("data:image/png;base64,")
        raw = base64.b64decode(href.split(",", 1)[1])
        assert raw.startswith(b"\x89PNG\r\n\x1a\n")

    # Bold panel letters A, B, C, D
    labels = [el.text for el in root.findall(".//*[@class='figure-panel-label']")]
    assert labels == ["A", "B", "C", "D"]

    # Channel titles resolved via _resolve_imp_channels + Merge + Inset
    titles = [el.text for el in root.findall(".//*[@class='figure-panel-title']")]
    assert titles == ["DAPI", "GFP <488>", "Merge", "Inset (2.5x)"]

    # Vector scale bar + text label
    sb_rects = root.findall(".//*[@class='figure-scale-bar']")
    sb_labels = [el.text for el in root.findall(".//*[@class='figure-scale-bar-label']")]
    assert len(sb_rects) == 1
    assert sb_labels == ["10 µm"]

    # Inset highlight box + callout frame
    assert len(root.findall(".//*[@class='figure-inset-box']")) == 1
    assert len(root.findall(".//*[@class='figure-inset-callout']")) == 1

    # Vertical LUT colorbar with linearGradient stops and min/max tick labels
    grad = root.find(".//svg:linearGradient[@id='figure-colorbar-grad']", ns)
    assert grad is not None
    assert len(grad.findall("svg:stop", ns)) == 16
    cb_group = root.find(".//*[@class='figure-colorbar']")
    assert cb_group is not None and cb_group.attrib["data-orientation"] == "vertical"
    cb_ticks = [el.text for el in root.findall(".//*[@class='figure-colorbar-tick-label']")]
    assert len(cb_ticks) == 2
    cb_title = root.find(".//*[@class='figure-colorbar-title']")
    assert cb_title is not None and cb_title.text == "Intensity (a.u.)"


def test_build_figure_svg_layouts_custom_panels_horizontal_colorbar_and_validation() -> None:
    imp = _make_multichannel_imp()

    # Column and grid layouts + horizontal colorbar + custom unit
    svg_col = api.build_figure_svg(
        imp,
        layout="column",
        colorbar="horizontal",
        scale_bar_length=5.0,
        scale_bar_unit="um",
        panel_labels=False,
    )
    root_col = ET.fromstring(svg_col)
    assert root_col.find(".//*[@class='figure-colorbar']").attrib["data-orientation"] == "horizontal"
    assert root_col.findall(".//*[@class='figure-panel-label']") == []
    assert [el.text for el in root_col.findall(".//*[@class='figure-scale-bar-label']")] == ["5 um"]

    svg_grid = api.build_figure_svg(imp, layout="grid", inset_roi=(5, 5, 12, 12))
    root_grid = ET.fromstring(svg_grid)
    assert len(root_grid.findall(".//*[@class='figure-panel']")) == 4

    # Custom panel list + ij.ImagePlus wrapper + degenerate NaN image (zero warnings)
    p1 = np.linspace(0, 255, 20 * 24, dtype=np.float32).reshape(20, 24)
    p2 = np.full((20, 24), np.nan, dtype=np.float32)
    svg_custom = api.build_figure_svg(
        [("Gradient", p1), ("AllNaN", p2)],
        layout="row",
        colorbar=True,
        colorbar_range=(0.0, 255.0),
    )
    root_c = ET.fromstring(svg_custom)
    assert [el.text for el in root_c.findall(".//*[@class='figure-panel-title']")] == ["Gradient", "AllNaN"]

    # Single-channel image does not duplicate Merge
    single = api.from_numpy(np.arange(16 * 16, dtype=np.uint8).reshape(16, 16), title="mono")
    svg_single = api.build_figure_svg(single, include_merge=True)
    assert len(ET.fromstring(svg_single).findall(".//*[@class='figure-panel']")) == 1

    # Validation errors
    with pytest.raises(ValueError, match="layout"):
        api.build_figure_svg(imp, layout="diagonal")
    with pytest.raises(ValueError, match="colorbar"):
        api.build_figure_svg(imp, colorbar="sideways")
    with pytest.raises(ValueError, match="exceeds panel width"):
        api.build_figure_svg(imp, scale_bar_length=1000.0)
    with pytest.raises(ValueError, match="at least one panel"):
        api.build_figure_svg([])


def test_export_figure_svg_and_png(tmp_path: pathlib.Path) -> None:
    imp = _make_multichannel_imp()

    svg_path = api.export_figure(
        imp,
        tmp_path / "out" / "figure1.svg",
        scale_bar_length=10.0,
        inset_roi=(10, 10, 14, 14),
        colorbar="vertical",
    )
    assert svg_path.is_file()
    raw_svg = svg_path.read_bytes()
    assert b"\r\n" not in raw_svg
    ET.fromstring(raw_svg.decode("utf-8"))

    png_path = api.export_figure(
        imp,
        tmp_path / "out" / "figure1.png",
        layout="row",
        panel_width_px=80,
        scale_bar_length=10.0,
        inset_roi=(10, 10, 14, 14),
        colorbar="horizontal",
        title="Ignored in raster cleanly",
    )
    assert png_path.is_file()
    raw_png = png_path.read_bytes()
    assert raw_png.startswith(b"\x89PNG\r\n\x1a\n")

    # Explicit format override
    explicit_svg = api.export_figure(imp, tmp_path / "figure_custom.xml", format="svg")
    assert explicit_svg.is_file()
    assert "<svg " in explicit_svg.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported figure export format"):
        api.export_figure(imp, tmp_path / "figure.pdf")


# ---------------------------------------------------------------------------
# 3. Task 3: Provenance YAML export, broadened coverage, and apply_tiled(out_path)
# ---------------------------------------------------------------------------
def test_provenance_coverage_auto_recording_and_no_double_recording(tmp_path: pathlib.Path) -> None:
    # Coverage stats across all 247 api.__all__ exports (Wave 4A+4B: 241 -> 247)
    assert len(api.__all__) == 247
    assert len(api._AUTO_PROVENANCE_COVERED) >= 200
    assert api._AUTO_PROVENANCE_COVERED.isdisjoint(api._SKIP_AUTO_PROVENANCE)

    img_arr = np.zeros((24, 24), dtype=np.float32)
    img_arr[6:18, 6:18] = 200.0
    imp = api.from_numpy(img_arr, title="cell")
    in_tif = tmp_path / "cell.ome.tif"
    api.save_ome_tiff(imp, in_tif)

    out_fig = tmp_path / "fig.svg"
    with api.record_provenance("Coverage Test") as rec:
        # Skipped query/bridge helpers must NOT record steps
        _ = api.to_numpy(imp)
        _ = api.get_calibration(imp)
        _ = api.session_info()
        _ = api.format_citation()
        _ = api.list_samples()
        assert rec.steps == []

        # Manual-provenance op must record EXACTLY once (no double recording)
        loaded = api.open_image(in_tif)
        assert [s["name"] for s in rec.steps] == ["open_image"]

        # Newly auto-covered ops across multiple domains
        smooth = api.bilateral_filter_2d(loaded, sigma_spatial=1.5)
        zp = api.z_prime_factor([100.0, 102.0, 99.0], [10.0, 11.0, 9.5])
        assert zp > 0.5
        _ = api.export_figure(smooth, out_fig, scale_bar_length=5.0)

        # Another manual-provenance op -> still exactly 1 step
        labels = api.segment_nuclei(smooth, min_area=5)
        assert labels is not None

    names = [s["name"] for s in rec.steps]
    assert names == [
        "open_image",
        "bilateral_filter_2d",
        "z_prime_factor",
        "export_figure",
        "segment_nuclei",
    ]
    assert all("elapsed_ms" in s for s in rec.steps)
    assert out_fig.is_file()


def test_provenance_to_pipeline_dict_and_yaml_roundtrip_execution(tmp_path: pathlib.Path) -> None:
    arr = np.zeros((32, 32), dtype=np.uint16)
    arr[8:24, 8:24] = 500
    imp_src = api.from_numpy(arr, title="workflow_in")
    in_path = tmp_path / "input.ome.tif"
    api.save_ome_tiff(imp_src, in_path)

    out_tif = tmp_path / "output.ome.tif"
    out_svg = tmp_path / "output_fig.svg"
    yaml_path = tmp_path / "recorded_pipeline.yaml"

    def fixed_clock() -> datetime.datetime:
        return datetime.datetime(2026, 6, 1, 12, 0, 0, tzinfo=datetime.timezone.utc)
    with reproducibility.ProvenanceRecorder("Replay Workflow", clock=fixed_clock) as rec:
        opened = api.open_image(in_path)
        filtered = api.bilateral_filter_2d(opened, sigma_spatial=1.2)
        api.save_ome_tiff(filtered, out_tif)
        api.export_figure(filtered, out_svg, scale_bar_length=4.0)

    spec = rec.to_pipeline_dict()
    assert spec["version"] == 1
    assert spec["name"] == "Replay Workflow"
    assert len(spec["steps"]) == 4
    assert spec["steps"][0]["op"] == "open"
    assert spec["steps"][1]["op"] == "api.bilateral_filter_2d"
    assert spec["steps"][1]["inputs"] == f"${{{spec['steps'][0]['id']}}}"
    assert spec["steps"][2]["op"] == "save_ome_tiff"
    assert spec["steps"][2]["inputs"] == f"${{{spec['steps'][1]['id']}}}"
    assert spec["steps"][3]["op"] == "api.export_figure"
    assert spec["steps"][3]["inputs"] == f"${{{spec['steps'][1]['id']}}}"

    # Must validate cleanly with zero errors!
    assert api.validate_pipeline(spec) == []

    # Export to YAML, check LF endings, parse back, dry-run, and re-execute!
    yaml_text = rec.to_pipeline_yaml(yaml_path)
    assert yaml_path.is_file()
    raw = yaml_path.read_bytes()
    assert b"\r\n" not in raw
    assert "version: 1\n" in yaml_text

    loaded_spec = pipeline.load_pipeline(yaml_path)
    assert loaded_spec["version"] == 1
    assert api.validate_pipeline(loaded_spec) == []

    plan = api.run_pipeline(yaml_path, dry_run=True)
    assert plan.dry_run is True
    assert len(plan.steps) == 4

    # Remove outputs then replay the recorded YAML pipeline end-to-end!
    out_tif.unlink()
    out_svg.unlink()
    replay = api.run_pipeline(yaml_path)
    assert not replay.dry_run
    assert all(s["status"] == "ok" for s in replay.steps)
    assert out_tif.is_file()
    assert out_svg.is_file()
    ET.fromstring(out_svg.read_text(encoding="utf-8"))


def test_apply_tiled_out_path_cross_track_contract(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arr = np.arange(32 * 32, dtype=np.float32).reshape(32, 32)
    # Default out_path=None runs cleanly against current ext/volumes.apply_tiled
    out_mem = api.apply_tiled(arr, lambda tile: tile * 2.0, tile_size=16, overlap=4)
    assert isinstance(out_mem, np.ndarray)
    np.testing.assert_allclose(out_mem, arr * 2.0)

    # Non-None out_path forwards out_path=... to ext/volumes.apply_tiled
    seen: dict[str, object] = {}

    def _stub_apply_tiled(image, fn, **kwargs):
        seen.update(kwargs)
        return pathlib.Path(kwargs["out_path"])

    import pyfiji.ext.volumes as volumes_mod

    monkeypatch.setattr(volumes_mod, "apply_tiled", _stub_apply_tiled)
    target = tmp_path / "tiled_out.ome.tif"
    res = api.apply_tiled(arr, lambda tile: tile, tile_size=16, overlap=2, out_path=target)
    assert res == target
    assert seen["out_path"] == target


# ===========================================================================
# 5. Wave 2 cross-track integration (Tracks 2 + 4 live, zero mocks)
# ===========================================================================


def test_cross_track_apply_tiled_virtual_stream_to_disk_matches_in_memory(
    tmp_path: pathlib.Path,
) -> None:
    """Tracks 2+4 live: `fijera.api.apply_tiled(virtual_imp, ..., out_path=...)` streams end-to-end."""
    from pyfiji.ext.virtual_stack import VirtualImagePlus
    from pyfiji.ij1.image_plus import ImagePlus as Ij1ImagePlus

    rng = np.random.default_rng(2026)
    vol = rng.integers(50, 4000, size=(12, 64, 64), dtype=np.uint16)
    src_imp = api.from_numpy(vol, title="wave2_vol.ome.tif")
    api.set_calibration(src_imp, pixel_width=0.5, pixel_height=0.5, pixel_depth=1.2, unit="um")
    src_path = tmp_path / "src_vol.ome.tif"
    api.save_ome_tiff(src_imp, src_path)

    def _scale_tile(tile: np.ndarray) -> np.ndarray:
        return np.clip(tile.astype(np.float32) * 1.25 + 15.0, 0.0, 65535.0).astype(np.uint16)

    expected_imp = api.apply_tiled(
        src_imp,
        _scale_tile,
        tile_size=(4, 32, 32),
        overlap=(1, 8, 8),
        blend="linear",
    )
    expected_arr = api.to_numpy(expected_imp)

    out_tif = tmp_path / "out.ome.tif"
    out_zarr = tmp_path / "out.ome.zarr"
    with api.open_image(src_path, virtual=True) as virtual_imp:
        assert isinstance(virtual_imp, VirtualImagePlus)
        assert virtual_imp.planes.is_virtual()
        tif_imp = api.apply_tiled(
            virtual_imp,
            _scale_tile,
            tile_size=(4, 32, 32),
            overlap=(1, 8, 8),
            blend="linear",
            out_path=out_tif,
        )
        try:
            assert out_tif.is_file()
            assert isinstance(tif_imp, Ij1ImagePlus)
            assert tif_imp.planes.is_virtual()
            np.testing.assert_array_equal(api.to_numpy(tif_imp), expected_arr)
        finally:
            tif_imp.close()

        zarr_imp = api.apply_tiled(
            virtual_imp,
            _scale_tile,
            tile_size=(4, 32, 32),
            overlap=(1, 8, 8),
            blend="linear",
            out_path=out_zarr,
        )
        try:
            assert out_zarr.is_dir()
            assert isinstance(zarr_imp, Ij1ImagePlus)
            assert zarr_imp.planes.is_virtual()
            np.testing.assert_array_equal(api.to_numpy(zarr_imp), expected_arr)
        finally:
            zarr_imp.close()


def test_cross_track_provenance_records_apply_tiled_and_build_figure_svg_yaml(
    tmp_path: pathlib.Path,
) -> None:
    """Tracks 2+4 live: `ProvenanceRecorder` captures `apply_tiled` + `build_figure_svg` -> valid YAML."""
    from pyfiji.ij1.image_plus import ImagePlus as Ij1ImagePlus

    arr = np.zeros((2, 32, 32), dtype=np.uint16)
    arr[0, 6:22, 6:22] = 1200
    arr[1, 10:26, 10:26] = 2400
    src = api.from_numpy(arr, title="prov_multi.ome.tif", axes="CYX")
    api.set_calibration(
        src,
        pixel_width=0.25,
        pixel_height=0.25,
        unit="um",
        channel_names=["DAPI", "GFP"],
    )
    in_path = tmp_path / "in_multi.ome.tif"
    api.save_ome_tiff(src, in_path)

    tiled_path = tmp_path / "tiled_stream.ome.tif"
    svg_path = tmp_path / "fig.svg"
    yaml_path = tmp_path / "cross_track_prov.yaml"

    def fixed_clock() -> datetime.datetime:
        return datetime.datetime(2026, 12, 28, 12, 0, 0, tzinfo=datetime.timezone.utc)

    with reproducibility.ProvenanceRecorder("Wave 2 Cross-Track", clock=fixed_clock) as rec:
        opened = api.open_image(in_path)
        tiled = api.apply_tiled(
            opened,
            lambda tile: tile,
            tile_size=(1, 16, 16),
            overlap=(0, 4, 4),
            blend="linear",
            out_path=tiled_path,
        )
        try:
            assert isinstance(tiled, Ij1ImagePlus)
            assert tiled.planes.is_virtual()
            svg_text = api.build_figure_svg(
                tiled,
                scale_bar_length=4.0,
                panel_labels=True,
                colorbar=True,
            )
            root = ET.fromstring(svg_text)
            assert [
                el.text for el in root.findall(".//*[@class='figure-panel-title']")
            ] == ["DAPI", "GFP", "Merge"]
            api.export_figure(tiled, svg_path, scale_bar_length=4.0)
        finally:
            tiled.close()

    recorded_names = [str(s["name"]) for s in rec.steps]
    assert "open_image" in recorded_names
    assert "apply_tiled" in recorded_names
    assert "build_figure_svg" in recorded_names
    assert "export_figure" in recorded_names

    yaml_text = rec.to_pipeline_yaml(yaml_path)
    assert yaml_path.is_file()
    assert b"\r\n" not in yaml_path.read_bytes()
    assert "version: 1\n" in yaml_text

    spec = pipeline.load_pipeline(yaml_path)
    assert spec["version"] == 1
    assert api.validate_pipeline(spec) == []
    ops = [step["op"] for step in spec["steps"]]
    assert ops == ["open", "api.apply_tiled", "api.build_figure_svg", "api.export_figure"]
    assert spec["steps"][1]["inputs"] == f"${{{spec['steps'][0]['id']}}}"
    assert spec["steps"][2]["inputs"] == f"${{{spec['steps'][1]['id']}}}"
    assert spec["steps"][3]["inputs"] == f"${{{spec['steps'][1]['id']}}}"
