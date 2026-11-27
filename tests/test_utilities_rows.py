"""`Plugins > Utilities`' eight rows — #321.

**One module for eight classes**, which is not this suite's usual shape and is the ticket's
unit: `ij.plugin.JavaProperties`, `ThreadLister`, `Benchmark`, `EventListener`,
`ControlPanel`, `frame.Commands`, `frame.MemoryMonitor` and `CommandFinder` back one submenu
at one tier (ADR 0014's ticket unit), and the finding is the submenu's rather than any one
class's — seven of the eight rows end in a top-level window that is not an image, and the
eighth's window is the only one PyFiji has. A file per class would have put that count in
none of them.

`docs/wayfinder/utilities-rows.md` is the prose; this is what grades it.
"""
import threading

import pytest

from pyfiji.ij1 import (benchmark, command_finder, control_panel, event_listener,
                        executer, frame_commands, image_plus, java_properties,
                        memory_monitor, menus, prefs, progress_bar, roi,
                        system_properties, thread_lister)
from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: The eight rows, their owning module, and what a click gets. Read off `IJ_Props.txt`'s
#: `utilities*` entries and `docs/wayfinder/command-inventory.tsv`; the assertions below
#: derive everything else from the registry.
ROWS = {
    # **`refuses` -> `runs` with [#631](https://github.com/aseeber/PyFiji/issues/631)**, which
    # built `TreePanel` — the `javax.swing.JFrame` and the `JTree` in it — as
    # `ui/control_panel.py`. The submenu's **fourth** running row, and the first whose window
    # is a Swing one; `tests/test_control_panel.py` is the evidence, and #321's eight-`len()`
    # term in `tests/test_menus.py` holds across the move for #535's reason.
    "Control Panel...": (control_panel, "runs"),         # utilities01
    "Find Commands...": (command_finder, "runs"),        # utilities02
    # **`refuses` -> `runs` with [#535](https://github.com/aseeber/PyFiji/issues/535)**, which
    # writes the `PlugInFrame` subclass body #406 left. This submenu's **second** running row
    # after `Find Commands...`, and the first that needed anything built: #321's term in
    # `tests/test_menus.py` holds at eight across the move because this module swapped a
    # `MENU_GAPS` entry for a `MENU_ROWS` one, which is exactly what that constant predicted.
    "Commands...": (frame_commands, "runs"),             # utilities03
    # **`refuses` -> `runs` with [#538](https://github.com/aseeber/PyFiji/issues/538)**, which
    # built all four of ij1's listener registries and eleven of its firing sites. The
    # submenu's **third** running row, the first to cross out of `MECHANISM_GAPS` on a
    # mechanism rather than on a window body, and the second in two commits to leave #321's
    # eight-`len()` term in `tests/test_menus.py` unmoved.
    "Monitor Events...": (event_listener, "runs"),       # utilities05
    # **`refuses` -> `runs` with [#657](https://github.com/aseeber/PyFiji/issues/657)**, the
    # submenu's **sixth** running row and the first anywhere to spend **two** of #646's
    # rulings on one row: R1 decides that the plotted figure is this process's memory and R3
    # decides that `.memory.loc` may be written at all. It is also the first row in this
    # submenu whose named mechanism had been **built 251 tickets earlier** — #406's
    # `ui/plug_in_frame.PlugInFrame` is the class the sentence named, at the line it named —
    # and which went on refusing anyway, because a window was never the whole of what was in
    # the way. #321's eight-`len()` term in `tests/test_menus.py` holds across the move for
    # #535's reason, for the sixth time.
    "Monitor Memory...": (memory_monitor, "runs"),        # utilities06
    # **`refuses` -> `runs` with [#648](https://github.com/aseeber/PyFiji/issues/648)**, and
    # it is the **first row in this submenu to run on a ruling rather than on a build**:
    # #646's R1 says a row whose content is a fact about the running JVM reports the same
    # kind of fact about the running PyFiji process, so the class was transcribable the whole
    # time and what was missing was permission to rename four keys and drop three. The
    # submenu's **fifth** running row; #321's eight-`len()` term in `tests/test_menus.py`
    # holds across the move for #535's reason.
    "ImageJ Properties": (java_properties, "runs"),      # utilities12
    # **`refuses` -> `runs` with [#652](https://github.com/aseeber/PyFiji/issues/652)**, the
    # **second** row in this submenu to run on a ruling and the one R1's drop clause was
    # written against: ADR 0018's #648 addendum names `Thread.getPriority` and the
    # `ThreadGroup` tree in the ruling itself. So this row did not need a line of ij1 it had
    # not read — the `priority` drop had been built since #321 and the tree is the same
    # sentence one structure up. The submenu's **sixth** running row; #321's eight-`len()`
    # term in `tests/test_menus.py` holds across the move for #535's reason.
    "Threads": (thread_lister, "runs"),                  # utilities13
    # **`refuses` -> `runs` with [#647](https://github.com/aseeber/PyFiji/issues/647)**, the
    # submenu's **seventh** running row and the only one of the seven whose mechanism was a
    # single statement: `rt.sort("Time")` at `Benchmark.java:90`. It is also the first row in
    # this submenu to land with **four of its five cell terms discharged by name** rather
    # than asserted — `rtn`, `rthead`, `rt` and `clip` are the system table and the image
    # after a 5000x5000 drive, and `wins=Benchmark Results` is the one term that is about
    # `ij/plugin/Benchmark.java`. See `benchmark.py`'s second section on why #642's hold was
    # right about the four and wrong about the fifth. #321's eight-`len()` term in
    # `tests/test_menus.py` holds across the move for #535's reason, for the seventh time.
    "Benchmark": (benchmark, "runs"),                    # utilities14
}


# ---------------------------------------------------------------------------
# The ticket's own criterion: every row discharged
# ---------------------------------------------------------------------------

def test_all_eight_rows_are_discharged_and_each_is_owned_by_one_module():
    """#321's acceptance criterion, asked of the registry rather than of a document.

    A row is discharged when it runs or when it refuses by a mechanism — `NotBuilt` is
    neither, and `NotBuilt` is what all eight said before this ticket.
    """
    claimed = executer._register_command_modules()
    for label, (module, outcome) in ROWS.items():
        assert claimed.get(label) == module.__name__, label
        factory = executer.COMMANDS[label][0]
        if outcome == "runs":
            # **`module.MENU_COMMAND` rather than a named class** since
            # [#535](https://github.com/aseeber/PyFiji/issues/535): this submenu had exactly
            # one running row for 214 tickets and the assertion could name its class, and now
            # it has **three** — #535's `Commands...` and
            # [#538](https://github.com/aseeber/PyFiji/issues/538)'s `Monitor Events...`.
            # The third arrived two commits after the generalisation and cost this test
            # nothing, which is what that rewrite was for.
            assert factory is module.MENU_COMMAND, label
        else:
            assert factory is executer.NeedsMechanism, label
            assert label in executer.MECHANISM_GAPS, label
    assert not any(executer.COMMANDS[label][0] is executer.NotBuilt
                   for label in ROWS)


