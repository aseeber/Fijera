"""`Plugins ▸ Macros`' three remaining rows — #320.

One runs and two refuse, and no two of them stop in the same place. Findings:
`docs/wayfinder/macros-rows.md`.

    Install...    ij.plugin.MacroInstaller       runs
    Run...        ij.plugin.Macro_Runner         NeedsMechanism  ij.macro.Interpreter
    Record...     ij.plugin.frame.Recorder       NeedsMechanism  a non-image top-level window

WHAT THIS FILE GRADES, AND WHAT IT CANNOT
=========================================
Neither committed cell for a refusing row can be reproduced: `Record...`'s moves `wins` and
`command_survey.snapshot` does not produce that key, and `Run...`'s moves nothing at all. So
both cell tests grade the committed cell's **shape** — which keys it moves, which window name
it quotes — and the running row's cell is graded the same way, because its outcome is a
`THREW` produced by the harness's own dismisser rather than by anything the row computes.

What can be graded, and is, is every reading the wayfinder document rests on. Five sections
below derive a claim from the pinned 1.54p tree or from a committed asset rather than
restating it: the arity split behind `macro-fork.tsv`'s `open-dialog` family, the two module
counts behind *the most-named absent class*, the corrected `isMacroCommand` citation, the
two charsets ij1 uses on one kind of file, and the path ladder's five rungs.

**Two names are spelled in halves below** — `redaction_sweep`'s and `test_claim_audit.py`'s
idiom. The counts in §2 sweep `src/pyfiji` for the literal strings `Recorder` and
`Interpreter`, and this file is outside that corpus today; spelling them whole would make it
its own fixture the day somebody widens the corpus, which is the defect
[#241](https://github.com/aseeber/PyFiji/issues/241) and
[#235](https://github.com/aseeber/PyFiji/issues/235) each shipped once.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_clipboard.py`'s `needs_tree` idiom, and for its reason: a test that
silently stopped comparing is the shape `tools/check_sweep.py`'s `DECLINES` exists for.
"""
from __future__ import annotations

import os
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs
import macro_fork as mf

from pyfiji.ij1 import executer, macro_installer, macro_runner, menus, open_dialog, recorder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SRC = ROOT / "src" / "pyfiji"

needs_tree = pytest.mark.skipif(not IJ1.exists(),
                                reason="build/ij1src is not unpacked")

#: The three labels this ticket owns, exactly as `IJ_Props.txt` spells them. None carries a
#: trailing space — which matters here more than it usually does, because `Plugins` holds an
#: `Install... ` that does and is a different class.
INSTALL = "Install..."
RUN = "Run..."
RECORD = "Record..."
OURS = (INSTALL, RUN, RECORD)

#: `label -> the ij1 class the inventory gives it`. Read back off the inventory below rather
#: than trusted from here.
CLASSES = {
    INSTALL: "ij.plugin.MacroInstaller",
    RUN: "ij.plugin.Macro_Runner",
    RECORD: "ij.plugin.frame.Recorder",
}

#: The two mechanisms the ticket's two refusals named, neither of them new — and **one of
#: them has no refusal in this submenu since
#: [#586](https://github.com/aseeber/PyFiji/issues/586)**, which built it and made `Run...`
#: run. Kept because §8 of `docs/wayfinder/macros-rows.md` is about that row and because a
#: name deleted the moment its last row leaves is a name no later reader can check against.
INTERPRETER = "ij.macro.Interpreter"
WINDOW = "a non-image top-level window"

EFFECTS = {r["label"]: r for r in cs.effects()}
FORKS = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
INVENTORY = list(cs.read_tsv("command-inventory.tsv"))

#: The two class names §2 counts, each in halves so this file cannot be its own hit. See the
#: module docstring.
RECORDER_WORD = "Record" + "er"
INTERPRETER_WORD = "Interpret" + "er"


def java(relative):
    return (IJ1 / relative).read_text(encoding="utf-8", errors="replace").splitlines()


@pytest.fixture(autouse=True)
def _isolated():
    """Both module-level slots this ticket adds, and the menu state `install` writes into.

    `macro_installer.reset` is not ij1's — ij1 has no way to clear a static and a JVM is one
    session — and it exists for the reason `open_dialog.reset` does: a slot that survives
    between tests is a way for one test to decide another's outcome.
    """
    menus.reset_menu_bar()
    macro_installer.reset()
    open_dialog.reset()
    yield
    menus.reset_menu_bar()
    macro_installer.reset()
    open_dialog.reset()


# ===========================================================================
# 1. The three rows, the three answers
# ===========================================================================

def test_the_three_rows_are_registered_at_the_classes_the_inventory_gives_them():
    """The labels are this submenu's, the classes are ij1's, and all three props keys are
    `macros0N`.

    Also the negative that this submenu needs and `Analyze ▸ Tools` needed in the other
    direction: `Plugins ▸ Install... ` carries a **trailing space** and is
    `ij.plugin.PluginInstaller`, so a module keying on the stripped label would claim a row
    this ticket does not own. `executer._claim` would raise rather than overwrite, which is
    what makes that a guarantee and not a habit.
    """
    by_path = {r["path"]: r for r in INVENTORY}
    for label in OURS:
        row = by_path["Plugins > Macros > " + label]
        assert row["label"] == label
        assert row["klass"] == CLASSES[label]
        assert row["arg"] == ""
        assert row["props_key"].startswith("macros")
    other = by_path["Plugins > Install... "]
    assert other["label"] == "Install... "
    assert other["klass"] == "ij.plugin.PluginInstaller"
    assert other["label"] != INSTALL


def test_two_rows_run_and_one_refuses_by_a_mechanism_the_survey_recognises():
    """The ticket's whole answer, asked of the registry rather than of the modules.

    `classify_row` is what `destination_check` grades, so this is the assertion that says the
    ticket discharged its rows: one `runs`, two `NeedsMechanism`, none left in a bucket a
    ticket owes.

    **Two run as of [#586](https://github.com/aseeber/PyFiji/issues/586)**, whose landing row
    was `Image ▸ Color ▸ Invert LUTs` and which freed this one on the way past: both stop at
    `Macro_Runner.runMacro`, and a row pays for a mechanism once. The paragraph #320 wrote
    about this submenu — *"the middling one costs the whole macro language"* — was right
    about the price and could not say who would pay it.

    **Three of three run as of [#597](https://github.com/aseeber/PyFiji/issues/597)**, and
    this submenu is the first in the tree to empty its refusing population twice over — it
    had three rows and three mechanisms, and the three were paid by three different tickets
    none of which was raised for this submenu. `live_refusals` is asked for all three rather
    than for the two that were already clear, so a row reacquiring a gap fails here.
    """
    ours, commands = cs.pyfiji_rows()
    by_path = {r["path"]: r for r in ours}
    buckets = {label: cs.classify_row(by_path["Plugins > Macros > " + label], commands)
               for label in OURS}
    assert buckets == {INSTALL: "runs", RUN: "runs", RECORD: "runs"}
    live = cs.live_refusals()
    assert INSTALL not in live
    assert RUN not in live
    assert RECORD not in live


def test_each_refusal_names_exactly_one_of_the_declared_mechanisms():
    """One sentence, one mechanism — and asserted as *exactly one pattern matches* rather
    than as *this substring is absent*.

    [#329](https://github.com/aseeber/PyFiji/issues/329)'s rule, and here it costs something
    to keep. `Recorder`'s *Run* button reaches a macro interpreter and its *Create* button
    reaches the Script Editor, either of which would file the row under a mechanism it meets
    only **after** the window it cannot open. `mechanism_named` takes the first matching
    pattern, so a second mechanism in the string would move the row rather than describe it.

    **One row rather than two since
    [#586](https://github.com/aseeber/PyFiji/issues/586)**, and the one that left is the one
    this paragraph's other half was about: `Macro_Runner`'s sentence named `IJ.getDirectory`
    and a file dialog, *neither of which stopped it*, and what did stop it stopped being
    absent. The surviving half is the harder one anyway — `Record...`'s sentence has two
    mechanisms downstream of the window and names neither.
    """
    # **No row of this submenu has a sentence left**, #597. The loop is kept rather than
    # deleted and the population it walks is derived, so the rule it enforces — one sentence,
    # one mechanism — is still the thing asserted the day one of these three rows reacquires
    # a gap. A `for` over an empty set asserts nothing, which is why the emptiness is the
    # assertion underneath it and `WINDOW` is still read: it is the name that would have to
    # come back.
    assert not [label for label in OURS if label in executer.MECHANISM_GAPS]
    # PR #660 (#652) retired `a non-image top-level window` (`MECHANISM_NAMES` is empty).
    assert WINDOW not in dict(cs.MECHANISM_NAMES)
    for label in OURS:
        sentence = executer.MECHANISM_GAPS.get(label)
        if sentence is None:
            continue
        matched = [name for name, pattern in cs.MECHANISM_NAMES
                   if re.search(pattern, sentence)]
        assert len(matched) == 1, label
    assert RUN not in executer.MECHANISM_GAPS


def test_the_window_entry_holds_more_labels_than_it_holds_constructors():
    """`Record...` is the 25th label on `a non-image top-level window` and one of **nine**
    whose sentence cites a constructor's `super(`.

    The two numbers answer different questions and the queue can only answer the first: it
    ranks *labels a mechanism turns green*, and a row stopping at `super(title)` is a
    narrower thing than a row waiting on a window. Derived here so
    `docs/wayfinder/macros-rows.md` §2 can name both without either going stale, and pinned
    in both directions — a tenth arriving is a finding and so is a ninth leaving.

    **25/9 -> 24/8 with [#406](https://github.com/aseeber/PyFiji/issues/406), and both halves
    moved by the same one row**, which is the first time this pair has moved at all.
    `Image ▸ Adjust ▸ Line Width... ` was a label on this entry *and* one of the nine citing a
    `super(`, so building `ui/plug_in_frame.PlugInFrame` took it out of both counts together.
    That is the case this pin was written to be able to see: the narrower number is the one a
    frame can move, and the two falling in step says the mechanism that landed was the one the
    sentence named. A fall in the wider number alone would have meant something else landed.

    **24/8 -> 25/8 with [#356](https://github.com/aseeber/PyFiji/issues/356)**, and this is
    the other case the pair was written to be able to see: the wider number moves **alone**.
    `Plugins ▸ Macros ▸ Edit...` joins the entry and cites no `super(` at all, because
    `Compiler.edit:46` reaches its window through `IJ.runPlugIn` rather than by extending
    anything. So the entry is back at the size #406 found it and the narrower count is not,
    which is exactly the reading a single total could not produce: the label arriving waits on
    the same *kind* of thing and stops at a different *kind* of statement.
    """
    live = cs.live_refusals()
    on_entry = {label: sentence for label, sentence in live.items()
                if cs.mechanism_named(sentence) == WINDOW}
    # **25 -> 26 with [#319](https://github.com/aseeber/PyFiji/issues/319)** and `at_super`
    # unmoved at 8, which is the pair's third reading and the same shape as the last:
    # `Image ▸ Show Info...` stopped at a `TextWindow` that `ImageInfo.showInfo` *constructs*
    # (`:526`) rather than extends, so the wider number moves alone again. (Past tense as of
    # [#483](https://github.com/aseeber/PyFiji/issues/483), which built the class; that row
    # still refuses and its sentence now names the text above the window instead.) Two labels have now
    # joined this entry through a constructor call and none through a subclass since #406.
    # **26 -> 27 with [#333](https://github.com/aseeber/PyFiji/issues/333)** and `at_super`
    # unmoved at 8, the pair's fourth reading and the third running in the same direction:
    # `File > Save As > Text...` reaches its two window kinds through `instanceof` tests rather
    # than by extending either, so the wider number moves alone once more. Three labels have now
    # joined this entry without a `super(` and none through a subclass since #406 -- which is
    # the narrower count earning its keep, because a single total would read those three as the
    # same kind of arrival as `Record...`.
    # **27 -> 28 with [#338](https://github.com/aseeber/PyFiji/issues/338)** and `at_super`
    # unmoved at 8, the pair's fifth reading and the fourth running the same way:
    # `CommandLister.showList` *constructs* its `TextWindow` at `:83`. Four labels have now
    # joined this entry without a `super(` and none through a subclass since #406.
    # **28 -> 31 with [#451](https://github.com/aseeber/PyFiji/issues/451) and `at_super`
    # 8 -> 11**, which ends that run of four: `ij.plugin.frame.ContrastAdjuster` extends
    # `PlugInDialog` and its three rows are the first labels to join this entry through a
    # **subclass** since #406 took one out. Both halves move by three and in step, which is
    # #406's own signature read forwards -- when the two move together the sentence named a
    # superclass, and when the wider one moves alone it named a constructor call.
    # **31 -> 32 and `at_super` 11 -> 12 with
    # [#452](https://github.com/aseeber/PyFiji/issues/452)**, the same signature a second
    # consecutive time and from the same superclass: `ij.plugin.frame.ThresholdAdjuster` is a
    # fourth `PlugInDialog` class, its sentence stops at `super("Threshold")`
    # (`ThresholdAdjuster.java:74`), and both halves move by one in step. Two landings in a row
    # moving together is the first time this pair has repeated itself, and it says the campaign
    # is now working through one superclass rather than meeting window classes at random.
    # **32 -> 31 and `at_super` unmoved at 12 with
    # [#483](https://github.com/aseeber/PyFiji/issues/483)**, the pair's eighth reading and
    # the **first in which the wider number falls**. `Plugins ▸ Shortcuts ▸ List Shortcuts`
    # is one of the four labels that joined this entry through a constructor call rather than
    # a `super(`, and it is the first of those four to leave — so the signature reads the same
    # backwards as forwards: a label that arrived without a `super(` departs without one, and
    # the narrower count is unmoved because `ij.text.TextWindow` is a class nothing in this
    # port extends. The four that stay in the entry name it through a constructor call too;
    # `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` is why they stayed.
    # **31 -> 23 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, which builds
    # `ij.plugin.frame.Editor` and takes eight labels out of this entry -- six rows of
    # `ij.plugin.NewPlugin`, this submenu's own `Edit...`, and `Interactive Interpreter...`,
    # which is re-filed onto `ij.macro.Interpreter` rather than freed. The claim this assertion carries
    # is unchanged: the entry holds more labels than it holds window constructors, and it does
    # so more sharply now than before, because the class that left had ten labels over one
    # constructor.
    # **23 -> 22 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, which builds
    # `ij.plugin.frame.PlugInDialog` and frees one of the six labels naming it,
    # `Image > Color > Color Picker...`. The claim this assertion carries is unchanged and the
    # ratio tightens again: the departing label joined this entry through a `super(` -- the
    # first `at_super` member to leave since the pair has been counted -- so **both** numbers
    # fall by one and the entry still holds more labels than it holds window constructors.
    # **22 -> 20 and `at_super` unmoved at 11 with
    # [#528](https://github.com/aseeber/PyFiji/issues/528)**, which builds no window class at
    # all: `ij.text.TextWindow`'s fourth constructor, `TextPanel.saveAs` and `Editor.saveAs`,
    # the *file* half of two classes already here. The two labels that leave —
    # `File ▸ Import ▸ Text File... ` and `File ▸ Save As ▸ Text...` — joined this entry
    # through constructor calls rather than through a `super(`, so the narrower count holds
    # and the ratio widens again.
    #
    # That is the #483 reading repeated and generalised: **a label that arrived without a
    # `super(` departs without one**, now on a landing that built no constructor either. The
    # signature reads the same backwards and forwards through two very different kinds of
    # ticket, which is what makes it a property of the sentences rather than of the campaign's
    # order.
    # **20 -> 19 and `at_super` 11 -> 10 with
    # [#537](https://github.com/aseeber/PyFiji/issues/537)**, which builds
    # `ij.plugin.frame.RoiManager` and frees `Analyze ▸ Tools ▸ ROI Manager...`. **Both counts
    # fall by one**, which is the #499 shape and the first since it: the departing label
    # joined this entry through `super("ROI Manager")`, so it is an `at_super` member leaving.
    #
    # The ratio is what the assertion is for and it **tightens**, 20/11 to 19/10: an entry
    # losing one of each still holds more labels than it holds window constructors, and it
    # holds them by a wider margin than before because the denominator is the smaller number.
    # Read against the #528 entry above — which took two labels and no `super(` — the two
    # landings bracket the signature from both sides within three tickets: a label that
    # arrived with a `super(` departs with one, and a label that arrived without one departs
    # without one. That is now four departures, two of each, and not one of them crossed.
    #
    # **19 -> 17 and 10 -> 8 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and
    # **both departures are `at_super` members** — `super("Channels")` and `super("Commands")`,
    # one from each sibling frame class. So the ratio tightens again, 19/10 to 17/8, and the
    # signature holds for a **sixth** departure: every label that arrived at a `super(` has
    # left at one, and every label that arrived without one has left without one. Six for six
    # across five tickets, and this is the first ticket to contribute two on the same side.
    # **17 -> 16 and 8 -> 7 with [#547](https://github.com/aseeber/PyFiji/issues/547)**,
    # and the departure is an `at_super` member for the **seventh** time out of seven:
    # `super(s)` at `SyncWindows.java:92`. The ratio tightens once more, 17/8 to 16/7, and
    # the signature now has a reading the six before it could not give — three
    # consecutive landings have taken an `at_super` label, and all three were bodies
    # under a frame class built at #406, so what the `super(` half of this entry measures
    # is *rows whose class is a window PyFiji can already make* rather than rows waiting
    # on a window at all. Seven for seven across six tickets.
    # **16 -> 13 and 7 -> 4 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and
    # the departures are `at_super` members for the **eighth** time out of eight — three of
    # them, all `super("B&C")` at `ContrastAdjuster.java:64`, which is the same statement
    # cited by three sentences because the three rows are one object. The ratio holds
    # exactly at 3/3 for the first time: every previous landing took one label and this one
    # takes three, and all three were on the `super(` half. What the `super(` half measures
    # is unchanged — *rows whose class is a window PyFiji can already make* — and this is
    # the first reading of it where the count of labels and the count of `super(` statements
    # come apart: three labels, one statement.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, and the
    # departure is an `at_super` member for the **ninth** time out of nine:
    # `ThresholdAdjuster.java:74`'s `super("Threshold")`, one label on one statement, which
    # is the ratio the entry above found coming apart at 3/1 read back at 1/1. The `super(`
    # half still measures *rows whose class is a window PyFiji can already make*, and
    # `ij.plugin.frame.PlugInDialog` has now made all four of its.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586) and `at_super`
    # unmoved at 3**, which is the first **rise** this entry has had since #356 and the only
    # one not caused by a row joining the backlog. `Interactive Interpreter...` was already
    # in the queue, filed under `ij.macro.Interpreter`, and its own sentence had said since
    # #578 that what the row needed was *"a Qt text area … and not the language"*. That
    # ticket built the language, so the sentence could be re-read and the label landed back
    # on the entry #495 had taken it off.
    #
    # So the pair's tenth reading is a third kind of motion. The wider number moving alone
    # had meant *a label arrived citing a constructor call*; here it means **a label already
    # in the queue changed which of its two mechanisms was the absent one**, and `at_super`
    # is unmoved because the sentence cites `Editor`'s `create()` and no `super(` at all.
    # A single total could not tell this from #338's.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and it is the
    # ordinary motion after the two unusual ones above: a label leaves because the class
    # under its `super(title)` was built. `Record...` is not what left; `Curve Fitting...`
    # is, and `Recorder.java:50`'s `super("Recorder")` is still where this submenu's row
    # stops.
    # **12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and it is the
    # ordinary motion a second consecutive time: `Record...` leaves because
    # `Recorder.java:50`'s `super("Recorder")` was built on #406's frame. The entry above
    # named this row as the one that had *not* left; it has now.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**: `Plugins > Macros > Interactive Interpreter...`, which ran at [#607](https://github.com/aseeber/PyFiji/issues/607) -- its class was built at #495 and what it was short of was one statement, `Editor.java:163`'s `ta.addKeyListener(this)`, described by four documents as `keyPressed:1135` when `:1135` is inside `keyReleased:1126-1137`. It is the only one of the
    # entry's labels this file's own submenu held, so `Plugins > Macros` now has
    # `Startup Macros...` alone on this name.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**:
    # `Edit > Options > Fonts...`, and it is the one departure from this entry that was never
    # a window at all -- `Text.showDialog:49` builds a `GUI.newNonBlockingDialog`, an
    # `ij.gui.GenericDialog` subclass built at #536. This test's own subject is sharpened by
    # it: the entry holds more labels than it holds window classes, and at least one of the
    # nine remaining may hold none.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, two at once and
    # both from outside this submenu: `Control Panel...` ran on `ui/control_panel.TreePanel`
    # and `Open as Panel` re-filed onto `a preference write`. The entry above says one of the
    # nine may hold no window class at all; this landing says something the test can see from
    # the other end — the two that left **shared one window class between them**, so the
    # entry's labels and its window classes came apart by two in a single commit and
    # `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` lost a whole key.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label,
    # and it is the entry above read from the same end a second time: `Monitor
    # Memory...` was the last label of its window class, so the entry's labels and its
    # window classes came apart again and `WINDOW_CLASSES` lost a second whole key --
    # `ij.plugin.frame.PlugInFrame`, the class #406 named the entry after.
    # **6 -> 5 with Batch 5 (`B5-6`)**: `Show Info...` ran.
    # **5 -> 1 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, retiring `a non-image top-level window`.
    assert len(on_entry) == 0
    at_super = sorted(label for label, sentence in on_entry.items() if "super(" in sentence)
    # 4 -> 3 with [#555](https://github.com/aseeber/PyFiji/issues/555), the ninth departure
    # and the ninth from this half.
    # **3 -> 2 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and **both
    # halves move together for the first time since #555** — which is what makes this the
    # ordinary motion the entry above calls it. The two entries directly above are each a
    # label leaving the wider count and not this one, for two different reasons (a class
    # nothing extends, and a sentence re-filing between its two mechanisms); here the
    # departing sentence is `super("Curve Fitter")` itself, so the narrow count cannot miss
    # it. `Monitor Memory...` and `Record...` are the two left, and both are a
    # `ij.plugin.frame.PlugInFrame` subclass stopping at its own constructor's first line.
    # **2 -> 1 with #597**, the tenth departure and the tenth from this half — ten for ten,
    # every label that arrived at a `super(` has left at one. `Monitor Memory...` is the one
    # left, and what keeps it there is not a window class: `MemoryMonitor.java:64-70` is a
    # `while (!done)` loop the click never returns from, which is the first time this half has
    # been down to a single label whose obstacle is below the constructor rather than at it.
    # **1 -> 0 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, the eleventh
    # departure and the eleventh from this half -- **eleven for eleven**, and the half
    # is empty. The sentence above was right about what kept the last one there and
    # wrong about what would pay it: a `while (!done)` loop is what it named, and what
    # the loop needed was a ruling rather than a transcription. So the half that
    # arrived at a `super(` has emptied without one of its eleven ever having been
    # freed by a window class being built -- which is what this count has claimed since
    # #495 and could not finish saying until now.
    assert len(at_super) == 0
    # `Edit...` was this submenu's own member of the entry and joined it through a constructor
    # call rather than a `super(` — it is gone with
    # [#495](https://github.com/aseeber/PyFiji/issues/495), which is the second label to leave
    # this entry and the second to leave it without a `super(`. Kept as the negative, because
    # the claim the positive made is the one the arithmetic above now carries: the wider count
    # falls and the narrower does not, twice running, because both departures named a class
    # nothing in this port extends.
    assert "Edit..." not in on_entry and "Edit..." not in at_super
    assert RECORD not in at_super and RECORD not in on_entry       # #597
    assert RUN not in on_entry

    # **The one group that had more than one label in it has dissolved, which is what this
    # derivation was written to catch.** Until #554 the three `ContrastAdjuster` rows cited
    # one `super("B&C")` between them — three menu rows of *one* object, where every other
    # member of this list is its own class stopping at its own constructor — and the
    # assertion was that exactly one group may be larger than one. #554 built that window,
    # so the group is gone and every surviving member is one label on one constructor.
    #
    # Kept as the negative rather than deleted, because the property is the same one and
    # the direction that matters has not changed: a *new* shared constructor arriving is a
    # second class with one window behind several rows, and this is still what would say
    # so. #495's `Edit...` entry two paragraphs up is the precedent for keeping a check
    # whose positive case has been paid.
    calls = {}
    for label in at_super:
        quoted = on_entry[label].split("super(", 1)[1].split(")", 1)[0]
        calls.setdefault(quoted, []).append(label)
    shared = {call: sorted(labels) for call, labels in calls.items() if len(labels) > 1}
    assert shared == {}, shared
    assert len(calls) == len(at_super), "one label, one constructor, for all four"


