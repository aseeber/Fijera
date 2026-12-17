"""`ij.plugin.ScreenGrabber`'s three rows, built — [#599](https://github.com/aseeber/PyFiji/issues/599).

    label               arg      bucket   captures                        cell
    Capture Screen      (none)   runs     gui.screen_bounds()             command-effects.tsv:395
    Capture Delayed...  delay    runs     the same, ten seconds later     :396
    Capture Image       image    runs     capture_image_bounds(imp)       :397

WHAT THIS FILE GRADES, AND THE ONE THING IT WILL NOT
====================================================
**It grades the call and the bounds it is given, and never a pixel of the screen.**
`docs/wayfinder/sampled-cells.tsv:18` ruled the tier of these cells *a coin* and discharged
them with a standing instruction — *"assert the `Robot.createScreenCapture` call and the
bounds it is given, not `img.px`: the row digests whatever was on the screen"* — and
`docs/wayfinder/cell-reproducibility.tsv:395-397` records two of the three as not reproducing
at all, under the class of difference `the desktop`.

**No test here reads the real screen, and that is a rule rather than an accident.**
`docs/agents/measuring.md` keeps the screen behind the `desktop` lock; every test below
installs `_Recorder` as `ij1/screen_grabber.robot`, which writes down the rectangle it was
asked for and hands back a blank raster of that size. `ui/screen_grabber` — the module that
would really call `QScreen.grabWindow` — is reached by exactly one test in this file and only
to construct `QImage`s by hand. `conftest._no_leaked_screen_door` is the mechanism that keeps
a leaked `MainWindow` from making that false, and §6 asserts the rule directly.

**No Fiji was launched and no reference was taken.** Every figure below comes off
`docs/wayfinder/command-effects.tsv`, the pinned tree under `build/ij1src/`, and this package.

The readings that are **derived here rather than restated**, so
`docs/wayfinder/screen-grabber-rows.md` cannot rot in place:

1. `Capture Image`'s `img.title` — `window_manager.get_unique_name` over the specimen's own
   title, not the literal `s-1.tif`.
2. `Capture Image`'s `img.win` width and height — `image_window.frame_size`, on both
   specimens, including *why the two agree* when the images do not.
3. The screen rows' `img.mag` and `img.win` — `image_window.initial_mag` and `frame_size` over
   the captured 2560x1440, against the 2560x1392 work area PyFiji holds.
4. `img.bd` and `img.lut` on all three — driven, off the `ImagePlus` the row actually makes.
5. The `java.awt.Robot` population — re-grepped out of the pinned tree, not read off
   `cause-bounds.tsv`.
6. The static nobody writes, and the method/field pair Python cannot carry — read off
   `ScreenGrabber.java` and `ImageCanvas.java` themselves.
7. Which of the three text measurers lays the `Delayed Capture` dialog out.
"""

from __future__ import annotations

import inspect
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import mechanism_reach

from pyfiji.ij1 import (
    awt_image,
    executer,
    fonts,
    generic_dialog,
    gui,
    image_canvas,
    image_plus,
    image_window,
    macro,
    prefs,
    screen_grabber,
)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass where
#: nobody has unpacked the tarball. `tests/test_compiler_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

#: The three paths this ticket owns, off the issue body's own `pyfiji-ticket-paths` marker.
#: Written out rather than re-derived so that a row silently leaving the menu fails here too.
OWNED_PATHS = ("Plugins > Utilities > Capture Delayed...",
               "Plugins > Utilities > Capture Image",
               "Plugins > Utilities > Capture Screen")

OURS = ("Capture Screen", "Capture Delayed...", "Capture Image")

#: The name this class refused under from #380 to #599. Kept as a string so §7 can assert it
#: is **gone** from the vocabulary rather than merely absent from a list somebody retyped.
RETIRED_MECHANISM = "java.awt.Robot"

ROWS = {r["label"]: r for r in cs.effects() if r["klass"] == "ij.plugin.ScreenGrabber"}


#: The monitor the reference ran on, as the two committed cells report it: `img.w`/`img.h` of
#: the screenshot, and the work area under it. `GUI.getScreenBounds` answers the first and
#: `GUI.getMaxWindowBounds` the second, and the 48 px between them is the taskbar.
SCREEN = (0, 0, 2560, 1440)
WORK_AREA = (0, 0, 2560, 1392)

#: `test_binner.ORIGIN` — the window origin `command_effects.js`'s `wpos=reset` leaves.
ORIGIN = (1564, 137)

SELECTORS = (image_window.SELECTOR_HEIGHT,)


def real(text):
    """ij1's own measured advances at `Dialog 12`. `tests/test_printer.py`'s measurer."""
    return fonts.java_string_bounds_width(text, 12)


def crude(text):
    """7 px per character — `tests/test_printer.crude`, for its reason."""
    return 7 * len(text)


def zero(_text):
    """0 px for every string, and **the one this class's dialog does not survive**."""
    return 0


MEASURERS = (("real", real), ("crude", crude), ("zero", zero))


class _Recorder:
    """`ij1/screen_grabber.robot`'s protocol, as a notebook — and this file's whole safety rule.

    It records every rectangle it was handed and answers a **blank** raster of that size. So
    what §2 and §3 assert is the argument at the boundary, which is exactly the discharge
    `docs/wayfinder/sampled-cells.tsv:18` wrote for these rows, and the pixels are known to be
    zeros rather than unknown to be anybody's desktop.

    `ui/screen_grabber._Robot` is the real one and no test here installs it.
    """

    def __init__(self):
        self.rects = []

    def create_screen_capture(self, rect):
        self.rects.append(rect)
        _x, _y, w, h = rect
        return awt_image.from_screen_capture(np.zeros((h, w, 3), dtype=np.uint8))


@pytest.fixture
def robot():
    """A `_Recorder` installed as the seam, taken out again by `conftest`.

    Installed by assignment rather than by `monkeypatch`, because
    `conftest._no_leaked_screen_door` is what removes it and that fixture is the one this
    file's §6 asserts the existence of. Using `monkeypatch` here would restore the global by a
    route the rest of the suite does not have, and the leak this file cares about is the
    suite's.
    """
    recorder = _Recorder()
    screen_grabber.robot = recorder
    return recorder


@pytest.fixture
def screen():
    """`gui.screen_bounds` answering the monitor the reference ran on.

    `monkeypatch` is not used for the same reason `robot` above does not, and the teardown is
    `conftest._no_leaked_screen_door`'s. The value is `SCREEN`, which §3 derives from the
    cells rather than asserting.
    """
    gui.screen_bounds_listener = lambda: SCREEN


@pytest.fixture
def shown():
    """`image_plus.show_listener` as a list of what was shown, with a window on each.

    `:23`'s `imp2.show()` is reachable on every path that captures, so a file that did not
    install one would be driving `run` into a `RuntimeError` naming an uninstalled seam and
    calling that a pass. The window handed back is a real `image_window.ImageWindow`, because
    §3 reads `img.mag` and `img.win` off it.
    """
    opened = []

    def show(imp):
        mag = image_window.initial_mag(imp.width, imp.height, WORK_AREA[2], WORK_AREA[3])
        # **No selector bar**, and it is derived rather than assumed: a capture is one slice
        # (`img.n=1` on all three cells), so `ImageWindow` is the plain one and not a
        # `StackWindow`. Handing it `SELECTORS` would add 22 px and make `img.win` 1162 where
        # the cells record 1140 — which is how this fixture caught itself.
        selectors = SELECTORS if imp.stack_size() > 1 else ()
        win = image_window.ImageWindow(imp, ORIGIN, WORK_AREA, selectors, mag)
        # The canvas is `ui/image_window`'s in the application and `specimen`'s here: an
        # `ij1/` window holds no widget, so a test that wants `img.mag` off the window has to
        # put one there. `ImageWindow.canvas` is the attribute `command_survey._Window`
        # fills the same way.
        canvas = image_canvas.ImageCanvas(imp, win, int(imp.width * mag),
                                          int(imp.height * mag))
        canvas.magnification = mag
        win.canvas = canvas
        opened.append(imp)
        return win

    image_plus.show_listener = show
    yield opened
    image_plus.show_listener = None


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    """`IJ.wait` records into `IJ.waits` (as the real one does first) and does not sleep.

    The assertions on `IJ.waits` read exactly what the real method would have recorded.
    """
    monkeypatch.setattr(IJ, "wait", lambda ms: IJ.waits.append(ms))


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's one static and the dialog seams.

    The thread name goes back for `tests/test_binner.py`'s reason: `macro.get_options` gates on
    it and a leaked `Run$_` name makes a *later* file's dialog take the macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    screen_grabber.reset()
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None


#: The two specimens `command_effects.js` drives, as `tests/test_zoom.SPECIMENS` spells them.
SPECIMENS = {"a": (64, 64, 17, np.uint8), "b": (96, 64, 16, np.uint16)}


