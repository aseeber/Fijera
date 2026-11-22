"""One class, seven rows, one subsystem — #305.

`ij.plugin.Commands` is ij1's File-and-Window-menu lobby: eleven `cmd.equals` arms, ten menu
rows, three of them built since #15/#43/#93. The seven that were left are
[#305](https://github.com/aseeber/PyFiji/issues/305)'s, and the finding is that **not one of
them is blocked inside `Commands.java`** — every arm is between two and 37 lines, every one
reads clean, and every one stops one call below the class at the same kind of absence.
`docs/wayfinder/commands-lifecycle.md` is the reading.

WHY THIS FILE IS MOSTLY SOURCE READINGS AND NOT CELL COMPARISONS
===============================================================
Every other row-building ticket's tests end in a whole-cell comparison against
`command-effects.tsv`. Seven refusals cannot: a refused row produces no cell, and asserting
that PyFiji does nothing would pass with the module deleted — `CONTEXT.md`'s twenty-ninth
caution, an expectation moving with its subject.

So the evidence here is the other kind ADR 0014 allows, and it is used in three shapes:

* **Against ij1's own source**, sliced out of the tree rather than transcribed into a test, so
  an upgrade that changes an arm fails here instead of leaving a stale sentence. That is
  `test_simple_commands.RUN_BODY`'s arrangement and the two findings in §3 of the wayfinder
  note are asserted this way — `close`'s dead conjunct and `closeAll`'s cleared `changes`.
* **Against the reference's *metadata***, which a refusal does not erase: `File ▸ Quit`'s
  `NOT RUN` and `Startup Macros...`'s 115 ms with an empty observable are both readings of a
  cell that exists, and both say something a refusal has to be consistent with.
* **Against the registry**, in both directions: every gap key is a label the command table
  really draws, and every gap sentence names exactly one declared mechanism.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import commands, executer, file_saver, menus       # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "Commands.java").read_text(encoding="utf-8")

#: `run`'s body alone, `Commands.java:17-48`. Sliced for `test_simple_commands.RUN_BODY`'s
#: reason and with the same hazard in mind: `closeImage` and `openStartupMacros` further down
#: the file contain no `cmd.equals`, so the whole-file regex happens to agree here — which is
#: exactly why the slice is taken anyway rather than trusted to keep agreeing.
RUN_BODY = JAVA.split("public void run(String cmd)")[1].split("void revert()")[0]

#: `close()`'s body, `Commands.java:79-92` — the five-arm ladder §3.1 is about.
CLOSE_BODY = JAVA.split("\tvoid close() {")[1].split("\n\t}")[0]

#: `closeAll()`'s body, `Commands.java:95-131`.
CLOSE_ALL_BODY = JAVA.split("public static boolean closeAll() {")[1].split("\n\t}")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The rows of #305's seven that still refuse, `label -> argument`. Not a hand-written
#: subset: `test_the_gap_labels_are_the_command_tables_own` derives the same pairing out of
#: `menus.get_commands()` and fails if this and the table come apart.
# Batch 11 (`B11-1`): `Startup Macros...` (`"startup"`) landed, emptying `GAPS`.
GAPS = {}

#: The seven of #305's seven that have since landed — `label -> argument`, derived against
#: the command table beside `GAPS` in §2 so that the partition of this class's rows is
#: asserted rather than split by hand. `Close` and `Close All` are
#: [#501](https://github.com/aseeber/PyFiji/issues/501)'s, `Revert` is
#: [#510](https://github.com/aseeber/PyFiji/issues/510)'s, `Save` is
#: [#517](https://github.com/aseeber/PyFiji/issues/517)'s, `Put Behind [tab]` is
#: [#613](https://github.com/aseeber/PyFiji/issues/613)'s, `Quit` is
#: [#630](https://github.com/aseeber/PyFiji/issues/630)'s, and `Startup Macros...` is
#: Batch 11 (`B11-1`)'s.
LANDED = {"Close": "close", "Close All": "close-all", "Revert": "revert",
          "Save": "save", "Put Behind [tab]": "tab", "Quit": "quit",
          "Startup Macros...": "startup"}


# ---------------------------------------------------------------------------
# 1. ij1's own chain, read rather than remembered
# ---------------------------------------------------------------------------

def test_the_dispatch_answers_every_argument_ij1s_own_chain_does():
    """A ratchet against the failure an eleven-arm `else if` invites: a dropped arm.

    ij1's arguments are read out of the Java rather than listed here, so an upgrade that adds
    one fails this test instead of leaving a silent hole. The module docstring records that
    this list has been wrong twice already (#15) — it named `about` and `search`, which belong
    to `ij.plugin.SimpleCommands`, and it omitted `close-all` and `ij`.
    """
    equals = set(re.findall(r'cmd\.equals\("([^"]+)"\)', RUN_BODY))
    assert len(equals) == 11, "ij1's own count of equality arms"
    built = set(commands.MENU_ROWS.values())
    # Batch 11 (`B11-1`): `"startup"` now runs alongside the other nine menu rows.
    assert built == {"undo", "open", "new", "close", "close-all", "revert", "save", "tab",
                     "quit", "startup"}
    # `ij` is the one argument with no menu row, so it is in neither table and in the chain.
    # It **runs** as of [#630](https://github.com/aseeber/PyFiji/issues/630) all the same —
    # `imagej.to_front` had been both of its statements since `Window ▸ Main Window [enter]`
    # — which is why the two assertions below say different things: one is about the tables
    # and the other is about the ladder.
    assert equals == built | set(commands.NOT_TRANSCRIBED) | {"ij"}
    assert "ij" not in built
    assert "ij" not in commands.NOT_TRANSCRIBED, (
        "an argument with no row must not put a mechanism in the queue: nothing would be "
        "waiting behind it")


def test_the_batch_mode_conjunct_at_82_decides_nothing():
    """§3.1 — `close`'s five-arm ladder is a one-arm ladder, and the redundancy is ij1's.

    Derived, not restated. The ladder's first arm and its terminal `else` are asserted to be
    the *same call*, and the three arms between them are asserted to test for three classes
    none of which an `ImageWindow` is. Given those two, the `Interpreter.isBatchMode()`
    conjunct can only be true where the answer is already `closeImage(imp)` — so it changes
    the outcome for no window there is, in ij1 and not merely here.

    The consequence is a pricing error this kills: `ij.macro.Interpreter` is a declared
    mechanism with rows waiting on it, and a reader pricing `File ▸ Close` off a search for
    the interpreter's name would add one more. `mechanism_reach`'s `name` column is that
    search, and is why it is called *the sketch*.
    """
    arms = [line.strip() for line in CLOSE_BODY.splitlines() if line.strip()]
    first = arms.index("if (win==null || (Interpreter.isBatchMode() "
                       "&& win instanceof ImageWindow))")
    assert arms[first + 1] == "closeImage(imp);"
    assert arms[-2] == "else" and arms[-1] == "closeImage(imp);"
    # The three arms in between, and the classes they test for.
    middle = " ".join(arms[first + 2:-2])
    tested = set(re.findall(r"win instanceof (\w+)", middle))
    assert tested == {"PlugInFrame", "PlugInDialog", "TextWindow"}
    assert "ImageWindow" not in tested, (
        "if a middle arm ever tested for an ImageWindow the conjunct would start deciding "
        "something, and this reading would be wrong")
    # And ij1's own class graph agrees the three are disjoint from ImageWindow: each of them
    # extends something else, so no ImageWindow can satisfy a middle arm.
    for name, package in (("PlugInFrame", "plugin/frame"), ("PlugInDialog", "plugin/frame"),
                          ("TextWindow", "text")):
        source = (IJ1 / package / f"{name}.java").read_text(encoding="utf-8")
        declaration = re.search(rf"public class {name} extends (\w+)", source)
        assert declaration and declaration.group(1) != "ImageWindow", name


def test_close_all_clears_changes_before_every_close():
    """§3.3 — so `ImageWindow.close`'s per-window save prompt is unreachable from this row.

    The order is the whole claim and it is what makes `File ▸ Close` and `File ▸ Close All`
    want different halves of one absent method: reversed, every image with unsaved changes
    would raise its own dialog and the `GenericDialog` above would be asking twice.

    Asserted as an index comparison inside `closeAll`'s body rather than as a substring of the
    file, because both statements appear elsewhere in ij1 and a file-wide search would pass on
    two unrelated lines.
    """
    body = CLOSE_ALL_BODY
    assert body.index("imp.changes = false;") < body.index("imp.close();")
    # The one dialog, and the conjunct that made the reference's cell dialogless.
    assert "imagesWithChanges>0 && !IJ.macroRunning()" in body
    assert "new GenericDialog(\"Close All\")" in body


def test_prefs_closing_all_is_written_in_two_files_and_read_in_one():
    """§3.4 — the flag `closeAll` sets is obeyed 300 lines into another class.

    Walked over the whole ij1 tree rather than asserted about `Commands.java`, because the
    finding is about where the readers *are not*: a second reader appearing anywhere would be
    a different fact about the flag and this is the only thing that would say so.
    """
    sites = {}
    for path in sorted(IJ1.rglob("*.java")):
        hits = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
                if "closingAll" in line]
        if hits:
            sites[path.name] = hits
    assert set(sites) == {"Commands.java", "Prefs.java", "WindowManager.java"}
    assert sites["Prefs.java"] == ["public static boolean closingAll;"]
    assert all(line.startswith("Prefs.closingAll =") for line in sites["Commands.java"])
    reads = [line for line in sites["WindowManager.java"]
             if not line.startswith("Prefs.closingAll =")]
    assert reads == ["if (imageList.size()>1 && !Prefs.closingAll) {"]


def test_the_other_class_called_commands_is_told_apart_by_a_title_string():
    """§3.2 — `:84` special-cases a class whose only relationship to this one is its name.

    Two facts, and the second is what makes the first more than trivia: ij1 tests a *title*
    where a package or a type would do, and PyFiji's own command table already holds both
    classes under two labels, so the collision is live here rather than only in the Java.
    """
    assert '!"Commands".equals(((PlugInFrame)win).getTitle())' in CLOSE_BODY
    other = (IJ1 / "plugin" / "frame" / "Commands.java").read_text(encoding="utf-8")
    assert "public class Commands extends PlugInFrame" in other
    assert "ij.plugin.Commands" not in other, "neither imports the other"
    table = menus.get_commands()
    assert table["Close"] == 'ij.plugin.Commands("close")'
    assert table["Commands..."] == "ij.plugin.frame.Commands"


# ---------------------------------------------------------------------------
# 2. the registry, in both directions
# ---------------------------------------------------------------------------

def test_the_gap_labels_are_the_command_tables_own():
    """PyFiji invents no label, asserted at the unit `MENU_GAPS` is keyed on.

    Seven labels at #305, five after [#501](https://github.com/aseeber/PyFiji/issues/501) and
    **four** since [#510](https://github.com/aseeber/PyFiji/issues/510); the three that left
    are derived here too, out of the same table, so a row that ran cannot quietly leave both
    tables at once.

    The pairing above is re-derived out of `menus.get_commands()` rather than compared to a
    list, so a key spelled from memory fails here — which is the failure mode `Put Behind
    [tab]` invites, being the one label of the seven that keeps a bracket. It keeps it because
    `Menus.java:237` passes the whole string with a key code of **0**: Tab is not a
    `MenuShortcut`, so nothing strips it, where `overlay01`'s `[b]` is a props-file shortcut
    `Menus` parses out.
    """
    table = menus.get_commands()
    derived, landed = {}, {}
    for label, entry in table.items():
        found = re.fullmatch(r'ij\.plugin\.Commands\("([^"]+)"\)', entry)
        if not found:
            continue
        (landed if label in commands.MENU_ROWS else derived)[label] = found.group(1)
    assert derived == GAPS
    assert {k: v for k, v in landed.items() if k in LANDED} == LANDED
    assert set(commands.MENU_GAPS) == set(GAPS)
    assert all(commands.MENU_GAPS[label] == commands.NOT_TRANSCRIBED[arg]
               for label, arg in GAPS.items())


def test_every_gap_sentence_names_exactly_one_declared_mechanism():
    """The closed vocabulary, at this class's four remaining rows.

    `command_survey --check` asks this of the whole tree and would go red on a sentence naming
    nothing; what it cannot ask is that a sentence name only **one**, which is the property
    that keeps `mechanism_named`'s first-match-wins from silently re-ranking the queue. Both
    directions here, over the seven.
    """
    named = {}
    for label, sentence in commands.MENU_GAPS.items():
        matched = [name for name, pattern in cs.MECHANISM_NAMES
                   if re.search(pattern, sentence)]
        assert len(matched) == 1, (label, matched)
        named[label] = matched[0]
    # Batch 11 (`B11-1`): `Startup Macros...` landed, leaving `commands.MENU_GAPS` empty.
    assert named == {}
    # **`IJ.selectWindow` left with [#613](https://github.com/aseeber/PyFiji/issues/613)**,
    # and it left `MECHANISM_NAMES` altogether rather than moving to another row: it was a
    # one-label entry and `Put Behind [tab]` was the label. So this assertion and the
    # vocabulary's own dead-name rule
    # (`test_command_registry.test_no_declared_mechanism_is_dead_vocabulary`) go red on the
    # same commit if a landing retires one of the pair and not the other, which is what the
    # two-direction arrangement above is for.
    # ~~**Two of these five are `ij.IJ` methods now**, and they are the two ends of this
    # class's reach: `IJ.selectWindow` is a window the port cannot raise and `IJ.saveAs` is a
    # dispatcher that re-enters the command table. Worth the line because `mechanism_named`
    # takes the first matching pattern and the two patterns share a prefix — `IJ\.selectWindow`
    # and `IJ\.saveAs` are disjoint only because neither sentence spells the other.~~ —
    # **struck by [#517](https://github.com/aseeber/PyFiji/issues/517)**, which built the
    # dispatcher. One `ij.IJ` method left, so the prefix collision this paragraph was watching
    # cannot happen here any more; `tests/test_command_registry.py` still asserts the
    # disjointness over the whole tree, which is where it belonged.
    # Four names for four rows now — `Revert`'s `ij.io.FileOpener` left with
    # [#510](https://github.com/aseeber/PyFiji/issues/510), which built the class and is the
    # fourth entry `MECHANISM_NAMES` has retired for being paid. ~~*"Six names for seven rows,
    # and the two that share one are §3.3's split"*~~ — that pair was `Close` and `Close All`, and
    # [#501](https://github.com/aseeber/PyFiji/issues/501) both landed them and disproved the
    # split: the save prompt `Close` was said to need is unreachable for *both*, because
    # `ImageWindow.java:426`'s leading disjunct is `ij==null`. So this class no longer has two
    # rows sharing a name, and the one property that made sharing interesting was wrong.
    #
    # **`Save`'s name moved twice and then went.** #482 built the chooser it used to spell,
    # #507 re-aimed it off the dialog and onto `IJ.saveAs`, and
    # [#517](https://github.com/aseeber/PyFiji/issues/517) built that — the fifth entry
    # `MECHANISM_NAMES` has retired for being paid and the second of this class's seven to go
    # that way. ~~*"Three names for three rows"*~~ — **two names for two rows** since
    # [#613](https://github.com/aseeber/PyFiji/issues/613) built `tab`, which is the third
    # of this class's seven to be paid in full and the first whose mechanism entry left
    # `MECHANISM_NAMES` **because this class had its only label**. `ij.io.FileOpener` and
    # `IJ.saveAs` were retired for being built; `IJ.selectWindow` is retired for being built
    # *and* was a one-label entry, so the queue's vocabulary falls with it rather than the
    # name surviving on somebody else's row. The count is asserted outright beside the
    # subtraction because the subtraction was never about which names this class happened to
    # be filed under.
    #
    # **One name for one row** since [#630](https://github.com/aseeber/PyFiji/issues/630)
    # built `quit`, which is the fourth of this class's seven to be paid in full and the
    # **second** whose entry left `MECHANISM_NAMES` because this class held its only label.
    # It is unlike `IJ.selectWindow`'s departure in the one way that matters to this test:
    # that name was retired for being *built*, and `ImageJ.quit` is retired with the method
    # built and its sentence's own reason — `IJ.getInstance() is null here` — found to be a
    # ruling quoted correctly and applied to a site it was not made for. Both directions
    # still fail together, which is what the arrangement is for.
    # Batch 11 (`B11-1`): `Startup Macros...` ran, leaving `commands.MENU_GAPS` empty (0 names).
    assert len(set(named.values())) == 0
    assert set(named.values()) == set()
    # And the two that landed are in neither table, which is the other direction of the same
    # partition: a row cannot both run and name a mechanism.
    for label in LANDED:
        assert label not in commands.MENU_GAPS
        assert label not in cs.live_refusals()


@pytest.mark.parametrize("which", ["a", "b"])
def test_put_behinds_whole_cell_comes_back_from_a_click(which, tmp_path):
    """**#613, the landing** — and the thing #518(b) measured turned out to be the whole bill.

    `Put Behind [tab]`'s committed cell (`command-effects.tsv:414`) is **eighteen keys**, the
    widest in this class: `front=s.tif>second`, `undo=1>0` and sixteen `img.*` terms that all
    follow from the current image changing. This test used to be called
    `..._is_a_call_this_port_already_has` and it reproduced those eighteen keys *by hand*,
    with the row's refusal left standing — `WindowManager.set_current_image(behind[0])`, one
    statement, and the cell came back. What it could not do was reach that statement from a
    click.

    It does now, and the diff between the two versions is the whole landing: the hand-written
    `set_current_image` call is replaced by `executer.run("Put Behind [tab]")` and **nothing
    else about the assertion changes**. So the measurement #518(b) left behind was exact —
    the image half really was the whole cell — and what the row waited on was three call
    sites: `WindowManager.put_behind` (`:500-517`), `IJ.selectWindow`'s timeout arm
    (`IJ.java:1609-1611`) and `set_current_window` (`:31-55`) under it.

    **`executer.run` and not `Commands().run("tab")`**, because #525's rule is that a row
    runs when a *click* reaches it, and because the two doors differ here for the first time
    in this class: every other built argument answers a Python caller with no windows in
    front of it, and this one's body returns at `:502` unless something has shown two.
    """
    from pyfiji.ij1.window_manager import WindowManager            # noqa: PLC0415

    cs.precondition(which, tmp_path / which)
    cell = ROWS["Put Behind [tab]"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert len(keys) == 18 and keys[0] == "front"
    behind = [imp for imp in WindowManager.images
              if imp is not WindowManager.current_image]
    assert len(behind) == 1, "the precondition's second window, `second`"

    executer.run("Put Behind [tab]")

    assert cs.observable(keys) == cell, "every key of OverlayCommands' widest neighbour"
    assert WindowManager.current_image is behind[0], "the walk picked the one behind"
    # The row is no longer a gap, and both tables say so — the pair `MENU_ROWS`/`MENU_GAPS`
    # is what `test_the_gap_labels_are_the_command_tables_own` partitions.
    assert "Put Behind [tab]" not in commands.MENU_GAPS
    assert commands.MENU_ROWS["Put Behind [tab]"] == "tab"


@pytest.mark.parametrize("which", ["a", "b"])
def test_put_behind_saves_the_outgoing_images_selection(which, tmp_path):
    """`setCurrentWindow:45`'s `imp.saveRoi()`, which the committed cell cannot see.

    The cell records the *incoming* image's attributes and `second` has no selection, so
    `img.roi=none` either way; what `saveRoi` writes is `roi.previous_roi`, a module-level
    slot ij1 arms for `Edit ▸ Selection ▸ Restore Selection` and that nothing in this port
    reads yet. That makes it exactly the kind of statement a transcription drops and no
    reference notices — so it is asserted against the precondition's own selection instead,
    which ADR 0014 §"What running it moved" has no column for.

    The specimen carries `roi=32,32,16,16` (`command_survey.precondition`), so the walk
    leaves that rectangle in the slot — **cloned**, by `Roi.setPreviousRoi:2703`, which is
    what makes it survive the image it came off.
    """
    from pyfiji.ij1 import roi as roi_module                        # noqa: PLC0415
    from pyfiji.ij1.window_manager import WindowManager             # noqa: PLC0415

    cs.precondition(which, tmp_path / which)
    outgoing = WindowManager.current_image
    assert outgoing.roi is not None and outgoing.roi.bounds_rect() == (32, 32, 16, 16)
    roi_module.previous_roi = None

    executer.run("Put Behind [tab]")

    assert roi_module.previous_roi is not None, "WindowManager.java:45"
    assert roi_module.previous_roi.bounds_rect() == (32, 32, 16, 16)
    assert roi_module.previous_roi is not outgoing.roi, "setPreviousRoi clones"
    assert outgoing.roi is not None, "saveRoi saves it, it does not take it"


def test_put_behind_returns_with_one_image_rather_than_reselecting_it(tmp_path):
    """`putBehind:511`'s counter, which is the loop's only exit for a short list.

    `if (++count==imageList.size()) return;` is checked **after** the fetch and **before**
    the type test, so a one-image list returns on the first iteration: the current window is
    itself counted, and ij1 declines to re-select the image that is already in front rather
    than selecting it again. Read the counter as a safety net and the single-image case
    looks like a no-op for a different reason — it would be `index` wrapping back to itself
    — which is a reading that stops being right the moment a `HistogramWindow` is in the
    list.

    Driven through `WindowManager` rather than the label, because the point is the walk and
    the precondition's job is to leave exactly one image.
    """
    from pyfiji.ij1.window_manager import WindowManager             # noqa: PLC0415

    cs.precondition("a", tmp_path / "a")
    only = WindowManager.current_image
    for imp in WindowManager.images:
        if imp is not only:
            WindowManager.remove_image(imp)
    assert len(WindowManager.images) == 1

    WindowManager.put_behind()

    assert WindowManager.current_image is only, "nothing moved"


def test_put_behind_walks_past_a_histogram_window(tmp_path):
    """`putBehind:512`'s `while (win instanceof HistogramWindow || win instanceof PlotWindow)`.

    The one place in `WindowManager.java` that asks an image window what kind it is, and the
    one ij1 statement of this row that is not about ordering. `ij1/` cannot spell an
    `isinstance` against `ui/` (ADR 0009), so the test is a class attribute —
    `window_manager.is_histogram_or_plot_window`, `is_frame`'s idiom — and this asserts the
    skip through that protocol member rather than through a Qt window, which is the same
    object `imp.get_window()` would answer with.

    Three images, the middle one a histogram: the walk steps past it and lands on the one
    before, which is the behaviour `Analyze ▸ Histogram` followed by Tab produces in Fiji.
    A two-image list could not show it — the counter at `:511` would end the walk first —
    and that is the whole reason this test opens a third window.
    """
    import numpy as np                                              # noqa: PLC0415

    from pyfiji.ij1 import window_manager as wm                     # noqa: PLC0415
    from pyfiji.ij1.image_plus import ImagePlus                     # noqa: PLC0415
    from pyfiji.ij1.window_manager import WindowManager             # noqa: PLC0415

    cs.precondition("a", tmp_path / "a")
    newest = ImagePlus("third", np.zeros((8, 8), np.uint8))
    newest.show()
    oldest, middle = WindowManager.images[0], WindowManager.images[1]
    assert WindowManager.images == (oldest, middle, newest)
    assert WindowManager.current_image is newest

    # The middle window answers ij1's type test; nothing else about it changes.
    plot = middle.get_window()
    assert not wm.is_histogram_or_plot_window(plot)
    plot.IS_HISTOGRAM_OR_PLOT_WINDOW = True
    assert wm.is_histogram_or_plot_window(plot)

    WindowManager.put_behind()

    assert WindowManager.current_image is oldest, "the walk stepped over the histogram"


def test_no_row_of_this_class_is_still_unanswered():
    """The destination oracle's question, asked of this class alone.

    `.claude/ralph/destination_check.py 305` asks it of the ticket and is the criterion that a
    green ratchet cannot fake; this is the same reading kept beside the module it is about, so
    a future edit that drops a `MENU_GAPS` entry fails in `pytest` rather than only in the
    loop's own gate.
    """
    # **`pyfiji_rows()` first, and it is not cosmetic**: it calls `prefs.load()`, which raises
    # `PrefsLoadedTooLate` once a key has been served from its default, and
    # `menus.get_commands()` serves several. `command_survey.live_refusals` carries the same
    # note for the same reason. The walk memoises, so this is one boot per process.
    rows, table = cs.pyfiji_rows()
    ours = {label for label, entry in menus.get_commands().items()
            if re.fullmatch(r'ij\.plugin\.Commands\("[^"]+"\)', entry)}
    assert ours == set(commands.MENU_ROWS) | set(GAPS)
    # Menu rows only. The class's one popup path answers through `MacroInstaller` and is the
    # test below's; counting it here would put *the popup installer's* in the bucket set.
    buckets = {row["path"]: cs.classify_row(row, table) for row in rows
               if row["command"] in ours and not row["path"].startswith("<")}
    assert len(buckets) == 10, "ij1 registers ten menu rows against this class"
    assert "NotBuilt" not in buckets.values()
    assert cs.UNBUILT_ARM not in buckets.values()
    assert set(buckets.values()) <= {"runs", "NeedsMechanism"}


def test_the_class_door_and_the_row_door_say_the_same_words():
    """A click, a macro and a Python call get one sentence — `gel_analyzer._refuse`'s contract.

    The two doors are genuinely different code: the row refuses through
    `executer.NeedsMechanism.run`, which never reaches this class, and a caller who builds a
    `Commands` and calls `run("close")` refuses through `commands._refuse`. Both wrap the same
    entry of `NOT_TRANSCRIBED` in the same words, and the test is that the *strings* match
    rather than that both raise.
    """
    for label, arg in GAPS.items():
        with pytest.raises(NotTranscribed) as through_the_class:
            commands.Commands().run(arg)
        factory, gap = executer.COMMANDS[label]
        with pytest.raises(NotTranscribed) as through_the_row:
            factory().run(gap)
        assert str(through_the_class.value) == str(through_the_row.value)
        assert commands.NOT_TRANSCRIBED[arg] in str(through_the_row.value)


def test_the_terminal_raise_still_answers_an_argument_ij1_has_no_arm_for():
    """`run`'s `else`, which the refusals must not have swallowed.

    ij1's chain has no `else` at all, so its answer to a twelfth argument is silence. PyFiji
    raises instead.

    **`ij` used to be the other half of this test and is now the control for it**
    ([#630](https://github.com/aseeber/PyFiji/issues/630)). It is the one real argument with
    no menu row, and the assertion was that it *fell here* — which was true for the wrong
    reason: `Commands.java:38-40` is `IJ.getInstance()` and `toFront()`, and `imagej
    .to_front` had been both of those since `Window ▸ Main Window [enter]`. So the arm runs,
    quietly, which is exactly what ij1 does with no frame — and what this test now asserts
    about it is that it does **not** reach the terminal raise, so a regression that dropped
    the arm would fail here rather than looking like the old correct state.
    """
    with pytest.raises(NotTranscribed) as raised:
        commands.Commands().run("<no-such-argument>")
    assert "Commands.java:17-48" in str(raised.value)
    assert "PyFiji has no" not in str(raised.value)
    # The control: `ij` is an argument with no row and it answers without raising, because
    # `imagej.to_front_listener` is unset here and ij1's `if (ij!=null)` is that test.
    assert commands.Commands().run("ij") is None


# ---------------------------------------------------------------------------
# 3. `Revert`'s cell, driven — #510, and the first whole-cell comparison this file has
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which,px", [("a", "ebadac5c"), ("b", "357c575a")])
def test_revert_reproduces_its_measured_cell_on_both_specimens(which, px, tmp_path):
    """`docs/wayfinder/command-effects.tsv:87`, every recorded key, through the row's own arm.

    The module docstring says this file is *"mostly source readings and not cell
    comparisons"* because a refused row produces no cell.
    [#510](https://github.com/aseeber/PyFiji/issues/510) is where one of the seven stopped
    being refused, so this is the other kind of evidence arriving for the first time.

    **Five keys and each is a different mechanism:**

    * `img.px` — the digest of the *saved* file. The precondition edits pixel (0,1) after
      saving (`command_survey.precondition`), so a revert that did nothing would leave
      `d3ad2131`/`95e1f19c` here and a revert that re-read the file leaves these.
    * `img.chg=1>0` — `ImagePlus.java:2329`, the last statement of `revert`.
    * `img.ovl` and `img.thr` go to `none` because `setImage` replaced the stack and the
      overlay wholesale, not because `revert` clears them.
    * **`img.roi` is absent from the diff**, which is the one key that says the method did
      something deliberate: `:2311-2314` clones the selection and `:2326` puts it back, so
      the ROI survives a replacement that took the overlay and the threshold with it.
    * `img.prop=none>0:e3b0c442` — a **non-null empty** property map, which is
      `ImagePlus.setProperty`'s allocate-then-test-for-null (`:1665-1668`) reached through
      `setImage:740` with a file that carries no `Info`. `command_survey.prop_string` could
      not tell null from empty until this ticket.
    """
    from pyfiji.ij1.ij import IJ

    cs.precondition(which, tmp_path / which)
    imp = IJ.get_image()
    before = cs.snapshot()
    commands.Commands().run("revert")
    after = cs.snapshot()
    recorded = dict(cs.cell_keys(ROWS["Revert"][f"obs_{which}"]))
    assert set(recorded) == {"img.chg", "img.px", "img.ovl", "img.thr", "img.prop"}
    for key, want in recorded.items():
        was, now = want.split(">")
        assert before[key] == was, (key, before[key], was)
        assert after[key] == now, (key, after[key], now)
    assert after["img.px"] == px
    # The keys the reference did **not** record are the other half of the claim: the cell is
    # a diff, so a key it omits is a key that did not move. `img.roi` is the one that could
    # have and did not.
    assert after["img.roi"] == before["img.roi"] != "none"
    assert imp.changes is False


# ---------------------------------------------------------------------------
# 4. the reference's metadata, which a refusal does not erase
# ---------------------------------------------------------------------------

def test_save_s_measured_cell_took_the_arm_that_needs_no_dialog():
    """§3.5 — and it is why this row's refusal names a dialog the cell never opened.

    The cell is read for the *shape* of what moved rather than for its digests: one file on
    disk changed, it is the file the image was opened from, and it grew. That is
    `FileSaver.save`'s in-place resave (`FileSaver.java:56-67`), which needs no `SaveDialog` —
    and a reader who priced the row off this cell alone would conclude the row was nearly
    free. The `else` at `:68` is the arm a click on an unsaved image takes.
    """
    cell = ROWS["Save"]
    assert cell["klass"] == "ij.plugin.Commands" and cell["arg"] == "save"
    for observable in (cell["obs_a"], cell["obs_b"]):
        moved = dict(part.split("=", 1) for part in observable.split("; "))
        assert set(moved) == {"files", "img.chg"}, (
            "a save that opened a dialog or made a window would have moved more than the "
            "files on disk and the changes flag")
        assert moved["img.chg"] == "1>0"
        before, after = moved["files"].split(">")
        changed = [(b, a) for b, a in zip(before.split(";"), after.split(";")) if b != a]
        assert len(changed) == 1, "exactly one file on disk was rewritten"
        (was, now), = changed
        assert was.split(":")[0] == now.split(":")[0] == "s.tif", "in place, same name"
        assert int(now.split(":")[1]) > int(was.split(":")[1]), "and it grew"
    # PyFiji's own end of the same sentence, and **it is a registration rather than a
    # refusal since [#517](https://github.com/aseeber/PyFiji/issues/517)**. The loop above is
    # what the landing rested on: *"a save that opened a dialog or made a window would have
    # moved more than the files on disk and the changes flag"* is this test asserting, on
    # both specimens, that no dialog was shown — because `FileSaver.java:53` is
    # `if (!IJ.isMacro())` and `executer.run` sets `macroRunning` (`IJ.java:324-327`). The
    # cell and the refusal sat in the same file disagreeing with each other for three
    # tickets, #507 read the disagreement, and this is where it ends.
    executer.register_menu_rows()
    factory, arg = executer.COMMANDS["Save"]
    assert factory is commands.Commands and arg == "save"
    assert cs.is_built(factory, "Save")
    assert "Save" not in commands.MENU_GAPS and "Save" not in executer.MECHANISM_GAPS


@pytest.mark.parametrize("which", ["a", "b"])
def test_save_writes_fijis_own_bytes_on_both_specimens(which, tmp_path):
    """**[#517](https://github.com/aseeber/PyFiji/issues/517)'s landing, and the first row in
    this tree graded on a `files=` key.**

    The cell above is read for *shape*; this reads it for bytes. `cs.precondition` stages the
    working directory, `executer.run("Save")` drives the row the way `command_effects.js`
    drove it, and both halves of `command-effects.tsv:69` come back: the file's length and
    its four-byte SHA-256 prefix, and `img.chg=1>0`.

    **What made that possible is not this row.** `files` is not in `command_survey.PRODUCED`,
    so no whole-cell comparison has ever asked about a file's bytes, and until this ticket it
    could not have: `_write_specimen` staged `s.tif` through `tifffile` on the strength of a
    docstring saying *"PyFiji has no writer"*, which stopped being true at
    [#89](https://github.com/aseeber/PyFiji/issues/89) and was never re-asked. The staged file
    was 72,832 bytes where Fiji's is 72,223. Both `o.tif` and `s.tif` now come off PyFiji's
    own `TiffEncoder` and are Fiji's byte for byte, and the pre-state assertion below is what
    holds that — **a `Save` graded against a specimen nobody else wrote would be grading one
    encoder against itself.**

    The digest is `command_survey.dstr`'s construction read off the file's raw bytes rather
    than a string, so `hex8(sha256(...))` is spelled here once; `dstr` itself takes `str`,
    and a `.decode()` would throw on a TIFF.
    """
    import hashlib

    directory = tmp_path / which
    cs.precondition(which, directory)

    def listing():
        out = []
        for path in sorted(directory.iterdir()):
            raw = path.read_bytes()
            out.append(f"{path.name}:{len(raw)}:"
                       f"{cs.hex8(hashlib.sha256(raw).digest())}")
        return ";".join(out)

    cell = ROWS["Save"]["obs_" + which]
    moved = dict(part.split("=", 1) for part in cell.split("; "))
    before, after = moved["files"].split(">")

    # The pre-state, which is the half this ticket had to buy first.
    assert listing() == before, (
        "the staged directory is Fiji's own, o.tif and s.tif both, or the grade below is "
        "PyFiji's encoder against PyFiji's encoder")

    from pyfiji.ij1.window_manager import WindowManager
    imp = WindowManager.current_image
    assert imp.changes is True, "the precondition armed the flag the cell watches"

    IJ.logs.clear()
    executer.register_menu_rows()
    executer.run("Save")

    assert IJ.logs == [], "the row runs to the end with no error"
    assert listing() == after, "every file in the directory, length and digest"
    assert imp.changes is False                                    # `img.chg=1>0`
    # In place: the image is still called what it was, which is the cell's own silence about
    # `img.title` and is `FileSaver.updateImp:695` renaming it to the name it already had.
    assert imp.title == "s.tif"


def test_the_clicked_arm_of_save_still_meets_the_dialog_the_measured_arm_skipped(tmp_path):
    """The other half of #507's reading, now that the measured half runs.

    `FileSaver.java:53` is `if (!IJ.isMacro())`, so the overwrite prompt is reached by a
    *click* and not by `executer.run`. Both arms driven on one staged specimen, because the
    finding is the fork and either arm alone would read as a property of the row.

    The clicked arm stops in `generic_dialog.layout` on the two-line message at `:55` — an
    `ij.gui.MultiLineLabel`, which is the absence `#167` named and `#507` found the real
    scope of. That is a refusal the row no longer carries, because no door a PyFiji user has
    reaches it: `executer` runs every command with `macroRunning` set.
    """
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    from pyfiji.ij1.window_manager import WindowManager
    imp = WindowManager.current_image

    # The clicked arm: nothing has set `macroRunning`, so `:53`'s guard is true.
    #
    # **~~`MultiLineLabel`~~ was built at
    # [#578](https://github.com/aseeber/PyFiji/issues/578)**, so this arm stops one
    # absence later — at `GridBagLayout`'s column-growth pass, which a dialog holding
    # nothing but a message always reaches because both its columns are 0 px wide. The
    # measurer is installed because the wall moved *below* the measurer gate and a
    # toolkit-free test has to get past it to see the real one; the assertion on
    # `where they give 0px` is what says the refusal is a property of the dialog's shape
    # rather than of the stand-in advances.
    assert IJ.is_macro() is False
    from pyfiji.ij1 import generic_dialog

    previous = generic_dialog.measurer
    generic_dialog.measurer = lambda: (lambda text, font=None: 7 * len(text))
    try:
        with pytest.raises(NotTranscribed) as raised:
            file_saver.FileSaver(imp).save()
    finally:
        generic_dialog.measurer = previous
    assert "column-growth" in str(raised.value)
    assert "where they give 0px" in str(raised.value)
    assert imp.changes is True, "and it wrote nothing"

    # The measured arm: the same call inside the bracket `executer.run` sets.
    IJ.set_macro_running(True)
    try:
        assert file_saver.FileSaver(imp).save() is True
    finally:
        IJ.set_macro_running(False)
    assert imp.changes is False


def test_the_stack_arm_and_the_single_image_arm_reach_the_same_save(tmp_path):
    """`Commands.save`'s fork (`Commands.java:61-66`) is `setIgnoreFlush` and nothing else.

    Both arms call `new FileSaver(imp).save()`. PyFiji has no `ImagePlus.flush` to suppress,
    so the guard is transcribed as a comment and this is the assertion that keeps it from
    looking load-bearing: a one-slice image and a stack, saved through the same row, both
    land in `FileSaver.save` and both clear the changes flag.

    Re-derived from ij1 rather than asserted from the port, so the day `flush` arrives the
    two readings are still side by side.
    """
    body = "\n".join(JAVA.splitlines()[57:69])            # Commands.java:58-69
    assert body.count("new FileSaver(imp).save()") == 2, "both arms, one method"
    assert "setIgnoreFlush" in body and body.count("setIgnoreFlush") == 2

    import numpy as np

    from pyfiji.ij1 import opener
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    directory = tmp_path / "s"
    directory.mkdir(parents=True)
    for name, arr in (("one.tif", np.arange(64, dtype=np.uint8).reshape(8, 8)),
                      ("many.tif", np.arange(192, dtype=np.uint8).reshape(3, 8, 8))):
        path = directory / name
        saver = file_saver.FileSaver(ImagePlus.from_array(name, arr))
        assert (saver.save_as_tiff_stack(str(path)) if arr.ndim == 3
                else saver.save_as_tiff(str(path)))
        before = path.stat().st_size
        reopened = opener.open_image(str(path))
        reopened.title = name
        reopened.changes = True
        assert (reopened.stack_size() > 1) == (arr.ndim == 3), "one arm each"
        WindowManager.reset()
        WindowManager.set_current_image(reopened)
        IJ.set_macro_running(True)
        try:
            commands.Commands().run("save")
        finally:
            IJ.set_macro_running(False)
        assert reopened.changes is False, "both arms reached FileSaver.save"
        assert path.stat().st_size >= before, "and both of them wrote"


def test_quit_is_the_one_row_of_the_class_the_reference_could_not_run():
    """§4 — so its evidence is a reading of ij1 and nothing else, and the tier column is blank.

    Worth an assertion rather than a sentence because the ticket body's `(not measured)` is
    the sort of thing a later reader repairs by guessing. The note is the reference's own and
    it says why.
    """
    cell = ROWS["Quit"]
    assert cell["outcome"] == "NOT RUN" and cell["tier"] == ""
    assert "ends the JVM" in cell["note"]
    assert cell["obs_a"] == cell["obs_b"] == "-"
    # And it is the only one of the seven in that state: the other six all ran.
    ran = {label: ROWS[label]["outcome"] for label in (set(GAPS) | set(LANDED)) if label != "Quit"}
    assert set(ran.values()) == {"OK"}


def test_startup_macros_did_its_work_where_the_instrument_was_not_looking():
    """§4 — an empty cell with a hundred milliseconds in it is not an inert row.

    `simple-commands.md` §5's fifth cause, on a second class: the row opens an
    `ij.plugin.frame.Editor` and the reference watches images, image windows, the undo slot
    and the files on disk. Asserted as a *conjunction* — nothing moved **and** the run was
    long — because either half alone says nothing. The 100 ms floor is well under the two
    measured readings and is a floor rather than a pin, so a faster machine does not fail it.
    """
    cell = ROWS["Startup Macros..."]
    assert cell["outcome"] == "OK"
    assert cell["obs_a"] == cell["obs_b"] == "-"
    assert min(int(cell["ms_a"]), int(cell["ms_b"])) > 100
    # The reference is silent about text windows, which is why the cell can be empty: no key
    # it can answer names one.
    assert not [key for key in cs.PRODUCED if "text" in key or "editor" in key]


def test_the_startup_row_is_two_paths_and_one_gap_entry():
    """The popup's copy of the row answers elsewhere, so one entry discharges both.

    `command_survey.classify_row` files a `<popup>` row under *the popup installer's* before it
    ever consults the command table — the popup's items go through `MacroInstaller` — so a
    second `MENU_GAPS` key for it would be a key no row is keyed on. Read off the reference's
    own `paths` column rather than asserted about the menu, because that column is what the
    ticket's row count came from.
    """
    paths = ROWS["Startup Macros..."]["paths"].split(" | ")
    assert len(paths) == 2
    assert "Plugins > Macros > Startup Macros..." in paths
    assert any(p.startswith("<popup> > ") for p in paths)
    rows, table = cs.pyfiji_rows()
    popup = [r for r in rows if r["path"].startswith("<popup> > ")
             and r["command"] == "Startup Macros..."]
    assert all(cs.classify_row(r, table) == "the popup installer's" for r in popup)