def test_the_one_refusal_left_raises_in_place_with_no_helper():
    """The raise is in the `run` body of the class, and the module has no `_refuse`.

    [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied:
    `claim_audit.refusing_functions` grades a whole `def`, so a `run` whose body is a *call*
    reads as a transcription and `mechanism_reach`'s `sealed` walk seals on it.

    **One of the two since [#586](https://github.com/aseeber/PyFiji/issues/586)**, and the
    shape the departing one left in is worth the assertion below: `Macro_Runner.run` is now
    a transcription that raises on **three branches** — a `JAR:` name, a `Tool.ijm` suffix
    and a script extension — so it is a `port_barrier` refusal and not a
    `claim_audit.refusing_functions` one. The predicate this test is about is exactly the
    one that tells those apart.

    **None of the three since [#597](https://github.com/aseeber/PyFiji/issues/597)**, which
    is why this test now asserts the absence of the shape rather than an instance of it. The
    `NOT_TRANSCRIBED_SENTENCE`/`_refuse` pair is how a module in this tree *declares* a
    refusal, so a module that has neither is one with nothing left to declare — and all
    three of this submenu's modules are now in that state. #597 deleted `recorder`'s
    sentence outright rather than leaving it unread, which is `claim_audit`'s rule: a
    sentence naming a mechanism the code has built is the one kind of prose this project
    treats as a defect.
    """
    for module in (macro_installer, macro_runner, recorder):
        assert not hasattr(module, "NOT_TRANSCRIBED_SENTENCE"), module.__name__
        assert not hasattr(module, "_refuse"), module.__name__
    # And the class door answers rather than raising — `Recorder.run` with no `show_listener`
    # installed is a `RuntimeError` naming the seam, which is `fitter.Fitter.run`'s shape and
    # explicitly **not** a `NotTranscribed`: a missing listener is a wiring fault in the
    # caller, where `NotTranscribed` is a claim about ij1.
    #
    # **`reset_statics` deliberately does not clear `show_listener`**, so the seam is shut
    # here by hand: it is the application's wiring rather than a static of ij1's, and a test
    # that built `ui/main_window` earlier in the session leaves it installed. A first version
    # of this assertion reset the statics and nothing else, passed on this file and failed in
    # the full suite — `tests/test_recorder.py`'s own fixture shuts both for the same reason.
    recorder.reset_statics()
    listener, recorder.show_listener = recorder.show_listener, None
    try:
        with pytest.raises(RuntimeError) as caught:
            recorder.Recorder().run("")
    finally:
        recorder.show_listener = listener
    assert not isinstance(caught.value, NotTranscribed)
    assert "recorder.show_listener" in str(caught.value)


def test_the_record_label_answers_two_paths_and_only_one_is_in_the_backlog():
    """One `MECHANISM_GAPS` entry, two menu paths, one backlog row.

    `Record...` is drawn on the menu bar and in the image canvas's popup, and `MECHANISM_GAPS`
    is keyed by **label** — which is what `report_mechanism_queue`'s *"a label is not always
    one row"* paragraph is about. The popup path never reaches an `Executer` at all
    (`MacroInstaller.actionPerformed`), so `classify_row` files it under *the popup
    installer's* before it looks at the table, and the ticket's row count and the queue's
    label count agree by accident rather than by construction.
    """
    rows = [r for r in INVENTORY if r["label"] == RECORD and r["kind"] == "item"]
    paths = sorted(r["path"] for r in rows)
    assert paths == ["<popup> > Record...", "Plugins > Macros > Record..."]
    assert EFFECTS[RECORD]["paths"] == " | ".join(reversed(paths))
    # **The popup family stores a bare label**, so the popup row has no class of its own and
    # both paths resolve through the *menu bar's* props entry. `IJ_Props.txt:20` is
    # `popup09=Record...` where `:390` is `macros06="Record...[u]",ij.plugin.frame.Recorder`.
    assert {r["props_key"] for r in rows} == {"macros06"}
    # One entry, keyed by label, standing behind both — a `MENU_ROWS` entry since #597,
    # where it was a `MENU_GAPS` one. The claim is unchanged and it is the claim that
    # matters here: whichever table it is in, there is exactly **one** of it, and the popup
    # path is answered by the menu bar's declaration rather than by one of its own.
    assert list(recorder.MENU_ROWS) == [RECORD]
    assert not hasattr(recorder, "MENU_GAPS")
    # And PyFiji's own tree draws the menu-bar path only: the image canvas's popup is
    # `Menus.installPopupMenu`'s and `ij1/menus.py` builds it outside the row tree, so
    # `pyfiji_rows` has the `<roipopup>` paths and none of the `<popup>` ones.
    ours, _ = cs.pyfiji_rows()
    shown = {r["path"] for r in ours}
    assert "Plugins > Macros > Record..." in shown
    assert not [p for p in shown if p.startswith("<popup> > ")]


# ===========================================================================
# 2. The most-named absent class
# ===========================================================================

def _modules_naming(word, skip=()):
    hits = 0
    total = 0
    for path in sorted(SRC.rglob("*.py")):
        relative = path.relative_to(SRC).as_posix()
        if relative in skip:
            continue
        total += 1
        hits += word in path.read_text(encoding="utf-8")
    return hits, total


#: The three modules this ticket owns, excluded for the second half of the pair below.
TICKET_MODULES = ("ij1/recorder.py", "ij1/macro_runner.py", "ij1/macro_installer.py")

#: The modules a **later** ticket added that name the same word, excluded alongside those so
#: that the counterfactual below stays the quantity it was named for.
#:
#: Without this the second half of the pair drifts into a different measurement: *today's tree
#: minus #320's three* is not *the tree the moment before #320's row was answered*, and a
#: figure whose meaning changes under it while its number still looks plausible is the failure
#: mode this whole file is written against.
#:
#: [#406](https://github.com/aseeber/PyFiji/issues/406) added two. Both name the recorder for
#: the same reason and neither is about macros: `ui/plug_in_frame.py` because
#: `PlugInFrame.windowClosing` is the site that makes *closing a window* recordable at all
#: (`PlugInFrame.java:33-34`), and `ui/line_width_adjuster.py` because that class's own
#: `close()` carries a second bracket. `ij1/line_width_adjuster.py` is **not** here: it named
#: the recorder before #406 and was already inside both figures.
#:
#: [#412](https://github.com/aseeber/PyFiji/issues/412) added **one of its three, and not
#: the one a reader would pick**. `ij1/flood_filler.py` names the recorder — `fill8`'s two
#: callers in ij1 are the macro function `floodFill(x,y,"8-connected")` and the recorder's
#: replay of it, which is why that method has no PyFiji caller at all. `ij1/binary.py` does
#: **not**, even though it is the module with the dialog and the one that transcribes
#: `setSmartRecording`: `dialogItemChanged:98-100`'s bracket is described there as *PyFiji
#: records no macros (ADR 0008)*, without the class's name. So the module that names the
#: absence is the one with no dialog in it, which is this pin's own point arriving from the
#: far side — the recorder is named by files that have nothing to do with recording.
LATER_MODULES = ("ui/plug_in_frame.py", "ui/line_width_adjuster.py",
                 "ij1/flood_filler.py",
                 # #319's two, which are the first pair to land one of each name.
                 "ij1/image_properties.py", "ij1/image_info.py",
                 # #352's two. Four modules landed and two name a word, one each:
                 # `FFTCustomFilter.run:58-59` has an `IJ.recording()` block and
                 # `ij1/fft_custom_filter.py` records it as omitted; `ij1/fht.py` names the
                 # interpreter once, at `fourier1D`, as the one door to a method no menu
                 # row reaches (`Functions.java:6226`). `ij1/fft_math.py` and
                 # `ij1/fft_filter.py` name neither -- a plugin that writes no state through
                 # a runner, and one method. The ticket's own draft listed the transform
                 # among the three that name neither; its final ratchet run never returned
                 # to say otherwise, and the salvage did.
                 "ij1/fft_custom_filter.py", "ij1/fht.py",
                 # #333's one of two. `ij1/stack_writer.py` names the recorder --
                 # `StackWriter.showDialog:210` calls `setSmartRecording` and `:228-238` is an
                 # `IJ.recording()` block -- and `ij1/text_writer.py` names neither, because
                 # its whole class is 23 lines that write nothing at all. It is #412's split
                 # inverted: there the module with the dialog was the one that did *not* name
                 # the class, and here it is.
                 "ij1/stack_writer.py",
                 # #337's one, and it is the entry that makes the pattern the four notes above
                 # were building a statement about a *dialog* rather than about a class's
                 # output. `ij1/images_to_stack.py` names the recorder twice -- `:96`'s
                 # `setSmartRecording(true)` and `:130-131`'s `IJ.recording()` block -- and
                 # its class builds a new window exactly as `ij.plugin.StackMaker` does, which
                 # names it not at all.
                 "ij1/images_to_stack.py",
                 # #379's one and only module. `ij1/scaler.py` names the recorder because
                 # `Scaler.record:216-227` **is** a recorder method — its first statement is
                 # `if (!Recorder.scriptMode()) return;` and its last writes
                 # `imp = imp.resize(w, h, "bilinear");` into a script. That is a third
                 # reason a module lands in this list, after *answers the recorder* and
                 # *has a door it must not watch*: a class with a public method whose whole
                 # subject is the recorder, called from `run` and inert without one.
                 "ij1/scaler.py",
                 # **#597's three, and only one of them is a new file** — which is the first
                 # time this list has had to take a module it did not *add*. `ui/recorder.py`
                 # is the window, and it names both words. `ij1/ij.py` and
                 # `ui/main_window.py` were here all along and **started** naming the
                 # recorder, because `IJ.recording()` got a body and the window got a seam.
                 #
                 # The comment above this tuple calls it *modules a subsequent ticket
                 # added* — quoted that way on purpose, because the literal phrasing is
                 # `claim_audit`'s deferral idiom and this is a description of a list, not a
                 # promise about future work. That is now the narrower of
                 # the two things it holds. The quantity it
                 # protects is unchanged and is what decides the membership: *the tree the
                 # moment before #320's row was answered*. A file that did not spell the word
                 # then has to be excluded whether it existed then or not, and a count of
                 # sentences cannot tell those two apart — which is the same property the
                 # test below spends its whole docstring on, arriving at the list that feeds
                 # it instead of at the number it produces.
                 "ui/recorder.py", "ij1/ij.py", "ui/main_window.py")

#: `LATER_MODULES` as the **interpreter** half needs it — the modules that are new to *that*
#: word rather than to the recorder's. One file, because `ij1/ij.py` and `ui/main_window.py`
#: have named `ij.macro.Interpreter` since long before #597 made them name the recorder.
#: The test below is where the split is argued.
LATER_INTERPRETER_MODULES = tuple(
    m for m in LATER_MODULES if m not in ("ij1/ij.py", "ui/main_window.py"))


