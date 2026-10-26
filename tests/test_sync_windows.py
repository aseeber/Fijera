"""`Analyze ▸ Tools ▸ Synchronize Windows` — #547.

    Synchronize Windows    ij.plugin.frame.SyncWindows    runs

The third of [#329](https://github.com/aseeber/PyFiji/issues/329)'s three rows to land and the
second of them to run. `tests/test_analyze_tools_rows.py` owns what the three have in common
and still asserts everything this row's *reading* rests on — the stopping statement, the
window-title-is-the-label fact, the fork census, the checkbox parity, the `static Point`. This
file owns what the row now **does**.

WHAT IS GRADED AGAINST WHAT
===========================
* `command-effects.tsv:373` is the committed cell and its only key is `wins`. §1 drives the
  label through `executer.run` and asserts the window appears under the name the cell quotes —
  the same shape `tests/test_frame_commands.py` grades, and the strongest assertion available
  for a row whose whole effect is a window.
* The **broadcast** has no cell at all: `command_survey.snapshot` records one image's state and
  this row's behaviour is a *relation between two*, so §4 grades it against
  `SyncWindows.java:153-214` and `StackWindow.java:149-166` read as a pair. That is weaker than
  a reference and it is the strongest thing there is here; it is stated rather than implied.
* Three claims this landing makes about **ij1** — that `boundingRect`, `getImageTitleFromVector`
  and `getIndexOfImage` have no caller, and that `StackWindow` is the only publisher — are
  derived from the pinned 1.54p tree in §7 rather than restated.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_analyze_tools_rows.py`'s `needs_tree` idiom and for its reason.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest
from PySide6.QtWidgets import QWidget

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                    # noqa: E402

from pyfiji.ij1 import executer, image_stack, image_plus, sync_windows   # noqa: E402
from pyfiji.ij1.ij import IJ                                   # noqa: E402
from pyfiji.ij1.window_manager import WindowManager            # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(not (JAVA / "plugin" / "frame").exists(),
                                reason="build/ij1src is not unpacked")

LABEL = "Synchronize Windows"


@pytest.fixture(autouse=True)
def _empty_registry():
    """`tests/test_frame_commands.py`'s fixture, with the second static.

    Reset **before** as well as after, which the `_no_leaked_*` family deliberately does not
    do: those exist so a test can look at what it registered, and this one exists so a test
    can start from an empty desktop. `location` is in it because it is a `java.awt.Point` that
    outlives a window — see `tests/conftest.py::_no_leaked_sync_windows_door`.
    """
    WindowManager.reset()
    sync_windows.instance = None
    sync_windows.location = None
    yield
    WindowManager.reset()
    sync_windows.instance = None
    sync_windows.location = None


@pytest.fixture
def listening(app):
    """Install the door for one test, as the application installs it for a session."""
    from pyfiji.ui.sync_windows import SyncWindowsWindow

    sync_windows.show_listener = SyncWindowsWindow
    try:
        yield
    finally:
        sync_windows.show_listener = None


def z_stack(title, depth=8):
    """A plain z-stack: one channel, `depth` slices, one frame."""
    return image_stack.image_of(title, image_stack.create(16, 16, depth, 8))


def shown(app, imp):
    """An image with a `ui/stack_window.StackWindow` on it, registered.

    `ImagePlus.show` goes through `image_plus.show_listener` and a `MainWindow`; this builds
    the window the row needs and nothing else, which is `tests/test_frame_commands.py`'s
    arrangement for a window that must exist without an application around it.

    `install_image` is the third statement because `ui/command_thread.Marshal` is what points
    `repaint_listener` at the repaint signal, and without it `ImagePlus.set_slice` moves the
    model and tells no widget — which is the difference this file's repaint test is about.
    """
    from pyfiji.ui.command_thread import marshal
    from pyfiji.ui.stack_window import StackWindow

    WindowManager.add_image(imp)
    imp.win = StackWindow(app, imp)
    marshal().install_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. The committed cell
# ---------------------------------------------------------------------------

def test_the_row_opens_the_window_the_committed_cell_names(app, listening):
    """`command-effects.tsv:373` — `wins=Results|Synchronize Windows`, both specimens.

    The cell's `wins` term is `WindowManager.getNonImageTitles()` joined, so this is that
    list before and after. **The name is the label**, which is the one of this submenu's three
    rows where that is true (`ij1/sync_windows.py`'s module docstring, and
    `tests/test_analyze_tools_rows.py:603` which derives it for all three).
    """
    assert WindowManager.get_non_image_titles() == ()
    executer.run(LABEL)
    assert WindowManager.get_non_image_titles() == (LABEL,)
    assert sync_windows.instance is not None
    assert sync_windows.instance.get_title() == LABEL


def test_the_row_no_longer_declares_a_gap_and_declares_a_command(app):
    """The partition's move: `NeedsMechanism` → `runs`.

    `executer._register_module` reads `MENU_GAPS` first and `MENU_ROWS` second and `_claim`
    refuses a label declared twice, so this is also the assertion that the old table is gone
    rather than shadowed.
    """
    assert not hasattr(sync_windows, "MENU_GAPS")
    assert not hasattr(sync_windows, "NOT_TRANSCRIBED_SENTENCE")
    assert LABEL not in executer.MECHANISM_GAPS
    assert sync_windows.MENU_ROWS == {LABEL: ""}
    assert executer.COMMANDS[LABEL][0] is sync_windows.SyncWindows


def test_the_absence_this_landing_keeps_buys_no_vocabulary(app):
    """`MOUSE_SYNC_ABSENT` is a sentence at a site and **not** a mechanism entry.

    #535's rule is that a mechanism name is bought by a label, and no label rests on this one:
    the row runs. So nothing in `MECHANISM_NAMES` matches the sentence and `command_survey`'s
    queue does not grow — which is what makes it a divergence rather than a refusal.

    **The subject moved at [#614](https://github.com/aseeber/PyFiji/issues/614) and the
    assertion moved with it.** It used to be `"ImageCanvas" in MOUSE_SYNC_ABSENT`, because
    the sentence named `ij.gui.ImageCanvas`' mouse registry and said a `QWidget` had no
    counterpart for it. That registry exists now — `ij1/awt_listener.ListenerRegistries`,
    mixed into `ij1/image_canvas.ImageCanvas` — so `:830-831` is two calls this port can
    make, and the sentence names what is actually left: `drawSyncCursor` writes a `ShapeRoi`
    into an overlay `ui/canvas.py` does not paint. The module docstring's own measurement
    said so before the registry landed; nothing but a landing on the other half came back to
    read it.
    """
    assert "drawSyncCursor" in sync_windows.MOUSE_SYNC_ABSENT
    assert "ImageCanvas" not in sync_windows.MOUSE_SYNC_ABSENT
    assert cs.mechanism_named(sync_windows.MOUSE_SYNC_ABSENT) is None
    assert LABEL not in cs.live_refusals()
    # The two calls the old sentence said could not be made.
    from pyfiji.ij1 import image_canvas

    assert hasattr(image_canvas.ImageCanvas, "add_mouse_motion_listener")
    assert hasattr(image_canvas.ImageCanvas, "add_mouse_listener")


def test_a_second_click_raises_the_window_rather_than_opening_a_second(app, listening,
                                                                       monkeypatch):
    """`:94-97` — `WindowManager.toFront(instance); return;`.

    The static is `:81`'s and `window_manager.to_front` is `:95`'s **static** helper rather
    than `instance.to_front()`, which is what ij1 writes — so the raise is recorded at that
    function rather than at `PlugInFrame.pending_front`. **That is not a convenience**: the
    flag is consumed by `ui/main_window._front` the moment the signal is delivered, and the
    signal is direct on this thread, so a test reading the flag passes alone and fails behind
    any test that has built a `MainWindow`. It did, before this line was written this way.
    """
    from pyfiji.ij1 import window_manager

    executer.run(LABEL)
    first = sync_windows.instance

    raised = []
    monkeypatch.setattr(window_manager, "to_front", raised.append)
    executer.run(LABEL)
    assert raised == [first]                                   # :95
    assert sync_windows.instance is first
    assert WindowManager.get_non_image_titles() == (LABEL,)


def test_the_window_carries_six_checkboxes_and_two_buttons_in_ij1s_order(app, listening):
    """`:707-752`, read off the widget rather than off the tuple it was built from."""
    executer.run(LABEL)
    win = sync_windows.instance
    assert [(name, box.isChecked()) for name, box in win.checkboxes.items()] == list(
        sync_windows.CONTROL_CHECKBOXES)
    assert sum(state for _, state in sync_windows.CONTROL_CHECKBOXES) == 5


def test_the_window_registers_with_both_listener_registries_and_leaves_both(app, listening):
    """`:111-112` and `:612-613` — #538's two registries, subscribed and unsubscribed.

    **The unsubscribe is load-bearing**, which `ui/sync_windows.SyncWindowsWindow.close`
    carries: a window left in either list outlives its own close and keeps broadcasting.
    """
    executer.run(LABEL)
    win = sync_windows.instance
    assert win in image_plus.get_listeners()
    assert win in executer._command_listeners
    win.close()
    assert win not in image_plus.get_listeners()
    assert win not in executer._command_listeners
    assert sync_windows.instance is None
    assert WindowManager.get_non_image_titles() == ()


def test_the_row_records_IJ_register_the_way_paste_control_does(app, listening):
    """`:104` — `IJ.register(this.getClass())`, the **third** row in the tree to make it."""
    before = list(IJ.registered)
    executer.run(LABEL)
    assert IJ.registered[len(before):] == [sync_windows.SyncWindows]


# ---------------------------------------------------------------------------
# 2. The list
# ---------------------------------------------------------------------------

def test_the_list_holds_every_open_image_and_the_empty_arm_is_a_label(app, listening):
    """`:646-697` — the `java.awt.List` arm and the `java.awt.Label` arm.

    `window_list` answers four `None`s when `WindowManager.getIDList()` is `null` (`:690-696`),
    which is the arm that also clears `vwins`, and the window shows a label instead.
    """
    executer.run(LABEL)
    win = sync_windows.instance
    assert win.list.isVisibleTo(win) is False
    assert win.empty.isVisibleTo(win) is True
    assert win.v_list_map is None

    shown(app, z_stack("a.tif"))
    shown(app, z_stack("b.tif"))
    win.update_window_list()
    assert [win.list.item(i).text() for i in range(win.list.count())] == ["a.tif", "b.tif"]
    assert win.list.isVisibleTo(win) is True
    assert win.empty.isVisibleTo(win) is False


def test_the_visible_row_count_is_the_image_count_capped_at_ten(app):
    """`:655-659` — a height, not a cap. Eleven images make a ten-row list of eleven rows."""
    assert sync_windows.visible_rows([]) == 0
    assert sync_windows.visible_rows(["a"] * 3) == 3
    assert sync_windows.visible_rows(["a"] * 11) == 10
    assert sync_windows.MAX_VISIBLE_ROWS == 10


def test_an_image_opening_or_closing_rebuilds_the_list(app, listening):
    """`:619-626` — `imageOpened` and `imageClosed` are one statement each.

    Driven through `ImagePlus.notify_listeners`, which is where #538 put the publishers, so
    this is the registry doing the work rather than the test calling the callback.
    """
    executer.run(LABEL)
    win = sync_windows.instance
    a = shown(app, z_stack("a.tif"))
    a.notify_listeners(image_plus.OPENED)
    assert [win.list.item(i).text() for i in range(win.list.count())] == ["a.tif"]

    WindowManager.remove_image(a)
    a.notify_listeners(image_plus.CLOSED)
    assert win.list.count() == 0
    assert win.v_list_map is None


def test_closing_a_ticked_image_unticks_it(app, listening):
    """`:676-682` — the clean-up loop, which is the half of `buildWindowList` that is not a
    widget and the reason a broadcast cannot be aimed at a closed window."""
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    assert win.vwins == [a.id, b.id]

    WindowManager.remove_image(b)
    b.notify_listeners(image_plus.CLOSED)
    assert win.vwins == [a.id]


def test_the_two_buttons_tick_and_untick_every_row(app, listening):
    """`:553-565` — *Synchronize All* and *Unsynchronize All*, and the deselect at `:853-854`."""
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    executer.run(LABEL)
    win = sync_windows.instance

    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    assert win.vwins == [a.id, b.id]
    assert len(win.list.selectedIndexes()) == 2

    win._action_performed(sync_windows.CONTROL_BUTTONS[1])
    assert win.vwins == []
    assert win.list.selectedIndexes() == []


def test_a_selection_in_the_list_is_what_vwins_is_rebuilt_from(app, listening):
    """`:581-592` — ij1 unticks everything and re-reads the widget, both edges.

    The selection is written with signals live here, which is what the user does; the only
    writes that block them are the rebuild and the two buttons.
    """
    a = shown(app, z_stack("a.tif"))
    shown(app, z_stack("b.tif"))
    executer.run(LABEL)
    win = sync_windows.instance

    win.list.item(0).setSelected(True)
    assert win.vwins == [a.id]
    win.list.item(0).setSelected(False)
    assert win.vwins == []


def test_a_rebuild_keeps_the_ticks_and_does_not_re_enter_the_selection_handler(app, listening):
    """`:671-673` — the restored selection, written with `blockSignals`.

    Without the block, every restored row would run `_selection_changed`, which unticks
    everything and re-reads a half-written widget. The assertion that it did not is that
    `vwins` still holds **both** ids after a rebuild that restores them one at a time.
    """
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    win.update_window_list()
    assert win.vwins == [a.id, b.id]
    assert sorted(i.row() for i in win.list.selectedIndexes()) == [0, 1]


def test_a_locked_image_is_not_touched(app, listening):
    """`:939` — `if (imp.isLocked()) return null`, ij1's own comment: *"must not touch locked
    windows"*. The one guard in this class about another command."""
    a = shown(app, z_stack("a.tif"))
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    assert sync_windows.get_image_from_vector(win, 0) is a
    a.lock()
    assert sync_windows.get_image_from_vector(win, 0) is None


# ---------------------------------------------------------------------------
# 3. The two coupled checkboxes, :594-602
# ---------------------------------------------------------------------------

def test_clearing_image_coordinates_clears_image_scaling(app, listening):
    """`:594-597` — the DESELECTED edge."""
    executer.run(LABEL)
    win = sync_windows.instance
    win.checkboxes["Image scaling"].setChecked(True)
    assert win.image_coordinates is True
    win.checkboxes["Image coordinates"].setChecked(False)
    assert win.image_scaling is False


def test_setting_image_scaling_sets_image_coordinates_and_clearing_it_does_not(app, listening):
    """`:599-602` — the SELECTED edge, and the asymmetry that is the whole of the pair."""
    executer.run(LABEL)
    win = sync_windows.instance
    win.checkboxes["Image coordinates"].setChecked(False)
    win.checkboxes["Image scaling"].setChecked(True)
    assert win.image_coordinates is True

    win.checkboxes["Image scaling"].setChecked(False)
    assert win.image_coordinates is True


# ---------------------------------------------------------------------------
# 4. The broadcast
# ---------------------------------------------------------------------------

def test_a_z_selector_drag_moves_every_ticked_window(app, listening):
    """The row's whole point, end to end.

    `ui/stack_window.StackWindow._selector_moved` → `_sync_windows` (`StackWindow.java:146`)
    → `sync_windows.set_z` (`:161`) → `display_changed` (`:184-197`) → `imp.setZ` on each
    other ticked image. Driven by writing the **bar**, because that is what a drag does and
    because `_sync_windows` reads `getValue()` off the selector rather than off the event.
    """
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    assert (a.current_slice, b.current_slice) == (1, 1)
    a.win.z_selector.bar.setValue(5)
    assert (a.current_slice, b.current_slice) == (5, 5)


def test_an_untiked_window_does_not_follow(app, listening):
    """The control for the test above: `Unsynchronize All` and the same drag."""
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    win._action_performed(sync_windows.CONTROL_BUTTONS[1])

    a.win.z_selector.bar.setValue(5)
    assert (a.current_slice, b.current_slice) == (5, 1)


def test_sync_z_slices_is_the_checkbox_that_gates_it(app, listening):
    """`:184` — `cSlice.getState()`, the second box and the one this row is named for."""
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    win.checkboxes["Sync z-slices"].setChecked(False)

    a.win.z_selector.bar.setValue(5)
    assert (a.current_slice, b.current_slice) == (5, 1)


def test_an_event_from_a_window_that_is_not_the_front_one_is_dropped(app, listening):
    """`:169` — `if (!iwc.equals(source)) return`, the statement that makes this a filter.

    `WindowManager.getCurrentImage().getWindow()` is the comparison, so pointing the registry
    at `b` and sending an event from `a`'s window broadcasts nothing at all.
    """
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    WindowManager.set_current_image(b)
    sync_windows.display_changed(
        win, sync_windows.DisplayChangeEvent(a.win, sync_windows.Z, 5))
    assert (a.current_slice, b.current_slice) == (1, 1)


def test_with_no_window_open_the_publisher_costs_one_read(app):
    """`StackWindow.java:150` — `if (SyncWindows.getInstance()==null) return`.

    The reason this publisher could be wired at any time in the last 500 tickets and the reason
    it costs a user with no sync window nothing. No `listening` fixture: there is no door.
    """
    a = shown(app, z_stack("a.tif"))
    assert sync_windows.get_instance() is None
    a.win.z_selector.bar.setValue(4)
    assert a.current_slice == 4


def test_the_z_selector_sends_setC_setT_or_setZ_by_which_axis_spans_the_stack(
        app, listening, monkeypatch):
    """`StackWindow.java:154-161` — one selector, three events.

    A 6-channel 1-slice 1-frame image and a 1×1×6 image both put their single selector in the
    z slot (`ij1.image_window.selector_label` is the same reading from the labelling end), so
    the fan-out is what keeps a channel drag from arriving as a slice change.

    The three statics are recorded rather than driven, because what is under test is **which
    one the sender picks** and not what the receiver does with it — `display_changed`'s own
    arms are the three tests above.
    """
    channels = image_stack.image_of("c.tif", image_stack.create(16, 16, 6, 8))
    channels.set_dimensions(6, 1, 1)
    frames = image_stack.image_of("t.tif", image_stack.create(16, 16, 6, 8))
    frames.set_dimensions(1, 1, 6)
    plain = z_stack("z.tif", 6)
    for imp in (channels, frames, plain):
        shown(app, imp)

    executer.run(LABEL)
    for imp in (channels, frames, plain):
        # Blocked, because a live `setValue` runs `_selector_moved`, which calls the method
        # under test on its own — and for the plain stack it would be counted twice.
        blocked = imp.win.z_selector.bar.blockSignals(True)
        imp.win.z_selector.bar.setValue(3)
        imp.win.z_selector.bar.blockSignals(blocked)

    sent = []
    for name in ("set_c", "set_z", "set_t"):
        monkeypatch.setattr(sync_windows, name,
                            lambda source, value, n=name: sent.append((n, value)))
    for imp in (channels, frames, plain):
        imp.win._sync_windows(imp.win.z_selector)
    assert sent == [("set_c", 3), ("set_t", 3), ("set_z", 3)]


def test_a_one_slice_many_frame_image_receives_a_z_event_as_a_frame_change(app, listening):
    """`:190-193` — the receiver's own branch, which is not the sender's test.

    A 1-channel 1-slice 5-frame image has nothing on its z axis, so a `setZ` broadcast lands on
    `setT` instead. `ij1/sync_windows.display_changed` carries the one shape where the two
    tests disagree.
    """
    a = z_stack("a.tif", 5)
    b = image_stack.image_of("b.tif", image_stack.create(16, 16, 5, 8))
    b.set_dimensions(1, 1, 5)
    shown(app, a)
    shown(app, b)
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    sync_windows.display_changed(
        win, sync_windows.DisplayChangeEvent(a.win, sync_windows.Z, 4))
    assert b.position == (1, 1, 4)


def test_the_broadcast_repaints_and_not_only_the_model(app, listening):
    """`ImagePlus.setPosition:1870`'s `setSlice`, which `image_plus.set_position` leaves to its
    caller and `sync_windows.set_display_position` puts back.

    Without it the other window's model moves and its slider does not, which is the whole
    difference between a synchronised window and a synchronised number.
    """
    a = z_stack("a.tif")
    b = z_stack("b.tif")
    shown(app, a)
    shown(app, b)
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    a.win.z_selector.bar.setValue(6)
    assert b.win.z_selector.bar.value() == 6


# ---------------------------------------------------------------------------
# 5. CommandListener, :1029-1060
# ---------------------------------------------------------------------------

def test_the_command_listener_returns_the_command_unchanged(app, listening):
    """`:1059` — `return command`, which `Executer.java:57-63` requires.

    A listener that returned `None` would cancel every command in the session.
    """
    executer.run(LABEL)
    win = sync_windows.instance
    for command in ("In [+]", "Out [-]", "Close", "Synchronize Windows"):
        assert win.command_executing(command) == command


def test_a_zoom_reaches_the_other_ticked_windows_only_with_image_scaling_on(app, listening):
    """`:1030` — the gate is `cScaling`, which opens **clear**.

    Five of the six boxes open ticked and the one that gates the only thing this registry buys
    is the sixth, which is the surprising half of `ij1/sync_windows.command_executing`.
    """
    a = shown(app, z_stack("a.tif"))
    b = shown(app, z_stack("b.tif"))
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])

    before = b.get_canvas().get_magnification()
    assert win.image_scaling is False
    win.command_executing("In [+]")
    assert b.get_canvas().get_magnification() == before

    win.checkboxes["Image scaling"].setChecked(True)
    win.command_executing("In [+]")
    assert b.get_canvas().get_magnification() > before


