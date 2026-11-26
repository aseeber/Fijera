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
import time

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

    Measured 40/40 consecutive passes after fixing the #364 single-`drain()` race on
    queued cross-thread Qt signal delivery.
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
    deadline = time.monotonic() + 2.0
    while (not called or " seconds" not in win.status.text()) and time.monotonic() < deadline:
        drain()
        time.sleep(0.005)
    drain()
    assert mine.image_type == GRAY8
    assert other.image_type != GRAY8         # untouched
    # Only w1, and more than once: `StackConverter`'s `set_stack` and `Converter`'s
    # `setTitle(getTitle())` each repaint, which is ij1's shape (`Converter.java:31`).
    # The count is not the assertion; the *identity* is.
    assert called and set(called) == {w1}
    assert w2 not in called, "the repaint signal reached the wrong window"
    # `IJ.showTime`'s rate clause, asserted as the **rule** and not as an outcome.
    #
    # `IJ.java:966-977` is `seconds = (currentTimeMillis()-start)/1000.0`, then
    # `rate = pixels*nslices/seconds`, then three arms: `""` above a billion pixels/second,
    # `", <n> pixels/second"` below a million, and `", <n> million pixels/second"` between.
    # This fixture is 16x16x6 = 1,536 pixels, so the empty arm needs `seconds` under **two
    # microseconds** — which `currentTimeMillis` cannot resolve. The phrase is therefore
    # dropped exactly when the timer reads **0 ms**, and it appears the moment the conversion
    # crosses one tick.
    #
    # **This used to assert `endswith(" seconds")` outright**, which is that 0 ms reading
    # assumed rather than measured, and #414's full-suite run is where the assumption failed:
    # under load the conversion took 0.02 s and the line read
    # `0.02 seconds, 16000 pixels/second` — ij1's second arm, correct in every respect. So
    # the assertion now reads the elapsed seconds back off the line it is grading and applies
    # ij1's own three arms to them, which asserts more than the old form did rather than less:
    # the fast path is still pinned, and the two slow paths are pinned for the first time.
    # **The stated rate is not recomputed from the stated seconds**, and that is the one trap
    # here: `show_time` prints `d2s(seconds, 2)` and divides by the *unrounded* value, so the
    # observed `0.02 seconds, 16000 pixels/second` is 256 pixels over 0.016 s printed as 0.02.
    # Each arm is therefore graded against its own number.
    status = win.status.text()
    head, _, tail = status.partition(" seconds")
    seconds = float(head)
    if seconds == 0.0:
        assert tail == "", f"an unresolvable tick is the empty arm, IJ.java:972-973: {status}"
    else:
        assert tail.startswith(", ") and tail.endswith(" pixels/second"), status
        stated = float(tail[2:].split()[0])
        if "million" in tail:
            assert stated >= 1.0, f"IJ.java:976-977 is the arm above a million: {status}"
        else:
            assert stated < 1000000.0, f"IJ.java:974-975 is the arm below one: {status}"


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