def test_the_recorder_is_named_by_more_of_the_tree_than_the_interpreter_is():
    """`ij1/macro.py` names two absences side by side; this is which of them the tree leans on.

    Derived, not quoted — `docs/wayfinder/macros-rows.md` §2 carries the same two figures and
    this is what they are read off. The second pair subtracts the ticket's own three modules,
    which is the gap as it stood the moment before the row was answered.

    A pin rather than a floor, so the next module to mention either name corrects the document
    in the same commit. Both words are spelled in halves — see the module docstring.

    **36/182 -> 38/185 with [#406](https://github.com/aseeber/PyFiji/issues/406)**, and the
    two arrivals are the first this pin has recorded from a ticket that is not about the macro
    recorder at all. `ui/plug_in_frame.py` names it because `PlugInFrame.windowClosing` is the
    site that makes *closing a window* a recordable action — `Recorder.record("run", "Close")`
    at `PlugInFrame.java:33-34` is what puts `run("Close");` in a user's macro and nothing else
    produces it — and `ij1/line_width_adjuster.py` names it for the bracket in that class's own
    `close()`. So a mechanism ticket that touched no macro row moved this figure by two, which
    is the pin behaving exactly as its last paragraph asks: the ratio is the point and the
    ratio held (38 against 26).

    **39/188 -> 39/189 with [#356](https://github.com/aseeber/PyFiji/issues/356)**, and the
    numerator holding still is the reading: `ij1/compiler.py` is a whole class transcribed and
    it spells neither name, because what its two rows stop at is a chooser and a layout rule.
    Every earlier entry in this block moved both halves or moved the numerator; this is the
    first module to arrive that adds nothing but a denominator, which is what the ratio is
    supposed to be able to show.

    **38/185 -> 39/188 with [#412](https://github.com/aseeber/PyFiji/issues/412)**, and the
    one arrival is not the module anyone would guess. Three files came — `ij1/binary.py`,
    `ij1/binary_processor.py`, `ij1/flood_filler.py` — and the one that names the recorder is
    **`flood_filler.py`**, whose `fill8` has no PyFiji caller precisely because its two ij1
    callers are a macro function and the recorder replaying it. `binary.py` is the module
    with the dialog and it does *not* name the class, even where it transcribes
    `setSmartRecording`. The ratio held (39 against 26) while the denominator moved by three.
    """
    recorder_hits, total = _modules_naming(RECORDER_WORD)
    interpreter_hits, _ = _modules_naming(INTERPRETER_WORD)
    # **39/189 -> 40/191 with [#319](https://github.com/aseeber/PyFiji/issues/319)**, whose
    # two modules are `ij1/image_properties.py` and `ij1/image_info.py` and whose recorder
    # namer is the first of them: `ImageProperties` calls `setSmartRecording` three times and
    # closes on an `IJ.recording()` block, and `ImageInfo` writes no state at all and so has
    # no recorder to name.
    #
    # **The interpreter count moves too, 26 -> 27, and it is the first time it has moved on a
    # commit where the recorder count did.** `ij1/image_info.py` names both, one module apart
    # from the other half of its own ticket — the recorder in `image_properties` because that
    # class *writes* and the interpreter in `image_info` because `getInfo:409` asks whether a
    # macro is running in order to print one line about it. So a pair of rows in one submenu
    # split the two absences cleanly between them, which is the closest this pin has come to
    # separating *writing state* from *reading the interpreter*.
    # **40/191 -> 40/192 with [#380](https://github.com/aseeber/PyFiji/issues/380)**, and the
    # numerator holding is the reading: `ij1/screen_grabber.py` writes one static that ij1 itself
    # never writes back (`ScreenGrabber.java:32` shadows `:12` with a local), so there is no
    # state change for `Recorder` to record and the class names neither absence. A module can
    # join the denominator for a ticket that discharges three rows without touching either
    # count -- the first entry in this pin's history where a whole class arrives silent on both.
    #
    # **40/192 -> 41/196 with [#352](https://github.com/aseeber/PyFiji/issues/352)**, four
    # modules and one recorder namer, and the namer is the one of the four that transcribes a
    # `PlugInFilter`: `ij1/fft_custom_filter.py` records `FFTCustomFilter.run:58-59`'s
    # `IJ.recording()` block as omitted, where `ij1/fft_math.py`, `ij1/fft_filter.py` and
    # `ij1/fht.py` have no recorder to name at all -- `FFTMath` and `FHT` never call one, and
    # the third file is one method. So the ratio holds its direction for a reason this pin
    # keeps finding: the recorder is named by the classes that *write through a runner*, and a
    # transform is not one of them.
    # **41/196 -> 42/198 with [#333](https://github.com/aseeber/PyFiji/issues/333)**, two
    # modules and one recorder namer, and the split between them is the same rule read one more
    # time: `ij1/stack_writer.py` names the recorder because `StackWriter.showDialog:210` calls
    # `setSmartRecording` and `:228-238` closes on an `IJ.recording()` block, and
    # `ij1/text_writer.py` does not because its whole class is 23 lines that write nothing.
    # A writer that never reaches its write still names the recorder; a row that only reports an
    # absent window has nothing for one to record.
    # **42/198 -> 42/200 with [#336](https://github.com/aseeber/PyFiji/issues/336)**, two
    # modules and **neither** of them a recorder namer -- the second entry in this block to add
    # nothing but denominator, after #356's, and the first where two modules do it. Both
    # classes are read-only in the sense this pin cares about: `ij.plugin.StackInserter` writes
    # pixels into an image it was given and `ij.plugin.StackMaker` builds a new one, and
    # neither calls `setSmartRecording` or opens an `IJ.recording()` block anywhere in its own
    # source. So the rule this pin keeps finding holds once more -- the recorder is named by
    # the classes that write *through a runner*, and a class whose whole output is a new
    # window is not one of them.
    # **42/200 -> 43/201 with [#337](https://github.com/aseeber/PyFiji/issues/337)**, one
    # module and it **is** a recorder namer -- which is the entry that breaks the rule the four
    # above it kept finding. `ij.plugin.ImagesToStack`'s whole output is a new window, exactly
    # like `StackMaker`'s one entry above, and it calls `setSmartRecording(true)` at `:96` and
    # opens an `IJ.recording()` block at `:130-131` regardless.
    #
    # So the rule was never about what the class writes; it is about whether the class has a
    # **dialog whose answers a macro would otherwise have to replay**. `StackMaker` has one and
    # names no recorder because `ij.plugin.MontageMaker` is what a montage macro records; this
    # class has one and records `ImagesToStack.run(arrayOfImages)` itself, which is a *static
    # door* rather than a command replay -- the shape `ij1/duplicator.py` and
    # `ij1/concatenator.py` also have. Four entries agreeing on a reason that turns out to be
    # the wrong one is what a pin like this is for.
    # **43/201 -> 43/202 with [#334](https://github.com/aseeber/PyFiji/issues/334)**, one module
    # and no recorder namer -- the third entry in this block to add nothing but denominator,
    # after #356's and #336's. `ij.plugin.NextImageOpener` contains the string `Recorder`
    # **zero** times, and `Interpreter` zero times as well, which is the cleanest instance of
    # the rule this pin keeps finding: the class opens a file and replaces an image in place,
    # and neither of those is a *state write a runner would play back* -- ij1 records
    # `open(path)` from the opener, not from this walk over a directory.
    # **27 -> 28 with the same ticket**, and the one that joins is the transform, not the
    # filter: `ij1/fht.py` names the interpreter once, at `fourier1D`, whose only caller in
    # the pinned tree is `ij/macro/Functions.java:6226` -- the macro language's
    # `Array.fourier` -- so the name is the one door to a method no menu row reaches,
    # not a mechanism a row waits on. The paragraph above kept the recorder count right
    # **40/192 -> 40/194 with [#315](https://github.com/aseeber/PyFiji/issues/315)**, two
    # modules and the numerator holding a second consecutive time. `ij1/about_box.py` composes
    # seven strings and a rectangle and writes no state; `ij1/imagej_updater.py` refuses above
    # every write `Menus.updateImageJMenus` would do. So the denominator has now moved by five
    # across three tickets while `recorder_hits` has not moved at all -- which is the reading
    # the #380 entry above offered and this is the run that tests it: a class that changes
    # nothing gives `Recorder` nothing to name, and three quarters of the backlog's remaining
    # rows are classes that refuse before they change anything.
    # **43/204 -> 43/205 with [#433](https://github.com/aseeber/PyFiji/issues/433)**, one
    # module and no recorder namer -- the fourth entry in this block to add nothing but
    # denominator, and the one where the *source* says so most plainly.
    # `ij/plugin/filter/Shadows.java` is ninety-nine lines and contains the string `Recorder`
    # zero times and `Interpreter` zero times, so there is nothing for `ij1/shadows.py` to
    # name or to record as omitted. That fits the reason #337's entry landed on after four
    # entries had agreed on the wrong one: the recorder is named by classes with a **dialog
    # whose answers a macro would otherwise have to replay**, and this class has no dialog at
    # all -- its `setup` ends in `IJ.setupDialog`, which belongs to `IJ` and is where the one
    # question a Shadows row can ask already lives.
    # **43/205 -> 43/206 with [#427](https://github.com/aseeber/PyFiji/issues/427)**, one
    # module and no recorder namer -- the fifth consecutive denominator-only entry, and the
    # one that **tests** the reading the four above it converged on rather than agreeing
    # with it. That reading was: the recorder is named by classes with a *dialog whose
    # answers a macro would have to replay*, and the four landings that left the numerator
    # alone had no dialog at all. `ij/plugin/filter/Filters.java` **has** one — a
    # `GenericDialog` at `:74-76` with a numeric field whose value it remembers — and it
    # still contains the string `Recorder` zero times and `Interpreter` zero times.
    #
    # So the reading needed one more turn: it is not *having a dialog*, it is **answering
    # the recorder yourself**. `GenericDialog.getNextNumber` calls `recordOption(tf, …)` on
    # the way out, so a class that asks its question through a `GenericDialog` has already
    # had its answer recorded for it and never names the recorder. The classes that do name
    # it are the ones that write state through some *other* door. Five entries to get here,
    # and this is the first that could have come out either way.
    # **206 -> 207 with [#426](https://github.com/aseeber/PyFiji/issues/426)**, the
    # numerator held at 43 for a **sixth** consecutive landing, and this one tests the rule
    # from the side the fifth could not. #427's entry refined the reading to *"the recorder
    # is named by classes that answer it themselves"* — a class with a `GenericDialog` still
    # names no `Recorder`, because `GenericDialog.getNextNumber` calls `recordOption` on the
    # way out. `ij1/filler.py` has **no dialog at all** and five rows a macro can replay, so
    # it is the case where the refined rule and the one it replaced make the same
    # prediction; what it adds is that five rows arriving with no dialog and no `Recorder`
    # is consistent with both, which is worth saying because a streak of six is otherwise
    # indistinguishable from a denominator nobody is checking.
    # **43 -> 44 over 207 -> 208 with [#413](https://github.com/aseeber/PyFiji/issues/413)**,
    # and the numerator moves for the first time in seven landings — by a module that
    # **has** a `GenericDialog`, which is the shape the five entries above predicted would
    # name no recorder. The prediction survives, and the case that tests it is the sharpest
    # one yet, because `ij1/convolver.py` names `Recorder` for the opposite purpose from
    # every module in the numerator: not to answer it, but to **silence** it.
    # `Convolver.actionPerformed:454` opens with `Recorder.disablePathRecording()` — without
    # it, the path a user picks in the Open.../Save... file dialog would be recorded into a
    # macro nobody else could replay. So the refined reading holds with one clause added:
    # *the recorder is named by classes that answer it themselves, or that have a door it
    # must not watch.* Convolver's parameters still go through `GenericDialog.getNextText`
    # and are still recorded for it (`GenericDialog.java:1490-1500`, and that is the passage
    # carrying the literal `cmd.equals("Convolve...")`); what needs the name is the pair of
    # `java.awt.Button`s beside them, which is a door no `GenericDialog` records through.
    # Seven landings of a held numerator were worth more than a sixth confirmation would
    # have been: they are what made this one legible as a second reason rather than as a
    # counterexample.
    #
    # 208 -> 209 with [#432](https://github.com/aseeber/PyFiji/issues/432), numerator held at
    # 44: `ij.plugin.filter.SaltAndPepper` has no dialog of its own and no door a recorder
    # must not watch, so `ij1/salt_and_pepper.py` names neither the recorder nor the
    # interpreter. The eighth landing of a held numerator, and the plainest — a class that
    # takes no parameter has nothing to record.
    #
    # 209 -> 210 with [#338](https://github.com/aseeber/PyFiji/issues/338), numerator held at
    # 44 for a **ninth** landing, and this one is the plainest yet for a different reason from
    # #432's. `ij.plugin.CommandLister` takes no parameter either, but it is not that it has
    # nothing to record — it is that the class is **85 lines that read two tables and build a
    # window**, and ij1 records the *command*, not the listing. `Recorder` appears zero times
    # in `CommandLister.java` and `Interpreter` zero times as well. A class with no dialog, no
    # file door and no state write is silent on both counts, which is the shape #334's entry
    # called the cleanest instance and this one matches exactly.
    #
    # **44/210 -> 45/211 with [#379](https://github.com/aseeber/PyFiji/issues/379)**, and the
    # numerator moves for the second time in ten landings — by a module whose class carries a
    # `public static void record(...)` of its own. That is a third reason, after #413's
    # *silences a door* and the numerator's usual *answers the recorder itself*: `Scaler`
    # neither answers a dialog's recording nor hides a file chooser from it; it **writes the
    # script line** for its own row, `imp = imp.resize(w, h, "bilinear")`, and returns on the
    # first statement without a recorder to write it to.
    #
    # The interpreter count holds at 28 for a tenth landing, which is the ratio this pin is
    # for: ten classes have arrived, two of them name the recorder for two different reasons
    # and none of them names the interpreter at all.
    #
    # **The denominator alone moves with [#392](https://github.com/aseeber/PyFiji/issues/392),
    # 211 -> 212**, which is the first landing in this chain to widen the population and leave
    # both numerators where it found them. `ij1/stack_statistics.py` names neither the recorder
    # nor the interpreter, and that is a fact about the *row* rather than an omission:
    # `ij.plugin.Stack_Statistics` has no dialog to record, no argument to replay and no
    # `Recorder.record` call anywhere in its forty lines — a macro reaches it by name and
    # gets the same Results row a click does.
    #
    # **And the denominator alone again with
    # [#431](https://github.com/aseeber/PyFiji/issues/431), 213 -> 214.** `ij1/rotator.py`
    # names neither word, and the reason is sharper than #392's: `Rotator` *is* recorded —
    # `GenericDialog.showDialog` records the dialog, as it does for every filter with one —
    # but the recording is the **dialog's** and not this class's, so there is no
    # `Recorder.record` call in `Rotator.java`'s 203 lines to transcribe. A module that
    # named the recorder here would be claiming a call site the class does not have.
    #
    # **The denominator alone a third time with
    # [#411](https://github.com/aseeber/PyFiji/issues/411), 214 -> 216**, and it moves by
    # **two** where every landing in this chain has moved it by one. One of the two is
    # `ij1/background_subtracter.py`, which is #431's reason exactly — the class has a dialog
    # and `GenericDialog.showDialog` records it, so there is no `Recorder.record` in
    # `BackgroundSubtracter.java` to transcribe. The other is `ij1/java_color.py`, and it is
    # the first module to widen this population **without being a port of ij1 at all**:
    # `java.awt.Color` has no recorder to name and no interpreter to answer, so it is a
    # denominator entry that could never have been a numerator one.
    #
    # That is worth the line because the ratio this pin reports is *of the port*, and the
    # port's population now includes three modules (ADR 0015's) whose subject cannot name
    # either word. The number to read is still the tool's; what the entry records is that one
    # of its two directions has a floor nobody put there on purpose.
    #
    # **The denominator alone a fourth time with
    # [#446](https://github.com/aseeber/PyFiji/issues/446), 216 -> 217**, back to one module
    # and for a reason neither of the three above had: `Transformer.java` names *neither*
    # word in its ninety-two lines, and the one question it asks a user goes through
    # `IJ.setupDialog` — which records `"stack"` itself at `IJ.java:1286-1287`, in `ij.IJ`
    # and not in the class. So a row whose macro **does** carry a recorded option contributes
    # nothing to the numerator, because the recording happens one class out. That is the same
    # shape as #431's dialog argument arriving through a different door, and it is why this
    # pin is a ratio rather than a count of rows.
    #
    # **`interpreter_hits` moves too, 28 -> 29, and it is the first entry in this block to
    # move it at all.** The module is `ij1/stack_processor.py`, which had never named the
    # interpreter in any of its six transcribed methods and now does:
    # `StackProcessor.rotate90Degrees:170-174` gates `IJ.showProgress` on
    # `!Interpreter.isBatchMode()` while leaving `showStatus` at `:160` ungated, and it is the
    # only one of that file's methods where the flag reaches the bar. So the gap this
    # assertion exists to report — *the recorder is named by more of the tree than the
    # interpreter is* — closes by one for the first time since it was written down, from the
    # denominator's side rather than the numerator's.
    #
    # Worth the line because the first draft of this comment claimed the opposite, that
    # `stack_processor` was *already* in the numerator and a second naming moves nothing.
    # That sentence is true of a module that already names the word and this module did not;
    # `assert interpreter_hits == 28` is what said so. A pin is a reading of the tree and a
    # comment beside it is not, which is the whole reason the number is asserted.
    #
    # **217 -> 218 with [#318](https://github.com/aseeber/PyFiji/issues/318), denominator
    # only.** `ij1/overlay_labels.py` names neither the recorder nor the interpreter, so both
    # numerators stand and both ratios fall by the same one module. It is worth one line
    # because it is the plainest case this pin has: a module that refuses at its first
    # statement has no room to reach either class, and a denominator that moves alone is what
    # the package growing at the edges looks like from here.
    #
    # **218 -> 219 with [#448](https://github.com/aseeber/PyFiji/issues/448), denominator
    # only**, and it is #446's reason rather than #318's. `ij1/unsharp_mask.py` is a module
    # whose row **does** carry recorded macro options — `run("Unsharp Mask...",
    # "radius=1 mask=0.60")` is spelled out at `BatchProcessor.java:334` — and it still names
    # neither class, because both keys are recorded by `ij.gui.GenericDialog` on the way out
    # and the `Process all N images?` question by `ij.IJ`. Two of the last three entries here
    # have been that shape, which is the pin saying the same thing it was built to say: the
    # recorder's reach is a property of the *doors* a class uses and not of whether its row
    # is macro-recordable.
    #
    # **219 -> 220 with [#447](https://github.com/aseeber/PyFiji/issues/447), denominator
    # only**, and for a reason none of the five above it has. `ij1/translator.py` names
    # neither class, and `Translator.java` names neither either — but unlike #446's
    # `Transformer` it is not because the recording happens one class out. It is because
    # `showDialog:46-47` branches on `IJ.isMacro()` and does so *without* naming
    # `ij.plugin.frame.Recorder` or `ij.macro.Interpreter`: `IJ.isMacro` is
    # `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`), so the class
    # reads the interpreter's presence through a static of a **third** class and this pin's
    # word search cannot see it.
    #
    # That is worth the line because it is the first module here whose row is
    # *macro-sensitive in its own source* and still contributes to neither numerator. The
    # pin's sentence — *the recorder is named by more of the tree than the interpreter is* —
    # is a claim about which class names appear, and `IJ.isMacro()` is the shape that hides
    # one. A reader wanting the interpreter's real reach should grep `isMacro` as well.
    #
    # **45/220 -> 47/222 with [#330](https://github.com/aseeber/PyFiji/issues/330), and it is
    # the first landing in this chain where *both* new modules join the numerator.** Every
    # earlier entry moved the numerator by at most one, and four of the last six moved it by
    # none at all. `ij1/paste_controller.py` and `ui/paste_controller.py` are one row's two
    # halves — #406's split, the decision in `ij1/` and the widgets in `ui/` — and both name
    # `ij.plugin.frame.Recorder`.
    #
    # The reason is #427's refined reading confirmed from the **positive** side, which none of
    # the entries above could do. That reading is *the recorder is named by classes that answer
    # it themselves*, arrived at from five landings where a class with a `GenericDialog` named
    # nothing because `GenericDialog.getNextNumber` calls `recordOption` on the way out.
    # `PasteController`'s widget is a bare `java.awt.Choice` in a `java.awt.Frame` — there is no
    # `GenericDialog` anywhere in the class — so nothing records the selection for it and
    # `itemStateChanged:75-76` has to write `Recorder.record("setPasteMode", …)` itself. A
    # window is a door that records nothing, which is the same fact #413's `Convolver` entry
    # found by the class needing the recorder *silenced* at one.
    #
    # The second hit is `ui/paste_controller.py`'s `close()`, and it is the weaker kind: it
    # names the `Recorder` bracket `LineWidthAdjuster.java:166-175` has in order to say **this
    # class has none**. So one of the two is a transcribed call site and the other is a named
    # absence, and this word search cannot tell them apart — which is the same blind spot
    # #447's entry recorded from the other direction, where `IJ.isMacro()` hid an interpreter
    # read. Read the pin as *modules that mention the class*, never as *modules that call it*.
    #
    # `interpreter_hits` holds at 29 for a second landing: `PasteController.java` contains the
    # string `Interpreter` zero times, and the gate at `:75` is `IJ.recording()`, which is
    # `!GraphicsEnvironment.isHeadless() && Recorder.record` (`IJ.java:2578-2580`) rather than
    # an interpreter test — so there is no `isMacro` here for #447's blind spot to hide.
    # **47/222 -> 47/223 with [#428](https://github.com/aseeber/PyFiji/issues/428)**, the
    # denominator only — and it is the reading above holding in its **negative** form, which
    # #427's five landings and #330's positive confirmation between them never had a clean
    # case of. `ij1/fractal_box_counter.py` builds a `GenericDialog` at `:50` with exactly two
    # widgets, and it names `ij.plugin.frame.Recorder` nowhere: `addStringField` and
    # `addCheckbox` are recorded *for* it by `getNextString`/`getNextBoolean` on the way out,
    # so a class with a dialog and nothing else has nothing to write down. That is the whole of
    # the rule — the recorder is named by classes that answer it themselves — with a class
    # whose dialog is its only macro surface.
    # **47/223 -> 48/223 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, the
    # numerator only, on a module that was already in the denominator — the first landing in
    # this chain to move one figure and not the other in *that* direction, since every earlier
    # numerator move brought its module in with it. `ij1/fft_filter.py` was #352's partial
    # transcription of one public method and is now the whole class, and what put it in the
    # numerator is a sentence saying the class has **no recorder call at all**.
    #
    # It is the weak kind of hit #330's second one was, and this is the cleanest instance of
    # it: `fft.py` and `fft_custom_filter.py` — the two other classes behind this submenu —
    # each omit a `Recorder.recordCall` with a citation, and `FFTFilter.java` contains the
    # string `Recorder` zero times in 441 lines. So the module names the class **only** to say
    # there is nothing here to omit, which is a true and useful sentence and is invisible to a
    # word search as anything other than a hit. The instruction three entries up stands and is
    # what this entry exists to keep honest: read the pin as *modules that mention the class*,
    # never as *modules that call it*.
    # **#368 moves the denominator alone**, which is the shape #356 and #428 had and #414
    # did not: `GroupedZProjector.java` contains the string `Recorder` **zero** times in 87
    # lines, so `ij1/grouped_z_projector.py` has nothing to omit and says nothing about the
    # recorder — a module that is one more file under `src/pyfiji` and no more hits.
    # **#374 moves the denominator alone for a second consecutive landing**, and it is the
    # first one to do so while the new module *does* discuss the recorder. `MontageMaker.java`
    # contains the string `Recorder` **zero** times in 288 lines; what it has is
    # `gd.setSmartRecording(true)` at `:115`, a `GenericDialog` method whose whole effect is on
    # what the recorder would write, and `ij1/montage_maker.py` names it and points at
    # `ij1/recorder.py` in lower case. So the module is one more file under `src/pyfiji` and no
    # more hits — not because it is silent about the recorder but because the pin counts the
    # **class name**, which is the distinction the three entries above are about, arriving from
    # a fourth direction: a module that talks about the mechanism without naming the class.
    # **#409 moves the denominator alone for a third consecutive landing**, and it is
    # the first where the class the new module transcribes reaches the recorder only
    # through a class this tree does not have. `ZAxisProfiler.java` contains the string
    # `Recorder` **zero** times in 271 lines, and so does every method this row reaches;
    # the one place it would have entered is `ij.gui.Plot`, constructed at `:105`. So the
    # absence is two classes away and `ij1/z_axis_profiler.py` has nothing to omit -- one
    # more file under `src/pyfiji`, no more hits.
    # **#386 moves the denominator alone for a fourth consecutive landing**, and it is the
    # first where the new module is a *big* one and still says nothing. `Slicer.java` contains
    # the string `Recorder` **zero** times in 764 lines and `Interpreter` zero times as well —
    # the only macro machinery it touches is `Macro.getOptions`/`setOptions`, which
    # `showDialog:273-279` reads and rewrites, and neither name is either of the two this pin
    # counts. So a 764-line transcription is one more file under `src/pyfiji` and no more hits,
    # which is the sharpest form of the reading the three entries above build up to: the pin's
    # subject is *how widely the two class names are spoken of*, and it is uncorrelated with
    # how much of ij1 a landing transcribes.
    # **#376 moves the denominator and the *other* numerator**, which four consecutive landings
    # before it did not: `Projector.java` contains `Recorder` **zero** times in 870 lines, so
    # `recorder_hits` holds at 48 — and it contains `Interpreter` **once**, at `:64`'s
    # `batchMode = Interpreter.isBatchMode()`, a field whose only two readers sit inside a block
    # ij1 has commented out. `ij1/projector.py` transcribes the dead field and names the class
    # in the comment saying why it is dead, so `interpreter_hits` below rises. That is this
    # pin's blind spot from a **fourth** direction and the sharpest of them: a module that names
    # the class *only* to record that ij1 wrote the name and then read it nowhere.
    # **#452 moves the denominator and neither numerator**, which is the plainest reading this
    # pin has recorded: `ThresholdAdjuster.java` names `Recorder` on **23** lines — it imports
    # the class at `:11` and records on five of its arms (`:392-396`, `:519-528`, `:740-744`,
    # `:799-820`, `:862-865`) — and `ij1/threshold_adjuster.py` names
    # it **zero**, because every one of those eleven sits below `show()` and the module refuses
    # there. So a landing can leave both numerators still where a landing that transcribed
    # nothing of the class would leave them, while the class it read is one of the more
    # Recorder-dense files in ij1. The pin's subject is what PyFiji *says*, and a refusal says
    # the least.
    # **#354 moves the denominator alone, and it is the one landing here whose class forks on
    # macro-ness in as many words and still names neither counted class.**
    # `CalibrationBar.java` contains `Recorder` **zero** times and `Interpreter` **zero**
    # times in 511 lines — and it is not macro-blind: `:106`'s `if (IJ.isMacro())` rewrites
    # nine fields and `:213`'s `if (!IJ.isMacro())` guards all nine static writes, so the two
    # arms this row has are chosen by the *state* `ij.macro.Interpreter` leaves behind rather
    # than by the class. `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null`
    # (`IJ.java`), so the name is one call away and ij1 never writes it here. That is this
    # pin's blind spot from a **fifth** direction: a file can be *about* the macro fork
    # throughout and name neither class, because the fork is asked through `IJ`.
    # **#387 moves the denominator alone as well, and it is the dullest case there is** — which
    # is worth one line beside the four above because they were all interesting. Neither
    # `StackCombiner.java` nor `ij1/stack_combiner.py` contains either word: 174 lines that do
    # not fork on macro-ness at all, do not record, and reach `Macro.getOptions` only through
    # `GenericDialog`. Three of the five entries above describe a class that is *about* the
    # fork and names neither counted class; this one describes a class that simply is not, and
    # the denominator moves for both alike.
    # **#410 moves the denominator alone too, and it is the dullest case with a twist.**
    # `ij1/avi_writer.py` reaches `ij.macro`'s fork at one statement — `show_dialog` calls
    # `Macro.getOptions` and `Macro.setOptions` (`AVI_Writer.java:116`, `:121`) and rewrites
    # the options string twice on the way through — and still names **neither** counted
    # class, because it goes through `pyfiji.ij1.macro` rather than through `ij.Recorder` or
    # `ij.macro.Interpreter`. That is this pin's blind spot from a **sixth** direction, and
    # the sharpest: a file that silently edits what a macro said is a file with a strong
    # claim on the word *recorder*, and neither word appears in it.
    # **#429 moves the denominator alone, and it is the sixth blind spot's opposite.**
    # `ij1/line_graph_analyzer.py` names neither class because `LineGraphAnalyzer.java` has
    # nothing to name: 262 lines with no `GenericDialog`, no `Macro.getOptions` and no
    # `Recorder` call anywhere in them. #387's entry is the nearest and it still reaches the
    # fork *through* a dialog; this row has no dialog to reach it through, so the click is
    # the same statement for the same statement whether a macro is running or not.
    # **#408 moves the denominator alone, and it is #410's twist restated with the fork
    # *read* rather than rewritten.** `ij1/xy_coordinates.py` asks `macro.get_options()` at
    # `takes_selection_door` — `XYCoordinates.java:26` — and that reading is the whole of the
    # row's headline finding, because `:27`'s other half asks `IJ.isMacro()` instead and the
    # two disagree. So a module whose *subject* is the macro fork names neither counted class
    # again, for #410's reason exactly: `pyfiji.ij1.macro` is not `ij.Recorder` and not
    # `ij.macro.Interpreter`. Sixth blind spot, second instance, and the first where what the
    # module does with the fork is the thing the ticket was about.
    # **#390 moves the denominator alone, and it is the sixth blind spot from a seventh
    # direction and the flattest one yet.** `ij1/stack_reducer.py` reaches the fork the way
    # #387's does -- through a `GenericDialog` whose macro arm `pyfiji.ij1.macro` answers --
    # and `StackReducer.java` names neither counted class in 105 lines. What it adds is that
    # the fork is *load-bearing on a measured cell* and still invisible here: `run.hzt.nan`
    # drives `reduction=abc` through `getNextNumber`'s macro arm, which is the only statement
    # in the class that logs anything a user did not ask for, and it is
    # `GenericDialog.java:1223-1227`'s `IJ.error` rather than a `Recorder` call.
    # **#450 moves the denominator alone, and it is the sixth blind spot's plainest case by
    # some distance.** The four entries above reach the macro fork through *something* — a
    # dialog, a `Macro.getOptions` read, a `getNextNumber` — and each explains why naming
    # neither counted class is still right. `ij1/xy_writer.py` reaches it through nothing at
    # all: `XYWriter.java` is sixty-five lines with no `GenericDialog`, no `Macro`, no
    # `Recorder` and no `Interpreter`, and the one dialog it opens is a `SaveDialog` PyFiji
    # refuses at. The oracle drives the row under macro options, so the fork is exercised
    # twenty-four times in the reference and named zero times in the module — which is the
    # blind spot stated as plainly as this pin will ever get to state it.
    # **#430 moves the denominator alone for a sixth time**, and it is the fifth blind spot's
    # case rather than the sixth's: `ij1/roi_writer.py` is fifty-four lines with no
    # `GenericDialog`, no `Macro`, no `Recorder` and no `Interpreter` — the same absence #450's
    # entry above describes — but its oracle drives the row under macro options **forty-eight**
    # times, twice a case, because this row is measured by saving twice. The fork is exercised
    # twice as often as the module before it and named exactly as often: never.
    # **#373 moves the denominator alone for a seventh time**, and it is the first of the
    # seven where the blind spot is arguably not one. `ij1/measurements_writer.py` names no
    # `GenericDialog`, no `Macro`, no `Recorder` and no `Interpreter` — the same absence as
    # the two entries above — but unlike them its oracle drives **nothing** under macro
    # options: all 35 cases hand a writer a path outright, and `env.macro.options` is
    # `<null>`. So the fork this pin is blind to is not merely unnamed here, it is untaken,
    # and `docs/wayfinder/macro-fork.tsv:85` records the class's own arm
    # (`structural:save-dialog@MeasurementsWriter.save:39`) from a different instrument
    # entirely. A denominator that counts modules cannot tell *unnamed* from *unreached*, and
    # this is the entry that says so.
    # **#355 moves the denominator alone for an eighth time, and it is the first of the eight
    # where the module names `Macro` in its own code and still does not move the numerator.**
    # `ij1/circular_roi_maker.py` imports `macro` and `run:22` is
    # `macro.get_options() is not None` — the fork itself, transcribed — but the numerator
    # counts `Recorder`, which this class has no call to anywhere. So the pair is doing what
    # it says for once: the denominator grew by the module and the numerator held because the
    # class really does not record. The seven entries above are all *unnamed* or *unreached*;
    # this one is **named, reached and irrelevant to the numerator**, which is the third thing
    # a module can be and the first time this pin has seen it.
    # **#367 moves the denominator alone for a ninth time, and it is the eighth entry's case
    # again with one more thing named.** `ij1/grid.py` imports `macro` and `show_dialog:149`
    # is `macro.get_options() is not None` — the fork transcribed, as `circular_roi_maker`'s
    # is — and it *also* names `GenericDialog.showDialog`'s macro arm in prose, because the
    # dispose-and-call-the-listener-again behaviour is the whole of §5 of its rows doc. The
    # numerator still holds, because the numerator counts `Recorder` and this class has no
    # call to one anywhere: `docs/wayfinder/recorded-defaults.tsv:85` records *nothing
    # recorded* for the row, which is the same fact from the instrument's side.
    #
    # So two of the nine are now *named, reached and irrelevant to the numerator*, and the
    # second one reached the macro arm **twice per drive** where the first reached it once.
    # A denominator that counts modules cannot tell that either.
    # **#389 moves the denominator alone for a tenth time, and it is the first of the ten
    # where the module names neither `Macro` nor `Recorder` anywhere at all.**
    # `ij1/stack_plotter.py` imports `ij` and `shortfall` and nothing else from the macro
    # side, because `StackPlotter` has no options fork and no dialog to fork over: the class
    # is 93 lines with two `IJ.error` calls and a loop in it. So the pair reads *unnamed*
    # here in the plainest sense the eight earlier entries were reaching for, and the one
    # macro-visible thing this row does is invisible to both halves — `IJ.error(title, msg)`
    # reaches `Macro.abort()` (`IJ.java:852`) through a static in a different file, so a
    # click on either error arm **stops a running macro** and neither counter can see it.
    # `docs/wayfinder/stack-plotter-reference.tsv`'s `guard`/`macro.abort` cell is where that
    # is recorded instead.
    # **#445 moves the denominator alone for an eleventh time, and it names `Recorder` in a
    # docstring while the *class* records nothing.** `ij1/stack_labeler.py` is 960 lines of a
    # class whose whole macro surface is `Macro.getOptions`/`Macro.setOptions` — the reset at
    # `showDialog:66-75` — and it never touches `Recorder`, because a `PlugInFilter`'s options
    # are recorded by the filter runner and not by the filter. So the numerator holds at 48 for
    # the eleventh consecutive landing while the denominator moves, and this one differs from
    # #389's in the one way worth recording: #389's module named *neither* class anywhere, and
    # this one names `Macro` throughout and `Recorder` nowhere. A pair that counts modules
    # cannot separate *does not record* from *is recorded for*, which is the same blind spot
    # the ten entries above found from ten other directions.
    # **#482 moves both halves for the first time in twelve landings**, and the numerator
    # moves by one where the denominator moves by two. `ij1/save_dialog.py` and
    # `ij1/ui/save_dialog.py`'s transcription half is the two modules; the *numerator* gains
    # exactly one, because `SaveDialog.getFileName` names `Recorder.recordPath` at `:253-254`
    # in the docstring that declines to transcribe it, and the Qt half names neither class.
    #
    # Which is the blind spot the eleven entries above found from eleven directions, seen from
    # the twelfth: the numerator counts modules that **name** `Recorder`, and the one that
    # joined names it in order to say it is not there. A pair that counts modules cannot
    # separate *records* from *declines to record*, any more than it could separate *does not
    # record* from *is recorded for*.
    # **#483 moves both halves a second consecutive time**, 49 -> 50 and 244 -> 247, and it
    # is the same shape as #482's read one level sharper: three modules arrive
    # (`ij1/text_panel.py`, `ij1/text_window.py`, `ui/text_window.py`) and exactly one names
    # `Recorder` — `ui/text_window.py`, whose `closeEvent` records that
    # `ui/plug_in_frame.PlugInFrame.closeEvent` names `Recorder.record("run", "Close")` as an
    # absence **and that this class does not owe it**, because `TextWindow.processWindowEvent`
    # has no `Recorder` line at all. So the numerator gains a module whose only sentence about
    # `Recorder` is that ij1 does not call it here, which is a third thing the pair cannot
    # separate from the two it already could not: *records*, *declines to record*, and *is the
    # one place in the tree that says ij1 itself does not record*.
    # **#369 moves both halves by one a third consecutive time, and the numerator moves for a
    # *fourth* distinct reason.** `ij1/histogram.py` names `Recorder` in the sentence
    # that declines to transcribe `setupDialog:175-180`'s two `recordOption` calls — the only
    # two writes in that method, and what makes a click's answer reproducible from a recorded
    # macro afterwards. So the tally now holds four different relationships under one count:
    # a module that *records* (#319's `image_properties`), one that *declines to record*
    # (#482's `save_dialog`), one that says **ij1 itself does not record here** (#483's
    # `ui/text_window`), and this one, which names the class to say that **the row's only
    # recording happens in a branch PyFiji cannot reach at all** — `:175` and `:179` are both
    # below the `YesNoCancelDialog` at `:170`.
    #
    # Which is the blind spot the thirteen entries above found from thirteen directions, seen
    # from the fourteenth. Both pins move by one, so the ratio held (51 against 35).
    # **#378 moves the denominator alone, a thirteenth time.** `ScaleBar.java` contains
    # `Recorder` zero times in 862 lines and `Interpreter` zero times as well, so
    # `ij1/scale_bar.py` names neither class and both numerators hold while `total` rises with
    # the module. It is #354's entry above with the fork one step further away: that class at
    # least asks `IJ.isMacro()` in as many words, and this one asks it too
    # (`askUserConfiguration:230`) *and* reads `Macro.getOptions()` twice
    # (`computeDefaultBarWidth:165`, `dialogItemChanged:726`) — three statements whose whole
    # subject is the macro fork, and the two counted class names appear in none of them.
    # **#407 moves both halves by one, and the numerator moves for a *fifth* distinct
    # reason — the first that is not about a statement at all.** `SurfacePlotter.java`
    # contains `Recorder` **zero** times in 468 lines, exactly like #378's `ScaleBar.java`
    # one entry up, and `ij1/surface_plotter.py` names the class anyway: its docstring
    # cites `docs/wayfinder/recorded-defaults.md:117`, which is what ij1's own Recorder
    # wrote down when a human clicked the row, and that document is how this landing knows
    # the committed cell describes the other arm. So the tally now holds five
    # relationships under one count: a module that *records*, one that *declines to
    # record*, one that says **ij1 does not record here**, one whose only recording is
    # below a refusal — and this one, which names the class to cite a **document the class
    # produced**, on a row whose own source never mentions it.
    #
    # Which is the blind spot the fourteen entries above found from fourteen directions,
    # seen from the fifteenth. Both pins move by one, so the ratio held (52 against 35).
    # **#371 moves the denominator by TWO and the numerator by one**, which no entry above
    # has: every landing here brings one module or none, and this one brings two —
    # `ij1/lut_editor.py` and `ij1/spline_fitter.py`. The second names neither class, because
    # `ij.measure.SplineFitter` is arithmetic with no session in it at all; the first names
    # `Recorder` for a **sixth** distinct reason, and it is the plainest of the six: `:40` and
    # `:61` are `Recorder.suspendRecording()` and `resumeRecording()`, a real pair of calls in
    # the row's own source, and the module says there is **nothing to suspend** — the whole
    # `Recorder` is a refusal shell, so the two statements have no observable here rather than
    # an approximated one.
    #
    # So the tally holds six relationships under one count: a module that *records*, one that
    # *declines to record*, one that says ij1 does not record here, one whose only recording
    # is below a refusal, one that cites a document the class produced — and this one, which
    # names the class to say the call is a **no-op in this port**. The ratio moved for the
    # first time in four landings (52/250 -> 53/252), and it moved because of the module that
    # is not the row's.
    # **#375 moves the denominator by one and the numerator by nothing** (53/252 -> 53/253),
    # which is the commonest shape on this list and is worth one line because of *why* it is
    # common here. `ij1/orthogonal_views.py` never names `Recorder`, and the class it
    # transcribes never names it either: `Orthogonal_Views.java` has no `Recorder` in its
    # 1,033 lines, because nothing it does is a macro-recordable command — the row installs a
    # live view and every subsequent change arrives through a listener, not through an
    # `Executer`. So the ratio falls for the plainest possible reason, and the sixth
    # relationship above keeps its count while a seventh kind of module arrives: one with
    # nothing to say about recording at all.
    # `total` is `port_barrier.MODULES`, which #495 moves 253 -> 255 with `ij1/editor.py` and
    # `ui/editor.py`. `recorder_hits` is unmoved at 53: neither new module names `Recorder`,
    # because `Editor`'s two `IJ.recording()` sites are in `close` and `saveAs`, and the first
    # is inherited from `ui/plug_in_frame.py` -- which already counts -- while the second is
    # below `ij.io.SaveDialog`'s editor arm and is not transcribed.
    # **#494 moves the denominator by four and the numerator by nothing** (53/255 ->
    # 53/259), the largest denominator move this list has recorded and #375's shape at four
    # times the scale. `ij1/bmp_writer.py`, `fits_writer.py`, `pnm_writer.py` and
    # `text_encoder.py` name `Recorder` nowhere, and neither do the four ij1 classes they
    # transcribe -- for a reason one step more specific than #375's: a writer is reached
    # *through* `FileSaver` from an `Executer` that has already recorded the command, so
    # there is nothing left at this depth to record. Four modules, one reason, and the
    # seventh kind of module that entry names arriving four at once.
    # **#499 moves the denominator by two and the numerator by one** (53/259 -> 54/261), and
    # the namer is `ui/plug_in_dialog.py` -- which is #406's reading repeated exactly, one AWT
    # superclass over: `PlugInDialog.windowClosing` carries the same
    # `Recorder.record("run", "Close")` as `PlugInFrame`'s (`:35-36` against `:33-34`), because
    # the two files are the same file twice. `ui/color_picker.py` is the other arrival and names
    # neither word: `ColorPicker`'s own `Recorder` calls are all inside `ColorCanvas`'s mouse
    # handlers, which `ij1/color_picker.py` rules out under `Toolbar.setForegroundColor` and
    # which that module's docstring names rather than this one's. So a window class moves this
    # pin by one and the window it opens moves it by none, which is #427's reading from the
    # third direction: the recorder's reach follows the *closeable frame*, not the widgets.
    # **[#500](https://github.com/aseeber/PyFiji/issues/500) moves the denominator by one and the
    # numerator by two** (54/261 -> 56/262), which is the first time the numerator has
    # outrun the denominator. `ij1/system_properties.py` is the one new module and names
    # neither word. The two new namers are modules that already existed:
    # `ij1/stack_writer.py` and `ij1/avi_reader.py`, each of which gained a transcribed
    # `showDialog` and with it a named `gd.setSmartRecording(true)` absence --
    # `GenericDialog`'s private flag, read at `:1205`, `:1330` and `:1428`, all three
    # gating `Recorder` output.
    #
    # So the eighth kind of module arrives: not one whose *class* mentions the recorder,
    # but one whose dialog does, two statements below the arm the reference measured.
    # #427's reading holds from a fourth direction -- the recorder's reach follows what
    # a transcription actually reaches, and a module that stopped three statements
    # earlier had nothing to name.
    # **#501 moves the numerator by one and the denominator by nothing** (53/259 ->
    # 54/259), which is the *inverse* of the four entries above and the first time this ratio
    # has moved that way. No module arrived; `ij1/commands.py` started naming `Recorder`,
    # because `Commands.closeImage` was transcribed and its `:139-145` bracket is ij1's own
    # recorder call at the bottom of a method the ticket built. So the seven relationships
    # this tally holds gain an eighth, and it is the only one that is about a *statement
    # inside a landed row* rather than about a module's relationship to recording: the class
    # was already here and one of its arms was not.
    #
    # `Recorder.setCommand(null)` at `:144` is why the sentence is there rather than absent —
    # it is ij1 **suppressing** the `run("Close")` line the `Executer` would otherwise write,
    # so a port that built the recorder and not this line would record `File ▸ Close` twice.
    # A named absence whose content is *what ij1 does not record*, which is `curve_fitter`'s
    # shape below on the other pin.
    # **[#510](https://github.com/aseeber/PyFiji/issues/510) moves both by three** (57/262 ->
    # 60/265), and for the first time the numerator and the denominator move by the *same*
    # amount while being about different modules. Three modules arrive and three start naming
    # `Recorder`, and they are not the same three:
    #
    #     ij1/file_opener.py     arrives, names it   `openImage`'s suspend/resume bracket (:52, :54)
    #     ij1/import_dialog.py   arrives, names it   three `Recorder.recordCall`s (:177, :200, :218)
    #     ij1/image_reader.py    arrives, silent     a byte reader has no recorder in it
    #     ij1/raw.py             was here, names it  `Raw.open:30` calls `open(false)` and
    #                                                `ImportDialog.openImage:215` calls
    #                                                `openImage()`, and the *only* difference
    #                                                between those two doors is the bracket
    #
    # That last one is the ninth kind of module this tally holds, and it is the sharpest:
    # `raw.py` names the recorder not to declare an absence but to explain why two methods
    # that do the same thing both exist. A port that collapsed them would lose ij1's one
    # distinction between a raw open that is recorded and one that is not — so the sentence
    # is load-bearing for a *transcription decision* rather than for a gap, which no earlier
    # entry here is.
    # **[#519](https://github.com/aseeber/PyFiji/issues/519) moves the denominator alone**
    # (60/265 -> 60/266): `ij1/image_roi.py` arrives and names no recorder, because
    # `ImageRoi.java` has none — 151 lines of pixels, an opacity and a composite, with
    # nothing in ij1's own file that records or suspends. That is the plainest arrival this
    # tally has had and it is worth one line for being plain: the ratio falls because a
    # module exists, not because anything about recording changed, which is what a
    # denominator is for and what the two previous entries' equal moves made easy to forget.
    # **[#528](https://github.com/aseeber/PyFiji/issues/528) moves the numerator alone**
    # (60/266 -> 62/266), which is the exact inverse of the entry above and the first time
    # this tally has had one. No module arrives — the ticket adds three methods to two existing
    # classes and three module functions to files that already parse — and **two modules start
    # naming the recorder**:
    #
    #     ij1/text_panel.py     `saveAs:1064-1071` is three `Recorder.record` arms writing two
    #                           strings, chosen by whether the panel is the Results window
    #     ui/editor.py          `saveAs:1340-1341` is a fourth, `record("saveAs", "Text", path)`
    #
    # So a denominator that cannot move and a numerator that does is this pin measuring what
    # it is for: the share of the port that has had to say *ij1 records here and PyFiji has no
    # recorder*. Every entry above moved it by arriving; this one moves it by **transcribing
    # deeper into a module that was already here**, which is the only way the ratio can rise
    # without the port growing.
    # **63 of 267 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and this is
    # the first entry where **both** terms move — a new module arrives *and* it names the
    # recorder. `src/pyfiji/ij1/overlay_commands.py` was already in the denominator; what is
    # new is `OverlayCommands.flatten`'s `:343-344`, `Recorder.recordCall("imp = imp.flatten();")`,
    # declined at the one statement a built row reaches. The denominator moves for an
    # unrelated reason — `src/pyfiji/raster_painter.py`, a Painter adapter with no recorder
    # in it — so the ratio rises on a numerator and a denominator that have nothing to do
    # with each other, which is the case the entries above could not produce.
    # **64 of 268 with [#536](https://github.com/aseeber/PyFiji/issues/536)**, which is the
    # entry above with the two terms **joined**: `src/pyfiji/ij1/non_blocking_generic_dialog.py`
    # is the arriving module *and* the naming one, so this is the first move where a single
    # file supplies both. The sentence it adds is `GenericDialog.java:1855-1856`'s
    # `Recorder.resetCommandOptions()` — guarded by `this instanceof NonBlockingGenericDialog`,
    # so it fires for **this subclass only** and for nothing else in ij1, which makes it the
    # tenth kind of module here: one whose recorder sentence is about a statement no other
    # class in the tree can reach. #145 measured that it is also the one difference between
    # the two `GUI.newNonBlockingDialog` arms that could move a reference key, so the ratio
    # rises on the single most consequential `Recorder` call this port has had to decline.
    # **65 of 269 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, and the two
    # terms move on **two different files of one class**, which is the entry above split back
    # apart. The denominator gains `src/pyfiji/ui/roi_manager.py`, which does not name the
    # recorder at all; the numerator gains `src/pyfiji/ij1/roi_manager.py`, which was already
    # in the denominator and named it **nowhere** before this ticket. So the module that
    # arrived and the module that started naming are a window and its model, forced apart by
    # ADR 0009 — the only split in this tree that can move both terms while neither file is
    # responsible for the other's movement.
    #
    # Three sentences arrive and they are three different statements of one class:
    # `delete:2637`'s `Recorder.record("roiManager", "Deselect")`, `actionPerformed`'s
    # `allowRecording` bracket (`:215`, `:292`) which is the only thing that method's first
    # and last statements do, and `itemStateChanged`'s `:307-313`/`:326-331` pair with the
    # `recordShowAll` flag they gate. An eleventh kind of module, then: one whose recorder
    # sentences are about a **flag** rather than a call, because two of the three decline a
    # statement whose whole purpose is to decide whether a later `record` fires.
    #
    # **66 of 271 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and the split is
    # the entry above's **inverted**. There, a window and its model moved the two terms
    # separately; here the denominator gains **two** files — `src/pyfiji/ui/channels.py` and
    # `src/pyfiji/ui/frame_commands.py`, both windows, neither naming the recorder — while the
    # numerator gains **one**, and the one is `src/pyfiji/ij1/channels.py`, a module that has
    # been in the denominator since #335 and said nothing about the recorder until its row ran.
    #
    # So a landing of two rows moves the numerator by one, and *which* of the two is the
    # finding: `Channels.itemStateChanged` is twenty-one `Recorder` lines (`:228-248` and
    # `:256-272`), every one of them below a statement the port now reaches, where
    # `Commands.java` has no `Recorder` call anywhere in its 192 lines. **Two sibling window
    # classes in one package, and only one of them records** — which is ij1's own division
    # between a window that changes an image and a window that runs other rows.
    # **66 of 272 with [#548](https://github.com/aseeber/PyFiji/issues/548)**: the
    # denominator gains `src/pyfiji/ij1/shape_roi.py` and the numerator does not move, which
    # is the plainest reading this pin has had. `ShapeRoi.java` contains no `Recorder` call in
    # its 1,212 lines — a selection class records nothing, because recording happens where a
    # *command* runs — so a whole new `ij.gui` module is a denominator-only arrival. The entry
    # above is the interesting case (a module already in the denominator joining the numerator
    # when its row ran); this is the dull one, and the pair is what the ratio is for.
    # **66 of 273 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, the same
    # denominator-only arrival from a module that could not have joined the numerator *in
    # principle*: `ij1/zip_output_stream.py` stands in for a JDK type, and the `Recorder` is
    # ij1's. #548's new module had a `Recorder`-free ij1 class behind it and this one has no
    # ij1 class at all, so the ratio's denominator is now measurably not a count of ij1
    # classes — which nothing had said about it before.
    # **`total` 273 -> 274 with [#547](https://github.com/aseeber/PyFiji/issues/547)**,
    # a denominator-only arrival for the third consecutive landing and from a fourth
    # direction: `src/pyfiji/ui/sync_windows.py` is a **widget**. #546's entry above says
    # the denominator is measurably not a count of ij1 classes; this one says it is not a
    # count of transcriptions either. `recorder_hits` holds at 66 because `ui/` has never
    # named the `Recorder` and the one statement of `SyncWindows.java` that would
    # (`PlugInFrame.java:33-34`'s `Recorder.record("run", "Close")`) is already a named
    # absence in `ui/plug_in_frame.py`, inherited rather than restated.
    # **`total` 274 -> 275 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, a
    # denominator-only arrival for the fourth consecutive landing and from the same
    # direction as #547's: `src/pyfiji/ui/contrast_adjuster.py` is a widget.
    # `recorder_hits` is **67** and not 66, which is the first time this pin's numerator has
    # moved from a `ui/` file: `ContrastAdjuster.java` has eight `Recorder` call sites —
    # more than any other class this port has transcribed — and the window's `_apply`
    # docstring names the bracket as the standing absence it is rather than inheriting a
    # sentence from `ui/plug_in_dialog.py`, because `apply:724-734` records a *different*
    # thing from `PlugInFrame`'s close (`"Apply LUT"` with an option word) and a sentence
    # that said *inherited* would be describing the wrong statement.
    # **(67, 275) -> (69, 276) with [#555](https://github.com/aseeber/PyFiji/issues/555)**,
    # and the numerator moves from a `ui/` file for the **second** consecutive landing --
    # which retires the entry above's *first time* clause and replaces it with a shape:
    # `ThresholdAdjuster.java` has six `Recorder` call sites (`:392-396` for the mode
    # choice, `:519-529` in `autoSetLevels`, `:740-745` in `reset`, `:799-822` in `doSet`
    # and `:862-866` in `runThresholdCommand`), and the window names the bracket at the two
    # arms where a reader would otherwise look for it. A class whose every action records is
    # a class whose port names the absence more than once, so the numerator tracks ij1's
    # `Recorder` density rather than the landing's size.
    # **(69, 276) -> (70, 278) with [#561](https://github.com/aseeber/PyFiji/issues/561)**,
    # and it is the first landing to move the numerator from an `ij1/` file in four — which
    # is the entry above's shape read from the other end. `DirectoryChooser.java` has
    # **one** `Recorder` call site (`:122`'s `Recorder.recordPath(title, directory)`) against
    # `ThresholdAdjuster`'s six and `ContrastAdjuster`'s eight, and `ij1/directory_chooser.py`
    # names it anyway, in `RECORDER_ABSENT` — because it is the statement that *writes* the
    # key the class's own macro arm reads back at `:22-24`, so a reader following that arm
    # arrives at an absence or at nothing.
    #
    # So the numerator does **not** only track ij1's `Recorder` density: a single call site
    # earns a sentence when it closes a loop inside the same class. `total` 276 -> 278 is the
    # fifth consecutive denominator arrival and the first **pair**, one `ij1/` file and one
    # `ui/` file, which is ADR 0009's two-file shape arriving in this census too.
    # **(70, 278) -> (71, 278) with [#564](https://github.com/aseeber/PyFiji/issues/564), and
    # it is the first entry in this ledger whose DENOMINATOR DOES NOT MOVE.** Read the column
    # back: 63/267, 64/268, 65/269, 66/271, 66/272, 66/273, 67/275, 69/276, 70/278 — the
    # numerator has held twice (#548, #546) and `total` has gained one or two every single
    # time. So the ratio has never before risen on a tree of the same size.
    #
    # What makes it possible is the landing's shape rather than anything about recording: a
    # 1,244-line class finished **in place** adds no file, so `port_barrier.MODULES` is flat
    # at 278 on the same commit and this denominator reads the same population. The numerator
    # gains `src/pyfiji/ij1/particle_analyzer.py`, which was already in the denominator and
    # named the recorder **nowhere** before this ticket — #537's numerator half exactly, with
    # the window that ADR 0009 forced apart there simply absent here.
    #
    # The sentence is `setSmartRecording`, called three times in one method
    # (`ParticleAnalyzer.java:366`, `:384`, `:403`), and all three are named in
    # `show_dialog`'s docstring rather than stubbed. It is a **fourth** kind of entry for the
    # numerator: not density (#555's six call sites), not a loop closed inside one class
    # (#561's single `recordPath`), and not a window's own bracket (#554) — but a suppression
    # of a recording this port does not make, where the faithful thing to write is the reason
    # the statement exists. A reader who finds the three calls missing learns that what they
    # suppress is the recording of a field left at its default, which is a fact about the
    # macro a click writes and not about the dialog.
    # **(71, 278) -> (71, 281) with
    # [#569](https://github.com/aseeber/PyFiji/issues/569)**, and it is the **first entry
    # in this ledger whose numerator does not move while the denominator does** — the exact
    # inverse of the entry above, which was the first whose denominator held. Three modules
    # arrived (`ij1/histogram_plot.py`, `ij1/histogram_window.py`, `ui/histogram_window.py`)
    # and **none of them names the recorder**, which is a fact about the classes rather
    # than about the port: `HistogramPlot.java` and `HistogramWindow.java` contain
    # `Recorder` once between them, in the `Live` button's own import list, and nothing on
    # the row's path records anything. A histogram is a picture of an image, and ij1
    # records the *command*, not the picture.
    #
    # Read with the entry above, the pair now bounds the ratio from both sides on
    # consecutive landings: a 1,244-line class finished in place moved the numerator and
    # not the denominator, and three new files moved the denominator and not the numerator.
    #
    # **(71, 281) -> (71, 283) with [#572](https://github.com/aseeber/PyFiji/issues/572)**, the
    # entry above repeated with a different cause, which is what turns one reading into a rule.
    # Both new files are writers — `ij1/png_writer.py` and `ij1/png_image_writer.py` — and
    # **neither names the recorder, because ij1's `PNG_Writer` does not either.** `grep -n
    # Recorder` over `PNG_Writer.java` returns nothing: the row records through
    # `ij.plugin.filter.Writer`'s own dispatch and the format writers are below that level. So
    # the ratio falls, and what it is measuring when it falls is a **JDK stand-in** joining the
    # denominator — `png_image_writer.py` is not ij1's code at all and could not name an ij1
    # class if it wanted to, which is the second time this census has counted a file of that
    # kind (`zip_output_stream.py` was the first) and the first time two arrived at once.
    #
    # **(71, 283) -> (71, 284) with [#570](https://github.com/aseeber/PyFiji/issues/570)**, a
    # **third** consecutive landing on which the numerator holds and the denominator moves,
    # and the cause is the third of three. #569's was a class finished in place; #572's was
    # two JDK stand-ins that could not name an ij1 class if they wanted to; this one is
    # `ij1/plot.py`, which is ij1's own code and **could** name the recorder and does not,
    # because `Plot.java` does not either. `grep -n Recorder` over it returns nothing: a plot
    # is built by a plugin that records, and the drawing class below it has no macro surface.
    # So the three causes are *a finished class*, *a foreign class* and *a class ij1 wrote
    # with no recorder in it*, and only the last of the three is evidence about ij1 rather
    # than about this port's shape.
    #
    # **(71, 284) -> (73, 295) with [#578](https://github.com/aseeber/PyFiji/issues/578)**,
    # which ends a run of three and does so in the **largest** denominator move this ledger
    # has: eleven modules for one queue label. Two of the eleven name the recorder and the
    # pair is the point —
    #
    #   * `ij1/interpreter.py`, because `Interpreter.runMacro:191` ends
    #     `Recorder.recordInMacros = false` and that entry point is a named absence. So the
    #     name is here for the **fifth** reason this ledger records, *this is absent*, which
    #     is the one `ij1/curve_fitter.py` introduced.
    #   * `ij1/multi_line_label.py`, because `new MultiLineLabel(s, n)`'s only caller in the
    #     1.54p tree is `ij.plugin.frame.Recorder` and the two-argument constructor is a
    #     named absence for that reason. That is a **sixth**: the name is not in the class
    #     being transcribed at all, it is in the *caller* a named absence had to cite to say
    #     why the arm has no door.
    #
    # And nine of the eleven do not name it, which is the three causes above arriving in
    # one commit: `ij/macro/`'s classes are a language, `java_stream_tokenizer` and
    # `java_math` are not ij1's code, and `macro_constants` is a table of names.
    # **(73, 295) -> (74, 295) with [#580](https://github.com/aseeber/PyFiji/issues/580)**,
    # the denominator **flat** -- no module arrived -- and one module gaining the word
    # without the landing touching the recorder at all. `ij1/projector.py` names it, and the
    # cause is a **seventh**: the sentence says which caller of an absent method is *not* a
    # recorded script. Its refusal cites `HyperStackConverter.toHyperStack`, and #580
    # measured that `Projector.java:220` is ij1's only caller of it outside the line
    # `Recorder.recordCall` writes -- correcting a #317 docstring that had said *nothing in
    # ij1 calls it either* and that this module had been quoting approvingly.
    #
    # So the word arrives here as **the thing a correction had to exclude**, which is the
    # inverse of the fifth cause (*this is absent*) and of the sixth (*the caller a named
    # absence had to cite*): there the recorder is the missing thing or the missing thing's
    # one caller, and here it is the caller a claim about callers has to set aside. Seven
    # causes now, and the ledger's standing reading holds -- this count moves with how the
    # port's prose is written and not with how much of ij1 the recorder touches.
    #
    # **(74, 295) -> (74, 296) with [#581](https://github.com/aseeber/PyFiji/issues/581)**,
    # the numerator flat over an arriving module -- `ij1/virtual_stack.py` -- and the cause
    # is the **first** of the three that stopped being the story at #578: a class ij1 wrote
    # with no recorder in it. `grep -n Recorder` over `VirtualStack.java` returns nothing,
    # and the reason is sharper than *"it is a storage class"*: a `VirtualStack` is never
    # the subject of a menu row, so no click ever lands on it and there is nothing for
    # `Recorder` to write. `ij1/file_info_virtual_stack.py` is the row's module and does not
    # name it either, for the same reason it never did -- `FileInfoVirtualStack.java`'s
    # recording happens in `ij.io.OpenDialog`, one class up.
    #
    # Seven causes, and the first of them has now arrived four times. That is the ledger's
    # own reading confirmed rather than extended: a landing's effect on this ratio is a fact
    # about *which ij1 files it happened to transcribe*, and a storage class is the commonest
    # kind of file to leave it flat.
    # **(74, 296) -> (74, 297) with [#588](https://github.com/aseeber/PyFiji/issues/588)**,
    # the numerator flat over an arriving module for the **fifth** time, and an eighth cause
    # for the census: the arriving file is in `ui/` and not `ij1/`. `grep -n Recorder` over
    # `ui/fitter.py` returns nothing, and it could hardly do otherwise — a Qt window is not
    # where ij1 records a macro line, `Fitter.java` itself contains the word nowhere, and
    # the one `Recorder` call anywhere near this row is `PlugInFrame.windowClosing`'s, which
    # `ui/plug_in_frame.py` has named absent since #406.
    # **74/297 -> 77/298 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and
    # the direction is the one this pin was least likely to move in: the ticket that *built*
    # the `Recorder` raised the number of modules naming it, because `ij1/recorder.py` gained
    # callers (`executer`, `generic_dialog`, `ij`) where it had only been cited in prose, and
    # `ui/recorder.py` is the one new module. So the count has never measured *absence* — it
    # measures how much of the tree has to know this class exists, and building it made that
    # larger rather than smaller. The paragraph above calls the pair a reading of the tree;
    # this is the reading that shows what the tree it reads is.
    # **77/298 -> 78/299 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, and
    # both halves move for a reason that has nothing to do with recording: the landing added
    # `src/pyfiji/ui/screen_grabber.py`, and the hit is `ui/main_window.py` gaining an
    # install line beside the clipboard's. The entry above says this pair measures how much
    # of the tree has to know this class exists; this says the denominator moves whenever
    # *any* module arrives, so the ratio is the reading and neither number is one on its own.
    # **78/301 -> 78/303 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, the
    # denominator alone and by **two** — `ij1/awt_listener.py` and `ui/awt_events.py`. The
    # entry above predicted exactly this shape and this is the largest instance of it: a
    # landing that made a menu row run end to end, added two modules, and taught neither of
    # them the word `Recorder`. Nothing about the numerator could have moved, because a
    # listener registry is not something ij1 records a macro line about — `Recorder` appears
    # nowhere in `Orthogonal_Views.java` either.
    # **78/303 -> 79/303 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, the
    # **numerator alone**, which is the exact inverse of the entry above and the first time
    # this pin has moved that way in six landings. No module arrived; `ij1/window_manager.py`
    # learned the word, because `WindowManager.setCurrentWindow:53-54` ends
    # `if (IJ.recording() && !IJ.isMacro()) Recorder.record("selectImage", …)` and #613
    # transcribed it with both conjuncts.
    #
    # It is also the cleanest specimen of #427's reading this pin has: the class answers the
    # recorder *itself* because there is no dialog in the path to do it for it. Selecting a
    # window is not a dialog, it is a side effect of activation, so ij1 cannot let
    # `GenericDialog.getNextNumber` record it on the way out and has to write the line at
    # the point the state changes. And the call is unreachable from this suite — nothing
    # opens a recorder window — so the numerator moved on a transcription that cannot run,
    # which is the blind spot the `paste_controller` entry above names from the other side.
    # **(79, 303) -> (81, 304) with [#615](https://github.com/aseeber/PyFiji/issues/615)**,
    # and the numerator moves for a **fourth** reason: two `ij1/toolbar.py` refusal
    # sentences name `Recorder.record("setTool", name)` -- `setTool2`'s, at
    # `Toolbar.java:889` -- and ij1 writes that line at the point the state changes for the
    # same reason the entry above gives, because selecting a tool is not a dialog either.
    # Both are unreachable from this suite: nothing opens a recorder window, and nothing
    # reaches `setTool2` at all. The denominator moves by one on
    # `ij1/macro_tool_runner.py`.
    # **(81, 304) -> (81, 306) with [#620](https://github.com/aseeber/PyFiji/issues/620)**,
    # the denominator alone and by **two** — `ij1/yes_no_cancel_dialog.py` and
    # `ui/yes_no_cancel_dialog.py` — which is #614's entry four above repeated exactly, down
    # to the size, and the repetition is the reading. That one added two modules to a landing
    # that made a menu row run and taught neither the word; so does this, and for the same
    # structural reason stated the other way round: ij1 records a macro line where a **state
    # change** has no dialog to record it on the way out, so a class that *is* the dialog
    # records nothing at all. `Recorder` appears nowhere in `YesNoCancelDialog.java`, and the
    # two `recordOption` calls this landing did transcribe (`IJ.setupDialog:1287,1291`) are in
    # `ij1/ij.py`, a module that already knew the word.
    # **(81, 306) -> (81, 308) with [#621](https://github.com/aseeber/PyFiji/issues/621)**,
    # the denominator alone and by two again — a **third** consecutive landing in which this
    # ratio's numerator does not move, and the first where ij1's own class *does* name the
    # recorder and the transcription still does not. `ij/plugin/Selection.java` names
    # `Recorder` **twenty-six** times — `:647`'s
    # `Recorder.recordCall("mask = imp.createThresholdMask();")` is the nearest, three
    # statements above the arm this landing built — and every one of the twenty-six sits in a
    # **different argument** of the same twenty-one-way chain, so `ij1/selection.py`
    # transcribes one arm of a thoroughly recording class and comes out at zero mentions. The
    # two entries above are classes that never say the word; this is
    # the first module here that is a *fraction* of a class that does, and the ratio cannot
    # tell the two apart. It gets one mention the day somebody builds `"threshold"`.
    # **308 -> 309 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one module
    # and no mention: `ij1/text.py` is `ij.plugin.Text`, 120 lines of ij1 that name the
    # recorder nowhere, so the numerator holds at 81 and the denominator moves. The entry
    # above is about a module that is a *fraction* of a recording class; this one is about a
    # whole class that simply does not record, which is the common case and is why this ratio
    # drifts down on most landings.
    # **309 -> 311 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, two
    # modules and no mention, and the pair is the **first split across the two layers**
    # this ratio has had. `ij1/lut_window.py` and `ui/lut_window.py` are the two halves
    # of `LutWindow`, which `LutViewer.java` names the recorder nowhere near; the
    # numerator holds at 81 again and the denominator moves by two for one class.
    #
    # Worth one line because it is the denominator's own blind spot: ADR 0002 splits a
    # window into two files, so a *window* costs this ratio twice what a plugin costs
    # it, and the drift the entry above calls *the common case* is partly a count of
    # how many windows this port has built rather than of how ij1 is written.
    # **311 -> 312 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one module
    # and no mention — `ui/control_panel.py` — and it is the entry above's *split* claim
    # meeting its first counter-example: a window that costs this ratio **once**, because
    # `ij1/control_panel.py` has been in the denominator since #321 and what arrived in it
    # this time was methods. So a window costs the denominator two files or one depending on
    # when its ij1 half landed, which is a property of the campaign's order and not of ADR
    # 0002 — and the entry above reads the two-file case as though it were the rule.
    # **312 -> 313 with [#612](https://github.com/aseeber/PyFiji/issues/612)**: the
    # denominator moves by one on `ij1/colors.py` and the numerator does not move at all,
    # which is the first landing of any size where it has not. `ij.plugin.Colors` names no
    # recorder and neither does any of the twelve macro built-ins this landing transcribed
    # -- so a slice of the **macro language**, the subsystem ij1's recorder exists to
    # *write*, added no mention of it at all. `ij.plugin.Recorder` is written to by the
    # things a user clicks and not by the language that replays them, and that is the
    # cleanest statement of the drift this ratio measures: the numerator is a count of
    # ij1's **click** surface and the denominator is a count of this port's files.
    # **313 -> 315 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, two modules
    # and the numerator flat again -- a second consecutive landing where it does not move,
    # and this one is the cleaner specimen of the two. `ij.plugin.JpegWriter` genuinely has
    # no `Recorder` in it, and `com.sun.imageio.plugins.jpeg` is not ij1 at all, so a
    # `Save As` row that a user clicks and that the recorder *does* record adds nothing here
    # -- because what the recorder writes is the row's label, from `Executer`, and the
    # modules this landing added sit below it. The numerator counts files that **mention**
    # the recorder, which is not the same as files a recorded click reaches.
    # **315 -> 316 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one
    # module and the numerator flat a **third** consecutive landing -- and this one is
    # the cleanest of the three, because `ui/memory_monitor.py` is a `ui/` file and the
    # recorder is a word that lives in `ij1/`. The denominator counts every module this
    # port has; the numerator counts files that **mention** the recorder; and a window
    # class added on the far side of the ADR 0009 seam can only ever move the first.
    # **316 -> 317 with Batch 2 (2026-11-12, P6-P9)**: +1 module (`ij1/ellipse_fitter.py`), 0 new `Recorder` mentions.
    # **317 -> 319 with Batch 5 (2026-11-15, B5-3/B5-9)**: +2 modules (`ij1/roi_properties.py`, `ij1/fits_reader.py`), 0 new `Recorder` mentions.
    # **319 -> 330 with Batch 6 (2026-11-18, B6-6/B6-7/B6-8)**: +11 modules (`ij1/roi_rotator.py`, `ij1/overlay_options.py`, `ij1/appearance_options.py`, `ij1/arrow_tool_options.py`, `ij1/line_width_adjuster.py`, `ij1/point_tool_options.py`, `ij1/proxy_settings.py`, `ij1/rect_tool_options.py`, `ij1/startup.py`, `ij1/wand_tool_options.py`, and ui counterparts), 0 new `Recorder` mentions.
    # **330 -> 331 with Batch 11 (2026-11-22, B11-3)**: +1 module (`ij1/memory.py`), 0 new `Recorder` mentions.
    # **331 -> 343 / 81 -> 82 by Batch 25 (2026-11-27)**: denominator matches `port_barrier.MODULES=343`; `Recorder` hits 82.
    # **343 -> 346 by Batch 27 (2026-12-01, B27)**: denominator matches `port_barrier.MODULES=346`; `Recorder` flat at 82.
    # **346 -> 347 by Batch 28 (2026-12-01, B28)**: denominator matches `port_barrier.MODULES=347`; `Recorder` flat at 82.
    # **349 -> 350 by Batch 30 (2026-12-03, B30)**: denominator matches `port_barrier.MODULES=350`; `Recorder` flat at 82.
    # **82 -> 81 by Batch 32 (2026-12-03, B32-2)**: `projector.py` retired its `Recorder` refusal docstrings; denominator flat at 350.
    # **81 -> 77 by Batch 33 (2026-12-04, B33)**: `threshold_adjuster`, `contrast_adjuster`, `stack_labeler`, and `recorder`/`save_dialog` retired `Recorder` refusal docstrings; denominator flat at 350.
    # **77 -> 76 by Batch 34 (2026-12-05, B34)**: `histogram` retired its `Recorder` refusal docstring; denominator flat at 350.
    # **76 -> 75 by Batch 35 (2026-12-05, B35)**: retired remaining `Recorder` refusal docstring pins; denominator `354` -> `383` by v0.5.0 (Layer B `ext/` + `api` modules).
    # **383 -> 384 by Batch 2026-12-11 (fijera-bench W1)**: +1 module (`bench_core.py`), 0 new `Recorder` mentions.
    # **384 -> 385 by Wave 6 (2026-12-10, W6-5)**: +1 module (`ext/doctor.py`), 0 `Recorder` mentions.
    # Batch AM (`ui/theme`) + Batch AN (`ui/crash_log`, 0 new `Recorder` mentions): 385 -> 387.
    # **387 -> 393 / 75 -> 76 by Batch batch/tiers-1-3 (2026-12-27)**: +6 Layer-B modules (`ext/*`), `ext/reproducibility.py` mentions `Recorder`.
    # **76 -> 77 by Batch batch/p0-core-p1-ram-transpiler (2026-12-28)**: `ext/scripting.py` mentions `Recorder` (wiring `macro_runner.python_runner_listener` for Recorder Python mode); denominator flat at 393.
    # **393 -> 395 / 77 -> 78 by Batch batch/wave1-improvements (2026-12-28)**: +2 modules (`ui/function_finder.py`, `ext/bioimaging_plugins.py`), +1 `Recorder` mention (`ProvenanceRecorder` in `src/pyfiji/api.py`).
    # **395 -> 397 by Batch batch/wave3-improvements (2026-12-28)**: +2 cleanroom Layer-B modules (`ext/spatialdata_bridge.py`, `ext/napari_npe2.py`), 0 new `Recorder` mentions (`interpreter_hits` flat at 69).
    # **397 -> 398 by Wave 2C (2026-12-29)**: +1 internal Layer-B module (`ext/_common.py`), 0 new `Recorder` mentions.
    # **398 -> 399 by fix/linux-desktop-testing (2026-12-31)**: +1 `ui/app_icon.py`, 0 new `Recorder` mentions.
    assert (recorder_hits, total) == (78, 399)
    # **`interpreter_hits` 29 -> 30 in the same landing, and from a module that is not the new
    # one** — which is this pin's own blind spot arriving for a third time and from the third
    # direction. `ij1/curve_fitter.py` gained `CurveFitter.do_fit`, whose docstring says the
    # class has **no** `Interpreter` (`CurveFitter.java:143`'s field is filled only by
    # `doFit(String)`, the macro-equation door this port does not build). So the word search
    # counts a sentence whose whole content is *this is absent*, exactly as `ui/paste_controller`'s
    # `close()` does one paragraph up and as #447's `IJ.isMacro()` did from the other side.
    # Read both pins as *modules that mention the class*, never as *modules that use it*.
    # **30 -> 31 with [#376](https://github.com/aseeber/PyFiji/issues/376)**, and this time it
    # *is* the new module — the first of the four blind-spot entries where the naming module is
    # the landing's own. `ij1/projector.py` names `Interpreter` for `Projector.java:64`'s
    # `batchMode` field, which ij1 fills and then reads only inside `:428-429`, two lines it has
    # commented out. So the word search counts a sentence whose whole content is *ij1 wrote this
    # name and no live statement reads it* — the entry above counts *this is absent*, and
    # between them the pair covers both ways a name can be in a file that does not use it.
    # **31 -> 32 with [#408](https://github.com/aseeber/PyFiji/issues/408)**, the new module
    # again and a **fourth** way a name reaches a file that does not use it.
    # `ij1/xy_coordinates.py` names `Interpreter` because it quotes `IJ.isMacro()` whole —
    # `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`) — and the quote is
    # load-bearing rather than decorative: `XYCoordinates.java:27` reads that predicate and
    # `:26` reads `Macro.getOptions()`, and the row's headline finding is that those two ask
    # different questions one line apart. So the disjunct has to be on the page for the
    # sentence to be true, and `ij1/ij.py:784-802` records that PyFiji's half of it is
    # permanently false.
    #
    # The three entries above count *this is absent*, *ij1 wrote this and commented out its
    # only reader*, and now *the name is inside a predicate quoted to be taken apart*. All
    # four are the same lesson and it is worth restating on the fourth: read both pins as
    # **modules that mention the class**, never as modules that use it.
    # **32 -> 33 with [#357](https://github.com/aseeber/PyFiji/issues/357)**, and it is
    # #408's fourth way for a **second** time — `ij1/composite_converter.py` names
    # `Interpreter` because it quotes `IJ.isMacro()` whole, `macroRunning ||
    # Interpreter.getInstance()!=null`, and that quote is the row's headline finding:
    # `CompositeConverter.java:45`, `:47` and `:74` ask about macros three times with two
    # predicates, and the one that decides which arm fires is the bare field. A reading that
    # dropped the disjunct would make the sentence *"two predicates"* unreadable. What is new
    # against #408 is that this module also names `Interpreter` for a **second** reason —
    # `Interpreter.isBatchMode()` at `:45`, which is a live conjunct of a statement this row
    # transcribes — so the fourth way and an ordinary use land in one file and the word
    # search cannot tell them apart. Read both pins as **modules that mention the class**,
    # never as modules that use it; the fifth restatement, and the first where the same file
    # would satisfy either reading.
    # **33 -> 34 with [#389](https://github.com/aseeber/PyFiji/issues/389)**, and it is a
    # **fifth** way for a name to arrive here, distinct from the four above: `ij1/
    # stack_plotter.py` names `Interpreter` in prose about the *instrument*, not about ij1's
    # arithmetic. `Interpreter.setBatchMode(true)` is what the oracle does so that
    # `output.show()` takes `ImagePlus.java:496-503` instead of building a `StackWindow`, and
    # the module says so because a reader asking how the row below the refusal was measured
    # without a window has to be told. The class is not transcribed, not quoted from ij1 and
    # not reachable from any statement in the file.
    #
    # So the four ways were *absent*, *dead in ij1*, *inside a quoted predicate* and *an
    # ordinary use sharing a file with one of those*; the fifth is **named by a measurement
    # note**. All five say the one thing: read both pins as **modules that mention the
    # class**, never as modules that use it — the sixth restatement, and the first where the
    # mention is about how this project measured rather than about what ij1 does.
    # **34 -> 35 with [#369](https://github.com/aseeber/PyFiji/issues/369)**, and it is #408's
    # third way — *inside a quoted predicate* — for a third time, with the quotation doing the
    # same job #357's did and pointing at #357. `ij1/histogram.py` quotes `IJ.isMacro()` whole,
    # `macroRunning || Interpreter.getInstance()!=null`, because `Histogram.java:34`'s third
    # disjunct asks it and `CompositeConverter` one class over asks the **bare field** at the
    # same fork — so the module names `Interpreter` in order to say which of two predicates
    # this row uses. Two modules now name the class for the same contrast, from the two sides
    # of it, and neither reaches a statement of `ij.macro.Interpreter`.
    #
    # Read both pins as **modules that mention the class**, never as modules that use it: the
    # seventh restatement, and the first where one module's mention exists because *another
    # module's row answered differently*.
    # **35 -> 36 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, and it is #408's
    # third way — *inside a quoted predicate* — a **fourth** time, in the first `ui/` module
    # ever to join this population. `ui/text_window.save_contents` quotes
    # `TextWindow.java:350`'s `IJ.macroRunning() || Interpreter.isBatchMode()` because that
    # disjunction is one of the five conjuncts guarding the Results window's save prompt, and
    # the method's whole content is which of the five this port falsifies. So the mention is a
    # *reason a branch is unreachable*, which is the same job the three quotations above do.
    #
    # What is new is the directory. Every earlier member is `src/pyfiji/ij1/`, and a reader
    # could have taken this pin for a census of the transcription; it is not — it is a census
    # of the **tree**, and a widget module can name `ij.macro.Interpreter` for exactly the
    # reason a transcription module can. Read both pins as **modules that mention the class**:
    # the eighth restatement, and the first where the module is not a transcription at all.
    # **36 -> 38 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and both
    # arrivals are one class split across two directories — `ij1/editor.py` and
    # `ui/editor.py`. That is the eighth restatement read a step further: the pin is a census
    # of the *tree*, and a class whose transcription is two modules contributes two mentions
    # for one class. `ij.macro.Interpreter` is what the editor's Macros menu (thirteen items)
    # and Debug menu (seven) stand on, so the mention is a named absence in the module half and
    # a raise in the window half — two shapes, one class, and this pin counts modules.
    # **38 -> 40 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, two arrivals and
    # neither is a new module: `ij1/image_window.py` and `ij1/stack_editor.py` both started
    # naming `Interpreter` because both transcribed a statement that reads it.
    # `ImageWindow.close`'s `:426` has `Interpreter.isBatchMode()` as one of six disjuncts, and
    # `StackEditor.convertStackToImages`' `:307-308` is `Interpreter.removeBatchModeImage` on
    # the arm a batch-mode image takes — which is the **only** live arm there, since
    # `ImagePlus.show`'s batch path never sets `win`.
    #
    # So this pin moves the same way the numerator above does and in the same commit, and both
    # movements are the shape neither had recorded: a *statement* arriving inside a module that
    # was already counted. Every earlier entry on both pins is a module arriving or a module
    # declining to mention. Read both as **modules that mention the class** and this is what
    # that phrasing has always allowed and never been shown.
    #
    # **40 -> 41 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, one module, and
    # it is a shape this block has not had: `ij1/file_saver.py` names `Interpreter` for the
    # first time because a ticket **removed** a refusal's subject rather than transcribing a
    # statement. `FileSaver.save`'s prompt was filed under a widget; `:53` is
    # `if (!IJ.isMacro())` and `IJ.isMacro()` is
    # `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`), so the sentence
    # has to name the predicate to say why the prompt is not on the arm anything measured.
    #
    # Every entry above has the mention arriving with a statement the module gained. This one
    # arrives with a statement the module still does not have and never will on that arm —
    # the class is named to explain an arm ij1 **skips**. That is the furthest this pin's
    # *"a mention is authored by whatever a module has to explain"* has been pushed, and it is
    # why the count is a census of prose and not of calls.
    # **`interpreter_hits` 41 -> 42 with
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, and the module is
    # `ij1/executer.py`, which had **never** named the class before this landing -- a file
    # whose whole subject is running commands, silent about the interpreter for its entire
    # history. What made it speak is `run_with_options`' transcription of `IJ.java:310-331`:
    # two of that method's statements are the interpreter's (`macroInterpreter = null` at
    # `:330`, and `testAbort`'s throw at `:329` which `IJ.abort` guards on
    # `Interpreter.isBatchMode()`), and neither can be written down without naming it.
    #
    # So this is the entry above's shape for the third time and at its clearest: the mention
    # arrives with a statement the module has to **explain rather than execute**. The port
    # does not have an interpreter and never reaches either statement; what it has is a
    # transcription honest enough to say which two lines it is not running and why they
    # cannot fire here.
    #
    # **42 -> 43 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and the arrival
    # is `src/pyfiji/ij1/channels.py` — the **same file** that moved `recorder_hits` one
    # paragraph up, naming both absences on the same landing for the same reason. Its two
    # interpreter statements are `:128` and `:130`'s `IJ.runMacro` arms, reached from the list
    # this row's sibling opens, and `:225`'s `IJ.runMacroFile("ij.jar:InvertAllLuts", null)`,
    # which is a macro **inside the jar**.
    #
    # That last one is a kind of interpreter mention this pin has not had: not a script a user
    # wrote, but one ij1 ships and calls on its own behalf to keep a composite's LUTs the right
    # way round. `needs_lut_inversion` is the condition, built and graded over all sixteen
    # combinations, and the arm it guards is the only statement under it that refuses — so the
    # module names the interpreter while having transcribed everything about the decision to
    # invoke it.
    # **43 -> 44 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, from
    # `ij1/batch_processor.py`'s `PROCESSING_ABSENT`, which names `ij.macro.Interpreter` as
    # the engine `processFolder` and `processVirtualStack` run over each image. That absence
    # is **not new work** — the class has always stopped before the batch — but it had no
    # sentence of its own until the row's refusal moved out of `MENU_GAPS` and the loop's gap
    # needed naming separately. A numerator can rise because a wall moved and the thing
    # behind it finally had to be written down.
    # **44 -> 45 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, from
    # `ij1/histogram_window.py`, and it is a **fifth** kind of mention: the interpreter is
    # named inside a *quoted line of ij1*. `ImageWindow.java:146` is
    # `Interpreter.isBatchMode() || (IJ.getInstance()==null && this instanceof
    # HistogramWindow)` -- a branch naming that one class -- and `open_window`'s docstring
    # quotes it because the port **takes** that branch, reading an unset `show_listener`
    # as `IJ.getInstance()==null`. So this module names the interpreter not because it
    # refuses at one and not because it drives one, but because ij1's own batch test is
    # the statement it transcribes. `Interpreter.addBatchModeImage` beside it is the one
    # half that *is* absent, and it is named as `ij1/macro.py`'s.
    #
    # Which is why this pin and `ROW_EXPOSURE` disagree about the same file: that sweep
    # reads a marker block and finds nothing here, and this one reads the word.
    # **45 -> 53 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and it is the
    # **first entry in this ledger where the name is in the file because the file *is* the
    # class.** Every one of the thirty-two entries above counts a mention: *this is
    # absent*, *ij1 wrote this and commented out its only reader*, *the name is inside a
    # predicate quoted to be taken apart*, *ij1's own batch test is the statement being
    # transcribed*. Eight of this landing's eleven modules name `Interpreter` because they
    # are `ij.macro.Interpreter` and the five classes it is made of.
    #
    # So the word search finally counts what its name suggests, once, after thirty-two
    # landings of counting something else — and the instruction the four blind-spot entries
    # built still stands, because the other forty-five mentions have not changed meaning.
    # **Read both pins as *modules that mention the class*, never as *modules that use
    # it*** — and note that for the first time a few of them do both.
    # **53 -> 54 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, and the module
    # that joins is `ij1/z_axis_profiler.py` -- a file that neither refuses at the class,
    # drives one, quotes a predicate naming one, nor is one. Its docstring names
    # `Interpreter.batchMode` because that is the flag under which **the reference was
    # taken**: `Plot.show:1641` tests it and takes `setTempCurrentImage` instead of
    # `new PlotWindow`, which is what keeps that `jjs` round out of both Fiji locks.
    #
    # That is a **sixth** kind of mention and the first that is about the *instrument*
    # rather than about the port. So the instruction two lines up keeps its shape and gains
    # its sharpest case: a word search counts sentences, and a repo that writes down how it
    # measured a row will accumulate mentions that are about the measuring.
    #
    # **54 -> 55 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, and the module
    # that joins is `ij1/fitter.py`, back on the **first** kind of mention after the
    # instrument-shaped one above: `Fitter.doFit:92-100`'s `*User-defined*` arm refuses by
    # name on `CurveFitter.doCustomFit`, which *"compiles the formula with
    # ij.macro.Interpreter"*. So a landing that made a row **run** raised this pin, because
    # what the row now reaches is a `Choice` item whose arm needs the interpreter — the
    # mention arrives with the window rather than with a refusal, and the sentence it is in
    # is inside a method of a module with no `MENU_GAPS` at all.
    # **55 -> 56 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and the module
    # that joins is `ui/recorder.py` — the window this project built for the class the OTHER
    # half of this pair counts. Its docstring names `ij1/interpreter.Interpreter` because the
    # recorder's *Run* button hands the selected text to it, which is one of the two expired
    # absences that landing found: #320 had filed that button under *a macro interpreter*
    # four tickets after this port grew one.
    #
    # So a landing that raised the `Recorder` half of this pair raised the `Interpreter` half
    # **by the same file**, which is the clearest case yet of what the paragraph above says
    # these counts are: a word search over sentences, where a module that uses a class names
    # it as readily as a module that lacks one. Neither number has ever measured absence.
    #
    # **56 -> 57 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one file --
    # `ij1/lut_window.py` -- and it names the class to transcribe a **guard it takes**:
    # `ImageWindow.java:146` sends a window to the batch table when
    # `Interpreter.isBatchMode()`, so the module cites it three times in a method that
    # implements it. That is the entry above's reading at its sharpest: this half of
    # the pair rose on a module that **has** the thing it names, and the search cannot
    # tell that from a module declaring it absent.
    # **57 -> 58 with Batch 5**, one modified module added an `Interpreter` reference.
    # **58 -> 60 with Batch 6**, two new macro built-in modules (`macro_builtins_str_math`, `macro_builtins_image_io`) mention `Interpreter`.
    # **60 -> 64 by Batch 25 (2026-11-27)**, four additional modules mention `Interpreter`.
    # **64 -> 65 by Batch 33 (2026-12-04, B33)**: one additional module mentions `Interpreter`.
    # **65 -> 64 by Batch 34 (2026-12-05, B34)**: one module retired its `Interpreter` refusal docstring.
    # **64 -> 63 by Batch 35 (2026-12-05, B35)** -> **65 by v0.5.0**.
    # **65 -> 66 by Batch 2026-12-11 (fijera-bench W1)**: `bench_core.py` drives and hooks `Interpreter`.
    # **66 -> 67 by Batch batch/overnight-polish (Wave 113)**: `__main__.py` hooks `Interpreter` for `--batch` `MacroError` diagnostics.
    # **67 -> 69 by Batch batch/tiers-1-3 (2026-12-27)**: +2 `Interpreter` mentions (`api.py` / `ext/scripting.py`).
    # **69 -> 68 by commit 85528bba (2026-12-31)**: cleanroom replacement of `ij1/java_stream_tokenizer.py` retired its `Interpreter` docstring mention.
    assert interpreter_hits == 68
    # **The skip list is per-word as of [#597](https://github.com/aseeber/PyFiji/issues/597)**,
    # and the reason is a case this pair had never produced: `ij1/ij.py` and
    # `ui/main_window.py` **started** naming the recorder on that landing — `IJ.recording()`
    # got a body and the window got a seam — while having named the interpreter all along.
    # One shared list cannot express that. Excluding them from both halves would take a
    # module out of the interpreter's counterfactual that genuinely belonged in it, which
    # moves the quantity rather than protecting it; `LATER_INTERPRETER_MODULES` is therefore
    # the subset of `LATER_MODULES` that is new to *this* word, and it is one file.
    #
    # That the two lists differ is the finding, not the plumbing: a module joins one half of
    # this pair without joining the other, so the counterfactual the docstring defends —
    # *the tree the moment before #320's row was answered* — is two different sets of files
    # depending on which word is being counted.
    before, _ = _modules_naming(RECORDER_WORD, skip=TICKET_MODULES + LATER_MODULES)
    before_interp, _ = _modules_naming(
        INTERPRETER_WORD, skip=TICKET_MODULES + LATER_INTERPRETER_MODULES)
    # `before` is the same population minus this ticket's own modules and the ones that
    # landed after it, so it moves with the numerator above and for the same module:
    # 34 -> 35 with [#413](https://github.com/aseeber/PyFiji/issues/413). The interpreter
    # count does not, because `ij1/convolver.py` names no interpreter — which is the gap
    # this assertion is a second reading of, and the gap widening by one is the finding.
    #
    # 23 -> 24 with [#446](https://github.com/aseeber/PyFiji/issues/446), and this is the
    # side of the pair the entry above predicts: `ij1/stack_processor.py` is neither one of
    # this ticket's own modules nor one that landed after it, so a naming it gains shows up
    # in `before_interp` as well as in `interpreter_hits`. `before` holds at 35 because
    # nothing gained a recorder. The two readings agree, which is what makes them two.
    #
    # 35 -> 37 with [#330](https://github.com/aseeber/PyFiji/issues/330), moving with the
    # numerator above by the same two modules and for the same reason. `before_interp` holds
    # at 24, so the gap this pair is a second reading of widens by two — the largest single
    # widening it has had, and it comes from a class with **no** `GenericDialog`. That is the
    # positive half of #427's reading: a dialog records for the class, a window does not, so
    # the recorder's reach grows fastest through the rows that draw their own widgets.
    #
    # 24 -> 25 with [#428](https://github.com/aseeber/PyFiji/issues/428), and `before` holds at
    # 37 — the **mirror image** of #413's entry three paragraphs up, where `before` moved and
    # this did not. `ij1/curve_fitter.py` is not one of that ticket's own modules and predates
    # every one of them, so its new naming lands here as well as in `interpreter_hits`, and the
    # gap the pair reads narrows by one for the first time since #446. It narrows on a sentence
    # that says the class has no interpreter, which is why the paragraph beside
    # `interpreter_hits` is worth reading before this number is used for anything.
    #
    # 37 -> 38 with [#414](https://github.com/aseeber/PyFiji/issues/414), and `before_interp`
    # holds at 25 — #413's shape again, one landing after its mirror image. `ij1/fft_filter.py`
    # is not one of this ticket's own modules by this pin's reckoning: it landed with #352 and
    # only grew, so its new naming reaches both readings. The gap widens back to the 13 it
    # reached at #330, on a sentence that says the class names no recorder — which is the
    # second consecutive landing to move one of these two numbers with a *named absence*, and
    # is why the instruction beside `recorder_hits` is now written twice.
    # 25 -> 26 with [#376](https://github.com/aseeber/PyFiji/issues/376), and `before` holds at
    # 38 — the mirror of the entry above, and the first time `before_interp` has moved while
    # `before` did not. `ij1/projector.py` is not one of this ticket's own modules by this pin's
    # reckoning either, so its naming of `Interpreter` reaches both readings and the gap
    # narrows to 12. It narrowed on a sentence that says ij1 wrote a class name into a field it
    # then reads nowhere, which is the third of the three ways these two numbers move without a
    # caller: an absence, an absence named twice, and now a **dead** name.
    # 26 -> 27 with [#408](https://github.com/aseeber/PyFiji/issues/408), and `before` holds
    # at 38 — #376's mirror a second time, but **not** for its reason. Every entry above moves
    # one of these two from a module that is not the landing's own; this one moves it from a
    # module that *is*, and it still counts here because `TICKET_MODULES` and `LATER_MODULES`
    # are lists of names written down rather than a derivation. So the gap narrows to 11 on a
    # file that did not exist when the skip list was last edited, which is what this pair
    # cannot see and is worth saying once: `before` is *the population minus a literal*, and a
    # literal only excludes what somebody remembered to put in it.
    # 27 -> 28 with [#357](https://github.com/aseeber/PyFiji/issues/357), and `before` holds
    # at 38 — #408's entry above a third time and for **its** reason rather than #376's:
    # `ij1/composite_converter.py` is this landing's own module by any ordinary reading, and
    # it still counts here because `TICKET_MODULES` and `LATER_MODULES` are literals. The gap
    # narrows to 10. What the two entries add together is the sharper form of that caveat:
    # #408's file did not exist when the skip list was last edited, and this one **did** —
    # it has been in the tree since #90 and only grew a class. So a literal excludes what
    # somebody remembered to put in it *and* cannot express a module that changed hands.
    # 28 -> 29 with [#389](https://github.com/aseeber/PyFiji/issues/389), and `before` holds
    # at 38 — #408's and #357's case a **fourth** time, from a module that is this landing's
    # own and is brand new: `ij1/stack_plotter.py` did not exist an hour before this pin
    # moved, and `TICKETS_MODULES`/`LATER_MODULES` are still literals, so it counts here. The
    # gap narrows to 9.
    #
    # Four consecutive landings have now moved `before_interp` from their own module, which
    # means the caveat has stopped being a caveat: this pair's `before` is not *the tree
    # before this ticket* and has not been for four tickets running. It is the tree minus a
    # list somebody last edited at #330. Said plainly here rather than as a fifth
    # restatement, because a qualification repeated four times is a description.
    # 38 -> 39 with [#482](https://github.com/aseeber/PyFiji/issues/482), `before_interp`
    # holding at 29 — the same case a **fifth** time, from two modules that did not exist an
    # hour before this pin moved. The gap narrows to 10.
    #
    # Five consecutive landings, and the description above is now simply what this pin is:
    # `before` is the tree minus a list last edited at #330, and every ticket that lands a
    # module naming `Recorder` raises it. Whoever next needs *the tree before this ticket*
    # should derive it rather than read it here.
    # 39 -> 40 with [#483](https://github.com/aseeber/PyFiji/issues/483), `before_interp`
    # holding at 29 — a **sixth** consecutive landing, from one of the three modules that did
    # not exist an hour before this pin moved. The gap narrows to 11, and the sentence above
    # is the reading: derive it rather than read it here.
    # 40 -> 41 with [#369](https://github.com/aseeber/PyFiji/issues/369), and `before_interp`
    # moves too, 29 -> 30 — a **seventh** consecutive landing on `before`, and the **first**
    # ever to raise both halves of this pair, which is the paragraph above arriving as a
    # demonstration rather than as a seventh restatement. The gap holds at 11.
    # 41 -> 42 with [#407](https://github.com/aseeber/PyFiji/issues/407), `before_interp`
    # holding at 30 — an **eighth** consecutive landing on `before`, from a module that did
    # not exist an hour before this pin moved. The gap widens back to 12.
    #
    # And the eighth is the one that shows what the skip list cannot express at all:
    # `ij1/surface_plotter.py` names `Recorder` in a sentence about a **document**
    # (`recorded-defaults.md:117`) rather than about a statement, on a class whose own 468
    # lines contain the string zero times. `before` cannot tell that from a module that
    # calls `Recorder.record`, which is the same blind spot the pair above has, arriving
    # here for the first time.
    # 42 -> 43 with [#371](https://github.com/aseeber/PyFiji/issues/371), `before_interp`
    # holding at 30 — a **ninth** consecutive landing on `before`, and the first where the
    # module that moves it is the one whose class the ticket is about *and* the source really
    # does call the thing. `LUT_Editor.java:40` and `:61` are `Recorder.suspendRecording()`
    # and `resumeRecording()`, two statements, and `ij1/lut_editor.py` names the class to say
    # they have **no observable here** — the whole `Recorder` is a refusal shell, so there is
    # nothing to suspend. The gap widens to 13.
    #
    # Read against the eighth one entry up, that closes the pair from the other side. That
    # one named `Recorder` for a document on a class whose source contains the string zero
    # times; this one names it for two real calls that do nothing. `before` counts both the
    # same, which is what the paragraph above says it cannot help — and the two together are
    # the range: a module can name the class because ij1 never does, or because ij1 does and
    # PyFiji cannot.
    #
    # 30 -> 31 with [#493](https://github.com/aseeber/PyFiji/issues/493), `before` holding at
    # 43 — and it is the **mirror of every entry above it**, which have all moved `before` and
    # left `before_interp` alone. `ui/text_window.save_contents` quotes
    # `TextWindow.java:350`'s `IJ.macroRunning() || Interpreter.isBatchMode()` to say which of
    # five conjuncts this port falsifies, and names no `Recorder` at all. So the gap narrows to
    # 12 for the first time in this block, and the reason is the reading the paragraph above
    # gives from the other side: the two counts are of *mentions*, and a mention is authored by
    # whatever a module has to explain.
    # **31 -> 33 with [#495](https://github.com/aseeber/PyFiji/issues/495)** while `before`
    # stays at 43, which is the same mirror the paragraph above describes, arriving twice in a
    # row from the other direction: `ij1/editor.py` and `ui/editor.py` both name
    # `ij.macro.Interpreter` and neither names `Recorder`. So the gap narrows to **10**, and it
    # has now narrowed on two consecutive landings for one reason — the tree has started
    # building the windows that scripts live in, and a window that hosts an interpreter has
    # something to say about the interpreter and nothing to say about recording.
    # 43 -> 44 with [#499](https://github.com/aseeber/PyFiji/issues/499), moving with the
    # numerator above by the same one module -- `ui/plug_in_dialog.py` is neither one of this
    # ticket's own modules nor one that landed after it. `before_interp` holds at 33, so the
    # gap widens by one, which is the `PlugInFrame` half of #330's reading arriving on the
    # `PlugInDialog` side: a window names the recorder because closing it is recordable, and
    # names no interpreter because nothing about a window asks whether a macro is running.
    # **44 -> 46 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, two modules, and
    # `before_interp` holds at 33 again -- so the gap widens by two on a ticket
    # whose subject was neither a window nor the recorder. `ij1/stack_writer.py` and
    # `ij1/avi_reader.py` each gained a transcribed `showDialog`, and a transcribed
    # `showDialog` names `gd.setSmartRecording(true)` because that is the statement
    # it reaches and cannot execute. Nothing about a dialog asks whether a macro is
    # running, which is the sentence above holding for a second kind of subject.
    # **43 -> 44 and 33 -> 35 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, and
    # for the first time in this block **both** move on one landing. Every entry above moves
    # one or the other and reads the asymmetry; here `ij1/commands.py` gains a `Recorder` and
    # `ij1/image_window.py` and `ij1/stack_editor.py` each gain an `Interpreter`, so the gap
    # narrows again — 10 to **9** — while neither count is about a module arriving.
    #
    # What that adds to the mirror above is the missing case: the two counts move together
    # when a landing transcribes a *method* whose body reads both classes, which is what
    # `Commands.closeImage` (a `Recorder` bracket) and `ImageWindow.close` (an
    # `Interpreter.isBatchMode()` disjunct) are — one call apart on one row. A mention is
    # authored by whatever a module has to explain, and a row's own statements are the last
    # thing on this list to start authoring them.
    #
    # **35 -> 36 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, `before` holding
    # at 47 — the same one module as the numerator above, `ij1/file_saver.py`, which is in
    # neither literal and so reaches both readings. The gap widens to 11. See the paragraph
    # beside `interpreter_hits` for why this mention is unlike every earlier one: the module
    # names the class to explain an arm ij1 **skips**, so the two readings agree on a mention
    # that corresponds to no statement in either tree.
    # **47 -> 50 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, `before_interp`
    # holding at 36, so the gap widens to **14** — the widest it has been, and on a ticket
    # whose subject is a byte reader. The three are `ij1/file_opener.py` and
    # `ij1/import_dialog.py` arriving and `ij1/raw.py` starting to name the class; none of
    # them has anything to say about an interpreter, because nothing about reading a file
    # asks whether a macro is running. That is the `showDialog` entry two paragraphs up
    # holding for a *third* kind of subject, and the third is the plainest: `ij.io` is the
    # one package in this tally where the recorder appears for a reason that is neither a
    # window closing nor a dialog recording, but a method pair existing **only** to differ
    # about recording (`Raw.open` against `ImportDialog.openImage`).
    # **`before_interp` 36 -> 37 with
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, `before` holding at 50, so the
    # gap **narrows** to 13 for the first time in this ledger. Every earlier entry widened it
    # or held it, and the asymmetry had a reason: the recorder is named by any module that
    # records, and the interpreter only by a module that has to explain an arm a macro
    # decides. `ij1/executer.py` is the first module to need the second without needing the
    # first -- it names the interpreter twice over `IJ.java:329-330` and has nothing to
    # record -- so the narrowing is this tally's own rule meeting the one kind of module it
    # had not seen rather than a drift in it.
    # **`before` 50 -> 52 with [#528](https://github.com/aseeber/PyFiji/issues/528)**,
    # `before_interp` holding at 37, so the gap widens back to **15** — wider than #510's 14.
    # The two are `ij1/text_panel.py` and `ui/editor.py`, which name `Recorder` to say what
    # `saveAs` would record on each of its arms, and neither has anything to say about an
    # interpreter for the reason the #510 entry gives about `ij.io`: **writing a file does not
    # ask whether a macro is running.** That reading now covers the writing side as well as
    # the reading side, which is the fourth kind of subject it has held for and the first
    # where the module in question is a *model* rather than an I/O class.
    # **`before` 52 -> 53 with [#526](https://github.com/aseeber/PyFiji/issues/526)**,
    # `before_interp` holding at 37 again, so the gap widens to **16**. The arrival is
    # `ij1/overlay_commands.py`, which names `Recorder` to decline
    # `OverlayCommands.flatten:343-344`'s `recordCall("imp = imp.flatten();")` — and it is
    # the first module in this tally to name the recorder from a statement a **built row
    # reaches**, rather than from one behind a refusal. The #510 reading holds in its widest
    # form yet: a row that finishes its work still has nothing to ask an interpreter.
    # **`before` 53 -> 54 with [#536](https://github.com/aseeber/PyFiji/issues/536)**,
    # `before_interp` holding at 37 for the **fourth** consecutive ticket, so the gap widens
    # to **17**. The arrival is `ij1/non_blocking_generic_dialog.py`, and it holds the #510
    # reading from a direction none of the three entries above reached: this module's one
    # macro statement is `showDialog:24`'s `isMacro()`, which it transcribes and which is the
    # **dialog's own options**, not the thread's — so a module that reads a macro flag twice
    # in nine statements still owes the interpreter nothing, because what it asks is *were
    # options set when this object was built*. The interpreter is named by a module that has
    # to explain an arm a **running** macro decides, and neither of this class's two flags is
    # that.
    # **`before` 54 -> 55 with [#537](https://github.com/aseeber/PyFiji/issues/537)**,
    # `before_interp` holding at 37 for the **fifth** consecutive ticket, so the gap widens to
    # **18**. The arrival is `ij1/roi_manager.py`, and it is the first module in this tally
    # whose recorder sentences are about a **flag** — `allowRecording` (`:215`, `:292`) and
    # `recordShowAll` (`:307-313`, `:326-331`) — rather than about a `record` call. The #510
    # reading holds again and in the shape that tests it hardest: this class *does* ask about
    # macros, at `:2225` and `:2323`, where `runCommand` sets and clears its own `macro` field
    # so that `delete` skips its confirmation dialog. That is a flag the class sets on itself,
    # not a question about a running interpreter, so a module with two macro-shaped fields and
    # four recorder sentences still owes `ij.macro.Interpreter` nothing.
    #
    # **`before` 55 -> 56 and `before_interp` 37 -> 38 with
    # [#535](https://github.com/aseeber/PyFiji/issues/535)**, so the gap holds at 18 and
    # `before_interp`'s five-ticket run ends. **Both terms move on one file**, `ij1/channels.py`,
    # which is the first module in either tally to arrive in both on the same landing — and the
    # #510 reading survives it, because the two sentences are about different things rather
    # than one thing counted twice: the recorder one declines twenty-one `Recorder` lines that
    # would fire *after* a mode change, and the interpreter one declines a macro **ij1 ships in
    # its own jar** (`:225`) plus two `IJ.runMacro` list entries. A module can owe both without
    # the two being the same debt, which is the thing this pair of counts exists to show and
    # had never had a single-file instance of.
    # **`before` 56 -> 57 and `before_interp` holds at 38 with
    # [#554](https://github.com/aseeber/PyFiji/issues/554)**, so the gap widens to 19 and
    # the recorder term moves alone for the first time since #510. The file is
    # `ui/contrast_adjuster.py`, and it is the **second `ui/` module ever** in the recorder
    # tally after `ui/plug_in_frame.py`: `ContrastAdjuster.java` has eight `Recorder` call
    # sites, more than any other class this port has transcribed, and they are not one
    # absence — `apply:724-734` records `"Apply LUT"` with an option word, `autoAdjust:858`
    # records `"Enhance Contrast"`, `doUpdate:1134` records `resetMinAndMax`, and
    # `recordSetMinAndMax` has a `scriptMode` fork of its own. A sentence saying *inherited
    # from `ui/plug_in_frame.py`* would have been describing the wrong statement, which is
    # why the module names the bracket itself.
    #
    # `before_interp` does not move, and that is the #510 reading holding once more from
    # the side it is usually tested on: this class never asks the interpreter anything. Its
    # one `IJ.isMacro()` (`apply:643`) is read in `ij1/contrast_adjuster.py`'s prose as a
    # guard that is always true here, and the module names `IJ.isMacro` without naming what
    # it is made of — which is the distinction `ij1/file_saver.py`'s #507 entry above drew
    # in the opposite direction.
    # **(57, 38) -> (59, 38) with [#555](https://github.com/aseeber/PyFiji/issues/555)**,
    # and `before_interp` holds for the same reason a third consecutive landing: a window
    # class names `Recorder` once per action and asks the interpreter nothing.
    # `ThresholdAdjuster.java` has six `Recorder` brackets and this port names two of them --
    # `autoSetLevels`' and `runThresholdCommand`'s -- because those are the two whose
    # *absence* a reader of the running row would otherwise go looking for.
    # **(59, 38) -> (60, 39) with [#561](https://github.com/aseeber/PyFiji/issues/561)**, and
    # this is the first landing in five to move **both** halves — which is the entry above's
    # reading breaking, in the direction it could not predict. Three window landings in a row
    # named `Recorder` and asked the interpreter nothing; this one is not a window class at
    # all. `ij1/directory_chooser.py` names `Recorder.recordPath` (one call site, and the one
    # that closes the class's own macro loop) and `ij1/batch_processor.py` names
    # `ij.macro.Interpreter` in `PROCESSING_ABSENT`, which the row's refusal used to stand in
    # front of. So the pair moves together when a landing frees a row whose *tail* then needs
    # a sentence, where a window landing moves one half by construction.
    # **(60, 39) -> (61, 39) with [#564](https://github.com/aseeber/PyFiji/issues/564), and
    # the entry above breaks again on the one landing it should have predicted.** #561 read
    # its own both-halves move as *"the pair moves together when a landing frees a row whose
    # tail then needs a sentence, where a window landing moves one half by construction"*.
    # This landing frees a row, is not a window, and moves **one** half — so that rule is
    # false as written, and the missing term is what the freed row's tail is made of.
    #
    # `ij1/particle_analyzer.py` contains `Interpreter` **zero** times in 1,498 lines. What is
    # left of this row after the scan runs is ten arms a checkbox each, and a checkbox is read
    # by `getNextBoolean` off an options string `ij.Macro` already parsed — the interpreter is
    # never asked anything, because the class's macro arm is a *reader* of options and not a
    # caller into a macro. #561's batch row was the opposite: its refusal stood in front of a
    # walk that runs a macro per file, so its tail named the interpreter the moment the front
    # was paid.
    #
    # So the predictor is not *window vs. row*; it is whether the statements past the paid
    # refusal **execute a macro** or merely **spell one**. Three window landings and now one
    # scan landing all move the recorder half alone, and they have nothing in common but that.
    # **(61, 39) -> (61, 40) with [#569](https://github.com/aseeber/PyFiji/issues/569)**,
    # and it is the **first time the interpreter half has moved without the recorder half**
    # — the mirror of the entry above, four landings later. The predictor that entry
    # settled on (*does the tail execute a macro or merely spell one?*) does not explain
    # it, because this row's tail does neither: `ij1/histogram_window.py` names
    # `ij.macro.Interpreter` inside a **quoted line of ij1** (`ImageWindow.java:146`),
    # which the port takes rather than refuses.
    #
    # So the honest statement of what this pair counts is one step weaker than the entry
    # above makes it: it is *modules that spell a word*, and a module can spell
    # `Interpreter` because the branch it transcribes mentions one. Four landings have now
    # moved the recorder half alone and one has moved the interpreter half alone, and the
    # asymmetry is the whole of what the inequality below is asserting.
    # **(61, 40) -> (63, 48) with [#578](https://github.com/aseeber/PyFiji/issues/578)**,
    # and it is the first landing to move **both** halves at once — four landings had moved
    # the recorder alone and one the interpreter alone. Both move for the same eleven
    # modules, so the asymmetry the inequality below asserts survives on a landing that
    # tested it hardest: the gap widens from 21 to 15 in favour of the recorder... no, it
    # **narrows**, by six, which is the only direction this pin has never gone before.
    #
    # That is the reading worth keeping. Every other landing adds files that mention the
    # recorder because ij1's classes record, and the interpreter half crawls. A landing
    # that builds `ij.macro` itself moves the interpreter half eight at a stroke, and the
    # inequality survives only because 63 is still more than 48. The next one of these
    # would end it.
    # **(63, 48) -> (64, 48) with [#580](https://github.com/aseeber/PyFiji/issues/580)**,
    # the recorder half alone a **fifth** time, and the entry above's warning does not come
    # due: the gap widens back from 15 to 16. What moved it is `ij1/projector.py` naming the
    # recorder in a *correction* -- to say which caller of an absent method is not a
    # recorded script -- which is the seventh cause this file records and the first where
    # the word arrives because a claim about **callers** had to exclude one.
    # **(64, 48) -> (64, 49) with [#587](https://github.com/aseeber/PyFiji/issues/587)**,
    # the interpreter half alone a **second** time, and the gap narrows from 16 to 15. The
    # module is `ij1/z_axis_profiler.py` and the cause is new: it spells
    # `Interpreter.batchMode` to record the flag **the reference was taken under**, because
    # `Plot.show:1641` tests it and takes `setTempCurrentImage` instead of `new PlotWindow`.
    #
    # So the honest statement two entries up gets weaker again by one step: it is *modules
    # that spell a word*, and a module can spell `Interpreter` because of how its row was
    # **measured**. Neither half of this pin has ever counted a use; this is the first
    # mention that is not even about the port.
    # **(64, 49) -> (64, 50) with [#588](https://github.com/aseeber/PyFiji/issues/588)**,
    # the interpreter half alone a **third** time and twice in a row, and the gap narrows
    # from 15 to 14. The module is `ij1/fitter.py` and the cause is the *first* one again —
    # an absence named by name, `CurveFitter.doCustomFit` compiling a formula with
    # `ij.macro.Interpreter` — reached from the `*User-defined*` item of a `Choice` in a
    # window this landing built.
    #
    # Three consecutive readings and three different relationships between the word and the
    # work: #580's recorder arrived in a correction about callers, #587's interpreter in a
    # note about how a reference was measured, and this one in a plain refusal inside a
    # module whose row **runs**. The entry above's warning still has not come due, and the
    # reason it has not is that nothing since #578 has built any part of `ij.macro`.
    # **(64, 50) -> (65, 50) with [#599](https://github.com/aseeber/PyFiji/issues/599)**,
    # the *recorder* half alone for the first time since #580, and the gap widens from 14
    # back to 15. The module is `src/pyfiji/ui/screen_grabber.py` and the cause is a fourth
    # one: it spells neither word about itself at all. The hit is the **denominator moving**
    # -- a new module arrived, `ui/main_window.py` gained an install line beside the
    # clipboard's, and this half counts modules rather than mentions.
    #
    # Four consecutive readings and four different relationships between the word and the
    # work, which is as strong a statement as this pin can make about what it is not: it
    # has never counted a use, it has counted a correction, a measurement note, a plain
    # refusal and now a module arriving. The entry above's warning still has not come due,
    # and the reason is unchanged -- nothing since #578 has built any part of `ij.macro`.
    # **(65, 50) -> (66, 50) with [#613](https://github.com/aseeber/PyFiji/issues/613)**,
    # the *recorder* half alone again and the gap widens to 16. The module is
    # `ij1/window_manager.py` and the cause is a **fifth**: a transcribed call that cannot
    # run. `WindowManager.setCurrentWindow:53-54` is `if (IJ.recording() && !IJ.isMacro())
    # Recorder.record("selectImage", …)`, written out with both conjuncts because
    # `recorder.record` exists and a skipped call to a built function is an omission no
    # test could tell from a decision -- and `IJ.recording()` is false in every session this
    # suite runs, because nothing opens a recorder window.
    #
    # Five consecutive readings and five different relationships between the word and the
    # work: a correction about callers, a measurement note, a plain refusal, a module
    # arriving, and now a live call site nothing reaches. The last is the one closest to
    # what a reader would assume this pin counts and is still not it.
    # **(66, 50) -> (67, 50) with [#615](https://github.com/aseeber/PyFiji/issues/615)**,
    # the recorder half alone a sixth time and the gap widens to 17. The module is
    # `ij1/toolbar.py` and the cause is the **fifth** again rather than a sixth -- a live
    # call site nothing reaches -- but one level further out: `Recorder.record("setTool",
    # name)` is inside `setTool2`, which this port refuses by name, so the mention is in a
    # refusal sentence rather than in transcribed code. Six readings, five relationships,
    # and the newest one is a call named by a refusal that names it precisely because the
    # port cannot make it.
    #
    # **(67, 50) -> (67, 51) with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # the **interpreter half alone for the first time in this ledger**, and the gap
    # narrows to 16. The module is `ij1/lut_window.py` and the cause is a sixth: a guard
    # this port **takes**. `ImageWindow.java:146` sends a window to the batch table when
    # `Interpreter.isBatchMode()`, and `open_window` transcribes that disjunct and runs
    # it, so the class is named three times by a module that implements what it names.
    #
    # Seven readings, six relationships, and the first in which the word tracks a
    # *capability* rather than an absence, a caller, a note or an unreachable call. The
    # pin has now been raised by every relationship a word can have to the work it names
    # except the one a reader assumes it counts.
    # **(67, 51) -> (67, 52) with Batch 5 (`B5-6`)**, `ij1/image_info.py` added an `Interpreter` reference.
    # **(67, 52) -> (67, 54) with Batch 6**, two new macro built-in modules (`macro_builtins_str_math`, `macro_builtins_image_io`) mention `Interpreter`.
    # **(67, 54) -> (68, 58) by Batch 25 (2026-11-27)**, one `Recorder` module and four `Interpreter` modules joined.
    # **(68, 58) -> (67, 58) by Batch 32 (2026-12-03, B32-2)**: `projector.py` retired its `Recorder` refusal docstrings.
    # **(67, 58) -> (63, 59) by Batch 33 (2026-12-04, B33)**: retired `Recorder` and `Interpreter` refusal docstrings.
    # **(63, 59) -> (62, 58) by Batch 34 (2026-12-05, B34)**: retired `Histogram`/`Plot` `Recorder` and `Interpreter` refusal docstrings.
    # **(62, 58) -> (62, 57) by Batch 35 (2026-12-05, B35)** -> **(62, 59) by v0.5.0**.
    # **(62, 59) -> (62, 60) by Batch 2026-12-11 (fijera-bench W1)**: `bench_core.py` drives and hooks `Interpreter`.
    # **(62, 60) -> (62, 61) by Batch batch/overnight-polish (Wave 113)**: `__main__.py` hooks `Interpreter`.
    # **(62, 61) -> (63, 63) by Batch batch/tiers-1-3 (2026-12-27)**: +1 `Recorder` mention (`ext/reproducibility.py`) and +2 `Interpreter` mentions.
    # **(63, 63) -> (64, 63) by Batch batch/p0-core-p1-ram-transpiler (2026-12-28)**: +1 `Recorder` mention (`ext/scripting.py`).
    # **(64, 63) -> (65, 63) by Batch batch/wave1-improvements (2026-12-28)**: +1 `Recorder` mention (`ProvenanceRecorder` in `src/pyfiji/api.py`).
    # **(65, 63) -> (65, 62) by commit 85528bba (2026-12-31)**: cleanroom replacement of `ij1/java_stream_tokenizer.py` retired its `Interpreter` docstring mention.
    assert (before, before_interp) == (65, 62)
    assert recorder_hits > interpreter_hits