def test_the_zoom_broadcast_skips_the_window_the_command_is_for(app, listening):
    """`:1047` — `if (ic!=cic)`. The front window zooms through its own command a moment later
    and would otherwise zoom twice."""
    a = shown(app, z_stack("a.tif"))
    shown(app, z_stack("b.tif"))
    WindowManager.set_current_image(a)
    executer.run(LABEL)
    win = sync_windows.instance
    win._action_performed(sync_windows.CONTROL_BUTTONS[0])
    win.checkboxes["Image scaling"].setChecked(True)

    before = a.get_canvas().get_magnification()
    win.command_executing("In [+]")
    assert a.get_canvas().get_magnification() == before


# ---------------------------------------------------------------------------
# 6. The static Point, :82 / :105-108 / :1022
# ---------------------------------------------------------------------------

def test_the_window_records_its_position_on_the_first_open_and_restores_it_after(app,
                                                                                listening):
    """`:105-108` and `:1022`, and **neither arm centres** — see `ij1/sync_windows.py`.

    `ui/channels.py:354-380` is the same two-arm shape with `GUI.centerOnImageJScreen` in the
    null arm; this one calls `getLocation()` there instead, which is the difference the module
    docstring is about.
    """
    assert sync_windows.location is None
    executer.run(LABEL)
    first = sync_windows.instance
    first.move(321, 123)
    first.close()
    assert sync_windows.location == (321, 123)

    executer.run(LABEL)
    assert (sync_windows.instance.frameGeometry().x(),
            sync_windows.instance.frameGeometry().y()) == (321, 123)


