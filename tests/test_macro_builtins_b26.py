"""Tests for Batch 26 (`B26-3`) high-frequency core macro built-ins."""
from __future__ import annotations

import datetime
import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    color_processor,
    ij as ij_module,
    java_random,
    macro,
    roi,
    toolbar,
    undo,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, NO_THRESHOLD, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_b26_state():
    saved_weights = color_processor.weighting_factors()
    saved_tool = toolbar._current
    saved_fg = toolbar.get_foreground_color()
    WindowManager.reset()
    macro.reset()
    undo.Undo.reset()
    yield
    WindowManager.reset()
    macro.reset()
    undo.Undo.reset()
    color_processor.set_weighting_factors(*saved_weights)
    toolbar.set_tool(saved_tool)
    toolbar.set_foreground_color(saved_fg)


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
# 1. Numeric built-ins
# ---------------------------------------------------------------------------

def test_get_image_id_and_is_active():
    imp1 = ImagePlus.from_array("img1", np.zeros((4, 4), dtype=np.uint8))
    imp2 = ImagePlus.from_array("img2", np.zeros((4, 4), dtype=np.uint8))
    WindowManager.add_image(imp1)
    WindowManager.add_image(imp2)
    WindowManager.set_current_image(imp2)

    interp = _run(
        f"cur = getImageID();"
        f"a1 = isActive({imp1.id});"
        f"a2 = isActive({imp2.id});"
        f"a0 = isActive(999999);"
    )
    assert interp.get_variable2("cur") == float(imp2.id)
    assert interp.get_variable2("a1") == 0.0
    assert interp.get_variable2("a2") == 1.0
    assert interp.get_variable2("a0") == 0.0

    WindowManager.reset()
    interp_empty = _run(f"a_none = isActive({imp2.id});")
    assert interp_empty.get_variable2("a_none") == 0.0


