"""PyFiji's stack window and the animation the play-pause icon starts (#38).

`test_stack_window_reference.py` diffs against what Fiji put on screen; this drives
the widget and the command. Two things are asserted here that pixels cannot show:
the **structure** — a `StackWindow` subclass chosen where ij1 chooses it, one
selector per dimension, the icon west of the bar — and the **animation**, whose
whole behaviour is a loop over slices at a rate that comes out of the team's
preferences file.

Widgets are constructed and never shown, so this displays nothing.
"""
import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                  # noqa: E402
from PySide6.QtWidgets import QApplication                     # noqa: E402

import recording_painter                                       # noqa: E402
from pyfiji.ij1 import (animator, calibration, executer,        # noqa: E402
                        image_window, prefs)
from pyfiji.ij1.ij import IJ                                   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed          # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager            # noqa: E402
from pyfiji.ui import command_thread                           # noqa: E402
from pyfiji.ui.image_window import ImageWindow                 # noqa: E402
from pyfiji.ui.main_window import MainWindow                   # noqa: E402
from pyfiji.ui.stack_window import (PlayPauseIcon, ScrollbarWithLabel,  # noqa: E402
                                    StackWindow)


@pytest.fixture(autouse=True)
def _clean(app):
    """A fresh Marshal, registry-adjacent statics and preferences per test.

    `animator.reset()` is the one that matters: `_animation_rate` stands in for a
    Java static read once, so a test that set `fps` would leak its rate into the next.

    **`calibration.reset()` joined it at #303**, and it is the same argument one module
    over: `Animation Options...` writes `Calibration.loopBackAndForth`, every `Calibration`
    built afterwards is seeded from it, and a leak would give a *later* test's fresh image a
    `loop` it never asked for. #222's shape, and the leak would be silent.
    """
    prefs.reset()
    animator.reset()
    calibration.reset()
    WindowManager.reset()
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.waits.clear()
    IJ.beeps = 0
    command_thread._marshal = None
    yield
    prefs.reset()
    animator.reset()
    calibration.reset()


def stack(n=17, w=16, h=16):
    """A plain 17-slice stack — the milestone's own shape, at a testable size."""
    a = np.arange(n * h * w, dtype=np.uint16).reshape(n, h, w) % 4000
    imp = ImagePlus.from_array("s", a)
    imp.set_display_range(0.0, 3999.0)
    return imp


def hyperstack(nc=2, nz=3, nt=4, w=16, h=16):
    """#36's `hyper234` control, which is what makes the band a *sum*.

    **`open_as_hyperstack` is part of the control, not a detail.** #36's own script sets it
    — `hyperImp.setOpenAsHyperStack(true)` at `tools/stackwindow_reference.js:715`, between
    `setDimensions` and `show` — because `StackWindow.addScrollbars` reads that flag and
    not the dimensions (`StackWindow.java:56`): without it a 2x3x4 image gets **one** bar
    spanning all 24 planes. This helper omitted it until #52, and passed only because
    `add_scrollbars` was reading the dimensions directly.
    """
    a = np.arange(nc * nz * nt * h * w, dtype=np.uint16).reshape(
        nt, nz, nc, h, w) % 4000
    imp = ImagePlus.from_array("h", a.reshape(nc * nz * nt, h, w))
    imp.set_dimensions(nc, nz, nt)
    imp.open_as_hyperstack = True                 # stackwindow_reference.js:715
    return imp


def drain():
    QApplication.processEvents()


def cut_off_after(imp, n):
    """Record every slice the loop asks for, and stop it after `n` of them.

    **Every test that can reach `_loop` needs this, including the ones where the loop
    is supposed to refuse to start.** The loop's only exits are another thread clearing
    the flag and the image being locked, so a test that expects no loop and gets one
    runs forever — which is what happened while mutation-testing the guards: two
    mutants hung the suite instead of failing it, and a hang is indistinguishable from
    a slow test. With the cut-off in place the same mutants fail on `seen`, and the
    assertion says what went wrong.
    """
    seen = []
    original = imp.set_slice

    def record(slice_no):
        seen.append(slice_no)
        original(slice_no)
        if len(seen) >= n:
            imp.animating = False               # what another thread's `stop` does
    imp.set_slice = record
    return seen


# ---------------------------------------------------------------------------
# The class, chosen where ij1 chooses it
# ---------------------------------------------------------------------------

def test_a_stack_gets_a_stack_window_and_a_single_image_does_not(app):
    """`ImagePlus.show`'s test, at PyFiji's own `open_image`.

    #38 took a subclass over a mode, so the choice has to be made somewhere; ij1
    makes it from the stack size (`ImagePlus.java:316,511`) and so does this. The
    single-image case is the half that matters: it must be a plain `ImageWindow`,
    not a `StackWindow` with an empty selector list.
    """
    win = MainWindow()
    w1 = win.open_image(stack(), show=False)
    w2 = win.open_image(ImagePlus.from_array("one", np.zeros((8, 8), np.uint16)),
                        show=False)
    assert isinstance(w1, StackWindow)
    assert isinstance(w2, ImageWindow) and not isinstance(w2, StackWindow)
    assert w2.selectors == [] and w2.slider_height == 0


def test_a_plain_image_windows_slider_hooks_are_the_instanceof_false_branch(app):
    """The no-ops are the transcription, so they have to be *reachable* no-ops.

    ij1 guards with `win instanceof StackWindow`; here the base class does nothing.
    A test that only ever exercised `StackWindow` would not notice if the base
    methods raised — and they are called on every repaint of every plain image.
    """
    win = MainWindow()
    imp = ImagePlus.from_array("one", np.zeros((8, 8), np.uint16))
    w = win.open_image(imp, show=False)
    imp.lock()
    drain()
    imp.unlock()
    drain()
    w.update_slice_selector()
    w._animate_changed(imp, True)
    assert w.selectors == []


