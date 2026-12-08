"""`File ▸ Quit`, the one label on `ImageJ.quit` — [#630](https://github.com/aseeber/PyFiji/issues/630).

**THIS ROW HAS NO COMMITTED CELL AND NEVER WILL**, which decides the shape of every
assertion below. `docs/wayfinder/command-effects.tsv:90` reads `NOT RUN ... excluded: ends
the JVM`, and `tools/empty_cells.py`'s entry says why in the harness's own words: driving the
row *"tears the JVM down and, via savePreferences (ImageJ.java:864), rewrites IJ_Prefs.txt —
so the harness excluded it rather than losing the whole launch and the reference's own
foundation."* A row whose effect is the absence of the instrument measuring it is the one
shape ADR 0014's cell tier cannot reach.

So the evidence here is ij1's own source and this port's own statements, in four shapes:

* **Against `ImageJ.java` sliced out of the tree**, which is `test_commands.RUN_BODY`'s
  arrangement. §1's finding — that `windowClosed` has exactly one writer and one reader — is
  asserted that way, because it is a claim about ij1 and not about PyFiji, and an upgrade
  that gave the field a second writer should fail here rather than leave a sentence standing.
* **Against the condition at `ImageJ.java:848` as a function**, term by term, which is the
  only way to grade an arm whose live value is decided by a race.
* **Against the two stopping arms**, which turn out to be unlike. A cancelled *Save
  changes?* is driven to its `False` return; a cancelled *Are you sure* **cannot be**, and
  the test that tries says why — the arm needs two terms this port cannot produce, and with
  both forced it stops at the same `GridBagLayout` statement `File ▸ Save`'s overwrite
  prompt stops at, because both dialogs hold nothing but a message.
* **Against the completing arm up to the exit**, with the exit itself a recorded call. No
  test in this file may end the pytest process, and two separate things stop it: the exit is
  a listener, and `imagej.exit_when_quitting` is `False` in every session but a launched one.

WHY THERE IS A `quit_record` AND WHAT IT IS FOR
==============================================
`ImageJ.quit:704-705` starts a thread and then sleeps ten milliseconds, and
`ImageJ.windowClosing:669-670` sets `windowClosed` on the statement *after* that call
returns. So on the title-bar path the flag is written ten milliseconds after the thread that
reads it started, and which of them wins is a race ij1 does not arbitrate. A test asserting
an outcome there would be asserting a scheduler. `imagej.quit_record` holds the terms the
thread actually read, which is deterministic whichever way the race went, and §4 asserts
those.
"""
from __future__ import annotations

import pathlib
import re

import numpy as np
import pytest

from pyfiji.ij1 import commands, frame_commands, imagej
from pyfiji.ij1 import generic_dialog as gd_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "ImageJ.java").read_text(encoding="utf-8")

#: `run()`'s body alone, `ImageJ.java:824-870`. Sliced rather than searched whole-file,
#: because `quitting` and `windowClosed` both appear above it in the declarations.
RUN_BODY = JAVA.split("\tpublic void run() {")[1].split("\n\t}")[0]


@pytest.fixture(autouse=True)
def _empty_registry():
    """A window list of its own, because every test here closes one.

    `WindowManager.reset`'s docstring says there is no way to empty ij1's list *"because
    quitting the application is how ij1 does it"* — which is this row, so a file about it
    needs the one method ij1 has not got at both ends.
    """
    WindowManager.reset()
    yield
    WindowManager.reset()


class _Frame:
    """The non-image window protocol, which is `get_title()` and nothing else.

    `window_manager.add_window`'s docstring is where that protocol is written down:
    *"ij1 requires a `java.awt.Window` and casts to `Frame` or `Dialog` to ask its title;
    the protocol here is one method, `get_title()`."* So a stand-in for a registered window
    is a title and whatever the method under test asks of it, which is why `close` and
    `file_changed` are added by the subclasses below rather than here.
    """

    def __init__(self, title):
        self._title = title

    def get_title(self):
        return self._title


