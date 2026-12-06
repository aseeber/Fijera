"""One method, four rows, three that run — #501.

`ij.gui.ImageWindow.close` (`ImageWindow.java:415-466`) is how an image window leaves the
screen, and four labels had been filed behind it since #305/#317/#388: `File ▸ Close`,
`File ▸ Close All`, `Image ▸ Stacks ▸ Stack to Images` and
`Image ▸ Hyperstacks ▸ Stack to Hyperstack...`. Building it freed **two**; the third needed
seventy more lines of its own class, which this ticket also wrote; the fourth needs a
different member of the same class and is re-filed.

WHAT THIS FILE GRADES, AND WITH WHAT
====================================
Three kinds of evidence, in the three sections below:

* **Against ij1's own source**, sliced out of `build/ij1src` rather than retyped, so an
  upgrade that moves a statement fails here instead of leaving a stale sentence. That is
  `tests/test_commands.RUN_BODY`'s arrangement. Two findings are asserted this way and both
  are about *order*: `ImagePlus.flush`'s guard is `locked ||` and `hide()` takes the lock
  before it closes, and `StackEditor.convertStackToImages` unlocks **after** the close.
* **Against the port's own decisions**, which are two free functions with parameters rather
  than one method with a hard-coded answer — so the arms PyFiji cannot reach can still be
  driven from the other side.
* **Against the reference's committed cells**, whole, per specimen: `command-effects.tsv:67`,
  `:68` and `:183`. That is #150's landing rule three times over, and it is why the two
  sections above are evidence about the transcription rather than about the test.

WHAT NO CELL HERE CAN SEE
=========================
The `YesNoCancelDialog` at `:438` and the `Prefs.saveLocation` at `:458` are both
**unreachable on every row of the effect table**, and for two different reasons that §2
asserts separately: the first because `:426`'s leading disjunct is `ij==null` and this port
has no `ij.ImageJ`, the second because `tools/command_effects.js` drives every row through
`IJ.run`, which sets `macroRunning`, and `:455` opens with `!IJ.isMacro()`. So a cell match
is silent about both, and the predicates are asserted directly instead.
"""
from __future__ import annotations

import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (commands, executer, image_plus, image_window,  # noqa: E402
                        stack_editor)
from pyfiji.ij1.image_plus import ImagePlus                           # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                       # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                   # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8").read()


def lines(relative):
    """1-indexed, so a citation in a docstring is the index used here."""
    return [""] + java(relative).split("\n")


ROWS = {r["label"]: r for r in cs.effects()}

#: The three labels this ticket moved from `NeedsMechanism` to `runs`, each with the
#: `command-effects.tsv` line its cell is on. Read back off the table in §3 rather than
#: trusted: `test_the_three_labels_are_the_rows_the_table_names`.
LANDED = {"Close": 67, "Close All": 68, "Stack to Images": 183}

#: The fourth, which still refuses. Its mechanism is a different member of the same class.
REFILED = "Stack to Hyperstack..."


@pytest.fixture
def staged(tmp_path, request):
    """`command_survey.precondition`, which is `command_effects.js`'s own `reset(which)`.

    Both specimens, because a whole-cell match on one is a match on one arm of a fork and
    ADR 0014's invariant tier is the claim that there is no fork.
    """
    which = getattr(request, "param", "a")
    cs.precondition(which, tmp_path / f"close-{which}")
    return which


@pytest.fixture(autouse=True)
def _row_state(sample_row_state):
    """`precondition` installs process-wide globals; this puts them back. The suite's own
    fixture, requested here the way `tests/test_binner.py` requests it."""


# ===========================================================================
# 1. ij1's own source, sliced rather than remembered
# ===========================================================================

