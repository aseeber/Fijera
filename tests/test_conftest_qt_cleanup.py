"""`conftest._flush_leaked_qt_widgets`: the per-module Qt drain (w54-1).

`DeferredDelete` over thousands of accumulated top-level widgets is quadratic, so the
suite drains each module's leaked `MainWindow`s as the module ends instead of all at
`pytest_unconfigure`. These tests pin what that drain must do and what it must leave.
"""
import time
import weakref

import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

import conftest

from pyfiji.ij1 import menus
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


def test_flush_preserves_ij1_listener_functions_and_submodules(app):
    import types

    from pyfiji.ij1 import (
        executer,
        histogram_window,
        image_canvas,
        image_plus,
        orthogonal_views,
        roi,
    )

    win = MainWindow()
    conftest._flush_leaked_qt_widgets(app, clear_marshal=False)

    assert _is_gone(win)
    assert callable(executer.add_command_listener)
    assert callable(executer.remove_command_listener)
    assert callable(image_plus.add_image_listener)
    assert callable(image_plus.remove_image_listener)
    assert callable(roi.add_roi_listener)
    assert callable(roi.remove_roi_listener)
    assert callable(histogram_window.add_image_listener)
    assert isinstance(image_canvas.awt_listener, types.ModuleType)
    assert isinstance(orthogonal_views.awt_listener, types.ModuleType)


def _plant_unreachable_bound_method_cycle():
    """Make a MainWindow reachable only through a cycle holding a bound method on it."""

    class Holder:
        pass

    win = MainWindow()
    holder = Holder()
    holder.callback = win.show  # bound method on the MainWindow
    holder.self_ref = holder
    win.holder = holder  # MainWindow <-> Holder cycle
    return weakref.ref(win)


def test_flush_collects_cyclic_bound_method_garbage(app):
    win_ref = _plant_unreachable_bound_method_cycle()
    win = win_ref()
    assert win is not None
    top_levels = app.topLevelWidgets()
    assert win in top_levels
    del win, top_levels
    # `menus._menu_bar_peer` is an unrelated strong global (not a `*_listener`, so the
    # flush leaves it until the next MainWindow replaces it); drop it so the cycle is
    # the only thing keeping the window's Python wrapper alive.
    # (Assigned, not monkeypatched: monkeypatch would hold the window as the "old" value.)
    menus._menu_bar_peer = None

    conftest._flush_leaked_qt_widgets(app, clear_marshal=False)

    assert win_ref() is None


def test_flush_collects_cyclic_garbage_despite_prior_refs_and_cascading_delete(app):
    """Regress non-alphabetical CLI order: prior peer/parent refs and 2-hop DeferredDelete."""
    from PySide6.QtCore import QObject

    from pyfiji.ui import crash_log

    before_marshal = command_thread.marshal()
    prior_ref = _plant_unreachable_bound_method_cycle()
    prior = prior_ref()
    assert prior is not None
    crash_log.set_parent(prior)
    del prior

    win_ref = _plant_unreachable_bound_method_cycle()
    win = win_ref()
    assert win is not None
    connected_before = open_dialog._connected_to
    # Simulate a widget whose deleteLater() is triggered by a prior object's destruction
    # (completing on the second DeferredDelete pass rather than the first).
    relay = QObject()
    relay.destroyed.connect(win.deleteLater)
    relay.deleteLater()
    # Keep cyclic reference to win; do NOT clear menus._menu_bar_peer manually.
    del win, relay

    conftest._flush_leaked_qt_widgets(app, clear_marshal=False)

    assert prior_ref() is None
    assert win_ref() is None
    assert command_thread.marshal() is before_marshal
    assert open_dialog._connected_to is connected_before


def test_incremental_cleanup_scales_linearly(app):
    windows = []
    flush_elapsed = 0.0
    for _ in range(4):
        batch = [MainWindow() for _ in range(10)]
        windows.extend(batch)
        t0 = time.perf_counter()
        conftest._flush_leaked_qt_widgets(app, clear_marshal=False)
        flush_elapsed += time.perf_counter() - t0

    assert len(windows) == 40
    assert all(_is_gone(w) for w in windows)
    assert flush_elapsed < 8.0, f"flushing 40 MainWindows incrementally took {flush_elapsed:.2f} s"
