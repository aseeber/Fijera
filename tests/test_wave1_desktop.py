"""Regression tests for Wave 1 Track 1 (`desktop-fixes`).

Covers all six Track 1 deliverables cleanly offscreen (no visible GUI windows):
  1. `Image > Color > Show LUT` live crash fix (`NO_CHANGES` write-back guard).
  2. `TextWindow` menu bar (`File > Save As...`, `Edit > Copy`/`Select All`,
     `Results` actions) and `QTableWidget` `Ctrl+C` TSV clipboard copy.
  3. `RoiManager` standalone `Add Particles` via bundled `ij1/macros/AddParticles.txt`.
  4. Dark-mode fixes in `ij1/memory_monitor.py`, `ui/color_thresholder.py` (incl.
     active/empty `BandPlot`), and `ui/channel_arranger.py` (`theme.subscribe`).
  5. `FunctionFinderWindow` (`ui/function_finder.py`) wired into `MainWindow`
     with dark theme, search/insert/info, and thread-safe `CommandThread -> GUI`
     marshaling.
  6. Layer-A `PySide6` leak removal (`image_roi.py`, `roi.py` -> `QtPainter`
     `draw_image`, `draw_round_rect`, `fill_round_rect`).
"""
from __future__ import annotations

import pathlib
import threading