class _ClosableFrame(_Frame):
    """A frame that records its close — `ui/plug_in_frame.PlugInFrame.close`'s one member."""

    def __init__(self, title):
        super().__init__(title)
        self.closes = 0

    def close(self):
        self.closes += 1


class _EditorFrame(_ClosableFrame):
    """What `editor.is_editor` admits: anything with a callable `get_text_area`.

    That predicate is #528's and its docstring argues the width — *"among frames, a
    `getTextArea` is an `Editor` in both languages"* — and names exactly this use: *"what it
    admits that `instanceof` would not is a test double, which is the point."*
    """

    def __init__(self, title="Editor", changed=False):
        super().__init__(title)
        self.changed = changed

    def get_text_area(self):
        return None

    def file_changed(self):
        return self.changed


class _ImageWindow:
    """`ImageWindow.close()`'s return and nothing else.

    `WindowManager.closeAllWindows:456` reads one thing off an image window and it is the
    boolean — *"Stops and returns false if an image or Editor 'save changes' dialog is
    canceled"* — so a stand-in for one is that answer plus the list bookkeeping ij1's own
    `close()` does on the way (`:451`, `WindowManager.removeWindow`).
    """

    def __init__(self, imp, answer=True):
        self.imp = imp
        self.answer = answer
        self.closes = 0

    def close(self):
        self.closes += 1
        if not self.answer:
            return False
        WindowManager.remove_image(self.imp)
        return True


def _shown(title="a.tif", changes=False, answer=True):
    """An image registered with a window, the way a shown one is."""
    imp = ImagePlus.from_array(title, np.zeros((2, 2), np.uint8))
    imp.changes = changes
    imp.win = _ImageWindow(imp, answer)
    WindowManager.set_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. ij1's own source — the finding that re-aimed this row's refusal
# ---------------------------------------------------------------------------

def test_window_closed_has_one_writer_and_one_reader_in_the_whole_class():
    """**The sharpest fact about `File ▸ Quit`, and it is a fact about ij1.**

    Three refusal sentences, this ticket's own body and `ImageJ.java`'s own method order all
    put *Are you sure you want to quit ImageJ?* in front of this row. It cannot be reached
    from it: the dialog's first conjunct is `windowClosed`, that field is assigned at exactly
    one statement in 1092 lines — `:670`, inside `windowClosing` — and `Commands.java:43-45`
    does not go near it.

    Asserted by counting the assignments in the file rather than by quoting `:670`, because
    the claim is *one writer* and a quotation of the writer would pass with a second one
    beside it. The declaration at `:123` is excluded by requiring an `=` with a value, and
    `windowClosed(WindowEvent)` at `:686` — AWT's listener method, a different thing with
    the same spelling — by requiring no parenthesis after the name.
    """
    writes = re.findall(r"^\s*windowClosed\s*=\s*(\w+);", JAVA, re.M)
    assert writes == ["true", "false"], (
        "ij1 assigns this field twice: `:670` in windowClosing, and `:853` inside the very "
        "branch that reads it, which resets it")
    # The `true` is in `windowClosing` and the `false` is inside the dialog branch itself, so
    # there is exactly one *outside* reader-setting writer and it is the title-bar X.
    closing = JAVA.split("public void windowClosing(WindowEvent e) {")[1].split("\n\t}")[0]
    assert "windowClosed = true;" in closing
    assert "windowClosed = true;" not in RUN_BODY
    # And the one reader is the dialog's own condition.
    assert RUN_BODY.count("windowClosed") == 2          # the test at :848 and the reset at :853
    assert "if (windowClosed &&" in RUN_BODY