# ---------------------------------------------------------------------------
# The band, on the real widget
# ---------------------------------------------------------------------------

def test_the_widgets_band_is_a_sum_over_its_selectors(app):
    """22 for one selector and 66 for three, on the widget rather than the formula.

    The hyperstack is the control: `slider_height` could be a constant and still give
    22. It could not give 66.
    """
    win = MainWindow()
    plain = win.open_image(stack(), show=False)
    hyper = win.open_image(hyperstack(), show=False)
    assert plain.n_scrollbars() == 1 and plain.slider_height == 22
    assert hyper.n_scrollbars() == 3 and hyper.slider_height == 66
    assert [s.height() for s in hyper.selectors] == [17, 17, 17]


def test_the_window_is_tall_enough_for_the_band_and_no_taller(app):
    """`ImageLayout.preferredLayoutSize`, with residual 0 as the reference measured."""
    win = MainWindow()
    w = win.open_image(stack(), show=False)
    ch = w.canvas.height()
    assert w.height() == (image_window.TEXT_GAP + 2 * image_window.VGAP
                          + ch + w.slider_height)
    # The selector sits a VGAP below the canvas and a VGAP above the bottom edge.
    sel = w.z_selector
    assert sel.y() == image_window.TEXT_GAP + image_window.VGAP + ch \
        + image_window.VGAP
    assert w.height() - (sel.y() + sel.height()) == image_window.VGAP


def test_the_three_selectors_are_c_then_z_then_t_and_stacked_in_that_order(app):
    """ij1's build order (`StackWindow.java:73,83,99`) is also the screen order."""
    win = MainWindow()
    w = win.open_image(hyperstack(), show=False)
    assert [s.icon.type for s in w.selectors] == ["c", "z", "t"]
    assert [s.y() for s in w.selectors] == sorted(s.y() for s in w.selectors)
    # `animationSelector = tSelector` overwrites the z assignment (`:100`).
    assert w.animation_selector is w.t_selector


def test_the_icon_sits_west_of_the_bar_with_a_two_pixel_gap(app):
    """`BorderLayout(2, 0)`: icon 12 wide at x=0, bar from x=14 to the right edge.

    Measured on Fiji's 1434-wide selector as `icon 0,0 12x17` and `bar 14,0 1420x17`,
    and the 2 is the layout's hgap rather than a margin anyone chose.
    """
    win = MainWindow()
    w = win.open_image(stack(), show=False)
    sel = w.z_selector
    assert sel.icon.geometry().getRect() == (0, 0, image_window.ICON_WIDTH,
                                             image_window.SELECTOR_HEIGHT)
    assert sel.bar.x() == image_window.ICON_WIDTH + image_window.ICON_GAP == 14
    assert sel.bar.x() + sel.bar.width() == sel.width()


def test_the_bar_is_not_focusable_and_qt_gets_there_on_its_own(app):
    """`setFocusable(false)` — *"prevents scroll bar from blinking on Windows"*
    (`StackWindow.java:79`), and ADR 0001 pins Windows, so ij1's comment names this
    branch's bug.

    **The assertion below is not what pins it, and the test says so.** A mutation
    removing `bar.setFocusPolicy(Qt.NoFocus)` killed nothing, because Qt 6 already
    defaults both a `QWidget` and a `QScrollBar` to `NoFocus` — where AWT defaults the
    other way, which is why `ScrollbarWithLabel` has to forward the flag at all
    (`:124-127`). So the *default* is the thing worth pinning: a Qt version or style
    that changed it would bring ij1's blink back, and the explicit call in
    `ScrollbarWithLabel` would then start doing something.
    """
    from PySide6.QtWidgets import QScrollBar, QWidget

    assert QWidget().focusPolicy() == Qt.NoFocus, "Qt's default moved"
    assert QScrollBar().focusPolicy() == Qt.NoFocus, "Qt's default moved"
    win = MainWindow()
    sel = win.open_image(stack(), show=False).z_selector
    assert sel.focusPolicy() == Qt.NoFocus
    assert sel.bar.focusPolicy() == Qt.NoFocus


def test_the_bar_range_and_increments_are_awts_translated(app):
    """AWT's `(value, visible, min, max)` against Qt's range plus pageStep.

    ij1 asks for `maximum = nSlices+1` with `visibleAmount = 1`, so the reachable
    values run 1..17; Qt reaches 1..17 from `setRange(1, 17)`. The **thumb** is where
    they part company for a longer stack, which is recorded in
    `ScrollbarWithLabel`'s docstring rather than worked around.
    """
    win = MainWindow()
    bar = win.open_image(stack(), show=False).z_selector.bar
    assert (bar.minimum(), bar.maximum()) == (1, 17)
    assert bar.singleStep() == 1
    assert bar.pageStep() == image_window.block_increment(17) == 1
    # **17 slices cannot tell `blockIncrement` from a literal 1** — `17//10` is 1, so a
    # mutation replacing the call with `1` survived. `CONTEXT.md`'s sixteenth caution:
    # add the case that discriminates. 100 slices is the cheapest one.
    long_bar = win.open_image(stack(n=100), show=False).z_selector.bar
    assert (long_bar.minimum(), long_bar.maximum()) == (1, 100)
    assert long_bar.pageStep() == image_window.block_increment(100) == 10


