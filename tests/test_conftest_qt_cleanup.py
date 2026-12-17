"""`conftest._flush_leaked_qt_widgets`: the per-module Qt drain (w54-1).

`DeferredDelete` over thousands of accumulated top-level widgets is quadratic, so the
suite drains each module's leaked `MainWindow`s as the module ends instead of all at
`pytest_unconfigure`. These tests pin what that drain must do and what it must leave.
"""
import time

import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

import conftest

from pyfiji.ui import command_thread, open_dialog
from pyfiji.ui.main_window import MainWindow


def _is_gone(window) -> bool:
    return not shiboken6.isValid(window)


def test_flush_drains_leaked_main_windows_and_preserves_marshal(app):
    windows = [MainWindow() for _ in range(3)]
    before_marshal = command_thread.marshal()
    top_levels = app.topLevelWidgets()
    assert all(w in top_levels for w in windows)

    conftest._flush_leaked_qt_widgets(app, clear_marshal=False)

    remaining = app.topLevelWidgets()
    assert not any(w in remaining for w in windows if shiboken6.isValid(w))
    assert all(_is_gone(w) for w in windows)
    assert shiboken6.isValid(before_marshal)
    assert command_thread.marshal() is before_marshal


def test_flush_clears_ui_parent_without_clearing_connected_to(app):
    win = MainWindow()
    connected_before = open_dialog._connected_to
    assert connected_before is not None
    assert open_dialog._parent is win

    conftest._flush_leaked_qt_widgets(app, clear_marshal=False)

    assert open_dialog._parent is None
    assert open_dialog._connected_to is connected_before
    assert _is_gone(win)


def test_incremental_cleanup_scales_linearly(app):
    windows = []
    start = time.perf_counter()
    for _ in range(4):
        batch = [MainWindow() for _ in range(10)]
        windows.extend(batch)
        conftest._flush_leaked_qt_widgets(app, clear_marshal=False)
    elapsed = time.perf_counter() - start

    assert len(windows) == 40
    assert all(_is_gone(w) for w in windows)
    assert elapsed < 4.0, f"40 MainWindows took {elapsed:.2f} s to build and flush incrementally"
