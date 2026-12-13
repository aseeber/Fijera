"""Tests for Batch 36 (B36-6): desktop polish, Ext.*, live plots, SmoothWand, and save prompt."""
from __future__ import annotations

import ast
import pathlib
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (
    frame_commands,
    functions,
    generic_dialog,
    gui,
    image_plus,
    image_processor,
    image_window,
    macro,
    macro_constants as mc,
    non_blocking_generic_dialog as nbgd,
    options,
    plot as plot_mod,
    plot_window,
    prefs,
    roi as roi_module,
    toolbar,
    yes_no_cancel_dialog,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_b36_state():
    prev_debug = options.debug_mode
    prev_current = WindowManager.current_image
    prev_temp = WindowManager.temp_current_image
    prev_img_listeners = list(image_plus._listeners)
    prev_show_listener = image_plus.show_listener
    prev_roi_listeners = list(roi_module._listeners)
    prev_ync_listener = yes_no_cancel_dialog.show_listener
    prev_gd_listener = generic_dialog.show_listener
    prev_opt2 = prefs.get(prefs.OPTIONS2)
    prev_reg = dict(getattr(IJ, "_plugin_registry", {}))
    image_plus.show_listener = None
    Interpreter.set_batch_mode(False)
    toolbar.reset_slots()
    plot_window.reset()
    IJ.logs.clear()
    try:
        yield
    finally:
        options.debug_mode = prev_debug
        Interpreter.set_batch_mode(False)
        WindowManager.set_current_image(prev_current)
        WindowManager.set_temp_current_image(prev_temp)
        image_plus._listeners[:] = prev_img_listeners
        image_plus.show_listener = prev_show_listener
        roi_module._listeners[:] = prev_roi_listeners
        yes_no_cancel_dialog.show_listener = prev_ync_listener
        generic_dialog.show_listener = prev_gd_listener
        prefs.set(prefs.OPTIONS2, prev_opt2)
        prefs.set_string("toolbar.tool00", None)
        prefs.set_string("toolbar.tool01", None)
        IJ._plugin_registry = prev_reg
        toolbar.reset_slots()
        plot_window.reset()
        macro.reset()
        IJ.logs.clear()


# ---------------------------------------------------------------------------
# 1. frame_commands.py: MACRO_ITEMS arms
# ---------------------------------------------------------------------------

def test_frame_commands_macro_items_run_via_macro_runner(monkeypatch):
    entries = ("Debug Mode", "Hyperstack", frame_commands.DIVIDER, "Blobs")
    options.debug_mode = False
    assert frame_commands.item_selected(entries, 0) == "Debug Mode"
    assert options.debug_mode is True

    # Hyperstack macro arm routes through IJ.run_macro and builds a labeled Hyperstack (W1-2)
    Interpreter.set_batch_mode(True)
    try:
        assert frame_commands.item_selected(entries, 1) == "Hyperstack"
        cur_hs = WindowManager.temp_current_image or WindowManager.current_image
        assert cur_hs is not None and cur_hs.n_channels >= 1
    finally:
        Interpreter.set_batch_mode(False)
        WindowManager.reset()

    seen_macros = []
    monkeypatch.setattr(IJ, "run_macro", lambda macro, arg="": seen_macros.append((macro, arg)) or "")
    assert frame_commands.item_selected(entries, 1) == "Hyperstack"
    assert seen_macros == [(frame_commands.MACRO_ITEMS["Hyperstack"], "")]
    assert frame_commands.item_selected(entries, 2) == frame_commands.DIVIDER
    assert frame_commands.item_selected(entries, -1) is None


# ---------------------------------------------------------------------------
# 2. ij.py: SmoothWandTool macro & zero refusals in ij.py
# ---------------------------------------------------------------------------

def test_do_wand_smooth_runs_smooth_wand_macro_and_ij_has_no_refusals():
    arr = np.zeros((20, 20), dtype=np.uint8)
    arr[5:15, 5:15] = 200
    imp = ImagePlus.from_array("smooth_thr", arr)
    imp.set_threshold(100.0, 255.0, image_processor.RED_LUT)

    n = IJ.do_wand(imp, 10, 10, 0.0, "4-connected smooth")
    assert n > 0
    assert imp.roi is not None
    # SmoothWandTool replaces TRACED_ROI with polygon + Interpolate (FREEROI)
    assert imp.roi.type in (roi_module.FREEROI, roi_module.POLYGON)
    _bx, _by, bw, bh = imp.roi.bounds_rect()
    assert bw >= 8 and bh >= 8

    # Non-thresholded image clears smooth flag (`IJ.java:1737`) -> stays TRACED_ROI
    imp2 = ImagePlus.from_array("smooth_plain", arr)
    IJ.do_wand(imp2, 10, 10, 0.0, "4-connected smooth")
    assert imp2.roi is not None
    assert imp2.roi.type == roi_module.TRACED_ROI

    # Verify zero NotTranscribed raises remain in ij.py
    ij_src = pathlib.Path(IJ.__module__.replace(".", "/") + ".py")
    full_ij = pathlib.Path(__file__).resolve().parents[1] / "src" / ij_src
    tree = ast.parse(full_ij.read_text(encoding="utf-8"))
    raises = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Raise)
        and isinstance(node.exc, ast.Call)
        and getattr(node.exc.func, "id", None) == "NotTranscribed"
    ]
    assert raises == []