# ---------------------------------------------------------------------------
# The icon, through the Painter seam
# ---------------------------------------------------------------------------

def test_the_idle_icon_fills_a_path_and_the_animating_one_strokes_two_lines():
    """The call sequence, with no window and no pixels.

    Worth asserting separately from the pixels because two of the calls are the ones
    that were *wrong* first: `fill_path` rather than `fill_polygon` (which strokes as
    well as fills) and a stroke width of 2 (which ij1 sets and the toolbar never did).
    """
    idle = recording_painter.RecordingPainter()
    image_window.draw_slider_icon(idle, "t", animating=False)
    assert idle.ops[:3] == [("color", image_window.ICON_FILL),
                            ("fill_rect", 0, 0, 12, 14),
                            ("aa", True)]
    assert idle.ops[3] == ("color", image_window.ICON_IDLE_COLOR)
    assert idle.ops[4] == ("fill_path", image_window.ICON_IDLE_PATH)
    assert not idle.of("polygon"), "fillPolygon strokes as well as fills"
    assert not idle.of("stroke"), "the idle branch sets no stroke"

    run = recording_painter.RecordingPainter()
    image_window.draw_slider_icon(run, "t", animating=True)
    assert run.ops[3] == ("color", image_window.ICON_INK_COLOR)
    assert run.ops[4] == ("stroke", 2.0)
    assert run.of("line") == [("line", 3, 3, 3, 11), ("line", 8, 3, 8, 11)]
    # Restored, so a reused Painter does not inherit a 2-wide pen. Not ij1's — ij1
    # throws its Graphics away — and the only line in that branch that is not.
    assert run.ops[-1] == ("stroke", 1.0)


def test_a_letter_icon_draws_a_string_and_swallows_its_own_clicks(app):
    """`drawLetter` at SansSerif 14 baseline (2,12), and `mousePressed`'s `type!='t'`
    early return (`ScrollbarWithLabel.java:218`) — a hyperstack's c and z bars are not
    buttons, which is the other half of why a plain stack's `'t'` matters."""
    p = recording_painter.RecordingPainter()
    image_window.draw_slider_icon(p, "z")
    assert ("font", image_window.ICON_LETTER_FONT_SIZE, False) in p.ops
    assert p.of("string") == [("string", "z", 2, 12)]

    win = MainWindow()
    w = win.open_image(hyperstack(), show=False)
    before = len(IJ.statuses) + len(IJ.logs)
    for sel in (w.c_selector, w.z_selector):
        sel.icon.mousePressEvent(_press())
    drain()
    assert len(IJ.statuses) + len(IJ.logs) == before


class _press:
    """The two `QMouseEvent` members `Icon.mousePressed` reads."""

    def __init__(self, mods=Qt.NoModifier):
        self._m = mods

    def modifiers(self):
        return self._m


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------

def test_clicking_the_play_pause_icon_runs_start_animation(app):
    """`IJ.doCommand("Start Animation [\\]")` — and the label really has one
    backslash: `animation_01`'s `[\\\\]` in `IJ_Props.txt` is a Java Properties
    escape, so a PyFiji registering two would register a row nothing can reach."""
    assert "Start Animation [\\]" in executer.COMMANDS
    win = MainWindow()
    imp = stack()
    w = win.open_image(imp, show=False)
    thread = None
    try:
        w.z_selector.icon.mousePressEvent(_press())
        drain()
        assert imp.get_animate() is True
    finally:
        imp.set_animate(False)
        drain()
    assert thread is None or not thread.is_alive()


# ---------------------------------------------------------------------------
# The four rows #303 built — `next`, `previous`, `set`, `options`
#
# Every assertion below is against a committed cell rather than against a reading.
# `docs/wayfinder/command-effects.tsv:179-181,195` is the sweep's arm for all four,
# `docs/wayfinder/empty-cells.tsv` is where two of them say *why* their cell is empty
# and name the assertion the port owes instead, and
# `docs/wayfinder/recorded-defaults.tsv:35` is the only measurement of the other arm
# of `Animation Options...` — the one that never returned.
# ---------------------------------------------------------------------------

def shown(imp):
    """The row's own precondition: a stack in a `StackWindow`, current in the manager.

    Not a convenience. `Animator.run`'s `:30-38` branch is taken on `win==null` and is a
    **different answer** for three of these four rows, so a test that forgot to open a
    window would be driving the other arm and would still pass some of the time.
    """
    MainWindow().open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    assert imp.win is not None, "the branch under test is the one with a window"
    return imp


def accept_defaults(seen):
    """A `show_listener` that presses OK, appending each dialog it was handed.

    The click arm, and it is the arm the reference could not take: `command_effects.js`
    drives every row under a non-empty options string, so `GenericDialog.getNextBoolean`
    answers `isMatch(options, key+" ")` and every checkbox of every dialog in that run
    read **false** whatever the box was drawn with.
    """
    def listener(gd):
        seen.append(gd)
    return listener


def typed(index, text):
    """A `show_listener` that types into one numeric field before pressing OK.

    A field whose text differs from `default_text` is exactly what `getNextNumber`'s
    `:1203` branch tests, so this is the only way to reach the parse from a click.
    """
    return lambda gd: setattr(gd.number_field[index], "text", text)


def ticked(index):
    """A `show_listener` that ticks one checkbox before pressing OK."""
    return lambda gd: setattr(gd.checkbox[index], "state", True)


def captions(gd):
    """Every `Label` cell's text, in the order the dialog builds them."""
    return [c.text for c in gd.cells if c.kind == "Label"]


