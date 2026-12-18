"""The desktop `Log` window, the `IJ.error` dialog queue and the Dark theming of `TextWindow`
and `Ij1HtmlDialog`.

Pure-offline and offscreen-safe. No widget is ever shown: `_force_log_ui` stands in for a
visible main window and `_error_presenter` stands in for the modal dialog.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt

from pyfiji.ij1 import html_dialog
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import theme
from pyfiji.ui.html_dialog import Ij1HtmlDialog
from pyfiji.ui.main_window import MAX_ERROR_DIALOGS, MainWindow
from pyfiji.ui.text_window import TextWindow


def _log_lines(win):
    return [str(win.text_panel.get_line(i)) for i in range(win.text_panel.get_line_count())]


@pytest.fixture
def mw(app):
    """An unshown `MainWindow`, with the window registry and theme restored afterwards."""
    prev_front = WindowManager.front_window
    window = MainWindow()
    try:
        yield window
    finally:
        try:
            log = WindowManager.get_window("Log")
            if log is not None:
                log.close(show_dialog=False)
            other = WindowManager.get_window("Other")
            if other is not None:
                other.close(show_dialog=False)
        except Exception:
            pass
        window._log_window = None
        window.close()
        window.deleteLater()
        theme.reset_theme(app)
        if prev_front is not None:
            try:
                WindowManager.set_window(prev_front)
            except Exception:
                pass
        app.processEvents()


def test_bare_main_window_stays_inert_on_log(mw, app, capsys):
    seen = []
    mw._error_presenter = lambda title, message: seen.append((title, message))
    mw._log("quiet line")
    mw._log("<<error>> Tool: bad input")
    app.processEvents()

    assert mw._log_window is None
    assert WindowManager.get_window("Log") is None
    err = capsys.readouterr().err
    assert "quiet line" in err and "<<error>> Tool: bad input" in err
    assert seen == []


def test_log_window_creation_front_preservation_append_and_reopen(mw, app):
    mw._force_log_ui = True
    other = TextWindow("Other", "", ["x"], 300, 200)
    WindowManager.set_window(other)
    assert WindowManager.front_window is other

    mw._log("first line")
    win = mw._log_window
    assert win is not None and win.get_title() == "Log"
    assert not win.isVisible()
    assert win.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert WindowManager.front_window is other

    mw._log("second\nthird")
    assert mw._log_window is win
    assert win.text_panel.get_line_count() == 3
    assert _log_lines(win) == ["first line", "second", "third"]

    win.close(show_dialog=False)
    assert WindowManager.get_window("Log") is None
    mw._log("reopened")
    reopened = mw._log_window
    assert reopened is not None and reopened is not win
    assert WindowManager.get_window("Log") is reopened
    assert "reopened" in _log_lines(reopened)

    # An externally opened `Log` is adopted, not duplicated.
    reopened.close(show_dialog=False)
    external = TextWindow("Log", "", ["ext"], 300, 200)
    mw._log_window = None
    mw._log("adopted")
    assert mw._log_window is external
    assert "adopted" in _log_lines(external)
    external.close(show_dialog=False)

    mw._log_window = external
    mw.close()
    assert mw._log_window is None


def test_error_lines_parse_queue_and_stay_apart_from_crash_log(mw, app):
    seen = []
    mw._force_log_ui = True
    mw._error_presenter = lambda title, message: seen.append((title, message))

    mw._log("<<error>> Threshold: 8-bit required")
    assert seen == []                       # queued on the event loop, never nested
    app.processEvents()
    assert seen == [("Threshold", "8-bit required")]

    seen.clear()
    mw._log("<<error>> plain error without separator")
    app.processEvents()
    assert seen == [("Fijera Error", "plain error without separator")]

    seen.clear()
    long_title = "A" * 65
    mw._log("<<error>> " + long_title + ": body")
    app.processEvents()
    assert seen == [("Fijera Error", long_title + ": body")]

    seen.clear()
    mw._log("Exception\n \nTraceback (most recent call last):\nValueError: boom")
    app.processEvents()
    assert seen == []


def test_error_dialog_flood_cap(mw, app):
    seen = []
    mw._force_log_ui = True
    mw._error_presenter = lambda title, message: seen.append((title, message))
    for i in range(MAX_ERROR_DIALOGS + 5):
        mw._log(f"<<error>> Flood: line {i}")
    app.processEvents()
    assert len(seen) == MAX_ERROR_DIALOGS == 20


def test_error_dialog_is_not_reentered(mw, app):
    seen = []
    depth = []

    def presenter(title, message):
        depth.append(1)
        assert len(depth) == 1
        seen.append((title, message))
        mw._log("<<error>> Nested: inner")
        app.processEvents()
        depth.pop()

    mw._force_log_ui = True
    mw._error_presenter = presenter
    mw._log("<<error>> Outer: first")
    app.processEvents()
    assert seen == [("Outer", "first")]
    app.processEvents()
    assert seen == [("Outer", "first")]


def test_text_window_and_html_dialog_follow_dark_and_light(app):
    tw = dlg = None
    try:
        theme.apply_theme("light", app)
        tw = TextWindow("Results", "Area", ["10"], 300, 200)
        dlg = Ij1HtmlDialog(html_dialog.HTMLDialog(
            "Help", "<html><body><a href='#top'>Hi</a></body></html>"))
        assert tw.table.styleSheet() == ""
        assert dlg.browser.document().defaultStyleSheet() == ""

        theme.apply_theme("dark", app)
        assert tw.table.styleSheet() != ""
        sheet = dlg.browser.document().defaultStyleSheet()
        assert sheet != "" and "#7ab8ff" in sheet

        theme.apply_theme("light", app)
        assert tw.table.styleSheet() == ""
        assert dlg.browser.document().defaultStyleSheet() == ""
    finally:
        theme.reset_theme(app)
        for w in (tw, dlg):
            if w is not None:
                try:
                    w.close(show_dialog=False) if isinstance(w, TextWindow) else w.close()
                except Exception:
                    pass
                w.deleteLater()
        app.processEvents()