def test_no_row_refuses_and_no_two_rows_share_a_mechanism():
    """#321's headline, derived — **and every row in this submenu now runs as of
    [#652](https://github.com/aseeber/PyFiji/issues/652)**, which retired the eighth
    and last refusal (`Threads`).

    The tally was the finding: four of the eight rows stopped at **the same** absence — a
    window that is not an image — which is why a submenu of eight unrelated classes cost the
    mechanism vocabulary a single name. One by one (`Commands...` at #535, `Control Panel...`
    at #631, `Monitor Memory...` at #657, and `Threads` here under R1) they crossed out of
    the refusal queue into `runs`. What paid this one was **not** a window class, and the
    name it left under is the one it arrived under: #483 built the `TextWindow` this row's
    sentence named and the row went on refusing on the text *above* it, so the thing that
    retired this label is R1 and not `ij.text.TextWindow`. A mechanism name can be paid for a
    row and not pay it, which this submenu has now recorded twice in two directions —
    `a listener registry` outlived all four of its sites (below) and this one outlived the
    build that was supposed to answer it.

    **~~*And the one that is new here is the one nothing else in the tree names*~~** until
    [#375](https://github.com/aseeber/PyFiji/issues/375), which put
    `Image ▸ Stacks ▸ Orthogonal Views` on `a listener registry` as well. That was this
    entry's first sharing since #321 invented it, and a bare *"nothing else names it"* would
    have to be deleted rather than corrected — so it is replaced by the **set**, which is
    `tests/test_roi_defaults.py`'s discipline for the two labels that sit at two paths: pin
    who the sharers are, so a third makes somebody decide rather than quietly widening a
    name written for one row.

    The two are not near neighbours, and **#538 is what that bought.** `EventListener.run`
    subscribes to four registries before it logs a line; `Orthogonal_Views.addListeners
    :168-177` subscribes to **eight** before it reads a pixel, of which exactly those four
    overlap in *kind* and only two in identity. So the name was paid for one sharer and kept
    by the other, the set below goes from two members to one, and the sentence that would
    have had to be deleted if this test had pinned emptiness is instead one element shorter.
    That is the whole argument for pinning the set, arriving two tickets after it was made.

    **A third sharer would still make somebody decide** — and the decision #538 had to take
    is now on the record rather than hypothetical: `a listener registry` did not retire then,
    because six AWT registries are still six registries, and `mechanism_reach.SITES` swapped
    all four of its nodes for the two ij1 constructors that install those six. A mechanism
    name can outlive every one of its sites, which nothing else in this tree records.

    **And the set is empty as of [#614](https://github.com/aseeber/PyFiji/issues/614)**,
    which built the six AWT registries and ran `Orthogonal Views`. That is this test's own
    discipline paying out at the end rather than in the middle: it pins the **set**, so the
    last sharer leaving is an edit to one literal instead of a sentence that has to be
    deleted — which is exactly what #538's paragraph above says a bare *"nothing else names
    it"* would have cost. The assertion stays, empty, because a name that comes back would
    then have to come back through somebody's decision.
    """
    import tools.command_survey as survey

    executer._register_command_modules()
    named = {label: survey.mechanism_named(executer.MECHANISM_GAPS[label])
             for label, (_, outcome) in ROWS.items() if outcome == "refuses"}
    assert named == {
        # **`Control Panel...` left this dict with
        # [#631](https://github.com/aseeber/PyFiji/issues/631)**, the second of these window
        # rows to run and the first whose window is Swing's. The name stays and the sharers
        # go **three to two**, so #321's finding — *a submenu of eight unrelated classes
        # costs the vocabulary a single name* — now holds at half its original weight, and
        # what paid it was `ControlPanel`'s own `TreePanel` rather than a shared frame class.
        # **The row's own refusal sentence is gone and its second half outlived it**: the
        # window is built and still registers nowhere, so this row's cell stays empty —
        # `tests/test_control_panel.py` asserts both halves in one test.
        # **`Commands...` left this dict with
        # [#535](https://github.com/aseeber/PyFiji/issues/535)**, the first of these four
        # window rows to run. The name stays and the sharers go **four to three**, so #321's
        # finding — *a submenu of eight unrelated classes costs the vocabulary a single name*
        # — survives at three quarters of its original weight, and what paid it was a
        # `PlugInFrame` subclass body rather than anything about this submenu.
        # **`Monitor Memory...` left this dict with
        # [#657](https://github.com/aseeber/PyFiji/issues/657)**, the third of these window
        # rows to run and the first whose window class was **already built when its ticket
        # opened**. The name stays and the sharers go **two to one**, so #321's finding —
        # *a submenu of eight unrelated classes costs the vocabulary a single name* — is
        # down to a quarter of its original weight and `Threads` is the last of the four.
        # What paid this one was not a window at all: `ui/plug_in_frame.PlugInFrame` had
        # been there since #406 and the row's three remaining obstacles were a rasteriser
        # (`raster_painter`), a thread (#646's timer ruling) and a file ADR 0011 forbade.
        #: ~~**`Threads`**, which named this entry from #321 and left it with
        #: [#652](https://github.com/aseeber/PyFiji/issues/652).~~ **AND IT IS THE FIRST ROW
        #: IN THIS DICT TO LEAVE AFTER ITS OWN MECHANISM WAS BUILT FOR IT AND DID NOT FREE
        #: IT.** #483 built `ij.text.TextWindow` — the class this row's sentence named, at the
        #: `:22` it named — and the row refused for the whole of the interval afterwards,
        #: because the sentence's *second* clause (*"paying it will not make this row
        #: faithful"*) was the operative one. What freed it is #646's **R1** as ADR 0018's
        #: #648 addendum writes it down, and R1's drop clause names
        #: `Thread.getPriority` and the `ThreadGroup` tree in the ruling itself, so this row
        #: is the worked example the ruling was written against. This also retires
        #: `a non-image top-level window` from `MECHANISM_NAMES` after Batches 15-24 cleared
        #: the five other labels that shared it.
        #: ~~**`IJ.getDirectory's unbuilt arms` until [#500](https://github.com/aseeber/PyFiji/issues/500)**, which
        #: built all ten and so falsified this sentence's load-bearing clause (*the row
        #: goes on to call `IJ.getDir` on eleven titles, seven of which are unbuilt*). The
        #: name it moved to is new, so the tally in this test's own title moves with it.~~
        #:
        #: **`ImageJ Properties` LEFT THIS DICT WITH
        #: [#648](https://github.com/aseeber/PyFiji/issues/648), AND IT IS THE FIRST ROW IN
        #: THIS SUBMENU TO LEAVE WITHOUT ANYTHING BEING BUILT FOR IT.** #535 paid a
        #: `PlugInFrame` subclass body, #538 four listener registries, #631 a `javax.swing
        #: .JFrame`; this one is #646's R1, a ruling, and the class it unlocked had been
        #: transcribable since #321. What the refusal was waiting on turned out to be the
        #: four characters `Java` in `doFullDump`'s heading (`:183`) — see
        #: `ij1/java_properties.py`'s docstring, which files that as the **ninth** way a
        #: mechanism filing can be wrong: a refusal can name a real impossibility and still
        #: be refusing the wrong thing, when the impossibility is a property of the
        #: presentation the port held fixed.
        #:
        #: The name `the JVM's own property table` leaves `MECHANISM_NAMES` with it: this
        #: was its only label, which `test_the_new_name_is_a_principle_rather_than_an_absence`
        #: used to be about and `test_r1_is_graded_from_both_ends` is about now.
        #: ~~**`a floating paste selection` until
        #: [#527](https://github.com/aseeber/PyFiji/issues/527)**, which built
        #: `ImagePlus.paste`'s macro arm — the arm `command-effects.tsv:400` was driven
        #: through, since `IJ.run` sets `macroRunning`. So `:97`'s `imp.paste()` completes
        #: and the row stops one statement later, at `:98`.~~
        #:
        #: **AND IT IS BACK, [#638](https://github.com/aseeber/PyFiji/issues/638).** The
        #: paragraph above is true of `run:45-46`'s **first** pass and of no other:
        #: `IJ.run(String,String)` clears `macroRunning` in its own last three statements
        #: (`IJ.java:324-329`), `analyzeParticles` calls it at `:99` and `:101`, and the
        #: second pass therefore reaches `:97` with the flag off. #527 retired the name from
        #: `MECHANISM_NAMES` on the strength of this row being its last live refusal; it is
        #: this row's refusal again, and the entry is re-admitted — the only name this
        #: project's vocabulary has ever taken back.
        #:
        #: Three re-filings sat between the two (`IJ.setAutoThreshold` at #527,
        #: `ParticleAnalyzer` at #564, `ThresholdToSelection` at #621), and every one of
        #: them was reading a statement the first pass reaches.
        #:
        #: **AND IT IS PAID AT [#642](https://github.com/aseeber/PyFiji/issues/642),** which
        #: built `Roi.startPaste`, `updatePaste`, `endPaste`, `abortPaste` and
        #: `getPasteMode` and wired ten of ij1's eleven call sites. This is the **fifth**
        #: name this one row has been filed under and the first that is a single statement:
        #: `rt.sort("Time")` at `:90`, with all 62 of the row's operations run, its results
        #: table built to thirteen rows and two statements left below it. The four before it
        #: each named something with a body — 1,390 lines of `AutoThresholder`, an
        #: 1,100-line plugin filter, a rasteriser, a canvas gesture — and each was the first
        #: thing a reader of `Benchmark.java` would stop at rather than the thing the row
        #: stopped at. `test_the_benchmark_row_runs_every_one_of_its_sixty_two_operations`
        #: derives the 62 from the drive, so *"the row stops here"* is measured.
        #:
        #: **AND IT IS BUILT AT [#647](https://github.com/aseeber/PyFiji/issues/647)**, so
        #: `Benchmark` leaves this dict and `ij.measure.ResultsTable.sort` leaves
        #: `MECHANISM_NAMES` with it — this was its only label. Five filings, five tickets,
        #: and the fifth was forty-eight lines of a class this port already had whole.
        #: `test_sort_reproduces_ij1s_permutation_on_every_measured_table` is where those
        #: forty-eight lines are graded, against seventeen tables driven through ij1 itself.
    }
    # And who else names it — the set rather than its emptiness, for the reason above.
    # **Two members until #538**, one until #614, and none now: `Monitor Events...` left by
    # running, `Orthogonal Views` left by running, and the name left with the second.
    sharers = sorted(label for label, sentence in executer.MECHANISM_GAPS.items()
                     if survey.mechanism_named(sentence) == "a listener registry")
    assert sharers == [], sharers
    assert survey.mechanism_named("a listener registry") is None


# ---------------------------------------------------------------------------
# ij.plugin.ThreadLister
# ---------------------------------------------------------------------------

def test_print_thread_info_reproduces_javas_line_and_drops_the_field_python_lacks():
    """`ThreadLister.java:44-47`, both ways round.

    With a priority the line is Java's exactly; with `None` — every thread this runtime has —
    the `"  Priority: N"` term is gone and nothing else moves. That is the module's ruling
    made visible rather than argued.
    """
    java = thread_lister.print_thread_info("main", 5, False, True, indent="    ")
    assert java == "    Thread: main  Priority: 5\n"
    here = thread_lister.print_thread_info("MainThread", None, False, True, indent="    ")
    assert here == "    Thread: MainThread\n"
    # The two suffixes, and both at once.
    assert thread_lister.print_thread_info("t", 1, True, False) == \
        "Thread: t  Priority: 1 Daemon Not Alive\n"
    # `if (t == null) return;` writes nothing, so the empty string and not `None`.
    assert thread_lister.print_thread_info(None, 5, False, True) == ""