def test_next_slice_reproduces_the_measured_cell_and_previous_reproduces_its_silence(app):
    """`command-effects.tsv:179-180`, both rows, one specimen shape.

    `Next Slice [>]` is `img.slice=1>2; img.pos=1,1,1>1,2,1` and `Previous Slice [<]` is
    `-`, on both the 17-slice 8-bit and the 16-slice 16-bit specimen. The pair is the
    whole point: they are the same method in two directions and only one of them can move
    from slice 1, so a transcription that clamped the wrong end reproduces one cell and
    not the other.
    """
    imp = shown(stack())
    executer.run("Next Slice [>]")
    assert imp.current_slice == 2                       # img.slice=1>2
    assert imp.position == (1, 2, 1)                    # img.pos=1,1,1>1,2,1
    imp.set_slice(1)
    executer.run("Previous Slice [<]")
    assert imp.current_slice == 1 and imp.position == (1, 1, 1)   # `-`


def test_previous_slice_moves_when_it_is_not_at_the_bound_which_is_the_owed_assertion(app):
    """`docs/wayfinder/empty-cells.tsv`'s `Previous Slice [<]` row asks for exactly this.

    Its `owed` column: *"drive `previous` with the current slice >1 and assert
    `img.slice`/`img.pos` decrement (Animator.java:316 into ImagePlus.java:1972-1980), and
    assert the clamp separately at slice 1 (Animator.java:317-318)"*. The cell is empty
    because the reference could only ever drive the identity arm — its precondition puts
    every specimen at slice 1 — so the non-identity arm has no measurement anywhere and
    ij1's source is the reference. Both halves are here; the clamp half is the test above.
    """
    imp = shown(stack())
    imp.set_slice(5)
    executer.run("Previous Slice [<]")
    assert imp.current_slice == 4 and imp.position == (1, 4, 1)


def test_next_slice_pins_at_the_last_and_does_not_wrap_the_way_the_loop_does(app):
    """`:288-289` against `:198-205` — one class, two answers at the end of the stack."""
    imp = shown(stack(n=4))
    imp.set_slice(4)
    executer.run("Next Slice [>]")
    assert imp.current_slice == 4, "the row pins; only the animation loop wraps"


def test_set_slice_writes_back_its_own_default_which_is_why_that_cell_is_empty(app):
    """`command-effects.tsv:181` is `-`, and `empty-cells.tsv` says the arm is an identity.

    Driven the way the sweep drove it — the dialog accepted with its field untouched — and
    then driven the way the owed assertion asks, with the field answering something else.
    The default is `slice`, which `Animator.run` set from `getCurrentSlice()` at `:41`.
    """
    from pyfiji.ij1 import generic_dialog

    imp = shown(stack())
    seen = []
    generic_dialog.show_listener = accept_defaults(seen)
    executer.run("Set Slice...")
    assert imp.current_slice == 1, "the default is the current slice, so this is a no-op"
    assert seen[0].title == "Set Slice"                          # :383
    # The owed assertion: *"pass `slice=<n != current>` … and assert `img.slice`/`img.pos`
    # move"*. The field is what a click types into, so setting its text is the click.
    generic_dialog.show_listener = typed(0, "7")
    executer.run("Set Slice...")
    assert imp.current_slice == 7 and imp.position == (1, 7, 1)


def test_set_slices_label_carries_the_range_and_the_range_is_not_a_check(app):
    """`:384` — *"Slice (1-17):"* is a caption. An out-of-range answer is dropped by
    `ImagePlus.setSlice`'s own guard (`ImagePlus.java:1971`), silently and without a clamp,
    which is the guard #303 added there."""
    from pyfiji.ij1 import generic_dialog

    imp = shown(stack())
    seen = []
    generic_dialog.show_listener = accept_defaults(seen)
    executer.run("Set Slice...")
    assert captions(seen[0]) == ["Slice (1-17):"]
    generic_dialog.show_listener = typed(0, "99")
    executer.run("Set Slice...")
    assert imp.current_slice == 1, "neither clamped nor complained; nothing happened"
    assert imp.position == (1, 1, 1)


def test_set_slice_cancelled_moves_nothing(app):
    """`:386` — the guard, and the arm the dismisser takes on a real Fiji."""
    from pyfiji.ij1 import generic_dialog
    from pyfiji.ij1 import macro

    imp = shown(stack())
    imp.set_slice(3)
    generic_dialog.show_listener = lambda gd: setattr(gd, "was_canceled", True)
    executer.run("Set Slice...")
    assert imp.current_slice == 3
    macro.reset_abort()                # reading `was_canceled` aborts; see its docstring


def test_animation_options_reproduces_the_measured_cell_under_the_sweeps_own_arm(app):
    """`command-effects.tsv:195` — `img.cal=1,1,1,pixel,0,0,20 > 1,1,1,pixel,60,0,20`.

    One calibration write and nothing else, on both specimens, in 3 ms. The arm is the
    macro one: the sweep's options string carries no key this dialog declares, so both
    numeric fields answer their own text and both checkboxes answer **false** — including
    *Start Animation*, which ij1 draws **ticked**. That false is the whole reason the cell
    is three milliseconds long rather than five minutes.

    The 60 is the team's `fps` preference, not ij1's 7.0 default, which is the divergence
    this module's rate test already pins from the other end.
    """
    import threading

    from pyfiji.ij1 import macro

    prefs._file["fps"] = "60.0"
    animator.reset()
    imp = shown(stack())
    cut_off_after(imp, 1)     # nothing should reach `_loop`; this is what says so
    assert imp.calibration.fps == 0.0
    # **The thread has to be named `Run$_…` or the options table is written and unread**
    # (`Macro.java:86-95`), and the dialog would then reach `show_listener` — which the
    # `_no_leaked_dialog_door` fixture leaves `None`, so the failure would name the
    # listener rather than the thread. `tests/test_new_image.py` carries the same note.
    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_stack_window"
    macro.set_options("path=" + "o.tif ")   # the sweep's door: non-empty, no key of ours
    try:
        executer.run("Animation Options...")
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved
    assert imp.calibration.fps == 60.0           # img.cal's fifth term, 0 > 60
    assert imp.get_animate() is False, "the box read false, so the row returned"
    assert imp.current_slice == 1, "and nothing animated"
    # `:252-253` writes the range back to zero once it is the whole stack, so the pair the
    # dialog *showed* as 1 and 17 is 0 and 0 again.
    assert (animator._first_frame, animator._last_frame) == (0, 0)