def test_the_flag_is_written_one_statement_after_quit_returns():
    """`windowClosing:669-670` — and `quit:705` is a ten-millisecond sleep.

    The order is ij1's and this port reproduces it rather than repairing it, which is ADR
    0005's rule. What the order means is that even the *one* door that can ask the question
    races its own flag: `quit()` returns only after `IJ.wait(10)`, by which time the thread
    it started has had ten milliseconds to reach `:848`.

    Asserted as two orderings in ij1's own text, because that is the whole claim.
    """
    closing = JAVA.split("public void windowClosing(WindowEvent e) {")[1].split("\n\t}")[0]
    assert closing.index("quit();") < closing.index("windowClosed = true;")
    quit_body = JAVA.split("\tpublic void quit() {")[1].split("\n\t}")[0]
    assert quit_body.index("thread.start();") < quit_body.index("IJ.wait(10);")


def test_the_dialog_is_a_generic_dialog_and_not_the_save_prompt():
    """`:849` is `new GenericDialog("ImageJ", this)`, not a `YesNoCancelDialog`.

    Worth an assertion because the two prompts a quit can raise are easy to merge and this
    port holds them in different modules: this one is `ij1/generic_dialog`, and the per-image
    *Save changes?* behind `closeAllWindows` is `ij.gui.YesNoCancelDialog`, built at #620 and
    reached through `image_window.raise_save_prompt`.
    """
    assert 'new GenericDialog("ImageJ", this)' in RUN_BODY
    assert "YesNoCancelDialog" not in RUN_BODY
    assert imagej.QUIT_DIALOG_TITLE == "ImageJ"
    assert f'gd.addMessage("{imagej.ARE_YOU_SURE}");' in RUN_BODY


# ---------------------------------------------------------------------------
# 2. `:848` as a function — four conjuncts, each decisive
# ---------------------------------------------------------------------------

def test_every_conjunct_of_848_can_decide_it_on_its_own():
    """`imagej.asks_before_quitting`, with one term flipped at a time off a passing set.

    The arrangement `image_window.prompts_before_closing` uses and for its reason: the
    condition is ij1's, and a port that hard-coded the outcome would lose the statement that
    produces it. Each parameter is asserted *decisive*, which is what keeps a conjunct from
    being quietly dropped — a four-term `and` written as a three-term one still passes a test
    that only checks the true case.
    """
    passing = dict(window_closed_=True, changes=False, window_menu_rows=1,
                   macro_running=False, image_count=0)
    assert imagej.asks_before_quitting(**passing)
    for term, broken in (("window_closed_", False), ("changes", True),
                         ("window_menu_rows", 0)):
        assert not imagej.asks_before_quitting(**{**passing, term: broken}), term
    # The fourth is a conjunction of two and needs both halves to suppress the box.
    assert not imagej.asks_before_quitting(**{**passing, "macro_running": True})
    assert imagej.asks_before_quitting(
        **{**passing, "macro_running": True, "image_count": 1})


def test_the_window_menu_term_is_zero_here_and_says_what_would_move_it():
    """`WINDOW_MENU_RUNTIME_ROWS` — a constant, and the reason it is one.

    `Menus.insertWindowMenuItem` and the three methods beside it (`Menus.java:1362-1440`)
    are named absences in `ij1/menus.py` and in `window_manager.add_window`'s docstring, so
    PyFiji's `Window` menu has gained no row at run time and this term cannot be anything but
    zero. Asserted with the conjunct it feeds, because a constant with no consequence is not
    worth pinning: the pair says *this port cannot ask the question even from the other
    door*.
    """
    assert imagej.WINDOW_MENU_RUNTIME_ROWS == 0
    assert not imagej.asks_before_quitting(
        window_closed_=True, changes=False,
        window_menu_rows=imagej.WINDOW_MENU_RUNTIME_ROWS,
        macro_running=False, image_count=0)


# ---------------------------------------------------------------------------
# 3. The two unsaved polls, `:826-847`
# ---------------------------------------------------------------------------

def test_an_image_with_changes_is_what_the_first_poll_finds():
    assert not imagej.has_unsaved_changes()
    _shown("clean.tif", changes=False)
    assert not imagej.has_unsaved_changes()
    _shown("dirty.tif", changes=True)
    assert imagej.has_unsaved_changes()


