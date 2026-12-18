"""Tests for `Editor` Run button, `run_macro_text`, `evaluate_macro`, and `evaluate_script`.

Oracle: `build/ij1src/ImageJ-1.54p/ij/plugin/frame/Editor.java:137-165, 483-556, 592-624, 843-900`.
No widget in this module is ever shown on screen (no `.show()` calls).
"""
from __future__ import annotations

import os

import numpy as np
import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QPushButton

from pyfiji.ij1 import editor, executer, opener, program
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate `WindowManager`, `editor`, `Macro_Runner`, `IJ.logs`, and system table."""
    saved_listener = editor.show_listener
    saved_file_path = Macro_Runner.file_path
    WindowManager.reset()
    editor.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    executer.register_menu_rows()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        editor.show_listener = saved_listener
        Macro_Runner.file_path = saved_file_path
        WindowManager.reset()
        editor.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        program.reset_system_table()


def test_run_button_presence_follows_run_bar_option(app):
    """`Editor.java:137-160` — `run_button` exists iff `RUN_BAR` is set."""
    plain = Editor()
    ijm = Editor(options=editor.get_options("sample.ijm"))
    py = Editor(options=editor.get_options("sample.py"))
    try:
        assert plain.run_bar is False
        assert plain.run_button is None

        assert ijm.run_bar is True
        assert isinstance(ijm.run_button, QPushButton)
        assert ijm.run_button.text() == "Run"

        assert py.run_bar is True
        assert isinstance(py.run_button, QPushButton)
        assert py.run_button.text() == "Run"
    finally:
        plain.close()
        ijm.close()
        py.close()


def test_open_edit_and_run_ijm_via_run_button(tmp_path, app):
    """Open `.ijm`, edit via `setPlainText` and `insert_text`, click Run, verify log & pixels."""
    imp = ImagePlus.from_array("test.tif", np.full((4, 4), 10, dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    macro_file = tmp_path / "demo.ijm"
    macro_file.write_text('print("original");\n', encoding="utf-8")

    ed = Editor(options=editor.get_options("demo.ijm"))
    try:
        ed.open(str(tmp_path) + os.sep, "demo.ijm")
        assert ed.get_title() == "demo.ijm"
        assert ed.language == "Macro"
        assert ed.run_button is not None

        ed.ta.setPlainText('run("Invert");\n')
        ed.ta.moveCursor(QTextCursor.End)
        ed.insert_text('print("edited_ijm");')
        assert 'print("edited_ijm");' in ed.get_text()

        ed.run_button.click()

        assert IJ.logs == ["edited_ijm"]
        assert np.all(imp.plane() == 245)
        assert Macro_Runner.file_path == str(tmp_path) + os.sep + "demo.ijm"
    finally:
        ed.close()


def test_open_edit_and_run_python_via_run_button(tmp_path, app):
    """Open `.py`, edit to use `from ij import IJ`, click Run, verify log & image modification."""
    imp = ImagePlus.from_array("py_img.tif", np.full((4, 4), 25, dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    py_file = tmp_path / "demo.py"
    py_file.write_text('from ij import IJ\nIJ.log("before")\n', encoding="utf-8")

    ed = Editor(options=editor.get_options("demo.py"))
    try:
        ed.open(str(tmp_path) + os.sep, "demo.py")
        assert ed.get_title() == "demo.py"
        assert ed.language == "Python"
        assert ed.run_button is not None

        ed.ta.setPlainText(
            'from ij import IJ\n'
            'IJ.log("edited_py")\n'
            'IJ.run("Invert")\n'
        )
        ed.run_button.click()

        assert IJ.logs == ["edited_py"]
        assert np.all(imp.plane() == 230)
        assert Macro_Runner.file_path == str(tmp_path) + os.sep + "demo.py"
    finally:
        ed.close()


def test_selection_only_execution_for_macro_and_python(app):
    """Selecting a subset of lines in `ed.ta` executes only the selected lines (`:492-498`, `:604-610`)."""
    ed_ijm = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    ed_py = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        macro_src = 'print("line1");\nprint("line2");\nprint("line3");\n'
        ed_ijm.create("sel.ijm", macro_src)
        start = macro_src.index('print("line2")')
        end = len(macro_src)
        cursor = ed_ijm.ta.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        ed_ijm.ta.setTextCursor(cursor)

        ed_ijm.run_button.click()
        assert IJ.logs == ["line2", "line3"]

        IJ.logs.clear()
        py_src = (
            'from ij import IJ\n'
            'IJ.log("py_selected")\n'
            'IJ.log("py_unselected")\n'
        )
        ed_py.create("sel.py", py_src)
        py_end = py_src.index('IJ.log("py_unselected")')
        cursor = ed_py.ta.textCursor()
        cursor.setPosition(0)
        cursor.setPosition(py_end, QTextCursor.KeepAnchor)
        ed_py.ta.setTextCursor(cursor)

        ed_py.run_button.click()
        assert IJ.logs == ["py_selected"]
    finally:
        ed_ijm.close()
        ed_py.close()


def test_evaluate_macro_on_py_title_renames_to_ijm_and_runs_as_macro(app):
    """`Editor.java:551-556` — `.py` title is renamed to `.ijm` and executed as macro."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create("script.py", 'print("from_macro");\n')
        assert ed.get_title() == "script.py"
        assert ed.language == "Python"

        ed.evaluate_macro()

        assert ed.get_title() == "script.ijm"
        assert ed.language == "Macro"
        assert IJ.logs == ["from_macro"]
    finally:
        ed.close()