def test_animation_options_start_ticked_is_the_arm_that_timed_out(app):
    """`recorded-defaults.tsv:35` — `speed=60 first=1 last=17 start`, **TIMED OUT** at
    300033 ms with `stopped=animation` and `img.slice=1>4`.

    Re-driving the row with the click's own recorded arguments is the only measurement of
    this arm anywhere, and what it measured is a row that never returns: `:262-263` calls
    `startAnimation`, whose loop exits only when another thread clears the flag. So this
    test cuts it off the way every other loop test in this file does, and the assertion is
    that the loop ran at all.
    """
    from pyfiji.ij1 import generic_dialog

    prefs._file["fps"] = "1000.0"
    animator.reset()
    imp = shown(stack(n=4))
    seen = cut_off_after(imp, 3)
    generic_dialog.show_listener = accept_defaults([])
    executer.run("Animation Options...")
    assert seen == [2, 3, 4], seen
    assert imp.calibration.fps == 1000.0         # `:260-261`, the static written through


def test_animation_options_ticks_start_only_when_there_is_a_window_not_animating(app):
    """`:226` — `swin!=null && !swin.getAnimate()`, which is the box's *drawn* state.

    Under the sweep's arm the drawn state is discarded, so this is the click arm's
    question and it has two answers. The already-animating one is the interesting half:
    ij1 draws the box clear so that OK on the options of a running animation does not
    start a second loop on top of the first.
    """
    from pyfiji.ij1 import generic_dialog

    prefs._file["fps"] = "1000.0"
    animator.reset()
    imp = shown(stack())
    # `cut_off_after` because the box under test is drawn **ticked**, so accepting the
    # defaults starts the animation — which is this row's other arm and is the one that
    # timed out on the real Fiji. Every test in this file that can reach `_loop` needs it.
    cut_off_after(imp, 1)
    seen = []
    generic_dialog.show_listener = accept_defaults(seen)
    executer.run("Animation Options...")
    assert [c.text for c in seen[0].checkbox] == ["Loop Back and Forth",
                                                  "Start Animation"]
    assert [c.state for c in seen[0].checkbox] == [False, True]
    assert captions(seen[0]) == ["Speed (0.1-1000 fps):", "First Frame:", "Last Frame:"]
    imp.set_animate(True)
    try:
        seen.clear()
        executer.run("Animation Options...")
        assert [c.state for c in seen[0].checkbox] == [False, False], "already animating"
    finally:
        imp.set_animate(False)


def test_animation_options_is_the_only_writer_of_the_loop_static(app):
    """`:254-255` — `cal.loop` **and** `Calibration.setLoopBackAndForth`, two stores.

    The field is this image's and the static is the seed for every `Calibration` built
    after it (`Calibration.java:31-32`), so ticking the box changes the image in front of
    you and every image opened later, and changes no other image already open. That is why
    `calibration.py` carries a `default_factory` rather than a default.
    """
    from pyfiji.ij1 import generic_dialog

    prefs._file["fps"] = "1000.0"
    animator.reset()
    imp = shown(stack())
    cut_off_after(imp, 1)             # *Start Animation* is drawn ticked; see above
    before = ImagePlus.from_array("before", np.zeros((3, 4, 4), np.uint8))
    try:
        generic_dialog.show_listener = ticked(0)
        executer.run("Animation Options...")
        assert imp.calibration.loop is True
        assert calibration.loop_back_and_forth() is True
        assert calibration.Calibration().loop is True, "a Calibration built after it"
        assert before.calibration.loop is False, "and none built before it"
    finally:
        calibration.reset()          # belt and braces; `_clean` does it too


def test_the_unshown_stack_takes_run_s_other_branch_for_all_three_of_its_rows(app):
    """`:30-38`, which this class called unreachable until #303 built the arms.

    `WindowManager.set_current_image` on an image nothing opened is exactly the state that
    reaches it, and it is a **different answer** rather than a shortcut:

      * `next` and `previous` go straight to `ImagePlus.setSlice` (`:33,35`) — no decade
        step, no clamp, and none of `StackWindow.setSlice`'s locked-image beep;
      * `set` opens no dialog at all, because the branch matches every argument but
        `options` and only two of them have an `if` inside it.

    The `previous`-at-slice-1 case is the one that made `ImagePlus.setSlice`'s missing
    range guard observable: it is `setSlice(0)`, which ij1 drops at `ImagePlus.java:1971`
    and PyFiji stored — leaving `position` at `(1, 0, 1)`, a triple no `stack_index` can
    produce.
    """
    imp = stack()
    WindowManager.set_current_image(imp)
    assert imp.win is None
    executer.run("Next Slice [>]")
    assert imp.current_slice == 2 and imp.position == (1, 2, 1)
    imp.set_slice(1)
    executer.run("Previous Slice [<]")
    assert imp.current_slice == 1 and imp.position == (1, 1, 1)
    # No listener is installed, so a dialog would raise rather than block (#93's fixture).
    executer.run("Set Slice...")
    assert imp.current_slice == 1