def test_every_registered_command_is_reachable_from_the_menu_that_lists_it(app):
    """The test that would have caught `Edit ▸ Undo` being dead for six tickets.

    `_build_menus` wired only its submenu branch, so `Undo` — the one registered
    command sitting directly under a top-level menu — was enabled, correctly labelled
    and completely silent from ADR 0010 until #39. Nothing caught it because the undo
    tests drive `executer` and the menu tests count pixels: no test connected a row to
    a command *through the widget*.

    So this walks the tree and triggers every row whose label is a registered command,
    asserting each one arrives. It is deliberately a sweep rather than a case for
    `Undo`: the failure was structural — one branch of one loop — and a sweep is what
    notices the next branch someone adds.

    **The three-row registry is installed *after* the window is built, as of
    [#74](https://github.com/aseeber/PyFiji/issues/74)** — it used to go in before, so that
    only those three rows were ever connected. `_build_menus` now calls
    `executer.register_menu_rows()` unconditionally (it was inside the install gate, which
    left three of ij1's own rows silent on a bare tree), so a registry shrunk beforehand is
    refilled before `_fill` reaches the first row.

    The claim is unchanged and the coverage with it: every row is wired from the real
    registry, and the loop below still triggers exactly the three labels, so a `_fill` branch
    that forgot to connect one is still what turns this red. `Undo` is the case that matters
    and the reason it is: it is the one of the three sitting *directly* under a top-level
    menu rather than in a submenu.
    """
    from pyfiji.ij1 import menus

    win = MainWindow()
    ran = []
    monkey = win._run
    win._run = ran.append
    executer.COMMANDS.clear()
    executer.COMMANDS.update({"Undo": (object, ""), "8-bit": (object, "8-bit"),
                              "Z Project...": (object, "")})
    for act in _rows(win.menubar):
        # The label *is* the command since #68 — ij1 strips the accelerator bracket
        # before keying its table, so a row carries no suffix to undo. The tab split is
        # still needed because `ui/main_window._add_row` puts AWT's accelerator text
        # after one.
        label = act.text().split("\t")[0]
        if label in executer.COMMANDS:
            act.trigger()
    win._run = monkey
    assert set(ran) == {"Undo", "8-bit", "Z Project..."}, ran
    assert menus.menu_bar() is not None


def _rows(menu):
    """Every leaf action under `menu`, at any depth."""
    for act in menu.actions():
        if act.menu() is not None:
            yield from _rows(act.menu())
        elif act.text():
            yield act


# -- ImagePlus.show, the second backwards seam (#39) ---------------------------

@pytest.fixture
def undisplayed(monkeypatch):
    """Substitute the one line that puts an image window on screen.

    `main_window.display` exists for this, the way `ui/generic_dialog.run_modal` does:
    since #39 a *command* can open a window, so these tests reach it without ever
    having asked for one, and conftest's standing rule is that the suite shows nothing.
    Returns the list of windows that would have been displayed.
    """
    from pyfiji.ui import main_window as mw

    shown = []
    monkeypatch.setattr(mw, "display", shown.append)
    return shown


def test_a_synchronous_show_has_its_window_before_it_returns(app, undisplayed):
    """`executer.run`'s thread is the GUI thread, so the emit is delivered directly.

    Which is AWT's nested pump exactly: `ImagePlus.show()` returns with `win` set, and
    the new image is already current — no `processEvents` in this test, deliberately,
    because needing one would mean the emit had been queued.
    """
    win = MainWindow()
    imp = stack16()
    imp.show("done")
    assert imp.win is not None
    assert imp.is_visible() is True
    assert WindowManager.current_image is imp
    assert undisplayed == [imp.win]
    assert win.status.text() == "done", "IJ.showStatus(statusMessage), :519"


def test_a_show_from_a_worker_thread_blocks_until_the_gui_thread_builds_it(
        app, undisplayed):
    """The other entry point: a cross-thread emit is queued, so the worker waits.

    The ordering is the assertion. The worker cannot get past `show()` until this
    thread turns the loop, so `finished` is still clear after the thread has started
    and has had time to reach the emit — and the window exists only after `drain()`.
    """
    MainWindow()
    imp = stack16()
    finished = threading.Event()

    def worker():
        imp.show()
        finished.set()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    t.join(0.5)
    assert not finished.is_set(), "the worker did not wait for the GUI thread"
    assert imp.win is None
    drain()
    assert finished.wait(5), "the worker was never woken"
    assert imp.win is not None
    assert WindowManager.current_image is imp


def test_showing_twice_opens_one_window(app, undisplayed):
    """`:493` — `if (isVisible() || temporary) return`.

    Without the guard a command that shows its result twice would leave two windows on
    one image, and the second would be the one `WindowManager` reported.
    """
    MainWindow()
    imp = stack16()
    imp.show()
    first = imp.win
    imp.show()
    assert imp.win is first
    assert len(undisplayed) == 1


