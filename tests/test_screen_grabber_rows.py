"""`ij.plugin.ScreenGrabber`'s three rows — [#380](https://github.com/aseeber/PyFiji/issues/380).

    label               arg      bucket           mechanism        stops at
    Capture Screen      (none)   NeedsMechanism   java.awt.Robot   ScreenGrabber.java:48
    Capture Delayed...  delay    NeedsMechanism   java.awt.Robot   :48, ten seconds late
    Capture Image       image    NeedsMechanism   java.awt.Robot   :78

WHAT THIS FILE GRADES, AND WHAT IT CANNOT
=========================================
It grades the registry, the three arms' behaviour up to their refusal, and the terms of the
three committed cells that PyFiji's own arithmetic reaches. It **cannot** grade `img.px` on any
of the three, and that is a ruling rather than a gap: `docs/wayfinder/sampled-cells.tsv:18`
discharged these rows by asking for *"the `Robot.createScreenCapture` call and the bounds it is
given, not `img.px`"*, and `docs/wayfinder/cell-reproducibility.tsv:395-397` records two of the
three as not reproducing at all, under the class of difference `the desktop`.

**No Fiji was launched and no reference was taken.** Every figure below comes off
`docs/wayfinder/command-effects.tsv`, the pinned tree under `build/ij1src/`, and this package.

The readings that are **derived here rather than restated**, so `docs/wayfinder/screen-grabber-rows.md`
cannot rot in place:

1. `Capture Image`'s `img.title` — `window_manager.get_unique_name` over the specimen's own
   title, not the literal `s-1.tif`.
2. `Capture Image`'s `img.win` width and height — `image_window.frame_size`, on both specimens,
   including *why the two agree* when the images do not.
3. The screen rows' `img.mag` and `img.win` — `image_window.initial_mag` and `frame_size` over
   the captured 2560x1440, against the 2560x1392 work area PyFiji holds.
4. The `java.awt.Robot` population — re-grepped out of the pinned tree, not read off
   `cause-bounds.tsv`.
5. The static nobody writes — read off `ScreenGrabber.java` itself.
6. Which of the three text measurers lays the `Delayed Capture` dialog out.
"""

from __future__ import annotations

import io
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import mechanism_reach                                              # noqa: E402

from pyfiji.ij1 import (executer, fonts, generic_dialog, image_canvas,  # noqa: E402
                        image_plus, image_window, macro, prefs, screen_grabber)
from pyfiji.ij1.generic_dialog import GenericDialog                 # noqa: E402
from pyfiji.ij1.ij import IJ                                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                     # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                 # noqa: E402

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

MECHANISM = "java.awt.Robot"

ROWS = {r["label"]: r for r in cs.effects() if r["klass"] == "ij.plugin.ScreenGrabber"}


#: The monitor the reference ran on, as the two committed cells report it: `img.w`/`img.h` of
#: the screenshot. Read out of the cell rather than typed, in `test_the_capture_is_the_whole
#: _screen_and_not_the_work_area` below.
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
    `image_window.ImageWindow` instead; `Plugins ▸ Utilities`' capture rows are the second set.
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
    generic_dialog.measurer = real
    monkeypatch.setattr(IJ, "wait", lambda ms: IJ.waits.append(ms))
    IJ.waits.clear()
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.beeps = 0
    yield
    macro.set_options(None)


# ===========================================================================
# 1. The registry: three labels, one mechanism, and a fourth label that is not ours
# ===========================================================================

def test_all_three_rows_are_menu_gaps_and_none_of_them_is_a_menu_row():
    """`MENU_GAPS` and no `MENU_ROWS`, which is `printer.py`'s split and for its reason.

    A label in `MENU_ROWS` is one a click *runs*; none of these does, on any argument. The
    negative half matters more than the positive: a `MENU_ROWS` entry outside `BUILT_LABELS`
    classifies as `an unbuilt arm`, which `destination_check` counts as **undischarged**, so
    the difference between the two tables is the difference between this ticket being done and
    not.
    """
    assert set(screen_grabber.MENU_GAPS) == set(OURS)
    assert not hasattr(screen_grabber, "MENU_ROWS")
    assert not hasattr(screen_grabber, "MENU_COMMAND")
    assert not hasattr(screen_grabber, "BUILT_LABELS")


def test_every_one_of_the_three_names_exactly_one_declared_mechanism():
    """One name for three rows, and each sentence matches one pattern and no other.

    The disjointness is checked tree-wide by
    `tests/test_command_registry.py::test_the_patterns_are_disjoint_over_every_live_refusal`;
    it is checked again here because this class's `delay` arm builds a dialog that reaches
    `GridBagLayout's column-growth pass` under a measurer the reference did not use, so a
    sentence describing that dialog could match two patterns without anybody noticing.
    """
    for label in OURS:
        sentence = screen_grabber.MENU_GAPS[label]
        hits = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, sentence)]
        assert hits == [MECHANISM], f"{label} matches {hits}"
    assert len({screen_grabber.MENU_GAPS[label] for label in OURS}) == 3, (
        "one mechanism, three sentences: what each row does before it gets there differs")


