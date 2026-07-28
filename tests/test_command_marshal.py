"""The hop from a command's thread to Qt's, asserted through real widgets (#32).

`test_command_thread.py` drives the transcription with no toolkit; this drives the
other side. The distinction is the seam ADR 0009 chose: `ij1/` calls its listeners
synchronously exactly as ij1 does, and everything thread-aware lives in
`ui/command_thread.py`.

**What would go wrong without it is not a wrong number, it is a crash or nothing at
all** — Qt aborts or silently ignores a widget touched off the GUI thread — so these
tests exist to catch a regression that no arithmetic assertion could.

Widgets are constructed but never shown, so this displays nothing.
"""
import threading

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication                    # noqa: E402

from pyfiji.ij1 import executer, prefs                        # noqa: E402
from pyfiji.ij1.ij import IJ                                  # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, ImagePlus            # noqa: E402
from pyfiji.ij1.undo import NOTHING, Undo  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager           # noqa: E402
from pyfiji.ui import command_thread                          # noqa: E402
from pyfiji.ui.main_window import MainWindow                  # noqa: E402


@pytest.fixture(autouse=True)
def _clean(app):
    """A fresh Marshal per test, which this file needs and the application does not.

    The real application builds one `MainWindow`; a test file builds a dozen, and they
    would all connect their own slots to the *same* module-level signals. Two things
    then leak, and the second is subtle enough that a test found it rather than a
    review: every earlier window's label gets updated too, and `pbar_state.last_time`
    carries a previous test's clock reading — so the 90 ms throttle silently drops the
    next test's first report.
    """
    prefs.reset()
    WindowManager.reset()
    # #33: `Undo` is a module singleton too, and `set_current_image` now empties it,
    # so a slot left behind would make the *next* test's first switch look like the
    # reset under test. `setup(NOTHING, None)` rather than `reset()` because reset
    # refuses for two types (`Undo.java:109-110`).
    Undo.setup(NOTHING, None)
    command_thread._marshal = None
    saved = dict(executer.COMMANDS)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.beeps = 0
    IJ.reset_escape()
    yield
    executer.COMMANDS.clear()
    executer.COMMANDS.update(saved)
    command_thread._marshal = None


def drain():
    """Let the queued cross-thread signals be delivered.

    A queued emit sits in the receiver's event queue until the loop runs, and these
    tests have no `exec()` — so this is the loop, one turn of it.
    """
    QApplication.processEvents()


def stack16(n=6, w=16, h=16):
    a = np.arange(n * h * w, dtype=np.uint16).reshape(n, h, w) % 4000
    imp = ImagePlus.from_array("s", a)
    imp.set_display_range(0.0, 3999.0)
    return imp


def test_the_main_window_installs_the_four_ij_seams(app):
    """Without this every command is mute: `IJ` records into its lists and nothing
    reaches a widget. Asserted on identity so that a rename cannot quietly unwire
    one of the four and leave the other three working."""
    win = MainWindow()
    # `signal.emit` is a fresh bound method per access, so compare what it is bound
    # *to* — the identity that matters is the signal, not the accessor.
    assert IJ.status_listener.__self__ is win.marshal.status
    assert IJ.log_listener.__self__ is win.marshal.log
    assert IJ.beep_listener.__self__ is win.marshal.beep
    assert IJ.progress_listener == win.marshal._progress


def test_a_synchronous_command_reaches_the_status_label_immediately(app):
    """`AutoConnection`, and this is the half that would break under a forced
    `QueuedConnection`: a same-thread emit must be delivered directly, because
    `open_image` updates the check mark on this path and a test has no event loop."""
    win = MainWindow()
    IJ.show_status("straight through")
    assert win.status.text() == "straight through"


def test_a_threaded_command_reaches_the_status_label_after_the_loop_turns(app):
    """The other half. A worker thread's emit is queued, so it arrives on the GUI
    thread — which is the whole reason `ui/command_thread.py` exists, since
    `QLabel.setText` from a worker is what Qt forbids."""
    win = MainWindow()
    win.status.setText("")

    class Talks:
        def run(self, _arg):
            IJ.show_status("from the worker")

    executer.register("Talks", Talks)
    t = executer.do_command("Talks")
    t.join(5)
    assert win.status.text() == ""           # not yet: the emit is queued
    drain()
    assert win.status.text() == "from the worker"


def test_progress_reaches_the_widget_and_the_idle_state_clears_it(app):
    """`ProgressBar.paint` consults `showBar` (`:134-148`), and ij1's idle state is a
    flat background with no widget at all — not a zero-length bar. So `None` and
    `0.0` are different states and the widget has to receive the difference."""
    win = MainWindow()
    IJ.show_progress(0.4)
    drain()
    assert win.pbar.progress == 0.4
    IJ.show_progress(1.0)
    drain()
    assert win.pbar.progress is None


def test_the_throttle_runs_before_the_hop_not_after(app):
    """`ProgressBar.show`'s 90 ms drop happens on the *calling* thread, where ij1 has
    it (`IJ.java:774-776` calls straight into it).

    A filter reporting progress per row calls this thousands of times. Deciding on the
    GUI thread would mean posting thousands of events in order to discard them; this
    asserts the events are never posted. Counted on the signal rather than on the
    widget, because the widget cannot tell a dropped emit from a repeated value.
    """
    win = MainWindow()
    emitted = []
    win.marshal.progress.connect(emitted.append)
    # The real clock on purpose: this asserts the *system* drops them, not that a
    # given arithmetic does. 999 reports of trivial work take microseconds, so almost
    # all of them fall inside one 90 ms window. Bounded rather than pinned to a
    # number, because pinning it would make the test a race — the exact drop is
    # asserted against an injected clock in `test_command_thread.py`.
    for i in range(1, 1_000):
        IJ.show_progress(i / 1_000.0)
    drain()
    assert len(IJ.progress) == 999           # every report reached the transcription
    assert len(emitted) < 10, f"{len(emitted)} events posted for 999 reports"
    assert emitted, "the throttle dropped even the first report"