def test_the_recorder_is_named_as_an_absence_by_the_module_that_owns_the_options_string():
    """`ij1/macro.py`'s docstring is where the pair is declared, and it is still both of them.

    The sentence it makes is the premise of §2, so a rewrite that dropped either name would
    leave the document's *"names two absences side by side"* true of nothing.
    """
    doc = " ".join((SRC / "ij1" / "macro.py").read_text(encoding="utf-8").split())
    assert "the interpreter that would write this string and the" in doc
    assert "`" + RECORDER_WORD + "` that would record one. Neither is stubbed." in doc


# ===========================================================================
# 3. The open-dialog family's two constructors
# ===========================================================================

def _open_dialog_sites():
    """Every `new OpenDialog(` site `macro-fork.tsv` records, with the arity it was called at.

    The arity is counted over the call's own argument list with string literals skipped,
    because two of the fifteen titles hold a comma — `Install Plugin, Macro or Script...` is
    one, and a naive split reads it as three arguments and files a two-argument site under the
    three-argument constructor. That is the same class of mistake `range_citations`' first
    gate exists for: a name outside the citation's own segment is somebody else's claim.
    """
    index = {}
    for path in (IJ1).rglob("*.java"):
        index.setdefault(path.name, path)
    sites = {}
    for row in FORKS.values():
        for site in row["sites"].split("|"):
            if "@" not in site:
                continue
            kind_family, where = site.split("@", 1)
            if kind_family.split(":")[-1] != "open-dialog":
                continue
            class_method, line = where.rsplit(":", 1)
            sites[(class_method.split(".")[0], int(line))] = None
    out = {}
    for (stem, line) in sorted(sites):
        source = index[stem + ".java"].read_text(
            encoding="utf-8", errors="replace").splitlines()
        blob = source[line - 1].split("new OpenDialog", 1)[1].split("(", 1)[1]
        out[(stem, line)] = _top_level_commas(blob) + 1
    return out


