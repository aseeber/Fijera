"""Modal-free UX tests for `Editor` highlighting, gutter, Find/Replace, and theme (w122-1).

Pure offline, never calls `.show()` or `.exec()`, and safe under both
`QT_QPA_PLATFORM=offscreen` and native Windows QPA with `-W error::RuntimeWarning`.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QKeySequence,
    QPixmap,
    QShortcut,
    QTextCursor,
)
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import editor, macro, menus, program
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.editor import Editor, _editor_colors


@pytest.fixture(scope="module")
def app():
    """Return the active `QApplication`, supporting `--noconftest` runs."""
    inst = QApplication.instance()
    return inst if inst is not None else QApplication([])


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate `WindowManager`, `editor`, `theme`, `menus`, and `IJ` state."""
    saved_mode = theme.current_mode()
    saved_macro_names = list(menus.macro_names())
    WindowManager.reset()
    editor.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    Interpreter.instance = None
    theme.apply_theme("light", app=app, persist=False)
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        theme.apply_theme(saved_mode, app=app, persist=False)
        menus.macro_names()[:] = saved_macro_names
        WindowManager.reset()
        editor.reset()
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


def _block_formats(doc, block_number: int) -> list[tuple[int, int, QColor, bool, bool]]:
    block = doc.findBlockByNumber(block_number)
    out = []
    for rng in block.layout().formats():
        fmt = rng.format
        out.append((
            rng.start,
            rng.length,
            fmt.foreground().color(),
            fmt.fontWeight() > 400,
            fmt.fontItalic(),
        ))
    return out


def _color_at(doc, block_number: int, col: int) -> QColor:
    for start, length, color, _bold, _italic in _block_formats(doc, block_number):
        if start <= col < start + length:
            return color
    return QColor()


def test_editor_syntax_colors_clear_wcag_aa_in_light_and_dark():
    """Every syntax and gutter text color clears WCAG AA (>= 4.5:1) in both themes."""
    for spec in (theme.LIGHT_THEME, theme.DARK_THEME):
        colors = _editor_colors(spec)
        for token in ("text", "keyword", "builtin", "string", "comment", "number"):
            ratio = theme.contrast_ratio(colors[token], colors["base"])
            assert ratio >= theme.TEXT_CONTRAST, (spec.name, token, ratio)
        for gutter_token in ("gutter_fg", "gutter_active_fg"):
            ratio = theme.contrast_ratio(colors[gutter_token], colors["gutter_bg"])
            assert ratio >= theme.TEXT_CONTRAST, (spec.name, gutter_token, ratio)


