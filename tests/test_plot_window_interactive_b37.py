"""Tests for Brief B37-1: PlotWindow interactive controls, menus, live plot, and Qt panel."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import (
    analyzer,
    clipboard,
    generic_dialog,
    image_plus,
    macro,
    macro_builtins_fit_plot,
    plot as plot_mod,
    plot_window,
    prefs,
    results_table,
    roi as roi_mod,
    roi_manager,
    save_dialog,
    text_panel,
    text_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _get_qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    if not hasattr(app, "image_windows"):
        app.image_windows = []
    return app


@pytest.fixture(autouse=True)
def _isolate_b37_state():
    saved_pw_show = plot_window.show_listener
    saved_pw_copy = plot_window.copy_text_listener
    saved_imp_show = image_plus.show_listener
    saved_tw_show = text_window.show_listener
    saved_sd_show = save_dialog.show_listener
    saved_gd_show = generic_dialog.show_listener
    saved_clip = clipboard.system_clipboard
    saved_text_clip = clipboard._text_clipboard
    saved_rt = analyzer.get_results_table()
    saved_auto_live = prefs.auto_live_plots
    saved_rm = roi_manager.instance

    plot_window.show_listener = None
    plot_window.copy_text_listener = None
    image_plus.show_listener = None
    text_window.show_listener = None
    save_dialog.show_listener = None
    generic_dialog.show_listener = None
    clipboard.system_clipboard = None
    clipboard._text_clipboard = None
    prefs.auto_live_plots = False
    plot_window.reset()
    macro.reset()
    macro_builtins_fit_plot.reset_statics()
    IJ.logs.clear()
    IJ.statuses.clear()
    WindowManager.reset()
    roi_manager.instance = None

    created_windows: list[plot_window.PlotWindow] = []
    created_widgets = []
    try:
        yield {"windows": created_windows, "widgets": created_widgets}
    finally:
        for w in created_widgets:
            try:
                if getattr(w, "live_button", None) is not None:
                    w.live_button.blockSignals(True)
                w.cleanup()
                w.close()
            except Exception:
                pass
        for pw in created_windows:
            try:
                pw.close()
            except Exception:
                pass
        app = QApplication.instance()
        if app is not None:
            app.processEvents()

        plot_window.show_listener = saved_pw_show
        plot_window.copy_text_listener = saved_pw_copy
        image_plus.show_listener = saved_imp_show
        text_window.show_listener = saved_tw_show
        save_dialog.show_listener = saved_sd_show
        generic_dialog.show_listener = saved_gd_show
        clipboard.system_clipboard = saved_clip
        clipboard._text_clipboard = saved_text_clip
        analyzer.set_results_table(saved_rt)
        prefs.auto_live_plots = saved_auto_live
        roi_manager.instance = saved_rm
        plot_window.reset()
        macro.reset()
        macro_builtins_fit_plot.reset_statics()
        IJ.logs.clear()
        IJ.statuses.clear()
        WindowManager.reset()


def _make_sample_plot(title: str = "Demo", with_second: bool = False):
    p = plot_mod.Plot(title, "X axis", "Y axis", [0.0, 1.0, 2.0, 3.0], [1.0, 3.0, 5.0, 7.0])
    if with_second:
        p.set_color((255, 0, 0))
        p.add_points([0.0, 1.0, 2.0, 3.0], [2.0, 4.0, 6.0, 8.0], None, plot_mod.LINE, "Series2")
    return p


def test_not_transcribed_retired_and_no_pyside6_in_ij1():
    assert plot_window.NOT_TRANSCRIBED == {}
    assert not hasattr(plot_window.PlotWindow, "_refuse_buttons")

    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "from pyfiji.ij1 import plot, plot_window\n"
        "p = plot.Plot('Headless', 'X', 'Y', [0.0, 1.0], [2.0, 4.0])\n"
        "pw = plot_window.PlotWindow(p)\n"
        "txt = pw.copy_to_clipboard()\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "assert plot_window.NOT_TRANSCRIBED == {}\n"
        "print('OK', repr(txt))\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip().startswith("OK ")


def test_show_listener_and_image_plus_contract(_isolate_b37_state):
    p1 = _make_sample_plot("ViaImagePlus")
    seen_imp = []
    image_plus.show_listener = lambda imp: (
        seen_imp.append(imp),
        WindowManager.add_image(imp),
        WindowManager.set_current_image(imp),
        "imp-win",
    )[-1]

    pw1 = plot_window.open_window(p1)
    _isolate_b37_state["windows"].append(pw1)
    assert seen_imp == [pw1.imp]
    assert pw1.imp.win == "imp-win"

    # Now install plot_window.show_listener with image_plus.show_listener unset
    image_plus.show_listener = None
    seen_pw = []
    plot_window.show_listener = lambda win: (seen_pw.append(win), "pw-ui")[-1]
    p2 = _make_sample_plot("ViaPlotListener")
    pw2 = plot_window.open_window(p2)
    _isolate_b37_state["windows"].append(pw2)
    assert seen_pw == [pw2]
    assert pw2.ui_window == "pw-ui"
    assert WindowManager.current_image is pw2.imp

    # Both listeners installed: preserves image_plus.show_listener contract + invokes show_listener
    seen_imp.clear()
    seen_pw.clear()
    image_plus.show_listener = lambda imp: (
        seen_imp.append(imp),
        WindowManager.add_image(imp),
        WindowManager.set_current_image(imp),
        "imp-win-2",
    )[-1]
    p3 = _make_sample_plot("BothListeners")
    pw3 = plot_window.open_window(p3)
    _isolate_b37_state["windows"].append(pw3)
    assert seen_imp == [pw3.imp]
    assert seen_pw == [pw3]
    assert pw3.imp.win == "imp-win-2"
    assert pw3.ui_window == "pw-ui"


def test_list_values_delegation_and_text_window(_isolate_b37_state):
    shown_tables = []

    class _StubTextWindow:
        def __init__(self, title, headings, lines, width, height):
            self.title = title
            self.headings = headings
            self.lines = lines
            self.width = width
            self.height = height
            self.tp = text_panel.TextPanel()

        def get_text_panel(self):
            return self.tp

        def set_column_headings(self, headings):
            self.tp.set_column_headings(headings)

        def update_display(self):
            pass

        def scroll_to_top(self):
            pass

        def to_front(self):
            pass

    def _tw_listener(title, headings, lines, width, height):
        tw = _StubTextWindow(title, headings, lines, width, height)
        shown_tables.append(tw)
        return tw

    text_window.show_listener = _tw_listener

    pw = plot_window.PlotWindow(_make_sample_plot("ListTest", with_second=True))
    _isolate_b37_state["windows"].append(pw)

    rt_labeled = pw.action_performed(" List ")
    assert rt_labeled is not None
    assert rt_labeled.get_headings() == ["X_axis", "Y_axis", "Series2"]
    assert rt_labeled.get_value("Series2", 2) == pytest.approx(6.0)
    assert len(shown_tables) == 1
    assert shown_tables[0].title == "Plot Values"

    rt_simple = pw.data_menu_action("List (Simple Headings)")
    assert rt_simple.get_headings() == ["X0", "Y0", "Y1"]

    # Stub plot with explicit get_results_table(writeFirstXColumn)
    class _StubPlot:
        plot_maker = None

        def __init__(self):
            self.calls = []
            self._imp = ImagePlus("stub", np.zeros((16, 16), dtype=np.uint8))

        def get_image_plus(self):
            return self._imp

        def get_results_table(self, write_first_x):
            self.calls.append(write_first_x)
            rt = results_table.ResultsTable()
            rt.set_value("X", 0, 10.0)
            rt.set_value("Y", 0, 20.0)
            return rt

    stub = _StubPlot()
    pw_stub = plot_window.PlotWindow(stub)
    rt_stub = pw_stub.list_values()
    assert stub.calls == [True]
    assert rt_stub.get_value("Y", 0) == pytest.approx(20.0)


def test_save_as_text_explicit_dialog_and_cancel(_isolate_b37_state, tmp_path):
    pw = plot_window.PlotWindow(_make_sample_plot("SaveTest", with_second=True))
    _isolate_b37_state["windows"].append(pw)

    out_path = tmp_path / "plot_values.txt"
    saved = pw.save_as_text(out_path)
    assert saved == str(out_path)
    content = out_path.read_text(encoding="utf-8")
    assert "X_axis\tY_axis\tSeries2" in content
    assert "0\t1\t2" in content
    assert "3\t7\t8" in content

    # Via SaveDialog (cancel -> False)
    save_dialog.show_listener = lambda _t, _d, _n: None
    assert pw.save_as_text() is False

    # Via SaveDialog (accept -> path)
    dlg_path = tmp_path / "dialog_saved.txt"
    save_dialog.show_listener = lambda _t, _d, _n: (str(tmp_path) + os.sep, "dialog_saved.txt")
    res = pw.data_menu_action("Save Data...")
    assert res == str(dlg_path)
    assert dlg_path.exists()

    # Empty plot -> False
    empty_pw = plot_window.PlotWindow(plot_mod.Plot("Empty", "X", "Y"))
    assert empty_pw.save_as_text(tmp_path / "none.txt") is False


def test_copy_to_clipboard_first_and_all(_isolate_b37_state):
    copied_events = []
    plot_window.copy_text_listener = copied_events.append

    pw = plot_window.PlotWindow(_make_sample_plot("CopyTest", with_second=True))
    _isolate_b37_state["windows"].append(pw)

    t1 = pw.data_menu_action("Copy 1st Data Set")
    assert t1 == "0\t1\n1\t3\n2\t5\n3\t7\n"
    assert pw.last_copied_text == t1
    assert clipboard.paste_text() == t1
    assert copied_events[-1] == t1

    t_all = pw.data_menu_action("Copy All Data")
    assert t_all.splitlines()[0] == "X_axis\tY_axis\tSeries2"
    assert t_all.splitlines()[1] == "0\t1\t2"
    assert t_all.splitlines()[4] == "3\t7\t8"
    assert clipboard.paste_text() == t_all

    # save_x_values = False omits X column on 1st dataset
    plot_window.save_x_values = False
    t_no_x = pw.copy_to_clipboard(all_data=False)
    assert t_no_x == "1\n3\n5\n7\n"


def test_live_toggle_and_update_live_plot(_isolate_b37_state):
    src_imp = ImagePlus("src", np.zeros((4, 4), dtype=np.uint8))
    counter = {"n": 0}

    class _Maker:
        def get_source_image(self):
            return src_imp

        def get_plot(self):
            counter["n"] += 1
            n = counter["n"]
            return plot_mod.Plot("LivePlot", "X", "Y", [0.0, 1.0], [float(n), float(n + 10)])

    # Plot without PlotMaker refuses live toggle cleanly
    no_maker_pw = plot_window.PlotWindow(_make_sample_plot("NoMaker"))
    assert no_maker_pw.button_labels() == (" List ", "Data >>", "More \u00bb")
    assert no_maker_pw.toggle_live() is False

    p = plot_mod.Plot("LivePlot", "X", "Y", [0.0, 1.0], [0.0, 1.0])
    p.set_plot_maker(_Maker())
    pw = plot_window.PlotWindow(p)
    _isolate_b37_state["windows"].append(pw)

    assert pw.button_labels() == (" List ", "Data >>", "More \u00bb", "Live")
    states = []
    pw.live_state_listener = states.append

    assert pw.action_performed("Live") is True
    assert pw.live_plot is True
    assert states[-1] is True
    assert pw._live_plot_listener in image_plus.get_listeners()
    assert pw._live_plot_listener in roi_mod.get_roi_listeners()

    # ROI change triggers automatic live refresh
    src_imp.set_roi(roi_mod.Roi(0, 0, 2, 2))
    assert counter["n"] == 1
    assert pw.get_y_values()[0] == pytest.approx(1.0)

    # Direct update_live_plot() refreshes again
    assert pw.update_live_plot() is True
    assert counter["n"] == 2
    assert pw.get_y_values()[0] == pytest.approx(2.0)

    # Toggle OFF detaches listeners
    assert pw.toggle_live() is False
    assert pw.live_plot is False
    assert states[-1] is False
    assert pw._live_plot_listener is None


def test_data_menu_actions_table_plot_fit_and_manager(_isolate_b37_state):
    pw = plot_window.PlotWindow(_make_sample_plot("Base"))
    _isolate_b37_state["windows"].append(pw)

    # Add from Table...
    rt = results_table.ResultsTable()
    for i, (xv, yv) in enumerate([(0.0, 10.0), (1.0, 12.0), (2.0, 14.0)]):
        rt.set_value("T_X", i, xv)
        rt.set_value("T_Y", i, yv)
    idx_tbl = pw.data_menu_action(
        "Add from Table...",
        table=rt,
        x_column="T_X",
        y_column="T_Y",
        color="green",
        shape="circle",
    )
    assert idx_tbl == 1
    assert pw.plot.all_plot_objects[1].label == "T_Y"

    # Add from Plot...
    other = plot_mod.Plot("Other", "X", "Y", [0.0, 2.0], [5.0, 9.0])
    idx_other = pw.data_menu_action("Add from Plot...", plot=other, index=0)
    assert idx_other == 2

    # Add Fit...
    cf = pw.data_menu_action("Add Fit...", data_index=0, fit_type="Straight Line", color="red")
    assert cf.get_params()[:2] == pytest.approx([1.0, 2.0], abs=1e-4)
    assert len(pw.plot.all_plot_objects) == 4

    # Add from Manager (with polyline ROI + empty-manager guard)
    assert pw.data_menu_action("Add from Manager") is False
    rm = roi_manager.RoiManager()
    roi_manager.instance = rm
    src = ImagePlus("img", np.arange(64, dtype=np.uint8).reshape(8, 8))
    rm.add_roi(roi_mod.Roi(0, 0, 7, 1, type=roi_mod.LINE, xs=(0, 7), ys=(0, 0)))
    added = pw.data_menu_action("Add from Manager", imp=src)
    assert added == 1
    assert len(pw.plot.all_plot_objects) == 5


def test_more_menu_actions_and_high_res_guard(_isolate_b37_state, tmp_path):
    pw = plot_window.PlotWindow(_make_sample_plot("MoreTest"))
    _isolate_b37_state["windows"].append(pw)

    # Set Range..., Previous Range, Reset Range, Set Range to Fit All
    assert pw.more_menu_action("Set Range...", limits=(0.0, 10.0, -5.0, 25.0)) is True
    assert pw.plot.get_limits() == [0.0, 10.0, -5.0, 25.0]
    assert pw.more_menu_action("Previous Range") is True
    assert pw.plot.get_limits() != [0.0, 10.0, -5.0, 25.0]
    assert pw.more_menu_action("Set Range to Fit All") is True
    assert pw.more_menu_action("Reset Range") is True

    # Zoom to Selection
    pw.imp.set_roi(roi_mod.Roi(100, 50, 120, 80))
    assert pw.more_menu_action("Zoom to Selection") is True
    z_lim = pw.plot.get_limits()
    assert z_lim[1] > z_lim[0] and z_lim[3] > z_lim[2]

    # Use Template, Axis Options..., Legend..., Style..., Reset Format
    tpl = plot_mod.Plot("Tpl", "Time", "Amp", [0.0, 1.0], [0.0, 1.0])
    assert pw.more_menu_action("Use Template", template=tpl, flags=plot_mod.COPY_LABELS) is True
    assert pw.plot.get_label("x") == "Time"
    assert pw.more_menu_action("Axis Options...", x_label="Sec", y_label="mV", font_size=12) is True
    assert pw.plot.get_label("x") == "Sec"
    assert pw.more_menu_action("Legend...", labels="Curve1", options="top-right") is True
    assert pw.plot.pp.legend is not None
    assert pw.more_menu_action("Style...", index=0, style="blue, yellow, 2, circle") is True
    assert "Circle" in pw.plot.get_plot_object_style(0)
    assert pw.more_menu_action("Reset Format") is True

    # Save Plot...
    img_path = tmp_path / "saved_plot.tif"
    assert pw.more_menu_action("Save Plot...", path=img_path) == str(img_path)
    assert img_path.exists()

    # Stack Statistics
    stats = pw.more_menu_action("Stack Statistics")
    assert stats is not None and stats.pixel_count > 0

    # Freeze Plot
    assert pw.more_menu_action("Freeze Plot") is True
    assert pw.plot.is_frozen() is True
    assert pw.more_menu_action("Freeze Plot") is False
    assert pw.plot.is_frozen() is False

    # High-Resolution Plot... preserves #18 refusal on real Plot
    with pytest.raises(NotTranscribed):
        pw.more_menu_action("High-Resolution Plot...", scale=2.0)

    # And delegates directly to plot.make_high_resolution when present
    hi_calls = []
    pw.plot.make_high_resolution = lambda title, scale, aa, show: hi_calls.append(
        (title, scale, aa, show)
    ) or "hi-imp"
    assert pw.more_menu_action("High-Resolution Plot...", title="Hi", scale=3.0) == "hi-imp"
    assert hi_calls == [("Hi", 3.0, True, True)]

    # Data-forwarding arms and action_performed menu dispatch
    assert pw.more_menu_action("List Values") is not None
    assert "0\t" in pw.more_menu_action("Copy 1st Data Set")
    assert "Series2" not in pw.more_menu_action("Copy All Data")
    assert pw.more_menu_action("Save Data...", path=tmp_path / "via_more.txt") == str(
        tmp_path / "via_more.txt"
    )
    assert pw.action_performed("Data >>") == plot_window.DATA_MENU_ITEMS
    assert pw.action_performed("More \u00bb") == plot_window.MORE_MENU_ITEMS
    assert pw.action_performed("More \u00bb", cmd="Freeze Plot", frozen=True) is True
    assert pw.action_performed("More \u00bb", cmd="Freeze Plot", frozen=False) is False

    # Plot Defaults... dispatches "Plots..." via executer.do_command
    from pyfiji.ij1 import executer as exec_mod

    dispatched = []
    orig_do_cmd = exec_mod.do_command
    exec_mod.do_command = lambda label, imp=None: dispatched.append(label)
    try:
        assert pw.more_menu_action("Plot Defaults...") is True
        assert dispatched == ["Plots..."]
    finally:
        exec_mod.do_command = orig_do_cmd

    # auto_close closes window after copy/list/save
    plot_window.set_auto_close(True)
    pw.imp.win = pw
    pw.copy_to_clipboard()
    assert pw.imp.win is None


def test_ui_plot_window_widget_and_install(_isolate_b37_state, monkeypatch):
    from pyfiji.ui import plot_window as ui_pw

    class _FakeClipboard:
        def __init__(self) -> None:
            self._text = ""

        def setText(self, text: str) -> None:
            self._text = text

        def text(self) -> str:
            return self._text

    fake_clip = _FakeClipboard()
    monkeypatch.setattr(QGuiApplication, "clipboard", staticmethod(lambda: fake_clip))

    app = _get_qapp()
    src_imp = ImagePlus("ui_src", np.full((4, 4), 3, dtype=np.uint8))

    class _UiMaker:
        def get_source_image(self):
            return src_imp

        def get_plot(self):
            return plot_mod.Plot("UiLive", "X", "Y", [0.0, 1.0], [5.0, 9.0])

    ui_pw.install()
    assert plot_window.show_listener is not None

    p = _make_sample_plot("UiPlot")
    p.set_plot_maker(_UiMaker())
    pw = plot_window.open_window(p)
    _isolate_b37_state["windows"].append(pw)
    widget = pw.ui_window
    assert isinstance(widget, ui_pw.PlotWindowWidget)
    _isolate_b37_state["widgets"].append(widget)

    assert [b.text() for b in widget.buttons] == [" List ", "Data >>", "More \u00bb", "Live"]

    # Copy via Data menu action -> Qt clipboard updated
    widget._data_actions["Copy 1st Data Set"].trigger()
    app.processEvents()
    assert "0\t1\n" in fake_clip.text()

    # Coordinate readout & status label update
    coord = widget.update_coordinates(100, 100)
    assert coord.startswith("X=")
    assert widget.status_label.text() == coord
    widget.show_status("Custom Tooltip")
    assert widget.status_label.text() == "Custom Tooltip"
    assert widget.update_coordinates(100, 100) == "Custom Tooltip"
    widget.show_status(None)
    assert widget.update_coordinates(100, 100).startswith("X=")

    # Live button click toggles bold + red styling
    widget.live_button.click()
    app.processEvents()
    assert pw.live_plot is True
    assert widget.live_button.font().bold() is True
    assert "red" in widget.live_button.styleSheet()

    # Freeze Plot action updates checkable menu state
    widget._more_actions["Freeze Plot"].trigger()
    widget._sync_menu_states()
    assert pw.plot.is_frozen() is True
    assert widget._more_actions["Freeze Plot"].isChecked() is True
    assert widget._more_actions["Set Range..."].isEnabled() is False

    # Uninstall clears seams cleanly
    ui_pw.uninstall()
    assert plot_window.show_listener is None
    assert plot_window.copy_text_listener is None