def _top_level_commas(blob):
    depth = commas = 0
    in_string = escaped = False
    for ch in blob:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            commas += 1
    return commas


@needs_tree
def test_the_open_dialog_family_rules_on_a_constructor_two_of_its_fifteen_sites_use():
    """`macro_fork`'s `open-dialog` ruling is true of the three-argument constructor and of
    2 of the 15 sites it is applied to.

    The family says *"has no `path=` fallback, so the dialog showed and the dismisser
    cancelled it"*. That is `OpenDialog.java:66-81`. The two-argument constructor
    (`:36-62`) reads `path=` at `:41`, and `path=` is the only key the sweep's one options
    string carries — so on 13 of these sites the reference arm opened the harness's own file
    instead of cancelling a dialog.

    **Not corrected here**: `reference_arm` is a per-family constant, so splitting the family
    re-derives every row carrying it, `Image ▸ Lookup Tables`' fourteen included. What this
    test does is hold the split still, so the count in
    `docs/wayfinder/macros-rows.md` §3 cannot rot while the ticket waits.
    """
    sites = _open_dialog_sites()
    assert len(sites) == 15
    three = sorted(k for k, n in sites.items() if n == 3)
    assert three == [("Compiler", 219), ("MacroInstaller", 387)]
    assert sum(1 for n in sites.values() if n == 2) == 13
    assert set(sites.values()) == {2, 3}
    assert sites[("Macro_Runner", 34)] == 2