def test_list_group_ends_its_header_twice_and_indents_four_spaces_a_level():
    """`ThreadLister.java:62-68` — `println` on a string that already ends in `\\n`.

    So a group header is followed by a blank line and a thread line is not, and each level
    of recursion adds four spaces. Both are ij1's and neither is obvious from reading the
    method once.
    """
    out = thread_lister.list_group(
        "system", 10,
        threads=[("main", 5, False, True)],
        groups=[("inner", 10, (("worker", 4, True, True),))])
    assert out == ("Thread Group: system  Max Priority: 10\n\n"
                   "    Thread: main  Priority: 5\n"
                   "    Thread Group: inner  Max Priority: 10\n\n"
                   "        Thread: worker  Priority: 4 Daemon\n")
    assert thread_lister.list_group(None) == ""


def test_a_pyfiji_group_header_is_the_name_alone_and_the_threads_carry_no_priority():
    """The divergence, over this process's own threads.

    `running_threads()` reports `priority=None` for every thread there is, because a CPython
    thread has none — so the formatter's output is ij1's shape with one field missing on
    every line, which is what the module rules and what a text window would show.
    """
    threads = thread_lister.running_threads()
    assert threads, "this process has at least the main thread"
    assert all(priority is None for _, priority, _, _ in threads)
    assert {name for name, _, _, _ in threads} >= {threading.main_thread().name}
    text = thread_lister.list_group("root", threads=threads)
    assert text.startswith("Thread Group: root\n\n")
    assert "Priority:" not in text
    assert "Max Priority:" not in text


def test_r1s_classification_of_this_row_is_graded_from_both_ends():
    """R1's table for `ThreadLister`, **3 / 0 / 4**, forward and backward.

    `tests/test_utilities_rows.py::test_r1_is_graded_from_both_ends` is the same shape one
    row up and this is deliberately its twin: #648 established that *"every row that applies
    R1 carries a table of what was renamed and what was dropped, graded by a test from both
    ends, so the divergence is countable"* (ADR 0018's #648 addendum), and a second row
    applying the ruling is the first chance to show the shape transfers.

    **The forward direction is a partition of the four fields `:44-47` prints**, and the
    backward one is that no class holds a name the row does not print. The middle class is
    **empty**, which is this row's own finding rather than an omission — see
    `ij1/thread_lister.py` §WHAT R1 CLASSIFIES HERE — so `RENAMED_IS_EMPTY` is asserted empty
    rather than left undeclared, so the line can only be removed by a ticket that finds a
    rename here and says why.
    """
    kept, dropped = thread_lister.KEPT, thread_lister.DROPPED
    assert (len(kept), len(thread_lister.RENAMED_IS_EMPTY), len(dropped)) == (3, 0, 4)

    # Forward: the four fields of `print_thread_info:44-47`, each in exactly one class.
    printed = ("Thread.getName", "Thread.getPriority", "Thread.isDaemon", "Thread.isAlive")
    for field in printed:
        assert sum(field in table for table in (kept, dropped)) == 1, field
    # Backward: no class holds a name this class does not print. `list_group`'s two are
    # `:62-63`'s and are in `DROPPED` with the structure that carries them.
    assert set(kept) | set(dropped) == set(printed) | {
        "ThreadGroup.getName", "ThreadGroup.getMaxPriority", "ThreadGroup.enumerate"}

    # Every kept accessor answers the value the formatter is handed, read off a real thread.
    here = threading.current_thread()
    assert kept["Thread.getName"](here) == here.name
    assert kept["Thread.isDaemon"](here) is here.daemon
    assert kept["Thread.isAlive"](here) is True
    # And `running_threads` is built out of that table, so the two cannot drift.
    mine = [t for t in thread_lister.running_threads() if t[0] == here.name]
    assert mine == [(here.name, None, here.daemon, True)]

    # Dropped names answer nowhere and each carries a reason.
    for name, reason in dropped.items():
        assert name not in kept, name
        assert len(reason) > 40, name
    # The one that is a field rather than a structure is the one R1's clause names first.
    assert "Thread.getPriority" in dropped
    assert all(name.startswith("ThreadGroup.") for name in dropped
               if name != "Thread.getPriority")


def test_the_threads_row_runs_and_leaves_the_window_the_reference_recorded(app):
    """**#150's landing rule**: a row that refused before this ticket now runs, cell asserted.

    `docs/wayfinder/command-effects.tsv:399` is read rather than retyped, and both specimens
    are read because the two agreeing is what makes this an invariant-tier cell. The
    `Results` half of `wins=` is another window this row does not open, so the **delta** is
    derived off the reference's own `obs` term — `tests/test_text_window.py`'s arrangement for
    the same reason, and `test_the_properties_row_runs_...` above is its twin one row up.

    **The text is asserted by its shape and by the two things R1 removed**, not line by line:
    a thread list is this process's and no two runs of the suite agree on it. What *is*
    pinned is that every line is a `print_thread_info` line at indent `""`, that no line
    carries `Priority:` or `Thread Group:`, and that the main thread is in it — which is R1's
    drop made visible from the window rather than from the table.

    **The row takes the four-argument `String` constructor** (`TextWindow.java:44-46`), and
    that is asserted too, because it is the thing that decides the last row: `list_all_threads`
    ends every line in `"\\n"` and Java's `split` drops the trailing empty field, so the
    window has exactly as many rows as this process has threads.
    """
    import tools.command_survey as survey

    row = {r["label"]: r for r in survey.effects()}["Threads"]
    assert row["klass"] == "ij.plugin.ThreadLister"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Threads"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Threads"
    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [t for t in after.split("|") if t not in before.split("|")]
    assert gained == [thread_lister.WINDOW_TITLE]

    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append((win, headings, list(lines)))
        return win

    saved = text_window.show_listener
    text_window.show_listener = listener
    try:
        executer._register_command_modules()
        assert executer.COMMANDS["Threads"][0] is thread_lister.MENU_COMMAND
        returned = thread_lister.ThreadLister().run("")
        assert built and returned is built[0][0]
        assert (returned.windowTitle(), returned.width(), returned.height()) == (
            thread_lister.WINDOW_TITLE, thread_lister.WINDOW_WIDTH,
            thread_lister.WINDOW_HEIGHT)

        # `:45`'s `""` headings — the single-column, no-headings window `:44-46` builds.
        _win, headings, lines = built[0]
        assert headings == ""
        assert returned.text_panel.get_column_headings() == ""

        # One row per thread, and no trailing blank: Java's `split` drops the empty field
        # that `list_all_threads`' final `"\n"` would otherwise leave.
        assert lines and all(line.startswith("Thread: ") for line in lines), lines
        assert "" not in lines
        assert len(lines) == len(thread_lister.running_threads())
        assert returned.text_panel.get_line_count() == len(lines)
        assert f"Thread: {threading.main_thread().name}" in lines

        # R1's drop, read off the window: neither the field nor the structure appears.
        text = "\n".join(lines)
        assert "Priority:" not in text
        assert "Thread Group:" not in text
        assert not [line for line in lines if line.startswith(" ")]
    finally:
        for win, _headings, _lines in built:
            win.close()
        text_window.show_listener = saved


# ---------------------------------------------------------------------------
# ij.plugin.JavaProperties
# ---------------------------------------------------------------------------

def test_show_omits_an_absent_property_and_indents_the_rest_by_two():
    """`JavaProperties.java:175-179` — the null guard is the whole method.

    A key the property source has not got adds **no line**, which is how ij1 itself leaves
    `mrj.version` out on a machine that is not a Mac.
    """
    assert java_properties.show({"os.arch": "amd64"}, "os.arch") == "  os.arch: amd64"
    assert java_properties.show({}, "java.version") is None


def test_line_separator_is_named_by_its_characters_and_anything_not_cr_reads_lf():
    """`:29-38`'s two `if/else`s, including the arm that is not a lookup."""
    assert java_properties.line_separator_line("\r\n") == "  line.separator: <cr><lf>"
    assert java_properties.line_separator_line("\n") == "  line.separator: <lf>"
    assert java_properties.line_separator_line("\r") == "  line.separator: <cr>"
    # Neither character is `\r`, so both else-arms fire and both print `<lf>`.
    assert java_properties.line_separator_line("ab") == "  line.separator: <lf><lf>"


def test_cores_is_singular_at_one_and_a_rectangle_loses_nineteen_characters():
    assert java_properties.cores(1) == " (1 core)"
    assert java_properties.cores(24) == " (24 cores)"
    assert java_properties.to_string((0, 0, 2560, 1392)) == "x=0,y=0,width=2560,height=1392"
    assert java_properties.to_string(None) == ""
    # The 19 is `len("java.awt.Rectangle[")`, which is the reading the method encodes.
    assert len("java.awt.Rectangle[") == 19