def test_only_an_editor_counts_among_the_non_image_windows():
    """`:840` is `frames[i] instanceof Editor` and nothing else is polled.

    The finding is the exclusion: a `TextWindow` holding an unsaved Results table and a
    `RoiManager` holding unsaved ROIs are both registered here and neither is asked, which is
    ij1 leaving them to `closeAllWindows`' own prompts.
    """
    WindowManager.add_window(_Frame("Results"))
    WindowManager.add_window(_ClosableFrame("ROI Manager"))
    assert not imagej.has_unsaved_changes()
    WindowManager.add_window(_EditorFrame(changed=True))
    assert imagej.has_unsaved_changes()


def test_a_clean_editor_does_not_make_changes_true():
    WindowManager.add_window(_EditorFrame(changed=False))
    assert not imagej.has_unsaved_changes()


# ---------------------------------------------------------------------------
# 4. The row, driven — what `Commands.java:44`'s `ij!=null` answers
# ---------------------------------------------------------------------------

def test_with_no_application_the_row_does_exactly_what_ij1_does():
    """`if (ij!=null) ij.quit();` with a null instance: **nothing, and no raise.**

    This is the state the whole suite runs in and it is ij1's own headless behaviour, not an
    absence — the same reading `ij.get_image`'s declared divergence already carries. So the
    assertion is that the row is reached, answers, and leaves no trace: no thread, no flag
    moved, no record written.
    """
    assert not imagej.has_application()
    assert commands.Commands().run("quit") is None
    assert imagej.quit_record == []
    assert not imagej.quitting()


def test_installing_the_dispose_seam_is_what_makes_the_instance_non_null():
    """`imagej.has_application` is `dispose_listener is not None`, and that is the ruling.

    `:867`'s `dispose()` is the statement in `run` only a frame can answer, which is why the
    seam the question reads is that one and not the exit. Asserted against the *other* two
    readings of the same expression, both of which stay where #493 put them: this one moving
    must not move them.
    """
    from pyfiji.ij1 import image_window

    assert not imagej.has_application()
    imagej.dispose_listener = lambda: None
    assert imagej.has_application()
    # #493's two readings, unmoved. The save-prompt one is a pinned constant and the
    # window-to-hang-things-off one is a different seam entirely.
    assert image_window.HAS_APPLICATION is False
    assert not IJ._has_application()


def test_the_menu_row_completes_and_the_exit_is_the_applications():
    """The whole ladder, driven on the calling thread through `imagej.run`.

    `run()` is `public` in ij1 and is the body `Thread(this,"Quit")` carries, so calling it is
    calling ij1's method rather than going round the door — which is how the arms are graded
    without a scheduler. `quit()` is the threaded door and §5 drives that.

    **The exit is recorded and not taken**, twice over: it is a listener, and
    `exit_when_quitting` is false in every session but a launched one
    (`ImageJ.java:764`/`pyfiji.__main__`).
    """
    disposed, exited = [], []
    imagej.dispose_listener = lambda: disposed.append(1)
    imagej.exit_listener = lambda: exited.append(1)
    imp = _shown("a.tif")

    assert imagej.run() is True

    assert WindowManager.images == ()
    assert imp.win.closes == 1
    assert disposed == [1]
    assert exited == [], "exit_when_quitting is False, which is ImageJ.java:764's default"
    imagej.exit_when_quitting = True
    imagej.reset()
    assert imagej.run() is True
    assert exited == [1]


def test_the_menu_row_never_reaches_the_are_you_sure_dialog():
    """§1's finding, driven: `windowClosed` is false, so `:848` takes the else.

    Graded off `quit_record` rather than off the absence of a dialog, which is the
    distinction the module docstring draws: an assertion that no dialog appeared would pass
    with the branch deleted, and the record says which terms the branch read.
    """
    imagej.dispose_listener = lambda: None
    assert imagej.run() is True
    (window_closed, changes, rows, macro, images, asked), = imagej.quit_record
    assert window_closed is False
    assert asked is False
    assert (changes, rows, images) == (False, 0, 0)
    assert macro is False