def test_ijm_highlighter_tokens_and_multiline_comment(app):
    """`.ijm` highlighting styles keywords, builtins, strings, numbers, `//`, and `/* */`."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        src = (
            'function demo(x) {\n'
            '    print("a // b /* c"); // line note\n'
            '    val = 3.14e2; /* open\n'
            '    still comment */\n'
            '    return 0xFF;\n'
            '}\n'
        )
        ed.create("Macro.ijm", src)
        assert ed._highlighter._mode == "ijm"
        colors = _editor_colors(theme.LIGHT_THEME)
        doc = ed.ta.document()

        assert _color_at(doc, 0, 0).getRgb()[:3] == colors["keyword"]       # function
        assert _color_at(doc, 1, 4).getRgb()[:3] == colors["builtin"]       # print
        assert _color_at(doc, 1, 10).getRgb()[:3] == colors["string"]       # "a // b /* c"
        assert _color_at(doc, 1, 14).getRgb()[:3] == colors["string"]       # // inside string
        assert _color_at(doc, 1, 26).getRgb()[:3] == colors["comment"]      # // line note
        assert _color_at(doc, 2, 10).getRgb()[:3] == colors["number"]       # 3.14e2
        assert _color_at(doc, 2, 18).getRgb()[:3] == colors["comment"]      # /* open
        assert _color_at(doc, 3, 4).getRgb()[:3] == colors["comment"]       # still comment */
        assert _color_at(doc, 4, 4).getRgb()[:3] == colors["keyword"]       # return
        assert _color_at(doc, 4, 11).getRgb()[:3] == colors["number"]       # 0xFF
    finally:
        ed.close()


def test_py_highlighter_tokens_and_triple_quoted_strings(app):
    """`.py` highlighting styles keywords, builtins, `#`, numbers, prefixes, and triple quotes."""
    ed = Editor(options=editor.get_options("Script.py"))
    try:
        src = (
            'def greet(n):  # comment\n'
            '    msg = f"hi {n}"\n'
            '    doc = """line1\n'
            '    line2"""\n'
            '    print(1_000, 0b101)\n'
        )
        ed.create("Script.py", src)
        assert ed._highlighter._mode == "py"
        colors = _editor_colors(theme.LIGHT_THEME)
        doc = ed.ta.document()

        assert _color_at(doc, 0, 0).getRgb()[:3] == colors["keyword"]       # def
        assert _color_at(doc, 0, 15).getRgb()[:3] == colors["comment"]      # # comment
        assert _color_at(doc, 1, 10).getRgb()[:3] == colors["string"]       # f"hi {n}"
        assert _color_at(doc, 2, 10).getRgb()[:3] == colors["string"]       # """line1
        assert _color_at(doc, 3, 4).getRgb()[:3] == colors["string"]        # line2"""
        assert _color_at(doc, 4, 4).getRgb()[:3] == colors["builtin"]       # print
        assert _color_at(doc, 4, 10).getRgb()[:3] == colors["number"]       # 1_000
        assert _color_at(doc, 4, 17).getRgb()[:3] == colors["number"]       # 0b101
    finally:
        ed.close()


def test_highlight_mode_tracks_title_language_and_change_extension(app):
    """Mode auto-selects from filename, `language_choice`, and `change_extension`."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        ed.create("Untitled", "print(1)\n")
        assert ed._highlighter._mode is None

        ed.set_window_title("analysis.py")
        assert ed._highlighter._mode == "py"

        ed.set_window_title("workflow.ijm")
        assert ed._highlighter._mode == "ijm"

        ed.set_window_title("My_Plugin.java")
        assert ed._highlighter._mode is None

        ed.language_choice.textActivated.emit("Python")
        assert ed._highlighter._mode == "py"

        ed.language_choice.textActivated.emit("Macro")
        assert ed._highlighter._mode == "ijm"

        ed.language_choice.textActivated.emit("JavaScript")
        assert ed._highlighter._mode is None

        ed.change_extension(".py")
        assert ed._highlighter._mode == "py"
    finally:
        ed.close()


def test_live_theme_switch_and_unsubscribe_on_close(app):
    """Switching Light -> Dark -> Light recolors editor live; `close()` unsubscribes."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    ed.create("Macro.ijm", 'print("hello");\n')
    doc = ed.ta.document()
    light_colors = _editor_colors(theme.LIGHT_THEME)
    dark_colors = _editor_colors(theme.DARK_THEME)

    assert _color_at(doc, 0, 0).getRgb()[:3] == light_colors["builtin"]
    assert ed.ta.styleSheet() == ""

    theme.apply_theme("dark", app=app, persist=False)
    assert _color_at(doc, 0, 0).getRgb()[:3] == dark_colors["builtin"]
    assert "rgb(30, 31, 34)" in ed.ta.styleSheet()
    assert ed._line_number_area._colors["gutter_bg"] == dark_colors["gutter_bg"]
    assert "editorFindReplaceBar" in ed._find_bar.styleSheet()

    theme.apply_theme("light", app=app, persist=False)
    assert _color_at(doc, 0, 0).getRgb()[:3] == light_colors["builtin"]
    assert ed.ta.styleSheet() == ""
    assert ed._line_number_area._colors["gutter_bg"] == light_colors["gutter_bg"]

    # Closing unsubscribes cleanly and subsequent theme flips do not touch the closed editor.
    ed.close()
    assert all(r() != ed.apply_theme for r in theme._subscribers if r() is not None)
    theme.apply_theme("dark", app=app, persist=False)
    assert ed._themed_dark is False