def test_the_reversed_preference_swaps_the_method_and_a_running_animation_pauses(app):
    """`:63,71` into `changeSlice`, and `:329-330` is what makes it more than a rename.

    `Prefs.reverseNextPreviousOrder` is bit 5 of `options2` and the team's file has bit 1
    alone, so the reference measured `nextSlice` and this arm has no cell. What it does
    differently on a plain stack is stop a running animation instead of stepping under it,
    and the product test at `:329` is what makes a one-axis stack that case.
    """
    imp = shown(stack())
    prefs._file["prefs.options2"] = str(1 << 5)
    assert prefs.bit(prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT) is True
    executer.run("Next Slice [>]")
    assert imp.current_slice == 2, "same step as `nextSlice` while nothing is animating"
    imp.set_animate(True)
    executer.run("Next Slice [>]")
    assert imp.get_animate() is False, "the running animation was stopped, not stepped"
    assert imp.current_slice == 2, "and the slice stayed where it was"


def test_both_arms_of_animation_options_are_measured_in_two_assets_that_disagree_in_cost():
    """`docs/wayfinder/the-macro-fork.md` §22's table, pinned rather than only written.

    `macro-fork.tsv` calls this row `one arm of two` and stops there, which is true of a row
    whose unmeasured arm writes one number and of a row whose unmeasured arm **never
    returns**. This one is the second, and the evidence for both halves was already in the
    tree in two files nothing had read together: the sweep's arm at 3 ms with one calibration
    write, and #155's recorded-defaults re-drive at 300033 ms with `stopped=animation`.

    Whichever of the four cells moves first is a finding, and a re-take that gives the second
    arm a bounded time has to come here and to §22.
    """
    import csv
    import pathlib

    wayfinder = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"

    def row_for(name, label):
        with open(wayfinder / name, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if row["label"] == label:
                    return row
        raise AssertionError(f"{label} is gone from {name}")

    fork = row_for("macro-fork.tsv", "Animation Options...")
    assert fork["verdict"] == "one arm of two"
    assert fork["families"] == "checkbox"
    effects = row_for("command-effects.tsv", "Animation Options...")
    assert effects["outcome_a"] == "OK" and int(effects["ms_a"]) < 100
    assert effects["after_a"] == "img.cal=1,1,1,pixel,60,0,20"
    recorded = row_for("recorded-defaults.tsv", "Animation Options...")
    assert recorded["rec_a"] == "speed=60 first=1 last=17 start"
    assert recorded["outcome_a"] == "TIMED OUT" and int(recorded["ms_a"]) > 300000
    assert "stopped=animation" in recorded["after_a"]
    # And the port takes both arms, which is what makes the join a claim about PyFiji rather
    # than about two files: the two tests above this one drive them.
    assert "Animation Options..." in animator.BUILT_LABELS


@pytest.mark.parametrize("label", ["Next Slice [>]", "Previous Slice [<]",
                                   "Set Slice...", "Animation Options..."])
def test_the_four_rows_refuse_a_hyperstack_by_naming_their_own_branch(app, label):
    """`_hyperstack_fog`, over the six `isDisplayedHyperStack()` sites this class has.

    An over-refusal on purpose and never a wrong answer: the test is
    `ImagePlus.is_hyperstack` — more than three axes — where ij1's asks whether the window
    is showing more than one scrollbar, so the set refused here is a superset of the set
    ij1 branches on. The module header says why the window's own flag is not available to
    ask instead.
    """
    imp = shown(hyperstack())
    with pytest.raises(NotTranscribed, match="Animator."):
        executer.run(label)
    del imp


def test_the_rate_is_the_teams_preference_and_not_ij1s_default(app):
    """60.0 against 7.0 — the largest behaviour-reaching divergence in the file.

    ADR 0011's second behaviour key, and the reason making the icon work meant reading
    a preference at all: a PyFiji reading nothing would animate nine times slower than
    their Fiji.
    """
    assert animator.frame_rate() == 7.0                 # ij1's own default
    prefs.reset()
    animator.reset()
    prefs._file["fps"] = "60.0"
    assert animator.frame_rate() == 60.0
    # Read once, as a Java static initialiser is: changing the file after does nothing.
    prefs._file["fps"] = "3.0"
    assert animator.frame_rate() == 60.0


def test_a_calibrations_own_fps_overrides_the_preference_and_the_clamp_bites(app):
    """`Animator.java:100-105`, including the assignment back to the *static*."""
    imp = stack()
    a = animator.Animator()
    imp.calibration.fps = 24.0
    assert a._rate_for(imp.calibration) == 24.0
    imp.calibration.fps = 0.05                          # below 0.1
    assert a._rate_for(imp.calibration) == 1.0
    assert imp.calibration.fps == 1.0                   # written back (`:104`)


def test_the_animation_walks_the_slices_and_wraps_to_the_first(app):
    """The loop's arithmetic, run for real and stopped from outside.

    Driven by letting it run and cutting it off, because that *is* the mechanism: the
    loop's only exit besides a lock is another thread clearing the flag. The rate is
    forced high so the test does not wait on a clock.
    """
    prefs._file["fps"] = "1000.0"
    animator.reset()
    win = MainWindow()
    imp = stack(n=4)
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    seen = cut_off_after(imp, 6)
    animator.Animator().run("start")
    assert seen == [2, 3, 4, 1, 2, 3], seen             # wraps to `first`, not to 0
    assert imp.get_animate() is False


def test_loop_back_and_forth_reverses_one_short_of_the_end(app):
    """`cal.loop`'s branch (`:198-205`), including the part that looks wrong.

    Overshooting `last` sets the slice to `last-1` rather than to `last`, so the end
    frame is shown once on the way up and skipped on the way back. ij1's, and only
    reachable at all because `Calibration.loop` exists — `Animation Options...` is the
    single thing that ever sets it and it is not built.
    """
    prefs._file["fps"] = "1000.0"
    animator.reset()
    win = MainWindow()
    imp = stack(n=4)
    imp.calibration.loop = True
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    seen = cut_off_after(imp, 6)
    animator.Animator().run("start")
    assert seen == [2, 3, 4, 3, 2, 1], seen


def test_starting_a_running_animation_stops_it(app):
    """`:93-94` — one command and one icon serve both directions."""
    win = MainWindow()
    imp = stack()
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    imp.set_animate(True)
    seen = cut_off_after(imp, 1)
    animator.Animator().run("start")
    assert imp.get_animate() is False
    assert seen == [], "the loop ran; `start` on a running animation must only stop it"
    # And the stop waits half a second plus a frame, so the other thread can finish.
    assert IJ.waits == [500 + int(1000.0 / animator.frame_rate())]


def test_a_single_image_and_a_locked_stack_are_both_refused(app):
    """Stack first (`:26-27`), lock second (`:28-29`) — the order is ij1's."""
    win = MainWindow()
    one = ImagePlus.from_array("one", np.zeros((8, 8), np.uint16))
    WindowManager.set_current_image(one)
    seen_one = cut_off_after(one, 1)
    animator.Animator().run("start")
    assert any("Stack required." in s for s in IJ.logs + IJ.statuses)
    assert one.get_animate() is False
    assert seen_one == [], "a single image reached the loop"

    imp = stack()
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    imp.lock()
    seen = cut_off_after(imp, 1)
    animator.Animator().run("start")
    assert imp.get_animate() is False
    assert IJ.beeps == 1
    assert any("Image is locked" in s for s in IJ.statuses)
    assert seen == [], "a locked image reached the loop"


def test_a_hyperstack_animation_refuses_rather_than_animating_the_wrong_axis(app):
    """Two of `startAnimation`'s three branches are this map's fog, and the raise is
    reachable: the fixture folder imported whole *is* a hyperstack.

    **One of six sites since #303**, which is why the message names the method: the four
    rows that ticket built have five more `isDisplayedHyperStack()` branches between them
    and they all raise through `_hyperstack_fog`, so a match on the shared words alone
    would no longer say which arm refused. (~~`match="hyperstack branches"`~~, the plural
    that was this raise's own wording while it was the only one.)
    """
    win = MainWindow()
    imp = hyperstack()
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed, match=r"Animator\.startAnimation's displayed-"):
        animator.Animator().run("start")


