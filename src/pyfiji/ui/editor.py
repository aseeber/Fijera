"""TRANSCRIPTION — ij/plugin/frame/Editor.java's window half, the third class under one name.

`ij1/editor.py` holds the statics, the arithmetic and the seam; this file holds the frame, the
text area and the six methods that move either. The split is `ij1/text_window.py` ▸
`ui/text_window.py`'s and its reason is ADR 0002's: `ij1/` names no toolkit.

**This one really is a `PlugInFrame` subclass**, which `ui/text_window.py` is not.
`Editor.java:19` is `public class Editor extends PlugInFrame implements ActionListener,
ItemListener, TextListener, KeyListener, MouseListener, ClipboardOwner, MacroConstants,
Runnable, Debugger` — nine interfaces over the frame #406 built — so `close`,
`windowActivated`, `to_front` and the registered-window protocol are inherited and only the
two ij1 *overrides* are written again below.

THE ONE THING INHERITANCE GETS WRONG HERE, AND IT IS THE WHOLE COMMITTED CELL
=============================================================================
`ui/plug_in_frame.PlugInFrame.get_title` returns the `:15` field and its docstring says
*"a subclass that renames its window with `setTitle` moves Qt's and leaves ij1's … No
subclass here renames."* This class renames on every `create`, and in ij1 `getTitle()` is
`java.awt.Frame`'s — it follows `setTitle` and the field does not. So `get_title` is
overridden below to read Qt's title, and `self.title` is left at `"Editor"` exactly as ij1
leaves it at `:134`'s `super("Editor")`.

That is not a nicety. `wins=` in `docs/wayfinder/command-effects.tsv` is
`WindowManager.getNonImageTitles()`, which asks each registered window for `getTitle()`, and
all six of this class's committed cells name the *file*: `Results|Script.js`,
`Results|My_Plugin.java`, `Results|Untitled` and three more. Inheriting the field would have
produced `Results|Editor` six times.

`show()` IS THE APPLICATION'S, AND EVERYTHING ELSE THE CONSTRUCTOR DOES IS HERE
===============================================================================
`ui/main_window._build_plug_in_frame` shows the window, for the reason it already states:
`tests/conftest.py`'s rule is that nothing in the suite paints on anybody's desktop. What the
constructor keeps is everything ij1 does before it, and that includes `:135`'s
`WindowManager.addWindow(this)` — so a window built and not shown is already registered and
`get_non_image_titles()` answers with it. `create` is the second half of the same argument:
ij1's `create:351-352` guards `show()` on `IJ.getInstance()!=null`, and the statement moved
out of here is that one.

THE TEXT AREA IS A `QPlainTextEdit` AND THE TWO DIFFERENCES ARE NAMED
=====================================================================
`java.awt.TextArea(rows, columns)` (`:161`) sizes itself in *characters* and carries its own
scrollbars. `QPlainTextEdit` is the closest Qt has — a plain-text document with no rich-text
model, which is what `getText()`/`append()`/`setCaretPosition()` assume — and it sizes itself
in pixels, so `rows` and `columns` are kept as fields and used for nothing but `pack()`'s
answer, which this port does not compute. Both facts are recorded rather than smoothed over:
a reader comparing `Editor.java:161` with this file will look for the character metric.

`ta.setCaretPosition(0)` (`:286`) is `QTextCursor` at position 0, which is built; the
`IJ.wait(25)` beside it (`:285`) is macOS's and ADR 0001 pins the target at Windows.
"""
from __future__ import annotations

import contextlib
import io
import keyword
import locale
import os
import pathlib
import traceback

import shiboken6
from PySide6.QtCore import QEvent, QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QKeySequence,
    QPainter,
    QShortcut,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pyfiji.ij1 import editor
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.plug_in_frame import PlugInFrame

#: `new FileWriter(path)` writes the **platform** charset, windows-1252 on this desktop — the
#: dependency `text_panel.PLATFORM_CHARSET` records for the `PrintWriter` one class over, and
#: `docs/agents/measuring.md` for `FileWriter` by name. `Editor.save:459` is the one writer
#: here and every byte of the four shipped templates is ASCII, so the choice is unevidenced
#: and is made the faithful way rather than the convenient one.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

#: `Editor.java:1370` — the thirteen characters `updateClassName` searches for and then
#: skips, spelled as `index+13` twice in one expression at `:1373`. Here so that the 13 is
#: `len()` of the string a reader can see.
CLASS_DECLARATION = "public class "

#: ImageJ Macro (`.ijm`) and Python (`.py`) keyword/builtin tables for `_ScriptHighlighter`.
_IJM_KEYWORDS = frozenset((
    "break", "continue", "do", "else", "false", "for", "function",
    "if", "macro", "return", "true", "var", "while",
))
_IJM_BUILTINS = frozenset((
    "Array", "Dialog", "Ext", "File", "PI", "Stack", "String",
    "abs", "call", "close", "cos", "d2s", "drawLine", "drawRect",
    "drawString", "eval", "exec", "exit", "exp", "fillRect", "floor",
    "getBoolean", "getDimensions", "getDirectory", "getFileList",
    "getHeight", "getImageID", "getNumber", "getPixel", "getResult",
    "getSliceNumber", "getStatistics", "getString", "getTitle",
    "getValue", "getWidth", "indexOf", "lastIndexOf", "lengthOf",
    "log", "makeLine", "makeOval", "makePoint", "makePolygon",
    "makeRectangle", "maxOf", "minOf", "nImages", "nResults", "nSlices",
    "newArray", "newImage", "open", "parseFloat", "parseInt", "pow",
    "print", "random", "replace", "roiManager", "round", "run", "save",
    "saveAs", "selectImage", "selectWindow", "setAutoThreshold",
    "setBatchMode", "setColor", "setOption", "setPixel", "setResult",
    "setSlice", "setThreshold", "showMessage", "showStatus", "sin",
    "split", "sqrt", "substring", "tan", "toLowerCase", "toUpperCase",
    "updateDisplay", "waitForUser",
))
_PY_KEYWORDS = frozenset(keyword.kwlist)
_PY_BUILTINS = frozenset((
    "AttributeError", "Exception", "FileNotFoundError", "IndexError",
    "KeyError", "NotImplementedError", "OSError", "RuntimeError",
    "StopIteration", "TypeError", "ValueError", "abs", "all", "any",
    "bool", "bytes", "callable", "classmethod", "delattr", "dict",
    "enumerate", "filter", "float", "format", "frozenset", "getattr",
    "hasattr", "hash", "id", "int", "isinstance", "issubclass", "iter",
    "len", "list", "map", "max", "min", "next", "object", "open",
    "print", "property", "range", "repr", "reversed", "round", "set",
    "setattr", "sorted", "staticmethod", "str", "sum", "super", "tuple",
    "type", "zip",
))
_PY_STRING_PREFIXES = frozenset(("r", "b", "u", "f", "rb", "br", "rf", "fr"))


def _rgb_css(rgb: tuple[int, int, int]) -> str:
    return f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"


def _editor_colors(spec: theme.ThemeSpec) -> dict[str, tuple[int, int, int]]:
    """Derive WCAG-AA-legible editor syntax and gutter colors from `ThemeSpec`."""
    if spec.name == "dark":
        return {
            "base": spec.palette_base,
            "text": spec.palette_text,
            "keyword": (122, 170, 255),
            "builtin": (232, 186, 104),
            "string": (126, 208, 126),
            "comment": (156, 162, 172),
            "number": (240, 142, 178),
            "gutter_bg": spec.palette_alternate_base,
            "gutter_fg": (152, 158, 168),
            "gutter_active_fg": spec.palette_text,
            "gutter_border": spec.palette_mid,
            "bar_bg": spec.palette_window,
            "bar_border": spec.palette_mid,
            "bar_text": spec.palette_window_text,
        }
    return {
        "base": spec.palette_base,
        "text": spec.palette_text,
        "keyword": (0, 51, 179),
        "builtin": (122, 62, 0),
        "string": (6, 125, 23),
        "comment": (105, 110, 118),
        "number": (160, 26, 88),
        "gutter_bg": spec.palette_alternate_base,
        "gutter_fg": (96, 100, 108),
        "gutter_active_fg": spec.palette_text,
        "gutter_border": spec.palette_mid,
        "bar_bg": spec.palette_window,
        "bar_border": spec.palette_mid,
        "bar_text": spec.palette_window_text,
    }


class _ScriptHighlighter(QSyntaxHighlighter):
    """Inline syntax highlighter for ImageJ Macro (`.ijm`) and Python (`.py`)."""

    _STATE_IJM_COMMENT = 1
    _STATE_PY_DQUOTE = 2
    _STATE_PY_SQUOTE = 3

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._mode: str | None = None
        self._colors = _editor_colors(theme.current_spec())
        self._formats = self._build_formats(self._colors)

    @staticmethod
    def _build_formats(colors: dict[str, tuple[int, int, int]]) -> dict[str, QTextCharFormat]:
        formats: dict[str, QTextCharFormat] = {}
        for kind in ("keyword", "builtin", "string", "comment", "number"):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(*colors[kind]))
            if kind == "keyword":
                fmt.setFontWeight(QFont.Weight.Bold)
            elif kind == "comment":
                fmt.setFontItalic(True)
            formats[kind] = fmt
        return formats

    def _set_mode(self, mode: str | None) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        if shiboken6.isValid(self):
            self.rehighlight()

    def _apply_theme(self, spec: theme.ThemeSpec) -> None:
        self._colors = _editor_colors(spec)
        self._formats = self._build_formats(self._colors)
        if shiboken6.isValid(self):
            self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        self.setCurrentBlockState(0)
        if self._mode is None:
            return
        if not text:
            prev = self.previousBlockState()
            if (
                (self._mode == "ijm" and prev == self._STATE_IJM_COMMENT)
                or (self._mode == "py" and prev in (self._STATE_PY_DQUOTE, self._STATE_PY_SQUOTE))
            ):
                self.setCurrentBlockState(prev)
            return
        if self._mode == "ijm":
            self._highlight_ijm(text)
        elif self._mode == "py":
            self._highlight_py(text)

    def _scan_single_string(self, text: str, start: int, quote: str) -> int:
        n = len(text)
        i = start + 1
        while i < n:
            ch = text[i]
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                return i + 1
            i += 1
        return n

    def _scan_number(self, text: str, start: int, *, allow_underscore: bool = False) -> int:
        n = len(text)
        i = start
        if text[i] == "0" and i + 1 < n and text[i + 1] in "xX":
            i += 2
            while i < n and (text[i] in "0123456789abcdefABCDEF"
                             or (allow_underscore and text[i] == "_")):
                i += 1
            return i
        if allow_underscore and text[i] == "0" and i + 1 < n and text[i + 1] in "bBoO":
            digits = "01_" if text[i + 1] in "bB" else "01234567_"
            i += 2
            while i < n and text[i] in digits:
                i += 1
            return i
        saw_dot = False
        while i < n:
            ch = text[i]
            if ch.isdigit() or (allow_underscore and ch == "_"):
                i += 1
            elif ch == "." and not saw_dot:
                saw_dot = True
                i += 1
            else:
                break
        if i < n and text[i] in "eE":
            j = i + 1
            if j < n and text[j] in "+-":
                j += 1
            if j < n and text[j].isdigit():
                i = j + 1
                while i < n and (text[i].isdigit() or (allow_underscore and text[i] == "_")):
                    i += 1
        return i

    def _highlight_ijm(self, text: str) -> None:
        n = len(text)
        i = 0
        fmt_comment = self._formats["comment"]
        fmt_string = self._formats["string"]
        fmt_number = self._formats["number"]
        fmt_keyword = self._formats["keyword"]
        fmt_builtin = self._formats["builtin"]

        if self.previousBlockState() == self._STATE_IJM_COMMENT:
            end = text.find("*/")
            if end < 0:
                self.setFormat(0, n, fmt_comment)
                self.setCurrentBlockState(self._STATE_IJM_COMMENT)
                return
            self.setFormat(0, end + 2, fmt_comment)
            i = end + 2

        while i < n:
            ch = text[i]
            if ch == "/" and i + 1 < n:
                nxt = text[i + 1]
                if nxt == "/":
                    self.setFormat(i, n - i, fmt_comment)
                    return
                if nxt == "*":
                    end = text.find("*/", i + 2)
                    if end < 0:
                        self.setFormat(i, n - i, fmt_comment)
                        self.setCurrentBlockState(self._STATE_IJM_COMMENT)
                        return
                    self.setFormat(i, end + 2 - i, fmt_comment)
                    i = end + 2
                    continue
            if ch == '"' or ch == "'":
                end = self._scan_single_string(text, i, ch)
                self.setFormat(i, end - i, fmt_string)
                i = end
                continue
            if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
                end = self._scan_number(text, i)
                self.setFormat(i, end - i, fmt_number)
                i = end
                continue
            if ch.isalpha() or ch == "_":
                end = i + 1
                while end < n and (text[end].isalnum() or text[end] == "_"):
                    end += 1
                word = text[i:end]
                if word in _IJM_KEYWORDS:
                    self.setFormat(i, end - i, fmt_keyword)
                elif word in _IJM_BUILTINS:
                    self.setFormat(i, end - i, fmt_builtin)
                i = end
                continue
            i += 1

    def _scan_py_triple(self, text: str, start: int, delim: str) -> tuple[int, bool]:
        n = len(text)
        i = start
        while i < n:
            if text[i] == "\\":
                i += 2
                continue
            if text.startswith(delim, i):
                return i + 3, True
            i += 1
        return n, False

    def _highlight_py(self, text: str) -> None:
        n = len(text)
        i = 0
        fmt_comment = self._formats["comment"]
        fmt_string = self._formats["string"]
        fmt_number = self._formats["number"]
        fmt_keyword = self._formats["keyword"]
        fmt_builtin = self._formats["builtin"]

        prev = self.previousBlockState()
        if prev in (self._STATE_PY_DQUOTE, self._STATE_PY_SQUOTE):
            delim = '"""' if prev == self._STATE_PY_DQUOTE else "'''"
            end, closed = self._scan_py_triple(text, 0, delim)
            self.setFormat(0, end, fmt_string)
            if not closed:
                self.setCurrentBlockState(prev)
                return
            i = end

        while i < n:
            ch = text[i]
            if ch == "#":
                self.setFormat(i, n - i, fmt_comment)
                return
            if text.startswith('"""', i) or text.startswith("'''", i):
                delim = text[i:i + 3]
                state = self._STATE_PY_DQUOTE if delim == '"""' else self._STATE_PY_SQUOTE
                end, closed = self._scan_py_triple(text, i + 3, delim)
                self.setFormat(i, end - i, fmt_string)
                if not closed:
                    self.setCurrentBlockState(state)
                    return
                i = end
                continue
            if ch == '"' or ch == "'":
                end = self._scan_single_string(text, i, ch)
                self.setFormat(i, end - i, fmt_string)
                i = end
                continue
            if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
                end = self._scan_number(text, i, allow_underscore=True)
                self.setFormat(i, end - i, fmt_number)
                i = end
                continue
            if ch.isalpha() or ch == "_":
                end = i + 1
                while end < n and (text[end].isalnum() or text[end] == "_"):
                    end += 1
                word = text[i:end]
                if (end < n and text[end] in ("'", '"')
                        and word.lower() in _PY_STRING_PREFIXES):
                    quote = text[end]
                    if text.startswith(quote * 3, end):
                        delim = quote * 3
                        state = (self._STATE_PY_DQUOTE if quote == '"'
                                 else self._STATE_PY_SQUOTE)
                        str_end, closed = self._scan_py_triple(text, end + 3, delim)
                        self.setFormat(i, str_end - i, fmt_string)
                        if not closed:
                            self.setCurrentBlockState(state)
                            return
                        i = str_end
                        continue
                    str_end = self._scan_single_string(text, end, quote)
                    self.setFormat(i, str_end - i, fmt_string)
                    i = str_end
                    continue
                if word in _PY_KEYWORDS:
                    self.setFormat(i, end - i, fmt_keyword)
                elif word in _PY_BUILTINS:
                    self.setFormat(i, end - i, fmt_builtin)
                i = end
                continue
            i += 1