# ---------------------------------------------------------------------------
# 3. image_window.py: raise_save_prompt & cancellable close
# ---------------------------------------------------------------------------

def test_raise_save_prompt_yes_no_cancel_and_close_guards(tmp_path, monkeypatch):
    imp = ImagePlus("short.tif", np.zeros((4, 4), dtype=np.uint8))
    imp.changes = True
    # Guards preserved: HAS_APPLICATION is False -> prompts_before_closing is False
    assert image_window.HAS_APPLICATION is False
    assert image_window.prompts_before_closing(
        imp, image_window.HAS_APPLICATION, batch_mode=False, macro_running=False
    ) is False
    assert image_window.prompts_before_closing(imp, True, True, False) is False
    assert image_window.prompts_before_closing(imp, True, False, True) is False
    assert image_window.prompts_before_closing(imp, True, False, False) is True

    # Cancel -> returns False
    seen = {}

    def _cancel(dlg):
        seen["msg"] = dlg.msg
        seen["title"] = dlg.title
        dlg.action_performed("cancel")

    yes_no_cancel_dialog.show_listener = _cancel
    assert image_window.raise_save_prompt(imp) is False
    assert seen["title"] == "ImageJ"
    assert seen["msg"] == 'Save changes to "short.tif"?'

    # Long title (>22 chars) + locked warning
    long_imp = ImagePlus("very_long_image_title_over_22_chars.tif", np.zeros((4, 4), dtype=np.uint8))
    long_imp.lock()
    yes_no_cancel_dialog.show_listener = lambda dlg: (
        seen.update({"long_msg": dlg.msg}),
        dlg.action_performed("no"),
    )
    assert image_window.raise_save_prompt(long_imp) is True
    assert seen["long_msg"].startswith('Save changes to\n"very_long_image_title_over_22_chars.tif"?')
    assert "WARNING: This image is locked." in seen["long_msg"]

    # Yes + FileSaver.save() returning False -> returns False; returning True -> returns True
    from pyfiji.ij1 import file_saver

    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("yes")
    monkeypatch.setattr(file_saver.FileSaver, "save", lambda self: False)
    assert image_window.raise_save_prompt(imp) is False

    monkeypatch.setattr(file_saver.FileSaver, "save", lambda self: True)
    assert image_window.raise_save_prompt(imp) is True

    # Cancellable ImageWindow.close when HAS_APPLICATION is True
    win = image_window.ImageWindow(imp)
    imp.win = win
    monkeypatch.setattr(image_window, "HAS_APPLICATION", True)
    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("cancel")
    assert win.close() is False
    assert win.closed is False
    assert win.imp is imp

    yes_no_cancel_dialog.show_listener = lambda dlg: dlg.action_performed("no")
    assert win.close() is True
    assert win.closed is True


# ---------------------------------------------------------------------------
# 4. gui.py & non_blocking_generic_dialog.py
# ---------------------------------------------------------------------------

