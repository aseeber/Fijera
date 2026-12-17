"""A command's thread, and how the user stops one (#32).

Four things are asserted here and each fails differently:

  1. **The split**, which is ij1's own and the thing most easily lost: `do_command`
     returns while the command is still running, `run` does not return until it has
     finished. Both entry points exist in ij1 with opposite threading, and a change
     that made them agree would look like a simplification.
  2. **The recovery** — `Executer.run`'s `catch (Throwable)` clears the status,
     finishes the progress bar, unlocks the image and reports. A command dying with
     the lock held must not wedge the image.
  3. **The cancel**, per site: `Opener` abandons the read and `StackConverter` cannot
     be cancelled at all, because ij1's cannot.
  4. **The throttle**, which is why a filter reporting progress ten thousand times
     does not post ten thousand repaints.

No Qt here. The marshalling is `ui/`'s and is asserted in `test_main_window.py`;
what this file drives is the transcription, which is the point of the seam.
"""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from pyfiji.ij1 import executer, opener, prefs, progress_bar
from pyfiji.ij1.executer import Executer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import NOTHING, Undo
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean():
    prefs.reset()
    WindowManager.reset()
    # #33: `Undo` is a module singleton too, and `set_current_image` now empties it,
    # so a slot left behind would make the *next* test's first switch look like the
    # reset under test. `setup(NOTHING, None)` rather than `reset()` because reset
    # refuses for two types (`Undo.java:109-110`).
    Undo.setup(NOTHING, None)
    saved_commands = dict(executer.COMMANDS)
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.beeps = 0
    IJ.reset_escape()
    yield
    executer.COMMANDS.clear()
    executer.COMMANDS.update(saved_commands)
    IJ.reset_escape()


class Blocking:
    """A command that waits until told, so "returned early" is observable."""

    started = None
    release = None
    finished = None

    def run(self, _arg):
        Blocking.started.set()
        Blocking.release.wait(5)
        Blocking.finished.set()


@pytest.fixture
def blocking():
    Blocking.started = threading.Event()
    Blocking.release = threading.Event()
    Blocking.finished = threading.Event()
    executer.register("Blocking Test Command", Blocking)
    yield Blocking
    Blocking.release.set()


def gray16(n_slices=1, w=8, h=8):
    a = np.arange(n_slices * h * w, dtype=np.uint16).reshape(n_slices, h, w)
    imp = ImagePlus.from_array("s", a[0] if n_slices == 1 else a)
    imp.set_display_range(0.0, float(a.max()))
    return imp


# -- 1. the split ----------------------------------------------------------

def test_do_command_returns_while_the_command_is_still_running(blocking):
    """`IJ.doCommand` — *"Starts executing a menu command in a separate thread"*
    (`IJ.java:287-288`). The whole reason the entry point exists."""
    t = executer.do_command("Blocking Test Command")
    assert blocking.started.wait(5), "the command never started"
    assert not blocking.finished.is_set()
    assert t.is_alive()
    blocking.release.set()
    t.join(5)
    assert blocking.finished.is_set()


def test_run_does_not_return_until_the_command_has_finished(blocking):
    """`IJ.run`'s javadoc promises exactly this (`IJ.java:295-298`), and it is what
    makes a scripted run and a test deterministic. Driven from a helper thread so a
    failure is a timeout rather than a hung suite."""
    returned = threading.Event()

    def call():
        executer.run("Blocking Test Command")
        returned.set()

    helper = threading.Thread(target=call, daemon=True)
    helper.start()
    assert blocking.started.wait(5)
    assert not returned.wait(0.2), "run() returned before the command finished"
    blocking.release.set()
    assert returned.wait(5)
    helper.join(5)


def test_the_threaded_entry_point_resets_escape_and_the_synchronous_one_does_not(
        blocking):
    """`Executer.java:46` sits in the threaded constructor only.

    So a menu click always starts with Escape clear and a scripted `IJ.run` inherits
    whatever was left. That asymmetry is ij1's; reproducing it is the transcription
    and tidying it would be a divergence nothing asked for.
    """
    IJ.set_escape_pressed()
    blocking.release.set()                      # released first, or run() waits out its 5 s
    executer.run("Blocking Test Command")       # so the synchronous run returns at once
    assert IJ.escape_pressed() is True          # untouched by the synchronous path

    blocking.started.clear()
    t = executer.do_command("Blocking Test Command")
    assert blocking.started.wait(5)
    assert IJ.escape_pressed() is False         # cleared before the thread started
    t.join(5)