def test_evaluate_script_py_renames_title_and_returns_result(app):
    """`Editor.java:602-603` — `evaluate_script('.py')` ensures `.py` suffix and runs Python."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create("calc.ijm", "result = 40 + 2\n")
        ret = ed.evaluate_script(".py")
        assert ed.get_title() == "calc.py"
        assert ed.language == "Python"
        assert ret == "42"
        assert Macro_Runner.file_path == "calc.py"
    finally:
        ed.close()


def test_refusals_for_js_bsh_java_and_debug(app):
    """`.js`, `.bsh`, and `.java` raise `NotTranscribed`; `run_macro_text(debug=True)` runs via `MacroDebugger`."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create("script.ijm", 'print("x");\n')

        with pytest.raises(NotTranscribed) as exc_js:
            ed.evaluate_script(".js")
        assert "JavaScriptEvaluator" in str(exc_js.value)

        with pytest.raises(NotTranscribed):
            ed.evaluate_script(".bsh")

        ed.run_macro_text(debug=True)

        ed.create("My_Plugin.java", "public class My_Plugin {}\n")
        with pytest.raises(NotTranscribed):
            ed.run_script()

        ed.create("demo.js", "print(1);\n")
        with pytest.raises(NotTranscribed):
            ed.run_script()

        ed.create("demo.bsh", "print(1);\n")
        with pytest.raises(NotTranscribed):
            ed.run_script()
    finally:
        ed.close()


def test_empty_buffer_returns_none_without_error(app):
    """Empty `.ijm` and `.py` buffers return `None` without side effects."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create("empty.ijm", "")
        assert ed.evaluate_macro() is None
        assert IJ.logs == []

        ed.create("empty.py", "")
        assert ed.evaluate_script(".py") is None
        assert IJ.logs == []
    finally:
        ed.close()


def test_curly_quotes_normalized_when_running_macro(app):
    """`Editor.java:500-513` — curly quotes are normalized to ASCII double quotes on first run."""
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create("curly.ijm", 'print(\u201chello\u201d);\n')
        assert ed.check_for_curly_quotes is True

        ed.run_macro_text()

        assert IJ.logs == ["hello"]
        assert ed.get_text() == 'print("hello");\n'
        assert ed.check_for_curly_quotes is False
    finally:
        ed.close()


def test_opener_to_editor_edit_and_run_end_to_end(tmp_path, app):
    """L3 flow: `opener.open()` opens `.py` and `.ijm` in `Editor`, edits, and clicks Run."""
    opened = []

    def headless_listener(rows, columns, font_size, options):
        win = Editor(rows, columns, font_size, options)
        opened.append(win)
        return win

    editor.show_listener = headless_listener
    py_file = tmp_path / "l3_test.py"
    py_file.write_text('from ij import IJ\nIJ.log("initial_py")\n', encoding="utf-8")
    ijm_file = tmp_path / "l3_test.ijm"
    ijm_file.write_text('print("initial_ijm");\n', encoding="utf-8")

    try:
        opener.open(str(py_file))
        opener.open(str(ijm_file))
        assert len(opened) == 2

        py_ed, ijm_ed = opened
        py_ed.ta.setPlainText('from ij import IJ\nIJ.log("l3_py_ok")\n')
        py_ed.run_button.click()

        ijm_ed.ta.setPlainText('print("l3_ijm_ok");\n')
        ijm_ed.run_button.click()

        assert IJ.logs == ["l3_py_ok", "l3_ijm_ok"]
    finally:
        for win in opened:
            win.close()


def test_evaluate_script_py_does_not_double_log_with_stderr_listener(app, capsys):
    """Regression: active `sys.stderr`-printing `IJ.log_listener` must not feed `stderr_buf`."""
    import sys

    def stderr_listener(msg):
        print(f"[gui-log] {msg}", file=sys.stderr)

    saved_log_listener = IJ.log_listener
    IJ.log_listener = stderr_listener
    ed = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    try:
        ed.create(
            "nologdup.py",
            "import sys\n"
            "from ij import IJ\n"
            'IJ.log("once")\n'
            'print("stdout_line")\n'
            'print("stderr_line", file=sys.stderr)\n',
        )
        ed.evaluate_script(".py")
        assert IJ.logs == ["once", "stdout_line", "stderr_line"]
        assert IJ.log_listener is stderr_listener
        captured = capsys.readouterr()
        assert "[gui-log] once" in captured.err
        assert "[gui-log] [gui-log]" not in captured.err
    finally:
        ed.close()
        IJ.log_listener = saved_log_listener