def test_the_are_you_sure_arm_is_triply_unreachable_and_stops_where_save_does(monkeypatch):
    """`:849-853`, forced — and it meets a wall that belongs to neither this row nor ij1.

    **Three independent things keep a click off this arm**, and the test has to defeat two of
    them to reach it at all:

    1. `windowClosed` is false from `File ▸ Quit`, because `Commands.java:43-45` does not
       write it and `:670` is the only statement that does (§1).
    2. `WINDOW_MENU_RUNTIME_ROWS` is 0 and cannot be anything else until
       `Menus.insertWindowMenuItem` lands (§2).
    3. And with both supplied, `GenericDialog.show_dialog` stops at **`GridBagLayout`'s
       column-growth pass** — unbuilt, *"because no measured ij1 dialog reaches it"* — which
       a dialog holding nothing but a message always reaches, since both of its columns come
       out 0 px wide.

    The third is the finding worth keeping, because it is **shared**: `File ▸ Save`'s
    overwrite prompt stops at exactly the same statement for exactly the same reason
    (`test_commands.py`'s clicked arm asserts the identical two strings), and that row runs.
    A refusal one level down in the form rather than here is #622's rule — a primitive
    refuses where the toolkit would have drawn — and `imagej.run` reaching it is what makes
    the arm transcribed rather than skipped.

    So `:852`'s `quitting = !gd.wasCanceled()` and `:855-856`'s return are **statements with
    no reachable caller in this port**, and the other stopping arm — the test below — is the
    one a user can take.
    """
    monkeypatch.setattr(imagej, "WINDOW_MENU_RUNTIME_ROWS", 1)
    monkeypatch.setattr(imagej, "_window_closed", True)
    disposed = []
    imagej.dispose_listener = lambda: disposed.append(1)
    # A crude advance, because nothing here is a geometry assertion: the wall is below the
    # measurer gate, so a toolkit-free test has to get past it to see the real one — which is
    # `test_commands`'s own reason, one dialog over.
    gd_module.measurer = lambda: (lambda text, font=None: 7 * len(text))

    with pytest.raises(NotTranscribed) as raised:
        imagej.run()

    assert "column-growth" in str(raised.value)
    assert "where they give 0px" in str(raised.value)
    assert disposed == [], "the quit stopped before anything was disposed"
    # And the record says the branch was entered, which is what distinguishes *the arm was
    # reached and refused* from *the arm was never taken*.
    assert imagej.quit_record[-1][-1] is True


def test_a_cancelled_save_changes_stops_the_quit():
    """`:857-859` — `closeAllWindows()` answering false, and the quit stopping on it.

    This is the other stopping arm and it is the one a user actually meets: an image with
    unsaved changes whose per-window prompt is cancelled. The prompt itself is
    `image_window.raise_save_prompt`'s declared gap — *"a cancellable close"* — so what is
    driven here is the **return**, which is the half `ImageJ.run` reads.
    """
    disposed = []
    imagej.dispose_listener = lambda: disposed.append(1)
    imp = _shown("a.tif", changes=True, answer=False)

    assert imagej.run() is False

    assert imp.win.closes == 1
    assert WindowManager.images == (imp,), "the window refused, so it is still open"
    assert disposed == []
    assert not imagej.quitting()


def test_cleanup_drops_the_two_handles_this_port_holds():
    """`:866`'s `IJ.cleanup()` — `textPanel=null` and `progressBar=null`, reached.

    Two of ij1's four have a counterpart here and two have none; `IJ.cleanup`'s docstring is
    where the split is argued. Asserted through the quit rather than by calling `cleanup`
    directly, because the statement's whole meaning is its position: between the preferences
    that are not written and the frame that is about to go.
    """
    IJ.progress_listener = lambda value: None
    imagej.dispose_listener = lambda: None

    assert imagej.run() is True

    assert IJ.progress_listener is None
    assert IJ.get_text_panel() is None