def test_the_temp_current_image_is_per_thread(blocking):
    """`WindowManager.setTempCurrentImage(thread, imp)`, WindowManager.java:90-97.

    One slot would let a threaded command and the caller see each other's image,
    which is the bug the `Hashtable` exists to prevent — and it could not happen
    before #32, there being one thread.
    """
    mine, theirs = gray16(), gray16()
    WindowManager.set_current_image(mine)
    seen = []

    class Peek:
        def run(self, _arg):
            seen.append(WindowManager.current_image)

    executer.register("Peek", Peek)
    t = executer.do_command("Peek", theirs)
    t.join(5)
    assert seen == [theirs]                     # the thread saw its own
    assert WindowManager.current_image is mine  # and this one still sees ours


def test_current_image_ignores_another_threads_temp_entry():
    """The per-thread lookup, pinned without a command in the way.

    Asserting it through `do_command` is not enough and a mutation proved it: by the
    time the caller checks, the worker's `finally` has removed the row, so a
    `current_image` that read *any* entry would agree. A row belonging to a thread
    that is not running is the case that separates them.
    """
    mine, theirs = gray16(), gray16()
    WindowManager.set_current_image(mine)
    idle = threading.Thread(target=lambda: None, name="not running")
    WindowManager.set_temp_current_image(theirs, idle)
    assert WindowManager.current_image is mine
    assert WindowManager.temp_current_image is None      # not *this* thread's


def test_the_threaded_path_clears_its_temp_image_when_it_finishes():
    """`Executer.java:119-122` — the `finally`, guarded on `thread!=null`.

    A row left in the table would keep a finished command's image alive and, worse,
    hand it to whatever thread the interpreter reuses next.
    """
    imp = gray16()

    class Noop:
        def run(self, _arg):
            pass

    executer.register("Noop", Noop)
    e = Executer("Noop")
    t = e.start(imp)
    t.join(5)
    assert WindowManager.temp_current_image is None
    assert imp not in WindowManager._temp.values()


# -- 2. the recovery -------------------------------------------------------

def test_a_command_that_raises_leaves_the_status_clear_the_bar_full_and_unlocked():
    """`Executer.run`'s `catch (Throwable)`, Executer.java:74-118.

    All four effects, because each is a separate line there and dropping any one of
    them is invisible until the failure it was for.
    """
    imp = gray16()
    imp.lock()
    WindowManager.set_current_image(imp)
    IJ.show_status("half way through something")

    class Boom:
        def run(self, _arg):
            raise ValueError("deliberate")

    executer.register("Boom", Boom)
    executer.run("Boom")                    # does not raise: ij1 catches here

    assert IJ.statuses[-1] == ""            # :75
    assert IJ.progress[-1] == 1.0           # :76
    assert imp.locked is False              # :77-78
    assert any("deliberate" in m for m in IJ.logs)


def test_not_transcribed_escapes_the_synchronous_path_and_is_reported_on_the_thread():
    """The one exception `Executer.run` deliberately does not handle.

    Synchronously it must reach the caller — a test or a script has to see it. On a
    thread there is no caller, and Python's default hook would print to stderr where
    nobody looks, so `_run_reporting` says it in words instead. Both halves asserted,
    because catching it in `run` would pass the second and silently break the first.

    **The wording moved under [#99](https://github.com/aseeber/PyFiji/issues/99) and the
    class below is why.** `Missing` is a stand-in this test invented, not one of ADR 0018's
    three, so `report_shortfall`'s discriminator — the same test `command_survey.is_built`
    makes — reads it as a **built** row that reached a gap, and says so. That is the right
    reading of what the class actually is: it declares `run` and runs, and the thing that
    is not transcribed is whatever `run` reached. `tests/test_plugins.py` holds the other
    arm, where the factory really is a refusal and the sentence is unchanged.
    """
    class Missing:
        def run(self, _arg):
            raise NotTranscribed("ij1's SomeClass.someMethod (:123)")

    executer.register("Missing", Missing)

    with pytest.raises(NotTranscribed):
        executer.run("Missing")

    t = executer.do_command("Missing")
    t.join(5)
    assert IJ.statuses[-1] == "Missing: ij1's SomeClass.someMethod (:123)"
    assert any("reached something not transcribed" in m for m in IJ.logs)
    # And the majority path from the same door, so this test still covers both wordings:
    # a real refusal class names itself and keeps *"Not built yet"*.
    executer.register("Missing", executer.NotBuilt, "ij.plugin.SomeClass")
    executer.do_command("Missing").join(5)
    assert IJ.statuses[-1] == "Not built yet: Missing"
    assert any("is not transcribed" in m for m in IJ.logs)


