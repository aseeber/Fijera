"""Offscreen Qt UI Shiboken/Marshal/timer hardening regression tests (Wave 1D)."""
from __future__ import annotations

import threading

import numpy as np
import pytest
import shiboken6
from PySide6.QtCore import QEvent
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QWidget

from pyfiji.ij1 import (
    generic_dialog as ij1_gd,
    histogram_plot as ij1_hp,
    histogram_window as ij1_hw,
    plot as ij1_plot,
    plot_window as ij1_pw,
    yes_no_cancel_dialog as ij1_ync,
)
from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
from pyfiji.ui import (
    directory_chooser,
    generic_dialog,
    histogram_window,
    main_window,
    memory_monitor,
    open_dialog,
    plot_window,
    printer_qt,
    save_dialog,
    theme,
    yes_no_cancel_dialog,
)
from pyfiji.ui.command_thread import marshal

pytestmark = pytest.mark.qt


def test_generic_dialog_install_does_not_double_connect(app, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []

    def _fake_modal(dlg):
        calls.append(dlg)
        return 0

    monkeypatch.setattr(generic_dialog, "run_modal", _fake_modal)
    parent = QWidget()
    try:
        generic_dialog.install(parent)
        generic_dialog.install(parent)
        generic_dialog.install(parent)

        gd = ij1_gd.GenericDialog("Dedup Test")
        gd.add_numeric_field("X:", 1.0, 0)
        gd.layout(generic_dialog.measurer())
        box = {"done": threading.Event()}
        marshal().dialog.emit((gd, box))
        assert box["done"].is_set()
        assert len(calls) == 1
    finally:
        shiboken6.delete(parent)


def test_dialog_and_print_seams_tolerate_deleted_parent(app, monkeypatch: pytest.MonkeyPatch) -> None:
    deleted = QWidget()
    shiboken6.delete(deleted)
    assert not shiboken6.isValid(deleted)

    seen_parents: list[object] = []

    # 1. directory_chooser
    monkeypatch.setattr(
        directory_chooser,
        "run_choose",
        lambda parent, title, directory: (seen_parents.append(parent), "")[1],
    )
    directory_chooser.install(deleted)
    box_dc = {"done": threading.Event(), "picked": None}
    directory_chooser._open(("Title", "", box_dc))
    assert box_dc["done"].is_set()
    assert seen_parents[-1] is None

    # 2. open_dialog
    monkeypatch.setattr(
        open_dialog,
        "run_open",
        lambda parent, title, directory, fname: (seen_parents.append(parent), "")[1],
    )
    open_dialog.install(deleted)
    box_od = {"done": threading.Event(), "picked": None}
    open_dialog._open(("Open", "", "", box_od))
    assert box_od["done"].is_set()
    assert seen_parents[-1] is None

    # 3. save_dialog
    monkeypatch.setattr(
        save_dialog,
        "run_save",
        lambda parent, title, directory, fname: (seen_parents.append(parent), "")[1],
    )
    save_dialog.install(deleted)
    box_sd = {"done": threading.Event(), "picked": None}
    save_dialog._save(("Save", "", "", box_sd))
    assert box_sd["done"].is_set()
    assert seen_parents[-1] is None

    # 4. yes_no_cancel_dialog
    monkeypatch.setattr(yes_no_cancel_dialog, "run_modal", lambda dlg: seen_parents.append(dlg.parent()))
    yes_no_cancel_dialog.install(deleted)
    d_model = ij1_ync.YesNoCancelDialog(None, "Title", "Prompt")
    box_ync = {"done": threading.Event()}
    yes_no_cancel_dialog._open((d_model, box_ync))
    assert box_ync["done"].is_set()
    assert seen_parents[-1] is None

    # 5. printer_qt
    monkeypatch.setattr(
        printer_qt,
        "show_print_dialog_and_paint",
        lambda imp, *, parent=None, macro_running=False: (seen_parents.append(parent), False)[1],
    )
    printer_qt.install(deleted)
    imp = ImagePlus("p", ArrayPlanes(np.zeros((1, 1, 1, 4, 4), dtype=np.uint8)))
    box_pr = {"done": threading.Event(), "printed": False, "error": None}
    printer_qt._on_requested((imp, False, box_pr))
    assert box_pr["done"].is_set()
    assert box_pr["error"] is None
    assert seen_parents[-1] is None


def test_main_window_close_event_disconnects_all_nine_marshal_signals(app) -> None:
    mw = main_window.MainWindow()
    assert len(mw._marshal_connections) == 9

    mw.marshal.status.emit("before-close")
    assert mw.status_bar.label.text() == "before-close"

    mw.closeEvent(QCloseEvent())
    assert mw._marshal_disconnected is True
    assert mw._marshal_connections == []

    # Emitting after closeEvent must not deliver to the closed MainWindow
    mw.marshal.status.emit("after-close")
    assert mw.status_bar.label.text() == "before-close"
    # Idempotent second closeEvent
    mw.closeEvent(QCloseEvent())
    shiboken6.delete(mw)


def test_memory_monitor_histogram_and_plot_shiboken_and_timer_guards(app) -> None:
    # 1. MemoryMonitorWindow: closeEvent stops timer & marks done; deleted _tick is safe
    mm = memory_monitor.MemoryMonitorWindow()
    mm._timer.start()
    assert mm._timer.isActive()
    mm.closeEvent(QCloseEvent())
    assert mm.monitor.done is True
    assert not mm._timer.isActive()
    shiboken6.delete(mm)
    # Invoking _tick or showEvent after deletion must not raise RuntimeError
    mm._tick()
    mm.showEvent(QEvent(QEvent.Type.Show))

    # 2. HistogramWindow: live button & theme guards after C++ deletion
    imp = ImagePlus("h", ArrayPlanes(np.arange(16, dtype=np.uint8).reshape(1, 1, 1, 4, 4)))
    hplot = ij1_hp.HistogramPlot()
    hplot.draw(imp, 256, 0.0, 255.0, 0)
    hw_model = ij1_hw.HistogramWindow.of_plot(hplot, imp)
    hw_win = histogram_window.HistogramWindow(None, hw_model)
    hw_win.closeEvent(QCloseEvent())
    shiboken6.delete(hw_win)
    hw_win._update_live_button(True)
    hw_win.apply_theme(theme.current_theme())

    # 3. PlotWindowWidget: live/status/theme guards after C++ deletion
    p_obj = ij1_plot.Plot("P", "X", "Y")
    p_obj.add_points([0.0, 1.0], [0.0, 1.0], None, ij1_plot.LINE)
    p_obj.draw()
    pw_model = ij1_pw.PlotWindow(p_obj)
    pw_widget = plot_window.PlotWindowWidget(pw_model)
    pw_widget.closeEvent(QCloseEvent())
    shiboken6.delete(pw_widget)
    pw_widget._update_live_button(True)
    pw_widget._set_status_text("x")
    pw_widget.apply_theme(theme.current_theme())