def test_new_non_blocking_dialog_preserves_default_and_wires_image_listener():
    assert not hasattr(nbgd, "IMAGE_LISTENER_ABSENT")

    imp = ImagePlus("img", np.zeros((4, 4), dtype=np.uint8))
    imp.win = image_window.ImageWindow(imp)

    # Default options2=2 (NON_BLOCKING_DIALOGS_BIT off) -> plain GenericDialog
    prefs.set(prefs.OPTIONS2, 2)
    assert not prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT)
    gd_default = gui.new_non_blocking_dialog("Filter", imp)
    assert type(gd_default) is generic_dialog.GenericDialog

    # Enable NON_BLOCKING_DIALOGS_BIT -> NonBlockingGenericDialog with imp wired
    prefs.set(prefs.OPTIONS2, 2 | prefs.NON_BLOCKING_DIALOGS_BIT.mask)
    gd_nb = gui.new_non_blocking_dialog("Filter", imp)
    assert type(gd_nb) is nbgd.NonBlockingGenericDialog
    assert gd_nb.imp is imp

    # Without imp or imp.win -> still plain GenericDialog
    assert type(gui.new_non_blocking_dialog("Filter", None)) is generic_dialog.GenericDialog

    # Showing non-blocking dialog attaches listener; closing image cancels & unblocks it
    gd_nb.add_numeric_field("Gaussian Sigma:", 2.0, 1)
    gd_nb.measure = lambda text, _font=None: len(text) * 8
    shown = threading.Event()
    saved_listener = generic_dialog.show_listener
    generic_dialog.show_listener = lambda _gd: shown.set()
    err = []

    def _run():
        try:
            gd_nb.show_dialog()
        except Exception as exc:
            err.append(exc)

    t = threading.Thread(target=_run, daemon=True)
    try:
        t.start()
        assert shown.wait(timeout=2.0)
        # Wait until window_listener is installed before closing
        for _ in range(50):
            if gd_nb.window_listener is not None:
                break
            threading.Event().wait(0.01)
        assert gd_nb.window_listener is not None
        assert gd_nb.window_listener in imp.win.listeners("window")
        assert gd_nb.window_listener in image_plus.get_listeners()

        # Close via image flush (fires ImageListener.image_closed)
        imp.flush()
        t.join(timeout=2.0)
        assert not t.is_alive()
        assert err == []
        assert gd_nb.was_canceled is True
        assert gd_nb.window_listener is None
        assert gd_nb.window_listener not in image_plus.get_listeners()
    finally:
        generic_dialog.show_listener = saved_listener


# ---------------------------------------------------------------------------
# 5. toolbar.py: built-in PlugInTool dispatch, set_prefs, >7 custom slots
# ---------------------------------------------------------------------------

def test_toolbar_builtin_tools_set_prefs_and_extra_slots():
    # 1) Built-in PlugInTool dispatch via add_macro_tool
    toolbar.add_macro_tool("Arrow Built-in Tool", None, 0)
    assert toolbar.names[toolbar.CUSTOM1] == "Arrow Tool"
    assert isinstance(toolbar.tool_runners[toolbar.CUSTOM1], toolbar.ArrowTool)
    assert toolbar.get_tool_id() == toolbar.CUSTOM1
    assert isinstance(toolbar.get_plug_in_tool(), toolbar.ArrowTool)
    # doNotSavePrefs suppressed pref write
    assert prefs.get_string(prefs.KEY_PREFIX + "toolbar.tool00") is None

    # 2) Jar macro built-in tool (Developer Menu)
    toolbar.add_macro_tool("Developer Menu Built-in Tool", None, 1)
    slot_dev = toolbar.CUSTOM2
    assert toolbar.names[slot_dev] == "Developer Menu Tool"
    assert toolbar.tool_menus[slot_dev] is not None
    assert toolbar.tool_menus[slot_dev].item_count > 0

    # 3) Single-tool install calls set_prefs (strips parenthetical hint for non-builtin)
    toolbar.reset_slots()
    toolbar.add_macro_tool("Custom Eraser (drag to erase) - C037L00ff", None)
    assert toolbar.names[toolbar.CUSTOM1] == "Custom Eraser (drag to erase)"
    assert prefs.get_string(prefs.KEY_PREFIX + "toolbar.tool00") == "Custom Eraser"

    # 4) >7 custom slots: add 10 tools cleanly (7 base + 3 extra)
    toolbar.reset_slots()
    ids = []
    for k in range(10):
        tid = toolbar.add_tool(f"ExtraTool{k} - C037")
        ids.append(tid)
    assert ids == list(range(toolbar.CUSTOM1, toolbar.CUSTOM1 + 10))
    assert toolbar.n_extra_tools == 3
    assert toolbar.get_num_tools() == toolbar.NUM_TOOLS + 3
    assert toolbar.names[toolbar.get_num_tools() - 1].startswith('"More Tools"')
    assert toolbar.ps[0] == toolbar.TOOLBAR_W + 3 * toolbar.BUTTON_WIDTH


# ---------------------------------------------------------------------------
# 6. macro_builtins_fit_plot.py: Plot.enableLive & makeHighResolution preserved
# ---------------------------------------------------------------------------