def test_a_click_on_each_row_refuses_before_the_class_is_reached():
    """The click, through the registry rather than through the class — and that is the finding.

    `executer.NeedsMechanism` is what `MENU_GAPS` registers, so a click is answered *before*
    `ScreenGrabber` is constructed. The ten seconds section 2 measures are what the class does
    and not what the row costs: `ij1/printer.py`'s two rows have the same shape and this one
    has a stopwatch on it, which is why the difference is asserted here rather than assumed.
    """
    for label in OURS:
        factory, argument = executer.COMMANDS[label]
        assert factory is executer.NeedsMechanism
        assert not cs.is_built(factory, label)
        IJ.waits.clear()
        with pytest.raises(NotTranscribed) as excinfo:
            executer.run(label)
        assert MECHANISM in str(excinfo.value)
        assert argument == screen_grabber.MENU_GAPS[label]
        assert IJ.waits == [], f"{label}: the registry answered, the class did not run"


def test_the_three_rows_are_discharged_and_the_backlog_still_holds_them():
    """`NeedsMechanism` is discharged *in place*: answered, and still somebody's to build.

    `.claude/ralph/destination_check.py`'s `DISCHARGED_IN_PLACE` is the rule, and the second
    half of this assertion is what keeps it honest — a row that left the backlog would be one
    that **runs**, and none of these does.
    """
    # `prefs.reset()` first, and it is `conftest._fresh_menu_bar`'s own call rather than a
    # convenience: `command_survey.pyfiji_tree` loads the preference file before importing the
    # modules that read one, and this file's imports have already read thirteen keys from their
    # defaults by the time a test runs. A fresh JVM is what the reset models, and it is what
    # the walk needs to be standing in.
    prefs.reset()
    ours, commands = cs.pyfiji_rows()
    shown = {r["path"]: r for r in ours}
    for path in OWNED_PATHS:
        assert path in shown, f"{path} is no longer a row PyFiji shows"
        assert cs.classify_row(shown[path], commands) == "NeedsMechanism"
    backlog = {r["path"] for r in cs.backlog_rows(ours, commands)}
    assert set(OWNED_PATHS) <= backlog


def test_the_popup_row_with_the_trailing_space_is_not_this_modules():
    """`<popup> > Capture Screen ` is a **different label** and a different module's refusal.

    The macro file's own trailing space makes it a label with no command-table entry
    (`docs/wayfinder/command-inventory.md:402-406`), answered through `macro_installer`'s
    interpreter gap. A module keying on the visible text would take a row off a module that
    already refuses it — and `executer._claim` would then raise `MisdeclaredRows`, so the cost
    of getting this wrong is loud. Asserted anyway, because the loudness is `executer`'s and
    this is the claim.
    """
    assert "Capture Screen " not in screen_grabber.MENU_GAPS
    assert not executer.answers("Capture Screen ")


# ===========================================================================
# 2. The three arms, and what each of them does before it stops
# ===========================================================================

def test_the_screen_arm_refuses_on_its_first_statement(macro_door):
    """`captureScreen` is a whole-body refusal: `:48` is the first statement inside the try.

    So the undelayed row does nothing at all before it stops — no dialog, no wait, no status
    line — and `command-effects.tsv:395`'s `ms_a=122` against the delayed row's `10216` is the
    reference agreeing.
    """
    specimen("a")
    with pytest.raises(NotTranscribed, match=MECHANISM):
        screen_grabber.ScreenGrabber().run("")
    assert IJ.waits == []
    assert IJ.statuses == []
    assert IJ.beeps == 0


def test_the_delayed_arm_spends_ten_seconds_and_one_beep_before_it_refuses(macro_door):
    """`:35-39`, the whole countdown, and the beep is on the **ninth** of ten iterations.

    `delay>4 && i==delay-2` at the default 10 is `i==8`, which is the ninth pass, so the beep
    sounds one second before the capture rather than two. The status line counts from `i+1`
    while the guard counts from `i`, so the line the beep rides on reads `9/10`.

    Ten waits of a second each is what `ms_a=10216` and `ms_b=10231` are: `command_effects.js`
    timed this row through the macro door, where the dialog returns its default at once, so the
    216 ms and 231 ms above ten seconds are the whole of the rest of the row.
    """
    specimen("a")
    with pytest.raises(NotTranscribed) as excinfo:
        screen_grabber.ScreenGrabber().run("delay")
    assert MECHANISM in str(excinfo.value)
    assert IJ.waits == [1000] * 10
    assert IJ.beeps == 1
    assert IJ.statuses[-1] == "Delayed capture: 10/10"
    assert IJ.statuses[8] == "Delayed capture: 9/10", "the beep rides on the ninth line"
    assert int(ROWS["Capture Delayed..."]["ms_a"]) > 10_000
    assert int(ROWS["Capture Screen"]["ms_a"]) < 1_000