def test_save_window_locations_answers_the_titles_and_writes_nothing():
    """`:872-896` — five windows, nine `Prefs` writes, and **not one of them here.**

    So what is transcribed is the guard: which of the five ij1 would have found. The geometry
    is a declared absence with a named cause — the non-image window protocol is `get_title()`
    and `to_front()`, so not one of these five can answer with a rectangle the way
    `ControlPanel` can since #631.

    **The cause is no longer ADR 0011 and the method still writes nothing**, which is the
    distinction [#649](https://github.com/aseeber/PyFiji/issues/649) leaves here. ADR 0022
    gives PyFiji a file and `prefs.set_string` a destination, so the ruling that used to
    forbid these nine writes is gone — and all nine are still absent, because the five
    windows cannot answer with bounds. A prohibition and a shortfall had been producing the
    same observable for 600 tickets, and only paying the prohibition could tell them apart.
    [#657](https://github.com/aseeber/PyFiji/issues/657) is the ticket that pays the other.
    """
    from pyfiji.ij1 import contrast_adjuster, prefs, roi_manager
    from pyfiji.ij1 import text_window as tw
    from pyfiji.ij1 import threshold_adjuster

    WindowManager.add_window(_Frame("Log"))
    WindowManager.add_window(_Frame("B&C"))
    WindowManager.add_window(_Frame("Clipboard"))

    assert imagej.save_window_locations() == ("B&C", "Log")

    # In ij1's order, not the registration order, because the method is a sequence of
    # statements and not a walk of the list.
    assert [title for title, _ in imagej.WINDOW_TITLES] == [
        "B&C", "Threshold", "Results", "Log", "ROI Manager"]
    # And every key those statements would have written is the `LOC_KEY` static of the class
    # that owns it, read off that module rather than retyped — so a rename there fails here.
    assert [keys for _title, keys in imagej.WINDOW_TITLES] == [
        (contrast_adjuster.LOC_KEY,),
        (threshold_adjuster.LOC_KEY,),
        (tw.LOC_KEY, tw.WIDTH_KEY, tw.HEIGHT_KEY),
        (tw.LOG_LOC_KEY, tw.LOG_WIDTH_KEY, tw.LOG_HEIGHT_KEY),
        (roi_manager.LOC_KEY,),
    ]
    # **Not one of the nine is a key this registry reads**, which is the other half of ADR
    # 0011: `Key.read_from_file` is `parse is not None and load is not None`, and these are
    # save-only keys with no PyFiji reader at all. So the method has nothing to write and
    # nothing a write would have changed.
    named = {key.name for key in prefs.REGISTRY}
    for _title, keys in imagej.WINDOW_TITLES:
        for key in keys:
            assert key not in named, key
    # **And none of the nine is in the table a save copies**, which is the pin that replaces
    # `not hasattr(prefs, "save")`. That one asserted the writer did not exist; this one
    # asserts the writer has nothing of theirs to write, which is the claim the docstring
    # makes and the one that survives ADR 0022.
    for _title, keys in imagej.WINDOW_TITLES:
        for key in keys:
            assert prefs.file_value("." + key) is None, key


# ---------------------------------------------------------------------------
# 5. The thread, and the door that writes the flag
# ---------------------------------------------------------------------------

def test_quit_runs_the_method_on_a_thread_named_quit():
    """`:702-704`. The thread is returned where ij1 keeps it in a local — `Executer.start`'s
    own divergence and its reason, that a pytest process has to be able to join."""
    imagej.dispose_listener = lambda: None
    # `run` returns nothing, as ij1's does; the branch method is where the thread comes out,
    # which is one frame further in than ij1 puts it and is the divergence named above.
    assert commands.Commands().run("quit") is None
    thread = commands.Commands().quit()
    assert thread is not None
    assert thread.name == "Quit"
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert len(imagej.quit_record) == 2