def test_the_icon_flips_to_the_bars_when_the_flag_is_set(app):
    """`setAnimate`'s repaint half, arriving through the Marshal.

    The flag lives on the `ImagePlus` because `Animator` reads it; the repaint stays
    the window's. Asserted as the icon's own branch rather than as the flag, since a
    flag that flipped without repainting is exactly the bug ij1's ordering avoids.
    """
    win = MainWindow()
    imp = stack()
    w = win.open_image(imp, show=False)
    assert w.get_animate() is False
    imp.set_animate(True)
    drain()
    assert w.get_animate() is True
    p = recording_painter.RecordingPainter()
    image_window.draw_slider_icon(p, "t", w.get_animate())
    assert p.of("stroke") and not p.of("fill_path")


def test_the_flag_is_already_flipped_when_the_repaint_is_asked_for(app):
    """The reason `set_animate`'s two lines are in the *other* order from ij1's.

    `Icon.paint` asks `getAnimate()`, so ij1's `repaint(); running2 = b;` only draws
    the right branch because AWT's repaint is deferred. PyFiji's listener is a plain
    call and the Marshal's `AutoConnection` delivers a same-thread emit **directly**,
    so the flag has to move first. Asserted from *inside* the notification, because
    that is the only place the difference is visible — reading the flag afterwards
    passes either way, which is what makes this a test rather than a comment.
    """
    imp = stack()
    seen = []
    imp.animate_listener = lambda b: seen.append((b, imp.get_animate()))
    imp.set_animate(True)
    imp.set_animate(True)                       # unchanged: no second notification
    imp.set_animate(False)
    assert seen == [(True, True), (False, False)]


def test_the_subtitle_carries_a_slice_label_when_the_stack_has_one(app):
    """#36 measured both cases, so both are asserted — the term and its absence.

    The real import has **no** `(label)` term because `FolderOpener`'s slice labels
    come back empty (#35); the synthetic control's slices were named and it reads
    `1/17 (s1)`. Without the second case a mutation deleting the term entirely
    survives, which is what happened: every subtitle in the suite came from a stack
    with no labels.
    """
    assert image_window.subtitle(64, 64, 16, 17, 1, "s1")         == "1/17 (s1); 64x64 pixels; 16-bit; 136K"
    assert image_window.subtitle(64, 64, 16, 17, 1)         == "1/17; 64x64 pixels; 16-bit; 136K"
    # And end to end, through the widget that reads it.
    win = MainWindow()
    imp = stack()
    imp.slice_labels = [f"p{i}.tif" for i in range(1, 18)]
    w = win.open_image(imp, show=False)
    assert imp.short_slice_label() == "p1"
    assert w.z_selector is not None                    # it really is a stack window
    assert "(p1)" in image_window.subtitle(
        imp.width, imp.height, imp.bit_depth(), imp.stack_size(),
        imp.current_slice, imp.short_slice_label(), imp.animating)