def specimen(which="a"):
    """One of #43's two preconditions as an image, a window and a canvas.

    `tests/test_zoom.specimen`, and this file needs it for the same reason that one does:
    `command_survey.precondition` installs `command_survey._Window`, a stand-in whose `bounds`
    is an **attribute** where #295's window protocol has a method, and `captureImage` reads the
    protocol. That stand-in's own docstring names `Image ▸ Zoom` as the rows driven against
    `image_window.ImageWindow` instead; `Plugins ▸ Utilities`' capture rows are the second set,
    and since #599 they are the set that reads a *canvas* off the window too.
    """
    w, h, n, dtype = SPECIMENS[which]
    imp = image_plus.ImagePlus("s.tif", np.zeros((n, h, w), dtype=dtype))
    win = image_window.ImageWindow(imp, ORIGIN, WORK_AREA, SELECTORS, 1.0)
    canvas = image_canvas.ImageCanvas(imp, win, imp.width, imp.height)
    win.canvas = canvas
    imp.win = win
    WindowManager.set_current_image(imp)
    return imp, win, canvas


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`.

    The harness's own, for the readings that want the **image titles a run had open** —
    `getUniqueName` is a question about `WindowManager`'s list and not about a window.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    IJ.waits.clear()
    IJ.statuses.clear()
    IJ.beeps = 0
    macro.reset_abort()
    return WindowManager.current_image


@pytest.fixture
def macro_door(monkeypatch):
    """The arm the reference drove, and the sleep taken out of it.

    Two things, and the second is the only concession in this file. The options string carries
    no key any dialog label would match, so every `get_next_*` reads its own default back —
    `command_effects.js`'s own way of suppressing a dialog and what makes this the *macro* arm
    of `docs/wayfinder/the-macro-fork.md`.

    And `IJ.wait` is replaced by its own recording half. The transcription really sleeps, which
    is the fidelity `command-effects.tsv:396`'s `ms_a=10216` measures; a suite that proved it by
    waiting ten seconds per assertion would be measuring the clock. `IJ.waits` is the list the
    real method appends to first, so what is asserted below is exactly what the real method
    would have recorded.
    """
    threading.current_thread().name = "Run$_test_screen_grabber"
    macro.set_options("pyfiji-suppresses-the-dialog")
    generic_dialog.measurer = lambda: real
    monkeypatch.setattr(IJ, "wait", lambda ms: IJ.waits.append(ms))
    IJ.waits.clear()
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.beeps = 0
    yield
    macro.set_options(None)


def cell(label, key, specimen="a"):
    """The `key=value` one row's `after_<specimen>` recorded, or `None`."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name == key:
            return value
    return None


def observable(label, key, specimen="a"):
    """The `before>after` one row's `obs_<specimen>` recorded for a key, or `None` when the
    key is absent — which is the harness saying the term **did not move**."""
    for part in ROWS[label][f"obs_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name == key:
            return value
    return None


# ===========================================================================
# 1. The registry: three labels that run, and a fourth that is not ours
# ===========================================================================

def test_all_three_rows_are_menu_rows_and_none_of_them_is_a_menu_gap():
    """`MENU_ROWS` and an **empty** `MENU_GAPS`, which is the inverse of #380's split.

    The negative half matters more than the positive: a `MENU_ROWS` entry outside
    `BUILT_LABELS` classifies as `an unbuilt arm`, which `destination_check` counts as
    undischarged, so the difference between the two tables is the difference between this
    ticket being done and not. `MENU_GAPS` is kept rather than deleted for
    `clipboard.MENU_GAPS`' reason — an absent table says nobody asked and an empty one says
    the answer is none.
    """
    assert set(screen_grabber.MENU_ROWS) == set(OURS)
    assert set(screen_grabber.BUILT_LABELS) == set(OURS)
    assert screen_grabber.MENU_GAPS == {}
    assert screen_grabber.MENU_COMMAND is screen_grabber.ScreenGrabber
    assert not hasattr(screen_grabber, "LABELS"), (
        "#380's table, renamed to MENU_ROWS when the rows started running")


def test_a_click_on_each_row_reaches_the_class_and_captures(macro_door, robot, screen, shown):
    """The click, through the registry — and it goes all the way to a picture now.

    `executer.COMMANDS` is where #380's `NeedsMechanism` sat; what is there instead is the
    class, and `cs.is_built` is the predicate `classify_row` asks. Each click ends with one
    rectangle in the recorder and one image shown, which is the whole of what a capture row
    does.

    `macro_door` for the one arm of the three that has a dialog in it, and for the reason that
    fixture gives: the reference drove every row that way, and the ten seconds `Capture
    Delayed...` really spends are recorded rather than waited out.
    """
    for label in OURS:
        specimen("a")
        robot.rects.clear()
        shown.clear()
        IJ.waits.clear()
        factory, argument = executer.COMMANDS[label]
        assert factory is screen_grabber.ScreenGrabber
        assert cs.is_built(factory, label)
        assert argument == screen_grabber.MENU_ROWS[label]
        executer.run(label)
        assert len(robot.rects) == 1, f"{label}: one screen read per click"
        assert len(shown) == 1, f"{label}: :22-23 showed the capture"


def test_the_three_rows_run_and_the_backlog_no_longer_holds_them():
    """`classify_row` says `runs` and `backlog_rows` says nothing, which is #150's landing rule.

    The second half is the one that cannot be faked by a registry edit: a row that is
    classified `runs` and still sits in the backlog would be a row somebody declared done.
    """
    # `prefs.reset()` first, and it is `conftest._fresh_menu_bar`'s own call rather than a
    # convenience: `command_survey.pyfiji_tree` loads the preference file before importing the
    # modules that read one, and this file's imports have already read keys from their
    # defaults by the time a test runs. A fresh JVM is what the reset models.
    prefs.reset()
    ours, commands = cs.pyfiji_rows()
    shown_rows = {r["path"]: r for r in ours}
    for path in OWNED_PATHS:
        assert path in shown_rows, f"{path} is no longer a row PyFiji shows"
        assert cs.classify_row(shown_rows[path], commands) == "runs"
    backlog = {r["path"] for r in cs.backlog_rows(ours, commands)}
    assert not (set(OWNED_PATHS) & backlog)


def test_the_popup_row_with_the_trailing_space_is_not_this_modules():
    """`<popup> > Capture Screen ` is a **different label** and a different module's refusal.

    The macro file's own trailing space makes it a label with no command-table entry
    (`docs/wayfinder/command-inventory.md:402-406`), answered through `macro_installer`'s
    interpreter gap. A module keying on the visible text would take a row off a module that
    already refuses it — and this landing did not move it: the three labels that started
    running are the three with command-table entries, and `executer.answers` is still false
    for the fourth.

    **What this row waits on is not restated here**, which is `tools/claim_audit.py`'s rule
    and this test is where it fired: the first draft named the mechanism in the sentence and
    the audit read it as a live claim about a module that has been built since #578. A second
    copy of `executer.MECHANISM_GAPS` is the thing that goes stale; the assertion below is a
    question asked of the registry instead.
    """
    assert "Capture Screen " not in screen_grabber.MENU_ROWS
    assert not executer.answers("Capture Screen ")


@needs_tree
def test_flatten_is_a_fourth_argument_and_not_a_fourth_row():
    """`:16` is `arg.equals("image") || arg.equals("flatten")`, and only three labels exist.

    Four arguments, three arms, three rows. `flatten` reaches `captureImage` from
    `IJ.run`'s door and from nowhere on the menu, so `MENU_ROWS` has three keys where the fork
    has four — a shape a transcription keyed on the fork rather than on the command table would
    have got wrong in the direction ADR 0018 cares about, by inventing a row.
    """
    source = open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert 'arg.equals("image") || arg.equals("flatten")' in source
    assert len(screen_grabber.MENU_ROWS) == 3
    assert sorted(screen_grabber.MENU_ROWS.values()) == ["", "delay", "image"]
    assert not any(r["klass"] == "ij.plugin.ScreenGrabber" and r["arg"] == "flatten"
                   for r in cs.effects())


def test_the_fourth_argument_still_reaches_the_image_arm(robot, screen, shown):
    """And it is driven, because `:16`'s disjunction is a statement and not a comment.

    The test above reads the fork out of ij1's source; this one asserts PyFiji takes it. The
    two together are what keeps `flatten` from being a key somebody deleted as unused — it is
    reachable from `IJ.run("Capture Image")`'s sibling door, which is the door a macro uses.
    """
    imp, _win, _canvas = specimen("a")
    screen_grabber.ScreenGrabber().run("flatten")
    assert robot.rects == [screen_grabber.capture_image_bounds(imp)]
    assert len(shown) == 1


# ===========================================================================
# 2. The three arms, driven — the call, and the bounds it is given
# ===========================================================================

def test_the_screen_arm_captures_exactly_what_getscreenbounds_answered(robot, screen, shown):
    """`:49-51` — one rectangle, and it is the seam's, untouched.

    The discharge instruction asks for *the call and the bounds it is given*, and on this arm
    the bounds are a **screen measurement** rather than arithmetic: `GUI.getScreenBounds`, a
    seam this package did not have until #599. So what is asserted is identity — whatever
    `gui.screen_bounds` answers is what reaches the capture, with nothing added, clipped or
    shrunk on the way.

    The title is ij1's literal `"Screenshot"` at `:51`, which both committed cells record.
    """
    specimen("a")
    screen_grabber.ScreenGrabber().run("")
    assert robot.rects == [SCREEN]
    assert [imp.title for imp in shown] == ["Screenshot"]
    assert cell("Capture Screen", "img.title") == "Screenshot"


def test_the_screen_arm_takes_the_monitor_and_not_the_work_area(robot, shown):
    """The two rectangles are 48 px apart and the row takes the **taller** one.

    `GUI.getScreenBounds` and `GUI.getMaxWindowBounds` are one ij1 method under two names and
    two seams here. Driven with both installed and answering different rectangles, so a
    transcription that reached for the work area — the one PyFiji has had since #326 — would
    capture 2560x1392 and fail on the height. The cells record 1440.
    """
    gui.screen_bounds_listener = lambda: SCREEN
    gui.max_window_bounds_listener = lambda: WORK_AREA
    specimen("a")
    screen_grabber.ScreenGrabber().run("")
    assert robot.rects == [SCREEN]
    assert robot.rects[0][3] - WORK_AREA[3] == 48, "the taskbar is inside the picture"
    assert (cell("Capture Screen", "img.w"), cell("Capture Screen", "img.h")) == ("2560", "1440")


def test_the_delayed_arm_spends_ten_seconds_and_one_beep_before_it_captures(
        macro_door, robot, screen, shown):
    """`:35-39`, the whole countdown, and the beep is on the **ninth** of ten iterations.

    `delay>4 && i==delay-2` at the default 10 is `i==8`, which is the ninth pass, so the beep
    sounds one second before the capture rather than two. The status line counts from `i+1`
    while the guard counts from `i`, so the line the beep rides on reads `9/10`.

    Ten waits of a second each is what `ms_a=10216` and `ms_b=10231` are: `command_effects.js`
    timed this row through the macro door, where the dialog returns its default at once, so the
    216 ms and 231 ms above ten seconds are the whole of the rest of the row.

    And the countdown is **above** the capture, which the recorder is what proves: the
    rectangle arrives after ten waits and not before.
    """
    specimen("a")
    screen_grabber.ScreenGrabber().run("delay")
    assert IJ.waits == [1000] * 10
    assert IJ.beeps == 1
    # The countdown's own ten lines, by index: `show()` at `:23` writes a status line of its
    # own after them, so the last line of the row is not the last line of the loop.
    assert IJ.statuses[:10] == [f"Delayed capture: {i + 1}/10" for i in range(10)]
    assert IJ.statuses[8] == "Delayed capture: 9/10", "the beep rides on the ninth line"
    assert robot.rects == [SCREEN]
    assert [imp.title for imp in shown] == ["Screenshot"]
    assert int(ROWS["Capture Delayed..."]["ms_a"]) > 10_000
    assert int(ROWS["Capture Screen"]["ms_a"]) < 1_000


def test_the_screen_arm_is_the_delayed_arms_and_the_signature_is_ij1s_again():
    """`:40` is `return captureScreen()` and **it takes no argument any more**.

    #380 gave `capture_screen` one PyFiji-only parameter so that the two rows stopping at `:48`
    could be owed two different refusal sentences — `capture_screen(arg="")`, declared as a
    divergence in that module's last section. With the mechanism paid there are no sentences
    and the parameter is gone, which makes it the one divergence in this tree whose whole cause
    was a refusal.

    Asserted off the signature rather than argued, so re-adding a parameter for some other
    reason means saying so here first.
    """
    params = list(inspect.signature(screen_grabber.ScreenGrabber.capture_screen).parameters)
    assert params == ["self"], "ij1's captureScreen() takes no argument"
    source = inspect.getsource(screen_grabber.ScreenGrabber.capture_delayed)
    assert "self.capture_screen()" in source


@needs_tree
def test_ij1s_own_capturescreen_takes_no_argument_either():
    """The other half of the claim above, read off the pinned tree rather than remembered.

    A signature assertion on PyFiji's side only says the two agree if somebody checked what
    ij1's is; this is that check, and it is what would fire if a version bump gave
    `captureScreen` an argument of its own.
    """
    source = open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert "public ImagePlus captureScreen() {" in source


def test_the_delay_the_dialog_offers_is_the_static_and_the_static_never_moves(
        macro_door, robot, screen, shown):
    """`:12` is written once and `:32` is a **local** that shadows it.

    So a second click offers 10 again whatever the first one answered — ij1's, and a defect
    only in the sense that it is surely not what was meant. A transcription that assigned the
    module global here would give PyFiji a row that remembers where ij1's forgets, which is the
    standing rule about a transcription that improves its target.
    """
    specimen("a")
    assert screen_grabber._delay == 10
    screen_grabber.ScreenGrabber().run("delay")
    assert screen_grabber._delay == 10


def test_a_cancelled_dialog_captures_nothing_and_shows_nothing(robot, screen, shown):
    """`:30-31` — and with the row built, this is a path through `run` that is silent.

    `captureDelayed` returns null, `run`'s `:22` guard skips the show, and nothing reaches the
    screen read at all. #380 could not reach this: its refusal was below the dialog, so every
    drive of this arm ended in a raise and the cancel arm was a transcribed `if` with no way to
    take it.

    Driven on the **click** arm — the macro fork never cancels — so the dialog is really laid
    out, with ij1's own measured advances.
    """
    specimen("a")
    generic_dialog.measurer = lambda: real
    generic_dialog.show_listener = lambda gd: setattr(gd, "was_canceled", True)
    assert screen_grabber.ScreenGrabber().capture_delayed() is None
    screen_grabber.ScreenGrabber().run("delay")
    assert robot.rects == []
    assert shown == []


@pytest.mark.parametrize("typed,waits", ((-1, 0), (61, 60), (0, 0), (3, 3)))
def test_the_two_clamps_bound_the_loop_rather_than_the_widget(typed, waits, robot, screen,
                                                              shown, monkeypatch):
    """`:33` and `:34`, driven through the macro door with four answers.

    `addNumericField` accepts any number, so the guard is the plugin's: a negative delay
    returns null before the loop (`:33`) and anything over a minute is cut to 60 (`:34`) rather
    than slept through. 61 is the one that matters — the clamp is why this row cannot be made
    to wait an hour by typing one — and 3 is the control that shows the loop is otherwise the
    number typed.

    The answers arrive through `Macro.setOptions`, keyed on the field's own label, which is the
    mechanism `GenericDialog.show_dialog`'s macro branch uses and not a poke at an internal.
    """
    threading.current_thread().name = "Run$_test_screen_grabber_clamp"
    macro.set_options(f"delay={typed}")
    monkeypatch.setattr(IJ, "wait", lambda ms: IJ.waits.append(ms))
    IJ.waits.clear()
    specimen("a")
    screen_grabber.ScreenGrabber().run("delay")
    assert IJ.waits == [1000] * waits
    assert robot.rects == ([] if typed < 0 else [SCREEN])
    assert len(shown) == (0 if typed < 0 else 1)


def test_the_image_arm_raises_the_window_waits_750ms_and_captures_the_canvas(
        macro_door, robot, screen, shown):
    """`:65-72` and `:76-79`, which is `ms_a=803` with the 53 ms of the rest of the row on top.

    The raise is the one PyFiji records rather than performs (`image_window.ImageWindow.to_front`
    counts), and `docs/wayfinder/the-sixth-door.tsv:37` files it as *"the raise is incidental"* —
    a verdict that is only true of a row that actually raises.

    The rectangle is `capture_image_bounds`', which §4 derives from the window's own geometry;
    here it is asserted to be *the one that reached the capture*, which is the half #380 could
    not drive.
    """
    imp, win, _canvas = specimen("a")
    before = win.fronted
    screen_grabber.ScreenGrabber().run("image")
    assert win.fronted == before + 1
    assert IJ.waits == [500, 250]
    assert robot.rects == [screen_grabber.capture_image_bounds(imp)]
    assert 750 < int(ROWS["Capture Image"]["ms_a"]) < 1_000


def test_with_no_image_open_the_image_arm_answers_without_capturing(robot, screen, shown):
    """`:58-61` — the one state in which an arm of this class reads no screen at all.

    `IJ.get_image()` is PyFiji's declared divergence: ij1 ends the JVM here and PyFiji returns
    `None` after showing the same dialog. Either way `captureImage` takes `:59-61`'s early
    return, `run`'s `imp2` is null and `:22`'s guard skips the show — so what happens is
    `There are no images open` and nothing else.
    """
    assert WindowManager.current_image is None
    IJ.logs.clear()
    assert screen_grabber.ScreenGrabber().capture_image() is None
    assert any("There are no images open" in str(entry) for entry in IJ.logs)
    screen_grabber.ScreenGrabber().run("image")   # and `run` swallows the None at `:22`
    assert robot.rects == []
    assert shown == []


def test_an_image_with_no_window_returns_before_the_capture(robot, screen, shown):
    """`:63-64` — the second null path, and it is not the same as the first.

    An `ImagePlus` that was never shown has no window, so there is no rectangle to compute and
    `captureImage` returns before `:65`'s raise. `IJ.noImage()` is **not** shown here, which is
    what separates this arm from the one above: ij1 is silent on it.
    """
    imp = image_plus.ImagePlus("hidden.tif", np.zeros((1, 8, 8), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    IJ.logs.clear()
    assert screen_grabber.ScreenGrabber().capture_image() is None
    assert IJ.logs == []
    assert robot.rects == []


# ===========================================================================
# 3. The committed cells, driven and derived — everything but `img.px`
# ===========================================================================

def test_the_captured_image_takes_a_unique_name_and_the_row_derives_which_one(
        staged, robot, screen, shown):
    """`:83` — `WindowManager.getUniqueName(imp.getTitle())`, the **one-argument** form.

    Derived rather than restated: the specimen's own title goes through
    `window_manager.get_unique_name` and the answer is compared to the cell. The one-argument
    form passes `null` for the image and therefore always strips a trailing `-N`
    (`WindowManager.java:357-359`), which is why the extension rule is the only one that fires
    here — `s.tif`'s last dot is four from the end, so `.tif` is an extension and the suffix
    goes before it.

    And it is **driven**: #380 could derive this term and could not watch the row produce it,
    because `:83` is five statements below where that port stopped.
    """
    assert cell("Capture Image", "img.title") == "s-1.tif"
    assert staged.title == "s.tif"
    assert WindowManager.get_unique_name(staged.title) == "s-1.tif"
    _imp, _win, _canvas = specimen("a")
    screen_grabber.ScreenGrabber().run("image")
    assert [imp.title for imp in shown] == ["s-1.tif"]


@pytest.mark.parametrize("which,width", (("a", 64), ("b", 96)))
def test_the_captured_window_is_the_same_size_on_two_different_specimens(which, width):
    """`img.win` is `...,154,124` on **both** arms, and the images behind it are not the same.

    `ImageWindow.MIN_WIDTH` is 128 and both specimens are under it, so `small_image_margins`
    pads each to the same frame. That is why the cell's last two terms agree while `img.w`
    disagrees — and `img.w` is *absent from the observable* on both arms, which is the harness
    saying the capture is exactly the size of the image it came from.
    """
    w, h = image_window.frame_size(width, 64, 1.0)
    assert (w, h) == (154, 124)
    assert cell("Capture Image", "img.win", which).endswith(",154,124")
    assert observable("Capture Image", "img.w", which) is None
    assert observable("Capture Image", "img.h", which) is None


def test_the_screenshots_window_geometry_is_pyfijis_own_arithmetic(robot, screen, shown):
    """`img.mag=0.75` and `img.win=...,1946,1140`, both derived from the captured size.

    A 2560x1440 RGB image on a 2560x1392 work area fits at 0.75 and packs into a 1946x1140
    frame, and `image_window` answers both without a screen. The driven half is new: the window
    the row's own `show()` opens carries that magnification, so the arithmetic and the row now
    agree rather than merely matching the cell separately.
    """
    assert image_window.initial_mag(2560, 1440, WORK_AREA[2], WORK_AREA[3]) == 0.75
    assert image_window.frame_size(2560, 1440, 0.75) == (1946, 1140)
    for label in ("Capture Screen", "Capture Delayed..."):
        assert cell(label, "img.mag") == "0.75"
        assert cell(label, "img.win").endswith(",1946,1140")
    specimen("a")
    gui.screen_bounds_listener = lambda: SCREEN
    screen_grabber.ScreenGrabber().run("")
    assert shown[0].win.canvas.magnification == 0.75
    assert tuple(shown[0].win.bounds())[2:] == (1946, 1140)


def test_the_capture_is_twenty_four_bit_rgb_with_a_direct_lut_on_all_three_rows(
        macro_door, robot, screen, shown):
    """`img.bd=24` and `img.lut=direct`, off the `ImagePlus` the row actually built.

    This is the term `awt_image.from_screen_capture` decides and it decides it by one fact:
    `Robot.createScreenCapture` returns a `TYPE_INT_RGB` `BufferedImage`, which is in
    `RGB_TYPES`, so `ImagePlus.from_awt_image` skips `:632`'s multi-band split and takes
    `:657-661`'s `ColorProcessor` arm. A `bi_type` of `None` — a Toolkit image — would come out
    the same way here and a `TYPE_BYTE_GRAY` would come out 8-bit, so the constant is load
    bearing and is asserted against ij1's own method rather than chosen.
    """
    for label, arg in (("Capture Screen", ""), ("Capture Delayed...", "delay"),
                       ("Capture Image", "image")):
        specimen("a")
        shown.clear()
        screen_grabber.ScreenGrabber().run(arg)
        made = shown[0]
        assert made.bit_depth() == 24, label
        assert cs.lut_string(made) == "direct", label
        assert cell(label, "img.bd") == "24"
        assert cell(label, "img.lut") == "direct"


def test_from_screen_capture_states_the_four_facts_and_refuses_anything_else():
    """`awt_image.from_screen_capture` — the first `AwtImage` here no decoder produced.

    The four facts are `Robot.createScreenCapture`'s and they are asserted rather than
    inferred: a three-band uint8 raster, no palette, no transparent index, and
    `TYPE_INT_RGB`. The guard is the other half — an array of some other shape or dtype is a
    programming error on this side of the seam, not a decoder's report, so it raises rather
    than making an `AwtImage` that lies about what produced it.
    """
    awt = awt_image.from_screen_capture(np.zeros((3, 5, 3), dtype=np.uint8))
    assert awt.palette is None
    assert awt.transparent == -1
    assert awt.bi_type == awt_image.TYPE_INT_RGB
    assert awt.bi_type in awt_image.RGB_TYPES, "so :632's multi-band split is not taken"
    assert awt.n_bands == 3
    for bad in (np.zeros((3, 5), dtype=np.uint8), np.zeros((3, 5, 4), dtype=np.uint8),
                np.zeros((3, 5, 3), dtype=np.uint16)):
        with pytest.raises(ValueError):
            awt_image.from_screen_capture(bad)


def test_every_term_of_the_three_cells_but_one_is_the_same_on_both_specimens():
    """The six `img.px` digests are six different values and nothing else disagrees like that.

    `docs/wayfinder/sampled-cells.tsv:18` called the tier *"a coin"* because `img.px` was the
    only term that made the two specimens disagree on `Capture Screen`. Re-derived here rather
    than quoted, and extended to all three rows: the constants of a screen capture —
    `img.bd=24`, `img.lut=direct`, `img.n=1`, `img.dims=1,1,1`, `img.dmin=0`, `img.dmax=255` and
    an empty label digest — are identical across six readings, and the pixels are identical
    across none.
    """
    constants = ("img.bd", "img.lut", "img.n", "img.dims", "img.dmin", "img.dmax",
                 "img.labels", "img.roi", "img.ovl", "img.thr", "img.fi")
    for label in OURS:
        for key in constants:
            assert cell(label, key, "a") == cell(label, key, "b"), f"{label} {key}"
    digests = {cell(label, "img.px", which) for label in OURS for which in "ab"}
    assert len(digests) == 6, "six readings of a screen, six different pictures"


def test_the_reproducibility_census_splits_this_class_two_to_one_and_still_does():
    """Two rows do not reproduce and one does, and the split is the **rectangle**, not the door.

    All three construct a Robot, so a census keyed on the mechanism grades all three the same —
    and `tools/cause_bounds.py` records that overshoot rather than hiding it: `keeps 3`,
    `missed_labels=Capture Image`. Building the rows changes none of it, which is the point of
    asserting it after the landing: `img.px` is unassertable here for a reason about the
    *desktop*, and a port that can now take the picture has not made the picture predictable.
    """
    census = {r["label"]: r for r in cs.read_tsv("cell-reproducibility.tsv")}
    assert census["Capture Screen"]["reproduces"] == "no"
    assert census["Capture Delayed..."]["reproduces"] == "no"
    assert census["Capture Image"]["reproduces"] == "yes"
    assert {census[label]["class_of_difference"] for label in
            ("Capture Screen", "Capture Delayed...")} == {"the desktop"}
    bounds = {r["cause"]: r for r in cs.read_tsv("cause-bounds.tsv")}["the desktop"]
    assert (bounds["candidates"], bounds["keeps"], bounds["drops"]) == ("3", "3", "0")
    assert bounds["missed_labels"] == "Capture Image"


# ===========================================================================
# 4. The bounds each arm computes
# ===========================================================================

@pytest.mark.parametrize("which", ("a", "b"))
def test_the_bounds_the_image_arm_computes_are_the_canvas_rectangle(which):
    """`:67-72` — the window origin plus the canvas's origin inside it, at the drawn size.

    Both halves are readings PyFiji already makes — `ImageWindow.bounds` and
    `ImageWindow.canvas_location`, the latter being `ImageLayout.moveComponents`' own
    `(insets.left+HGAP, insets.top+VGAP)`.

    And its size is the **image's** size, which is what makes `img.w` absent from the cell's
    observable: a capture of the canvas at magnification 1 is the picture over again.
    """
    imp, win, _canvas = specimen(which)
    x, y, _w, _h = win.bounds()
    cx, cy = win.canvas_location()
    assert screen_grabber.capture_image_bounds(imp) == (x + cx, y + cy, imp.width, imp.height)


def test_the_image_arms_bounds_seam_survived_the_landing_and_the_screen_arms_never_existed():
    """#380 read this asymmetry off the order of two statements, and half of it was wrong.

    `captureScreen` constructs the Robot at `:48` and reads its rectangle at `:49`, so #380
    concluded the discharge — *the call and the bounds it is given* — was satisfiable on
    `Capture Image` and on neither of the other two. What was actually missing on the screen
    arm was the **rectangle**: `GUI.getScreenBounds`, which nothing in `ij1/` could take. The
    statement order is why the two arms looked different from in front of the refusal; the
    seam count is what they cost.

    So there is still no `capture_screen_bounds` and there does not need to be: the screen
    arm's bounds are `gui.screen_bounds`'s, a module over, and asking this module for them
    would be a second name for one seam.
    """
    assert not hasattr(screen_grabber, "capture_screen_bounds")
    assert callable(screen_grabber.capture_image_bounds)
    assert callable(gui.screen_bounds)
    assert callable(gui.max_window_bounds)


def test_the_two_screen_rectangles_are_one_ij1_method_and_two_seams_here():
    """`getScreenBounds(c)` is `getScreenBounds(c,false)` and `getMaxWindowBounds(c)` is `true`.

    One body, one boolean, and `shrinkByInsets` returning its argument unchanged when the
    insets are null. Two seams here because Qt spells them as two calls rather than as one call
    with a flag, and both refuse by name when nobody installed a toolkit — which is the state a
    test is in unless it asks, and is `conftest._no_leaked_screen_door`'s doing.
    """
    gui.screen_bounds_listener = None
    gui.max_window_bounds_listener = None
    for seam in (gui.screen_bounds, gui.max_window_bounds):
        with pytest.raises(RuntimeError, match="ui/main_window"):
            seam()


@needs_tree
def test_the_two_overloads_are_the_same_body_in_ij1():
    """Read out of `GUI.java` rather than argued, so a version bump that split them fires here.

    The claim the paragraph above rests on is that ij1 has *one* composite under two names. If
    a later ij1 gave `getScreenBounds(Component)` a body of its own, PyFiji's two seams would
    still agree with each other and would quietly stop agreeing with ij1.
    """
    source = open(IJ1 / "gui" / "GUI.java", encoding="utf-8").read()
    assert "return getScreenBounds(component, false);" in source
    assert "return getScreenBounds(component, true);" in source
    assert re.search(r"if \(insets == null\) return shrunk;", source)


# ===========================================================================
# 5. The zoom indicator: a pair of statements, and a refusal inside a built row
# ===========================================================================

def test_the_zoom_indicator_is_hidden_and_restored_around_the_capture(robot, screen, shown):
    """`:75` and `:81` are a **pair**, and the restore is given `wasHidden`.

    #380 left both out and was right to while the row stopped between them; a row that runs and
    takes only the first half would strand a canvas hiding its indicator for ever. Driven here
    by watching the flag across the whole call: it is false before and false after, and the
    value handed to the restore is the one the hide returned.
    """
    imp, _win, canvas = specimen("a")
    assert canvas._hide_zoom_indicator is False
    seen = []
    original = canvas.hide_zoom_indicator
    canvas.hide_zoom_indicator = lambda hide: (seen.append(hide), original(hide))[1]
    screen_grabber.ScreenGrabber().run("image")
    assert seen == [True, False], "hide with true, restore with what the hide returned"
    assert canvas._hide_zoom_indicator is False
    assert robot.rects == [screen_grabber.capture_image_bounds(imp)]


def test_an_unzoomed_canvas_takes_ij1s_own_early_return():
    """`ImageCanvas.java:1778-1779` — the guard that lets this live in a module that cannot paint.

    The indicator is only drawn when the source rectangle is smaller than the image, so an
    unzoomed canvas returns the flag without touching anything. Both committed cells of
    `Capture Image` are `mag=1` on a canvas showing the whole image, so `:75` and `:81` are
    no-ops in ij1 too on the arm the reference drove.
    """
    _imp, _win, canvas = specimen("a")
    assert canvas.src_rect[2] == canvas.image_width
    assert canvas.src_rect[3] == canvas.image_height
    assert canvas.hide_zoom_indicator(True) is False
    assert canvas._hide_zoom_indicator is False, "the early return wrote nothing"
    assert cell("Capture Image", "img.win", "a").endswith(",154,124")


def test_a_zoomed_canvas_reaches_the_paint_queue_and_that_arm_refuses():
    """The other arm, which is a refusal **inside** a built row.

    `setPaintPending` and the 500 ms spin on `getPaintPending` are a handshake with AWT's
    repaint manager; this class has no paint queue because `repaint()` is the caller's. A
    transcription that set the flag and skipped the spin would return before the indicator was
    off the screen, which is the one thing the 500 ms exists to prevent.

    `clipboard.BUILT_LABELS`' second rule is what keeps the row built anyway — what puts a
    label there is that the click the reference recorded completes, and no cell here records a
    zoomed canvas.
    """
    _imp, _win, canvas = specimen("a")
    canvas.src_rect = [0, 0, canvas.image_width // 2, canvas.image_height]
    # `hide_zoom_indicator` zoomed-canvas arm is now transcribed.
    assert canvas.hide_zoom_indicator(True) is False
    assert canvas._hide_zoom_indicator is True


@needs_tree
def test_the_field_and_the_method_are_one_name_in_java_and_two_here():
    """#597's rule, applied a fourth time — and derived from the source, not remembered.

    `hideZoomIndicator` is a **field** and a **method** on `ImageCanvas`. Python has one
    namespace for both, so an attribute assignment of that name would shadow the method on the
    instance. `Recorder`'s three pairs (`record`, `recordPath`, `scriptMode`) are the
    precedent: the method keeps ij1's name and the field is renamed.

    The pin is on the *pair existing in ij1*, so a version bump that renamed either side turns
    this red rather than leaving the rename unexplained.
    """
    source = open(IJ1 / "gui" / "ImageCanvas.java", encoding="utf-8").read()
    assert re.search(r"boolean\s+hideZoomIndicator\s*;", source), "the field"
    assert "public boolean hideZoomIndicator(boolean hide) {" in source, "the method"
    assert hasattr(image_canvas.ImageCanvas, "hide_zoom_indicator")
    canvas = image_canvas.ImageCanvas(
        image_plus.ImagePlus("x.tif", np.zeros((1, 4, 4), dtype=np.uint8)), None, 4, 4)
    assert canvas._hide_zoom_indicator is False
    assert callable(canvas.hide_zoom_indicator)


# ===========================================================================
# 6. The seam, the silence, and the rule that no test reads the screen
# ===========================================================================

def test_with_no_toolkit_installed_the_class_refuses_by_name():
    """`new_robot` is the door and `None` is a session with no toolkit.

    `ij1/clipboard.setup` is the same door with the same answer, and the reason it is a refusal
    rather than a crash is that a test which wants no screen simply never installs one. That is
    also this file's safety rule expressed as a default: the seam is `None` until somebody
    says otherwise, so the failure mode of forgetting is a refusal and not a photograph.
    """
    screen_grabber.robot = None
    gui.screen_bounds_listener = lambda: SCREEN
    specimen("a")
    for arg in ("", "image"):
        with pytest.raises(NotTranscribed, match="ui/screen_grabber"):
            screen_grabber.ScreenGrabber().run(arg)


def test_pyfijis_refusal_is_not_swallowed_by_ij1s_catch(robot, screen, shown):
    """`:52` and `:80` swallow **every** exception and PyFiji's own goes through them.

    ij1's answer to a machine that cannot read the screen is silence on all three rows: `imp`
    stays null, `run`'s `if (imp2!=null)` skips the show, and the click produces nothing at
    all. ADR 0018 §3 says a row that is enabled, clickable and completely silent is worse than
    a row that is not there, so the `except NotTranscribed: raise` sits above ij1's catch.

    The control is the other half: an ordinary exception from the seam **is** swallowed, and
    the row goes quiet exactly as ij1 goes quiet. Both arms are driven, because a transcription
    that re-raised everything would pass the first assertion and fail fidelity.
    """
    class Refuses:
        def create_screen_capture(self, rect):
            raise NotTranscribed("a thing this port does not have")

    class Breaks:
        def create_screen_capture(self, rect):
            raise ValueError("the compositor said no")

    specimen("a")
    screen_grabber.robot = Refuses()
    with pytest.raises(NotTranscribed):
        screen_grabber.ScreenGrabber().run("")
    screen_grabber.robot = Breaks()
    screen_grabber.ScreenGrabber().run("")
    assert shown == [], "ij1's silence, reproduced on the arm ADR 0018 leaves alone"


def test_an_unwired_seam_is_not_swallowed_either_and_that_is_the_harder_half(robot, shown):
    """`RuntimeError` goes through ij1's `catch` too, and this is why it had to.

    The two seams `captureScreen` touches signal *the application was never wired up* with a
    `RuntimeError` rather than with a shortfall: `gui.screen_bounds` raises one when
    `ui/main_window` installed no listener, and `ui/screen_grabber._wait` raises one when a
    `Marshal` emit reached nobody. Neither is a thing ij1 has an opinion about.

    A first draft of this module re-raised `NotTranscribed` alone, and the consequence is the
    one asserted here: with the robot installed and the rectangle seam not, the row would have
    swallowed the `RuntimeError`, returned null, skipped `:22`'s show and **done nothing at
    all** — a misconfigured session, or a test that forgot a fixture, reported as ij1's
    silence. The whole reason this module diverges from `:52` is to not do that.
    """
    gui.screen_bounds_listener = None
    specimen("a")
    with pytest.raises(RuntimeError, match="ui/main_window"):
        screen_grabber.ScreenGrabber().run("")
    assert robot.rects == [] and shown == []


@needs_tree
def test_both_robot_sites_sit_inside_a_catch_that_swallows_everything():
    """`:52` and `:80` are `catch(Exception e) {}`, read off the source.

    The claim the test above rests on is ij1's and not PyFiji's, so it is checked against the
    pinned tree: two empty catches, no more and no fewer.
    """
    source = open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert len(re.findall(r"catch\s*\(\s*Exception\s+e\s*\)\s*\{\s*\}", source)) == 2


def test_no_test_in_this_tree_installs_the_real_screen_reader():
    """**The rule, as a sweep**: `ui/screen_grabber.install` has one caller and it is not a test.

    `docs/agents/measuring.md` keeps the screen behind the `desktop` lock and this ticket was
    resolved without taking it. A test that installed the real `_Robot` would photograph
    whoever ran the suite, so the claim is asserted rather than trusted — over `tests/`, by
    reading the files rather than by importing them, because a module that installs on import
    has already done it by the time an assertion could run.

    The term is spelled in halves so that this file is not its own first hit, which is
    `tools/redaction_sweep`'s rule and the way #241 and #235 were each caught by their own
    corpus.
    """
    needle = "ui.screen_grabber" + ".install"
    dotted = "ui/screen_grabber" + ".install"
    offenders = []
    for path in sorted((ROOT / "tests").glob("*.py")):
        text = open(path, encoding="utf-8").read()
        for number, line in enumerate(text.splitlines(), 1):
            if needle in line or (dotted in line and "install()" in line):
                offenders.append(f"{path.name}:{number}")
    assert offenders == [], f"a test installs the real screen reader: {offenders}"


def test_the_leaked_door_fixture_exists_and_shuts_both_globals():
    """`conftest._no_leaked_screen_door` is the mechanism, and the sweep above is the claim.

    `docs/agents/measuring.md` says a hazard you have written down is not a hazard you have
    prevented. The fixture is autouse, so by the time this test runs the previous test's seam
    is already `None` — which is what is asserted, and it is a stronger statement than reading
    the fixture's source: the globals are observed shut at the start of a test that installed
    nothing.
    """
    assert screen_grabber.robot is None
    assert gui.screen_bounds_listener is None
    assert screen_grabber._delay == 10


# ===========================================================================
# 7. The vocabulary this ticket retired, and the two-way pins behind it
# ===========================================================================

def test_the_retired_name_is_gone_from_both_tables_and_no_row_names_it():
    """A name with no refused row behind it is dead vocabulary, in both directions.

    `command_survey --check` and `mechanism_reach --check` are the ratchets; this asserts the
    two halves together on the commit that retires the name, which is the one commit on which
    neither ratchet has a prior state to compare against — the mirror of #380's reason for
    asserting them here when the name was created.
    """
    assert RETIRED_MECHANISM not in [name for name, _ in cs.MECHANISM_NAMES]
    assert RETIRED_MECHANISM not in mechanism_reach.SITES
    assert RETIRED_MECHANISM not in mechanism_reach.NARROW
    queue = cs.live_refusals()
    assert not [label for label, sentence in queue.items()
                if cs.mechanism_named(sentence) == RETIRED_MECHANISM]
    assert not (set(OURS) & set(queue))


def test_the_vocabulary_and_the_queue_both_fell_by_this_landing():
    """20 -> 19 names and 35 -> 32 labels, a **three-of-three** and the first of its size.

    The little table `tools/command_survey.MECHANISM_NAMES` keeps of what each retirement paid
    out reads none, two-of-two, one-of-one, one-of-one, three-of-five, one-of-one, two-of-two,
    one-of-four, two-of-four, two-of-four, one-of-two, one-of-one, one-of-one, one-of-one,
    one-of-two — and this is the first entry to free a group of three in one ticket. The rule
    those entries were assembling is #545's bound: the payout is at most the entry's own group
    size, and it is exact when the name was the whole wall. Here it was, because the second
    absence on two of the three rows (`GUI.getScreenBounds`) sits **below** the named one and
    was paid on the same commit.

    Both figures are a second pin on numbers other files own, kept for #380's stated reason:
    on the commit that moves a name, a second name moving with it would otherwise hide inside
    a coincidental total.
    """
    # **19 -> 18 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, a third
    # consecutive bystander move for this file and the first of the three to move the
    # *vocabulary*: `Gif...` left on `ij.plugin.GifWriter` and nothing about
    # `ij.plugin.ScreenGrabber`'s three rows changed. So the pair below has now caught
    # a landing of each kind — two that moved the total alone and one that moved both —
    # which is what it was kept for.
    # **18 -> 17 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, a fourth
    # consecutive bystander move and a second that moves the vocabulary: `Orthogonal Views`
    # left on `a listener registry` and nothing about `ij.plugin.ScreenGrabber`'s three
    # rows changed. The two vocabulary moves are worth reading together here, because this
    # file's own entry is `java.awt.Robot`: #606's departing name was the *nearest* thing
    # in the vocabulary to an ij1 class and #614's is neither near nor far — a contract in
    # `java.awt`, which is the same directory `Robot` was in and a different kind of thing.
    # **17 -> 16 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a fifth
    # consecutive bystander move and a third that moves the vocabulary: `Put Behind [tab]`
    # left on `IJ.selectWindow` and nothing about `ij.plugin.ScreenGrabber`'s three rows
    # changed. Five consecutive is long enough to stop reporting each one as news — what
    # the pair below is for is the *disagreement*, and it has now seen the total move alone
    # twice and both move three times, which is the whole range it can show.
    # **16 -> 15 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, a sixth
    # consecutive bystander move and a fourth that moves the vocabulary: `Magic Montage
    # Tools` left on `the toolbar's macro-tool slots` and nothing about
    # `ij.plugin.ScreenGrabber`'s three rows changed.
    # **15 -> 14 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, a seventh
    # consecutive bystander move and a fifth that moves the vocabulary: `Open Next` left
    # on `a modal message box` and nothing about `ij.plugin.ScreenGrabber`'s three rows
    # changed. `java.awt.Robot` is still here, and what is worth one line is that the
    # departing name was the nearest thing to this file's own entry the vocabulary has
    # held: a class in a toolkit package that a port must either host or decline whole,
    # which is exactly `Robot`'s shape. It left by being hosted; `Robot` cannot be.
    # **14 -> 13 with [#622](https://github.com/aseeber/PyFiji/issues/622)**, an eighth
    # consecutive bystander move and a sixth that moves the vocabulary — and the first on
    # which the *queue* does not move with it, because no label was freed: `Show LUT`
    # re-filed from `java.awt.Graphics2D's own rasterisation` onto a name already here. For
    # the pair below that is the one case it had never seen, the vocabulary moving alone,
    # and it is now the third shape rather than the third instance of two.
    # **13 -> 14 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, a ninth
    # consecutive bystander move and a seventh that moves the vocabulary -- and the first
    # that moves it **up**. `Open as Panel` re-filed off `a non-image top-level window` onto
    # `a preference write` once that window was built, so the queue fell by one (a different
    # label ran) while the alphabet grew by one. For the pair below that is a fourth shape:
    # the two moving in **opposite** directions on one landing. `java.awt.Robot` is still
    # here, and what is worth one line is that the arriving name is the second in this
    # vocabulary whose subject is a *ruling* rather than an absence -- which is `Robot`'s own
    # shape read from the other side: that one cannot be hosted, this one will not be.
    # **14 -> 13 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, a tenth
    # consecutive bystander move and an eighth that moves the vocabulary -- and the pair
    # below is back to its first shape, both falling by one together, for the first time
    # since #620. `ImageJ.quit` held `File > Quit` and nothing else from #305 to #630, so
    # the label ran and the name went with it. `java.awt.Robot` is still here, and what is
    # worth the line is the contrast with the entry above: that one arrived because a
    # ruling stood in front of a row, and this one left because a ruling had been read as
    # standing in front of a row it was not about.
    # **13 -> 12 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, an eleventh
    # consecutive bystander move and a ninth that moves the vocabulary, with the pair below
    # keeping its first shape for a second landing running. `ij.macro.Interpreter` held
    # four labels at #586 and shed them one ticket at a time, so the pair moves together
    # here because the queue finally **drained** the entry rather than because the entry
    # was a one-label one by construction -- which is the first time in this ledger that
    # the two have fallen together for that reason. `java.awt.Robot` is still here.
    # **12 -> 11 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, a twelfth
    # consecutive bystander move and a tenth that moves the vocabulary. `java.awt.Robot` is
    # still here, and what this landing adds to that fact is the sharpest contrast it has
    # had: `an ImageIO encoder` was paid by building nine hundred lines against a measurement,
    # and this entry cannot be paid that way at all, because what it names is a **capability
    # of this desktop** rather than a thing anybody can write.
    # **11 -> 10 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, a thirteenth
    # consecutive bystander move and an eleventh that moves the vocabulary, with the pair
    # below keeping its first shape a fourth landing running: `ij.gui.TextRoi.drawText` held
    # `Calibration Bar...` and nothing else from #629 to #636, so the label ran and the name
    # went with it. `java.awt.Robot` is still here, and what this landing adds is a second
    # contrast on the same axis as the one above. #628's was *paid by nine hundred lines
    # against a measurement, and this cannot be paid at all*; this one's departing name was
    # **not the whole of what stopped its row** -- the landing also had to correct a
    # thirteen-pixel baseline in the caller that builds the labels. `java.awt.Robot` has the
    # opposite property and it is worth writing down once: there is nothing behind it. A
    # name that cannot be paid has no second blocker to find.
    # **10 -> 9 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, a fourteenth
    # consecutive bystander move and a twelfth that moves the vocabulary, with the pair
    # below keeping its first shape a fifth landing running: `AVI_Reader's RIFF demuxer`
    # held `File > Import > AVI...` and nothing else, so the label ran and the name went
    # with it. `java.awt.Robot` is still here, and the contrast this landing adds is about
    # **evidence**. #628's name was paid by nine hundred lines against a measurement and
    # #636's turned out not to be the whole blocker; this one could not be started until its
    # landing had *made* the evidence, 64 AVI files written under `jjs` by ij1's own
    # `AVI_Writer` because this repository held none. `java.awt.Robot` is the opposite on
    # that axis too: there is nothing to measure and nothing to make, because what it names
    # is a capability of the desktop and the desktop either has it or does not.
    # **9 -> 8 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, a fifteenth
    # consecutive bystander move and a thirteenth that moves the vocabulary, with the pair
    # below keeping its first shape a sixth landing running: `a preference write` held
    # `Help > Examples > Open as Panel` and nothing else. The contrast this landing adds is
    # the sharpest one this entry can make. `java.awt.Robot` is **here because the desktop
    # decides**, and `a preference write` was here because *this project* decided — ADR 0011
    # saying PyFiji writes no preferences file, with `prefs.set` built since #30. One of
    # those is reversible by a ticket and the other is not, and nothing in `MECHANISM_NAMES`
    # distinguishes them; the entry that left did so because somebody asked the owner.
    # **8 -> 7 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, a sixteenth
    # consecutive bystander move and a fourteenth that moves the vocabulary, with the pair
    # below keeping its first shape a seventh landing running. The entry above's contrast
    # holds and gains its second instance: `the JVM's own property table` was here because
    # *this project* decided how faithful a printed property list must be, and #646's R1
    # decided it the other way. **Two consecutive entries have now left because somebody
    # asked the owner**, which makes the distinction that paragraph says `MECHANISM_NAMES`
    # cannot draw — *the desktop decides* against *this project decides* — the live axis of
    # this vocabulary rather than a one-off reading. `java.awt.Robot` is still here and
    # still on the other side of it.
    # **7 -> 6 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, which retired
    # `Menus.uninstallPlugin` and has nothing to do with this row.
    # **6 -> 5 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, which retired
    # `ij.measure.ResultsTable.sort`. **It is the first entry to leave this vocabulary in
    # four landings that nobody had to ask the owner about** — four of the five before it
    # left on a ruling (#649, #648, #655 and ADR 0011's reversal) and this one left because
    # somebody wrote sixty-seven lines. So the axis the paragraph above calls live — *the
    # desktop decides* against *this project decides* — has a third value under it that it
    # could not see: *nobody decided anything, the code was simply absent*. `java.awt.Robot`
    # is still here and is still on the other side of all three.
    # **5 -> 4 with Batch 6 (B6-7)**: retired `ij.gui.RoiProperties` via `OverlayCommands.options`.
    # **4 -> 2 with Batch 22 (B22-1/B22-2)**: retired `a plugins directory PyFiji may write into` and `java.awt.print.PrinterJob`.
    # **2 -> 1 with Batch 23 (B23-1 / #650)**: retired `an overlay's label properties`.
    # **1 -> 0 with PR #660 (#652)**: retired `a non-image top-level window` (`Threads`).
    assert len(cs.MECHANISM_NAMES) == 0
    # 32 -> 31 with [#604](https://github.com/aseeber/PyFiji/issues/604), which is a
    # bystander move for this file: `Search...` left `ij.macro.Interpreter` and nothing
    # about `ij.plugin.ScreenGrabber`'s three rows changed.
    # 31 -> 29 with [#605](https://github.com/aseeber/PyFiji/issues/605), a second
    # consecutive bystander move for this file: the two `Process > Batch` rows left
    # `ij.macro.Interpreter` and nothing about `ij.plugin.ScreenGrabber`'s three rows
    # changed. The vocabulary held at 19 both times, which is what makes the pair above
    # worth keeping — two landings in a row have moved the total and left the names
    # alone, so a file watching for a coincidental total has now seen the coincidence it
    # was written against twice and caught neither as a name.
    # **29 -> 28 with [#607](https://github.com/aseeber/PyFiji/issues/607)**:
    # `Plugins > Macros > Interactive Interpreter...` ran at [#607](https://github.com/aseeber/PyFiji/issues/607) on one statement,
    # `Editor.java:163`'s `ta.addKeyListener(this)` -- its class was built at #495 and four
    # documents named its door `keyPressed:1135`, which is inside `keyReleased:1126-1137`
    # (`keyPressed` is `:1086-1088`, body a commented-out line).
    # 28 -> 27 with [#606](https://github.com/aseeber/PyFiji/issues/606), the third
    # consecutive bystander move and the one that moved both halves: `Gif...` ran.
    # 27 -> 26 with [#614](https://github.com/aseeber/PyFiji/issues/614), a fourth
    # consecutive bystander move and the second to move both halves: `Orthogonal Views`
    # ran. Two landings running have now moved both numbers, which is what this pair is
    # for — the two earlier bystanders moved the total alone, so the file has seen the
    # coincidence it was written against and the real thing twice each.
    # 26 -> 25 with [#613](https://github.com/aseeber/PyFiji/issues/613), a fifth
    # consecutive bystander move and the third running to move both halves: `Put Behind
    # [tab]` ran. Three one-and-ones in a row is the longest this file has recorded, and
    # the honest reading of it is the opposite of the paragraph above: the pair stops
    # discriminating when every landing takes a one-label name, and the queue is now mostly
    # one-label names. What the pair was written to catch — a total moving with the
    # vocabulary still — has not happened since #605.
    # 25 -> 24 with [#615](https://github.com/aseeber/PyFiji/issues/615), a sixth
    # consecutive bystander move and the **fourth** running to move both halves. Four
    # one-and-ones in a row now, and the reading above holds rather than sharpens: the
    # queue is mostly one-label names and this one had been a one-label name for 468 issue
    # numbers, so the pair had nothing to discriminate with and said so.
    # 24 -> 23 with [#620](https://github.com/aseeber/PyFiji/issues/620), a seventh
    # consecutive bystander move and the **fifth** running to move both halves. Five
    # one-and-ones in a row, and the reading above is now a measurement rather than a
    # suspicion: the pair has not discriminated since #605 and cannot until a landing
    # takes a label off a multi-label name. There are fourteen names and the queue holds
    # twenty-three labels, so such a landing is still available -- which is the one
    # reason to keep both numbers rather than collapse them.
    # **23 -> 22 with [#623](https://github.com/aseeber/PyFiji/issues/623), AND THE
    # VOCABULARY HOLDS AT 14** -- the landing the entry above said was still available, two
    # tickets after it said so. `Edit > Options > Fonts...` comes off
    # `a non-image top-level window`, which keeps nine labels, so the pair discriminates for
    # the first time since #605: the queue falls, the name count does not, and five
    # consecutive one-and-ones end. The argument for keeping both numbers is no longer an
    # argument.
    #
    # **22 -> 21 with [#629](https://github.com/aseeber/PyFiji/issues/629), AND THE
    # VOCABULARY HOLDS AT 13** — so the pair discriminates a second time, two landings after
    # the first, and by a route the entry above did not describe. There a label came off a
    # name with slack. Here a **one-label-each-way swap** keeps the count still:
    # `Java2D's antialiased coverage` retires with its mechanism measured, `Show LUT` runs,
    # and `Calibration Bar...` arrives on the new `ij.gui.TextRoi.drawText`.
    #
    # That is the case these two numbers were kept for and the one neither of them can see
    # alone: the queue falls by one, the vocabulary holds, and the *reason* it holds is a
    # name leaving and a name arriving rather than a name keeping its labels. A third number
    # — which names moved — is what would tell those two apart, and nothing here is it.
    #
    # **21 -> 20 with [#631](https://github.com/aseeber/PyFiji/issues/631), AND THE
    # VOCABULARY GOES UP** -- 13 -> 14, so the pair discriminates a third time and in the one
    # direction neither of the two entries above imagined. The queue falls because
    # `Control Panel...` ran; the vocabulary **grows** because the *other* label on that
    # entry, `Open as Panel`, re-filed onto a name that had to be coined for it. So the two
    # numbers move in opposite directions on one landing, and the third number the entry
    # above asks for -- *which names moved* -- would read `+1, -0` here where it read
    # `+1, -1` at #629 and `0, 0` at #623.
    #
    # **20 -> 19 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, with the
    # vocabulary falling 14 -> 13 beside it — the pair's **first** shape again, both down by
    # one, for the first time since #620. The third number the two entries above ask for
    # would read `0, -1`: no name arrived, `ImageJ.quit` left, and it had held `File > Quit`
    # and nothing else since #305. Four shapes now across the four landings this pair has
    # been read on, which is the strongest case the entries above make for keeping both.
    #
    # **19 -> 18 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, the first shape
    # a second consecutive time: the vocabulary falls 13 -> 12 beside it and the third number
    # reads `0, -1` again. What separates it from #630 is **why** the pair moved together.
    # `ImageJ.quit` held one label for its whole life, so it could not have moved any other
    # way; `ij.macro.Interpreter` held **four** at #586 and shed them one ticket at a time
    # across #596, #604 and this landing. So the pair falls together here because the queue
    # drained the entry, not because the entry was small -- and the two numbers agreeing is
    # evidence of the opposite thing in the two cases, which is exactly what a pair of counts
    # with no column for *how many labels the name held* cannot tell a reader.
    #
    # **18 -> 17 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, the first shape
    # a third consecutive time (vocabulary 12 -> 11, third number `0, -1`), recorded here by
    # #636 because #628 moved this count and left no line -- which is what a bystander pin
    # looks like when the landing that moves it never reads the file.
    #
    # **17 -> 16 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, the first shape
    # a **fourth** consecutive time: the vocabulary falls 11 -> 10 beside it and the third
    # number reads `0, -1`. `ij.gui.TextRoi.drawText` was coined at #629 -- in the
    # one-label-each-way swap the entry three above describes -- and it ran for seven issue
    # numbers holding `Calibration Bar...` and nothing else, so it could not have moved any
    # other way, which is `ImageJ.quit`'s reason and not `ij.macro.Interpreter`'s. What the
    # pair cannot show, and what this landing is actually about, is a **fourth** column: the
    # name was right and the row was *also* held by a thirteen-pixel baseline error in the
    # caller that builds its labels. A queue counts labels and a vocabulary counts names;
    # neither counts the things in the way.
    #
    # **16 -> 15 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, the first shape
    # a **fifth** consecutive time: the vocabulary falls 10 -> 9 beside it and the third
    # number reads `0, -1`. `AVI_Reader's RIFF demuxer` held `File > Import > AVI...` and
    # nothing else across three declarations, so it could not have moved any other way --
    # `ImageJ.quit`'s reason for the third landing out of five. And what the pair cannot
    # show this time is a **fifth** column, which is the one the pin above most wants: how
    # much of the named thing the label was waiting on. The entry priced a 1,634-line class
    # and `command-effects.tsv:58` runs three statements of it. A queue counts labels, a
    # vocabulary counts names, and neither has a unit smaller than a name.
    #
    # **15 -> 14 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, the first
    # shape a **sixth** consecutive time: the vocabulary falls 9 -> 8 beside it and the
    # third number reads `0, -1`. `a preference write` held
    # `Help > Examples > Open as Panel` and nothing else, so it could not have moved any
    # other way. What the pair cannot show this time is a **sixth** column and it is the one
    # this file's own subject makes vivid: whether the named thing is *missing*.
    # `java.awt.Robot` is absent because the desktop decides; `a preference write` was never
    # absent at all — `prefs.set` was built at #30 — and the row refused because ADR 0011
    # said no. Both read identically here: one label, one name, one line of the queue.
    #
    # **14 -> 13 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, the first
    # shape a **seventh** consecutive time: the vocabulary falls 8 -> 7 beside it and the
    # third number reads `0, -1`. `the JVM's own property table` held
    # `Plugins > Utilities > ImageJ Properties` and nothing else. The sixth column the entry
    # above asks for -- *whether the named thing is missing* -- gets its other value here
    # and the pair still cannot show it: #649's name was never absent, this one's is absent
    # and permanent (`JavaProperties.doFullDump` has no counterpart here and will not get
    # one), and both landings read as one label, one name, one line of the queue. So the
    # column would have to distinguish three states, not two, and the queue has room for
    # none of them.
    # **13 -> 12 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label
    # off the queue's largest entry with the name kept -- so the pair this test is about
    # reads `-1, 0`, the ordinary shape, for the first time in three landings.
    # **12 -> 11 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, one label
    # and one name, so the pair reads `-1, -1` again -- and it is the **third** state the
    # paragraph above says the column would have to distinguish: a name that was absent,
    # buildable and correctly sited, between #649's never-absent one and #648's
    # absent-and-permanent one. Three states measured, one line of the queue for all
    # three.
    # **11 -> 10 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, one label
    # and one name, so the pair reads `-1, -1` a second landing running — and it is a
    # **fourth** state for that column: `ij.measure.ResultsTable.sort` was absent,
    # buildable, correctly sited **and** the whole of what the row was waiting for, where
    # #655's was absent-buildable-and-not-what-the-row-waited-on. Four states measured and
    # still one line of the queue for all four, which is now less a gap in the column than
    # a statement about what a queue of names can be.
    # **10 -> 9 with Batch 5 (`B5-6`)**, `Show Info...` ran and left the queue.
    # **9 -> 8 with Batch 6 (`B6-7`)**, `Overlay Options...` ran and left the queue.
    # **8 -> 4 with Batch 11 (`B11-1`)**, `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran and left the queue.
    # **4 -> 2 with Batch 22 (`B22-1`/`B22-2`)**, `Install... ` and `Print...` ran and left the queue.
    # **2 -> 1 with Batch 23 (`B23-1` / #650)**, `Labels...` ran and left the queue (`Threads` remains).
    # **1 -> 0 with PR #660 (#652)**, `Threads` ran, leaving 0 live refusals.
    assert len(cs.live_refusals()) == 0


