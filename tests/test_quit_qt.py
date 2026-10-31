"""The Qt half of `File ▸ Quit` — [#630](https://github.com/aseeber/PyFiji/issues/630).

`tests/test_quit.py` drives the transcription with no toolkit: it calls `imagej.run()` on the
calling thread, installs its own listeners and grades the arms. That file cannot answer the
question #525 made the standing one — **does a click reach anything?** — because the thing
`Commands.java:44`'s `ij!=null` asks about is a *frame*, and a frame is the one thing a
toolkit-free test cannot have.

So this file builds a real `MainWindow` and asks three things of it:

* **the two seams are installed**, which is what makes `imagej.has_application()` true and is
  therefore what makes the row reach `ImageJ.quit` at all;
* **the quit crosses the thread boundary**, which is `tests/test_command_marshal.py`'s
  question for the other eight backwards seams — Qt destroys a widget only on the GUI thread,
  so `dispose()` goes through `Marshal.dispose` and the hop is the thing arithmetic cannot
  check;
* **and it stops at the exit**, which is the one assertion in this tree that a test failing
  would take the whole suite with it.

WHY NOTHING HERE CAN END THE PROCESS
====================================
Two independent things, and the second is ij1's own:

* `imagej.exit_listener` is a seam, so the exit is a recorded call rather than `sys.exit`.
* `imagej.exit_when_quitting` is **`False`** unless `pyfiji.__main__` has set it, because
  `ImageJ.java:764` sets it in `main` and not in the `ImageJ` constructor. A `MainWindow`
  built by a test is ij1's *embedded* mode, which disposes its frame and returns.

`tests/conftest._no_leaked_application_door` puts both listeners back to `None` after every
test, for the reason the four door fixtures beside it give: a leaked door here would let a
later test's `Quit` hide somebody else's fixture window.

NOTHING IS SHOWN
================
`tests/test_window_organizer_qt.py`'s rule and `tests/conftest`'s — *nothing here paints on
anybody's desktop*. So the close is observed through a `QEvent.Close` reaching the widget
rather than through `isVisible()`, which would need the window on screen to say anything at
all.
"""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QObject                      # noqa: E402
from PySide6.QtWidgets import QApplication                      # noqa: E402

from pyfiji.ij1 import executer, gui, imagej, prefs             # noqa: E402
from pyfiji.ij1.undo import NOTHING, Undo                       # noqa: E402
from pyfiji.ij1.window_manager import WindowManager             # noqa: E402
from pyfiji.ui import command_thread                            # noqa: E402
from pyfiji.ui.main_window import MainWindow                    # noqa: E402


@pytest.fixture(autouse=True)
def _clean(app):
    """A fresh `Marshal` per test — `tests/test_command_marshal.py` says why."""
    prefs.reset()
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    command_thread._marshal = None
    imagej.reset()
    yield
    command_thread._marshal = None
    WindowManager.reset()
    imagej.to_front_listener = None
    gui.max_window_bounds_listener = None


class _CloseSpy(QObject):
    """Counts `QEvent.Close` on whatever it is installed on, and vetoes nothing."""

    def __init__(self):
        super().__init__()
        self.closes = 0

    def eventFilter(self, obj, event):                          # noqa: N802 — Qt's name
        if event.type() == QEvent.Close:
            self.closes += 1
        return False


def test_the_main_window_is_what_makes_the_instance_non_null():
    """`imagej.has_application()` is `dispose_listener is not None`, installed here.

    The whole of #630's ruling, asserted at the only place it can be: with no `MainWindow` the
    answer is `False` and `Commands.java:44-45` is the no-op a headless JVM runs, and with one
    it is `True`. Both directions, because the first is the state the rest of the suite is in
    and a seam that was always installed would make the ruling vacuous.
    """
    assert not imagej.has_application()
    win = MainWindow()
    assert imagej.has_application()
    assert imagej.dispose_listener == win.dispose_window
    assert imagej.exit_listener is not None
    # And the flag that gates the exit is **not** set by the constructor, which is
    # `ImageJ.java:764` being in `main`. This is the assertion that keeps a test from ending
    # the suite, so it is made here rather than left to the fixture.
    assert imagej.exit_when_quitting is False


def test_a_clicked_quit_closes_the_real_window_and_stops_at_the_exit():
    """The row, through `executer`'s own door, on a real widget and across a real thread.

    `executer.run(label)` is `IJ.run`'s entry point; it is synchronous, and what it reaches is
    `Commands.quit`, which is **not** — `ImageJ.quit:702-704` starts a thread. So the test
    joins that thread and then drains Qt's event queue by hand, because `Marshal.dispose` is
    an auto connection and the emit was queued from a worker. A suite with no running event
    loop is exactly the case the queue is for, and `processEvents` is how a test stands in
    for one.
    """
    win = MainWindow()
    spy = _CloseSpy()
    win.installEventFilter(spy)
    exited = []
    imagej.exit_listener = lambda: exited.append(1)

    executer.run("Quit")
    for thread in _quit_threads():
        thread.join(timeout=5)
    QApplication.processEvents()

    assert spy.closes == 1, "Marshal.dispose's slot ran close() on the GUI thread"
    assert exited == [], "exit_when_quitting is False, which is ImageJ.java:764's default"
    assert imagej.quitting()
    assert len(imagej.quit_record) == 1


def test_the_exit_is_taken_only_when_main_set_the_flag():
    """`:868-869` — `if (exitWhenQuitting) System.exit(0)`.

    The gate is a single flag with a single writer in the whole tree (`pyfiji.__main__`), and
    this is the test that says the writer matters. Driven on the calling thread through
    `imagej.run`, which is `public` in ij1 and is the method the `Quit` thread carries — so
    the emit is direct here and nothing needs draining.
    """
    MainWindow()
    exited = []
    imagej.exit_listener = lambda: exited.append(1)

    assert imagej.run() is True
    assert exited == []

    imagej.reset()
    imagej.exit_when_quitting = True
    assert imagej.run() is True
    assert exited == [1]


def test_the_dispose_goes_through_the_marshal_and_not_straight_to_close():
    """`Marshal.dispose` exists so the `Quit` thread never touches a widget.

    The first draft of this seam installed `win.close` as the listener, which passes every
    assertion above — a test calls it from the GUI thread, so the illegal call is legal — and
    aborts or silently does nothing when a real `Quit` thread makes it. Watching the signal is
    what tells the two apart.
    """
    win = MainWindow()
    seen = []
    win.marshal.dispose.connect(seen.append)
    spy = _CloseSpy()
    win.installEventFilter(spy)

    imagej.dispose_listener()

    assert seen == [win]
    assert spy.closes == 1


def _quit_threads():
    """Every live thread named `Quit` — `ImageJ.java:702`'s own name for it.

    Not `imagej`'s to hold: ij1 keeps the thread in a local, and `imagej.quit` returns it to
    the one caller that can use it, which is a test calling the branch method. A click goes
    through `Commands.run`, which answers nothing because ij1's `run` returns `void`, so this
    is how a test waits for the arm a click actually takes.
    """
    import threading

    return [t for t in threading.enumerate() if t.name == "Quit"]