import numpy as np
import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QKeyEvent, QPainter
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import (
    analyzer,
    channel_arranger,
    color_thresholder,
    composite_image,
    editor,
    executer,
    function_finder,
    generic_dialog,
    histogram_window,
    image_plus,
    image_roi,
    lut_viewer,
    lut_window,
    macro,
    memory_monitor,
    menus,
    outside,
    plot_window,
    plugin_filter,
    plugin_filter_runner,
    prefs,
    recorder,
    roi as roi_mod,
    roi_manager,
    save_dialog,
    text_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import (
    channel_arranger as ui_channel_arranger,
    color_thresholder as ui_color_thresholder,
    function_finder as ui_function_finder,
    theme,
)
from pyfiji.ui.editor import Editor
from pyfiji.ui.function_finder import FunctionFinderWindow
from pyfiji.ui.main_window import MainWindow
from pyfiji.ui.painter import QtPainter
from pyfiji.ui.text_window import TextWindow


class _MemoryClipboard:
    """In-memory clipboard stand-in so native runs never clobber the OS clipboard."""

    def __init__(self) -> None:
        self._text = ""

    def setText(self, text: str) -> None:
        self._text = text

    def text(self) -> str:
        return self._text


def _drain_deferred_deletes(qapp: QApplication) -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    qapp.processEvents()


def _grab_rgb_set(widget) -> set[tuple[int, int, int]]:
    img = QImage(widget.size(), QImage.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    widget.render(img)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4
    )[:, : img.width(), 2::-1].copy()
    return {tuple(int(c) for c in v) for v in np.unique(arr.reshape(-1, 3), axis=0)}


def _run_on_worker(qapp: QApplication, fn):
    box: dict[str, object] = {}
    done = threading.Event()

    def _target():
        try:
            box["value"] = fn()
        except BaseException as exc:
            box["error"] = exc
        finally:
            done.set()

    worker = threading.Thread(target=_target, daemon=True)
    worker.start()
    while not done.wait(0.005):
        qapp.processEvents()
    worker.join(timeout=5.0)
    qapp.processEvents()
    if "error" in box:
        raise box["error"]  # type: ignore[misc]
    return box.get("value")


@pytest.fixture
def isolated_clipboard(app, monkeypatch):
    """Use Qt's offscreen clipboard offscreen, or an in-memory board on native desktops."""
    if QGuiApplication.platformName() == "offscreen":
        board = QGuiApplication.clipboard()
        board.setText("")
        yield board
        board.setText("")
        return
    board = _MemoryClipboard()
    monkeypatch.setattr(QGuiApplication, "clipboard", staticmethod(lambda: board))
    yield board


@pytest.fixture(autouse=True)
def _clean_wave1_state(app):
    saved_listeners = (
        lut_window.show_listener,
        text_window.show_listener,
        save_dialog.show_listener,
        generic_dialog.show_listener,
        generic_dialog.measurer,
        histogram_window.show_listener,
        plot_window.show_listener,
        image_plus.show_listener,
        function_finder.show_listener,
        memory_monitor.show_listener,
        memory_monitor.theme_colors_listener,
        color_thresholder.show_listener,
        channel_arranger.show_listener,
        editor.show_listener,
        roi_manager.show_listener,
    )
    saved_macros = menus._macros_path
    saved_handoffs = list(outside.HANDOFFS)

    WindowManager.reset()
    analyzer.reset_counter()
    IJ.set_text_panel(None)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    macro.reset()
    macro.set_options(None)
    recorder.recording = False
    memory_monitor.instance = None
    roi_manager.instance = None
    color_thresholder.reset_statics()
    theme.reset_theme(app, clear_snapshot=True)
    outside.HANDOFFS.clear()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                try:
                    win.close()
                except RuntimeError:
                    pass
        if memory_monitor.instance is not None and hasattr(memory_monitor.instance, "close"):
            memory_monitor.instance.close()
        (
            lut_window.show_listener,
            text_window.show_listener,
            save_dialog.show_listener,
            generic_dialog.show_listener,
            generic_dialog.measurer,
            histogram_window.show_listener,
            plot_window.show_listener,
            image_plus.show_listener,
            function_finder.show_listener,
            memory_monitor.show_listener,
            memory_monitor.theme_colors_listener,
            color_thresholder.show_listener,
            channel_arranger.show_listener,
            editor.show_listener,
            roi_manager.show_listener,
        ) = saved_listeners
        menus._macros_path = saved_macros
        outside.HANDOFFS[:] = saved_handoffs
        WindowManager.reset()
        analyzer.reset_counter()
        IJ.set_text_panel(None)
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.last_error_message = None
        macro.reset()
        macro.set_options(None)
        recorder.recording = False
        memory_monitor.instance = None
        roi_manager.instance = None
        color_thresholder.reset_statics()
        prefs.reset()
        theme.reset_theme(app, clear_snapshot=True)
        _drain_deferred_deletes(app)


# ===========================================================================
# 1. Image > Color > Show LUT live crash fix
# ===========================================================================


def test_show_lut_via_executer_does_not_crash_or_log_exception():
    """`Show LUT` returns `imp2` with `NO_CHANGES`; runner must not call `_write_back`."""
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    src = ImagePlus.from_array("sample.tif", arr, image_type=GRAY8)
    WindowManager.set_current_image(src)
    opened = []

    def _stand_in(win):
        opened.append(win.imp)
        WindowManager.set_current_image(win.imp)
        win.imp.win = win
        return win

    lut_window.show_listener = _stand_in
    executer.run("Show LUT")

    assert IJ.logs == [], f"Unexpected error logged: {IJ.logs}"
    assert src.changes is False
    np.testing.assert_array_equal(src.plane(), arr)
    assert len(opened) == 1
    assert opened[0].title == lut_viewer.IMAGE_TITLE
    assert opened[0].image_type == COLOR_RGB
    assert (opened[0].width, opened[0].height) == (326, 188)


def test_plugin_filter_runner_no_changes_never_writes_back_single_stack_or_masked():
    """A `NO_CHANGES` filter returning a non-Plane payload never crashes `_write_back`."""

    class _ReturningNoChangesFilter:
        def __init__(self, extra_flags: int = 0) -> None:
            self.extra_flags = extra_flags
            self.calls = 0

        def setup(self, arg, imp):
            return plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES | self.extra_flags

        def run(self, ip, *, roi=None, mask=None, snapshot=None):
            self.calls += 1
            return ImagePlus.from_array("aux", np.zeros((2, 2), dtype=np.uint8), image_type=GRAY8)

    # Single slice with oval ROI + SUPPORTS_MASKING
    single = ImagePlus.from_array("one.tif", np.full((8, 8), 42, dtype=np.uint8), image_type=GRAY8)
    single.roi = roi_mod.Roi(1, 1, 5, 5, type=roi_mod.OVAL)
    WindowManager.set_current_image(single)
    flt = _ReturningNoChangesFilter(plugin_filter.SUPPORTS_MASKING)
    plugin_filter_runner.PlugInFilterRunner(flt, "Probe", "")
    assert flt.calls == 1
    assert single.changes is False
    assert np.all(single.plane() == 42)

    # Multi-slice stack with DOES_STACKS
    stack_arr = np.full((1, 3, 1, 4, 4), 19, dtype=np.uint8)
    stack = ImagePlus("stk.tif", stack_arr, GRAY8)
    WindowManager.set_current_image(stack)
    flt_stack = _ReturningNoChangesFilter(plugin_filter.DOES_STACKS)
    plugin_filter_runner.PlugInFilterRunner(flt_stack, "ProbeStack", "")
    assert flt_stack.calls == 3
    assert stack.changes is False
    assert np.all(stack.plane(z=2) == 19)


# ===========================================================================
# 2. TextWindow menu bar & Ctrl+C TSV copy
# ===========================================================================


def test_text_window_menu_bar_composition_and_dark_theme(app):
    """Plain windows get File + Edit; Results windows also get the 6 built Results items."""
    plain = TextWindow("Log", "", ["hello", "world"], 400, 250)
    results = TextWindow("Results", " \tArea\tMean", ["1\t10\t20"], 400, 300)
    try:
        assert plain.menubar is not None
        assert [a.text() for a in plain.menubar.actions()] == ["File", "Edit"]
        assert set(plain._menu_actions) == {"Save As...", "Copy", "Select All"}

        assert results.menubar is not None
        assert [a.text() for a in results.menubar.actions()] == ["File", "Edit", "Results"]
        results_menu = results.menubar.actions()[2].menu()
        assert [a.text() for a in results_menu.actions()] == [
            "Clear Results",
            "Summarize",
            "Distribution...",
            "Set Measurements...",
            "Sort...",
            "Plot...",
        ]

        # Dark theme styles the menubar & table; Light clears both.
        theme.apply_theme("dark", app)
        assert "QMenuBar" in results.menubar.styleSheet()
        assert "QTableWidget" in results.table.styleSheet()
        theme.apply_theme("light", app)
        assert results.menubar.styleSheet() == ""
        assert results.table.styleSheet() == ""
    finally:
        plain.close()
        results.close()


def test_text_window_save_as_and_ctrl_c_tsv_clipboard_copy(app, tmp_path, isolated_clipboard):
    """`File > Save As...`, `Edit > Copy`, and `QTableWidget` `Ctrl+C` TSV copy all work."""
    out_file = tmp_path / "exported_results.tsv"
    save_dialog.show_listener = lambda title, directory, name: (
        str(tmp_path) + "/",
        out_file.name,
    )

    win = TextWindow(
        "Results",
        " \tArea\tMean",
        ["1\t10.0\t50.0", "2\t20.0\t60.0", "3\t30.0\t70.0"],
        420,
        300,
    )
    try:
        # 1. Ctrl+C with NO selection copies all rows + headings as TSV.
        ev_copy = QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier, "\x03")
        QApplication.sendEvent(win.table, ev_copy)
        assert isolated_clipboard.text() == (
            " \tArea\tMean\n"
            "1\t10.0\t50.0\n"
            "2\t20.0\t60.0\n"
            "3\t30.0\t70.0"
        )

        # 2. Ctrl+C with a subset of rows selected copies ONLY those rows as TSV (no headers).
        win.table.clearSelection()
        win.table.selectRow(0)
        win.table.selectRow(2)
        ev_copy2 = QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier, "\x03")
        QApplication.sendEvent(win.table, ev_copy2)
        assert isolated_clipboard.text() == "1\t10.0\t50.0\n3\t30.0\t70.0"

        # 3. Edit > Select All selects every row, then Edit > Copy copies full TSV with headers.
        win.table.clearSelection()
        win._menu_actions["Select All"].trigger()
        assert len({idx.row() for idx in win.table.selectionModel().selectedIndexes()}) == 3
        win._menu_actions["Copy"].trigger()
        assert isolated_clipboard.text() == (
            " \tArea\tMean\n"
            "1\t10.0\t50.0\n"
            "2\t20.0\t60.0\n"
            "3\t30.0\t70.0"
        )

        # 4. File > Save As... invokes TextPanel.save_as and writes the file to disk.
        win._menu_actions["Save As..."].trigger()
        assert out_file.is_file()
        written = out_file.read_text(encoding="utf-8")
        assert "Area\tMean" in written
        assert "20.0\t60.0" in written
    finally:
        win.close()


