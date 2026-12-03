"""Tests for Batch 28 (`B28-2`): 24 core IJ1 macro built-ins & `eval`."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    arrow,
    editor,
    functions,
    generic_dialog,
    gui,
    image_canvas,
    image_plus,
    image_processor,
    image_window,
    macro,
    macro_builtins_ui_misc as ui_misc,
    macro_constants as mc,
    program as program_module,
    roi,
    roi_decoder,
    text_roi,
    toolbar,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b28_state():
    saved_img_listener = image_plus.show_listener
    saved_gd_listener = generic_dialog.show_listener
    saved_gd_measurer = generic_dialog.measurer
    saved_ync_listener = yes_no_cancel_dialog.show_listener
    saved_ed_listener = editor.show_listener
    saved_screen_listener = gui.screen_bounds_listener
    saved_wfu_listener = ui_misc.wait_for_user_listener
    saved_tool = toolbar._current
    saved_prev_tool = toolbar._previous_tool
    saved_legacy = toolbar.legacy_mode
    saved_text_aa = text_roi.is_antialiased()

    image_plus.show_listener = None
    generic_dialog.show_listener = None
    generic_dialog.measurer = None
    yes_no_cancel_dialog.show_listener = None
    editor.show_listener = None
    gui.screen_bounds_listener = None
    ui_misc.wait_for_user_listener = None
    ui_misc._reset_key_state()
    WindowManager.reset()
    macro.reset()
    toolbar.reset_tools()
    toolbar.legacy_mode = False
    text_roi.reset_statics()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    IJ.reset_escape()

    yield

    image_plus.show_listener = saved_img_listener
    generic_dialog.show_listener = saved_gd_listener
    generic_dialog.measurer = saved_gd_measurer
    yes_no_cancel_dialog.show_listener = saved_ync_listener
    editor.show_listener = saved_ed_listener
    gui.screen_bounds_listener = saved_screen_listener
    ui_misc.wait_for_user_listener = saved_wfu_listener
    ui_misc._reset_key_state()
    WindowManager.reset()
    macro.reset()
    toolbar.reset_tools()
    toolbar._current = saved_tool
    toolbar._previous_tool = saved_prev_tool
    toolbar.legacy_mode = saved_legacy
    text_roi.reset_statics()
    text_roi.set_antialiased_text(saved_text_aa)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    IJ.reset_escape()


def _run(code: str, *, macro_name: str | None = None) -> Interpreter:
    interp = Interpreter()
    interp.macroName = macro_name
    interp.run_with_argument(code, None)
    return interp


def _assert_macro_error(code: str, expected_substr: str) -> None:
    with pytest.raises(MacroError) as exc:
        _run(code)
    assert expected_substr in exc.value.message


def _attach_window(imp: ImagePlus, x: int = 0, y: int = 0) -> image_window.ImageWindow:
    win = image_window.ImageWindow(imp, location=(x, y))
    ic = image_canvas.ImageCanvas(imp, window=win)
    win.canvas = ic
    imp.win = win
    return win


# ---------------------------------------------------------------------------
# 1. BUILT_IDS 2-way consistency & unbuilt exemplars
# ---------------------------------------------------------------------------

def test_built_ids_two_way_and_count_202():
    expected_new = {
        330, 341, 342, 343, 351, 358, 364, 379, 381, 392, 395, 397, 399, 402, 403,
        1019, 1033, 1038, 1041, 1043, 1044, 1049, 1054,
        2014,
    }
    assert len(expected_new) == 24
    assert expected_new <= functions.BUILT_IDS
    assert len(functions.BUILT_IDS) >= 202
    for unbuilt_id in (mc.CALL, 2025, 2026):
        assert unbuilt_id not in functions.BUILT_IDS

    dispatchers = [
        (mc.PREDEFINED_FUNCTIONS, "do_function"),
        (mc.NUMERIC_FUNCTIONS, "get_function_value"),
        (mc.STRING_FUNCTIONS, "get_string_function"),
        (mc.ARRAY_FUNCTIONS, "get_array_function"),
        (mc.VARIABLE_FUNCTIONS, "get_variable_function"),
    ]
    seen = set()
    for table, method in dispatchers:
        for spelling, identifier in table:
            func = functions.Functions(Interpreter(), program_module.Program())
            try:
                getattr(func, method)(identifier)
                refused = False
            except NotTranscribed as exc:
                refused = f"`{spelling}()`" in str(exc)
            except Exception:
                refused = False
            assert refused == (identifier not in functions.BUILT_IDS), (spelling, identifier)
            if not refused:
                seen.add(identifier)
    assert seen == set(functions.BUILT_IDS)


# ---------------------------------------------------------------------------
# 2. ROI built-ins: makeText, makeArrow, makeRotatedRectangle
# ---------------------------------------------------------------------------

def test_make_text_default_and_set_font():
    imp = ImagePlus.from_array("txt", np.zeros((100, 200), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    _run('makeText("abc", 10, 20);')
    r1 = imp.roi
    assert r1 is not None
    assert r1.type == roi.RECTANGLE
    assert r1.subtype == roi_decoder.SUBTYPE_TEXT
    assert r1.text == "abc"
    assert r1.text_font == ("SansSerif", "PLAIN", 12)
    assert r1.anti_alias is True
    assert (r1.x, r1.y, r1.width, r1.height) == text_roi.update_bounds(
        10, 20, 1, 1, "abc", 12, style="PLAIN", family="SansSerif", justification=text_roi.LEFT,
    )

    _run('setFont("SansSerif", 14, "bold non-aa"); makeText("Hi", 5, 8);')
    r2 = imp.roi
    assert r2 is not None
    assert r2.text_font == ("SansSerif", "BOLD", 14)
    assert r2.anti_alias is False
    assert (r2.x, r2.y, r2.width, r2.height) == text_roi.update_bounds(
        5, 8, 1, 1, "Hi", 14, style="BOLD", family="SansSerif", justification=text_roi.LEFT,
    )

    with pytest.raises(NotTranscribed):
        _run('setFont("SansSerif", 14, "italic"); makeText("Hi", 5, 8);')


def test_make_arrow_and_options():
    imp = ImagePlus.from_array("arr", np.zeros((120, 120), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    _run("makeArrow(10, 20, 60, 40);")
    r1 = imp.roi
    assert r1 is not None
    assert r1.type == roi.LINE
    assert r1.subtype == roi_decoder.SUBTYPE_ARROW
    assert r1.bounds == (10.0, 20.0, 60.0, 40.0)
    assert r1.stroke_width == 2.0
    assert (r1.x, r1.y, r1.width, r1.height) == arrow.bounds(10.0, 20.0, 60.0, 40.0)

    _run('makeArrow(10, 20, 80, 50, "notched double large");')
    r2 = imp.roi
    assert r2 is not None
    assert r2.subtype == roi_decoder.SUBTYPE_ARROW
    assert (r2.x, r2.y, r2.width, r2.height) == arrow.bounds(
        10.0, 20.0, 80.0, 50.0, arrow.NOTCHED, 15.0, 2.0, True,
    )


def test_make_rotated_rectangle():
    imp = ImagePlus.from_array("rot", np.zeros((100, 100), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    _run("makeRotatedRectangle(20, 30, 60, 50, 12);")
    r = imp.roi
    assert r is not None
    assert r.type == roi.POLYGON
    assert r.subtype == roi_decoder.SUBTYPE_ROTATED_RECT
    assert r.rect_width == 12.0
    expected = roi.make_rotated_rect_roi(20.0, 30.0, 60.0, 50.0, 12.0)
    assert (r.x, r.y, r.width, r.height, r.xs, r.ys) == (
        expected.x, expected.y, expected.width, expected.height, expected.xs, expected.ys,
    )
    x1, y1, x2, y2, w = roi.get_rotated_rect_params(r)
    assert (round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4), w) == (
        20.0, 30.0, 60.0, 50.0, 12.0,
    )


# ---------------------------------------------------------------------------
# 3. setZCoordinate, getLine, getCursorLoc, getDisplayedArea, getZoom
# ---------------------------------------------------------------------------

def test_set_z_coordinate_reads_and_writes_slice_without_moving_current():
    stack = np.zeros((3, 8, 8), dtype=np.uint8)
    stack[0, 2, 3] = 11
    stack[1, 2, 3] = 22
    stack[2, 2, 3] = 33
    imp = ImagePlus.from_array("stk", stack)
    WindowManager.set_current_image(imp)

    interp = _run(
        "s0 = getSliceNumber();"
        "p0 = getPixel(3, 2);"
        "setZCoordinate(2);"
        "p2 = getPixel(3, 2);"
        "setPixel(4, 5, 99);"
        "s1 = getSliceNumber();"
        "w = getWidth();"
        "p_after_reset = getPixel(3, 2);"
    )
    assert interp.get_variable2("s0") == 1.0
    assert interp.get_variable2("p0") == 11.0
    assert interp.get_variable2("p2") == 33.0
    assert interp.get_variable2("s1") == 1.0
    assert interp.get_variable2("p_after_reset") == 11.0
    assert int(imp.plane(1, 3, 1)[5, 4]) == 99
    assert int(imp.plane(1, 1, 1)[5, 4]) == 0

    _assert_macro_error("setZCoordinate(3);", "Z coordinate")
    _assert_macro_error("setZCoordinate(-1);", "Z coordinate")


def test_get_line_variants():
    imp = ImagePlus.from_array("ln", np.zeros((40, 40), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    i0 = _run("getLine(x1, y1, x2, y2, lw);")
    assert [i0.get_variable2(k) for k in ("x1", "y1", "x2", "y2", "lw")] == [-1.0, -1.0, -1.0, -1.0, 1.0]

    i_rect = _run("makeRectangle(2, 3, 10, 10); getLine(x1, y1, x2, y2, lw);")
    assert [i_rect.get_variable2(k) for k in ("x1", "y1", "x2", "y2", "lw")] == [-1.0, -1.0, -1.0, -1.0, 0.0]

    i_line = _run("makeLine(1.5, 2.5, 10.5, 14.5, 3); getLine(x1, y1, x2, y2, lw);")
    assert [i_line.get_variable2(k) for k in ("x1", "y1", "x2", "y2", "lw")] == [1.5, 2.5, 10.5, 14.5, 3.0]

    i_arr = _run("makeArrow(3, 4, 20, 24); getLine(x1, y1, x2, y2, lw);")
    assert [i_arr.get_variable2(k) for k in ("x1", "y1", "x2", "y2", "lw")] == [3.0, 4.0, 20.0, 24.0, 2.0]


def test_get_cursor_loc_displayed_area_and_zoom():
    imp = ImagePlus.from_array("view", np.zeros((3, 50, 60), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    _assert_macro_error("z = getZoom();", "Image not displayed")

    win = _attach_window(imp)
    ic = win.get_canvas()
    ic.set_source_rect((5, 8, 30, 25))
    ic.set_magnification(2.5)
    ic.x_mouse = 12
    ic.y_mouse = 15
    ic.flags = 16
    imp.set_slice(2)

    i_out = _run(
        "makeRectangle(30, 30, 10, 10);"
        "getCursorLoc(cx, cy, cz, cf);"
        "getDisplayedArea(ax, ay, aw, ah);"
        "zm = getZoom();"
    )
    assert [i_out.get_variable2(k) for k in ("cx", "cy", "cz", "cf")] == [12.0, 15.0, 1.0, 16.0]
    assert [i_out.get_variable2(k) for k in ("ax", "ay", "aw", "ah")] == [5.0, 8.0, 30.0, 25.0]
    assert i_out.get_variable2("zm") == 2.5

    i_in = _run("makeRectangle(10, 10, 10, 10); getCursorLoc(cx, cy, cz, cf);")
    assert i_in.get_variable2("cf") == 48.0  # 16 + 32


# ---------------------------------------------------------------------------
# 4. Window & screen: setLocation, getLocationAndSize, screenWidth, screenHeight
# ---------------------------------------------------------------------------

def test_set_location_and_get_location_and_size():
    imp = ImagePlus.from_array("win", np.zeros((40, 50), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    i0 = _run("getLocationAndSize(x, y, w, h);")
    assert [i0.get_variable2(k) for k in ("x", "y", "w", "h")] == [0.0, 0.0, 0.0, 0.0]

    win = _attach_window(imp, x=15, y=25)
    WindowManager.set_window(win)

    i1 = _run("getLocationAndSize(x, y, w, h);")
    bx, by, bw, bh = win.bounds()
    assert [i1.get_variable2(k) for k in ("x", "y", "w", "h")] == [float(bx), float(by), float(bw), float(bh)]

    _run("setLocation(120, 140);")
    assert (win.x, win.y) == (120, 140)
    assert win.bounds()[2:] == (bw, bh)

    _run("setLocation(30, 40, 200, 180);")
    assert (win.x, win.y) == (30, 40)


def test_screen_width_and_height_with_and_without_listener():
    i_headless = _run("sw = screenWidth(); sh = screenHeight();")
    assert i_headless.get_variable2("sw") == 0.0
    assert i_headless.get_variable2("sh") == 0.0

    gui.screen_bounds_listener = lambda: (0, 0, 1920, 1080)
    i_screen = _run("sw = screenWidth(); sh = screenHeight();")
    assert i_screen.get_variable2("sw") == 1920.0
    assert i_screen.get_variable2("sh") == 1080.0


# ---------------------------------------------------------------------------
# 5. UI & dialogs: showMessage, showMessageWithCancel, showText, waitForUser,
#    getNumber, getBoolean
# ---------------------------------------------------------------------------

def test_show_message_and_with_cancel_headless(capsys, monkeypatch):
    _run('showMessage("hello world");')
    _run('showMessage("My Title", "second msg");')
    captured = capsys.readouterr().out
    assert "hello world" in captured
    assert "second msg" in captured

    macro.set_options(" ")
    _run('showMessageWithCancel("Confirm", "Proceed?");')

    macro.set_options(None)
    called = []

    def _cancel(title, msg):
        called.append((title, msg))
        return False

    monkeypatch.setattr(IJ, "show_message_with_cancel", _cancel)
    with pytest.raises(MacroCanceled):
        _run('showMessageWithCancel("Stop", "Abort now?");')
    assert called == [("Stop", "Abort now?")]


def test_show_text_with_fake_editor():
    class _FakeTextArea:
        def __init__(self):
            self.text = ""

        def setPlainText(self, text: str) -> None:
            self.text = text

    class _FakeEditor:
        def __init__(self):
            self.title = "Editor"
            self.size = (0, 0)
            self.ta = _FakeTextArea()

        def set_size(self, w: int, h: int) -> None:
            self.size = (w, h)

        def create(self, title: str, text: str) -> None:
            self.title = title
            self.ta.text = text
            WindowManager.add_window(self)

        def get_title(self) -> str:
            return self.title

        def get_text_area(self) -> _FakeTextArea:
            return self.ta

    opened: list[_FakeEditor] = []

    def _ed_listener(*_args, **_kwargs):
        ed = _FakeEditor()
        opened.append(ed)
        return ed

    with pytest.raises(RuntimeError, match="editor\\.show_listener is unset"):
        _run('showText("no listener");')

    editor.show_listener = _ed_listener
    _run('showText("one arg");')
    assert len(opened) == 1
    assert opened[0].title == "Untitled"
    assert opened[0].size == (350, 300)
    assert opened[0].ta.text == "one arg"

    _run('showText("Notes", "first"); showText("Notes", "updated");')
    assert len(opened) == 2
    assert opened[1].title == "Notes"
    assert opened[1].ta.text == "updated"

    with pytest.raises(NotTranscribed, match="MacroInstaller\\.installSingleTool"):
        _run('showText("Test Action Tool - sample");')


def test_wait_for_user_headless_and_listeners(capsys):
    _run("waitForUser;")
    out = capsys.readouterr().out
    assert 'Click "OK" to continue' in out
    assert 50 in IJ.waits

    events: list[tuple[str, str]] = []
    ui_misc.wait_for_user_listener = lambda t, m: (events.append((t, m)), False)[1]
    _run('waitForUser("Do step 1");')
    _run('waitForUser("Custom Title", "Do step 2");')
    assert events == [("Action Required", "Do step 1"), ("Custom Title", "Do step 2")]

    ui_misc.wait_for_user_listener = lambda t, m: True
    with pytest.raises(MacroCanceled):
        _run('waitForUser("Cancelled");')

    ui_misc.wait_for_user_listener = None
    macro.set_options(" ")
    _run('waitForUser("Batch", "No block");')


def test_get_number_macro_options_invalid_and_cancel():
    macro.set_options("radius=12.5")
    i1 = _run('r = getNumber("Radius:", 3);', macro_name="Filter Options")
    assert i1.get_variable2("r") == 12.5

    macro.set_options("radius=not_a_number")
    i2 = _run('r = getNumber("Radius:", 4.5);')
    assert i2.get_variable2("r") == 4.5

    macro.set_options(None)
    seen = []

    def _cancel_num(gd):
        seen.append(gd.title)
        gd._was_canceled = True

    generic_dialog.measurer = lambda: (lambda s, _font=None: len(s) * 7)
    generic_dialog.show_listener = _cancel_num
    i3 = _run('r = getNumber("Enter numeric count value:", 7); after = 99;', macro_name="MyMacro Options")
    assert seen == ["MyMacro"]
    assert i3.get_variable2("r") == 7.0
    assert i3.done is True
    assert np.isnan(i3.get_variable2("after"))


def test_get_boolean_yes_no_cancel():
    observed = []

    def _choose(answer: str):
        def _listener(d):
            observed.append((d.title, d.msg, d.yes_label, d.no_label))
            d.action_performed(answer)
        return _listener

    yes_no_cancel_dialog.show_listener = _choose("yes")
    i_yes = _run('b = getBoolean("Continue?");', macro_name="Prompt Options")
    assert i_yes.get_variable2("b") == 1.0
    assert observed[-1] == ("Prompt", "Continue?", "  Yes  ", "  No  ")

    yes_no_cancel_dialog.show_listener = _choose("no")
    i_no = _run('b = getBoolean("Choose?", "Accept", "Decline"); after = 1;')
    assert i_no.get_variable2("b") == 0.0
    assert observed[-1] == ("", "Choose?", "Accept", "Decline")
    assert i_no.get_variable2("after") == 1.0

    yes_no_cancel_dialog.show_listener = _choose("cancel")
    i_cancel = _run('b = getBoolean("Abort?"); after = 1;')
    assert i_cancel.get_variable2("b") == 0.0
    assert i_cancel.done is True
    assert np.isnan(i_cancel.get_variable2("after"))


# ---------------------------------------------------------------------------
# 6. Toolbar, keys & getStringWidth
# ---------------------------------------------------------------------------

def test_tool_id_and_restore_previous_tool():
    i1 = _run(
        "t0 = toolID();"
        'setTool("oval");'
        "t1 = toolID();"
        'setTool("line");'
        "t2 = toolID();"
        "restorePreviousTool();"
        "t3 = toolID();"
    )
    assert i1.get_variable2("t0") == float(toolbar.RECTANGLE)
    assert i1.get_variable2("t1") == float(toolbar.OVAL)
    assert i1.get_variable2("t2") == float(toolbar.LINE)
    assert i1.get_variable2("t3") == float(toolbar.OVAL)

    toolbar.set_tool(toolbar.CUSTOM1)
    toolbar.legacy_mode = True
    assert _run("t = toolID();").get_variable2("t") == float(toolbar.UNUSED)


def test_set_key_down_and_is_key_down():
    i1 = _run(
        'setKeyDown("alt shift");'
        'a1 = isKeyDown("alt");'
        's1 = isKeyDown("shift");'
        'c1 = isKeyDown("control");'
        'sp1 = isKeyDown("space");'
        'setKeyDown("space");'
        'a2 = isKeyDown("alt");'
        'sp2 = isKeyDown("space");'
        'setKeyDown("control");'
        'c2 = isKeyDown("control");'
        'sp3 = isKeyDown("space");'
        'setKeyDown("none");'
        'c3 = isKeyDown("control");'
    )
    assert i1.get_variable2("a1") == 1.0
    assert i1.get_variable2("s1") == 1.0
    assert i1.get_variable2("c1") == 0.0
    assert i1.get_variable2("sp1") == 0.0
    assert i1.get_variable2("a2") == 0.0
    assert i1.get_variable2("sp2") == 1.0
    assert i1.get_variable2("c2") == 1.0
    assert i1.get_variable2("sp3") == 0.0
    assert i1.get_variable2("c3") == 0.0

    _run('setKeyDown("esc");')
    assert IJ.escape_pressed() is True

    _assert_macro_error('k = isKeyDown("tab");', "Invalid key")


def test_get_string_width():
    _assert_macro_error('w = getStringWidth("abc");', "There are no images open")

    imp = ImagePlus.from_array("strw", np.zeros((20, 20), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    plane = imp.processor()

    i1 = _run(
        'w12 = getStringWidth("abc");'
        'setFont("SansSerif", 14, "bold");'
        'w14b = getStringWidth("WWW");'
    )
    assert i1.get_variable2("w12") == float(image_processor.get_string_width(plane, "abc", 12, "PLAIN"))
    assert i1.get_variable2("w14b") == float(image_processor.get_string_width(plane, "WWW", 14, "BOLD"))

    with pytest.raises(NotTranscribed):
        _run('setFont("Monospaced", 12); w = getStringWidth("abc");')


# ---------------------------------------------------------------------------
# 7. eval (IJ1 macro, python, unsupported engines)
# ---------------------------------------------------------------------------

def test_eval_macro_and_python_and_refusals():
    i1 = _run(
        'r1 = eval("a = 2 + 3; return \\"\\" + a;");'
        'r2 = eval("return \\"arg:\\" + getArgument();", "hello");'
        'r3 = eval("x = 1;");'
        'eval("y = 2;");'
        'p1 = eval("python", "result = 6 * 7");'
        'p2 = eval("python", "unused = 1");'
    )
    assert i1.get_string_variable("r1") == "5"
    assert i1.get_string_variable("r2") == "arg:hello"
    assert i1.get_string_variable("r3") == ""
    assert i1.get_string_variable("p1") == "42"
    assert i1.get_string_variable("p2") == ""
    assert IJ.logs == []

    with pytest.raises(NotTranscribed, match="Macro_Runner\\.runJavaScript"):
        _run('eval("script", "1+1");')
    with pytest.raises(NotTranscribed, match="Macro_Runner\\.runJavaScript"):
        _run('eval("js", "1+1");')
    with pytest.raises(NotTranscribed, match="Macro_Runner\\.runBeanShell"):
        _run('eval("bsh", "1+1");')


# ---------------------------------------------------------------------------
# 8. Headless guarantee: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_pyside6_not_imported():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import gui, macro\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = ImagePlus.from_array('h', np.zeros((32, 32), dtype=np.uint8))\n"
        "WindowManager.set_current_image(imp)\n"
        "macro.set_options(' ')\n"
        "gui.screen_bounds_listener = lambda: (0, 0, 800, 600)\n"
        "i = Interpreter()\n"
        "macro_src = (\n"
        "    'makeArrow(1,1,10,10); makeText(\"hi\",2,3); '\n"
        "    'w = getStringWidth(\"abc\"); sw = screenWidth(); '\n"
        "    'r = eval(\"return 42;\");'\n"
        ")\n"
        "i.run_with_argument(macro_src, None)\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "print('OK', i.get_variable2('w'), i.get_variable2('sw'), i.get_string_variable('r'))\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip().startswith("OK ")