def test_an_unknown_label_is_a_no_op_on_both_entry_points():
    """An unregistered command returns None and reports IJ1's unrecognized-command error
    (`Executer.java:180`, wired in Wave 3 `w3-2b`) without raising."""
    assert executer.run("No Such Command") is None
    t = executer.do_command("No Such Command")
    t.join(5)
    assert IJ.logs == [
        '<<error>> Unrecognized command: "No Such Command"',
        '<<error>> Unrecognized command: "No Such Command"',
    ]


# -- 3. the cancel, per site ----------------------------------------------

def two_page_tiff(tmp_path):
    import tifffile

    p = tmp_path / "two.tif"
    with tifffile.TiffWriter(p) as tw:
        for i in (1, 2):
            tw.write(np.full((8, 8), i * 100, np.uint16),
                     photometric="minisblack", contiguous=False)
    return p


def press_escape_after(n_reads):
    """A status listener that sets the flag once the read has begun.

    **The flag has to be set inside the loop**, because `Opener.java:844` clears it
    just before — so Escape held down before an open does nothing, which is ij1's
    behaviour and is asserted separately below. Hooking the `Reading: i/n` status is
    the closest thing to a key press arriving mid-read.
    """
    seen = []

    def listener(s):
        if s.startswith("Reading:"):
            seen.append(s)
            if len(seen) >= n_reads:
                IJ.set_escape_pressed()

    return listener


def test_escape_abandons_the_read_entirely_rather_than_truncating_it(tmp_path):
    """`Opener.openTiffStack:849-853` — beep, clear the bar, **return null**.

    Not a short stack: no image, even though page 1 had already been read when the
    key arrived. That distinction is the reason #32 decided the cancel per site, since
    `FolderOpener:376-377` beeps and `break`s and keeps what it had.
    """
    path = two_page_tiff(tmp_path)
    IJ.status_listener = press_escape_after(1)
    try:
        assert opener.read_tiff_planes(path) is None
    finally:
        IJ.status_listener = None
    assert IJ.beeps == 1
    assert IJ.progress[-1] == 1.0

    IJ.status_listener = press_escape_after(1)
    try:
        assert opener.open_image(path) is None      # and no ImagePlus, not a 1-slice one
    finally:
        IJ.status_listener = None


def test_a_read_that_is_not_cancelled_narrates_and_reports_progress(tmp_path):
    """The same loop's other three lines: `resetEscape`, the `Reading: i/n` status
    and `showProgress(i, n)` — whose `+1` makes the last page read 1.0 rather than
    one page short (`ProgressBar.java:118-131`)."""
    path = two_page_tiff(tmp_path)
    pages = opener.read_tiff_planes(path)
    assert len(pages) == 2
    assert "Reading: 1/2" in IJ.statuses
    assert "Reading: 2/2" in IJ.statuses
    assert IJ.progress[:2] == [0.5, 1.0]
    assert IJ.beeps == 0


def test_silent_mode_suppresses_the_status_but_not_the_progress(tmp_path):
    """`Opener.silentMode`, Opener.java:57 — it guards the status line only
    (`:848`), and the progress calls at `:889` and `:901` are outside it."""
    path = two_page_tiff(tmp_path)
    opener.read_tiff_planes(path, silent_mode=True)
    assert not any(s.startswith("Reading:") for s in IJ.statuses)
    assert IJ.progress[-1] == 1.0


