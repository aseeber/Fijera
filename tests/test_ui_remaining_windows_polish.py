"""Headless-safe tests for live-theme repaint, shiboken6.isValid guards, and
GenericDialog.was_canceled property paths across the remaining desktop windows (w117-1).

Runs standalone under both QT_QPA_PLATFORM=offscreen and native QApplication,
with -W error::RuntimeWarning and zero modal popups.
"""
from __future__ import annotations

import gc
import inspect
import sys
import types

import numpy as np
import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import (
    channels as ij1_channels,
    contrast_adjuster as ij1_ca,
    executer,
    generic_dialog as ij1_gd,
    image_plus as ij1_ip,
    macro,
    menus,
    prefs,
    threshold_adjuster as ij1_ta,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import command_thread, theme
from pyfiji.ui.channels import ChannelsWindow
from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow
from pyfiji.ui.image_window import ImageWindow
from pyfiji.ui.main_window import MainWindow
from pyfiji.ui.stack_window import StackWindow
from pyfiji.ui.threshold_adjuster import ThresholdAdjusterWindow


def _grab_rgb_array(widget) -> np.ndarray:
    img = widget.grab().toImage().convertToFormat(QImage.Format_RGB32)
    return (
        np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes())
        .reshape(img.height(), img.bytesPerLine() // 4, 4)[:, : img.width(), 2::-1]
        .copy()
    )


def _px(arr: np.ndarray, x: int, y: int) -> tuple[int, int, int]:
    r, g, b = arr[y, x]
    return (int(r), int(g), int(b))


def _drain_deferred_deletes(qapp: QApplication) -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    qapp.processEvents()


def _reset_mainwindow_hooks() -> None:
    """Clear module-level ij1/ui listeners installed by MainWindow.__init__."""
    menus.update_menus_listener = None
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
    saved_imp_show = ij1_ip.show_listener
    saved_gd_show = ij1_gd.show_listener
    saved_gd_measurer = ij1_gd.measurer
    saved_marshal = command_thread._marshal
    saved_menu_peer = menus._menu_bar_peer
    saved_peered_bar = menus._peered_bar
    saved_update_menus = menus.update_menus_listener

    command_thread._marshal = None
    macro.reset()
    WindowManager.reset()
    ij1_ca.closed()
    ij1_ta.closed()
    ij1_channels.closed()
    theme.reset_theme(qapp, clear_snapshot=True)
    yield
    ij1_ip.show_listener = saved_imp_show
    ij1_gd.show_listener = saved_gd_show
    ij1_gd.measurer = saved_gd_measurer
    command_thread._marshal = saved_marshal
    menus.set_menu_bar_peer(saved_menu_peer, saved_peered_bar)
    menus.update_menus_listener = saved_update_menus
    macro.reset()
    WindowManager.reset()
    ij1_ca.closed()
    ij1_ta.closed()
    ij1_channels.closed()
    prefs.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    _drain_deferred_deletes(qapp)
    gc.collect()


def _make_stack(slices: int = 3) -> ImagePlus:
    arr = np.arange(slices * 16 * 16, dtype=np.uint8).reshape(slices, 16, 16)
    return ImagePlus("stack-test.tif", arr)


def _close_worker_window(win) -> None:
    win.close()
    thread = getattr(win, "_thread", None)
    if thread is not None:
        thread.join(timeout=1.0)


# ---------------------------------------------------------------------------
# 1. Live Dark <-> Light theme repaint
# ---------------------------------------------------------------------------
def test_contrast_adjuster_plot_live_theme_repaint(qapp):
    arr = np.full((16, 16), 128, dtype=np.uint8)
    imp = ImagePlus("ca-theme.tif", arr)
    WindowManager.set_current_image(imp)
    win = ContrastAdjusterWindow("")
    try:
        win.worker_idle.wait(timeout=1.0)
        qapp.processEvents()

        light_arr = _grab_rgb_array(win.plot)
        assert _px(light_arr, 2, 2) == theme.LIGHT_THEME.hist_plot_bg
        assert _px(light_arr, 64, 60) == theme.LIGHT_THEME.hist_plot_bar

        theme.apply_theme("dark", qapp)
        qapp.processEvents()
        dark_arr = _grab_rgb_array(win.plot)
        assert _px(dark_arr, 2, 2) == theme.DARK_THEME.hist_plot_bg
        assert _px(dark_arr, 64, 60) == theme.DARK_THEME.hist_plot_bar

        theme.apply_theme("light", qapp)
        qapp.processEvents()
        reverted_arr = _grab_rgb_array(win.plot)
        assert _px(reverted_arr, 2, 2) == theme.LIGHT_THEME.hist_plot_bg
        assert _px(reverted_arr, 64, 60) == theme.LIGHT_THEME.hist_plot_bar
    finally:
        _close_worker_window(win)
        win.deleteLater()
        _drain_deferred_deletes(qapp)


def test_stack_window_play_pause_icon_live_theme_repaint(qapp):
    imp = _make_stack(slices=3)
    win = StackWindow(qapp, imp)
    try:
        assert win.animation_selector is not None
        icon = win.animation_selector.icon

        light_arr = _grab_rgb_array(icon)
        assert _px(light_arr, 0, icon.height() - 1) == theme.LIGHT_THEME.image_window_bg

        theme.apply_theme("dark", qapp)
        qapp.processEvents()
        dark_arr = _grab_rgb_array(icon)
        assert _px(dark_arr, 0, icon.height() - 1) == theme.DARK_THEME.image_window_bg

        theme.apply_theme("light", qapp)
        qapp.processEvents()
        reverted_arr = _grab_rgb_array(icon)
        assert _px(reverted_arr, 0, icon.height() - 1) == theme.LIGHT_THEME.image_window_bg
    finally:
        win.close()
        win.deleteLater()
        _drain_deferred_deletes(qapp)


# ---------------------------------------------------------------------------
# 2. shiboken6.isValid safety across all 5 windows after destruction
# ---------------------------------------------------------------------------
def test_contrast_adjuster_destroyed_guards_both_modes(qapp):
    imp = ImagePlus("ca-guard.tif", np.zeros((16, 16), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    for arg in ("", "wl"):
        win = ContrastAdjusterWindow(arg)
        slider = win.brightness_slider
        _close_worker_window(win)
        win.deleteLater()
        _drain_deferred_deletes(qapp)
        assert not shiboken6.isValid(win)

        # Must silently return without raising RuntimeError or AttributeError.
        win.apply_theme(theme.DARK_THEME)
        win._apply_plot_update()
        win._update_plot()
        win._update_labels(imp)
        win._apply_label_text("0", "255")
        win._update_scroll_bars(None, False)
        win._apply_slider_values([(slider, 10, False)])
        theme.apply_theme("dark", qapp)
        theme.apply_theme("light", qapp)


def test_contrast_adjuster_wl_and_bc_dead_label_and_slider_guards(qapp):
    imp = ImagePlus("ca-child-guard.tif", np.zeros((16, 16), dtype=np.uint8))
    WindowManager.set_current_image(imp)

    for arg in ("", "wl"):
        win = ContrastAdjusterWindow(arg)
        try:
            slider = win.brightness_slider
            slider.deleteLater()
            if win.window_level:
                win.window_label.deleteLater()
                win.level_label.deleteLater()
            else:
                win.min_label.deleteLater()
                win.max_label.deleteLater()
            _drain_deferred_deletes(qapp)

            assert not shiboken6.isValid(slider)
            win._apply_label_text("10", "200")
            win._apply_slider_values([(slider, 42, True)])
        finally:
            _close_worker_window(win)
            win.deleteLater()
            _drain_deferred_deletes(qapp)


def test_stack_window_and_image_window_destroyed_guards(qapp):
    stack_imp = _make_stack(slices=3)
    stack_win = StackWindow(qapp, stack_imp)
    sel = stack_win.selectors[0]
    sel_icon = sel.icon

    about_imp = ImagePlus("About ImageJ", np.zeros((16, 16), dtype=np.uint8))
    img_win = ImageWindow(qapp, about_imp)
    assert img_win.about_notice is not None

    # Destroy about_notice while ImageWindow is still alive.
    img_win.about_notice.deleteLater()
    _drain_deferred_deletes(qapp)
    assert not shiboken6.isValid(img_win.about_notice)
    img_win.apply_theme(theme.DARK_THEME)

    # Destroy sel.icon while ScrollbarWithLabel is still alive.
    sel_icon.deleteLater()
    _drain_deferred_deletes(qapp)
    assert not shiboken6.isValid(sel_icon)
    sel.update_play_pause_icon()

    # Destroy both windows and test dead-wrapper callbacks + double _dispose().
    stack_win.close()
    img_win.close()
    # Second _dispose() must swallow RuntimeError from already-disconnected signals.
    img_win._dispose()

    stack_win.deleteLater()
    img_win.deleteLater()
    _drain_deferred_deletes(qapp)
    assert not shiboken6.isValid(stack_win)
    assert not shiboken6.isValid(img_win)

    stack_win.apply_theme(theme.DARK_THEME)
    stack_win.update_slice_selector()
    stack_win._sliders_enabled(stack_imp, False)
    stack_win.set_sliders_enabled(False)
    stack_win._animate_changed(stack_imp, True)

    img_win.apply_theme(theme.DARK_THEME)
    img_win._repainted(about_imp)
    img_win._geometry_changed(about_imp)
    theme.apply_theme("dark", qapp)
    theme.apply_theme("light", qapp)


def test_channels_window_destroyed_guards(qapp):
    win = ChannelsWindow()
    boxes = list(win.checkbox)
    win.close()
    win.deleteLater()
    _drain_deferred_deletes(qapp)
    assert not shiboken6.isValid(win)

    win.update_from_image()
    win._select_mode(0)
    win._sync_checkboxes([True] * len(boxes))


def test_main_window_destroyed_and_no_screen_guards(qapp, monkeypatch):
    main = MainWindow()
    try:
        # Null-screen fallback preserves 4-tuple contract expected by ij1 callers.
        monkeypatch.setattr(main, "screen", lambda: None)
        monkeypatch.setattr(QApplication, "primaryScreen", staticmethod(lambda: None))
        assert main._max_window_bounds() == (0, 0, 1920, 1080)
        assert main._screen_bounds() == (0, 0, 1920, 1080)

        # Destroy child chrome while MainWindow stays valid.
        main.menubar.deleteLater()
        main.status_bar.deleteLater()
        main.toolbar.deleteLater()
        _drain_deferred_deletes(qapp)
        main.apply_theme(theme.DARK_THEME)
        main.set_status("safe")
        main._show_progress(0.5)

        # Destroy MainWindow and verify all guarded slots tolerate dead wrapper.
        dead_target = main
        main.close()
        main.deleteLater()
        _drain_deferred_deletes(qapp)
        assert not shiboken6.isValid(main)

        main.apply_theme(theme.DARK_THEME)
        main.set_status("after-delete")
        main._show_progress(None)
        main._front(dead_target)
        main._dispose_window(dead_target)
        assert main._max_window_bounds() == (0, 0, 1920, 1080)
        assert main._screen_bounds() == (0, 0, 1920, 1080)
        theme.apply_theme("dark", qapp)
        theme.apply_theme("light", qapp)
    finally:
        _reset_mainwindow_hooks()


def test_main_window_rebuilds_deleted_command_finder(qapp):
    main = MainWindow()
    try:
        box1 = {"done": __import__("threading").Event(), "win": None, "error": None}
        main._open_finder_window(("", box1))
        assert box1["error"] is None
        first = box1["win"]
        assert first is not None and shiboken6.isValid(first)

        first.close()
        first.deleteLater()
        _drain_deferred_deletes(qapp)
        assert not shiboken6.isValid(first)

        box2 = {"done": __import__("threading").Event(), "win": None, "error": None}
        main._open_finder_window(("", box2))
        assert box2["error"] is None
        second = box2["win"]
        assert second is not None and shiboken6.isValid(second)
        assert second is not first
        second.close()
        second.deleteLater()
    finally:
        if shiboken6.isValid(main):
            main.close()
            main.deleteLater()
        _drain_deferred_deletes(qapp)
        _reset_mainwindow_hooks()


# ---------------------------------------------------------------------------
# 3. GenericDialog.was_canceled @property paths (channels & threshold_adjuster)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("canceled", [True, False])
def test_channels_convert_dialog_reads_was_canceled_property(qapp, monkeypatch, canceled):
    imp = ImagePlus("plain-rgb.tif", np.zeros((8, 8), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    win = ChannelsWindow()
    try:
        monkeypatch.setattr(ij1_channels, "convert_prompt", lambda: "prompt")
        seen: list[str] = []
        monkeypatch.setattr(executer, "do_command", lambda cmd: seen.append(cmd))

        def fake_show(gd):
            gd.was_canceled = canceled

        ij1_gd.measurer = lambda: (lambda text: len(text) * 7)
        ij1_gd.show_listener = fake_show
        result = win._converted()
        assert result is False
        assert seen == ([] if canceled else ["Make Composite"])
    finally:
        win.close()
        win.deleteLater()
        _drain_deferred_deletes(qapp)


@pytest.mark.parametrize("canceled", [True, False])
def test_threshold_adjuster_do_set_reads_was_canceled_property(qapp, monkeypatch, canceled):
    imp = ImagePlus("thresh-set.tif", np.arange(64, dtype=np.uint8).reshape(8, 8))
    WindowManager.set_current_image(imp)
    win = ThresholdAdjusterWindow()
    try:
        win.worker_idle.wait(timeout=1.0)
        qapp.processEvents()
        monkeypatch.setattr(IJ, "wait", staticmethod(lambda _ms: None))

        def fake_show(gd):
            gd.was_canceled = canceled
            if not canceled:
                gd.number_field[0].text = "12"
                gd.number_field[1].text = "48"

        ij1_gd.measurer = lambda: (lambda text: len(text) * 7)
        ij1_gd.show_listener = fake_show
        orig_min, orig_max = imp.min_threshold, imp.max_threshold
        win.set_button_pressed = True
        win._do_set(imp)
        assert win.set_button_pressed is False
        if canceled:
            assert (imp.min_threshold, imp.max_threshold) == (orig_min, orig_max)
        else:
            assert (imp.min_threshold, imp.max_threshold) == (12.0, 48.0)
    finally:
        _close_worker_window(win)
        win.deleteLater()
        _drain_deferred_deletes(qapp)