def test_a_throw_on_the_gui_thread_wakes_the_worker_rather_than_parking_it(app):
    """The `finally` in `_open_shown_image`, which is load-bearing and not hygiene.

    A failure to build a window would otherwise leave the command thread on `wait()`
    for the rest of the session with nothing on screen to explain it —
    indistinguishable from a command that is merely slow. The exception is re-raised on
    the *calling* thread, so `Executer.run`'s handler is where it lands.
    """
    win = MainWindow()

    # `**kwargs` and not the two parameters `open_image` had when this was written:
    # [#569](https://github.com/aseeber/PyFiji/issues/569) added a `factory`, because
    # `HistogramPlot.show:371` picks its own `ImageWindow` subclass. A double that spells
    # the signature breaks on the signature rather than on the behaviour it is standing in
    # for, which is the failure `tests/test_contrast_enhancer.py`'s `plus_one` took on the
    # same commit.
    def boom(imp, show=True, **kwargs):
        raise RuntimeError("no window for you")
    win.open_image = boom
    imp = stack16()
    with pytest.raises(RuntimeError, match="no window for you"):
        imp.show()
    assert imp.win is None


def test_a_command_that_shows_nothing_says_so_by_name(app):
    """No listener installed is a `RuntimeError` naming both ways to fix it.

    A test that wants no window simply never builds a `MainWindow`, and this is what
    it gets instead of an `AttributeError` from inside `ij1/`.
    """
    from pyfiji.ij1 import image_plus

    saved = image_plus.show_listener
    image_plus.show_listener = None
    try:
        with pytest.raises(RuntimeError, match="show_listener is unset"):
            stack16().show()
    finally:
        image_plus.show_listener = saved


def test_a_projection_driven_through_the_menu_opens_a_second_window(
        app, undisplayed, monkeypatch):
    """The whole of #39's Destination through the click path, and **both** backwards
    seams in one test.

    `do_command` is what a menu click calls, so this is a worker thread that builds a
    `GenericDialog`, waits while the GUI thread shows it, reads the answer back,
    projects, and then waits again while the GUI thread builds the result's window.
    Two emit-and-waits nested inside one command, on the same `AutoConnection`
    mechanism, and the projected pixels come back on the other side.

    `run_modal` is substituted rather than `show_listener`, so the dialog hop is the
    real one — `exec()` is the only thing stubbed, because it shows a window and waits
    for a person and a test reaching it *hangs*. Macro options are not an option here:
    `macro._table` is keyed by thread, so options set on this thread would be
    invisible to the worker, which is exactly the property `ij1/macro.py` transcribes.
    """
    from pyfiji.ui import generic_dialog as gdui

    def fake_run_modal(dlg):
        dlg._ok_clicked()                     # accept the measured defaults: 1..6, Max
        return 1
    monkeypatch.setattr(gdui, "run_modal", fake_run_modal)

    prefs.load(None)                          # before MainWindow, which reads menu.size
    win = MainWindow()
    source = win.open_image(stack16(), show=False)

    thread = executer.do_command("Z Project...")
    for _ in range(500):
        drain()
        thread.join(0.01)
        if not thread.is_alive():
            break
    assert not thread.is_alive(), "the command never finished"
    drain()

    titles = [imp.title for imp in WindowManager.images]
    assert "MAX_s" in titles, titles
    assert len(win.image_windows) == 2
    assert source.imp.title == "s", "the source window is still there"
    projected = next(i for i in WindowManager.images if i.title == "MAX_s")
    # `ArrayPlanes.array` is canonical 5-D (nT, nZ, nC, h, w), so the projection axes
    # are the first three and not the first.
    assert (projected.plane().tolist()
            == source.imp.planes.array.max(axis=(0, 1, 2)).tolist())
    assert prefs.get(prefs.ZPROJECT_METHOD) == 1.0, "the method preference was written"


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