def test_selection_type_and_selection_contains():
    assert _run("t0 = selectionType();").get_variable2("t0") == -1.0

    imp = ImagePlus.from_array("sel", np.zeros((20, 20), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    assert _run("t_none = selectionType();").get_variable2("t_none") == -1.0
    _assert_macro_error("c = selectionContains(1, 1);", "Selection required")

    interp = _run(
        "makeRectangle(2, 3, 5, 4);"
        "t_rect = selectionType();"
        "in1 = selectionContains(2, 3);"
        "in2 = selectionContains(6.4, 6.4);"
        "out1 = selectionContains(7, 3);"
        "out2 = selectionContains(2, 7);"
        "makeOval(1, 1, 6, 6);"
        "t_oval = selectionType();"
        "makeLine(1, 1, 5, 5);"
        "t_line = selectionType();"
        "makePolygon(1, 1, 5, 1, 3, 5);"
        "t_poly = selectionType();"
    )
    assert interp.get_variable2("t_rect") == float(roi.RECTANGLE)
    assert interp.get_variable2("in1") == 1.0
    assert interp.get_variable2("in2") == 1.0
    assert interp.get_variable2("out1") == 0.0
    assert interp.get_variable2("out2") == 0.0
    assert interp.get_variable2("t_oval") == float(roi.OVAL)
    assert interp.get_variable2("t_line") == float(roi.LINE)
    assert interp.get_variable2("t_poly") == float(roi.POLYGON)


def test_is_nan_and_calibrate():
    imp = ImagePlus.from_array("cal", np.zeros((4, 4), dtype=np.uint8))
    cal = Calibration(bit_depth=8)
    cal.set_function(0, [10.0, 2.5], "OD")
    imp.set_calibration(cal)
    WindowManager.set_temp_current_image(imp)

    interp = _run(
        "n1 = isNaN(NaN);"
        "n2 = isNaN(0 / 0);"
        "n3 = isNaN(1.5);"
        "n4 = isNaN(1 / 0);"
        "c0 = calibrate(0);"
        "c1 = calibrate(4);"
    )
    assert interp.get_variable2("n1") == 1.0
    assert interp.get_variable2("n2") == 1.0
    assert interp.get_variable2("n3") == 0.0
    assert interp.get_variable2("n4") == 0.0
    assert interp.get_variable2("c0") == 10.0
    assert interp.get_variable2("c1") == 20.0


def test_random_uniform_gaussian_and_seed():
    interp = _run(
        'r_seed = random("seed", 42);'
        "u1 = random();"
        "u2 = random;"
        'g1 = random("gaussian");'
        'g2 = random("gaussian");'
    )
    ref = java_random.Random(42)
    assert math.isnan(interp.get_variable2("r_seed"))
    assert interp.get_variable2("u1") == ref.next_double()
    assert interp.get_variable2("u2") == ref.next_double()
    assert interp.get_variable2("g1") == ref.next_gaussian()
    assert interp.get_variable2("g2") == ref.next_gaussian()

    _assert_macro_error('random("seed", 3.5);', "Seed not integer")
    _assert_macro_error('random("uniform");', "gaussian")


# ---------------------------------------------------------------------------
# 2. String built-ins
# ---------------------------------------------------------------------------

def test_trim_char_at_get_version_and_selection_name():
    interp = _run(
        't1 = trim("  \\t hello \\n ");'
        't2 = trim(fromCharCode(1) + "abc" + fromCharCode(31));'
        # 1.54p has only the method form (`Interpreter.java:1749`, `:2000-2004`); the free
        # `charAt(s, i)` is rejected in `tests/test_macro_1_54p_fidelity.py`.
        'w = "ImageJ";'
        'c1 = w.charAt(0);'
        'c2 = w.charAt(5);'
        's = "Macro";'
        'c3 = s.charAt(2);'
        "ver = getVersion();"
    )
    assert interp.get_string_variable("t1") == "hello"
    assert interp.get_string_variable("t2") == "abc"
    assert interp.get_string_variable("c1") == "I"
    assert interp.get_string_variable("c2") == "J"
    assert interp.get_string_variable("c3") == "c"
    assert interp.get_string_variable("ver") == ij_module.get_version()

    # Java String.trim() keeps U+00A0 (non-breaking space), unlike Python str.strip()
    interp_nbsp = _run('t_nbsp = trim("\u00a0hi\u00a0");')
    assert interp_nbsp.get_string_variable("t_nbsp") == "\u00a0hi\u00a0"

    _assert_macro_error("trim = 1;", "reserved word")

    imp = ImagePlus.from_array("nm", np.zeros((10, 10), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    _assert_macro_error("n = selectionName();", "No selection")
    _assert_macro_error('setSelectionName("a");', "No selection")

    interp_sel = _run(
        "makeRectangle(1, 1, 4, 4);"
        "before = selectionName();"
        'setSelectionName("roi_A");'
        "after = selectionName();"
        "after_noparens = selectionName;"
    )
    assert interp_sel.get_string_variable("before") == ""
    assert interp_sel.get_string_variable("after") == "roi_A"
    assert interp_sel.get_string_variable("after_noparens") == "roi_A"


def test_get_and_set_metadata_single_and_stack():
    imp1 = ImagePlus.from_array("single", np.zeros((4, 4), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp1)
    interp1 = _run(
        'setMetadata("Info", "author=alice");'
        'm_info = getMetadata("Info");'
        "m_def = getMetadata();"
        'setMetadata("Info:bob");'
        "m_pref = getMetadata();"
        'setMetadata("Label", "slice1");'
        'm_lbl = getMetadata("Label");'
        'setMetadata("Info", "");'
        'm_clr = getMetadata("Info");'
    )
    assert interp1.get_string_variable("m_info") == "author=alice"
    assert interp1.get_string_variable("m_def") == "author=alice"
    assert interp1.get_string_variable("m_pref") == "bob"
    assert interp1.get_string_variable("m_lbl") == "slice1"
    assert interp1.get_string_variable("m_clr") == ""

    stack_arr = np.zeros((1, 1, 2, 4, 4), dtype=np.uint8)
    imp2 = ImagePlus("stk", stack_arr, GRAY8)
    WindowManager.set_temp_current_image(imp2)
    interp2 = _run(
        'setMetadata("first slice");'
        "setSlice(2);"
        'setMetadata("Label", "second slice");'
        "l2 = getMetadata();"
        "setSlice(1);"
        "l1 = getMetadata();"
    )
    assert interp2.get_string_variable("l1") == "first slice"
    assert interp2.get_string_variable("l2") == "second slice"


# ---------------------------------------------------------------------------
# 3. Threshold, invert, fill, wand, min/max, selection geometry, calibration
# ---------------------------------------------------------------------------

def test_reset_threshold_invert_and_fill():
    arr = np.array([[10, 20, 30, 40]] * 4, dtype=np.uint8)
    imp = ImagePlus.from_array("ops", arr)
    WindowManager.set_temp_current_image(imp)

    interp = _run(
        "setThreshold(15, 35);"
        "getThreshold(lo1, hi1);"
        "resetThreshold();"
        "getThreshold(lo2, hi2);"
        "makeRectangle(1, 1, 2, 2);"
        "invert();"
    )
    assert (interp.get_variable2("lo1"), interp.get_variable2("hi1")) == (15.0, 35.0)
    assert (interp.get_variable2("lo2"), interp.get_variable2("hi2")) == (-1.0, -1.0)
    assert imp.min_threshold == NO_THRESHOLD
    # Inside (1..2, 1..2) inverted: 255 - 20 = 235, 255 - 30 = 225; outside unchanged
    px = imp.plane()
    assert int(px[0, 1]) == 20
    assert int(px[1, 1]) == 235
    assert int(px[1, 2]) == 225

    _run("setColor(77); makeOval(0, 0, 4, 4); fill();")
    assert int(px[1, 1]) == 77
    assert int(px[0, 0]) == 10  # outside oval mask corner untouched

    _run("run(\"Select None\"); setColor(99); fill();")
    assert np.all(px == 99)


def test_do_wand_and_set_tool():
    arr = np.zeros((12, 12), dtype=np.uint8)
    arr[3:8, 3:8] = 200
    arr[4, 4] = 205
    imp = ImagePlus.from_array("wand", arr)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    _run("doWand(5, 5);")
    assert imp.roi is not None
    assert imp.roi.bounds_rect() == (3, 3, 5, 5)

    _run('doWand(5, 5, 10, "4-connected");')
    assert imp.roi is not None
    assert imp.roi.bounds_rect() == (3, 3, 5, 5)

    _run('setTool("oval");')
    assert toolbar._current == toolbar.OVAL
    _run(f"setTool({toolbar.WAND});")
    assert toolbar._current == toolbar.WAND
    _assert_macro_error('setTool("nonexistent_tool_xyz");', "Unrecognized tool name")


def test_min_max_selection_bounds_coordinates_and_location():
    arr = np.arange(16, dtype=np.uint16).reshape(4, 4) * 10
    imp = ImagePlus.from_array("mm", arr)
    imp.set_display_range(20.0, 140.0)
    WindowManager.set_temp_current_image(imp)

    interp = _run(
        "getMinAndMax(mn, mx);"
        "getSelectionBounds(fx, fy, fw, fh);"
        "makePolygon(1, 1, 3, 1, 3, 3, 1, 3);"
        "getBoundingRect(bx, by, bw, bh);"
        "getSelectionCoordinates(xp, yp);"
        "setSelectionLocation(0, 0);"
        "getSelectionBounds(mx2, my2, mw2, mh2);"
    )
    assert (interp.get_variable2("mn"), interp.get_variable2("mx")) == (20.0, 140.0)
    assert (
        interp.get_variable2("fx"),
        interp.get_variable2("fy"),
        interp.get_variable2("fw"),
        interp.get_variable2("fh"),
    ) == (0.0, 0.0, 4.0, 4.0)
    assert (
        interp.get_variable2("bx"),
        interp.get_variable2("by"),
        interp.get_variable2("bw"),
        interp.get_variable2("bh"),
    ) == (1.0, 1.0, 2.0, 2.0)
    xp = _array_values(interp, "xp")
    yp = _array_values(interp, "yp")
    assert (xp, yp) == ([1.0, 3.0, 3.0, 1.0], [1.0, 1.0, 3.0, 3.0])
    assert (interp.get_variable2("mx2"), interp.get_variable2("my2")) == (0.0, 0.0)


def test_get_selection_coordinates_line():
    imp = ImagePlus.from_array("line", np.zeros((10, 10), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)
    interp = _run("makeLine(1.5, 2.5, 7.5, 4.5); getSelectionCoordinates(lx, ly);")
    lx = _array_values(interp, "lx")
    ly = _array_values(interp, "ly")
    assert lx == [1.5, 7.5]
    assert ly == [2.5, 4.5]


def test_voxel_size_and_to_scaled_unscaled():
    imp = ImagePlus.from_array("vox", np.zeros((10, 10), dtype=np.uint8))
    imp.calibration.x_origin = 2.0
    imp.calibration.y_origin = 1.0
    imp.calibration.z_origin = 3.0
    WindowManager.set_temp_current_image(imp)

    interp = _run(
        'setVoxelSize(0.5, 2.0, 4.0, "um");'
        "getVoxelSize(vw, vh, vd, vu);"
        "len_s = 10; toScaled(len_s);"
        "len_u = len_s; toUnscaled(len_u);"
        "px = 6; py = 5; pz = 5;"
        "toScaled(px, py, pz);"
        "rx = px; ry = py; rz = pz;"
        "toUnscaled(rx, ry, rz);"
        "ax = newArray(2, 4); ay = newArray(1, 3);"
        "toScaled(ax, ay);"
        "toUnscaled(ax, ay);"
    )
    assert interp.get_variable2("vw") == 0.5
    assert interp.get_variable2("vh") == 2.0
    assert interp.get_variable2("vd") == 4.0
    assert interp.get_string_variable("vu") == "\u00b5m"
    assert interp.get_variable2("len_s") == 5.0
    assert interp.get_variable2("len_u") == 10.0
    assert interp.get_variable2("px") == (6.0 - 2.0) * 0.5
    assert interp.get_variable2("py") == (5.0 - 1.0) * 2.0
    assert interp.get_variable2("pz") == (5.0 - 3.0) * 4.0
    assert interp.get_variable2("rx") == 6.0
    assert interp.get_variable2("ry") == 5.0
    assert interp.get_variable2("rz") == 5.0
    ax = _array_values(interp, "ax")
    ay = _array_values(interp, "ay")
    assert ax == [2.0, 4.0]
    assert ay == [1.0, 3.0]


# ---------------------------------------------------------------------------
# 4. File save, imageCalculator, getHistogram, getDateAndTime, setRGBWeights
# ---------------------------------------------------------------------------

def test_save_and_image_calculator(tmp_path):
    a = ImagePlus.from_array("A", np.full((4, 4), 10, dtype=np.uint8))
    b = ImagePlus.from_array("B", np.full((4, 4), 3, dtype=np.uint8))
    WindowManager.add_image(a)
    WindowManager.add_image(b)
    WindowManager.set_current_image(a)

    out_tif = tmp_path / "saved_img.tif"
    _run(f'save("{out_tif.as_posix()}");')
    assert out_tif.exists() and out_tif.stat().st_size > 0

    _run('imageCalculator("Add", "A", "B");')
    assert np.all(a.plane() == 13)

    _run(f'imageCalculator("Subtract create", {a.id}, {b.id});')
    res = WindowManager.get_image_by_title("Result of A")
    assert res is not None
    assert np.all(res.plane() == 10)


def test_get_histogram_8bit_custom_and_16bit():
    arr8 = np.array([[0, 1, 1, 255], [2, 2, 2, 3]], dtype=np.uint8)
    imp8 = ImagePlus.from_array("h8", arr8)
    WindowManager.set_temp_current_image(imp8)

    interp8 = _run(
        "getHistogram(vals, cnts, 256);"
        "getHistogram(0, cnts_noval, 256);"
        "getHistogram(v16, c16, 16);"
    )
    vals = _array_values(interp8, "vals")
    cnts = _array_values(interp8, "cnts")
    cnts_nv = _array_values(interp8, "cnts_noval")
    assert len(vals) == 256 and vals[0] == 0.0 and vals[255] == 255.0
    assert cnts[1] == 2.0 and cnts[2] == 3.0 and cnts[255] == 1.0
    assert cnts_nv == cnts

    v16 = _array_values(interp8, "v16")
    c16 = _array_values(interp8, "c16")
    assert len(v16) == 16 and v16[0] == 0.0 and v16[1] == 16.0
    assert sum(c16) == 8.0 and c16[0] == 8.0 - 1.0 and c16[15] == 1.0

    _assert_macro_error("getHistogram(v, c, 10, 0, 100);", "16 or 32-bit")

    arr16 = np.array([[100, 200], [200, 500]], dtype=np.uint16)
    imp16 = ImagePlus.from_array("h16", arr16)
    WindowManager.set_temp_current_image(imp16)
    interp16 = _run("getHistogram(0, hfull, 65536); getHistogram(vr, cr, 4, 100, 500);")
    hfull = _array_values(interp16, "hfull")
    assert len(hfull) == 65536
    assert hfull[100] == 1.0
    assert hfull[200] == 2.0
    assert hfull[500] == 1.0
    cr = _array_values(interp16, "cr")
    assert sum(cr) == 4.0


def test_get_date_and_time_and_set_rgb_weights():
    before = datetime.datetime.now()
    interp = _run(
        "getDateAndTime(yr, mo, dow, dom, hr, mi, sc, ms);"
        "setRGBWeights(0.299, 0.587, 0.114);"
    )
    after = datetime.datetime.now()

    yr = int(interp.get_variable2("yr"))
    mo = int(interp.get_variable2("mo"))
    dow = int(interp.get_variable2("dow"))
    dom = int(interp.get_variable2("dom"))
    hr = int(interp.get_variable2("hr"))
    mi = int(interp.get_variable2("mi"))
    sc = int(interp.get_variable2("sc"))
    ms = int(interp.get_variable2("ms"))

    assert before.year <= yr <= after.year
    assert 0 <= mo <= 11
    assert 0 <= dow <= 6
    assert 1 <= dom <= 31
    assert 0 <= hr <= 23
    assert 0 <= mi <= 59
    assert 0 <= sc <= 59
    assert 0 <= ms <= 999
    assert color_processor.weighting_factors() == (0.299, 0.587, 0.114)
    assert interp.rgbWeights == color_processor.DEFAULT_WEIGHTS


# ---------------------------------------------------------------------------
# 5. Snapshot/reset, setupUndo, changeValues, and drawing primitives
# ---------------------------------------------------------------------------

def test_snapshot_reset_setup_undo_and_change_values():
    arr = np.array([
        [10, 20, 30, 40],
        [20, 25, 35, 50],
        [10, 20, 30, 40],
        [60, 70, 80, 90],
    ], dtype=np.uint8)
    imp = ImagePlus.from_array("snap", arr.copy())
    WindowManager.set_temp_current_image(imp)

    interp_rst = _run(
        "setupUndo();"
        "snapshot();"
        "setColor(0);"
        "fillRect(0, 0, 4, 4);"
        "after_fill = getPixel(0, 0);"
        "reset();"
        "after_reset = getPixel(0, 0);"
    )
    assert undo.Undo.what == undo.MACRO
    assert interp_rst.get_variable2("after_fill") == 0.0
    assert interp_rst.get_variable2("after_reset") == 10.0
    # Cleared on macro exit by `Interpreter.finish_up():2067` calling `func.update_display()`.
    assert interp_rst.func.updateNeeded is False

    interp = _run("changeValues(20, 35, 250);")
    assert interp.func.updateNeeded is False
    expected = np.where((arr >= 20) & (arr <= 35), 250, arr)
    assert np.array_equal(imp.plane(), expected)

    # 32-bit NaN replacement
    arr32 = np.array([[1.0, float("nan")], [2.0, 3.0]], dtype=np.float32)
    imp32 = ImagePlus.from_array("nan32", arr32)
    WindowManager.set_temp_current_image(imp32)
    _run("changeValues(NaN, NaN, -5.0);")
    assert float(imp32.plane()[0, 1]) == -5.0
    assert float(imp32.plane()[0, 0]) == 1.0


def test_drawing_primitives_and_set_line_width():
    imp = ImagePlus.from_array("draw", np.zeros((20, 20), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    interp = _run(
        "setColor(200);"
        "setLineWidth(3);"
        "setForegroundColor(255, 255, 255);"
        "lw_kept = 0;"
        "setColor(200);"
        "drawLine(2, 2, 10, 2);"
        "moveTo(2, 5);"
        "lineTo(8, 5);"
        "setLineWidth(1);"
        "drawRect(1, 8, 5, 4);"
        "fillRect(10, 10, 3, 3);"
        "drawOval(12, 1, 6, 6);"
        "fillOval(12, 12, 5, 5);"
    )
    assert interp.func.globalLineWidth == 1
    px = imp.plane()
    # Line width 3 painted above/below y=2
    assert int(px[2, 5]) == 200
    assert int(px[1, 5]) == 200
    # moveTo(2,5) + lineTo(8,5) with width 3
    assert int(px[5, 5]) == 200
    # drawRect(1, 8, 5, 4) with width 1: outline inside box (1..5, 8..11)
    assert int(px[8, 1]) == 200
    assert int(px[11, 5]) == 200
    assert int(px[9, 3]) == 0
    # fillRect(10, 10, 3, 3)
    assert np.all(px[10:13, 10:13] == 200)
    # drawOval / fillOval painted pixels
    assert int(px[14, 14]) == 200
    assert np.any(px[1:8, 12:19] == 200)

    # RGB drawing with setColor(r, g, b)
    imp_rgb = ImagePlus("rgb", np.zeros((1, 1, 1, 8, 8), dtype=np.uint32), COLOR_RGB)
    WindowManager.set_temp_current_image(imp_rgb)
    _run("setColor(255, 16, 32); fillRect(1, 1, 2, 2);")
    assert int(imp_rgb.plane()[1, 1]) == 0xFFFF1020


# ---------------------------------------------------------------------------
# 6. Display-free layer check (no PySide6 import from pyfiji.ij1.functions)
# ---------------------------------------------------------------------------

def test_b26_3_functions_import_without_pyside6():
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import pyfiji.ij1.functions; "
        "import pyfiji.ij1.macro_builtins_image_io; "
        "import pyfiji.ij1.macro_builtins_str_math; "
        "print('ok')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "ok"