def test_the_two_committed_cells_of_this_submenu_are_a_matched_pair():
    """One threw and one did not, and the difference is which constructor the row reached.

    Had both dialogs been cancelled, both cells would read `THREW`: `OpenDialog.open:185`
    calls `Macro.abort()`, which on a thread not named `…Macro$` only sets the static flag,
    and `IJ.run` ends with `testAbort()`. So the pair is the evidence behind §3 and this is
    the assertion that keeps it.
    """
    install, run = EFFECTS[INSTALL], EFFECTS[RUN]
    assert install["klass"] == CLASSES[INSTALL]
    assert run["klass"] == CLASSES[RUN]
    assert install["outcome"] == install["outcome_a"] == install["outcome_b"] == "THREW"
    assert install["after_a"] == install["after_b"] == (
        "threw=java.lang.RuntimeException: Macro canceled")
    assert run["outcome"] == run["outcome_a"] == run["outcome_b"] == "OK"
    assert run["after_a"] == run["after_b"] == "-"
    # The reference arm the fork table records for both, and it is right about one of them.
    assert FORKS[INSTALL]["reference_arm"] == "open-dialog=cancelled"
    assert FORKS[RUN]["reference_arm"] == "open-dialog=cancelled"


def test_the_record_cell_moves_one_key_and_it_is_the_window_the_class_opens():
    """`command-effects.tsv`'s row for `Record...`, graded by shape.

    `wins` is the only key it moves and the name in it is the class's window title, which is
    **not** the row's label. `command_survey.snapshot` produces no `wins` key, so this grades
    the committed cell rather than reproducing it.
    """
    cell = EFFECTS[RECORD]
    assert cell["klass"] == CLASSES[RECORD]
    assert cell["outcome"] == "OK"
    assert cell["after_a"] == cell["after_b"] == "wins=Results|" + recorder.WINDOW_TITLE
    assert recorder.WINDOW_TITLE != RECORD
    assert RECORD.rstrip(".") + "er" == recorder.WINDOW_TITLE
    # `wins` is a key a *cell* can carry and not a key PyFiji can produce: it is one of the
    # reference's 42 and it is not one of `PRODUCED`, so `observable` would raise `Unmeasured`
    # rather than drop it. That is what makes this a grading of the committed cell's shape
    # rather than a reproduction of it.
    assert "wins" in cs.OBSERVABLE_KEYS
    assert "wins" not in cs.PRODUCED


