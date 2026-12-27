"""Tests for `Edit > Options > Memory & Threads...` (`ij.plugin.Memory`),
`Toolbar.setTool` / `setTool2`, and `Edit > Options > Arrow Tool...` default click (B11-3).
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    arrow_tool_options,
    colors,
    event_listener,
    executer,
    generic_dialog,
    macro,
    memory,
    prefs,
    recorder,
    roi as roi_module,
    toolbar,
)
from pyfiji.ij1.arrow_tool_options import ArrowToolOptions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.memory import Memory
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolated_state():
    prefs.reset()
    memory.reset()
    WindowManager.set_current_image(None)
    macro.set_options(None)
    macro.batch_mode = True
    prev_arrow_gd = arrow_tool_options._gd
    prev_arrow_mode = arrow_tool_options.arrow_mode
    prev_arrow_loaded = arrow_tool_options._defaults_loaded
    prev_arrow_vals = (
        arrow_tool_options._default_style,
        arrow_tool_options._default_width,
        arrow_tool_options._default_head_size,
        arrow_tool_options._default_double_headed,
        arrow_tool_options._default_outline,
    )
    prev_keep_arrow = prefs.keep_arrow_selections
    prev_fg = toolbar.get_foreground_color()
    prev_repaint = toolbar.repaint_listener
    prev_rec = recorder.recording
    prev_script_out = recorder.script_output
    prev_listeners = list(IJ.event_listeners)
    toolbar.reset_slots()
    try:
        yield
    finally:
        macro.set_options(None)
        macro.batch_mode = False
        WindowManager.set_current_image(None)
        arrow_tool_options._gd = prev_arrow_gd
        arrow_tool_options.arrow_mode = prev_arrow_mode
        arrow_tool_options._defaults_loaded = prev_arrow_loaded
        (
            arrow_tool_options._default_style,
            arrow_tool_options._default_width,
            arrow_tool_options._default_head_size,
            arrow_tool_options._default_double_headed,
            arrow_tool_options._default_outline,
        ) = prev_arrow_vals
        prefs.keep_arrow_selections = prev_keep_arrow
        toolbar.set_foreground_color(prev_fg)
        toolbar.repaint_listener = prev_repaint
        toolbar.reset_slots()
        recorder.recording = prev_rec
        recorder.script_output = prev_script_out
        IJ.event_listeners[:] = prev_listeners
        memory.reset()
        prefs.reset()


# -- Registration --------------------------------------------------------------

def test_memory_and_arrow_options_are_registered_and_built():
    factory, arg = executer.COMMANDS["Memory & Threads..."]
    assert factory is Memory
    assert arg == ""
    assert executer.is_built(factory, "Memory & Threads...") is True

    arrow_factory, arrow_arg = executer.COMMANDS["Arrow Tool..."]
    assert arrow_factory is ArrowToolOptions
    assert arrow_arg == ""
    assert executer.is_built(arrow_factory, "Arrow Tool...") is True


# -- Memory & Threads... -------------------------------------------------------

def test_memory_and_threads_updates_threads_memory_and_checkboxes(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    prefs.set_pyfiji_prefs_dir(tmp_path)
    executer.run_with_options(
        "Memory & Threads...",
        "maximum=1024 parallel=4 keep run ",
    )
    assert prefs.get_threads() == 4
    assert memory.get_memory_setting() == 1024 * 1048576
    assert prefs.bit(prefs.KEEP_UNDO_BUFFERS_BIT) is True
    assert not (prefs.get(prefs.OPTIONS) & memory.NO_CLICK_TO_GC_MASK)
    # Neither ImageJ.cfg nor any stray file is written to disk.
    assert list(tmp_path.iterdir()) == []


def test_memory_and_threads_clamps_threads_and_memory_floor_and_clears_gc():
    executer.run_with_options(
        "Memory & Threads...",
        "maximum=10 parallel=0 ",
    )
    assert prefs.get_threads() == 1
    expected_floor = 256 if IJ.is_mac_osx() else 32
    assert memory.get_memory_setting() == expected_floor * 1048576
    assert prefs.bit(prefs.KEEP_UNDO_BUFFERS_BIT) is False
    assert bool(prefs.get(prefs.OPTIONS) & memory.NO_CLICK_TO_GC_MASK) is True


def test_memory_and_threads_cancel_leaves_prefs_unchanged():
    prefs.set(prefs.THREADS, 3)
    prev_threads = prefs.get_threads()
    prev_options = prefs.get(prefs.OPTIONS)
    prev_mem = memory.get_memory_setting()

    real = generic_dialog.GenericDialog

    class Cancelled(real):
        @property
        def was_canceled(self):
            return True

    generic_dialog.GenericDialog = Cancelled
    try:
        executer.run_with_options("Memory & Threads...", "maximum=2048 parallel=1 keep ")
    finally:
        generic_dialog.GenericDialog = real
        macro.reset_abort()

    assert prefs.get_threads() == prev_threads
    assert prefs.get(prefs.OPTIONS) == prev_options
    assert memory.get_memory_setting() == prev_mem


def test_memory_helpers_export_non_negative_byte_counts(monkeypatch):
    m = Memory()
    assert isinstance(memory.max_memory(), int) and memory.max_memory() >= 0
    assert isinstance(memory.current_memory(), int) and memory.current_memory() >= 0
    assert isinstance(m.max_memory(), int) and m.max_memory() >= 0
    assert isinstance(m.current_memory(), int) and m.current_memory() >= 0
    assert m.max_memory() == memory.max_memory()
    monkeypatch.setattr(memory, "current_memory", lambda: 123_456_789)
    assert m.current_memory() == memory.current_memory() == 123_456_789
    assert m.get_memory_setting() == memory.get_memory_setting() == 0


# -- Arrow Tool... default click & Toolbar.set_tool ----------------------------

def test_arrow_tool_options_succeeds_from_rectangle_tool():
    imp = ImagePlus.from_array("a", np.zeros((32, 32), dtype=np.uint8))
    imp.set_roi(roi_module.Roi(2, 2, 10, 10, type=roi_module.RECTANGLE))
    WindowManager.set_current_image(imp)
    toolbar.set_current(toolbar.RECTANGLE)
    arrow_tool_options.arrow_mode = False
    toolbar.arrow_mode = False

    executer.run_with_options(
        "Arrow Tool...",
        "width=3 size=14 color=Blue style=Filled ",
    )

    assert toolbar.get_tool_id() == toolbar.LINE
    assert toolbar.arrow_mode is True
    assert toolbar.get_tool_name() == "arrow"
    assert arrow_tool_options.get_default_width() == 3.0
    assert arrow_tool_options.get_default_head_size() == 14.0
    assert arrow_tool_options.get_default_style() == 0
    assert toolbar.get_foreground_color() == colors.BLUE
    assert prefs.file_value(".arrow.width") == "3.0"
    assert prefs.file_value(".arrow.size") == "14.0"
    assert prefs.file_value(".arrow.style") == "0"


def test_toolbar_set_tool_updates_state_repaints_and_notifies_listener():
    repainted = []
    events = []

    class _Listener:
        def event_occurred(self, event_id):
            events.append(event_id)

    toolbar.repaint_listener = lambda x, y, w, h: repainted.append((x, y, w, h))
    IJ.add_event_listener(_Listener())

    assert toolbar.get_tool_id() == toolbar.RECTANGLE
    toolbar.set_tool(toolbar.OVAL)
    assert toolbar.get_tool_id() == toolbar.OVAL
    assert toolbar.get_tool_name() == "oval"
    assert event_listener.TOOL_CHANGED in events
    assert len(repainted) >= 2

    toolbar.set_tool(toolbar.WAND)
    assert toolbar.get_tool_id() == toolbar.WAND
    assert toolbar.get_tool_name() == "wand"

    toolbar.set_tool("arrow")
    assert toolbar.get_tool_id() == toolbar.LINE
    assert toolbar.get_tool_name() == "arrow"

    # UNUSED maps to CUSTOM1 and creates "Spare tool" when empty (:853-862).
    toolbar.set_tool(toolbar.UNUSED)
    assert toolbar.get_tool_id() == toolbar.CUSTOM1
    assert toolbar.names[toolbar.CUSTOM1] == "Spare tool"
