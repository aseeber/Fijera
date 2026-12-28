"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.text``.

Exposes ``TextWindow`` and ``TextPanel`` delegating to ``pyfiji.ij1.text_window`` and
``pyfiji.ij1.text_panel`` without importing ``PySide6``. When no Qt listener is installed
(headless mode), ``TextWindow`` maintains an in-memory ``TextPanel`` registered with
``WindowManager`` so Jython scripts creating, reading, appending, or closing text/results
windows work cleanly headlessly.
"""
from __future__ import annotations

import os
from typing import Any

from ij._wrap import _Wrapper, unwrap, wrap_results_table
from pyfiji.ij1 import (
    text_panel as _ij1_tp,
    text_window as _ij1_tw,
    window_manager as _ij1_wm,
)


class TextPanel(_Wrapper):
    """camelCase facade over ``pyfiji.ij1.text_panel.TextPanel``."""

    def __init__(self, title: str | _ij1_tp.TextPanel | None = None) -> None:
        if isinstance(title, _ij1_tp.TextPanel):
            super().__init__(title)
        else:
            super().__init__(_ij1_tp.TextPanel(title))

    def append(self, text: str) -> None:
        self._inner.append(str(text))

    def appendLine(self, text: str) -> None:
        self._inner.append_line(str(text))

    def clear(self) -> None:
        self._inner.clear()

    def getText(self) -> str:
        return str(self._inner.get_text())

    def getLine(self, index: int) -> str:
        return str(self._inner.get_line(int(index)))

    def getLineCount(self) -> int:
        return int(self._inner.get_line_count())

    def getColumnHeadings(self) -> str:
        return str(self._inner.get_column_headings())

    def setColumnHeadings(self, labels: str) -> None:
        self._inner.set_column_headings(str(labels))

    def getResultsTable(self):
        return wrap_results_table(self._inner.get_results_table())

    def setResultsTable(self, rt: Any) -> None:
        self._inner.set_results_table(unwrap(rt))

    def saveAs(self, path: str | os.PathLike[str]) -> bool:
        return bool(self._inner.save_as(os.fspath(path)))

    def setTitle(self, title: str) -> None:
        self._inner.set_title(str(title))


class _HeadlessTextWindow:
    """Display-free backing frame for ``ij.text.TextWindow`` when Qt is absent."""

    def __init__(
        self,
        title: str,
        headings: str,
        lines: list[str] | None,
        width: int,
        height: int,
    ) -> None:
        self.title = str(title)
        self.width = int(width)
        self.height = int(height)
        self.panel = _ij1_tp.TextPanel(self.title)
        self.panel.set_column_headings(headings)
        if lines:
            self.panel.append_list(lines)
        self.closed = False
        _ij1_wm.WindowManager.add_window(self)

    def get_title(self) -> str:
        return self.title

    def set_title(self, title: str) -> None:
        self.title = str(title)
        self.panel.set_title(self.title)

    def get_text_panel(self) -> _ij1_tp.TextPanel:
        return self.panel

    def get_results_table(self):
        return self.panel.get_results_table()

    def append(self, text: str) -> None:
        self.panel.append(str(text))

    def set_column_headings(self, headings: str) -> None:
        self.panel.set_column_headings(str(headings))

    def update_display(self) -> None:
        return None

    def scroll_to_top(self) -> None:
        return None

    def to_front(self) -> None:
        return None

    def close(self, show_dialog: bool = False) -> None:
        if not self.closed:
            self.closed = True
            _ij1_wm.WindowManager.remove_window(self)
            self.panel.flush()


class TextWindow(_Wrapper):
    """camelCase facade over ``ij.text.TextWindow`` / ``pyfiji.ij1.text_window``."""

    def __init__(self, *args: Any) -> None:
        if len(args) == 1 and not isinstance(args[0], (str, os.PathLike)):
            super().__init__(unwrap(args[0]))
            return

        if len(args) == 3:
            path, width, height = args
            path_str = os.fspath(path)
            if _ij1_tw.file_show_listener is not None:
                win = _ij1_tw.open_file_window(path_str, int(width), int(height))
            else:
                name = os.path.basename(path_str)
                win = _HeadlessTextWindow(name, "", None, int(width), int(height))
                if os.path.isfile(path_str):
                    with open(path_str, encoding="utf-8", errors="replace") as fh:
                        lines = _ij1_tw.read_lines(fh.read())
                    _ij1_tw.load(win.panel, lines)
            super().__init__(win)
            return

        if len(args) == 4:
            title, data, width, height = args
            if _ij1_tw.show_listener is not None:
                win = _ij1_tw.open_text_window(str(title), str(data), int(width), int(height))
            else:
                lines = list(_ij1_tp.append_rows(str(data))) if data else None
                win = _HeadlessTextWindow(str(title), "", lines, int(width), int(height))
            super().__init__(win)
            return

        if len(args) == 5:
            title, headings, data, width, height = args
            if isinstance(data, str):
                if _ij1_tw.show_listener is not None:
                    win = _ij1_tw.open_string_window(
                        str(title), str(headings), data, int(width), int(height)
                    )
                else:
                    lines = list(_ij1_tp.append_rows(data)) if data else None
                    win = _HeadlessTextWindow(
                        str(title), str(headings), lines, int(width), int(height)
                    )
            else:
                line_list = list(data) if data is not None else None
                if _ij1_tw.show_listener is not None:
                    win = _ij1_tw.open_window(
                        str(title), str(headings), line_list, int(width), int(height)
                    )
                else:
                    win = _HeadlessTextWindow(
                        str(title), str(headings), line_list, int(width), int(height)
                    )
            super().__init__(win)
            return

        raise TypeError(
            "TextWindow takes (path, width, height), (title, data, width, height), "
            f"or (title, headings, data, width, height); got {len(args)} arguments"
        )

    def getTextPanel(self) -> TextPanel:
        tp = self._inner.get_text_panel()
        return TextPanel._from_inner(tp)

    def getTitle(self) -> str:
        if hasattr(self._inner, "get_title"):
            return str(self._inner.get_title())
        return str(getattr(self._inner, "title", ""))

    def append(self, text: str) -> None:
        if hasattr(self._inner, "append"):
            self._inner.append(str(text))
        else:
            self._inner.get_text_panel().append(str(text))

    def rename(self, new_title: str) -> None:
        if hasattr(self._inner, "set_title"):
            self._inner.set_title(str(new_title))
        else:
            _ij1_tw.rename(self._inner, str(new_title))

    def getResultsTable(self):
        return wrap_results_table(self._inner.get_text_panel().get_results_table())

    def close(self, showDialog: bool = False) -> None:
        if hasattr(self._inner, "close"):
            self._inner.close(showDialog)

    def __repr__(self) -> str:
        return f"ij.TextWindow({self.getTitle()!r})"


__all__ = ["TextPanel", "TextWindow"]