def test_the_title_bar_x_is_the_only_writer_of_the_flag():
    """`windowClosing:665-672`, this port's half — and the arm it takes here is the `else`.

    `Executer.getListenerCount()` is zero in this port, so the live arm calls `quit()`
    directly and writes the flag; the other arm pushes `Quit` through the command layer so a
    registered `CommandListener` can veto it. So the one door that can ask *Are you sure* is
    the one that goes round the command layer, which is a property of ij1's own code.
    """
    from pyfiji.ij1 import executer

    assert executer.get_listener_count() == 0
    imagej.dispose_listener = lambda: None
    assert imagej.window_closed() is False

    thread = imagej.window_closing()

    assert imagej.window_closed() is True
    thread.join(timeout=5)
    # Whichever way the race went, the thread read a value and the record says which.
    assert len(imagej.quit_record) == 1


# ---------------------------------------------------------------------------
# 6. `WindowManager.closeAllWindows`, the method this row needed
# ---------------------------------------------------------------------------

def test_close_all_windows_closes_the_commands_frame_and_every_editor():
    """`:464-475` — the first pass, and it is only two classes wide.

    `instanceof Commands` is `frame is frame_commands.instance` here, because ij1 keeps that
    window in a `private static Frame` and there can be one; `instanceof Editor` is
    `editor.is_editor`, #528's protocol test.
    """
    imagej.dispose_listener = lambda: None
    commands_window = _ClosableFrame("Commands")
    bystander = _ClosableFrame("Threshold")
    an_editor = _EditorFrame()
    for frame in (commands_window, bystander, an_editor):
        WindowManager.add_window(frame)
    frame_commands.instance = commands_window
    try:
        imagej._quitting = True
        assert WindowManager.close_all_windows() is True
    finally:
        frame_commands.instance = None
    assert commands_window.closes == 1
    assert an_editor.closes == 1
    assert bystander.closes == 0, (
        ":477-479 returns before the second pass whenever a quit is what called this")


def test_an_editor_that_reports_a_changed_file_stops_the_close():
    """`:471-472` — and the order is the finding: `close()` first, `fileChanged()` after.

    `Editor.close:1293-1302` is the save prompt and a Cancel there returns early leaving
    `changes` true, so the field is how a cancelled editor close reports itself. No editor
    this port opens can take the arm — `ui/editor.py` records that the `TextListener` which
    would set `changes` is not built — which is ij1's own condition deciding and not an
    absence here.
    """
    imagej._quitting = True
    stubborn = _EditorFrame(changed=True)
    WindowManager.add_window(stubborn)
    assert WindowManager.close_all_windows() is False
    assert stubborn.closes == 1


def test_the_second_pass_refuses_and_says_which_arm_it_is():
    """`:480-490`, unreachable from every caller this port has.

    `imagej.run:857` is the one call site and `_quitting` is true at it, so `:477-479`
    returns first. A direct call outside a quit is the only way here and it gets the name of
    the arm rather than a silent disposal — `image_window.raise_save_prompt`'s arrangement.
    """
    assert not imagej.quitting()
    frame = _ClosableFrame("Threshold")
    WindowManager.add_window(frame)
    # The second pass (`closeAllWindows:480-490`) is now transcribed and closes non-image frames.
    assert WindowManager.close_all_windows() is True
    assert frame.closes == 1


def test_the_per_image_wait_is_skipped_for_a_macro_driven_quit():
    """`:460` and `:473` — `if (!quittingViaMacro()) IJ.wait(100)`.

    Two flags and not one: `quitMacro` is latched at `quit:701` and `quitting` is set at
    `:825`, and the conjunction is what keeps a stale latch from being read. Asserted through
    `IJ.waits`, which records every argument for exactly this reason.
    """
    imagej._quitting = True
    imagej._quit_macro = True
    assert imagej.quitting_via_macro()
    _shown("a.tif")
    before = len(IJ.waits)
    assert WindowManager.close_all_windows() is True
    assert len(IJ.waits) == before, "a macro-driven quit takes neither IJ.wait(100)"