def test_the_close_decision_is_six_disjuncts_and_ij_is_null_is_the_first():
    """`ImageWindow.java:426`. **The leading disjunct is what makes the prompt dead here.**

    `prompts_before_closing` takes `has_application` as a parameter and every call site in
    the tree passes `image_window.HAS_APPLICATION`, which is `False` — so the other five
    disjuncts cannot change the answer. Asserting the *shape* of ij1's condition is what
    keeps that reading honest: if a release moved `ij==null` out of it, the port's constant
    would stop standing for the whole test.
    """
    text = lines("gui/ImageWindow.java")
    condition = (text[426] + text[427]).replace("\t", " ")
    assert condition.lstrip().startswith("if (ij==null ||")
    for term in ("ij.quittingViaMacro()", "IJ.getApplet()!=null",
                 "Interpreter.isBatchMode()", "IJ.macroRunning()", "virtual"):
        assert term in condition
    assert "changes = false" in text[427] + text[428]


def test_the_preference_write_is_guarded_by_not_is_macro():
    """`ImageWindow.java:455-460` — and `IJ.isMacro()`, not `IJ.macroRunning()`.

    The two differ by one disjunct in ij1 (`IJ.java:440-442`) and by nothing in this port,
    and the citation matters because `ij1/ij.py` keeps them apart deliberately. What the
    guard buys the port is in the next test: the write never happens on a reference row.
    """
    text = lines("gui/ImageWindow.java")
    assert "Prefs.saveLocation(LOC_KEY" in text[458]
    assert "!IJ.isMacro()" in text[455]
    assert "screenHeight/3" in text[456]


def test_flushs_guard_is_the_lock_and_hide_takes_it_before_closing():
    """**The finding.** `ImagePlus.java:2488` and `:462`, two hundred lines apart.

        flush():  if (locked || ignoreFlush) return;          // :2488
        hide():   boolean unlocked = lockSilently(); ... win.close();   // :462, :465

    `win.close()` ends in `imp.flush()` (`ImageWindow.java:462-463`), so the only thing
    standing between `hide()` and `close()`'s destruction is that lock. `ij1/image_plus.hide`
    had carried a sentence calling the lock *"a no-op net of itself"* since it was written;
    it is retired in the same commit as this test, and this is what retires it.
    """
    text = lines("ImagePlus.java")
    assert "if (locked || ignoreFlush) return;" in text[2488].replace("\t", "")
    hide_body = "".join(text[457:470])
    assert hide_body.index("lockSilently()") < hide_body.index("win.close()")
    window = lines("gui/ImageWindow.java")
    assert "imp.flush();" in window[463]
    assert "dispose();" in window[461]


def test_stack_to_images_unlocks_below_the_close_and_that_order_is_the_guard():
    """`StackEditor.java:250`, `:306` and `:309` — the same pair one class over.

    `imp.lock()` is taken before the loop and released **after** `win.close()`, so the flush
    the close reaches finds a locked image. A port that unlocked first would run it; in ij1
    that nulls the stack slots the new images were handed (`ImagePlus.java:2492-2497`).
    """
    text = lines("plugin/StackEditor.java")
    assert "if (!imp.lock())" in text[250]
    assert "win.close();" in text[306]
    assert "imp.unlock();" in text[309]


def test_close_alls_per_window_prompt_is_unreachable_from_its_own_loop():
    """`Commands.java:124-125` — `changes` cleared on the line above every close.

    So `File ▸ Close All` cannot reach `ImageWindow.close`'s prompt whatever `:426` says,
    which was #305's reading and is unaffected by the port's own answer to `ij==null`. The
    two arguments for the same conclusion are independent and both are still true.
    """
    body = java("plugin/Commands.java").split("public static boolean closeAll() {")[1]
    body = body.split("\n\t}")[0]
    assert body.index("imp.changes = false;") < body.index("imp.close();")
    assert "!IJ.macroRunning()" in body                          # :103, the one dialog


def test_the_five_arm_ladder_is_three_classes_with_no_common_close():
    """`Commands.java:84-89`. The port's collapse to one call is a property of Python.

    Each arm casts before calling `close()`, and the three targets share no supertype that
    declares one — `PlugInFrame extends Frame`, `PlugInDialog extends Dialog`,
    `TextWindow extends Frame`. The title exception at `:84` is not a type test and survives
    the collapse; `commands.FRAME_COMMANDS_TITLE` is it.
    """
    body = java("plugin/Commands.java").split("\tvoid close() {")[1].split("\n\t}")[0]
    for cast in ("((PlugInFrame)win).close()", "((PlugInDialog)win).close()",
                 "((TextWindow)win).close()"):
        assert cast in body.replace("\t", "")
    assert f'!"{commands.FRAME_COMMANDS_TITLE}".equals' in body
    assert body.count("closeImage(imp)") == 2                    # :83 and :91