class _LineNumberArea(QWidget):
    """Line-number gutter painted inside `Editor.ta`'s left viewport margin."""

    def __init__(self, editor_window: Editor) -> None:
        super().__init__(editor_window.ta)
        self._editor = editor_window
        self._colors = _editor_colors(theme.current_spec())

    def _gutter_width(self) -> int:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta):
            return 0
        digits = max(2, len(str(max(1, ta.blockCount()))))
        return 10 + ta.fontMetrics().horizontalAdvance("9") * digits + 6

    def sizeHint(self) -> QSize:
        return QSize(self._gutter_width(), 0)

    def _update_width(self) -> None:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta):
            return
        ta.setViewportMargins(self._gutter_width(), 0, 0, 0)
        self._update_geometry()

    def _update_geometry(self) -> None:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta) or not shiboken6.isValid(self):
            return
        cr = ta.contentsRect()
        self.setGeometry(QRect(cr.left(), cr.top(), self._gutter_width(), cr.height()))

    def _on_update_request(self, rect: QRect, dy: int) -> None:
        if not shiboken6.isValid(self):
            return
        if dy:
            self.scroll(0, dy)
        else:
            self.update(0, rect.y(), self.width(), rect.height())
        ta = self._editor.ta
        if ta is not None and shiboken6.isValid(ta) and rect.contains(ta.viewport().rect()):
            self._update_width()

    def _apply_theme(self, spec: theme.ThemeSpec) -> None:
        self._colors = _editor_colors(spec)
        if shiboken6.isValid(self):
            self.update()

    def paintEvent(self, event) -> None:
        if self._editor._closed:
            return
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta):
            return
        painter = QPainter(self)
        try:
            colors = self._colors
            painter.fillRect(event.rect(), QColor(*colors["gutter_bg"]))
            painter.setPen(QColor(*colors["gutter_border"]))
            right_x = self.width() - 1
            painter.drawLine(right_x, event.rect().top(), right_x, event.rect().bottom())

            normal_font = QFont(ta.font())
            active_font = QFont(normal_font)
            active_font.setBold(True)
            active_block = ta.textCursor().blockNumber()

            block = ta.firstVisibleBlock()
            block_num = block.blockNumber()
            top = round(ta.blockBoundingGeometry(block).translated(ta.contentOffset()).top())
            bottom = top + round(ta.blockBoundingRect(block).height())
            text_width = max(0, self.width() - 6)
            normal_fg = QColor(*colors["gutter_fg"])
            active_fg = QColor(*colors["gutter_active_fg"])

            while block.isValid() and top <= event.rect().bottom():
                if block.isVisible() and bottom >= event.rect().top():
                    if block_num == active_block:
                        painter.setFont(active_font)
                        painter.setPen(active_fg)
                    else:
                        painter.setFont(normal_font)
                        painter.setPen(normal_fg)
                    painter.drawText(
                        0,
                        top,
                        text_width,
                        ta.fontMetrics().height(),
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                        str(block_num + 1),
                    )
                block = block.next()
                top = bottom
                bottom = top + round(ta.blockBoundingRect(block).height())
                block_num += 1
        finally:
            painter.end()


class _FindReplaceBar(QWidget):
    """Non-modal inline Find/Replace bar, hidden until explicitly opened."""

    def __init__(self, editor_window: Editor) -> None:
        super().__init__(editor_window)
        self._editor = editor_window
        self.setVisible(False)
        self.setObjectName("editorFindReplaceBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 3, 4, 3)
        layout.setSpacing(4)

        self.find_input = QLineEdit(self)
        self.find_input.setAccessibleName("Find text")
        self.find_input.setPlaceholderText("Find...")
        self.replace_input = QLineEdit(self)
        self.replace_input.setAccessibleName("Replace text")
        self.replace_input.setPlaceholderText("Replace...")
        self.case_checkbox = QCheckBox("Match case", self)
        self.find_prev_btn = QPushButton("Find Previous", self)
        self.find_next_btn = QPushButton("Find Next", self)
        self.replace_btn = QPushButton("Replace", self)
        self.replace_all_btn = QPushButton("Replace All", self)
        self.status_label = QLabel("", self)
        self.status_label.setMinimumWidth(68)
        self.close_btn = QPushButton("Close", self)

        for widget in (
            self.find_input,
            self.replace_input,
            self.case_checkbox,
            self.find_prev_btn,
            self.find_next_btn,
            self.replace_btn,
            self.replace_all_btn,
            self.status_label,
            self.close_btn,
        ):
            layout.addWidget(widget)

        self.find_input.textChanged.connect(lambda _text: self._update_status())
        self.find_input.returnPressed.connect(self._on_find_return)
        self.replace_input.returnPressed.connect(self._replace_current)
        self.case_checkbox.toggled.connect(lambda _checked: self._update_status())
        self.find_prev_btn.clicked.connect(lambda _checked=False: self._find_previous())
        self.find_next_btn.clicked.connect(lambda _checked=False: self._find_next())
        self.replace_btn.clicked.connect(lambda _checked=False: self._replace_current())
        self.replace_all_btn.clicked.connect(lambda _checked=False: self._replace_all())
        self.close_btn.clicked.connect(lambda _checked=False: self._close_bar())

        self._esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._esc_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._esc_shortcut.activated.connect(self._close_bar)

        self._apply_theme(theme.current_spec())

    def _apply_theme(self, spec: theme.ThemeSpec) -> None:
        if not shiboken6.isValid(self):
            return
        colors = _editor_colors(spec)
        if spec.name == "dark":
            self.setStyleSheet(
                f"#editorFindReplaceBar {{"
                f" background-color: {_rgb_css(colors['bar_bg'])};"
                f" border-top: 1px solid {_rgb_css(colors['bar_border'])}; }}"
                f"#editorFindReplaceBar QLabel, #editorFindReplaceBar QCheckBox {{"
                f" color: {_rgb_css(colors['bar_text'])}; }}"
                f"#editorFindReplaceBar QLineEdit {{"
                f" background-color: {_rgb_css(colors['base'])};"
                f" color: {_rgb_css(colors['text'])};"
                f" border: 1px solid {_rgb_css(colors['bar_border'])};"
                f" padding: 2px 4px; }}"
            )
        else:
            self.setStyleSheet(
                f"#editorFindReplaceBar {{"
                f" background-color: {_rgb_css(colors['bar_bg'])};"
                f" border-top: 1px solid {_rgb_css(colors['bar_border'])}; }}"
            )

    def _find_flags(self) -> QTextDocument.FindFlag:
        flags = QTextDocument.FindFlag(0)
        if self.case_checkbox.isChecked():
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        return flags

    def _find_matches(self) -> list[tuple[int, int]]:
        ta = self._editor.ta
        query = self.find_input.text()
        if ta is None or not shiboken6.isValid(ta) or not query:
            return []
        doc = ta.document()
        flags = self._find_flags()
        matches: list[tuple[int, int]] = []
        pos = 0
        while True:
            cursor = doc.find(query, pos, flags)
            if cursor.isNull() or cursor.selectionEnd() <= cursor.selectionStart():
                break
            start, end = cursor.selectionStart(), cursor.selectionEnd()
            matches.append((start, end))
            pos = end
        return matches

    def _update_status(self, matches: list[tuple[int, int]] | None = None) -> tuple[int, int]:
        query = self.find_input.text()
        if not query:
            self.status_label.setText("")
            return (0, 0)
        found = self._find_matches() if matches is None else matches
        total = len(found)
        if total == 0:
            self.status_label.setText("No matches")
            return (0, 0)
        ta = self._editor.ta
        active_idx = 0
        if ta is not None and shiboken6.isValid(ta):
            cur = ta.textCursor()
            span = (cur.selectionStart(), cur.selectionEnd())
            for i, match in enumerate(found):
                if match == span:
                    active_idx = i + 1
                    break
        self.status_label.setText(f"{active_idx}/{total}")
        return (active_idx, total)

    def _select_span(self, start: int, end: int) -> None:
        ta = self._editor.ta
        cursor = ta.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        ta.setTextCursor(cursor)
        ta.ensureCursorVisible()

    def _find_next(self) -> bool:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta):
            return False
        query = self.find_input.text()
        if not query:
            self._open(focus_replace=False)
            return False
        matches = self._find_matches()
        if not matches:
            self.status_label.setText("No matches")
            return False
        cur = ta.textCursor()
        sel = (cur.selectionStart(), cur.selectionEnd())
        target_idx = 0
        if sel in matches:
            target_idx = (matches.index(sel) + 1) % len(matches)
        else:
            pos = cur.selectionEnd()
            for i, (start, _end) in enumerate(matches):
                if start >= pos:
                    target_idx = i
                    break
        start, end = matches[target_idx]
        self._select_span(start, end)
        self.status_label.setText(f"{target_idx + 1}/{len(matches)}")
        return True

    def _find_previous(self) -> bool:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta):
            return False
        query = self.find_input.text()
        if not query:
            self._open(focus_replace=False)
            return False
        matches = self._find_matches()
        if not matches:
            self.status_label.setText("No matches")
            return False
        cur = ta.textCursor()
        sel = (cur.selectionStart(), cur.selectionEnd())
        target_idx = len(matches) - 1
        if sel in matches:
            target_idx = (matches.index(sel) - 1) % len(matches)
        else:
            pos = cur.selectionStart()
            for i in range(len(matches) - 1, -1, -1):
                if matches[i][1] <= pos:
                    target_idx = i
                    break
        start, end = matches[target_idx]
        self._select_span(start, end)
        self.status_label.setText(f"{target_idx + 1}/{len(matches)}")
        return True

    def _selection_matches_query(self) -> bool:
        ta = self._editor.ta
        query = self.find_input.text()
        if ta is None or not shiboken6.isValid(ta) or not query:
            return False
        cur = ta.textCursor()
        if not cur.hasSelection():
            return False
        selected = cur.selectedText().replace("\u2029", "\n")
        if self.case_checkbox.isChecked():
            return selected == query
        return selected.casefold() == query.casefold()

    def _replace_current(self) -> bool:
        ta = self._editor.ta
        if ta is None or not shiboken6.isValid(ta) or not self.find_input.text():
            return False
        if not self._selection_matches_query():
            self._find_next()
            return False
        cursor = ta.textCursor()
        cursor.insertText(self.replace_input.text())
        ta.setTextCursor(cursor)
        self._find_next()
        return True

    def _replace_all(self) -> int:
        ta = self._editor.ta
        query = self.find_input.text()
        if ta is None or not shiboken6.isValid(ta) or not query:
            self.status_label.setText("")
            return 0
        matches = self._find_matches()
        if not matches:
            self.status_label.setText("No matches")
            return 0
        replacement = self.replace_input.text()
        cursor = QTextCursor(ta.document())
        cursor.beginEditBlock()
        try:
            for start, end in reversed(matches):
                cursor.setPosition(start)
                cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                cursor.insertText(replacement)
        finally:
            cursor.endEditBlock()
        count = len(matches)
        self.status_label.setText(f"Replaced {count}")
        return count

    def _on_find_return(self) -> None:
        if QGuiApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._find_previous()
        else:
            self._find_next()

    def _open(self, focus_replace: bool = False) -> None:
        ta = self._editor.ta
        if ta is not None and shiboken6.isValid(ta):
            cur = ta.textCursor()
            if cur.hasSelection():
                selected = cur.selectedText()
                if "\u2029" not in selected and "\n" not in selected:
                    self.find_input.blockSignals(True)
                    try:
                        self.find_input.setText(selected)
                    finally:
                        self.find_input.blockSignals(False)
        self.setVisible(True)
        self._update_status()
        target = self.replace_input if focus_replace else self.find_input
        target.setFocus()
        target.selectAll()

    def _close_bar(self) -> None:
        self.setVisible(False)
        ta = self._editor.ta
        if ta is not None and shiboken6.isValid(ta):
            ta.setFocus()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._close_bar()
            event.accept()
            return
        super().keyPressEvent(event)