def test_escape_held_before_a_read_does_nothing_because_the_reader_resets_it(tmp_path):
    """`Opener.java:844` — `IJ.resetEscape()` sits **before** the loop.

    So the reader clears the flag itself, and Escape cancels only a read that is
    already running. That is not redundant with `Executer`'s reset (`:46`): a file can
    be opened by something that is not a menu command — `--open` is exactly that — and
    without this line a flag left over from an earlier cancel would abandon the next
    read before it began, with nothing on screen connecting the two.

    Written as an assertion because the opposite is the intuitive guess, and it was
    mine: this test asserted `is None` first, and the code was right.
    """
    path = two_page_tiff(tmp_path)
    IJ.set_escape_pressed()
    pages = opener.read_tiff_planes(path)
    assert pages is not None and len(pages) == 2
    assert IJ.escape_pressed() is False
    assert IJ.beeps == 0


def test_escape_does_not_stop_a_stack_conversion_because_ij1s_does_not():
    """`StackConverter` is not one of the 22 files that poll `IJ.escapePressed()`.

    So `8-bit` on a 68-slice stack cannot be cancelled in Fiji, and PyFiji reproduces
    that rather than improving on it — ADR 0005's reproduce-the-defects rule applied
    to a behaviour. A poll added here would make Escape work on this command and fail
    on the next, which is worse than its not working at all.
    """
    from pyfiji.ij1.converter import Converter

    imp = gray16(n_slices=4)
    WindowManager.set_current_image(imp)
    IJ.set_escape_pressed()
    Converter().run("8-bit")
    assert imp.image_type == GRAY8              # converted anyway
    assert imp.stack_size() == 4                # and every slice, not a partial


# -- 4. the throttle -------------------------------------------------------

def test_the_bar_redraws_at_most_once_in_ninety_milliseconds():
    """`ProgressBar.java:104-105`. Ten thousand reports, twenty repaints.

    The clock is injected for the reason `IJ.show_time` takes seconds: a real
    `time.monotonic()` in here would make the assertion a race.
    """
    pb = progress_bar.ProgressBar()
    drawn = [pb.show(i / 10_000.0, now_ms=i * 2) for i in range(1, 10_000)]
    # A call every 2 ms redraws every 45th, so 9,999 reports become 222 repaints.
    assert sum(drawn) == 222 == len(range(1, 10_000)) // 45
    assert pb.last_time == 9_990 * 2                      # the last one that drew

    fresh = progress_bar.ProgressBar()
    assert fresh.show(0.1, now_ms=1_000) is True          # first call always draws
    assert fresh.show(0.2, now_ms=1_089) is False         # 89 ms later: dropped
    assert fresh.show(0.3, now_ms=1_090) is True          # 90 is not "< 90"


def test_finishing_ignores_the_throttle_so_the_bar_is_always_cleared():
    """`:96-103` returns before the clock is read at all.

    Which is what makes `IJ.showProgress(1.0)` reliable: a command whose last report
    was 1 ms ago still clears the bar rather than leaving it stuck near full.
    """
    pb = progress_bar.ProgressBar()
    assert pb.show(0.5, now_ms=1_000) is True
    assert pb.show(1.0, now_ms=1_001) is True
    assert pb.show_bar is False
    assert pb.progress is None                  # ij1's idle state: no widget


def test_the_redundant_looking_clause_in_the_throttle_is_reachable():
    """`time-lastTime<90 && progress!=1.0` — the second clause looks dead and is not.

    It is live exactly when `dual_display` is on, because then `progress >= 1` did
    **not** count as finished (`:81-82`), so a sub-process reporting 1.0 reaches the
    throttle. Without the clause that report would be dropped and the outer bar would
    never fill.
    """
    pb = progress_bar.ProgressBar()
    pb.show(-0.4, now_ms=1_000)                 # negative: enter dual display
    assert pb.dual_display is True
    assert pb.show(1.0, now_ms=1_001) is True   # 1 ms later, and not dropped
    # **And it did not *finish*.** `progress >= 1` only ends the bar when dual display
    # is off (`:81-82`), so a sub-process reporting 1.0 fills the fast bar and leaves
    # the outer one running. Without this pair the `return True` above is satisfied by
    # finishing instead, and dropping the guard survives — as a mutation showed.
    assert pb.dual_display is True
    assert pb.show_bar is True
    assert pb.fast_x == 1.0
    assert pb.show(0.9, now_ms=1_002) is False  # anything else inside 90 ms is dropped