def test_text_window_results_menu_actions_end_to_end(app):
    """All 6 `Results` menu items execute cleanly against a real `ResultsTable`."""
    rt = ResultsTable()
    for val_x, val_y in ((3.0, 30.0), (1.0, 10.0), (2.0, 20.0)):
        rt.increment_counter()
        rt.add_value("X", val_x)
        rt.add_value("Y", val_y)

    opened_windows: list[TextWindow] = []

    def _tw_listener(title, headings, lines, width, height):
        w = TextWindow(title, headings, lines, width, height)
        opened_windows.append(w)
        return w

    text_window.show_listener = _tw_listener
    rt.show("Results")
    assert len(opened_windows) == 1
    win = opened_windows[0]

    try:
        generic_dialog.measurer = lambda: (lambda text: len(text) * 7)

        # 1. Sort... sorts by column X ascending (1, 2, 3) and updates the QTableWidget.
        def _sort_gd(gd):
            gd.was_canceled = False
            gd.was_oked = True
            gd.choice[0].selected = gd.choice[0].items.index("X")

        generic_dialog.show_listener = _sort_gd
        win._menu_actions["Sort..."].trigger()
        assert [rt.get_value("X", i) for i in range(3)] == [1.0, 2.0, 3.0]
        assert win.table.item(0, 1).text() == "1"
        assert win.table.item(2, 1).text() == "3"

        # 2. Plot... opens a Plot via plot_window / image_plus seams.
        plotted = []
        image_plus.show_listener = lambda imp: (plotted.append(imp), imp)[1]
        plot_window.show_listener = lambda pw: (plotted.append(pw), pw)[1]

        def _plot_gd(gd):
            gd.was_canceled = False
            gd.was_oked = True
            gd.choice[0].selected = gd.choice[0].items.index("X")
            gd.choice[1].selected = gd.choice[1].items.index("Y")

        generic_dialog.show_listener = _plot_gd
        win._menu_actions["Plot..."].trigger()
        assert plotted, "Plot... should create and show a plot"

        # 3. Distribution... opens a HistogramWindow via histogram_window.show_listener.
        hist_opened = []
        histogram_window.show_listener = lambda hw: (hist_opened.append(hw), hw)[1]

        def _dist_gd(gd):
            gd.was_canceled = False
            gd.was_oked = True
            gd.choice[0].selected = gd.choice[0].items.index("Y")

        generic_dialog.show_listener = _dist_gd
        win._menu_actions["Distribution..."].trigger()
        assert hist_opened, "Distribution... should open a distribution histogram"

        # 4. Set Measurements... opens the Set Measurements GenericDialog cleanly.
        seen_gd_titles = []

        def _cancel_gd(gd):
            seen_gd_titles.append(gd.title)
            gd.was_canceled = True
            gd.was_oked = False

        generic_dialog.show_listener = _cancel_gd
        win._menu_actions["Set Measurements..."].trigger()
        assert "Set Measurements" in seen_gd_titles

        # 5. Summarize appends Mean / SD / Min / Max rows.
        before_rows = rt.size()
        win._menu_actions["Summarize"].trigger()
        assert rt.size() == before_rows + 4
        assert win.table.rowCount() == before_rows + 4

        # 6. Clear Results empties both ResultsTable and the QTableWidget.
        win._menu_actions["Clear Results"].trigger()
        assert analyzer.get_results_table().size() == 0
        assert win.table.rowCount() == 0
    finally:
        for w in opened_windows:
            w.close()