def test_this_row_reaches_eleven_get_dir_titles_and_all_eleven_now_answer():
    """**The derivation this replaces said *"it moves the day an arm is built rather than
    the day somebody remembers"*, and [#500](https://github.com/aseeber/PyFiji/issues/500) is that day.**

    `java_properties.UNBUILT_ARMS_REACHED` intersected `GET_DIR_TITLES` with
    `ij._UNBUILT_ARMS` and read 7; with every arm built it can only ever read 0, so a
    derivation that was a live figure became dead vocabulary in one commit and is gone.
    What is asserted instead is the thing the row still turns on: all eleven titles answer,
    so none of them is why the click stops.
    """
    assert len(java_properties.GET_DIR_TITLES) == 11
    assert not hasattr(java_properties, "UNBUILT_ARMS_REACHED")
    for title in java_properties.GET_DIR_TITLES:
        assert title in ij_module.NAMED_DIRECTORY_TITLES
        ij_module.get_directory(title)                     # no raise, on any of the eleven
    #: and the three that were in the queue's own sentence — `home`, `cwd`, `temp` — are
    #: three of R1's eleven kept names, which is the measurement `test_r1_is_graded_from
    #: _both_ends` generalised: before #648 they were the *whole* table.
    assert {"user.home", "user.dir", "java.io.tmpdir"} <= set(system_properties.KEPT)


def test_r1_is_graded_from_both_ends():
    """**R1's last clause, which is the one that makes the divergence countable.**

    [#646](https://github.com/aseeber/PyFiji/issues/646): *"Every row that applies R1
    carries a table of what was renamed and what was dropped, graded by a test from both
    ends, so the divergence is countable."* Both ends are two different assertions and
    neither implies the other:

    * **Forward** — every one of `run`'s eighteen keys is in exactly one of the three
      classes, so nothing is classified twice and nothing is unclassified. A key added to
      `PROPERTY_KEYS` without a ruling fails here, and `printed_name` raises for it too.
    * **Backward** — no class holds a name `run` does not show, so a ruling about nothing
      cannot accumulate. That is ADR 0018 §`NoFaithfulForm`'s own both-directions rule
      applied to a classification instead of to a refusal population, and it is why
      `DROPPED` is a dict with reasons rather than a set: a dropped name has to say what it
      has no analogue *of*.

    **And the renamed names really are Python's**, which is R1's negative half: a Java key
    that was renamed answers `None`, so nothing can get a Python value out of it.
    """
    keys = [key for key, _ in java_properties.PROPERTY_KEYS]
    kept, renamed, dropped = (system_properties.KEPT, system_properties.RENAMED,
                              system_properties.DROPPED)

    # Forward: a partition of run's own eighteen.
    assert len(keys) == 18
    for key in keys:
        assert sum(key in table for table in (kept, renamed, dropped)) == 1, key
    assert len(kept) + len(renamed) + len(dropped) == 18
    assert (len(kept), len(renamed), len(dropped)) == (11, 4, 3)

    # Backward: no class holds a name run does not show.
    assert set(kept) | set(renamed) | set(dropped) == set(keys)

    # Renamed keys answer null under the Java name and the value under the Python one.
    for java_name, (python_name, _thunk) in renamed.items():
        assert system_properties.get_property(java_name) is None, java_name
        assert python_name.startswith("python."), python_name
        assert system_properties.answers(python_name)
        assert java_properties.show({}, java_name) is None
    # Dropped keys answer null under every name and carry a reason.
    for java_name, reason in dropped.items():
        assert system_properties.get_property(java_name) is None, java_name
        assert system_properties.printed_name(java_name) is None
        assert len(reason) > 40, java_name
    # Kept keys keep ij1's name, and nothing in KEPT says `python`.
    for java_name in kept:
        assert system_properties.printed_name(java_name) == java_name
        assert not java_name.startswith("python.")

    # The two `IJ.` lines of `:73-81` that R1 touches, graded the same way. They are not
    # property keys, so they are outside the three classes above and have their own pair.
    assert set(java_properties.RUNTIME_LINE_RENAMES) == {"IJ.javaVersion"}
    assert set(java_properties.RUNTIME_LINES_DROPPED) == {"IJ.isJava18()"}
    label, thunk = java_properties.RUNTIME_LINE_RENAMES["IJ.javaVersion"]
    assert label == "IJ.pythonVersion"
    assert thunk() == system_properties.get_property("python.version")


def test_the_full_dump_heading_is_the_four_characters_that_unlocked_the_row():
    """**The old refusal was right about the fabrication and wrong about where it was.**

    `doFullDump:183` is `list.add("All Java Properties")`, and the sentence this module
    carried for 327 tickets said that printing a hand-chosen table under that heading
    *"would be a fabricated table wearing a measured one's name"*. True — and the
    conclusion that the row cannot run followed only from holding the heading fixed. R1
    changes it, which is four characters, and the table underneath is then labelled as what
    it is.

    Asserted as the pair, because the heading alone would pass with ij1's table absent and
    the table alone would pass under ij1's heading.
    """
    assert java_properties.FULL_DUMP_HEADING == "All Python Properties"
    assert "Java" not in java_properties.FULL_DUMP_HEADING
    # And the refusal is gone, with no residue: the sentence, the raiser and the gap entry.
    assert not hasattr(java_properties, "NOT_TRANSCRIBED_SENTENCE")
    assert not hasattr(java_properties, "MENU_GAPS")
    executer._register_command_modules()
    assert "ImageJ Properties" not in executer.MECHANISM_GAPS


def test_the_property_keys_are_run_s_order_and_one_of_them_is_mac_only():
    keys = [key for key, _ in java_properties.PROPERTY_KEYS]
    assert keys[:3] == ["java.version", "java.vendor", "mrj.version"]
    assert keys[-1] == "java.io.tmpdir"
    assert [key for key, cond in java_properties.PROPERTY_KEYS
            if cond is not None] == ["mrj.version"]
    assert len(keys) == len(set(keys)) == 18


def test_list_monitors_compares_with_the_previous_only_and_is_silent_on_one_screen():
    """`listMonitors:138-159` — three readings, each of which a set-based rewrite loses."""
    out = []
    # `n>1` at `:155`: one screen prints nothing at all, not even `Monitor1:`.
    java_properties.list_monitors([(0, 0, 2560, 1440)], out)
    assert out == []
    # Two screens print both, in the toolkit's order.
    java_properties.list_monitors([(0, 0, 2560, 1440), (2560, 0, 1920, 1080)], out)
    assert out == ["  Monitor1: x=0,y=0,width=2560,height=1440",
                   "  Monitor2: x=2560,y=0,width=1920,height=1080"]
    # `bounds2` is the **previous** rectangle, not a set: A, B, A survives as three.
    out = []
    a, b = (0, 0, 100, 100), (100, 0, 100, 100)
    java_properties.list_monitors([a, b, a], out)
    assert len(out) == 3
    # ...and A, A, B as two, because the repeat is adjacent.
    out = []
    java_properties.list_monitors([a, a, b], out)
    assert len(out) == 2
    # The cap at `:149` drops the eleventh silently.
    out = []
    java_properties.list_monitors([(i, 0, 1, 1) for i in range(20)], out)
    assert len(out) == java_properties.MAX_MONITORS == 10


def test_the_prefs_block_is_fourteen_lines_over_thirteen_fields():
    """`:100-113` — and `useInvertingLut` is printed **twice**, at `:108` and `:110`.

    ij1's duplicate, reproduced rather than tidied (ADR 0005): a port that printed thirteen
    lines would differ from ij1 in a way a user can see. The two lines always agree, because
    they read one bit.
    """
    block = java_properties.JavaProperties()._prefs_block()
    labels = [label for label, _ in block]
    assert len(labels) == 14
    assert len(set(labels)) == 13
    assert labels.count("useInvertingLut") == 2
    assert labels[7:11] == ["requireControlKey", "useInvertingLut",
                            "antialiasedTools", "useInvertingLut"]
    values = dict(block)
    assert all(isinstance(v, bool) for v in values.values())
    # The four bits #648 added, read through the same word every other bit here is.
    for bit in (prefs.ONE_HUNDRED_PERCENT_BIT, prefs.BLACK_CANVAS_BIT,
                prefs.REQUIRE_CONTROL_BIT, prefs.NO_POINT_LABELS_BIT):
        assert bit in prefs.OPTIONS_BITS and bit not in prefs.OPTIONS2_BITS
    # `NO_POINT_LABELS` is the block's one unloaded bit, so its printed value is the
    # declaration however `IJ_Prefs.txt` is set — `ANTIALIASED_TOOLS`' trap inverted.
    assert prefs.NO_POINT_LABELS_BIT.loaded is False
    assert prefs.bit(prefs.NO_POINT_LABELS_BIT) is False