def test_each_arm_raises_its_own_rows_sentence_and_not_its_neighbours(macro_door):
    """Two rows stop at `:48` and are owed two sentences — the class door and the row door.

    `_refuse`'s contract is that they say the same thing, and ij1's `captureScreen()` takes no
    argument, so a literal transcription would have given `Capture Delayed...` the undelayed
    row's sentence at the statement they share. `capture_screen(arg="")` is the one PyFiji-only
    parameter in this module and this is what it buys: the mechanism is the same on both and
    the ten seconds are only claimed by the row that spent them.
    """
    specimen("a")
    raised = {}
    for arg, label in (("", "Capture Screen"), ("delay", "Capture Delayed..."),
                       ("image", "Capture Image")):
        with pytest.raises(NotTranscribed) as excinfo:
            screen_grabber.ScreenGrabber().run(arg)
        raised[label] = str(excinfo.value)
        assert screen_grabber.MENU_GAPS[label] in raised[label]
    assert "10216 ms" in raised["Capture Delayed..."]
    assert "10216 ms" not in raised["Capture Screen"]
    assert len(set(raised.values())) == 3
    # And ij1's own spelling still works, with the undelayed sentence.
    with pytest.raises(NotTranscribed) as excinfo:
        screen_grabber.ScreenGrabber().capture_screen()
    assert str(excinfo.value) == raised["Capture Screen"]


def test_the_delay_the_dialog_offers_is_the_static_and_the_static_never_moves(macro_door):
    """`:12` is written once and `:32` is a **local** that shadows it.

    So a second click offers 10 again whatever the first one answered — ij1's, and a defect
    only in the sense that it is surely not what was meant. A transcription that assigned the
    module global here would give PyFiji a row that remembers where ij1's forgets, which is the
    standing rule about a transcription that improves its target.
    """
    specimen("a")
    assert screen_grabber._delay == 10
    with pytest.raises(NotTranscribed):
        screen_grabber.ScreenGrabber().run("delay")
    assert screen_grabber._delay == 10


def test_the_image_arm_raises_the_window_and_waits_750ms_before_it_refuses(macro_door):
    """`:65-66` and `:76`, which is `ms_a=803` with the 53 ms of the rest of the row on top.

    The raise is the one PyFiji records rather than performs (`image_window.ImageWindow.to_front`
    counts), and `docs/wayfinder/the-sixth-door.tsv:37` files it as *"the raise is incidental"* —
    a verdict that is only true of a row that actually raises, so a refusal placed above `:65`
    would have quietly falsified another committed asset.
    """
    _imp, win, _canvas = specimen("a")
    before = win.fronted
    with pytest.raises(NotTranscribed) as excinfo:
        screen_grabber.ScreenGrabber().run("image")
    assert MECHANISM in str(excinfo.value)
    assert win.fronted == before + 1
    assert IJ.waits == [500, 250]
    assert 750 < int(ROWS["Capture Image"]["ms_a"]) < 1_000


def test_with_no_image_open_the_image_arm_answers_without_refusing(macro_door):
    """`:58-61` — the one state in which an arm of this class does not reach the mechanism.

    `IJ.get_image()` is PyFiji's declared divergence: ij1 ends the JVM here and PyFiji returns
    `None` after showing the same dialog. Either way `captureImage` takes `:59-61`'s early
    return, `run`'s `imp2` is null and `:22`'s guard skips the show — so what happens is
    `There are no images open` and not a refusal, which makes this the only path through the
    class that neither captures nor raises.
    """
    assert WindowManager.current_image is None
    IJ.logs.clear()
    assert screen_grabber.ScreenGrabber().capture_image() is None
    assert any("There are no images open" in str(entry) for entry in IJ.logs)
    screen_grabber.ScreenGrabber().run("image")   # and `run` swallows the None at `:22`


@needs_tree
def test_flatten_is_a_fourth_argument_and_not_a_fourth_row():
    """`:16` is `arg.equals("image") || arg.equals("flatten")`, and only three labels exist.

    Four arguments, three arms, three rows. `flatten` reaches `captureImage` from
    `IJ.run`'s door and from nowhere on the menu, so `LABELS` has three keys where the fork has
    four — a shape a transcription keyed on the fork rather than on the command table would
    have got wrong in the direction ADR 0018 cares about, by inventing a row.
    """
    source = io.open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert 'arg.equals("image") || arg.equals("flatten")' in source
    assert len(screen_grabber.LABELS) == 3
    assert sorted(screen_grabber.LABELS.values()) == ["", "delay", "image"]
    assert not any(r["klass"] == "ij.plugin.ScreenGrabber" and r["arg"] == "flatten"
                   for r in cs.effects())


# ===========================================================================
# 3. The committed cells, re-derived — everything but `img.px`
# ===========================================================================

def test_the_captured_image_takes_a_unique_name_and_pyfiji_derives_which_one(staged):
    """`:83` — `WindowManager.getUniqueName(imp.getTitle())`, the **one-argument** form.

    Derived rather than restated: the specimen's own title goes through
    `window_manager.get_unique_name` and the answer is compared to the cell. The one-argument
    form passes `null` for the image and therefore always strips a trailing `-N`
    (`WindowManager.java:357-359`), which is why the extension rule is the only one that fires
    here — `s.tif`'s last dot is four from the end, so `.tif` is an extension and the suffix
    goes before it.

    This is the one term of `Capture Image`'s cell that needs no Robot at all.
    """
    assert cell("Capture Image", "img.title") == "s-1.tif"
    assert staged.title == "s.tif"
    assert WindowManager.get_unique_name(staged.title) == "s-1.tif"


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