# ===========================================================================
# 3. RoiManager standalone Add Particles
# ===========================================================================


def test_roi_manager_add_particles_works_standalone_without_ij_jar():
    """Bundled `ij1/macros/AddParticles.txt` lets `RoiManager.add_particles()` run offline."""
    bundled = (
        pathlib.Path(__file__).resolve().parent.parent
        / "src"
        / "pyfiji"
        / "ij1"
        / "macros"
        / "AddParticles.txt"
    )
    assert bundled.is_file()
    menus._macros_path = None

    rm = roi_manager.RoiManager(False)
    roi_manager.instance = rm

    # Empty Results table -> returns IJ1's exact error message, not "Macro not found".
    analyzer.reset_counter()
    IJ.logs.clear()
    rm.add_particles()
    assert any("Results table is empty" in msg for msg in IJ.logs), IJ.logs

    # Results without XStart -> returns IJ1's Record Starts guidance.
    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.add_value("Area", 12.0)
    IJ.logs.clear()
    rm.add_particles()
    assert any("Record Starts" in msg for msg in IJ.logs), IJ.logs

    # Binary image with two bright blobs + XStart/YStart -> traces & adds 2 ROIs.
    img = np.zeros((32, 32), dtype=np.uint8)
    img[4:10, 4:10] = 255
    img[18:24, 18:24] = 255
    imp = ImagePlus.from_array("blobs.tif", img, image_type=GRAY8)
    WindowManager.set_current_image(imp)

    analyzer.reset_counter()
    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.add_value("XStart", 4)
    rt.add_value("YStart", 4)
    rt.increment_counter()
    rt.add_value("XStart", 18)
    rt.add_value("YStart", 18)

    IJ.logs.clear()
    rm.add_particles()
    assert IJ.logs == [], IJ.logs
    assert rm.get_count() == 2


