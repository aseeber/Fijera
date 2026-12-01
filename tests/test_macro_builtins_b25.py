"""Tests for Batch 25 (`B25-2`) retired macro built-in refusals in `functions.py`."""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    auto_thresholder,
    composite_image,
    generic_dialog,
    macro,
    roi,
    roi_manager as rm_module,
    text_panel,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_b25_state():
    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    WindowManager.reset()
    rm_module.reset_statics()
    macro.reset()
    yield
    WindowManager.reset()
    rm_module.reset_statics()
    macro.reset()
    generic_dialog.show_listener = saved_listener
    generic_dialog.measurer = saved_measurer


def _run(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


# ---------------------------------------------------------------------------
# 1. getList("threshold.methods")
# ---------------------------------------------------------------------------

def test_get_list_threshold_methods_returns_all_seventeen_methods():
    interp = _run(
        'm = getList("threshold.methods");'
        'n = m.length;'
        'first = m[0];'
        'otsu = m[11];'
        'last = m[n - 1];'
        'joined = "";'
        'for (i = 0; i < n; i++) {'
        '  if (i > 0) joined = joined + ",";'
        '  joined = joined + m[i];'
        '}'
    )
    expected = list(auto_thresholder.get_methods())
    assert len(expected) == 17
    assert interp.get_variable2("n") == 17.0
    assert interp.get_string_variable("first") == expected[0] == "Default"
    assert interp.get_string_variable("otsu") == "Otsu"
    assert interp.get_string_variable("last") == expected[-1] == "Yen"
    assert interp.get_string_variable("joined").split(",") == expected


# ---------------------------------------------------------------------------
# 2. CompositeImage getLut / setLut
# ---------------------------------------------------------------------------

def test_composite_image_get_lut_and_set_lut_per_channel():
    planes = np.zeros((1, 2, 1, 4, 4), dtype=np.uint8)
    imp = ImagePlus("cmp", planes, GRAY8)
    composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.luts[0].min, imp.luts[0].max = 10.0, 200.0
    imp.luts[1].min, imp.luts[1].max = 20.0, 240.0
    WindowManager.set_temp_current_image(imp)
    try:
        interp = _run(
            'getLut(r, g, b);'
            'r0 = r[0]; r255 = r[255]; g255 = g[255]; b255 = b[255];'
            'for (i = 0; i < 256; i++) { r[i] = 255 - i; g[i] = 0; b[i] = i; }'
            'setLut(r, g, b);'
            'getLut(r2, g2, b2);'
            'chk_r0 = r2[0]; chk_b255 = b2[255];'
            'Stack.setChannel(2);'
            'getLut(cr, cg, cb);'
            'ch2_g255 = cg[255]; ch2_r255 = cr[255];'
        )
    finally:
        WindowManager.set_temp_current_image(None)

    # Channel 1 initially red ramp: (i, 0, 0)
    assert interp.get_variable2("r0") == 0.0
    assert interp.get_variable2("r255") == 255.0
    assert interp.get_variable2("g255") == 0.0
    assert interp.get_variable2("b255") == 0.0

    # Channel 1 updated and preserves display range (10, 200)
    assert interp.get_variable2("chk_r0") == 255.0
    assert interp.get_variable2("chk_b255") == 255.0
    ch1_lut = composite_image.get_channel_lut(imp, 1)
    assert int(ch1_lut.palette[0, 0]) == 255
    assert int(ch1_lut.palette[255, 2]) == 255
    assert (ch1_lut.min, ch1_lut.max) == (10.0, 200.0)

    # Channel 2 remained green ramp: (0, i, 0) with (20, 240)
    assert interp.get_variable2("ch2_g255") == 255.0
    assert interp.get_variable2("ch2_r255") == 0.0
    ch2_lut = composite_image.get_channel_lut(imp, 2)
    assert (ch2_lut.min, ch2_lut.max) == (20.0, 240.0)
    assert interp.func.updateNeeded is False


# ---------------------------------------------------------------------------
# 3. makeRectangle(x, y, width, height, cornerDiameter)
# ---------------------------------------------------------------------------

def test_make_rectangle_with_corner_diameter_sets_rounded_roi():
    imp = ImagePlus.from_array("rect", np.zeros((32, 32), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)
    try:
        _run("makeRectangle(4, 6, 12, 14, 8);")
        assert imp.roi is not None
        assert imp.roi.type == roi.RECTANGLE
        assert imp.roi.bounds_rect() == (4, 6, 12, 14)
        assert imp.roi.corner_diameter == 8
        assert imp.roi.sub_pixel is True

        _run("makeRectangle(1.5, 2.5, 5.25, 6.75, 3);")
        assert imp.roi is not None
        assert imp.roi.bounds == (1.5, 2.5, 5.25, 6.75)
        assert imp.roi.bounds_rect() == (1, 2, 6, 7)
        assert imp.roi.corner_diameter == 3

        _run("makeRectangle(2, 3, 8, 9, 0);")
        assert imp.roi is not None
        assert imp.roi.bounds_rect() == (2, 3, 8, 9)
        assert imp.roi.corner_diameter == 0
    finally:
        WindowManager.set_temp_current_image(None)


# ---------------------------------------------------------------------------
# 4. Dialog.addMessage(msg, size[, color])
# ---------------------------------------------------------------------------

def test_dialog_add_message_optional_size_and_color():
    seen: list[generic_dialog.GenericDialog] = []
    generic_dialog.measurer = lambda: (lambda text, font=None: len(text) * 7)

    def _stub(gd: generic_dialog.GenericDialog) -> None:
        seen.append(gd)
        gd.was_oked = True
        gd.was_canceled = False

    generic_dialog.show_listener = _stub

    Macro_Runner().run_macro(
        'Dialog.create("MsgTest");'
        'Dialog.addString("LongFieldLabel", "123456789012345678901234");'
        'Dialog.addMessage("Plain");'
        'Dialog.addMessage("Sized", 10);'
        'Dialog.addMessage("HexColor", 14, "#ff0080");'
        'Dialog.addMessage("NamedColor", 12, "blue");'
        'Dialog.addMessage("BadColor", 11, "notacolor");'
        'Dialog.show();',
        "",
    )

    assert len(seen) == 1
    msg_cells = [c for c in seen[0].cells if c.kind == "Label" and c.text != "LongFieldLabel"]
    assert len(msg_cells) == 5
    assert (msg_cells[0].text, msg_cells[0].font, msg_cells[0].color) == ("Plain", None, None)
    assert (msg_cells[1].text, msg_cells[1].font, msg_cells[1].color) == (
        "Sized", ("SansSerif", 10), None,
    )
    assert (msg_cells[2].text, msg_cells[2].font, msg_cells[2].color) == (
        "HexColor", ("SansSerif", 14), (255, 0, 128),
    )
    assert (msg_cells[3].text, msg_cells[3].font, msg_cells[3].color) == (
        "NamedColor", ("SansSerif", 12), (0, 0, 255),
    )
    assert (msg_cells[4].text, msg_cells[4].font, msg_cells[4].color) == (
        "BadColor", ("SansSerif", 11), (0, 0, 0),
    )


# ---------------------------------------------------------------------------
# 5. getPixel fractional interpolation & 1-arg getPixel(index)
# ---------------------------------------------------------------------------

def test_get_pixel_fractional_uncalibrated_and_one_arg_gray_and_float():
    arr8 = np.array([
        [0, 10, 20, 30],
        [20, 30, 40, 50],
        [40, 50, 60, 70],
        [60, 70, 80, 90],
    ], dtype=np.uint8)
    imp8 = ImagePlus.from_array("g8", arr8)
    cal = Calibration(bit_depth=8)
    cal.set_function(0, [100.0, 2.0], "units")  # STRAIGHT_LINE = 0 -> calibrated
    imp8.set_calibration(cal)

    WindowManager.set_temp_current_image(imp8)
    try:
        interp = _run(
            "v_int = getPixel(1, 1);"
            "v_frac = getPixel(0.5, 0.5);"
            "v_out = getPixel(-2.0, 0.5);"
            "v_idx = getPixel(6);"
        )
    finally:
        WindowManager.set_temp_current_image(None)

    assert interp.get_variable2("v_int") == 30.0
    # Uncalibrated bilinear: (0 + 10 + 20 + 30) / 4 = 15.0
    assert interp.get_variable2("v_frac") == 15.0
    assert interp.get_variable2("v_out") == 0.0
    # Index 6 -> row 1, col 2 -> 40.0
    assert interp.get_variable2("v_idx") == 40.0
    # Calibration restored on imp8
    assert imp8.calibration is not None
    assert imp8.calibration.calibrated()

    arr32 = np.array([[1.25, 2.25], [3.25, 4.25]], dtype=np.float32)
    imp32 = ImagePlus.from_array("g32", arr32)
    WindowManager.set_temp_current_image(imp32)
    try:
        interp32 = _run("f_frac = getPixel(0.5, 0.5); f_idx = getPixel(3);")
    finally:
        WindowManager.set_temp_current_image(None)
    assert interp32.get_variable2("f_frac") == 2.75
    assert interp32.get_variable2("f_idx") == 4.25


def test_get_pixel_fractional_and_one_arg_color_rgb():
    # 2x2 opaque RGB: (10,20,30), (30,40,50) / (50,60,70), (70,80,90)
    rgb = np.array([
        [0xFF0A141E, 0xFF1E2832],
        [0xFF323C46, 0xFF46505A],
    ], dtype=np.uint32)
    imp_rgb = ImagePlus("rgb", rgb[None, None, None, :, :], COLOR_RGB)
    WindowManager.set_temp_current_image(imp_rgb)
    try:
        interp = _run(
            "c_frac = getPixel(0.5, 0.5);"
            "c_oob = getPixel(1.5, 0.5);"
            "c_idx0 = getPixel(0);"
            "c_idx3 = getPixel(3);"
        )
    finally:
        WindowManager.set_temp_current_image(None)

    # Bilinear midpoint: R=(10+30+50+70)/4=40, G=50, B=60 -> 0xFF28323C signed int32
    expected_mid = float(-((1 << 32) - 0xFF28323C))
    expected_p0 = float(-((1 << 32) - 0xFF0A141E))
    expected_p3 = float(-((1 << 32) - 0xFF46505A))
    assert interp.get_variable2("c_frac") == expected_mid
    assert interp.get_variable2("c_oob") == 0.0
    assert interp.get_variable2("c_idx0") == expected_p0
    assert interp.get_variable2("c_idx3") == expected_p3


# ---------------------------------------------------------------------------
# 6. print("[Title]", s) -> TextWindow and Editor
# ---------------------------------------------------------------------------

class _StubTextWindow:
    def __init__(self, title: str):
        self.title = title
        self.text_panel = text_panel.TextPanel(title)
        self.closed = False
        WindowManager.add_window(self)

    def get_title(self) -> str:
        return self.title

    def to_front(self) -> None:
        pass

    def get_text_panel(self) -> text_panel.TextPanel:
        return self.text_panel

    def append(self, text: str) -> None:
        self.text_panel.append(text)

    def close(self) -> None:
        self.closed = True
        WindowManager.remove_window(self)


class _StubTextArea:
    def __init__(self):
        self.text = ""
        self.editable = True

    def setPlainText(self, text: str) -> None:
        self.text = text

    def setReadOnly(self, ro: bool) -> None:
        self.editable = not ro


class _StubEditor:
    def __init__(self, title: str):
        self.title = title
        self.ta = _StubTextArea()
        self.is_macro_window = False
        self.closed = False
        WindowManager.add_window(self)

    def get_title(self) -> str:
        return self.title

    def to_front(self) -> None:
        pass

    def get_text_area(self) -> _StubTextArea:
        return self.ta

    def set_is_macro_window(self, mw: bool) -> None:
        self.is_macro_window = mw

    def append(self, text: str) -> None:
        self.ta.text += text

    def close(self) -> None:
        self.closed = True
        WindowManager.remove_window(self)


class _StubPlainFrame:
    def __init__(self, title: str):
        self.title = title
        WindowManager.add_window(self)

    def get_title(self) -> str:
        return self.title

    def to_front(self) -> None:
        pass


def test_print_to_window_text_window_commands_and_append():
    tw = _StubTextWindow("StatusTable")
    tw.text_panel.set_results_table(object())
    _run('print("[StatusTable]", "rowA");')
    assert tw.text_panel.get_results_table() is None
    assert tw.text_panel.get_line_count() == 1
    assert tw.text_panel.get_line(0) == "rowA"

    _run('print("[StatusTable]", "\\\\Headings:Name\\tVal");')
    assert tw.text_panel.get_column_headings() == "Name\tVal"
    assert tw.text_panel.get_line_count() == 0

    # \Update: on empty panel appends, on non-empty replaces last line
    _run('print("[StatusTable]", "\\\\Update:A\\t1");')
    assert tw.text_panel.get_line(0) == "A\t1"
    _run('print("[StatusTable]", "\\\\Update:A\\t2");')
    assert tw.text_panel.get_line_count() == 1
    assert tw.text_panel.get_line(0) == "A\t2"

    # \Update2: pads blank lines and sets line 2
    _run('print("[StatusTable]", "\\\\Update2:C\\t3");')
    assert tw.text_panel.get_line_count() == 3
    assert tw.text_panel.get_line(1) == ""
    assert tw.text_panel.get_line(2) == "C\t3"

    # \Clear then \Close
    _run('print("[StatusTable]", "\\\\Clear");')
    assert tw.text_panel.get_line_count() == 0
    _run('print("[StatusTable]", "\\\\Close");')
    assert tw.closed is True
    assert WindowManager.get_frame("StatusTable") is None


def test_print_to_window_editor_and_error_cases():
    ed = _StubEditor("Notes.txt")
    _run('print("[Notes.txt]", "hello ");')
    _run('print("[Notes.txt]", "world");')
    assert ed.is_macro_window is True
    assert ed.ta.text == "hello world"

    _run('print("[Notes.txt]", "\\\\Update:replaced");')
    assert ed.ta.text == "replaced"
    assert ed.ta.editable is False

    _run('print("[Notes.txt]", "\\\\Close");')
    assert ed.closed is True

    with pytest.raises(MacroError) as missing:
        _run('print("[NoSuchWindow]", "x");')
    assert missing.value.message == "Window not found"

    _StubPlainFrame("OtherFrame")
    with pytest.raises(MacroError) as not_text:
        _run('print("[OtherFrame]", "x");')
    assert not_text.value.message == "Window is not text window"

    tw = _StubTextWindow("ErrTable")
    with pytest.raises(MacroError) as bad_row:
        _run('print("[ErrTable]", "\\\\Updatebad:x");')
    assert bad_row.value.message == "Row index<0 or NaN"
    assert tw.text_panel.get_line_count() == 0


# ---------------------------------------------------------------------------
# 7. roiManager("Translate", dx, dy)
# ---------------------------------------------------------------------------

def test_roi_manager_translate_wires_when_present_and_refuses_if_absent():
    class _StubRM:
        def __init__(self):
            self.calls: list[tuple[float, float]] = []

        def translate(self, dx: float, dy: float) -> None:
            self.calls.append((dx, dy))

    stub_rm = _StubRM()
    rm_module.instance = stub_rm
    _run('roiManager("Translate", 5.5, -3.25);')
    assert stub_rm.calls == [(5.5, -3.25)]
    rm_module.instance = None

    if not hasattr(rm_module.RoiManager, "translate"):
        with pytest.raises(NotTranscribed, match="RoiManager.translate"):
            _run('roiManager("Translate", 1, 2);')
    else:
        imp = ImagePlus.from_array("tr.tif", np.zeros((100, 100), dtype=np.uint8))
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        rm = rm_module.get_roi_manager()
        rm.add_roi(roi.Roi(10, 20, 30, 40))
        _run('roiManager("Translate", 5, -3);')
        assert rm.get_roi(0).bounds_rect() == (15, 17, 30, 40)


# ---------------------------------------------------------------------------
# 8. Display-free layer check (no PySide6 import from pyfiji.ij1.functions)
# ---------------------------------------------------------------------------

def test_ij1_functions_imports_without_pyside6():
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import pyfiji.ij1.functions; "
        "import pyfiji.ij1.macro_runner; "
        "print('ok')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "ok"