def test_the_index_overload_is_a_different_fraction_from_the_double_one():
    """`ProgressBar.show(int,int)`, :118-131 — `(abs(i)+1)/abs(n)`.

    Callers pass a bare zero-based loop counter (`Opener.java:889` passes `i` and
    `info.length`), so dropping the `+1` leaves the bar one step short for the whole
    loop and it never reaches full.
    """
    IJ.show_progress_index(0, 2)
    IJ.show_progress_index(1, 2)
    assert IJ.progress == [0.5, 1.0]


def test_progress_state_carries_the_value_the_widget_should_draw():
    """`showBar` and `slowX`, :18 and :16 — and idle really is None, not 0.0.

    `draw_progress_bar(None)` fills the row flat, which is what Fiji looks like
    almost all the time; drawing an empty trough instead is the way to get this
    subtly wrong, and the two states are different code paths.
    """
    pb = progress_bar.ProgressBar()
    assert pb.progress is None
    pb.show(0.25, now_ms=1_000)
    assert pb.progress == 0.25
    pb.show(1.0, now_ms=2_000)
    assert pb.progress is None


# -- what the threading actually buys, measured ---------------------------

def test_a_real_conversion_off_the_thread_reports_progress_and_finishes():
    """End to end on the transcription: `do_command` on a stack big enough to report
    progress more than once, and every notification arrives.

    This is the case the threading is *for* — the command narrates while the caller
    is free — and it is asserted on the recorded lists rather than on timing, so it
    cannot flake.
    """
    from pyfiji.ij1.converter import Converter  # noqa: F401

    imp = gray16(n_slices=40)
    WindowManager.set_current_image(imp)
    t = executer.do_command("8-bit", imp)
    assert t.join(30) is None and not t.is_alive()
    assert imp.image_type == GRAY8
    assert any(s.startswith("Converting to 8-bits: ") for s in IJ.statuses)
    assert IJ.progress[-1] == 1.0
    assert imp.locked is False
    assert imp.display_range() == (0.0, 255.0)


def test_the_worker_really_is_another_thread():
    """Stated as an assertion because everything above would also pass if `start`
    quietly ran the command inline — and that is exactly the regression that would
    make the split meaningless while leaving the suite green."""
    seen = []

    class Where:
        def run(self, _arg):
            seen.append(threading.current_thread())

    executer.register("Where", Where)
    t = executer.do_command("Where")
    t.join(5)
    assert seen == [t]
    assert t is not threading.current_thread()

    seen.clear()
    executer.run("Where")
    assert seen == [threading.current_thread()]


def test_the_thread_is_named_after_the_command():
    """`new Thread(this, cmd)`, Executer.java:47 — the command's label is the
    thread's name, which is what makes a hung PyFiji legible in a stack dump."""
    t = executer.do_command("No Such Command")
    assert t.name == "No Such Command"
    t.join(5)


def test_numpy_releases_the_gil_so_the_caller_is_not_starved():
    """The claim `executer.py` makes to justify having no thread priority.

    ij1 lowers a command's priority (`:48`) and Python cannot, so what keeps the UI
    responsive is that the heavy work is in numpy. Asserted rather than assumed: a
    counter spun on this thread must keep advancing while a large conversion runs.
    A pure-Python command would starve it, and this is the difference.
    """
    imp = ImagePlus.from_array("s", np.zeros((6, 512, 512), np.uint16))
    imp.set_display_range(0.0, 1000.0)
    WindowManager.set_current_image(imp)
    ticks = 0
    t = executer.do_command("8-bit", imp)
    while t.is_alive():
        ticks += 1
        time.sleep(0)
    t.join(5)
    assert imp.image_type == GRAY8
    assert ticks > 100, f"the caller got {ticks} turns while the command ran"