# ===========================================================================
# 4. `Install...` — the row that runs
# ===========================================================================

def _macros_menu(count=macro_installer.MACROS_MENU_COMMANDS):
    """A `Plugins ▸ Macros` with the props rows in it and nothing else.

    `reset_menu` trims back to `MACROS_MENU_COMMANDS`, so a menu with fewer items than that
    would make a second install look like a first. Seven items, the size of `IJ_Props.txt`'s
    `macros` family.
    """
    menu = menus.Menu("Macros")
    for i in range(count):
        menu.add(menus.MenuItem(f"props{i + 1:02d}"))
    return menu


def test_installing_a_macro_file_adds_its_rows_and_a_second_install_replaces_them(
        tmp_path, monkeypatch):
    """`run` end to end, through the dialog, the read and `install`.

    The second half is `reset_menu`'s whole point: installing a second set **replaces** the
    first's rows rather than appending, and the floor is the props family.
    """
    menu = _macros_menu()
    monkeypatch.setattr(menus, "macros_menu", lambda: menu)
    first = tmp_path / "first.ijm"
    first.write_text('macro "Alpha" {}\nmacro "Beta" {}\n', encoding="latin-1")
    second = tmp_path / "second.txt"
    second.write_text('macro "Gamma" {}\n', encoding="latin-1")

    monkeypatch.setattr(open_dialog, "show_listener",
                        lambda title, path, name: (str(tmp_path) + os.sep, "first.ijm"))
    macro_installer.MacroInstaller().run("")
    labels = [item.label for item in menu.items[macro_installer.MACROS_MENU_COMMANDS:]]
    assert labels == ["Alpha", "Beta"]

    monkeypatch.setattr(open_dialog, "show_listener",
                        lambda title, path, name: (str(tmp_path) + os.sep, "second.txt"))
    macro_installer.MacroInstaller().run("")
    labels = [item.label for item in menu.items[macro_installer.MACROS_MENU_COMMANDS:]]
    assert labels == ["Gamma"]
    # The divergence this module's marker names: ij1 keeps `macroNames` on the installer
    # object and builds a fresh one per click, so its second install answers from `Gamma`
    # alone. PyFiji's single list accumulates.
    assert menus.macro_names() == ["Alpha", "Beta", "Gamma"]