# ===========================================================================
# 2. The port's decisions, driven from both sides
# ===========================================================================

def _changed(title="x"):
    imp = ImagePlus(title, np.zeros((4, 4), np.uint8))
    imp.changes = True
    return imp


def test_no_window_in_this_port_reaches_the_save_prompt_and_the_constant_says_why():
    """`prompts_before_closing` with the tree's own constant, and with it flipped.

    Both directions, because the whole claim is that the arm is **unreachable rather than
    unbuilt**: with `HAS_APPLICATION` the answer is `False` for a changed image, and with
    `True` it is the refusal — which is the statement a future `ij.ImageJ` would fire.
    """
    imp = _changed()
    assert image_window.HAS_APPLICATION is False
    assert image_window.prompts_before_closing(
        imp, image_window.HAS_APPLICATION, batch_mode=False, macro_running=False) is False
    assert image_window.prompts_before_closing(
        imp, True, batch_mode=False, macro_running=False) is True
    for kw in ({"batch_mode": True, "macro_running": False},
               {"batch_mode": False, "macro_running": True}):
        assert image_window.prompts_before_closing(imp, True, **kw) is False
    imp.changes = False
    assert image_window.prompts_before_closing(
        imp, True, batch_mode=False, macro_running=False) is False


def test_the_prompt_refuses_by_name_and_names_the_two_things_it_needs():
    """B36-6 transcribed `raise_save_prompt` via `YesNoCancelDialog` + `FileSaver.save`."""
    from pyfiji.ij1 import yes_no_cancel_dialog

    saved = yes_no_cancel_dialog.show_listener
    yes_no_cancel_dialog.show_listener = lambda dlg: setattr(dlg, "cancel_pressed", True)
    try:
        assert image_window.raise_save_prompt(_changed()) is False
    finally:
        yes_no_cancel_dialog.show_listener = saved