@needs_tree
def test_neither_arm_of_the_location_branch_centres():
    """The reading above, taken off the pinned tree rather than restated.

    `GUI.center` appears nowhere in `SyncWindows.java`, where `Channels.java:125` has it.
    """
    source = (JAVA / "plugin" / "frame" / "SyncWindows.java").read_text(encoding="utf-8")
    assert "location = getLocation();" in source
    assert "setLocation(location);" in source
    assert "centerOnImageJScreen" not in source
    assert "Prefs.saveLocation" not in source


# ---------------------------------------------------------------------------
# 7. Three claims about ij1, derived
# ---------------------------------------------------------------------------

@needs_tree
def test_three_methods_of_this_class_have_no_caller_in_the_whole_tree():
    """`boundingRect` (`:761`), `getImageTitleFromVector` (`:945`) and `getIndexOfImage`
    (`:962`).

    Each appears exactly once in the 1.54p tree, at its own declaration — so `RSZ`, `SZ` and
    `SCALE` are read only inside a method nothing calls, and `SyncWindows` grew an API for a
    plugin that was never written. `ij1/sync_windows.py` transcribes all three and says so.
    """
    hits = {name: 0 for name in ("boundingRect", "getImageTitleFromVector",
                                 "getIndexOfImage")}
    for path in JAVA.rglob("*.java"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for name in hits:
            hits[name] += len(re.findall(r"\b" + name + r"\b", text))
    assert hits == {"boundingRect": 1, "getImageTitleFromVector": 1, "getIndexOfImage": 1}


@needs_tree
def test_stack_window_is_the_only_publisher_this_class_has():
    """`grep -rn SyncWindows ij/` outside its own file answers with one class.

    Which is why wiring one method of `ui/stack_window.py` is the whole of the publisher side,
    and why `ui/stack_window.py:42-43` could name this class as its own named gap for 511
    tickets without anything else in the tree waiting on it.
    """
    callers = set()
    for path in JAVA.rglob("*.java"):
        if path.name == "SyncWindows.java":
            continue
        if "SyncWindows" in path.read_text(encoding="utf-8", errors="replace"):
            callers.add(path.name)
    assert callers == {"StackWindow.java"}


@needs_tree
def test_the_three_statics_are_the_only_entry_to_the_broadcast():
    """`setC`, `setZ` and `setT` (`:116-138`) each build a `DisplayChangeEvent` and call
    `displayChanged`, and nothing else in the tree constructs one.

    So three of `DisplayChangeEvent`'s six type ids — `X`, `Y` and `ZOOM` — are vocabulary ij1
    reserved and never used, which `ij1/sync_windows.py` transcribes whole for that reason.
    """
    source = (JAVA / "plugin" / "frame" / "SyncWindows.java").read_text(encoding="utf-8")
    built = set(re.findall(r"new DisplayChangeEvent\([^,]+,\s*"
                           r"DisplayChangeEvent\.(\w+)", source))
    assert built == {"CHANNEL", "Z", "T"}
    declared = set(re.findall(r"public static final int (\w+) = \d+;", source))
    assert declared == {"X", "Y", "Z", "ZOOM", "T", "CHANNEL"}


# ---------------------------------------------------------------------------
# 8. Two small readings the window rests on
# ---------------------------------------------------------------------------

def test_the_title_helper_strips_tif_and_tiff_case_insensitively(app, listening):
    """`:951-955`, the dead method's one computation. Four lengths and two extensions."""
    executer.run(LABEL)
    win = sync_windows.instance
    for title, want in (("a.tif", "a"), ("a.TIFF", "a"), ("a.png", "a.png"),
                        (".tif", ""), ("ab", "ab")):
        imp = shown(app, z_stack(title))
        win.vwins = [imp.id]
        assert sync_windows.get_image_title_from_vector(win, 0) == want


def test_unfixed_is_the_value_a_bare_widget_opens_at(app):
    """`ui/sync_windows.UNFIXED` — Qt's `QWIDGETSIZE_MAX`, which PySide6 does not export.

    Read off a `QWidget` so the constant cannot go stale against the binding, which is the
    only oracle available for a number no module names.
    """
    from pyfiji.ui import sync_windows as ui_sync_windows

    maximum = QWidget().maximumSize()
    assert (maximum.width(), maximum.height()) == (ui_sync_windows.UNFIXED,
                                                   ui_sync_windows.UNFIXED)


def test_the_window_repacks_when_the_list_grows(app, listening):
    """`:790`'s second `pack()`, under `setResizable(false)`.

    AWT's `setResizable(false)` does not stop `pack()` and Qt's `setFixedSize` does, which is
    the whole reason `_repack` exists; the assertion is that a window built empty grows when
    images arrive.
    """
    executer.run(LABEL)
    win = sync_windows.instance
    empty_height = win.height()
    for n in range(6):
        shown(app, z_stack(f"i{n}.tif"))
    win.update_window_list()
    assert win.height() > empty_height
