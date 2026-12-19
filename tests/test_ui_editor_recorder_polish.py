"""Modal-free UI polish tests for `Editor` and `RecorderWindow` (Wave 113-3).

Pure offline, never calls `.show()` or `.exec()`, and safe under both
`QT_QPA_PLATFORM=offscreen` and native `QApplication` with `-W error::RuntimeWarning`.
"""
from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton

from pyfiji.ij1 import editor, executer, macro, menus, program, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor
from pyfiji.ui.recorder import RecorderWindow


@pytest.fixture(scope="module")
def app():
    """Return the active `QApplication`, supporting `--noconftest` runs."""
    inst = QApplication.instance()
    return inst if inst is not None else QApplication([])


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate `WindowManager`, `editor`, `recorder`, `menus`, and `IJ` state."""
    saved_editor_listener = editor.show_listener
    saved_recorder_listener = recorder.show_listener
    saved_file_path = Macro_Runner.file_path
    saved_macro_names = list(menus.macro_names())

    WindowManager.reset()
    editor.reset()
    recorder.reset_statics()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    Interpreter.instance = None
    executer.register_menu_rows()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        editor.show_listener = saved_editor_listener
        recorder.show_listener = saved_recorder_listener
        Macro_Runner.file_path = saved_file_path
        menus.macro_names()[:] = saved_macro_names
        WindowManager.reset()
        editor.reset()
        recorder.reset_statics()
        macro.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.last_error_message = None
        Interpreter.instance = None
        program.reset_system_table()


def _shortcuts_by_key(widget) -> dict[str, QShortcut]:
    return {
        sc.key().toString(QKeySequence.SequenceFormat.PortableText): sc
        for sc in widget.findChildren(QShortcut)
    }


def test_editor_run_bar_controls_and_install_button(app):
    """`Editor` with `Macro.ijm` exposes Install, 4-language selector, and caret label."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        assert ed.run_bar is True
        assert ed.install_button is True
        assert isinstance(ed.run_button, QPushButton)
        assert isinstance(ed.install_btn, QPushButton)
        assert ed.install_btn.text() == "Install"
        assert isinstance(ed.language_choice, QComboBox)
        items = [ed.language_choice.itemText(i) for i in range(ed.language_choice.count())]
        assert items == ["Macro", "Python", "JavaScript", "BeanShell"]
        assert isinstance(ed.cursor_label, QLabel)
        assert ed.cursor_label.text() == "Ln 1, Col 1"
        assert ed.language is None

        ed.create("Macro.ijm", 'macro "Polish Test Macro" {\n    print("installed_ok");\n}\n')
        assert ed.changes is False
        assert ed.language == "Macro"
        assert ed.language_choice.currentText() == "Macro"

        ed.macros_menu = menus.Menu("Macros")
        ed.install_btn.click()
        assert "Polish Test Macro" in menus.macro_names()
        assert editor.get_current_macro_editor() is ed
        assert any(item.label == "Polish Test Macro" for item in ed.macros_menu.items)
    finally:
        ed.close()


def test_editor_menu_bar_only_and_language_sync_rules(app):
    """MENU_BAR-only leaves run-bar widgets `None`; `language` stays `None` when `language_for` is `None`."""
    plain = Editor()
    no_ext_run = Editor(options=editor.MENU_BAR | editor.RUN_BAR)
    py_ed = Editor(options=editor.get_options("Script.py"))
    try:
        assert plain.run_bar is False
        assert plain.install_button is False
        assert plain.run_button is None
        assert plain.install_btn is None
        assert plain.language_choice is None
        assert plain.cursor_label is None
        assert plain.language is None

        plain.create("Untitled", "hello\n")
        assert plain.language is None
        assert plain.changes is False

        no_ext_run.create("Untitled", "x = 1;\n")
        assert no_ext_run.language is None
        assert no_ext_run.changes is False

        assert py_ed.run_bar is True
        assert py_ed.install_button is False
        assert py_ed.install_btn is None
        assert py_ed.language is None
        py_ed.create("Script.py", "x = 1\n")
        assert py_ed.language == "Python"
        assert py_ed.language_choice.currentText() == "Python"

        py_ed.language_choice.textActivated.emit("JavaScript")
        assert py_ed.language == "JavaScript"
        py_ed.language_choice.setCurrentText("Macro")
        assert py_ed.language == "Macro"
    finally:
        plain.close()
        no_ext_run.close()
        py_ed.close()


def test_editor_open_leaves_changes_false_and_syncs_language(tmp_path, app):
    """`Editor.open` leaves `changes is False` and syncs `language_choice`."""
    target = tmp_path / "open_demo.py"
    target.write_text("x = 2\n", encoding="utf-8")
    ed = Editor(options=editor.get_options("open_demo.py"))
    try:
        ed.open(str(tmp_path) + os.sep, "open_demo.py")
        assert ed.changes is False
        assert ed.language == "Python"
        assert ed.language_choice.currentText() == "Python"
    finally:
        ed.close()