class Editor(PlugInFrame):
    """`Editor`, Editor.java:19-1817 — a registered top-level window over a text area.

    Ten labels of the mechanism queue's largest entry named this class and six of them are
    rows that now run. The class ij1 wrote is 1,817 lines; what is here is the window, the
    text and the menu census, and `ij1/editor.NOT_TRANSCRIBED` is the seven mechanisms the
    rest of it stands on.
    """

    def __init__(self, rows=24, columns=80, font_size=0, options=editor.MENU_BAR,
                 parent=None):
        """`Editor(int rows, int columns, int fontSize, int options)`, Editor.java:133-176.

        `super("Editor")` at `:134` is `PlugInFrame.__init__`, so the window is titled
        `Editor` until `create` renames it — which is what `getTitle()` reports in between and
        is why `display:437` can rename a window that was never `create`d.

        **`WindowManager.addWindow(this)` is `:135`, the second statement**, and it is the
        only line of this class that feeds `wins=`. It is here rather than in `create` because
        ij1 puts it here: an editor built and never given text is in the registry under the
        name `Editor`, which is the state `NewPlugin.createMacro` leaves behind when its
        template read comes back null.

        `fontSize` is ij1's fourth argument and **no caller passes anything but 0**:
        `NewPlugin.createMacro:88` passes 0, `Editor()` passes 0, `Editor(String)` passes 0.
        `:167`'s `setFont()` reads `fontSizeIndex` instead, which is the preference
        `ij1/editor.py`'s docstring rules on, so the argument is stored and unread — ij1's own
        arrangement, transcribed rather than tidied.
        """
        super().__init__("Editor", parent)                        # :134
        WindowManager.add_window(self)                            # :135
        #: `:133`'s first two arguments. `java.awt.TextArea(rows, columns)` measures itself in
        #: characters and `QPlainTextEdit` does not; the module docstring has the reading.
        self.rows = rows
        self.columns = columns
        #: `:133`'s third, stored and unread — see the docstring above.
        self.font_size = font_size
        #: `:133`'s fourth. `addMenuBar` reads `MENU_BAR` and `MONOSPACED` out of it and the
        #: constructor reads `RUN_BAR` and `INSTALL_BUTTON`.
        self.options = options
        #: `:76` — the path `save` writes to, `None` until `open` or `saveAs` sets one.
        self.path = None
        #: `:77` — `protected boolean changes`, ij1's dirty flag. Written by
        #: `textValueChanged:1061` (not built), cleared by `create:354`, `open:414` and
        #: `display:436`, and read by `close:1295` to decide whether to prompt. The prompt is
        #: a `YesNoCancelDialog` — ~~*this port has no form for*~~, **built by
        #: [#620](https://github.com/aseeber/PyFiji/issues/620)** — and `close` below still
        #: takes the no-prompt arm, because what decides that arm is this flag and not the
        #: widget: `changes` is false for want of `textValueChanged:1061`, which is the
        #: absence that was always doing the work here. The same correction applies to
        #: `TextWindow.saveContents:350`, which #493 cited beside it and which is still
        #: unreachable for a reason of its own.
        self.changes = False
        #: `:96` — set by `installMacros:386` when the text says `//@AutoInstallAndHide`, read
        #: by `create:351,356`. Always false here: `installMacros` is a named absence.
        self.dont_show_window = False
        self.installer = None
        self.reject_macros_msg = None
        self.macros_menu = None
        #: `:101` — `isMacroWindow`, written by `setIsMacroWindow:1695` and read by
        #: `runMacro:1152`. Kept for the setter's sake; the reader is not built.
        self.is_macro_window = False
        #: `:98` — the index into `ij1/editor.SIZES`, the preference read ruled in that
        #: module. An instance field in ij1, where `TextWindow`'s is a static.
        self.font_size_index = editor.DEFAULT_FONT_SIZE_INDEX
        #: `:117` — set by `enter_interactive_mode` and read by `key_released:1135`, which is
        #: the whole of the switch between *a window with text in it* and *a window that runs
        #: what you type*. `create:346` is the only thing in this port that turns it on.
        self.interactive_mode = False
        #: `:118-119` — the two evaluators `run_macro:1146-1156` builds lazily, one per
        #: language, each clearing the other. `interpreter` is an `ij1.interpreter.Interpreter`
        #: and `evaluator` stays `None` for ever here, because `ij.plugin.JavaScriptEvaluator`
        #: is `ij1/editor.NOT_TRANSCRIBED["javascript"]`.
        self.interpreter = None
        self.evaluator = None
        #: `:120` — how many times this window has entered interactive mode. `:1240` shows the
        #: *Type "help" for info.* tail only on the first two, and it is an **instance** field,
        #: so a second window starts the count again. Load-bearing for the banner a test reads.
        self.message_count = 0
        #: Not ij1's, and not a widget: which of `ij1/editor.MENU_CENSUS`' seven menus this
        #: window got. `addMenuBar` gives four unconditionally and `create` adds one or two
        #: more on the name, so the set **is** an observable of `create` and is the only way a
        #: test can assert `wants_macros_menu` and `wants_debug_menu` through the window
        #: rather than beside it. See `_add_menu_bar`.
        self.menus = []
        #: `:327-333` — language selected in the run bar (`None` until `create` sets it).
        self.language = None
        #: `:354` — set by `create` and cleared on the first `run_macro_text`.
        self.check_for_curly_quotes = False
        self.function_finder = None
        self.debugger = None
        self._closed = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._add_menu_bar(options)                               # :136
        # `:137-159` the run bar — a Panel with a Run button, an optional Install button and
        # the four-language `Choice`, added only when `options&RUN_BAR` is set.
        #: Whether `:137`'s `(options&RUN_BAR)!=0` took the arm, and whether `:147`'s
        #: `(options&INSTALL_BUTTON)!=0` took the one inside it. Read by tests and by
        #: `language_for`'s caller in `create`.
        self.run_bar = (options & editor.RUN_BAR) != 0            # :137
        self.install_button = self.run_bar and (                  # :147
            options & editor.INSTALL_BUTTON) != 0
        #: `:142` — `QPushButton("Run")` when `self.run_bar` is set, else `None`.
        self.run_button = None
        self.install_btn = None
        self.language_choice = None
        self.cursor_label = None
        if self.run_bar:                                          # :139
            run_panel = QWidget(self)                             # :140
            bar_layout = QHBoxLayout(run_panel)                   # :140
            bar_layout.setContentsMargins(4, 2, 4, 2)             # :140, FlowLayout(LEFT, 0, 0)
            bar_layout.setSpacing(4)                              # :140
            self.run_button = QPushButton("Run", run_panel)       # :142
            self.run_button.setFont(                              # :145
                ij_font(editor.SIZES[self.font_size_index]))
            self.run_button.clicked.connect(                      # :143, :847-848
                lambda _checked=False: self.run_script())
            bar_layout.addWidget(self.run_button)                 # :146
            if self.install_button:                               # :147-152
                self.install_btn = QPushButton("Install", run_panel)
                self.install_btn.setFont(
                    ij_font(editor.SIZES[self.font_size_index]))
                self.install_btn.clicked.connect(
                    lambda _checked=False: self.install_macros(self.get_text()))
                bar_layout.addWidget(self.install_btn)
            self.language_choice = QComboBox(run_panel)           # :153-158
            self.language_choice.setFont(
                ij_font(editor.SIZES[self.font_size_index]))
            self.language_choice.addItems(["Macro", "Python", "JavaScript", "BeanShell"])
            self.language_choice.textActivated.connect(self._on_language_selected)
            self.language_choice.currentTextChanged.connect(self._on_language_selected)
            bar_layout.addWidget(self.language_choice)
            bar_layout.addStretch()
            self.cursor_label = QLabel("Ln 1, Col 1", run_panel)
            self.cursor_label.setFont(
                ij_font(editor.SIZES[self.font_size_index]))
            bar_layout.addWidget(self.cursor_label)
            outer.addWidget(run_panel)                            # :159, add("North", panel)
        #: `:161`'s `new TextArea(rows, columns)`. `ta` is ij1's name for the field and is
        #: kept, because eleven methods of the Java class read it and a reader following one
        #: of them here needs the same name to land on.
        self.ta = QPlainTextEdit(self)
        self.ta.setAccessibleName("Script editor")
        self.ta.setFont(ij_font(editor.SIZES[self.font_size_index]))
        self._highlighter = _ScriptHighlighter(self.ta.document())
        self._line_number_area = _LineNumberArea(self)
        self.ta.blockCountChanged.connect(lambda _count: self._line_number_area._update_width())
        self.ta.updateRequest.connect(self._line_number_area._on_update_request)
        self.ta.cursorPositionChanged.connect(self._line_number_area.update)
        if self.cursor_label is not None:
            self.ta.cursorPositionChanged.connect(self._update_cursor_label)
        outer.addWidget(self.ta)                                  # :167, add(ta)
        self._find_bar = _FindReplaceBar(self)
        outer.addWidget(self._find_bar)
        self._shortcuts = []
        for seq, handler in (
            ("Ctrl+R", self.run_script),
            ("Ctrl+Shift+R", self.run_script),
            ("Ctrl+Y", self.evaluate_line),
            ("Ctrl+I", lambda: self.install_macros(self.get_text())),
            ("Ctrl+S", self.save),
            ("Ctrl+F", lambda: self._find_bar._open(focus_replace=False)),
            ("Ctrl+H", lambda: self._find_bar._open(focus_replace=True)),
            ("F3", self._find_bar._find_next),
            ("Shift+F3", self._find_bar._find_previous),
        ):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(handler)
            self._shortcuts.append(sc)
        # `:162` ta.addTextListener(this) — `textValueChanged:1061` sets `changes`. Not built.
        #
        # `:163` **`ta.addKeyListener(this)`, and this is the statement the row needed.** An
        # `Editor` implements `KeyListener`, so the text area reports every key to the frame;
        # `key_released` below is `keyReleased:1126-1137` and it is the door the Interactive
        # Interpreter runs through. Qt has no listener list to join, so the frame installs
        # itself as the widget's **event filter**, which is the same arrangement: a second
        # object seeing the widget's events after the widget has handled them.
        #
        # This comment used to say *"`keyPressed` runs macros; neither is built"*. Both halves
        # were wrong and [#607](https://github.com/aseeber/PyFiji/issues/607) found it by
        # reading the two methods — see `key_released`.
        self.ta.installEventFilter(self)                          # :163
        # `:164` if (IJ.isLinux()) ta.setBackground(Color.white) — ADR 0001 pins Windows.
        # `:165-166` addKeyListener(ij) / ta.addMouseListener(this) — AWT routing a key press
        # to the application and a click to `showLinePos:1101`, the line-number status line.
        # `ui/main_window` owns the shortcuts and Qt delivers to the focused widget.
        # `:168` pack() — AWT asking the layout for its preferred size. Qt's layout does it.
        self._set_font()                                          # :169
        self._line_number_area._update_width()
        self._themed_dark = False
        theme.subscribe(self.apply_theme)
        self.apply_theme(theme.current_spec())
        self.position_window()                                    # :170
        # `:171-172` if (addRunBar) ta.requestFocus() — *"needed for selections to show"*,
        # says ij1's own comment. A focus grab on an unshown window is a no-op in Qt and a
        # visible change on a shown one, so it belongs with `show()` in `ui/main_window`.
        # `:173-174` if (!IJ.isJava18() && !IJ.isLinux()) insertSpaces = false — a JVM fact
        # over a preference neither of which this port reads; `ij1/java_properties.py`'s
        # ruling, applied to a static `ij1/editor.py` declares as its default.

    # -- the title, the size, and the one inherited method that had to be overridden ---
    def set_size(self, width, height):
        """`java.awt.Component.setSize(int,int)` — inherited in ij1, written here.

        `SimpleCommands.java:216` is the one caller in this install: `ed.setSize(600, 500)`
        between `new Editor()` and `create`, and it is the only row of this class that asks
        for a size at all. Qt's spelling is `resize`, which is the same contract — the window
        is sized, not the layout's preference changed.

        **Later than ij1's, by one statement that moved.** `ui/main_window._build_plug_in_frame`
        shows the window in the constructor's place (see the module docstring), so by the time
        this runs the frame is already on screen where ij1's is not shown until `create:351`.
        The resulting geometry is the same; what differs is that a watcher would see the
        window at its default size for one event loop turn. Nothing in a committed cell can
        see that, and it is written down rather than left to be rediscovered.
        """
        self.resize(int(width), int(height))

    def get_title(self):
        """`java.awt.Frame.getTitle()` — Qt's window title, which `set_window_title` moves.

        **Overrides `ui/plug_in_frame.PlugInFrame.get_title` on purpose**, and the module
        docstring is the whole argument: ij1's `getTitle()` is the peer's and follows
        `setTitle`, where `PlugInFrame`'s `:15` field does not. `self.title` is deliberately
        left at `"Editor"`, which is what ij1's field holds for the life of every editor.
        """
        return self.windowTitle()

    def set_window_title(self, title):
        """setWindowTitle(String), Editor.java:279-282.

            Menus.updateWindowMenuItem(getTitle(), title);
            setTitle(title);

        `:280` renames this window's entry in the application's `Window` menu, reading the
        **old** title off the frame before `:281` moves it — so the order is load-bearing and
        is kept. `ij1/menus.py` has no `update_window_menu_item`: the `Window` menu is built
        from `WindowManager` at open time and PyFiji has no live item to rename, which is a
        gap in that module rather than in this one and is named here because a reader of
        `:280` will look for the call.
        """
        # `:280` — Menus.updateWindowMenuItem(getTitle(), title).
        self.setWindowTitle(title)                                # :281
        self._sync_highlight_mode()

    # -- the two ways text arrives, :284-419 --------------------------------
    def create(self, name, text):
        """create(String name, String text), Editor.java:284-355 — the method every row ends in.

        Nineteen statements, and the six committed cells of this class are made by three of
        them: the append, the rename at `:287`, and the registration the constructor already
        did. The rest decide which menus the window gets.

        **The menu decision is two tests and they are not each other's negation.**
        `ij1/editor.wants_macros_menu` is `:289-290` — the four macro extensions *or a name
        with no dot at all* — and `wants_debug_menu` is `:310`, asked only inside the first
        arm and excluding exactly `.js`, `.bsh` and `.py`. So `Untitled` gets both menus,
        `Script.js` gets Macros alone, and `My_Plugin.java` gets neither and takes `:323-324`'s
        `Compile and Run` item on the File menu instead. All three are committed cells of this
        ticket and all three are asserted.

        **`:334-339`'s `//@AutoInstall` arm is measured out rather than assumed out.** It
        fires on text starting with that string, and none of the four shipped templates and
        neither of the two empty-text rows carries it — so `installMacros`, which is a named
        absence, is unreachable from every row of `ij.plugin.NewPlugin`. `_refuse` is raised
        if a caller does reach it, because silently skipping the install would make the window
        claim an outcome it did not produce.

        **`:346-350`'s interactive arm is the one row of this install that this class answers
        on its own**, and this paragraph said the opposite for 112 tickets. It read
        *"likewise unreachable from a row: `INTERACTIVE_NAME` is `"Interactive Interpreter"`
        and Fiji answers that label from its own Script Editor, which is a different class
        (`new_plugin.py`'s table)"*, and every clause of it is wrong about this tree:
        `docs/wayfinder/command-inventory.tsv:723` is
        `Plugins ▸ Macros ▸ Interactive Interpreter...`, backed by
        `ij.plugin.SimpleCommands("interactive")`, whose `:214-218` is three statements ending
        in `create(Editor.INTERACTIVE_NAME, "")`. There is **no**
        `Plugins ▸ Scripting ▸ Interactive Interpreter...` in this install at all — the
        `Scripting` submenu's one scripting console is `Script Interpreter`
        (`:1127`, `org.scijava.ui.swing.script.ScriptInterpreterPlugin`), a different label
        backed by a different class — so the diverted-to-Fiji reading had nothing under it.
        [#607](https://github.com/aseeber/PyFiji/issues/607) built the arm.

        `:340-341`'s `show()` is `ui/main_window`'s — see the module docstring — and
        `:342-345`'s `dispose()` beside it is the `dontShowWindow` arm that only
        `installMacros` sets.
        """
        # `:285` — `ta.append(text)`. `appendPlainText` inserts a paragraph separator before
        # the text when the document is not empty, which `TextArea.append` does not; the
        # document is always empty here (`open:410-412` clears it and the constructor makes a
        # fresh one), so the two agree — but `insertPlainText` at the end is the statement that
        # agrees for a reason rather than by circumstance, and it is what is written.
        cursor = self.ta.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)                                   # :285
        # `:286` — IJ.isMacOSX() and IJ.wait(25). ADR 0001 pins the target at Windows.
        self.ta.moveCursor(QTextCursor.Start)                     # :287, setCaretPosition(0)
        self.set_window_title(name)                               # :288
        self.menus = ["File", "Edit", "Font", "Examples"]         # what :188-260 built
        if editor.wants_macros_menu(name):                        # :289-290
            self.menus.append("Macros")                           # :291-308
            if editor.wants_debug_menu(name):                     # :310
                self.menus.append("Debug")                        # :311-321
        else:
            # `:323-324` — the File menu grows a separator and `Compile and Run`.
            self.menus.append("File/Compile and Run")
        #: `:326-333` — the run bar's `Choice`, moved to whichever language the name's
        #: extension names. `None` when the bar is absent or no extension matches, which is
        #: `language_for`'s own answer and leaves AWT's first item selected.
        self.language = (editor.language_for(name)                # :327-333
                         if self.run_bar else None)
        self._sync_language_choice()
        self._sync_highlight_mode()
        if text.startswith("//@AutoInstall") and name.endswith((".ijm", ".txt")):   # :334
            install_in_plugins = "Tool." not in name              # :335
            self.install_macros(text, install_in_plugins)         # :336
            if text.startswith("//@AutoInstallAndHide"):          # :337
                self.dont_show_window = True                      # :338
        # `:340-345` — show() and the dontShowWindow dispose.
        if self.dont_show_window:                                 # :342
            self.close()                                          # :343
            self.dont_show_window = False                         # :344
        if name == editor.INTERACTIVE_NAME:                       # :346
            self.enter_interactive_mode()                         # :347
            txt = self.ta.toPlainText()                           # :348
            # `:349` — setCaretPosition(txt.length()). The banner `:347` just appended is the
            # whole of `txt` for this row, so the caret lands after it and the first Enter a
            # user presses has a line above it that `run_macro:1212` skips by prefix.
            cursor = self.ta.textCursor()
            cursor.setPosition(len(txt))
            self.ta.setTextCursor(cursor)
        WindowManager.set_window(self)                            # :351
        #: `:354` — `checkForCurlyQuotes = true`, read by `textValueChanged:1063` and by
        #: nothing else. The listener is not built, so this is a flag with no reader; kept
        #: because ij1 sets it here and a reader of `:1063` is owed the write.
        self.check_for_curly_quotes = True                        # :352
        self.changes = False                                      # :353

    def install_macros(self, text, install_in_plugins_menu=False):
        """`Editor.installMacros(String, boolean)`, `Editor.java:366-386`."""
        from pyfiji.ij1 import macro_installer, menus
        from pyfiji.ij1.ij import IJ

        if self.reject_macros_msg is not None:                    # :367
            if len(self.reject_macros_msg) > 0:                   # :368
                IJ.show_message("", self.reject_macros_msg)       # :369
            return                                                # :370
        installer = macro_installer.MacroInstaller()              # :379
        self.installer = installer
        installer.set_file_name(self.get_title())                 # :380
        if self.macros_menu is not None:
            _rows, count = macro_installer.install(
                text, macros_menu=self.macros_menu, installer=installer,
            )                                                     # :381
            if install_in_plugins_menu or count > 0:              # :382
                macro_installer.install(text, installer=installer)  # :383
        else:
            macro_installer.install(
                text, macros_menu=menus.macros_menu(), installer=installer,
            )                                                     # :381
        self.dont_show_window = installer.is_auto_run_and_hide()  # :384
        editor.set_current_macro_editor(self)                     # :385

    def create_macro(self, name, text):
        """createMacro(String,String), Editor.java:355-357 — `create(name, text)` and nothing else.

        A second public name for one method. Transcribed because it is what
        `ij.plugin.Macro_Runner` and `ij.plugin.MacroInstaller` call, so a reader following
        either lands here rather than on a method that does not exist.
        """
        self.create(name, text)                                   # :356

    def open(self, directory, name):
        """open(String dir, String name), Editor.java:389-419 — the file, then `create`.

        ij1 reads the file **line by line and appends `"\\n"` to each**, which is not the same
        as reading it whole: a file with no final newline gains one, and a file with CRLF
        endings loses the CR because `BufferedReader.readLine` strips both. Both are
        transcribed — the read is `splitlines()` and the join puts one `"\\n"` after every
        line including the last, which is exactly `sb.append(s+"\\n")` over `readLine`.

        **`:391-394`'s not-found arm is `IJ.error` and a return**, not a raise: ij1 answers a
        missing file with a message box and leaves the editor as it was. `ij1/compiler.edit`
        reaches this only through a chooser that has already picked an existing file, so the
        arm is live for `ij.io.Opener` and for a direct caller.

        `:406-409` clears a non-empty text area before `create` appends to it, which is what
        makes `create`'s append safe to write as an insert-at-end.
        """
        from pyfiji.ij1.ij import IJ

        self.path = directory + name                              # :390
        file = pathlib.Path(self.path)
        if not file.exists():                                     # :392
            IJ.error("File not found: " + self.path)              # :393
            return                                                # :394
        # `:396-405` — a BufferedReader over a FileReader, line by line. `:413-415`'s
        # `catch (Exception e) { IJ.handleException(e); return; }` is **not** transcribed as a
        # catch: `ij1/ij.py` has no exception handler and no log to write one into, so an
        # unreadable file raises here where ij1 logs and returns. Named rather than swallowed
        # — a silent return would file a shortfall as an ij1 outcome, ADR 0018 §1.
        raw = file.read_text(encoding="utf-8")                     # :397-405
        text = "".join(line + "\n" for line in raw.splitlines())  # :400-404
        if self.ta is not None and len(self.ta.toPlainText()) > 0:   # :406
            self.ta.setPlainText("")                              # :407
            # `:408` — eventCount = 0, the TextListener's counter. Not built.
        self.create(name, text)                                   # :410
        self.changes = False                                      # :411

    def display(self, title, text):
        """display(String title, String text), Editor.java:431-440 — replace, rename, front.

        The **replace** is `selectAll` then `replaceRange`, which is a document-wide
        `setPlainText` here, and it is the one path that does not go through `create` — so a
        window displayed rather than created keeps whichever menus it already had. ij1's
        callers are `ij.plugin.Compiler.showErrors:201` and `ij.plugin.Text`, neither of which
        is built; transcribed because both are named absences whose own transcriptions will call
        this method, and a method whose only caller is a refusal is still the method they call.
        """
        self.ta.setPlainText(text)                                # :432-434
        self.ta.moveCursor(QTextCursor.Start)                     # :434
        self.set_window_title(title)                              # :435
        self.changes = False                                      # :436
        # `:437-438` — if (IJ.getInstance()!=null) show(). `ui/main_window`'s, see the docstring.
        WindowManager.set_window(self)                            # :439

    # -- the text area's own surface, :420-430 and :1683-1698 ---------------
    def get_text(self):
        """getText(), Editor.java:420-425 — `""` when there is no text area.

        The null test is ij1's and is kept even though `self.ta` is never `None` here: it is
        the reason `TextWriter` and `Macro_Runner` can ask a half-built editor for its text
        without a guard of their own.
        """
        if self.ta is None:                                       # :421
            return ""                                             # :422
        return self.ta.toPlainText()                              # :424

    def get_text_area(self):
        """getTextArea(), Editor.java:427-429 — the widget itself.

        ij1 hands out the `TextArea` so that `ij.macro.Functions` can drive the caret. Kept as
        the accessor it is; what it returns here is a `QPlainTextEdit` and the module
        docstring says what that changes.
        """
        return self.ta                                            # :428

    def append(self, s):
        """append(String), Editor.java:1691-1693 — `ta.append(s)`.

        Insert-at-end rather than `appendPlainText` for `create`'s reason: AWT's `append` adds
        no separator and Qt's paragraph-appending method does.
        """
        cursor = self.ta.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(s)                                      # :1692

    def insert_text(self, text):
        """insertText(String), Editor.java:1246-1250 — three statements, and two surprises.

            if (ta==null) return;
            int start = ta.getSelectionStart( );
            ta.replaceRange("  "+text+"\n", start, start);

        **ij1 adds two spaces and a newline to whatever it is given** (`:1249`), and it inserts
        at the *selection start* with a zero-length range — so a live selection is not replaced,
        it is pushed right. Both are ij1's and both are easy to lose: a transcription that wrote
        `insert(text, start)` would look right and would produce different text.

        **It has a live caller now.** This docstring used to end *"`ij.plugin.frame.Functions`
        is the caller … and it is a named absence, so nothing here reaches this"*, which was
        true of #495's tree and stopped being true at
        [#607](https://github.com/aseeber/PyFiji/issues/607): `run_macro:1215` inserts every
        answer the Interactive Interpreter computes through this method, so the two spaces and
        the newline are now *the output format of a running row* rather than a shape nothing
        reads. `FunctionFinder` is still absent and is still the other caller.
        """
        if self.ta is None:                                       # :1247
            return
        cursor = self.ta.textCursor()
        start = cursor.selectionStart()                           # :1248
        cursor.setPosition(start)
        cursor.insertText("  " + text + "\n")                     # :1249
        self.ta.setTextCursor(cursor)

    # -- running macros and scripts, :483-556, :592-624, :843-900 -----------
    def _selected_or_all_text(self):
        """Return selected text in `ta` if non-empty, else full text (`:492-498`, `:604-610`).

        Qt's `QTextCursor.selectedText()` encodes line breaks inside a `QPlainTextEdit` as
        Unicode paragraph separator `\\u2029`; replacing it with `\\n` restores the exact
        source text `java.awt.TextArea.getSelectedText()` returns.
        """
        if self.ta is None:
            return ""
        cursor = self.ta.textCursor()
        if cursor.hasSelection():                                 # :495, :607
            selected = cursor.selectedText().replace("\u2029", "\n")
            if selected:
                return selected
        return self.get_text()                                    # :496, :608

    @staticmethod
    def do_include(code: str, base_dir: str | None = None) -> str:
        """`Editor.doInclude(String)`, `Editor.java:523-549` — delegate to `ij1/editor.do_include`."""
        return editor.do_include(code, base_dir=base_dir)

    def run_macro_text(self, debug=False, *, debugger=None, mode=None):
        """runMacro(boolean debug), Editor.java:483-535 — run selected or full buffer.

        Named `run_macro_text` because `run_macro(self, e)` below already holds ij1's
        `runMacro(KeyEvent)` overload (`:1139-1217`) for Interactive Mode.

        Runs synchronously in-process via `Interpreter().run_with_argument(text, "")`
        (attaching `MacroDebugger` when `debug=True`) rather than spawning a background
        `MacroRunner` thread (`:516-519`), so callers and headless Qt tests observe the
        macro's effects immediately without thread races. `MacroError` reports via
        `IJ.error("Macro Error", exc.detail())` and moves/selects the failing line;
        `MacroCanceled` aborts quietly.

        `:515`'s `doInclude(text)` runs when `#include` / `// include` is present.
        """
        from pyfiji.ij1 import macro_runner as _macro_runner
        from pyfiji.ij1.debugger import MacroDebugger
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
        from pyfiji.ij1.macro_runner import Macro_Runner, _abort_cleanup

        if self.path is not None:                                 # :484-485
            Macro_Runner.file_path = self.path
        title = self.get_title()
        if title.endswith(".js"):                                 # :486-487
            return self.evaluate_script(".js")
        if title.endswith(".bsh"):                                # :488-489
            return self.evaluate_script(".bsh")
        if title.endswith(".py"):                                 # :490-491
            return self.evaluate_script(".py")
        has_selection = (self.ta is not None
                         and self.ta.textCursor().hasSelection())
        text = self._selected_or_all_text()                       # :492-498
        if not text:
            return None
        if self.check_for_curly_quotes:                           # :500
            if "\u201c" in text or "\u201d" in text:              # :502-503
                text = text.replace("\u201c", '"').replace("\u201d", '"')
                if not has_selection:                             # :504-505
                    self.ta.setPlainText(text)
                else:                                             # :506-511
                    text2 = (self.get_text()
                             .replace("\u201c", '"')
                             .replace("\u201d", '"'))
                    self.ta.setPlainText(text2)
            self.check_for_curly_quotes = False                   # :512
        base_dir = os.path.dirname(self.path) if self.path else None
        if "#include " in text or "// include " in text:
            text = editor.do_include(text, base_dir=base_dir)     # :515
        interp = Interpreter()
        dbg = None
        if debug:                                                 # :517-518
            dbg = debugger if debugger is not None else (self.debugger or MacroDebugger(self))
            self.debugger = dbg
            dbg.previous_line = 0
            dbg.finished = False
            interp.set_debugger(dbg)
            target_mode = mode if mode is not None else (dbg.mode or MacroDebugger.STEP)
            interp.set_debug_mode(target_mode)
        try:
            if "#@" in text:
                if _macro_runner.macro_preprocessor_listener is not None:
                    text = _macro_runner.macro_preprocessor_listener(text, "")
                else:
                    try:
                        from pyfiji.ext import scripting as _scripting

                        text = _scripting.preprocess_macro_parameters(text, "")
                    except ImportError:
                        pass
            try:
                return interp.run_with_argument(text, "")         # :516-519
            finally:
                if dbg is not None:
                    dbg.clear_highlight()
                    dbg.finish()
        except MacroError as exc:
            interp.done = True
            IJ.error("Macro Error", exc.detail())
            if not has_selection and getattr(exc, "line_number", 0) > 0 and self.ta is not None:
                block = self.ta.document().findBlockByNumber(exc.line_number - 1)
                if block.isValid():
                    cursor = self.ta.textCursor()
                    cursor.setPosition(block.position())
                    cursor.movePosition(
                        QTextCursor.MoveOperation.EndOfBlock,
                        QTextCursor.MoveMode.KeepAnchor,
                    )
                    self.ta.setTextCursor(cursor)
            return _abort_cleanup()
        except MacroCanceled:
            interp.done = True
            return _abort_cleanup()

    def show_macro_functions(self):
        """`Editor.showMacroFunctions` / `FunctionFinder`, `Editor.java:890-891, 996-1003`."""
        from pyfiji.ij1 import function_finder

        finder = function_finder.FunctionFinder(self)
        self.function_finder = finder
        return finder

    def get_current_line(self) -> int:
        """`getCurrentLine()`, `Editor.java:1015-1040` — 1-based line at caret."""
        if self.ta is None:
            return 0
        cursor = self.ta.textCursor()
        return cursor.blockNumber() + 1

    def set_debug_mode(self, mode: int) -> None:
        """`setDebugMode(int)`, `Editor.java:1050-1059`."""
        from pyfiji.ij1.debugger import MacroDebugger
        from pyfiji.ij1.interpreter import Interpreter

        if self.debugger is None:
            self.debugger = MacroDebugger(self, mode=mode)
        else:
            self.debugger.mode = int(mode)
        interp = Interpreter.get_instance()
        if interp is not None:
            interp.set_debugger(self.debugger)
            interp.set_debug_mode(mode)

    def run_to_insertion_point(self) -> None:
        """`runToInsertionPoint()`, `Editor.java:1005-1013`."""
        from pyfiji.ij1.debugger import RUN_TO_CARET
        from pyfiji.ij1.interpreter import Interpreter

        line = self.get_current_line()
        interp = Interpreter.get_instance()
        if self.debugger is not None:
            self.debugger.run_to_caret(line, interp)
        elif interp is not None:
            self.set_debug_mode(RUN_TO_CARET)
            if self.debugger is not None:
                self.debugger.run_to_line = line

    def evaluate_macro(self):
        """evaluateMacro(), Editor.java:551-556 — rename script suffix to `.ijm` and run."""
        title = self.get_title()                                  # :552
        if title.endswith((".js", ".bsh", ".py")):                # :553
            self.set_window_title(title[:-3] + ".ijm")            # :554
            if self.run_bar:
                self.language = "Macro"
                self._sync_language_choice()
        return self.run_macro_text(debug=False)                   # :555

    def evaluate_script(self, ext):
        """evaluateScript(String ext), Editor.java:592-624 — `.py` runs in-process; `.js`/`.bsh` refuse.

        In ij1 `:598-600` routes `.js` to `evaluateJavaScript` and `:613-623` looks up a
        `bsh` or `Jython` plugin and downloads a jar on miss. PyFiji executes `.py` scripts
        directly through `Macro_Runner.run_python` while refusing `.js` and `.bsh` through
        `editor.refuse("javascript")`.
        """
        if ext.endswith(".js") or ext == ".bsh":                  # :598-600, :613-615
            editor.refuse("javascript")
        if ext != ".py":
            editor.refuse("javascript")
        from pyfiji.ij1 import macro_runner as _macro_runner, save_dialog
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import MacroCanceled
        from pyfiji.ij1.macro_runner import Macro_Runner, _abort_cleanup
        from pyfiji.ij1.shortfall import NotTranscribed

        title = self.get_title()                                  # :602
        if not title.endswith(ext):                               # :602
            self.set_window_title(save_dialog.set_extension(title, ext))   # :603
        if self.run_bar:
            self.language = "Python"
            self._sync_language_choice()
        text = self._selected_or_all_text()                       # :604-610
        if not text:                                              # :611
            return None
        Macro_Runner.file_path = self.path or self.get_title()    # :484-485
        import sys

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr
        prev_log_listener = IJ.log_listener

        def _forward_log(msg):
            saved_out, saved_err = sys.stdout, sys.stderr
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr
            try:
                if prev_log_listener is not None:
                    prev_log_listener(msg)
                else:
                    print(msg, file=orig_stderr)
            finally:
                sys.stdout = saved_out
                sys.stderr = saved_err

        IJ.log_listener = _forward_log
        try:
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                if _macro_runner.python_runner_listener is None and "#@" in text:
                    try:
                        from pyfiji.ext import scripting as _scripting

                        return _scripting._run_macro_runner_python(
                            text, "", Macro_Runner.file_path or "<fijera-script>",
                        )
                    except ImportError:
                        pass
                return Macro_Runner.run_python(text, "")          # :618-621
        except NotTranscribed:
            raise
        except MacroCanceled:
            return _abort_cleanup()
        except Exception:
            IJ.log(traceback.format_exc().rstrip("\r\n"))
            return None
        finally:
            IJ.log_listener = prev_log_listener
            out_text = stdout_buf.getvalue().rstrip("\r\n")
            if out_text:
                IJ.log(out_text)
            err_text = stderr_buf.getvalue().rstrip("\r\n")
            if err_text:
                IJ.log(err_text)

    def run_script(self):
        """Run button handler (`Editor.java:142-143`, `:847-848`) — dispatch by language or title."""
        lang = self.language
        title = self.get_title()
        if lang == "Python" or title.endswith(".py"):             # :490-491, :898-899
            return self.evaluate_script(".py")
        if lang == "JavaScript" or title.endswith(".js"):         # :486-487, :894-895
            return self.evaluate_script(".js")
        if lang == "BeanShell" or title.endswith(".bsh"):         # :488-489, :896-897
            return self.evaluate_script(".bsh")
        if lang == "Java" or title.endswith(".java"):             # :471-481, :860-861
            editor.refuse("javascript")
        return self.evaluate_macro()                              # :848, :892-893

    def _on_language_selected(self, lang: str) -> None:
        if lang:
            self.language = lang
            self._sync_highlight_mode(prefer_language=True)

    def _sync_highlight_mode(self, *, prefer_language: bool = False) -> None:
        if not hasattr(self, "_highlighter") or self._highlighter is None:
            return
        if prefer_language and self.language is not None:
            if self.language == "Python":
                mode = "py"
            elif self.language == "Macro":
                mode = "ijm"
            else:
                mode = None
        else:
            title = self.get_title()
            if title.endswith(".py"):
                mode = "py"
            elif title.endswith(".ijm"):
                mode = "ijm"
            elif title.endswith((".js", ".bsh", ".java", ".txt")):
                mode = None
            elif self.language == "Python":
                mode = "py"
            elif self.language == "Macro":
                mode = "ijm"
            else:
                mode = None
        self._highlighter._set_mode(mode)

    def apply_theme(self, spec=None) -> None:
        """`theme.subscribe`'s callback — recolor text area, gutter, highlighter, and find bar."""
        try:
            if not shiboken6.isValid(self):
                return
            active = theme.current_spec() if spec is None else spec
            if active.name != "dark":
                if self._themed_dark:
                    if self.ta is not None and shiboken6.isValid(self.ta):
                        self.ta.setStyleSheet("")
                    self._themed_dark = False
            else:
                if self.ta is not None and shiboken6.isValid(self.ta):
                    self.ta.setStyleSheet(
                        f"QPlainTextEdit {{"
                        f" background-color: {_rgb_css(active.palette_base)};"
                        f" color: {_rgb_css(active.palette_text)};"
                        f" selection-background-color: {_rgb_css(active.palette_highlight)};"
                        f" selection-color: {_rgb_css(active.palette_highlighted_text)}; }}"
                    )
                self._themed_dark = True
            if hasattr(self, "_highlighter") and self._highlighter is not None:
                self._highlighter._apply_theme(active)
            if hasattr(self, "_line_number_area") and shiboken6.isValid(self._line_number_area):
                self._line_number_area._apply_theme(active)
            if hasattr(self, "_find_bar") and shiboken6.isValid(self._find_bar):
                self._find_bar._apply_theme(active)
        except RuntimeError:
            pass

    def _sync_language_choice(self) -> None:
        if self.language_choice is None or self.language is None:
            return
        idx = self.language_choice.findText(self.language)
        if idx < 0:
            return
        self.language_choice.blockSignals(True)
        try:
            self.language_choice.setCurrentIndex(idx)
        finally:
            self.language_choice.blockSignals(False)

    def _update_cursor_label(self) -> None:
        if self.cursor_label is None or self.ta is None:
            return
        cursor = self.ta.textCursor()
        self.cursor_label.setText(
            f"Ln {cursor.blockNumber() + 1}, Col {cursor.positionInBlock() + 1}")

    # -- interactive mode, :1126-1245 ---------------------------------------
    #
    # `Plugins ▸ Macros ▸ Interactive Interpreter...` is the one row of this install that
    # reaches this block, and it reaches all of it: `SimpleCommands.java:214-218` opens an
    # `Editor` under the name `create:346` tests for, which turns `interactive_mode` on, and
    # from then on every Enter the text area reports runs a line of macro code.
    def eventFilter(self, watched, event):
        """Qt's half of `:163`'s `ta.addKeyListener(this)` — see the constructor.

        **Qt's name, not ij1's**, which is why it is spelled in camel case: it is an override
        of `QObject.eventFilter` and Qt calls it by that name. Everything it decides is
        delegated to `key_released`, which is ij1's method under ij1's name, so the only thing
        this adds is the routing AWT did with a listener list.

        `False` is returned unconditionally — *do not consume* — because an AWT `keyReleased`
        cannot swallow the event either: the `TextArea` has already handled the key by the time
        its listeners run, and that ordering is exactly what `run_macro`'s caret arithmetic
        depends on. See `key_released`.
        """
        if watched is self.ta and event.type() == QEvent.KeyRelease:
            self.key_released(event)
        elif watched is self.ta and event.type() == QEvent.Resize:
            if hasattr(self, "_line_number_area") and shiboken6.isValid(self._line_number_area):
                self._line_number_area._update_geometry()
        return False

    def key_released(self, e):
        """keyReleased(KeyEvent), Editor.java:1126-1137 — **`keyReleased`, and four documents said `keyPressed`.**

            if (interactiveMode && e.getKeyChar()=='\\n')
                runMacro(e);

        `Editor.keyPressed` is `:1086-1088` and **its entire body is a commented-out line**:

            public void keyPressed(KeyEvent e) {
                //IJ.setKeyDown(e.getKeyCode());
            }

        Four sentences in this port named `keyPressed:1135` as the door the Interactive
        Interpreter runs through — `ij1/simple_commands.NOT_TRANSCRIBED["interactive"]`, this
        file's constructor comment, and two in `ij1/editor.py` — and `:1135` is thirty lines
        inside `keyReleased`. #607 found it by reading both methods to build one of them.

        **The distinction is load-bearing and not a citation slip.** AWT delivers
        `keyReleased` *after* the `TextArea` has inserted the character, so when this runs the
        newline is already in the document and the caret is already past it. `run_macro`'s
        first arithmetic is `pos2 = ta.getCaretPosition()-2`, which steps back over that
        newline to land on the last character of the line just typed. On `keyPressed` the
        newline would not be there yet, `pos2` would point one character earlier, and every
        line evaluated would have lost its final character. A port that had wired the name the
        prose gave would have run `log(2` for `log(2)`.

        **`e.getKeyChar()=='\\n'` is asked of the key and not of the text here.** AWT gives
        `VK_ENTER` the key char `'\\n'`; Qt's `QKeyEvent.text()` for `Qt.Key_Return` is
        `'\\r'` on this platform, so testing the text would be false for every Enter ever
        pressed. The key code is the faithful question — `Key_Enter` is the keypad's and
        AWT reports the same `'\\n'` for it.

        `:1127-1134`'s caret read and `insertSpaces`/`VK_TAB` arm is **not** built: `insert_spaces` is one of
        the six preferences `ij1/editor.py`'s docstring rules read-as-default, its default is
        `False`, and `detab` is a named absence. Named here rather than silently dropped,
        because a reader of `:1129` will look for it.
        """
        # `:1127-1134` — the caret read and the insertSpaces/TAB arm, above.
        if self.interactive_mode and e.key() in (Qt.Key_Return, Qt.Key_Enter):   # :1135
            self.run_macro(e)                                     # :1136

    def run_macro(self, e):
        """runMacro(KeyEvent), Editor.java:1139-1217 — one line of the text area, evaluated.

        Nine arms over the text between the previous newline and the caret, and the whole
        method is below `ij.macro.Interpreter`, which this port has had since
        [#578](https://github.com/aseeber/PyFiji/issues/578) and could not reach until #607
        built `Interpreter.eval`.

        **The parameter is dead.** ij1 declares `KeyEvent e` and the body never reads it — the
        key that got here was already tested by `key_released`. Kept because it is the
        signature, and because a reader looking for what `e` decides is owed the answer
        *nothing*.

        **The line is found backwards from the caret, not forwards from a line number**
        (`:1142-1150`): `pos2` is the caret minus two, which is the last character *before*
        the newline the Enter just inserted, and `pos1` walks back to the previous `'\\n'` or
        to 0. So `code` is `text[pos1:pos2+1]` and it begins with a newline for every line but
        the first — ij1's own slice, kept, because `code.equals("\\n")` at `:1163` is a guard
        that only makes sense if it can happen. That is also why a caret parked in the *middle*
        of an old line re-runs that whole line: ij1's own help says *"Move cursor to end of
        line and press 'enter' to repeat"*.

        **Two of the nine arms refuse, both are the same absence, and the first of the two is
        above every arm rather than among them.** `is_script` is `getTitle().endsWith(".js")`,
        false for `Interactive Interpreter` and true the moment the `js` command below renames
        the window — and `:1151-1155` builds the evaluator *before* `code` is even sliced. So
        a `js` typed into this window makes every later Enter reach
        `ij1/editor.NOT_TRANSCRIBED["javascript"]`, including a blank one, including `help`,
        including the `macro` command that would switch back. Four of the nine arms are
        therefore unreachable here (`examples`, `help`'s script tail, the `.js` evaluation,
        and `macro` once you are in `.js` mode) and all four are below one absence, not four.
        The refusal is raised rather than skipped: a window that silently did nothing for a
        `.js` line would be reporting a shortfall as an ij1 outcome (ADR 0018 §1).

        `:1212`'s last guard — `!code.startsWith("[Macro ") && !code.contains("waitForUser")`
        — is what keeps the interpreter off its own banner: re-running a line whose text is
        `[Macro interactive mode...]` would be a syntax error, and ij1 skips it by prefix.
        """
        from pyfiji.ij1.interpreter import Interpreter

        is_script = self.get_title().endswith(".js")              # :1140
        text = self.ta.toPlainText()                              # :1141
        pos2 = self.ta.textCursor().position() - 2                # :1142
        if pos2 < 0:                                              # :1143
            pos2 = 0
        pos1 = 0                                                  # :1144
        for i in range(pos2, -1, -1):                             # :1145-1150
            if i == 0 or text[i] == "\n":
                pos1 = i
                break
        if is_script:                                             # :1151
            if self.evaluator is None:                            # :1152
                self.interpreter = None                           # :1153
                editor.refuse("javascript")                       # :1154
        else:                                                     # :1156
            if self.interpreter is None:                          # :1157
                self.evaluator = None                             # :1158
                self.interpreter = Interpreter()                  # :1159
        code = text[pos1:pos2 + 1]                                # :1162
        if len(code) == 0 or code == "\n":                        # :1163-1164
            return
        elif len(code) <= 6 and "help" in code:                   # :1165
            # `:1166-1170` — five lines always, then two more on the language. ij1 spells
            # `cmd` on macOS and `ctrl` everywhere else; ADR 0001 pins the target at Windows,
            # so `IJ.isMacOSX()` is false at both sites and `ctrl` is what is written.
            self.append("  Type a statement (e.g., \"run('Invert')\") to run it.\n")
            self.append("  Enter an expression (e.g., \"x/2\" or \"log(2)\") to evaluate it.\n")
            self.append("  Move cursor to end of line and press 'enter' to repeat.\n")
            self.append("  \"quit\" - exit interactive mode\n")
            self.append("  ctrl+M - enter interactive mode\n")
            if is_script:                                         # :1171-1173
                self.append("  \"macro\" - switch language to macro\n")
                self.append("  \"examples\" - show JavaScript examples\n")
            else:                                                 # :1174-1176
                self.append("  ctrl+shift+F - open Function Finder\n")
                self.append("  \"js\" - switch language to JavaScript\n")
        elif is_script and len(code) == 9 and "examples" in code:  # :1178
            self.append(editor.JS_EXAMPLES)                       # :1179
        elif len(code) <= 3 and "js" in code:                     # :1180
            self.interactive_mode = False                         # :1181
            self.interpreter = None                               # :1182
            self.evaluator = None                                 # :1183
            self.change_extension(".js")                          # :1184
            self.enter_interactive_mode()                         # :1185
        elif len(code) <= 6 and "macro" in code:                  # :1186
            self.interactive_mode = False                         # :1187
            self.interpreter = None                               # :1188
            self.evaluator = None                                 # :1189
            self.change_extension(".txt")                         # :1190
            self.enter_interactive_mode()                         # :1191
        elif len(code) <= 6 and "quit" in code:                   # :1192
            self.interactive_mode = False                         # :1193
            self.interpreter = None                               # :1194
            self.evaluator = None                                 # :1195
            self.append("[Exiting interactive mode.]\n")          # :1196
        elif is_script:                                           # :1197-1211
            # The `.js` evaluation itself: `load("nashorn:mozilla_compat.js")` prepended to
            # `JavaScriptIncludes` prepended to the code, then `evaluator.eval(code)`, then an
            # `updateAndDraw` on the current image when the line mentioned `ip.`. Unreachable
            # today only because the `is_script` arm at `:1154` already refused above; written
            # as a refusal rather than left out so that building the evaluator leaves one site
            # to change.
            editor.refuse("javascript")
        elif not code.startswith("[Macro ") and "waitForUser" not in code:   # :1212
            rtn = self.interpreter.eval(code)                     # :1213
            if rtn is not None:                                   # :1214
                self.insert_text(rtn)                             # :1215

    def change_extension(self, ext):
        """changeExtension(String), Editor.java:1219-1225 — the title up to its first dot, plus `ext`.

        **`setTitle` and not `setWindowTitle`**, so `:280`'s `Menus.updateWindowMenuItem` does
        not run and the application's `Window` menu keeps the old name. ij1's asymmetry, and
        it is visible: `wins=` reads `getTitle()` and follows, while the menu entry does not.

        `indexOf(".")` is the **first** dot and not the last, so a title with a dot in the
        middle loses everything after it. `Interactive Interpreter` has none, which is why the
        `js` command makes `Interactive Interpreter.js` rather than replacing an extension.
        """
        title = self.get_title()                                  # :1220
        index = title.find(".")                                   # :1221
        if index > -1:                                            # :1222
            title = title[:index]                                 # :1223
        self.setWindowTitle(title + ext)                          # :1224
        self._sync_highlight_mode()

    def enter_interactive_mode(self):
        """enterInteractiveMode(), Editor.java:1227-1244 — a guard, a dialog, a banner, a flag.

        **It builds no interpreter**, which is what #578 found when it went to re-point this
        port's sentence at the thing that does: `:1228-1243` is an early return, a
        `GenericDialog` on long text, a message and two assignments. The interpreter arrives
        on the *Enter* key, in `run_macro`.

        **`:1231`'s dialog is unreachable from this row and is built anyway.** It fires only
        when the text area already holds more than 400 characters *and* the title starts with
        neither `Untitled` nor `Interactive Interpreter` — and the row opens an empty window
        under exactly that second name, so the guard is false twice over on the way in. It is
        reachable the other way: the `js` and `macro` commands re-enter this method on a window
        that has been typed into, and `change_extension` has by then renamed it to
        `Interactive Interpreter.js`, which still starts with `INTERACTIVE_NAME`. So the arm
        needs a window renamed by something else to fire, and `display:435` is the one method
        that does that — transcribed for `insert_text`'s reason, and asserted by a test that
        reaches it without a row.

        `:1241`'s `messageCount<=2` is why the *Type "help" for info.* tail appears on the
        first two entries of a window's life and not afterwards.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog

        if self.interactive_mode:                                 # :1228-1229
            return
        title = self.get_title()                                  # :1230
        if (self.ta is not None and len(self.ta.toPlainText()) > 400    # :1231
                and not (title.startswith("Untitled")
                         or title.startswith(editor.INTERACTIVE_NAME))):
            gd = GenericDialog("Enter Interactive Mode")          # :1232
            gd.add_message("Enter mode that supports interactive\n"
                           "editing and running of macros and scripts?")   # :1233
            gd.set_ok_label("Enter")                              # :1234
            gd.show_dialog()                                      # :1235
            if gd.was_canceled:                                   # :1236-1237
                return
        language = "JavaScript " if title.endswith(".js") else "Macro "   # :1239
        self.message_count += 1                                   # :1240
        help_tail = " Type \"help\" for info." if self.message_count <= 2 else ""   # :1241
        self.append("[" + language + "interactive mode." + help_tail + "]\n")   # :1242
        self.interactive_mode = True                              # :1243

    # -- the file, :442-470, :1315-1344 and :1361-1375 ----------------------
    def save(self):
        """save(), Editor.java:442-470 — the text area, line by line, through a `BufferedWriter`.

            if (path==null) { saveAs(); return; }
            File f = new File(path);
            if (f.exists() && !f.canWrite()) { IJ.showMessage("Editor", "..."); return; }
            String text = ta.getText();
            char[] chars = new char[text.length()];
            text.getChars(0, text.length(), chars, 0);
            try {
                BufferedReader br = new BufferedReader(new CharArrayReader(chars));
                BufferedWriter bw = new BufferedWriter(new FileWriter(path));
                while (true) {
                    String s = br.readLine();
                    if (s==null) break;
                    bw.write(s, 0, s.length());
                    bw.newLine();
                }
                bw.close();
                IJ.showStatus(text.length()+" chars saved to " + path);
                changes = false;
            } catch (IOException e) {}

        **The round trip through a `CharArrayReader` is what rewrites the line endings**, and
        it is the whole reason this method is not `write(text)`. ij1 copies the text into a
        char array, reads it back a line at a time with `BufferedReader.readLine` — which
        accepts `\\n`, `\\r` and `\\r\\n` and keeps none of them — and writes each line with
        `bw.newLine()`, which is the *platform's* separator. So **an editor's text is
        normalised to CRLF on this desktop whatever it held**, and a file with no final
        newline gains one. `ij1/text_window.read_lines` is the same `readLine` contract on the
        reading side and is reached here rather than respelt.

        **`IJ.showStatus` reports `text.length()`, which is the length before the rewrite**
        (`:464`), so the number on the status bar is the character count of the *text area* and
        not of the file — they differ by one per line on Windows, plus one for a missing final
        newline. ij1's, and it is the only observable this method has besides the bytes.

        **The `catch (IOException e) {}` is empty** (`:468-469`), so a failed write is silent
        and `changes` stays armed — the one signal a caller gets. Transcribed as a swallow
        with the flag left alone, because `changes` *is* ij1's report.

        `:448-451`'s write-protection check is `f.exists() && !f.canWrite()`, a
        `java.io.File.canWrite` whose Python counterpart is `os.access(path, os.W_OK)`; it
        reaches `IJ.showMessage("Editor", …)`, which `ij1/ij.py` records and logs.
        """
        from pyfiji.ij1 import text_window
        from pyfiji.ij1.ij import IJ

        if self.path is None:                                     # :443
            self.save_as()                                        # :444
            return                                                # :445
        file = pathlib.Path(self.path)                            # :447
        if file.exists() and not os.access(self.path, os.W_OK):   # :448
            IJ.show_message(                                      # :449
                "Editor",
                "Unable to save because file is write-protected. \n \n" + self.path)
            return                                                # :450
        text = self.get_text()                                    # :452
        try:                                                      # :456
            payload = "".join(                                    # :458-463
                line + os.linesep for line in text_window.read_lines(text))
            file.write_bytes(payload.encode(PLATFORM_CHARSET, errors="replace"))
            IJ.show_status(f"{len(text)} chars saved to {self.path}")      # :464
            self.changes = False                                  # :465
        except OSError:                                           # :466-467
            pass                                                  # and it is empty in ij1

    def save_as(self):
        """saveAs(), Editor.java:1315-1344 — **the default directory is chosen by the suffix**.

            String name1 = getTitle();
            if (name1.indexOf(".")==-1) name1 += ".txt";
            if (defaultDir!=null && name1.endsWith(".java")
                    && !defaultDir.startsWith(Menus.getPlugInsPath()))
                defaultDir = null;
            if (defaultDir==null)
                defaultDir = name1.endsWith(".txt")||name1.endsWith(".ijm")
                             ? Menus.getMacrosPath() : Menus.getPlugInsPath();
            SaveDialog sd = new SaveDialog("Save As...", defaultDir, name1, null);
            ...

        **`defaultDir` is a static of `ij1/editor.py` and this method writes it twice**:
        `:1320` can null it and `:1337`'s `setDefaultDirectory(dir)` puts the chooser's answer
        back, so where the *next* editor offers to save is decided by where this one did. The
        middle arm is the one worth reading: a window whose title ends `.java` and whose
        remembered directory is **not** under `plugins/` has that directory thrown away, so a
        plugin cannot be saved next to the last macro by accident.

        **`Menus.getPlugInsPath()` can be null and `String.startsWith(null)` throws.** That is
        ij1's, on an install with no plugins directory, and it is a `TypeError` here for the
        same three conjuncts. Transcribed rather than guarded: a guard would be this port
        inventing an arm, and `menus.plugins_path()` answers `None` only before
        `setup_plugins_and_macros_paths` has run.

        **The chooser is the four-argument constructor** (`:1327`), which is
        `save_dialog.SaveDialog.with_default_dir` and **not** the three-argument one — so it
        reads no `OpenDialog.getDefaultDirectory()`, writes none back, and puts no title on the
        status bar ahead of the dialog. Its extension argument is `null`, which is the only
        `SaveDialog` call in this tree that passes one.

        `:1340-1341`'s `Recorder.record("saveAs", "Text", path)` is not transcribed — no macro
        recorder — and `:1338-1339`'s `Prefs.set(DEFAULT_DIR, defaultDir)` has no counterpart
        either: `ij1/editor.DEFAULT_DIR_KEY` is declared and **not read**, which is that
        module's own ruling on all six of its preference names.
        """
        from pyfiji.ij1 import menus
        from pyfiji.ij1.save_dialog import SaveDialog

        name1 = self.get_title()                                  # :1316
        if "." not in name1:                                      # :1317
            name1 += ".txt"
        default_dir = editor.default_directory()                  # :1318, the static
        if (default_dir is not None and name1.endswith(".java")    # :1318
                and not default_dir.startswith(menus.plugins_path())):
            default_dir = None                                    # :1319
            editor.set_default_dir(None)
        if default_dir is None:                                   # :1321
            if name1.endswith(".txt") or name1.endswith(".ijm"):  # :1322
                default_dir = menus.macros_path()                 # :1323
            else:
                default_dir = menus.plugins_path()                # :1325
            editor.set_default_dir(default_dir)
        sd = SaveDialog.with_default_dir(                         # :1327
            "Save As...", default_dir, name1, None)
        name2 = sd.get_file_name()                                # :1328
        directory = sd.get_directory()                            # :1329
        if name2 is not None:                                     # :1330
            if name2.endswith(".java"):                           # :1331
                self.update_class_name(name1, name2)              # :1332
            self.path = directory + name2                         # :1333
            self.save()                                           # :1334
            self.changes = False                                  # :1335
            self.set_window_title(name2)                          # :1336
            editor.set_default_directory(directory)               # :1337
            # `:1338-1339` Prefs.set(DEFAULT_DIR, defaultDir) — see the docstring.
            from pyfiji.ij1 import recorder
            from pyfiji.ij1.ij import IJ
            if IJ.recording():                                    # :1340
                recorder.record("saveAs", "Text", self.path)      # :1341

    def update_class_name(self, old_name, new_name):
        """updateClassName(String,String), Editor.java:1361-1375 — **it edits the source.**

            if (newName.indexOf("_")<0)
                IJ.showMessage("Plugin Editor", "Plugins without an underscore ...");
            if (oldName.equals(newName) || !oldName.endsWith(".java") || !newName.endsWith(".java"))
                return;
            oldName = oldName.substring(0,oldName.length()-5);
            newName = newName.substring(0,newName.length()-5);
            String text1 = ta.getText();
            int index = text1.indexOf("public class "+oldName);
            if (index<0) return;
            String text2 = text1.substring(0,index+13)+newName
                           +text1.substring(index+13+oldName.length(),text1.length());
            ta.setText(text2);

        **The message box at `:1362-1364` is above the guard that returns**, so a file saved
        as `Foo.java` with no underscore gets the warning even when nothing is renamed — and a
        file saved as `Foo.txt` gets it too, because `saveAs:1331` only calls this when the
        *new* name ends `.java` and this method re-tests both. One warning, two guards, and
        they are in that order.

        **`index+13` is `"public class "`'s length spelled as a number** (`:1373`), twice in
        one expression. Kept as the literal it is with the string beside it, because a reader
        checking the arithmetic needs to see both; `CLASS_DECLARATION` below is the string and
        `len()` is where the 13 comes from here.

        Only the **first** `public class <old>` is renamed, and only if the text has one.
        """
        from pyfiji.ij1.ij import IJ

        if "_" not in new_name:                                   # :1362
            IJ.show_message(                                      # :1363-1364
                "Plugin Editor",
                "Plugins without an underscore in their name will not\n"
                "be automatically installed when ImageJ is restarted.")
        if (old_name == new_name or not old_name.endswith(".java")    # :1365
                or not new_name.endswith(".java")):
            return                                                # :1366
        old_name = old_name[:-5]                                  # :1367
        new_name = new_name[:-5]                                  # :1368
        text1 = self.get_text()                                   # :1369
        index = text1.find(CLASS_DECLARATION + old_name)          # :1370
        if index < 0:                                             # :1371
            return                                                # :1372
        head = index + len(CLASS_DECLARATION)                     # :1373, index+13
        text2 = text1[:head] + new_name + text1[head + len(old_name):]
        self.ta.setPlainText(text2)                               # :1374

    def get_font_size(self):
        """getFontSize(), Editor.java:1687-1689 — `sizes[fontSizeIndex]`.

        16 on every editor this port opens, because `fontSizeIndex` is the preference read
        `ij1/editor.py`'s docstring rules on and 6 is its default.
        """
        return editor.SIZES[self.font_size_index]                 # :1688

    def set_is_macro_window(self, mw):
        """setIsMacroWindow(boolean), Editor.java:1695-1697 — one assignment.

        `ij.plugin.MacroInstaller` is the caller and it is a named absence, so nothing here
        sets it. Transcribed because the field it writes is read by `runMacro:1152` and a
        reader of that arm needs to find the writer.
        """
        self.is_macro_window = mw                                 # :1696

    def file_changed(self):
        """fileChanged(), Editor.java:1804-1806 — `return changes`.

        ij1's callers are outside this class (`ij.plugin.frame.Functions`), and `changes` is
        false on every editor this port opens because the `TextListener` that would set it is
        not built. Named rather than dropped: a method that is constant *because a listener is
        missing* is a different thing from a method that is constant.
        """
        return self.changes                                       # :1805

    # -- the two PlugInFrame methods ij1 overrides, :1285-1313 --------------
    def window_activated(self):
        """windowActivated(WindowEvent), Editor.java:1285-1290 — **overrides `PlugInFrame`**.

            if (IJ.debugMode) IJ.log("Editor.windowActivated");
            WindowManager.setWindow(this);
            instance = this;

        The superclass makes the first of those two statements and this class adds the static.
        `super().window_activated()` rather than a second `set_window` call, so the two files
        cannot drift; ij1 repeats the statement because Java has no way not to.
        """
        # `:1286` — IJ.debugMode logging. `ij1/ij.py` has `debug_mode` and no editor logs it.
        super().window_activated()                                # :1287
        editor.set_instance(self)                                 # :1288

    def close(self):
        """close(), Editor.java:1292-1313 — **overrides `PlugInFrame`**, and its own javadoc says so.

        Twenty-two lines, of which this port reaches the second half. The first half is the
        save prompt:

            if (!getTitle().equals("Errors") && changes && !IJ.isMacro() && ij!=null
                    && !ij.quittingViaMacro()) { ... YesNoCancelDialog ... }

        and it is unreachable here for a reason that is **not** the absent dialog: `changes`
        is the second conjunct and it is false on every editor this port opens, because the
        `TextListener` that sets it (`textValueChanged:1061-1085`) is not built. So the arm is
        skipped by ij1's own condition rather than by a port decision — which is the
        distinction ADR 0018 §1 draws, and it is the opposite of `ij1/ij.py`'s `ij!=null`
        reading at `TextWindow.saveContents:350`, where the conjunct that decides is the one
        this port answers with the literal null. Two save prompts, two reasons they do not
        fire, and only one of them is about the missing form.

        `dispose()` and `WindowManager.removeWindow(this)` are `PlugInFrame.close`'s two
        statements, so `super().close()` makes them; the four that follow are this class's.
        """
        # `:1293-1302` — the save prompt. See the docstring: `changes` is false, so ij1's own
        # condition takes the no-prompt arm and the YesNoCancelDialog is not reached.
        self._closed = True
        theme.unsubscribe(self.apply_theme)
        super().close()                                           # :1305-1306
        editor.window_closed()                                    # :1307
        editor.set_instance(None)                                 # :1308
        self.changes = False                                      # :1309
        if self.function_finder is not None:                      # :1310-1311
            self.function_finder.close()
            self.function_finder = None

    # -- the bar and the font, declared rather than drawn --------------------
    def _add_menu_bar(self, options):
        """addMenuBar(int), Editor.java:188-260 — **declared, not built.**

        `ij1/editor.MENU_CENSUS` is the forty-five items and what each would need, and
        `ui/text_window._add_menu_bar` is the precedent with its reason: every item is an
        `actionPerformed` arm and `actionPerformed:843-958` is almost entirely below the seven
        mechanisms `ij1/editor.NOT_TRANSCRIBED` names. A bar of forty-five dead items is a stub
        that satisfies the eye, which is exactly what this repo's no-placeholder rule is about.

        **`options&MENU_BAR` decides whether the bar is attached at all** (`:243-244`), and the
        three menus above that line are built either way — ij1 constructs `fileMenu`,
        `editMenu` and the `MenuBar` and then only *maybe* calls `setMenuBar(mb)`. So an editor
        opened without the bit still has the menus as objects, which is what lets
        `create:323-324` add `Compile and Run` to a `fileMenu` nobody can click. That is why
        `self.menus` below is set by `create` for every window rather than guarded on the bit,
        and why the bit is recorded as its own field.

        `:250-251`'s `monospaced` CheckboxMenuItem reads `options&MONOSPACED` on top of
        the preference, which is the one place the fourth bit is read.
        """
        #: `:252` — whether `setMenuBar(mb)` was called. The three menus exist either way.
        self.menu_bar = (options & editor.MENU_BAR) != 0          # :243-244
        #: `:246-248` — the Font menu's checkbox, `Prefs.get(FONT_MONO, false)` ORed with the
        #: `MONOSPACED` bit. The preference is the default `ij1/editor.py` rules on.
        self.monospaced = (editor.DEFAULT_MONOSPACED_PREF
                           or (options & editor.MONOSPACED) != 0)   # :250-251

    def _set_font(self):
        """setFont(), Editor.java:1675-1677 — one face at one size, and both are defaults.

        ij1 picks the face in `getFontName:1679-1681` — `monospaced.getState()?"Monospaced":
        "SansSerif"` — and the size out of `sizes[fontSizeIndex]`; the checkbox is the
        preference this port reads as its default, so the face is `SansSerif` and the size is 16
        on every editor here. `ui/fonts.ij_font` is the same accessor
        `ui/text_window._set_font` uses.

        **Not `setFont(Font)` at `:1683-1685`**, which is a different method with the same name:
        that one is the public setter a caller hands a font to, and this one is the private
        no-argument `setFont()` the constructor and the Font menu call.
        """
        self.ta.setFont(ij_font(editor.SIZES[self.font_size_index]))
        if hasattr(self, "_line_number_area") and shiboken6.isValid(self._line_number_area):
            self._line_number_area._update_width()

    def position_window(self):
        """positionWindow(), Editor.java:262-277 — the arithmetic is `ij1/editor`'s.

        This method is the two `Dimension`s: `IJ.getScreenSize()`, which has no counterpart in
        `ij1/` because that package names no toolkit, and `getSize()`, which is the widget's
        own. `ij1/editor.position_window` is everything between, including the three statics
        the cascade walks.

        **`sizeHint()` and not `size()`**, because ij1 calls this after `pack()` (`:168-170`)
        and a Qt widget that has never been shown reports its layout's preferred size through
        the hint. `:265`'s `window.width==0` guard is therefore still live: a widget with no
        screen to ask returns a null size and this returns without moving anything.

        **`QGuiApplication.primaryScreen()` and not `QWidget.screen()`**, which is not a style
        preference. `QWidget.screen()` on a top-level widget that has never been shown asks the
        window handle this widget does not have, and in PySide6 6.x that is an access violation
        rather than a null — the interpreter dies with no traceback, which is the failure mode
        `tests/conftest.py`'s `app` fixture paragraph already warns about from the other end.
        `IJ.getScreenSize()` is `Toolkit.getDefaultToolkit().getScreenSize()`, a *display*
        fact and not a window's, so the primary screen is also the closer reading.
        """
        screen = QGuiApplication.primaryScreen()
        if screen is None:                                        # :263, IJ.getScreenSize()
            return
        available = screen.availableGeometry()
        hint = self.sizeHint()
        location = editor.position_window(
            (available.width(), available.height()),               # :263
            (hint.width(), hint.height()))                         # :264
        if location is not None:                                   # :265-266
            self.move(*location)                                   # :274

    # -- evaluateLine, print, clipboard & Info, :633-841 --------------------
    def evaluate_line(self):
        """`Editor.evaluateLine()`, `Editor.java:633-652` — run selection or current line."""
        from PySide6.QtGui import QTextCursor

        cursor = self.ta.textCursor()
        start = cursor.selectionStart()                           # :634
        end = cursor.selectionEnd()                               # :635
        if end > start:                                           # :636
            self.run_macro_text(False)                            # :637
            return
        text = self.get_text()                                    # :638
        if not text:
            return
        while start > 0:                                          # :639
            start -= 1                                            # :640
            if text[start] == "\n":                               # :641
                start += 1                                        # :642
                break
        n = len(text)
        while end < n:                                            # :644-648
            if text[end] == "\n":
                break
            end += 1
        cursor.setPosition(start)                                 # :649
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)  # :650
        self.ta.setTextCursor(cursor)
        self.run_macro_text(False)                                # :651

    def print_text(self):
        """`Editor.print()`, `Editor.java:654-665` — print text via Qt `QPrintDialog`/`QPrinter`."""
        from PySide6.QtGui import QPainter
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter

        from pyfiji.ij1.ij import IJ

        qprinter = QPrinter(QPrinter.PrinterMode.ScreenResolution)
        if not IJ.macro_running():
            dlg = QPrintDialog(qprinter, self)
            if dlg.exec() != QPrintDialog.DialogCode.Accepted:
                return
        painter = QPainter(qprinter)
        if painter.isActive():
            try:
                self.print_string(qprinter, painter, self.get_text())
            finally:
                painter.end()

    def print_string(self, qprinter, painter, text):
        """`Editor.printString(...)`, `Editor.java:667-720`."""
        font = ij_font(10)                                        # :686
        painter.setFont(font)                                     # :687
        fm = painter.fontMetrics()                                # :688
        font_height = fm.height()                                 # :689
        font_descent = fm.descent()                               # :690
        margin = 30                                               # :671-673
        page_rect = qprinter.pageLayout().paintRectPixels(qprinter.resolution())
        page_height = max(font_height + margin, int(page_rect.height()) - margin)  # :685
        cur_height = margin                                       # :691
        for line in text.splitlines():                            # :694
            detabbed = editor.detab_line(line)                    # :696
            if (cur_height + font_height) > page_height:          # :697
                qprinter.newPage()                                # :702
                painter.setFont(font)                             # :704
                cur_height = margin                               # :705
            cur_height += font_height                             # :707
            painter.drawText(margin, cur_height - font_descent, detabbed)  # :709

    def copy(self):
        """`Editor.copy()`, `Editor.java:757-767`."""
        from pyfiji.ij1 import clipboard

        cursor = self.ta.textCursor()
        s = cursor.selectedText().replace("\u2029", "\n")         # :759
        clipboard.copy_text(s)                                    # :762-763
        return True                                               # :764

    def cut(self):
        """`Editor.cut()`, `Editor.java:769-777`."""
        if self.copy():                                           # :770
            cursor = self.ta.textCursor()
            if cursor.hasSelection():                             # :771-773
                cursor.removeSelectedText()
                self.ta.setTextCursor(cursor)

    def paste(self):
        """`Editor.paste()`, `Editor.java:795-811`."""
        from pyfiji.ij1 import clipboard

        s = clipboard.paste_text()                                # :801
        cursor = self.ta.textCursor()
        cursor.insertText(s)                                      # :807
        self.ta.setTextCursor(cursor)
        self.check_for_curly_quotes = True                        # :810

    def copy_to_info(self):
        """`Editor.copyToInfo()`, `Editor.java:827-841`."""
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                         # :828
        if imp is None:                                           # :829
            IJ.no_image()                                         # :830
            return                                                # :831
        text = self._selected_or_all_text()                       # :833-839
        imp.set_property("Info", text)                            # :840