def test_the_properties_row_runs_and_leaves_the_window_the_reference_recorded(app):
    """**#150's landing rule**: a row that refused before this ticket now runs, cell asserted.

    `docs/wayfinder/command-effects.tsv:398` is read rather than retyped, and both specimens
    are read because the two agreeing is what makes this an invariant-tier cell. The
    `Results` half of `wins=` is another window this row does not open, so the **delta** is
    derived off the reference's own `obs` term — `tests/test_text_window.py`'s arrangement
    for the same reason.

    The listener is the application's seam with the `show()` taken out, so what is exercised
    is `JavaProperties.run`'s eighty statements end to end and the `TextWindow` constructor.
    **Not one value is asserted**, which is this row's own constraint and not laziness: four
    of its lines carry an absolute user path and `tools/redaction_sweep.py --check` greps
    every tracked file for those, so the assertions below are the window's *shape*.
    """
    import tools.command_survey as survey

    row = {r["label"]: r for r in survey.effects()}["ImageJ Properties"]
    assert row["klass"] == "ij.plugin.JavaProperties"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Properties"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Properties"
    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [t for t in after.split("|") if t not in before.split("|")]
    assert gained == [java_properties.WINDOW_TITLE]

    from pyfiji.ij1 import gui, text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    saved = (gui.screen_bounds_listener, gui.max_window_bounds_listener,
             gui.screen_device_bounds_listener, text_window.show_listener)
    gui.screen_bounds_listener = lambda: (0, 0, 2560, 1440)
    gui.max_window_bounds_listener = lambda: (0, 0, 2560, 1392)
    gui.screen_device_bounds_listener = lambda: ((0, 0, 2560, 1440),)
    text_window.show_listener = listener
    try:
        executer._register_command_modules()
        assert executer.COMMANDS["ImageJ Properties"][0] is java_properties.MENU_COMMAND
        plugin = java_properties.JavaProperties()
        returned = plugin.run("")
        assert built and returned is built[0]
        assert (returned.windowTitle(), returned.width(), returned.height()) == (
            java_properties.WINDOW_TITLE, java_properties.WINDOW_WIDTH,
            java_properties.WINDOW_HEIGHT)

        lines = plugin.lines
        # Every line is either blank, the heading, or indented by exactly two spaces —
        # `:183` against `:178`/`:187`, and it is what makes the dump read as indented.
        for line in lines:
            assert line == "" or line == java_properties.FULL_DUMP_HEADING or (
                line.startswith("  ") and not line.startswith("   ")), repr(line)
        assert lines.count("") == 5, ":51, :63, :82, :94, :182"
        assert lines[-len(system_properties.properties()) - 2] == ""
        assert lines[-len(system_properties.properties()) - 1] == \
            java_properties.FULL_DUMP_HEADING
        # The eleven `IJ.getDir` lines, in `GET_DIR_TITLES`' order and nowhere else.
        dir_lines = [i for i, line in enumerate(lines) if line.startswith('  IJ.getDir(')]
        assert len(dir_lines) == 11
        assert dir_lines == list(range(dir_lines[0], dir_lines[0] + 11))
        for title, i in zip(java_properties.GET_DIR_TITLES, dir_lines):
            assert lines[i].startswith(f'  IJ.getDir("{title}"): ')
        # R1's two dropped `IJ.` lines and three dropped keys are absent by name.
        text = "\n".join(lines)
        assert "isJava18" not in text
        for java_name in system_properties.DROPPED:
            assert f"  {java_name}: " not in text, java_name
        # One screen, so `:121`'s arm and an empty monitor block.
        assert "  Screen size: 2560x1440" in lines
        assert not [line for line in lines if line.startswith("  Monitor")]
    finally:
        for win in built:
            win.close()
        (gui.screen_bounds_listener, gui.max_window_bounds_listener,
         gui.screen_device_bounds_listener, text_window.show_listener) = saved


def test_the_row_logs_instead_of_opening_a_window_when_there_is_no_application():
    """`:131-135`, the `IJ.getInstance()==null` fork — **the only route this class has to a
    window PyFiji could reach that is not a `TextWindow`**, and not the route a click takes.

    `Executer` runs from a live frame and the committed cell proves it by recording
    `Properties` rather than `Log`. Driven here because the arm is reachable from Python and
    because `IJ._has_application()` is exactly `text_window.show_listener is not None`, so
    with the seam unset the whole report goes to `IJ.log` and `run` returns `None` — which
    is what ij1's method does, its `TextWindow` local being the only thing it drops.
    """
    from pyfiji.ij1 import gui, text_window

    logged = []
    saved = (gui.screen_bounds_listener, gui.max_window_bounds_listener,
             gui.screen_device_bounds_listener, text_window.show_listener,
             IJ.log_listener)
    gui.screen_bounds_listener = lambda: (0, 0, 2560, 1440)
    gui.max_window_bounds_listener = lambda: (0, 0, 2560, 1392)
    gui.screen_device_bounds_listener = lambda: ((0, 0, 2560, 1440),)
    text_window.show_listener = None
    IJ.log_listener = logged.append
    try:
        plugin = java_properties.JavaProperties()
        assert plugin.run("") is None
        assert logged == plugin.lines
    finally:
        (gui.screen_bounds_listener, gui.max_window_bounds_listener,
         gui.screen_device_bounds_listener, text_window.show_listener,
         IJ.log_listener) = saved


# ---------------------------------------------------------------------------
# ij.plugin.EventListener
# ---------------------------------------------------------------------------

def test_the_ij_event_constants_are_the_interfaces_order_and_not_the_switchs():
    """`IJEventListener.java:8-13` against `EventListener.java:23-48`.

    The switch tests foreground, background, tool, picker, log-window; the constants run
    foreground, background, **picker, log-window, tool**. A transcription numbered by the
    arms' order would put `TOOL_CHANGED` at 2, which is `COLOR_PICKER_CLOSED`.
    """
    assert (event_listener.FOREGROUND_COLOR_CHANGED,
            event_listener.BACKGROUND_COLOR_CHANGED,
            event_listener.COLOR_PICKER_CLOSED,
            event_listener.LOG_WINDOW_CLOSED,
            event_listener.TOOL_CHANGED) == (0, 1, 2, 3, 4)


def test_the_nine_sentences_this_class_would_log():
    """`:24-91`, every message builder, including the two that are not `IJ.log`'s shape."""
    # `Color.getRGB()` carries alpha 255, so `toHexString` is eight characters and the
    # slice is always the six RGB digits — which is why this takes the packed int.
    assert event_listener.colour_changed("foreground", 0xFF00FF00) == \
        "Changed foreground color to #00ff00"
    assert event_listener.colour_changed("background", 0xFFFFFFFF) == \
        "Changed background color to #ffffff"
    assert event_listener.tool_changed("rectangle") == "Switched to the rectangle tool"
    assert event_listener.tool_changed("Circle_Tool") == "Switched to the Circle_Tool"
    assert event_listener.color_picker_closed() == "Color picker closed"
    assert event_listener.log_window_closed_status() == \
        "Log window closed; EventListener stopped"
    assert event_listener.image_event("opened", "blobs.gif", True) == \
        'Image opened: "blobs.gif" (EDT)'
    assert event_listener.image_event("saved", "s.tif", False) == \
        'Image saved: "s.tif" (not EDT)'
    # The sentence says *executed* where the method is `commandExecuting`, and it ends with a
    # stray ` command` after the closing quote. Both ij1's.
    assert event_listener.command_executing("8-bit") == \
        ('Command executed: "8-bit" command', "8-bit")
    assert event_listener.roi_modified("s.tif", 2) == "ROI modified: s.tif, MOVED"
    # No `default:` arm, so the initialiser shows; and a null image prints the empty string.
    assert event_listener.roi_modified("s.tif", 99) == "ROI modified: s.tif, UNKNOWN"
    assert event_listener.roi_modified(None, 6) == "ROI modified: , DELETED"


def test_the_monitor_events_row_runs_and_the_cell_cannot_tell_it_from_a_one_line_stub():
    """**The inverse of the test that stood here**, which asserted that the row refuses four
    statements above a line PyFiji could write. [#538](https://github.com/aseeber/PyFiji/issues/538)
    wrote the four statements.

    The committed cell is `command-effects.tsv:393` — `wins=Results|Log;
    log=EventListener started \\n` — and `:19`'s log line is the **last** statement of `run`,
    so a method that logged and did nothing else would reproduce the cell exactly. That is
    why this asserts the registries as well: #150's landing rule asks for the cell, and here
    the cell is the weaker half of the question. `tests/test_event_listener.py` grades what
    the four registries then *do*.
    """
    executer._register_command_modules()
    before = len(IJ.logs)
    sizes = (len(IJ.event_listeners), executer.get_listener_count(),
             len(image_plus.get_listeners()), len(roi.get_roi_listeners()))

    listener = event_listener.EventListener()
    listener.run("")

    assert IJ.logs[before:] == ["EventListener started"]           # :19, the cell
    assert (len(IJ.event_listeners), executer.get_listener_count(),
            len(image_plus.get_listeners()),
            len(roi.get_roi_listeners())) == tuple(n + 1 for n in sizes)
    assert all(listener in registry for registry in
               (IJ.event_listeners, image_plus.get_listeners(),
                roi.get_roi_listeners()))                          # :15, :17, :18

    # `:41-47` is the only way a session ends, and the only caller of the four `remove_*`
    # methods in the tree. Called directly here because the one statement that reaches it is
    # `ui/text_window.close`'s `Log` arm, which wants a window.
    listener.event_occurred(event_listener.LOG_WINDOW_CLOSED)
    assert (len(IJ.event_listeners), executer.get_listener_count(),
            len(image_plus.get_listeners()),
            len(roi.get_roi_listeners())) == sizes
    assert IJ.statuses[-1] == "Log window closed; EventListener stopped"   # :46


# ---------------------------------------------------------------------------
# ij.plugin.frame.Commands and ij.plugin.frame.MemoryMonitor
# ---------------------------------------------------------------------------

def test_reset_puts_the_divider_first_and_caps_the_favourites():
    rows = frame_commands.reset_list()
    assert rows[0] == frame_commands.DIVIDER
    assert len(frame_commands.DIVIDER) == 15
    assert rows[1:] == frame_commands.DEFAULT_COMMANDS
    assert len(rows) == 12 <= frame_commands.MAX_COMMANDS


