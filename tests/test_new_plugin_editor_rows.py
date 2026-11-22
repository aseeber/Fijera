"""Tests for editor-backed `New` rows (`Text Window`, `Macro`, `Macro Tool`) and `Startup Macros...`.

Oracle:
- `build/ij1src/ImageJ-1.54p/ij/plugin/NewPlugin.java:25-101`
- `build/ij1src/ImageJ-1.54p/ij/plugin/Commands.java:149-169`
- `build/ij1src/ImageJ-1.54p/macros/Circle_Tool.txt`

No widget in this module is ever shown on screen (no `.show()` calls).
"""
from __future__ import annotations

import pathlib

import pytest

from pyfiji.ij1 import commands, editor, executer, ij, macro, new_plugin, program
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor

CIRCLE_TOOL_PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "build" / "ij1src" / "ImageJ-1.54p" / "macros" / "Circle_Tool.txt"
)


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate `editor.show_listener`, `WindowManager`, statics, `IJ` logs/errors, and registry."""
    saved_listener = editor.show_listener
    WindowManager.reset()
    editor.reset()
    new_plugin.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    executer.register_menu_rows()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        editor.show_listener = saved_listener
        WindowManager.reset()
        editor.reset()
        new_plugin.reset()
        macro.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.last_error_message = None
        program.reset_system_table()


@pytest.fixture
def editors(app):
    """Install a headless-safe recording listener on `editor.show_listener` (never calls `.show()`)."""
    state = {"windows": [], "calls": []}

    def on_editor(rows, columns, font_size, options):
        state["calls"].append((rows, columns, font_size, options))
        win = Editor(rows, columns, font_size, options)
        state["windows"].append(win)
        return win

    editor.show_listener = on_editor
    try:
        yield state
    finally:
        for win in state["windows"]:
            win.close()
        editor.show_listener = None
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. Registration checks
# ---------------------------------------------------------------------------

def test_four_editor_rows_are_registered_and_out_of_gaps():
    """All four rows move from `MENU_GAPS` into `MENU_ROWS` and `BUILT_LABELS`."""
    assert new_plugin.MENU_GAPS == {}
    assert commands.MENU_GAPS == {}
    for label, arg in (
        ("Text Window", "text"),
        ("Macro", "macro"),
        ("Macro Tool", "macro-tool"),
    ):
        assert new_plugin.MENU_ROWS[label] == arg
        assert label in new_plugin.BUILT_LABELS
        assert label not in executer.MECHANISM_GAPS
        assert executer.COMMANDS[label] == (new_plugin.NewPlugin, arg)

    assert commands.MENU_ROWS["Startup Macros..."] == "startup"
    assert "Startup Macros..." in commands.BUILT_LABELS
    assert "Startup Macros..." not in executer.MECHANISM_GAPS
    assert executer.COMMANDS["Startup Macros..."] == (commands.Commands, "startup")


# ---------------------------------------------------------------------------
# 2. NewPlugin editor-backed rows (`NewPlugin.java:25-101`)
# ---------------------------------------------------------------------------

def test_new_text_window_opens_untitled_txt_with_menu_bar_only(editors):
    """`File ▸ New ▸ Text Window` (`arg='text'`, `:27-32,81-100`) -> `Untitled.txt`, `MENU_BAR` only."""
    executer.run("Text Window")

    assert editors["calls"] == [(24, 80, 0, editor.MENU_BAR)]
    assert len(editors["windows"]) == 1
    ed = editors["windows"][0]
    assert ed.get_title() == "Untitled.txt"
    assert "Untitled.txt" in WindowManager.get_non_image_titles()
    assert ed.options == editor.MENU_BAR
    assert ed.run_bar is False
    assert ed.install_button is False
    assert ed.run_button is None
    assert ed.language is None
    assert ed.get_text() == ""
    assert ed.menus == ["File", "Edit", "Font", "Examples", "Macros", "Debug"]


def test_new_text_window_with_alt_key_opens_untitled_ijm(editors, monkeypatch):
    """`NewPlugin.java:29-30` — Alt held picks `Untitled.ijm` with Run bar and Install button."""
    monkeypatch.setattr(type(IJ), "alt_key_down", lambda self: True)

    executer.run("Text Window")

    expected_opts = editor.MENU_BAR | editor.RUN_BAR | editor.INSTALL_BUTTON
    assert editors["calls"] == [(24, 80, 0, expected_opts)]
    ed = editors["windows"][0]
    assert ed.get_title() == "Untitled.ijm"
    assert ed.run_bar is True
    assert ed.install_button is True
    assert ed.language == "Macro"


def test_new_macro_opens_macro_ijm_with_run_bar_and_install_button(editors):
    """`Plugins ▸ New ▸ Macro` (`arg='macro'`, `:33-35,81-100`) -> `Macro.ijm`."""
    executer.run("Macro")

    expected_opts = editor.MENU_BAR | editor.RUN_BAR | editor.INSTALL_BUTTON
    assert editors["calls"] == [(24, 80, 0, expected_opts)]
    assert len(editors["windows"]) == 1
    ed = editors["windows"][0]
    assert ed.get_title() == "Macro.ijm"
    assert "Macro.ijm" in WindowManager.get_non_image_titles()
    assert ed.options == expected_opts
    assert ed.run_bar is True
    assert ed.install_button is True
    assert ed.run_button is not None
    assert ed.language == "Macro"
    assert ed.get_text() == ""
    assert ed.menus == ["File", "Edit", "Font", "Examples", "Macros", "Debug"]

    # Smoke-check editing and running a macro in the newly opened Editor.
    ed.ta.setPlainText('print("hello_new_macro");\n')
    ed.run_button.click()
    assert IJ.logs == ["hello_new_macro"]


def test_new_macro_tool_opens_circle_tool_template(editors):
    """`Plugins ▸ New ▸ Macro Tool` (`arg='macro-tool'`, `:36-38,81-100`) -> `Circle_Tool.txt`."""
    expected_text = CIRCLE_TOOL_PATH.read_text(encoding="utf-8")

    executer.run("Macro Tool")

    assert editors["calls"] == [(24, 80, 0, editor.MENU_BAR)]
    assert len(editors["windows"]) == 1
    ed = editors["windows"][0]
    assert ed.get_title() == "Circle_Tool.txt"
    assert "Circle_Tool.txt" in WindowManager.get_non_image_titles()
    assert ed.options == editor.MENU_BAR
    assert ed.run_bar is False
    assert ed.install_button is False
    assert ed.get_text() == expected_text
    assert 'macro "Circle Tool - C00cO11cc"' in ed.get_text()
    assert ed.menus == ["File", "Edit", "Font", "Examples", "Macros", "Debug"]


def test_new_plugin_get_editor_returns_created_editor(editors):
    """`NewPlugin.getEditor()` (`NewPlugin.java:187-189`) returns the opened `Editor`."""
    plugin = new_plugin.NewPlugin()
    plugin.run("macro")
    assert plugin.get_editor() is editors["windows"][0]


# ---------------------------------------------------------------------------
# 3. Commands.openStartupMacros (`Commands.java:149-169`)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "filename,expected_options,expected_run_bar,expected_install,expected_lang",
    [
        ("StartupMacros.txt", editor.MENU_BAR, False, False, None),
        (
            "StartupMacros.ijm",
            editor.MENU_BAR | editor.RUN_BAR | editor.INSTALL_BUTTON,
            True,
            True,
            "Macro",
        ),
        (
            "StartupMacros.fiji.ijm",
            editor.MENU_BAR | editor.RUN_BAR | editor.INSTALL_BUTTON,
            True,
            True,
            "Macro",
        ),
    ],
)
def test_startup_macros_opens_existing_file_in_editor(
    tmp_path,
    editors,
    monkeypatch,
    filename,
    expected_options,
    expected_run_bar,
    expected_install,
    expected_lang,
):
    """`Plugins ▸ Macros ▸ Startup Macros...` opens the first existing StartupMacros file."""
    macros_dir = tmp_path / "macros"
    macros_dir.mkdir()
    content = f'// {filename}\nmacro "AutoRun" {{}}\n'
    target = macros_dir / filename
    target.write_text(content, encoding="utf-8")
    monkeypatch.setattr(ij, "get_directory", lambda title: str(macros_dir) + "\\")

    executer.run("Startup Macros...")

    assert editors["calls"] == [(24, 80, 0, expected_options)]
    assert len(editors["windows"]) == 1
    ed = editors["windows"][0]
    assert ed.get_title() == filename
    assert filename in WindowManager.get_non_image_titles()
    assert ed.run_bar is expected_run_bar
    assert ed.install_button is expected_install
    assert ed.language == expected_lang
    assert ed.get_text() == content
    assert ed.path == str(target)
    assert IJ.last_error_message is None


def test_startup_macros_probes_in_ij1_order(tmp_path, editors, monkeypatch):
    """`Commands.java:154-163` probes `.txt`, then `.ijm`, then `.fiji.ijm`."""
    macros_dir = tmp_path / "macros"
    macros_dir.mkdir()
    (macros_dir / "StartupMacros.fiji.ijm").write_text("// fiji\n", encoding="utf-8")
    (macros_dir / "StartupMacros.ijm").write_text("// ijm\n", encoding="utf-8")
    monkeypatch.setattr(ij, "get_directory", lambda title: str(macros_dir) + "\\")

    executer.run("Startup Macros...")
    assert editors["windows"][-1].get_title() == "StartupMacros.ijm"

    (macros_dir / "StartupMacros.txt").write_text("// txt\n", encoding="utf-8")
    executer.run("Startup Macros...")
    assert editors["windows"][-1].get_title() == "StartupMacros.txt"


def test_startup_macros_reports_ij1_error_when_absent(tmp_path, editors, monkeypatch):
    """`Commands.java:164-165` — when absent, calls `IJ.error` without opening an editor."""
    macros_dir = tmp_path / "empty_macros"
    macros_dir.mkdir()
    monkeypatch.setattr(ij, "get_directory", lambda title: str(macros_dir) + "\\")

    executer.run("Startup Macros...")

    assert editors["windows"] == []
    assert IJ.last_error_message == '"StartupMacros.txt" not found in ImageJ/macros/'
    assert any('"StartupMacros.txt" not found in ImageJ/macros/' in line for line in IJ.logs)


def test_startup_macros_reports_ij1_error_when_macros_dir_is_none(editors, monkeypatch):
    """When `ij.get_directory('macros')` returns `None`, `open_startup_macros` reports ij1's error."""
    monkeypatch.setattr(ij, "get_directory", lambda title: None)

    executer.run("Startup Macros...")

    assert editors["windows"] == []
    assert IJ.last_error_message == '"StartupMacros.txt" not found in ImageJ/macros/'