def test_the_screenshots_window_geometry_is_pyfijis_own_arithmetic():
    """`img.mag=0.75` and `img.win=...,1946,1140`, both derived from the captured size.

    A 2560x1440 RGB image on a 2560x1392 work area fits at 0.75 and packs into a 1946x1140
    frame, and `image_window` answers both without a screen. So of the two rows that capture a
    whole monitor, every term of the cell but `img.px` is arithmetic PyFiji already does — the
    mechanism buys the picture and nothing else about the window it arrives in.
    """
    assert image_window.initial_mag(2560, 1440, WORK_AREA[2], WORK_AREA[3]) == 0.75
    assert image_window.frame_size(2560, 1440, 0.75) == (1946, 1140)
    for label in ("Capture Screen", "Capture Delayed..."):
        assert cell(label, "img.mag") == "0.75"
        assert cell(label, "img.win").endswith(",1946,1140")


def test_the_capture_is_the_whole_screen_and_not_the_work_area():
    """`GUI.getScreenBounds` and `GUI.getMaxWindowBounds` are two rectangles, and `:49` takes
    the first.

    The cells record a 2560x**1440** capture; the work area PyFiji holds is 2560x**1392**, the
    48 px difference being the taskbar. So the absence at `:49` is not the one `ij1/gui.py`
    already answers — `max_window_bounds` is the wrong rectangle by exactly one taskbar, and
    the screenshot has the taskbar in it.
    """
    for label in ("Capture Screen", "Capture Delayed..."):
        assert (cell(label, "img.w"), cell(label, "img.h")) == ("2560", "1440")
    assert WORK_AREA[3] == 1392
    assert 1440 - WORK_AREA[3] == 48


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


