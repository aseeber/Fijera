"""Tests for Batch 30 (`B30-3`): macro language finishing sweep."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    flood_filler,
    functions,
    image_canvas,
    image_plus,
    image_window,
    macro,
    macro_constants as mc,
    options,
    program as program_module,
    roi,
    text,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY32, GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b30_state():
    saved_img_listener = image_plus.show_listener
    saved_font_listener = text.available_font_families_listener
    saved_set_ij_menu_bar = options.set_ij_menu_bar
    saved_debug_mode = options.debug_mode

    image_plus.show_listener = None
    text.available_font_families_listener = None
    options.set_ij_menu_bar = False
    options.debug_mode = False
    functions.reset_session_options()
    functions._MENU_REGISTRY.clear()
    WindowManager.reset()
    macro.reset()
    Interpreter.set_batch_mode(False)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.reset_escape()

    yield

    image_plus.show_listener = saved_img_listener
    text.available_font_families_listener = saved_font_listener
    options.set_ij_menu_bar = saved_set_ij_menu_bar
    options.debug_mode = saved_debug_mode
    functions.reset_session_options()
    functions._MENU_REGISTRY.clear()
    WindowManager.reset()
    macro.reset()
    Interpreter.set_batch_mode(False)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.reset_escape()


def _run(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


def _assert_macro_error(code: str, expected_substr: str) -> None:
    with pytest.raises(MacroError) as exc:
        _run(code)
    assert expected_substr in exc.value.message


def _get_array_strings(interp: Interpreter, name: str) -> list[str]:
    for i in range(interp.topOfStack, -1, -1):
        v = interp.stack[i]
        if v is not None and interp.pgm.table[v.symTabIndex].str == name:
            return [el.get_string() for el in v.get_array()]
    raise KeyError(name)


def _attach_window(imp: ImagePlus) -> image_window.ImageWindow:
    win = image_window.ImageWindow(imp)
    ic = image_canvas.ImageCanvas(imp, window=win)
    win.canvas = ic
    imp.win = win
    return win


# ---------------------------------------------------------------------------
# 1. BUILT_IDS == 208, 2-way consistency & remaining 3 refusals
# ---------------------------------------------------------------------------

def test_built_ids_208_two_way_consistency_and_call_ext_exec_refused():
    assert len(functions.BUILT_IDS) == 208
    for built_id in (318, 2028, 3004, 3005):
        assert built_id in functions.BUILT_IDS
    for unbuilt_id in (mc.CALL, mc.EXT, 2026):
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

    for macro_src in (
        'call("ij.IJ.getVersion");',
        'Ext.doSomething();',
        'exec("echo", "hi");',
    ):
        with pytest.raises(NotTranscribed):
            _run(macro_src)


# ---------------------------------------------------------------------------
# 2. dump(), getFontList(), newMenu(), debug()
# ---------------------------------------------------------------------------

def test_dump_logs_symbol_table_program_and_active_stack():
    _run(
        "num = 42;\n"
        'label = "hello";\n'
        "arr = newArray(10, 20, 30);\n"
        "dump();\n"
    )
    joined = "\n".join(IJ.logs)
    assert "Symbol Table" in IJ.logs
    assert "Tokenized Program" in IJ.logs
    assert "Stack" in IJ.logs
    assert "num 42" in joined
    assert 'label "hello"' in joined
    assert "arr array[3]" in joined


def test_get_font_list_deterministic_sorted():
    interp = _run(
        "fonts = getFontList();\n"
        "n = fonts.length;\n"
        'first = fonts[0];\n'
    )
    fonts = _get_array_strings(interp, "fonts")
    assert fonts == sorted(fonts)
    assert len(fonts) == int(interp.get_variable2("n"))
    assert interp.get_string_variable("first") == fonts[0]
    for required in (
        "SansSerif",
        "Serif",
        "Monospaced",
        "Dialog",
        "DialogInput",
        "Liberation Sans",
        "Arial",
    ):
        assert required in fonts


def test_new_menu_registers_and_returns_items_and_validates():
    interp = _run(
        'items = newArray("Item A", "Item B", "-");\n'
        'ret = newMenu("My Menu Tool", items);\n'
        "rlen = ret.length;\n"
        "r0 = ret[0];\n"
        "r2 = ret[2];\n"
    )
    assert int(interp.get_variable2("rlen")) == 3
    assert interp.get_string_variable("r0") == "Item A"
    assert interp.get_string_variable("r2") == "-"
    reg = functions.get_registered_menus()
    assert reg["My Menu Tool"] == ["Item A", "Item B", "-"]
    assert interp.func.menus["My Menu Tool"] == ["Item A", "Item B", "-"]

    _assert_macro_error('items = newArray("A"); newMenu("", items);', "Menu name expected")
    _assert_macro_error('newMenu("Bad", 123);', "Array expected")


def test_debug_modes_dump_abort_conditional_and_errors():
    interp = _run('out = debug("run");')
    assert interp.get_string_variable("out") == ""
    assert interp.func.debug_mode == 4

    interp = _run('debug("step");')
    assert interp.func.debug_mode == 1

    interp = _run('debug("trace");')
    assert interp.func.debug_mode == 2

    interp = _run('debug("fast-trace");')
    assert interp.func.debug_mode == 3

    _run('x = 7; debug("dump");')
    assert "Stack" in IJ.logs
    assert any("x 7" in line for line in IJ.logs)

    # conditional is a no-op when debug_mode is False, sets STEP when True
    interp_off = _run('debug("conditional");')
    assert interp_off.func.debug_mode == 0
    options.debug_mode = True
    interp_on = _run('debug("conditional");')
    assert interp_on.func.debug_mode == 1

    # abort sets done=True cleanly so statements after it do not run
    interp_abort = _run('a = 1; debug("abort"); a = 2;')
    assert interp_abort.get_variable2("a") == 1.0

    _assert_macro_error('debug("invalid-mode");', "Argument must be")


# ---------------------------------------------------------------------------
# 3. Property.setList
# ---------------------------------------------------------------------------

def test_property_set_list_parser_and_roundtrip():
    imp = ImagePlus.from_array("props", np.zeros((4, 4), dtype=np.uint8))
    imp.set_prop("stale", "old")
    WindowManager.set_current_image(imp)

    props_text = (
        "# comment line\\n"
        "! bang comment\\n"
        "alpha = 1\\n"
        "beta : two\\n"
        "gamma three\\n"
        "cont = hello \\\\\\n"
        "   world\\n"
        "escaped = line1\\\\nline2\\\\t\\\\r\\\\\\\\\\\\u0041\\n"
        "empty=\\n"
    )
    interp = _run(
        f'Property.setList("{props_text}");\n'
        'a = Property.get("alpha");\n'
        'b = Property.get("beta");\n'
        'g = Property.get("gamma");\n'
        'c = Property.get("cont");\n'
        'e = Property.get("escaped");\n'
        'stale = Property.get("stale");\n'
        'lst = Property.getList();\n'
    )
    assert interp.get_string_variable("a") == "1"
    assert interp.get_string_variable("b") == "two"
    assert interp.get_string_variable("g") == "three"
    assert interp.get_string_variable("c") == "hello world"
    assert interp.get_string_variable("e") == "line1\nline2\t\r\\A"
    assert interp.get_string_variable("stale") == ""
    assert imp.get_prop("empty") == ""
    assert "alpha=1\n" in interp.get_string_variable("lst")


# ---------------------------------------------------------------------------
# 4. ImagePlus.hide() and setBatchMode("hide") / setBatchMode("show")
# ---------------------------------------------------------------------------

def test_image_plus_hide_and_set_batch_mode_hide_show():
    imp = ImagePlus.from_array("vis", np.zeros((8, 8), dtype=np.uint8))
    imp.set_overlay([roi.Roi(1, 1, 2, 2)])
    win = _attach_window(imp)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    assert imp.is_visible()
    assert imp in WindowManager.images

    # setBatchMode("hide") hides the visible window and moves image to batch table
    _run('setBatchMode("hide");')
    assert win.closed is True
    assert imp.win is None
    assert imp not in WindowManager.images
    assert Interpreter.is_batch_mode() is True
    assert Interpreter.imageTable is not None and imp in Interpreter.imageTable
    assert imp.overlay is not None and len(imp.overlay) == 1

    # setBatchMode("show") displays it again via show_listener
    shown_calls = []

    def fake_show(target):
        shown_calls.append(target)
        return _attach_window(target)

    image_plus.show_listener = fake_show
    _run('setBatchMode("show");')
    assert shown_calls == [imp]
    assert imp.win is not None
    assert imp not in (Interpreter.imageTable or [])

    # Direct ImagePlus.hide() without window removes from batch table
    imp2 = ImagePlus.from_array("headless", np.zeros((4, 4), dtype=np.uint8))
    Interpreter.set_batch_mode(True)
    Interpreter.add_batch_mode_image(imp2)
    assert imp2 in Interpreter.imageTable
    imp2.hide()
    assert imp2 not in Interpreter.imageTable


# ---------------------------------------------------------------------------
# 5. 32-bit float FloodFiller (4- and 8-connected, same-value & NaN)
# ---------------------------------------------------------------------------

def test_flood_filler_32bit_float_direct_and_macro():
    # Diagonal barrier separating two 1.5 regions
    arr = np.full((5, 5), 9.25, dtype=np.float32)
    arr[0:2, 0:2] = 1.5
    arr[2:4, 2:4] = 1.5
    arr[1, 2] = 9.25
    arr[2, 1] = 9.25

    ff4 = flood_filler.FloodFiller(arr.copy())
    assert ff4.fill(0, 0, -3.5) is True
    assert ff4.pixels[0, 0] == np.float32(-3.5)
    assert ff4.pixels[1, 1] == np.float32(-3.5)
    assert ff4.pixels[2, 2] == np.float32(1.5)  # sealed diagonally for 4-connected
    assert ff4.fill(0, 0, -3.5) is False  # same-value guard

    ff8 = flood_filler.FloodFiller(arr.copy())
    assert ff8.fill8(0, 0, -3.5) is True
    assert ff8.pixels[2, 2] == np.float32(-3.5)  # crossed diagonal for 8-connected
    assert ff8.pixels[4, 4] == np.float32(9.25)

    # NaN handling: NaN region fills cleanly and NaN-to-NaN guards without looping
    nan_arr = np.full((4, 4), np.nan, dtype=np.float32)
    nan_arr[0, 3] = 5.0
    ff_nan = flood_filler.FloodFiller(nan_arr)
    assert ff_nan.fill(0, 0, np.nan) is False
    assert ff_nan.fill(0, 0, 2.25) is True
    assert ff_nan.pixels[1, 1] == np.float32(2.25)
    assert ff_nan.pixels[0, 3] == np.float32(5.0)

    # Macro floodFill(x, y) & floodFill(x, y, "8-connected") on GRAY32 image
    imp32 = ImagePlus("f32", arr.reshape(1, 1, 1, 5, 5).copy(), GRAY32)
    WindowManager.set_current_image(imp32)
    _run("setColor(4.5); floodFill(0, 0);")
    assert float(imp32.plane()[0, 0]) == pytest.approx(4.5)
    assert float(imp32.plane()[2, 2]) == pytest.approx(1.5)

    imp32_8 = ImagePlus("f32_8", arr.reshape(1, 1, 1, 5, 5).copy(), GRAY32)
    WindowManager.set_temp_current_image(imp32_8)
    _run('setColor(4.5); floodFill(0, 0, "8-connected");')
    assert float(imp32_8.plane()[2, 2]) == pytest.approx(4.5)


# ---------------------------------------------------------------------------
# 6. Roi non_scalable / min_stroke_width & session setOption flags
# ---------------------------------------------------------------------------

def test_roi_non_scalable_min_stroke_width_and_session_set_options():
    imp = ImagePlus.from_array("roi_flags", np.zeros((32, 32), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    _run(
        'setFont("SansSerif", 12, "nonscal");\n'
        'Overlay.drawString("NS", 4, 16);\n'
        "Overlay.show();\n"
        "makeRectangle(2, 2, 10, 10);\n"
        "Roi.setMinStrokeWidth(0.75);\n"
        'setOption("supportMacroUndo", true);\n'
        'setOption("mouseWheel", false);\n'
        'setOption("setIJMenuBar", true);\n'
    )
    assert imp.overlay is not None and len(imp.overlay) == 1
    assert imp.overlay[0].is_non_scalable() is True
    assert imp.roi.get_min_stroke_width() == pytest.approx(0.75)

    imp.roi.set_stroke_width(0.2, imp)
    assert roi._scaled_stroke(imp.roi, 2.0) == pytest.approx(0.75)

    assert functions.get_session_option("supportmacroundo") is True
    assert functions.get_session_option("mousewheel") is False
    assert functions.get_session_option("setijmenubar") is True
    assert options.set_ij_menu_bar is True

    assert "supportmacroundo" not in functions.Functions.OPTIONS_ABSENT
    assert "mousewheel" not in functions.Functions.OPTIONS_ABSENT
    assert "setijmenubar" not in functions.Functions.OPTIONS_ABSENT
    assert "disablepopupmenu" in functions.Functions.OPTIONS_ABSENT

    with pytest.raises(NotTranscribed, match="disablePopupMenu"):
        _run('setOption("disablePopupMenu", true);')


# ---------------------------------------------------------------------------
# 7. Headless guarantee: PySide6 is never imported
# ---------------------------------------------------------------------------

def test_pyside6_not_imported():
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ij1 import functions\n"
        "from pyfiji.ij1.image_plus import GRAY32, ImagePlus\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = ImagePlus('f32', np.zeros((1, 1, 1, 8, 8), dtype=np.float32), GRAY32)\n"
        "WindowManager.set_current_image(imp)\n"
        "i = Interpreter()\n"
        "macro_src = (\n"
        "    'fonts = getFontList(); nfonts = fonts.length; '\n"
        "    'm = newMenu(\"T\", newArray(\"A\", \"B\")); '\n"
        "    r'Property.setList(\"k=v\\n\"); '\n"
        "    'setColor(2.5); floodFill(0, 0); '\n"
        "    'setFont(\"SansSerif\", 10, \"nonscal\"); Overlay.drawString(\"X\", 1, 6); Overlay.show(); '\n"
        "    'makeRectangle(1, 1, 4, 4); Roi.setMinStrokeWidth(0.5); '\n"
        "    'setOption(\"mouseWheel\", false); '\n"
        "    'debug(\"dump\");'\n"
        ")\n"
        "i.run_with_argument(macro_src, None)\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "assert len(functions.BUILT_IDS) == 208\n"
        "print('OK', i.get_variable2('nfonts'), float(imp.plane()[0, 0]))\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip().startswith("OK ")