# ===========================================================================
# 4. Dark-mode defects: MemoryMonitor, ColorThresholder, ChannelArranger
# ===========================================================================


def test_memory_monitor_respects_dark_and_light_theme(app, monkeypatch):
    """Light mode stays pixel-identical to IJ1 `(255,255,255)`/`(0,0,0)`; Dark uses theme."""
    monkeypatch.setattr(memory_monitor, "current_memory", lambda: 8 * 1024 * 1024)

    # Light mode: exact white background and black ink.
    theme.apply_theme("light", app)
    mon_light = memory_monitor.MemoryMonitor()
    assert int(mon_light.g.buffer[0, 0]) == 0xFFFFFFFF
    mon_light.update_plot()
    mon_light.add_text()
    assert 0xFFFFFFFF in set(np.unique(mon_light.g.buffer).tolist())
    assert 0xFF000000 in set(np.unique(mon_light.g.buffer).tolist())

    # Dark mode: dark surface fill and light ink (no white flash).
    theme.apply_theme("dark", app)
    bg_r, bg_g, bg_b = theme.DARK_THEME.hist_plot_bg
    fg_r, fg_g, fg_b = theme.DARK_THEME.hist_plot_fg
    expected_bg = 0xFF000000 | (bg_r << 16) | (bg_g << 8) | bg_b
    expected_fg = 0xFF000000 | (fg_r << 16) | (fg_g << 8) | fg_b

    mon_dark = memory_monitor.MemoryMonitor()
    assert int(mon_dark.g.buffer[0, 0]) == expected_bg
    mon_dark.update_plot()
    mon_dark.add_text()
    unique_dark = set(np.unique(mon_dark.g.buffer).tolist())
    assert expected_bg in unique_dark
    assert expected_fg in unique_dark
    assert 0xFFFFFFFF not in unique_dark

    # Switching back to Light flips the next update back to white/black.
    theme.apply_theme("light", app)
    mon_dark.update_plot()
    mon_dark.add_text()
    unique_reverted = set(np.unique(mon_dark.g.buffer).tolist())
    assert 0xFFFFFFFF in unique_reverted
    assert 0xFF000000 in unique_reverted