def test_a_stored_command_list_is_accepted_only_if_a_divider_is_in_its_first_twenty():
    """`Commands.java:43-57` — the shape test is the whole validation.

    And the truncation applies to the **scan**, so a divider at index 20 of a longer
    preference is not found and the value is discarded whole.
    """
    stored = "Open...,---------------,Blobs"
    assert frame_commands.stored_list(stored) == \
        ("Open...", frame_commands.DIVIDER, "Blobs")
    assert frame_commands.stored_list("Open...,Blobs") == frame_commands.reset_list()
    assert frame_commands.stored_list(None) == frame_commands.reset_list()
    late = ",".join(["x"] * frame_commands.MAX_COMMANDS + [frame_commands.DIVIDER])
    assert frame_commands.stored_list(late) == frame_commands.reset_list()


def test_both_plug_in_frame_rows_run_and_neither_sentence_is_left_standing():
    """**Two rows until [#535](https://github.com/aseeber/PyFiji/issues/535), one after it,
    and none after [#657](https://github.com/aseeber/PyFiji/issues/657).**

    `Commands...` and `Monitor Memory...` were a matched pair — both `PlugInFrame` subclasses,
    both refusing at `super(title)`, both with a window title that is not their label — and
    #535 built one of them. What separated them was **not** the window, which is why the pair
    came apart on a ticket that wrote no window class: `MemoryMonitor`'s constructor *never
    returns* (`while (!done)` at `MemoryMonitor.java:64-70`), so its row needed a thread and a
    plot where this one needed a list and a button.

    **That sentence named the right two things and neither was paid by a transcription.**
    The thread is #646's timer ruling and the plot is `raster_painter`, which had existed
    since #526 and whose one unmeasured case — the half-integer Bresenham step — was the
    actual blocker. So the pair came apart twice, 122 tickets apart, and on neither occasion
    was the `PlugInFrame` the reason.

    Both departures are asserted as the shape this file uses for one — a `getattr` probe for
    the sentence that is gone, rather than an absence nobody looks for.
    """
    executer._register_command_modules()
    for module, title in ((frame_commands, "Commands"), (memory_monitor, "Memory")):
        assert getattr(module, "NOT_TRANSCRIBED_SENTENCE", None) is None, (
            f"{module.__name__}'s row runs, so the sentence is gone rather than left "
            "standing and unread")
        assert module.WINDOW_TITLE == title
        # The pair's third shared property, and the one neither landing changed: the
        # window's title is not the row's label, so a port that registered the label would
        # have produced a `wins=` cell one word wrong on both rows. They differ in *how*
        # — `Commands...` is the title plus an ellipsis, `Monitor Memory...` shares no
        # prefix with `Memory` at all — so the assertion is inequality and not a prefix
        # test, which the second row would pass for the wrong reason.
        assert module.WINDOW_TITLE not in module.MENU_ROWS
        assert all(label != module.WINDOW_TITLE for label in module.MENU_ROWS)


def test_the_memory_monitors_buffer_is_the_plots_width_plus_one():
    """`MemoryMonitor.java:12-13,61` — the ring buffer is a pixel per sample.

    So the window holds `WIDTH * LOOP_WAIT_MS` milliseconds of history, which is what makes
    the 50 ms wait a fact about the plot rather than a throttle.
    """
    assert (memory_monitor.WIDTH, memory_monitor.HEIGHT) == (250, 90)
    assert memory_monitor.LOOP_WAIT_MS == 50
    assert memory_monitor.DEFAULT_MAX == 20 * 1024 * 1024
    assert memory_monitor.WINDOW_TITLE != "Monitor Memory..."


# ---------------------------------------------------------------------------
# ij.plugin.ControlPanel
# ---------------------------------------------------------------------------

def test_the_panels_tree_is_pyfijis_own_menu_bar_keyed_on_the_action_command():
    """`doRootFromMenus` and `recurseSubMenu` over the tree PyFiji actually builds.

    The root's name is `"Control Panel"` and never `"ImageJ Menus"` (`argLength` has no
    writer), the top level is the bar's menus in order, separators are gone from the leaves,
    and a submenu is a node with a list where a leaf is a node with `None`.
    """
    root = control_panel.root_from_menus(menus.menu_bar())
    assert root[0] == control_panel.ROOT_LABEL == "Control Panel"
    names = [name for name, _ in root[1]]
    assert names[:3] == ["File", "Edit", "Image"]
    assert names == [menu.label for menu in menus.menu_bar().menus]

    def leaves(children):
        for name, kids in children:
            if kids is None:
                yield name
            else:
                yield from leaves(kids)

    every = list(leaves(root[1]))
    assert "-" not in every, "a separator is not a leaf (:126)"
    assert "8-bit" in every


def test_a_row_with_an_action_command_is_spelled_by_it_and_not_by_its_label():
    """`:120`'s `getActionCommand()`, which is #169's finding reaching a second reader.

    `Menus.addExample` is the only `setActionCommand` caller in ij1, so a `Help > Examples`
    row carries a *filename* there — and this panel's tree spells it that way while the menu
    bar spells it with the label.
    """
    bar = menus.menu_bar()
    item = menus.MenuItem("Plasma Cloud", action_command="Plasma_Cloud.js")
    holder = menus.Menu("Examples")
    holder.add(item)
    holder.add(menus.MenuItem("-"))
    assert control_panel.recurse_sub_menu(holder) == [("Plasma_Cloud.js", None)]
    assert control_panel._sends(item) == "Plasma_Cloud.js"
    assert control_panel._sends(menus.MenuItem("8-bit")) == "8-bit"
    assert bar is menus.menu_bar(), "the bar is cached, as Menus.getCommands is"


def test_an_empty_submenu_is_still_a_node_and_reload_plugins_is_dead_on_this_install():
    """`:116-117` returns from the recursion after the caller has made the node.

    And `treeCommands`' one special case classifies nothing here: the running Fiji has no
    `Reload Plugins` row at all, which `docs/wayfinder/command-inventory.tsv` says by having
    none.
    """
    holder = menus.Menu("Shortcuts")
    holder.add(menus.Menu("Empty"))
    assert control_panel.recurse_sub_menu(holder) == [("Empty", [])]
    root = control_panel.root_from_menus(menus.menu_bar())
    assert control_panel.tree_commands(root) == {}
    # The remap itself, over a tree that does have the row.
    with_reload = ("Control Panel",
                   [("Plugins", [("Utilities", [(control_panel.RELOAD_PLUGINS_LABEL,
                                                 None)])])])
    assert control_panel.tree_commands(with_reload) == \
        {"Reload Plugins": control_panel.RELOAD_PLUGINS_ACTION}


def test_the_control_panel_row_reaches_its_window_and_the_guard_is_still_reachable():
    """**All seven of `load`'s statements run** as of
    [#631](https://github.com/aseeber/PyFiji/issues/631), and the door is the only thing
    that can stop them.

    This test said *"`load`'s four transcribed statements run, and the fifth refuses"* for
    the 252 tickets since #363, and it was the oracle that caught two wrong figures in the
    module's own prose at [#615](https://github.com/aseeber/PyFiji/issues/615) — `load` has
    seven statements and the ledger listed four. What it asserts now is the shape of the
    seam rather than the count: with no `show_listener` installed the row raises a
    `RuntimeError` naming the door, which is a **wiring** fault and deliberately not a
    `NotTranscribed` (`ij1/text_window.open_window`'s ruling). The window itself is
    `tests/test_control_panel.py`.

    The `root==null || getChildCount()==0` guard (`:77`) is reachable rather than defensive:
    an empty bar returns without touching the window, which is what a `MenuBar()` nobody has
    filled is — and it is the one arm that still answers with the door shut.
    """
    executer._register_command_modules()
    assert control_panel.show_listener is None, "conftest shuts this door"
    with pytest.raises(RuntimeError) as excinfo:
        control_panel.ControlPanel().run("")
    assert not isinstance(excinfo.value, NotTranscribed), (
        "a missing door is the application's wiring, not a shortfall in the port")
    assert "control_panel.show_listener" in str(excinfo.value)
    assert control_panel.root_from_menus(menus.MenuBar()) == ("Control Panel", [])
    assert "Control Panel..." not in executer.MECHANISM_GAPS


# ---------------------------------------------------------------------------
# ij.plugin.Benchmark
# ---------------------------------------------------------------------------

def test_sixty_two_operations_is_six_loops_and_the_constant_is_derived():
    """`Benchmark.java:30`'s `ops = 62`, which ij1 types and nothing in ij1 checks."""
    assert benchmark.OPS == 62
    assert benchmark.OPERATION_COUNTS["Rotate"] == len(range(0, 360, 20)) == 18
    assert sum(benchmark.OPERATION_COUNTS.values()) == benchmark.OPS
    assert len(benchmark.RESULTS) == 12
    assert all("|" in row for row in benchmark.RESULTS)
    # The leading space on the single-digit times is what makes `rt.sort("Time")`'s string
    # sort put them first (`:90`).
    assert benchmark.RESULTS[0].startswith(" 6.3|")