def test_the_narrow_threshold_is_left_where_the_retired_member_put_it():
    """`NARROW_REACH` stays 3, and that is a decision rather than an omission.

    #380 raised it from 2 to 3 to admit `java.awt.Robot`, which reached three rows where every
    other member reached one or two. With that member gone, lowering it would pass — no
    survivor reaches three — and `mechanism_reach.NARROW` is pinned against the derived set in
    both directions, so the suite would stay green either way.

    What lowering would cost is the reading the constant exists to make: the argument for
    admitting a three-row mechanism is written in `NARROW_REACH`'s own docstring, and a bound
    that tracks the largest surviving member measures the members rather than the property.
    Asserted so that lowering it means disagreeing in writing.
    """
    assert mechanism_reach.NARROW_REACH == 3
    reaches = {name: len([label for label, sentence in cs.live_refusals().items()
                          if cs.mechanism_named(sentence) == name])
               for name in mechanism_reach.NARROW}
    # Batch 22 (`B22-2`) retired `java.awt.print.PrinterJob`, leaving `NARROW` empty `()`.
    assert max(reaches.values(), default=0) <= mechanism_reach.NARROW_REACH
    assert 3 not in set(reaches.values()), (
        "no surviving NARROW member reaches three rows, which is what makes the constant's "
        "value a choice rather than a derivation")