def test_a_cancelled_dialog_installs_nothing_and_moves_neither_static(tmp_path, monkeypatch):
    """`showDialog`'s `name==null` arm, and the two statics it does not reach.

    `defaultDir` is written at `:396` and `fileName` at `:395`, both **below** the cancel
    return — so a cancelled install leaves the dialog opening where it opened last.
    """
    menu = _macros_menu()
    monkeypatch.setattr(menus, "macros_menu", lambda: menu)
    monkeypatch.setattr(open_dialog, "show_listener", lambda title, path, name: None)
    assert macro_installer.show_dialog() is None
    assert macro_installer.file_name() is None
    macro_installer.MacroInstaller().run("")
    assert len(menu.items) == macro_installer.MACROS_MENU_COMMANDS
    assert menus.macro_names() == []


def test_a_file_the_dialog_returns_with_the_wrong_extension_says_so_and_returns(monkeypatch,
                                                                                capsys):
    """`showDialog:391-393` — `IJ.showMessage` and a `return null`, both transcribed.

    **It raised until [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the clause
    that put the raise at the site rather than in `MENU_GAPS` — *"which would price the whole
    row at a dialog it needs only when somebody picks the wrong file"* — is why the landing
    cost this row nothing: there was no declaration to move. What was wrong was the sentence,
    which said PyFiji has no message box over a method whose `ij==null` arm is
    `System.out.println(msg)` (`IJ.java:816-817`).

    **The `return None` is the half a raise could not distinguish**, and it is what this test
    now grades: `:393` returns null, so a caller gets no path and installs nothing. A notice
    that carried on would have handed `install` a `.rtf` file.
    """
    monkeypatch.setattr(open_dialog, "show_listener",
                        lambda title, path, name: ("C:\\x\\", "notes.rtf"))
    assert macro_installer.show_dialog() is None                     # :393
    assert capsys.readouterr().out == macro_installer.BAD_EXTENSION_MESSAGE + "\n"
    assert macro_installer.MESSAGE_TITLE not in macro_installer.BAD_EXTENSION_MESSAGE
    # `:392`'s caption is **not** `:387`'s. One method, two captions, both ij1's literals.
    assert macro_installer.MESSAGE_TITLE != macro_installer.DIALOG_TITLE
    assert not hasattr(macro_installer, "NOT_TRANSCRIBED"), "#509 built its one entry"
    # The two extensions the guard tests are the two the message names — ij1 spells them
    # twice and `MACRO_EXTENSIONS` is the one place the *guard*'s pair lives, so a drift
    # between the test and the notice shows up here rather than on somebody's console.
    for extension in macro_installer.MACRO_EXTENSIONS:
        assert extension in macro_installer.BAD_EXTENSION_MESSAGE


def test_the_dialog_remembers_where_it_was_and_what_was_chosen(tmp_path, monkeypatch):
    """`fileName` and `defaultDir` are statics, so the second click opens on the first's answer.

    And the *first* click opens on `Menus.getMacrosPath()` (`:386`), which is `None` here
    because no install has been read — the guard is `defaultDir==null` and not
    `macrosPath!=null`, so a null macros path is stored as the default and asked for again
    next time.
    """
    seen = []
    monkeypatch.setattr(open_dialog, "show_listener",
                        lambda title, path, name: (seen.append((title, path, name))
                                                   or (str(tmp_path) + "\\", "a.ijm")))
    assert macro_installer.show_dialog() == str(tmp_path) + "\\a.ijm"
    assert seen[0] == (macro_installer.DIALOG_TITLE, menus.macros_path(), None)
    assert macro_installer.file_name() == "a.ijm"
    assert macro_installer.default_dir() == str(tmp_path) + "\\"
    macro_installer.show_dialog()
    assert seen[1] == (macro_installer.DIALOG_TITLE, str(tmp_path) + "\\", "a.ijm")


def test_the_file_is_read_line_by_line_and_rejoined_with_newlines(tmp_path):
    """`open:405-411` builds the answer out of `readLine`, so the line endings are ij1's.

    A CRLF file arrives with its carriage returns gone and a file with no final newline gains
    one. Both halves asserted, because a transcription that returned the file's bytes would
    pass the first.
    """
    crlf = tmp_path / "crlf.ijm"
    crlf.write_bytes(b'macro "A" {}\r\nmacro "B" {}')
    text = macro_installer.open_file(str(crlf))
    assert text == 'macro "A" {}\nmacro "B" {}\n'
    assert macro_installer.open_file(None) is None


def test_a_file_that_cannot_be_read_is_an_ij_error_and_not_a_raise(tmp_path):
    """`open`'s `catch` swallows and returns null (`:415-417`), so `run` does nothing.

    A **different outcome** from a row that refuses, and the reason the transcription reports
    through `IJ.error` rather than raising: `ij.IJ.error` stores the message and logs it.
    """
    IJ.get_error_message()
    assert macro_installer.open_file(str(tmp_path / "absent.ijm")) is None
    assert IJ.get_error_message() is not None


# ===========================================================================
# 5. `Run...` — the ladder under the refusal
# ===========================================================================

def test_a_full_path_is_four_rules_and_the_drive_letter_is_one_character():
    """`:56`, and again at `:74` — ij1 writes the same expression twice.

    The last two rules are `indexOf(...)==1`, so the colon has to be at index 1: a
    single-character drive letter and nothing else. `CC:\\x` is not a full path by this rule.
    """
    for full in ("/tmp/a.ijm", "\\\\server\\a.ijm", "C:\\a.ijm", "C:/a.ijm"):
        assert macro_runner.is_full_path(full), full
    for relative in ("a.ijm", "CC:\\a.ijm", "CC:/a.ijm", "macros/a.ijm", ""):
        assert not macro_runner.is_full_path(relative), relative


def test_an_extension_is_a_dot_anywhere_in_the_last_segment():
    """`:83`'s `f.getName().contains(".")` — not a suffix test.

    Computed once, above every fallback, and never recomputed, which is what makes the
    `.txt`/`.ijm` probes reachable only for a name with no dot at all.
    """
    assert macro_runner.has_extension("a.ijm")
    assert macro_runner.has_extension("my.macro")
    assert macro_runner.has_extension(".hidden")
    assert not macro_runner.has_extension("Foo")
    assert not macro_runner.has_extension("dotted.dir/Foo")


def test_the_path_ladder_takes_its_five_rungs_in_order(tmp_path):
    """`runMacroFile:74-128`, rung by rung — the half of that method that decides which file.

    Rung 3 probes `.txt` before `.ijm`, so a directory holding both answers a bare name with
    the `.txt`. Rung 4 is the one that finds an extension-less **file**, which no rung above
    it can. Rung 5 repeats the whole thing under `user.dir` and only for a relative name.
    """
    macros = tmp_path / "macros"
    macros.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    resolve = macro_runner.resolve_path

    (macros / "named.ijm").write_text("", encoding="latin-1")
    assert resolve("named.ijm", str(macros) + "/", str(work)) == str(macros) + "/named.ijm"

    (macros / "Both.txt").write_text("", encoding="latin-1")
    (macros / "Both.ijm").write_text("", encoding="latin-1")
    assert resolve("Both", str(macros) + "/", str(work)) == str(macros) + "/Both.txt"

    (macros / "Bare").write_text("", encoding="latin-1")
    assert resolve("Bare", str(macros) + "/", str(work)) == str(macros) + "/Bare"

    (work / "OnlyHere.ijm").write_text("", encoding="latin-1")
    assert resolve("OnlyHere", str(macros) + "/", str(work)) == (
        str(work) + os.sep + "OnlyHere.ijm")

    absolute = tmp_path / "loose.ijm"
    absolute.write_text("", encoding="latin-1")
    assert resolve(str(absolute), str(macros) + "/", str(work)) == str(absolute)
    assert resolve("absent", str(macros) + "/", str(work)) is None
    # A **full** path never reaches rung 5, so a name that exists under `user.dir` and is
    # spelled absolutely against a directory that has not got it is not found.
    assert resolve(str(work.parent / "OnlyHere"), str(macros) + "/", str(work)) is None


def test_a_null_macros_directory_leaves_the_name_bare(tmp_path):
    """`:77-79`'s inner guard — `if (macrosDir!=null)`, so a relative name survives unjoined.

    It is what makes rung 4 the one that finds a relative file on an install with no
    `macros/`, and PyFiji reaches it on every headless run, because `menus.macros_path` is
    `None` until an install is read.
    """
    (tmp_path / "Loose.txt").write_text("", encoding="latin-1")
    assert macro_runner.resolve_path("Loose", None, str(tmp_path)) == (
        str(tmp_path) + os.sep + "Loose.txt")


def test_the_thread_rename_is_declared_and_not_applied():
    """`:24-31`'s two suffixes, kept as data. `ij1/macro.py` is where the ruling is.

    The rename decides whether a cancelled dialog unwinds in place or at `IJ.run`'s
    `testAbort`, and PyFiji names a command thread after its command — so no thread here can
    satisfy either of `Macro.getOptions`' or `Macro.abort`'s name tests. Declared so that a
    later reader finding them absent would not have to guess whether that was a reading or an
    oversight.
    """
    assert macro_runner.THREAD_SUFFIX == "_Macro$"
    assert macro_runner.SCRIPT_THREAD_SUFFIX.endswith(macro_runner.THREAD_SUFFIX)
    source = (SRC / "ij1" / "macro_runner.py").read_text(encoding="utf-8")
    assert "setName" not in source
    ruling = (SRC / "ij1" / "macro.py").read_text(encoding="utf-8")
    assert "no thread-*name* gate" in ruling


@needs_tree
def test_the_two_doors_onto_a_macro_file_decode_it_differently_in_ij1():
    """`Macro_Runner.runMacroFile:135` names a charset and `MacroInstaller.open:404` does not.

    `FileReader` takes no charset argument, so it decodes with the JVM's default — which the
    measured environment records as Java 1.8 on Windows, i.e. the machine's code page rather
    than ISO-8859-1. PyFiji reads `latin-1` at both doors and says so;
    `docs/wayfinder/macros-rows.md` §6 is the whole note.
    """
    runner = java("plugin/Macro_Runner.java")
    installer = java("plugin/MacroInstaller.java")
    assert "ISO8859_1" in runner[134]
    assert "new FileReader(path)" in installer[403]
    assert "ISO8859_1" not in "\n".join(installer)
    env = {r[0]: r[1] for r in
           (line.rstrip("\n").split("\t")
            for line in (ROOT / "docs" / "wayfinder" / "command-effects-env.tsv")
            .read_text(encoding="utf-8").splitlines())
           if len(r) > 1}
    assert env["java.version"].startswith("1.8")
    for module in ("macro_installer", "menus"):
        assert "latin-1" in (SRC / "ij1" / (module + ".py")).read_text(encoding="utf-8")


# ===========================================================================
# 6. The citation this ticket paid, and the one no oracle could see
# ===========================================================================

@needs_tree
def test_is_macro_command_transcribes_the_method_ij1_declares_under_that_name():
    """`isMacroCommand` (`:482-492`), not `runMacroCommand`'s lookup at a span 39 lines off.

    The docstring named the wrong method for four tickets. `range_citations.CITATION_DEBT`
    had measured the *span* as wrong since #235 and could not see the rest: an oracle that
    asks whether a range points into the method written beside it has nothing to say about a
    better method one screen away. The entry is paid, and this is what keeps it paid.
    """
    source = java("plugin/MacroInstaller.java")
    spans = {name: (a, b) for name, _, a, b in mf._method_spans(source)}
    assert spans["isMacroCommand"] == (482, 492)
    assert spans["runMacroCommand"] == (466, 479)
    # The two are identical but for the body of the `if`.
    assert "MacroRunner" in "\n".join(source[465:479])
    assert "MacroRunner" not in "\n".join(source[481:492])
    doc = macro_installer.is_macro_command.__doc__
    assert "MacroInstaller.java:482-492" in doc
    assert "MacroInstaller.isMacroCommand" in doc
    import range_citations as rc
    assert not [key for key in rc.CITATION_DEBT if key.startswith("MacroInstaller.")]


@needs_tree
def test_the_instance_static_is_declared_where_the_module_now_says_it_is():
    """`:43`, and the docstring said `:29` — a second slip, and a different offset.

    Fourteen lines rather than thirty-nine, so this module was not transcribed against one
    wrong listing. Asserted rather than described, because a bare `:29` is exactly the shape
    `line_citations` cannot check: no value in the statement to compare.
    """
    source = java("plugin/MacroInstaller.java")
    assert "private static MacroInstaller instance" in source[42]
    assert "instance" not in source[28]
    assert "(`:43`)" in macro_installer.is_macro_command.__doc__


# ===========================================================================
# 7. What the row costs the pins
# ===========================================================================

def test_the_submenu_declares_three_rows_and_no_gap_over_three_modules():
    """The shape `tests/test_menus.py`'s `MACROS_ROWS_320` is a sum of, asserted here too.

    Each of the three modules declares a `MENU_ROWS` and a `MENU_COMMAND` and no
    `BUILT_LABELS` — `executer.is_built` reads that last declaration only from a module
    registering more than one label, and each of these registers exactly one.

    **`macro_runner` crossed that line at
    [#586](https://github.com/aseeber/PyFiji/issues/586)** and **`recorder` at
    [#597](https://github.com/aseeber/PyFiji/issues/597)**, so the submenu's three modules
    now hold *one* of the three shapes rather than two — which is the end state #320's
    paragraph was written against and the first submenu in this tree to reach it from three
    different mechanisms.
    """
    for module, label, command in (
            (macro_installer, INSTALL, macro_installer.MacroInstaller),
            (macro_runner, RUN, macro_runner.Macro_Runner),
            (recorder, RECORD, recorder.Recorder)):
        assert module.MENU_ROWS == {label: ""}
        assert module.MENU_COMMAND is command
        assert not hasattr(module, "BUILT_LABELS")
        assert not hasattr(module, "MENU_GAPS")


def test_the_three_classes_are_of_three_sizes_and_the_cheapest_row_is_the_largest_file():
    """§1's table, derived. 586, 354 and 1,029 lines against runs, interpreter, window.

    #301's *"pricing a row by its class's size gets the answer upside down"* read on three
    rows at once rather than on four rows of one class.
    """
    if not IJ1.exists():
        pytest.skip("build/ij1src is not unpacked")
    sizes = {INSTALL: len(java("plugin/MacroInstaller.java")),
             RUN: len(java("plugin/Macro_Runner.java")),
             RECORD: len(java("plugin/frame/Recorder.java"))}
    assert sizes == {INSTALL: 586, RUN: 354, RECORD: 1029}
    assert sizes[RECORD] > sizes[INSTALL] > sizes[RUN]