def test_plot_enable_live_and_make_high_resolution_wired():
    # Plot.makeHighResolution is now transcribed (W2-1) and produces a 2x scaled plot image
    try:
        Interpreter().run_with_argument(
            'setBatchMode(true); x = newArray(0, 1, 2); y = newArray(0, 1, 4); '
            'Plot.create("P", "X", "Y", x, y); Plot.setFontSize(9); Plot.show(); '
            'Plot.makeHighResolution("Hi", 2.0);',
            None,
        )
        assert "Hi" in WindowManager.get_image_titles()
    finally:
        Interpreter.set_batch_mode(False)
        WindowManager.reset()

    # Live plot wiring with a PlotMaker & source image
    src_imp = ImagePlus("src", np.arange(16, dtype=np.uint8).reshape(4, 4))
    calls = []

    class _StubPlotMaker:
        def get_source_image(self):
            return src_imp

        def get_plot(self):
            calls.append(len(calls) + 1)
            x = [0.0, 1.0, 2.0]
            y = [float(len(calls)), float(len(calls) + 1), float(len(calls) + 2)]
            return plot_mod.Plot("Live", "X", "Y", x, y)

    p = plot_mod.Plot("Live", "X", "Y", [0.0, 1.0], [1.0, 2.0])
    p.set_plot_maker(_StubPlotMaker())
    p_imp = p.get_image_plus()
    pw = plot_window.PlotWindow(p)
    p_imp.win = pw
    p_imp.set_plot(p)
    try:
        WindowManager.set_current_image(p_imp)

        Interpreter().run("Plot.enableLive(true);")
        assert getattr(pw, "_live_plot_listener", None) is not None
        assert pw._live_plot_listener.active is True

        # Trigger ROI modification on source image -> plot updates automatically
        src_imp.set_roi(roi_module.Roi(0, 0, 2, 2))
        assert len(calls) == 1
        assert pw.plot.get_y_values()[0] == 1.0

        # Trigger image update on source image -> plot updates again
        src_imp.notify_listeners(image_plus.UPDATED)
        assert len(calls) == 2

        # Disable live plotting -> further updates do not fire
        Interpreter().run("Plot.enableLive(false);")
        assert pw._live_plot_listener is None
        src_imp.notify_listeners(image_plus.UPDATED)
        assert len(calls) == 2
    finally:
        existing = getattr(pw, "_live_plot_listener", None)
        if existing is not None:
            existing.disable()
        p_imp.win = None
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 7. functions.py: Ext.*, MacroExtension, ExtensionDescriptor, BUILT_IDS 211
# ---------------------------------------------------------------------------

def test_ext_macro_extension_and_built_ids_211():
    assert mc.EXT == 2025
    assert mc.EXT in functions.BUILT_IDS
    assert len(functions.BUILT_IDS) == 211

    class _DemoExt(functions.MacroExtension):
        def __init__(self):
            self.calls = []

        def run(self, _arg):
            functions.Functions.register_extensions(self)

        def get_extension_functions(self):
            return [
                functions.ExtensionDescriptor.new_descriptor("ping", self),
                functions.ExtensionDescriptor.new_descriptor(
                    "echo",
                    self,
                    self.ARG_STRING,
                    self.ARG_NUMBER | self.ARG_OPTIONAL,
                ),
                functions.ExtensionDescriptor.new_descriptor(
                    "splitOut",
                    self,
                    self.ARG_STRING,
                    self.ARG_STRING | self.ARG_OUTPUT,
                    self.ARG_NUMBER | self.ARG_OUTPUT,
                ),
                functions.ExtensionDescriptor.new_descriptor(
                    "sumArray",
                    self,
                    self.ARG_ARRAY,
                ),
            ]

        def handle_extension(self, name, args):
            self.calls.append((name, args))
            if name == "ping":
                return "pong"
            if name == "echo":
                text, num = args[0], args[1]
                return f"{text}:{num}"
            if name == "splitOut":
                src = args[0]
                args[1][0] = src.upper()
                args[2][0] = float(len(src))
                return None
            if name == "sumArray":
                return str(sum(args[0]))
            return None

    IJ.register_plugin("Demo_Ext", _DemoExt)
    try:
        interp = Interpreter()
        interp.run(
            'Ext.install("Demo_Ext");\n'
            'p = Ext.ping();\n'
            'e1 = Ext.echo("hi", 7);\n'
            'e2 = Ext.echo("only");\n'
            'var outS, outN;\n'
            'Ext.splitOut("abc", outS, outN);\n'
            'arr = newArray(1, 2, 3.5);\n'
            's = Ext.sumArray(arr);\n'
        )
        assert interp.get_string_variable("p") == "pong"
        assert interp.get_string_variable("e1") == "hi:7.0"
        assert interp.get_string_variable("e2") == "only:None"
        assert interp.get_string_variable("outS") == "ABC"
        assert interp.get_variable2("outN") == 3.0
        assert interp.get_string_variable("s") == "6.5"

        # Unrecognized Ext function and missing plugin error cleanly
        with pytest.raises(MacroError) as exc1:
            Interpreter().run('Ext.install("NoSuchPlugin");')
        assert "Plugin not found" in exc1.value.message

        with pytest.raises(MacroError) as exc2:
            Interpreter().run('Ext.missingFn();')
        assert "Unrecognized Ext function" in exc2.value.message
    finally:
        reg = getattr(IJ, "_plugin_registry", None)
        if isinstance(reg, dict):
            reg.pop("Demo_Ext", None)