def test_a_beep_from_a_worker_thread_does_not_touch_qt_directly(app):
    """`ImagePlus.lock` beeps when another thread holds the image
    (`ImagePlus.java:206`), so this really is raised off the GUI thread. Routed like
    the rest; `QApplication.beep` on the worker would be the bug."""
    from conftest import lock_held_elsewhere

    win = MainWindow()
    beeps = []
    win.marshal.beep.connect(lambda: beeps.append(1))
    imp = stack16()
    with lock_held_elsewhere(imp):
        assert imp.lock() is False
    drain()
    assert beeps == [1]
    assert IJ.beeps == 1


def test_locking_a_stack_greys_its_sliders_through_the_window(app):
    """`StackWindow.setSlidersEnabled`, StackWindow.java:117-127 — **which ij1 itself
    marshals**, with `EventQueue.invokeLater`, and it is the only place ij1 marshals
    anything. AWT will not have a `Scrollbar` enabled off the event thread where it
    tolerates `statusLine.setText`, so this seam is not PyFiji inventing a problem.
    """
    win = MainWindow()
    imp = stack16()
    w = win.open_image(imp, show=False)
    # #38 replaced the scaffolding `slider` with `StackWindow`'s own selectors, so
    # assert on the bar inside one as well as on the panel — the bar is what Windows
    # actually greys, and #36 captured that state.
    #
    # An earlier version of this comment said Qt's `setEnabled` does *not* propagate
    # to children and credited an override in `ScrollbarWithLabel` with forwarding it.
    # A mutation removing that override killed nothing, and Qt's docs and behaviour
    # agree: a disabled parent disables its children. The override is gone and this
    # assertion now pins Qt's propagation, which is where the behaviour lives.
    assert w.z_selector is not None and w.z_selector.bar.isEnabled()
    imp.lock()
    drain()
    assert w.z_selector.isEnabled() is False
    assert w.z_selector.bar.isEnabled() is False
    imp.unlock()
    drain()
    assert w.z_selector.bar.isEnabled() is True


def test_a_real_conversion_through_the_menu_redraws_the_window_it_belongs_to(app):
    """End to end: `do_command` on the worker, `ImagePlus.repaintWindow`'s signal back,
    and the subtitle and check mark both follow.

    One `repaint` signal serves every window, so `_repainted` filters on identity —
    two open images and a conversion of one must not redraw the other, which is the
    regression a single-window test would miss.
    """
    win = MainWindow()
    mine, other = stack16(), stack16()
    w1 = win.open_image(mine, show=False)
    w2 = win.open_image(other, show=False)

    # Spied rather than inferred. `other` is unchanged, so a cross-talk repaint would
    # re-read the same image and leave every visible property identical — the filter's
    # absence is invisible from outside, which is exactly why it needs a spy.
    called = []
    for w in (w1, w2):
        w.image_changed = (lambda w=w: called.append(w))

    t = executer.do_command("8-bit", mine)
    assert t.join(30) is None
    drain()
    assert mine.image_type == GRAY8
    assert other.image_type != GRAY8         # untouched
    # Only w1, and more than once: `StackConverter`'s `set_stack` and `Converter`'s
    # `setTitle(getTitle())` each repaint, which is ij1's shape (`Converter.java:31`).
    # The count is not the assertion; the *identity* is.
    assert called and set(called) == {w1}
    assert w2 not in called, "the repaint signal reached the wrong window"
    # `IJ.showTime`'s rate clause, and note it is *absent* here: 16x16x6 converts in
    # well under a millisecond, so the rate exceeds a billion pixels/second and ij1
    # drops the phrase entirely (`IJ.java:970-976`). Asserting "pixels/second" would
    # be asserting against a bigger fixture than this one.
    assert win.status.text().endswith(" seconds")


def test_escape_typed_over_either_window_reaches_the_same_flag(app):
    """ij1 forwards an image window's keys to the main window's handler —
    `ImageWindow.java:98` and `ImageCanvas.java:107` both `addKeyListener(ij)` — so the
    two surfaces must not have two flags."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    win = MainWindow()
    w = win.open_image(stack16(), show=False)
    esc = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)

    assert IJ.escape_pressed() is False
    win.keyPressEvent(esc)
    assert IJ.escape_pressed() is True

    IJ.reset_escape()
    w.keyPressEvent(esc)
    assert IJ.escape_pressed() is True


def test_the_marshal_is_one_object_for_the_application(app):
    """`ui/image_window.py` reaches for `marshal()` without being handed one, so the
    window and the image window have to agree on which object it is — two would mean
    an image's repaint went to a Marshal nothing was listening to."""
    from pyfiji.ui.command_thread import marshal

    win = MainWindow()
    w = win.open_image(stack16(), show=False)
    assert win.marshal is marshal()
    # And the image's own seams point at that same object's signals. `.emit` is a
    # fresh bound method per access, so the identity to check is what it is bound to.
    assert w.imp.repaint_listener.__self__ is marshal().repaint
    assert threading.current_thread() is threading.main_thread()