def test_color_thresholder_bandplot_dark_mode_and_live_subscription(app):
    """`BandPlot` paints dark surface/ink in active & empty states and follows `theme.subscribe`."""
    arr = np.full((8, 8), 0xFFFF0000, dtype=np.uint32)
    arr[:4, :4] = 0xFF00FF00
    imp = ImagePlus("rgb_ct.tif", arr, image_type=COLOR_RGB)
    WindowManager.set_current_image(imp)

    win = ui_color_thresholder.ColorThresholderWindow()
    try:
        # Active BandPlot in Light mode keeps IJ1 grey-green (140, 152, 144) backdrop.
        assert win.panel.plot.model.hmax > 0
        light_rgb = _grab_rgb_set(win.panel.plot)
        assert (140, 152, 144) in light_rgb

        # Dark mode switches active BandPlot to dark plot bg and light outline/caps.
        theme.apply_theme("dark", app)
        dark_rgb = _grab_rgb_set(win.panel.plot)
        assert theme.DARK_THEME.hist_plot_bg in dark_rgb
        assert theme.DARK_THEME.hist_plot_fg in dark_rgb
        assert (140, 152, 144) not in dark_rgb

        # Deleted widgets survive subsequent theme switches cleanly (`shiboken6.isValid`).
        win.close()
        win.deleteLater()
        _drain_deferred_deletes(app)
        assert not shiboken6.isValid(win)
        theme.apply_theme("light", app)
        theme.apply_theme("dark", app)
    finally:
        if shiboken6.isValid(win):
            win.close()


def test_channel_arranger_live_theme_subscription_and_dark_paint(app):
    """`ThumbnailsCanvasWidget` and `ArrangeChannelsDialog` subscribe to live theme switches."""
    vol = np.zeros((1, 1, 2, 8, 8), dtype=np.uint8)
    vol[0, 0, 0] = 200
    vol[0, 0, 1] = 100
    imp = ImagePlus("ch2.tif", vol, GRAY8)
    imp.set_dimensions(2, 1, 1)
    comp = composite_image.wrap(imp, composite_image.COMPOSITE)
    arranger = channel_arranger.ChannelArranger()
    arranger.thumb_nails = channel_arranger.ThumbnailsCanvas(comp)

    dlg = ui_channel_arranger.ArrangeChannelsDialog(arranger)
    try:
        assert dlg.styleSheet() == ""
        theme.apply_theme("dark", app)
        assert "ArrangeChannelsDialog" in dlg.styleSheet()
        dark_rgb = _grab_rgb_set(dlg.thumbnails_widget)
        assert theme.DARK_THEME.palette_window in dark_rgb
        assert theme.DARK_THEME.arranger_badge_bg in dark_rgb

        theme.apply_theme("light", app)
        assert dlg.styleSheet() == ""

        dlg.reject()
        dlg.deleteLater()
        _drain_deferred_deletes(app)
        assert not shiboken6.isValid(dlg)
        theme.apply_theme("dark", app)
    finally:
        if shiboken6.isValid(dlg):
            dlg.reject()


# ===========================================================================
# 5. FunctionFinder UI + MainWindow thread-safe wiring
# ===========================================================================


