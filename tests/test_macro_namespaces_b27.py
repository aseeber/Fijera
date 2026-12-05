"""Tests for Batch 27 (`B27-3`): `Roi.*`, `RoiManager.*`, `Image.*`, `Color.*` & core built-ins."""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    blitter,
    functions,
    image_plus,
    macro,
    macro_builtins_roi_color as roi_clr,
    macro_constants as mc,
    overlay as overlay_module,
    prefs,
    roi,
    roi_decoder,
    roi_manager as rm_module,
    text_roi,
    toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY32, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b27_state():
    saved_show_listener = image_plus.show_listener
    saved_stroke = roi.default_stroke_width
    saved_group = roi.default_group
    saved_group_color = roi.group_color
    saved_group_names = roi.group_names
    saved_group_names_str = roi.group_names_string
    saved_group_names_changed = roi.group_names_changed
    saved_paste_mode = roi.paste_mode
    saved_roi_color = roi.ROI_COLOR
    saved_fg = toolbar.FOREGROUND_COLOR
    saved_fg_val = toolbar.FOREGROUND_VALUE
    saved_bg = toolbar.BACKGROUND_COLOR
    saved_bg_val = toolbar.BACKGROUND_VALUE
    saved_file_path = Macro_Runner.file_path

    image_plus.show_listener = None
    WindowManager.reset()
    macro.reset()
    prefs.reset()
    rm_module.reset_statics()
    image_plus.reset_clipboard()
    roi_clr._roi_clipboard = None
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.beeps = 0
    IJ.last_error_message = None

    yield

    image_plus.show_listener = saved_show_listener
    WindowManager.reset()
    macro.reset()
    prefs.reset()
    rm_module.reset_statics()
    image_plus.reset_clipboard()
    roi_clr._roi_clipboard = None
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.beeps = 0
    IJ.last_error_message = None
    roi.default_stroke_width = saved_stroke
    roi.default_group = saved_group
    roi.group_color = saved_group_color
    roi.group_names = saved_group_names
    roi.group_names_string = saved_group_names_str
    roi.group_names_changed = saved_group_names_changed
    roi.paste_mode = saved_paste_mode
    roi.ROI_COLOR = saved_roi_color
    toolbar.FOREGROUND_COLOR = saved_fg
    toolbar.FOREGROUND_VALUE = saved_fg_val
    toolbar.BACKGROUND_COLOR = saved_bg
    toolbar.BACKGROUND_VALUE = saved_bg_val
    Macro_Runner.file_path = saved_file_path


