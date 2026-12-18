"""Live theme.subscribe hooks, shiboken6.isValid guards, and CommandFinder navigation."""
from __future__ import annotations

import inspect
import sys
import types

import numpy as np
import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor, QKeyEvent, QKeySequence, QPalette
from PySide6.QtWidgets import QApplication, QLabel

from pyfiji.ij1 import (
    command_finder as ij1_cf,
    generic_dialog as ij1_gd,
    image_plus as ij1_ip,
    macro,
    menus,
    plot as ij1_plot,
    plot_window as ij1_pw,
    prefs,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import (
    command_thread,
    generic_dialog as ui_gd,
    plot_window as ui_pw,
    theme,
)
from pyfiji.ui.command_finder import CommandFinderWindow
from pyfiji.ui.image_window import ImageWindow
from pyfiji.ui.main_window import MainWindow
from pyfiji.ui.status_bar import StatusBar


def _rgb(color: QColor) -> tuple[int, int, int]:
    return (color.red(), color.green(), color.blue())


def _drain_deferred_deletes(qapp: QApplication) -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    qapp.processEvents()


def _send_key(target, key: int, modifiers: Qt.KeyboardModifiers = Qt.NoModifier) -> None:
    event = QKeyEvent(QEvent.KeyPress, key, modifiers)
    QApplication.sendEvent(target, event)


@pytest.fixture
def qapp():
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    if not hasattr(inst, "image_windows"):
        inst.image_windows = []
    return inst


@pytest.fixture(autouse=True)
def _isolate_ui_state(qapp):
    saved_pw_show = ij1_pw.show_listener
    saved_pw_copy = ij1_pw.copy_text_listener
    saved_imp_show = ij1_ip.show_listener
    saved_gd_show = ij1_gd.show_listener
    saved_gd_measurer = ij1_gd.measurer
    saved_gd_parent = ui_gd._parent
    saved_marshal = command_thread._marshal
    saved_menu_peer = menus._menu_bar_peer
    saved_peered_bar = menus._peered_bar

    command_thread._marshal = None
    macro.reset()
    WindowManager.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    yield
    ij1_pw.show_listener = saved_pw_show
    ij1_pw.copy_text_listener = saved_pw_copy
    ij1_ip.show_listener = saved_imp_show
    ij1_gd.show_listener = saved_gd_show
    ij1_gd.measurer = saved_gd_measurer
    ui_gd._parent = saved_gd_parent
    command_thread._marshal = saved_marshal
    menus.set_menu_bar_peer(saved_menu_peer, saved_peered_bar)
    macro.reset()
    WindowManager.reset()
    ij1_pw.reset()
    prefs.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    _drain_deferred_deletes(qapp)


def _sample_plot_with_maker(title: str = "LiveThemePlot") -> ij1_plot.Plot:
    src_imp = ImagePlus("src", np.zeros((8, 8), dtype=np.uint8))

    class _Maker:
        def get_source_image(self):
            return src_imp

        def get_plot(self):
            return ij1_plot.Plot(title, "X", "Y", [0.0, 1.0], [1.0, 2.0])

    plot = ij1_plot.Plot(title, "X", "Y", [0.0, 1.0, 2.0], [2.0, 4.0, 6.0])
    plot.set_plot_maker(_Maker())
    return plot


def test_plot_window_widget_live_theme_standalone_and_attached(qapp):
    # Standalone PlotWindowWidget (with Live button)
    pw_standalone = ij1_pw.PlotWindow(_sample_plot_with_maker("Standalone"))
    widget = ui_pw.PlotWindowWidget(pw_standalone)
    try:
        assert f"rgb{theme.LIGHT_THEME.plot_status_bg}" in widget.status_label.styleSheet()
        assert widget.live_button is not None
        assert widget.live_button.styleSheet() == theme.LIGHT_THEME.live_inactive_css

        theme.apply_theme("dark", qapp)
        assert f"rgb{theme.DARK_THEME.plot_status_bg}" in widget.status_label.styleSheet()
        assert f"rgb{theme.DARK_THEME.plot_status_fg}" in widget.status_label.styleSheet()
        assert widget.live_button.styleSheet() == theme.DARK_THEME.live_inactive_css

        widget._update_live_button(True)
        assert widget.live_button.styleSheet() == theme.DARK_THEME.live_active_css

        theme.apply_theme("light", qapp)
        assert f"rgb{theme.LIGHT_THEME.plot_status_bg}" in widget.status_label.styleSheet()
        assert widget.live_button.styleSheet() == theme.LIGHT_THEME.live_active_css
    finally:
        widget.cleanup()
        widget.close()
        widget.deleteLater()

    # Attached to an existing ImageWindow via ui.plot_window.install()
    ui_pw.install()
    attached_plot = _sample_plot_with_maker("Attached")
    host_imp = attached_plot.get_image_plus()
    host_win = ImageWindow(qapp, host_imp)
    host_imp.win = host_win
    pw_attached = ij1_pw.PlotWindow(attached_plot)
    panel = ij1_pw.show_listener(pw_attached)
    try:
        assert isinstance(panel, ui_pw.PlotWindowWidget)
        assert panel in host_win.selectors

        theme.apply_theme("dark", qapp)
        assert f"rgb{theme.DARK_THEME.image_window_bg}" in host_win.styleSheet()
        assert f"rgb{theme.DARK_THEME.plot_status_bg}" in panel.status_label.styleSheet()
        assert panel.live_button.styleSheet() == theme.DARK_THEME.live_inactive_css

        theme.apply_theme("light", qapp)
        assert f"rgb{theme.LIGHT_THEME.image_window_bg}" in host_win.styleSheet()
        assert f"rgb{theme.LIGHT_THEME.plot_status_bg}" in panel.status_label.styleSheet()
    finally:
        panel.cleanup()
        host_win.close()
        host_win.deleteLater()


def test_ij1_dialog_colored_messages_follow_live_theme(qapp, monkeypatch):
    ui_gd.install(None)
    raw_black = (0, 0, 0)
    raw_navy = (20, 40, 120)
    observed: dict[str, tuple[int, int, int]] = {}

    def fake_run_modal(dlg):
        labels = [
            w for w in dlg.findChildren(QLabel)
            if w.text() in ("Black msg", "Navy msg")
        ]
        by_text = {w.text(): w for w in labels}
        observed["light_black"] = _rgb(by_text["Black msg"].palette().color(QPalette.WindowText))
        observed["light_navy"] = _rgb(by_text["Navy msg"].palette().color(QPalette.WindowText))

        theme.apply_theme("dark", qapp)
        observed["dark_black"] = _rgb(by_text["Black msg"].palette().color(QPalette.WindowText))
        observed["dark_navy"] = _rgb(by_text["Navy msg"].palette().color(QPalette.WindowText))

        theme.apply_theme("light", qapp)
        observed["reverted_black"] = _rgb(by_text["Black msg"].palette().color(QPalette.WindowText))
        dlg._ok_clicked()
        dlg.deleteLater()
        return 1

    monkeypatch.setattr(ui_gd, "run_modal", fake_run_modal)

    gd = ij1_gd.GenericDialog("Color Theme Dialog")
    gd.add_string_field("Field:", "Value", 16)
    gd.add_message("Black msg", color=raw_black)
    gd.add_message("Navy msg", color=raw_navy)
    gd.show_dialog()

    assert observed["light_black"] == theme.map_dialog_label_color(raw_black, theme.LIGHT_THEME)
    assert observed["light_navy"] == theme.map_dialog_label_color(raw_navy, theme.LIGHT_THEME)
    assert observed["dark_black"] == theme.map_dialog_label_color(raw_black, theme.DARK_THEME)
    assert observed["dark_navy"] == theme.map_dialog_label_color(raw_navy, theme.DARK_THEME)
    assert observed["reverted_black"] == observed["light_black"]


def test_status_bar_live_theme_updates_directly(qapp):
    bar = StatusBar()
    try:
        assert _rgb(bar.label.palette().color(QPalette.WindowText)) == theme.LIGHT_THEME.status_text
        assert _rgb(bar.search.palette().color(QPalette.Base)) == theme.LIGHT_THEME.search_bg
        assert _rgb(bar.task.palette().color(QPalette.Highlight)) == theme.LIGHT_THEME.task_fg

        theme.apply_theme("dark", qapp)
        assert _rgb(bar.label.palette().color(QPalette.WindowText)) == theme.DARK_THEME.status_text
        assert _rgb(bar.search.palette().color(QPalette.Base)) == theme.DARK_THEME.search_bg
        assert _rgb(bar.task.palette().color(QPalette.Highlight)) == theme.DARK_THEME.task_fg

        theme.apply_theme("light", qapp)
        assert _rgb(bar.label.palette().color(QPalette.WindowText)) == theme.LIGHT_THEME.status_text
    finally:
        bar.close()
        bar.deleteLater()


def _reset_mainwindow_hooks() -> None:
    """Clear module-level ij1/ui listeners installed by MainWindow.__init__."""
    for attr in list(vars(IJ)):
        if attr.endswith("_listener") and not attr.startswith(("add_", "remove_")):
            val = getattr(IJ, attr, None)
            if val is not None and not isinstance(val, (types.ModuleType, type)):
                setattr(IJ, attr, None)
    for mod_name, mod in list(sys.modules.items()):
        if mod is None:
            continue
        if mod_name.startswith("pyfiji.ij1."):
            for attr in list(vars(mod)):
                if (
                    not attr.endswith("_listener")
                    or attr.startswith(("add_", "remove_"))
                    or attr == "awt_listener"
                ):
                    continue
                val = getattr(mod, attr, None)
                if val is None or isinstance(val, (types.ModuleType, type)):
                    continue
                if inspect.isfunction(val) and getattr(val, "__module__", "").startswith(
                    "pyfiji.ij1."
                ):
                    continue
                setattr(mod, attr, None)
        elif mod_name.startswith("pyfiji.ui.") and hasattr(mod, "_parent"):
            mod._parent = None
    WindowManager.reset()


def test_deleted_widgets_survive_live_theme_switches_via_isvalid_guards(qapp):
    try:
        pw_model = ij1_pw.PlotWindow(_sample_plot_with_maker("GuardPlot"))
        pw_widget = ui_pw.PlotWindowWidget(pw_model)

        imp = ImagePlus("GuardImg", np.zeros((16, 16), dtype=np.uint8))
        img_win = ImageWindow(qapp, imp)

        plot_win = ui_pw.PlotWindow(qapp, ij1_pw.PlotWindow(_sample_plot_with_maker("GuardPlotWin")))

        bar = StatusBar()

        gd = ij1_gd.GenericDialog("GuardDialog")
        gd.add_string_field("Field:", "Value", 16)
        gd.add_message("Colored", color=(0, 0, 0))
        gd._add_buttons()
        gd.layout(ui_gd.measurer())
        dlg = ui_gd.Ij1Dialog(gd)

        main = MainWindow()

        victims = [pw_widget, plot_win, img_win, bar, dlg, main]
        for w in victims:
            if hasattr(w, "cleanup"):
                w.cleanup()
            w.close()
            w.deleteLater()

        _drain_deferred_deletes(qapp)
        assert all(not shiboken6.isValid(w) for w in victims)

        # Calling apply_theme directly on dead wrappers AND broadcasting via theme.apply_theme
        # must silently return without raising RuntimeError.
        for w in victims:
            w.apply_theme(theme.DARK_THEME)
        theme.apply_theme("dark", qapp)
        theme.apply_theme("light", qapp)
    finally:
        _reset_mainwindow_hooks()


def test_command_finder_navigation_and_feedback(qapp, monkeypatch):
    win = CommandFinderWindow()
    try:
        assert win.windowTitle() == "Command Finder"
        assert win.width() == 640
        assert win.match_label.text() == f"{win.row_count()} command(s)"

        win.search("8-bit")
        assert win.row_count() == 3
        assert win.match_label.text() == "3 command(s)"
        assert win.table.currentRow() == 0

        # Down wraps 0 -> 1 -> 2 -> 0 starting from prompt
        _send_key(win.prompt, Qt.Key_Down)
        assert win.table.currentRow() == 1
        assert win.focusWidget() is win.table
        _send_key(win.table, Qt.Key_Down)
        assert win.table.currentRow() == 2
        _send_key(win.table, Qt.Key_Down)
        assert win.table.currentRow() == 0

        # Up wraps 0 -> 2 -> 1 -> 0
        _send_key(win.table, Qt.Key_Up)
        assert win.table.currentRow() == 2
        _send_key(win.table, Qt.Key_Up)
        assert win.table.currentRow() == 1

        # Backspace / Delete from table returns focus to prompt
        _send_key(win.table, Qt.Key_Backspace)
        assert win.focusWidget() is win.prompt
        _send_key(win.prompt, Qt.Key_Up)
        assert win.table.currentRow() == 0
        assert win.focusWidget() is win.table
        _send_key(win.table, Qt.Key_Delete)
        assert win.focusWidget() is win.prompt

        # Return / Enter executes the selected command
        ran: list[str] = []
        monkeypatch.setattr(ij1_cf, "run_command", lambda cmd: ran.append(cmd) or None)
        _send_key(win.prompt, Qt.Key_Down)
        expected_row1 = win.table.item(1, 0).text()
        _send_key(win.table, Qt.Key_Return)
        _send_key(win.prompt, Qt.Key_Enter)
        assert ran == [expected_row1, expected_row1]

        # Zero-match feedback keeps row_count == 0 and tolerates Up/Down
        win.search("zznosuchcommandzz")
        assert win.row_count() == 0
        assert win.match_label.text() == "No matching commands"
        _send_key(win.prompt, Qt.Key_Down)
        _send_key(win.prompt, Qt.Key_Up)
        assert win.table.currentRow() == -1

        # Escape and Ctrl+W trigger close(), and QShortcut is registered
        assert (
            win._close_shortcut.key().toString(QKeySequence.SequenceFormat.PortableText)
            == "Ctrl+W"
        )
        assert win._close_shortcut.context() == Qt.WidgetWithChildrenShortcut
        closes: list[str] = []
        orig_close = win.close
        monkeypatch.setattr(win, "close", lambda: (closes.append("closed"), orig_close())[-1])
        _send_key(win.prompt, Qt.Key_Escape)
        _send_key(win.table, Qt.Key_W, Qt.ControlModifier)
        assert len(closes) == 2
    finally:
        win.close()
        win.deleteLater()
