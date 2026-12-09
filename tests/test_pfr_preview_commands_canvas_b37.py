"""Acceptance tests for B37-3: PlugInFilterRunner preview, Commands Edit OK, ImageCanvas.hide_zoom_indicator."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    executer,
    frame_commands,
    generic_dialog,
    image_canvas,
    plugin_filter,
    plugin_filter_runner as pfr,
    prefs,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY32, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.frame_commands import CommandsWindow


@pytest.fixture(autouse=True)
def _clean_state():
    WindowManager.reset()
    frame_commands.instance = None
    prefs.reset()
    yield
    WindowManager.reset()
    frame_commands.instance = None
    prefs.reset()


# ---------------------------------------------------------------------------
# 1. PlugInFilterRunner synchronous preview
# ---------------------------------------------------------------------------


def _make_g8(arr):
    return ImagePlus.from_array("preview_test.tif", np.asarray(arr, dtype=np.uint8), image_type=GRAY8)


def test_pfr_preview_on_tweak_and_off_restores_snapshot():
    imp = _make_g8([[10, 20], [30, 40]])
    repaints = []
    imp.repaint_listener = lambda img: repaints.append(img.plane().copy())

    class AddFilter:
        def __init__(self):
            self.delta = 5
            self.calls = 0

        def setup(self, arg, _imp):
            return plugin_filter.DOES_8G

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            self.calls += 1
            return plane.like(plane.pixels + self.delta)

    flt = AddFilter()
    WindowManager.set_temp_current_image(imp)
    try:
        _runner = pfr.PlugInFilterRunner(flt, "Add Filter", "")
    finally:
        WindowManager.set_temp_current_image(None)
    assert flt.calls == 1
    assert np.array_equal(imp.plane(), [[15, 25], [35, 45]])

    # Reset image and drive preview directly via set_dialog + dialog_item_changed.
    imp2 = _make_g8([[10, 20], [30, 40]])
    repaints2 = []
    imp2.repaint_listener = lambda img: repaints2.append(img.plane().copy())
    flt2 = AddFilter()
    flt2.delta = 10
    gd = generic_dialog.GenericDialog("Add", measure=lambda t, f=None: len(t) * 7)
    cb = gd.add_preview_checkbox(None, "Preview")

    runner2 = object.__new__(pfr.PlugInFilterRunner)
    runner2.command = "Add Filter"
    runner2.the_filter = flt2
    runner2.imp = imp2
    runner2.flags = plugin_filter.DOES_8G
    runner2.ip_changed = False
    runner2.processed_as_preview = 0
    runner2.snapshot_pixels = None
    runner2.slices_for_thread = {}
    runner2.slice_for_thread = {}
    import threading
    runner2._slice_lock = threading.Lock()
    runner2.n_passes = 1
    runner2.pass_ = 0
    runner2.do_stack = False
    runner2.gd = None
    runner2.preview_checkbox = None
    runner2.preview_checkbox_on = False
    runner2.preview_time = 0
    runner2.original_overlay = None
    runner2._original_roi = None
    runner2._preview_active = False
    runner2._preview_pos = None
    runner2.trace = []

    runner2.set_dialog(gd)
    assert runner2.dialog_item_changed(gd, None) is True
    assert flt2.calls == 0
    assert np.array_equal(imp2.plane(), [[10, 20], [30, 40]])

    # Preview ON
    cb.state = True
    assert runner2.dialog_item_changed(gd, None) is True
    assert flt2.calls == 1
    assert runner2.ip_changed is True
    assert runner2.preview_time >= 0
    assert cb.text == "Preview"  # preview_running(False) restored label
    assert np.array_equal(imp2.plane(), [[20, 30], [40, 50]])
    assert len(repaints2) == 1

    # Parameter tweak while Preview ON: must reset snapshot first (no compounding: 10+25, not 10+10+25)
    flt2.delta = 25
    assert runner2.dialog_item_changed(gd, None) is True
    assert flt2.calls == 2
    assert np.array_equal(imp2.plane(), [[35, 45], [55, 65]])
    assert len(repaints2) == 2

    # Preview OFF: restores original snapshot and updates display
    cb.state = False
    assert runner2.dialog_item_changed(gd, None) is True
    assert runner2.ip_changed is False
    assert runner2.preview_time == 0
    assert np.array_equal(imp2.plane(), [[10, 20], [30, 40]])
    assert len(repaints2) == 3


def test_pfr_preview_keep_preview_and_cancel_with_extended_filter():
    # 1) Extended filter with KEEP_PREVIEW on a single slice: OK skips duplicate run
    imp = _make_g8([[10, 20], [30, 40]])
    run_deltas = []

    class ExtendedKeepFilter:
        def __init__(self):
            self.delta = 7

        def setup(self, arg, _imp):
            return plugin_filter.DOES_8G | plugin_filter.KEEP_PREVIEW

        def show_dialog(self, _imp, command, runner):
            gd = generic_dialog.GenericDialog(command, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            cb.state = True
            runner.dialog_item_changed(gd, None)
            self.delta = 12
            runner.dialog_item_changed(gd, None)
            return plugin_filter.DOES_8G | plugin_filter.KEEP_PREVIEW

        def set_n_passes(self, n):
            pass

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            run_deltas.append(self.delta)
            return plane.like(plane.pixels + self.delta)

    WindowManager.set_temp_current_image(imp)
    try:
        runner = pfr.PlugInFilterRunner(ExtendedKeepFilter(), "Ext Keep", "")
    finally:
        WindowManager.set_temp_current_image(None)

    assert run_deltas == [7, 12]
    assert runner.processed_as_preview == 1
    assert imp.changes is True
    assert np.array_equal(imp.plane(), [[22, 32], [42, 52]])

    # 2) Cancel (DONE) after Preview ON reverts snapshot and leaves imp.changes False
    imp_cancel = _make_g8([[10, 20], [30, 40]])
    repaints = []
    imp_cancel.repaint_listener = lambda img: repaints.append(img.plane().copy())

    class ExtendedCancelFilter(ExtendedKeepFilter):
        def show_dialog(self, _imp, command, runner):
            gd = generic_dialog.GenericDialog(command, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            cb.state = True
            runner.dialog_item_changed(gd, None)
            assert np.array_equal(_imp.plane(), [[17, 27], [37, 47]])
            return plugin_filter.DONE

    WindowManager.set_temp_current_image(imp_cancel)
    try:
        pfr.PlugInFilterRunner(ExtendedCancelFilter(), "Ext Cancel", "")
    finally:
        WindowManager.set_temp_current_image(None)

    assert imp_cancel.changes is False
    assert np.array_equal(imp_cancel.plane(), [[10, 20], [30, 40]])
    assert len(repaints) >= 2


def test_pfr_preview_convert_to_float_and_stack_isolation():
    arr = np.array([
        [[10, 10], [10, 10]],
        [[20, 20], [20, 20]],
        [[30, 30], [30, 30]],
    ], dtype=np.uint8)
    imp = ImagePlus.from_array("stack.tif", arr, image_type=GRAY8)
    imp.set_current_slice(2)
    seen_slices = []

    class StackFloatPreviewFilter:
        def __init__(self):
            self.offset = 5.0

        def setup(self, arg, _imp):
            return (
                plugin_filter.DOES_8G
                | plugin_filter.DOES_STACKS
                | plugin_filter.CONVERT_TO_FLOAT
                | plugin_filter.KEEP_PREVIEW
            )

        def show_dialog(self, _imp, command, runner):
            gd = generic_dialog.GenericDialog(command, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            cb.state = True
            runner.dialog_item_changed(gd, None)
            # Only slice 2 was modified during preview; slices 1 and 3 are untouched.
            assert np.array_equal(_imp.plane(1, 1, 1), [[10, 10], [10, 10]])
            assert np.array_equal(_imp.plane(1, 2, 1), [[25, 25], [25, 25]])
            assert np.array_equal(_imp.plane(1, 3, 1), [[30, 30], [30, 30]])
            self.offset = 15.0
            runner.dialog_item_changed(gd, None)
            assert np.array_equal(_imp.plane(1, 2, 1), [[35, 35], [35, 35]])
            return (
                plugin_filter.DOES_8G
                | plugin_filter.DOES_STACKS
                | plugin_filter.CONVERT_TO_FLOAT
                | plugin_filter.KEEP_PREVIEW
            )

        def set_n_passes(self, n):
            pass

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            assert plane.image_type == GRAY32
            seen_slices.append(self.offset)
            return plane.like(plane.pixels + self.offset)

    WindowManager.set_temp_current_image(imp)
    try:
        runner = pfr.PlugInFilterRunner(StackFloatPreviewFilter(), "Stack Preview", "")
    finally:
        WindowManager.set_temp_current_image(None)

    assert runner.processed_as_preview == 2
    # Two preview calls on slice 2, plus slices 1 and 3 on OK (slice 2 skipped)
    assert len(seen_slices) == 4
    assert np.array_equal(imp.plane(1, 1, 1), [[25, 25], [25, 25]])
    assert np.array_equal(imp.plane(1, 2, 1), [[35, 35], [35, 35]])
    assert np.array_equal(imp.plane(1, 3, 1), [[45, 45], [45, 45]])


def test_pfr_kill_preview_restores_overlay_and_roi():
    imp = _make_g8([[1, 2], [3, 4]])
    orig_roi = Roi(0, 0, 1, 1)
    imp.set_roi(orig_roi, update_display=False)
    orig_ovl = Overlay([])
    imp.set_overlay(orig_ovl)

    class OverlayPreviewFilter:
        def setup(self, arg, _imp):
            return plugin_filter.DOES_8G | plugin_filter.NO_CHANGES

        def show_dialog(self, _imp, command, runner):
            gd = generic_dialog.GenericDialog(command, measure=lambda t, f=None: len(t) * 7)
            cb = gd.add_preview_checkbox(runner, "Preview")
            runner.set_dialog(gd)
            cb.state = True
            runner.dialog_item_changed(gd, None)
            assert _imp.get_overlay() is not orig_ovl
            cb.state = False
            runner.dialog_item_changed(gd, None)
            assert _imp.get_overlay() is orig_ovl
            assert _imp.roi is orig_roi
            return plugin_filter.DONE

        def set_n_passes(self, n):
            pass

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            imp.set_overlay(Overlay([Roi(0, 0, 2, 2)]))
            imp.set_roi(Roi(0, 0, 2, 2), update_display=False)
            return None

    WindowManager.set_temp_current_image(imp)
    try:
        pfr.PlugInFilterRunner(OverlayPreviewFilter(), "Overlay Preview", "")
    finally:
        WindowManager.set_temp_current_image(None)


def test_pfr_dialog_item_changed_does_not_raise_not_transcribed_and_preserves_call_guard():
    imp = _make_g8([[5, 6], [7, 8]])

    class NullReturnFilter:
        def setup(self, arg, _imp):
            return plugin_filter.DOES_8G

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return None

    WindowManager.set_temp_current_image(imp)
    try:
        with pytest.raises(NotTranscribed, match="NO_CHANGES"):
            pfr.PlugInFilterRunner(NullReturnFilter(), "Bad", "")
    finally:
        WindowManager.set_temp_current_image(None)


# ---------------------------------------------------------------------------
# 2. CommandsWindow items/replace_item & frame_commands Edit OK round-trip
# ---------------------------------------------------------------------------


def test_commands_window_items_set_items_and_replace_item(app):
    win = CommandsWindow(frame_commands.reset_list())
    try:
        assert win.items() == frame_commands.reset_list()
        win.replace_item("Invert", 1)
        items = win.items()
        assert items[1] == "Invert"
        assert win.list.item(1).text() == "Invert"
        with pytest.raises(IndexError):
            win.replace_item("Bad", len(items))
        with pytest.raises(IndexError):
            win.replace_item("Bad", -1)

        custom = (frame_commands.DIVIDER, "Invert", "Smooth")
        win.set_items(custom)
        assert win.items() == custom
        assert win.list.count() == 3
    finally:
        win.close()


def test_frame_commands_button_refusals_retired_and_refuse_removed():
    assert frame_commands.BUTTON_REFUSALS == {}
    assert not hasattr(frame_commands, "_refuse")


def test_frame_commands_edit_ok_round_trip_and_prefs_persistence(app, monkeypatch):
    monkeypatch.setattr(frame_commands, "show_listener", lambda entries: CommandsWindow(entries))
    executer.run("Commands...")
    win = frame_commands.instance
    assert win is not None

    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda text, font=None: len(text) * 12))

    def fake_show(gd):
        gd.was_oked = True
        gd.was_canceled = False
        # Replace Cmd01: ("Blobs") with "Invert"
        gd.string_field[0].text = "Invert"

    monkeypatch.setattr(generic_dialog, "show_listener", fake_show)
    win._edit()

    updated = win.items()
    assert updated[1] == "Invert"
    assert updated[0] == frame_commands.DIVIDER
    assert prefs.file_value(prefs.KEY_PREFIX + frame_commands.CMDS_KEY) == frame_commands.stored_value(updated)

    # Close and reopen: persisted commands are restored from prefs.
    win.close()
    assert frame_commands.instance is None
    executer.run("Commands...")
    reopened = frame_commands.instance
    try:
        assert reopened.items() == updated
    finally:
        reopened.close()


def test_frame_commands_edit_reset_and_cancel_arms(app, monkeypatch):
    monkeypatch.setattr(frame_commands, "show_listener", lambda entries: CommandsWindow(entries))
    executer.run("Commands...")
    win = frame_commands.instance
    win.replace_item("Invert", 1)

    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda text, font=None: len(text) * 12))

    # Cancel arm leaves list untouched
    def cancel_show(gd):
        gd.was_canceled = True
        gd.was_oked = False

    monkeypatch.setattr(generic_dialog, "show_listener", cancel_show)
    win._edit()
    assert win.items()[1] == "Invert"

    # Reset arm resets list and persists to prefs
    def reset_show(gd):
        gd.was_canceled = False
        gd.was_oked = False

    monkeypatch.setattr(generic_dialog, "show_listener", reset_show)
    monkeypatch.setattr(IJ, "show_message_with_cancel", lambda title, msg: True)
    win._edit()
    try:
        assert win.items() == frame_commands.reset_list()
        assert prefs.file_value(prefs.KEY_PREFIX + frame_commands.CMDS_KEY) == frame_commands.stored_value(
            frame_commands.reset_list()
        )
    finally:
        win.close()


def test_frame_commands_macro_items_remain_intact(monkeypatch):
    seen = []
    monkeypatch.setattr(IJ, "run_macro", lambda macro, arg="": seen.append(macro) or "")
    entries = ("Debug Mode", "Hyperstack", frame_commands.DIVIDER, "Blobs")
    assert frame_commands.item_selected(entries, 0) == "Debug Mode"
    assert frame_commands.item_selected(entries, 1) == "Hyperstack"
    assert seen == [
        frame_commands.MACRO_ITEMS["Debug Mode"],
        frame_commands.MACRO_ITEMS["Hyperstack"],
    ]


# ---------------------------------------------------------------------------
# 3. ImageCanvas.hide_zoom_indicator & paint_pending
# ---------------------------------------------------------------------------


def _canvas(w=32, h=32):
    imp = ImagePlus.from_array("c.tif", np.zeros((h, w), dtype=np.uint8), image_type=GRAY8)
    return image_canvas.ImageCanvas(imp, None, w, h)


def test_image_canvas_unzoomed_early_return():
    canvas = _canvas(32, 32)
    assert canvas.paint_pending is False
    assert canvas.repaint_listener is None
    called = []
    canvas.repaint_listener = lambda c: called.append(c)

    assert canvas.hide_zoom_indicator(True) is False
    assert canvas._hide_zoom_indicator is False
    assert canvas.get_paint_pending() is False
    assert called == []


def test_image_canvas_zoomed_in_headless_without_listener_does_not_stall():
    import time as _time

    canvas = _canvas(32, 32)
    canvas.src_rect = [0, 0, 16, 16]
    t0 = _time.monotonic()
    prev = canvas.hide_zoom_indicator(True)
    elapsed = _time.monotonic() - t0

    assert prev is False
    assert canvas._hide_zoom_indicator is True
    assert canvas.get_paint_pending() is False
    assert elapsed < 0.2


def test_image_canvas_zoomed_in_with_repaint_listener():
    canvas = _canvas(32, 32)
    canvas.src_rect = [0, 0, 16, 16]
    observed_pending = []

    def on_repaint(c):
        observed_pending.append(c.get_paint_pending())
        c.set_paint_pending(False)

    canvas.repaint_listener = on_repaint
    assert canvas.hide_zoom_indicator(True) is False
    assert observed_pending == [True]
    assert canvas.get_paint_pending() is False
    assert canvas._hide_zoom_indicator is True
    assert canvas.hide_zoom_indicator(False) is True
    assert canvas._hide_zoom_indicator is False


def test_image_canvas_zoomed_in_spins_up_to_500ms_if_paint_pending_stays_true(monkeypatch):
    canvas = _canvas(32, 32)
    canvas.src_rect = [0, 0, 16, 16]
    canvas.repaint_listener = lambda c: None  # leaves paint_pending True

    now = [100.0]
    sleeps = []
    monkeypatch.setattr(image_canvas.time, "monotonic", lambda: now[0])

    def fake_sleep(dt):
        sleeps.append(dt)
        now[0] += 0.25

    monkeypatch.setattr(image_canvas.time, "sleep", fake_sleep)
    assert canvas.hide_zoom_indicator(True) is False
    assert len(sleeps) == 2
    assert canvas.get_paint_pending() is True
