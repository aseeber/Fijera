"""B35-3 verification: HTMLDialog, Macro exec/call/options/settings, MacroInstaller, Editor, WindowManager & desktop."""
from __future__ import annotations

import ast
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "pyfiji"


@pytest.fixture(autouse=True)
def _reset_b35_state():
    from pyfiji.ij1 import (
        clipboard,
        editor,
        functions,
        html_dialog,
        imagej,
        macro,
        menus,
        outside,
        prefs,
        toolbar,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    save_fg = toolbar.FOREGROUND_COLOR
    save_bg = toolbar.BACKGROUND_COLOR
    save_tool = toolbar.get_tool_id()
    save_quitting = imagej._quitting
    save_macro_names = list(menus.macro_names())

    html_dialog.reset()
    WindowManager.reset()
    functions.reset_session_options()
    toolbar.reset_slots()
    toolbar.set_tool(toolbar.RECTANGLE)
    clipboard.copy_text("")
    clipboard._text_clipboard = None
    editor.reset()
    IJ.messages.clear()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    outside.HANDOFFS.clear()
    macro.set_options(None)
    Interpreter.instance = None
    imagej._quitting = False
    yield
    html_dialog.reset()
    WindowManager.reset()
    functions.reset_session_options()
    toolbar.set_foreground_color(save_fg)
    toolbar.set_background_color(save_bg)
    toolbar.set_tool(save_tool)
    toolbar.reset_slots()
    clipboard.copy_text("")
    clipboard._text_clipboard = None
    editor.reset()
    IJ.messages.clear()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.waits.clear()
    outside.HANDOFFS.clear()
    macro.set_options(None)
    Interpreter.instance = None
    imagej._quitting = save_quitting
    menus.macro_names()[:] = save_macro_names
    prefs.reset()


def _count_not_transcribed_raises(path: pathlib.Path) -> int:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc
            name = ""
            if isinstance(exc, ast.Call):
                func = exc.func
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
            elif isinstance(exc, ast.Name):
                name = exc.id
            elif isinstance(exc, ast.Attribute):
                name = exc.attr
            if name == "NotTranscribed":
                count += 1
    return count


def test_ast_zeroed_modules_and_invariants():
    from pyfiji.ij1 import editor, functions, macro_constants as mc

    zeroed = [
        SRC / "ij1" / "channels.py",
        SRC / "ij1" / "macro_installer.py",
        SRC / "ij1" / "macro_builtins_str_math.py",
        SRC / "ij1" / "macro_builtins_array_table.py",
        SRC / "ij1" / "url_opener.py",
        SRC / "ij1" / "drag_and_drop.py",
        SRC / "ij1" / "event_listener.py",
        SRC / "ij1" / "window_manager.py",
        SRC / "ij1" / "text.py",
        SRC / "ij1" / "scaler.py",
        SRC / "ui" / "generic_dialog.py",
    ]
    for path in zeroed:
        assert _count_not_transcribed_raises(path) == 0, f"expected 0 in {path}"

    assert _count_not_transcribed_raises(SRC / "ij1" / "startup.py") == 0
    assert functions.Functions.OPTIONS_ABSENT == ()
    assert functions.Functions.SETTINGS_ABSENT == ()
    assert len(functions.BUILT_IDS) == 211
    assert mc.CALL in functions.BUILT_IDS
    assert mc.EXT in functions.BUILT_IDS
    assert 2026 in functions.BUILT_IDS
    assert set(editor.NOT_TRANSCRIBED.keys()) == {"javascript"}

    html_src = (SRC / "ij1" / "html_dialog.py").read_text(encoding="utf-8")
    html_tree = ast.parse(html_src)
    for node in ast.walk(html_tree):
        if isinstance(node, ast.Import):
            assert all(not a.name.startswith("PySide6") for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith("PySide6")
    assert ".connect(" not in html_src
    assert "ij.gui.HTMLDialog" in (ast.get_docstring(html_tree) or "")[:400]

    ij_src = (SRC / "ij1" / "ij.py").read_text(encoding="utf-8")
    assert "SmoothWandTool" in ij_src


def test_html_dialog_headless_and_qt_viewer(app, monkeypatch):
    from pyfiji.ij1 import clipboard, html_dialog, outside
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui import html_dialog as ui_html_dialog

    hd = html_dialog.HTMLDialog("Help", None, False)
    assert hd.get_title() == "Help"
    assert hd.get_message() == ""
    assert hd.modal is False
    assert hd in WindowManager.get_all_non_image_windows()
    assert hd in html_dialog.OPENED

    hd.key_pressed(html_dialog.VK_C, selected_text="")
    assert clipboard.paste_text() == ""
    hd.hyperlink_update("#top")
    assert hd.scroll_reference == "top"
    monkeypatch.setattr(sys, "platform", "win32")
    hd.hyperlink_update("http://example.com/docs.html")
    assert len(outside.HANDOFFS) == 1
    assert "http://example.com/docs.html" in outside.HANDOFFS[0].argv

    hd.key_pressed(html_dialog.VK_ESCAPE)
    assert hd.escape_pressed() is True
    assert hd.disposed is True
    assert hd not in WindowManager.get_all_non_image_windows()

    # Three-arg (parent, title, msg) overload
    hd2 = html_dialog.HTMLDialog(object(), "ModalTitle", "<b>hi</b>")
    assert hd2.modal is True
    assert hd2.title == "ModalTitle"
    assert hd2.message == "<b>hi</b>"
    hd2.key_pressed(html_dialog.VK_C)
    assert clipboard.paste_text() == "<b>hi</b>"

    # Qt seam test without blocking modal exec
    opened_widgets = []
    monkeypatch.setattr(ui_html_dialog, "run_modal", lambda dlg: opened_widgets.append(dlg) or 1)
    ui_html_dialog.install()
    html_dialog.HTMLDialog("QtTest", "<h1>Hello</h1>")
    assert len(opened_widgets) == 1
    assert "Hello" in opened_widgets[0].browser.toPlainText()


def test_ij_show_message_get_tool_name_and_gd_help(app, monkeypatch):
    from pyfiji.ij1 import generic_dialog, html_dialog, text_window, toolbar
    from pyfiji.ij1.ij import IJ
    from pyfiji.ui import generic_dialog as ui_gd

    toolbar.set_tool(toolbar.OVAL)
    assert IJ.get_tool_name() == toolbar.get_tool_name() == "oval"

    # Enable _has_application() via text_window.show_listener
    monkeypatch.setattr(text_window, "show_listener", lambda *_a, **_kw: None)
    IJ.show_message("Notice", "<html><body>Hi</body></html>")
    assert len(html_dialog.OPENED) == 1
    assert html_dialog.OPENED[0].title == "Notice"

    IJ.show_message("Plain", "Done")
    assert ("Plain", "Done") in IJ.messages
    assert "Plain: Done" in IJ.logs

    # GenericDialog showHelp <html> branch via ui/generic_dialog.install + run_modal hook
    gd = generic_dialog.GenericDialog("Param")
    gd.add_numeric_field("Long Parameter Name:", 1234567890, 0)
    gd.add_help("<html><body>Doc</body></html>")
    ui_gd.install()

    def _click_help_and_close(dlg):
        dlg._help_clicked()
        return 0

    monkeypatch.setattr(ui_gd, "run_modal", _click_help_and_close)
    gd.show_dialog()
    assert html_dialog.OPENED[-1].title == "Param Help"
    assert html_dialog.OPENED[-1].modal is True


def test_channels_invert_all_luts_and_help(app, monkeypatch):
    from pyfiji.ij1 import channels, html_dialog, image_plus
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui import channels as ui_channels, html_dialog as ui_html_dialog

    imp = ImagePlus("Comp", np.full((1, 1, 2, 4, 4), 10, dtype=np.uint8), image_plus.GRAY8)
    imp.set_dimensions(2, 1, 1)
    # Use an inverted Lut so needs_lut_inversion triggers InvertAllLuts
    from pyfiji.ij1 import composite_image, lut

    ci = composite_image.wrap(imp, composite_image.COMPOSITE)
    ci.luts[0] = lut.inverting()
    ci.luts[1] = lut.inverting()
    ci.color_model = ci.luts[0]
    WindowManager.set_temp_current_image(ci)

    cmode = channels.choice_selected(channels.COMP)
    assert cmode == composite_image.COMPOSITE

    # ChannelsWindow Help button
    monkeypatch.setattr(ui_html_dialog, "run_modeless", lambda dlg: None)
    win = ui_channels.ChannelsWindow()
    win._help()
    assert html_dialog.OPENED[-1].title == channels.WINDOW_TITLE
    assert html_dialog.OPENED[-1].modal is False
    assert "Composite Display Modes" in html_dialog.OPENED[-1].message
    win.close()


def test_macro_installer_run_tools_and_show_text_action_tool():
    from pyfiji.ij1 import editor, toolbar
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.macro_installer import MacroInstaller

    src = (
        'macro "Action Tool - C037T0710A" {\n'
        '    IJ.log("action_ran");\n'
        '}\n'
        'var items = newArray("One", "Two");\n'
        'var m = newMenu("My Menu Tool", items);\n'
        'macro "My Menu Tool - C037T0710M" {\n'
        '    cmd = getArgument();\n'
        '    IJ.log("menu:" + cmd);\n'
        '}\n'
    )
    inst = MacroInstaller()
    inst.set_file_name("StartupMacros.ijm")
    assert inst.opening_startup_macros_in_editor is True
    inst.install(src)
    assert inst.get_program() is not None
    assert inst.run_macro_tool("Action Tool") is True
    assert "action_ran" in IJ.logs
    assert inst.run_menu_tool("My Menu Tool", "Two") is True
    assert "menu:Two" in IJ.logs
    assert inst.run_macro_tool("Missing") is False

    # showText("Test Action Tool ...") -> installs single tool without raising
    opened = []

    class _StubEditor:
        def set_size(self, w, h):
            pass

        def create(self, title, text):
            opened.append((title, text))

    old_listener = editor.show_listener
    editor.show_listener = lambda *_a: _StubEditor()
    # Pre-seed CUSTOM1 with "Test Action Tool" so add_macro_tool replaces slot CUSTOM1
    # cleanly without hitting toolbar.py's ADR 0011 setPrefs refusal on empty CUSTOM1.
    toolbar.names[toolbar.CUSTOM1] = "Test Action Tool"
    try:
        Interpreter().run('showText("macro \\"Test Action Tool - C037\\" { IJ.log(\\"x\\"); }");')
    finally:
        editor.show_listener = old_listener
    assert len(opened) == 1
    assert any(n and n.startswith("Test Action Tool") for n in toolbar.names if n)


def test_file_save_string_empty_path_uses_save_dialog(tmp_path, monkeypatch):
    import os

    from pyfiji.ij1 import save_dialog
    from pyfiji.ij1.interpreter import Interpreter

    target = tmp_path / "out.txt"
    monkeypatch.setattr(save_dialog, "show_listener", lambda _t, _d, _n: (str(tmp_path) + os.sep, "out.txt"))
    Interpreter().run('File.saveString("hello", "");')
    assert target.read_text(encoding="utf-8") == "hello"
    Interpreter().run('File.append("world", "");')
    assert target.read_text(encoding="utf-8") == "helloworld\n"


def test_functions_options_settings_exec_and_call(tmp_path, monkeypatch):
    from pyfiji.ij1 import functions, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import Interpreter

    # setOption for all 4 previously absent arms
    Interpreter().run(
        'setOption("DisablePopupMenu", true);'
        'setOption("OpenUsingPlugins", true);'
        'setOption("QueueMacros", true);'
        'setOption("Monospaced", true);'
    )
    assert functions.get_session_option("disablepopupmenu") is True
    assert functions.get_session_option("openusingplugins") is True
    assert functions.get_session_option("queuemacros") is True
    assert functions.get_session_option("monospaced") is True

    # saveSettings / restoreSettings for all 6 newly wired fields
    prefs.point_auto_measure = True
    functions._SESSION_SETTINGS["usePointerCursor"] = True
    functions._SESSION_SETTINGS["divideByZeroValue"] = 99.5
    functions._SESSION_SETTINGS["interpolateScaledImages"] = True
    functions._SESSION_SETTINGS["requireControlKey"] = True
    functions._SESSION_SETTINGS["subPixelResolution"] = True
    interp = Interpreter()
    interp.run("saveSettings();")
    prefs.point_auto_measure = False
    functions._SESSION_SETTINGS["usePointerCursor"] = False
    functions._SESSION_SETTINGS["divideByZeroValue"] = 0.0
    functions._SESSION_SETTINGS["interpolateScaledImages"] = False
    functions._SESSION_SETTINGS["requireControlKey"] = False
    functions._SESSION_SETTINGS["subPixelResolution"] = False
    interp.func.restore_settings()
    assert prefs.point_auto_measure is True
    assert functions._SESSION_SETTINGS["usePointerCursor"] is True
    assert functions._SESSION_SETTINGS["divideByZeroValue"] == 99.5
    assert functions._SESSION_SETTINGS["interpolateScaledImages"] is True
    assert functions._SESSION_SETTINGS["requireControlKey"] is True
    assert functions._SESSION_SETTINGS["subPixelResolution"] is True

    # exec() and call()
    py_exe = sys.executable.replace("\\", "\\\\")
    out = Interpreter().eval(f'exec("{py_exe}", "-c", "print(123)")')
    assert out.strip() == "123"

    tname = Interpreter().eval('call("ij.IJ.getToolName")')
    assert tname == "rectangle"

    Interpreter().run('call("ij.IJ.log", "via_call");')
    assert "via_call" in IJ.logs

    Interpreter().run('call("ij.Prefs.set", "b35.k", "val42");')
    got = Interpreter().eval('call("ij.Prefs.get", "b35.k", "fallback")')
    assert got == "val42"


def test_editor_clipboard_evaluate_line_autoinstall_print(app, monkeypatch):
    from PySide6.QtGui import QTextCursor

    from pyfiji.ij1 import clipboard, editor, image_plus, menus
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.editor import Editor

    ed = Editor()
    ed.create("demo.ijm", 'IJ.log("line1");\nIJ.log("line2");\n')
    cursor = ed.ta.textCursor()
    cursor.setPosition(3)
    ed.ta.setTextCursor(cursor)
    ed.evaluate_line()
    assert "line1" in IJ.logs
    assert "line2" not in IJ.logs

    # copy / cut / paste via ij1/clipboard.py
    c2 = ed.ta.textCursor()
    c2.setPosition(0)
    c2.setPosition(6, QTextCursor.MoveMode.KeepAnchor)
    ed.ta.setTextCursor(c2)
    assert ed.copy() is True
    assert clipboard.paste_text() == "IJ.log"
    ed.cut()
    assert ed.get_text().startswith('("line1");')
    ed.paste()
    assert ed.get_text().startswith('IJ.log("line1");')

    # copyToInfo
    imp = ImagePlus("InfoImg", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    WindowManager.set_temp_current_image(imp)
    ed.copy_to_info()
    assert "IJ.log" in imp.get_property("Info")

    # detab_line + print_string with mock painter
    assert editor.detab_line("a\tb") == "a    b"
    drawn = []

    class _FakeFM:
        def height(self):
            return 12

        def descent(self):
            return 2

    class _FakePainter:
        def setFont(self, _f):
            pass

        def fontMetrics(self):
            return _FakeFM()

        def drawText(self, x, y, s):
            drawn.append((x, y, s))

    class _FakeRect:
        def height(self):
            return 200

    class _FakeLayout:
        def paintRectPixels(self, _res):
            return _FakeRect()

    class _FakePrinter:
        def resolution(self):
            return 96

        def pageLayout(self):
            return _FakeLayout()

        def newPage(self):
            pass

    ed.print_string(_FakePrinter(), _FakePainter(), "alpha\tbeta")
    assert drawn and drawn[0][2] == "alpha    beta"

    # //@AutoInstall
    ed2 = Editor()
    ed2.create("AutoDemo.ijm", '//@AutoInstall\nmacro "Auto Cmd" {}\n')
    assert "Auto Cmd" in menus.macro_names()
    assert editor.get_current_macro_editor() is ed2

    # Debugger now runs synchronously via MacroDebugger (B37-2); ADR 0020 .js refusal preserved.
    ed.run_macro_text(debug=True)
    ed_js = Editor()
    ed_js.create("script.js", "IJ.log('x');")
    with pytest.raises(NotTranscribed):
        ed_js.run_macro_text()


def test_desktop_plumbing_startup_url_dnd_events_wm_text_scaler(tmp_path, monkeypatch):
    import os

    from pyfiji.ij1 import (
        drag_and_drop,
        editor,
        event_listener,
        html_dialog,
        image_plus,
        menus,
        outside,
        scaler,
        startup,
        text,
        toolbar,
        url_opener,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import ProxyFrame, WindowManager

    # Startup._save_startup_macro
    macros_dir = tmp_path / "macros"
    macros_dir.mkdir()
    monkeypatch.setattr(menus, "macros_path", lambda: str(macros_dir) + os.sep)
    st = startup.Startup()
    st._save_startup_macro('IJ.log("boot");')
    assert (macros_dir / startup.NAME).read_text(encoding="utf-8") == 'IJ.log("boot");'

    # EventListener TOOL_CHANGED
    toolbar.set_tool(toolbar.OVAL)
    el = event_listener.EventListener()
    el.event_occurred(event_listener.TOOL_CHANGED)
    assert any("oval" in line for line in IJ.logs)

    # WindowManager.get_frame + close_all_windows second pass
    dlg = html_dialog.HTMLDialog("NonModalHelp", "<p>x</p>", False)
    frame = WindowManager.get_frame("NonModalHelp")
    assert isinstance(frame, ProxyFrame)
    assert WindowManager.close_all_windows() is True
    assert dlg.disposed is True

    # Text.dialog_item_changed foreground color update
    class _FakeDialog:
        def __init__(self):
            self._c = iter(["SansSerif", "red", "none"])
            self._i = iter([0, 0])
            self._n = iter([18, 0])
            self._b = iter([True])

        def get_next_choice(self):
            return next(self._c)

        def get_next_choice_index(self):
            return next(self._i)

        def get_next_number(self):
            return next(self._n)

        def get_next_boolean(self):
            return next(self._b)

    txt = text.Text()
    txt.color_name = "black"
    assert txt.dialog_item_changed(_FakeDialog(), None) is True
    assert toolbar.get_foreground_color() == (255, 0, 0)
    assert txt.color_name == "red"

    # Scaler._show_dialog background color fill (8-bit and 24-bit)
    toolbar.set_background_color((255, 255, 255))
    imp8 = ImagePlus("g8", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    sc = scaler.Scaler()
    sc.imp = imp8
    from pyfiji.ij1 import macro

    macro.set_options("x=0.5 y=0.5 width=2 height=2 interpolation=None")
    # Drive bg branch directly by wrapping GenericDialog checkbox
    from pyfiji.ij1 import generic_dialog

    orig_get_bool = generic_dialog.GenericDialog.get_next_boolean
    try:
        calls = iter([True, False, False])
        generic_dialog.GenericDialog.get_next_boolean = lambda self: next(calls)
        assert sc._show_dialog(imp8.processor(), (0, 0, 4, 4)) is True
        assert sc.bg_value == 255.0
    finally:
        generic_dialog.GenericDialog.get_next_boolean = orig_get_bool

    # DragAndDrop: virtual text & directory
    monkeypatch.setattr(image_plus, "show_listener", lambda _imp: object())
    tfile = tmp_path / "matrix.txt"
    tfile.write_text("1 2\n3 4\n", encoding="utf-8")
    dnd = drag_and_drop.DragAndDrop()
    dnd.open_as_virtual_stack = True
    opened_txt = dnd.open_file(tfile)
    assert opened_txt is not None
    assert opened_txt.title == "matrix.txt"

    # URLOpener: BrowserLauncher + local file:// text/StartupMacros
    startup_file = tmp_path / "StartupMacros.txt"
    startup_file.write_text('macro "WebStartup" {}\n', encoding="utf-8")
    macro_file = tmp_path / "hello.ijm"
    macro_file.write_text('IJ.log("from_url");\n', encoding="utf-8")

    uo = url_opener.URLOpener()
    uo.run(startup_file.as_uri())
    assert "WebStartup" in menus.macro_names()

    opened_ed = []

    class _StubEd:
        def create(self, title, text_body):
            opened_ed.append((title, text_body))

    old_ed = editor.show_listener
    editor.show_listener = lambda *_a: _StubEd()
    try:
        macro.set_options(f"url=[{macro_file.as_uri()}]")
        uo.run("")
    finally:
        editor.show_listener = old_ed
    assert opened_ed and opened_ed[0][0] == "hello.ijm"

    monkeypatch.setattr(sys, "platform", "win32")
    macro.set_options("url=[http://example.com/guide/]")
    uo.run("")
    assert "http://example.com/guide" in outside.HANDOFFS[-1].argv