def _run(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


def _array_values(interp: Interpreter, name: str) -> list[float]:
    for i in range(interp.topOfStack, -1, -1):
        v = interp.stack[i]
        if interp.pgm.table[v.symTabIndex].str == name:
            return [el.get_value() for el in v.get_array()]
    raise KeyError(name)


def _assert_macro_error(code: str, expected_substr: str) -> None:
    with pytest.raises(MacroError) as exc:
        _run(code)
    assert expected_substr in exc.value.message


# ---------------------------------------------------------------------------
# 1. BUILT_IDS & dispatcher completeness
# ---------------------------------------------------------------------------

def test_built_ids_includes_all_b27_3_ids():
    expected = {
        mc.ROI, mc.ROI_MANAGER2, mc.IMAGE, mc.COLOR,
        304, 323, 326, 327, 352, 378, 396, 398,
        2007, 2010, 2013,
    }
    assert expected <= functions.BUILT_IDS
    # B28-2 raised BUILT_IDS to 202; tests/test_macro_language.py pins exact equality.
    assert len(functions.BUILT_IDS) >= 178
    for _, ident in mc.VARIABLE_FUNCTIONS:
        assert ident in functions.BUILT_IDS


# ---------------------------------------------------------------------------
# 2. Roi.* namespace
# ---------------------------------------------------------------------------

def test_roi_defaults_and_clipboard_and_geometry():
    imp = ImagePlus.from_array("r", np.zeros((30, 30), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "Roi.setDefaultStrokeWidth(2.5);"
        "sw = Roi.getDefaultStrokeWidth();"
        "Roi.setDefaultGroup(0);"
        "dg = Roi.getDefaultGroup();"
        'Roi.setGroupNames("alpha,beta");'
        "gnames = Roi.getGroupNames();"
        "dcol = Roi.getDefaultColor();"
        "sz0 = Roi.size();"
        "makeRectangle(2, 3, 4, 5);"
        "sz1 = Roi.size();"
        "t_rect = Roi.getType();"
        "c_in = Roi.contains(2, 3);"
        "c_out = Roi.contains(6, 3);"
        "Roi.copy();"
        "Roi.remove();"
        "sz_after = Roi.size();"
        "Roi.paste();"
        "Roi.move(10, 12);"
        "Roi.getBounds(bx, by, bw, bh);"
        "Roi.getFloatBounds(fx, fy, fw, fh);"
        "Roi.translate(2, -2);"
        "Roi.getBounds(tx, ty, tw, th);"
        "Roi.getCoordinates(cx, cy);"
        "Roi.getContainedPoints(px, py);"
        "Roi.getFeretPoints(ferx, fery);"
        "Roi.selectNone();"
        "sz_none = Roi.size();"
    )
    assert interp.get_variable2("sw") == 2.5
    assert interp.get_variable2("dg") == 0.0
    assert interp.get_string_variable("gnames") == "alpha,beta"
    assert interp.get_string_variable("dcol") == "yellow"
    assert interp.get_variable2("sz0") == 0.0
    assert interp.get_variable2("sz1") == 4.0
    assert interp.get_string_variable("t_rect") == "rectangle"
    assert interp.get_variable2("c_in") == 1.0
    assert interp.get_variable2("c_out") == 0.0
    assert interp.get_variable2("sz_after") == 0.0
    assert interp.get_variable2("sz_none") == 0.0
    assert (
        interp.get_variable2("bx"),
        interp.get_variable2("by"),
        interp.get_variable2("bw"),
        interp.get_variable2("bh"),
    ) == (10.0, 12.0, 4.0, 5.0)
    assert (
        interp.get_variable2("fx"),
        interp.get_variable2("fy"),
        interp.get_variable2("fw"),
        interp.get_variable2("fh"),
    ) == (10.0, 12.0, 4.0, 5.0)
    assert (
        interp.get_variable2("tx"),
        interp.get_variable2("ty"),
        interp.get_variable2("tw"),
        interp.get_variable2("th"),
    ) == (12.0, 10.0, 4.0, 5.0)
    assert _array_values(interp, "cx") == [12.0, 16.0, 16.0, 12.0]
    assert _array_values(interp, "cy") == [10.0, 10.0, 15.0, 15.0]
    assert len(_array_values(interp, "px")) == 20
    assert len(_array_values(interp, "ferx")) == 4

    with pytest.raises(NotTranscribed):
        _run("Roi.setDefaultGroup(1);")


def test_roi_attributes_properties_position_and_splines():
    imp = ImagePlus.from_array("attr", np.zeros((30, 30), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "makeRectangle(1, 1, 8, 8);"
        'Roi.setName("cell_1");'
        "nm = Roi.getName();"
        'Roi.setStrokeColor("red");'
        "sc1 = Roi.getStrokeColor();"
        "Roi.setStrokeColor(0, 255, 0);"
        "sc2 = Roi.getStrokeColor();"
        "Roi.setStrokeColor(0x0000ff);"
        "sc3 = Roi.getStrokeColor();"
        "Roi.setStrokeWidth(3.5);"
        "sw = Roi.getStrokeWidth();"
        "Roi.setUnscalableStrokeWidth(2.0);"
        "sw2 = Roi.getStrokeWidth();"
        'Roi.setFillColor("cyan");'
        "fc = Roi.getFillColor();"
        "sc_after_fill = Roi.getStrokeColor();"
        "Roi.setAntiAlias(false);"
        "Roi.setGroup(0);"
        "grp = Roi.getGroup();"
        'Roi.setProperty("kind", "spot");'
        'Roi.setProperty("flag");'
        'Roi.setProperty("drop", "x");'
        'Roi.setProperty("drop", "");'
        'pk = Roi.getProperty("kind");'
        'pf = Roi.getProperty("flag");'
        'pd = Roi.getProperty("drop");'
        "allp = Roi.getProperties();"
        "Roi.setPosition(2, 3, 4);"
        "Roi.getPosition(pc, pz, pt);"
        "Roi.setPosition(5);"
        "Roi.getPosition(pc2, pz2, pt2);"
    )
    assert interp.get_string_variable("nm") == "cell_1"
    assert interp.get_string_variable("sc1") == "red"
    assert interp.get_string_variable("sc2") == "green"
    assert interp.get_string_variable("sc3") == "blue"
    assert interp.get_variable2("sw") == 3.5
    assert interp.get_variable2("sw2") == 2.0
    assert imp.roi.scale_stroke_width is False
    assert interp.get_string_variable("fc") == "cyan"
    assert interp.get_string_variable("sc_after_fill") == "none"
    assert imp.roi.anti_alias is False
    assert interp.get_variable2("grp") == 0.0
    assert interp.get_string_variable("pk") == "spot"
    assert interp.get_string_variable("pf") == "1"
    assert interp.get_string_variable("pd") == ""
    assert interp.get_string_variable("allp") == "flag: 1\nkind: spot\n"
    assert (
        interp.get_variable2("pc"),
        interp.get_variable2("pz"),
        interp.get_variable2("pt"),
    ) == (2.0, 3.0, 4.0)
    assert (
        interp.get_variable2("pc2"),
        interp.get_variable2("pz2"),
        interp.get_variable2("pt2"),
    ) == (0.0, 5.0, 0.0)

    # Spline anchors round-trip
    interp_sp = _run(
        "ax = newArray(2, 10, 18, 10);"
        "ay = newArray(10, 2, 10, 18);"
        "Roi.setPolygonSplineAnchors(ax, ay);"
        "Roi.getSplineAnchors(rx, ry);"
        "Roi.setPolylineSplineAnchors(ax, ay);"
        "t_poly = Roi.getType();"
    )
    assert _array_values(interp_sp, "rx") == [2.0, 10.0, 18.0, 10.0]
    assert _array_values(interp_sp, "ry") == [10.0, 2.0, 10.0, 18.0]
    assert interp_sp.get_string_variable("t_poly") == "polyline"
    assert imp.roi.is_spline_fit()

    # TextRoi font size & justification
    imp.set_roi(roi.Roi(
        1, 1, 10, 10,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="hi",
        text_font=("SansSerif", "PLAIN", 12),
    ))
    _run('Roi.setFontSize(24); Roi.setJustification("center");')
    assert imp.roi.text_font == ("SansSerif", "PLAIN", 24)
    assert imp.roi.justification == text_roi.CENTER

    # Errors and Roi.getPointPosition on a POINT selection (B35-2)
    _assert_macro_error('Roi.setProperty("bad key", "1");', "Keys contain a space")
    _assert_macro_error("Roi.getPointPosition(0);", "Point selection required")
    _assert_macro_error("Roi.bogus();", "Unrecognized Roi function")
    _run("Roi.setMinStrokeWidth(0.5);")
    assert imp.roi.get_min_stroke_width() == pytest.approx(0.5)
    interp_pt = _run("makePoint(3, 4); pt_z = Roi.getPointPosition(0);")
    assert interp_pt.get_variable2("pt_z") == 0.0
    _run("Roi.remove();")
    _assert_macro_error("Roi.getName();", "No selection")


# ---------------------------------------------------------------------------
# 3. RoiManager.* namespace
# ---------------------------------------------------------------------------

def test_roi_manager_namespace():
    _assert_macro_error("n = RoiManager.size();", "No ROI Manager")

    imp = ImagePlus.from_array("rm", np.zeros((40, 40), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "RoiManager.associateROIsWithSlices(false);"
        "RoiManager.useNamesAsLabels(true);"
        "makeRectangle(2, 2, 6, 6);"
        'Roi.setName("r0");'
        "Roi.setPosition(1, 2, 3);"
        'roiManager("Add");'
        "makeRectangle(10, 10, 6, 6);"
        'Roi.setName("r1");'
        "Roi.setPosition(2, 4, 5);"
        'roiManager("Add");'
        "RoiManager.restoreCentered(true);"
        "sz = RoiManager.size();"
        'idx1 = RoiManager.getIndex("r1");'
        "nm0 = RoiManager.getName(0);"
        "RoiManager.select(0);"
        "sel1 = RoiManager.selected();"
        'RoiManager.selectByName("r1");'
        "RoiManager.selectPosition(1, 0, 0);"
        "sel_pos = RoiManager.selected();"
        "RoiManager.selectGroup(0);"
        "sel_grp = RoiManager.selected();"
        "RoiManager.setGroup(0);"
        "RoiManager.setPosition(1, 1, 1);"
        "RoiManager.translate(2, 3);"
        "RoiManager.scale(2, 2, 0);"
        "RoiManager.rotate(90);"
        "RoiManager.delete(1);"
        "sz_after = RoiManager.size();"
    )
    assert prefs.show_all_slice_only is False
    assert prefs.use_names_as_labels is True
    assert interp.get_variable2("sz") == 2.0
    assert interp.get_variable2("idx1") == 1.0
    assert interp.get_string_variable("nm0") == "r0"
    assert interp.get_variable2("sel1") == 1.0
    assert interp.get_variable2("sel_pos") == 1.0
    assert interp.get_variable2("sel_grp") == 2.0
    assert interp.get_variable2("sz_after") == 1.0

    _assert_macro_error("RoiManager.setGroup(300);", "Group out of range")
    _assert_macro_error("RoiManager.nope();", "Unrecognized RoiManager function")
    _run('RoiManager.multiCrop("unused", "show");')


# ---------------------------------------------------------------------------
# 4. Image.* & Color.* namespaces
# ---------------------------------------------------------------------------

def test_image_and_color_namespaces():
    arr = np.zeros((16, 20), dtype=np.uint8)
    arr[1:3, 1:3] = 50
    imp = ImagePlus.from_array("demo.tif", arr)
    imp.calibration.pixel_width = 0.5
    imp.calibration.pixel_height = 0.5
    imp.calibration.pixel_depth = 2.0
    imp.calibration.set_unit("um")
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "w = Image.width();"
        "h = Image.height();"
        "t = Image.title();"
        "n = Image.name();"
        "makeRectangle(1, 1, 2, 2);"
        "Image.copy();"
        'Image.paste(5, 6, "Copy");'
        "p_val = getPixel(5, 6);"
        'Image.paste(5, 6, "Add");'
        "p_add = getPixel(5, 6);"
        "Image.removeScale();"
        'Color.set("red");'
        'Color.setForeground("green");'
        "fg = Color.foreground();"
        "Color.setBackground(10, 20, 30);"
        "bg = Color.background();"
        "Color.setForegroundValue(120);"
        "Color.setBackgroundValue(15);"
        "cs = Color.toString(255, 0, 255);"
        'arr = Color.toArray("#102030");'
        "wl = Color.wavelengthToColor(532);"
        "Color.getLut(r, g, b);"
        "r[0] = 255;"
        "Color.setLut(r, g, b);"
    )
    assert interp.get_variable2("w") == 20.0
    assert interp.get_variable2("h") == 16.0
    assert interp.get_string_variable("t") == "demo.tif"
    assert interp.get_string_variable("n") == "demo.tif"
    assert interp.get_variable2("p_val") == 50.0
    assert interp.get_variable2("p_add") == 100.0
    assert imp.calibration.pixel_width == 1.0
    assert imp.calibration.pixel_depth == 1.0
    assert imp.calibration.get_unit() == "pixel"
    assert interp.get_string_variable("fg") == "green"
    assert interp.get_string_variable("bg") == "#0a141e"
    assert toolbar.FOREGROUND_VALUE == 120.0
    assert toolbar.BACKGROUND_VALUE == 15.0
    assert toolbar.FOREGROUND_COLOR == (120, 120, 120)
    assert toolbar.BACKGROUND_COLOR == (15, 15, 15)
    assert interp.get_string_variable("cs") == "magenta"
    assert _array_values(interp, "arr") == [16.0, 32.0, 48.0]
    assert interp.get_string_variable("wl").startswith("#")
    assert int(imp.color_model.palette[0, 0]) == 255

    _assert_macro_error("Image.unknown();", "Unrecognized Image function")
    _assert_macro_error("Color.unknown();", "Unrecognized Color function")


# ---------------------------------------------------------------------------
# 5. Remaining 11 core built-ins
# ---------------------------------------------------------------------------

def test_run_macro_get_info_and_get_image_info(tmp_path):
    macro_file = tmp_path / "callee.ijm"
    macro_file.write_text('arg = getArgument(); return "got:" + arg;', encoding="utf-8")

    imp = ImagePlus.from_array("info_img", np.arange(16, dtype=np.uint8).reshape(4, 4))
    imp.set_property("Info", "CustomKey: CustomVal\n")
    imp.set_prop("Slice_Label", "lbl1")
    ov = overlay_module.Overlay()
    ov.add(roi.Roi(0, 0, 2, 2))
    imp.set_overlay(ov)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    IJ.log("hello log")

    interp = _run(
        f'res = runMacro("{macro_file.as_posix()}", "abc");'
        'ititle = getInfo("image.title");'
        'slabel = getInfo("slice.label");'
        'um = getInfo("micrometer.abbreviation");'
        'lg = getInfo("log");'
        'ov_s = getInfo("overlay");'
        'ck = getInfo("CustomKey");'
        'miss = getInfo("MissingNoDot");'
        'bad = getInfo("no.such.sys.prop.xyz");'
        'mpath = getInfo("macro.filepath");'
        'tmeth = getInfo("threshold.method");'
        'tmode = getInfo("threshold.mode");'
        'makeRectangle(0, 0, 2, 2);'
        'Roi.setName("rname");'
        'Roi.setStrokeColor("yellow");'
        'rn = getInfo("roi.name");'
        'rc = getInfo("roi.color");'
        'setFont("SansSerif", 12);'
        'fn = getInfo("font.name");'
        "img_info = getImageInfo();"
        "win_info = getInfo();"
    )
    assert interp.get_string_variable("res") == "got:abc"
    assert interp.get_string_variable("ititle") == "info_img"
    assert interp.get_string_variable("slabel") == "lbl1"
    assert interp.get_string_variable("um") == "\u00b5m"
    assert "hello log" in interp.get_string_variable("lg")
    assert interp.get_string_variable("ov_s").startswith("Overlay[size=1")
    assert interp.get_string_variable("ck") == "CustomVal"
    assert interp.get_string_variable("miss") == ""
    assert interp.get_string_variable("bad") == "Invalid key"
    assert interp.get_string_variable("mpath") == macro_file.as_posix()
    assert interp.get_string_variable("tmeth")
    assert interp.get_string_variable("tmode")
    assert interp.get_string_variable("rn") == "rname"
    assert interp.get_string_variable("rc") == "yellow"
    assert interp.get_string_variable("fn") == "SansSerif"
    assert "Title: info_img" in interp.get_string_variable("img_info")
    assert interp.get_string_variable("win_info") == interp.get_string_variable("img_info")


def test_make_selection_ellipse_and_point():
    imp = ImagePlus.from_array("sel", np.zeros((30, 30), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "xs = newArray(2, 10, 10, 2);"
        "ys = newArray(3, 3, 9, 9);"
        'makeSelection("polygon", xs, ys);'
        "t_poly = selectionType();"
        'makeSelection("freehand", xs, ys, 3);'
        "t_free = selectionType();"
        'makeSelection("polyline", xs, ys, 3);'
        "t_pline = selectionType();"
        'makeSelection("angle", xs, ys, 3);'
        "t_ang = selectionType();"
        "lx = newArray(1, 8);"
        "ly = newArray(2, 7);"
        "makeSelection(5, lx, ly);"
        "t_line = selectionType();"
        "makeSelection(0, xs, ys);"
        "t_num0 = selectionType();"
        "makeEllipse(5, 10, 25, 10, 0.5);"
        "t_ell = selectionType();"
        "n_ell = Roi.size();"
        "makePoint(7, 8);"
        "t_pt = selectionType();"
        'makePoint(7.5, 8.5, "red cross");'
        "c_pt = Roi.getStrokeColor();"
    )
    assert interp.get_variable2("t_poly") == float(roi.POLYGON)
    assert interp.get_variable2("t_free") == float(roi.FREEROI)
    assert interp.get_variable2("t_pline") == float(roi.POLYLINE)
    assert interp.get_variable2("t_ang") == float(roi.ANGLE)
    assert interp.get_variable2("t_line") == float(roi.LINE)
    assert interp.get_variable2("t_num0") == float(roi.POLYGON)
    assert interp.get_variable2("t_ell") == float(roi.FREEROI)
    assert interp.get_variable2("n_ell") == 72.0
    assert interp.get_variable2("t_pt") == float(roi.POINT)
    assert interp.get_string_variable("c_pt") == "red"
    assert imp.roi.sub_pixel_resolution() is True

    _assert_macro_error(
        "lx = newArray(1, 2); ly = newArray(3, 4); makeSelection(-1, lx, ly);",
        "Invalid selection type",
    )
    _assert_macro_error(
        "xs = newArray(1, 2, 3); ys = newArray(4, 5, 6); makeSelection(5, xs, ys);",
        "2 element arrays expected",
    )


def test_flood_fill_paste_mode_beep_do_command_and_auto_update():
    # Diagonal pinch-point separates 4-connected and 8-connected floodFill
    arr = np.zeros((5, 5), dtype=np.uint8)
    arr[0, 1] = 255
    arr[1, 0] = 255
    imp = ImagePlus.from_array("ff", arr.copy())
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    _run("setColor(42); floodFill(0, 0);")
    assert int(imp.plane()[0, 0]) == 42
    assert int(imp.plane()[1, 1]) == 0  # sealed for 4-connected

    imp8 = ImagePlus.from_array("ff8", arr.copy())
    WindowManager.set_temp_current_image(imp8)
    _run('setColor(77); floodFill(0, 0, "8-connected");')
    assert int(imp8.plane()[1, 1]) == 77  # reached across diagonal for 8-connected

    # 32-bit float floodFill now runs cleanly (`B30-3`)
    imp32 = ImagePlus("f32", np.zeros((1, 1, 1, 4, 4), dtype=np.float32), GRAY32)
    WindowManager.set_temp_current_image(imp32)
    _run("setColor(1.0); floodFill(0, 0);")
    assert float(imp32.plane()[0, 0]) == pytest.approx(1.0)

    WindowManager.set_temp_current_image(imp)
    interp = _run(
        "saveSettings();"
        'setPasteMode("Add");'
        "beep();"
        "beep();"
        "autoUpdate(false);"
        "setColor(9);"
        "drawLine(0, 4, 4, 4);"
        "restoreSettings();"
    )
    assert roi.get_current_paste_mode() == blitter.COPY
    assert IJ.beeps == 2
    assert interp.func.autoUpdate is False
    # Cleared on macro exit by `Interpreter.finish_up():2067` calling `func.update_display()`.
    assert interp.func.updateNeeded is False

    _run('setPasteMode("Add");')
    assert roi.get_current_paste_mode() == blitter.ADD

    # doCommand dispatches executer.do_command (with "Start Animation" shortcut translation)
    dispatched: list[str] = []
    monkeypatch_mod = __import__("pyfiji.ij1.executer", fromlist=["do_command"])
    orig_do_cmd = monkeypatch_mod.do_command
    monkeypatch_mod.do_command = lambda cmd, imp=None: dispatched.append(cmd)
    try:
        _run('doCommand("Invert"); doCommand("Start Animation");')
    finally:
        monkeypatch_mod.do_command = orig_do_cmd
    assert dispatched == ["Invert", "Start Animation [\\]"]


def test_b27_3_imports_without_pyside6():
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import pyfiji.ij1.functions; "
        "import pyfiji.ij1.macro_builtins_roi_color; "
        "import pyfiji.ij1.macro_builtins_image_io; "
        "print('ok')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "ok"