@pytest.mark.parametrize("macro", [True, False])
def test_the_benchmark_row_runs_every_one_of_its_sixty_two_operations(app, macro):
    """**The whole of `run` at a size a test can afford — and the two drives differ in
    nothing this method reports.**

    `size` is an instance field in ij1 as well (`:29`), so lowering it is not a stand-in for
    the row — it is the same statements over fewer pixels. What the 5000x5000 image buys is
    the committed clipboard digest, which `docs/wayfinder/utilities-rows.md` §5 records as a
    hand-run reading because it costs 105 s.

    **THIS TEST HAS NOW BEEN RE-POINTED THREE TIMES AND EACH TIME THE PARAMETER MEANT LESS.**
    It began as `(True, "IJ.setAutoThreshold")` and `(False, "floating paste selection")`,
    asserting two different mechanisms on the reading that `ImagePlus.java:2970`'s fork sends
    a *driven* row down the `copyBits` arm for good. It does not — `IJ.run(String,String)`
    clears `macroRunning` three statements from its own end (`IJ.java:324-329`) and
    `analyzeParticles` calls it twice — so #638 collapsed the two sentences into one and kept
    the parameter as a **pass count**, 2 against 1. [#642](https://github.com/aseeber/PyFiji/issues/642)
    built the floating paste, both passes complete, and the count is 62 either way.

    That is not the parameter becoming useless; it is the parameter's *claim* changing from
    *"the two drives stop in different places"* to **"the two drives stop in the same
    place"**, which is a stronger statement and the one a reader of `ImagePlus.paste`'s fork
    most needs. The arms still differ — `test_the_two_arms_of_the_fork_differ_in_what_they_do`
    below is where that is asserted — and what no longer differs is the outcome.

    `b.counter == benchmark.OPS` is the measurement the row's re-filing rested on: 62 is
    derived from `OPERATION_COUNTS` and counted by `showProgress:120`, so the claim *"the
    row stops at `:90`"* was a comparison of two independently produced numbers rather than
    a reading of the source. **The row no longer stops**
    ([#647](https://github.com/aseeber/PyFiji/issues/647)), and the same comparison now says
    something stronger: every one of the 62 is reported *and* `:92`'s closing status line
    quotes the count back, so the number is produced twice inside one drive and compared.

    **THE LAST STATUS LINE IS WHERE `IJ.d2s` AND `ResultsTable.d2s` SEPARATE.** `:84` and
    `:92` are `IJ.d2s(time,1)` and this module called the table's own `d2s` until #647 —
    which sends anything below `1/10^places` exponential. At `size = 8` the elapsed time is
    always under 0.1 s, so this assertion is the one that could see it; at 5000x5000 it is
    14.7 s and could not.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    saved = text_window.show_listener
    text_window.show_listener = listener
    executer._register_command_modules()
    image_plus.reset_clipboard()
    b = benchmark.Benchmark()
    b.size = 8
    before_status = len(IJ.statuses)
    IJ.set_macro_running(macro)
    try:
        b.run("")
    finally:
        IJ.set_macro_running(False)
        text_window.show_listener = saved
        for win in built:
            win.close()
    # `:39`'s status line, `:42`'s image and `:44`'s copy all happened.
    assert IJ.statuses[before_status] == "Creating 8x8 16-bit image"
    board = image_plus.get_clipboard()
    assert board is not None and (board.width, board.height) == (8, 8)
    # And every one of `:30`'s 62 operations was reported (`:96`, `:49`, `:53`, `:59`,
    # `:65`, `:71`), which is the row reaching `:90` and nothing short of it.
    assert b.counter == benchmark.OPS == 62
    assert IJ.statuses[-2] == "!62/62 (Scale)"
    # `:91`'s window, which is the cell's `wins=Benchmark Results` term.
    assert [win.windowTitle() for win in built] == ["Benchmark Results"]
    # `:92`, and the two numbers in it are the row's own: `IJ.d2s` of the elapsed seconds,
    # then `counter` and `size` read back off the instance.
    tail = IJ.statuses[-1]
    assert tail.startswith("!") and "E-" not in tail, "IJ.d2s, not ResultsTable.d2s"
    assert tail.endswith(" seconds to perform 62 operations on a 8x8 16-bit image")


def test_the_benchmark_window_holds_thirteen_rows_in_ij1s_string_sorted_order(app):
    """`:90`'s `rt.sort("Time")` seen from the window, which is the only place a user is.

    Thirteen rows, twelve of them `RESULTS` and one this machine's. The order is
    `String.compareTo` over the `Time` column and not a numeric order, because
    `addValue(String,String)` writes NaN into the numeric column and the text beside it —
    `results_table.ComparableEntry.is_str` then reads all thirteen as strings.
    `docs/wayfinder/results-table.tsv`'s `bench9`, `bench12` and `bench123` cases are the
    same three sorts driven through ij1 itself.

    What is asserted here is the row *this machine* contributes, because it is the only one
    whose position depends on a number this port produced: at `size = 8` the elapsed time is
    a fraction of a second, `:84` renders it `0.0` or `0.1`, `:85` pads it to `" 0.0"`, and
    the leading space puts it **first** — above `" 6.3"`.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    saved = text_window.show_listener
    text_window.show_listener = listener
    executer._register_command_modules()
    b = benchmark.Benchmark()
    b.size = 8
    try:
        b.run("")
        panel = built[0].get_text_panel()
        rows = [panel.get_line(i) for i in range(panel.get_line_count())]
    finally:
        text_window.show_listener = saved
        for win in built:
            win.close()
    assert len(rows) == 13, "twelve reference machines and this one"
    times = [row.split("\t")[1] for row in rows]
    assert times == sorted(times), "String.compareTo order, which is also sorted() here"
    # This machine's row is first, and that is `:85`'s padding rather than its speed.
    assert rows[0].split("\t")[2] .startswith("<<THIS MACHINE (")
    assert times[0].startswith(" 0."), "d2s(elapsed, 1) padded to four characters"
    assert times[1:] == [t.split("|")[0] for t in benchmark.RESULTS], (
        "and RESULTS is already in its own sorted order, which is why ij1 can type it so")


def test_the_benchmark_row_lands_its_window_and_names_the_terms_it_cannot_assert(app):
    """**#150's landing rule**, and the first row in this submenu to meet it with most of
    its cell discharged rather than asserted.

    `docs/wayfinder/command-effects.tsv:400` is read rather than retyped, and both specimens
    are read because the two agreeing is what makes this an invariant-tier cell. The cell has
    five terms:

    * **`wins=Benchmark Results`** — asserted, below, the way `ImageJ Properties` asserts
      its own: the window this row is *responsible for* is the delta of `obs_a`'s
      `before>after`, not the whole `wins=` list, because `Results` is a window this row
      does not open.
    * **`rtn=1886`, `rthead= ,` and `rt=7861e6ca`** — the *system* `ResultsTable` after
      three particle analyses of a 5000x5000 image. Discharged under ADR 0014's third
      discharge, *the row's other terms*, and named here rather than left unmentioned:
      `rtn` needs the 5000x5000 drive (`:42` alone is ~105 s on this box) and `rthead`
      contradicts `docs/wayfinder/ij-prefs-fixture.txt:160`'s `measurements=19`, which only
      a launch settles.
    * **`clip=5000x5000:16:1e28922d`** — the same drive, and already a hand-run reading in
      `docs/wayfinder/utilities-rows.md` §5 with `tests/test_new_image.py` named as its
      oracle.

    The two constants below are what keeps the discharge honest: `PARTICLE_COUNT` is ij1's
    own `:113` expectation and the cell's `rtn`, arrived at two ways, so a port that lost
    the number would fail here even though no test can reach 1886 rows.
    """
    import tools.command_survey as survey

    row = {r["label"]: r for r in survey.effects()}["Benchmark"]
    assert row["klass"] == "ij.plugin.Benchmark"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == (
        "wins=Benchmark Results; rtn=1886; rthead= ,; rt=7861e6ca; "
        "clip=5000x5000:16:1e28922d")
    wins = row["obs_a"].split("; ")[0]
    assert wins == "wins=Results>Benchmark Results"
    before, after = wins[len("wins="):].split(">")
    gained = [t for t in after.split("|") if t not in before.split("|")]
    assert gained == ["Benchmark Results"]
    # The three terms this port cannot reach, read off the cell rather than retyped, so a
    # reference whose figures moved makes somebody look at them again.
    assert "rtn=1886" in row["after_a"]
    assert benchmark.PARTICLE_COUNT == 1886, "ij1's :113 guard and the cell's rtn"
    assert "clip=5000x5000:16:1e28922d" in row["after_a"]

    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    saved_listener = text_window.show_listener
    saved_size = benchmark.DEFAULT_SIZE
    text_window.show_listener = listener
    # Driven through `executer.run` and not by hand — #502's rule and the reason the old
    # version of this assertion could not be written: the label was a `MENU_GAPS` entry, so
    # the registry refused above the guard. `DEFAULT_SIZE` is lowered rather than the
    # instance's `size`, because `run` constructs the plugin itself; `size` is an instance
    # field in ij1 too (`:29`), so this is the same statements over fewer pixels.
    benchmark.DEFAULT_SIZE = 8
    try:
        executer._register_command_modules()
        assert executer.COMMANDS["Benchmark"][0] is benchmark.MENU_COMMAND
        executer.run("Benchmark")
    finally:
        benchmark.DEFAULT_SIZE = saved_size
        text_window.show_listener = saved_listener
        for win in built:
            win.close()
    assert [win.windowTitle() for win in built] == gained


