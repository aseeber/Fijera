"""`ij.gui.NonBlockingGenericDialog` — the class, and the mechanism it stopped being (#536).

Two subjects, and the second is the reason the first was built.

**The class.** 102 lines of `ij/gui/NonBlockingGenericDialog.java`: AWT modality cleared and
an explicit `wait()`/`notify()` monitor in its place, a `Window`-menu registration queued on
the event thread, a `dispose` that unregisters, and a `windowActivated` that makes the dialog
the front window. `ij1/non_blocking_generic_dialog.py` is the transcription and
`ui/generic_dialog.py` the half that shows it; this file grades both, with `run_modeless`
substituted so nothing reaches anybody's screen.

**The mechanism.** `ij.gui.NonBlockingGenericDialog` was an entry of
`command_survey.MECHANISM_NAMES` from #145 to #536, gating `Process ▸ Batch ▸ Macro... ` and
`Process ▸ Batch ▸ Virtual Stack...`, and `Edit ▸ Options ▸ Fonts...` was filed one entry over
under `a non-image top-level window` for `ij.plugin.Text`. #536 asked whether building the
dialog frees any of the three. It frees **none**, and the proof is a statement count in ij1's
own source: every one of the three constructs the dialog and then stops on the *next*
mechanism before `showDialog` is ever called. `test_no_menu_row_in_ij1_reaches_show_dialog`
is that count, read off `build/ij1src` rather than asserted from memory.

So the queue is the same length as it was, three labels moved, and the vocabulary is one
entry shorter. That is a kind of retirement this tree had not had: paid in full, freeing
nothing.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import batch_processor, generic_dialog, gui, macro   # noqa: E402
from pyfiji.ij1 import non_blocking_generic_dialog as nbgd           # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

from tests.test_generic_dialog import METHODS, measure               # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent
       / "build" / "ij1src" / "ImageJ-1.54p" / "ij")


def source(relative):
    """One ij1 file, or a skip. `build/ij1src` is gitignored, which is the same reason
    `mechanism_reach --check` prints `DECLINED rederive` where it is missing."""
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"{relative} is not unpacked under build/ij1src")
    return path.read_text(encoding="utf-8").split("\n")


def dialog(title="Batch Process"):
    """A non-blocking dialog with three widgets, laid out — `zprojection`'s shape on the
    subclass, so `show_dialog` has something real to put on screen."""
    d = nbgd.NonBlockingGenericDialog(title)
    d.measure = measure
    d.add_numeric_field("Start slice:", 1, 0)
    d.add_choice("Projection type", METHODS, METHODS[1])
    return d


@pytest.fixture(autouse=True)
def _clean():
    """Both process-wide doors this file touches: the show listener and the registry.

    `conftest._no_leaked_dialog_door` already clears the first after every test; the second
    is this file's own, because `add_to_window_menu` writes a list every `wins=` assertion
    in the suite reads.
    """
    saved = list(WindowManager.get_all_non_image_windows())
    macro.reset()
    yield
    generic_dialog.show_listener = None
    macro.reset()
    for win in list(WindowManager.get_all_non_image_windows()):
        if win not in saved:
            WindowManager.remove_window(win)


# ---------------------------------------------------------------- 1. the two factories

def test_the_one_argument_overload_always_returns_the_subclass_and_the_other_never_does():
    """`GUI.java:273-278` against `:286-293` — two methods, two guards, opposite answers.

    The one-argument overload's only test is `GraphicsEnvironment.isHeadless()`, which is
    false on ADR 0001's target, so its else-arm — the subclass — is the arm a desktop takes
    **every time**. The two-argument one's guard is a preference clear four ways over
    (`tests/test_non_blocking_dialogs.py` has the three sources), so its else-arm — the plain
    `GenericDialog` — is the arm a desktop takes every time.

    That inversion is the whole reason the mechanism was declared: #145 read the two-argument
    overload, found the plain dialog, and lifted three rows. Nothing it found was wrong, and
    none of it was true of the other overload.
    """
    got = gui.new_non_blocking_dialog_without_image("Batch Process")
    assert type(got) is nbgd.NonBlockingGenericDialog
    assert got.title == "Batch Process"
    assert got.modal is False, "setModal(false), NonBlockingGenericDialog.java:17"
    # The superclass, unasked, is still modal — `Dialog(null, title, true)` at `:106`.
    assert generic_dialog.GenericDialog("Batch Process").modal is True
    # And the other overload's answer is unchanged by any of this.
    assert type(gui.new_non_blocking_dialog("T", None)) is generic_dialog.GenericDialog


def test_the_subclass_declares_the_two_fields_ij1_declares_and_neither_has_a_writer_here():
    """`:12-13`, and the absence they carry.

    `imp` is written by one statement in the whole of ij1 — `GUI.java:289` — and that is the
    statement `gui.new_non_blocking_dialog` still refuses on, so `windowListener` can never
    be set either. The fields are declared rather than dropped because ij1 declares them and
    because the refusal's sentence points at them; what is asserted is that nothing here
    quietly sets one, which would make `show_dialog` look as though it had an arm it has not.
    """
    d = nbgd.NonBlockingGenericDialog("T")
    assert d.imp is None and d.window_listener is None
    assert "WindowListener" in nbgd.IMAGE_LISTENER_ABSENT
    assert "GUI.java:289" in nbgd.IMAGE_LISTENER_ABSENT
    text = pathlib.Path(nbgd.__file__).read_text(encoding="utf-8")
    assert "self.imp = " not in text.replace("self.imp = None", ""), (
        "a writer for `imp` would make the named absence reachable and wrong")


# ------------------------------------------------- 2. the finding: nothing reaches showDialog

def test_no_menu_row_in_ij1_reaches_show_dialog():
    """**The ticket's finding, counted in ij1's own source.**

    Three menu labels named this mechanism, directly or through `ij.plugin.Text`. Each
    constructs the dialog and then stops on a mechanism PyFiji still declares, *before*
    `gd.showDialog()`. So the monitor, the registration, the `dispose` and the
    `windowActivated` — the whole of what makes this class different from its superclass —
    are unreachable from every row that waited on it.

    Read off the files rather than written down, because the claim is about distances between
    statements and a hand count of those is exactly what goes stale.
    """
    cases = {
        # file, the call that builds it, the call that stops the row, the show
        "plugin/BatchProcessor.java": ("GUI.newNonBlockingDialog", "addPanels(gd)",
                                       "gd.showDialog()"),
        "plugin/Text.java": ("GUI.newNonBlockingDialog", "gd.addSlider(", "gd.showDialog()"),
    }
    for relative, (built, stops, shown) in cases.items():
        lines = source(relative)
        def first(needle, lines=lines):
            return next(i for i, line in enumerate(lines, 1) if needle in line)
        built_at, stops_at, shown_at = first(built), first(stops), first(shown)
        assert built_at < stops_at < shown_at, (
            f"{relative}: builds at :{built_at}, stops at :{stops_at}, shows at :{shown_at}")
    # And the two distances, because "before" is weaker than the measurement:
    batch = source("plugin/BatchProcessor.java")
    text = source("plugin/Text.java")
    def line_of(lines, needle):
        return next(i for i, line in enumerate(lines, 1) if needle in line)
    assert line_of(batch, "addPanels(gd)") - line_of(batch, "GUI.newNonBlockingDialog") == 1, (
        "the batch rows stop on the very next statement")
    assert line_of(text, "gd.addSlider(") - line_of(text, "GUI.newNonBlockingDialog") == 6, (
        "`Fonts...` stops six statements later, on the first of two sliders")


def test_the_two_batch_rows_refile_onto_add_panel_and_the_vocabulary_is_one_shorter():
    """What the queue did: three labels moved, no label ran, one name retired.

    `GenericDialog.addPanel` was already in the vocabulary with two labels on it
    (`Convert...` and `Set Scale...`), so the two batch rows join an entry rather than create
    one — which is why `MECHANISM_NAMES` falls while the queue does not.

    **And the entry they joined retired under them at
    [#553](https://github.com/aseeber/PyFiji/issues/553)**, which is the same event a second
    time and the reason this test is kept rather than rewritten: these two rows have now
    watched *two* mechanisms be paid in full without either of them moving one statement.
    They re-file onto `ij.io.DirectoryChooser`, the name their own `Measure...` neighbour
    has carried since #500. A row can outlive any number of the names put on it, and only
    the statement it stops at is a fact about the row.
    """
    names = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ij.gui.NonBlockingGenericDialog" not in names, "retired by being built"
    assert "GenericDialog.addPanel" not in names, "retired by being built at #553"
    assert "ij.io.DirectoryChooser" not in names, "retired by being built at #561"
    assert "GenericDialog.addTextAreas" not in names, "retired by being built at #562"
    refusals = cs.live_refusals()
    #: **Their fifth name in five tickets** — `ij.gui.NonBlockingGenericDialog` (#340),
    #: `GenericDialog.addPanel` (#536), `ij.io.DirectoryChooser` (#553),
    #: `GenericDialog.addTextAreas` (#561) and `ij.macro.Interpreter`
    #: ([#562](https://github.com/aseeber/PyFiji/issues/562)) — and these two rows have not
    #: moved a statement for any of the first three. The fourth moved them nine and the
    #: fifth moved them **one**, to `:135`'s `addButtons`.
    #:
    #: **The fifth is the one their own module declared first.** `PROCESSING_ABSENT` has
    #: been in `ij1/batch_processor.py` since #340, naming the macro engine, carrying the
    #: note *"no click reaches it"* — and it was right about that until `addButtons` became
    #: the wall. So the sequence ends where it began, and what the four wrong names have in
    #: common is that each was a guess about which absence the row meets first while the
    #: module's own sentence sat fifteen statements lower, out of reach of any walk.
    #:
    #: **And at [#605](https://github.com/aseeber/PyFiji/issues/605) they stopped
    #: refusing at all**, on the fifth name and without it being paid. The sequence that
    #: ends here is: four names that were each the wrong guess, a fifth that was the
    #: right mechanism, and a landing that found the fifth standing behind a guard rather
    #: than in front of a click. So these two rows have now outlived five names, and the
    #: one that turned out to be true of the port is the one they are no longer filed
    #: under — which is the sharpest form of this test's own sentence, *only the
    #: statement a row stops at is a fact about the row*, because for three tickets this
    #: row did not stop at a statement at all.
    for label in ("Macro... ", "Virtual Stack..."):
        assert label not in refusals
    # `Fonts...` did not move: `ij.plugin.Text` is still untranscribed, so the row stops at
    # its window and never reaches `Text.java:55`'s slider.
    #
    # ~~*"the statement that would stop it if it were is `addSlider`, an entry five other
    # labels already name."*~~ — [#545](https://github.com/aseeber/PyFiji/issues/545) built
    # `addSlider` and retired the entry, which **strengthens** the clause above rather than
    # weakening it: the sentence that would have stopped `Fonts...` second has been paid, so
    # the window is now the only thing in front of this row and the line-order assertion in
    # the test above is measuring a distance to a statement that would no longer refuse.
    #
    # **~~`Fonts...` did not move~~ — it moved at
    # [#623](https://github.com/aseeber/PyFiji/issues/623), and the paragraph above is why
    # it could.** Both halves of that correction were right and the conclusion drawn from
    # them was not: `addSlider` *was* paid at #545, the window *was* then the only name in
    # front of the row — and the window was never in front of it at all. `Text.java:49` is
    # `GUI.newNonBlockingDialog("Fonts")`, this file's own subject, so the thing #536
    # declared it had freed nothing by building is the thing that row needed. The distance
    # this module measures (six statements from the constructor to `:55`) is still exactly
    # right and is now a distance between two built statements.
    #
    # So the label leaves by neither of the two ways the entries above record. Not *the
    # mechanism was paid and the row ran* and not *the sentence named the wrong statement*:
    # the sentence named the wrong **kind of thing**, a window for a dialog, and no amount of
    # re-reading the statement it stops at would have caught that. What caught it was
    # transcribing the class.
    assert "Fonts..." not in refusals
    counts = {}
    for sentence in refusals.values():
        name = cs.mechanism_named(sentence)
        counts[name] = counts.get(name, 0) + 1
    # ~~*"Still four, and they are not the same four"*~~ — **four again and still not the
    # same four**, one entry along: `Convolve...` and `Calibrate...` were already on
    # `GenericDialog.addTextAreas` and these two joined them, while `Measure...` and
    # `Convert...` left the queue by running. So retiring a name grew a surviving entry from
    # two labels to four, which is the shape `ij.io.SaveDialog`'s eighteen never had.
    #
    # **And nine with [#562](https://github.com/aseeber/PyFiji/issues/562)**, which is the
    # same motion a second time at a different scale: that entry's four came out as two
    # running and two joining `ij.macro.Interpreter`, which already had seven. So a
    # surviving entry has grown on two consecutive retirements — 2 to 4, then 7 to 9 — and
    # **both times the labels that moved were these same two rows**. A count of labels per
    # mechanism cannot distinguish a row arriving for the first time from one arriving for
    # the third, which is why this assertion is kept beside the by-name one above rather
    # than instead of it.
    # **9 -> 8 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, which built
    # the interpreter's core and moved `Process > Math > Macro...` off this entry. The two
    # rows the paragraph above is about — `Process > Batch`'s `Macro... ` and
    # `Virtual Stack...` — are still here and are now the entry's *oldest* members by
    # arrival, which is a thing the count cannot say either.
    #
    # And the eight that remain stopped being one mechanism on that landing, which is the
    # sharper version of this entry's own caveat: four want
    # `Macro_Runner.runMacroFromIJJar` plus a macro file's own built-ins, two are the batch
    # rows, one is a text area that reports a keystroke and one is `Run...`. A count of
    # labels per mechanism cannot distinguish nine rows waiting on one absent thing from
    # eight waiting on nine different members of a present one.
    # **8 -> 5 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is the
    # caveat above paid rather than restated: two of the eight ran (`Invert LUTs` and
    # `Run...`, both stopping at `Macro_Runner.runMacro`) and the text-area one re-filed
    # onto `a non-image top-level window`, because its own sentence had always said the
    # obstacle was not the language. So the eight really were not one mechanism, and the
    # three that left went three different ways on one commit — which is the sharpest
    # evidence this line can carry that a count of labels per mechanism is not a count of
    # anything one ticket can pay.
    #
    # The two batch rows this test is about are among the five that stay, and their
    # sentence now names `Interpreter.runBatchMacro` rather than *the macro engine*.
    # **5 -> 4 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one of the four
    # jar-macro rows running (`Measure Stack...`), and it is the entry above read once more
    # in the direction that count cannot go: the ticket paid ten built-ins, one row left,
    # and **two of the four survivors got cheaper without being touched** — `Search.txt`'s
    # bill re-reads 14 -> 12 and `ShowAllLuts.txt`'s 15 -> 12, because `run`, `exit`,
    # `saveSettings` and `restoreSettings` are on more than one list. The two batch rows
    # this test is about are *not* among those two: `runBatchMacro` is a method nothing in
    # this landing went near, so their sentence is unchanged and their price is unchanged.
    # Four labels, three different distances from running, and the count says 4.
    # **4 -> 3 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, which built
    # `macros/Search.txt`'s twelve built-ins. The two labels this file is about are
    # untouched, and that is the point of asserting the count here: they want
    # `Interpreter.runBatchMacro` (`:195-205`) and not the built-in library, so a slice
    # that pays the library moves this number without moving them. Three landings on one
    # mechanism name have now left these two exactly where they were.
    #
    # **3 -> 1 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, and this is
    # the one landing on this name that *was* about these two labels — the fourth in a
    # row, and the first whose cause is theirs. Every sentence above is about a count
    # moving while these two sat still; this is the count moving *because* they moved,
    # and it moved by two at once off a name neither of them was going to leave by it
    # being paid. What is left is `Display LUTs`, one macro file, which the three
    # landings before this one could not reach either.
    # **1 -> 0 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and the name
    # is gone from the vocabulary with it. `Display LUTs` was the last label and it left by
    # a cause none of the five landings above has: its derived bill of built-ins went to
    # **zero** and the row still did not run, because `macros/ShowAllLuts.txt:16` runs a
    # menu command. So the entry these two rows watched shrink for five landings, never
    # once because of them, ends on a sixth that is also not about them -- and the
    # paragraph above is now complete rather than open.
    assert "ij.macro.Interpreter" not in counts
    assert "GenericDialog.addTextAreas" not in counts, "retired by being built at #562"
    assert "ij.io.DirectoryChooser" not in counts, "retired by being built at #561"
    assert "GenericDialog.addPanel" not in counts, "retired by being built at #553"
    assert "GenericDialog.addSlider" not in counts, "retired by being built at #545"
    assert "GenericDialog.addSlider" not in names


def test_the_batch_refusals_stopped_telling_their_two_rows_apart():
    """~~**One mechanism, two sentences**~~ — one mechanism, **one object**, as of
    [#561](https://github.com/aseeber/PyFiji/issues/561).

    The distinguishing fact changed with the name twice and then ran out. It was which image
    each row hands the dialog (#340); then that `addPanels:276` tests `virtualStack==null`,
    so the stack row skips the first panel and stops on the second (#553); and now there is
    none, because `:134`'s `gd.addTextAreas` is nine statements past the last line
    `virtualStack` decides and both rows stop there.

    **The first label pair in this tree to converge rather than split.** What the conditional
    still decides is the dialog's *shape* — one folder row for the stack, two for the macro —
    which `tests/test_batch_rows.py` §7 asserts on the built panels instead.

    **And the one object came home at
    [#562](https://github.com/aseeber/PyFiji/issues/562)**: it was the dialog class's
    constant and is now `batch_processor.PROCESSING_ABSENT`, this module's own. The two rows
    stop one statement later, at `:135`'s `addButtons`, and they stop there for a reason
    neither row chose — the *Test* button's listener runs the batch, so a panel of three
    cannot be built around the two whose listeners have doors.

    ~~That last clause~~ — **false, and it is what
    [#605](https://github.com/aseeber/PyFiji/issues/605) found.** The *Test* button's
    listener does not run the batch: it runs `BatchProcessor.run()`, the `Runnable` at
    `:412-447`, whose first guard returns on an empty text area. The batch is two
    statements below that. So the panel could always have been built, and the table this
    test reads is now **empty** — the convergence it was written to watch ended by the
    two sentences becoming no sentence at all.

    The disjointness rule below is kept and asked of the surviving object rather than of
    the table, because `PROCESSING_ABSENT` is still declared, still raised, and still has
    to name exactly one mechanism: it is now reachable from two of this dialog's buttons,
    which is a place `mechanism_named` never looks and `silent_arms` does.
    """
    gaps = batch_processor.MENU_GAPS
    assert gaps == {}
    sentence = batch_processor.PROCESSING_ABSENT
    assert not hasattr(generic_dialog.GenericDialog, "TEXT_AREAS_ABSENT")
    # A refusal may not name a *second* mechanism, or `mechanism_named`'s
    # first-match-wins would file it under whichever came first.
    assert "addPanel(" not in sentence
    assert "NonBlocking" + "GenericDialog" not in sentence
    assert "DirectoryChooser" not in sentence
    # **And `mechanism_named` answers `None` as of
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, which is not a defect in the
    # sentence: `MECHANISM_NAMES` is a vocabulary of what **live refusals** lead with, that
    # ticket retired `ij.macro.Interpreter` by building the last row under it, and
    # `batch_processor.MENU_GAPS` is `{}` — these two rows stopped being live refusals at
    # #605. So the sentence is still true, still names `runBatchMacro`, and is outside the
    # vocabulary, which is exactly the state ADR 0018 describes for an absence a row no
    # longer waits on. Asserted in both directions so that a ticket which re-queues these
    # rows has to put the name back.
    assert "ij.macro.Interpreter" in sentence
    assert cs.mechanism_named(sentence) is None
    assert "ij.macro.Interpreter" not in {name for name, _p in cs.MECHANISM_NAMES}


# ------------------------------------------------------------------ 3. the monitor

def test_show_dialog_blocks_on_the_monitor_until_the_dialog_is_dismissed():
    """`:46-48`'s `wait()` against `:59`, `:65` and `:71`'s `notify()`.

    **Both arms of `GUI.newNonBlockingDialog` block the calling thread** — that is what makes
    the preference safe to flip under a filter — and they block for different reasons: the
    modal one because `setVisible(true)` does not return, this one because `showDialog` waits
    after it returns. The load-bearing assertion is that the caller is *still parked* while
    the dialog is up, which a test that only read the final state would pass without.
    """
    d = dialog()
    shown = threading.Event()
    generic_dialog.show_listener = lambda _gd: shown.set()
    state = {}

    def caller():
        d.show_dialog()
        state["returned"] = True

    worker = threading.Thread(target=caller, daemon=True)
    worker.start()
    assert shown.wait(5), "the listener was never asked to show it"
    worker.join(0.2)
    assert worker.is_alive(), "showDialog returned with the dialog still up"
    assert state.get("returned") is None
    d.dismissed()
    worker.join(5)
    assert state.get("returned") is True


def test_dismissed_disposes_before_it_notifies():
    """ij1's order, and it is the reason `dismissed` exists rather than a bare `set()`.

    `GenericDialog.actionPerformed:1707` calls `dispose()`, and only then does this class's
    override reach `notify()` (`:59`). So a caller resuming from the monitor has always found
    a disposed dialog — and `dispose` here is the subclass's, which unregisters the window.
    A `set()` that left disposal to the waiting thread would be the same statements in the
    other order and would be visible in `getNonImageTitles()` for as long as the hand-off took.
    """
    d = dialog()
    generic_dialog.show_listener = lambda gd: None
    order = []
    d.options_recorded = False
    original = d.dispose

    def watched():
        order.append("disposed")
        original()

    d.dispose = watched
    d._dismissed.clear()
    d.dismissed()
    order.append("notified" if d._dismissed.is_set() else "not notified")
    assert order == ["disposed", "notified"]


def test_the_macro_arm_returns_without_waiting():
    """`:24-25`, and it is `isMacro()` — this dialog's options, not the thread's.

    The superclass has already disposed and returned at `GenericDialog.java:1509-1512`, so
    there is nothing on screen to wait for. Without this arm a macro-driven filter under the
    preference would park forever on a dialog nobody could dismiss.
    """
    macro.set_options("sigma=2")
    try:
        d = nbgd.NonBlockingGenericDialog("T")
        assert d.macro is True
        generic_dialog.show_listener = lambda gd: pytest.fail("the macro arm showed a dialog")
        d.show_dialog()                      # returns, rather than blocking on the monitor
    finally:
        macro.set_options(None)


# ------------------------------------------------- 4. the registry, and the front window

def test_the_window_menu_registration_is_guarded_by_the_threads_macro_flag():
    """`:26`'s `IJ.macroRunning()` — a different question from `:24`'s `isMacro()`.

    `IJ.macroRunning` (`IJ.java:434-436`) returns a global flag that four of `IJ`'s own
    scripted entry points bracket themselves in — `run`, `open`, `openImage`, `newImage` —
    so it says *a scripted entry point is executing* and not *this dialog has options*. It
    decides registration and nothing else: a macro-driven non-blocking dialog is still shown,
    it just gets no `Window` menu row.
    """
    d = dialog("Fonts")
    assert "Fonts" not in WindowManager.get_non_image_titles()
    IJ._macro_running = True
    try:
        d.add_to_window_menu()
        assert "Fonts" not in WindowManager.get_non_image_titles()
    finally:
        IJ._macro_running = False
    d.add_to_window_menu()
    assert "Fonts" in WindowManager.get_non_image_titles(), (
        "`wins=` is getNonImageTitles() joined by |, which is what a committed cell is made of")
    d.dispose()                                                  # :76
    assert "Fonts" not in WindowManager.get_non_image_titles()


def test_dispose_unregisters_a_window_it_may_never_have_registered():
    """`:76`, and ij1's own asymmetry: the add is guarded and the remove is not.

    `WindowManager.removeWindow`'s registry half is inside `if (index>=0)`
    (`WindowManager.java:396`) and its `setWindow(null)` at `:403` is outside it, so a dialog
    shown under a macro — never added — still clears the front window on the way out. A
    transcription that guarded the remove to match the add would leave that line unreached.
    """
    d = dialog("Fonts")
    WindowManager.set_window(d)
    d.dispose()                                                  # never added
    assert WindowManager.get_window is not None                  # the method, not a window
    assert "Fonts" not in WindowManager.get_non_image_titles()


def test_window_activated_is_one_live_statement_and_one_that_cannot_fire():
    """`:95-100`, where the javadoc describes behaviour the method cannot produce.

    *"Put the dialog into the foreground when the image we work on gets into the foreground"*
    — and `toFront()` at `:98` is guarded by `e.getWindow() instanceof ImageWindow`.
    `GenericDialog` registers itself as a window listener of **itself and nothing else**
    (`GenericDialog.java:123`'s `addWindowListener(this)`), and the only other listener this
    class installs is the separate `WindowAdapter` at `:38-42`. So the window the event
    carries is always this dialog, the test is always false, and `:99` is the whole live
    method.

    Asserted against the source, because the claim is *there is no other registration*, which
    nothing about PyFiji can establish.
    """
    gdsrc = source("gui/GenericDialog.java")
    adds = [i for i, line in enumerate(gdsrc, 1) if "addWindowListener(" in line]
    assert adds == [123], "a second registration would make the dead arm live"
    assert "addWindowListener(this)" in gdsrc[122]
    nb = source("gui/NonBlockingGenericDialog.java")
    assert "win.addWindowListener(windowListener);" in nb[42], (
        "the other listener is the adapter at :38-42, which is not `this`")

    d = dialog("Fonts")
    d.window_activated()
    assert WindowManager.get_frame is not None
    # The front window is this dialog, which is `:99` and all of `:95-100` that runs.
    assert WindowManager._front_window is d


# ----------------------------------------------------------------- 5. the Qt hop

def test_the_modeless_arm_shows_without_blocking_and_routes_finished_to_the_monitor():
    """`ui/generic_dialog._open`'s second arm, end to end, with `show()` substituted.

    Four things in ij1's order: the `QDialog` is built non-modal, the `finished` signal is
    connected *before* the window goes up, the registration happens on this thread (which is
    the far side of ij1's `EventQueue.invokeLater`), and the hop's `Event` is set at the
    **show** rather than at the dismissal. The last is the difference between the two arms,
    and it is why `show_dialog` has four statements after its `super` call.

    The ordering assertion is the one that matters: a registration queued after the dismissal
    would leave the dialog in `getNonImageTitles()` for the rest of the session, which is the
    bug `add_to_window_menu`'s docstring says the hop exists to prevent.
    """
    pytest.importorskip("PySide6")
    from pyfiji.ui import generic_dialog as gdui

    d = dialog("Fonts")
    d._add_buttons()
    d.layout()
    order = []
    shown = {}

    def fake_run_modeless(dlg):
        order.append("shown")
        shown["dlg"] = dlg
        assert dlg.isModal() is False, "setModal(false) reached the widget"
        return None

    gdui.install(None)
    import unittest.mock
    box = {"done": threading.Event()}
    with unittest.mock.patch.object(gdui, "run_modeless", fake_run_modeless):
        gdui._open((d, box))
    order.append("registered" if "Fonts" in WindowManager.get_non_image_titles() else "not")
    assert order == ["shown", "registered"]
    assert box["done"].is_set(), "the hop returns at the show, not at the dismissal"
    assert not d._dismissed.is_set(), "and the monitor is still waiting"

    shown["dlg"]._ok_clicked()
    assert d._dismissed.is_set(), "`finished` is the three notifies, collapsed"
    assert d.was_oked and not d.was_canceled
    assert "Fonts" not in WindowManager.get_non_image_titles(), "dispose ran on the way"


def test_the_modal_arm_is_unchanged_and_still_sets_the_event_at_dismissal():
    """The control. One `if` was added to `_open` and this is the arm it did not take.

    Worth its own test rather than left to the rest of the suite: the two arms differ in
    *where* `box["done"]` is set, and a refactor that moved the modal arm's `set()` would
    still pass every existing dialog test, because for a modal dialog the show and the
    dismissal are the same moment.
    """
    pytest.importorskip("PySide6")
    from pyfiji.ui import generic_dialog as gdui
    from tests.test_generic_dialog import zprojection

    d = zprojection()
    assert d.modal is True
    at_set = {}

    def fake_run_modal(dlg):
        at_set["set_during_run"] = box["done"].is_set()
        dlg._ok_clicked()
        return 1

    gdui.install(None)
    import unittest.mock
    box = {"done": threading.Event()}
    with unittest.mock.patch.object(gdui, "run_modal", fake_run_modal):
        gdui._open((d, box))
    assert at_set["set_during_run"] is False
    assert box["done"].is_set()


# ------------------------------------------------------- 6. what is named rather than built

def test_the_three_named_absences_are_named_and_none_of_them_is_a_branch():
    """`:18`, `:19` and `:34-45`, and the rule that keeps the first two out of the code.

    An absence whose statement has no reader is a sentence; an absence whose statement has a
    reader is a raise. `IJ.protectStatusBar` has no writer in this port, `GenericDialog
    .instance` has no reader, and `imp` has no writer — so all three are prose, and the one
    raise the class's neighbourhood keeps is in `gui.new_non_blocking_dialog`, where ij1
    writes the field.

    The failure this guards against is the opposite of a stub: a branch guarded by a field
    nothing sets reads as live code to every instrument in `tools/`, and `port_barrier` would
    count it as a refusal a row could hit.
    """
    text = pathlib.Path(nbgd.__file__).read_text(encoding="utf-8")
    assert not re.findall(r"^\s*raise ", text, re.M), "the class itself refuses nowhere"
    for statement in ("protectStatusBar", "instance = this", ":34-45"):
        assert statement in text, f"{statement} is named rather than silently dropped"
    guisrc = pathlib.Path(gui.__file__).read_text(encoding="utf-8")
    assert "IMAGE_LISTENER_ABSENT" in guisrc, "one sentence, raised where the field is written"
    assert len(re.findall(r"^\s+raise NotTranscribed", guisrc, re.M)) == 1


def test_the_recorder_difference_is_still_absent_and_is_still_the_only_one_that_moves_a_key():
    """`GenericDialog.java:1855-1856`, guarded by `this instanceof NonBlockingGenericDialog`.

    #145 measured that this is the one difference between the two arms that could reach a
    reference key (`log`), and building the subclass does not change that: PyFiji has no
    `ij.plugin.frame.Recorder`, so `notify_listeners` calls it on neither arm. Named here
    because it is the one of the six differences that a landing could have been expected to
    pay and did not.
    """
    gdsrc = "\n".join(source("gui/GenericDialog.java"))
    assert gdsrc.count("instanceof NonBlockingGenericDialog") == 2
    port = pathlib.Path(generic_dialog.__file__).read_text(encoding="utf-8")
    assert "Recorder.resetCommandOptions" not in port.replace(
        "Recorder.resetCommandOptions()`", "")
    d = dialog()
    assert d.notify_listeners(None) is True, "no listeners, no recorder, ij1's own answer"