def test_editor_macro_error_reports_ij_error_and_selects_failing_line(app):
    """Invalid macro clicked via `run_button` logs Macro Error, highlights line 2, and aborts cleanly."""
    import numpy as np

    imp = ImagePlus.from_array("lock_check.tif", np.zeros((2, 2), dtype=np.uint8))
    imp.lock()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        ed.create("Macro.ijm", "x = 1;\ny = ;\n")
        assert ed.get_current_line() == 1

        ed.run_button.click()

        assert any("Macro Error" in entry and "line 2" in entry for entry in IJ.logs)
        assert IJ.last_error_message is not None and "line 2" in IJ.last_error_message
        assert ed.get_current_line() == 2
        assert ed.ta.textCursor().selectedText() == "y = ;"
        assert not imp.locked

        # Calling run_macro_text directly returns "[aborted]" on MacroError and on exit() cancel.
        IJ.logs.clear()
        IJ.last_error_message = None
        ed.ta.moveCursor(QTextCursor.MoveOperation.Start)
        assert ed.run_macro_text() == "[aborted]"
        assert any("Macro Error" in entry and "line 2" in entry for entry in IJ.logs)

        IJ.logs.clear()
        IJ.last_error_message = None
        ed.ta.setPlainText("exit();\n")
        assert ed.run_macro_text() == "[aborted]"
        assert IJ.logs == []
        assert IJ.last_error_message is None
    finally:
        ed.close()


def test_editor_macro_error_in_debug_mode_reports_and_selects_line(app):
    """`run_macro_text(debug=True)` catches `MacroError`, reports it, and highlights failing line."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        ed.create("Macro.ijm", "x = 1;\ny = ;\n")
        assert ed.run_macro_text(debug=True) == "[aborted]"
        assert any("Macro Error" in entry and "line 2" in entry for entry in IJ.logs)
        assert ed.get_current_line() == 2
    finally:
        ed.close()


def test_editor_caret_movement_updates_cursor_label(app):
    """Moving the caret updates `ed.cursor_label` (`Ln N, Col M`)."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        ed.create("Macro.ijm", "alpha\nbeta_line\n")
        assert ed.cursor_label.text() == "Ln 1, Col 1"

        cursor = ed.ta.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Down)
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor, 3)
        ed.ta.setTextCursor(cursor)

        assert ed.cursor_label.text() == "Ln 2, Col 4"
    finally:
        ed.close()


def test_editor_shortcuts_bound_and_functional(tmp_path, app):
    """`Ctrl+R`, `Ctrl+Y`, `Ctrl+I`, `Ctrl+S` are bound with `WidgetWithChildrenShortcut`."""
    save_target = tmp_path / "saved_by_shortcut.ijm"
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        shortcuts = _shortcuts_by_key(ed)
        for key in ("Ctrl+R", "Ctrl+Y", "Ctrl+I", "Ctrl+S"):
            assert key in shortcuts
            assert shortcuts[key].context() == Qt.ShortcutContext.WidgetWithChildrenShortcut

        ed.create("Macro.ijm", 'print("via_ctrl_r");\n')
        shortcuts["Ctrl+R"].activated.emit()
        assert IJ.logs == ["via_ctrl_r"]

        IJ.logs.clear()
        ed.ta.setPlainText('print("line_one");\nprint("line_two");\n')
        cursor = ed.ta.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        cursor.movePosition(QTextCursor.MoveOperation.Down)
        ed.ta.setTextCursor(cursor)
        shortcuts["Ctrl+Y"].activated.emit()
        assert IJ.logs == ["line_two"]

        ed.ta.setPlainText('macro "Shortcut Macro" {}\n')
        ed.macros_menu = menus.Menu("Macros")
        shortcuts["Ctrl+I"].activated.emit()
        assert "Shortcut Macro" in menus.macro_names()

        ed.path = str(save_target)
        ed.ta.setPlainText('print("persisted");\n')
        shortcuts["Ctrl+S"].activated.emit()
        assert "persisted" in save_target.read_text(encoding="utf-8")
    finally:
        ed.close()


def test_recorder_window_macro_error_and_ctrl_r_shortcut(app):
    """`RecorderWindow._run_code` catches `MacroError` via `IJ.error` and binds `Ctrl+R`."""
    rw = RecorderWindow()
    try:
        shortcuts = _shortcuts_by_key(rw)
        assert "Ctrl+R" in shortcuts
        assert shortcuts["Ctrl+R"].context() == Qt.ShortcutContext.WidgetWithChildrenShortcut

        rw.append("x = 1;\ny = ;\n")
        rw.text_area.selectAll()
        rw._run_code()
        assert any("Macro Error" in entry and "line 2" in entry for entry in IJ.logs)
        assert IJ.last_error_message is not None and "line 2" in IJ.last_error_message

        # MacroCanceled (exit) also returns cleanly without error log.
        IJ.logs.clear()
        IJ.last_error_message = None
        rw.text_area.setPlainText('exit();\n')
        rw.text_area.selectAll()
        rw._run_code()
        assert IJ.logs == []

        # Ctrl+R shortcut triggers _run_code cleanly.
        rw.text_area.setPlainText('print("recorder_ctrl_r");\n')
        cursor = rw.text_area.textCursor()
        cursor.setPosition(1)
        rw.text_area.setTextCursor(cursor)
        shortcuts["Ctrl+R"].activated.emit()
        assert IJ.logs == ["recorder_ctrl_r"]
    finally:
        rw.close()


def test_recorder_window_java_mode_create_opens_single_editor(app):
    """`RecorderWindow._create_macro` in Java mode opens one `Editor` with plugin source."""
    opened = []

    def _open_editor(rows=24, columns=80, font_size=0, options=0):
        ed = Editor(rows, columns, font_size, options)
        opened.append(ed)
        return ed

    editor.show_listener = _open_editor
    rw = RecorderWindow()
    try:
        rw.mode.setCurrentText(recorder.MODES[recorder.JAVA])
        rw.text_area.setPlainText('print("hello");\n')
        rw._create_macro()
        assert len(opened) == 1
        ed = opened[0]
        assert ed.get_title() == "My_Plugin.java"
        text = ed.get_text()
        assert "public class My_Plugin implements PlugIn {" in text
        assert '        IJ.log("hello");\n' in text
    finally:
        for ed in opened:
            ed.close()
        rw.close()