@pytest.mark.parametrize("macro, floats", [(True, False), (False, True)])
def test_the_two_arms_of_the_fork_differ_in_what_they_do(macro, floats):
    """`ImagePlus.java:2970`'s fork, asserted on the one observable that separates the arms.

    The macro arm blits through `copyBits` and leaves the selection holding nothing; the
    clicked arm parks the clipboard on it and snapshots the plane. On `Benchmark`'s image
    both end in the same pixels — `:44`'s `imp.copy()` runs with no selection, so the
    clipboard is the whole plane and either arm writes it back where it came from — which is
    exactly why the difference has to be read off `Roi.clipboard` and not off the pixels.

    Driven through `analyze_particles` rather than through `run`, because `run`'s second and
    third passes clear the flag whatever the first was given: what is parametrised here is a
    single entry into the method, which is the unit the fork actually sees.
    """
    import numpy as np

    from pyfiji.ij1 import roi as roi_module

    executer._register_command_modules()
    image_plus.reset_clipboard()
    imp = image_plus.ImagePlus.from_array(
        "Untitled", np.arange(64, dtype=np.uint16).reshape(8, 8) * 97,
        image_type=image_plus.GRAY16)
    imp.copy()                                        # `:44`, with no selection
    IJ.set_macro_running(macro)
    try:
        imp.paste()                                   # `:97`
    finally:
        IJ.set_macro_running(False)
    assert (imp.roi.clipboard is not None) is floats
    assert (imp.roi.get_paste_mode() != roi_module.NOT_PASTING) is floats


def test_the_paste_the_row_completes_moves_no_pixel_and_that_is_derivable():
    """`:44`'s `imp.copy()` runs with **no selection**, which decides the whole of `:97`.

    The clipboard is therefore the entire plane and carries no roi, so `cr` is
    `(0, 0, w, h)` and `r` is `None` — `ImagePlus.java:2956`'s true arm. With no window
    `srcRect` is the whole image (`:2959`) and `w >= width`, so the centre is the image's and
    the new selection is `(0, 0, w, h)` exactly; `:2979` then writes the plane back onto
    itself at the origin.

    Asserted because a paste that moved pixels here would make every statement below it a
    measurement of the wrong image, and nothing downstream of `:98` could notice.

    **The statement is driven on its own rather than through `analyze_particles`**, which is
    a change [#638](https://github.com/aseeber/PyFiji/issues/638) forced: the method no
    longer stops one statement later, so `:99`'s Gaussian blur runs and the plane this test
    is about has been rewritten by the time the method returns. `:97` is the only statement
    of the claim and `analyze_particles` is its only caller.
    """
    import numpy as np

    executer._register_command_modules()
    image_plus.reset_clipboard()
    imp = image_plus.ImagePlus.from_array(
        "Untitled", np.arange(64, dtype=np.uint16).reshape(8, 8) * 97,
        image_type=image_plus.GRAY16)
    imp.copy()                                            # `:44`, with no selection
    before = np.array(imp.plane(), copy=True)
    assert imp.roi is None

    IJ.set_macro_running(True)
    try:
        imp.paste()                                       # `:97`
    finally:
        IJ.set_macro_running(False)

    assert np.array_equal(imp.plane(), before), "`:97` wrote the plane back onto itself"
    assert imp.roi.bounds_rect() == (0, 0, 8, 8), "and `:2967` made the selection the image"


def test_a_512_square_rgb_image_goes_to_a_different_class_and_says_so():
    """`:35-38`'s delegate arm, which neither committed cell reaches.

    Filed as its own sentence rather than as the row's mechanism, because
    `ij.plugin.filter.Benchmark` is a different class in a different package and this row is
    filed under the arm both specimens measured.
    """
    from pyfiji.ij1.window_manager import WindowManager

    imp = IJ.create_image("rgb", "RGB black", 512, 512, 1)
    WindowManager.set_current_image(imp)
    try:
        with pytest.raises(NotTranscribed) as excinfo:
            benchmark.Benchmark().run("")
        assert "ij.plugin.filter.Benchmark" in str(excinfo.value)
        assert "floating paste selection" not in str(excinfo.value)
    finally:
        WindowManager.set_current_image(None)


def test_show_progress_reports_the_moving_dot_this_class_is_the_first_caller_of():
    """`:119-124`, and the arm `IJ.show_progress_index` flattened until #321.

    A negative index negates the fraction (`ProgressBar.java:119-122`), which
    `progress_bar.show` reads as *dual display* — the moving dot. Asserted through the bar's
    own state, because that is where the observable is.
    """
    b = benchmark.Benchmark()
    b.counter = 0
    before = len(IJ.progress)
    b.show_progress("Median")
    assert IJ.statuses[-1] == "!1/62 (Median)"
    assert IJ.progress[before] == -(0.0 + 1 + 1) / 62 == -2 / 62
    # A one-character message drops the parentheses (`:121`, `length()>1` and not `>0`).
    b.show_progress("x")
    assert IJ.statuses[-1] == "!2/62"
    # `now_ms` past the 90 ms throttle, so the bar reports it would repaint as well as
    # holding the state — `progress_bar.show`'s fourth step.
    bar = progress_bar.ProgressBar()
    assert bar.show(IJ.progress[before], now_ms=100) is True
    assert bar.dual_display is True and bar.slow_x == pytest.approx(2 / 62)
    assert bar.fast_x == 0.0, "a negative report resets the inner bar (:85-87)"


def test_the_negative_index_arm_of_show_progress_index_and_the_zero_guard_together():
    """`IJ.showProgress(int,int)`, both guards, in ij1's own order.

    `wasNegative` is captured before the division and `finalIndex == 0` is tested after it,
    so a zero final index erases the bar whatever the sign was.
    """
    before = len(IJ.progress)
    IJ.show_progress_index(-3, 62)
    IJ.show_progress_index(3, 62)
    IJ.show_progress_index(-3, 0)
    assert IJ.progress[before:] == [-4 / 62, 4 / 62, -1.0]


# ---------------------------------------------------------------------------
# ij.plugin.CommandFinder — the one row that runs
# ---------------------------------------------------------------------------

def test_find_commands_opens_the_finder_and_keeps_it_in_ij1s_static():
    """`CommandFinder.java:436-481`'s build arm, through the seam `ui/` installs.

    The window is whatever the listener returns — held opaquely, `ImagePlus.win`'s contract —
    and the argument goes with it, because ij1 puts the initial search in the prompt.
    """
    executer._register_command_modules()
    opened = []
    sentinel = object()
    command_finder.show_listener = lambda query: (opened.append(query), sentinel)[1]
    executer.run("Find Commands...")
    assert opened == [""]
    assert command_finder.frame is sentinel


def test_a_second_click_raises_the_window_it_finds_rather_than_building_another():
    """`:441-442`'s `toFront` arm, which is why the static exists at all."""
    executer._register_command_modules()
    fronted = []

    class Window:
        def to_front(self):
            fronted.append(self)

    window = Window()
    opened = []
    command_finder.show_listener = lambda query: (opened.append(query), window)[1]
    executer.run("Find Commands...")
    executer.run("Find Commands...")
    assert opened == [""], "the second click built nothing"
    assert fronted == [window]
    # A non-empty argument takes the rebuild arm instead — the divergence
    # `ui/command_finder.search` rules. No row sends one: `executer.run` passes the table's
    # argument, which is `""`, so this arm is reachable only by calling the class.
    command_finder.CommandFinder().run("gauss")
    assert opened == ["", "gauss"]


def test_the_main_window_installs_the_seam_and_the_row_opens_the_real_finder(app):
    """The row, end to end, against a real `MainWindow` and a real Qt window.

    Three things at once, because they are one claim: the seam is installed at build time,
    a click reaches `ui/main_window._open_finder_window`, and what comes back is the window
    the effect reference saw — `command-effects.tsv:390`'s `wins=Results|Command Finder`,
    which is a `WindowManager` non-image title and therefore this window's registration.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    assert command_finder.show_listener == win._open_command_finder
    assert command_finder.frame is None
    executer.run("Find Commands...")
    finder = command_finder.frame
    assert finder is win.command_finder
    assert finder.isVisible()
    assert finder.windowTitle() == "Command Finder"
    # Membership by **identity** and not by title: `WindowManager`'s non-image list is
    # process-wide and no fixture clears it, so a title test here would be answered by some
    # other module's finder — three of them build one. `_no_leaked_finder_door` clears the two
    # doors this ticket added and leaves that list alone, which is the pre-existing state.
    assert finder in WindowManager.get_all_non_image_windows()
    # A second click raises it and builds nothing — through the real static this time.
    executer.run("Find Commands...")
    assert command_finder.frame is finder
    # And `dispose`'s half PyFiji can honour: hiding clears the static, so the next click
    # goes back through the listener rather than raising a window nobody can see.
    finder.hide()
    assert command_finder.frame is None
    assert finder not in WindowManager.get_all_non_image_windows()


def test_with_no_listener_the_row_says_which_two_ways_there_are_to_install_one():
    """The unset-door message, `image_plus.show`'s shape.

    A `RuntimeError` and deliberately not a `NotTranscribed`: the row **is** built, and
    filing a missing seam as PyFiji's shortfall would put a working row in the backlog.
    """
    executer._register_command_modules()
    command_finder.show_listener = None
    with pytest.raises(RuntimeError) as excinfo:
        command_finder.CommandFinder().run("")
    assert "command_finder.show_listener is unset" in str(excinfo.value)
    assert not isinstance(excinfo.value, NotTranscribed)