@pytest.mark.parametrize("label,short", [
    ("slice.tif", "slice"),          # a 3-char extension goes
    ("scan.001", "scan.001"),        # ...unless the last character is a digit
    ("a.py", "a.py"),                # len<=4 is left alone whatever it looks like
    ("first\nsecond", "first"),      # truncated at a newline
    ("\nleading", None),             # a leading newline means *no label*
    ("x" * 70, "x" * 60),            # silently cut at 60, with no ellipsis
])
def test_short_slice_label_is_ij1s_four_rules(app, label, short):
    """`ImageStack.getShortSliceLabel`, :281-294 — and the digit test is the subtle one.

    A mutation dropping `not label[-1].isdigit()` survived until this existed: every
    label the suite had ever seen ended in a letter. `scan.001` is exactly the shape a
    microscope writes, so getting it wrong would truncate real filenames in the info
    line.
    """
    imp = stack(n=2)
    imp.slice_labels = [label, "other"]
    assert imp.short_slice_label(1) == short


def test_the_subtitle_drops_to_the_counter_while_animating(app):
    """`ImageWindow.java:323-325`, guarded on `instanceof StackWindow`.

    Visible behaviour: while a stack animates, its info line is `n/N` and nothing
    else. Reachable only because the animation runs, which is why it is asserted here
    rather than left in the reference.
    """
    full = image_window.subtitle(4302, 2862, 16, 17, 1)
    assert full == "1/17; 4302x2862 pixels; 16-bit; 399MB"
    assert image_window.subtitle(4302, 2862, 16, 17, 1, animating=True) == "1/17"
    # A single image has no counter to fall back to, so the branch cannot fire.
    assert image_window.subtitle(64, 64, 16, animating=True) \
        == "64x64 pixels; 16-bit; 8K"


# ---------------------------------------------------------------------------
# The slider, and the guard that keeps it from feeding itself
# ---------------------------------------------------------------------------

def test_dragging_the_bar_moves_the_image_and_the_image_moves_the_bar(app):
    """Both directions through one seam: `ImagePlus.set_slice` raises the repaint
    listener, the Marshal delivers it, and `update_slice_selector` puts the bar where
    the image now is. The round trip has to terminate, which is what the
    already-there guard in `_selector_moved` is for."""
    win = MainWindow()
    imp = stack()
    w = win.open_image(imp, show=False)
    w.z_selector.bar.setValue(9)
    drain()
    assert imp.current_slice == 9
    imp.set_slice(3)
    drain()
    assert w.z_selector.bar.value() == 3


def test_a_locked_image_beeps_instead_of_moving(app):
    """`StackWindow.setSlice`'s own guard (`:320-326`) — not `ImagePlus.setSlice`'s.

    ADR 0009 greys the sliders for the duration of a lock; this is the second half,
    for whatever reaches the image anyway.
    """
    win = MainWindow()
    imp = stack()
    win.open_image(imp, show=False)
    imp.lock()
    assert image_window.show_slice(imp, 5) is False
    assert imp.current_slice == 1
    assert IJ.beeps == 1
    assert IJ.statuses[-1] == "Image is locked"
    imp.unlock()
    assert image_window.show_slice(imp, 5) is True
    assert imp.current_slice == 5


def test_out_of_range_slices_are_dropped_rather_than_clamped(app):
    """`showSlice`'s bounds test (`:219`) returns without touching the image, where
    `ImagePlus.set_position` would clamp — so the two differ and the caller gets the
    one ij1's animation loop gets."""
    imp = stack()
    assert image_window.show_slice(imp, 0) is False
    assert image_window.show_slice(imp, 18) is False
    assert imp.current_slice == 1


def test_locking_greys_every_selector_of_a_hyperstack(app):
    """`setSlidersEnabled` walks all three (`:120-124`), and #36 captured the greyed
    band so the state has pixels behind it rather than an assumption."""
    win = MainWindow()
    imp = hyperstack()
    w = win.open_image(imp, show=False)
    imp.lock()
    drain()
    assert [s.bar.isEnabled() for s in w.selectors] == [False, False, False]
    imp.unlock()
    drain()
    assert [s.bar.isEnabled() for s in w.selectors] == [True, True, True]


def test_the_bars_range_follows_a_stack_that_changed_size(app):
    """`updateSliceSelector`'s `max!=(stackSize+1)` (`:230-232`), in Qt's terms."""
    win = MainWindow()
    imp = stack()
    w = win.open_image(imp, show=False)
    assert w.z_selector.bar.maximum() == 17
    imp.set_stack("s", np.zeros((5, 16, 16), np.uint16))
    w.image_changed()
    assert w.z_selector.bar.maximum() == 5


def test_the_icon_is_the_selectors_own_widget_and_repaints_on_request(app):
    """`updatePlayPauseIcon` is `icon.repaint()` and nothing else (`:143-145`)."""
    win = MainWindow()
    sel = win.open_image(stack(), show=False).z_selector
    assert isinstance(sel, ScrollbarWithLabel)
    assert isinstance(sel.icon, PlayPauseIcon)
    sel.update_play_pause_icon()                # must not raise off a shown window