def test_the_location_write_is_unreachable_for_every_macro_driven_row():
    """`save_location_reached`, over the rectangle ij1 itself recorded.

    `command-effects.tsv:67`'s `img.win=1552,121,154,92` is a window whose geometry passes
    all three geometric conjuncts on the reference's own 2560x1392 screen — so the only
    thing keeping the write from happening there is the macro flag, and that is exactly what
    this asserts: the same rectangle, both answers.
    """
    screen_w, screen_h = 2560, 1392
    rect = (1552, 121, 154, 92)
    assert image_window.save_location_reached(rect, screen_w, screen_h,
                                              macro_running=False) is True
    assert image_window.save_location_reached(rect, screen_w, screen_h,
                                              macro_running=True) is False
    # `:456`'s top-third test, which is the conjunct a cascaded window eventually fails.
    low = (1552, screen_h // 3 + 1, 154, 92)
    assert image_window.save_location_reached(low, screen_w, screen_h,
                                              macro_running=False) is False
    assert image_window.LOC_KEY == "image.loc"


def test_flush_returns_early_on_a_locked_image_and_empties_an_unlocked_one():
    """`ImagePlus.flush`, both sides of `:2488`.

    The fields it nulls are the ones ADR 0007 has; `planes` is not among them and the
    docstring says why — nulling it would take `width` with it, which ij1's flush leaves
    standing.
    """
    from pyfiji.ij1.roi import Roi

    def fresh():
        imp = ImagePlus("f", np.zeros((4, 4), np.uint8))
        imp.roi = Roi(0, 0, 2, 2)
        imp.overlay = [Roi(0, 0, 1, 1)]
        imp.set_property("Info", "hello")
        imp.win = object()
        imp.set_has_stack()
        return imp

    locked = fresh()
    assert locked.lock() is True
    locked.flush()
    assert locked.roi is not None and locked.win is not None
    assert locked.get_property("Info") == "hello"

    open_one = fresh()
    open_one.flush()
    assert open_one.roi is None
    assert open_one.overlay is None
    assert open_one.win is None
    assert open_one.get_properties() is None
    assert open_one.has_image_stack() is False
    # The plane source stands, which is the stated divergence.
    assert open_one.width == 4 and open_one.height == 4


def test_hide_survives_the_flush_and_close_does_not():
    """The pair, driven. **This is the sentence `ImagePlus.hide` used to get wrong.**

    Both go through the same `win.close()`; the only difference is `hide`'s `lockSilently`
    at `:462`, and the observable is whether the overlay is still there afterwards.
    """
    from pyfiji.ij1.roi import Roi

    def shown():
        imp = ImagePlus("h", np.zeros((4, 4), np.uint8))
        imp.overlay = [Roi(0, 0, 1, 1)]
        win = image_window.ImageWindow(imp)
        imp.win = win
        WindowManager.set_current_image(imp)
        return imp

    hidden = shown()
    hidden.hide()
    assert hidden.win is None
    assert hidden.overlay is not None, "hide's lock is what stops the flush"

    closed = shown()
    closed.close()
    assert closed.win is None
    assert closed.overlay is None, "close flushes where hide does not"


def test_every_implementation_of_the_window_protocol_answers_close():
    """Three classes satisfy #295's protocol and `close` is its newest member."""
    from pyfiji.ui.image_window import ImageWindow as QtImageWindow

    assert callable(image_window.ImageWindow.close)
    assert callable(cs._Window.close)
    assert callable(QtImageWindow.close)
    assert callable(QtImageWindow.closeEvent)


def test_the_qt_window_leaves_the_screen_and_the_two_lists_it_is_on(app):
    """**The half no cell can see**, and the one `command_survey`'s stand-in is blind to.

    `CONTEXT.md`'s thirty-fifth caution is that a matching cell says nothing about the
    widget: `precondition` installs a frame-arithmetic stand-in, so all three cells in §3
    would pass with `ui/image_window.close` unwritten. What this drives instead is the real
    `QWidget` — built through `MainWindow.open_image(show=False)`, so nothing appears on
    anyone's screen — and it asserts the two things `_dispose` is for beyond the hide: the
    widget leaves `MainWindow.image_windows`, which is the widget half of ij1's `imageList`,
    and its four `Marshal` connections are dropped, which AWT has no equivalent of because
    ij1's listeners hang off the image rather than off a bus.

    A second `close()` is driven too. It must be a no-op rather than a second `disconnect`,
    which is `ImageWindow.java:418`'s `if (imp==null) return true` doing exactly the work it
    does in ij1.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    imp = ImagePlus("qt.tif", np.zeros((8, 8), np.uint8))
    widget = win.open_image(imp, show=False)
    assert widget in win.image_windows
    assert imp in WindowManager.images

    assert widget.close() is True
    assert widget.closed is True
    assert widget.isVisible() is False
    assert widget not in win.image_windows
    assert imp not in WindowManager.images
    assert imp.win is None, "flush ran: the image was not locked"
    assert widget.imp is None                                   # :464

    assert widget.close() is True, "`:418`'s imp==null guard, not a second disconnect"


def test_removing_a_non_image_window_clears_the_front_window():
    """`WindowManager.java:403`'s `setWindow(null)`, which had no transcription until #501.

    `Commands.close` reads `getActiveWindow()` to pick an arm, so a closed window left in
    that field would send the next `File ▸ Close` at a window that is already gone.
    """
    class Frame:
        def get_title(self):
            return "Results"

        def close(self):
            WindowManager.remove_window(self)

    frame = Frame()
    WindowManager.add_window(frame)
    WindowManager.set_window(frame)
    assert WindowManager.get_active_window() is frame
    frame.close()
    assert WindowManager.get_active_window() is None
    assert WindowManager.get_all_non_image_windows() == ()


def test_the_close_row_takes_the_plugin_frame_arm_when_one_is_in_front():
    """The ladder's middle, which no reference cell exercises.

    A registered window that is *not* titled `Commands` is closed; one that is falls past
    every arm to the terminal `else` and the front image is closed instead.
    """
    class Frame:
        def __init__(self, title):
            self.title, self.closed = title, False

        def get_title(self):
            return self.title

        def close(self):
            self.closed = True
            WindowManager.remove_window(self)

    imp = ImagePlus("only", np.zeros((4, 4), np.uint8))
    WindowManager.set_current_image(imp)

    other = Frame("Line Width")
    WindowManager.add_window(other)
    WindowManager.set_window(other)
    commands.Commands().run("close")
    assert other.closed is True
    assert WindowManager.current_image is imp, "the image is untouched"

    declined = Frame(commands.FRAME_COMMANDS_TITLE)
    WindowManager.add_window(declined)
    WindowManager.set_window(declined)
    commands.Commands().run("close")
    assert declined.closed is False
    assert WindowManager.current_image is None, "the image went instead"


def test_the_two_title_rules_in_one_tree_disagree_and_this_class_owns_the_second():
    """`StackEditor.getShortTitle` against `ImagePlus.getShortTitle`, on ij1's own example.

    The reference never distinguishes them — every slice of both specimens carries a label,
    so `:272` takes the other branch — which is exactly why the pair is asserted here rather
    than left to a cell.
    """
    imp = ImagePlus("blobs 2.tif", np.zeros((4, 4), np.uint8))
    assert imp.short_title() == "blobs2"
    assert stack_editor._short_title(imp) == "blobs"
    assert stack_editor._title(imp, 7) == "blobs-0007"
    # `:313-314`'s pad-and-slice wraps where a format would not, and the wrap is ij1's.
    assert stack_editor._title(imp, 10000) == "blobs-0000"


# ===========================================================================
# 3. The committed cells, both specimens
# ===========================================================================

def test_the_three_labels_are_the_rows_the_table_names():
    for label, line in LANDED.items():
        row = ROWS[label]
        assert row["outcome"] == row["outcome_a"] == row["outcome_b"] == "OK"
        assert cs.effects()[line - 2]["label"] == label, "the committed line number"
    assert set(LANDED) | {REFILED} == {
        "Close", "Close All", "Stack to Images", "Stack to Hyperstack..."}


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
@pytest.mark.parametrize("label", sorted(LANDED))
def test_the_whole_cell_matches_fijis_own(label, staged):
    """**The ticket**, three rows x two specimens, byte for byte in the reference's order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`, for `tests/test_binner.py`'s reason: the
    `obs` columns carry a before-value that belongs to the precondition.
    """
    recorded = ROWS[label][f"after_{staged}"]
    keys = [key for key, _ in cs.cell_keys(recorded)]
    executer.run(label)
    assert cs.observable(keys) == recorded


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_close_leaves_the_second_window_current_and_takes_the_first_off_the_list(staged):
    """The cell's `nimg=2>1` read as state rather than as a string.

    `WindowManager` is the list ij1's `getIDList` walks, and `img.win` coming back as the
    *second* window's rectangle is what says the closed one is gone rather than merely
    unlisted — `ImagePlus.flush` nulls `win`, so a window still attached would report its
    own frame here.
    """
    assert len(WindowManager.get_id_list()) == 2
    executer.run("Close")
    remaining = WindowManager.get_id_list()
    assert len(remaining) == 1
    assert WindowManager.current_image.title == "second"
    assert WindowManager.get_active_window() is None, "`:403`'s setWindow(null)"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_stack_to_images_opens_seventeen_and_the_source_is_never_flushed(staged):
    """`command-effects.tsv:183`'s `nimg=2>18` from the other end — **and the source survives
    its own close**, which is the consequence of `:250`/`:309` nobody had written down.

    The lock this method takes is released *after* `win.close()`, so the `imp.flush()` the
    close ends in (`ImageWindow.java:462-463`) hits `ImagePlus.java:2488`'s early return and
    the image is never emptied at all. Its window is closed and off the manager's list, and
    the `ImagePlus` still holds the overlay, the ROI and a reference to the closed window —
    in ij1 exactly as here. `File ▸ Close` is the contrast: unlocked, so the same statement
    empties it (see `test_hide_survives_the_flush_and_close_does_not`).
    """
    source = WindowManager.current_image
    assert source.title == "s.tif" and source.stack_size() == 17
    executer.run("Stack to Images")
    titles = [imp.title for imp in WindowManager.images]
    assert titles == ["second"] + [f"A{n}" for n in range(1, 18)]
    assert source not in WindowManager.images
    assert source.win is not None and source.win.closed is True
    assert source.overlay is not None, "the lock made the flush a no-op"
    assert source.locked is False, "StackEditor.java:309 unlocks after the close"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_close_all_empties_the_list_without_asking(staged):
    """`:103`'s `!IJ.macroRunning()` is what keeps the one dialog out of the macro arm, and
    `executer.run` sets that flag — so nothing opens and `close_all` returns True."""
    assert any(imp.changes for imp in WindowManager.images)
    executer.run("Close All")
    assert WindowManager.get_id_list() is None or WindowManager.get_id_list() == []
    assert WindowManager.current_image is None


# ===========================================================================
# 4. The queue, after
# ===========================================================================

def test_the_mechanism_is_gone_from_the_vocabulary_and_so_is_the_one_it_was_refiled_under():
    """`command_survey.MECHANISM_NAMES` and the live refusal tables, in both directions.

    ~~*"one label moved to a new name"*~~ — it did, and
    [#580](https://github.com/aseeber/PyFiji/issues/580) built that name too, so this test
    now asserts **two** retirements. The pair is worth keeping together: #501 paid
    `ij.gui.ImageWindow.close` and freed three of its four labels, the fourth became an
    entry of its own, and that entry lived one ticket. It is the shortest-lived member
    `MECHANISM_NAMES` has had, and this file is where the first half of its life is
    recorded.
    """
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ij.gui.ImageWindow.close" not in declared
    assert "ij.gui.ImageWindow's replacing constructor" not in declared
    refusals = cs.live_refusals()
    for label in list(LANDED) + [REFILED]:
        assert label not in refusals


def test_the_three_rows_are_registered_and_declared_built():
    assert set(commands.MENU_ROWS) >= {"Close", "Close All"}
    assert "Stack to Images" in stack_editor.MENU_ROWS
    for label in LANDED:
        assert executer.is_built(executer.COMMANDS[label][0], label)
    assert not hasattr(stack_editor, "MENU_GAPS"), \
        "the module declares no gap at all now"
    assert "Close" not in commands.MENU_GAPS
    assert "Close All" not in commands.MENU_GAPS


def test_the_sentence_that_once_refused_is_deleted_and_not_merely_unused():
    """~~*"names the constructor and not the close"*~~ — there is no sentence left to name
    anything, and the assertion that replaces it is the stricter one.

    `hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT` was the one constant serving both this
    row's door and `convertHSToStack`'s arm — the invariant #317 set and #501's re-filing
    preserved — and #580 **deleted** it rather than leaving it struck through. A refusal
    constant is read by `executer` and by three sweeps, and a kept-but-unused one stays in
    `claim_audit`'s residue naming a mechanism nothing waits on, which is
    `ij1/image_info.py`'s rule stated from the other side.
    """
    from pyfiji.ij1 import hyper_stack_converter as hsc

    assert REFILED not in executer.MECHANISM_GAPS
    assert not hasattr(hsc, "WINDOW_REPLACEMENT_ABSENT")
    assert not hasattr(hsc, "MENU_GAPS")
    assert hsc.MENU_ROWS[REFILED] == "stacktohs"
    # And the statement it stood in front of is the one that pays it: `:107-131` is a
    # method on both window classes now, and `ij1/` reaches it through the constructor
    # seam rather than through `show()`.
    from pyfiji.ui.image_window import ImageWindow

    assert callable(ImageWindow.replace_previous_window)
    assert "ImageWindow.java:107-131" in (
        ImageWindow.replace_previous_window.__doc__ or "")