def test_function_finder_window_search_insert_info_theme_and_navigation(app, monkeypatch):
    """`FunctionFinderWindow` filters, inserts into Editor, opens docs, navigates, and themes."""
    import sys

    ed = Editor(options=editor.get_options("demo.ijm"))
    ed.create("demo.ijm", "v = ;\n")
    cursor = ed.ta.textCursor()
    cursor.setPosition(4)
    ed.ta.setTextCursor(cursor)

    ui_function_finder.install_show_listener()
    finder = ed.show_macro_functions()
    win = finder.window
    assert isinstance(win, FunctionFinderWindow)
    assert win.windowTitle() == "Built-in Functions"
    assert win.row_count() == len(finder.entries)

    try:
        win.search("overlay.add")
        assert win.row_count() > 0
        assert "function(s)" in win.match_label.text()
        assert win.selected_function() is not None
        assert "overlay.add" in win.selected_function().lower()

        # Navigation Down / Up wraps cleanly
        first_fn = win.selected_function()
        if win.row_count() > 1:
            ev_down = QKeyEvent(QEvent.KeyPress, Qt.Key_Down, Qt.NoModifier)
            QApplication.sendEvent(win.prompt, ev_down)
            assert win.selected_function() != first_fn
            ev_up = QKeyEvent(QEvent.KeyPress, Qt.Key_Up, Qt.NoModifier)
            QApplication.sendEvent(win.table, ev_up)
            assert win.selected_function() == first_fn

        # Insert writes selected function name into Editor at caret
        win.search("getTitle")
        assert win.selected_function() == "getTitle"
        win.insert_button.click()
        assert ed.get_text() == "v = getTitle;\n"

        # Info launches BrowserLauncher with the function anchor
        monkeypatch.setattr(sys, "platform", "win32")
        url = win._open_info()
        assert url is not None and url.endswith("/functions.html#getTitle")
        assert len(outside.HANDOFFS) == 1

        # Dark / Light live theme
        theme.apply_theme("dark", app)
        assert "FunctionFinderWindow" in win.styleSheet()
        assert "QTableWidget" in win.table.styleSheet()
        theme.apply_theme("light", app)
        assert win.styleSheet() == ""

        # Closing Editor closes FunctionFinder and its window cleanly
        ed.close()
        assert finder.closed is True
    finally:
        if shiboken6.isValid(win):
            win.close()
        if shiboken6.isValid(ed):
            ed.close()


def test_mainwindow_wires_function_finder_thread_safely(app, monkeypatch):
    """`MainWindow` wires `function_finder.show_listener` and marshals off-thread calls."""
    monkeypatch.setattr(FunctionFinderWindow, "show", lambda self: None)
    mw = MainWindow()
    assert function_finder.show_listener == mw._open_function_finder

    ed = Editor(options=editor.get_options("thread_demo.ijm"))
    ed.create("thread_demo.ijm", "")
    try:
        # Call `Editor.show_macro_functions()` from a real background worker thread.
        finder = _run_on_worker(app, ed.show_macro_functions)
        win = finder.window
        assert isinstance(win, FunctionFinderWindow)
        assert win.thread() is app.thread()
        win.close()
    finally:
        ed.close()
        mw.close()


# ===========================================================================
# 6. Layer-A PySide6 leak closure via QtPainter methods
# ===========================================================================


def test_image_roi_and_rounded_rect_roi_draw_through_qt_painter_without_ij1_pyside6(app):
    """`ImageRoi.draw` and rounded-rect `Roi` route through `QtPainter` cleanly."""
    # 1. ImageRoi.draw -> QtPainter.draw_image
    src = np.full((6, 6), 0xFF00AA55, dtype=np.uint32)
    src_imp = ImagePlus("src_iroi", src, image_type=COLOR_RGB)
    iroi = image_roi.new(2, 3, src_imp.processor())
    canvas_img = QImage(16, 16, QImage.Format_ARGB32)
    canvas_img.fill(QColor(0, 0, 0, 255))
    qp = QPainter(canvas_img)
    try:
        painter = QtPainter(qp)
        image_roi.draw(iroi, painter, sx=2, sy=3, sw=6, sh=6)
    finally:
        qp.end()
    assert (canvas_img.pixel(4, 5) & 0xFFFFFF) == 0x00AA55
    assert (canvas_img.pixel(0, 0) & 0xFFFFFF) == 0x000000

    # 2. Rounded rectangle Roi (stroked + filled) -> QtPainter.draw_round_rect / fill_round_rect
    rroi = roi_mod.Roi(2, 2, 12, 10, type=roi_mod.RECTANGLE)
    rroi.corner_diameter = 4
    rroi.fill_color = (20, 40, 200)
    rroi.stroke_color = (255, 255, 0)
    rect_img = QImage(20, 20, QImage.Format_ARGB32)
    rect_img.fill(QColor(0, 0, 0, 255))
    qp2 = QPainter(rect_img)
    try:
        painter2 = QtPainter(qp2)
        roi_mod.draw_roi(painter2, 2, 2, 12, 10, 1.0, show_handles=False, roi=rroi)
    finally:
        qp2.end()
    # Interior is filled blue; border pixel along top straight edge is yellow.
    assert (rect_img.pixel(8, 7) & 0xFFFFFF) == 0x1428C8
    assert (rect_img.pixel(8, 2) & 0xFFFFFF) == 0xFFFF00