def test_line_number_gutter_scales_and_paints_offscreen(app):
    """Gutter lives in `ta` left viewport margin, widens for 100+ lines, and paints cleanly."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        ed.create("Macro.ijm", "line1\nline2\n")
        gutter = ed._line_number_area
        assert gutter.parentWidget() is ed.ta
        w_small = gutter._gutter_width()
        assert w_small > 0
        assert ed.ta.viewportMargins().left() == w_small

        ed.ta.setPlainText("\n".join(f"row_{i}" for i in range(120)))
        w_large = gutter._gutter_width()
        assert w_large > w_small
        assert ed.ta.viewportMargins().left() == w_large

        # Paint into an offscreen pixmap without showing any top-level window.
        ed.resize(400, 300)
        gutter._update_geometry()
        pm = QPixmap(max(1, gutter.width()), max(1, gutter.height()))
        pm.fill(Qt.GlobalColor.transparent)
        gutter.render(pm)
        assert not pm.isNull()
        assert gutter._editor.ta.blockCount() == 120

        # Painting after close is a safe no-op.
        ed.close()
        gutter.repaint(QRect(0, 0, 10, 10))
    finally:
        if not ed._closed:
            ed.close()


def test_find_replace_bar_lifecycle_navigation_and_undoable_replace_all(app):
    """Find/Replace is hidden initially, navigates with wrap, replaces, and hides on Esc."""
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        bar = ed._find_bar
        assert not bar.isVisible()

        text = "foo bar FOO\nfoo baz Foo\nfoo\n"
        ed.create("Macro.ijm", text)

        shortcuts = _shortcuts_by_key(ed)
        for key in ("Ctrl+F", "Ctrl+H", "F3", "Shift+F3", "Ctrl+Shift+R"):
            assert key in shortcuts
            assert shortcuts[key].context() == Qt.ShortcutContext.WidgetWithChildrenShortcut

        # Open Find bar with Ctrl+F
        shortcuts["Ctrl+F"].activated.emit()
        assert not bar.isHidden()

        # Case-insensitive: 5 matches ("foo", "FOO", "foo", "Foo", "foo")
        bar.find_input.setText("foo")
        assert bar.status_label.text() == "0/5"

        # F3 cycles forward through all 5 and wraps back to 1/5
        shortcuts["F3"].activated.emit()
        assert bar.status_label.text() == "1/5"
        assert ed.ta.textCursor().selectedText() == "foo"
        shortcuts["F3"].activated.emit()
        assert bar.status_label.text() == "2/5"
        assert ed.ta.textCursor().selectedText() == "FOO"
        shortcuts["Shift+F3"].activated.emit()
        assert bar.status_label.text() == "1/5"
        shortcuts["Shift+F3"].activated.emit()
        assert bar.status_label.text() == "5/5"

        # Case-sensitive narrows to 3 matches
        bar.case_checkbox.setChecked(True)
        assert bar.status_label.text() == "3/3"

        # Non-matching query reports "No matches"
        bar.find_input.setText("does_not_exist")
        assert bar.status_label.text() == "No matches"

        # Single Replace: first selects next match if current selection doesn't match
        bar.find_input.setText("foo")
        bar.replace_input.setText("qux")
        bar.case_checkbox.setChecked(True)
        cur = ed.ta.textCursor()
        cur.setPosition(0)
        ed.ta.setTextCursor(cur)
        bar.replace_btn.click()  # selects first "foo"
        assert ed.ta.textCursor().selectedText() == "foo"
        bar.replace_btn.click()  # replaces first "foo" -> "qux" and moves to next
        assert ed.get_text().startswith("qux bar FOO\n")

        # Replace All replaces remaining 2 exact "foo" matches in one undo step
        bar.replace_all_btn.click()
        assert bar.status_label.text() == "Replaced 2"
        assert ed.get_text() == "qux bar FOO\nqux baz Foo\nqux\n"
        ed.ta.undo()
        assert ed.get_text() == "qux bar FOO\nfoo baz Foo\nfoo\n"

        # Esc shortcut hides the bar
        shortcuts["Ctrl+H"].activated.emit()
        assert not bar.isHidden()
        bar._esc_shortcut.activated.emit()
        assert bar.isHidden()

        # Pre-fills single-line selection on open, leaves multi-line alone
        cur = ed.ta.textCursor()
        cur.setPosition(4)
        cur.setPosition(7, QTextCursor.MoveMode.KeepAnchor)
        ed.ta.setTextCursor(cur)
        assert ed.ta.textCursor().selectedText() == "bar"
        bar._open(focus_replace=False)
        assert bar.find_input.text() == "bar"
        bar.close_btn.click()
        assert bar.isHidden()
    finally:
        ed.close()


def test_ctrl_shift_r_runs_selection_and_preserves_editor_invariants(app):
    """`Ctrl+Shift+R` runs selection only; baseline `Editor` invariants remain intact."""
    plain = Editor()
    ed = Editor(options=editor.get_options("Macro.ijm"))
    try:
        assert plain.get_title() == "Editor"
        assert plain.title == "Editor"
        assert plain in WindowManager.get_all_non_image_windows()
        assert plain.run_bar is False
        assert plain.run_button is None
        assert plain.install_btn is None
        assert plain.language_choice is None
        assert plain.cursor_label is None

        ed.create("Macro.ijm", 'print("first");\nprint("second");\n')
        cursor = ed.ta.textCursor()
        cursor.setPosition(16)
        cursor.setPosition(32, QTextCursor.MoveMode.KeepAnchor)
        ed.ta.setTextCursor(cursor)
        assert ed.ta.textCursor().selectedText() == 'print("second");'

        shortcuts = _shortcuts_by_key(ed)
        shortcuts["Ctrl+Shift+R"].activated.emit()
        assert IJ.logs == ["second"]

        # Interactive mode KeyRelease eventFilter still fires.
        IJ.logs.clear()
        ed.interactive_mode = True
        ed.ta.setPlainText("2+2\n")
        cur = ed.ta.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        ed.ta.setTextCursor(cur)
        ev = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
        assert ed.eventFilter(ed.ta, ev) is False
        assert "  4\n" in ed.get_text()
    finally:
        plain.close()
        ed.close()


def test_highlighter_preserves_multiline_state_across_blank_lines() -> None:
    from pyfiji.ui.editor import _ScriptHighlighter

    ed_py = Editor()
    ed_ijm = Editor()
    try:
        ed_py.create("doc.py", 's = """a\n\nb"""\nx = 1')
        doc_py = ed_py.ta.document()
        states_py = [doc_py.findBlockByNumber(i).userState() for i in range(4)]
        assert states_py == [
            _ScriptHighlighter._STATE_PY_DQUOTE,
            _ScriptHighlighter._STATE_PY_DQUOTE,
            0,
            0,
        ]

        ed_ijm.create("comment.ijm", "/* a\n\nb */\nx = 1;")
        doc_ijm = ed_ijm.ta.document()
        states_ijm = [doc_ijm.findBlockByNumber(i).userState() for i in range(4)]
        assert states_ijm == [
            _ScriptHighlighter._STATE_IJM_COMMENT,
            _ScriptHighlighter._STATE_IJM_COMMENT,
            0,
            0,
        ]
    finally:
        ed_py.close()
        ed_ijm.close()
