"""Live multi-channel active toggling in `Channels Tool` (`ij1/channels.py` & `ui/channels.py`).

Covers Brief B18-1:
  1. 2-, 3-, and 4-channel `CompositeImage` toggling individual channels off/on via
     `ij1/channels.checkbox_toggled` and verifying `composite_image.get_image_rgb(imp)`
     pixel values, in-place `active[]` updates, all-inactive IJ1 1.54p behavior
     (`Channels.java:254-264` has no all-inactive guard), and repaint callbacks.
  2. `COLOR` and `GRAYSCALE` mode checkbox behavior (`Channels.java:266` selects channel
     `i+1` regardless of check state, updates `active[]` to single-channel mask, and
     renders the selected channel).
  3. Headless `ChannelsWindow` (`QT_QPA_PLATFORM=offscreen`, never calling `.show()`)
     syncing checkboxes from `imp.active_channels` in `update_from_image()` and toggling
     via Qt widget signals with zero re-entrant signal loops.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import channels, composite_image, executer
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.channels import ChannelsWindow


@pytest.fixture(autouse=True)
def _clean_channels_state():
    WindowManager.reset()
    channels.instance = None
    channels.location = None
    yield
    if channels.instance is not None:
        channels.instance.close()
    WindowManager.reset()
    channels.instance = None
    channels.location = None


@pytest.fixture
def channels_listening(app):
    """Install headless `ChannelsWindow` listener (never calls `.show()`)."""
    saved = channels.show_listener
    channels.show_listener = lambda: ChannelsWindow()
    try:
        yield
    finally:
        channels.show_listener = saved


def _make_composite(channel_values, mode=composite_image.COMPOSITE, shape=(4, 4)):
    """Build an 8-bit multi-channel `CompositeImage` with constant per-channel planes.

    Default `composite_image.COLORS`:
      ch 0 = Red (255, 0, 0)
      ch 1 = Green (0, 255, 0)
      ch 2 = Blue (0, 0, 255)
      ch 3 = White (255, 255, 255)
    """
    n_channels = len(channel_values)
    planes = np.stack(
        [np.full(shape, val, dtype=np.uint8) for val in channel_values],
        axis=0,
    )
    imp = ImagePlus.from_array(f"comp{n_channels}", planes)
    imp.set_dimensions(n_channels, 1, 1)
    return composite_image.wrap(imp, mode)


def _rgb(packed: int) -> tuple[int, int, int]:
    """Unpack `0xFFrrggbb` into `(r, g, b)`."""
    val = int(packed)
    return ((val >> 16) & 0xFF, (val >> 8) & 0xFF, val & 0xFF)


# ===========================================================================
# 1. Multi-channel COMPOSITE toggling (2-, 3-, and 4-channel)
# ===========================================================================

def test_two_channel_composite_toggling_and_all_inactive_behavior():
    """2-channel (Red + Green) composite toggling updates pixels and matches IJ1 1.54p."""
    imp = _make_composite([200, 120], composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)

    repaints = []
    imp.repaint_listener = repaints.append

    # Initially both channels active -> (200, 120, 0)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 120, 0)

    # Turn off red (ch 0) -> only green remains
    channels.checkbox_toggled(0, False)
    assert composite_image.get_active_channels(imp)[:2] == [False, True]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 120, 0)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 120, 0)
    assert len(repaints) == 1

    # Turn off green (ch 1) as well -> IJ1 1.54p (Channels.java:254-264) allows all
    # channels inactive; SUM projection renders black (0, 0, 0).
    channels.checkbox_toggled(1, False)
    assert composite_image.get_active_channels(imp)[:2] == [False, False]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 0, 0)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 0, 0)
    assert len(repaints) == 2

    # Turn red back on -> (200, 0, 0)
    channels.checkbox_toggled(0, True)
    assert composite_image.get_active_channels(imp)[:2] == [True, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 0, 0)

    # Turn green back on -> original (200, 120, 0) restored
    channels.checkbox_toggled(1, True)
    assert composite_image.get_active_channels(imp)[:2] == [True, True]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 120, 0)
    assert len(repaints) == 4


def test_three_channel_composite_isolates_each_color_and_preserves_position():
    """3-channel (R, G, B) toggling removes/restores each channel without moving position."""
    imp = _make_composite([200, 150, 90], composite_image.COMPOSITE)
    imp.set_position(2, 1, 1)
    WindowManager.set_current_image(imp)

    active_ref = composite_image.get_active_channels(imp)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 150, 90)

    # Turn off red -> (0, 150, 90)
    channels.checkbox_toggled(0, False)
    assert composite_image.get_active_channels(imp) is active_ref, "mutated in-place like ij1"
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 150, 90)
    assert imp.position == (2, 1, 1), "COMPOSITE toggle must not change current channel"

    # Turn off blue -> (0, 150, 0)
    channels.checkbox_toggled(2, False)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 150, 0)

    # Turn off green -> all inactive -> black
    channels.checkbox_toggled(1, False)
    assert active_ref[:3] == [False, False, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 0, 0)

    # Turn red and blue back on -> (200, 0, 90)
    channels.checkbox_toggled(0, True)
    channels.checkbox_toggled(2, True)
    assert active_ref[:3] == [True, False, True]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 0, 90)
    assert imp.position == (2, 1, 1)


def test_four_channel_composite_white_contribution_and_projections():
    """4-channel (R, G, B, White) toggling removes/restores white channel across projections."""
    imp = _make_composite([100, 80, 60, 40], composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)

    # Default SUM: R=100+40=140, G=80+40=120, B=60+40=100
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (140, 120, 100)

    # Turn off ch 3 (White) -> (100, 80, 60)
    channels.checkbox_toggled(3, False)
    assert composite_image.get_active_channels(imp)[:4] == [True, True, True, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (100, 80, 60)

    # Turn off ch 0 (Red) too -> (0, 80, 60)
    channels.checkbox_toggled(0, False)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 80, 60)

    # Turn off remaining channels -> all 4 off -> black in SUM and MAX, white in MIN/INVERT
    channels.checkbox_toggled(1, False)
    channels.checkbox_toggled(2, False)
    assert composite_image.get_active_channels(imp)[:4] == [False, False, False, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 0, 0)

    imp.set_prop(channels.PROJECTION_PROP, "Max")
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (0, 0, 0)

    imp.set_prop(channels.PROJECTION_PROP, "Min")
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (255, 255, 255)

    imp.set_prop(channels.PROJECTION_PROP, "Invert")
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (255, 255, 255)

    # Re-enable ch 3 (White) under SUM -> (40, 40, 40)
    imp.set_prop(channels.PROJECTION_PROP, "Sum")
    channels.checkbox_toggled(3, True)
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (40, 40, 40)


# ===========================================================================
# 2. COLOR and GRAYSCALE mode checkbox behavior
# ===========================================================================

def test_color_mode_checkbox_selects_channel_and_updates_active_states():
    """In COLOR mode, toggling any box selects channel i+1 and renders its LUT."""
    imp = _make_composite([200, 150, 90], composite_image.COLOR)
    WindowManager.set_current_image(imp)
    repaints = []
    imp.repaint_listener = repaints.append

    assert channels.active_states(imp, 3) == [True, False, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 0, 0)

    # Checking box 1 selects channel 2 (Green)
    channels.checkbox_toggled(1, True)
    assert imp.position[0] == 2
    assert channels.active_states(imp, 3) == [False, True, False]
    assert composite_image.get_active_channels(imp)[:3] == [False, True, False]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 150, 0)
    assert len(repaints) == 1

    # Unticking box 2 still selects channel 3 (Blue) — `checked` is unread in IJ1 :266
    channels.checkbox_toggled(2, False)
    assert imp.position[0] == 3
    assert channels.active_states(imp, 3) == [False, False, True]
    assert composite_image.get_active_channels(imp)[:3] == [False, False, True]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 0, 90)
    assert len(repaints) == 2


def test_grayscale_mode_checkbox_selects_channel_and_renders_grey():
    """In GRAYSCALE mode, checkboxes select the active channel and render greyscale."""
    imp = _make_composite([200, 150, 90], composite_image.GRAYSCALE)
    WindowManager.set_current_image(imp)

    assert channels.active_states(imp, 3) == [True, False, False]
    assert _rgb(composite_image.get_image_rgb(imp)[0, 0]) == (200, 200, 200)

    channels.checkbox_toggled(1, False)
    assert imp.position[0] == 2
    assert channels.active_states(imp, 3) == [False, True, False]
    assert _rgb(imp._composite_rgb[0, 0]) == (150, 150, 150)

    channels.checkbox_toggled(2, True)
    assert imp.position[0] == 3
    assert channels.active_states(imp, 3) == [False, False, True]
    assert _rgb(imp._composite_rgb[0, 0]) == (90, 90, 90)


# ===========================================================================
# 3. Headless ChannelsWindow syncing and signal-loop safety
# ===========================================================================

def test_headless_channels_window_syncs_from_active_channels_without_reentry(channels_listening):
    """`ChannelsWindow.update_from_image()` syncs boxes from `active_channels` silently."""
    imp = _make_composite([200, 150, 90], composite_image.COMPOSITE)
    composite_image.set_active_channels(imp, [True, False, True])
    WindowManager.set_current_image(imp)

    executer.run("Channels Tool...")
    win = channels.instance
    assert len(win.checkbox) == 3
    assert [b.isChecked() for b in win.checkbox] == [True, False, True]

    # Spy on `_checkbox_toggled` to prove programmatic sync emits no re-entrant signal
    calls = []
    orig = win._checkbox_toggled

    def spy(index, checked):
        calls.append((index, checked))
        return orig(index, checked)

    win._checkbox_toggled = spy

    composite_image.set_active_channels(imp, [False, True, False])
    channels.update_channels()
    assert [b.isChecked() for b in win.checkbox] == [False, True, False]
    assert calls == [], "update_from_image must block signals and never re-enter toggle"


def test_headless_channels_window_widget_toggle_updates_image_without_loop(channels_listening):
    """Toggling a `QCheckBox` updates `active_channels`, RGB pixels, and repaints once."""
    imp = _make_composite([200, 150, 90], composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)
    repaints = []
    imp.repaint_listener = repaints.append

    executer.run("Channels Tool...")
    win = channels.instance
    assert [b.isChecked() for b in win.checkbox] == [True, True, True]

    calls = []
    orig = win._checkbox_toggled

    def spy(index, checked):
        calls.append((index, checked))
        return orig(index, checked)

    win._checkbox_toggled = spy

    # Uncheck box 0 via Qt widget signal
    win.checkbox[0].setChecked(False)
    assert calls == [(0, False)], "toggling a checkbox fires handler exactly once"
    assert composite_image.get_active_channels(imp)[:3] == [False, True, True]
    assert [b.isChecked() for b in win.checkbox] == [False, True, True]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 150, 90)
    assert len(repaints) == 1

    # Uncheck boxes 1 and 2 via Qt widget signals -> all inactive, black image
    win.checkbox[1].setChecked(False)
    win.checkbox[2].setChecked(False)
    assert calls == [(0, False), (1, False), (2, False)]
    assert [b.isChecked() for b in win.checkbox] == [False, False, False]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 0, 0)
    assert len(repaints) == 3

    # Re-check box 2 -> blue channel returns
    win.checkbox[2].setChecked(True)
    assert calls == [(0, False), (1, False), (2, False), (2, True)]
    assert [b.isChecked() for b in win.checkbox] == [False, False, True]
    assert _rgb(imp._composite_rgb[0, 0]) == (0, 0, 90)
    assert len(repaints) == 4


def test_headless_channels_window_color_and_grayscale_sync_and_mode_switch(app):
    """Standalone `ChannelsWindow` syncs checkboxes across COLOR/GRAYSCALE/COMPOSITE modes."""
    imp = _make_composite([200, 150, 90], composite_image.COLOR)
    WindowManager.set_current_image(imp)

    win = ChannelsWindow()
    try:
        assert [b.isChecked() for b in win.checkbox] == [True, False, False]
        assert win.choice.currentIndex() == channels.COLOR

        calls = []
        orig = win._checkbox_toggled

        def spy(index, checked):
            calls.append((index, checked))
            return orig(index, checked)

        win._checkbox_toggled = spy

        # Select channel 3 by checking box 2 -> box 0 unchecks silently, no loop
        win.checkbox[2].setChecked(True)
        assert calls == [(2, True)]
        assert imp.position[0] == 3
        assert [b.isChecked() for b in win.checkbox] == [False, False, True]

        # Clicking the already-checked box 2 keeps channel 3 selected and box 2 checked
        win.checkbox[2].setChecked(False)
        assert calls == [(2, True), (2, False)]
        assert imp.position[0] == 3
        assert [b.isChecked() for b in win.checkbox] == [False, False, True]

        # Switching to GRAYSCALE via Choice keeps channel 3 checked, no toggle signal
        win.choice.setCurrentIndex(channels.GRAY)
        assert imp.display_mode == composite_image.GRAYSCALE
        assert [b.isChecked() for b in win.checkbox] == [False, False, True]
        assert len(calls) == 2

        # Switching to COMPOSITE via Choice resets all active channels to True
        win.choice.setCurrentIndex(channels.COMP)
        assert imp.display_mode == composite_image.COMPOSITE
        assert [b.isChecked() for b in win.checkbox] == [True, True, True]
        assert len(calls) == 2
    finally:
        win.close()