# ===========================================================================
# 7. Live-desktop regressions: bare modifier zoom trap & Measure Results sync
# ===========================================================================


def test_image_window_modifier_keys_do_not_zoom_while_plus_equal_minus_do(app):
    """Bare `Ctrl`/`Shift`/`Alt`/arrow keys have empty `e.text()` and must never zoom."""
    from pyfiji.ui.image_window import ImageWindow

    mw = MainWindow()
    imp = ImagePlus.from_array("zoom_keys.tif", np.zeros((32, 32), dtype=np.uint8), image_type=GRAY8)
    iw = ImageWindow(mw, imp)
    try:
        base_mag = iw.canvas.mag
        for key, mods, text in (
            (Qt.Key_Control, Qt.ControlModifier, ""),
            (Qt.Key_Shift, Qt.ShiftModifier, ""),
            (Qt.Key_Shift, Qt.ControlModifier | Qt.ShiftModifier, ""),
            (Qt.Key_Alt, Qt.AltModifier, ""),
            (Qt.Key_Left, Qt.NoModifier, ""),
            (Qt.Key_F1, Qt.NoModifier, ""),
            (Qt.Key_Equal, Qt.ControlModifier, "="),
            (Qt.Key_Minus, Qt.ControlModifier, "-"),
        ):
            iw.canvas.state.mag = base_mag
            iw.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, mods, text))
            assert iw.canvas.mag == base_mag, f"key={key} mods={mods} unexpectedly zoomed"

        iw.canvas.state.mag = base_mag
        iw.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Equal, Qt.NoModifier, "="))
        assert iw.canvas.mag > base_mag

        zoomed_in = iw.canvas.mag
        iw.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Plus, Qt.ShiftModifier, "+"))
        assert iw.canvas.mag > zoomed_in

        zoomed_more = iw.canvas.mag
        iw.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Minus, Qt.NoModifier, "-"))
        assert iw.canvas.mag < zoomed_more

        pans: list[tuple[int, int]] = []
        orig_pan = iw.canvas.pan
        iw.canvas.pan = lambda dx, dy: pans.append((dx, dy))
        try:
            for key, expected in (
                (Qt.Key_Left, (-10, 0)),
                (Qt.Key_Right, (10, 0)),
                (Qt.Key_Up, (0, -10)),
                (Qt.Key_Down, (0, 10)),
            ):
                pans.clear()
                iw.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, ""))
                assert pans == [expected], f"arrow key {key} failed to pan"
        finally:
            iw.canvas.pan = orig_pan
    finally:
        iw.close()
        mw.close()


def test_measure_populates_results_text_window_on_main_and_worker_threads(app, monkeypatch):
    """`Measure` (`IJ.write`) populates the live `Results` `QTableWidget` across threads."""
    monkeypatch.setattr(TextWindow, "show", lambda self: None)
    monkeypatch.setattr(TextWindow, "raise_", lambda self: None)

    mw = MainWindow()
    arr = np.full((16, 16), 42, dtype=np.uint8)
    imp = ImagePlus.from_array("meas_live.tif", arr, image_type=GRAY8)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    try:
        # 1. Cold-start Measure from a background worker thread (exact Ctrl+M path).
        _run_on_worker(app, lambda: executer.run("Measure"))
        app.processEvents()
        tw = WindowManager.get_window("Results")
        assert isinstance(tw, TextWindow)
        assert tw.table.rowCount() == 1
        assert tw.table.columnCount() >= 4
        assert tw.table.item(0, 1) is not None and tw.table.item(0, 1).text() == "256"

        # 2. Second Measure from a worker thread appends row 2 live into the open table.
        _run_on_worker(app, lambda: executer.run("Measure"))
        app.processEvents()
        assert tw.table.rowCount() == 2
        assert tw.table.item(1, 1) is not None and tw.table.item(1, 1).text() == "256"
    finally:
        tw_end = WindowManager.get_window("Results")
        if tw_end is not None and shiboken6.isValid(tw_end):
            tw_end.close()
        mw.close()