def test_the_reproducibility_census_splits_this_class_two_to_one():
    """Two rows do not reproduce and one does, and the split is the **rectangle**, not the door.

    All three construct a Robot, so a census keyed on the mechanism would grade all three the
    same — and `tools/cause_bounds.py` records exactly that overshoot rather than hiding it:
    `keeps 3`, `caught 2`, `missed_labels=Capture Image`. What separates them is what the
    rectangle covers: a whole monitor nothing in the harness sets, or the canvas of the image
    the specimen opened.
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
# 4. The discharge `sampled-cells.tsv` asked for, and the arm it cannot be asked of
# ===========================================================================

@pytest.mark.parametrize("which", ("a", "b"))
def test_the_bounds_the_robot_would_be_given_are_derivable_on_the_image_arm(which):
    """`:67-72`, through `screen_grabber.capture_image_bounds` — *the call and the bounds it is
    given*, which is the discharge this row was left with.

    The rectangle is the canvas's screen rectangle: the window origin plus the canvas's origin
    inside the frame, at the canvas's drawn size. Both halves are readings PyFiji already makes
    — `ImageWindow.bounds` and `ImageWindow.canvas_location`, the latter being
    `ImageLayout.moveComponents`' own `(insets.left+HGAP, insets.top+VGAP)`.

    And its size is the **image's** size, which is what makes `img.w` absent from the cell's
    observable: a capture of the canvas at magnification 1 is the picture over again.
    """
    imp, win, _canvas = specimen(which)
    x, y, _w, _h = win.bounds()
    cx, cy = win.canvas_location()
    assert screen_grabber.capture_image_bounds(imp) == (
        x + cx, y + cy, imp.width, imp.height)


def test_there_is_no_such_seam_on_the_screen_arm_and_two_statements_are_why(macro_door):
    """`captureScreen` constructs the Robot at `:48` and reads its rectangle at `:49`.

    So the discharge instruction — assert the call **and the bounds it is given** — is
    satisfiable on `Capture Image` and on neither of the other two, because on those two the
    argument does not exist until after the refusal. One class, one door, two orders. The
    assertion is the absence of a bounds function plus the fact that the row stops having done
    nothing, which together are the whole of the claim.
    """
    specimen("a")
    assert not hasattr(screen_grabber, "capture_screen_bounds")
    with pytest.raises(NotTranscribed):
        screen_grabber.ScreenGrabber().capture_screen()
    assert IJ.waits == [] and IJ.statuses == []


# ===========================================================================
# 5. The pinned tree: one class, two sites, and two silent catches
# ===========================================================================

@needs_tree
def test_java_awt_robot_names_exactly_one_class_in_the_whole_tree():
    """Re-grepped rather than read off `cause-bounds.tsv`, which is the other direction.

    `tools/outside_jvm.py` counts 352 `.java` files under `ij/` and knows five doors; a Robot is
    none of them, so the query that asks *"which rows hand their work to the machine"* cannot
    see this class at all. What makes the gap cheap to state is that the population is one file:
    the narrowest door in the tree, and the reason `java.awt.Robot` could be declared a
    mechanism with its whole reach known in advance.
    """
    hits = {}
    files = 0
    for path in IJ1.rglob("*.java"):
        files += 1
        for number, line in enumerate(io.open(path, encoding="utf-8",
                                              errors="replace").read().splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if re.search(r"new Robot|java[.]awt[.]Robot", line):
                hits.setdefault(path.name, []).append(number)
    assert files == 352, "the same tree tools/outside_jvm.SCANNED_FILES counts"
    assert hits == {"ScreenGrabber.java": [48, 78]}


@needs_tree
def test_the_static_is_declared_once_and_shadowed_by_a_local():
    """`:12` and `:32`, read out of the source rather than argued.

    A `private static int delay` and, nineteen lines later, an `int delay` inside the only
    method that reads it. So the field has exactly one write in the class — its initialiser —
    and `docs/wayfinder/static-writers.tsv` has no row for it because that table's population is
    statics a row *writes*.
    """
    source = io.open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    lines = source.splitlines()
    assert lines[11].strip() == "private static int delay = 10;"
    assert lines[31].strip() == "int delay = (int)gd.getNextNumber();"
    assigns = [n for n, line in enumerate(lines, 1)
               if re.search(r"(?<![=!<>+*/-])\bdelay\s*=[^=]", line)]
    assert assigns == [12, 32, 34], "the initialiser, the local, and the local's clamp"


@needs_tree
def test_both_robot_sites_sit_inside_a_catch_that_swallows_everything():
    """`:52` and `:80` are `catch(Exception e) {}` — so ij1's answer to a refused Robot is
    silence.

    `imp` stays null, `run`'s `if (imp2!=null)` skips the show, and the click produces nothing
    at all: no dialog, no log line, no status. PyFiji diverges and says so, which is ADR 0018
    §3's argument applied to two more rows — and it is why `_refuse` is called **outside** the
    transcribed try rather than inside it. A `NotTranscribed` caught here would reproduce the
    silence exactly.
    """
    source = io.open(IJ1 / "plugin" / "ScreenGrabber.java", encoding="utf-8").read()
    assert len(re.findall(r"catch\s*\(\s*Exception\s+e\s*\)\s*\{\s*\}", source)) == 2


# ===========================================================================
# 6. The dialog the delayed arm has to get past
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


def test_the_arm_the_reference_drove_never_lays_the_dialog_out_at_all(macro_door):
    """`show_dialog` returns on the macro fork **before** `layout()`, so no measurer is asked.

    Which is why `Capture Delayed...`'s mechanism is `java.awt.Robot` and not the growth pass,
    whatever the test above says about a zero measurer: the reference drove every row through
    `Macro.setOptions` (`docs/wayfinder/the-macro-fork.md`), the dialog answered 10 without
    being placed, and the row went on to `:40`. The refusal sentence must therefore not spell
    the growth pass's pattern, and `test_every_one_of_the_three_names_exactly_one_declared_
    mechanism` is what holds it to that.

    Driven with the **zero** measurer installed, which is the sharp form of the claim: the one
    measurer that refuses this dialog is installed, and the row still reaches the Robot.
    """
    specimen("a")
    generic_dialog.measurer = zero
    with pytest.raises(NotTranscribed, match=MECHANISM):
        screen_grabber.ScreenGrabber().run("delay")
    assert IJ.waits == [1000] * 10, "the countdown ran, so the dialog was answered"


# ===========================================================================
# 7. The vocabulary this ticket bought, and the two-way pins behind it
# ===========================================================================

def test_the_new_name_is_declared_once_and_has_a_site_and_a_row():
    """A name here with no refused row behind it is dead vocabulary; a name with no
    `mechanism_reach` site is a mechanism that walk is blind to.

    Both directions are already ratchets — `command_survey --check` and
    `mechanism_reach --check` — and both are asserted here because this is the commit that
    creates the name, which is the one commit on which neither ratchet has a prior state to
    compare against.
    """
    assert [name for name, _ in cs.MECHANISM_NAMES].count(MECHANISM) == 1
    # 36 when this landed; 35 once #352 landed behind it, because that ticket paid
    # `ij.process.FHT` and a name with no row refusing on it leaves the vocabulary.
    # The count is the other ticket's to move and is asserted here only so that a
    # duplicate declaration of this name cannot hide inside a coincidental total.
    # **36 -> 37 with [#315](https://github.com/aseeber/PyFiji/issues/315)**, which declared
    # `an unmeasured Java2D advance`. The total is a *second* pin on a number
    # `tests/test_analyze_tools_rows.py` already owns, and it is kept rather than deferred to
    # because what this line asserts is the sentence above it: on the commit that creates a
    # name, neither ratchet has a prior state to compare against, so the count arriving here
    # too is how a second name sneaking in on that commit would have shown up. It costs every
    # later mechanism ticket one edit, which is the price of the one commit it guards.
    # **36 -> 37 with [#318](https://github.com/aseeber/PyFiji/issues/318)**, which declared
    # `an overlay's label properties` for `Image > Overlay > Labels...`. That is the edit this
    # line's own comment predicted it would cost, arriving from a ticket with nothing to do
    # with a screen grab — which is the point: the pin is on the *vocabulary*, not on this
    # row's half of it, and the assertion directly above it is what makes this row's half
    # checkable at all.
    # **37 -> 38 with [#367](https://github.com/aseeber/PyFiji/issues/367)**, which declared
    # `ij.gui.ShapeRoi` for `Analyze > Tools > Grid...` — the third edit this line's own
    # comment predicted, and the first from a ticket whose mechanism is a **selection class**
    # rather than a window or a widget. Same reading as #318's entry above: the pin is on the
    # vocabulary and the line above it is what keeps this row's half of it checkable.
    # **38 -> 46 with [#482](https://github.com/aseeber/PyFiji/issues/482)**, the fourth edit
    # this line's own comment predicted and the only one so far that is a *net* of two
    # movements: one name retired and nine declared, because `ij.io.SaveDialog` was built and
    # the ten `File ▸ Save As` rows behind it came out on nine encoder names. Same reading as
    # #318's and #367's entries above — the pin is on the vocabulary and the line above it
    # keeps this row's half checkable — with one addition this commit makes visible for the
    # first time: **the vocabulary can shrink**, so a pin that only ever went up was recording
    # a habit rather than a rule.
    # **46 -> 44 with [#378](https://github.com/aseeber/PyFiji/issues/378)**, the **first
    # time this line has gone down on its own** and the edit its own comment did not predict.
    # The entry above is the nearest and it is not the same: #482 retired a name and declared
    # nine, so the shrink was arithmetic inside a net gain. This one retires two and declares
    # nothing. `ij.plugin.ScaleBar`'s dialog is a 3x2 checkbox grid and a `Remove Scale Bar`
    # button, so building that row built `GenericDialog.addCheckboxGroup` and
    # `GenericDialog.enableYesNoCancel` and `test_no_declared_mechanism_is_dead_vocabulary`
    # retired both. The comment above says the pin is on the *vocabulary* rather than on this
    # row's half of it; a vocabulary that could only ever go up would have made that claim
    # untestable in one direction, and this is the landing that exercised the other.
    #
    # **44 -> 48 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, which moved it in
    # *both* directions on one commit: one name retired because it was built and five declared
    # because the rows behind it turned out to be waiting on five different things. So the
    # figure above is not a running total of arrivals and never was, and this is the first
    # landing that makes that legible in a single delta.
    #
    # **48 -> 43 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, five retired and
    # none declared — the **largest fall** this line has had, and the exact mirror of #482's
    # entry four paragraphs up. That ticket declared nine encoder names by building the
    # chooser in front of them; this one retires five of the nine by building the encoders,
    # and the two are the same eighteen labels seen from opposite ends. Between them the pair
    # is the strongest evidence this pin has that the figure is a *vocabulary* and not a
    # ledger: the same work made it rise and then fall, and neither movement was a count of
    # anything a reader could have predicted from the number of rows involved.
    #
    # Five names for six labels, because `ij.io.ImageWriter` carried `Raw Data...` and
    # `LUT...` both — the only many-to-one that table ever held, and it goes with them.
    #
    # **43 -> 44 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, one retired and two
    # declared, and it is the first movement of this line where the two directions
    # happen inside one ticket for *different* reasons. `IJ.getDirectory's unbuilt
    # arms` left because it was paid; `ij.io.DirectoryChooser` arrived because one of
    # its seven labels had never belonged to it, and `the JVM's own property table`
    # because the old sentence was never the sharpest truth about its row. So a net
    # +1 covers a retirement, a re-filing and a sharpening -- which is the paragraph
    # above's point made a third way: the figure is a vocabulary and not a ledger.
    #
    # **44 -> 46 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, one retired and
    # **three** declared, and it is the fourth shape this line has carried: all four
    # movements inside one ticket are consequences of a single *re-measurement*, with nothing
    # built and nothing paid. `ij.gui.MultiLineLabel`'s four labels were driven on the arm
    # their cells were taken on and stop in three different places, so the figure grows by
    # two while the queue falls by one. The paragraph above says the figure is a vocabulary
    # and not a ledger; this is the clearest case of that, because a ledger cannot grow when
    # work is discharged and a vocabulary can.
    # **46 -> 47 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, the fifth shape
    # and the first where the figure grows because a mechanism **landed**: one name retired by
    # being built, two declared for the two labels that turned out not to be behind it. The
    # queue fell by one and the vocabulary rose by one on the same commit, which is the
    # paragraph above with the signs it predicted.
    # **47 -> 42 with [#516](https://github.com/aseeber/PyFiji/issues/516)**: four names
    # built and one refuted. None of them this row's, for the second time.
    # **42 -> 39 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, the sixth shape
    # and the first that is purely negative: one name built, two **re-filed** onto a name the
    # table already held. None of them this row's, for the third time. A re-filing is the one
    # movement this figure has that the queue cannot see at all -- the vocabulary fell by two
    # while not one row left -- which is the strongest form of the paragraph above's point
    # that this is a vocabulary and not a ledger.
    # **39 -> 37 with [#519](https://github.com/aseeber/PyFiji/issues/519)**: two names built,
    # nothing declared and nothing re-filed, which is the seventh shape and the simplest one
    # the line has -- a vocabulary falling by exactly the number of things that were paid.
    # None of them this row's, for the fourth time, and this is the fourth consecutive ticket
    # to move the figure without touching `java.awt.Robot`, which is as strong as the
    # independence claim here can get.
    # **37 -> 35 with [#518](https://github.com/aseeber/PyFiji/issues/518)**: one name built
    # (`ImageStatistics.getCentroid`) and one **refuted** (`a processor-level threshold`,
    # whose row needed nothing -- `ImageMath.java:179` latches the threshold read, so ij1
    # takes it from the image's own processor too). That second one is an eighth shape for
    # this line and the first subtraction that is neither a payment nor a re-filing: a
    # vocabulary can also fall because a word was wrong. None of them this row's, for the
    # fifth time, and the fifth consecutive ticket to move the figure without touching
    # `java.awt.Robot`.
    # **35 -> 34 with [#525](https://github.com/aseeber/PyFiji/issues/525)**: one name built
    # (`GenericDialog.addToSameRow`, two labels at once), which is the simplest shape again --
    # but a *ninth* reading, because what made it payable was a re-read of its own refusal
    # sentence rather than new work: #314 had priced ten statements of `GridBagConstraints`
    # inside `ij.gui.GenericDialog` as an unmeasured layout. So a vocabulary can fall because
    # a word was wrong (the eighth shape) **or** because a word was right about the gap and
    # wrong about which side of the seam it was on. None of them this row's, for the sixth
    # time, and the sixth consecutive ticket to move the figure without touching
    # `java.awt.Robot`.
    # **35 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, which is the first
    # landing to move this count by paying a name and leaving the queue **bigger in
    # vocabulary than it found it**: `ImagePlus.flatten` retired by being built, and two
    # arrived for the three labels it gated that did not run — `Java2D's antialiased
    # coverage` and `an ImageIO encoder`. One out, two in.
    # **35 -> 34 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, a **tenth**
    # reading and the first where a name is paid in full and **no label leaves the queue**:
    # `ij.gui.NonBlockingGenericDialog`'s two rows were waiting on it *and* on
    # `GenericDialog.addPanel` one statement behind it, so they re-file and the queue holds.
    # None of them this row's, for the seventh time, and the seventh consecutive ticket to
    # move the figure without touching `java.awt.Robot` — which is now a longer streak than
    # the vocabulary has ever gone between touching any single entry.
    # **34 -> 33 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, an **eleventh**
    # reading and the mirror of the tenth: `ij.plugin.frame.RoiManager` paid in full and
    # **three** labels leave where #536's paid-in-full name freed none. None of them this
    # row's, for the eighth time, and the eighth consecutive ticket to move the figure
    # without touching `java.awt.Robot`.
    # **33 -> 32 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, a **twelfth**
    # reading and the one that completes the pair the tenth and eleventh opened:
    # `Toolbar.repaintTool` paid in full with **one** label leaving, where #536's freed
    # none of its two and #537's freed both of its own (the queue fell by three there,
    # because the third row was filed under a different entry). None, two of two and
    # one of one: the payout is the entry's own group size when the name is paid and
    # the rows run, and zero when they re-file.
    # None of them this row's, for the ninth time, and the ninth consecutive ticket to
    # move the figure without touching `java.awt.Robot`.
    # **32 -> 31 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, a
    # **thirteenth** reading and the twelfth's shape repeated: `ij.gui.ShapeRoi` paid in full
    # with **one** label leaving. Two consecutive one-of-one payouts put the little table this
    # comment keeps at none, two-of-two, one-of-one, one-of-one -- so the rule it was
    # assembling (the payout is the entry's own group size when the name is paid and the rows
    # run, zero when they re-file) has now been tested four times and held every time.
    # None of them this row's, for the tenth time, and the tenth consecutive ticket to
    # move the figure without touching `java.awt.Robot`.
    # **32 after [#545](https://github.com/aseeber/PyFiji/issues/545)** — one retired, two
    # declared, the first rise this figure has had — and **31 again with
    # [#546](https://github.com/aseeber/PyFiji/issues/546)**, a fifteenth reading and a third
    # consecutive one-of-one: `FileSaver.saveAsZip's ZipOutputStream wrap` paid in full with
    # one label leaving. The little table this comment keeps now reads none, two-of-two,
    # one-of-one, one-of-one, three-of-five, one-of-one — and #545's three-of-five is the
    # entry that corrected the rule from an equality to a **bound**, which three one-of-ones
    # had made it easy to stop treating it as.
    # None of them this row's, for the twelfth time.
    # **29 since [#556](https://github.com/aseeber/PyFiji/issues/556)**, two-of-two on one
    # commit, which is the little table's seventh entry and its first *two*-of-two. It is
    # also the entry that turns #545's three-of-five from an anomaly into an arithmetic:
    # the remaining two of that five landed here, so the bound five was exact over the pair
    # of commits and over neither alone. None of them this row's, for the thirteenth time.
    # **28 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, the eighth entry and
    # the first **one-of-four**: `GenericDialog.addPanel` paid in full with one label
    # leaving and three re-filing onto `ij.io.DirectoryChooser`. So the little table reads
    # none, two-of-two, one-of-one, one-of-one, three-of-five, one-of-one, two-of-two,
    # one-of-four -- and #545's bound has its widest gap here, three labels whose real
    # obstacle was one call below the name rather than one ticket later. Still none of them
    # this row's, for the fourteenth time.
    # **27 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, the ninth entry and
    # the first **two-of-four**: `ij.io.DirectoryChooser` paid in full with two labels
    # leaving and two re-filing onto `GenericDialog.addTextAreas`. The little table now reads
    # none, two-of-two, one-of-one, one-of-one, three-of-five, one-of-one, two-of-two,
    # one-of-four, two-of-four — and the last two entries are the **same submenu twice**,
    # each time with the obstacle one call below the name the ticket before it had used. So
    # #545's bound has a second shape beside *exact eventually*: a name can be wrong about
    # the same rows twice running, and each correction moves the wall by exactly the
    # statement the previous one was wrong about. Still none of them this row's, for the
    # fifteenth time.
    # **26 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, the tenth entry and
    # the second consecutive **two-of-four**: `GenericDialog.addTextAreas` paid in full with
    # two labels leaving and two re-filing onto `ij.macro.Interpreter`. The little table now
    # reads none, two-of-two, one-of-one, one-of-one, three-of-five, one-of-one, two-of-two,
    # one-of-four, two-of-four, two-of-four — and the last **three** entries are the same
    # two rows, re-filed three times without moving a statement. So the shape the entry
    # above found (*a name can be wrong about the same rows twice running*) is not a bound
    # either: it can be wrong three times, and each correction still moves the wall by
    # exactly the statement the previous one was wrong about. Still none of them this row's,
    # for the sixteenth time.
    # **25 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, the eleventh entry
    # and a **one-and-one**: `ij.gui.ProfilePlot` paid in half, one label leaving and one
    # re-filing onto `ij.gui.Plot`. The little table now reads none, two-of-two, one-of-one,
    # one-of-one, three-of-five, one-of-one, two-of-two, one-of-four, two-of-four,
    # two-of-four, one-of-two -- and the new entry is the first where the correction moved
    # the wall **down the same class's own file** rather than onto somebody else's: what
    # stops `Plot XY Profile` is `StackPlotter.run:77`, one statement past the loop its old
    # sentence named. Still none of them this row's, for the seventeenth time.
    # **24 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, the twelfth entry and
    # a **one-and-one** with the smallest possible denominator: `ij.gui.ImageWindow's
    # replacing constructor` had exactly one label from the day it was coined (#501) to the
    # day it was paid. The little table gains a `one-of-one` that is unlike the three already
    # in it -- those were names that had gated more labels earlier and were down to their
    # last; this one never gated anything else. Still none of them this row's, for the
    # eighteenth time.
    # **23 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, the thirteenth entry and a **second consecutive**
    # one-and-one with the smallest possible denominator -- `TiffDecoder.getTiffInfo` had
    # exactly one label from #510 to #581. Two one-of-ones in a row is what the little table
    # has never had, and the pair differ in which direction the name was wrong: #580's
    # entry was coined for one row and was exactly right about it; this one was coined for
    # one row and named roughly a fifth of what that row needed. Still none of them this
    # row's, for the nineteenth time.
    # **22 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, the fourteenth entry
    # and a **third consecutive** one-and-one -- but *not* a one-of-one: `ij.gui.Plot` had
    # three labels over three tickets and this landing took the last. So the little table
    # gets the reading the two one-of-ones above cannot supply, which is what a name looks
    # like when it was right about every label and wrong about every price -- 1,565 lines,
    # four statements and about fifteen, under one unchanged entry. Still none of them this
    # row's, for the twentieth time.
    #
    # **22 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, the fourteenth entry
    # and a **third consecutive** one-and-one with the smallest possible denominator --
    # `an unmeasured Java2D advance` had exactly one label from #315 to #589. Three in a row
    # is a run this little table has never had, and the third differs from the other two in
    # what ended it: #580's and #581's names left because somebody wrote code, and this one
    # left because somebody ran `tools/roi_bounds_survey.py --measure`. Still none of them
    # this row's, for the twentieth time -- and `java.awt.Robot` is now the only entry left
    # whose absence is a *capability of this desktop* rather than a line somebody could add.
    #
    # **21 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, the fifteenth entry
    # and a **fourth consecutive** one-and-one -- and the first whose denominator was
    # **two** and whose two labels were paid twenty-nine tickets apart through two different
    # constructors of the same class. Four in a row is a longer run than the three above
    # and the fourth is the one that shows what the little table cannot: a name can be
    # half-paid for twenty-nine tickets and the count stays where it is, because the count
    # is of names and a name has no field for how much of it is left. Still none of them
    # this row's, for the twenty-first time -- and `java.awt.Robot` is still the only entry
    # whose absence is a *capability of this desktop* rather than a line somebody could add.
    assert len(cs.MECHANISM_NAMES) == 20
    assert mechanism_reach.SITES[MECHANISM] == frozenset({
        ("ij.plugin.ScreenGrabber", "captureScreen"),
        ("ij.plugin.ScreenGrabber", "captureImage"),
    })
    assert MECHANISM in mechanism_reach.NARROW
    queue = cs.live_refusals()
    assert sorted(label for label, sentence in queue.items()
                  if cs.mechanism_named(sentence) == MECHANISM) == sorted(OURS)


def test_the_narrow_threshold_moved_and_the_reason_is_three_rows_on_two_arms():
    """`NARROW_REACH` 2 -> 3, and the guard that makes raising it safe is the two-way pin.

    The constant bounds **rows** while the property it stands for is about **arms**: this
    mechanism has two arms and three rows, because `run` sends two of its three arguments to the
    same method. Raising the threshold swept in nothing else, which is what `NARROW` being
    pinned against the derived set says on this commit — and the stronger claim the membership
    buys is `partial == guarded`, not an exemption from it.
    """
    assert mechanism_reach.NARROW_REACH == 3
    arms = {method for _klass, method in mechanism_reach.SITES[MECHANISM]}
    assert len(arms) == 2 and len(OURS) == 3