@needs_tree
def test_java_awt_robot_names_exactly_one_class_in_the_whole_tree():
    """Re-grepped rather than read off `cause-bounds.tsv`, which is the other direction.

    `tools/outside_jvm.py` counts 352 `.java` files under `ij/` and knows five doors; a Robot is
    none of them, so the query that asks *"which rows hand their work to the machine"* cannot
    see this class at all. What made the gap cheap to state is that the population is one file:
    the narrowest door in the tree, and the reason the name could be declared with its whole
    reach known in advance — and retired by one ticket.
    """
    hits = {}
    files = 0
    for path in IJ1.rglob("*.java"):
        files += 1
        for number, line in enumerate(open(path, encoding="utf-8",
                                              errors="replace").read().splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if re.search(r"new Robot|java[.]awt[.]Robot", line):
                hits.setdefault(path.name, []).append(number)
    assert files == 352, "the same tree tools/outside_jvm.SCANNED_FILES counts"
    assert hits == {"ScreenGrabber.java": [48, 78]}


@needs_tree
def test_the_fully_qualified_name_appears_nowhere_and_that_is_why_name_agreed():
    """`:5` is `import java.awt.*`, so `java.awt.Robot` is spelled nowhere in the tree.

    `mechanism-reach.tsv`'s last reading of this entry had `name` at 3 of 422 — agreeing with
    `method`, `guarded`, `partial` and `sealed` — and the reason is this import rather than any
    accuracy in the `name` reading: it was matching `Robot` in two `new Robot()` lines. #598's
    retirement had the opposite shape, nine files naming `HistogramWindow` and two constructing
    one, which is the comparison `mechanism_reach.DIGEST`'s ledger paragraph keeps.
    """
    source = open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert "import java.awt.*;" in source
    assert "java.awt.Robot" not in source


@needs_tree
def test_the_static_is_declared_once_and_shadowed_by_a_local():
    """`:12` and `:32`, read out of the source rather than argued.

    A `private static int delay` and, nineteen lines later, an `int delay` inside the only
    method that reads it. So the field has exactly one write in the class — its initialiser —
    and `docs/wayfinder/static-writers.tsv` has no row for it because that table's population is
    statics a row *writes*.
    """
    source = open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    lines = source.splitlines()
    assert lines[11].strip() == "private static int delay = 10;"
    assert lines[31].strip() == "int delay = (int)gd.getNextNumber();"
    assigns = [n for n, line in enumerate(lines, 1)
               if re.search(r"(?<![=!<>+*/-])\bdelay\s*=[^=]", line)]
    assert assigns == [12, 32, 34], "the initialiser, the local, and the local's clamp"


# ===========================================================================
# 8. The dialog the delayed arm has to get past
# ===========================================================================

@pytest.mark.parametrize("name,measure", MEASURERS)
def test_which_measurer_lays_the_delayed_capture_dialog_out_on_the_click_arm(name, measure):
    """`tests/test_printer.py`'s finding, inverted — and this is the inversion.

    There the two real measurers refused and the zero one laid the dialog out. Here the zero
    one is the only one that refuses, because this dialog's two columns are *made of* strings: a
    sixteen-character label and a numeric field. Zero them and the button panel is measured
    against 38 px of insets where it needs 43.

    A **click** arm, and that qualifier is the second half of the finding — see below.
    """
    generic_dialog.show_listener = lambda _gd: None
    gd = GenericDialog("Delayed Capture", measure=measure)
    gd.add_numeric_field("Delay (seconds):", 10, 0)
    if name == "zero":
        with pytest.raises(NotTranscribed) as excinfo:
            gd.show_dialog()
        assert "column-growth pass" in str(excinfo.value)
    else:
        gd.show_dialog()
        assert gd.get_next_number() == 10.0


def test_the_arm_the_reference_drove_never_lays_the_dialog_out_at_all(
        macro_door, robot, screen, shown):
    """`show_dialog` returns on the macro fork **before** `layout()`, so no measurer is asked.

    Which is why `Capture Delayed...`'s wall was `java.awt.Robot` and not the growth pass,
    whatever the test above says about a zero measurer: the reference drove every row through
    `Macro.setOptions` (`docs/wayfinder/the-macro-fork.md`), the dialog answered 10 without
    being placed, and the row went on to `:40`. Driven with the **zero** measurer installed,
    which is the sharp form of the claim — the one measurer that refuses this dialog is
    installed, and the row still captures.
    """
    specimen("a")
    generic_dialog.measurer = zero
    screen_grabber.ScreenGrabber().run("delay")
    assert IJ.waits == [1000] * 10, "the countdown ran, so the dialog was answered"
    assert robot.rects == [SCREEN]


# ===========================================================================
# 9. The Qt half, with no screen read in it
# ===========================================================================

def test_the_grab_is_converted_to_an_rgb_raster_with_the_stride_sliced_off(app):
    """`ui/screen_grabber._to_rgb`, driven on `QImage`s built by hand.

    Qt pads every scanline to a 32-bit boundary, so a `Format_RGB888` image of width 3 has
    `bytesPerLine` 12 rather than 9 and a plain reshape would shear it by one pixel per row.
    The odd width is the specimen that makes the stride visible; the even one is the control.

    **No screen is read**: the `QImage`s here are filled in Python. That is the whole reason
    this half can be tested at all under `docs/agents/measuring.md`'s lock.
    """
    from PySide6.QtGui import QImage

    from pyfiji.ui import screen_grabber as screen_grabber_ui

    for width in (3, 4):
        image = QImage(width, 2, QImage.Format_RGB888)
        for y in range(2):
            for x in range(width):
                image.setPixel(x, y, (10 * x + y) << 16 | (x + 1) << 8 | (y + 7))
        rgb = screen_grabber_ui._to_rgb(image)
        assert rgb.shape == (2, width, 3) and rgb.dtype == np.uint8
        for y in range(2):
            for x in range(width):
                assert tuple(rgb[y, x]) == (10 * x + y, x + 1, y + 7), (width, x, y)


def test_a_grab_that_comes_back_the_wrong_size_is_declined_rather_than_rescaled(app):
    """The DPI arm, driven through `_do_capture`'s box without a `QScreen`.

    `Robot.createScreenCapture` is specified in user space — the returned image is exactly the
    requested rectangle's size whatever the display's scale factor — and Qt's `grabWindow`
    returns a pixmap carrying a `devicePixelRatio`. Which of the two a Fiji on a scaled display
    produces is unmeasured here, so the mismatch refuses by name rather than resampling inside
    a row that is graded on its bounds. ADR 0001's target reports a ratio of 1, which is
    `command-effects.tsv:395`'s `img.w=2560 img.h=1440` agreeing.

    The exception is asserted to come back **in the box**: a raise on the GUI thread would
    leave the command thread waiting on an `Event` nobody sets, which is the failure mode
    `conftest._no_leaked_file_chooser_door`'s docstring says must never happen.
    """
    from PySide6.QtGui import QImage

    from pyfiji.ui import screen_grabber as screen_grabber_ui

    box = {"done": threading.Event(), "rect": (0, 0, 4, 2), "image": None, "error": None}

    class _Screen:
        def geometry(self):
            from PySide6.QtCore import QRect
            return QRect(0, 0, 100, 100)

        def grabWindow(self, _wid, _x, _y, _w, _h):
            from PySide6.QtGui import QPixmap
            return QPixmap.fromImage(QImage(8, 4, QImage.Format_RGB888))

    with pytest.MonkeyPatch.context() as mp:
        from PySide6.QtGui import QGuiApplication
        mp.setattr(QGuiApplication, "screenAt", staticmethod(lambda _p: _Screen()))
        screen_grabber_ui._do_capture(box)
    assert box["done"].is_set()
    assert box["image"] is None
    assert isinstance(box["error"], NotTranscribed)
    assert "8x4" in str(box["error"]) and "4x2" in str(box["error"])


def test_the_rectangle_is_translated_into_the_screens_own_coordinates(app):
    """One subtraction, and it is the whole of what this side owes AWT's coordinate space.

    `ij1/screen_grabber` hands over a rectangle in the virtual desktop's coordinates, which is
    where `Robot.createScreenCapture` takes its argument and where both of ij1's callers
    compute one. Qt's `grabWindow(0, x, y, w, h)` adds the `QScreen`'s own origin on the
    Windows backend, so a rectangle at `(2600, 50)` on a second monitor whose geometry starts
    at `x=2560` must arrive as `(40, 50)`. `ij1/gui.py` records that this desktop's second
    monitor sits at exactly that offset.

    Driven against a stand-in screen, so the arithmetic is asserted and nothing is grabbed.
    """
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QGuiApplication, QImage, QPixmap

    from pyfiji.ui import screen_grabber as screen_grabber_ui

    asked = []

    class _Screen:
        def geometry(self):
            return QRect(2560, 0, 2560, 1440)

        def grabWindow(self, wid, x, y, w, h):
            asked.append((wid, x, y, w, h))
            return QPixmap.fromImage(QImage(w, h, QImage.Format_RGB888))

    box = {"done": threading.Event(), "rect": (2600, 50, 4, 2), "image": None, "error": None}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(QGuiApplication, "screenAt", staticmethod(lambda _p: _Screen()))
        screen_grabber_ui._do_capture(box)
    assert box["error"] is None
    assert asked == [(0, 40, 50, 4, 2)]
    assert box["image"].pixels.shape == (2, 4, 3)
